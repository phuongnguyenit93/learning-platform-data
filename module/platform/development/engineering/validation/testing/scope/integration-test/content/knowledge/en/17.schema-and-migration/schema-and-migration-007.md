# Handling Failed, Partial, or Version-Conflicting Migrations

An application may run fine against an empty database yet fail to start when deployed to an environment with real data: a column-adding migration fails halfway, two Git branches publish the same migration version, an already-executed script's checksum no longer matches, or a new index was only partially built before the job was killed. If a team simply drops the test database and reruns migrations from scratch, these failures may never appear in CI.

**Handling failed, partial, or version-conflicting migrations** means building the capability to **inspect actual schema state**, **prevent history tampering**, **recover in a controlled manner**, and **test upgrade paths** from pre-existing databases. A migration is an operation altering data and structure in a live system, not merely a new SQL file.

This lesson belongs to the **Schema and Migration** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module focuses on integration testing across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation in CI. PostgreSQL serves as the target database; Flyway and Liquibase serve as example tools. Metadata details, commands, and options must always be verified against your project's **actual tool and engine versions**.

**Expected learning outcomes:**

- Classify *unapplied*, *failed*, *partial*, *checksum drift*, *version conflict*, and *schema drift* errors.
- Distinguish atomic migrations from DDL operations that cannot run inside a transaction on the target database.
- Read migration history, verify physical state, and decide when to **retry**, **forward-fix with a new migration**, **restore from backup**, or **halt rollout**.
- Design scripts compatible across multiple application versions using the *expand–migrate–contract* strategy.
- Write integration tests on PostgreSQL Testcontainers verifying fresh migrations, incremental migrations, failures, locks, data, and business behavior.
- Reduce flaky failures when multiple CI workers or multiple application instances operate concurrently.

## 1. Migrations Are Part of the Application–Database Contract

Consider an ordering system comprising an API, service, repository, PostgreSQL, outbox, and broker:

```mermaid
flowchart LR
    API["Order API"] --> SVC["OrderService"]
    SVC --> JPA["JPA / JDBC Repository"]
    JPA --> DB[("PostgreSQL schema vN")]
    SVC --> OUT["OutboxWriter"]
    OUT --> DB
    MIG["Flyway / Liquibase"] --> DB
    DB --> PUB["Outbox Publisher"]
    PUB --> MQ[("Message broker")]
```

A single migration can impact multiple execution paths:

- Adding or changing columns changes Hibernate/JDBC mappings.
- Creating indexes/unique constraints can cause writes to fail at `flush` or `commit`.
- Backfilling data enables new service versions to understand historical records.
- Altering foreign keys affects fixture cleanup order and transactions.
- Changing outbox schemas affects producers, consumers, or async publishing jobs.
- Adding triggers/defaults affects actual values read back from the database.

Consequently, integration tests must not settle for proving `SELECT 1` succeeds; they must protect **schema structure, historical data, and critical application operations**.

### 1.1. Three Distinct Forms of "Correctness"

| Verification Type | Question | Example Evidence |
|---|---|---|
| **Valid migration history** | Did the tool record the right version/checksum/status? | `flyway_schema_history` or `DATABASECHANGELOG` |
| **Valid physical schema** | Do columns, types, indexes, constraints, triggers, and permissions actually exist? | `information_schema`, `pg_catalog`, SQL checking constraints |
| **Compatible application** | Does current code read/write data cleanly after upgrade? | API → service → PostgreSQL, committed rows/outbox |

These three are not equivalent. Migration history can look valid while the application queries the wrong schema; conversely, someone could patch tables manually so the database "looks right" while history no longer reflects its origin.

## 2. Identifying State Before Taking Action

A migration workflow has many more states than just "PASS/FAIL":

```mermaid
flowchart TD
    A["Database at version N"] --> B["Read history + validate"]
    B --> C{"Conflict/drift found?"}
    C -- "Yes" --> STOP["STOP: analyze and block rollout"]
    C -- "No" --> D["Apply migration N+1"]
    D --> E{"Committed/completed?"}
    E -- "Yes" --> F["History records success"]
    F --> G["Schema/behavior verification"]
    G --> H["Route traffic to new app"]
    E -- "No" --> I{"Did DDL roll back fully?"}
    I -- "Yes" --> J["Reverted to pre-migration state"]
    I -- "No/unknown" --> K["Partial schema/data may remain"]
    J --> TRIAGE["Analyze root cause and re-verify"]
    K --> TRIAGE
    TRIAGE --> STOP
```

An error is not just an exception; it must be properly classified.

| State | Symptom | First Action |
|---|---|---|
| Unapplied migration | No entry yet for new version | Check preconditions and rollout order |
| Checksum validation mismatch | Current file differs from applied file | Halt deploy, compare against applied artifact |
| Version collision | Two scripts share an invalid duplicate version | Check history across environments and branches |
| Migration transaction rollback | Statement failed, DDL rolled back per DB | Inspect history and real schema before retrying |
| Partial non-transactional DDL | Some changes persist despite script error | Inspect remaining objects and data |
| Failed history entry | Tool recorded a failed migration | Do not blindly delete metadata |
| Lock held | Another job running or crashed abnormally | Distinguish active execution from orphaned lock |
| Manual drift | Schema differs from migration source despite valid history | Compare catalog, check change tickets |
| App/schema incompatibility | Migration succeeded yet old/new app fails | Check rolling deployment compatibility |
| Partial backfill | Only part of the data updated | Check progress and idempotent resume |
| Missing permissions/disk/timeout | SQL failed to execute as intended | Check roles, logs, resources, sessions |

**Operational rule:** never start by running `repair`, deleting history, renaming files, or running `clean`. Start with an **evidence snapshot**: application version, migration history, SQL failure, actual schema/data, transaction boundaries, and recovery capabilities.

## 3. How Does Flyway Manage Versions and History?

In a Flyway project, migration files follow common conventions:

```text
src/main/resources/db/migration/
  V1__create_orders.sql
  V2__add_order_status.sql
  V3__create_outbox_table.sql
  V4__add_order_reference_index.sql
  R__refresh_reporting_view.sql
```

- `V...__...sql`: ordered *versioned migrations*.
- `R__...sql`: *repeatable migrations* re-executed when checksums change per tool mechanics.
- `flyway_schema_history`: default table storing metadata on applied migrations, including version, description, checksum, and status.
- `validate`: compares stored migrations against resolved source migrations per configured rules.
- `migrate`: identifies and executes pending migrations appropriate for the current version.

**Do not treat filenames as the sole record of truth.** Production databases carry historical state. An already-deployed versioned migration file must be treated as **an immutable artifact**; editing SQL after deployment causes checksum mismatches across environments.

### 3.1. Inspecting Flyway History with SQL

