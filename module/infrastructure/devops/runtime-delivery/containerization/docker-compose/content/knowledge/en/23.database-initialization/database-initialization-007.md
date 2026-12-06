# Managing Sample Data and Preventing Duplicate Seeding

## Lesson Objectives

After this lesson, you can:

- Distinguish **database initialization**, **schema migrations**, **reference data seeding**, **demo seeding**, and **test fixtures** in Docker Compose projects.
- Understand when the PostgreSQL Docker Official Image runs files under `/docker-entrypoint-initdb.d` and why they do not automatically re-run when a named volume already holds a database.
- Design stable business keys, `PRIMARY KEY`/`UNIQUE` constraints, and `INSERT ... ON CONFLICT` statements so seeds can run repeatedly without creating duplicates.
- Use transactions and exit-code checks to prevent partial seeding; distinguish idempotency from exactly-once execution.
- Practice with PostgreSQL 16 in Compose: initialize schema once, run seed twice, compare row counts, and preserve data across `down`/`up`.
- Handle evolving seed versions, concurrent job races, user-data overwrites, test isolation, and safe cleanup.
- Inspect secrets, healthchecks, named volumes, and logs in dev/CI workflows without accidentally deleting real data.

This lesson belongs to the **Database and Initialization** chapter of module **DEVOPS_DOCKER_COMPOSE**. The module focuses on using Docker Compose to declare and run multi-container applications with services, networks, volumes, environment variables, and healthchecks; practicing reproducible dev or integration-test stacks, dependency handling, secrets, persistent data, and troubleshooting runtime issues.

**Core message:** having a seed file execute multiple times in CI and development environments is normal. Safe design ensures **correct data outcomes when seeding runs repeatedly**, rather than merely hoping the command only ever executes once.

## 1. Distinguishing Schema Init, Migrations, Seeds, and Fixtures

The concepts below have distinct lifecycles:

| Type | Function | Appropriate Timing | Safe to Re-Run Freely? |
|---|---|---|---|
| **Bootstrap database** | Create cluster, database, roles, and baseline setup. | When provisioning a brand-new database. | Not by default; depends on tool/data source. |
| **Schema migration** | Create/alter tables, columns, indexes, constraints. | Each schema version upgrade. | Via a version-tracked migration runner; never arbitrarily. |
| **Reference seed** | Lookup codes, currencies, business statuses. | Environment creation and controlled catalog updates. | Yes, if idempotent, with clear ownership and versioning. |
| **Demo seed** | **Dummy** products, users, orders for showcases. | Permitted dev/demo/test environments. | Yes, with stable keys; excluded from production by default. |
| **Test fixtures** | Isolated record sets per test or suite. | Before each test or suite. | Yes, with explicit isolation, rollback, or cleanup. |

For example: creating table `products` is **schema**, while three rows with `sku` `DEMO-BOOK-001`, `DEMO-PEN-001`, `DEMO-NOTE-001` are **seed data**. Do not blindly bundle both and expect editing one SQL file to synchronize every running database.

### 1.1. Why Separate Sample Data from Real Data?

Demo data is frequently modified, deleted, or reset for learning purposes. Real data holds transactions, foreign-key relationships, change histories, or sensitive records. If seeding mixes the two without defining ownership, a rerun can:

- Insert a second record for the same product if new IDs are generated each run.
- Overwrite prices/names a user just edited.
- Wipe real data if the script runs unconditional `DELETE`/`TRUNCATE`.
- Cause test flakiness when multiple jobs seed a shared database.
- Insert records matching an outdated schema after a new deployment.

A sample dataset needs **stable identifiers** and clear environment scoping. Never put PII, real passwords, or production exports into version-controlled seed files.

## 2. PostgreSQL's `/docker-entrypoint-initdb.d` Mechanism

The PostgreSQL Docker Official Image entrypoint processes `*.sql`, `*.sql.gz`, and `*.sh` files under `/docker-entrypoint-initdb.d` when **initializing a data directory without an existing database cluster**.

With `postgres:16-alpine` under its default layout:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: training
      POSTGRES_DB: training
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./init/01-schema.sql:/docker-entrypoint-initdb.d/01-schema.sql:ro

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Here:

- `db_data` is a persistent named volume, not a source code folder.
- `/var/lib/postgresql/data` is the default data path for the **PostgreSQL 16 tag**; other major versions may require different mount/`PGDATA` paths.
- `01-schema.sql` is just a mounted file. The **entrypoint** decides whether to run it.
- `POSTGRES_PASSWORD_FILE` is supported by the official image to read the initial password from a Compose secret file without embedding passwords in YAML.

### 2.1. Timeline: First Run vs Subsequent Runs

```text
Volume does not yet contain a PostgreSQL cluster
    docker compose up -d
        |
        +-- entrypoint invokes initdb
        +-- runs scripts in /docker-entrypoint-initdb.d
        +-- PostgreSQL becomes ready

Volume already contains a PostgreSQL cluster
    docker compose stop / restart / down then up
        |
        +-- entrypoint detects existing data
        +-- DOES NOT replay init scripts
        +-- PostgreSQL opens existing data
```

**Do not confuse** Compose **recreating a container** with the database being **re-initialized**. A container can be replaced by `up --force-recreate` while the named volume remains intact, so `initdb.d` does not re-run.

If you update SQL in `init/01-schema.sql` after a cluster exists, `docker compose restart db` **will not upgrade the schema**. Use versioned migrations or controlled administrative steps instead.

### 2.2. Partial Initialization Failures Are Especially Hazardous

The Docker Official Image warns: if a script in `/docker-entrypoint-initdb.d` fails, the entrypoint may exit **after the cluster has already been created**. On the next restart, it sees a non-empty data directory and **skips the remaining unfinished scripts**.

