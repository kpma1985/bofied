# Local OIDC Mock for bofied

Zero-configuration OIDC provider for local development. Serves bofied's frontend AND provides OIDC endpoints on the same origin (port 15225) — no CORS issues, no external dependencies.

## Quick Start

```bash
cd contrib/local-oidc-mock
python3 server.py
```

Then open `http://localhost:15225/` — the bofied frontend loads with OIDC pre-configured.
Click "Log in" — the mock auto-approves, no password needed.

## Endpoints

| Path | Description |
|------|-------------|
| `/` | bofied frontend (static files) |
| `/.well-known/openid-configuration` | OIDC discovery |
| `/auth` | Authorization (auto-redirects with code) |
| `/token` | Token exchange (returns RS256 JWT) |
| `/jwks` | JSON Web Key Set |
| `/userinfo` | User info endpoint |

## Usage with bofied backend

```bash
bofied-backend \
  --oidcIssuer http://localhost:15225 \
  --oidcClientID bofied-local \
  --advertisedIP <your-ip>
```

## Security

This mock accepts **any** authorization request and returns valid tokens.
**Do not use in production or on public networks.**
