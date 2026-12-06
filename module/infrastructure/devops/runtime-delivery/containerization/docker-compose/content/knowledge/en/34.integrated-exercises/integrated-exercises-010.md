# Image Upgrades, Data Verification, and Controlled Rollback Drills

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish **image upgrade**, **container recreation**, **container restart**, **configuration version switch**, **data migration**, **backup**, **restore**, and **rollback**. Each operation has a different scope, reversibility, and risk profile.
- Prepare a Docker Compose upgrade with explicit versions/digests, a validated Compose model, a list of data to preserve, success criteria, stop gates (go/no-go), fallback plans, and clear ownership.
- Understand why a new container can lose the old **writable layer** contents while a matching named volume is preserved when the container is replaced; recognize cases where a different volume is used due to a changed project, context, or mount target.
- Build a multi-container lab consisting of a **Python HTTP + SQLite app**, an **Nginx reverse proxy**, and a **named volume** for data persistence, with locally built `v1`, `v2`, and `broken` application images.
- Use `docker compose config`, `images`, `ps`, `logs`, `exec`, `up -d`, healthchecks, and HTTP requests to determine which image is actually running and which data still exists.
- Create a **SQLite online backup** using the `sqlite3.Connection.backup()` API, copy the snapshot out of the container before upgrading, and verify the integrity of the copy.
- Perform an app image upgrade `v1 → v2` by changing a single `APP_TAG` value; verify the new endpoint, existing data, a new write operation, and healthcheck status.
- Intentionally deploy a `broken` image whose healthcheck fails in a **disposable lab**, then return to `v2` via a controlled change without accidentally deleting the volume during troubleshooting.
- Rehearse an **image rollback `v2 → v1`** and prove that both data created in v1 and data created while running v2 remain readable, because the lab **does not alter the database schema**.
- Explain why rolling back an image **does not equal rolling back the database**; choose expand/contract migration strategies, backward compatibility, data backup, and restore when incompatible schema changes exist.
- Build a single-host update runbook, observing downtime, health/readiness, upstream DNS, timeouts, rollback gates, audit/log retention, and what must not be automated with `down -v` or prune.
- Evaluate the lab with measurable criteria, checklists, incident scenarios, and self-check questions.

This lesson belongs to the **Integrated Practice** chapter of the **DEVOPS_DOCKER_COMPOSE** module: using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible development/integration-testing stacks while handling dependencies, secrets, persistent data, and runtime incidents.

**Key takeaway:** rollback is a **controlled state management plan for both application and data**, not just changing a tag and running `docker compose up -d`. A deployment is only successful when the image/config is correct, endpoints work, data remains intact, and the recovery path has been verified.

> **Safety Scope:** All operational examples are intended for a **disposable lab project** with synthetic data, with host ports bound only to `127.0.0.1`. Do not bring lab code or commands into production without reviewing security, HA, database backups, migrations, and change permissions. The Docker steps in this lesson are instructions for learners to practice on their own; authoring this lesson does not execute Docker Engine.

## 1. Distinguishing Images, Containers, and Data During Upgrades

### 1.1. Components with Different Lifecycles

```text
Release v1                                     Release v2
┌─────────────────────┐                       ┌─────────────────────┐
│ Image app:v1        │                       │ Image app:v2        │
│ read-only layers    │                       │ read-only layers    │
└────────┬────────────┘                       └───────────┬─────────┘
         │ create                                           │ create
         v                                                  v
┌─────────────────────┐                       ┌─────────────────────┐
│ Container app v1    │  -- replace/recreate ->│ Container app v2    │
│ writable layer #A   │                       │ writable layer #B   │
└─────────┬───────────┘                       └───────────┬─────────┘
          │ mount                                           │ mount
          └──────────────────┐    ┌────────────────────────┘
                             v    v
                       ┌──────────────────┐
                       │ Named volume     │
                       │ notes_data       │
                       │ /data/notes.db   │
                       └──────────────────┘
                             |
                    data to verify
```

- **Image**: an artifact with immutable layers identified by image ID/digest. A mutable tag can be reassigned to a different image; the tag string alone does not guarantee provenance.
- **Container**: a running instance created from an image and runtime configuration. When `up` replaces a container because the image or config changed, the old writable layer can be lost when the old container is removed.
- **Named volume**: Docker-managed storage outside the container writable layer, which can remain attached across v1 and v2 containers if the project, volume name, and mount target stay consistent.
- **Bind mount**: data on a host path or daemon filesystem; its lifecycle is not tied directly to the container, though a wrong source path or permissions can cause the app to see different data.
- **Database schema and data content**: changing the image can simultaneously alter read/write behavior or run migrations, so an intact volume **does not guarantee that app v1 can read data modified by v2**.

### 1.2. Commonly Confused Commands

| Command/action | Container | Image | Data named volume |
| --- | --- | --- | --- |
| `docker compose restart app` | Restarts the **existing container**; does not apply new config/image just because YAML changed. | Does not automatically pull/rebuild. | Continues mounting the same volume. |
| `docker compose up -d app` | Reconciles/recreates if Compose detects config or image changes. | Uses image per model and pull/build policy. | Preserves existing volume if mapping is unchanged. |
| `docker compose up -d --force-recreate app` | Forces container replacement even if config may be unchanged. | Does not mean building/pulling a new image. | Preserves named volume if mapping is consistent. |
| `docker compose pull app` | Does not replace the running container yet. | Downloads/updates image per source/tag. | Does not touch data volume directly. |
| `docker compose build app` | Does not replace the running container yet. | Builds image per `build` if declared on the service. | Does not touch data volume directly. |
| `docker compose down` | Stops/removes service containers and networks in scope. | Images remain by default. | Preserves named volumes by default. |
| `docker compose down -v` | Removes containers/networks and deletes volumes in CLI scope. | Images remain unless another option is used. | **Can delete named volumes and anonymous volumes; data loss risk.** |
| `docker compose down --rmi all` | Stops/removes containers. | Attempts to remove service images per scope/refs. | Does not automatically delete named volumes without `-v`; affects rollback images. |

**Do not use** `down -v`, `volume prune`, or `system prune --volumes` as a way to "fix a failed upgrade." They can destroy the data source needed for recovery.

### 1.3. Why Manage Images by Version or Digest?

If an image is `example/app:latest`:

- The tag can point to a different image after a subsequent pull.
- Different people may reference the same tag name while running different image IDs.
- There is insufficient basis to reproduce the previous release when a rollback is needed.
- When the registry is offline or the tag is overwritten, rollback may not be possible.

In the lab, use **explicit** local tags `compose-rollout-lab/app:v1` and `:v2` for observation. In production, record the **image digest**, source commit, SBOM/signature if policy requires, and artifact retention. Never rely on a registry continuing to hold a mutable tag as a rollback guarantee.

## 2. Conditions for a Controlled Upgrade

### 2.1. Five Evidence Groups Before Changing an Image

| Group | Mandatory questions | Recordable evidence |
| --- | --- | --- |
| **Scope** | Which Docker context and project are active? Which `-f`/profiles/env files are in effect? | `docker context show`, `docker compose config`, service list, release manifest. |
| **Artifact** | Has the new image been built/pulled, scanned, and given an identity? Is the old image still present for rollback? | Image tag/digest, build provenance, `docker image inspect`. |
| **Data** | What exact path does the app write to; is it a named volume, bind mount, or writable layer? Have backup/restore been tested? | `docker inspect .Mounts`, app DB queries, backup artifact. |
| **Readiness/traffic** | Does the healthcheck actually verify the app? Does the reverse proxy reconnect when the container IP changes? | `ps`, `logs`, HTTP smoke tests, error metrics. |
| **Rollback** | When do we stop the rollout, which tag do we revert to, and is the schema backward-compatible? | Defined go/no-go thresholds, playbook, approver, RPO/RTO. |

### 2.2. RTO, RPO, and "Good Enough Rollback"

- **RTO (Recovery Time Objective)**: the maximum acceptable service outage duration before recovery. A single host normally experiences downtime while the app container is recreated.
- **RPO (Recovery Point Objective)**: the maximum amount of data loss (measured in time) acceptable when restoring from backup. Rolling back **only the image** without modifying the DB is completely different from restoring the DB to an older snapshot.
- **Smoke tests**: a short test suite confirming health, critical functionality, old/new data, and security/network boundaries.
- **Go/no-go gate**: measurable criteria deciding whether to keep the new version or roll back, rather than relying on a hunch that "the container is Up."

Example lab criteria:

1. `GET /healthz` returns 200.
2. `GET /version` returns the expected `v1` or `v2`.
3. `GET /notes/note-001` still returns the content created before deployment.
4. `GET /features/summary` exists only when running `v2`.
5. A new `PUT` write followed by a read must be accurate.
6. Docker `app` is `healthy` and the proxy responds over HTTP on host loopback.
7. No `down -v`, no volume name change, and no project name change.

### 2.3. Why Prefer "Expand/Contract" for Database Changes?

If the v2 image runs a migration:

```text
ALTER TABLE notes DROP COLUMN message;
```

then the v1 image may fail when reading `message`. Switching the image back **does not restore the dropped column or deleted data**.

A lower-risk strategy when schema changes are needed is typically:

1. **Expand**: add the new schema while staying compatible with the old application.
2. Deploy app code that understands both new and old schemas, with planned dual-read/write or backfill.
3. Observe and verify data and rollback capability.
4. **Contract**: remove the old schema only after the rollback window has passed and a migration/restore plan exists.

The lab below **intentionally keeps the same schema in v1 and v2**. This enables rehearsing an image rollback without requiring a database rollback. The final sections analyze cases where simple rollback is not possible.

## 3. Multi-Container Lab Architecture

```text
                     Host browser / curl
                          127.0.0.1:18080
                                  |
                                  v
                    +-------------------------+
                    | Nginx reverse proxy     |
                    | compose service: proxy  |
                    | port 80 internal        |
                    +------------+------------+
                                 |
                            app_net / DNS
                                 |
                       http://app:8080
                                 |
                    +------------v------------+
                    | Python HTTP app         |
                    | image :v1 / :v2 / broken|
                    | port 8080 internal      |
                    | /healthz, /notes, ...   |
                    +------------+------------+
                                 |
                         /data/notes.db
                                 |
                    +------------v------------+
                    | Named volume notes_data |
                    | persistent across       |
                    | app container recreate  |
                    +-------------------------+

Backup path:
  SQLite online backup API -> /tmp/notes-backup.db inside container
        -> docker compose cp -> ./backups/notes-backup.db on host
```

**Why SQLite is chosen in this lesson:**

- Built into the Python standard library; no PyPI driver packages or third-party database server needed.
- Allows intentionally creating a record, checking queries, and using `sqlite3.Connection.backup()` to create a consistent snapshot of the DB file following SQLite semantics.
- Clearly demonstrates the boundary between **container writable layer vs named volume**.
- Two distinct Compose services (Nginx proxy and app) still exercise networking, dependencies, and healthchecks.

**Important limitations:** SQLite does not substitute for production PostgreSQL/Redis, clustering, or multi-engine migration drills. A SQLite file on a Docker named volume may fit a lab or a simple single process; do not scale multiple writers onto the same DB file or place it on network filesystems unsupported by SQLite. In production, use backup, restore, replication, and migration procedures matching the **actual database engine**.

### 3.1. Lab Repository Structure

```text
compose-rollout-lab/
├── compose.yaml
├── deploy.env
├── Dockerfile
├── app.py
├── nginx/
│   └── default.conf
└── backups/             # created during backup, DO NOT commit real data
    └── notes-backup.db
```

Each file is provided in full below. The lab uses POSIX Bash for illustrated commands; on Windows PowerShell, adjust directory creation, file editing, and quoting per shell syntax. **Paths inside the Linux container do not change when the host is Windows**.

### 3.2. `Dockerfile` — Application Image with Baked-In Version

