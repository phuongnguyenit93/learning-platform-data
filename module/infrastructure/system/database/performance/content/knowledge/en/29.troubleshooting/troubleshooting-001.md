# Troubleshooting Workflow from Symptoms to Queries and Resources

When an application reports slowness, database timeouts, or rising request errors, the root cause may not lie in the newly deployed SQL statement. Queuing may be building up in the connection pool, another query may be saturating CPU, storage may be saturated, a transaction may be holding a lock for too long, or a replica and network link may be falling behind. Looking at only a single CPU graph or an isolated query makes it easy to fix the wrong layer and worsen the incident.

Database performance diagnosis needs to follow a chain of evidence: **symptoms and blast radius → timing and related changes → request/transaction → specific queries → execution plan and waits → constrained resource**. Each step narrows the set of hypotheses. After applying a fix, you must re-measure the same workload type and verify latency, throughput, errors, and impact on other services.

This lesson builds a troubleshooting workflow for operating and tuning DATABASE_PERFORMANCE. It covers scoping an incident, correlating application traces with sessions and SQL, finding top queries, reading execution plans, distinguishing CPU/I/O/memory/lock/network bottlenecks, using tools in PostgreSQL, MySQL, SQL Server, and Oracle, choosing mitigations, and verifying and documenting the results.

## 1. Start from Measurable Symptoms

A report such as "the database is slow" is not enough to diagnose an issue. Translate it into verifiable observations:

- How much have request latency p50, p95, or p99 increased?
- Has request or transaction throughput decreased or remained flat?
- When did timeout, connection refused, deadlock, or query cancellation errors start increasing?
- Is only one API, one tenant, one query, or the entire application affected?
- Are only reads slow, only writes slow, only commits slow, or all of them?
- Does the issue happen continuously, periodically, during peak hours, or after a scheduled job?
- Is the primary database, a replica, a single cluster node, or the entire topology affected?

### 1.1. Distinguish Latency from Throughput

Latency is the time for a single request or query to complete. Throughput is the amount of work completed per unit of time. Both metrics must be read together.

For example:

| Scenario | Latency | Throughput | Indication |
|---|---|---|---|
| Requests are slower, but requests/sec stay flat | Increases | Stable | A new wait or queue may have appeared |
| Requests are slower and transactions/sec drop | Increases | Decreases | A resource limit or contention may have been hit |
| p99 increases while p50 stays nearly flat | Worse distribution tail | May stay stable | A subset of queries, keys, or tenants is affected |
| Pool acquire wait increases while DB query time is stable | Increases in app | May decrease | Connections are held too long or the pool is undersized |

Do not use average latency as the sole metric. A small number of very slow queries can push p99 up sharply even when the mean barely changes.

### 1.2. Define the Scope

Record:

- Affected services, endpoints, tenants, or user groups.
- Query types: point lookup, range scan, join, aggregate, insert, update, or batch.
- Relevant databases, nodes, schemas, tables, and partitions if known.
- Request error rate and number of impacted users.
- Start time, peak time, and current state.

The clearer the scope, the easier it is to select the right data to inspect. If only one tenant is slow, check for data skew or hot keys. If all tenants slow down at the same time, look at shared resources, deployments, backups, checkpoints, or infrastructure.

## 2. Build a Timeline and Establish a Baseline

Before changing configuration or killing sessions, construct a timeline:

1. The last known time the system operated normally.
2. The time latency or errors began rising.
3. Deployments, migrations, index changes, configuration updates, secrets changes, or connection pool changes around that time.
4. Batch jobs, reports, backups, vacuum, index maintenance, or data imports running concurrently.
5. Infrastructure events such as failover, storage latency spikes, CPU quota throttling, network changes, or autoscaling.
6. When mitigations were applied and what results were observed.

A baseline is a comparable normal state: throughput, p50/p95/p99, active sessions, CPU, I/O, lock waits, pool usage, and replication lag. If you have hourly/day-of-week baselines, compare against the same time window to avoid mistaking seasonal traffic for an incident.

### 2.1. Compare Within the Same Time Window

Cumulative statistics collected since database startup can obscure a recent incident. When using cumulative counters, take two snapshots and compute the delta over the same window:

\[
\Delta metric = value_{t2} - value_{t1}
\]

Approximate rate:

\[
rate = \frac{\Delta metric}{t2-t1}
\]

If counters were reset due to a restart or failover, the delta can be negative or inaccurate. Note the reset time and do not compare non-equivalent intervals directly.

### 2.2. Avoid Concluding from a Single Snapshot

