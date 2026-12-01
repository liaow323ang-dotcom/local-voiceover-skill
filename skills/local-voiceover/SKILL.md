---
name: local-voiceover
description: 使用用户本人的录音或已获授权的参考音色，在 Apple Silicon Mac 上通过 Qwen3-TTS 复现音色并生成 WAV 配音。适用于本地声音克隆、给新台词配音和分段生成口播。
license: Apache-2.0
---

# 本地声音复刻配音

1. 确认输入是用户自己的声音或已获说话人许可的素材。需要一段参考 WAV、参考录音的逐字稿、要合成的新台词，以及输出路径。两份文本都用 UTF-8。逐字稿应与录音实际说出的内容一致。长稿按自然停顿拆行，每个非空行合成一段。保留台词原词和顺序。
2. 需要搭载 Apple Silicon 的 Mac、macOS 14 或更新版本，以及原生 ARM64 Python 3.12。将 `SKILL_DIR` 设为本文件所在目录的绝对路径。优先使用已有的兼容虚拟环境。首次安装时，在当前工作目录创建环境并安装依赖。

   ```bash
   python3.12 -m venv .venv-local-voiceover
   .venv-local-voiceover/bin/python -m pip install -r "$SKILL_DIR/requirements.txt"
   ```

3. 把示例路径换成用户的实际文件。若上一步使用了已有环境，下面也用同一个 Python。

   ```bash
   .venv-local-voiceover/bin/python "$SKILL_DIR/scripts/synthesize.py" \
     --reference-audio "reference.wav" \
     --reference-text-file "reference.txt" \
     --text-file "narration.txt" \
     --output "voiceover.wav" \
     --lang chinese
   ```

   默认解析并下载固定版本的公开基础模型。已有完整的本地 MLX Qwen3-TTS Base 模型时，用 `--model-dir` 指定目录。已缓存默认模型时，可用 `--offline` 离线访问缓存。合成在本机运行，参考音频、逐字稿和新台词留在本机。语言未知时用 `--lang auto`。

4. 输出为单声道 PCM 16 位 WAV。脚本会检查音频信号和生成上限。遇到上限错误，把那一行拆成更短的句子再生成。交付时给出 WAV 路径和时长。机器信号检查只验证文件和音频信号。逐字是否正确、音色是否接近，按实际试听情况汇报。
