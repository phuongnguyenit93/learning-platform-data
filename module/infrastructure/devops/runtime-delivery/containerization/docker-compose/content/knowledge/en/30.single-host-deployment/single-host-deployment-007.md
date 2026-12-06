# Retaining Prior Image Versions Alongside Compatible Configurations for Rollback

In the **Single-Host Deployment** chapter, Docker Compose can move a multi-container application from an old configuration to a new one via `docker compose up -d`. When the new version fails, we usually want to **roll back** to restore the service quickly. However, Docker Compose does not offer an automatic "undo button" that reverts everything atomically like a database transaction: merely changing `image: app:latest` back to `app:old` or restarting containers can still fail because **environment variables, config files, secrets, networks, data schemas, or write behaviors have changed**.

This lesson addresses a practical requirement: **retaining the prior image version alongside its compatible configuration set so you can proactively roll back on a single Docker host**. That is a responsibility of the release process, not a feature automatically guaranteed by Compose.

Within **DEVOPS_DOCKER_COMPOSE**, we treat the application as a stack of API, PostgreSQL, network, volume, environment, secret, and healthcheck. A rollback-capable release requires all of the following simultaneously:

- **Right image version still pullable/readable:** ideally an immutable digest reference, or at least a managed non-overwritable tag with saved image ID/digest.
- **Matching configuration manifest:** values such as feature flags, protocols, endpoints, commands, mounts, ports, healthchecks, and secret identities must match that image.
- **Still-compatible data and schema:** rolling back an image **does not revert a named volume/database to an old state**. Migrations need strategies supporting the old version or a separate controlled data recovery plan.
- **Clear verification and decision workflow:** before upgrading, know what is running; after upgrading, watch signals; if it fails, select the verified old release and re-verify.
- **Feasibility on the same host:** enough disk to hold artifacts, capacity for images, backups, and other containers; never accidentally pruning prior images.

The hands-on lab uses **two Python API images** (`1.0` and `2.0`) with distinct response shapes, paired with **two release config files**; PostgreSQL stores data in a named volume with its password via a Compose secret. You will deploy v1, upgrade to v2, then roll back to v1 **without deleting the database volume**, while observing why container health alone does not prove business compatibility.

> **Core principle:** Reliable rollback means **restoring a verified release tuple**, not merely swapping an image tag string.

## 1. Defining a "Rollback-Capable Release"

A release in Docker Compose should be understood as the full set of elements shaping application behavior:

~~~text
Release R =
  image reference / digest
+ Docker Compose config (exact -f list, profiles, project)
+ matching environment and config files
+ secret references / access rights / version
+ compatible database schema and data
+ dependencies / runtime constraints
+ healthcheck, smoke tests, and success criteria
~~~

Not every component lives in one file. For example:

- `image: registry.example.com/team/api@sha256:...` specifies a concrete container artifact (for its registry/platform).
- `compose.yaml` and overrides determine commands, env, ports, networks, mounts, and healthchecks.
- `--env-file releases/v1.env` supplies **Compose interpolation** variables for release v1.
- Secret files or a secret manager supply credentials; release records typically store only **references**, never plaintext secrets in Git.
- Database schema/data lives in the PostgreSQL volume, having a **lifecycle separate from the API image**.

### What Compose Can and Cannot Reverse

| Item | Roll Back by Selecting Old Release? | Notes |
| --- | --- | --- |
| API image | **Yes, if old image remains accessible** | Use immutable tags/digests or evidenced image IDs. |
| Environment declared in Compose | **Yes, if old config snapshot is kept** | Requires `up`/recreation to inject into containers. |
| Command, entrypoint, mounts, network membership | **Conditionally** | Must keep matching files and ensure target resources still exist. |
| Secret references/credentials | **Conditionally** | Old secrets may have been revoked; never store plaintext for ad-hoc recovery. |
| Database schema | **Not automatically** | Requires backward-compatible migrations or dedicated schema rollback. |
| Data written by the new release | **Not automatically** | Remains in the volume/DB; old code may fail to read it. |
| Processed requests and side effects | **No** | Emails, payments, messages, caches, webhooks cannot be "undone." |
| Old container logs | **Not guaranteed** | Local logs can vanish when containers are deleted; collect before recreating. |
| Zero-downtime recovery | **Not guaranteed** | Single-host Compose may recreate and cause a service gap. |

**Do not equate application rollback with restoring data from backup.** Restoring a database is a separate operation that can lose data written after the backup timestamp. It requires decisions on RPO/RTO, consistency, permissions, and coordination across write-heavy services.

## 2. Why Can an Old Image Tag Not Truly Be Old?

Docker images have multiple identifiers with varying stability levels.

### 2.1. A Tag Is a Reassignable Label

~~~yaml
services:
  api:
    image: registry.example.com/team/api:stable
~~~

Tags like `stable`, `latest`, or even `1.0` are **not inherently immutable**: anyone with push rights can point that tag at another image. If `:stable` pointed to image A yesterday and image B today, deploying `:stable` again does not guarantee reverting to yesterday's bytes.

Release-based tags like `:2026.11.30-1` are easier to read than `:latest`, yet still need registry **tag immutability policies** and digest checks. Never rely solely on a tag name to prove image contents.

### 2.2. Digests Identify Artifact Content in the Registry

Illustrative example (digest is not a real runnable value):

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

In real deployments, replace this with the actual digest of a pushed/verified image. For multi-architecture images, understand manifest/index digests, architectures, and the host's matching image. Digests provide a stabler reference than tags, yet **still require the registry to retain the artifact and the host to hold pull rights**. If the registry deleted the manifest/layers, a digest recorded in a file cannot make the artifact reappear.

### 2.3. Host Image IDs and Registry Digests Are Not the Same Thing

On a host, inspect:

~~~bash
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker image inspect rollback-demo-api:2.0 --format '{{.Id}}'
docker image ls --digests
~~~

`.Id` is usually the Docker Engine's internal image ID. `RepoDigests` (when present) reflects registry references; images built purely locally may **lack a registry digest**. Therefore, the local lab does not require printing `RepoDigests`.

| Identifier | Purpose | Limitations |
| --- | --- | --- |
| Tag `api:1.0` | Easy to recognize and select | Can be overwritten. |
| Registry digest `@sha256:...` | Pins exact registry artifact content | Artifact must be retained, pullable, and match host platform. |
| Local image ID | Identifies an image already on the Engine | Does not replace a multi-host storage/distribution policy. |
| Source Git commit | Traces source/build instructions | Same source does not guarantee identical image builds if dependencies/base images shift. |
| Release manifest/config snapshot | Records which image paired with which config | Does not revert DB or external side effects. |

### 2.4. Preserve the Old Image Before Deploying the New One

Pre-upgrade workflow before replacing v1 with v2:

~~~text
Confirm v1 running → record image ref + digest/ID
→ confirm v1 exists in registry/local → save v1 release config
→ keep pull rights / v1 retention → then deploy v2
~~~

Remembering `docker compose images` or a post-upgrade screenshot is insufficient; you need a reusable release record, ideally in Git or an audited release artifact store.

**Avoid running `docker image prune -a` or age-based registry cleanup without respecting the rollback window.** Removing the v1 container after an upgrade can leave the old image unreferenced and vulnerable to cleanup policies. Keeping the tag without retaining image/layers blocks rollback when pulls fail.

## 3. Keeping Image and Compatible Configuration Paired

A straightforward pattern uses small files, each describing one release:

