# Database and Initialization

## Backing Up Before Changes and Verifying Recoverability

A Docker Compose stack can start PostgreSQL cleanly, preserve data across container recreations, and report **healthy** on every healthcheck. Yet when a team prepares to run a schema-changing migration, update thousands of rows, or upgrade an application release, those signals **do not prove you can return to the pre-change state**.

Suppose a new release adds a **status** column to the **orders** table. If the migration errors, rows get mis-updated, or the new app turns out incompatible with the schema, you need to know clearly:

- **When was a copy of the pre-change data taken?**
- **Where is it stored, and is it isolated from the named volume being modified?**
- **Can PostgreSQL read the artifact and restore it into a usable database?**
- **Do schemas, row counts, and business figures after restore match the recovery point?**
- **If an incident occurs, how much data can be lost and how long does recovery take?**

This lesson belongs to the **Database and Initialization** chapter of module **DEVOPS_DOCKER_COMPOSE**. The module focuses on using Docker Compose to declare and run multi-container applications with services, networks, volumes, environment variables, healthchecks, dependencies, and secrets; building reproducible dev or integration-test stacks, protecting persistent data, and handling runtime issues. Here, the emphasis is not just **taking a backup**, but **establishing a verified checkpoint before mutating a database**.

> **Operational principle:** Before any risky change to data, identify a recovery point, take a consistent backup, store the copy in an appropriate location, and **test restoring into a separate environment**. The mere existence of a dump file or a named volume is never enough to prove recoverability.

### 1. Learning Objectives

After this lesson, you can:

1. Distinguish **first-time database initialization**, **migrating an existing database**, and **restoring from a recovery point**.
2. Explain why **`docker compose restart/up/down`** does not automatically re-run init scripts or create backups.
3. Build a **pre-change backup** checklist prior to migrations, bulk updates, or image upgrades.
4. Create a **PostgreSQL custom-format logical dump** with **`pg_dump`** from a source container.
5. Copy the dump outside the source volume using **`docker compose cp`**, recording timestamp, size, checksum, and storage location.
6. Stand up **`restore_db`** on an **independent named volume** without conflicting init scripts, and run **`pg_restore`** into an empty database.
7. Verify **pre-migration** data using row counts, monetary totals, constraints/schemas, and queries via Compose service names.
8. Run a controlled migration on the source, verify the outcome, and compare it against the restored recovery point.
9. Recognize the limits of **`pg_dump`**, the role of roles/ACLs, uploaded files, physical backups/WAL/PITR, RPO, and RTO.
10. Analyze failure-response options without reflexively running **`down -v`**, **`volume rm`**, or restoring over the source database.

### 2. Three Activities Frequently Confused

| Activity | When Does It Happen? | Goal | Not Automatically Guaranteed |
|---|---|---|---|
| **Initialization** | First time the official PostgreSQL image creates a cluster on an empty data dir | Create initial database, tables, seed data | Re-running on every start |
| **Migration** | When a populated database needs structural or data changes | Move schema/data to a new version | Full rollback if it fails or writes wrong data |
| **Backup** | Before/after changes on schedule or at checkpoints | Save a data state for potential recovery | Artifact left the failure domain or restores cleanly |
| **Restore** | During recovery drills or after an incident | Rebuild state from a valid backup | Business readiness if roles, files, or app versions are missing |
| **Recreate container** | When Compose builds a new container from image/config | Swap process/container while keeping declared mounts | Reverting named volume data back before migration |

**Important for the official PostgreSQL image:** **`.sql`/`.sh`** scripts in **`/docker-entrypoint-initdb.d/`** are processed **when the data directory is uninitialized**. If the named volume already holds a PostgreSQL cluster, the entrypoint **does not re-run init scripts** simply because a container restarts or an image rebuilds. Therefore, dropping a migration file into the init directory and running **`docker compose up -d`** is not a reliable migration strategy for existing databases.

Example:

~~~text
First run:
  empty volume → initdb → create appdb → run 001_schema_seed.sql

Subsequent runs:
  existing volume → PostgreSQL reuses existing cluster
                  → does not automatically re-run 001_schema_seed.sql

When schema changes are needed:
  define recovery point → pg_dump → restore drill
                        → explicit migration → post-change verification
~~~

### 3. A Named Volume Is Persistent, Not a Pre-Change Copy

In Compose, a base file may declare:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
~~~

When container **`db`** is recreated and reattaches the same **`db_data`**, the database normally still holds previous records. That is **persistence across container lifecycles**.

Yet if you execute:

~~~sql
UPDATE orders SET amount_cents = 1;
~~~

and commit the bad update, the volume remains physically intact while **the business contents have been altered**. Recreating the container will not roll back values committed in that transaction.

Incidents a volume cannot protect against on its own:

- Accidentally dropping tables or deleting data via SQL.
- A migration with a faulty **`WHERE`** clause modifying too many rows.
- Database storage corruption or host/disk failure.
- Malware or compromised accounts deleting both volumes and co-located backups.
- Incompatible major version or extension upgrades.
- Applications writing new-schema data while needing to roll back to an older app version.

**Never run `docker compose down -v` to "try re-initializing cleanly"** on databases holding data worth keeping. The **`-v`** flag can delete project named volumes. Once the source volume is gone, Docker creates a fresh empty volume and runs init scripts as a brand-new system; that **does not recover old data**.

### 4. Why Must Backups Be Taken Before the Change?

A recovery point created after a bad migration commits may hold **the corrupted data itself**. Backup timing is therefore a critical part of the change plan.