```dockerfile
FROM python:3.13-alpine

ARG APP_VERSION=v1
ENV APP_VERSION=${APP_VERSION}

WORKDIR /opt/app
COPY app.py /opt/app/app.py

# Demo: run app unprivileged, grant proper /data permissions.
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup app \
    && mkdir -p /data \
    && chown 10001:10001 /data

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/opt/app/app.py"]
```

Explanation:

- Using the same `app.py` with different `ARG APP_VERSION` values builds **two distinct image artifacts**, each baking its version into the image environment.
- `APP_VERSION` is not supplied directly from the Compose service environment at runtime. Changing `APP_TAG` in deployment only selects an **already built** image.
- `python:3.13-alpine` is a convenient major/minor base image tag for the lab, though tags can still drift. Production should pin verified digests/versions.
- The image creates `/data` owned by UID/GID `10001` so the non-root app has permission in the data directory; with a new named volume and standard Docker backend, mount directory ownership is initialized per Docker volume semantics. With other backends or volume drivers, verify permissions instead of using `chmod 777`.
- `CMD` runs Python as the main process; the app below handles SIGTERM to stop cleanly within the grace period.
- Do not include DB files, secrets, backups, or host paths inside image layers.

### 3.3. `app.py` — Intentional Data-Handling API

```python
import json
import os
import re
import signal
import sqlite3
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

VERSION = os.environ.get("APP_VERSION", "v1")
DB_FILE = "/data/notes.db"
ID_PATTERN = re.compile(r"[a-z0-9-]{1,40}")


def connect():
    return sqlite3.connect(DB_FILE, timeout=5)


def initialize_database():
    with closing(connect()) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id TEXT PRIMARY KEY,
                    message TEXT NOT NULL
                )
            """)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def key_from_path(self):
        path = urlsplit(self.path).path
        if not path.startswith("/notes/"):
            return None
        key = path[len("/notes/"):]
        if not ID_PATTERN.fullmatch(key):
            return None
        return key

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/version":
            return self.reply(200, {"version": VERSION})

        if path == "/healthz":
            if VERSION == "broken":
                return self.reply(503, {"status": "unhealthy-demo"})
            try:
                with closing(connect()) as conn:
                    conn.execute("SELECT 1").fetchone()
                return self.reply(200, {"status": "ok"})
            except sqlite3.Error:
                return self.reply(503, {"status": "db-unavailable"})

        if path == "/features/summary":
            if VERSION != "v2":
                return self.reply(404, {"error": "not-available"})
            try:
                with closing(connect()) as conn:
                    count = conn.execute(
                        "SELECT COUNT(*) FROM notes"
                    ).fetchone()[0]
                return self.reply(200, {"count": count})
            except sqlite3.Error:
                return self.reply(503, {"error": "db-unavailable"})

        key = self.key_from_path()
        if key is None:
            return self.reply(404, {"error": "not-found"})

        try:
            with closing(connect()) as conn:
                row = conn.execute(
                    "SELECT message FROM notes WHERE id = ?", (key,)
                ).fetchone()
            if row is None:
                return self.reply(404, {"error": "note-not-found"})
            return self.reply(200, {"id": key, "message": row[0]})
        except sqlite3.Error:
            return self.reply(503, {"error": "db-unavailable"})

    def do_PUT(self):
        key = self.key_from_path()
        if key is None:
            return self.reply(404, {"error": "not-found"})

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.reply(400, {"error": "bad-content-length"})

        if not (0 < length <= 4096):
            return self.reply(413, {"error": "invalid-body-size"})

        try:
            body = json.loads(self.rfile.read(length))
            message = body["message"]
            if not isinstance(message, str) or len(message) > 200:
                raise ValueError("bad-message")
        except (ValueError, KeyError, TypeError, UnicodeDecodeError):
            return self.reply(400, {"error": "invalid-json"})

        try:
            with closing(connect()) as conn:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO notes (id, message)
                        VALUES (?, ?)
                        ON CONFLICT(id) DO UPDATE
                        SET message = excluded.message
                        """,
                        (key, message),
                    )
            return self.reply(200, {"id": key, "message": message})
        except sqlite3.Error:
            return self.reply(503, {"error": "db-unavailable"})


if __name__ == "__main__":
    initialize_database()
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)

    def graceful_stop(signum, frame):
        # Run shutdown() on another thread to avoid deadlock.
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, graceful_stop)
    signal.signal(signal.SIGINT, graceful_stop)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
```

Intentional characteristics:

- `PUT /notes/{id}` uses parameterized SQL and `ON CONFLICT DO UPDATE`; writing the same ID and message twice yields the **same final state**. This is lab-scoped idempotency and does not replace payment-grade idempotency mechanisms.
- `GET /notes/{id}` reads data from the **SQLite file `/data/notes.db`**.
- `GET /version` reports the actual version **inside the running image**, avoiding trusting only the tag in YAML.
- `GET /features/summary` exists **only on v2** and reads the same DB schema. This is a backward-compatible feature change used to test both upgrade and rollback.
- `GET /healthz` checks SQLite query capability, while `APP_VERSION=broken` intentionally returns HTTP 503 to rehearse the failure gate without **altering the schema or deleting data**.
- `initialize_database()` uses `CREATE TABLE IF NOT EXISTS` so both app versions initialize safely when the DB does not exist yet, **without** executing compatibility-breaking migrations.
- The app listens on `0.0.0.0:8080` **inside the container** so the Nginx container can connect over the Docker network; the app publishes no host ports.
- Request size limits and ID formatting make the lab easy to verify; the sample HTTP code does not include authentication, rate limiting, end-to-end TLS, or full production hardening.
- The handler catches common SQLite errors but does not replace full observability or exception handling. Without DB permissions, the app may fail on startup — that is a bug to investigate, not something to fix blindly with root or `privileged`.

### 3.4. `nginx/default.conf` — Proxy Capable of Re-Resolving App After Recreation

```nginx
server {
    listen 80;
    server_name _;

    # Docker embedded DNS inside a user-defined bridge network.
    resolver 127.0.0.11 valid=5s ipv6=off;

    location / {
        # Variable-based upstream forces Nginx to re-resolve app.
        set $backend_url http://app:8080;
        proxy_pass $backend_url;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Why not just write `proxy_pass http://app:8080;` and forget DNS? In some Nginx configurations, the upstream hostname is resolved only at start or reload; when `app` is recreated, **the container IP can change** and a static upstream may keep the old IP, causing 502s. In the lab, Docker DNS `127.0.0.11` is used with a variable-based upstream and `resolver ... valid=5s` to allow re-resolution.

**Do not assume one Nginx technique works identically across every proxy version or router**. Check for 502s, inspect logs, and verify after upgrades/rollbacks that the proxy reconnects to the backend via its service name. With Traefik, Caddy, or a different Nginx config, service discovery mechanics may differ. Compose's DNS name is stable per service, whereas container IPs are **not** a stable contract.

### 3.5. `deploy.env` — Selecting the Desired Running Version

Initially:

```dotenv
APP_TAG=v1
```

This file is a **deployment control input**, containing no secrets. Subsequent steps change one line to `APP_TAG=v2`, `APP_TAG=broken`, or `APP_TAG=v1`. Always invoke `docker compose --env-file deploy.env ...` consistently so Compose resolves the same version across commands.

If the host shell already has an exported `APP_TAG` variable, it can **override** the env file value per precedence rules. Before every upgrade, verify `config --images`/`config` and unset any host variable if present; do not assume opening `deploy.env` is enough.

### 3.6. `compose.yaml`

```yaml
name: compose-rollout-lab

services:
  app:
    image: "compose-rollout-lab/app:${APP_TAG:-v1}"
    # Use locally built images only; fail clearly if tag does not exist.
    pull_policy: never
    restart: unless-stopped
    stop_grace_period: 15s
    volumes:
      - type: volume
        source: notes_data
        target: /data
    networks:
      - app_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      start_period: 5s
      retries: 6

  proxy:
    image: nginx:stable-alpine
    depends_on:
      app:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./nginx
        target: /etc/nginx/conf.d
        read_only: true
        bind:
          create_host_path: false
    networks:
      - app_net
    restart: unless-stopped

networks:
  app_net:

volumes:
  notes_data:
```

Points to remember:

1. `image` uses Compose interpolation `${APP_TAG:-v1}` from `deploy.env`. There is no `build` section inside service `app`, so running `up` **does not automatically build a new image**; you must build the tag beforehand.
2. `pull_policy: never` (supported in Compose V2) requires using an image already present on the daemon rather than silently pulling a matching repository name from a registry. If an older Compose plugin does not recognize this field, upgrade Compose or adjust per CLI docs before starting.
3. `notes_data:/data` preserves the SQLite DB across **app container** replacements when project, context, volume name, and target stay unchanged. Do not store application data in the writable layer.
4. `proxy` publishes only to **host loopback `127.0.0.1:18080`**. `app` has no `ports`, and both containers communicate via `app_net` and `app:8080`.
5. `depends_on: condition: service_healthy` waits for `app` to become healthy during **Compose startup orchestration**, but does not automatically handle runtime failover or reconnection if `app` becomes unhealthy later.
6. The healthcheck runs `python -c` inside the **app image**, without relying on `curl` in the image; `/healthz` returns HTTP 503 for the `broken` image.
7. `stop_grace_period: 15s` gives the app time to handle SIGTERM before the runtime forces a stop. This does not guarantee zero dropped requests or zero downtime.
8. `nginx` bind mounts its config directory read-only and needs no host-mounted app source; changing app behavior requires rebuilding/deploying a new image — matching real upgrade verification.
9. `nginx:stable-alpine` is a convenient lab tag, not digest-pinned. Production must manage proxy image versions explicitly and scan for CVEs.
10. There is no Docker socket, database credential, or external volume. The lab still requires Docker daemon access according to host user permissions.

## 4. Preflight: Identifying the Right Docker Host, Project, and Image Artifacts

### 4.1. Environment Prerequisites

To run the lab:

- Docker Engine or Docker Desktop running **Linux containers** with a working Docker Compose plugin.
- Ability to pull `python:3.13-alpine` and `nginx:stable-alpine`.
- Permission to build local images and use named volumes on the lab daemon.
- Host port `127.0.0.1:18080` is free.
- Host has `curl` for HTTP requests and a text editor. On Windows PowerShell, use `curl.exe` to avoid alias differences, or use `Invoke-RestMethod` with appropriate methods and bodies.
- No other Compose project named `compose-rollout-lab` exists on the **same Docker daemon**.
- The command sequence below illustrates Bash/POSIX shell syntax. For PowerShell, write commands on a single line and adjust `mkdir -p`, quoting, and file edits; Docker Compose YAML and container-internal paths remain identical.

**File preparation step:** create exact `Dockerfile`, `app.py`, `compose.yaml`, `deploy.env`, and `nginx/default.conf` files per section 3. Do not copy only fragments and run `up`; missing images or bind sources will break the lab for reasons unrelated to rollback.

### 4.2. Verify the Daemon and Avoid Hitting Production

Inside the `compose-rollout-lab` directory:

```bash
docker context show
docker version
docker compose version
docker compose --env-file deploy.env config --quiet
docker compose --env-file deploy.env config --services
docker compose --env-file deploy.env config --images
docker compose --env-file deploy.env config
```

Expected:

- Project is named `compose-rollout-lab`.
- Service names are `app` and `proxy`; app image is `compose-rollout-lab/app:v1`.
- `app` uses named volume `notes_data` mounted at `/data`.
- Only `proxy` has port mapping `127.0.0.1:18080:80`.
- `proxy` and `app` share network `app_net`.
- App `healthcheck` calls HTTP on container loopback `127.0.0.1:8080`.
- No host bind for `/data`, no `privileged`, no Docker socket.

`config --quiet` validates the **static** model; it does not prove the image is built, volume permissions work, the app is healthy, or HTTP tests pass. **If the Docker context points to the wrong host or config ports/projects differ from expectations, stop immediately**.

### 4.3. Check Image Existence Before `up`

Before building, local images may not exist yet:

```bash
docker image ls compose-rollout-lab/app
```

