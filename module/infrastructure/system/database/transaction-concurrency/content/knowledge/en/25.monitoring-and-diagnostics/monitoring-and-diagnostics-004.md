# Analyzing Wait Events, Lock Waits, and Statement Execution Time

When a SQL statement runs slowly, looking only at total elapsed time is rarely enough to identify the cause. The statement may be spending CPU processing many rows, waiting to read data from disk, waiting for another transaction to release a lock, waiting to flush commit logs, or it may have already finished on the database while the application is still fetching and processing the results.

To diagnose accurately, combine three perspectives:

- **Wait event:** what the session or request is waiting on at the moment of observation.
- **Lock wait:** a specific category of wait that occurs when a lock request conflicts with an existing held or previously queued lock.
- **Execution time:** the time consumed by the statement or request, broken down into CPU execution, in-database waits, and time spent outside the database.

These concepts answer three distinct questions: what the system is doing, why it cannot proceed, and where total time is being spent. Wait event names and diagnostic tools differ across PostgreSQL, Oracle, MySQL, and SQL Server, yet the analytical workflow applies broadly.

## 1. Statement Elapsed Time Does Not Equal CPU Time

Suppose a request runs an `UPDATE` and takes 8 seconds to return. You cannot conclude that the database spent 8 seconds of continuous CPU time.

Actual elapsed time may break down into:

```text
Total time observed by the application
│
├── Waiting for a connection from the pool
├── Sending the request over the network
├── SQL parsing / planning / execution
│   ├── CPU time
│   ├── Lock wait
│   ├── I/O wait
│   ├── Log / commit wait
│   └── Internal resource or synchronization wait
├── Streaming result rows back to the client
└── Mapping, processing, and serialization in the application
```

These components may overlap or be measured at different layers, so they do not always add up linearly. However, breaking them apart prevents mistaking a lock-bound query for a CPU-heavy query.

### Time Metrics to Distinguish

| Metric | Meaning | Question Answered |
|---|---|---|
| Wall-clock / elapsed time | Time elapsed from start to finish | How long did the caller have to wait? |
| CPU time | CPU time spent executing work | How long did the database actually compute? |
| Wait time | Time the session spent waiting on an event or resource | What held the work back? |
| Database execution time | Time measured at the database layer per engine definition | How long did database-side processing take? |
| Application response time | Time from the application/client perspective | How long did the entire request take? |

For example, a SQL statement may show 8 seconds elapsed time, 0.2 seconds CPU time, and 7.5 seconds lock wait. In that case, find the transaction holding the lock; tuning SQL execution logic alone will not fix the primary cause.

## 2. What Is a Wait Event?

An active session alternates between running on CPU and waiting for a condition before continuing. When it cannot progress because it is waiting, the DBMS may record a **wait event** or equivalent wait state.

Common wait categories include:

- **Lock:** waiting for a row, table, or resource lock held by another transaction.
- **I/O:** waiting to read blocks or write data.
- **Log/commit:** waiting for redo/WAL log flush to durable storage or commit completion.
- **Memory/buffer:** waiting on buffers, latches, or shared memory structures.
- **Network/client:** waiting for the client to consume data or send the next request.
- **Parallel execution:** waiting on parallel workers or inter-process synchronization.
- **Internal synchronization:** waiting on an internal structure protected by a latch, mutex, or other synchronization primitive.

Exact names and classifications vary by DBMS. A dramatic-sounding wait event name is not automatically a problem; evaluate duration, frequency, affected sessions, and correlation with slow requests.

### Active Sessions vs. Idle Sessions

In many engines, a session is considered active if it is executing work or waiting for a resource required to complete that work. An idle session is typically waiting for the client to send the next statement. Idle waiting generally does not indicate a database bottleneck.

Examples:

- An `active` session waiting on `Lock`: a SQL request is blocked.
- An `active` session waiting on `IO`: the statement needs data from storage.
- An `idle` session waiting on client: the application holds a connection without sending new SQL.
- An `idle in transaction` session: the application opened a transaction and is not currently sending statements; the transaction may still hold locks and impact other sessions.

