# Database Out of Connections, Rising Locks, or Slow Queries

> **Chapter:** Troubleshooting  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — building and operating systems on Alibaba Cloud, from RAM, VPC, ECS, OSS, and databases through containers, serverless, event integration, monitoring, security, and cost.  
> **Topic:** Analyzing and recovering three common failure modes: **connection exhaustion**, **rising locks/deadlocks**, and **slow queries**. Primary focus is **ApsaraDB RDS for MySQL** with Java/Spring Boot/HikariCP; also covers key differences for **RDS for PostgreSQL**, **PolarDB for MySQL**, and checks when workloads run on ACK/ECS/SAE. All IDs, thresholds, and figures below are examples only.

When an ordering API returns HTTP 503, Spring Boot logs may show `SQLTransientConnectionException`, while RDS MySQL shows `Too many connections`, hundreds of sessions waiting on locks, and surges of slow SQL. Simply raising `max_connections` or restarting the database without investigating why sessions are held so long often makes the outage recur, sometimes worse than before.

Effective diagnosis follows the path **user → HTTP request → application threads/connection pool → network/DB endpoint → database sessions → transactions/locks/SQL → CPU/IO/storage**. Separate app symptoms from server state, collect timestamped evidence, and change configurations only when you know their impact. **Backup/restore, restarts, KILLing sessions, schema migrations, and index builds are never random trial-and-error measures in production.**

## 1. Objectives and Running Scenario

After this lesson, learners can:

1. Distinguish database server slot exhaustion, local connection pool exhaustion, DNS/VPC/TLS failures, failovers, and authentication errors.
2. Measure connection usage, active/idle/waiting sessions, pool pending counts, QPS/TPS, CPU/IOPS, transaction age, and lock waits.
3. Distinguish **row locks**, **metadata locks**, **lock wait timeouts**, and **deadlocks**; identify blocking transactions and blocked requests.
4. Inspect RDS Monitoring and Alerts, DAS Sessions/Lock Analysis/Slow Query Logs/Performance Insight/SQL Explorer, ARMS, and SLS.
5. Run read-only SQL diagnostics on MySQL/PostgreSQL, interpret `EXPLAIN` safely, and plan SQL/index optimizations.
6. Size connection pool budgets across replica counts and tune backpressure/retries rather than opening unbounded concurrent connections.
7. Select mitigations and root-cause fixes, then verify recovery via SLOs and business transactions.
8. Rehearse lock contention, slow SQL, and pool saturation in a **sandbox**, and verify the runbook.

**Scenario:** `orders-api` (Spring Boot) runs on ACK and connects to ApsaraDB RDS MySQL over a private VPC endpoint. During a flash campaign, HPA scales from 6 to 18 Pods; each Pod holds a pool of 20 connections. A background job opens a long transaction updating thousands of orders; incoming requests block waiting on locks. The app returns 503 because Hikari times out borrowing connections. RDS CPU is only 55%, yet connections and active sessions climb fast. Engineers must pinpoint the **primary bottleneck** before changing pool sizes or upgrading the instance.

## 2. Identifying Symptoms Before Intervening

| Symptom | Where It Occurs | First Hypothesis | Evidence to Gather |
| --- | --- | --- | --- |
| MySQL `ERROR 1040 (HY000): Too many connections` | Database server rejects connection | `max_connections` exhausted | Server limit, `Threads_connected`, sessions by host/user |
| MySQL `max_user_connections` exceeded | Database caps one account | Per-user quota hit | Account/quota settings, sessions by user |
| Hikari `Connection is not available, request timed out` | Pool inside one JVM | No free connection in local pool | Pool active, idle, pending, acquire time, transaction duration |
| `Communications link failure` / connect timeout | Driver/network | VPC/SG/DNS/TLS, DB failover, or packet loss | Endpoint, TCP/TLS, RDS events, app exceptions |
| MySQL `Lock wait timeout exceeded` (1205) | DB transaction waiting on lock | Blocker holds lock too long | Waiter/blocker, transaction age, SQL |
| MySQL `Deadlock found when trying to get lock` (1213) | InnoDB detects wait cycle | Transactions lock resources in conflicting orders | Deadlock graph, SQL pattern, and transaction logic |
| `Waiting for table metadata lock` | Metadata/DDL lock | DDL blocked by long-running open transaction | Processlist, MDL, recent migrations/DDL |
| Rising slow queries + high CPU/IOPS | Engine/storage | Full scans/joins/sorts/missing index or capacity limit | Slow SQL digest, `EXPLAIN`, rows examined, CPU, disk |
| Rising slow queries + normal CPU + waiting active sessions | Transaction locks | Lock contention | Lock waits, blocker age, and session list |
| HTTP p95 rises while SQL execution logs look normal | App/network/pool | Waiting to borrow connections or calling external services | ARMS trace breakdown, Hikari pending |
| PostgreSQL SQLSTATE `53300` | PostgreSQL out of connection slots | `max_connections`/reserved slots | `pg_stat_activity`, `max_connections` |
| PostgreSQL SQLSTATE `40P01` | PostgreSQL deadlock | Lock cycle | `pg_blocking_pids`, server logs |
| PostgreSQL SQLSTATE `55P03` | Lock unavailable | `NOWAIT` or `lock_timeout` | Session waits/DDL timeline |

**Two questions must stay separate:** "Does the database still have connection slots?" and "Can the application borrow a connection from its own pool?" One Pod can exhaust its local pool while RDS has 70% free slots; conversely, total max pools across all Pods can exceed the DB server limit.

### 2.1. Common Amplification Loop

~~~mermaid
flowchart TD
    A["Transaction holds locks too long"] --> B["Many UPDATE/SELECT FOR UPDATE wait"]
    B --> C["Connections held longer"]
    C --> D["Hikari active/pending rise"]
    D --> E["API timeouts and retries"]
    E --> F["Higher request load / Pods / threads"]
    F --> B
    C --> G["Total RDS sessions climb"]
    G --> H["May hit max_connections"]
    H --> I["New connections rejected"]
~~~

When **lock contention** is the root cause, opening more connections merely lengthens the wait queue. When **slow table scans** drag down queries, the same pile-up happens without deadlocks. **Unbounded retries** routinely amplify the outage.

## 3. First-15-Minutes Response Runbook

1. **Scope impact:** How many APIs/services are failing? Writer only or reader too? Are orders/payments failing or data corrupting? Open an incident at the right severity.
2. **Record context:** UTC timestamp, RDS instance/cluster ID, engine/version/region, account, VPC, active endpoint, app release, Pod/instance count, change tickets.
3. **Check RDS health:** Instance status, maintenance/failover events, storage exhaustion, alarms, network/security changes. Check dashboards before opening heavy SQL diagnostic sessions on a saturated DB.
4. **Capture aligned metrics:** Connections, running sessions, slow queries, lock waits, deadlocks, CPU, memory, IOPS, QPS/TPS, replica lag; Hikari active/idle/pending and HTTP p95/5xx.
5. **Classify error:** Separate server 1040, pool timeout, lock timeout 1205, deadlock 1213, JDBC connect timeout, and auth 1045 from app logs (or SQLSTATE on PostgreSQL).
6. **Read authorized SQL evidence:** Processlist/transaction age/lock graph/slow SQL digests; when DB is overloaded, favor existing DAS/console views.
7. **Correlate timeline:** New deploys, HPA scale-outs, batch/ETL runs, Flyway/Liquibase DDL, new indexes, RDS parameter changes, DB proxy/failovers, SG edits.
8. **Stabilize load:** Pause or defer non-critical batches; cap retries and concurrency, reduce concurrent writers. Changes require owner/approval.
9. **Act on blockers only with proof:** `KILL QUERY`, `KILL CONNECTION`, `pg_cancel_backend`, or `pg_terminate_backend` can trigger rollbacks, transaction errors, or side effects; never blindly kill whichever `TIME` looks longest.
10. **Verify recovery:** Pool pending drops, lock waits/slow SQL decline, valid transactions rise, 5xx/p95 return to SLO, no retry storms or data errors.

