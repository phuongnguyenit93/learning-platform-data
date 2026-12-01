# Diagnosing Lock Contention and Tuning Transaction Size

A system can still have spare CPU and storage capacity while requests remain slow because transactions are waiting on locks held by other transactions. When multiple workers concurrently update overlapping records, long lock-hold times, inconsistent access ordering, or transactions touching too many rows can drive up blocking and deadlocks. Increasing connection counts or worker threads can sometimes worsen the situation because more transactions contend for the same set of resources.

In the **DATABASE_PERFORMANCE** module, database performance optimization is grounded in workload measurement, execution plans, statistics, and data access mechanisms. The **Capstone Practice** chapter connects measurement techniques, execution plan analysis, data access design, and contention handling in realistic workloads. This lesson focuses on diagnosing lock contention, locating blockers and deadlocks, identifying why locks are held too long, and tuning transaction and batch sizes to improve throughput while preserving business integrity.

After this lesson, learners will be able to:

- Distinguish blocking, deadlocks, lock timeouts, and other resource contention.
- Read blocking chains, identifying the blocking session, waiting session, and lock-holding statements.
- Collect wait events, lock resources, transaction ages, execution plans, and runtime metrics.
- Explain the effects of isolation levels, access paths, indexes, and update ordering.
- Identify overly long transactions, oversized batches, hot rows, and wide lock footprints.
- Choose batch sizes based on lock-hold duration, log volume, rollback cost, memory, and throughput.
- Split long processing into smaller checkpointed transactions when business rules allow.
- Prevent deadlocks using consistent access ordering and bounded retries.
- Select appropriate timeouts, concurrency limits, and admission controls.
- Verify changes using representative workloads, data correctness checks, and metrics including p95/p99, lock waits, deadlocks, logs, and throughput.

## 1. Locks and Lock Contention in Database Workloads

### 1.1. Why does a DBMS need locks?

When multiple transactions read and write the same data, the DBMS must coordinate them so concurrent operations do not violate consistency. Specific mechanisms differ across engines, yet locks typically protect rows, pages, tables, metadata, or logical resources for a period of time.

For example, two transactions both decrement inventory for a product. If both read the same quantity and overwrite based on the stale value, an update can be lost. The DBMS uses locks or another concurrency control mechanism to serialize the conflicting parts.

Locks are not inherently a problem. A short transaction holding a lock for a tiny fraction of a second usually creates negligible waits. Contention emerges when multiple transactions target the same resource and lock-hold times are long enough to build queues.

### 1.2. Common lock types

Names and granularities vary by DBMS, but you may encounter:

- **Row/key lock:** protects a single row or index key.
- **Page lock:** protects a page containing multiple rows.
- **Table lock:** protects a broad table scope.
- **Range/predicate lock:** protects a key range or search predicate to prevent phantoms under certain isolation semantics.
- **Metadata/schema lock:** protects structural or metadata changes.
- **Intent lock:** signals a transaction's intent to acquire locks at a lower granularity.
- **Advisory/application lock:** logical lock provided by the application or DBMS, not necessarily tied to a specific row.

Never assume every engine locks at the same granularity. PostgreSQL typically uses row-level tuple locks alongside MVCC for data, yet still has table-level locks and internal locks. SQL Server has key, page, and object locks and supports lock escalation. InnoDB uses record, gap, and next-key locks depending on isolation level and access path. Oracle uses row-level locks alongside associated table/metadata locks.

### 1.3. What is blocking?

Blocking occurs when one transaction cannot proceed because a resource it needs is held by another transaction.

Example:

~~~sql
-- Transaction A
BEGIN;
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 42;
-- Not COMMITted yet, so the write lock remains held.

-- Transaction B
BEGIN;
UPDATE accounts
SET balance = balance + 100
WHERE account_id = 42;
-- Must wait for Transaction A.
~~~

Transaction A is the blocker; Transaction B is the waiter. Once A commits or rolls back, B can proceed. If A stalls while calling an external service or waiting on user input, B may wait for a very long time.

### 1.4. Blocking chains

A blocking chain forms when one session waits on another session, which in turn waits on a third session.

~~~text
Session C  -- waits for --> Session B
Session B  -- waits for --> Session A
Session A  -- holds lock --> Resource R
~~~

Session A is the root blocker in the chain. Dealing only with waiter C will not fix the root cause while A keeps holding the lock. When investigating, locate the root blocker and its transaction age, not merely the session with the longest wait time.

The root blocker is not necessarily burning CPU. It may be `idle in transaction`, having finished its statement without committing, or waiting on the application to send the next command.

### 1.5. How deadlocks differ from blocking

A deadlock occurs when transactions form a cycle of waiting on one another; none can proceed unless one transaction is aborted or a deadlock breaker intervenes.

~~~text
Transaction A holds lock on row 1, waits for row 2
Transaction B holds lock on row 2, waits for row 1

A -> B -> A
~~~

The DBMS typically detects the cycle and picks one transaction as a victim to roll back. Deadlocks usually resolve faster than prolonged blocking, yet retries and rollbacks still incur overhead, application errors, and latency spikes.

### 1.6. Lock timeouts and deadlock victims

- **Lock timeout:** a request waits for a lock past the configured threshold and is canceled or returns an error.
- **Deadlock victim:** the DBMS picks one transaction in a cycle to roll back to break the deadlock.
- **Statement timeout:** a statement exceeds its allowed execution time; the cause may be a lock wait or slow execution.
- **Transaction timeout:** caps transaction lifetime at the framework or engine level if supported.

Timeouts do not fix the root cause of contention. Raising timeouts can make requests wait longer and hold resources longer. Lowering timeouts too aggressively can trigger false errors under normal load.

## 2. How Transactions Acquire and Hold Locks

