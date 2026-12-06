# Separating Shared Configuration from Environment-Specific Overrides in Docker Compose

## Learning Objectives

A Compose application may need to run on a **developer machine (dev)**, an **integration testing environment (test/CI)**, **staging**, and **production**. Those environments usually share the same business components — API, database/cache, internal network, data volume, and healthchecks — while differing in how images are obtained, exposed ports, source code mounts, restart policies, operational settings, or credentials. Copying the entire Compose file into four independent versions makes it easy to miss a change such as updating a healthcheck, upgrading Redis, or changing a hostname in one copy; stuffing every condition into a single file makes configuration hard to read and control.

In the **Multi-environment Management** chapter of the `DEVOPS_DOCKER_COMPOSE` module, this lesson shows how to **place the invariant parts of an application into a shared Compose model and separate environment differences into explicitly selected override files**.

After this lesson, you can:

1. Identify what belongs to the **shared structure** of a multi-container stack (services, networks, dependencies, volumes, healthchecks) versus **environment-specific changes** (build/image, host ports, bind mounts, restart policies, secrets, resource limits, debug mode).
2. Organize `compose.yaml`, `compose.dev.yaml`, `compose.test.yaml`, `compose.staging.yaml`, and `compose.prod.yaml` without duplicating full service definitions.
3. Understand how Compose merges multiple files in `-f` order: mappings, scalars, lists, `environment`, `command`, `ports`, and `volumes` do not always behave the same way.
4. Use `--env-file` and `${VAR:-default}`, `${VAR:?error}` expressions for model interpolation, while distinguishing them from `services.<name>.env_file` for passing variables into containers.
5. Verify the effective configuration using `docker compose config` **with the exact files, order, and environment variable sources that will be used at runtime**.
6. Build a reproducible lab consisting of a Python API, Redis, network, named volume, healthchecks, and an on-demand smoke-test service.
7. Use the dev override to build from source and bind mount, the test override to run tests, and staging/prod overrides to pull **pre-built images** instead of bringing source code and debug mode into release environments.
8. Use `-p` or `--project-name` to isolate projects, containers, networks, and named volumes, while recognizing resources that are **not** automatically isolated: host ports, external networks/volumes, Docker daemon, and shared image tags.
9. Manage configuration differences without committing secrets, accidentally deleting data, or using profiles as a substitute for authorization/security.
10. Design CI and runbooks ensuring a dev/test/staging/prod run is traceable, has validity checks, and diagnoses environment drift.

> Scope: Docker Compose v2 running Linux containers. This lesson is about **organizing configuration per environment**, not claiming Compose alone provides RBAC, a secret vault, zero-downtime deployment, or production high availability. The `staging`/`prod` files below are deployment templates that must be completed with image digests, TLS, authentication, backups, and organizational policies before handling real data.

## 1. The Problem With One Compose File for All Environments

Suppose an application has an HTTP API using Redis to store a counter. The dev setup wants:

- Building the image from source on the laptop.
- Bind-mounting Python code for fast edits.
- Publishing the API to `127.0.0.1:8080` for `curl` or a browser.
- Keeping logs easy to inspect without long-lived server-style restart policies.

The test/CI setup wants:

- Building from the exact source commit.
- Running a smoke-test container over the internal network.
- Not publishing a host port if tests call `http://api:8000`.
- Dedicated project/volumes per job; tests pass/fail via exit code.

The staging setup wants:

- Pulling an image that passed build/test from a registry.
- Staging-specific hostname/port/feature flags.
- Staging data not sharing a Redis volume with dev/test/prod.
- Observing readiness and logs in a realistic model.

The prod setup wants:

- Running **the exact approved image digest**, never building code on the production host.
- No development source mount, no debugger enabled.
- Stricter restart/resource/permission policies.
- Protecting credentials, data, and HTTP inputs per deployment policy.

Putting all choices into one `compose.yaml` with vague defaults easily causes errors: prod accidentally uses a source bind mount, CI collides on port 8080 with another job, staging pulls `:latest` different from dev, or `down -v` deletes the wrong project's DB volume.

### Goal of configuration separation

~~~mermaid
flowchart TB
    Base["compose.yaml<br/>Shared topology: API, Redis,<br/>network, volume, healthcheck"]
    Dev["compose.dev.yaml<br/>build, source mount, loopback port"]
    Test["compose.test.yaml<br/>build, one-shot smoke"]
    Stage["compose.staging.yaml<br/>approved image, restart, port"]
    Prod["compose.prod.yaml<br/>approved image, hardening, port"]
    Var["--env-file .env.<environment><br/>non-sensitive values"]
    V1["effective dev"]
    V2["effective test"]
    V3["effective staging"]
    V4["effective prod"]
    Base --> Dev --> V1
    Base --> Test --> V2
    Base --> Stage --> V3
    Base --> Prod --> V4
    Var -.-> V1
    Var -.-> V2
    Var -.-> V3
    Var -.-> V4
~~~

**Principle:** Keep a single **source of truth for shared topology**; each environment declares only what differs, combined through transparent invocations. Do not use an override with indeterminate order or let files load accidentally across multiple environments.

## 2. Three Kinds of Differences to Classify Before Writing YAML

| Difference category | Examples | Where should it go? | Warning |
|---|---|---|---|
| Shared structure | `api` depends on `redis`, hostname `redis`, network `backend`, healthchecks, named volume | `compose.yaml` | Do not copy full services into every file. |
| Deployment/operational behavior | `build`, image digest, host port, bind mount, `restart`, `read_only`, `cap_drop`, test job | dev/test/staging/prod override files | Some lists merge additively; inspect the output. |
| Non-sensitive values | `APP_ENV=dev`, `WEB_PORT=8080`, version labels or demo feature flags | Controlled `--env-file` / CI variables | Shell variables can override env files; record the source. |
| Secrets and identities | DB password, API token, certificate private key, registry credentials | Environment secret store / runtime secrets / identity | Never commit to env files, YAML, images, or CI logs. |
| Persistent state | Redis/DB named volumes, schema migrations, backups | Volume/project lifecycle + separate procedures | Do not treat switching env as permission to reset data. |
| Infrastructure constraints | Docker context, platform, CPU/RAM, ingress/TLS | Deployment runbook and approved environment config | Not automatically isolated or guaranteed by Compose. |

A helpful rule: **different values** do not necessarily require a different YAML file; interpolation variables can be used. Conversely, **different behaviors** — such as dev bind-mounting while prod does not, or test having a one-shot service — usually fit separate override files.

## 3. Lab Directory Structure

This lesson uses a small, reproducible project in one directory:

~~~text
compose-multi-env-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── compose.staging.yaml
├── compose.prod.yaml
├── .env.dev
├── .env.test
├── .env.staging.example
├── .env.prod.example
├── .dockerignore
├── .gitignore
├── Dockerfile
├── requirements.txt
├── src/
│   └── server.py
├── tests/
│   └── smoke.py
└── ci/
    └── integration.sh
~~~

The `.env.staging.example`/`.env.prod.example` files are only **templates for non-sensitive values**. When running real staging/prod, the deployer must supply approved env files/variables and an **image reference with a valid digest**. Never copy a placeholder digest into production.

In this lesson, all Compose files live in the **same project directory**. This keeps relative paths like `./src` and `./tests` clear. When using multiple `-f` files in different directories, path resolution follows the base/project directory per Compose semantics, not necessarily each override's own directory; verify with `docker compose config`.

### `.gitignore` and env-file commit policy

~~~gitignore
.env
.env.*
!.env.dev
!.env.test
!.env.*.example
artifacts/
__pycache__/
*.pyc
~~~

