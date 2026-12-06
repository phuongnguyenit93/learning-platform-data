# Security Review, Test Resource Cleanup, and Operational Runbook Handover

## 1. Context: A Running Stack Is Not Ready for Handover

After previous Docker Compose lessons, the team built a stack with an API, PostgreSQL, and test helpers. `docker compose up -d` succeeds, two containers show `Up`, and an HTTP request returns 200. The project lead prepares to hand it over to operations and clean up test resources on the host.

Yet three categories of risk remain unanswered:

- **Security:** Is the API running as root, listening on all interfaces, exposing passwords in environment variables/images, or holding Docker host control? Have dependencies and images been checked?
- **Data and resources:** Which cleanup commands remove only containers/networks, and which can wipe the PostgreSQL **named volume**? Which logs, backups, or evidence must be retained beforehand?
- **Handover:** Does the receiving team know the right Docker context, project name, required secrets, startup sequence, healthchecks, log locations, backup/restore process, image update path, and incident triage steps?

This lesson belongs to the **Integrated Practice** chapter of the **DEVOPS_DOCKER_COMPOSE** module. It combines service, network, volume, environment, healthcheck, secret, build/image, log-observation, and lifecycle practices to produce **three final deliverables of a lab**:

1. An evidence-backed **security review report** listing unresolved risks.
2. A **controlled resource cleanup procedure**, clearly separating "retain data" from "destroy demo data."
3. An **operational handover runbook** clear enough that another engineer can operate the stack without guessing commands or digging up passwords in chat messages.

> **Guiding principle:** **collect evidence → classify risk → scope resources → back up/hand over → clean up proportionately**. Never treat `docker compose down -v` or `docker system prune` as a reflex to "tidy up" a shared Docker host running multiple projects.

### 1.1. Completion Criteria

Learners must demonstrate the ability to:

- Identify the exact Docker Engine/context, Compose project, services, images, networks, volumes, and secrets.
- Distinguish **internal ports** from **host-published ports**; keep the DB unpublished in the lab.
- Inspect container user, read-only rootfs, capabilities, privileged mode, and health status.
- Recognize checks that **Compose itself does not perform**: CVE/SBOM scanning, image signing, application authorization, and restore testing.
- Write synthetic marker records and verify persistence across `down`/`up`.
- Export logs/evidence before deleting containers and understand log retention limits.
- Choose safe cleanup actions: stopping only, `down` preserving volumes, or destroying demo data **only after approval and target verification**.
- Author a handover package covering ownership, runbook, readiness checks, rollback, limits, and open risks.

## 2. Distinguishing Three Targets: Development, Test/CI, and Production

| Dimension | Development | Test/CI | Production |
|---|---|---|---|
| Data | Synthetic or approved sample data | Ephemeral fixtures with defined lifecycle | Real data, strict backup/retention |
| Identity | Authorized developer | CI runner / service account | Least privilege, change approval |
| API port | Usually loopback-bound | Runner-internal or loopback | Gateway/ingress/TLS and access control |
| Secrets | Dummy or isolated dev secrets | Controlled CI secret sources | Secret manager, rotation, audit |
| Images | Local builds for experimentation | Pinned version/digest, scanned/tested | Digest, provenance, scan, release gate |
| Volumes | May persist for debugging | Policy-driven test data purge | Never deleted outside DR/retention plans |
| Cleanup | Choice per developer data needs | Project-scoped, CI retention | Strictly via change/incident procedures |
| Handover | Lab README | CI results and artifacts | Runbook, SLOs, alerts, DR, owner |

A configuration suitable for a **lab** does not automatically meet **production** standards. This lesson intentionally retains specific gaps clearly flagged "do not reuse unmodified in production," such as an unauthenticated/plain-HTTP demo API and using the official image bootstrap DB user instead of a least-privilege role.

### 2.1. Defining the Scope That Reviewers Must Record

```text
Module: DEVOPS_DOCKER_COMPOSE
Lesson: Security Review, Test Resource Cleanup, and Operational Runbook Handover
Environment: Test Docker Engine
Expected project: handoff-sandbox
Services: api, db
Host port: 127.0.0.1:18089 -> api:8000
DB port: container TCP/5432 only, NOT published
Networks: front_net + back_net (back_net internal)
Data: project named volume pg_data
Secret: db_password, local dummy file source
Owner: <fill in real person or team responsible>
Allowed to delete data: NO, decided at cleanup step
```

**Never copy example numbers from this template as actual inspection findings.** After running the lab, record real container IDs, image IDs, network names, volume names, and the active Docker context.

## 3. Minimal Threat Model for a Compose Stack

Before adding "hardening flags," map assets and attack paths.

```mermaid
flowchart TB
    U["Developer / HTTP client<br/>127.0.0.1:18089"]
    subgraph P["Compose project: handoff-sandbox"]
      subgraph F["front_net: bridge"]
        API["api<br/>Python HTTP 8000<br/>non-root"]
      end
      subgraph B["back_net: bridge internal"]
        DB["db<br/>PostgreSQL 17:5432"]
      end
      V[("pg_data<br/>named volume")]
      S["db_password<br/>file-backed secret"]
      API -->|"db:5432"| DB
      DB --> V
      S -.-> API
      S -.-> DB
    end
    U -->|"loopback host port"| API
    OP["Operator with Docker Engine privileges"] -.->|"manages project and mounts"| P
```

Key assets include **DB data**, credentials, executed images/code, the Docker Engine/host, and logs containing metadata. Attack surfaces to inspect:

- **Ingress:** which host ports are published; bound to `0.0.0.0` or `127.0.0.1`?
- **Lateral movement:** which containers share networks; does any service join unnecessary networks?
- **Privileges:** root/UID, Linux capabilities, `privileged`, `no-new-privileges`, writable rootfs, Docker socket, host PID/network namespaces.
- **Secrets:** do passwords appear in image layers, command lines, environment variables, logs, or properly scoped secret mounts?
- **Supply chain:** where did images/tags come from; are digests, CVE scans, SBOMs, and provenance verified?
- **Persistence:** which containers mount named volumes; are any `PGDATA` host bind mounts or external/shared volumes used?
- **Availability:** memory/CPU/PID limits, healthchecks, graceful shutdown, logging/monitoring.
- **Operations:** who can invoke `docker compose down`/`down -v` and which resources fall within scope?

**`internal: true` networking is not an air gap.** The lab DB joins only internal `back_net`, whereas the API joins both `front_net` to accept traffic and `back_net`. Because the API remains attached to regular `front_net`, `back_net` **does not block outbound connections from the API**. Furthermore, anyone with Docker Engine/host access can manipulate containers and volumes. Production requires proper firewalls, egress policies, IAM, and Engine isolation.

## 4. Evidence-Driven Security Review Matrix

Never mark PASS merely because a YAML field exists. The **desired Compose model** and **actual created containers** diverge if containers were not recreated or if commands targeted the wrong project.

| ID | Item | Evidence to collect | Status/risk if wrong |
|---|---|---|---|
| SEC-01 | Docker context/Engine | `docker context show`, `docker version` | Wrong Engine could alter production |
| SEC-02 | Project/name scope | `docker compose -p ... ps -a` | Mixing resources across teams |
| SEC-03 | Image provenance | Tag/digest, registry, build pipeline | Mutable tags, uncontrolled images |
| SEC-04 | CVE/SBOM | Approved scanner report, scan date | Never mark PASS without an actual scan |
| SEC-05 | Published ports | `ps`/`port`/`inspect PortBindings` | API/DB exposed to host/public |
| SEC-06 | Network attachments | `network ls/inspect` | DB attached to unintended networks |
| SEC-07 | User/privilege | `Config.User`, `Privileged`, `CapDrop` | App running as root/privileged |
| SEC-08 | Filesystem | `ReadonlyRootfs`, Mounts, tmpfs | Writable rootfs or broad host mounts |
| SEC-09 | Docker socket/devices | Compose file and Mounts/Devices | Container can control Engine/host |
| SEC-10 | Secrets scope | Per-service `secrets` grants | Passwords in Git/env/logs/images |
| SEC-11 | Data roles | DB users, GRANT/REVOKE, app role | App running as DB superuser |
| SEC-12 | Authentication/TLS | Endpoints, proxy, network policy | Public API unprotected |
| SEC-13 | Resource limits | `mem_limit`, `cpus`, `pids_limit` | Resource exhaustion affecting host |
| SEC-14 | Health/restarts | `State.Health`, logs, restart policy | Silent unhealthy state |
| SEC-15 | Log retention/PII | Driver, rotation, access controls | Lost logs or leaked tokens |
| SEC-16 | Volumes/backup | `volume ls`, mount identity, DR drill | Data loss during cleanup |
| SEC-17 | Cleanup authority | Project/Engine/data classification | `down -v`/prune destroys wrong data |
| SEC-18 | Runbook ownership | Owner, escalation, recovery steps | Receiver unable to operate stack |

### 4.1. Priority Severity Classification

