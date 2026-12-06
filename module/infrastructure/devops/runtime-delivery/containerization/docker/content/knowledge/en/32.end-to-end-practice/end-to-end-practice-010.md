# Running an Application Together With a Database Using Docker Compose

An API works fine with `docker run` on a laptop, yet keeps reporting `connection refused` once moved to Docker Compose. A developer starts PostgreSQL, both the application and database appear in `docker ps`, yet the API still cannot save data. After changing `localhost` to `db`, the application connects; however, running `docker compose down -v` once wipes every record. When someone else runs it on a teammate's machine, the database password leaks right inside `compose.yaml`, the container runs under a high-privilege account, and there is no way to prove data survives recreating the application.

This is why an end-to-end lab must go further than writing two service declarations. **Docker Compose must connect the application and database over an internal network, manage configuration and permissions, wait for genuine readiness, persist data in a volume, provide a backup/restore workflow, and produce verification evidence from the client side.**

This lab belongs to the **End-to-End Practice** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, applying knowledge of Docker Engine, images/containers, networking, volumes, Dockerfiles, BuildKit, Compose, resource controls, and supply-chain security to build a small application with clear operational workflows.

**Main lab:** a **Notes API** written with the Python standard library using the Psycopg driver to access **PostgreSQL 17**, run alongside the database via Docker Compose. The API exposes `GET /live`, `GET /ready`, `GET /version`, `GET /notes`, and `POST /notes`. A one-off migration service creates the table and grants permissions to the application's database role. The database publishes no port to the host; the API publishes strictly to `127.0.0.1:18090`. Two demo passwords are supplied via file-backed Compose secrets, and data resides in a named volume. We will test creating notes, inspecting SQL, recreating the API, backing up the database, and restoring into a **separate Compose project**.

After this lab, learners should be able to:

1. Understand the roles of the API, PostgreSQL, Compose project, service, DNS, bridge network, and named volume.
2. Author a multi-stage Dockerfile using BuildKit that packages a Python app running non-root.
3. Separate database administrator privileges used during initialization from the application's `SELECT/INSERT` privileges.
4. Use Compose file secrets instead of hard-coding passwords in images or YAML.
5. Use healthchecks and `depends_on` appropriately, never equating `running` with `ready`.
6. Prove data persists after **recreating the API**, while understanding why deleting the volume destroys data.
7. Back up PostgreSQL with database-native tools, verify checksums, and restore cleanly into an isolated project.
8. Read logs, inspect state, and troubleshoot networking, authentication, migration, storage, resource limits, and ports.
9. Explain the gap between a single-host Docker lab and a production system needing backups, HA, monitoring, security, and deploy/rollback workflows.

## 1. Target Outcome: A Multi-Service Application With Evidence

```mermaid
flowchart TD
    CLI["Client on Docker host"] -->|"127.0.0.1:18090"| API["api: Python HTTP :8000"]
    API -->|"DNS db:5432 over backend bridge"| PG["db: PostgreSQL :5432"]
    PG --> VOL["pgdata: named volume"]
    MIG["migrate: one-off schema + DB role"] -->|"DB admin credentials"| PG
    ADMIN["File-backed Compose secret: db_admin_password"] --> MIG
    ADMIN --> PG
    APPSECRET["File-backed Compose secret: db_app_password"] --> MIG
    APPSECRET --> API
    COMPOSE["compose.yaml"] --> API
    COMPOSE --> PG
    COMPOSE --> MIG
```

**Two distinct connection paths:**

- Test user → API: `http://127.0.0.1:18090` from the **Docker host**.
- API container → DB: `db:5432` over the Compose-managed network.

**There is no direct host access path to the database** in the sample configuration because service `db` declares no `ports:`. Docker internal service DNS lets the API use the name `db` without hard-coding container IPs.

## 2. What This Lab Includes and Excludes

| Included in lab | Not provided automatically by lab |
| --- | --- |
| Multi-service Compose on a single Engine | High availability if the Docker host is lost |
| PostgreSQL with a named volume | Replication / multi-host storage |
| Multi-stage BuildKit build for Python API | Artifact signing/provenance/registry release |
| File-backed Compose secrets | Secret manager / KMS and automated rotation |
| DB and API healthchecks | External LB removing unhealthy backends |
| One-off migration completes before API starts | Versioned production schema migration system |
| Separate DB role for the app | Full production tenant isolation / DB policy |
| API endpoints with body/SQL parameter bounds | Internet-grade auth, TLS, or rate limiting |
| `pg_dump` + restore into another project | Automated PITR with WAL/replicas |
| Loopback host port and bridge network | Isolation against host/Docker administrators |

The objective is to **understand and practice cleanly end-to-end**, while knowing what must be added before production rollout.

## 3. Prerequisites and Safety Boundaries

Run strictly on a **dedicated test Docker Engine/VM you are authorized to administer**, never on a production host or shared CI runner. The commands below create images, containers, volumes, networks, demo password files, and database data.

Requirements:

- Docker Engine supporting Linux containers and a modern Docker Compose plugin.
- Ability to pull `python:3.12-slim` and `postgres:17-alpine`.
- Sufficient CPU, disk, and RAM to build Python dependencies and run PostgreSQL (accounting for Docker Desktop VM overhead if using Desktop).
- POSIX/Bash shell, `curl`, `openssl`, and `sha256sum` on your practice machine (Windows PowerShell users should adjust file-creation and env-var syntax).
- Host TCP ports `18090` and `18091` unused; the lab binds loopback only.
- Project names `compose-notes-lab` and `notes-restore` not owned by anyone else.
- No valuable resources sharing the planned names; when in doubt, rename the project/ports and verify before running.
- Never store real customer data, access tokens, or live credentials in source or lab files.
- Never run `docker system prune`, `docker volume prune`, `docker compose down -v`, or remove named volumes without verifying scope.

**Note:** `$PWD` in the file commands below refers to the shell on your practice machine. If your Docker CLI targets a remote daemon, file-based Compose secrets and bind paths follow different access rules; never copy this verbatim onto a remote production host without checking paths and permissions.

## 4. Check Docker Context to Avoid Running on the Wrong Host

Before any action:

```bash
docker context show
docker version
docker compose version
docker compose ls
```

`docker context show` shows which daemon the CLI talks to. A remote context or Docker Desktop VM does not necessarily share the same filesystem, network addresses, or volumes as your current terminal.

In a fresh lab, inspect the planned projects/resources:

```bash
docker ps -a --filter label=com.docker.compose.project=compose-notes-lab
docker volume ls --filter label=com.docker.compose.project=compose-notes-lab
docker ps -a --filter label=com.docker.compose.project=notes-restore
```

If existing resources belong to someone else or an uncleaned earlier exercise, **do not overwrite or delete them**. Pick different names and update commands accordingly.

## 5. Lab Directory Structure

Create a dedicated directory holding only lab code and configuration:

```text
compose-notes-lab/
├── .dockerignore
├── Dockerfile
├── requirements.txt
├── app.py
├── migrate.py
├── compose.yaml
├── secrets/
│   ├── db_admin_password.txt
│   └── db_app_password.txt
└── backups/
    └── (created during the backup step)
```

All lab files are provided in full below. To keep credentials out of source control, if the project is tracked by Git, create an appropriate `.gitignore` **before committing**:

```gitignore
secrets/
backups/
.env
.env.*
__pycache__/
*.pyc
```

`.gitignore` does not stop `docker build` from sending a file into the build context; that is why `.dockerignore` is also needed.

## 6. `.dockerignore`: Keep Secrets and Backups Out of the Builder

Contents of `.dockerignore`:

```dockerignore
.git
.gitignore
.env
.env.*
secrets/
backups/
__pycache__/
*.pyc
*.log
.venv/
```

**Benefits:**

1. Prevents sending demo password files into the build context.
2. Prevents accidentally baking `pg_dump` archives or database data into Docker image layers.
3. Avoids cache invalidation when local backups or environment files change.
4. Shrinks build time and context transfer size.

`.dockerignore` **is not a secret scanner**. If code in `app.py` hard-codes a password, the builder will still bake it into the image; inspect source files, Dockerfiles, build args, and layers separately.