In this example, `.env.dev` and `.env.test` are **secret-free** fixtures and can live alongside source code. Actual `.env.staging` and `.env.prod` files are ignored, while `.example` files are kept to document required variables. For organizations with different policies, adjust the allowlist and review before committing.

`.gitignore` only affects untracked files; it does not protect credentials already committed or printed to logs. If a real secret is exposed, rotate/revoke it per incident procedures.

### Which configurations will be loaded?

| Environment | Shared file | Single override | Values |
|---|---|---|---|
| dev | `compose.yaml` | `compose.dev.yaml` | `--env-file .env.dev` |
| test/CI | `compose.yaml` | `compose.test.yaml` | `--env-file .env.test` |
| staging | `compose.yaml` | `compose.staging.yaml` | `--env-file <approved staging file>` |
| prod | `compose.yaml` | `compose.prod.yaml` | `--env-file <approved prod file>` |

Do not pass both `compose.dev.yaml` and `compose.prod.yaml` in one command hoping Compose "knows" to pick the right environment. **Compose merges the exact files you pass, in the order passed.**

## 4. Shared Model: `compose.yaml`

This is the part that stays invariant across environments in the lab:

~~~yaml
services:
  redis:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  api:
    image: "${APP_IMAGE:-multi-env-api:local}"
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV via --env-file}"
      APP_MESSAGE: "${APP_MESSAGE:-hello-from-compose}"
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      PYTHONDONTWRITEBYTECODE: "1"
      PYTHONUNBUFFERED: "1"
    networks:
      - backend
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

networks:
  backend:

volumes:
  redis_data:
~~~

### Why is this the shared part?

- `api` and `redis` are **the same services** across every environment.
- The API always locates Redis via hostname `redis` and container port `6379`, without needing to know any host port.
- The Redis healthcheck probes `PING`; the API probes HTTP `/healthz`, which actually pings Redis.
- `depends_on.condition: service_healthy` makes the API wait for Redis readiness at startup. It does not guarantee Redis will not disconnect at runtime.
- Redis uses the named volume `redis_data` to survive recreates; keeping **different data** across test/dev/prod is controlled by project names and volume policy.
- No service in the shared file defines `ports`; environment overrides decide whether to publish ports to the host.
- `api.image` is the image reference. Dev/test will add `build` to create a local image; staging/prod will use a published image. Keep `build` out of the shared file so production never accidentally builds on the target host.
- `APP_ENV` is **required**; if no interpolation value is provided, `config` fails fast instead of silently defaulting to "development".
- `APP_MESSAGE` is non-sensitive demo data; it has a default so interpolation can be tested. Real secrets must never be placed as defaults in YAML.

**A shared file does not have to run standalone.** In this lesson, `compose.yaml` intentionally does not know `APP_ENV` and may point to an unbuilt local image; standard commands always pair it with the proper override and env file.

## 5. Shared Application Code to Prove Environments Actually Change

### 5.1. `requirements.txt`

~~~text
redis==5.2.1
~~~

Pinning direct dependencies keeps the example relatively stable. For stricter release reproducibility, also lock transitive dependencies, base image digests, platforms, and build/test workflows.

### 5.2. `Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY src/ /app/

EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
~~~

**The Dockerfile contains no dev/test/prod environment.** The image holds code; `APP_ENV`/`APP_MESSAGE` values are supplied when creating containers. The exact same tested image artifact can be promoted to staging/prod by changing runtime config — provided the artifact is truly pinned and environment-specific behaviors are properly tested.

### 5.3. `.dockerignore`

~~~dockerignore
.git/
.env
.env.*
compose*.yaml
tests/
ci/
__pycache__/
**/__pycache__/
*.pyc
~~~

Purpose: prevent the build context from carrying env files, test artifacts, or unnecessary data into the image. This does not revoke secrets already baked into an image layer; maintain proper build context hygiene, code reviews, and secret handling.

### 5.4. `src/server.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import os

from redis import Redis
from redis.exceptions import RedisError

APP_ENV = os.environ["APP_ENV"]
APP_MESSAGE = os.getenv("APP_MESSAGE", "hello-from-compose")