In particular, a session executing no SQL at snapshot time can still be a blocker because its transaction has neither committed nor rolled back.

## 3. Lock Wait Is a Wait Caused by Lock Contention

When a transaction requests a lock mode incompatible with a lock currently held, the DBMS must delay the request until the conflict clears.

Example:

```text
T1: BEGIN
T1: UPDATE accounts SET balance = balance - 100 WHERE id = 7
    → acquires write lock on account row 7

T2: BEGIN
T2: UPDATE accounts SET balance = balance + 50 WHERE id = 7
    → needs conflicting lock on the same row, must wait on T1

T1: COMMIT
T2: resumes
```

Session T2 appears in a lock-waiting state. Session T1 is the direct blocker. If T1 is itself waiting on another session, trace the wait chain to find the **root blocker** (the head session holding the resource that stalls the whole chain).

### Blocking Does Not Equal Deadlock

Blocking occurs when one session waits on another. Once the blocker proceeds and commits, the wait queue can clear.

A deadlock occurs when sessions wait on one another in a cycle. Example:

```text
T1 holds lock A, waits for lock B
T2 holds lock B, waits for lock A

Wait-for graph:
T1 ─────▶ T2
▲         │
└─────────┘
```

The deadlock detector typically picks one transaction as a victim and rolls it back. With ordinary blocking, the DBMS does not necessarily abort the blocker; the waiting session keeps waiting until the lock is released or a timeout occurs.

### A Lock Wait Is Not Necessarily the Waiting Query's Fault

A simple `UPDATE` with an optimal execution plan can still take seconds because another transaction holds the lock too long. The waiting statement is the victim of contention; the root cause may lie in the lock-holding transaction, application logic, or lock acquisition order.

## 4. Reading Blocker and Blocked Session Details

When observing a lock wait, record at minimum:

- Waiting session/request.
- Session holding the lock or blocking the request.
- Contended resource: row, table, key, page, metadata, or other resource type.
- Held lock mode and requested lock mode.
- Wait start time and elapsed wait duration.
- Current SQL of both the blocked session and the blocker.
- When the blocker's transaction started, how much data it modified, and whether it has committed or rolled back.

### Blocker Chains

Example:

```text
T3 waits on T2
T2 waits on T1
T1 waits on no one, but holds lock A

Root blocker = T1
```

Addressing only T3 leaves the wait unresolved because the root cause remains. Trace backward up the chain to the session that is unblocked and holding the root resource.

### Lock Queues and Multiple Waiters

One blocker can stall many sessions. One session can also request multiple resource types. Consequently, waiter count and affected session count can matter more than the wait duration of a single SQL statement.

Do not look at one lock wait row and conclude the entire database is stalled. Scope the blast radius: one row, one table, a specific transaction group, or system-wide queries.

## 5. Workflow for Analyzing a Long-Running Statement

A practical diagnostic workflow follows this order:

1. **Define the scope:** which requests are slow, when did it start, how long does it last, is it isolated or recurring?
2. **Capture statement identity:** SQL text or query ID/hash, session ID, transaction ID, application/endpoint, and start timestamp.
3. **Inspect current state:** is the session burning CPU or waiting? If waiting, on which wait type/event?
4. **If lock wait:** find the blocker, trace the wait chain, and check how long the blocker's transaction has been open.
5. **If non-lock wait:** inspect the wait category such as I/O, log, memory, or parallelism; identify which resource is constrained.
6. **Inspect the execution plan:** estimated vs. actual rows, indexes, joins, sorts, scans, and plan changes.
7. **Compare with history:** compare against normal runs, execution frequency, p95/p99, and when slowdown began.
8. **Formulate a hypothesis and verify:** make one controlled change, re-measure, and check impact on other workloads.

Crucially, capture diagnostics while the incident is active. If you only check logs after the blocker commits, wait relationships may already be gone.

## 6. Analyzing by Wait Category

### Lock Wait

Focus on the blocker, transaction age, lock modes, resources, and operation ordering. Helpful questions:

- Does the blocker have an open transaction with no active SQL running?
- Is the blocker calling external APIs or waiting on user input while holding locks?
- Is a batch transaction updating too many rows at once?
- Are concurrent code paths acquiring multiple locks in opposite orders?
- Would an appropriate index shrink the locked row range or shorten lock hold duration?

### I/O Wait

A session waiting on I/O may be reading many blocks, hitting slow storage, or waiting on writes. Check:

- Logical vs. physical reads.
- Rows processed vs. data volume returned.
- Whether the execution plan uses an inappropriate full scan, large join, or sort spill.
- Storage latency and queue depth.
- Whether multiple queries contend for I/O or one query dominates.

Not every full table scan is bad; for small tables or queries reading most rows, a scan can outperform index lookups.

### CPU-Bound

If a session consumes high CPU with minimal wait time, examine the execution plan and workload volume:

- Actual rows vastly exceeding estimated rows.
- Suboptimal join order or join method.
- Expensive functions or expressions evaluated across many rows.
- Large sorts or hash aggregations.
- Plan regression after statistics updates, bind value changes, or engine upgrades.

High CPU time indicates heavy computation, but does not by itself pinpoint which operator is expensive. Read the plan and actual row statistics.

### Log/Commit Wait

If commit latency spikes, sessions may be waiting for log flushes or synchronous durability writes. Inspect commit rate, transaction batching, log storage performance, and durability settings. Never arbitrarily weaken durability guarantees just to hide commit waits.

### Network/Client Wait

The database may have produced the result set while the client reads slowly or holds cursors open. Inspect row counts, payload size, fetch size, network throughput, and client-side mapping time. Tuning SQL will not help if the bottleneck is client result consumption.

## 7. Execution Time: Single Run vs. Aggregated Metrics

A statement can execute many times. When reviewing aggregated stats, clarify whether numbers represent totals, averages, or percentiles.

Example:

| Query | Executions | Total Elapsed | Average per Run |
|---|---:|---:|---:|
| Q1 | 1 | 5 s | 5 s |
| Q2 | 10,000 | 100 s | 10 ms |
| Q3 | 100 | 80 s | 800 ms |

Q1 had a single very slow execution. Q2 is fast per run yet consumes substantial total database time due to high call volume. Q3 is a prime optimization candidate because each run takes nearly a second across 100 executions.

Metrics to evaluate together:

- Execution count (`executions` or request count).
- Total elapsed time.
- Mean elapsed time per execution.
- CPU time and wait time if available.
- Rows returned or modified.
- Logical reads, physical reads, and writes.
- p50, p95, and p99 latency per request or query fingerprint.
- Error, timeout, and retry rates.

Averages can hide tail latency. If 99% of requests take 20 ms while 1% take 8 seconds, user impact can still be severe. Use percentiles and histograms where supported.

## 8. Execution Plans Explain the Execution Phase

Wait events tell you what a session is waiting on at observation time; execution plans tell you how the database intends to execute or executed the query.

When reading a plan, inspect:

- Table/index scans and row counts read.
- Join methods and join order.
- Estimated rows vs. actual rows.
- Sorts, hashes, aggregations, and spills to temporary storage.
- Whether predicates leverage indexes effectively.
- Whether bind parameters alter the plan.
- Whether the plan hash/query plan changed compared to when the query ran well.

A plan that looks optimal can still run slowly due to lock waits. Conversely, having zero lock waits does not mean a plan is good; the statement may be burning excessive CPU or I/O.

### Be Careful with EXPLAIN ANALYZE

Tools like `EXPLAIN ANALYZE` actually execute the statement to collect runtime metrics. For `SELECT`, running it can impose heavy load; for DML, it modifies data. Run it only in appropriate environments with full awareness of side effects. For DML in PostgreSQL, wrapping in a transaction followed by `ROLLBACK` can be used in safe test contexts, but never assume rollback reverses side effects outside the database.

## 9. PostgreSQL: Inspecting Wait Events and Blockers

PostgreSQL provides `pg_stat_activity` for session states, current statements, and wait events. `pg_blocking_pids()` finds PIDs blocking a given backend.

### Viewing Active Sessions and Wait Events