## 7. Generate Two Password Files for PostgreSQL

Inside the lab directory on a **Linux/POSIX shell**:

```bash
mkdir -p secrets backups
chmod 700 secrets
openssl rand -hex 24 > secrets/db_admin_password.txt
openssl rand -hex 24 > secrets/db_app_password.txt
chmod 444 secrets/db_admin_password.txt secrets/db_app_password.txt
```

Here:

- `secrets/` on the Linux host restricts directory traversal with `0700`, limiting other users from reading inside.
- Files use `0444` **only in this isolated lab** so non-root container processes can read them when Compose file secrets are bind-mounted. On the host, directory `0700` still restricts other non-privileged users from entering.
- Database admin and application use **two distinct passwords**, kept out of YAML, Dockerfiles, and logs.
- Docker/host root administrators can still read the files/mounts; host filesystem permissions do not replace a production secret manager.
- Standalone Docker Compose file-backed secrets lack the encryption, replication, and distribution controls of Docker Swarm secrets.

**Do not `chmod 444` production secrets**. Production needs a secret provider, file ownership/mount permissions tailored safely to non-root workloads, rotation policies, and platform-appropriate least privilege. On Docker Desktop/Windows, ACLs and mount permissions may behave differently; verify empirically.

### If You Need to Regenerate Demo Passwords

Once the PostgreSQL volume is initialized, changing `db_admin_password.txt` **does not update existing database role passwords**. You would need to rotate the role via SQL and coordinate secret versions/connection lifecycles. In a fresh lab, generate passwords **before the first `docker compose up`**.

## 8. Choosing Python API Dependencies

File `requirements.txt`:

```text
psycopg[binary]==3.2.3
```

Psycopg 3 is the PostgreSQL driver for Python. This sample pins an exact version so the exercise is more reproducible than unpinned packages.

**In production pipelines:** update to organization-vetted versions, pin hashes/lockfiles, review licenses/CVEs, and match target wheel platforms. This pin is a training example and **makes no claim of being the latest or vulnerability-free**.

HTTP serving and routing use the **Python standard library**, requiring no additional web framework.

## 9. Multi-Stage Dockerfile With BuildKit

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim AS wheels

WORKDIR /build
COPY requirements.txt ./

RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip wheel \
      --wheel-dir /wheels \
      -r requirements.txt

FROM python:3.12-slim AS runtime

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt ./requirements.txt
COPY --from=wheels /wheels /wheels

RUN python -m pip install \
      --no-index \
      --find-links=/wheels \
      -r requirements.txt \
    && rm -rf /wheels

COPY app.py migrate.py ./

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "app.py"]
```

### Breakdown

- Stage `wheels` downloads/builds wheels from `requirements.txt`.
- Pip's cache mount lets the builder reuse downloads across `RUN` rebuilds.
- Stage `runtime` installs strictly from prebuilt wheels without needing build toolchains.
- `COPY requirements.txt` before source files prevents edits to `app.py` from unnecessarily invalidating dependency layers.
- `PYTHONDONTWRITEBYTECODE=1` avoids writing `__pycache__` on a read-only runtime filesystem.
- `USER 10001:10001` ensures neither app nor migrator runs as root inside the container.
- `EXPOSE 8000` is metadata only; it **does not publish** a host port.
- `CMD` uses exec form so Python runs as the primary process and receives signals cleanly instead of wrapping a shell.

**Note:** `FROM python:3.12-slim` is a mutable tag. Production releases should pin digests, verify SBOM/CVEs, and build/test for target platforms. Multi-stage builds alone do not guarantee dependency security.

## 10. Why Use a Separate Migration Service?

The application should not silently run `CREATE TABLE` on startup or HTTP requests. With two API replicas starting concurrently, ad-hoc migrations invite races, locks, or schema drift.

The lab uses a **one-off `migrate` service**:

```text
db starts
  ↓
PostgreSQL pg_isready (healthcheck)
  ↓
migrate connects using DB admin role
  ↓
Create table if missing, create/update app role
  ↓
Grant SELECT/INSERT to app role
  ↓
migrate exits 0
  ↓
api starts afterward
```

This is a minimal migration solely to demonstrate orchestration. **Production requires migration versioning**, backward-compatibility checks, migration locks, and schema reviews; `CREATE TABLE IF NOT EXISTS` does not validate that an existing table matches expected structure.

## 11. `migrate.py`: Initialize Schema and Least-Privilege Role

Contents of `migrate.py`:

```python
import os
from pathlib import Path

import psycopg
from psycopg import sql


def password_from(path):
    value = Path(path).read_text(encoding="utf-8").strip()
    if not value:
        raise ValueError("password file is empty")
    return value


HOST = os.environ.get("DB_HOST", "db")
PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "notesdb")
ADMIN_USER = os.environ.get("DB_ADMIN_USER", "notes_admin")
APP_USER = os.environ.get("DB_APP_USER", "notes_app")

ADMIN_PASSWORD = password_from(
    os.environ["DB_ADMIN_PASSWORD_FILE"]
)
APP_PASSWORD = password_from(
    os.environ["DB_APP_PASSWORD_FILE"]
)

with psycopg.connect(
    host=HOST,
    port=PORT,
    dbname=DB_NAME,
    user=ADMIN_USER,
    password=ADMIN_PASSWORD,
    connect_timeout=5,
) as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s",
            (APP_USER,),
        )
        if cur.fetchone() is None:
            cur.execute(
                sql.SQL("CREATE ROLE {} LOGIN").format(
                    sql.Identifier(APP_USER)
                )
            )

        cur.execute(
            sql.SQL(
                "ALTER ROLE {} WITH LOGIN PASSWORD {}"
            ).format(
                sql.Identifier(APP_USER),
                sql.Literal(APP_PASSWORD),
            )
        )

        cur.execute("""
            CREATE TABLE IF NOT EXISTS public.notes (
                id BIGSERIAL PRIMARY KEY,
                body TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                CONSTRAINT notes_body_length
                    CHECK (
                        char_length(btrim(body))
                        BETWEEN 1 AND 200
                    )
            )
        """)

        cur.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(DB_NAME),
                sql.Identifier(APP_USER),
            )
        )
        cur.execute(
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(
                sql.Identifier(APP_USER)
            )
        )
        cur.execute(
            sql.SQL(
                "GRANT SELECT, INSERT ON TABLE public.notes TO {}"
            ).format(sql.Identifier(APP_USER))
        )
        cur.execute(
            sql.SQL(
                "GRANT USAGE, SELECT "
                "ON SEQUENCE public.notes_id_seq TO {}"
            ).format(sql.Identifier(APP_USER))
        )

print("migration completed", flush=True)
```

### Key Points

1. Only `migrate` receives the **admin password**. The API only receives the app password.
2. Role `notes_app` is created if absent and its password is synced from the secret file.
3. `sql.Identifier` and `sql.Literal` escape identifiers and literals safely via Psycopg; never concatenate untrusted strings into SQL.
4. The table holds `id`, `body`, `created_at`, and a `body` length constraint.
5. The app role receives `CONNECT`, schema `USAGE`, table `SELECT/INSERT`, and sequence `USAGE/SELECT`.
6. The app **is not granted** `CREATE TABLE`, `DROP TABLE`, `DELETE`, or `UPDATE` here.
7. Exiting the context manager commits the transaction; on SQL errors, the migrator exits non-zero and blocks API startup via the dependency completion condition.

**Limitations:** This lab omits a migration framework/locking, schema version tracking, and credential lifecycle rotation; app role grants may need expansion as new features arrive.

## 12. API Talking to PostgreSQL, Not Database `localhost`

File `app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


RELEASE = os.environ.get("APP_RELEASE", "lab-v1")
READ_ONLY = os.environ.get("APP_READ_ONLY", "0") == "1"


