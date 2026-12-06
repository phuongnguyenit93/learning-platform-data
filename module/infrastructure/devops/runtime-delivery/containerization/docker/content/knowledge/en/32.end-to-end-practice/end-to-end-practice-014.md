# Practicing Updates, Rollbacks, and Data Recovery

A Docker deployment is truly recoverable only once operations teams can prove they **deployed the exact intended image and configuration**, **can roll back to the previous application release**, and **can restore data when the data itself is damaged or lost**. These three capabilities are related yet distinct. `docker compose up -d` can recreate a container while preserving a named volume; rolling back an image does not automatically reverse a database migration; and possessing a backup file that has never been restore-tested does not prove recovery works.

This **End-to-End Practice** lab connects core skills across the Docker module (`DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`): Dockerfiles and multi-stage builds/image identity, Docker Engine/container lifecycle, Compose, networking, volumes, resource limits, healthchecks, CI/CD, supply-chain security, and troubleshooting. Learners run a **controlled rehearsal** on a lab Docker Engine using the Python standard library and SQLite, with explicit verification checkpoints before and after each action.

We build **two images with fixed tags throughout the lab**, `e2e-rehearsal:v1` and `e2e-rehearsal:v2`, deploy a small API on loopback, write records to a **named volume**, create dedicated backups using the **SQLite Online Backup API**, update v1 → v2, roll back to v1, and then intentionally delete a dummy record and restore from a verified backup. Every record modified in these examples is **synthetic lab data** — never run against a production database.

> **Mandatory safety guardrails:** Run strictly on an authorized lab Docker Engine/VM inside an isolated Compose project holding zero real data. Never use production databases, volumes, registries, or credentials. Never run `docker compose down -v`, `docker volume prune`, `docker system prune`, or bulk `docker rm -f`. The restore step **overwrites the lab database contents**, so execute it only after confirming the exact target volume and stopping writers; the sample code includes explicit guards against accidental invocation.

## 1. Learning Outcomes and Success Criteria

After this lab, learners will be able to:

1. Distinguish **image/config updates**, **application rollbacks**, and **data restores** by goal, risk, and prerequisites.
2. Package a stateful app into two release images (`v1`/`v2`), verifying image IDs, Compose models, and container image IDs before and after recreation.
3. Provision separate named volumes for **active data** and **backups**, verifying data survives container recreation.
4. Capture consistent SQLite backups via `sqlite3.Connection.backup()`, validate integrity, and **test an actual restore** rather than merely checking file existence.
5. Apply **expand-first, switch-code-second** migrations so both v1 and v2 read the schema cleanly during transition windows.
6. Use `docker compose up -d --no-build --pull never --wait` and `docker compose run --rm -T --no-deps` for their exact intended purposes.
7. Roll back an image v2 → v1 without wiping data volumes, verifying **newer records survive** even when code reverts to v1.
8. Rehearse a **recovery point**: restore a healthy snapshot after simulated accidental deletion while recognizing changes **after that snapshot** can be lost.
9. Calculate and explain **RPO/RTO**, enforce GO/NO-GO gates, plan backup retention, permissions, logging, and design real-world recovery drills.

### 1.1. Three Distinct Operations

| Operation | What changes? | Expected outcome | Cannot automatically fix |
| --- | --- | --- | --- |
| **Update** | Running image/config from v1 to v2 | API runs v2, existing data remains, health passes | Bad migrations, lost data, wrong secrets |
| **Rollback** | Code/config reverts to known release v1 | API runs v1 cleanly against active schema | Undoing DB migrations or recovering deleted rows |
| **Restore** | Resets database to a selected snapshot | DB state at that recovery point returns | Writes occurring after the snapshot without replay logs/replication |

**A rollback command is not a backup.** Nor is a backup executable as a rollback without compatible tooling, schema, and runtime images.

## 2. Lab Map, Data Boundaries, and Release Timeline

```mermaid
flowchart TD
    SRC["Dockerfile + app.py<br/>Python stdlib"] --> B1["Image v1: e2e-rehearsal:v1"]
    SRC --> B2["Image v2: e2e-rehearsal:v2"]
    CFG["compose.yaml + lab.env<br/>APP_IMAGE"] --> API["API service<br/>127.0.0.1:18087"]
    B1 --> API
    B2 --> API
    API --> DB["Named volume: app-data<br/>/data/items.sqlite3"]
    OPS["One-off ops service<br/>init/add/list/migrate/backup/restore"] --> DB
    OPS --> BACKUP["Named volume: backup-data<br/>/backup/*.sqlite3"]
    DB -. "SQLite backup() snapshot" .-> BACKUP
    BACKUP -. "Intentional restore<br/>once API is stopped" .-> DB
```

`app-data` and `backup-data` are **logical volume keys inside the Compose project**. Docker prefixes the real volume names with the **project name** (e.g., `e2e-dr14_app-data`) so both stay separate. Because both reside on **one lab Docker Engine**, this exercise demonstrates logical recovery rather than **host/disk-loss disaster recovery** — production requires off-failure-domain copies, immutable offsite retention, regular restore drills, and encryption.

### 2.1. Rehearsal Timeline

```mermaid
flowchart LR
    A["T0: build image v1/v2"] --> B["T1: start v1<br/>schema 1, item alpha"]
    B --> C["T2: pre-migration backup<br/>snapshot B0"]
    C --> D["T3: ADD COLUMN note<br/>schema 2, still on v1"]
    D --> E["T4: deploy v2<br/>add item beta"]
    E --> F["T5: roll back image v1<br/>new data & schema remain"]
    F --> G["T6: good backup B1<br/>2 items, schema 2"]
    G --> H["T7: delete alpha + add gamma<br/>simulated incident"]
    H --> I["T8: stop API + restore B1<br/>alpha and beta return, gamma lost"]
```

| Milestone | API image | Schema | Expected items | Evidence |
| --- | --- | --- | --- | --- |
| T1 | v1 | 1 | `alpha` | `/version`, `ops list` |
| T2 | v1 | 1 | `alpha` | B0 passes integrity `ok` |
| T3 | v1 | 2 | `alpha` | Additive migration, v1 stays healthy |
| T4 | v2 | 2 | `alpha, beta` | Container image ID v2, v2 healthy |
| T5 | v1 | 2 | `alpha, beta` | Code rolled back, schema **stays 2** |
| T6 | v1 | 2 | `alpha, beta` | B1 holds 2 rows |
| T7 | v1 | 2 | `beta, gamma` | Guarded dummy deletion |
| T8 | v1 | 2 | `alpha, beta` | B1 restored; post-B1 `gamma` gone |

These values assume **executing cleanly in sequence on a fresh project**. If stale volumes exist or someone else owns that project name, stop instead of wiping resources to force counts to match; pick a clean namespace after verifying ownership.

## 3. Preflight: Verify Docker Context and Prevent Colliding With Other Data

### 3.1. Starting Requirements

The lab requires Docker Engine with Linux containers, Docker Compose v2, registry access to pull `python:3.13-slim` (or an approved internal mirror), a Bash shell on Linux/macOS/WSL, and permissions to manage images/containers/volumes on a **dedicated lab host**. Neither Swarm, Kubernetes, registry write tokens, nor cloud services are needed.

```bash
# READ-ONLY: confirm target Docker Engine.
docker context show
docker version
docker compose version
docker info --format 'Server={{.ServerVersion}} OS={{.OSType}}'

# Confirm project name is free.
docker compose ls -a
docker volume ls --filter label=com.docker.compose.project=e2e-dr14
```

If project `e2e-dr14` or volumes under it already exist with unknown ownership, **stop**, pick a different project name, and substitute it **consistently** everywhere. Remember that a remote Docker context creates/deletes volumes on the **remote daemon host**, not your laptop.

### 3.2. Guard Data Before Any Write Step

Set explicit preconditions per stage:

- **Before update:** backup B0 exists and verified cleanly, image v1 stays available, migration tested.
- **Before rollback:** image v1 exists, v1 tolerates the current schema, zero destructive migrations ran.
- **Before simulated deletion:** B1 verified cleanly, all rows are synthetic lab items, exact project is `e2e-dr14`.
- **Before restore:** API stopped, target path and snapshot B1 verified, only `ops` runner writes to DB.
- **After restore:** verify `PRAGMA integrity_check`, row counts, exact item names, API health, and release image ID.

