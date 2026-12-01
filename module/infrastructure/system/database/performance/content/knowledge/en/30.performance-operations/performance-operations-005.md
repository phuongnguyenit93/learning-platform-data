# Creating Indexes or Altering Schemas Under Load: Locks and Resource Costs

## Learning Objectives

After this lesson, you will be able to:

- Explain why index creation or schema changes can impact running queries and transactions.
- Distinguish data locks, metadata/schema locks, and brief locking phases of online DDL.
- Estimate CPU, RAM, I/O, transaction log/WAL/redo, temp space, and replication costs during index builds.
- Compare index creation and schema change mechanisms across PostgreSQL, MySQL/InnoDB, and SQL Server.
- Design migrations using expand-contract, batched backfills, and backward-compatible rollouts.
- Plan, monitor, abort, or recover migrations based on SLOs, lock waits, and resource budgets.

## 1. Why Does DDL Under Load Need Control?

Creating indexes or changing table structures is commonly referred to as DDL (Data Definition Language). Operations such as `CREATE INDEX`, `ALTER TABLE`, adding columns, changing data types, adding constraints, or rebuilding indexes may need to read and write large volumes of data, update catalogs, hold locks, or build new structures.

In the DATABASE_PERFORMANCE module, performance operations do not stop at optimizing SQL queries. A new index can speed up read queries while slowing down INSERT/UPDATE/DELETE because every write must maintain an additional structure. A schema change that completes quickly in a quiet environment can cause blocking in production when long-running transactions exist. Even an operation called "online" may still require metadata locks during certain phases.

Therefore, evaluate three dimensions concurrently:

1. **Serviceability:** can online queries and transactions continue running while the migration executes?
2. **Resource cost:** do CPU, memory, I/O, logs, temp space, network, and replication stay within budget?
3. **Safe rollout capability:** can old and new application versions coexist during the transition, and how can the change be halted or recovered?

DDL under load is a risky operational activity and must be designed as an observable, bounded migration with explicit stop conditions.

## 2. Classifying Structural Changes

Not all schema changes carry the same cost.

| Change Type | Examples | Primary Cost or Risk |
| --- | --- | --- |
| Create index | B-tree on filter column or foreign key | Table scan, sort, index write, logs, I/O, and write transaction impact |
| Drop index | Removing an unused index | May require metadata lock; query plans change immediately upon drop |
| Add column | Adding `source_code` | May be metadata-only or require table rewrite depending on engine, version, default, and type |
| Change column type | `VARCHAR` to another type | May rewrite table, validate data, lock, or increase logs |
| Add constraint | CHECK, UNIQUE, FOREIGN KEY, NOT NULL | Data scan/validation, auxiliary index creation, or locking in certain phases |
| Rename/drop column | Rename/drop column | Older application versions may be incompatible; metadata lock dependency |
| Rebuild index | Rebuilding index structure | Heavy reads/writes, temp space, logs, and CPU/I/O contention |
| Repartition or change storage layout | Moving partitions, clustered layout | Data movement, metadata updates, replication, and cutover |

Before running, determine which category the operation falls into, whether it rewrites data, whether it runs concurrently with DML, and how much temporary space it requires.

## 3. Types of Locks to Understand

### Data Locks

Data locks protect rows, keys, pages, or data ranges while transactions read/write. DML such as UPDATE or DELETE typically acquires appropriate locks to preserve consistency. DDL may require broader locks depending on the engine and operation type.

### Metadata or Schema Locks

Metadata locks (MDL) or schema locks protect table/index definitions and ensure sessions do not access a changing structure unsafely. DDL may have to wait for active transactions referencing the table to finish before acquiring the required metadata lock.

This means a long-running SELECT or an open uncommitted transaction can stall DDL. Conversely, DDL waiting on a metadata lock can form a queue behind which incoming sessions also wait, depending on the engine's lock queueing behavior.

### Short Locks Do Not Mean Zero Blocking

Online/concurrent DDL generally reduces the duration of strong locks, yet may still need locks at the start and end of the operation to finalize metadata or confirm state. If a long transaction holds an incompatible lock, the cutover step can wait.

Do not merely ask "Is this DDL online?". Ask:

