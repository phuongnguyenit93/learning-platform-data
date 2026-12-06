# Data Locks, Execution Duration, and Impact of Schema Change Operations

A database change may consist of a single command to add a column, create an index, or change a data type, yet its impact can be far greater than the command's execution time in a test environment. When a DDL operation requires table locks, data scans, or table rewrites, in-flight requests may have to wait; connection pools can be exhausted; replication lag can spike; and a long-running migration can stall an application rollout.

Within the deployment lifecycle of **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, migrations must be evaluated as operational changes that directly affect traffic and availability. Teams must understand the lock types the database acquires, how long the operation may occupy resources, how the migration interacts with open transactions, and compatibility between the old schema and new code. A safe plan anticipates impact, bounds wait times, observes progress during execution, and prepares a response if the operation stops progressing.

## 1. Why Can Schema Changes Affect Running Applications?

Databases are typically accessed concurrently by multiple application replicas. When a migration modifies a table or index structure, the database may need to acquire locks to protect metadata and data consistency. While locks are held, other queries may be blocked, forced to wait, or unable to perform corresponding operations.

Even operations labeled "online" may require brief locks at the start or end, consume CPU and I/O, place load on replication, or alter query execution plans. Online does not mean zero impact.

Common scenarios:

- An `ALTER TABLE` waits for an active transaction using the table to finish.
- A data type change must scan or rewrite most of the table.
- Index creation consumes CPU and I/O, slowing down business queries.
- A backfill updates millions of rows, increasing WAL/binlog volume, dead tuples, or replication lag.
- A migration holds a transaction open too long, delaying vacuuming, purging, or old row-version cleanup.
- Metadata locks cause incoming queries to queue behind a waiting DDL statement.

Therefore, migration duration is not merely the command's active execution time. Account for lock wait time, execution time, generated load, and the time required for the system to return to steady state.

## 2. Distinguishing Lock Types in Databases

Databases use locks to coordinate concurrent access and ensure operations do not observe invalid data or structures. Exact names and granularities vary across database management systems, but several conceptual groups exist:

- **Row-level locks:** lock one or a set of rows, commonly acquired during `UPDATE`, `DELETE`, or `SELECT ... FOR UPDATE`.
- **Page-level locks:** lock a data page or storage structure; usage varies by engine.
- **Table-level locks:** lock at the table scope, potentially blocking certain read or write operations.
- **Metadata/schema locks:** protect table, column, index, and metadata definitions while structures are being used or altered.
- **Advisory locks:** locks used by applications or migration tools to coordinate work; the database does not automatically apply them to normal business queries.

Never assume a given DDL statement takes the exact same lock type across all databases. PostgreSQL, MySQL/InnoDB, SQL Server, and managed database services have distinct locking mechanisms, concurrency levels, and limitations. Check documentation for the exact engine version and test against production-like data structures.

Locks may also be requested at multiple stages. A migration might wait for a lock before starting, hold locks while transforming, and require a stronger lock during finalization. Observing only execution time after lock acquisition misses the riskiest waiting phase.

## 3. Metadata Locks and Open Transactions

Some database engines use metadata locks to protect object definitions while queries or DDL operations reference them. For instance, MySQL uses metadata locking for tables. An open transaction holding a reference to a table can force a DDL statement to wait until that transaction finishes.

Importantly, a waiting DDL statement can affect subsequent queries. If an `ALTER TABLE` queues up waiting for a metadata lock, incoming queries may also queue behind it depending on the engine's locking mechanism and acquisition order. In that scenario, a previously unnoticed long-running transaction can turn into a bottleneck for the entire service.

Common causes of long-lived open transactions:

- An application opens a transaction before calling an external service and commits afterward.
- A code path forgets to commit or roll back on exception.
- A batch job holds a single transaction open throughout large-scale processing.
- A connection returns to the pool with an unclosed transaction.
- A query hangs or waits on another lock for an extended period.

To reduce risk, keep transactions short and avoid wrapping unnecessary network calls inside them. Before running a migration, inspect the longest-running transactions, `idle in transaction` sessions, and existing locks. When DDL is blocked, identify the blocker instead of merely increasing timeouts.

## 4. Lock Waits, Deadlocks, and Wait Times