**None of these checks collapse into "container reports healthy."** A healthy service can point at the wrong database or restore an unintended recovery point.

## 4. Create Lab Files: Python Stdlib and Two Release Images

Create a clean folder such as `docker-e2e-dr14-lab/` containing strictly these four files created by **learners for practice** (not checked into the learning-platform repo):

```text
docker-e2e-dr14-lab/
├── Dockerfile
├── app.py
├── compose.yaml
└── lab.env
```

Keep real databases, secret `.env` files, and SSH keys out of the build context. Run every subsequent command from inside this lab folder.

### 4.1. Application Design

The app manages an `items` table starting with schema v1:

```sql
CREATE TABLE items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL
);
```

Release `v2` adds column `note`:

```sql
ALTER TABLE items ADD COLUMN note TEXT NOT NULL DEFAULT '';
```

This is an **additive** migration: v1 code reading only `id, name` keeps working smoothly once `note` is added. v2 code requires `note` to exist before reporting ready. Having a default value on existing rows allows rolling back to v1 without dropping the column.

### 4.2. `app.py` — SQLite Logic, Backup/Restore, and HTTP Health

Complete source:

```python
import json
import os
import sqlite3
import sys
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


DB = Path("/data/items.sqlite3")
RELEASE = Path("/app/version.txt").read_text(encoding="utf-8").strip()


def connect(path=DB, readonly=False):
    if readonly:
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
    return sqlite3.connect(str(path), timeout=10)


def columns(db):
    return {row[1] for row in db.execute("PRAGMA table_info(items)")}


def schema(db):
    return 2 if "note" in columns(db) else 1


def init_db():
    with closing(connect()) as db:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS items ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "name TEXT NOT NULL)"
            )
    print("INIT_OK")


def migrate_v2():
    init_db()
    with closing(connect()) as db:
        if "note" not in columns(db):
            with db:
                db.execute(
                    "ALTER TABLE items "
                    "ADD COLUMN note TEXT NOT NULL DEFAULT ''"
                )
    print("MIGRATION_OK schema=2")


def add_item(name, note=""):
    if not name.strip():
        raise ValueError("name must not be empty")
    init_db()
    with closing(connect()) as db:
        if RELEASE == "v2":
            if "note" not in columns(db):
                raise RuntimeError("v2 requires schema 2; run migrate-v2")
            sql, params = (
                "INSERT INTO items(name, note) VALUES (?, ?)",
                (name, note),
            )
        else:
            if note:
                raise ValueError("v1 accepts only name")
            sql, params = "INSERT INTO items(name) VALUES (?)", (name,)
        with db:
            cursor = db.execute(sql, params)
            item_id = cursor.lastrowid
    print(f"INSERT_OK id={item_id}")


def list_items():
    init_db()
    with closing(connect()) as db:
        if RELEASE == "v2":
            if "note" not in columns(db):
                raise RuntimeError("v2 requires schema 2")
            rows = db.execute(
                "SELECT id, name, note FROM items ORDER BY id"
            ).fetchall()
            items = [
                {"id": rid, "name": name, "note": note}
                for rid, name, note in rows
            ]
        else:
            rows = db.execute(
                "SELECT id, name FROM items ORDER BY id"
            ).fetchall()
            items = [
                {"id": rid, "name": name} for rid, name in rows
            ]
        info = {"release": RELEASE, "schema": schema(db), "items": items}
    print(json.dumps(info, ensure_ascii=False))


def print_schema():
    init_db()
    with closing(connect()) as db:
        count = db.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        print(f"schema={schema(db)} count={count}")


def check_backup(path):
    with closing(connect(path, readonly=True)) as db:
        result = db.execute("PRAGMA integrity_check").fetchone()[0]
        count = db.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        print(
            f"BACKUP_CHECK integrity={result} "
            f"schema={schema(db)} count={count}"
        )
        if result != "ok":
            raise RuntimeError("backup integrity check failed")


def backup(path):
    target_path = Path(path)
    if target_path.exists():
        raise FileExistsError(f"refuse to overwrite: {target_path}")
    if not DB.is_file():
        raise FileNotFoundError(f"database not found: {DB}")
    with closing(connect(readonly=True)) as source:
        with closing(connect(target_path)) as target:
            source.backup(target)
    check_backup(target_path)
    print(f"BACKUP_OK path={target_path}")


def restore(path):
    if os.getenv("LAB_RESTORE_ALLOWED") != "YES":
        raise PermissionError("set LAB_RESTORE_ALLOWED=YES in lab only")
    # Caller must stop API writers before this operation.
    check_backup(path)
    with closing(connect(path, readonly=True)) as source:
        with closing(connect()) as target:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("restored database integrity check failed")
    print(f"RESTORE_OK snapshot={path}")


def delete_demo(item_id):
    if os.getenv("LAB_DELETE_ALLOWED") != "YES":
        raise PermissionError("set LAB_DELETE_ALLOWED=YES in lab only")
    with closing(connect()) as db:
        with db:
            changed = db.execute(
                "DELETE FROM items WHERE id=?", (int(item_id),)
            ).rowcount
    print(f"DELETE_DEMO_OK rows={changed}")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/health", "/version"):
            self.send_error(404, "not found")
            return
        try:
            with closing(connect()) as db:
                count = db.execute(
                    "SELECT COUNT(*) FROM items"
                ).fetchone()[0]
                current_schema = schema(db)
            if RELEASE == "v2" and current_schema < 2:
                raise RuntimeError("migration required")
            code = 200
            body = {
                "ok": True, "release": RELEASE,
                "schema": current_schema, "items": count,
            }
        except (sqlite3.Error, RuntimeError) as exc:
            code = 503
            body = {"ok": False, "error": type(exc).__name__}
        data = (json.dumps(body) + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: app.py <command> [args...]")
    command, *args = sys.argv[1:]
    if command == "init":
        init_db()
    elif command == "migrate-v2":
        migrate_v2()
    elif command == "add":
        if not args:
            raise SystemExit("add requires name [note]")
        add_item(args[0], args[1] if len(args) > 1 else "")
    elif command == "list":
        list_items()
    elif command == "schema":
        print_schema()
    elif command == "backup":
        if len(args) != 1:
            raise SystemExit("backup requires snapshot path")
        backup(args[0])
    elif command == "check-backup":
        if len(args) != 1:
            raise SystemExit("check-backup requires snapshot path")
        check_backup(args[0])
    elif command == "restore":
        if len(args) != 1:
            raise SystemExit("restore requires snapshot path")
        restore(args[0])
    elif command == "delete-demo":
        if len(args) != 1:
            raise SystemExit("delete-demo requires item id")
        delete_demo(args[0])
    elif command == "serve":
        init_db()
        ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
    else:
        raise SystemExit(f"unknown command: {command}")


if __name__ == "__main__":
    main()
```

**Verification points built into the code:**

- `RELEASE` is read from `/app/version.txt` **baked at build time**, not an environment variable someone could tweak to impersonate v2.
- `init_db()` uses `CREATE TABLE IF NOT EXISTS`, preserving rows across API restarts.
- `migrate_v2()` adds `note` only if absent, keeping re-runs idempotent.
- v1 reads strictly `id/name`, supporting both schema 1 and schema 2; v2 enforces schema 2.
- `backup()` uses SQLite `Connection.backup()` **instead of blindly copying a live database file**, then verifies `PRAGMA integrity_check` and row count.
- `restore()` **overwrites the target database from the snapshot**. `LAB_RESTORE_ALLOWED=YES` acts as an accidental-run safeguard, **not a security boundary** — API writers must still be stopped externally.
- `delete-demo` deletes only synthetic lab data under its own guard flag; never carry this subcommand into production code.
- `/health` verifies SQLite readability and schema compatibility, returning 503 if unmet; real apps must also monitor dependencies, latency, and business invariants.

**Limitations:** This lab models one SQLite file, one API instance, and zero concurrent production write load. PostgreSQL, MySQL, distributed DBs, multi-node storage, and message brokers require dedicated tools, snapshots, and transaction-log recovery; never blindly reuse SQLite restore logic across them.

## 5. Dockerfile and Compose: Separating Image From Data and Backups

### 5.1. `Dockerfile` — Build Two Release Tags From One Source

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

