# Monitoring Connections, Storage Capacity, Errors, and Long-Running Queries

An application starts responding slowly during peak hours. Dashboards show rising database connections, low remaining disk space, and several queries running longer than usual. The operations team needs to know whether these three symptoms are connected: are slow queries holding connections and locks too long, is the connection pool exhausted, or is the database writing extra temporary data and logs that rapidly consume disk space?

Looking at just one metric makes it easy to take the wrong action. Increasing connection counts can overload the database further. Killing a query can trigger a massive transaction rollback and prolong the outage. Manually deleting log files can break recoverability. Even a "disk 90%" alert does not indicate whether data files, transaction logs, WAL, or backup areas are filling up.

**Database operational monitoring** is continuously observing connection state, query load, locks, errors, storage capacity, and recoverability—enabling early anomaly detection, blast-radius assessment, and safe action per runbook.

This lesson belongs to the **Basic Operations** chapter of the `DATABASE_FUNDAMENTALS` module. We will learn how to read key metrics, distinguish application connections from server sessions, detect slow/long-running queries and blocking, monitor storage, inspect errors and logs, use common monitoring views across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite, and build actionable alerts and runbooks.

## 1. Learning Objectives

After this lesson, you can:

- Explain why connections, queries, errors, and storage must be monitored together.
- Distinguish connection pools, open connections, running sessions, and waiting requests.
- Track active/idle connections, pool wait, connection failures, and connection limits.
- Identify slow queries, long-running queries, long-open transactions, and blocking sessions.
- Monitor CPU, I/O, memory, temporary space, data files, transaction logs, and WAL at an introductory level.
- Interpret error counts, timeouts, deadlocks, and retries to spot abnormal trends.
- Use common monitoring views/tools across five DBMSs.
- Design alerts based on baselines, impact, and sustained duration.
- Perform initial triage using read-only queries, preserve evidence, and escalate to the right team.
- Avoid dangerous operational actions such as killing sessions or deleting database files without understanding impact.

## 2. Operational Observability Overview

A database serving an application typically spans multiple layers:

```mermaid
flowchart TD
    A["Users / API"] --> B["Application instances"]
    B --> C["Connection pools"]
    C --> D["Network / driver"]
    D --> E["Database sessions"]
    E --> F["SQL execution / transactions"]
    F --> G["Locks / memory / temporary work"]
    G --> H["Data files / logs / WAL"]
    H --> I["Storage / backup / replica"]
    J["Metrics, logs, traces"] -.-> B
    J -.-> C
    J -.-> E
    J -.-> F
    J -.-> H
```

End-to-end monitoring matters because identical symptoms can stem from different root causes:

| Symptom | Possible Causes | Metrics to Inspect |
|---|---|---|
| API waiting on database | Pool exhaustion, slow network, overloaded DB | Pool wait, connect latency, active sessions |
| High connection count | Legitimate traffic spike, leaks, oversized pools | Active/idle, connection age, pool size |
| Slow queries | Poor plan, lock wait, I/O, CPU, data growth | Query duration, waits, reads, plan |
| Growing transaction logs | Long transactions, heavy writes, blocked backup/log truncation | Log usage, open transactions, checkpoint/backup |
| Disk nearly full | Data growth, indexes, logs, temp, backups | File-level usage, free space, growth rate |
| Sudden error spike | Deployment, expired secret, failover, resource exhaustion | Error rate, SQLSTATE/vendor code, deploy timeline |

**Never conclude root cause from a single chart.** Correlate metrics, logs, and traces over the same time window.

## 3. Connections: Count What Is Actually Being Measured

### 3.1. Application Connection Pools

A connection pool keeps established connections ready for reuse across requests. A pool typically exposes:

- **Maximum size:** maximum connections the pool may manage.
- **Minimum/initial size:** connections maintained or opened at startup.
- **Active/in-use:** connections currently borrowed by requests.
- **Idle/available:** connections sitting free in the pool.
- **Pending/waiting borrowers:** requests waiting for a connection.
- **Acquisition latency:** time from requesting a connection to receiving one.
- **Creation/validation failures:** errors opening or validating connections.

Pooled connection counts do not equal running queries. A connection may sit idle in the application pool while still open; a request may wait on the pool without opening a new server session.

### 3.2. Sessions/Connections on the DBMS

A DBMS typically reports connected sessions, active sessions, idle sessions, sessions waiting on locks or I/O, and rejected connections.

Terminology differs across DBMSs. Some systems distinguish connections, sessions, workers, and requests; never compare numbers without checking definitions.

### 3.3. Total Pool Across Multiple Instances

With multiple application instances, maximum potential connections sum across all pools:

