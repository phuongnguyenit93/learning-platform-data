# Designing Changesets to Minimize Lock Duration and Blast Radius

## 1. Why Does a Valid Migration Still Cause Outages?

A Liquibase changeset can be syntactically valid, pass <code>validate</code>, and succeed on a test database, yet still cause a production outage. Examples include adding a constraint to a table with tens of millions of rows, updating all rows in a single transaction, or building an index in a write-blocking mode. Even if the schema ends up valid, applications can hit timeouts, connection pool queues, blocked queries, or prolonged replication lag.

**Designing changesets to minimize lock duration and blast radius** is not just about making SQL "run fast." The goal is controlling **lock wait time, lock hold duration, affected row/object counts, impacted applications, safe stopping points, and recoverability on failure**.

This lesson belongs to the **Transactions and Locking** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module aims to manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In that context, a well-designed changeset has **clear scope, predictable locking behavior, DBMS-appropriate execution mechanics, and post-run verification evidence**, rather than being merely a bundle of DDL/DML.

After this lesson, readers will be able to:

1. Distinguish Liquibase's coordination lock from DBMS locks placed on tables, rows, or metadata.
2. Identify changes prone to holding locks long, such as table scans, large backfills, and index builds.
3. Split a large change into safe changesets and deployment phases.
4. Apply *expand–migrate–contract*, batched backfills, and online DDL where supported by the DBMS.
5. Plan transactions, lock timeouts, operational observability, retries, and rollbacks according to blast radius.

## 2. Two Kinds of Locks to Distinguish

### 2.1. Liquibase's Migration Coordination Lock

Liquibase uses the <code>DATABASECHANGELOGLOCK</code> table to coordinate changelog execution, preventing multiple Liquibase processes from concurrently updating history/schema across tool-managed runs. One process waits if another holds the coordination lock.

This lock **is not equivalent to DBMS business-table locks**. Once Liquibase acquires the coordination lock, the SQL inside must still contend for locks managed by PostgreSQL, MySQL, SQL Server, Oracle, or another DBMS.

For example, a single Liquibase job may cleanly hold the lock in <code>DATABASECHANGELOGLOCK</code> while its <code>ALTER TABLE orders</code> statement still waits on an application transaction accessing the <code>orders</code> table.

### 2.2. DBMS Locks and Concurrency Mechanisms

Different DBMSs have different lock types and concurrency rules. Common examples:

| Phenomenon | Origin | Possible Impact |
|---|---|---|
| Row-level lock | Transaction updating active rows | Other writers wait on the same rows, raising latency |
| Table/relation lock | DDL or certain maintenance operations | Can block reads, writes, or other DDL depending on lock mode |
| Metadata lock | DBMS protects object definitions across queries/DDL | DDL waits on older queries; new requests can queue up |
| Deadlock | Transactions wait on locks in a cycle | DBMS picks a victim transaction and returns an error |
| Lock wait timeout | Unable to acquire lock within configured limit | Changeset or statement fails, requiring live state handling |
| Replication lag | Heavy DDL/DML loads the replication stream | Replicas lag behind, affecting read traffic and failover readiness |

Never assign one universal locking rule across all DBMSs. Even within the same DBMS, DDL variant, version, table type, and online/concurrent options change lock modes or hold durations.

**Crucial lesson:** "a migration with only one SQL statement" does not mean "a small blast radius." A single <code>ALTER TABLE</code> may scan, copy, or lock a huge table; conversely, a change split into controlled changesets can keep applications serving most of the time.

## 3. Assessing Risk Before Designing a Changeset

Before choosing <code>addColumn</code>, <code>addNotNullConstraint</code>, or <code>sql</code>, examine the target table's data and usage patterns.

| Assessment Question | Evidence to Collect |
|---|---|
| How big is the table? | Row count, data/index size, growth rate |
| Which flows access the table? | Read/write APIs, batches, background jobs, ETL, integration services |
| Are there long transactions? | Old queries/transactions, lock-holding sessions, peak traffic hours |
| Does the DDL scan/rewrite the table? | DBMS/version docs, execution plans, testing on representative data |
| Can it split into backward-compatible phases? | App ability to read old and new schemas, dual-read/dual-write |
| Does existing data violate the new rule? | Queries counting NULLs, orphan records, duplicates, out-of-range values |
| Do constraints or indexes already exist partially? | Live metadata/catalog, including validity status |
| What is the mid-flight failure risk? | DBMS DDL rollback support, per-step state, backup/forward fix |
| Are older app versions still running? | Rolling/canary deployment strategy, old instance lifetime |

Set **measurable** operational targets for the deployment. Illustrative examples, not universal thresholds: tolerate only a few seconds of lock wait, keep API p99 latency within approved SLOs, and keep replication lag below system monitoring thresholds. Exact thresholds must be set by operations per service and DBMS rather than copying learning examples into production.