Because of `pull_policy: never`, running `up` before building `:v1` causes Compose to report that the image is not found on the daemon. This is **intentional fail-fast behavior**, not a network dependency error. If the host uses a remote context, builds also happen via that daemon/builder; keep the context consistent across all steps.

### 4.4. Build Two Real Images, Preserving v1 as Fallback

From the directory containing `Dockerfile`:

```bash
docker build \
  --file Dockerfile \
  --build-arg APP_VERSION=v1 \
  --tag compose-rollout-lab/app:v1 \
  .

docker build \
  --file Dockerfile \
  --build-arg APP_VERSION=v2 \
  --tag compose-rollout-lab/app:v2 \
  .
```

Inspect:

```bash
docker image ls compose-rollout-lab/app

docker image inspect \
  compose-rollout-lab/app:v1 \
  --format '{{.Id}} {{index .Config.Env 0}}'

docker image inspect \
  compose-rollout-lab/app:v2 \
  --format '{{.Id}}'
```

The first inspect command **does not guarantee `.Config.Env[0]` is `APP_VERSION`**, since the base image may define several env vars in another order. To verify the version reliably, inspect all of `.Config.Env` or run a short-lived container:

```bash
docker run --rm \
  --entrypoint python \
  compose-rollout-lab/app:v1 \
  -c 'import os; print(os.environ.get("APP_VERSION"))'

docker run --rm \
  --entrypoint python \
  compose-rollout-lab/app:v2 \
  -c 'import os; print(os.environ.get("APP_VERSION"))'
```

Expected output is `v1` and `v2`. Both images may share many filesystem layers, yet their final image IDs differ due to the baked environment. For production, store the digest/provenance of every image rather than relying only on local tags.

### 4.5. Ensure the v1 Tag Is Not Overwritten

Do not run:

```bash
docker build -t compose-rollout-lab/app:v1 \
  --build-arg APP_VERSION=v2 .
```

if the goal is keeping v1 as a rollback image — this command reassigns `:v1` to an artifact containing `APP_VERSION=v2`, making the tag no longer reflect the intended version.

Cross-check build arguments, image ID, and `GET /version`; production should enforce tag immutability/signing policies to guarantee release provenance.

## 5. Create the v1 Baseline and Verifiable Reference Data

### 5.1. Start the v1 Stack

Confirm `deploy.env` contains:

```dotenv
APP_TAG=v1
```

Then run:

```bash
docker compose --env-file deploy.env up -d

docker compose --env-file deploy.env ps
docker compose --env-file deploy.env logs --tail=80 app
docker compose --env-file deploy.env logs --tail=80 proxy
```

Compose is expected to create container `app` from `compose-rollout-lab/app:v1`, create a named volume typically named `compose-rollout-lab_notes_data`, and start Nginx only after `app` becomes healthy per `depends_on`. The actual volume name may vary if you change the project name, use a custom `name`, or run another Docker Compose version; retrieve the actual name from `docker compose volumes` instead of hardcoding it.

**If `up` succeeds but host HTTP does not respond immediately**, wait for the healthcheck/readiness and retry; `up -d` alone does not guarantee end-to-end requests succeed the instant the command returns. Newer Compose plugins support `up --wait` to wait for running/healthy containers, though application-level checks are still required.

### 5.2. Verify the Actual Running Version Through the Reverse Proxy

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  http://127.0.0.1:18080/version
```

Expected JSON approximately:

```json
{"status": "ok"}
```

and:

```json
{"version": "v1"}
```

Checking health **is different from** checking version: a `v2` image can be healthy yet represent the wrong approved release. Both checks are necessary.

On PowerShell:

```powershell
curl.exe --fail --silent --show-error http://127.0.0.1:18080/healthz
curl.exe --fail --silent --show-error http://127.0.0.1:18080/version
```

### 5.3. Create a Note Before Upgrading

```bash
curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: application/json' \
  --data '{"message":"du-lieu-tao-o-v1"}' \
  http://127.0.0.1:18080/notes/note-001

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-001
```

Expected:

```json
{"id": "note-001", "message": "du-lieu-tao-o-v1"}
```

**Baseline evidence to save:** ID `note-001`, exact message, timestamp, app image ID, container ID, volume name/mount target, HTTP status, and image version. Do not rely solely on "I saw the page open."

Add a second note if desired:

```bash
curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: application/json' \
  --data '{"message":"ban-ghi-thu-hai"}' \
  http://127.0.0.1:18080/notes/note-002
```

Upon reaching v2, the summary endpoint will return `count` equal to the number of distinct note keys (typically 2 in a fresh lab). If the volume was reused from an earlier run, the count may be higher; **do not treat that as a v2 bug without inspecting existing data**.

### 5.4. Verify the v2 Feature Does Not Exist Yet on v1

```bash
curl --silent --show-error --include \
  http://127.0.0.1:18080/features/summary
```

Expected HTTP 404 and JSON `{"error":"not-available"}`. This serves as a **rollback verification signal** later: upon reverting to v1, the v2 feature disappears while data must remain intact.

Do not pass `--fail` to a command **intentionally testing for HTTP 404**, because curl will return a non-zero exit code and may skip output in scripts.

### 5.5. Inspect Actual Mounts to Verify Where Data Lives

```bash
docker compose --env-file deploy.env ps -a

docker compose --env-file deploy.env volumes

app_id="$(docker compose --env-file deploy.env ps -q app)"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s %s -> %s RW=%t\n" .Type .Source .Destination .RW}}{{end}}' \
  "$app_id"
```

Expected mount includes:

```text
Type=volume  Destination=/data  RW=true
```

The inspect format string above prints `volume <source> -> /data RW=true`, **without literal `Type=`**; the expected text merely describes the values. `Source` is the Docker daemon's storage path or reference, not a `./data` directory on the host.

Check the SQLite file inside the container:

```bash
docker compose --env-file deploy.env exec -T app \
  python -c "import os; print(os.path.exists('/data/notes.db'))"
```

Expected `True`. However, file existence **does not prove data correctness**; you must read notes via the API and run a DB integrity check.

### 5.6. Verify SQLite Integrity on v1

```bash
docker compose --env-file deploy.env exec -T app \
  python -c "import sqlite3; c=sqlite3.connect('/data/notes.db'); print(c.execute('PRAGMA integrity_check').fetchone()[0]); print(c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Expected `ok`, followed by `id/message` pairs. `PRAGMA integrity_check` verifies DB structure per SQLite; it does **not** replace business semantics checks, backup consistency checks, or validating expected row counts. In production, run heavy verification queries against a snapshot or replica if they might impact load.

## 6. Back Up Data **Before** Upgrading

### 6.1. Why Not Directly Copy a Live SQLite File Being Written To?

A command such as:

```bash
# DO NOT treat as a consistent backup if the DB is actively written.
docker compose cp app:/data/notes.db ./backups/notes.db
```

can copy mid-transaction while SQLite is modifying the file; depending on journal/WAL mode, the result may be inconsistent or miss sidecar files. SQLite provides an **online backup API** to create a valid snapshot while the source DB is open, so the lab uses it.

For PostgreSQL, use `pg_dump`/`pg_basebackup` or PostgreSQL-consistent snapshots; for Redis, evaluate RDB/AOF. **Do not apply `sqlite3.Connection.backup()` to other database engines**.

### 6.2. Create a Snapshot Inside the App Container Using the SQLite API

In the lab while app v1 is healthy:

```bash
docker compose --env-file deploy.env exec -T app \
  python -c "import sqlite3; src=sqlite3.connect('/data/notes.db'); dst=sqlite3.connect('/tmp/notes-backup.db'); src.backup(dst); print(dst.execute('PRAGMA integrity_check').fetchone()[0]); dst.close(); src.close()"
```

Expected:

```text
ok
```

This snippet uses SQLite's `backup` API to write a snapshot to `/tmp/notes-backup.db`. That copy **currently still resides inside the app container's writable layer** — when `app` is recreated, `/tmp` files can be lost. **Copy it out of the container before upgrading**.

In a real workflow, place the backup destination on a separate filesystem from the source DB when possible, check capacity/ACLs, and encrypt sensitive data. The lab uses synthetic ASCII data only.

### 6.3. Copy the Snapshot to the Host Backup Directory

On Bash:

```bash
mkdir -p backups

docker compose --env-file deploy.env \
  cp app:/tmp/notes-backup.db ./backups/notes-backup.db
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Path backups -Force | Out-Null
docker compose --env-file deploy.env cp app:/tmp/notes-backup.db ./backups/notes-backup.db
```

Now the copy lives **outside the container**, at `./backups/notes-backup.db` on the machine/path where the Docker Compose client writes files. For remote deployments, identify the actual storage location, permissions, and ability to retrieve backups off-host in case the host itself is lost.

`docker compose cp` copies between a service container and the local filesystem; **do not confuse it with `docker compose run --rm`**, where a one-off container has its own lifecycle.

### 6.4. Verify the Snapshot Actually Contains Data

If the host has SQLite-enabled `python3`, from the repository root:

```bash
python3 -c "import sqlite3; c=sqlite3.connect('file:./backups/notes-backup.db?mode=ro', uri=True); print('integrity:', c.execute('PRAGMA integrity_check').fetchone()[0]); print('notes:', c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Expected:

- `integrity: ok`.
- Contains `note-001` and message `du-lieu-tao-o-v1` (plus any additional notes).
- Backup file exists on the host with non-zero size.

If the host lacks Python, you can verify using a helper container that bind mounts the backup read-only separately, without **pushing the backup file back into the running volume**. In production, backup testing should include **restoring into an isolated environment** and application-level validation, not merely checking that a file exists on disk.

### 6.5. Distinguishing Backups from Rollout Checkpoints

| Evidence | What is it used for? | Sufficient for recovery? |
| --- | --- | --- |
| `PRAGMA integrity_check=ok` on live DB. | Verifying current DB structure. | No; the DB can still be deleted or overwritten improperly afterward. |
| `./backups/notes-backup.db` outside container. | Providing snapshot data for restore. | Not yet; must verify readability and have a restore plan. |
| `GET /notes/note-001` returns correct value. | Proving app logic reads current data. | No; this is a smoke test. |
| Saved v1 image ID/tag. | Redeploying the old app. | No if schema/data became incompatible. |
| Compose config + image ID + backup + restore test. | Evidence bundle for rollback/DR. | Much closer, though environment, credentials, networking, and permissions are still needed. |

**Never commit real database backups, credentials, access tokens, or certificate keys to Git**. Even though the lab uses dummy data, add `backups/` to `.gitignore` per standard practice.

## 7. Upgrade Image v1 → v2 with Explicit Acceptance Criteria

### 7.1. Pre-Upgrade: "Go/No-Go Gate"

Proceed only if **all** of the following pass:

- [ ] On the lab Docker context, project name `compose-rollout-lab`, affecting no other projects.
- [ ] `docker image inspect compose-rollout-lab/app:v1` and `:v2` both succeed.
- [ ] `GET /version` currently returns `v1`, `GET /healthz` returns HTTP 200.
- [ ] `GET /notes/note-001` returns `du-lieu-tao-o-v1`.
- [ ] `GET /features/summary` does not exist yet (404).
- [ ] `/data/notes.db` actually resides in the named volume, not the writable layer.
- [ ] Backup snapshot at `./backups/notes-backup.db` exists and passed `integrity_check` and baseline note checks.
- [ ] Ability to revert `deploy.env` to `APP_TAG=v1` and run the old image; v1 image was not overwritten.
- [ ] V1/v2 share the same schema with no compatibility-breaking migration.
- [ ] Brief single-host interruption during app recreation is acceptable.

**In production**, this gate also requires owner/approval sign-off, SLO/SLA checks, traffic/session impact assessment, secret compatibility, release commit/digest tracking, and application-specific backup/restore testing. Passing the lab does not prove production readiness.

### 7.2. Edit Only One Line in `deploy.env`

Open `deploy.env` and set:

```dotenv
APP_TAG=v2
```

Do not modify `compose.yaml`, change the volume name, switch Docker context, or add `down -v` to the deployment process. If `APP_TAG` is exported in the host shell, unset or align it consistently before running commands:

Bash (only if set in a prior step):

```bash
unset APP_TAG
```

PowerShell:

```powershell
Remove-Item Env:APP_TAG -ErrorAction SilentlyContinue
```

Then verify:

```bash
docker compose --env-file deploy.env config --quiet
docker compose --env-file deploy.env config --images
docker compose --env-file deploy.env config
```

**Expected:** service `app` resolves to `compose-rollout-lab/app:v2`, with `notes_data` and mount target `/data` unchanged; service `proxy` keeps its previous Nginx image, network, and bind source.

If the output still shows `:v1`, **do not proceed with `up`**: inspect `APP_TAG` from the host env, `--env-file`, and current working directory. Do not guess that Compose "cached the wrong value."

### 7.3. Execute the App Image Switch

In the lab:

```bash
docker compose --env-file deploy.env \
  up -d --no-deps app