~~~text
releases/
  v1.env
  v2.env
compose.yaml
~~~

Examples:

~~~dotenv
# releases/v1.env
APP_IMAGE=registry.example.com/team/api@sha256:<digest-v1>
EXPECTED_RELEASE=1.0
RESPONSE_FORMAT=classic
HOST_PORT=18080
~~~

~~~dotenv
# releases/v2.env
APP_IMAGE=registry.example.com/team/api@sha256:<digest-v2>
EXPECTED_RELEASE=2.0
RESPONSE_FORMAT=structured
HOST_PORT=18080
~~~

**The two digests above are placeholders**, not directly runnable. In the lab below, replace them with the real locally built tags `rollback-demo-api:1.0` and `rollback-demo-api:2.0`. In production, release files should hold **real image digests** rather than relying on mutable tags.

Compose reads variables via `--env-file`:

~~~bash
docker compose --env-file releases/v1.env config
docker compose --env-file releases/v2.env config
~~~

When `compose.yaml` references `APP_IMAGE` and `RESPONSE_FORMAT`, the two commands render **two distinct models**. That is intentional: image v1 pairs with config v1, and image v2 pairs with config v2.

### Distinguishing `--env-file` from `services.env_file`

- `docker compose --env-file releases/v1.env` is the **Compose CLI interpolation source** for expressions like `${APP_IMAGE}`.
- `services.api.environment` determines which keys enter the API container.
- `services.api.env_file` (when declared) is a separate **service runtime environment source**.
- Variables present only in `--env-file` that are never referenced or mapped into service `environment` **do not automatically appear inside containers**.

Thus a release file can carry `APP_IMAGE` solely for Compose while the API remains unaware of the image name; keys like `EXPECTED_RELEASE`/`RESPONSE_FORMAT` enter the container via `environment`.

### Shell Environment Can Override the Release File

POSIX shell example:

~~~bash
EXPECTED_RELEASE=2.0 docker compose --env-file releases/v1.env config
~~~

Here, `EXPECTED_RELEASE` from the shell can take precedence over the release file, yielding a model combining **image v1 + expected config v2**. Automation must therefore sanitize variable sources and avoid running release commands inside shells carrying stray overrides.

**Review rule:** do not just eyeball `releases/v1.env`; render the **effective model inside the exact deploy command environment** and verify image, env, ports, mounts, networks, and dependencies.

## 4. Choosing Rollback Scope on a Single Host

Local Docker Compose manages **one project** containing multiple containers and shared resources. When reverting the API image, there is usually no reason to roll back PostgreSQL data or recreate the entire DB simply because the new API failed.

### Grouping Resources by Lifecycle

| Group | Example | Policy During API Rollback |
| --- | --- | --- |
| Stateless services | API, frontend, workers | Can recreate from verified prior image + config. |
| Stateful services | PostgreSQL, persistent Redis | Preserve state; change only with a separate plan. |
| Named volumes | `db_data` | **Do not delete**; does not rewind to prior point in time. |
| Docker networks | `backend` | Keep if connectivity contracts remain intact. |
| Secret files / secret manager | `db_password`, API tokens | Keep/rotate per compatibility and security policy. |
| External resources | Brokers, object storage, SMTP, payment APIs | May still hold data/events emitted by v2. |
| Release artifacts | Registry images + release configs | Retain long enough to actually redeploy v1. |

In a simple project, `docker compose --env-file releases/v1.env up -d api` tells Compose to reconcile the API service to the v1 model, though dependency impacts depend on config/service selection and changes made. **Never guarantee that every `up` touches only one container**; inspect effective config, change plan, and runtime state before/after.

### Application Rollback Does Not Equal Database Rollback

~~~mermaid
sequenceDiagram
    participant O as Deployer
    participant C as Docker Compose
    participant API as API container
    participant DB as PostgreSQL volume
    O->>C: Deploy v1 (image + config v1)
    C->>API: Run v1
    API->>DB: Read / write data
    O->>C: Deploy v2 (image + config v2)
    C->>API: Recreate v2
    API->>DB: Data keeps being written
    O->>C: Rollback v1 (image + config v1)
    C->>API: Recreate v1
    API->>DB: Read current DB state
    Note over DB: DB does not revert to old snapshot
~~~

For v1 to run safely after v2, the old code **must understand the current data and schema**, or operations needs a separately designed and tested data conversion/recovery plan. `docker compose down --volumes` is not a rollback.

## 5. Data Conditions: Forward/Backward Compatibility of Migrations

The biggest bottleneck in rollbacks is usually not Docker commands, but **schema/data compatibility**.

### 5.1. Three Basic Scenarios

| Change Introduced in v2 | Is Returning to v1 Safe? | Why |
| --- | --- | --- |
| Added a nullable column; v1 ignores it and still works | **Potentially** | Additive schema does not break old queries, though new data still needs checking. |
| Renamed/dropped a column v1 still queries | **No**, unless a compatibility layer exists | V1 hits SQL errors because the old column is gone. |
| V2 writes a new value format v1 cannot parse | **Uncertain**, even if schema didn't change | Data written by v2 may be unreadable by v1. |
| V2 only adds an index | **Usually lower risk** | Still requires checking behavior, locks/load, and exact compatibility. |
| Changed data encoding/encryption/compression | **High risk** | V1 may fail to decrypt/decode. |
| Upgraded PostgreSQL major version / data directory format | **Cannot simply revert DB image** | Major DB upgrades/downgrades need specialized procedures, not app rollback. |

### 5.2. Expand → Migrate → Contract Strategy

A safer workflow for compatible DB changes:

1. **Expand:** add new structures in ways old code continues working (e.g., nullable columns, new tables, additive APIs without dropping old paths).
2. **Run old and new versions compatibly during transition** if architecture requires overlap.
3. **Deploy v2:** use and write data using contracts v1 still understands, or dual-write/maintain reader compatibility where appropriate.
4. **Observe and preserve the rollback window:** do not drop old fields/columns while rolling back to v1 remains an option.
5. **Contract:** remove legacy schema/behavior **after the rollback window closes** and no old consumers remain.

**Adding a nullable column is not always enough.** If v2 starts writing a new enum state like `PAYMENT_PENDING_REVIEW` while v1's `switch` only handles three older states, rollback can still break even with zero schema changes.

### 5.3. Backups Do Not Mean Zero-Data-Loss Rollback

Before risky migrations, take verified backups and plan recovery. However, restoring a pre-upgrade snapshot will **discard or alter state written after that point** unless specialized replay/merge mechanisms exist. That is a separate business and operational decision—never automated blindly just because v2 errored.

For systems handling payments, orders, queues, or external side effects, account for reconciliation, idempotency, event replay, and the difference between **RTO** (recovery time) and **RPO** (acceptable data loss). A system unable to read v2 data using v1 may require **roll-forward/hotfix on v2** instead of rolling back.

## 6. Reproducible Lab: Build Two Images and Keep Two Release Configs

This lab builds two API images from the same demo source with **version metadata baked into the image**. The app verifies whether the image release matches runtime configuration, and returns two distinct HTTP payload shapes to simulate contract-breaking changes.

Keep this distinction clear: because both builds share demo Python code, the difference lies in `IMAGE_RELEASE` baked at build time and its paired configuration; this **simulates the rollback mechanism**, not two full independent product codebases. In production, v1 and v2 images hold genuinely different build artifacts and require independent testing.

### 6.1. Host Directory Structure

