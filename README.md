# Image Create Test

一个基于 OpenAI 兼容图片 API 的图片生成/编辑脚本项目。项目通过 `generate_image.py` 读取本地配置和提示词，调用图片模型生成图片，并将结果保存到 `assets/` 目录。

## 项目结构

```text
.
├── assets/              # 默认图片输出目录
├── generate_image.py    # 图片生成/编辑脚本
├── prompt.txt           # 生图参数和提示词配置
└── .openai-image.env    # 本地 API Key 配置文件
```

## 环境要求

- Python 3.10+
- OpenAI Python SDK
- 可访问的 OpenAI 或 OpenAI 兼容图片 API 服务

安装依赖：

```powershell
python -m pip install openai
```

## 配置 API Key

在项目根目录创建或编辑 `.openai-image.env`：

```env
OPENAI_API_KEY=你的 API Key
```

如果需要，也可以在环境变量中配置：

```env
OPENAI_BASE_URL=http://你的中转站地址/v1
OPENAI_IMAGE_MODEL=gpt-image-2
```

注意：`.openai-image.env` 应只保存在本地，不要提交到公开仓库。

## 配置提示词

`prompt.txt` 同时支持生图参数和提示词内容：

```text
MODE=edit
MODEL=gpt-image-2
BASE_URL=http://中转站地址/v1
SIZE=2048x1152
QUALITY=high
OUTPUT_DIR=assets
OUTPUT_PREFIX=hero
OUTPUT_FORMAT=png

PROMPT:
在这里填写图片生成或编辑提示词
```

常用配置项：

| 配置项 | 说明 |
| --- | --- |
| `MODE` | 调用模式，支持 `edit` 或 `generate` |
| `MODEL` | 图片模型名称 |
| `BASE_URL` | OpenAI 兼容 API 地址 |
| `SIZE` | 输出尺寸，例如 `2048x1152` |
| `QUALITY` | 图片质量，例如 `low`、`medium`、`high`、`auto` |
| `INPUT_IMAGE` | 编辑模式下的输入图片路径，可留空 |
| `OUTPUT_DIR` | 输出目录 |
| `OUTPUT_PREFIX` | 输出文件名前缀 |
| `OUTPUT_FORMAT` | 输出格式，默认 `png` |

当 `MODE=edit` 且没有配置 `INPUT_IMAGE` 时，脚本会自动生成一张 16:9 的深色 PNG 种子图，然后基于该图调用编辑接口。

## 使用方法

使用 `prompt.txt` 中的默认配置运行：

```powershell
python generate_image.py
```

指定输出路径：

```powershell
python generate_image.py --out assets/result.png
```

覆盖已存在的输出文件：

```powershell
python generate_image.py --out assets/result.png --force
```

直接传入提示词：

```powershell
python generate_image.py --prompt "Create a cinematic 16:9 product hero image, no text."
```

使用生成模式：

```powershell
python generate_image.py --mode generate
```

使用编辑模式并指定输入图片：

```powershell
python generate_image.py --mode edit --image assets/input.png
```

多个输入图片可以重复传入 `--image`：

```powershell
python generate_image.py --mode edit --image assets/a.png --image assets/b.png
```

## 命令行参数

| 参数 | 说明 |
| --- | --- |
| `--env-file` | 指定环境变量文件，默认 `.openai-image.env` |
| `--base-url` | 覆盖 API Base URL |
| `--model` | 覆盖图片模型 |
| `--mode` | 覆盖调用模式，支持 `edit` 或 `generate` |
| `--image` | 编辑模式输入图片，可重复使用 |
| `--prompt` | 直接传入提示词，优先级高于 `prompt.txt` |
| `--prompt-file` | 指定提示词配置文件，默认 `prompt.txt` |
| `--size` | 覆盖输出尺寸 |
| `--quality` | 覆盖输出质量 |
| `--out` | 指定完整输出文件路径 |
| `--force` | 当 `--out` 已存在时允许覆盖 |

## 输出说明

默认情况下，图片会输出到：

```text
assets/{OUTPUT_PREFIX}-{YYYYMMDD-HHMMSS}.{OUTPUT_FORMAT}
```

例如：

```text
assets/hero-20260509-153000.png
```

如果输出路径已存在且未使用 `--force`，脚本会自动追加序号，避免覆盖已有文件。

## 常见问题

### Missing OPENAI_API_KEY

说明 `.openai-image.env` 或系统环境变量中没有配置 `OPENAI_API_KEY`。请先添加：

```env
OPENAI_API_KEY=你的 API Key
```

### Input image not found

说明 `INPUT_IMAGE` 或 `--image` 指定的图片路径不存在。请检查路径是否正确，或留空让脚本自动生成种子图。

### API 地址不可用

请确认 `BASE_URL` 或 `OPENAI_BASE_URL` 指向的是可访问的 OpenAI 兼容接口，并且路径包含 `/v1`。