Checking the process list once only shows the state at a single instant. A query may have finished before the snapshot was taken or only be slow in bursts. Collect repeated samples at an appropriate short interval, while avoiding overly aggressive polling that adds load to the system.

## 3. Trace from Request to Database

A request can pass through multiple layers:

~~~text
Client
  -> API gateway
  -> Application queue / executor
  -> Connection pool acquire
  -> Network to database
  -> Database session / transaction
  -> SQL execution and resource waits
  -> Result transfer
  -> Application processing
  -> Response
~~~

Total request time does not equal SQL execution time. Break the total duration down into:

- Application or executor wait time.
- Connection pool acquisition wait time.
- Network setup or transit wait time.
- Database execution and resource wait time.
- Result transfer time.
- Application post-processing time after receiving results.

### 3.1. Use Correlation IDs and Traces

Every request should carry a correlation ID or trace ID. Whenever possible, record the same ID in application logs, database spans, and safe session/query metadata.

Useful fields:

- Request/trace ID.
- Service and instance.
- Tenant or workload class in a non-sensitive form.
- Query fingerprint or statement name.
- Database host/role.
- Transaction start/end.
- Connection checkout/check-in.
- Query start/end and timeout.

Do not log raw bind parameters containing sensitive data just for diagnostics. Use query fingerprints, parameter types, value buckets, or masked data instead.

### 3.2. Separate Pool Wait from Database Wait

If a request takes 2 seconds while SQL execution is only 30 ms, find where the remaining 1.97 seconds went. For example:

- Pool acquire wait: 1.2 seconds.
- Network round trip: 20 ms.
- Database execution: 30 ms.
- Application processing: 750 ms.

Adding an index or rewriting SQL will not solve most of this latency. Investigate pool capacity, connection hold time, and application behavior instead.

Conversely, if pool acquire wait is near 0 while database execution rises from 30 ms to 1.5 seconds, inspect the query plan and wait events.

## 4. Identify Which Queries Are Causing Impact

The longest-running query at the moment of sampling is not necessarily the biggest contributor. Examine queries from multiple angles:

- Total time consumed in the window.
- Call count.
- Mean and percentile duration.
- CPU time.
- Logical/physical reads.
- Rows returned and rows examined.
- Sort/hash spills.
- Lock wait or blocking time.
- Error and timeout frequency.

### 4.1. Total Time vs. Average Time

A query taking 2 seconds that runs once may impose far less load than a 20 ms query executed 20,000 times per minute.

Two useful rankings:

- **Total cost in window:** finds query groups consuming the largest aggregate resources.
- **Per-call latency:** finds queries that are slow for individual requests.

Also check calls/second to catch small but very high-frequency queries.

### 4.2. Query Fingerprints

Query fingerprinting normalizes literals to group statements sharing the same structure:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 123;

SELECT *
FROM orders
WHERE customer_id = 456;
~~~

These two statements can be grouped under the same fingerprint. This helps spot query patterns without inspecting every literal. However, statements with the same fingerprint can still show different latencies due to parameter skew, cache state, plan differences, or tenant size.

### 4.3. New Queries and Regressed Queries

Compare query fingerprints before and after a deployment:

- Did a new query appear?
- Did the call count spike?
- Did an existing query's execution time increase?
- Did the plan hash or operators change?
- Did new parameters alter selectivity?
- Did an ORM introduce an N+1 query?
- Is an endpoint executing a query repeatedly inside a loop?

If the incident began right after a deployment, comparing application versions, SQL fingerprints, and plans is a high-value triage path.

## 5. Read Execution Plans Based on Evidence

An execution plan describes how the optimizer expects to execute—or actually executed—a query. During an investigation, prefer actual execution plans or runtime statistics when they can be collected safely.

Key components to examine:

- Scan type: table scan, sequential scan, index scan, index seek, or range scan.
- Join algorithm: nested loop, hash join, merge join.
- Estimated rows versus actual rows.
- Predicates and residual filters.
- Sort, aggregate, spool, materialize.
- Memory grant, spills, and temp I/O.
- Partition pruning or number of partitions accessed.
- Parallel workers and work distribution.
- Buffer reads, physical reads, and elapsed/CPU time.

### 5.1. Cardinality Estimation Mismatches

If the optimizer estimates 100 rows but the query actually returns 2 million, the plan may choose an unsuitable join order, index, or memory grant.

Possible causes:

- Stale or unrepresentative statistics.
- Data skew and heavy hitters.
- Unmodeled correlations across columns.
- Parameter-sensitive queries.
- Predicates with functions or implicit conversions.
- Rapid data changes since the last analyze.

