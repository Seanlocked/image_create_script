#!/usr/bin/env python
"""Generate or edit an image through an OpenAI-compatible image API.

By default this script calls /v1/images/edits. If no input image is provided,
it creates a simple 16:9 dark PNG seed image locally and sends that as the edit
target. Put credentials in .openai-image.env, which is ignored by git.
"""

from __future__ import annotations

import argparse
import base64
import os
import struct
import sys
import tempfile
import zlib
from datetime import datetime
from pathlib import Path
from typing import Iterable

from openai import OpenAI


DEFAULT_BASE_URL = "http://中转站地址/v1"
DEFAULT_MODEL = "gpt-image-2"
DEFAULT_PROMPT = (
    "Create a 16:9 SaaS login page hero banner. Minimal futuristic technology "
    "aesthetic, dark background, subtle glassmorphism UI panels, soft cyan and "
    "blue accent lighting, premium enterprise software feel, clean composition, "
    "no text, no logos, no watermark."
)
DEFAULT_PROMPT_FILE = "prompt.txt"


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def png_chunk(kind: bytes, data: bytes) -> bytes:
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def write_seed_png(path: Path, width: int = 2048, height: int = 1152) -> None:
    """Write a dependency-free dark 16:9 PNG suitable as an edits seed."""

    rows = bytearray()
    for y in range(height):
        t = y / max(height - 1, 1)
        for_filter = b"\x00"
        rows.extend(for_filter)
        for x in range(width):
            s = x / max(width - 1, 1)
            glow = int(34 * max(0.0, 1.0 - ((s - 0.72) ** 2 + (t - 0.38) ** 2) * 8.0))
            r = 7 + int(8 * t)
            g = 12 + int(16 * s) + glow // 3
            b = 24 + int(26 * (1 - t)) + glow
            rows.extend((min(r, 255), min(g, 255), min(b, 255)))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n"
    data += png_chunk(b"IHDR", ihdr)
    data += png_chunk(b"IDAT", zlib.compress(bytes(rows), level=6))
    data += png_chunk(b"IEND", b"")
    path.write_bytes(data)


def read_prompt_config(path: Path) -> tuple[dict[str, str], str]:
    """Read KEY=VALUE settings plus a PROMPT: block from prompt.txt."""

    if not path.exists():
        return {}, DEFAULT_PROMPT

    config: dict[str, str] = {}
    prompt_lines: list[str] = []
    in_prompt = False
    raw_text = path.read_text(encoding="utf-8")

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not in_prompt and line.upper() == "PROMPT:":
            in_prompt = True
            continue

        if in_prompt:
            prompt_lines.append(raw_line)
            continue

        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, value = raw_line.split("=", 1)
            config[key.strip().upper()] = value.strip().strip('"').strip("'")

    if in_prompt:
        prompt = "\n".join(prompt_lines).strip()
    else:
        prompt = raw_text.strip()

    return config, prompt or DEFAULT_PROMPT


def split_paths(value: str | None) -> list[str]:
    if not value:
        return []
    normalized = value.replace(";", ",")
    return [item.strip() for item in normalized.split(",") if item.strip()]


def timestamped_output_path(output_dir: str, output_prefix: str, output_format: str = "png") -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe_prefix = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in output_prefix).strip("-_")
    safe_prefix = safe_prefix or "image"
    return Path(output_dir) / f"{safe_prefix}-{timestamp}.{output_format}"


def make_unique_path(path: Path) -> Path:
    if not path.exists():
        return path

    for index in range(1, 1000):
        candidate = path.with_name(f"{path.stem}-{index:03d}{path.suffix}")
        if not candidate.exists():
            return candidate

    raise RuntimeError(f"Could not find a free output path near {path}")


def first_image_b64(response) -> str:
    if not response.data:
        raise RuntimeError("API returned no image data.")

    item = response.data[0]
    image_b64 = getattr(item, "b64_json", None)
    if not image_b64:
        raise RuntimeError("API response did not include b64_json image data.")
    return image_b64


def open_image_files(paths: Iterable[Path]):
    files = [p.open("rb") for p in paths]
    try:
        yield files
    finally:
        for f in files:
            f.close()


