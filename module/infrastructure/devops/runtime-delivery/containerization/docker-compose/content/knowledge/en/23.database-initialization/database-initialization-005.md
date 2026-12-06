# Separating Migrations into a One-Off Job When Appropriate

## 1. Why Should Every Application Container Not Run Migrations Itself?

An application deployed with Docker Compose often includes an API, database, Redis, workers, and one or more test services. When the application updates versions, the database structure (schema) may need changes: adding tables, columns, indexes, constraints, or updating existing data.

The easiest approach at first is putting the migration command right inside the API's `command` or `entrypoint`:

```sh
# Anti-pattern when multiple replicas start together
python manage.py migrate
exec python -m app
```

With a single development container, this might seem fine. Once multiple replicas/API workers start concurrently, however, **multiple processes can touch the schema at the same time**:

- Two APIs simultaneously attempt `ALTER TABLE` or index creation; one blocks on locks while the other fails with a duplicate object error.
- An API restarts due to a runtime crash, causing migrations to re-run outside deployment schedules.
- Migration fails yet the script proceeds to launch the app by ignoring exit codes, leaving the app running against an incompatible schema.
- DDL privileges are granted to every API replica, increasing security risk.
- Rolling back the app image does not automatically roll back database/schema changes.
- Scaling the API from one to multiple containers multiplies the number of processes attempting migrations.

A common pattern is **separating migrations into a job with a clear start, clear end, and explicit exit code**, running before new-version applications begin taking traffic.

Within the **Database and Initialization** chapter of module **DEVOPS_DOCKER_COMPOSE**, this lesson covers **when to use one-off migrations, how to structure Compose, blocking startup if migration fails, and keeping data safe**. The focus is a multi-container stack featuring PostgreSQL, secrets, a named volume, healthcheck, internal network, and a service that starts only after migrations succeed.

> **Principle:** a migration is a **controlled database state transition**, not merely "running one more container." Separating it into a job helps manage ordering, logs, exit codes, and privileges; however, **achieving safe single-execution semantics in practice** still requires a migration tool, version table, and mechanisms for handling retries or concurrency.

## 2. Distinguishing Database Initialization, Migrations, and Data Seeding

These tasks are often lumped together as "init database," yet each has a distinct lifecycle.

| Task Type | Goal | When Executed? | Risk on Repetition |
|---|---|---|---|
| **Bootstrap/initialization** | Create initial database, user, data directory | When provisioning a fresh, empty DB | Can destroy data if assuming the DB is always clean |
| **Schema migration** | Transition structure from version N to N+1 | When releasing changes requiring a new schema | Duplicate DDL, locks, compatibility bugs, or data loss |
| **Data migration/backfill** | Transform existing data, populate values for new columns | When business logic or schema changes | Can run for hours; risk of double-processing or incomplete backfill |
| **Data seeding** | Create sample data, lookup codes, or fixtures | Setting up dev/test or updating reference data | Creates duplicates or overwrites real data |
| **Migration verification** | Check schema/version, test new queries | After migration and before/during rollout | Shallow tests miss business-logic failures |

### 2.1. Role of `/docker-entrypoint-initdb.d` in PostgreSQL

The official PostgreSQL image supports initialization scripts in `/docker-entrypoint-initdb.d`, for example:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - ./init-scripts:/docker-entrypoint-initdb.d:ro
      - db_data:/var/lib/postgresql/data
```

**This illustrates the mechanism**, lacks an initial password, and is not a standalone runnable lab.

PostgreSQL image scripts in `/docker-entrypoint-initdb.d` only run while **initializing a data directory with no database yet**. Once the named volume contains a cluster, restarting the container **does not re-run these scripts**. If an init script fails after the data directory has already been formed, simply restarting the container does not guarantee the remaining scripts will resume.

Therefore:

- `/docker-entrypoint-initdb.d` fits **bootstrapping when creating a brand-new database**.
- Per-release migrations require a **versioned mechanism/separate job system** operating on databases with existing data.
- Never delete named volumes or run `docker compose down -v` to "force" init scripts to run again unless you intentionally want to destroy all data and follow proper procedures.

### 2.2. Migration Is Not an Init Container for the Database Itself

A migration job is normally a **client container** running a migration tool (such as `psql`, Alembic, Flyway, Liquibase, Prisma Migrate, or a framework's tool). It connects to the database service over the Docker network, applies changes, and **exits**.

You do not need, and generally **should not**, mount PostgreSQL's `PGDATA` volume directly into the migrator. Migration tools operate via the **SQL protocol and authorized DB accounts**, not by editing database files on the filesystem.

## 3. When Should Migrations Be Split into a One-Off Job?

A dedicated job is strongly worth considering when:

1. **Multiple replicas or workers** share the database; only one migration flow should modify the schema per release.
2. **Schema changes are a hard prerequisite** for the new app version to function; app startup must be blocked if migration fails.
3. **Separate exit codes/logs/audits** are required rather than mixing migration logs into server startup.
4. **Separate DB privileges are needed**: the migrator gets only necessary DDL privileges, while runtime APIs mainly hold data read/write access.
5. **Migrations may take a long time or acquire table locks**; execution timing and timeout budgets must be managed independently of web requests.
6. **Deployment pipelines have multiple stages**: backup → check DB readiness → migrate → verify schema → roll out app.
7. **Databases persist data across containers** via named volumes/external storage; swapping images must not lose schema history.

Splitting immediately is not strictly mandatory for a single-container prototype without critical data, where schemas are rebuilt intentionally from scratch and migrations run inside a tool already **enforcing locks and version tracking**. Even then, re-evaluate before scaling or real deployments rather than treating `migration-on-start` as a permanent default.

### 3.1. Splitting the Job Does Not Automatically Guarantee "Exactly Once"

"One-off job" in Compose typically refers to the **single-execution lifecycle of one container run**, not a guarantee it will never run again.

- Someone can invoke `docker compose run --rm migrate` multiple times.
- CI can retry after a timeout, even if the migration already committed while the CLI lost connection.
- Two pipelines targeting the same database could launch two migrators concurrently.
- `docker compose up` may recreate the migration service upon config/image changes, or retain an already-completed container depending on state and invocation.
- Different Compose project names **do not lock a shared database** if both projects point to the same external DB.

**Solution:** the migration framework must record **versions/checksums**, check applied status, use proper transactions/locks, and handle retries. The lab demonstrates a minimal SQL pattern, while real projects should use dedicated migration tooling.

## 4. Two Compose Operational Models That Must Be Distinguished

### Model A — A `migrate` Service as a Startup Dependency

Startup graph:

```mermaid
flowchart LR
    DB["db<br/>PostgreSQL<br/>healthcheck"]
    M["migrate<br/>one-off process<br/>exit 0 / non-zero exit"]
    API["app/reader<br/>starts after<br/>migration succeeds"]
    DB -->|"service_healthy"| M
    M -->|"service_completed_successfully"| API
    DB -->|"service_healthy"| API