~~~text
compose-rollback-lab/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   └── server.py
├── releases/
│   ├── v1.env
│   └── v2.env
└── secrets/
    └── db_password.txt
~~~

Requires Docker Engine (or Docker Desktop with Linux containers), Docker Compose CLI v2, and ability to use `python:3.12-alpine` and `postgres:16-alpine`. Note local lab image names are **not pushed to a registry**. When cleaning machines or moving hosts, save/push artifacts deliberately.

Create `secrets/db_password.txt` containing a **lab-only, non-empty, single-line password**. Never use a production password and never commit this file to Git. Ensure it exists before Compose creates PostgreSQL.

### 6.2. `app/Dockerfile`: Bake Release ID into the Image

~~~dockerfile
FROM python:3.12-alpine

ARG RELEASE_VERSION
RUN test -n "$RELEASE_VERSION"

ENV IMAGE_RELEASE=$RELEASE_VERSION
WORKDIR /app
COPY server.py /app/server.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
~~~

- `ARG RELEASE_VERSION` is a **build-time** input; `ENV IMAGE_RELEASE` freezes that value into the image.
- `RUN test -n` blocks builds missing a version; this is a simple check, not artifact provenance verification.
- `USER 10001:10001` runs the process as non-root; the Python source needs no file writes.
- `EXPOSE 8000` is image metadata; **it does not publish a host port**. Publishing happens in Compose.
- In the lab, images differ via `IMAGE_RELEASE`. Never use `latest` or overwrite tag `1.0` with a v2 build.

Build both separately tagged images from the lab root:

~~~bash
docker build -f app/Dockerfile \
  --build-arg RELEASE_VERSION=1.0 \
  -t rollback-demo-api:1.0 app

docker build -f app/Dockerfile \
  --build-arg RELEASE_VERSION=2.0 \
  -t rollback-demo-api:2.0 app
~~~

Inspect:

~~~bash
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker image inspect rollback-demo-api:2.0 --format '{{.Id}}'
docker image ls rollback-demo-api
~~~

Expect two distinct image IDs. **If tag v1 is rebuilt with different contents, it is no longer the verified v1 release.** In real environments, pin by registry digest and enforce retention on exact artifacts rather than trusting local tags as immutable.

### 6.3. `app/server.py`: Verify Release/Config Pairing and API Contract

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


IMAGE_RELEASE = os.environ.get("IMAGE_RELEASE", "unknown")
EXPECTED_RELEASE = os.environ.get("EXPECTED_RELEASE", "")
RESPONSE_FORMAT = os.environ.get("RESPONSE_FORMAT", "")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))

# Intentionally simple compatibility map for illustration.
COMPATIBLE_FORMATS = {
    "1.0": "classic",
    "2.0": "structured",
}


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


def config_compatible():
    return (
        IMAGE_RELEASE == EXPECTED_RELEASE
        and COMPATIBLE_FORMATS.get(IMAGE_RELEASE) == RESPONSE_FORMAT
    )


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        # Do not print queries, headers, or tokens in the lab.
        pass

    def do_GET(self):
        path = urlsplit(self.path).path
        db_ok = db_tcp_ready()
        ready = config_compatible() and db_ok

        if path == "/health":
            self.send_json(
                200 if ready else 503,
                {
                    "status": "ok" if ready else "not_ready",
                    "release_compatible": config_compatible(),
                    "db_tcp_reachable": db_ok,
                },
            )
            return

        if path == "/info":
            self.send_json(200, {
                "image_release": IMAGE_RELEASE,
                "expected_release": EXPECTED_RELEASE,
                "response_format": RESPONSE_FORMAT,
                "release_compatible": config_compatible(),
                "db_tcp_reachable": db_ok,
            })
            return

        if path == "/payload":
            if not ready:
                self.send_json(503, {"error": "not_ready"})
            elif RESPONSE_FORMAT == "classic":
                self.send_json(200, {"value": "ready"})
            else:
                self.send_json(200, {"data": {"value": "ready"}})
            return

        self.send_json(404, {"error": "not_found"})


if __name__ == "__main__":
    print(
        "Starting image release=" + IMAGE_RELEASE
        + " expected=" + EXPECTED_RELEASE
        + " format=" + RESPONSE_FORMAT,
        flush=True,
    )
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    server.serve_forever()
~~~

API listens on container port `8000`. Endpoints:

- `/health` reports healthy only if the **image release matches the expected value**, the response format matches, and PostgreSQL accepts TCP connections.
- `/info` exposes a **non-sensitive allowlist of demo fields** for inspection.
- `/payload` returns `{"value":"ready"}` in v1 and `{"data":{"value":"ready"}}` in v2. This deliberate break shows **HTTP health passing does not prove v1 clients are compatible with v2**.
- `db_tcp_ready` checks TCP reachability, **not** PostgreSQL username/password, schema, or real queries.
- The app touches no Docker socket, dumps no environment/secrets, and needs no root privileges.

**Lab limitation:** The demo Python server implements neither graceful connection draining nor an HA reverse proxy. Recreating the single replica may briefly drop traffic. Production needs proper shutdown, readiness, proxies/load balancers, and business-path testing.

### 6.4. Two Release Files Matched to Two Images

`releases/v1.env`:

~~~dotenv
APP_IMAGE=rollback-demo-api:1.0
EXPECTED_RELEASE=1.0
RESPONSE_FORMAT=classic
HOST_PORT=18080
~~~

`releases/v2.env`:

~~~dotenv
APP_IMAGE=rollback-demo-api:2.0
EXPECTED_RELEASE=2.0
RESPONSE_FORMAT=structured
HOST_PORT=18080
~~~

These files define **release pairs**. `HOST_PORT` stays constant so clients call the same address across upgrades and rollbacks. Never put database passwords here; Compose secrets handle credentials separately.

**Immutability note:** `v1.env` must also be preserved via an immutable release commit/tag/artifact outside ad-hoc edits. If someone edits `v1.env` after an incident, you may no longer have the exact model v1 originally ran. Production should use release manifests capturing digests, commits, and config checksums.

### 6.5. `compose.yaml` Consuming Image and Config from Release Files

~~~yaml
name: rollback-single-host-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "labuser"
      POSTGRES_DB: "labdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: "${APP_IMAGE:?set APP_IMAGE in the release env file}"
    init: true
    environment:
      EXPECTED_RELEASE: "${EXPECTED_RELEASE:?set EXPECTED_RELEASE}"
      RESPONSE_FORMAT: "${RESPONSE_FORMAT:?set RESPONSE_FORMAT}"
      DB_HOST: "db"
      DB_PORT: "5432"
    ports:
      - "127.0.0.1:${HOST_PORT:-18080}:8000"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 3s
      retries: 10
      start_period: 5s
    stop_grace_period: 15s

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Why omit `build:` from `api`?** We want `up` to select **the pre-built and retained image artifact**, rather than accidentally building a fresh image from current source during rollback. Building is a pre-release step separated from rollout. Production workflows should pull digest-verified artifacts before replacing containers.

**Why isn't the DB rolled back with the API?** In this lab, PostgreSQL uses one stable base image while the named volume preserves PGDATA across API v1/v2 switches. This lesson focuses on API+config rollback; DB major versions/data require separate upgrade/recovery policies. Production should also pin PostgreSQL digests/versions and control upgrades rather than using floating tags long term.

