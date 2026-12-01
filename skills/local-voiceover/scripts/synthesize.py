#!/usr/bin/env python3
"""Synthesize WAV narration from a local reference with Qwen3-TTS on MLX."""

import argparse
import os
import platform
import sys
import tempfile
from pathlib import Path


MODEL_ID = "mlx-community/Qwen3-TTS-12Hz-0.6B-Base-4bit"
MODEL_REVISION = "0d6bb6fe33f92d47a507e23b9148940e8366ab5b"
LANGUAGES = (
    "auto", "chinese", "english", "japanese", "korean", "german", "french",
    "russian", "portuguese", "spanish", "italian",
)


def read_text(path):
    if not path.is_file():
        raise ValueError(f"Text file not found: {path}")
    text = path.read_text(encoding="utf-8-sig").strip()
    if not text:
        raise ValueError(f"Text file is empty: {path}")
    return text


def has_valid_signal(samples, np):
    return samples.size and np.isfinite(samples).all() and np.any(samples)


def write_wav(output, samples, rate, overwrite, soundfile):
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".wav", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        soundfile.write(str(temporary), samples, rate, format="WAV", subtype="PCM_16")
        if overwrite:
            os.replace(temporary, output)
        else:
            os.link(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)


def synthesize(args):
    reference = args.reference_audio.expanduser().resolve()
    reference_text_file = args.reference_text_file.expanduser().resolve()
    text_file = args.text_file.expanduser().resolve()
    output = args.output.expanduser().absolute()
    inputs = (reference, reference_text_file, text_file)

    if reference.suffix.lower() != ".wav" or not reference.is_file():
        raise ValueError("--reference-audio must point to an existing WAV file.")
    if output.suffix.lower() != ".wav":
        raise ValueError("--output must end in .wav.")
    if output.resolve() in inputs:
        raise ValueError("Choose an output path different from every input path.")
    if output.is_dir() or (os.path.lexists(output) and not args.overwrite):
        raise ValueError("Output already exists. Use a different path or pass --overwrite for a file.")
    if args.max_tokens < 1:
        raise ValueError("--max-tokens must be positive.")
    if args.pause_ms < 0:
        raise ValueError("--pause-ms must be zero or positive.")

    reference_text = read_text(reference_text_file)
    segments = [line.strip() for line in read_text(text_file).splitlines() if line.strip()]
    model_dir = args.model_dir.expanduser().resolve() if args.model_dir else None
    if model_dir and not (model_dir / "config.json").is_file():
        raise ValueError("--model-dir must point to a complete Qwen3-TTS Base checkpoint.")

    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise ValueError("Run this tool with an arm64 Python on an Apple Silicon Mac.")
    if int(platform.mac_ver()[0].split(".")[0]) < 14:
        raise ValueError("The pinned MLX wheels require macOS 14 or newer.")
    if sys.version_info[:2] != (3, 12):
        raise ValueError("This release requires Python 3.12.")

    if args.offline or model_dir:
        os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

    try:
        import mlx.core as mx
        import numpy as np
        import soundfile as sf
        from huggingface_hub import snapshot_download
        from huggingface_hub.errors import LocalEntryNotFoundError
        from mlx_audio.tts.utils import load_model
        from mlx_audio.utils import load_audio
    except ImportError as error:
        raise RuntimeError("Install the skill's requirements.txt into the Python environment first.") from error

    if not mx.metal.is_available():
        raise RuntimeError("MLX could not access an Apple Metal device.")

    info = sf.info(str(reference))
    if info.format not in {"WAV", "WAVEX", "RF64"} or info.frames == 0:
        raise ValueError("The reference must contain audio in WAV format.")

    if model_dir is None:
        print("Resolving the public Qwen3-TTS checkpoint…", file=sys.stderr, flush=True)
        try:
            model_dir = Path(snapshot_download(
                repo_id=MODEL_ID,
                revision=MODEL_REVISION,
                allow_patterns=["*.json", "*.txt", "*.safetensors"],
                local_files_only=args.offline,
                token=False,
            ))
        except LocalEntryNotFoundError as error:
            raise RuntimeError(
                "The checkpoint is unavailable. Connect for the first download or pass a local --model-dir."
            ) from error

    print("Loading the checkpoint locally…", file=sys.stderr, flush=True)
    model = load_model(model_dir)
    if (
        getattr(model.config, "model_type", None) != "qwen3_tts"
        or getattr(model.config, "tts_model_type", None) != "base"
        or getattr(model, "tokenizer", None) is None
        or not getattr(getattr(model, "speech_tokenizer", None), "has_encoder", False)
    ):
        raise ValueError("Choose a Qwen3-TTS Base checkpoint with the speech-tokenizer encoder.")

    reference_audio = load_audio(str(reference), sample_rate=model.sample_rate)
    if not has_valid_signal(np.asarray(reference_audio), np):
        raise ValueError("The reference WAV is empty, silent, or contains invalid samples.")

    clips = []
    rate = model.sample_rate
    pause = np.zeros(round(rate * args.pause_ms / 1000), dtype=np.float32)
    for index, segment in enumerate(segments, start=1):
        print(f"Synthesizing segment {index}/{len(segments)}…", file=sys.stderr, flush=True)
        mx.random.seed(70 + index)
        results = list(model.generate(
            text=segment,
            ref_audio=reference_audio,
            ref_text=reference_text,
            lang_code=args.lang,
            temperature=0.6,
            max_tokens=args.max_tokens,
            stream=False,
            verbose=False,
        ))
        if not results:
            raise RuntimeError(f"Segment {index} produced no audio. Check the reference and try a shorter line.")
        if any(result.token_count >= args.max_tokens for result in results):
            raise RuntimeError(f"Segment {index} reached the token limit. Split the line or raise --max-tokens.")
        if any(result.sample_rate != rate for result in results):
            raise RuntimeError(f"Segment {index} returned an unexpected sample rate.")
        samples = np.concatenate([np.asarray(result.audio, dtype=np.float32).reshape(-1) for result in results])
        if not has_valid_signal(samples, np):
            raise RuntimeError(f"Segment {index} produced empty, silent, or invalid audio.")
        if clips:
            clips.append(pause)
        clips.append(samples)

    audio = np.concatenate(clips)
    peak = float(np.max(np.abs(audio)))
    audio *= 10 ** (-2 / 20) / peak
    write_wav(output, audio, rate, args.overwrite, sf)
    print(f"Wrote {output} ({len(audio) / rate:.2f} s, {rate} Hz, peak −2 dBFS).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-audio", type=Path, required=True, help="Authorized reference WAV.")
    parser.add_argument("--reference-text-file", type=Path, required=True, help="UTF-8 transcript of that WAV.")
    parser.add_argument("--text-file", type=Path, required=True, help="UTF-8 narration, one segment per line.")
    parser.add_argument("--output", type=Path, required=True, help="Destination WAV.")
    parser.add_argument("--lang", choices=LANGUAGES, default="auto", help="Target language (default: auto).")
    parser.add_argument("--pause-ms", type=int, default=180, help="Gap between lines in milliseconds (default: 180).")
    parser.add_argument("--max-tokens", type=int, default=400, help="Maximum audio tokens per line (default: 400).")
    parser.add_argument("--model-dir", type=Path, help="Use an existing local MLX Qwen3-TTS Base checkpoint.")
    parser.add_argument("--offline", action="store_true", help="Use the cached public checkpoint only.")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing output WAV.")
    args = parser.parse_args()

    try:
        synthesize(args)
    except Exception as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