**Lock wait** occurs when an operation needs a lock held by another transaction or operation. Requests wait until the lock is released or a timeout fires.

**Deadlock** occurs when transactions wait on each other in a cycle. Databases typically detect deadlocks and abort one transaction to break the cycle. Applications or migration tools must handle this appropriately, retrying if the operation is safe and bounded.

Lock wait time must be controlled separately from total execution time. A DDL command can wait indefinitely before making any change; without a lock timeout, it can hold up the queue and disrupt traffic.

Useful principles:

1. Set a short, intentional lock timeout for operations needing strong locks.
2. If the lock cannot be acquired within the allowed window, abort the migration and retry at an appropriate time.
3. Set a statement timeout or overall deadline so operations never run indefinitely.
4. Inspect blockers and wait events to locate lock-holding transactions.
5. Avoid tight automatic retry loops that add further lock pressure.

Timeouts are protective guardrails, not blocker fixes. If a lock-holding transaction remains open, the migration will continue failing until the root cause is resolved.

## 5. DDL Can Be Fast, Slow, or Require Data Rewrites

DDL impact depends on the engine, version, data types, table size, indexes, and execution options. Some changes update metadata only; some scan existing data; others build a new structure and copy or rewrite most of the table.

Example operations:

| Operation | Potential Work Generated | Risks to Evaluate |
|---|---|---|
| Adding a nullable column | May update metadata only in some engines/versions | Brief metadata lock, application behavior changes |
| Adding a column with a default | May update metadata or rewrite data depending on engine and version | Execution time and I/O vary widely across versions |
| Changing a data type | May require scanning or rewriting the table | Locks, temporary space, duration, and rollback |
| Dropping a column | May update metadata or require physical work depending on engine | Old applications may still access the column |
| Creating an index | Scans data and writes new index structures | CPU, I/O, locks, and replication load |
| Adding a constraint | May require validating existing data | Table scans, data violations, locks during validation |

Never write in a runbook that "`ALTER TABLE` is always fast" or "adding a column never locks". Behavior changes across versions of PostgreSQL, MySQL, SQL Server, and cloud services. Verify documentation for the exact engine, DDL options, and real data size.

## 6. Online DDL and Its Limits

Some databases offer ways to execute DDL with lower access-blocking impact. For example, PostgreSQL provides `CREATE INDEX CONCURRENTLY` to build indexes while permitting normal writes; MySQL/InnoDB supports algorithm and lock modes for certain `ALTER TABLE` operations; SQL Server offers online index operations depending on edition and index type.

These mechanisms have limitations:

- Not all change types support online execution.
- Brief locks may still be required at the start or end.
- Execution may take longer because both old and new structures are maintained concurrently.
- Heavy I/O, CPU, and transaction log load can still occur.
- Operations can fail due to concurrent transactions or data conditions.
- Certain online operations are restricted by database edition, index type, or service version.

Therefore, before choosing online DDL, confirm the engine genuinely supports that specific operation, understand lock modes at every stage, and test on representative data sizes. Online DDL reduces certain disruptions but does not eliminate capacity, observability, and recovery planning requirements.

## 7. Index Creation Can Affect Production Load

Indexes speed up read queries, yet building them can consume significant resources. The database must read data, sort or construct index structures, and flush results to storage. On large tables, this takes time and can increase business query latency.

In PostgreSQL, `CREATE INDEX CONCURRENTLY` avoids regular write locks for most of the build, but performs multiple table scans and can leave an `INVALID` index behind if it fails. It also cannot run inside a standard transaction block. Inspect index state and clean up failed indexes before retrying.

In MySQL, online behavior depends on the operation, engine, and `ALGORITHM`/`LOCK` clauses. Do not blindly append `LOCK=NONE` assuming any change is supported; the engine may reject it or select another algorithm depending on configuration.

Before creating an index, the team should:

- Verify which queries and columns need indexing using execution plans.
- Check for duplicate or unused indexes.
- Estimate index size and required temporary disk space.
- Choose the online/concurrent method suited to the engine.
- Monitor CPU, I/O, latency, transaction logs, and replication lag.
- Verify the index is `VALID`/usable before the application depends on it.