Locate the earliest operator with a large gap between estimated rows and actual rows. An estimation error in an early operator can propagate throughout the rest of the plan.

### 5.2. Do Not Judge by Operator Name Alone

A table scan is not automatically bad. For small tables or queries reading most rows, a scan can be cheaper than index lookups. Likewise, an index seek does not guarantee speed if it executes millions of times or accesses scattered pages.

Evaluate based on actual rows, bytes read, loop counts, cache behavior, CPU, and I/O.

### 5.3. Actual Plans Can Execute the Query

Commands such as EXPLAIN ANALYZE actually run the statement. For SELECT queries this is usually lower risk, though it still consumes resources and can invoke functions with side effects. For UPDATE/DELETE/INSERT, measuring can mutate data.

Only collect actual plans for DML inside a controlled transaction/rollback or an appropriate test environment with a clear understanding of side effects. Never run a production DML statement just to "check the plan."

## 6. Distinguish Bottleneck Categories

An effective troubleshooting process identifies which resource is constraining progress.

| Category | Common symptoms | Evidence to collect |
|---|---|---|
| CPU | High CPU/runnable queue, high query CPU time | Top CPU queries, per-core utilization, throttling |
| Data I/O | High physical reads, rising storage latency/queue | Read latency, IOPS, throughput, buffer misses |
| Log I/O | Slow commits, rising log flush waits | WAL/redo/log bytes, flush latency, log device |
| Memory | Sort/hash spills, memory grant waits, swap | Memory grants, temp usage, buffer/cache pressure |
| Lock | Blocked sessions, lock waits, deadlocks | Blocking chain, blocker age, lock type/resource |
| Latch/internal contention | CPU may be high but progress is low | Wait events/latches, hot page/key |
| Network | Higher RTT, packet loss, or result transfer | Network RTT, retransmits, bytes/result size |
| Connection/pool | Rising acquire waits and pending requests | Active/idle/pending pool, checkout duration |
| Worker/scheduler | Worker queues, parallel imbalance, thread shortage | Runnable tasks, worker availability, actual DOP |

Not every wait is a fault. Waits can represent normal system coordination. Look for waits that consume significant time, increase relative to baseline, and correlate with affected requests.

## 7. Isolate CPU Bottlenecks

Symptoms:

- Sustained high CPU utilization on the host or container.
- Rising run queue or runnable tasks.
- High query CPU time without corresponding throughput gains.
- Many queries executing hashes, sorts, expressions, or scans consuming CPU.
- Rising CPU quota throttling or VM CPU ready time.

Questions to ask:

- Is one query dominating CPU or many small queries adding up?
- Is CPU concentrated on a single core or NUMA node?
- Were parallel workers or connection concurrency recently increased?
- Are statistics jobs, index builds, compression, or ETL running concurrently?
- Is high CPU caused by the DB or another process on the host?

Investigation steps:

1. Rank queries by CPU within the incident window.
2. Inspect actual plans and rows processed.
3. Check DOP, worker imbalance, and oversubscription.
4. Check CPU quotas, throttling, and VM scheduling.
5. Compare CPU time to elapsed time to identify the wait portion.

Mitigations may include limiting concurrency, deferring heavy jobs, reducing DOP for analytical workloads, optimizing queries, or adding CPU capacity once CPU is proven to be the limit. Do not automatically raise DOP when CPU is already saturated.

## 8. Isolate Data I/O and Log I/O

### 8.1. Data I/O

Symptoms:

- CPU is moderate while query elapsed time is high.
- Physical reads or storage queues increase.
- Read latency is higher than baseline.
- Buffer cache hit ratio drops or the working set exceeds memory.
- Multiple queries read large tables or indexes concurrently.

Checks:

- Logical reads and physical reads per query.
- Bytes read, IOPS, and storage throughput.
- Latency per volume/device.
- Buffer pool/cache pressure.
- Large scans or random index lookups.
- Backups, scans, or ETL competing for storage.

If a query reads too many rows, check predicates, indexes, and partition pruning. If the query genuinely needs most of a table, a sequential scan may be appropriate; optimization then shifts to storage throughput, partitioning, or scheduling.

### 8.2. Log I/O

Symptoms:

- COMMIT latency increases.
- Log flush/fsync-related waits rise.
- Write throughput on the log volume is high.
- Small write transactions commit frequently.
- WAL/redo/log generation grows rapidly.

Inspect transactions/sec, log bytes/sec, log flush latency, batch sizes, synchronous replication, and the log device. Do not weaken durability or disable logging as an emergency fix without evaluating recovery and data durability requirements.

