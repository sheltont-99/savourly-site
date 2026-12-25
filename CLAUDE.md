# Savourly

A recipe-card shop: chefs publish recipe cards, customers buy and print them. Full architecture in `SETUP.md` — read that for how the pieces fit together.

**Architecture diagram**: https://claude.ai/artifact/PpXRrURp7ZZ75LEBxi9fkw — three flows: Claude pushing content into the two repos below (which auto-deploy on push to `main`), a shopper browsing/paying (checkout Worker → Stripe → D1), and the owner reading orders via the admin Worker.

## Use these skills for this repo

- **savourly-product-manager** — adding, editing, re-pricing, hiding/unhiding or reordering recipe cards, recipe boxes or chefs; adding thumbnails and print PDFs.
- **savourly-recipe-card-pdf-creator** — turning a pasted recipe (text or image) into a Fine Dining print card.
- **savourly-system** — changes to checkout, the order log, reports, print-file links, Stripe payments or Cloudflare setup; fixing something broken; going live.

Reach for one of these first for anything matching its description, rather than editing `products.json` or the Cloudflare Workers by hand.

## New recipe card: all the print files, automatically

When a new recipe card is added for a chef (recipe text + photo), also make and publish its print files with the card maker in the private repo, not just the front: `python3 card-maker/make_cards.py <ID> --site ../savourly-site --publish` (run in `savourly-reports`, cloned next to this repo). It makes the front and the Chef Bio back, each at A5 (low res, `a5-recipes-low-res-files/`, used by the order log) and at A5 + 3 mm bleed (high res, `a5-recipes-high-res-files/`, for the print shop; nothing reads it). The back needs the chef's portrait on the site (`photo:` in `CHEFS`). Existing published fronts are never rebuilt (they may be hand-edited). A revised recipe keeps its ID and gets a version: `--version 2.0` makes `<ID>-<style>-v2.0.pdf` (never overwriting v1.0, which has no suffix); set `"version"` in `products.json`. Orders remember the version bought. Details: `savourly-reports/card-maker/README.md` and `SETUP.md`.

## Search: ingredients

The site search finds recipes by name and by ingredient. For that, every new recipe card's `products.json` entry needs an `"ingredients"` list (after `description`): plain ingredient names only, lower-case, no quantities or method (the full ingredient list is part of the paid card and stays private), plus obvious variants (e.g. `"strawberries"`, `"berries"`, `"yoghurt"`, `"yogurt"`). Cards without it still appear in search by name.

## Deleting anything: confirm twice

Before deleting anything on GitHub (files, folders, products, chefs, branches, repos, print PDFs, images, commit history, or anything else), ask the owner to confirm, then ask a second time and wait for a second, separate "yes". Only delete after both. This applies to every repo and every session, including scheduled runs: if the owner isn't there to confirm twice, don't delete. Hiding a product or chef is not deleting.

## Repos

- `sheltont-99/savourly-site` (this repo, public) — website, `products.json`, product images.
- `sheltont-99/savourly-reports` (private) — order reports, card-maker templates, print PDFs. Clone it next to this repo for anything involving print PDFs or previews.

## Branch

Develop on `claude/site-building-wytg19`, merge to `main` when ready. GitHub Pages serves `main` only — nothing is live until it's merged there.
