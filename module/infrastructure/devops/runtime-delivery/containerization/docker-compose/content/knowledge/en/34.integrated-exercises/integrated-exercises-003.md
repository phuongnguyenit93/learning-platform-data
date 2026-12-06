# Setting Up Healthchecks with One-Off Migrations Before the Application Starts

A very common mistake when standing up a Docker Compose stack is allowing the API to start faster than the database. The API tries to connect to PostgreSQL as soon as the database container enters `running` state, while PostgreSQL is still initializing its cluster or not yet accepting connections. Another subtler mistake: PostgreSQL is ready, yet the tables the API needs have not been created. Teams add `depends_on: [db]`, see fewer errors in logs, and assume the problem is solved. In reality, **container running**, **database ready**, **schema migrated successfully**, and **API serving business traffic** are **four distinct states**.

Docker Compose lets you express this dependency chain accurately using conditions:

- `service_healthy`: wait for a service with a healthcheck to report **healthy**.
- `service_completed_successfully`: wait for a job-style service to **exit with code 0**.
- The API's own healthcheck: verify minimal business readiness once the application starts.

In this integrated exercise, you will build a **PostgreSQL + one-off migrator + Python API + smoke test** stack using named volumes, Docker networks, environment variables, and data verification. The migration runs via `psql` inside **a single transaction**, with a version-tracking table and an advisory lock to prevent two jobs from racing to modify the schema. The API will **not** be started as a ready dependency target until the initial migration succeeds. When the migration fails, we will observe Compose refusing to satisfy the API's dependency instead of letting the app run against a missing schema.

> **Scope:** this is a local/CI lab on a single Docker Engine, using dummy passwords declared directly in Compose so you can copy and run the examples immediately. **Do not use these passwords or hardcoded credential patterns in production.** The final sections show how to transition to secret managers / Compose secrets, immutable artifacts, dedicated migrations, and rollback/backups. There is no claim that Compose guarantees "exactly-once" migrations across every deployment or host.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Diagram the dependency chain `db → migrate → api → smoke` and explain the **condition** on each edge.
2. Distinguish `service_started`, `service_healthy`, `service_completed_successfully`, and the limits of short-form `depends_on`.
3. Write a PostgreSQL healthcheck with `pg_isready` and explain why it **does not prove application tables exist**.
4. Implement migrations as a **one-off service**: exiting 0 on success and non-zero on SQL errors.
5. Use `psql -v ON_ERROR_STOP=1 --single-transaction` to avoid mistaking a failed SQL migration for a successful one.
6. Understand the roles of the **`schema_migrations` table**, idempotency, transactions, and **advisory locks** when multiple operators or pipelines run concurrently.
7. Configure the API with two dependencies: DB healthy and migration completed successfully.
8. Build an API healthcheck verifying **the minimum expected schema version**, not merely listening on a TCP port.
9. Practice fail-fast behavior: if migration fails, the API is blocked by the dependency gate on a fresh startup.
10. Verify PostgreSQL data persists across `down`/`up` and re-running migrations does not reset counters.
11. Explain why editing a SQL file does not automatically force Compose to rerun an already-completed job.
12. Design runbooks for deployment, monitoring, secret handling, backups, migration rollbacks, and integration testing.

**Requirements:** Docker Engine or Docker Desktop using Linux containers; Docker Compose V2 plugin supporting long-form `depends_on` with `service_completed_successfully`. Ability to pull `postgres:16-alpine`, `python:3.12-slim`, and `python:3.12-alpine`, and build Python images with pip. Use a fresh lab directory and **never run on production volumes or databases**.

## 2. The Right Dependency Chain: Process Running Is Not Business Readiness

```mermaid
flowchart TD
  DB[("PostgreSQL<br/>db")] -->|"service_healthy"| MIG["Migration job<br/>migrate: exit 0"]
  MIG -->|"service_completed_successfully"| API["Python API<br/>api: /healthz"]
  DB -->|"service_healthy"| API
  API -->|"service_healthy"| TEST["Smoke test<br/>one-off"]
```

In the lab:

- **DB** runs continuously, storing data in a **named volume**. Its healthcheck uses `pg_isready` to determine if the PostgreSQL server accepts connections.
- **Migrator** uses the PostgreSQL client image, waits for DB healthy, and invokes `psql` with the SQL file. If SQL and checks succeed, the job exits **0**. If SQL fails, it must exit **non-zero**.
- **API** is only created by Compose once DB is healthy and the migrator has **completed successfully**. Once running, `/healthz` queries the tables and recorded migration version.
- **Smoke test** is a one-off container under profile `test` that waits for API healthy and sends HTTP GET/POST requests to verify database transactions end to end.

### 2.1. Three `depends_on` Conditions

| Condition | Meaning During Compose Startup/Coordination | What It Does NOT Guarantee |
| --- | --- | --- |
| `service_started` | Dependency was started per Compose rules | App inside is ready or DB connections succeed |
| `service_healthy` | Dependency defines a healthcheck and reported healthy | All business logic/SQL/schemas are valid; dependency stays healthy forever |
| `service_completed_successfully` | Job-style dependency exited with **exit code 0** | Job runs once in a lifetime, exactly-once side effects, or no migrations needed in future releases |

Short syntax:

```yaml
depends_on:
  - db
```

defines startup ordering/scope relationships, but **does not wait for the DB to answer application queries**. With migrations, waiting for DB `started` is insufficient; waiting only for DB `healthy` is also insufficient for the API to use the schema.

### 2.2. Startup Order Must Rely on Distinct States

```text
db container created/started
  -> PostgreSQL init/checkpoint/recovery
  -> db HEALTHY (pg_isready)
  -> migrate container starts
  -> migration transaction COMMIT
  -> migrate exits 0
  -> api container starts
  -> app checks schema_migrations + counters
  -> api HEALTHY
  -> smoke container runs GET/POST and exits 0
```

A `migrate` container showing **`exited (0)`** is not a failure: it is the expected success state of a job. Conversely, an API repeatedly restarting because tables do not exist indicates an improper dependency contract or a failed migration.

## 3. Healthchecks: Probe the Right Layer, Do Not Turn Them into Migrations

### 3.1. PostgreSQL Healthcheck Should Be Simple and Fast