- Which lock mode is used at each phase?
- Which transactions must DDL wait for before starting?
- Is DML blocked during the scan/build?
- Is there a brief phase requiring a strong lock at the end?
- If the lock cannot be acquired within the allowed window, does the operation wait, time out, or abort?

## 4. Resource Costs of Index Creation

To build an index, the database typically reads table data, extracts keys, sorts or organizes entries, and writes the new index structure. Details vary by engine, index type, algorithm, and online mode.

Cost sources:

- **CPU:** comparing/sorting keys, compression, expression evaluation, uniqueness checks, and metadata updates.
- **Memory:** sort buffers, build workspace, parallel workers, and caches.
- **Data I/O:** reading the heap/table or existing index.
- **Index I/O:** writing pages of the new index.
- **Temp I/O:** spilling sort runs or intermediate data when memory is insufficient.
- **Log/WAL/redo:** recording changes for recovery and replication.
- **DML overhead:** maintaining the new index or tracking concurrent changes during the build.
- **Network/replication:** shipping logs or changes to replicas.

A large index may require free space roughly equal to the final index size, plus temp space, logs, and headroom. Never start a build when storage is nearly full or log backups/replicas cannot keep up.

### Index Builds and Write Workloads

During index creation, the engine may need to track changes produced by concurrent INSERT/UPDATE/DELETE operations. This ensures the index reflects the latest data while adding extra work.

At high DML rates, builds can slow down, logs grow faster, or multiple synchronization passes may be required. Afterward, the new index also adds ongoing overhead to every future write transaction.

### Ongoing Cost After Index Creation

An index does not only incur a one-time build cost. Every INSERT must add an entry; UPDATEs to indexed columns may modify entries; DELETEs must mark or remove entries per engine mechanics.

Therefore, after creating an index, measure both read benefits and write costs:

- Query latency, logical reads, and rows examined for target queries.
- INSERT/UPDATE/DELETE throughput and commit latency.
- Index size, page splits, fragmentation/bloat, and cache residency.
- Log bytes per transaction and storage I/O.

## 5. Costs of Schema Changes

Adding a nullable column without a default may be a metadata-only update in some engines/versions, whereas changing a column type or adding a default may rewrite the table or validate data. Never infer cost merely from a short SQL statement.

Questions to verify:

- Does the operation rewrite the entire table or individual partitions?
- Does it scan data to validate constraints?
- Does it implicitly create indexes or rebuild a clustered structure?
- Does it need extra storage for a copy of the table/new index?
- Can DML continue during the operation?
- When does the strongest lock mode occur?
- Are there restrictions by data type, engine, version, or edition?

For example, `ALTER TABLE ... ADD COLUMN ... DEFAULT ...` behaves differently across versions of PostgreSQL, MySQL, and SQL Server. Modern PostgreSQL can optimize certain constant defaults as metadata changes, whereas volatile expressions or other alterations can require substantial work. Check your exact version and test on a representative data copy.

## 6. Online DDL: Understanding the Limits Correctly

Online DDL is an umbrella term for mechanisms allowing most or part of read/write traffic to continue during structural changes. It is not a guarantee of zero locks, zero I/O spikes, or zero latency impact.

Evaluate online DDL using a matrix:

| Aspect | Question |
| --- | --- |
| Read availability | Do SELECTs continue? |
| Write availability | Do INSERT/UPDATE/DELETE continue? |
| Lock phases | Are strong locks or metadata locks needed at start/end? |
| Resource cost | How much do CPU, memory, I/O, logs, and temp increase? |
| Concurrency | How are concurrent DML changes captured during the build? |
| Failure | If the build fails, what state is the index/table left in? |
| Replication | Can replicas keep up with logs and schema changes? |
| Compatibility | Do old application versions work with the new schema? |

Before production rollout, verify behavior on the exact engine/version rather than relying on option names like `ONLINE`, `CONCURRENTLY`, or `INPLACE`.

## 7. PostgreSQL: CREATE INDEX CONCURRENTLY

PostgreSQL supports `CREATE INDEX CONCURRENTLY` to build an index without blocking INSERT/UPDATE/DELETE operations for most of the build, unlike standard index creation. It runs in multiple phases and scans while waiting for transactions that could affect index validity.

Example:

```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_created
ON orders (customer_id, created_at DESC);
```

Key characteristics:

