# Backups and Recovery

## Distinguishing Image Rollback from Post-Migration Data Recovery

When updating a Docker Compose application, a single deployment typically modifies **two independent kinds of state**:

1. **Application:** the image, command, environment, service definition, and the container created from that image.
2. **Data:** schemas, records, transactions, files, and volumes in PostgreSQL, Redis, or other storage services.

Therefore, **rolling back an image** (reverting a service to an older application image) **is not equivalent to restoring the database**. Docker Compose can recreate the API container from the `v1` image, yet SQL migrations already committed in PostgreSQL remain in the database volume; records just written by the `v2` app do not automatically vanish either.

Conversely, **restoring a database from a pre-migration backup** returns the schema and data to an earlier snapshot timestamp, yet **does not automatically change the running application image**. If the `v2` image requires a column added by a migration while the database was restored to the `v1` schema, the `v2` API may fail to start properly or return query errors. Restoring an old backup can also **lose transactions written after the backup timestamp**.

This lesson belongs to the **Backups and Recovery** chapter of the **DEVOPS_DOCKER_COMPOSE** module: declaring and operating multi-container applications with services, networks, volumes, environment variables, healthchecks, dependencies, secrets, and persistent data; building reproducible dev/integration test stacks and troubleshooting runtime incidents. The specific focus is **distinguishing an image rollback decision from a post-migration data restore decision**, without performing destructive restores on real databases.

> **Core rule:** Rolling back an image changes **the running program code**; restoring a database changes **the data state**. They are two distinct operations with separate risks, verification gates, and compatibility conditions. Never use **`docker compose down -v`** or delete volumes as a way to “roll back a database.”

### 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **image rollback**, **container recreate**, **schema migration rollback**, **database restore**, and **point-in-time recovery (PITR)**.
2. Explain why **`docker compose restart`** does not automatically apply a new/old image and **`docker compose up`** does not automatically reverse database migrations.
3. Determine **backward-compatible schema** conditions when rolling back from image `v2` to `v1`.
4. Explain the hazards when migrations **DROP/RENAME columns**, change data types, perform bulk updates, or discard non-reconstructible information.
5. Create a **pre-migration backup** using PostgreSQL **`pg_dump -Fc`** and copy the binary archive out of the container.
6. Verify backup readability and scope; understand why a **backup artifact without a restore drill** does not sufficiently guarantee recovery.
7. Operate a lab with **PostgreSQL, `v1`/`v2` API images**, and an isolated **`restore_db`** in Docker Compose.
8. Run an additive column migration, deploy image `v2`, write new data, and roll back to image `v1` without losing data.
9. Restore the **pre-migration backup** into a separate database and verify schema `v1` and old record counts.
10. Compare the **live DB remaining on `v2`** against the **restored DB on `v1`**, calculating the RPO impact of post-backup transactions.
11. Choose between **app rollback**, **fix forward**, **data repair**, and **restore/PITR** based on the actual incident rather than a single generic command.
12. Build a runbook covering maintenance windows, writer freezes, backups, compatibility, verification, and incident communication.

### 2. Five Commonly Confused Mechanisms

| Operation | What Changes? | What Does **Not** Change Automatically? | Example |
|---|---|---|---|
| **Image rollback** | API container runs older image/release | DB volume, schema, records, and migration history | app v2 → app v1 |
| **Container recreate** | Container process, config, image re-applied | Named volume persists unless explicitly deleted | `docker compose up -d app` |
| **Logical migration rollback** | SQL/schema/data if a safe reverse script exists | App image does not automatically revert | DROP newly added column, only if no needed data is lost |
| **Database backup restore** | DB rebuilt from snapshot/backup | App image and traffic routing do not auto-switch | `pg_restore pre_v2.dump` |
| **PITR** | DB recovered to a feasible timestamp/LSN from base backup + logs | Image/Compose config does not auto-revert | Recover PostgreSQL to right before a bad transaction |

A migration inside an **uncommitted transaction** can be **rolled back** at the SQL level; once **COMMIT** runs, deploying an old image **cannot undo that transaction**. A reverse SQL migration also cannot necessarily recover information destroyed by a destructive change.

**Key distinction:** An image is a replaceable artifact via Compose; a database is persistent state with an independent lifecycle tied to volumes, backups, and transaction logs.

### 3. Why Doesn't Docker Compose Roll Back the Database?

Example services:

~~~yaml
services:
  app:
    image: registry.example.org/team/app:v2
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
~~~

After migration `v2` succeeds inside **`db`**, volume **`db_data`** holds the `v2` schema and data. If you only revert the app image reference to **`v1`** and run:

~~~bash
docker compose up -d --no-deps app
~~~

Compose recreates the API container with the older image when config/image changed, yet it **does not run reverse SQL migrations**, **does not restore backups**, and **does not delete `db_data`**. The database stays in its migrated state.

**The `--no-deps` flag** is appropriate only when `db`/dependent services are already running and verified ready; it does not ensure the DB schema matches the new or old image.

Conversely, **`docker compose restart app`** only restarts the existing app container; it is not a reliable way to swap images, configs, or environments. To apply a newer or older Compose release, inspect the effective model and recreate containers as needed.

### 4. App and Database Compatibility Matrix

Call **`v1`** the old API using only columns **`id, email`**, and **`v2`** the new API also using **`display_name`**.

| App Image | DB Schema | Expected Outcome | Notes |
|---|---|---|---|
| **`v1`** | **`v1`**: `id`, `email` | **Works** | Pre-migration state |
| **`v2`** | **`v1`**: lacks `display_name` | **Likely fails** | `v2` code queries a non-existent column |
| **`v2`** | **`v2` additive**: adds nullable `display_name` | **Works** | Schema expanded |
| **`v1`** | **`v2` additive**: preserves `id`, `email` | **Works** | Image rollback needs no data restore |
| **`v1`** | **`v2` breaking**: `email` dropped/renamed | **Fails** | Image rollback alone is insufficient |
| **`v2`** | DB restored to **`v1`** | **Likely fails** | `v2` image requires planned migration re-application |

**Compatibility is an actual property of code + SQL schema + data**, not a guarantee of version numbers. Complex migrations require testing reads/writes, defaults, constraints, indexes, triggers, views, and other dependencies.

### 5. Expand–Migrate–Contract to Preserve a Rollback Path

A database update strategy can be split into three phases:

~~~mermaid
flowchart LR
    A["Schema v1<br/>app v1"] --> B["EXPAND<br/>add nullable column"]
    B --> C["Deploy app v2<br/>read/write new schema"]
    C --> D["MIGRATE DATA<br/>backfill, dual-write if needed"]
    D --> E["CONTRACT<br/>drop old column once safe"]
    C -->|"Image rollback if compatible"| B
    E -. "Cannot roll back app v1 by default" .-> C
~~~

In the **expand** phase, avoid breaking columns or constraints still required by `app v1`. You can add nullable columns, backfill data, keep `app v1` able to read/write, and use feature flags or dual-read/dual-write where needed.

In the **contract** phase—for example **`DROP COLUMN email`** after all consumers have moved—`app v1` loses its simple rollback path. Treat contraction as a separate change with its own window and risk decision; never blindly bundle it into the same deployment as the new image.

**PostgreSQL SQL DDL is transactional for many operations**, yet a committed migration is not “undone” by swapping an application tag. A large `ALTER TABLE` can also hold locks and impact traffic; review locking, runtime, and backups.

### 6. Recovery Point Objective, Recovery Time Objective, and Transaction Loss

**RPO — Recovery Point Objective** is the maximum acceptable data loss measured in time for a recovery scenario. **RTO — Recovery Time Objective** is the acceptable duration to restore the service.

Suppose:

~~~text
09:00 — pre-migration backup
09:10 — migration v2 commits
09:20 — app v2 accepts a new order
09:40 — app bug discovered
09:50 — restore 09:00 backup
~~~