Example:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: lab-only-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB -h 127.0.0.1"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s
```

Explanation:

- `pg_isready` is bundled in the PostgreSQL image and reports whether the server accepts connections.
- `CMD-SHELL` runs the string in the container's shell so `$$POSTGRES_USER` and `$$POSTGRES_DB` are expanded **inside the container**.
- Write `$$` in Compose YAML to pass a literal `$` to the container shell; writing `$POSTGRES_USER` causes Compose to interpolate from the host first.
- `interval`/`timeout`/`retries`/`start_period` accommodate startup time; never use a slow or state-mutating probe command.
- Periodic probes should stay lightweight, time-bounded, and read-only.

**Important limitation:** `pg_isready` does not prove application credentials are valid, does not prove migrations created the `counters` table, and does not replace backups or monitoring. It checks **one layer of health**, not business validity.

### 3.2. Never Run DDL in a Healthcheck

Anti-pattern:

```yaml
# DO NOT DO THIS
healthcheck:
  test: ["CMD-SHELL", "psql -c 'CREATE TABLE IF NOT EXISTS ...'"]
```

Healthchecks run repeatedly. Putting DDL or schema changes here can cause locks, unexpected mutations, races across replicas, and masked migration errors. Use a **dedicated migration job** with clear exit codes and logs.

### 3.3. The API Healthcheck Must Enforce Minimal Business Criteria

An API returning 200 on `/` solely because its HTTP server listens on a port may still fail to reach the DB. In this lab, `/healthz` connects to the database and checks:

1. Row `schema_migrations.version = '001_init'` exists.
2. Table `counters` exists and contains row `name = 'visits'`.
3. The query completes without error.

When the DB is unavailable or the schema is unmigrated, the endpoint returns **503**. The container healthcheck calls this endpoint to drive `healthy/unhealthy` state for the lab.

In production, separate `/livez` (process alive) from `/readyz` (eligible for traffic), and avoid overly heavy readiness probes that overload CPU or the DB. Docker Engine **does not automatically restart a container solely because its healthcheck turns `unhealthy`**: restart policies mainly react to process/container exit. Self-healing on dependency outages requires retries, monitoring, and appropriate orchestration.

## 4. "One-Off Migration" Does Not Mean "Exactly Once Forever"

A **one-off migration job** is a container that performs a finite task and exits, unlike long-running API/DB services. However, Compose does not maintain a global ledger proving SQL `001_init` "ran once forever" across all hosts and databases.

### 4.1. Cases Where a Migration Can Be Re-Invoked

- An operator runs `docker compose run --rm migrate`.
- CI retries after a timeout or transient network failure.
- Someone runs `docker compose up --force-recreate migrate`.
- Changing the project name causes Compose to provision a fresh database volume.
- Multiple Compose projects point to **one external database**.
- A new deployment changes the migrator's command/image or Compose recreates the container.
- A database is restored from an older backup and a release is redeployed.

Therefore **database-layer idempotency** is mandatory—do not rely solely on the `migrate` container name.

### 4.2. Three Additional Safeguards

| Safeguard | Purpose | Limitation |
| --- | --- | --- |
| Migration version ledger | Records applied versions | Must be recorded **in the same transaction** as transactional DDL |
| SQL transaction | All-or-nothing commit/rollback within supported scope | Some DDL/operations cannot run inside a transaction; external side effects do not auto-rollback |
| Advisory lock | Prevents two migrators from racing on the same database per lock key convention | Effective only if **all relevant migrators use the same lock** and scope |

**Exactly-once business side effects** across external APIs, email, object storage, or queues cannot be guaranteed by PostgreSQL transactions + Compose alone. Those require deduplication, transactional outbox, idempotency keys, or suitable distributed protocols.

### 4.3. A Migration Is a Versioned Change

A better workflow than ad-hoc `CREATE TABLE IF NOT EXISTS` statements is:

1. Create `schema_migrations` to track each version.
2. Check the version inside a locked transaction.
3. If the version already exists, **skip** re-applying it.
4. If absent, execute the DDL and initial seed data.
5. Insert the version **after changes succeed**, inside the same transaction.
6. Exit non-zero on SQL errors; never swallow errors and let the API start.

Note: `CREATE TABLE IF NOT EXISTS` does not verify that an existing table has the **right shape**. A table with wrong columns/constraints can exist and only emit a warning. For critical migrations, use dedicated frameworks, precondition checks, and immutable versioned migration artifacts.

## 5. Complete Lab Structure

Create a dedicated directory:

```text
compose-health-migration-lab/
├── compose.yaml
├── compose.fail.yaml            # created only in the intentional failure section
├── migrations/
│   └── 001_init.sql
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
└── tests/
    └── smoke.py
```

In this lab, the project name is fixed to `compose-health-migration-lab`. PostgreSQL uses a project named volume, **not storing PGDATA in the source tree**, and does not publish port 5432 to the host.

Create subdirectories in a POSIX shell:

```bash
mkdir -p compose-health-migration-lab/{migrations,api,tests}
cd compose-health-migration-lab
```

On Windows PowerShell without Bash:

```powershell
New-Item -ItemType Directory -Force compose-health-migration-lab/migrations
New-Item -ItemType Directory -Force compose-health-migration-lab/api
New-Item -ItemType Directory -Force compose-health-migration-lab/tests
Set-Location compose-health-migration-lab
```

Create the files shown in Sections 6–9. Use the code blocks verbatim; when saving files, do not copy language labels like `yaml` or `python`.

## 6. File `migrations/001_init.sql`: Locked, Transactional, Versioned SQL

Create `migrations/001_init.sql`:

```sql
-- Executed by psql --single-transaction -v ON_ERROR_STOP=1.
-- Everything below runs in a single PostgreSQL transaction.
-- Migrators sharing this lock key serialize execution.
SELECT pg_advisory_xact_lock(2400501);

-- Ledger of applied migration versions.
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Skip DDL/seed if this version is already recorded.
DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM schema_migrations WHERE version = '001_init'
    ) THEN
        CREATE TABLE counters (
            name TEXT PRIMARY KEY,
            value BIGINT NOT NULL DEFAULT 0 CHECK (value >= 0)
        );

        INSERT INTO counters (name, value)
        VALUES ('visits', 0);

        -- Record version only after table and seed succeed.
        INSERT INTO schema_migrations (version)
        VALUES ('001_init');
    END IF;