### 2.1. When locks are acquired

Lock acquisition timing depends on statement type, isolation level, engine, and access path. An `UPDATE` typically locates matching rows and locks them for writing. A plain `SELECT` may read via MVCC without blocking writers in some engines, whereas `SELECT FOR UPDATE` or locking isolation semantics acquire locks.

A `SELECT` is not always completely lock-free. It may acquire metadata locks, predicate/range locks, table locks, or locks enforcing serializable semantics. Consult the behavior of your specific DBMS and isolation level.

### 2.2. Locks are usually held until transaction end

For many write locks, only `COMMIT` or `ROLLBACK` releases the lock. Consequently, lock-hold duration can far exceed the execution time of the SQL statement that acquired the lock.

For instance, an application opens a transaction, updates a row, calls an HTTP service, writes synchronous logs to another system, waits for user confirmation, and finally commits. Even though the `UPDATE` took 5 ms, the transaction may hold the lock for tens of seconds. Shorten the interval between the first lock acquisition and commit/rollback.

### 2.3. Transaction duration vs. lock duration

These two related concepts are not always identical:

- Transaction duration: from transaction start until commit/rollback.
- Lock duration: the interval a specific lock is held.

A read-only transaction might not hold row locks long in an MVCC engine, yet still holds a snapshot or other resources. A write transaction might acquire locks only after doing prior work. Therefore, monitor both transaction age and lock wait/lock duration where tooling exposes them.

### 2.4. Isolation level affects scope and wait times

The isolation level governs how transactions observe other transactions' changes and which anomalies are prevented.

| Isolation | General Behavior | Impact to Watch |
|---|---|---|
| Read uncommitted | May read uncommitted data in supporting engines | Risk of dirty reads |
| Read committed | Reads only committed data per engine semantics | May use multiple snapshots or read locks depending on engine |
| Repeatable read | Preserves read stability per engine semantics | May widen locks/ranges or retain snapshots longer |
| Serializable | Prevents non-serializable schedules | May increase blocking, predicate locks, or serialization failures |

Never assume an isolation level name produces identical behavior across all DBMSs. PostgreSQL uses MVCC and specific semantics for `REPEATABLE READ`/`SERIALIZABLE`; SQL Server supports lock-based or row-versioning modes; InnoDB combines MVCC with record/gap/next-key locks depending on isolation; Oracle has its own consistent read and serializable semantics.

Do not lower isolation solely to reduce lock waits without analyzing what business anomalies could arise.

### 2.5. Access paths determine lock footprint

An `UPDATE` whose predicate lacks a suitable index may have to scan many rows to find the few rows needing modification. Along the way, the engine may inspect or lock a wider range, hold resources longer, and raise contention risk.

Example:

~~~sql
UPDATE orders
SET status = 'CANCELLED'
WHERE account_id = 42
  AND order_id = 9001;
~~~

If an index exists on `(account_id, order_id)` and uniquely identifies one row, the DBMS can seek straight to the target. Without a matching access path, the query may scan many rows. Exact locking impact depends on engine and isolation, yet prolonged searches always keep transactions holding resources longer.

### 2.6. Lock escalation and coarse-grained locks

Some DBMSs convert many fine-grained locks into coarser locks to cut lock-management overhead. SQL Server features lock escalation; other engines behave differently, so do not generalize this concept blindly.

When escalation occurs, a transaction may block operations targeting completely different rows. Inspect lock escalation events, lock counts, target objects, and engine thresholds. Do not disable escalation globally for a single query, as lock memory can surge sharply.

## 3. Identifying Causes of Contention

### 3.1. Overly long transactions

Symptoms:

- Root blocker has a high transaction age.
- Session is `idle in transaction` or sleeping while keeping a transaction open.
- A business operation holds a transaction open while calling APIs, sending emails, or waiting on files.
- A batch processes thousands or millions of rows before committing.
- Lock waits spike during scheduled jobs or imports/exports.

Remediation usually involves shortening transactions, moving non-DB work outside transactions, or splitting jobs into checkpointed batches where business rules allow.

### 3.2. Hot rows or hot keys

A hot row is a row updated concurrently by many transactions. For example, every request increments a global counter or decrements inventory for a best-selling item.

Even if each transaction touches just one row and runs fast, throughput on a hot row is capped by serialized updates on that single resource.

Mitigations may include:

- Reducing counter update frequency via batching or aggregation.
- Sharding counters into multiple buckets and summing on read if semantics allow.
- Using queues to pace operations on a single entity.
- Designing batched inventory reservations or allocations.
- Shrinking critical sections and avoiding unnecessary reads/writes inside the transaction.

Never shard balances or inventory if splitting breaks business invariants or permits overselling.

### 3.3. Accessing multiple rows in inconsistent order

If transaction A locks row 10 then row 20, while transaction B locks row 20 then row 10, deadlocks can occur.

Consistent lock ordering eliminates cycles:

~~~text
Rule:
  lock 10 -> lock 20

Every transaction updating this group of rows follows ascending order.
~~~

This rule must be enforced across all code paths updating the same entities, including triggers, cascades, and stored procedures.

### 3.4. Missing indexes or broad predicates

`UPDATE`/`DELETE` with unselective predicates can touch many rows. Without an appropriate index, the engine scans wide ranges, extending transactions and multiplying contended resources.

Check:

- Actual execution plan.
- Estimated vs. actual rows.
- Index seeks/scans and pages read.
- Whether predicates contain functions or implicit conversions.
- Whether indexes have the right column order.
- Whether the query updates more rows than intended.
- Whether triggers/cascades widen the modification scope.

Adding an index can speed up locating rows while adding write, storage, and maintenance costs. Measure both read and write paths.

### 3.5. Foreign keys, cascades, and triggers

