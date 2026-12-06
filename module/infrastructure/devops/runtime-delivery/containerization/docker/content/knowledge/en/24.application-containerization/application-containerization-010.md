# Verifying Applications from a Clean Build with Explicitly Managed Data

An application works fine on a developer's laptop yet fails on CI. Investigation reveals the local build accidentally relied on a pre-existing `node_modules` folder, an undocumented `.env` file, or an old data file packaged by `COPY . .`. Elsewhere, an app deploys cleanly, yet every `docker compose up --force-recreate` causes user history to "vanish" because it was written into the **container writable layer** rather than a managed volume.

Both failures share one root cause: **build inputs and runtime state storage were not explicitly defined**. Reliable containerization requires proving that declared sources and dependencies build cleanly without stale local artifacts, while every piece of runtime data has an explicit path, lifecycle, ownership, and protection plan.

This lesson belongs to the **Application Containerization** chapter of the Docker module. It connects Dockerfiles, BuildKit, Compose, images, containers, volumes, networking, resource limits, healthchecks, and operations into a repeatable verification workflow for **clean builds + managed data** across development, testing, and release environments.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **clean build** from a fresh container, cleared build cache, new volume, and recreated runtime environment.
2. Inventory **build inputs** including source, Dockerfile, build context, `.dockerignore`, base images, lockfiles, toolchains, and BuildKit settings.
3. Verify an image does not depend on uncommitted files, local caches, or stray host secrets.
4. Classify runtime data as **stateless**, **ephemeral**, **persistent**, or **external state**, placing it properly in writable layers, tmpfs, volumes, bind mounts, or external services.
5. Write explicit config/data-path contracts and verify write permissions under a read-only root filesystem.
6. Gather evidence using `docker compose config`, `docker compose build --no-cache --pull`, `docker compose up --wait`, `docker inspect`, and API tests.
7. Run a Python HTTP app persisting SQLite into a named volume, proving data **survives container recreation** yet **remains isolated from fresh projects/volumes**.
8. Design CI/release checklists covering reproducibility, data integrity, health, security, and scoped cleanup without deleting real data.

## 1. What Does "Clean Build" Actually Mean?

The phrase *clean build* is not a single Docker button—it spans multiple verification levels:

| Verification Level | Dependency Removed | What Remains Unproven |
| --- | --- | --- |
| `docker compose up -d --build` | Triggers image build before launch | Builder can still reuse matching layer caches |
| `docker compose build --no-cache` | Ignores cached build instructions where supported | Base image may still be an older local copy; runtime volumes untouched |
| `docker compose build --no-cache --pull` | Skips instruction cache and pulls fresher base tags | **Does not guarantee byte-for-byte reproducibility** or create fresh volumes |
| Build on a **fresh CI runner** | Eliminates host filesystem/env artifacts from prior runs | Networks, mutable tags, clocks, and unpinned feeds can still vary |
| Pin base digests, lockfiles, and toolchains | Tightens build input determinism | Non-deterministic build scripts, timestamps, APIs, and platforms can still differ |
| Runtime test on **fresh project and volume** | Exposes missing config and old-data assumptions | Does not replace upgrade/migration testing on populated volumes |

Claiming "we ran `--no-cache`, so the system is completely clean" is **inaccurate**. `--no-cache` affects **build caching** only; it never deletes named volumes, resets databases, removes running containers, or guarantees deterministic builds.

### Three Independent Axes to Verify

```mermaid
flowchart TD
    S["Source + Dockerfile + dependencies"] --> B["Clean build → Image"]
    B --> R["Runtime config + network + secrets"]
    R --> C["Fresh container / healthcheck / smoke test"]
    D["Managed persistent/external state"] --> C
    C --> T["Meets business behavior?"]
    T --> P["Record evidence: image, config, state, logs"]
```

Solid verification answers all three together:

- **Build:** can the image be rebuilt purely from declared inputs?
- **Runtime:** does it boot with explicit config without relying on hidden host files or processes?
- **Data:** when replacing containers or images, is durable data preserved while isolated environments stay separate?

## 2. Build Context—Not Just the Dockerfile—Defines Inputs

`docker build` receives a **build context**:

```bash
docker build -t demo-app:dev .
```

The trailing dot specifies the context directory. `COPY` and `ADD` (within build rules) read from that context, not arbitrary host paths.

Problems arise when the context holds unintended files:

```text
project/
  Dockerfile
  src/
  tests/
  package-lock.json
  node_modules/         # may differ between dev laptop and CI
  .env                  # may contain credentials
  local.db              # state left over from a prior test run
  tmp/generated.bin     # stale artifact
  .git/
```

If a Dockerfile runs `COPY . /app` without an accurate `.dockerignore`, the image can absorb host artifacts, old state, or sensitive files.

### Using `.dockerignore` as an Input Guardrail

General example:

```dockerignore
.git
.env
.env.*
node_modules/
__pycache__/
*.pyc
*.db
*.sqlite3
data/
tmp/
dist/
build/
coverage/
*.log
```

This is **illustrative**, not copy-paste universal. Some pipelines legitimately feed CI-compiled `dist/` into the context; others ship `.env.example` as documentation. Review your Dockerfile and build contract before ignoring paths.

Goals of `.dockerignore`:

- Keep uncontrolled local artifacts from polluting builds.
- Shrink context transfers to the builder and improve cache checks.
- Prevent `COPY` from accidentally capturing credentials, databases, or logs.
- Reduce source/artifact drift between developer machines and CI.

**Note:** `.dockerignore` guards **build context**, not all secret vectors. Committed secrets or secrets passed via build args/logs still leak. Never send secrets via `ARG` or `COPY`; use BuildKit secret mounts per policy when builds need tokens.

## 3. Locking Dependencies and Image Provenance

Reproducible builds also control external downloads during builds:

| Input | Risk When Unpinned | Control |
| --- | --- | --- |
| Base image `python:3.12-alpine` | Mutable tag can point to a newer patch later | Pin verified digests in releases needing reproducibility |
| npm/pip/Maven/Go dependencies | Transitive versions drift or registry swaps artifacts | Lockfiles/checksums, trusted registries, integrity verification |
| OS packages | Upstream repos update or remove package versions | Version snapshots, mirrors, or package locks where needed |
| Build args and env | Differing outputs between laptops and CI | Explicit required build inputs; record non-sensitive metadata |
| Target platform | Native libraries/binaries differ across `amd64`/`arm64` | Specify target platforms explicitly and verify manifests |
| Build context & generated files | Undeclared dev artifacts sneak into image | `.dockerignore`, clean checkout builds |
| Toolchain / BuildKit | Builder behavior or timestamps can vary | Record builder versions and standardize CI build images |

### `--pull` Does Not Make Mutable Tags Immutable

`docker compose build --pull --no-cache app` asks the builder to fetch newer base tags and skip instruction caches. If `python:3.12-alpine` updates between today and next week, two "clean" builds can produce **different images**.

For tightly controlled releases:

```dockerfile
# Syntax pattern only, not a runnable digest.
FROM python:3.12-alpine@sha256:<VERIFIED_DIGEST>
```