END
$migration$;
```

### 6.1. Correctness Analysis

- `pg_advisory_xact_lock(2400501)` acquires a **transaction-scoped** lock held until COMMIT/ROLLBACK. If two migrators use the same lock key on the same database, one waits for the other.
- `schema_migrations.version` is a primary key; duplicate versions cannot be inserted again.
- Inside `DO`, once `001_init` exists, the migration skips creating tables and seeding data.
- When the version is not recorded, `CREATE TABLE counters` executes. **Omitting `IF NOT EXISTS`** on the business table surfaces anomalous schema states instead of silently accepting a broken structure.
- `INSERT ... schema_migrations` runs **last**, still inside the transaction.
- `psql --single-transaction` in the migration service wraps the entire SQL file in one transaction. On SQL error, `ON_ERROR_STOP=1` makes `psql` exit non-zero and prevents committing.
- On crash before COMMIT, PostgreSQL rolls back uncommitted transactional changes so a subsequent run can retry cleanly.

**Limitations:** this is a sample PostgreSQL migration. Statements like `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block, and real-world migrations may require phased rollouts, frameworks, or separate procedures. Do not assume all DB engines share identical DDL transaction semantics.

### 6.2. Why Not Put Migrations in `/docker-entrypoint-initdb.d`?

The PostgreSQL image executes init scripts in `/docker-entrypoint-initdb.d/` only when the **data directory is empty and the cluster is initialized for the first time**. Once the named volume holds a cluster, editing files there **does not re-run them** on future deployments.

Application schema migration is a distinct lifecycle:

- Cluster initialization: handled by the PostgreSQL image on an empty data directory.
- Application migration: versioned schema evolution per **release**, applied conditionally to a database holding live data.
- Sample data seeding: belongs to an initial migration or a separate idempotent job.

Never delete a named volume just to force `initdb.d` to re-run: that is **data loss**, not schema upgrading.

## 7. `api/Dockerfile` and `requirements.txt`

Create `api/requirements.txt`:

```text
psycopg[binary]>=3.2,<4
```

This version range is convenient for a lab, **not reproducible enough for a production release**. In CI/production, lock exact dependency versions, check supply chain/CVEs, and build from approved artifacts.

Create `api/Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /srv

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt /srv/requirements.txt
RUN pip install --no-cache-dir -r /srv/requirements.txt

COPY app.py /srv/app.py

RUN useradd --uid 10001 --create-home appuser
USER 10001:10001

CMD ["python", "-u", "/srv/app.py"]
```

The API runs as non-root UID/GID without needing to run migrations or write to PGDATA. In production, pin the base image digest, use dependency lockfiles, and scan images; here Python 3.12 and psycopg keep the example readable.

## 8. `api/app.py`: API Verifying Schema and Handling Data

Create `api/app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


def connect_db():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=3,
    )


def ensure_migrated(conn):
    marker = conn.execute(
        "SELECT 1 FROM schema_migrations WHERE version = %s",
        ("001_init",),
    ).fetchone()

    if marker is None:
        raise RuntimeError("migration_version_missing")

    row = conn.execute(
        "SELECT value FROM counters WHERE name = %s",
        ("visits",),
    ).fetchone()

    if row is None:
        raise RuntimeError("counter_missing")

    return row[0]


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            if self.path == "/healthz":
                with connect_db() as conn:
                    ensure_migrated(conn)
                self.send_json(200, {"status": "ready"})
                return

            if self.path == "/visits":
                with connect_db() as conn:
                    count = ensure_migrated(conn)
                self.send_json(200, {"visits": count})
                return

            self.send_json(404, {"error": "not_found"})

        except Exception as error:
            # Log only error type; never print DB password/connection string.
            print("request_failed", type(error).__name__, flush=True)
            self.send_json(503, {"error": "dependency_unavailable"})

    def do_POST(self):
        if self.path != "/visits":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            with connect_db() as conn:
                ensure_migrated(conn)
                row = conn.execute(
                    "UPDATE counters SET value = value + 1 "
                    "WHERE name = %s RETURNING value",
                    ("visits",),
                ).fetchone()

            if row is None:
                self.send_json(503, {"error": "counter_missing"})
                return

            self.send_json(200, {"visits": row[0]})

        except Exception as error:
            print("request_failed", type(error).__name__, flush=True)
            self.send_json(503, {"error": "dependency_unavailable"})

    def log_message(self, fmt, *args):
        # Lab avoids printing query strings, secrets, or request headers.
        print("http_request_handled", flush=True)


if __name__ == "__main__":
    print("api_listening_on_8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### 8.1. What Do the Endpoints Mean?

| Endpoint | Method | Checked / Mutated |
| --- | --- | --- |
| `/healthz` | GET | Connects to DB, verifies `schema_migrations` and `counters`, returns 200/503 |
| `/visits` | GET | Reads counter value from PostgreSQL |
| `/visits` | POST | Increments counter via `UPDATE ... RETURNING` |
| Other | GET/POST | Returns 404 |

**GET does not mutate state.** Incrementing uses POST so healthchecks, crawlers, or load balancers do not create side effects on probes. `UPDATE value = value + 1` is executed atomically per row by PostgreSQL, avoiding read-modify-write lost updates outside the DB.

### 8.2. API Readiness Does Not Replace Error Handling

Even when the API passes readiness at startup, the DB can still go down later. `connect_db` uses a timeout and endpoints return 503 on dependency errors; real systems also need connection pooling, bounded retries/backoff, circuit breakers, HTTP timeouts, and monitoring.

This exercise omits authentication and rate limiting. Bind the host port strictly to loopback and never expose it as a public production API.

## 9. `tests/smoke.py`: End-to-End Business Flow Verification

Create `tests/smoke.py`:

```python
import json
from urllib.request import Request, urlopen

BASE = "http://api:8000"


def call(path, method="GET"):
    payload = b"" if method == "POST" else None
    request = Request(BASE + path, data=payload, method=method)
    with urlopen(request, timeout=5) as response:
        assert response.status == 200
        return json.load(response)


ready = call("/healthz")
assert ready["status"] == "ready", ready

before = call("/visits")["visits"]
after = call("/visits", method="POST")["visits"]
observed = call("/visits")["visits"]

assert after == before + 1, (before, after)
assert observed == after, (observed, after)