client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/healthz":
                client.ping()
                self.respond(200, {"status": "ready"})
            elif path == "/info":
                self.respond(200, {
                    "environment": APP_ENV,
                    "message": APP_MESSAGE,
                })
            elif path == "/counter":
                value = int(client.get("counter") or 0)
                self.respond(200, {"counter": value})
            else:
                self.respond(404, {"error": "not found"})
        except RedisError as exc:
            print("Redis error:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "redis unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/counter":
            self.respond(404, {"error": "not found"})
            return
        try:
            value = int(client.incr("counter"))
            self.respond(200, {"counter": value})
        except RedisError as exc:
            print("Redis error:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "redis unavailable"})

    def log_message(self, fmt, *args):
        # Do not log headers containing credentials or sensitive payloads.
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

### What the API demonstrates

| Endpoint | Output | Why is it useful when separating environments? |
|---|---|---|
| `GET /healthz` | `{"status":"ready"}` if Redis `PING` succeeds | Same healthcheck across every environment. |
| `GET /info` | `environment` and `message` | Proves env file/runtime config was applied. |
| `GET /counter` | Value in Redis | Compares volume state per project. |
| `POST /counter` | Increments counter and returns new value | Verifies persistent write path. |

The lab has no authentication for the HTTP API or Redis. **Use only on a development machine, isolated CI runner, or lab environment with no sensitive data.** Later staging/prod templates still need auth/TLS, Redis ACLs/secrets, and ingress control per real system requirements; splitting files does not create security by itself.

## 6. Override for Dev: `compose.dev.yaml`

In dev, the API is built from source and mounts the Python code directory for host edits.

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    volumes:
      - type: bind
        source: ./src
        target: /app
        read_only: true
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
~~~

This is a **short** file because Compose inherits `environment`, `networks`, `depends_on`, `healthcheck`, and service structure from `compose.yaml`.

Points to read carefully:

- `build` exists only in dev/test; the locally built image is tagged according to that environment's `APP_IMAGE`.
- The `./src:/app:ro` bind mount makes host source files appear inside the container. Because the code uses a plain HTTP server without an auto-reloader, **editing a file does not take effect in the existing process**; restart the API or use another dev override that enables an appropriate reloader.
- Host port `127.0.0.1:8080` publishes only on loopback; Redis remains unpublished.
- Never apply the dev source mount to staging/prod. Testing a production image is meaningful only if it runs the exact code packaged inside the image, not shadowed by a bind mount.
- `volumes` on the API service mounts **source code**; top-level `redis_data` is **data**. They serve different purposes and lifecycles.

### `.env.dev` file

~~~dotenv
APP_ENV=dev
APP_MESSAGE=hello-dev
APP_IMAGE=multi-env-api:dev-local
WEB_PORT=8080
~~~

In this lesson, this file holds only non-sensitive demo data. For sensitive information, use a secret store or runtime secrets instead of putting passwords into `.env.dev` and committing it.

### Starting dev

~~~bash
docker compose \
  -p menv-dev \
  --env-file .env.dev \
  -f compose.yaml \
  -f compose.dev.yaml \
  config -q

docker compose \
  -p menv-dev \
  --env-file .env.dev \
  -f compose.yaml \
  -f compose.dev.yaml \
  up -d --build

docker compose \
  -p menv-dev \
  --env-file .env.dev \
  -f compose.yaml \
  -f compose.dev.yaml \
  ps -a
~~~

Once the API and Redis are up:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/info
curl -i http://127.0.0.1:8080/counter
curl -i -X POST http://127.0.0.1:8080/counter
~~~

`/info` should return `environment=dev` and `message=hello-dev`. If values differ, do not immediately blame Docker "caching": verify which env file was read, whether any shell variable overrode it, which image/container is actually running, and whether the container was recreated after changing env.

### Editing code and applying changes

In the example without a reloader:

~~~bash
# After editing src/server.py:
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  restart api
~~~

`restart api` restarts the process to re-import source from the bind mount; **it does not apply changed environment variables or Compose settings**. If you modify `APP_MESSAGE` in the env file or change image/ports/mounts, run `up -d` so Compose reconciles and recreates containers when needed, or `up -d --force-recreate api` intentionally after verifying.

Using auto-reload or Compose Watch can be another dev optimization; avoid mixing a bind mount and Watch sync targeting the same path in a benchmark without understanding their interaction.

## 7. Override for Test/CI: `compose.test.yaml`

Unlike dev, test needs no host port or source bind mount sneaking host code in. The API runs from **the image built at CI time**, while the `smoke` container executes assertions over the internal network.

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    volumes:
      - ./tests:/tests:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    command: ["python", "-u", "/tests/smoke.py"]
~~~

Neither `compose.yaml` nor the test override defines `ports`. `smoke` calls `http://api:8000` over internal Docker DNS, so **CI does not need to bind a host port**.

### `.env.test` file

~~~dotenv
APP_ENV=test
APP_MESSAGE=hello-test
APP_IMAGE=multi-env-api:test-local
~~~

Dev and test images use distinct tags to reduce the risk of a test job accidentally overwriting dev's local tag. Still, Docker images are daemon-level resources and are not automatically isolated by `-p`; on shared runners or parallel runs, use unique per-job tags/build IDs if needed.

### `tests/smoke.py` file

~~~python
import json
from urllib.request import Request, urlopen

BASE = "http://api:8000"


def request_json(path, method="GET"):
    request = Request(
        BASE + path,
        data=b"" if method == "POST" else None,
        method=method,
    )
    with urlopen(request, timeout=5) as response:
        assert response.status == 200
        return json.load(response)


def main():
    health = request_json("/healthz")
    assert health["status"] == "ready", health

    info = request_json("/info")
    assert info["environment"] == "test", info
    assert info["message"] == "hello-test", info

    before = request_json("/counter")["counter"]
    after = request_json("/counter", method="POST")["counter"]
    assert after == before + 1, (before, after)

    print("smoke passed", flush=True)


if __name__ == "__main__":
    main()
~~~

The test verifies both **the right environment** and **Redis read/write behavior**. It does not assume the initial counter is 0, because a volume may persist across prior runs. In concurrent CI, each job must still isolate project/data so no other actor increments the same counter.

### Running tests with an isolated project

~~~bash
docker compose \
  -p menv-test-local \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  config -q

docker compose \
  -p menv-test-local \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  up -d --build api

docker compose \
  -p menv-test-local \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  --profile tests run --rm -T smoke
~~~

Expected output on success:

~~~text
smoke passed
~~~

`docker compose up -d --build api` handles the `redis` dependency per Compose semantics, waiting for Redis to be healthy before starting the API. `smoke` waits for the API to be healthy, yet **the script's assertions** are what confirm the test passes.

For a one-off test runner, the exit code of `docker compose run --rm -T smoke` is the PASS/FAIL signal for the CI shell; do not merely see `docker compose ps` show API healthy and ignore the test result.

### Cleaning up tests after recording results

~~~bash
docker compose -p menv-test-local --env-file .env.test \
  -f compose.yaml -f compose.test.yaml \
  --profile tests down
~~~

By default, `down` does not remove the `redis_data` named volume. If this is a **guaranteed disposable and isolated** test project, a runbook may use `down -v` to reclaim job-owned data volumes. Never copy `down -v` to staging/prod or a shared daemon without verifying data ownership.

## 8. Staging: `compose.staging.yaml` Must Use a Published Image

In staging, the goal is not rapid code edits, but **verifying a pre-built image artifact and runtime configurations close to the target environment**.

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Set APP_IMAGE to an approved immutable image reference}"
    ports:
      - "127.0.0.1:${WEB_PORT:?Set WEB_PORT for staging}:8000"
    restart: unless-stopped

  redis:
    restart: unless-stopped
~~~

The override has **no** `build`. The deployer must supply `APP_IMAGE` pointing to an image already on a registry, so Compose pulls/runs that image when requested. This is the difference from dev/test building from source.

### `.env.staging.example` template

~~~dotenv
APP_ENV=staging
APP_MESSAGE=hello-staging
WEB_PORT=8081
APP_IMAGE=registry.example.com/team/multi-env-api@sha256:<verified-digest>
~~~

This is a **template file with a placeholder**; `<verified-digest>` will not run until replaced by a real digest from a trusted source. Avoid using a mutable tag like `latest` to accurately compare staging with prod.

In an authorized staging environment with a real env file provided:

~~~bash
docker compose \
  -p menv-staging \
  --env-file .env.staging \
  -f compose.yaml \
  -f compose.staging.yaml \
  config -q

docker compose \
  -p menv-staging \
  --env-file .env.staging \
  -f compose.yaml \
  -f compose.staging.yaml \
  pull

docker compose \
  -p menv-staging \
  --env-file .env.staging \
  -f compose.yaml \
  -f compose.staging.yaml \
  up -d --no-build
~~~

These commands apply **only if** `.env.staging` contains real values and Docker context/registry permissions are appropriate. Do not run these commands against a production daemon without change approval.

If testing from the staging host itself, the loopback mapping above can be queried at `http://127.0.0.1:8081/info`. With a remote context, the loopback port is published on **the daemon host**, not necessarily the laptop running Docker CLI; do not assume `curl localhost` on your personal machine reaches a remote daemon.

## 9. Production: `compose.prod.yaml` Is Only a Baseline Requiring Further Hardening

A real production deployment needs auth, TLS, backups, logs/metrics, access control, and deployment workflows. This lesson illustrates only **Compose differences** between prod and dev/test:

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Set APP_IMAGE to an approved immutable image reference}"
    ports:
      - "127.0.0.1:${WEB_PORT:?Set WEB_PORT for production}:8000"
    restart: unless-stopped
    user: "65534:65534"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true

  redis:
    restart: unless-stopped
~~~

Purposes:

- **Never build** images on the production server: the source artifact has passed the build/test pipeline and is digest-pinned.
- **No `./src` bind mount**: code runs the exact contents packaged in the image.
- `user`/`read_only`/`tmpfs`/`cap_drop`/`no-new-privileges` reduce certain API process privileges, though they do not replace Docker daemon access control.
- `restart: unless-stopped` is a container/process restart policy; it does not automatically fix dependency failures or data corruption, nor guarantee uninterrupted availability.
- Loopback mapping assumes a trusted reverse proxy/ingress on **the same host** or an approved internal connectivity solution. Publishing on loopback alone does not provide HTTPS/auth for Internet clients.
- Redis in the lab remains unauthenticated with a demo volume, **not a secure production database configuration**. Design Redis ACLs/passwords, backup/restore, TLS/network isolation, resource policies, and monitoring before operating with real data.

### `.env.prod.example` template

~~~dotenv
APP_ENV=prod
APP_MESSAGE=hello-prod
WEB_PORT=8082
APP_IMAGE=registry.example.com/team/multi-env-api@sha256:<verified-digest>
~~~

