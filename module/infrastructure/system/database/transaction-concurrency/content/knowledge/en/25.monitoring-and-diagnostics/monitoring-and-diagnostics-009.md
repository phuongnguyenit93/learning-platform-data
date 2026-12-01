# Distinguishing Lock Waits from Connection Starvation, CPU, or I/O

When an application's database calls slow down, typical symptoms include slow requests, query timeouts, connection pool exhaustion, and falling throughput. Those symptoms alone do not identify the root cause. A request may be slow because it is waiting for another transaction to release a lock, unable to get a connection from the pool, starved for database CPU, waiting on slow disk reads/writes, or spending too long transferring results over the network.

To diagnose accurately, determine **where time is being spent** and **which resource is preventing work from progressing**. Do not see a full connection pool and immediately assume the database lacks connections; the pool may be full because connections are pinned while queries wait on locks. Likewise, do not see a long-running query and immediately blame I/O; the query might simply be waiting on another transaction.

Four categories to distinguish:

- **Lock wait:** a transaction needs a resource currently held by another transaction.
- **Connection shortage or wait:** the application cannot borrow a connection from the pool, cannot open a new connection to the database, or the database is near/at its session limit.
- **CPU saturation:** the database has more runnable work than available CPU capacity, or a few queries consume excessive CPU.
- **I/O bottleneck:** data reads/writes, transaction logs, or storage are slow; queries wait for data pages or durable writes to finish.

These categories can occur together. For example, a query holds locks too long because a missing index forces a full table scan; the scan drives up I/O, other transactions wait on locks, the connection pool holds connections longer, and finally new requests time out acquiring a connection. Diagnosis must uncover the causal chain rather than picking a single elevated metric.

## 1. Start from the Request Path

A database-backed request typically traverses these stages:

```text
HTTP request arrives at application
        |
        v
Wait to acquire connection from pool
        |
        v
Open connection / authenticate if needed
        |
        v
Send SQL to database
        |
        v
Database plans and executes
   |       |        |         |
   |       |        |         +-- I/O wait
   |       |        +------------ Lock wait
   |       +--------------------- CPU execution
   +---------------------------- Other resource wait
        |
        v
Read results and transfer over network
        |
        v
Return connection to pool
        |
        v
HTTP response completes
```

Request duration can be decomposed into:

- `pool_acquire_time`: time waiting to obtain a connection.
- `connect_time`: time to establish a connection, DNS/TCP/TLS, and authentication when opening a new connection.
- `query_execution_time`: time the database spends executing the statement, including lock waits and I/O waits.
- `result_fetch_time`: time spent reading all result rows from the driver.
- `application_processing_time`: time spent processing before and after database calls.

Not every library exposes all of these spans out of the box. Combine connection pool metrics, JDBC/driver tracing, and database statistics to separate them.

For example: a request takes 8 seconds while SQL execution takes 100 ms; if `pool_acquire_time` accounts for 7.5 seconds, the bottleneck happens before SQL is ever sent. Conversely, if pool acquisition takes 2 ms while SQL runs for 7 seconds and the database reports `LCK_M_X`, investigate locks.

## 2. Initial Symptom Matrix

| Root Cause Group | Application Symptoms | Database / OS Symptoms | First Question to Ask |
|---|---|---|---|
| Lock wait | Requests touching the same data hang; selective timeouts | Blocked sessions present; lock-related wait types/events | Which session holds the lock, and why has its transaction not ended? |
| Pool/connection | `getConnection()` or pool acquire timeouts; rising pending borrowers | High session count or DB rejecting connections; sometimes DB looks idle | Is the app waiting on the pool or is the DB rejecting new connections? |
| CPU | Many unrelated queries slow down together; throughput drops despite low lock waits | High CPU, growing runnable queue, active queries burning CPU | Which SQL burns CPU and is its execution plan sensible? |
| I/O | Queries reading large data volumes or slow commits | High storage latency/queue depth; page read or log write waits | Is it waiting on data files, transaction logs, or storage hardware? |

Symptoms are only directional clues. High CPU can cause blockers to hold locks longer; lock waits can result from queries slowed down by I/O. Always inspect the exact same time window and operation.

## 3. Lock Waits: Finding Waiters and Blockers

A lock wait happens when a transaction needs a lock incompatible with one held by another transaction. The waiting session is the **waiter/blocked session**; the lock-holding session causing the stall is the **blocker/blocking session**.