print("migration-health-smoke: PASS", flush=True)
```

The smoke test runs from a container on Docker network `edge`, calling service hostname `api` instead of a container IP. It verifies the API can read and write the DB after migration. The assertion `observed == after` assumes **no other concurrent writers** exist during the lab run; real multi-client workloads should assert appropriate invariants instead of assuming the counter stays static between reads.

## 10. `compose.yaml`: DB Healthy → Migrate Exit 0 → API Healthy

Create `compose.yaml` in the project root:

```yaml
name: compose-health-migration-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: lab-only-password
    volumes:
      - pg-data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB -h 127.0.0.1"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s
    restart: unless-stopped
    stop_grace_period: 30s

  migrate:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: appdb
      PGUSER: app
      PGCONNECT_TIMEOUT: "5"
      PGPASSWORD: lab-only-password
    volumes:
      - ./migrations:/migrations:ro
    networks:
      - backend
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        echo "migration: starting"
        psql -X \
          -v ON_ERROR_STOP=1 \
          --single-transaction \
          --file=/migrations/001_init.sql
        echo "migration: completed successfully"
    restart: "no"

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-health-migration-lab-api:local
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    environment:
      DB_HOST: db
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD: lab-only-password
    networks:
      - backend
      - edge
    ports:
      - "127.0.0.1:8097:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3).read()"
      interval: 5s
      timeout: 4s
      retries: 12
      start_period: 10s
    read_only: true
    tmpfs:
      - /tmp
    restart: unless-stopped
    stop_grace_period: 15s

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    depends_on:
      api:
        condition: service_healthy
    networks:
      - edge
    volumes:
      - ./tests/smoke.py:/tests/smoke.py:ro
    command: ["python", "/tests/smoke.py"]
    restart: "no"

networks:
  backend:
    internal: true
  edge:

volumes:
  pg-data:
```

### 10.1. Why Are Networks and Volumes Separated This Way?

- `db` and `migrate` belong only to `backend`, avoiding any need to publish port 5432 to the host.
- `api` sits on both `backend` (to reach the DB) and `edge` (for HTTP smoke tests).
- `smoke` sits only on `edge` and cannot connect directly to PostgreSQL over `backend`.
- `backend.internal: true` marks the network internal; it **does not create zero-trust security** or defend against privileged processes on the Docker daemon.
- `pg-data` is a named volume, preserving data across standard recreate and down-up cycles, but it **is not a backup**.
- `./migrations:/migrations:ro` lets the migrator **read SQL files without modifying host files through the mount**.
- `api.ports` binds `127.0.0.1:8097` on the host solely for the local lab. In CI with concurrent jobs on one host, use distinct ports/projects or internal networks only.
- `smoke` uses profile `test` so it does not run as a long-lived service during normal stack startup.

### 10.2. Why Doesn't `migrate` Use an Optional Profile?

A common mistake:

```yaml
# WRONG EXAMPLE FOR DEFAULT STARTUP FLOW
services:
  migrate:
    profiles: ["tools"]
  api:
    depends_on:
      migrate:
        condition: service_completed_successfully
```

If `api` is active in the default model while `migrate` is excluded because its profile is inactive, the dependency becomes invalid or behaves unexpectedly. In the lab, the migrator is a **mandatory dependency** for the API and therefore **has no profile**. The smoke test is optional and invoked explicitly.

### 10.3. Reading the Four Health and Lifecycle Contracts

| Service | Lifecycle Type | Success Signal | On Failure |
| --- | --- | --- | --- |
| `db` | Long-running | Healthcheck `pg_isready` → healthy | Migrator cannot start under healthy dependency |
| `migrate` | One-off job | `psql` exits 0 → container `exited (0)` | API fails `service_completed_successfully` gate |
| `api` | Long-running | `/healthz` DB/schema query → healthy | Smoke blocked/unrun; check logs and fix dependency |
| `smoke` | One-off test | GET/POST assertions pass → exit 0 | CI/test must fail and reject the release |

**Never set `restart: unless-stopped` on a migrator**. A migration job must terminate cleanly with an exit code; uncontrolled automatic restarts can loop broken SQL. Real releases can use dedicated migration frameworks with locking and controlled retry policies, always preserving idempotency and transparent error reporting.

## 11. Running the Lab: From Empty State to Healthy API

### 11.1. Preflight

From inside `compose-health-migration-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

`db`, `migrate`, and `api` should appear in the default model, while `smoke` activates via profile/test or direct targeting. The exact output of `config --services` can depend on profile options and plugin version. What matters is that the mandatory `migrate` dependency **is recognized by Compose**.

**If `service_completed_successfully` is rejected by an older plugin**, upgrade Compose V2 per organizational policy; do not remove the condition and pretend migrations are still guaranteed.

### 11.2. Starting with a Single Command

```bash
docker compose up -d --build api
```

Expected progression along the dependency graph:

1. Compose creates networks and `pg-data` in the lab project.
2. `db` starts and initializes the cluster on a fresh volume.
3. Compose waits for `db` to become healthy.
4. `migrate` executes SQL and exits 0.
5. Compose creates/starts `api` once migration succeeds.

Depending on your machine, building the API pulls the Python image and installs psycopg from PyPI, requiring Internet access. Never assume startup is complete merely because `up -d` returned; inspect statuses and run the smoke test.

```bash
docker compose ps -a
docker compose logs --tail=100 db migrate api
```

**Meaningful** status summary example:

```text
db       running (healthy)
migrate  exited (0)
api      running (healthy)
```

Actual `docker compose ps -a` formatting varies by plugin version; the API may briefly show `starting` before `healthy`. `migrate exited (0)` is the **correct** outcome, not a restart error.

### 11.3. Checking HTTP from the Host

```bash
curl -fsS http://127.0.0.1:8097/healthz
curl -fsS http://127.0.0.1:8097/visits
```

Expected:

```json
{"status": "ready"}
```

and (on a fresh volume, prior to any POST):

```json
{"visits": 0}
```

Increment the counter:

```bash
curl -fsS -X POST http://127.0.0.1:8097/visits
curl -fsS http://127.0.0.1:8097/visits
```

The counter increments to 1 after one POST. In PowerShell, use `curl.exe` instead of the `curl` alias to avoid different PowerShell behavior. If host port 8097 is occupied, change the host port in Compose (left side) or use an isolated test host—do not arbitrarily change container port 8000.

### 11.4. Verifying the Migration Ledger with SQL

No need to publish the DB to the host:

```bash
docker compose exec db psql -U app -d appdb \
  -c "SELECT version, applied_at FROM schema_migrations ORDER BY version;"

docker compose exec db psql -U app -d appdb \
  -c "SELECT name, value FROM counters ORDER BY name;"
```

Expect `schema_migrations` to have **one row** for `001_init` and `counters` to have the `visits` row. A job exiting 0 without writing the version marker **fails the goal of this exercise**; inspect the exit status, logs, and SQL.

### 11.5. Running the Profiled Smoke Service

```bash
docker compose run --rm smoke
```

Expected output:

```text
migration-health-smoke: PASS
```

Targeting `smoke` directly works without enabling profile `test` for the whole stack. Smoke waits for API healthy via its dependency, sends GET/POST, and exits. If smoke fails, **do not "fix" it by deleting the volume**—isolate whether the issue lies in DB, migration, API, network, or the test itself.