def db_connection():
    password = Path(
        os.environ["DB_PASSWORD_FILE"]
    ).read_text(encoding="utf-8").strip()

    return psycopg.connect(
        host=os.environ.get("DB_HOST", "db"),
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=os.environ.get("DB_NAME", "notesdb"),
        user=os.environ.get("DB_USER", "notes_app"),
        password=password,
        connect_timeout=3,
    )


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = (
            json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
            ) + "\n"
        ).encode("utf-8")
        self.send_response(status)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8",
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/live":
            return self.send_json(200, {"live": True})

        if path == "/version":
            return self.send_json(
                200, {"release": RELEASE}
            )

        if path == "/ready":
            try:
                with db_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT to_regclass('public.notes')"
                        )
                        if cur.fetchone()[0] is None:
                            return self.send_json(
                                503, {"ready": False}
                            )
            except (psycopg.Error, OSError, ValueError):
                return self.send_json(
                    503, {"ready": False}
                )

            return self.send_json(
                200, {"ready": True}
            )

        if path == "/notes":
            try:
                with db_connection() as conn:
                    with conn.cursor(
                        row_factory=dict_row
                    ) as cur:
                        cur.execute("""
                            SELECT id, body, created_at
                            FROM public.notes
                            ORDER BY id DESC
                            LIMIT 100
                        """)
                        rows = [
                            {
                                "id": r["id"],
                                "body": r["body"],
                                "created_at":
                                    r["created_at"].isoformat(),
                            }
                            for r in cur.fetchall()
                        ]
            except (psycopg.Error, OSError, ValueError):
                return self.send_json(
                    503, {"error": "database unavailable"}
                )

            return self.send_json(
                200, {"notes": rows, "count": len(rows)}
            )

        return self.send_json(
            404, {"error": "not found"}
        )

    def do_POST(self):
        if self.path != "/notes":
            return self.send_json(
                404, {"error": "not found"}
            )

        if READ_ONLY:
            return self.send_json(
                403, {"error": "read-only recovery"}
            )

        try:
            length = int(
                self.headers.get("Content-Length", "0")
            )
            if length < 1 or length > 1024:
                raise ValueError("invalid request size")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("body must be object")
            note = data.get("body")
            if not isinstance(note, str):
                raise ValueError("body must be string")
            note = note.strip()
            if not 1 <= len(note) <= 200:
                raise ValueError("body length out of range")
        except (
            ValueError,
            UnicodeDecodeError,
            json.JSONDecodeError,
        ):
            return self.send_json(
                400, {"error": "invalid note"}
            )

        try:
            with db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO public.notes(body) "
                        "VALUES (%s) RETURNING id",
                        (note,),
                    )
                    note_id = cur.fetchone()[0]
        except (psycopg.Error, OSError, ValueError):
            return self.send_json(
                503, {"error": "database unavailable"}
            )

        return self.send_json(
            201, {"id": note_id, "body": note}
        )


if __name__ == "__main__":
    print(
        f"starting notes-api release={RELEASE} "
        f"read_only={READ_ONLY}",
        flush=True,
    )
    server = ThreadingHTTPServer(
        ("0.0.0.0", 8000), Handler
    )
    server.serve_forever()
```

### Why Parameterized SQL?

`cur.execute("... VALUES (%s)", (note,))` passes user input to the driver strictly as a **value**, never splicing user content into the SQL string. Never use string concatenation like `"... '" + note + "'"` or f-strings to build queries with user input.

### Limitations of the Lab API

- Standard library HTTP server is not a production app with auth, TLS, API rate limits, or full tracing.
- Every request opens a fresh DB connection; production needs connection pooling, connection budgets, and resource monitoring.
- `/ready` checks the DB and table yet does not validate all business invariants.
- `GET /notes` caps results at 100 rows; `count` reflects rows **returned**, not total rows once the table exceeds 100.
- `POST` only inserts rows; there is no update/delete or user identity.
- `APP_READ_ONLY=1` blocks API POST during the recovery check; it does not make PostgreSQL or the DB role itself read-only.
- Graceful SIGTERM connection draining is not implemented here; production must handle connection draining and stop grace periods.
- Exceptions return generic messages so connection strings, passwords, and SQL internals are never leaked to clients.

## 13. `compose.yaml`: Describing the Entire Stack

Contents of `compose.yaml`:

```yaml
name: compose-notes-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: notes_admin
      POSTGRES_DB: notesdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_admin_password
    secrets:
      - db_admin_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - pg_isready -U notes_admin -d notesdb
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
    shm_size: 128mb
    mem_limit: 512m
    restart: unless-stopped
    networks:
      - backend

  migrate:
    image: compose-notes-api:lab
    command: ["python", "-u", "migrate.py"]
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: notesdb
      DB_ADMIN_USER: notes_admin
      DB_ADMIN_PASSWORD_FILE: /run/secrets/db_admin_password
      DB_APP_USER: notes_app
      DB_APP_PASSWORD_FILE: /run/secrets/db_app_password
    secrets:
      - db_admin_password
      - db_app_password
    depends_on:
      db:
        condition: service_healthy
    restart: "no"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    networks:
      - backend

  api:
    image: compose-notes-api:lab
    build:
      context: .
      dockerfile: Dockerfile
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: notesdb
      DB_USER: notes_app
      DB_PASSWORD_FILE: /run/secrets/db_app_password
      APP_RELEASE: "lab-v1"
      APP_READ_ONLY: ${APP_READ_ONLY:-0}
    secrets:
      - db_app_password
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    ports:
      - "127.0.0.1:${API_PORT:-18090}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 15s
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    pids_limit: 128
    mem_limit: 256m
    restart: unless-stopped
    networks:
      - backend

networks:
  backend:
    driver: bridge

volumes:
  pgdata:

secrets:
  db_admin_password:
    file: ./secrets/db_admin_password.txt
  db_app_password:
    file: ./secrets/db_app_password.txt
```

**Critical sequence:** `db` starts and passes healthcheck, `migrate` creates the table/role and exits 0, and only then does Compose start `api` via `service_completed_successfully`.

### Pre-Run Checks

- No database `ports:`: the DB is not published to the host.
- API binds strictly to `127.0.0.1` on the Docker host, not `0.0.0.0`.
- Named volume `pgdata` holds database files.
- The API image is built via `docker compose build api` **before** `migrate` starts from that tag.
- `no-new-privileges` and `cap_drop` strip unnecessary container capabilities.
- API and migrator root filesystems are read-only; secret files are mounted read-only per Compose semantics.
- The official Postgres image needs UID/permission initialization on startup, so do **not blindly apply `read_only: true`** to `db`.
- `migrate` exiting 0 is the **success state** of a one-off job, not a failure requiring permanent restart.

## 14. Compose Networking: What Does `db` Mean?

Each Compose service is reachable by **service name** from containers on the shared network. When the app connects with:

```text
host=db
port=5432
dbname=notesdb
user=notes_app
```

Docker embedded DNS inside the container resolves `db` to the DB endpoint on network `backend`.

```text
API container network namespace
    ├── localhost:8000 = the API itself
    ├── localhost:5432 = NOT PostgreSQL in the other container
    └── db:5432       = PostgreSQL on the Compose network
```

**`localhost` always refers to the network namespace of the calling process.** Therefore `DB_HOST=localhost` inside the API container is wrong for PostgreSQL running in a separate container, even though `localhost:5432` works when running `psql` **inside the `db` container itself**.

Container IPs can change on recreate. Never hard-code `172.x.x.x` in code or config.

## 15. Why Publish Only the API and Never the Database?

When Compose declares:

```yaml
ports:
  - "127.0.0.1:18090:8000"
```

on the Docker host, TCP port `18090` forwards to container API port `8000`. The API listens on `0.0.0.0:8000` **inside its container**, while the host publishes solely on loopback.

The database **has no `ports:`**, yet the API reaches `db:5432` over the internal network.

Distinction:

- `EXPOSE 8000` in Dockerfile: documentation metadata.
- `ports:` in Compose: publishes to host.
- `expose:` in Compose: internal port/metadata declaration, **not required for containers on the same network to connect** once the app is listening.
- `db:5432`: service-to-service traffic across the bridge network, not a published host port.

**Platform warning:** on certain older Docker Engines or unusual network setups, loopback port binds can behave differently toward LAN neighbors. Use an isolated test VM and host firewall rather than assuming a loopback bind alone forms a production security perimeter.

## 16. `depends_on` Does Not Replace Ongoing Lifecycle Readiness

Docker Compose supports long-form dependencies such as:

```yaml
depends_on:
  db:
    condition: service_healthy
  migrate:
    condition: service_completed_successfully