**Why `depends_on.condition: service_healthy`?** Compose waits for DB health when starting the API per CLI capabilities. That reduces startup races, yet does not replace database authentication testing, auto-roll back failing business logic, or guarantee DB health forever.

**Why `127.0.0.1:18080`?** The lab allows access only from tools on the same host, avoiding publishing the endpoint on all interfaces. Real deployments need TLS, reverse proxies, firewalls, and identity controls. If that host port is already taken, pick another free port **consistently across both releases**.

## 7. Preflight: Proving Both Releases and Artifacts Are Ready

From `compose-rollback-lab`:

~~~bash
test -f ./app/Dockerfile
test -f ./app/server.py
test -f ./compose.yaml
test -f ./releases/v1.env
test -f ./releases/v2.env
test -s ./secrets/db_password.txt

docker compose version
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker image inspect rollback-demo-api:2.0 --format '{{.Id}}'

docker compose --env-file releases/v1.env config -q
docker compose --env-file releases/v2.env config -q
~~~

In an interactive shell, `test` commands return exit codes without automatically halting the terminal. In CI scripts, enable `set -e` or explicit checks so execution stops if an image or secret is missing.

### Compare Both Rendered Models

~~~bash
docker compose --env-file releases/v1.env config
docker compose --env-file releases/v2.env config
~~~

Inspect `services.api`:

| Field | V1 | V2 |
| --- | --- | --- |
| `image` | `rollback-demo-api:1.0` | `rollback-demo-api:2.0` |
| `EXPECTED_RELEASE` | `1.0` | `2.0` |
| `RESPONSE_FORMAT` | `classic` | `structured` |
| `ports` | Host loopback `18080` → 8000 | Unchanged |
| `DB_HOST` | `db` | `db` |
| `db`, network, secret, volume | Unchanged | Unchanged |

**This is the lab's compatibility contract.** If model v1 accidentally carried image v2 alongside `EXPECTED_RELEASE=1.0`, stop before deploying; `docker compose config -q` checks syntax only and does not know those two values must align semantically.

### Local Image Check Does Not Prove the Tag Was Never Overwritten

`docker image inspect rollback-demo-api:1.0` confirms an image exists on the current Engine. It does **not** prove that image is the exact one that ran before upgrading if the tag was reassigned. In real systems, compare the digest/ID saved in the approved release record against what is about to deploy.

### Do Not Print Secrets to Logs During Checks

Verify `secrets/db_password.txt` exists and is non-empty; **never run `cat` to dump its contents into CI logs**. `docker compose config` can print secret paths and environment values, so treat production output as potentially sensitive.

## 8. Deploy v1 and Record the Baseline

### 8.1. Stand Up Stack with Release v1

~~~bash
docker compose --env-file releases/v1.env up -d --wait db api
docker compose --env-file releases/v1.env ps -a
docker compose --env-file releases/v1.env logs --tail=50 api
docker compose --env-file releases/v1.env logs --tail=50 db
~~~

On Compose CLIs supporting `--wait`, the command waits for services to reach running/healthy; on older CLIs, run `up -d db api` and inspect `ps`/`logs`/`curl` manually. PostgreSQL may initialize on first boot and take a moment before passing its healthcheck.

Do not treat `--wait` as a complete canary test: it relies on running/healthy status, leaving business requests unverified.

### 8.2. Smoke Test from Host

~~~bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
~~~

Expect `/info` to return values equivalent to:

~~~json
{
  "image_release": "1.0",
  "expected_release": "1.0",
  "response_format": "classic",
  "release_compatible": true,
  "db_tcp_reachable": true
}
~~~

And `/payload`:

~~~json
{"value": "ready"}
~~~

This is the lab's **v1 contract**. An older client reading the top-level `value` key parses it cleanly.

### 8.3. Record Current State Before Upgrading

~~~bash
docker compose --env-file releases/v1.env ps -q api
docker compose --env-file releases/v1.env images
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker compose --env-file releases/v1.env ps -a
~~~

Record in a controlled release record: image ID/digest, config revision/commit, project name, Docker context/host, timestamp, smoke results, required secret references, and schema compatibility status. Never paste raw `docker inspect` into tickets if it may expose sensitive environment variables.

**Good release practice:** mark v1 as **last known good** only after required smoke/integration tests pass. "Previous image" does not automatically mean "last good version"; if v1 was already broken, rolling back to v1 will not recover service.

## 9. Upgrade to v2 on the Same Compose Project

### 9.1. Pre-Change Checks

Before applying v2, confirm:

- Image v1 **still exists** locally or in the registry; do not prune it.
- `releases/v1.env` stays intact and can be re-rendered.
- Image v2 and `releases/v2.env` are a tested pair.
- Migrations/schemas/database contracts still let v1 run if rollback is needed.
- Secrets remain valid for both images, or a safe credential transition exists.
- A plan covers service interruption while the single API replica recreates.
- Rollback decision owners/rules and watched metrics are defined.

### 9.2. Deploy v2

~~~bash
docker compose --env-file releases/v2.env config -q
docker compose --env-file releases/v2.env up -d --wait api
docker compose --env-file releases/v2.env ps -a
docker compose --env-file releases/v2.env logs --tail=50 api
~~~

Because the API `image` and `environment` changed, Compose reconciles the service container for the v2 model; the API is normally **recreated**. `db` config in the lab did not change, and the database volume remains preserved.

Note: `up -d --wait api` can still interact with dependencies per `depends_on`/service selection and Compose rules. **Never promise a deployment touches only the API** if the overall model or dependencies also changed. Compare states/IDs before and after to see what actually happened.

### 9.3. Verify v2

~~~bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
~~~

Expected `/info`:

~~~json
{
  "image_release": "2.0",
  "expected_release": "2.0",
  "response_format": "structured",
  "release_compatible": true,
  "db_tcp_reachable": true
}
~~~

`/payload`:

~~~json
{"data": {"value": "ready"}}
~~~

**Crucial insight:** both releases can be **healthy**, yet their JSON shapes differ. If an external client still reads `response["value"]` without supporting `response["data"]["value"]`, deploying v2 breaks clients **even though `docker compose up --wait` succeeded**. That is why rollouts need consumer-level smoke/contract tests, not just HTTP 200 on health endpoints.

### 9.4. When to Choose Rollback?

Signals usable as rollback triggers:

| Signal | Source | Decision |
| --- | --- | --- |
| API healthcheck unhealthy | `ps`, health inspect, logs | Check setup/dependencies; roll back if v2 fails to recover within threshold. |
| HTTP/5xx errors rise post-release | Proxy/monitoring | Compare to baseline, determine blast radius, consider rollback. |
| Legacy clients fail parsing new JSON | Consumer contract/integration tests | V2 introduced a protocol regression; roll back while data stays compatible. |
| p95/p99 latency spikes sharply | Metrics/traces | Check CPU/memory/DB/load before deciding. |
| PostgreSQL data/schema changed breaking v1 | Migration report/compatibility tests | **Never roll back blindly**; evaluate roll-forward/hotfix or approved recovery. |
| Critical security defect in v1 | Security review | Do not revert to a severely vulnerable image if a safer fix exists. |

## 10. Roll Back: Select **Both Image v1 and Config v1**

Suppose v2 breaks existing clients in the lab. Since the lab performed no v1-breaking SQL migration, we can revert to the v1 pair.

### 10.1. Verify Artifacts and Render Before Rolling Back

~~~bash
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker compose --env-file releases/v1.env config -q
docker compose --env-file releases/v1.env config
~~~

