# Integrated Exercises

## Separating Development, Testing, and Host Deployment Configurations

A Docker Compose system may share the same **api**, **redis**, and **gateway** services while having distinct operational requirements for each environment:

- **Development (dev):** developers build from source, bind-mount files for editing, publish a loopback port for debugging, and inspect logs and healthchecks.
- **Integration testing (test/CI):** runs an isolated stack with automated tests, relies on the **exit code** to determine pass/fail, avoids publishing backend ports, and cleans up resources properly.
- **Host deployment (staging/production):** runs **already tested and released images**, pulling/running only approved registry/digest artifacts without arbitrary on-server builds; enforces secrets, backups, monitoring, and a rollback plan.

Packing every setting into a single file behind uncontrolled feature flags makes it easy to accidentally leak source mounts or published database ports onto production hosts. Copying three completely independent Compose files, meanwhile, lets environments **drift** across networks, healthchecks, secrets, and startup dependencies.

This lesson uses **one Compose base defining the shared architecture**, three **purpose-specific override files**, and **env files containing only non-secret metadata**. Learners always inspect the **effective Compose model** after merging files and interpolating variables rather than mistaking valid YAML for proof that the application runs correctly.

This lesson belongs to the **Integrated Exercises** chapter of module **DEVOPS_DOCKER_COMPOSE**: declaring and operating multi-container applications with services, networks, volumes, environment variables, healthchecks, dependencies, secrets, and persistent data; building reproducible development or integration-test environments and troubleshooting failures. The lab uses only dummy tokens, host loopback, and isolated Compose projects.

> **Principle:** Share the **architecture that must stay identical**, isolate **environment-specific decisions**, and verify **file set + env source + project + image + ports + volumes** before running. Different project names are neither a security boundary nor a backup.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Classify **common**, **dev-only**, **test-only**, and **host-only** settings and place them in the proper Compose file.
2. Use **compose.yaml**, **compose.dev.yaml**, **compose.test.yaml**, and **compose.host.yaml** in explicit **-f** order.
3. Distinguish **Compose interpolation** from **--env-file**, service **environment**, **file-backed secrets**, and registry credentials.
4. Design API, Redis, gateway, backend/frontend networks, named volumes, healthchecks, and **depends_on**.
5. Bind-mount source/app files only in dev; publish host ports only in dev and host; keep tests on internal networks.
6. Run one-shot smoke tests in CI, capture the test service's **exit code**, save logs, and clean up the exact project.
7. Operate **image-only host deployments** with prebuilt artifacts; distinguish a host-local demo image from a production registry image.
8. Follow the release flow **CI build/test/push → host pull digest → up --no-build → health/smoke**.
9. Verify config **--quiet**, **--services**, **--images**, **--profiles**, and all merged ports/mounts.
10. Avoid overwriting volumes or secrets, and distinguish **image rollback** from **database restore**.
11. Diagnose context, image/platform, bind mount, secret permission, port, readiness, and env-drift issues.
12. Write a go/no-go checklist for all three environments and an evidence-backed report.

### 2. Completion Criteria

| Environment | Required Evidence | What to Avoid |
|---|---|---|
| Dev | **127.0.0.1:18088**, API reports **mode=development**, source bind RO, Redis PONG | Never publish Redis 6379; never mount the Docker socket |
| Test | **smoke** exits 0 and prints **SMOKE_PASS**, mode **integration-test** | Never publish API/gateway to the host; do not depend on dev ports |
| Host demo | **127.0.0.1:18089**, prebuilt image **envsplit-lab-api:host-demo**; host Compose has no build | Never build at deploy time; never treat registry placeholders as real images |
| Shared | Redis volume, networks, secrets, healthchecks, logs, and config inspected | Never run **down -v** on environments holding valuable data |

**Host demo is not production.** It uses an image prebuilt locally on the same Docker Engine so you can practice without owning a private registry. In real deployments, use CI-pushed artifacts and registry credentials scoped to pull access.

### 3. Architecture and Boundaries Diagram

~~~mermaid
flowchart TB
    Code["Source + Dockerfile"] --> CI["Dev/CI build + test"]
    CI --> Artifact["Tested image"]
    Artifact --> Registry["Container registry + digest"]
    Registry -. "Host pulls approved release" .-> Host["Docker Engine on host"]
    Base["compose.yaml"] --> Dev["compose.dev.yaml"]
    Base --> Test["compose.test.yaml"]
    Base --> HostFile["compose.host.yaml"]
    Dev --> DevRun["Developer"]
    Test --> CI
    HostFile --> Host
~~~

~~~mermaid
flowchart LR
    Client["HTTP client / smoke"] --> Gateway["gateway:80"]
    Gateway -->|"Docker DNS api:8000"| API["api:8000"]
    API -->|"redis:6379"| Redis["redis"]
    Redis --> Data["Named volume redis_data"]
    API --> Secret["Secret api_token"]
    Redis --> Backend["backend network"]
    API --> Backend
    API --> Frontend["frontend network"]
    Gateway --> Frontend
~~~

Redis attaches only to **backend**, gateway only to **frontend**, and the API sits on both. Network segmentation keeps Redis off the gateway's direct network; it does not replace application authentication, authorization, TLS, or network security policies.

### 4. File Responsibility Matrix

| Component | Base compose.yaml | Dev override | Test override | Host override |
|---|---|---|---|---|
| Redis image/health/volume | Yes | Shared | Shared | Adds restart |
| API image | Requires APP_IMAGE | **build** and bind app.py RO | **build**, no source bind | Released image; **no build** |
| APP_ENV/APP_REV | Via env interpolation | APP_MODE development | APP_MODE integration-test | APP_MODE host |
| Backend/frontend | Yes | Unchanged | Unchanged | Unchanged |
| API secret | From TOKEN_FILE | Dummy lab token | Dummy lab token | Host secret outside Git |
| Gateway config | Bind RO | Port **18088** loopback | Not published | Port **18089** loopback in demo |
| One-shot smoke | No | No | Yes | No |
| Restart policy | No | No | No | unless-stopped |
| Project name **-p** | Not hardcoded | split-dev | split-test-001 | split-host-demo |

**Ports live only in overrides** because Compose merges port lists according to list/uniqueness rules; an override can append mappings rather than removing a base port. Keeping the base unpublished makes CI much easier to control.

### 5. Prerequisites and Safety Scope

You need Docker Engine, Docker Compose plugin v2, a terminal, and an editor; Internet access initially to pull images or use a trusted mirror. The lab runs Linux containers; Windows/macOS should use a supported Docker Desktop/WSL setup.

~~~bash
docker --version
docker version
docker compose version
docker context show
docker info
~~~

**Never run this lab on a shared production daemon.** If you lack Docker permissions, verify your account, context, daemon, and policy instead of changing the socket mode to 0666 or running privileged containers.

### 6. Directory Structure

~~~text
compose-environment-split-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── compose.host.yaml
├── .gitignore
├── env/
│   ├── dev.env
│   ├── test.env
│   ├── host.demo.env
│   └── host.release.env.example
├── app/
│   ├── app.py
│   ├── Dockerfile
│   └── .dockerignore
├── nginx/
│   └── default.conf
└── runtime-secrets/
    └── lab-token.txt   # Local only, do not commit
~~~

Run all commands from **compose-environment-split-lab**. On a POSIX shell:

~~~bash
mkdir -p app nginx env runtime-secrets
~~~

On PowerShell, use **New-Item -ItemType Directory** or File Explorer. Docker volume data does not belong in the repository.

Create **.gitignore**:

~~~gitignore
runtime-secrets/
.env
.env.*
*.dump
*.bak
__pycache__/
*.pyc
.DS_Store
~~~

### 7. Create the Dummy Lab Secret

Contents of **runtime-secrets/lab-token.txt**:

~~~text
training-token-not-secret
~~~

Create the file using a POSIX shell:

~~~bash
printf '%s\n' 'training-token-not-secret' > runtime-secrets/lab-token.txt
~~~

The API runs as UID 10001 and must read **/run/secrets/api_token**. Local file-backed Compose secrets can use bind mounts; UID/GID/mode settings in Compose do not always remap as expected across Linux and Docker Desktop.

If only this **dummy file** hits Permission denied, you may set mode 0644 for learning purposes:

~~~bash
chmod 644 runtime-secrets/lab-token.txt
~~~

