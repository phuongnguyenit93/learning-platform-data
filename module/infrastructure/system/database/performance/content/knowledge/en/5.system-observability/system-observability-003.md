# Analyzing Wait Events and Blocking Session Chains

## Lesson Objectives

When users report that a database is slow, rising response times do not necessarily mean SQL statements are doing heavy computation. A session may be waiting to read data from disk, waiting to flush transaction logs, waiting for a lock held by another session, or waiting for the application to consume results. If you only look at the SQL statement and overall runtime, it is easy to optimize the wrong component.

In the **System Observability** chapter of the **DATABASE_PERFORMANCE** module, this lesson teaches how to read wait events, distinguish resource waits from execution time, construct blocking session chains, and locate the root lock-holding session. This module teaches a database performance optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms; therefore, every conclusion in this lesson should be confirmed with observed metrics and before/after measurements.

After this lesson, you will be able to:

- Explain what a wait event indicates and why a single wait sample is not sufficient to conclude the root cause.
- Categorize common wait events related to locks, I/O, memory, internal synchronization, logs, and applications.
- Distinguish waiting sessions, resource-holding sessions, and the root blocker.
- Read blocking/waiting chains, determine the blast radius, and gather evidence before taking action.
- Verify the impact of a change through latency, wait time, throughput, and resource utilization.

## 1. What Is a Wait Event?

A connection session submits requests to the database management system. During processing, the session may execute on CPU or pause to wait for a condition or resource. A **wait event** is information recorded by the DBMS explaining why a task is waiting at a specific instant or over a measurement interval, depending on the product's observability mechanism.

Examples:

- A query needs to read a data page not in the buffer cache and must wait for I/O to complete.
- A transaction wants to update a row currently locked by another transaction.
- A session needs commit log records flushed to storage before confirming the transaction.
- A query performing a sort or join needs memory allocation, or must write temporary data when memory is insufficient.
- The database has produced results and is waiting for the application to finish reading them over the connection.

A wait event answers **what the session is waiting for**. It does not automatically answer **why the system is slow**. For instance, an I/O wait might be caused by slow storage, a query reading too many pages, an ineffective cache, or an unnecessary full table scan. A lock wait might be caused by a transaction holding locks too long, inconsistent data access ordering, or many requests concurrently updating a hot row.

### 1.1. Three States to Distinguish

| State | Meaning | Observation Focus |
|---|---|---|
| Running (on CPU) | The session is scheduled for execution or using CPU | CPU, execution plan, rows processed, computations, and CPU contention |
| Waiting | The session pauses to wait for an event or resource | Wait type, wait duration, involved resource, and owning session if applicable |
| Idle | The session has no work to execute at the time of observation | Determine whether it is waiting on the application, holding an open transaction, or just a normal pool connection |

A CPU-intensive query may not appear as a specific wait event. Thus, seeing no wait event does not mean the query is fast or the database has no problem. Combine OS CPU statistics, database process CPU usage, runnable session counts, statement CPU time, and end-to-end latency.

### 1.2. Current Wait Events vs. Cumulative Statistics

Two common observability data types:

- **Current snapshot:** shows what a session is waiting on right when the status query is run. Useful for diagnosing ongoing incidents, though a single snapshot can miss short events or capture a transient state.
- **Cumulative or interval statistics:** aggregates wait counts, total wait time, or average wait time since statistics started or since the last reset. Useful for finding event groups consuming large amounts of time, though long accumulation windows can mask recent shifts.

When reading cumulative statistics, know the reset timestamp, uptime, and sampling interval. Compare deltas between two samples over a defined window rather than assuming the largest total time represents the current problem. If many sessions wait concurrently, summed wait time across sessions can exceed elapsed wall-clock time.

## 2. Common Wait Event Categories

Wait event names and groupings differ across PostgreSQL, MySQL, SQL Server, Oracle, and other DBMSs. Consult the exact version documentation and understand each event's semantics before comparing. The categories below classify events by the underlying nature of the issue.

### 2.1. Transaction Lock Waits

A session needs to read or modify data but must wait for another transaction to release a conflicting lock. For example, Session A updates a row in `inventory` without committing; Session B trying to update the same row must wait depending on isolation level and locking rules.