Check release-critical fields: image is `1.0`, `EXPECTED_RELEASE=1.0`, `RESPONSE_FORMAT=classic`, host port stays `18080`, and network/secret/volume did not shift unexpectedly.

**Never pass just a shell override like `APP_IMAGE=rollback-demo-api:1.0` against the v2 release file.** That leaves `EXPECTED_RELEASE` and `RESPONSE_FORMAT` on v2 values: pairing the v1 image with the wrong config.

### 10.2. Recreate API with v1

~~~bash
docker compose --env-file releases/v1.env up -d --wait api
docker compose --env-file releases/v1.env ps -a
docker compose --env-file releases/v1.env logs --tail=50 api
~~~

Compose reconciles the current state against release v1 and restarts the API service with v1 image/config once recreation runs.

**Never use `docker compose restart api` to roll back an image:** restart keeps the already-created container and neither loads a different image nor applies updated environment variables from a release file. You need `up`/recreation against the old release config.

### 10.3. Post-Rollback Verification

~~~bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
docker compose --env-file releases/v1.env ps -a
~~~

Expect `/info` to return `image_release=1.0`, `response_format=classic`, `release_compatible=true`, and DB TCP still reachable. `/payload` returns to:

~~~json
{"value": "ready"}
~~~

Declare rollback complete only after **image/config match, health passes, v1 API contract passes, and critical business flows are verified**. A single `up` exiting 0 does not prove all clients have recovered.

### 10.4. Preserve the PostgreSQL Volume

~~~bash
docker compose --env-file releases/v1.env ps -a
docker volume ls --filter "label=com.docker.compose.project=rollback-single-host-lab"
~~~

PostgreSQL data in `db_data` stays attached to the same Compose project. Rolling back the API does not restore a DB snapshot, delete the volume, or undo side effects emitted by v2. If v2 wrote data incompatible with v1, **the rollback commands above can still fail even though every container starts**.

**Never run `docker compose down --volumes` to "reset cleanly for v1."** On systems with real data, that causes unrecoverable data loss.

## 11. Non-Destructive Experiment: Pairing Image v1 with Config v2

The goal is seeing that a **syntactically valid Compose model can still violate version compatibility**. In a POSIX shell, render only—**do not deploy**:

~~~bash
EXPECTED_RELEASE=2.0 \
  docker compose --env-file releases/v1.env config
~~~

Shell variable `EXPECTED_RELEASE` takes precedence over `--env-file`. The effective model becomes:

~~~text
Image:            rollback-demo-api:1.0
IMAGE_RELEASE:    1.0 (baked into image)
EXPECTED_RELEASE: 2.0 (supplied by shell)
RESPONSE_FORMAT:  classic (from v1.env)
~~~

If deployed, `config_compatible()` returns `False`, and `/health` returns 503 even though PostgreSQL is healthy. Valid syntax, yet an **incompatible release pair**.

Key takeaways:

- `docker compose config -q` verifies structure, not that an image and business flags match.
- Accidental shell overrides can happen in local terminals or CI runner environments.
- You do not need to deploy a broken pair to catch the mismatch; inspecting the rendered model stops the risk early.
- In PowerShell, if testing this, restore session environment state cleanly afterward and never leave stray overrides active during production deploys.
- Real systems need **compatibility tests** spanning images, configs, secret references, DB schemas, and consumer contracts—not just version string checks.

### Lesson from `/payload`

In lab v2, `/health` returns 200 while `/payload` changes from `{"value":"ready"}` to `{"data":{"value":"ready"}}`. Older clients expecting the `value` key still break. That is an **HTTP contract regression**, not a network, DB, or Docker failure.

Do not design production releases to break backward compatibility abruptly like the lab. Real practices use API versioning, adapters, additive changes, or coordinated consumer rollouts; **rollback is only the recovery path** when an incompatible change slips through.

## 12. Real Release Configurations Are Larger Than One Env File

`releases/v1.env` and `releases/v2.env` suffice for the lab because `compose.yaml` stays constant. In real applications, changes between two releases can also include:

- `command`, `entrypoint`, or startup arguments.
- Host ports, Nginx/reverse-proxy upstreams, public routing.
- Files mounted into containers, target paths, read/write permissions.
- Network memberships, aliases, DNS/service names.
- Healthchecks, stop grace periods, and restart policies.
- Redis/broker endpoints, TLS trust bundles, certificate references.
- Resource limits, user/UID/GID, capabilities.
- Secret names/versions or how the app consumes secrets.
- Dependent services carrying their own images.

Therefore, **never save only the image tag and a few env vars** when those components also changed.

### Recording Reproducible Release Manifests

| Component | Data to Save | Why |
| --- | --- | --- |
| Release ID | Immutable ID, timestamp, approver | Distinguish current deploy from last-known-good. |
| Artifacts | Real digests for every changed image | Avoid mutable tags and accidental rebuilds. |
| Compose source | Git commit + list and exact order of `-f` | Reconstruct the exact deployed model. |
| Configuration | Version/hash of non-sensitive config files | Restore exact previous app behavior. |
| Secrets | Reference/version/permissions, **never plaintext** | Re-establish required access on rollback. |
| Database | Migration/schema compatibility window | Verify old code can still read DB after v2. |
| Runtime | Host/context/platform, Compose/Engine capabilities | Avoid missing drivers, platform mismatches, or unsupported flags. |
| Verification | Health, contract, integration tests passed | Confirm last-known-good with evidence. |
| Retention | Registry/image cache and expiration dates | Keep cleanup from deleting rollback targets. |
| Rollback plan | Commands, scope, triggers, approver | Prevent data-destroying improvisation during incidents. |

**Illustrative** release record example—not a runnable Compose file:

~~~yaml
release_id: prod-2026-11-30.1
api:
  image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
compose:
  git_commit: REPLACE_WITH_REAL_COMMIT
  files:
    - compose.yaml
    - compose.prod.yaml
config:
  version: config-2026-11-30.1
secrets:
  refs:
    - db-credential-version-approved
database:
  schema_compatibility: v1-and-v2
verification:
  health: pass
  consumer_contract: pass
~~~

Digest/commit above are placeholders. Production must record verified values from build/registry pipelines and govern Compose files and release records with proper access control.

### With Multiple Compose Files, Both Order and Revision Matter

Example:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  --env-file releases/v1.env \
  config
~~~

If v1 used a different revision of `compose.prod.yaml` than v2, changing only `APP_IMAGE` will not restore old mounts, networks, or commands. Fetch the **exact Compose config snapshot for each release**.

Compose merges field-by-field according to type rules—a later file does not wholesale overwrite an earlier service. An `environment` mapping can retain older keys; a `ports` list can accumulate extra bindings. Always inspect **`docker compose config` across the full final file set** during rollback, never just one override file in isolation.

**Security:** `config` can display sensitive interpolated environment values. Run it with appropriate access controls and redact before archiving reports/artifacts. Never commit secrets to Git just to make release records "complete."

## 13. Single-Host Rollback Is Not Automatically Zero-Downtime

With a single API replica, `docker compose up -d api` stops and recreates the container to swap image/config. During that window:

- No process may be listening on the target port.
- In-flight HTTP requests or jobs may be interrupted.
- A reverse proxy may hold onto the old container's upstream IP if dynamic refresh is missing.
- If the old image fails healthchecks, Compose does not automatically "revert the rollback" like a transaction.
- Named volumes persist, yet in-memory state, uncommitted transactions, or in-progress jobs need their own retry/recovery logic.