```sql
SELECT pid,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - query_start AS query_age,
       now() - xact_start AS transaction_age,
       left(query, 300) AS query_text
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY query_start;
```

Key columns:

- `state`: backend state such as `active`, `idle`, or `idle in transaction`.
- `wait_event_type`: wait category, such as `Lock`, `IO`, `Client`, or `LWLock` depending on version.
- `wait_event`: specific wait event name.
- `query_start`: timestamp when the current statement began.
- `xact_start`: timestamp when the transaction began.
- `application_name`: ties the session back to a service or worker.

For an `idle` session, `query_start` still reflects the most recent statement and does not mean that statement is currently running. Read `state` alongside timestamp columns.

### Finding Blockers of Waiting Sessions

```sql
SELECT blocked.pid AS blocked_pid,
       blocked.application_name AS blocked_app,
       now() - blocked.query_start AS blocked_query_age,
       blocker.pid AS blocker_pid,
       blocker.application_name AS blocker_app,
       blocker.state AS blocker_state,
       now() - blocker.xact_start AS blocker_xact_age,
       left(blocker.query, 300) AS blocker_query
FROM pg_stat_activity AS blocked
JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
  ON TRUE
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocker_pid
ORDER BY blocked.query_start;
```

If the blocker is `idle in transaction`, investigate in application code why the transaction did not end. It likely ran an `UPDATE` and then waited on other processing before committing.

### Inspecting Held and Waiting Locks

```sql
SELECT a.pid,
       a.state,
       l.locktype,
       l.mode,
       l.granted,
       l.relation::regclass AS relation_name,
       a.wait_event_type,
       a.wait_event
FROM pg_locks AS l
JOIN pg_stat_activity AS a
  ON a.pid = l.pid
WHERE NOT l.granted
   OR a.pid IN (
       SELECT unnest(pg_blocking_pids(pid))
       FROM pg_stat_activity
   )
ORDER BY a.pid;
```

`pg_locks` represents many lock types, not only row locks. PostgreSQL tracks tuple-level conflicts via tuple headers combined with transaction ID locks; hence not every held row lock appears as a standalone row in `pg_locks`. Using `pg_blocking_pids()` is usually more direct for identifying blockers.

### Statement Statistics with pg_stat_statements

If the `pg_stat_statements` extension is installed and enabled, inspect top time-consuming queries:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       rows,
       shared_blks_hit,
       shared_blks_read,
       left(query, 250) AS query_text
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

These numbers are cumulative since statistics were last reset or since instance startup per configuration. To measure activity over a window, take two snapshots and compute deltas; never treat cumulative totals as the duration of a single request.

## 10. MySQL InnoDB: Data Lock Waits and Statement Timing

MySQL 8.0 with InnoDB exposes lock metrics through Performance Schema. Common tables include `data_locks`, `data_lock_waits`, `events_statements_current`, and history tables if enabled.

### Viewing Lock Wait Relationships

```sql
SELECT w.REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx_id,
       r.OBJECT_SCHEMA,
       r.OBJECT_NAME,
       r.INDEX_NAME,
       r.LOCK_TYPE AS waiting_lock_type,
       r.LOCK_MODE AS waiting_lock_mode,
       b.ENGINE_TRANSACTION_ID AS blocking_trx_id,
       b.LOCK_TYPE AS blocking_lock_type,
       b.LOCK_MODE AS blocking_lock_mode
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS r
  ON r.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS b
  ON b.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID;
```

Column names and privileges vary across MySQL/MariaDB versions; the query above targets MySQL 8.0 Performance Schema. Use `SHOW ENGINE INNODB STATUS` for additional recent transaction and deadlock details when needed.

### Viewing Currently Executing Statements

```sql
SELECT THREAD_ID,
       EVENT_ID,
       SQL_TEXT,
       TIMER_WAIT,
       LOCK_TIME,
       ROWS_EXAMINED,
       ROWS_SENT
FROM performance_schema.events_statements_current
WHERE SQL_TEXT IS NOT NULL;
```