An `UPDATE`/`DELETE` can trigger foreign key checks, cascades, or triggers. The application may think only one table is touched, while the DBMS accesses additional tables and locks extra resources.

When tracing, inspect all statements/transactions, triggers, cascades, and indexes on foreign key columns. Missing indexes on child tables can make referential integrity checks expensive depending on the engine.

### 3.6. Long-running reads and snapshot retention

In MVCC engines, long-running read transactions can pin old snapshots and prevent old row versions from being reclaimed. This is not identical to blocking row locks in every engine, yet creates operational pressure:

- PostgreSQL: old snapshots pin `xmin` and block vacuum from removing dead tuples.
- MySQL InnoDB: long read views retain undo history needed for consistent reads and slow down purge.
- Oracle: consistent reads depend on undo; long reads risk `snapshot too old` if undo is overwritten.
- SQL Server: row versioning retains versions in the version store longer; lock-based isolation can create blocking depending on queries.

Distinguish lock waits from snapshot/version retention. Do not conclude a long-running read is holding row locks if the engine uses MVCC.

### 3.7. Not every wait is lock contention

Waits can originate from CPU scheduling, storage I/O, log flushes, memory grants, latches/mutexes, network/sockets, parallel exchange, or application locks. Wait/event names vary by DBMS. Cross-reference wait resources with session states and transactions; a slow query does not automatically mean lock contention.

## 4. Workflow for Diagnosing Blocking and Deadlocks

### 4.1. Collect evidence before terminating sessions

While an incident is happening, capture:

- Timestamp and wait duration.
- Waiter session/request.
- Blocker session/transaction.
- Lock resource and lock mode.
- Currently executing SQL or most recent statement of the blocker.
- Transaction start time and session state.
- Isolation level.
- Query plan and actual rows if available.
- Number of affected rows.
- Application name, request ID, or job ID if present.
- Deadlock graph or deadlock event if one occurred.

If you kill the blocker immediately, evidence may vanish and rolling back a huge transaction can trigger heavy I/O, log writes, and recovery delays. In production, session termination decisions must weigh business impact and rollback cost.

### 4.2. Finding the root blocker

A wait chain can have many waiters yet only one root blocker. Walk backward from a waiter to the session blocking it, continuing until you find a session not blocked by any other session.

The root blocker may be running a long `UPDATE`/`DELETE`, waiting on log flush or I/O while holding locks, sitting `idle in transaction`, waiting for the application's next command, running a batch transaction, or abandoned by an application.

Identify the owning application and request before intervening.

### 4.3. Distinguishing prolonged blocking from deadlocks

Prolonged blocking usually shows a single wait direction or linear chain. Deadlocks form cycles; the deadlock detector usually logs the victim and involved resources.

For deadlocks, obtain the deadlock graph to inspect participating transactions, contended resources/keys/pages/tables, lock modes held and requested, corresponding statements, operation ordering, isolation levels, and index access paths.

A log line naming only the deadlock victim is insufficient to fix the root cause. Analyze the full graph and map it to code paths.

### 4.4. Measuring lock wait ratio

You can track:

\[
LockWaitRatio =
\frac{TimeWaitingForLocks}
{TotalElapsedTime}
\]

This formula is only meaningful when measurement sources share the exact same time scope and do not double-count parallel waits. Also track wait duration histograms or percentiles, waiter counts, blocker counts, and transaction durations.

Additional metrics:

- Deadlocks per minute/hour.
- Lock timeout count.
- Blocked request count.
- Longest blocking duration.
- Root blocker transaction age.
- Lock escalation events if exposed by the engine.
- Throughput and p95/p99 during blocking windows.

### 4.5. Using targeted observation windows

Blocking can clear before coarse dashboard rollups capture it. Use sampling or event capture fast enough to record state when waits cross a threshold. Polling system catalogs too aggressively can add load.

Prefer native DBMS tools, event sessions, or tracing filtered by wait duration and query fingerprint. Set sensible retention and protect sensitive SQL/bind values.

## 5. Observability Tools by DBMS

View and column names vary by version. Run diagnostic queries only with authorized privileges; in production, consider the overhead of retrieving plans or querying catalogs.

### 5.1. PostgreSQL

Observation points:

- `pg_stat_activity`: session state, query, transaction start, and wait events.
- `pg_blocking_pids(pid)`: PIDs currently blocking a given backend.
- `pg_locks`: lock type, relation, transaction ID, mode, and `granted`.
- `pg_stat_statements`: query fingerprints and runtime statistics.
- `log_lock_waits` and `deadlock_timeout`: logs lock waits/deadlocks per configuration.

Example finding waiting sessions and blockers:

~~~sql
SELECT
    a.pid AS waiting_pid,
    a.usename AS waiting_user,
    a.application_name AS waiting_app,
    a.wait_event_type,
    a.wait_event,
    a.xact_start AS waiting_xact_start,
    a.query AS waiting_query,
    pg_blocking_pids(a.pid) AS blocking_pids
FROM pg_stat_activity AS a
WHERE a.wait_event_type = 'Lock';
~~~

Once a blocker PID is identified, inspect its row in `pg_stat_activity` for `xact_start`, `state`, `query_start`, `application_name`, and most recent query. A blocker `idle in transaction` may have no currently running query while still holding an open transaction.

PostgreSQL row locks are often represented via tuple/transaction state rather than appearing as simple row entries in `pg_locks`; therefore combine `pg_blocking_pids`, `pg_stat_activity`, and transaction metadata.

### 5.2. SQL Server

Observation points:

- `sys.dm_exec_requests`: active requests, `blocking_session_id`, wait type, and wait resource.
- `sys.dm_tran_locks`: lock resources and modes.
- `sys.dm_exec_sessions` and `sys.dm_exec_connections`: sessions and connections.
- `sys.dm_tran_session_transactions`: transactions mapped to sessions.
- Extended Events `xml_deadlock_report`: deadlock graphs.
- Query Store: runtime and plan history.