```

Core declaration:

```yaml
services:
  db:
    image: postgres:17-alpine
    # Full DB, secret, volume, and healthcheck settings appear in the complete lab.

  migrate:
    image: postgres:17-alpine
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
    # Command runs migration and exits.

  app:
    image: your-app-image:dev
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
```

This is an **architectural pattern**, not configured completely enough to run verbatim.

In this model:

- `db` starts and reaches `healthy`.
- `migrate` runs schema-altering commands and **exits** with code 0 or non-zero.
- `app` starts only after `migrate` **completes successfully**. If migration errors and returns non-zero, Compose will not treat it as successful to open the app startup gate.
- `restart: "no"` avoids infinite restart loops on failed jobs; operators inspect the error and decide on a controlled rerun.

**Key limitation:** `service_completed_successfully` is a **condition in the startup graph**, not an automatic schema release system triggered whenever you edit an SQL file. If the migration file is bind-mounted from the host while the Compose model itself hasn't changed, a previously exited migration container may not be recreated as you expect. Explicit version control/job rerun procedures are required. Also, if `app` is already running, this condition does not automatically stop `app` if a later migration fails.

### Model B — Pipeline Explicitly Runs Migration via `run --rm`

In this model, the CI/deploy tool orchestrates:

```mermaid
flowchart LR
    Start["Start DB<br/>and wait until healthy"]
    Job["docker compose run --rm migrate<br/>check exit code"]
    OK{"Migration succeeded?"}
    App["Start/roll out API"]
    Fail["Halt rollout,<br/>inspect logs and recover"]
    Start --> Job --> OK
    OK -->|"Yes"| App
    OK -->|"No"| Fail
```

`docker compose run --rm migrate` creates a **one-off container** from the `migrate` service definition, runs the command, and removes that container. It fits pipelines well because operators explicitly trigger **each release run** and capture the exit code.

To use Model B correctly:

- **Do not simultaneously keep Model A's startup gate** if the pipeline already orchestrates sequentially; if `app` still has `depends_on: migrate`, a later `up app` after `run --rm migrate` may recreate and run the migration service in the graph.
- You can set `migrate.profiles: ["maintenance"]` in Model B so migrations **do not run during default `up`**. Explicitly calling `docker compose run --rm migrate` still targets that profiled service.
- In Model B, `app` usually only has `depends_on db: service_healthy`, while the **pipeline** enforces that migrations pass first.
- Use `--no-deps` **only when the DB is already running and ready**; this flag skips starting dependencies for `run` and does not guarantee DB readiness.

Do not mix both models without understanding when each migrator gets invoked. **The lab chooses Model A**; a later section details switching to Model B for CI integration.

## 5. `depends_on` Conditions Are Not Interchangeable

| `depends_on.condition` | What Does Compose Wait For? | Appropriate Use Case |
|---|---|---|
| `service_started` | Dependency service has started | Simple services without business readiness needs |
| `service_healthy` | Dependency's healthcheck passed | Waiting for DB to accept connections, API ready |
| `service_completed_successfully` | Dependency job **finished successfully** | Migrations, seed/verification jobs, or one-off tasks |

For migrations, the typical order is:

1. **DB healthy** before the migrator connects.
2. **Migrator exits 0** before apps requiring the new schema start.
3. Apps implement **retry/backoff** post-startup, since the DB can drop at any time later.

### 5.1. PostgreSQL Healthcheck Does Not Verify Schema

```yaml
healthcheck:
  test: ["CMD-SHELL", 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2']
  interval: 5s
  timeout: 3s
  retries: 12
  start_period: 20s
```

`pg_isready` asks whether PostgreSQL is **accepting connections**. It **does not prove** app user/password validity, migration completion, or existence of new tables/columns. That is why a **separate migration job** using real SQL connections and its own exit code is needed.

`$$POSTGRES_USER` and `$$POSTGRES_DB` escape Compose interpolation so the in-container shell reads environment variables at runtime instead of interpolating early from the developer machine.

### 5.2. Startup Order Does Not Prevent Schema Errors When Two App Versions Coexist

During rolling/canary deployments, old-version app instances may still be running while migrations add/alter schemas. Therefore `service_completed_successfully` on new instances **does not automatically ensure backward-compatible schemas**. Design migrations using the **expand → deploy → backfill → contract** strategy and evaluate locking and rollback options.

## 6. Runnable Lab: PostgreSQL + `migrate` + `reader`

The lab uses **PostgreSQL 17 Alpine** as both the server and the migration client. This has an advantage: the image includes `psql` and `pg_isready`, needing no extra client installation. SQL scripts are mounted **read-only** into the migrator and executed over the Compose network.

Service `reader` uses the same PostgreSQL client image to **verify schema readiness**, then keeps the container alive for observation. It illustrates a startup gate, **not a production API**.

### 6.1. Directory Structure

Create inside a dedicated lab folder:

```text
migration-oneoff-lab/
├── compose.yaml
├── migrations/
│   └── 001_init.sql
└── secrets/
    └── db_password.txt
```

Never use real passwords for the lab. `secrets/db_password.txt` holds a demo string solely for testing. On Bash/Zsh:

```bash
mkdir -p migrations secrets
printf '%s' 'training-only-db-pass' > secrets/db_password.txt
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path migrations, secrets
Set-Content -Path secrets/db_password.txt -Value 'training-only-db-pass' -NoNewline -Encoding Ascii
```

Do not commit secret files to Git. Configure `.gitignore` or an appropriate secret-provisioning mechanism if placing lab configs in a repository. The secret file initializes the DB and is granted only to clients that need to authenticate.

### 6.2. Write Migration SQL `001`

Create `migrations/001_init.sql`:

```sql
-- Lab use only: simulates a versioned, locked migration.
BEGIN;

-- Migrators adhering to this lock key will execute sequentially.
SELECT pg_advisory_xact_lock(238765);

CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);

DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM public.schema_migrations
        WHERE version = '001_init'
    ) THEN
        CREATE TABLE public.todo_items (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            title text NOT NULL UNIQUE
        );

        INSERT INTO public.todo_items (title)
        VALUES ('created by migration 001');

        INSERT INTO public.schema_migrations (version)
        VALUES ('001_init');
    END IF;
END;
$migration$;

COMMIT;
```

**How the script works:**

- `BEGIN/COMMIT` wraps the statements inside one PostgreSQL transaction.
- `pg_advisory_xact_lock` provides a **transaction-level advisory lock** for migrators sharing the agreed lock key; two migrators respecting the same lock serialize through the critical section.
- `schema_migrations` records applied migration versions.
- `DO ... IF NOT EXISTS` avoids recreating tables/seeds on a second run once version `001_init` is recorded.
- If an SQL command fails before `COMMIT`, the PostgreSQL transaction rolls back per server behavior. That is why PostgreSQL was chosen for the lab, **not implying that all DDL across all database engines is transactional**.
- This is only a **minimal migration system**. It stores no checksums, does not detect if `001` was altered after application, provides no automatic rollback, and does not replace Flyway/Alembic/Liquibase/Prisma in real projects.

**Never modify `001` after it has been applied to a real DB.** In versioned migrations, create a new `002_...` file when the schema needs changes and verify ordering/compatibility. If `001` must be fixed in unreleased environments, know exactly which environments received the old version.

### 6.3. Create `compose.yaml`

```yaml
name: migration-oneoff-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s

  migrate:
    image: postgres:17-alpine
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: labuser
      PGDATABASE: labdb
    secrets:
      - db_password
    volumes:
      - type: bind
        source: ./migrations
        target: /migrations
        read_only: true
        bind:
          create_host_path: false
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        exec psql -X -v ON_ERROR_STOP=1 -f /migrations/001_init.sql

  reader:
    image: postgres:17-alpine
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: labuser
      PGDATABASE: labdb
    secrets:
      - db_password
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        psql -X -v ON_ERROR_STOP=1 -Atc "SELECT count(*) FROM public.todo_items"
        echo "[READER] SCHEMA_READY"
        exec sleep 3600

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Explanation of each choice:**

| Component | Purpose |
|---|---|
| `db` | Long-running PostgreSQL using named volume `db_data` to persist data |
| `POSTGRES_PASSWORD_FILE` | Gets **initial** DB password from secret file; avoids literal passwords in YAML |
| `pg_isready` | Reports DB accepting connections so `migrate` can start |
| `migrate` | Client container running `psql -f /migrations/001_init.sql` and exiting |
| `restart: "no"` | Prevents endless retries if migration returns non-zero |
| `ON_ERROR_STOP=1` | Makes `psql` return a non-zero exit code on SQL errors instead of ignoring them |
| `-X` | Ignores unexpected personal `.psqlrc` configuration files |
| `/migrations` read-only bind | Lets migrator read scripts without writing back to the host source |
| `PGHOST=db` | Connects via **service name and container port** on the Docker network |
| `reader depends_on migrate: service_completed_successfully` | Blocks `reader` startup until migration exits 0 |
| `db_data` | Preserves Postgres cluster across container recreation; raw PGDATA not shared with migrator |

**Lab security note:** `export PGPASSWORD=...` avoids hard-coding the password into the Compose command line, yet the secret **temporarily resides in the migrator process environment**. Users with suitable container/Engine access can inspect it. This simplifies the exercise; real environments should evaluate protected `PGPASSFILE`, secret-manager-aware migration tools, file permissions, and environment management. Never print passwords to logs.