`Total potential connections = instance count × max pool per instance + job/worker and admin tool connections`

For example, 12 instances with max pool 30 each, plus 40 connections for jobs and admin tools, can demand up to 400 connections. If the DBMS reserves only 350 slots for applications, this configuration can exceed limits.

Reserve capacity for DBAs, monitoring, migrations, failover, and emergency tasks. Never set total pool capacity equal to the server's hard limit.

### 3.4. Why Do Connections Spike?

- Higher request volume or worker count.
- Larger configured pool size.
- New instances deployed before old ones drained.
- Requests holding connections while calling external APIs.
- Uncommitted/unrolled-back transactions.
- Connection leaks not returned to the pool.
- Slow queries causing connections to be held longer.
- Clients opening fresh connections instead of pooling.

When connections rise, inspect active vs. idle counts and hold duration together. High idle counts may indicate an oversized pool; high active counts paired with pool wait indicate pool saturation or database bottlenecks.

## 4. Connection States and Warning Signs

| State | Meaning | Investigate When |
|---|---|---|
| Active / Running | Executing a statement | Spikes suddenly or queries run long |
| Idle | Not running a statement at observation time | Too many unnecessary sessions exist |
| Idle in transaction | Not running a statement, yet transaction remains open | Holds snapshots/locks, blocks vacuum or log cleanup |
| Waiting / Blocked | Waiting on locks, I/O, or resources | Wait time and affected session count increase |
| Connecting / Authenticating | Creating session or authenticating | Connection churn or auth failures |
| Aborted / Broken | Connection or transaction unusable normally | Pool reuses broken connections |
| Sleeping | State label in some DBMSs; session with no active request | Not automatically a connection leak |

An idle session is not inherently bad; it may simply be a warm pooled connection. An `idle in transaction` session warrants closer attention because the transaction remains open even though the application is not actively running SQL.

## 5. Connection Saturation and Pool Wait

### 5.1. Signs of Pool Exhaustion

- Active connections stay near max pool size for sustained periods.
- Waiting/pending borrowers increase.
- Acquisition timeouts occur.
- Pool wait latency rises alongside API latency.
- Connections are held longer than baseline.
- Query or transaction durations increase.

### 5.2. Do Not Rush to Increase Max Pool

Increasing max pool only helps if the DBMS still has headroom and the pool itself was too small. If the database is already saturated on CPU, I/O, or locks, adding more connections worsens contention and slows every request further.

Investigate in order:

1. Does the pool have pending borrowers?
2. Are active connections actually running queries or waiting on locks?
3. Are there connection leaks or long-open transactions?
4. Did query duration rise before pool wait rose?
5. Does the DBMS have spare CPU, I/O, and connection capacity?
6. Do instance count and total pool size fit server limits?

### 5.3. Connection Churn

High connection open/close rates add TCP/TLS/authentication overhead and strain the listener. Monitor connection creation rate, connection lifetime, post-deploy/failover reconnects, and handshake errors.

Pools should validate stale connections per driver guidelines. Avoid lifetimes so short that connections constantly cycle, yet avoid infinite lifetimes if infrastructure enforces idle timeouts or failovers.

## 6. Monitoring Long-Running and Slow Queries

### 6.1. Long-Running Queries and Slow Queries Are Not Identical

- **Long-running query:** a statement still executing or holding session state longer than an operational threshold.
- **Slow query:** a completed statement whose runtime exceeded an SLA or threshold.
- **High-frequency query:** fast per call, yet consumes massive cumulative time/load due to call volume.
- **Blocked query:** may use little CPU because it is waiting on another session's lock.

A 3-second query might be normal in a nightly batch job yet unacceptable for an API with a 200 ms SLA. Thresholds depend on workload and SLA.

### 6.2. Fields to Capture

- Query fingerprint or normalized SQL.
- Database/schema and application/service name.
- Execution count.
- Mean, median, p95, and p99 duration.
- CPU time and elapsed time where available.
- Rows returned/affected.
- Logical reads, physical reads, writes.
- Wait type/event.
- Plan hash or query plan identifier.
- Start timestamp and end timestamp.
- Sanitized client/request ID.

Never log sensitive bind values or full SQL containing PII. Query fingerprints group structurally identical SQL statements regardless of parameter values.

### 6.3. Percentiles Are More Informative Than Averages Alone

Suppose 99 requests take 50 ms while one request takes 8 seconds. The mean may still look acceptable even though some users hit severe latency.

- p50: half of requests are faster than or equal to this value.
- p95: 95% of requests are faster than or equal to this value.
- p99: 99% of requests are faster than or equal to this value.

Track p95/p99 by endpoint and query fingerprint to catch tail latency.

