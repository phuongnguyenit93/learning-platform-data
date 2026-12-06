# Distinguishing Application Deployment from Schema Migration and Data Migration

> **Chapter:** Database Migrations  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practicing traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud.

An application release often involves multiple changes with different lifecycles: updating the binary/container image, altering database structure, and transforming existing data. These three changes are related, but they should not be treated as a single operation.

**Application deployment** rolls out a new code version to Pods/instances and shifts traffic to that version. **Schema migration** changes database structure such as tables, columns, indexes, constraints, or data types. **Data migration** transforms existing records to a new representation or rule set. A safe release must order them so that old and new application versions can operate concurrently during Rolling Update, Canary, or Blue-Green deployments.

If new code is deployed before the schema is ready, the application may fail when querying a column that does not yet exist. If a column is dropped before all old instances stop using it, a Rolling Update can cause a portion of requests to fail. If a large data backfill runs concurrently with high traffic without load limits, the migration can overload the database even when the application deployment is completely healthy.

After this lesson, learners will be able to:

- Distinguish between an application release, schema migration, and data migration.
- Design a deployment order compatible with multiple application versions running simultaneously.
- Apply the Expand–Migrate–Contract pattern for low-downtime schema changes.
- Run batched backfills with checkpoints, retries, and resume capability after failures.
- Manage locks, indexes, constraints, transactions, and database load during migrations.
- Choose migration timing appropriate for Rolling Update, Blue-Green, and Canary.
- Define application rollback, schema rollback, and data roll-forward.
- Verify data before ending the rollback window and removing old structures.

## 1. Three Types of Changes in a Release

### 1.1. Application Deployment

Application deployment changes the running code or artifact—for example, updating a container image from `orders-api:v1` to `orders-api:v2`. The pipeline may create new Pods, wait for readiness, update endpoints, and gradually scale down old Pods.

Characteristics:

- Artifacts have a version or digest for exact identification.
- Can use Rolling Update, Recreate, Blue-Green, or Canary.
- Can roll back the binary if the previous version remains compatible with the current schema, config, and data.
- Code changes do not automatically transform all existing records stored in the database.

### 1.2. Schema Migration

Schema migration alters database structure or rules. For example:

- Adding or dropping columns, tables, views, or sequences.
- Creating indexes, constraints, foreign keys, or partitions.
- Changing data types, standardizing column names, or altering relationships.
- Adding enum values, modifying stored procedures or triggers.

Schema migrations can impact locks, metadata, query plans, replication, and all application versions sharing the database. Even a short DDL statement may wait on locks or block queries if the database requires a strong lock.

### 1.3. Data Migration

Data migration changes the content of existing records according to a new schema or rule set. For example:

- Copying data from `full_name` to `display_name`.
- Converting currency from floating-point to integers in minor units.
- Standardizing timezones, statuses, or classification codes.
- Splitting a JSON column into multiple structured columns.
- Re-encrypting data or changing the format of objects in storage.

Data migrations typically take longer than DDL because they must read/write many records, and may need to handle bad data, update caches/indexes/search, and reconcile results. They must be designed to resume after a process restart.

### 1.4. Comparing Responsibilities

| Aspect | Application deployment | Schema migration | Data migration |
|---|---|---|---|
| Primary change | Binary, image, config, code | Structure and constraints | Values of existing records |
| Execution unit | Pod, instance, service | Database/schema/object | Record batches or partitions |
| Speed | Usually fast along with rollout | Can be fast or wait long on locks | Can take hours/days |
| Primary risk | Regression, startup/readiness, routing | Locks, downtime, version compatibility | Corrupted data, lost updates, overload |
| Rollback | Redeploy old artifact if compatible | May require reverse DDL, not always safe | Usually requires compensating migration or roll-forward |
| Verification | Health, SLOs, smoke tests | Schema/version, locks, query compatibility | Counts, checksums, invariants, and business logic |

A release may require all three types of changes, but they should have separate steps, logs, owners, and completion criteria. This makes it clear exactly which parts have committed when pausing or rolling back is needed.