| Level | Examples | Handling |
|---|---|---|
| **Critical** | Mounting Docker socket into untrusted API; wiping production DB; real secret leaked publicly | Stop deployment, run incident response / revoke credentials |
| **High** | Unauthenticated public API; DB exposed to Internet; app using DB superuser in prod; no usable backup | Block production handover until remediated or formally excepted |
| **Medium** | Missing CPU/PID limits, missing log rotation, weak healthcheck, mutable image tags | Assign owner, due date, track residual risk |
| **Low** | Missing descriptions for non-sensitive vars, inventory labels, or runbook formatting issues | Address in documentation cycle |

**Actual severity depends on data classification and target environment.** The lab uses no Internet exposure and synthetic data only; a weakness conditionally acceptable in a lab becomes severe if copied into production.

### 4.2. Anti-Patterns to Recognize

```yaml
# ANTI-PATTERN — do not ship to real stacks.
services:
  api:
    image: example.invalid/team/api:latest
    privileged: true
    network_mode: host
    user: "0:0"
    ports:
      - "8080:8080"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /:/host
    environment:
      DB_PASSWORD: "plaintext-secret"
```

These flaws cannot be patched merely by adding a healthcheck: `privileged`, Docker socket mounts, and host root mounts grant excessive authority; mutable images lack provenance; passwords leak via Compose/metadata; and omitted host IPs usually bind ports across host interfaces.

**Conversely**, `read_only: true`, `cap_drop: [ALL]`, and non-root execution **do not replace** authentication, TLS, image scanning, firewalls, backups, or least-privilege DB roles.

## 5. Capstone Lab: A Stack to Review and Hand Over

We build a **self-contained** stack with a Python API and PostgreSQL. Unlike a full CRUD app, the focus here is providing a sample write path for cleanup verification alongside inspectable security properties:

- `api` uses Python 3.12 slim + Psycopg 3, listens on HTTP port 8000, exposing `GET /health/live`, `GET /health/ready`, `GET /notes`, and `POST /notes`.
- `db` uses PostgreSQL 17 Alpine with a `pg_data` named volume and bootstrap SQL running only on an empty cluster.
- `api` runs as UID/GID 10001 with a read-only root filesystem, all Linux capabilities dropped, `no-new-privileges`, and CPU/RAM/PID limits.
- `db` attaches solely to `back_net` without publishing port 5432. `api` joins both `front_net` and `back_net`.
- Both services receive the demo password via a **Compose secret file** and avoid logging secrets.
- DB healthcheck tests PostgreSQL TCP readiness; API readiness runs an actual SQL query.
- The `local` logging driver caps file size and count.

This lab is **for test Engines only**, because the demo API lacks authentication and TLS, omits CI image scanning, uses an elevated bootstrap DB role, and lacks off-host backups or production alerting.

### 5.1. File Structure for Learners to Create

```text
handoff-sandbox/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .dockerignore
│   └── app.py
├── db/
│   └── init/
│       └── 001_init.sql
├── secrets/
│   └── db_password.txt        # dummy secret source, DO NOT commit
└── artifacts/                # logs/manifests/backups as needed, DO NOT commit
```

From your own workspace directory:

```bash
mkdir -p api db/init secrets artifacts
printf '%s' 'DUMMY_LAB_SECRET_NOT_FOR_PRODUCTION' > secrets/db_password.txt
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path api, db/init, secrets, artifacts
Set-Content -Path secrets/db_password.txt -Value 'DUMMY_LAB_SECRET_NOT_FOR_PRODUCTION' -NoNewline -Encoding Ascii
```

On Linux hosts with restrictive umask or ACLs, **the non-root API must be able to read the file-backed secret**. Verify mount mechanics and permissions on your test Engine; **never** use `chmod 777` for real secrets. Per Docker Compose docs, `uid/gid/mode` options on **file-backed secrets** have limitations because they rely on bind mounts; do not assume `mode: 0400` in YAML takes effect across every Engine.

Create `.gitignore`:

```gitignore
secrets/
artifacts/
.env
.env.*
*.log
*.dump
*.backup
__pycache__/
```

`.gitignore` only prevents **untracked** files from being staged accidentally; it cannot purge secrets previously committed to Git history. If a real secret was ever committed, initiate exposure handling and secret rotation.

### 5.2. `api/requirements.txt`

```text
psycopg[binary]==3.2.6
```

This pinned version is an example only and does not imply zero CVEs at deployment time. In real projects, update per policy, inspect transitive dependencies, and match target CPU architectures.

### 5.3. `api/Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt

COPY --chown=10001:10001 app.py /app/app.py
USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

**Security review observations:**

- Declares `USER 10001:10001`; Python does not need root privileges to bind port 8000.
- Excludes secrets, SSH keys, `.env`, and Docker socket from the image.
- `COPY requirements.txt` precedes `COPY app.py` for effective layer caching.
- Base tag `python:3.12-slim` can still shift digests over time; **production must pin digests and manage updates cleanly**.
- An unmapped UID absent from `/etc/passwd` can run Python here; real apps needing user entries or writable home directories must verify compatibility during hardening.
- No HTTPS/auth; lab API binds host loopback only.

Create `api/.dockerignore`:

```dockerignore
.git/
__pycache__/
*.pyc
.venv/
venv/
node_modules/
dist/
build/
secrets/
.env
.env.*
*.log
```

The Docker build context is `./api`; the secret file resides **outside** this context. Even so, image authors must verify no Dockerfile stages copy secrets from elsewhere.

### 5.4. `api/app.py` — API with Readiness Checks and Synthetic Writes

```python
import json
import os
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from psycopg.rows import dict_row


def log_event(event, **details):
    # Never log passwords, SQL parameters, or request bodies.
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "service": "api",
        "event": event,
        **details,
    }
    print(json.dumps(payload), flush=True)


def require(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"missing config: {name}")
    return value


def settings():
    secret_path = Path(require("DB_PASSWORD_FILE"))
    password = secret_path.read_text(
        encoding="utf-8"
    ).rstrip("\r\n")
    if not password:
        raise RuntimeError("database password is empty")
    return {
        "host": require("DB_HOST"),
        "port": 5432,
        "dbname": require("DB_NAME"),
        "user": require("DB_USER"),
        "password": password,
        "connect_timeout": 3,
        "application_name": "handoff-sandbox",
    }


try:
    DB_SETTINGS = settings()
except (OSError, ValueError, RuntimeError) as exc:
    log_event("config_error", kind=type(exc).__name__)
    raise SystemExit(2)


def connection():
    return psycopg.connect(
        **DB_SETTINGS,
        row_factory=dict_row,
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Suppress default URL/request logging.
        pass

    def send_json(self, status, payload):
        encoded = (
            json.dumps(payload, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        self.send_response(status)
        self.send_header(
            "Content-Type", "application/json; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def execute(self, handler):
        try:
            with connection() as conn:
                status, payload = handler(conn)
        except (psycopg.Error, OSError) as exc:
            log_event(
                "db_operation_failed",
                kind=type(exc).__name__,
            )
            status = 503
            payload = {"error": "database_unavailable"}
        self.send_json(status, payload)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health/live":
            self.send_json(200, {"alive": True})
            return

        if path == "/health/ready":
            def probe(conn):
                conn.execute(
                    "SELECT 1 FROM public.notes LIMIT 1"
                ).fetchall()
                return 200, {"ready": True}
            self.execute(probe)
            return

        if path == "/notes":
            def list_notes(conn):
                items = conn.execute(
                    "SELECT id, note FROM public.notes "
                    "ORDER BY id LIMIT 100"
                ).fetchall()
                return 200, {
                    "count": len(items),
                    "items": items,
                }
            self.execute(list_notes)
            return

        self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        if urlsplit(self.path).path != "/notes":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if not 0 < size <= 2048:
            self.send_json(400, {"error": "invalid_body_size"})
            return

        try:
            data = json.loads(
                self.rfile.read(size).decode("utf-8")
            )
        except (ValueError, UnicodeDecodeError):
            self.send_json(400, {"error": "invalid_json"})
            return

        note = data.get("note") if isinstance(data, dict) else None
        if not isinstance(note, str):
            self.send_json(400, {"error": "note_must_be_string"})
            return
        note = note.strip()
        if not 1 <= len(note) <= 120:
            self.send_json(400, {"error": "note_length_1_to_120"})
            return

        def add_note(conn):
            result = conn.execute(
                "INSERT INTO public.notes (note) "
                "VALUES (%s) RETURNING id, note",
                (note,),
            ).fetchone()
            return 201, result

        self.execute(add_note)


log_event("start", pid=os.getpid(), db_host=DB_SETTINGS["host"])
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

`settings()` reads the secret **only at startup**; editing the secret file does not automatically rotate the PostgreSQL server password or open connections. Production requires a proper rotation and client refresh workflow.

`/health/live` skips the DB and returns 200 whenever the HTTP process responds. `/health/ready` runs real SQL and returns 503 if the DB is unavailable or the table is absent. `POST /notes` uses parameterized `VALUES (%s)` rather than string-concatenated SQL. This is a **demo without authn/authz**, suitable strictly for dummy data on host loopback.

### 5.5. `db/init/001_init.sql` — Seed Data and Constraints

```sql
CREATE TABLE public.notes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    note TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT note_length_check
      CHECK (CHAR_LENGTH(BTRIM(note)) BETWEEN 1 AND 120)
);

