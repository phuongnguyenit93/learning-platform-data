# Distinguishing a Started Database from One Ready to Accept Queries

> **Chapter:** Database and Initialization  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; practicing reproducible development or integration-test stacks, handling dependencies, secrets, persistent data, and runtime failures.

You run `docker compose up -d`. The `db` service appears with status `running`, yet the API immediately reports `connection refused`, `password authentication failed`, or `relation "orders" does not exist`. This is not necessarily contradictory: **the container has started**, **the database is accepting connections**, **authenticated SQL queries succeed**, and **the schema required by the application is ready** are distinct milestones.

For PostgreSQL in Docker Compose, there is another important detail: during **the first time creating a cluster on an empty data directory**, the official image must run `initdb`, configure users/databases, execute scripts in `/docker-entrypoint-initdb.d` if present, stop the temporary server, and only then start the main server. A loosely written healthcheck can cause you to misinterpret this process. Conversely, even a proper `pg_isready` healthcheck **only confirms the server is accepting connections at a basic level**; it does not prove migration-created tables exist.

This lesson guides you through evaluating each milestone, using `depends_on: condition: service_healthy` within its proper scope, building a **finite bootstrap/migration job** with `service_completed_successfully`, and still preparing application-side retries after the stack starts.

## 1. Objectives and Prerequisites

After this lesson, you can:

1. Distinguish **Docker container state**, **database process readiness**, **authenticated SQL readiness**, **schema/data readiness**, and **application readiness**.
2. Explain why short-form `depends_on`, `service_started`, and `service_healthy` do not carry the same meaning.
3. Use `pg_isready` correctly, recognize its limitations, and know when `psql` is needed to run authenticated queries.
4. Explain the bootstrap process of the official PostgreSQL image, the role of `/docker-entrypoint-initdb.d`, and named volume lifecycles.
5. Design a **db healthy → bootstrap job exit 0 → app runs queries** workflow in Docker Compose.
6. Run a lab where initially **the DB is healthy yet querying a non-existent table fails**, and afterward, once bootstrap completes, the same query succeeds.
7. Diagnose `connection refused`, `authentication failed`, `database does not exist`, `relation does not exist`, healthcheck timeouts, and errors caused by pre-existing volumes.
8. Plan startup timeouts, retry/backoff, migration idempotency, and observability when the database loses connectivity **after** startup.

**Prerequisites:** Docker Engine or Docker Desktop running with Docker Compose V2 available. The lab uses the Linux image `postgres:16-alpine`:

```bash
docker compose version
docker version
```

Permission to use the Docker CLI is required. The image may need to be pulled from the registry on the first run. The lab does not publish the PostgreSQL port to the host and uses **dummy learning credentials**; never copy demo credentials to production.

## 2. Five Readiness Milestones That Should Not Be Conflated

When deploying a database for an API, separate system readiness into levels:

| Milestone | Typical Signal | What Is Known | What Is **Not Yet** Guaranteed |
|---|---|---|---|
| **M1 — Container started** | `docker compose ps` reports `running` | The container's main process has started | DB port is accepting connections; DB finished initializing |
| **M2 — Server accepting connections** | `pg_isready` succeeds on the right host/port | PostgreSQL on that endpoint is accepting connection attempts | User/password is valid, queries are allowed, schema exists |
| **M3 — Authenticated SQL works** | `psql` logs in with the right role/database and `SELECT 1` succeeds | Connection, authentication, and basic queries work | Migrations have run; required tables/extensions/indexes exist |
| **M4 — Schema/data contract ready** | Queries checking version/table/records or init job succeed | Release-specific data requirements are met | HTTP app/worker is serving; DB will stay available later |
| **M5 — Application ready** | App healthcheck/readiness endpoint and functional tests | An end-to-end capability worked at check time | Does not guarantee HA, zero downtime, or immunity to future errors |

```text
Docker Engine
    |
    v
[M1] Container "running"
    |
    | DB may still be initializing or recovering
    v
[M2] PostgreSQL accepts TCP connections
    |
    | User/password/database/privileges may be wrong
    v
[M3] Authenticated query SELECT 1 succeeds
    |
    | Application tables may still not exist
    v
[M4] Schema version + required objects/data are valid
    |
    | App may still be loading config, opening listeners, building connection pools
    v
[M5] API/worker is genuinely ready to serve
```

**Important:** These milestones are a **mental model**, not five built-in standard Docker states. Docker generally knows whether a container is running and what the healthcheck returns. Deeper levels require **queries/checks you design yourself**.

### 2.1. Example Errors by Milestone

- `connection refused`: the DB may not be listening on the endpoint yet, may be booting/recovering, or host/port/network may be wrong.
- `password authentication failed`: the path to PostgreSQL may be open, but credentials are invalid.
- `database "appdb" does not exist`: the server is running, but the target database has not been created or its configured name is wrong.
- `permission denied for table ...`: login succeeded, but the role lacks permission to query the object.
- `relation "orders" does not exist`: the role can connect, but the schema/table referenced by SQL does not exist in the active database/`search_path`.
- API returns `503 Not Ready`: the database may be healthy while the application itself is still initializing or another dependency is not ready.

Do not "fix" every error with `sleep 30` or `restart: always`. First identify **which readiness milestone is missing**.

## 3. Why `running` Does Not Mean the Database Is Ready

### 3.1. Docker Only Knows the Container Process Started

```yaml
services:
  db:
    image: postgres:16-alpine

  api:
    image: example/api:demo
    depends_on:
      - db
```