## 9. Isolate Memory Pressure and Spills

Sorts, hash joins, hash aggregates, and certain other operators require working memory. If the memory grant is insufficient, the DBMS may spill intermediate data to temporary storage.

Symptoms:

- Sort/hash warnings or spill levels appear.
- Temp file/tempdb usage increases.
- Query latency spikes at higher cardinality.
- Memory grant waits or memory pressure increases.
- Multiple parallel queries consume large memory simultaneously.

Checks:

- Estimated rows versus actual rows.
- Requested versus granted memory.
- Spill volume and spill frequency.
- Concurrent queries using workspace memory.
- Statistics and data skew.
- Temp storage latency.

Do not raise global memory grants immediately upon seeing a spill. Bad estimates can allocate too little or too much; raising grants can reduce concurrency. Fix statistics, query shape, or concurrency first when supported by evidence.

## 10. Isolate Locks, Blocking, and Deadlocks

### 10.1. Blocking Chains

A query waiting on a lock may be blocked by another transaction. The blocking transaction may be actively running a query, waiting on a remote service, or sitting idle in transaction.

Build the blocking chain:

~~~text
Request A waits for row/page/key
    |
    v
Transaction B holds the resource
    |
    v
Session B may be running SQL or idle in transaction
~~~

Information to collect:

- Blocking session ID and waiting session ID.
- Lock resource, mode, and target object.
- Transaction start time.
- Current SQL and most recent statement of the blocker.
- Application/instance/trace ID if available.
- Count of blocked sessions and wait durations.

### 10.2. Deadlocks

A deadlock occurs when transactions wait on each other in a cycle. The DBMS typically selects one transaction as the victim and rolls it back.

Deadlock investigation:

- Collect the deadlock graph or corresponding logs.
- Identify tables, indexes, keys, and lock modes.
- Compare resource access order across transactions.
- Check transaction duration and batch size.
- Check whether retries are amplifying load.

Fixes may include standardizing update ordering, shortening transactions, adding indexes to narrow lock scope, splitting batches, or adjusting isolation levels as required. Do not lower isolation levels merely to eliminate waits without verifying correctness.

### 10.3. When Should You Terminate a Blocker?

Terminating a session can release locks, but it can also trigger a large rollback, spike I/O, and lose uncommitted work. Only do so after identifying the blocker, understanding rollback impact, and having operational authorization. If the blocker is a migration or critical business transaction, coordinate with the workload owner and follow your incident process.

## 11. Isolate Network and Connection Pool Issues

If request time is high while query execution is low, check:

- Pool acquire wait and active connection count.
- Connection checkout duration.
- Connection creation rate and reconnect errors.
- Network round-trip time between app and DB.
- Packet loss/retransmissions.
- Result set size and transfer duration.
- Client fetch size and streaming behavior.
- DNS, TLS handshake, or proxy latency.

A query returning millions of rows may finish relatively quickly on the server while transferring and deserializing results in the application takes a long time. Measure returned bytes, row counts, and fetch time—not just server-side execution time.

If pending pool requests rise while database active sessions are low, check for connection leaks, long-held transactions, hung threads, or an overly small max pool size. If database active sessions and CPU/IO are already high, enlarging the pool can push more concurrency onto the database and worsen the outage.

## 12. Common Observability Sources by DBMS

View names, columns, permissions, and detail levels vary across versions. Use the following sources as starting points, then verify against the documentation for the exact version in production.

### 12.1. PostgreSQL

Common sources:

- pg_stat_activity: sessions, states, queries, transaction age, and wait events.
- pg_stat_statements: calls, total/mean execution time, rows, and block statistics by query fingerprint.
- pg_locks: held and awaited locks.
- pg_stat_database and pg_stat_io (supported versions): database-level I/O and activity.
- pg_stat_replication: WAL positions and send/flush/replay lag.
- EXPLAIN (ANALYZE, BUFFERS): actual rows, timing, and buffer usage; executes the query.
- auto_explain: logs plans for slow queries when properly configured.

Example for inspecting sessions and waits:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    now() - xact_start AS transaction_age,
    left(query, 300) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start NULLS LAST;
~~~

Example for viewing top statements from pg_stat_statements:

~~~sql
SELECT
    queryid,
    calls,
    round(total_exec_time::numeric, 2) AS total_ms,
    round(mean_exec_time::numeric, 2) AS mean_ms,
    rows,
    shared_blks_read,
    shared_blks_hit,
    left(query, 250) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Statistics in pg_stat_statements are typically cumulative since the last reset or restart. To find top queries in a specific window, capture two snapshots and compute the delta, or use a time-series monitoring system. Do not rank an incident solely by multi-day cumulative totals.

