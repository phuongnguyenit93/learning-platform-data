# Building an API and Database Application with a Network and Named Volume

## 1. Integrated Exercise Prompt and Required Outcomes

You are tasked with building a small task management application featuring an HTTP API and a PostgreSQL database. All components run via **Docker Compose**; the API accepts requests from the development machine, connects to PostgreSQL over a **project-private network**, and database data resides in a **named volume** so it does not disappear when containers are replaced.

This is an integrated exercise in the **Integrated Exercises** chapter, part of module **DEVOPS_DOCKER_COMPOSE**. The exercise combines skills in service declaration, image building, networking/DNS, port mapping, environment variables, file-backed secrets, healthchecks, startup dependencies, named volumes, logs, and diagnostics. The goal is not merely having two containers show `Up` status, but proving that **the API actually reads/writes PostgreSQL, isolates access paths, and preserves data across the container lifecycle**.

### 1.1. Completion Criteria

After completing the exercise, you must be able to demonstrate:

1. Running `docker compose config --quiet` succeeds before creating any resources.
2. Building the API image from `Dockerfile`; PostgreSQL runs from an official image with an explicitly pinned version.
3. Accessing the API via `http://127.0.0.1:18080` on the test Docker host.
4. The API connects to the database using hostname **`db`**, port **5432**, without using container IPs or `localhost`.
5. Services `api` and `db` belong to the same Compose network; PostgreSQL **does not publish a host port**.
6. PostgreSQL has a healthcheck; the API waits for `db` to become healthy when the stack is started with Compose.
7. Data in table `tasks` is stored in **named volume `pg_data`**, independent of the container's ephemeral filesystem.
8. The HTTP API supports **GET list**, **GET detail**, **POST create**, **PATCH status**, and **DELETE**.
9. SQL uses **parameter binding**, never concatenating JSON input into SQL statements.
10. After creating new data, running `docker compose up -d --force-recreate` or `docker compose down` followed by `up` preserves the data.
11. When temporarily stopping the DB, the readiness endpoint reflects the failure while API process liveness can still return 200; once the DB is restored, the endpoint works again.
12. Knowing how to inspect logs, status, networks, volumes, backups, and perform cleanup **without unintentionally deleting data**.

**No step requires running in production**. The lab uses dummy credentials and data, a single PostgreSQL container, and a simple HTTP server; it does not replace HA architecture, migration pipelines, authentication, TLS, connection pooling, backups, and production monitoring.

### 1.2. Target Architecture Diagram

```mermaid
flowchart TB
    HOST["Browser / curl from Docker host<br/>127.0.0.1:18080"]
    subgraph PROJECT["Compose project: api-db-lab"]
      subgraph NET["Network: app_net (bridge)"]
        API["api<br/>Python HTTP :8000<br/>GET/POST/PATCH/DELETE"]
        DB["db<br/>PostgreSQL 17 :5432<br/>healthcheck pg_isready"]
      end
      VOL[("Named volume: pg_data<br/>PostgreSQL cluster data")]
      SEC["Secret: db_password<br/>file /run/secrets/db_password"]
      API -->|"DNS db + TCP/5432<br/>Psycopg parameterized SQL"| DB
      DB -->|"PGDATA read/write"| VOL
      SEC -.->|"file mount"| API
      SEC -.->|"file mount"| DB
    end
    HOST -->|"Published 127.0.0.1:18080 → :8000"| API
```

The arrows correspond to distinct flows:

- HTTP requests travel from the **host to the API** via `ports`.
- API → DB connections travel **inside the Compose network** using service DNS `db`.
- PostgreSQL reads/writes database files to the **named volume**, not through the API.
- The secret is provided as a **file mount** to both containers; the application does not need to print the password to logs.

### 1.3. Simple Communication Contract

| Actor | Endpoint/Target | Protocol | Scope |
|---|---|---|---|
| Host → API | `127.0.0.1:18080` | HTTP | Docker host loopback only in the lab |
| API → DB | `db:5432` | PostgreSQL/TCP | Docker network `app_net` |
| PostgreSQL → volume | `/var/lib/postgresql/data` | Filesystem | Named volume `pg_data` |
| App → secret | `/run/secrets/db_password` | Readable file | Only containers granted the secret |

This table helps avoid three common misconceptions: the host port is not the DB port; `localhost` inside the API does not point to PostgreSQL; and a named volume is neither a SQL table nor a network.

## 2. Preparation and Safety Notes

### 2.1. Prerequisites

You need:

- Docker Engine running Linux containers, with Docker Compose V2 available via `docker compose`.
- Access to a **test** Docker Engine with sufficient resources for the API + PostgreSQL.
- Registry/PyPI connectivity to pull `postgres:17-alpine`, `python:3.12-slim`, and install the Psycopg package, or pre-staged images/cache.
- Bash/Zsh or PowerShell terminal, a UTF-8 text editor, and an HTTP tool such as `curl` or `Invoke-RestMethod`.
- Host port **18080** not occupied by another application.
- No real passwords or customer data used.

First commands:

```bash
docker compose version
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
```

**Checking the Docker context is critical.** If the Docker CLI points to a remote Engine, `127.0.0.1:18080` in Compose is only the loopback of the **remote Docker host**, not necessarily reachable from your laptop. `docker compose exec` commands can still inspect the application internally on that Engine.

### 2.2. Lab Directory Structure

Create a dedicated workspace:

```text
api-db-lab/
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
└── secrets/
    └── db_password.txt    # created locally, DO NOT commit
```

Open a terminal inside `api-db-lab` before running Compose commands. Do not create these lab files alongside the lesson Markdown file; these are **instructions for learners to create in their own workspace**.

Bash/Zsh:

```bash
mkdir -p api db/init secrets
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path api, db/init, secrets
```

### 2.3. Create the Demo Secret

Bash/Zsh:

```bash
printf '%s' 'LAB_ONLY_CHANGE_ME_12345' > secrets/db_password.txt
```

PowerShell 5.1+:

```powershell
Set-Content -Path secrets/db_password.txt -Value 'LAB_ONLY_CHANGE_ME_12345' -NoNewline -Encoding Ascii
```

This value is for lab use only; do not reuse it in staging/production. Do not copy real secrets into this file.

The `.gitignore` file:

```gitignore
secrets/
.env
.env.*
*.log
*.dump
*.backup
__pycache__/
```

`.gitignore` does not erase previously committed secret history. If real credentials have been committed to Git or logged, exposure handling and rotation must be performed according to policy.

**File permissions note:** file-backed secrets in local Compose may be implemented via bind mounts; support for `uid`/`gid`/`mode` has platform-dependent limitations. The lab runs the API process as the base image's default user to avoid forcing learners to open secret permissions on the host. In production, design a **non-root user**, proper secret permissions, and a dedicated DB role—never run `chmod 777` as a "quick fix".

## 3. Defining the Initial PostgreSQL Schema

### 3.1. File db/init/001_init.sql

```sql
CREATE TABLE public.tasks (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL,
    done BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT tasks_title_valid
      CHECK (char_length(BTRIM(title)) BETWEEN 1 AND 200)
);

CREATE INDEX tasks_done_idx ON public.tasks (done);

INSERT INTO public.tasks (title, done)
VALUES
    ('Kiểm tra API kết nối PostgreSQL', FALSE),
    ('Kiểm tra named volume giữ dữ liệu', FALSE);
```

When PostgreSQL **initializes a new cluster**, the official image executes `.sql` files in `/docker-entrypoint-initdb.d` in filename order. The script creates the table, primary key, check constraint, index, and two sample records.

Explanation:

| Field/Constraint | Purpose |
|---|---|
| `id BIGINT ... IDENTITY` | PostgreSQL auto-generates IDs; clients do not need to guess IDs |
| `title TEXT NOT NULL` | Title is required |
| `done BOOLEAN DEFAULT FALSE` | Completion status has a default |
| `created_at TIMESTAMPTZ` | Stores timestamp with timezone |
| `tasks_title_valid` | Enforces trimmed title length, protecting even when SQL is invoked outside the API |
| `tasks_done_idx` | Illustrative index; not a mandatory optimization for a tiny table |

**Do not build SQL by concatenating JSON data directly into queries.** The app will use Psycopg's `%s` placeholders.

### 3.2. Preconditions for the Init Script

Mechanism of the official PostgreSQL image:

1. If the data directory **does not yet contain a PostgreSQL cluster**, the entrypoint initializes the database and user using `POSTGRES_DB`/`POSTGRES_USER`/`POSTGRES_PASSWORD_FILE`.
2. It runs matching scripts in `/docker-entrypoint-initdb.d`.
3. The main PostgreSQL server starts serving connections.
4. If the volume already contains a cluster on subsequent starts, **init scripts are not re-run**.