Signals to check:

- Which lock mode is the waiting session requesting, and on which table, row, page, or resource?
- Which session holds the lock and when did its transaction start?
- Is the lock-holding session still executing SQL, waiting on the application, or idle inside an unfinished transaction?
- Are multiple sessions waiting on one session, forming a large blocking branch?

Lock waits are usually a direct symptom of blocking. However, the blocking session may not be the most CPU-heavy SQL statement. A session that opens a transaction, finishes an update, and then waits on a user or external service can hold locks for a long time and back up many downstream sessions.

### 2.2. Data I/O and Log I/O Waits

This category involves reading or writing data on storage devices:

- **Data page reads:** a query needs a page not in cache and must wait to read from data files.
- **Page writes or checkpoints:** the DBMS writes modified pages to storage according to engine mechanics.
- **Log/redo/WAL writes:** transactions must wait for log records to be durably written per commit guarantees.
- **Temporary space reads/writes:** sort, hash join, or materialization operations exceed memory capacity and generate temporary I/O.

Do not conclude storage is slow simply because you see many I/O waits. Also inspect per-operation latency, IOPS, throughput, queue depth, cache hit ratio, pages read/written, and load distribution across files or devices. A query scanning huge data volumes can generate high I/O wait time even when storage meets its rated capacity.

Waiting on log writes at commit also differs from waiting on data reads. If commit confirmation latency rises due to log flushing, examine log device latency, log generation volume, commit frequency, sync settings, and replica acknowledgments if synchronous replication is enabled.

### 2.3. Latches, Lightweight Locks, and Internal Synchronization Waits

The DBMS uses internal synchronization mechanisms to protect memory structures, buffer pages, metadata, or queues. Some products call these latches, lightweight locks, mutexes, or spinlocks; they differ from transactional locks used by applications to protect business data.

Internal synchronization waits can rise when many sessions contend on the same page, metadata structure, counter, or shared resource. A brief event appearing frequently is not necessarily alarming; inspect total time, share of total processing time, concurrency level, and the specific resource. If many sessions hit the same hot page, you may need to revisit lock distribution, index design, write ordering, or load partitioning.

### 2.4. Memory, Sort/Hash, and Temporary Data Waits

Queries need memory for sorting, hash joins, hash aggregates, or holding intermediate result sets. When allocated memory is insufficient or capped, the DBMS may split operations into multiple passes and spill temporary data to disk. This can surface as temporary I/O waits, memory allocation waits, or engine-specific events.

Inspect input sizes, estimated vs. actual row counts, row width, group counts, join types, and spill indicators. Increasing configured memory may help individual queries, yet raises the risk of total allocations exceeding RAM when many large queries run concurrently. Evaluate both per-query memory and system-wide concurrency.

### 2.5. Network and Application-Side Waits

Some events indicate the database is waiting for data from the client or waiting for the client to receive results. For example, the application reads results slowly, the network has high latency, or the query returns too many rows. In PostgreSQL, client wait states such as `ClientRead` or `ClientWrite` can help identify this; exact names vary by DBMS.

Do not attribute all client wait time to network bugs. Check result set size, application consumption speed, round-trip count, application-tier processing time, connection pools, and network latency. A session waiting on a client while keeping a transaction open can continue holding locks or snapshots, impacting other sessions.

### 2.6. Replication and Other Resource Waits

Architectures with replicas or synchronous mechanisms can incur waits for replica acknowledgments, log shipping, data apply, or coordinator resources. Cross-check events against replication lag, replica health, transfer throughput, apply time, and consistency requirements.

There are also events related to schedulers, workers, parallel queries, metadata, backups, and maintenance. Classify them using engine documentation. Never lump every event containing the word `wait` into a single root cause.

## 3. Blocking and Blocking Chains

### 3.1. Waiting Sessions and Blocking Sessions

In a lock conflict, the **blocked** session is the one forced to wait. The **blocker** session is the one holding the resource preventing the other from proceeding. This relationship is directional: the waiting session depends on the blocking session.

Example:

```text
Session 101: BEGIN; UPDATE inventory ...;  (holds lock, not yet COMMITted)
       |
       +---- blocks ----> Session 202: UPDATE inventory ...; (waiting)
```