### 6.4. Slow Due to Waiting Differs from Slow Due to Processing

Elapsed time includes lock, I/O, and network wait times. Low CPU time with high elapsed time suggests waiting; high CPU and logical reads suggest heavy data processing or a poor plan. Inspect wait events/types alongside plans and I/O.

## 7. Long Transactions and Blocking Sessions

### 7.1. Why Long-Open Transactions Are Dangerous

Long-open transactions hold locks, block cleanup of old row versions, retain needed transaction logs/WAL, drive replica lag, elevate deadlock risk, and tie up connections.

Common causes:

- Application opens a transaction then calls an external API.
- Waiting for user confirmation while keeping a transaction open.
- Missing `COMMIT`/`ROLLBACK` on error branches.
- Batch processing too many rows in one transaction.
- `idle in transaction` sessions.
- A transaction stuck waiting on a lock for a long time.

### 7.2. Blocking Chains

Session A can block Session B, which in turn blocks many other sessions. Identify the root blocker, not merely the waiting session at the tail of the chain.

Important details include session ID, blocker ID, wait duration, lock/wait type, involved queries, transaction start time, and application name.

### 7.3. Deadlocks vs. Blocking

- **Blocking:** one session waits on a lock held by another; clears once the blocker commits or rolls back.
- **Deadlock:** sessions form a circular wait cycle; the DBMS normally picks one victim transaction to abort and break the cycle.

Prolonged blocking can cause an outage without any deadlock occurring. Do not wait for deadlock alerts before investigating lock waits.

### 7.4. Should You Kill a Session?

Do not kill a session just because a query looks slow. Before terminating, determine:

- Which service/owner owns the session?
- Is it running a read or a write statement?
- Are there uncommitted changes?
- How long might rollback take and how much I/O will it add?
- How many requests is this session blocking?
- Can the application gracefully cancel or close the transaction?

Terminating/canceling sessions must follow runbooks and authorized privileges. Killing a session can trigger an expensive rollback, add load, or disrupt business workflows.

## 8. Monitoring Storage: Inspect Files and Growth Rates

### 8.1. Total Usage Does Not Tell the Whole Story

Distinguish:

- Data files: tables, indexes, and storage structures.
- Transaction logs/WAL/redo: change recording and recovery support.
- Temporary files/tablespaces: sorts, hashes, temp tables, and scratch work.
- Backups/archives: backup copies and archived logs.
- System metadata: catalogs and administrative structures.
- Application files or exports on the same volume: non-DBMS files still consuming disk.

A database with large data files is not necessarily running out of space if free space remains inside those files; conversely, a volume can fill up due to transaction logs, temp files, or backups.

### 8.2. Distinguishing File Size from Internal Free Space

For example, a 500 GB data file might have 180 GB used and 320 GB free internally. The DBMS can reuse internal free space without immediately expanding the file.

However, if the underlying volume has only 5 GB free, autogrowth can fail when expansion is needed. Monitor all of:

- Current file sizes.
- Space used inside files.
- Free space on the volume.
- Daily/weekly growth rate.
- Autogrowth events and expansion durations.
- File/tablespace max limits.
- Projected days until full.

### 8.3. Table and Index Sizes

Indexes can consume substantial disk space, especially unused indexes or indexes on wide columns. Track top tables/indexes by size and growth rate. Never drop an index based solely on size; check workload, dependencies, usage statistics, and rebuild cost.

### 8.4. Transaction Logs, WAL, and Archive Logs

Logs grow due to heavy write volume, long-open transactions, lagging replication/backups, or blocked checkpoints/log truncation. Never manually delete log/WAL files to free space.

Verify the DBMS's log mechanics, backup/checkpoint/replication state, and version-specific runbook. Log files are required for recovery; deleting the wrong file can break recoverability.

### 8.5. Temporary Space

Large sorts/hashes, under-provisioned query memory, concurrent reports, or temp tables spike temp space usage. Monitor temp bytes/files, spill counts, top queries, and timing. If temp spikes around a specific query, examine its plan, intermediate row counts, and projected columns before blindly adding disk.

## 9. Monitoring Errors and Operational Events

### 9.1. Error Categories to Count

| Category | Examples | Metric |
|---|---|---|
| Connection | Refused, reset, timeout | Connect failure rate |
| Authentication | Bad password, expired token | Login failure rate |
| Capacity | Too many connections, out of memory | Resource rejection count |
| Query | Syntax error, timeout, cancellation | Statement error rate |
| Constraint | Unique/FK/Check violation | Constraint error rate by type |
| Concurrency | Deadlock, serialization, lock timeout | Deadlock/wait/retry rate |
| Storage | Disk full, I/O error, log full | Storage errors and free space |
| Recovery | Crash recovery, failover, restore | Recovery duration and outcome |