## 2. Why Shouldn't Migrations Be Bundled into Application Startup?

A common anti-pattern is having every Pod run migration commands when the process starts. This can cause:

- Multiple Pods running the same migration concurrently when autoscaling or Rolling Update creates new replicas.
- New Pods that are not yet Ready holding database locks or running long backfills.
- Startup timeouts and liveness probes continuously restarting Pods while the migration continues.
- One region/cluster deploying first and changing the schema while another region still runs old code.
- Pod rollbacks not undoing committed migrations.
- DDL privileges having to be granted to every runtime application instead of just the migration job.

Typically, migrations should run via a dedicated job/step with appropriate privileges, concurrency-preventing locks, separate logs, and observable state. The application only begins using the new schema once the migration meets the required conditions.

Very small, safe, framework-managed startup migrations may exist in simple systems; however, in multi-replica, multi-region production environments or those requiring low downtime, separate migrations are generally easier to control.

## 3. Schema Compatibility Between Old and New Application Versions

During a Rolling Update, old Pods and new Pods may both receive traffic for a period of time. Canary and Blue-Green deployments can also run two versions simultaneously. Therefore, the schema must support every application version that may access the database during the transition period.

### 3.1. Compatibility Matrix

Example changing from column `full_name` to `display_name`:

| Application version | Old schema with `full_name` only | Expanded schema with both columns | New schema with `display_name` only |
|---|---|---|---|
| App v1 reads/writes `full_name` | Pass | Pass | Incompatible |
| App v2 reads/writes `display_name` | Incompatible | Pass if backfilled/dual-written properly | Pass |
| App v2 dual-writes both | Incompatible | Pass | Incompatible if still writing `full_name` |

The goal is to create a compatibility overlap where both v1 and v2 operate together. Only drop the old column once no instances, jobs, reports, or consumers use it and the rollback window has ended.

### 3.2. Backward and Forward Compatibility

- **Backward compatibility:** new code can work with the old schema or old data within a defined scope.
- **Forward compatibility:** old code can continue operating when the schema has been expanded in a compatible manner.

Not every migration achieves both directions. For instance, adding a nullable column is usually easier to keep compatible than dropping a column or changing a data type. You need to identify which version can read/write which structure and verify with contract/integration tests.

### 3.3. Commonly Compatible and High-Risk Changes

| Change | Typical compatibility level | Conditions |
|---|---|---|
| Add nullable column | Usually easy to keep compatible | Old app does not require the new column; avoid defaults/constraints causing unexpected locks |
| Add new table | Usually easy to keep compatible | Does not alter semantics of existing tables; permissions and migrations checked |
| Add index | Can be compatible | Choose an index creation method that avoids blocking writes; monitor I/O and replication |
| Add NOT NULL constraint | Can pose risks | Old data must be backfilled; validation/lock behavior depends on the database |
| Rename or drop column | Breaks old code | Perform only after all old readers/writers have stopped |
| Change data type | Can break queries and writers | Evaluate conversion, precision, indexes, and driver compatibility |
| Change enum/status semantics | High risk | Old consumers may not understand new values |
| Split table or change keys | High risk | Requires multi-phase migration and relationship reconciliation |

## 4. The Expand–Migrate–Contract Pattern

Expand–Migrate–Contract breaks a breaking change into small phases. This is a useful pattern when zero/low-downtime deployment is needed or when multiple application versions run in parallel.

```mermaid
flowchart TD
    A[Old Schema + App v1] --> B[EXPAND: add new structures, keep old structures]
    B --> C[Deploy v1/v2-compatible App]
    C --> D[MIGRATE: backfill and sync data]
    D --> E[Verify: reconcile data and metrics]
    E --> F[Deploy App using only new structures]
    F --> G[CONTRACT: stop old reads/writes, rollback window ends]
    G --> H[Drop old structures]
```

### 4.1. The Expand Phase

Expand the schema so existing code continues to work:

- Add new nullable columns or columns with safe defaults.
- Create new tables or necessary indexes.
- Add constraints in an unvalidated state if supported by the database.
- Preserve old columns, tables, and APIs.
- Check permissions, replication, and lock impact.

