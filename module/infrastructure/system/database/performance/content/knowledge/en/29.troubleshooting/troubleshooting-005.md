# Latency Spikes Caused by Locks, Long Transactions, and Blocking Chains

## 1. Why Can a Fast Query Still Return Very Slowly?

A query may require only a few milliseconds of CPU and I/O yet wait for seconds before being allowed to proceed. The usual cause is another transaction holding a lock the query needs. When that happens, response time rises not because the query itself is doing heavy work, but because it is waiting for another session to release a resource.

In a multi-user system, concurrent transactions read and write the same tables, rows, pages, or metadata. Databases use locking, versioning, or both to protect correctness. If a transaction holds a lock too long, other transactions must wait. One blocking session can cause many others to queue behind it, forming a **blocking chain**. As the queue grows, connection pools exhaust, requests time out, and latency spreads across the system.

The DATABASE_PERFORMANCE module teaches database performance tuning grounded in workload measurement, execution plans, statistics, and data access mechanics. When latency rises due to locks, link the wait time to the transaction, lock owner, running query, access path, and workload pattern. This lesson explains how to distinguish blocking from deadlocks, read blocker/waiter chains, spot long transactions, find root causes, and intervene safely.

## 2. What Are Locks and Why Do Databases Use Them?

Locks coordinate concurrent access to data resources. A transaction may need locks to read, update, delete, or alter structure. A database allows only compatible lock combinations to coexist; if two operations conflict, one must wait or be aborted according to the engine's policy.

Locks protect:

- Data integrity when multiple transactions modify the same data.
- Visibility ordering under the configured isolation level.
- Structure and metadata during DDL or object access.
- Large-scope operations such as bulk updates or index maintenance.

Not every read locks rows in the same way. Some engines use MVCC so readers read older versions while writers update new versions; even then, metadata locks, write locks, structural locks, and specific reader/writer conflicts still exist. Exact behavior depends on the engine, isolation level, and configuration.

### 2.1. Granularity — Lock Scope

Locks can apply at several levels:

- **Row/key lock:** locks a single row or an index key representing a row.
- **Page lock:** locks a page containing multiple rows.
- **Table lock:** locks an entire table.
- **Partition lock:** locks a partition or partitioned subset, if supported by the engine.
- **Metadata/schema lock:** protects object definitions, schemas, or structures during DDL.
- **Database/object lock:** higher-level locks used for administrative or internal operations.

Finer granularity minimizes interference between transactions at the cost of tracking more locks. Coarser granularity reduces lock management overhead but can block unrelated work. Some engines perform lock escalation, converting many fine locks into a coarse lock when thresholds are reached.

### 2.2. Shared Locks and Exclusive Locks

Lock names and compatibility matrices vary across DBMSs, though the core ideas are common:

- Shared/read locks allow multiple compatible readers to read a resource concurrently.
- Exclusive/write locks belong to transactions modifying a resource and typically conflict with other locks.
- Update locks or intent locks are intermediate/intent modes helping engines coordinate complex operations.

Do not assume you can deduce the exact locks a session will acquire purely from SQL text. Execution plans, indexes, isolation levels, engine behavior, and hints all alter the lock footprint.

### 2.3. Lock Duration — How Long Locks Are Held

Locks are typically held until a defined boundary such as statement end, commit/rollback, or the end of a DDL phase. Inside an explicit transaction, a lock can outlive the SQL statement that acquired it by a wide margin.

For example, an application opens a transaction, updates a row, and then calls a payment service before committing. The `UPDATE` statement itself finishes quickly, yet the lock remains held throughout the network call. Any other transaction updating that row must wait.

## 3. How Do Blocking and Deadlocks Differ?

### 3.1. Blocking — One Session Waiting on Another

Blocking occurs when a transaction cannot proceed because a resource it needs is held by another transaction. The session holding the lock is the **blocker**; the session forced to wait is the **waiter** or blocked session.

Blocking by itself is not automatically a bug. A transaction updating the same row waiting for an earlier transaction to commit is normal correctness enforcement. Performance problems arise when wait times grow too long, waiter counts pile up, or a blocker holds resources abnormally long.

### 3.2. Deadlock — A Wait Cycle That Cannot Resolve Itself

A deadlock occurs when transactions form a cyclic wait dependency. For example:

1. Transaction A holds a lock on row X and waits for row Y.
2. Transaction B holds a lock on row Y and waits for row X.
3. A cannot proceed until B releases Y; B cannot proceed until A releases X.

The database detects the cycle and picks one transaction as the deadlock victim, rolling it back to release its locks. The client receives an error and may retry if the operation is designed safely.

### 3.3. Comparison