ARG APP_RELEASE=v1
WORKDIR /app
COPY app.py /app/app.py

# Bake version into the image rather than spoofing it via runtime env.
RUN case "$APP_RELEASE" in v1|v2) ;; *) exit 1 ;; esac \
    && printf '%s\n' "$APP_RELEASE" > /app/version.txt \
    && mkdir -p /data /backup \
    && printf 'lab-volume-init\n' > /data/.volume-init \
    && printf 'lab-volume-init\n' > /backup/.volume-init \
    && chown -R 10001:10001 /app /data /backup

LABEL edu.example.module="docker-e2e-dr14"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/app.py", "serve"]
```

Deliberate choices:

- `APP_RELEASE` is a **build argument** written into `/app/version.txt`, giving v1 and v2 distinct image IDs rather than faking versions via runtime env. Keeping both release branches inside one self-contained `app.py` keeps lab setup compact; in real projects v1 and v2 come from distinct commits tested for compatibility.
- `/data` and `/backup` are **mount points** holding no baked runtime databases or backups.
- `.volume-init` ensures newly provisioned empty local volumes copy initial UID 10001 ownership on first mount under Docker's local volume driver semantics; with custom storage drivers, always **verify write permissions empirically**.
- Runs non-root with zero secrets and without publishing host ports from `EXPOSE 8080`.
- `python:3.13-slim` is used as a convenience tag, **not a pinned digest**; production must pin digests, test, and scan under supply-chain policy.

**Neither image v1 nor image v2 contains live runtime database state.** Keeping data on volumes is what makes recreating app containers lossless.

### 5.2. `compose.yaml` — API Service + One-Off `ops` Tooling

```yaml
services:
  api:
    image: "${APP_IMAGE:?Set APP_IMAGE in lab.env}"
    ports:
      - "127.0.0.1:18087:8080"
    volumes:
      - app-data:/data
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: 256m
    stop_grace_period: 10s
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).close()"
      interval: 3s
      timeout: 3s
      retries: 12
      start_period: 5s

  ops:
    image: "${APP_IMAGE:?Set APP_IMAGE in lab.env}"
    profiles: ["ops"]
    entrypoint: ["python", "/app/app.py"]
    network_mode: "none"
    volumes:
      - app-data:/data
      - backup-data:/backup
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: 256m

volumes:
  app-data:
  backup-data:
```

**Distinct roles for the two services:**

- `api` is the long-running HTTP service mounting **only `app-data`**, never `backup-data`, isolating runtime code away from snapshots.
- `ops` runs one-off administrative tasks and exits; it mounts **both data and backup volumes** to initialize, migrate, back up, and restore. Because its access is broader, **invoke `ops` strictly at controlled steps**.
- `profiles: ["ops"]` keeps `ops` from auto-launching during `docker compose up`, while targeting `docker compose run ... ops ...` launches it explicitly.
- `network_mode: none` blocks outbound network calls from `ops`. That suits local SQLite cleanly, though **remote backups** uploading to object storage require controlled networking and transport credentials in production.
- `read_only` locks container rootfs read-only while mounts at `/data` and `/backup` plus `tmpfs` `/tmp` remain writable.
- `ports: ["127.0.0.1:18087:8080"]` publishes solely to the lab host's loopback interface.
- Memory and PID limits are tuned strictly for this **tiny lab**, never copied verbatim onto production apps.

### 5.3. `lab.env` — Selecting the Release Image for Both `api` and `ops`

```dotenv
APP_IMAGE=e2e-rehearsal:v1
```

Never put credentials here. `--env-file lab.env` interpolates `APP_IMAGE` into the Compose model rather than serving as a secret store. When switching releases, edit **only the `APP_IMAGE` line** as instructed and validate with `config` before running `up`.

### 5.4. Command Convention to Prevent Targeting the Wrong Project

Every example explicitly uses the same project flags:

```text
docker compose --env-file lab.env -p e2e-dr14 <subcommand...>
```

Writing commands out completely avoids hidden shell aliases. **Fixed project names work only on a dedicated lab Engine**; shared CI runners should use unique job/build-scoped project names. If you changed `-p` to avoid colliding with another owner, replace it consistently across every command.

## 6. Build and Verify Both Release Images

Inside the lab directory containing `Dockerfile` and `app.py`:

```bash
docker build --progress=plain \
  --build-arg APP_RELEASE=v1 \
  -t e2e-rehearsal:v1 .

docker build --progress=plain \
  --build-arg APP_RELEASE=v2 \
  -t e2e-rehearsal:v2 .

docker image ls e2e-rehearsal
docker image inspect e2e-rehearsal:v1 \
  --format 'v1_id={{.Id}} user={{.Config.User}}'
docker image inspect e2e-rehearsal:v2 \
  --format 'v2_id={{.Id}} user={{.Config.User}}'
```

On a standard Docker Engine from identical sources, both images share most **read-only layers**, yet distinct `version.txt` contents yield different final image IDs. Stop if either build fails — **never deploy stale tags left over from an earlier run**.

### 6.1. Read Version Files Directly From Each Image

```bash
docker run --rm --network none --entrypoint cat \
  e2e-rehearsal:v1 /app/version.txt

docker run --rm --network none --entrypoint cat \
  e2e-rehearsal:v2 /app/version.txt
```

Expect `v1` and `v2` respectively. Ephemeral `docker run --rm` containers vanish upon exiting without starting the API or touching volumes.

### 6.2. Validate the Compose Model Before Creating Data

```bash
docker compose --env-file lab.env -p e2e-dr14 config --quiet
docker compose --env-file lab.env -p e2e-dr14 config --images
docker compose --env-file lab.env -p e2e-dr14 config --services
```

Outputs must align: `APP_IMAGE=e2e-rehearsal:v1`, both `api`/`ops` using v1, named volumes `app-data`/`backup-data`, loopback port, and healthcheck matching YAML. `config --quiet` parses the model only — **it neither checks image existence, DB backups, nor app health**.

### 6.3. Real Releases Must Use Digests

Our local `v1`/`v2` tags stay fixed on your machine during this exercise. In real CI/CD and registries, mutable tags drift across pushes. Production workflows require:

```text
Trusted CI builds/tests image
       ↓
Push image → capture registry manifest/index digest
       ↓
Verify signature/provenance, SBOM, security scan, target platform
       ↓
Deploy image: registry.example.invalid/team/api@sha256:<APPROVED_DIGEST>
       ↓
Record running container image ID + release config revision
```

**Local image IDs, registry manifest digests, and OCI index digests live at different layers.** Never assert `docker inspect CONTAINER .Image` equals a registry index digest directly; track release records mapping all three cleanly.

## 7. Milestone T1: Create Schema v1 and the First Item

### 7.1. Confirm No Stale Volumes Exist for This Project

```bash
docker volume ls --filter label=com.docker.compose.project=e2e-dr14
docker compose --env-file lab.env -p e2e-dr14 ps -a
```

A clean project starts with zero volumes or containers. If unknown volumes remain from prior tests, **do not overwrite them** — rehearsals start from verified dummy state rather than wiping data to fake clean row counts.

### 7.2. Initialize the Database With a One-Off `ops` Container

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops init

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops schema
```

Expected:

```text
INIT_OK
schema=1 count=0
```

On the first `ops` run, Docker creates both project **named volumes** and mounts them to `/data` and `/backup`. Empty local volumes copy `.volume-init` ownership from the image per Docker's local driver semantics so UID 10001 can write cleanly. On any `PermissionError`, stop and check owner/driver rather than using `chmod -R 777` or `--privileged`.

`run --rm` deletes the **ephemeral `ops` container** when done while leaving named volumes untouched. `-T` disables pseudo-TTY, `--no-deps` avoids launching sibling dependencies, and `--pull never` guarantees using our exact local images.

### 7.3. Insert the First Item and Launch API v1

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops add alpha

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list

docker compose --env-file lab.env -p e2e-dr14 \
  up -d --no-build --pull never --wait --wait-timeout 90 api

docker compose --env-file lab.env -p e2e-dr14 ps
```

Expect `INSERT_OK id=1`, `schema=1` with item `alpha`, and API reporting healthy. Passing `--no-build --pull never` ensures `up` deploys our exact local v1 build without rebuilding or pulling remotely.

### 7.4. Verify HTTP Responses and Running Image Identity

```bash
curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/health

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version

CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format \
  'container={{.Id}} image_id={{.Image}} state={{.State.Status}}' \
  "$CID"
docker image inspect e2e-rehearsal:v1 --format '{{.Id}}'
```

Both endpoints return JSON showing `"ok": true`, `"release": "v1"`, `"schema": 1`, `"items": 1`. The container's `.Image` ID must match `e2e-rehearsal:v1`'s local ID on the same daemon. Remember `curl` calls the lab Docker host's loopback (on Docker Desktop or remote daemons, forwarding rules differ).

**Save T1 evidence:** Docker context, project name, `CID`, v1 image ID, `/health` and `/version` outputs, schema/count, and `docker compose ... logs api`. Note we still hold **zero proof of recoverability** until backup and restore are drilled.

## 8. Milestone T2: Back Up Before Changing the Schema

Before upgrading versions, create recovery point B0 on the **separate backup volume**:

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  backup /backup/before-v2.sqlite3

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  check-backup /backup/before-v2.sqlite3
```

Expected:

```text
BACKUP_CHECK integrity=ok schema=1 count=1
BACKUP_OK path=/backup/before-v2.sqlite3
BACKUP_CHECK integrity=ok schema=1 count=1
```

What was just verified:

- SQLite reads the source DB cleanly through its own connection and builds a **consistent snapshot** via `Connection.backup()`.
- The snapshot reopens, runs `PRAGMA integrity_check`, and counts rows — far stronger than running `ls -l /backup`.
- `backup()` **refuses to overwrite existing files**, keeping recovery point B0 safe if re-run accidentally.

**What remains unproven:** B0 hasn't been restore-tested yet, lacks an off-host copy, lacks encryption/retention policies, and fails alongside the primary DB if the single lab Engine disk dies — making it an educational snapshot, not complete production DR.

### 8.1. Why Never Copy a Live SQLite File With `docker cp`?

SQLite relies on transaction, rollback-journal, and WAL semantics. Running `docker cp` or `cp` against an **actively written** database risks tearing pages or omitting WAL/journal state. SQLite's Backup API produces a transaction-consistent snapshot safely. On PostgreSQL/MySQL/etc., always use vendor-sanctioned backup/WAL/snapshot mechanisms — **never assume "container is running" means copying files is safe**.

### 8.2. What If the Backup Fails?

Halt migration immediately. Inspect `ops backup` exit codes and stderr, `/backup` write permissions, host/volume free space, and DB lock state. If a partial snapshot file was written, **never mark it valid**. Only once fixed and re-captured under a fresh filename passing integrity/count checks may you proceed with updates.

## 9. Milestone T3: Backward-Compatible Migration Before Switching API Images

**Goal:** move schema 1 → 2 while API v1 keeps reading `id/name` cleanly — demonstrating **expand → dual-compatibility → switch code → contract later**.

### 9.1. Switch `APP_IMAGE` in `lab.env` to v2 Without Recreating API Yet

Edit **only** that line in `lab.env` to:

```dotenv
APP_IMAGE=e2e-rehearsal:v2
```

Verify the desired vs actual runtime state:

```bash
docker compose --env-file lab.env -p e2e-dr14 config --quiet
docker compose --env-file lab.env -p e2e-dr14 config --images

# READ-ONLY: live API still runs v1 until up recreates it.
CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format '{{.Image}}' "$CID"
docker image inspect e2e-rehearsal:v1 --format '{{.Id}}'
```

**Crucial distinction:** Editing `lab.env` and running `compose config` **does not recreate containers**. The desired spec now selects v2 while live runtime stays on v1 — always distinguish **intended config** from **live runtime state**.

### 9.2. Run v2 Migration Using One-Off `ops`

```bash
# API v1 remains running. Additive migration strictly on lab data.
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops migrate-v2

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops schema

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version
```

Expect `MIGRATION_OK schema=2` and `schema=2 count=1`. HTTP from the live API still reports `"release": "v1"` alongside `"schema": 2`. v1 keeps serving smoothly because adding `note` did not break the `id/name` contract.

**Idempotency check:** re-running `migrate-v2` detects the existing column and avoids failing or duplicating it — useful in scripts, yet never a substitute for real migration version tables, locking, and transactions.

### 9.3. Why Not Drop Old Columns Immediately?

Rolling back v2 → v1 demands **v1 can still read the post-migration schema**. If instead of `ADD COLUMN` you renamed or dropped columns v1 reads, rolling back the image starts v1 yet breaks SQL queries. Safe breaking changes require four phases:

1. **Expand:** add new columns/tables/interfaces while preserving compatibility with old code.
2. **Migrate:** backfill, dual-write, and verify data integrity.
3. **Switch:** deploy new code and keep the compatibility window open safely.
4. **Contract:** drop legacy columns only once rollback windows close under approval and backup protection.

**Skip the contract step in this lab** so we can prove safe rollback next.

## 10. Milestone T4: Update Application v1 → v2

### 10.1. Pre-Update Gate

Before letting Compose replace containers:

| Gate question | Required evidence |
| --- | --- |
| Does B0 exist and pass integrity? | `check-backup B0` = `ok`, schema 1, count 1 |
| Is active schema at 2? | `ops schema` |
| Is v1 healthy right now? | HTTP `/health` returns `ok=true` |
| Does image v2 exist from expected source? | `docker image inspect e2e-rehearsal:v2` |
| Does model change only image as planned? | `docker compose config --images`, mounts/ports reviewed |
| Are data and backup volumes intact? | `docker volume ls/inspect` scoped by project |
| Is rollback ready? | Image v1 intact, schema 2 compatible with v1 |

If any gate FAILS or stays unknown, **NO-GO**. Never "fix" failed gates with `down -v` or new volumes.

### 10.2. Reconcile the API Container to v2

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  up -d --no-build --pull never --wait --wait-timeout 90 api

docker compose --env-file lab.env -p e2e-dr14 ps
docker compose --env-file lab.env -p e2e-dr14 logs --tail 40 api

CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format \
  'container={{.Id}} image_id={{.Image}} status={{.State.Status}}' \
  "$CID"
docker image inspect e2e-rehearsal:v2 --format '{{.Id}}'
```

Docker Compose **recreates** containers whenever image or service specs change, while **preserving mounted named volumes**. The container ID and image ID transition from v1 to v2 while `/data/items.sqlite3` stays safe inside `app-data`.

`--wait` checks container running/healthy status, **not end-to-end business correctness**. Nor is single-host Compose `up` a zero-downtime rollout — brief connection drops occur during recreation unless backed by load-balanced canary/blue-green capacity.

### 10.3. Verify Existing Data and Write New Data With v2

```bash
curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops add beta note-for-beta

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Expect HTTP `"release":"v2"`, `"schema":2`, `alpha` preserved with `note=""`, and `beta` inserted with `note="note-for-beta"`. This proves **upgrading images never resets properly mounted databases**.

Illustrative output (on a clean project):

```json
{
  "release": "v2",
  "schema": 2,
  "items": [
    {"id": 1, "name": "alpha", "note": ""},
    {"id": 2, "name": "beta", "note": "note-for-beta"}
  ]
}
```

**Pause here to record T4 evidence:** container/image ID post-update, config revision, schema/count, and HTTP `/version`. Remember `docker compose restart api` never deploys a new image — it only restarts the existing container with its original image and config.

## 11. Milestone T5: Roll Back Code v2 → v1 Without Rolling Back the Database

Suppose v2 hits a business defect requiring reverting to image v1. Here we practice a **planned rollback** cleanly rather than breaking the container forcefully. Most critically, **v1 reads schema 2 cleanly** thanks to our additive migration.

### 11.1. Verify Rollback Preconditions

| Condition | Evidence |
| --- | --- |
| Image v1 still present | `docker image inspect e2e-rehearsal:v1` |
| DB on schema 2 | `ops schema` while `APP_IMAGE` is still v2 |
| v1 supports schema 2 | v1 queries `id/name` without needing `note` dropped |
| Named data volume intact | `docker inspect .Mounts`, Compose volumes |
| Backup B0 intact and valid | `ops check-backup /backup/before-v2.sqlite3` |
| Zero destructive migrations ran | Reviewed SQL `ADD COLUMN`; didn't drop/rename columns needed by v1 |

