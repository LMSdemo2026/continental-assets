#!/usr/bin/env python3
"""Phase 7 WebP-first/PNG fallback asset optimizer for the full runtime visual pack."""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / ".planning/assets/05-aaa-visual-direction/optimized/phase7"
EVIDENCE = ROOT / ".planning/phases/07-cinematic-start-result-screens-final-visual-qa/07-asset-optimization-evidence.md"
MANIFEST = OUT_DIR / "asset-manifest.json"

@dataclass(frozen=True)
class RuntimeAsset:
    runtime_key: str
    asset_id: str
    source: Path
    max_box: Tuple[int, int]
    alpha_sensitive: bool
    usage: str

RUNTIME_ASSETS = (
    RuntimeAsset("startBg", "start-bg", ROOT / ".planning/assets/05-aaa-visual-direction/backgrounds/start-bg.png", (900, 1350), False, "start screen full-bleed background"),
    RuntimeAsset("gameplayBg", "gameplay-bg", ROOT / ".planning/assets/05-aaa-visual-direction/backgrounds/gameplay-bg.png", (900, 1350), False, "gameplay board atmospheric background"),
    RuntimeAsset("titleCrest", "title-crest", ROOT / ".planning/assets/05-aaa-visual-direction/ui/title-crest.png", (256, 256), True, "start/result crest"),
    RuntimeAsset("coin", "coin-icon", ROOT / ".planning/assets/05-aaa-visual-direction/hud/coin-icon.png", (96, 96), True, "HUD coin icon"),
    RuntimeAsset("marker", "marker-icon", ROOT / ".planning/assets/05-aaa-visual-direction/hud/marker-icon.png", (96, 96), True, "HUD marker icon"),
    RuntimeAsset("clockIcon", "clock-icon", ROOT / ".planning/assets/05-aaa-visual-direction/hud/clock-icon.png", (160, 160), True, "clock face reference"),
    RuntimeAsset("concierge", "concierge-token", ROOT / ".planning/assets/05-aaa-visual-direction/tokens/concierge-token.png", (128, 128), True, "board concierge token"),
    RuntimeAsset("target", "target-token", ROOT / ".planning/assets/05-aaa-visual-direction/tokens/target-token.png", (128, 128), True, "board target token"),
    RuntimeAsset("assassin", "assassin-token", ROOT / ".planning/assets/05-aaa-visual-direction/tokens/assassin-token.png", (128, 128), True, "board assassin token"),
    RuntimeAsset("guest", "guest-token", ROOT / ".planning/assets/05-aaa-visual-direction/tokens/guest-token.png", (128, 128), True, "board guest token"),
    RuntimeAsset("moveIcon", "move-icon", ROOT / ".planning/assets/05-aaa-visual-direction/actions/move-icon.png", (96, 96), True, "Move command card icon"),
    RuntimeAsset("inspectIcon", "inspect-icon", ROOT / ".planning/assets/05-aaa-visual-direction/actions/inspect-icon.png", (96, 96), True, "Inspect command card icon"),
    RuntimeAsset("redirectIcon", "redirect-icon", ROOT / ".planning/assets/05-aaa-visual-direction/actions/redirect-icon.png", (96, 96), True, "Redirect command card icon"),
    RuntimeAsset("lockIcon", "lock-icon", ROOT / ".planning/assets/05-aaa-visual-direction/actions/lock-icon.png", (96, 96), True, "Lock Room command card icon"),
    RuntimeAsset("invokeMarkerIcon", "invoke-marker-icon", ROOT / ".planning/assets/05-aaa-visual-direction/actions/invoke-marker-icon.png", (96, 96), True, "Invoke Marker command card icon"),
    RuntimeAsset("bellIcon", "bell-icon", ROOT / ".planning/assets/05-aaa-visual-direction/decor/bell-icon.png", (160, 160), True, "start screen service bell"),
    RuntimeAsset("dogtagIcon", "dogtag-icon", ROOT / ".planning/assets/05-aaa-visual-direction/decor/dogtag-icon.png", (120, 120), True, "start screen dog tag decor"),
)


def file_size(path: Path) -> int:
    return path.stat().st_size if path.exists() else 0


def select_asset(webp: Path, png: Path, alpha_sensitive: bool) -> tuple[str, Path, str]:
    webp_size = file_size(webp)
    png_size = file_size(png)
    if alpha_sensitive and png_size <= max(webp_size, 1) * 1.12:
        return "png", png, "PNG selected for alpha fidelity and comparable size"
    if webp_size < png_size:
        return "webp", webp, "WebP selected as smaller optimized candidate"
    return "png", png, "PNG selected as smaller optimized candidate"