Consequence: modifying `001_init.sql` after the first run will **not** automatically add columns or re-seed data when you call `docker compose restart db`. To change the schema of an existing database with data, use versioned migrations, backups, and controlled rollback/roll-forward—do not rely on init scripts.

**Version-specific note:** the lab pins `postgres:17-alpine` and mounts data at `/var/lib/postgresql/data`. Official PostgreSQL image version 18 changes the data path/PGDATA convention. Do not switch the tag to `latest` or `postgres:18` while keeping the same volume path without checking the upgrade documentation.

## 4. Packaging the API into Its Own Image

### 4.1. File api/requirements.txt

```text
psycopg[binary]==3.2.13
```

Psycopg 3 is the PostgreSQL adapter for Python. The `[binary]` extra installs prebuilt binaries for OS/architectures supported by pip; the example pins a fixed version for reproducibility.

For production applications, pin and verify transitive dependencies/hashes, SBOM/security policy, and native wheels for `linux/amd64` and `linux/arm64`. Do not assume the latest package or image tag is always immutable.

### 4.2. File api/Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt

COPY app.py /app/app.py

EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
```

Explanation:

- `FROM python:3.12-slim` selects Python 3.12 on a compact Linux base available across common architectures.
- `WORKDIR /app` sets the working directory inside the image.
- `COPY requirements.txt` before the source code leverages build cache when only `app.py` changes.
- `RUN pip install` happens **at build time**, requiring PyPI or a corresponding cache.
- `EXPOSE 8000` only documents the port the process will listen on; host access still requires `ports` in Compose.
- `CMD` runs Python as the container's main PID with unbuffered logs.
- This file **does not create a PostgreSQL volume** and contains no passwords.

**Intentional limitation:** the lab Dockerfile runs as the image's default user to simplify file-backed secret permissions across hosts. Production should run the API with a non-root UID/GID and minimal secret read permissions, and add TLS, authentication, resource limits, image digests, vulnerability scanning, logging, and graceful shutdown.

### 4.3. File api/.dockerignore

```dockerignore
__pycache__/
*.pyc
.venv/
venv/
.git/
.env
.env.*
secrets/
*.log
*.dump
```

The build context of service `api` is `./api`; files in `../secrets` are **not included in the build context**. `.dockerignore` is still useful to avoid pulling host artifacts/binaries and sensitive files if the project layout changes.

### 4.4. API Using Python's HTTP Server and Psycopg

To stay focused on Compose networks and volumes, the app uses `http.server` from the Python standard library instead of adding a web framework. This minimizes package dependencies, though it is **not a production-grade HTTP server for security or performance**. It is intended for local host loopback labs.

Create `api/app.py`:

```python
import json
import os
import re
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from psycopg.rows import dict_row


def log_event(event, **fields):
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "service": "api",
        "event": event,
        **fields,
    }
    print(json.dumps(payload), flush=True)


def require_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"required environment missing: {name}")
    return value


def load_settings():
    host = require_env("DB_HOST")
    name = require_env("DB_NAME")
    user = require_env("DB_USER")
    password_file = require_env("DB_PASSWORD_FILE")
    port = int(os.environ.get("DB_PORT", "5432"))

    password = Path(password_file).read_text(
        encoding="utf-8"
    ).rstrip("\r\n")
    if not password:
        raise RuntimeError("database password file is empty")

    return {
        "host": host,
        "port": port,
        "dbname": name,
        "user": user,
        "password": password,
        "connect_timeout": 3,
        "application_name": "api-db-lab",
    }


try:
    DB_SETTINGS = load_settings()
except (RuntimeError, OSError, ValueError) as exc:
    # Do not print the password; only log the configuration error type.
    log_event("configuration_failed", error_type=type(exc).__name__)
    raise SystemExit(2)