**Never grant world-readable permissions to a production secret.** For real secrets, use a secret provider or host ownership/modes matching the runtime UID, access control, and rotation. Compose secrets do not encrypt the source file; a compromised app with access to the secret can still read it.

### 8. Demo API: Redis and Secret Verification for Writes

| Endpoint | Behavior | Status |
|---|---|---|
| **GET /health** | Redis PING and secret present | 200 ready, 503 error |
| **GET /** | APP_ENV, APP_MODE, APP_REV, and Redis counter | 200 if ready |
| **POST /hit** | Checks **X-Lab-Token** header, calls Redis INCR | 201 on success |

The Redis counter lives in named volume **redis_data** (with append-only enabled), not inside the API image or container.

Create **app/app.py**:

~~~python
import hmac
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


APP_ENV = os.environ.get("APP_ENV", "unknown")
APP_MODE = os.environ.get("APP_MODE", "base")
APP_REV = os.environ.get("APP_REV", "unset")
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
TOKEN_FILE = Path("/run/secrets/api_token")


def get_token():
    try:
        token = TOKEN_FILE.read_text(encoding="utf-8").strip()
        return token if token else None
    except (OSError, UnicodeError):
        return None


def redis_command(*parts):
    encoded = [str(item).encode("utf-8") for item in parts]
    request = f"*{len(encoded)}\r\n".encode("ascii")
    for part in encoded:
        request += bytes([36]) + str(len(part)).encode("ascii") + b"\r\n"
        request += part + b"\r\n"

    with socket.create_connection(
        (REDIS_HOST, REDIS_PORT), timeout=3
    ) as conn:
        conn.settimeout(3)
        conn.sendall(request)
        with conn.makefile("rb") as response:
            prefix = response.read(1)
            line = response.readline().rstrip(b"\r\n")

            if prefix == b"+":
                return line.decode("utf-8")
            if prefix == b":":
                return int(line)
            if prefix == b"$":
                size = int(line)
                if size < 0:
                    return None
                data = response.read(size)
                response.read(2)
                return data.decode("utf-8")
            if prefix == b"-":
                raise RuntimeError("Redis returned an error")
            raise RuntimeError("Unexpected Redis response")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_json(404, {"error": "not_found"})
            return

        try:
            ready = (
                get_token() is not None
                and redis_command("PING") == "PONG"
            )
            if not ready:
                self.send_json(503, {"status": "not_ready"})
                return

            if self.path == "/health":
                self.send_json(200, {"status": "ok"})
                return

            visits = redis_command("GET", "lab:visits")
            self.send_json(
                200,
                {
                    "status": "ok",
                    "environment": APP_ENV,
                    "mode": APP_MODE,
                    "revision": APP_REV,
                    "visits": int(visits or 0),
                },
            )
        except (OSError, ValueError, RuntimeError):
            self.send_json(503, {"status": "not_ready"})

    def do_POST(self):
        if self.path != "/hit":
            self.send_json(404, {"error": "not_found"})
            return

        token = get_token()
        if token is None:
            self.send_json(503, {"error": "secret_unavailable"})
            return

        provided = self.headers.get("X-Lab-Token", "")
        if not hmac.compare_digest(
            provided.encode("utf-8"), token.encode("utf-8")
        ):
            self.send_json(401, {"error": "unauthorized"})
            return

        try:
            visits = redis_command("INCR", "lab:visits")
            self.send_json(201, {"visits": visits})
        except (OSError, ValueError, RuntimeError):
            self.send_json(503, {"error": "redis_unavailable"})


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Design choices explained:**

- The API must listen on **0.0.0.0:8000 inside the container** so the gateway in another container can reach it.
- `REDIS_HOST` is the service name **redis**, not a hardcoded container IP.
- The API speaks minimal Redis RESP over the standard library to avoid pip dependencies; production should use an official Redis client with pooling, reconnection, TLS, and auth where needed.
- **GET /health** does not write data and returns 503 when dependencies fail.
- **POST /hit** uses a dummy header token and **hmac.compare_digest**. This is strictly a demo, not production authentication.
- The API intentionally avoids printing the token to logs/responses, though the secret still resides in process memory.
- Redis **INCR** atomically increments an integer; a named volume is not a backup and can still be lost if the host fails.

### 9. Shared Dockerfile for Artifacts

Create **app/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

Create **app/.dockerignore**:

~~~text
.git/
.env
.env.*
runtime-secrets/
secrets/
__pycache__/
*.pyc
.venv/
*.log
~~~

UID/GID **10001** lowers process privileges. **EXPOSE** is metadata and does not publish a host port. **.dockerignore** applies only inside the **./app** build context; if you ever change the context to the repository root, review file exclusions carefully.

Base image **python:3.12-slim** is a convenient lab tag, not a guarantee of immutable bytes; production CI should pin digests, scan images, and manage image retention.

### 10. Nginx Gateway Using Service Names Instead of IPs

Create **nginx/default.conf**:

~~~nginx
server {
    listen 80;
    server_name _;

    # Docker embedded DNS inside the Compose-managed network.
    resolver 127.0.0.11 valid=5s ipv6=off;

    location / {
        set $upstream api;
        proxy_pass http://$upstream:8000;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
    }
}
~~~

Nginx listens on port **80 inside the gateway container** and uses service DNS **api:8000** on the frontend network. Using the **$upstream** variable alongside `resolver` lets Nginx re-resolve the backend if the API container is recreated with a new IP.

This is a lab HTTP setup with **no TLS, rate limiting, full authentication, or high availability**. Production needs proper ingress/TLS, trusted header boundaries, log redaction, security monitoring, and a recovery plan.

### 11. Compose Base: Shared Services, Networks, Secrets, and Persistence

Create **compose.yaml**:

~~~yaml
services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 4s
      timeout: 3s
      retries: 15
      start_period: 5s

  api:
    image: "${APP_IMAGE:?APP_IMAGE must be supplied}"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV must be supplied}"
      APP_REV: "${APP_REV:-unset}"
      APP_MODE: base
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    secrets:
      - api_token
    depends_on:
      redis:
        condition: service_healthy
    networks:
      - backend
      - frontend
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 15
      start_period: 5s

  gateway:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/health || exit 1"
      interval: 4s
      timeout: 3s
      retries: 15
      start_period: 5s

volumes:
  redis_data:

networks:
  frontend:
  backend:
    internal: true

secrets:
  api_token:
    file: "${TOKEN_FILE:?TOKEN_FILE must be supplied}"
~~~

**This is the shared contract**: the API requires Redis healthy, the API requires the secret, the gateway requires the API healthy, and Redis stores data in a named volume. No **ports** field appears anywhere in the base file.

| Base Component | Why It Belongs in Common |
|---|---|
| Redis **redis:7-alpine** | Every lab environment needs the cache/data service |
| **redis_data** named volume | Data stays outside the API container's writable layer |
| Backend **internal: true** | Redis never needs a host published port |
| API on backend + frontend | Connects internally to Redis and the HTTP gateway |
| **depends_on + healthchecks** | Expresses consistent startup readiness |
| **read_only, cap_drop, no-new-privileges** | Least-privilege restrictions applied uniformly to the API |
| Secret **api_token** | Granted only to the API; test runner receives it separately in its override |
| Read-only Nginx gateway config | Reverse proxy has no need to modify host configs |
| Required **APP_IMAGE** | Prevents silently falling back to a default image outside env files |

**Redis and API healthchecks do not automatically restart containers when unhealthy.** `service_healthy` helps coordinate startup in Compose, but does not replace application retry/reconnection, orchestrator health automation, or production monitoring.

**Important note on secrets:** **TOKEN_FILE** is referenced by Compose using the interpolated path. If the file is missing or unreadable by the runtime process, the API healthcheck fails. In production, manage ownership/permissions properly—never fix it with `chmod 777`.

### 12. Dev Override: Build, Bind the Right File, and Open a Loopback Port

Create **compose.dev.yaml**:

~~~yaml
services:
  api:
    build:
      context: ./app
      dockerfile: Dockerfile
    environment:
      APP_MODE: development
    volumes:
      - type: bind
        source: ./app/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false

  gateway:
    ports:
      - "127.0.0.1:${DEV_PORT:-18088}:80"
~~~

This file adds **build** and mounts **only a single source file** to narrow the host bind scope; do not mount the entire repository containing `.env` and secrets. Mounting **read_only: true** prevents the app from altering host files through the mount, though the source code must still be trusted.

**Python's standard library server in this lab has no hot reload.** Editing **app/app.py** on the host updates the file visible inside the container, yet reloading the code in Python requires **restarting/recreating the API**. Do not describe bind mounts as an automatic app-reloading mechanism.

Only **gateway** publishes **127.0.0.1:18088**; the API and Redis still publish no host ports. Never put dev mappings in the base file because test and host environments have different requirements.

### 13. Test Override: Build and a Smoke Runner with Exit Codes

Create **compose.test.yaml**:

~~~yaml
services:
  api:
    build:
      context: ./app
      dockerfile: Dockerfile
    environment:
      APP_MODE: integration-test

  smoke:
    image: python:3.12-slim
    networks:
      - frontend
    secrets:
      - api_token
    depends_on:
      gateway:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        from pathlib import Path

        base = "http://gateway:80"
        token = Path(
            "/run/secrets/api_token"
        ).read_text(encoding="utf-8").strip()

        def request(path="/", data=None, headers=None):
            req = urllib.request.Request(
                base + path,
                data=data,
                headers=headers or {},
                method="POST" if data is not None else "GET",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.load(resp)

        status, before = request("/")
        assert status == 200, (status, before)
        assert before["environment"] == "test", before
        assert before["mode"] == "integration-test", before
        assert before["revision"] == "ci-001", before

        status, updated = request(
            "/hit",
            data=b"",
            headers={"X-Lab-Token": token},
        )
        assert status == 201, (status, updated)
        assert updated["visits"] == before["visits"] + 1, updated

        status, after = request("/")
        assert status == 200, (status, after)
        assert after["visits"] == updated["visits"], after

        print("SMOKE_PASS", after["environment"], after["visits"])
~~~

**The smoke test uses no host published ports.** The smoke container calls the gateway via **Docker service DNS** on the `frontend` network; it also receives the demo secret to test `POST /hit`.

When assertions pass, the script exits **0** and prints **SMOKE_PASS test N** (where N is the post-increment counter, which may not be 1 if the volume holds prior data). When environment, revision, auth, or Redis checks fail, the test exits non-zero and CI must fail.

### 14. Host Override: Image Only, Restart Policy, and Approved Port

Create **compose.host.yaml**:

~~~yaml
services:
  redis:
    restart: unless-stopped

  api:
    image: "${APP_IMAGE:?Host requires an approved APP_IMAGE}"
    environment:
      APP_MODE: host
    restart: unless-stopped

  gateway:
    ports:
      - "${HOST_BIND_IP:-127.0.0.1}:${HOST_PORT:-18089}:80"
    restart: unless-stopped
~~~

**No build, no mounted `app.py`, and no smoke runner.** The API runs solely from **APP_IMAGE** supplied via the host's env file.

In host demo mode, **HOST_BIND_IP=127.0.0.1** and **HOST_PORT=18089**. In production behind a TLS ingress, the gateway can remain bound to loopback and be fronted by an upstream proxy. **Never switch to 0.0.0.0 just to debug from a laptop**; listening on all interfaces is a security decision requiring firewalling, TLS, and review.

**restart: unless-stopped** tells Docker to restart containers on certain process/daemon exits; it does not make an `unhealthy` check trigger a restart, nor does it replace multi-host high availability.

### 15. Env Files: Distinct Metadata Without Tokens

Create **env/dev.env**:

~~~dotenv
APP_IMAGE=envsplit-lab-api:dev
APP_ENV=development
APP_REV=dev-local
TOKEN_FILE=./runtime-secrets/lab-token.txt
DEV_PORT=18088
~~~

Create **env/test.env**:

~~~dotenv
APP_IMAGE=envsplit-lab-api:test
APP_ENV=test
APP_REV=ci-001
TOKEN_FILE=./runtime-secrets/lab-token.txt
~~~

Create **env/host.demo.env**:

~~~dotenv
APP_IMAGE=envsplit-lab-api:host-demo
APP_ENV=staging
APP_REV=host-demo-r1
TOKEN_FILE=./runtime-secrets/lab-token.txt
HOST_BIND_IP=127.0.0.1
HOST_PORT=18089
~~~

Create **env/host.release.env.example** as a **documentation template**—never run it verbatim:

~~~dotenv
# Replace with an immutable image digest published by CI.
APP_IMAGE=registry.example.org/team/api@sha256:REPLACE_WITH_REAL_DIGEST
APP_ENV=production
APP_REV=REPLACE_WITH_REAL_RELEASE_ID

# Secret file on the deploy host, permissioned for the runtime UID.
TOKEN_FILE=/opt/company-stack/secrets/api_token

# Loopback port in this example; production ingress is a separate decision.
HOST_BIND_IP=127.0.0.1
HOST_PORT=18089
~~~

**registry.example.org** and **REPLACE_WITH_REAL_DIGEST** are placeholders; no real image exists at that reference. **APP_REV** is non-secret metadata.

**--env-file** lets Compose interpolate **APP_IMAGE**, **APP_ENV**, **TOKEN_FILE**, and host ports while parsing YAML; service **environment** declares variables passed into containers. Service-level **env_file** is a separate mechanism—do not confuse the two purposes.

**Shell environment variables can take precedence over --env-file.** Before running, check whether your terminal already exports stale `APP_IMAGE`, `APP_ENV`, `DEV_PORT`, or `HOST_PORT` from another project; otherwise the resolved model can drift from the env file. Never print secret-bearing variables to the terminal for debugging.

### 16. Fixed Command Sets to Avoid Merging the Wrong Files

Use these exact three invocation patterns, always from the project root:

~~~bash
# DEV
docker compose -p split-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet

# TEST
docker compose -p split-test-001 \
  --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  config --quiet

# HOST DEMO
docker compose -p split-host-demo \
  --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --quiet
~~~

**Never run a bare `docker compose up` without specifying the file set** and expect Compose to guess whether you mean dev, test, or host. Filenames like **compose.dev.yaml**, **compose.test.yaml**, and **compose.host.yaml** are not auto-loaded across workflows; you must specify them explicitly.

**The order of `-f` matters:** the base file comes first, followed by the environment override. Later files augment or override fields according to merge rules. For **ports** and **volumes**, inspect the merged effective model rather than guessing from individual files.

### 17. Analyzing the Three Effective Models

Run:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --services

docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  config --services

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --services
~~~

Expected:

| File Set | Services | API Image |
|---|---|---|
| Dev | api, gateway, redis | **envsplit-lab-api:dev** |
| Test | api, gateway, redis, smoke | **envsplit-lab-api:test** |
| Host demo | api, gateway, redis | **envsplit-lab-api:host-demo** |

Service ordering in the output may vary; **verify the set of names**.

Inspect image references:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config --images

docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml config --images

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml config --images
~~~

**config --images** verifies image names after interpolation, not whether images have been built/pulled or match the daemon's CPU/OS.

### 18. Inspecting Ports, Mounts, Build, and Secrets After Merge

Inspect the normalized models:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config

docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml config

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml config
~~~

Compare:

| Attribute | Dev | Test | Host |
|---|---|---|---|
| **api.build** | Yes | Yes | **No** |
| **api bind ./app/app.py** | Yes RO | No | **No** |
| **gateway.ports** | **127.0.0.1:18088:80** | **None** | **127.0.0.1:18089:80** |
| **redis.ports** | None | None | None |
| **APP_ENV** | development | test | staging |
| **APP_MODE** | development | integration-test | host |
| **smoke service** | No | Yes | No |
| **restart: unless-stopped** | No | No | Yes |
| **api_token source** | Dummy lab file | Dummy lab file | Dummy lab file (host demo only) |
| **redis_data** | Project named volume | Project named volume | Project named volume |

**Never post production `docker compose config` output in public channels.** Output can expose host paths, metadata, and interpolated variables. A config can be syntactically valid even while pointing to sensitive paths or secrets.

Check profiles if used:

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml config --profiles
~~~

This lab **uses no profiles**, so typically no profiles are listed. The `smoke` service appears because of the test override file, **not because of a profile**.

### 19. Config Validation Does Not Replace Runtime Verification

**docker compose config --quiet** confirms the YAML model is valid, but does not verify that **TOKEN_FILE** actually exists, host bind paths have proper permissions, the daemon is running, images match the host platform, or loopback ports are free.

Additional preflight checks:

1. Does `docker context` point to the right daemon?
2. Do **nginx/default.conf**, **app/app.py**, and the dummy secret exist and remain readable?
3. Are any shell variables overriding the env files?
4. Do project names **split-dev / split-test-001 / split-host-demo** collide with other workloads?
5. Are ports **18088 / 18089** free?
6. Can Python/Redis/Nginx images be pulled?
7. Do named volumes retain data from an earlier lab run?
8. Does the Docker data-root have sufficient disk space and inodes?

**Never fix missing source paths by lowering security.** Setting **bind.create_host_path: false** prevents silently creating folders for missing files where supported by Compose. Fix the real source path instead of loosening system permissions or mounting your whole home directory.

### 20. Running the Dev Stack with Build and Bind Mount

From the project directory, using **env/dev.env** and the two dev files:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  ps -a

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  logs --tail=60 redis api gateway
~~~

Expected startup sequence:

1. Compose creates networks **backend** and **frontend**, plus named volume **redis_data** for the project.
2. Redis starts with AOF and healthcheck **redis-cli ping**.
3. Once Redis is healthy, the API starts, reads the dummy secret, and connects to Redis via DNS.
4. The API healthcheck `GET /health` returns HTTP 200.
5. The gateway starts and resolves **api** via Docker DNS; the gateway healthcheck returns 200 through the proxy.
6. Docker publishes host **127.0.0.1:18088** to `gateway:80`.

**During the first few seconds health may show `starting`.** Do not assume failure just because `ps` is not yet healthy; read logs and wait within the configured healthcheck intervals/retries. If a service stays unhealthy, inspect secret, mount, or Redis issues instead of deleting volumes.

### 21. Verifying Dev via HTTP and Redis

On the **same Docker host** running the project (Linux/macOS shell with curl):

~~~bash
curl -i http://127.0.0.1:18088/health
curl -fsS http://127.0.0.1:18088/
~~~

Expect HTTP **200** and JSON from `GET /` similar to:

~~~json
{
  "status": "ok",
  "environment": "development",
  "mode": "development",
  "revision": "dev-local",
  "visits": 0
}
~~~

**visits=0** applies only on a fresh Redis volume. If you ran the lab earlier under the same project, it may be higher. Do not wipe the volume just because the counter is non-zero.

Increment the counter using the dummy token:

~~~bash
curl -i -X POST \
  -H "X-Lab-Token: training-token-not-secret" \
  http://127.0.0.1:18088/hit

curl -fsS http://127.0.0.1:18088/
~~~

Expect POST to return **201** and **visits** to increment by 1.

**Never pass production tokens in shell arguments, shell history, or verbose curl logs like this.** The string used here is a dummy value carrying no real privilege.

Verify Redis inside the container:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec redis redis-cli GET lab:visits
~~~

The result matches the current count, e.g., **1** after one POST on a fresh volume. The API does not publish port 8000; the Docker gateway and API communicate over service DNS.

On PowerShell, use:

~~~powershell
Invoke-RestMethod -Uri http://127.0.0.1:18088/
Invoke-RestMethod -Uri http://127.0.0.1:18088/health
~~~

To test the dummy POST on PowerShell:

~~~powershell
Invoke-RestMethod -Uri http://127.0.0.1:18088/hit -Method Post -Headers @{"X-Lab-Token"="training-token-not-secret"}
~~~

PowerShell on some systems aliases **curl** to `Invoke-WebRequest`; never assume POSIX `curl -fsS` flags behave identically.

### 22. Testing the Effect of the Dev Source Bind

In **compose.dev.yaml**, the API mounts only **./app/app.py** RO to **/app/app.py**. Consequently:

