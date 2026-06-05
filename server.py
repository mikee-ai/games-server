#!/usr/bin/env python3
"""Static file server for ~/games + shared high-score API (/api/scores) + games list (/api/games)."""
import json, os, re, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

DOCROOT = '/home/mikeeshattuk/games'
DATA    = '/home/mikeeshattuk/games-server/scores.json'
LOCK    = threading.Lock()
MAX_SCORE = 100000

def load_scores():
    try:
        with open(DATA) as f:
            s = json.load(f)
            return s if isinstance(s, list) else []
    except Exception:
        return []

def save_scores(s):
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    tmp = DATA + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(s, f)
    os.replace(tmp, DATA)

def clean_initials(x):
    x = ''.join(c for c in str(x).upper() if c.isalnum())[:3]
    return x or '???'

def title_of(path):
    try:
        with open(path, encoding='utf-8', errors='ignore') as f:
            head = f.read(4096)
        m = re.search(r'<title>(.*?)</title>', head, re.I | re.S)
        return m.group(1).strip() if m else None
    except Exception:
        return None

def list_games():
    games = []
    root = os.path.join(DOCROOT, 'index.html')
    if os.path.isfile(root):
        games.append({'name': title_of(root) or 'Home', 'url': '/'})
    for name in sorted(os.listdir(DOCROOT)):
        d = os.path.join(DOCROOT, name)
        if name.startswith('.') or not os.path.isdir(d):
            continue
        idx = os.path.join(d, 'index.html')
        if os.path.isfile(idx):
            games.append({'name': title_of(idx) or name, 'url': '/' + name + '/'})
    return games

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=DOCROOT, **k)
    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    def do_GET(self):
        p = self.path.split('?')[0]
        if p == '/api/scores':
            return self._json(load_scores())
        if p == '/api/games':
            return self._json(list_games())
        return super().do_GET()
    def do_POST(self):
        if self.path.split('?')[0] != '/api/scores':
            return self.send_error(404)
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if n <= 0 or n > 2000:
                raise ValueError('len')
            data = json.loads(self.rfile.read(n) or b'{}')
            initials = clean_initials(data.get('i', ''))
            score = max(0, min(MAX_SCORE, int(data.get('s', 0))))
        except Exception:
            return self._json({'error': 'bad request'}, 400)
        with LOCK:
            s = load_scores()
            s.append({'i': initials, 's': score})
            s.sort(key=lambda e: e.get('s', 0), reverse=True)
            s = s[:3]
            save_scores(s)
        return self._json(s)
    def log_message(self, *a):
        pass

if __name__ == '__main__':
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    ThreadingHTTPServer(('127.0.0.1', 8123), H).serve_forever()