def connect_db():
    return psycopg.connect(
        **DB_SETTINGS,
        row_factory=dict_row,
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Do not print raw URL/query string to stdout.
        pass

    def send_json(self, status, payload):
        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode(
            "utf-8"
        )
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_object(self):
        # Lab limits request body to 4 KiB max.
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if size <= 0 or size > 4096:
            return None
        try:
            parsed = json.loads(
                self.rfile.read(size).decode("utf-8")
            )
        except (ValueError, UnicodeDecodeError):
            return None
        return parsed if isinstance(parsed, dict) else None

    def run_query(self, operation):
        try:
            with connect_db() as conn:
                status, payload = operation(conn)
        except (psycopg.Error, OSError) as exc:
            # Do not print connection string, SQL params, or secret.
            log_event(
                "database_request_failed",
                error_type=type(exc).__name__,
            )
            status, payload = 503, {"error": "database_unavailable"}
        self.send_json(status, payload)

    def path_and_id(self):
        path = urlsplit(self.path).path
        match = re.fullmatch(r"/tasks/([1-9][0-9]*)", path)
        item_id = int(match.group(1)) if match else None
        return path, item_id

    def do_GET(self):
        path, item_id = self.path_and_id()

        if path == "/health/live":
            self.send_json(200, {"alive": True})
            return

        if path == "/health/ready":
            def check(conn):
                # Fails if table does not exist or DB is unavailable.
                conn.execute("SELECT 1 FROM public.tasks LIMIT 1")
                return 200, {"ready": True}
            self.run_query(check)
            return

        if path == "/tasks":
            def list_tasks(conn):
                records = conn.execute(
                    """
                    SELECT id, title, done,
                           created_at::text AS created_at
                    FROM public.tasks
                    ORDER BY id
                    LIMIT 100
                    """
                ).fetchall()
                return 200, {"items": records, "count": len(records)}
            self.run_query(list_tasks)
            return

        if item_id is not None:
            def get_task(conn):
                record = conn.execute(
                    """
                    SELECT id, title, done,
                           created_at::text AS created_at
                    FROM public.tasks
                    WHERE id = %s
                    """,
                    (item_id,),
                ).fetchone()
                if record is None:
                    return 404, {"error": "task_not_found"}
                return 200, record
            self.run_query(get_task)
            return

        self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        path, _ = self.path_and_id()
        if path != "/tasks":
            self.send_json(404, {"error": "not_found"})
            return

        data = self.read_json_object()
        title = data.get("title") if data else None
        if not isinstance(title, str):
            self.send_json(400, {"error": "title_must_be_string"})
            return
        title = title.strip()
        if not 1 <= len(title) <= 200:
            self.send_json(400, {"error": "title_length_must_be_1_to_200"})
            return

        def create(conn):
            task = conn.execute(
                """
                INSERT INTO public.tasks (title)
                VALUES (%s)
                RETURNING id, title, done,
                          created_at::text AS created_at
                """,
                (title,),
            ).fetchone()
            return 201, task

        self.run_query(create)

    def do_PATCH(self):
        _, item_id = self.path_and_id()
        if item_id is None:
            self.send_json(404, {"error": "not_found"})
            return

        data = self.read_json_object()
        if not data or type(data.get("done")) is not bool:
            self.send_json(400, {"error": "done_must_be_boolean"})
            return

        def update(conn):
            record = conn.execute(
                """
                UPDATE public.tasks SET done = %s
                WHERE id = %s
                RETURNING id, title, done,
                          created_at::text AS created_at
                """,
                (data["done"], item_id),
            ).fetchone()
            if record is None:
                return 404, {"error": "task_not_found"}
            return 200, record

        self.run_query(update)

    def do_DELETE(self):
        _, item_id = self.path_and_id()
        if item_id is None:
            self.send_json(404, {"error": "not_found"})
            return

        def delete(conn):
            record = conn.execute(
                "DELETE FROM public.tasks WHERE id = %s RETURNING id",
                (item_id,),
            ).fetchone()
            if record is None:
                return 404, {"error": "task_not_found"}
            return 200, {"deleted": record["id"]}

        self.run_query(delete)


log_event(
    "server_starting",
    port=8000,
    database_host=DB_SETTINGS["host"],
)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### 4.5. Why Does This Code Prove a Real DB Connection?

The app does not return fake in-memory data:

- `connect_db()` opens a **PostgreSQL/TCP connection** to host `db` per the Compose configuration.
- `GET /health/ready` runs a SQL query against table `public.tasks`. If the DB port is closed, login fails, or the table does not exist, readiness returns 503.
- `POST /tasks` sends `INSERT ... VALUES (%s)` and receives the generated ID from PostgreSQL.
- `PATCH`/`DELETE` actually mutate data in the DB.
- Every request opens a new connection and closes it on exiting the `with` context. This is a compact choice for a lab, not production connection pooling.
- `with psycopg.connect(...) as conn` commits on success, rolls back on exception, and closes the connection on exit.
- `row_factory=dict_row` converts each query row into a dict for JSON serialization.
- `created_at::text` avoids directly serializing `datetime` objects.
- Passwords are never returned via endpoints, nor are query params with sensitive data printed to logs.

**Limitations:** this is an instructional sample without authentication/authorization, CSRF/CORS policy, idempotency keys, rate limiting, request tracing, graceful draining, general pagination, or granular HTTP error mapping. `run_query` maps all `psycopg.Error` exceptions to 503 to clearly surface dependency failures; real applications should distinguish programming/constraint errors, timeouts, SQLSTATEs, and appropriate 4xx/5xx codes.

## 5. compose.yaml: Connecting the Network and Named Volume

Create `compose.yaml` in the root directory:

```yaml
name: api-db-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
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
      - app_net
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    stop_grace_period: 30s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: api-db-lab-api:dev
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: appdb
      DB_USER: appuser
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - app_net
    ports:
      - "127.0.0.1:18080:8000"
    depends_on:
      db:
        condition: service_healthy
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
    stop_grace_period: 20s

networks:
  app_net:
    driver: bridge

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

The configuration uses Compose V2 with standard `services`, `networks`, `volumes`, and `secrets` syntax. `name: api-db-lab` provides consistent resource naming in the lab. On a shared Docker Engine, running two instances of the lab with the same project name can cause resource collisions; use `-p <unique_name>` when intentionally creating another project and adjust host ports accordingly.

### 5.1. Analyzing the Network Section

```yaml
services:
  db:
    networks: [app_net]
  api:
    networks: [app_net]

networks:
  app_net:
    driver: bridge
```

Compose creates a **project-scoped** network. If top-level `networks` is omitted, Compose automatically creates a `default` network; in this lab, `app_net` is declared explicitly for learners to observe.

On this network:

- Service `db` has DNS hostname **`db`**.
- The API sends traffic to `db:5432`; the hostname is resolved by Docker's embedded DNS.
- The DB container can be recreated and receive a new IP; the service name remains a stable reference within the network.
- No `links`, `extra_hosts`, `container_name`, static IPs, or manual `/etc/hosts` edits are needed.
- Putting the API and DB on the same network **does not mean** the DB is published to the host.
- Both containers share a project-scoped network rather than using `network_mode: host`.

### 5.2. Analyzing the Named Volume Section

```yaml
services:
  db:
    volumes:
      - type: volume
        source: pg_data
        target: /var/lib/postgresql/data

volumes:
  pg_data: {}
```

- `pg_data` is the **logical volume name** in the Compose file.
- With `name: api-db-lab`, Docker typically creates an actual volume such as `api-db-lab_pg_data`, unless overridden or configured otherwise; always verify with `docker volume ls`.
- The volume stores PostgreSQL cluster data at the exact path expected by the **PostgreSQL 17** image.
- A new container re-attaching the **same named volume** sees the previous database and tables.
- Normal `docker compose down` **does not delete named volumes**.
- `docker compose down -v` **can delete declared named volumes**; do not run it merely to "refresh" the API/DB.

A named volume differs from a bind mount: a volume is Docker-managed storage, not necessarily at an arbitrary host path you choose. Do not directly edit `PGDATA` files on the host while the server is running.

### 5.3. Analyzing the Init SQL Bind Mount

```yaml
- type: bind
  source: ./db/init/001_init.sql
  target: /docker-entrypoint-initdb.d/001_init.sql
  read_only: true
  bind:
    create_host_path: false
```

This is a **bind mount** of a SQL file from the lab source into the container, **distinct** from named volume `pg_data`. `create_host_path: false` catches forgotten files instead of silently creating a directory named like the file.

`read_only: true` prevents the container from modifying the SQL file on the host; it does **not** make the PostgreSQL data directory read-only, because the data directory is still backed by a writable volume.

### 5.4. Analyzing Secrets

```yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets: [db_password]
  api:
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets: [db_password]

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Compose mounts the secret file only for **services that declare `secrets`**, rather than mounting every secret into every container. The official PostgreSQL image supports `POSTGRES_PASSWORD_FILE` to read the password from a file during initialization; the Python API reads from `DB_PASSWORD_FILE` per `app.py`.

**Understand the limits:** file-backed secrets in local Compose are not a full vault with rotation and ACLs. Anyone with Docker Engine privileges can inspect, mount, or copy data; production requires appropriate permissions and secret sources. In the lab, `appuser` is created by `POSTGRES_USER` with database administrative privileges per the demo entrypoint, not a least-privilege production app role.

Changing the contents of `db_password.txt` **after the cluster is initialized** does not automatically update the PostgreSQL password stored inside the DB. Password rotation requires an `ALTER ROLE` / client update and verification workflow—never delete the volume for convenience.

### 5.5. Analyzing Healthcheck and depends_on

```yaml
db:
  healthcheck:
    test:
      - CMD-SHELL
      - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'

api:
  depends_on:
    db:
      condition: service_healthy
```

- `pg_isready` checks whether PostgreSQL is accepting connections; it **does not** prove the app password is right or that table `tasks` exists.
- The `$$POSTGRES_USER`/`$$POSTGRES_DB` syntax escapes `$` in Compose so the **container's shell** expands PostgreSQL's environment variables instead of Compose interpolating them on the host first.
- `-h 127.0.0.1` probes the PostgreSQL container's TCP listener. With the official init flow, this avoids reading health from the **temporary Unix-socket-only postmaster** running during init scripts.
- `depends_on.condition: service_healthy` makes Compose wait for the DB to become healthy before creating/starting the API during a coordinated `up`.
- The API healthcheck also executes `GET /health/ready`, exercising a real connection and table query to catch credential or schema issues at the application layer.

**Important warning:** `depends_on` is **not service discovery** (DNS handles that), **not runtime reconnection**, and **does not automatically restart the API if the DB becomes unhealthy later**. The API still needs safe timeouts/retries and its own readiness endpoint.

### 5.6. Analyzing Port Mapping

```yaml
ports:
  - "127.0.0.1:18080:8000"
```

In the lab:

- `18080` is the **Docker host** port.
- `8000` is the API port **inside the container**.
- `127.0.0.1` restricts publishing to the Docker host loopback on Engines that support this binding.
- PostgreSQL **has no `ports`**, because the API reaches the DB over the Docker network, so `5432` does not need to be exposed on the host.
- `EXPOSE 8000` in the Dockerfile **does not publish** a host port.

On Docker Desktop or remote Engines, loopback access behavior varies by environment; if requests fail from a client machine, check the Docker host/context before switching `ports` to `0.0.0.0`. Do not expose the DB to the Internet to "test easily".

## 6. Preflight: Verifying the Model Before Running

### 6.1. Checking Syntax and Required Files

From inside `api-db-lab`:

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --networks
docker compose config --volumes
```

Expected:

- Services: `db`, `api`.
- Network: `app_net`.
- Volume: `pg_data`.
- Secret file `./secrets/db_password.txt` has been created.
- Bind mount source `./db/init/001_init.sql` exists.
- No host port mapping for `db`.

`config --quiet` validates the Compose model, variable interpolation, and certain configuration constraints, **without guaranteeing** that images can be pulled, passwords match, PostgreSQL init succeeds, or API SQL queries are valid.

### 6.2. Checking for Sensitive Data Before Sharing Output

```bash
docker compose config --images
docker compose config --hash
```

`--images` lists image references; `--hash` prints service configuration hashes as supported by your Compose version. These checks help inspect the resolved model but **do not replace runtime testing**.

**Never paste full `docker compose config` or `docker inspect` output publicly when working with real stacks**, as interpolated environments may contain passwords, tokens, or sensitive host paths. The lab uses a secret path and demo user; production requires proper data classification.

### 6.3. A Pre-Run Gate Checklist

```text
[ ] Docker context = test Engine, NOT production
[ ] Working directory = api-db-lab
[ ] compose.yaml has exactly 2 services: api and db
[ ] api only publishes 127.0.0.1:18080
[ ] db does not publish 5432 to the host
[ ] local secret file is ignored in Git
[ ] app.py, Dockerfile, requirements.txt exist
[ ] db/init/001_init.sql exists and is readable
[ ] named volume pg_data is not mistakenly marked external/fixed name
[ ] Disk space is sufficient to build image and init DB
```

If the Docker Engine holds other people's important data, use a distinct project name or an isolated lab VM. A project name scopes **Compose resources**, but does not replace Docker Engine access control.

## 7. Building and Running the Full Stack

### 7.1. Build the Image and Wait for Both Services to Be Healthy

```bash
docker compose up -d --build --wait --wait-timeout 120
```

`--build` instructs Compose to build the API image from the Dockerfile. `--wait` tells the CLI to wait for services to reach running/healthy state; older Docker Compose V2 releases might not support this flag.

If your version does not support `--wait`:

```bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=80 db api
```

Then wait until DB/API health transitions to `healthy` before calling the API.

**Do not treat a "Started" line in `up` output as proof that the DB schema is valid**. Only API readiness executes real SQL.

### 7.2. Checking Status

```bash
docker compose ps -a
docker compose logs --tail=60 --timestamps db
docker compose logs --tail=60 --timestamps api
```

Expected states:

| Service | State | Condition |
|---|---|---|
| `db` | Up (healthy) | `pg_isready` accepts TCP connections |
| `api` | Up (healthy) | Internal HTTP request to `/health/ready` successfully queries `tasks` |
| Network | Created | Both API and DB attached to `app_net` |
| Volume | Created | `pg_data` mounted to PGDATA directory |
| API image | Built | Tag `api-db-lab-api:dev` present in local image store |

If the API is unhealthy, do not start by endlessly raising retries. Check DB logs, schema, password file, and connectivity.

### 7.3. Checking HTTP Readiness

On a local Docker host, Bash/Zsh:

```bash
curl -i http://127.0.0.1:18080/health/live
curl -i http://127.0.0.1:18080/health/ready
```

Expected:

```text
HTTP/1.0 200 OK
...
{"alive": true}

HTTP/1.0 200 OK
...
{"ready": true}
```

The lab's HTTP server uses `BaseHTTPRequestHandler`, so it may emit an HTTP/1.0 status line; that is not a Compose error.

On PowerShell:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/health/live'
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/health/ready'
```

In **Windows PowerShell 5.1**, `curl` may be an alias for `Invoke-WebRequest`. To use Bash-style `curl`, invoke `curl.exe` explicitly or use `Invoke-RestMethod`.

### 7.4. If the Docker Engine Is Remote

`ports: 127.0.0.1:18080:8000` binds on the **remote Docker host's** loopback, not directly on your laptop. You can query the API from inside the container to verify without widening the host binding:

```bash
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).read().decode())"
```

If access from another client machine is needed, use an approved network/SSH tunnel approach. Do not change `127.0.0.1` to `0.0.0.0` on a public host just to bypass a connection failure.

## 8. Testing Real CRUD API Operations with PostgreSQL

### 8.1. GET List of Seeded Records

```bash
curl -i http://127.0.0.1:18080/tasks
```

Illustrative JSON:

```json
{
  "items": [
    {
      "id": 1,
      "title": "Kiểm tra API kết nối PostgreSQL",
      "done": false,
      "created_at": "2026-11-30 03:00:00+00"
    },
    {
      "id": 2,
      "title": "Kiểm tra named volume giữ dữ liệu",
      "done": false,
      "created_at": "2026-11-30 03:00:00+00"
    }
  ],
  "count": 2
}
```

The `created_at` value is an **example timestamp** that depends on when the DB executed the script. If the volume was previously initialized, IDs/record counts may differ; use `GET /tasks` and SQL to verify actual state.

PowerShell:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/tasks'
```

### 8.2. POST to Add a Task

Bash/Zsh:

```bash
curl -i -X POST http://127.0.0.1:18080/tasks \
  -H 'Content-Type: application/json' \
  --data '{"title":"Hoàn thành bài Docker Compose tổng hợp"}'
```

PowerShell:

```powershell
$body = ${ title = 'Hoàn thành bài Docker Compose tổng hợp' } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18080/tasks' -ContentType 'application/json' -Body $body
```

Expect `HTTP 201` and a response containing the auto-generated ID (usually 3 on a brand-new database). Never hardcode IDs by assumption in production code; clients must read the actual ID from the response.

### 8.3. GET Task Details

If POST returned `id=3`:

```bash
curl -i http://127.0.0.1:18080/tasks/3
```

If your ID differs, replace `3` with the ID from the POST JSON response.

### 8.4. PATCH `done` Status

Bash/Zsh:

```bash
curl -i -X PATCH http://127.0.0.1:18080/tasks/3 \
  -H 'Content-Type: application/json' \
  --data '{"done":true}'
```

PowerShell:

```powershell
$body = ${ done = $true } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Patch -Uri 'http://127.0.0.1:18080/tasks/3' -ContentType 'application/json' -Body $body
```

Expect the returned task to have `done: true`.

### 8.5. DELETE a Selected Task

Delete only a task **you intentionally created** in the lab:

```bash
curl -i -X DELETE http://127.0.0.1:18080/tasks/3
```

Example response:

```json
{"deleted": 3}
```

If your next step is to **verify data persistence across recreate**, **create one more new task and DO NOT delete it**. We will use it as a marker.

### 8.6. Error Cases to Verify

| Request | Expected | Meaning |
|---|---|---|
| `GET /tasks` | 200 | DB list read succeeds |
| `GET /tasks/999999` | 404 | Record not found |
| `POST /tasks` with `{"title":"abc"}` | 201 | DB insert succeeds |
| `POST /tasks` with `{"title":""}` | 400 | API rejects empty input |
| `PATCH /tasks/1` with `{"done":true}` | 200 | DB transactional update succeeds |
| `PATCH /tasks/1` with `{"done":"true"}` | 400 | String differs from JSON boolean |
| `DELETE /tasks/999999` | 404 | No record to delete |
| `GET /health/ready` when DB is down | 503 | Readiness detects dependency failure |
| `GET /health/live` when DB is down | 200 if API process is alive | Liveness does not depend on DB |

The API enforces a 4 KiB limit on JSON input and returns up to 100 tasks on the list endpoint; production workloads require pagination, limits, authentication, and stricter request validation.

### 8.7. SQL Injection: Why Use Parameter Binding?

Correct snippet in `app.py`:

```python
record = conn.execute(
    "SELECT id, title FROM public.tasks WHERE id = %s",
    (item_id,),
).fetchone()
```

The `item_id` parameter is bound by the driver as a **value**, not concatenated into the SQL string. Similarly, `title` on insert uses `VALUES (%s)`.

**Do not write:**

```python
# ANTI-PATTERN: never concatenate input to build SQL strings.
query = "INSERT INTO public.tasks (title) VALUES ('" + title + "')"
```

Input containing quotes can break syntax or become a SQL injection vulnerability. Psycopg placeholders protect **values**; if dynamically constructing table/column names, use safe identifier quoting such as `psycopg.sql.Identifier`—never pass identifiers via value placeholders.

## 9. Verifying Network Connectivity with Docker CLI

### 9.1. Service DNS Name `db` Works

The API and DB share `app_net`. Invoke DNS resolution inside the **API container**:

```bash
docker compose exec -T api python -c "import socket; print('db resolves to:', socket.gethostbyname('db'))"
```

The result is a dynamic IP on the Docker network, e.g., `172.20.0.2`. **Do not hardcode that IP** in the app or Compose file: the IP can change after recreate.

Test TCP connectivity:

```bash
docker compose exec -T api python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); print('db TCP reachable:', s.getpeername()); s.close()"
```

This only verifies a TCP connection, **not** SQL authentication. Calling `/health/ready` and testing CRUD prove the API actually uses PostgreSQL.

### 9.2. Inspecting the Created Docker Network

```bash
docker network ls --filter label=com.docker.compose.project=api-db-lab
```

Compose usually creates `api-db-lab_app_net`. Inspect metadata:

```bash
docker network inspect api-db-lab_app_net
```

Verify that container IDs/names for `api` and `db` are attached to the network. IP addresses depend on the Engine/driver and are not static configuration.

When running with `docker compose -p another-name`, the actual network name changes with the project, so use `docker network ls` output instead of hardcoding `api-db-lab_app_net`.

### 9.3. Distinguishing Service DNS and localhost

From the **API container**:

```text
db:5432          -> PostgreSQL over Docker network
127.0.0.1:5432   -> the API container itself, usually NO PostgreSQL here
127.0.0.1:8000   -> HTTP server inside the API container
```

From the **local Docker host**:

```text
127.0.0.1:18080  -> published API port
127.0.0.1:5432   -> not published by lab; if listening, it is another service
```

From the **PostgreSQL container**:

```text
127.0.0.1:5432   -> PostgreSQL of the db container itself
api:8000         -> HTTP server of service api on the same network
```

Do not diagnose a "broken Compose network" when the API code actually has `DB_HOST=localhost`.

### 9.4. Why Can the API Connect When DB Has No `ports`?

`ports` only publishes a container port to an interface/port on the **Docker host**. Two services on the same Docker bridge network connect directly to each other's **internal container ports** via service DNS.

Omitting host publishing for `5432` reduces host-level exposure, but it **is not a complete firewall** against other containers or users with Engine privileges. Production deployments still need separate frontend/backend networks, DB roles, ACLs/firewalls, TLS, and infrastructure access control.

## 10. Verifying the Named Volume and Data Persistence

This is the most important mandatory section of the exercise.

### 10.1. Create a Data "Marker"

Before recreating, send a POST to create a new task:

```bash
curl -i -X POST http://127.0.0.1:18080/tasks \
  -H 'Content-Type: application/json' \
  --data '{"title":"PERSISTENCE-CHECK-DO-NOT-DELETE"}'