Not every SQL error is a database outage. Constraint violations can represent normal business validation responses, though a sudden spike after deployment can indicate an application bug.

### 9.2. Error Rates Need a Denominator

100 errors per minute is severe across 200 requests, yet less alarming across 10 million requests if those are expected validation rejections. Monitor error rate over total requests, absolute counts, error types, and user impact.

### 9.3. Timeline Correlation

When errors spike, correlate against application deploys or schema migrations, pool/timeout config changes, DB restarts/failovers/backups, batch loads and scheduled reports, traffic surges, certificate/secret rotations, storage expansions, or maintenance.

Timelines separate temporal correlation from root cause; verify with logs and metrics before concluding.

## 10. Baseline Metrics to Track

| Group | Metrics | Why They Matter |
|---|---|---|
| Connections | Total, active, idle, max, rejected | Identify capacity limits and pool saturation. |
| Pool | Active, idle, pending, acquisition latency | Spot waiting requests and connection leaks. |
| Queries | Count, p50/p95/p99, errors, rows | Detect slow queries and workload shifts. |
| Transactions | Open duration, idle-in-transaction, rollbacks | Catch resource-holding transactions. |
| Locks | Waiters, blockers, deadlocks, wait duration | Find contention and blocking chains. |
| CPU | Utilization, runnable queue | Detect CPU saturation. |
| Memory/cache | Buffer/cache usage, memory pressure | Understand disk reads and memory strain. |
| I/O | Read/write latency, throughput, queue depth | Distinguish CPU-bound vs. I/O-bound. |
| Storage | File size, used/free, volume free, growth | Forecast disk exhaustion. |
| Logs | WAL/log usage, archive backlog, log backups | Spot retained logs or backup delays. |
| Temporary | Temp space, spills, temp files | Catch heavy sort/hash/temp workloads. |
| Replication | Lag, queue/backlog, apply rate | Detect lagging replicas. |
| Recovery | Last backup, backup age, restore tests | Confirm recoverability. |

### 10.1. Read Cache Hit Ratio in Context

A high cache hit ratio does not guarantee fast queries; a query can still scan millions of cached rows or block on locks. Conversely, a lower ratio does not automatically prove more RAM is needed; large sequential scans legitimately read blocks from storage.

Read cache metrics alongside physical reads, query shapes, working set size, I/O latency, and query types.

### 10.2. Connection Count Is Not Throughput

High session counts do not mean the database is doing useful work. Many sessions could be idle or blocked. Throughput measures completed transactions/queries per second alongside latency and errors.

### 10.3. Do Not Poll Everything Too Frequently

Aggressive polling of catalogs or DMVs adds CPU load and log volume. Pick sensible sampling intervals, use proven monitoring extensions/agents, limit row counts, and avoid heavy diagnostic queries while the system is overloaded.

## 11. PostgreSQL: Common Monitoring Views and Queries

View names and columns can vary across versions; verify documentation for your running version. Queries below primarily inspect current state.

### 11.1. Inspecting Active Sessions and Runtimes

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
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE pid <> pg_backend_pid()
ORDER BY query_start NULLS LAST;
```

Reading the output:

- `state` shows active/idle/idle in transaction.
- `wait_event_type` and `wait_event` reveal what a session is waiting on.
- `query_age` shows elapsed time since the current query started.
- `transaction_age` shows how long the transaction has been open.
- `application_name` helps identify the service/client.

Query text may contain sensitive literals. Display/log only at authorized levels and avoid exposing raw statements on public dashboards.

### 11.2. Inspecting Blocking Sessions

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocker.pid AS blocker_pid,
    now() - blocked.query_start AS blocked_query_age,
    blocked.wait_event_type,
    blocked.wait_event,
    left(blocked.query, 120) AS blocked_query,
    left(blocker.query, 120) AS blocker_query
FROM pg_stat_activity AS blocked
JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
    ON true
JOIN pg_stat_activity AS blocker
    ON blocker.pid = p.blocker_pid
ORDER BY blocked.query_start;
```

This query uses `pg_blocking_pids`, available in PostgreSQL versions supporting that function. It reveals direct blockers; trace further up the chain if a blocker is itself waiting on another session.

### 11.3. Inspecting Database Statistics

```sql
SELECT
    datname,
    numbackends,
    xact_commit,
    xact_rollback,
    blks_read,
    blks_hit,
    deadlocks,
    temp_files,
    temp_bytes,
    stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

These are cumulative counters since the last statistics reset. Compute deltas between samples over known intervals rather than treating cumulative totals as instantaneous rates.

### 11.4. Inspecting Database Size

```sql
SELECT
    current_database() AS database_name,
    pg_size_pretty(pg_database_size(current_database())) AS database_size;