`TIMER_WAIT` is recorded in Performance Schema time units (typically picoseconds in MySQL 8.0). Convert units accurately when reporting. `LOCK_TIME` in statement events does not replace analyzing the full InnoDB lock wait graph; use `data_lock_waits` to pinpoint specific blockers.

Historical statements can be queried if history consumers and instrumentation are enabled. Not every deployment collects all events; if tables are empty, check Performance Schema configuration and permissions before concluding no waits occurred.

## 11. SQL Server: wait_type and blocking_session_id

SQL Server provides Dynamic Management Views (DMVs) for running requests, wait tasks, locks, and execution plans.

### Viewing Running Requests and Blockers

```sql
SELECT r.session_id,
       r.status,
       r.command,
       r.wait_type,
       r.wait_time,
       r.wait_resource,
       r.blocking_session_id,
       r.cpu_time,
       r.total_elapsed_time,
       r.logical_reads,
       r.reads,
       r.writes,
       DB_NAME(r.database_id) AS database_name,
       SUBSTRING(
           txt.text,
           (r.statement_start_offset / 2) + 1,
           ((CASE r.statement_end_offset
               WHEN -1 THEN DATALENGTH(txt.text)
               ELSE r.statement_end_offset
             END - r.statement_start_offset) / 2) + 1
       ) AS current_statement
FROM sys.dm_exec_requests AS r
OUTER APPLY sys.dm_exec_sql_text(r.sql_handle) AS txt
WHERE r.session_id <> @@SPID
ORDER BY r.total_elapsed_time DESC;
```

Notable columns:

- `wait_type`: the request's current wait type.
- `wait_time`: how long the request has been waiting on the current wait in DMV units.
- `blocking_session_id`: session blocking the request, if any.
- `cpu_time`: cumulative CPU time of the request.
- `total_elapsed_time`: cumulative elapsed time of the request.
- `logical_reads`, `reads`, `writes`: I/O and data access counters.

A request with a non-zero `blocking_session_id` must be traced to the blocking session. The blocker may no longer have an active request in `sys.dm_exec_requests` if the session is idle with an open transaction; in that case inspect `sys.dm_exec_sessions`, `sys.dm_tran_session_transactions`, and lock DMVs.

### Viewing Waiting Locks

```sql
SELECT request_session_id,
       resource_type,
       request_mode,
       request_status,
       resource_associated_entity_id
FROM sys.dm_tran_locks
WHERE request_status = 'WAIT';
```

Combine `sys.dm_os_waiting_tasks`, `sys.dm_exec_requests`, and `sys.dm_tran_locks` to uncover wait relationships, involved sessions, and contended resources. DMVs require appropriate server state permissions; exact permission names vary by SQL Server version.

### Query Store

Query Store persists query history, execution plans, and runtime statistics across time intervals. It is valuable for detecting plan regressions and comparing runtimes before and after a change. Query Store shows historical trends; to identify an immediate live blocker, DMV snapshots during the incident remain necessary.

## 12. Oracle: Wait Events, Sessions, and SQL Statistics

Oracle tracks session wait events and exposes dynamic performance views for diagnostics.

### Viewing Waiting Sessions

```sql
SELECT sid,
       serial#,
       username,
       status,
       event,
       wait_class,
       state,
       seconds_in_wait,
       blocking_session,
       sql_id,
       prev_sql_id
FROM v$session
WHERE username IS NOT NULL
ORDER BY seconds_in_wait DESC;
```

Useful fields:

- `EVENT`: current or most recent wait event depending on session state.
- `WAIT_CLASS`: wait category such as Application, Concurrency, User I/O, System I/O, Commit, or Network.
- `STATE`: indicates whether the session is currently waiting; must be read alongside `EVENT`.
- `SECONDS_IN_WAIT`: wait duration recorded for the current or last wait depending on `STATE`.
- `BLOCKING_SESSION`: blocking session if identified by Oracle.
- `SQL_ID` and `PREV_SQL_ID`: current and previous SQL IDs.

Do not simply sort all sessions by `SECONDS_IN_WAIT` and treat the top row as the cause. Read `STATE`, `EVENT`, `WAIT_CLASS`, and blocker together; a session no longer waiting may still retain its last wait values.

### Viewing Locks