| Combined Signals | What to Suspect |
| --- | --- |
| `Threads_connected` near max, many `Sleep`, low CPU | Oversized pools, unclosed/idle sessions, autoscaling |
| Connected near max, high active, heavy lock waits | Long lock-holding transactions pinning connections |
| Moderate connected, high CPU/IOPS, huge `rows_examined` | SQL/index/capacity bottleneck |
| Connected/CPU normal, one Pod has huge pending | Local pool saturation or connection leak |
| Error burst aligned with failover | DNS/connection lifecycle/reconnect storm |
| Slow logs look clean, HTTP still slow | Pool acquisition, network, external API calls, or sampling/threshold |

Never infer cause from one metric: `Sleep` is normal for idle pooled connections; low CPU also **never rules out** lock contention.

## 4. Alibaba Cloud Observability Map

~~~mermaid
flowchart LR
    U["Client / ALB"] --> A["ACK/ECS/SAE: orders-api"]
    A --> P["HikariCP: active/idle/pending"]
    P --> N["DNS, TLS, VPC, SG, route"]
    N --> E["Private RDS endpoint / DB Proxy"]
    E --> DB["RDS writer / replica"]
    DB --> X["Sessions, transactions, locks, indexes"]
    A --> S["ARMS traces + SLS logs"]
    DB --> D["RDS Monitoring + DAS"]
    D --> S
~~~

| Service/Tool | What to Inspect | Notes |
| --- | --- | --- |
| **RDS Monitoring and Alerts** | Connections, CPU, memory, IOPS, storage, QPS/TPS, replica metrics | Metric names vary by engine/edition and sampling |
| **Database Autonomy Service (DAS)** | Sessions, Slow Query Logs, Lock Analysis, Performance Insight | Feature availability varies by region/edition |
| **SQL Explorer and Audit** | SQL audit, account/client source, and query stats | Requires DAS Enterprise Edition, permissions, and cost budget |
| **PolarDB Quick Diagnostics** | Per-node sessions, locks/deadlocks, SQL performance | Distinguish writer vs read-only nodes and cluster endpoints |
| **CloudMonitor** | RDS/compute/network alarms | Lacks full internal SQL transaction graphs |
| **ARMS** | Distributed traces, JDBC timing, external calls | Depends on instrumentation and sampling |
| **SLS** | App/database logs when integrated | Avoid logging raw SQL literals with PII/passwords |
| **ActionTrail/CI-CD** | Change history, scale/deploy events, IAM, networking | Does not inspect internal DB transactions |

Per official docs updated 2026, **DAS Lock Analysis** supports MySQL/PolarDB MySQL on eligible plans and regions; **DAS Performance Insight New** requires matching engine, memory, and `performance_schema`; **SQL Explorer and Audit** for RDS MySQL requires DAS Enterprise in supported regions. Never assume every menu exists in Basic Edition or every region.

## 5. MySQL: Checking Connection Limits, Sessions, and Pressure

### 5.1. Two Limits Never to Confuse

- `max_connections`: global server limit; exceeding it throws `ERROR 1040`.
- `max_user_connections` or per-account quotas: one DB user can be rejected while the instance still has global slots.

August 2026 RDS MySQL docs note both parameters are tunable via console/API on applicable instances; **raising connection limits consumes extra memory** and will not fix slow transactions or SQL.

~~~sql
-- Read-only. Run from an authorized connection.
SELECT
    @@GLOBAL.max_connections AS max_connections,
    @@GLOBAL.max_user_connections AS default_max_user_connections;

SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL STATUS LIKE 'Connections';
SHOW GLOBAL STATUS LIKE 'Aborted_connects';
~~~

How to read:

- `Threads_connected` = currently open sessions, including `Sleep` sessions.
- `Threads_running` = threads actively executing/waiting internally, distinct from successful TPS.
- `Connections` = cumulative counter of connection attempts, **not** concurrent connections.
- `Aborted_connects` helps track failed connection attempts; pair with logs/metrics to pinpoint causes.
- Actual per-user limits may override the global default; check account settings with the DBA.

### 5.2. Summarizing Sessions

~~~sql
-- SHOW PROCESSLIST may display SQL text; restrict sharing raw output.
SHOW FULL PROCESSLIST;

-- Group by database account, host, and command state.
SELECT
    USER AS db_user,
    HOST AS client_host,
    COMMAND,
    COUNT(*) AS session_count,
    MAX(TIME) AS max_seconds_in_current_state
FROM information_schema.PROCESSLIST
GROUP BY USER, HOST, COMMAND
ORDER BY session_count DESC
LIMIT 30;
~~~

Viewing other users' sessions requires appropriate privileges. Behind a DB proxy, `PROCESSLIST` IP/ports reflect the proxy rather than individual Pods. `TIME` measures seconds in the current command state, **not** always transaction age. Correlate logs/traces with app releases and DB accounts to trace the origin.

### 5.3. When the Server Is Out of Connections and Rejects Logins

- Use **RDS console/DAS Sessions/monitoring** first to confirm 1040 and scope.
- Check recent HPA/ACK scale-outs, batch jobs, failover/reconnect storms, or deploys.
- Curb **unbounded retries**, slow new connection creation, pause low-priority batches, or cap request concurrency.
- Using session management tools, terminate only **verified, approved sessions**; a `Sleep` session may still hold an open transaction and locks.
- Consider upgrading instance specs or `max_connections` only after confirming memory/slot headroom and fixing whatever holds connections open.
- Re-verify DB connections, pool pending counts, transaction success, and p95/5xx.

**Never restart the database or `KILL` all connections as a first step.** Broad resets can trigger failover, massive rollbacks, or reconnect storms.

## 6. Spring Boot/HikariCP: Sizing Pool Budgets Across Pods

One `HikariDataSource` lives in **each JVM/Pod**. With 18 Pods and max pool 20 each, the API's upper bound is **360 connections**; add 4 batch workers × 10 = **40**, reaching **400 max** before DBA, monitoring, or other services. Setting `max_connections=300` on RDS is already a configuration hazard—do not wait until hitting 400 to investigate.

~~~text
possible_connections =
    sum(each_service_replicas * each_service_pool_max)
  + batch_worker_pools
  + admin_monitoring_and_other_clients
~~~

This is an **upper bound**, not steady-state usage. Still, during HPA scale-out or failover reconnects, upper bounds serve as critical guardrails.

| Symptom | DB Server | Pod Pool | Meaning |
| --- | --- | --- | --- |
| `Threads_connected` near `max_connections` | Nearly out of slots | Many Pods opening connections | Total budget or server capacity |
| DB connections only ~40% of max | Slots available | Active=max, pending rising | **Local pool** bottleneck |
| Moderate DB connections | High lock waits | Active=max | Sessions pinned waiting on locks |
| Low DB connections | Unreachable over TCP/TLS | Pending/connect errors | Network/proxy/failover |

### 6.1. Example Configuration