| Characteristic | Blocking | Deadlock |
|---|---|---|
| Wait relationship | One or more sessions wait on a blocker | Closed cycle of waiting sessions |
| Self-resolving? | Yes, once the blocker commits/rolls back or releases locks | Cannot progress without breaking the cycle |
| Database handling | Typically lets waiters wait or enforces a timeout | Detects cycle and selects a victim |
| Symptoms | Rising wait time and blocked sessions | Deadlock errors/events and rolled-back transactions |
| Investigation approach | Find root blocker and lock hold duration | Collect deadlock graph, lock order, and access paths |

A system can suffer severe blocking chains with zero deadlocks. Conversely, deadlocks can resolve quickly without forming a long queue before the victim is rolled back. Monitor both.

## 4. Blocking Chains

A root blocker can block a waiter; that waiter may already hold another lock and block a third session, and so on. For example:

~~~text
Transaction A
  holds lock on row Customer(42)
       |
       v
Transaction B
  waits for Customer(42), while holding lock on Order(900)
       |
       v
Transaction C
  waits for Order(900)
       |
       v
Transaction D
  waits for resource held by C
~~~

In this chain, B, C, and D all appear blocked. Fixing only D does nothing for the root cause. Trace blocker relationships back to the root session A. Once A commits or rolls back, B can proceed, followed sequentially by C and D.

### 4.1. Head Blocker

The head blocker sits at the head of the chain—blocked by no one else, yet holding resources that stall downstream sessions. It may be:

- A long-running `UPDATE`/`DELETE`.
- An old open transaction whose session is currently idle.
- A batch job modifying many rows inside one large transaction.
- A DDL statement holding or awaiting a schema/metadata lock.
- A session stuck in application code after executing SQL without committing.

The head blocker is not necessarily the highest-CPU query. An `idle in transaction` session can burn nearly zero CPU while holding critical locks.

### 4.2. Why Chains Spread Latency

Requests waiting on locks still hold connections, memory, and execution slots. As requests queue:

- Connection pools run out of free connections.
- Pending borrowers grow and requests time out before even running SQL.
- Application retries add extra load.
- Transactions holding locks behind the blocker extend the chain further.
- Throughput drops even while database CPU remains modest.

Consequently, when latency spikes alongside low CPU, lock waits and blocking chains are a top diagnostic path.

## 5. Long Transactions and Why Lock Hold Time Matters

### 5.1. Long Transactions Are Not Always Long Queries

A transaction can contain only short SQL statements yet stay open long because:

- The application calls HTTP endpoints or message brokers between SQL statements.
- The flow waits on user confirmation or input.
- Code performs file I/O, heavy CPU work, or external calls inside the transaction.
- Batches are too large with infrequent commits.
- One statement waits on locks or I/O while the transaction already holds earlier locks.
- A pooled connection is retained without committing or rolling back.

Measure query duration and transaction age separately. A 20 ms statement inside a 40-second transaction can keep locks held for nearly 40 seconds.

### 5.2. Idle in Transaction

`Idle in transaction` describes a session that started a transaction and is currently executing no statement, yet has not committed or rolled back. The session may be waiting on application logic, another thread, or an external step.

Impact depends on the engine and prior statements:

- It may hold row or table locks.
- It may pin an old snapshot and block MVCC version cleanup.
- It may stall vacuum/purge, increasing bloat or undo history.
- It may hold metadata locks or block DDL.
- It may prevent log truncation/reuse in some scenarios.

Not every idle transaction holds the same locks. Check transaction age, lock lists, snapshots, and prior SQL statements.

### 5.3. Read-Only Transactions Can Still Cause Impact

Under MVCC, a read-only transaction may not take row locks that block writers directly. Still, an old snapshot can force the engine to retain old row versions that the transaction might read. This prevents vacuum/purge from reclaiming dead data, growing storage footprint and read cost.

Therefore, when you see a long read-only transaction, do not assume it is harmless just because it holds no row locks. Inspect snapshot age, `xmin`, or version-store usage per engine.

## 6. Isolation Levels and Locking Impact

The isolation level governs how concurrent transactions observe changes. It shapes lock types, lock hold duration, and row versioning usage.

| Isolation level | General behavior | Key impact to watch |
|---|---|---|
| READ UNCOMMITTED | May read uncommitted data on engines supporting these semantics | Reduces certain read locks but permits dirty reads; not a general blocking fix |
| READ COMMITTED | Does not read uncommitted data; lock/version mechanics vary by engine | Can shorten shared locks or use statement snapshots in some configs |
| REPEATABLE READ | Previously read data stays stable within the transaction per engine semantics | May hold locks or snapshots longer |
| SERIALIZABLE | Strong isolation preventing anomalies such as phantoms per engine design | Can raise lock contention or serialization failures |
| Snapshot isolation | Reads from a transaction-consistent snapshot | Cuts some reader-writer blocking but can raise update conflicts and version retention |

Do not assume an isolation level name enforces identical execution mechanics across PostgreSQL, MySQL/InnoDB, and SQL Server. For instance, SQL Server offers `READ_COMMITTED_SNAPSHOT` so `READ COMMITTED` uses row versioning; PostgreSQL uses MVCC across its default modes; InnoDB implements consistent reads and locking reads with its own rules.

