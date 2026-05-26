#!/usr/bin/env python3
"""Minimal OIDC mock server for local development of bofied.
No external dependencies, no credentials needed.
Generates RS256-signed JWTs using openssl.
"""
import json, base64, time, os, subprocess
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote
from socketserver import ThreadingMixIn

BASE = os.path.dirname(os.path.abspath(__file__))
ISSUER = "http://localhost:15225"
CLIENT_ID = "bofied-local"

# Generate RSA keypair on first run
import subprocess
if not os.path.exists(f"{BASE}/private.pem"):
    subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-out", f"{BASE}/private.pem",
                    "-pkeyopt", "rsa_keygen_bits:2048"], check=True)
    subprocess.run(["openssl", "rsa", "-in", f"{BASE}/private.pem", "-pubout",
                    "-out", f"{BASE}/public.pem"], check=True)

def get_jwk():
    out = subprocess.check_output(
        ["openssl", "rsa", "-in", f"{BASE}/public.pem", "-pubin", "-modulus", "-noout"],
        stderr=subprocess.DEVNULL).decode()
    n_b64u = base64.urlsafe_b64encode(bytes.fromhex(out.strip().replace("Modulus=",""))).rstrip(b"=").decode()
    e_b64u = base64.urlsafe_b64encode((65537).to_bytes(3,'big')).rstrip(b"=").decode()
    return {"kty":"RSA","use":"sig","alg":"RS256","kid":"mock-key","n":n_b64u,"e":e_b64u}

JWKS = {"keys":[get_jwk()]}

def b64url_encode(data): return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def sign_jwt(payload):
    h = json.dumps({"alg":"RS256","typ":"JWT","kid":"mock-key"}, separators=(",",":"))
    p = json.dumps(payload, separators=(",",":"))
    si = f"{b64url_encode(h.encode())}.{b64url_encode(p.encode())}"
    sig = subprocess.run(["openssl","dgst","-sha256","-sign",f"{BASE}/private.pem"],
        input=si.encode(),capture_output=True).stdout
    return f"{si}.{b64url_encode(sig)}"

def make_token():
    now = int(time.time())
    p = {"iss":ISSUER,"sub":"dev","aud":CLIENT_ID,"exp":now+3600,"iat":now,
         "email":"dev@localhost","name":"Developer"}
    return {"access_token":sign_jwt(p),"token_type":"Bearer","expires_in":3600,"id_token":sign_jwt(p)}

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.dirname(BASE), **kwargs)

    def _json(self, data, code=200):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _redirect(self, url):
        self.send_response(302)
        self.send_header("Location", url)
        self.end_headers()

    def do_GET_oidc(self, path):
        qs = parse_qs(urlparse(self.path).query)
        if path == "/.well-known/openid-configuration":
            self._json({"issuer":ISSUER,"authorization_endpoint":f"{ISSUER}/auth",
                "token_endpoint":f"{ISSUER}/token","userinfo_endpoint":f"{ISSUER}/userinfo",
                "jwks_uri":f"{ISSUER}/jwks","response_types_supported":["code"],
                "subject_types_supported":["public"],"id_token_signing_alg_values_supported":["RS256"],
                "scopes_supported":["openid","email","profile"],
                "token_endpoint_auth_methods_supported":["none"]})
            return True
        elif path == "/jwks": self._json(JWKS); return True
        elif path == "/userinfo":
            self._json({"sub":"dev","email":"dev@localhost","name":"Developer"}); return True
        elif path == "/auth":
            ru = qs.get("redirect_uri",["http://localhost:15225/"])[0]
            st = qs.get("state",[""])[0]
            sep = "&" if "?" in ru else "?"
            self._redirect(f"{ru}{sep}code=mock-code&state={quote(st or '','')}"); return True
        return False

    def do_POST_oidc(self, path):
        if path == "/token": self._json(make_token()); return True
        return False

    def do_GET(self):
        path = urlparse(self.path).path
        if not self.do_GET_oidc(path):
            super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        if not self.do_POST_oidc(path):
            super().do_POST()

class ThreadedServer(ThreadingMixIn, HTTPServer): daemon_threads = True

if __name__ == "__main__":
    print(f"bofied local OIDC mock: {ISSUER}")
    ThreadedServer(("127.0.0.1", 15225), Handler).serve_forever()