~~~yaml
spring:
  datasource:
    url: jdbc:mysql://db-private.example.invalid:3306/orders
    username: DB_USERNAME_FROM_SECRET
    password: DB_PASSWORD_FROM_SECRET
    hikari:
      pool-name: orders-primary
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 10000
      validation-timeout: 3000
      idle-timeout: 600000
      max-lifetime: 1800000
      keepalive-time: 120000
  jpa:
    open-in-view: false
~~~

Hikari timeouts/lifetimes in the sample YAML are in **milliseconds**; `example.invalid` and secret placeholders must be replaced via approved secret injection/KMS. Never commit passwords to Git.

- Size `maximum-pool-size` for useful concurrency and RDS CPU/IOPS, never to mask slow queries.
- Account for HPA replicas in `minimum-idle`; 30 Pods × min-idle 10 maintains 300 idle connections.
- `connection-timeout` bounds **waiting to borrow from the pool**, not SQL execution duration.
- `max-lifetime` should stay shorter than DB/proxy/network connection lifetimes, without being so short it churns connections nonstop.
- `keepalive-time` refreshes idle connections per Hikari rules; it cannot fix broken routes/SGs.
- `spring.jpa.open-in-view=false` prevents holding persistence contexts across the web layer; audit lazy loading and transaction boundaries.
- Enable `leak-detection-threshold` only temporarily for debugging; a long-borrow warning **does not automatically prove a code leak**.

### 6.2. Why Are Connections Held Too Long?

- Unclosed JDBC `Connection`, `Statement`, or `ResultSet` objects lacking `try-with-resources`.
- `@Transactional` wrapping slow HTTP/S3/OSS/SMTP calls or heavy file processing.
- Streaming cursors or lazy loading holding connections open during JSON serialization.
- Oversized batch transactions holding locks until commit.
- Instantiating a new `DataSource` per request outside managed pool lifecycles.
- Long network read timeouts/retries inside an active transaction.
- Spring self-invocation bypassing `@Transactional` proxies, causing unexpected commit/rollback scopes.

Implementation rule: perform external I/O outside database transactions whenever business semantics permit; when consistency between DB state and events is mandatory, use **transactional outbox/idempotency** rather than holding DB transactions across external API calls. With raw JDBC, scope resources strictly and measure transaction durations.

## 7. MySQL: Rising Locks, Lock Wait Timeouts, and Deadlocks

### 7.1. Four Distinct Phenomena

| Phenomenon | Explanation | Symptom | Priority Remediation |
| --- | --- | --- | --- |
| **Row lock wait** | Transaction A holds lock; B waits on same row/index range | Active sessions waiting, `Lock wait timeout` | Find blocker, shorten transaction, fix index/SQL |
| **Metadata lock (MDL)** | DDL needs metadata lock blocked by open transaction/SQL | `Waiting for table metadata lock`, piling traffic | Inspect DDL and open transactions, schedule migrations |
| **Deadlock** | Transaction A waits on B and B waits on A; unresolvable cycle | InnoDB picks a victim, error 1213 | Standardize lock ordering, *bounded* transaction retries |
| **Long-running transaction** | Uncommitted/unrolled-back transaction even if session shows `Sleep` | Row versions/locks held long, many waiters | Inspect transaction age, fix code/job, locate owner |

**Waiting on a lock is not a deadlock.** In a normal lock wait, waiting transactions proceed once the blocker commits. A deadlock is a circular wait where the engine aborts one transaction to break the cycle. Nor does a **rising deadlock count** equal a crashed DB: verify application retry semantics and frequency.

### 7.2. Why Indexes Affect Lock Contention

An `UPDATE orders SET status='PAID' WHERE external_ref=?` lacking a suitable index can scan many rows, stretching execution time and lock scope per the execution plan and isolation level. Bulk updates in a single transaction hold locks until commit, stalling short concurrent requests.

Root-cause measures to evaluate:

- Add selective indexes matching query predicates/joins/sorts **after measuring plan, traffic, and write overhead**.
- Chunk large DML batches into smaller bounded, checkpointed transactions.
- Always update records in a **consistent order** when multiple transactions touch overlapping rows/tables (eliminating a common deadlock class).
- Keep transactions as short as possible; keep remote API calls out of transactions wherever feasible.
- Choose isolation/locking patterns fitting business semantics; never weaken isolation recklessly just to "stop locking."
- Use **optimistic concurrency/versioning** or serialized queues for hot-contention rows.
- Audit DDL schedules: `ALTER TABLE`/migrations waiting on MDL can queue all subsequent queries.

### 7.3. Read-Only SQL to Find Active Transactions and Lock Waits

Applies to compatible MySQL versions with `information_schema.innodb_trx`, subject to RDS privileges and version:

~~~sql
-- Snapshot of open transactions: TRX_QUERY may be NULL on idle sessions.
SELECT
    trx_id,
    trx_mysql_thread_id AS connection_id,
    trx_state,
    trx_started,
    trx_wait_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
    trx_rows_locked
FROM information_schema.innodb_trx
ORDER BY trx_started
LIMIT 30;
~~~

On **MySQL 8.0**, inspect blocking relationships via `performance_schema.data_lock_waits` when `performance_schema` and instruments are enabled:

~~~sql
SELECT
    waiters.PROCESSLIST_ID AS waiting_connection,
    blockers.PROCESSLIST_ID AS blocking_connection,
    w.REQUESTING_THREAD_ID AS waiting_thread,
    w.BLOCKING_THREAD_ID AS blocking_thread
FROM performance_schema.data_lock_waits AS w
LEFT JOIN performance_schema.threads AS waiters
       ON waiters.THREAD_ID = w.REQUESTING_THREAD_ID
LEFT JOIN performance_schema.threads AS blockers
       ON blockers.THREAD_ID = w.BLOCKING_THREAD_ID
LIMIT 50;
~~~

If the **MySQL sys schema** is available with permissions, `sys.innodb_lock_waits` is often more convenient:

~~~sql
-- Verify column/view names and access against exact version/permissions.
SELECT
    wait_age,
    waiting_pid,
    blocking_pid,
    locked_table,
    waiting_query,
    blocking_query
FROM sys.innodb_lock_waits
ORDER BY wait_age DESC
LIMIT 20;
~~~

**Do not run this exact syntax on MySQL 5.7.** Older versions used `information_schema.innodb_lock_waits`, `innodb_locks`, and `innodb_trx`, with different joins and permissions than MySQL 8.0. DAS Lock Analysis provides a clearer visual graph where supported by edition/region.

**Data reading caveats:**

- A blocker can sit in **`Sleep`** while holding an uncommitted transaction; never filter solely on `COMMAND='Query'`.
- A thread waiting on a **metadata lock** (DDL) will not appear in InnoDB row-lock views; inspect `performance_schema.metadata_locks`, DAS, and DDL timelines.
- `trx_query`/`blocking_query` may be NULL, truncated, or contain sensitive literals; redact logs.
- Snapshot queries show a **point in time**, and lock graphs shift rapidly; sample safely alongside metrics.

### 7.4. Capturing Deadlock Evidence

~~~sql
-- Output can be large and contain SQL/data literals.
-- Requires appropriate privileges; read-only.
SHOW ENGINE INNODB STATUS;
~~~

Under `LATEST DETECTED DEADLOCK`, inspect transaction IDs, SQL statements, lock modes, indexes/tables, and which transaction was rolled back. DAS **Recent Deadlock Analysis** inspects the **most recent deadlock**, not complete history. Historical trends/details usually require enabling appropriate logging/editions.