Replace the placeholder with a **real verified digest** matching your image and platform. The lab below uses tags for convenience; never mistake lab convenience for production supply-chain pinning.

### Same Image Still Does Not Guarantee Identical Behavior

Even with an identical digest, runtime behavior can diverge due to:

- Different environment variables or secrets.
- Different schemas or data inside volumes.
- Different DNS, network policies, TLS CAs, or clocks/timezones.
- Different resource limits, kernels, or CPU architectures.
- Different external dependencies and feature flags.

That is why **runtime contract** verification must accompany clean builds.

## 4. Immutable Images and Runtime Data Have Separate Lifecycles

In Docker, the image supplies code, dependencies, and default configuration. Running containers layer a **writable layer** on top and optionally attach **volumes**, **bind mounts**, or **tmpfs**.

```mermaid
flowchart TB
    I["Image (code, dependencies, default config)"] --> C["Container root filesystem"]
    W["Writable layer: ephemeral per-container writes"] --> C
    V["Named volume: persistent data"] --> M["/data mount in container"]
    H["Bind mount: path on daemon host"] --> M2["/workspace"]
    T["Tmpfs: in-memory temp data"] --> M3["/tmp"]
    E["External database / object storage"] --> A["Application process"]
    C --> A
    M --> A
    M2 --> A
    M3 --> A
```

| Data Type | Appropriate Location | Lifecycle Rule |
| --- | --- | --- |
| Source, binaries, runtime libraries | **Image** | Produce a new build for code changes; never patch running images |
| Non-sensitive per-env config | Compose `environment` or managed config | Config updates often require container recreation |
| Tokens, passwords, private keys | Secret manager or approved secrets mount | Support rotation/revocation; never bake into image |
| Durable database files | Named volume or dedicated storage backend | **Survives container recreation** |
| User uploads | Volumes, object storage, or managed store | Enforce quotas, backups, retention, permissions |
| Rebuildable caches | Dedicated cache volume or tmpfs/layer per goal | Safely wipeable if app tolerates cold caches |
| Pure scratch temp files | `/tmp` on tmpfs or bounded writable path | Never treat as durable state |
| Application logs | stdout/stderr or managed collector/volume | Enforce rotation/retention; avoid unbounded layer growth |
| Schema / data migrations | Migration tooling + durable storage | Versioned, backed up, with rollback plans |
| Build caches | BuildKit / CI cache, separate from runtime | Prunable per policy; affects build speed, not live state |

**Golden rule:** seeing a file at `/data/file.db` inside a container does not prove it lives inside a volume. Verify the active mount at that path via `docker inspect .Mounts` or `docker compose config`.

### Why Keep Databases Out of the Writable Layer?

- Removing or recreating a container destroys its old writable layer.
- Modifying files from lower image layers triggers **copy-up**, bloating layer storage.
- Backups and migrations lose clear data boundaries.
- Ownership and retention rules become ambiguous.

Do not turn volumes into dumping grounds either: volumes still require backups, quotas, permissions, concurrency controls, and explicit deletion policies.

## 5. Defining "Explicitly Managed Data"

A minimal data contract answers:

| Property | Question to Answer |
| --- | --- |
| **Owner** | Which team or service may write or delete the data? |
| **Path** | Does the app write to `/data`, `/var/lib/...`, or an external endpoint? |
| **Type** | Named volume, bind mount, tmpfs, remote DB, or object storage? |
| **Scope** | Which project, environment, or tenant owns the data? |
| **Lifecycle** | Does it survive restart, recreate, and `down`? When is deletion allowed? |
| **UID/GID, ACL** | Which user runs the process, and does the path permit writes? |
| **Schema/version** | How are older release schemas detected and migrated? |
| **Consistency** | Single writer or multi-writer? Which transactions/locks protect writes? |
| **Backup/restore** | Where are copies stored, taken consistently, and restore-tested? |
| **Retention/quota** | At what size are alerts or cleanup triggered for data, logs, and caches? |
| **Security** | Encryption, access controls, secrets, and auditing? |
| **Observability** | How are usage, errors, latency, readiness, and failover measured? |

### Example Contract for an API

```text
SERVICE: counter-api
CODE:    read-only in image, launched from /app
DATA:    SQLite at /data/app.sqlite3 on named volume "app_data"
TEMP:    /tmp on tmpfs, non-persistent
LOG:     stdout/stderr via Docker logging driver with rotation
CONFIG:  DATA_DIR=/data, PORT=8000, zero secrets in image
TRAFFIC: HTTP 8000 in container, host loopback 18090 for lab
BACKUP:  consistent copy off-volume, restore-tested
RECREATE: image/container replaceable; data persists with matching volume
DELETE:  delete volume only upon explicit confirmation that project data is unneeded
```

With this contract, `docker compose up --build`, `up --force-recreate`, and `down` behave predictably.

## 6. Inspecting Build Commands: Which Is Truly "Cleaner"?

For a Compose service defining `build:`:

```bash
# Validate/normalize the model without creating containers.
docker compose config

# Rebuild; BuildKit may reuse valid layer caches.
docker compose build app

# Skip instruction cache and check for newer base image tags.
docker compose build --no-cache --pull app

# Start from the built image, waiting for running/healthy where supported.
docker compose up -d --no-build --wait app
```

Key distinctions:

- `build` **does not start** the app; it creates the image.
- `--no-cache` **does not wipe** volume data from prior runs.
- `--pull` requires registry access; handle network/proxy/CA errors properly.
- `up --no-build` launches containers from the existing image; with `--wait`, it waits for running/healthy states per healthcheck config.
- `up -d --build` is handy for local iteration, not the strictest clean-build verification.
- For stronger isolation, use clean CI runners or dedicated Buildx builders while governing build caches and image stores cleanly.

### Clean Build Does Not Mean Wiping the Whole Docker Host

Avoid running:

```text
docker system prune --all --volumes
docker volume prune
docker builder prune --all
```

just to "clean up" a test. Those commands can destroy images, caches, or volumes **belonging to other projects**, losing data or breaking rollbacks. Scope tests with **unique project names**, **unique image tags**, and **dedicated volumes**, cleaning only what your test created.

### Reading Image Metadata Accurately

```bash
docker image inspect IMAGE_NAME \
  --format 'id={{.Id}} created={{.Created}} os={{.Os}} arch={{.Architecture}}'

docker history IMAGE_NAME
docker system df -v
```

`docker history` inspects build layers/commands, yet does not replace CVE scanning, secret checks, or provenance verification. Never publish metadata containing sensitive values.

## 7. Good Tests Also Cover the "Zero Existing Data" Path

Stateful services face two distinct startup paths:

1. **Fresh install:** empty volume; app initializes minimal schema/data or reports migration requirements clearly.
2. **Upgrade / recreate:** populated volume; app must read/migrate cleanly **without resetting** existing state.

Testing only against an already-populated laptop volume hides initial bootstrap bugs. Testing only on fresh volumes hides schema migration, ownership, and backward-compatibility bugs.