```sql
SELECT s.sid,
       s.serial#,
       s.username,
       s.event,
       s.blocking_session,
       l.type,
       l.id1,
       l.id2,
       l.lmode,
       l.request,
       l.block
FROM v$lock l
JOIN v$session s
  ON s.sid = l.sid
WHERE l.request > 0
   OR l.block = 1;
```

`LMODE` represents the held lock mode; `REQUEST` is the requested mode. `ID1` and `ID2` identify the resource according to lock `TYPE`, and must be interpreted relative to `TYPE`. Not all locks are row locks; Oracle uses many enqueue and internal lock types.

### Viewing SQL Statistics

```sql
SELECT sql_id,
       child_number,
       executions,
       elapsed_time,
       cpu_time,
       buffer_gets,
       disk_reads,
       rows_processed
FROM v$sql
WHERE executions > 0
ORDER BY elapsed_time DESC
FETCH FIRST 20 ROWS ONLY;
```

Times in `V$SQL` are cumulative cursor statistics, not elapsed time of a single execution. Compare two snapshots to compute deltas and divide by the delta in executions. Account for child cursors because the same `SQL_ID` can have multiple child cursors and plans.

Oracle ASH/AWR can aid historical analysis of active sessions, SQL IDs, and wait events. These features carry specific version, configuration, and licensing requirements; verify entitlement before relying on them in production.

## 13. Why Inspect Both the Blocker and the Blocked SQL?

Suppose request T2 takes 20 seconds and reports a lock wait. T2's SQL merely updates one row by primary key, normally taking a few milliseconds. Blocker T1 updated that row and then held its transaction open while calling an external API that took 20 seconds.

Optimizing T2's SQL alone will not make the problem disappear. The fix is to shorten T1's transaction, avoid holding locks across network calls or user waits, and redesign transaction boundaries.

When analyzing, examine:

- **Blocked SQL:** which statement is waiting and what lock does it need?
- **Blocking SQL:** which statement acquired the lock? Is it still running, or is its transaction idle?
- **Transaction context:** when did the transaction begin, were there earlier statements, and how many rows were modified?
- **Application context:** which request/worker opened the transaction, and is it waiting on I/O outside the database?

The blocker's current SQL may differ from the earlier statement that acquired the lock. Hence, review current SQL, previous SQL, transaction age, and application logs/traces if available.

## 14. Distinguishing Lock Waits, Latch/Mutex Waits, and I/O Waits

Names vary across DBMSs, yet these three categories have distinct causes:

| Wait Category | Resource | Example Investigation Path |
|---|---|---|
| Lock wait | Transaction-coordinated data/metadata resource | Find blocker, lock mode, transaction age, lock acquisition order |
| Latch/mutex/internal synchronization | Shared internal engine structure | Inspect buffer/cache/metadata contention, concurrency level, and workload |
| I/O wait | Storage or I/O subsystem | Inspect block reads/writes, storage latency, query plan, and queue depth |

Avoid calling every type of wait a "lock". A session waiting on an internal latch is not necessarily blocked by another transaction; killing a random session may not fix the actual bottleneck.

## 15. Measuring Timing Across Application and Database Layers

To separate database slowness from application slowness, record timestamps tagged with a correlation ID:

```text
request_received
connection_acquired
sql_sent
first_row_received
last_row_received
transaction_committed
response_sent
```

From these milestones you can compute:

- Connection pool wait time.
- Time from sending SQL to receiving the first row.
- Time to fetch the full result set.
- Commit duration.
- Application mapping/serialization and response time.

Example:

| Phase | Duration |
|---|---:|
| Connection wait | 1,500 ms |
| Database execute to first row | 80 ms |
| Fetch 50,000 rows | 4,000 ms |
| Mapping and serialization | 2,000 ms |
| Total response | 7,580 ms |

In this example, initial execution took only 80 ms. Most latency came from fetching a huge result set, client processing, and waiting for a connection. Plan optimization alone would barely improve user experience.

### Safe Instrumentation