### 6.1. Row Versioning Cuts Some Conflicts—Not All Locks

MVCC lets readers see snapshot-consistent versions instead of waiting on writers in many scenarios. However, writer-writer conflicts still happen; DDL still requires metadata locks; locking reads like `SELECT FOR UPDATE` still actively lock rows; and long transactions still pin old versions.

Enabling row versioning does not guarantee zero blocking. Inspect wait types, lock modes, and version-store pressure.

### 6.2. Raising Isolation Can Slow Transactions Down

Choosing a stricter isolation level "just to be safe" without understanding the workload can increase lock hold times and conflict rates. Conversely, lowering isolation to hide waits can break business correctness. Define the invariants you must protect, pick the right level, and apply constraints, optimistic concurrency, or targeted locking intentionally.

## 7. Common Causes of Blocking

### 7.1. Updating the Same Hot Row

Many requests update a single shared row such as inventory count, a counter, or an aggregate status. Even if each `UPDATE` is fast, updates on that row must serialize.

Fixes may include reducing update frequency, batching, sharding counters into buckets and summing them, or redesigning the data model. Never shard locks if business semantics require atomic updates to a single value.

### 7.2. Missing Indexes Extending Lock Scope

An `UPDATE` or `DELETE` whose predicate lacks a suitable index can scan many rows or pages. Depending on engine and isolation level, the lock footprint can widen beyond target rows, and longer scan times stretch lock hold duration.

For example:

~~~sql
UPDATE orders
SET status = 'EXPIRED'
WHERE tenant_id = 17
  AND status = 'PENDING'
  AND expires_at < CURRENT_TIMESTAMP;
~~~

Without an effective access path, the engine may read many pages to locate rows to update. An index like `(tenant_id, status, expires_at)` can shrink scanned pages if selectivity and workload align, though it also adds write cost and index size. Inspect the execution plan and actual rows before adding indexes.

### 7.3. Wrapping Non-Database Work Inside Transactions

A transaction updates rows and then calls a payment gateway or sends an email before committing. Locks remain held during network waits, stalling other transactions. Shrink transaction scope; use an outbox or workflow pattern when coordinating databases with external systems.

### 7.4. Oversized Batches

A single `UPDATE` touching millions of rows in one transaction holds many locks, generates massive logs, and blocks concurrent queries. Split into sized batches, commit per batch, and implement checkpoints/idempotency for safe resumption.

Overly tiny batches add commit and round-trip overhead; benchmark to find a balanced batch size.

### 7.5. Inconsistent Resource Access Order

Transaction A updates `Customer` then `Order`, while Transaction B updates `Order` then `Customer`. Running concurrently, they can deadlock. Standardizing resource access order reduces cycle formation.

### 7.6. DDL and Metadata Locks

`ALTER TABLE`, `CREATE INDEX`, `DROP INDEX`, or migrations may require schema/metadata locks. DDL can queue behind active transactions touching the table; once DDL waits in line, incoming requests may also stall behind it depending on engine and lock-queue policy.

Before running production migrations, check for long transactions, lock timeouts, online DDL support, and timeout policies.

### 7.7. Long Read Queries and Lock Behavior

In engines using locking reads, a reporting query can hold shared locks across a transaction and block writers. In MVCC engines, a long read query may not block writers directly yet pins an old snapshot, growing version retention or conflicting with cleanup/DDL.

Identify the engine, isolation level, transaction boundaries, and wait type rather than applying a blanket rule to all read queries.

## 8. Read Execution Plans to Locate Broad Locking

When DML is slow or blocking, inspect its execution plan to see how many rows the engine scans and modifies:

- Is it using an `Index Seek` or falling back to a `Table`/`Index Scan`?
- Which predicates act as seek keys versus residual filters?
- Do estimated rows diverge sharply from actual rows?
- Are implicit conversions or functions making predicates non-SARGable?
- Does join order inflate intermediate rows before `UPDATE`/`DELETE`?
- Are there repeated key lookups or unnecessary partition scans?
- Do statistics reflect current data distribution?

A plan scanning 10 million rows to update 20 can stretch transaction duration and widen lock footprints. Proper indexes, SARGable predicates, and accurate statistics reduce both runtime and lock duration.

Still, new indexes force DML to maintain extra structures and increase write amplification. Weigh read gains against write cost rather than adding an index blindly to patch one blocking incident without measuring overall workload impact.

## 9. Diagnose From Metrics Before Intervening

### 9.1. Pinpoint Where Latency Lives

Break down request time:

- Connection pool acquisition wait.
- Network send/receive time.
- Lock wait time.
- Database CPU time.
- I/O wait and storage latency.
- Actual execution time.
- Application post-query processing.

If pool acquisition latency jumps with no matching queries inside the DB, connections are likely held by long transactions or leaks. If queries reach the DB and wait events show locks, locate the blocker. If CPU is high while lock waits are low, inspect plans, cardinality, parallelism, and CPU saturation.