**`docker compose up -d --wait` does not promise zero downtime.** `--wait` waits for running/healthy per healthcheck; it does not provide canarying, atomic traffic shifting, or request draining.

### Reducing Downtime with Intentional Blue/Green Design

~~~mermaid
flowchart LR
    Client["Client"]
    Proxy["Reverse proxy :443<br/>stable ingress"]
    Blue["Blue API v1"]
    Green["Green API v2"]
    DB[("Shared PostgreSQL")]
    Client --> Proxy
    Proxy -->|"Active"| Blue
    Proxy -.->|"Candidate"| Green
    Blue --> DB
    Green --> DB
~~~

A blue/green workflow can:

1. Keep API v1 serving requests behind the reverse proxy.
2. Stand up API v2 under a separate project/service/internal port without colliding on the host port.
3. Validate v2 health, contracts, DB authentication/schema, and business workflows.
4. Switch the reverse proxy upstream after v2 passes gates while draining in-flight requests.
5. If errors appear, shift traffic back to v1 while data remains compatible.
6. Retain v1 until the rollback window closes, then clean up per policy.

**Mandatory prerequisites:** v1 and v2 may share the **same DB**, so schemas/data must remain compatible with both while running in parallel. There must also be enough CPU/RAM/disk for both releases, proper external/shared networking, and no duplicate fixed host-port bindings.

You cannot turn a single-replica lab into blue/green merely by passing `--scale api=2`: replicas of one service share the **same image/config**, whereas blue and green are two distinct revisions.

### Single Host Remains a Shared Failure Domain

If the host loses disk, the Docker daemon crashes, or power fails, both releases on that host stop together. Version rollback cannot fix host failures. Host/data resilience must be designed separately with backups, recovery testing, and—where required—multiple hosts/zones.

## 14. Why Keeping the Old Image Still Might Not Allow Rollback

| Scenario | Risk to v1 | Proactive Mitigation |
| --- | --- | --- |
| DB v2 drops/renames a column v1 queries | V1 SQL errors | Expand–migrate–contract; never contract before rollback window closes. |
| V2 writes a new enum/payload | V1 fails parsing data even without schema changes | Versioned data/event formats, dual readers/writers, or compatible writes. |
| Registry deletes v1 digest | Other hosts or pruned host cannot pull | Artifact retention aligned with release window; verify pull rights. |
| Tag v1 gets overwritten | Image named "v1" changed bytes | Pin digests, immutability policies, compare against release record. |
| Old secret/token was revoked | V1 fails dependency authentication | Overlapping rotation windows, versioned secret refs, and testing. |
| V2 changes UID/GID or mount paths | V1 loses volume read/write access | Keep metadata/mounts compatible; controlled permission migrations. |
| V2 changes DNS/service network | V1 cannot resolve `db` | Snapshot topology or maintain compatible aliases. |
| V2 publishes a new message schema | V1 workers cannot process events | Producer/consumer compatibility matrix, replay/reconciliation. |
| V2 emits external side effects | V1 cannot "undo" emails/payments | Idempotency, transactional outbox, reconciliation. |
| V1 has a critical CVE | Reverting increases security exposure | Evaluate hotfix/roll-forward instead of automatic rollback. |
| Host disk nearly full | Insufficient room to pull/run old image | Budget disk, measure, clean safely—never delete DB volumes. |
| Project name changed | Compose attaches to different volumes/networks | Keep `name`/`-p` exact across deploys and rollbacks. |

### Database Secrets and Passwords Are Not Just an Env File

Once PostgreSQL initializes inside `db_data`, changing `POSTGRES_PASSWORD_FILE` does not update the existing SQL role password. For rotations, use proper database/secret-manager procedures. Never delete the volume to "reset the password," as it holds persistent data and potentially real transactions.

Never store plaintext passwords, access tokens, or private keys in committed release env files. Release records should hold only **secret references/versions** and permission policies, while actual values come from a secure channel.

### "Oldest Image" Differs from "Actually Known-Good"

The oldest image remaining on a host is not necessarily a good one. Record **last-known-good** based on smoke/contract tests and live telemetry rather than blindly picking the lowest tag number. When v1 contains a security flaw or schemas were broken, reverting to it can worsen the incident.

## 15. Runbook: Deciding Between Rollback and Roll-Forward

An incident runbook should enforce **compatibility gates** instead of blindly running rollback without evidence.

~~~mermaid
flowchart TD
    A["Regression detected after v2"]
    B["Collect metrics, logs, config<br/>redact secrets"]
    C{"Are v1 image and config<br/>still accessible?"}
    D["Recover artifact<br/>or prepare roll-forward"]
    E{"Are DB/data/secrets/clients<br/>still compatible with v1?"}
    F["Do not roll back blindly:<br/>hotfix / roll-forward / approved recovery"]
    G["Render and inspect v1 release<br/>exact -f / --env-file / project"]
    H["up -d --wait with v1<br/>per downtime plan"]
    I["Health + contract + DB + metrics<br/>and logs"]
    J{"Recovered?"}
    K["Record release manifest<br/>and postmortem"]
    L["Escalate, diagnose delta"]
    A --> B --> C
    C -->|"No"| D --> L
    C -->|"Yes"| E
    E -->|"No / unsure"| F --> L
    E -->|"Yes"| G --> H --> I --> J
    J -->|"Yes"| K
    J -->|"No"| L
~~~

### Before Deploying v2

- Record exact running v1 image digest/ID, configuration, and project/context.
- Verify v1 remains in registry/local with pull access; ensure cleanup cannot delete v1 before the rollback window closes.
- Save snapshots of Compose files, release env, app configs, and **non-plaintext** secret references.
- Confirm v2 DB migrations still let v1 read/write if needed.
- Take verified backups per policy before risky migrations; clarify that restoring can lose newer writes.
- Test v2 across health, consumer contracts, DB compatibility, and business paths.
- Define metric/error thresholds and who owns the rollback decision.
- Plan graceful shutdown, traffic cutover, or single-host downtime.

### When v2 Fails

1. Record timestamp, symptoms, error rate, customer impact, and health/contract test results.
2. Collect v2 logs, metrics, and container status before recreating; never print secrets.
3. Distinguish v2 regressions from shared host/DB/network/secret issues.
4. Identify the **true last-known-good** image/config rather than picking an arbitrary old tag.
5. Check whether v1 can operate on the **current DB**, not the pre-upgrade DB.
6. If compatible, render v1 and execute a planned rollback.
7. If incompatible, stop blind rollback; choose roll-forward/hotfix or approved data recovery.
8. After switching, verify health, SQL/auth, contracts, metrics, logs, and business workflows.
9. Document the release record, impact, outcome, and preventive follow-ups.

### A Warning About Automation

Never build an infinite loop of v2 unhealthy → rollback v1 → v1 unhealthy → redeploy v2. If the root cause is the DB schema or shared credentials, looping only increases downtime. Automation requires compatibility checks, retry caps, backoff, and escalation stops.

## 16. Verifying Releases in CI/CD Before Allowing Rollback

CI/CD should turn "rollback-capable" into **evidenced checks**, rather than a promise in a deployment doc.

### Gates Before Promoting a Release

~~~text
Build image from controlled source and dependencies
  ↓
Unit tests, integration tests, security/provenance scans
  ↓
Push image, record real digest, lock retention
  ↓
