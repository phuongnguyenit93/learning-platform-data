# Preventing Development Configurations Such as Debug or Source Mounts from Entering Real Environments in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Multi-environment Management  
> **Lesson:** Preventing Development Configurations Such as Debug or Source Mounts from Entering Real Environments

## Learning Objectives

After this lesson, you can:

1. Identify **development-only configurations**: debug mode, hot reload, source bind mounts, published debug ports, interactive shells, Docker socket, elevated privileges, and sensitive logging.
2. Design **a safe base Compose file** and enable dev conveniences solely through explicitly chosen override files, rather than putting debug settings in the default configuration and trying to "turn them off" later.
3. Distinguish `-f` file merge order, conditionally auto-loaded `compose.override.yaml`, `COMPOSE_FILE`, `--env-file`, project names, and service profiles.
4. Understand **Compose merge rules**: mappings can override by key, whereas mount/port lists follow merge rules; a prod file **does not automatically remove** bind mounts or ports from an earlier dev file.
5. Evaluate the final model via `docker compose config` and automatically **block deployment** with a JSON-checking script exiting non-zero if development traces remain.
6. Build and operate a Python API → PostgreSQL lab behind an Nginx gateway, with networks, named volumes, file secrets, healthchecks, and assertion-based smoke tests.
7. Compare `dev` against `prod-preview`: identical HTTP functionality while debug endpoints, source binds, runtime builds, and published host ports appear only in dev.
8. Distinguish development images from built/tested/digest-pinned release images; never rely on host-mounted source code to run production images.
9. Isolate project names, volumes, secrets, Docker contexts, and CI permissions so dev users cannot accidentally touch real resources.
10. Follow a pre-deploy verification runbook, rollback procedure, merge troubleshooting steps, and remediation when debug/secrets leak.

## 1. Why "Works in Dev" Is Not Production Readiness

During development, the following choices are convenient:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "true"
    volumes:
      - ./api:/app
    ports:
      - "8000:8000"
~~~

However, carrying this exact setup into an environment holding real data introduces serious risks:

- Debug endpoints, stack traces, or interactive debuggers can expose sensitive information.
- The `./api:/app` bind mount makes the container depend on **source code on the host**, which may differ from the tested image, be writable, and easily cause drift.
- `8000:8000` can publish across multiple host interfaces by default, bypassing designed reverse proxies, TLS, or authentication.
- A `--reload` process can auto-restart when files change, dropping in-flight requests or obscuring which code version actually ran.
- Developers may accidentally mount `.env`, SSH keys, credentials, the Docker socket, or user home directories into containers.
- Production stops being reproducible solely from **image digest + reviewed configuration** if host source code masks code inside the image.

**Principle:** production must run from a verified artifact with **minimal, safe-by-default configuration**. Dev conveniences are added only by explicit selection and must never ride along silently with deployments.

### Two error sources to separate

1. **Configuration content errors:** the final file enables `APP_DEBUG=true`, source mounts, unintended host ports, or `privileged`.
2. **File/target selection errors:** the deploy command accidentally included `compose.dev.yaml`, chose the wrong Docker context, wrong project name, wrong env file, or pointed dev secrets/volumes at production.

Reviewing individual files in isolation **fails to catch both error classes**. Inspect **the effective post-merge model**, then verify **the target platform receiving commands**.

## 2. Three-Layer Design: Safe Base, Dev Overlay, Prod Overlay

An easily controllable strategy:

~~~text
compose.yaml            # Service graph and safe defaults
compose.dev.yaml        # DEV conveniences only: local build, debug, binds, host ports
compose.prod.yaml       # Configuration for production/release
env/dev.env             # Dev interpolation values, NO real secrets
env/prod-preview.env    # Release-preview interpolation values, NO real secrets
~~~

### Scope of each layer

| Component | Base `compose.yaml` | Dev overlay | Prod overlay |
| --- | --- | --- | --- |
| API image | Image ref via required variable | Local build, dev tag | Pre-built release artifact |
| `APP_ENV` | `production` | `development` | `production` |
| `APP_DEBUG` | `false` | `true` | `false` |
| Source bind mount | **None** | Only editable source files | **None** |
| Runtime deploy `build` | **None** | Present for API/proxy | **None** |
| Host `ports` | **None** | Loopback-only for dev | **None** in internal preview |
| Secrets | File paths only, scoped per service | Dev secret | Separate release secret |
| Database | Named volume and backend network | Dev project/volume | Separate production project/volume |
| Healthchecks | Present | Inherited | Inherited |
| API root filesystem | Read-only | Inherited | Inherited |
| Smoke tests | One-off `test` profile | Verifies debug exists | Verifies debug does not exist |

**Key mindset:** the production file's job is not to "clean up bad things" from the dev overlay, because **the dev overlay must never enter the production Compose model in the first place**.

### Configuration path diagram

~~~mermaid
flowchart TD
    B["compose.yaml<br/>safe baseline"] --> D["Select -f compose.yaml<br/>-f compose.dev.yaml"]
    B --> P["Select -f compose.yaml<br/>-f compose.prod.yaml"]
    D --> DD["docker compose config<br/>DEV model"]
    P --> PP["docker compose config --format json<br/>PROD model"]
    PP --> G{"Production guardrail pass?"}
    G -->|"No"| STOP["BLOCK deploy<br/>fix configuration"]
    G -->|"Yes"| DEPLOY["Run release image<br/>on right context/project"]
~~~

**There is no arrow from the dev overlay to the production model.** If a pipeline contains that arrow, it is a blocking defect rather than a normal situation for a prod override to fix.

## 3. Compose Loading Paths That Easily Cause Confusion

### 3.1. Running without `-f`

In standard Compose versions, running in a project directory **without specifying `-f`** makes Compose look for standard files like `compose.yaml` and automatically load `compose.override.yaml` if present. This is convenient in dev yet **dangerous if a default override holds debug/mounts** and the same directory is used in deployments.

Therefore this lab names the file **`compose.dev.yaml`** instead of `compose.override.yaml` so dev must be chosen explicitly.

### 3.2. Selecting the exact file list with `-f`

Dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Prod:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Passing explicit `-f` flags defines both the file set and merge order. **Never include `compose.dev.yaml` in production commands.**

If `COMPOSE_FILE` exists in the environment, understand how the CLI interprets it. In CI, **lock down explicit `-f` commands and validate the final model** instead of assuming the shell is clean.

### 3.3. Later files have precedence, yet do not wipe everything out

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml config
~~~

At first glance it looks like "prod at the end will win." Yet that holds **only for properties whose merge semantics allow overriding**.

For example:

- Mapping key `environment.APP_DEBUG` can be overwritten by the later file to `false`.
- `ports` and `volumes` have their own merge/uniqueness rules; bind mounts or host ports from the dev file **can remain active** if the prod file stays silent on them.
- `build` from dev can stay in the model even when prod specifies `image`.
- `privileged`/`cap_add`/`security_opt` introduced by an earlier file can remain active unless explicitly disabled per merge rules.

Therefore **never treat "prod last" as a security control**.

### 3.4. `--env-file` does not select Compose files

~~~bash
docker compose --env-file env/prod-preview.env \
  -f compose.yaml -f compose.prod.yaml config
~~~

`--env-file` supplies values for **interpolation** such as `${API_IMAGE}` and `${DB_PASSWORD_FILE}`. It **does not strip out** services, ports, volumes, or debug settings declared in any merged Compose file.

Distinguish:

- `.env`/`--env-file`: CLI interpolation source.
- `services.api.env_file`: injects variables into the container environment.
- `services.api.environment`: configures the container environment.
- `secrets`: provisions secret files to services that need to read them.

Never put passwords in `env_file` and treat it as a secret store. Never assume `APP_ENV=production` in an env file automatically overrides literal `APP_DEBUG: "true"` declared in an overlay.

### 3.5. `-p` separates namespaces, not security

~~~bash
docker compose -p multi_env_dev ...
docker compose -p multi_env_prod_preview ...
~~~

Project names separate Compose resources like containers/networks/named volumes under default naming. Still:

- Both projects share **host ports** on the same Docker Engine.
- Users with high Docker daemon privileges can act on both.
- External volumes/networks or fixed `name:` fields can cause unintended sharing.
- Different projects do not mean different hosts, cloud accounts, secret stores, or failure domains.

Real production must be separated via **permissions, accounts/hosts/contexts, secret scopes, and policies**, not just changing `-p`.

## 4. Understand Compose Merging Before Writing Guardrails

### 4.1. `environment` mappings usually merge by key

Dev file:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "true"
      APP_ENV: development
~~~

Prod file:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "false"
      APP_ENV: production
~~~

When merging dev then prod, those two keys take prod values. Yet **that does not prove other dev attributes were removed**.

### 4.2. Volumes and ports are not simple "replace entire array"

Dev:

~~~yaml
services:
  api:
    volumes:
      - ./api/app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:18000:8000"
~~~

Prod writes only:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "false"
~~~

After merging, dev binds and host ports can **still remain** in the effective model. Even setting `volumes: []` in another overlay is not a portable removal method due to special sequence merge rules.

Compose offers YAML tags like `!reset` or `!override` in supported versions; however, semantics/compatibility depend on the Compose plugin. If a pipeline must handle complex inheritance, **verify the version and final model**. The preferred approach remains **never merging the dev overlay into production**.

### 4.3. Relative paths must be interpreted consistently

With multiple `-f` files, relative paths for bind mounts/build contexts follow Compose path rules, usually relative to **the first Compose file/project directory** in the file set. Never assume `./api` is always relative to an overlay's own folder when placed in a subdirectory.

Run commands from the designated directory and check `docker compose config` to verify real source paths.

### 4.4. Inspect the final model, not just a diff of two YAML files

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml config
~~~

In real pipelines, **never post the raw model to public logs** if the Compose file holds sensitive environments, private paths, or protected infrastructure details. `config --quiet` checks syntax; `config --format json` lets scripts enforce policies without printing the full model.

## 5. Checklist of "Dev Smells" to Block

| Config smell | Why risky in real environments? | How to manage |
| --- | --- | --- |
| `APP_DEBUG=true`, `FLASK_DEBUG=1`, `NODE_ENV=development` | Error details, debug endpoints, non-release behavior | Fail in production guard |
| `--reload`, `--inspect`, `debugpy`, `pdb` in `command`/`entrypoint` | Interactive debugging, restarts, debugger ports | Forbidden in release runtime |
| `volumes: ./src:/app` | Host source masks tested image | Ban source binds in production |
| `develop.watch` | Dev file sync/hot reload | Ban in production models |
| `ports: ["0.0.0.0:8000:8000"]` | Bypasses gateway/auth or widens public exposure | Only controlled ingress gets host ports |
| `stdin_open: true`, `tty: true` for app servers | Unneeded shell/dev workflows in releases | Disabled by default |
| `privileged: true`, unnecessary `cap_add` | Broadly expands Linux capabilities | Deny by default; reviewed exceptions only |
| Docker socket bind mount | Can let container control Docker daemon | Never use without extreme justification |
| `network_mode: host` or `pid: host` | Breaks/widens namespace sharing | Allow only with explicit approval |
| `build: ./api` in production deploy | Image can rebuild outside tested pipeline | Deploy signed/pinned image artifacts |
| `image: app:latest` | Mutable tag, breaks exact artifact traceability | Use release versions/digests |
| Raw `.env`/secret files mounted | Exposes credentials from host and container | Secret store / scoped runtime files |
| Unfiltered `debug/trace` logging | Can log request headers/tokens/SQL | Production logging with redaction |
| Global volume/project names shared across dev/prod | Shared or miswritten databases | Clear namespaces and ownership |

**Not every bind mount is wrong in production:** managed read-only config/certificate mounts under policy have valid uses. Still, this lab **bans all bind mounts in the release-preview model** for a simple, verifiable invariant; real projects can allowlist reviewed exceptions by mount target/source.

## 6. Blocking Debug in Both Configuration and Application

### 6.1. One flag is not enough

Setting:

~~~yaml
environment:
  APP_DEBUG: "false"
~~~

is necessary yet insufficient if:

- `command` still contains `--inspect=0.0.0.0:9229` or `--reload`.
- The container still publishes a debug port.
- Application code still exposes unauthenticated diagnostic endpoints.
- Debug/auto-reload server packages remain bundled in the release image.
- Logs still dump request headers or environment variables.
- The proxy still routes to `/debug` unexpectedly.
- A service mounts the Docker socket or host source.

Production requires **combining** runtime flags, image contents, networks/ports, identities, and endpoint tests.

### 6.2. Fail fast inside the application

Python example:

~~~python
APP_ENV = os.getenv("APP_ENV", "production")
APP_DEBUG = os.getenv("APP_DEBUG", "false").lower() in {
    "1", "true", "yes", "on"
}

if APP_ENV in {"production", "staging"} and APP_DEBUG:
    raise RuntimeError("Debug mode is forbidden in protected environments")
~~~

This prevents one class of misconfiguration. Yet if someone sets `APP_ENV=development` in production, this check stops protecting you. **Do not rely on app checks as the sole defense**; pair them with CI Compose-model policy checks and separated deployment permissions.

### 6.3. Never return secrets on debug endpoints

A development endpoint should return only **non-sensitive** info:

~~~json
{"environment":"development","debug":true}
~~~

Never return full `os.environ`, password-bearing database URLs, internal tokens, private keys, sensitive stack traces, or filesystem paths. The lab uses a simple debug endpoint solely to prove the difference between two environments.

## 7. Source Bind Mounts: Dev Convenience vs. Production Risk

### 7.1. Dev mounts only editable files

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./api/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
~~~

Bind mounts let containers read host file edits during development. `read_only: true` stops the container process from modifying the file under standard mount semantics, yet **does not stop the host from changing it**; the image is no longer the sole source of running code.

`create_host_path: false` prevents silently creating an empty host path on source typos in supported versions.

### 7.2. Bind mounts do not equal auto-reload

If a Python server already imported the code and lacks a watcher, changing `app.py` on the host does not force the running process to pick up new code. Dev may require restarting the service or using a reload-enabled dev server. **Never bring `--reload`/watchers to production just because they were handy on a laptop.**

### 7.3. Supply-chain and drift risks

Source binds in production can cause:

- Two hosts running different code under the same image tag.
- Running code diverging from what was built, scanned, signed, or tested.
- Host compromise/edits altering runtime outside the deploy pipeline.
- Host-only imports/files missing inside the image.
- Backup/mount permission mismatches across Linux, Docker Desktop, and CI runners.

The release goal is **an image containing the exact runnable code**, never depending on `./api` on an operator's host.

### 7.4. Never mount the Docker socket for debugging

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
~~~