```text
T1: BEGIN
T1: UPDATE account SET balance = ... WHERE id = 10
T1: not COMMITted yet, still holds lock on row account(10)

T2: BEGIN
T2: UPDATE account SET balance = ... WHERE id = 10
T2: waits for T1 to release lock
```

Looking only at T2, the query appears to run very slowly. Yet T2 is neither burning CPU nor reading disk; it is waiting on T1. Finding the blocker usually points more directly to the cause than tuning the waiter's SQL.

Collect:

- Session IDs of waiter and blocker.
- Lock type or blocked resource: row/key, page, table, metadata, or schema.
- Wait duration and wait type/event.
- Waiter's current SQL and blocker's most recent SQL.
- When the blocker's transaction started, how long it has been open, and whether it is idle.
- Whether the blocker is the head of the blocking chain or itself waiting on another session.
- Isolation levels, access paths, and indexes of the involved statements.

One blocker can stall multiple sessions, forming a **blocking chain**. The session at the head of the chain is normally the first place to inspect. However, the blocker does not have to be running SQL; it may have finished its statement while leaving the transaction open.

### SQL Server: Waiting Requests and Blockers

```sql
SELECT
    r.session_id,
    r.blocking_session_id,
    r.status,
    r.command,
    r.wait_type,
    r.wait_time,
    r.wait_resource,
    r.cpu_time,
    r.total_elapsed_time,
    DB_NAME(r.database_id) AS database_name,
    s.host_name,
    s.program_name,
    s.login_name,
    txt.text AS sql_text
FROM sys.dm_exec_requests AS r
JOIN sys.dm_exec_sessions AS s
  ON s.session_id = r.session_id
OUTER APPLY sys.dm_exec_sql_text(r.sql_handle) AS txt
WHERE r.session_id <> @@SPID
ORDER BY r.wait_time DESC;
```

Wait types starting with `LCK_M_` indicate lock waits, such as `LCK_M_X`, `LCK_M_S`, and `LCK_M_U`. `blocking_session_id` helps identify the blocking session. A value of `0` or `NULL` does not indicate a direct blocker; read it together with request status and other DMVs.

To view waiting locks:

```sql
SELECT
    request_session_id,
    resource_type,
    request_mode,
    request_status,
    resource_description
FROM sys.dm_tran_locks
WHERE request_status = 'WAIT'
ORDER BY request_session_id;
```

To locate long-open transactions and associated sessions:

```sql
SELECT
    st.session_id,
    at.transaction_id,
    at.transaction_begin_time,
    DATEDIFF(SECOND, at.transaction_begin_time, SYSDATETIME()) AS transaction_age_seconds,
    s.status AS session_status,
    s.host_name,
    s.program_name,
    s.login_name
FROM sys.dm_tran_active_transactions AS at
JOIN sys.dm_tran_session_transactions AS st
  ON st.transaction_id = at.transaction_id
JOIN sys.dm_exec_sessions AS s
  ON s.session_id = st.session_id
ORDER BY at.transaction_begin_time;
```

These DMVs require appropriate server-state permissions. Do not conclude from a single snapshot; re-query after a brief interval to see whether sessions are still waiting or blockers have changed.

### PostgreSQL: pg_stat_activity and pg_blocking_pids

PostgreSQL indicates waiting sessions via `wait_event_type` and `wait_event`. `wait_event_type = 'Lock'` is a primary lock-wait indicator.

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocking_pids,
    query
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY query_start NULLS LAST;
```

If `wait_event_type = 'Lock'`, take the PIDs from `pg_blocking_pids(pid)` and look them up in `pg_stat_activity`. Watch out for `state = 'idle in transaction'`: the session is not executing SQL yet still holds its transaction and locks.

You can also inspect existing locks:

```sql
SELECT
    l.pid,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.query
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a
  ON a.pid = l.pid
WHERE NOT l.granted
   OR l.pid IN
      (SELECT unnest(pg_blocking_pids(pid))
       FROM pg_stat_activity);