To inspect a plan:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total_amount
FROM orders
WHERE customer_id = 9001
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00';
~~~

EXPLAIN ANALYZE executes the query. Run it against representative data and environments with representative parameters; avoid running it carelessly on statements with side effects.

### 12.2. MySQL

Common sources:

- Performance Schema: statement digests, waits, stages, locks, and file I/O.
- sys schema: more readable summary views across many activity types.
- SHOW PROCESSLIST or performance_schema.threads: active sessions and statements.
- EXPLAIN and EXPLAIN ANALYZE: plans and runtime iterator statistics in supported versions.
- SHOW ENGINE INNODB STATUS: deadlocks, transactions, and InnoDB state.
- Replication status and Performance Schema replication tables: applier/relay progress.

Example for viewing statements by digest:

~~~sql
SELECT
    DIGEST_TEXT,
    COUNT_STAR,
    ROUND(SUM_TIMER_WAIT / 1000000000000, 3) AS total_seconds,
    ROUND(AVG_TIMER_WAIT / 1000000000000, 6) AS avg_seconds,
    SUM_ROWS_EXAMINED,
    SUM_ROWS_SENT
FROM performance_schema.events_statements_summary_by_digest
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
~~~

Timers in Performance Schema use documented internal units; ensure unit conversions match your MySQL version and timer source. Summary tables can accumulate since Performance Schema was last reset. Use snapshot deltas to evaluate the actual incident window.

EXPLAIN ANALYZE executes the analyzed SELECT statement. Check feature availability and syntax for your MySQL version; do not assume all versions produce identical output.

### 12.3. SQL Server

Common sources:

- Query Store: historical queries, plans, and runtime statistics across time intervals.
- Actual Execution Plan: actual rows, operator runtime, memory grants, and spills.
- sys.dm_exec_requests: currently executing requests and waits.
- sys.dm_exec_sessions: sessions and states.
- sys.dm_os_wait_stats: instance-level cumulative waits.
- sys.dm_tran_locks and blocking DMVs: locks and blockers.
- Extended Events: deadlocks, timeouts, or targeted diagnostic events.

Example for inspecting requests and waits:

~~~sql
SELECT
    r.session_id,
    r.status,
    r.command,
    r.cpu_time,
    r.total_elapsed_time,
    r.logical_reads,
    r.reads,
    r.writes,
    r.wait_type,
    r.wait_time,
    r.blocking_session_id,
    SUBSTRING(
        t.text,
        (r.statement_start_offset / 2) + 1,
        ((CASE r.statement_end_offset
            WHEN -1 THEN DATALENGTH(t.text)
            ELSE r.statement_end_offset
          END - r.statement_start_offset) / 2) + 1
    ) AS running_statement
FROM sys.dm_exec_requests AS r
CROSS APPLY sys.dm_exec_sql_text(r.sql_handle) AS t
WHERE r.session_id <> @@SPID;
~~~

Instance-level wait stats are cumulative. Compare deltas over time and examine query-level waits when available. A wait type with high multi-day totals is not necessarily the cause of the current incident.

### 12.4. Oracle Database

Common sources:

- V$SESSION: sessions, states, wait events, and blocking sessions.
- V$SQL: SQL text, executions, elapsed time, CPU time, buffer gets, and disk reads.
- V$SQL_PLAN or DBMS_XPLAN: execution plans and runtime statistics if collected.
- V$SYSTEM_EVENT/V$SESSION_EVENT: wait events.
- ASH/AWR or SQL Monitor: historical analysis and detailed activity depending on version, privileges, and licensing.
- Data Guard views: transport/apply lag when incidents involve standby databases.

Example for inspecting waiting sessions:

~~~sql
SELECT
    sid,
    serial#,
    username,
    status,
    sql_id,
    event,
    wait_class,
    seconds_in_wait,
    blocking_session
FROM v$session
WHERE type = 'USER'
ORDER BY seconds_in_wait DESC;
~~~

Example for viewing SQL with high cumulative elapsed time:

~~~sql
SELECT
    sql_id,
    executions,
    elapsed_time,
    cpu_time,
    buffer_gets,
    disk_reads,
    rows_processed
FROM v$sql
ORDER BY elapsed_time DESC
FETCH FIRST 20 ROWS ONLY;
~~~

V$SQL counters can span multiple child cursors and cursor lifetimes. Inspect deltas, child cursors, plan hashes, and execution counts to avoid misinterpreting cumulative totals.