### 9.2. Metrics to Track

| Metric | Meaning |
|---|---|
| Lock wait count/time | Count and total duration of lock waits |
| Blocked sessions | Number of currently blocked sessions |
| Blocking duration | How long a waiter has been stalled |
| Head blocker age | Transaction age or resource hold time of the root blocker |
| Transaction age | Elapsed time since transaction start |
| Deadlock count/rate | Deadlocks occurring within the measurement window |
| Lock timeout count | Operations exceeding lock wait limits |
| Connection pool active/pending | Pool saturation and application-side queue depth |
| Query p95/p99 | Tail latency of queries |
| Log/undo/version store | Pressure driven by long transactions and writes |

Track by database, application, user, host, and query fingerprint. Never watch only cluster-wide averages; a single hot table or tenant can create severe localized blocking.

### 9.3. Capture Snapshots Over Time

Blocking is transient. Diagnostic queries run after a blocker commits will miss the culprit. Capture timestamps, session IDs, transaction ages, blocker links, safe SQL texts, and wait durations while the incident unfolds.

Comparing consecutive snapshots reveals which sessions persist, which rotate, and whether queues are growing. Avoid logging raw sensitive parameter values in diagnostic output.

## 10. PostgreSQL: Finding Blockers and Waiters

### 10.1. Inspect Sessions, Transaction Age, and Wait Events

`pg_stat_activity` reports backend states, transaction start, query start, state changes, and wait events. Example:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    now() - xact_start AS transaction_age,
    now() - query_start AS query_age,
    wait_event_type,
    wait_event,
    left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST;
~~~

A session with `state = 'idle in transaction'` and a large `transaction_age` is a prime suspect. `wait_event_type = 'Lock'` typically indicates lock waits; other wait types point to I/O, clients, or internal activity.

### 10.2. Find Direct Blockers

PostgreSQL provides `pg_blocking_pids(pid)` to return PIDs blocking a backend:

~~~sql
SELECT
    a.pid AS blocked_pid,
    a.application_name AS blocked_app,
    now() - a.query_start AS blocked_query_age,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 160) AS blocked_query
FROM pg_stat_activity AS a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0;
~~~

Then query `pg_stat_activity` for the PIDs in `blocking_pids` to inspect application name, transaction age, state, and latest query. A blocker may show no active query if it is `idle in transaction`.

### 10.3. Inspect Held and Awaited Locks

`pg_locks` lists locks by PID, lock type, mode, and `granted` status. Join with `pg_stat_activity` to identify objects and sessions:

~~~sql
SELECT
    l.pid,
    a.application_name,
    a.state,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    now() - a.xact_start AS transaction_age
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a ON a.pid = l.pid
WHERE l.pid IS NOT NULL
ORDER BY l.granted, a.xact_start NULLS LAST;
~~~

Not every row-level lock appears as a standalone row entry in `pg_locks`; PostgreSQL implements tuple-level locking partly inside tuple headers alongside heavyweight locks in `pg_locks`. Consult documentation for your version and pair `pg_locks` with `pg_blocking_pids` rather than interpreting isolated lock rows blindly.

### 10.4. Intervention

Before calling `pg_cancel_backend` or `pg_terminate_backend`, confirm the PID, owner, transaction age, and blast radius. Cancel requests aborting the active statement; terminate closes the session and rolls back the transaction. Large rollbacks take time. Never mass-kill sessions solely because they are idle.

## 11. MySQL/InnoDB: Data Locks and Metadata Locks

### 11.1. Inspect Active Transactions

`information_schema.innodb_trx` exposes InnoDB transaction state:

~~~sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS trx_age_seconds,
    trx_mysql_thread_id,
    trx_wait_started,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
~~~

An old transaction can block others even when the process list shows its thread as `Sleep`. Map `trx_mysql_thread_id` to connection ID, user, host, and application.

### 11.2. Inspect Lock Waits in Performance Schema

On MySQL 8, `performance_schema.data_lock_waits`, `data_locks`, and `threads` link requesting transactions to blocking transactions. Conceptual example:

~~~sql
SELECT
    req.THREAD_ID AS waiting_thread,
    req.ENGINE_TRANSACTION_ID AS waiting_trx,
    blk.THREAD_ID AS blocking_thread,
    blk.ENGINE_TRANSACTION_ID AS blocking_trx,
    req.OBJECT_SCHEMA,
    req.OBJECT_NAME,
    req.INDEX_NAME,
    req.LOCK_TYPE,
    req.LOCK_MODE AS waiting_lock_mode,
    blk.LOCK_MODE AS blocking_lock_mode
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS req
  ON req.ENGINE = w.ENGINE
 AND req.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blk
  ON blk.ENGINE = w.ENGINE
 AND blk.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID;
~~~