```

### MySQL InnoDB: data_lock_waits

In MySQL 8, Performance Schema exposes the relationship between waiting and lock-holding transactions:

```sql
SELECT
    req.ENGINE_TRANSACTION_ID AS waiting_trx_id,
    req.THREAD_ID AS waiting_thread_id,
    req.OBJECT_SCHEMA,
    req.OBJECT_NAME,
    req.INDEX_NAME,
    req.LOCK_TYPE,
    req.LOCK_MODE AS waiting_lock_mode,
    blk.ENGINE_TRANSACTION_ID AS blocking_trx_id,
    blk.THREAD_ID AS blocking_thread_id,
    blk.LOCK_MODE AS blocking_lock_mode
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS req
  ON req.ENGINE = w.ENGINE
 AND req.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blk
  ON blk.ENGINE = w.ENGINE
 AND blk.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID;
```

To tie threads to currently executing SQL, inspect `performance_schema.threads` and `events_statements_current`, or use `sys.innodb_lock_waits` if available in your version. On older MySQL versions, lock-wait visibility differs; `SHOW ENGINE INNODB STATUS` is also useful for inspecting recent transactions and deadlocks.

## 4. Connection Shortage: Distinguishing Pool Waits from Database Connection Limits

"Running out of connections" usually points to at least two distinct problems:

1. **The application cannot borrow a connection from its pool:** connections are held by other requests, the pool hit `maximumPoolSize`, or connections are held too long.
2. **The application cannot open a new connection to the database:** the database reached its session limit, network/DNS/TLS failed, authentication failed, or the database is rejecting connections.

If a pool acquire times out, the request typically never sent SQL to the database. If the database rejects new connections, the driver raises errors during the connect/authentication phase. If a connection was already granted and the SQL statement is waiting on a lock, that is not a pool acquisition wait—even though the pool may still eventually exhaust as connections sit pinned.

### Connection Pool Metrics

With HikariCP, track at minimum:

- `active`: connections currently borrowed by application code.
- `idle`: connections ready in the pool.
- `pending`: threads waiting for a connection.
- `max`: pool connection ceiling.
- `connection acquire time`: duration from request to connection grant.
- `usage time`: duration a connection is held before returning to the pool.
- `creation time` and creation errors: time to establish new connections and connect failures.

| Observation | Interpretation to Verify |
|---|---|
| `active = max`, `idle = 0`, `pending > 0` | Pool saturated; locate where connections are being held |
| Low `active`, `pending = 0`, fast acquire | Pool is not the primary bottleneck at observation time |
| Slow/failing connection creation | Check DNS, TCP, TLS, auth, database listener, and connection limits |
| Rising `usage time`, long-held `active` | Slow SQL, lock waits, app holding connections too long, or long transactions |
| Full pool coinciding with many DB lock waiters | Pool exhaustion may be a downstream symptom of lock contention |

Do not immediately raise `maximumPoolSize` when the pool fills up. If the database is already saturated on CPU, I/O, or locks, enlarging the pool admits more concurrent queries into the database and worsens the overload. First identify which SQL, transaction, or code path is holding the connections.

### Checking Database Sessions and Connection Limits

**SQL Server:**

```sql
SELECT
    status,
    program_name,
    host_name,
    COUNT(*) AS session_count
FROM sys.dm_exec_sessions
WHERE is_user_process = 1
GROUP BY status, program_name, host_name
ORDER BY session_count DESC;
```

**PostgreSQL:**

```sql
SELECT
    state,
    application_name,
    usename,
    COUNT(*) AS connection_count
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, application_name, usename
ORDER BY connection_count DESC;

SHOW max_connections;
```

**MySQL:**

```sql
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW VARIABLES LIKE 'max_connections';
```

These commands show active sessions/connections and configured limits; they do not replace pool-side metrics. An application can exhaust its local pool while the database still has spare capacity, or the database can hit its connection limit while an application pool still shows stale idle entries.

## 5. CPU Saturation: Queries Computing Instead of Waiting on Locks

When database CPU saturates, many queries slow down simultaneously. Sessions remain active, yet there is not necessarily any lock blocker. The database may have too many runnable tasks competing for CPU, or a handful of queries may burn excessive CPU via scans, joins, sorts, aggregations, expensive expressions, or suboptimal execution plans.

CPU symptoms:

- Host/database service CPU stays pinned high during slowdowns.
- Runnable queue or scheduler pressure climbs.
- Many active queries show rapidly rising `cpu_time` without lock wait events.
- Top SQL by CPU concentrates in a few statements or workloads.
- Adding workers/connections fails to increase throughput.
- Query latency increases across unrelated requests and unrelated rows at the same time.

High CPU does not automatically mean the database needs more vCPUs. A bad query plan, missing index, inaccurate cardinality estimate, or N+1 query loop can generate massive unnecessary CPU load.

### SQL Server: Request CPU and Schedulers

```sql
SELECT
    r.session_id,
    r.status,
    r.command,
    r.cpu_time,
    r.total_elapsed_time,
    r.wait_type,
    r.wait_time,
    r.logical_reads,
    r.reads,
    r.writes,
    DB_NAME(r.database_id) AS database_name,
    txt.text AS sql_text
