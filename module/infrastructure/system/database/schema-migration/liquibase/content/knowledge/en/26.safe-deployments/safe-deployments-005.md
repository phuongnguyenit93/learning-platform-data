# Adding NOT NULL, Foreign Keys, and Indexes on Large Tables

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **Safe Deployments** chapter, adding NOT NULL constraints, foreign keys, and indexes on large tables requires careful preparation because a short DDL statement can scan millions of rows, hold locks, spike replication lag, or halt application writes.

The goal is not merely getting the migration to succeed. Four conditions must be met simultaneously:

1. **Data correctness:** both existing and newly written data comply with the constraint.
2. **Minimal disruption:** limit long locks, table rewrites, timeouts, and query impact.
3. **Rollout compatibility:** old and new application versions can coexist during transition.
4. **Recoverability:** know which operations can roll back and which require a forward-fix or restore.

The deployment path typically consists of small steps: expanding the schema, protecting new writes, backfilling in batches, verifying, validating constraints, and only then finalizing the change. Techniques such as NOT VALID, VALIDATE CONSTRAINT, or CREATE INDEX CONCURRENTLY have DBMS-specific semantics; PostgreSQL examples in this lesson cannot be applied verbatim to MySQL, SQL Server, or Oracle.

## 1. Why Do Large Tables Require a Separate Deployment Strategy?

On a small table, adding NOT NULL, a foreign key, or an index may finish quickly. On a table with tens or hundreds of millions of rows, the same operation can:

- Scan the entire table to validate data.
- Hold locks that force write requests to wait.
- Generate massive WAL/transaction logs and increase replication lag.
- Cause contention for I/O, CPU, memory, and temporary space.
- Increase latency of running queries.
- Exceed statement timeouts or deployment time windows.
- Leave an incomplete index if the operation is interrupted.
- Make older application versions incompatible with the new schema.

An operation labeled online or concurrent does not mean zero locks or zero resource cost. It typically reduces certain write-blocking modes, yet still has phases requiring locks, data scans, or waiting for older transactions to finish.

### 1.1. Three Change Types with Distinct Characteristics

| Change | Primary Work | Risk on Large Tables |
|---|---|---|
| NOT NULL | Verify zero NULLs remain and prevent future NULL writes | Table scan, locks during validate/enforce, large backfill |
| FOREIGN KEY | Verify every child key references a valid parent key | Child table scan, expensive check queries, impact on parent writes/deletes |
| INDEX | Read data, sort, and build index structure | I/O, CPU, disk usage, locks, and write workload impact |

Never bundle all three into one long changeset. Separating phases helps pinpoint which step failed, inspect physical state, and resume with control.

### 1.2. Gathering Information Before Designing the Migration

Before writing the changelog, find out:

- Table size and estimated row count.
- INSERT/UPDATE/DELETE rates and peak traffic windows.
- Current rates of NULLs, duplicates, and orphans.
- Existing indexes and constraints.
- Long-running queries and transactions.
- DBMS, version, storage engine, and replication topology.
- Online/concurrent DDL capabilities of that exact version.
- Maximum acceptable lock wait and deployment window.
- Free disk space for indexes, temporary files, and logs.
- Consumers of the column/table: apps, batches, reports, ETL, CDC.

Even a COUNT(*) or anti-join on a huge table can consume heavy I/O. Measure on a representative environment, use catalog statistics where appropriate, and budget time for exact checks.

## 2. General Workflow: Expand, Backfill, Validate, Enforce

A safe deployment workflow typically follows these phases:

~~~text
Current state: large table, live data and active applications
                  |
                  v
1. EXPAND
   Add column/index/constraint in a non-breaking state
                  |
                  v
2. PROTECT NEW WRITES
   Prevent new data from continuing to violate the invariant
                  |
                  v
3. BACKFILL
   Repair legacy data in batches with checkpoints and throttling
                  |
                  v
4. VALIDATE
   Check existing data and validate constraint
                  |
                  v
5. ENFORCE
   Finalize NOT NULL / FOREIGN KEY / UNIQUE if needed
                  |
                  v
6. OBSERVE
   Monitor locks, latency, app errors, replication, and data
                  |
                  v
7. CONTRACT
   Remove transitional structures only in a later release once consumers are gone
~~~

The exact ordering depends on the change. For NOT NULL, protect new writes before or alongside backfill so new NULLs do not appear. For foreign keys, verify the parent table and unique key exist, check orphans, and build supporting indexes. For indexes, check workloads, uniqueness, online build options, and failure cleanup.

### 2.1. Every Phase Must Have Post-Conditions

| Phase | Post-Condition |
|---|---|
| Expand | New column or object exists; old app continues working |
| Protect | New writes cannot produce violating values |
| Backfill | Unprocessed row count drops to 0; data written accurately |
| Validate | Invariant queries pass; constraint is validated |
| Enforce | DBMS metadata shows NOT NULL/FK/unique enabled |
| Observe | No abnormal error spikes, prolonged locks, or excessive replication lag |
| Contract | Zero apps/jobs still use transitional structures |