Restoring only the **09:00** backup omits the **09:20** record, risking its loss if replacing the live database. Actual impact spans all writes after the backup, not just one illustrative order. A **`pg_dump -Fc`** backup cannot recover to **09:19** via WAL on its own; PostgreSQL PITR requires designing **base backups + continuous WAL archiving** and a compatible restore procedure.

**An image rollback at 09:40**, provided the schema stays compatible and data is uncorrupted, preserves the 09:20 record. Thus **restoring an old DB backup just because the app has a bug** can cause unnecessary data loss.

### 7. Action Selection Matrix When Post-Migration Errors Occur

| Scenario | Primary Option to Evaluate | Warning |
|---|---|---|
| `app v2` has logic bug; `v2` schema stays `v1`-compatible; data intact | **Rollback to image `v1`** | Verify data written by `v2` is still accepted by `v1` |
| `app v2` has minor bug; rolling back to `v1` breaks on new DB | **Fix forward** app/schema, or planned restore | Do not run `v1` image against a DB its code cannot understand |
| Migration failed before transaction committed | Let transaction roll back, inspect DB state, re-run plan | Do not assume schema reverted if migration had non-transactional steps |
| Migration committed and corrupted data | **Data repair, restore/PITR** per RPO/RTO | Isolate writers and assess recent transactions |
| Backup exists yet restore was never tested | **Restore drill on separate instance** | Never overwrite live DB before verifying the archive |
| Image `v2` still running while DB restored to `v1` | Switch app to compatible version or re-apply migration per plan | Restoring does not automatically swap app images |
| DB container recreated while volume remains intact | Not a restore | Named volume was preserved; inspect exact DB state |

### 8. Responsibility Boundaries Between Compose, Migration Tools, and Backup Tools

**Docker Compose** manages services, containers, networks, volumes, and passes env/secrets. It supports startup healthchecks/dependencies, yet does not verify DB schema correctness or migration safety.

**Migration tools** (Alembic, Flyway, Liquibase, Rails migrations, or controlled SQL) manage schema versions, ordering, and change history. Migrations need locking / single-execution guarantees so multiple API replicas do not race migrations at startup.

**Backup tools** (`pg_dump`, `pg_basebackup`/WAL archives, properly designed consistent snapshots, dedicated DB solutions) enable data recovery. They encompass retention, encryption, restore validation, and off-host storage.

**Applications** need code/schema compatibility strategies, timeouts, retries, transactions, and error handling. A **database ready** healthcheck does not equal **schema at the right version**. Production can use a separate **one-shot migration job** with **`service_completed_successfully`** before starting `app v2`; even then, migration success must be verified at the schema/data level.

### 9. Warnings Before the Practical Lab

The lab below uses only **harmless sample data**, loopback host ports **`127.0.0.1`**, dedicated Docker volumes, and demo images. **Never run `pg_restore`, `DROP`, or `down -v` commands against production databases**. Never connect the lab to DBs holding real customer data or credentials.

Lab objectives:

1. Start in state **`app image v1 + schema v1`** with 2 sample accounts.
2. Create a **PostgreSQL custom-format backup** before making changes.
3. Run an **additive** migration adding **`display_name`**, then deploy image `v2`.
4. Insert a third account on `v2`.
5. Roll the API image back to `v1` and prove the **database still has 3 records + the new column**.
6. Restore the backup into a **separate `restore_db`**, attach **`recovery_app v1`**, and prove the restored database has only **2 records + schema `v1`**.
7. Compare what is preserved by an image rollback versus what is lost when restoring an older snapshot.

The lab focuses on technical mechanics; real production needs off-host backups, writer freezes, PITR, secret managers, and pre-restore approvals.

### 10. Prerequisites and Lab Structure

Requires a modern Docker Engine / Compose plugin v2, terminal, editor, disk space for two PostgreSQL named volumes, and initial Internet access to pull images / install Python dependencies. Examples work on Linux/macOS and Docker Desktop; **directory creation shell commands** below use POSIX shell. On Windows PowerShell, create directories via File Explorer or equivalent cmdlets.

Check:

~~~bash
docker version
docker compose version
docker info
~~~

Create structure:

~~~text
image-vs-data-recovery-lab/
├── compose.yaml
├── .env
├── .gitignore
├── app/
│   ├── Dockerfile
│   └── app.py
├── db/
│   ├── init/
│   │   └── 001_accounts.sql
│   └── migrations/
│       └── 002_expand.sql
└── backups/
    └── (empty before taking backup)
~~~

**Run all Compose commands below from inside `image-vs-data-recovery-lab`.** Use the explicit project name **`restore-lab`** for every operation. Do not set fixed container names or external volumes. Using a fresh project name on later runs avoids accidentally reusing an old database.

Create **`.gitignore`**:

~~~gitignore
.env
backups/
*.dump
__pycache__/
~~~

In the lab **`.env`** holds only the image tag and a **dummy test password**, yet keeping it out of Git builds good security habits. **Never use this illustrative password on any real network or system**.

### 11. Data Schema `v1` and Migration `v2`

Create **`db/init/001_accounts.sql`**:

~~~sql
CREATE TABLE public.accounts (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL UNIQUE
);

INSERT INTO public.accounts (email) VALUES
    ('alice@example.test'),
    ('bob@example.test');
~~~

This is schema `v1` with **2 records** and columns **`id, email`**. The PostgreSQL official image's **`/docker-entrypoint-initdb.d`** path executes init scripts only when **PGDATA is uninitialized**; **`docker compose restart db`** or recreating the container with the existing named volume **does not re-run these init scripts**.

Create migration **`db/migrations/002_expand.sql`**:

~~~sql
BEGIN;

ALTER TABLE public.accounts
    ADD COLUMN IF NOT EXISTS display_name text;

UPDATE public.accounts
SET display_name = split_part(email, '@', 1)
WHERE display_name IS NULL;

COMMIT;
~~~

Effects:

- Adds a **nullable `display_name`** column while keeping **`email`** so API `v1` can still query.
- Backfills display names from the portion before **`@`** for existing records.
- Wraps DDL and `UPDATE` inside one PostgreSQL transaction so any error before `COMMIT` rolls back changes within that transaction.
- **`IF NOT EXISTS`** does not make a migration universally safe to re-run in every scenario; real environments need migration history and locking.

**Do not `DROP email` in this migration.** Dropping `email` breaks API `v1` compatibility and makes image rollback alone insufficient.

### 12. API `v1`/`v2`: Same Source Code, Different Image Artifacts

The lab uses a Python HTTP app and the **`psycopg` 3** PostgreSQL driver. One Dockerfile builds **two image tags** by varying **`APP_VERSION`** at build time:

- **`rollback-lab-app:v1`** queries only **`id, email`**.
- **`rollback-lab-app:v2`** additionally queries **`display_name`** and enables `POST` to create new accounts.

Both images share the same Python source, while metadata and `v1`/`v2` code paths differ via a build argument baked into image **`ENV`**. This is a controlled simulation of releasing two application versions, not a volume/database swap.

Create **`app/Dockerfile`**:

~~~dockerfile
FROM python:3.12-slim

RUN pip install --no-cache-dir "psycopg[binary]==3.2.9"

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

ARG APP_VERSION=v1
ENV APP_VERSION=${APP_VERSION}
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

**Note:** Pinning the library version gives the lab greater consistency than installing latest, though the base image tag itself can still shift. Production CI should lock dependencies, pin base image digests, scan images, and manage builders.

In the lab, the database password is a dummy string to avoid host-specific file-backed secret permission issues. **Do not treat passing passwords via `environment` in this demo as a production pattern**: environment variables can surface in `inspect` and diagnostics. Real environments must use a secret manager or properly scoped Compose secrets, verifying non-root runtime ownership and file permissions.

### 13. Write API `v1`/`v2` in Python and `psycopg`

Create **`app/app.py`**:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