After Expand, App v1 must still function. Do not drop or rename old structures in this step.

### 4.2. Deploying Bridge Code

Deploy an intermediate version that can read old and new data according to policy, while writing in a way that keeps both structures consistent.

Options:

- Read the old column, write both the old and new columns (dual-write) in a single transaction when in the same database.
- Read the new column if populated, falling back to the old column during backfill.
- Write through a single service/repository to avoid unsynchronized write paths.
- Emit events/outbox entries to update dependent systems if data spans multiple stores.

Dual-write requires idempotency and handling partial failures. If two columns are updated in separate transactions, drift can occur. Do not arbitrarily dual-write across two independent databases without an outbox, retries, and reconciliation.

During a Rolling Update, note that App v1 may still write only `full_name` while bridge App v2 has begun dual-writing. If a record is backfilled and then App v1 updates `full_name`, `display_name` can become stale. Before switching the read path, wait for all v1 writers to stop, or use triggers/CDC to capture changes from old writers, followed by a final reconciliation. Dual-write in v2 alone does not automatically synchronize writes originating from v1.

### 4.3. The Migrate Phase

Backfill old data to the new structure in batches. The job needs checkpoints, rate limiting, retries, and metrics. During backfill, the bridge code must handle newly created or modified records.

### 4.4. Verify Before Contract

Verify that:

- All eligible records have been migrated.
- There are no unexpected null values or formatting errors.
- Business invariants remain valid.
- Counts, checksums, or aggregates match within comparable scope.
- No requests/jobs/consumers are still writing to old structures.
- The new read path meets latency and error budgets.
- Rolling back to old code remains feasible if still within the rollback window.

### 4.5. The Contract Phase

Only when evidence is collected and the rollback retention conditions no longer apply:

1. Deploy code that stops reading/writing old structures.
2. Monitor further to confirm no old dependencies remain.
3. Drop old columns/tables/indexes via a separate migration.
4. Update the schema contract, documentation, and compatibility matrix.

Contract is usually the hardest step to reverse. Do not bundle Contract into the first release if the system needs rapid rollback.

## 5. Practical Example: Zero-Downtime Column Rename

Suppose table `customers` has column `full_name`; the new version wants to use `display_name`.

### 5.1. Expand Schema

```sql
ALTER TABLE customers
ADD COLUMN display_name TEXT;
```

This example illustrates adding a column. Syntax and locking behavior depend on the database/version; test on a representative data copy and consult the DBMS documentation before production.

### 5.2. Deploy Bridge Code

The intermediate code can:

- On read: prefer `display_name` if populated; otherwise, use `full_name`.
- On write: update both columns in the same database transaction.
- On logging: count fallbacks to the old column to track remaining backfill gaps.

Pseudocode:

```text
read_name(customer):
    return customer.display_name ?? customer.full_name

write_name(customer_id, value):
    begin transaction
      update customers
         set full_name = value,
             display_name = value
       where id = customer_id
    commit
```

If either column has different normalization rules, define the source of truth and conflict handling. Do not allow the two fields to be modified independently from multiple write paths.

### 5.3. Batched Backfill

Conceptual SQL example for batching by primary key:

```sql
UPDATE customers
   SET display_name = full_name
 WHERE id > :last_id
   AND id <= :batch_end_id
   AND display_name IS NULL;
```

The worker reads the next ID range within a defined scope, updates a small batch, commits, and saves the completed `last_id`. You can capture a high-water mark (the maximum ID at start time) to bound the initial scan; afterward, there must be a mechanism to catch new records and updates occurring during execution. The `display_name IS NULL` condition helps retries avoid overwriting newer values updated by the application. For data subject to concurrent modifications, establish conflict rules and when the source of truth is finalized.

Do not use a giant single transaction for the entire table if the table is large. Small batches reduce lock hold time, WAL/transaction logs, replication lag, and costly rollbacks. Batch size should be tuned based on actual metrics.

### 5.4. Verify and Switch the Read Path

After backfill:

```sql
SELECT COUNT(*) AS missing_display_name
FROM customers
WHERE display_name IS NULL;

SELECT COUNT(*) AS mismatched_names
FROM customers
WHERE display_name IS DISTINCT FROM full_name;
```

These queries use PostgreSQL syntax (`IS DISTINCT FROM`) and are only appropriate if business rules require both columns to be equal at check time without exception. If the two fields have different semantics, compare using the proper invariant rather than strict equality; adjust syntax to the database engine in use.

Once the data passes checks, deploy code that reads `display_name`. Keep dual-writes or fallback capability during the rollback window. Only drop `full_name` after confirming no App v1 instances, reports, ETLs, workers, or integrations still read/write it.

## 6. Designing Safe Data Migrations

### 6.1. Backfills Must Have Checkpoints

A backfill job should store:

- Migration ID and version of the transformation logic.
- Range/partition currently being processed.
- Last committed checkpoint.
- Counts of records read, updated, skipped, and failed.
- Start/end timestamps of each batch.
- Processing rate and sleep interval between batches.
- Status: `pending`, `running`, `paused`, `completed`, `failed`.

The checkpoint must only be updated after the batch has committed successfully. If saved before commit, a process crash can skip data. If committed first and a crash occurs before saving the checkpoint, the batch may rerun; therefore, the transformation operation must be idempotent.

### 6.2. Choosing Batch Ordering and Size

Prefer keyset pagination over a stable primary key or partition key. Large `OFFSET` values are expensive and can skip or duplicate rows when the dataset changes during execution. With IDs allocated before transaction commit, an older transaction may commit late with an ID smaller than the checkpoint; thus, do not treat a single high-water mark/checkpoint as proof that every row was processed. Use snapshots/CDC or a final reconciliation pass to catch late commits and concurrent changes.

Batch size needs balance:

- Batches that are too large hold transactions/locks too long and cause I/O bursts.
- Batches that are too small increase overhead and prolong total runtime.
- Pausing between batches helps the database serve normal traffic.
- Throttle up/down based on CPU, I/O, lock waits, replication lag, and application latency.

There is no universal batch size for all databases. Start low in staging, measure duration and load, and tune according to production capacity.

### 6.3. Idempotency and Retries

An idempotent migration can be rerun without corrupting data or duplicating side effects. For example:

- Only update when the target value is not yet set or has not reached the required version.
- Use unique keys/upserts for target records.
- Store the migration version on each record if multi-step transformation is needed.
- Use idempotency keys for events/outbox entries and external side effects.
- Record errors in a dead-letter table for separate handling instead of silently ignoring them.

Do not blindly retry non-idempotent operations such as crediting balances, creating payments, or sending notifications. For those operations, use transactions, deduplication, or compensating actions.

### 6.4. Handling Data Changing During Backfill

In production, the application continues writing data during backfill. Several approaches exist:

1. **Dual-write:** the bridge version writes to both old and new structures.
2. **Change Data Capture (CDC):** backfill a snapshot, then replay changes from logs/streams by checkpoint.
3. **Brief write freeze:** temporarily pause a specific write flow if business rules allow and the window is very short.
4. **Reconciliation pass:** rescan records modified during the window to fix discrepancies.

Choose a clear source of truth and define how concurrent updates are handled. If old writers still write only to the old schema, dual-writing from the new version alone is insufficient to keep both structures synchronized; drain old writers, use triggers/CDC, or run reconciliation after they stop. With CDC, understand ordering, duplicate delivery, transaction boundaries, and how to confirm log catch-up before cutover.

### 6.5. Limiting Database Impact

Monitor:

- CPU, memory, IOPS, storage throughput, and connection counts.
- Lock waits, deadlocks, long-running transactions, and vacuum/compaction.
- WAL/binlog/transaction log growth.
- Replication lag and queue backlog.
- Application p95/p99 query latency, timeouts, and error rates.
- Cloud costs or database quotas.

The job needs rate limiting and the ability to pause when guardrails are exceeded. Do not let backfill exhaust connection pools or I/O and impact user traffic.