Never mark a migration complete merely because DATABASECHANGELOG contains the changeset row. Verify physical schema and data state directly.

## 3. Preparing Liquibase and Changeset Rules

Liquibase helps version change steps, record history, and orchestrate execution. For DDL on large tables, keep changesets small, name them by intent, include appropriate preconditions, and evaluate rollbacks individually.

Example layout:

~~~text
db/changelog/
  orders/
    db.changelog-master.yaml
    040-add-delivery-status.yaml
    041-protect-delivery-status.yaml
    042-backfill-delivery-status.yaml
    043-enforce-delivery-status.yaml
    044-create-orders-customer-index.yaml
    045-add-orders-customer-fk.yaml
~~~

This breakdown is illustrative; a large backfill may be executed by a separate job rather than a changeset running entirely in one transaction. The root changelog must include files in proper order, and all deployed changesets must remain immutable.

### 3.1. Never Modify Already-Run Changesets

If a column-creation changeset has already deployed, never edit it later to add NOT NULL. Add a new changeset. Changing history triggers checksum mismatches, while older and newer databases may end up with different structures.

### 3.2. Use Preconditions to Halt When Assumptions Fail

Preconditions verify table/column existence or data readiness. However, preconditions do not replace backfill planning, lock analysis, and performance testing.

For mandatory changes, prefer halting explicitly when invariants are unmet. Never use MARK_RAN to record a changeset as executed when the actual constraint was not created.

### 3.3. Be Careful with Non-Transactional Changesets

Some online/concurrent statements cannot run inside a transaction. When using runInTransaction: false, keep the changeset small—ideally containing a single standalone operation—and plan status inspection if the statement fails mid-way.

Liquibase cannot roll back already-committed DDL simply because recording the changeset failed. Inspect the database catalog before retrying.

## 4. Safely Adding NOT NULL on a Large Table

Suppose table app.orders has a newly added nullable column delivery_status. The goal is that eventually every row has a value and the database rejects NULL writes.

Adding it directly:

~~~sql
ALTER TABLE app.orders
ALTER COLUMN delivery_status SET NOT NULL;
~~~

can force the DBMS to scan data and acquire an aggressive lock. On a large table, this can block write requests for a long time. A multi-step strategy lets you actively control timing and load.

### 4.1. Step 1: Add Nullable Column

Liquibase YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-040-add-delivery-status
      author: database-team
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: delivery_status
                  type: VARCHAR(24)
~~~

A nullable column lets old applications keep operating if they do not yet supply a value. Never add NOT NULL immediately before existing data is backfilled and all writers are compatible.

Check ADD COLUMN impact per DBMS/version. Some engines perform fast metadata-only changes with appropriate types/defaults; other data types, default expressions, or versions may trigger a table rewrite.

### 4.2. Step 2: Deploy Compatible Application

Before enforcing NOT NULL, ensure all writers can supply delivery_status:

- Order-writing APIs and services.
- Batch imports.
- Message/event consumers.
- Admin scripts.
- External ETL or integrations.

New code can write a business default value. During rolling deployments, old instances may still write NULL; therefore, determine when all writers have been upgraded.

### 4.3. Step 3: Protect New Writes

If supported by the DBMS, add an unvalidated CHECK constraint to guard new and updated rows without scanning all existing rows yet. PostgreSQL-specific example:

~~~sql
ALTER TABLE app.orders
ADD CONSTRAINT ck_orders_delivery_status_nn
CHECK (delivery_status IS NOT NULL) NOT VALID;
~~~

NOT VALID means the constraint is not checked against existing rows at creation time. PostgreSQL still enforces the condition on new INSERT/UPDATE statements afterward. Existing rows with NULL can remain until backfill and validation complete.

One consequence to anticipate: when an existing row with NULL is updated, PostgreSQL also checks the CHECK constraint on the new row version. Thus, an UPDATE modifying another column can fail if delivery_status remains NULL. Backfill must populate delivery_status in the same update, and you must verify old applications have no flows updating those rows while leaving it NULL. That is why compatible writers must be deployed and workloads checked before enabling the CHECK constraint.

This step can be managed via a Liquibase changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-041-protect-delivery-status
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              ADD CONSTRAINT ck_orders_delivery_status_nn
              CHECK (delivery_status IS NOT NULL) NOT VALID;
      rollback:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              DROP CONSTRAINT ck_orders_delivery_status_nn;
~~~

The NOT VALID syntax in this example is PostgreSQL-specific. Do not use it verbatim on other DBMSs. Manage constraint names to avoid collisions with existing objects.

### 4.4. Step 4: Batched Backfill

