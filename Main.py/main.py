"""WallX indexer: new/ ki images -> main/ + cache/ + index.json"""
import json
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from google import genai
from PIL import Image, ImageOps
from pydantic import BaseModel

MODEL = "gemini-3.8-flash"
ROOT = Path(__file__).parent
NEW, MAIN, CACHE = ROOT / "new", ROOT / "main", ROOT / "cache"
INDEX = ROOT / "index.json"
EXTS = {".png", ".jpg", ".jpeg", ".webp"}


class CharacterDetails(BaseModel):
    hair_color: str
    eye_color: str
    clothing_style: str
    pose: str
    facial_expression: str


class Meta(BaseModel):
    suggested_filename: str
    category: str
    character_names: list[str]
    series: str
    art_style: str
    primary_colors: list[str]
    secondary_colors: list[str]
    color_palette: str
    mood: str
    technique: str
    scene_description: str
    character_details: CharacterDetails
    environment: str
    lighting: str
    composition: str
    art_quality: str
    style_influences: list[str]
    objects: list[str]
    textures: list[str]
    type: str
    tags: list[str]


PROMPT = """Describe this wallpaper for a search index.
category: one of #abstract #amoled #anime #art #cars #minimal #nature #tech.
suggested_filename: short, lowercase, words joined by hyphens.
Use "unknown" when unsure. Do not guess character names."""


def resolution(w, h):
    side = max(w, h)
    if side >= 7680:
        return "8K"
    if side >= 3840:
        return "4K"
    if side >= 2500:
        return "2K"
    return "1080p"


def unique_name(name, taken):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "wallpaper"
    result, n = base, 2
    while result in taken:
        result, n = f"{base}-{n}", n + 1
    return result


def main():
    for folder in (NEW, MAIN, CACHE):
        folder.mkdir(exist_ok=True)
    text = INDEX.read_text(encoding="utf-8").strip() if INDEX.exists() else ""
    items = json.loads(text) if text else []
    client = genai.Client()  # GEMINI_API_KEY environment se leta hai

    for src in sorted(NEW.iterdir()):
        if src.suffix.lower() not in EXTS:
            continue
        try:
            with Image.open(src) as original:
                img = ImageOps.exif_transpose(original).convert("RGB")
            w, h = img.size

            small = img.copy()
            small.thumbnail((1280, 1280))
            response = client.models.generate_content(
                model=MODEL,
                contents=[PROMPT, small],
                config={"response_mime_type": "application/json",
                        "response_schema": Meta},
            )
            data = response.parsed.model_dump()

            taken = {i["file_name"] for i in items} | {p.stem for p in MAIN.iterdir()}
            name = unique_name(data["suggested_filename"], taken)
            data["suggested_filename"] = name
            full_name = name + src.suffix.lower()

            preview = img.copy()
            preview.thumbnail((720, 1280))
            preview.save(CACHE / f"{name}.webp", "WEBP", quality=75)

            items.append({
                "file_name": name,
                "file_cache_name": f"{name}.webp",
                "file_main_name": full_name,
                "width": w,
                "height": h,
                "resolution": resolution(w, h),
                "orientation": "Desktop" if w >= h else "Mobile",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "category": data["category"],
                "data": data,
            })
            shutil.move(src, MAIN / full_name)
            INDEX.write_text(json.dumps(items, indent=4, ensure_ascii=False),
                             encoding="utf-8")
            print("Added:", full_name)
            time.sleep(5)  # rate limit se bachne ke liye
        except Exception as error:
            print("Failed:", src.name, "->", error)


if __name__ == "__main__":
    main()