Generate release manifest: image + config version + secret refs
  ↓
Verify DB/schema and consumer backward compatibility
  ↓
Deploy canary/staging or controlled verification
  ↓
Promote release on host, verify and monitor
  ↓
Record last-known-good and retain old release through rollback window
~~~

**Retaining the old release** requires explicit ownership. If a pipeline prunes older images right after deploy, having `v1.env` in Git still won't let you run v1.

### Sample Checks in the Lab

~~~bash
docker compose --env-file releases/v1.env config -q
docker compose --env-file releases/v2.env config -q
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker image inspect rollback-demo-api:2.0 --format '{{.Id}}'
~~~

These only check **config syntax and local image presence**. Production must match real digests against release records, verify registry retention, confirm pull credentials remain valid, and run integration/contract tests.

When using a registry:

- Pre-pull the approved image digest before replacing containers to catch registry/permission errors early.
- Never trust a mutable tag as "guaranteed old version" when cleanup/pushes can reassign it.
- Never run `docker compose up --build` from an old commit during an incident expecting reproducible builds without prior verification.
- Keep SBOM/provenance/signatures per policy; an older image is not automatically a secure image.
- For potentially offline hosts, keep a verified and properly protected artifact cache/archive plan; a copy of config files does not replace image bytes.

### Minimal Shell Pipeline Example Without Auto-Rolling Back Data

~~~sh
#!/bin/sh
set -eu

RELEASE_ENV="releases/v2.env"

# Should run in an exclusive release job holding a lock on the Compose project.
docker compose --env-file "$RELEASE_ENV" config -q

# This may recreate the API; plan for downtime.
docker compose --env-file "$RELEASE_ENV" up -d --wait api

# Healthchecks are only one gate, not a substitute for contract integration tests.
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
~~~

**This is a skeleton illustrating order**, not a production-complete deploy script: it lacks locking, timeouts, rollback decisions, semantic payload assertions, log capture, and cancellation handling. When `set -e` triggers on failure, the script stops **without auto-reverting to v1**. That is intentional: without checking data compatibility, automatic rollback can worsen incidents.

In real environments, add assertions verifying `/payload` shape/content against client contracts rather than relying solely on HTTP status via `curl -f`.

### Never Let Two Pipelines Mutate the Same Compose Project Concurrently

If two CI jobs simultaneously deploy v1 and v2 into the same `name`/`-p`, they will overwrite and recreate each other's containers. Enforce serialization locks, deployment environment protections, or CI concurrency controls. Also never share a project name between temporary integration tests and production; a test `down` targeting the same Engine/project could take down production.

## 17. Investigating Post-Deploy or Post-Rollback Symptoms

| Symptom | Possible Cause | Verification and Action |
| --- | --- | --- |
| Rollback `up` reports missing image | Registry deleted it, host pruned it, wrong name or auth | Check release digest, pull rights/cache, retention policy. |
| Tag says v1 yet code acts like v2 | Tag was overwritten or wrong source built | Compare image ID/digest against last-known-good record. |
| `docker compose restart api` still runs v2 | Restarted existing container; didn't change image/config | Run `up -d` with exact release pair and inspect. |
| `config -q` passes yet `/health` returns 503 | Mismatched image/config pair or DB unreachable | Inspect `config`, `/info`, `ps`, logs, DB health. |
| `/health` 200 yet legacy clients fail | V2 broke API contract, as in `/payload` | Run consumer contract tests and compare response shapes. |
| V1 fails reading DB after rollback | V2 migration broke schema or data format | Halt unsafe rollback; hotfix/roll-forward/recovery. |
| DB rejects password after release switch | Secret/role out of sync | Inspect secret references and DB credential rotation. |
| API cannot see `db` | Wrong network, DNS/service alias, or config | Check runtime networks, `DB_HOST`, inspect, `config`. |
| Volume seems empty after rollback | Project name or volume mapping changed | Check `name`, `-p`, actual mounted volume; do not create new DB rashly. |
| Port 18080 reports already allocated | Another host process/project uses port | `ps`/port mappings, keep ingress endpoint consistent. |
| V1 container runs yet fails file writes | UID/GID/mount target changed between releases | Inspect mounts, ownership, data compatibility. |
| V1 fails processing v2 messages | Broker/event schema not backward-compatible | Check producers/consumers, schema versions, queue backlog. |
| API drops requests during recreation | Single replica lacks rolling transition | Use proxy/draining/blue-green if availability requires it. |
| Release config right yet old container keeps running | `up` hit wrong project/Engine or skipped recreation | Check `docker context show`, `ps -q`, image ID, labels. |
| Old container vanished along with logs | Recreate/cleanup removed container | Capture logs before rollout; configure log shipping per policy. |
| Rollback did not fix the error | Shared failure in DB, host disk, secrets, or network | Separate app bugs from dependencies; preserve evidence. |
| DB healthy yet v2 records unreadable | New encoding/enum/data exceeds v1 capability | Data compatibility tests, roll-forward, or reconciliation. |
| Rolling back to v1 increases security risk | Old build carries a critical CVE | Assess risk, hotfix, or mitigate instead of blindly rolling back. |

### Command Sequence to Inspect State Before Replacing Containers

~~~bash
docker context show
docker compose --env-file releases/v2.env config -q
docker compose --env-file releases/v2.env config
docker compose --env-file releases/v2.env ps -a
docker compose --env-file releases/v2.env images
docker compose --env-file releases/v2.env logs --tail=100 api
docker compose --env-file releases/v2.env logs --tail=100 db
docker compose --env-file releases/v2.env ps -q api
~~~

Only once sufficient information is collected should you decide to revert to v1:

~~~bash
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker compose --env-file releases/v1.env config -q
docker compose --env-file releases/v1.env up -d --wait api
docker compose --env-file releases/v1.env ps -a
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
~~~

These commands belong to **this exact lab**. If production uses multiple `-f` files, `-p`, profiles, or another Docker context, stay consistent across every command. Never post raw `docker compose config`/`docker inspect` outputs in public channels if they can contain sensitive configs or credentials.

## 18. Cleaning Up the Lab After Capturing Evidence

When finished, to remove containers and networks belonging to this project:

~~~bash
docker compose --env-file releases/v1.env down
docker volume ls --filter "label=com.docker.compose.project=rollback-single-host-lab"
docker image ls rollback-demo-api
~~~

By default, `down` leaves named volume `db_data` intact; local images also remain available for redeployment. If you run:

~~~bash
docker compose --env-file releases/v1.env down --volumes
~~~

the named volume and PostgreSQL data are deleted. **Never do that on important data** and never use it to "fix rollback failures." If you truly want to reset a completely temporary lab, confirm exact project/volume names, authorization, and willingness to lose the data.

### Project Identity Is Part of Compatibility

Both v1 and v2 in the lab intentionally preserve:

~~~yaml
name: rollback-single-host-lab
~~~

If someone accidentally runs `docker compose -p rollback-v1 up ...` while v2 belongs to `rollback-single-host-lab`, Compose creates a **different project** with separate containers, networks, and volumes. An apparently empty database may simply mean you are looking at a **new named volume**, not deleted old data. Before restoring or modifying a DB, always verify the project and actual mounts.

### Completed Rollout Does Not Mean Immediate Artifact Deletion

Once v2 stabilizes, delete v1 images/configs only after the **rollback window closes per policy** and no incompatible consumers or migrations remain. Some systems retain several recent releases to handle late-detected regressions; retention durations should balance risk, disk budget, and audit rules.