```

Explanation:

- `up` reconciles service `app` with the new image tag in the effective model.
- `--no-deps` avoids starting or reconciling dependencies of the targeted service; `app` has no `depends_on` in the lab, and `proxy` keeps running.
- Compose replaces the `app` container once it detects the service image configuration changed; **no need to `down` the entire stack**.
- The container IP may change after recreation; the lab's Nginx uses a DNS resolver to reconnect by service name `app`.
- Named volume `notes_data` remains attached at `/data` if project, context, and mapping stay unchanged.

Do not interpret `up -d` as "zero downtime." During recreation, some requests may block, drop, or return 502 before the proxy sees a healthy backend.

### 7.4. Confirm the Container/Image Actually Changed

```bash
docker compose --env-file deploy.env ps -a
docker compose --env-file deploy.env images

app_id="$(docker compose --env-file deploy.env ps -q app)"

docker inspect \
  --format 'Container={{.Name}} ImageName={{.Config.Image}} ImageID={{.Image}}' \
  "$app_id"

docker compose --env-file deploy.env \
  logs --tail=80 app
```

Solid evidence includes:

- `.Config.Image` points to `compose-rollout-lab/app:v2`.
- `.Image` matches the image ID of the built v2 artifact.
- Container ID may differ from the v1 container.
- The `/data` mount still points to the proper named volume.
- `Health` transitions from `starting` to `healthy`.
- Logs show no SQLite permission errors, schema errors, or OOM events.

Image tags and image IDs **do not replace** HTTP application testing. A running container may still return business logic errors.

### 7.5. Wait for Healthy, Then Verify v2 Endpoints

On Compose V2 versions supporting `--wait`, you can combine after changing the container:

```bash
docker compose --env-file deploy.env \
  up -d --no-deps --wait --wait-timeout 90 app
```

`--wait` waits for the service to reach running/healthy state per its declared healthcheck; combined with `--no-deps` and `app`, it does not verify the end-to-end Nginx proxy path. If your CLI lacks `--wait`/`--wait-timeout`, watch `docker compose ps`, health status, and logs, then run HTTP probes manually.

Verify:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  http://127.0.0.1:18080/version

curl --fail --silent --show-error \
  http://127.0.0.1:18080/features/summary
```

Expected:

```json
{"version": "v2"}
```

and JSON such as:

```json
{"count": 2}
```

The count `2` applies only in a fresh lab with exactly `note-001` and `note-002` and no leftover notes. If an older volume has extra rows, the count differs; verify via query instead of treating a fixed number as the sole criterion.

### 7.6. Re-Verify Existing Data Immediately After Upgrade

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-001

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-002
```

Messages `du-lieu-tao-o-v1` and `ban-ghi-thu-hai` are expected to match accurately. This test is more meaningful than checking whether Nginx returns HTTP 200 on a static root page disconnected from the DB.

Write a new note while v2 is running:

```bash
curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: application/json' \
  --data '{"message":"du-lieu-tao-o-v2"}' \
  http://127.0.0.1:18080/notes/note-003

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-003
```

Expected:

```json
{"id": "note-003", "message": "du-lieu-tao-o-v2"}
```

This is new data created **after the v1 backup timestamp**. If you later **restore the DB from the v1 snapshot**, `note-003` could be lost; if you only roll back the image `v2→v1` while keeping the named volume, `note-003` **must still exist** because the schema is compatible.

### 7.7. Compare Health, Data, and Mounts After Rollout

```bash
docker compose --env-file deploy.env ps

docker compose --env-file deploy.env \
  exec -T app \
  python -c "import sqlite3; c=sqlite3.connect('/data/notes.db'); print(c.execute('PRAGMA integrity_check').fetchone()[0]); print(c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Expected `integrity_check=ok` and both `note-001` and `note-003` present.

If the DB does not exist or `note-001` disappeared, **stop running additional write tests**: check Docker context, project name, named volume mapping, logs, and backup. Data might still reside in an **older existing volume** if the deploy changed project/volume rather than being deleted. Never run `down -v` to "reset cleanly" before investigating.

## 8. Rehearsing a Faulty Release Without Touching Real Data

This section **intentionally introduces a failure**, solely for the disposable lab built above. The goal is observing an unhealthy deployment and **restoring the service to a known-good image** via a rollback procedure.

### 8.1. Controlled Failure Mechanism

In `app.py`:

```python
if path == "/healthz":
    if VERSION == "broken":
        return self.reply(503, {"status": "unhealthy-demo"})
```

Build a third image differing only by `APP_VERSION=broken`:

```bash
docker build \
  --file Dockerfile \
  --build-arg APP_VERSION=broken \
  --tag compose-rollout-lab/app:broken \
  .
```

The `broken` image keeps the exact same code and DB schema as v2/v1, drops no tables, and deletes no volumes, yet `/healthz` returns 503. Compose's healthcheck fails because Python's `urllib.request.urlopen` raises `HTTPError` on HTTP 503, causing a non-zero exit code.

**Why choose this failure?** It creates an unmistakable signal for the go/no-go gate without corrupting data or external networks. In real systems, failures can stem from import errors, schema mismatches, connection pool leaks, permissions, crashloops, or expired certificates; identify the causal chain before rolling back.

### 8.2. Prepare the Plan to Revert to v2 Before Deploying `broken`

Verify:

```bash
docker image inspect compose-rollout-lab/app:v2 \
  --format '{{.Id}}'

docker compose --env-file deploy.env ps
```

Ensure `deploy.env` currently has:

```dotenv
APP_TAG=v2
```

And confirm:

- `GET /version` is `v2`.
- `GET /healthz` returns 200.
- `GET /notes/note-003` contains `du-lieu-tao-o-v2`.
- The v2 image is present and was not retagged or overwritten.
- The pre-rollout backup still exists outside the container.

**Do not start the failure drill** if the v2 baseline is unhealthy or prior data has not been verified.

### 8.3. Switch to `broken` in the Lab

Edit one line in `deploy.env`:

```dotenv
APP_TAG=broken
```

Verify:

```bash
docker compose --env-file deploy.env config --quiet
docker compose --env-file deploy.env config --images
```

Expected image: `compose-rollout-lab/app:broken`.

Apply and wait in an environment **containing synthetic test data only**:

```bash
docker compose --env-file deploy.env \
  up -d --no-deps --wait --wait-timeout 35 app
```

Expect **the command to exit non-zero** because the app fails to become healthy before the timeout. The reported state may transition from `starting` to `unhealthy` depending on probe timing and Compose version. **Exact exit codes do not have to match across every platform**. If the CLI lacks `--wait`, use `up -d --no-deps app` and watch `docker compose ps`, health status, and logs over time.

Inspect:

```bash
docker compose --env-file deploy.env ps -a

docker compose --env-file deploy.env \
  logs --tail=80 app

curl --silent --show-error --include \
  http://127.0.0.1:18080/healthz
```

HTTP `503` at `/healthz` is the **expected failure signal** in this lab. If the proxy hits a transient DNS error during recreation, you may briefly see HTTP 502 followed by 503 once the backend accepts requests; inspect logs and retry within bounds.

### 8.4. Record the Failure Properly

A useful operator report looks like:

```text
Change: image v2 -> broken (controlled drill)
Context/project: lab verified
Previous image: compose-rollout-lab/app:v2, image ID recorded
New image: compose-rollout-lab/app:broken
Compose config: passed static validation
Runtime: container running but healthcheck nonzero/unhealthy
External HTTP: /healthz returned 503 or brief 502 during backend recreate
Data status: named volume mapping unchanged
Decision: NO-GO, roll back to v2
```

**Never count a running container or HTTP 200 on another endpoint as passing** when the healthcheck fails. Likewise, do not automatically conclude a database restore is required merely because the app is unhealthy; isolate image/config causes, dependencies, and data integrity.

### 8.5. Revert to the Known-Good v2 Image

Edit `deploy.env`:

```dotenv
APP_TAG=v2
```

Verify `config --images` prints `compose-rollout-lab/app:v2`, then run:

```bash
docker compose --env-file deploy.env \
  config --quiet

docker compose --env-file deploy.env \
  up -d --no-deps app

docker compose --env-file deploy.env ps

docker compose --env-file deploy.env \
  logs --tail=80 app
```

Once `app` is healthy, re-verify:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/version

curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-003
```

Expected: `version=v2`, `healthz=ok`, and v2 note intact.

**Drill rule:** when a release is judged no-go, roll back to the **exact most recently verified version**; do not run sweeping container/volume deletion commands simply because `unhealthy` appeared. The `broken` container is recreated by Compose back to v2, while files inside the named volume remain untouched.

### 8.6. Understanding the Limits of `--wait`

`docker compose up --wait` observes container running/healthy status; it does **not**:

- Validate business-critical reads/writes if the health endpoint is too trivial.
- Guarantee in-flight requests before recreation are not interrupted.
- Verify TLS, public DNS, network policies, or user-side authentication.
- Automatically restore data corrupted by a new release.
- Automatically roll back images when healthchecks fail.

A pipeline can use `--wait` to **detect failure and trigger a runbook**, but do not mistake a health-wait flag for a complete automated rollback system.

## 9. Rehearsing Image Rollback v2 → v1 While Preserving Data

### 9.1. Measurable Goals

After rolling the failure drill back to v2, we have:

- `note-001` created by v1.
- `note-003` created by v2.
- Identical SQLite schema `notes(id,message)` in both v1 and v2.
- Named volume `notes_data` holding both records.

A successful rollback in the lab must achieve:

1. `GET /version` returns `v1`.
2. `GET /healthz` returns `ok`.
3. `GET /notes/note-001` returns `du-lieu-tao-o-v1`.
4. `GET /notes/note-003` returns `du-lieu-tao-o-v2`.
5. `GET /features/summary` returns 404 again, because v1 lacks that feature.
6. DB `PRAGMA integrity_check` returns `ok`.
7. Uses the **exact same named volume**, with no `down -v`.

This is an **image rollback preserving post-deploy data**, distinct from a **v1 snapshot restore** which can discard notes written while v2 ran.

### 9.2. Switch the Tag Back to v1

Edit `deploy.env`:

```dotenv
APP_TAG=v1
```

Run:

```bash
docker compose --env-file deploy.env config --quiet
docker compose --env-file deploy.env config --images

docker compose --env-file deploy.env \
  up -d --no-deps app
```

Do not use `docker compose restart app`, because `restart` **does not switch the container image** when the env file is edited. `up` reconciles the different image and recreates the `app` container as needed.

**Do not add `--force-recreate` "just to be safe"** when the image/config diff already triggers recreation; in production, forced recreation can cause unnecessary downtime. You may use it in a lab when testing container lifecycles specifically, not as a substitute for understanding how image/config changes take effect.

### 9.3. Read Back Both Generations of Data

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/version

curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-001

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-003

curl --silent --show-error --include \
  http://127.0.0.1:18080/features/summary
```

Expected:

```text
/version            -> {"version":"v1"}
/healthz            -> {"status":"ok"}
/notes/note-001     -> message="du-lieu-tao-o-v1"
/notes/note-003     -> message="du-lieu-tao-o-v2"
/features/summary   -> HTTP 404
```