- Attach request ID/trace ID to application logs.
- Record database session ID or connection metadata where feasible.
- Log query fingerprints/SQL IDs instead of sensitive literal data.
- Log start time, end time, and row counts processed.
- Avoid logging passwords, tokens, card numbers, or sensitive bind values.
- Use sampling or log caps so instrumentation itself does not overload the system.

## 16. Incident-Time Snapshots vs. Interval Statistics

A DMV/view snapshot shows where sessions stand at the exact query moment. If the blocker committed before you captured it, the wait may be gone.

For recurring issues, collect periodically or use historical tools to inspect:

- Which wait events spiked during the slow interval.
- Which query fingerprints saw increased elapsed time, CPU, or reads.
- Which tables or keys concentrated lock waits.
- Which sessions frequently appear as blockers.
- Which timestamps saw transaction ages climb.
- Whether p95/p99 latency shifted after a deployment or data change.

Aggregated metrics are usually cumulative counters. Compute deltas between two snapshots with matching scope and interval, and watch for counter resets on restarts or extension resets.

## 17. End-to-End Incident Analysis Example

Suppose an order-status update API intermittently takes 15 seconds.

### Initial Observations

- API p95 latency jumped from 100 ms to 15 seconds.
- The request's database session shows wait category `Lock`.
- Another session holds a lock on the corresponding `orders` row.
- The blocker session is idle, yet its transaction age is 18 seconds.

### Tracing the Blocker

Application logs show the blocker executed `UPDATE orders`, then called a shipping service before committing. Throughout that service call, the transaction held the lock on the order row.

### Root Cause

The transaction held locks far longer than necessary because external network work sat inside the database transaction boundary.

### Design Change

1. Inside a short transaction, update the order and insert an outbox event.
2. Commit the transaction to release locks.
3. Have a worker read the outbox and call the shipping service post-commit.
4. Implement retries and idempotency in the worker to avoid duplicate calls.

### Re-Measure

- Lock waits on order rows drop.
- Transaction age shrinks.
- API latency returns near baseline.
- Shipping call latency is measured independently in the worker.

This example illustrates that diagnostics must connect wait events to transactions and application flows. Looking only at SQL names or elapsed time numbers is insufficient to determine the root cause.

## 18. Choosing Remediation After Finding the Root Cause

| Finding | Usually Appropriate Action |
|---|---|
| One blocker holding locks too long | Shorten transaction, end transactions early, move non-DB waits outside lock scope |
| Multiple transactions locking resources in opposite order | Standardize lock acquisition order; handle deadlocks and retries |
| Query reading too many blocks | Review filters, indexes, partition pruning, and execution plan |
| High CPU with minimal waits | Inspect actual rows, joins, sorts, expressions, and plan regressions |
| High commit/log waits | Investigate log I/O, commit rate, storage, and appropriate batching |
| High connection pool wait while DB is idle | Check connection leaks, pool sizing, transaction duration, and app concurrency |
| High fetch/network/client wait | Reduce rows/columns, paginate, tune fetch size, and optimize client handling |
| Only p99 elevated | Analyze outliers, lock chains, parameter skew, and tail latency instead of averages |

Do not blindly increase connection pool sizes, timeouts, or worker counts. If the database is already lock- or CPU-bound, raising concurrency can increase waiter counts and worsen degradation.

## 19. When Should You Kill a Blocker?

Terminating a session or transaction can release locks, yet it can also trigger a large rollback, prolong waits, and discard completed work. Before killing, check:

- Which session is truly the root blocker?
- Is the transaction valid business work in progress?
- Will the resulting rollback be large?
- Can the application catch the error and retry safely?
- Is the session running an important migration, batch job, or admin task?
- Can the transaction finish naturally or be resolved by its owner?

If termination is required, use the proper DBMS mechanism under operational procedures. For instance, PostgreSQL has `pg_cancel_backend()` to cancel a query and `pg_terminate_backend()` to terminate a backend; the two actions have different effects. SQL Server has `KILL` session, and rollback can take time. Oracle has its own session management commands. Never run kill commands solely because a session has a long duration without understanding its transaction state.

## 20. Common Diagnostic Mistakes