Example finding blocked requests:

~~~sql
SELECT
    r.session_id,
    r.blocking_session_id,
    r.status,
    r.wait_type,
    r.wait_time,
    r.wait_resource,
    r.command,
    s.host_name,
    s.program_name,
    t.text AS sql_text
FROM sys.dm_exec_requests AS r
JOIN sys.dm_exec_sessions AS s
  ON s.session_id = r.session_id
OUTER APPLY sys.dm_exec_sql_text(r.sql_handle) AS t
WHERE r.blocking_session_id <> 0;
~~~

This query shows waiter and blocker session IDs; query the blocker session, transaction, and SQL batch next. A session may have no active request yet still hold an open transaction. DMVs require appropriate permissions depending on version and configuration.

### 5.3. MySQL InnoDB

Observation points:

- `performance_schema.data_locks`: active locks.
- `performance_schema.data_lock_waits`: waiter/blocker relationships.
- `performance_schema.threads` and statement history: mapping threads to statements.
- `SHOW ENGINE INNODB STATUS`: transactions, latest detected deadlock, and InnoDB state.
- `information_schema.innodb_trx` on supported versions.
- Performance Schema statement digests: query workload.

Example viewing lock-wait relationships on versions supporting these Performance Schema tables:

~~~sql
SELECT
    w.REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx,
    w.BLOCKING_ENGINE_TRANSACTION_ID AS blocking_trx,
    r.OBJECT_SCHEMA,
    r.OBJECT_NAME,
    r.INDEX_NAME,
    r.LOCK_TYPE,
    r.LOCK_MODE AS waiting_lock_mode,
    b.LOCK_MODE AS blocking_lock_mode
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS r
  ON r.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS b
  ON b.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID;
~~~

Column names and availability vary by MySQL version. Verify actual schema and map transaction IDs to threads/sessions. InnoDB deadlock reports typically list involved transactions and index records; read both the statements and the indexes used.

### 5.4. Oracle Database

Observation points:

- `V$SESSION`: session, status, event, wait class, blocking session, and SQL ID.
- `V$LOCK`: lock type, ID, and modes held/requested.
- `DBA_BLOCKERS` and `DBA_WAITERS` if granted privileges.
- `V$TRANSACTION`: transaction state and start metadata.
- `V$SQL` and `DBMS_XPLAN`: SQL and execution plans.
- Trace/deadlock details in relevant diagnostic logs.

Example finding blocked sessions:

~~~sql
SELECT
    sid,
    serial#,
    username,
    status,
    event,
    wait_class,
    blocking_session,
    sql_id,
    prev_sql_id,
    seconds_in_wait
FROM V$SESSION
WHERE blocking_session IS NOT NULL;
~~~

Use `sid` and `serial#` to identify the session, then inspect active transactions and current/previous SQL. An idle session can still hold an uncommitted transaction. Catalog privileges are required; never assume application accounts can query dynamic performance views.

### 5.5. Quick comparison

| Objective | PostgreSQL | SQL Server | MySQL InnoDB | Oracle |
|---|---|---|---|---|
| Waiter/blocker | `pg_stat_activity`, `pg_blocking_pids` | DMVs, `blocking_session_id` | `data_lock_waits` | `V$SESSION`, `DBA_WAITERS` |
| Lock resource | `pg_locks` | `sys.dm_tran_locks` | `data_locks` | `V$LOCK` |
| Transaction age | `xact_start` | transaction DMVs | `innodb_trx` | `V$TRANSACTION` |
| Deadlock detail | server log | Extended Events | InnoDB status/error log | trace/diagnostic log |
| Query history | `pg_stat_statements` | Query Store | Performance Schema | `V$SQL`/AWR if licensed/permitted |

## 6. Tuning Transaction Size

### 6.1. What is transaction size?

Transaction size can be characterized by:

- Rows read and written.
- Statements inside the transaction.
- Locks or resources held.
- Transaction log generated.
- Memory and temporary workspace used.
- Elapsed time from first lock acquisition to commit/rollback.
- Rollback work if the transaction fails.

No single row count fits all workloads. 500 rows may be tiny on a simple table yet huge if each row fires multiple triggers, cascades, or index updates.

### 6.2. Overly large transactions

A large transaction can:

- Hold locks for a long time and cause blocking.
- Increase deadlock exposure by holding many resources simultaneously.
- Generate massive transaction logs.
- Take a long time to roll back on failure.
- Pin old snapshots/versions.
- Consume significant memory or temporary space.
- Lengthen recovery time and complicate retries.
- Trigger I/O bursts on commit or log flush.

Large transactions remain necessary when business rules require all changes to be atomic. Never split them arbitrarily if doing so exposes intermediate states or breaks invariants.

### 6.3. Overly small transactions

Committing too frequently also carries overhead:

- Many log flushes or commit round trips.
- Higher transaction begin/commit overhead.
- Fewer opportunities for batching and group commit.
- Potentially longer total job duration.
- Incomplete states if batch checkpoints are poorly designed.

The objective is finding a size small enough to bound lock duration and rollback cost while large enough to sustain reasonable throughput.

### 6.4. Distinguishing batch size from transaction size

Batch size is the number of rows processed in a group. Transaction size is the amount of work committed or rolled back together. These two values can match, though they do not have to.

For instance, an application might fetch 1,000 rows per batch to save memory while committing every 100 rows in its own transaction. Or a single business transaction must update three tables and 20 rows atomically even though the batch processes many orders.

Explicitly define batch boundaries, commit boundaries, and business transaction boundaries.

### 6.5. Choosing batch size via measurement