Do not update millions of rows in one large transaction if avoidable. Split data into bounded batches with checkpoints and resumability.

Illustrative SQL for a batch by ascending key:

~~~sql
UPDATE app.orders
SET delivery_status = 'PENDING'
WHERE id > :lower_id
  AND id <= :upper_id
  AND delivery_status IS NULL;
~~~

:lower_id and :upper_id are parameters controlled by the backfill job, not placeholder syntax passed verbatim to Liquibase. The job must:

1. Select a bounded key range.
2. Update only rows still NULL.
3. Commit the batch.
4. Persist the checkpoint.
5. Measure duration, row counts, and replication lag.
6. Pause if load or lag exceeds thresholds.
7. Resume from checkpoint after recovery.

PENDING is only an example. Confirm business rules; never assign an arbitrary default just to make a constraint pass.

For tables without an ascending key, use an appropriate primary key, work table, or stable pagination mechanism. Avoid large OFFSETs on huge tables because cost grows with position.

### 4.5. Step 5: Verify Zero NULLs Remain

Example:

~~~sql
SELECT COUNT(*) AS null_count
FROM app.orders
WHERE delivery_status IS NULL;
~~~

The expected result is 0. On large tables, an exact query can scan significant data. Statistics can track progress, but before enforcing you need an exact check or the DBMS's native constraint validation mechanism.

Also check active writers: if old applications still insert NULLs during backfill, the count may never reach 0 or may rise again after checking.

### 4.6. Step 6: Validate CHECK Then Set NOT NULL

PostgreSQL allows validating an added constraint via:

~~~sql
ALTER TABLE app.orders
VALIDATE CONSTRAINT ck_orders_delivery_status_nn;
~~~

Once the constraint is validated, you can set NOT NULL:

~~~sql
ALTER TABLE app.orders
ALTER COLUMN delivery_status SET NOT NULL;
~~~

On PostgreSQL versions supporting this optimization, a validated CHECK constraint proving zero NULLs can avoid a full-table rescan when setting NOT NULL. Even so, SET NOT NULL still acquires an appropriate lock; verify the exact version and measure on an equivalent environment.

Once NOT NULL is applied, the temporary CHECK constraint can be dropped:

~~~sql
ALTER TABLE app.orders
DROP CONSTRAINT ck_orders_delivery_status_nn;
~~~

Split validate, enforce, and cleanup into separate changesets or operational steps so you can pause between phases, inspect state, and proceed safely.

### 4.7. Sample Changesets for Validate and Enforce

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-043-validate-delivery-status
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              VALIDATE CONSTRAINT ck_orders_delivery_status_nn;

  - changeSet:
      id: orders-044-enforce-delivery-status
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              ALTER COLUMN delivery_status SET NOT NULL;
~~~

This is a PostgreSQL illustration. Before using, inspect constraint and column state in the catalog, engine version, lock timeout, and retry rules. If the validate changeset succeeds while enforce fails, the CHECK constraint remains in place and continues guarding new writes.

## 5. Adding Foreign Keys on Large Tables

A foreign key guarantees every value in the child table references a valid row in the parent table. For instance, orders.customer_id references customers.id.

Before adding an FK, confirm:

- Parent and child tables exist in the right schemas.
- Columns on both sides have compatible data types.
- The referenced parent column has an appropriate PRIMARY KEY or UNIQUE constraint.
- Current child data contains zero orphan rows.
- New writers will not create new orphans.
- An appropriate index exists on the child FK column for parent update/delete workloads.
- Lock and validation impacts have been tested on the target DBMS.

### 5.1. Finding Orphan Rows Before Adding an FK

Illustrative query:

~~~sql
SELECT COUNT(*) AS orphan_count
FROM app.orders o
LEFT JOIN app.customers c
  ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
~~~

If the result is greater than 0, determine the root cause and business remediation. Never delete orders, assign dummy customers, or skip failing rows merely to get the constraint added.

On very large tables, an anti-join can be I/O-intensive. Ensure the parent table has an index/primary key on the referenced column; consider indexing orders.customer_id and running within a suitable window. You can inspect in key ranges for investigation, but before validating the full constraint you still need proof that all data is valid.

### 5.2. Preparing an Index on the Foreign Key Column

Many DBMSs do not automatically create an index on the child referencing column when adding a foreign key. PostgreSQL does not auto-create this index. An index speeds up joins and can reduce cost when deleting/updating parent keys because the engine must locate matching child rows.

Index example:

~~~sql
CREATE INDEX idx_orders_customer_id
ON app.orders (customer_id);
~~~

On large tables, index creation usually requires an online/concurrent strategy if supported by the DBMS. Do not blindly create an index if an existing index already leads with the same column and serves the workload; check column order, predicates, selectivity, and query plans.

### 5.3. PostgreSQL: ADD FOREIGN KEY NOT VALID