```

For individual tables including indexes/TOAST, use `pg_total_relation_size` on selected relations. Database size does not show free space remaining on the volume; monitor filesystem/storage separately.

### 11.5. Query Statistics

The `pg_stat_statements` extension aggregates execution counts, timings, and I/O by query fingerprint. The extension must be installed and configured; do not assume it is enabled on every instance. Use it to find queries with high total time or high p95, then inspect execution plans separately.

## 12. MySQL: Connections, Statements, and Storage

### 12.1. Inspecting Sessions

```sql
SHOW FULL PROCESSLIST;
```

Output shows thread/session ID, user, host, database, command, time, state, and query. Requires appropriate privileges; query text may contain sensitive data.

### 12.2. Inspecting Connection and Error Status

```sql
SHOW GLOBAL STATUS
WHERE Variable_name IN (
    'Threads_connected',
    'Threads_running',
    'Max_used_connections',
    'Connections',
    'Aborted_connects',
    'Slow_queries',
    'Created_tmp_disk_tables'
);
```

These are server-wide counters/statuses. `Max_used_connections` reflects the peak observed while the counter has been active; evaluate alongside `max_connections` and pool metrics.

### 12.3. Inspecting Open InnoDB Transactions

```sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_seconds,
    trx_wait_started,
    trx_mysql_thread_id,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

This view helps locate long transactions and waiting transactions. Column layout and permissions depend on MySQL version.

### 12.4. Inspecting Table and Index Sizes

```sql
SELECT
    table_schema,
    table_name,
    data_length,
    index_length,
    data_free
FROM information_schema.tables
WHERE table_schema = DATABASE()
ORDER BY data_length + index_length DESC
LIMIT 20;
```

Values are engine metadata/estimates and may not exactly reflect reclaimable filesystem space. Cross-check with OS tools and tablespace configuration.

### 12.5. Performance Schema

Performance Schema and `sys` schema aggregate statement digests, waits, locks, and I/O. They must be enabled/configured and carry some overhead. Prefer digest summaries for workload analysis; use processlist and transaction views to inspect specific sessions.

## 13. SQL Server: DMVs and Query Store

### 13.1. Inspecting Active Requests

```sql
SELECT
    r.session_id,
    s.login_name,
    s.host_name,
    s.program_name,
    r.status,
    r.command,
    r.total_elapsed_time,
    r.cpu_time,
    r.logical_reads,
    r.reads,
    r.writes,
    r.wait_type,
    r.wait_time,
    r.blocking_session_id,
    SUBSTRING(
        t.text,
        (r.statement_start_offset / 2) + 1,
        (
            (CASE r.statement_end_offset
                WHEN -1 THEN DATALENGTH(t.text)
                ELSE r.statement_end_offset
             END - r.statement_start_offset) / 2
        ) + 1
    ) AS running_statement
FROM sys.dm_exec_requests AS r
JOIN sys.dm_exec_sessions AS s
    ON s.session_id = r.session_id
CROSS APPLY sys.dm_exec_sql_text(r.sql_handle) AS t
WHERE r.session_id <> @@SPID
ORDER BY r.total_elapsed_time DESC;
```

DMVs require appropriate server-state permissions depending on version. Query text may contain sensitive literals. `blocking_session_id` identifies direct blockers.

### 13.2. Inspecting Database File Sizes

```sql
SELECT
    name,
    type_desc,
    size * 8.0 / 1024 AS size_mb,
    CASE
        WHEN type_desc = 'ROWS'
        THEN FILEPROPERTY(name, 'SpaceUsed') * 8.0 / 1024
    END AS data_used_mb,
    physical_name
FROM sys.database_files;
```

This shows file details within the current database. Distinguish data files, log files, and actual volume capacity.

### 13.3. Query Store

Query Store captures query history, plans, and runtime statistics when enabled. It helps compare pre/post-deploy performance, spot plan regressions, and identify queries with high total duration or execution counts.

Query Store consumes its own space; monitor retention, capture mode, and storage limits so observability itself does not exhaust disk space.

## 14. Oracle Database: Sessions, SQL, and Tablespaces

### 14.1. Inspecting Sessions and Waits

```sql
SELECT
    sid,
    serial#,
    username,
    status,
    machine,
    program,
    sql_id,
    event,
    wait_class,
    seconds_in_wait,
    blocking_session,
    last_call_et
FROM v$session
WHERE type = 'USER'
ORDER BY last_call_et DESC;
```