### Test Matrix

| Scenario | Fresh Image Build? | Volume State | What Must Be Proven |
| --- | --- | --- | --- |
| Fresh build + fresh data | Yes, clean context | New, empty | App bootstraps cleanly without local data assumptions |
| Fresh build + existing data | Yes | Keep prior release volume | App preserves state; schema compatible or safely migrated |
| Recreate container, keep data | Optional | Keep volume | Container ID changes while data remains intact |
| Restart container | No | Keep volume | State does not reset on process restart |
| Read-only rootfs | No | Volume writable at target | App never tries writing into `/app`, `/etc`, or undeclared caches |
| Missing required volume | No | Unmounted | App fails visibly instead of silently writing to the writable layer |
| Read-only / denied data path | No | Unwritable | App fails cleanly instead of falling back to wrong locations |
| Incompatible schema | Possible | Older release data | Migrations coordinated with backup and rollback plans |
| DNS / DB dependency unready | No | Depends on stack | Readiness reflects availability; bounded retries/timeouts |
| Project cleanup | No | Keep/delete per policy | Never touches data of unrelated environments |

**Never equate "container recreated cleanly" with "app works properly."** Verify healthchecks, real protocol smoke tests, and before/after data checks.

## 8. Lab: Stateful Python HTTP Service Backed by SQLite

This lab builds a small service exposing:

- `GET /ready`: verifies the DB can read required data.
- `GET /count`: returns the counter stored in SQLite.
- `POST /increment`: increments the counter inside a DB transaction.
- Image holds only source code and Python standard library.
- **Read-only root filesystem**; all writes target `/data` (named volume) or `/tmp` (tmpfs).
- Compose binds HTTP **strictly to host loopback** for testing rather than exposing all interfaces.

The goal is **verifying the build and data contract**, not shipping a production app. This demo omits authentication and uses the base image's default user; production requires a non-root user, volume permissions, TLS/auth, resource limits, and full data governance.

### Prerequisites and Safety Scope

- Docker Engine or Docker Desktop with Linux containers and Docker Compose V2.
- Registry connectivity to pull `python:3.12-alpine` if not cached.
- Permission to create containers/volumes for the lab project.
- Host port `18090` free.
- A **new, empty** lab directory, never one holding databases, secrets, or business data.
- No existing project named `clean-data-validation-lab` on the **selected daemon**. If taken, change top-level `name:` in Compose and use it consistently.

This lab **never** requires stopping the Docker daemon, `--privileged`, mounting the Docker socket, or pruning outside test scope.

## 9. Create `app.py`: State Always Lives at the Declared Data Path

In the lab directory, create `app.py`:

```python
import json
import os
import sqlite3
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
DB_PATH = DATA_DIR / "app.sqlite3"
PORT = int(os.getenv("PORT", "8000"))


@contextmanager
def connect():
    db = sqlite3.connect(DB_PATH, timeout=3)
    try:
        with db:
            yield db
    finally:
        db.close()


def bootstrap():
    if not DATA_DIR.is_dir():
        raise RuntimeError(f"Missing data directory: {DATA_DIR}")
    with connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS counter "
            "(id INTEGER PRIMARY KEY, value INTEGER NOT NULL)"
        )
        db.execute(
            "INSERT OR IGNORE INTO counter(id, value) VALUES(1, 0)"
        )


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            if self.path == "/ready":
                with connect() as db:
                    db.execute("SELECT value FROM counter WHERE id=1").fetchone()
                self.reply(200, {"ready": True})
            elif self.path == "/count":
                with connect() as db:
                    value = db.execute(
                        "SELECT value FROM counter WHERE id=1"
                    ).fetchone()[0]
                self.reply(200, {"count": value})
            else:
                self.reply(404, {"error": "not found"})
        except sqlite3.Error:
            self.reply(503, {"ready": False, "error": "storage unavailable"})

    def do_POST(self):
        if self.path != "/increment":
            self.reply(404, {"error": "not found"})
            return
        try:
            with connect() as db:
                db.execute(
                    "UPDATE counter SET value=value+1 WHERE id=1"
                )
                value = db.execute(
                    "SELECT value FROM counter WHERE id=1"
                ).fetchone()[0]
            self.reply(200, {"count": value})
        except sqlite3.Error:
            self.reply(503, {"error": "storage unavailable"})


if __name__ == "__main__":
    bootstrap()
    print(f"DB path: {DB_PATH}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
```

### Data Contract Design Notes

- `DB_PATH` sits inside `DATA_DIR`, defaulting to `/data/app.sqlite3`.
- `bootstrap()` creates the table and seed row **only if absent**, never dropping or resetting existing counts on startup.
- `/ready` queries the DB, returning HTTP 503 if SQLite fails so healthchecks catch storage issues.
- `/increment` updates inside a SQLite transaction and returns the new value.
- All DB reads/writes target one path under `/data`, making mount verification straightforward.
- Zero hidden writes touch the repository or developer filesystem.

**Intentional limitations:** this SQLite demo targets **a single service instance** in a lab, not multi-writer distributed hosts. `CREATE TABLE IF NOT EXISTS` is minimal bootstrapping, **not a schema migration framework**. Business systems require versioned migrations and proper backup/restore pipelines.

### Why Omit Full Exception Tracebacks in HTTP Responses?

When DB access fails, responses return a generic error rather than leaking stack traces and internal paths to clients. Keep detailed diagnostics in controlled logs without secrets; this lab prioritizes illustrating data lifecycles.

## 10. Create `Dockerfile` and `.dockerignore`

### `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

RUN mkdir -p /data

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV DATA_DIR=/data
ENV PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=5s --timeout=3s --start-period=15s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).read()"]

CMD ["python", "/app/app.py"]
```

Mechanics:

- `COPY app.py`: copies only the required source file instead of broad `COPY . .`.
- `RUN mkdir -p /data`: prepares an explicit mount target in the image.
- `PYTHONDONTWRITEBYTECODE=1`: prevents Python from trying to write `__pycache__` into the read-only rootfs.
- `PYTHONUNBUFFERED=1`: prevents stdout/stderr log buffering.
- `HEALTHCHECK`: uses Python stdlib without installing `curl`.
- `CMD`: runs the server as main process; check signal handling and SQLite durability during shutdown/recreate.

**Base tag note:** `python:3.12-alpine` is convenient for the lab; production releases should pin digests and enforce SBOM/vulnerability policies.

### `.dockerignore`

```dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.sqlite3
*.sqlite3-*
*.db
data/
tmp/
*.log
app-backup.sqlite3
```

The lab needs none of these artifacts. If you generate test outputs or backups locally, `.dockerignore` keeps them out of the build context.

### Why Avoid Writing Runtime Data During `docker build`?

There is no `RUN python app.py` in the Dockerfile. Running servers or bootstrapping DB state **at build time** bakes state into image layers instead of managing it with clear runtime ownership and lifecycles.

Images carry **code and initialization logic**, while live data belongs in declared runtime paths.

## 11. Create Compose: Explicit Data Volume and Read-Only Root Filesystem

In the same folder, create `compose.yaml`:

```yaml
name: clean-data-validation-lab