An experimental workflow:

1. Pick a small level as a baseline.
2. Run against representative data and workloads.
3. Record p50/p95/p99 transaction duration.
4. Record lock waits, deadlocks, rows/second, and log bytes.
5. Step up batch size incrementally.
6. Stop when throughput plateaus while lock duration, logs, or rollback costs climb sharply.
7. Repeat under target concurrency.
8. Select a size with safety headroom that satisfies SLOs.

For example, test 50, 100, 250, 500, and 1,000 rows per transaction. These numbers are purely illustrative; real optima depend on row width, indexes, triggers, storage, logging, and concurrency.

### 6.6. Defining time-based thresholds instead of row counts alone

A 100-row batch may take 20 ms on simple data and 8 seconds when triggers invoke complex logic. Therefore, enforce both row caps and time bounds:

- Maximum N rows per transaction.
- Target transaction duration under T.
- Cap on log bytes or payload size.
- Pause/throttle batches when lock waits exceed a threshold.
- Cap concurrent batch workers.

If target duration is exceeded, log the batch and analyze why rather than auto-committing mid-way through a business transaction requiring atomicity.

### 6.7. Minimizing work inside transactions

A solid pattern separates lock-free preparation from the critical section:

~~~text
Outside transaction:
  read files / call APIs / pure computations / validate formats

Inside short transaction:
  re-check mutable conditions
  write related changes
  write outbox/checkpoint if needed
  COMMIT

After transaction:
  publish notifications / send emails / update external systems
~~~

If external API state can change between preparation and commit, re-verify critical conditions inside the transaction. Never move an atomicity-critical check outside without protective mechanisms.

### 6.8. Chunking batches along a stable key

When processing large sets, choose a unique key or stable order to chunk work. For example, using ascending IDs or composite keys:

~~~sql
SELECT id
FROM jobs
WHERE status = 'READY'
  AND id > 100000
ORDER BY id
LIMIT 250;
~~~

After successful processing, persist a `last_id` checkpoint or equivalent state. Avoid large `OFFSET` values for full-table jobs if they force the DBMS to skip ever more rows.

When new rows can arrive during execution, define a watermark or cutoff so the job neither runs forever nor misses new rows.

### 6.9. Safe work claiming across multiple workers

When multiple workers pull jobs concurrently, reading a batch and processing outside a transaction can cause two workers to grab the same row. Use a claim mechanism:

- Transition status from `READY` to `PROCESSING` inside a transaction.
- Use row locks/`SKIP LOCKED` if supported by the engine and suited to semantics.
- Attach owner/lease and expiration timestamps.
- Implement heartbeats or timeouts to recover from dead workers.
- Use idempotency keys for safe reprocessing.
- Commit the short claim before long work if design permits.

`SKIP LOCKED` has engine-specific syntax and semantics. It suits certain queue-like workloads, yet skips locked rows and does not guarantee strict FIFO ordering.

### 6.10. Checkpoints and recovery

When splitting a job into multiple batches, the overall job is no longer globally atomic. Durable checkpoints and job states are required:

- Which batches have committed?
- Which batch is currently running?
- Which worker owns it?
- Can retries cause duplicate writes?
- If a batch fails mid-way, what data already committed?
- Can the job resume from checkpoint without skips or duplicates?

Design idempotent operations or use unique constraints/idempotency keys for safe retries. Persist checkpoints in the same transaction as batch data changes if they must stay synchronized.

## 7. Reducing Blocking and Deadlocks in SQL

### 7.1. Keep transactions short

- Avoid HTTP/RPC calls while holding write locks whenever possible.
- Never wait on user input inside a transaction.
- Prepare data and validate inputs before opening a transaction.
- Close cursors/result sets and end transactions promptly.
- Never leave connections `idle in transaction`.
- Configure transaction timeouts or idle-in-transaction timeouts per engine and business rules.

### 7.2. Access resources in consistent order

If one transaction updates `customer` then `account`, all related code paths should follow the exact same order. When updating multiple rows, sort IDs before locking or writing if semantics allow.

~~~text
Rule:
  lock accounts in ascending account_id order
  then lock ledgers in ascending ledger_id order

No code path may invert the order of these two resource groups.
~~~

Triggers and cascades must also be audited because they acquire hidden locks during statement execution.

### 7.3. Shrink affected data scope

- Predicates must pinpoint exact rows.
- Use suitable indexes for search conditions.
- Skip redundant `UPDATE`s when values have not changed.
- Avoid transactions updating more rows than required.
- Leverage partition pruning where appropriate.
- Audit triggers/cascades for scope expansion.

Updating a column to its existing value can still generate logs, fire triggers, acquire locks, or trigger index maintenance depending on the engine; avoid no-op writes whenever possible.

### 7.4. Be careful with SELECT FOR UPDATE

`SELECT FOR UPDATE` is useful when reading and updating the same row without allowing another transaction to modify it in between. However, locks remain held until commit/rollback and can amplify contention.

When possible, use a single atomic conditional `UPDATE`:

~~~sql
UPDATE inventory
SET available_qty = available_qty - 1
WHERE product_id = 42
  AND available_qty >= 1;
~~~

Then inspect affected row count. If one row updated, the operation succeeded; if zero rows updated, either stock is insufficient or the product does not exist. Distinguish those two cases if business rules require it.

### 7.5. Optimistic concurrency

For low-conflict data, use a version column:

~~~sql
UPDATE documents
SET body = 'new content',
    version = version + 1
WHERE document_id = 100
  AND version = 7;
~~~

If zero rows updated, the data changed since being read; the application must reload, merge, or report a conflict.

Optimistic concurrency avoids holding locks during long user edits, yet still takes brief locks during the `UPDATE` and can trigger high conflict/retry rates if actual contention is heavy.

