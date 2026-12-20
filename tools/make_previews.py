#!/usr/bin/env python3
"""Make each product's style-picker previews from its print PDFs.

The main preview (images/<ID>-preview.jpg, "preview" in products.json) comes from the Fine Dining PDF.
Other card styles get their own preview when their PDF exists: images/<ID>-preview-<style-slug>.jpg,
listed under "previews" in products.json (e.g. {"vibrant": "images/PR00053-preview-vibrant.jpg"}); the
style picker shows it when that style is chosen, and falls back to the main preview otherwise.

The Chef Bio back of each style (<ID>-<style-slug>-back.pdf) becomes images/<ID>-back-<style-slug>.jpg and is
listed under "backs" in products.json (e.g. {"fine-dining": "images/PR00055-back-fine-dining.jpg"}); the pop-up
shows a Front / Back switch for the styles that have one.

Print PDFs are private: they live in the private repo savourly-reports, folder a5-recipes-low-res-files/.
For every product in products.json that has <pdf-dir>/<ID>-fine-dining.pdf, render page 1
to images/<ID>-preview.jpg (720px wide, public) and set "preview" in products.json.
Previews are only remade when the PDF is newer than the existing preview (or with --force).
Needs `pdftoppm` (poppler-utils) and Pillow. Run from the savourly-site repo root, with
savourly-reports cloned next to it:
    python3 tools/make_previews.py [--force] [--pdf-dir ../savourly-reports/a5-recipes-low-res-files]
"""
import json, os, re, subprocess, sys, tempfile

from PIL import Image

WIDTH = 720
SOURCE_STYLE = 'fine-dining'  # the main preview is made from this style's PDF


def slug(name):
    return '-'.join(''.join(c if c.isalnum() else ' ' for c in name.lower()).split())


def vs(p):
    # v1.0 files have no suffix; a revised recipe (products.json "version": "2.0") uses <ID>-<style>-v2.0.pdf
    v = str(p.get('version') or '1.0')
    return '' if v == '1.0' else f'-v{v}'


def steps_box(pdf):
    """Where the recipe steps sit on page 1, in PDF points: (x0, y0, x1, y1, page width, page height), or None.
    Found from the PDF's own text: the "STEPS" / "Method" / "instructions" heading, then the text below it in the same column."""
    out = subprocess.run(['pdftotext', '-bbox', '-f', '1', '-l', '1', pdf, '-'], capture_output=True, text=True).stdout
    pg = re.search(r'<page width="([\d.]+)" height="([\d.]+)"', out)
    words = [(float(a), float(b), float(c), float(d), t) for a, b, c, d, t in
             re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', out)]
    head = next((w for w in words if w[4].strip().lower() in ('steps', 'method', 'instructions')), None)
    if not pg or not head:
        return None
    pw, ph = float(pg.group(1)), float(pg.group(2))
    col = [w for w in words if w[0] >= head[0] - 30 and w[1] > head[3] and w[1] < ph * (0.96 if head[4].strip().lower() == 'instructions' else 0.893)]  # above the tick-box row / footer
    if not col:
        return None
    return (min(w[0] for w in col), min(w[1] for w in col), max(w[2] for w in col), max(w[3] for w in col), pw, ph)


def dot_steps(im, box):
    """Cover the steps with a pattern of small blurred dots (the recipe can't be read from the public preview)."""
    from PIL import ImageDraw, ImageFilter
    x0, y0, x1, y1, pw, ph = box
    k = im.width / pw
    pad = 4
    bx = (int(x0 * k) - pad, int(y0 * k) - pad, int(x1 * k) + pad, int(y1 * k) + pad)
    sc = im.width / 720
    r, gap = 5 * sc, 3 * sc
    blurred = im.filter(ImageFilter.GaussianBlur(4 * sc))
    m = Image.new('L', im.size, 0)
    d = ImageDraw.Draw(m)
    step, row, y = 2 * r + gap, 0, bx[1]
    while y < bx[3] + r:
        x = bx[0] + (step / 2 if row % 2 else 0)
        while x < bx[2] + r:
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)
            x += step
        y += step * 0.87
        row += 1
    clip = Image.new('L', im.size, 0)
    ImageDraw.Draw(clip).rectangle(bx, fill=255)
    m = Image.composite(m, Image.new('L', im.size, 0), clip).filter(ImageFilter.GaussianBlur(0.9 * sc))
    return Image.composite(blurred, im, m)