- Editing Python code on the host changes the file contents visible to the container at the mount point.
- **The running process does not auto-reload code**, because Python's **http.server** has no file watcher.
- If you edit only **app.py** without changing the Dockerfile or container environment, you can restart the API service so the process reloads the file:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  restart api
~~~

After restart, the gateway may briefly return 502/503 until the API becomes ready again; inspect logs and health. **restart** does not rebuild the image or apply changes to ports, volumes, or environment variables in the Compose model. If you change the Dockerfile, dependencies, or runtime config, use the appropriate **build/up** workflow.

**Never bind-mount the entire repository** into the API just to demonstrate a dev workflow. Narrow mounts reduce the risk of exposing **.env, secrets, SSH keys**, or causing host dependency conflicts.

### 23. Verifying Redis Persistence Without Deleting the Volume

After incrementing **lab:visits** in dev, recreate only the API:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --no-deps --force-recreate api
~~~

Use **--no-deps** when Redis is already running and healthy; avoid running it carelessly during dependency incidents. Once the API and gateway are ready, call:

~~~bash
curl -fsS http://127.0.0.1:18088/
~~~

Expect **visits** to stay the same as before recreating the API, because data lives in the Redis volume rather than the API container's writable layer.

This demonstrates **persistence across container recreation**, **not a backup**. Deleting the volume, losing the host disk, or overwriting keys will still lose the counter. Real databases require off-host backups and restore drills—never use a Redis counter demo to claim disaster recovery readiness.