~~~mermaid
flowchart LR
    Old["Source DB<br/>schema v1, valid data"] --> Backup["Pre-change backup<br/>snapshot v1"]
    Backup --> Copy["Artifact stored outside volume"]
    Copy --> Drill["Restore drill on isolated DB/volume"]
    Drill --> Validate{"Verification passed?"}
    Validate -->|"No"| Fix["Halt change<br/>fix backup/restore plan"]
    Validate -->|"Yes"| Change["Run migration v1 → v2"]
    Change --> Check{"Post-migration checks pass?"}
    Check -->|"Pass"| Continue["Proceed with release/traffic per plan"]
    Check -->|"Fail"| Recover["Choose rollback/restore/cutover<br/>per RPO/RTO and new transactions"]
~~~

This ordering **reduces risk**, rather than promising zero data loss. After the backup is taken, the source application may continue writing transactions. Restoring entirely back to the old checkpoint **can lose writes newer than that point**. Design for **RPO**, freeze writes during cutover where appropriate, or pair physical backups with **WAL/PITR** for closer recovery points.

### 5. Pre-Change Checklist for Risky Database Operations

Before running migrations, bulk data updates, or image upgrades, record:

| Check Area | Questions to Answer |
|---|---|
| **Scope** | Which databases, schemas, tables, and uploaded files are impacted? |
| **Versions** | Which PostgreSQL major/minor, extensions, image digest, app version, and migration revision? |
| **Baseline data** | Which business metrics serve as reconciliation evidence (counts, sums, sample records)? |
| **Recovery point** | When was the backup taken, by whom, logical or physical, and is PITR required? |
| **Artifact** | Where is the file stored, size/checksum, access permissions, and encryption? |
| **Failure domain** | Does the backup exist outside the volume/host/account that could fail or be deleted together? |
| **Recovery** | Has it been restored to an isolated environment and passed queries/integration tests? |
| **Compatibility** | Can the old app version use the restored schema? Do roles/secrets also need recovery? |
| **RPO** | How many transactions/data is the maximum acceptable loss upon recovery? |
| **RTO** | How long at most can provisioning a new DB, restoring, verifying, and switching traffic take? |
| **Go/no-go decision** | Who verifies the backup/restore test passed before migration is authorized? |
| **Remediation** | On failure, can DDL roll back, or do we restore snapshot, PITR, or fix forward? |

**Do not simply log "backup OK"** in change tickets. A useful record lists **backup ID, UTC timestamp, checksum, PostgreSQL version, restore-test outcome, and verification figures**.

### 6. Choosing a Consistent PostgreSQL Backup Mechanism

Backup approaches are not freely interchangeable:

| Approach | Best Suited For | Notable Limitations |
|---|---|---|
| **`pg_dump -F c`** | Logical snapshot of **one database**, restored via **`pg_restore`**; handy before small/medium migrations | Excludes cluster-wide globals and does not provide PITR alone |
| **`pg_dumpall`** | Broader logical backup including globals depending on options | Evaluate restore flexibility, performance, and size; does not replace PITR |
| **`pg_dumpall --globals-only`** | Roles and certain cluster-wide objects | Must be paired with database backups if apps depend on those objects |
| **Physical base backup + WAL archiving** | Whole PostgreSQL cluster recovery and **point-in-time recovery (PITR)** | More complex; requires WAL monitoring, retention, version matching, and drills |
| **Coordinated storage snapshots** | Systems supporting consistent snapshots with proper DB quiesce procedures | Uncoordinated live filesystem snapshots can be inconsistent |
| **Direct `cp`/`tar` of `PGDATA` while DB writes** | **Should not** be treated as a proper database backup | Files and WAL may be captured in an inconsistent state |

**`pg_dump`** produces a consistent logical snapshot of the targeted database while running. It does not require stopping PostgreSQL. However, if an application stores **uploaded files on another volume**, a database dump alone may not capture a globally consistent system state. With multiple databases, services, or object stores, inventory and coordinate cross-component checkpoints.

The lab uses **custom-format `pg_dump`** to illustrate pre-migration checkpoints and real restores. That is a bounded learning approach, **not a complete production backup design**.

### 7. Lab: PostgreSQL Init → Backup → Restore Drill → Migration

We build a **three-service** Compose stack:

- **`db`:** PostgreSQL 16 Alpine, source data on named volume **`source_data`**, receiving first-run init scripts at **`/docker-entrypoint-initdb.d`** and migration files at **`/migrations`**.
- **`inspector`:** PostgreSQL client image connecting via Docker DNS service names to run verification queries without publishing PostgreSQL ports to the host.
- **`restore_db`:** independent PostgreSQL instance under the **`restore`** profile so it stays off during **default `up`**, using named volume **`restored_data`**. **Do not mount init seed scripts** into `restore_db`, keeping the target database empty for `pg_restore`.

Services share a local secret file for **lab-only** passwords. Named volumes are isolated so restore tests never write over source data.

#### 7.1. Safety Prerequisites and Boundaries

You need a working Docker Engine, Docker Compose V2 plugin, terminal, editor, and initial Internet access to pull **`postgres:16-alpine`**. Run the exercise inside a **fresh test project**, never using production data and **never running volume-reset commands** against other projects.

Directory structure:

~~~text
db-prechange-lab/
├── compose.yaml
├── .gitignore
├── secrets/
│   └── db_password.txt
├── db/
│   ├── init/
│   │   └── 001_schema_seed.sql
│   └── migrations/
│       └── 002_add_status.sql
└── backups/
    └── (initially empty)
~~~

Pre-create **`secrets`**, **`db/init`**, **`db/migrations`**, and **`backups`** along with their files. **All `docker compose` commands below run from inside `db-prechange-lab`.**

Contents of **`secrets/db_password.txt`**:

~~~text
lab-only-unsafe-password
~~~

This is an **illustrative** password, never to be reused for real data. The source secret file still sits on the host filesystem; restrict read permissions, never commit to Git, and never print to logs. For production, use a secret manager, encryption, rotation, and organization access controls.

Contents of **`.gitignore`**:

~~~gitignore
secrets/
backups/
~~~