**DB privileges:** `POSTGRES_USER=labuser` in the official PostgreSQL image creates an initial user with high privileges. The lab uses one account for simplicity; **production should never grant DDL and superuser privileges to runtime APIs**. Migrators and apps should have **separate, least-privilege** DB accounts.

### 6.4. Preflight: Verify Engine and Compose Version

From the `migration-oneoff-lab` directory:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
```

Check `docker context show`/`docker info` before acting: the same volume name on two different Docker Engines **does not refer to the same data**. The lab does not publish the database port to the host because `migrate` and `reader` connect internally to `db:5432`.

`docker compose config --quiet` validates the Compose model, **but does not execute SQL or verify DB permissions**. If your Docker Compose version is too old to support `service_completed_successfully`, upgrade Compose V2 or use the sequential pipeline pattern in Section 8; do not strip the condition and assume startup order is still guaranteed.

### 6.5. Launch the Entire Graph with `up -d`

```bash
docker compose up -d
docker compose ps -a
docker compose logs migrate
docker compose logs reader
```

On the first run against an uninitialized database, steps proceed in order:

1. `db` starts and initializes the cluster in the named volume if new/empty.
2. Once `db` reports `healthy`, Compose starts `migrate`.
3. `migrate` connects to `db` over TCP using the secret and executes `001_init.sql`.
4. After `COMMIT` succeeds, `psql` exits with code **0**, and container `migrate` moves to `Exited (0)`.
5. `reader` starts afterward, runs `SELECT count(*) FROM public.todo_items`, and logs `SCHEMA_READY`.

Expected schema-read output in `reader` logs:

```text
1
[READER] SCHEMA_READY
```

`reader` then sleeps to stay alive, convenient for `exec` and observation. It is **not an HTTP app**; in a real application, replace `reader` with an API enforcing startup migration gates.

### 6.6. Verify with SQL Queries

On the DB container, the lab can query via local Unix socket without printing passwords:

```bash
docker compose exec db psql -U labuser -d labdb -Atc "SELECT version FROM public.schema_migrations ORDER BY version;"
docker compose exec db psql -U labuser -d labdb -Atc "SELECT count(*) FROM public.todo_items;"
```

Expected:

```text
001_init
```

and:

```text
1
```

To verify whether migration succeeded:

```bash
docker compose ps -a
docker compose logs --tail=100 migrate
```

**`docker compose logs` alone cannot prove success** if a job can print "done" and still exit non-zero. Combine `Exited (0)` status, the version table, and real schema queries.

### 6.7. Test Safe Rerun Behavior

A migration must anticipate pipeline retries. In this lab, after a successful run, launch another one-off container:

```bash
docker compose run --rm migrate
```

This creates a one-off container from the `migrate` definition; because the DB is already running and healthy, the script runs again. Since `schema_migrations` already has `001_init`, the demo script skips recreating tables and seeds.

Re-check:

```bash
docker compose exec db psql -U labuser -d labdb -Atc "SELECT count(*) FROM public.todo_items;"
docker compose exec db psql -U labuser -d labdb -Atc "SELECT count(*) FROM public.schema_migrations;"
```

Expected for both:

```text
1
```

`--rm` only deletes the **one-off container** after execution; it does not delete named volume `db_data`, SQL files, or the database.

**This verifies idempotency only for the demo script**, not proving all DDL or migration tools are safe to re-run. For example, unlocked `INSERT` statements, unguarded `ALTER COLUMN`, or overwriting backfills can still cause damage on retry.

### 6.8. Observing When Migration Fails

Consider when an SQL script has an error, the database lacks DDL privileges, or network connectivity fails. With `ON_ERROR_STOP=1` and shell `-e`:

- `psql` exits with a non-zero code upon hitting an unhandled error.
- `migrate` enters `Exited (nonzero)` state; service `reader` depending on `service_completed_successfully` is not eligible to start.
- Inspect `docker compose logs migrate` and `docker compose ps -a` to find the failing SQL statement/permission/connection issue.
- After fixing the script or configuration, perform a **controlled rerun**, checking the version table and data state before retrying.

**Do not assume a failed migration always rolls back all effects**: transactions roll back supported PostgreSQL operations, whereas external actions, long-running backfills, other tools, or non-transactional statements can leave partial changes. A migrator needs a **recovery/resume** plan.

To explicitly rerun migration after verifying state, `docker compose run --rm migrate` can serve as a separate step; with Model A, consider an already-running `reader`/app and how Compose handles existing migration containers. Never delete data or ignore exit codes just to force the app up at all costs.

### 6.9. Clean Up the Lab While Preserving Data

When finished practicing:

```bash
docker compose down
```

`down` stops/removes containers and networks while **keeping named volume** `db_data`. Subsequent runs will still see tables and data from before; initialization scripts will not re-run automatically.

**Do not run the following command** if you want to keep lab data or a real database:

```bash
docker compose down -v
```

`down -v` can delete `db_data` and the entire PostgreSQL cluster. Never use it to "fix" broken migrations, reset passwords, or redo SQL scripts without explicit authorization to delete data.

## 7. When Migrations Require Multiple Files or Dedicated Frameworks

Real systems typically have a sequence:

```text
001_create_users.sql
002_add_orders.sql
003_add_orders_status.sql
004_backfill_orders_status.sql
005_add_constraints.sql
```

Each file requires ordering, applied status tracking, checksums, and suitable retry policies. Tools such as Flyway, Liquibase, Alembic, Rails Active Record migrations, or Prisma Migrate already manage history by framework; do not hand-roll features your project's tooling already provides.

### 7.1. Migrator Images Should Contain Only Needed Tools

Python/Alembic pattern example:

```yaml
services:
  migrate:
    build:
      context: .
      target: migration
    command: ["alembic", "upgrade", "head"]
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
```

This is an **architectural pattern**, not runnable unless the Dockerfile defines a `migration` stage with Alembic installed and configured. The point is that the migrator packages the **schema migration artifacts belonging to the release**, rather than fetching arbitrarily from a mutable branch.

A migration image should:

- Include version-controlled tools/drivers.
- Package immutable migration files for the release.
- Exclude long-running server runtimes.
- Use a properly scoped DB user/credential with enough DDL rights and no more.
- Return a **non-zero exit code** on failure without swallowing exceptions.
- Log versions and timestamps without printing passwords or secret-bearing connection strings.
- Be built/tested and tagged/digest-pinned for rollback/traceability.

### 7.2. Do Not Use Restart Policies to Fix Failed Migrations

```yaml
services:
  migrate:
    restart: "always"  # Anti-pattern: do not set on a migration job