Unnecessary indexes carry ongoing overhead: every `INSERT`, `UPDATE`, or `DELETE` must maintain the extra index structure. Create indexes based on clear query needs rather than guesswork.

## 8. Long Transactions and Large Migrations

A large transaction can hold locks longer, increase log volume, and force the database to retain older row versions longer. In PostgreSQL, long transactions can block `VACUUM` from reclaiming dead tuples; in MySQL/InnoDB, long transactions retain undo history and impede purging. Specific internals differ, yet the rule holds: the longer a transaction runs, the harder its cost and blast radius are to control.

For example, updating tens of millions of rows in a single transaction can:

- Hold row locks across many rows for a long duration.
- Generate massive WAL or binlog traffic.
- Increase replication lag.
- Bloat undo space or dead tuples.
- Make transaction rollback very slow if a failure occurs near the end.
- Interfere with maintenance operations or other queries.

For large backfills, process in bounded batches, commit incrementally, and support resuming from checkpoints. Size batches according to live load rather than making them overly large just to reduce loop iterations.

## 9. Batched Backfills and Resumability

Backfilling updates legacy data to match new structures or logic. Instead of updating the entire table in one transaction, divide the data into small groups.

For instance, assume the `orders` table has a new column to populate from existing data. A batched workflow can:

1. Select an unprocessed primary-key range.
2. Update rows within that range.
3. Commit the batch.
4. Record the checkpoint or completed key range.
5. Sleep or throttle down if latency or replication lag exceeds thresholds.
6. Repeat until no matching rows remain.

Illustrative SQL example using ID ranges:

~~~sql
UPDATE orders
SET normalized_status = status
WHERE id > :last_id
  AND id <= :next_id
  AND normalized_status IS NULL;
~~~

This is a high-level example; pagination and row locking must be adapted to the database, indexes, key order, and actual data. Avoid large `OFFSET` pagination on big tables if it forces the database to scan and discard many rows per batch.

Batches should have these properties:

- **Idempotent:** re-runs do not corrupt data or multiply side effects.
- **Resumable:** can continue from a checkpoint after the job stops.
- **Bounded:** limits row count, duration, or resource consumption per batch.
- **Observable:** logs progress, throughput, errors, and execution time.
- **Throttled:** slows down when system load rises.

When updating concurrently with live traffic, handle race conditions. A row may be modified by the application while backfill reads it. Define the authoritative source, use safe update guards, or maintain bidirectional synchronization during transition.

## 10. Replication Lag and Transaction Logs

In systems with read replicas or standbys, large data changes increase the log volume that must be shipped and replayed. When the primary generates WAL/binlogs faster than replicas can apply them, replication lag grows.

Consequences can include:

- Read queries routed to replicas return stale data longer.
- Failover becomes unpredictable because replicas are behind.
- Log storage fills up if replicas or log consumers lag behind.
- Backups or CDC pipelines fall behind.
- Applications performing read-after-write via replicas see un-updated data.

Before a large migration, identify which replicas serve queries, the maximum acceptable lag, and how the system responds if lag breaches thresholds. Monitor lag continuously during execution and throttle backfills as needed.

Never monitor primary CPU alone. A migration can run smoothly on the primary while falling replicas degrade read services or recovery readiness.

## 11. Disk Space and Temporary Resources

Rewriting a table or creating an index can require extra disk space to hold the new structure before the old one is freed. Transaction logs, temp files, sort files, snapshots, and backups can also expand disk consumption simultaneously.

Running out of disk mid-migration can leave the database unable to finish the operation or write further transactions. Recovery can be far more complex than stopping a standard application command.

Before executing, estimate:

- Current table and index sizes.
- Expected size of the new structure.
- Temporary space needed for the operation.
- Generated WAL/binlogs or transaction logs.
- Normal data growth during the migration window.
- Backup, snapshot, and retention space overhead.

Base estimates on measurements or tests against a representative data copy. Do not assume a new index is always a fixed percentage of table size, as it varies with data types, selectivity, fill factor, compression, and engine.

## 12. Expand–Migrate–Contract Reduces Schema-Change Risk

For applications that must stay online during deployments, schema changes should be split into compatible steps:

1. **Expand:** add new structures in a way that keeps old code working—e.g., adding nullable columns or new tables.
2. **Deploy:** roll out code capable of reading old and new data; do not remove old structures yet.
3. **Migrate:** backfill legacy data in batches and verify results.
4. **Switch:** shift read/write paths to the new structure, optionally via feature flags or cohorts.
5. **Observe:** monitor errors, missing data, discrepancies, and database load.
6. **Contract:** drop old columns, indexes, or tables only once no versions or consumers depend on them.

For example, to rename `full_name` to `display_name`, do not rename the column while deploying new code if old versions still query `full_name`. Add `display_name`, deploy code reading both and writing per transition policy, backfill data, switch queries, and drop `full_name` in a later release.

Expand–migrate–contract does not automatically make every migration lock-free. It breaks impact into smaller, more observable, and compatible steps. Each step still requires evaluating locks, duration, storage, and rollback options.

## 13. Running Migrations Alongside Rolling Deployments

When pipelines deploy code and run migrations together, enforce strict ordering. Some changes require the new schema before new code starts; others require deploying compatible code before running the migration.

A workflow can include:

- Running preflight checks to confirm the target database, schema, and current version.
- Checking whether the migration is already applied to prevent unintended re-runs.
- Applying additive changes compatible with old code.
- Deploying new code via rolling update.
- Running backfills independently or as bounded jobs.
- Verifying data and application behavior.
- Executing the contract step only in a later release after the rollback window closes.

Do not let every replica run the same migration on startup unless coordinated for concurrency. Use a dedicated migration job, advisory locks, or tool-provided serialization. Note that such locks only guard jobs sharing the same mechanism—they do not block manual commands or unrelated tools.

Migrations should maintain clear version history and status. However, a recorded successful migration does not substitute for actual data verification; a job might succeed yet update only a subset if migration logic is batched.

## 14. Lock Timeouts and Statement Timeouts: Practical Example

In PostgreSQL, lock wait times and statement execution times can be bounded at the session or transaction level:

~~~sql
SET lock_timeout = '3s';
SET statement_timeout = '15min';

ALTER TABLE orders
ADD COLUMN delivery_note text;
~~~

These values are illustrative only. Appropriate durations must fit the engine, table size, and change window. If the lock cannot be acquired within three seconds, the statement aborts instead of waiting and backing up the query queue. `statement_timeout` bounds total execution time per PostgreSQL semantics.

In MySQL, mechanisms like `lock_wait_timeout` apply to metadata locks alongside statement or transaction timeouts depending on version. Distinguish metadata lock waits from InnoDB row lock waits; they are different wait types and do not necessarily share the same configuration parameter.

Never copy commands or parameters verbatim across database engines. Check documentation for the exact running version, verify session vs. global scope, and test timeout behavior in an equivalent environment.

## 15. Observing Locks and Migration Progress

Migrations require visibility before, during, and after execution. Reading only "migration started" and "migration completed" logs is insufficient to understand impact.

Monitor:

- Start time, lock wait time, and execution duration.
- Blocking sessions and blocked sessions.
- Lock modes or wait events exposed by the engine.
- Rows processed, current batch, and backfill throughput.
- CPU, memory, disk I/O, and temporary space.
- Transaction logs, WAL/binlogs, and replication lag.
- Application query latency, connection pool utilization, and timeout rates.
- Deadlocks, lock timeouts, and constraint violations.
- Index build progress or post-creation index status.

In PostgreSQL, views like `pg_stat_activity`, `pg_locks`, and progress-reporting views help diagnose issues. In MySQL, Performance Schema, `metadata_locks`, process lists, and InnoDB status provide visibility. Exact view and column names depend on version.

Dashboards should distinguish migration load from business load. Tagging logs with a migration ID or job identity helps operators trace which queries belong to the data change. Never log sensitive data or secrets in SQL logs.

## 16. Is Stopping or Canceling a Migration Safe?

Canceling a migration command does not guarantee the database returns to its initial state. Rollback behavior depends on the engine, DDL type, transaction boundaries, and operation progress.

Some DDL statements in PostgreSQL can run inside transactions and roll back with the transaction; others like `CREATE INDEX CONCURRENTLY` cannot run inside standard transaction blocks. In MySQL, many DDL statements perform implicit commits or atomic DDL within version-specific limits; never assume DDL can be undone via `ROLLBACK` like a standard `UPDATE`.