services:
  app:
    image: clean-data-validation-lab:dev
    build:
      context: .
      dockerfile: Dockerfile
    environment:
      DATA_DIR: /data
      PORT: "8000"
    ports:
      - "127.0.0.1:18090:8000"
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - app_data:/data
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "2"

volumes:
  app_data:
```

**Layer breakdown:**

| Setting | Purpose | Remember |
| --- | --- | --- |
| `name: clean-data-validation-lab` | Scopes project and volume names | Confirm no existing project shares this name |
| `build.context: .` | Builds from the three-file folder | `.dockerignore` filters context inputs |
| `image: clean-data-validation-lab:dev` | Tags the local lab image | Not an immutable production release identifier |
| `DATA_DIR=/data` | App write-path contract | App config and mount target must match |
| `127.0.0.1:18090:8000` | Binds daemon host loopback | Remote contexts behave differently from local CLI |
| `read_only: true` | Prevents writes to root filesystem | **Does not** make `/data` volume read-only |
| `tmpfs: /tmp` | Non-persistent scratch space | Consider memory limits if apps write heavily |
| `app_data:/data` | Named volume storing SQLite | Survives normal recreate and `down` |
| `logging.driver: local` | Local log driver with rotation | Does not cap volume data size |

Compose prefixes volume names with the project name by default; **never hardcode generated names when inspecting or cleaning up**. Use `docker volume ls`, `docker volume inspect`, and Compose metadata.

### Why Doesn't the Lab Set `user:` Yet?

The sample omits a non-root user so it runs smoothly across diverse Docker Engines without pre-chowning the volume. This is **not** recommended for production. When hardening, define an unprivileged UID/GID, ensure write ownership on the volume/backing filesystem, and re-run both fresh-volume and recreate tests under that user. Switching `user:` without fixing volume ownership causes `Permission denied`.

## 12. Validate the Model Before Touching Runtime

From the lab folder:

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
docker compose ps --all
```

Verify `app` displays the expected image, build context, volume, read-only rootfs, tmpfs, and port mapping.

If `clean-data-validation-lab` already owns containers or volumes from another effort, **do not delete them**—rename `name:` in `compose.yaml` and re-check.

### What `docker compose config` Does Not Prove

`docker compose config` resolves and validates **the configuration model**. It does not prove:

- The base image can be pulled.
- The Dockerfile builds cleanly.
- The runtime container has write permissions on `/data`.
- Host port `18090` is unoccupied.
- `/ready` actually returns HTTP 200.
- The named volume holds expected data.
- OS/library runtime requirements are satisfied.

Thus `config` is **gate one**, never final proof.

## 13. Run a Clean Build and Smoke Tests

### Step 1 — Build Without Instruction Cache

```bash
docker compose build --no-cache --pull app
```

If registry or network errors occur, fix networking, proxies, CAs, or Docker context. Never fall back to a "good enough old image" and call it a clean build pass.

**Evidence to record:** image/tag, Dockerfile, context, actual base version/digest, Engine/Compose/BuildKit versions, and exit code—excluding secrets and sensitive logs.

### Step 2 — Start Container from Built Image

```bash
docker compose up -d --no-build --wait app
docker compose ps
docker compose logs --tail 30 app
```

`--wait` (supported in modern Docker Compose V2) waits for running/healthy status per declared healthcheck, **not replacing business smoke tests**. On older Compose versions, run `up -d`, poll `docker inspect .State.Health`, and probe endpoints with bounded retries.

### Step 3 — Probe HTTP from Host

On Linux/macOS/WSL with `curl`:

```bash
curl -fsS http://127.0.0.1:18090/ready
curl -fsS http://127.0.0.1:18090/count
curl -fsS -X POST http://127.0.0.1:18090/increment
curl -fsS http://127.0.0.1:18090/count
```

On Windows PowerShell, invoke `curl.exe` explicitly to avoid PowerShell's `curl` alias:

```powershell
curl.exe -fsS http://127.0.0.1:18090/ready
curl.exe -fsS http://127.0.0.1:18090/count
curl.exe -fsS -X POST http://127.0.0.1:18090/increment
curl.exe -fsS http://127.0.0.1:18090/count
```

Starting from a **fresh empty volume**, responses look like:

```json
{"ready": true}
{"count": 0}
{"count": 1}
{"count": 1}
```

These are **four separate responses**, not one JSON document. If an existing volume was reused, counts may start above 0—inspect the project/volume rather than deleting data just to match the example.

### Step 4 — Probe HTTP from Inside the Container

```bash
docker compose exec app python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/count", timeout=2).read().decode())'
```

This separates **internal app behavior** from host port publishing. If internal requests succeed while host `127.0.0.1:18090` fails, check port mappings, Docker context, and firewalls/host networking.

**Never call `localhost:18090` from inside the container.** `18090` is the host-published port; inside the container the app listens on `8000`.

## 14. Prove SQLite Actually Resides in the Volume

Inspect metadata:

```bash
docker compose ps -q app

docker inspect "$(docker compose ps -q app)" \
  --format '{{json .Mounts}}'

docker inspect "$(docker compose ps -q app)" \
  --format 'read_only={{.HostConfig.ReadonlyRootfs}}'
```

Command substitutions above target Bash/WSL; in PowerShell, assign the container ID to a variable first and pass it to `docker inspect`.

In `.Mounts`, confirm an entry matching:

```text
Type = volume
Destination = /data
RW = true
```

Verify the actual database file:

```bash
docker compose exec app python -c \
  'from pathlib import Path; p=Path("/data/app.sqlite3"); print("exists=",p.exists(),"bytes=",p.stat().st_size)'
```

If `.Mounts` shows no volume at `/data`, stop and fix Compose immediately; **never proceed to container recreation before verifying the data path**, as data may be sitting inside the writable layer.

### Checking Storage Footprint

```bash
docker system df -v
docker volume ls
docker compose ps
```

`docker system df -v` does not account for all bytes across bind mounts, external storage, or every log driver. Measure real volume disk usage on the backing filesystem/storage backend rather than guessing from image size.

### Metrics That Do Not Substitute for One Another

- `docker ps --size`: reports writable-layer size per Engine; excludes full volume data.
- `docker volume inspect`: shows metadata/mountpoints, rarely total byte usage.
- `docker logs`: records stdout/stderr, not DB contents.
- `docker compose config`: describes **intended** mounts; `docker inspect` shows **actual** mounts attached to the container.

Strong evidence captures both **intended config** and **observed runtime state**.

## 15. Recreate the Container While Keeping Data: The Decisive Test

After incrementing the counter at least once, record `GET /count` and capture the current container ID.

### In Bash/WSL

```bash
BEFORE=$(docker compose ps -q app)
printf 'before=%s\n' "$BEFORE"

docker compose up -d --no-build --force-recreate --wait app

AFTER=$(docker compose ps -q app)
printf 'after=%s\n' "$AFTER"

test "$BEFORE" != "$AFTER" && echo "CONTAINER_RECREATED"
curl -fsS http://127.0.0.1:18090/count
```