FROM sys.dm_exec_requests AS r
OUTER APPLY sys.dm_exec_sql_text(r.sql_handle) AS txt
WHERE r.session_id <> @@SPID
ORDER BY r.cpu_time DESC;
```

`SOS_SCHEDULER_YIELD` appears when a worker exhausts its CPU quantum and yields the scheduler. It is a signal to investigate CPU pressure, though a single wait type does not prove the entire server is CPU-starved. Cross-reference host CPU, runnable tasks, and top queries by CPU.

### PostgreSQL: Active Queries and Statement Statistics

In `pg_stat_activity`, a session with `state = 'active'` and `wait_event` equal to `NULL` may be executing on CPU or not currently inside an instrumented wait point. Combine this with host CPU, query duration, and statement statistics; never infer CPU saturation from `wait_event IS NULL` alone.

If `pg_stat_statements` is installed, inspect top time-consuming queries:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read,
    query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

`total_exec_time` is total execution time per extension tracking, not pure CPU time. Use it to identify candidates, then inspect `EXPLAIN (ANALYZE, BUFFERS)` on a representative query in a safe environment.

### MySQL: Statement Digests and Host CPU

MySQL Performance Schema summarizes statements by digest:

```sql
SELECT
    SCHEMA_NAME,
    DIGEST_TEXT,
    COUNT_STAR,
    SUM_TIMER_WAIT,
    AVG_TIMER_WAIT,
    SUM_ROWS_EXAMINED,
    SUM_ROWS_SENT
FROM performance_schema.events_statements_summary_by_digest
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
```

`SUM_TIMER_WAIT` is total recorded statement event time, not pure CPU time. Correlate with host CPU and execution plans to verify whether CPU is the bottleneck or queries are waiting on other resources.

## 6. I/O Bottleneck: Separating Data Files, Logs, and Network

I/O is not simply "slow disk." A database can wait on:

- **Data reads:** reading pages from data files when missing from buffer cache.
- **Data writes/checkpoints:** flushing modified pages back to data files.
- **Transaction log writes/flushes:** persisting log records before confirming commit.
- **Temp/work files:** sorting, hashing, or intermediate spills to storage.
- **Network I/O:** transferring data between application and database or across database nodes.

A transaction updating only a few rows can still commit slowly if transaction log storage has high latency. A reporting query may read many pages and become limited by data-file storage. Both slow down queries, yet require different fixes.

I/O symptoms:

- CPU is moderate while query elapsed time is high.
- Storage latency, queue depth, or throughput is abnormal.
- Wait events indicate data-file reads, log flushes, or temp I/O.
- Queries touch many pages, show low cache hit ratios, or spill to temp storage.
- Commit latency rises across the board, especially for write transactions.
- Slow I/O prolongs transactions and indirectly increases lock waits.

### SQL Server: PAGEIOLATCH and WRITELOG

Common wait types:

- `PAGEIOLATCH_SH` / `PAGEIOLATCH_EX`: waiting for a page to be read into the buffer pool or page-latch I/O.
- `WRITELOG`: waiting to write/flush the transaction log.
- `IO_COMPLETION`: waiting for an I/O operation to complete; requires further context.

Read these wait types alongside file I/O latency and running queries. High `PAGEIOLATCH_*` may reflect slow physical reads or a query scanning excessive pages; it does not automatically mean broken storage. High `WRITELOG` typically points investigation toward log throughput/latency, commit frequency, and log storage configuration.

Check file I/O statistics:

```sql
SELECT
    DB_NAME(vfs.database_id) AS database_name,
    mf.type_desc,
    mf.physical_name,
    vfs.num_of_reads,
    vfs.io_stall_read_ms,
    CASE WHEN vfs.num_of_reads = 0 THEN 0
         ELSE vfs.io_stall_read_ms * 1.0 / vfs.num_of_reads END AS avg_read_ms,
    vfs.num_of_writes,
    vfs.io_stall_write_ms,
    CASE WHEN vfs.num_of_writes = 0 THEN 0
         ELSE vfs.io_stall_write_ms * 1.0 / vfs.num_of_writes END AS avg_write_ms