Before running, determine:

- Is the DDL transactional on the current engine and version?
- If the client disconnects, does the database continue running the operation?
- Which command cancels it, and what state remains afterward?
- If an index or intermediate table is partially built, how is it identified and cleaned up?
- If a backfill stops midway, do checkpoints allow safe resumption?
- If the schema changed while the application has not deployed, will the current version keep running?

For non-rollbackable operations, recovery may require compensating migrations, cleaning up intermediate structures after verification, or forward fixes. Never delete objects immediately upon job failure; first inspect what the database actually completed.

## 17. Planning the Change Window and Abort Criteria

A high-impact migration needs an operational plan:

1. **Pre-assessment:** data size, dependent queries, required locks, storage, and estimated duration.
2. **Testing:** execute on a representative data copy; measure timing, locks, and load.
3. **Window selection:** avoid peak traffic or critical business batches if contention is possible.
4. **Recovery prep:** appropriate backups, checkpoints, compensating migrations, or forward fixes.
5. **Thresholds:** lock waits, query latency, replication lag, disk usage, and connection pools.
6. **Monitored execution:** assigned owners and explicit abort criteria.
7. **Verification:** check schema, row counts, constraints, indexes, and application behavior.
8. **Closure:** record outcomes, actual duration, and lessons learned.

Abort criteria must be defined upfront. Examples: replication lag stays above threshold continuously, disk free space drops below safe levels, business latency spikes sharply, or the migration fails to acquire a lock before its deadline. When abort criteria trigger, know whether the operation can be safely canceled or must be allowed to finish; decisions should not rely solely on a single noisy alert.

## 18. Example: Adding an Index to a Large `orders` Table

An order API service needs an index on `created_at` to speed up reporting queries. The `orders` table has tens of millions of rows and receives continuous `INSERT` traffic.

**Before execution:** the team checks query plans to confirm the index is needed, estimates storage, inspects long-running transactions, captures baseline replication lag, and tests index creation on an equivalent data copy. They select the online/concurrent method supported by the engine.

**During execution:** the migration uses an appropriate lock timeout while monitoring CPU, I/O, disk, latency, and replication lag. If the database overloads or replicas fall too far behind, the team can abort or throttle using verified procedures for that operation.

**After execution:** the team verifies the index exists and is valid, checks query plans to see whether queries use it appropriately, compares query latency, and confirms replication has caught up. If index creation failed, the team checks object state before retrying to avoid duplicate or invalid indexes.

This example illustrates that adding an index impacts resources and write paths even though it does not directly change business logic. Checking only that DDL returned success is not enough.

## 19. Lock and Migration Duration Assessment Checklist

Before applying DDL or backfills to production, teams can verify:

- [ ] Database engine, version, and corresponding DDL behavior are verified.
- [ ] Lock types and stages needing strong locks are known.
- [ ] Long transactions, `idle in transaction` sessions, and blockers are checked.
- [ ] Evaluated whether the operation rewrites tables, scans data, or allocates temp structures.
- [ ] Online/concurrent support and exact engine limitations are verified.
- [ ] Lock timeout, statement timeout, and overall deadline are intentionally configured.
- [ ] Backfills are batched, idempotent, resumable, and throttled.
- [ ] WAL/binlog, replication lag, disk space, and temporary space are accounted for.
- [ ] Confirmed old and new applications are compatible with intermediate schema states.
- [ ] Migration job is serialized rather than allowing multiple replicas to run DDL concurrently.
- [ ] Metrics and logs expose blockers, wait times, progress, and database load.
- [ ] Clarified whether DDL can roll back or requires a forward fix/compensating migration.
- [ ] Abort thresholds and responsible owners are assigned for the change window.
- [ ] Post-migration verification covers schema, data, indexes, constraints, and application behavior.

Schema changes can impact production through locks, wait queues, data rewrites, and resource load. Teams must accurately assess database engine behavior, keep transactions short, configure timeouts, batch backfills, and watch replication and storage. When migrations run as compatible steps with explicit abort criteria and post-run verification, data changes cause fewer surprises and coordinate smoothly with application rollouts.