## 12. Testing Idempotency: Rerunning Migrations Without Resetting Data

### 12.1. Intentionally Rerunning the Migration Job

After the counter has incremented:

```bash
docker compose run --rm migrate
```

This creates **a new one-off container** for service `migrate`, waits for DB healthy per its dependency, and re-executes `001_init.sql`. Because `schema_migrations` already records `001_init` and the script is guarded, the job **skips schema/seed creation** and exits 0.

Verify:

```bash
docker compose exec db psql -U app -d appdb \
  -c "SELECT version, count(*) FROM schema_migrations GROUP BY version;"

docker compose exec db psql -U app -d appdb \
  -c "SELECT name, value FROM counters;"
```

Expect still **one** migration version row and the counter **not** reset to 0.

**Semantic warning:** running `docker compose run --rm migrate` does not mark the `migrate` service container managed by `docker compose up api` as **having completed successfully**. One-off `run` containers and service containers managed by `up` are distinct entities. The gate in `api.depends_on` tracks the Compose-managed service container; separate pipelines must check the **exit code of the `run` command itself**.

### 12.2. Testing `down`/`up` to Confirm Volume and Ledger Persistence

Check the counter first, then:

```bash
docker compose down
docker compose up -d --build api
docker compose run --rm smoke
```

Standard `down` without `-v` preserves named volume `pg-data`; on restart, the migrator may be recreated and run `001_init.sql`, see the ledger entry, and skip table/seed creation.

**The counter value does not reset.** Because smoke executes a POST, total visits increase across steps, so expect **data to persist and grow with your requests**, not stay at a static number.

**Never run `down -v` to "reset migrations" on data you intend to keep.** That deletes the database volume rather than upgrading the schema.

### 12.3. Rerunning Does Not Automatically Apply New Migration Versions

If you add `002_add_column.sql` to the directory, the current `migrate` service still invokes only:

```bash
psql ... --file=/migrations/001_init.sql
```

Thus `002_add_column.sql` **will not be applied automatically**. You must update your migration runner/framework to discover and execute pending versions and structure releases so application code only uses new schema after the corresponding migration succeeds.

Even if you edit a bind-mounted SQL file in place, **Compose does not necessarily detect content edits or recreate an exited job**. Changing a mounted file's contents is not equivalent to changing Compose service configuration. Design an **explicit migrate step per release** or use versioned immutable migration images for controlled updates.

## 13. Rehearsing a Failed Migration: Preventing Early App Startup

This section simulates a job exiting 42 in a **separate disposable lab project**, **without altering real SQL files** or touching the original project's data.

### 13.1. Create `compose.fail.yaml`

Create `compose.fail.yaml` beside `compose.yaml`:

```yaml
services:
  migrate:
    # Keep entrypoint /bin/sh -ec from the base file.
    # Replace command with an intentional failure.
    command:
      - "echo 'migration: simulated failure' >&2; exit 42"
```

Compose merge replaces `command` per its field semantics rather than appending to the base SQL command. **Use this overlay strictly for testing**; never include it in production configs.

### 13.2. Preflight the Overlay

```bash
docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  config --quiet
```

Use project name `migration-failure-demo` for an isolated named volume and database. **Never** run this against a project holding data you want to keep. Host port `8097` would only bind if the API started; since migration fails, the API will not satisfy its dependency.

### 13.3. Trigger the Failed Startup

```bash
docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  up -d api
```

**This command is expected to fail** because `migrate` exits 42. Compose cannot satisfy `service_completed_successfully`, so the API is not started as part of a valid dependency graph. Exact CLI messages vary by version; what matters is that migration exits non-zero and the API **does not serve requests** in the failed project.

Observe:

```bash
docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  ps -a

docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  logs --tail=50 migrate
```

Expected:

```text
migration: simulated failure
migrate exited with status 42
api not started because dependency failed
```

This is a **semantic summary**, not literal output across every Compose plugin version.

### 13.4. Why Is This Verification Important?

When migrations fail in other workflows yet the app still starts, common causes include:

- The API omitted `migrate: service_completed_successfully`.
- The pipeline ran migrations via one-off `run`, **ignored the exit code**, and deployed anyway.
- The API was **already running**; `depends_on` does not automatically stop a running container when a new job fails.
- An operator started the container directly with `docker start`, bypassing the Compose startup contract.
- Deploying across multiple hosts/stacks with independent dependency graphs.

**A Compose gate mainly governs a single Compose creation/start cycle**; it does not automatically roll back or stop an API already serving an older release. CI and deployment controllers therefore need explicit gates, and the app must handle schema compatibility.

### 13.5. Cleaning Up the Failure Demo Project

Strictly for the disposable **`migration-failure-demo`** project:

```bash
docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  down -v
```

This deletes the **named volume of the failure-demo project**. Never omit `-p migration-failure-demo` and run `down -v` on the main lab project or a real database.

## 14. Separating Compose Startup Gates from CI Deployment Gates

A safe pipeline requires **two verification layers**:

1. **Startup gate:** `depends_on` and healthchecks coordinate containers inside the model.
2. **Release gate:** CI/deployment scripts update the API only when the migration command exits 0, schema is compatible, and application checks PASS.

### 14.1. Controlled Deployment Flow

```mermaid
flowchart TD
  A["PR: image + SQL migration + config"] --> B["Static review / security scan"]
  B --> C["Backup/restore readiness + change window"]
  C --> D["docker compose config --quiet"]
  D --> E["Ensure PostgreSQL healthy"]
  E --> F["Run migration job + check exit code"]
  F --> G{"Migration PASS?"}
  G -->|No| STOP["Stop rollout, preserve data, investigate"]
  G -->|Yes| H["Up/recreate compatible API version"]
  H --> I["API health + smoke/integration tests"]
  I --> J{"Tests PASS?"}
  J -->|Yes| K["Record release/digest + monitor"]
  J -->|No| R["Rollback/intervene per plan"]
```

### 14.2. Sample Lab CLI Runbook

An explicit sequence:

```bash
# 1. Validate configuration.
docker compose config --quiet

# 2. Start DB in the right project.
docker compose up -d db

# 3. Run a one-off migration job and inspect exit status.
docker compose run --rm migrate

# 4. If migration succeeded, create/update the API.
#    Note: due to api.depends_on, Compose also manages the migrate service
#    during "up"; it may run 001_init again, so SQL must be idempotent.
docker compose up -d --build api

# 5. Run smoke test and block release on failure.
docker compose run --rm smoke
```