When an app hits MySQL error **1213**, the victim transaction was **rolled back** and must **safely retry the entire logical transaction**, not merely re-run one `UPDATE` on a broken transaction. Enforce **bounded retries, backoff+jitter**, idempotency keys for orders/payments, and diagnostic logging.

Retry boundary example:

~~~text
Client calls createOrder(orderKey=K)
  -> Application begins transaction
  -> Conflicting UPDATE / INSERT
  -> MySQL deadlock (1213), transaction rolls back
  -> App runs bounded retry with identical orderKey=K
  -> Unique constraint/idempotency ensures single order creation
~~~

**Never retry infinitely**, and never lump every SQL error into retry logic: syntax errors, permission denials, invalid schemas, and constraint violations must fail loudly instead of generating useless load.

### 7.5. Rules Before Terminating a Blocker

When `blocking_connection` is suspected, confirm:

1. When did the transaction start, what locks does it hold, and which request/job owns it?
2. What written data will roll back if terminated, and how long will rollback take?
3. Will a batch scheduler or retry immediately re-run and grab the same lock?
4. Can you defer a **waiting DDL** instead of aborting a live business transaction?
5. Have the DBA/on-call and business owner approved the disruption?
6. Are backups, audit logs, and post-action alerts ready?

MySQL's `KILL QUERY <id>` and `KILL CONNECTION <id>` have **different effects**; depending on state, killing the active statement may not close the transaction or release all locks. Never put unverified automated kill commands into playbooks.

## 8. RDS PostgreSQL: Different Semantics for Sessions, Locks, and Slow Queries

**Never run MySQL's `INNODB_TRX` queries on PostgreSQL.** PostgreSQL has its own SQLSTATEs, system catalogs, and observability views.

### 8.1. Checking Connection Limits and Sessions

~~~sql
-- PostgreSQL; read-only.
SHOW max_connections;

SELECT
    state,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY sessions DESC;

SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    now() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST
LIMIT 30;
~~~

In PostgreSQL, `max_connections` is not 100% open to ordinary roles: **reserved/superuser slots** are carved out by version and configuration. `too many clients already` (SQLSTATE 53300) can happen **before** per-database session counts hit the global max. `pg_stat_activity` spans all databases in the instance; filtering `current_database()` scopes to one DB.

Crucially, **`idle in transaction`** differs from `idle`. `idle in transaction` holds snapshots/locks while running no SQL, causing table bloat and blocking DDL. Check settings like `idle_in_transaction_session_timeout` against org policy and app impact rather than tweaking production casually.

### 8.2. Finding Blockers with `pg_blocking_pids`

~~~sql
-- PostgreSQL, read-only. Inspect query text only with proper authorization.
SELECT
    a.pid,
    a.usename,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 180) AS query_sample
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
ORDER BY a.xact_start NULLS LAST
LIMIT 30;
~~~

Notes:

- `pg_blocking_pids` returns blocking process IDs; cross-check `pg_locks`, session owners, and SQL text.
- `wait_event_type='Lock'` is one signal; processes can also wait on I/O or other events—check `wait_event`.
- `query_sample` may expose live data; never post verbatim to unsecured channels.
- On SQLSTATE `40P01` (deadlock), PostgreSQL aborts one transaction and the app must retry per business contract.
- SQLSTATE `55P03` indicates `NOWAIT`/`lock_timeout` failed to acquire a lock—**not necessarily a deadlock**.

### 8.3. DDL Lock Queue Cascade

Suppose a session holds a read/write transaction on `orders`, and a migration runs `ALTER TABLE orders ...` needing an exclusive lock. Incoming queries pile up **behind the waiting DDL** even though those queries previously ran concurrently without issue.

2026 RDS PostgreSQL docs describe this cascade and recommend short `lock_timeout` settings on DDL with bounded retries inside maintenance windows. A **sandbox sample**:

~~~sql
-- Practice only on sandbox tables; never run this DDL in production.
BEGIN;
SET LOCAL lock_timeout = '500ms';
ALTER TABLE lab_orders ADD COLUMN note TEXT;
COMMIT;
~~~

`SET LOCAL` scopes to the current transaction. If the lock is not acquired within 500 ms, PostgreSQL aborts the DDL statement so it does not stall a massive queue; roll back the failed transaction before retrying. Measure thresholds against real workloads rather than blindly applying 500 ms everywhere.

**Never automatically run `pg_terminate_backend` on autovacuum or active users** without understanding consequences. Approved `pg_cancel_backend` calls can cancel queries, yet canceling queries/connections never replaces fixing transaction or DDL design.

### 8.4. PostgreSQL Statement Statistics

If `pg_stat_statements` is enabled and the account has access:

~~~sql
-- Available only when the extension/feature is enabled.
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    left(query, 180) AS normalized_sql
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Column names vary by PostgreSQL version; older releases use `total_time` instead of `total_exec_time`. If unavailable, rely on RDS Logs/Slow Query Logs, engine metrics, `pg_stat_activity`, and DAS features. Never enable extensions or full SQL logging in production without evaluating overhead and security.

## 9. Slow SQL: Finding What Actually Drives Load

### 9.1. RDS MySQL Slow Logs Are Not the Full Picture

On RDS MySQL, statements exceeding `long_query_time` appear in **Slow Query Logs** in RDS/DAS. 2026 RDS MySQL docs note the default threshold is often **1 second**, with `log_queries_not_using_indexes` configurable.

- `SQL template/digest` groups identical query shapes ignoring literals to pinpoint heavy workloads.
- `Execution count`: a 20 ms query called 200,000 times generates more total load than a single 5-second query.
- `Total execution time`: aggregate CPU/wait time across calls, useful for prioritizing fixes.
- `Rows examined / rows sent`: huge ratios suggest inefficient scans or filtering.
- `Lock wait time`: separate lock waiting from scan/CPU time; not every slow query needs a new index.
- `Top clients/users`: trace which app release or batch generates the SQL.
- `Timestamps`: session/DB/system timezones and start/end reporting can differ across engine versions.

**Limitations:** slow logs filter by thresholds, can lag, truncate long SQL, or drop events under extreme load. DAS SQL Explorer and Audit gives richer visibility on supported editions; never conclude "no slow SQL in slow logs" proves every query is fast.

### 9.2. Aligning Units and Timing

A query averaging `900 ms` executed 100 times per request consumes massive DB wall time while every single query stays below `long_query_time=1s`. Conversely, a query stalled 10 seconds behind an MDL will not speed up from an index.

RDS MySQL docs note slow logs may report **seconds** while full SQL statistics report **milliseconds**. Never compare charts with mismatched units side by side.

### 9.3. Using `EXPLAIN` Properly

On a test DB or authorized/throttled production, prefer non-executing `EXPLAIN` to inspect estimated plans:

~~~sql
-- Inspect estimated plan without running the SELECT as heavy workload.
EXPLAIN
SELECT id, status, created_at
FROM orders
WHERE user_id = 42
ORDER BY created_at DESC
LIMIT 20;
~~~

Inspect `type`, `possible_keys`, `key`, `rows`, `Extra` (e.g., `Using filesort` or `Using temporary`), or JSON plans. For this query, consider a composite index like `(user_id, created_at)` **after evaluating selectivity, cardinality, write overhead, and index size**.