```

Record the task's **actual ID** and verify that `GET /tasks` includes the title `PERSISTENCE-CHECK-DO-NOT-DELETE`.

You can also inspect directly via SQL:

```bash
docker compose exec -T db \
  psql -U appuser -d appdb \
  -c "SELECT id, title, done FROM public.tasks ORDER BY id;"
```

`psql` inside the DB container connects via the official lab image's internal Unix socket; host port `5432` does not need to be opened. In production systems, application and backup DB accounts must follow least privilege rather than using the demo superuser model.

### 10.2. Inspect the Volume Before Replacing Containers

```bash
docker volume ls --filter label=com.docker.compose.project=api-db-lab
docker volume inspect api-db-lab_pg_data
```

`api-db-lab_pg_data` is the typical name when top-level `name: api-db-lab` is set; if missing, check the actual output of `volume ls`. Inspect:

- `Name`, `Driver`, `Mountpoint` (Engine/OS dependent).
- Labels relating to the project and logical volume name.
- Volume presence while containers are running.

**Do not modify the volume's Mountpoint directly** via the host filesystem. PostgreSQL manages WAL and data files; copying or editing them while the database is running is not a consistent backup.

### 10.3. Recreate Containers While Preserving the Volume

Once the marker data exists, run:

```bash
docker compose up -d --force-recreate --no-build
docker compose ps -a
```

`--force-recreate` instructs Compose to replace containers even when the configuration has not changed. It can cause brief API downtime; run this only in the lab.

Once DB/API are healthy again:

```bash
curl -i http://127.0.0.1:18080/health/ready
curl -i http://127.0.0.1:18080/tasks
```

**PASS outcome:** the task titled `PERSISTENCE-CHECK-DO-NOT-DELETE` is still present, even though container IDs may have changed.

Why?

- PostgreSQL data lives in named volume `pg_data`.
- The new container mounts that same volume.
- The init script does not re-run because the data directory already holds a cluster.
- The API queries the DB by service DNS, independent of the old container IP.

### 10.4. Down Then Up: Containers/Networks Removed, Data Remains

```bash
docker compose down
docker volume ls --filter label=com.docker.compose.project=api-db-lab
docker compose up -d --build
docker compose ps -a
```

Wait for services to become healthy, then:

```bash
curl -i http://127.0.0.1:18080/tasks
```

The marker task must still exist. `docker compose down` removes the project's containers and network, but **preserves named volumes by default**. On the next `up`, the network is recreated and the data volume is re-attached.

### 10.5. Distinguishing Commands That Affect Data

| Operation | Containers | PostgreSQL Named Volume |
|---|---|---|
| `docker compose restart api` | Restarts API container | Does not delete data |
| `docker compose restart db` | Restarts DB | Normally preserves volume/data |
| `docker compose up -d --force-recreate` | Recreates containers | Preserves declared volumes |
| `docker compose down` | Removes project containers/networks | **Preserves** named volumes |
| `docker compose down -v` | Removes containers/networks and associated volumes | **Risks deleting all lab DB data** |
| `docker volume rm <volume>` | Deletes a specific volume when permitted | Can cause unrecoverable data loss without backups |
| `docker system prune --volumes` | Prunes resources/volumes within command scope | Never use as an application troubleshooting step |

**Do not run `down -v` during the persistence verification exercise.** It is a data-destructive action, not a step to refresh the API image.

### 10.6. Will Changing the Project Name Show the Same Data?

For example, running the same `compose.yaml` with:

```bash
docker compose -p api-db-lab-copy up -d
```

Compose creates another project, typically with volume `api-db-lab-copy_pg_data`. Its data will **not be the same** as `api-db-lab_pg_data`. To run both simultaneously on the same Engine, you must also change the host port because both bind 18080.

Do not jump to "DB lost data" when you are actually looking at **another project's named volume**. Check `docker context show`, the project name, and `docker volume ls` before touching backup/restore.

## 11. Healthchecks, Startup Dependencies, and Runtime Failures

### 11.1. Four Distinct States

| State | What Does It Measure? | What to Understand |
|---|---|---|
| Container running | Is the main PID alive? | Does not prove the API is serving properly |
| DB healthy | Does `pg_isready` see PostgreSQL accepting connections? | Does not prove SQL/schema/app credentials |
| API liveness | Does `GET /health/live` return 200? | HTTP process is still responding |
| API readiness | Does `GET /health/ready` query PostgreSQL/table `tasks`? | API can serve DB-backed workloads |

For example, if the API stays Running while the DB is stopped: `/health/live` can return 200 while `/health/ready` returns 503. That is an intentional design, not two contradicting endpoints.

### 11.2. Temporarily Stopping the Database to Observe Failure

**Lab project only**, never against a production DB:

```bash
docker compose stop db
docker compose ps -a
```

From the Docker host:

```bash
curl -i http://127.0.0.1:18080/health/live
curl -i http://127.0.0.1:18080/health/ready
curl -i http://127.0.0.1:18080/tasks
```

Expected:

- API liveness: 200, as long as the Python process is running.
- Readiness: 503 with JSON `{"error":"database_unavailable"}`.
- GET /tasks: 503; no stale data returned from fake cache or filesystem.
- App logs show `database_request_failed` without **containing any password**.

Start the DB again:

```bash
docker compose start db
docker compose ps -a
docker compose logs --tail=50 db api
```

Wait for PostgreSQL to become healthy, then call `/health/ready` and `/tasks` again. Because the API opens a fresh connection per request, it recovers connectivity once the DB returns without needing to recreate the API container.

**Do not assume Compose performs runtime retries.** The API code and per-request connection handling are why the lab recovers.

### 11.3. Does a Healthcheck Automatically Restart a Container?

Not by default. When a healthcheck fails beyond its retry threshold, Docker Engine marks the container `unhealthy`. Being unhealthy **does not trigger a restart loop** by itself, and `depends_on.condition: service_healthy` does not continuously restart the API if the DB later becomes unhealthy.

Production self-healing requires appropriate restart policies, orchestrators, and monitoring, along with safe transactions, connection pooling, idempotency, and graceful shutdown.

### 11.4. What If the Database Lacks Tables While `pg_isready` Is Healthy?

Once the PostgreSQL port accepts connections, `pg_isready` can report healthy even if the application schema is missing in an old cluster or after a failed migration. The API healthcheck `/health/ready` will fail because querying `public.tasks` fails.

Do not inflate `start_period` or `retries` to mask missing tables. Verify you are using the right volume/project; run schema migrations per procedure rather than deleting the volume.

## 12. Controlled Logs and Diagnostic Commands

### 12.1. Inspecting the Right Service with Bounded Output

```bash
docker compose ps -a
docker compose logs --tail=50 api
docker compose logs --tail=80 db
docker compose logs --since=10m --timestamps api db
```

When errors occur, scope by service and time window instead of dumping entire logs upfront. API log entries only emit `event`/`error_type` so SQL parameters and secrets are not printed.

### 12.2. Reading Actual Health Metadata

Bash/Zsh:

```bash
id="$(docker compose ps -q api)"
docker inspect "$id" --format '{{json .State.Health}}'
```

PowerShell:

```powershell
$id = docker compose ps -q api
if ($id) {
    docker inspect $id --format '{{json .State.Health}}'
}
```

If a container does not exist or was not created, `id` is empty; check `ps -a` and `up` output rather than passing an empty ID to `inspect`.

### 12.3. Inspecting PostgreSQL SQL Directly

```bash
docker compose exec -T db \
  psql -U appuser -d appdb \
  -c "SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE done) AS completed FROM public.tasks;"