When facing this:

1. Check logs to identify the failing script and SQL statement.
2. Inspect actual database/cluster state rather than trusting a healthy container status.
3. For environments with data worth keeping, take a backup and repair via controlled migrations.
4. Reset the volume only if the environment is **completely disposable** and you confirmed the exact project/daemon.
5. Never treat `down -v` as the default troubleshooting fix.

References: [Docker Docs — PostgreSQL guide](https://docs.docker.com/guides/postgresql/) and [PostgreSQL Docker Official Image](https://hub.docker.com/_/postgres).

## 3. Stable Business Identifiers and Uniqueness Constraints

### 3.1. Example Prone to Duplicate Records

```sql
INSERT INTO products (name, price_vnd)
VALUES ('Demo Notebook', 45000);
```

If a table has an auto-incrementing ID and no unique business key, each run can insert a brand-new `'Demo Notebook'` row. Matching names alone do not tell the database they represent the same product.

Pick a business key:

```sql
CREATE TABLE products (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    price_vnd BIGINT NOT NULL CHECK (price_vnd >= 0)
);
```

Seed with fixed keys:

```text
DEMO-BOOK-001
DEMO-PEN-001
DEMO-NOTE-001
```

`PRIMARY KEY (sku)` forces the database to reject two records with the same SKU. A system may use natural codes, **dataset-fixed** UUIDs, or composite unique keys like `(tenant_id, external_id)`. What matters is **reusing the exact same key for the same record on every seed run**, never generating fresh random UUIDs.

### 3.2. Unique Constraints Protect Against Race Conditions

An unsafe strategy:

```text
Job A: SELECT WHERE sku='DEMO-BOOK-001' -> not found
Job B: SELECT WHERE sku='DEMO-BOOK-001' -> not found
Job A: INSERT -> succeeds
Job B: INSERT -> duplicates or creates a second row if unconstrained
```

Checking `SELECT` before `INSERT` in application code does not eliminate race conditions. **The database must enforce uniqueness** via primary/unique constraints. To handle conflicts cleanly without throwing errors, pair constraints with `INSERT ... ON CONFLICT`.

### 3.3. Duplicates Must Be Defined by Business Rules

Two rows sharing a `name` are not always duplicates: two tenants can share a product name, and two users can share a name. Clarify:

- Globally unique or per-tenant unique?
- How should casing, whitespace, or external codes be normalized?
- Do foreign keys or histories depend on internal IDs?
- Did duplicates come from datasets, imports, or user actions?

Never "clean up duplicates" with bulk `DELETE` before identifying the **canonical row** and all dependent relationships.

## 4. Two Ways to Use `ON CONFLICT` for Safe Re-Seeding

### 4.1. `DO NOTHING`: Insert Only If Absent

```sql
INSERT INTO products (sku, name, price_vnd)
VALUES
    ('DEMO-BOOK-001', 'Sample Book', 45000),
    ('DEMO-PEN-001', 'Sample Pen', 12000)
ON CONFLICT (sku) DO NOTHING;
```

The first run inserts two products; the second inserts zero duplicates. This fits when you only want to **provide initial defaults** without overwriting existing data.

Things to keep in mind:

- `DO NOTHING` will not update old rows if prices/titles change in the seed file.
- It can mask a **same key, different data** mismatch. If dataset consistency matters, verify contents after seeding.
- It does not swallow all SQL errors: foreign keys, `CHECK` constraints, or permission errors still fail.

### 4.2. `DO UPDATE`: Synchronize Seed-Owned Fields

Example of lookup categories managed strictly by the system:

```sql
INSERT INTO categories (code, title)
VALUES ('BOOK', 'Books')
ON CONFLICT (code) DO UPDATE
SET title = EXCLUDED.title
WHERE categories.title IS DISTINCT FROM EXCLUDED.title;
```

`EXCLUDED.title` is the proposed insert value. `WHERE ... IS DISTINCT FROM ...` avoids rewriting a row when the value has not actually changed.

**Do not blindly apply UPSERT to user-editable fields.** If users are allowed to edit a demo product's price, `DO UPDATE SET price_vnd = EXCLUDED.price_vnd` will overwrite their price every time the seed job re-runs.

### 4.3. Do Not Default to Deleting Tables and Re-Inserting

```sql
-- NOT recommended for real data:
DELETE FROM products;
-- Re-insert all products...
```

This can wipe user records, break foreign keys/audit trails, and leave partial state on errors. **Preventing duplicates** never justifies deleting non-seed data.

Likewise, `CREATE TABLE IF NOT EXISTS` only handles whether a table name already exists; it is **not** a migration framework and does not prove the schema matches the expected version.

Reference: [PostgreSQL 16 — INSERT, ON CONFLICT](https://www.postgresql.org/docs/16/sql-insert.html).

## 5. Transactions and Exit Codes: Avoid Half-Applied Seeds

A dataset may include parent categories and child products connected by foreign keys. If inserting categories succeeds while inserting products fails, the environment can be left half-seeded if statements committed separately.

### 5.1. One Transaction for Related Changes

```sql
BEGIN;

INSERT INTO categories (code, title)
VALUES ('BOOK', 'Books')
ON CONFLICT (code) DO NOTHING;

INSERT INTO products (sku, category_code, name, price_vnd)
VALUES ('DEMO-BOOK-001', 'BOOK', 'Demo Book', 45000)
ON CONFLICT (sku) DO NOTHING;

COMMIT;
```

This snippet **illustrates** a `products` table with a `category_code` column and does not run verbatim against Section 3's simpler table. The full lab below provides both tables and matching columns.

In PostgreSQL, when any statement inside a transaction errors, the transaction enters an aborted state requiring rollback. Running `psql -v ON_ERROR_STOP=1 -f ...` ensures the seed runner **exits non-zero**, halting CI instead of reporting green when SQL failed.

### 5.2. Two Levels to Verify

- **Command result:** `psql` exit code, SQL error logs (without secrets), and transaction status.
- **Database state:** row counts, unique keys, foreign keys, expected seed values, and whether row timestamps changed unexpectedly.

A command exiting with code 0 does not prove the dataset is right if the seed file is missing rows or `DO NOTHING` skipped an unexpected collision.

### 5.3. Idempotency Does Not Guarantee Exactly-Once for All Side Effects

`ON CONFLICT DO NOTHING` ensures **no duplicate row is added for a database key**, yet scripts might still fire triggers, call external services, emit messages, or bump timestamps. Handle those side effects explicitly per business rules. Never treat one `ON CONFLICT` clause as an exactly-once guarantee for an entire workflow.

For large seeds, non-transactional operations, or batched imports, design checkpoints/versioning and workflow-level rollback. The lab uses small SQL fitting cleanly inside one transaction.

## 6. PostgreSQL 16 Lab: Schema Runs Once, Seed Runs Twice

Lab goal: use Docker Compose to create a database, initialize schemas only on a fresh volume, and then **explicitly run seeding twice** while ending with exactly two categories and three demo products. Do not publish the PostgreSQL port to the host.

### 6.1. Prerequisites and Project Structure

- Docker Engine/Desktop running Linux containers with the Compose plugin.
- Able to pull `postgres:16-alpine`.
- Run on an authorized Docker context/test daemon, never against a production host database.
- Source directories/files must exist before `up` since mounts specify `create_host_path: false`.
- Both the dataset and lab password are **dummy**, never real credentials.

```text
pg-seed-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
├── init/
│   └── 01-schema.sql
├── seed/
│   └── seed.sql
└── secrets/
    └── db-password.txt
```

`.gitignore`:

```gitignore
secrets/
*.local.sql
```

`.dockerignore` if build contexts are added later:

```dockerignore
secrets/
**/.env
**/.env.*
```

Demo SQL scripts can be reviewed and committed, whereas real password files must stay out of Git. `.gitignore` does not purge secrets already committed to Git history; if credentials leaked, revoke/rotate them.

### 6.2. The `compose.yaml` File

```yaml
name: pg-seed-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: training
      POSTGRES_DB: training
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - type: bind
        source: ./init/01-schema.sql
        target: /docker-entrypoint-initdb.d/01-schema.sql
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./seed/seed.sql
        target: /tmp/seed.sql
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U training -d training"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 30s

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Explanation:

- `db_data` stores the PostgreSQL cluster at `postgres:16-alpine`'s default path. Data outlives containers.
- `01-schema.sql` mounts at `/docker-entrypoint-initdb.d/01-schema.sql`: the image runs it when creating a fresh cluster.
- `seed.sql` mounts at `/tmp/seed.sql`: present solely as a **file to invoke explicitly**, outside the entrypoint init directory.
- `POSTGRES_PASSWORD_FILE` points to the Compose secret without exposing passwords in YAML.
- `pg_isready` only checks PostgreSQL connection acceptance; **it does not guarantee seeds/schema versions are valid**.
- No `ports` are published, so in-container CLI/apps can use local Unix sockets or network DNS without exposing port 5432 on the host.

### 6.3. The `init/01-schema.sql` File

```sql
CREATE TABLE IF NOT EXISTS course_categories (
    code TEXT PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS course_products (
    sku TEXT PRIMARY KEY,
    category_code TEXT NOT NULL
        REFERENCES course_categories(code),
    title TEXT NOT NULL,
    price_vnd BIGINT NOT NULL CHECK (price_vnd >= 0),
    origin TEXT NOT NULL
        CHECK (origin IN ('seed', 'user')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

`code` and `sku` are **stable business keys**. The foreign key requires every product to reference a valid category. `origin` separates seed rows from app/user-created rows. `created_at` helps verify whether rows were deleted and recreated during subsequent seed runs.

In production systems, schema migrations should be managed by versioned tools; `IF NOT EXISTS` in the lab does not ensure a pre-existing table of the same name has the expected columns/types.

### 6.4. The `seed/seed.sql` File

```sql
BEGIN;

-- Load categories before products referencing them via foreign keys.
INSERT INTO course_categories (code, title)
VALUES
    ('BOOK',   'Books'),
    ('OFFICE', 'Office Supplies')
ON CONFLICT (code) DO NOTHING;

-- Fixed SKUs consistently identify the same records.
INSERT INTO course_products
    (sku, category_code, title, price_vnd, origin)
VALUES
    ('DEMO-BOOK-001', 'BOOK',   'Demo Book',     45000, 'seed'),
    ('DEMO-PEN-001',  'OFFICE', 'Demo Pen',      12000, 'seed'),
    ('DEMO-NOTE-001', 'OFFICE', 'Demo Notebook', 30000, 'seed')
ON CONFLICT (sku) DO NOTHING;

COMMIT;
```

Characteristics:

1. Two categories and three products have fixed keys.
2. The first run inserts missing data.
3. Subsequent runs use `DO NOTHING` to skip existing keys without duplicating rows.
4. No `DELETE`, and no timestamps or random UUIDs used as keys.
5. Does not overwrite conflicting rows. To update reference data, establish an explicit **UPSERT policy**.

### 6.5. Step 1 — Provision Test Password and Check the Model

In `pg-seed-lab`, using Linux/macOS/WSL Bash:

```bash
mkdir -p secrets
umask 077
printf '%s' 'lab-password-not-for-production' > secrets/db-password.txt

docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config --volumes
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force secrets | Out-Null
Set-Content -Path secrets/db-password.txt -Value 'lab-password-not-for-production' -NoNewline
docker compose config --quiet
```

The password here is a **lab dummy string**, never for other environments. In real systems, passwords come from approved secret stores managed outside the repository. `config` commands only validate the model; they do not prove mounts, permissions, and the PostgreSQL process work.

### 6.6. Step 2 — Create Cluster and Verify Tables

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=60 db
```

Wait until `db` reports healthy. First-run logs may show `initdb` and execution of `01-schema.sql`. Once PostgreSQL is running, run `psql` **inside the database container**:

```bash
docker compose exec -T db \
  psql -U training -d training -c "\dt"
```

Expect `course_categories` and `course_products`.

With the PostgreSQL Docker Official Image's default configuration, **local Unix socket connections inside the container** may use trust authentication, so `psql -U training -d training` avoids passing a password on the command line. If your environment customizes `pg_hba.conf` or auth policies, supply credentials via a safe mechanism; this is **not** a recommendation to disable production authentication.

Verify the seed row count **before running the seed**:

```bash
docker compose exec -T db \
  psql -U training -d training -At \
  -c "SELECT count(*) FROM course_products WHERE origin = 'seed';"
```

Expect `0` on a freshly initialized database. If rows already exist, check volumes and project/daemon before proceeding; do not wipe data just to force expected output.

### 6.7. Step 3 — Load Seed Data for the First Time

```bash
docker compose exec -T db \
  psql -U training -d training \
  -v ON_ERROR_STOP=1 -f /tmp/seed.sql
```

Verify:

```bash
docker compose exec -T db \
  psql -U training -d training -At \
  -c "SELECT count(*) FROM course_products WHERE origin = 'seed';"

docker compose exec -T db \
  psql -U training -d training \
  -c "SELECT sku, title, price_vnd FROM course_products ORDER BY sku;"
```

Expect `3` demo products with three SKUs:

```text
DEMO-BOOK-001
DEMO-NOTE-001
DEMO-PEN-001
```

Do not assume row ordering matches `INSERT` order; the query explicitly uses `ORDER BY sku` for deterministic output.

### 6.8. Step 4 — Re-Run the Seed and Compare

Run a **second time**:

```bash
docker compose exec -T db \
  psql -U training -d training \
  -v ON_ERROR_STOP=1 -f /tmp/seed.sql
```

Then verify:

```bash
docker compose exec -T db \
  psql -U training -d training -At \
  -c "SELECT count(*) FROM course_products WHERE origin = 'seed';"

docker compose exec -T db \
  psql -U training -d training \
  -c "SELECT sku, count(*) AS occurrences FROM course_products GROUP BY sku HAVING count(*) > 1;"
```

Expected:

- Row count where `origin='seed'` **remains 3**.
- Duplicate query by `sku` returns **zero rows**.
- `created_at` timestamps did not reset on rerun because `DO NOTHING` neither deletes nor updates existing rows.

Since `sku` has `PRIMARY KEY`, two rows with the same SKU cannot exist under the lab schema. The `GROUP BY` query illustrates the verification check.

### 6.9. Step 5 — Data Survives `down`/`up`

```bash
docker compose down
docker volume ls
docker compose up -d

docker compose exec -T db \
  psql -U training -d training -At \
  -c "SELECT count(*) FROM course_products WHERE origin = 'seed';"
```

Expect `3`. `down` **keeps named volumes** by default, so PostgreSQL opens the existing cluster. `01-schema.sql` does not automatically re-run, and `seed.sql` remains merely a mounted file.

This assumes you use the **same Docker context, project name, and volume mapping**. Changing `-p` or the Docker daemon may create a fresh volume and show an empty database, even though the old volume was not necessarily deleted.

### 6.10. Step 6 — When Seed File Contents Change

If you change the title of `DEMO-PEN-001` in `seed.sql` and re-run with `DO NOTHING`, the existing row's title **does not change**. That preserves existing rows by design. To sync seed-owned fields, use a reviewed UPSERT or versioned migration.

Because `seed.sql` is mounted **file-to-file**, some editors performing atomic renames on save can leave the container still seeing the old file inode across the bind mount. If edits appear ignored, inspect `/tmp/seed.sql` inside the container (only for non-sensitive SQL) and recreate the lab service when needed.

### 6.11. Step 7 — Controlled Lab Cleanup

Keep the volume to continue practicing:

```bash
docker compose down
```

Only when the data is **completely disposable** and you confirmed the right Docker context/project:

```bash
# WARNING: removes the lab project's named volume and all data inside it.
docker compose down -v
```

Never run `down -v` on a real database or unbacked-up volume. Never run broad `docker volume prune` to "fix" seed errors: that can impact other projects on the same daemon.

## 7. Why Can Seeds Duplicate Even When Init Scripts Run Once?

Multiple paths can cause the same dataset to be re-applied:

| Scenario | Mechanism | What Must Be Controlled |
|---|---|---|
| PostgreSQL entrypoint on new volume | `/docker-entrypoint-initdb.d` runs on first boot. | Fresh schema/data, script order, and error behavior. |
| Pipeline calls `psql -f seed.sql` per job | Every CI run can execute seed. | Idempotency, exit codes, job isolation. |
| Two API replicas seed on startup | Two processes write DB concurrently. | Avoid seeding in every replica startup; dedicated job and unique constraints. |
| Seed job has wrong restart policy | Job finishes yet restarts again. | One-shot semantics; avoid indiscriminate `restart: always`. |
| Seed generates fresh `uuid()` per object | Data key differs on every run. | Use stable/deterministic keys. |
| `ON CONFLICT DO UPDATE` updates all fields | No duplicate rows, yet data gets overwritten. | Update only seed-owned fields. |
| Test fixtures lack cleanup | Subsequent test sees previous test's rows. | Transaction rollback, separate schemas/databases. |
| CSV file has internal duplicates | Single batch contains multiple rows per business key. | Deduplicate source before merging. |
| Operator invokes seed manually | A "run-once" script gets run again. | DB constraints, transactions, version markers. |
| Each `up` uses a new project name | Each project creates a different volume. | Know which DB you target; do not mistake new volume for lost data. |

**Where seeds are invoked** and **whether seeds can re-run safely** are separate questions. You cannot rely solely on Docker Compose to enforce the business rule "seed once in the database's entire lifetime."

### 7.1. Seeding from Multiple Services Can Trigger Races

Suppose both API and worker share a database and both run:

```text
startup:
  if not exists product('DEMO-BOOK-001'):
      insert product('DEMO-BOOK-001')
```

If both processes check before either inserts, both attempt the write. Unique constraints prevent duplicates, yet multi-table jobs should still **run independently** with transactions and coordination.

In multi-replica deployments, run seeding as a **data preparation step before apps accept traffic**, rather than embedding seed logic in every API instance. Even with a single designated owner, idempotency remains essential because jobs can be retried after crashes or network outages.

### 7.2. `down`, Recreate, and "Empty Volume" Are Three Different Events

- `docker compose restart db`: restarts the existing container; does not empty the data directory.
- `docker compose up -d --force-recreate db`: replaces the container; named volume remains unless mapping/name changed or deleted separately.
- `docker compose down` then `up`: keeps named volumes by default.
- `docker compose down -v`: **can delete top-level named volumes** and data; requires serious caution.
- Changing project name via `-p` or `COMPOSE_PROJECT_NAME`: Compose creates a **different** volume under the new project name; the old volume is not necessarily gone.
- Switching Docker context: operating against **another daemon**, so older local volumes do not show up.

Therefore, if a seed appears missing or the database looks empty, verify **database, Docker context, project, and mount path** first before touching volumes.

## 8. Separating Workflows for Dev, CI, and Production

### 8.1. Local Development

Sample data should:

- Use clear prefixes/codes like `DEMO-*` to lower collision risks with real keys.
- Use fake data with zero PII or production passwords.
- Have an explicit, safely repeatable seed command.
- Store the database in a **named volume owned by an isolated project**.
- Reset only when the developer **explicitly requests it**, never tying volume deletion to `up`.

For the lab, `docker compose exec -T db psql ... -f /tmp/seed.sql` is straightforward to observe. Larger projects can use a task runner or one-shot service, still enforcing transactions and proper DB privileges.

### 8.2. CI and Integration Testing

CI aims for **reproducible environments** with zero cross-contamination.

Suggested flow:

```text
Assign dedicated project per job
        |
        v
Start PostgreSQL / wait healthy
        |
        v
Apply versioned schema migrations
        |
        v
Run idempotent seed + check exit code
        |
        v
Verify row counts, keys, foreign keys
        |
        v
Run integration tests
        |
        v
Collect sanitized logs
        |
        v
Clean up exact project per data policy
```

When multiple CI jobs share a Docker daemon, pass a unique project name via `-p`:

```bash
# Example; job ID must be CI-generated with valid characters.
docker compose -p ci_seed_job_123 up -d
docker compose -p ci_seed_job_123 ps
```

**Note:** when using `-p`, `config`, `exec`, and `down` in that job must all pass the **same project name**. Never switch project names mid-job and assume you are inspecting the same database.

If concurrent test cases mutate the same demo row, idempotent seeding **does not provide test isolation**. Use transaction rollbacks, separate databases/schemas, distinct fixture keys, or controlled cleanup.

### 8.3. Production and Staging

Production **should never automatically load demo records** just because they ship with the repository. Only load necessary reference codes through a reviewed process:

- Reference datasets/codes are version-controlled, approved, and have clear ownership.
- Run migrations before seeding if schemas changed.
- Maintain consistent backups and rollback options if seeding touches critical data.
- Use a least-privilege DB role; never grant superuser to every seed runner.
- Forbid bulk `DELETE`/`TRUNCATE` merely to fix duplicates.
- Log inserted/skipped/updated counts and seed version; **never log tokens, passwords, or sensitive data**.
- Never use production credentials in labs, even when Compose YAML only holds `*_FILE` paths.

In particular, modifying `POSTGRES_PASSWORD_FILE` after database initialization **does not change the PostgreSQL user's password**. Credential rotation is a separate database administration workflow.

## 9. Managing Evolving Seed Datasets Across Versions

When a dataset grows from three products to five, or category names change, pick an explicit policy.

| Policy | Fits | Risks/Limitations |
|---|---|---|
| **Insert missing** via `DO NOTHING` | Demo records created only if absent. | Editing seed files does not update existing rows. |
| **Field-ownership UPSERT** | System-managed reference data. | Easily overwrites user-owned fields if unreviewed. |
| **Versioned seed batch** | Critical datasets needing auditing and upgrades. | Requires tracking, transactions, and runner coordination. |
| **Staging import + merge** | Large CSV/batches needing normalization and dedup. | Needs key checks, row counts, and transaction limits. |
| **Isolated test reset** | Disposable test fixtures. | Unsafe on shared environments or real data. |

### 9.1. A Seed Version Tracking Table

```sql
CREATE TABLE applied_seed_batches (
    seed_key TEXT PRIMARY KEY,
    checksum TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Example keys:

```text
reference-categories-v1
reference-categories-v2
demo-catalog-v3
```

A reliable seed runner should:

1. Verify schema version, DB context, and privileges before running.
2. Check whether the batch key and checksum are already recorded.
3. If absent, apply data changes inside a **concurrency-coordinated transaction**.
4. Record the batch marker **in the same transaction** as the data changes.
5. If the same seed key appears with a different checksum, **fail with a conflict** instead of silently executing an altered script.
6. Roll back and exit non-zero on error.
7. Maintain reviewed repair/rollback procedures for reference data changes.

**Do not** merely append `INSERT INTO applied_seed_batches ... ON CONFLICT DO NOTHING` and assume everything is exactly-once. If markers and data span separate transactions or uncoordinated runners execute concurrently, partial states/races can still occur.

### 9.2. Contention Between Multiple Seed Jobs

Unique constraints guard against **key duplicates**, not against:

- Two dataset versions overwriting fields out of order.
- Migrations and seeds contending on schemas/locks.
- Two jobs spiking database load.
- Triggers and external side effects firing multiple times.

You can use database advisory locks, scheduler/job locks, or runners with migration history. Locking is only one **coordination layer**; data constraints, transactions, and version policies remain essential.

### 9.3. Loading Multi-Row CSV Data

For large CSV/bulk imports:

1. Load into a staging table.
2. Normalize keys, encoding, whitespace/casing per business rules.
3. Remove or resolve duplicates **within the source first**.
4. Validate foreign keys and target-table constraints.
5. Merge via `INSERT ... SELECT ... ON CONFLICT` as appropriate.
6. Record source, inserted, skipped, updated, and rejected counts; reconcile before/after.
7. Manage batch sizes and deadlocks under high concurrency.

An `INSERT ... ON CONFLICT DO UPDATE` where multiple source rows hit **the same target row** within one statement can be rejected by PostgreSQL (cardinality violation). Deduplicate the source before merging instead of relying on accidental ordering.

## 10. A Compose Seed Job Does Not Replace Idempotency

### 10.1. Waiting for DB Healthy Does Not Guarantee Schema Readiness

Conceptual example:

```yaml
services:
  seed_job:
    image: example/seed-runner:1.0
    depends_on:
      db:
        condition: service_healthy
```

`service_healthy` makes Compose wait for the database healthcheck when starting the job. Yet PostgreSQL `pg_isready` only shows the database is **accepting connections**, not that new schema migrations applied or old seeds match expected versions.

`example/seed-runner:1.0` is only a hypothetical image and cannot run without a real program and credentials. For real runners, enforce timeouts, schema checks, transactions, exit codes, and proper secret provisioning.

### 10.2. `service_completed_successfully` for One-Off Jobs

If an app must wait for a seed job to finish, Compose offers:

```yaml
services:
  app:
    image: example/app:1.0
    depends_on:
      seed_job:
        condition: service_completed_successfully
```

This expresses **waiting for the seed job to exit cleanly during startup**. It does not turn seeding into an operation that can only ever execute **once in the database's lifetime**. When the job runs again in a later deployment, the script still needs idempotency.

A short-lived seed job should not configure `restart: always` just to "self-heal": if it finishes cleanly and restarts, it will repeatedly replay dataset loading. Match retry/job-lifecycle policies to your orchestrator.

### 10.3. Avoid Seeding on Every API/Worker Startup

If an API scales to three replicas and every instance seeds at startup:

- The database receives three jobs potentially competing for locks.
- Startup time increases.
- Two app versions could seed two conflicting data versions.
- A seed failure in one instance can leave others running against inconsistent state.

Better: make migrations/seeding an **explicit deploy step** with a single owner before applications start. Keep primary/unique constraints in place anyway because that job can still be retried.

### 10.4. Privileges and Passwords for Seed Runners

In the lab, `psql` runs **inside the DB container** over a local Unix socket, which works well for learning. Production should run a standalone seed runner using:

- A DB role granted only the privileges needed on seed/migration tables.
- Credentials supplied via Compose secrets or a secret manager.
- Connections over service DNS `db` on the Compose network, never hard-coding container IPs.
- Connection timeouts, categorized authentication errors, and clear exit codes.
- No passwords in Docker Compose YAML, command-line args, or logs.

**Do not assume** PostgreSQL's `psql` client supports an invented variable named `PGPASSWORD_FILE`. `libpq` supports `PGPASSFILE`/passfiles with specific format and permissions; just because the server image supports `POSTGRES_PASSWORD_FILE` at **server init** does not mean every client reads `*_FILE` variables the same way.

## 11. Detecting and Cleaning Pre-Existing Duplicate Data

Idempotent seeds **prevent new key duplicates via constraints**, but do not automatically fix tables that already hold duplicates.

### 11.1. Choose the Right Business Key Before Scanning for Duplicates

Example on a **hypothetical legacy** table `legacy_products` lacking a unique constraint:

```sql
SELECT sku, COUNT(*) AS duplicate_count
FROM legacy_products
GROUP BY sku
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC, sku;
```

This query **does not run against the lab**, since the lab's `course_products` already enforces `PRIMARY KEY(sku)`. It illustrates finding duplicates in legacy tables. In practice, check:

- Are keys case-sensitive?
- Can the same `sku` appear across two different tenants?
- How are NULL values or normalization handled?
- Can two rows validly share a name?

Never run `GROUP BY title` and delete matching titles when the real business uniqueness key is SKU or `(tenant_id, external_id)`.

### 11.2. Safe Duplicate Remediation Workflow

1. Stop jobs that could keep generating duplicates.
2. Export a report of duplicate key groups, origins, and related rows.
3. Take a **consistent** backup and test restoring it in an isolated environment.
4. Select the row to keep per business rules, not blindly "keep lowest ID."
5. Re-point foreign keys and dependent state as needed.
6. Reconcile audit logs, event history, and related side effects.
7. Clean up data safely via reviewed migrations.
8. Add the unique constraint once data is clean.
9. Run the idempotent seed multiple times and verify data after each run.

**Never blindly run `DELETE WHERE id NOT IN (SELECT MIN(id) ...)`**; it can delete referenced rows or discard the wrong canonical record.

### 11.3. When `DO NOTHING` Skips Unexpected Data

Suppose SKU `DEMO-PEN-001` already exists with a price/title differing from the seed file.

- If it is a **user-owned row**, do not overwrite it; report that seeding skipped it per policy.
- If it is a **seed-owned reference row**, apply a field-scoped UPSERT or versioned migration.
- If a real SKU collided with a demo SKU, change key conventions or fix data first rather than hiding the conflict.
- If the dataset must match exact values, add a post-seed **verify expected values** step that fails on mismatch.

A solid idempotent script can re-run safely while still **flagging mismatches** when actual data fails expectations; those two goals do not conflict.

## 12. Common Troubleshooting

| Symptom | Possible Cause | Verification and Fix |
|---|---|---|
| Edited `init.sql`, database did not change | Named volume already has cluster; `/docker-entrypoint-initdb.d` does not replay. | Inspect volume/PGDATA and migration versions; do not delete real volumes. |
| `up -d` succeeded yet seed tables are empty | Seed file is only mounted at `/tmp/seed.sql`, not executed yet. | Run the explicit seed step and check exit code. |
| Every seed run adds identical duplicate rows | Generates fresh IDs, lacks stable business key or constraint. | Use stable keys and `PRIMARY KEY`/`UNIQUE`. |
| `duplicate key value violates unique constraint` | Inserts existing keys without conflict policy, or source has duplicates. | Check keys, add `DO NOTHING`/UPSERT per semantics, dedup source file. |
| Ran seed twice, row count stayed same yet titles didn't update | `ON CONFLICT DO NOTHING` preserves old rows. | Clarify field ownership; use UPSERT only if synchronization is desired. |
| User-edited data was lost | `DO UPDATE` overwrote user-owned fields or script used DELETE. | Separate seed-owned vs user-owned fields, remove destructive ops, restore if needed. |
| Seed script applied only halfway | Missing transaction, errors didn't propagate exit code, or concurrent writers. | Use transactions/`ON_ERROR_STOP`; verify state before retrying. |
| Init entrypoint failed, container restart skips remaining scripts | Cluster partially initialized; data dir non-empty. | Read logs, backup/repair/migrate; reset only for disposable labs. |
| `psql: relation does not exist` | Init schema skipped on old volume, wrong DB selected, or migration unapplied. | `\dt`, verify DB/schema/version/context. |
| Foreign key violation | Wrong seed order; parent row missing. | Load parents before children and verify referenced keys. |
| `docker compose config --quiet` passed yet `up` failed on mount | Missing SQL/secret source file, bad permissions, invalid host path. | Inspect source files and Docker daemon/context. |
| `POSTGRES_PASSWORD_FILE` valid yet `psql` client fails auth | Client differs from server init mechanism; TCP vs socket auth differs. | Use libpq-supported credential providers/passfiles; do not print passwords. |
| CI tests pass inconsistently (flaky) | Shared DB, leftover fixtures, concurrent seed jobs. | Isolate projects/schemas, roll back fixtures, coordinate jobs. |
| `down`/`up` shows empty database | Changed project name, Docker daemon, or volume name/mount target. | Run `docker context show`, `docker volume ls`; check project and volume source. |
| Lost all data after `down -v` | `-v` removed the project's named volume. | Check backups and restore; stop running cleanup commands. |
| UPSERT causes triggers to fire continuously | `DO UPDATE` updates rows even when values match. | Add `WHERE ... IS DISTINCT FROM ...` when appropriate. |
| SQL file has two rows with same key in one UPSERT batch | Single statement touches same target row twice. | Deduplicate staging/source before merging. |
| Healthcheck healthy yet seed SQL fails | `pg_isready` does not verify schema/dataset. | Run migrations/seeds, inspect exit codes and query data. |

**Safety note:** never run data-deletion commands or `down -v` just to "see if init scripts run again" in an environment holding data worth keeping.

## 13. Pre-Seeding Checklist for Any Environment

| Check | Acceptance Criterion |
|---|---|
| **Right target?** | Docker context, Compose project, DB/schema, and volume verified. |
| **Right source?** | Dataset versioned/committed, containing no passwords, PII, or unauthorized production copies. |
| **Right schema?** | Migrations applied; tables/columns/constraints compatible. |
| **Right keys?** | Stable business keys with DB-level unique/primary constraints. |
| **Right conflict policy?** | `DO NOTHING` or UPSERT with explicit field ownership. |
| **Transactional?** | Small seeds wrapped in transactions; failures return non-zero. |
| **Concurrency control?** | No conflicting seed versions running concurrently; owner/locks enforced if needed. |
| **Post-run verification?** | Verify row counts, keys, foreign keys, and expected values. |
| **Backups?** | Critical data has consistent backups and a rollback path. |
| **Safe cleanup?** | Never delete named volumes or rows belonging to other environments. |
| **Safe logging?** | Log version, timestamp, inserted/skipped/error counts; never log credentials or sensitive rows. |

### 13.1. A Clear Deployment Flow

```text
Verify context/project/database
               |
               v
        Is DB healthy?
               |
               v
    Schema/migrations valid?
               |
               v
    Run transactional seed
               |
               v
      Verify keys and counts
               |
        +------+------+
        |             |
       PASS          FAIL
        |             |
        v             v
   Run app/tests   Halt pipeline,
                   diagnose and recover,
                   DO NOT delete volumes blindly
```

`docker compose config --quiet` validates only the **Compose model**. Accepting a seed run requires inspecting **actual DB data state** after execution.

## 14. Self-Assessment Exercises

### Question 1 — Init File Changed Yet Schema Unchanged

You edit `init/01-schema.sql` and run `docker compose restart db`, yet the new column does not appear.

**Answer:** The volume already contains a cluster; the official PostgreSQL image does not re-run init scripts on an initialized data directory. Use versioned migrations instead of deleting volumes worth keeping.

### Question 2 — Running a Seed Twice

An SQL file contains only:

```sql
INSERT INTO products (sku, name, price_vnd)
VALUES ('DEMO-PEN-001', 'Pen', 12000);
```

The table has `PRIMARY KEY (sku)`. What happens on the second run?

**Answer:** The first run inserts successfully if the table is valid and the key is absent. The second run fails with a unique constraint violation and **does not create a duplicate**. To allow error-free reruns on existing keys, add `ON CONFLICT (sku) DO NOTHING` or an explicitly scoped UPSERT.

### Question 3 — Random UUIDs in Datasets

A script generates a fresh UUID every time for the same demo product.

**Answer:** Uniqueness on UUID does not prevent logical duplicates because each run produces a different UUID. Use stable business keys or fixed UUIDs alongside business-level unique constraints.

### Question 4 — UPSERT Overwriting User Data

A user changes the price of a demo row. Seeding subsequently runs `DO UPDATE SET price_vnd = EXCLUDED.price_vnd`.

**Answer:** The user's price will be overwritten by the seed. Define whether each field is seed-owned or user-owned, then pick `DO NOTHING`/scoped UPSERT or migrations accordingly.

### Question 5 — Two Concurrent CI Jobs

Both jobs `SELECT` and see the SKU missing, then both `INSERT`.

**Answer:** This is a race condition. DB unique constraints and `ON CONFLICT` prevent duplicate records; multi-table/versioned workflows also need transactions and orchestration locks.

### Question 6 — How Does `down` Differ from `down -v`?

You want to stop the stack and start again without losing the database.

**Answer:** `docker compose down` preserves named volumes by default; `down -v` can delete project named volumes and their data. Ensure context/project/names stay unchanged across commands.

### Question 7 — Does `service_healthy` Mean the Schema Is Valid?

A seed job waits for PostgreSQL healthy, yet its SQL fails because a new column is missing.

**Answer:** No. Healthchecks only verify DB probes like `pg_isready`, not schema migrations or seed versions. Run migrations before seeding and verify data state.

### Question 8 — Mid-Initialization Script Failure

`/docker-entrypoint-initdb.d/01-schema.sql` creates table A and fails on table B. The container restarts and skips init scripts.

**Answer:** The data directory already registered as initialized, so the entrypoint does not replay scripts. Inspect logs/state, fix via migrations/repair, or reset only on **disposable labs** — never delete production volumes.

### Question 9 — CSV File with Two Rows Sharing an SKU

A single UPSERT statement ingests both rows, each carrying a different price.

**Answer:** Resolve duplicates **within the source** before merging. PostgreSQL can throw a cardinality violation when `ON CONFLICT DO UPDATE` attempts to affect the same target row more than once in one statement.

### Question 10 — Parallel Fixtures

Two test suites modify the same shared seed record, causing intermittent failures in the slower suite.

**Answer:** Idempotent seeding does not provide test isolation. Use transaction rollbacks, distinct fixture keys, or separate databases/schemas per suite, with controlled cleanup.

### Lesson Completion Checklist

- I distinguish init scripts, schema migrations, reference seeds, demo seeds, and test fixtures.
- I understand `/docker-entrypoint-initdb.d` runs only when the PostgreSQL data directory is uninitialized.
- I do not expect `restart`/`up` to replay SQL against an existing volume.
- I know how to pick stable business keys, unique constraints, and `ON CONFLICT` to prevent duplicate loading.
- I understand the difference between `DO NOTHING` and `DO UPDATE` regarding user-owned data.
- I can configure Compose with PostgreSQL 16, a named volume, a secret file, and separate SQL files.
- I understand running seeding once and twice while verifying counts/keys do not grow.
- I know `down` keeps named volumes by default while `down -v` can destroy data.
- I understand the need for transactions, exit codes, versioning, backups, and concurrency control.
- I will never delete real databases to "reset seeds."

## References

- [Docker Docs — PostgreSQL guide](https://docs.docker.com/guides/postgresql/) — init script mechanics and persistent data.
- [PostgreSQL Docker Official Image](https://hub.docker.com/_/postgres) — `/docker-entrypoint-initdb.d`, existing data directories, `POSTGRES_PASSWORD_FILE`, and local socket authentication.
- [PostgreSQL 16 — INSERT / ON CONFLICT](https://www.postgresql.org/docs/16/sql-insert.html) — `DO NOTHING`, UPSERT, and conflict constraints.
- [PostgreSQL 16 — Constraints](https://www.postgresql.org/docs/16/ddl-constraints.html) — unique, primary/foreign keys, and `CHECK`.
- [PostgreSQL 16 — Transactions](https://www.postgresql.org/docs/16/tutorial-transactions.html) — `BEGIN`, `COMMIT`, and `ROLLBACK`.
- [PostgreSQL 16 — psql](https://www.postgresql.org/docs/16/app-psql.html) — `-f`, `-v ON_ERROR_STOP`, and exit codes.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — named volumes and data lifecycles.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — `down` and `down -v`.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) — supplying passwords via files rather than embedding in YAML.
- [Docker Docs — Startup order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on` and `service_healthy`.