### 3.1. Three Easily Confused Measurements

- **SQL execution time:** total time until the statement finishes.
- **Lock wait time:** time the statement spends waiting to be granted required locks.
- **Lock hold time:** time a transaction or statement holds locks and can block others.

A DDL statement that runs fast after acquiring its lock can still wait long and cause queuing. Conversely, a concurrent index build may run for many minutes while limiting write blocking compared to regular creation. Track all three metrics alongside application impact.

## 4. Designing Changeset Boundaries Around "One Responsibility, One Verifiable State"

### 4.1. Avoid Packing Unrelated Steps into One Changeset

Anti-pattern example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-all-in-one
      author: db-team
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status_code
                  type: varchar(24)
        - sql:
            sql: |
              UPDATE orders SET status_code = 'NEW'
              WHERE status_code IS NULL;
        - addNotNullConstraint:
            tableName: orders
            columnName: status_code
            columnDataType: varchar(24)
        - createIndex:
            tableName: orders
            indexName: idx_orders_status_code
            columns:
              - column:
                  name: status_code
~~~

If the <code>orders</code> table has many rows, the <code>UPDATE</code> can hold a long transaction and generate massive WAL/redo/binlog, adding load and holding locks. Adding NOT NULL may validate the entire table; index creation can also block or generate heavy load. Bundling everything makes it hard to tell which step causes impact, hard to stop safely, and hard to recover when one step fails.

On PostgreSQL and engines with transactional DDL, a long transaction can also extend lock hold times until the transaction ends. On MySQL or Oracle, implicit commit rules mean bundling changes does not deliver the expected atomicity anyway. Design handling around the specific DBMS.

### 4.2. Split by Verifiable Outcomes

Organize into stages:

1. **Expand:** add backward-compatible new structures, typically nullable without strict constraints yet.
2. **Transition application:** new version knows how to write/read the new structure; old instances continue operating during transition.
3. **Backfill:** convert existing data in small batches while monitoring load.
4. **Validate:** verify rows are completely and accurately converted.
5. **Enforce:** add NOT NULL, CHECK, FOREIGN KEY, or indexes using lock-minimizing techniques.
6. **Contract:** drop old structures only after every running application version stops depending on them.

Not every step must be strictly one SQL statement. The core idea is that **each changeset performs one meaningful change with verifiable state and its own remediation strategy**. Long-running backfills needing throttling may belong in a dedicated job rather than one long Liquibase transaction.

### 4.3. Why "More Changesets Is Always Better" Is Also Wrong

Splitting is not an end in itself. Too many tiny changesets can lengthen total deployment time, increase lock acquisition cycles, add failure points, and complicate dependencies. Splitting pays off when each piece genuinely shrinks lock scope, allows state verification, or creates a safe stopping point.

Design boundaries around **risk and observability**: quick metadata edits, long backfills, data validation, and constraint enforcement have distinct operational profiles.

## 5. Expand–Migrate–Contract Strategy for Live Tables

Suppose an order-management app wants to migrate legacy text statuses in <code>orders.legacy_state</code> to <code>orders.status_code</code>, with final requirements that the new column be non-null and indexed for queries.

### Phase 1: Expand — Add a Backward-Compatible Column

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-add-orders-status-code
      author: db-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: orders
        - not:
            - columnExists:
                tableName: orders
                columnName: status_code
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status_code
                  type: varchar(24)
      rollback:
        - dropColumn:
            tableName: orders
            columnName: status_code
~~~

This is an **illustrative changeset**; in production you must weigh data-loss risk if rolling back with <code>dropColumn</code> after the application has already written data into the new column.

Adding a nullable column without complex default expressions is usually a lower-impact expansion step than combining column add, backfill, and constraint in one command. Still, **never assume it is metadata-only on every DBMS/version**. Certain ALTER TABLE variants can trigger table rewrites or strong locks; inspect the exact DDL Liquibase generates.

### Phase 2: Transition the Application

The new application can be updated to:

- Write <code>status_code</code> for new records.
- Read from <code>status_code</code> with a controlled fallback policy for rows not yet backfilled.
- Avoid dropping or stopping updates to <code>legacy_state</code> while old instances still read/write it.
- Monitor whether new records still appear with <code>status_code IS NULL</code>.

Explicitly define when to enable *dual-write* and how to handle partial failures; never assume writes across separate services are atomic.

### Phase 3: Batched Backfill

Convert legacy values into the new column in transactions bounded by size and duration. Use an application job or dedicated data-migration tool (see section 6).

### Phase 4: Verify Data

~~~sql
SELECT COUNT(*) AS not_migrated
FROM orders
WHERE status_code IS NULL;
~~~