**Never blindly replicate this rollback on real apps if migrations dropped columns or wrote backward-incompatible data formats.** Those require compatibility releases, feature flags, fix-forward patches, or vetted data restores.

### 11.2. Re-Select Image v1 in `lab.env`

Change strictly one line:

```dotenv
APP_IMAGE=e2e-rehearsal:v1
```

Preflight:

```bash
docker compose --env-file lab.env -p e2e-dr14 config --quiet
docker compose --env-file lab.env -p e2e-dr14 config --images
docker image inspect e2e-rehearsal:v1 --format '{{.Id}}'
```

The goal is **re-targeting the previously built v1 artifact** without editing the DB, deleting volumes, or calling `docker image rm`.

### 11.3. Recreate API Under v1 Spec and Verify

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  up -d --no-build --pull never --wait --wait-timeout 90 api

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops schema

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list

CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format '{{.Image}}' "$CID"
docker image inspect e2e-rehearsal:v1 --format '{{.Id}}'
```

Expected:

- API reports `"release":"v1"`, and the container uses v1's exact image ID.
- `ops schema` still prints `schema=2 count=2`. **Database schema never reverts automatically to 1.**
- v1's `ops list` returns both `alpha` and `beta` (omitting `note` because v1 selects strictly `id/name`).
- Every row stays safely in `app-data`. Rolling back swapped only the **runtime image**, leaving B0 untouched.

### 11.4. Why Fast Image Rollbacks Can Still Break Things

Here `ADD COLUMN note ... DEFAULT ''` left `name` intact so v1 kept running. On real systems, rollbacks fail when releases:

1. Rename or drop columns old code still selects.
2. Persist new enums or formats old code cannot parse.
3. Encrypt or serialize payloads with keys/algorithms missing in older releases.
4. Tighten unique constraints or defaults incompatible with old writes.
5. Rewrite millions of rows irreparably without a reverse path.
6. Break API contracts with sibling microservices deployed asynchronously.

**Declaring "rollback succeeded" requires image identity, app health, API smoke tests, and data checks** — not merely `Up`.

## 12. Milestone T6: Capture Snapshot B1 Before Drilling Data Recovery

B0 predates migration, holding schema 1 and only `alpha`. To recover a known-good state **after updating and rolling back**, capture fresh snapshot B1.

### 12.1. Capture Snapshot B1 at Schema 2 With Both Items

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  backup /backup/good-after-rollback.sqlite3

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  check-backup /backup/good-after-rollback.sqlite3

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Expected:

```text
BACKUP_CHECK integrity=ok schema=2 count=2
BACKUP_OK path=/backup/good-after-rollback.sqlite3
BACKUP_CHECK integrity=ok schema=2 count=2
```

Record **actual business contents** (redacted for sensitive systems) rather than row counts alone — two corrupt/wrong databases can share identical row counts. Here the expected item set is `{alpha, beta}`.

### 12.2. Two Recovery Points Are Not Interchangeable

| Snapshot | Point in time | Schema | Contents | Effect if restored |
| --- | --- | --- | --- | --- |
| **B0** | Pre-migration | 1 | `alpha` | Loses `beta`, reverts schema to 1; v2 becomes **unhealthy** until re-migrated |
| **B1** | Post-rollback | 2 | `alpha, beta` | Preserves schema 2; loses any writes occurring after B1 |

In production, choosing a recovery point depends on incident root cause, data needing rescue, transaction log continuity, and RPO targets — never just picking "the newest filename."

## 13. Milestone T7: Simulate a Guarded Data Incident

**Run only after steps 7–12 passed cleanly on your fresh `e2e-dr14` project.** Never run this command on any other service, volume, or database. We delete dummy row `alpha` and then add dummy row `gamma` so the delta between **live DB** and **B1** becomes unmistakable.

### 13.1. Simulate Accidental Deletion of `alpha` (`id=1`)

```bash
# Guard flag passed strictly to one-off ops, never enabled on API.
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never \
  -e LAB_DELETE_ALLOWED=YES \
  ops delete-demo 1

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Expect `DELETE_DEMO_OK rows=1` with only `beta` remaining. If `rows=0`, **halt and investigate** — you may be targeting the wrong project/volume or unexpected prior state. Never start deleting arbitrary IDs blindly.

**Guardrails are not authorization:** Anyone able to run Docker/Compose and inject env vars can set `LAB_DELETE_ALLOWED=YES`. Real systems rely on RBAC, change approvals, auditing, and least-privilege DB accounts.

### 13.2. Insert `gamma` **After** B1 Was Captured

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops add gamma

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/health
```

Now the active DB holds `beta` and `gamma`, whereas B1 holds `alpha` and `beta`. Meanwhile `/health` keeps returning 200 because SQLite itself works: **technical container health never proves business data integrity**.

### 13.3. Classify the Incident Before Picking Recovery Actions

| Incident type | Roll back image? | Restore database? |
| --- | --- | --- |
| Release v2 bugs out; data untouched | Often yes, if v1 tolerates schema | Usually **no** |
| Single row deleted by mistake | Doesn't automatically fix data | Prefer PITR or selective row recovery |
| Migration corrupted table structure/data | Image rollback alone insufficient | Evaluate full restore plus replay |
| Named volume mounted to wrong path | Fix mount/config first | Check inventory; data may still sit in old volume |
| Host disk fails completely | Old-host image rollback useless | Requires **off-failure-domain backup** on replacement host |

In this lab we **restore full snapshot B1** because all rows are dummy data. Production teams often perform **selective recovery** from PITR clones to avoid erasing valid post-backup transactions.

## 14. Milestone T8: Stop Writers, Restore B1, and Measure RPO

This step makes the deepest data change. Read carefully beforehand: **restoring B1 overwrites the current DB**, bringing `alpha` back while wiping `gamma` (inserted **after** B1). That demonstrates recovery-point RPO loss cleanly, not a restore failure.

### 14.1. Lock Scope and Stop API Before Restoring

```bash
# Confirm only your lab app exists, zero production overlap.
docker context show
docker compose --env-file lab.env -p e2e-dr14 ps -a
docker volume ls --filter label=com.docker.compose.project=e2e-dr14

# Pause app writers without deleting containers or named volumes.
docker compose --env-file lab.env -p e2e-dr14 stop api

docker compose --env-file lab.env -p e2e-dr14 ps -a
```

Expect `api` stopped/exited and zero running `ops` containers (earlier `run --rm` commands exited). **Always confirm every concurrent writer stopped** before overwriting a database — stopping a single container isn't enough when multiple replicas, cron workers, or background jobs write to the same DB.

### 14.2. Re-Verify the Snapshot **Immediately Before Overwriting**

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  check-backup /backup/good-after-rollback.sqlite3
```

Expect `integrity=ok schema=2 count=2`. If missing, corrupted, or showing unexpected counts/schema, **NO-GO** — never restore an unverified file just to finish the checklist.

### 14.3. Restore DB From B1 via One-Off `ops`