FROM sys.dm_io_virtual_file_stats(NULL, NULL) AS vfs
JOIN sys.master_files AS mf
  ON mf.database_id = vfs.database_id
 AND mf.file_id = vfs.file_id
ORDER BY avg_read_ms DESC;
```

Counters in this DMV are cumulative since stats initialization/reset. To measure current I/O, take two snapshots separated by a known interval and compute deltas; never directly compare raw cumulative totals between two databases of different ages.

### PostgreSQL: I/O Wait Events and Buffer Statistics

In PostgreSQL, `pg_stat_activity` indicates I/O-waiting sessions via `wait_event_type = 'IO'` and version-specific `wait_event` names. Example:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    query
FROM pg_stat_activity
WHERE state = 'active'
  AND wait_event_type = 'IO'
ORDER BY query_start;
```

On PostgreSQL versions supporting `pg_stat_io`, inspect I/O by backend/object/context:

```sql
SELECT *
FROM pg_stat_io
ORDER BY backend_type, object, context;
```

The schema and columns of `pg_stat_io` depend on version. Cross-reference `EXPLAIN (ANALYZE, BUFFERS)`, block read/hit stats, and storage metrics. `shared_blks_read` does not guarantee every block hit physical disk; OS page cache and storage-layer caches also play a role.

### MySQL: Performance Schema and InnoDB

MySQL exposes file wait events in Performance Schema if instrumentation is enabled:

```sql
SELECT
    EVENT_NAME,
    COUNT_STAR,
    SUM_TIMER_WAIT,
    AVG_TIMER_WAIT
FROM performance_schema.events_waits_summary_global_by_event_name
WHERE EVENT_NAME LIKE 'wait/io/file/%'
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
```

File wait events can involve data files, redo logs, or other files. Correlate with `performance_schema.file_summary_by_instance`, InnoDB metrics, query digests, and storage telemetry to determine which file is actually slow.

## 7. Never Confuse Lock Waits with CPU or I/O

A lock-waiting session typically has an identifiable blocker and lock-related wait state. An I/O-waiting session usually has no lock blocker; it is waiting on reads or writes. A CPU-bound query may be active with no specific wait event at sampling time.

| Question | Lock Wait | CPU Pressure | I/O Pressure |
|---|---|---|---|
| Is there a blocker session? | Usually yes | Not necessarily | Not necessarily |
| Wait type/event | Lock-related | Scheduler/CPU contention or active with no wait | I/O-related |
| Host CPU | May be low or high due to another blocker | Usually high | May be low or moderate |
| Storage latency | Not necessarily high | Not necessarily high | Usually high on affected devices |
| First action | Find blocker and lock-holding transaction | Find top CPU queries, plans, and runnable pressure | Identify file/device, I/O type, and I/O-heavy queries |

Do not rely on a single wait name. One query can alternate between lock waits, CPU work, and I/O. Multiple samples and deltas distinguish a stalled session from a progressing one.

## 8. Commonly Misdiagnosed Scenarios

### Pool Full Because Connections Are Pinned During Lock Waits

The application reports HikariCP `active = max` and growing pending borrowers. The database shows many sessions waiting on `LCK_M_X` or PostgreSQL `wait_event_type = 'Lock'`. Prolonged lock contention is preventing connections from returning to the pool. Increasing pool size only increases the number of database waiters.

Find the head blocker, inspect long-open transactions, update statements, and lock acquisition order. Once lock hold durations drop or the blocker clears, the pool typically recovers on its own.

### Database Shows No Lock Waits While Application Waits for Connections

Pool `active = max` while the database shows no matching running requests. Application code may be checking out a connection and then calling an HTTP service, waiting for user input, awaiting a future, or leaking connections. Inspect connection usage duration, leak detection logs, thread stack traces, and code paths that borrow connections without closing them.

### High CPU and Rising Lock Waits Together

A CPU-heavy query can hold its transaction and locks open longer. Other transactions queue up on locks while CPU stays saturated. Inspect both the blocker and CPU-consuming queries; tuning the query plan can cut both CPU usage and lock hold duration.

### Slow I/O Causing Transactions to Hold Locks Longer

