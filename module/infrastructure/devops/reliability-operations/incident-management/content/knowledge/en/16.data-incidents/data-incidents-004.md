# Investigating Slow Queries, Locks, Deadlocks, and Connection Pool Exhaustion

An application can report a "database timeout" for many reasons: a query genuinely takes a long time to read data, a transaction is waiting on a lock, two transactions form a deadlock cycle, or a request fails to acquire a connection from the **application's connection pool**. These scenarios share identical external symptoms yet **require different verification and containment strategies**. Raising connection counts while the database is already overloaded can worsen the incident; arbitrarily terminating a session holding a transaction can lose in-flight work and trigger duplicate retries.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, focusing on detection, impact assessment, Incident Command organization, investigation and mitigation, recovery verification, emergency communication, blameless postmortems, runbook updates, and drills.

> **Principle:** Before changing connection pools, killing sessions, or editing queries, determine **at which layer requests are waiting**, **which resource is the bottleneck**, **which transaction holds the resource**, and **what evidence proves user recovery**. "Timeouts exist" does not explain where they occur; "locks exist" does not mean a deadlock; "the pool is full" does not guarantee the database ran out of connections.

SQL examples focus on **PostgreSQL** to illustrate read-only system observation. Column names, versions, tools, and syntax vary across PostgreSQL, MySQL, SQL Server, Oracle, managed DB services, and connection proxies. All queries, operational measures, SEVs, limits, and timeframes in this lesson are **learning examples**, not authorized production commands or pre-approved SLAs.

## 1. Mapping the Full Duration of a Request

### 1.1. "Slowness" Happens Before, Inside, or After the Database

```mermaid
flowchart LR
    U["User / Client"] --> GW["Gateway / API"]
    GW --> AQ["App processing queue"]
    AQ --> POOL["Waiting to acquire connection from app pool"]
    POOL --> DB["DB connection / query"]
    DB --> LOCK["Lock wait / I/O / CPU / plan"]
    LOCK --> OUT["Query result"]
    OUT --> APP["Mapping / business logic / response"]
    APP --> U
```

End-to-end latency can be decomposed across stages:

```text
T_user_journey
  = T_network_and_gateway
  + T_app_queue
  + T_pool_acquisition
  + T_db_network
  + T_db_execution_and_wait
  + T_app_processing
  + T_downstream_and_response
```

This is a **decomposition model**, not an exact measurement formula for every asynchronous request. A single journey may run multiple parallel queries, retries, queues, or partner calls; total latency does not always equal the simple sum of metrics collected separately across different request sets.

Example:

- API p95 = **5,200 ms**.
- Pool connection acquisition wait p95 = **4,500 ms**.
- DB query execution p95 for queries **that entered the DB** = **180 ms**.

The primary signal is **congestion before query execution**. You cannot conclude the DB is running 5.2-second queries. Nor should you add p95s across layers to compute end-to-end p95: percentiles measured on different request populations cannot be summed directly.

### 1.2. Defining Four Core Phenomena

| Phenomenon | Definition | Typical Signals | Common Mistake |
|---|---|---|---|
| **Slow query** | Execution/wait duration of one or more SQL statements rises above expectation | High query duration, bad query plan, high I/O or CPU, sort spills | Assuming all app timeouts are caused by slow SQL |
| **Lock contention** | Transaction/statement cannot proceed because another session holds a conflicting lock | Lock-related wait events, blocking PIDs, long transactions | Treating any lock as a deadlock or killing immediately |
| **Deadlock** | A wait cycle forms between transactions and cannot progress without breaking the cycle | DB detects deadlock, rolls back a victim, corresponding transaction error | Assuming two waiting sessions automatically mean a deadlock |
| **Pool exhaustion / connection wait** | Requests fail to acquire a connection within timeout; can occur at app/proxy pool or DB limit | Active/busy near pool max, rising pending acquires, acquisition timeouts | Assuming DB hit `max_connections` or raising pool size fixes it |

These four phenomena can form a **causal chain**: one slow transaction holds a lock long → many transactions wait → requests hold connections longer → app pool fills → new requests time out. Here **pool saturation is a downstream symptom**, while the transaction/lock is where investigation belongs.

### 1.3. How Latency, Throughput, and Concurrency Interact

An approximate steady-state relationship is:

```text
L = lambda * W

L       : average number of requests present in the system
lambda  : average completion throughput (requests/second)
W       : average time a request spends in the system (seconds)
```

This is **Little's Law**, subject to system and measurement-window assumptions—not a formula to derive directly from p99. When connection hold time rises while arrival rate stays flat, concurrent requests needing connections rise, crowding the pool. Uncontrolled retries can also push the arrival rate above real demand.

## 2. Initial Triage: Define User Impact Before Inspecting DB Internals

### 2.1. What Users Actually Cannot Do

Never just log "PostgreSQL CPU 95%." Determine:

- **Which journey:** login, checkout, order creation, reconciliation, search, report download, inventory update?
- **What impact:** timeouts, results too slow to remain useful, commit failures, duplicate retries, corrupted data, or pending orders?
- **Scope:** unique users, tenants, regions, endpoints, app versions, partitions, or operation types?
- **Duration and trend:** when did it start, continuous or spiky, spreading or approaching business cutoffs?
- **Observability:** is telemetry fresh, with proper denominators and breakdowns?
- **Data risk:** could timed-out requests have committed; are monetary operations or irreversible side effects involved?

A client-side timeout **does not prove the transaction rolled back**. If the response was lost after commit, retries lacking idempotency can create duplicate transactions. Thus, the impact lead and data/business owners should reconcile by `transaction_id` or `idempotency_key` before bulk retrying.

### 2.2. Severity and Action Priority Are Two Separate Axes

A slow query affecting a secondary report may have low severity, while a query holding a lock that blocks critical payments has major consequences. A new batch job locking tables and about to compound contention may require **high priority to pause the batch**, even if current impact is narrow.

The IC classifies severity by **user impact, correctness/durability, scope, deadlines, and controllability**—not a fixed CPU, connection, or deadlock threshold. When data is missing, log **provisional** severity, confidence level, owner, and review time; never convert unknown to 0.