- `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block.
- It can take longer than a standard index build due to multiple validation and synchronization phases.
- DML continues but incurs extra write work for the building index and logs.
- Certain index types or special conditions have specific restrictions.
- If the operation fails, it may leave behind an invalid index; inspect the catalog and clean up before retrying.

Checking index state:

```sql
SELECT
    indexrelid::regclass AS index_name,
    indisvalid,
    indisready
FROM pg_index
WHERE indexrelid = 'idx_orders_customer_created'::regclass;
```

`indisvalid` and `indisready` indicate whether the index is valid and ready to receive updates. If a build fails, never assume the index works normally.

### Monitoring PostgreSQL Progress

In supported versions, `pg_stat_progress_create_index` reports phase, processed blocks/tuples, and build progress.

```sql
SELECT
    pid,
    command,
    phase,
    lockers_total,
    lockers_done,
    blocks_total,
    blocks_done,
    tuples_total,
    tuples_done
FROM pg_stat_progress_create_index;
```

Correlate with `pg_stat_activity`, `pg_locks`, `pg_stat_io`, or OS I/O metrics to identify waiting sessions, CPU usage, and storage pressure. Column names and metrics may vary by PostgreSQL version.

### Lock Timeout and Wait Duration

PostgreSQL provides `lock_timeout` to cap how long a statement waits for a lock. You can set it per session/job before running a migration:

```sql
SET lock_timeout = '5s';
SET statement_timeout = '2h';

CREATE INDEX CONCURRENTLY idx_orders_status_created
ON orders (status, created_at);
```

This illustrates session-level configuration for the executing session. Choose timeouts matching your maintenance window and operational policy. `statement_timeout` bounds total statement runtime; it does not replace resource budgets or active monitoring.

If DDL cannot acquire the required lock quickly, it is usually better to abort and retry in another window than to let a lock queue build up.

### Dropping Indexes

`DROP INDEX CONCURRENTLY` reduces blocking when dropping an index, yet still has transaction restrictions and requires checking dependencies. Do not drop an index solely because usage looks low over a short window; review long-cycle workloads, constraints, and recovery plans.

## 8. MySQL/InnoDB: ALGORITHM and LOCK

MySQL/InnoDB supports multiple DDL algorithms depending on operation and version:

- `INSTANT`: metadata-only changes in supported cases, avoiding a full table rebuild.
- `INPLACE`: performed inside the engine without necessarily copying the entire table; can still read/write significant data and generate I/O.
- `COPY`: creates a new copy/structure and copies data over; usually carries higher storage and time costs.

Example adding an index:

```sql
ALTER TABLE orders
    ADD INDEX idx_orders_customer_created (customer_id, created_at),
    ALGORITHM=INPLACE,
    LOCK=NONE;