PostgreSQL supports adding an FK with NOT VALID:

~~~sql
ALTER TABLE app.orders
ADD CONSTRAINT fk_orders_customers
FOREIGN KEY (customer_id)
REFERENCES app.customers (id)
NOT VALID;
~~~

This avoids scanning all existing data at constraint-creation time. The constraint still applies to new changes after creation. Once existing data is verified, run:

~~~sql
ALTER TABLE app.orders
VALIDATE CONSTRAINT fk_orders_customers;
~~~

Validation scans existing rows. In PostgreSQL, this uses a lock mode designed to minimize interference with concurrent writes compared to direct constraint addition; it can still consume significant I/O and contend with other locks. Verify version and workload before running.

Liquibase example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-050-add-customer-fk-not-valid
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              ADD CONSTRAINT fk_orders_customers
              FOREIGN KEY (customer_id)
              REFERENCES app.customers (id)
              NOT VALID;
      rollback:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              DROP CONSTRAINT fk_orders_customers;

  - changeSet:
      id: orders-051-validate-customer-fk
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              VALIDATE CONSTRAINT fk_orders_customers;
~~~

NOT VALID does not mean the FK is completely disabled. It skips verifying legacy rows at creation time; new writes must still satisfy the constraint. This is crucial for backfilling/repairing old data without introducing new orphans.

### 5.4. When FK Validation Fails

If orphan rows exist, validation fails and the constraint remains unvalidated. Do not delete Liquibase history or manually mark the changeset successful. Instead:

1. Read the error and identify offending keys.
2. Trace the source producing orphans.
3. Remediate data per business rules.
4. Confirm new writers do not produce additional orphans.
5. Re-run validation under control.
6. Verify constraint metadata shows validated.

If the constraint was created but the changeset was not recorded due to an unexpected failure, inspect the catalog before retrying. Never re-run ADD CONSTRAINT when the object already exists.

## 6. Creating Indexes on Large Tables

Indexes accelerate certain read queries but incur creation and maintenance costs. Each additional index increases storage usage, INSERT/UPDATE/DELETE duration, vacuum/maintenance overhead, and backup cost.

Before creating an index:

- Identify the query or constraint requiring the index.
- Check existing indexes and column ordering.
- Inspect query plans and selectivity.
- Estimate table size and expected index size.
- Assess free disk space and I/O headroom.
- Choose the appropriate DBMS index-creation mode.
- Plan failure recovery if the statement is interrupted.
- Prepare post-checks confirming the index is valid and used by the optimizer.

### 6.1. PostgreSQL: CREATE INDEX CONCURRENTLY

PostgreSQL supports CREATE INDEX CONCURRENTLY, allowing writes to continue during most of the index build, though the command can take longer and must wait on certain transactions/snapshots. It is not completely lock-free.

Example:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_customer_created
ON app.orders (customer_id, created_at);
~~~

This command cannot run inside a transaction block. With Liquibase, the changeset requires runInTransaction: false:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-060-create-customer-created-index
      author: database-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE INDEX CONCURRENTLY idx_orders_customer_created
              ON app.orders (customer_id, created_at);
      rollback:
        - sql:
            splitStatements: false
            sql: |
              DROP INDEX CONCURRENTLY app.idx_orders_customer_created;
~~~

A non-transactional changeset should contain only one primary operation. If index creation fails, PostgreSQL can leave an invalid index behind. Before retrying, inspect the catalog and handle the invalid index per standard procedure. Never blindly add IF NOT EXISTS: an existing invalid index with that name can cause the statement to skip rather than create a valid index.

### 6.2. Checking PostgreSQL Index Progress and Status

Monitor progress via the appropriate system view, such as pg_stat_progress_create_index, and inspect status in pg_index:

~~~sql
SELECT
    i.indexrelid::regclass AS index_name,
    i.indisready,
    i.indisvalid
FROM pg_index i
WHERE i.indexrelid = 'app.idx_orders_customer_created'::regclass;
~~~

indisvalid = true is part of the evidence that the index is valid; also check its definition, target table, and query plan. Do not rely merely on the index name appearing in the catalog.

### 6.3. Unique Indexes on Large Tables

If UNIQUE is required, first search for duplicates using the exact collation/normalization/NULL semantics of the DBMS. On PostgreSQL, you can build a unique index concurrently and then attach a constraint using that index:

~~~sql
CREATE UNIQUE INDEX CONCURRENTLY ux_customers_external_code
ON app.customers (external_code);

ALTER TABLE app.customers
ADD CONSTRAINT uq_customers_external_code
UNIQUE USING INDEX ux_customers_external_code;
~~~

Split the two commands across appropriate transactions/changesets: CREATE INDEX CONCURRENTLY must run outside a transaction block; attaching the constraint is a separate operation. If the unique index build fails due to duplicates, remediate the data before retrying. Never delete duplicates arbitrarily.