- `EXPLAIN ANALYZE` (MySQL 8.0, PostgreSQL) **actually executes** the query; it consumes time/resources, acquires locks, and triggers DML side effects. Never run it on destructive production DML just to "peek at the plan."
- Plans shift with bind values, table statistics, data volume, optimizer versions, and caches; compare good vs bad periods.
- Every new index increases write overhead, disk usage, and DDL locking; review before adding.
- `ANALYZE TABLE`/`ANALYZE` affects statistics and load; schedule carefully rather than treating it as a cure-all.
- Never run `OPTIMIZE TABLE`, index rebuilds, or large `ALTER TABLE` commands mid-outage without knowing lock/IO impact.

### 9.4. MySQL Performance Schema Digests (If Enabled)

~~~sql
-- Cumulative counters since instrumentation started or last reset.
SELECT
    DIGEST_TEXT,
    COUNT_STAR AS calls,
    ROUND(SUM_TIMER_WAIT / 1000000000000, 2) AS total_seconds,
    ROUND(AVG_TIMER_WAIT / 1000000000, 2) AS avg_milliseconds,
    SUM_ROWS_EXAMINED,
    SUM_ROWS_SENT
FROM performance_schema.events_statements_summary_by_digest
WHERE SCHEMA_NAME = 'orders'
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
~~~

Performance Schema timers are normally in **picoseconds**; divide by $10^{12}$ for seconds and $10^9$ for milliseconds. Data exists only when instrumentation is enabled and permitted; tables may cap/reset/truncate rows rather than keeping infinite history. If Performance Schema is unavailable, rely on DAS/slow logs and existing metrics.

### 9.5. Classify Slow SQL Before Fixing

| Symptom | Evidence | Remediation Direction |
| --- | --- | --- |
| Scans many rows, returns few | `rows_examined >> rows_sent`, full scan | Indexes/predicates/query rewrites, partitioning where appropriate |
| Many tiny executions | High calls, high total time | Batching/N+1 fixes, semantically safe caching, fewer round trips |
| Heavy sort/temp disk | `Using filesort`/temp tables, high IOPS | Composite indexes, keyset pagination, memory/plan tuning |
| High lock wait time | Blocking graph, low/moderate CPU | Shorten transactions/DDL, consistent lock order |
| DB CPU/IOPS near limit | High RDS resource metrics | Cut scans/requests, scale specs if justified |
| DB execution fast yet app p95 high | Pool pending/network spans | Hikari/pool/network/external dependencies |
| Slow only after deploy | Different SQL digest/plan, data growth | Regression review, revert query/plan per change |
| Read replica lag | High lag/overloaded reader | Workload routing, lag-aware reads, writer consistency |

When a query stalls on locks, **find the blocker first** instead of blindly adding indexes. When individual queries are fast yet one request runs 100 of them, **cutting round trips** beats upsizing the database.

## 10. Breaking Down Latency: Pool, Network, or SQL?

An HTTP request can stall on **borrowing a connection**, **TCP/TLS handshakes**, **network round trips**, **locks**, **SQL execution**, or **reading result sets**. Measure each segment separately.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Spring Boot
    participant P as Hikari pool
    participant N as VPC/TLS/DB proxy
    participant D as RDS
    C->>A: POST /orders
    A->>P: Borrow connection
    Note over P: Pool acquisition wait
    P-->>A: Connection available
    A->>N: JDBC execute
    N->>D: SQL
    Note over D: Lock wait, plan, CPU/IO
    D-->>A: Result
    A->>P: Commit/rollback + return connection
    A-->>C: Response
~~~

| Timeout | Layer | Key Note |
| --- | --- | --- |
| Hikari `connectionTimeout` | JVM pool | Time spent waiting to **borrow** a connection, not SQL execution |
| Driver `connectTimeout` | TCP/JDBC | Time to establish TCP connection |
| Driver `socketTimeout` | Network read | Fires if DB/network stalls mid-response |
| Statement/query timeout | SQL client/DB | Time spent running the statement |
| MySQL `innodb_lock_wait_timeout` | InnoDB row locks | Distinct from metadata `lock_wait_timeout` |
| PostgreSQL `lock_timeout` | PostgreSQL lock acquire | Distinct from `statement_timeout` |
| PostgreSQL `idle_in_transaction_session_timeout` | PostgreSQL idle transaction | Terminates sessions holding open transactions too long |
| ALB/HTTP/client timeout | End-to-end request | Client may drop while DB keeps running |

Align timeouts with **SLOs and retry budgets**. Shrinking timeouts without backoff/idempotency multiplies wasted work; raising timeouts to hide locks holds connections until the pool dries up.

### 10.1. When Errors Come from Endpoint/VPC/Failover Instead of SQL

- Check RDS events, primary/replica switchovers, maintenance, and network/SG/whitelist changes.
- Confirm the app uses the exact **private VPC endpoint** in a routed region/VPC; never open public DB access as a quick fix without security review.
- Check JVM/container DNS caching, TLS truststores, certificates, and credential rotations.
- Behind a DB proxy, separate front-end client sessions from backend sessions; pooling alters session semantics.
- Verify post-failover retry/backoff so all Pods do not reconnect simultaneously.
- Successful TCP connect does not prove SQL/auth works; run a simple low-privilege read test from an equivalent network position.

## 11. PolarDB, Database Proxies, and Engine Boundaries

| Platform | Distinguishing Features |
| --- | --- |
| **ApsaraDB RDS MySQL** | `max_connections`, processlist, InnoDB locks, RDS/DAS metrics by edition |
| **PolarDB for MySQL** | Cluster endpoints, writer and read-only nodes, proxy/pooling, Quick Diagnostics |
| **RDS PostgreSQL** | `pg_stat_activity`, `pg_blocking_pids`, SQLSTATEs, autovacuum, and PostgreSQL lock modes |
| **Self-managed MySQL on ECS** | Direct OS/`mysqld` logs, filesystem, binlogs, tuning different from managed RDS |
| **Database proxy** | Session mapping/pooling affects client IP visibility and prepared statements |

Per August 2026 PolarDB docs, Quick Diagnostics surfaces sessions by user/source/database, transaction duration, query state, and session controls. Proxies using **transaction-level pooling** can pin backend connections when using temp tables, user variables, or session-level prepared statements; never toggle session pooling blindly as a "slow SQL fix."

**Checks to verify:** DAS Lock Analysis/Performance Insight requires matching region/engine/edition/`performance_schema`; MySQL 8's `performance_schema.data_lock_waits` does not exist identically in MySQL 5.7; PostgreSQL does not use InnoDB. Always match SQL diagnostics to the exact engine and version.

## 12. Load-Shedding Measures by Risk Level

| Measure | When Appropriate | Risk to Manage |
| --- | --- | --- |
| Isolate & gather evidence | Always | Avoid heavy diagnostic SQL on already saturated RDS |
| Defer non-critical batches | One job holds locks/saturates I/O | Needs checkpoint/resume to prevent lost work |
| Cap API concurrency/retries | Retry storms, pool saturation | Lowers peak throughput; protect critical paths |
| Adjust pool budget/HPA | Sum of replica max pools exceeds DB budget | Too-small pools spike borrow waits |
| Shorten transactions, shrink batches | Long row locks, blocking DDL | Preserve transaction boundaries and idempotency |
| Tune SQL/indexes | High rows scanned, heavy slow digests | DDL locking, write overhead, cost |
| DAS SQL throttling (if supported) | One SQL digest saturates instance | Can slow/reject business traffic |
| Terminate **specific session** | Verified blocker with approval | Rollbacks, retry storms, lost batch progress |
| Scale RDS / tune `max_connections` | Proven genuine capacity shortfall | Memory, cost, config/failover impact |
| Manual restart/failover | Last resort in severe incidents | Full service disruption; leaves code bugs unfixed |