### 24. Running the Test Project Without Publishing Host Ports

Testing uses **split-test-001** and its own file set. Dev and test can run concurrently on the same daemon thanks to distinct project names, while still sharing **CPU/RAM/disk**, the image cache, and Docker daemon access.

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  up --build --exit-code-from smoke
~~~

**--exit-code-from smoke** makes Compose return the exit code of service `smoke`; in this workflow, the other containers stop once `smoke` exits. **The API, Redis, and gateway stopping after a one-shot test is not a failure by itself.** Check that:

- `smoke` sends requests to **http://gateway:80/** without any host port.
- `APP_ENV` returns **test**, `APP_MODE` is **integration-test**, and `APP_REV` is **ci-001**.
- **POST /hit** increments `visits` by 1.
- Service **smoke** prints **SMOKE_PASS test N** and exits **0**.
- If assertions fail, the command exits non-zero and CI must fail.

Inspect logs when troubleshooting:

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  ps -a

docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  logs --tail=100
~~~

**Never append `|| true` after `up` in CI**: that masks test failures with a false green status. When collecting logs or running cleanup, preserve and return the original exit code.

### 25. Why Are CI Tests Independent of Host Ports?

The `smoke` container attaches to **frontend**, so it calls **gateway:80** via Docker DNS. Making HTTP requests from the host to **127.0.0.1:18088** would tie CI to host port availability and dev mappings.

Omitting **ports** on API, gateway, and Redis in the test model helps:

1. Avoid host port collisions across concurrent CI jobs.
2. Reduce accidental exposure of test backends.
3. Exercise genuine container-to-container network communication.
4. Reuse the same model across runners with different host addresses.
5. Easily assign a unique project name per run.

**Having no published ports does not block internet egress from test containers.** CI security still requires runner isolation, network policies, scoped registry credentials, and preventing untrusted PR code from accessing a production Docker Engine.

### 26. Cleaning Up a Test Run Without Losing Dev Data

After inspecting logs, tear down the test project:

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  down
~~~

By default this preserves the Redis named volume of **split-test-001**. The dev volume of **split-dev** is a separate named volume because Compose scopes resource names per project. Still, **project names are not a security boundary** against anyone with full Docker API access.

For ephemeral CI runs with **unique project names**, pipelines may clean up disposable volumes after tests using **down --volumes**, provided test data is confirmed disposable. This local exercise uses **down** to preserve data by default.

### 27. Host Demo: Prebuilt Artifact, No Build in Host Compose

The host-demo workflow simulates separating the **build phase** from the **deploy phase**. On the same lab Docker daemon, build the image once **before running host deployment commands**:

~~~bash
docker build -t envsplit-lab-api:host-demo ./app
~~~

Inspect the local artifact:

~~~bash
docker image inspect envsplit-lab-api:host-demo \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}'

docker image inspect envsplit-lab-api:host-demo \
  --format '{{.Config.User}}'
~~~

Expect the image to exist, match the host OS/architecture, and report **Config.User=10001:10001**. In real workflows, CI builds and pushes this image, while the deploy host **pulls the approved image** from the registry.

In host-demo, **do not run `docker compose build`** and do not add `build` to **compose.host.yaml**. Even though the source directory remains in the lab repository, the host model **uses neither source builds nor source bind mounts for the API**.

### 28. Host Demo: Image-Only Deployment with Restart Policy

Run a final preflight:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --quiet

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --images
~~~

Verify the API image is **envsplit-lab-api:host-demo** and the model **contains no `api.build`**. Then:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  up -d --no-build

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  ps -a

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  logs --tail=80 redis api gateway
~~~