### 2.3. Initial Triage Record Example

> **10:06 ICT — Checkout timeouts rising in East region**
>
> **Confirmed:** 18% of eligible checkout attempts timed out in the 10:00–10:05 window; pool wait counts surged on the new app version.
>
> **Unknown:** Whether queries are executing slowly or waiting on locks; whether timed-out transactions committed without responses; impact on tenant B.
>
> **In progress:** App owner inspecting pool acquisition and retries; DBA checking sessions/locks with read queries; payment owner reconciling timed-out transaction IDs.
>
> **Decision:** IC opens incident with provisional severity per policy, maintains update cadence, and sets next verification checkpoint pending independent evidence.

Each signal should note **event time, observation time, source, and scope**, especially when DB and app dashboards use different timezones or aggregation windows.

## 3. Locating Bottlenecks from Traces and Metrics

### 3.1. Layer-by-Layer Signal Matrix

| Signal | Suggested Cause | Follow-Up Checks |
|---|---|---|
| Pool acquisition p95 spikes; DB query runtime normal for executed queries | App pool busy, leaks, excessive in-flight work, or DB/proxy limits | Active/idle/pending counts, connection hold time, instance count |
| Many DB `state=active` sessions, high CPU or I/O saturation | Heavy scan/join/sort queries, insufficient capacity, or contention | SQL fingerprints, query plans, buffers/cache, I/O wait |
| Multiple `wait_event_type=Lock` sessions sharing a blocking PID | Lock wait chain exists | Blocker transaction, lock mode, transaction age, root cause |
| Deadlock events/logs spike; victim transactions error | Wait cycle detected by DB | Lock acquisition order map, SQL statements, involved transactions |
| Many `idle in transaction` sessions holding old transactions | Client stopped querying without committing or rolling back | Code path, cancellation handling, xact start time, owner |
| DB connection count near limit while one app pool has few waiters | Other apps/workers or proxies consuming connections | Total theoretical pool budget, other services, admin/reserved slots |
| Network timeouts rise while DB sessions stay largely unchanged | Connectivity, DNS, TLS, firewall, proxy, or requests never reached DB | Network/connect telemetry, handshake errors, independent paths |
| DB looks fine, yet business throughput drops and queue age climbs | Work stalled in app/workers or async pipelines | Queues, consumer concurrency, completion events, dependencies |

Never jump directly to **root cause** from one metric. High CPU might stem from slow queries adding load, or from a retry storm triggered after app pool exhaustion.

### 3.2. Distinct Timestamps to Capture

For linkable requests and traces, distinguish:

- `received_at` and `handler_started_at`;
- `pool_acquire_started_at` / `pool_acquired_at`;
- `db_query_sent_at` / `db_query_completed_at`;
- `transaction_started_at` / `transaction_committed_at`;
- `response_sent_at`;
- `retry_attempt`, `idempotency_key`, and `trace_id`.

Not every tool exposes all of these; document evidentiary gaps. APM query duration may include network, client-side queuing, or row fetching depending on instrumentation; know exact measurement boundaries.

## 4. Slow Queries: Finding SQL Fingerprints and Execution Reasons

### 4.1. Common Root-Cause Categories

| Cause Category | Examples | Signals / Checks |
|---|---|---|
| **Query shape/plan** | Missing index, bad join cardinality, expensive sort/hash | Plans, estimated vs. actual rows in safe environment, query fingerprints |
| **Query statistics** | Stale stats after data distribution shifted, causing bad plan choices | `ANALYZE` timestamps, cardinality shifts, before/after plans |
| **I/O and memory** | Cold data reads, random I/O, sorts spilling to disk | I/O wait, temp files, contextual cache hit rates |
| **CPU** | Heavy expressions, large joins/aggregations, high concurrency | Host/DB CPU and active query counts |
| **Lock wait** | `UPDATE` waiting on another transaction or DDL lock | Wait events, blocking PIDs; do not blame indexes prematurely |
| **Replication/consistency wait** | Commits/reads waiting for synchronous replication or quorum | Wait events matching actual configuration |
| **Resource interference** | Batches/reports starving OLTP resources | Batch schedules, pool/CPU/I/O, concurrency |
| **N+1 / query storm** | Single request fires hundreds of small queries | Trace span counts, DB call volume per journey |

A query "running for 8 seconds" may spend 7 seconds **waiting on a lock** and only 1 second executing. Separate wait time from compute cost before proposing indexes or SQL rewrites.

### 4.2. Investigating by Fingerprint and Time Window

Group similar queries after normalizing literals/parameters (per APM, DB, or query-stats capabilities). For each group, inspect:

- Call count, throughput, p50/p95/p99, and total resource time consumed.
- Timeout rates, query cancellations, retries, and row/result sizes.
- App version, schema, feature flag, tenant, and region.
- When the query plan or data volume changed.
- Whether lock waits, I/O, CPU, or pool acquisition preceded SQL execution.
- Which queries impact critical journeys.

A rare 30-second query may matter less than a 200 ms query called 20,000 times in a burst. **Total load and tail latency** both matter.

### 4.3. Read-Only SQL to Observe Active Queries (PostgreSQL)

These examples use **SELECT** only and require proper authorization on an appropriate system and version. `pg_stat_activity` can expose sensitive queries or session/user details; never paste raw SQL, user IDs, or connection info into broad channels. Monitoring queries also consume resources, so apply limits.

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS active_query_age,
    now() - xact_start  AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
  AND state = 'active'
ORDER BY query_start NULLS LAST
LIMIT 50;
```

**Reading the output:** `active_query_age` applies meaningfully to `state='active'` sessions; if waiting on a lock, query age includes wait time. `transaction_age` may be `NULL`. This is a **point-in-time snapshot**, not a replacement for time-series metrics.

If `pg_stat_statements` is installed and authorized, inspect cumulative statistics:

```sql
SELECT
    queryid,
    calls,
    round(mean_exec_time::numeric, 2) AS mean_exec_ms,
    round(total_exec_time::numeric, 2) AS total_exec_ms,
    rows
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