```bash
# STRICTLY on disposable project e2e-dr14 with API writers stopped.
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never \
  -e LAB_RESTORE_ALLOWED=YES \
  ops restore /backup/good-after-rollback.sqlite3

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops schema

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Expected:

```text
BACKUP_CHECK integrity=ok schema=2 count=2
RESTORE_OK snapshot=/backup/good-after-rollback.sqlite3
schema=2 count=2
```

Post-restore listing must show `alpha` and `beta`, **with `gamma` absent**. A matching count with wrong item names means failure — compare exact IDs/names and schema matching the recovery point.

**How code performs restore:** `source.backup(target)` copies logical DB pages from the snapshot into the active target, **replacing target contents completely rather than merging B1 with newer rows**. Stopping writers and verifying the recovery point first is therefore mandatory.

### 14.4. Restart API v1 and Verify End-to-End

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  up -d --no-build --pull never --wait --wait-timeout 90 api

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/health

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Completed state:

- API runs `v1`, health reports `ok=true`.
- Schema remains 2 (never reverted to 1).
- `alpha` returned, `beta` remains intact, and post-B1 `gamma` is gone.
- Containers started fresh from static images while the recovered data lives cleanly inside the **named volume**.

### 14.5. Never Equate "Valid Backup" With "Healthy System Recovery"

`PRAGMA integrity_check` verifies SQLite page structure; it cannot guarantee cross-service business consistency. Real production restores must also verify:

1. Schema and application version compatibility.
2. Key records, constraints, and business invariants.
3. Reconciliation with external systems: payment gateways, queues, object storage, and event logs.
4. Replaying or reconciling valid transactions that occurred after the recovery point.
5. Permissions, audit logs, monitoring, and live traffic SLIs during observation windows.

**Without tested rollback and backup procedures, pause rollouts before creating irreversible state.**

## 15. RPO, RTO, and Choosing a Recovery Point

**RPO (Recovery Point Objective)** measures acceptable data loss over time: if the latest verified snapshot sits 15 minutes behind an outage, writes from those 15 minutes may be lost unless replayed. **RTO (Recovery Time Objective)** bounds the maximum tolerable elapsed time from incident detection until healthy service restoration.

| Metric | Observed in lab | Meaning in production |
| --- | --- | --- |
| **Observed RPO** | `gamma` added after B1 disappeared post-restore | Quantifies the post-snapshot write window needing replay if unacceptable |
| **Observed RTO** | Elapsed time from T7 incident until T8 verification completes | Measure real stop + restore + restart + verification time, never guess from small test DBs |
| **Recovery point** | Verified `good-after-rollback.sqlite3` | Needs timestamps, schema versions, checksums, ownership, and retention |
| **Recovery fidelity** | Integrity `ok` and exact items `alpha`/`beta` | Validate business invariants and cross-system parity |
| **Failure domain** | Both named volumes live on one Engine | Requires offsite/immutable backups to survive host loss or ransomware |

### 15.1. Measure RPO/RTO Empirically Rather Than Guessing

Promising a 5-minute RPO and 30-minute RTO while running daily backups without ever restore-testing offers **zero compliance proof**. Measure backup frequency, artifact transfer speed, DB restore time, validation/migration steps, DNS/traffic cutover, and verification.

Inside the lab, record `date -u` timestamps before simulating the fault, before running `restore`, and after smoke verification. **Never treat textbook estimates as measured metrics.**

### 15.2. Why Fast Rollback Still Fails RTO When Data Breaks

If only v2 code misbehaved, swapping containers back to v1 takes seconds. Yet if v2 corrupted data or dropped millions of rows, `docker compose up` cures nothing — restore, replay, and business reconciliation time can easily blow past RTO even while containers stay `healthy`.

### 15.3. One Local Snapshot Is Not Long-Term Retention

Both B0 and B1 reside on your lab Docker host; losing that disk wipes DB and backups alike. Production architectures require:

- Off-failure-domain copies (separate host, zone, or isolated backup account per threat model).
- Encryption at rest and in transit, least-privilege IAM, and key rotation.
- Retention policies and immutable/WORM storage where appropriate.
- Deletion safeguards: backup writers cannot delete historical snapshots casually.
- Scheduled automated restore tests in isolated sandboxes checking checksums, integrity, and invariants.
- Transaction-log/WAL/binlog PITR whenever RPO is measured in seconds/minutes.
- Monitoring and alerts on backup job failures and snapshot staleness.

## 16. When the Drill Deviates: Evidence-Driven Playbook

**Never push blindly through steps just to fill out the table.** An anomaly at T1/T2 can make T7/T8 delete or overwrite **unexpected data**. Whenever something diverges, inspect **Docker context, Compose project, image ID, volume mounts, schema, backup integrity, and service health** from least-invasive checks upward.

| Symptom | Likely cause to check | Safe next action |
| --- | --- | --- |
| `config -q` fails | Missing `APP_IMAGE`, invalid YAML, or missing `lab.env` | Fix interpolation/paths; do not run `up` yet |
| `e2e-rehearsal:v2` missing | Unbuilt or failed build | Check `docker image inspect` and build logs; don't pull foreign tags |
| v1/v2 share identical image ID | `APP_RELEASE` missed or wrong context/Dockerfile | `cat /app/version.txt` via one-off container, verify build args |
| API stays `unhealthy` after v2 switch | Missing `migrate-v2` or unreadable DB | Check `ops schema`, logs, volume ownership; never wipe data |
| `PermissionError` creating DB | Local volume ownership/driver blocks UID 10001 | Inspect owner/mounts and approved init mechanism |
| `database is locked` | Concurrent writer, open transaction, or restoring live DB | Inspect processes/connections; stop all writers before restore |
| `BACKUP_CHECK` integrity fails | Corrupted/inconsistent file or wrong path | **NO-GO**; investigate and capture a fresh clean backup |
| `FileExistsError` on backup | Snapshot path already exists | Pick a **new recovery-point filename**; never overwrite old snapshots |
| `BACKUP_OK` yet wrong count | Wrong volume/project or stale test data | Verify release, project, ops image, and `ops list` |
| `delete-demo rows=0` | Wrong item ID, diverged data, or wrong project | Halt T7 immediately; never try deleting random IDs |
| `ops restore` refuses | Missing `LAB_RESTORE_ALLOWED=YES` or bad snapshot path | Confirm API stopped and path verified first |
| `gamma` survives restore | Targeted wrong DB/volume or restored post-gamma file | Verify mounts, backup contents, and `ops list` |
| Schema reverted to 1 after restore | Restored B0 instead of B1 | Pick exact recovery point (re-migrate if v2 is intended) |
| Rollback v1 triggers SQL errors | Migration wasn't backward compatible | Halt rollback; switch to forward fix or compatible data recovery |
| `up --wait` passes yet business HTTP fails | Healthcheck omits business invariants | Run smoke tests and inspect logs/metrics before GO |
| `docker compose restart api` stays on old version | Restart never pulls/applies new image or env | Reconcile cleanly via `docker compose up` |
| Right volume yet wrong API state | Duplicate container/replica, stale mount, or wrong DB path | Inspect `.Mounts`, project, and container IDs |
| Host port `18087` busy | Existing service occupies port | Pick a verified free lab port; never kill external services |
| Restore "succeeded" yet new rows vanished | Restored an older recovery point | Expected snapshot RPO behavior; evaluate replay/PITR |

### 16.1. Read-Only Diagnostic Sequence

```bash
docker context show
docker compose --env-file lab.env -p e2e-dr14 config --images
docker compose --env-file lab.env -p e2e-dr14 ps -a
docker compose --env-file lab.env -p e2e-dr14 logs --tail 80 api
docker volume ls --filter label=com.docker.compose.project=e2e-dr14

# Never paste raw environment secrets from inspect on real systems.
CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format '{{.Image}}' "$CID"
docker inspect --format '{{json .Mounts}}' "$CID"
```

**Note:** `docker inspect` errors if `CID` is empty — indicating no running container exists, not an invitation to spin one up randomly. When `api` is stopped, pass `-a` to inspect existing container IDs cleanly.

### 16.2. Decision Tree When an Update Fails

```mermaid
flowchart TD
    A["Post-update v2: health FAIL"] --> B["Check context, project,<br/>container image ID"]
    B --> C{"Actually running v2?"}
    C -->|"No"| D["Inspect lab.env, Compose config,<br/>recreate exact artifact"]
    C -->|"Yes"| E["Inspect logs + health + schema"]
    E --> F{"Schema 2 present?"}
    F -->|"No"| G["NO-GO: halt rollout,<br/>check backup & migration plan"]
    F -->|"Yes"| H{"Volume permissions/DB OK?"}
    H -->|"No"| I["Fix owner/storage per runbook,<br/>preserve data + backup"]
    H -->|"Yes"| J["Investigate code/HTTP/resources<br/>and rollback compatibility"]
    D --> K["Verify health + data"]
    G --> K
    I --> K
    J --> K