```

This handles **startup orchestration** on supporting Compose versions:

1. `db` is started by Docker Engine.
2. Docker healthcheck reports `healthy`.
3. `migrate` runs once.
4. `api` waits for the migrator to exit 0.

Once the API is running, if the DB loses connectivity:

- Docker Compose does not build transaction recovery logic into your API.
- `depends_on` does not automatically shift traffic to another backend.
- The API must handle DB outages, timeouts, and retries properly.
- Docker health may transition to `unhealthy` when `/ready` returns 503.
- Docker Engine **does not restart a container by default just for being unhealthy**.
- The app must support reconnecting once the DB recovers.

**`pg_isready` only checks that PostgreSQL is accepting connections**; it does not prove app roles, passwords, or schemas are valid. That is why we pair it with the migrator and API `/ready`.

## 17. Named Volumes: Where Data Lives Outside the Writable Layer

This line:

```yaml
volumes:
  - pgdata:/var/lib/postgresql/data
```

attaches the named volume to PostgreSQL's data directory in the PostgreSQL 17 image.

If the API container is removed and recreated, database data files remain in the volume. If the DB container is recreated and reattached to the exact same volume, data persists as well.

**However:**

- A local named volume lives on **that Docker Engine host** and does not automatically copy to another machine.
- `docker compose down -v` deletes volumes declared by the project, destroying data.
- PostgreSQL files must be protected with backups/replication; a volume is not a backup.
- Across PostgreSQL major versions, the mount path / PGDATA layout and upgrade rules can change; **never jump from PostgreSQL 17 to 18 keeping the same mount/path without following official upgrade docs**.
- Changing the project name makes Compose create a **different, empty volume**, misleading operators into thinking data vanished.

## 18. Build and Bring Up: Controlled Order of Execution

Inside the lab directory, inspect the configuration first:

```bash
docker compose config
```

This parses and interpolates the Compose model. In the lab, secret values live in files and are not printed inside the YAML model; in production, `docker compose config` **can expose environment secrets** if misconfigured, so never publish output unchecked.

Quick syntax check when supported:

```bash
docker compose config -q
```

Next, build the **API image first** so both migrator and API share the exact artifact:

```bash
docker compose build api
```

Start the stack:

```bash
docker compose up -d
```

Inspect all services, including the completed migrator:

```bash
docker compose ps -a
```

Typical status after clean startup in the lab:

```text
db       Up (healthy)
migrate  Exited (0)
api      Up (healthy)
```

This is an **expected sample state**, not live output from your Engine. Startup order and exact formatting depend on Compose/Engine versions.

### If the Migrator Exits Non-Zero

Never force the API to start by removing the dependency guard. Inspect:

```bash
docker compose logs --tail=100 db
docker compose logs --tail=100 migrate
```

Verify secret files, DB connectivity, SQL grants, permissions, and image availability; **never wipe the database volume to work around login errors**.

## 19. Verifying With Docker Inspect and Compose Logs

```bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api
docker compose logs --timestamps --tail=100 db
```

Get the exact service container ID:

```bash
docker compose ps -q api
```

Inspect state/health:

```bash
docker inspect \
  "$(docker compose ps -q api)" \
  --format 'status={{.State.Status}} health={{.State.Health.Status}} image={{.Image}}'
```

Check DB:

```bash
docker inspect \
  "$(docker compose ps -q db)" \
  --format 'status={{.State.Status}} health={{.State.Health.Status}}'
```

If the API isn't `healthy` yet, Docker healthcheck may still be `starting`; inspect `.State.Health.Log`, query API `/ready`, and read logs instead of running a blind `sleep` and declaring success.

**Never copy full `docker inspect` output from real environments into public tickets**: configs, paths, environment variables, and labels can expose sensitive data.

## 20. Checking Readiness and Version From the Host

On the Docker host:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/live
```

Expected:

```json
{"live":true}
```

Readiness:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/ready
```

Expected:

```json
{"ready":true}
```

Version:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/version
```

Expected:

```json
{"release":"lab-v1"}
```

**`/live` returning 200 does not prove the DB is ready.** `/ready` connects to PostgreSQL and checks that table `notes` exists. This works for a small lab, whereas production needs lightweight probes with SLO-appropriate timeouts.

## 21. Writing Records Through the API

Create the first note:

```bash
curl --fail --show-error \
  --header 'Content-Type: application/json' \
  --request POST \
  --data '{"body":"Hoc Docker Compose"}' \
  http://127.0.0.1:18090/notes
```

Sample output:

```json
{"body":"Hoc Docker Compose","id":1}
```

Create the second note:

```bash
curl --fail --show-error \
  --header 'Content-Type: application/json' \
  --request POST \
  --data '{"body":"PostgreSQL luu trong named volume"}' \
  http://127.0.0.1:18090/notes
```

Expect an incremented ID, such as `2`.

List notes:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/notes
```

Example:

```json
{
  "count": 2,
  "notes": [
    {
      "id": 2,
      "body": "PostgreSQL luu trong named volume",
      "created_at": "2026-11-30T13:00:00+00:00"
    },
    {
      "id": 1,
      "body": "Hoc Docker Compose",
      "created_at": "2026-11-30T12:59:00+00:00"
    }
  ]
}
```

Timestamps are purely **output format examples**, not data from an actual run. `ORDER BY id DESC` puts newer rows first.

## 22. Checking Validation and SQL Injection Safety

The API allows `body` only as a 1–200 character string after `strip`, with HTTP body size capped at 1024 bytes.

### Send a Blank Note

```bash
curl --include --max-time 3 \
  -H 'Content-Type: application/json' \
  -d '{"body":"   "}' \
  http://127.0.0.1:18090/notes
```

Expect HTTP `400`.

### Send SQL-Like Input

```bash
curl --include --max-time 3 \
  -H 'Content-Type: application/json' \
  -d "{\"body\":\"abc'); DROP TABLE notes; --\"}" \
  http://127.0.0.1:18090/notes
```

This is an **illustrative data string** passed through a parameterized query. The table will not drop: the driver binds the string strictly as a `body` column value rather than executing new SQL. Production still demands security testing, input policies, and least-privilege accounts; parameterized SQL does not replace those layers.

### Shell Quoting Note

JSON quoting differs across Bash, PowerShell, and cmd. If `curl` errors locally in the terminal before sending HTTP traffic, fix quoting before blaming the API.

## 23. Verify the Database Actually Holds the Data

`psql` is available inside the PostgreSQL container. From the host:

```bash
docker compose exec db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   psql -h 127.0.0.1 -U notes_admin -d notesdb \
   -c "SELECT id, body FROM public.notes ORDER BY id;"'
```

Expected output lists the notes created through the API (plus the SQL-text row if you ran the negative test above).

**Never print passwords:** `$(cat ...)` supplies the password via an environment variable strictly to **`psql` inside the `db` container**. It remains a lab credential; never replicate superuser-credential snippets into uncontrolled production debug sessions.

Check roles:

```bash
docker compose exec db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   psql -h 127.0.0.1 -U notes_admin -d notesdb \
   -c "\du"'
```

Expect `notes_admin` and `notes_app`. The app role should lack superuser, createdb, or createrole attributes. **Never infer permissions solely from a role name**; verify grants and attributes explicitly.

## 24. Proving Network DNS: API Calls `db`, Not the Host

From inside the API container using Python:

```bash
docker compose exec api python -c \
  "import socket; print(socket.gethostbyname('db'))"
```

Docker DNS returns an IP address on the Compose-created bridge network.

Compare:

```text
db:5432            → database service inside the Compose network
127.0.0.1:5432     → the API container itself, not db
127.0.0.1:18090    → API published port on the Docker host
```

Inspect networks:

```bash
docker network ls \
  --filter label=com.docker.compose.project=compose-notes-lab