This is not an "ordinary source mount." A container with the Docker socket can interact with the daemon at very high privilege in many setups. Keep it out of both dev and production unless a specific threat model and design require it.

## 8. Release Images Must Be Separate Artifacts

### 8.1. Building in dev and deploying releases are separate phases

Dev overlay may use:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Production deployment should pick an image built/tested in CI, stored in a trusted registry, and referenced by **verified digest** when immutability is required:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<verified-real-digest>
~~~

This line illustrates syntax only. Placeholder `<verified-real-digest>` **is not runnable**; never invent digests. In the prod-preview lab we use local tag `release-preview` so no registry is needed. **That tag is not equivalent to a real production digest-pinning policy.**

### 8.2. Watch out for leftover `build` after merging

If you run:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml up --build
~~~

the model may still retain `build` added by the dev overlay. Even if the final `image` is a release tag, `up --build` can rebuild from local source, breaking image promotion.

Production guards must **reject any `build` key in service models**, not just inspect image tags.

### 8.3. Keep secrets out of images

Never write:

~~~dockerfile
ARG DB_PASSWORD
ENV DB_PASSWORD=$DB_PASSWORD
RUN echo "$DB_PASSWORD" > /app/password.txt
~~~

Tokens/passwords can persist in layers, image configs, build caches, logs, and artifacts. Use runtime file secrets for services and BuildKit build secrets for genuine build-time needs per environment policy.

## 9. Multi-Environment Lab: Complete Structure

The lab creates **two separate Compose projects** on the same Engine for practice — not a security model for real production.

~~~text
workspace/
├── multi-env-guard-lab/
│   ├── compose.yaml
│   ├── compose.dev.yaml
│   ├── compose.prod.yaml
│   ├── .gitignore
│   ├── env/
│   │   ├── dev.env
│   │   └── prod-preview.env
│   ├── api/
│   │   ├── Dockerfile
│   │   ├── .dockerignore
│   │   └── app.py
│   ├── proxy/
│   │   ├── Dockerfile
│   │   └── default.conf
│   ├── scripts/
│   │   └── check_prod_compose.py
│   └── secrets/
│       └── dev_db_password.txt
└── multi-env-private/
    └── preview_db_password.txt
~~~

Variables and secret files are separated:

- Dev uses `secrets/dev_db_password.txt` strictly for learning, inside a `.gitignore`-ignored folder.
- Prod-preview uses a secret source **outside the repository**: `../multi-env-private/preview_db_password.txt`.
- Files in `env/` **contain only image refs, secret paths, and non-sensitive ports**, never passwords.
- Both projects share logical volume key `pg_data` yet get **distinct Docker volume names** via distinct `-p` names.

### 9.1. Create the structure on Bash/Zsh

From `workspace`:

~~~bash
mkdir -p multi-env-guard-lab/api multi-env-guard-lab/proxy
mkdir -p multi-env-guard-lab/env multi-env-guard-lab/scripts
mkdir -p multi-env-guard-lab/secrets multi-env-private

printf '%s' 'dev-only-do-not-reuse' \
  > multi-env-guard-lab/secrets/dev_db_password.txt

printf '%s' 'preview-only-do-not-reuse' \
  > multi-env-private/preview_db_password.txt

chmod 0700 multi-env-private
chmod 0600 multi-env-private/preview_db_password.txt

cd multi-env-guard-lab
~~~

On native Linux, `0600` permissions interact with file-backed secret mounts depending on UID/container runtime; the official PostgreSQL image entrypoint reads the password during init. **If permissions fail, check process UID/owner/mount instead of `chmod 777`.** On Windows/macOS Docker Desktop, ACL/file-sharing semantics differ from Linux; verify in practice.

### 9.2. Create files in PowerShell

~~~powershell
New-Item -ItemType Directory -Force multi-env-guard-lab\api | Out-Null
New-Item -ItemType Directory -Force multi-env-guard-lab\proxy | Out-Null
New-Item -ItemType Directory -Force multi-env-guard-lab\env | Out-Null
New-Item -ItemType Directory -Force multi-env-guard-lab\scripts | Out-Null
New-Item -ItemType Directory -Force multi-env-guard-lab\secrets | Out-Null
New-Item -ItemType Directory -Force multi-env-private | Out-Null

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "multi-env-guard-lab\secrets\dev_db_password.txt"),
  "dev-only-do-not-reuse",
  (New-Object System.Text.UTF8Encoding($false))
)
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "multi-env-private\preview_db_password.txt"),
  "preview-only-do-not-reuse",
  (New-Object System.Text.UTF8Encoding($false))
)

# Before using real values, inspect and restrict ACLs per policy.
icacls multi-env-private
Set-Location multi-env-guard-lab
~~~

This creates **BOM-free** demo files. PowerShell does not enforce Linux `0600` modes; for real credentials, configure proper NTFS ACLs/runner identities. Never store real credentials in source or history.

### 9.3. `.gitignore`

~~~gitignore
secrets/
.env
.env.*
__pycache__/
*.pyc
*.key
*.pem
~~~

If `env/dev.env` or `env/prod-preview.env` contain no secrets, they may be committed after review, but **never** commit secret files. `.gitignore` does not scrub previously tracked secrets from Git history; if a credential was ever committed, revoke/rotate it.

## 10. Python API: Controlled Debug Endpoint

### 10.1. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

This Dockerfile serves both dev and release-preview labs; no interactive debugger is installed. Runtime executes non-root and needs no code writes. In real production, use scanned/tested, digest-pinned images instead of local tags.

`api/.dockerignore`:

~~~dockerignore
.git
.env
.env.*
secrets/
__pycache__/
*.pyc
*.key
*.pem
~~~

### 10.2. `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_ENV = os.getenv("APP_ENV", "production").strip().lower()
APP_DEBUG = os.getenv("APP_DEBUG", "false").strip().lower() in {
    "1", "true", "yes", "on"
}
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))

# Defense in depth: refuse to enable debug when APP_ENV is declared protected.
if APP_ENV in {"production", "staging"} and APP_DEBUG:
    raise RuntimeError("Refusing to run debug in a protected environment")


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/live":
            self.send_json(200, {"service": "api", "live": True})
        elif self.path == "/ready":
            db_ok = database_tcp_ready()
            self.send_json(
                200 if db_ok else 503,
                {"service": "api", "ready": db_ok},
            )
        elif self.path == "/":
            self.send_json(200, {"service": "api", "message": "hello"})
        elif self.path == "/debug/config" and APP_DEBUG:
            # Never expose credentials, environment dumps, or stack traces.
            self.send_json(
                200,
                {"environment": APP_ENV, "debug": True},
            )
        else:
            self.send_json(404, {"error": "not found"})