```

If SQL record counts do not match the API, check that the app uses the expected `DB_HOST`, `DB_NAME`, network, project, and database instance.

### 12.4. Isolating Failures by Layer

```mermaid
flowchart TD
    ERR["API request fails / DB unreadable"]
    CTX["Check Engine + project<br/>docker context show, ps -a"]
    MODEL{"Compose config valid?"}
    CONFIG["Fix YAML/build paths/secret source"]
    STATE{"db container healthy?"}
    DBLOG["DB logs / PGDATA / init / password"]
    DNS{"api resolves db?"}
    NET["Network attachments/DNS/service name"]
    AUTH{"API readiness query passes?"}
    APP["Credentials, schema, SQL, permissions"]
    VERIFY["CRUD + persistence recheck"]
    ERR --> CTX --> MODEL
    MODEL -->|"No"| CONFIG --> VERIFY
    MODEL -->|"Yes"| STATE
    STATE -->|"No"| DBLOG --> VERIFY
    STATE -->|"Yes"| DNS
    DNS -->|"No"| NET --> VERIFY
    DNS -->|"Yes"| AUTH
    AUTH -->|"No"| APP --> VERIFY
    AUTH -->|"Yes"| VERIFY
```

This flowchart separates **Compose model errors**, **startup errors**, **network/DNS errors**, **database errors**, **application errors**, and **persistence issues**. Never "fix" everything by running `docker compose down -v`.

## 13. Managing Database Schema After Initial Bootstrap

### 13.1. Why Not Edit `001_init.sql` and Restart?

Suppose you add a column:

```sql
ALTER TABLE public.tasks
ADD COLUMN priority INTEGER NOT NULL DEFAULT 1;
```

to `001_init.sql` and run:

```bash
docker compose restart db
```

PostgreSQL **will not** apply the new statement to an already-existing cluster inside `pg_data`. Init scripts belong to **empty database initialization**, unlike schema migrations on a database holding data.

### 13.2. Proper Migration Direction

For post-bootstrap changes, the conceptual workflow is:

1. Back up and verify restore capability.
2. Write a **versioned** SQL migration (e.g., `002_add_priority.sql`) instead of editing historical init scripts that already ran.
3. Verify compatibility with the current app version; if needed, follow expand → deploy → contract.
4. Run migrations **once** via a locked, version-tracked job/pipeline.
5. Verify schema, data, and API after the migration.
6. Do not run migrations inside the entrypoint of every API replica.
7. Maintain a rollback/roll-forward/backup plan for incompatible DDL.

Syntax illustration only—**do not run on a DB with real data without approval**:

```sql
BEGIN;
ALTER TABLE public.tasks
ADD COLUMN IF NOT EXISTS priority INTEGER NOT NULL DEFAULT 1;
COMMIT;
```

`IF NOT EXISTS` only avoids duplicate-column errors; it **does not replace** a migration ledger or type/default/version checks. If you run this in the lab, record that it alters persistent schema and update app/SQL tests accordingly.

### 13.3. Preserving Data During PostgreSQL Major Version Upgrades

`postgres:17-alpine` and `postgres:18` can differ in major version and data layout. Do not change the image tag to a new major version and attach old PGDATA expecting the server to auto-upgrade the cluster.

You need a PostgreSQL `pg_upgrade`, logical dump/restore, or supported upgrade procedure, along with backups and rehearsal. Named volumes **preserve bytes**, not **on-disk format compatibility across major versions**.

## 14. Security and Lab Scope Limitations

### 14.1. What Is Protected in the Lab

- The API publishes only to host loopback `127.0.0.1`.
- PostgreSQL does not publish `5432` to the host.
- API and DB communicate over service DNS on the project bridge network.
- The password lives in a local secret file, not hardcoded in the image/`compose.yaml`.
- The init SQL bind mount is read-only, and API source resides in its own build context.
- SQL value parameters use Psycopg placeholders, preventing injection via title/ID.
- No `privileged: true`, `network_mode: host`, or Docker socket bind mount.
- Named volume data is preserved across `down`/recreate, preventing accidental lifecycle data loss.

### 14.2. What Is **Not** Production-Ready Yet

| Component | Present in Lab | Typically Required in Production |
|---|---|---|
| HTTP API | Simple HTTP server and loopback port | Production web server, TLS, authn/authz, rate limiting |
| Docker image | Python slim + pinned Psycopg version | Digest pinning, scanning, SBOM, provenance, base patching |
| Container user | Image default user | Non-root user, minimal capabilities, read-only rootfs where feasible |
| Database user | `POSTGRES_USER=appuser` for demo | Separate bootstrap/superuser, migrator, and least-privilege app roles |
| Secret | Local file-backed Compose secret | Secret manager, rotation, ACLs, auditing per platform |
| DB network | No host published port | Network segmentation, firewalls, encryption/TLS as needed |
| Data | Single local named volume | Backups/PITR, restore drills, HA/replication, capacity planning |
| Health | `pg_isready` + SQL readiness | SLOs/alerts, traffic gating, controlled dependency degradation |
| Query handling | New connection per request | Connection pool, timeout budgets, retry/idempotency, structured errors |
| HTTP requests | Basic JSON limits | Schema validation, auditing, privacy controls |
| Build | `docker compose up --build` | CI build/test/sign/publish, then deploy by pinned digest |

**Specifically:** in the official PostgreSQL image, the `POSTGRES_USER` role is used for initialization and holds cluster administrative privileges for demo convenience. Never let a production API run with a superuser role just because the lab did.

### 14.3. Do Not Confuse Network Isolation with Database Authorization

Docker networks handle routing and connectivity scoping at the network layer. They **do not** replace passwords/roles, application access control, or Docker daemon permissions.

Even without publishing `5432`:

- Other containers attached to the same network can still attempt DB connections.
- Users with Docker Engine privileges can `exec`, inspect, or mount volumes.
- Service name `db` is not a security secret.
- A leaked password must still be properly rotated.

### 14.4. Avoid Storing Credentials in Environment Variables When Safer Options Exist

You can configure `POSTGRES_PASSWORD` directly under `environment` for demos, but environment variables live in container metadata and can appear in `docker compose config` or inspect output. File-backed secrets reduce part of that exposure surface, though they **do not replace** a secret manager or least privilege.

For real applications, classify clearly:

```text
DB_HOST, DB_PORT, DB_NAME          -> non-secret config
DB_USER                           -> internal identity/config
DB_PASSWORD_FILE                  -> file path, not the password
/run/secrets/db_password          -> secret value, never log / never commit
```

## 15. Progressive Extension Exercises

### 15.1. Extension A — Isolating Test from Dev via Project Name and Port

Goal: run two stacks on the same Engine **without** sharing a named volume.

You can create `compose.test.yaml`:

```yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18081:8000"
```

**Version note:** the `!override` syntax is supported in recent Docker Compose releases (**2.24.4+**). If your CLI does not support this tag, use an alternative supported by your version—such as leaving `ports` out of the base file and declaring ports per override, or interpolating a host port variable with a different value.

More broadly compatible alternative **without `!override`**: adjust your lab copy to:

```yaml
ports:
  - "127.0.0.1:${API_HOST_PORT:-18080}:8000"