INSERT INTO public.notes (note)
VALUES ('seed-demo-record');
```

The official PostgreSQL image executes `/docker-entrypoint-initdb.d` scripts **only upon initializing an empty data directory**. It does not re-run when calling `docker compose restart db` or modifying bind-mounted SQL after a cluster already exists.

Consequently, post-initialization schema changes require versioned migrations with backup and rollback plans. **Never delete a volume just to re-trigger init scripts.**

### 5.6. `compose.yaml` — Full Model

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: handoffdb
      POSTGRES_USER: labowner
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - type: volume
        source: pg_data
        target: /var/lib/postgresql/data
      - type: bind
        source: ./db/init/001_init.sql
        target: /docker-entrypoint-initdb.d/001_init.sql
        read_only: true
        bind:
          create_host_path: false
    networks:
      - back_net
    mem_limit: 512m
    pids_limit: 150
    stop_grace_period: 30s
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 20s
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: handoff-lab-api:dev
    user: "10001:10001"
    environment:
      DB_HOST: db
      DB_NAME: handoffdb
      DB_USER: labowner
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - front_net
      - back_net
    ports:
      - "127.0.0.1:18089:8000"
    depends_on:
      db:
        condition: service_healthy
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    mem_limit: 128m
    cpus: 0.5
    pids_limit: 80
    stop_grace_period: 15s
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

networks:
  front_net:
    driver: bridge
  back_net:
    driver: bridge
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 5.7. Boundaries and Trade-offs of the Lab Model

| Component | Implemented | What it does **not** prove |
|---|---|---|
| `api.user` and Dockerfile `USER` | Non-root UID 10001 | Does not protect against all kernel/container escapes |
| `read_only` | Read-only API root filesystem | DB volume remains writable; secret mounts have separate semantics |
| `tmpfs /tmp` | Bounded scratch directory | Not durable storage |
| `cap_drop ALL` | Drops default Linux capabilities on API | Does not replace syscall filtering, app auth, or network controls |
| `no-new-privileges` | Blocks privilege escalation via certain exec paths | Does not stop malicious code from abusing existing privileges |
| `front_net/back_net` | DB isolated on internal backend | API can still egress via `front_net`; Engine admins remain privileged |
| `ports loopback` | Publishes API on loopback per Engine | Does not replace host firewalls; older Docker Engines have L2 caveats |
| `secrets file` | Avoids literal passwords in Compose YAML | Local files / Engine access are not equivalent to a vault |
| `mem_limit/cpus/pids_limit` | Enforces per-container limits where supported | Does not replace capacity planning or OOM monitoring |
| `local logging` | Local log rotation/retention | Does not replace central log collectors or audit retention |
| `pg_data` | PostgreSQL data survives container replacement | Not an off-host backup or PITR |
| `depends_on service_healthy` | Reduces startup race conditions | Does not guarantee runtime reconnects or restart on DB failure |
| `POSTGRES_USER=labowner` | Initializes lab DB/user | **Bootstrap role holds elevated privileges**, unsuitable for production app access |

**Security finding to catch:** The API uses `DB_USER=labowner`, identical to the official image's `POSTGRES_USER`. The official image grants administrative privileges to that bootstrap role. For production, flag this as a **remediation-required finding**: separate bootstrap/admin, migration, and least-privilege app roles; never dismiss the finding simply because the API runs non-root at the OS level.

## 6. Preflight: Verify Engine, Project, and Source Files

### 6.1. Checks Before Creating Resources

From `handoff-sandbox`:

```bash
docker compose version
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker compose -p handoff-sandbox config --quiet
docker compose -p handoff-sandbox config --services
docker compose -p handoff-sandbox config --networks
docker compose -p handoff-sandbox config --volumes
```

Values to confirm:

- `api` and `db` listed under services.
- `front_net` and `back_net` listed under networks.
- `pg_data` listed under volumes.
- No `ports` defined on `db` in the resolved model.
- API publishes `127.0.0.1:18089:8000`.
- Dummy secret file and bootstrap SQL exist with appropriate read permissions for the Engine.

`config --quiet` can pass even if Dockerfile builds fail, secret files are unreadable, the DB stays unhealthy, or application auth is wrong. This is a model preflight, **not a security scan** or runtime test.

Printing the full `docker compose config` can expose sensitive interpolated variables from other environments; **never** paste raw outputs into public tickets or chat. Guard `docker compose config --environment` carefully whenever shell secrets feed interpolation.

### 6.2. Pass the Project Name Explicitly on Every Command

This lab uses example project name:

```text
handoff-sandbox
```

Every command explicitly passes `-p handoff-sandbox` to avoid accidentally acting on a directory-inferred project. If a project with that name already exists on the host, **stop rather than overwriting**; choose a fresh project name and update the runbook accordingly. Changing the project name alters network and volume names.

**Note:** `-p` scopes Compose-managed resources per project, yet it does not isolate **external volumes**, host ports, daemon permissions, or shared secret source files. Inspect the full model to prevent accidental resource sharing.

### 6.3. Conditions Requiring an Immediate Stop During Preflight

Stop and investigate if:

- `docker context show` points to production or an unauthorized remote Engine.
- Any service enables `privileged: true`, host PID/network, or unnecessary `/var/run/docker.sock` mounts.
- The database publishes port `5432` to the host.
- Real secrets appear in Git, Dockerfiles, environments, or logs.
- `pg_data` uses `external: true` or bind mounts a folder containing another project's data.
- It is unclear whether existing volume data belongs to someone else or must be preserved.

Never use `down -v`, `docker volume rm`, or `prune` to resolve these uncertainties.

## 7. Stand Up the Stack and Seed Verification Data

### 7.1. Controlled Startup

```bash
docker compose -p handoff-sandbox up -d --build --wait --wait-timeout 120
docker compose -p handoff-sandbox ps -a
```

`--wait` requires Compose support; on older CLIs, run:

```bash
docker compose -p handoff-sandbox up -d --build
docker compose -p handoff-sandbox ps -a
docker compose -p handoff-sandbox logs --tail=80 api db
```

and wait for containers to reach `healthy` before testing the API. If base images or PyPI packages need downloading, build duration depends on network and cache. Never treat `up` returning 0 as proof that business endpoints are secure.

### 7.2. Verify Liveness and Readiness

Bash/Zsh on a local Docker host:

```bash
curl -i http://127.0.0.1:18089/health/live
curl -i http://127.0.0.1:18089/health/ready
curl -i http://127.0.0.1:18089/notes
```

`/health/live` and `/health/ready` should return 200; `/notes` initially contains `seed-demo-record`.

On PowerShell:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18089/health/live'
Invoke-RestMethod -Uri 'http://127.0.0.1:18089/health/ready'
Invoke-RestMethod -Uri 'http://127.0.0.1:18089/notes'
```

If the Docker context points to a remote Engine, loopback port 18089 resides on the **remote Docker host**, not your laptop. Test internally via:

```bash
docker compose -p handoff-sandbox exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).read().decode())"
```

Never broaden the port binding to `0.0.0.0` merely because your client machine cannot reach a remote Engine's loopback.

### 7.3. Write a Persistent Marker Record

Bash/Zsh:

```bash
curl -i -X POST http://127.0.0.1:18089/notes \
  -H 'Content-Type: application/json' \
  --data '{"note":"HANDOFF-PERSISTENCE-MARKER"}'
```

PowerShell:

```powershell
$body = @{ note = 'HANDOFF-PERSISTENCE-MARKER' } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18089/notes' -ContentType 'application/json' -Body $body
```

Expect HTTP 201 with a PostgreSQL-assigned `id`, then list notes again:

```bash
curl -i http://127.0.0.1:18089/notes
```

The marker should appear in the list. Never enter PII or secrets in demo note payloads; the lab API has no authentication.

### 7.4. Why Must Data Exist Before Cleanup?

A successful `docker compose down` proves nothing on its own about whether data was preserved or destroyed. Writing an API marker lets you verify either branch unambiguously:

- **Retention branch:** `down`, then `up`; the marker must survive.
- **Destruction branch:** solely when approved to **wipe synthetic data**, `down --volumes` removes the volume so the marker disappears after a fresh cluster init.

Never run both branches carelessly in the same workflow. Operators must choose based on **data classification and evidence retention rules**.

## 8. Runtime Review: Gather Evidence Instead of Reading YAML Alone

### 8.1. Snapshot Project-Scoped Resources

```bash
docker compose -p handoff-sandbox ps -a
docker compose -p handoff-sandbox images
docker network ls --filter label=com.docker.compose.project=handoff-sandbox
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
```

Common resource names:

```text
handoff-sandbox_front_net
handoff-sandbox_back_net
handoff-sandbox_pg_data
```

These are examples; actual names come from Engine/Compose, especially if the project changed, uses `external`/`name`, or has overrides. Record exact names and IDs from command outputs rather than assuming them from filenames.

### 8.2. Inspect API Privileges from Container Metadata

Bash/Zsh:

```bash
api_id="$(docker compose -p handoff-sandbox ps -q api)"
printf 'API container id: %s\n' "$api_id"

docker inspect "$api_id" --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadOnly={{.HostConfig.ReadonlyRootfs}} PidsLimit={{.HostConfig.PidsLimit}}'
docker inspect "$api_id" --format \
  'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'
```

**Do not run `inspect` if `api_id` is empty**; inspect `ps -a` and logs to find out why the container wasn't created. PowerShell:

```powershell
$apiId = docker compose -p handoff-sandbox ps -q api
if ($apiId) {
    docker inspect $apiId --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadOnly={{.HostConfig.ReadonlyRootfs}} PidsLimit={{.HostConfig.PidsLimit}}'
    docker inspect $apiId --format 'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'
}
```

Expected API values:

| Field | Expected value | Meaning |
|---|---|---|
| `Config.User` | `10001:10001` | Runs non-root |
| `Privileged` | `false` | Privileged mode disabled |
| `ReadOnly` | `true` | Read-only root filesystem |
| `CapDrop` | Includes `ALL` | Drops default capabilities |
| `SecurityOpt` | Includes `no-new-privileges` | Restricts exec privilege escalation |
| `PidsLimit` | 80 | Caps container process count |

These values prove **applied runtime configuration**, not penetration-test clearance. If the Engine omits a flag or uses a different runtime, document the actual state explicitly.

### 8.3. Verify Effective UID/GID Inside the Process

```bash
docker compose -p handoff-sandbox exec -T api \
  python -c "import os; print('uid=', os.getuid(), 'gid=', os.getgid())"
```

Expected `uid=10001` and `gid=10001` inside the Linux container. Avoid printing secrets, env vars, or internal files.

**Never run `docker compose exec -u root` and then claim the container is secure**: operators holding Docker Engine access can generally override runtime users on `exec`, making Engine/host access its own security boundary.

### 8.4. Verify Ports and Networks

```bash
docker compose -p handoff-sandbox port api 8000
docker compose -p handoff-sandbox ps
docker network ls --filter label=com.docker.compose.project=handoff-sandbox
```

The API port publishes on loopback `18089`; `db` defines **no `ports`** in the model. The following check is expected to find no published host port on `db` and may return non-zero:

```bash
docker compose -p handoff-sandbox port db 5432
```

**Do not let this expected non-zero exit fail a CI pipeline unconditionally.** What needs verification is that `db` is unpublished on the host while `api` reaches `db` over `back_net` DNS.

On Linux Docker Engine versions **older than 28.0.0**, Docker Docs warned that hosts on the same L2 segment could reach ports published to localhost. Hence loopback bindings **do not substitute** for host firewalls, Engine patching, and real-environment network testing.

### 8.5. Verify Mounts and Volumes Without Exposing Secrets

```bash
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
docker volume inspect handoff-sandbox_pg_data
```

If using a different project name, substitute the real volume name from `volume ls`.

`docker inspect <db_id> --format '{{json .Mounts}}'` helps prove PostgreSQL attaches the right volume, yet the output can expose **host paths to secret files and data mountpoints**. Redact sensitive paths and keep only needed metadata in reports. Never print `/run/secrets/db_password` contents into logs or tickets.

### 8.6. CPU/RAM/PID Stats and Logs

```bash
docker compose -p handoff-sandbox stats --no-stream
docker compose -p handoff-sandbox logs --since=10m --tail=80 --timestamps api db
```

`stats --no-stream` captures an **instant snapshot**, not historical peaks. Containers that previously OOM-killed or restarted lose prior peak metrics; production needs persistent metrics retention.

The `local` log driver enforces rotation (`max-size: 5m`, `max-file: 3` in the lab). It caps local disk consumption, **not** replacing central log collection. Once `down` removes containers, Engine access to old container logs is typically lost; export **redacted log evidence** prior to cleanup.

### 8.7. Image Security and SBOM Verification

```bash
docker compose -p handoff-sandbox images
docker image inspect handoff-lab-api:dev \
  --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}}'
```

Record tags, digests, and source revisions for reproducibility. `docker image inspect` **does not scan for CVEs** and **does not verify image signatures**. Subsequent audit steps require an organization-approved scanner (Docker Scout/Trivy/Grype or similar), SBOM/provenance validation, and variant/architecture policy checks.

Never mark "CVE PASS" merely because `docker compose config --quiet` passed. Without a scanner or registry access, mark `NOT TESTED` with an owner and due date rather than asserting absence of vulnerabilities.

## 9. Logging Security Review Findings in a Risk Register

### 9.1. Every Finding Needs Evidence and an Assigned Owner

Example record:

```text
ID: SEC-11
Title: API uses high-privilege PostgreSQL bootstrap role
Asset/service: handoff-sandbox/api -> handoff-sandbox/db
Environment: local training ONLY
Evidence:
  - POSTGRES_USER=labowner
  - DB_USER=labowner
Risk:
  - Copying this pattern to production grants the app overly broad DB rights
Proposed remediation:
  - Separate bootstrap/admin, migrator, and app roles
  - GRANT only SELECT/INSERT/UPDATE/DELETE on required tables
  - Separate schema migration rights from the API
Owner: <assigned DB/platform team>
Severity for production: HIGH
Current lab decision: ACCEPTED ONLY FOR SYNTHETIC DATA
Expiry/review: <enter real review date>
Status: OPEN FOR PRODUCTION HARDENING
```

Moving a finding to `RESOLVED` requires **post-change verification evidence**, not merely claiming "risk acknowledged."

### 9.2. Sample Findings That Must Remain Explicitly Open

| ID | Lab status | Production handover conclusion |
|---|---|---|
| SEC-03/04 | Mutable base tag, no CVE/SBOM scan in lesson | **OPEN**: pin digest, build provenance, scan |
| SEC-07/08 | Non-root API, read-only rootfs, cap-drop | Configuration evidence exists; still requires runtime/security testing |
| SEC-10 | Demo secret file; no hardcoded literal | **OPEN**: secret manager delivery, rotation, file permissions |
| SEC-11 | App uses `labowner` bootstrap role | **HIGH / OPEN** if used in production |
| SEC-12 | HTTP API lacks auth/TLS | **HIGH / OPEN** if exposed beyond the lab |
| SEC-13 | Memory/CPU/PID limits configured | Needs load/capacity testing to avoid OOM from tight limits |
| SEC-15 | Local log rotation configured | **OPEN**: central logs/alerts, retention/audit |
| SEC-16 | Named volume persists data | **OPEN**: backups, restore drill, RPO/RTO |
| SEC-18 | Runbook template provided | Missing real owner and contact paths; must be completed |

**Never declare a "production system secure" using only this sample checklist.** Reviews must evaluate real built images, real code, data classification, access controls, networks, and organizational policies.

## 10. Simulate an Incident Before Handover

A credible runbook benefits from at least one safe fault/recovery test.

### 10.1. Stop the Lab DB

```bash
docker compose -p handoff-sandbox stop db
docker compose -p handoff-sandbox ps -a
```

Check endpoints:

```bash
curl -i http://127.0.0.1:18089/health/live
curl -i http://127.0.0.1:18089/health/ready
```

Expected:

- `/health/live` remains 200 while the Python process stays alive.
- `/health/ready` returns 503 because SQL queries fail.
- API logs record a generic error class without printing DB passwords.
- Docker may mark the API `unhealthy` after consecutive failures, yet **unhealthy does not auto-restart PID 1**.

### 10.2. Restart DB and Verify Data Integrity

```bash
docker compose -p handoff-sandbox start db
docker compose -p handoff-sandbox ps -a
docker compose -p handoff-sandbox logs --tail=50 api db
```

Once the database is healthy:

```bash
curl -i http://127.0.0.1:18089/health/ready
curl -i http://127.0.0.1:18089/notes
```

`HANDOFF-PERSISTENCE-MARKER` must still be listed. The lab app opens a fresh PostgreSQL connection per request; once the DB returns, the API recovers without container recreation. That **does not mean `depends_on` reconnects automatically**; behavior depends on application code.

### 10.3. Why Avoid `kill` in This Review?

`docker compose kill` sends an abrupt kill signal that can force PostgreSQL recovery and raise data risks. For a handover review, controlled `stop`/`start` suffices to demonstrate health and dependency triage without forcing `SIGKILL` (exit 137) on a database.

## 11. Collect Evidence Before Cleanup

### 11.1. Evidence Set to Preserve