Staging and prod env files can point to **the exact same approved image digest** when promoting an artifact. Benefit: API code and dependencies stay identical; differences reside in runtime config, data, and declared infrastructure. That is **a strong condition for reproducibility**, though it does not guarantee identical behavior when Redis state, CPU/architecture, feature flags, or networks differ.

### Before deploying

~~~bash
docker context show
docker compose -p menv-prod --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml config -q

docker compose -p menv-prod --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml config
~~~

This is an **inspection template**; full `config` can print interpolated environment values, so do not dump it to public CI logs if sensitive data is present. Only after verifying image digest, context, and deployment authorization should you run `pull`/`up` per organizational procedure.

Never use `down -v` in a production deployment flow: it can delete the Redis named volume along with its data. Changing `compose.prod.yaml` or `APP_ENV` **does not** replace migrations, backups, and a rollback plan.

## 10. Standard Commands Always Specify Three Things: Project, Variables, and File Set

To avoid semantic mistakes, every operation should know precisely:

1. **Project name:** `-p menv-dev`, `menv-test-local`, `menv-staging`, or `menv-prod`.
2. **Interpolation source:** `--env-file .env.dev`, `.env.test`, or the staging/prod env source.
3. **Compose files and order:** `-f compose.yaml -f compose.<environment>.yaml`.

Example full command:

~~~bash
docker compose \
  -p menv-dev \
  --env-file .env.dev \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

To view the list of services, images, or volumes in the effective model (depending on options supported by your Compose version):

~~~bash
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  config --services

docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  config --volumes
~~~

**Do not mix** an `up` command using the dev override with a `down` command missing `-p` or using a different file set without verifying resource scope; you may be inspecting or cleaning up **a different project**.

### `compose.override.yaml` has default auto-loading behavior to watch out for

When invoking Compose by default without explicit `-f`, Compose can automatically look for `compose.yaml` together with `compose.override.yaml` (or supported equivalents) by convention. Therefore **do not put dev/debug contents into `compose.override.yaml` assuming production will read only the base**, if deploy commands might omit `-f`.

In this lab, we choose explicit names `compose.dev.yaml`, `compose.test.yaml`, `compose.staging.yaml`, and `compose.prod.yaml`, passing `-f` explicitly. Special variables like `COMPOSE_FILE` can also alter the selected files if the operator's config/CLI is uncontrolled. When confirming what Compose actually loads, do not guess from directory names: check the invocation and `docker compose config` output in the same context.

## 11. How Compose Merges Multiple Files

Compose applies files in order: **later files adjust or augment the model from earlier files**. Yet "later file wins" is only an approximation: depending on **field type**, values may be replaced, merged by key, or merged as lists.

### 11.1. Mappings: merged by key