MySQL `KILL QUERY`/`KILL CONNECTION` or PostgreSQL `pg_cancel_backend`/`pg_terminate_backend` must follow the **DBA runbook** with impact assessment and approval. Stopping one statement does not always release locks if the transaction stays open, and large rollbacks take time.

### 12.1. Three Typical Scenarios

**Scenario A — Server connections near full, many idle sessions.** Check total pool budget (replicas × max), HPA events, and `Sleep` sessions. Test lowering `minimum-idle`/max pool or batch concurrency while preserving DBA headroom. If queries/locks remain slow, fix the root cause rather than merely shrinking pools.

**Scenario B — One batch transaction blocks 100 requests.** Record blocker/transaction age, confirm owner and touched rows. Pause new batches and decide commit/rollback/terminate with the owner. Once stable, chunk transactions, add selective indexes, and enforce lock ordering.

**Scenario C — High CPU/IOPS, SQL scanning many rows.** Capture SQL digests/plans and baselines, test rewrites/indexes in staging with production-like data shapes, weigh read/write trade-offs, roll out under maintenance rules, and re-measure business SLIs. Scale RDS only if load remains saturated post-tuning.

## 13. Dashboards and Proactive Alerting

| Layer | Metrics / Alerts | Reason |
| --- | --- | --- |
| HTTP/business | 5xx, p95/p99, order success, payment flow, queue lag | Measure customer impact |
| HikariCP | Active, idle, pending, borrow latency, timeout count | Spot which Pod exhausted its pool |
| DB connections | `Threads_connected`/active/max by user/host, errors | Separate server saturation from local pools |
| Locks | Waiters/blockers, transaction age, deadlocks, MDL waits | Catch lock chains early |
| SQL | Slow log counts, SQL digest total time, rows examined | Rank load-driving queries |
| DB resources | CPU, memory, IOPS/storage, TPS/QPS, replication lag | Spot capacity caps or lagging read replicas |
| Network/changes | TCP resets, failovers, route/SG, HPA/release markers | Correlate timing with changes |

Illustrative **starting thresholds** to calibrate against baselines:

- Connection utilization sustained at **70–80%** and climbing, paired with pending/5xx or shrinking headroom.
- Sustained Hikari pending counts and rising borrow p95—avoid alerting on a single transient `active=max`.
- Transaction age exceeding business bounds (e.g., >30s) or steadily climbing waiter counts.
- Deadlock rate spiking above baseline post-release.
- Slow SQL total time or `rows_examined` climbing at constant QPS.
- CPU/IOPS hitting ceilings alongside degraded p95—do not auto-page on high CPU while SLOs pass.
- Synchronized JDBC/TLS/connect errors right after failover or secret rotation.

No **single universal threshold** fits every RDS instance; account for traffic, engine, connection caps, peak vs off-peak windows, and telemetry lag. Protect query text/literals in SQL Explorer, processlists, traces, and logs via redaction and RBAC.

## 14. Sample Incident: Pool Exhausted by Lock-Holding Transaction

### 14.1. Simulated Timeline

| Time (UTC+7) | Observation | Interpretation |
| --- | --- | --- |
| 10:00 | New deploy, HPA scales 6 → 18 Pods | Connection upper bound rises |
| 10:03 | Batch `settlement-reconcile` opens long UPDATE transaction | Potential row locks |
| 10:05 | RDS 270/300 connections; CPU 55% | Not obvious CPU saturation |
| 10:06 | Multiple lock waits >15 seconds | Wait graph forming |
| 10:07 | Hikari active=max, pending climbing | Connections pinned waiting |
| 10:08 | HTTP 5xx 8%, order p95 8 seconds | Severe business impact |
| 10:10 | DBA verifies blocker and pauses batch per procedure | Assess commit/rollback |
| 10:15 | Waits/pending drop, order API recovers | Hypothesis supported |

Root cause should not simply read "insufficient connections" when evidence shows **a batch transaction held locks, exhausting the pool as a consequence**. Oversized HPA pool budgets were a **contributing factor**, and missing transaction-age alerts were a **detection gap**.

### 14.2. Incident Record

~~~yaml
# Simulated record; not an RDS/DAS API format.
incident_id: INC-20261129-ORDERS-DB
service: orders-api
database:
  engine: mysql
  product: ApsaraDB RDS
  instance_ref: rm-example-01
  region: ap-southeast-1
started_at: "2026-11-29T03:05:00Z"
evidence:
  server_connections: "270/300"
  db_cpu: "55%"
  long_transaction: "batch settlement-reconcile"
  active_pool: "at maximum on several pods"
  pending_pool: "increasing"
  lock_waits: "elevated"
hypothesis: "long UPDATE transaction blocks order writes"
mitigation: "pause batch; DBA-approved blocker resolution"
recovery_checks:
  - lock_waits_decrease
  - pending_pool_decrease
  - order_business_success
  - p95_and_5xx_within_slo
prevent:
  - small_idempotent_batch_transactions
  - HPA_connection_budget
  - lock_wait_and_transaction_age_alerts
status: pending_post_incident_review
~~~

Real incident records must link to metric snapshots, PII-redacted query digests, release IDs, approved actions, operators, and recovery proof. Never treat coincidence in timestamps as causation without verifying transaction/lock graphs.

## 15. Hands-On Lab: Reproducing and Resolving Scenarios in a Sandbox

**Goal:** reproduce lock waits, inspect sessions, and read `EXPLAIN` **without impacting production**. Use only an authorized RDS/ECS or MySQL/PostgreSQL sandbox, dummy tables, non-sensitive data, and a dedicated account. If lacking permissions for paid environments, analyze sample logs/SQL/diagrams on paper and mark unexecuted steps `not_executed`.

### 15.1. Preparation

1. One MySQL 8 sandbox or equivalent test instance with at least **two separate sessions** (Session A, Session B) and table creation rights in a test schema.
2. A test Spring Boot app using HikariCP or a small connection-holding script—**never** drive extra requests against production RDS.
3. Access to `SHOW GLOBAL STATUS` and permitted performance-schema/sys views (or DAS console screenshots if unavailable).
4. Set a `lab_id`, UTC window, owner, 15-minute timebox, cleanup script, and cloud budget.
5. Capture baseline metrics: connections, QPS, CPU, lock waits, app p95, Hikari active/idle/pending. Avoid heavy concurrency on shared test instances.

### 15.2. Lab A — Inducing Row Lock Wait on MySQL

**Run strictly in the sandbox schema**; never use the production `orders` table name. Set up a small test table:

~~~sql
-- Run only in a disposable test schema; mutating DDL/DML.
CREATE TABLE lab_lock_orders (
    id BIGINT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    status VARCHAR(32) NOT NULL
) ENGINE=InnoDB;

INSERT INTO lab_lock_orders (id, user_id, status)
VALUES (1, 100, 'NEW'), (2, 100, 'NEW');
~~~

**Session A** locks row `id=1`:

~~~sql
START TRANSACTION;

UPDATE lab_lock_orders
SET status = 'PROCESSING'
WHERE id = 1;

-- Hold transaction open briefly within controlled lab window.
SELECT CONNECTION_ID() AS session_a_id;
~~~

**Session B** in a second terminal tries updating the same row:

~~~sql
SET SESSION innodb_lock_wait_timeout = 3;
START TRANSACTION;

UPDATE lab_lock_orders
SET status = 'DONE'
WHERE id = 1;