```

This example is valid only if the operation, engine, and version support the requested combination. If unsupported, MySQL may reject the statement rather than silently guaranteeing another online method. Test on the exact version and verify execution behavior beforehand.

`LOCK=NONE` requests allowing concurrent reads/writes where supported; it does not mean no metadata locks are taken. DDL still acquires metadata locks at specific phases, particularly at the start or end.

### Metadata Locks and Long Transactions

MySQL holds a metadata lock when a session accesses a table inside a transaction. A long-running open transaction can stall DDL. Once DDL waits on an MDL, new queries can queue behind it depending on lock scheduling, widening the impact beyond the original session.

Before migrating, check long transactions, idle-in-transaction sessions, lock waits, and metadata locks. If DDL waits, locate the blocker rather than merely raising timeouts.

### Online DDL Logs and Space

During certain online DDL operations, InnoDB logs concurrent DML changes occurring while the structure is built. The online alter log has a size limit; if concurrent writes exceed it, the operation fails. Builds also consume temporary space, redo/undo, and I/O.

Check parameters such as `innodb_online_alter_log_max_size` alongside free storage and DML rates. Do not blindly raise the limit just to force execution without accounting for logs, temp space, and replicas.

### Monitoring MySQL

Use version-appropriate Performance Schema and metadata lock instrumentation, `SHOW PROCESSLIST`, `performance_schema.metadata_locks`, `performance_schema.events_stages_current`, and InnoDB metrics to see which phase DDL is in, who is blocking, and how storage is behaving.

Not every version exposes identical events or columns. Verify the Performance Schema layout on your target version.

## 9. SQL Server: ONLINE, MAXDOP, and WAIT_AT_LOW_PRIORITY

SQL Server supports online index operations for specific index types, editions, and versions. When online, the table can continue serving most DML during the rebuild, though brief schema locks are still needed at the start/end and feature restrictions may apply.

Example:

```sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REBUILD WITH (
    ONLINE = ON,
    MAXDOP = 2
);
```

`MAXDOP` limits parallelism for the operation. Lower values reduce CPU spikes at the expense of longer rebuild times. Higher values shorten duration while competing for CPU, memory, and I/O with business queries.

### WAIT_AT_LOW_PRIORITY

For supported online index operations, `WAIT_AT_LOW_PRIORITY` controls how the operation waits for locks at low priority over a configured duration.

```sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REBUILD WITH (
    ONLINE = ON (
        WAIT_AT_LOW_PRIORITY (
            MAX_DURATION = 5 MINUTES,
            ABORT_AFTER_WAIT = SELF
        )
    ),
    MAXDOP = 2
);
```

This example aborts the index operation if the lock cannot be acquired within the wait period. Syntax and support depend on version, edition, and index type. Choose `ABORT_AFTER_WAIT` per runbook; never automatically pick an option that kills business blockers without review.

### Resumable Index Operations

Some SQL Server versions/editions support resumable online index operations. Where supported, operations can be paused and resumed instead of restarting from scratch.

```sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REBUILD WITH (
    ONLINE = ON,
    RESUMABLE = ON,
    MAX_DURATION = 30 MINUTES,
    MAXDOP = 2
);
```

Resumable support does not mean every DDL statement is resumable. Verify supported index types and syntax, monitor operation state, and understand resources/space retained while paused.

### Logs and tempdb

Index rebuilds can generate substantial transaction logs. Depending on recovery model and availability groups, account for log backups, log reuse waits, data movement, and replica redo queues. `SORT_IN_TEMPDB` can offload sort work to `tempdb` in supported cases; this relieves primary filegroup pressure at the cost of higher `tempdb` I/O and capacity demand.

Never treat `ONLINE = ON` as proof of zero workload impact. Measure locks, logs, `tempdb`, CPU, I/O, and replica lag.

## 10. Adding Constraints Safely in Stages

Adding `NOT NULL`, `UNIQUE`, or `FOREIGN KEY` constraints may require scanning/validating data or holding locks during certain phases. For large tables, split into stages to shorten strong lock windows.

General pattern:

1. Check existing data for violations of the planned constraint.
2. Add the structure or constraint using the least-blocking mode supported by the engine.
3. Backfill or clean old rows in batches.
4. Validate the constraint with the appropriate operation.
5. Update application assumptions only after the constraint is validated.

For example, PostgreSQL can add a CHECK constraint as `NOT VALID`, then validate it separately:

```sql
ALTER TABLE orders
ADD CONSTRAINT orders_amount_nonnegative
CHECK (total_amount >= 0) NOT VALID;

ALTER TABLE orders
VALIDATE CONSTRAINT orders_amount_nonnegative;
```

Validation still reads data and consumes I/O/CPU, yet separating it from adding the constraint improves lock control. Verify lock modes and behavior for your version.

In MySQL and SQL Server, mechanisms for adding and validating constraints differ. Never copy PostgreSQL syntax to another engine; follow the appropriate procedure for that DBMS.

## 11. Expand-Contract for Application-Compatible Schema Changes

Expand-contract is a multi-step schema deployment strategy enabling old and new application versions to operate concurrently during transition.

Suppose you need to replace `customer_name` with `display_name`.

### Expand Phase

- Add the new `display_name` column while keeping the old column.
- Create new indexes or constraints if needed using appropriate online/concurrent methods.
- Deploy application code capable of reading the new column and falling back to the old one.
- If needed, dual-write both columns during the compatibility window.

### Data Migration Phase

- Backfill `display_name` from `customer_name` in small batches.
- Track progress and failed rows.
- Ensure new writes do not drift between the two columns.
- Reconcile row counts, null counts, and checksums/business logic.

### Switch Phase

- Switch primary reads to `display_name`.
- Monitor errors, latency, and consistency.
- Stop dual-writing once all applications/workers use the new column.

### Contract Phase

- Wait until all legacy application versions and jobs are retired.
- Confirm no queries still reference the old column.
- Drop the old index/column in a separate controlled migration.

Never collapse everything into a single breaking `ALTER TABLE`. Keeping the old schema across releases makes application rollback easier, though it requires data synchronization and bounding the dual-write window.

## 12. Batched Backfills

Backfilling an entire table in one large transaction can hold locks long, generate massive logs, spike replica lag, and make rollbacks expensive. Batching bounds work per step.

Example updating a new column by key range:

```sql
UPDATE customers
SET display_name = customer_name
WHERE customer_id > :last_id
  AND customer_id <= :next_id
  AND display_name IS NULL;
