# Running Schema Changes Under Control Instead of Letting Every Replica Execute Them

## 1. Context: Three Application Replicas Should Not Mutate One Database Simultaneously

Suppose an order-management API runs under Docker Compose or a container orchestrator. To handle load, operations scales the API from one to three replicas, all sharing the same PostgreSQL database. If the image's startup command reads **"run migrations then start the server"**, all three replicas attempt to alter the schema at startup.

Example to **avoid as a default**:

```dockerfile
# Anti-pattern illustration: not a complete Dockerfile.
CMD ["sh", "-c", "alembic upgrade head && exec gunicorn app:app --bind 0.0.0.0:8080"]
```

Or in Compose:

```yaml
services:
  api:
    image: example/orders-api:1.0
    command:
      - sh
      - -c
      - "prisma migrate deploy && exec node server.js"
```

When running multiple replicas, **each container runs its own startup command**. One replica may be adding a column while another tries adding the exact same column and a third reads a half-migrated schema or blocks on locks. Depending on the database, migration tool, app version, and timing, migrations can fail, stall startup, delay traffic readiness, or disrupt active transactions.

The central principle of this lesson is:

> **Schema migration is a shared state mutation on the database, whereas each application replica is merely a load-serving process. Never bind a global state mutation into the startup lifecycle of every replica.**

This lesson belongs to the **Application Containerization** chapter of module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. It connects Docker Engine, images/containers, Dockerfiles, BuildKit, Compose, networking, volumes, resource controls, security, and release operations.

After this lesson, you will be able to:

1. Explain why running migrations inside `ENTRYPOINT`/`CMD` of every replica creates race conditions and risks during autoscaling or restarts.
2. Distinguish **building images**, **running migrations**, **verifying schemas**, and **starting application processes**.
3. Design a **migration job with a clear owner, dedicated privileges, completion status, and rollout gate on failure**.
4. Understand the roles of **version history tables, checksums, transactions, and advisory or migration-tool locks**.
5. Apply the **expand → migrate/backfill → contract** pattern for continuous deployments where two app versions coexist.
6. Use Docker Compose to run migrations **once on demand** instead of inside all service replicas.
7. Run a PostgreSQL lab with versioned SQL, transaction locking, a migrate job, a verify job, and two simulated reader replicas.
8. Identify DDL operations that acquire heavy table locks or cannot run inside transactions, designing releases and rollbacks accordingly.
9. Choose safe responses when a migration fails mid-run, reruns, or hits schema drift.
10. Operate safely with backups, secrets, least-privilege DB roles, CI/CD, logging, and monitoring.

## 2. Understanding Migrations and Container Lifecycles

### 2.1. Four Distinct Tasks

| Task | Inputs | Output / Responsibility | Should Run on Every Replica? |
| --- | --- | --- | --- |
| **Build image** | Source, Dockerfile, dependencies, BuildKit | Versioned/digest-pinned image artifact | **No**; build centrally and distribute image |
| **Schema migration** | Migration scripts, current schema version, DB | Controlled schema or data changes | **No**; execute via a dedicated migration workflow |
| **Schema verification** | Expected schema version and data invariants | PASS/FAIL release gate | Light readiness checks allowed; **full verification** belongs in release step |
| **Run application** | Approved image, config, credentials, network | Serve HTTP/jobs/requests | **Yes**; every replica runs the app |

Containerization makes cloning and restarting processes effortless. That exact automatic recreation makes **startup commands with shared global side effects** dangerous.

### 2.2. Scenarios Triggering Unintended Migrations

- `docker compose up -d --scale api=3` launches three API containers.
- A node restarts and the Engine revives containers per restart policy.
- CI/CD rolls out a new version by recreating two replicas.
- An autoscaler adds replicas during a traffic spike.
- A misconfigured healthcheck causes repeated restarts.
- Someone runs `docker compose run api ...` on an image whose default command triggers migrations.
- Multiple environments or jobs accidentally target the same database.

If migrations sit in startup, **any event in that list** reruns schema-altering code. Sprinkling `IF NOT EXISTS` across scripts does not fix every race: check-then-act patterns remain unsafe and data backfills are often non-idempotent.

### 2.3. "The App Needs a New Table" Does Not Mean the App Must Create It

An API needs a new table for reads and writes. The clean workflow is:

1. The pipeline checks the current database version.
2. An approved migration runner applies the new schema.
3. A verification step checks the live schema and post-conditions.
4. Only if verification passes does the system roll out the API using that schema.
5. If it fails, **halt the rollout** and keep serving traffic on the working previous version.

An application may **fail readiness** when the schema is incompatible; that is completely different from the application mutating the schema itself.

## 3. Anti-Pattern: Every Replica Runs DDL on Startup

### 3.1. Timeline of a Race Condition

```mermaid
sequenceDiagram
    participant R1 as API replica 1
    participant R2 as API replica 2
    participant R3 as API replica 3
    participant DB as PostgreSQL
    Note over R1,R3: Same image running "migrate && start"
    R1->>DB: ALTER TABLE ... ADD COLUMN
    R2->>DB: ALTER TABLE ... ADD COLUMN
    R3->>DB: ALTER TABLE ... ADD COLUMN
    DB-->>R1: Migration succeeds
    DB-->>R2: Lock wait or duplicate-column error
    DB-->>R3: Lock wait or failure from changed state
    Note over R1,R3: Replicas may start or fail at staggered times
```

This sequence illustrates a **plausible race**, not a guarantee that PostgreSQL always responds in one exact order or error type. Some migration tools serialize runners with locks and version tables; even then, launching migrators inside every replica adds **unnecessary startup load and coupling** while eroding rollout control.

### 3.2. Failure Modes Beyond "Duplicate Column"

| Failure Type | Example | Impact |
| --- | --- | --- |
| **DDL lock contention** | Multiple runners issuing `ALTER TABLE` | Slow startup, blocked application transactions |
| **Already-applied errors** | Runner B adds column after Runner A | Nonzero exits when scripts lack proper version tracking |
| **Version history races** | Two runners both think `002` is pending | Duplicate history writes or unpredictable state |
| **Duplicate data backfills** | Two runners update/insert rows concurrently | Duplicates or unintended overwrites |
| **Version incompatibility** | Old app reads table after column drop | HTTP 5xx or queue failures during rolling deploys |
| **Long lock waits** | DDL queues behind long app transactions | Latency spikes and partial outages |
| **Partial failure** | Mixed DDL or external side effects fail mid-way | Difficult rollback requiring manual recovery |
| **Startup loops** | Failed migration triggers container restart policy | Log spam and slower diagnostics |
| **Over-broad DB privileges** | Every API holds `ALTER/CREATE/DROP` | Larger blast radius if an API is compromised |

### 3.3. "Run Once per Pod/Container" Still Runs Multiple Times

A process manager like Gunicorn spawns multiple worker processes in one container, yet the bigger issue is Compose scaling a service into multiple **containers** (or Kubernetes recreating pods). "Run once on process startup" is **never system-wide once-only**.