Example against the default history table:

```sql
SELECT
    installed_rank,
    version,
    description,
    type,
    script,
    checksum,
    installed_on,
    execution_time,
    success
FROM flyway_schema_history
ORDER BY installed_rank;
```

Quick check for failed entries, if the history table exists:

```sql
SELECT version, description, script, installed_on
FROM flyway_schema_history
WHERE success = false
ORDER BY installed_rank;
```

Note: on databases supporting transactional DDL like PostgreSQL, **when Flyway runs a migration inside a transaction and it rolls back cleanly, typically no failed history entry is committed**. For non-transactional migrations or other engines, a failed entry may remain. Therefore, **seeing no `success=false` rows does not guarantee every physical change is clean**; inspect DDL and database state directly.

### 3.2. Commonly Misunderstood Flyway Actions

| Operation | Primary Effect | What Does It NOT Do? |
|---|---|---|
| `info` | Reports migration status across history and source | Does not modify schema |
| `validate` | Checks mismatches per configuration | Does not restore schema |
| `migrate` | Applies pending migrations | Does not guarantee application compatibility |
| `repair` | Repairs history metadata per tool version/features: e.g., updates checksum/description/type or removes eligible failed entries | **Does not undo DDL or fix partial data** |
| `baseline` | Marks a baseline for a pre-existing database per policy | Does not execute old migrations |
| `clean` | Drops schema objects managed by the tool within configured scope | **Not a production recovery tool**; can cause severe data loss |

Options and syntax can vary by edition/major version. `repair` should be used **only after physical schema verification and an approved remediation decision**. Running `repair` just to turn CI green without fixing the underlying cause hides serious integration defects.

## 4. Liquibase: Changelogs, Checksums, and Locks Differ from Flyway

Liquibase manages **changesets** in changelogs and records execution history in default tables like `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` (names are configurable).

Illustrative formatted SQL changeset:

```sql
--liquibase formatted sql

--changeset checkout:add-order-status
ALTER TABLE orders
    ADD COLUMN status VARCHAR(32);

--rollback ALTER TABLE orders DROP COLUMN status;
```

This example includes a rollback instruction, which **does not mean rollback is always safe**: if the new app already wrote data to the column, dropping it loses data. Nor is every data/DDL change guaranteed to have a viable automated rollback.

| Concept | Incident-Handling Significance |
|---|---|
| Changeset ID + author + file path | Identifies changesets in Liquibase; must remain stable |
| Checksum | Detects modifications to previously recorded content |
| `DATABASECHANGELOG` | Metadata of applied changesets |
| `DATABASECHANGELOGLOCK` | Lock state preventing concurrent migration runs |
| `update` | Applies pending changesets |
| `validate` | Validates changelog within supported tool capabilities |
| `clearCheckSums` | Forces checksum recalculation on next execution |
| `changelogSync` | Marks eligible changesets as executed without running SQL |

**Warning:** `clearCheckSums` and `changelogSync` do not fix missing columns or incomplete backfills. Specifically, `changelogSync` can make history claim "executed" when the SQL **never ran**, so reserve it exclusively for verified and approved reconciliation procedures.

### 4.1. Inspecting Liquibase History and Locks

SQL example with default tables:

```sql
SELECT id, author, filename, dateexecuted, orderexecuted, exectype
FROM databasechangelog
ORDER BY orderexecuted;
```

```sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
```

If a lock is held, do not rush to "release all locks." Another migration may genuinely be running and holding a valid lock. First verify active jobs/pods/processes, connections, and sessions; only then follow policy for orphaned locks.

Flyway and Liquibase maintain separate metadata/lock tables; do not run both tools interchangeably against the same schemas without strict ownership separation.

## 5. PostgreSQL Transactional DDL: Rollback Works, But Not Always

PostgreSQL supports transactional DDL for many common statements. Example:

```sql
BEGIN;

ALTER TABLE orders
    ADD COLUMN status VARCHAR(32);

UPDATE orders
SET status = 'CREATED'
WHERE status IS NULL;

-- Simulate a failing statement inside the transaction:
SELECT 1 / 0;

COMMIT;
```

Inside a PostgreSQL transaction, a failing statement puts the transaction into an aborted state and changes do not commit; `ROLLBACK` is required. When Flyway runs a migration **genuinely within a single transaction**, its DDL/DML changes typically roll back together.

**Do not generalize from this example that "every PostgreSQL migration is atomic."** Critical conditions include:

- Whether the migration tool is configured to wrap the migration in a transaction.
- Whether the SQL contains commands disallowed inside transaction blocks.
- Whether the tool splits scripts or runs autocommit for specific statements.
- Whether the migration invokes external processes, HTTP/messaging calls, or writes to other systems.
- Whether a large backfill splits into multiple independent batch transactions.

### 5.1. Commands Requiring Special Attention

Certain PostgreSQL operations such as `CREATE INDEX CONCURRENTLY` and `VACUUM` have transaction-block restrictions; exact behavior also depends on PostgreSQL version and command. If a migration must use them, explicitly design **non-transactional execution** and test its failure path, rather than expecting rollback like regular `ALTER TABLE` commands.

Example:

```sql
CREATE INDEX CONCURRENTLY
    idx_orders_customer_id
ON orders(customer_id);
```

If interrupted or failed, PostgreSQL can leave behind an **invalid index** requiring inspection and cleanup per operational guidance. An ordinary `CREATE INDEX` and `CREATE INDEX CONCURRENTLY` **do not share the same transaction-block capability**.

Query to check index validity:

```sql
SELECT
    ns.nspname AS schema_name,
    tbl.relname AS table_name,
    idx.relname AS index_name,
    pg_index.indisvalid AS is_valid,
    pg_index.indisready AS is_ready
FROM pg_index
JOIN pg_class idx ON idx.oid = pg_index.indexrelid
JOIN pg_class tbl ON tbl.oid = pg_index.indrelid
JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
WHERE tbl.relname = 'orders';
```

Because a named index existing **does not prove it is valid**, tests checking only `pg_indexes` or `CREATE INDEX IF NOT EXISTS` are insufficient to confirm operational index state.

### 5.2. Rollback Comparison Table

| Situation | General Expectation | What Must Be Verified |
|---|---|---|
| PostgreSQL DDL in transaction with failing statement | Transaction rolls back; DDL/DML does not commit | History, actual tables/columns/indexes |
| `CREATE INDEX CONCURRENTLY` run outside transaction | May leave invalid objects/indexes | `pg_index`, dependencies, locks, cleanup |
| Multi-batch committed backfill | Earlier batches remain committed | Progress by key/range, idempotency |
| Migration emits events to broker | DB rollback does not recall sent events | Event IDs, outbox/transactional boundary |
| Tool killed mid-connection | Outcome depends on transaction/statement/commit timing | Never guess; inspect real DB |
| Database disk full or permission lost | May fail before/during DDL/DML | PostgreSQL logs, roles, disk space, schema state |