| Evidence | Value | Potentially sensitive? |
|---|---|---|
| Docker context / Engine name | Confirms operating target | Host/internal infrastructure names |
| `docker compose ps -a` | Services, health, exit codes, container IDs | Container IDs and metadata |
| Image IDs / digests | Reproduces builds/releases | Internal registry namespaces |
| Network / volume inventory | Ensures right resources kept/deleted | Host mount paths |
| Sanitized service logs | Debugs startup and DB errors | Payloads, tokens, PII if mislogged |
| HTTP smoke test results | Proves endpoints work | Avoid recording production payloads |
| DB data marker / count | Verifies persistence | May contain PII if not synthetic |
| Security risk register | Tracks open findings | May describe system weaknesses |
| Backup artifact / manifest | Needed for restore | **Highly sensitive** for real data backups |
| Runbook version & owner | Reviewed operational guide | Personal contact info per policy |

To save stdout/stderr logs on your **lab machine**:

```bash
docker compose -p handoff-sandbox logs \
  --since=30m --timestamps api db \
  > ./artifacts/service-logs.txt
```

On PowerShell, avoid piping binary data through text pipelines; **logs are text**, yet shell encoding and line endings apply. For formal reports, review and redact outputs before sharing.

**Never** dump raw production `docker inspect` or `docker compose config --environment` outputs into shared folders where secrets or mount paths may leak. Extract needed fields only under proper ACL and retention controls.

### 11.2. Concise Evidence Manifest

```text
Exercise: secure-cleanup-handoff
Project: handoff-sandbox
Docker context: <actual>
Engine name/version: <actual>
Compose version: <actual>
API image ID/digest: <actual>
DB image tag/digest: <actual>
Network IDs: <actual front_net/back_net>
Named volume ID/name: <actual pg_data>
Secret logical name: db_password
Secret value: NEVER RECORD
API /health/ready: PASS/FAIL, timestamp
API /notes marker: PRESENT/MISSING
Security review: <risk register ID>
Logs artifact: <access-controlled path>
Data retention choice: KEEP / DELETE_SYNTHETIC_ONLY
Operator + reviewer: <actual names>
```

Never fill in `PASS`/`PRESENT` prior to running live commands. A manifest records evidence from an **observed environment**, not a blanket guarantee across other Engines.

## 12. Distinguishing Compose Cleanup Commands

### 12.1. Command Scope Matrix

| Command | Primary behavior | Impact on named volume `pg_data` |
|---|---|---|
| `docker compose stop` | Stops containers without removing them | **Preserved** |
| `docker compose start` | Starts existing stopped containers | **Preserved** |
| `docker compose restart` | Restarts existing containers | **Preserved**; skips new configs until recreated |
| `docker compose down` | Removes model service containers and networks | **Preserved** named volumes by default |
| `docker compose down --remove-orphans` | Also removes orphan containers in project | **Preserved** named volumes by default; risk of removing unaudited orphans |
| `docker compose down --volumes` | Removes containers/networks plus declared named volumes and attached anonymous volumes | **DELETES** `pg_data` if project-managed and non-external |
| `docker compose down --rmi all` | Also removes service images | Impacts images/cache; preserves volumes unless `-v` added |
| `docker image rm ...` | Deletes a specific referenced image | Does not delete PostgreSQL volume, though may break other projects |
| `docker volume rm ...` | Deletes a specific volume when authorized | Can cause irreversible data loss |
| `docker system prune -a --volumes` | Global Engine cleanup across multiple types | **Dangerous on shared hosts**; never use for lab cleanup |

Per Docker Docs, `down` removes **service containers** and **project networks** by default, leaving **external volumes/networks** intact. Adding `--volumes` can remove named volumes declared under top-level `volumes` alongside container anonymous volumes.

**Note:** project names do not enforce absolute isolation if a Compose model uses `external: true`, fixed `name`, or shared host bind paths. Always inspect before cleaning up.

### 12.2. Containers, Networks, Images, Volumes, and Build Cache Differ

```mermaid
flowchart TD
    UP["docker compose up"]
    C["Service containers"]
    N["Project networks"]
    V["Named volume<br/>pg_data"]
    I["Images<br/>base + app build"]
    B["Build cache"]
    DOWN["docker compose down"]
    KEEP["Volume retained"]
    UP --> C
    UP --> N
    UP --> V
    UP --> I
    I --> B
    DOWN -->|"remove"| C
    DOWN -->|"remove"| N
    DOWN -->|"default keep"| KEEP
    V --> KEEP
```

`down` does not remove images, named volumes, or build cache by default. That lets you restart the stack later with its database intact.

**Removing containers does not equate to destroying data**: named volumes, image layers/caches, exported host backups/logs, and workspace secret files can all persist.

## 13. Branch A — Stop the Stack While Retaining Data for Handover

This is the **safe default path** whenever sample DB records, evidence, or continued lab work must be preserved.

### 13.1. Verify Before Cleaning Up

```bash
docker context show
docker compose -p handoff-sandbox ps -a
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
docker network ls --filter label=com.docker.compose.project=handoff-sandbox
```

Capture any needed logs and evidence before containers are removed.

### 13.2. Run `down` Preserving the Named Volume

```bash
docker compose -p handoff-sandbox down
```

Verify:

```bash
docker compose -p handoff-sandbox ps -a
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
```

Compose containers and networks should be gone, while `pg_data` remains listed. An empty `ps` output does not mean volumes were deleted.

### 13.3. Restart and Re-Verify the Marker

```bash
docker compose -p handoff-sandbox up -d --wait --wait-timeout 120
```

If the CLI lacks `--wait`, use `up -d` followed by `ps`/logs/endpoints until healthy.

```bash
curl -i http://127.0.0.1:18089/notes
```

**PASS if the marker still exists.** PostgreSQL mounts the existing named volume and skips init SQL because the cluster already exists.

### 13.4. Why Must the Runbook State the Exact Project Name?

If someone accidentally invokes:

```bash
docker compose -p some-other-project up -d
```

Compose creates a **new named volume**, making the DB look "empty" even though data remains safely inside `handoff-sandbox`. Never delete older volumes or restore over them before verifying Engine, project, and volume names.

## 14. Branch B — Controlled, Intentional Destruction of Test Data

Choose this branch only when **every condition** below is met:

1. Target is genuinely a test Docker Engine, not production or a shared host holding someone else's data.
2. Exact project name is `handoff-sandbox` (or the verified name recorded in evidence).
3. `pg_data` is a project-owned named volume, **not** external/shared or a host `PGDATA` bind mount.
4. Data is completely **synthetic**, past retention, and needs no audit or restore.
5. Needed logs, artifacts, and backups have been moved to access-controlled storage per retention rules.
6. The data owner or test lifecycle policy **authorized** destruction.
7. A recovery plan exists in case resource assumptions turn out wrong.

### 14.1. Verify Labels and Mounts Before Destructive Commands

```bash
docker context show
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
docker volume inspect handoff-sandbox_pg_data \
  --format 'Name={{.Name}} Labels={{json .Labels}}'
```

Volume names vary if the project name changed; **do not blindly run `inspect` with a guessed name if `volume ls` differs**. Verify `com.docker.compose.project=handoff-sandbox` and `com.docker.compose.volume=pg_data` labels on the real volume.

If unexpected external/shared details appear, **stop** and escalate to the owner. Never rely on labels alone when models or mounts were altered or Engine privileges are broad.

### 14.2. Destructive Command Reserved Exclusively for Branch B

```bash
# DEMO DATA DESTRUCTION COMMAND — EXECUTE ONLY AFTER
# VERIFYING ALL 7 CONDITIONS ABOVE.
docker compose -p handoff-sandbox down --volumes
```

**This is not the default cleanup command.** It can delete `pg_data` and every note in PostgreSQL. Data is recoverable afterward only from a verified backup, which itself remains subject to retention and disposal policies.

After deletion, inspect volumes:

```bash
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
```

Never conclude "data is irrecoverably destroyed" merely because a volume disappeared: snapshots, backups, dumps, caches, and artifacts may still live elsewhere. Real data requires a **data disposal policy** covering copies, backups, host paths, and legal rules.

### 14.3. Why Avoid Engine-Wide Prune?

`docker system prune -a --volumes`, `docker volume prune`, and `docker builder prune` act **beyond a single project's scope**. On multi-stack developer or CI machines, they can wipe another group's unused resources or critical build caches. Even filtered variants do not remove the need to verify full scope and ownership.

In this lesson:

- Prefer project-scoped `docker compose -p ... down`.
- To delete lab images, list and confirm **exact image IDs/tags** before `docker image rm`.
- To clear build cache, obtain host/CI-runner owner approval per policy; **never** wipe the whole daemon unapproved.
- Never pass `--remove-orphans` mechanically without auditing containers in the project omitted from a newer Compose file.

### 14.4. Cleanup Requires an Audit Record

Post-cleanup log template:

```text
Project: handoff-sandbox
Docker Engine/context: <verified target>
Cleanup mode: KEEP_DATA / DESTROY_SYNTHETIC_DATA
Approved by: <owner or policy>
Command executed: <exact literal command>
Execution UTC: <actual timestamp>
Before: <container/network/volume inventory>
After: <container/network/volume inventory>
Evidence retained at: <ACL/retention location>
Backup retention decision: <keep/delete per policy>
Unexpected residual resources: <list>
Operator signature: <person executing>
```

Cleaning up another team's project requires formal approval; never change `-p` and keep invoking `down -v` until resources vanish.

## 15. Should You Back Up Before Cleaning Up?

### 15.1. Named Volumes Do Not Replace Backups

A named volume protects data across **normal container replacements**, yet offers zero protection against:

- `down --volumes` or `docker volume rm`.
- Disk/host/VM failures, ransomware, or privileged Docker account mistakes.
- PostgreSQL schema corruption or erroneous SQL statements.
- Accidental database/table drops and overwrites while the volume stays mounted.
- Incompatible PostgreSQL major upgrades or untested backups.

Accordingly, whenever handover requires **data recoverability**, obtain proper logical dumps, snapshots, or WAL archives and run a **restore drill on an isolated Engine/project**.

### 15.2. Example Logical Backup of Lab Dummy Data

Run in the test environment **before cleanup**:

```bash
docker compose -p handoff-sandbox exec -T db \
  pg_dump -U labowner -d handoffdb \
  -Fc -f /tmp/handoffdb.dump
```

Copy the **binary file** out of the DB container into the workspace:

```bash
db_id="$(docker compose -p handoff-sandbox ps -q db)"
printf 'DB container id: %s\n' "$db_id"

# Copy only when db_id is non-empty and matches the verified project.
docker cp "${db_id}:/tmp/handoffdb.dump" ./artifacts/handoffdb.dump
```

On PowerShell:

```powershell
$dbId = docker compose -p handoff-sandbox ps -q db
if ($dbId) {
    docker cp "${dbId}:/tmp/handoffdb.dump" "./artifacts/handoffdb.dump"
    Get-FileHash -Path "./artifacts/handoffdb.dump" -Algorithm SHA256
}
```

Bash on Linux/macOS:

```bash
sha256sum ./artifacts/handoffdb.dump
```

Using `docker cp` avoids corrupting binary archives via `stdout` redirection in Windows PowerShell 5.1. Still, **file existence plus SHA-256 does not prove restorability**: test `pg_restore`, schemas, data, provenance, and RPO alignment on a fresh target.

**Never use real production dumps for personal workspace practice** without explicit authorization. `.dump` files may hold passwords, tokens, emails, or sensitive records; enforce encryption, access controls, off-host copies, retention, and deletion policies.

## 16. Handing Over the Operational Runbook

A solid runbook answers **which exact commands apply in which context, what success looks like, who handles failures, and which data must be preserved**. It is never a loose collection of context-free snippets.

### 16.1. `OPERATIONS.md` Template Content

Below is a skeleton for learners to **copy and populate with real observed data**. It is a documentation template, not an automatically generated file.

```text
# OPERATIONS — handoff-sandbox (LAB ONLY)

## Scope
- Module: DEVOPS_DOCKER_COMPOSE
- Environment: local/test only
- Docker context: <fill in>
- Docker Engine/version: <fill in>
- Compose project: handoff-sandbox
- Services: api, db
- Images/digests/source revision: <fill in>
- Data owner: <fill in>
- On-call/contact: <fill in>

## Dependencies
- Docker Compose V2, Linux containers
- Host port 18089 loopback available
- ./secrets/db_password.txt created from dummy lab secret
- ./db/init/001_init.sql exists before first DB bootstrap
- Sufficient CPU, RAM, disk for PostgreSQL

## Preflight (read-only)
docker context show
docker compose version
docker compose -p handoff-sandbox config --quiet
docker compose -p handoff-sandbox ps -a

## Start / build
docker compose -p handoff-sandbox up -d --build --wait --wait-timeout 120

## Verify
docker compose -p handoff-sandbox ps -a
GET http://127.0.0.1:18089/health/live -> expected 200
GET http://127.0.0.1:18089/health/ready -> expected 200
GET http://127.0.0.1:18089/notes -> expected 200
docker compose -p handoff-sandbox logs --tail=80 api db

## Incident triage
1. Verify context/project and image version.
2. Read ps -a and recent logs.
3. Check health metadata and service DNS db:5432.
4. If DB unavailable, inspect DB logs/storage/secret.
5. Do not down -v, prune, rotate password, or delete data as a first response.
6. Escalate to DB/platform/app owner.

## Backup/recovery
- pg_data is persistent but NOT a backup.
- See backup/restore policy, RPO/RTO, and DR exercise <link>.
- Do not restore onto production or source DB as a test.

## Routine stop / retention
docker compose -p handoff-sandbox down
- Expected: containers/network removed; named volume retained.
- Evidence artifacts and secret file remain on host.

## Destruction (requires explicit approval)
- ONLY synthetic data and verified Engine/project/volume labels.
- Owner signs off on scope and evidence retention.
- Then perform documented data-disposal branch, not routine stop.
- Record inventory before/after.

## Release/change
- Review image digest, Compose diff, and security findings.
- Update runbook and secret references together with image revision.
- Apply config changes with controlled up/recreate.
- Run smoke tests, compare metrics, verify persistent data.
- Roll back image/config with DB schema compatibility review.

## Known non-production limitations
- Demo HTTP API lacks auth/TLS.
- DB bootstrap role also used by API.
- No central logging, alerting, off-host backup, or DR assurance.
- Mutable tags/package versions have not been scanned here.
```

Production runbooks must replace placeholders like `<fill in>` with actual internal URLs and policies prior to sign-off.

### 16.2. Documenting Model vs. Runtime Differences Accurately

| Component | Desired in Git | Runtime to verify |
|---|---|---|
| Container user | `user: 10001:10001` | `docker inspect .Config.User` / `os.getuid()` |
| Rootfs | `read_only: true` | `HostConfig.ReadonlyRootfs` |
| Secret source | `./secrets/db_password.txt` | Mount exists/readable; never log secret values |
| Published port | `127.0.0.1:18089:8000` | `docker compose port api 8000`, host firewall |
| DB volume | `pg_data` | Real name/ID, mounts, backup/retention |
| Networks | `front_net/back_net` | Actual attachments and container IDs |
| Image | `handoff-lab-api:dev` | Image ID/digest and build/recreate timestamp |
| Resource limits | `mem_limit/cpus/pids_limit` | Engine HostConfig and stats/alerts |
| Health | `pg_isready` + SQL readiness | `ps`/health/logs and functional tests |

Editing YAML and running `docker compose restart` **does not guarantee** updated runtime configs apply. Changes to ports, users, memory limits, or environment variables require controlled `up`/recreation and metadata re-verification, potentially interrupting active requests.

## 17. Handing Over Ownership and Sign-Off Criteria

### 17.1. Practical RACI Matrix

| Activity | Responsible | Accountable / Approver | Informed |
|---|---|---|---|
| Edit API/code/Dockerfile | Application team | Code reviewer / release owner | Ops / Security |
| Change image/base tag/digest | Build/release team | Security / release gate | App / Ops |
| Provision and rotate secrets | Secret/platform owner | Access policy approver | App / DB |
| DB schema migrations | DB/app owner | Data / release owner | Ops |
| Backup/restore drills | DB/platform team | Data owner | Ops / Security |
| Clean up demo containers | Lab/operator | Project owner | Lab users |
| Destroy test data/volumes | Authorized data owner | Data retention policy/approver | Security / audit |
| Incident response | On-call | Incident commander per severity | System owner |

These roles are **examples** and must be populated with real owners during handover. Never hand off a production system with instructions like "ping whoever wrote the Dockerfile if anything breaks."

### 17.2. Minimum Handover Documentation Bundle

1. **Architecture sketch** — services, ports, networks, volumes, secret flows.
2. **Compose model + Dockerfile/source** — tied to a reviewed commit/version.
3. **Config contract** — every variable, type, default, required status, owner, and sensitivity; no secret values.
4. **Runbook** — preflight, start, verify, deploy/rollback, logs, incident triage, stop/cleanup.
5. **Security review** — SEC-01…SEC-18 marked PASS/FAIL/NOT TESTED with evidence, owners, and residual risks.
6. **Data contract** — storage location/mount/retention, backup/restore, schema migrations, RPO/RTO.
7. **Smoke-test results** — health, SQL, marker/persistence, Docker context, and timestamps.
8. **Cleanup record** — before/after resources, data retention choice, approvals.
9. **Access/escalation contacts** — Engine, DB, secret, and application owners.
10. **Production gaps** — auth/TLS, least privilege, image security, logging/alerting, and DR if unresolved.

Never include real `secrets/db_password.txt` files inside shared handover bundles; hand over **secret names, provisioning sources, and rotation steps**, never raw passwords inside Markdown.

### 17.3. Definition of "Handover Complete"

Merely seeing `docker compose up` work on the author's laptop is insufficient. Handover is complete only when the **receiving engineer**, in an authorized environment, can:

- Identify the right context/project and follow the runbook without guessing `.env` files or volume names.
- Start and verify services using reviewed commands.
- Exercise business endpoints and key failure modes.
- Locate logs, dashboards, and alerts, distinguishing an unhealthy API from a down DB.
- Know when to roll back, back up, restore, and request approvals.
- Know precisely **what must not be deleted** during cleanup.
- Review open risks along with committed owners and target dates.

Open critical/high findings can **block production sign-off** even if lab exercises ran green; never confuse "exercise checklist passed" with "production release approved."

## 18. Deploying Changes and Rolling Back Without Losing Data

### 18.1. Do Not Edit a Tag and Only Run `restart`

Suppose you edit `api/Dockerfile` or change environment variables. `docker compose restart api` restarts the existing container without rebuilding images or updating HostConfig. Follow a structured process:

1. Review code/Compose diffs and the risk register.
2. Build/pull the new image, verifying digest and security scans.
3. Verify backup/rollback compatibility against DB schema.
4. Apply via `docker compose up -d --build` or policy-compliant deploy pipeline.
5. Wait for readiness, run smoke tests, monitor logs and error rates.
6. On failure, perform a **controlled image/config rollback** without deleting `pg_data`.

### 18.2. Code Rollback vs. Data Rollback

If a release runs a migration adding or dropping columns, reverting to the previous image may fail against the updated schema. The named volume keeps DB data intact; `down --volumes` **wipes data**, it is not a rollback.

Plan expand/contract migrations, backward compatibility, backup/restore procedures, and breaking-change approvals. For PostgreSQL major upgrades, follow official `pg_upgrade` or logical dump/restore procedures rather than swapping major image tags onto existing PGDATA directories blindly.

### 18.3. Rotating Secrets After DB Initialization

`POSTGRES_PASSWORD_FILE` guides official-image initialization. Updating the source file after a cluster holds data **does not automatically change** the DB role's password. If the API reads the new password while PostgreSQL expects the old one, readiness fails.

Proper secret rotation updates server-side credentials, client/secret providers, overlap windows, and verification checks — never deleting volumes so PostgreSQL "picks up the file again."

## 19. Troubleshooting During Security Review and Cleanup

| Symptom | Possible explanation | Resolution |
|---|---|---|
| `config --quiet` passes yet API exits | Runtime/secret/DB config error | Inspect `ps -a`, logs, health, startup flow |
| Non-root API cannot read secret | File-backed bind source mode/UID mismatch | Fix mount/permissions; never `chmod 777` |
| Read-only API hits write permission error | App writes to rootfs instead of volume/tmpfs | Direct writes to properly scoped tmpfs or volume |
| API unhealthy while DB healthy | Schema or credential mismatch | Check SQL readiness, API logs, password, init status |
| DB fails to start due to incompatible volume | Wrong project, data dir, or major version | Inspect volume name and backup; do not delete |
| `pg_isready` passes yet SQL fails | Probe doesn't check app role/schema | Test actual SQL; fix grants or migrations |
| `port is already allocated` | Another service holds host port 18089 | Pick an unused port in the test project |
| `port api` displays `0.0.0.0` | Override changed port binding | Inspect resolved config and fix before deploying |
| `pg_data` missing after `down` | Ran `--volumes` or checked wrong Engine/project | Inspect command history, evidence, backups; never overwrite with dummy data |
| API gone after `down` yet volume remains | Expected default behavior | Re-run `up` under the same project/config |
| Only seed data visible after `up` | Used a different project/volume | Verify `-p`, external/mounts, backups; do not assume data loss |
| Logs vanished after `down` | Container-local logs follow container lifecycle | Export sanitized logs before cleanup or use central collector |
| Image tag remains after `down` | `down` preserves images by default | Remove specific images only when unused by other projects |
| Disk still full after `down` | Named volumes, build cache, images, artifacts persist | Inventory by resource type; avoid reckless global prunes |
| `no-new-privileges` yet app compromised | Flag cannot replace auth or code security | Patch app, enforce least privilege, network controls, scans |
| Image has digest yet unverified for CVEs | Digest identifies artifact only | Run scanner/SBOM policy and triage findings |
| `docker compose logs` misses remote logs | Logging driver or dual-logging settings differ | Check logging policy, collector, Engine logs |
| `docker inspect .Mounts` leaks host paths | Sensitive inspect output | Redact prior to sharing; restrict viewers |
| `down --remove-orphans` deleted unexpected container | Same-project orphan absent from current model | Audit `ps -a` and verify ownership first |
| `down --volumes` wiped notes | Destructive cleanup deleted volume | Recover from backup; file incident if unauthorized |
| App DB role is bootstrap superuser | Lab reuses `POSTGRES_USER` | Separate bootstrap, migrator, and app roles in prod |
| Loopback API reachable over LAN on old Engine | Pre-28.0.0 Docker Engine caveat | Upgrade Engine, enforce host firewall/policy, verify directly |
| Switched environment yet secret still dev source | Env contract failed to isolate configs | Separate secret providers; never copy dev credentials |
| `stats` snapshot low despite earlier OOM | Snapshot omits historical peaks | Enable metrics retention; inspect OOMKilled/events |

### 19.1. Least-Destructive Diagnostic Sequence

```bash
docker context show
docker compose -p handoff-sandbox config --quiet
docker compose -p handoff-sandbox ps -a
docker compose -p handoff-sandbox logs --since=15m --tail=100 api db
docker network ls --filter label=com.docker.compose.project=handoff-sandbox
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
```

Before diagnosing why something failed, never lead with `down -v`, `prune`, `docker volume rm`, or enabling `privileged: true`. Gather concrete evidence and fix the actual cause.

## 20. Ordered Short Audit Workflow

```mermaid
flowchart TD
    Start["Stack running / preparing handover"]
    Scope["Identify Engine, project,<br/>resource inventory"]
    Review["Audit ingress, user, caps,<br/>secrets, image, volumes"]
    Verify["Smokes, health + DB marker,<br/>fault recovery"]
    Risk{"HIGH/CRITICAL finding<br/>for target environment?"}
    Fix["Remediate, re-evaluate,<br/>or halt prod handoff"]
    Record["Save redacted evidence<br/>and risk register"]
    Choice{"Must demo data stay?"}
    Keep["Branch A: down,<br/>keep volume"]
    Delete["Branch B: owner approved<br/>down --volumes right project"]
    Runbook["Hand over runbook/owner,<br/>scope + cleanup report"]
    Start --> Scope --> Review --> Verify --> Risk
    Risk -->|"Yes"| Fix --> Review
    Risk -->|"No/resolved"| Record --> Choice
    Choice -->|"Yes or unsure"| Keep --> Runbook
    Choice -->|"No, deletion approved"| Delete --> Runbook
```

**Looping back to Review after Fix** prevents the habit of "tweaking one flag and signing off," when that tweak might inadvertently break permissions, healthchecks, or resource limits.

## 21. Final Pre-Handover Checklist

### A. Security and Runtime Verification

1. [ ] Correct Docker context/Engine confirmed; never production by mistake.
2. [ ] Unique project name recorded clearly in the runbook.
3. [ ] All images, tags, digests, and build sources recorded.
4. [ ] CVE/SBOM/provenance checked or explicitly marked **NOT TESTED**.
5. [ ] API bound to loopback/test interface; DB publishes no host port.
6. [ ] Network attachments inspected; external/shared resources listed.
7. [ ] Non-root API user and `Privileged=false` verified at runtime.
8. [ ] `CapDrop`, `SecurityOpt`, and `ReadOnlyRootfs` match design intent.
9. [ ] No Docker socket/host mounts or unneeded capabilities.
10. [ ] Secrets absent from images, Git, CLI args, and logs; sources/permissions verified.
11. [ ] App DB role is least-privilege, or an explicit finding logs bootstrap role usage.
12. [ ] Resource limits/healthchecks tested with appropriate monitoring.
13. [ ] API, DB, and smoke tests pass; safe runtime fault rehearsed.
14. [ ] Unauthenticated/unencrypted demo HTTP API never exposed publicly.

### B. Data and Resource Cleanup

15. [ ] Actual named volume and owner verified; never confused with external volumes.
16. [ ] Verified data marker survives restart/down-up when retention is needed.
17. [ ] Backup/restore policy documented whenever data requires recovery.
18. [ ] Necessary logs and evidence collected and redacted.
19. [ ] Explicitly chose **KEEP_DATA** or **DESTROY_SYNTHETIC_ONLY**.
20. [ ] Documented data-deletion approval obtained before using `--volumes`.
21. [ ] No unauthorized global pruning on shared hosts.
22. [ ] Post-cleanup inventory verified across containers, networks, volumes, and images.
23. [ ] Host secrets/artifacts/backups managed under separate retention policies.
24. [ ] Cleanup never mistaken for production rollback or disaster recovery.

### C. Handover and Accountability