Partial or expression unique indexes may not be attachable as a UNIQUE constraint in this way. Clarify whether the requirement is a business constraint or a query-serving index.

## 7. DBMS-Specific Strategies

There is no single universal online DDL syntax across all databases. Check the exact engine version, edition, storage engine, and operation type.

| DBMS | Common Mechanisms | What to Verify |
|---|---|---|
| PostgreSQL | NOT VALID, VALIDATE CONSTRAINT, CREATE INDEX CONCURRENTLY | Lock mode, version, transaction blocks, invalid indexes |
| MySQL/InnoDB | Online DDL with ALGORITHM and LOCK depending on operation/version | Engine, version, ALTER type, metadata locks, FKs, and fallback |
| SQL Server | ONLINE = ON for certain index operations/versions/editions; resumable index build where supported | Edition, version, index type, brief start/end locks |
| Oracle | Online/parallel options and staged constraint enable/validate mechanisms | Version, options/licensing, locks, and DDL limits |

### 7.1. MySQL/InnoDB

Some ALTER TABLE operations support ALGORITHM=INPLACE or ALGORITHM=INSTANT, and can use LOCK=NONE when supported by engine/version. However, not every NOT NULL, FK, or index change can execute online.

Example syntax to evaluate per version:

~~~sql
ALTER TABLE orders
ADD INDEX idx_orders_customer_created (customer_id, created_at),
ALGORITHM=INPLACE,
LOCK=NONE;
~~~

If LOCK=NONE is unsupported, let the statement fail explicitly rather than dropping the clause and accidentally permitting an aggressive lock. Consult documentation/metadata for the exact MySQL version, test on a near-production-sized clone, and watch metadata locks.

For changes requiring table rebuilds or exceeding SLAs, consider online schema change tools such as gh-ost or pt-online-schema-change. These tools have specific trigger/replication/cutover mechanics and limits; review FKs, triggers, unique keys, replication, and rollback capability.

### 7.2. SQL Server

SQL Server supports online options for certain index operations depending on version, edition, and operation type. Illustrative example:

~~~sql
CREATE INDEX IX_Orders_Customer_Created
ON dbo.Orders (CustomerId, CreatedAt)
WITH (ONLINE = ON);
~~~

Never assume every edition or index type supports ONLINE = ON. Some operations still acquire locks at start/completion phases and may require additional disk space. Check documentation for the exact version/edition, test on representative data, and monitor blocking.

### 7.3. Oracle

Oracle provides online options for certain index/constraint operations and can support staged constraint enable/validate. Syntax, capabilities, and conditions depend on version, object types, and configuration. Never copy PostgreSQL NOT VALID or CREATE INDEX CONCURRENTLY syntax to Oracle.

### 7.4. H2 Does Not Replace Production DBMSs

H2 is helpful for fast unit tests, but does not accurately simulate locks, DDL transactions, online indexes, optimizers, constraint validation, or SQL dialects of PostgreSQL/MySQL/SQL Server/Oracle. For large-table migrations, run integration tests on the representative engine and version.

## 8. Lock Duration, Timeouts, and System Health

An online operation can still acquire metadata locks or brief but strong locks at start/finish. If a long-running transaction holds a lock, DDL may wait; when DDL sits at the head of the lock queue, subsequent requests can pile up behind it.

Before running:

- Identify long transactions and queries holding locks.
- Choose appropriate lock_timeout/timeouts for the DBMS.
- Set bounded statement timeouts or job timeouts.
- Run during an appropriate load window.
- Monitor active sessions, lock waits, and deadlocks.
- Monitor CPU, I/O, free disk space, and WAL/binlog/transaction logs.
- Monitor replication lag and consumer lag.
- Prepare stop criteria when latency or errors breach thresholds.

Do not set excessively high timeouts just to force DDL through eventually. A statement waiting on a lock for a long time can trigger a cascading outage.

### 8.1. Observability During Deployment

Useful metrics:

| Category | Metrics |
|---|---|
| Database sessions | Active sessions, long transactions, lock waits, deadlocks |
| DDL/index | Build progress, elapsed time, index validity |
| Resources | CPU, IOPS, free disk, temp space, WAL/binlog |
| Replication | Lag, apply rate, replica health |
| Application | p95/p99 latency, timeouts, error rate, pool saturation |
| Data | Remaining NULLs, orphans, duplicates, batch progress |

Capture baselines prior to migration to distinguish normal traffic from DDL impact. When thresholds are exceeded, halt subsequent steps and assess current state; never launch a second parallel DDL run.

## 9. Large-Scale Backfills

Backfilling is often the most time-consuming part of preparing NOT NULL or FKs. Do not place a multi-million-row UPDATE inside a default changeset if it creates giant transactions, long locks, or excessive log volume.

