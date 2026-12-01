# Local Voiceover · 本地声音复刻配音

在 Apple Silicon Mac 上，用自己的录音或经说话人授权的录音给新台词配音。这个仓库提供 Codex Skill 和同一个命令行工具，用 Qwen3‑TTS 在本机生成 WAV。

需要搭载 Apple Silicon 的 Mac、macOS 14 或更新版本，以及原生 ARM64 Python 3.12。首次安装依赖和下载公共模型需要联网，模型缓存完成后可离线合成。参考录音、逐字稿和新台词都留在本机。

## 安装到 Codex

下载或克隆仓库后，在仓库根目录执行以下命令。重新打开 Codex 会话，输入 `$local-voiceover`，并提供参考录音、逐字稿和新台词的路径。

```bash
mkdir -p "$HOME/.agents/skills"
cp -R skills/local-voiceover "$HOME/.agents/skills/"
```

## 在终端运行

在仓库根目录安装依赖。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r skills/local-voiceover/requirements.txt
```

在 `private/` 下放入一段清晰的单人参考录音 `reference.wav`、与录音内容一致的 `reference.txt`，以及新台词 `narration.txt`。两份文本用 UTF-8 保存。长稿按自然停顿拆行，段间默认留 180 毫秒。

```bash
.venv/bin/python skills/local-voiceover/scripts/synthesize.py \
  --reference-audio private/reference.wav \
  --reference-text-file private/reference.txt \
  --text-file private/narration.txt \
  --output output/voiceover.wav \
  --lang chinese
```

脚本会写出单声道 PCM 16 位 WAV，峰值归一化至 −2 dBFS。已有默认模型缓存时，加 `--offline`。已有完整的本地 MLX Qwen3‑TTS Base 模型时，加 `--model-dir /path/to/model`。用 `--help` 查看语言、段间停顿等选项。

试听时核对漏字、重读、专有名词发音和音色。若提示某段达到生成上限，把对应的一行在自然停顿处拆短再试。

## 模型与许可

本仓库的 Skill 和脚本采用 Apache-2.0。模型权重由 Hugging Face 提供，MLX‑Audio 和模型各有自己的许可。仓库提供代码和说明，使用者自行准备授权录音和逐字稿。 [仓库许可证](LICENSE) · [Qwen3‑TTS 模型卡](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-0.6B-Base-4bit) · [MLX‑Audio](https://pypi.org/project/mlx-audio/0.5.6/)