### 7.6. Do not use NOLOCK or dirty reads as a quick fix

Reading uncommitted data can return unconfirmed values, duplicate/skipped rows, or inconsistent results depending on the engine. It does not fix blockers for write transactions and can corrupt reports.

To reduce read/write blocking, evaluate row-versioning/MVCC or snapshot isolation in your DBMS, checking version store sizing, semantics, and impacts on long transactions.

### 7.7. Bounded deadlock retries

Deadlock victims can usually be retried if operations are idempotent or transactions are designed for safe re-execution.

Rules:

- Retry the entire rolled-back transaction, not just the last statement.
- Cap maximum retry attempts.
- Use exponential backoff and jitter.
- Never retry validation or constraint errors that cannot self-resolve.
- Use idempotency keys for operations with side effects.
- Emit deadlock and retry count metrics.
- If deadlocks recur, fix access ordering or access paths.

Infinite retries can turn deadlocks into a retry storm.

## 8. Deadlocks: Analysis and Prevention

### 8.1. Reading deadlock graphs

Deadlock graphs typically show:

- Participating processes/sessions.
- Contended resources.
- Lock modes held.
- Lock modes requested.
- Statements and transaction context.
- Chosen victim.

Sketch the cycle and identify what each transaction already held before requesting the next resource. Then map back to code paths, update orders, triggers, and indexes.

### 8.2. Deadlocks are not just symmetric UPDATEs

Deadlocks can occur between:

- `UPDATE` and `SELECT FOR UPDATE`.
- Two tables with foreign keys/cascades.
- Transactions updating parent/child in opposite orders.
- Range locks and inserts into the same range.
- Index maintenance and write operations.
- Application locks combined with row locks.
- DDL/metadata locks and running queries.

Analyze the whole transaction and all resources, not merely the statement printed on the last line of a log.

### 8.3. Reducing deadlock likelihood

- Standardize table and row access ordering.
- Keep transactions short.
- Use indexes to target exact row sets.
- Avoid wide range locks when that isolation level is unnecessary.
- Never span transactions across multiple remote services.
- Cap batch sizes when deadlocks scale with held resources.
- Use backoff retries for victims.
- Separate hot workloads if business rules permit.

Zero deadlocks cannot be guaranteed in all complex concurrent systems. The goal is lowering probability, minimizing victim cost, and ensuring safe retries.

## 9. Real-World Scenario: Inventory Sync Job Causing Blocking

### 9.1. Context

A retail system runs a job syncing supplier inventory. The job reads a 120,000-row file, opens one single transaction, updates each product, and commits at the end.

During peak hours:

- The order API frequently updates the same `inventory` table.
- Reservation p95 latency jumps from 45 ms to 2.8 seconds.
- Blocking chains grow long, with the import job's connection as root blocker.
- Deadlocks occur between import and reservations.
- Transaction logs grow fast and rolling back takes minutes when the job cancels.

### 9.2. Gathering evidence

Operations observes:

- The import job holds its transaction for roughly 11 minutes.
- Certain `product_id`s experience high update frequency.
- Import walks products in file order; reservation API updates in request order.
- Per-row index lookup costs vary.
- The import transaction holds huge numbers of locks simultaneously.
- The job calls a supplier validation service while the transaction remains open.
- Deadlock graphs show two code paths locking product and warehouse in opposite orders.

### 9.3. Hypotheses

1. The overly long import transaction inflates lock-hold duration.
2. The 120,000-row batch holds an excessive lock footprint.
3. Inconsistent product/warehouse access ordering creates deadlocks.
4. External service calls inside the transaction stretch the critical section.
5. A few hot products cause heavy worker contention.
6. Suboptimal indexes slow down finding and updating rows.

### 9.4. Experimental changes

- Read and validate the file prior to starting transactions.
- Normalize processing order by `warehouse_id` then `product_id`.
- Split import into 250-row batches, each in its own transaction if business rules allow.
- Record checkpoints and batch status in the same transaction.
- Use idempotency keys so batch retries never double-apply.
- Cap concurrent import workers to two.
- Use a single conditional `UPDATE` for reservations.
- Add/tune indexes after auditing write workloads.
- Retry deadlocks up to three times with backoff and jitter.
- Eliminate external service calls while holding locks.

Batch size 250 is just an experimental starting value in this example; benchmark against real row sizes and environments.

### 9.5. Illustrative results

| Metric | Before | After Experiment |
|---|---:|---:|
| Transaction duration p95 | 11 minutes | 420 ms |
| Reserve API p95 | 2,800 ms | 68 ms |
| Deadlocks | 18/hour | 1/hour |
| Longest blocking chain | 74 seconds | 1.2 seconds |
| Import throughput | 1,900 rows/sec | 1,650 rows/sec |
| Max rollback | Several minutes | Under 1 second per batch |

Numbers are illustrative only. Import throughput dipped slightly due to capped workers and more frequent commits, yet the interactive API stabilized, rollbacks shrank, and incident recovery became far easier. If business rules demand the entire file apply atomically, use a staging/version-switch design or post-load publish workflow instead of committing partial chunks straight into serving tables.

### 9.6. Acceptance criteria

- No skipped or duplicate import rows.
- Can resume cleanly after worker crashes.
- Batch state and checkpoints remain consistent.
- Reservations never oversell and preserve inventory invariants.
- Interactive API p95/p99 meets SLOs.
- Deadlocks/lock waits drop under mixed load.
- Logs, memory, and rollback costs stay within budget.
- Other queries on `inventory` suffer no regression.
- Job pause/stop and business rollback/compensation paths exist.

## 10. Designing Transactions for Batch Jobs

### 10.1. Batched processing pattern

