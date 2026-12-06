# Coordinating Successful Migrations Before Application Startup

Within the **Database and Initialization** chapter of module **DEVOPS_DOCKER_COMPOSE**, simply starting the database before the application is not enough. A PostgreSQL container may already be running and accepting connections while the tables, indexes, privileges, or schema version required by the API do not yet exist. If multiple services in a stack start without a gate, the application can hit errors like `relation "tasks" does not exist`, read an outdated structure, or write against an un-updated schema.

Proper coordination separates three milestones:

1. **Database ready to accept connections** per healthcheck.
2. **Migration completed successfully**, confirmed by the migration process exiting with **exit code 0**.
3. **Only then does the application start**, verifying the business preconditions it genuinely requires.

Docker Compose expresses this ordering using **long-syntax `depends_on`**, combining **`condition: service_healthy`** for the database and **`condition: service_completed_successfully`** for a finite migration job. This lesson builds a runnable lab with PostgreSQL, a container running `psql` for migrations, a container acting as an application reading the schema, a named volume, a network, a healthcheck, and a file-backed secret. Afterward, we induce a migration failure, analyze restart/recreate behavior, examine persistent data issues, and review safe CI/deployment organization.

## 1. What Is a Migration and Why Does It Need a Separate Step?

A **database migration** is a controlled set of schema or data changes, such as creating tables, adding indexes, adding columns, transforming existing data, or updating a version-tracking table. It is distinct from simply starting a database server.

A simple lifecycle:

```mermaid
flowchart LR
    A["db: PostgreSQL starts"] --> B{"db healthy?"}
    B -->|"Yes"| C["migrate: runs versioned SQL"]
    C --> D{"Exit code 0?"}
    D -->|"Yes"| E["app: starts and reads schema"]
    B -->|"Not yet"| F["Wait / check db healthcheck"]
    D -->|"No"| G["Block app startup, investigate error"]
```

If the backend requires table `public.tasks` yet only declares:

```yaml
services:
  db:
    image: postgres:16-alpine

  app:
    image: example.invalid/team/api:dev
    depends_on:
      - db
```

then short-form `depends_on` only requests **starting `db` before `app`**. It **does not guarantee the DB is accepting connections**, much less that table `tasks` exists. The example above only illustrates syntax: `example.invalid` is a placeholder and the database lacks required environment variables to run.

### Three Concepts Not to Conflate

| Milestone | Verifiable Signal | Cannot Yet Be Inferred |
|---|---|---|
| **Container started** | Docker reports container as `running`. | PostgreSQL is accepting connections. |
| **Database healthy** | A healthcheck such as `pg_isready` succeeds on the real endpoint. | Schema/seed data and migrations are valid. |
| **Migration completed successfully** | The migration job exits with **exit code 0** after the migration tool confirms success. | All application features work; the app still needs self-checks and runtime retries. |

**Note:** `pg_isready` checks whether PostgreSQL can accept connections, not whether schemas, credentials, or business privileges pass integration testing. Confirming a new table exists requires querying via SQL or an appropriate migration tool.

## 2. Three `depends_on` Conditions to Understand Precisely

Docker Compose provides common conditions under long-syntax `depends_on`:

```yaml
services:
  db:
    image: postgres:16-alpine
    # Full DB and healthcheck settings appear in the lab.

  migrate:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    # Runs a finite task: exits 0 on success.

  app:
    image: example.invalid/team/app:dev
    depends_on:
      migrate:
        condition: service_completed_successfully
```

This snippet **merely shows the dependency graph** and is not yet a runnable Compose file. The complete file in Section 4 adds user/database/secret settings, migration script, network, and volume.

| `condition` | What Does Compose Wait For? | When to Choose It? |
|---|---|---|
| `service_started` | Dependency has been started. | Dependent retries on its own or only needs basic start ordering. |
| `service_healthy` | Dependency has a healthcheck and reached `healthy`. | Wait for DB to accept connections before migrating. |
| `service_completed_successfully` | Dependency is a finite task that **exited with code 0**. | Wait for a migration/init job to finish cleanly before starting the app. |

**A migration job must genuinely terminate.** If you place migrations in a container that runs `psql` and then keeps the process alive forever with `sleep infinity`, it will never satisfy `service_completed_successfully`. Conversely, **do not apply `service_completed_successfully` to the database**: a database is normally a long-running service, not a job expected to exit 0.

