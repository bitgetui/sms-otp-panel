# SMS OTP Panel

Personal OTP panel for smscode.gg — buy Telegram (and other) OTP numbers from a
phone-friendly page. Shows ONLY active SIMs with stock, cheapest first.
Default buy policy is **best_success** (ranks by real OTP-delivery success);
cheapest SIMs often never send the code.

## How it works

- `server.py` — Python 3 **stdlib only** (no pip deps). Serves `ui/index.html`
  and proxies `/api/*` to `https://api.smscode.gg/v2/*`, adding the
  `Authorization: Bearer` header server-side. The browser never sees the token
  (the smscode.gg API sends no CORS headers, so the page cannot call it
  directly — that is why the proxy exists).
- `ui/index.html` — single-file UI: live balance (USD + Rp), service/country
  pickers (defaults Telegram / Bangladesh), active-only product list, buy flow,
  live active-order panel (5s polling, OTP in big text, countdown, resend /
  finish / cancel), last-20 order history.
- Listens on `0.0.0.0:$PORT` (Render injects `PORT`; default 8898 locally).

## Deploy on Render (free web service)

1. **Push this repo to GitHub** (account `bitgetui` — the non-suspended one):
   ```bash
   cd repo
   git init
   git add .
   git commit -m "SMS OTP Panel"
   git branch -M main
   git remote add origin https://github.com/bitgetui/sms-otp-panel.git
   git push -u origin main
   ```
   (Create the empty repo `sms-otp-panel` on github.com/bitgetui first, or
   use `gh repo create sms-otp-panel --public --source=. --push` if `gh` is
   logged in as bitgetui.)
2. **Render dashboard** → **New +** → **Blueprint** → connect the repo.
   `render.yaml` creates the free web service `sms-otp-panel`
   (`python server.py`, no build step).
   (Or: New + → Web Service → pick the repo manually with the same settings.)
3. **Set the secret:** in the service → **Environment** → add
   `SMSCODE_API_TOKEN` = the value from `~/workspace/smscode-platform/api-key.txt`
   (the `SMSCODE_API_TOKEN=...` line). Never commit it — `render.yaml` uses
   `sync: false` so the value lives only in the Render dashboard.
4. **Deploy.** Render gives a URL like
   `https://sms-otp-panel.onrender.com` — open it on the phone and use it.
5. **Free-plan notes:** 512 MB RAM; the service spins down after ~15 min idle,
   so the first load after a pause takes ~30–60 s to wake up. No card needed.

## Run locally (testing only)

```bash
cd /path/to/repo   # or the parent smscode-platform dir
SMSCODE_API_TOKEN="$(grep '^SMSCODE_API_TOKEN=' ../api-key.txt | cut -d= -f2-)" \
  PORT=8898 python3 server.py
# then open http://127.0.0.1:8898/
```

(If `SMSCODE_API_TOKEN` is unset, the server falls back to reading
`api-key.txt` next to `server.py` — local testing only; the repo copy has no
such file and `.gitignore` blocks it.)
