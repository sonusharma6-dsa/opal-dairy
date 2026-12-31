# Opal Dairy Website

Editorial farm-fresh dairy storefront (Milk, Ghee, Mawa) with an interactive 3D bottle, SQLite order storage, WhatsApp order handoff, and an owner admin dashboard.

## Run on your computer
```powershell
pip install -r requirements.txt
$env:ADMIN_PASSWORD='choose-a-long-password'; python app.py
```
- Shop: http://127.0.0.1:5000
- Owner Admin: http://127.0.0.1:5000/admin (any username, with `ADMIN_PASSWORD`)
- Health check: http://127.0.0.1:5000/health

Set the shop name, WhatsApp number (`91XXXXXXXXXX`), address, hours, and rates on `/admin`.

## Deploy online (Render Blueprint)
This repo includes `render.yaml` with a persistent disk at `/var/data/dairy.db`, HTTPS, `gunicorn`, and `/health`:
1. Push this repo to GitHub (or use the 1-click Render Blueprint link).
2. On Render, `DB_PATH` (`/var/data/dairy.db`) and `ADMIN_PASSWORD` (auto-generated) are configured automatically.
3. Visit `/admin` after deploy to confirm your shop details, WhatsApp number, and product rates.

## Deploy with Docker
```bash
docker build -t opal-dairy .
docker run -d -p 8000:8000 -e ADMIN_PASSWORD='choose-a-long-password' -v dairy_data:/data opal-dairy
```