-- Expect MySQL 1205 after ~3 seconds.
-- Even after UPDATE errors, close the transaction in this session:
ROLLBACK;
~~~

While B waits, a third observer (or RDS/DAS console) inspects the session/lock graph. Once evidence is recorded, **Session A must close**:

~~~sql
ROLLBACK;

-- Only after confirming no lab transactions remain open,
-- verify sandbox table state:
SELECT * FROM lab_lock_orders ORDER BY id;
~~~

**Lesson:** Session B's `UPDATE` fails on Session A's row lock even with low DB CPU; under high concurrency, connection pools fill up while threads wait. MySQL's `innodb_lock_wait_timeout` governs **InnoDB row lock waits** per configuration, not metadata locks.

### 15.3. Lab B — Distinguishing Deadlocks from Lock Waits

**No need to trigger mass deadlocks.** Diagram two hypothetical transactions:

~~~text
Transaction A: UPDATE row 1 -> UPDATE row 2
Transaction B: UPDATE row 2 -> UPDATE row 1

When both hold their first lock and request the second:
  A waits for B
  B waits for A  => cycle; database aborts a victim.
~~~

In a test DB, you may run this safely across two sessions if allowed, though it is optional for learning goals. Questions: why does MySQL 1213 differ from 1205? Why do consistent lock ordering and idempotent transaction retries mitigate the risk?

### 15.4. Lab C — Queries and Indexes in the Sandbox

Use `lab_lock_orders` from Lab A. Before adding an index:

~~~sql
-- Inspect plan only; do not run heavy analytical loads.
EXPLAIN
SELECT id, status
FROM lab_lock_orders
WHERE user_id = 100
ORDER BY id DESC;

-- Sandbox only: add index to compare plans.
CREATE INDEX idx_lab_lock_orders_user_id_id
ON lab_lock_orders (user_id, id);

EXPLAIN
SELECT id, status
FROM lab_lock_orders
WHERE user_id = 100
ORDER BY id DESC;
~~~

On a **two-row table**, the optimizer may still pick a full scan despite the index—that is normal and does not mean the index is useless. This lab teaches **reading execution plans**, not forcing index selection on toy tables. To benchmark performance, use a representative test dataset with bounded load and compare executions, CPU, IO, and latency.

### 15.5. Lab D — PostgreSQL Lock Wait (Optional)

In an isolated PostgreSQL sandbox, create `lab_pg_orders`:

~~~sql
-- Setup inside test database:
CREATE TABLE lab_pg_orders (
    id BIGINT PRIMARY KEY,
    status TEXT NOT NULL
);
INSERT INTO lab_pg_orders VALUES (1, 'NEW');
~~~

**Session A:**

~~~sql
BEGIN;
UPDATE lab_pg_orders SET status = 'PROCESSING' WHERE id = 1;
-- Keep transaction open strictly during rehearsal.
~~~

**Session B:**

~~~sql
BEGIN;
SET LOCAL lock_timeout = '1000ms';
UPDATE lab_pg_orders SET status = 'DONE' WHERE id = 1;
-- Expect SQLSTATE 55P03 when lock cannot be acquired.
ROLLBACK;
~~~

From an observer session, run `pg_stat_activity` and `pg_blocking_pids` from Section 8, then **ROLLBACK Session A**. Never leave lab transactions open indefinitely, as they block autovacuum and cause bloat.

### 15.6. Lab E — Simulating Pool Saturation

No need to flood RDS with hundreds of connections. In a test Spring Boot environment:

1. Set `maximum-pool-size=2` strictly in a **test profile** and run two timeboxed tasks holding connections (or a mock JDBC test).
2. Send several parallel requests with deadlines; observe `hikaricp.connections.active`, `idle`, `pending`, and timeout logs.
3. Verify DB `Threads_connected` stays below `max_connections` even while the app reports timeouts.
4. Release the connections and verify pending drops and requests recover; never hold transactions open in production.
5. Explain why raising the pool from 2 to 100 **fails to solve** queries blocked by locks/timeouts.
6. Reset pool/config to baseline and save outputs without credentials.

### 15.7. Test Matrix

| ID | Fact Pattern | Correct Conclusion / Response |
| --- | --- | --- |
| T01 | MySQL 1040, connected near max | Identify server connection exhaustion |
| T02 | MySQL per-user limit hit, global slots remain | Do not blindly raise global max |
| T03 | RDS at 40% connections, Hikari pending rising | Identify local pool saturation/busy connections |
| T04 | HPA replicas triple, max pool unchanged | Recalculate global connection upper bound |
| T05 | Batch holds locks, low CPU, HTTP timeouts | Find blocker/transaction age instead of scaling CPU |
| T06 | MySQL 1205 | Lock wait timeout—do not mislabel as deadlock |
| T07 | MySQL 1213 | Deadlock; retry idempotent business transaction only |
| T08 | MySQL MDL wait after Flyway DDL | Inspect DDL + open transactions, not just row-lock views |
| T09 | Postgres long `idle in transaction` | Inspect blockers and timeout policies |
| T10 | Postgres `40P01` vs `55P03` | Separate deadlock from lock-not-available |
| T11 | High `rows_examined`, low `rows_sent` | Review plan/index/cardinality |
| T12 | App slow, DB SQL time low | Measure Hikari borrow wait and network/external calls |
| T13 | Slow log shows no query >1s, app p95 high | Do not treat as proof DB is completely healthy |
| T14 | RDS failover, all Pods reconnect simultaneously | Check DNS/backoff/pool lifecycle |
| T15 | Queries tuned yet 5xx persists | Check pools/network/remaining dependencies |
| T16 | `KILL` blocker without owner/approval | Refuse; seek DBA verification |
| T17 | Lab finished with Session A still open | Lab FAILS acceptance |
| T18 | RDS bill rises post-scale, SQL error remains | Scaling is not an RCA fix |

### 15.8. Acceptance Criteria

- Diagram **request → pool → DB → locks/SQL** and table distinguishing connection failures.
- Capture MySQL global status/processlist (or simulated outputs), computing utilization ratios and pool upper bounds.
- Observe **waiter vs blocker** in sandbox or walk through lock graphs with sample evidence.
- Distinguish row locks, metadata locks, deadlocks, long transactions, and pure CPU/IO slow queries.
- Run `EXPLAIN` and explain why query plans differ between toy tables and production datasets.
- Produce at least one dashboard/incident report with timestamps, engine, app release, metrics, and action owners.
- Specify risk-tiered mitigations, rollbacks, and order-success verification—no default `KILL ALL` or restarts.
- Document lab cleanup: rolled-back transactions, closed test connections, and zero stray billable resources.
- Mark unexecuted steps `not_executed` rather than claiming live recovery.

## 16. Symptom-Based On-Call Runbooks

### 16.1. Runbook C01 — `Too many connections` / Pool Failures

1. Separate **server limit**, **per-user limit**, and **Hikari borrow timeout** via error codes and metrics.
2. Record `max_connections`, `Threads_connected`/`Running`, user/host session counts, Hikari active/pending/total, Pod replicas, and cron jobs.
3. Check failover/reconnect events and auth/network errors before modifying `max_connections`.
4. If idle sessions grew from scaling, adjust pool budgets/HPA/batches with approval.
5. If active connections are pinned by locks/SQL, branch to L01/Q01—never raise connections to hide it.
6. Re-verify connection utilization, timeout counts, p95, and business success.
7. Document root cause, future replicas × pool limits, headroom, and alerts.

### 16.2. Runbook L01 — Rising Locks/Deadlocks

