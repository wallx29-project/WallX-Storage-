"""new/ ki images -> main/ (original), cache/ (webp preview), index.json"""
import json, os, re, shutil
from pathlib import Path
from PIL import Image, ImageOps

CATS = ['Abstract','Amoled','Anime','Architecture','Nature','Minimal','Space','Art','Marvel','Nostalgia']
for d in ('new', 'main', 'cache'): Path(d).mkdir(exist_ok=True)
index = Path('index.json')
data = json.loads(index.read_text()) if index.exists() else {'wallpapers': []}

def ask_gemini(img):
    key = os.getenv('GEMINI_API_KEY')
    if not key: return {}
    try:
        from google import genai
        r = genai.Client(api_key=key).models.generate_content(
            model=os.getenv('GEMINI_MODEL', 'gemini-flash-latest'),
            contents=[img, f'Return JSON: name, category (one of {CATS}), colors (list), mood, description.'],
            config={'response_mime_type': 'application/json'})
        return json.loads(r.text)
    except Exception as e:
        print('Gemini skipped:', e); return {}

for f in sorted(Path('new').iterdir()):
    if f.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp'): continue
    base = re.sub(r'[^a-z0-9]+', '-', f.stem.lower()).strip('-') or 'wall'
    slug, n = base, 2
    while (Path('cache') / f'{slug}.webp').exists():
        slug, n = f'{base}-{n}', n + 1
    try:
        img = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
    except Exception as e:
        print('Bad image', f, e); continue
    device = 'desktop' if img.width > img.height else 'mobile'
    small = img.copy(); small.thumbnail((600, 1000))
    small.save(f'cache/{slug}.webp', quality=75)
    ai = ask_gemini(small)
    target = f'main/{slug}{f.suffix.lower()}'
    shutil.move(f, target)
    data['wallpapers'].insert(0, {
        'name': ai.get('name') or f.stem.replace('-', ' ').replace('_', ' ').title(),
        'file': target, 'thumb': f'cache/{slug}.webp', 'device': device,
        'category': ai.get('category') if ai.get('category') in CATS else 'Minimal',
        'colors': ai.get('colors', []), 'mood': ai.get('mood', ''),
        'description': ai.get('description', '')})
    print('Added', slug)
index.write_text(json.dumps(data, indent=2, ensure_ascii=False))