This assumes modern PostgreSQL columns (`mean_exec_time` / `total_exec_time`) and an enabled extension. These stats **are not real-time p95s**; they depend on accumulation periods, resets, permissions, and DB scope. Compare snapshots/deltas across the incident window or APM data to avoid blaming a query with high historical totals.

### 4.4. Inspecting Execution Plans Without Adding Load

- **Read captured plans** from monitoring/plan-capture tools first.
- Plain `EXPLAIN` shows estimated plans without executing, though it requires permissions and touches catalog/locks; use only per runbook.
- **Never run `EXPLAIN ANALYZE` unconditionally in production:** it executes the query, and on DML statements risks modifying data if uncontrolled.
- Test index, stats, parameter, or SQL changes in an isolated/representative environment first, checking impact on other queries.
- New indexes add write overhead and can take DDL locks; never treat "add an index" as a risk-free hotfix.

## 5. Lock Contention: Find the Blocker Instead of Watching Waiters

### 5.1. Locks Ensure Correctness; They Are Not Inherently Faults

Databases need locks for consistency. Transactions updating the same row queuing briefly is normal if within SLO. Problems arise when locks are **held too long**, many requests contend on the same resource, or waits breach business timeouts.

Types of locks/waits:

- **Row-level contention:** multiple transactions updating the same record/hot key.
- **Table-level / DDL contention:** migrations, schema changes, maintenance, or incompatible locks.
- **Advisory/application locks:** explicit logical locks in app code blocking workflows.
- **Transaction-level waits:** one session waiting for another transaction to end; in PostgreSQL, row lock waits often appear as `transactionid` waits rather than a simple `tuple` row in `pg_locks`.
- **Lock chains:** A blocks B; B holds another resource blocking C. Killing the "final waiter" fails to clear the root blocker.

Do not conclude an error from high `pg_locks` row counts: most granted locks (`granted=true`) are normal.

### 5.2. PostgreSQL: Observing Waiters and Blocking PIDs

```sql
SELECT
    a.pid AS waiting_pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.xact_start AS waiting_transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid()
  AND (
      a.wait_event_type = 'Lock'
      OR cardinality(pg_blocking_pids(a.pid)) > 0
  )
ORDER BY waiting_transaction_age DESC NULLS LAST
LIMIT 50;
```

`pg_blocking_pids` returns PIDs blocking a session per PostgreSQL logic; a session can have multiple blockers. This is a **live observation** that shifts quickly. Insufficient privileges may hide details. Never assume every returned PID is "buggy"; inspect the lock-holding transaction and its business purpose.

### 5.3. Inspecting Blocker Sessions in Detail

```sql
WITH waiting AS (
    SELECT
        a.pid AS waiting_pid,
        unnest(pg_blocking_pids(a.pid)) AS blocking_pid
    FROM pg_stat_activity AS a
    WHERE a.datname = current_database()
      AND a.wait_event_type = 'Lock'
)
SELECT
    w.waiting_pid,
    w.blocking_pid,
    b.application_name AS blocker_application,
    b.state AS blocker_state,
    now() - b.xact_start AS blocker_transaction_age,
    b.wait_event_type AS blocker_wait_type
FROM waiting AS w
LEFT JOIN pg_stat_activity AS b ON b.pid = w.blocking_pid
ORDER BY blocker_transaction_age DESC NULLS LAST
LIMIT 50;
```

The goal is separating **waiters** from **blockers**. If a blocker is `idle in transaction`, the app finished its SQL statement without calling **COMMIT/ROLLBACK**, keeping locks and snapshots open. If the blocker itself waits on another resource, follow the chain rather than acting on an arbitrary PID.

### 5.4. Why Do Transactions Hold Locks Too Long?

Common patterns:

- Opening a transaction too early, then making HTTP/partner calls or slow work.
- Acquiring locks in opposite orders across two code paths.
- `UPDATE` statements touching too many rows without tight predicates or pagination.
- DDL/migrations running alongside OLTP traffic.
- A hung worker leaving connections/transactions open.
- ORMs keeping sessions open across steps with unclear transaction boundaries.
- Too many writers updating a single "hot row" (counter, balance, entity sequence).

Before intervening, assess whether the transaction has **data impacts or external side effects**, who owns it, rollback costs, and what actions are authorized.

### 5.5. Never Kill the Blocker Reflexively

Canceling a query or terminating a session rolls back the DB transaction and frees locks, yet:

- The app may have called partners or emitted messages prior to rollback.
- Retries can create duplicates if idempotency is missing.
- Rolling back a large transaction can consume heavy time and I/O.
- A legitimate maintenance operation might be required for system health.
- If the underlying trigger remains, another transaction will soon become the new blocker.

Only authorized roles per runbook should evaluate **cancel/terminate/rollback**, paired with verification and communication plans. **Examples in this lesson intentionally omit session-termination or production data-modifying commands.**

## 6. Deadlocks: Detecting Wait Cycles Without Confusing Them with Long Lock Waits

### 6.1. Two-Transaction Example

- Transaction **T1** locks order A, then requests a lock on order B.
- Transaction **T2** locks order B, then requests a lock on order A.
- T1 waits for T2 to release B; T2 waits for T1 to release A → **wait cycle**.

```mermaid
flowchart LR
    T1["Transaction T1"] -->|"Holding lock"| A["Order A"]
    T2["Transaction T2"] -->|"Holding lock"| B["Order B"]
    T1 -.->|"Waiting for lock on"| B
    T2 -.->|"Waiting for lock on"| A
```

In PostgreSQL, the engine detects deadlocks after a configured timeout and usually **aborts a victim transaction** to break the cycle. Consequently, after a deadlock error appears, the specific cycle has often already vanished from `pg_stat_activity`. Inspect **deadlock logs and transaction/query histories**, not just post-incident snapshots.

### 6.2. Distinguishing Three Situations

| Phenomenon | Wait Cycle Exists? | Interpretation |
|---|---|---|
| Normal lock wait | Not necessarily | One transaction waits for another to finish; can clear naturally |
| Deadlock | **Yes** | Unbreakable wait cycle; DB picks a victim or equivalent mechanism |
| Lock timeout | Not necessarily | Statement/transaction exceeded lock wait timeout and aborted per config |