## 13. Interpret Wait Events Without Jumping to Conclusions

A wait event describes what a session or worker is waiting on. It is a clue for the next question, not a final diagnosis.

For example:

- Log flush waits may point to the log device, commit frequency, or synchronous replication.
- Data file read waits may point to I/O, cache misses, or queries reading too many pages.
- Lock waits may point to long transactions or contention on the same keys.
- Network waits may point to slow clients consuming results or network issues.
- Worker/thread waits may point to scheduler saturation, worker limits, or parallel plans.

Check:

1. Did the wait increase specifically during the incident window?
2. Which queries, sessions, or workloads concentrate this wait?
3. Is the wait a root cause or a downstream symptom of another blocker?
4. Is the wait time significant relative to total elapsed time?
5. After addressing the root cause, does the wait drop alongside latency?

Do not tune purely to reduce one wait type if throughput and latency fail to improve. Some waits are normal DBMS behavior.

## 14. A Layered Triage Workflow

Follow this order so upper-layer queues are not overlooked:

### Layer 1: Application and Pool

- Request latency, queues, executor saturation.
- Pool active/idle/pending counts, acquire wait, and timeouts.
- Connection checkout duration and leaks.
- HTTP/RPC dependency latency.

If pool wait dominates request duration, find why connections are not being returned. If queries are already reaching the DB and executing, move down to the database layer.

### Layer 2: Sessions and Transactions

- Active, idle, idle in transaction.
- Query age and transaction age.
- Blocking chains, lock waits, and deadlocks.
- Which service/instance/tenant owns each session.

If many sessions are waiting on a single blocker, prioritize investigating the lock-holding transaction. If sessions are unblocked but CPU/I/O is high, locate resource-consuming queries.

### Layer 3: Queries and Execution Plans

- Top queries by total time, CPU, reads, and calls.
- New or regressed queries.
- Estimated rows versus actual rows.
- Scans, joins, sorts, aggregates, spills, and partition pruning.
- Parameter skew and plan instability.

If one query consumes most resources, inspect its plan and predicates. If no single query stands out, the issue may be aggregate concurrency, rising workload, or a shared resource limit.

### Layer 4: Resources and Infrastructure

- CPU, run queue, throttling, and VM scheduling.
- Memory pressure, grants, and temp spills.
- Data/log I/O latency and queue depth.
- Network RTT, packet loss, and result transfer.
- Disk capacity, log growth, checkpoints, and replication.

If the DB shows no abnormal waits yet requests remain slow, return to the application, network, and client processing layers. Do not assume all latency originates inside the database engine.

## 15. Example 1: Slow API Without Slow Queries

Symptoms:

- API p95 rises from 120 ms to 1.8 seconds.
- Database CPU remains around 35%.
- Median query duration is unchanged.
- Connection pool pending count increases.

Trace measurements:

| Component | Before incident | During incident |
|---|---:|---:|
| Pool acquire | 2 ms | 1,250 ms |
| SQL execution | 28 ms | 31 ms |
| Application processing | 45 ms | 48 ms |
| Remote service | 20 ms | 260 ms |

Investigation steps:

1. Check connection checkout duration and transaction boundaries.
2. Find requests holding connections open while calling remote services.
3. Inspect active and idle-in-transaction connection counts.
4. Check whether retries or higher remote latency are extending connection hold times.
5. Move remote calls outside database transactions where business logic permits, or adjust pool/admission controls to match database capacity.

There is no need to start by creating indexes because SQL execution time barely changed.

## 16. Example 2: One Reporting Query Slowing Many Requests

Symptoms:

- p95 increases across multiple endpoints simultaneously.
- Database CPU nears 100%.
- A scheduled aggregate query started at the exact onset of the incident.
- The query uses hash aggregates and hash joins on large tables.

Investigation steps:

1. Rank queries by CPU in the incident window.
2. Confirm the reporting query accounts for a large share of CPU.
3. Inspect the actual plan, estimated/actual rows, and spills.
4. Check statistics, time-range filters, partition pruning, and indexes.
5. Check whether the report is running with excessive parallelism or multiple overlapping instances.
6. Reduce concurrency or reschedule the job for immediate mitigation.
7. Optimize the query or introduce summary tables, and re-benchmark alongside concurrent OLTP traffic.

If the reporting query reads most of the table, a table scan may be the right choice. The bottleneck may be the data volume being aggregated, missing summaries, or execution timing—not a missing index.

## 17. Example 3: Slow Writes Caused by Blocking

Symptoms:

- Order updates are timing out.
- Database CPU is low.
- Many sessions are waiting on locks on the same table.
- One transaction started several minutes earlier remains open.