`compose.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_ENV: "${APP_ENV}"
      REDIS_HOST: redis
      LOG_FORMAT: json
~~~

`compose.dev.yaml`:

~~~yaml
services:
  api:
    environment:
      LOG_FORMAT: pretty
      DEBUG_HINT: "true"
~~~

Effective configuration (illustrative, with `APP_ENV=dev`):

~~~yaml
environment:
  APP_ENV: dev
  REDIS_HOST: redis
  LOG_FORMAT: pretty
  DEBUG_HINT: "true"
~~~

`LOG_FORMAT` is replaced by the same-named key in the dev file, yet `REDIS_HOST` from the shared file **does not disappear**. Do not copy the entire `environment` block just to change one value.

### 11.2. Scalars: later files can replace values

`image`, `restart`, `user`, `read_only`, or similar scalar fields can be overridden. Example:

~~~yaml
# compose.yaml
services:
  api:
    image: multi-env-api:local
~~~

~~~yaml
# compose.prod.yaml
services:
  api:
    image: registry.example.com/team/api:approved
~~~

After merging, `api.image` takes the value from the prod override. In the real lab, we also use `APP_IMAGE` with required/digest checks.

### 11.3. `command` and `entrypoint` have replacement semantics

If the shared file declares:

~~~yaml
services:
  worker:
    command: ["python", "worker.py", "--mode=normal"]
~~~

while the dev override declares:

~~~yaml
services:
  worker:
    command: ["python", "worker.py", "--mode=debug"]
~~~

the effective `command` value is the dev command, **not** the two lists concatenated into one long command. For `entrypoint`, expect corresponding override semantics as well. This is why you should not assume all YAML lists append.

### 11.4. `ports` is a special case — avoid declaring it in the shared file if environments differ

Suppose base has:

~~~yaml
services:
  api:
    ports:
      - "8080:8000"
~~~

and prod override adds:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8082:8000"
~~~

**Never assume** the later file completely replaces the `ports` list with the new entry. Compose has special merge rules for port mappings and can keep both bindings active if their identifying keys differ, resulting in unintended open ports or conflicts.

**How to avoid this in the lab:** base **declares no `ports`**, only dev/staging/prod overrides declare their respective mappings, and test needs no host port. If you must delete/replace an inherited list, check whether `!reset`/`!override` mechanisms are supported by your Compose version; do not copy new syntax without verifying the version.

### 11.5. `volumes` also has its own merge rules

A dev bind mount:

~~~yaml
services:
  api:
    volumes:
      - ./src:/app:ro
~~~

does not automatically delete service volumes with **different** targets from the shared file. Compose has merge rules for service mounts where the target path plays a key role. For prod, if the shared file already contains a dev bind mount, a prod override omitting `volumes` **cannot be considered a guarantee that the mount was removed**.

This is why **dev bind mounts must not be placed in the shared file in the first place**. Base holds the runtime topology; the dev file adds source mounts.

### 11.6. Lists, custom tags, and Compose versions

Some list fields merge, some replace according to specific rules, and some resources have uniqueness keys. When you need to clear or completely replace a merged value, compatible Compose versions support YAML tags like `!reset` and `!override` in certain contexts; `!override` requires a sufficiently recent Compose version.

Do not assume they are syntax-compatible across all older environments. If a project requires special tags, pin the minimum Compose version, test `docker compose config` on the target runners, and enforce controlled reviews. For new designs, the simplest approach is **never putting dev-only changes into the base**.

## 12. Variable Interpolation Occurs Before Merging the Model

Here is a subtle detail: Docker Compose **interpolates variable expressions per file before merging**. Thus an override file cannot act as a "post-hoc eraser" to mask broken required variable references in the base file.

Base example:

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be set}"
~~~

If `APP_IMAGE` is not supplied, `docker compose config` can fail **even if a subsequent override intends to replace the image**. Hence the shared configuration in the lab sets a default `${APP_IMAGE:-multi-env-api:local}`, while staging/prod files enforce the required check for released images.

### Common expressions

| Syntax | Behavior when variable is unset | When to use |
|---|---|---|
| `${VAR}` | Can become an empty string and warn if unset. | When an empty value is intentionally accepted. |
| `${VAR:-default}` | Uses default when unset **or empty**. | Safe demo/local values. |
| `${VAR-default}` | Uses default when **unset**, does not replace empty string. | When empty string carries distinct meaning. |
| `${VAR:?message}` | Fails with error if unset **or empty**. | Environment, image, host port, or required parameters. |
| `${VAR?message}` | Fails with error if unset. | When an empty string is still allowed by contract. |
| `${VAR:+replacement}` | Uses replacement if set and non-empty. | Intentional transformations; do not overuse to hide logic. |
| `${VAR+replacement}` | Uses replacement if set, even if empty. | Config cases distinguishing unset from empty. |
| `$$VAR` | Escapes `$` to pass literal `$VAR` into the model/container where appropriate. | When the variable must be evaluated by the shell inside the container rather than Compose. |

Default expressions use **Compose's interpolation source**, which does not mean the container automatically receives that variable; the container gets a variable only when declared via `environment`, `env_file`, or image `ENV`.

### Avoiding unintended shell overrides

With the invocation:

~~~bash
docker compose --env-file .env.test \
  -f compose.yaml -f compose.test.yaml config
~~~

if the shell already exports `APP_ENV=prod`, that value can take higher precedence than `.env.test` in interpolation sources. Consequently, the output can become `APP_ENV=prod` even though the test file specifies `test`.

Before running CI, use a controlled variable environment (clean runner workspace, no stray exports) and check `docker compose config`. When debugging, inspect **non-sensitive** shell variables; never upload full `env` or credential-bearing output to logs.

## 13. Distinguishing `--env-file` From `services.<name>.env_file`

Two similarly named features solve **two different problems**.

### 13.1. `--env-file` selects the Compose CLI interpolation source

Example:

~~~bash
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  config
~~~

`.env.dev` supplies values for expressions like `${APP_ENV}`, `${WEB_PORT}`, and `${APP_IMAGE}` **when Compose builds the model**. `--env-file` by itself does not guarantee every variable in that file is injected into container environments.

In the lab, the API container receives `APP_ENV` and `APP_MESSAGE` thanks to `services.api.environment` in the shared file:

~~~yaml
services:
  api:
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV via --env-file}"
      APP_MESSAGE: "${APP_MESSAGE:-hello-from-compose}"
~~~

Without this mapping, you cannot rely on `--env-file .env.dev` alone for the Python process to see `APP_MESSAGE` in `os.environ`.

### 13.2. `env_file:` passes runtime variables to **a single service**

This is a **standalone example**, not a required file in the main lab:

~~~yaml
services:
  api:
    env_file:
      - ./config/runtime-common.env
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV}"
~~~

`env_file:` specifies one or more files whose variable contents are loaded into the container environment for **that service** when Compose creates the container. These values follow Compose precedence semantics; if a key is also declared under the service's `environment`, `environment` typically takes higher priority, including cases where values are declared empty/unset per the corresponding rules.

Example `config/runtime-common.env`:

~~~dotenv
LOG_LEVEL=info
FEATURE_PREVIEW=false
~~~

The service then receives `LOG_LEVEL` and `FEATURE_PREVIEW`; however, another service does not automatically receive those variables unless it declares its own `env_file`.

### 13.3. Comparison table

| Criterion | `--env-file .env.dev` | `services.api.env_file: ...` |
|---|---|---|
| Which layer? | Compose CLI reading the model. | Container runtime environment configuration for one service. |
| What is it for? | Supplies variables for `${VAR}` and interpolation expressions. | Supplies environment variables to the container process. |
| Which services receive variables? | Does not automatically inject all keys into containers. | Only services declaring `env_file`. |
| Where configured? | Flag on the `docker compose` invocation. | YAML field inside a service. |
| Can shell variables affect it? | Yes, per interpolation source precedence. | May have different interpolation/precedence depending on syntax; check effective model. |
| Suitable for long-term secrets? | Not a secret vault. | Not a secret vault; variables can leak via inspect/process. |
| How to verify | `docker compose config` / filtered interpolation source. | Model `config` and container behavior using **non-sensitive** values. |

### 13.4. Automatic `.env` and the "I passed a file but got wrong values" error

When `--env-file` is omitted, Compose searches for `.env` based on working directory, project directory, and special variables depending on version and invocation. Having a `.env` file in a repository **does not** mean it is always the sole interpolation source.

To reduce confusion, **always pass `--env-file` explicitly** in runbooks and CI. Then verify:

~~~bash
docker compose -p menv-test-local --env-file .env.test \
  -f compose.yaml -f compose.test.yaml \
  config -q
~~~

If an exported shell variable overrides the env file, inspect sources limited to **non-sensitive** scope. Never troubleshoot by printing full `printenv` or `docker compose config --environment` into public artifacts, as they may contain sensitive values.

## 14. Each Environment Needs Its Own Project and Data State

### 14.1. Project name is not an environment property inside the application

This model uses `-p` as the Compose project identifier:

~~~bash
docker compose -p menv-dev ...
docker compose -p menv-test-local ...
docker compose -p menv-staging ...
docker compose -p menv-prod ...
~~~

For resources without absolute names or `external`, Compose typically creates containers, networks, and named volumes with project-related scoping/naming. For instance, `redis_data` can map to distinct volumes:

~~~text
menv-dev_redis_data
menv-test-local_redis_data
menv-staging_redis_data
menv-prod_redis_data
~~~

Exact names can be affected by Compose `name` fields or platform mechanics; **do not hardcode assumed physical names** in scripts. Inspect actual resources using Compose/Docker commands when needed.

### 14.2. `-p` does not isolate everything

| Resource | Automatically separated by project? | Risk |
|---|---|---|
| Compose-created containers | Typically scoped/named by project. | Daemon permissions can still affect other projects. |
| Default/user-defined Compose networks | Typically named differently across projects unless external/fixed name is used. | External networks can bridge multiple projects. |
| Normally declared named volumes | Typically named differently by project. | `external: true` or fixed `name:` can share volumes. |
| Host ports | **No.** All contend on the host/daemon. | Two projects both binding `127.0.0.1:8080` will collide. |
| Built/tagged images | **Not automatically scoped by project** if `image:` uses a fixed tag. | Two different projects can overwrite the same local image tag. |
| Docker daemon/context | **No.** Same daemon shares API access. | A privileged principal can affect other projects. |
| Host bind-mount files | **No.** Depends on the real host path. | Two projects can write to the same source/data path. |
| External volumes/networks | **No.** Owned/managed outside the project. | `down` does not change ownership; data can be shared. |

Therefore, the lab uses `APP_IMAGE=multi-env-api:dev-local` and `...:test-local` to reduce tag collisions. In parallel CI running on **the same daemon**, create a unique image tag per job or use isolated runners/builders; different project names alone do not stop builds from clobbering the same tag.

### 14.3. Dev/test/staging/prod Redis data is not "migrated" just by changing env

`redis_data` stores data in an actual volume. Switching from `-p menv-dev` to `-p menv-staging` does not "turn the dev volume into staging." A new project gets a new volume with empty Redis; an existing project preserves data across `down`.

Promoting schemas/data requires **separate** migrations, seeding, backup/restore, data masking, and operational workflows. Never treat copying `.env.prod` onto a host as a database migration step.

### 14.4. `down` and `down -v` behave differently

~~~bash
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

Regular `down` removes project containers and networks while **keeping named volumes**. This helps dev retain the counter across restarts.

~~~bash
docker compose -p menv-test-local --env-file .env.test \
  -f compose.yaml -f compose.test.yaml \
  down -v
~~~

`-v` can delete the project's named volumes, causing **loss of test data**. Use it only when volumes belong to a **confirmed disposable** CI/test project, never in production or on shared volumes. Never use `down -v` to fix routing/healthcheck errors.

### 14.5. Docker context is also part of the environment

Two commands with the same `-p menv-prod` running under different Docker contexts can point to **two different daemons**. Before operating on an environment with real data:

~~~bash
docker context show
docker compose -p menv-prod --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml \
  ps -a
~~~

In sensitive workflows, explicitly specify the approved context and verify the daemon before `pull`/`up`/`down`. Do not grant broad root-level daemon permissions just because a Compose file is named `prod`.

## 15. Should Profiles Replace Per-Environment Override Files?

**Do not treat `profiles` as an independent selector for dev/test/prod.** Profiles are meant to select optional services inside one model, such as a profiler, database UI, or one-shot smoke test.

In the lab:

~~~yaml
services:
  smoke:
    profiles: ["tests"]
~~~

This keeps `smoke` from starting automatically when only bringing up the API. However, profiles **do not**:

- Change host port 8080 to 8081.
- Swap a source-built image for a published digest.
- Remove a dev source code bind mount.
- Isolate Docker networks/volumes between projects.
- Authenticate who is allowed to run a sensitive service.
- Replace secret grants, auth/RBAC, or Docker daemon permissions.

A command directly targeting a profiled service can also run it without enabling the profile model-wide, depending on dependency conditions. Never treat a service being outside the default profile as a security policy.

**Proper coordination:** Override files describe environment differences; profiles select only **optional services** within that environment.

## 16. Secrets and Sensitive Config Must Be Separated From Ordinary Environment Variables

### 16.1. Values suitable for interpolation via env files

- `APP_ENV=dev/test/staging/prod`.
- Demo `APP_MESSAGE`, non-credential log levels.
- `WEB_PORT` for local/staging/prod loopback mapping.
- `APP_IMAGE` (image reference/digest containing no tokens).
- Non-sensitive feature flag names or public config paths.

### 16.2. Values that must not be committed to env files

- DB passwords, Redis admin tokens, API access tokens.
- TLS/SSH private keys, registry passwords/PATs.
- Connection strings with embedded credentials.
- Cloud credentials or CI session keys.

`--env-file` and `env_file` are not secret stores: values passed into container environments can leak via inspect/logs/crash dumps, and files on the host can be read by anyone with filesystem access.

### 16.3. Extension pattern with Compose runtime secrets

This is an **illustrative supplementary snippet**, not a required part of the running API–Redis lab:

~~~yaml
services:
  api:
    secrets:
      - api_credential
    environment:
      APP_CREDENTIAL_FILE: /run/secrets/api_credential

secrets:
  api_credential:
    file: "${APP_CREDENTIAL_FILE:?Set the approved local secret file path}"
~~~

Meaning:

- `APP_CREDENTIAL_FILE` in the **Compose CLI** is only the path to the source secret file on the host. That value is not the secret content.
- `APP_CREDENTIAL_FILE` inside the **container** can point to `/run/secrets/api_credential`; the app must actually read that file.
- Grant `api_credential` only to the service that needs it, not to every service in the project.
- Local Compose file secret mounts are not automatically an encrypted secret store, and file permissions/UID/mode may have implementation limits; verify on the real platform.

For production security, organizations can use a secret manager, machine identities, certificate rotation, and dedicated network controls. Merely replacing `.env.dev` with `.env.prod` does not make access control or secret lifecycles secure.

### 16.4. Registry credentials are a separate permission

If `compose.prod.yaml` uses a private image, Docker CLI/CI needs registry `pull` permission during image distribution. The running API container **does not** need the registry PAT by default. Do not mount `~/.docker/config.json` or the Docker socket into the API to "help pull images."

A digest-pinned image reference is not a credential; pull permissions and provenance/signature verification are independent steps. Separate build/push and deploy/pull identities under least privilege.

## 17. A CI Pipeline Using the Exact File Set and Capturing Failure Evidence

The Bash template below runs **only the test environment** from base + test override. It uses a unique project name and per-job image tag, preserves the test exit code, and captures logs before cleanup.

### `ci/integration.sh` file

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

# In CI, pass a normalized project/job name.
project="${1:-menv-ci-local}"

if [[ ! "$project" =~ ^[a-z][a-z0-9-]*$ ]]; then
  echo "Invalid project name: use lowercase letters/digits/hyphens" >&2
  exit 2
fi

# Prevent jobs on the same Docker daemon from overwriting one image tag.
export APP_IMAGE="multi-env-api:${project}"

mkdir -p artifacts

compose=(
  docker compose
  -p "$project"
  --env-file .env.test
  -f compose.yaml
  -f compose.test.yaml
)

finish() {
  local original_rc="$1"
  trap - EXIT

  if [ "$original_rc" -ne 0 ]; then
    "${compose[@]}" ps -a \
      > artifacts/compose-ps.txt 2>&1 || true

    "${compose[@]}" logs --timestamps --no-color --tail=200 \
      > artifacts/services.log 2>&1 || true
  fi

  # Clean up containers/networks, preserving data volumes by default.
  "${compose[@]}" --profile tests down \
    > artifacts/cleanup.log 2>&1 || true

  # Successful cleanup must not mask a prior test failure.
  exit "$original_rc"
}

trap 'finish "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.log 2>&1

"${compose[@]}" up -d --build api \
  > artifacts/startup.log 2>&1

"${compose[@]}" --profile tests run --rm -T smoke \
  > artifacts/smoke.log 2>&1

cat artifacts/smoke.log
echo "Integration test passed for project=$project"
~~~

Run on the lab machine:

~~~bash
bash ci/integration.sh menv-ci-demo
~~~

For concurrent CI runners, pass a **unique normalized ID** and use a separate workspace/artifact directory per job; otherwise, another job's `artifacts/smoke.log` can overwrite results. If a daemon is shared across untrusted code, separate project names/tags **do not replace runner isolation and Docker daemon permissions**.

### What does this script guarantee?

1. `config -q` validates the model from **the exact same two files** used at runtime.
2. `APP_IMAGE` is scoped per project to limit local tag collisions.
3. `up -d --build api` builds the image from source and starts Redis/API according to dependencies/health.
4. `smoke` executes assertions over service DNS and returns an exit code.
5. If any required command fails, `trap EXIT` captures `ps -a` and `logs` before running `down`.
6. `original_rc` is the original error code, unaffected by logs or cleanup commands.
7. Named volumes remain by default; disposable runners can add a separate volume-reclaim policy once sure data belongs solely to the job.

**Limitations:** This script is only a smoke test for the API–Redis example, not a complete integration suite. It does not produce JUnit XML, implement TLS/auth, or run migrations. Real CI needs test reporters, image signature policies, log redaction, artifact retention, and project-specific test suites.

## 18. Comparing Effective Configurations Without Guessing From Individual YAML Files

A change should be merged to a branch only when knowing **what each effective environment looks like**. With the exact lab files:

~~~bash
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml config -q

docker compose -p menv-test-local --env-file .env.test \
  -f compose.yaml -f compose.test.yaml config -q
~~~

Once approved staging/prod env files are provided:

~~~bash
docker compose -p menv-staging --env-file .env.staging \
  -f compose.yaml -f compose.staging.yaml config -q

docker compose -p menv-prod --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml config -q
~~~

### Expected outcome control table

| Characteristic | Dev | Test/CI | Staging | Sample Prod |
|---|---|---|---|---|
| `api.image` | Local dev tag | Local test/job tag | Approved registry digest | Approved registry digest |
| `api.build` | Yes | Yes | No | No |
| `api.volumes /app` | Bind `./src` read-only | No | No | No |
| `api.ports` | Loopback 8080 | No | Loopback 8081 (example) | Loopback 8082 (example) |
| `APP_ENV` | dev | test | staging | prod |
| `api.restart` | Default | Default | `unless-stopped` | `unless-stopped` |
| `api.read_only` | Default | Default | Default | `true` |
| `smoke` | No smoke service in file set | Yes, profile `tests` | No | No |
| `redis_data` | Dev project volume | Test project volume | Staging volume | Prod volume |
| App secret/registry auth | Unused in demo | Unused in demo | Dedicated policy | Mandatory dedicated policy before real deployment |

Most importantly: the effective configuration is not merely **the sum of YAML lines**. It is the final model after interpolation and merging, under the exact Docker context, profiles, and project name.

### Comparing configurations while avoiding secret leaks

One manual verification approach: save `docker compose config` output inside an internal workspace with appropriate permissions and compare the services/networks/volumes under review. However, **never** automatically upload full config output to public issues/CI: environment values, build args, or secret paths can be exposed.

For models with secret mounts, inspect grant names, secret sources, and authorized services; **do not print secret contents** to prove a configuration is "correct."

## 19. Diagnosing Multi-Environment Failures

| Symptom | Common cause | How to check |
|---|---|---|
| `APP_ENV` remains prod during test | Shell export `APP_ENV=prod` overrides `.env.test`. | Check non-sensitive interpolation sources, effective `config`, how CI sets env. |
| `config` reports missing `APP_ENV` | Wrong `--env-file` used or key missing from file. | Check invocation and approved env file contents. |
| Staging `config` reports missing `APP_IMAGE` | Required image reference unset or empty. | Verify staging env file, image digest, and registry permissions. |
| Dev runs new code while test runs old code | Dev bind mount masks old image; test ran different/unrebuilt image. | Check `build`, cache, Dockerfile `COPY`, source commit, and image tag. |
| Production accidentally mounts source | Bind mount placed in base or dev override loaded by mistake. | Check prod `config`, `-f` list, `volumes` mapping. |
| Prod exposes unexpected extra ports | Both base and prod declare `ports`; merge does not fully replace. | Check `config`/`port`; put ports only in environment-specific overrides. |
| Two environments clash on port 8080 | Host ports are not isolated by `-p`. | `docker compose port` and processes/containers binding host ports. |
| Two environments share Redis data | Same project used or fixed external/named volume. | `-p`, effective `volumes`, actual Docker volumes, Docker context. |
| Data lost after test cleanup | `down -v` removed volume or different project/volume name. | Check cleanup command and volume ownership. |
| `docker compose down` fails to stop target stack | Wrong `-p`, context, or working directory/file set. | `context show`, `ps -a` with the exact invocation used for `up`. |
| `up` runs old image despite env file change | Container not recreated, different image cache/tag, overridden variable. | `config`, image ID/digest, `up -d`, and `/info` smoke test. |
| Edited `.env.prod` yet `restart api` kept old env | Process restart does not recreate container with new environment. | Use `up -d` with right files, verify model and change approval. |
| CI job overwrites another job's image | Shared local image tag on shared daemon. | Use per-job/digest tags and isolated runners/builders. |
| `smoke` service starts in prod | Test override loaded by mistake or profile unexpectedly active. | `-f` list, `--profile`, `COMPOSE_PROFILES`, `config`. |
| Test cannot reach API via `localhost` | `localhost` in tester points to tester itself, not API. | Use `http://api:8000` over the shared network. |
| `depends_on` succeeds yet Redis crashes later | Startup ordering is not runtime dependency supervision. | Health/logs and retry/reconnect code; do not remove healthchecks. |
| Staging on remote daemon cannot find mount | Bind path belongs to daemon host, not automatically CLI laptop. | Docker context, volume/bind paths, ownership on actual host. |
| Prod image pull fails `denied` | Registry identity lacks permission or wrong image ref. | Check token read scope, repository, tag/digest, Docker CLI credentials. |