## 7. Schema Migrations and Deployment Strategies

### 7.1. Rolling Update

Rolling Update creates new Pods and terminates old Pods incrementally. During rollout, both app v1 and v2 may access the database concurrently.

Rules:

- Expand the schema before deploying code that requires the new structures.
- Retain the old schema until all v1 Pods and old background workers have stopped.
- If backfill is needed, ensure both v1 and v2 read/write safely during concurrent execution.
- Perform Contract only after the rollback window and version skew have ended.

### 7.2. Blue-Green

Blue-Green runs two application environments in parallel and then switches traffic. Green may be provisioned before data migration completes.

Rules:

- Green must be compatible with the existing schema before receiving traffic.
- If Blue and Green share a database, the schema must support both throughout the rollback window.
- Do not drop columns or alter semantics before cutover simply because Green finished deploying.
- If using separate databases per color, define replication, write ownership, consistency, and data cutover; do not merely flip the load balancer.

### 7.3. Canary

Canary shifts a portion of requests to the new app. A migration bug may only affect requests routed to the candidate or only surface on partially migrated data.

Rules:

- The candidate must handle both migrated and unmigrated records during the transition phase.
- Metrics must be split by app version and schema/migration state.
- Do not promote based solely on Pod health; inspect data and business metrics.
- If traffic is rolled back to stable, the schema and data must remain compatible with stable.

### 7.4. Recreate

Recreate stops the old version before creating the new version, potentially incurring downtime. Even without two versions running concurrently at the application layer, schema migration still requires preparation.

Recreate does not automatically make breaking migrations safe. If a migration fails after the old app has stopped or the schema has already changed, a backup/restore or roll-forward plan is required. When possible, run Expand before the Recreate window to reduce the number of changes performed during downtime.

### 7.5. Ordering Summary Table

| Strategy | Schema before new app? | Keep old schema? | Key considerations |
|---|---|---|---|
| Rolling Update | Yes, if new code needs new schema | Yes, until old Pods/jobs stop and rollback window ends | Old and new apps run concurrently |
| Blue-Green | Yes, before Green receives traffic | Yes, if Blue needs rollback | Both environments may access one database |
| Canary | Yes, before candidate uses schema | Yes, throughout canary/rollback phase | Data may be in a partially migrated state |
| Recreate | Prepare before or during maintenance window per runbook | Depends on rollback capability | Downtime does not replace backups and compatibility |

## 8. Managing DDL, Locks, and Indexes

### 8.1. DDL Is Not Always Instantaneous

An `ALTER TABLE` statement may require locks or table scans. Behavior depends on the database engine, version, table size, change type, and active workload.

Before production:

- Read the official documentation for the database and version in use.
- Test on a snapshot with table size and data distribution close to production.
- Set appropriate lock timeouts/statement timeouts if supported by the database.
- Inspect open transactions and long-running queries.
- Plan safe cancellation if DDL waits on locks too long.

### 8.2. Creating Indexes on Live Systems

Some databases support index creation that minimizes write blocking—for example, PostgreSQL has `CREATE INDEX CONCURRENTLY`. This statement has its own limitations and cannot run inside a normal transaction block; invalid indexes must be handled if the operation fails.

PostgreSQL example:

```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_created
ON orders (customer_id, created_at);
```

This is PostgreSQL syntax and should not be used verbatim on MySQL, SQL Server, or other engines. Concurrent index creation still consumes I/O/CPU and can take a long time; monitor replication lag and query latency.

### 8.3. Adding Constraints Safely

With databases that support validating constraints separately, you can decouple creating the constraint from scanning/validating all existing data. PostgreSQL example:

```sql
ALTER TABLE orders
ADD CONSTRAINT orders_total_nonnegative
CHECK (total_amount >= 0) NOT VALID;

ALTER TABLE orders
VALIDATE CONSTRAINT orders_total_nonnegative;
```

You must verify syntax, constraint types, and lock behavior for your actual PostgreSQL version. New constraints should be checked against existing data before enabling full enforcement.

### 8.4. Do Not Bundle Long DDL into Uncontrolled Release Transactions

