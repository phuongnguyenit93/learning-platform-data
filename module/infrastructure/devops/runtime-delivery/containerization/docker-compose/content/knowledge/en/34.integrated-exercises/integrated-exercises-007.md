# Running Two Independent Projects and Proving No Port or Data Collision

In the **Integrated Exercises** chapter of module **DEVOPS_DOCKER_COMPOSE**, an essential skill is using **the same Docker Compose model** to run **two independent environments on the same Docker host**. For instance, a team may need two integration-test stacks for two source branches, or a dev machine may stand up two API + database pairs side by side. Both projects declare services named `api` and `db`; both share the same image, network key `backend`, and volume key `db_data`. How do you ensure they never fight over host ports, never write to the same PostgreSQL data directory, and never read each other's data?

This is an integrated exercise covering **project names, services, networks, named volumes, port publishing, environment interpolation, secrets, healthchecks, dependencies, and container lifecycles**. It includes a small PostgreSQL-backed HTTP application, two release environment files, and an observable test sequence using Docker CLI, HTTP, and SQL.

**Outcomes you must prove, not merely claim:**

1. Both Compose projects exist **simultaneously** with their own `api` and `db` services.
2. The first API publishes only `127.0.0.1:18081`, and the second publishes only `127.0.0.1:18082`; PostgreSQL publishes no host port. Neither project **contends for the same host IP + port + protocol tuple**.
3. Both projects create **distinct named volumes** for `db_data`, **distinct networks** for `backend`, and properly labeled containers.
4. The same business key `shared-check` is written with **two different values**: `blue-owned` in Blue, `green-owned` in Green. Both HTTP **and** direct SQL must confirm each project reads back **only its own value**.
5. Stopping or recreating one project's API does not disrupt the other project; `down` on one project does not delete its data volume by default.
6. Separate secret source files are provided via file-backed Compose secrets; database passwords never appear in environment variables or HTTP responses.
7. Misconfigurations (two projects picking the same host port or pointing to the same named volume) are caught **before any harmful action runs**.

> **Distinguish three concepts:** two projects isolated in **resource naming and Compose lifecycle** do not form two security-hardened hosts. They still share the Docker Engine, host filesystem, kernel, image cache, and anyone with host admin access. This lab proves **no port or data collisions under its configuration**, without claiming a security boundary against privileged Docker users.

## 1. Objectives, Grading Criteria, and System Map

### 1.1. Scenario Context

A development team wants to run two integration-test environments side by side:

- **Blue:** API/DB stack for test branch A; accessed from the host via `http://127.0.0.1:18081`.
- **Green:** API/DB stack for test branch B; accessed from the host via `http://127.0.0.1:18082`.
- Both use **the same `compose.yaml` and the same API image** to eliminate unnecessary configuration drift.
- Each project gets its own **project name**, environment file, and PostgreSQL volume; services **inside each project** still address `db:5432`.
- Blue and Green use **different** DB passwords, sourced from separate host secret files.

### 1.2. Architecture Diagram

~~~mermaid
flowchart TB
    HOST["Docker host / Docker Desktop VM"]
    USER["Host client / curl"]
    BLUEPORT["127.0.0.1:18081"]
    GREENPORT["127.0.0.1:18082"]
    subgraph BLUE["Project: labblue"]
        APIB["api:8000"]
        DBB[("db:5432<br/>labblue_db_data")]
        NETB["labblue_backend"]
        APIB -->|"DB_HOST=db"| NETB
        NETB --> DBB
    end
    subgraph GREEN["Project: labgreen"]
        APIG["api:8000"]
        DBG[("db:5432<br/>labgreen_db_data")]
        NETG["labgreen_backend"]
        APIG -->|"DB_HOST=db"| NETG
        NETG --> DBG
    end
    USER --> BLUEPORT --> APIB
    USER --> GREENPORT --> APIG
    HOST --- BLUE
    HOST --- GREEN
~~~

Across **two distinct user-defined networks**, service name `db` resolves strictly within the network a container belongs to. `labblue` has a `db` service and `labgreen` also has a `db` service, yet Blue's API attaches only to `labblue_backend` while Green's API attaches only to `labgreen_backend`. You do not need to change `DB_HOST` to `labblue-db-1` or pin container IPs; Compose service-name DNS is far easier to maintain.

### 1.3. Verifiable PASS/FAIL Criteria

| Check | PASS Condition | FAIL Signal |
| --- | --- | --- |
| Project identity | Both `labblue` and `labgreen` appear in `docker compose ls`/labels | Two `up` runs hit the same project because `-p` was omitted |
| API host ports | Blue 18081, Green 18082, both bound to `127.0.0.1` | Both bind 18081, or an API accidentally binds `0.0.0.0` |
| DB ports | No host port binding for `db:5432` | Compose `ports: ["5432:5432"]` on both DBs |
| Named volumes | `labblue_db_data` differs from `labgreen_db_data` | Both DBs share a volume name, bind path, or external volume |
| Networks | `labblue_backend` differs from `labgreen_backend` | Unwanted shared network; API attached to both |
| Credentials | Two distinct secret source files, no plaintext in logs | Both projects accidentally share the same secret file |
| Blue data | `shared-check → blue-owned` via HTTP and SQL | Blue returns `green-owned` or key missing |
| Green data | `shared-check → green-owned` via HTTP and SQL | Green returns `blue-owned` or shares DB |
| Lifecycle | Stopping Blue API leaves Green returning HTTP 200; re-upping Blue preserves data | Stopping/cleaning Blue breaks Green or loses data |
| Destructive safety | Never run `down --volumes` on projects with data to keep | Accidentally deleting a PostgreSQL volume in the wrong project |

**Seeing four running containers is not enough to PASS.** Two API containers can both return HTTP 200 while pointing at one shared database, or have separate DB volumes while binding an unauthorized public address. Gather evidence for **every property**.

## 2. Compose Project Names Are the Foundation of Independence

Docker Compose groups a deployment's services and resources into a **project**. You can specify the project via the CLI `-p` flag or other naming sources per Compose precedence rules.

In this exercise, pass **`-p` on every command** so behavior never depends on the directory name:

~~~bash
docker compose -p labblue --env-file env/blue.env config
docker compose -p labgreen --env-file env/green.env config
~~~

### Same Service Keys, Different Containers

Both rendered models declare:

~~~yaml
services:
  api:
    # ...
  db:
    # ...
~~~

Yet `labblue` and `labgreen` receive **distinct resource identities**. Compose-generated container names often look like `labblue-api-1`, `labgreen-api-1`, and similarly for `db`; exact formatting depends on the CLI/runtime, so **use labels and `docker compose ps` rather than guessing container names**.

### When Does Automatic Namespacing Break Down?

Review these fields carefully:

| Configuration | Impact Across Two Projects |
| --- | --- |
| `volumes: db_data: {}` | Each project gets its own named volume, e.g., `labblue_db_data` and `labgreen_db_data`. |
| `networks: backend: {}` | Each project gets its own user-defined network. |
| `container_name: app_fixed` | Both try to claim one global name, causing a conflict and blocking scaling. |
| `volumes.db_data.name: shared_pgdata` | An explicit volume name **is not prefixed by project**; both may unintentionally share data. |
| `volumes.db_data.external: true` | Both projects may attempt to share one external volume. |
| `networks.backend.name: shared_backend` | Both may attach to one global network, widening communication scope. |
| `./dbdata:/var/lib/postgresql/data` | Using the **same host folder** for both DBs bypasses project-name separation. |
| `ports: ["127.0.0.1:18081:8000"]` in both | Project name does not namespace host ports: **socket collision**. |
| `network_mode: host` | Bypasses Compose bridge namespaces and port mapping; unsuitable here. |

Independence therefore relies on **both project naming and resource design**. `-p` alone cannot resolve colliding host ports, shared bind paths, or external resources.

### Avoid Hardcoding Top-Level `name:` in the Lab Compose File

Even if `compose.yaml` sets `name: shared-lab`, passing `-p labblue`/`-p labgreen` normally overrides top-level `name`. Still, to avoid confusion, **the lab intentionally omits top-level `name`** and passes `-p` explicitly everywhere. Never run two bare `docker compose up` commands in the same directory, as both hit the same default project.

## 3. Host Ports: Why Do Both APIs Need Different Numbers?

Blue and Green API containers **can both listen on port 8000 internally** because each container has its own network namespace. Blue and Green PostgreSQL containers can likewise both listen on port 5432 internally.

Only when **publishing to the host** must Docker Engine allocate a unique host IP/port/protocol tuple. The lab chooses:

~~~text
Project labblue:
  host 127.0.0.1:18081 → api container port 8000
  host (unpublished)     → db container port 5432

Project labgreen:
  host 127.0.0.1:18082 → api container port 8000
  host (unpublished)     → db container port 5432
~~~

**You do not need to change internal container ports to 8001/8002.** Keeping internal port `0.0.0.0:8000` constant lets both projects reuse the exact same Dockerfile, image, and config while interpolating only the host mapping.

### Why Bind `127.0.0.1`?

- Restricts demo endpoint reachability to the host loopback (on platforms/Engines honoring that binding).
- Avoids exposing an API **lacking authentication and TLS** across the LAN.
- Suits integration tests running on the same Docker host.

Never treat loopback binding as absolute security, especially with remote Docker Engines, older Engine caveats, or custom host networking. Access from other machines requires a reverse proxy, TLS, firewalling, and authentication per policy.

### Different Ports Can Still Collide

If another process or container **from a different project** already binds `127.0.0.1:18082`, Green cannot publish that port. Two projects do not reserve port ranges just because their names differ. Inspect listeners on the target Engine and pick free ports cleanly—never stop or delete someone else's containers to grab a port.

## 4. Lab Structure

We will create this layout **as an educational exercise**:

~~~text
compose-two-projects-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── db/
│   └── init/
│       └── 001-schema.sql
├── env/
│   ├── blue.env
│   └── green.env
└── secrets/
    ├── blue_db_password.txt
    └── green_db_password.txt
~~~

Prerequisites:

- Docker Engine or Docker Desktop running Linux containers.
- Docker Compose CLI v2 supporting `--env-file`, `-p`, and healthcheck dependencies.
- Images `python:3.12-slim` and `postgres:16-alpine` pullable or pre-cached.
- Python + `psycopg[binary]` installed into the API image via Dockerfile.
- A Docker Engine where you are authorized to create containers, networks, named volumes, and bind two host ports.
- Examples use a POSIX shell; adjust quoting/commands for PowerShell while keeping `docker compose` and HTTP logic identical.

Run all commands from the **root directory** containing `compose.yaml`. If targeting a remote Engine, remember host ports bind on **the daemon's machine**, not automatically on your laptop, and bind-mounted source/secret files resolve in that context.

### 4.1. Create Two Distinct Secret Source Files

Create two **single-line, non-empty** files with **two different lab passwords**:

~~~text
secrets/blue_db_password.txt
secrets/green_db_password.txt
~~~

Use a safe generator or secret manager, never reusing real credentials. Never put passwords into command history, chats, source code, image layers, or logs. Add `secrets/` to `.gitignore` if inside a Git repo.

**In the lab**, each project's API and DB receive that **project's own** file-backed secret `db_password`. Sharing container path `/run/secrets/db_password` while pointing to different host source files is completely valid. This **is not host-level security isolation**: both files reside on the same host filesystem and remain accessible to Docker/host admins.

Note that file-backed Compose secrets have UID/GID/mode limitations across platforms because they rely on bind mounts. To keep the lab simple without forcing world-readable secrets, the sample Python API runs as the image's default user; **production must design non-root execution, proper secret delivery/permissions, and least-privilege DB roles**. Never apply `chmod 777` to a secret as a quick fix.

### 4.2. Two Env Files for Compose Interpolation

`env/blue.env`:

~~~dotenv
HOST_PORT=18081
PROJECT_LABEL=blue
SECRET_SOURCE=./secrets/blue_db_password.txt
~~~

`env/green.env`:

~~~dotenv
HOST_PORT=18082
PROJECT_LABEL=green
SECRET_SOURCE=./secrets/green_db_password.txt
~~~

Three variables with distinct roles:

| Variable | Used Where? | Effect |
| --- | --- | --- |
| `HOST_PORT` | `services.api.ports` | Selects a distinct host port for each API. |
| `PROJECT_LABEL` | `services.api.environment` | Returns a non-secret demo label identifying which API handled the request. |
| `SECRET_SOURCE` | `secrets.db_password.file` | Selects a **separate** secret source file per project. |

`--env-file` supplies **Compose interpolation values**, not automatic container environment variables. `HOST_PORT` and `SECRET_SOURCE` do not enter the API's `os.environ`. Only `PROJECT_LABEL` and explicit DB variables are passed via `environment`.

**Precedence note:** variables exported in your shell override `--env-file`. If `HOST_PORT=18081` is exported in your shell, `--env-file env/green.env` may still resolve 18081. Always inspect the **effective config** for both Blue and Green before `up`.

## 5. Database Schema: Identical Structure, Independent Data

`db/init/001-schema.sql`:

~~~sql
CREATE TABLE IF NOT EXISTS records (
    record_key text PRIMARY KEY,
    value text NOT NULL CHECK (length(value) BETWEEN 1 AND 120),
    created_at timestamptz NOT NULL DEFAULT now()
);
~~~

Intentionally simple table:

- `record_key` is the business key. Both projects will write **the same `record_key=shared-check`**.
- `value` is a short string that must read back per project.
- The primary key prevents **two duplicate keys inside the same database**.
- The length constraint prevents empty or oversized strings (in PostgreSQL).
- No table or volume holds shared data in this lab config.

**Important:** the official PostgreSQL image runs scripts in `/docker-entrypoint-initdb.d` only when PGDATA is **uninitialized**. Once Blue has a named volume, editing the SQL file and running `docker compose restart db` **will not apply schema migrations**. Real schema changes require versioned migrations and backups—never run `down --volumes` as an upgrade method.

### Named Volumes Preserve State Across Recreates

With top-level Compose:

~~~yaml
volumes:
  db_data: {}
~~~

project `labblue` gets its own volume (typically `labblue_db_data`), and `labgreen` gets its own (`labgreen_db_data`). Both mount at the same **container path** `/var/lib/postgresql/data`, yet they are **two separate volumes** with no shared filesystem state.

Named volumes survive default `docker compose down`. Deleting volumes with `down --volumes` or similar commands can permanently erase PostgreSQL data; always maintain backups and verify the target project before any destructive operation.

## 6. API Image: One Image Shared Across Both Projects

`api/requirements.txt`:

~~~text
psycopg[binary]==3.2.3
~~~

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

Both projects run **the same `compose-two-projects-api:1.0` image**, while each container receives a distinct `PROJECT_LABEL` and secret file via Compose. Neither DB passwords nor host ports are baked into the image.

**Why not build separate Blue and Green images?** The exercise aims to prove **same artifact, different project context → isolated resources**. Differences belong in `-p`, environment variables, secrets, and volumes—not duplicate codebases or images.

In the lab, the Dockerfile uses the base image's default user to avoid platform permission friction with file-backed secrets. Production should use a **non-root user**, appropriate writable dirs, proper secret ownership/modes, and extra hardening. This is a Compose learning example, not a fully hardened production Dockerfile.

### 6.1. Python HTTP API with PostgreSQL

Contents of `api/app.py`:

~~~python
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import psycopg
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row


DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "appdb")
DB_USER = os.environ.get("DB_USER", "demo")
PASSWORD_FILE = os.environ.get(
    "DB_PASSWORD_FILE", "/run/secrets/db_password"
)
PROJECT_LABEL = os.environ.get("PROJECT_LABEL", "unknown")
KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")


def connect_db():
    # Read from secret file on each connection; never log credentials.
    password = Path(PASSWORD_FILE).read_text(
        encoding="utf-8"
    ).strip()
    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=password,
        connect_timeout=3,
        row_factory=dict_row,
    )


def record_public(row):
    return {
        "record_key": row["record_key"],
        "value": row["value"],
    }