A `lock_timeout` error does not mean the DB detected a deadlock. `statement_timeout` covers multiple wait/execution phases; `pool acquisition timeout` typically occurs **before a query gets a connection**. Error types guide verification but do not replace traces.

### 6.3. Observing Deadlocks via Stats and Logs

PostgreSQL database-level statistics track cumulative deadlock counters:

```sql
SELECT
    datname,
    deadlocks,
    stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

This counter **is not deadlocks in the last 5 minutes**. Measure deltas between timestamps and inspect `stats_reset`; corroborate with error logs, app traces, transaction IDs, and deployment versions. Deadlock logs may include sensitive SQL or object names—keep them in access-controlled channels.

### 6.4. Systemic Causes and Risk Reduction

- Differing **lock acquisition order** across code paths updating the same entities.
- Long transactions holding numerous locks.
- Batches updating multiple rows in non-deterministic order.
- Retry/parallelism patterns causing transactions to collide on shared resources.
- DDL and DML contending for locks unpredictably.
- Application locks mixed with DB locks creating cross-layer cycles.

Long-term fixes typically standardize **update ordering**, shorten transactions, reduce hot-key contention, move external I/O outside transactions, chunk batches, and bound retries **only when business semantics prove safe**.

### 6.5. Deadlock Retries Must Verify Correctness

A deadlock victim rolls back at the DB layer, yet work outside the transaction (emails, payment calls, non-outbox events) **may already have happened**. Before retrying:

1. Identify the exact error and transaction boundaries.
2. Check business outcomes of the prior attempt, especially for payments.
3. Use verified idempotency keys or deduplication guards.
4. Enforce retry caps, exponential backoff, and jitter per policy.
5. Monitor retry load on pools, locks, and the DB.
6. If deadlock rates climb fast, **do not raise retry limits endlessly**; reduce contention and fix lock ordering.

## 7. Connection Pool Exhaustion: Separating App Pools, Proxies, and DB Limits

### 7.1. Three Easily Confused Connection Layers

```mermaid
flowchart LR
    R["Waiting request"] --> P["App connection pool"]
    P --> X["Connection proxy / PgBouncer if present"]
    X --> DB["PostgreSQL server sessions"]
    DB --> Q["SQL execution or lock/IO wait"]
```

An app can exhaust **its own internal pool** while every connection is held and the DB still has spare slots. Conversely, an app may fail to open connections because the DB or proxy hit its cap; raising `maxPoolSize` at the app can make matters worse.

When using pooling proxies like PgBouncer, distinguish **client connections** from **server connections**. Pool modes (session/transaction/statement) affect session semantics, prepared statements, and transactions; **never switch pool modes mid-incident without compatibility assessment**.

### 7.2. Mandatory Pool Metrics

| Metric | Interpretation | Compare Against |
|---|---|---|
| **Pool max / configured size** | Max connections per instance/pool | Instance count, autoscaling, DB/proxy capacity |
| **Active / borrowed** | Connections currently checked out by app | Hold time and useful transaction rate |
| **Idle / available** | Connections ready for new requests | Load distribution and leak indicators |
| **Pending / waiters** | Requests waiting to borrow a connection | Pool acquire latency, request concurrency |
| **Acquisition timeout/error** | Requests failing to borrow before deadline | App SLIs, error classes, timeout settings |
| **Connection hold time** | Duration app holds connection, even without querying | DB query time, app code paths |
| **New connection rate** | Churn rate of opening/closing connections | Connect churn, TLS/auth overhead, DB CPU |
| **DB active/idle/idle-in-transaction** | Session states on DB server | Lock waits, transaction ages, pool/proxy mapping |

Note: an `idle` DB connection **is not necessarily free in the app**. The app may have borrowed it and failed to return it while executing no query, appearing `idle` in PostgreSQL. Diagnosing leaks requires **borrowed/hold-time** metrics and app traces, not `pg_stat_activity` alone.

### 7.3. Computing Theoretical Limits Across Instances

Suppose 12 pods each have a max pool size of 20 connections:

```text
Potential application connections = 12 * 20 = 240

PostgreSQL max_connections = 200  (assumed)
Practical budget for this service < 200
  due to admin/reserved connections, other services, and maintenance
```

240 is the **theoretical ceiling** if all pools open fully, not actual active connections. With `max_connections=200`, this service cannot simultaneously hold 240 server sessions without pooling/multiplexing or tighter caps. Autoscaling from 12 to 20 replicas lifts the theoretical ceiling to 400, **worsening connection pressure**.

Capacity checks must sum **all app pools, batch jobs, background workers, admin sessions, and proxies** alongside actual connection usage—never check one deployment in isolation.

### 7.4. Read-Only SQL to Observe DB Connection States

```sql
SELECT
    application_name,
    state,
    wait_event_type,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type
