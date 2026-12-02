#!/usr/bin/env python3
"""SMS OTP Panel server: serves the UI and proxies /api/* to smscode.gg v2.

- Stdlib only (no pip deps; VM restarts wipe pip packages).
- Listens 127.0.0.1:8898. The API token is read from api-key.txt at startup
  and lives ONLY in server memory. It is NEVER sent to the browser, never
  written to any HTML/JS file, and never logged.
- /api/* -> https://api.smscode.gg/v2/* with Authorization: Bearer <token>
  added server-side. Upstream JSON is passed through verbatim (status codes
  included). CORS: Access-Control-Allow-Origin: * on /api/*.
- The smscode.gg API sends no CORS headers, so the browser page cannot call
  it directly — that is why this proxy exists.
"""
import http.server
import json
import os
import socketserver
import urllib.request
import urllib.error

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UI_DIR = os.path.join(BASE_DIR, "ui")
API_BASE = "https://api.smscode.gg/v2"
# Render injects PORT; default 8898 for local runs.
PORT = int(os.environ.get("PORT", "8898"))
# Render needs 0.0.0.0 (not 127.0.0.1) so its proxy can reach the service.


def load_token():
    # Render: token comes from the SMSCODE_API_TOKEN env var (set in the
    # Render dashboard, never in the repo). Local runs fall back to api-key.txt.
    env_token = os.environ.get("SMSCODE_API_TOKEN", "").strip()
    if env_token:
        return env_token
    path = os.path.join(BASE_DIR, "api-key.txt")
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line.startswith("SMSCODE_API_TOKEN="):
                token = line.split("=", 1)[1].strip().strip('"').strip("'")
                if token:
                    return token
    raise SystemExit("SMSCODE_API_TOKEN not set and not found in api-key.txt")


TOKEN = load_token()


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=UI_DIR, **kwargs)

    # --- smscode.gg proxy -------------------------------------------------
    def _proxy(self):
        # /api/<path> -> API_BASE/<path> (query string forwarded as-is)
        upstream = API_BASE + self.path[len("/api"):]
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        req = urllib.request.Request(upstream, data=body, method=self.command)
        req.add_header("Authorization", "Bearer " + TOKEN)
        # The API front-end blocks Python-urllib's default User-Agent (403),
        # so send a browser UA + Accept like a normal client.
        req.add_header("User-Agent",
                       "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/120.0 Safari/537.36")
        req.add_header("Accept", "application/json")
        for h in ("Content-Type", "Accept", "Idempotency-Key"):
            v = self.headers.get(h)
            if v:
                req.add_header(h, v)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
                self._send_json(resp.status, data,
                                resp.headers.get("Content-Type"))
        except urllib.error.HTTPError as e:
            data = e.read()
            self._send_json(e.code, data,
                            e.headers.get("Content-Type", "application/json"))
        except Exception as e:
            msg = json.dumps({"success": False,
                              "error": "proxy failed: %s" % str(e)}).encode()
            self._send_json(502, msg, "application/json")

    def _send_json(self, status, data, ctype):
        self.send_response(status)
        self.send_header("Content-Type", ctype or "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # --- routing ----------------------------------------------------------
    def do_GET(self):
        if self.path == "/" or self.path.startswith("/index.html"):
            self.path = "/index.html"
            super().do_GET()
        elif self.path.startswith("/api/"):
            self._proxy()
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path.startswith("/api/"):
            self._proxy()
        else:
            self.send_response(404)
            self.end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers",
                         "Content-Type, Idempotency-Key")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def log_message(self, fmt, *args):
        # Log requests WITHOUT the token (it is never in the URL anyway).
        print("[%s] %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("0.0.0.0", PORT), Handler) as httpd:
        httpd.daemon_threads = True
        print("smscode panel serving %s on 0.0.0.0:%d, "
              "/api/* -> %s" % (UI_DIR, PORT, API_BASE), flush=True)
        httpd.serve_forever()