```

Never loop migrations blindly or immediately restore B0 whenever `up` fails. Restoring discards newer writes and changes schema state — treat it as a deliberate **data decision**, never a routine restart step.

## 17. Turning This Lab Into a Real Release Runbook

Our lab stays intentionally tiny with one API replica. Production rollouts must add these controls:

### 17.1. Pre-Deployment

1. **Freeze artifact identity:** Git commit, CI build run, `repository@digest`, platform, test reports, scans/provenance/signatures.
2. **Freeze config identity:** Compose/Swarm manifests, `-f` overrides, env sources, secret versions, ports/volumes/network/resource diffs, and owner.
3. **Review migrations:** additive vs breaking, expand/contract timing, background backfills, table locks, and query plans.
4. **Verify backup & restore readiness:** recovery point, retention, checksums, snapshot age, off-host copy, recent restore test, and data privacy.
5. **Check capacity & availability:** healthchecks, startup grace, canary/blue-green capacity, LB connection draining, and DB failover headroom.
6. **GO/NO-GO sign-off:** risk-matched approvals, verified rollback digest/config, dashboards, and incident owner.

### 17.2. During Deployment

```mermaid
flowchart TD
    ART["Release: image digest + config revision"] --> PRE["Preflight and backups"]
    PRE --> MIG["Expand schema (compatible)"]
    MIG --> SMOKE1["Confirm old app still passes"]
    SMOKE1 --> CAN["Deploy new image to canary / scoped tier"]
    CAN --> SMOKE2["Health + business smoke + monitoring"]
    SMOKE2 --> DEC{"SLOs and data invariants PASS?"}
    DEC -->|"Yes"| ROLL["Expand rollout gradually"]
    DEC -->|"No"| BACK["Pause; roll back image/config<br/>or restore data only if approved"]
    ROLL --> POST["Verify actual digest, data, and traffic"]
    POST --> AUDIT["Release record; contract schema later"]
```

Single-host Compose `up` **provides neither canary traffic splitting nor zero-downtime rolling updates**. Production relies on reverse proxies, blue/green topologies, or orchestrators supporting rolling updates with health gates, connection draining, and surge headroom. **Swarm `docker service rollback`** reverts service specs yet **still never reverts DB changes**; Kubernetes carries its own semantics rather than duplicating Compose CLI behavior.

### 17.3. During Rollback

- Confirm the **previous artifact digest** remains pullable from registry/mirrors.
- Verify **live DB schema/data compatibility** against older code.
- Roll back only image/config whenever data remains intact, skipping unnecessary DB restores.
- Watch traffic, error rates, user sessions, async queues, and mixed-version skew during drain.
- Never run contract migrations prematurely — keep a realistic **rollback window**.
- Annotate incidents/releases so automation doesn't immediately re-deploy the broken revision.

### 17.4. During Data Restore

- Stop or fence every writer: APIs, workers, scheduled jobs, stream consumers, replication feeds.
- Locate a pre-incident recovery point and verify checksums, integrity, and provenance.
- Assess PITR/WAL/binlog replay or selective restoration for valid post-snapshot transactions before overwriting.
- Restore into an **isolated staging environment** first to verify fidelity whenever feasible, rather than overwriting production blindly.
- Preserve damaged datasets and logs when forensics or compliance apply.
- Verify schemas, row counts, business invariants, external consistency, and restart dependent services in order.
- Record **measured RPO/RTO**, transactions requiring reconciliation, and formal sign-off.

### 17.5. Administrative Privileges and Secrets

In this lab `ops` accesses both the app and backup volumes simultaneously — **broader access than the runtime API**, reserved strictly for controlled admin actions. Production architectures enforce:

| Asset | Recommended least privilege |
| --- | --- |
| API runtime | Access strictly active app data; zero mount to backup repositories |
| Backup job | Read DB + append to backup store; deny casually deleting older snapshots |
| Restore job | Elevated approval (two-person rule when needed), auditing, isolated target verification |
| Registry | Read-only in CI tests; push/promote strictly on trusted release jobs |
| Docker daemon | Never hand rootful sockets to untrusted code or pull requests |
| Snapshot store | Encryption, immutable/WORM retention, tightly scoped access |
| CI logs | Redact tokens, DB credentials, and customer records |

**Build/test scripts execute arbitrary code** — never expose production secrets to untrusted PR runs. Rootless containers and read-only rootfs lower risk yet **never turn Docker containers into malware-proof sandboxes**.

## 18. Collecting Evidence, Cleaning Up the Lab, and Managing Backups

### 18.1. Milestone Evidence Summary

| Milestone | Minimum evidence to retain | What it proves |
| --- | --- | --- |
| T0 | Image IDs v1/v2, version file output, Compose config | Two distinct artifacts matching targets |
| T1 | Container/image ID v1, schema 1, `alpha` | v1 running cleanly against named volume |
| T2 | B0 `integrity=ok`, schema 1, count 1 | Pre-migration snapshot verified |
| T3 | Schema 2 while HTTP still reports v1 | Additive migration ran safely ahead of code rollout |
| T4 | Container/image ID v2, schema 2, `alpha` + `beta` | App upgrade preserved database state |
| T5 | Container/image ID v1, schema **still 2**, `alpha` + `beta` | App rollback did not undo schema or lose `beta` |
| T6 | B1 `integrity=ok`, schema 2, count 2 | Clean post-update recovery point |
| T7 | `beta` + `gamma` (`alpha` missing); B1 holds `alpha` + `beta` | Simulated data loss isolated to after snapshot |
| T8 | `RESTORE_OK`, schema 2, `alpha` + `beta` (`gamma` gone) | Restore recovered DB back to recovery point B1 |
| Cleanup | Containers/network removed by owner; volumes kept/deleted intentionally | Zero collateral data loss |

Never embed raw DB dumps or credentials in public reports. Here `alpha`/`beta`/`gamma` JSON outputs are safe to keep; real incidents require redaction and data-retention compliance.

### 18.2. Inventory Before Cleaning Up

```bash
docker compose --env-file lab.env -p e2e-dr14 ps -a
docker volume ls --filter label=com.docker.compose.project=e2e-dr14
docker image ls e2e-rehearsal

# Inspect active API mounts if container still exists.
CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format '{{json .Mounts}}' "$CID"
```

Record explicitly **which volume holds active data** (`e2e-dr14_app-data`) and **which holds snapshots** (`e2e-dr14_backup-data`) via CLI output rather than guessing from directory names.

### 18.3. Tear Down Services Without Deleting Named Volumes

```bash
# Run strictly on your verified e2e-dr14 lab project.
docker compose --env-file lab.env -p e2e-dr14 down

# Volumes stay intact per default down semantics.
docker volume ls --filter label=com.docker.compose.project=e2e-dr14
```

`docker compose down` stops and removes project containers and networks while **preserving named volumes**. This keeps DB and backup snapshots inspectable later. **Never run `down -v` out of habit**, as it wipes both `app-data` and `backup-data`.

### 18.4. Delete Volumes Only When Ready to Purge All Lab Data

If and **only if** you own the lab project, saved all evidence, no longer need B0/B1, and confirmed no real work lives inside either volume:

```text
# DESTRUCTIVE ACTION: reference only after confirming ownership and retention.
docker volume rm e2e-dr14_app-data
docker volume rm e2e-dr14_backup-data