```

Then set `API_HOST_PORT=18081` in the shell/`--env-file` when starting the second project alongside `-p api-db-lab-test`. Remember to verify both port and volume: `-p` isolates Compose resources, but host ports **remain shared host resources**.

**Do not apply both variants simultaneously.** This is an advanced exercise in multi-environment management, not mandatory for the core lab.

### 15.2. Extension B — Testing HTTP Requests When the DB Is Stopped

1. Send `GET /health/ready` while DB is healthy → 200.
2. `docker compose stop db`.
3. Verify `GET /health/live` still returns 200 while `/health/ready` → 503.
4. `docker compose start db`, wait for healthy.
5. Verify GET/POST work again and previous data remains intact.

Explain why `depends_on` does not automatically "keep the DB healthy".

### 15.3. Extension C — Proving Host Port vs. Container Port

Change the API host port from 18080 to 18082 in a lab copy (keeping container port 8000 unchanged), and apply via `docker compose up -d` with recreation as needed.

Compare:

- From host: `127.0.0.1:18082`.
- From API container: `127.0.0.1:8000`.
- From DB container: `api:8000` over the network.
- API → PostgreSQL still uses `db:5432`.

Do not publish the DB port just to test this behavior.

### 15.4. Extension D — Adding a Smoke Test Service

A test service can attach to `app_net` and wait for the API to become healthy before checking HTTP:

```yaml
services:
  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        with urllib.request.urlopen(
            "http://api:8000/health/ready", timeout=5
        ) as response:
            payload = json.load(response)
        assert payload["ready"] is True
        print("SMOKE PASS")