### 9.1. Batching and Checkpointing

A backfill job should include:

- A stable pagination key.
- Configurable and measured batch sizes.
- Idempotent conditions for safe re-runs.
- Checkpoints persisted after each batch.
- Rate limits or sleep intervals.
- Metrics for rows read/updated/errored.
- Pause/resume capability.
- Rules for handling unconvertible rows.
- Post-completion verification.

Logic example:

~~~text
last_processed_id = checkpoint

while rows remain to process:
    fetch next key range
    update rows in range missing target value
    commit batch
    verify processed row count
    save checkpoint
    if load/replication lag exceeds threshold:
        pause
~~~

The job can run outside Liquibase but must be managed alongside the release: version, code, parameters, logs, and status. Liquibase changesets should capture start/end points or schema states; never let an unversioned personal script become a mandatory production step.

### 9.2. Avoiding Overwriting New Data

Backfill conditions must update only missing rows, e.g. WHERE delivery_status IS NULL. Never overwrite values updated by the application while the job runs.

For complex transformations, use a staging table or versioned mapping to identify processed rows cleanly. Verify concurrency between backfill and application writers.

### 9.3. Correctness of Backfill Values

Not every NULL can receive the same default. For example, customer_id cannot be set to a dummy customer for orphan orders. You may need to reconcile against an authoritative source, fix mappings, or route invalid rows to a manual remediation queue.

If the true value cannot be determined, halt constraint enforcement and resolve business data issues first.

## 10. Preconditions and Post-Conditions in Liquibase

Preconditions verify assumptions before a changeset executes. Example prior to validating NOT NULL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-042-check-delivery-status-ready
      author: database-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.orders
              WHERE delivery_status IS NULL
      changes:
        - sql:
            sql: |
              ALTER TABLE app.orders
              VALIDATE CONSTRAINT ck_orders_delivery_status_nn;
~~~

This is illustrative; an SQL check can be expensive on large tables and constraint validation already performs an exact check. You may prefer the DBMS's native validation as the final confirmation rather than scanning manually multiple times.

Post-conditions after changesets:

- Column shows NOT NULL in metadata.
- FK constraint exists and is validated.
- Index exists, matches definition, and is valid/usable.
- Zero NULLs, orphans, or duplicates per invariant.
- Applications and critical queries function normally.

Do not treat status EXECUTED in DATABASECHANGELOG as the sole proof. Changesets can be recorded under various execution types; check EXECTYPE and the database catalog.

## 11. Organizing Changesets by Phase

Illustrative organization for PostgreSQL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-040-add-delivery-status
      author: database-team
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: delivery_status
                  type: VARCHAR(24)

  - changeSet:
      id: orders-041-protect-delivery-status
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              ADD CONSTRAINT ck_orders_delivery_status_nn
              CHECK (delivery_status IS NOT NULL) NOT VALID;

  - changeSet:
      id: orders-043-validate-delivery-status
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              VALIDATE CONSTRAINT ck_orders_delivery_status_nn;

  - changeSet:
      id: orders-044-enforce-delivery-status
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              ALTER TABLE app.orders
              ALTER COLUMN delivery_status SET NOT NULL;
~~~

Backfill may sit between changesets 041 and 043, executed by a batched job. When doing so, release orchestration must wait for backfill completion before running validate. Do not let a root changelog run validate immediately after protect if backfill is an unfinished asynchronous step.

### 11.1. Never Use One Long Changeset for the Whole Process

If a single changeset adds a column, backfills millions of rows, adds an FK, builds an index, and enforces NOT NULL, controlling transactions, timeouts, and partial failures becomes difficult. Splitting allows you to:

- Deploy compatible applications first.
- Run backfill in its own time window.
- Validate once data is ready.
- Monitor progress step by step.
- Stop or resume without repeating completed work.

## 12. Rollback and Recovery

Not every step has the same rollback characteristics.

| Step | Reversibility | Considerations |
|---|---|---|
| Add nullable column | Can drop column | If app wrote data, dropping loses that data |
| Add CHECK/FK | Can drop constraint | After drop, DB stops enforcing invariant |
| Backfill | Not automatically reversible | Must retain old values or recovery rules |
| Create index | Can drop index | Costly time/resources if rebuild is needed |
| Enforce NOT NULL | Can drop NOT NULL | Does not restore original NULLs that were backfilled |
| Validate constraint | Does not modify data | Constraint state may persist after later step fails |

### 12.1. Rollback of Concurrent Indexes

If PostgreSQL concurrent index creation fails, you may need to clean up an invalid index. Before dropping, verify exact name and definition. DROP INDEX CONCURRENTLY also cannot run inside a transaction block; rollback changesets need runInTransaction: false if executed that way.

### 12.2. Rollback of Backfill Data