What matters is the **actual transaction boundary**, not just the migration filename.

## 6. Preparing Before Recovery: Five Verification Questions

When a pipeline reports "migration failed," on-call operators must answer:

1. **Where did it run?** Database host, cluster, schema/`search_path`, user/role, environment, PostgreSQL version.
2. **What version ran?** Application build SHA, migration version/checksum, Flyway/Liquibase version, container image or release artifact.
3. **Where did it fail?** Pre-run validation, SQL statement, transaction commit, history write, lock acquisition, or post-migration app startup?
4. **What side effects occurred?** Schema objects, backfilled data, invalid indexes, constraints, events/outbox, non-DB transactions.
5. **How do we return to a safe state?** Is transaction rollback enough, do verified backups/snapshots and restore tests exist, or must we roll forward with a fix migration?

### 6.1. Incident Record Template

```text
Incident ID:
Environment / database / schema:
Deployment build and migration artifact hash:
Tool/version (Flyway or Liquibase):
Last successful migration:
Failed or pending migration:
Original SQL error / SQLState:
History state and lock owner:
Objects/data changed:
Transaction mode and whether commit succeeded:
Latest verified backup and recovery point:
Applications still running and compatible schema range:
Decision: retry / forward fix / restore / stop
Owner, approver, validation evidence:
```

Capturing context before modifying metadata is vital because a "repair" operation can erase traces needed to diagnose root cause.

## 7. Scenario A: Clean Transaction Rollback

Suppose `V12__add_order_status.sql` contains:

```sql
ALTER TABLE orders
    ADD COLUMN status VARCHAR(32);

UPDATE orders
SET status = 'CREATED'
WHERE status IS NULL;

ALTER TABLE orders
    ADD CONSTRAINT ck_order_status
    CHECK (status IN ('CREATED', 'PAID', 'CANCELLED'));

-- Intentional error for illustration:
UPDATE orders SET unknown_column = 'x';
```

If Flyway/PostgreSQL executes the entire migration in **one transaction** and the final statement fails, changes performed in that transaction normally roll back.

**Handling workflow:**

1. Halt rollout of the new application; keep the old app running if still compatible.
2. Save error logs and SQLState, confirming the migration tool ran transactionally.
3. Check whether `status` and `ck_order_status` exist after the error; never guess from history.
4. Identify the SQL cause and fix the file **only if that migration has never succeeded in any environment requiring immutability**.
5. If another environment already applied that version, **do not arbitrarily edit the same-version script**; plan an appropriate forward/fix migration.
6. Run validate and migrate again on a test database cloning pre-failure state.
7. Verify schema, fixtures, and application behavior before a controlled retry.

**Note:** do not edit a deployed versioned migration simply because the current environment rolled back cleanly; other environments may already have recorded a successful checksum.

### 7.1. What Should Tests Assert?

On a dedicated database containing schema up through `V11`, deliberately run the broken `V12`:

- Migration must report an error.
- Uncommitted columns/constraints from `V12` must not appear.
- History must not misreport success.
- Pre-failure `orders` data must remain intact.
- Once a valid fix is used, migration proceeds and services query cleanly.

A test asserting only `assertThatThrownBy(flyway::migrate)` **is insufficient**; it fails to prove post-failure state is clean.

## 8. Scenario B: Non-Transactional Migration Left Partial Changes

For example, a non-transactional migration runs two commands sequentially:

```sql
-- Used only when tool/config explicitly configures non-transactional execution.
CREATE INDEX CONCURRENTLY
    idx_orders_customer_id
ON orders(customer_id);

-- Simulated failure in subsequent step:
CREATE INDEX CONCURRENTLY
    idx_orders_unknown
ON orders(column_does_not_exist);
```

The first index may already have succeeded before the second failed. On a blind rerun without state inspection, the first command fails with "relation already exists" or behaves unpredictably if `IF NOT EXISTS` is added.

**Never simply add `IF NOT EXISTS` and declare recovery solved.** An object with the right name yet wrong definition, predicate, columns, or validity is still drift.

### 8.1. Safe Recovery Workflow

1. **Contain:** stop failing migration jobs and block concurrent runs on that schema.
2. **Verify history:** version/checksum/state, tool version, transaction mode.
3. **Inspect catalog:** existing indexes/tables/constraints, definitions, validity, dependencies.
4. **Inspect data:** committed batches, un-updated rows, tenant/range boundaries.
5. **Choose remediation:** intentionally drop invalid objects or author a new fix migration, depending on rollout reach.
6. **Ensure script resumability:** rerunning on partial state must have intentional semantics, not merely "no error."
7. **Only after verifying and approving physical state, reconcile history** via appropriate repair/sync commands.
8. Run `validate`/migration and verify application behavior, locks, and metrics.
9. Document decisions and evidence.

### 8.2. Verify Definitions, Not Just Object Names

```sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'orders'
ORDER BY indexname;
```

Combine `pg_index.indisvalid`/`indisready` with `pg_indexes.indexdef` as needed. When objects are wrong, `DROP INDEX` or `DROP INDEX CONCURRENTLY` must obey PostgreSQL lock/transaction constraints and schema-change policy—never run casually in shared environments.

**Do not automatically run `DROP ... CASCADE`** just to make migration tests pass; it can wipe dependent objects or critical data.

## 9. Scenario C: Two Git Branches Reuse the Same Version

Suppose Team A adds:

```text
V24__add_order_discount.sql
```

While Team B also creates:

```text
V24__create_outbox_index.sql
```

After merging, the same migration version has two different files. Worse, staging may have already applied one `V24` while production is about to receive another with the same version.

### 9.1. Handling Before Deployment

- Reassign versions per repository conventions and release order.
- Rebase/rename one branch's file.
- Check inter-migration dependencies: column-creating files must precede column-indexing files.
- Run **fresh schema** and **incremental upgrade** tests on PostgreSQL.
- Ensure build artifacts contain only one file per valid version.
- Never disable validation options to "bypass" duplicate versions.

### 9.2. Handling After an Environment Has Applied One

If staging already applied Team A's `V24`, you cannot arbitrarily replace `V24` in source and tweak history to pretend Team B's ran too.

Determine:

1. Which environments applied which version, with what checksum/script?
2. What schema/data side effects did each produce?
3. Which version is canonical in release history?
4. Can the already-applied migration stay immutable while missing changes go into `V25` or a new forward version?
5. If an environment drifted, what dedicated remediation brings it to canonical state?

**Usually safer choice:** keep deployed migrations immutable; create a **new** migration with clear preconditions/validation to bring each environment to the desired state. Never falsify history so two distinct changes share one successful version.