As long as Session 101 keeps holding the lock, Session 202 cannot complete the conflicting update. When Session 101 commits or rolls back, the lock is released and Session 202 can proceed unless another blocker remains.

### 3.2. Multi-Level Blocking Chains

A blocking chain occurs when a waiting session is itself holding a resource needed by another session. For example:

```text
Session 101                 Session 202                 Session 303
Holds lock A                Holds lock B                Waiting for lock B
     ^                           |
     |                           +---- blocks -----------> Session 303
     +------ blocks -------------+
             Session 202 waiting for lock A
```

Interpreting the dependency relationships:

- Session 202 is waiting for Session 101 to release lock A.
- While waiting, Session 202 still holds lock B.
- Session 303 needs lock B, so it is blocked by Session 202.
- Session 101 is the root blocker in the observed chain because it holds a lock while not being blocked by another session in that chain.

The root blocker is the first point to investigate because releasing it can unblock many downstream sessions. The root blocker is not necessarily the longest-running session or the highest CPU consumer. It can be `idle in transaction`, meaning its most recent statement finished while the transaction remains open.

### 3.3. Blocking Chains vs. Deadlocks

A blocking chain is a wait relationship that resolves once the blocker finishes or releases resources. A deadlock occurs when transactions form a dependency cycle—for example, A holds resource 1 and waits for resource 2, while B holds resource 2 and waits for resource 1. The DBMS usually detects the wait cycle and aborts one transaction to break the deadlock.

A snapshot of a blocking chain is not enough to prove a deadlock. Inspect deadlock logs or DBMS diagnostic tools, resource access order, and the involved transactions. Deadlocks usually require adjusting access ordering, transaction scope, or batch splitting; prolonged blocking usually requires finding sessions holding resources for too long.

## 4. Workflow for Analyzing Wait Events and Blocking Chains

### Step 1 — Define Incident Timeframe and Scope

Record the start time, end time, affected user groups, failing endpoints or jobs, and recent load changes. Cross-check against p50/p95/p99 latency charts, throughput, errors, timeouts, and connection counts. If only a single query is slow, the investigation scope differs from all transactions slowing down together.

### Step 2 — Sample Wait Events Over Intervals

Collect active sessions, states, wait types, events, query start times, transaction start times, SQL statements, users, applications, and hosts if available. Repeat multiple times over a short window suited to the incident. A single sample can miss a blocker that already finished or mistake a fleeting wait for the primary cause.

For cumulative statistics, capture readings at two timestamps to compute interval growth. Do not reset system-wide statistics just for a one-off check without evaluating impact and operational procedures.

### Step 3 — Categorize Events and Identify Time-Consuming Groups

Group events into locks, I/O, logs, internal synchronization, memory, client/network, replication, and scheduler according to engine classifications. Evaluate wait counts, total wait time, average wait time, concurrent session counts, and correlation with user latency.

Do not rank strictly by total time. An event with high total time might be normal background activity; a lock wait occurring for only a few peak minutes might directly cause payment timeouts. Always tie events to workload groups and service objectives.

### Step 4 — Build Blocked-By Edges

For each lock-waiting session, identify the session directly holding the lock. Record the `blocked_session -> blocker_session` edge, the contested resource, and the observation timestamp. For each blocker, check whether it is also waiting on another session. Repeat until you reach an unblocked session in the observed chain, or detect a cycle.

Build a graph or table with columns: waiter, blocker, wait type, resource, wait age, transaction age, current/last SQL, and application. If one blocker has multiple waiters, note the downstream session count to assess blast radius.

### Step 5 — Investigate the Root Blocker and Related Statements

Collect transaction start time, session state, current or most recent SQL statement, transaction duration, application/host, lock mode, and execution plan if available. Pay special attention to:

- Did the session open a transaction and forget to commit/rollback?
- Does the application call an API, wait on user input, or do slow processing while keeping the transaction open?
- Is the same row or lock being updated continuously by many requests?
- Do transactions acquire locks in different orders?
- Does the SQL scan too many rows or hold locks too long due to a missing or suboptimal index?
- Did a batch job, migration, report, or maintenance task overlap with the incident?