```

This is an **addition to `compose.yaml`**, not a standalone Compose file. Once added, you can run:

```bash
docker compose --profile test run --rm smoke
```

`run --rm` deletes the one-off smoke container on exit; **it does not delete the DB named volume**. In CI, inspect the command's **exit code** rather than trusting a log string like PASS if the command failed.

### 15.5. Extension E — Backing Up and Restoring into an Isolated Target

To explore persistence further, export a **logical PostgreSQL dump** from the lab DB and practice restoring into a new project/cluster. Do not use `docker cp` on raw PGDATA while the DB is writing as a consistent backup.

Example creating an archive inside the DB container:

```bash
docker compose exec -T db \
  pg_dump -U appuser -d appdb -Fc -f /tmp/appdb.dump
```

To copy the binary file to the host, use `docker cp` to avoid corrupting binary output through PowerShell text redirection:

```bash
mkdir -p backups
id="$(docker compose ps -q db)"
docker cp "${id}:/tmp/appdb.dump" ./backups/appdb.dump
```

This is **not yet** a production backup: you still need checksums, encryption, retention, off-host copies, globals/roles, extensions, and **restore drills**. Do not overwrite `api-db-lab` with a restore while it holds data you want to keep.

## 16. Lab Troubleshooting

| Symptom | Common Cause | Check / Fix |
|---|---|---|
| `docker compose config` reports YAML error | Bad indentation, type, or field | `config --quiet`, inspect the exact YAML file |
| `failed to read dockerfile` | Wrong `api/Dockerfile` location or context | Run from root, verify `build.context: ./api` |
| `pip install` fails during build | Network/registry/Python wheel issue | Inspect build output, PyPI access, package/version/arch |
| `secrets/db_password.txt not found` | Forgot to create file or wrong working directory | Create the demo secret; do not put passwords in YAML |
| `file is a directory` at init.sql | Source file missing, created as directory previously | Verify path/file; do not delete paths holding data to keep |
| PostgreSQL exits immediately during init | Empty secret, permissions, stale volume, or init SQL error | `logs db`, check secret source and PGDATA state |
| DB `healthy` but API `unhealthy` | DB accepts TCP but app schema/credentials fail | `logs api`, `/health/ready`, inspect tables/roles |
| API `connection refused` | DB stopped/not listening or wrong host | `ps -a`, `DB_HOST=db`, `pg_isready` |
| API `could not translate host name` | DNS/network mismatch | `docker network inspect`, `networks`, service name |
| API uses `localhost:5432` and fails | Localhost is the API container itself | Use service hostname `db` |
| Host curl `127.0.0.1:18080` fails | Wrong Engine/port or API not started | `context show`, `ps -a`, API logs |
| `port is already allocated` | Host port 18080 occupied by another process | Choose another lab host port; keep DB container port 5432 |
| DB does not publish 5432, yet API connects | Expected behavior | Network DNS + container port suffice |
| `POST /tasks` returns 400 | Invalid JSON/title or oversized request body | Fix payload, HTTP Content-Type/body |
| `POST /tasks` returns 503 | DB error, credential/schema/connect timeout | Check `logs api db`, readiness |
| `GET /tasks` only shows two seed rows | No successful POST yet or different project/volume | Check 201 response, SQL, and project name |
| Edited init.sql but table unchanged | Init script runs only on empty data directory | Use separate migrations; do not delete volume |
| Data survives `up --force-recreate` | Named volume retains data | Expected behavior and core goal of the lab |
| Data survives `down` | Named volume is not deleted | Expected behavior |
| Changed `-p` and saw empty DB | New project creates a new volume | `volume ls`, do not delete the old volume |
| Updated password file and API returns 503 | Cluster password was not rotated | Rotate DB role password cleanly, update client |
| `pg_isready` healthy but SQL auth fails | Probe does not verify app credentials | Use SQL readiness in API, verify role |
| Docker CLI is ARM but image fails | Platform mismatch across builder/Engine/manifest | `docker version`, image manifest, build context |
| API started but healthcheck fails to run | Image missing Python or wrong health URL | Check Dockerfile and `State.Health` |
| Data lost after cleanup | Ran `down -v`/volume delete or switched project | Check backups and volume names; avoid destructive commands |
| PGDATA files unwritable | Volume permissions, user, SELinux/rootless/platform | Inspect DB logs/mounts, never `chmod 777` host-wide |
| DB does not initialize tables on first run | SQL script error or data volume non-empty | `logs db`, check init directory and volume lifecycle |

### 16.1. Quick Investigation Command Set

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=80 --timestamps api db
docker network ls --filter label=com.docker.compose.project=api-db-lab
docker volume ls --filter label=com.docker.compose.project=api-db-lab
```

Lowest-risk approach: **read state and evidence first**, fix the exact layer (build, network, credentials, schema, volume), and only then recreate services in a controlled way. Never use `docker compose down -v`, `docker volume rm`, or prune unconditionally to "wipe away errors".

## 17. Lab Report Template and Grading Rubric

After the lab, learners should fill out a short report:

```text
Exercise: API + PostgreSQL + Compose network + named volume
Docker context/Engine: <verified>
Compose project name: api-db-lab
API image: api-db-lab-api:dev
DB image: postgres:17-alpine
Network (actual name): <docker network ls>
Named volume (actual name): <docker volume ls>
DB published host port: NONE

PRECHECK
docker compose config --quiet: PASS/FAIL
Dockerfile/API build: PASS/FAIL
db healthcheck: PASS/FAIL
api readiness query: PASS/FAIL

FUNCTIONAL
GET /tasks seeded records: PASS/FAIL
POST creates task: PASS/FAIL, returned ID: <id>
GET /tasks/<id>: PASS/FAIL
PATCH done true: PASS/FAIL
DELETE selected lab task: PASS/FAIL
Invalid JSON/title rejected: PASS/FAIL

NETWORK
API resolves hostname db: PASS/FAIL
API connects to db:5432: PASS/FAIL
DB not published on host: PASS/FAIL

PERSISTENCE
Marker task title: PERSISTENCE-CHECK-DO-NOT-DELETE
After force-recreate: PRESENT/MISSING
After down + up: PRESENT/MISSING
Named volume identity recorded: YES/NO

FAILURE TEST
After docker compose stop db:
  /health/live = <status actually observed>
  /health/ready = <status actually observed>
After docker compose start db:
  /health/ready = <status actually observed>
  Marker task = PRESENT/MISSING

CLEANUP
docker compose down (without -v): DONE/NOT DONE
Named volume retained: YES/NO
Data-delete command executed: NO
Known limitations: <fill in>
```

PASS/FAIL labels and IDs in the template **must be filled from actual observed results**, never copied verbatim as a tested report.

### 17.1. Suggested Rubric

| Area | Weight | Passing Criteria |
|---|---:|---|
| Compose model, Dockerfile, and build | 20% | Valid YAML, 2 services, image/API start |
| Network/DNS/ports | 20% | `db:5432`, no DB host port, API on loopback |
| Named volume and data persistence | 25% | Task marker survives recreate and down/up |
| API CRUD, SQL parameterization | 20% | Correct GET/POST/PATCH/DELETE, 400 on bad input |
| Healthcheck, secrets, troubleshooting | 15% | DB healthy, SQL readiness, no password leaks |

Total 100%. In a learning context, **volume persistence** carries higher weight because it distinguishes "running a demo" from "understanding container data state".

## 18. End-of-Lab Self-Check Checklist

1. Working directory is the folder containing `compose.yaml`.
2. Verified the test Docker context/Engine.
3. Created `api/app.py`, `Dockerfile`, and `requirements.txt` accurately.
4. Created `db/init/001_init.sql` **before the first PostgreSQL initialization**.
5. Created the demo secret file without committing it.
6. `docker compose config --quiet` passes.
7. `docker compose up -d --build` creates two containers.
8. `docker compose ps` shows DB and API healthy.
9. API is published on host loopback 18080; DB has no host port.
10. Both services are on `app_net`.
11. API uses `DB_HOST=db` and container port 5432.
12. DNS `db` resolves from inside the API container.
13. `/health/ready` runs a successful SQL query.
14. POST creates a new record with an ID generated by PostgreSQL.
15. PATCH/DELETE genuinely mutate the DB.
16. Invalid JSON/title/boolean inputs are rejected with HTTP 400.
17. Queries use `%s` placeholders instead of string concatenation into SQL.
18. Data directory is mounted from named volume `pg_data`.
19. Marker data survives `--force-recreate`.
20. Marker data survives `down` followed by `up`.
21. Understand that editing `init.sql` does not affect an existing cluster.
22. Can distinguish `/health/live` and `/health/ready` when DB is stopped.
23. Know when migrations are needed instead of bootstrap init scripts.
24. Understand security boundary: network does not replace DB auth/roles.
25. Did not use `down -v` or prune to fix operational errors.
26. Recorded network/volume/project names and test outputs in the report.
27. Know how to clean up containers while preserving data.
28. Know that production requires backups, non-root execution, least-privilege app DB roles, TLS, and dedicated CI/CD.