```

The migration job picks the next ID range, runs the `UPDATE`, commits, saves a checkpoint, and continues. Ensure an appropriate index covers the range key, control batch size, and ensure concurrent writes during backfill also populate the new column.

### Choosing Batch Size

Too large a batch increases transaction logs, lock duration, rollback work, and replication lag. Too small a batch increases round trips, commit overhead, and total completion time.

Test several batch sizes while monitoring:

- Rows per batch.
- Transaction duration and lock waits.
- Log bytes generated.
- IOPS, throughput, and storage latency.
- Replica lag and apply time.
- Foreground p95/p99.

Do not hardcode one universal batch size. You can dynamically throttle rates from metrics, but enforce min/max bounds and stabilization windows before ramping up.

### Idempotency and Checkpointing

Backfill jobs must be safe to rerun:

- Use predicates like `WHERE new_column IS NULL` where business logic permits.
- Save checkpoints only after a batch commits.
- Never mark a batch complete before commit.
- Ensure re-running a batch does not duplicate side effects.
- Handle concurrently modified rows and keep the new write path consistent.
- Log job ID, key range, rows updated, and errors.

## 13. Designing Indexes Around Actual Query Workloads

Never create an index just because a column appears in a `WHERE` clause. Determine query patterns, selectivity, sort order, join keys, and write rates.

Example:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC
LIMIT 50;
```

A composite index to consider:

```sql
CREATE INDEX ... ON orders (tenant_id, status, created_at DESC);
```

Column order should reflect equality/range predicates, sorting, cardinality, and engine behavior. Wide indexes increase build time, storage, and DML costs. If queries only need a few columns, covering/included columns can eliminate table lookups at the cost of a larger index.

Before building, capture a baseline:

- Query fingerprint, frequency, and p95/p99.
- Estimated/actual rows, logical reads, and current plan.
- Index size, table size, and write rate.
- Storage free space, log capacity, and replica lag.

After building, verify whether the query actually uses the index. The optimizer may pick another plan if statistics, parameter distribution, or the cost model disfavor the index.

## 14. Avoiding Duplicate or Redundant Indexes

Indexes sharing a prefix or serving similar query patterns may overlap in utility. Every extra index increases:

- Storage and backup sizes.
- CPU and I/O on INSERT/UPDATE/DELETE.
- WAL/redo/transaction logs.
- Buffer pool pressure and cache misses.
- Vacuum/purge/rebuild duration.

Before creating an index, inspect existing indexes and query workloads. An index `(tenant_id, status, created_at)` may serve some prefix queries, yet does not automatically replace another index with a different column order, included columns, or uniqueness constraints.

Never drop an index based solely on short-term usage stats. It might support monthly jobs, constraints, foreign keys, or rare critical queries. Observe over a sufficiently long window and verify dependencies.

## 15. Pre-Migration Preflight Checks

A solid preflight verifies data, resources, and transaction state.

### Data and Schema Checks

- Table, index, and partition sizes.
- Row counts and data distribution.
- NULLs, duplicates, or values violating new constraints.
- Duplicate indexes, invalid indexes, or in-progress index builds.
- Triggers, foreign keys, views, procedures, and dependent applications.

### Workload and Lock Checks

- Active transactions and long-running transactions.
- Idle-in-transaction sessions.
- Recent lock waits, blockers, and deadlocks.
- Query p95/p99 and throughput in the current window.
- Backups, ETL, vacuum/purge, checkpoints, and other batch jobs.

### Resource Checks

- Free space on data, log/WAL/redo, and temp volumes.
- CPU, memory, IOPS, throughput, latency, and queues.
- Replica lag, log send/redo queues, and apply headroom.
- Connection/worker capacity.
- Extra space needed if a copy/rebuild occurs.