def render(pdf, jpg, steps_dots=False):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['pdftoppm', '-f', '1', '-l', '1', '-r', '150', '-png', pdf, os.path.join(tmp, 'p')], check=True)
        page = next(os.path.join(tmp, n) for n in sorted(os.listdir(tmp)) if n.endswith('.png'))
        im = Image.open(page).convert('RGB')
        im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
        if steps_dots:
            box = steps_box(pdf)
            if box:
                im = dot_steps(im, box)
            else:
                print(f"  NOTE: couldn't find the steps on {os.path.basename(pdf)}, so {jpg} has no dots over them")
        im.save(jpg, 'JPEG', quality=85, optimize=True, progressive=True)


def pdf_dir():
    if '--pdf-dir' in sys.argv:
        return sys.argv[sys.argv.index('--pdf-dir') + 1]
    return os.path.join('..', 'savourly-reports', 'a5-recipes-low-res-files')


def main():
    src = pdf_dir()
    if not os.path.isdir(src):
        sys.exit(f"Can't find the private print files folder {src}. Clone sheltont-99/savourly-reports next to this repo, or pass --pdf-dir.")
    with open('products.json', encoding='utf-8') as f:
        cat = json.load(f)
    changed, made = False, []
    stale = lambda pdf, jpg: not os.path.exists(jpg) or os.path.getmtime(pdf) > os.path.getmtime(jpg) or '--force' in sys.argv
    other_styles = [slug(s) for s in cat['styles'].get('card', []) if slug(s) != SOURCE_STYLE]
    for p in cat['products']:
        if p.get('type') != 'card':
            continue
        pdf = os.path.join(src, f"{p['id']}-{SOURCE_STYLE}{vs(p)}.pdf")
        jpg = f"images/{p['id']}-preview.jpg"
        if os.path.exists(pdf):
            if stale(pdf, jpg):
                render(pdf, jpg, steps_dots=True)
                made.append(jpg)
            if p.get('preview') != jpg:
                p['preview'] = jpg
                changed = True
        previews = {}
        for st in other_styles:
            pdf = os.path.join(src, f"{p['id']}-{st}{vs(p)}.pdf")
            jpg = f"images/{p['id']}-preview-{st}.jpg"
            if os.path.exists(pdf):
                if stale(pdf, jpg):
                    render(pdf, jpg, steps_dots=True)
                    made.append(jpg)
                previews[st] = jpg
        backs = {}
        for st in [SOURCE_STYLE] + other_styles:
            pdf = os.path.join(src, f"{p['id']}-{st}{vs(p)}-back.pdf")
            jpg = f"images/{p['id']}-back-{st}.jpg"
            if os.path.exists(pdf):
                if stale(pdf, jpg):
                    render(pdf, jpg)
                    made.append(jpg)
                backs[st] = jpg
        if backs and p.get('backs') != backs:
            p['backs'] = backs
            changed = True
        if previews and p.get('previews') != previews:
            p['previews'] = previews
            changed = True
    if changed:
        order = ['id', 'name', 'chefId', 'cuisine', 'version', 'type', 'price', 'description', 'thumbnail', 'preview', 'previews', 'backs', 'hidden']
        cat['products'] = [{k: p[k] for k in order if k in p} | {k: v for k, v in p.items() if k not in order} for p in cat['products']]
        with open('products.json', 'w', encoding='utf-8') as f:
            json.dump(cat, f, indent=2, ensure_ascii=False)
            f.write('\n')
    print(f"Previews made: {len(made)}{' (' + ', '.join(made) + ')' if made else ''}; products.json {'updated' if changed else 'unchanged'}")


if __name__ == '__main__':
    main()