**CI note:** these are separate commands. The pipeline must **halt immediately if step 3 or 5 returns non-zero**; chain commands only with proper exit-code handling. In a POSIX shell script, `set -e` helps for linear commands, though you must understand its semantics with pipelines, subshells, and conditionals.

`run --rm migrate` runs outside the lifecycle of the `migrate` container managed by `up`, so a migration **may execute twice** in this runbook. That remains safe with our **idempotent migration**; production should use a dedicated migration runner/flow to avoid redundant runs or unclear audit trails.

### 14.3. Do Not Use `up --wait` as Proof of Correct Migration

`docker compose up --wait` (on supporting plugins) waits for services to become `running|healthy` per Compose rules. For stacks containing a job that exits 0, wait behavior varies by plugin version and targets. **Never use `--wait` as a substitute for checking the migration exit code and schema version**.

For the lab, explicit verification looks like:

```bash
docker compose ps -a
docker compose logs --tail=100 migrate api
docker compose exec db psql -U app -d appdb \
  -c "SELECT version FROM schema_migrations;"
docker compose run --rm smoke
```

### 14.4. Failure Conditions That Must Block a Release

| Failure Condition | Action |
| --- | --- |
| Database not healthy | Halt migration; investigate DB, disk, credentials, network |
| Migration exits non-zero | Do not roll out new API; preserve logs and backups |
| Migration exits 0 but expected marker missing | Do not mark pass; inspect SQL and DB target |
| API healthy yet smoke fails | Reject release; investigate business flow |
| Schema updated but old API incompatible | Trigger compatibility/rollback plan; do not rush to wipe DB |
| Secret invalid or unreadable | Block deploy; fix secret provisioning without logging values |
| Image/tag differs from approved artifact | Block; verify digest and build pipeline |
| Multiple migrators targeting same DB | Enforce shared locking/ledger/leader election and single-owner policy |
| Monitoring detects unhealthy post-startup | Alert and handle app retries; Compose gates do not auto-heal everything |

## 15. Secrets, Privileges, and Production Hardening

The lab uses dummy passwords to separate health/migration concepts from OS-specific secret setups. In production, **never commit passwords into Compose YAML** or leak secrets into logs or image layers.

### 15.1. Using Compose Secrets

A pattern for **separate evaluation** (not runnable without creating secret files and updating every service consistently):

```yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

  migrate:
    secrets:
      - db_password

  api:
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

When replacing the lab password:

- The PostgreSQL image uses `POSTGRES_PASSWORD_FILE` on **fresh cluster initialization**. Editing the file after the volume already contains data **does not change the stored DB role password**; you must rotate it inside the DB.
- The migrator can read `/run/secrets/db_password` and pass credentials to `psql` safely without logging them. With libpq, use appropriate password-file or secret-manager integrations.
- The API should read secrets from files or a secret manager instead of hardcoded environment variables, paying attention to non-root read permissions.
- In local Compose, file-backed secrets are typically implemented via **file-backed bind mounts**, where `uid/gid/mode` options have platform limitations; do not assume every host remaps permissions for non-root containers.
- Never `chmod 777` a secret file as a quick fix. Check host ownership, mounts, and secret provisioning properly.

### 15.2. The Migration Job Is Data-Privileged

The migrator usually needs broader DDL privileges than the API. In real systems, consider:

- A **migration** user/role with schema creation/alteration privileges, and a **runtime API** user/role with only the DML privileges required.
- Only the migrator may alter schemas; the API must not run migrations on startup across every replica.
- Migration images come from trusted sources and never download scripts directly from the Internet inside `entrypoint`.
- SQL files live inside immutable images or read-only volumes, versioned, reviewed, and checksummed.
- Jobs enforce memory/CPU limits, timeouts, logs, and clear failure alerts.
- Never mount the Docker socket into a migrator or grant `privileged: true` to "fix permissions".
- Rehearse migrations on a **staging data copy** to measure lock duration, downtime, and compatibility before production.

### 15.3. Never Expose Sensitive Details in Healthchecks

Docker Engine executes healthchecks repeatedly, and their output can persist in metadata/events for diagnostics. Never pass passwords or tokens on healthcheck command lines or return secrets in responses.

The lab API returns `{"status": "ready"}` without printing DB connection strings. Production healthchecks should not expose stack traces, sensitive SQL internals, or internal authorization details to public clients.

## 16. Migrations and Rollbacks: Favor Forward/Backward Compatibility

### 16.1. When a Migration Commits but the New API Fails

Suppose `002_add_column` succeeds, yet the new API fails smoke tests. If the older API only understands the old schema, **rolling back the image does not roll back the schema**. Worse, a `DROP COLUMN` DDL may already have discarded data.

Production migrations should therefore favor **expand–migrate–contract**:

1. **Expand:** add new tables/columns/indexes in a way backward-compatible with the old API.
2. **Migrate/backfill:** migrate data incrementally, idempotently, and with progress checks.
3. **Release new API:** new code reads the new schema while staying compatible during the transition window.
4. **Contract:** drop old columns only after all consumers have upgraded, data is verified, and the rollback window has closed.

Never run `DROP TABLE` or delete a named volume as a "fast rollback".

### 16.2. When Is a Maintenance Window Needed?

- Migrations that build large indexes, hold long table locks, or rewrite many rows.
- Old and new APIs cannot coexist against the same schema during transition.
- New triggers, constraints, or defaults affecting high-volume transactions.
- Migrations lasting minutes or hours under strict RTO/RPO targets.
- Consistent backups, restore checks, or writer pauses are required before changes.

Compose dependencies manage **startup ordering**; they do not provide rolling deployments, active-passive failover, distributed database migration locking, or guaranteed zero downtime on a single host.

### 16.3. Strategy for Handling Migration Failures

- Halt the new API rollout; preserve the database and logs for investigation.
- Check what committed; if transactional SQL was used, verify rollback status.
- Compare `schema_migrations` against the actual schema rather than trusting logs alone.
- Determine whether irreversible data mutations occurred.
- Use **DB-native** backup/restore procedures if needed; never delete volumes arbitrarily.
- Ship a **new versioned migration** if the previous one has already been applied elsewhere; avoid silently editing already-released migration files.

## 17. Common Pitfalls and Diagnostics

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| `service_completed_successfully` unrecognized | Outdated Compose plugin or malformed model | Check `docker compose version`/`config --quiet`; upgrade to an approved plugin |
| `db` healthy yet `migrate` cannot connect | Wrong hostname/port/user/password or probe didn't verify auth | Check service DNS, `PGPASSWORD`, and logs; do not open 5432 on host to fix |
| `pg_isready` healthy yet tables missing | DB healthcheck does not verify schema | Read migration logs/ledger; API healthcheck runs SQL query |
| Migrator exits 0 despite SQL errors | Missing `ON_ERROR_STOP=1` or shell swallowed error | Use `sh -ec`, `psql -v ON_ERROR_STOP=1`, verify exit code |
| Migrator failed yet API still serving | API was already running or bypassed Compose gate | Separate startup vs. live rollout; enforce CI release gate |
| API waits indefinitely or won't start | Migration incomplete, DB unhealthy, or job hung/locked | `ps -a`, logs, SQL lock inspection, timeouts/policies |
| `migrate` `exited (0)` mistaken for error | Confusing one-off job with long-running service | Expected success state; check exit code and version marker |
| `migrate` restarts continuously | Restart policy set on one-off job | Set `restart: "no"` and manage retries in pipeline |
| API healthcheck returns 503 | DB down, missing migration marker, or missing table | Read logs, query marker in SQL; do not enable `privileged` |
| Healthcheck fails due to missing `curl` | Python slim image lacks `curl` by default | Use Python stdlib `urllib` as shown in lab |
| Smoke fails even though API is healthy | POST endpoint failed, wrong DB state, or concurrent writes | Check app/DB logs and test assumptions |
| `docker compose run --rm migrate` PASSES yet app won't start | One-off `run` differs from the `up`-managed service container | Check `up api` and dependency service lifecycle |
| Edited SQL file yet migration doesn't rerun | Exited job not recreated / command targets only 001 | Explicit deploy migrate step, versioned scripts/runner |
| Re-running migration resets data | Non-idempotent seed SQL or missing ledger | Add migration versioning/transactions/locks; do not rely on Compose alone |
| Two pipelines migrate the DB together | Missing DB lock/coordination | Shared advisory lock key and single deployment owner |
| Old API breaks after new migration | Non-backward-compatible DDL | Expand/contract and planned migration rollout |
| DB "lost data" after changing project | Named volume scoped under another project name | Inspect project/volumes; never `down -v` |
| Port 8097 already allocated | Host port occupied by another service | Change host port/test project or omit host publishing in CI |
| Secrets leaked in `config`/logs | Hardcoded/runtime env or verbose debug output | Rotate if real, use secrets/credential store, scrub logs |
| `docker compose up --wait` behaves unexpectedly | One-off exited and wait behavior varies by plugin version | Verify `ps`/exit/ledger/smoke rather than relying solely on `--wait` |
| PostgreSQL ignores new `initdb.d` file after down/up | Named volume already contains a cluster | Use separate migrations; never delete volumes to force re-init |
| `down -v` wiped the DB | Named volume was deleted | Restore from verified backup; restrict cleanup permissions |

### 17.1. Short Investigation Runbook

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 db migrate api
docker compose exec db pg_isready -U app -d appdb

docker compose exec db psql -U app -d appdb \
  -c "SELECT version, applied_at FROM schema_migrations;"
```