If `note-003` disappears, **do not conclude that is a normal consequence of rolling back the image**. By design in this lab, an image rollback must not erase data. Investigate Docker context/project/volume, app DB path, mount metadata, or actual code behavior.

### 9.4. Compare Image ID, Mounts, and Database

```bash
app_id="$(docker compose --env-file deploy.env ps -q app)"

docker inspect \
  --format 'ImageName={{.Config.Image}} ImageID={{.Image}}' \
  "$app_id"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s -> %s RW=%t\n" .Name .Destination .RW}}{{end}}' \
  "$app_id"

docker compose --env-file deploy.env exec -T app \
  python -c "import sqlite3; c=sqlite3.connect('/data/notes.db'); print('integrity:', c.execute('PRAGMA integrity_check').fetchone()[0]); print('rows:', c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Expected: image is v1, mount still targets `/data` with `RW=true`, and rows include both old and new notes.

Do not expect **container IDs to stay equal** across releases: when the image changes, containers are recreated and a new container ID is normal. Compare data, mounts, and image identity rather than requiring an unchanged container ID.

### 9.5. Summary of the Rollback Drill

| Change | Expected result | What does this actually prove? |
| --- | --- | --- |
| Tag v1 → v2 | `GET /version` becomes v2. | The new image is running, not just an edited env file. |
| Named volume preserved | v1 note readable via v2. | Pre-upgrade data persists across container recreation. |
| Write v2 note | New note immediately readable. | v2 app writes to the proper mount. |
| v2 → broken | Healthcheck fails / HTTP 503. | Go/no-go gate can catch a bad release. |
| broken → v2 | Health and new note preserved. | Rolling back an image does not require restoring the DB. |
| v2 → v1 | Feature summary 404, v1/v2 notes still readable. | Code rollback under **compatible schema** conditions. |

**Do not overgeneralize:** this lab does not prove image rollback is safe with real schema migrations, queue workers with in-flight jobs, message ordering, cache formats, authentication sessions, or external side effects. Those must be verified per application.

## 10. When Image and Data Are Incompatible: Do Not Roll Back Blindly

### 10.1. Image Rollback vs. Data Restore Have Different Meanings

Timeline example:

```text
T0: v1 running, DB has note-001
T1: create DB backup snapshot-v1
T2: upgrade to v2, DB still has note-001
T3: v2 creates note-003
T4: v2 fails, service must return to working state

Option A — IMAGE ROLLBACK:
    Switch container to app:v1; KEEP live DB at T4
    -> note-001 and note-003 remain if schema is compatible

Option B — DATA RESTORE from T1:
    Replace live DB with snapshot-v1 via restore procedure
    -> note-001 remains, note-003 (created after T1) may be lost

Option C — HOTFIX/FORWARD FIX:
    Keep app v2 and patch forward with v2.1
    -> Often safer if schema/data passed a point of no return
```

These three decisions carry distinct risks:

| Change dimension | Easily reversible? | Must verify |
| --- | --- | --- |
| Image `v2 → v1` | Possible, **if v1 understands the existing DB/config/message format**. | Schema compatibility, feature flags, data semantics, migrations. |
| Compose config v2 → v1 | Usually possible, though uncertain if networks/secrets/volumes changed. | Effective `config`, mounts, ports, dependency names. |
| Database schema v2 → v1 | Not automatic. | DDL reversibility, backup consistency, data loss, backfill. |
| Database contents T4 → T1 | **May lose writes from T1–T4**. | Approved RPO, downstream systems, audit trail. |
| External side effects | Usually impossible to undo via image change. | Emails, payments, webhooks, queue acks, 3rd-party APIs. |
| Cache/session format | May require invalidation/migration. | Compatibility, auth sessions, expiry, and user impact. |

### 10.2. Compatibility-Breaking Migrations Make v1 Rollback Fail

Suppose v1 queries:

```sql
SELECT id, message FROM notes WHERE id = ?;
```

A **breaking** v2 migration:

```sql
ALTER TABLE notes DROP COLUMN message;
```

If v1 is then rolled back, v1 queries fail even though the volume still exists and the container appears healthy at the process level. Depending on SQLite version, DDL support varies; this SQL line illustrates the hazard, **not a command to run in the lab**.

**Do not drop columns on the lab DB holding baseline data and assume rollback is safe**. The purpose here is code rollback when **schema is unchanged**; to practice migration failures, use a **separate copy of the data, never the volume holding the baseline**, and prepare a restore.

### 10.3. Expand/Contract for Reversible Upgrades

A typical deployment schedule includes:

1. **Expand schema**: add new columns/tables/indexes without disrupting v1; do not delete old fields.
2. **Deploy dual-compatible app v2**: v2 can read old data and write compatibly or dual-write per controlled design.
3. **Backfill data**: run a job with checkpoints, timeouts, idempotency, load throttling, and error monitoring.
4. **Canary/validation**: verify both v1 and v2 still read critical data before closing the rollback window.
5. **Close rollback window**: only after committing not to return to v1 do you **contract the schema** and drop old formats.
6. **Test backup/restore at critical milestones**, especially prior to irreversible migrations.

Not every change supports dual-writes or quick contraction. Obtain sign-off from the DBA/data owner and application owner, explicitly marking the **point of no return**.

### 10.4. Separate Migrations from Every Container Startup

An anti-pattern:

```text
Every app container start -> automatically runs destructive migration
```

In a Compose project, `up -d`, restarts, or scaling can trigger multiple containers running startup scripts concurrently. Non-idempotent migrations can race, lock the DB, or lose data.

Prefer:

- A dedicated, versioned, reviewed migration tool or one-off job.
- Separating **schema prepare/expand** from **application rollout** and post-window **contract**.
- Never logging secrets or migration SQL indiscriminately.
- Tracking migration version metadata in the DB alongside backup snapshots and rollback gates.
- For PostgreSQL, using appropriate SQL migration tools with locking and idempotency; do not reuse the lab's SQLite approach.

### 10.5. Do Not Use Backup Snapshots as a Casual "Undo Button"

Restoring from T1 can:

- Erase valid transactions committed after T1.
- Drop idempotency keys or alter queue state, causing duplicate processing.
- Cause DB state mismatches with object storage, external APIs, search indexes, or caches.
- Leave counters, audit logs, and replication state inconsistent.
- Violate RPO/RTO if unapproved.

Therefore, when v2 fails, assess in order:

1. Can v1 still read the **current DB**?
2. Can you disable a feature or roll forward with a hotfix without restoring the DB?
3. Can selective repair or a backward-compatible migration fix it?
4. If DB restore is unavoidable, back up current state first, quiesce writers, and document data gaps and reconciliation steps.
5. Can you test the restore in an isolated environment and verify app-level consistency before shifting traffic?

**In this lab, the right choice is image rollback rather than snapshot restore**, since v1 and v2 share the same schema and write valid data.

## 11. Rehearsing Backup Verification in an Isolated Environment

### 11.1. Why Backup Existence Alone Is Insufficient

A non-zero-byte `notes-backup.db` file does not prove it holds complete data or can be opened cleanly. SQLite `PRAGMA integrity_check` catches structural corruption but does not validate business semantics. Before production deploys, ensure:

- Backups live in storage **with a lifecycle independent of the container/project**, access-controlled.
- Checksums, metadata, and timestamps are recorded.
- Restore tests run in an isolated environment.
- Reference data queries and app-level smoke tests pass.
- RPO/RTO are measured from an actual restore, not just calculated on paper.

### 11.2. Restore a *Copy* into an Independent Host Directory

**Optional lab exercise**, leaving the running `notes_data` volume untouched:

```bash
mkdir -p restore-check

cp ./backups/notes-backup.db \
   ./restore-check/notes.db
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force restore-check | Out-Null
Copy-Item -Path backups/notes-backup.db -Destination restore-check/notes.db
```

This is a **copy of the backup**, not the app's live SQLite DB.

On a host with Python:

```bash
python3 -c "import sqlite3; c=sqlite3.connect('file:./restore-check/notes.db?mode=ro', uri=True); print('integrity:',c.execute('PRAGMA integrity_check').fetchone()[0]); print('rows:',c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Snapshot T1 is expected to contain `note-001` and any notes written **before the backup**; if `note-003` was created after T1, this snapshot **will not contain `note-003`**. That is not a backup bug — it demonstrates RPO.

### 11.3. Never Restore Directly into a Live Volume While the App Is Writing

Do not run:

```bash
# FORBIDDEN AS A LIVE DB RESTORE PROCEDURE:
cp ./backups/notes-backup.db /var/lib/docker/volumes/.../notes.db
```

Reasons:

- Host volume paths are an implementation detail and vary across Docker Desktop, remote daemons, and volume drivers.
- Overwriting SQLite/PostgreSQL/Redis files **while the process is active** can corrupt consistency.
- Altering files via bind mounts/host paths without coordinating the app leaves WAL/journal files and caches out of sync.
- Restoring into production overwrites writes made after the backup timestamp.

When data recovery is truly needed, a safe workflow stops/quiesces writers, snapshots current state, selects the verified backup, restores into a **new/isolated** volume, verifies integrity and app logic, and switches the app per maintenance plan. For PostgreSQL/Redis, use DB-native restore/replication/backup tooling rather than copying an arbitrary lab file.

### 11.4. Testing Restore Without Changing the App Image

You can leave v1 running and have an **independent process** open `./restore-check/notes.db` with SQLite in read-only mode. This validates the backup copy without running `docker compose up` or attaching the restored volume to the app. With production data, the verification environment must isolate networking and credentials and trigger no external side effects.

## 12. Compose Operations That Can Disrupt Upgrade Plans

### 12.1. `restart` Does Not Apply a New Image Tag

If you change `deploy.env` from `APP_TAG=v1` to `v2` and then run:

```bash
docker compose --env-file deploy.env restart app
```

Docker simply restarts the existing container; it **is not a command to roll out a new image**. Use `up -d app` or another deployment workflow so Compose reconciles the image and configuration.

To verify, inspect `docker inspect .Config.Image` and `GET /version`, not merely `docker compose config --images` (`config` describes **desired state**, not confirmed runtime change).

### 12.2. `pull`, `build`, and `up` Are Distinct Phases

- `docker compose pull` downloads declared images if policy allows; it does not replace running containers.
- `docker compose build` builds services declaring `build`; the lab Compose file has no `build` on service `app`, so **the lab runs `docker build` manually** to build v1/v2/broken tags.
- `docker compose up` creates/starts/recreates containers per model; it may pull newer images per policy, without verifying artifact provenance by itself.
- `docker compose images` displays images linked to project containers, aiding verification, though image IDs/digests should still be inspected for provenance.
- `docker compose config --images` lists image references in the **effective model**, without proving containers actually run them.

Distinguish **desired image** (`config`) from **running image** (`docker inspect`/HTTP version).

### 12.3. `up --force-recreate` Is Not Equivalent to Updating an Image

If image tag v1 still points to the same image ID, running:

```bash
docker compose --env-file deploy.env \
  up -d --force-recreate app
```

creates a new container from the exact same v1 image. It does not turn the code into v2, yet it can still cause downtime and erase files in the writable layer. Use `--force-recreate` intentionally when testing lifecycle behavior, not as a generic upgrade command.

### 12.4. `down -v` and `--renew-anon-volumes`

The lab uses named volume `notes_data`. Two actions to avoid during rollouts:

```bash
# WARNING: can delete data named volumes.
docker compose --env-file deploy.env down -v

# WARNING: renews anonymous volumes if the service uses any.
docker compose --env-file deploy.env up -d --renew-anon-volumes
```

`--renew-anon-volumes` targets **anonymous volumes**, not the lab's named volume `notes_data`. However, in other stacks, anonymous volumes can hold important data; never pass the flag out of habit. `down -v` can destroy SQLite data in the named volume and is not a "clean rollback."

### 12.5. Project Name, Volume Name, and Docker Context Must Remain Invariant

With `name: compose-rollout-lab`, Docker typically names the volume `compose-rollout-lab_notes_data`. If an operator:

- Passes `-p compose-rollout-lab-v2`.
- Exports a different `COMPOSE_PROJECT_NAME`.
- Changes top-level `name:`.
- Renames the logical volume or `volumes.<name>.name`.
- Switches Docker context/daemon.
- Changes mount target `/data`.

... then app v2 may see a **new/empty volume** while the old volume still sits untouched. An apparent "data loss after deploy" **does not automatically mean data was deleted**.

Check:

```bash
docker context show
docker compose --env-file deploy.env volumes
docker volume ls
docker compose --env-file deploy.env config
docker inspect <APP_CONTAINER_ID>
```

`<APP_CONTAINER_ID>` is a placeholder; substitute the actual ID from `docker compose ... ps -q app`. Never delete an "empty volume" or run daemon-wide prune before locating the original data source.

### 12.6. Restart Policies Do Not Guarantee Rollback

`restart: unless-stopped` tells the Docker runtime to restart `app` if the process exits per policy, yet:

- It never rolls back image `v2→v1` when the healthcheck becomes `unhealthy`.
- A running process returning HTTP 503 stays running/unhealthy.
- It cannot restore a deleted named volume or repair a corrupted DB schema.
- It does not handle Docker host/daemon failures, full disks, or external DNS issues.
- It does not provide zero-downtime single-host rollouts.

**Do not infer that a service with `restart: unless-stopped` will stay healthy or roll itself back.**

## 13. Image Upgrade Runbook for Real Applications

### 13.1. Stage 0 — Prepare and Lock Scope

Record in the change record:

```text
Change ID: <organization ticket ID>
Docker context / server: <approved host/cluster>
Project: <exact name>
Compose files / profiles / env files: <exact execution set>
Current app image digest: <verified image>
Target app image digest: <approved release>
Current schema version: <from migration tool/DB>
Target schema version: <if applicable>
Data volumes / mount targets: <name, driver, path>
Backup artifact: <ID, timestamp, verified restore>
RTO / RPO: <approved objectives>
Maintenance window / on-call owner: <responsible person>
Go/no-go gates: <endpoints, queries, error rate, latency>
Rollback limit / data compatibility: <conditions>
```

Do not leave placeholders in a real change ticket. In production, verify the prior release can still be pulled/started (not merely that a tag name exists) and that its credentials/secrets remain valid.

### 13.2. Stage 1 — Pre-Deploy

1. **Inventory**: context, Compose model, runtime containers, and volume mounts.
2. **Artifact**: build/pull from trusted registry, pin digest, complete policy vulnerability scans.
3. **Data baseline**: DB schema version, key business counts, sample request/response checks, logs, backups.
4. **Migration review**: establish whether v2 breaks compatibility with v1; if so, do not promise a simple image rollback.
5. **Blast radius**: dependent services, worker queues, proxy upstreams, schedulers, long-lived connections.
6. **Health design**: readiness probes test meaningful dependencies rather than returning static 200.
7. **Observability**: 5xx rates, latency, OOMs, disk/inodes, connection errors, HTTPS certs, healthcheck events.
8. **Approval**: app/DB owners, maintenance window, and on-call escalation path.

### 13.3. Stage 2 — Planned Deployment

In the lab, `up -d --no-deps app` suffices to demonstrate an image rollout. In production, execution depends on stack design:

- If Nginx/Envoy/Traefik proxies to the app over Compose DNS, verify **re-resolution** when the container IP changes.
- For long-running requests, ensure SIGTERM draining, proper `stop_grace_period`, and client-side idempotency/timeouts.
- With workers/queues, drain or stop fetching new jobs before replacing instances to prevent duplicate processing or lost acks.
- With migrations, execute in approved sequence; do not bundle destructive DB migrations into every container startup.
- Even with multiple replicas on one host, recreating a service can still interrupt traffic; Compose does not promise zero-downtime rolling upgrades like an HA orchestrator.
- If proxy and DB share the same host, monitor CPU, memory, and disk pressure while pulling/building; disk exhaustion can stall deploys mid-way.

### 13.4. Stage 3 — Post-Deploy Gate

A baseline gate:

| Gate | Pass condition | If failed |
| --- | --- | --- |
| Image identity | Running container uses approved digest/tag. | Halt rollout; investigate actual image and config drift. |
| Runtime health | Service healthy, no restart loop or OOM. | Inspect logs, dependencies, permissions, schema. |
| Proxy/traffic | End-to-end route returns properly; error rate/latency within bounds. | Inspect service DNS, connection pooling, upstream config. |
| Data continuity | Old records intact, new reads/writes accurate, DB integrity check passes. | Halt further writes; verify data/mount/schema before rolling back. |
| Security | Ports, networks, credentials, TLS/headers meet policy. | Do not open extra ports or enable `privileged` as a quick fix. |
| Compatibility | v1/v2 and schema compatible inside rollback window. | Evaluate forward-fix/migration/restore plan; do not retag blindly. |
| Observability | Logging/metrics/alerts active with intact baseline. | Restore monitoring before expanding rollout. |

Base go/no-go milestones on **measurements**: 5xx count, timeouts, business KPIs, DB consistency, and observation windows. A lone `healthy` status is insufficient for data-critical applications.

### 13.5. Stage 4 — Rollback or Forward-Fix

If a gate fails:

1. **Halt rollout expansion**; do not propagate the same defect to other services.
2. Collect evidence: image digest, Compose config, logs, health status, DB state, recent writes.
3. Classify the failure: image/code/config, transient dependency, schema/data incompatibility, or external side effect.
4. If schema is compatible: deploy the verified fallback image, **keep the DB volume**, verify health and old/new data.
5. If schema is incompatible: consult the migration owner/DBA; prefer a forward-fix or backward-compatible patch when feasible.
6. If data restore is unavoidable: get RPO approval, stop writers, back up current state, restore in isolation, and reconcile writes/side effects.
7. Re-verify user traffic and error metrics after rollback.
8. Record release status, root cause, and remediation plan without deleting logs or volumes serving as evidence.

### 13.6. Stage 5 — Closure and Retention

- Retain the previous release image for the duration of the rollback window.
- Retain backups per RPO/retention policy, ensuring off-host storage for DR.
- Monitor application data post-rollback through at least a full traffic/job cycle.
- Clean up old containers/images only after confirming forensics/rollback no longer need them and obtaining owner approval.
- Never prune shared named volumes on a server simply because they appear "unused."
- Update migration/Compose documentation so future deployments remain reproducible.

## 14. Integrating Checks into CI Without Disrupting Other Jobs' Data

### 14.1. Automatable Checks

A pre-deployment pipeline can verify:

1. **Compose model lint**: `docker compose --env-file deploy.env config --quiet`.
2. **Image build/provenance**: tag per commit/job, validate image ID and base image policy.
3. **App health**: wait for `healthcheck` healthy state.
4. **API smoke**: `GET /version`, `GET /healthz`, `PUT/GET notes`.
5. **Persistence regression**: recreate the app container, then GET the created note.
6. **Rollback regression**: switch tag `v2→v1` when schema is compatible and confirm newly created data remains readable.
7. **Negative test**: the `broken` image must fail the health gate; the pipeline must not mark the release green.
8. **Backup validation**: SQLite backup API, snapshot integrity, reading reference data from a copy.
9. **Scoped cleanup**: clean up only the CI job's own project without daemon-wide pruning.

### 14.2. Why Avoid Fixed Project Names and Ports in Parallel Runs?

The lab declares:

```yaml
name: compose-rollout-lab
ports:
  - "127.0.0.1:18080:80"
```

If two CI jobs share one Docker daemon concurrently:

- Two jobs using the same project name can reconcile or remove each other's containers.
- Host port `18080` gets claimed by one job, causing the other to fail binding.
- Local images sharing tag `compose-rollout-lab/app:v2` can be rebuilt and reassigned mid-test for the sibling job.
- `down -v` on a shared project can wipe the other job's volume.
- `docker system prune` affects the entire daemon regardless of the current CI directory.

To parallelize safely, give each job an **isolated project name**, job/build-scoped image tags/digests, distinct host ports (or Docker-network-only smoke tests publishing no host ports), and project-scoped cleanup. Do not assume this lab works out of the box on shared parallel runners.

### 14.3. Pipeline Gate Pseudocode

```text
RELEASE_IMAGE = build_immutable_image(commit)
FALLBACK_IMAGE = verify_previous_image_available()
DATA_BACKUP = create_and_verify_backup()

if not (image_scan_ok and compose_config_ok and backup_ok):
    BLOCK_DEPLOY

deploy(RELEASE_IMAGE)
wait_for_readiness_with_deadline()

if not (version_ok and app_health_ok and old_data_ok and new_write_ok):
    STOP_ROLLOUT
    if database_backward_compatible:
        deploy(FALLBACK_IMAGE)
        validate_old_and_new_data()
    else:
        ENTER_INCIDENT_RUNBOOK
        decide_forward_fix_or_db_recovery()

record_release_manifest_and_evidence()
```

Do not automatically restore an older DB on every app health failure: a healthcheck timeout does not imply corrupted data, whereas restoring could erase valid writes committed after the snapshot.

### 14.4. Preserving Exit Codes Properly in Bash

In an isolated CI job, for example:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

docker compose --env-file deploy.env config --quiet

docker compose --env-file deploy.env up -d --wait --wait-timeout 90

curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz >/dev/null

curl --fail --silent --show-error \
  http://127.0.0.1:18080/version >/dev/null
```

**Sample limitations:** intended only for dedicated runners or controlled environments with isolated host ports/projects, pre-built images, and verified Docker context. Do not run directly on parallel shared runners. A full pipeline also needs `trap` cleanup, release manifests, and backup gates. When piping `curl ... | tee`, enable `set -o pipefail` so output commands do not mask `curl` failures.

### 14.5. Detecting Non-Zero Exits in Intentional Failure Tests

During the `broken` failure drill, `up --wait` is **expected to fail**. A test script must distinguish expected failure from unexpected failure:

```bash
set +e
docker compose --env-file deploy.env \
  up -d --no-deps --wait --wait-timeout 35 app
rc=$?
set -e

if [ "$rc" -eq 0 ]; then
  echo "FAIL: broken image unexpectedly passed readiness"
  exit 1
fi