### 9.3. Out-of-Order Migrations

Some tools provide options allowing migrations with lower versions than already applied (e.g., Flyway's configurable `outOfOrder`). This is not a universal conflict solver; it can cause **applied histories to diverge across environments**. Use it only after compatibility analysis and integration testing on the exact upgrade path.

## 10. Scenario D: Checksum Mismatch from Editing an Applied Script

Migration `V17__create_customer_index.sql` already succeeded. Later, someone renames the index or alters SQL in the same version file.

Flyway reports a validation checksum error; Liquibase similarly tracks changeset checksums. This is **a safeguard protecting history immutability**, not a nuisance to disable.

### 10.1. Classifying Checksum Drift Causes

| Cause | Resolution |
|---|---|
| Versioned migration edited post-deploy | Restore original script, add a new forward migration |
| Merge/formatter altered checksummed file content | Verify historical artifact, never mass-run `repair` |
| File path/name changed during resource refactor | Review tool configuration and identification rules |
| Manual DB hotfix without migration | Reconcile schema/catalog, create remediation/change record |
| Intentional repeatable migration update | Understand repeatable rerun behavior; test idempotency/results |
| Tool/version upgrade changed metadata format | Follow tool upgrade docs and migration workflow |

### 10.2. When Can `repair` or `clearCheckSums` Be Justified?

Only when all of the following are proven:

- Concrete evidence shows metadata needs reconciliation rather than fixing a physical schema defect.
- Actual data and schema have been reconciled against expected state.
- No unexecuted pending SQL is being hidden.
- An appropriate backup/rollback plan exists.
- The change is reviewed/approved with an audit log.
- Post-operation validation, physical assertions, and service integration tests will run.

Never use `Flyway.repair` or `Liquibase.clearCheckSums` to silently bless incompatible differences across environments.

## 11. Scenario E: Old and New Applications Sharing One Schema

During rolling deployments, old and new instances run concurrently:

```mermaid
flowchart LR
    OLD["App vN instances"] --> DB[("Transitional schema")]
    NEW["App vN+1 instances"] --> DB
    MIG["Migration job"] --> DB
    DB --> OUT["Different outbox/consumer versions"]
```

A migration can succeed in the database yet break the old app while it still serves traffic. For example:

- Immediately renaming `customer_name` breaks old app reads on the old name.
- Adding a non-default `NOT NULL` column breaks old app inserts omitting it.
- Altering enum values breaks old consumer deserialization.
- Dropping an index pushes old queries past latency limits.
- Changing outbox schemas before updating publishers/consumers.

These are **compatibility** failures, not necessarily migration tool failures.

## 12. Expand–Migrate–Contract: Changing Schemas Without Breaking Rolling Deploys

A common strategy:

1. **Expand:** add columns/tables/indexes such that the old app keeps working.
2. **Migrate/backfill:** populate data, update read/write code, monitor progress.
3. **Contract:** remove old columns or structures **after all dependent code has stopped**.

### 12.1. Example: Renaming `full_name` to `customer_name`

**Initial state:**

```sql
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

**Expand step — migration V41:**

```sql
ALTER TABLE customers
    ADD COLUMN customer_name TEXT;
```

Do not drop `full_name` immediately. Old app keeps using `full_name`; new app can begin dual-writing or fallback-reading per designed contract.

**Backfill step — executed in appropriate batches:**

```sql
UPDATE customers
SET customer_name = full_name
WHERE customer_name IS NULL;
```

The single SQL statement above illustrates semantics only. On large tables, batch by primary key, commit controlled chunks, and monitor locks/bloat/WAL/replication lag. Never assume one whole-table UPDATE transaction is safe for every production dataset.

**Invariant step — after backfill finishes:**

```sql
SELECT COUNT(*) AS missing_customer_name
FROM customers
WHERE customer_name IS NULL;
```

Only once data and all writers are compatible should `NOT NULL` be added, if required by business rules. On large tables, evaluate strategies avoiding prolonged locks per PostgreSQL version.

**Contract step — subsequent release:**

```sql
-- Execute only after all old readers/writers have stopped using it:
ALTER TABLE customers DROP COLUMN full_name;
```

### 12.2. Mandatory Compatibility Matrix

| Version | Old Schema | Expanded Schema | Contracted Schema |
|---|---|---|---|
| App vN knowing only `full_name` | Runs | Must run | Does not run |
| App vN+1 dual-read/dual-write | May need transition step | Runs | Depends on whether old dependency was removed |
| App vN+2 using only `customer_name` | Does not run | Runs if backfilled | Runs |

Release plans must ensure no rolling deployment window ever exposes app vN to a contracted schema. Never apply a column drop merely because fresh-schema CI tests for the new app pass.

### 12.3. When Is Dual-Write Required?

If old and new apps concurrently write the same logical field, a one-time backfill is insufficient: the old app keeps writing `full_name` post-backfill, leaving `customer_name` stale. You need a unified strategy such as:

- A transition release with dual-write code.
- Controlled unidirectional/bidirectional sync triggers (with conflict handling).
- Upgrading writers before completing backfill.
- Gating contract until data and writers are verified.

Do not pick dual-write by default without evaluating ownership and source of truth; it introduces synchronization risks.

## 13. Large Backfills: Designing for Resumability and Idempotency

A migration processing millions of rows can fail mid-way from timeouts, CPU, disk, locking, or job cancellation. When earlier batches committed, physical state is **partial progress**, not a full rollback.

### 13.1. Required Properties

- **Resumable:** rerunning picks up from unprocessed rows.
- **Idempotent:** rerunning never duplicates or corrupts completed data.
- **Bounded:** each batch caps rows, duration, and locks.
- **Observable:** tracks progress, error counts, high-watermarks, or metrics.
- **Concurrent-safe:** does not overwrite live business updates during backfill.
- **Verifiable:** queries confirm zero remaining missing or mismatched rows.

Conceptual example:

```sql
-- Select a missing batch using a stable key.
SELECT id
FROM customers
WHERE customer_name IS NULL
ORDER BY id
LIMIT 500;
```

Then update that exact ID set in a controlled transaction. With parallel workers, design proper locking/claiming—e.g., appropriate PostgreSQL row locking—rather than letting two workers SELECT the same batch.

### 13.2. The Trap of "Idempotent Because of `WHERE ... IS NULL`"

`UPDATE ... WHERE customer_name IS NULL` avoids overwriting already-populated rows, yet does not prove:

- Existing values are accurate.
- New writers aren't still writing only the old field.
- Rows previously updated wrongly (and thus non-null) are detected.
- The source field didn't change between SELECT and UPDATE.
- Retries yield results matching the same business rule.

Checking invariants like **missing count = 0** and **mismatch count = 0** is what truly matters. With sensitive data, log only aggregates or hashed IDs, avoiding full record dumps.

## 14. Repeatable Migrations and Initialization Data

Flyway repeatable migrations (usually prefixed `R__`) re-execute whenever their checksum changes. This fits objects like views/functions, provided rerun side effects are understood.

View example:

```sql
CREATE OR REPLACE VIEW order_summary AS
SELECT
    customer_id,
    COUNT(*) AS total_orders
FROM orders
GROUP BY customer_id;
```

When the definition changes, a repeatable migration updates the view per ordering/config. Yet a repeatable migration like:

```sql
INSERT INTO system_roles (name)
VALUES ('ADMIN');
```

can fail or duplicate rows on rerun without unique invariants or upsert logic. For seed data, define identity, ownership, and update semantics clearly.

**Principle:** repeatable scripts must be designed for safe re-execution, tested across data/definition updates, and never depend on accidental ordering. Never use repeatable migrations to silently patch versioned migration history.

## 15. Concurrency: Multiple Application Instances and Migration Locks

In multi-replica systems, if every instance runs migrations at startup, issues can occur:

- Instance A begins migrating.
- Instance B blocks waiting for the lock.
- A load balancer routes traffic to an instance started before the schema is ready.
- Instance C times out waiting for the lock.
- Long-running migrations exceed deployment readiness/liveness budgets.
- A process gets killed while holding a resource/lock.

Flyway/Liquibase provide DB/version-appropriate migration locks. Yet **having a lock does not automatically make rollout safe**; deployment ordering and startup/readiness checks must still be engineered.

### 15.1. Dedicated Migration Job Prior to Application Rollout

```mermaid
sequenceDiagram
    participant CI as Deploy Pipeline
    participant JOB as Migration Job
    participant PG as PostgreSQL
    participant APP as Application vN+1
    CI->>JOB: Start one managed migration job
    JOB->>PG: Acquire migration lock / validate
    JOB->>PG: Apply pending migrations
    PG-->>JOB: Commit, history success
    JOB->>PG: Verify schema invariants
    JOB-->>CI: Pass
    CI->>APP: Rollout new instances
    APP->>PG: Connect to compatible schema
    APP-->>CI: Readiness success
```

This model separates migration failures from application startup failures, though backward compatibility must still be checked if old app versions keep serving while the job migrates.

### 15.2. When a Lock Gets Stuck

Before clearing/releasing a lock:

1. Check if a migration job is still actively running.
2. Inspect PostgreSQL sessions, locks, transactions, and current SQL.
3. Confirm whether the job actually died or is simply waiting behind blocking locks.
4. Record history and modified objects.
5. Only after confirming an orphaned lock, follow runbook/tool commands to release it.
6. Run validate + physical verification before retrying.

Never auto-"unlock every startup," as that can break a **legitimately running** migration and cause concurrent schema corruption.

## 16. Testing Migrations with PostgreSQL Testcontainers

To protect PostgreSQL behavior, run **the real engine** rather than H2 in PostgreSQL compatibility mode and assuming DDL, transactions, or indexes match.

Important test categories:

| Group | Where Does the DB Start? | What the Test Proves |
|---|---|---|
| **Fresh bootstrap** | Empty database | Migrations build current schema from scratch |
| **Incremental upgrade** | Real schema/data at version N | Upgrading to N+1 preserves legacy data |
| **Transactional failure** | Pre-failure state | Rollback and recovery leave no invalid side effects |
| **Partial/non-transactional failure** | DB may be partially modified | Detection/remediation works without hiding invalid objects |
| **Version/checksum conflict** | History records another artifact | Validate blocks deploy and preserves evidence |
| **Rolling compatibility** | Transitional schema, app N and N+1 | Both versions work together per contract |
| **Post-migration behavior** | Upgraded schema | Real API/service/repository/outbox operations succeed |
| **Concurrency/locking** | Two migrators or rollout jobs | No uncontrolled concurrent schema edits |

### 16.1. Sample Dependencies for Spring Boot/JUnit

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    // Choose compatible starter/libraries and versions.
    implementation("org.flywaydb:flyway-core")

    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // Illustrative coordinates for Testcontainers Java 1.x.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

In newer Flyway versions, database support may live in separate modules (such as the PostgreSQL module); inspect your project's BOM and actual dependencies. Testcontainers coordinates may also vary across major versions. Always align compatible versions rather than pasting a snippet across majors.

### 16.2. Spring Boot Auto-Migrating at Context Initialization

Example configuration:

```yaml
# src/test/resources/application-it.yml (example, do not create here)
spring:
  flyway:
    enabled: true
    locations: classpath:db/migration
  jpa:
    hibernate:
      ddl-auto: validate
```

In an application with suitable Flyway autoconfiguration, Spring Boot runs migrations at context initialization before repository tests begin. `ddl-auto: validate` checks ORM metadata against the schema, yet **does not replace** migration tests for indexes, triggers, deferred constraints, and application behavior.

If context startup immediately crashes due to a broken migration, `@Test` method bodies **never execute**. Therefore, you cannot assert context-startup exceptions inside a regular `@SpringBootTest` method without a specialized harness. Fault-injection tests should generally **construct a Flyway instance directly and call migrate** outside the Spring Boot startup lifecycle.

### 16.3. Example: Fresh Schema Smoke Test with Testcontainers

Skeleton example assuming `CheckoutApplication`, Flyway, and real migration paths:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
@ActiveProfiles("it")
class FreshSchemaMigrationIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("checkout_it");

    @DynamicPropertySource
    static void connection(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void migrationsBuildRequiredSchemaAndConstraints() {
        Long successfulMigrations = jdbc.queryForObject(
            "SELECT COUNT(*) FROM flyway_schema_history "
                + "WHERE success = true",
            Long.class
        );

        assertThat(successfulMigrations).isPositive();

        Integer ordersTable = jdbc.queryForObject(
            "SELECT COUNT(*) FROM information_schema.tables "
                + "WHERE table_schema = 'public' "
                + "AND table_name = 'orders'",
            Integer.class
        );

        assertThat(ordersTable).isEqualTo(1);
    }
}
```

Actual imports, beans, domain types, and schemas must match your project. History table name, `public` schema, and `orders` table are examples; adjust assertions if the app uses multiple schemas or custom history table names.

**Do not stop at `successfulMigrations > 0`.** Inspect critical schema objects and run at least one real repository/service operation to verify mappings, constraints, and committed state.

### 16.4. Migration Failure Tests Must Inspect *Post-Failure* State

For fault-injection scenarios, create a Flyway instance pointing to test-only migration locations. Locations like `db/migration/fixture-base` and `db/migration/fixture-broken` below are **suggested test fixture structures to provide in a project**, not files this lesson creates.

```java
// Illustrative snippet running on a dedicated PostgreSQL Testcontainers DB.
Flyway flyway = Flyway.configure()
    .dataSource(
        db.getJdbcUrl(),
        db.getUsername(),
        db.getPassword()
    )
    .locations("classpath:db/migration/fixture-broken")
    .load();

assertThatThrownBy(flyway::migrate)
    .isInstanceOf(Exception.class);

// Next, inspect catalog/history via JDBC on a fresh connection:
// 1. Which migrations were recorded as successful?
// 2. Which objects remain / are they valid?
// 3. Is data from prior versions still intact?
// 4. Can recovery run again and bring the DB to the target schema?
```

To test "a script failing after several statements," arrange test fixture files and SQL matching the intended transaction mode. **Never call `clean()` against a production datasource**, and never manually edit tool history just to make exceptions vanish.

## 17. Testing Incremental Upgrades Instead of Only Fresh Databases

Some migrations fail only when historical data exists or when an older schema lacks a specific field. A fresh database can pass effortlessly.

### 17.1. Incremental Test Workflow

1. Create a clean PostgreSQL container.
2. Apply migrations up to **version N** via the tool's target-version option.
3. Seed representative data at schema N: nulls, valid duplicates, Unicode, timestamps, foreign keys, large records.
4. Commit seed data.
5. Run migrations from N to N+1.
6. Re-read data with SQL and new application code; check lossless transformation per contract.
7. Check new indexes/constraints and old app writes if rolling deployment applies.
8. Verify migration history is cleanly linear with no dirty/failed state.
9. If an outbox exists, verify event records remain intact and the publisher does not double-send.

```mermaid
sequenceDiagram
    participant J as JUnit
    participant FW as Flyway
    participant DB as PostgreSQL Container
    participant APP as App N+1
    J->>FW: Migrate to N
    FW->>DB: Create schema N
    J->>DB: Seed historical data, commit
    J->>FW: Migrate N -> N+1
    FW->>DB: Apply upgrade DDL + backfill
    J->>DB: Inspect metadata + rows
    J->>APP: Execute repository/service operations
    APP->>DB: Read/write per schema N+1
    DB-->>APP: Accurate results
    APP-->>J: Business assertions PASS
```

**Key difference:** fresh-schema tests only check creation from scratch; incremental tests also verify **compatibility with existing data**.

### 17.2. Which Seed Data Exposes Defects?

| Old-State Data | Defect Detectable |
|---|---|
| Nullable column full of `NULL`s | Adding `NOT NULL` without backfill |
| Two rows with duplicate business keys once permitted | New unique constraint fails to apply |
| Vietnamese/Unicode normalization strings | Collations/encoding differences |
| Timestamps across varied offsets | Incorrect timestamp conversion |
| Rows with legacy JSON payloads | Broken JSONB backfill mapping |
| Foreign key pointing to soft-deleted record | Wrong constraint/migration ordering |
| Unpublished outbox events | Data lost or publisher misreads new schema |
| Large tables with many rows | Timeouts/lock durations and batch strategy |
| Data across multiple past versions | Drift or flawed transformer assumptions |

An overly "clean" dataset with a few non-null rows will not represent critical production migration risks.

## 18. Fault Injection for Transaction, Network, and Resource Errors

When designing negative tests, verify the exact **failure mode**:

| Fault Injection | What Tests Should Observe |
|---|---|
| SQL syntax error in transactional migration | Migration fails and rolls back state appropriately |
| Unique constraint violated by legacy data | Migration fails with SQLState without losing data |
| Non-transactional DDL fails mid-way | Partial objects detected; recovery does not mask drift |
| Database connection severed | Tool surfaces error; committed state verified on fresh connection |
| Two migrators run concurrently | Tool/engine locks/serializes; no double-apply |
| Lock timeout or overlong migration | Rollout fails fast per policy; never serves half-migrated schema |
| Disk/permission error | Halts, preserves history/evidence, no auto-repair |
| New app deployed while schema is old | Readiness fails or code uses backward-compatible path |
| Old app running after expand | Continues working per compatibility matrix |

### 18.1. Never Simulate Faults by Killing a Production Database

Perform fault injection on **dedicated test containers/databases**. Testcontainers stop/kill, network proxies, or controlled SQL injection can simulate failures, each with different fidelity:

- Killing a connection before commit **does not guarantee whether the server committed or rolled back** if the outcome is ambiguous.
- A client timeout exception does not always prove the server rolled back.
- Open a **new connection** to inspect committed state after failure.
- When commit outcome is uncertain, migration recovery runbooks need idempotent detection and physical state reconciliation.

Good tests record fault conditions, logs, and final state rather than merely asserting "an exception was thrown."

## 19. Schema History Tests Do Not Replace Functional Checks

Suppose a test checks:

```java
assertThat(
    jdbc.queryForObject(
        "SELECT COUNT(*) FROM flyway_schema_history",
        Long.class
    )
).isGreaterThan(0);
```

This shows history contains entries, yet fails to prove:

- Entity mapping `customer_name` matches the schema.
- Actual constraints have the right predicate.
- Indexes are valid and built on the right columns.
- Backfills did not corrupt data.
- APIs read/write on the new schema.
- Transaction rollbacks do not emit external events.
- The application uses **the exact datasource** Flyway just migrated.

### 19.1. Connecting Assertion Layers

```text
Flyway/Liquibase history
        |
        v
information_schema / pg_catalog
        |
        v
Insert + update + select on PostgreSQL
        |
        v
Spring repositories and transactions
        |
        v
HTTP API / outbox / consumers (when in scope)
```

For example, post-migration, an API→DB test should:

1. Send `POST /api/orders` with a valid JSON contract.
2. Assert HTTP status, ID, and response.
3. Query the committed row from the test database by that ID.
4. Assert newly added columns carry the right values.
5. If writing outbox, assert the outbox row committed.
6. If broker is in scope, await event/consumer side effects by eventId.

Each layer validates a real boundary and catches a distinct class of regressions.

## 20. Fixtures, Transactions, and CI Isolation for Migration Tests

Migration tests typically alter **global schema**, not just one row of data. Hence they need stronger isolation than a simple repository test.

### 20.1. Ownership Rules

- Prefer a **dedicated** database/container for destructive/DDL/fault-injection tests.
- Never run two `DROP`/`ALTER` tests concurrently on the same shared schema.
- If tests only write data, use UUIDs and worker/invocation prefixes.
- Never `TRUNCATE` whole tables on a shared datasource across parallel workers.
- Never modify `flyway_schema_history` or `DATABASECHANGELOG` outside dedicated test databases.
- Pin image/version/schema/locale and configure explicitly.
- Keep Spring application context caching aligned with PostgreSQL container lifecycles.

### 20.2. Test Transaction Rollback Does Not Undo Every Migration

With JUnit/Spring TestContext:

- `@Transactional` on a test method can roll back DML in the test-managed transaction, yet does not cover DDL/jobs executed on other connections.
- Flyway/Liquibase may execute during Spring context startup, **before** the test method.
- Migrations may contain non-transactional DDL or external side effects.
- Outbox/consumers/schedulers run asynchronously outside the test transaction.
- `@DirtiesContext` does not restore database schemas or data.

Therefore, never use `@Transactional` as a "migration cleanup method." Destroying the dedicated database/container after collecting logs and assertions is far cleaner.

### 20.3. Spring Context Cache vs. Container Lifecycles

A `@Container static` managed by the JUnit extension lives per **test class**, while Spring TestContext can cache `ApplicationContext` longer. A subsequent class reusing a cached context whose datasource points to a stopped container hits intermittent suite errors.

For migration tests:

- Avoid reusing contexts pointing to stopped containers.
- Choose container/context lifecycles intentionally and verify them.
- Separate contexts for test groups using different migration locations/histories.
- Avoid slapping `@DirtiesContext` onto flawed lifecycle designs without accounting for startup overhead.
- For fault injection, consider avoiding full Boot contexts to control exact migration execution timing.

## 21. Anti-Patterns in Migration Recovery

| Anti-Pattern | Why Dangerous | Replace With |
|---|---|---|
| Deleting history and rerunning immediately | Can re-apply already committed DDL/DML | Reconcile schema, history, and transactions |
| Running `repair` immediately on error | Masks partial schema state | Repair metadata only after physical remediation |
| Using `clearCheckSums` to skip review | Does not fix behavioral mismatches | Restore original artifact or add new migration |
| Running `changelogSync` to force "done" | Unexecuted SQL gets marked applied | Evidence-backed, approved reconciliation |
| Running `clean` in production to "start fresh" | Loses schema and data | Restore/forward-fix per runbook |
| Editing deployed versioned migrations | Checksum drift across environments | Keep original file, add forward version |
| Enabling out-of-order carelessly | Inconsistent execution history | Check dependencies and upgrade paths |
| Testing migrations only on empty DB | Misses legacy data/schemas | Incremental upgrade tests |
| Treating all PostgreSQL DDL as transactional | Non-transactional DDL leaves partial state | Check transaction mode and catalog |
| Using `IF NOT EXISTS` to hide wrong objects | Object name existing ≠ right definition | Assert definition/validity |
| Rerunning non-idempotent backfills | Duplicates or overwrites data | Batches, ownership, progress checks |
| Ignoring old apps in rolling deploys | New schema breaks old readers/writers | Expand–migrate–contract and compatibility matrix |
| Increasing migration timeouts infinitely | Holds prolonged locks, hides root cause | Analyze queries/locks/resources and set sensible bounds |
| Testing PostgreSQL migrations on H2 | Different engine and dialect | PostgreSQL Testcontainers |
| Using shared DB for fault injection | Breaks parallel tests/workers | Dedicated database container |
| Asserting only history success | Fails to prove schema/data/service work | Catalog + DB operations + API assertions |
| Assuming tool error guarantees rollback | Client errors may not reveal server commits | Fresh connection, physical state, and history |
| Auto-unlocking on every startup | Can disrupt an active migration | Check lock owner/session, release per runbook |

## 22. Risk-Based Recovery Runbook

When an incident hits a shared or production environment, on-call responders can follow this sequence:

### Step 1 — Contain Error Amplification

- Pause new migration jobs targeting the same database/schema.
- Halt rollouts or traffic shifts to incompatible versions if necessary.
- Confirm which legacy apps remain active and whether the current schema stays compatible.
- Never delete history, drop objects, or mass-restart before gathering evidence.

### Step 2 — Gather Evidence

- Build SHA, migration artifact list/checksums, database engine/version.
- History, migration locks, and active sessions.
- SQLState, failing statement, stack trace, failure timestamp.
- Catalog objects/definitions, invalid indexes, tables/columns/constraints.
- Backfilled data, mismatch counts, transaction/outbox state.
- Latest backup/snapshot, PITR availability, and restore test status.

### Step 3 — Classify

| Question | If "Yes" | Handling Branch |
|---|---|---|
| Only validation/checksum failed, no SQL ran? | Yes | Artifact/history reconciliation |
| Transactional migration rolled back cleanly? | Yes | Fix root cause, re-verify, then retry |
| Partial DDL/data committed? | Yes | Physical remediation or forward fix |
| Multiple application versions active? | Yes | Compatibility/rolling deployment plan |
| External side effects occurred? | Yes | Dedicated outbox/idempotency/reconciliation |
| Commit outcome uncertain? | Yes | Read DB independently, never blind-retry |
| Backups exist yet restore untested? | Yes | Test restore before choosing rollback |

### Step 4 — Choose Action and Obtain Approval

- **Retry after clean rollback:** only after verifying transaction, schema, and history.
- **Roll-forward migration:** preferred when versioned changes shipped or new data arrived; create a new version fixing state.
- **Manual reconcile:** for specific partial objects/data, with SQL review and verification evidence.
- **Restore/PITR:** when forward-fix cannot meet safety goals; account for post-restore data loss and external side effects.
- **Canary rollout:** once validated in test environments, limit blast radius.

### Step 5 — Verify Outcome

- Tool validate/migrate succeeds with accurate history.
- No unexpected failed/dirty/invalid objects remain.
- Schema objects and definitions are accurate; data is intact.
- Migrations remain idempotent/resumable as designed.
- Old/new apps operate per compatibility matrix.
- API → DB transactions and outbox/consumers work across verified boundaries.
- Lock latency, query errors, replication lag, and resources return to acceptable ranges.

### Step 6 — Close Incident and Prevent Recurrence

- Write a concise postmortem: root cause, timeline, impact, remediation.
- Add regression tests **starting from the exact pre-failure state**, not just a clean DB.
- Add CI guards for build/checksum conflicts and migration linting per tool.
- Define owners and mandatory review for non-transactional DDL/large backfills.
- Assess recurrence likelihood under multi-replica, multi-CI-worker, and parallel pipelines.

**There is no universal "undo migration" button.** Recovery depends on engine, tooling, transaction boundaries, modified data, and external systems.

## 23. Practical Exercise: Rescuing a Checkout Deployment Stuck at V42

**Context:** Checkout uses PostgreSQL, Spring Boot, Flyway, and an outbox. Current deployment state:

- `V40__create_orders.sql` and `V41__create_outbox.sql` succeeded.
- `V42__add_customer_name.sql` began adding a column and backfilling.
- Another Git branch also created `V42__add_customer_index.sql`.
- Production still runs some vN replicas during the vN+1 rollout.
- The migration job failed; logs could stem from SQL or version validation.
- The outbox queue has events waiting for the publisher.

### 23.1. Investigation Branches

**Case A — Validate failed before executing SQL:**

1. Inspect migration history for `V42` and actual checksum.
2. Compare against the artifact being deployed.
3. If two different scripts share the same version, never alter history to accept both.
4. Keep the already-deployed script immutable; move missing changes into a new version.
5. Run upgrade tests from V41 with seeded data.

**Case B — SQL failed inside a transaction:**

1. Check transaction mode and confirm whether it rolled back cleanly.
2. Check catalog for any new columns/constraints.
3. Verify pre-failure rows/outbox remain intact.
4. Fix the root cause and re-test in an isolated database first.
5. Never assume PostgreSQL must have a `success=false` entry.

**Case C — Partial backfill:**

1. Check committed batches and remaining null rows.
2. Design ID/range-based resumption with ownership-safe queries.
3. Ensure new-app/old-writer updates aren't overwritten.
4. Verify counts/mismatches via SQL post-backfill.
5. Apply `NOT NULL`/contract schema only once data and writers are ready.

**Case D — Non-transactional index failed:**

1. Check index definition/`indisvalid`.
2. Confirm no migration job/lock is still active.
3. Remediate invalid/partial indexes safely.
4. Never just add `IF NOT EXISTS` to skip over it.
5. Validate and test queries against the recovered schema.

### 23.2. Acceptance Matrix to Automate

| ID | Scenario | What Must Be Proven |
|---|---|---|
| M01 | Fresh database migration | Current schema builds cleanly from scratch |
| M02 | Upgrade V41 → V42 with legacy rows | No lost orders/outbox |
| M03 | Pre-existing nulls/duplicates | Constraints apply cleanly or fail safely |
| M04 | Transactional SQL error | Clean rollback, history does not report success |
| M05 | Non-transactional DDL error | Partial state detected with clear remediation |
| M06 | Checksum mismatch | Validate blocks deploy without auto-repair |
| M07 | Duplicate versions from two branches | Build/tests catch conflict |
| M08 | Migration lock with two concurrent jobs | No uncoordinated simultaneous schema edits |
| M09 | Old app after expand step | Reads/writes per old contract keep working |
| M10 | New app on expanded schema | Reads/writes new field properly |
| M11 | Contract/drop old field | Runs only after all old readers/writers stop |
| M12 | Backfill rerun | No duplicate or corrupted data |
| M13 | Post-failure index | Accurate object definition and validity |
| M14 | API → DB post-upgrade | HTTP contract and committed rows right |
| M15 | Outbox post-migration | Pre/post-upgrade events handled properly |
| M16 | Parallel CI | No colliding schemas/containers/fixtures |
| M17 | App startup hits migration error | Fail fast, never serve traffic on wrong schema |
| M18 | Recovery marked complete | History, schema, data, and app all pass checks |

### 23.3. Self-Assessment Questions

1. Why is an absent `success=false` entry in `flyway_schema_history` insufficient to conclude a clean rollback?
2. Does `Flyway.repair` automatically drop invalid indexes or repair backfills?
3. In what scenario is editing a deployed `V42` file dangerous?
4. Does Liquibase `changelogSync` execute the SQL of the marked changesets?
5. Why must `CREATE INDEX CONCURRENTLY` be tested as non-transactional DDL?
6. If V42 passes on an empty DB yet fails on a 10M-row DB, which tests are needed?
7. Why do rolling deployments need schemas compatible with both vN and vN+1?
8. If a batched backfill is killed mid-way, why might restarting from the beginning be unsafe?
9. Why can `ALTER TABLE ... ADD COLUMN ... NOT NULL` break an old application?
10. When is a forward-fix migration better than trying to roll back the schema?
11. When a timeout occurs right as the client sends `COMMIT`, how do you determine the real outcome?
12. Does `@DirtiesContext` clean schemas or fix history after tests?
13. Why does a fault-injection test need its own PostgreSQL container?
14. If history reports success yet repositories query the wrong column, which assertions were missing?
15. How do you verify consumers lose no events when the outbox schema changes?

## 24. Checklist Before Marking Migration Tests Complete

- [ ] Database engine/version, schema, and roles used in tests are known.
- [ ] Target PostgreSQL runs for DDL/locking/transaction tests, not just H2.
- [ ] Both fresh bootstrap **and** incremental upgrades from schemas with legacy data are tested.
- [ ] Actual application migration locations are tested rather than manually built schemas.
- [ ] Deployed versioned migrations remain immutable.
- [ ] Duplicate versions/checksum mismatches are caught early in CI.
- [ ] History table/lock states are interpreted accurately per Flyway/Liquibase/version.
- [ ] DDL rollback tests conclude rollback only when transaction mode actually supports it.
- [ ] Non-transactional DDL tests check partial state and invalid objects.
- [ ] Backfills are idempotent/resumable with queries checking missing/mismatched data.
- [ ] `repair`/`clearCheckSums`/`changelogSync` are never used to hide schema drift.
- [ ] `clean` is never used against datasources holding data worth preserving.
- [ ] Recovery runbooks include backup/restore plans and audit evidence.
- [ ] Migration locks are never released while valid processes remain active.
- [ ] Expand–migrate–contract has a compatibility matrix across app versions.
- [ ] Critical constraints/indexes are checked via both catalog metadata and real SQL behavior.
- [ ] Tests verify real repository/API operations, not just metadata success.
- [ ] Assertions requiring committed state do not merely read inside uncommitted transactions.
- [ ] Commit failures, timeouts, or uncertain outcomes are tested where relevant.
- [ ] Outbox/broker side effects are tested separately with correlation/event IDs.
- [ ] Destructive tests are isolated via dedicated databases/containers.
- [ ] Fixtures, schemas, containers, and context caches align lifecycles in CI.
- [ ] Logs capture SQLState, migration version/checksum, schema state, and correlation IDs without leaking secrets.
- [ ] CI tiers fast tests and deep migration tests by risk.
- [ ] Test reports explicitly list which upgrade paths were verified, not just "migration passed."

## Conclusion

**A failed migration does not always roll back cleanly; a migration marked successful in history does not always mean the schema and application are right.** Incidents can arise from transaction boundaries, non-transactional DDL, partial backfills, checksum/version conflicts, locks, or compatibility gaps between concurrently running application versions.

The safe workflow is **contain error amplification → capture history and physical state → classify transaction/side effects → execute controlled remediation → verify schema, data, and business behavior**. Combining Flyway/Liquibase with PostgreSQL Testcontainers, JUnit/Spring TestContext, incremental upgrade checks, fault injection, and expand–migrate–contract helps teams catch migration bugs early, avoid tampering with metadata to hide real defects, and keep CI suites reliable.