If the migration exits with a non-zero code, Compose will not consider the completion condition satisfied to start waiting dependents. CLI output, error messages, and dependent container states can vary across CLI versions; verify with `ps` and `logs` rather than relying on a fixed error string.

## 3. Lab: `db healthy` → `migration exit 0` → `app runs`

We build three services sharing a Docker network:

- **`db`** runs PostgreSQL, using named volume `pg_data` and a healthcheck targeting the **internal TCP loopback address**.
- **`migrate`** uses the PostgreSQL image containing `psql`, mounts the SQL directory read-only, runs the migration once, and **exits**. It starts only after `db` becomes healthy.
- **`app`** uses `psql` inside the PostgreSQL image to **simulate a backend startup entrypoint**: verifying the version table and data table, logging `APP_SCHEMA_VERIFIED`, and staying alive for observation. It starts only once `migrate` completes successfully.

**Simulation scope:** `app` here is a **startup-order demonstration harness**, not a full HTTP API. A real application replaces it with your project's API/worker image implementing real startup checks, healthchecks, DB queries, and error handling. Reusing `postgres:16-alpine` for the DB, migration job, and harness avoids building custom images or installing clients at runtime.

### 3.1. Prepare the Project Structure

Create files under `migration-gate-lab`:

```text
migration-gate-lab/
├── compose.yaml
├── migrations/
│   └── 001_create_tasks.sql
└── secrets/
    └── db_password.txt
```

**`secrets/db_password.txt` is strictly for the lab**. Put a dummy password **never reused in any real system**, such as `local-demo-change-me`. On Linux/macOS with Bash:

```bash
mkdir -p migrations secrets
printf '%s\n' 'local-demo-change-me' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

On Windows, create the file with an editor or suitable tool and restrict host file permissions; verify encoding/line endings to avoid unintended characters. The file content is **only the password value**, not a `POSTGRES_PASSWORD=...` line. If Compose/Docker runs with user namespaces or custom file sharing, check bind-backed secret read permissions at runtime.

Add `secrets/` to the repository's `.gitignore` if storing the lab in Git, keeping in mind `.gitignore` **does not purge files already committed**. In production, use a secret store and least-privilege access; local Compose file-backed secrets **do not encrypt the host source file automatically**.

### 3.2. Write Transactional, Version-Tracked Migration SQL

Contents of `migrations/001_create_tasks.sql`:

```sql
BEGIN;

CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.tasks (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO public.schema_migrations (version)
VALUES ('001_create_tasks')
ON CONFLICT (version) DO NOTHING;

COMMIT;
```

How to read the file:

1. `BEGIN` and `COMMIT` wrap the **lab's** DDL/DML statements in one PostgreSQL transaction. If an error aborts the transaction before `COMMIT`, uncommitted changes are not saved.
2. `CREATE TABLE IF NOT EXISTS` allows re-running the same script in the lab without failing on an **already-existing** table.
3. `schema_migrations` acts as a **simple milestone marker** so the app knows version `001_create_tasks` was recorded.
4. `INSERT ... ON CONFLICT DO NOTHING` avoids duplicate-key errors on the version row when re-run.

**Pedagogical warning:** This is a **minimal illustration**, not a full migration framework. `IF NOT EXISTS` **does not verify that an existing table's columns match expectations**; upgrading schemas across multiple versions requires dedicated tooling managing ordering, checksums, locks, applied migration history, transactional boundaries, and proper rollbacks. Never rewrite an already-applied migration and assume the old version means the same thing.

For PostgreSQL changes not permitted inside a regular transaction or very large data operations, split migrations and plan safely; do not blindly apply `BEGIN ... COMMIT` to every DDL operation.

### 3.3. Write the Complete `compose.yaml` File

```yaml
name: migration-gate-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 10s
    networks:
      - data_net

  migrate:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: appuser
      PGDATABASE: appdb
    secrets:
      - db_password
    volumes:
      - type: bind
        source: ./migrations
        target: /migrations
        read_only: true
        bind:
          create_host_path: false
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        echo "MIGRATE_BEGIN"
        psql -X -v ON_ERROR_STOP=1 -f /migrations/001_create_tasks.sql
        echo "MIGRATE_SUCCESS"
    restart: "no"
    networks:
      - data_net

  app:
    image: postgres:16-alpine
    depends_on:
      migrate:
        condition: service_completed_successfully
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: appuser
      PGDATABASE: appdb
    secrets:
      - db_password
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        applied="$$(psql -X -At -v ON_ERROR_STOP=1 -c "SELECT COUNT(*) FROM public.schema_migrations WHERE version = '001_create_tasks';")"
        [ "$$applied" = 1 ] || { echo "APP_FAIL: missing migration" >&2; exit 1; }
        task_count="$$(psql -X -At -v ON_ERROR_STOP=1 -c "SELECT COUNT(*) FROM public.tasks;")"
        echo "APP_SCHEMA_VERIFIED task_count=$$task_count"
        trap 'echo "APP_STOP"; exit 0' TERM INT
        while :; do sleep 30 & wait $$!; done
    restart: unless-stopped
    networks:
      - data_net

volumes:
  pg_data:

networks:
  data_net:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Shell mechanics note:** `migrate` and `app` override the PostgreSQL image `entrypoint` to run `/bin/sh -ec` as client processes, **not starting a PostgreSQL server in these two services**. Only `db` runs the database server. With `command` specified as a single YAML block scalar item, the entire script is passed as **one argument** to `sh -c`.

### 3.4. Explaining Easily Confused Lines

| Component | Effect | Limitation to Understand |
|---|---|---|
| `db.healthcheck` using `pg_isready -h 127.0.0.1` | Checks PostgreSQL accepts TCP connections **from inside the `db` container**. | Does not verify schemas or `appuser` privileges per table. |
| `migrate.depends_on.db.condition: service_healthy` | Job starts only after DB is healthy during stack startup. | DB can still drop afterward; `psql` still needs error handling. |
| `migrate.entrypoint: ["/bin/sh","-ec"]` | Runs script, stops on failing commands per `-e`, avoids turning the job into an endless server. | Shell `-e` has exceptions; `psql` must still enable `ON_ERROR_STOP=1`. |
| `psql -X -v ON_ERROR_STOP=1 -f ...` | Runs SQL file and returns non-zero on SQL errors without being affected by personal `psqlrc`. | Only ensures exit code reflects `psql`; does not replace a migration manager. |
| `restart: "no"` on `migrate` | Job exits and stays stopped for Compose inspection; does not auto-loop on failure. | Failed jobs require fixing and deliberate rerunning, not infinite restarts. |
| `app.depends_on.migrate.condition: service_completed_successfully` | App starts only after migration finishes **successfully**. | Does not monitor schema changes occurring after the app is already running. |
| `POSTGRES_PASSWORD_FILE` | PostgreSQL entrypoint reads the secret file instead of a plaintext YAML literal. | Host source file still needs protection; auth data in PGDATA has its own lifecycle. |
| `PGPASSWORD="$$(cat ...)"` | Script reads secret inside container; `$$` keeps `$` for the runtime shell. | `PGPASSWORD` enters the process environment after export; convenient for labs, while production should minimize exposure. |
| `pg_data:/var/lib/postgresql/data` | Named volume preserves PGDATA across normal recreate/down. | `down --volumes` can delete data; never use it just to rerun migrations. |
| No `ports:` on `db` | Services on `data_net` connect via `db:5432`. | Publish a host port only if genuinely needed and properly secured. |

**Why `$$` inside Compose scripts?** Compose interpolates values containing `$` before containers launch. Inside `command`, writing `$$(cat /run/secrets/db_password)` makes Docker Compose pass `$(cat /run/secrets/db_password)` to the shell **inside the container**. Likewise `$$applied` and `$$!` become `$applied` and `$!` at runtime. Writing `$applied` directly in YAML causes Compose to try interpolating from the CLI host environment or replace it with an empty string.

The SQL file is bind-mounted **read-only** from the host. If the path is wrong or `001_create_tasks.sql` is missing, the migration job fails; never let Docker auto-create an empty host directory to mask path errors.

## 4. Starting the Stack and Verifying Migration Completion

### 4.1. Check Configuration and Images First

In the directory containing `compose.yaml`, `migrations/001_create_tasks.sql`, and `secrets/db_password.txt`:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose pull
```

`config --quiet` checks that the Compose model parses cleanly; **it does not guarantee** database login works or SQL is valid. `pull` pre-downloads images so download time does not skew startup order observation.

**Secret note:** `docker compose config` should not be dumped verbatim into public logs when projects hold sensitive variables/paths. In this lab, the secret filename may appear even though its contents are not embedded directly in YAML.

### 4.2. Bring Up the Stack

```bash
docker compose up -d
docker compose ps --all
docker compose logs --timestamps --tail=100 db migrate app
```

Expected outcome on a successful run:

- `db` is `running` with health `healthy`.
- `migrate` is a container that **completed successfully** with exit code 0; **it does not stay running**.
- `app` is `running` after migration; `app` logs show `APP_SCHEMA_VERIFIED task_count=0` when the table is empty.
- `migrate` logs contain `MIGRATE_BEGIN`, SQL output, and `MIGRATE_SUCCESS`.

Exact log timestamps depend on PostgreSQL initialization speed and machine performance. **Do not assert that `app` always logs within a fixed number of seconds.** Compare timestamps and statuses instead.

To inspect individually:

```bash
docker compose logs migrate
docker compose logs app
docker compose ps --all
```

Do not mistake `migrate` in **`exited (0)`** state for a crash. This is a finite job designed to finish.

### 4.3. Verify Actual Schema and Version in the DB

Once the DB is healthy, run `psql` from the **`app` container** (which already has `PGHOST`/`PGUSER`/`PGDATABASE` set) for further verification:

```bash
docker compose exec app sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; psql -X -v ON_ERROR_STOP=1 -c "\dt public.*"'

docker compose exec app sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; psql -X -v ON_ERROR_STOP=1 -c "SELECT version, applied_at FROM public.schema_migrations;"'
```

Run these only in a lab with no sensitive data; if output contains private details, do not paste into public logs/issues. Expected output lists `schema_migrations`, `tasks`, and version `001_create_tasks`.

You can insert a test record via the connection from `app`:

```bash
docker compose exec app sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; psql -X -v ON_ERROR_STOP=1 -c "INSERT INTO public.tasks(title) VALUES ('\''learn-compose'\'');"'
```

If your shell/terminal does not support the Bash quoting above, open an interactive shell via `docker compose exec app sh` and enter the `psql` command with the appropriate SQL value. In production, all dynamic user input in applications must use **parameterized queries**, never string concatenation into SQL.

### 4.4. Explaining Order by Timestamp

```mermaid
sequenceDiagram
    participant C as Compose
    participant D as db / PostgreSQL
    participant M as migrate / psql
    participant A as app / verifier
    C->>D: Start db
    D-->>C: Healthcheck healthy
    C->>M: Start migrate
    M->>D: Execute SQL transaction
    D-->>M: SQL succeeds
    M-->>C: Exit code 0
    C->>A: Start app
    A->>D: SELECT schema_migrations and tasks
    D-->>A: Return results
    A-->>C: APP_SCHEMA_VERIFIED (app keeps running)
```

The goal is not "migrations run as fast as possible," but establishing a **reliable gate** before applications touch a new schema.

## 5. When Migration Fails: Block the App and Preserve Evidence

A migration can fail due to invalid SQL, bad credentials, an unexpected existing schema, missing privileges, DB disconnection, or a full disk/volume. **Never turn that failure into exit code 0** just so Compose starts the app.

### 5.1. Induce a Controlled Failure

In an **isolated lab environment with no data to preserve**, edit `migrations/001_create_tasks.sql` by adding an intentionally failing SQL statement **right before `COMMIT;`**:

```sql
SELECT 1 / 0;
COMMIT;
```

Keep `BEGIN;` and the statements above unchanged. This snippet is the **end-of-file edit to trigger failure**, not a standalone valid migration file. Because `SELECT 1 / 0` errors inside the transaction, `psql -v ON_ERROR_STOP=1` must abort with an error code rather than printing `MIGRATE_SUCCESS`.

To observe from a clean container lifecycle, stop and remove **containers/networks** while keeping the data volume:

```bash
docker compose down
docker compose up -d
docker compose ps --all
docker compose logs --tail=100 migrate app
```

Expected outcome:

- `db` starts and becomes healthy.
- `migrate` errors and exits **non-zero**.
- Service `app` in this new startup **cannot pass** `service_completed_successfully`.
- `docker compose up -d` may exit non-zero or report dependency failure depending on CLI version; always inspect actual statuses/logs.

If the database volume already held tables from an earlier successful migration, **do not assume table creation "rolled back the entire database"**: the failed transaction only rolled back uncommitted statements from the current run, leaving previously committed structures intact.

**Never introduce this failing SQL into an environment with real data.** Test only inside an isolated lab project after confirming the active Docker context and project.

### 5.2. Fix the Migration and Re-Run

Delete the `SELECT 1 / 0;` line and verify the file matches its valid form. Run a clean container lifecycle:

```bash
docker compose down
docker compose config --quiet
docker compose up -d
docker compose logs --tail=100 migrate app
docker compose ps --all
```

On this new run, the migration job can exit 0 and `app` starts.

Because the SQL is **bind-mounted**, modifying host file contents is not necessarily treated by Compose as a **container configuration change**; an already-exited migration container **does not automatically rerun simply because you edited the file**. You must trigger the job explicitly in a controlled way. In the lab, `down` then `up` is easy to observe; in production, use explicit migration orchestration without casually tearing down databases.

### 5.3. Why Never Write `|| true`?

This is an **anti-pattern not to use**:

```sh
psql -f /migrations/001_create_tasks.sql || true
echo "migration done"
```

Even when `psql` fails, `true` lets the shell continue and exit with code 0. Compose will think the migration **succeeded** even though the schema is broken.

A safer pattern:

```sh
set -e
psql -X -v ON_ERROR_STOP=1 -f /migrations/001_create_tasks.sql
echo "MIGRATE_SUCCESS"
```

When handling errors for retries, ensure the **final outcome accurately reflects success/failure**, cap retries, and log the cause without leaking secrets. Never unconditionally turn DDL errors into "ignored."

## 6. Why `initdb.d` Cannot Replace Repeatable Migrations

The official PostgreSQL image runs initialization scripts in `/docker-entrypoint-initdb.d` when the **data directory is fresh / lacks a DB cluster**. This is great for preparing initial state on an empty volume, but it is not a reliable migration mechanism for later updates.

| Scenario | `/docker-entrypoint-initdb.d` Scripts | Standalone Migration Job |
|---|---|---|
| Fresh PGDATA, uninitialized DB | Executed during entrypoint init phase. | Can run after DB is healthy if orchestrated. |
| PGDATA already has data from earlier runs | Normally **does not re-run** init scripts. | Can run per pipeline/migration policy, tracking applied versions. |
| Upgrading schema from version N to N+1 | Unsuitable if expecting init scripts to replay on old volume. | Uses versioned migrations, error checks, and rollback/recovery. |
| Persisting data across `down`/`up` | Relies on named volume and DB engine. | Also relies on volume; job does not own DB files. |
| Running multiple app versions concurrently | Does not handle schema compatibility strategy. | Still requires backward compatibility, serialization, and coordination. |

Furthermore, changing `POSTGRES_DB`, `POSTGRES_USER`, or `POSTGRES_PASSWORD_FILE` in Compose **does not automatically modify an existing DB cluster**. These PostgreSQL init variables apply primarily when creating the cluster the first time; operators must manage existing users, databases, password rotation, or schema changes via proper operations.

**Never delete volumes to "force `initdb.d` to re-run" in environments with data worth keeping.** `docker compose down --volumes` can destroy the lab/project's PGDATA; in production, that causes severe data loss without verified backup/restore.

## 7. Reruns, Idempotency, and Versioning: The Hard Part of Real Migrations

A well-engineered migration workflow typically requires:

- **Tracking applied versions** so unsafe steps are not executed twice.
- **Detecting modified historical migrations** via checksums or migration-tool history checks.
- **Enforcing ordering:** version N must finish before version N+1 is applied.
- **Transaction control** where the DB supports it, plus recovery plans for non-transactional changes.
- **Preserving true errors:** when migration fails, never emit "completed successfully."
- **Concurrency control:** prevent two runners from upgrading the schema simultaneously using locks, leader orchestration, or lock-safe migration tools.
- **Compatibility between old and new app versions:** follow the expand–migrate–contract pattern during rolling updates.

### `IF NOT EXISTS` Is Not Enough for Production

Lab example:

```sql
CREATE TABLE IF NOT EXISTS public.tasks (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL
);
```

If `tasks` already exists with a different structure than expected, PostgreSQL simply skips table creation; **it does not verify** that columns, types, or constraints match. Therefore, never use `IF NOT EXISTS` as a substitute for a versioned migration framework such as Flyway, Liquibase, Alembic, or your ecosystem's standard tool.

### A One-Off Job per Deployment Does Not Mean Compose Always Re-Runs It

`depends_on: condition: service_completed_successfully` describes a **startup condition** within a Compose orchestration pass. It **does not define a per-release scheduled migration system**. In some states, an already **`exited (0)`** `migrate` container may be reused by Compose on subsequent `up` calls, or recreated depending on config/command/version changes; do not treat `up -d` as a guarantee that a new migration runs on every deploy.

A real deployment workflow can split stages:

1. Deliver the new release's migration image/code to the environment.
2. Execute a controlled **migration runner**, wait for exit code 0, and record audit/version state.
3. If migration fails, **do not** proceed with rolling out the app release expecting the new schema.
4. If successful, deploy/update the application according to the compatibility plan.
5. Monitor metrics, logs, and execute app/DB rollback per the tested strategy.

`docker compose run --rm migrate` can execute a one-off migration job in appropriate environments, but keep in mind it may start dependencies; if you subsequently run `up app` against a dependency graph containing `migrate`, Compose may inspect or rerun `migrate` depending on current container state. **Do not chain the two steps mechanically**; design stages, Compose/override files, version tables, and migration locks so reruns are safe and verified.

## 8. Notes on Credentials, Networking, Storage, and Healthchecks

### 8.1. Role-Appropriate Secrets, Never Print Passwords

The lab uses one secret file `./secrets/db_password.txt` across all three services:

- `db` reads it via the PostgreSQL image's `POSTGRES_PASSWORD_FILE`.
- `migrate` and `app` read `/run/secrets/db_password` and export `PGPASSWORD` for `psql`.
- The secret **never appears literally** in `compose.yaml` or SQL statements.

This illustrates local Compose usage. In real operations, separate DB privileges between a **migration role** (allowed DDL) and an **application role** (minimal DML privileges), avoid root inside containers, and consider `.pgpass` with `0600` permissions or a suitable secret store/runtime credential mechanism. Exporting `PGPASSWORD` still exposes the password in the process environment; do not treat it as an airtight security model.

**Never add `set -x` to shells handling secrets**, as it can print commands and values to logs. Never print `PGPASSWORD`, never commit secret files, never share unredacted credential output, and never reuse lab passwords elsewhere.

### 8.2. Network and Ports

All three containers share `data_net`, so clients reach PostgreSQL at `db:5432`:

```text
migrate → db:5432
app     → db:5432
```

The name `db` is resolved by Docker DNS on the Compose network. `localhost` inside `app` is the `app` container itself, not the database. You do not need `ports: "5432:5432"` just for `migrate`/`app` to connect to the DB; publishing the database to the host increases attack surface.

### 8.3. The Named Volume Belongs to the DB, Not the Migration Job

`pg_data:/var/lib/postgresql/data` attaches to **`db`**. The `migrate` container does not need PGDATA mounted and **should never directly modify PostgreSQL files on the volume**. All schema changes must go through the SQL/client protocol and proper transactions, avoiding corrupting data while the database server is running.

`docker compose down` preserves named volumes by default. If you need to test migrations against a **completely fresh database**, use a **separate lab project name** or intentionally spin up a new DB environment rather than habitually deleting an existing project's volume.

### 8.4. DB Healthy ≠ Migration Success, App Running ≠ App Ready

`pg_isready` can succeed even when the role lacks DDL privileges, the SQL file has errors, or the schema version is wrong. Conversely, migration exiting 0 only proves **that job** passed its own criteria; a web app can still fail due to another secret, an unready cache, or an unbound port.

For real applications, add an **application healthcheck/readiness endpoint** confirming the app itself initialized properly. A CI pipeline can use `docker compose up --wait` if supported by the CLI, **but do not confuse it with `service_completed_successfully`** and verify how your CLI handles exited one-off jobs in the stack. Business-logic tests still need to run separately afterward.

## 9. Diagnosing Why the App Did Not Start

Start with configuration, status, and logs:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose ps --all
docker compose logs --timestamps --tail=100 db
docker compose logs --timestamps --tail=100 migrate
docker compose logs --timestamps --tail=100 app
```

| Symptom | Likely Cause | Action |
|---|---|---|
| `db` running yet health `starting`/`unhealthy` | DB still initializing, PGDATA error, wrong credentials/volume permissions, or broken healthcheck. | Inspect `logs db`, `pg_isready`, and init duration. |
| `migrate` never started | `db` not healthy yet or broken dependency graph. | Check `depends_on`, healthcheck, and network. |
| `migrate` exited non-zero without `MIGRATE_SUCCESS` | SQL error, wrong privileges, missing SQL file, wrong password, or lost TCP connection. | Read logs, check `ON_ERROR_STOP=1`, source mount, and role. |
| `migrate` `exited (0)` | **Expected state** for a one-off migration. | Check logs/SQL version, then verify whether `app` started. |
| `app` stays stopped after migration fails | `service_completed_successfully` unmet; Compose blocks dependent. | Fix migration; never remove the gate or mask with `|| true`. |
| `app` starts then exits with error | App cannot query schema, wrong secret, or DB disconnected post-migration. | Read `logs app`, inspect SQL and runtime retry logic. |
| `psql` reports `relation does not exist` | SQL file did not run, ran on wrong database/schema, or wrong migration version. | Verify `PGDATABASE`/`search_path`, version table, and migration logs. |
| `permission denied` reading secret | Host file permissions, Docker Desktop/remote Engine sharing, or container user cannot read mount. | Check file-backed secret/Engine configuration and restrict permissions properly. |
| `pg_data` keeps old data despite editing `POSTGRES_DB` | Postgres init variables do not re-apply to existing clusters. | Manage existing users/DBs via SQL/migrations; never delete volumes to force init. |
| After editing SQL, `up` does not re-run job | Job already exited and container config didn't change; bind-mounted file edit alone does not force rerun. | Explicitly structure migration stage/job recreation after assessing impact. |
| Two CI migration jobs hit same DB | Race condition, lock timeout, or schema conflict. | Use lock-aware migration tools and serialize per runner/deployment path. |

### Separating Connection, SQL, and Startup-Order Errors

- **Connection refused/timeout:** DB not accepting TCP yet, wrong network, remote Docker context, or firewall/routing issue.
- **Authentication failed:** Wrong secret/role/credentials, not a DNS error.
- **Permission denied for schema:** Migration role lacks DDL privileges; do not escalate runtime app privileges to work around this.
- **Relation does not exist:** Schema not created, migration ran on wrong DB/schema, or incompatible version.
- **Job exited 0 yet app fails:** Migration tool may have returned false success, lacked assertions/checksums, or app expects a different version; investigate further.

**Never "fix" mistakes by deleting volumes or removing `depends_on`.** The migration gate is surfacing bugs early; resolve the root cause before letting the app run against an unknown schema state.

## 10. CI and Deployment: Safer Than a Lucky `up`

An integration-test pipeline can use Compose to spin up an isolated DB per job:

```bash
docker compose -p ci-migration-example config --quiet
docker compose -p ci-migration-example up -d
docker compose -p ci-migration-example ps --all
docker compose -p ci-migration-example logs --tail=100 migrate app
```

**These are illustrative steps**, omitting runner exit-code assertions, bounded readiness waits, integration test execution, and failure cleanup. Real CI needs:

1. **A unique project name per job**, used consistently across `config`, `up`, `logs`, tests, and `down`.
2. **Separate test secrets**, never using production credentials or logging secrets.
3. **Meaningful healthchecks**, waiting for migration success before app startup.
4. **Timeouts/cancellation on hangs**, avoiding pipelines waiting indefinitely on migration jobs.
5. **Verifying real outcomes:** app logs/readiness, schema-version SQL checks, and functional tests; never assume `up -d` returning control means everything passed.
6. **Collecting logs on failure** without exposing sensitive data.
7. **Always-run cleanup** via `finally` or `after_script` even when migrations/tests fail.
8. **Optional short-term debug retention**, removing test projects/volumes per policy without touching other projects.

Example cleaning up an isolated CI project:

```bash
docker compose -p ci-migration-example down
```

This **retains named volumes by default**. In completely isolated CI, you may implement an explicit policy to prune test volumes after archiving needed artifacts, **never running `down --volumes` blindly** where important data could reside.

### Production: Phased Rollouts and Maintaining Compatibility

For databases with real data, migrations generally need to be decoupled from individual application replica startup. Specifically avoid letting multiple API replicas execute DDL inside their entrypoints.

A sound workflow can look like:

```text
Backup / verify recovery
        ↓
Verify compatibility between old app and new schema
        ↓
Single coordinated migration runner
        ↓
Verify exit code, version/checksum, and schema
        ↓
Update application version
        ↓
Readiness/integration smoke tests and monitoring
```

For breaking changes (dropping columns, changing types), plan **expand–migrate–contract** and feasible rollback/roll-forward paths. **Application rollback does not automatically roll back schema/data**; for destructive migrations, have verified backups and recovery runbooks. Never treat a simple SQL `COMMIT` as sufficient for every production database migration.

## 11. Hands-On Exercises and Self-Check Questions

**Exercise 1 — Three conditions.** Distinguish `service_started`, `service_healthy`, and `service_completed_successfully`. Why wait for `db` healthy before `migrate`, yet wait for `migrate` exit 0 before `app`?

**Exercise 2 — Reading the dependency graph.** In the stack, which service actually owns PGDATA? Which runs `psql` once and exits? Which acts as the app consuming the schema? Why is port 5432 not published to the host?

**Exercise 3 — Successful migration state.** Launch the lab and compare `docker compose ps --all` with timestamped logs. Why is `migrate` in `exited (0)` state the right outcome rather than a crashed service?

**Exercise 4 — SQL versioning.** Query `schema_migrations` and `tasks` with `psql`. Why is the `001_create_tasks` row useful? Does `CREATE TABLE IF NOT EXISTS` guarantee an existing table matches the expected structure?

**Exercise 5 — Failed migration.** Insert `SELECT 1 / 0` right before `COMMIT` in an isolated lab, recreate containers via `down`/`up -d`, and observe. What happens to the job exit code, `MIGRATE_SUCCESS` log, and app startup condition?

**Exercise 6 — Never mask errors.** Why is adding `|| true` after `psql` dangerous? Show which flags make both the shell and Compose detect true job failure.

**Exercise 7 — First-run init.** If you mount SQL into `/docker-entrypoint-initdb.d`, will it automatically re-run when the file changes and PostgreSQL already has a data volume? Why should you not delete volumes to update schemas?

**Exercise 8 — Secrets.** How do `POSTGRES_PASSWORD_FILE` and `PGPASSWORD` differ in the lab? If the host secret file has wrong read permissions, how do you diagnose without printing passwords to logs?

**Exercise 9 — Recreate/rerun.** A `migrate` job already exited 0; you edit the mounted SQL and run `docker compose up -d`. Why is that no guarantee the new migration runs? In real projects, what versioning/runner-stage setup is needed?

**Exercise 10 — Concurrent runs.** Two CI jobs or two API replicas run migrations against one DB simultaneously. What are the race/lock/schema-conflict risks? How do you serialize or use a migration tool safely?

**Exercise 11 — DB healthy yet app fails.** PostgreSQL `pg_isready` passes and migration exits 0, yet the app reports a missing column. What do you check regarding database/schema/`search_path`, version, and privileges? Why is a healthcheck insufficient to prove business correctness?

**Exercise 12 — Persistent data.** Insert a row into `tasks`, run `down` then `up -d`. Why does data survive? What would `down --volumes` do if this were a production PostgreSQL instance with real data?

**Exercise 13 — Production architecture.** Build a checklist for a breaking schema migration: backup, old/new app compatibility, migration versioning, single runner, locks, health/readiness, and rollback or roll-forward.

**Exercise 14 — Defining success.** After `up -d` finishes, what minimum evidence proves: (a) DB accepts TCP, (b) migration succeeded, (c) app started in order, and (d) business functionality actually works? Contrast reading logs manually with automated CI assertions.

### Controlled Lab Cleanup

Inside the `migration-gate-lab` directory:

```bash
docker compose down
```

This stops/removes project containers and networks while **keeping named volume `pg_data` by default**. `migrations/001_create_tasks.sql` and `secrets/db_password.txt` remain on the host — secure or clean up the lab password file per your workspace policy.

**Do not add `--volumes` merely to fix a migration or rerun containers.** When needing a fresh DB to test, create an isolated project and decide data lifecycles deliberately before deleting.

## 12. Key Takeaways

- **`db healthy` does not mean `schema ready`.** Use a meaningful healthcheck for the DB, then run migrations as a **finite job**.
- **`service_completed_successfully` is a vital gate:** the app starts only after migration exits 0; a non-zero exit must block the app, never masked with `|| true`.
- **Migrations need versioning, controlled repeatability, and concurrency handling.** `IF NOT EXISTS` or Compose running a job once does not replace a migration framework and release pipeline.
- **`/docker-entrypoint-initdb.d` is mainly for fresh PGDATA initialization**, not a migration system that replays on existing volumes.
- **Networks, healthchecks, named volumes, and secrets solve distinct parts** of the stack. Do not publish the DB unnecessarily, never log passwords, and never delete volumes to force schema updates.
- **Real deployments require controlled runners, timeouts, version checks, backups, and compatibility/rollback strategies.** `depends_on` describes startup order, not long-term schema and data administration.