A count of 0 only proves state at check time; confirm writers have switched to the new column and are no longer inserting NULLs.

### Phase 5: Enforce

Once data and applications are ready, apply NOT NULL or equivalent constraints using DBMS-supported methods. On large tables, carefully review how the database validates constraints, lock modes, and whether validation can be staged.

### Phase 6: Contract

Only after all queries, APIs, reports, background jobs, and old application versions stop depending on <code>legacy_state</code>, create a dedicated changeset to drop the old column. <code>DROP COLUMN</code> can cause data loss and carries DBMS-specific locking behavior.

**Benefit:** instead of concentrating all risk into one long lock window, the system gains multiple checkpoints and controlled stopping points while minimizing downtime.

## 6. Large Backfills: Keeping Transactions Short and Resumable

Backfilling an entire table in one <code>UPDATE</code> often creates severe load:

~~~sql
-- Anti-pattern on a huge live table:
UPDATE orders
SET status_code = 'NEW'
WHERE status_code IS NULL;
~~~

Even if the query uses an index, it can still modify huge numbers of rows in a single transaction, generate heavy logs, hold row locks, and trigger replication lag. To reduce blast radius, use **batching/throttling** where the problem and DBMS permit.

### 6.1. Batch Design Rules

- Pick a stable pagination key such as ID and a deterministic traversal direction.
- Bound row count or duration per batch; commit after each batch.
- Maintain checkpoints to resume if the job is interrupted.
- Write update conditions so re-runs do not corrupt already-completed rows.
- Track modified row counts, p95/p99 latency, replication lag, lock waits, and throughput.
- Automatically throttle or pause when metrics exceed operational thresholds.
- Never run multiple concurrent workers over overlapping rows without safe partitioning.

Optimal batch size depends on DBMS, row width, indexes, TPS, and log/replication limits. A batch of 1,000 rows is merely an example, not a fixed recommendation for every system.

### 6.2. PostgreSQL Example: Updating One Batch

This SQL **illustrates a looping backfill job with per-batch transactions**, not a Liquibase changeset looping forever automatically:

~~~sql
WITH batch AS (
    SELECT id
    FROM orders
    WHERE status_code IS NULL
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
SET status_code = 'NEW'
FROM batch
WHERE o.id = batch.id
RETURNING o.id;
~~~

The job executes the statement in small transactions, commits, and evaluates metrics before running the next batch. <code>SKIP LOCKED</code> avoids waiting on rows locked by other workers, yet **does not guarantee fairness or that every row gets processed in a single pass**: you must re-scan/check skipped rows until the termination condition holds.

The example uses <code>'NEW'</code> purely for technical illustration. In real business logic, <code>status_code</code> must come from an evidence-based mapping from source data. Never force all rows to one dummy status just to finish a backfill faster.

When backfilling multiple columns or complex calculations, verify transactional consistency or versioning so you do not read source data at one point and overwrite after source data changed.

### 6.3. Should Batching Live Inside a Liquibase Changeset?

Do not write a changeset containing a loop updating millions of rows just so "everything lives in the changelog." Liquibase manages changesets and deployment history; it is not designed as a long-running data-job orchestrator with fine-grained throttling, checkpoints, and pause/resume controls.

Options include:

1. **Small, bounded changeset:** suitable when data volume is low and cost can be predicted upfront.
2. **Dedicated backfill job:** suitable when data is large and needs throttling, checkpoints, progress tracking, and retries.
3. **Hybrid workflow:** Liquibase expands schema, a job migrates data, Liquibase validates/enforces, and then contracts schema.

In the hybrid approach, the job should record artifact/version, completion criteria, and reconciliation outputs so the pipeline does not enforce constraints prematurely. Never mark an enforce changeset done while the backfill is still running.

## 7. Building Indexes with Low Blocking

Building an index on a large table can consume heavy resources even though the SQL is short. Build time, lock modes, and concurrent write support depend on the DBMS and syntax.

### 7.1. PostgreSQL: CREATE INDEX CONCURRENTLY

PostgreSQL supports <code>CREATE INDEX CONCURRENTLY</code> to reduce blocking of normal writes while building an index. However, this command **cannot run inside a transaction block**.

Liquibase YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-create-orders-status-index-pg
      author: db-team
      dbms: postgresql
      runInTransaction: false
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: status_code
        - not:
            - indexExists:
                tableName: orders
                indexName: idx_orders_status_code
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE INDEX CONCURRENTLY idx_orders_status_code
              ON orders (status_code);
      rollback:
        - sql:
            splitStatements: false
            sql: |
              DROP INDEX CONCURRENTLY IF EXISTS idx_orders_status_code;
~~~

**Why isolate into its own changeset?**

- <code>runInTransaction: false</code> affects atomicity. Never mix multiple independent operations in this changeset.
- Concurrent builds can run long and consume CPU/I/O even while reducing write blocking.
- If interrupted, PostgreSQL may leave the index in an **invalid** state, requiring catalog inspection rather than relying solely on the <code>indexExists</code> precondition.
- <code>DROP INDEX CONCURRENTLY</code> in rollback also has transaction restrictions; test with your exact Liquibase and PostgreSQL versions.

Query to check index status in PostgreSQL:

~~~sql
SELECT
    ns.nspname AS schema_name,
    tbl.relname AS table_name,
    idx.relname AS index_name,
    i.indisvalid,
    i.indisready
FROM pg_index i
JOIN pg_class idx ON idx.oid = i.indexrelid
JOIN pg_class tbl ON tbl.oid = i.indrelid
JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
WHERE ns.nspname = 'public'
  AND tbl.relname = 'orders'
  AND idx.relname = 'idx_orders_status_code';
~~~

The <code>public</code> schema is merely an assumption in the example; substitute your actual schema. An index with the right name yet <code>indisvalid = false</code> does not satisfy requirements.

### 7.2. MySQL and Online DDL Options

Some MySQL/InnoDB versions support DDL options such as <code>ALGORITHM=INPLACE</code> and <code>LOCK=NONE</code> for eligible operations:

~~~sql
ALTER TABLE orders
ADD INDEX idx_orders_status_code (status_code),
ALGORITHM=INPLACE, LOCK=NONE;
~~~

Support depends on version, storage engine, index type, and table state. Do not assume <code>LOCK=NONE</code> removes **all** metadata locks or eliminates the need for testing. If the option is unsupported, use another plan; never casually drop the online option and run a heavily blocking ALTER TABLE.

MySQL has implicit-commit DDL behavior; Liquibase transactions do not automatically make every DDL rollback-capable via transactions. Test SQL on the exact engine/version and measure actual blocking time.

### 7.3. Choose Techniques by DBMS, Not Just Liquibase

| DBMS | Capabilities to Evaluate | Caution Points |
|---|---|---|
| PostgreSQL | Concurrent index, NOT VALID/VALIDATE constraint, version and lock modes | Concurrent index forbids transaction blocks; can leave invalid indexes |
| MySQL/InnoDB | Instant/in-place/copy algorithms and ALTER TABLE LOCK levels | Support varies by version and operation; metadata locks still matter |
| SQL Server | Online index operations, configuration, and edition/version | Never assume every index type/edition supports online builds |
| Oracle | Online index/DDL options and lock behavior by version | DDL and implicit commits have distinct rules |

Do not pack engine-specific SQL into a generic changeset targeting all DBMSs. Use generic change types when sufficient, or branch by <code>dbms</code> and test each branch.

## 8. Adding Constraints on Large Tables: Staged Data Validation

Applying <code>NOT NULL</code>, <code>CHECK</code>, or FKs on populated tables generally requires checking existing rows. Scanning and locking can be substantial depending on the DBMS.

### 8.1. Distinguishing "Declared" from "Validated"

Some DBMSs allow creating a constraint to guard new data first, then validating existing data in a separate stage. For instance, PostgreSQL supports <code>NOT VALID</code> on constraints such as CHECK and FOREIGN KEY.

~~~sql
-- PostgreSQL: stage 1, create CHECK without scanning all existing data.
ALTER TABLE orders
ADD CONSTRAINT ck_orders_status_nonempty
CHECK (status_code IS NOT NULL)
NOT VALID;

-- PostgreSQL: stage 2, validate historical data.
ALTER TABLE orders
VALIDATE CONSTRAINT ck_orders_status_nonempty;
~~~

After creating a <code>NOT VALID</code> CHECK on PostgreSQL, historical rows are not yet proven valid; new data writes are checked against the constraint rule. Once <code>VALIDATE CONSTRAINT</code> succeeds, the DBMS confirms rows within scope are valid.

Splitting the two steps lets you schedule validation independently from when new-write enforcement begins, though it can still take locks and consume I/O. Check lock modes, concurrency behavior, and cost on your actual DBMS version.

### 8.2. Moving to Final NOT NULL

If the goal is a strictly non-nullable <code>status_code</code> column, creating an equivalent CHECK does not necessarily produce the same metadata as a native NOT NULL constraint. A separate step may be needed:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 030-enforce-orders-status-code-not-null
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: status_code
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM orders
              WHERE status_code IS NULL
      changes:
        - addNotNullConstraint:
            tableName: orders
            columnName: status_code
            columnDataType: varchar(24)
~~~

On large tables, both the conditional <code>COUNT(*)</code> and the enforce step can take time. Certain PostgreSQL versions can optimize NOT NULL validation when a matching validated CHECK already exists, yet DDL and locks still require review; **never assume this optimization applies across all versions or DBMSs**.

If enforcing across multiple changesets, track every step's status in your operational plan: "CHECK declared," "old data validated," and "NOT NULL applied" are three separate milestones.

### 8.3. Foreign Keys

Adding an FK on a large child table may require checking old rows while impacting writes on both parent and child tables. Before creating an FK:

1. Verify the referenced key has a valid PRIMARY KEY/UNIQUE constraint.
2. Detect orphan records and clean data via business procedures.
3. Check whether an index on the child column is needed to reduce parent lookup/delete overhead; DBMS requirements and behaviors vary.
4. If using unvalidated creation followed by delayed validation, assign clear ownership and deadlines for the validation phase.

Never declare deployment complete if you only added an unvalidated FK while reporting "all historical data is clean."

## 9. Short Transactions, Lock Timeouts, and Safe Failures

A good lock-minimizing change optimizes not only the happy path, but also **bounds how long it gets stuck** when a lock cannot be acquired.

### 9.1. Transaction Parameters in Liquibase

Liquibase provides the changeset-level <code>runInTransaction</code> attribute. Where supported by the DBMS and change type, the normal default is running the changeset inside a transaction.

- **<code>runInTransaction: true</code>:** suitable for keeping small changes consistent when the DBMS supports transactions for that SQL.
- **<code>runInTransaction: false</code>:** required for certain SQL disallowed in transactions; increases the chance of partial results if multiple statements exist.

**Never set <code>runInTransaction: false</code> mechanically to "reduce locks."** Disabling transactions in Liquibase does not make DDL take weaker locks, and makes failure recovery harder. Check exact SQL types, DBMS transaction rules, and Liquibase history logging.

### 9.2. Distinguishing Lock Timeout from Statement Timeout

- **Lock timeout:** limits how long a statement waits to acquire locks.
- **Statement timeout:** limits total allowed SQL runtime, typically including wait time in systems that support it.

Example PostgreSQL settings in a controlled administrative session:

~~~sql
SET lock_timeout = '5s';
SET statement_timeout = '10min';
~~~

Both values are illustrative examples, **not production recommendations**. They must align with SLOs and migration types. Note that <code>SET</code> settings are session-scoped; manage connection lifecycle and reset settings afterward, especially with pools or runners reusing connections.

For an explicit PostgreSQL transaction, <code>SET LOCAL</code> is transaction-scoped. Do not use <code>SET LOCAL</code> expecting it to persist for SQL executed outside a transaction in a <code>runInTransaction: false</code> changeset. Verify actual commands and setting scope on the exact connection Liquibase uses.

On other DBMSs, parameter names and configuration methods differ. Never copy PostgreSQL settings verbatim to MySQL or SQL Server.

### 9.3. Controlled Fail-Fast Strategy

If an ALTER TABLE cannot acquire its lock within the approved threshold, **abort and reschedule a retry** rather than waiting indefinitely and stacking up incoming requests.

Procedure on timeout:

1. Record SQL, timestamp, lock-wait state, and involved sessions.
2. Check whether the DBMS applied any part of the operation.
3. Reconcile <code>DATABASECHANGELOG</code> history and object metadata.
4. Retry only after verifying state, blocking cause, and deployment approval.
5. Never release Liquibase locks, kill sessions, or hand-edit history without confirming active processes.

Post-timeout transaction and DDL behavior depends on the DBMS; do not assume every error rolls back completely.

## 10. Limiting Blast Radius by Schema, Tenant, and Feature

A migration touching few rows does not necessarily impact few users. For instance, altering a column type on a shared customers table affects every tenant; adding a constraint on one secondary schema may impact only one group.

Ways to bound scope:

- **By schema/tenant:** specify target schemas explicitly; avoid schema-less SQL when a database hosts multiple schemas.
- **By feature:** use feature flags or staged rollouts so apps support both old and new schemas.
- **By data slice:** backfill by ID range, creation date, or shard; avoid full-table update transactions.
- **By dependency:** update parent tables, child tables, views, and stored procedures in compatible order.
- **By region/cluster:** deploy via an architecture-aligned rollout plan; never push a supposedly "global" changeset across independent primaries without coordination.

### 10.1. Multi-Tenant: Verify Target Schema Before Running

With Liquibase, changelog parameters like <code>${tenant.schema}</code> help reuse migration structures. Still, parameter sources, default schemas, where <code>DATABASECHANGELOG</code> lives, and connection URLs remain separate concerns.

When tenants have independent schemas, decide explicitly:

- One migration history per tenant/schema, or centralized history fitting your architecture?
- Run sequentially or allow parallel tenants? How many workers can the DBMS handle safely?
- Can the job stop mid-tenant-list and resume from unfinished tenants?
- Is there proof that preconditions inspect the exact schema about to be modified?

Cap concurrency and monitor locks/CPU/I/O across the whole database; many "small" migrations running in parallel can still saturate a shared server.

## 11. Preconditions and Checksums Do Not Replace Lock Monitoring

Preconditions verify conditions like "column does not exist" or "NULL count is 0." However:

- Passing at check time does not stop concurrent writers from altering state immediately afterward.
- A <code>sqlCheck</code> counting rows on a huge table can itself add load.
- <code>validate</code> checks changelog structure within Liquibase's scope; it does not simulate locks/load.
- <code>status</code> compares changeset history; it does not predict lock wait times.
- <code>update-sql</code> aids SQL review but does not reflect runtime conditions or long transactions.
- Checksums verify consistency of deployed changelog definitions, **not that the database avoided long locks or that data stays compatible**.

Example precondition halting NOT NULL enforcement if NULL rows remain, using <code>HALT</code>:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - tableExists:
      tableName: orders
  - columnExists:
      tableName: orders
      columnName: status_code
  - sqlCheck:
      expectedResult: "0"
      sql: SELECT COUNT(*) FROM orders WHERE status_code IS NULL
~~~

This is an illustrative YAML snippet to place inside a changeset. It halts if data is unready; it does not measure lock wait/hold times when applying DDL. If data updates continuously, coordinate with applications so invalid values are not written between check and enforce.

**Never use <code>MARK_RAN</code> just to bypass failed data conditions.** Doing so can record the migration as processed while the live schema has not reached the desired state.

## 12. Runtime Observability: Watch Both the Database and the Application

A migration can raise service latency even when SQL runtime stays within estimates. A dashboard measuring only Liquibase update duration is insufficient.

| Observation Layer | Metrics / Signals to Track |
|---|---|
| Liquibase | Active changeset, start/end timestamps, errors, history state, and coordination lock |
| Database | Blocking sessions, lock waits, active transactions, deadlocks, CPU/I/O, log generation |
| Data migration | Batch throughput, remaining rows, retries, invalid/errored rows |
| Replication | Replica lag, log backlog, sync status |
| Connection pool | Active connections, checkout queue depth, timeouts |
| Application | p95/p99 latency, HTTP errors, timeouts, critical write APIs |
| Business | Successful transactions, order creation errors, customer update failures, background job lag |

### 12.1. PostgreSQL Observation Example

A **read-only** query to view lock-waiting sessions:

~~~sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND wait_event_type = 'Lock'
ORDER BY query_start;
~~~

To locate blockers, PostgreSQL also provides <code>pg_blocking_pids(pid)</code>; visibility into full SQL/sessions may be restricted by role. This query does not reveal every wait cause or exact lock level by itself: correlate with catalogs, logs, and DBA monitoring tools.

Never automatically kill a long-running session solely because it appears in the output. A transaction serving critical business traffic may require coordination and approval before intervention.

### 12.2. Stop / Continue Rules

Define stop thresholds and authorized decision-makers upfront, for example:

- API p99 latency or error rate exceeds SLO for a defined observation window.
- Replication lag exceeds approved read/recovery limits.
- Migration waits for a lock beyond the configured budget.
- Batch throughput collapses while CPU/I/O/lock waits spike.
- Invalid data is detected or backfill totals fail reconciliation.

After stopping, verify schema and data state before resuming. Changesets recorded in <code>DATABASECHANGELOG</code>, invalid indexes, or partial non-transactional changes are critical evidence for the next decision.

## 13. Rollback, Forward Fix, and Mid-Way Stop Capability

A blast-radius-reducing design must answer: **If we stop after any stage, can the application keep running?**

| Stage | State If Stopped | Handling Path |
|---|---|---|
| After adding nullable column | Schema expanded; old app still uses old column | Leave as-is, fix issue; no immediate drop needed |
| Mid-backfill | Partial data converted, remainder untouched | Idempotent job resumes by batch; app reads with transition fallback |
| After failed concurrent index | Invalid index may exist | Inspect catalog; controlled drop/recreate |
| After creating CHECK NOT VALID | New writes checked; old rows unvalidated | Continue cleanup and VALIDATE; clearly report intermediate state |
| After enforcing NOT NULL | Data and apps must satisfy new rule | Avoid rolling back to old app that writes NULLs; app rollback must stay compatible |
| After dropping old column | Data may be gone; backward compatibility broken | Run only after zero dependencies remain; needs backup/forward fix on error |

### 13.1. Liquibase Rollback Does Not Undo Everything

For schema changes, Liquibase can execute defined or tool-supported rollback operations. However:

- Dropping a constraint does not restore deleted or modified data.
- Dropping an index does not reverse effects that occurred while the index existed.
- Dropping a column can destroy data; rolling back via addColumn does not bring back old values.
- Implicit-commit DDL or <code>runInTransaction: false</code> can leave partial effects after an incident.
- Rolling back an application to an older version may be incompatible with an already-contracted schema.

**Forward fix** is often preferable when legacy data cannot be accurately restored. If a migration is destructive to data, maintain tested backup/restore or corrective transformation plans.

### 13.2. Do Not Edit Already-Executed Changesets to Reduce Locks

When you discover an old changeset caused long locks, do not edit its SQL or change <code>runInTransaction</code> on an already-deployed changeset expecting every environment to sync cleanly. That creates checksum mismatches or inconsistent history. For new changes, create new changesets or a verified refactor plan; for databases that already ran it, inspect state before planning.

## 14. Integrating with Spring Boot and CI/CD

### 14.1. Choosing Where Migrations Run

Spring Boot can automatically run Liquibase on application startup when enabled. That is convenient for small systems, yet long DDL or lock waits can prevent new instances from becoming ready, disrupting rolling deployments.

A common pattern for risky migrations is running a **dedicated Liquibase job in CI/CD** with dedicated observability and approvals, and rolling out the application afterward. When choosing this model, ensure production instances do not concurrently auto-run another migration (e.g., setting <code>spring.liquibase.enabled=false</code> in effective runtime app config).

No single strategy fits every organization: what matters is **one clearly identified coordinator, immutable artifacts, and explicit stop/resume plans**.

### 14.2. Recommended Pipeline

~~~text
Lock release + verify DBMS/schema
            |
            v
Check connectivity, privileges, long transactions, table size
            |
            v
Validate changelog + status + SQL preview
            |
            v
Assess lock/online DDL + test on representative data
            |
            v
Approval and operational window
            |
            v
Expand changeset
            |
            v
Compatible app + batched backfill + monitoring
            |
            v
Validate data + enforce constraints + verify indexes
            |
            v
Verify catalog/DATABASECHANGELOG/app metrics
            |
            v
Contract in a later release once old dependencies are gone
~~~

Useful CLI commands for pre-checks:

~~~bash
liquibase --version
liquibase --defaults-file=./config/liquibase-staging.properties validate
liquibase --defaults-file=./config/liquibase-staging.properties status --verbose
liquibase --defaults-file=./config/liquibase-staging.properties update-sql
~~~

Syntax may vary by Liquibase version; in some versions, the SQL preview command is written as <code>updateSQL</code>. Whichever command is supported, run it with **the exact artifact, DBMS, schema, contexts/labels, and parameters** used for review.

Preview commands do not reveal full lock modes, affected row counts, or production transaction rollback behavior. Independent testing and live observability remain necessary.

### 14.3. Preventing "Two Releases Touching the Same Table Concurrently"

The <code>DATABASECHANGELOGLOCK</code> table coordinates Liquibase processes, yet does not stop applications, cronjobs, or external DBA tools from running DML/DDL. Pipelines should define migration windows and rules forbidding uncoordinated schema jobs on the same objects.

When multiple services share one database, manage dependencies: a changeset altering keys/columns of a shared table can impact multiple services. Rollout and rollback schedules must account for all consumers.

## 15. Hands-On Scenario: Redesigning a Long-Locking Migration

### 15.1. Problem Statement

An <code>orders</code> system has continuous write traffic, millions of orders, and rolling-update application deployments. Final requirements:

- Non-nullable <code>status_code</code> column.
- Historical data migrated to standard status codes.
- Index supporting status-based query filters.
- Eventually drop the <code>legacy_state</code> column.

An "all-in-one transaction" plan risks blocking the application and makes rollback hard.

### 15.2. Phased Plan

| Step | Verifiable Output | Expected Blast Radius | Gate to Proceed |
|---|---|---|---|
| 1. Add nullable column | New column present; old app still runs | One structural change | DDL reviewed; deployable within lock budget |
| 2. Deploy dual-column app | New requests write valid status_code | New app, preserving old compatibility | No spike in read/write errors |
| 3. Batch backfill | NULL count decreases batch by batch | Small throttled transactions | Checkpoints, metrics, retries working |
| 4. Validate data | NULL = 0; mapping meets rules | Read/reconciliation queries | New writers create zero NULLs |
| 5. Create index online/concurrent | Index valid and active | Engine-specific DDL | Catalog valid; latency/lag within bounds |
| 6. Enforce NOT NULL | Final constraint active | May require scan/locks | Preconditions pass; DBMS supports plan |
| 7. Contract | Old column removed | Breaks compatibility if old code remains | Zero instances/jobs depend on legacy_state |

### 15.3. Scenarios You Must Test

1. Table already has <code>status_code</code> while backfill is incomplete: enforce pipeline must halt.
2. Batch interrupted mid-way: re-running does not corrupt already-completed data.
3. Application transaction holds a long lock: DDL obeys lock timeout and aborts instead of waiting indefinitely.
4. Concurrent PostgreSQL index fails: detect invalid index and follow cleanup procedure.
5. Old application instance still running: contract phase is blocked from starting.
6. Replication lag or API p99 breaches threshold: job throttles/pauses rather than blindly waiting for the changeset to finish.

These tests verify operational safety—something "migration ran cleanly on an empty database" cannot prove.

## 16. Common Design Mistakes

| Mistake | Potential Consequence | Remedy |
|---|---|---|
| Bundling DDL, full-table UPDATE, and index creation in one changeset | Long locks, huge logs, hard recovery on failure | Split expand/backfill/enforce/index into checkpointed steps |
| Assuming <code>runInTransaction: false</code> automatically reduces locks | Does not weaken lock modes and increases partial-result risk | Pick proper DDL technique and transactions per DBMS |
| Running regular <code>CREATE INDEX</code> on a huge table without load testing | Can block writes and breach SLAs | Evaluate online/concurrent index if engine supports it |
| Forgetting lock wait limits | DDL waits long while new requests pile up | Configure lock timeouts and deployment windows properly |
| Measuring only SQL duration without watching apps/replicas | Deployment "succeeds" while users time out | Monitor p99, errors, pools, replication lag |
| Backfilling everything in one transaction | Many rows locked, huge WAL/redo, slow rollback | Small batches, commits, throttling, checkpoints |
| Using SKIP LOCKED without re-scanning | Can miss previously locked rows | Reconcile until remaining rows satisfy completion rules |
| Adding NOT NULL while old app still writes NULLs | Old-version DML fails | Expand–migrate–contract and coordinate app rollouts |
| Creating NOT VALID constraint and reporting "data is clean" | Historical data may still violate rule | Run VALIDATE separately and verify catalog |
| Letting many tenants migrate concurrently without limits | Multiplies lock contention and aggregate I/O | Bound concurrency; monitor whole DB |
| Blindly rerunning after failed DDL | Hits existing or invalid objects | Inspect metadata + DATABASECHANGELOG before retrying |
| Editing deployed changesets to optimize them | Checksum/history drift across environments | Add new changesets and a verified refactor plan |
| Testing only on empty DB | Misses scans, locks, backfills, and data inconsistency | Test on representative data and realistic load |
| Choosing DROP COLUMN rollback after new data was written | Data loss | Use forward fix, backup, or dedicated recovery plan |

## 17. Pre-Run Review Checklist

- [ ] Identified target **DBMS and version** plus schema/catalog, not just changelog filename.
- [ ] Measured table size, row count, write flows, existing indexes, and long transactions.
- [ ] Determined whether DDL scans/rewrites the table, lock modes, and expected wait times.
- [ ] Single changeset does not bundle unrelated steps into a prolonged transaction.
- [ ] Safe stopping points exist between expand, backfill, validate, enforce, and contract.
- [ ] Large backfills have batching, commits, checkpoints, idempotency, throttling, and reconciliation.
- [ ] Online/concurrent DDL verified per DBMS/version without assuming cross-DBMS equivalence.
- [ ] <code>runInTransaction</code> changed only for technical reasons, paired with partial-result handling.
- [ ] Defined lock wait budgets, runtime limits, and stop rules when app/replicas are impacted.
- [ ] Preconditions verify tables/columns/data without being mistaken for transaction lock substitutes.
- [ ] SQL preview and rollback SQL reviewed; post-deployment metadata verification prepared.
- [ ] Already-executed changesets are not edited directly to avoid checksum drift.
- [ ] Spring Boot auto-run or CI/CD jobs clearly coordinated to avoid competing migration paths.
- [ ] Older application versions and related services stay compatible until the contract phase.
- [ ] Assigned owners, approvals, monitoring, and pause/retry/forward-fix or restore plans.

## 18. Summary

Reducing lock duration is not as simple as setting <code>runInTransaction: false</code> or splitting every SQL line into its own changeset. You must understand **how Liquibase coordinates migrations, how the DBMS acquires and holds locks, how long data changes take, and which applications still rely on the old schema**. Practical techniques include expand–migrate–contract phasing, batched backfills, engine-appropriate online/concurrent DDL, lock wait budgets, and monitoring migration impact on live applications.

A reliable sequence is: **inspect schema and workload → scope changesets → deploy compatible application versions → execute expand → migrate data with checkpoints → validate → apply constraints/indexes safely → verify catalog and history → contract once dependencies end**. Every step must have completion evidence and stop-handling instructions. This approach keeps Liquibase migrations auditable via changelogs, changesets, and checksums while minimizing prolonged locking and blast radius across Spring Boot and CI/CD environments.