**`up --no-build` does not build the API image.** If the local image is missing, Docker may attempt a pull per reference/pull policy and fail. In the host demo, because the API image was built beforehand, no private registry is needed to start the API container; Redis and Nginx may pull public images on the first run.

Expect: Redis and API healthy; gateway healthy; only gateway publishes **127.0.0.1:18089:80**; all three services carry **restart: unless-stopped**.

### 29. Host-Demo Smoke Check and Distinguishing `APP_ENV` from `APP_MODE`

On the Docker host:

~~~bash
curl -i http://127.0.0.1:18089/health
curl -fsS http://127.0.0.1:18089/
~~~

Illustrative response:

~~~json
{
  "status": "ok",
  "environment": "staging",
  "mode": "host",
  "revision": "host-demo-r1",
  "visits": 0
}
~~~

**APP_ENV=staging** is the environment label supplied by the env file, while **APP_MODE=host** is set by the host override. They do not conflict: one describes the target environment, the other describes the execution mode.

If you ran **split-host-demo** earlier, `visits` may not be 0 because the Redis named volume persists. Do not use this number to judge whether an image is old or new; inspect the **image ID** and revision metadata.

You can increment visits with the **dummy token** over the host-demo port to test persistence:

~~~bash
curl -i -X POST \
  -H "X-Lab-Token: training-token-not-secret" \
  http://127.0.0.1:18089/hit
~~~

**Never deploy this demo API as a public production service.** It lacks TLS, identity management, rate limiting, auditing, and many safeguards needed in real applications.

### 30. Verifying the Host Container Runs the Exact Image Artifact

Fetch the API container ID:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  ps -q api
~~~

Replace **CONTAINER_ID** with the actual ID, then inspect:

~~~bash
docker inspect --format '{{.Config.Image}}' CONTAINER_ID
docker inspect --format '{{.Image}}' CONTAINER_ID
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
~~~

**.Config.Image** shows the requested image reference at creation time; **.Image** shows the actual image ID. When pulled from a registry, **RepoDigests** and release records verify the digest; locally built, unpushed images may have no `RepoDigests`.

**A running/healthy container does not prove the right release is deployed if you only check a mutable tag.** Real deployments should pin digests and log the commit, image ID, version endpoint, and deployment timestamp. Rebuilding from source on the host at deploy time breaks the boundary of CI-tested artifacts.

### 31. Similarities and Differences Across the Three Runs

| Evidence | Dev | Test | Host Demo |
|---|---|---|---|
| Runtime source | **app.py bind RO** | Built into image from source | Prebuilt image only |
| API image tag | **:dev** | **:test** | **:host-demo** |
| External host port | **18088** | **None** | **18089** |
| Redis and secret | Same base definition | Same base definition | Same base definition |
| APP_ENV | development | test | staging |
| APP_MODE | development | integration-test | host |
| Test mechanism | curl/manual | **one-shot smoke exit code** | curl/monitoring |
| Restart policy | Unset | Unset | unless-stopped |
| Named volume | Project split-dev | Project split-test-001 | Project split-host-demo |
| Cleanup | down keeps volume | down or controlled disposable CI cleanup | down keeps volume |

**Sharing a base does not mean environments share physical volumes.** Each Compose project names its own networks and volumes unless external resources are explicitly declared; projects still share the Docker Engine and host capacity.

**Key takeaway:** Learners control differences through **explicit file sets**, not by letting dev configs drift into CI or host deployments.

### 32. Turning Host-Demo into a Real Deployment Pipeline

In **host demo**, the image was prebuilt on the local Docker Engine. For a real host, add a **registry promotion stage** and ship only runtime-required artifacts to the deploy host.

~~~mermaid
flowchart LR
    S["Git source and commit"] --> CI["CI: build/test/scan"]
    CI --> Image["Tagged image with resolved digest"]
    Image --> Reg["Private registry"]
    Reg -->|"Host pulls via deploy identity"| Host["Docker host"]
    Files["compose.yaml + compose.host.yaml + nginx config + release env"] --> Host
    Secret["Host secret provider"] --> Host
    Host --> Health["Compose up + health/smoke"]
    Health --> Record["Write release record and rollback point"]
~~~

**In CI build/publish** (syntax example; run only with a real registry and credentials):

~~~bash
APP_IMAGE="registry.example.org/team/envsplit-api:release-abc123"

docker build -t "$APP_IMAGE" ./app
docker push "$APP_IMAGE"
docker image inspect "$APP_IMAGE" --format '{{json .RepoDigests}}'
~~~

**registry.example.org** is a placeholder; pushing alone does not confirm the expected digest/manifest exists on the right registry and architecture. Real CI also requires tests, artifact signing/provenance, scanning, pinned base images, and recording commit/build metadata.

If a host runs **arm64** CPUs while CI publishes only **linux/amd64**, deployment can fail manifest resolution or run unexpected emulation. Release pipelines must build and test all supported target platforms.

### 33. Deploy Hosts Need Neither App Source Nor Build Tools

A real release host needs only runtime resources:

~~~text
/opt/company-stack/
├── compose.yaml
├── compose.host.yaml
├── nginx/
│   └── default.conf
├── env/
│   └── host.release.env
└── secrets/
    └── api_token
~~~

This is a **reference layout**, not existing local files. **env/host.release.env** is rendered from the template with the real image digest and release metadata; never commit raw credentials.

**API source code and Dockerfile are not needed on the host** because the host override has neither **build** nor an **app/app.py** bind mount. However, the host still needs **nginx/default.conf** referenced by the base bind mount, unless replaced with a pre-packaged proxy image/config.

For a private registry, the deploy identity needs **pull-only** credentials. In a POSIX shell, after obtaining the token from a secret store:

~~~bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin
~~~

**--password-stdin** avoids exposing the token in process arguments; it does not make environment variables, logs, or Docker credential stores automatically safe. Registry credentials should never be mounted into the API container. **Docker daemon access** for the deploy identity is itself highly privileged and must be secured separately, especially on rootful hosts.

**TOKEN_FILE** is the application secret source, distinct from the registry token. Protect the secret file on the host with ownership/permissions matching the service UID and rotate it per policy. File-backed secrets can still be bind-mounted from the host; never bake them into image layers.

### 34. Pulling and Starting an Image Digest on the Deploy Host

Once **env/host.release.env** holds a **valid, real** image digest along with `APP_ENV`, `APP_REV`, `TOKEN_FILE`, `HOST_BIND_IP`, and `HOST_PORT`, run preflight checks:

~~~bash
docker context show
docker version
docker compose version

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  config --quiet

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  config --images
~~~

**company-prod** is an illustrative project name; use the real project name and verify the target daemon. If the env file still contains **REPLACE_WITH_REAL_DIGEST**, stop immediately.

After images are tested/scanned and data is protected per runbook:

~~~bash
docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  pull

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  up -d --no-build

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  ps -a

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  logs --tail=80 api gateway redis
~~~

**Never run this snippet verbatim against an unapproved production machine.** This is a template runbook; real deployments require change approval, backups, firewalls, TLS, secret management, monitoring, and image compatibility checks.

In production, pin **digests for every critical image**, not just the API; Redis and Nginx use floating tags in the lab for convenience. Running **pull** before **up** makes artifact fetching explicit. If the registry is unreachable, running containers keep working, while new deployments/recreations will fail.

**`up -d --no-build` does not by itself prove the running release matches the digest**; inspect image IDs, config, version endpoints, and metrics afterward. When tags are mutable, release records must capture the immutable digest.

### 35. Before Exposing a Host Port to the Internet

In **compose.host.yaml**, the gateway binds to loopback. A host serving public traffic needs dedicated ingress controls:

1. Real DNS and domain with verified record ownership.
2. TLS/HTTPS and certificate provisioning/renewal.
3. Firewalls, cloud security groups, and exposing only required ports.
4. Authentication/authorization, request/response size limits, and rate limiting where appropriate.
5. Security headers and properly configured trusted reverse-proxy forwarding.
6. Never publish Redis 6379 or the Docker Engine API.
7. Metrics, logs, alerts, backup/restore, on-call contacts, and runbooks.
8. Maintenance or traffic-draining plans during container recreation/restarts.

**Never change `HOST_BIND_IP` to `0.0.0.0` just to reach it from another laptop.** When permitted, use an SSH tunnel or VPN to inspect loopback from a remote host:

~~~bash
ssh -L 18089:127.0.0.1:18089 deployer@your-host.example
~~~