25. [ ] Complete runbook covers preflight/start/verify/logs/stop/rollback.
26. [ ] Config contract and secret provisioning steps documented **without exposing values**.
27. [ ] Clear owner, on-call escalation, and RACI defined.
28. [ ] Risk register tracks evidence, severity, owner, status, and due/review dates.
29. [ ] Receiver executed the runbook at least once in an authorized environment.
30. [ ] Sign-off/limitations recorded; never declare production-ready with blocking findings open.

## 22. Self-Check Exercises and Scenario Questions

### Question 1 — Healthy containers equal secure stack?

`docker compose ps` shows API and DB healthy. Is that enough for production sign-off?

**Answer:** No. Health measures runtime availability, not secrets hygiene, auth, TLS, privileges, image provenance, CVEs, backups, DR, or runbooks.

### Question 2 — Does `read_only` rootfs lock the data volume?

API sets `read_only: true`. Does this render PostgreSQL's `pg_data` read-only?

**Answer:** No. That applies only to the API container's root filesystem. PostgreSQL runs in another service with its own volume mount and write permissions.

### Question 3 — Does non-root make `cap_drop` unnecessary?

API sets `USER 10001`. Can we skip reviewing Linux capabilities?

**Answer:** No. Non-root is one layer; dropping capabilities and enabling `no-new-privileges` further constrains privileges as appropriate.

### Question 4 — Docker socket inside API

A developer mounts `/var/run/docker.sock` into the API to invoke Docker CLI. What is the risk?

**Answer:** The process can control the Docker daemon over the socket, escaping container isolation and impacting the host and sibling containers. Avoid this; use dedicated evaluated architectures only when truly necessary.

### Question 5 — Are localhost ports always local-only?

Does `127.0.0.1:18089:8000` narrow ingress? Does it replace firewalls and Engine policies?

**Answer:** It narrows exposure on modern Engines, yet does not replace firewalls or Engine security; Docker Docs note that pre-28.0.0 versions allowed L2-adjacent hosts to reach localhost-published ports under certain conditions.

### Question 6 — DB publishes no ports, yet API connects?

`db` declares no `ports`, so how does API still query `db:5432`?

**Answer:** API and DB share `back_net`, allowing internal connections via service DNS and container ports. `ports` controls only host publishing.

### Question 7 — Does internal `back_net` block API Internet access?

`back_net.internal=true`, yet API also joins `front_net`. Can we guarantee API has zero outbound Internet access?

**Answer:** No. API retains an outbound path via `front_net`. Enforce proper egress firewalls/policies or Engine isolation when handling sensitive workloads.

### Question 8 — Do YAML ACLs guarantee file-backed secret permissions?

You set `mode: 0400` on a file-based secret assuming every Compose Engine sets owner/group accordingly. Is that guaranteed?

**Answer:** No. File-backed secrets rely on bind mounts that limit `uid/gid/mode` remapping. Verify actual permissions per platform without resorting to `chmod 777`.

### Question 9 — Running the app as `POSTGRES_USER`?

The API reuses the official PostgreSQL image's `POSTGRES_USER`. Why is this a finding?

**Answer:** That is a high-privilege lab bootstrap role; production must split least-privilege app roles, admin roles, and migrator roles via explicit `GRANT`/`REVOKE`.

### Question 10 — Does an image digest mean zero CVEs?

`docker image inspect` outputs an image ID/digest. Can we mark SEC-04 PASS?

**Answer:** No. Digests identify artifacts, not CVE scans, SBOMs, signatures, or provenance verification.

### Question 11 — Stop DB: live vs. ready differ?

After `docker compose stop db`, `/health/live` returns 200 while `/health/ready` returns 503. Is that expected?

**Answer:** Yes. The API process remains alive yet cannot serve DB-backed traffic. Marking a container `unhealthy` does not automatically make Docker Engine restart PID 1.

### Question 12 — Does `down` erase named volumes?

Does `docker compose -p handoff-sandbox down` delete `pg_data` by default?

**Answer:** No. Named volumes persist by default; confirm via `docker volume ls` and restart to see markers intact.

### Question 13 — When to use `down --volumes`?

You just want to pause the lab until tomorrow. Should you run `down --volumes`?

**Answer:** No. That can wipe `pg_data`. Use plain `down` (or `stop`) when keeping data.

### Question 14 — Purging expired synthetic data?

Once deletion is approved, can you skip checks and run `down --volumes` solely because you recognize the project name?

**Answer:** No. Always verify Engine, project, volume ownership, synthetic-only status, evidence/backup retention, and approvals before running the destructive branch.

### Question 15 — Does global prune respect project scope?

You run `docker system prune -a --volumes` to clean up one project on a multi-team host. Is that safe?

**Answer:** No. Pruning targets unused resources Engine-wide rather than scoping itself safely to one Compose project.

### Question 16 — Why collect logs before cleanup?

`down` removes containers; afterward, can `docker compose logs --tail=all` always recover prior container stdout/stderr?

**Answer:** No. Local container logs follow container lifecycle and rotation limits; ship to a central collector or export redacted evidence prior to cleanup.

### Question 17 — Only seed data visible after `down`/`up`

The marker disappeared after `down`/`up`. Did `down` definitely wipe the data?

**Answer:** Not necessarily. You may have targeted another project/context, mounted a different volume, run `down -v` earlier, or initialized a different data dir. Inspect IDs and volumes before concluding.

### Question 18 — Editing YAML and running `restart` only

You changed `mem_limit`, `user`, or `ports`, then ran `docker compose restart api`. Did the new HostConfig take effect?

**Answer:** Usually no. Containers generally require recreation via `up` or deploy pipelines to pick up updated settings; verify via `docker inspect`.

### Question 19 — Rotating DB password by editing only the file

You updated `db_password.txt` on an already initialized PostgreSQL volume, and API readiness began failing. Why?

**Answer:** Updating the file secret does not rotate the database server role's password; perform coordinated server/client rotation without deleting the volume.

### Question 20 — Is a dump file enough to sign an RTO guarantee?

The team has `handoffdb.dump` and a SHA-256 hash without having run a restore drill. Can they commit to a 30-minute RTO?

**Answer:** No. Checksums validate file integrity against a trusted manifest, not actual restore execution or app readiness; rehearse restores in isolation and time them.

### Question 21 — Receiver cannot execute the runbook

The author insists "it starts fine on my machine," yet the on-call engineer lacks context, secret sources, or rollback commands. Is handover done?

**Answer:** No. Finish the runbook, config contract, ownership, access grants, and a hands-on handover rehearsal in an authorized environment.

### Question 22 — Can a High finding be waived because lab tests passed?

Security review catches an unauthenticated plain-HTTP public API, though CRUD tests pass. Can you sign off production-ready?

**Answer:** No. Functional passes never erase security findings. Remediate or apply approved mitigations and re-verify before clearing the production release gate.

---

## References

- [Docker Docs — Compose Specification: services/container configuration](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Compose Container Specification: user, cap_drop, read_only, security_opt, mem_limit, tmpfs, logging](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Compose secrets and per-service secret grants](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose secrets uid/gid/mode and file-backed bind source limits](https://docs.docker.com/reference/compose-file/container-spec/#secrets)
- [Docker Docs — Docker Compose down, --remove-orphans, --rmi, and --volumes](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Docker Compose up and --wait](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Docker Compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — Docker Compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — Docker Compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/)
- [Docker Docs — Compose networking and service DNS](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Docker port publishing and localhost caveats on older Engines](https://docs.docker.com/engine/network/port-publishing/)
- [Docker Docs — Docker bridge networking and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- [Docker Docs — Docker volumes and persistence](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Control startup order / service_healthy](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Logging drivers / local driver and retention](https://docs.docker.com/engine/logging/drivers/local/)
- [Docker Docs — Docker Scout CVE analysis](https://docs.docker.com/scout/explore/analysis/)
- [Docker Docs — Docker container security](https://docs.docker.com/engine/security/)
- [PostgreSQL 17 Docs — Roles and privileges](https://www.postgresql.org/docs/17/user-manag.html)
- [PostgreSQL 17 Docs — pg_dump / logical backup](https://www.postgresql.org/docs/17/app-pgdump.html)
- [PostgreSQL 17 Docs — pg_restore / verify restore](https://www.postgresql.org/docs/17/app-pgrestore.html)
- [Psycopg 3 Docs — Parameter binding](https://www.psycopg.org/psycopg3/docs/basic/params.html)

**Remember:** a Docker Compose stack is genuinely ready for handover only with **runtime security evidence**, **properly scoped cleanup choices**, and **a runbook the receiving operator can actually execute**. Verify Engine/context, project, ports, networks, users, capabilities, secrets, image provenance, health, logs, and named volumes; log findings with owners and severities rather than assuming "Up" means "Secure." Use `docker compose -p <project> down` to stop/remove containers and networks **while preserving named volumes**; run `down --volumes` solely when purging **approved synthetic test data** after verifying real volume identity and exporting evidence. Never prune an entire host to clean up one project, never write passwords into reports, and never sign off production-ready while critical unresolved risks remain open.