`v$session` provides session status, SQL ID, wait events, and blockers. Access to dynamic performance views depends on grants and environment.

### 14.2. Inspecting Long Operations

```sql
SELECT
    sid,
    serial#,
    opname,
    sofar,
    totalwork,
    units,
    elapsed_seconds,
    time_remaining
FROM v$session_longops
WHERE totalwork > 0
  AND sofar < totalwork
ORDER BY elapsed_seconds DESC;
```

Not every long query appears in `v$session_longops`; it tracks only operations with DBMS-monitored progress.

### 14.3. Inspecting Datafile Sizes and Free Space

```sql
SELECT
    tablespace_name,
    SUM(bytes) / 1024 / 1024 AS allocated_mb
FROM dba_data_files
GROUP BY tablespace_name
ORDER BY allocated_mb DESC;
```

```sql
SELECT
    tablespace_name,
    SUM(bytes) / 1024 / 1024 AS free_mb
FROM dba_free_space
GROUP BY tablespace_name
ORDER BY free_mb;
```

These queries show allocated and free extents per tablespace. Account for autoextend/maxsize, temporary tablespaces, undo, recovery areas, and filesystem/ASM storage depending on architecture.

## 15. SQLite: Operating an Embedded Database

SQLite typically runs inside the application process without a server session/connection-pool model like PostgreSQL/MySQL. Monitor both the application and the database file.

### 15.1. Storage and Page Usage

```sql
PRAGMA page_count;
PRAGMA page_size;
PRAGMA freelist_count;
PRAGMA journal_mode;
```

Estimate the main file size via `page_count` × `page_size`. WAL/journal files can make total disk footprint larger than the main database file.

### 15.2. Busy and Locked Errors

Track `SQLITE_BUSY`/`SQLITE_LOCKED` errors, wait times, and retry counts. SQLite supports multiple concurrent readers but only one writer at a time. Busy timeouts help absorb short contention; if write contention persists, shorten transactions, batch writes, or reconsider the architecture.

### 15.3. WAL and Checkpoints

In WAL mode, monitor WAL file size and checkpoints. Long-lived readers can prevent checkpoints from reclaiming parts of the WAL. Never delete WAL files while the database is active; use SQLite's documented checkpoint mechanism and verify connection state first.

### 15.4. Measuring Statement Times in the Application

Use SQLite's tracing/profiling APIs or data-access-layer instrumentation to record statement timings, execution counts, busy/locked errors, and transaction durations. Because there is no centralized server process, metrics usually export from each application process.

## 16. Distinguishing CPU-Bound, I/O-Bound, and Lock-Bound

| Symptom | Likely Bottleneck | Next Checks |
|---|---|---|
| High CPU, active queries, high logical reads | CPU-bound or processing too many rows | Plan, cardinality, sorts/hashes, query frequency |
| Low CPU, high elapsed, I/O waits | I/O-bound | Read/write latency, queue depth, cache, storage |
| Low CPU, many blocked sessions | Lock-bound | Blocking chain, transaction age, lock owner |
| High pool wait, low DB sessions | Pool/app-bound | Leaks, requests holding connections, pool config |
| High DB connections, flat throughput | Contention or excessive concurrency | Active vs. idle, waits, CPU/I/O, queues |
| Rapid temp/log growth | Spills, long transactions, heavy writes | Top queries, transaction age, log/checkpoint state |

Never diagnose solely from CPU. A database with low CPU can still be unresponsive while waiting on storage or locks.

## 17. Designing Actionable Alerts

### 17.1. Threshold- and Duration-Based Alerts

An alert should specify the metric and scope (instance/database/service), threshold, sustained duration, severity, links to dashboards/logs/runbooks, recipient owner/team, and initial triage guidance.

Examples: pool pending borrowers > 0 continuously for 5 minutes; connection utilization above threshold for 10 minutes; free disk below reserve; p95 query duration multiples above baseline; sudden deadlock spike.

### 17.2. Thresholds Are Only Starting Points

Fixed cutoffs like 70%, 80%, or 90% do not fit every system. A steady-state database with fast scaling differs from one with traffic bursts, failover needs, and large log spikes.

Set thresholds using hourly/daily/weekly baselines, growth rates and time remaining before exhaustion, autogrowth capabilities and storage provisioning lead time, latency/throughput SLAs, failover/maintenance headroom, and blast radius upon hitting limits.

### 17.3. Storage Alerts Should Forecast Exhaustion

Do not alert only at 90% disk. Approximate:

`Time to full = remaining free space / average growth rate`

For example, a volume with 100 GB free growing at 20 GB/day has roughly 5 days left if the rate stays constant. This is an estimate; factor in spikes, log bursts, backups, and storage provisioning lead time.