If backfill replaced NULL with PENDING, rolling back by resetting all PENDING rows to NULL can corrupt rows whose status users updated after the migration. To reverse accurately, record the exact set of modified rows and prior values, or use a controlled audit/mapping mechanism.

Without original values, a forward-fix is usually safer than a speculative rollback.

### 12.3. Never Drop Transitional Structures Too Early

A temporary CHECK constraint or legacy column should only be cleaned up once final constraints are active, all applications are compatible, and post-conditions pass. Keeping transitional structures for one extra release can make application rollbacks safer.

## 13. Testing on Representative Data and DBMSs

A migration may run quickly on a 1,000-row test database yet take hours in production. Test with realistic scale, data distribution, and load.

Test scenarios:

- Tables with millions of rows and realistic NULL ratios.
- Concurrent long transactions and continuous writers.
- Intentional duplicates/orphans to confirm validation halts properly.
- Pre-existing duplicate indexes or invalid indexes from prior attempts.
- Replicas/CDC to observe lag.
- Old and new application versions running concurrently.
- Mid-execution DDL failure and retry procedures.
- Rollback/forward-fix rehearsal on a clone.

### 13.1. Fresh-Install vs Upgrade-Path Testing

Fresh-install tests confirm the root changelog builds the final schema. Upgrade-path tests confirm new migrations work on databases with existing history and data. For NOT NULL/FK/indexes on large tables, upgrade-path testing is critical because only there do realistic data and workloads exist.

### 13.2. Measure, Do Not Guess

Record:

- Lock wait and lock hold times.
- Backfill/validation/index build durations.
- CPU, I/O, WAL/logs, and disk usage.
- Replication lag.
- p95/p99 latency and error rates.
- Updated row counts and remaining NULLs/orphans.
- Post-run constraint/index status.

Use measurements to size batches, schedule windows, and set stop thresholds.

## 14. Deploying by DBMS and Version

An operation supported online in one DBMS may hold long locks in another. Maintain an explicit support matrix:

| Component | Details to Pin |
|---|---|
| DBMS | PostgreSQL/MySQL/SQL Server/Oracle |
| Version | Supported major/minor version |
| Storage engine | E.g., InnoDB for MySQL |
| Liquibase | CLI version or Spring Boot dependency |
| JDBC driver | Compatible driver version |
| DDL mode | Concurrent/online/in-place/transactional |
| Timeouts | Lock/statement/job timeouts |
| Replication | Replication type and lag thresholds |

Never use H2 as sole proof for an online DDL change. SQL generated by Liquibase differs by DBMS; inspect update-sql and test on the real engine.

## 15. CI/CD and Deployment Orchestration

A pipeline can gate migrations across stages:

~~~text
Pull request
    |
    v
Review DDL + data + DBMS compatibility
    |
    v
validate + status + update-sql
    |
    v
Test on database with representative data
    |
    v
Expand schema
    |
    v
Deploy compatible application
    |
    v
Batched backfill job
    |
    v
Check NULL / orphan / duplicate
    |
    v
Validate constraint + enforce
    |
    v
Post-check index / lock / latency / replication
    |
    v
Allow next release
~~~

Control points:

- Every step has a clear artifact and version.
- Already-run changesets are never edited.
- Backfill jobs have checkpoints and idempotency.
- Jobs can pause/resume without overwriting newer data.
- SQL preview and update use the exact same artifact/config.
- Mandatory migration failures must exit non-zero.
- Do not roll out applications depending on a constraint before enforce completes.
- Record status per database when deploying to multiple targets.
- Archive logs and post-check outputs scrubbed of secrets/PII.

### 15.1. Limiting Concurrency

Do not run multiple heavy backfills or index builds concurrently on the same database without measuring resources. One job can saturate I/O and prolong others; multiple DDL statements waiting on locks can queue application requests behind them.

The orchestrator should limit concurrent migration jobs per database/target, enforce a cancellation policy, and allow retries only after verifying prior state.

## 16. Common Failure Modes

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| SET NOT NULL times out | Full-table scan or long lock wait | Verify validated CHECK, long transactions, and locks |
| Backfill does not reach 0 NULLs | Old writers still inserting NULLs or missed batches | Inspect all producers and checkpoints |
| FK validation fails | Orphan rows exist | Locate violating keys and repair data per business rules |
| ADD FK blocked | Lock/dependency or incompatible DDL | Check DBMS lock modes and transaction state |
| CREATE INDEX CONCURRENTLY fails | Duplicates, deadlocks, cancellation, or resource exhaustion | Check catalog, invalid indexes, and logs |
| Index exists but queries ignore it | Definition/column order/predicate mismatch or optimizer choice | Check query plans and statistics |
| Retry reports index already exists | Prior attempt left an invalid or valid index | Inspect catalog before re-running |
| Replication lag spikes | Backfill or index build generating heavy load/logs | Reduce batch size/concurrency, pause at threshold |
| App errors after adding NOT NULL | Old writers omit value | Check rollout and all producers |
| DDL holds locks too long | Long transactions or DDL scan/rewrite | Identify blockers, timeouts, and online strategy |
| Liquibase reports failure yet DDL exists | Non-transactional/partial execution | Inspect catalog before retry; never delete history blindly |
| Rollback loses new data | Rollback dropped column or overly broad DML reversal | Halt rollback, evaluate forward-fix/restore |