def count_records():
    with connect_db() as conn:
        row = conn.execute(
            "SELECT count(*) AS total FROM records"
        ).fetchone()
    return row["total"]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format_string, *args):
        # Avoid logging raw URLs, headers, bodies, and secrets.
        pass

    def send_json(self, status, data):
        payload = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("invalid Content-Length") from exc
        if not 0 < length <= 1024:
            raise ValueError("body must be 1..1024 bytes")
        try:
            obj = json.loads(
                self.rfile.read(length).decode("utf-8")
            )
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("invalid JSON") from exc
        if not isinstance(obj, dict):
            raise ValueError("expected JSON object")
        return obj

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/health":
                # Verify SQL/table exists, not merely DB TCP port.
                total = count_records()
                self.send_json(
                    200,
                    {"status": "ok", "project": PROJECT_LABEL,
                     "db_readable": True, "record_count": total},
                )
                return

            if path == "/info":
                self.send_json(
                    200,
                    {"project": PROJECT_LABEL,
                     "service": "api",
                     "db_host": DB_HOST,
                     "record_count": count_records()},
                )
                return

            prefix = "/records/"
            if path.startswith(prefix):
                key = unquote(path[len(prefix):])
                if not KEY_PATTERN.fullmatch(key):
                    self.send_json(400, {"error": "invalid_key"})
                    return
                with connect_db() as conn:
                    row = conn.execute(
                        "SELECT record_key, value FROM records "
                        "WHERE record_key = %s",
                        (key,),
                    ).fetchone()
                if row is None:
                    self.send_json(404, {"error": "not_found"})
                else:
                    self.send_json(
                        200, {"project": PROJECT_LABEL,
                              **record_public(row)}
                    )
                return

            self.send_json(404, {"error": "route_not_found"})
        except (psycopg.Error, OSError, RuntimeError):
            self.send_json(503, {"error": "database_unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/records":
            self.send_json(404, {"error": "route_not_found"})
            return
        try:
            obj = self.read_json_body()
            key = obj.get("record_key")
            value = obj.get("value")
            if not isinstance(key, str) or not KEY_PATTERN.fullmatch(key):
                raise ValueError("invalid record_key")
            if (
                not isinstance(value, str)
                or not 1 <= len(value) <= 120
            ):
                raise ValueError("value must be 1..120 characters")

            with connect_db() as conn:
                row = conn.execute(
                    "INSERT INTO records (record_key, value) "
                    "VALUES (%s, %s) RETURNING record_key, value",
                    (key, value),
                ).fetchone()
            self.send_json(
                201, {"project": PROJECT_LABEL, **record_public(row)}
            )
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
        except UniqueViolation:
            self.send_json(409, {"error": "record_key_exists"})
        except (psycopg.Error, OSError, RuntimeError):
            # Never return raw DB errors or DSN/credentials to clients.
            print("Database operation failed", file=sys.stderr,
                  flush=True)
            self.send_json(503, {"error": "database_unavailable"})


if __name__ == "__main__":
    print("API started for project=" + PROJECT_LABEL, flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

### 6.2. Why Can This Example Prove Data Separation?

**There is only one PostgreSQL read/write path**: `POST /records` inserts into the DB pointed to by `DB_HOST=db`, and `GET /records/<key>` reads by key from it. Both APIs run identical code/images, attached to **two separate networks** and given distinct password files. Writing the same `record_key` with two distinct `value`s and reading back via both HTTP and SQL in each DB provides strong empirical proof they do not share a table or volume at test time.

**`PROJECT_LABEL` alone is not independent proof.** A misconfigured Blue app pointing at Green's DB would still print `"project": "blue"`. Always verify **record values, direct SQL, and volume mounts/labels**.

**Security limits:** This demo API lacks user authentication, rate limiting, TLS, authorization, and full tracing. Run it strictly on host loopback in the lab, never exposed to the Internet. The official image's PostgreSQL role `demo` holds cluster admin privileges to simplify setup; production must separate DB admin roles from least-privilege app roles.

## 7. Complete Compose YAML: One File, Resources Scoped Per Project

Contents of `compose.yaml`:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "demo"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./db/init/001-schema.sql:/docker-entrypoint-initdb.d/001-schema.sql:ro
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
    image: compose-two-projects-api:1.0
    build:
      context: ./api
    init: true
    environment:
      PROJECT_LABEL: "${PROJECT_LABEL:?set PROJECT_LABEL}"
      DB_HOST: "db"
      DB_PORT: "5432"
      DB_NAME: "appdb"
      DB_USER: "demo"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    ports:
      - "127.0.0.1:${HOST_PORT:?set HOST_PORT}:8000"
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
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
      interval: 5s
      timeout: 4s
      retries: 12
      start_period: 5s
    stop_grace_period: 15s

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: "${SECRET_SOURCE:?set SECRET_SOURCE}"
~~~

**Key design choices:**

- **No top-level `name:` and no `container_name:`.** `-p` sets the project and Compose generates unique container names per project.
- **No explicit `name:` or `external: true` on `backend` or `db_data`.** Compose therefore scopes resource identities per project.
- **Only `api` has `ports`**, bound to loopback with the host port interpolated from the env file. Internal API container port is **8000** in both projects.
- `db` has **no `ports`**; APIs connect over Docker DNS `db` on internal port 5432.
- `db_password` shares the same logical name and in-container target, yet `SECRET_SOURCE` points to different files for Blue and Green. PostgreSQL reads `POSTGRES_PASSWORD_FILE`, and the Python API reads `DB_PASSWORD_FILE`.
- `db_data` is a durable project-scoped named volume. The read-only init SQL bind mount **is intentionally shared** because it holds **schema code**, not mutable runtime data.
- `depends_on.condition: service_healthy` coordinates startup order without guaranteeing the DB stays healthy forever. The API healthcheck queries SQL to confirm the schema is readable.
- `init: true` provides basic signal/zombie reaping; real single-process APIs still need graceful-shutdown testing.
- `build:` supports the initial build; when starting both projects, we pass `--no-build` so **we never accidentally rebuild the shared image tag from modified context**.

### 7.1. Why Doesn't This YAML Share Data?

Both projects get separate **container network namespaces** and named volumes even though both declare key `db_data`. Separation comes from how Compose prefixes and labels resources by project, **not from naming the `records` table differently**. Both DBs can share the exact same schema and `record_key`.

Avoid editing it to:

~~~yaml
volumes:
  db_data:
    name: shared_database_data
~~~

or:

~~~yaml
volumes:
  db_data:
    external: true
    name: one_global_volume
~~~

because **volume names then stop scoping per project**. Two PostgreSQL servers writing to the same PGDATA directory can hit lock/startup errors and corrupt data. **Never run these anti-patterns on a real host just to "test isolation".** Inspect the config and analyze the consequences instead.

### 7.2. Healthchecks Do Not Prove Isolation

`pg_isready` verifies PostgreSQL accepts connections at readiness level, without authenticating with an app password. API `/health` runs `SELECT count(*) FROM records`, stronger than a bare TCP probe, yet **still does not prove the DB belongs to the right project**. You must check mounts, network/project labels, and distinct sentinel records.

## 8. Preflight: Verify Both Models Before Creating Any Containers

**This step is mandatory.** If Green accidentally sets `HOST_PORT=18081`, catch it before starting containers and hitting a port conflict. If `db_data` is accidentally `external`, detect it before creating a PostgreSQL container.

### 8.1. Check Required Files and Docker Compose Version

In the lab root directory on a POSIX shell:

~~~bash
test -f compose.yaml
test -f api/Dockerfile
test -f api/requirements.txt
test -f api/app.py
test -f db/init/001-schema.sql
test -f env/blue.env
test -f env/green.env
test -s secrets/blue_db_password.txt
test -s secrets/green_db_password.txt

docker compose version
docker context show
~~~

**`test` commands return exit codes without automatically halting an interactive terminal** when a file is missing. In CI/scripts, fail fast and log why. Never use `cat` to inspect passwords; `test -s` verifies non-empty files without printing them. Ensure both secret files hold **different contents**, without **exposing password values or hashes in public reports**.

### 8.2. Render Blue and Green Models with All Flags

~~~bash
docker compose -p labblue --env-file env/blue.env config -q
docker compose -p labgreen --env-file env/green.env config -q

docker compose -p labblue --env-file env/blue.env config
docker compose -p labgreen --env-file env/green.env config
~~~

Verify in the output:

| Effective Field | Blue | Green |
| --- | --- | --- |
| Project name | `labblue` | `labgreen` |
| `api.image` | `compose-two-projects-api:1.0` | Same image |
| `api.ports` | `127.0.0.1:18081 → 8000` | `127.0.0.1:18082 → 8000` |
| `api.environment.PROJECT_LABEL` | `blue` | `green` |
| `api.environment.DB_HOST` | `db` | `db` |
| `db.ports` | **None** | **None** |
| Top-level `db_data` | Project-managed, no external/name | Same |
| Top-level `backend` | Project-managed, no external/name | Same |
| Secret source | `blue_db_password.txt` | `green_db_password.txt` |

If `config` prints a plaintext password, your design is wrong: only **the secret file path** should appear, never password values inside `environment`. In other projects, `config` may contain sensitive variables, so never paste full output into public tickets or CI logs.

### 8.3. Why Is `config -q` Insufficient?

Compose can report both models valid **even when both pick `HOST_PORT=18081`**. Each model is syntactically valid on its own, yet the Docker host cannot bind the same address/port/protocol twice. You must **cross-check the two models**.

Likewise, a model using an external volume is syntactically valid while **failing data isolation**. Explicit topology and port assertions are required.

### 8.4. Optional Automated Assertions with `jq`

If your CLI supports `config --format json` and `jq` is installed, you can verify non-sensitive fields:

~~~bash
docker compose -p labblue --env-file env/blue.env \
  config --format json |
jq -e '
  .name == "labblue"
  and (.services.api.environment.PROJECT_LABEL == "blue")
  and (.services.api.environment.DB_HOST == "db")
  and (.services.db.ports == null)
  and ((.services.api.ports | length) == 1)
  and (.services.api.ports[0].host_ip == "127.0.0.1")
  and ((.services.api.ports[0].published | tostring) == "18081")
'

docker compose -p labgreen --env-file env/green.env \
  config --format json |
jq -e '
  .name == "labgreen"
  and (.services.api.environment.PROJECT_LABEL == "green")
  and (.services.api.environment.DB_HOST == "db")
  and (.services.db.ports == null)
  and ((.services.api.ports | length) == 1)
  and (.services.api.ports[0].host_ip == "127.0.0.1")
  and ((.services.api.ports[0].published | tostring) == "18082")
'
~~~

`jq -e` exits non-zero if the expression evaluates false or errors. In CI shell pipelines, ensure `docker compose config` errors are not masked by `jq`—e.g., use `set -o pipefail` in supporting shells or run `config -q` separately and check each exit code.

These two checks **do not replace a full security review**: they do not yet check explicit external volumes/networks, mount sources, `container_name`, or host firewalls. Combine them with auditing the raw model and inspecting runtime containers after creation.

### 8.5. Secret Source Scoping and Shell Variables

The command:

~~~bash
docker compose -p labgreen --env-file env/green.env config
~~~

should interpolate `SECRET_SOURCE` to Green's file. If your terminal already exported `SECRET_SOURCE` or `HOST_PORT`, Compose can prioritize the shell value over Green's env file. Verify your shell and the rendered `config` output.

**Never fix this by blindly clearing all machine environment variables or printing the whole environment with secrets.** Check only the three keys used in this exercise, or run inside a clean CI shell with controlled variable sources.

## 9. Build the API Image Once, Then Run Both Projects

### 9.1. Build the Shared Image

In the lab root:

~~~bash
docker compose -p labblue --env-file env/blue.env build api

docker image inspect compose-two-projects-api:1.0 \
  --format '{{.Id}}'
~~~

Docker Compose builds `api` from `build.context: ./api` and tags it `compose-two-projects-api:1.0`. If the build fails due to packages, networking, or architecture, stop and fix it before starting either project.

**Do not rebuild the same tag from different source for Green.** Both projects intentionally share the same artifact, so record the image ID and run `up --no-build`. In real releases, pin registry digests in release manifests; local tags are mutable.

### 9.2. Start Blue

~~~bash
docker compose -p labblue --env-file env/blue.env \
  up -d --no-build --wait db api

docker compose -p labblue --env-file env/blue.env ps -a
docker compose -p labblue --env-file env/blue.env \
  logs --tail=40 db
docker compose -p labblue --env-file env/blue.env \
  logs --tail=40 api
~~~

On first startup, PostgreSQL initializes PGDATA in the named volume and runs init SQL. Compose `--wait` (on supporting CLIs) waits for running/healthy status; on older CLIs, run `up -d --no-build db api` and monitor `ps`/`logs`/`curl`.

For `db`, `pg_isready` can sometimes pass slightly before SQL queries are ready. The lab's API healthcheck queries `records` and remains unhealthy if the schema is missing. If the API stays unhealthy, read logs and check DB init—never wipe volumes reflexively.

### 9.3. Start Green While Blue Is Still Running

~~~bash
docker compose -p labgreen --env-file env/green.env \
  up -d --no-build --wait db api

docker compose -p labgreen --env-file env/green.env ps -a
docker compose -p labgreen --env-file env/green.env \
  logs --tail=40 db
docker compose -p labgreen --env-file env/green.env \
  logs --tail=40 api
~~~

**Do not run `docker compose down` on Blue before starting Green**: the goal is proving both stacks **run simultaneously**. If Green hits a port allocation or mount error, do not stop Blue to hide the issue. Check `--env-file`, shell overrides, `-p`, host ports, and secret paths.

### 9.4. View Both Projects on the Same Engine

~~~bash
docker compose ls

docker compose -p labblue --env-file env/blue.env ps -a
docker compose -p labgreen --env-file env/green.env ps -a
~~~

Each project should list `api` and `db`, totaling **four service containers** in the base lab. `docker compose ls` may also list unrelated projects on the host; **do not stop, delete, or alter them**.

Use:

~~~bash
docker compose -p labblue --env-file env/blue.env ps -q api
docker compose -p labblue --env-file env/blue.env ps -q db
docker compose -p labgreen --env-file env/green.env ps -q api
docker compose -p labgreen --env-file env/green.env ps -q db
~~~

to obtain container IDs directly by project and service instead of guessing generated names.

## 10. Proving Host Ports Do Not Collide

### 10.1. Query the Actual Host Ports Published by Compose

~~~bash
docker compose -p labblue --env-file env/blue.env \
  port api 8000

docker compose -p labgreen --env-file env/green.env \
  port api 8000
~~~

Expected semantic output:

~~~text
Blue:  127.0.0.1:18081
Green: 127.0.0.1:18082
~~~

These two lines **illustrate** the comparison rather than literal combined Docker output. If the Engine binds a different address than expected, investigate both model and runtime instead of only checking port numbers.

### 10.2. Probe Both Endpoints via HTTP

~~~bash
curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18082/health

curl -fsS http://127.0.0.1:18081/info
curl -fsS http://127.0.0.1:18082/info
~~~

Expected `/info` for Blue:

~~~json
{
  "project": "blue",
  "service": "api",
  "db_host": "db",
  "record_count": 0
}
~~~

Green is analogous with `project=green`. If a database already holds records from an earlier lab run, `record_count` may exceed 0; that reflects **volume persistence**—do not wipe data just to match the example.

**Two HTTP 200 responses prove both host endpoints serve valid APIs, not that the two projects are fully isolated.** Proxies could still route unexpectedly or both APIs could point at one DB. Next come port-binding inspection and data proofs.

### 10.3. Inspect Host Bindings of Each Container

Using IDs from Step 9.4 (`<BLUE_API_ID>` and `<GREEN_API_ID>`):

~~~bash
docker container inspect --format \
  '{{json .HostConfig.PortBindings}}' <BLUE_API_ID>

docker container inspect --format \
  '{{json .HostConfig.PortBindings}}' <GREEN_API_ID>
~~~

For Blue API, `8000/tcp` must map to `HostIp=127.0.0.1`, `HostPort=18081`. For Green, `8000/tcp` maps to `127.0.0.1:18082`.

To confirm **the host does not bind PostgreSQL ports**:

~~~bash
docker compose -p labblue --env-file env/blue.env \
  ps -a

docker compose -p labgreen --env-file env/green.env \
  ps -a
~~~

Fetch the DB IDs and inspect `.HostConfig.PortBindings`. The DB image may show `EXPOSE 5432` in metadata, yet **`EXPOSE` is not a host-published port**. Do not confuse an internal `5432/tcp` display with a `0.0.0.0:5432->5432/tcp` host mapping.

### 10.4. Key Technical Details About IP/Port Collisions

Host endpoint collisions depend on **host IP, port, protocol, and wildcard bindings**. For example, a process bound to `0.0.0.0:18081` can occupy loopback port 18081 as well; `0.0.0.0:18081` and `127.0.0.1:18081` are not guaranteed to be independent endpoints. IPv6, Engine port-forwarding/proxy behavior, and host firewalls also affect reachability.

The lab avoids collisions using **two distinct published ports**, both bound to loopback. On shared hosts, verify port availability before starting containers rather than assuming a port range is free.

## 11. Proving Both Projects Have Distinct Networks and Volumes

This provides **resource-level proof** independent of HTTP responses.

### 11.1. List Resources by Docker Compose Labels

~~~bash
docker network ls \
  --filter "label=com.docker.compose.project=labblue"

docker network ls \
  --filter "label=com.docker.compose.project=labgreen"

docker volume ls \
  --filter "label=com.docker.compose.project=labblue"

docker volume ls \
  --filter "label=com.docker.compose.project=labgreen"
~~~

Typical names:

~~~text
labblue_backend
labgreen_backend
labblue_db_data
labgreen_db_data
~~~

These are expected when **no explicit `name`/`external` is set** under modern Docker Compose with those project names. If another Compose version names them differently, prioritize **labels, project scoping, and mount identities** over literal string matching.

### 11.2. Inspect Network and Volume Labels

~~~bash
docker network inspect labblue_backend \
  --format '{{json .Labels}}'

docker network inspect labgreen_backend \
  --format '{{json .Labels}}'

docker volume inspect labblue_db_data \
  --format '{{json .Labels}}'

docker volume inspect labgreen_db_data \
  --format '{{json .Labels}}'
~~~

Expect distinct project labels (`com.docker.compose.project=labblue` vs. `labgreen`). Volume label `com.docker.compose.volume=db_data` will **match**, as that is the logical key in each project; project labels and physical resource identities must stay distinct.

**Do not misunderstand:** mounting the same container target `/var/lib/postgresql/data` inside both DB containers **does not mean the same volume**. Verify the mount's **source/name** and project labels.

### 11.3. Inspect Which Volume Each DB Container Mounts

Fetch DB IDs:

~~~bash
docker compose -p labblue --env-file env/blue.env ps -q db
docker compose -p labgreen --env-file env/green.env ps -q db
~~~

Then:

~~~bash
docker container inspect \
  --format '{{json .Mounts}}' <BLUE_DB_ID>

docker container inspect \
  --format '{{json .Mounts}}' <GREEN_DB_ID>
~~~

Find the entry with `Destination=/var/lib/postgresql/data`:

- Blue must show `Type=volume`, `Name=labblue_db_data` (or Blue's actual volume identity).
- Green must show `Type=volume`, `Name=labgreen_db_data` (or Green's actual volume identity).
- Both names/identities **must differ**.
- Mount `/docker-entrypoint-initdb.d/001-schema.sql` is a **shared read-only schema source bind mount**, which is valid because it holds no PGDATA.

If both show `shared_database_data`, **stop writing data immediately** and fix the Compose model. Never keep inserting records just to prove data corruption.

### 11.4. Inspect Network Membership

~~~bash
docker container inspect \
  --format '{{json .NetworkSettings.Networks}}' <BLUE_API_ID>

docker container inspect \
  --format '{{json .NetworkSettings.Networks}}' <GREEN_API_ID>
~~~

Blue API should belong only to `labblue_backend`, and Green API only to `labgreen_backend`. Each DB belongs only to its own project network, with no shared external network in the lab.

**Never treat container IPs as durable proof.** Docker-assigned IPs can change on recreation. Service name `db` and network ownership/labels are the stable contracts.

### 11.5. Check Container Labels to Avoid Project Confusion

~~~bash
docker container inspect \
  --format '{{index .Config.Labels "com.docker.compose.project"}}' \
  <BLUE_API_ID>

docker container inspect \
  --format '{{index .Config.Labels "com.docker.compose.project"}}' \
  <GREEN_API_ID>
~~~

Expect `labblue` and `labgreen` respectively. Container IDs and labels are stronger proof than `PROJECT_LABEL` returned by the app, since app env vars can be misconfigured. Still, labels are Engine metadata—**never treat labels as a security boundary**.

## 12. The Decisive Test: Same Key, Different Data

This is the centerpiece of the lab. Run it only after confirming **both Blue and Green are healthy** and **their DB volumes differ** in Section 11.

### 12.1. Create `shared-check` in Blue

~~~bash
curl -i -X POST http://127.0.0.1:18081/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"shared-check","value":"blue-owned"}'
~~~

On a fresh lab database, expect HTTP 201 and response:

~~~json
{
  "project": "blue",
  "record_key": "shared-check",
  "value": "blue-owned"
}
~~~

### 12.2. Create the **Same Key** `shared-check` in Green

~~~bash
curl -i -X POST http://127.0.0.1:18082/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"shared-check","value":"green-owned"}'
~~~

Expect HTTP **201**, not 409, and response:

~~~json
{
  "project": "green",
  "record_key": "shared-check",
  "value": "green-owned"
}
~~~

If **both APIs hit the same database**, primary key `record_key` would reject the second `shared-check` POST with a conflict or return one shared value; with isolated volumes, **both databases store the same key with different values**.

**If rerunning on an existing named volume already holding `shared-check`, POST may return 409.** That reflects persistent data from an earlier run, not an isolation bug. Never delete volumes just to get HTTP 201; pick a fresh traceable test key and insert **that same new key in both projects** (e.g., `shared-check-run2` with corresponding Blue/Green values).

### 12.3. Read Both Back via HTTP

~~~bash
curl -fsS http://127.0.0.1:18081/records/shared-check
curl -fsS http://127.0.0.1:18082/records/shared-check
~~~

Expected:

| HTTP Endpoint | `record_key` | `value` |
| --- | --- | --- |
| Blue `127.0.0.1:18081` | `shared-check` | **`blue-owned`** |
| Green `127.0.0.1:18082` | `shared-check` | **`green-owned`** |

This is the **primary assertion** for data independence. Identical `records` tables and identical `record_key`s do not collide because they reside in **two separate database instances**.

### 12.4. Create Records Existing in Only One Project

Blue:

~~~bash
curl -i -X POST http://127.0.0.1:18081/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"blue-private","value":"blue-only"}'
~~~

Green:

~~~bash
curl -i -X POST http://127.0.0.1:18082/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"green-private","value":"green-only"}'
~~~

Verify each record exists in its own project:

~~~bash
curl -fsS http://127.0.0.1:18081/records/blue-private
curl -fsS http://127.0.0.1:18082/records/green-private
~~~

And is **absent** in the opposite project:

~~~bash
curl -i http://127.0.0.1:18081/records/green-private
curl -i http://127.0.0.1:18082/records/blue-private
~~~

Expect HTTP **404** on both final commands; omit `curl -f` when intentionally testing for 404 so curl does not fail on HTTP >=400. Verify **exact status codes and zero cross-project data visibility**.

### 12.5. Cross-Check Directly via SQL in Both PostgreSQL Containers

Blue:

~~~bash
docker compose -p labblue --env-file env/blue.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT record_key, value FROM records ORDER BY record_key;"
~~~

Green:

~~~bash
docker compose -p labgreen --env-file env/green.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT record_key, value FROM records ORDER BY record_key;"
~~~

On a fresh lab, each DB contains two rows:

| Database Container | `record_key` | `value` |
| --- | --- | --- |
| Blue DB | `blue-private` | `blue-only` |
| Blue DB | `shared-check` | `blue-owned` |
| Green DB | `green-private` | `green-only` |
| Green DB | `shared-check` | `green-owned` |

**Direct SQL provides crucial corroboration**: it rules out mocked responses, caching, or an app misreporting its project label. Still verify each DB container belongs to the right project via labels and mounts, since `psql` itself does not validate which project you intended to query.

### 12.6. Verify Counts and Uniqueness

~~~bash
docker compose -p labblue --env-file env/blue.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT count(*) AS total FROM records;"

docker compose -p labgreen --env-file env/green.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT count(*) AS total FROM records;"
~~~

Starting from fresh volumes, `total` is 2 in both DBs. That reflects **test data**, not a rule that independent projects must always have equal row counts. If volumes held prior records, filter with `WHERE record_key IN (...)` to check your fixtures.

### 12.7. Negative Check: Duplicate Key Within the **Same** Database

POST `shared-check` to Blue again:

~~~bash
curl -i -X POST http://127.0.0.1:18081/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"shared-check","value":"blue-owned"}'
~~~

Expect **409 Conflict** without overwriting the existing value. This proves the unique constraint works **inside each DB**; Blue and Green both accepting the same key on separate POSTs **is not due to a missing primary key**.

Real systems might design idempotent POSTs returning 200 on retry; this lab uses 409 to highlight per-DB uniqueness clearly. That is an example contract, not a universal HTTP rule.

## 13. Proving Independent Lifecycle Management

Separating ports and data is incomplete if stopping one stack tears down or restarts the other. Test lifecycles **without deleting any project's volume**.

### 13.1. Stop Only Blue's API

~~~bash
docker compose -p labblue --env-file env/blue.env stop api
docker compose -p labblue --env-file env/blue.env ps -a
docker compose -p labgreen --env-file env/green.env ps -a
~~~

Expect Blue API to be stopped/exited; Blue DB stays running; Green API and DB stay running/healthy.

Verify Green keeps serving:

~~~bash
curl -fsS http://127.0.0.1:18082/health
curl -fsS http://127.0.0.1:18082/records/shared-check
~~~

`green-owned` remains available because `stop api` targets only `labblue`. Never use `docker stop $(docker ps -q)` or host-wide globs, which ignore project boundaries.

### 13.2. Start Blue Again

~~~bash
docker compose -p labblue --env-file env/blue.env start api

curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/records/shared-check
~~~

`start` starts an existing container without applying env/port/mount edits if the Compose file changed. Here **no config changed**, so `start` works. After editing `env/blue.env` or image versions, run `up -d` to recreate and verify rather than using `start`/`restart`.

### 13.3. Remove Blue's Containers/Network While Keeping Its Volume

~~~bash
docker compose -p labblue --env-file env/blue.env down

docker compose -p labgreen --env-file env/green.env ps -a
curl -fsS http://127.0.0.1:18082/records/shared-check

docker volume ls \
  --filter "label=com.docker.compose.project=labblue"
~~~

By default, `down` removes Compose-managed containers and networks in **Blue**, **without deleting named volume `labblue_db_data`**. Green and `labgreen_db_data` are untouched by `-p labblue`. Blue's data stays inside its volume even while no Blue DB container is running.

**Do not confuse `down` with zero-downtime maintenance:** `down` tears down the project's network and takes Blue offline. Run it only in the lab or during planned stops of Blue.

### 13.4. Recreate Blue and Verify Data Survives

~~~bash
docker compose -p labblue --env-file env/blue.env \
  up -d --no-build --wait db api

curl -fsS http://127.0.0.1:18081/records/shared-check

docker compose -p labblue --env-file env/blue.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT record_key, value FROM records ORDER BY record_key;"
~~~

`shared-check → blue-owned` and `blue-private → blue-only` are still present because `db_data` persisted. PostgreSQL's entrypoint does not re-run init SQL on existing PGDATA. Green retains its own data untouched.

### 13.5. Why Never Run `down --volumes` Here?

~~~bash
# WARNING ONLY — DO NOT RUN ON DATA YOU WANT TO KEEP:
docker compose -p labblue --env-file env/blue.env down --volumes
~~~

`--volumes` can delete `labblue_db_data` and all of Blue's PostgreSQL data, erasing `blue-owned` on the next DB init. It is unnecessary for proving project independence.

When resetting a disposable lab intentionally, follow a **dedicated procedure** verifying project name, labels, volumes, backups, and explicit acceptance of data loss—never make destructive deletion a default step.

## 14. Negative Tests: Catching Misconfigurations Without Causing Outages

A strong integration exercise checks **what happens when config is wrong** and detects problems **before two DBs collide on data**.

### 14.1. Intentionally Picking the Same Host Port — **Render Only, Do Not `up`**

In a POSIX shell, override the variable temporarily to preview Green if it accidentally used Blue's port:

~~~bash
HOST_PORT=18081 \
  docker compose -p labgreen --env-file env/green.env config
~~~

Inspect `services.api.ports`. If Green renders `127.0.0.1:18081` while Blue already uses `127.0.0.1:18081`, **stop and fix this design error immediately**.

**Never run `up` with that override while Blue is serving or Green holds valuable data.** Attempting to recreate Green over an occupied port disrupts Green or triggers `port is already allocated`. Proving **the interpolated configs share the same host endpoint** suffices to block deployment.

**Takeaway:** `-p labgreen` does not alter host ports. Port uniqueness must be checked **across projects**, not merely inside a single `compose.yaml`.

### 14.2. Missing `-p`: Two `up` Commands Do Not Make Two Projects

If someone runs:

~~~bash
docker compose --env-file env/blue.env up -d db api
docker compose --env-file env/green.env up -d db api
~~~

in **the same directory without `-p`**, Compose picks the **same default project name** derived from the directory. The second command updates/recreates the first project's services instead of creating an isolated second project—switching the API's port, secret, and env while **reusing the old named volume**, a dangerous surprise if you think you are testing Green.

This is an **anti-pattern to analyze, not commands to execute** on valuable data. Always pass `-p labblue` and `-p labgreen`.

### 14.3. Fixed `container_name`

Wrong example:

~~~yaml
services:
  db:
    container_name: my_postgres
~~~

If two projects on one Docker Engine both set `my_postgres`, container names live in one global Engine namespace and collide. Never set fixed container names "to make them easy to remember"; use `docker compose -p ... ps -q db` and service DNS `db`.

Besides collisions, `container_name` blocks Compose scaling. For stateful DBs, scaling means proper replication/HA rather than sharing one data directory.

### 14.4. Unintentionally Shared Named Volumes or Bind Mounts

**Never run** edits like:

~~~yaml
volumes:
  db_data:
    name: fixed_pgdata
~~~

across two projects, because an explicit volume name makes both DBs mount **the exact same data volume**. Likewise:

~~~yaml
services:
  db:
    volumes:
      - ./shared-pgdata:/var/lib/postgresql/data
~~~

If both projects share host directory `./shared-pgdata`, distinct `-p` names will not stop them from touching the same files. **Especially avoid letting two PostgreSQL instances write to one PGDATA directory**: that does not prove volume isolation—it risks database corruption.

### 14.5. Shared External Network

Two projects may **intentionally** join a shared external network to reach a common reverse proxy or service. That is valid when approved, yet you **can no longer claim "each project has an isolated backend network"** as in this lab.

Example requiring review (do not substitute into the lab):

~~~yaml
networks:
  backend:
    external: true
    name: shared-backend
~~~

If Blue and Green both attach `shared-backend`, containers can talk across project boundaries per network policy, and duplicate service names on a shared network can make DNS ambiguous. If a shared network is truly needed, use explicit names/aliases and security boundaries instead of sharing backend networks casually.

### 14.6. Duplicate Secret Source Files

In the lab, Blue and Green use:

~~~text
./secrets/blue_db_password.txt
./secrets/green_db_password.txt
~~~

If both env files accidentally set `SECRET_SOURCE=./secrets/blue_db_password.txt`, both projects share **the exact same credential material** even though each creates its own secret object. That **does not merge DB volumes**, yet it breaks **credential isolation**.

If Green's DB already initialized with another password, editing the secret file later **does not automatically update the PostgreSQL role password** inside Green's PGDATA. Perform proper SQL credential rotation + secret syncing—**never delete Green's volume** to recover from a wrong secret.

### 14.7. Same Host Port with Different Protocol/IP

Never compare published port strings naively. UDP and TCP listeners on the same port have different semantics; wildcard `0.0.0.0` overlaps loopback `127.0.0.1`; IPv6 bindings vary by Engine/host. This lab explicitly requires **two distinct TCP port numbers**, both bound to loopback.

## 15. Read-Only Automated Verification in Python

After creating the fixtures in Section 12, you can write a read-only `verify_isolation.py` script **on the learning machine** using Python's standard library to assert **expected values** rather than HTTP 200 alone.

~~~python
import json
import sys
from urllib.error import HTTPError
from urllib.request import urlopen


BASES = {
    "blue": "http://127.0.0.1:18081",
    "green": "http://127.0.0.1:18082",
}


def require(condition, message):
    if not condition:
        raise SystemExit("FAIL: " + message)


def get(project, path):
    url = BASES[project] + path
    try:
        with urlopen(url, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def check_project(project, expected_value, own_key, other_key):
    status, info = get(project, "/info")
    require(status == 200, project + " info not ready")
    require(info.get("project") == project, "wrong project label")
    require(info.get("db_host") == "db", "wrong DB_HOST")
    require(info.get("record_count", 0) >= 2,
            "expected test records missing")

    status, record = get(project, "/records/shared-check")
    require(status == 200, project + " shared-check missing")
    require(record.get("record_key") == "shared-check",
            "wrong record key")
    require(record.get("value") == expected_value,
            "cross-project value mismatch")
    require(record.get("project") == project,
            "wrong project in record response")

    status, own = get(project, "/records/" + own_key)
    require(status == 200, own_key + " missing")
    require(own.get("project") == project, "wrong own project")

    status, other = get(project, "/records/" + other_key)
    require(status == 404, other_key + " unexpectedly visible")
    require(other.get("error") == "not_found",
            "wrong missing-record response")


def main():
    check_project(
        "blue", "blue-owned", "blue-private", "green-private"
    )
    check_project(
        "green", "green-owned", "green-private", "blue-private"
    )
    print("PASS: two independent HTTP data views")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL: verification error (" +
              type(exc).__name__ + ")", file=sys.stderr)
        raise SystemExit(1) from exc
~~~

Run:

~~~bash
python3 verify_isolation.py
~~~

This script is **read-only** and creates no data, so it can run repeatedly without modifying DBs. If you used different `record_key` values on reused volumes, update the expected keys accordingly; **never treat a PASS from mismatched fixtures as isolation proof**.

The script does not yet inspect Docker resources, secret sources, or ports at the Engine level. Combine it with **`docker inspect`, `docker volume inspect`, `docker network inspect`, and SQL** from earlier sections.

### 15.1. Combining HTTP and SQL Assertions

A CI job should include two assertion groups:

1. **Application assertions:** query both HTTP endpoints, checking project labels, `shared-check` values, private keys, and negative 404s.
2. **Infrastructure assertions:** verify distinct project labels, distinct named volumes, distinct backend networks, host bindings, unpublished DB ports, and allowlisted secret sources.

An application could return two hardcoded strings while hitting one shared DB; **HTTP alone is not enough**. Conversely, two distinct named volumes are not enough if both APIs point to one external DB. The strongest proof combines **topology inspection and actual data measured in each DB container**.

### 15.2. Preserving Exit Codes in CI

`python3 verify_isolation.py` exits `0` when all assertions pass and non-zero on failure. If wrapping it in a CI script, ensure cleanup **does not overwrite the test failure code**:

~~~sh
#!/bin/sh
set -u

if python3 verify_isolation.py; then
  test_status=0
else
  test_status=$?
fi

# Collect only needed logs; review for secrets/PII before archiving.
docker compose -p labblue --env-file env/blue.env logs --tail=100 api
docker compose -p labgreen --env-file env/green.env logs --tail=100 api

# Clean up if policy/job allows; preserve volumes by default.
docker compose -p labblue --env-file env/blue.env down
docker compose -p labgreen --env-file env/green.env down

exit "$test_status"
~~~

**This is a skeleton**, not a full production CI script. It assumes both projects are **owned exclusively by this job**. On shared hosts, never run it to tear down environments someone else is using. Production CI needs per-job unique project names, timeouts, `trap`/finally handling, log redaction, secret scoping, and separate disposable volume cleanup once test data is no longer needed.

## 16. Leveling Up: Two Parallel Integration-Test Jobs in CI

Two pipeline builds can run concurrently on one runner. Apply the lab principles as follows:

### 16.1. Project Names Must Be Unique and Traceable

Example naming pattern:

~~~text
ci_job_1401_blue
ci_job_1401_green
ci_job_1402_blue
ci_job_1402_green
~~~

Each name must obey Docker Compose naming rules and avoid colliding with active projects. On completion, clean up strictly **the project names created by that job**—never run host-wide globs on `docker ps`.

### 16.2. Host Ports Are Not Automatically Unique Per Job ID

Two pipelines both setting `HOST_PORT=18081` still collide despite unique project names. Three sound options:

- An **isolated runner** / dedicated Docker daemon per job so port space is unshared.
- Coordinated **unique port allocation** verified before binding; avoid small modulo formulas that wrap and collide.
- **Do not publish the API to the host** when tests can run inside a container on the same project network or via `docker compose exec`; use a CI override/profile to omit `ports` and target internal port `8000`. If using `!reset`/`!override`, verify CLI version support and the resulting model.

In this lesson, we deliberately publish `18081`/`18082` to **study host port collisions**. In large-scale CI, host port publishing is rarely the best way to run integration tests.

### 16.3. Avoiding Cleanup Races and Project Reuse

If CI jobs A and B share project name `ci_test`, job A's `down` deletes job B's containers and networks even with different env files. That is not "Compose flakiness": it is **broken project-identity management**.

Similarly, if two jobs share an external volume name or bind PGDATA to the same host directory, distinct project names no longer isolate data. CI policies should audit resource references, not just `-p`.

### 16.4. Recording Structured Test Results

Illustrative job record:

~~~yaml
run_id: ci-example-1401
docker_context: test-engine
projects:
  blue: ci_job_1401_blue
  green: ci_job_1401_green
expected_ports:
  blue: 18081
  green: 18082
resource_assertions:
  distinct_projects: pass
  distinct_named_volumes: pass
  distinct_backend_networks: pass
  db_unpublished: pass
  distinct_secret_sources: pass
business_assertions:
  blue_shared_check: blue-owned
  green_shared_check: green-owned
  cross_project_private_keys: absent
  persistence_after_blue_down_up: pass
overall: pass
~~~

This is a **report template**, not real measured output. Write `pass` only after CI genuinely runs each check and stores evidence; never leak plaintext secrets or full environment dumps into artifacts.

## 17. Comparing Three Scopes: Environment, Service DNS, and Host

When two projects coexist, learners often confuse `localhost` in three places:

| Where Request Originates | `localhost` Points To | Correct Address in Lab |
| --- | --- | --- |
| On host with Docker port bindings | Host/Engine port-publishing interface | Blue `127.0.0.1:18081`, Green `127.0.0.1:18082`. |
| Inside `labblue-api` container | **Blue API container itself** | DB at `db:5432`, not `localhost:5432`. |
| Inside `labgreen-api` container | **Green API container itself** | DB at `db:5432` on `labgreen_backend`. |
| Inside Blue PostgreSQL container | Blue DB itself | Local PostgreSQL `127.0.0.1:5432`. |
| Inside Green PostgreSQL container | Green DB itself | Local PostgreSQL `127.0.0.1:5432`. |
| On CLI laptop pointing to remote Engine | CLI machine, **not necessarily Engine host** | Dedicated URL/SSH/proxy/port-forwarding path. |

### Network-Scoped DNS

Both APIs configure:

~~~yaml
environment:
  DB_HOST: db
  DB_PORT: "5432"
~~~

**There is no DNS conflict from both using `db`** when their networks are separate. Service discovery operates per attached network. Never pin DB container IPs or project-generated container names, as they can change on recreation.

Observe from inside each API:

~~~bash
docker compose -p labblue --env-file env/blue.env \
  exec -T api python -c \
  'import socket; print(socket.getaddrinfo("db", 5432)[0][4])'

docker compose -p labgreen --env-file env/green.env \
  exec -T api python -c \
  'import socket; print(socket.getaddrinfo("db", 5432)[0][4])'
~~~

This illustrates service-name DNS, though **do not use different IP strings as primary proof**: separate network namespaces can reuse identical private IP subnets, and IPs change on recreation. Use labels, network identities, and SQL data assertions to prove isolation.

### DNS/Network Independence Does Not Equal Firewalling Across All Processes

The host can reach both APIs via published ports, and processes with Docker privileges can attach containers to multiple networks. Project-scoped backend networks therefore provide **organization and default traffic separation**, not a substitute for network/firewall policies or strict multi-tenant isolation.

## 18. Diagnostic Matrix When Two Projects Fail to Stay Independent

| Symptom | Possible Cause | Safe Verification Step |
| --- | --- | --- |
| Only 2 containers instead of 4 | Reused project name; Green recreated Blue | Check `-p`, `docker compose ls`, container project labels |
| Green fails `port is already allocated` | Same `HOST_PORT`, shell override, or port occupied by another process | Render both models, compare host IP/port/protocol, inspect bindings; never stop Blue blindly |
| Blue API shows label `green` after starting Green | Two `up` runs hit one project; environment updated | `config`/`ps`/container labels; enforce consistent `-p` |
| Green API returns Blue's data | Shared DB endpoint, external volume, shared PGDATA bind, or wrong network | `inspect Mounts`/Networks, direct SQL per DB, check `DB_HOST` |
| Both DBs hit PGDATA lock errors | Two PostgreSQL instances mounted the same data directory | Stop writes, inspect volume sources; never force writes risking corruption |
| Blue/Green HTTP 200 yet identical data | Shared DB or identical fixtures loaded accidentally | Write same key with two **different** values; verify SQL and mount labels |
| `/health` healthy yet POST returns 503 | DB grants/schema/secret or write path error | PostgreSQL logs, API logs, SQL tables/roles, test POST |
| `/info` returns `record_count=0` after re-up | Switched project/volume, creating a fresh DB | Compare project name, mount `Name`, old volume; do not write new data yet |
| `POST /records` returns 409 on first try of session | Named volume retains record from prior session | Inspect via `GET` and SQL; use a fresh key, do not wipe volume |
| Blue API cannot connect to `db` | Wrong network attachment, `DB_HOST` typo, DB unready | `config`, `ps`, container networks, service DNS, healthcheck |
| Container uses `DB_HOST=localhost` | `localhost` points to API container, not DB | Set `DB_HOST=db` and verify backend network |
| `pg_isready` healthy yet API DB login fails | PostgreSQL healthcheck does not verify API auth path | Inspect secret sources/roles, test SQL via API, check password rotation |
| Edited secret file yet DB keeps old password | PGDATA already initialized; `POSTGRES_PASSWORD_FILE` does not auto-rotate roles | Perform controlled SQL credential rotation, keeping volume |
| Green model has right `HOST_PORT` yet runtime uses old one | Used `restart` or wrong `-p`/files on `up` | Inspect actual `PortBindings`; run `up` with right model to recreate |
| Different project names yet identical volume | Explicit `volumes.db_data.name`/`external` or shared host bind | Review Compose model and inspect mount source; stop before writing |
| Different network names yet apps share DB | API given external `DB_HOST` or attached to multiple networks | Review container env/labels and DB endpoint; test SQL |
| Both APIs share the same local image ID | **Expected** because they share one artifact | Do not confuse shared image ID with shared data; check volumes/networks |
| API cannot read secret file | Host permissions / file-backed secret behavior differs by platform | Check grants/mounts/ownership safely; never log passwords or `chmod 777` |
| Compose reports secret source missing | Wrong `SECRET_SOURCE` or relative path | Render `config`, verify file in lab root matching base file |
| Host cannot reach `127.0.0.1:18081` | Docker Engine runs remotely / in VM or port unpublished | `docker context show`, `docker compose port`, host/VM network |
| Port 5432 appears in `docker compose ps` | Image declares internal `EXPOSE`; not necessarily published | Inspect `HostConfig.PortBindings` and host mapping column |
| Edited init SQL does not run | PGDATA already exists; entrypoint initializes only once | Use proper migrations; never delete volumes just to re-run init scripts |
| `docker compose down` on Blue breaks Green | Actually shared `-p`, shared resources, or shared external dependency | Audit project/resource ownership before cleanup; check external networks/volumes |
| Same image tag yet different runtime bytes | Tag was rebuilt/overwritten | Compare container image IDs/digests against approved artifact |
| Parallel CI fails randomly | Project/port reuse, shared runner, or cleanup race | Isolate project names, coordinate port allocation, isolate test runners |
| Host disk filling up despite separate volumes | Two DBs + image/build cache + logs consume disk | Measure disk/VM metrics; set budgets/rotation, never prune blindly |
| DNS/network checks show identical IPs | Separate network namespaces can reuse identical subnet IPs | Never use distinct IPs as PASS; inspect network identity and data proof |
| Volume remains after cleanup | `down` preserves named volumes by default | Expected behavior; check retention/backup policy, not a bug |
| `config -q` PASSES yet secret sources match | Syntactically valid configuration | Compare effective `SECRET_SOURCE` against allowlists and credential policies |
| Blue/Green health identical while `shared-check` differs | **Expected** | Combine SQL and mount evidence before marking PASS |

### Investigation Order That Protects Data

~~~mermaid
flowchart TD
    A["Two projects not behaving properly?"]
    B["Verify context, -p,<br/>--env-file, compose.yaml"]
    C["config -q + inspect model<br/>ports, secret, network, volume"]
    D{"Does model guarantee separation?"}
    E["Fix model before up;<br/>do not delete PGDATA"]
    F["ps/inspect labels, host ports,<br/>Mounts, and Networks"]
    G{"Does runtime match model?"}
    H["up/recreate right project<br/>per plan"]
    I["HTTP sentinel + direct SQL<br/>per database"]
    J{"Values differ and<br/>lifecycles stay independent?"}
    K["PASS + evidence + scoped cleanup"]
    L["FAIL: diagnose app/DB/secret;<br/>never auto-delete volumes"]
    A --> B --> C --> D
    D -->|"No"| E --> C
    D -->|"Yes"| F --> G
    G -->|"No"| H --> F
    G -->|"Yes"| I --> J
    J -->|"Yes"| K
    J -->|"No"| L
~~~

**Fix at the right layer:** if both projects collide on host ports, fix `HOST_PORT` interpolation and verify runtime. If ports differ yet data crosses over, inspect DB mounts, networks, and credentials. If topology is isolated yet the API returns wrong data, check app code and SQL. Never run `down --volumes` to "start over" without understanding the root cause.

## 19. End-to-End Runbook from Prep to Acceptance

### Phase A — Preparation and Config Verification

1. Confirm Docker context/Engine, host IP, and that ports 18081/18082 are free; never touch other users' resources.
2. Prepare one `compose.yaml`, API/SQL sources, two env files, and **two distinct secret source files**.
3. Pass `-p labblue` and `-p labgreen`; omit fixed `container_name`, explicit shared names, and external resources.
4. Render both models via `config -q`/`config`; confirm project names, host ports, unpublished DB, and secret paths.
5. Check existing `docker compose ls`/`volume ls`: if prior volumes exist, determine data/backup needs before altering anything.
6. Build the API image **once** and record the image ID/digest used for both projects.

### Phase B — Simultaneous Deployment

7. Run `up -d --no-build --wait db api` for Blue; check `ps -a`, health, and logs.
8. Keep Blue running and `up` Green with its own `-p` and env file; inspect `ps -a` for both.
9. Verify `docker compose port api 8000` and container `PortBindings`: Blue 18081, Green 18082.
10. Verify DB has no host port bindings while APIs still use `DB_HOST=db` internally.

### Phase C — Resource and Data Proofs

11. Check Docker labels/mounts/networks: `labblue_db_data` differs from `labgreen_db_data`; `labblue_backend` differs from `labgreen_backend`.
12. Create `shared-check=blue-owned` on Blue and `shared-check=green-owned` on Green via HTTP.
13. Read both back via HTTP; create `blue-private` and `green-private`, confirming 404 from the opposite project.
14. Run `docker compose exec -T db psql ...` in **each project** to verify SQL state.
15. Verify duplicate key POST in **one** project returns 409, proving per-database uniqueness.

### Phase D — Lifecycle and Reporting

16. Stop Blue API; confirm Green stays healthy and returns `green-owned`.
17. `start` Blue API; confirm old data remains.
18. `down` Blue **without `--volumes`**; confirm Green keeps running and Blue's volume remains.
19. `up` Blue again; confirm `blue-owned` survives container and network recreation.
20. Rerun all assertions and save the PASS/FAIL report with reviewed, redacted outputs.

### Phase E — Ownership-Scoped Cleanup

21. Only after archiving evidence, run `down` on both projects if no longer needed.
22. Decide named volume handling per **retention and backup policies**. Never delete data merely because the lab ended.
23. Keep image/build artifacts if you need to reproduce the exact version; never run global `docker system prune -a --volumes` on a shared host.
24. Explicitly document what was not tested, such as multi-host security isolation or PostgreSQL HA.

## 20. Evidence-Backed Acceptance Report Template

Never write "OK, ran two projects" as a final result. A good report separates **design conditions** from **observed runtime evidence**.

~~~text
EXERCISE_ID: two-compose-projects-lab
DATE_UTC: [test timestamp]
DOCKER_CONTEXT: [engine/context]
COMPOSE_VERSION: [actual version]
IMAGE_API_ID_OR_DIGEST: [actual image ID/digest]
COMPOSE_REVISION: [config commit/version]

PROJECT_BLUE: labblue
ENV_BLUE: env/blue.env
BLUE_HOST_ENDPOINT: 127.0.0.1:18081
BLUE_DB_VOLUME: [inspected volume name/source]
BLUE_NETWORK: [inspected network name/labels]
BLUE_SECRET_SOURCE: [source path, NEVER record password]

PROJECT_GREEN: labgreen
ENV_GREEN: env/green.env
GREEN_HOST_ENDPOINT: 127.0.0.1:18082
GREEN_DB_VOLUME: [inspected volume name/source]
GREEN_NETWORK: [inspected network name/labels]
GREEN_SECRET_SOURCE: [source path, NEVER record password]

CHECKS:
  - distinct_project_labels: PASS/FAIL
  - distinct_host_ip_port_tcp: PASS/FAIL
  - db_has_no_published_host_port: PASS/FAIL
  - distinct_backend_networks: PASS/FAIL
  - distinct_pgdata_volume_sources: PASS/FAIL
  - distinct_secret_sources: PASS/FAIL
  - both_api_db_healthy: PASS/FAIL
  - shared_check_blue_is_blue_owned: PASS/FAIL
  - shared_check_green_is_green_owned: PASS/FAIL
  - cross_project_private_keys_return_404: PASS/FAIL
  - SQL_rows_match_HTTP_in_each_project: PASS/FAIL
  - stop_blue_does_not_interrupt_green: PASS/FAIL
  - down_up_blue_preserves_blue_records: PASS/FAIL

RESULT: PASS/FAIL
UNVERIFIED: [untested items, no guessing]
BLOCKERS: [errors and related evidence]
NEXT_ACTION: [owner/remediation]
~~~

**Project and volume names are metadata, not credentials.** Even so, reports can reveal topology and internal paths, so store them under appropriate access controls. Never put passwords or secret file contents into reports.

### Why Must Evidence Include Negative Results?

Seeing `green-private` return 404 on Blue and `blue-private` return 404 on Green proves not only that **valid data is readable**, but also that **each project cannot see the other's exclusive fixtures** through the API at test time. Combined with SQL and mount identities, negative results deliver far stronger proof of isolation.

Testing only `GET /health` for 200 proves minimal API/DB readiness, **without checking data boundaries at all**.

## 21. Pre-PASS Self-Evaluation Checklist

~~~text
[ ] Same compose.yaml used for both labblue and labgreen.
[ ] Both deploys pass distinct -p labblue / -p labgreen flags.
[ ] env/blue.env and env/green.env verified after interpolation.
[ ] Two distinct host TCP ports published, bound to loopback as required.
[ ] PostgreSQL service publishes no host port.
[ ] No fixed container_name declared.
[ ] No external/explicit global volume or network causing sharing.
[ ] No shared bind mount into PGDATA directory.
[ ] Two distinct secret source files granted per project.
[ ] No passwords printed in env, logs, HTTP responses, or reports.
[ ] Both api and db services exist and are healthy in each project.
[ ] Blue and Green APIs intentionally share the same image ID/digest.
[ ] Container labels com.docker.compose.project hold two distinct values.
[ ] Blue's DB named volume source differs from Green's.
[ ] Blue's backend network identity/labels differ from Green's.
[ ] Blue API attaches only to Blue's network; Green API only to Green's.
[ ] Both APIs use DB_HOST=db on their respective networks, no pinned IPs.
[ ] GET /info returns matching project labels without leaking secrets.
[ ] Same record_key=shared-check written with two different values.
[ ] Blue GET/SQL returns blue-owned; Green GET/SQL returns green-owned.
[ ] blue-private exists only in Blue; green-private only in Green.
[ ] Cross-project private keys return 404 in the opposite project.
[ ] Duplicate keys in the same DB are rejected by the primary key.
[ ] Stopping Blue API neither stops Green nor loses data.
[ ] Blue down preserves its volume by default; re-up reads Blue data.
[ ] Never used down --volumes or global prune to "reset" errors.
[ ] Did not mistake identical service names across separate networks for DNS conflict.
[ ] Did not treat project names as an absolute Docker host security boundary.
[ ] Recorded expected/actual outputs, commands, and PASS/FAIL post-drill.
~~~

If any check fails, mark **FAIL for that criterion** and investigate. Never wipe a DB volume just to reach a "clean" state and claim the current design works. Persistent data is a property under test, not an obstacle to erase.

## 22. Tiered Practice Exercises

**Exercise 1 — Project model.** Why can one `compose.yaml` create two `api` containers and two `db` containers running concurrently? Which resources does `-p` scope?

**Exercise 2 — Internal vs. host ports.** Both APIs listen on `0.0.0.0:8000` inside their containers. Why can the host still publish `127.0.0.1:18081` and `127.0.0.1:18082`?

**Exercise 3 — Build lab files.** Create the API Dockerfile, Python app, SQL schema, Compose YAML, two env files, and two secret files; ensure no plaintext secrets are committed.

**Exercise 4 — Preflight.** Run `config -q` and `config` for each project. List exact host ports, secret sources, project names, and volume/network keys for Blue and Green.

**Exercise 5 — Shared image.** Build the API image once and save its image ID. Why does Green using the same image ID not imply Green shares DB data?

**Exercise 6 — Concurrent projects.** Start Blue, then start Green without stopping Blue. Use `docker compose ls` and `ps -a` to show four containers across two project names.

**Exercise 7 — Non-colliding ports.** Use `docker compose port api 8000` and inspect `PortBindings`. What evidence proves Blue and Green do not bind the same host IP/port/protocol?

**Exercise 8 — Unpublished DB.** Distinguish an image's `EXPOSE 5432` from a published port in Compose. Why don't two PostgreSQL instances on internal port 5432 conflict?

**Exercise 9 — Network labels.** Run `docker network inspect` on both backend networks. Which project labels differ? Why shouldn't you compare only dynamically assigned IPs?

**Exercise 10 — Volume labels.** Run `docker volume inspect` and inspect DB container `Mounts`. Why does sharing container path `/var/lib/postgresql/data` not mean sharing the same data directory?

**Exercise 11 — Shared `record_key`.** POST `shared-check` with `blue-owned` and `green-owned`, then GET from both endpoints. Explain the significance of two differing responses.

**Exercise 12 — SQL evidence.** Run `docker compose exec -T db psql` in each project. Verify `shared-check` values against HTTP responses.

**Exercise 13 — Private fixtures.** Create `blue-private` and `green-private`. Why must cross-project reads return 404? What kind of test is this compared to the happy path?

**Exercise 14 — Duplicate key.** POST `shared-check` a second time to Blue. Expect 409—how does this demonstrate per-DB primary-key uniqueness?

**Exercise 15 — Stop one project.** Run `stop api` on Blue, then call Green `/health` and `/records/shared-check`. Which isolation scope does this prove?

**Exercise 16 — Volume persistence.** Run `down` on Blue, verify `labblue_db_data` remains, then `up` Blue again. Why does `blue-owned` survive?

**Exercise 17 — Wrong project name.** Suppose two `up` commands omit `-p` in the same folder. Why can Green recreate Blue rather than starting a second project?

**Exercise 18 — Host port collision.** Render Green with `HOST_PORT=18081` without running `up`. Why can `config -q` still PASS even though parallel execution would conflict?

**Exercise 19 — Explicit volume name.** If both projects declare `db_data: {name: shared_db}`, how does volume naming change? Why never test letting two PostgreSQL instances write to one PGDATA?

**Exercise 20 — Bind mounts.** Replace the named volume with `./data:/var/lib/postgresql/data` in both projects. Despite distinct `-p` values, why would data collide?

**Exercise 21 — `container_name`.** If both `db` services set `container_name: postgres_db`, will Docker Engine let both containers exist simultaneously? How does this affect scaling?

**Exercise 22 — External network.** Both projects attach `shared-backend`. How do service discovery and network connectivity differ from the original lab?

**Exercise 23 — Secrets.** Both projects mount `/run/secrets/db_password` from different source files. Does this mean the password file is shared, or only the in-container target path?

**Exercise 24 — Secret rotation.** Green's volume already holds PGDATA with the old password when you edit the secret source file. Why doesn't PostgreSQL's role password change automatically? How do you sync it without deleting data?

**Exercise 25 — Service DNS name.** Both APIs set `DB_HOST=db`. Why doesn't Blue need `labblue-db-1`? Why is `DB_HOST=localhost` wrong inside the API container?

**Exercise 26 — CI parallelism.** Two CI jobs use distinct project names yet both publish `127.0.0.1:18081`. Propose how to allocate ports or run tests internally without host publishing.

**Exercise 27 — Runtime vs. model.** You edit `HOST_PORT` in the env file and run only `docker compose restart api`. Why can the container keep the old mapping? What command applies the new model?

**Exercise 28 — Python verification.** Run `verify_isolation.py`. Why must a read-only HTTP script be paired with SQL, volume, network, and port inspections?

**Exercise 29 — Security scope.** List at least three ways two Compose projects on one host can still impact each other despite separate networks/volumes (disk, Engine admin rights, host ports, shared mounts, or external services).

**Exercise 30 — Acceptance runbook.** Draft a report recording project labels, image ID, two host endpoints, two volume sources, two networks, two secret source paths, HTTP/SQL assertions, lifecycle persistence, and PASS/FAIL criteria.

**Exercise 31 — Fixing cross-wired data.** Blue API returns `green-owned` despite `PROJECT_LABEL=blue`. Outline a non-destructive procedure checking SQL targets, `DB_HOST`, networks, volume sources, and external DB references.

**Exercise 32 — Recovering from accidental volume deletion.** Someone runs `down --volumes` on Blue while Green runs. What happens to Blue's and Green's data? What backup/restore process is needed if Blue held critical data?

**Exercise 33 — Upgrading a shared API.** Two projects share one local image tag. Someone rebuilds that tag from new source and recreates only Green. Why can running Blue still use the old image ID while Green uses the new image ID despite identical tag names?

**Exercise 34 — Rerunning on old volumes.** `POST shared-check` returns 409 from an earlier run. How can you use a fresh traceable key to prove **two different values for the same key** across both projects without resetting PGDATA?

**Exercise 35 — Multi-project maintenance.** You want to stop Green while keeping Blue up and retaining the ability to restart Green later. Write the right `ps`/`down`/`up` commands with `-p` and `--env-file`. Why is `docker system prune -a --volumes` not valid cleanup here?

**Passing criteria:** You run two Compose projects concurrently from one file with **distinct project names, host ports, networks, named volumes, and secret source paths**; prove via **container labels/PortBindings/Mounts/Networks**, HTTP, and SQL that the same `record_key` holds two different values, private records do not leak across projects, and stopping/downing/upping one project neither stops the other nor loses data. You also catch misconfigurations in preflight rather than creating port conflicts or shared PGDATA corruption.

## 23. Takeaways

**Two independent Docker Compose projects do not need different service names or container ports.** You can reuse the same `compose.yaml` and API image, letting both `api` services listen on 8000 and both DBs listen on 5432, provided **project names** are distinct, **host ports** are allocated separately, and **named volumes/networks** are not accidentally made shared globals. In this lab, `-p labblue`/`-p labgreen` isolate backend networks and `db_data`; `--env-file` selects `18081`/`18082`, project labels, and secret sources.

The strongest proof is not two HTTP 200 responses, but **two distinct container/project labels, two distinct `PortBindings`, two distinct DB volume sources, two distinct backend networks, and the same `shared-check` key holding `blue-owned` and `green-owned` respectively**—verified via both API and SQL. Stopping, downing, or upping Blue must not interrupt Green; default `down` keeps named volumes so Blue's data survives recreation.

Finally, fixed `container_name`, external/explicit shared volumes, shared PGDATA binds, shared networks, and duplicate host ports all break independence. **Never run data-destructive tests to demonstrate a bug**; inspect rendered models and use safe assertions instead. Never run `down --volumes` or global prune to fix project mistakes, as PostgreSQL data can be lost. Compose-level independence provides **resource and lifecycle separation on a single Docker host**, not a replacement for security isolation, backups, Engine governance, or multi-host orchestration.