Investigation steps:

1. Build the blocking chain and identify the root blocker.
2. Check transaction age, current SQL, and previous statements.
3. Verify whether the blocker is making HTTP calls, awaiting user input, or holding a transaction open inside a long job.
4. Determine how many requests are blocked and which resources are locked.
5. Coordinate with the workload owner before terminating the session.
6. After releasing the lock, monitor rollback duration and backlog drain.
7. Fix transaction boundaries, update ordering, or batch sizes where supported by evidence.

Looking only at waiting sessions without finding the root blocker leads to treating victims instead of the cause.

## 18. Choose Mitigations and Root-Cause Fixes

During an active incident, actions typically fall into two categories:

### 18.1. Mitigate Impact First

- Pause or throttle heavy batch/reporting jobs.
- Reduce concurrency or DOP for analytical workloads.
- Stop retry storms and enforce backoff.
- Shed or rate-limit requests via application pool/admission control.
- Route read traffic to replicas if freshness and replica health permit.
- Roll back a deployment proven to cause a regression.
- Temporarily add capacity if a specific resource bottleneck is proven and scaling is safe.

Every mitigation must have an owner, timestamp, and rollback path. Do not change multiple parameters at once, or you will lose the ability to tell what caused the improvement.

### 18.2. Fix the Root Cause

Based on evidence:

- Fix query shape, predicates, or N+1 queries.
- Add or tune indexes based on access patterns.
- Refresh statistics or address skew/parameter sensitivity.
- Shorten transaction duration and narrow lock scope.
- Adjust batch sizes, worker counts, or refresh schedules.
- Fix pool sizing and connection leaks.
- Increase memory/I/O/CPU capacity when resources are genuinely insufficient.
- Separate summary/analytical workloads from OLTP.
- Fix network paths or client fetch behavior.

Do not apply one generic fix to every bottleneck. More RAM does not fix deadlocks; adding indexes does not fix pool acquire waits; raising `max_connections` does not fix CPU saturation.

## 19. Prioritize When Multiple Hypotheses Exist

Prioritize using:

1. Blast radius and user impact.
2. Temporal correlation with deployments, jobs, or infrastructure events.
3. Quantitative evidence from traces, query stats, and waits.
4. Reproducibility with a representative request/query.
5. Ease of testing or ruling out the hypothesis.
6. Risk and rollback safety of any test intervention.

Document each hypothesis explicitly:

| Hypothesis | Supporting evidence | Counter-evidence | Next test |
|---|---|---|---|
| Pool exhausted by long transactions | Active pool near max, high acquire wait | Low DB active sessions or no long transactions | Trace checkout/checkin and transaction age |
| CPU saturated by report | High CPU, report is top CPU consumer | Low CPU on impacted node | Compare query CPU with host metrics |
| Lock contention | Blocking chain and rising lock waits | No blocker present, waits mostly I/O | Capture deadlock graph/lock samples |
| I/O saturation | Rising storage latency and physical reads | High cache hit ratio, normal I/O queue | Measure volume latency and query reads |

You do not need to disprove every hypothesis. Pick tests that distinguish among the highest-probability causes.

## 20. Verify After Making Changes

A change is only an improvement when post-change results are better on the same workload without unacceptable side effects.

Compare before and after:

- Request/query throughput.
- p50, p95, p99 latency.
- Error/timeout rate.
- Pool active/pending counts and acquire wait.
- Active sessions and transaction duration.
- CPU, I/O, memory, and temp spills.
- Lock waits, deadlocks, and blocking duration.
- Log generation and replication lag.
- Business results and data integrity.

Keep measurement conditions as consistent as possible: data, parameters, concurrency, cache state, duration, and background load. Note any concurrent changes to avoid misattribution.

### 20.1. Verify Correctness

After changing SQL, indexes, isolation, batching, or refreshes:

- Reconcile row counts and business outputs.
- Verify transaction commit/rollback behavior.
- Check for duplicates, missing rows, and foreign key integrity.
- Test with both common and rare keys.
- Verify read-after-write or freshness guarantees if reading from replicas.
- Verify retry and error handling.

A faster query that returns wrong results is not a successful optimization.

### 20.2. Monitor Long Enough

An improvement in the first 5 minutes may disappear once caches, queues, checkpoints, or replication settle into a new steady state. Observe across a representative workload cycle and peak hours when possible.

## 21. Common Troubleshooting Pitfalls