Never rely on setting `FIRST_INSTANCE=true` manually on one replica without real coordination: if that replica is replaced or scaled, the assumption breaks. Migrations need an **explicitly coordinated executor**.

## 4. Preferred Architecture: Migration as a Dedicated Release Step

### 4.1. Standard Release Flow

```mermaid
flowchart TD
    SOURCE["Code + migration files"] --> CI["Build & test versioned/digest-pinned image"]
    CI --> CHECK["Preflight: backup, DB health, current schema"]
    CHECK --> RUN["One-shot migration runner (controlled DDL privileges)"]
    RUN --> RESULT{"Exit code + schema verification PASS?"}
    RESULT -->|"No"| HALT["HALT rollout / investigate / recover"]
    RESULT -->|"Yes"| DEPLOY["Deploy API/worker replicas (DML privileges)"]
    DEPLOY --> SMOKE["Smoke tests / health / metrics"]
    SMOKE --> REVIEW["Monitor and schedule contract later"]
```

This *migrate-before-app* pattern works when the migration is **backward-compatible** with currently running older app replicas. Incompatible changes must be split across multiple releases (see expand–migrate–contract) rather than breaking live older instances.

### 4.2. Four Accountability Components

**Migration artifact:** migration scripts versioned with the release, peer-reviewed, and immutable; packaged either in a dedicated migration image or alongside the app image with a separate command.

**Migration runner:** a job/command triggered by the pipeline or authorized operator, holding DDL privileges scoped to schema changes—**never** run by every production replica.

**Schema history:** version and checksum table maintained by the migration tool to distinguish applied vs. pending revisions and catch post-release edits.

**Release gate:** verifies exit code, schema version, post-conditions, and app compatibility. If it fails, block rollout of the new image.

### 4.3. Replica Count Is Not Migration Runner Count

You may run 3, 10, or 100 API replicas, yet **each release needs one coordinated migration run** per target database/tenant/schema. Multi-database topologies run one controlled stream per target with explicit ownership boundaries.

Example:

```text
Release 2026.11.30
  -> Tenant A DB: migrate to version 009
  -> Tenant B DB: migrate to version 009
  -> Verify all required targets
  -> Roll out API replicas
```

This is a conceptual sequence. Multi-tenant fleets require per-target version tracking, concurrency caps, and partial-failure policies rather than launching unbounded DDL everywhere at once.

## 5. Choosing an Execution Mechanism: Pipeline, Job, or Compose Service?

### 5.1. Common Options

| Form | Example | Pros | Limitations |
| --- | --- | --- | --- |
| **CI/CD migration stage** | Privileged job running versioned tool | Approvals, audit logs, exit codes, clear gate | Requires DB network/credentials; must serialize concurrent pipelines |
| **Compose one-shot service** | `docker compose run --rm migrate` | Fits single Engine; easy dev/staging parity | Compose is not a distributed scheduler/lock manager |
| **Swarm / Kubernetes Job** | Dedicated task/job | Platform-managed job lifecycle | Must understand retry policies, parallelism, completion rules |
| **Manual admin runbook** | Operator runs migration in restricted shell | Useful during incidents or offline setups | Human error risk; needs audit and review |
| **Startup migration in every replica** | `CMD migrate && serve` | Looks simple with 1 container | Races, wide DDL privileges, hard rollback/control |

**Operational recommendation:** decouple migrations from replica startup and run them inside a gated release step, backed by locks preventing concurrent pipelines or operators from colliding.

### 5.2. App Image and Migrator Image Can Share Source Code

You do not need two repositories. Build one tested image and launch **two distinct runtime commands**:

```text
Migration job:
  image = registry.example.invalid/orders@sha256:<verified-digest>
  command = migration-tool upgrade

API replicas:
  image = same approved artifact
  command = server only
```

Conceptual illustration only; the placeholder digest is not pullable. The key rule is keeping DDL out of the API's default command. Strict security teams can build a separate migrator image holding only SQL/migration tooling and short-lived DDL credentials.

### 5.3. Matching Tools to Stacks

| Stack | Example Tools | Controls Needed |
| --- | --- | --- |
| Java / Spring | Flyway, Liquibase | Version/checksums, transactions, locks, runtime env |
| Python / SQLAlchemy | Alembic | Revision graph/head, transactions, custom data steps |
| Django | Django migrations | Model/migration state, dependencies, data migrations |
| Node.js / TypeScript | Prisma Migrate, Knex, TypeORM migrations | Dedicated release command, locks/history, compatibility |
| .NET | EF Core migrations or dedicated DB tooling | Migration bundles/commands, permissions, reviews |
| Plain SQL | `psql` / native scripts + controlled ledger | Must implement versioning, locks, checksums, transactions, drift checks yourself |

**Not all tools share identical locking and rollback behavior.** Verify your exact tool version, DB backend, and concurrency semantics. The lab below uses PostgreSQL + plain SQL to **expose the mechanics directly**, not to replace full migration frameworks in large systems.

## 6. Safeguards Every Migration Runner Needs

### 6.1. One Active Execution Stream per Release

**Single-run** means the pipeline executes at most one migration job against a target DB at a time. CI/CD serialization is valuable, yet **never sufficient alone** because another pipeline or admin could still touch the DB.

Combine **pipeline release locks** with **DB-side / migration-tool locks** so unexpected concurrent triggers still collide safely at the database layer.

### 6.2. Schema History and Immutable Migration Files

Migration tools track a table such as `schema_version` or `schema_migrations` recording:

- Applied version/revision.
- Timestamp and outcome status.
- File checksum or hash where supported.
- Actor, job ID, or release version per policy.

Never edit `V001__create_orders.sql` after shipping to production while leaving its version unchanged—create a **new migration** instead. Mutating applied files causes dev and prod to show identical version numbers with **divergent schemas**.

The plain-SQL lab below uses a minimal ledger illustrating these ideas **without full checksums or DAG reconciliation**; use an established migration tool or implement those checks in production.

### 6.3. Transactions Provide Atomicity, Within DDL Limits

PostgreSQL executes many DDL statements transactionally, rolling back both DDL and schema-history inserts on failure.

However:

- Certain statements cannot run inside a transaction block, such as `CREATE INDEX CONCURRENTLY` in PostgreSQL.
- Other database engines auto-commit DDL or have narrower rollback semantics than PostgreSQL.
- DDL can wait on locks and block concurrent app transactions depending on the operation.
- External side effects (emails, API calls, object storage writes) **never roll back** with an SQL transaction.
- Combined schema + large data migrations often need separate checkpointed phases.

Never conclude "every `ALTER TABLE` is atomic and zero-downtime" just because a script wraps it in `BEGIN`/`COMMIT`.

### 6.4. Advisory Locks, `lock_timeout`, and `statement_timeout`

PostgreSQL provides cooperative **advisory locks**, for example:

```sql
BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';

DO $lock$
BEGIN
  IF NOT pg_try_advisory_xact_lock(24009, 1) THEN
    RAISE EXCEPTION 'another migration runner holds the lock';
  END IF;
END
$lock$;

-- Controlled DDL/ledger steps ...
COMMIT;
```

In this snippet:

- `pg_try_advisory_xact_lock(24009, 1)` tries to grab a **transaction-scoped advisory lock** immediately; if another runner holds that key, the script raises an exception and rolls back.
- Advisory locks protect only runners obeying **the same lock key convention on the same DB**; they do not block ad-hoc manual DDL ignoring the convention.
- `lock_timeout` bounds lock wait durations and `statement_timeout` bounds statement runtime, tuned per workload.
- Transaction-scoped advisory locks release on `COMMIT` or `ROLLBACK` (including dropped sessions per PostgreSQL handling).
- Across multi-transaction migrations, a transaction-scoped lock **does not span** all steps; use tool/session locks or release coordination.

**Never pick an arbitrary advisory lock key and call concurrency "solved."** Standardize key namespaces, target DB, lock lifetime, contention handling, and version logging.

### 6.5. `IF NOT EXISTS` Does Not Replace Versioning and Locks

Statements like `CREATE TABLE IF NOT EXISTS` help certain idempotent scripts, yet:

- They can mask **schema drift**: an object exists with the same name but the wrong columns or constraints.
- They do not verify dependent data migrations completed.
- Two runners can still race on subsequent operations.
- They provide neither version history nor checksums.
- Many DDL edits are only safe given a known prior schema version.

In production, prefer **versioned migrations + locking + verification** over sprinkling `IF NOT EXISTS` everywhere.

## 7. Backward-Compatible Rollouts: Expand → Migrate → Contract

### 7.1. Why Account for Two Coexisting API Versions?

During multi-replica rolling updates, there is normally an overlap window where:

- Old app replicas still serve traffic.
- New app replicas are booting or taking partial traffic.
- Both share the same database.

If a migration **immediately drops a column the old app reads**, live requests break before the rollout finishes. This is a **cross-version schema compatibility** challenge, separate from concurrent migrator races.

### 7.2. Three Phases

```mermaid
flowchart LR
    EXP["EXPAND: add backward-compatible structures"] --> DEPLOY["DEPLOY: old and new apps coexist"]
    DEPLOY --> BACK["MIGRATE/BACKFILL: move data in batches"]
    BACK --> VERIFY["VERIFY: reads/writes, metrics, data pass"]
    VERIFY --> CON["CONTRACT: drop old structures in a later release"]
```

**Expand:** add nullable columns, new tables, compatible indexes, or views **without breaking existing code**.

**Migrate / backfill:** transition code to read/write the new structure while backfilling historical rows in bounded, checkpointed batches.

**Contract:** drop legacy columns, tables, or constraints only after confirming **zero old replicas remain** and the rollback window has passed.

### 7.3. Example: Renaming Column `full_name` to `display_name`

Avoid a direct single-release rename while old code is live:

```sql
-- Caution: direct rename can break running old app versions immediately.
ALTER TABLE public.customers RENAME COLUMN full_name TO display_name;
```

A safer multi-step rollout:

1. **Release A — Expand:** add nullable `display_name`, keep `full_name`, add indexes if truly needed.
2. **Release B — Transitional app:** new code reads `display_name` with fallback to `full_name` and writes consistently (dual-write or sync strategy).
3. **Backfill:** update legacy rows in bounded batches with checkpoints, avoiding massive single transactions.
4. **Verify:** validate row parity, read/write error rates, remaining null counts, and confirm all old replicas have drained.
5. **Release C — Contract:** drop `full_name` and fallback code only after clearing the rollback window.

**Dual-writes are not automatically atomic across failures** if one write fails; wrap within local DB transactions/invariants, or use outbox/CDC/compensation across systems. Never treat a simple schema rename example as a universal cross-system dual-write solution.

### 7.4. Compatibility Matrix

| Database State | Old App | New App | Release Condition |
| --- | --- | --- | --- |
| Pre-expand | Works | Likely incompatible | **Never roll out new app** before required migration |
| Expanded, not contracted | Works | Works per dual-read/write logic | Safe for rolling deploys and cutovers |
| Backfilling | Works if legacy reads preserved | Works with transitional reads | Track invariants, metrics, retries |
| Contracted | Breaks if still touching old field | Works | Contract only once zero old replicas and rollback window cleared |

This matrix is a **design target**—test against your actual schema, ORM, and queries before deploying.

## 8. Large Data Migrations and Traffic-Impacting DDL

### 8.1. Never Backfill Millions of Rows in One Startup Step

Even with a single runner, updating millions of rows in one transaction can:

- Hold row locks long, spiking WAL volume and replication lag.
- Saturate disk I/O, RAM, and temp files.
- Trigger deadlocks or stall live business transactions.
- Take forever to roll back on mid-run failure.
- Cause cascading API timeouts and alerts.

For large backfills, run a **dedicated batch job with checkpoints**, bounded concurrency, rate limits, and safe resume logic—still governed by ownership, idempotency, and progress metrics.

### 8.2. Table-Level Locks and Indexes

PostgreSQL acquires locks of varying strength; some `ALTER TABLE` commands take strong locks that block reads/writes or queue behind long-running queries. On large tables:

- Verify the exact DDL lock levels for your DB version.
- Benchmark on staging clones sized close to production.
- Use `lock_timeout` to **fail fast** rather than piling up blocked queries behind DDL.
- Set deliberate `statement_timeout` values instead of one rigid timeout for long steps.
- Schedule maintenance windows if heavy locks are unavoidable.
- Prepare rollback or fix-forward plans upfront.

`CREATE INDEX CONCURRENTLY` reduces write blocking compared with ordinary index builds in PostgreSQL, yet has transaction restrictions and requires cleanup monitoring if it fails (`INVALID` indexes). **Never copy the lab's single-transaction wrapper blindly onto every DDL type.**

### 8.3. Safe Backfills Track Their Own Progress

Conceptual plan:

```text
Job name: backfill-display-name-2026-11
Batch size: 500 records
Checkpoint: last processed primary key
Idempotency: UPDATE only where display_name IS NULL
Rate limit: brief pause between batches
Metrics: rows_processed, remaining_rows, error_rate, lag
Stop condition: remaining_rows = 0 and reconciliation passes
```

Numbers and batching here are **illustrative patterns**, tuned to live data. Avoid unstable `LIMIT/OFFSET` pagination over mutating tables without analysis. Multi-writer backfills require range partitioning or leases to avoid overlap.

## 9. Backups, Rollbacks, and Handling Failures

### 9.1. Container Rollback Is Not Database Rollback

Suppose a migrator adds a column and transforms data, then the new app version hits a bug and you roll back the container image. **The database retains the migrated schema and data** unless a separate DB action occurs.

Consequently:

- **Expand** changes must stay compatible with the previous app version so app rollbacks remain painless.
- Many DDL/data migrations are **irreversible** once columns, values, or constraints are dropped.
- "Down migrations" are code that must be tested—never an unconditional undo button.
- Having backups does not prove recoverability: run restore drills and verify RPO/RTO.
- Restoring a DB snapshot discards valid transactions written after the snapshot; follow business runbooks.

### 9.2. Pre-Migration Checklist

Reliable releases verify:

1. **Target DB identity:** host/cluster, DB name, schema, tenant, environment—never trust an unverified `DATABASE_URL`.
2. **Backup/restore readiness:** recency, logical/physical type, retention, restore permissions.
3. **Compatibility check:** will the existing app version keep working after expand DDL?
4. **Risk review:** large tables, indexes, lock timeouts, long transactions, sensitive data.
5. **Migration artifact:** version, digest/checksum, reviewed SQL.
6. **Release lock:** blocks two pipelines from migrating the same DB concurrently.
7. **Monitoring baseline:** latency, errors, locks, connections, replication lag, disk/WAL.
8. **Go/no-go criteria:** error/load thresholds, halt triggers, clear owner.

### 9.3. When a Migration Job Fails

Never auto-retry endlessly. Instead:

- Halt rollout of the new app version.
- Capture job ID / release digest, migration version, failing SQL/step, and exit status.
- Check whether the transaction rolled back cleanly or left non-transactional side effects.
- Inspect schema history and DB state using authorized tools; never manually edit version ledgers "to pass."
- Check for lingering locks, idle transactions, or competing migrators.
- Decide **retry, fix-forward, app rollback, DB restore, or abort** based on failure mode and data state.
- Resume rollout only with verified schema compatibility.

**Never edit an already-deployed migration file and redeploy the same version** if your tool validates checksums: author a new corrective migration revision preserving the audit trail.

## 10. Docker Compose: Separating Migrations from Replicas with a Dedicated Service

### 10.1. What Not to Do

```yaml
services:
  api:
    image: registry.example.invalid/orders-api:1.0
    command: ["sh", "-c", "python manage.py migrate && exec python server.py"]
```

Every `api` container created runs `manage.py migrate`. Scaling replicas triggers concurrent migrations and forces every API container to carry DDL privileges.

### 10.2. Separate a Dedicated `migrate` Service

Cleaner separation of concerns:

```yaml
services:
  api:
    image: registry.example.invalid/orders-api:1.0
    # Server-only command; runs zero DDL.
    command: ["python", "server.py"]
    depends_on:
      db:
        condition: service_healthy

  migrate:
    image: registry.example.invalid/orders-api:1.0
    profiles: ["ops"]
    # Dedicated migrate command invoked explicitly by the pipeline.
    command: ["python", "manage.py", "migrate"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  db:
    image: postgres:17
    # Add environment-appropriate volumes, secrets, and healthcheck.
```

This is an **illustrative specification**, not runnable without real app images and DB credentials. The principle: `api` only serves traffic, while `migrate` runs solely during a **controlled release step** and never scales with API replicas.

### 10.3. Should You Use `depends_on: service_completed_successfully`?

Modern Compose supports gating on one-shot jobs:

```yaml
services:
  api:
    image: example/api:dev
    depends_on:
      migration:
        condition: service_completed_successfully

  migration:
    image: example/migration:dev
    command: ["run-migrations"]
    restart: "no"
```

This pattern helps in **labs or small stacks**, letting Compose wait for exit 0 **during startup**.

However, recognize its limits:

- A previous `Exited (0)` migration container may be kept or recreated depending on `up` flags and config/image diffs—do not treat it as a strict once-per-release guarantee.
- When running `docker compose run --rm migrate`, the ephemeral container disappears afterward, so `depends_on` cannot inspect it as a global release ledger.
- It offers zero protection against **two pipelines** running from separate hosts/Engines.
- It does not replace DB locks, version/checksum history, compatibility checks, or verification.
- Exit 0 from a migration job does not prove post-condition data integrity; add explicit verification.

**In production:** when using CI/CD pipelines, prefer an **explicit migration stage with release gates**. Use `depends_on` for DB health/startup ordering, not as your sole release migration governance.

## 11. Lab A: PostgreSQL + One Migration Job + Two Schema-Reading Replicas

**Objective:** practice a safe lab release workflow:

1. Start only the database.
2. Run **one migration job** with clear exit codes and concurrency locking.
3. Run **one verification job** checking the schema post-migration.
4. Start **two schema-reading replicas** that execute **zero DDL**.

To avoid installing extra packages and keep focus on schema separation, the replicas are **PostgreSQL client containers simulating app readers**, *not production HTTP APIs*. Each queries the schema and stays alive, demonstrating the separation a real API must follow.

**Prerequisites:** Docker Engine running Linux containers with Docker Compose plugin; permission to create networks, containers, and named volumes in an **isolated lab environment**; ability to pull `postgres:17`; sufficient resources; project name `schema-migration-lab-009` unused. Never run on a DB holding real user data. Passwords here are **dummy fixtures**, never for production.

### 11.1. Directory Structure

```text
schema-migration-lab-009/
├── compose.yaml
├── .gitignore
├── migrations/
│   └── 001_create_customers.sql
└── secrets/
    └── db_password.txt
```

No custom Dockerfile is needed: the lab uses the official PostgreSQL image for both DB and `psql` clients. In real apps, the migrator can share the API image or use an approved dedicated image.

### 11.2. Create Dummy Password and `.gitignore`

In a POSIX shell inside the lab directory:

```bash
mkdir -p migrations secrets
printf '%s\n' 'fixture-only-not-for-production-009' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Create `.gitignore`:

```gitignore
secrets/
.env
.env.*
!.env.example
backups/
*.dump
*.sql.gz
```

`.gitignore` only keeps untracked files matching these patterns from being staged. It **does not purge secrets already committed**, encrypt files, or replace a secret manager. Never use real passwords or pass secret paths into build contexts.

### 11.3. Migration SQL with Lock and Version Table

Create `migrations/001_create_customers.sql`:

```sql
-- Strictly for PostgreSQL in the lab environment.
-- Entire DDL/ledger update runs within a single transaction.
BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';

-- Fail fast if another runner holds the same advisory lock key.
DO $lock$
BEGIN
  IF NOT pg_try_advisory_xact_lock(24009, 1) THEN
    RAISE EXCEPTION 'migration lock is already held';
  END IF;
END
$lock$;

CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);

DO $migration$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM public.schema_migrations
    WHERE version = '001'
  ) THEN
    CREATE TABLE public.customers (
      id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
      email text NOT NULL UNIQUE,
      created_at timestamptz NOT NULL DEFAULT now()
    );

    INSERT INTO public.schema_migrations (version) VALUES ('001');
  END IF;
END
$migration$;

COMMIT;
```

Key properties:

- **`BEGIN...COMMIT`:** DDL and ledger update share one PostgreSQL transaction; errors roll back atomically.
- **`pg_try_advisory_xact_lock`:** a competing runner using the same lock key fails fast instead of mutating tables concurrently.
- **`schema_migrations`:** records version `001` only when the migration reaches completion inside the transaction.
- **No `CREATE TABLE IF NOT EXISTS customers` inside the migration:** if `customers` exists without ledger row `001`, the script fails so operators investigate drift rather than silently accepting a wrong structure.
- **Second run:** once `001` is in the ledger, table creation is skipped; separate verification checks that the table still exists and matches expectations.
- This is a **teaching illustration** lacking checksums, actor metadata, and full drift reconciliation like Flyway/Liquibase/Alembic; never replace production migration frameworks with ad-hoc scripts.
- Do not treat `5s` or `60s` as universal defaults; tune timeouts for table sizes, lock contention, and SLOs.

### 11.4. Compose File

Create `compose.yaml`:

```yaml
name: schema-migration-lab-009