## 19. Self-Test Exercises

### Question 1 — Why does the API connect using `db`?

The API and PostgreSQL both belong to `app_net`. Why is `DB_HOST=db` better than an IP address like `172.20.0.2`?

**Answer:** Docker's embedded DNS resolves service name `db` on the project network. Container IPs can change on recreation, whereas service names remain stable at the Compose network layer.

### Question 2 — Where is `localhost`?

Inside the API container, does connecting to `127.0.0.1:5432` reach the PostgreSQL container?

**Answer:** No. `127.0.0.1` is the **API container's** own loopback; you must use `db:5432` to reach the DB service.

### Question 3 — Must the DB port be published?

In the lab, PostgreSQL has no `ports`. Can the API still query the DB?

**Answer:** Yes, because both services share a network. `ports` is only needed to publish to the Docker host; container-to-container traffic uses internal ports.

### Question 4 — Is `EXPOSE 8000` enough?

The API Dockerfile has `EXPOSE 8000`. Can the host immediately access `localhost:8000`?

**Answer:** No. `EXPOSE` is only metadata; Compose `ports` actually publishes host port 18080 to container port 8000.

### Question 5 — What does the named volume store?

Where is named volume `pg_data` mounted and what does it store?

**Answer:** At `/var/lib/postgresql/data` in the PostgreSQL 17 image; it stores database cluster files, WAL, and SQL data managed by PostgreSQL.

### Question 6 — Does `down` delete the DB?

You run `docker compose down` and then `up -d` with the same project name. Does the data remain?

**Answer:** Normally yes, because default `down` does not delete named volumes and re-mounts them on `up`.

### Question 7 — What about `down -v`?

What happens if you run `docker compose down -v`?

**Answer:** It requests deletion of named volumes associated with the project; the entire database can be lost if there is no backup. Never use it in persistence checks.

### Question 8 — How does container recreation differ from restart?

`docker compose up -d --force-recreate` replaces containers and changes IPs/IDs. Why can the API still reach PostgreSQL and why is data still present?

**Answer:** Service DNS still resolves `db` on the new/updated network, and PostgreSQL re-attaches named volume `pg_data` holding the existing cluster.

### Question 9 — Is the DB healthcheck enough to guarantee the app is ready?

`pg_isready` returns 0. Does that prove the app login role and `tasks` table exist?

**Answer:** No. It only checks that the server accepts connections; API `/health/ready` queries the actual table to verify the application layer.

### Question 10 — Does `depends_on` automatically reconnect?

If the DB is stopped after startup, does `depends_on: service_healthy` automatically reconnect the API?

**Answer:** No. Application code must handle connections, retries, and timeouts. The lab opens a fresh connection per request and returns 503 on error.

### Question 11 — Does editing `init.sql` recreate tables?

You modify `001_init.sql` and run `docker compose restart db`. Will PostgreSQL automatically re-run that script?

**Answer:** Not if the cluster already exists on the volume. Use versioned migrations for existing schemas.

### Question 12 — Why does SQL use `%s`?

POST receives `title` from JSON. Why is `INSERT ... VALUES (%s)` with a parameter tuple safer than concatenating `title` into the SQL string?

**Answer:** The driver binds `title` as a SQL value, preventing quotes inside `title` from becoming SQL injection syntax.

### Question 13 — Is changing the password file enough?

You edit `secrets/db_password.txt` on the host after DB initialization. Does PostgreSQL's password automatically change?

**Answer:** No. `POSTGRES_PASSWORD_FILE` is an init/config input for the image, not a mechanism that automatically executes `ALTER ROLE`. Credentials must be rotated in the DB and clients updated.

### Question 14 — Different project, different volume?

You run the same Compose model with `-p api-db-lab-copy` and see only the two seeded task records. Does that mean the original project lost data?

**Answer:** No. The new project has its own named volume; inspect the original volume, project, and Engine without deleting old resources.

### Question 15 — API unhealthy while process is alive?

When the DB is down, `/health/ready` returns 503 while `/health/live` still returns 200. Is that a logic bug in the code?

**Answer:** No. Liveness and readiness measure two different things; the app is alive, but cannot serve requests that require the DB.

### Question 16 — Clearing data by deleting containers/volumes?

You want to upgrade from PostgreSQL 17 to 18, notice the old volume is incompatible, and propose `down -v` to "fix the error". Is that right?

**Answer:** No. The volume still holds important data; you need backups and a compatible major upgrade/restore procedure rather than deleting data.

### Question 17 — Does `app_net` secure the entire database?

The DB publishes no host port and sits on a project network. Can you drop passwords/roles and consider the DB production-secure?

**Answer:** No. Networking is only one layer; you still need DB authentication, least privilege, firewalls, encryption, and Docker Engine access control.

### Question 18 — Why pass `-T` to `psql`?

What is the advantage of `docker compose exec -T db psql ...` in scripts/CI?

**Answer:** `-T` disables pseudo-TTY allocation, avoiding interactive behavior unsuitable for pipelines and keeping output/exit codes predictable.

### Question 19 — No need to hardcode IPs?

If Docker replaces the DB container and its IP changes, what helps the API still find the DB?

**Answer:** Embedded DNS on user-defined bridge networks and service name `db`; the application must still reconnect or open fresh connections when old ones drop.

### Question 20 — Lab completion criteria?

You have two `Up` containers and `/health/live` returns 200, but you haven't run POST or persistence tests. Have you finished the exercise?

**Answer:** Not yet. You must prove the API executes SQL CRUD and data persists across recreate/down-up; container status is only one part of the criteria.

## 20. Ending the Lab and Safe Resource Cleanup

After capturing evidence and completing all tests:

```bash
docker compose ps -a
docker compose logs --tail=50 api db
docker compose down
```

`down` stops and removes the project's containers and network while **preserving the PostgreSQL named volume**. Verify:

```bash
docker volume ls --filter label=com.docker.compose.project=api-db-lab
```

To resume the exercise another day, run `docker compose up -d --build` with the same project, config, and volume, and your data will be reused.

**Do not run routinely:**

```bash
# Intentionally data-destructive command; DO NOT run to finish this lab.
docker compose down -v
```

When demo data genuinely needs deletion per policy, verify the **exact Docker context, project, volume name/ID, and required backups/evidence**, and only then follow an approved deletion procedure. In production, deleting volumes can cause unrecoverable data loss.

---

## References

- [Docker Docs — Compose quickstart and healthcheck examples](https://docs.docker.com/compose/gettingstarted/)
- [Docker Docs — Compose file services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Compose networking and service-name DNS](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Compose networks: bridge and internal](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Docker volumes and persistence](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Control startup order with service_healthy](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Using secrets with Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Docker Compose up / --wait](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Docker Compose down / --volumes](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Compose config / --quiet](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — PostgreSQL initialization and persistence](https://docs.docker.com/guides/postgresql/immediate-setup-and-data-persistence/)
- [PostgreSQL official Docker image — POSTGRES_PASSWORD_FILE and initdb scripts](https://github.com/docker-library/docs/blob/master/postgres/README.md)
- [PostgreSQL 17 Docs — Constraints](https://www.postgresql.org/docs/17/ddl-constraints.html)
- [PostgreSQL 17 Docs — Identity columns](https://www.postgresql.org/docs/17/ddl-identity-columns.html)
- [Psycopg 3 Docs — Connecting to PostgreSQL / transaction context](https://www.psycopg.org/psycopg3/docs/basic/usage.html)
- [Psycopg 3 Docs — Parameter binding and SQL injection safety](https://www.psycopg.org/psycopg3/docs/basic/params.html)
- [Psycopg 3 Docs — dict_row row factory](https://www.psycopg.org/psycopg3/docs/advanced/rows.html)

**Key takeaway:** an API and PostgreSQL running properly in Docker Compose need both a **connectivity path** and a **place to persist state**. Use a Compose network so the API calls `db:5432` via service DNS; publish only the API port to the host loopback and **do not publish PostgreSQL**. Use named volume `pg_data` for PostgreSQL 17's data directory so data survives recreate/`down`. Configuring `depends_on.condition: service_healthy` coordinates startup, but does not replace SQL readiness or runtime reconnection. Secret files, parameterized SQL, healthchecks, CRUD tests, network inspection, and persistence verification turn an "Up" stack into an evidence-backed exercise. **Never use `down -v` to fix errors or finish a lab when you want to preserve persistent data.**