### Ordered investigation workflow

~~~mermaid
flowchart TD
    A["Stack behaves unexpectedly"] --> B["Identify context + project name"]
    B --> C["Identify --env-file and -f list"]
    C --> D["Run docker compose config -q"]
    D --> E{"Valid?"}
    E -->|No| F["Fix interpolation/schema/paths"]
    E -->|Yes| G["Inspect filtered effective model"]
    G --> H["Check build/image, mounts, ports,<br/>networks, secrets, volumes"]
    H --> I["ps -a, logs, healthcheck,<br/>smoke/integration requests"]
    I --> J{"Business logic and state right?"}
    J -->|No| K["Diagnose per service,<br/>dependencies/data, and logs"]
    J -->|Yes| L["Record PASS within<br/>test scope"]
~~~

Do not start by running `docker system prune` or `down -v` to "clean up" before knowing the root cause. Those commands can affect images/volumes outside the lab.

## 20. Common Anti-Patterns

### Anti-pattern A — Copying `compose.yaml` wholesale for every environment

~~~text
compose-dev.yaml:  300 independent lines
compose-test.yaml: 300 independent lines
compose-prod.yaml: 300 independent lines
~~~

When updating a healthcheck or dependency, one file can easily be missed. **Improvement:** Keep shared topology in base, and declare only differences in overrides. Still, do not force genuinely different stacks into an overly complex, unreadable base.