```

For a job that completes and exits 0, `restart: always` can cause Docker Engine to restart it endlessly, repeating an operation that is not a long-lived service. For a failing job, `on-failure` can trigger rapid uncoordinated retry loops without data inspection.

Usually set:

```yaml
restart: "no"
```

and let the pipeline/operator decide on retries after inspecting logs and DB state. Even if a framework tool implements idempotent locking/backoff, evaluate the retry policy explicitly.

## 8. Switching to Model B: Pipeline-Run Migrations Before Rollout

When you need migrations to run **once per release as a controlled CI step** rather than relying on Compose recreating a previously exited service, switch to a sequential pipeline.

### 8.1. Adjusting the Model (Rather Than Layering Both)

In a configuration tailored for Model B:

- Remove the `reader/app → migrate: service_completed_successfully` dependency so the app **depends only on DB readiness** inside Compose.
- Add `profiles: ["maintenance"]` to `migrate` so regular `up -d` **does not auto-run** the job.
- Keep the migration command and secrets/mounts from the lab; `migrate` still `depends_on db: service_healthy` when invoked directly.
- The **pipeline** is responsible for halting `up app` if migration returns non-zero.

Structural adjustment sample:

```yaml
services:
  migrate:
    profiles: ["maintenance"]
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
    # Keep image, command, secrets, and volumes from the lab.

  app:
    depends_on:
      db:
        condition: service_healthy
    # No depends_on migrate in this pipeline model.
```

**This is not a complete `compose.yaml`**. Modify the actual service in use (e.g., `reader` instead of `app` in the lab) rather than pasting this snippet into an old file and leaving duplicate-triggering dependencies behind.

### 8.2. Illustrative CI Sequence for Bash

When your Compose version supports `up --wait`:

```bash
set -eu

docker compose config --quiet
docker compose up -d --wait db

# Run is a one-off job; if exit is non-zero, set -e halts the pipeline.
docker compose run --rm migrate

# Deploy app only after migration succeeds.
docker compose up -d app
```

Replace `app` with your actual application service. `up --wait` waits until the service reaches running/healthy per its healthcheck; if older Compose lacks `--wait`, use `up -d db` followed by a bounded-timeout readiness wait with clear exit codes.

On Windows/PowerShell, `set -eu` has no direct equivalent syntax; **check `$LASTEXITCODE`** after each native command or use a fail-on-nonzero runner. Never assume script continuation means the migration succeeded.

### 8.3. Do Not Let CI Swallow Exit Codes

Anti-pattern:

```bash
# Wrong: even if migration fails, the script still launches the app.
docker compose run --rm migrate || true
docker compose up -d app
```

In a proper pipeline, a non-zero migration exit must **stop the release**, record the cause, and leave the schema/DB safe for investigation. Only ignore errors if already evaluated as benign and explicitly documented in runbooks.

### 8.4. Why `run --no-deps` Requires Caution

```bash
docker compose run --rm --no-deps migrate
```

`--no-deps` skips starting dependencies for the one-off container. Use it only when the DB is already running, already healthy, and coordinated by the pipeline. It is not a shortcut to speed up migrations while keeping readiness guarantees.

### 8.5. Project Names and External Databases

In CI, `-p job_123` isolates containers, networks, and named volumes per project. However, if migrators from different projects target **one shared external database**, the project name **does not protect the schema from concurrent migrations**.

Enforce **one migrator per target database/release**, combining DB/tool-level locks, proper accounts, and pipeline coordination. `pg_advisory_xact_lock` in the lab only protects migrators sharing that exact lock key inside the same database; it does not replace system-wide deployment locking.

## 9. Safe Migrations While the Application Is Serving Traffic

Splitting migrations into a job does not automatically make a dangerous schema change safe. Check compatibility across the old app, new app, and schema.

### 9.1. Expand → Deploy → Backfill → Contract

Suppose you rename column `users.full_name` to `users.display_name`. A **dangerous** approach is renaming/dropping the old column right before rolling out the new app; running old-version replicas will keep querying `full_name` and fail.

A safer sequence:

1. **Expand:** add new column `display_name`, keep old `full_name`; ensure SQL/constraints do not break the old app.
2. **Deploy transitional app:** app supports reading/writing both new and old schemas as needed.
3. **Backfill data:** migrate existing records in checkpointed batches, bounding locks and DB load.
4. **Verify:** check row counts, NULLs, constraints, and read/write paths.
5. **Contract:** drop the old column only once certain no app/worker still references it.

Diagram:

```mermaid
flowchart LR
    Old["Old app + old schema"]
    Expand["Expand migration<br/>compatible schema"]
    Dual["Transitional app<br/>supports both"]
    Backfill["Backfill + verify"]
    Contract["Contract migration<br/>drop old column after cutover"]
    Old --> Expand --> Dual --> Backfill --> Contract