## 17. Practice Exercise: Adding NOT NULL, FK, and Index on Orders

**Goal:** configure a safe migration for a large table in a PostgreSQL lab. Run this exercise only on a reproducible test database with synthetic data; never run on production.

### Step 1. Create Lab Data

Create customers and orders tables with enough rows to observe execution times. Intentionally seed some NULL and orphan rows in a separate test run to verify validation halts properly.

~~~sql
CREATE TABLE app.customers (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE app.orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT,
    delivery_status VARCHAR(24)
);
~~~

Never use real personal data. Record initial row counts, NULL rates, and orphan counts.

### Step 2. Create Foreign Key Index

Run CREATE INDEX CONCURRENTLY on orders.customer_id using a changeset with runInTransaction: false. Observe progress and index status. Confirm exact definition and indisvalid equals true.

### Step 3. Protect New Writes and Repair Old Data

Add CHECK NOT VALID for delivery_status. Backfill NULL rows in batches following approved business rules. Verify remaining NULL count equals 0.

### Step 4. Validate and Enforce NOT NULL

Run VALIDATE CONSTRAINT, then ALTER COLUMN ... SET NOT NULL. Confirm the column shows NOT NULL in the catalog. Drop the temporary CHECK constraint if required by design.

### Step 5. Add Unvalidated FK

Check for orphan rows. Once new writers are guaranteed not to create orphans, add FK NOT VALID, then run VALIDATE CONSTRAINT. If validation fails, preserve evidence and fix data before retrying.

### Step 6. Check Post-Conditions

- Zero delivery_status NULLs remain.
- Zero orders.customer_id values reference nonexistent customers.
- FK is validated.
- Index is valid with accurate columns and order.
- Query plans can use the index for representative queries.
- Application inserts/updates succeed.
- Replication lag and latency remain within lab thresholds.
- DATABASECHANGELOG accurately records changesets.

### Step 7. Test Failures and Recovery

In a reproducible lab database, simulate cancelling an index build or letting validation fail due to orphans. Inspect physical state after failure. Never assume Liquibase rolled back everything. Practice dropping invalid indexes, repairing data, and safely re-running each step.

## 18. Pre-Production Enforcement Checklist

- [ ] Table sizes, write rates, and long transactions are known.
- [ ] DBMS/version and online/concurrent capabilities for exact operations are verified.
- [ ] Existing NULLs, duplicates, orphans, and data types have been profiled.
- [ ] All writers are compatible or new writes are guarded.
- [ ] Backfill is batched, idempotent, checkpointed, and supports pause/resume.
- [ ] Backfill values follow approved business rules.
- [ ] Existing indexes reviewed to avoid redundant builds.
- [ ] Index build plan accounts for disk space, I/O, locks, and retries.
- [ ] FKs have valid parent keys and child indexes suited to the workload.
- [ ] NOT NULL/FKs are validated prior to enforcement/completion.
- [ ] New changesets used; deployed history remains untouched.
- [ ] runInTransaction: false used only when necessary with small changesets.
- [ ] Appropriate preconditions and post-conditions exist.
- [ ] SQL preview reviewed on the target DBMS.
- [ ] Timeouts, stop thresholds, and lock/replication monitors are active.
- [ ] Both fresh-install and upgrade-path tests pass.
- [ ] Data rollback evaluated realistically; forward-fix/backups ready if needed.
- [ ] CI/CD archives artifacts, exit codes, and per-phase outcomes.
- [ ] Old/new applications remain compatible throughout the rollout window.
- [ ] Schema, data, index, latency, and replication post-checks pass prior to contract.

## 19. Conclusion

Adding NOT NULL constraints, foreign keys, and indexes on large tables must be treated as **a multi-phase deployment workflow**, not a single DDL statement. Gather baseline metrics, define invariants, protect new writes, backfill in batches, validate existing data, and only then enforce constraints. Build indexes using DBMS-appropriate online/concurrent mechanisms while monitoring locks, I/O, and replication throughout.

Liquibase versions each step and tracks history, but it does not automatically make DDL lock-free, lossless, or reversible. Use small changesets, NOT VALID/VALIDATE CONSTRAINT where supported by the DBMS, runInTransaction: false carefully for concurrent operations, and catalog plus application post-checks. Combining compatible rollouts, checkpointed CI/CD pipelines, and forward-fix plans keeps constraint enforcement on large tables safe and controlled.