This is a **conceptual example** lacking required environment variables to run PostgreSQL on first boot and referencing an unprovided image `example/api:demo`. When `depends_on` is a short list, Compose orders startup by dependency; it **does not wait until the database can accept queries**.

In reality, PostgreSQL may still be:

1. Creating cluster data for the first time if `PGDATA` is empty.
2. Writing config and creating the initial database/user.
3. Replaying WAL recovery after an unclean shutdown.
4. Running bootstrap scripts in the official image.
5. Switching from the temporary initialization server to the main server.
6. Opening the TCP listener and accepting application connections.

The container process starts **before** this sequence completes. Therefore, `docker compose ps` only answers a question about the container, not the full question of database readiness.

### 3.2. "Sleep Long Enough and It Works" Is a Design Flaw

A common workaround:

```yaml
services:
  api:
    image: example/api:demo
    command: ["/bin/sh", "-c", "sleep 15; exec /app/server"]
```

This configuration is **not runnable** without a real image/`/app/server`; it illustrates an unreliable pattern. On a fast laptop, the database may be ready in 2 seconds, leaving the API waiting needlessly. On slow CI or when the DB needs recovery, 15 seconds is still not enough.

Instead of waiting an **arbitrary duration**, wait for a **verifiable condition**, with a sensible timeout and clear error reporting for diagnosis.

## 4. Understanding `pg_isready` Properly

`pg_isready` is a PostgreSQL utility that checks **whether a server is accepting connections**. It is useful for process/database-listener-level healthchecks.

### 4.1. Checking the Right Endpoint

```bash
pg_isready -h 127.0.0.1 -p 5432 -U lab -d labdb
```

Meaning:

- `-h 127.0.0.1`: TCP connection to PostgreSQL **inside the container running this command**; differs from local socket when `-h` is omitted.
- `-p 5432`: PostgreSQL server port inside the container.
- `-U lab` and `-d labdb`: connection/routing parameters to probe status; **not proof that the password is correct**.

Inside the `db` container, `127.0.0.1` is the `db` container itself. Inside the `api` container, `127.0.0.1` is the `api` container — to reach PostgreSQL on the Compose network, normally use service hostname `db`:

```bash
pg_isready -h db -p 5432 -U lab -d labdb
```

Do not use `localhost` from inside an app container to reach a DB in another container, unless an explicit specialized network setup is intended.

### 4.2. Exit Codes of `pg_isready`

| Exit Code | Interpretation |
|---|---|
| `0` | Server is accepting connections normally |
| `1` | Server is rejecting connections, e.g., during a startup phase |
| `2` | No response from endpoint |
| `3` | Invalid arguments/attempt or unable to perform the check properly |

Because Docker healthchecks use **exit code 0 for success**, `pg_isready` pairs well with `healthcheck.test`.

**Critical limitation:** Per PostgreSQL documentation, `pg_isready` **does not require a valid user, password, or database to determine whether the server is accepting connections**. If you pass a wrong user/database, the server can still return ready at the connection level and log a failed connection attempt. Never use `pg_isready` as proof that the application role can log in successfully.

### 4.3. Why Specify TCP in the Official PostgreSQL Image Healthcheck?

When the data directory is empty, the official PostgreSQL image entrypoint may start a **temporary server listening only on a Unix-domain socket** to create databases and run init scripts. A default `pg_isready` connecting over a socket might observe that temporary server even before bootstrap steps finish.

In this context, the healthcheck:

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -p 5432 -U lab -d labdb"]
  interval: 3s
  timeout: 3s
  retries: 20
  start_period: 5s
```

avoids mistaking the **temporary server's socket** for the main server's TCP listener. This reduces the risk of premature healthcheck success along the official image's init path; **it does not prove** that the application schema is ready or that credentials have query privileges.

### 4.4. `pg_isready` Is Only One Layer of Healthchecking

If the API needs table `public.orders`, a passing `pg_isready` healthcheck does not prove that table exists. When a migration job runs **after** PostgreSQL is ready, it is completely normal for the DB to report healthy before migration runs. Do not force every DB healthcheck to wait on every application's tables: that is an **application/migration-layer contract**.

## 5. When Do You Need Real SQL Query Checks?

### 5.1. `SELECT 1` Verifies Deeper Than `pg_isready`

From a container with `psql`:

```bash
psql -h db -p 5432 -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT 1;"
```

This command confirms the client can reach `db` over the network, authenticate with the configured credentials, and execute a simple SQL statement. In real scenarios, credentials come from secrets/identity mechanisms; never type real passwords on the command line or print them to logs.

**Why `ON_ERROR_STOP=1`?** When `psql` runs scripts, this option ensures it stops and returns a non-zero code on SQL errors instead of printing an error and continuing as if it succeeded. If the outcome gates startup, errors must propagate to the **exit code**.

### 5.2. Even `SELECT 1` Is Not Enough If the App Needs Tables

Suppose the API must read table `public.ready_marker`:

```sql
SELECT note
FROM public.ready_marker
WHERE id = 1;
```

This query **fails** if the table does not exist, even though `SELECT 1` passes. It can also return zero rows if the table exists without the required data. A thorough readiness check must explicitly describe **which objects, which version, and what minimum data** the application expects.

Example of a probe that **does not throw an SQL error when the table is missing**:

```sql
SELECT CASE
         WHEN to_regclass('public.ready_marker') IS NOT NULL
         THEN 'table-present'
         ELSE 'table-missing'
       END;