# Afterward, if neither image is referenced by any container:
docker image rm e2e-rehearsal:v1 e2e-rehearsal:v2
```

**Never combine active DB deletion and backup deletion into one routine command in real projects.** Backup pruning belongs to separate retention policies and permissions independent of app lifecycles.

### 18.5. Why Does Deleting a Container Not Mean Losing the Database?

Writable container layers belong strictly to individual container instances and vanish upon removal. Here `/data/items.sqlite3` lives on a named volume (`app-data`) re-attached whenever Compose recreates v1/v2 containers, while `/backup/*.sqlite3` lives on a **distinct named volume** (`backup-data`), outside images, `docker image save`, and `docker commit`.

Crucial catch: **accidentally switching Compose project names** spins up a **blank empty volume** under the new prefix, tricking operators into panicking about "lost data" while the real volume sits untouched under the old project name. Always verify **actual volume names and owners** before touching anything.

## 19. Hands-On Assignments and Self-Evaluation Scenarios

### 19.1. Practice Tasks on Your Isolated Lab Engine

1. Create `Dockerfile`, `app.py`, `compose.yaml`, and `lab.env`. Before running anything, diagram where code, active DB, and backups live, explaining why the runtime API never mounts the backup volume.
2. Build v1 and v2; use `docker image inspect` and `docker run --entrypoint cat` to prove their baked version files differ.
3. Verify the v1 model with `docker compose config -q` / `--images`; initialize schema 1 and `alpha` with one-off `ops`, then start API via `up --wait`.
4. Capture container/image IDs, `/health`, `/version`, and `ops list`. Explain why an HTTP 200 healthcheck alone fails to guarantee zero data loss.
5. Capture B0 via SQLite's Backup API, run `check-backup`, and record schema 1 / count 1. Explain why file existence alone proves nothing.
6. Switch `lab.env` to v2 **without running `up` yet**, comparing desired images against the running container ID. Explain why editing config files leaves live containers untouched.
7. Run additive `migrate-v2`. Explain why v1 keeps running cleanly over schema 2 and why real pipelines still verify compatibility before rollout.
8. Upgrade API to v2 and insert `beta` with a note. Prove `alpha` stayed intact and the container uses v2's image ID.
9. Roll back by restoring `v1` in `lab.env` and running `compose up`; prove schema stays 2 and `beta` persists even though v1 omits `note`.
10. Capture post-rollback snapshot B1. Compare B0 vs B1 schema/counts and explain why picking the wrong recovery point loses data.
11. **Strictly on the clean lab:** use `LAB_DELETE_ALLOWED=YES` to delete `alpha` and insert `gamma`; compare active DB against B1.
12. Stop API, re-verify B1, restore B1 under `LAB_RESTORE_ALLOWED=YES`, restart API, and prove `alpha`/`beta` returned while `gamma` disappeared.
13. Record real UTC timestamps for start and end of restore, distinguishing **pure restore duration** from **total RTO starting at incident detection**.
14. Use `docker volume ls/inspect` to separate active data vs backup volumes and verify why `docker compose down` leaves both intact.
15. Build a risk table for accidentally running `docker compose down -v`: what vanishes locally, and how do offsite copies rescue recovery?
16. Design a CI/CD release record binding Git commit, image digest, config revision, migration/backup checks, and rollback sign-off.
17. Plan upgrading a **two-replica PostgreSQL-backed app**: preventing migration races, canary validation, compatibility windows, and safe rollbacks.
18. Compare `sqlite3.Connection.backup()` against direct `cp` on an actively written database file, explaining transaction consistency.
19. Tabletop exercise: plan selective data recovery when B1 lacks a genuine post-backup payment record, explaining why full-DB restore alone causes secondary business errors.
20. Perform scoped lab cleanup contrasting `down` (volume-preserving) against explicit volume removal after verifying ownership.

### 19.2. Reasoning Questions

1. How does updating container code differ from updating database schemas?
2. During `docker compose up`, why does the container ID change while named-volume data persists?
3. Why won't `docker compose restart api` roll out an updated `APP_IMAGE` in `lab.env`?
4. When do mutable image tags make rollbacks non-reproducible?
5. How do local image IDs differ from registry manifest and index digests?
6. Why back up **before** even a simple additive schema migration?
7. Why does `ADD COLUMN note NOT NULL DEFAULT ''` stay backward-compatible with v1 reading `id/name`?
8. If a migration dropped column `name`, could image v1 roll back cleanly?
9. When v1 sees schema 2 right after rollback, is that a bug or intended behavior?
10. Why doesn't API `/health` returning 200 after `alpha` was deleted prove data integrity?
11. How do snapshots B0 and B1 differ in timestamp, schema, and items?
12. Which corruption risks does `sqlite3.Connection.backup()` prevent on live DBs?
13. Why doesn't `PRAGMA integrity_check` returning `ok` prove business accuracy?
14. Why does restoring B1 wipe out `gamma` even though `gamma` was a valid insert?
15. How do RPO and RTO measure two distinct operational goals?
16. With both `app-data` and `backup-data` on one Docker host, can you claim survival against host disk failure?
17. Why must every writer stop before restoring over an active database?
18. In Compose, how do `run --rm --no-deps ops` and `exec api` differ in lifecycle and mounted volumes?
19. Why can renaming a Compose project create an empty volume looking like lost data?
20. Why block runtime APIs from mounting backup volumes or holding production signing keys?
21. If code rolls back in 5 seconds yet the schema is incompatible, was RTO met?
22. Which lab artifacts get wiped if someone runs `docker compose down -v`?
23. When B1 misses valid post-snapshot transactions, what advantages do PITR, replay, and selective recovery offer?
24. Why drill restores regularly even when backup cron jobs exit 0 every night?

### 19.3. GO/NO-GO Decision Exercise

**Scenario:** Release `v3` ships a fresh image digest and a migration renaming column `name`. CI unit tests pass, yet no integration tests ran, no off-host backup exists, and schema rollback hasn't been checked. Someone proposes deploying immediately and "just switching the tag back to v2 if it breaks."

Draft a GO/NO-GO review listing at least five missing prerequisites. Sound answers recognize:

- **NO-GO** until tested against realistic schema and seeded data.
- Column renames break compatibility unless rolled out via expand–dual-write–switch–contract; image rollbacks won't un-rename columns.
- Requires verified backups **and restore drills** outside the single host failure domain.
- Requires verified artifact digests, config revisions, and guaranteed pullability of rollback images.
- Requires business smoke tests, live monitoring, explicit sign-off, writer-drain plans, and data reconciliation steps.

Never settle for "wait until the Docker container turns healthy." True resilience spans **artifacts + application + data + operational governance**.

## 20. Summary and References

### 20.1. Takeaways Table

| Principle | Evidence demonstrated in lab |
| --- | --- |
| **Updates differ from migrations** | Changing `APP_IMAGE` to v2 and running `migrate-v2` are separate controlled steps |
| **Containers differ from volumes** | Container IDs swap on recreate while DB state persists in `app-data` |
| **Code rollback doesn't roll back DBs** | v1 resumes serving while schema stays 2 with both `alpha` and `beta` intact |
| **Backups must be verified** | B0/B1 verified `integrity=ok` plus matching schemas and row counts |
| **Restore differs from rollback** | After accidental deletion, restoring B1 recovers `alpha` while discarding `gamma` |
| **Recovery points carry RPO bounds** | Post-B1 writes vanish on restore absent PITR/replay logs |
| **Health alone misleads** | API kept reporting healthy even after `alpha` was deleted |
| **Measure real RPO/RTO** | Record actual incident, snapshot, restore, and full verification timestamps |
| **Same-host backups aren't full DR** | `app-data` and `backup-data` on one Engine share one failure domain |
| **Multi-layer GO/NO-GO gates** | Require image digest, config, schema, verified backups, health, and sign-off |
| **Cleanup protects persistence** | `docker compose down` preserves named volumes; avoid habitual `down -v` |

**Conclusion:** Reliable Docker operations mean **verifying artifact identities before deploying**, **applying backward-compatible schema changes ahead of code rollouts**, **taking verified backups**, **observing health and data across updates and rollbacks**, and **actually executing restores in isolation**. Swapping container images cleanly without drilling database recovery still leaves end-to-end resilience unproven.

### 20.2. Official References

- [Docker Docs — Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): updating/recreating services, preserving volumes, `--no-build`, `--pull`, `--wait`.
- [Docker Docs — Compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off containers, `--rm`, `-T`, `--no-deps`, `-e`, `--pull`.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): profiled ops/tools services targeted via `run`.
- [Docker Docs — Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): rendering and validating Compose models, image refs, and interpolation.
- [Docker Docs — Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): stopping containers/networks vs deleting named volumes with `-v`.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named volume lifecycles, initial copy-up semantics, and storage permissions.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `ARG`, `COPY`, `RUN`, `USER`, `EXPOSE`, `CMD`.
- [Docker Docs — Image digests](https://docs.docker.com/reference/cli/docker/image/pull/): mutable tags vs digest pinning.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): verifying live image IDs, mounts, and container state.
- [Docker Docs — Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): healthchecks, `service_healthy`, and startup dependencies.
- [Docker Docs — Build provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): build origin tracking and artifact identity.
- [Docker Docs — Swarm services and rolling update](https://docs.docker.com/engine/swarm/services/): service orchestration, update failure handling, and spec-scoped rollbacks.
- [Python Docs — sqlite3 Connection.backup](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup): SQLite online backup API mechanics.
- [SQLite — Online Backup API](https://www.sqlite.org/backup.html): snapshot consistency while source databases are active.
- [SQLite — PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check): verifying database structural integrity after backups and restores.
- [SQLite — ALTER TABLE](https://www.sqlite.org/lang_altertable.html): additive columns, compatible migrations, and schema change limits.