```

Network names typically take the project prefix, yet check **actual output** instead of hard-coding names. Running the same Compose file under a different project name creates an isolated network scope, keeping services in two projects from accidentally colliding.

## 25. Proving Data Survives Recreating the API

First record current notes:

```bash
curl --fail --show-error \
  http://127.0.0.1:18090/notes
```

Then recreate **only the API** in the lab:

```bash
docker compose up -d \
  --no-deps \
  --force-recreate \
  api
```

This command causes a **brief interruption** because the lab runs a single API instance. Never run this directly in production without a load balancer and availability plan.

Wait for the API to become healthy:

```bash
docker compose ps -a
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/ready
```

Read notes again:

```bash
curl --fail --show-error \
  http://127.0.0.1:18090/notes
```

**Expected:** notes stored in PostgreSQL remain intact. The API container ID changed, yet `db` and `pgdata` were untouched.

### What Does This Prove?

- Notes are not stored in the app container's writable layer.
- Data lives inside the DB data directory backed by the named volume.
- Docker Compose can recreate the API without baking database files into the API image.
- The API still resolves `db` via service discovery after recreation.

**It does not prove** survival if the Docker host or volume itself is lost; that requires backups and verified restores.

## 26. Controlled DB Stop: Does Readiness Reflect It?

**Inside the lab VM only**, never on production:

```bash
docker compose stop db
```

Now the API process may remain `running`, yet:

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18090/live
```

can return HTTP `200`, while:

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18090/ready
```

typically returns `503` because the DB is unreachable. The API's Docker healthcheck may switch to `unhealthy` after its configured retries.

Restart the DB:

```bash
docker compose start db
```

Once Postgres is ready again, the API succeeds on subsequent requests because `db_connection()` opens a new connection per request. Re-test:

```bash
docker compose ps -a
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/ready
```

If the API does not recover, check DB logs, API logs, passwords, network, and volume. **Healthchecks do not automatically restart DB or API simply because a dependency turns unhealthy.**

## 27. `restart:` Does Not Solve Data Loss or Downtime

Setting:

```yaml
restart: unless-stopped
```

lets Docker Engine restart a container according to policy on specific exit conditions. It does **not**:

- Replace a lost VM or host.
- Back up PostgreSQL or replicate a named volume.
- Perform multi-node failover.
- Wait for API business readiness before an external LB sends traffic.
- Replay queue messages or roll back DB schemas.
- Fix memory leaks or wrong secrets.
- Guarantee every in-flight transaction succeeds.

When you **explicitly stop** with `docker compose stop db`, restart semantics differ from a process crash; do not expect the DB to auto-restart immediately. `docker compose start db` is an intentional recovery action here.

## 28. Secrets: Why Doesn't the API Use the Database Superuser?

Before migration finishes:

```text
PostgreSQL admin role: notes_admin
    → create schema, create app role, GRANT

API application role: notes_app
    → SELECT/INSERT on table notes
    → USAGE on sequence notes_id_seq
    → needs no CREATE/DROP/ALTER schema
```

A compromised application holding only the app role must not be able to create roles, drop databases, or alter arbitrary tables. This limits blast radius while **not replacing API authentication or authorization**.

In this lab:

- `migrate` mounts both secret files because it creates/updates the app DB role.
- `db` needs only the admin password for initialization/entrypoint lifecycle.
- `api` receives only the app password.
- Passwords are never `COPY`'d into images.
- Compose secrets are file-mounted; processes with Docker or host root privilege can still inspect them.

**Production upgrades:** a secret manager with rotation/ACLs, schema-scoped roles, database firewalls/TLS/mTLS, privilege audits, and versioned migrations.

## 29. Official PostgreSQL Image: Init Runs Only on an Empty Data Directory

Crucial detail: `POSTGRES_USER`, `POSTGRES_DB`, and `POSTGRES_PASSWORD_FILE` are processed by the official PostgreSQL entrypoint **when initializing a fresh, empty data directory**.

Once `pgdata` contains an initialized cluster:

- Changing `POSTGRES_DB` does not create a new database in the existing cluster.
- Changing `POSTGRES_PASSWORD_FILE` does not rotate passwords stored inside PostgreSQL.
- Changing `POSTGRES_USER` does not rename an existing role.
- Bumping the PostgreSQL major image does not perform a major-version data migration.
- Mounting a wrong empty volume lets the entrypoint initialize a blank cluster, looking like data loss.

**Never delete the volume to "force new environment variables to apply."** Use SQL role/config updates or proper upgrade/restore procedures.

## 30. `docker compose down`, `down -v`, and Data Loss Risk

Stop while preserving data:

```bash
docker compose down
```

This normally removes containers and networks created by the project while **leaving named volumes intact by default**. Running `up` again with the same project and volume lets PostgreSQL mount the existing cluster.

Conversely:

```bash
docker compose down -v
```

deletes project-declared named volumes and associated anonymous volumes, wiping out the lab database.

**Never run `down -v` as a way to "reset a DB error" without verified backups and authorization to wipe data.** Similarly avoid `docker volume prune` or `docker system prune --volumes` while investigating stateful incidents.

Inspect this project's volume explicitly:

```bash
docker volume ls \
  --filter label=com.docker.compose.project=compose-notes-lab
```

## 31. Proper Database Backup: Use `pg_dump`, Never Hot-Tar the Data Directory

PostgreSQL actively serves transactions; copying raw files out of `/var/lib/postgresql/data` while writes occur **does not guarantee a transaction-consistent logical backup**.

Use database-native tooling like `pg_dump`, alongside physical backups/replication/WAL aligned with your RPO/RTO targets.

In the lab, create a **custom-format dump**:

```bash
mkdir -p backups

docker compose exec -T db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   pg_dump \
     -h 127.0.0.1 \
     -U notes_admin \
     -d notesdb \
     -Fc' \
  > backups/notesdb.dump
```

### Why `-T`?

`docker compose exec -T` disables pseudo-TTY allocation. Keeping a TTY when redirecting binary streams like `pg_dump -Fc` can mangle line endings or control bytes and corrupt the archive. Always watch this when piping binary backups out of Docker CLI.

### Verify the Output

```bash
test -s backups/notesdb.dump
sha256sum backups/notesdb.dump \
  > backups/notesdb.dump.sha256
sha256sum -c backups/notesdb.dump.sha256
```

`test -s` requires a non-empty file. The checksum detects byte corruption after hashing, yet **does not prove the DB held all expected transactions**.

### What `pg_dump` Alone Omits

- Cluster-wide users/roles and password policies.
- Other databases or replication slots.
- Certain global objects/settings requiring separate dumps (`pg_dumpall --globals-only`).
- WAL chains needed for point-in-time recovery (PITR).
- Object storage, queues, and external state.
- Secrets, certificates, and operational config.

Here `migrate.py` provisions `notes_app` in the new environment. Real systems need backup policies covering global roles, extensions, and schema migrations too.

## 32. Inspect the Archive Before Restoring

PostgreSQL custom dumps include table-of-contents metadata viewable with `pg_restore --list`:

```bash
docker compose exec -T db \
  pg_restore --list \
  < backups/notesdb.dump
```

`pg_restore --list` verifies archive structure yet **does not substitute for a real restore**. You can see tables, constraints, sequences, and data TOC entries, though an empty source DB still produces a structurally valid dump.

Questions to answer:

- Which database and release produced this dump?
- Does it contain `public.notes` and its sequence?
- Does file size align with expected row counts?
- Did the backup job log any warnings or errors?
- Must any roles or extensions exist beforehand?
- Does the archive hash match a protected manifest?
- Does its timestamp satisfy the approved RPO?

**Never leave `notesdb.dump` on the same host disk as your sole production backup.** Move it to an independent failure domain with encryption and access controls.

## 33. Restoring Into a Separate Compose Project

This exercise **never overwrites** the primary volume. We use `notes-restore` as a distinct Compose project so Compose provisions a separate network and volume scoped by project name when fixed volume names aren't declared.

Diagram:

```text
Project compose-notes-lab
  api :18090
  db  → compose-notes-lab_pgdata  (untouched)

Project notes-restore
  api :18091
  db  → notes-restore_pgdata      (new)