echo "PASS: readiness gate rejected broken image"
```

**This is not the entire test**: still verify that the running image truly is `broken`, `/healthz` returns 503, and the data volume remained intact. A missing Docker daemon or port conflict would also return non-zero; good tests check the **cause**, not just the exit code.

When the negative test finishes, **revert `deploy.env` to a healthy tag and redeploy** before returning the runner to subsequent jobs.

## 15. Diagnostic Table When Upgrade or Rollback Fails

| Symptom | Common causes | Evidence to check | Remediation |
| --- | --- | --- | --- |
| `up` cannot find `app:v2` | Image not built yet, built on wrong Docker context, wrong tag, `pull_policy: never`. | `docker image ls`, `docker context show`, `config --images`. | Build/publish approved image on target daemon; never switch to mutable `latest` to bypass. |
| `deploy.env` says v2, app still v1 | Host env `APP_TAG` overrides it, or container wasn't reconciled. | `config --images`, `docker inspect .Config.Image`, `GET /version`. | Unset env override and run `up -d app`; not just `restart`. |
| `config` shows v2, API reports v1 | Container still uses old image or request hits wrong host/project. | Docker context, proxy ports, runtime image ID. | Identify correct route/container; recreate app per approved model. |
| Images tagged v1/v2 return same version | Tag overwritten during build, build arg unused, bad cache/provenance. | `docker run --rm --entrypoint python ...`, image IDs, Dockerfile. | Rebuild with explicit tags/versions; do not use tainted image as fallback. |
| `up -d` passes, healthcheck `unhealthy` | App running but `/healthz` 503, DB unreachable, or bad probe. | `ps`, app logs, health command, GET `/healthz`. | Classify image/DB/permission/probe issue; controlled rollback or forward-fix. |
| Nginx returns 502 after app recreate | App not ready yet, stale upstream IP/DNS, or wrong network. | Nginx/app logs, `app_net` membership, DNS resolver. | Wait for readiness, fix service discovery/resolver; never publish app port publicly. |
| HTTP port `18080` already in use | Another project or host process listening. | `docker compose ps`, host listeners/daemon contexts. | Use approved dedicated lab host/port; never kill unknown processes. |
| App fails to open `/data/notes.db` | Named volume permissions/UID/GID, or read-only/full filesystem. | `inspect .Mounts`, `ls -ldn /data`, app logs, free disk. | Provision least-privilege ownership matching mapping; never `chmod 777`. |
| v1 note vanishes when v2 runs | Changed project name, Docker context, volume name/target, or app write path. | `config`, `volumes`, `inspect .Mounts`, DB path. | Locate old volume and backups; never `down -v`/prune. |
| `note-003` vanishes after v1 rollback | Old snapshot restored, volume swapped, destructive code, or wrong project. | Runbook/actions, volume mounts, API notes, snapshot timestamps. | Investigate data changes; follow recovery policy before writing more. |
| `features/summary` still 200 on v1 | App container still runs v2 or request routed to another container. | `GET /version`, image inspect, proxy logs. | Reconcile v1 image and verify target service/route. |
| `features/summary` 404 on v2 | Wrong app image version or wrong route/proxy path. | `GET /version`, app logs, direct app checks. | Verify build arg, tag/image ID, Nginx proxy path. |
| Backup missing on host | Snapshot stayed in container `/tmp` without `compose cp`, or wrong client path. | `ls /tmp` in app, host `./backups`, `compose cp` logs. | Copy snapshot off container **before recreate** and verify. |
| Backup fails to open or misses notes | Overwritten snapshot, wrong timestamp/DB path, or inconsistent live file copy. | Backup timestamp, integrity check, source path. | Re-create via DB-native online backup and test restore. |
| `PRAGMA integrity_check` fails | Corrupted SQLite file or I/O/storage fault. | SQLite logs, volume health, backup history. | Stop writers and run DB recovery policy; never blindly `rm`/`VACUUM`. |
| v1 cannot read schema after v2 | v2 ran a compatibility-breaking migration. | DB migration version, SQL errors, release notes. | Do not just roll back image; execute approved forward-fix or restore. |
| `broken` image not marked unhealthy | Missing/wrong healthcheck, proxy masking, or image not actually `broken`. | `config`, runtime image ID, `docker compose ps`, direct health probe. | Verify endpoint returns 503 and health command exits non-zero. |
| `up --wait` times out though app returns 200 | Overly strict healthcheck, wrong URL, or slow readiness. | Health logs, timing, dependency readiness. | Adjust probe/budget with rationale; do not set infinite timeouts. |
| v1 image deleted before rollback needed | `image prune -a` ran or registry tag replaced/removed. | Local images, release artifact store/digest. | Enforce retention of previous digests and registry artifacts. |
| Same named volume yet data non-persistent | App actually writes outside `/data`. | App config/write paths, Mounts, DB file location. | Fix write path or mount target; salvage data from old layer if present. |
| Volume exists yet DB looks empty | App initialized a fresh DB elsewhere, or major image/PGDATA changed in real stack. | Runtime env/mounts/config and DB logs. | Locate true data dir; never delete old volumes. |
| DB restore drops recent transactions | Snapshot T1 predates writes T1–T4. | Backup timestamps and change logs. | Assess RPO, reconcile, restore only with approval. |
| `restart: unless-stopped` doesn't fix unhealthy | Process hasn't exited; restart policy ignores health status. | Container state and health status. | Use alerts, controller, or runbook; never rely on restart policy for rollback. |
| Disk full on build/pull | Host/VM/docker-root disk filled by images/layers. | `docker system df -v`, host disk usage, build logs. | Prune approved artifacts or expand disk; never prune DB named volumes. |
| CI stays green despite failing tests | Used `|| true` or omitted `pipefail`. | CI script and exit codes. | Propagate native exit codes; verify failure cause in negative tests. |
| Cleanup command wiped DB | `down -v`/`volume prune --all` on wrong context/project. | Run logs, Docker context, backups. | Halt further cleanup, enter incident recovery; never wipe more to "reset." |

## 16. Practical Decision-Making Scenarios

### 16.1. Case A — Healthy Yet Wrong Image

**Context:** Pipeline updated `APP_TAG=v2` and ran `docker compose restart app`. Container reports healthy, yet `GET /version` still returns `v1`.

**Diagnosis:** `restart` does not apply a new image. `config --images` shows desired v2 while runtime still runs v1.

**Action:** verify v2 image availability, preserve backup, run `up -d --no-deps app` with correct env; verify `.Config.Image`/image ID and HTTP version instead of passing on health alone.

### 16.2. Case B — Data Vanishes Because of a New Project Name

**Context:** Operator ran `docker compose -p release-v2 up -d` instead of the existing project. App creates a fresh SQLite DB in another named volume; `GET /notes/note-001` returns 404.

**Diagnosis:** a new project-scoped volume was created; the old volume likely still exists.

**Action:** halt test writes, inspect Docker context/project, `docker volume ls`, and mounts before touching any DB. Restore the right project name or migrate properly; never `down -v` or declare data loss before checking existing volumes.

### 16.3. Case C — v2 Image Running, Proxy Still Returns 502

**Context:** App v2 is healthy, yet Nginx still dials the removed v1 container IP.

**Diagnosis:** the service DNS name is stable while the container IP changed; static Nginx config may cache the initial IP.

**Action:** check Nginx logs, resolver, network, and upstream config; use dynamic DNS/service discovery or controlled proxy reload as needed. **Never publish the app port publicly** to work around internal DNS issues.

### 16.4. Case D — Data Loss After a "Rollback" That Restored a Snapshot

**Context:** V2 wrote 500 valid records after the pre-deploy backup; the operator restored the pre-deploy snapshot to roll back.

**Diagnosis:** Restoring the DB rewinds state to the backup point (RPO), losing those 500 writes and mismatching external side effects.

**Action:** evaluate schema-compatible image-only rollback or forward fix first; DB restore requires data owner approval, writer quiescing, current DB backup, and a reconciliation plan.

### 16.5. Case E — Image Rollback Fails Because Schema Changed

**Context:** V2 dropped or renamed a column needed by v1; the v1 process starts, yet DB-reading endpoints return 500.

**Diagnosis:** Old code is incompatible with the current database layout. The named volume survived intact, while the logical schema shifted.

**Action:** Do not repeatedly retag or prune volumes. Let the migration owner decide on a forward patch, compatibility shim, proven schema rollback, or maintenance-window restore.

### 16.6. Case F — Backup File Left Only Inside Old Container

**Context:** App v1 created `/tmp/notes-backup.db` via the SQLite API without copying it to the host. After upgrading, the v1 container was removed.

**Diagnosis:** `/tmp` lived in the old container's writable layer, not a named volume or external backup store. The snapshot is likely gone even though the DB volume survived.

**Action:** Design backups to move snapshots to independent storage **before recreation**, and verify restore. Never count an in-container file as a disaster-recovery backup.

### 16.7. Case G — Parallel CI Jobs Sharing Image Tag and Project

**Context:** Two jobs simultaneously build `compose-rollout-lab/app:v2` and start project `compose-rollout-lab` on host port 18080.

**Diagnosis:** Races on image tags, containers, ports, and volumes cause nondeterministic failures or data corruption.

**Action:** Assign per-job project names and image artifacts, separate host ports or run network-only smoke tests, and use isolated daemons/runners when needed; never global-prune to "clean up" after a sibling job.

### 16.8. Case H — Unhealthy Missed Due to Wrong Gate

**Context:** Pipeline checks only `docker compose ps` for `Up`, ignoring `(unhealthy)`.

**Diagnosis:** A running process does not mean readiness, especially when `/healthz` returns 503.

**Action:** Enforce health status, end-to-end HTTP checks, and data checks with clear deadlines and propagated exit codes. Roll back conditionally based on root cause and data compatibility.

## 17. Ending the Lab and Controlled Resource Cleanup

### 17.1. Keeping the Named Volume for Continued Practice

After rolling back to v1 and verifying notes, if you want to stop containers while **preserving all data**:

```bash
docker compose --env-file deploy.env down
```

By default, `down` stops and removes project containers and networks while **preserving named volumes**. When started again with `APP_TAG=v1`:

```bash
docker compose --env-file deploy.env up -d

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-003
```

The v2 note should still be readable from v1 if Docker context, project, and volume stay unchanged. This provides an additional persistence check. When moving to another project, remember to stop the lab if you need host port 18080 free.

### 17.2. Deleting Lab Data Only When Truly Desired

Once finished, **solely on the disposable lab Docker daemon/project**, when nobody else uses the named volume and losing all notes is intentional:

```bash
# DESTRUCTIVE OPTION.
# Never run in production, data-bearing staging, or shared hosts.
docker compose --env-file deploy.env down -v
```

This can delete `notes_data`, removing all notes. `./backups/notes-backup.db` is a host file created via `docker compose cp` and is normally **not deleted by `down -v`**, though workspace cleanup, CI runners, or users can still remove it separately. That is why real backups belong in off-host storage with independent retention, not merely inside a working tree directory.

### 17.3. Managing Images After the Lab

You may leave the three images `compose-rollout-lab/app:v1`, `:v2`, and `:broken` to repeat the lesson. If you need to reclaim space:

1. Check `docker ps -a` and `docker compose images` to confirm no other containers reference them.
2. Confirm they belong solely to the lab and are not rollback artifacts for another project.
3. If permitted, remove **only verified image tags/IDs** rather than running `docker image prune -a` indiscriminately on a shared daemon.
4. Check `docker system df -v` before and after if needed, keeping shared image layers in mind.

Never use `docker system prune -a --volumes` to clean up one lab; it impacts resources **across the entire daemon** and can destroy data or recovery artifacts belonging to other projects.

### 17.4. Retaining or Deleting Backups per Policy

The lab's `./backups/notes-backup.db` holds synthetic data only. In real systems, database backups may contain PII, secrets, or proprietary data:

- Never commit them to Git or upload them to public artifacts.
- Never paste raw paths or passwords into reports.
- Enforce encryption, access control, expiration, and auditing.
- Verify restores before expiring older backups.
- Delete per retention policy and legal requirements, not merely `rm -rf` or deleting a working tree.

## 18. Self-Assessment Exercises and Answers

### Question 1 — Why isn't changing the tag a deployment?

You edit `deploy.env` from v1 to v2 and confirm `docker compose config --images` shows v2, yet `GET /version` still returns v1.

**Answer:** `config` shows the **desired model**, not that the running container changed. Check the runtime image ID/tag and run `docker compose up -d app` to reconcile the new image; `restart` does not apply an image diff.

### Question 2 — How do image tags and image IDs differ?

Running `docker image inspect` twice on the same `app:v2` tag returns a different image ID after a rebuild.

**Answer:** A tag is a mutable reference name; the image ID/digest uniquely identifies a specific artifact. Production requires release digests/provenance and immutable tagging policies so rollbacks deploy the exact tested artifact.

### Question 3 — Why use a named volume instead of the writable layer?

Image v1 writes notes to `/data/notes.db`, and Compose mounts `notes_data:/data`.

**Answer:** A named volume sits outside the container's writable layer; replacing the v1 container with v2 preserves data when volume, project, and context match. Writing outside mounts risks losing files during container recreation.

### Question 4 — Which command can erase the SQLite DB?

Choose between `docker compose down` and `docker compose down -v`.

**Answer:** `down` preserves named volumes by default; `down -v` **can delete** the `notes_data` named volume and the DB. Never pass `-v` during rollbacks or data-preserving maintenance.

### Question 5 — Pre-upgrade note vanishes after upgrading

V2 reports healthy, yet `GET /notes/note-001` returns 404.

**Answer:** Do not declare the upgrade successful. Check Docker context/project, volume name, `/data` mount target, app write path, DB contents, and backups. The old volume may still exist while the app mounted a new empty one.

### Question 6 — v2 data after rolling back to v1

V2 created `note-003`. Rollback to v1 succeeded and the schema did not change. Should `note-003` still exist?

**Answer:** Yes. Image rollback preserves the named volume, so post-upgrade writes remain in the current DB. If the note vanishes, investigate unintended restores, volume changes, or destructive code logic.

### Question 7 — What does restoring the v1 snapshot lose?

Backup taken at T1, v2 wrote `note-003` at T3, then snapshot T1 is restored.

**Answer:** Snapshot T1 lacks `note-003`; restoring can lose data written during T1–T3. That is an RPO impact completely different from an image rollback.

### Question 8 — Healthcheck reports 503 while app container is Up

With the `broken` image, `docker compose ps` shows running/unhealthy.

**Answer:** A running container process does not guarantee readiness. Failing healthchecks and HTTP 503 on `/healthz` form a no-go signal; remediate by rolling back to a known-good image rather than relying on restart policies.

### Question 9 — Does `restart: unless-stopped` roll back automatically?

**Answer:** No. Restart policies trigger on process exit/restart conditions; they do not switch image tags from v2 to v1, restore DBs, or fix unhealthy states while the process keeps running.

### Question 10 — Can `docker cp` on a live SQLite file serve as a safe backup?

**Answer:** Not by default. An actively written file can be inconsistent or depend on WAL/journal files. The lab uses SQLite `Connection.backup()`, copies the snapshot out of the container, and verifies integrity and read-back.

### Question 11 — Why isn't a backup inside `/tmp` sufficient?

**Answer:** `/tmp/notes-backup.db` lives in the container writable layer unless mounted separately. Container recreation can erase it; copy backups to independent storage before updating.

### Question 12 — Nginx returns 502 after app recreation

App v2 is healthy, yet Nginx logs show the old upstream IP.

**Answer:** Container IPs can change; some Nginx configs resolve upstream hostnames only at startup. Use a DNS resolver/dynamic upstream or a controlled proxy reload, and verify traffic after recreation. Never publish the app port publicly to work around internal DNS.

### Question 13 — V2 introduces a breaking schema change

V2 drops the `message` column required by v1.

**Answer:** Switching the image back to v1 does not restore the schema. Use expand/contract migrations, backward compatibility, forward fixes, or an approved DB restore; never roll back blindly.

### Question 14 — Should destructive migrations run on every app startup?

**Answer:** No. Recreates, restarts, and scaling can make multiple instances run migrations concurrently, causing races, locks, or data loss. Use controlled migration jobs, versioning, backups, and explicit sequencing.

### Question 15 — Why does `APP_TAG` in the host shell matter?

`deploy.env` sets `APP_TAG=v2`, yet effective config still shows `v1`.

**Answer:** Host shell environment variables can take higher precedence than env files during Compose interpolation. Inspect `config --images`/`config --environment` carefully and unset unintended host variables before deploying.

### Question 16 — Should `pull_policy: always` be added to the lab to auto-fix missing images?

**Answer:** No, not when images are locally built under a synthetic repository name and a specific artifact is required. `pull_policy: never` fails fast when an image is missing. In production, align pull/build policies with trusted registries and digests rather than pulling unverified images just to make `up` succeed.

### Question 17 — Does `up --wait` prove data integrity?

**Answer:** No. It waits for running/healthy status per the declared healthcheck, which may be too shallow. You still need API read/write checks, DB integrity checks, and business validations.

### Question 18 — Why avoid `--force-recreate` every time?

**Answer:** Forced recreation can cause downtime, change container IPs, and wipe the writable layer without building or pulling new images. Use it only for specific lifecycle requirements and verify postconditions.

### Question 19 — Why retain the v1 image after deploying v2?

**Answer:** If v2 fails, v1 is the fallback. If the previous image/tag/digest is pruned locally or deleted from the registry, rollback may fail or pull a different artifact. Retain artifacts across the rollback window.

### Question 20 — CI reports green even though `broken` is unhealthy

The pipeline only checked that `docker compose up -d` exited 0.

**Answer:** `up -d` exiting 0 does not prove health. Use `--wait` where supported, HTTP/health checks, and exit-code propagation; negative drills must verify the exact failure cause.

### Question 21 — Project name changes during an upgrade

V1 used project `compose-rollout-lab`, while v2 used `-p compose-rollout-lab-new`.

**Answer:** Project-scoped named volumes change names, giving the app a fresh empty DB. Preserve project identity or migrate intentionally; never assume the old DB was deleted before inspecting existing volumes.

### Question 22 — App is healthy yet proxy requests fail

App v2 `/healthz` returns 200 internally, while `curl http://127.0.0.1:18080/notes/note-001` returns 502.