If the blocker is idle with an open transaction, trace the cause in application control flow and transaction management. If the blocker is actively running SQL, analyze its execution plan and data volume processed.

### Step 6 — Select Cause-Appropriate Remediation

Remediation options include shortening transactions, ensuring all code paths commit/rollback, reducing external waits while holding a transaction, standardizing multi-resource update ordering, adding or tuning indexes after inspecting plans, splitting batches into smaller chunks, reducing concurrent writes to hot rows, or separating analytical workloads from transactional paths.

Terminating a blocker session can clear a wait chain, but killing a session usually triggers a rollback, adds I/O, and can impact business operations. Perform this only under approved operational procedures after confirming the exact session, rollback impact, and workload owner. Do not automatically kill sessions solely because transaction age or wait time is high.

### Step 7 — Verify After Changes

Re-run scenarios with comparable data, concurrency, and duration. Compare:

- p95/p99 latency and timeout rate of affected transactions;
- lock wait counts, total wait duration, and blocking chain length;
- transactions/sec or queries/sec;
- CPU, memory, data I/O, log I/O, and temporary data;
- deadlock counts and transaction errors;
- impact on other workloads and application latency.

A change is only considered effective when it reduces the target symptoms without introducing a severe bottleneck elsewhere.

## 5. PostgreSQL Observation Query Examples

PostgreSQL provides `pg_stat_activity` for inspecting session states and wait events, along with `pg_blocking_pids(pid)` to obtain PIDs blocking a session. The query below lists direct blocking relationships at execution time:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocker.pid AS blocker_pid,
    blocked.usename AS blocked_user,
    blocker.usename AS blocker_user,
    blocked.application_name AS blocked_application,
    blocker.application_name AS blocker_application,
    blocked.wait_event_type,
    blocked.wait_event,
    clock_timestamp() - blocked.query_start AS blocked_query_age,
    blocked.state AS blocked_state,
    clock_timestamp() - blocker.xact_start AS blocker_xact_age,
    blocker.state AS blocker_state,
    blocked.query AS blocked_sql,
    blocker.query AS blocker_current_or_last_sql
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocker_pid
WHERE blocked.pid <> pg_backend_pid()
ORDER BY blocker.xact_start NULLS LAST, blocked.query_start;
```

Notes on reading the results:

- `blocked_query_age` is the query age since `query_start`, not an exact lock wait timer. `pg_stat_activity` reflects current wait events; to see progression, sample repeatedly or use a historical monitoring system.
- `blocker_xact_age` shows how long the blocker's transaction has been open when `xact_start` is present. A long transaction is not automatically a bug, but is a key signal to inspect when holding locks.
- If the blocker is `idle in transaction`, the SQL column may show the most recent statement rather than an active one. Check the application and transaction flow to find why it has not ended.
- This query displays direct blocking edges. If a blocker is itself blocked, look up that PID in `blocked_pid` to trace the chain toward the root blocker.
- PIDs can disappear or change between samples when sessions terminate. The output is a point-in-time snapshot, not a full history.

To inspect active sessions and wait events without restricting only to lock waits:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    query_start,
    xact_start,
    query
FROM pg_stat_activity
WHERE backend_type = 'client backend'
  AND state IS DISTINCT FROM 'idle'
ORDER BY query_start NULLS LAST;
```

These queries require appropriate privileges to read session statistics. Visibility into other users' SQL text and sessions depends on PostgreSQL role configuration. In production environments, restrict access to results because SQL statements may contain sensitive data or business details.

## 6. MySQL Observation Examples

On MySQL instances with the `sys` schema, `sys.innodb_lock_waits` can help inspect InnoDB lock wait relationships and direct blockers:

```sql
SELECT
    waiting_pid,
    blocking_pid,
    wait_age,
    locked_table,
    locked_index,
    waiting_query,
    blocking_query
FROM sys.innodb_lock_waits
ORDER BY wait_age_secs DESC;
```

Available views and columns depend on the MySQL version and Performance Schema configuration. If this view is unavailable, query `performance_schema.data_lock_waits`, `performance_schema.data_locks`, and corresponding thread metadata per your version's documentation. Verify column names and read privileges before adding queries to operational runbooks.