```

Verify the project name isn't already taken:

```bash
docker compose ls
docker volume ls --filter label=com.docker.compose.project=notes-restore
```

If unknown resources exist, stop. Never use lab cleanup commands on pre-existing non-lab resources.

### One Compose Model Requirement

Our file declares:

```yaml
ports:
  - "127.0.0.1:${API_PORT:-18090}:8000"
```

When starting the recovery project, pass `API_PORT=18091`. **Same Compose definition yet distinct project and host port** avoids both port and volume conflicts.

## 34. Recovery Step 1: Bring Up a Fresh Empty Database

On a POSIX shell inside the lab directory:

```bash
API_PORT=18091 \
docker compose -p notes-restore config
```

Read the output to verify the active project is `notes-restore` and the API port will be `18091`. **Never let the recovery service bind port `18090` owned by primary.**

Start only the recovery database:

```bash
API_PORT=18091 \
docker compose -p notes-restore up -d db
```

Inspect:

```bash
docker compose -p notes-restore ps -a
```

For this fresh database, the official Postgres entrypoint initializes a new cluster and `notesdb` using the lab env/secrets.

**If `notes-restore` already existed**, stop immediately; inspect volumes and verify ownership rather than running `down -v` blindly.

## 35. Recovery Step 2: Restore the Dump Into the New Database

Before restoring, verify archive checksum:

```bash
sha256sum -c backups/notesdb.dump.sha256
```

Wait until the recovery `db` reports healthy:

```bash
docker compose -p notes-restore ps
```

From the host, stream the archive into `pg_restore` inside the recovery DB container:

```bash
docker compose -p notes-restore exec -T db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   pg_restore \
     --clean \
     --if-exists \
     --no-owner \
     --no-acl \
     -h 127.0.0.1 \
     -U notes_admin \
     -d notesdb' \
  < backups/notesdb.dump
```

### Why Use These Flags in the Lab?

- `--clean --if-exists`: drops archive objects if present before recreating them; on a **fresh recovery DB with no critical data**, this avoids conflicts.
- `--no-owner`: restores objects owned by the restoring user rather than requiring identical source owners.
- `--no-acl`: skips grants from the dump so `migrate.py` reapplies app role grants in the next step.
- `-T`: streams binary data without TTY mangling.
- `-h 127.0.0.1`: connects to PostgreSQL **inside the recovery DB container**, not via any host port.

**Critical warning:** `--clean` is destructive. Use it only after confirming the target is a **separate, newly provisioned, disposable/authorized database**, never on a production primary. If restore fails, never start the API and claim recovery succeeded.

### Never Treat Silent Shell Output as Proof

Inspect `pg_restore`'s exit code and console warnings, then follow up with SQL and application checks. A clean restore still fails RPO if the snapshot is too stale.

## 36. Recovery Step 3: Run Migration Then Start API in Read-Only Mode

Now the recovery database holds schema and data from the dump. Run the migrator to set up the `notes_app` role/grants with the lab secrets:

```bash
API_PORT=18091 \
APP_READ_ONLY=1 \
docker compose -p notes-restore up -d migrate
```

Wait for migrator exit 0:

```bash
docker compose -p notes-restore ps -a
docker compose -p notes-restore logs --tail=100 migrate
```

Once migration succeeds, start the recovery API:

```bash
API_PORT=18091 \
APP_READ_ONLY=1 \
docker compose -p notes-restore up -d api
```

`api` depends on `migrate: service_completed_successfully`, so failed migrations block startup cleanly.

### Why `APP_READ_ONLY=1`?

The recovery API exists strictly for **viewing and validating restored data**. `POST /notes` returns 403 so a tester cannot accidentally insert new records into the snapshot being verified.

**This is an application-level control, not a read-only PostgreSQL filesystem**. PostgreSQL still needs internal write access to operate; enforcing strict read-only DB rules requires PostgreSQL roles, transaction settings, or server read-only configuration rather than relying solely on an API env var.

### Keeping Environment Variables Consistent Across Commands

In POSIX shells, `APP_READ_ONLY=1 API_PORT=18091` applies only to **the immediately following command**. Whenever running later Compose commands that might reconcile or recreate containers, **re-pass the exact project and env overrides** so default `APP_READ_ONLY=0` doesn't accidentally flip the recovery API writable.

## 37. Recovery Step 4: Verify Without Altering Primary

Check recovery API readiness:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18091/ready
```

Read notes:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18091/notes
```

Compare with primary:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/notes
```

Since no new writes hit the lab after backup, both stacks return matching records.

**Note:** `created_at` and IDs match the dump; if primary continued accepting writes after the backup timestamp, the two projects **will legitimately differ**. That reflects RPO reality, not a `pg_restore` bug.

### Negative Test: Block Writes on the Recovery API

```bash
curl --include --max-time 3 \
  -H 'Content-Type: application/json' \
  -d '{"body":"khong duoc ghi"}' \
  http://127.0.0.1:18091/notes
```

Expect HTTP `403` with `{"error":"read-only recovery"}`.

**Never route production traffic** to this lab recovery stack; it serves strictly for restore validation and lacks app auth/TLS.

## 38. Recovery Step 5: SQL Data Integrity, Ownership, and Roles

HTTP 200 from the API alone does not guarantee full data fidelity.

Run an SQL check on the recovery DB:

```bash
docker compose -p notes-restore exec db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   psql -h 127.0.0.1 -U notes_admin -d notesdb \
   -c "SELECT COUNT(*) FROM public.notes;"'
```

Inspect roles and grants:

```bash
docker compose -p notes-restore exec db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   psql -h 127.0.0.1 -U notes_admin -d notesdb \
   -c "\du"'
```

Production restore verification also covers:

- Schema version, constraints, indexes, and foreign keys.
- Actual DB roles and ACLs rather than guessing from role names.
- Sequence state: newly inserted IDs must not collide after restore.
- Business reconciliation against external systems.
- Version-appropriate database consistency checks.
- Attachments/object storage, queue offsets, and point-in-time secrets alignment.
- WAL/binlog replay when dictated by RPO.

**`pg_dump`/`pg_restore` is not a full-cluster physical backup or PITR mechanism**. Stricter requirements call for physical backups/PITR alongside monitoring and recovery drills.

## 39. Recovery Step 6: Clean Up the Recovery Project Without Touching Primary

Once restore validation is complete and you want to stop the verification project:

```bash
API_PORT=18091 \
APP_READ_ONLY=1 \
docker compose -p notes-restore down
```

This runs `down` **without `-v`**, leaving named volumes intact by default. Once stopped, `notes-restore_pgdata` remains and must follow your lab evidence/data retention policy.

On a **disposable lab VM**, after confirming exact volume names and ownership, you can schedule removing only the lab volumes once no longer needed. Never make volume deletion a routine part of backup/restore drills. **Never run `docker compose down -v` on primary while valuable data resides there.**

## 40. When the Database Fails: Diagnose Layer by Layer

```text
Is the client calling the API?
  ↓
Is host port 18090 published properly?
  ↓
Is the API process alive running the right image?
  ↓
Does the API resolve service DNS "db"?
  ↓
Is PostgreSQL healthy and accepting connections?
  ↓
Are credentials and role grants correct?
  ↓
Did migration finish and create valid schema?
  ↓
Are volume mount, permissions, and data intact?
  ↓
Do SQL queries and business responses succeed?
```

Never bump CPU/RAM, delete volumes, or bypass migrations **before** identifying the failing layer.

Common read-only inspection commands:

```bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api
docker compose logs --timestamps --tail=100 db
docker compose logs --timestamps --tail=100 migrate
docker compose config
```

Remember `docker compose config` interpolates settings; operators must redact sensitive fields before sharing production outputs.

## 41. End-to-End Troubleshooting Table