**Answer:** App health differs from the end-to-end proxy path. Inspect Nginx logs/DNS resolver, network attachments, listeners/ports, and client requests instead of checking app health alone.

### Question 23 — When is image rollback unsafe?

**Answer:** When DB schema/data, queue formats, cache/session formats, or external side effects changed in ways the older app cannot handle. Use a forward-fix, migration plan, or RPO-approved restore instead.

### Question 24 — Why not scale multiple app instances against one SQLite file in the lab?

**Answer:** SQLite has specific file-locking and filesystem semantics; multiple writers/containers sharing one volume introduce contention and storage-driver caveats, and the lab is not built for concurrent writers. For multi-service production workloads, select an appropriate DB, replication, and transaction architecture.

### Question 25 — Is the lab production-secure?

Compose only publishes `127.0.0.1:18080` and the API lacks TLS and auth.

**Answer:** No. Loopback binding limits local exposure; it does not replace TLS, authentication, authorization, rate limiting, secrets management, security reviews, and remote host controls. Never expose the lab API publicly.

### Question 26 — Is an integrity-verified backup enough for DR?

**Answer:** No. You also need off-host copies and retention, encryption, tested restores, app-level consistency verification, and documented RTO/RPO procedures tailored to the real DB engine.

## 19. Checklists and Acceptance Rubric

### 19.1. Pre-Switch Checklist

- [ ] Docker context/daemon and project name verified.
- [ ] Compose files, profiles, `--env-file`, and Compose version verified.
- [ ] Target image tag built/pulled; image ID/digest/provenance recorded.
- [ ] Fallback image present and never retagged/overwritten.
- [ ] Real data lives in named volume `notes_data` mounted at `/data`.
- [ ] Baseline app healthy, version verified, reference notes readable.
- [ ] Online backup snapshot copied out of the container.
- [ ] Snapshot passed `integrity_check` and actual data read-back.
- [ ] No compatibility-breaking DB migrations in the lab.
- [ ] Go/no-go criteria, maintenance window, and owner defined for real systems.
- [ ] No `down -v`, image prune, or volume prune during rollout.

### 19.2. Post-v2 Upgrade Checklist

- [ ] `docker compose config --images` outputs `app:v2`.
- [ ] Running `docker inspect .Config.Image`/image ID matches v2.
- [ ] App container is `healthy`.
- [ ] Proxy `127.0.0.1:18080` serves HTTP requests properly.
- [ ] `/version` returns `v2`; `/features/summary` returns 200.
- [ ] v1 notes remain readable and intact.
- [ ] Newly written v2 note reads back intact.
- [ ] SQLite `PRAGMA integrity_check` returns `ok`.
- [ ] Named volume name and mount target are unchanged.
- [ ] Logs show no repeated 5xx or connection errors outside the acceptable cutover window.

### 19.3. Rollback / Failure Drill Checklist

- [ ] `broken` image was genuinely running when the negative test began.
- [ ] Health gate rejected `broken` with clear evidence, unrelated to Docker daemon errors.
- [ ] Rollback `broken → v2` completed; app healthy and new note intact.
- [ ] Rollback `v2 → v1` completed; runtime image/version confirmed.
- [ ] `/features/summary` returns 404 again on v1.
- [ ] `note-001` (pre-upgrade) and `note-003` (post-upgrade) both remain.
- [ ] Snapshot T1 was not restored over the live volume in the lab.
- [ ] If anything goes wrong, halt test writes and inspect Docker context, project, and mounts before deleting anything.
- [ ] Commands, outputs, timestamps, health results, and DB results recorded.
- [ ] After the lab, `down` preserves data; `down -v` used only to intentionally wipe a verified disposable project.

### 19.4. 100-Point Self-Grading Rubric

| Category | Points | Minimum evidence |
| --- | ---: | --- |
| Preflight & image provenance | 15 | Docker context, config, accurate v1/v2 image IDs and tags. |
| v1 data baseline | 15 | Health/version v1, `note-001` written and read accurately, clear volume mount. |
| Consistent backup | 15 | SQLite online backup, host copy outside container, integrity/read-back verified. |
| Upgrade v1→v2 | 20 | Runtime image v2, health, feature summary, old and new notes intact. |
| Negative drill + revert to v2 | 10 | `broken` rejected by health gate, v2 healthy again. |
| Rollback v2→v1 | 20 | Runtime image v1, feature summary 404, v1/v2 notes intact, DB integrity ok. |
| Safety & documentation | 5 | Volume never deleted accidentally, evidence logged, image vs. DB restore clearly distinguished. |
| **Total** | **100** | **Complete only with verification evidence, not merely executed commands.** |

A submission is **incomplete** if post-rollback data evidence is missing, the named volume is deleted before verification, or commands like `curl -k`, `restart`, or `down -v` are used to hide failures instead of diagnosing root causes. For production, add organizational security, DBA, and change-approval criteria.

### 19.5. Operational Mindset Summary

```text
Build/pull verified v2 image
           |
           v
Preflight: context + project + model + artifacts
           |
           v
Backup + verify data baseline
           |
           v
Deploy v2 with Compose up
           |
           v
Gate: image? healthy? proxy? old data? new writes?
           |
        +--+--------------------------+
        |                             |
        v                             v
      PASS                           FAIL
        |                             |
        v                             v
  Retain v1 for rollback      Classify fault/schema/side effects
  Monitor & record             |
                              v
                     Backward compatible?
                          /         \
                         /           \
                        v             v
                       YES           NO/UNKNOWN
                        |             |
                        v             v
                    Image rollback   Incident/forward-fix/
                    keep live DB     data recovery approval
                        |
                        v
                    Verify old & new data
```

The goal is to **return the service to a verified state with intact data**, not merely make Docker stop reporting red indicators by any means necessary.

## 20. References

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — recreation, `--no-deps`, `--wait`, `--wait-timeout`, and lifecycle.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/) — limitations when images/configs change.
- [Docker Docs — docker compose images](https://docs.docker.com/reference/cli/docker/compose/images/) — inspecting images attached to Compose containers.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — effective model, image references, and interpolation.
- [Docker Docs — docker compose cp](https://docs.docker.com/reference/cli/docker/compose/cp/) — copying files between service containers and the host.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — named volume retention and `down -v` risks.
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/) — pulling images without recreating containers.
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/) — building services that declare `build`.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/) — `image`, `pull_policy`, `healthcheck`, `restart`, `stop_grace_period`, and `depends_on`.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — named volumes, lifecycle, and external volumes.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/) — data persistence outside the container writable layer.
- [Docker Docs — Control startup order](https://docs.docker.com/compose/how-tos/startup-order/) — `service_healthy` and startup dependency limits.
- [Docker Docs — networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — service DNS and container IP changes after recreation.
- [Docker Docs — Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — env sources/precedence, `.env`, and `--env-file`.
- [Docker Docs — Image tags and digests](https://docs.docker.com/dhi/core-concepts/digests/) — image identity and immutability.
- [Docker Docs — Pruning unused resources](https://docs.docker.com/engine/manage-resources/pruning/) — daemon-wide impact and cleanup risks.
- [SQLite — Backup API](https://www.sqlite.org/backup.html) — consistent SQLite snapshots on a live DB.
- [Python documentation — sqlite3 Connection.backup](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup) — backup API used in this lab.
- [SQLite — PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check) — database structural verification.
- [Nginx documentation — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_pass` and upstream requests.
- [Nginx documentation — resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver) — DNS resolution and cache validity.
- [PostgreSQL documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html) — procedures for production databases.
- [Redis documentation — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF and persistence trade-offs.