def optimize(asset: RuntimeAsset) -> dict[str, object]:
    if not asset.source.is_file():
        raise FileNotFoundError(f"Missing source asset: {asset.source}")
    with Image.open(asset.source) as img:
        original_size = img.size
        has_alpha = img.mode in {"RGBA", "LA"} or (img.mode == "P" and "transparency" in img.info)
        working = img.convert("RGBA" if has_alpha else "RGB")
        working.thumbnail(asset.max_box, Image.Resampling.LANCZOS)
        webp_path = OUT_DIR / f"{asset.asset_id}.webp"
        png_path = OUT_DIR / f"{asset.asset_id}.png"
        webp_kwargs = {"quality": 74, "method": 6}
        if has_alpha:
            webp_kwargs["lossless"] = False
            webp_kwargs["exact"] = True
        working.save(webp_path, "WEBP", **webp_kwargs)
        working.save(png_path, "PNG", optimize=True)
        selected_format, selected_path, decision = select_asset(webp_path, png_path, asset.alpha_sensitive or has_alpha)
        if file_size(selected_path) > 500_000:
            decision += "; CONTROLLED EXCEPTION REQUIRED before runtime use"
        return {
            "runtime_key": asset.runtime_key,
            "asset_id": asset.asset_id,
            "usage": asset.usage,
            "source": str(asset.source.relative_to(ROOT)),
            "original_bytes": file_size(asset.source),
            "original_dimensions": f"{original_size[0]}x{original_size[1]}",
            "webp_bytes": file_size(webp_path),
            "png_bytes": file_size(png_path),
            "final_dimensions": f"{working.size[0]}x{working.size[1]}",
            "selected_format": selected_format,
            "selected_path": str(selected_path.relative_to(ROOT)),
            "selected_filename": selected_path.name,
            "selected_bytes": file_size(selected_path),
            "decision": decision,
        }


def write_evidence(rows: list[dict[str, object]]) -> None:
    lines = [
        "# Phase 7 Asset Optimization Evidence",
        "",
        "Generated by `07-optimize-assets.py --apply`.",
        "",
        "| runtime key | asset id | usage | source path | original byte size | original dimensions | final WebP byte size | final PNG byte size | selected bytes | final dimensions | selected format | selected file path | decision |",
        "|---|---|---|---|---:|---|---:|---:|---:|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| {runtime_key} | {asset_id} | {usage} | {source} | {original_bytes} | {original_dimensions} | {webp_bytes} | {png_bytes} | {selected_bytes} | {final_dimensions} | {selected_format} | {selected_path} | {decision} |".format(**row)
        )
    total_selected = sum(int(row["selected_bytes"]) for row in rows)
    lines.extend([
        "",
        "## Budget Notes",
        "",
        f"- Total selected optimized runtime asset bytes: `{total_selected}`.",
        "- Runtime delivery is CDN-first with code/CSS/canvas fallbacks when individual images fail to load.",
        "- WebP is preferred when materially smaller; PNG is retained only when alpha fidelity is comparable and beneficial.",
        "- Any selected file over 500KB is marked as a controlled exception before runtime use.",
    ])
    EVIDENCE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_manifest(rows: list[dict[str, object]], cdn_base: str | None) -> None:
    assets = {}
    for row in rows:
        filename = str(row["selected_filename"])
        assets[str(row["runtime_key"])] = {
            "assetId": row["asset_id"],
            "usage": row["usage"],
            "filename": filename,
            "format": row["selected_format"],
            "bytes": row["selected_bytes"],
            "dimensions": row["final_dimensions"],
            "relativePath": row["selected_path"],
            "url": f"{cdn_base.rstrip('/')}/{filename}" if cdn_base else None,
        }
    MANIFEST.write_text(json.dumps({"cdnBase": cdn_base, "assets": assets}, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="write optimized assets and evidence")
    parser.add_argument("--cdn-base", default=None, help="optional CDN base URL for manifest URL fields")
    args = parser.parse_args()
    if not args.apply:
        parser.error("Pass --apply to write optimized outputs")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = [optimize(asset) for asset in RUNTIME_ASSETS]
    write_evidence(rows)
    write_manifest(rows, args.cdn_base)
    for row in rows:
        print(f"{row['runtime_key']}: {row['selected_format']} {row['selected_path']} {row['selected_bytes']} bytes")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