### Recovery Checks

- Latest backup and restore capability verified.
- Whether the migration can be retried or resumed.
- If it fails, whether the new index can be dropped or the build resumed.
- Whether the schema stays compatible with running applications.
- Clear rollback or roll-forward plan.

## 16. Budgeting and Throttling Impact

Before starting, establish budgets per resource:

| Resource | Metrics to Monitor | Limiting or Throttling Method |
| --- | --- | --- |
| CPU | Utilization, run queue, throttling | MAXDOP/parallel workers, job concurrency |
| Memory | Working set, memory grants, pressure, OOM | Maintenance memory, worker count, batch size |
| Data I/O | IOPS, MiB/s, latency, queue | I/O priority, rate limits, scheduling |
| Log | Log bytes/s, free space, backup/apply rate | Smaller batches, batched commits, log backup tracking |
| Temp | Temp space, sort spills, tempdb usage | Cap concurrency and memory workspace |
| Locks | Lock waits, blocking duration, deadlocks | Online mode, lock timeout, batching, abort on breach |
| Replication | Send/redo/apply lag | Throttle down, avoid overlaps, let replicas catch up |
| Network | Throughput, RTT, retransmissions | Limit backup/replication bandwidth |

Never set thresholds based solely on average utilization. For example, storage p99 latency can spike sharply even when average IOPS sits below the ceiling. Use SLOs and baselines to set alert/pause/stop triggers.

## 17. Monitoring Progress and Impact

While the migration runs, monitor both DDL progress and foreground workload impact.

### Migration Monitoring

- Index/schema operation state and current phase.
- Blocks/rows processed vs. total if reported by the engine.
- Elapsed time, progress rate, and estimated ETA.
- Waiting locks and blocker sessions.
- Index validity or operation status.
- Errors, warnings, retries, and temporary objects.

### Foreground Workload Monitoring

- Goodput/throughput and request rate.
- p50/p95/p99 latency of critical queries.
- Connection acquisition and pool pending.
- Lock waits, deadlocks, and transaction durations.
- CPU, memory, I/O, log flushes, and temp usage.
- Replica lag and failover readiness.

### Signals to Throttle Down or Abort

- p95/p99 breaches SLO across consecutive windows.
- DDL waits on metadata/schema locks and forms a blocking chain.
- Log or temp space approaches danger thresholds.
- Storage latency/queues climb without recovering.
- Replica lag exceeds operational thresholds.
- CPU throttling, memory pressure, or OOM appears.
- Index build errors out or leaves an invalid index.

Stop criteria must be defined before execution. Some DDL cannot pause mid-flight; canceling may trigger significant rollback or cleanup. Understand your exact engine's cancellation behavior prior to rollout.

## 18. Lock Timeouts, Statement Timeouts, and Retries

Timeouts prevent migrations from waiting indefinitely, though timeouts do not fix the underlying blocker.

Policy should specify:

- Maximum lock wait time.
- Maximum total operation duration.
- Whether retries are allowed and after what backoff.
- Whether the entire migration can retry or state must be checked first.
- Whether a timeout leaves a partially created object.
- Who decides to continue, abort, or reschedule.

Never blindly retry DDL that may have created partial structures. Before retrying, inspect the catalog, index validity, operation state, and prior logs.

For non-idempotent or side-effecting operations, migration scripts should inspect current state before executing. Avoid relying on `IF NOT EXISTS` as a complete guarantee if an existing index definition might differ from the target definition.

## 19. Rollback and Forward Recovery

DDL rollback depends on the engine and operation type. Some DDL is transactional; concurrent/online operations have restrictions; data-modifying migrations cannot be trivially reversed.

### Failed Index Build

- Check whether the index exists and whether it is valid.
- Identify the cause: duplicate key, lock timeout, disk full, cancellation, or replica/resource issue.
- Clean up invalid indexes or partial objects per engine guidance.
- Retry only after confirming no prior operation remains and resource budgets allow.

### Schema Changes Already Used by Applications

If new application code has already written data into a new column, dropping that column to roll back can lose data. Here, forward-fixing or rolling forward the schema is generally safer than destructive rollback.

Expand-contract keeps the old column intact during transition. If application rollback is needed, the old column remains available and data can be synchronized per your design.