The host and identity are illustrative; always verify the SSH host key. With the tunnel active, your laptop connects to local **http://127.0.0.1:18089**, forwarding traffic to loopback on the target host.

### 36. Separating Environment Labels from Release Artifacts

Across the env files:

| Environment | APP_ENV | APP_MODE | APP_REV | APP_IMAGE |
|---|---|---|---|---|
| Dev | development | development | dev-local | local `:dev` |
| Test | test | integration-test | ci-001 | local `:test` |
| Host demo | staging | host | host-demo-r1 | local `:host-demo` |
| Production template | production | host | approved release | real registry digest |

**APP_ENV** names the environment, **APP_MODE** reflects the override mode, and **APP_REV** is metadata. **APP_IMAGE** determines the actual code artifact running. Never equate `APP_REV` with image bytes if it is merely an environment string unlinked to build/release records.

To promote the exact same image artifact from CI to staging and production, the image must accept runtime configuration via environment/secrets **without rebuilding just to change `APP_ENV`**. That is the core benefit of image promotion: production runs the exact binary tested in CI.

### 37. Illustrative GitHub Actions Workflow: Validate All Three Models Before Testing

A sample workflow for a Linux runner with Docker Engine/Compose installed and authorized. This is a **documentation example**, not a file created in the workspace.

~~~yaml
name: compose-environment-contract

on:
  pull_request:
  push:

jobs:
  integration:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Show tooling
        run: |
          docker --version
          docker version
          docker compose version
          docker context show

      - name: Prepare fake secret for isolated CI
        shell: bash
        run: |
          mkdir -p runtime-secrets
          printf '%s\n' 'training-token-not-secret' > runtime-secrets/lab-token.txt
          chmod 644 runtime-secrets/lab-token.txt

      - name: Validate dev, test and host models
        shell: bash
        run: |
          set -euo pipefail
          docker compose -p check-dev \
            --env-file env/dev.env \
            -f compose.yaml -f compose.dev.yaml config --quiet
          docker compose -p check-test \
            --env-file env/test.env \
            -f compose.yaml -f compose.test.yaml config --quiet
          docker compose -p check-host \
            --env-file env/host.demo.env \
            -f compose.yaml -f compose.host.yaml config --quiet

      - name: Integration test with isolated project
        shell: bash
        run: |
          set -euo pipefail
          project="split-ci-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"

          cleanup() {
            status=$?
            docker compose -p "$project" \
              --env-file env/test.env \
              -f compose.yaml -f compose.test.yaml \
              logs --tail=100 || true
            docker compose -p "$project" \
              --env-file env/test.env \
              -f compose.yaml -f compose.test.yaml \
              down --volumes --remove-orphans || true
            exit "$status"
          }
          trap cleanup EXIT

          docker compose -p "$project" \
            --env-file env/test.env \
            -f compose.yaml -f compose.test.yaml \
            up --build --exit-code-from smoke
~~~

**Notes on the example workflow:**

- **ubuntu-latest** can update Docker/Compose versions over time. Production CI should pin/control the toolchain and support matrix; **printing versions to logs does not pin them**.
- **actions/checkout@v4** is an illustrative workflow dependency, not an assertion of the latest release; policies may require pinning actions to reviewed commit SHAs.
- **Before trusting external pull requests**, review GitHub token permissions, secret exposure, and runner isolation. Never give untrusted PR code access to a production Docker daemon or self-hosted runners shared with sensitive workloads.
- **down --volumes** is acceptable here only because the project name uses a unique **run ID** and Redis data is **disposable**. Never copy that cleanup onto production databases.
- **trap cleanup EXIT** preserves the test command's original exit code, collects logs best-effort, and cleans up the project. Smoke failures still fail the job.
- Checking all three **config --quiet** targets validates schema/merges, not whether the deploy host has required artifacts; host releases still need staging/production smoke verification.
- Even with dummy lab secrets, **never dump full `docker compose config` output when files reference real secrets**; the model can print interpolated values and host paths.

### 38. CI Controls More Important Than "Green Tests"

| Control | Why It Matters | Evidence |
|---|---|---|
| Controlled Compose toolchain | Prevents parser drift | Approved versions, CI test matrix |
| Isolated test project name | Avoids colliding with other jobs' networks/volumes | Run-ID-scoped project name |
| No published host ports | Reduces conflicts and network exposure | Effective test config |
| No production secrets injected | PR test code may be untrusted | Dummy fixtures, scoped CI permissions |
| Genuine smoke **exit code** | Job must fail when assertions fail | `--exit-code-from smoke` |
| Cleanup preserves exit status | Avoids reporting success on test failure | Trap saves status and exits with it |
| Never delete shared volumes | Protects persistent data | Disposable test-only projects |
| Managed image artifacts | Local builds are not releases | Registry digests, scanning/provenance |
| Approved host deployments | Green CI is not production deploy approval | Release gates, audit trail, rollback plan |

**CI integration tests do not replace staging smoke checks or production readiness checks.** Engines, architectures, permissions, firewalls, secret files, and storage can differ between CI and deploy hosts.

### 39. Release Rollback and Data Recovery Are Not the Same Operation

On a production host, switching `APP_IMAGE` from digest v2 back to digest v1 and running **up -d --no-build** recreates the API container with the older image. However, **the Redis named volume** or a PostgreSQL volume is not automatically restored alongside the image.

| Action | Container/Image | Named Volume/Database |
|---|---|---|
| **docker compose restart api** | Restarts existing container | Schema/data unchanged |
| **docker compose up -d** after changing image/config | Recreates API per new model | Existing volume remains |
| **docker compose down** | Stops/removes containers/networks | Named volumes preserved by default |
| **docker compose down --volumes** | Stops/removes resources | Can delete project named volumes |
| **Rollback APP_IMAGE** | API reverts code release | Does not undo Redis writes or DB migrations |
| **Restore database from backup** | Does not auto-revert API image | Restores data to backup point; newer writes may be lost |

If a database migration changed the schema incompatibly with the older app, **rolling back to image v1 is not enough**. You must evaluate hotfixes/fix-forward, data repair, or controlled restore/PITR. You need **RPO/RTO targets, backups, and restore drills**—never treat **down -v** as a rollback step.

### 40. Cleanup and Backup Policies by Environment

| Environment | Cleanup | Data Handling |
|---|---|---|
| Dev | **down**, preserves volume by default | Developers decide intentional seeding/resets |
| Local test | **down**, can keep volume for debugging | Do not confuse stale data with new tests |
| Ephemeral CI test | **down --volumes** when project is isolated and disposable | Never share volumes with prod |
| Host demo | **down**, keeps volume | Lab counter survives restarts |
| Staging | Clean up per runbook/data owner | Back up/restore before destructive tests |
| Production | Never auto-wipe volumes on deploy | Off-host backups, RPO/RTO, restore drills, retention |

**A named volume is not a backup.** It survives container recreation/`down`, yet offers no protection against host loss or disk corruption. Switching Compose project names can alter volume names, making data appear "lost" even though the old volume remains on the daemon.

### 41. Pre-Deployment Checklist for a Real Host

~~~text
A. Identity:
   - Correct host, Docker context, operator, and project

B. Infrastructure:
   - Engine/Compose versions, CPU arch, RAM, disk, DNS/registry

C. Release:
   - Approved image digest, tests, scanning, retention

D. Compose:
   - Correct -f order, --env-file, APP_IMAGE, ports, source paths

E. Security:
   - No docker.sock, properly scoped secrets, TLS/firewall

F. Data:
   - Volume mapping, backup ID, restore plan, schema compatibility

G. Deploy:
   - Pull first, up -d --no-build, never build on host

H. Validate:
   - ps, health/logs, route smoke checks, image IDs/revision

I. Observe:
   - Error rate, latency, restarts, disk, and rollback window

J. Record:
   - Who deployed, host, UTC time, digest, outcome, on-call contact
~~~

Never treat **`config --quiet`** alone as a complete "go/no-go": a valid model can still specify the wrong image architecture, an occupied host port, or unreadable secret permissions. Production operations combine **static model checks + runtime smoke + data/recovery review**.

### 42. Mini-Incident A: Dev Edited Source Yet Still Sees Old Code

**Symptom:** A learner edits **app/app.py**, sees the changes saved in the editor, yet `GET /` on the host still returns the old response.

**Common causes:**

1. The Python process loaded code on startup and has no file watcher / hot reload.
2. The dev override was not included, so the API is running from the built image instead of the bind mount.
3. The learner is querying host-demo port **18089** instead of dev port **18088**.
4. Docker context or project name points to another daemon or stack.