APP_VERSION = os.environ.get("APP_VERSION", "v1")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_NAME = os.environ.get("DB_NAME", "appdb")
DB_USER = os.environ.get("DB_USER", "app")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")


def connect_db():
    return psycopg.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        connect_timeout=3,
    )


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/health", "/accounts"):
            self.respond(404, {"error": "not_found"})
            return

        try:
            with connect_db() as conn:
                with conn.cursor() as cur:
                    if self.path == "/health":
                        if APP_VERSION == "v2":
                            cur.execute(
                                "SELECT display_name "
                                "FROM public.accounts LIMIT 1"
                            )
                        else:
                            cur.execute(
                                "SELECT email FROM public.accounts LIMIT 1"
                            )
                        self.respond(
                            200,
                            {"status": "ok", "app_version": APP_VERSION},
                        )
                        return

                    if APP_VERSION == "v2":
                        cur.execute(
                            "SELECT id, email, display_name "
                            "FROM public.accounts ORDER BY id"
                        )
                        columns = ("id", "email", "display_name")
                    else:
                        cur.execute(
                            "SELECT id, email "
                            "FROM public.accounts ORDER BY id"
                        )
                        columns = ("id", "email")

                    rows = [
                        dict(zip(columns, values))
                        for values in cur.fetchall()
                    ]
                    self.respond(
                        200,
                        {"app_version": APP_VERSION, "accounts": rows},
                    )
        except psycopg.Error:
            self.respond(503, {"error": "database_or_schema_unavailable"})

    def do_POST(self):
        if self.path != "/accounts":
            self.respond(404, {"error": "not_found"})
            return

        if APP_VERSION != "v2":
            self.respond(405, {"error": "v1_is_read_only_in_this_lab"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 4096:
                self.respond(400, {"error": "invalid_payload_length"})
                return

            payload = json.loads(self.rfile.read(length))
            email = str(payload.get("email", "")).strip()
            display_name = str(payload.get("display_name", "")).strip()

            if not email or "@" not in email or not display_name:
                self.respond(400, {"error": "invalid_account"})
                return

            with connect_db() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO public.accounts "
                        "(email, display_name) "
                        "VALUES (%s, %s) RETURNING id",
                        (email, display_name),
                    )
                    account_id = cur.fetchone()[0]

            self.respond(
                201,
                {"id": account_id, "app_version": APP_VERSION},
            )
        except (ValueError, TypeError, AttributeError):
            self.respond(400, {"error": "invalid_payload"})
        except psycopg.errors.UniqueViolation:
            self.respond(409, {"error": "email_already_exists"})
        except psycopg.Error:
            self.respond(503, {"error": "database_or_schema_unavailable"})


if __name__ == "__main__":
    print(f"API {APP_VERSION} listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**How the lab uses the API:**

- On image **`v1`**, **`GET /accounts`** reads only **`id, email`**; **`GET /health`** queries **`email`**. It keeps working after the `v2` migration **provided `email` was not deleted**.
- On image **`v2`**, **`GET /accounts`** also reads **`display_name`**, and the healthcheck queries the new column directly. If the schema is still `v1`, the endpoint returns HTTP 503.
- **`POST /accounts`** is enabled only in `v2`, inserting a new record after the backup timestamp. This gives clear evidence of **writes after backup**.
- SQL parameterization with **`%s`** passes data safely into `INSERT`; never concatenate `email` directly into SQL strings.
- Error responses never leak the DB password or queries containing secrets. The lab has no authentication and should never be published to the Internet.
- The PostgreSQL transaction commits upon exiting the **`with connect_db()`** context manager cleanly. If SQL raises an exception, the context rolls back uncommitted work.

**Intentional demo limitations:** The request handler is minimal—no connection pool, rate limiting, authentication, migration locking, or schema version contract. Production apps need those mechanisms and an explicit HTTP/API compatibility contract before relying on image rollback as a recovery strategy.

### 14. Compose Model: Source Database and Independent Restore Target

Create **`compose.yaml`**:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: "${LAB_DB_PASSWORD:-local-lab-only-not-secret}"
    volumes:
      - source_data:/var/lib/postgresql/data
      - ./db/init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -U app -d appdb && psql -U app -d appdb -Atqc 'SELECT 1 FROM public.accounts LIMIT 1' >/dev/null"
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 5s

  app:
    image: "${APP_IMAGE:-rollback-lab-app:v1}"
    environment:
      DB_HOST: db
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD: "${LAB_DB_PASSWORD:-local-lab-only-not-secret}"
    ports:
      - "127.0.0.1:8088:8000"
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
      interval: 3s
      timeout: 4s
      retries: 15
      start_period: 5s

  restore_db:
    profiles: ["recovery"]
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: "${LAB_DB_PASSWORD:-local-lab-only-not-secret}"
    volumes:
      - restore_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 5s

  recovery_app:
    profiles: ["recovery"]
    image: rollback-lab-app:v1
    environment:
      DB_HOST: restore_db
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD: "${LAB_DB_PASSWORD:-local-lab-only-not-secret}"
    ports:
      - "127.0.0.1:8089:8000"
    depends_on:
      restore_db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
      interval: 3s
      timeout: 4s
      retries: 15
      start_period: 5s

volumes:
  source_data:
  restore_data:
~~~

**Data-protection details:**

| Config Element | Meaning |
|---|---|
| **`source_data`** | Live PostgreSQL named volume for the lab; will be migrated |
| **`restore_data`** | **Completely separate** named volume for recovery/testing; must never point to `source_data` |
| **`restore_db` profile `recovery`** | Does not start when launching only default services |
| **`recovery_app` image `v1`** | Runs matching API `v1` against the restored database |
| **`db/init` only on `db`** | Seeds SQL on source DB when PGDATA is empty |
| **`restore_db` omits `db/init`** | When newly created, `appdb` starts empty to receive `pg_restore` |
| **`app` image from `APP_IMAGE`** | Switches `v1`/`v2` via release metadata without altering the database volume |
| **Ports 8088 and 8089 loopback-only** | Keeps both source and recovery APIs off public interfaces per lab design |
| **No DB port 5432 published** | Containers communicate via Docker DNS and internal networking |
| **`db` health checks `accounts` table** | Avoids starting `app` before sample schema init completes |
| **`restore_db` health runs only `pg_isready`** | `accounts` table does not exist before restore, still allowing `pg_restore` |

**Never add a `recovery` profile casually to a production stack.** The lab puts source and restored databases on the same Docker Engine with **different named volumes** to teach the mechanics. For real data, restore on a separate host/cluster or an environment isolated by credentials, networking, and access controls—not merely a different service name.

**Security:** `LAB_DB_PASSWORD` is a demo password **never to be used in real systems**. Passing passwords via Compose environment makes the lab easy to run, yet exposes them in `inspect`, logs, or `config`. Production must use a secret manager or properly scoped file-backed Compose secrets, rotation, and log redaction.

### 15. Create `.env` and Build Images `v1`/`v2`

Create **`.env`** in the lab folder:

~~~dotenv
APP_IMAGE=rollback-lab-app:v1
LAB_DB_PASSWORD=local-lab-only-not-secret
~~~

**`APP_IMAGE`** is the Compose interpolation variable selecting the `app` service image. **`APP_VERSION`** is baked into the built Docker image rather than read from `.env`, which helps distinguish image artifacts. Switching `v1` ↔ `v2` requires **updating `APP_IMAGE`** and recreating the `app` container.

Build both images from the same source:

~~~bash
docker build \
  --build-arg APP_VERSION=v1 \
  -t rollback-lab-app:v1 ./app

docker build \
  --build-arg APP_VERSION=v2 \
  -t rollback-lab-app:v2 ./app
~~~

These two builds produce two artifacts with different version paths in image config. Both require **`psycopg`** to connect to the DB; the first build needs network access to fetch Python packages.

Verify:

~~~bash
docker image inspect rollback-lab-app:v1 \
  --format '{{.Id}} {{json .Config.Env}}'

docker image inspect rollback-lab-app:v2 \
  --format '{{.Id}} {{json .Config.Env}}'
~~~

**Never print metadata containing credentials in production logs.** The demo image contains only `APP_VERSION`, with no `DB_PASSWORD` in image layers; `DB_PASSWORD` is injected by Compose at runtime.

### 16. Verify the Compose Model and Project Name

From the lab folder:

~~~bash
docker compose -p restore-lab config --quiet
docker compose -p restore-lab config --services
docker compose -p restore-lab config --images

docker compose -p restore-lab --profile recovery config --services
~~~

Expected table:

| Scenario | Selected Services |
|---|---|
| **Default** | **`db, app`** |
| **`--profile recovery`** | **`db, app, restore_db, recovery_app`** |
| **`APP_IMAGE` `v1`** | `app` uses **`rollback-lab-app:v1`** |
| **`APP_IMAGE` `v2`** after editing `.env` | `app` uses **`rollback-lab-app:v2`** |

**`config --quiet`** validates the schema model, does not connect to the DB, and cannot verify restored data. Always check **`config --images`** before recreating containers to catch wrong image/version selections early.

**Project ownership warning:** Never run this project on a host holding a real Compose project with the same name or colliding external paths. Use unique names and lab-only named volumes.

### 17. Start App `v1` and Schema `v1`

While `.env` still has **`APP_IMAGE=rollback-lab-app:v1`**, run:

~~~bash
docker compose -p restore-lab up -d db app
docker compose -p restore-lab ps -a
docker compose -p restore-lab logs --tail=80 db app
~~~

Compose creates:

1. A project-scoped Docker network.
2. Named volume **`restore-lab_source_data`** (exact name depends on Compose and project).
3. Container **`db`**; PostgreSQL initializes `appdb` and runs **`001_accounts.sql`** when the volume has no PGDATA yet.
4. DB healthcheck querying **`accounts`**.
5. App image `v1`, receiving `DB_HOST=db` and the demo password.

Smoke test on the Docker host:

~~~bash
curl -i http://127.0.0.1:8088/health
curl -fsS http://127.0.0.1:8088/accounts
~~~

Sample response:

~~~json
{
  "app_version": "v1",
  "accounts": [
    {"id": 1, "email": "alice@example.test"},
    {"id": 2, "email": "bob@example.test"}
  ]
}
~~~

**`id`** is assigned by the identity sequence from sample data; on a fresh volume, expect `1` and `2`. If reusing **`source_data`** from a prior run, schemas/rows may differ. Never delete volumes recklessly to “reset”; use a brand-new lab project name, or back up and clean only verified test resources holding no data to preserve.

Query source DB directly:

~~~bash
docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM public.accounts;"

docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='accounts' ORDER BY ordinal_position;"
~~~

Expected before migration:

~~~text
2
id
email
~~~

**This is the baseline** to record before backup/migration. The queries are read-only and modify no data.

### 18. Create a Pre-Migration Recovery Point

To produce a portable PostgreSQL custom-format backup artifact, run **`pg_dump -Fc`** inside the DB container and **`docker compose cp`** the binary file to **`backups`** on the host. This avoids binary redirection risks across shells with differing encodings.

Ensure **`backups/`** exists (created in Section 10). On a POSIX shell you can run:

~~~bash
mkdir -p backups
~~~

Create the archive inside the DB container:

~~~bash
docker compose -p restore-lab exec -T db \
  pg_dump -U app -d appdb -Fc -f /tmp/pre_v2.dump
~~~

**Only after `pg_dump` succeeds**, copy it to the host:

~~~bash
docker compose -p restore-lab cp \
  db:/tmp/pre_v2.dump ./backups/pre_v2.dump
~~~

Verify the backup artifact's TOC can be listed:

~~~bash
docker compose -p restore-lab exec -T db \
  pg_restore --list /tmp/pre_v2.dump
~~~

**`pg_restore --list`** checks that the archive is readable and lists its structure, yet **does not prove data restores cleanly**. Later steps run a restore drill on **`restore_db`**.

Record SHA-256 on the host file:

~~~bash
sha256sum ./backups/pre_v2.dump
~~~

On PowerShell, use **`Get-FileHash ./backups/pre_v2.dump -Algorithm SHA256`**. Hashes detect archive changes during copy/storage, **not** whether SQL/schemas/records restore accurately.

Record backup metadata:

~~~text
Backup artifact: backups/pre_v2.dump
Source project: restore-lab
Source service/database: db / appdb
Schema version: v1 (id, email)
Rows at baseline: 2
Backup format: PostgreSQL custom (-Fc)
Image/source version: rollback-lab-app:v1
Time UTC: <record actual>
SHA-256: <record actual>
Restore drill: PENDING until verified on restore_db
~~~

**A good backup is not merely a `.dump` file existing.** Production data needs encryption, off-host backups, retention, permissions, backup job monitoring, restore testing, RPO/RTO, and a plan if the host is completely lost. A file in **`backups/`** on the same host is only a copy for learning, not protection against host failure.

### 19. Run the `v2` Schema Expand Migration on Source DB

**Important:** Run the migration **after** creating the backup and copying the artifact to the host. Never run migrations without verifying the source project/context DB.

Copy the migration SQL into the DB container:

~~~bash
docker compose -p restore-lab cp \
  ./db/migrations/002_expand.sql db:/tmp/002_expand.sql
~~~

Execute as database user `app` with `psql` stopping on error:

~~~bash
docker compose -p restore-lab exec -T db \
  psql -v ON_ERROR_STOP=1 -U app -d appdb \
  -f /tmp/002_expand.sql
~~~

Expected output includes **`BEGIN`**, **`ALTER TABLE`**, **`UPDATE 2`**, and **`COMMIT`** (exact order depends on `psql`). If the migration errors before `COMMIT` inside the transaction, PostgreSQL rolls back all changes in that transaction when aborted. **Do not assume this holds for every migration tool or non-transactional operation**.

Verify schema and data right after migration:

~~~bash
docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='accounts' ORDER BY ordinal_position;"

docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT id || '|' || email || '|' || display_name FROM public.accounts ORDER BY id;"
~~~

Expected:

~~~text
id
email
display_name

1|alice@example.test|alice
2|bob@example.test|bob
~~~

The blank line above merely separates outputs from two distinct commands. **The DB schema is now `v2`, even though the app image is still `v1`.** Because the migration only added a nullable column and kept **`id,email`**, `app v1` still reads cleanly. That is the **expand** phase preserving a rollback path.

### 20. Switch Application Image to `v2`

Open **`.env`** and change only:

~~~dotenv
APP_IMAGE=rollback-lab-app:v2
LAB_DB_PASSWORD=local-lab-only-not-secret
~~~

Verify Compose selected image `v2`:

~~~bash
docker compose -p restore-lab config --images
~~~

Once DB has schema `v2` and is healthy, recreate only `app`:

~~~bash
docker compose -p restore-lab up -d \
  --no-deps --force-recreate app

docker compose -p restore-lab ps -a
docker compose -p restore-lab logs --tail=80 app
~~~

**`--no-deps`** is intentional: DB is already running and migrated. **`--force-recreate`** ensures the `app` container is rebuilt using the effective model's image/config. In real deployments, assess downtime/cutover, readiness, and avoid unplanned recreation across multiple replicas.

Verify:

~~~bash
curl -i http://127.0.0.1:8088/health
curl -fsS http://127.0.0.1:8088/accounts
~~~

Sample response:

~~~json
{
  "app_version": "v2",
  "accounts": [
    {
      "id": 1,
      "email": "alice@example.test",
      "display_name": "alice"
    },
    {
      "id": 2,
      "email": "bob@example.test",
      "display_name": "bob"
    }
  ]
}
~~~

This confirms image `v2` sees the `display_name` column after migration. **Do not treat a 200 status as proof all business logic works**; production needs read/write request checks, migration history checks, and error monitoring.

### 21. Create a Post-Backup Transaction

On image `v2`, send a `POST` creating a new account:

~~~bash
curl -i -X POST http://127.0.0.1:8088/accounts \
  -H "Content-Type: application/json" \
  -d '{"email":"charlie@example.test","display_name":"Charlie"}'
~~~

Expect HTTP **`201 Created`** and body containing **`id=3`**, **`app_version=v2`** on a clean source DB.

Verify again:

~~~bash
curl -fsS http://127.0.0.1:8088/accounts

docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM public.accounts;"
~~~

Expected count:

~~~text
3
~~~

**This transaction was written after the `pre_v2.dump` backup.** It does not exist in the pre-migration snapshot. Never practice this against real data; in production, post-backup writes can include orders, payments, or customer updates that must be kept.

### 22. Roll Image Back to `v1` Without Restoring the Database

Suppose `v2` exhibits an application bug, yet the migration only added a column **without breaking `v1`'s DB interface**. In the lab, update **`.env`**:

~~~dotenv
APP_IMAGE=rollback-lab-app:v1
LAB_DB_PASSWORD=local-lab-only-not-secret
~~~

Verify the image reference and recreate `app`:

~~~bash
docker compose -p restore-lab config --images

docker compose -p restore-lab up -d \
  --no-deps --force-recreate app

docker compose -p restore-lab ps -a
~~~

Test endpoints:

~~~bash
curl -i http://127.0.0.1:8088/health
curl -fsS http://127.0.0.1:8088/accounts
~~~

Example response after rollback:

~~~json
{
  "app_version": "v1",
  "accounts": [
    {"id": 1, "email": "alice@example.test"},
    {"id": 2, "email": "bob@example.test"},
    {"id": 3, "email": "charlie@example.test"}
  ]
}
~~~

**Core proof:** The API image is back on `v1`, yet **Charlie's record from `v2` remains in the DB**. The **`display_name`** column also remains, even though `app v1` omits it from the JSON response.

Inspect schema and count on source DB:

~~~bash
docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM public.accounts;"

docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='accounts' ORDER BY ordinal_position;"
~~~

Expected:

~~~text
3

id
email
display_name
~~~

These two commands output separately; the blank line separates their results. There was no **`pg_restore`**, no down migration, and no volume deletion. That is why **image rollback is safer than restoring an old backup whenever new data is valid**, provided the app and schema are genuinely compatible.

### 23. Record Differences Before Restoring

At this moment, two distinct things exist:

| Artifact | App Image | Schema | Account Count | Has `charlie@example.test`? |
|---|---|---|---|---|
| **Live source DB** | app `v1` (after image rollback) | **`v2` additive** | **3** | **Yes** |
| **Backup `pre_v2.dump`** | Contains no app image | **`v1`** | **2** | **No** |

**A `.dump` backup holds only DB state**, not container images, Compose YAML, registry credentials, or app release metadata. Recovering an entire system requires tracking both **image artifacts** and **database backups/recovery** in the same release record.

Next we restore the backup into a **different database** without overwriting source DB. This lets us inspect the archive and clearly see the difference without destroying post-backup writes.

### 24. Start the Recovery Database on a Separate Volume

Specify profile **`recovery`** and target service **`restore_db`** explicitly:

~~~bash
docker compose -p restore-lab --profile recovery \
  up -d restore_db

docker compose -p restore-lab --profile recovery \
  ps -a
~~~

**`restore_db`** uses named volume **`restore_data`**, completely distinct from **`source_data`**. On initial startup when `restore_data` is empty, PostgreSQL init creates role **`app`** and database **`appdb`**, yet **does not run `001_accounts.sql`** because `restore_db` omits the `init` bind mount.

Verify the recovery database is running and does not yet have table `accounts`:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_name='accounts';"
~~~

Expected pre-restore result:

~~~text
0
~~~

**If the table already exists from an earlier run**, `restore_data` is no longer fresh. Stop to inspect resources—never delete volumes reflexively. In a new recovery drill, use a separate project or prepare a purposefully empty target.

### 25. Copy the Backup to the Restore Target and Inspect the Archive

Copy the backup file **from host into `restore_db`**, never touching `source_data`:

~~~bash
docker compose -p restore-lab --profile recovery \
  cp ./backups/pre_v2.dump restore_db:/tmp/pre_v2.dump
~~~

Verify the custom-format archive TOC is listable:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  pg_restore --list /tmp/pre_v2.dump
~~~

If **`pg_restore --list`** reports an invalid file or unsupported version, **do not continue** restoring. Check PostgreSQL client/server versions, artifact checksum, **`-Fc`** format, and copy path. An archive may list its TOC yet still hold corrupt/incomplete data, so restore and verify afterward.

### 26. Restore into the Isolated Database—Never into Source DB

**Only on the lab's `restore_db`** confirmed as the recovery target, run:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  pg_restore \
    -U app \
    -d appdb \
    --no-owner \
    --no-acl \
    --clean \
    --if-exists \
    --single-transaction \
    --exit-on-error \
    /tmp/pre_v2.dump
~~~

Meaning of the flags:

| Flag | Meaning |
|---|---|
| **`-U app -d appdb`** | Connects to target database, here `appdb` on **`restore_db`** |
| **`--no-owner`** | Skips restoring object ownership from the source host |
| **`--no-acl`** | Skips applying `GRANT`/`REVOKE` statements from the archive |
| **`--clean --if-exists`** | Drops dumped objects if they already exist—**destructive** |
| **`--single-transaction`** | Executes restore inside a single transaction when supported |
| **`--exit-on-error`** | Halts on SQL errors rather than ignoring and continuing |
| **`/tmp/pre_v2.dump`** | Pre-migration archive copied into `restore_db` |

**Critical warning:** **`--clean/--if-exists`** can drop existing objects in the target database; run it only when certain target is **isolated `restore_db`**, not source `db`, and any data currently on target is approved for replacement. **Never copy this command onto a production database** just because someone wants to revert an image.

**`--single-transaction`** prevents partial object restores from committing half-done in compatible scenarios, yet it does not replace checksums, backup consistency, permissions, or application verification. Real systems may require handling extensions, roles, tablespaces, replication, sequences, ownership, and version compatibility.

### 27. Verify Restored Schema `v1` and Data `v1`

On **`restore_db`**, check the row count:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM public.accounts;"
~~~

Expected:

~~~text
2
~~~

Inspect schema:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  psql -U app -d appdb -Atc \
  "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='accounts' ORDER BY ordinal_position;"
~~~

Expected:

~~~text
id
email
~~~

Verify records by key:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  psql -U app -d appdb -Atc \
  "SELECT id || '|' || email FROM public.accounts ORDER BY id;"
~~~

Expected:

~~~text
1|alice@example.test
2|bob@example.test
~~~

**Neither `charlie@example.test` nor `display_name` is present** because the backup was taken while the database was still on schema `v1` with 2 records. That is the difference between **snapshot restore** and **image rollback**: restore returns **database state** to pre-migration; image rollback only swaps the API container.

Do not stop at `count = 2`. In production, reconcile multiple business invariants: monetary totals, order counts, foreign keys, sequences, migration history tables, schema objects, indexes, constraints, permissions, and records updated before/after the backup.

### 28. Run a Separate `v1` API Against the Restored Database

Only after **`pg_restore`** succeeds, start `recovery_app`:

~~~bash
docker compose -p restore-lab --profile recovery \
  up -d recovery_app

docker compose -p restore-lab --profile recovery \
  ps -a
~~~

`recovery_app` is pinned to **image `rollback-lab-app:v1`**, connects to **`DB_HOST=restore_db`**, and publishes only host loopback **`127.0.0.1:8089`**. It never touches the source database.

Verify:

~~~bash
curl -i http://127.0.0.1:8089/health
curl -fsS http://127.0.0.1:8089/accounts
~~~

Expected:

~~~json
{
  "app_version": "v1",
  "accounts": [
    {"id": 1, "email": "alice@example.test"},
    {"id": 2, "email": "bob@example.test"}
  ]
}
~~~

This is an **actual restore drill**: the archive loaded into a separate DB and `app v1` read the schema and data as expected. Having `api` on port 8088 and `recovery_app` on 8089 lets you compare both states side by side in the lab.

### 29. Side-by-Side Comparison of Both Strategies

While both source DB and recovery DB are running:

~~~bash
curl -fsS http://127.0.0.1:8088/accounts
curl -fsS http://127.0.0.1:8089/accounts
~~~

| Check | **Image Rollback** on Source DB | **Restore Pre-Migration Backup** on `restore_db` |
|---|---|---|
| App image | **`v1`** | **`v1`** |
| Data source | **`source_data`** | **`restore_data`** |
| Database schema | **`v2` additive**, has `display_name` | **`v1`**, lacks `display_name` |
| Record count | **3** | **2** |
| `charlie@example.test` | **Present** | **Absent** |
| Post-backup writes | **Preserved** | **Absent from snapshot** |
| Data loss from demo action | None, provided app didn't write bad data and rollback is compatible | Only target `restore_db` reverted to snapshot; source DB untouched |
| Suitability as production rollback | Depends on compatibility with DB `v2` | Requires cutover/recovery workflow and accepting RPO |

**Empirical conclusion:** The exact same `v1` API image **yields different data states across two databases**. You cannot declare success solely from `app_version=v1`; inspect schemas, rows, and business invariants.

### 30. Why Not Restore Directly into the Live Database?

Running a restore with **`--clean`** on source `appdb` drops/overwrites existing schemas and data. Recent transactions after the backup risk vanishing from the restored state. Meanwhile, running app processes may continue writing, holding open transactions, or maintaining connections against a shifting DB, causing conflicts, errors, and corrupted state.

Production workflows typically require:

1. **Approved recovery plan** specifying RPO/RTO and acceptable data loss.
2. **Intentional write freeze:** maintenance mode, stopping producers, draining queues/requests, and cutting off write paths per topology.
3. **Current recovery point capture** before any destructive restore, if still feasible.
4. **Restore to an isolated instance/volume** to validate artifacts, schema/data, and app compatibility.
5. **Handle transactions between backup and incident:** WAL/PITR replay, business-rule merging, or approved data loss.
6. **Plan traffic cutover** to the restored DB, update credentials/DNS/configs, and verify.
7. **Post-recovery monitoring** and retaining investigative evidence and pre-fix backups.
8. **Log timestamps, actors, artifacts, checksums, metrics, and decisions** in the incident log.

No single **`docker compose down`** or **`pg_restore`** command replaces this workflow. Infrastructure failures may still require failover/HA beyond single-host Compose.

### 31. Breaking Migrations: Why Image Rollback Can Fail

An example **for analysis only—never run on the lab or production database**:

~~~sql
-- Breaking compatibility example: DO NOT RUN.
ALTER TABLE public.accounts DROP COLUMN email;
~~~

If committed and API `v1` still runs `SELECT email`, `v1` fails even though the container lifecycle rollback succeeded. A migration that renames a column, reformats data, deletes legacy values, or alters constraints can break `v1` logic even if the column name survives.

Before choosing `v2` → `v1` rollback, ask:

- Can API `v1` read schema `v2` without querying removed columns/tables?
- Can API `v1` write rows satisfying new constraints?
- Does data just written by `v2` have semantics `v1` cannot understand?
- Can API `v1` serve clients already speaking the `v2` API?
- Are other background jobs, queue workers, cache keys, events, or replicas still running `v2`?
- Can the expanded schema remain in place temporarily to preserve safe rollback?
- If incompatible, is there a **`v2` hotfix / fix-forward** instead of restoring and losing data?

**Never blindly run down migrations** that discard data created by `v2`. A down migration looks syntactically symmetric (`ADD` then `DROP`) yet can **irreversibly destroy written information**.

### 32. SQL Transaction Rollback Differs from Backup Restore

A transaction can be aborted before commit:

~~~sql
BEGIN;
UPDATE public.accounts
SET email = 'temporary@example.test'
WHERE id = 1;

ROLLBACK;
~~~

This merely illustrates rollback syntax in one PostgreSQL session; **never run it on production DBs to experiment**. Because `ROLLBACK` ran before `COMMIT`, the update is discarded.

Once a transaction has **COMMIT**ted, running `ROLLBACK` in another transaction **does not undo the prior commit**. Your choices then are controlled SQL compensation/data repair, snapshot restore, or PITR depending on backups/logs; there is no such thing as “a Docker image undoing a transaction.”

**Migration tools can execute multiple statements/transactions**, some DDL or external side effects execute outside a single shared transaction, and engines other than PostgreSQL have different semantics. Inspect actual execution history—never infer behavior from migration filenames.

### 33. What Does PITR Require Beyond `pg_dump -Fc`?

**`pg_dump -Fc`** captures a logical snapshot of the database as of its snapshot point; restoring the archive rebuilds that state without applying subsequent transactions.

**PostgreSQL PITR** typically requires:

- A consistent **physical base backup**.
- **Continuous WAL archiving** from the required point onward, securely stored and protected.
- A recovery target workflow by timestamp or LSN.
- Version/compatibility across PostgreSQL server, tablespaces, replication, and backup sets.
- **Complete WAL segments**; missing a critical WAL segment can prevent recovering to the desired target.
- A test environment for restoring, checking consistency, and testing the app.
- Retention, encryption, access controls, and monitoring across the entire base backup + WAL chain.

**You cannot take the lab's `pre_v2.dump` and demand recovery to 09:19** without the corresponding artifacts and mechanisms. When low RPO is required, put PITR or appropriate DB replication/backup in place ahead of an incident—not after transaction logs are gone.

### 34. Gaps in Logical Backups

A PostgreSQL custom-format backup does not automatically hold everything required to recover the full system:

| Component | Included in Single-DB `pg_dump`? | What Else Is Needed? |
|---|---|---|
| Tables, rows, indexes, constraints in dumped DB | Usually yes, per scope and flags | Restore/test/permission compatibility |
| Cluster-wide PostgreSQL roles | Incomplete in single-DB `pg_dump` | Separate role/privilege management or `pg_dumpall --globals-only` |
| Other databases in the cluster | No | Separate backup or cluster-level plan |
| WAL for PITR | No | Base backup + WAL archive |
| Docker images and Compose YAML | No | Git, registry, release metadata |
| Service credentials/secrets | Not as an independent secret store | Secret manager + rotation |
| Uploaded files/object storage | No | Separate backup coordinated with DB |
| Queue messages, Redis state | No | Dedicated backup/replication design |
| External APIs and business events | No | Idempotency/replay/reconciliation |
| Actual recovery instructions | No | Runbooks, RTO/RPO, and restore drills |

In systems spanning databases, object storage, and queues, a single DB snapshot timestamp does not make every subsystem consistent. Design snapshot boundaries, event replay, and business consistency checks.

### 35. Reconciling Data Before and After Recovery

An evidence-backed restore drill should check multiple layers:

1. **Backup identity:** filename, SHA-256, originating host/DB, UTC timestamp, retention policy.
2. **Archive readability:** `pg_restore --list` and backup/restore logs.
3. **Schema:** tables, columns, indexes, constraints, sequences, extensions, and migration version.
4. **Row counts:** verify counts across key tables, not just one table.
5. **Business invariants:** transaction totals, unique constraints, foreign keys, order totals, cross-table reconciliation.
6. **Application compatibility:** run the matching `v1`/`v2` image for the restored schema.
7. **Security:** roles, grants, secrets, TLS, network isolation, access audits.
8. **Operational metrics:** actual restore time, disk usage, downtime, whether RPO/RTO passed.
9. **Post-recovery:** verify new writes succeed without error, plus queue/replay/replication if needed.
10. **Evidence:** archive smoke results, operator identity, and go/no-go decision.

In the lab, we used **`count=2`**, columns **`id,email`**, and `recovery_app v1` responses. In production, those three checks are tiny examples—not a substitute for a full data reconciliation plan.

### 36. Do Not Replace Schema/Data Verification with Healthchecks

In Compose, **`db`**'s healthcheck runs **`pg_isready`** plus querying `accounts`. **`restore_db`**'s healthcheck runs only **`pg_isready`** because `accounts` does not exist before restore.

Four distinct states:

| Check | Proves | Does Not Prove |
|---|---|---|
| DB container **`running`** | PostgreSQL process is alive | Queries succeed or schema matches |
| **`pg_isready`** | PostgreSQL accepts connections per probe | Business tables/columns exist or data is accurate |
| App **`/health`** query | App can query the schema required by its version | All data/transactions are uncorrupted |
| Restore drill + invariant checks | Backup restores and satisfies defined assertions | Every production edge case is safe |

**`depends_on: service_healthy`** orders startup; it **is not a migration manager**. Starting image `v2` before expanding the schema leaves `app` unhealthy; Compose will not run **`002_expand.sql`** just because `db` is healthy.

### 37. Managing Image Rollback Properly

Rolling back to `app v1` in the lab uses two **separate** actions:

1. Set **`APP_IMAGE=rollback-lab-app:v1`** back in `.env`.
2. Run **`docker compose up -d --no-deps --force-recreate app`** on the right project.

In production, replace local tags with **approved release digests**, for example (placeholder):

~~~text
registry.example.org/team/app@sha256:<actual-v1-digest>
~~~

After rollback, verify:

- Does the Compose model point to the expected `v1` image/digest?
- Was the container recreated, and what is its actual image ID?
- Do the app version endpoint and logs report `v1`?
- Does `app v1` read/write the `v2` DB cleanly?
- Are any workers, cron jobs, or queue consumers still running `v2`?
- Are schema versions and data invariants intact?
- Are traffic, error rates, latency, and new transactions healthy?

**Never just run `docker compose restart`** and declare rollback finished. Restarting neither updates the image reference nor changes the database schema.

### 38. When to Fix Forward Instead of Rolling Back?

**Fix forward** may be preferable when:

- The committed migration altered the schema in a way incompatible with `v1`.
- `app v2` has a specific bug with a fast fix, while `v2` data is valid and must be preserved.
- Clients or workers already depend on the `v2` format.
- Restoring a backup would drop high-value transactions, breaching RPO.
- A reviewed, tested, observable hotfix or follow-up migration can be shipped.
- A feature flag or compatibility layer can restore function without harming data.

**Fix forward is not inherently safer than rollback.** It still introduces a new change during an incident; weigh confidence, test coverage, blast radius, and recovery windows. If data is corrupted or ongoing writes worsen damage, isolate writers and follow an appropriate data repair/restore/PITR plan.

### 39. Preserving Evidence and Blocking Writes When a Real Restore Is Needed

Before modifying a live database:

1. Confirm who holds decision authority, RPO/RTO, and acceptable data loss.
2. Record timestamps and identify the fault (which migration, app release, or transactions).
3. Stop or isolate **writers** per business design: APIs, background jobs, workers, scheduled tasks, external importers.
4. Snapshot remaining current state if safe and feasible to preserve investigative/merge capabilities.
5. Test restoring the backup in a separate environment; never experiment on production PGDATA.
6. Identify data/transactions absent from the snapshot and how to replay or compensate them.
7. Design cutover/restore per the runbook only after formal approval.
8. Monitor post-recovery and reconcile state outside the DB (caches, queues, search indexes).
9. Retain logs/audits and backup/restore evidence per retention policy.

**Never reflexively run `docker compose down -v` to “reset the DB to defaults.”** Deleting volumes can destroy data, and init scripts re-running on an empty volume **never recover old data**.

### 40. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Verification / Action |
|---|---|---|
| `app v2` unhealthy while `v1` healthy | Schema `v1` lacks `display_name` | Query schema; run reviewed migration before starting `v2` |
| `app v1` fails after rollback | Migration dropped/renamed a column `v1` needs | Check schema compatibility; weigh fix-forward vs. restore |
| Reverted image yet DB still has `display_name` | Image rollback does not alter DB | Expected behavior; no need to drop column if compatible |
| Reverted image yet new record remains | Record lives in DB volume, not image | Expected behavior; do not restore old snapshot needlessly |
| Restoring `pre_v2.dump` lacks Charlie | Charlie was written after backup | Evaluate RPO and replay/PITR strategy |
| **`pg_restore --list`** fails | Corrupt archive, wrong file, or incompatible version | Check checksum, backup origin, PostgreSQL tool version |
| **`pg_restore`** fails with `already exists` | Target already has schema/data; clean/recreate policy mismatch | Verify target; clean only on approved restore targets |
| **`pg_restore`** fails with `permission denied` | App role lacks rights or ownership/ACL issue | Check DB roles, `--no-owner`/`--no-acl`, and policy |
| `restore_db` healthy yet `recovery_app` returns 503 | `appdb` lacks schema `v1` | Restore into exact target; check schema |
| Restore target already has accounts before starting | `restore_data` not clean | Stop, avoid overwriting, provision a fresh target |
| `app v1` still returns 2 accounts after `v2` POST | Wrong DB/project or uncommitted request | Check `.env`, `DB_HOST`, logs, and SQL count |
| DB init script did not re-run | PGDATA volume already existed | Expected behavior; migrations must not depend on init scripts |
| `v2` image still running after `.env` changed to `v1` | Container not recreated, wrong Compose project/context | `config --images`, `ps`/`inspect`, `up --force-recreate` |
| Source DB and `restore_db` unexpectedly share data | Reused external volume or targeted wrong service | Check volumes/mounts and project name before acting |
| Backup file is 0 bytes | Backup/copy failed or bad shell redirection | Check exit code, file size, binary archive, `pg_restore --list` |
| Green DB health yet wrong migration | `pg_isready` does not check schema | Query actual columns and migration history |
| PostgreSQL runs out of disk during restore | Image/data-root/`restore_data` full | `df`, `docker system df`, capacity/retention |
| Schema rollback script lost data | Non-reversible `DROP`/overwrite | Stop, assess backups/PITR and data loss |
| **`docker compose down`** preserved rows | Named volume remains | Expected behavior; data is not auto-deleted |
| **`down --volumes`** wiped data | Deleted project named volumes | Use only on verified disposable environments; never production |

A useful investigation order:

~~~text
1. Confirm Docker context, project name, and Compose file set.
2. Check actual APP_IMAGE and container image ID.
3. Read ps -a / logs for app and DB.
4. Query schema, migration history, DB version, and row counts.
5. Determine whether app v1/v2 is compatible with current schema.
6. Verify backup archive and test-restore on an isolated target.
7. Account for post-backup writes, RPO/RTO, and external data dependencies.
8. Select image rollback, fix forward, data repair, or restore/PITR.
9. Verify functionality, data, and record evidence.
~~~

### 41. Common Pitfalls to Avoid

**Pitfall A — “Image rollback equals migration rollback.”** No. Compose swaps containers/images; it never runs reverse SQL or restores volumes.

**Pitfall B — “Every app bug requires restoring the database.”** No. If the DB is healthy and schema-compatible with `v1`, restoring an older backup needlessly discards newer transactions.

**Pitfall C — “Down migrations can always undo changes.”** No. Reversing schema with SQL can delete data in new columns/tables; data transforms are not always reversible.

**Pitfall D — “The volume survived, so we have a backup.”** No. A single-host volume can still be deleted, corrupted, or lost in a disk failure.

**Pitfall E — “`pg_dump -Fc` gives PITR to any timestamp.”** No. A logical dump is a point-in-time snapshot, not a continuous physical base backup + WAL chain.

**Pitfall F — “`pg_isready` healthy means the schema is right.”** No. Metadata, schemas, and application checks must also be verified.

**Pitfall G — “We have a backup file, so restore is guaranteed to work.”** No. The archive could be corrupt, missing roles, version-incompatible, missing external state, or inconsistent with other systems.

**Pitfall H — “Since image `v1` works, the `v2` migration can be dropped.”** No. Other `v2` apps/workers may still rely on new schemas/data, and a `DROP` destroys data.

**Pitfall I — “Restoring the DB fixes the app version.”** No. Images and databases follow separate release lifecycles.

**Pitfall J — “A different Docker project name is enough to isolate production restores.”** No. Host context, external volumes, bind mounts, port conflicts, and daemon permissions still require verification.

### 42. Applied Exercises

**Exercise 1 — Classifying State.** Give three examples of image/container state and three examples of database/volume state. Why does changing an image tag not alter database records?

**Exercise 2 — Schema Compatibility.** API `v1` runs `SELECT id,email`. Migration `v2` only runs `ADD display_name` nullable. Can you roll back to `v1` after deploying `v2`? What non-schema conditions still need checking?

**Exercise 3 — Breaking Migration.** If migration `v2` ran `DROP email`, what happens on an image rollback to `v1`? Compare fix-forward and restore.

**Exercise 4 — Baseline.** Before the lab migration, how many rows and columns exist? Write commands to inspect count and `information_schema`.

**Exercise 5 — Backup Artifact.** Why is writing **`pg_dump -Fc -f`** inside the DB container and **`docker compose cp`** to the host safer than streaming binary output directly through certain shell redirections?

**Exercise 6 — Restore Drill.** Why must you restore into **`restore_db`** on **`restore_data`** instead of running `pg_restore --clean` against the source DB just to test the backup?

**Exercise 7 — Comparing Both Strategies.** After `v2` created Charlie and you rolled back to image `v1`, how many rows are in source DB? After restoring `pre_v2.dump`, how many rows are in the secondary DB? Explain.

**Exercise 8 — RPO.** Backup at 09:00, writes at 09:20, restore of 09:00 backup. Which data can be lost? How does RPO relate?

**Exercise 9 — PITR.** Does custom-format `pg_dump` support recovering to 09:19? What artifacts and configuration does PostgreSQL PITR require?

**Exercise 10 — Transactions.** Distinguish SQL `ROLLBACK` before `COMMIT` from restoring a backup after a migration has committed.

**Exercise 11 — Docker CLI.** An operator updates `APP_IMAGE` yet only runs `docker compose restart`. Why can the container keep running the old image? How do you inspect `Config.Image` and Image ID?

**Exercise 12 — Healthchecks.** Why is `pg_isready` insufficient to prove a migration finished? Describe a suitable readiness probe for API `v2`.

**Exercise 13 — Init Scripts.** Why don't files in `/docker-entrypoint-initdb.d` re-run when restarting the DB container with an existing volume? What mechanism do migrations need instead?

**Exercise 14 — Data Repair.** A migration wrote incorrect `display_name` values into 2,000 rows while thousands of newer writes are valid. Why might restoring a pre-migration snapshot be worse than a controlled data repair?

**Exercise 15 — Writers.** Before a production restore, how must APIs, background workers, queue consumers, and scheduled jobs be handled so they stop writing to a DB mid-recovery?

**Exercise 16 — Secret Handling.** The demo password sits in `.env` and Compose `environment`. Why is this unsuitable for production? Outline secret managers and log redaction.

**Exercise 17 — RTO/RPO.** If a restore drill takes 25 minutes while required RTO is under 10 minutes, what architecture, backup, or operational changes must be reviewed?

**Exercise 18 — Backup Completeness.** Does a single-database `pg_dump` capture object storage files, Redis caches, cluster-wide roles, and Docker images? What extra plans are needed?

**Exercise 19 — Ownership.** When restoring an archive holding owners/ACLs from another environment, why does the lab pass `--no-owner --no-acl`? Which permissions must be re-established in a controlled way?

**Exercise 20 — Go/No-Go.** Image `v2` is buggy, the schema already broke `v1`, and the pre-migration backup is 3 hours old. Build a decision table comparing fix-forward, maintenance/data repair, PITR, and full restore, stating decision criteria and data loss impacts.

### 43. End-of-Lesson Checklist

- [ ] I distinguish image rollback, container recreate, migration rollback, restore, and PITR.
- [ ] I know Compose does not reverse committed migrations automatically.
- [ ] I know **`docker compose restart`** does not swap images or configs.
- [ ] I verify app/schema/data compatibility before rolling back.
- [ ] I understand additive migrations preserve a `v1` rollback path.
- [ ] I know `DROP`/`RENAME`/data transforms can break rollback.
- [ ] I understand RPO/RTO and the impact of post-backup writes.
- [ ] I know `pg_dump -Fc` is a logical snapshot, not PITR.
- [ ] I know PostgreSQL PITR requires base backups and continuous WAL archiving.
- [ ] I verified the right host/context/project/file set before touching the DB.
- [ ] I do not confuse named volume persistence with backups.
- [ ] I created a pre-migration backup as a binary archive.
- [ ] I know how to validate archives and record checksums/metadata.
- [ ] I ran an additive migration inside a controlled transaction.
- [ ] I verified schema `v2` and app image `v2`.
- [ ] I inserted a new row post-backup and recognize it as writes at risk.
- [ ] I rolled back to image `v1` and confirmed the new row remained in source DB.
- [ ] I restored the backup onto an independent `restore_db`/`restore_data`.
- [ ] I verified restored schema `v1` and the two original records.
- [ ] I ran `recovery_app v1` against the restored DB and checked endpoints.
- [ ] I know why not to run `pg_restore --clean` on source DB just to test a backup.
- [ ] I do not use `docker compose down -v` to roll back schemas or data.
- [ ] I have a plan for writer freezes, data reconciliation, and cutover for real restores.
- [ ] I distinguish fixing forward from rollback/restore and know no single default fits every incident.
- [ ] I record release image digests alongside backup metadata and DB migration versions.
- [ ] I understand risks around backups, roles, secrets, files, queues, and monitoring outside the database.

### 44. Ending the Lab Without Deleting Source Data

After finishing both source and restore parts, pass the same project name:

~~~bash
docker compose -p restore-lab --profile recovery down
~~~

Default **`down`** removes containers and the project network while **preserving named volumes `source_data` and `restore_data`**. Restarting the same project later retains schemas/records from earlier runs—that is normal persistence behavior.

**Do not add `--volumes` or `-v` in this lesson** to avoid building a habit of wiping data when simply stopping containers. If test volumes holding no needed data must be removed later, confirm the exact project, volumes, and backups first and run an explicit deletion—never against production.

**`./backups/pre_v2.dump`** sits outside containers, so **`down`** leaves it intact. However, a copy on the same host is not a safe strategy against host failure; in real systems, archives belong in independent, encrypted, access-controlled storage with periodic restore drills.

### 45. Summary

The practical scenario demonstrated two distinct outcomes:

- **API image rollback `v2` → `v1`** after an additive migration: the API returned to older code while PostgreSQL **kept schema `v2` and Charlie's post-backup record**.
- **Restoring `pre_v2.dump`** into a separate database: the database reverted to **schema `v1` with 2 records**, lacking `display_name` and Charlie. API `v1` worked against the restored DB, yet that represents **an older database state**.

Therefore, you cannot pick a recovery strategy merely by asking “can we roll the image back to `v1`?” You must ask **whether the schema is compatible, whether new data is valid, what timestamp the backup reflects, what RPO/RTO apply, whether PITR exists, and whether restore has been tested**.

**Expected outcome:** You can make evidence-based decisions among **image rollback**, **fix-forward**, **data repair**, and **database restore/PITR** after migrations—grounded in actual data state and compatibility—instead of deleting volumes or swapping images without evaluating consequences.