If `schema_migrations` does not exist yet, the final SQL command will error; that is **concrete evidence that migration has not completed** or that you targeted the wrong DB—not a reason to blindly restart or wipe the stack.

### 17.2. Diagnosing a Locked Migration

If `migrate` hangs without finishing:

- Check `docker compose logs migrate` and job state.
- Inspect DB connections, blocking queries, advisory locks, and open transactions using appropriate privileges.
- If two migrators target the same DB/lock key, one job waiting on the other may be **intended behavior**.
- Enforce timeouts/runtime bounds per policy and evaluate long-running DDL before deployment.
- Never kill PostgreSQL or run `down -v` to "clear a lock".

### 17.3. When Changing PostgreSQL Image Versions

Application schema migrations **do not replace** PostgreSQL major version upgrade procedures. A PGDATA named volume from an older PostgreSQL major version can be incompatible with newer major binaries. Read vendor upgrade notes, maintain backups/restores/migrations separately, and never bump the DB major version while testing Compose healthchecks for the first time.

## 18. Self-Test Questions with Answers

**Q1.** Why is `depends_on: [db]` insufficient for the API to query PostgreSQL?  
**Answer:** It specifies dependency/start order without waiting for the DB to be ready or application schemas to exist.

**Q2.** What does healthy `pg_isready` prove, and what does it not prove?  
**Answer:** It proves the server accepts connections per the probe; it does not prove app passwords, runtime roles, schemas, or migrations are valid.

**Q3.** Which condition suits the migrator waiting for the DB?  
**Answer:** `db: condition: service_healthy`, backed by a real DB healthcheck.

**Q4.** Which condition suits the API waiting for the migration job?  
**Answer:** `migrate: condition: service_completed_successfully`, requiring job exit code 0.

**Q5.** Why must the migrator return clear 0 / non-zero exit codes?  
**Answer:** Compose/CI must distinguish successful from failed migrations to decide whether the API may start/roll out.

**Q6.** Why is `psql -v ON_ERROR_STOP=1` necessary?  
**Answer:** So `psql` aborts and returns an error when a SQL statement fails, instead of continuing and falsely exiting 0.

**Q7.** Why use `--single-transaction` for transaction-compatible migrations?  
**Answer:** So all SQL statements in the file COMMIT or ROLLBACK together, avoiding half-applied schemas on failure.

**Q8.** What is the purpose of `schema_migrations`?  
**Answer:** It records applied versions so older versions are skipped and deployments can be audited, though it does not independently prove schema integrity.

**Q9.** What does an advisory lock help with?  
**Answer:** It coordinates migrators honoring the same lock key on the database, reducing concurrent DDL races.

**Q10.** Should `migrate exited (0)` be considered an unhealthy long-running service?  
**Answer:** No. That is the completed state of a one-off job; the API waits on `service_completed_successfully`.

**Q11.** Is `restart: always` suitable for a one-off migration?  
**Answer:** Usually no; the job must finish with an exit status and let the pipeline control retries.

**Q12.** Why doesn't `docker compose run --rm migrate` automatically satisfy the app's dependency gate?  
**Answer:** A one-off `run` container is distinct from the service container tracked by `up`. Pipelines must check the `run` exit code and manage Compose startup properly.

**Q13.** If `001_init.sql` is re-run, should existing `visits` data reset to 0?  
**Answer:** No. A version-guarded migration must skip when already applied; the lab uses the version marker to preserve data.

**Q14.** Does editing a bind-mounted SQL file automatically recreate an exited `migrate` container?  
**Answer:** You cannot rely on that. Use explicit orchestration/runner steps or versioned releases.