Remember: **`.gitignore` only keeps Git from tracking untracked files**; it does not erase secrets committed in prior history and is not filesystem security. Database backups can hold PII/financial records and require protection equivalent to the source database.

#### 7.2. First-Run Initialization Script

Create **`db/init/001_schema_seed.sql`**:

~~~sql
-- Runs automatically only when the official PostgreSQL image initializes an empty PGDATA.
CREATE TABLE customers (
    id integer PRIMARY KEY,
    email text NOT NULL UNIQUE,
    customer_name text NOT NULL
);

CREATE TABLE orders (
    id integer PRIMARY KEY,
    customer_id integer NOT NULL REFERENCES customers(id),
    amount_cents integer NOT NULL CHECK (amount_cents > 0),
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO customers (id, email, customer_name)
VALUES
    (1, 'alpha@example.test', 'Alpha'),
    (2, 'beta@example.test', 'Beta'),
    (3, 'gamma@example.test', 'Gamma');

INSERT INTO orders (id, customer_id, amount_cents)
VALUES
    (101, 1, 2500),
    (102, 2, 3000),
    (103, 3, 1500);
~~~

The total amount across the three orders in cents is:

~~~text
2500 + 3000 + 1500 = 7000
~~~

That serves as **sample business evidence** to reconcile backup/restore. Emails in the seed file use the **`example.test`** domain and hold no real customers.

At this point, **`orders` lacks a `status` column**. The dump taken before migration captures that schema.

**Never place migration scripts in `db/init` expecting them to re-run after `docker compose restart`.** Init scripts only handle first-time cluster creation. Migrating existing databases requires an explicit controlled step.

#### 7.3. Migration Script Simulating a Change

Create **`db/migrations/002_add_status.sql`**:

~~~sql
-- Example one-time migration on a populated database.
BEGIN;

ALTER TABLE orders
ADD COLUMN status text NOT NULL DEFAULT 'new'
CHECK (status IN ('new', 'shipped', 'cancelled'));

UPDATE orders
SET status = 'shipped'
WHERE id = 101;

COMMIT;
~~~

This illustrative migration:

- Adds a required **`status`** column with a default for existing orders.
- Adds a check constraint enforcing valid status values.
- Updates order **`101`** to **`shipped`**.
- Wraps changes in a single transaction because these specific statements fit PostgreSQL's transactional DDL.

**Not every migration rolls back trivially**: some operations cannot run inside a transaction, type conversions can lock tables for long periods, and some app migrations trigger external side effects. Use your project's migration tooling, review SQL, and plan rollouts before changing real data.

#### 7.4. Create Complete `compose.yaml`

~~~yaml
name: db-prechange-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - source_data:/var/lib/postgresql/data
      - ./db/init:/docker-entrypoint-initdb.d:ro
      - ./db/migrations:/migrations:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  inspector:
    image: postgres:16-alpine
    command: ["sh", "-c", "sleep 86400"]
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy

  restore_db:
    image: postgres:16-alpine
    profiles:
      - restore
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - restored_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  source_data:
  restored_data:
~~~

**Key technical decisions:**

1. **`source_data`** and **`restored_data`** are **two separate named volumes**. The restore instance must never mount **`source_data`**.
2. **`db`** bind-mounts **`db/init`** at **`/docker-entrypoint-initdb.d`**; **`restore_db` omits that mount**. Thus, when `restore_db` initializes a cluster and empty `appdb`, it does not pre-create `customers`/`orders` before `pg_restore`.
3. **`db/migrations`** is mounted read-only into **`db`** so the SQL file can be applied explicitly after backup.
4. **`restore_db`** carries the **`restore`** profile, so default **`docker compose up -d`** skips it. When testing recovery, pass **`--profile restore`** and target the service.
5. **`inspector`** shares the default network and reaches databases by service name **`db`** or **`restore_db`** when enabled; port 5432 is not published to the host.
6. **`pg_isready`** shows PostgreSQL accepts probe-level connections, **not proving schemas are valid, `app` has business privileges, or backups exist**.
7. **`POSTGRES_USER`**, **`POSTGRES_DB`**, and the initial password apply when the image initializes an empty cluster; changing them later does not alter roles/databases on populated volumes.
8. User **`app`** is created by the official entrypoint with high privileges in the lab for simplicity. Production should use a least-privilege app role, separate migration/backup accounts, and policy-managed credentials.

### 8. Step 1 — Initialize the Source Database

Validate configuration before creating containers:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
~~~

**`config --services`** shows services in the active CLI model; **`config --profiles`** confirms profile **`restore`** exists. Neither proves **containers are running**.

Start default services:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=80 db
~~~

Compose initializes **`db`**, waits for its healthcheck, and starts **`inspector`** per **`depends_on`**. **`restore_db` is not created** in a clean project because the `restore` profile is inactive.

On first boot, PostgreSQL initializes a cluster in **`source_data`**, creates `appdb` from environment variables, and executes **`001_schema_seed.sql`**. The host script is mounted read-only outside the data volume; it runs only during the entrypoint-managed init flow.

Verify from `inspector` via service DNS **`db`**:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT COUNT(*) FROM customers;"'
~~~

Expected:

~~~text
3
~~~

Check `orders`:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT COUNT(*), SUM(amount_cents) FROM orders;"'
~~~

Expected:

~~~text
3|7000
~~~

Confirm schema does not yet contain column `status`:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT column_name FROM information_schema.columns WHERE table_schema = '"'public'"' AND table_name = '"'orders'"' AND column_name = '"'status'"';"'
~~~

Expect this last command to **print zero lines**, since **`status`** does not exist yet. Empty output here **is valid only after the `customers`/`orders` queries above succeeded**, avoiding mistaking a connection error for an empty schema check.

> If init scripts did not run as expected, inspect **`docker compose logs db`** and confirm you are using a fresh source volume. **Never delete a volume as a quick fix** if it holds valuable data.

### 9. Step 2 — Record Baseline Evidence and Change Timestamp

Before running migrations, record three items:

- **Source identity:** project **`db-prechange-lab`**, service **`db`**, database **`appdb`**, PostgreSQL image **`postgres:16-alpine`**.
- **Baseline data:** `customers=3`, `orders=3`, `total amount_cents=7000`, `orders.status` **does not exist**.
- **Backup timestamp:** actual measured UTC timestamp, never a fabricated fixed timestamp.

Example measuring time on Linux/macOS:

~~~bash
date -u +"%Y-%m-%dT%H:%M:%SZ"
~~~

Example in PowerShell:

~~~powershell
[DateTime]::UtcNow.ToString("o")
~~~

**Key boundary:** in this lab, no other application is writing to PostgreSQL. In real systems, **`pg_dump` takes a snapshot at a point in time**, and transactions may continue afterward. Never label something "immediately pre-migration backup" if significant time or writes occurred in between beyond your RPO.

### 10. Step 3 — Take a Pre-Migration Backup with `pg_dump`

Create a **custom-format dump** of database **`appdb`**. To avoid relying on host shell handling of binary streams, write a temporary file **inside the `db` container**, then transfer it out with **`docker compose cp`**:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" pg_dump -h 127.0.0.1 -U app -d appdb -F c -f /tmp/appdb-before-change.dump'
~~~

Flags:

| Parameter | Explanation |
|---|---|
| **`-h 127.0.0.1`** | Connects to PostgreSQL inside the `db` container itself |
| **`-U app -d appdb`** | Specifies role and database to back up |
| **`-F c`** | PostgreSQL **custom archive** format for **`pg_restore`** |
| **`-f /tmp/appdb-before-change.dump`** | Creates temporary archive file; **not yet an independent off-volume copy** |

**`pg_dump` exiting 0** signals the tool finished, but does not prove the artifact was copied off the container, placed in protected storage, or is restorable.

Inspect the archive table of contents using PostgreSQL tooling:

~~~bash
docker compose exec -T db pg_restore --list /tmp/appdb-before-change.dump
~~~

Expected output lists objects for **`customers`**, **`orders`**, and any sequences/constraints/indexes. **`--list` is not a restore test**: it only shows `pg_restore` can read the archive header/catalog.

Copy the dump from the container into the pre-created `backups` folder:

~~~bash
docker compose cp db:/tmp/appdb-before-change.dump ./backups/appdb-before-change.dump
~~~

**Why not redirect binary streams arbitrarily?** On some shells/platforms — particularly text-translating environments — redirecting binary stdout risks altering bytes. Writing inside the container and copying via **`compose cp`** avoids terminal text-path pitfalls. Still verify size/checksums and test restoring.

In the lab, **`./backups/appdb-before-change.dump`** sits outside the source named volume. However, if the project folder and Docker data-root share the same host/disk, it remains in the **same failure domain** as the database if the host fails. In production, copy artifacts to independent storage with proper permissions, encryption, and retention.

### 11. Step 4 — Record Metadata, Checksum, and Backup Location

After copying, record at least:

| Metadata | Lab Value | What to Verify |
|---|---|---|
| Source database | **`db / appdb`** | Did not accidentally dump an empty database |
| Version | PostgreSQL 16 Alpine and exact server version | Restore tool compatibility |
| Archive | **`appdb-before-change.dump`** | File exists and size is non-zero |
| Format | PostgreSQL custom | Readable by **`pg_restore --list`** |
| Snapshot | Before **`002_add_status.sql`** | Dump does not yet contain `status` column |
| Baseline | **3 customers, 3 orders, 7000 cents** | Reconcile post-restore |
| UTC timestamp | Measured system timestamp | Establishes recovery point / RPO |
| SHA-256 | Measured checksum | Detects artifact tampering/corruption in transit |
| Storage | Local lab, or independent backup repo in production | Retrievable if source host is lost? |
| Restore drill | Target, timestamp, schema and data outcome | Evidence the backup restores within test scope |

On Linux:

~~~bash
sha256sum ./backups/appdb-before-change.dump
~~~

On macOS:

~~~bash
shasum -a 256 ./backups/appdb-before-change.dump
~~~

In PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 .\backups\appdb-before-change.dump
~~~

**A matching checksum** confirms bytes match what was recorded, **not that SQL contents are complete or restorable**. After transferring artifacts to independent storage, recompute checksums at the destination and verify access/decryption.

**Never print dump contents to the terminal.** Backups can contain emails, tokens, customer details, and sensitive records even under harmless-looking filenames. Never commit **`backups/`** or **`secrets/`** to Git.

Once verified on the host, you can clean up the temporary file in the **source container**:

~~~bash
docker compose exec -T db rm -f /tmp/appdb-before-change.dump
~~~

This **only deletes the temporary file at `/tmp` inside container `db`**, leaving **`./backups/appdb-before-change.dump`** on the host untouched. Never run broader cleanup commands until certain of the paths.

### 12. Step 5 — Start `restore_db` on Its Separate Volume

**Do not run the v2 migration yet.** First verify the dump restores cleanly into an isolated database.

Start only the test service under the **`restore`** profile:

~~~bash
docker compose --profile restore up -d restore_db
docker compose --profile restore ps -a
docker volume ls
~~~

Check source and target volume names; they typically reflect the project name:

~~~text
db-prechange-lab_source_data
db-prechange-lab_restored_data
~~~

Actual names depend on project/volume naming; **never delete volumes based on guessed names**. Here, **`source_data`** mounts to **`db`** and **`restored_data`** mounts to **`restore_db`**. Both share the default Docker network while **not sharing PGDATA**.

~~~mermaid
flowchart TD
    Source["db / appdb<br/>named volume source_data<br/>schema v1"] --> Dump["pg_dump custom archive"]
    Dump --> File["./backups/appdb-before-change.dump<br/>copy outside source volume"]
    File --> Target["restore_db / appdb<br/>named volume restored_data<br/>fresh empty DB"]
    Target --> Verify["pg_restore + query customers/orders<br/>schema v1, 3/3/7000"]
    Source --> Migration["Migration 002<br/>schema v2"]
    Verify -. "Independent recovery point" .-> Migration
~~~

**Note:** two separate volumes on the **same Docker host** illustrate **isolation during restore tests** and prevent overwriting source data, **but do not protect against losing the entire host**. Production requires off-host backups and recovery plans on separate infrastructure.

**Critical precondition:** **`restored_data` must be empty/uninitialized before this test**. If you ran the lab previously, `restore_db` may already contain schemas/data from an earlier restore. **Do not run `pg_restore` on top of a populated DB and try to ignore errors.** Use a clean lab environment or an explicit reset targeting **only the target volume**. Never run **`docker compose down -v`** since that can also delete **`source_data`**.

### 13. Step 6 — Copy Artifact and Actually Run `pg_restore`

Once `restore_db` has initialized a PostgreSQL cluster with an **empty `appdb`**, copy the artifact from the host into **`restore_db`**:

~~~bash
docker compose --profile restore cp ./backups/appdb-before-change.dump restore_db:/tmp/prechange.dump
~~~

Inspect archive metadata from the target container:

~~~bash
docker compose --profile restore exec -T restore_db pg_restore --list /tmp/prechange.dump
~~~

That lists objects in the dump, yet the essential step is the **actual restore**:

~~~bash
docker compose --profile restore exec -T restore_db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" pg_restore -h 127.0.0.1 -U app -d appdb --no-owner --no-acl --exit-on-error --single-transaction /tmp/prechange.dump'
~~~

Additional flags:

- **`--no-owner`:** skips restoring original ownership; suitable in the lab so target role **`app`** owns restored objects.
- **`--no-acl`:** skips `GRANT`/`REVOKE` statements; suitable for simple labs, **not a full production privilege copy**.
- **`--exit-on-error`:** halts on SQL error rather than continuing into an uncertain partial restore.
- **`--single-transaction`:** wraps the lab restore into one transaction; on supported errors, avoids leaving partial schema state. For large archives or complex restore strategies, pick suitable approaches and measure lock/runtime impacts.

**Why not mount `db/init` into `restore_db`?** If `restore_db` automatically ran **`001_schema_seed.sql`**, the target `appdb` would already have `customers`/`orders`, causing `pg_restore` to hit **`relation already exists`** or duplicate data. Restore drills should target a clean/empty database without concurrently running init scripts that recreate the very schema being restored.

**Why not restore over `db`?** The exercise must preserve source data for comparison and avoid destructive actions. In production, restoring into an isolated target lets you validate before planning traffic cutover, instead of risking both source and rollback options simultaneously.

### 14. Step 7 — Verify Data and Schema on the Restored Database

Query from **`inspector`** via service name **`restore_db`**, rather than solely over the local socket inside the restore container:

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT COUNT(*) FROM customers;"'
~~~

Expected:

~~~text
3
~~~

Check `orders`:

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT COUNT(*), SUM(amount_cents) FROM orders;"'
~~~

Expected:

~~~text
3|7000
~~~

Check sample records:

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT id, customer_id, amount_cents FROM orders ORDER BY id;"'
~~~

Expected:

~~~text
101|1|2500
102|2|3000
103|3|1500
~~~

Confirm the **schema is still v1**:

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT column_name FROM information_schema.columns WHERE table_schema = '"'public'"' AND table_name = '"'orders'"' AND column_name = '"'status'"';"'
~~~

Expect zero rows for **`status`**, because the dump was created **before migration**.

**This is meaningful proof of recoverability:** a new PostgreSQL instance ingests schema/data from the dump; another client on the network queries the database; and business totals match the baseline.

A non-zero file size or **`pg_restore --list`** passing **never replaces** these restore and query steps.

### 15. Step 8 — Run the Migration on Source Only After the Restore Drill

Once you have recorded the backup artifact, checksum, timestamp, and a passing restore test, apply the simulated migration **on source `db`**:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h 127.0.0.1 -U app -d appdb -v ON_ERROR_STOP=1 -f /migrations/002_add_status.sql'
~~~

Flag breakdown:

- **`-h 127.0.0.1`:** reaches PostgreSQL inside the source container.
- **`-U app -d appdb`:** specifies role and database.
- **`-v ON_ERROR_STOP=1`:** tells `psql` to halt and exit non-zero on SQL errors.
- **`-f /migrations/002_add_status.sql`:** executes the read-only mounted migration file, not an init script.
- Inside the SQL, **`BEGIN/COMMIT`** keeps the illustrative migration's DDL/DML within one transaction.

After migration succeeds, inspect the new column from `inspector`:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT id, status FROM orders ORDER BY id;"'
~~~

Expected:

~~~text
101|shipped
102|new
103|new
~~~

Verify total amount is **unchanged**:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT COUNT(*), SUM(amount_cents) FROM orders;"'
~~~

Expected:

~~~text
3|7000
~~~

**Observe the difference:** source now has schema **v2**, while `restore_db` still has schema **v1** from the backup. This is the intended state proving the backup actually captured the **pre-change point**, rather than copying post-migration data.

**Never re-run this migration mechanically.** `ALTER TABLE ... ADD COLUMN status` is not idempotent once the column exists; rerunning it throws a duplicate column error. Production should use migration tools tracking applied versions with locking/ordering and clear rollback/forward strategies.

### 16. Step 9 — Compare Recovery Point Against Changed State

Ask two distinct questions:

**Which version is source `db` on?**

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT column_name FROM information_schema.columns WHERE table_schema = '"'public'"' AND table_name = '"'orders'"' AND column_name = '"'status'"';"'
~~~

Expected:

~~~text
status
~~~

**Which version is `restore_db` on?**

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT column_name FROM information_schema.columns WHERE table_schema = '"'public'"' AND table_name = '"'orders'"' AND column_name = '"'status'"';"'
~~~

Expect **no `status` row**, even though both databases contain **3 orders totaling 7000 cents**.

| Evidence | **`db / source_data`** Post-Migration | **`restore_db / restored_data`** From Backup |
|---|---|---|
| Customers | 3 | 3 |
| Orders | 3 | 3 |
| Total `amount_cents` | 7000 | 7000 |
| `orders.status` column | **Present** | **Absent** |
| Order 101 status | **`shipped`** | N/A in schema v1 |
| Origin | Init v1 then migration v2 | Dump v1 restored into empty DB |

Within the lab scope, this experiment proves:

1. A **pre-change logical copy** exists.
2. The dump file can **restore baseline schema and data**.
3. The migration applied **only to the source**.
4. The restored database **does not inherit migrations** when the source changes.
5. Post-migration source data can still be reconciled against the pre-change copy.

**It does not prove** off-host backups, production RPO/RTO compliance, or full-stack recovery with complex uploads/secrets/roles. Those require separate design and drills.

### 17. What to Do If a Real Migration Fails

Suppose a migration goes wrong in a real system. **Do not start by restoring over the source database while the app is still writing.** Classify the failure and choose carefully:

~~~mermaid
flowchart TD
    Fail["Migration / release fails"] --> Freeze["Stabilize system, record timestamp and data state"]
    Freeze --> Check{"Committed or rolled back?"}
    Check -->|"Uncommitted / transaction rolled back"| Verify["Verify source schema/data<br/>fix migration and retry"]
    Check -->|"Committed / data corrupted"| Options{"Select recovery path"}
    Options --> Forward["Controlled fix-forward<br/>preserves recent transactions"]
    Options --> Restore["Restore checkpoint v1<br/>risks losing recent writes"]
    Options --> PITR["PITR / WAL if available<br/>pick precise target timestamp"]
    Forward --> Validate["Verify business logic, app, privileges, data"]
    Restore --> Validate
    PITR --> Validate
    Verify --> Validate
~~~

Points to evaluate:

- **Did the migration commit?** If a transactional DDL/DML migration errored and rolled back cleanly, restoring data may be unnecessary.
- **Did the application write new transactions after the backup?** Restoring straight back to the old checkpoint can lose them.
- **Is the backup's schema compatible with the running application version?** Restoring v1 while leaving app v2 writing will cause ongoing failures.
- **Is PITR available?** With physical backups + WAL archiving configured beforehand, you can recover closer to the incident than a periodic logical dump allows.
- **Are there uploaded files or external objects outside the database?** Check consistency between database rows and external files/objects.
- **Is the cutover plan approved?** Control writers, connections, secrets, DNS/endpoints, traffic, and rollback plans.

For large production databases, **restore is usually a multi-step operational procedure**, not a single `pg_restore` command. Practicing against an isolated `restore_db` service validates artifacts and technical steps **before a real incident hits**.

### 18. Why Is Rolling Back a Migration Not the Same as Restoring a Database?

These options serve different purposes:

| Remedy | Effect | Key Caveats |
|---|---|---|
| **Transaction rollback** | Discards uncommitted changes in a failing transaction | Works only when changes are inside a rollback-capable transaction |
| **Down migration / fix-forward** | Modifies schema or data using new SQL | Cannot always undo lost or overwritten data |
| **Restore from backup** | Rebuilds state from a recovery point | May lose transactions after checkpoint; requires cutover and app/schema compatibility |
| **PITR** | Recovers PostgreSQL to a specific time/LSN via WAL | Requires physical backup/WAL configured **before the incident**; cannot reconstruct lost history afterward |

For example, a committed **`DROP COLUMN`** migration cannot recover lost column values merely by running a reverse **`ADD COLUMN`**. A migration that doubled monetary values cannot be fixed simply by dividing by two if new writes or downstream jobs occurred meanwhile. **Pre-change backups** preserve a checkpoint to validate/recover when fixing forward is unsafe.

**A technically successful restore still needs business validation.** In the lab, we checked counts/sums/schemas/sample rows. In real systems, verify foreign keys, representative customer data, balances/orders, role permissions, and post-restore integration tests.

### 19. RPO, RTO, and Limits of Pre-Change Backups

**RPO (Recovery Point Objective)** is the maximum acceptable data loss measured back from an incident. **RTO (Recovery Time Objective)** is the target time to restore service operation.

Scenario examples:

| Condition | Impact on Plan |
|---|---|
| Single backup before migration | Clear recovery point for **pre-migration** data |
| Continuous writes after backup | Risk of losing post-snapshot writes if restoring entire dump |
| 15-minute RPO | A single logical dump before a multi-hour change may be insufficient |
| 1-hour RTO yet restore takes 4 hours | Plan misses RTO even with a valid artifact |
| Very large PostgreSQL DB | Logical dump/restore may be too slow; evaluate physical backup/PITR |
| Need app rollback | Must retain app images/configs compatible with recovery-point schema |
| Multiple services writing | Need consistency across databases, uploads, queues, and external systems |

**Never measure RTO solely by `pg_restore` duration.** Include host/storage provisioning, downloading backups, decryption, restoring roles/globals, migrations if needed, data checks, app startup, traffic switching, and post-cutover verification.

For very low data-loss tolerances, you may need **WAL archiving/PITR**, replication, write quiescing/fencing, or app-level safeguards. Replication does not replace backups: an accidental **`DELETE`** replicates immediately. A physical snapshot on the same host does not survive host loss.

### 20. How Independent Must a Backup Be?

The lab has three locations:

~~~text
PostgreSQL db container
    └─ source_data (named volume holding source data)

Host project
    └─ ./backups/appdb-before-change.dump (local artifact)

PostgreSQL restore_db container
    └─ restored_data (separate named volume for verification)
~~~

This structure teaches **isolation** well, yet production requires analyzing **failure domains**:

- If the host fails completely, `source_data`, `restored_data`, and the `backups` folder can all be lost together.
- If a single admin credential can delete both the database and the backup repository, separate directories do not protect you.
- Without encryption and access control, backup artifacts leak data just like the source database.
- Losing decryption keys renders backups unusable.
- Keeping only one daily overwritten dump means a slow-to-surface logic bug can overwrite your sole backup.

A reliable strategy maintains **multiple recovery points per retention**, one or more copies in **independent storage**, separated permissions where appropriate, checksum verification, success monitoring, and **scheduled restore drills**. When using immutable retention/object locks, also design key management and authorized deletion workflows.

### 21. Which Objects Can Be Missing from a Dump?

A custom-format **`pg_dump` of `appdb`** captures objects/data scoped to that database per command privileges and options. Do not assume the entire stack is backed up:

| Component | Included in `appdb` `pg_dump` by Default? | What to Plan For |
|---|---|---|
| Tables, schemas, data inside `appdb` | Main contents of logical dump | Inspect object list and run restore test |
| Cluster roles and passwords | **Incomplete** in a single-DB dump | Back up/restore global objects/roles explicitly |
| Tablespaces, certain cluster metadata | Incomplete with single-DB dump | Plan appropriate cluster-level recovery |
| Extension binaries/OS packages | Does not bundle extension binaries | Ensure target environment installs compatible extensions |
| External PostgreSQL server configs | Not fully included | Version-controlled config/secret management |
| Uploaded files on another volume | **No** | Back up file volumes/object storage |
| Image tags/digests and app code | **No** | Track deploy artifacts/migration compatibility |
| Message queues or Redis | **No** | Datastore-specific backups and cross-service consistency |
| Backup decryption keys | **No** | Recover keys via secured key management |

In the lab, **`--no-owner --no-acl`** on **`pg_restore`** simplified recovery under the shared `app` role. In production with multiple roles, table-level privileges, row-level security, or specialized extensions, **omitting ownership/ACLs can make the restored DB behave differently from source**. Production restore drills must validate exact required permissions rather than copying lab shortcuts.

### 22. Common Issues and Diagnosis

| Symptom | Possible Cause | Proper Action |
|---|---|---|
| Restarted `db` yet **`001_schema_seed.sql` did not re-run** | PGDATA already holds a cluster on `source_data` | Expected official image behavior; use explicit migrations for existing DBs |
| **`relation customers already exists`** during restore | `restore_db` not empty or mounted init seed by mistake | Use a fresh empty restore target/volume, check mounts |
| **`pg_restore: input file does not appear to be a valid archive`** | Wrong format, corrupted copy, or broken dump | Verify `-F c`, file size, SHA-256, `pg_restore --list` |
| Restored schema yet missing roles/GRANTs | Single-DB backup omits globals; lab skipped ACL/owner | Plan roles/global objects/permissions separately |
| Source and restore change data together | Both containers mount the same PGDATA/volume or queried wrong service | Halt operations, check `volume inspect` and DB hostnames |
| Source has `status` while restore does not | Backup was taken before migration | Desired evidence confirming the v1 recovery point |
| Migration fails with duplicate column on second run | Non-idempotent SQL without migration history tracking | Use migration tooling/versioning; do not rerun blindly |
| `pg_dump` exited 0 yet file missing on host | Forgot **`docker compose cp`**, missing target dir, or copy failed | Check artifact, size/checksum on host |
| Have dump file and checksum yet never restored | Only verified integrity, not usability | Restore into isolated DB and run query/integration tests |
| `psql` reports authentication failed | Secret file/role password changed; init env does not update old DB | Verify credentials and rotation procedure; do not reset volume |
| `pg_isready` healthy yet `SELECT` fails | Basic readiness does not check schema/role/data | Query via network as proper role to verify data |
| Same-host backup lost when host died | Shared failure domain | Store copies off-host and practice restoring on another host |
| Restore takes many hours | Large DB/I/O, unoptimized toolchain, or lack of rehearsal | Measure real RTO; evaluate strategies like physical backup/PITR |
| New app fails against restored v1 schema | Code/migration schema version mismatch | Deploy app image compatible with recovery point/cutover plan |
| Risk losing writes made after backup | Restoring old checkpoint drops newer transactions | Define RPO, quiesce writes, or use PITR if available |
| **`down -v`** wiped `source_data` | Removed project named volumes | Never run destructive commands without a verified backup/restore plan |
| Cannot start `restore_db` due to profile | `restore_db` has **`profiles: [restore]`** | Run **`docker compose --profile restore up -d restore_db`** |
| Old restore remains in `restored_data` after `down`/`up` | Named volumes persist by default | Never restore over populated DB; use fresh target or clean only that target volume |
| Backup with sensitive data uploaded to public CI artifacts | Missing data classification and access control | Encrypt, restrict access, set retention, never commit dumps to Git |

### 23. A Response Procedure When Migration Fails

When post-migration state is wrong, investigation/recovery should proceed in order:

1. **Stabilize the situation:** stop destructive actions; record app version, timestamp, migration ID, logs, and owner.
2. **Assess writers:** is the app still writing? Do writes need to be paused to prevent new writes while choosing recovery?
3. **Check transaction state:** did the migration commit or roll back? Query actual schemas and data rather than guessing from tool exit codes.
4. **Verify available backups:** artifact name, timestamp, SHA-256, independent storage location, and decryption access/keys.
5. **Choose a recovery point matching RPO:** avoid using an older dump than needed if PITR or a closer backup exists.
6. **Restore to an isolated environment:** never overwrite source before securing evidence and confirming data state.
7. **Run business checks:** row counts, totals, samples, constraints, app smoke tests, and privileges.
8. **Prepare cutover:** confirm image, schema, network, secrets, endpoints, and traffic switch; account for writes since the backup.
9. **Record actual RTO/RPO:** time from failure to recovery, lost or reconciled transactions, root cause.
10. **Improve:** strengthen backups, migration reviews, monitoring, and restore drills.

**Never run restore directly on the source just because it quickly fixes a small lab mistake.** Choosing transaction rollback, fix-forward, or restore depends on data and business requirements, not merely whether a command runs.

### 24. Hands-On Practice Exercises

**Exercise 1 — Identify the recovery point.** After creating 3 customers and 3 orders (totaling 7000 cents), you take a backup and then migrate to add `status`. Specify when schema v1 applies, when schema v2 applies, and which state the dump must contain to genuinely be a **pre-change backup**.

**Exercise 2 — Persistence is insufficient.** A teammate says "I ran **`docker compose down`** then **`up`** and `orders` stayed intact, so we don't need pre-migration backups." Point out the flaw and list at least three risks a named volume cannot solve on its own.

**Exercise 3 — Init scripts run only once.** Someone places **`002_add_status.sql`** into **`/docker-entrypoint-initdb.d`** on an initialized volume and restarts `db`. Why didn't the script run? What is the right migration approach?

**Exercise 4 — Evidence-backed backups.** List at minimum: archive path, UTC timestamp, version, database name, SHA-256, independent storage location, restore test result, and reconciliation metrics. Separate which items prove file existence/bytes from which prove recoverability.

**Exercise 5 — Isolated recovery.** Explain why **`restore_db`** needs its own **`restored_data`**, and why the same seed init script must not be mounted into the target DB before running `pg_restore`.

**Exercise 6 — Verification queries.** Write two SQL queries confirming **`COUNT(*)=3`** and **`SUM(amount_cents)=7000`** in the restored DB. Add a query checking that **`orders.status`** **does not yet exist**.

**Exercise 7 — Source and target differ in schema.** Post-migration, source has column **`status`** while target does not, yet row counts and monetary sums match. Was the restore wrong? Explain recovery points and the scope of each check.

**Exercise 8 — Failed migration.** An `ALTER TABLE` committed and the app processed many new transactions afterward. Why can restoring the entire pre-migration dump lose recent data? What must you ask about RPO/RTO and PITR?

**Exercise 9 — Having a file is not yet a reliable backup.** A pipeline ran `pg_dump` cleanly and computed SHA-256, yet never tested restoring. What verification steps will you add to assess actual recoverability?

**Exercise 10 — Missing globals and external data.** A system has complex PostgreSQL roles and file uploads stored in object storage. Is **`pg_dump appdb`** alone enough to recover the application? Build a list of additional items to back up/restore.

**Exercise 11 — Security.** A backup holds customer details and was created inside **`./backups`** on a laptop. List risks of committing it to Git, sharing it in chat, keeping it on the same host, or losing decryption keys, and propose corresponding safeguards.

**Exercise 12 — Safe cleanup.** A project has **`source_data`** and **`restored_data`**. Why is **`docker compose down -v`** not a sensible way to "re-run the restore from scratch"? Outline how to identify the target, isolate volumes, and protect source data before cleaning up.

### 25. Pre-Approval Checklist for Database Changes

- [ ] I know official PostgreSQL image **init scripts** run only when `PGDATA` is uninitialized.
- [ ] I do not treat a persistent named volume as proof of backup/rollback readiness.
- [ ] I identified all databases, schemas, data, and off-DB files affected by the migration.
- [ ] I recorded **baseline** figures before the change for post-restore reconciliation.
- [ ] I created **`pg_dump -F c`** before migration and checked its exit code.
- [ ] I copied the archive out of the source container/volume.
- [ ] I recorded UTC timestamp, size, SHA-256, and source/version.
- [ ] I understand same-host backups do not survive host loss; critical data needs independent storage.
- [ ] I ran **`pg_restore`** into an empty database on **`restored_data`**, never overwriting `source_data`.
- [ ] I queried **3 customers, 3 orders, 7000 cents** on the target DB.
- [ ] I verified the restored DB has the **pre-migration** schema while the migrated source has the new schema.
- [ ] I understand **`--no-owner`/`--no-acl`** in the lab does not replace restoring real roles/grants.
- [ ] I accounted for RPO, RTO, and transactions occurring after the backup.
- [ ] I evaluated transaction rollback, fix-forward, restore, or PITR options upon failure.
- [ ] I know **`docker compose up/down/restart`** does not create backups or replay init SQL on existing volumes.
- [ ] I never reflexively run **`down -v`**, **`volume rm`**, or overwrite restores onto the source.
- [ ] I have plans for secure backup storage, retention, access control, encryption, and periodic restore drills.

### 26. Ending the Lab Without Destroying Data

Stop and remove project containers/networks after completing comparisons:

~~~bash
docker compose --profile restore down
~~~

By default, **`down`** **keeps both `source_data` and `restored_data`**. The backup file **`./backups/appdb-before-change.dump`** on the host filesystem is also untouched by Compose. If you run **`docker compose up -d`** again, PostgreSQL reuses the source volume holding schema v2, **never reverting to v1 or re-running seed scripts**.

For another restore drill, use a confirmed-empty target database/volume or an explicit cleanup targeting **only `restored_data`** after preserving results and confirming no container uses the volume. **Never delete `source_data`** to reset the lesson; never run **`down -v`** simply because `pg_restore` reports `relation already exists`.

**Expected outcome:** You established a safe sequence from **PostgreSQL initialization → baseline → pre-change `pg_dump` → artifact storage → isolated-volume restore drill → data/schema verification → migration → recovery-point comparison**. You understand that backups must be **restorable**, a populated volume never replaces a pre-change copy, and production recovery must weigh recent transactions, app compatibility, RPO/RTO, privileges, secrets, and independent storage.