```

However, that check only verifies **whether the object name resolves**; it does not validate column structures, read permissions, or data rows. For real migrations, prefer a schema version table and application compatibility checks.

### 5.3. Role/Permissions Must Match the Application

If you run `psql` as a PostgreSQL superuser to "test success," you have not proven that role `app_readonly` has read access to the table. In real systems, run functional probes using the **exact database, role, connection/TLS method, and permissions the app uses**, as closely as possible without exposing secrets.

Avoid using a superuser for application healthchecks merely for convenience; the principle of least privilege makes probes realistic and reduces risk.

## 6. Startup Ordering in Compose and Limits of `depends_on`

### 6.1. `service_started` Differs from `service_healthy`

```yaml
services:
  app:
    image: example/app:demo
    depends_on:
      db:
        condition: service_started
```

`service_started` is essentially a **service start** ordering constraint, without waiting for the DB healthcheck to pass. If the database is still initializing or recovering, the app may fail to connect.

Replace with:

```yaml
services:
  app:
    image: example/app:demo
    depends_on:
      db:
        condition: service_healthy
```

Compose waits for `db`'s healthcheck to reach `healthy` before starting `app` within the coordinated startup flow. However, **healthy means whatever `db`'s healthcheck tests**, not automatically "every business SQL query of the app will succeed."

### 6.2. If Migration/Seed Is Needed: Wait for the Job to **Complete Successfully**

```yaml
services:
  bootstrap:
    image: example/app:demo
    command: ["run-migrations"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  app:
    image: example/app:demo
    depends_on:
      bootstrap:
        condition: service_completed_successfully
```

This is a **structural illustration**, not runnable without a real image/app. Meaning:

1. `bootstrap` waits for the database to be healthy before running migrations.
2. Migrations run SQL and **exit with code 0** on success; errors must exit non-zero.
3. `app` waits for `bootstrap` to **finish successfully**, not merely start.

This cleanly expresses **DB ready at listener level → bootstrap schema ready → app starts**. If migration fails and returns non-zero, Compose will not treat `service_completed_successfully` as satisfied.

### 6.3. No "Ready Forever" Guarantee

`depends_on` conditions primarily coordinate **service startup**. Once the app is running:

- PostgreSQL can restart, lose connectivity, or turn `unhealthy`.
- The network can drop, or credentials can expire/be revoked.
- Another migration might alter the schema.
- The app may still hold a connection pool with stale connections.

Compose **does not re-run the entire dependency graph** whenever the DB changes health state. Therefore, the app still needs timeouts, backoff retry/reconnect logic, its own readiness check, and handling for interrupted transactions.

### 6.4. Healthcheck Failure Does Not Automatically Restart a Container

Even with `restart: unless-stopped`, a `db` container in `running (unhealthy)` state can **keep running**. Docker Engine's restart policy mainly reacts when the **main process exits**; it does not automatically restart merely because a healthcheck fails. Application recovery must rely on diagnosis, fixing root causes, and appropriate management mechanisms.

## 7. Official PostgreSQL Image: Is the Database Initialized Yet?

### 7.1. First-Time Initialization Sequence

With the official PostgreSQL image and a data directory **not yet containing a valid cluster**, the entrypoint typically executes:

```text
Container started
       |
       v
Does data directory contain a PostgreSQL cluster?
       |
       +-- No:
       |     initdb
       |       |
       |       +-- Configure role/database via POSTGRES_*
       |       +-- Start temporary server to create database/init
       |       +-- Execute /docker-entrypoint-initdb.d/*
       |       +-- Stop temporary server
       |       +-- Exec main PostgreSQL server
       |
       +-- Yes:
             Skip first-time bootstrap
             Exec PostgreSQL server with existing data
```

`POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` serve **first-time bootstrap** on an uncreated cluster. If the volume already holds a database, changing these values in `compose.yaml` **does not automatically alter roles/passwords/databases already stored in PostgreSQL**.

### 7.2. `/docker-entrypoint-initdb.d` Is Only for the Empty Cluster Phase

The official image supports scripts and SQL files placed in `/docker-entrypoint-initdb.d` in supported formats. They run **during first-time initialization** when a new cluster is created, not on every container startup.

Example:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./sql/bootstrap.sql:/docker-entrypoint-initdb.d/10-bootstrap.sql:ro

volumes:
  db_data: {}
```

This **illustrates** script mounting; real PostgreSQL environment configuration and an actual SQL file are required for first-run execution. Once `db_data` holds a cluster:

- Changing `./sql/bootstrap.sql` **does not** cause the script to re-run after `restart`.
- `docker compose down` then `up` preserves named volumes by default, so the script **does not** re-run either.
- `docker compose down -v` can delete data volumes, which is **not** a safe way to "re-run bootstrap" in environments with data worth keeping.

### 7.3. Failing Init Scripts Can Leave an Incomplete State

Some cluster/database creation steps may already have occurred before a script in `/docker-entrypoint-initdb.d` fails. If the entrypoint exits and you restart with a data directory that already has a cluster, **do not assume remaining scripts will automatically resume**.

Inspect error logs, actual data state, backups, and idempotent fixes. For systems with existing data, prefer a dedicated migration tool with a **version ledger, transactions/locks, and retry controls**.

### 7.4. Data Directory and Volume Determine the Lifecycle

Example with official `postgres:16-alpine` in this lesson:

```yaml
volumes:
  - db_data:/var/lib/postgresql/data
```

That path is for PostgreSQL 16 per the image configuration used. Other image lines or PostgreSQL versions may have different `PGDATA` layout requirements; check version/image docs before switching.

A **named volume** preserves database files across container recreation when you reattach the same volume, but it does not create backups, guarantee valid business transactions, or recover from host/storage loss.

## 8. Controlled Lab: DB Healthy Yet Table Not Present

The hands-on lab splits into **two independent phases** to avoid hard-to-reproduce race timing:

- **Phase A:** start only `db`, then run `early_probe`. The database is healthy, but no bootstrap/migration has run yet, so querying the application table **fails intentionally**.
- **Phase B:** enable the `safe` profile to run `bootstrap` and then `app_probe`. The app starts only after the table-creation job **exits 0**, so the query succeeds.

We use Compose profiles here **solely to separate the two tests**, not as a readiness mechanism. Do not use real data or real passwords.

### 8.1. Create the Lab Directory

```text
compose-db-readiness-lab/
  compose.yaml
```

On Bash/WSL:

```bash
mkdir -p compose-db-readiness-lab
cd compose-db-readiness-lab
```

On PowerShell, you can use `New-Item -ItemType Directory -Force compose-db-readiness-lab`, then `Set-Location compose-db-readiness-lab`.

**Important:** The lab requires a **new project/volume without the `ready_marker` table**. Place it in a dedicated directory and confirm no real-data project shares the name. Do not delete any existing volume just to run an example.

### 8.2. Complete `compose.yaml` File

```yaml
name: compose-db-readiness-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-not-a-real-secret
      POSTGRES_DB: labdb
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -p 5432 -U lab -d labdb"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 5s
    restart: "no"

  early_probe:
    image: postgres:16-alpine
    profiles: ["race"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
    command:
      - /bin/sh
      - -ec
      - |
        echo "EARLY_PROBE_STARTED_AFTER_DB_HEALTHY"
        psql -h db -p 5432 -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "SELECT note FROM public.ready_marker WHERE id = 1"
        echo "EARLY_PROBE_SQL_SUCCEEDED"
    restart: "no"

  bootstrap:
    image: postgres:16-alpine
    profiles: ["safe"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
    command:
      - /bin/sh
      - -ec
      - |
        echo "BOOTSTRAP_STARTED"
        sleep 8
        psql -h db -p 5432 -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "CREATE TABLE IF NOT EXISTS public.ready_marker (id integer PRIMARY KEY, note text NOT NULL)" \
          -c "INSERT INTO public.ready_marker (id, note) VALUES (1, 'ready') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note"
        echo "BOOTSTRAP_COMPLETED"
    restart: "no"

  app_probe:
    image: postgres:16-alpine
    profiles: ["safe"]
    depends_on:
      db:
        condition: service_healthy
      bootstrap:
        condition: service_completed_successfully
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
    command:
      - /bin/sh
      - -ec
      - |
        psql -h db -p 5432 -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "SELECT note FROM public.ready_marker WHERE id = 1"
        echo "APP_QUERY_SUCCEEDED_AFTER_BOOTSTRAP"
        exec sleep 3600
    restart: "no"

volumes:
  db_data: {}
```

**Configuration explanation:**

| Service | Profile | Waits For | Behavior |
|---|---|---|---|
| `db` | None | No dependency | PostgreSQL stored on named volume, reports healthy via TCP `pg_isready` |
| `early_probe` | `race` | `db: service_healthy` | Attempts to query table **before bootstrap**, fails if table missing |
| `bootstrap` | `safe` | `db: service_healthy` | Waits an illustrative 8 seconds, creates table/marker, and **exits 0** |
| `app_probe` | `safe` | `db: service_healthy` and `bootstrap: service_completed_successfully` | Queries marker after bootstrap, then stays running |

`early_probe` and `bootstrap` use the same `postgres:16-alpine` image to have `psql` available. `app_probe` acts as an **application-simulating client**, not a real HTTP API. The `ready_marker` data is a simple learning table, not representative of a production schema.

**Why `sleep 8` in `bootstrap`?** Solely to create an easily observable window in the lab. In production, do not use fixed sleeps as readiness conditions; the job must perform and verify actual work.

**Why `PGPASSWORD`?** To keep the lab self-contained, the value is only a public dummy token. For production, supply credentials via a secret manager/Compose secrets or suitable identity mechanism; avoid putting real passwords in YAML, process environments, or logs.

**Why not publish `ports: 5432:5432`?** Containers communicate over the Docker Compose network via hostname `db`. There is no need to expose the database port to the host to test internal services.

### 8.3. Checking Structure

```bash
docker compose config --quiet
docker compose --profile race config --quiet
docker compose --profile safe config --quiet
docker compose --profile race config --services
docker compose --profile safe config --services
```

Expected: `config --quiet` commands report no errors. Profile `race` selects `db` and `early_probe`; profile `safe` selects `db`, `bootstrap`, and `app_probe`.

Note that `docker compose config` prints the parsed/interpolated model; on real projects, output may contain sensitive environment variables or configs. Do not paste full output into public logs/tickets.

### 8.4. Phase A — Start Only the Database

```bash
docker compose up -d db
docker compose ps -a db
docker compose logs --no-color --tail=50 db
```

Initially `db` may show `running (health: starting)`. Wait until the healthcheck reaches `healthy` before concluding the TCP server is ready. Timing varies by host speed, image caching, and volume initialization.

You can manually test from inside the DB container:

```bash
docker compose exec -T db pg_isready -h 127.0.0.1 -p 5432 -U lab -d labdb
```

Expect the tool to report the server is **accepting connections** once M2 is reached. If the command runs too early, retry after checking logs/healthcheck.

### 8.5. Checking Whether the DB Accepts Simple Queries

With `db` running:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT 1 AS basic_sql_ok;"
```

Expect one row `basic_sql_ok = 1`. This check uses `psql` inside the `db` container, typically over a local Unix socket. It helps confirm the SQL engine works, **but does not replace** network tests from an app container using app credentials.

To observe that the table has not been created yet, try:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -At -v ON_ERROR_STOP=1 \
  -c "SELECT COALESCE(to_regclass('public.ready_marker')::text, 'not-created');"
```

In a fresh project/volume, expect `not-created`. If it returns `ready_marker`, data from a previous lab run still exists; the "missing table" test will no longer hold. Do not blindly delete volumes on a shared Docker Engine.

### 8.6. Phase A — Probe Connects Successfully Yet Query Fails

Once the database is `healthy`, start **only** `early_probe`:

```bash
docker compose --profile race up -d early_probe
docker compose --profile race ps -a
docker compose --profile race logs --no-color early_probe
```

This command **is expected to have the probe service fail**. `early_probe` uses TCP hostname `db` and demo credentials, then runs:

```sql
SELECT note FROM public.ready_marker WHERE id = 1;
```

On an unbootstrapped new database, PostgreSQL returns an error similar to:

```text
ERROR: relation "public.ready_marker" does not exist
```

`psql` with `ON_ERROR_STOP=1` returns a non-zero code, leaving `early_probe` in `exited (nonzero)` state. That error is the **intended outcome of this test**: PostgreSQL is already healthy at the listener level, yet the application's schema condition **is not met**.

**Do not judge solely by the exit code of `docker compose up -d`:** detached mode can report that container creation/startup succeeded even if a one-shot service exits shortly after with an SQL error. Always check `ps -a`, logs, and the exit code of the **probe container**.

To see the exact exit code, get the ID:

```bash
docker compose --profile race ps -a -q early_probe
```

Replace `CONTAINER_ID` with the returned value:

```bash
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}}' CONTAINER_ID
```

Do not assume PostgreSQL is broken just because querying a non-existent table fails. The server can still be healthy; the failure lies at the **schema readiness level**.

## 9. Phase B — Initialize Schema Before Letting the App Query

### 9.1. Activate the `safe` Group

Keeping `db` and the existing named volume, run:

```bash
docker compose --profile safe up -d
docker compose --profile safe ps -a
```

Compose processes the dependency graph:

```text
db (server accepts TCP connections, healthy)
   |
   | condition: service_healthy
   v
bootstrap (runs SQL to create table, upsert marker)
   |
   +-- exit 0 -----------------------+
   |                                 |
   +-- exit nonzero --> gate unmet   |
                                     |
                 condition: service_completed_successfully
                                     |
                                     v
                          app_probe is started
                                     |
                                     +-- Queries marker table over TCP
                                     +-- APP_QUERY_SUCCEEDED_AFTER_BOOTSTRAP
```

Because `bootstrap` has an illustrative `sleep 8`, you can observe `app_probe` waiting before starting during that window. Exact log output/timing depends on Docker Compose speed and when commands are run.

### 9.2. Read Logs and Confirm Results

```bash
docker compose --profile safe logs --no-color bootstrap app_probe
docker compose --profile safe ps -a
```

Expected:

- `bootstrap` prints `BOOTSTRAP_STARTED`, executes both SQL statements, prints `BOOTSTRAP_COMPLETED`, and exits with **exit code 0**.
- `app_probe` starts only afterward, logs `APP_QUERY_SUCCEEDED_AFTER_BOOTSTRAP`, and continues `sleep 3600`.
- `db` remains healthy unless an error occurred.

If `bootstrap` returns an error, **do not** remove `service_completed_successfully` just to let the app run. Diagnose SQL, credentials, privileges, transactions, and data state.

### 9.3. Verify the Table with SQL

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT id, note FROM public.ready_marker ORDER BY id;"
```

Expected:

```text
 id | note
----+-------
  1 | ready
```

This proves the demo table and marker are present. It is **not an end-to-end test** of a production application; in real environments, check schema versions, app permissions, required data, and request-serving behavior.

### 9.4. Re-Run the Same Probe After Bootstrap

Earlier, `early_probe` failed because the table did not exist. Now run a **new one-off container** of the same service:

```bash
docker compose --profile race run --rm early_probe
```

Expected:

```text
EARLY_PROBE_STARTED_AFTER_DB_HEALTHY
 note
-------
 ready
EARLY_PROBE_SQL_SUCCEEDED
```

This is a useful comparison: **same database endpoint, same account, and same SQL**, yet failing before bootstrap and succeeding afterward. The name `early_probe` is merely the service name in the lab; when run after bootstrap, it is no longer "early" in time.

`run --rm` creates a one-off container and removes it when finished; it does not remove the exited `early_probe` container from Phase A. You can check existing containers with `ps -a` and the appropriate profile.

## 10. Why Does the Volume Change Subsequent Runs?

### 10.1. `down` Keeps Named Volumes by Default

```bash
docker compose --profile safe --profile race down
```

This stops/removes project containers and related networks, while **named volume `db_data` is kept** unless `--volumes` is passed. When you run `docker compose up -d db` next time, PostgreSQL sees the old cluster with `ready_marker` already present.

Consequently, **Phase A is no longer a "DB with an empty schema."** `early_probe` can succeed immediately, even without running the new run's bootstrap. This is an effect of **persistent data**, not Compose "remembering" or permanently ensuring migrations run only once.

### 10.2. Do Not Use `down -v` as a Default Fix

The following command can delete the project's named volume:

```bash
# WARNING: COMMAND CAN DELETE DATA; do not run on a real stack.
docker compose down --volumes
```

If you want to redo the lab from a clean state, **confirm it is strictly an isolated lab project**, know which volume will be deleted, and ensure no data needs to be preserved. Never run `down -v`/`docker volume prune` on a shared Docker Engine to fix a readiness error.

### 10.3. Bootstrap Can Be Re-Run

A one-shot service like `bootstrap` can run again when its container is removed/recreated. Here the SQL uses:

```sql
CREATE TABLE IF NOT EXISTS public.ready_marker (
  id integer PRIMARY KEY,
  note text NOT NULL
);

INSERT INTO public.ready_marker (id, note)
VALUES (1, 'ready')
ON CONFLICT (id)
DO UPDATE SET note = EXCLUDED.note;
```

So repeated runs **do not create duplicate records** for the demo marker. Real products, however, require a migration framework, version ledger, transaction/locking, and recovery from partial migrations. `service_completed_successfully` only inspects the **job's exit code**; it does not provide exactly-once guarantees or database transactions.

## 11. Designing Healthchecks by Purpose

No single healthcheck fits every scenario. Decide the **purpose of the probe** first.

### 11.1. Goal: Is the Database Server Listening on TCP?

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
  interval: 3s
  timeout: 3s
  retries: 20
  start_period: 5s
```

Suitable for dependent services waiting for M2 before proceeding to authentication/deeper queries.

### 11.2. Goal: Can the App Role Execute a Basic SQL Query?

Example as a **client probe** (no need to make it the DB container's healthcheck):

```bash
psql -h db -U app_readonly -d appdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT 1;"
```

This only succeeds if the role/database/credentials and privileges are genuinely granted. In production, supply secrets securely without leaving plaintext in Compose YAML or shell history. Place this check in **app readiness** or a **verification job** when the goal is validating the application's actual path.

### 11.3. Goal: Has a Release's Schema Reached the Expected Version?

An application may use a migration history table, conceptually:

```sql
SELECT version
FROM schema_migrations
ORDER BY applied_at DESC
LIMIT 1;
```

This table and column are **illustrative only**; each migration framework has its own ledger structure. A proper check may need to verify version, checksum, and migration status, not just whether some table exists.

### 11.4. Goal: Is the Application Ready to Serve Users?

That is usually the **application's** own healthcheck, such as a readiness endpoint:

```yaml
services:
  api:
    image: example/api:demo
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8080/ready"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s
```

This is a **conceptual** example: the demo image is not provided; `wget` and `/ready` must actually exist in your image/app. A readiness endpoint should verify essential dependencies with reasonable timeout and frequency, avoiding heavy queries or write mutations every few seconds.

### 11.5. Choosing Proportional Checks

| What Must Be Guaranteed | Typical Probe | Where Should It Run? |
|---|---|---|
| PostgreSQL opened listener | TCP `pg_isready` | DB healthcheck |
| App role logs in and can SELECT | `psql`/driver client with app credentials | App/client test or init/preflight job |
| Schema migration finished | Migration job + version ledger | One-shot job and app startup validation |
| API handles requests successfully | HTTP readiness/functional query | API healthcheck or external monitoring |
| DB stays healthy long-term | Metrics/logs/alerts/reconnect | Monitoring + app layer, not only startup gates |

## 12. Timeouts, Retries, and Post-Startup Failures

### 12.1. Understanding Healthcheck Parameters

| Parameter | Purpose | Operational Impact |
|---|---|---|
| `test` | Command determining pass/fail | Wrong command marks DB unhealthy even when DB is fine |
| `interval` | Interval between periodic probes | Too short increases load/log noise |
| `timeout` | Max duration for one probe | Too short causes false negatives on slow hosts |
| `retries` | Consecutive failed probes before unhealthy | Too low marks unhealthy prematurely during boot |
| `start_period` | Startup grace period before counting failures per Docker rules | Balances slow DB bootstrap against detecting real errors |
| `start_interval` | Probe cadence during startup if Compose/Engine version supports it | Reduces ready-detection latency; verify version support |

Do not always compute "maximum wait" simply as `interval × retries`: `start_period`, `timeout`, scheduling jitter, and healthcheck behavior all affect it. If the DB needs long recovery, set realistic timeouts/retries while alerting if it takes too long to turn healthy.

### 12.2. Application-Side Retries Remain Mandatory

An API might:

1. Wait for DB healthy and migrations to finish during Compose startup.
2. Open a connection pool and serve requests.
3. Minutes later, experience a DB restart or failover.
4. Existing connections close; the API must establish new connections.

`depends_on` **does not** help the API handle steps 3–4. A solid retry strategy typically includes:

- Explicit **timeouts** on every connect/query.
- **Bounded backoff** (with jitter if many clients retry simultaneously).
- Separating **transient** errors from permanent errors like wrong password or permission denied.
- Not blindly retrying transactions with hard-to-reverse side effects.
- Circuit breakers and appropriate readiness status when dependencies are unavailable.
- Logging enough metadata for diagnosis **without printing credentials**.

### 12.3. Do Not Turn Healthchecks into Expensive Queries

A healthcheck running every few seconds should not scan full tables, insert new rows, or run migrations. Heavy probes can overload the database, cause lock contention, and accidentally turn monitoring into a source of outages.

For schema readiness involving complex data/logic checks, use a one-shot job or periodic app-level checks rather than stuffing everything into the DB liveness probe.

### 12.4. Avoid Confusing Bootstrap Jobs with First-Time Init

`/docker-entrypoint-initdb.d` only runs for fresh clusters; a separate `bootstrap` job can run **whenever its job container is recreated**. For per-release schema changes, use a migration tool with a version ledger; do not expect a database restart to apply new scripts, and do not delete volume data just to repeat init.

## 13. Development, CI, and Production Scenarios

### 13.1. Development

Dev needs a reproducible stack, while tolerating dummy data and local volumes:

- Use a database with an explicit named volume; isolate project names to avoid overwriting wrong data.
- Configure PostgreSQL TCP healthchecks.
- Use migration/seed jobs or commands that check exit codes.
- Verify the app queries the expected schema after init.
- When resetting a lab, confirm the volume contains **only dummy data** before intentionally deleting it.

Never take `pg_isready` returning 0 as proof that "all tables are ready."

### 13.2. CI Integration Tests

A pipeline typically needs:

```text
Checkout exact commit
      |
      v
Build/pull images & Compose config --quiet
      |
      v
Start DB -> wait healthy
      |
      v
Run migrations -> verify exit 0
      |
      v
Start app/test runner -> functional SQL/HTTP tests
      |
      v
Collect logs, exit codes, test artifacts
      |
      v
Cleanup project/volume per policy
```

Each CI job should have its own project name/volume if running in parallel, preventing two migration pipelines from targeting the same database. Keep real credentials out of images and logs. `docker compose up -d` only reports container start actions; for CI to prove tests/migrations passed, inspect **job exit codes** and dedicated test results.

### 13.3. Production

In production, schema migrations may require forward/backward-compatible rollouts, migration locks, backups/restores, and maintenance windows. Do not automatically run destructive migrations on every `docker compose up` without assessing:

- A job container could be recreated and re-executed.
- Multiple instances/groups might deploy simultaneously.
- Old columns/tables might still be used by previous-version services.
- A successful DB migration does not guarantee the new app is healthy.
- A healthy check once does not guarantee future availability.

Deploy via a managed workflow with functional read/write verification, alerting, and a rollback plan. Local Compose does not replace HA, database backups, or migration management tooling.

## 14. Diagnosing Errors at the Right Layer

| Symptom | Likely Layer with Issue | Controlled Diagnostic Action |
|---|---|---|
| `db` shows `running`, API reports `connection refused` | M1 without M2, wrong host/port/network | Check DB logs, healthcheck, host `db` from client container, TCP endpoint |
| `pg_isready` reports accepting, `psql` auth fails | M2 met, M3 unmet | Check role/database/password/`pg_hba.conf`/TLS and privileges |
| `SELECT 1` succeeds, table query fails | M3 met, M4 unmet | Check migrations, schema, `search_path`, role/table, and data |
| `docker compose up` reports DB running yet app fails | Used short `depends_on`/`service_started` | Wait for `service_healthy` and bootstrap job exit 0 when needed |
| DB healthcheck unhealthy on first init | Slow init/recovery or wrong probe | Inspect startup logs, TCP host, timeout, `start_period` |
| `pg_isready` via socket passes prematurely | Temporary server running in official entrypoint | Use an explicit TCP endpoint for the probe |
| `bootstrap` exits non-zero | SQL/permission/credential/script error | Read logs and exit code; do not bypass gate to start app |
| `bootstrap` exits 0 yet schema is wrong | Script swallowed errors/missing assertions | Use `ON_ERROR_STOP=1`, migration framework, functional SQL tests |
| Changed `POSTGRES_PASSWORD` yet DB keeps old password | Volume already has a cluster | Rotate password via SQL/secret rotation workflow, do not expect bootstrap env to alter DB |
| Edited file in `initdb.d` yet script did not run | Cluster already exists | Use versioned migrations; do not delete real volumes |
| App connected earlier, fails after DB restart | Startup gate does not protect runtime | Add reconnect/retry, app readiness, timeouts, and monitoring |
| Healthcheck `unhealthy` while DB process keeps running | Health differs from process state | Do not expect restart policy to restart merely on unhealthy |
| Passes locally, fails in CI | Different timing/volume/context/credentials | Isolate CI projects, verify clean volumes, wait conditions, and logs |
| Wrong SQL against wrong database | Wrong `POSTGRES_DB`, connection string, or service host | Verify client connects to exact endpoint, DB, role/schema |
| Re-ran lab and `early_probe` did not fail | Named volume retained table from earlier run | Read markers/schema; do not interpret it as DB auto-migrating |

### 14.1. Basic Observation Commands

```bash
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=100 db
docker compose exec -T db pg_isready -h 127.0.0.1 -U lab -d labdb
```

To view health status/exit code by ID:

```bash
docker compose ps -a -q db
docker inspect --format 'state={{.State.Status}} health={{.State.Health.Status}} exit={{.State.ExitCode}}' CONTAINER_ID
```

Replace `CONTAINER_ID` with the ID of `db`. Only query `.State.Health.Status` on containers with a healthcheck; on other containers the Health field may not exist. When investigating a failing service, also inspect logs and exit codes of **that service itself**, not only the DB.

### 14.2. Decision Tree When the API Reports "Database Not Ready"

```text
API cannot query?
  |
  +-- Is DB container RUNNING?
  |      |
  |      +-- No --> Docker/image/volume/entrypoint/logs
  |      |
  |      +-- Yes --> Does DB accept TCP at the right endpoint?
  |                   |
  |                   +-- No --> pg_isready/network/startup/recovery
  |                   |
  |                   +-- Yes --> Can app role log in & SELECT 1?
  |                                |
  |                                +-- No --> credentials/pg_hba/TLS/DB
  |                                |
  |                                +-- Yes --> Schema/data contract met?
  |                                             |
  |                                             +-- No --> migration/seed/version
  |                                             |
  |                                             +-- Yes --> App readiness/connection pool/
  |                                                         query logic, timeout, runtime
  |
  +-- Never print passwords or delete volumes just to "test"
```

## 15. Implementation Checklist

- [ ] I distinguish container **running**, DB **accepting connections**, authenticated SQL, schema/migrations, and app readiness.
- [ ] I understand short `depends_on`/`service_started` does not wait for the database to be genuinely ready.
- [ ] I know `service_healthy` only waits for **the healthcheck I declared**, not automatically assuming schemas are finished.
- [ ] The PostgreSQL healthcheck checks the **right TCP endpoint**; it does not mistakenly hit the temporary bootstrap server over Unix socket.
- [ ] I do not use `pg_isready` to prove application passwords, databases, and privileges are valid.
- [ ] I have a `psql`/driver check with the exact role/database/app endpoint verifying SQL and required schema.
- [ ] SQL scripts report errors via exit codes; `psql` uses `ON_ERROR_STOP=1` where appropriate.
- [ ] When migration/seed is needed, I use a finite job with `service_completed_successfully` or an equivalent CI workflow.
- [ ] I do not rely on a fixed `sleep 15` as the sole readiness check.
- [ ] I understand `/docker-entrypoint-initdb.d` and `POSTGRES_*` primarily apply to **new** clusters.
- [ ] Named volume matches the data directory; never delete volumes to fix readiness if they hold data worth keeping.
- [ ] Migrations are idempotent/versioned, with locking/transactions/backups when risky, without assuming Compose provides exactly-once execution.
- [ ] Healthcheck `timeout`, `interval`, `retries`, and `start_period` match startup/recovery speeds.
- [ ] App implements timeouts/reconnect/backoff and runtime error handling if the DB drops after startup.
- [ ] Healthchecks do not run heavy queries, perform writes, or use superusers unnecessarily.
- [ ] Real credentials are never leaked in `compose.yaml`, logs, CI, or images; use secrets/identity and least privilege.
- [ ] When CI runs in parallel, jobs use isolated projects/volumes/backends as required.
- [ ] I verify `ps -a`, logs, exit codes, health status, and **functional queries**, not just "green containers."

**Self-Check Questions**

1. Why is `docker compose ps` reporting `db running` insufficient to know PostgreSQL is ready for TCP connections?
2. How does `pg_isready -h 127.0.0.1` inside the DB container differ from `pg_isready -h db` from a client container?
3. Why can `pg_isready` return 0 even when you have not verified valid application credentials or database?
4. What is the role of `ON_ERROR_STOP=1` in an SQL bootstrap job acting as a startup gate?
5. If `SELECT 1` succeeds yet `SELECT * FROM public.orders` fails, is your issue at M3 or M4?
6. Why can using `pg_isready` over a Unix socket on the official PostgreSQL image cause a healthcheck to pass prematurely during first init?
7. When should you use `service_healthy`, and when should you use `service_completed_successfully`?
8. Why do `POSTGRES_DB` or scripts in `/docker-entrypoint-initdb.d` not automatically re-run when a named volume already holds a cluster?
9. In the lab, why did `early_probe` fail before bootstrap yet succeed with the same query via `run --rm` after bootstrap?
10. If the app started successfully but lost connectivity after a DB restart, which layer must handle recovery?
11. Why is `docker compose down -v` unacceptable for fixing an "incorrect schema" on a real database?
12. If a healthcheck only runs `SELECT 1`, does it prove a release migration has completed?

## Official References

- [Docker Compose — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose file reference — depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Compose file reference — healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose — Use profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [PostgreSQL — pg_isready](https://www.postgresql.org/docs/current/app-pg-isready.html)
- [PostgreSQL — psql](https://www.postgresql.org/docs/current/app-psql.html)
- [PostgreSQL — Client Authentication](https://www.postgresql.org/docs/current/client-authentication.html)
- [PostgreSQL Docker Official Image — Docker Hub](https://hub.docker.com/_/postgres)
- [PostgreSQL Docker Official Image — Docker Library entrypoint and docs](https://github.com/docker-library/postgres)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)

**Key Takeaways:** **`running` only means the container started; `pg_isready` primarily says PostgreSQL is accepting connections; SQL queries using the right app role test authentication and privileges; and migration/schema contracts prove the database is ready for business logic.** In Compose, use `service_healthy` to wait for the listener and `service_completed_successfully` to wait for finite bootstrap completion, then still run functional verification and implement runtime retry/reconnect. Never replace accurate readiness checks with a `sleep` line, a green dot in `ps`, or deleting volumes.