The output shows the waiter, blocker, and directly contested lock object. To find the root blocker, check whether `blocking_pid` appears as a `waiting_pid` in another row. If so, follow the chain until reaching a session not blocked in the current snapshot. Combine with transaction age and current/recent statements to determine why the lock has not been released.

## 7. Real-World Scenario: One Session Blocking Multiple Transactions

Suppose a retail system has three groups of sessions:

| Session | Workload | Observed State |
|---|---|---|
| 410 | Updating inventory inside a transaction | `idle in transaction`, holding row locks |
| 522 | Confirming an order | Waiting on a lock held by Session 410 |
| 638 | Updating shipping status | Waiting on a lock held by Session 522 |
| 701 | Reporting query | Running, reading heavy data, not in this lock chain |

Session 410 is likely the root blocker. Session 522 is both waiting on Session 410 and holding another lock needed by Session 638. Looking only at Session 638 might suggest Session 522 is the ultimate cause. Tracing the chain shows Session 410's transaction must be investigated first.

Suppose Session 410 already updated inventory, and then the application called a shipping service before committing. Long external service latency kept the transaction open. The right fix is to redesign transaction boundaries so locks are not held while waiting on external services, using patterns such as an outbox or asynchronous processing when events must be emitted reliably after commit. Adding an index for Session 638's statement alone will not release the lock held by Session 410.

After the change, re-measure long-open transaction counts, lock waits, order confirmation p95/p99, and timeout rates. Also verify the business flow handles shipping service errors or slowness properly.

## 8. Common Mistakes When Reading Wait Events

- **Treating the top event as the root cause.** High total wait time is only a starting point. Cross-check workload, resources, timestamps, and service objectives.
- **Confusing query age with wait duration.** Time since query start does not mean the entire duration was spent waiting. Use proper wait metrics or sampling to estimate wait periods.
- **Inspecting only blocked sessions and ignoring blockers.** Waiting sessions are usually victims. Follow blocking edges to locate the root resource holder.
- **Assuming blockers always run heavy SQL.** An idle transaction that has not committed can hold locks longer than an active query.
- **Equating every wait with a lock wait.** I/O, log flush, internal synchronization, client, and replication waits have different mechanisms and fixes.
- **Concluding from a single snapshot.** Sessions may finish right after sampling; history or consecutive samples are needed to see progression.
- **Increasing timeouts to mask symptoms.** Longer timeouts can keep queues and connections held even longer. Find the cause of waiting and evaluate SLAs first.
- **Killing sessions without evaluating rollback cost.** Rollbacks can take a long time, generate heavy I/O, and impact business data. Confirm owners and operational procedures before intervening.
- **Adding memory or I/O without inspecting plans.** The cause may be queries scanning too much data, prolonged transactions, or contention on shared structures.

## 9. Wait Event Investigation Checklist

- [ ] Recorded timeframe, workload, endpoints, and affected user groups.
- [ ] Cross-checked wait events against p95/p99, throughput, errors, and timeouts.
- [ ] Distinguished current snapshots from cumulative statistics and noted sampling intervals.
- [ ] Classified events by lock, I/O, log, memory, internal synchronization, client, or replication.
- [ ] Collected waiter, blocker, resource, transaction age, and related SQL.
- [ ] Traced the blocking chain to identify the root blocker or deadlock cycle.
- [ ] Checked for idle-in-transaction sessions and external calls inside transactions.
- [ ] Inspected execution plans, statistics, and actual rows when suspecting a query holds resources too long.
- [ ] Selected cause-appropriate remediation and evaluated rollback impact if terminating a session is considered.
- [ ] Re-ran a representative scenario and compared waits, latency, throughput, and resources after changes.

## Conclusion

Wait events tell you which resource or condition a session is waiting on; blocking chains tell you which session a waiting session depends on. These two views complement each other during performance investigations. Distinguish lock waits from I/O, logs, memory, internal synchronization, and application-side waits, while recognizing that CPU-bound queries may not appear as wait events.

When blocking chains occur, follow waiter-to-blocker edges to identify the root blocker, and inspect transaction age, session state, and related SQL. Choose changes based on verified causes, then re-measure percentile latencies, wait times, throughput, and resources under identical load conditions. That is how observability data turns into verifiable optimization decisions.