| Mistake | Why It Is Wrong | Better Approach |
|---|---|---|
| Seeing high elapsed time and concluding high CPU usage | Elapsed time includes wait time | Compare CPU, wait time, and application timing |
| Seeing a lock wait and tuning only the blocked SQL | The cause may lie in the blocker | Find the blocker and root blocker; inspect transaction context |
| Seeing an idle session and assuming it is unrelated | `idle in transaction` can still hold locks | Check transaction age and held locks |
| Treating every wait event as abnormal | Many waits are normal in healthy workloads | Evaluate duration, ratio, frequency, and impact |
| Calling every lock wait a deadlock | One-way blocking has no cycle | Build a wait-for graph to verify cycles |
| Looking only at average query time | Averages hide outliers | Inspect p95/p99, histograms, and execution counts |
| Treating cumulative counters as single-request metrics | Counters accumulate since reset | Compute deltas across clear intervals and scopes |
| Running `EXPLAIN ANALYZE` in production carelessly | It executes the query and adds load or mutates data | Verify impact, use safe environments, and capture plans safely |
| Killing the longest-running session | That session may not be the blocker | Identify the root blocker and assess rollback cost before killing |
| Immediately raising timeouts or connection pools | Can mask or amplify contention | Find the root cause first, then tune with measurements |

## 21. Self-Check Scenarios

**Scenario 1:** A SQL statement takes 10 seconds, with 100 ms CPU time and 9 seconds lock wait. What should you investigate first?

**Answer:** Find the blocker, the locked resource, and the lock-holding transaction. The blocked SQL may already have a good plan; most of its time was spent waiting on a lock.

**Scenario 2:** T1 blocks T2, while T1 is not waiting on any resource held by T2. Is this a deadlock?

**Answer:** No. This is one-way blocking. T2 can proceed once T1 commits/rolls back or when a timeout/abort occurs. A deadlock requires a wait cycle.

**Scenario 3:** A PostgreSQL session is `idle in transaction` yet is blocking multiple other sessions. Why?

**Answer:** The session opened a transaction and likely acquired locks earlier, even though it is not currently sending statements. Locks remain held until the transaction ends.

**Scenario 4:** A query fingerprint has 20,000 executions, 200 seconds total elapsed time, and 10 ms average. Should it be ignored because each run is fast?

**Answer:** Not necessarily. Total consumed time is substantial due to high frequency. Inspect CPU, I/O, row counts, call frequency, and opportunities to reduce calls.

**Scenario 5:** SQL Server reports `blocking_session_id` for a request. What additional details should you gather?

**Answer:** Inspect the blocker session, transaction age, current/prior SQL, lock resources, and the rest of the blocker chain. The blocker might be idle with an uncommitted transaction.

**Scenario 6:** An API takes 8 seconds while database execution takes only 100 ms. What should you measure next?

**Answer:** Connection pool wait, request transit, result-set fetch, network, mapping/serialization, and application processing. Use correlation IDs to connect the milestones.

**Scenario 7:** Should you run `EXPLAIN ANALYZE` on a slow `DELETE` directly in production?

**Answer:** Do not run it casually because `EXPLAIN ANALYZE` executes the statement. Understand its impact, use a replica/test environment, or use a DBMS-safe plan capture method.

When diagnosing slow statements, decompose elapsed time into CPU, waits, and non-database time; identify the specific wait event; if it is a lock wait, locate the root blocker and lock-holding transaction; then cross-reference execution plans, row counts, and interval statistics. A solid conclusion pinpoints which sessions were affected, which resource caused contention, where the root cause sits, and which metrics prove the fix improved execution time.

## References by DBMS

- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html)
- [PostgreSQL — pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html)
- [MySQL 8.0 — Performance Schema Data Lock Tables](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-data-locks-table.html)
- [MySQL 8.0 — Performance Schema Statement Event Tables](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-statement-tables.html)
- [SQL Server — sys.dm_exec_requests](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-requests-transact-sql)
- [SQL Server — sys.dm_tran_locks](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-tran-locks-transact-sql)
- [Oracle Database — Managing Performance](https://docs.oracle.com/en/database/oracle/oracle-database/)