A transaction updating many rows and waiting on log flushes or data I/O continues holding locks until commit. Other transactions wait on those locks. Waiters show lock waits, while the underlying reason the blocker has not committed is I/O. Investigation must trace from waiter to blocker and then check what the blocker is waiting on.

### Slow Connection Creation Due to Network or Auth

When a pool opens new connections, `connect_time` can spike due to DNS, TLS handshakes, firewalls, routing, database listeners, or authentication. The database may show zero lock waits. Separate connect time from pool acquire time and query time so you do not investigate transactions by mistake.

## 9. Ordered Incident Investigation Workflow

1. **Scope the time window and blast radius.** Record start time, affected service/endpoint, database, error counts, and whether all queries or a subset slowed down.
2. **Break down application timing.** Inspect pool acquire, connect, query, result fetch, and app processing times. Without tracing, time around `getConnection`, execute, and close.
3. **Inspect the pool.** Check active/idle/pending/max, acquire timeouts, usage times, and connection creation errors. Separate pool waiting from database waiting.
4. **Inspect database sessions.** Check connection counts, active/idle states, running queries, long-open transactions, and blocked sessions.
5. **Identify wait types/events.** Lock, I/O, log flush, network, or scheduler? Record waiters and blockers if present.
6. **If lock wait, trace the blocking chain.** Identify the head-of-chain session, transaction begin time, current/last SQL, and why it has not committed.
7. **If CPU pressure, find top CPU SQL.** Check execution plans, logical reads, estimated vs. actual rows, sort/hash spills, and repeated queries.
8. **If I/O pressure, identify the file type.** Data reads, data writes, log flushes, or temp I/O; correlate with device latency and wait stats.
9. **Align timestamps strictly.** Never compare 10:05 pool metrics against 10:20 database wait stats and infer causality.
10. **Apply small targeted changes and re-measure.** Change one variable, then compare p50/p95/p99, throughput, errors, wait durations, and resource usage.

### Short Decision Tree

```text
Slow request
   |
   +-- High pool acquire wait?
   |      |
   |      +-- Yes --> pool active/pending? connection leak or long-held queries?
   |      |             |
   |      |             +-- DB has lock waits? -> investigate blocker
   |      |             +-- DB looks idle? -> app holding connections / pool sizing
   |      |
   |      +-- No
   |
   +-- High SQL execution time?
          |
          +-- Has blocker / lock wait? -> trace blocking chain
          +-- High CPU / scheduler pressure? -> top CPU queries and plans
          +-- I/O wait / storage latency? -> data/log/temp I/O
          +-- Unclear? -> check network, result fetch, plan, and telemetry
```

## 10. Measuring Wait Statistics Correctly

Wait statistics are powerful yet easy to misinterpret:

- Many engines store cumulative wait stats since instance startup or last reset. A large total wait count does not prove it is a current problem.
- Take two snapshots and compute deltas across the incident window.
- Exclude or separately interpret benign background/idle waits specific to the database engine.
- Combine wait stats with live sessions, query text, execution plans, host CPU, and storage telemetry.
- Never optimize solely to shrink one wait statistic if user throughput and latency do not improve.

In SQL Server, `sys.dm_os_wait_stats` is instance-wide and cumulative; compare deltas and know benign waits for your version and workload. In PostgreSQL, `pg_stat_activity` shows live backend waits; extensions or newer versions provide extra cumulative views. In MySQL, Performance Schema records event waits based on enabled instrumentation.

## 11. Remediation by Root Cause

### When It Is Lock Contention

- Keep transactions short; never make HTTP calls or wait on users while holding locks.
- Access multiple rows in a consistent order to reduce deadlocks.
- Create or tune indexes so statements touch fewer rows and hold locks more briefly.
- Keep batch updates moderately sized; avoid single transactions modifying huge row counts.
- Use optimistic locking or atomic conditional updates where appropriate for the workload.
- Match isolation level and lock scope to business invariants.
- Set sensible lock timeouts and retry the full transaction on retryable errors.
- Terminate blocker sessions only after evaluating impact and following approved operational procedures.

### When It Is Pool or Connection Shortage

- Locate long-held connections, leaks, or missing closes in `finally`/try-with-resources blocks.
- Never hold connections across external service calls or async waits.
- Size pools based on database capacity and app instance count, not maximum thread count.
- Align connection timeouts and query timeouts with request deadlines.
- Check database max sessions, authentication, DNS/TLS, and network paths.
- Use pool metrics and leak detection to capture stack traces holding connections too long.