```

`service_completed_successfully` only checks that the job exited 0. It does not verify **schema compatibility with every live replica** or that data migration is complete from a business perspective.

### 9.2. When Migrations Take Too Long to Block Startup

A backfill across millions of rows may run for hours. If the new app does not strictly require every backfilled row to serve requests:

- Split **short schema migrations** from **long data backfills**.
- Let the app run in a compatible state while backfilling in batches.
- Record checkpoints and ensure idempotency per batch.
- Monitor progress, lag, lock durations, and pause/resume capability.
- Enable the new feature only after data reaches a valid state.

Do not place every lengthy data migration into a mandatory dependency blocking `up -d app` if doing so causes unnecessary downtime. "One-off" fits **well-defined conditions, bounded scope, and controllable runtime**.

### 9.3. DDL Can Acquire Locks and Not Every Operation Rolls Back Simply

PostgreSQL supports transactions for many DDL statements, yet not all operations can run inside a transaction like the lab example. In other engines, DDL can implicitly commit or take long table locks.

Before real migrations, evaluate:

- Which SQL statements acquire locks, at what level, and for how long?
- Can they run inside a transaction? Are `CONCURRENTLY`/online index techniques needed?
- Will live APIs/workers be impacted?
- Is there enough disk space for indexes/backfills?
- What are the backup and rollback/roll-forward plans?
- Can partial failures be detected and resumed safely?

**Never auto-generate destructive "down migrations"** just to have an up/down pair. For data-losing changes, recovery typically requires backups, forward-fix scripts, and verification workflows.

## 10. Secrets, Database Privileges, and Separation of Duties

### 10.1. Migrators Do Not Need to Mount the Raw DB Volume

A dangerous mistake is writing a migrator like:

```yaml
services:
  migrate:
    image: some-tool:approved
    volumes:
      - db_data:/var/lib/postgresql/data
```

expecting the tool to alter SQL structure by touching `PGDATA` files. That is an **anti-pattern**, not a normal PostgreSQL migration approach. Two processes reading/writing the same data directory directly can corrupt data.

Instead: the migrator connects to `db:5432` via the **SQL protocol**, using suitable DB privileges. The `PGDATA` volume is managed exclusively by the PostgreSQL server under standard architecture.

### 10.2. Separating Privileges by Role

| Actor | Privileges to Consider |
|---|---|
| DB server | Manage data directory, run engine, take backups per policy |
| Migrator | Connect to DB, required DDL, write version ledger, migration data operations |
| API runtime | Minimal SELECT/INSERT/UPDATE/DELETE; avoid superuser/broad DDL |
| Healthcheck | Check server readiness; usually needs no password/DDL |
| CI runner | Run jobs, read scoped secrets, receive exit codes/logs; should not directly read PGDATA |

Compose `secrets` limits file provisioning **per service**, yet does not turn secret files into a full vault with rotation/ACLs. With local Docker Compose, file-backed secrets also rely on host file and Docker Engine permissions.

### 10.3. Never Log Passwords or Put Them in CLI Arguments

Avoid:

```sh
# Anti-pattern: exposes password in command/history/logs
psql "postgresql://labuser:plaintext-password@db:5432/labdb"
```

Prefer secret files or tool-supported credential mechanisms; forbid debug printing of `PGPASSWORD`, secret-bearing connection URIs, or `/run/secrets/db_password` contents.

When rotating DB passwords, updating `POSTGRES_PASSWORD_FILE` on the PostgreSQL image **does not change account passwords on an existing cluster**. Rotate credentials inside the DB via official procedures and coordinate updates to clients/migrators. Avoid deleting volumes to re-initialize.

## 11. Observing and Handling Migration Failures

### 11.1. Non-Destructive Observation Checklist

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=200 migrate
```

Then inspect the version table via **read-only** SQL if possible. In the lab:

```bash
docker compose exec db psql -U labuser -d labdb -Atc \
  "SELECT version, applied_at FROM public.schema_migrations ORDER BY applied_at;"
```

**Do not conclude a migration passed just because the database is healthy.** That reflects server state; you need the exit code and schema/data verification.

### 11.2. Quick Troubleshooting Table