if __name__ == "__main__":
    print(
        f"API starting env={APP_ENV} debug_enabled={APP_DEBUG}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Two layers of protection in code:**

1. The debug endpoint responds only when `APP_DEBUG` is enabled.
2. Protected environment labels cause the app to fail fast if debug is enabled.

Still, an app check can be bypassed if `APP_ENV=development` slips into prod. The **final-model inspection** in section 17 must catch this independently.

### 10.3. Limitation of readiness in the lab

`/ready` checks only TCP connectivity to `db:5432`. It does not authenticate to PostgreSQL or check schemas. Confirming real system readiness requires SQL/transaction checks with valid credentials. The lab adds a `db-smoke` service testing SQL auth in section 13.

## 11. Nginx Proxy: Config Inside Image, No Prod Bind Mounts

### 11.1. `proxy/Dockerfile`

~~~dockerfile
FROM nginx:1.28-alpine

COPY default.conf /etc/nginx/conf.d/default.conf
~~~

The `proxy` image already contains the required Nginx config. Since the base Compose file **does not bind mount** `default.conf`, production-preview never depends on a host-edited Nginx config.

### 11.2. `proxy/default.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    resolver 127.0.0.11 valid=5s ipv6=off;

    location = /healthz {
        default_type text/plain;
        return 200 "proxy-ok\n";
    }

    location / {
        set $api_backend "api:8000";
        proxy_pass http://$api_backend;
        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Here Nginx resolves Docker service `api` over the `frontend` network. It can re-resolve `api` per the lab's resolver/cache config; this **does not guarantee** active health checking or zero-downtime rollouts.

`/healthz` reflects **proxy** health, not API/DB readiness. Smoke tests additionally query `/ready` through the proxy.

## 12. Base File `compose.yaml`: Zero Dev Traces

~~~yaml
name: multi_env_guard_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: "${API_IMAGE:?API_IMAGE must be set}"
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    environment:
      APP_ENV: production
      APP_DEBUG: "false"
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s

  proxy:
    image: "${PROXY_IMAGE:?PROXY_IMAGE must be set}"
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    environment:
      EXPECT_DEBUG: "false"
    command:
      - python
      - -c
      - |
        import json
        import os
        import urllib.error
        import urllib.request

        BASE = "http://proxy"

        def get_json(path):
            try:
                with urllib.request.urlopen(BASE + path, timeout=5) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(exc.read().decode("utf-8"))

        status, ready = get_json("/ready")
        assert status == 200 and ready.get("ready") is True
        status, result = get_json("/")
        assert status == 200 and result.get("message") == "hello"

        status, result = get_json("/debug/config")
        expect_debug = os.environ.get("EXPECT_DEBUG", "false") == "true"
        if expect_debug:
            assert status == 200 and result.get("debug") is True
        else:
            assert status == 404, "Debug endpoint leaked into release"

        print("PASS HTTP readiness, payload, debug policy")
    networks:
      - frontend
    depends_on:
      proxy:
        condition: service_healthy

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -h db -U app -d appdb \
          -c "SELECT current_database();")"
        test "$$result" = "appdb" || {
          echo "FAIL SQL assertion" >&2
          exit 1
        }
        echo "PASS authenticated SQL assertion"
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE must be set}"
~~~

### 12.1. What is intentionally **absent** from the base file

- No `build` on API/proxy.
- No bind mounts for `./api`, `./proxy`, or the Docker socket.
- No published `ports` on API, DB, or proxy.
- No `develop.watch`, `stdin_open`, `tty`, `privileged`, `cap_add`.
- No raw passwords in `environment`; only the `POSTGRES_PASSWORD_FILE` path.
- No `debug=true` or dev-server commands.
- No project-specific host path directly attaching PostgreSQL data; Compose manages the volume.

### 12.2. Networks and volumes

~~~mermaid
flowchart LR
  C["smoke<br/>test profile"] -->|"proxy:80"| P["proxy"]
  P -->|"api:8000 on frontend"| A["api"]
  A -->|"db:5432 on backend"| D["db"]
  D --> V[("pg_data<br/>named volume")]
  S["db_password file secret"] --> D
  S --> T["db-smoke<br/>test profile"]
~~~

`backend.internal: true` helps isolate topology yet does not replace DB authentication or firewalls. The API sitting on both `frontend`/`backend` bridges them **at the application layer**. PostgreSQL still needs secrets, right target volumes, and separate backups.

### 12.3. Healthchecks do not replace smoke tests

- `db` uses `pg_isready`, reflecting the listener without verifying full authentication/schemas.
- `api` uses `/ready`, probing DB TCP without running real SQL.
- `proxy` uses `/healthz`, reflecting only the Nginx process.
- `smoke` verifies HTTP and **debug endpoint status**.
- `db-smoke` authenticates to the DB over the network using the password file and asserts SQL output.

## 13. Dev Overlay: `compose.dev.yaml`

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      APP_ENV: development
      APP_DEBUG: "true"
    volumes:
      - type: bind
        source: ./api/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${DEV_API_PORT:-18000}:8000"

  proxy:
    build:
      context: ./proxy
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:${DEV_HTTP_PORT:-18088}:80"

  smoke:
    environment:
      EXPECT_DEBUG: "true"
~~~

### 13.1. Only dev gets build/source binds/host ports

These are **intentionally chosen development features**:

- Build API/proxy from local source to test edits.
- Mount `api/app.py` read-only; if editing code after Python starts, a restart may be needed since there is no default watcher.
- Publish API port 18000 separately **on host loopback** for direct testing.
- Publish proxy port 18088 **on host loopback** for testing through Nginx.
- Enable `/debug/config` returning only non-sensitive mock info.
- Dev smoke test **expects** the debug endpoint to exist.

### 13.2. Never use this file in production

Just one accidental flag:

~~~bash
-f compose.dev.yaml
~~~

in a release pipeline can carry over source binds, builds, host ports, and debug flags. A trailing prod file **is not guaranteed to remove** them.

## 14. Prod Overlay: `compose.prod.yaml`

~~~yaml
services:
  db:
    restart: unless-stopped
    stop_grace_period: 30s

  api:
    environment:
      APP_ENV: production
      APP_DEBUG: "false"
    restart: unless-stopped
    stop_grace_period: 20s

  proxy:
    restart: unless-stopped

  smoke:
    environment:
      EXPECT_DEBUG: "false"
~~~

This file adds required operational policies/runtime knobs. It **contains no logic to strip dev binds/ports**, because production workflows compose strictly from `compose.yaml` and `compose.prod.yaml`.

### 14.1. Distinguishing prod-preview from real production

The `prod-preview` lab runs on the same local Docker Engine and **publishes zero host ports**. It primarily proves the release config **has no debug, source mounts, or builds**; the smoke client inside the Docker network calls `http://proxy`.

Real Internet-facing production needs ingress/LB, TLS, firewalls, monitoring, and appropriate publishing policies; those components must be designed and tested separately. Omitting host ports in the lab **is not a direct Internet deployment blueprint**.

### 14.2. Env files hold only interpolation values

`env/dev.env`:

~~~dotenv
API_IMAGE=multi-env-api:dev
PROXY_IMAGE=multi-env-proxy:dev
DB_PASSWORD_FILE=./secrets/dev_db_password.txt
DEV_API_PORT=18000
DEV_HTTP_PORT=18088
~~~

`env/prod-preview.env`:

~~~dotenv
API_IMAGE=multi-env-api:release-preview
PROXY_IMAGE=multi-env-proxy:release-preview
DB_PASSWORD_FILE=../multi-env-private/preview_db_password.txt
~~~

`API_IMAGE`/`PROXY_IMAGE` values are **local tags for the lab**. For real production, use approved registry/digest references rather than treating `:release-preview` as an immutability rule.

`DB_PASSWORD_FILE` is a **path**, not a secret value; the file must exist and be accessible to Engine/Compose at runtime. Relative paths here resolve per Compose semantics relative to the base file in the project, not relative to the folder holding `env/prod-preview.env`.

## 15. Running and Verifying the DEV Environment

### 15.1. Set an explicit project name

From `multi-env-guard-lab`:

~~~bash
docker context show
docker compose version

docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet
~~~

In PowerShell, write commands on one line or use PowerShell backtick line continuations; do not use Bash's `\` continuations.