A transaction holding locks for a long time can stall user requests and cause deadlocks. Split migrations into small checkpointed steps when engine and business rules allow. For DDL that cannot be split, schedule a maintenance window, set timeouts, monitor locks, and assign an owner.

## 9. Managing Migration Versions and Single Execution

### 9.1. Migration Ledger

Migration frameworks typically use a ledger table to record which migrations have run. A record should include:

- Migration ID/version and content checksum.
- Start/end timestamps.
- Success/failure status if supported by the framework.
- Target database/schema/tenant.
- Runner/build ID and artifact version.
- Execution duration and searchable error details.

Do not modify an old migration that has already run in production and assume every database will automatically re-apply it. Create a new migration for subsequent changes; checksums help detect migration files modified after application.

### 9.2. Preventing Concurrent Execution

If multiple pipelines or clusters target the same database, a lock/lease is required at the database or migration orchestrator level. Locks must have a timeout, owner, and release mechanism if a process crashes.

Some frameworks have built-in migration locks. If implementing your own, do not use a local flag file or environment variable as a distributed locking mechanism.

### 9.3. Per-Tenant Migrations

With separate databases per tenant, migrations can run in waves. Track per-tenant state and limit concurrency. If tenants share a database/schema, do not run independent migrations concurrently on the same objects unless guaranteed by framework/DB locks.

With schema-per-tenant, verify that migrations ran on the intended schema and search path. Do not rely on implicit default schemas that may vary across connection pools.

## 10. Running Migrations on Kubernetes or Cloud

### 10.1. Using a Dedicated Kubernetes Job