### Anti-pattern B — Base exposing ports/debug mounts by default

If base contains:

~~~yaml
services:
  api:
    ports:
      - "0.0.0.0:8080:8000"
    volumes:
      - ./src:/app
~~~

hoping the prod override will "turn them off," it is very easy to open ports unintentionally or ship source mounts to production. **Improvement:** Base has only internal networking and shared behavior; only the dev override may mount source or publish debug ports.

### Anti-pattern C — Changing only `APP_ENV=prod` and treating it as production deployment

Changing a string in an env file does not automatically:

- Swap the image to an approved artifact.
- Add TLS/auth to the HTTP API.
- Protect Redis with ACLs/secrets.
- Create backups and database migrations.
- Enforce secure Docker daemon permissions.
- Replace host resource limits/monitoring.
- Provide HA or rolling deployments.

**Improvement:** Have operational overrides, image/digest verification processes, security, data handling, and deployment authorization.

### Anti-pattern D — Using profiles as environment security

A `debug` profile service does not stop anyone with Docker API access from running it. Profiles select services; they do not restrict authorized users and do not replace secret/network permissions.

### Anti-pattern E — Believing `-p` isolates host ports and local images

Project name scopes certain Compose resources, **not the daemon, host ports, or fixed image tags**. Parallel CI must isolate image tags/runners and data too.

### Anti-pattern F — Validating only `compose.yaml` without validating overrides

`docker compose -f compose.yaml config -q` may pass while `compose.prod.yaml` has missing required variables, broken port mappings, or invalid new services. **Improvement:** Run `config -q` with each environment's exact file/env set in a CI matrix.

### Anti-pattern G — Letting environments "drift" with each person's shell

One developer exports `APP_ENV=prod` from an earlier task; another leaves `WEB_PORT=8080`; a CI runner inherits `APP_IMAGE` from a previous job. Even with identical env files, effective configs differ. **Improvement:** Isolate shells/runners, pass env files explicitly, verify the model, and log non-sensitive metadata.

### Anti-pattern H — Sharing one volume/database between test and prod

Tests altering data or wiping state can impact production. **Improvement:** Separate projects/daemons/volumes, credentials, and seed/test data; never use shared external volumes without explicit policy design.

## 21. Practice Exercises

### Exercise A — Classify shared vs. specific

For the `api` + `redis` stack, classify these items: Redis host, Redis volume, API healthcheck, Dockerfile build, host port, `APP_ENV`, image digest, dev bind mount, restart policy, and DB secret. Explain why each belongs in base, override, env file, or secret store.

**Pass criterion:** Distinguishes shared topology, runtime policy, and sensitive data.

### Exercise B — Start dev without editing Compose source

Run:

~~~bash
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml up -d --build
curl -fsS http://127.0.0.1:8080/info
~~~