Column names and availability depend on version. Older releases may use `INFORMATION_SCHEMA.INNODB_LOCK_WAITS` and `INNODB_LOCKS`; check your exact version.

### 11.3. Metadata Locks

DDL can be blocked by active transactions using the table. `performance_schema.metadata_locks` reveals granted and pending metadata locks when appropriate instrumentation is enabled. Inspect waiting DDL, lock-holding sessions, transaction age, and target objects.

### 11.4. Deadlocks

InnoDB records the latest deadlock in `SHOW ENGINE INNODB STATUS`; depending on configuration, deadlock details can also be logged to the error log. Use these details to inspect both transactions, index records, lock modes, and access ordering.

## 12. SQL Server: Blocking Sessions and Lock Waits

### 12.1. Find Blocked Requests

`sys.dm_exec_requests` exposes `blocking_session_id`, wait types, and wait times. Join with sessions to find the application and transaction context:

~~~sql
SELECT
    r.session_id,
    r.blocking_session_id,
    r.status,
    r.wait_type,
    r.wait_time,
    r.wait_resource,
    r.command,
    s.login_name,
    s.host_name,
    s.program_name,
    s.open_transaction_count,
    DB_NAME(r.database_id) AS database_name
FROM sys.dm_exec_requests AS r
JOIN sys.dm_exec_sessions AS s
  ON s.session_id = r.session_id
WHERE r.blocking_session_id <> 0
ORDER BY r.wait_time DESC;
~~~

Some blockers have no actively running request and thus do not appear in `sys.dm_exec_requests`. In that case, look for sleeping sessions with open transactions.

### 12.2. Find Sessions Holding Open Transactions

~~~sql
SELECT
    s.session_id,
    s.status,
    s.login_name,
    s.host_name,
    s.program_name,
    s.open_transaction_count,
    at.transaction_begin_time,
    DATEDIFF(SECOND, at.transaction_begin_time, SYSDATETIME())
        AS transaction_age_seconds
FROM sys.dm_exec_sessions AS s
LEFT JOIN sys.dm_tran_session_transactions AS st
  ON st.session_id = s.session_id
LEFT JOIN sys.dm_tran_active_transactions AS at
  ON at.transaction_id = st.transaction_id
WHERE s.is_user_process = 1
  AND s.open_transaction_count > 0
ORDER BY at.transaction_begin_time;
~~~

A sleeping session with `open_transaction_count > 0` may be holding locks. Identify the host/program/login and coordinate with the owner before terminating the session.

### 12.3. Inspect Lock Resources

`sys.dm_tran_locks` displays resource types, request modes, request statuses, and owners. Join `request_session_id` with sessions/requests to identify owning sessions. `sys.dm_os_waiting_tasks` can also link waiters to blockers and wait resources.

### 12.4. Deadlock Graphs

Extended Events can capture `xml_deadlock_report`, containing the process list, resource list, and victim. The deadlock graph shows which transaction holds which resource and waits on which resource. Use the graph to fix access order, indexes, and transaction scope—do not merely bump deadlock priority or retry endlessly.

DMV permissions depend on SQL Server version and roles, such as `VIEW SERVER STATE` or equivalent permissions on newer releases.

## 13. Interpret Wait Events and Wait Statistics

Waits represent time spent waiting on an event before resuming. Wait types help separate locks from I/O, network, memory, worker, or scheduler bottlenecks. Common categories:

- Lock waits: sessions waiting on locks or resource synchronization.
- I/O waits: waiting on page reads/writes or log flushes.
- Latch waits: waiting on internal memory structure synchronization—distinct from transaction locks.
- Network/client waits: server waiting for the client to send or consume data.
- Memory grant waits: queries waiting for memory allocation.
- Worker/scheduler waits: worker shortages or busy CPU schedulers.

Do not jump to conclusions from a wait name alone. For instance, SQL Server `LCK_M_*` suggests lock waits; `PAGEIOLATCH_*` relates to page I/O; `WRITELOG` relates to log flushes. PostgreSQL exposes `wait_event_type = 'Lock'` alongside specific `wait_event` names. MySQL Performance Schema instruments locks and stages.

Wait statistics usually accumulate from server startup or reset. Compute windowed deltas, normalize per transaction or request, and compare against baseline. A high lifetime cumulative wait on a long-running server is not necessarily causing today's incident.

## 14. Handle Blockers Safely

### 14.1. Gather Context Before Terminating a Session

Before canceling or killing a blocker, verify:

1. Session ID, user, application, host, and database.
2. When the transaction began and how long locks have been held.
3. Current query or most recent statement.
4. Held locks/resources and downstream waiters.
5. Whether the transaction modified large amounts of data or is running a critical batch.
6. Estimated rollback work and log/I/O impact if aborted.
7. Business owner and retry/idempotency behavior.

Never treat low CPU as proof a blocker is harmless; idle sessions still hold locks.

### 14.2. Cancel Query vs. Terminate Session