Expected results:

- `CONTAINER_RECREATED` prints because a brand-new container replaced the old one.
- HTTP `/count` returns the **preserved count** (at least 1 if incremented once).
- Named volume `app_data` remains attached at `/data`.

If the container ID changed while the count reset, investigate:

1. `/data` no longer mounts the original named volume.
2. Project name or volume name changed.
3. `DATA_DIR` points to a different path.
4. Bootstrap code wiped data or a migration failed.
5. An external process deleted or overwrote the volume.

Never "fix" this by trying to keep old containers alive forever; repair the **data-path contract and volume lifecycle**.

### Why Use `--force-recreate` in the Lab?

Without config or image changes, `docker compose up -d` reuses the existing container. To **prove** state survives container replacement, we must force a new container ID.

In production operations, **avoid gratuitous `--force-recreate`**: it interrupts active requests, discards writable-layer data, and drops live connections.

### Never Confuse `recreate` with `restart`

`docker compose restart app` restarts **the same container** and keeps the same container ID. Seeing data survive `restart` is necessary yet **insufficient** to prove data lives outside the writable layer. Testing **recreation** exercises the real lifecycle boundary.

## 16. `stop`/`down` Followed by `up`: Testing Volume Lifecycle

After verifying recreation, tear down the stack:

```bash
docker compose down
```

Standard `down` removes project containers and networks **without deleting named volumes** (when `-v` is omitted). The app is stopped, while SQLite stays safely in the Docker-managed volume.

Bring it back using the existing image:

```bash
docker compose up -d --no-build --wait app
curl -fsS http://127.0.0.1:18090/count
```

The count remains preserved, provided project and volume names stayed identical.

### `down -v` vs. `down`

```text
docker compose down       -> stops/removes containers; normally preserves named volumes
docker compose down -v    -> CAN DELETE Compose-scoped named/anonymous volumes
```

In production, `down -v` is **potentially destructive**, never a harmless "clean app reset."

**Stopping containers is not a backup.** Data on a named volume survives recreation, yet still vanishes on disk/host failure, accidental volume deletion, or bad writes.

## 17. Verifying Fresh Initialization Without Deleting Data You Want to Keep

After testing an existing volume's lifecycle, you still must verify the app **bootstraps cleanly on an empty volume**.

Safe approach: launch the exact same Compose file under a **different project name** so Compose provisions a fresh isolated volume without touching your existing one.

### Running an Isolated Test Project

First **stop the main project** to free host port `18090`, **preserving its volume**:

```bash
docker compose down
```

Launch the temporary isolated project:

```bash
docker compose -p clean-data-fresh-test up -d --no-build --wait app

curl -fsS http://127.0.0.1:18090/count
```

On a brand-new project name, the fresh volume returns:

```json
{"count": 0}
```

**Important condition:** confirm `clean-data-fresh-test` is a lab-only name unused by any existing volume or project on the daemon. `-p` overrides the file's `name:` field, isolating containers and volumes cleanly.

Once you confirm the **temporary test project's** volume holds nothing worth keeping, clean up both the temporary project and its volume:

```bash
# DELETES DATA of the temporary test project; run only after verifying.
docker compose -p clean-data-fresh-test down -v
```

This is **strictly scoped cleanup**, never a recommendation to wipe production volumes.

Bring the primary lab project back up:

```bash
docker compose up -d --no-build --wait app
curl -fsS http://127.0.0.1:18090/count
```

Expected: the primary project still returns your previously incremented value while the fresh project started at 0—proving **data is isolated per project/volume**, independent of containers and images.

### What If the Fresh Project Does Not Start at 0?

Do not delete anything yet. Inspect `docker compose -p clean-data-fresh-test ps --all`, `docker volume ls`, and `docker inspect .Mounts` to verify whether the project/volume was truly new. Explicit `volumes: ... name:` or `external: true` entries can cause multiple projects to share one volume.

## 18. Backups, Restores, and Schema Migrations Are Not Volumes

The tests above prove data **outlives containers**—they **do not prove backups can restore data**.

### Consistent SQLite Backup in the Lab

For a live SQLite database, **never treat raw file copies during active writes as consistent backups**. Use the SQLite Online Backup API—or halt writers cleanly—and store backups outside the source volume.