| Symptom | First Hypothesis | Fix |
|---|---|---|
| `migrate` not created | Service excluded by profile, wrong target command, or dependency error | Check `docker compose config --services`, profiles, `ps -a` |
| Job waits on DB indefinitely | Wrong DB healthcheck endpoint/timeout, slow DB init, secret error | Check `logs db`, `pg_isready`, and volume state |
| Job in `Exited (nonzero)` | SQL error, missing privileges, network/auth failure, or missing script | Check `logs migrate`, exit code, and script path |
| `reader/app` does not start | `service_completed_successfully` not met | Fix migration; do not remove gate just to "let the app run" |
| App starts even after migration file edited | Previous migration container already completed; model unchanged | Design explicit one-off pipeline, do not rely on auto rerun |
| Re-running migration creates duplicate data | Non-idempotent script/missing version ledger | Use migration tool, versions/checksums, preconditions, and transactions |
| Two CI jobs cause deadlocks/DDL conflicts | Same migration against same DB; insufficient locking | Serialize per DB/release and check tool locking behavior |
| Script `001` changed yet did not re-run | Version `001` already marked applied | Never edit applied migrations; add a new version |
| DB healthy yet migration cannot authenticate | `pg_isready` does not test real credentials | Verify secret/role/`pg_hba`/network via migration tool |
| `psql` reports error yet script exits 0 | Missing `ON_ERROR_STOP` or shell swallowed exit code | Enable `-v ON_ERROR_STOP=1`, fail pipeline on non-zero |
| `down -v` lost migration tables | DB named volume was deleted | Restore from backup; recovery not guaranteed without backups |
| Changed project name and DB is empty | Compose created new physical volume for project | Check `<project>_db_data` and Docker Engine; do not delete old volume |
| Recreating Postgres did not re-run init scripts | Data directory already exists | Expected image behavior; run separate versioned migrations |
| Rolling back old app breaks on schema | New migration broke backward compatibility | Expand/contract, rollback plan, controlled schema hotfix |
| Migration finished yet data is still wrong | Checked only exit 0, lacking verification | Add queries verifying constraints, row counts, and business logic |

### 11.3. Handling Failures via Stop–Inspect–Recover

1. **Halt new app rollout** if required schema state is unmet.
2. Check if the DB is up and whether any transactions are stuck/holding long locks.
3. Read migration logs and version ledger without printing secrets.
4. Determine whether the task **committed, rolled back, or partially applied**.
5. If possible, fix forward with a **new migration** or an idempotent retry per documentation.
6. If recovery is needed, use a verified backup/restore rather than blindly deleting volumes.
7. Open the application gate only when verification passes and the schema is compatible with running versions.

Never run `docker compose down -v`, `docker volume rm`, or delete `schema_migrations` as a trick to "reset migrations." Such actions can lose real data or corrupt applied history.

## 12. Alternatives and Trade-offs

### 12.1. Migration in the API Entrypoint

Best suited when the app is simple, runs a single instance, and the migration tool enforces locks/idempotency; also common for certain frameworks or short-lived test environments.

Risks: scaling multiple replicas, app restarts triggering migrations, harder privilege separation and dedicated observability. If used, at minimum **abort app startup on non-zero migration exits**, set appropriate startup timeouts, and prevent uncoordinated DDL across replicas.

### 12.2. One-Off Service in the Compose Graph

Best suited for local/dev/integration-test stacks where `app` strictly **needs migrations to pass before starting**, and you want the complete startup order expressed directly in Compose.

Strengths: clear dependency graph and reproducible from the Compose file. Limits: you must manage whether each release reruns the job; modifying SQL files does not guarantee an exited job container gets recreated.

### 12.3. Pipeline Invoking `migrate` Separately

Best suited for multi-environment deployments needing approvals/backups, isolated logs, and rollouts gated strictly on exit 0. Deployment and migration permissions can be separated from runtime APIs.

Strengths: full control over timing, retries, traffic cutover, and auditing. Limits: if someone bypasses the pipeline and runs `docker compose up -d app` directly, Compose will not know whether migrations ran; add schema compatibility checks in the app or enforce deployment controls.

### 12.4. Init/Pre-Start Hooks, Newer Job Models, or Dedicated Orchestrators

Newer Compose versions and orchestrators may offer native **pre-start/init/job** primitives. Use them only when **your project's versions and environment support them**. For this lesson's goals, an exiting migration service or `docker compose run --rm` remains an easy-to-understand, broadly compatible Compose V2 model.

In Kubernetes, migrations may use Jobs or init containers, though pod lifecycle/rollout semantics differ from Compose. Do not assume "migration job succeeded so every instance is safe" transfers directly across orchestrators without inspecting routing, concurrency, and readiness.

## 13. Pre-Deployment Checklist for One-Off Migrations

1. **What kind of change is it?** Bootstrap, schema migration, backfill, or seed?
2. **Does the database already hold data?** Do not rely on `/docker-entrypoint-initdb.d` to update existing clusters.
3. **One or multiple app replicas?** Do migrations need separation from the entrypoint to avoid contention?
4. **Pick one clear orchestration model:** graph `service_completed_successfully` or pipeline `run --rm` — avoid unintended double runs.
5. **Is DB readiness checked?** `service_healthy` or dedicated wait; do not confuse with schema readiness.
6. **Does the job use the right image/tool?** Correct `psql`/driver and release-matching migration scripts?
7. **Does the job return non-zero on error?** `ON_ERROR_STOP` or equivalent behavior; CI fails properly.
8. **Is there a version ledger and lock?** Handles retries, concurrency, and checksums per tool.
9. **Can the migration roll back?** Evaluate transactions, locks, partial failures, and restore options.
10. **Is the schema compatible with old/new apps?** Apply expand/contract during phased rollouts.
11. **Are privileges and secrets separated?** Migrator has only needed DDL; app is not superuser.
12. **Are tested backups/restores available?** Especially for destructive DDL or large backfills.
13. **Is there post-migration verification?** Check schema version, queries, constraints, and business logic.
14. **Protect named volumes** on failure; never use `down -v` as a retry step.
15. **Targeting the right Docker Engine/project/database?** Verify context, DB name, and external connectivity before altering data.