### 17.4. Avoiding Alert Fatigue

Group related symptoms, apply sensible deduplication/suppression, separate warnings from critical pages, and tie alerts to concrete impact. An alert firing every minute with no clear action will eventually be ignored.

## 18. Investigation Runbook for a Slow Database

When alerted on rising database latency:

1. Identify scope: single endpoint, one database, or whole system?
2. Check start time and recent deploys/maintenance.
3. Review p95/p99 latency, throughput, and error rate.
4. Check pool active/idle/pending and connection failures.
5. Inspect active, long-running, and `idle in transaction` sessions.
6. Find blocking chains and wait events.
7. Identify top queries by total time, per-call time, and I/O.
8. Check CPU, memory pressure, storage latency, and temp usage.
9. Check file/log growth, free disk, and replication lag.
10. Collect evidence before canceling/terminating any session.
11. Apply approved mitigations and monitor impact.
12. Post-incident, document root cause, duration, impact, and preventive actions.

While the database is still serving transactions, favor read-only diagnostics and dashboards. Avoid running heavy profiling queries or polling full process lists continuously during overload.

## 19. Runbook When Disk Space Runs Low

1. Identify which volume/tablespace/file is filling up.
2. Distinguish data, indexes, logs/WAL, temp, backups, and archives.
3. Check growth rate and estimated time until full.
4. Check long-open transactions, backups/checkpoints/replication, and temp-heavy queries.
5. Check whether files can autogrow, `maxsize` limits, and available volume space.
6. Review backup/archive retention against policy.
7. Plan storage expansion or clean up the appropriate data category.
8. Verify backups/restores and replication before/after changes.
9. Monitor capacity, log truncation/checkpoints, and alerts post-mitigation.

**Never delete database files, transaction logs, WAL, or archive logs via manual filesystem operations.** Use official DBMS tools and procedures; if unsure, escalate to an authorized DBA/on-call engineer.

## 20. Periodic Monitoring Schedule

| Frequency | Checks |
|---|---|
| Continuous | Connection/pool saturation, latency, error rates, deadlocks, disk alerts, replication health |
| Daily | Slow queries, long transactions, storage growth, backup status, failed jobs |
| Weekly | Top tables/indexes, query trends, pool sizing, stale connections, alert noise |
| Monthly | Capacity forecasts, retention, index growth, restore tests, threshold reviews |
| After deploy/migration | Error/latency regressions, plan changes, connection churn, schema/constraint mismatches |
| After failover/restore | Connection recovery, replication state, data integrity, backup chain, and app readiness |

Adjust cadence to system criticality. Core business databases may need continuous monitoring and on-call coverage; development environments can use lighter checks.

## 21. Security When Monitoring

Metrics and logs can contain sensitive information:

- Query text can expose emails, account numbers, or user data.
- Connection strings can expose usernames/passwords.
- Hostnames, IPs, and schema names reveal topology.
- Session metadata can identify users or tenants.
- Error logs can expose bind values and stack traces.

Apply least-privilege read access, mask/redact sensitive data, limit retention, audit access, and separate operational dashboards from user-facing views. Never grant full DBA privileges merely to read monitoring metrics if the DBMS offers a dedicated monitoring role.

## 22. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
|---|---|---|
| Many connections mean a healthy database | Many sessions may be idle or blocked | Inspect active/idle, throughput, and waits |
| Pool exhausted? Just raise max pool | The DBMS may already be overloaded | Find why connections are held and check capacity |
| Long-running queries must be using CPU | They may be waiting on locks or I/O | Check elapsed, CPU, and wait events |
| Idle sessions are always leaks | Pools normally keep idle connections for reuse | Check age, pool ownership, and transaction state |
| Large data files mean disk is full | Files may have internal free space | Monitor file usage and volume free space separately |
| Large log files can be deleted on disk | Can break recovery chains or crash the DBMS | Use DBMS-native backup/checkpoint/log management |
| High cache hit ratio means all queries are fast | Queries may scan too many rows or block on locks | Combine plans, latency, and I/O |
| Average query time is enough | Tail latency can be severe | Track p95/p99 and fingerprints |
| Killing slow queries is always best | Can trigger huge rollbacks or business errors | Identify blocker, owner, and impact first |
| Monitoring just means installing dashboards | Alerts without runbooks lead to no clear action | Pair metrics with owners, severity, and workflows |

## 23. Scenario Exercises

**Scenario 1 — Pool wait.** API latency climbs, active pool connections hit max, and pending borrowers grow, yet the database shows few active queries. What should you check?