## 19. Pre-Deployment Operational Checklist

~~~text
[ ] Previous release verified as last-known-good, not merely an old tag.
[ ] Old version's digest/image ID exists with valid pull access or cache.
[ ] Registry/host retention has not deleted artifacts inside the rollback window.
[ ] Exact Compose revision, -f order, profiles, project, and Docker context preserved.
[ ] Snapshots saved for configs, release env, and non-sensitive mounted config files.
[ ] Secret references/versions remain valid; no plaintext stored in manifests.
[ ] DB schema and data readable by prior release during the rollback window.
[ ] Schema-breaking migrations deferred until rollback window closes.
[ ] Risks across message formats, object storage, and external side effects reviewed.
[ ] Data has a backup/recovery plan; backups not confused with app rollback.
[ ] docker compose config rendered for both prior and new releases.
[ ] Image digest, security scans, and platform compatibility verified.
[ ] Smoke/consumer contract tests present, not just healthchecks.
[ ] Metric thresholds and rollback decision owner designated.
[ ] Single-host downtime or blue/green strategy documented and tested.
[ ] Sufficient CPU/RAM/disk headroom to retain required releases.
[ ] Procedures exist to capture logs before recreate and redact secrets.
[ ] docker compose restart never used to swap images.
[ ] down --volumes never used for release recovery or config fixes.
[ ] Roll-forward/hotfix runbook ready if DB/data cannot roll back.
[ ] Deploy jobs serialized; no other CI job mutates the same project concurrently.
[ ] Post-rollback verification covers runtime image/config, DB, contract, and metrics.
~~~

This checklist serves as a review framework. Multi-user production systems additionally require security/compliance checks, privacy controls, backup restore drills, and formal organizational approvals.

## 20. Hands-On Exercises

**Exercise 1 — Release tuple.** Name at least six components that must be retained to roll back an API + DB Compose stack. Why is remembering `app:1.0` insufficient?

**Exercise 2 — Tag and digest.** Why are `app:latest` and even `app:1.0` not inherently immutable? Distinguish registry digests, local image IDs, and Git commits.

**Exercise 3 — Build the lab.** Create `app/Dockerfile`, `app/server.py`, `compose.yaml`, `releases/v1.env`, `releases/v2.env`, and the secret file. Build both images with `RELEASE_VERSION` and record image IDs.

**Exercise 4 — Render both releases.** Run `docker compose --env-file ... config` for v1 and v2. Compare image, `EXPECTED_RELEASE`, `RESPONSE_FORMAT`, ports, network, and DB volume.

**Exercise 5 — Deploy v1.** Start v1 with `up -d --wait db api`. Query `/health`, `/info`, `/payload`, and record last-known-good.

**Exercise 6 — Deploy v2.** Use the v2 release file and `up -d --wait api`. Why can `/health` pass while a JSON contract change breaks v1 clients?

**Exercise 7 — Roll back to v1.** Use the v1 release file and `up -d --wait api`. Verify `image_release=1.0`, `expected_release=1.0`, `response_format=classic`, and the old payload.

**Exercise 8 — Mismatched config.** Render v1 image with shell `EXPECTED_RELEASE=2.0`. Why does `config -q` still pass? What HTTP status will the demo API return at `/health` if deployed?

**Exercise 9 — Restart.** A teammate changes `APP_IMAGE` from v2 back to v1 and runs `docker compose restart api`. Explain why neither image nor container changed and how to apply it properly.

**Exercise 10 — Registry retention.** A registry purges inactive artifacts after 24 hours while the rollback window requires 7 days. Propose an artifact retention policy and digest protection plan.

**Exercise 11 — Additive migration.** V2 adds an optional nullable column unused by v1. What checks ensure v1 keeps working? What if v2 writes a new enum state unknown to v1?

**Exercise 12 — Breaking migration.** V2 drops a column queried by v1. Why does code rollback fail? Outline expand–migrate–contract phases with explicit rollback windows.

**Exercise 13 — Database backups.** V2 DB recorded 100 new transactions since the last backup. What does restoring the old snapshot lose? Why are app rollback and DB restore separate decisions?

**Exercise 14 — Secret rotation.** V1's old token was revoked during v2 deployment. Design overlap periods, secret references, and permission checks enabling rollback without committing plaintext secrets.

**Exercise 15 — Named volume.** Does `up` with v1 revert `db_data` to a v1 snapshot? Compare `down` and `down --volumes` and explain consequences.

**Exercise 16 — Project name.** V2 ran under project `rollback-single-host-lab`, while v1 is invoked with `-p rollback-v1`. Why can the DB appear empty? How do you locate the true volume?

**Exercise 17 — Multi-file configs.** V2 changed `command` and networks, whereas `v1.env` only changed the image. Why can v1 still break? Design a release record preserving both `-f` order and Git commits.

**Exercise 18 — Unreliable rebuilds.** When the v1 image is gone, someone tries running `docker build` again from the old commit. List reasons base images/dependencies/toolchains can produce a different artifact from v1.

**Exercise 19 — Single-host downtime.** Describe the interruption window when Compose recreates a single API replica and steps with reverse proxies/graceful shutdown to reduce impact.

**Exercise 20 — Blue/green.** Design two parallel API versions on one host behind a stable reverse proxy. Why must both share DB schema compatibility and avoid duplicate host port bindings?

**Exercise 21 — Message compatibility.** V2 published a new event format to a broker that v1 consumers cannot parse. What happens on image rollback? Propose event versioning or dual-reader strategies.

**Exercise 22 — Security.** V1 carries a critical CVE while v2 has a business bug. What evidence guides choosing between rollback and roll-forward/hotfix?

**Exercise 23 — Incident evidence.** Before recreating v2, how do you collect logs, health, metrics, digests, configs, and DB status while protecting credentials?

**Exercise 24 — CI gates.** Write a checklist validating image digests, config versions, schema compatibility, registry retention, last-known-good, and smoke/consumer tests. Why is `config -q` not enough?

**Exercise 25 — Runbook.** Write a rollback execution plan covering old image/config verification, data and secret compatibility, `up` execution, post-rollout checks, actions when rollback is unsafe, and never deleting the DB volume.

**Passing criterion:** You preserve **content-evidenced old images** alongside **compatible configurations**, understand Docker Compose does not automatically roll back DBs or external side effects, use `--env-file`, `config`, and `up` instead of `restart` to switch releases, separate health from consumer contracts, prevent mutable tag/prune/wrong-project/volume-deletion errors, and know when to roll forward instead of rolling back.

## Takeaways

**Rolling back on a single Docker host is more than switching a tag back.** You must preserve a **verified release**: image digest/ID, Compose revision, matching configuration set, secret references, and proof that database data/schema remain compatible. On upgrade, test both health and business contracts; when v2 fails, run `docker compose --env-file releases/v1.env up -d --wait api` to restore v1 **only after** verifying old image/config availability and confirming current schema/data are safe for v1. `restart` does not apply new images/configs; PostgreSQL named volumes do not rewind on app rollback; and emitted messages/payments/external writes never undo themselves. On a single host, recreation can cause service gaps, and blue/green requires explicit design. **Never delete the DB volume, never prune away prior images, and never trust mutable tags or unverified rebuilds.** When rollback becomes unsafe due to data, schema, or security constraints, choose roll-forward/hotfix or approved recovery instead of forcing old code against an incompatible state.