| Symptom | Common cause | Next check |
| --- | --- | --- |
| `docker compose up` says migrate image missing | API image not built yet | Run `docker compose build api` before `up` |
| API logs `could not translate host name db` | Wrong network, project, or service DNS | `docker compose ps`, network membership |
| API fails connecting to `localhost:5432` | `localhost` is the API container | Set `DB_HOST=db` |
| `connection refused` even though `db` exists | PostgreSQL not listening / still starting | DB logs, readiness, port |
| `pg_isready` healthy yet app fails login | Wrong DB role, password, or grants | Migrate logs, app DB credentials |
| `role notes_app does not exist` | Migrator did not finish or failed | `compose ps -a`, migrator exit code |
| `permission denied for table notes` | `GRANT` didn't run or wrong role | SQL privileges and schema |
| `permission denied for sequence notes_id_seq` | Missing sequence `USAGE` grant | Migrator grants |
| PostgreSQL init fails on password | Secret file missing, empty, or wrong path | Compose secrets, `POSTGRES_PASSWORD_FILE` |
| Non-root API denied reading secret | File-backed secret permissions incompatible | Mount mode/host ACLs, lab permissions |
| PostgreSQL initializes blank DB after restart | Wrong volume or project name | `docker volume ls`, Compose config |
| `POSTGRES_PASSWORD_FILE` changed yet old password stays | Init runs on blank dir only | SQL `ALTER ROLE` / rotation policy |
| Docker host port 18090 occupied | Another process/service holds the port | `ss -lnt`, Compose port mapping |
| Host cannot reach DB:5432 directly | DB publishes no ports (by design) | Access via API or `compose exec db` |
| API running yet `/ready` returns 503 | DB/schema unavailable | DB health/logs and API logs |
| API health turns `unhealthy` | Probe failed enough consecutive retries | `.State.Health.Log`, `/ready` |
| Migrator `Exited (0)` | One-off job succeeded | Expected, not a restart error |
| App `Exited (1)` | Import, syntax, env, or runtime exception | API logs, image ID |
| `no space left on device` | Host/volume disk or inodes full | Filesystem/volume capacity |
| PostgreSQL `OOMKilled` | Limit too low or workload spike | Inspect, kernel/cgroup metrics |
| PG dump file corrupted | TTY enabled or command failed | `exec -T`, archive list/hash |
| `pg_restore` fails on role ownership | Source owners/grants differ | Conditional `--no-owner --no-acl` |
| Restore API port collides with primary | Forgot `API_PORT=18091` | Verify Compose config before `up` |
| Restore API accepts writes | Forgot `APP_READ_ONLY=1` | Recovery env, POST negative test |
| Restored data older than primary | Backup predates newer writes | RPO, WAL/CDC, decision log |
| `postgres:18` rejects old data mount | Major-version PGDATA layout/upgrade differences | Upgrade guide and backup |
| `docker compose down -v` wiped DB | Named volume removed | Restore from backup, fix runbook |
| API rebuilt yet still runs old image | Service wasn't recreated/rebuilt properly | Image ID, planned `docker compose up -d --build` |
| Data disappeared after renaming project | Volume prefix changed | `-p`, volume labels and names |
| `curl` reports SSL handshake error | Lab speaks HTTP only, no TLS | Match scheme/port; configure TLS for production |
| DB connection count climbs steeply | New DB connection per request | Connection pooling and budgets |
| API accidentally public | Wrong host bind, interface, or firewall | Bind loopback, network ACLs |

**Never use `docker system prune` as a troubleshooting step**. When volumes, mounts, or roles are at fault, Engine-wide pruning can erase the very data you need to recover.

## 42. Performance and Resource Limits

The lab API opens a fresh connection per HTTP request; PostgreSQL incurs connection management overhead. Under higher load, consider:

- Connection pooling in the app or via PgBouncer.
- `max_connections` sized to DB CPU/RAM and replica count.
- Query and index tuning before throwing more memory at it.
- Backpressure, request concurrency caps, and timeouts.
- Database `statement_timeout` and controlled circuit breakers.
- CPU, memory, and PID limits with OOM monitoring.
- Volume filesystem and I/O latency metrics.
- Preventing retry storms right as the DB recovers.
- Avoiding heavy readiness queries every few seconds.

### Resource Limits in Compose

```yaml
mem_limit: 256m
pids_limit: 128
```

apply to the lab API when enforced by the Engine/cgroups on your platform. They do not "reserve RAM exclusively" for the API, nor do they replace host capacity planning.

Setting Docker CPU quota too low slows requests, builds queues, and increases memory pressure. PostgreSQL has its own `shm_size`, though enlarging `/dev/shm` **does not conjure free RAM**.

**Never assume `OOMKilled=true` solely from `ExitCode=137`**; check kernel logs, cgroup memory events, and `docker inspect`.

## 43. Security in a Database-Backed Compose Model

### Controls Applied in the Lab

- Database sits strictly on the internal Compose network with no published host ports.
- API publishes solely on host loopback.
- App and migrator run as a non-root UID.
- API receives only application-scoped DB credentials.
- Migrator receives admin credentials solely for schema/role provisioning.
- Secrets stay out of YAML source, Dockerfiles, and images.
- App root filesystem is read-only with `no-new-privileges` and `cap_drop: ALL`.
- SQL inserts use parameterized placeholders.
- Input length validation and generic errors avoid leaking raw DB exceptions.
- Database data lives on a named volume; backups use `pg_dump` with checksums.

### What Remains Insufficient for Production

- No end-user authentication or authorization.
- No TLS/mTLS on the API and no TLS configured on PostgreSQL connections.
- Local secret files are not automatically encrypted or rotated.
- Image tags are neither digest-pinned nor signed/scanned under policy.
- No SBOM, provenance, or attestations.
- No centralized logs, metrics, traces, or alerting.
- No CI/CD approvals or canary/blue-green rollouts.
- No off-host backup replication, PITR, or HA.
- No full schema-migration toolchain or rollback framework.
- No load balancing or multi-host failure domains.
- No application-level audit trail or rate limiting.

**Having healthchecks and non-root containers does not make a stack production-ready for security, availability, or compliance.**

## 44. Compose Config and Environments: Avoiding Config Drift

In the lab:

```yaml
APP_READ_ONLY: ${APP_READ_ONLY:-0}
```

and:

```yaml
- "127.0.0.1:${API_PORT:-18090}:8000"
```

interpolate variables **from the shell environment running the Compose CLI**. They differ from `environment:` values injected into container processes.

Rules:

1. Know where `docker compose` reads env vars from, including any `.env` file.
2. Keep project name, profiles, `-f` file list, and `--env-file` consistent.
3. For the recovery project, always pass `API_PORT=18091 APP_READ_ONLY=1` on commands that reconcile or recreate.
4. Never store plaintext production credentials in `.env` when a secret manager should be used.
5. Never dump full effective configs into public logs if sensitive env values exist.
6. Compare the desired Compose model against **runtime `docker inspect`** to verify applied state.
7. Before upgrading PostgreSQL major versions, check PGDATA paths, backup formats, and migration paths.

## 45. From Demo to Multi-Environment Deployment

A team might structure files as:

```text
compose.yaml             → shared service definitions
compose.dev.yaml         → authorized dev mounts / hot reload
compose.prod.yaml        → resource limits, policies, secrets
.env.example             → non-secret variable keys only
```

This is a suggested layout, not files provided in this lab.

Example merge:

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config
```

Files merge per Compose semantics. If build contexts, volume sources, ports, or secret paths get overridden, review the effective merged model before deploying.

**Do not equate** `docker compose up` with Swarm's `docker stack deploy`: they differ in field support and semantics. In Swarm, tasks can move across nodes while **local named volumes do not automatically follow the task**.

## 46. A Sensible CI/CD Pipeline for This Stack

```mermaid
flowchart TD
    CODE["Source commit + lockfile + Dockerfile"] --> TEST["Unit/integration tests"]
    TEST --> BUILD["BuildKit cache, image build"]
    BUILD --> SCAN["Image scan/SBOM/provenance"]
    SCAN --> GATE{"Passes policy?"}
    GATE -->|No| STOP["Halt release"]
    GATE -->|Yes| REG["Push immutable image digest"]
    REG --> DBPLAN["DB migration plan + backup"]
    DBPLAN --> DEPLOY["Deploy env-specific app/DB config"]
    DEPLOY --> READY["Ready + smoke tests + traffic gate"]
    READY --> OBS["Monitoring/SLO + rollback window"]