Example creating a consistent snapshot into container `/tmp` (the lab's tmpfs):

```bash
docker compose exec -T app python -c '
import sqlite3
source = sqlite3.connect("/data/app.sqlite3")
target = sqlite3.connect("/tmp/app-backup.sqlite3")
source.backup(target)
target.close()
source.close()
print("snapshot created")
'
```

Then on host Bash/WSL, copy the snapshot out to a **protected host folder**:

```bash
ID=$(docker compose ps -q app)
docker cp "$ID":/tmp/app-backup.sqlite3 ./app-backup.sqlite3
```

These commands suit only tiny demo DBs: `/tmp` is tmpfs, so backups **vanish if the container is recreated before copying out**, and large DBs exceed tmpfs capacity. In production, use approved backup/streaming tools, verify consistency, and store copies outside the primary failure domain.

**Never verify backups merely by checking file existence.** Real backup strategies require isolated restore drills validating schema, data integrity, RPO, and RTO.

### Migrations Need Versioning and Controlled Privileges

The lab's `CREATE TABLE IF NOT EXISTS` bootstrap cannot alter columns, change data types, or coordinate multi-release schema evolution.

Sound production workflow:

1. Know current schema version and upcoming release version.
2. Take proper backups/snapshots before risky migrations.
3. Run migrations separately using database transactions, idempotency, and locks.
4. Never run migrations concurrently across multiple replicas unless explicitly engineered for it.
5. Validate backward compatibility and rollback plans.
6. Shift live traffic only once readiness passes.

**Never place destructive migrations in Dockerfile `RUN` or periodic `HEALTHCHECK`s.** Dockerfiles build artifacts; healthchecks must stay lightweight and non-mutating.

## 19. Limits of `read_only` and Access Permission Notes

Compose `read_only: true` blocks root filesystem writes where supported, exposing hidden write paths early. Still:

- Volumes at `/data` remain **writable** when mounted read-write.
- Tmpfs at `/tmp` remains writable, though non-persistent.
- Some libraries write caches/temp files under `/home` or `/var/tmp` and will throw `Read-only file system` unless mounted or redirected.
- `read_only` does not replace CPU/memory limits, network policies, or user permissions.
- Running as root inside a container still grants broad privileges over writable mounts.

### Switching to a Non-Root User

A production Dockerfile can declare a dedicated user and ownership:

```dockerfile
# Directional pattern; adapt to your actual image and volume.
RUN addgroup -S app && adduser -S -G app app
USER app
```

Yet **adding `USER app` alone is insufficient** if a named volume or bind mount stays root-owned when the app needs to create `/data/app.sqlite3`. Provision volume ownership via a controlled init/provisioning step rather than reverting production containers to root or `chmod 777`.

**Especially with bind mounts:** host UID/GIDs, Docker Desktop file sharing, and rootless Docker map permissions differently. Test reads/writes on the actual target backend.

### Putting Temporary Data in the Right Place

If a framework writes session/cache files to `/app/tmp`, it may succeed with a writable rootfs yet fail under `read_only: true`. Decide for each file:

- Must it **persist**? Mount a managed volume.
- Used only per request? Point to `/tmp`/tmpfs.
- Rebuildable cache? Use a dedicated cache volume or size-capped tmpfs.
- Can file writes be avoided? Stream to stdout or object storage if appropriate.

Never remove `read_only` just to silence an error before auditing the write path.

## 20. Data Tests Should Never Cause Unintended Production Impact

Good smoke tests never mutate production business data carelessly:

| Test | Appropriate Environment | Risk to Avoid |
| --- | --- | --- |
| `GET /ready` or `GET /count` | Safe across environments when read-only | Leaking sensitive data in responses |
| Lab `POST /increment` | **Isolated test projects only** | Never invoke against real production APIs/DBs |
| Container recreation | Permitted lab/staging projects | Drops live requests and discards writable-layer state |
| Fresh volume test | New project, isolated state | Never run `down -v` on projects holding data |
| Migration test | Authorized, restorable data clone | Never test unbacked migrations on live DBs |
| Permission-denied test | Dedicated test container/dataset | Never bulk `chmod`/`chown` production data |
| Backup/restore check | Authorized isolated restore target | Protect backups holding PII/secrets |
| Security scan / build | Controlled CI/release pipeline | Never publish artifacts containing secrets |

Although the lab binds host loopback only, `POST /increment` **has zero authentication**—never expose this example publicly or run it against production datasets.

### Why Write Negative Tests Too?

Seeing "the app runs" is not enough. Also verify:

- When volumes are missing or mis-owned, the app **fails loudly** instead of silently creating a fresh DB elsewhere.
- Missing image dependencies fail clean builds/tests instead of borrowing host tools.
- Missing required config triggers fail-fast errors rather than dangerous defaults.
- Incompatible schemas halt rollouts or trigger rollbacks.
- Port conflicts are flagged as host-port collisions rather than misblamed on SQLite.

Run negative tests on **isolated temporary projects/volumes** so your primary lab state stays intact.

## 21. CI Pipeline: Verifying from Clean Source to Clean Runtime

A thorough test pipeline can follow this flow:

```mermaid
flowchart TD
    A["Checkout commit / verify source"] --> B["Dockerfile + .dockerignore + lockfiles"]
    B --> C["Build --no-cache --pull on isolated runner/builder"]
    C --> D["Static/security checks & image metadata"]
    D --> E["Compose config + fresh project/data"]
    E --> F["Up --wait + health/readiness"]
    F --> G["Smoke tests + persistence checks"]
    G --> H["Recreate + verify prior data persists"]
    H --> I["Record image digest, config, test results"]
    I --> J["Scoped cleanup of test project / test data"]
```

### Example CI Commands in an **Isolated Runner**

```bash
# CI_PROJECT_ID must be valid and unique on the runner;
# never copy this verbatim to run directly in production.
PROJECT="ci-clean-data-example"

docker compose -p "$PROJECT" config
docker compose -p "$PROJECT" build --no-cache --pull app
docker compose -p "$PROJECT" up -d --no-build --wait app

# Smoke test directly inside the container; no host port needed.
docker compose -p "$PROJECT" exec -T app python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/count", timeout=2).read().decode())'

docker compose -p "$PROJECT" ps
docker compose -p "$PROJECT" logs --tail 50 app
```

**Prerequisite:** this example assumes no parallel job shares host port `18090` on the runner. Concurrent CI jobs must allocate distinct host ports, strip port publishing via an override file, or run in-container checks. `-p` isolates Compose project names and volumes, **not host ports**.

After recording evidence, delete test volumes only when confirmed disposable:

```bash
# Strictly on test runners/projects confirmed to hold zero data worth keeping.
docker compose -p "$PROJECT" down -v
```

**Never let a failed test skip cleanup and leave stale volumes for the next CI run.** Wrap cleanup cleanly scoped to that exact `$PROJECT` ID without touching other jobs' data.

### What to Record in CI Artifacts

- Commit SHA and Dockerfile version.
- Actual base image digest, built image ID/digest, target platform.
- Docker Engine, Compose, and Buildx/BuildKit versions.
- **Secret-redacted** `docker compose config`.
- Build logs, test outcomes/exit codes, health/readiness results.
- Data lifecycle proofs: fresh bootstrap and persistence across recreation.
- Vulnerability scans, SBOMs, and provenance per release policy.
- Image sizes, storage/logging notes, and resource warnings.

Record enough metadata to reproduce issues while **never dumping raw secrets or full `docker inspect`/`compose config` env vars** to broadly readable logs.

## 22. Multi-Stage Builds and Limits of "Clean" in Real Projects

The Python lab needs no compilation step, keeping its Dockerfile short. Compiled languages (Java, Go, Node/TypeScript, frontends) typically use multi-stage builds:

```dockerfile
# Conceptual example, not a complete production Dockerfile.
FROM golang:1.24 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

In real projects, lock base images/toolchains per policy, verify `alpine` has needed CAs, timezones, and architecture support, and include trust stores if binaries make HTTPS calls. This snippet illustrates **build stage** vs. **runtime stage** separation.

Benefits:

- Keeps compilers and source trees out of runtime images.
- Transfers only the final executable artifact.
- Reduces runtime dependencies and attack surface.
- Limits dev clutter or stray files leaking across stages.

Still, multi-stage builds **do not automatically guarantee reproducibility**: builds can pull unpinned packages, ingest wide contexts, or embed build timestamps.

### Build Context vs. Registry Access

BuildKit manages build-time caches and mounts separately from runtime volumes. Never mistake `RUN --mount=type=cache` inside a Dockerfile for a named volume holding business state: build caches can be evicted anytime, and live containers must never depend on build caches on the host.

When builds access private registries, use BuildKit secret mounts securely rather than baking tokens into `ARG`/layers or copying `.npmrc` with credentials into runtime images.

## 23. Differences Across Docker Desktop, Native Linux Engine, and Remote Daemons

| Environment | Common Confusion | How to Check |
| --- | --- | --- |
| **Native Linux Docker Engine** | Bind-mount paths/UID/GID match daemon host; host permissions can block apps | `docker context show`, `inspect .Mounts`, host filesystem perms |
| **Docker Desktop (Windows/macOS)** | Volumes live inside Linux VM/backend; VM disk file doesn't equal exact container bytes | Docker Desktop storage settings, Docker CLI metadata |
| **Rootless Docker Engine** | UID/GID remapping and storage layout differ from rootful Engine | Check daemon mode, volume ownership, storage driver |
| **Remote Docker context** | CLI runs on laptop while named volumes and bind paths live on remote server | `docker context show` and `docker info` |
| **Ephemeral CI runner** | Clean source/volumes, yet unpinned base tags and networks still drift | Pin digests/deps, log digests, isolate projects |
| **Multi-platform builds** | `amd64` behaves differently from `arm64` on native dependencies | Build/inspect multi-arch manifests and test target platforms |

**Never assume `source: /some/path` in `docker inspect` exists on your CLI laptop.** Against remote daemons, it lives on the Engine host; on Docker Desktop, it often points inside the Linux VM.

### Local Volumes Are Not Backups

On Docker Desktop, resetting the VM or uninstalling wipes local named volumes unless exported or backed up. On Linux Engines, host disk failures carry the same risk. Never cite "survives `docker compose down`" as proof against disk or host loss.

## 24. Troubleshooting When Clean Builds or Data Tests Behave Unexpectedly

```mermaid
flowchart TD
    A["Build or test differs from dev laptop"] --> B{"Builds from clean context?"}
    B -->|"No"| C[".dockerignore, lockfiles, base image, registry, BuildKit"]
    B -->|"Yes"| D{"App starts and passes health?"}
    D -->|"No"| E["Logs, env, file permissions, mounts, ports, startup"]
    D -->|"Yes"| F{"Business smoke tests pass?"}
    F -->|"No"| G["App routes, dependencies, auth, TLS, DB schema"]
    F -->|"Yes"| H{"Recreate preserves data?"}
    H -->|"No"| I["inspect .Mounts, DATA_DIR, project/volume names, bootstrap"]
    H -->|"Yes"| J{"Fresh project initializes clean?"}
    J -->|"No"| K["External/shared volume, project isolation, baked state"]
    J -->|"Yes"| L["Record evidence and cleanup/backup policies"]
```

| Symptom | Likely Cause | Inspection / Action |
| --- | --- | --- |
| Builds on laptop, fails on CI | Relied on local files, undeclared tools, or registry/network diffs | Build from clean checkout; audit `.dockerignore`, lockfiles, build logs |
| Image contains stray DB or secret | Over-broad context or unchecked `COPY . .` | Audit context and layers; revoke/rotate exposed secrets |
| `--no-cache` yields different build outputs | Mutable base tags, unlocked dependencies, timestamps/platform | Pin digests/lockfiles/toolchains; record inputs |
| `up -d` succeeds, yet requests return HTTP 503 | App still starting, DB bootstrap failed, or shallow healthcheck | Inspect health logs, app logs, readiness endpoint |
| Read-only rootfs crashes app | App writes to `/app`, unmounted `/tmp`, or home/cache path | Locate failing write path; mount tmpfs/volume appropriately |
| SQLite `unable to open database file` | Missing `/data`, unmounted volume, or wrong permissions | Check `docker inspect .Mounts`, `DATA_DIR`, UID/GID permissions |
| SQLite `database is locked` | Multiple writers, long transactions, short timeout | Inspect writers, transaction scopes, schema, storage |
| Counter resets on recreate | Project/volume changed, DB wrote to writable layer, or bootstrap wiped it | Compare container IDs, mounts, volume names, data path |
| Volume "vanished" after `down`/`up` | Ran `down -v`, renamed project, or changed volume name | Inventory Docker volumes and backups |
| Fresh project starts with old data | `external: true`, hardcoded volume `name:`, or external DB | Inspect resolved Compose model and `.Mounts` |
| Host port `18090` already allocated | Another project publishes that port | Run `docker compose ps`, check host listeners, pick unused port |
| Container healthy, host requests fail | Docker Desktop/remote context, wrong port binding, or firewall | Test inside container; inspect port mappings |
| Backup file disappeared | Saved only inside `/tmp`/tmpfs before container recreation | Copy off-container immediately; use durable backup storage |
| Volume grows while `docker ps --size` stays small | Volume data sits outside container writable layer | Check `docker system df -v` and volume host/backend metrics |
| `compose config` right, app reads old env | Container not recreated after env edit | Run `up -d` to apply updated model; re-check runtime |
| DB schema errors after image update | Uncoordinated or incompatible migration | Plan migrations, back up, test against legacy data |
| CI jobs collide | Shared project name, host port, or external volume | Isolate project names, ports, and scoped cleanup |
| App runs root with over-permissive volume | Loose mount/UID/GID and host policies | Switch to non-root user, least privilege, ACLs, secret controls |

### Low-Risk Diagnostic Commands

```bash
docker context show
docker compose version
docker compose config
docker compose ps --all
docker compose logs --tail 100 app
docker compose images
docker volume ls
docker system df -v

docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image={{.Image}} read_only={{.HostConfig.ReadonlyRootfs}}'

docker inspect CONTAINER_ID \
  --format '{{json .Mounts}}'

docker inspect CONTAINER_ID \
  --format '{{json .State.Health}}'
```

Replace `CONTAINER_ID` with the real ID from `docker compose ps -q app` in your project. `.State.Health` may be absent if no healthcheck is defined. Never post raw `docker inspect` or Compose configs holding credentials into public logs.

### When Data Goes Missing: Stop Guessing and Preserve Evidence

If database state vanishes after recreation:

1. **Do not run `down -v`, `prune`, or schema resets.**
2. Record project names, volume names, and mount metadata.
3. Check whether old data sits inside another named volume.
4. Confirm you are targeting the exact same Docker daemon/context.
5. Preserve and back up remaining files before attempting restores or migrations.
6. Recover via tested backups/runbooks without editing live open DB files directly.

Never read, edit, or delete files inside Docker's internal Root Dir directly unless following platform-sanctioned procedures.

## 25. Common Misconceptions

| Claim | True or False? | Explanation |
| --- | --- | --- |
| "`--no-cache` deletes all runtime volumes and data." | **False** | It only disables build-instruction cache reuse |
| "`--pull` guarantees a tag always yields the exact same image." | **False** | Tags are mutable; pin digests per version policy |
| "Running on my dev laptop proves the image is reproducible." | **False** | Laptop may rely on local files, caches, or secrets |
| "`.dockerignore` is a complete secrets management solution." | **False** | Only filters build context; secrets leak via git, args, logs |
| "`COPY . .` is always convenient and safe." | **False** | Can package local DBs, logs, secrets, and clutter |
| "A new container always means a fresh database." | **False** | New containers often reattach populated volumes |
| "`docker compose restart` applies updated images and env vars." | **False** | Restarts the old container; recreate is required |
| "`down` always deletes named volumes." | **False** | `down` keeps them by default; `down -v` deletes them |
| "`--rm` on a one-off container deletes data written to volumes." | **False** | Side effects in named volumes or external DBs persist |
| "Seeing `volumes:` in YAML proves the app writes to the volume." | **False** | Verify app write paths match `docker inspect .Mounts` |
| "Read-only rootfs prevents writing to mounted volumes." | **False** | Volumes retain their own read-write mount permissions |
| "Increasing `--memory` increases volume disk quota." | **False** | Memory limits and disk quotas are separate |
| "`docker ps --size` accounts for named volumes, logs, and binds." | **False** | Each storage type needs dedicated inspection |
| "`/ready` returning 200 proves backups and restores work." | **False** | Readiness does not verify durability or backups |
| "`CREATE TABLE IF NOT EXISTS` handles all schema migrations." | **False** | Handles initial creation only, not versioned migrations |
| "Two containers mounting one SQLite volume create an HA DB." | **False** | Real HA needs replication, consensus, and proper DB engines |
| "Fresh CI projects can reuse the same host port concurrently." | **False** | `-p` isolates project resource names, not host ports |
| "Removing an image deletes named volume data." | **False** | Images and volumes have independent lifecycles |
| "Surviving recreation means surviving disk failures." | **False** | Fault tolerance requires off-host backups or replication |
| "Clean builds and clean data are a single operation." | **False** | Both must be verified independently |

## 26. Self-Check Questions and Exercises

**Exercise 1 — Hidden inputs.** A Node app builds only on laptops holding pre-installed `node_modules`. On a fresh CI runner, `npm run build` fails. How do you audit the Dockerfile, build context, and lockfiles?

**Exercise 2 — `--no-cache`.** When running `docker compose build --no-cache app`, does it reset the DB named volume? Why does `--pull` still not guarantee reproducible builds?

**Exercise 3 — Where did the data go?** An app writes to `/data/app.sqlite3`, while Compose mounts `app_data:/database`. What is wrong, and where does the app write when rootfs is writable vs. read-only?

**Exercise 4 — Recreate.** `docker compose restart app` preserves data. Why is that insufficient proof that data lives outside the writable layer? Which command tests recreation properly?

**Exercise 5 — Ephemeral projects.** Two differently named Compose projects declare default volume `app_data` with no `external:` or explicit `name:`. Do they share data by default? When could two projects end up sharing one volume?

**Exercise 6 — Read-only rootfs.** After setting `read_only: true`, the app crashes with `Read-only file system: /app/cache`. Should you turn `read_only` back off immediately or classify the data first? List three clean design options.

**Exercise 7 — Volume permissions.** An app used to run as root; after adding `USER 10001`, SQLite fails with permission denied. Should you fix it with `chmod -R 777 /data`? What is the right permission approach?

**Exercise 8 — Backups.** You copy a live SQLite DB file during active writes and confirm the file exists. Why is that unsafe? How do you take a consistent backup and verify restoration?

**Exercise 9 — CI cleanup.** A pipeline runs `docker compose down -v` after tests. When is this safe, and when could it wipe real business data?

**Exercise 10 — Image vs. state.** Two environments run the exact same image digest yet return different counter values. Does that mean the build wasn't reproducible? What should you inspect?

**Exercise 11 — Base tags.** Two `docker build --no-cache --pull` runs on `python:3.12-alpine` produce different image IDs. Name three reasons why and how to stabilize inputs.

**Exercise 12 — Healthchecks.** `docker compose up --wait` succeeds and `/ready` returns 200. What additional tests prove data persists across recreation and business flows work?

**Exercise 13 — Data governance.** A named volume survives `docker compose down`, then the host disk dies. What does this illustrate about backups, RPO/RTO, and persistence vs. availability?

**Exercise 14 — Security.** The build context contains `.env.production` and the Dockerfile uses `COPY . .`. What does adding `.env.production` to `.dockerignore` solve, and which secret-exposure paths does it *not* solve?

**Exercise 15 — Multi-instance architecture.** A team scales the SQLite lab app to three replicas sharing one volume. Why must this never be treated as an HA database or safe multi-writer architecture?

### Suggested Answers

1. Inspect `COPY`, `.dockerignore`, lockfiles, in-image dependency installation commands, and verify the build context holds only declared files; fresh CI runners expose workstation dependencies.
2. No. `--no-cache` affects build caching, not volumes; mutable base tags, unlocked dependencies, networks, and platforms cause output drift.
3. `/database` mismatches `/data`; writes land in the writable layer at `/data` if allowed, or fail under a read-only rootfs.
4. `restart` keeps the existing container and writable layer. Run `up --force-recreate`, verify the container ID changes, and confirm `.Mounts` plus preserved values.
5. Normally Compose namespaces volumes with project prefixes; they collide only if sharing explicit `name:`, `external: true`, or identical backend bindings.
6. Classify first: move rebuildable caches to tmpfs or a cache volume, durable data to a named volume, or eliminate unnecessary local file writes.
7. No. Grant ownership/ACLs specifically for the target UID/GID via provisioning/init steps and verify rootless mappings.
8. Raw copies mid-write can miss WAL/transaction consistency. Use the SQLite Online Backup API or quiesced writers, then run restore tests.
9. Safe only on isolated disposable test projects/volumes on verified daemons; dangerous against shared external data or production volumes.
10. No. Identical images can mount different volumes, env vars, DBs, feature flags, or networks. Inspect runtime contracts and mounts.
11. Base tag updated with patches, unlocked dependencies, differing timestamps/platforms/toolchains. Pin digests, lock dependencies, log inputs.
12. Exercise business endpoints, mutate state, recreate the container, confirm persistence, and test a fresh project starting from clean initial state.
13. Local volumes do not survive host/disk failures; off-host backups, replication, and RPO/RTO-tested recovery plans are mandatory.
14. Keeps the file out of the build context and `COPY`; does not scrub already-committed git history, build args/logs, or CI leaks.
15. File-based SQLite locking lacks multi-host replication, leader election, and HA guarantees; use proper client/server HA databases.

## References

- [Docker Docs – Build context](https://docs.docker.com/build/concepts/context/): build inputs and context scope.
- [Docker Docs – Dockerfile best practices](https://docs.docker.com/build/building/best-practices/): base images, caching, multi-stage builds, `.dockerignore`.
- [Docker Docs – Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): build cache behavior and limits.
- [Docker CLI – docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/): `--no-cache`, `--pull`, and Compose build options.
- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--build`, `--force-recreate`, `--no-build`, `--wait`.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): named volume lifecycle management.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, permissions, and bind-mount risks.
- [Docker Docs – Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): health status, startup, internal checks.
- [Docker Docs – Docker Compose production](https://docs.docker.com/compose/how-tos/production/): managing Compose configs and deployments.
- [SQLite – Online Backup API](https://www.sqlite.org/backup.html): safe SQLite backups while in use.

## Conclusion

A well-containerized application passes **two independent, complementary checks**. First, a **clean build** creates the image purely from declared sources, dependencies, and toolchains without relying on stray laptop artifacts, databases, or secrets. Second, **explicitly managed data** assigns every piece of runtime state a clear location, ownership, permission set, lifecycle, and backup/restore plan.

Never treat `--no-cache` as wiping data, or `docker compose up --build` as proof of full reproducibility. Audit `.dockerignore`, base digests, lockfiles, Compose configs, and image metadata, then test against a **fresh project and volume**. Follow with deliberate **container recreation**, verifying the container ID changes while volume state persists, keeping fresh-data tests separate from upgrade-data tests.

Only when builds, healthchecks, runtime configuration, and data flows are all backed by evidence do you have a solid foundation for packaging, delivering, optimizing, and operating Docker reliably across environments without hidden machine dependencies.