**Pass criterion:** API returns `dev` and `hello-dev`; Redis is reachable only over the internal network. No edits to `compose.yaml` needed to change host ports.

### Exercise C — Run tests without publishing host ports

Use the exact two files `compose.yaml` and `compose.test.yaml`; enable the `tests` profile when invoking `smoke`. Explain why the job can call `api:8000` even though the host has no port mapping for the API service.

**Pass criterion:** Test passes via service DNS, without opening host ports for internal-only tests.

### Exercise D — Replace bind mount with image-based run

In dev, edit `src/server.py` and restart the API; in test, rebuild the API from source and verify. Explain why an old image can be shadowed by a dev bind mount and why CI must run at least once **without** mounting source.

### Exercise E — Distinguish `--env-file` and `env_file`

Suppose `.env.test` has `APP_MESSAGE=hello-test` while `services.api.environment` omits `APP_MESSAGE`. Is the test container guaranteed to receive that variable? Fix the model using one of two ways and verify via `/info` response.

**Pass criterion:** Does not treat `--env-file` as exporting all variables into every service.

### Exercise F — Catch a shell overriding an env file

In a lab environment, set `APP_ENV=prod` in the shell and try running tests with `--env-file .env.test`. Observe `config` and smoke assertions; then unset the shell override and re-run.

**Pass criterion:** Understands interpolation source precedence without hacking YAML to mask a polluted shell.

### Exercise G — Spot a `ports` merge bug

In a copy of the lab, intentionally add a published port to base and another port in the prod override. Inspect the effective model and document why keeping ports solely in overrides is safer.

**Pass criterion:** Does not assume every YAML list is completely replaced by later files.

### Exercise H — Isolate dev and test

Using two separate projects, increment the counter in dev then run tests; explain why test does not see dev's Redis volume. Then analyze the conflict if both attempt to publish the same host port.

**Pass criterion:** Distinguishes project-scoped volumes from global host ports.

### Exercise I — Try staging with a published image

With an authorized test registry, build/publish the API image, verify its digest, and use that image in `.env.staging`. Run `config -q` and `pull` before `up`. Explain why staging should have neither `build` nor source bind mounts.

**Pass criterion:** Distinguishes image distribution from build/development, without treating placeholder digests as real images.

### Exercise J — Build a three-environment CI matrix

Design CI running `config -q` for dev/test/staging, executing integration smoke only in test; add a step verifying staging metadata/digest. For prod, require approved image details and a pre-deploy gate.

**Pass criterion:** Does not run `config -q` on base alone and declare all environments valid.

### Exercise K — Diagnose wrong Docker context

Someone uses `-p menv-prod` on a laptop while Docker CLI points to a remote staging daemon. Write a checklist to identify context, endpoint, project, and safe commands before running `down`.

### Exercise L — Prod data and `down -v`

An operator wants to fix an API healthcheck failure by running `down -v` on prod. Explain why this can delete the Redis volume and propose a non-destructive plan inspecting logs/health/network.

### Exercise M — Design per-environment hardening

Compare dev/test/prod across image digest, non-root, read-only FS, secrets, TLS/auth, restart policy, resource limits, backups, and log retention. List what **cannot** be guaranteed merely by setting `APP_ENV=prod`.

### Exercise N — Minimize overrides

A teammate copied the entire `api` service into `compose.dev.yaml` just to add `ports` and `volumes`. Trim down the override and use `config` to prove environment, network, healthcheck, and `depends_on` are still inherited.

## 22. Review Questions

1. Why can copying the entire `compose.yaml` to dev/test/prod cause configuration drift?
2. How should **value** differences be distinguished from **behavior** differences when choosing env files vs. overrides?
3. Which components of the API–Redis lab are considered shared?
4. Why does the base file not publish host ports?
5. In what order does Compose merge two files when passing two `-f` flags?
6. Are mappings like `environment` merged by key or replaced completely?
7. Why should `command` not be assumed to be an additive list?
8. Why can `ports` in base cause errors when prod overrides with a different binding?
9. Why should dev source bind mounts not be placed in base?
10. When does `${VAR:?}` interpolation occur relative to merging?
11. Under what condition does `${VAR:-default}` differ from `${VAR-default}`?
12. How does `--env-file` differ from `services.api.env_file` in responsibility?
13. Why can a shell variable cause test values to differ from `.env.test`?
14. Which resources does `-p` isolate and which does it not automatically isolate?
15. Why can two CI jobs with separate project names still collide on host ports or image tags?
16. Why does a test container not need an API host port?
17. Can the `tests` profile replace a test override file or access controls?
18. Why does `docker compose restart api` fail to apply a new runtime environment when environment variables changed?
19. Why does matching staging/prod image digests not prove both environments behave identically?
20. Why should production not build images on the host when the goal is running approved artifacts?
21. When is `down -v` acceptable, and when is it dangerous?
22. How can Docker context cause `-p menv-prod` to operate on the wrong daemon?
23. Where should a DB secret be placed relative to `APP_MESSAGE`?
24. Why should a registry token used to pull images not be mounted inside the API container?
25. Which CI step catches a broken override before containers are created?
26. Why does `docker compose config -q` not replace business smoke tests?
27. If the API service is unhealthy while Redis is healthy, which sources of information should be inspected?
28. During an incident, how do you distinguish a config merge bug from stale volume data?
29. What metadata must be recorded so a colleague can reproduce a "works in dev, fails in prod" issue?
30. What principle keeps configurations small while allowing full review of every environment's differences?

## 23. Checklist Before Putting a New Environment Into Operation

| Item to verify | Expected evidence |
|---|---|
| Base holds only shared topology, no dev-only debug/host mounts? | Review `compose.yaml` and overrides. |
| `-f` file set accurate for environment and in right order? | CI/deploy command/runbook. |
| Project name and Docker context verified? | `docker context show`, invocation with `-p`. |
| Interpolation variables sourced from controlled inputs? | Reviewed `--env-file`/shell precedence. |
| Critical environments enforce required-variable checks? | `${VAR:?message}` for image/port/role. |
| Effective configuration valid? | `docker compose ... config -q` with exact file/env set. |
| Dev/test not accidentally loaded into prod? | Effective `build`, `volumes`, `ports`, and services output. |
| Prod uses an approved image digest, no source build? | Image ref/digest, build/publish provenance. |
| Host ports scoped appropriately? | Effective `ports`, bindings, and ingress/TLS policy. |
| Inter-service networking and DNS accurate? | `networks`, healthchecks, HTTP smoke tests. |
| Which environment owns data volumes? | Project/volume ownership, backup/retention. |
| Runtime secrets and registry auth separated? | Secret grants, CI identity, no plaintext leaks. |
| CI runs functional tests with proper exit code? | Smoke/integration results, failure logs. |
| No careless `down -v` on real data? | Dedicated cleanup procedure for disposable tests. |
| Migration, rollback, backup, monitoring plans exist? | Operational runbooks and change approvals. |
| Tested on target OS/architecture/daemon? | Version, context, image platform, and test logs. |

**Remember:** **Separating shared configuration from environment-specific changes reduces drift and deployment risk in Docker Compose.** Place service topology, networks, dependencies, healthchecks, and persistent data in `compose.yaml`; place dev builds/bind mounts, one-shot tests, staging/prod image digests, host ports, and hardening into the proper overrides; supply non-sensitive values via explicit interpolation sources. Every invocation must specify **project name + env file + Compose file list + Docker context**, validate with `docker compose config`, and only then operate and smoke-test. Cleanly separated configuration does not replace secret management, daemon permissions, registry controls, backups, or production monitoring.