**Hint:** connections may be held in the application, transactions left open, or code waiting on external calls while holding a connection. Inspect acquisition/hold time, leaks, and `idle in transaction`.

**Scenario 2 — Many idle connections.** The DB has 300 sessions, with only 12 active. Should you kill the 288 idle sessions?

**Hint:** no. They may belong to pools ready for reuse. Inspect pool config, connection age, transaction state, and total limits.

**Scenario 3 — High elapsed time, low CPU.** A query takes 30 seconds while CPU time is only 200 ms. What causes are likely?

**Hint:** lock waits, I/O waits, network, or resource waits. Check wait event/type, blockers, and storage latency.

**Scenario 4 — Disk nearly full.** Volume has 8 GB left, data files have internal free space, yet transaction logs are growing fast. What should you check?

**Hint:** long transactions, log backups/checkpoints, replication, or DBMS log truncation behavior. Never delete logs from the filesystem.

**Scenario 5 — Connection spike after deploy.** After scaling out 5 new instances, connections jump proportionally. What config should you check?

**Hint:** total max pool across all instances, worker/job connections, and admin/failover reserves. Do not look only at a single instance's pool.

**Scenario 6 — Deadlock spike.** Dashboards show rising deadlocks after launching a money-transfer feature. What should you look at?

**Hint:** transactions and lock acquisition order, involved queries, indexes, and contention frequency. Use DBMS deadlock graphs/logs to find the cycle.

**Scenario 7 — p99 query slowdown.** p50 stays fine while p99 jumps from 300 ms to 8 seconds. The mean barely moves. Can you conclude the system is normal?

**Hint:** no. A subset of requests suffers severe tail latency. Break down by query fingerprint, parameters, tenant, waits, and time.

**Scenario 8 — MySQL `Max_used_connections`.** `Max_used_connections` is high while current `Threads_connected` is low. What does this tell you?

**Hint:** that was the highest peak observed since the counter started; current connections have since dropped. Compare with `max_connections` and pool/load history.

**Scenario 9 — PostgreSQL `idle in transaction`.** A session runs no query yet `transaction_age` is 40 minutes. Why does this matter?

**Hint:** the transaction holds snapshots/locks and can block cleanup of old row versions. Identify the owner and code paths failing to end transactions.

**Scenario 10 — SQL Server blocking.** Several requests share the same `blocking_session_id`. What should you check before killing the blocker?

**Hint:** identify session owner, query/transaction, open duration, lock types, and blocked request count; weigh rollback cost and follow runbooks.

**Scenario 11 — Oracle `longops`.** A slow query does not show up in `v$session_longops`. Can you conclude there is no long query?

**Hint:** no. That view only logs specific progress-tracked operations; combine `v$session`, SQL ID, waits, and historical tools.

**Scenario 12 — Large SQLite WAL.** An app uses WAL mode and the WAL file keeps growing. What should you check?

**Hint:** long-lived readers can block checkpoints; inspect transaction/reader duration, checkpoint status, and how the app closes statements. Never delete WAL while the DB is active.

**Scenario 13 — Slow queries rise after migration.** Execution counts stayed constant, yet p95 climbed post-migration. How to investigate?

**Hint:** compare pre/post execution plans, statistics, indexes, schemas, and query fingerprints; check data distribution and parameter sensitivity.

**Scenario 14 — Temp space spike.** Temp files surge when reports run concurrently. What should you check?

**Hint:** top queries, sort/hash spills, intermediate row counts, memory, and concurrency. See if input sets can be narrowed or reports staggered.

**Scenario 15 — 85% disk alert.** A volume grows steadily at 3 GB/day with 60 GB free. Roughly how long until full if the rate holds?

**Hint:** roughly 20 days. This is a simple forecast; add buffer for bursts, logs, backups, and storage expansion lead time.

## Summary

**Database monitoring must combine connections, queries, transactions, errors, and storage.** Connection counts must be read alongside active/idle state and pool waits; query durations alongside CPU, I/O, and waits; storage capacity distinguishing data files, indexes, logs/WAL, temp, backups, and volume free space.

Views like `pg_stat_activity`, Performance Schema, SQL Server DMVs, Oracle dynamic performance views, and SQLite `PRAGMA` provide DBMS-specific visibility. Use them with least privileges, sensible polling frequency, and version awareness. Link metrics, logs, and traces back to services/requests for root-cause analysis while protecting query text, bind values, and connection credentials.

During incidents, isolate scope, gather read-only evidence first, find the blocker or exhausted resource, and follow runbooks. Never enlarge pools, kill sessions, or delete log files based on a single number. **Good monitoring enables early detection, capacity forecasting, and controlled incident resolution before users suffer widespread impact.**