ORDER BY sessions DESC
LIMIT 50;
```

To inspect long-open transactions:

```sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start
LIMIT 50;
```

This is a **database-wide snapshot for the current DB name**, not proof of which pool "leaked." Sessions under different roles or proxies may need external mapping data. A long transaction is not automatically buggy if it is a valid job, though its owner and impact must be known.

### 7.5. Common Causes of Pool Saturation

- Slow queries or lock waits causing connections to be held longer.
- Code failing to release connections on error or cancellation paths.
- Opening transactions while waiting on external APIs/partners.
- Traffic bursts exceeding processing capacity.
- Retry storms after timeouts inflating concurrency above real demand.
- Autoscaling spinning up more independent pools, spiking server connections.
- Proxy or DB rejecting new server connections.
- Connection churn from short lifetimes, resets, network drops, or credential rotations.
- One slow downstream route making upstream requests hold connections too long.
- Pools fragmented per tenant/role/database; small individually, huge in aggregate.

**Never treat increasing pool size as the default mitigation.** If the bottleneck is DB CPU, locks, I/O, or throughput, higher concurrency worsens contention and tail latency.

## 8. Timeouts: Classifying by Origin and Consequence

### 8.1. Different Timeouts Have Different Meanings

| Timeout | Typical Origin | Can Occur Before Sending SQL? | What to Check |
|---|---|---|---|
| **Pool acquisition timeout** | App waiting to borrow connection | **Yes** | Pool busy/idle/waiters, hold time |
| **Connection/connect timeout** | Establishing connection to DB/proxy | **Yes** | DNS/network/TLS/auth, server slots, proxy |
| **Lock wait timeout** | DB while SQL waits for lock | No | Blockers, lock modes, transaction lengths |
| **Statement/query timeout** | DB or driver aborting slow query | Usually after sending query | SQL runtime, wait events, cancellation semantics |
| **Request/client timeout** | Gateway, HTTP client, app | **Yes** | Full trace; DB might still be executing |
| **Transaction timeout** | System/framework transaction cap | Implementation-dependent | Transaction boundaries, rollbacks, side effects |
| **Idle-in-transaction timeout** | DB terminating idle open transaction | Not query duration | Code path leaving transactions open and idle |

A `request timeout` does not guarantee query cancellation or DB rollback. If a client drops the connection, the DB may continue working briefly; verify transaction outcomes before retrying writes.

### 8.2. Do Not "Fix" by Raising Every Timeout

Raising timeouts keeps requests hanging longer, holds pools longer, and turns fast failures into widespread congestion. Cutting timeouts too aggressively triggers excessive retries and spikes load.

Before adjusting timeouts, know:

1. **Who is waiting for whom?**
2. **Which timeout fires first?**
3. **Does the system actually support clean cancellation/rollback?**
4. **Are retries idempotent and bounded?**
5. **Can business deadlines** still be met if waits are extended?

Configuration changes require an owner, scope, timestamp, rollback plan, and impact measurement.

## 9. Investigation Decision Tree Under Tight Time Pressure

```mermaid
flowchart TD
    A["Users report DB timeouts / high latency"] --> B["Confirm journey, affected cohorts, telemetry quality"]
    B --> C{"High pool acquisition wait before sending query?"}
    C -->|"Yes"| D["Inspect borrowed/idle/pending, hold time, connection budget"]
    C -->|"No or unclear"| E["Inspect DB active queries, wait events, query fingerprints"]
    D --> F{"Connections held long due to query/lock?"}
    F -->|"Yes"| E
    F -->|"No/unclear"| G["Inspect leaks, connect errors, proxy, autoscale/retry storm"]
    E --> H{"Lock wait or blocking PIDs present?"}
    H -->|"Yes"| I["Find root blocker and transaction/owner"]
    H -->|"No"| J["Inspect plans, CPU, IO, query storms, capacity"]
    I --> K{"Deadlock errors/logs present?"}
    K -->|"Yes"| L["Analyze wait cycle, victim, lock order, retries"]
    K -->|"No"| M["Analyze contention and lock hold duration"]
    G --> N["Select owned and authorized mitigation"]
    J --> N
    L --> N
    M --> N
    N --> O["Verify user journey, pool/DB metrics, and data"]
    O --> P{"Sustained impact drop and correctness met?"}
    P -->|"Not yet"| B
    P -->|"Yes"| Q["Monitoring/resolution per policy; log timeline & postmortem"]