### Migration History

Record:

- Migration ID and pre/post schema versions.
- Start/end timestamps and executing operator/automation.
- Executed SQL or migration artifact.
- Engine/version and online/lock settings.
- Results, errors, retries, and object state.
- Pre/during/post metrics and pause/resume decisions.

## 20. Example: Rolling Out Index Creation Under Load

Suppose an API frequently searches orders by tenant, status, and timestamp. The current query shows high logical reads and p95 exceeds target.

### Step 1: Confirm Evidence

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC
LIMIT 50;
```

Inspect query fingerprint, execution plan, actual rows, logical reads, sorting, and existing indexes. Confirm the query executes frequently enough and that a new index improves the access path.

### Step 2: Estimate Costs

- Table size and row count.
- Projected index size.
- Table write rate during the rollout window.
- Available temp/log free space.
- IOPS/throughput and replica capacity.
- Long-term impact on write throughput.

### Step 3: Choose Engine-Specific Execution

PostgreSQL can consider `CREATE INDEX CONCURRENTLY`; MySQL/InnoDB must confirm supported `ALGORITHM`/`LOCK`; SQL Server can consider `ONLINE = ON`, `MAXDOP`, and low-priority waits if applicable.

Never reuse one generic command across engines. Verify version, edition, index type, and constraints before running.

### Step 4: Execute and Monitor

- Run during a window with headroom.
- Monitor progress, lock waits, and blockers.
- Monitor CPU, memory, I/O, logs, temp space, and replica lag.
- Compare foreground p95/p99 against baseline.
- Abort or throttle if configured thresholds are hit.

### Step 5: Verify Benefits

- Index is valid and selectable by the optimizer.
- Query plan uses the intended access path.
- Logical reads and p95/p99 improve on representative workloads.
- Write latency and transaction throughput do not degrade excessively.
- Storage, backups, and replication stay within budget.

## 21. Example: Schema Change Using Expand-Contract

Suppose you need to replace `orders.customer_name` with `orders.customer_display_name`.

### Expand

```sql
ALTER TABLE orders
ADD COLUMN customer_display_name VARCHAR(200) NULL;
```

Adding a nullable column may be lightweight in some engines/versions, yet still verify lock and metadata behavior. Never assume this statement is always metadata-only.

Deploy application version A:

- Read the new column if populated; fall back to the old column.
- Write both columns within the same transaction.
- Keep the old column intact.

### Backfill

Run a key-range job committing per batch. Monitor rows updated, logs, locks, I/O, and replica lag. Ensure new requests write both columns so the backfill does not introduce race conditions.

### Switch

Deploy version B reading only the new column. Monitor errors, null counts, and consistency between columns. Stop dual-writing only once no old application/worker instances remain.

### Contract

After an observation period and dependency check, drop the old column in a separate migration. Check views, reports, ETL, triggers, and admin tools before dropping.

## 22. Multi-Node or Replica Migrations

In replicated systems, DDL may be applied or replayed on replicas per product mechanics. Large index DDL can generate heavy logs or slow down replica apply.

Check:

- Is DDL executed on primary only or per node?
- Do replicas receive schema changes via logs or require separate execution?
- Do any replicas run different versions/extensions?
- How much does apply lag grow during the build?
- Is replica read traffic affected?
- Could a failover happen mid-migration?
- After failover, what is the DDL and migration coordinator state?

Never assume a successful migration on primary means all replicas are ready. Verify schema versions and index validity on each node per system mechanics.

For sharded databases, limit how many shards run DDL concurrently. Running across all shards simultaneously can create cluster-wide CPU/I/O spikes and replication lag. Roll out in waves or canary shards, verify results, then proceed.

## 23. DDL on Sharded Systems

In a sharded system, one logical migration may run across dozens or hundreds of database nodes. Additional risks include:

- Divergent schema versions across shards.
- One slow or failed shard leaving the cluster partially migrated.
- DDL fan-out generating massive concurrent load.
- Query routers encountering mixed old and new schemas during transition.
- Uneven shard data sizes causing wide differences in build times.

Migration coordinators must:

- Track per-shard state.
- Limit concurrency in waves.
- Retry failed shards individually after checking state.
- Mark the cluster complete only once every shard reaches the target version.
- Keep applications schema-compatible throughout rollout.
- Provide dashboards for slow shards, lock waits, and resource usage.

Never use the fastest shard's completion time as the cluster ETA. The largest or hottest shard usually dictates total duration and risk.

## 24. Post-Migration Verification

DDL succeeding does not prove performance improved. Verify:

### Structural Correctness

- Index exists, is valid/usable, and matches the intended definition.
- Constraints are validated and enforced as required.
- Column type, nullability, defaults, and collation are correct.
- Schema version matches across applications, workers, shards, and replicas.

### Query Performance

- Does the optimizer pick the index when expected?
- Are estimated rows and actual rows reasonable?
- How did logical reads, physical reads, CPU, and elapsed time change?
- Did p50/p95/p99 of critical queries improve?
- Did other queries suffer plan regressions?

### Write and Operational Performance

- INSERT/UPDATE/DELETE throughput and commit latency.
- WAL/redo/log generation and backup duration.
- Storage latency, queues, and free space.
- Replication lag and apply throughput.
- Index size, buffer cache residency, and maintenance cost.

Run mixed read/write workloads. An index can speed up SELECTs while slowing the write path; the final verdict must balance the total workload.

## 25. Common Mistakes

- **Assuming online means lock-free.** Online DDL may still need metadata/schema locks at start or finish.
- **Watching only DDL duration.** Foreground p95/p99, logs, I/O, and replica lag show true impact.
- **Building indexes when storage is nearly full.** Temp space, logs, and the new index can exhaust disk.
- **Not checking for long transactions.** Sessions holding metadata locks can stall DDL or form blocking chains.
- **Maxing out parallelism.** Faster builds can saturate foreground CPU and I/O.
- **Using `CONCURRENTLY`, `ONLINE`, or `INPLACE` without reading version limits.** Options do not share identical semantics across engines.
- **Blindly retrying DDL.** Previous runs may have left invalid objects or active operations.
- **Backfilling an entire table in one transaction.** Logs, locks, rollback work, and replication lag can surge.
- **Making schema changes that immediately break older app versions.** Use expand-contract for multi-version compatibility.
- **Creating indexes without inspecting query plans.** New indexes may go unused or cost more in writes than they save in reads.
- **Checking only the primary.** Replicas or other shards may not have completed the migration.
- **Dropping indexes based on short-term usage.** You may remove an index needed by periodic jobs or constraints.

## 26. Pre-Flight Checklist for Creating Indexes/Altering Schemas Under Load

- [ ] Target query or business change objective is clear.
- [ ] Query fingerprint, execution plan, and baseline latency/reads are recorded.
- [ ] Engine, version, edition, and supported DDL features are verified.
- [ ] Lock modes and phases requiring metadata/schema locks are known.
- [ ] Long transactions, blockers, and idle-in-transaction sessions are checked.
- [ ] Index size, temp space, log/WAL/redo, and free disk are estimated.
- [ ] CPU, memory, IOPS, throughput, and replica budgets are defined.
- [ ] Appropriate online/concurrent algorithm is chosen with limits understood.
- [ ] Lock timeout, statement timeout, and stop conditions are set.
- [ ] Plan exists for invalid indexes or failed DDL.
- [ ] Migration is compatible with running application versions.
- [ ] Backfill uses batch sizing, checkpoints, idempotency, and resumability.
- [ ] DDL on replicas/shards has ordering and concurrency limits.
- [ ] Metrics monitor progress, locks, latency, logs, I/O, and replication.
- [ ] Backup/recovery plan and accountable owner are confirmed.
- [ ] Query read benefits and write costs are verified post-migration.

## Conclusion

Creating indexes or altering schemas under load must be treated as a migration with concrete costs and lock states. Online/concurrent DDL can keep most reads and writes flowing, yet still acquires metadata locks during certain phases while consuming CPU, RAM, I/O, logs, temp space, and replication capacity. PostgreSQL, MySQL/InnoDB, and SQL Server differ in mechanisms and limitations; verify exact version, operation type, and failure behavior. Base index choices on execution plans and query workloads, roll out schema changes via expand-contract, batch backfills, cap resource consumption, and monitor p95/p99, lock waits, logs, storage, and replica lag. Finally, confirm both read benefits and write costs plus application compatibility before closing the migration.