### When It Is CPU Saturation

- Find top SQL by CPU and execution count.
- Inspect indexes, predicates, join orders, cardinality estimates, and plan regressions.
- Eliminate redundant queries, N+1 patterns, and unnecessary database-side computation.
- Reduce concurrency if adding workers merely lengthens the runnable queue.
- Add CPU capacity only after eliminating wasteful queries and confirming genuine compute demand.

### When It Is an I/O Bottleneck

- Pinpoint whether data files, log files, or temp files drive latency.
- Check storage latency, queue depth, throughput, and caching configuration.
- Reduce pages read through proper indexes and execution plans.
- Review transaction log flushes, batch commits, and transaction sizing.
- Separate large analytical scans from latency-sensitive OLTP workloads where feasible.
- Upgrade storage tiers or I/O configuration once metrics confirm hardware limits.

## 12. What Not to Do Before Confirming Root Cause

- Do not increase pool size just because the pool is full; first find out what is holding connections.
- Do not arbitrarily raise `max_connections` or session limits; more connections can worsen CPU, memory, and lock contention.
- Do not kill a blocker merely because it is blocking; check its transaction, owner, and rollback cost first.
- Do not set all timeouts to huge values; that turns clear failures into long cascading queues.
- Do not sprinkle `NOLOCK` to bypass lock waits if business logic requires consistent data.
- Do not add indexes without checking execution plans, write overhead, and disk usage.
- Do not conclude I/O is slow solely from total `reads` or low CPU; check per-device/file wait stats and latency.
- Do not treat cumulative wait statistics since boot as if they describe a specific few-minute incident.

## 13. Combined Example: From Symptom to Root Cause

Suppose an order-update API sees p99 latency jump from 300 ms to 12 seconds. HikariCP shows `active = max` and rising `pending`. Looking only at the pool might suggest adding more connections.

Further investigation reveals:

1. Traces show most requests spend 10 seconds inside the SQL update; pool acquire took only 5 ms.
2. Database diagnostics show update requests waiting on `LCK_M_X`.
3. Many waiters are blocked by a single session.
4. That blocker session has an 11-minute-old open transaction; its last SQL was a large batch update.
5. That transaction is experiencing high I/O latency reading many pages while holding locks across the entire batch.

Causal chain:

```text
Batch query reads/writes too many pages
          |
          v
I/O and transaction duration climb
          |
          v
Blocker holds locks for a long time
          |
          v
Many requests wait on locks
          |
          v
Connections are held open longer
          |
          v
Pool hits max active, pending grows
          |
          v
HTTP requests time out
```

The fix combines optimizing the access path, chunking the batch, shortening the transaction, and avoiding holding locks during non-essential work. Afterward, re-measure lock waits, transaction age, I/O latency, pool acquisition time, and p99 to verify the entire causal chain improved.

## 14. Key Takeaways

- Slow requests do not explain themselves; separate pool acquire, connect, query, fetch, and application times.
- Lock waits require identifying waiters, blockers, and blocking chains; idle transactions can still hold locks.
- Pool exhaustion can be an application-side leak/sizing bug or a symptom of queries/transactions holding connections too long.
- CPU saturation shows up in host CPU, runnable queue pressure, and CPU-heavy queries; not every active session is lock-blocked.
- I/O bottlenecks must distinguish data reads/writes, transaction logs, temp I/O, and network I/O.
- SQL Server `LCK_M_*`, PostgreSQL `wait_event_type = 'Lock'`, and MySQL `performance_schema.data_lock_waits` are starting points for lock-wait analysis.
- SQL Server `PAGEIOLATCH_*`/`WRITELOG`, PostgreSQL I/O wait events, and MySQL file wait events aid I/O diagnostics when paired with storage telemetry.
- Read cumulative wait statistics as deltas within the exact incident window.
- Multiple bottlenecks often chain together; trace from request to session, blocker, query plan, and OS resources.
- Adjust pools, isolation levels, indexes, timeouts, or infrastructure only after gathering evidence of the true bottleneck.

Sound diagnostics begin by identifying which layer the request is waiting in. Next, align application metrics with database sessions and wait events, trace any blockers, and inspect CPU and I/O within the same time window. Once you uncover the root cause and cross-layer interactions, selecting targeted fixes becomes far more accurate with fewer unintended side effects.