```

This diagram does not force a single root cause. Bad plans, lock contention, and pool waits can occur **simultaneously**; find the **safest actionable root bottleneck** rather than merely cosmeticizing downstream metrics.

### 9.1. Questions to Answer in the First Few Minutes

- Are APIs slowing **before** or **after** borrowing a connection?
- Once inside the DB, are active sessions burning CPU/I/O or waiting on resources?
- Is there a waiter cluster sharing a root blocker, and which service/transaction owns it?
- Do deadlock logs show wait cycles or victim rollbacks?
- Which pool is saturated—service, pod, or tenant? Are DB slots actually exhausted?
- Were there recent migrations, batches, rollouts, traffic spikes, index/config changes, or autoscales?
- Could timed-out queries have committed or caused external side effects?
- What is the **lowest-risk** action to cut user harm while investigating full root cause?

## 10. Safe Mitigation by Root Cause

### 10.1. Mitigation Decision Matrix

| Incident Type | Candidate Measures | Expected Effect | Risks / Conditions |
|---|---|---|---|
| Heavy query after rollout | Pause rollout/feature, limit expensive queries, revert to verified path | Cuts consumed resources | Code rollback does not undo bad data or migrations |
| Reports/batches starving OLTP | Defer/throttle batches, move schedules or read sources appropriately | Restores capacity for critical transactions | Report backlogs/deadlines and replica staleness |
| Lock chain from long transaction | Coordinate with owner to finish/roll back safely, narrow transactions per process | Frees locks and clears waiters | Transactions hold side effects; reckless kills cause data errors |
| Rising deadlocks | Cut concurrency on contending path, fix lock order, bounded/idempotent retries | Reduces recurring wait cycles | Unsafe retries risk duplicate charges |
| Pool starved by long holds | Trace hold time, leaks, or long transactions; cap new load; fix release paths | Frees pools at source | Closing sessions causes rollbacks, retries, or disruption |
| DB near connection cap | Reduce total pools/scale sensibly, cut churn, tune proxy per policy | Avoids hitting DB limit | Sudden pool cuts raise acquire waits; raising max risks OOM |
| Retry storm | Apply tested backoff/jitter/circuit breakers/admission control | Stops amplified load | Rejects more requests; requires user notice |
| DDL/migration contention | Pause/assess migration per runbook, use safer schema change patterns | Cuts OLTP locking | Mid-flight migration stops may leave states needing cleanup |

**Never make "kill all long queries" a rule.** Valid queries may be recovering data, checkpointing, or processing critical transactions. Any cancel/terminate, pool change, index edit, or DDL must weigh authority, blast radius, side effects, and rollback.

### 10.2. Managing Retries and Admission

One timeout can trigger cascading retries across layers: client → gateway → app → DB driver → worker. If each layer retries three times, load can multiply dramatically depending on logic. Responders must know **which layers may retry**, jitter settings, total attempts, and idempotency.

During pool/lock incidents, cutting concurrent arrivals or **pausing secondary batches** is often safer than inflating pools or workers. Yet load shedding affects real users; measure rejected cohorts, prioritize critical journeys, and clearly communicate degraded mode.

### 10.3. "Working Again" Is Not Enough to Downgrade Severity

After rollback, pending pool waits drop to 0, yet pending transactions await reconciliation; query locks clear, yet order dashboards stay stale; apps reconnect, yet writes still fail. The IC must not downgrade purely on technical metric recovery. Recovery gates must assess **availability, latency, correctness, backlogs, and mitigation durability**.

## 11. Coordinating Incident Command During DB Congestion

### 11.1. Role Separation to Prevent Overlapping Changes

| Role | Primary Duties |
|---|---|
| **Incident Commander** | Manage severity/priority, focus on harm reduction, coordinate decisions, stakeholders, and review gates |
| **App / Service On-call** | Measure pool waits, traces, retries, app releases; verify journeys post-mitigation |
| **DBA / Database SME** | Analyze `pg_stat_activity`, blockers, capacity, plans, deadlocks, failover; advise authorized DB actions |
| **Technical Lead** | Weigh options and trade-offs, assign change operators, prevent conflicting changes |
| **Impact / Observability Lead** | Slice by user/tenant/region, correlate app and DB metrics, verify telemetry quality |
| **Data / Business Owner** | Verify committed transactions, financial/order/reconciliation impacts, business obligations |
| **Comms / Scribe** | Record timeline, evidence, status updates, and unknowns |

The IC need not diagnose every query personally; DBAs propose technical steps, yet production changes or data rollbacks require **proper authority**.

### 11.2. Minimum Decision Log

A record should state:

- **What was observed:** time, source, scope, error rate, and confidence.
- **Bottleneck location:** app pool acquire, DB execution, lock chain, deadlock, or undetermined.
- **Selected action:** e.g., cap report concurrency, roll back release, pause batch.
- **Rationale and trade-offs:** protects checkout, though reports will lag.
- **Decision-maker and operator** per authority.
- **Post-action evidence:** pool waits, blocking sessions, journey success, DB resources, and correctness.
- **Next review time and rollback conditions** if mitigation fails.

Retain peak severity history even after service recovers. Never silently rewrite the timeline around post-incident findings.

## 12. Seven Illustrative Response Scenarios

### Scenario A — API Timeouts from Saturated App Connection Pool

**Observation:** Checkout API p95 is 6 seconds; pool max per pod is 16, active is 16, pending requests climb; executed DB queries show p95 under 120 ms.

**Hypothesis:** Connections are held long by an app code path or unmeasured transaction/trace work; insufficient proof of slow DB SQL.

**Checks:** App acquisition waits, hold time, `getConnection` → `release` traces, DB sessions, pod counts, and waiting requests.

**Mitigation:** Limit concurrency/retries per policy, inspect release paths and connection-holding requests; do not blindly increase pool size.

**Verification:** Acquisition latency drops, end-to-end checkout succeeds, zero duplicate payments from prior timed-out requests.

### Scenario B — Migration Blocking Transaction Table Updates

**Observation:** After a migration starts, many `UPDATE orders` queries wait on `Lock`; waiters share a common blocker transaction from schema tooling.

**Hypothesis:** DDL or migration transaction holds a conflicting lock.

**Checks:** `pg_blocking_pids`, transaction age, migration timeline, lock modes, commit/rollback state, and owner authority.

**Mitigation:** DBA/Technical Lead assesses whether to let it finish, step-pause, or handle the blocker per runbook; never terminate migrations unilaterally.

**Verification:** Lock waits clear, write transactions succeed, schema/data consistency intact, and migration state clear.

### Scenario C — Deadlocks from Updating Two Wallets in Opposite Order

**Observation:** Two transfer code paths lock source/destination accounts in opposite orders; deadlock errors rise.

**Hypothesis:** Lock wait cycle across account IDs with victim rollbacks.

**Checks:** Deadlock logs, transaction IDs, code paths, lock ordering, and transfer idempotency.

**Mitigation:** Limit concurrency on the faulty path if authorized, standardize lock order per policy, and retry only if business-safe.

**Verification:** Deadlock delta drops, ledgers and transactions show zero duplicates, end-to-end transfers accurate.

### Scenario D — `idle in transaction` Holding Locks During Third-Party Call

**Observation:** A service opens a transaction, updates an order, then calls an external API; the network hangs while the transaction stays open holding locks.

**Hypothesis:** External network I/O inside a transaction extends lock duration, queuing waiters.

**Checks:** Transaction age, blocker state, app traces, rollback impact, and external side effects already triggered.

**Mitigation:** Depending on context, the owner safely completes/rolls back the transaction; long-term fix moves external I/O out of transactions or uses designed outboxes/sagas.

**Verification:** No prolonged lock waits, order/payment states reconciled, zero duplicate retries.

### Scenario E — Autoscaling Exhausts DB Server Sessions

**Observation:** Service scales from 8 to 24 pods, each with pool max 25; DB `max_connections` is assumed 400 while shared with other services. New connections fail.

**Hypothesis:** Theoretical connection ceiling rose from 200 to 600; DB lacks slots if pools open concurrently. Not yet proven all 600 are actually open.

**Checks:** Actual sessions by `application_name`, active/idle pools per pod, connection errors, proxy mode, reserved slots, and other services.

**Mitigation:** Coordinate pool/concurrency/autoscale caps or tested pooling mechanisms; avoid simply raising `max_connections` if DB memory is tight.

**Verification:** Connections establish reliably, acquire waits drop, DB CPU/RAM stable, and user journeys recover.

### Scenario F — Query Plan Regression After Rollout

**Observation:** A large-table report query normally taking 300 ms spikes to 20 seconds post-deploy; I/O rises and fingerprint total time climbs.

**Hypothesis:** Plan/data/statistics shift or parameter-shape change triggered large scans, contending with OLTP.

**Checks:** Fingerprints, before/after plans, data distribution, SQL version, and batch timing; rule out lock waits before blaming CPU/I/O.

**Mitigation:** Throttle heavy reports, roll back appropriately scoped code, or apply query/index fixes verified in a safe environment. Never run DML `EXPLAIN ANALYZE` blindly in production.

**Verification:** Runtimes and resources return within bounds, reports remain complete, and checkout no longer degrades from DB contention.

### Scenario G — Pools and Locks Normal, Yet Users Still Experience Slowness

**Observation:** `pg_stat_activity` shows few waiters, query times look normal, pool acquisition is healthy, yet API p99 remains very high in one region.

**Hypothesis:** Non-DB bottleneck: DNS, API gateway, network, app queues, serialization, downstream services, or missing telemetry coverage on failing cohorts.

**Checks:** End-to-end traces, edge/client metrics, request rates, regional synthetics, timestamps, and coverage.

**Mitigation:** Engage owners of the actual bottleneck; do not alter DB config just because users say "the database is slow."

**Verification:** Regional journeys and users recover, queues and downstream data are accurate.

## 13. Runbook Template and Evidence Logging

### 13.1. Illustrative Incident Record YAML

This sample teaches **investigation documentation**, not production configuration:

```yaml
incident_id: INC-DB-LATENCY-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: investigating
severity:
  current: "Per organization policy"
  provisional: true
  confidence: medium