~~~text
while data remains:
    read one batch along a stable key
    validate and prepare outside transaction

    BEGIN
      claim batch or verify checkpoint
      update rows in stable order
      write results and checkpoint
    COMMIT

    emit metrics and advance to next batch
~~~

If a transaction fails, rollback affects only the current batch. Previously committed batches stay intact and the job resumes from the checkpoint.

### 10.2. Handling new data arriving while a job runs

If the source continues receiving new records, bound the job's input set:

- Snapshot ID or watermark.
- Cutoff timestamp.
- Closed ID range.
- File/import version.
- Partition or batch manifest.

Never rely solely on `id > last_id` without considering that IDs can be allocated early and committed late; in some systems, ID order does not equal commit order. Use manifests or watermarks matching source semantics to avoid missing rows.

### 10.3. Exactly-once and idempotency

In distributed systems, retries can deliver a batch multiple times. In practice, systems typically build at-least-once processing with idempotent operations rather than assuming global exactly-once delivery.

Tools include:

- Unique keys on source events or import rows.
- Idempotency keys.
- Version-conditional upserts.
- Processed-event tables.
- Checkpoints updated in the same transaction as data changes.
- Outbox tables to emit events post-commit.

When side effects occur outside the DBMS, implement transactional outbox, deduplication, or saga/compensation patterns.

### 10.4. Bounding batch worker concurrency

Adding workers increases throughput only until the DBMS or a hot resource hits saturation. Beyond that point, more workers increase lock waits, log contention, CPU, and I/O.

Test concurrency levels 1, 2, 4, and 8 under representative workloads. At each level, measure:

- Rows/second.
- Transaction duration.
- Lock wait p95/p99.
- Deadlocks.
- Log bytes/second.
- CPU, I/O, and storage latency.
- OLTP API p95/p99.
- Retry counts.

Choose the highest concurrency that preserves interactive SLOs with headroom for traffic spikes.

## 11. Timeouts, Cancellation, and Error Handling

### 11.1. Distinguishing timeouts

- **Lock timeout:** caps time spent waiting for a lock.
- **Statement timeout:** caps statement execution time.
- **Transaction timeout:** caps transaction lifetime if supported by framework/engine.
- **Connection/pool timeout:** caps time waiting to acquire a connection.
- **Request timeout:** caps end-to-end time at the application layer.

Timeouts must be coordinated. A request timeout firing before a statement timeout can make the client abandon the request while the DBMS keeps executing if cancellation is not propagated.

### 11.2. When a timeout occurs

The application should:

1. Cancel the running statement if the driver supports it.
2. Determine whether the transaction is still active or already rolled back.
3. Roll back the transaction if needed.
4. Close cursors/statements.
5. Return the connection to the pool only when session state is clean.
6. Log wait resource, query fingerprint, and transaction age.
7. Classify retryable vs. non-retryable errors.

Never return a connection to the pool with an open transaction or unknown session state.

### 11.3. Batch cancellation

When an operator stops a job:

- Stop claiming new batches.
- Let the active batch finish or roll back per policy.
- Persist checkpoints for committed batches.
- Release locks and connections.
- Record job state accurately as `PAUSED`, `FAILED`, or `CANCELLED`.
- On resume, check idempotency and versions before reprocessing.

Never kill a transaction mid-flight when updating coupled state without knowing how recovery works.

### 11.4. Error classification for retries

Deadlock victims or transient failures can be retried if the transaction rolled back and the operation is idempotent. Never retry indefinitely for:

- Constraint violations caused by bad input data.
- Authorization errors.
- Validation failures.
- Business conflicts requiring user resolution.
- Schema or data-type errors.

Use exponential backoff and jitter so multiple workers do not retry in lockstep. Log retry counts, causes, wait times, and final outcomes.

## 12. Measuring Effectiveness After Tuning

### 12.1. Lock metric group

- Lock wait count and total lock wait time.
- p50/p95/p99 wait duration.
- Concurrent waiter and blocker counts.
- Longest blocking chain.
- Deadlocks over time.
- Lock timeout count.
- Transaction age and duration.
- Lock escalation or lock memory if exposed by the engine.

### 12.2. Transaction and log metric group

- Rows/transaction.
- Statements/transaction.
- p50/p95/p99 transaction duration.
- Log bytes/transaction and log bytes/second.
- Commit rate and commit latency.
- Rollback count and rollback duration.
- Retry count.
- Checkpoint lag or replication lag if applicable.

### 12.3. System-wide metric group

- Throughput per workload class.
- API p95/p99.
- CPU, memory, storage IOPS, and latency.
- Query logical/physical reads.
- Connection pool active/pending counts.
- Temp usage and spills.
- Error rates and timeouts.
- Data correctness after retries/resumes.

Never evaluate solely by deadlock count. A change might reduce deadlocks while worsening prolonged blocking or lowering throughput.

### 12.4. Mixed-workload benchmarks

An appropriate benchmark should include:

- Normal OLTP read/write requests.
- One or more batch workers.
- Hot keys alongside evenly distributed keys.
- Representative short and long transactions.
- Data near production scale.
- Stepped concurrency increases.
- Duration long enough to observe commits, log flushes, checkpoints, and retries.

Compare before/after using the exact same workload mix. Never run the batch job in isolation because contention often surfaces only when batches run concurrently with live traffic.

### 12.5. Correctness verification

After changes, verify:

- Total rows processed.
- No lost or duplicate events.
- Inventory/balance totals still satisfy invariants.
- Checkpoints match committed batches.
- Retries never duplicate side effects.
- Valid business state transitions.
- No abnormally long open transactions.
- No sessions stuck `idle in transaction` past thresholds.

Fast performance with corrupted data is an unacceptable outcome.

## 13. Investigation and Decision Checklist

When facing blocking or deadlocks, follow this sequence:

1. Identify affected requests/jobs and SLOs.
2. Capture waiters, blockers, root blockers, and lock resources.
3. Record transaction ages, statements, and application/request IDs.
4. Distinguish blocking, deadlocks, timeouts, and non-lock waits.
5. Collect deadlock graphs if available.
6. Check isolation levels, access paths, indexes, and actual row counts.
7. Look for long transactions, `idle in transaction`, hot rows, or inverted lock ordering.
8. Identify batch sizes, transaction boundaries, and log volume.
9. Formulate a testable hypothesis.
10. Test a small change: shrink critical sections, standardize ordering, index, adjust batch size, or cap concurrency.
11. Benchmark mixed workloads measuring both APIs and batches.
12. Verify data, retries, checkpoints, and rollbacks.
13. Roll out in narrow scope and monitor closely.
14. Update runbooks, alerts, and operational thresholds.

### 13.1. Symptom and investigation matrix

| Symptom | Possible Causes | Evidence to Gather |
|---|---|---|
| Many requests wait on one session | Long root blocker or `idle in transaction` | Transaction age, session state, latest SQL |
| Repeated deadlocks between two flows | Inverted lock acquisition order | Deadlock graph, resource order |
| Waits spike during batch runs | Oversized batch or high concurrency | Rows/transaction, lock duration, worker count |
| One product frequently blocked | Hot row/hot key | Lock resource and per-key update frequency |
| Slow `UPDATE` reading many rows | Missing index or broad predicate | Actual plan, rows scanned, logical reads |
| Batch rollback takes very long | Overly large transaction/log | Log bytes, transaction duration, rollback time |
| Long reads cause bloat/version pressure | Long-held snapshot | Transaction age, vacuum/undo/version metrics |
| Adding workers reduces throughput | Contention or resource saturation | Lock waits, CPU, log, I/O, queue depth |

### 13.2. Acceptance criteria for changes

Accept only when:

- Blocking duration and deadlocks drop per targets.
- Transaction durations fit within budget.
- Overall throughput holds or improves.
- OLTP API p95/p99 suffers no negative impact.
- Logs, rollbacks, and resource usage retain headroom.
- Batch resume and retries are safe.
- Data invariants remain intact.
- No new errors or starvation affect other request classes.
- Rollback plans and runbooks are clear.

## 14. Common Mistakes

**Merely killing the blocking session.**  
Without fixing the root cause, blocking recurs; rolling back may also add heavy load.

**Increasing connection pools or worker counts.**  
More transactions contend for the same hot rows, worsening lock waits.

**Blindly shrinking batch size without measuring.**  
Overly tiny batches inflate commit overhead; benchmark to find the sweet spot.

**Splitting business transactions that require atomicity.**  
Exposes intermediate states or violates business invariants.

**Making external calls inside transactions.**  
Extends lock-hold times and couples DB locks to network latency.

**Using NOLOCK/dirty reads to dodge blocking.**  
Can return uncommitted or inconsistent data.

**Retrying deadlocks infinitely.**  
Creates retry storms and masks broken lock ordering.

**Ignoring triggers and foreign keys.**  
A single statement can silently lock resources in other tables.

**Looking only at currently running queries.**  
A root blocker may be `idle in transaction` with no active query.

**Judging solely by deadlock counts.**  
Blocking duration, throughput, p95/p99, and correctness matter just as much.

**Adding indexes without measuring write cost.**  
Indexes speed up lookups while increasing insert/update/delete and maintenance overhead.

**Committing batches without checkpoints.**  
Jobs can skip or double-process records after a restart.

## 15. Conclusion

Lock contention occurs when multiple transactions require resources held by uncommitted peers. Resolving it properly requires identifying the root blocker, lock resources, transaction ages, wait types, and data access ordering. Deadlocks require deadlock graphs to find cycles; prolonged blocking typically calls for shortening transactions or fixing lock-holding sessions.

Tuning transaction size is a balancing act. Overly large transactions hold many locks for long periods and create massive logs and rollbacks; overly small transactions add commit overhead. Select batch sizes and concurrency by benchmarking mixed workloads, implement checkpoints and idempotency when splitting jobs, and preserve atomicity wherever business rules demand it.

A change only delivers value when it reduces lock waits while maintaining throughput, SLOs, and data correctness. Monitoring transaction duration, deadlocks, blocker chains, logs, retries, and p95/p99 helps detect issues early as data and traffic evolve.

## Self-Check Questions

1. How do blocking and deadlocks differ in their wait structures?
2. Why can a root blocker be an `idle in transaction` session?
3. How does transaction duration differ from lock duration?
4. How can a suboptimal access path expand a query's lock footprint?
5. Why can a table suffer hot-row contention even when every transaction is very short?
6. Describe how the access order of two rows can produce a deadlock.
7. In what ways do isolation levels affect blocking and snapshots?
8. When must a business transaction remain atomic even if it is large?
9. How do batch size and transaction size differ?
10. Which metrics must be measured to choose a batch size?
11. Why does splitting into batches require checkpoints and idempotency?
12. When is `SELECT FOR UPDATE` appropriate, and when is a conditional `UPDATE` a simpler option?
13. Why is `NOLOCK` not a general solution for blocking?
14. What limits and conditions are required for deadlock retries?
15. Design a benchmark running OLTP and batch workers concurrently, listing before/after metrics.
16. An inventory-update batch job is causing blocking: in what order would you gather evidence and apply changes?
17. After splitting transactions, how do you verify no rows were lost, duplicated, or processed out of order?

When facing lock contention, trace the chain: which session is waiting, who is blocking it, what lock is held, how long the transaction has been open, why it has not ended, and how much work truly belongs in a single commit. Answering those questions pinpoints the right transaction boundaries and improves concurrency while safeguarding business integrity.