**Q15.** Is HTTP 200 on `/` enough to prove migrations ran?  
**Answer:** No. The lab uses `/healthz` to query both the ledger and the business table.

**Q16.** Why must `smoke` test GET/POST rather than just calling `/healthz`?  
**Answer:** Because you need to verify the full API → SQL read/write path; healthchecks only evaluate a bounded set of checks.

**Q17.** If PostgreSQL already has a named volume, will a new file in `initdb.d` run automatically?  
**Answer:** Not under the official image's standard initialization flow; migrations require their own lifecycle.

**Q18.** If a DDL script cannot run inside a transaction, can `--single-transaction` still be used?  
**Answer:** No. You must design phased migrations/frameworks tailored to PostgreSQL and evaluate rollbacks accordingly.

**Q19.** Why might a migration succeed yet the older API break?  
**Answer:** The new schema may not be backward-compatible; Compose dependencies do not enforce compatibility with previously running app code.

**Q20.** Should you use `down -v` to rerun a failed migration?  
**Answer:** Never on data you want to keep. It wipes the named volume; fix the error using transactions, idempotency, and approved backup/restore procedures.

**Q21.** Why separate the migration DB user from the runtime API user in production?  
**Answer:** The migrator needs DDL permissions whereas the API typically needs minimal DML permissions. Separation limits blast radius if the runtime API is compromised.

**Q22.** How do a DB healthcheck and an API healthcheck differ?  
**Answer:** The DB probe checks PostgreSQL's readiness to accept connections; the API probe checks business/schema preconditions required by the app.

**Q23.** Does a single-host Compose stack fail over automatically if the host dies?  
**Answer:** No. Healthchecks and `depends_on` do not create standby hosts; host-level HA requires a different architecture.

**Q24.** Why are backups still necessary even with a migration version table?  
**Answer:** A ledger cannot restore lost/corrupted data or undo committed DDL; backups and restore drills remain essential.

## 19. Pre-Production Checklist

### Model and Startup

- [ ] Target Docker Compose V2 supports `service_completed_successfully`.
- [ ] DB healthcheck uses an available in-image tool with reasonable timeouts/retries.
- [ ] DB healthy is not confused with schema migrated.
- [ ] Migrator is a **finite job**, not an infinite long-running service.
- [ ] Migrator waits for DB healthy and exits **non-zero on error**.
- [ ] API declares dependencies on both DB healthy and migrator completed successfully where needed.
- [ ] API readiness checks required schema/version/business criteria.
- [ ] Smoke/integration tests run after API healthy, verifying reads and writes.
- [ ] App handles timeouts/reconnections if the DB fails **post-startup**.
- [ ] Optional profiles are never applied to mandatory default API dependencies.

### Safe Migrations

- [ ] SQL migrations are versioned, reviewed, and shipped as immutable release artifacts.
- [ ] Migration ledger and transaction/rollback protections are in place where supported.
- [ ] Advisory locks or coordination exist if multiple pipelines/hosts can target the same DB.
- [ ] Reruns neither reset data nor fail creating duplicate objects.
- [ ] Schema mutations are kept out of Docker healthchecks and individual API replica entrypoints.
- [ ] Team knows editing bind-mounted SQL **does not automatically force** an exited job to rerun.
- [ ] CI runs explicit migrate commands and verifies exit status.
- [ ] Migrations are tested against staging data with realistic volume/schema state.
- [ ] Long-running or non-transactional DDL has a dedicated execution plan.
- [ ] New migrations stay backward-compatible with older API versions during rollout.
- [ ] Rollback/restore plans exist for irreversible data migrations.

### Security, Data, and Operations

- [ ] Lab hardcoded dummy passwords are never used in production.
- [ ] Secrets are provisioned securely; migrator role has minimal DDL, API has minimal DML.
- [ ] Credentials never appear in healthchecks, Compose config logs, or `psql` traces.
- [ ] DB does not publish a host port unnecessarily; networks are properly segmented.
- [ ] DB data resides on properly owned storage with off-host backups.
- [ ] `down -v` is never a routine deploy, migrate, or rollback step.
- [ ] Base images and dependencies have provenance, scanning, pinning, and testing.
- [ ] Monitoring covers `unhealthy` state, non-zero migrations, API 503s, logs, and DB resources.
- [ ] Owners, maintenance windows, RTO/RPO, and failure incident runbooks are defined.
- [ ] CI fails closed if migrations or smoke tests do not run or fail.
- [ ] Docker context, project name, and volumes are verified before running mutating commands.

## 20. Summary

- **Correct ordering is not enough; you need the right state.** A `started` DB container differs from a `healthy` DB, and a `healthy` DB differs from a migrated schema.
- **`depends_on.condition: service_healthy`** lets migrators and APIs wait for initial dependency readiness.
- **`depends_on.condition: service_completed_successfully`** lets the API wait for the **migration job to exit 0**.
- **The migrator is a one-off job** using `restart: "no"`, `psql -v ON_ERROR_STOP=1`, and SQL transactions where supported.
- **Migration ledger + version guard + advisory lock** make reruns safe and reduce contention, though Compose does not guarantee exactly-once execution across every job/host.
- **API healthchecks should verify minimal business readiness** like migration version/required tables, and never execute DDL or write data.
- **Smoke tests are an explicit acceptance gate**, exercising real API/DB reads and writes—not replaced by `docker compose config --quiet` or `pg_isready`.
- **Updating SQL or app images requires explicit release steps**: an exited migration job will not reliably rerun just because a bind-mounted file changed.
- **Rolling back the app does not automatically roll back schema or data**; use backward compatibility, migration strategies, backups, and restore drills.
- **Named volumes preserve data across normal down/up, but are not backups.** Never use `down -v` to troubleshoot failed migrations.
- **Compose startup gates do not replace CI deployment gates or host-level HA.** Production still demands security, monitoring, incident response, and resilient architecture.

### Official Reference Documentation

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Docs — Compose services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Docs — Compose application model](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Docker Docs — Use Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [PostgreSQL — psql](https://www.postgresql.org/docs/current/app-psql.html)
- [PostgreSQL — Transaction management](https://www.postgresql.org/docs/current/tutorial-transactions.html)
- [PostgreSQL — Advisory locks](https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS)
- [PostgreSQL — Data Definition](https://www.postgresql.org/docs/current/ddl.html)
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html)

When designing a Compose stack with migrations, ask **"What condition is the API waiting on?"** instead of only "Which service starts first?". A reliable system never lets the API query an unready schema, never equates one-off jobs with exactly-once guarantees, and always verifies migration success before serving traffic.