```

Key principles:

- `Dockerfile` should use pinned base digests and hashed/locked dependencies.
- BuildKit cache only speeds builds; never skip tests or scans on cache hits.
- Push images tagged by commit and capture the **approved registry digest**.
- App releases and schema migrations must share compatibility and rollback plans.
- Secret files do not belong in the Git repository.
- Deployment gates must check readiness and synthetic probes, not just `docker compose up -d` returning 0.
- Databases must never be recreated against a **different volume** due to accidental project or file-set drift.
- Pre-migration backups for risky schema changes must be restore-tested.
- Releases must verify artifact, configuration, and data independently.

## 47. Testing Failure Modes Before Going Live

Run intentionally on an **isolated lab VM**, never impacting production:

| Test | Command / action | Expected |
| --- | --- | --- |
| API recreate | `docker compose up -d --no-deps --force-recreate api` | Notes remain in DB |
| DB restart | `docker compose restart db` | API may briefly return 503 then become ready |
| DB stop | `docker compose stop db` | `/live` may return 200, `/ready` returns 503 |
| DB start | `docker compose start db` | Readiness recovers |
| Invalid input | POST `{"body":""}` | HTTP 400 |
| Query-like payload | POST body containing SQL syntax | Stored as text, SQL not executed |
| Recovery read-only | POST to port 18091 | HTTP 403 |
| Separate project | `-p notes-restore` | Network/volume isolated from primary |
| Backup verification | `sha256sum -c` and `pg_restore --list` | Bytes and archive structure verified |
| Data restore | `pg_restore` into new DB | Notes readable on recovery API |
| Resource stress | Observe `docker stats --no-stream` | Never infer OOM from snapshot alone |
| Host loss | Simulate only in dedicated DR drills | Local volume does not auto-replicate |

**Never deliberately destroy a primary named volume or stress memory on a shared host** just to "prove volumes can be lost." Critical data protection is verified via copies, not by wiping sources.

## 48. Lab Acceptance Checklist

| Question | Evidence |
| --- | --- |
| On the right Docker context? | `docker context show` |
| Project names/ports free of conflicts? | `docker compose ls`, `docker ps -a` |
| Source free of secrets/backups? | `.dockerignore`, source review |
| API image built cleanly? | `docker compose build api`, image ID |
| `migrate` used the right image? | Image tag/ID, migration logs |
| Secret files created properly? | Host ACL/path, mount readability |
| Postgres admin and app roles separated? | SQL role/grant checks |
| DB only on internal service network? | `db` has no `ports:` |
| API published only on loopback? | Compose config and host port |
| DB `healthy`? | `docker compose ps`, health logs |
| Migrator `Exited (0)`? | `docker compose ps -a` |
| API `healthy` and `/ready=200`? | HTTP + Docker health |
| POST note succeeded? | HTTP 201 and returned ID |
| GET notes returned right data? | HTTP 200, note bodies and count |
| Invalid input blocked? | HTTP 400 |
| Recreating API preserved data? | Before/after notes identical |
| Named volume mounted to right PGDATA path? | Mount inspect, volume labels |
| Avoided `down -v`? | Change/runbook discipline |
| `pg_dump -Fc` and hash valid? | Dump file, SHA256SUMS |
| Backup archive readable? | `pg_restore --list` |
| Restored to fresh database/project? | `notes-restore`, separate pgdata |
| Recovery API read-only? | `APP_READ_ONLY=1`, POST 403 |
| SQL row count matches API output? | Query and JSON response |
| Secrets kept out of logs? | Review/redaction |
| Resource limits and healthchecks sound? | `docker inspect`, monitoring |
| Downtime/rollback plan documented? | RPO/RTO and release gate |
| Single-host limits recognized? | Failure-domain review |

**You pass** when API create/read paths work end-to-end, the database genuinely holds data, data survives API recreation, backups verify and restore into a separate project, and no credentials or database ports leak unintentionally.

## 49. Self-Check Questions

1. What problems does Docker Compose solve when running an API alongside a PostgreSQL container?
2. Where does service name `db` resolve when the API calls the database?
3. Why doesn't `localhost:5432` inside the API container reach the PostgreSQL container?
4. How does Compose `ports:` differ from Dockerfile `EXPOSE`?
5. Why shouldn't the DB service publish a port to the Docker host?
6. How does a named volume differ from a container's writable layer?
7. Why doesn't deleting the API container delete PostgreSQL data?
8. Why is `docker compose down -v` dangerous for databases?
9. How does `docker compose -p` affect network and volume names?
10. Why check `docker context` before running Compose?
11. How does a multi-stage Dockerfile separate build dependencies from runtime?
12. What does a BuildKit cache mount accelerate, and why isn't it a source of truth?
13. Why must `.dockerignore` exclude secrets and backup files?
14. Why copy `requirements.txt` before Python source files?
15. What do `USER 10001:10001` and `no-new-privileges` protect?
16. How do Compose file-backed secrets differ from a production secret manager?
17. Why keep DB passwords out of `ARG` and Dockerfile `ENV`?
18. Which privileges separate the database admin role from the app role?
19. What tasks does the lab migrator perform before the API starts?
20. Why does the app role need `USAGE` on sequence `notes_id_seq`?
21. Why isn't `CREATE TABLE IF NOT EXISTS` a complete migration system?
22. Does `depends_on: condition: service_healthy` handle dependency outages after startup?
23. Which type of service fits `service_completed_successfully`?
24. Why is migrator `Exited (0)` considered success?
25. Does `pg_isready` prove app passwords, roles, and schemas are valid?
26. How do `/live` and `/ready` behave differently when the DB stops?
27. Why doesn't Docker healthcheck `unhealthy` automatically reroute traffic or restart containers?
28. Which validations are applied to a `POST /notes` request?
29. Which SQL injection patterns do Psycopg parameter placeholders prevent?
30. Why shouldn't the API return raw database exceptions to clients?
31. How many rows does `GET /notes` return at most in the lab?
32. Where does the app process read its DB password from, and where does `db` read the admin password?
33. Why does the official Postgres image only use `POSTGRES_*` on initial data-directory setup?
34. Does editing `POSTGRES_PASSWORD_FILE` rotate an existing role's password?
35. Why can an empty volume created after renaming a project look like data vanished?
36. Which command recreates only the API without recreating the DB in this lab?
37. After recreating the API, what evidence proves the DB kept all records?
38. How does `docker compose stop db` differ from a crash under a restart policy?
39. Why is `pg_dump` safer here than hot-tarring an active data directory?
40. What does `-T` protect in `docker compose exec -T db` during a binary dump?
41. What evidence do `pg_dump -Fc` and `pg_restore --list` provide?
42. Why doesn't a SHA-256 checksum alone prove a restore is business-valid?
43. Why must recovery target a new project and volume instead of overwriting primary?
44. What risk do `--clean --if-exists` carry if pointed at the wrong DB?
45. Does `APP_READ_ONLY=1` make the PostgreSQL server read-only?
46. Why check row counts, schema, and sequences after restoring?
47. If primary receives writes after the backup, must recovery match primary identically?
48. When are PITR/WAL and cross-failure-domain backups required?
49. Which gaps keep this lab from being production-ready on the public Internet?
50. Which artifacts and gates should a CI/CD pipeline enforce to deploy an API+DB stack reliably?

**Key takeaway:** **Docker Compose connects applications and PostgreSQL via service DNS on a shared network**, not via the API container's `localhost`. Use a **named volume** for data, **healthchecks and one-off migrations** for startup ordering, **file-backed secrets** and a **least-privilege app DB role** to keep passwords out of config and admin rights away from the API. Build the API image with Dockerfile/BuildKit, verify **`POST`/`GET` genuinely write and read PostgreSQL**, prove **recreating the API leaves data intact**, and **back up with `pg_dump` then restore into a separate project** before declaring recoverability. **Never equate Compose `up`, Docker `healthy`, or the existence of a dump file with production readiness**: you still need digest pinning, TLS/auth, offsite backups, RPO/RTO alignment, migration compatibility, monitoring, and rollback drills.