- **Looking only at total CPU.** You may miss pool waits, I/O, locks, quotas, or single-core saturation.
- **Looking only at the longest-running query.** High-frequency or high-total-CPU queries may cause more harm.
- **Using cumulative metrics to diagnose a live incident.** You need deltas over the exact incident window.
- **Treating a wait event as the root cause.** Waits usually show what a session is waiting on; locate the blocker or underlying resource.
- **Assuming table scans are always bad.** Scans can be optimal when most rows are needed.
- **Running EXPLAIN ANALYZE on production DML without safeguards.** The command can actually modify data.
- **Enlarging connection pools when the DB is saturated.** This can increase concurrency and worsen latency.
- **Killing waiting sessions without finding the blocker.** Victims are rarely the root cause.
- **Increasing global memory grants upon seeing spills.** This can reduce concurrency and cause memory pressure.
- **Changing multiple settings at once.** You cannot tell which change produced the effect.
- **Ignoring the application and network.** Request latency may live largely outside the database.
- **Skipping correctness checks after tuning.** Better performance does not guarantee accurate data.
- **Stopping the investigation as soon as graphs recover.** Document the root cause, evidence, and preventive actions.

## 22. Quick Triage Runbook

When alerted on database performance, follow this short sequence:

1. Identify affected endpoints/queries/tenants and the exact timeframe.
2. Check request latency, throughput, and error rate.
3. Break down pool acquire, network, database execution, and application processing times.
4. Check pool pending counts, active sessions, transaction age, and blockers.
5. Pull top queries by delta CPU/elapsed/reads within the window.
6. Read the actual plan and estimated-versus-actual rows for relevant queries.
7. Classify the bottleneck: CPU, data I/O, log I/O, memory, lock, network, pool, or worker.
8. Apply one controlled mitigation.
9. Re-measure the same workload and verify correctness.
10. Document root cause, timeline, evidence, changes, and follow-ups.

If evidence is insufficient, state what remains unknown and the next measurement needed. Do not state a definitive root cause when data only supports a hypothesis.

## 23. Incident Record Template

~~~text
Incident:
  started_at:
  detected_at:
  recovered_at:

Impact:
  affected_services:
  affected_endpoints:
  affected_tenants_or_workloads:
  request_error_rate:
  p95_before / p95_during / p95_after:
  throughput_before / during / after:

Timeline:
  deploys:
  jobs:
  infrastructure_events:
  mitigations:

Evidence:
  pool_active_pending_wait:
  active_sessions_and_transaction_age:
  top_query_fingerprints:
  execution_plan_changes:
  cpu_io_memory_lock_network:
  replication_and_log:

Root_cause:
  confirmed_or_hypothesis:
  supporting_evidence:
  remaining_unknowns:

Resolution:
  mitigation:
  permanent_fix:
  correctness_checks:
  before_after_measurements:
  rollback_plan:

Follow_up:
  owner:
  action:
  due_date:
~~~

This template helps other teams audit conclusions and clearly distinguishes confirmed findings from open hypotheses.

## 24. Diagnosis Completion Checklist

- [ ] Symptoms are expressed in terms of latency, throughput, and error rate.
- [ ] Blast radius by service, endpoint, tenant, and node is clear.
- [ ] A timeline includes relevant deployments, jobs, and infrastructure events.
- [ ] A same-window baseline exists for comparison.
- [ ] Pool wait, network, database execution, and application processing are separated.
- [ ] Requests/traces are correlated with sessions, transactions, and query fingerprints where possible.
- [ ] Queries are ranked by delta total time, CPU, reads, and calls.
- [ ] Execution plans are reviewed alongside estimated/actual rows.
- [ ] The primary bottleneck is identified: CPU, data/log I/O, memory, lock, network, pool, or worker.
- [ ] A blocking chain is built if lock waits are present.
- [ ] Skew, parameter sensitivity, and statistics are checked when estimates are off.
- [ ] A controlled mitigation with a rollback path is chosen.
- [ ] Post-change throughput, p95/p99, errors, and resources are re-measured.
- [ ] Correctness, transaction semantics, and data integrity are verified.
- [ ] Monitoring covers a full representative workload cycle.
- [ ] Timeline, evidence, root cause, changes, and preventive actions are documented.

A solid troubleshooting workflow moves from measurable symptoms to requests, connections, transactions, queries, execution plans, and the resource limiting progress. Separate application wait time from database execution time, use windowed deltas rather than cumulative counters, and interpret wait events together with their blockers or operators. CPU, I/O, memory, locks, networks, and pools can produce similar symptoms while requiring very different fixes. Conclude only from evidence, change one variable at a time under control, and verify throughput, tail latency, errors, and correctness on a representative workload.