Canceling a query typically aborts the currently executing statement; the transaction may stay open depending on engine and error state, requiring the application to roll back or finish cleanly.

Terminating a session forces the connection closed and typically rolls back the transaction. Rollback can take as long as or longer than the work already performed; during rollback, locks may remain held. Monitor rollback progress instead of assuming killing immediately clears blocking.

### 14.3. Do Not Kill Waiters Instead of the Head Blocker

Killing waiters only aborts stalled requests and may trigger client retries while the head blocker still holds the lock. To break the chain, address the root blocker per runbook procedures and evaluate transaction outcomes.

### 14.4. Document and Fix the Root Cause

After mitigating the incident, record the blocking tree, query fingerprints, transaction ages, lock resources, wait durations, and timestamps. Trace the application call sites or query patterns causing long transactions. Simply killing sessions without fixing the root cause guarantees recurrence.

## 15. Reduce Lock Hold Time

### 15.1. Shrink Transaction Scope

Keep only operations needing atomicity inside the transaction. Avoid holding transactions open while:

- Calling HTTP APIs, payment gateways, or message brokers.
- Waiting on user input or queues.
- Reading/writing files, object storage, or slow streams.
- Performing lengthy CPU calculations unrelated to the database.
- Awaiting unbounded asynchronous tasks.

If events must be emitted after commit, a transactional outbox can write event records within the same transaction for a worker to publish later. For multi-system workflows, use sagas, state machines, or compensation instead of spanning one database transaction across external calls.

### 15.2. Commit in Sized Batches

For bulk updates, chunk by a stable key:

~~~sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE id > :last_id
  AND id <= :next_id
  AND status = 'COMPLETED';
~~~

Each batch commits independently, updates the `last_id` checkpoint, and resumes safely. Design conditions so concurrently changing rows are not missed, using appropriate keyset/range logic and idempotency. Benchmark batch size: oversized batches hold locks too long, while tiny batches inflate round trips and commit overhead.

### 15.3. Optimize DML Access Paths

Proper indexes let `UPDATE`/`DELETE` locate target rows quickly, reducing scanned pages and lock duration. Keep predicates SARGable, avoiding implicit casts or column functions that block index seeks.

Before adding an index:

- Inspect execution plans and actual rows.
- Check selectivity and index column ordering.
- Verify whether existing indexes can satisfy the predicate.
- Assess write amplification and storage size.
- Measure lock waits, logical reads, and elapsed time before and after.

### 15.4. Standardize Access Order

If multiple transactions update the same set of tables/rows, accessing them in a consistent order reduces deadlocks. For instance, always update `Customer` before `Order` across all code paths.

When updating multiple rows, sorting by a stable key reduces the odds of two transactions acquiring locks in opposite order. Note that execution plans and engine internals can still alter processing order; verify with deadlock graphs and real workloads.

### 15.5. Optimistic Concurrency

For low-contention data, use a version column to detect concurrent updates:

~~~sql
UPDATE products
SET price = :new_price,
    version = version + 1
WHERE product_id = :id
  AND version = :expected_version;
~~~

If 0 rows are updated, the version changed or the row disappeared; the application reloads and handles the conflict. This eliminates multi-step application-level locking across think time, though the `UPDATE` still takes locks briefly during execution. It does not replace transactions for multi-row invariants.

### 15.6. Intentional Pessimistic Locking

When exclusive control is required, locking reads such as `SELECT ... FOR UPDATE` or engine equivalents protect invariants. Keep the transaction short, lock only required rows, and enforce appropriate timeouts.

Do not attach `FOR UPDATE` to every read query. Use it only when business logic must lock before deciding an update, with full awareness of lock scope, index access paths, and access order.

## 16. Timeouts and Retries

### 16.1. Lock Timeout

A lock timeout caps how long an operation waits for a lock. It stops requests from hanging indefinitely without fixing the blocker itself. Upon timeout, the transaction may require explicit rollback depending on engine behavior; handle this cleanly in application code.

### 16.2. Statement Timeout and Transaction Deadline

Statement timeouts cap single-statement execution; transaction deadlines cap overall transaction duration. Both differ from lock timeouts. A statement can run long on CPU/I/O with zero lock wait; conversely, a statement doing tiny work can spend nearly its entire timeout waiting on a lock.

### 16.3. Controlled Retries

Retries suit deadlock victims or transient lock timeouts when operations are safe to re-run. Apply:

- Bounded retry attempts.
- Exponential backoff with jitter.
- Idempotency keys or optimistic version checks.
- Overall request deadlines.
- Metrics for retry counts and retry success rates.

Avoid tight immediate retries; colliding transactions will keep clashing and create a retry storm. Never retry non-idempotent operations without confirming whether the prior transaction committed or rolled back.

## 17. Deadlocks: Capture Graphs and Fix Lock Ordering

### 17.1. Read the Deadlock Graph

A deadlock graph typically reveals:

- Participating transactions/processes.
- Resources held by each transaction.
- Resources awaited by each transaction.
- Lock modes and involved tables/indexes.
- SQL statements or execution stacks at the moment of deadlock.
- Which transaction was picked as the victim.

Reconstruct access order from the graph. If A held `Customer` and waited on `Order` while B held `Order` and waited on `Customer`, standardize ordering or narrow transaction scope.

### 17.2. Retrying Deadlocks Is Not a Permanent Cure

Retrying victims helps individual requests recover temporarily without eliminating deadlocks. If deadlock rates are elevated, fix queries, indexes, or transaction ordering. Track deadlock rates by query fingerprint over time rather than cumulative totals since startup.

### 17.3. Separate Deadlocks from Lock Timeouts

The deadlock detector finds wait cycles and proactively picks a victim. Lock timeouts occur when a waiter exceeds its wait threshold without requiring a cycle. Each has a different investigation path and should not be lumped into a single metric.

## 18. Case Study: One Idle Transaction Blocking Many Requests

An API updates order status and inserts a history row inside a transaction. After updating `orders`, code calls a shipping service to fetch a tracking number before inserting history and committing. The external service occasionally takes 8 seconds.

Meanwhile:

- Transaction A holds the lock on the `orders` row throughout the network call.
- Request B tries to update the same order and blocks behind A.
- Request C tries a locking read or related status update and blocks behind B or A.
- Connection pool active and pending counts climb.
- API p99 spikes even though database CPU stays low.

### 18.1. Verification Steps

1. Capture blocker/waiter snapshots and transaction ages.
2. Identify the root session's owning API via application name and host.
3. Check the most recent SQL and locked resource.
4. Correlate with application traces showing the shipping service call duration.
5. Compare query duration against total transaction duration.

### 18.2. Resolution

Move the shipping tracking call outside the lock-holding transaction. Commit the order in a `PENDING_SHIPMENT` state alongside an outbox event; a worker calls the shipping service and updates status in a separate short transaction. Design idempotency and explicit states to handle retries or external failures.

After deploying, re-measure transaction age, lock waits, blocked sessions, pool pending counts, and p99. If lock waits drop while query CPU rises, inspect execution plans next—fixing one constraint can expose the next bottleneck.

## 19. Case Study: An `UPDATE` Scanning Too Many Rows

An expiration job runs:

~~~sql
UPDATE sessions
SET state = 'EXPIRED'
WHERE state = 'ACTIVE'
  AND expires_at < CURRENT_TIMESTAMP;
~~~

If the table is huge and lacks a suitable index, the database scans many pages and updates many rows inside one transaction. Online requests creating or extending sessions block on touched rows or pages; logs grow and transaction duration stretches.

Workflow:

1. Inspect the actual execution plan, rows read, and rows updated.
2. Check the ratio of `ACTIVE` rows and the distribution of `expires_at`.
3. Evaluate a selective index, such as one covering `state` and `expires_at`.
4. Test key-range or partition/time-range batching.
5. Commit per batch and persist checkpoints for safe restart after errors.
6. Monitor lock waits, log generation, I/O, and live request latency.

An index can slash rows scanned while adding overhead to `INSERT`/`UPDATE` traffic on the table. Test on production-like data and measure overall read/write throughput before rolling out.

## 20. Step-by-Step Lock-Latency Investigation Workflow

1. **Confirm symptoms:** When did p95/p99 latency, timeouts, pool waits, blocked sessions, or deadlocks rise?
2. **Classify waits:** Locks, I/O, CPU, memory, latches, or network/client delays?
3. **Build the blocking tree:** Identify waiters, direct blockers, and head blockers.
4. **Measure transaction age:** Compare transaction age, query age, and lock hold time.
5. **Identify the owner:** Which application, user, host, job, or migration owns the blocker?
6. **Inspect SQL and plans:** Predicates, indexes, actual rows, scans, lookups, and lock scope.
7. **Evaluate isolation:** Locking reads, MVCC snapshots, metadata locks, and row versioning.
8. **Assess blast radius:** Waiter counts, connection pools, log/undo/version stores, replication, and SLOs.
9. **Intervene safely:** Wait, cancel, roll back, or terminate per owner and runbook; monitor rollback.
10. **Fix root cause:** Shrink transactions, tune access paths, batch writes, standardize ordering, or adjust timeouts/concurrency.
11. **Re-test:** Concurrent load, deadlocks, timeouts, exceptions, and retries.
12. **Verify recovery:** Lock wait p95/p99, transaction age, blocked sessions, throughput, and latency return to target.

## 21. Common Mistakes When Handling Blocking