1. Check MySQL 1205/1213, PostgreSQL 40P01/55P03, MDL vs row locks, and waiter counts.
2. Capture blocker graphs/transaction ages and DDL/batch timestamps using scoped privileges.
3. Pause new batches/DDL—**never** blindly roll back all production traffic.
4. DBA confirms owner and impact of clearing the blocker; prefer controlled commit/rollback per business logic.
5. For deadlocks, verify app handles victim rollbacks with bounded idempotent retries.
6. Verify recovery: wait times, pool pending, p95, and completed transactions.
7. File corrective actions: shorter transactions, consistent row ordering, DDL maintenance gates, indexes, and tests.

### 16.3. Runbook Q01 — Rising Slow SQL

1. Lock in engine/version, time window, app release/version, region, and available slow log features.
2. Rank SQL digests by **total execution time, call count, scanned rows, and lock time**, not just the single slowest query.
3. Compare SQL/server CPU/IOPS against pool/network metrics and lock waits.
4. Run `EXPLAIN` on redacted queries, inspecting indexes/cardinality/joins/limits.
5. Prioritize query/batch/transaction/N+1 fixes; stage new indexes with DDL impact review first.
6. If capacity is genuinely insufficient, evaluate spec upgrades or read routing with strict consistency checks.
7. Measure post-deploy baseline: slow SQL rate, total DB time, p95 latency, error budget, and cost.

## 17. Prevention, Cost, and Post-Fix SLO Verification

| Long-Term Solution | Goal | Trade-Off |
| --- | --- | --- |
| Pool sizing by total replicas | Avoid exhausting DB slots during HPA scale | Too-small pools increase borrow waits |
| Short transactions, externalized I/O | Cut lock/connection hold times | Requires outbox/saga/idempotency |
| Selective indexes | Reduce scanned rows and IOPS | Storage/write IO overhead, DDL risk |
| Read routing/replicas | Offload SELECTs from writer | Replication lag, read-your-writes caveats |
| Backpressure/rate limits | Prevent overload and retry storms | Caps peak throughput |
| DAS/SQL Explorer/ARMS | Pinpoint exact issues quickly | Edition/region availability, audit/log/retention fees |
| RDS scaling | Add CPU/RAM/IO/connection headroom | Higher cost; resizing may disrupt connections |
| Regular SLO & capacity tests | Catch regressions pre-production | Needs sandbox and representative data |

Post-incident, retain: **confirmed RCA**, change timeline, evidence retention links, corrective actions with owners/dates, load/canary tests, alert rules, and **cost efficiency**. Upgrading to a larger RDS that still suffers 20-minute lock-holding transactions proves nothing about optimization.

## 18. Common Mistakes

1. Equating Hikari borrow timeouts with MySQL server connection exhaustion.
2. Treating every `Sleep` session as a connection leak.
3. Raising `max_connections` while ignoring memory overhead and `replicas × pool` bounds.
4. Enlarging Hikari pools to mask slow SQL/transactions, worsening server overload.
5. Omitting batch/job/admin connections from the RDS connection budget.
6. Seeing low CPU and declaring the database healthy despite lock waits.
7. Treating lock wait timeouts and deadlocks as identical errors.
8. Retrying all SQL errors endlessly, creating duplicate orders/payments.
9. Running mass `KILL` commands or rebooting RDS as a first step.
10. Picking blockers solely by `TIME` without checking transaction age/owner.
11. Ignoring MDL/DDL while inspecting only InnoDB row-lock views.
12. Running huge `ALTER TABLE` migrations at peak traffic without `lock_timeout`.
13. Copying MySQL syntax into PostgreSQL or vice versa.
14. Running `EXPLAIN ANALYZE` on production DML unaware it **executes** the statement.
15. Adding indexes straight onto giant tables without accounting for write overhead/DDL locks.
16. Comparing slow-log seconds against full-SQL-stat milliseconds without unit conversion.
17. Assuming empty slow logs mean every query is fast.
18. Skipping checks on private/public endpoints, DB proxies, DNS/TLS, and failovers.
19. Focusing on one slow query sample while ignoring total execution counts.
20. Monitoring only `Threads_connected` without Hikari pending/acquire times.
21. Logging raw SQL literals or credentialed connection strings.
22. Disabling monitoring/audits to cut costs at the expense of RCA visibility.
23. Marking resolved because the instance is Running while order success/p95 remains degraded.
24. Failing to stop upstream retry storms or offending batch jobs, causing instant recurrence.
25. Leaving a lab without rolling back open transactions or deleting test resources.

## 19. Alibaba Cloud and Database References

RDS/DAS/PolarDB capabilities vary by **engine, version, edition, region, and date**; always verify against the live console and permissions before production changes:

- [ApsaraDB RDS — Too many connections](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-the-number-of-connections-to-an-apsaradb-rds-for-mysql-instance-reaches-the-upper-limit): diagnosing `ERROR 1040` and connection saturation.
- [ApsaraDB RDS MySQL — Modify max connections](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-parameters-that-specify-the-maximum-number-of-connections-to-an-apsaradb-rds-for-mysql-instance): `max_connections`, `max_user_connections`, and memory impact.
- [ApsaraDB RDS MySQL — Troubleshoot slow SQL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-slow-sql-statements-on-an-apsaradb-rds-for-mysql-instance): separating capacity, locks, queries, and networking.
- [ApsaraDB RDS MySQL — Slow log analysis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-slow-query-analysis-feature-for-an-apsaradb-rds-for-mysql-instance): log thresholds, SQL templates, rows examined, and retention.
- [ApsaraDB RDS MySQL — SQL Explorer and Audit](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-sql-explorer-and-audit-feature-on-an-apsaradb-rds-for-mysql-instance): audit logs, data sources, DAS Enterprise prerequisites.
- [DAS — Other lock analysis](https://www.alibabacloud.com/help/en/das/user-guide/other-lock-analysis): row/transaction blocking and metadata lock graphs.
- [DAS — Deadlock analysis](https://www.alibabacloud.com/help/en/das/user-guide/deadlock-analysis-1): recent/full deadlocks, engine and edition limits.
- [DAS — Performance Insight](https://www.alibabacloud.com/help/en/das/user-guide/performance-insight-8): MySQL `performance_schema`, SQL digests, and supported engines.
- [DAS — Slow query logs](https://www.alibabacloud.com/help/en/das/user-guide/slow-query-logs-1): MySQL slow query logs in DAS.
- [PolarDB for MySQL — Quick Diagnostics/Session Management](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/session-management): user/source/session state and diagnostics.
- [PolarDB for MySQL — Connection pools](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-pools): session/transaction pooling and limits.
- [PolarDB for MySQL — Performance Insight](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/performance-insight): active session and SQL performance analysis.
- [ApsaraDB RDS PostgreSQL — View logs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/view-the-logs-of-an-apsaradb-rds-for-postgresql-instance): PostgreSQL error/slow logs.
- [ApsaraDB RDS PostgreSQL — DDL lock and timeout](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/rds-postgresql-second-level-field-ddl-best-practice): DDL lock cascades and timeouts.
- [ApsaraDB RDS PostgreSQL — Development and O&M recommendations](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/development-and-o-and-m-recommendations-for-apsaradb-rds-for-postgresql): transaction safety, lock timeouts, explain.
- [MySQL 8.0 — Performance Schema lock tables](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-lock-tables.html): metadata/data lock tables.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, `pg_stat_statements`, lock views.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP): pool sizing, timeouts, maxLifetime, leak detection.