### 15.2. Inspect selected effective values

~~~bash
docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  config
~~~

The DEV model must show:

~~~text
api.environment.APP_ENV = development
api.environment.APP_DEBUG = true
api.build = ./api
api.volumes has bind /app/app.py
api.ports has host 127.0.0.1:18000
proxy.ports has host 127.0.0.1:18088
~~~

The lines above are **short descriptions**, not exact Compose YAML output. If any value differs from expectations, do not start the stack; check shell/`--env-file` interpolation variables and `-f` files.

### 15.3. Start/wait

~~~bash
docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build --wait --wait-timeout 90 db api proxy

docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  ps -a
~~~

`--wait`/`--wait-timeout` require Compose plugin support. Otherwise, run `up -d` and poll with a deadline to check DB/API readiness.

### 15.4. Check proxy and API debug from the host

~~~bash
curl -fsS http://127.0.0.1:18088/ready
curl -fsS http://127.0.0.1:18000/debug/config
~~~

Expected dev endpoint output:

~~~json
{"environment":"development","debug":true}
~~~

Since the API publishes only on host loopback, processes on the host can still reach the debug port. This is **not absolute security**; values are demo-only. Never return credentials or environment dumps via that endpoint.

### 15.5. Run DEV smoke tests

~~~bash
docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  --profile test run --rm --no-deps smoke

docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

Expected:

~~~text
PASS HTTP readiness, payload, debug policy
PASS authenticated SQL assertion
~~~

Both commands exit non-zero if assertions fail. `--no-deps` makes sense only because core services were brought up with `up --wait` first; it does not start DB/API from scratch.

### 15.6. Shut down only the DEV project

~~~bash
docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

Default `down` keeps named volumes; **do not run `down -v`** if you want to keep the dev DB for further testing.

## 16. Building `release-preview` and Running the Dev-Free Model

### 16.1. Build both lab image artifacts

Run from the project directory:

~~~bash
docker build -t multi-env-api:release-preview ./api
docker build -t multi-env-proxy:release-preview ./proxy
~~~

This is a **manual lab build**. In a real production pipeline, builds belong in CI with tests/scanning/provenance/registry pushes; deployment **never rebuilds**.

### 16.2. Validate the selected configuration

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  config --quiet
~~~

Only these two files participate in the model. They **add no** source bind mounts or published ports. To verify concretely, use `config --format json` and the guard script in section 17.

### 16.3. Start `release-preview`

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  up -d --wait --wait-timeout 90 db api proxy
~~~

**Never use `--build` here.** Both API and proxy must run the local `release-preview` images built in step 16.1 or another supplied release image.

### 16.4. Inspect published ports and bind mounts

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  ps -a

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  config
~~~

Expected:

- No published host ports on `api`, `proxy`, or `db`.
- `api` has no source bind mount.
- `proxy` has no Nginx config bind mount; config lives inside the image.
- `db` uses **named volume** `pg_data`, separate from dev code binds.
- `api.environment.APP_ENV` is `production`, `APP_DEBUG` is `false`.
- No `build` or `develop`.
- `api` still has its healthcheck and read-only root filesystem.

### 16.5. Run HTTP/SQL smoke tests inside the Docker network

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  --profile test run --rm --no-deps smoke

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

Expected release smoke test results:

- `/ready` returns 200 and API is ready.
- `/` returns the right payload.
- `/debug/config` returns **404**, not 200 with `debug:false`.
- The SQL client reads the right scoped secret and connects to the DB successfully.

Even without host ports, testing works because `smoke`/`db-smoke` are clients on the appropriate Docker networks.

### 16.6. Both projects have separate data

With `-p multi_env_dev` and `-p multi_env_prod_preview`, named volumes receive project-specific names, such as:

~~~text
multi_env_dev_pg_data
multi_env_prod_preview_pg_data
~~~

Verify actual names with:

~~~bash
docker volume ls
~~~

Do not guess from examples and delete volumes. `-p` separates resource names, **not from high-privilege users on the same Docker Engine**; real production must isolate permissions/hosts/secrets appropriately.

## 17. Production Guardrail: Checking the **Effective Model** With JSON

This is the most critical blocking check in the lesson. Rather than inspecting a single dev/prod file alone, it checks **the final model after interpolation and merging**.

### 17.1. Set explicit failure criteria

For the release-preview lab, forbid:

- Any service still containing `build` or `develop`.
- Any **bind mount** (in this lab's policy), especially source code and the Docker socket.
- Any published host `ports`, since preview tests run completely inside the Docker network.
- Any `privileged`, `cap_add`, `network_mode: host`, `pid: host`.
- `stdin_open`/`tty` carried over from dev workflows.
- `command`/`entrypoint` containing `--reload`, `--inspect`, `debugpy`, `pdb`.
- Environment variables indicating debug/auto-reload is enabled.
- API missing `APP_ENV=production`, `APP_DEBUG=false`, or `read_only:true`.
- Missing image after interpolation.

Real policies may allow an **ingress host port** or a reviewed config bind mount; in that case, build **service/target-specific** allowlists and test those exceptions rather than disabling all checks.

### 17.2. `scripts/check_prod_compose.py` file

~~~python
#!/usr/bin/env python3
"""Read resolved Compose JSON from stdin; fail closed on dev-only settings."""
import json
import sys

try:
    model = json.load(sys.stdin)
except (ValueError, OSError) as exc:
    print(f"FAIL: invalid Compose JSON: {exc}", file=sys.stderr)
    sys.exit(2)

services = model.get("services", {})
errors = []
required_services = {"api", "proxy", "db"}

if not isinstance(services, dict):
    errors.append("services must be a mapping")
    services = {}

for missing in sorted(required_services - set(services)):
    errors.append(f"missing required service: {missing}")

truthy = {"1", "true", "yes", "on"}

def is_true(value):
    return str(value).strip().lower() in truthy

def text_of(value):
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(map(str, value))
    return str(value)

for name, svc in services.items():
    if not isinstance(svc, dict):
        errors.append(f"{name}: service model must be a mapping")
        continue

    if "build" in svc:
        errors.append(f"{name}: build found in release model")
    if "develop" in svc:
        errors.append(f"{name}: develop/watch found")
    if not svc.get("image"):
        errors.append(f"{name}: image reference missing")
    if svc.get("ports"):
        errors.append(f"{name}: published host ports forbidden in preview")

    for forbidden in ("privileged", "stdin_open", "tty"):
        if is_true(svc.get(forbidden, False)):
            errors.append(f"{name}: forbidden {forbidden}=true")

    if svc.get("cap_add"):
        errors.append(f"{name}: cap_add requires security review")
    if svc.get("network_mode") == "host":
        errors.append(f"{name}: host network forbidden")
    if svc.get("pid") == "host":
        errors.append(f"{name}: host PID namespace forbidden")

    for field in ("command", "entrypoint"):
        value = text_of(svc.get(field)).lower()
        for token in ("--reload", "--inspect", "debugpy", "pdb"):
            if token in value:
                errors.append(f"{name}: {field} contains {token}")

    env = svc.get("environment") or {}
    if not isinstance(env, dict):
        errors.append(f"{name}: normalized environment expected as map")
        env = {}
    for key, value in env.items():
        if any(word in key.upper() for word in ("DEBUG", "RELOAD", "DEVTOOLS")):
            if is_true(value):
                errors.append(f"{name}: {key} enabled")

    if svc.get("env_file"):
        errors.append(f"{name}: env_file not approved for preview")

    for volume in svc.get("volumes") or []:
        if isinstance(volume, dict):
            source = text_of(volume.get("source"))
            target = text_of(volume.get("target"))
            if volume.get("type") == "bind":
                errors.append(f"{name}: bind mount forbidden: {target}")
        else:
            source = target = text_of(volume)
            # Defensive fallback when normalization differs.
            if source.startswith((".", "/", "~")):
                errors.append(f"{name}: unnormalized suspicious mount")

        if "/var/run/docker.sock" in (source + " " + target):
            errors.append(f"{name}: Docker socket mount forbidden")

api = services.get("api", {})
if isinstance(api, dict):
    env = api.get("environment") or {}
    if not isinstance(env, dict):
        env = {}
    if str(env.get("APP_ENV", "")).lower() != "production":
        errors.append("api: APP_ENV must be production")
    if str(env.get("APP_DEBUG", "")).lower() not in ("false", "0"):
        errors.append("api: APP_DEBUG must be false")
    if api.get("read_only") is not True:
        errors.append("api: read_only must be true")

if errors:
    for item in errors:
        print("BLOCK: " + item, file=sys.stderr)
    sys.exit(1)

print("PASS: production-preview Compose model guardrails")
~~~

### 17.3. Run the guard with the exact production files

Bash/Zsh:

~~~bash
set -o pipefail

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  config --format json \
  | python3 scripts/check_prod_compose.py
~~~

Expected:

~~~text
PASS: production-preview Compose model guardrails
~~~

**Why `set -o pipefail`?** If `docker compose config` fails, it must not be masked if the downstream script happens to exit differently. In Bash, enabling `pipefail` ensures pipelines propagate failures from upstream commands.

If Python is absent on the host, use another trusted policy engine or JSON parser. Never use `grep APP_DEBUG=false` to vet YAML/JSON: that string can appear inside comments, in another service, or alongside remaining dangerous binds/ports.

### 17.4. PowerShell: run the guard without Bash syntax

~~~powershell
docker compose --env-file env/prod-preview.env -p multi_env_prod_preview -f compose.yaml -f compose.prod.yaml config --format json |
    py -3 scripts/check_prod_compose.py
if ($LASTEXITCODE -ne 0) {
    throw "Production Compose guardrail failed"
}
~~~

In PowerShell 5.1, piping native processes requires checking failures on both producer and consumer in real CI; a strict pattern captures `config` output, checks `$LASTEXITCODE`, and then pipes the JSON to the parser inside a status-checking function. Never print JSON to logs if it holds sensitive configuration data.

### 17.5. Why should policies fail closed?

If `services` lacked `api`, a script that merely iterated over existing services and returned PASS could accept a completely broken config. The template above checks **required services** and JSON parsing errors. For real apps, add schemas for service names, allowed host ports, approved digests, labels, resource limits, and audited exceptions.

## 18. Negative Test: Intentionally Mixing Dev Into Prod

This proves the guard actually works.

### 18.1. Test the wrong file list, **running only `config` — do not deploy**

~~~bash
set -o pipefail

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml \
  config --format json \
  | python3 scripts/check_prod_compose.py
~~~

Expect the script to exit **non-zero**, because the final model still contains at least:

- `api.build` or `proxy.build` from dev.
- `api.volumes` bind mounting `/app/app.py`.
- `api.ports` and `proxy.ports` from dev.

Even though `compose.prod.yaml` resets `APP_DEBUG=false` and `APP_ENV=production`, that is **no proof** the production config is clean.

### 18.2. What if the negative test returns PASS?

Treat the **guardrail as broken**. Do not deploy. Check:

1. Did the file list actually include `compose.dev.yaml`?
2. Is the parser reading JSON from **the exact Compose project/command**?
3. Does the policy check `build`, `volumes`, and `ports` across all services?
4. Is the pipeline swallowing exit codes via `|| true` or ignoring PowerShell failures?
5. Did `!reset`/`!override` YAML tags alter output depending on plugin version?
6. Does the actual JSON model differ from what you assumed? Inspect output only in a protected environment.

### 18.3. Common mistake: checking only `APP_DEBUG=false`

A pipeline like:

~~~bash
docker compose ... config | grep APP_DEBUG
~~~

is insufficient. Debug may be off while source binds and published ports remain. Check all **invariants** before accepting a model.

### 18.4. Forbid unintended file-loading paths

In a standard pipeline:

~~~text
Allowed:
  -f compose.yaml -f compose.prod.yaml

Forbidden:
  -f compose.dev.yaml
  unintentionally loaded compose.override.yaml
  uncontrolled COMPOSE_FILE
  tooling injecting unreviewed temporary overrides
~~~

Even with a file allowlist, **a final-model guard is still needed**: an allowlisted file might be edited to add mounts/debug, or shell interpolation could alter host ports/source paths.

## 19. When Real Environments Need Ingress, Config Mounts, or Emergency Debugging

### 19.1. Production does not always ban every host port

The prod-preview lab publishes no ports because the smoke client is inside the network. Internet-facing production needs explicit ingress, such as a proxy/managed load balancer with TLS, firewalls, and access policies.

A realistic policy might:

- Allow only `proxy` to publish approved ports/host IPs.
- Forbid API/DB from publishing host ports.
- Forbid all bind mounts into `/app` and the Docker socket.
- Permit specific read-only config/certificate binds with ownership/ACLs/rotation.
- Require image digests and resource limits on core services.

**Exceptions must be specific**, never opening `ports`/`volumes` across every service just because one case genuinely needs them.

### 19.2. Emergency debugging should not be enabled in the main deployment

When production investigation is necessary:

- Prefer redacted, access-controlled logs, metrics, and traces.
- Use temporary, time-bounded debug tools with identity/approval/audit.
- If increasing log levels, plan when to revert and limit logged data.
- Avoid publishing debugger ports on all interfaces, `privileged`, or binding the Docker socket.
- Never leave an uncontrolled `compose.prod-debug.yaml` in long-term pipelines.

The key is **investigating without breaking security invariants of the primary service**.

### 19.3. Profiles are not access control

~~~yaml
services:
  debug-shell:
    profiles: ["dev"]
~~~

Profiles only select workflow services. Anyone with Docker/Compose permissions can still target that service directly or activate the profile if daemon permissions allow. **Never use profiles as a mechanism to prevent others from starting debuggers in production.**

### 19.4. Docker context is an operational boundary

Before deploying, check:

~~~bash
docker context show
docker compose ls
~~~

If the context points to a production Engine, **never spin up a dev stack just to see if it works**. Separate CI runners/credentials and enforce approval workflows. Attaching a different project name on the same production host does not alter daemon access rights.

## 20. CI Pipeline: Validate the Model Before Creating Containers

A reliable order:

~~~mermaid
flowchart TD
  PR["Commit / Pull request"] --> B["Build image in CI"]
  B --> T["Unit tests + scan + provenance"]
  T --> C["Create release manifest / digest"]
  C --> M["Compose config with exact files/env"]
  M --> G{"JSON guardrail pass?"}
  G -->|"No"| X["Fail pipeline and report invariant"]
  G -->|"Yes"| D["Deploy approved image"]
  D --> W["Wait health with deadline"]
  W --> I["HTTP/SQL smoke tests"]
  I --> R{"Pass?"}
  R -->|"No"| RB["Collect logs + rollback per runbook"]
  R -->|"Yes"| OK["Record successful deploy"]
~~~

### 20.1. Variables that must be pinned in pipelines

- `-f` file list and order.
- Docker context/daemon and Compose version.
- Project name `-p`.
- Environment-specific `--env-file`, never inheriting stray developer env.
- Image digest/registry credentials.
- Secret source paths and how the runner provisions permissions.
- Permitted host ports/network names/volumes.
- Profiles used when running tests.
- Readiness deadline and test exit codes.
- Rollback procedure, secret-redacted logs/artifacts, and cleanup.

### 20.2. Fail-fast Bash example for `prod-preview`

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

COMPOSE=(
  docker compose
  --env-file env/prod-preview.env
  -p multi_env_prod_preview
  -f compose.yaml -f compose.prod.yaml
)

"${COMPOSE[@]}" config --quiet
"${COMPOSE[@]}" config --format json \
  | python3 scripts/check_prod_compose.py

# Lab: images are already built/present locally.
# Do NOT add --build.
"${COMPOSE[@]}" up -d --wait --wait-timeout 90 db api proxy

"${COMPOSE[@]}" --profile test run --rm --no-deps smoke
"${COMPOSE[@]}" --profile test run --rm --no-deps db-smoke

echo "PASS release-preview checks"
~~~

This is a **template**, not a complete production pipeline. Before real use, add registry build/scan/promotion steps, image digests, approvals, auditing, failure/rollback handling, and CI credential management.

In real production, enforce **running `up` only after the guard passes**, and block users from bypassing the guard with direct Docker access.

### 20.3. When tests fail, preserve evidence without leaking secrets

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  ps -a

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  logs --timestamps --tail=100 db api proxy
~~~

Never print raw database passwords, HTTP `Authorization` headers, full env/process dumps, or unreviewed full `docker inspect` output.

### 20.4. Ownership-scoped cleanup

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  down
~~~

`down` normally preserves named volumes. `down -v` can delete project data volumes; **use it only to reset an ephemeral test project after confirming the right context/ownership and that no data must be kept**.

## 21. Checking Resources and Secrets Between Dev and Prod

### 21.1. Named volumes must not be shared

Named volume `pg_data` receives project-specific physical names such as `multi_env_dev_pg_data` and `multi_env_prod_preview_pg_data`. Never add:

~~~yaml
volumes:
  pg_data:
    name: global_postgres_data
~~~

if the goal is isolating both environments. A fixed global name makes both share one data source, which is **highly dangerous** if two PostgreSQL processes access the same cluster files concurrently.

### 21.2. Secret paths must be independent

Dev reads:

~~~text
./secrets/dev_db_password.txt
~~~

Prod-preview reads:

~~~text
../multi-env-private/preview_db_password.txt
~~~

The latter sits outside the repository with its own host permissions. In real production, use a secret manager/CI provisioning rather than relying on a fixed file path existing across laptops.

**Critical for PostgreSQL:** `POSTGRES_PASSWORD_FILE` sets the password **when the cluster initializes for the first time**. Changing the secret file on a volume holding an existing cluster **does not automatically change the role password**; a database-specific rotation procedure is needed.

### 21.3. Do not share resources just to "save hardware"

Separate data, permissions, and traffic across both environments even when running on the same test machine. To cut costs, use ephemeral test projects and scoped cleanup rather than sharing production volumes or secrets with dev.

### 21.4. Resource limits and policy

A production review may require CPU/memory limits, process/file-descriptor limits, stop grace periods, and log rotation. Setting `mem_limit` too low can trigger OOM kills or throttling. Measure workloads and verify Docker Engine/Compose semantics before applying.

Do not equate `deploy.resources` in Compose YAML with full orchestration/autoscaling capabilities; that is a separate operational topic.

## 22. Troubleshooting: Dev Config Leaked Into Release

| Symptom | Possible cause | How to verify/fix |
| --- | --- | --- |
| `/debug/config` returns 200 on release-preview | `APP_DEBUG` enabled or wrong image/container running | Check `APP_ENV`/`APP_DEBUG` in model, project, smoke |
| API has `/app/app.py` bind mount | Dev overlay merged by mistake or tool injected override | `config --format json`, guard, inspect `.Mounts` |
| `build` appears even though prod set `image` | Merge from dev overlay did not remove `build` | Guard blocks `build`; fix file list |
| Host API port 18000 open in release | Dev `ports` survived merge | `docker compose config`, `ps`, guard |
| Proxy still publishes 18088 in release | Dev overlay participated in merge | Fix file list and check before deploy |
| Prod app returns dev message despite release tag | Source bind masks code in image, or mutable image tag | Inspect mounts, verify image digest |
| `APP_DEBUG=false` yet debugger still listens | `command`/`entrypoint` `--inspect`, extra debug service | Scan commands/ports/profiles and runtime |
| `compose.override.yaml` loaded accidentally | CLI run without explicit `-f` | Use explicit `-f` and inspect final model |
| Prod `--env-file` used yet `APP_ENV` stays dev | Literal `environment` from overlay or env precedence | Inspect effective config; never guess from env filename |
| Debug container runs via unexpected profile | `COMPOSE_PROFILES`/CLI enabled it | Check profiles, service selection, project |
| Dev and prod-preview share DB data | Global volume name or shared external volume | `docker volume ls/inspect`, `.Mounts` |
| API cannot read prod secret | Different runner path/ACL, unprovisioned file | Inspect source/metadata without printing values |
| Prod `up` tries to rebuild image | Dev `build` still in model, or `--build` passed | Policy `build=false`, deploy digest |
| Prod API unreachable from host | Preview model has no published ports | Test via in-network smoke; design real ingress |
| CI reports PASS despite guard returning 1 | Pipeline swallowed exit code, missing `pipefail` | Test negative case, strict shell mode |
| Dev project writes to real Docker Engine | Wrong `docker context`/credentials | Separate contexts/runners/approvals, audit |
| `docker compose ps` shows API healthy yet SQL fails | Healthcheck checks only TCP to DB | SQL auth test, migrations/schema |
| Debug endpoint returns 404 yet raw secrets leak | Unsafe app logging/build env/headers | Secret scan, log redaction, rotation |

### 22.1. Ordered diagnostic workflow

~~~text
1. docker context show
         │
         ▼
2. Confirm exact --env-file, -p, and -f list
         │
         ▼
3. docker compose config --quiet
         │
         ▼
4. config --format json → production guard script
         │
         ▼
5. Image reference/digest and absence of build
         │
         ▼
6. Ports, volumes, debug flags, command/entrypoint
         │
         ▼
7. Runtime ps/logs/mounts, network membership
         │
         ▼
8. HTTP smoke (/debug must be 404) and SQL auth
         │
         ▼
9. Only then decide deploy/rollback/deep investigation
~~~

### 22.2. When dev config is discovered in production

1. Halt or isolate dangerous debug surfaces per approved incident procedures.
2. Check whether debugger ports, source binds, or secret mounts were exposed.
3. Collect **redacted** logs/audits/artifacts and determine the exposure window.
4. Revoke/rotate potentially accessed secrets; do not wait for perfect proof of exfiltration.
5. Deploy the approved image/configuration after guard checks pass.
6. Verify dev endpoints are gone, and host ports and mounts match the model.
7. Add negative tests so the incident cannot recur.

Never wipe all Docker volumes or host logs before preserving evidence and recoverable data.

## 23. Pre-Deployment Review Checklist

| Question | Requirement |
| --- | --- |
| Right Docker context selected? | Yes, verified by CI/policy |
| Project name matches environment? | Yes, no namespace confusion |
| Compose file list fixed? | Strictly base + prod |
| No `compose.dev.yaml` or default override loaded? | Yes |
| `COMPOSE_FILE`/`COMPOSE_PROFILES` controlled? | Yes |
| `--env-file` matches environment? | Yes, contains no raw secrets |
| Final model parsed/validated? | `config --format json` + guard PASS |
| Guard has negative tests? | Yes, mixed dev+prod model must FAIL |
| `APP_ENV=production` and `APP_DEBUG=false`? | Yes |
| Debug endpoint returns 404? | Yes, via HTTP smoke |
| No `--reload`/`--inspect`/debugpy? | Yes |
| No source bind mounts or Docker socket? | Yes |
| No `build`/`develop.watch` in release? | Yes |
| Image built/tested/scanned/promoted? | Yes, never built at deploy time |
| Image digest controlled? | Yes in real production |
| No host ports outside approved ingress? | Yes |
| API/DB not directly published? | Yes |
| Any service with `privileged`/`cap_add`/host namespace? | None, except approved exceptions |
| API runs non-root/read-only appropriately? | Yes, never grant root to mask errors |
| Secrets granted only to needed services? | Yes, sources outside repo |
| DB uses per-environment named volumes? | Yes, no unintended global volumes |
| Network/backend isolated properly? | Yes |
| Healthchecks and smoke tests have real assertions? | Yes, SQL auth + HTTP |
| CI fails on non-zero checks? | Yes, no `|| true` or swallowed status |
| Scoped logs/rollback/cleanup per project? | Yes |
| Plan exists if debug/secrets were ever exposed? | Yes, audit and rotate |

## 24. Self-Check Questions and Practice Exercises

**Exercise 1 — Why is dev config dangerous?** Analyze three distinct consequences of `APP_DEBUG=true`, bind mount `./api:/app`, and `ports: ["8000:8000"]` if that configuration enters production.

**Exercise 2 — Safe by default.** Why put `APP_DEBUG=false` and zero host ports/source binds in `compose.yaml`, adding them only via `compose.dev.yaml`?

**Exercise 3 — Auto-override.** Under what condition can `compose.override.yaml` load automatically? Why is using `-f compose.yaml -f compose.prod.yaml` and checking the final model safer?

**Exercise 4 — Merge.** When merging `compose.yaml`, `compose.dev.yaml`, and `compose.prod.yaml`, why does `APP_DEBUG=false` not prove the API is free of source binds and host ports?

**Exercise 5 — `!reset`/`!override`.** Special tags can alter merge semantics in supported versions. Why should they not be relied upon as the sole mechanism isolating prod from dev?

**Exercise 6 — `--env-file`.** How do interpolating `API_IMAGE` via `--env-file`, `services.api.env_file`, and `services.api.environment` differ? Why is naming a file `prod.env` not a security policy?

**Exercise 7 — `-p`.** Do two Compose projects with different project names automatically isolate host ports, Docker daemon, external volumes, and user permissions?

**Exercise 8 — Build artifacts.** Why should `build` not exist in production deployment models? How does pinning images by registry digest support reproducibility and rollback?

**Exercise 9 — Dockerfile.** Write a Python Dockerfile that embeds no secrets into the image, runs non-root, and does not depend on source binds. Why must `COPY . .` be reviewed alongside build context/`.dockerignore`?

**Exercise 10 — App debug check.** In the lab API, what happens if `APP_ENV=production` and `APP_DEBUG=true`? Why is an in-app check still insufficient to replace CI guards?

**Exercise 11 — Lab setup.** Create `multi-env-guard-lab`, the sibling private secret folder, and both env files. Verify Git does not track the secrets.

**Exercise 12 — DEV model.** Run `config` with `-f compose.yaml -f compose.dev.yaml`. Locate `build`, `/app/app.py` bind, ports 18000/18088, and `debug: true`. Document why they suit only dev.

**Exercise 13 — DEV smoke.** Start the dev project with `--build --wait`, call `/debug/config`, and run `smoke`/`db-smoke`. What is the expected output of the debug endpoint?

**Exercise 14 — Release images.** Build both `release-preview` images and run `prod-preview` **without `--build`**. Why is this lab still not equivalent to a signed/digest-pinned release artifact?

**Exercise 15 — Release model.** Verify `prod-preview` has no `build`, `ports`, source binds, `APP_DEBUG=true`, or Docker socket. Why can HTTP smoke still run over the Docker network without published host ports?

**Exercise 16 — Guard JSON.** Why parse `config --format json` instead of running `grep` on YAML files? What exit code must the guard script return upon detecting source mounts?

**Exercise 17 — Negative test.** Insert `compose.dev.yaml` mistakenly between base and prod, running only `config|guard`. Predict which invariants fail even though `APP_DEBUG` was reset to `false`.

**Exercise 18 — CI exit codes.** Why does Bash need `set -o pipefail` when piping Compose JSON to the guard? What must PowerShell check after native commands?

**Exercise 19 — Volume isolation.** Why do two projects using the same `pg_data` key yet different `-p` names normally get separate sources? What goes wrong if `name: global_postgres_data` is set for both dev/prod?

**Exercise 20 — Secret scope.** How does `POSTGRES_PASSWORD_FILE` differ from raw `POSTGRES_PASSWORD` in Compose? Why does editing the secret file on an initialized PostgreSQL cluster not change the role password?

**Exercise 21 — Profiles.** Is a debugger service under the `dev` profile protected from users with Docker daemon access? Which infrastructure permissions/policies are needed?

**Exercise 22 — Emergency debugging.** A team wants to open debugger port 9229 in production to inspect a rare bug. Propose an alternative investigation workflow with TTL, approvals, auditing, and data limits.

**Exercise 23 — Incident response.** A release ran with a source bind and debug endpoint for two hours. Outline steps to reduce exposure, investigate, rotate credentials, redeploy, and add CI guards.

**Exercise 24 — Policy exceptions.** A production proxy service needs one host port and one read-only TLS certificate bind. How would you write a targeted allowlist instead of disabling all `ports`/`volumes` checks?

**Exercise 25 — Deployment checklist.** Outline a pipeline covering build/test/scan, image digests, Compose model guard, readiness, HTTP+SQL smoke, redacted logs, rollback, and ownership-scoped cleanup.

**Completion criteria:** You can prove **dev files participate only when explicitly selected**, the production model is checked post-merge and **FAILS** if source bind mounts, debug settings, builds, or unapproved host ports exist. You can run dev/`prod-preview` with separate projects/secrets/volumes, verify the debug endpoint returns **200 in dev yet 404 in release-preview**, and understand that images/CI/host permissions must still be protected beyond YAML flags.

## Conclusion

To **prevent debug settings and source mounts from leaking into real environments**, never merely add `APP_DEBUG=false` to a production file hoping all dev settings vanish. Build a **safe base Compose file**, place local builds, source binds, host ports, and debug endpoints into a **separate dev overlay**, select files with explicit `-f`, verify `--env-file`/project/context, and **parse the effective Compose model with an exit-code-enforcing guardrail** before deploying. Production must run verified release images without rebuilding or relying on host source. Smoke tests must confirm **debug endpoints do not exist**, HTTP/SQL still work, and networks/secrets/volumes remain isolated. Together with Docker permissions, image provenance, log redaction, secret rotation, and rollbacks, these controls keep development agile without silently weakening real systems.