- **Checking only running queries:** blockers may be `idle in transaction` with no active query.
- **Killing waiters:** aborts one waiting request while leaving the head blocker intact.
- **Confusing blocking with deadlocks:** blocking clears when the blocker finishes; deadlocks require breaking a cycle.
- **Only raising lock timeouts:** waiters hold connections longer and exhaust pools faster.
- **Lowering isolation recklessly:** eliminates waits at the risk of dirty reads or broken invariants.
- **Assuming row versioning removes all blocking:** writers, DDL, locking reads, and snapshot retention still cause contention.
- **Adding indexes without checking write cost:** speeds reads while slowing writes and growing logs and storage.
- **Running massive `UPDATE`s in one transaction:** holds broad locks, swells logs, and makes rollbacks costly.
- **Calling external APIs inside transactions:** holds locks across unpredictable network latency.
- **Retrying without backoff:** amplifies load and keeps colliding on the same locks.
- **Killing a blocker without checking rollback cost:** large rollbacks continue holding locks and burning I/O.
- **Relying only on cumulative wait stats:** misses windowed deltas during the incident.
- **Failing to save deadlock graphs:** loses proof of conflicting lock orders.
- **Ignoring metadata locks:** DDL can queue traffic even when DML looks normal.
- **Skipping post-fix measurement:** leaves you blind as to whether blocking dropped or shifted to CPU/I/O.

## 22. Prevention and Operations Checklist

### Application Design

- [ ] Transactions include only database operations needing atomicity.
- [ ] No HTTP calls, user waits, or message broker calls happen inside transactions.
- [ ] Every code path commits/rolls back and closes resources cleanly.
- [ ] Batches are sized properly with checkpoints and idempotency.
- [ ] Transactions modifying shared resources follow a consistent access order.
- [ ] Retries are bounded, backed off, and handle transaction outcomes explicitly.

### Database Design

- [ ] `UPDATE`/`DELETE` predicates have effective access paths.
- [ ] Statistics reflect current distributions and cardinality.
- [ ] New indexes are evaluated for both read gains and write overhead.
- [ ] Isolation levels match business invariants.
- [ ] Locking reads are used only where strictly required.
- [ ] DDL has metadata-lock plans and appropriate maintenance windows.

### Monitoring

- [ ] Track lock waits, blocked sessions, blocker age, and transaction age.
- [ ] Capture deadlock graphs/events and lock timeout counts.
- [ ] Monitor pool active/idle/pending counts and acquisition latency.
- [ ] Monitor log/undo/version-store pressure and replication lag where relevant.
- [ ] Correlate database sessions to code via query fingerprints and tracing.
- [ ] Alert on SLOs and windowed rates rather than cumulative totals alone.

## 23. Self-Check Exercises

**Exercise 1.** Database CPU is low, yet API p99 climbs, pending pool connections rise, and many queries show lock waits. What should you collect first?

*Hint:* Blocking tree, head blocker, transaction age, most recent SQL, lock resources, application/host, and waiter count. Low CPU never rules out an idle blocker.

**Exercise 2.** A session has executed no query for 30 seconds while sitting `idle in transaction`. Why can it still block another `UPDATE`?

*Hint:* It may still hold locks acquired by an earlier statement that has not committed or rolled back. Check lock lists and transaction age.

**Exercise 3.** Two transactions update `Customer` then `Order`, and `Order` then `Customer`, respectively. What can happen and how do you reduce it?

*Hint:* Deadlocks from reversed lock ordering. Standardize access order, shorten transactions, and retry victims with backoff.

**Exercise 4.** An `UPDATE` scans 5 million rows just to modify 100. What helps cut blocking?

*Hint:* Inspect actual plan and predicates; add a suitable index if net-beneficial, refresh statistics, batch updates, and shrink transaction scope.

**Exercise 5.** Why can raising lock timeout from 5 seconds to 60 seconds worsen an outage?

*Hint:* Waiters hold connections longer, draining pools faster and piling up requests. Timeouts only cap wait time; they do not remove blockers.

**Exercise 6.** After terminating a blocker, locks are not released immediately. What could be happening?

*Hint:* The database may be rolling back a large transaction; rollback takes time and retains resources/locks until completion.

**Exercise 7.** Under MVCC, what harm can a long read-only transaction cause even without blocking writers directly?

*Hint:* Old snapshots pin data versions, blocking vacuum/purge or inflating the version store.

## 24. Key Takeaways

Blocking happens when one session waits on a lock held by another; deadlocks are unresolvable wait cycles where the database typically picks and rolls back a victim. Blocking chains can cascade from a single head blocker across many requests, exhausting connection pools and spiking p99 even at low CPU.

Investigations must identify waiters, the root blocker, lock resources, transaction age, query age, application owners, and execution plans. Long transactions can stem from slow queries, huge batches, external service calls, or `idle in transaction` sessions. MVCC lowers certain reader-writer conflicts without eliminating writer conflicts, metadata locks, snapshot retention, or all wait types.

Minimize lock hold time with short transaction scopes, efficient access paths, controlled batches, consistent access ordering, and bounded timeouts/retries. During incidents, verify the blocker and rollback impact before canceling or terminating. Re-measure lock wait p95/p99, transaction age, blocked sessions, throughput, and latency to confirm the root cause is resolved.