class OpenFiles:
    def __init__(self, paths: Iterable[Path]) -> None:
        self.paths = list(paths)
        self.files = []

    def __enter__(self):
        self.files = [p.open("rb") for p in self.paths]
        return self.files

    def __exit__(self, exc_type, exc, tb):
        for f in self.files:
            f.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate an image with an OpenAI-compatible image API.")
    parser.add_argument("--env-file", default=".openai-image.env", help="Local env file containing OPENAI_API_KEY.")
    parser.add_argument("--base-url", default=None, help="OpenAI-compatible base URL, for example http://host:8080/v1.")
    parser.add_argument("--model", default=None, help=f"Image model. Default: {DEFAULT_MODEL}")
    parser.add_argument("--mode", choices=("edit", "generate"), default=None, help="API mode. Default: edit.")
    parser.add_argument("--image", action="append", default=[], help="Input image for edit mode. Repeat for multiple images.")
    parser.add_argument("--prompt", default=None, help="Generation/edit prompt. Overrides prompt.txt.")
    parser.add_argument("--prompt-file", default=DEFAULT_PROMPT_FILE, help="Read prompt settings and text from a UTF-8 file.")
    parser.add_argument("--size", default=None, help="Requested output size.")
    parser.add_argument("--quality", default=None, choices=("low", "medium", "high", "auto", "standard"))
    parser.add_argument("--out", default=None, help="Exact output image path. If omitted, uses OUTPUT_DIR/OUTPUT_PREFIX + timestamp.")
    parser.add_argument("--force", action="store_true", help="Overwrite --out if it already exists.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    load_env_file(Path(args.env_file))
    prompt_config, prompt_from_file = read_prompt_config(Path(args.prompt_file))

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print(
            "Missing OPENAI_API_KEY. Create .openai-image.env from .openai-image.env.example and add your key.",
            file=sys.stderr,
        )
        return 2

    base_url = args.base_url or prompt_config.get("BASE_URL") or os.environ.get("OPENAI_BASE_URL") or DEFAULT_BASE_URL
    model = args.model or prompt_config.get("MODEL") or os.environ.get("OPENAI_IMAGE_MODEL") or DEFAULT_MODEL
    mode = args.mode or prompt_config.get("MODE") or "edit"
    size = args.size or prompt_config.get("SIZE") or "2048x1152"
    quality = args.quality or prompt_config.get("QUALITY") or "high"
    prompt = args.prompt or prompt_from_file

    if args.out:
        out_path = Path(args.out)
    elif prompt_config.get("OUTPUT_PATH"):
        out_path = Path(prompt_config["OUTPUT_PATH"])
    else:
        output_dir = prompt_config.get("OUTPUT_DIR") or "assets"
        output_prefix = prompt_config.get("OUTPUT_PREFIX") or "hero"
        out_format = prompt_config.get("OUTPUT_FORMAT") or "png"
        out_path = timestamped_output_path(output_dir, output_prefix, out_format)

    if out_path.exists() and not args.force:
        out_path = make_unique_path(out_path)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    client = OpenAI(api_key=api_key, base_url=base_url)

    print(f"Calling {base_url} with model={model}, mode={mode}, size={size}", file=sys.stderr)

    if mode == "generate":
        response = client.images.generate(
            model=model,
            prompt=prompt,
            size=size,
            quality=quality,
            response_format="b64_json",
        )
    else:
        temp_seed = None
        image_paths = [Path(p) for p in args.image]
        if not image_paths:
            image_paths = [Path(p) for p in split_paths(prompt_config.get("INPUT_IMAGE") or prompt_config.get("INPUT_IMAGES"))]
        for p in image_paths:
            if not p.exists():
                print(f"Input image not found: {p}", file=sys.stderr)
                return 2

        if not image_paths:
            seed_file = tempfile.NamedTemporaryFile(prefix="image-edit-seed-", suffix=".png", delete=False)
            seed_file.close()
            temp_seed = Path(seed_file.name)
            write_seed_png(temp_seed)
            image_paths = [temp_seed]

        try:
            with OpenFiles(image_paths) as image_files:
                response = client.images.edit(
                    model=model,
                    image=image_files if len(image_files) > 1 else image_files[0],
                    prompt=prompt,
                    size=size,
                    quality=quality,
                    response_format="b64_json",
                )
        finally:
            if temp_seed is not None:
                temp_seed.unlink(missing_ok=True)

    out_path.write_bytes(base64.b64decode(first_image_b64(response)))
    print(f"Wrote {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