## 14. Self-Check Exercises

### Question 1 — Entrypoint Migrations Under Scale

An API runs 3 replicas; each replica runs `alembic upgrade head` before serving HTTP. Why consider a separate job?

**Answer:** Three replicas can execute migrations concurrently, causing lock/DDL conflicts or out-of-schedule reruns. A dedicated job provides an exit code, bounded execution, and separated privileges, cleanly placed before rollout. Version tracking/locks and idempotency are still needed.

### Question 2 — Init Scripts vs Migrations

You mount `./sql:/docker-entrypoint-initdb.d` to PostgreSQL with a named volume already containing a cluster. After adding `002_add_column.sql` and recreating the DB, will the script auto-run?

**Answer:** Normally **no**. Image init scripts run when the data directory is uninitialized. Updating schemas on existing DBs requires a dedicated versioned migration mechanism; do not delete volumes to force init.

### Question 3 — `service_healthy` and `service_completed_successfully`

The migrator needs the DB accepting connections, and the API must start only after the migrator exits 0. Which two conditions should be used?

**Answer:** `migrate depends_on db: condition: service_healthy`, and `api depends_on migrate: condition: service_completed_successfully`.

### Question 4 — Fake Exit Code 0

A job runs two SQL statements; the second errors, yet the shell prints `done` and exits 0. Will Compose block the app?

**Answer:** **No**, because `service_completed_successfully` checks process success/exit code. Use migration tools that propagate errors properly and `psql -v ON_ERROR_STOP=1`; never swallow exceptions.

### Question 5 — Should `restart: always` Be Used?

A `migrate` service completes and exits 0. Is `restart: always` suitable for a one-off job?

**Answer:** No. The Engine can restart the job after exit, causing an endless execution loop. Usually set `restart: "no"` and let CI/operators decide on retries.

### Question 6 — Does `run --rm` Delete DB Data?

`docker compose run --rm migrate` finishes. Does it delete PostgreSQL's named volume?

**Answer:** No. `--rm` removes the migrator's one-off container, not `db_data`. Committed SQL changes remain in the DB.

### Question 7 — Editing Migration File `001` After It Already Ran

The DB has `schema_migrations.version='001_init'`. You edit file `001` and run again. Does the demo script automatically run the new DDL?

**Answer:** No. It checks the ledger to skip already-applied versions. With real tools, modifying a released migration also triggers checksum mismatch errors. Create a new migration version and compatibility plan.

### Question 8 — Why Check DB Privileges Beyond `pg_isready`?

`pg_isready` succeeds, yet the migrator fails on `CREATE TABLE`. Is there a contradiction?

**Answer:** No. `pg_isready` only reports the server accepts connections; it does not verify actual DDL privileges. Test queries/DDL using the real migrator connection and role.

### Question 9 — Overlapping Pipeline and Dependency Gate

CI runs `docker compose run --rm migrate` successfully and then runs `docker compose up -d api`. Yet `api` still declares `depends_on migrate: service_completed_successfully`. What can happen?

**Answer:** `run --rm` creates a one-off container, which does not mean the `migrate` service in the `up` graph is satisfied. Compose may recreate/rerun `migrate` to satisfy the dependency. Pick one orchestration model rather than mixing external runs with graph gates.

### Question 10 — Two Projects Sharing an External DB

Two CI jobs have different project names yet point to the same external database. Does changing `-p` prevent migration contention?

**Answer:** No. Project names isolate Compose resources per Engine, not a shared external schema. Use database-level serialization, migration locks, and release coordination.

### Question 11 — Rolling Back the Application Image

A migration dropped a column that the previous app version still used. You roll back to the old app image. Will the system definitely work?

**Answer:** No. The database/schema has changed and rolling back the image does not restore dropped columns/data. You need backward compatibility, expand/contract, backups, and roll-forward/restore strategies.

### Question 12 — When Not to Block Startup with a Backfill

A backfill may take 6 hours, while the new app can run safely on un-backfilled data with fallback logic. Should the entire backfill be a hard startup dependency for the API?

**Answer:** Not necessarily. Split short schema migrations from a long checkpointed backfill, run the app in a compatible state, and enable features/constraints only once data verification completes.

---

## References

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose services: depends_on and service_completed_successfully](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Docs — docker compose run, --rm, --no-deps](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose volumes and data lifecycle](https://docs.docker.com/reference/compose-file/volumes/)
- [PostgreSQL official image — note on /docker-entrypoint-initdb.d running only on fresh DBs](https://github.com/docker-library/docs/blob/master/postgres/README.md)
- [PostgreSQL Docs — psql and ON_ERROR_STOP](https://www.postgresql.org/docs/current/app-psql.html)
- [PostgreSQL Docs — Explicit locking and advisory locks](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL Docs — Transaction control](https://www.postgresql.org/docs/current/tutorial-transactions.html)

**Key Takeaways:** when migrations are a prerequisite for a new application version to run, consider a **one-off migrator with an exit code** instead of letting every API replica mutate schemas on startup. In Compose, you can use **`db: service_healthy → migrate → app: service_completed_successfully`**, or have a pipeline run **`docker compose run --rm migrate`** before rolling out the app. Choose **one clear orchestration model**, control versions/locks/idempotency, apply proper secrets and DB privileges, verify schemas post-migration, and **keep named volumes safe**. Separating the job improves observability, yet does not replace transactions, schema compatibility strategies, or backups/rollbacks.