**Diagnosis:**

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml ps -a

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml restart api
~~~

Restart the API only after confirming the **dev project** and **source bind**. If you changed **Dockerfile or dependencies**, run `build`/`up` rather than expecting `restart` to rebuild the image.

### 43. Mini-Incident B: Stopping Redis Breaks Healthchecks

**Practice only on the disposable `split-dev` lab**, never against production Redis. Stop Redis and check the application:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  stop redis

curl -i http://127.0.0.1:18088/health
~~~

Expect an unready response such as **HTTP 503** from the API through the gateway, or a brief upstream error while the proxy/backend transitions. The API process remains **running** even if its healthcheck turns **unhealthy**: Docker does not automatically restart it solely because Redis PING fails.

Start Redis again:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  start redis
~~~

Once Redis is healthy, call **/health** and **/** again. Redis AOF and the named volume help preserve the counter across restarts, though that does not replace backups or HA.

**Lesson:** Healthchecks, restart policies, `depends_on`, and application retries solve different problems. **`depends_on: service_healthy`** coordinates startup order; it does not continuously stop or recreate the API when Redis drops later.

### 44. Mini-Incident C: Test Run Accidentally Opens a Host Port

Suppose a CI script mistakenly includes **compose.dev.yaml** in its file list:

~~~bash
# Inspection only; DO NOT run `up` in this scenario.
docker compose -p inspect-wrong \
  --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml -f compose.dev.yaml \
  config
~~~

**gateway.ports** from the dev override appears even though this is a test project. On a shared CI runner, that risks host port conflicts or exposing test services beyond intended boundaries.

**Fix:** CI must pass strictly **compose.yaml + compose.test.yaml** with `env/test.env`, and enforce effective-port inspection as a pre-`up` policy gate. **Never rely on an env variable hack to suppress host ports while still merging the wrong files** without understanding merge semantics.

### 45. Mini-Incident D: Wrong Secret File or UID Permissions

**Symptom:** Docker Engine creates the containers, yet the API turns unhealthy and the gateway is unready; logs/health indicate the secret cannot be read.

**Check:**

- After interpolation, does **TOKEN_FILE** point to the real path in the project/host?
- Did the source file exist before `compose up`, or was it renamed/missing on a remote host?
- Does file permission allow container user **10001** to read it?
- Are rootless Docker, Docker Desktop file sharing, or user namespaces shifting UID mappings?
- Is the environment using the dummy lab token or an authorized secret manager?
- Did any command/config accidentally log the token?

**Never fix this by running the API privileged or setting `chmod 777` on all secrets.** In the lab with dummy files, adjust permissions on the dummy file or recreate it. In production, use proper secret provisioning, verify non-root read access, and preserve least privilege.

### 46. Mini-Incident E: Host Uses the Wrong Image or Missing Image

**Scenario:** The host file set is right, yet **APP_IMAGE** interpolated to **envsplit-lab-api:dev** or a nonexistent release tag.

Check without creating containers:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --images
~~~

Expect API to be **envsplit-lab-api:host-demo** in the demo. If it differs, inspect the env file and shell variables; **never run `up -d` "just to test"** on a shared daemon.

On a production host, verify **registry hostname, image digest, platform, credentials, and image retention**. If an artifact is missing, **`docker compose pull`** should fail cleanly—never turn a production host into a source-build box to bypass a registry issue.

### 47. Mini-Incident F: Changing Project Name and "Losing" Data

Dev used project **split-dev** and its corresponding Redis named volume. If an operator switches to **split-dev2**, Compose creates a new resource namespace. The API may report `visits=0` even though `split-dev`'s volume still exists on the daemon.

**That is not necessarily database corruption or Docker deleting data.** Inspect project names, volume labels/names, and actual mounts before attempting any restore.

Inspection commands:

~~~bash
docker volume ls

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  ps -a
~~~

**Never run `docker volume rm` or `down -v` to "fix" a wrong project name.** If genuinely migrating projects, plan data/backup migration or configure intentional volumes with clear ownership and naming.

### 48. Integrated Troubleshooting Matrix

| Symptom | Fault Layer | Remediation Step |
|---|---|---|
| **docker compose** unrecognized | Tooling | Install/verify Compose v2 plugin |
| **Cannot connect to Docker daemon** | Engine/context/permissions | Check `docker version`/`info`/`context`; never `chmod 666` socket |
| **config --quiet** fails | YAML/merge/interpolation | Check `-f` order, env file, supported keys |
| Host config contains **api.build** | Wrong file set merged | Use only base + host override; inspect `config` |
| Test config exposes host port | Dev override merged | Remove dev override from test |
| Wrong `APP_IMAGE` | Shell env override or wrong env file | Check `config --images`, release record |
| **No matching manifest** | Registry/architecture | Check image platform (`amd64`/`arm64`) |
| **Unauthorized** on pull | Registry credentials/RBAC | Log in securely with pull-scoped token |
| **no space left on device** | Docker data-root/capacity | `df`/`docker system df`; controlled cleanup |
| **port is already allocated** | Host binding | Check host listeners, other projects, choose free port |
| **bind source path does not exist** | File set/working dir | Check Nginx config and source; do not blindly create dirs |
| API health 503 due to secret | Secrets/UID/GID | Verify `TOKEN_FILE` and file permissions |
| API health 503 due to Redis | Dependency/network | Redis PING, logs, DNS/backend network |
| Gateway 502/504 | Proxy/backend readiness | Gateway/API logs, resolver, healthchecks |
| Test smoke exits non-zero | Integration assertion | Smoke logs, `APP_ENV`/mode/revision, POST |
| Test ends and services stop | One-shot semantics | Check smoke exit code; do not judge by stopped state |
| `GET /` shows old visits | Named volume preserved | Likely expected persistence |
| Host still runs old image after `up` | Model/image unchanged or no recreate | Inspect image ID and release digest |
| **docker compose restart** ignores `APP_REV` | Restart ignores new env/config | Run `up -d` to recreate per changes |
| `down -v` wiped data | Destructive cleanup | Backup/restore per runbook; never use as default reset |
| API runs on host, unreachable from laptop | Loopback belongs to Docker host | Use valid SSH tunnel/VPN/ingress; never expose arbitrarily |
| Dev works, CI fails on path case | Filesystem sharing/case sensitivity | Fix source/target casing, check Git checkout |
| Running yet unhealthy | Process state differs from health | Check dependency instead of endlessly restarting |

**Minimum diagnostic order:** context → Engine version/permissions → file set/env/image refs → config model → build/pull → ps/logs/health → network/ports → data and release identity. Only then consider recreate, rollback, or restore.

### 49. Decision Flowchart When Runtime Differs from Expectation

~~~mermaid
flowchart TD
    A["Dev/test/host behaves differently than expected"] --> B{"config --quiet PASS?"}
    B -->|"No"| C["Check merge, env, plugin version"]
    B -->|"Yes"| D{"Effective services/images/ports/mounts right?"}
    D -->|"No"| E["Fix file set and interpolation inputs"]
    D -->|"Yes"| F{"Engine, permissions, images, and host paths ready?"}
    F -->|"No"| G["Fix daemon, registry, UID/path, disk/port"]
    F -->|"Yes"| H{"Services healthy?"}
    H -->|"No"| I["Inspect Redis, token, Nginx, logs"]
    H -->|"Yes"| J{"HTTP/smoke pass and version confirmed?"}
    J -->|"No"| K["Check app behavior, test assertions, artifact ID"]
    J -->|"Yes"| L["Record PASS evidence + preserve data"]
    C --> M["Re-run validation"]
    E --> M
    G --> M
    I --> M
    K --> M
~~~

**Never use sudo/root, prune, or volume deletion as a first response when the root cause is unknown.** An environment mismatch is often solved by a much simpler and safer env or file-set correction.

### 50. Tiered Integrated Exercises

**Exercise 1 — File classification.** List which fields must sit in base and which belong strictly in dev/test/host. Why does a host published port not belong in the lab base file?

**Exercise 2 — Merge order.** If you run **-f compose.dev.yaml -f compose.yaml** instead of base first, what differences can arise? Why must you inspect the effective model?

**Exercise 3 — Image-only host.** In the host-demo config, prove **api.build** does not exist. Why does keeping `app/Dockerfile` in the repository not mean Compose host is building?

**Exercise 4 — Environment.** Distinguish **APP_ENV**, **APP_MODE**, **APP_REV**, and **APP_IMAGE**. Which determines the actual image bytes executed, and which are purely metadata?

**Exercise 5 — Secret scope.** Why does the API receive `api_token` while the gateway does not? Why does the smoke runner in the test override also need the secret?

**Exercise 6 — UID permissions.** The API running as user 10001 cannot read a file-backed secret on Linux. Propose how to check the source file, user/namespace permissions, and provisioning without opening production secrets to every user.

**Exercise 7 — Network.** Trace HTTP client → gateway → API → Redis. Why does the API use **redis:6379** instead of a host published port?

**Exercise 8 — Health.** The Redis container is running yet PING fails. Why does the app turn unhealthy, the gateway return errors, and the restart policy fail to fix the dependency?

**Exercise 9 — Dev source.** You edit `app.py` yet responses remain unchanged. Distinguish bind-mounted file updates, Python process reload, `docker compose restart`, and image rebuild.

**Exercise 10 — Test exit code.** Smoke assertions fail, yet `down` cleanup succeeds. How do you make the pipeline preserve the original failure exit code?

**Exercise 11 — Published ports.** Why should the test runner call **gateway:80** instead of **127.0.0.1:18088**? Give three benefits.

**Exercise 12 — Project name.** Switching `split-dev` to `split-dev2` makes the Redis count return to 0. Is the old data definitely lost? Which volumes should you inspect?

**Exercise 13 — Registry.** Distinguish a local demo artifact from a CI-published image digest. Why should a production host never build from source at deploy time?

**Exercise 14 — Deployment access.** The host pulls from a private registry. Why should registry pull tokens not be passed to the API container? Why does Docker group membership confer broad control on a rootful host?

**Exercise 15 — Host safety.** You need to access a service on a remote host whose gateway binds loopback. Describe using an SSH tunnel/VPN or TLS ingress instead of opening a wildcard port.

**Exercise 16 — Rollback.** App v2 ran a PostgreSQL schema migration, and image v1 is still available. Why is reverting `APP_IMAGE` to v1 not guaranteed to roll back safely? Describe app/schema compatibility and RPO checks.

**Exercise 17 — CI concurrency.** Two jobs share project name `split-test-001`. What can collide? Assign run-ID project names and define per-run cleanup.

**Exercise 18 — Security review.** A developer bind-mounts the Docker socket into the API for debugging. Why is even a read-only socket a control-plane risk? Propose operator-side debugging from outside the app container.

**Exercise 19 — Port merging.** If base publishes `8088:80` and host override adds `18089:80`, how many mappings can result? Why is placing `ports` strictly in overrides safer?

**Exercise 20 — Go/no-go.** The host pulled the image, yet disk is nearly full, backups have never been restore-tested, and `APP_IMAGE` uses a mutable tag. Would you approve a production deploy? What evidence is missing?

### 51. Practice Submission Sheet

Record the following using **your own lab data**, never copying illustrative numbers if your machine differs:

~~~text
Context/Engine:
  Docker context: ...
  Docker Engine version: ...
  Docker Compose version: ...

Dev:
  Project: split-dev
  Effective image: ...
  Published host ports: ...
  API environment/mode/revision: ...
  Redis count before/after POST: ...
  API/gateway health: ...

Test:
  Project: split-test-001 or run-ID project
  Service set: ...
  Published host ports: ...
  Smoke exit code: ...
  Smoke output: ...
  Cleanup outcome: ...

Host demo:
  Project: split-host-demo
  Effective API image reference: ...
  API image ID: ...
  Confirm no api.build: PASS/FAIL
  Published host ports: ...
  API environment/mode/revision: ...
  Health/smoke: ...

Safety:
  Redis port not published: PASS/FAIL
  No Docker socket mount: PASS/FAIL
  Real secret values in Git/logs: NONE/FOUND
  Volume cleanup decision: ...
  Unresolved blockers: ...
~~~

**The evaluation sheet never requires including real passwords, tokens, private keys, or full production logs.** If attaching screenshots, redact real environment identifiers, registry credentials, and sensitive internal paths.

### 52. Grading Rubric

| Criterion | Points | Passing Indicators |
|---|---:|---|
| **File organization** | 15 | Shared base, three overrides with clear responsibilities |
| **Accurate model** | 15 | Config/merge/env/ports/secrets/networks verified |
| **Dev workflow** | 15 | Build + RO source bind + HTTP loopback + Redis |
| **Test automation** | 15 | One-shot smoke, assertions, and accurate exit code |
| **Image-only host** | 15 | Prebuilt image, no build, right metadata/health |
| **Security and data** | 15 | No exposed Redis/secrets/socket; understands named volumes and backups |
| **Evidence/troubleshooting** | 10 | Logs, versions, image IDs recorded and failures explained |
| **Total** | **100** | Reproducible, explainable, and non-destructive to data |

**The goal is not merely getting `curl` to respond.** Learners must explain **why** each file, mount, port, and secret belongs in its environment and prove that the test pipeline fails when configuration is wrong.

### 53. Pre-PASS Checklist

- [ ] I verified the right Docker Engine/context before running runtime commands.
- [ ] I used the same `compose.yaml` and exactly one overlay per workflow.
- [ ] I understand Compose merge order and inspected the interpolated model.
- [ ] I used env files containing only non-secret metadata.
- [ ] I did not store real tokens, SSH keys, or registry credentials in Git.
- [ ] I understand permission considerations for file-backed Compose secrets.
- [ ] I did not mount the Docker socket into application or test containers.
- [ ] I used backend/frontend networks to scope service connectivity.
- [ ] I did not publish Redis 6379 to the host.
- [ ] I verified Redis/API/gateway healthchecks and dependencies.
- [ ] I distinguish **running** from **healthy**.
- [ ] I verified **api.build** exists only in dev/test.
- [ ] I verified **app.py bind** exists only in dev.
- [ ] I verified dev publishes only loopback port 18088.
- [ ] I verified test publishes no host ports.
- [ ] I verified the smoke runner calls the gateway by service DNS.
- [ ] I verified the real smoke exit code is not masked by cleanup.
- [ ] I verified host-demo publishes only loopback port 18089.
- [ ] I verified the host model contains neither build nor source bind mounts.
- [ ] I distinguish a host-demo local image from a real registry release artifact.
- [ ] I know production requires image digests, registry auth, TLS, and approval.
- [ ] I verified project-scoped named volumes and do not mistake them for backups.
- [ ] I know restart differs from recreate and image rollback differs from data restore.
- [ ] I have a runbook for handling port, secret, registry, platform, and health failures.
- [ ] I did not run **down -v** or host-wide prune reflexively.
- [ ] I submitted a sheet containing versions, model checks, test outputs, and safety checks.

### 54. Safe Cleanup After the Lab

Stop **dev** when no longer needed:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

Stop **test** if containers remain:

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  down
~~~

Stop **host-demo**:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  down
~~~

**All three `down` commands preserve named volumes by default.** This stops and removes containers/networks without intentionally deleting data. If disposable test volumes truly need removal, verify the exact project/volume names without touching other projects.

Local images **envsplit-lab-api:dev**, **:test**, and **:host-demo** may stay in the Docker image store; do not run **docker system prune -a --volumes** just to end the lesson. Remove specific images only after verifying no containers/releases need them, keeping rollback artifacts where appropriate.

### 55. Summary

This exercise uses **one shared architecture**—Python API + Redis + Nginx with healthchecks, backend/frontend networks, a named volume, and a secret—executed through **three distinct Compose file sets**:

- **Dev:** builds from source, bind-mounts `app.py` RO, publishes gateway on loopback **18088**, verified manually over HTTP.
- **Test:** builds from source, publishes no host ports, runs one-shot smoke calling gateway DNS and returning exit codes for CI.
- **Host:** runs a prebuilt/released image with no build or source binds, publishes loopback **18089** in demo mode, and verifies image/health post-startup.

This separation enforces **what must stay identical** and prevents **dev configuration from leaking into CI/host deployments**. It also distinguishes a local host demo from production: only with registry digests, scoped pull/deploy permissions, TLS/firewalls, backups/restores, and release approval can a Compose host deployment be considered properly governed.

**Expected outcome:** You can structure, run, and verify development, testing, and host-deployment environments from a single Compose base, inspect effective configs and exit codes before rollout, and protect secrets, published ports, and volumes instead of sacrificing safety just to make commands pass.