impact:
  journey: checkout
  region: East
  eligible_attempts_window: "10:00-10:05 ICT"
  timeout_rate_percent: 18
  unique_users_affected: unknown
  data_correctness: "Reconciling payment transaction IDs"
observed:
  app_pool:
    active_at_limit: true
    acquire_wait_increased: true
    acquisition_timeout_seen: true
  database:
    active_query_cost: unknown
    lock_waits: "Checking"
    deadlock_delta: unknown
    connections_near_server_limit: unknown
    telemetry_freshness: "Checked within app scope"
hypotheses:
  - "Pool hold time rose due to lock-waiting transactions"
  - "Retry storm amplifying concurrency"
  - "DB connection budget insufficient post-autoscale"
tasks:
  - owner: app-oncall
    action: "Analyze acquire/hold time and retries"
    evidence: "APM span IDs and pool metrics"
  - owner: database-oncall
    action: "Inspect blockers, queries, DB sessions"
    evidence: "pg_stat_activity / stats snapshots"
  - owner: payment-owner
    action: "Reconcile timed-out transactions"
    evidence: "Transaction IDs from payment system"
decision:
  owner: incident-commander
  action: "Hold maxPoolSize unchanged until bottleneck identified"
  next_review: "Once app and DB evidence align for same window"
recovery_gates:
  - "End-to-end checkout meets threshold"
  - "Pool acquire wait and DB waits stabilized"
  - "No unresolved pending transactions"
  - "Backlogs, retries, and correctness reconciled"
```

Keep `unknown` until evidence arrives; never fill `false` or `0` when telemetry is missing. Real records need timezone-aware absolute timestamps and access-controlled evidence links.

### 13.2. Layered Diagnostic Pseudocode

```text
impact = verify_user_journey_and_business_outcomes()
timeline = correlate_app_db_gateway_evidence()

if app_pool_acquire_wait_is_high:
    inspect_borrowed_idle_pending_and_hold_time()
    check_total_connection_budget_across_instances()
    inspect_long_transactions_and_retries()

if db_wait_event_is_lock_or_blocking_pids_exist:
    map_waiters_to_root_blockers()
    assess_transaction_owner_and_side_effects()
    request_authorized_safe_mitigation()

if deadlock_errors_increase:
    reconstruct_lock_order_from_logs()
    review_idempotency_before_retry()
    assign_code_path_and_transaction_boundary_fix()

if db_execution_time_and_io_or_cpu_increase:
    identify_fingerprints_and_plan_changes()
    prioritize_safe_query_load_reduction()

if signals_do_not_explain_impact:
    inspect_network_gateway_app_queue_and_telemetry_coverage()