Illustrative example of a Job running a migration before deploying a new application:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-db-migrate-2026-11
  namespace: prod
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 1800
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          command: ["./bin/migrate", "up"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: url
```

This Job is only a structural example. Replace the image digest and Secret reference per environment; do not embed passwords directly in manifests or Git. The migration runner must have concurrency-preventing locks, logs, timeouts, and reliable exit codes. Job success does not replace verifying the schema/data before rolling out the app.

### 10.2. Recommended Pipeline Order

```mermaid
flowchart TD
    A[Build and test artifact] --> B[Schema compatibility tests]
    B --> C[Preflight DB, backup, lock, and capacity]
    C --> D[Run Expand migration Job]
    D --> E[Verify schema]
    E --> F[Deploy bridge application]
    F --> G[Backfill data in bounded batches]
    G --> H[Verify data invariants]
    H --> I[Deploy app reading new schema]
    I --> J[Observe and maintain rollback window]
    J --> K[Contract migration once conditions are met]
```

The order may vary depending on the change. Some backfills can run before new code is deployed; others require dual-writes or CDC. The mandatory requirement is that every step is compatible with running versions and has clear stop conditions.

### 10.3. Least-Privilege Access

- The application runtime only needs read/write permissions for necessary business data.
- The migration Job uses a separate identity with minimal DDL/DML privileges for that migration.
- The backfill worker only receives read/write permissions on required tables/columns.
- Secrets/credentials are provisioned per namespace/identity with a rotation policy.
- Audit logs record who/which automation ran the migration, target database, and artifact digest.

## 11. Application Rollback Differs from Schema and Data Rollback

### 11.1. Application Rollback

Redeploying an old artifact can be fast, but it is only safe if the current schema and data remain compatible with the old code. This is why the old schema is retained in Expand–Migrate–Contract.

### 11.2. Schema Rollback

Reverse DDL can fail or lose data. For example, after merging two fields into a new column, dropping the new column can lose information no longer present in the old columns. Do not automatically run down migrations just because an app deployment rolls back.

Before writing a down migration, determine:

- Can it be reversed accurately?
- Can the new data be represented in the old schema?
- Are any consumers or app versions currently using the new schema?
- Are backups/snapshots or mappings required for reverse conversion?
- Are the duration and locks during rollback acceptable?

### 11.3. Data Migration Rollback

For data transformations, there are three strategies:

1. **Reversible transformation:** retain enough information to convert back without data loss.
2. **Compensating migration:** create a new migration that restores equivalent business state, not necessarily a byte-for-byte reversal.
3. **Roll-forward:** fix data or code moving forward when reverting to the old state is unsafe.

For example, converting monetary amounts from decimal to integer minor units requires defining rounding, currency precision, and keeping original values if exact restoration may be needed. A rounding operation cannot be reversed once fractional digits are discarded.

### 11.4. Backup and Restore

Backups are a vital safety net, not an instant rollback. Restoring can take time, cause downtime, and require replaying transactions occurring after the backup timestamp. Verify:

- Can the backup be restored and has it been rehearsed?
- Do RPO/RTO meet requirements?
- Does the backup include schema, data, sequences, and dependent objects?
- Can individual tenants/tables be restored, or must the whole database be recovered?
- After restoring, how will subsequent writes be resynchronized?

## 12. Observing and Verifying Migrations

### 12.1. Migration Metrics

| Metric | Meaning |
|---|---|
| `migration_state{migration_id}` | Migration status |
| `migration_duration_seconds` | Execution duration per step |
| `migration_rows_scanned_total` | Number of rows read |
| `migration_rows_updated_total` | Number of rows transformed |
| `migration_rows_failed_total` | Number of failed rows |
| `migration_checkpoint_id` | Last committed checkpoint |
| `migration_batch_duration_seconds` | Duration per batch |
| `database_lock_wait_seconds` | Lock wait duration |
| `database_replication_lag_seconds` | Replication lag |
| `application_query_error_rate` | App query errors during migration |

Metric names depend on the system. Do not put raw customer IDs or row IDs as high-cardinality labels; use logs or a migration status table for detailed lookups.

### 12.2. Data Verification

Depending on the migration, use:

- Source/target record counts within the same snapshot or checkpoint scope.
- Null counts and duplicate key counts.
- Checksums/hashes by partition or batch.
- Sums/min/max and business aggregates.
- Referential integrity and constraint validation.
- Representative manual spot-checking samples.
- Comparing old/new query outputs in shadow or read-only mode.

Equal counts do not prove data correctness. For example, one duplicated record and one missing record yield the same total count. Combine checksums, unique constraints, and business invariants.

### 12.3. Gate Before Switching the Read Path

Only switch the app to read the new schema when:

- Backfill reaches the required data coverage.
- Unresolved errors do not exceed thresholds.
- New writes are synchronized to the new structures.
- Replication lag and dependencies are within thresholds.
- New queries pass latency and correctness tests.
- A fallback to old code or roll-forward plan exists if bugs are found.

### 12.4. Gate Before Contract

Before dropping the old schema:

- No old Pods, workers, crons, ETLs, reports, or clients read/write old structures.
- Logs/metrics confirm zero accesses over a representative observation window.
- The rollback window has ended or closure is approved.
- Data migration has been reconciled and a backup/restore plan is ready.
- All regions/tenants have reached the required schema version.
- A release record and approval exist for the breaking step.

## 13. Complete Release Example

An `orders-api` service wants to replace `orders.customer_name` with `orders.customer_display_name` while serving traffic continuously.

### 13.1. Plan

| Step | Change | Running app versions | Proceed condition |
|---|---|---|---|
| 1. Expand | Add new nullable column | v1 | DDL complete, locks/replication stable |
| 2. Bridge deploy | v2 fallback read, dual-write | v1 + v2 | Rolling Update passes health gates |
| 3. Backfill | Copy old data in batches | v1 + v2 | Job checkpoint progresses, DB has headroom |
| 4. Verify | Reconcile nulls, counts, checksums, business logic | v1 + v2 | Invariants pass and no unresolved errors |
| 5. Read switch | v3 reads new column, keeps compatible writes | v3, optional planned old workers | Canary/rollout meets SLOs |
| 6. Stop old path | Stop reading/writing old column | v3 | No old consumers and rollback window ended |
| 7. Contract | Drop old column via separate migration | v3 | Approved and lock/backup checks pass |

### 13.2. If Errors Appear at Step 5

If v3 reads incorrect data:

1. Halt promotion and shift traffic back to v2.
2. Keep both columns and dual-writes so v2 continues operating.
3. Inspect backfill, concurrently updated data, and fallback rules.
4. Do not run the migration to drop the old column.
5. Fix code or run a checkpointed data repair.
6. Retry only after new queries and invariants pass.

If errors appear after Step 7 when the old column has already been dropped, redeploying v2 may fail. You must roll forward or restore data according to plan. This is why Contract must be separated from the initial release and executed after the rollback window.

## 14. Lab: Separating Application Deployment and Database Migration

Practice in staging or a database sandbox with synthetic data. Do not run breaking migrations on production.

1. **Survey the schema.** Choose a table and document current readers/writers, indexes, constraints, jobs, and dependent reports.
2. **Design a version matrix.** Document which app v1/v2/v3 can read/write which schema version.
3. **Write the Expand migration.** Add new structures so the old app still works; measure locks and duration.
4. **Build the bridge app.** Deploy code with fallback/dual-write and metrics counting fallbacks.
5. **Run backfill.** Process in checkpointed batches; deliberately stop the process mid-run and resume it.
6. **Test retries.** Re-run an already committed batch and verify no duplicates are created or newer data overwritten.
7. **Simulate concurrent traffic.** Write new data while backfilling; verify no updates are lost.
8. **Verify.** Compare counts, checksums, nulls, duplicates, and business invariants.
9. **Deploy the new read path.** Use Rolling Update or Canary; monitor query errors, latency, and business metrics.
10. **Rehearse app rollback.** Revert to the old version while the schema remains expanded; verify the old app continues working.
11. **Controlled Contract.** After removing old consumers and ending the rollback window, run the migration dropping old structures in the sandbox.
12. **Report.** Record durations, locks, batch rates, checkpoints, failed records, rollback time, and completion criteria.

Recording table:

| Metric | Result |
|---|---|
| Database engine/version | … |
| Schema before/after | … |
| App versions and compatibility matrix | … |
| Expand DDL duration/lock wait | … |
| Backfill batch size/rate | … |
| Checkpoint before and after restart | … |
| Rows scanned/updated/skipped/failed | … |
| Replication lag and DB saturation | … |
| Null/duplicate/checksum/invariant results | … |
| App error rate and p95 latency | … |
| App rollback duration | … |
| Consumers still using old structures | … |
| Contract conditions and timing | … |

**Completion criteria:** learners can explain the three change types; demonstrate old and new apps operating together on the expanded schema; run a checkpointed/idempotent backfill; detect and resolve data discrepancies; roll back the app without dropping required schema; and perform Contract only with evidence that no old consumers remain.

## 15. Pre-Release Checklist for Database Migrations

- [ ] Application deployment, schema migration, and data migration have separate steps/owners.
- [ ] Compatibility matrix covers all app/worker versions that can run concurrently.
- [ ] Expand migration does not break running versions.
- [ ] DDL has been tested on similarly sized data and lock behavior is understood.
- [ ] Migration runner has locks, timeouts, auditing, and least privilege.
- [ ] Backfill has batching, checkpoints, idempotency, retries, and rate limits.
- [ ] A policy handles concurrent writes: dual-write, CDC, or reconciliation.
- [ ] Metrics track DB saturation, locks, replication lag, and app latency.
- [ ] Data validation includes counts alongside appropriate invariants/checksums.
- [ ] App rollback is compatible with the current schema.
- [ ] Do not assume binary rollback automatically reverses schema/data.
- [ ] Backup/restore or roll-forward/compensation plan is rehearsed.
- [ ] Contract runs only when no old consumers remain and the rollback window has ended.
- [ ] Migrations are controlled per region/tenant if databases are distributed or separate.
- [ ] Release record stores artifacts, migration versions, checksums, checkpoints, and verification results.

**Operational principle:** application deployment changes running code; schema migration changes database structure; data migration transforms existing data. Separate these three lifecycles, maintain compatibility while old and new versions coexist, migrate data with checkpoints, and remove old structures only after verifying that all consumers and the rollback window no longer depend on them.