services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 3s
      timeout: 2s
      retries: 15
      start_period: 5s
    networks:
      - backend

  migrate:
    image: postgres:17
    profiles: ["ops"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGDATABASE: appdb
      PGUSER: appuser
    secrets:
      - db_password
    volumes:
      - type: bind
        source: ./migrations
        target: /migrations
        read_only: true
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        exec psql -X -v ON_ERROR_STOP=1 -f /migrations/001_create_customers.sql
    restart: "no"
    networks:
      - backend

  verify:
    image: postgres:17
    profiles: ["ops"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGDATABASE: appdb
      PGUSER: appuser
    secrets:
      - db_password
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -v ON_ERROR_STOP=1 -At -c "SELECT CASE WHEN to_regclass('public.customers') IS NOT NULL AND EXISTS (SELECT 1 FROM public.schema_migrations WHERE version = '001') THEN 'ok' ELSE 'fail' END")"
        test "$$result" = "ok"
        printf 'schema-verification=PASS\n'
    restart: "no"
    networks:
      - backend

  reader:
    image: postgres:17
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGDATABASE: appdb
      PGUSER: appuser
    secrets:
      - db_password
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        count="$$(psql -X -v ON_ERROR_STOP=1 -At -c 'SELECT COUNT(*) FROM public.customers')"
        printf 'schema-read-ok; rows=%s\n' "$$count"
        exec sleep 600
    restart: "no"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Design overview:**

| Service | Purpose | Frequency in Lab Flow | Modifies Schema? |
| --- | --- | --- | --- |
| `db` | PostgreSQL storing schema/data on named volume | Runs continuously | Receives DDL; does not run migration files itself |
| `migrate` | Job running `psql` with SQL version `001` | Only when explicitly invoked | **Yes**, one requested run |
| `verify` | Checks version ledger and `customers` table | After migration, before readers | **No**, read-only check |
| `reader` | Simulates app replica querying the table | Scaled to two containers post-verification | **No**, reads data only |

`migrate` and `verify` carry `profiles: ["ops"]` so they stay idle during default startups. **Profiles are not a security boundary**: anyone with Docker Engine / Compose CLI rights can still invoke them explicitly. Enforce CI/DB permissions and release controls separately.

`$$(cat ...)` in `command` uses **double dollar signs** in Compose YAML so Compose skips interpolation and passes `$(cat ...)` verbatim to the container shell. Preserve `$$` when copying. Only the secret file is mounted—**no literal password appears in YAML**.

**Environment password warning:** this lab reads `PGPASSWORD` from the secret file for `psql`. That value resides temporarily in the container process environment where privileged actors could inspect it; production should use a secret manager or `PGPASSFILE` with strict libpq permissions plus a dedicated migration role. Never log passwords or enable shell tracing (`set -x`).

### 11.5. Preflight: Verify Engine and Project

```bash
docker context show
docker version
docker compose version
docker compose config --quiet
docker compose config --services
docker compose ps -a
```

Run these in the **lab directory**. `config --quiet` validates the model without printing interpolated values to logs. On a fresh lab, `ps -a` lists no containers for this project.

If `schema-migration-lab-009` already exists on your selected Engine, **stop and pick a new project name** instead of removing someone else's resources. If your CLI targets a remote Engine, mounts and volumes reside on that remote host.

### 11.6. Start the Database First

With a Compose CLI supporting `--wait`:

```bash
docker compose up -d --wait db
docker compose ps
```

`--wait` waits for running/healthy status per Compose support; on older CLIs, run `docker compose up -d db` and watch `docker compose ps` or `.State.Health` until healthy. **Never rely on `pg_isready` alone as proof of valid credentials or migrated schemas**—it checks only DB listener acceptance.

If the image cannot be pulled or the secret file is missing, startup fails. Never substitute real production passwords just to "get it working."

### 11.7. Run the Migration Once per Release Process

Once `db` is healthy:

```bash
docker compose --profile ops run --rm --no-deps migrate
```

What this does:

- `run` creates a **one-off container** for service `migrate` without launching `reader` replicas.
- `--rm` removes the ephemeral container upon exit **without deleting the DB volume or schema history**.
- `--no-deps` skips restarting dependencies since `db` is already up.
- `psql`'s exit code passes through via `exec`; with `ON_ERROR_STOP=1`, any SQL error fails the job immediately.
- `migrate` shares the `backend` network to resolve hostname `db`.

**Proceed only if this exits 0.** On failure, inspect logs and SQL to find the root cause rather than launching `reader` or a new API release blindly.

### 11.8. Run Verification as a Separate Release Gate

```bash
docker compose --profile ops run --rm --no-deps verify
```

If the table and ledger entry exist per the query, stdout prints:

```text
schema-verification=PASS
```

If the query yields `fail` or `psql` errors, the shell exits nonzero—**block app deployment**. Note that this lab's verifier checks only table existence and ledger version `001`, not full column types, constraints, checksums, or business invariants. Production verification must match real schemas.

### 11.9. Start Two Simulated Application Replicas

Only after both migration and verification pass:

```bash
docker compose up -d --scale reader=2 reader
docker compose ps
docker compose logs --tail=50 reader
```

While `db` stays healthy and the table exists:

- Compose spawns **two containers** for `reader`.
- Each executes only `SELECT COUNT(*) FROM public.customers`, prints the count, and sleeps to stay alive.
- Neither executes `CREATE`, `ALTER`, or `DROP`.
- Hostnames/IPs are assigned dynamically by Docker, not hardcoded.
- Logs show `schema-read-ok; rows=0` on an empty table.

**Important:** `reader` is an *application simulator* without an HTTP server or real readiness probe. It proves **replica count is independent of migration count**. In real stacks, replace `reader` with your app image running its server-only command while keeping migrations in a separate release step.

### 11.10. Test Re-Running the Migration After It Was Applied

In your **lab**, rerun the migration once to observe the version ledger:

```bash
docker compose --profile ops run --rm --no-deps migrate
docker compose --profile ops run --rm --no-deps verify
```

Migration `001` skips table creation because version `001` already exists in the ledger. This illustrates **idempotent replay**—never conclude all production migrations are safe to rerun blindly, as data mutations, non-transactional DDL, or external calls may not be idempotent.

### 11.11. Observe Without Printing Credentials

```bash
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 reader
docker volume ls
```

Because `docker compose run --rm migrate` deletes the one-off container, **seeing no `Exited (0)` `migrate` container is expected**. Durable proof lives in the **`schema_migrations` ledger** and pipeline job records rather than keeping exited containers around.

Never paste raw `docker inspect` or non-quiet `docker compose config` into public issues: outputs expose environment vars, secret paths, network topologies, and metadata.

### 11.12. Clean Up the Lab Environment

In the verified lab folder:

```bash
docker compose down
```

This stops and removes project containers and networks; **named volume `db_data` stays intact**. To delete the **isolated lab's DB data** after confirming nothing needs keeping:

```bash
# LAB ONLY. Deletes data stored in project volumes.
docker compose down --volumes
```

Never use `down --volumes` as a routine production migration cleanup step. **Volumes are not backups**; ensure tested backups and restore plans exist before any destructive command.

## 12. Lab B: Backward-Compatible Schema Change with Existing App Replicas

**Objective:** extend `customers` with a nullable column without forcing running replicas to upgrade at the exact same instant. Design a new versioned file rather than editing the already-applied `001` SQL file.

### 12.1. Create a New Migration Version

In the **lab project**, create `migrations/002_add_display_name.sql`:

```sql
BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';

DO $lock$
BEGIN
  IF NOT pg_try_advisory_xact_lock(24009, 1) THEN
    RAISE EXCEPTION 'migration lock is already held';
  END IF;
END
$lock$;

DO $migration$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM public.schema_migrations WHERE version = '002'
  ) THEN
    ALTER TABLE public.customers
      ADD COLUMN display_name text;

    INSERT INTO public.schema_migrations (version) VALUES ('002');
  END IF;
END
$migration$;

COMMIT;
```

Because `display_name` permits `NULL`, legacy queries selecting `id`, `email`, and `created_at` continue working. Still, nullability alone **does not guarantee full compatibility**: audit `SELECT *`, ORM mappings, serializers, triggers, and constraints in real apps.

### 12.2. Execute via a Dedicated Versioned Job

In real pipelines, tie the migrator command to **release artifact version 002**, ensuring one controlled run per approval. To test locally in the lab, override `migrate.command` to target `002_add_display_name.sql` or run `psql` on the second file via an appropriately scoped job.

Never silently edit `001_create_customers.sql` while keeping version `001`. Production tools enforcing checksums will reject checksum mismatches and block deploys.

### 12.3. Compatibility Rollout Check

Before new API code reads `display_name`:

1. Apply migration `002` via one runner, not inside the two replicas.
2. Verify the new column exists with the expected name and type.
3. Confirm old replicas continue running old queries cleanly.
4. Roll out the new app version supporting the column and fallbacks.
5. Backfill real data in batches if needed.
6. Contract/drop legacy columns only in a subsequent release past the rollback window.

**Never add `NOT NULL` or drop legacy columns prematurely** before proving data is populated and all legacy app instances have exited.

## 13. CI/CD and Release Governance: Making Migrations a Mandatory Gate

### 13.1. Recommended CI/CD Flow

A pipeline can structure stages as:

```text
01 Build + unit tests
02 Static analysis / dependency & image scans
03 Migration plan review + database compatibility checks
04 Backup readiness / release lock / approval
05 Apply schema migration (exact versioned artifact)
06 Verify schema version + data invariants
07 Roll out application replicas
08 Smoke tests + monitor error rates / locks / lag
09 Contract later (separate reviewed release)
```

**Fail-closed rule:** if stage 05 or 06 fails, **never execute stage 07**. Never wave through a failed migration just because the API container still boots.

### 13.2. Illustrative Lab Shell Script

Inside the lab folder, you can sequence:

```bash
set -eu

docker compose config --quiet
docker compose up -d --wait db
docker compose --profile ops run --rm --no-deps migrate
docker compose --profile ops run --rm --no-deps verify
docker compose up -d --scale reader=2 reader
docker compose ps
```

With `set -e`, the script halts on nonzero exit codes per shell semantics. However, this is a **local Engine lab script**, lacking centralized release locks, approvals, backup verification, overall timeouts, metric gates, and full production auditing.

**Never run this script against production databases.** Production deployments need verified contexts, secret-manager credentials, exact target checks, version pins, and recovery runbooks.

### 13.3. One Target Database, Multiple Pipelines

If two pipelines target `orders-prod`:

```mermaid
flowchart LR
    P1["Pipeline A: release v15"] --> LOCK["Release lock per target DB"]
    P2["Pipeline B: release v16"] --> LOCK
    LOCK --> DBLOCK["DB migration lock / tool coordination"]
    DBLOCK --> MIG["One active migration stream"]
    MIG --> VERIFY["Verify + update schema history"]
    VERIFY --> DEPLOY["Roll out matching app version"]
```

Prevent pipeline v16 from altering the schema while v15 is still rolling out an incompatible app. **DB locks** prevent concurrent DDL statements, yet do not enforce **release ordering and cross-version compatibility** between two separate releases.

Scope locks by environment/DB/schema/tenant. On job timeouts, ensure locks release cleanly per system design rather than manually deleting lock rows before confirming ownership.

### 13.4. Separate Migration Privileges from Application Privileges

Example privilege matrix:

| Identity | Required Privileges | Privileges to Withhold |
| --- | --- | --- |
| **Migration principal** | Scoped schema DDL, read/write migration history, DML for backfills if needed | Cluster-wide superuser if unnecessary; long-lived credentials handed to API |
| **API runtime principal** | `SELECT/INSERT/UPDATE/DELETE` on required tables/sequences | Default `CREATE/ALTER/DROP` across schemas |
| **Read-only analytics** | Restricted read access | DDL, writes, unnecessary sensitive columns |
| **CI/CD validator** | Validate models/source/images against fixtures | Production DB credentials on untrusted PRs |
| **Release operator** | Trigger approved jobs and inspect status | Excessive root/cluster-admin access |

The lab reuses `appuser` for simplicity and **does not demonstrate full least privilege**. In production, create a **dedicated migration DB role** and issue short-lived credentials only during release steps. Never mount the Docker socket or DDL secrets into API replicas.

### 13.5. Image Digests and Migration Scripts Must Match Revisions

Track:

- Release ID, Git commit, and app image digest.
- Migrator image/script digest or checksum.
- Pre-migration DB schema version.
- Target schema version and supported application version range.
- Per-migration outcomes, verification results, and actor.
- Cutover timestamps, logs, and metrics.

Never rely on floating tags like `latest` to claim two environments ran identical migrations. Rebuilt images can drift if base images or dependencies change; use reproducible builds/provenance per your assurance needs.

## 14. Observability: Knowing When a Migration Truly Succeeded

### 14.1. Exit 0 Alone Is Insufficient for Production

Exit codes gate rollout progression, while migration quality also depends on:

- Version history containing the target version with valid checksum.
- Schema objects, columns, indexes, and constraints matching expectations.
- Post-backfill data invariants passing.
- Zero abnormal lock waits or blocked transactions lingering.
- Replication lag, CPU, memory, disk/WAL, and connection counts within thresholds.
- Legacy API versions continuing cleanly during expand phases.
- New app versions passing post-rollout smoke tests.

The lab's verifier checks only `customers` and ledger `001`. Production verification must assert real schema and data invariants.

### 14.2. Signals to Collect

| Signal | Source | Meaning |
| --- | --- | --- |
| Migration start/finish/exit code | CI job, migrator logs | Tracks which version ran and when |
| Schema version / checksum | Migration history table | Detects missing, mismatched, or drifted revisions |
| Lock waits / active locks | PostgreSQL / DB monitoring | Spots DDL blocking or blocked by queries |
| Transaction duration | DB metrics | Catches over-long migrations/backfills |
| Replication lag / WAL | DB metrics | Measures impact on replicas and recovery |
| Backfill progress | Job metrics / ledger | Confirms checkpointing and resume ability |
| API 5xx / latency | App / APM | Catches compatibility regressions during rollout |
| Container restarts | Docker Engine / Compose metrics | Ensures startup loops do not re-trigger DDL |
| Disk / CPU / memory / PIDs | Host / cgroup metrics | Spots resource ceilings stalling migrations |
| Data integrity checks | SQL / assertions / tests | Validates business post-conditions |

### 14.3. Safe Logging

Migration logs need enough detail to debug: version, statement batch, duration, non-sensitive target DB identifier, and result/error codes. Avoid logging:

- Passwords, bearer tokens, or connection URLs containing credentials.
- Personal user table contents.
- Raw interpolated `docker compose config` or `docker inspect` dumps carrying env secrets.
- Unredacted SQL queries containing sensitive values.
- Database dumps attached to public tickets.

Never enable `set -x` in pipelines handling secrets. Use narrow DB roles, protected CI runners, and governed log retention.

## 15. Common Incidents and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Three replicas all log "migrating database" | DDL embedded in startup command/image | Move to dedicated migration job; run server-only in API |
| `duplicate column` or `relation already exists` | Race, missing ledger, manual drift, non-idempotent script | Inspect live schema/version, locks, history; never blindly skip errors |
| Migration tool reports checksum mismatch | Already-applied migration file was edited | Keep applied files immutable; add a new corrective migration |
| Job stalls indefinitely on `ALTER TABLE` | DDL lock blocked by active transactions | Inspect active sessions/locks, set `lock_timeout`, schedule window |
| `CREATE INDEX CONCURRENTLY` fails in transaction | PostgreSQL forbids concurrent index builds inside tx blocks | Split migration into non-transactional strategy compatible with tool |
| Migration exits 0 yet table is wrong | Missing verification, skipped step, schema drift | Add post-condition/schema checks and fail the release gate |
| Migration finished, old API breaks | Backward-incompatible schema change | Use expand–migrate–contract; maintain old-app compatibility |
| New app errors on missing column | API rolled out before migration/verify finished | Enforce release gate blocking rollout on unverified schema |
| `depends_on service_completed_successfully` skips rerun on new release | Old exited container reused or Compose semantics differed | Manage migrations via pipeline/version ledger, not startup flags alone |
| Migration reran after retry | Retry policy, double CI trigger, or restart | Enforce DB locks, history/checksums, idempotency, audit logs |
| Two pipelines apply conflicting versions to one DB | Missing release serialization | Serialize by target DB, release order, and compatibility gate |
| App loses DDL permission after role separation | App startup still holds migration call | Remove DDL from API command; keep DML-only grants |
| API hits auth error post-release | Wrong secret, DB role, or credential scope | Inspect secret manager and role grants securely |
| `docker compose run migrate` fails: DB unready | Missing health gate or `--no-deps` ran too early | Wait for DB healthy first; check logs, TCP, and auth |
| SQL errors yet migration script continues | Client error-stop unset or ignored exit code | Pass `psql -v ON_ERROR_STOP=1`, shell `set -e`, release gate |
| Backfill drags down live traffic | Huge transaction, I/O, WAL, and lock pressure | Batch, checkpoint, rate-limit, and monitor DB load |
| Backfill runs twice causing duplicate writes | Multiple replicas or missing lease/lock | Single writer, idempotency keys, row-level guards |
| DB migration fails halfway | Partial effects, non-transactional DDL, external calls | Inspect committed state before retrying or fixing forward |
| Image rollback leaves schema errors | DB schema does not roll back with containers | Design compatibility, migration plans, restore/fix-forward |
| `docker compose down --volumes` wiped lab DB | Deleted persistent named volume | Keep strictly for verified labs; production needs backups |
| History says applied, table missing | Manual deletion, drift, or corruption | Halt release, investigate/recover; never fake ledger rows |
| Postgres healthcheck healthy yet migrator cannot connect | `pg_isready` skips auth/network path used by migrator | Check `PGHOST`/`PGUSER`/secret/network configuration |
| App replicas crash-loop when schema missing | App lacks controlled readiness handling | Add compatibility checks, readiness probes, separate migrations |
| Advisory lock fails to block competing job | Competing job used a different key or skipped advisory locks | Standardize lock protocol; rely on tool/DB history too |
| Migration OOMs or times out | Oversized batch or tight memory/CPU limits | Right-size resources, tune timeouts, monitor, split batches |
| Migrator triggered from untrusted PR | CI leaked production credentials to untrusted workflows | Enforce protected branches/approvals; keep secrets off untrusted jobs |

### 15.1. Eight-Step Response When a Migration Fails

1. **Halt rollout of the new app**, keeping the old app running if still compatible.
2. Confirm **the exact target database/environment** and release artifact; avoid rerunning against the wrong DB.
3. Inspect exit codes, logs, version history, active locks, and transactions via authorized channels.
4. Classify failure: **connection/auth, SQL syntax, lock wait, schema drift, data invariant, timeout**, or resource exhaustion.
5. Determine whether the migration **rolled back atomically** or left partial side effects.
6. Decide whether to retry, add a new corrective migration, fix forward, or restore per runbook—never tamper with `schema_history` casually.
7. Run full verification plus smoke tests for old/new app compatibility.
8. Resume rollout only with owner approval and recorded verification evidence.

## 16. Controlled Migration Deployment Checklist

### Before Migration

- [ ] App replicas execute zero DDL/migration commands in their startup path.
- [ ] A **dedicated, explicitly triggered** migration job / CI stage exists.
- [ ] Target database, schema, tenant, and environment are verified.
- [ ] Migration files are versioned, immutable, and checksum-verified per policy.
- [ ] Reliable schema history tracks applied vs. pending revisions.
- [ ] Release locks and DB-level locking coordinate concurrent pipelines.
- [ ] Rolling compatibility plan covers both old and new app versions.
- [ ] DDL reviewed for lock strength, transaction support, timeouts, and large tables.
- [ ] Large data backfills split into batched, checkpointed, idempotent jobs.
- [ ] Backups and restore capability prepared and tested appropriately.
- [ ] Migrator DB role separated from runtime role with short-lived/scoped credentials.
- [ ] Migrator and app image/script digests tied to the same release record.
- [ ] Go/no-go criteria, operator owner, and incident runbook defined.

### During Execution

- [ ] At most one migration stream modifies a target DB at a time.
- [ ] Pipeline checks exit codes and **never ignores failures**.
- [ ] No ad-hoc manual DDL runs concurrently outside the process.
- [ ] Lock waits, errors, replication lag, disk/WAL, and resources monitored.
- [ ] Zero secrets or user table data printed in CI/job logs.
- [ ] Migration failure **halts rollout** instead of autoscaling APIs to retry.
- [ ] Verification validates schema version and required invariants.
- [ ] Audit trail captures who, when, which version, and outcome.

### After Migration and Rollout

- [ ] Existing app version continues working during expand phases.
- [ ] New app deploys only after schema verification passes.
- [ ] Runtime replicas use accounts without unnecessary DDL privileges.
- [ ] HTTP, jobs, and DB queries pass smoke tests with stable metrics.
- [ ] Rollback plan does not assume DB schema reverts automatically with images.
- [ ] Legacy schema contract/drop scheduled **for a later release** once safe.
- [ ] Schema drift and migration checksums monitored per policy.
- [ ] Database backups/restores remain functional post-change.

## 17. Design Scenarios for Self-Practice

### Scenario A — Three Replicas Running Alembic Concurrently

A Python API runs three replicas with `CMD alembic upgrade head && gunicorn...`. On deploy, two replicas fail migration while one boots.

**Analysis required:**

- Why did every replica run the migrator?
- Did the setup rely on `alembic_version` or locking properly?
- Must the old app stop during a backward-compatible expand migration?
- Design a dedicated CI migrator step alongside an app-only server command.
- Define schema-history checks and post-migration smoke tests.

### Scenario B — Renaming a Column While Old App Is Still Live

A release plans to rename `full_name` to `display_name` immediately while rolling out the new app takes 10 minutes and old replicas still query `full_name`.

**Analysis required:**

- Why can a **once-only** migration still break production?
- Design expand (add field), transitional app code, data backfill, and delayed contract.
- If rolling back the app to the older version, what state must the database remain in?
- How do you reconcile data and confirm zero old replicas remain?

### Scenario C — Backfilling a Multi-Million-Row Table

A SQL migration runs a single-transaction `UPDATE` across an entire large table, causing replication lag and request timeouts.

**Analysis required:**

- How do row counts, locks, WAL, and timeouts impact the live API?
- Separate schema expansion from the data backfill job.
- Design batching, checkpoints, idempotency, and rate limiting.
- Which metrics determine whether to proceed or pause?

### Scenario D — Migration Runner Holding Cluster Superuser

An API container is compromised and exploits DB credentials able to `DROP TABLE` because the team coupled migrations into startup.

**Analysis required:**

- Separate migration identity from runtime identity.
- Explain how a secret manager issues short-lived credentials to CI migration jobs.
- Identify minimum SQL privileges the runtime app truly requires.
- Why isn't Docker network isolation alone enough to protect the database?

## 18. Self-Check Questions

1. **Why avoid running migrations inside `CMD` of every API replica?** Scaling, restarts, and redeploys can trigger concurrent DDL, causing races, lock contention, startup failures, and overly broad DDL privileges.
2. **Should a single-replica app permanently hardcode DDL into startup?** No if you want governed releases and restarts; separating migrations provides gates, audits, and readiness to scale.
3. **How does a one-shot migration job differ from an app replica?** The job updates the DB per release with explicit exit status and coordination; replicas only serve requests or background work.
4. **Does `depends_on` guarantee a migration runs once per release?** No. It coordinates container startup in a Compose model, not a global release ledger.
5. **What is `service_completed_successfully` useful for?** Waiting for a one-shot job to exit 0 in Compose startup flows; it does not replace DB locks, history, or verification.
6. **Why maintain a schema history table?** To track applied revisions, avoid rerunning completed steps, and detect state mismatches.
7. **Why compute migration checksums?** To detect if an already-applied migration script was modified post-release.
8. **Do PostgreSQL advisory locks block all DDL automatically?** No. They coordinate only processes cooperating on the same lock protocol.
9. **How long is a transaction-scoped advisory lock held?** Until `COMMIT` or `ROLLBACK` of that transaction.
10. **If a job spans multiple transactions, does `pg_try_advisory_xact_lock` lock the whole job?** No; cross-transaction jobs need session/tool locks or external coordination.
11. **Does `IF NOT EXISTS` replace schema versioning?** No; it can hide drift and fails to verify data invariants.
12. **Does PostgreSQL permit `CREATE INDEX CONCURRENTLY` inside a transaction block?** No; design migrations for the command's transactional rules.
13. **Why pass `psql -v ON_ERROR_STOP=1` in migration jobs?** So SQL failures halt execution immediately and return a nonzero exit status to the release gate.
14. **If a migration fails, what should the app deploy stage do?** Halt, collect evidence, inspect DB state, and resolve before rolling out.
15. **After migrating the schema, does rolling back the container revert the DB?** No. Database state is a shared resource with an independent lifecycle.
16. **What problem does expand–migrate–contract solve?** Keeps old and new app versions compatible during rollouts and defers destructive drops safely.
17. **When renaming a column, why avoid dropping the old column immediately?** Older replicas may still read and write it during transition.
18. **Should a multi-million-row backfill run in one transaction?** Not by default; evaluate locks, WAL, rollbacks, batching, and checkpoints.
19. **Is rerunning a successful migrator always safe?** No; only when frameworks/scripts implement proper idempotency and history tracking.
20. **Why are two pipelines sharing one DB risky even if each runs one job?** They can collide concurrently or apply versions out of order; use release serialization and DB locks.
21. **Does `pg_isready` prove the app can query the new schema?** No. It checks only that the DB accepts connections at the probe level.
22. **Why withhold `ALTER`/`DROP` from the API runtime role?** Shrinks blast radius on compromise and blocks accidental DDL.
23. **Do named volumes replace database backups?** No; host failure, deletion, or corruption can still destroy data.
24. **Does a migration exiting 0 guarantee data post-conditions?** No; add explicit schema and data verification.
25. **What did running two reader replicas with one migration job demonstrate in the lab?** Migrations belong to a separate release step; replica count does not multiply DDL executions.
26. **Why must SQL script `001` stay immutable after being applied?** Editing it breaks cross-environment history trust and triggers checksum mismatches.
27. **If a table exists while `schema_history` lacks its version, what should you do?** Investigate drift and DB state rather than forcing the ledger entry through.
28. **If the DB drops after startup, does the migration job help the app reconnect?** No; runtime resilience belongs to the application.
29. **In multi-tenant releases, can you blindly migrate all tenants simultaneously?** No; define targeting, concurrency limits, error policies, audits, and rollout strategy.
30. **What determines when it is safe to contract/drop an old column?** Verified backfill completion, zero remaining old replicas, cleared rollback window, and release approval.
31. **Can a SQL transaction roll back an external API call?** No. External side effects need dedicated handling.
32. **What is the most important check before running DDL on production?** Confirm target DB/schema, verified release artifact, backups, compatibility, locking, and a clear owner.

**Key takeaway:** Migrations are **shared database state transitions**, never routine per-container startup steps. **Build a tested artifact → run a single coordinated, versioned, locked, appropriately privileged migration job → verify the schema → then roll out server/worker-only application replicas.** Use **expand–migrate–contract** so old and new apps coexist during transitions. Even with a single runner, still govern transaction/DDL locks, backfills, drift, secrets, backups/rollbacks, release ordering, and monitoring. **Never scale replicas to "rerun migrations" and never treat container restarts as schema upgrades.**