verify_mitigation_in_user_journey_and_data_correctness()
update_severity_roles_communications_and_next_review()
```

This pseudocode modifies no data. **Never auto-terminate sessions** based solely on high `transaction_age`, as legitimate work and side effects must be evaluated first.

## 14. Confirming Recovery and Avoiding Premature SEV Downgrades

### 14.1. Verification Gates

| Gate | Must Prove | Insufficient |
|---|---|---|
| **G1 — User journey** | Affected users/regions/tenants complete operations within quality thresholds | DB health check or one fast query |
| **G2 — Resource stability** | DB CPU/IO, pool waits, queues, and sessions stable over an adequate window | One clean `pg_stat_activity` snapshot |
| **G3 — Locks/deadlocks** | No severe blocking lock chains; deadlocks/errors do not rebound across sufficient observation | One deadlock victim rolled back |
| **G4 — Correctness** | Timed-out requests reconciled; no unmanaged lost/duplicate/corrupted transactions | API `200` or client retries stopped |
| **G5 — Residual work** | Deferred jobs/batches, queue backlogs, migration states, and leftover tasks have owners/dates | "Closed connections" or "restarted DB" |
| **G6 — Process/comms** | IC/data owners confirm status, unknowns, and notification milestones | Ticket auto-transitioned to `resolved` |

Where severity history matters, the IC may set `state=monitoring` upon recovery while **preserving peak severity**. If policy permits adjusting current severity, log supporting evidence. Never treat cutting `maxPoolSize` or rolling back code as full recovery while payments remain pending.

### 14.2. Re-Escalation Triggers

Pre-define triggers such as:

- Pool acquire waits and timeouts climb back as traffic recovers.
- Active/waiting DB sessions or lock chains spread to other tenants.
- Deadlock rates climb when retries or batches resume.
- Backlog/retention, business risks, or deadlines escalate.
- Query load returns upon cache expiry or report resumption.
- Duplicate charges, wrong amounts, or lost data emerge from timed-out requests.
- Telemetry loses freshness/coverage, preventing proof of safety.

When triggered, return to controlled investigation and reassess severity/priority per policy without waiting for a total outage.

## 15. Communicating Performance Incidents with Data Consequences

### 15.1. Non-Misleading Update Structure

Updates should include: **confirmed facts**, **user impact**, **cause categories under investigation**, **mitigations and verified effects**, **unknown data risks**, **accountable owners**, and **next checkpoint**.

Example:

> **10:24 ICT — East region checkout recovering from DB contention**
>
> **Confirmed:** Timeout rate on eligible checkout attempts dropped in the 10:18–10:23 window. App pool acquisition waits fell after controlled deferral of batch reporting.
>
> **Verifying:** Some earlier requests may have committed without returning responses; the payment owner is reconciling by transaction ID. Root cause of lock waits remains open.
>
> **Mitigation:** Secondary batches remain paused; on-call is monitoring lock waits and connection hold times; DB connection limits remain unchanged.
>
> **Status:** IC maintaining severity/state per policy until end-to-end checkout and correctness are verified.
>
> **Next update:** Following the reconciliation pass and next traffic-window observation.

Never say "data is safe" just because queries sped up; never say "a deadlock happened" just because lock waits occurred. When payments, sensitive data, or legal obligations apply, respective leads must approve messaging per rules.

### 15.2. Communication Between App Teams and DBAs

Avoid vague requests like "DB is slow, please kill something." A useful request reads:

> "INC-DB-EXAMPLE, 18% checkout timeouts in East since 10:00. Pool waits up, app holding connections long. Need DBA to identify blocker chains and transaction owners in the 10:05–10:10 window and advise lowest-risk option to clear lock waits. App on-call is throttling retries; payment owner reconciling transaction IDs. Do not terminate sessions before checking side effects and approvers."

Specify **goal, scope, evidence sources, decision owner, and safety conditions**, with a backup escalation path if an SME does not ACK.

## 16. Drills and Blameless Postmortems

### 16.1. Tabletop Exercises

**Drill A — Pool Full Yet DB Not Out of Connections.** Present metrics showing 16/16 borrowed, 70 pending, DB at only 40 active sessions, and long app hold times. The team must avoid hastily raising `max_connections` and trace connection release paths.

**Drill B — One Transaction Blocks 200 Requests.** Show `pg_blocking_pids`, a blocker `idle in transaction`, and a hung external HTTP call. Identify transaction owner, evaluate rollback/side effects, and choose authorized containment.

**Drill C — Deadlocks After Retries.** Cumulative deadlock counts jump while monetary requests retry. Distinguish deadlocks from lock timeouts, analyze lock ordering, and ensure idempotency.

**Drill D — Autoscaling Triggers Connection Storm.** Scaling 8 to 24 pods lifts the theoretical pool cap beyond DB capacity. Calculate connection budgets, throttle concurrency/rates, and check regional impact.

**Drill E — Slow Query from Plan Shift.** An indexed query shifts to a large scan after data growth; inspect fingerprints/plans and pick mitigations free of risky DDL.

**Drill F — Green Metrics Yet Unresolved Consequences.** Pools and locks normalize, yet 35 payments have unknown commit status. Keep the correctness workstream open, establish recovery gates, and message customers accurately.

### 16.2. Postmortem Questions

- Why wasn't the app recording **pool acquisition wait and connection hold time** alongside traces?
- Were **open transaction duration** or `idle in transaction` states monitored?
- Why could a batch/report compete unthrottled against OLTP resources?
- Were alerts tracking **blocker chains and deadlock deltas** rather than query duration alone?
- Did combined pool caps across pods, jobs, and proxies exceed the designed DB budget?
- Did retry storms amplify load and break idempotency promises?
- Did DBAs and app owners share aligned **timeout semantics** and commit points for critical transactions?
- Were queries canceled or services restarted without weighing side effects?
- Did `resolved` criteria require **reconciling timed-out transactions**, mitigation durability, and backlog checks?
- Did handoffs/comms clearly state **confirmed/suspected/unknown**, owners, and review times?

Action items need **owners, due dates, and acceptance criteria**: layered tracing, pool budgets and autoscale guardrails, lock-wait alerts, transaction boundaries, standardized lock ordering, workload isolation, retry/idempotency tests, SQL plan regression tests, business-journey dashboards, and drills.

## 17. Quick Investigation and Response Checklist

- [ ] Identified **user journey, affected cohorts, timestamps, and business deadlines**.
- [ ] Separated **pool waits, connect times, query execution/waits, app queuing, and client timeouts**.
- [ ] Checked telemetry freshness, sample counts, and unmeasured regions/tenants.
- [ ] Identified query fingerprints, plans/costs, and lock/I/O/CPU waits instead of guessing from `5xx`.
- [ ] Distinguished **normal lock waits, root blockers, deadlocks, and timeouts**.
- [ ] Used session evidence, `pg_blocking_pids`, logs, and transaction owners under proper authority.
- [ ] Did not infer a deadlock solely from **one waiting PID**.
- [ ] Inspected **pool active/idle/pending/hold time**, app release paths, and connection lifecycles.
- [ ] Calculated **total pool ceiling across instances, services, and proxies** against DB connection budgets.
- [ ] Checked **retry storms, worker concurrency, batches, and autoscaling**.
- [ ] Never raised pools, timeouts, or `max_connections` without knowing the true bottleneck.
- [ ] All query/transaction stops, schema changes, or batch pauses had **authority, trade-offs, verification, and rollback plans**.
- [ ] Preserved **transaction IDs, trace IDs, and log/metric snapshots** without exposing SQL or sensitive data.
- [ ] Checked whether **timed-out requests committed** and assessed duplicate risk before retrying.
- [ ] Assigned **IC, app on-call, DBA, data/business owners, and comms** as needed.
- [ ] Post-mitigation verified **user journeys, pool/DB stability, correctness, backlogs, and non-recurrence**.
- [ ] Updated severity/state per policy and **preserved peak severity history**.
- [ ] Communicated **confirmed facts, unknowns, actions, and next checkpoints**.
- [ ] Recorded owned improvement items from blameless postmortems and drills.

**Remember:** "Slow database" is a **symptom**, not a diagnosis. Trace the request from app to pool, connection, query, lock, and DB resources; distinguish lock waits from deadlocks; find the blocker before altering timeouts or pools; and declare recovery only when **users actually complete their work, data is right, and the system is stable**.
