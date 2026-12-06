# Detecting Connection Exhaustion, Long-Held Locks, and Bottleneck Queries

Background tasks often process data in batches, read and write multiple tables, hold transactions longer than interactive requests, and run concurrently across many workers. When a connection pool is exhausted, a transaction holds locks too long, or a query consumes abnormal resources, latency can propagate from the database to queues, workers, and ultimately the user experience. Looking at only a single metric such as CPU or connection count makes it very easy for the on-call engineer to act on the wrong layer.

This lesson belongs to **DEVOPS_ALERTING_STRATEGY**: designing actionable operational alerts from service health signals, SLOs, and user impact. The goal is to recognize the three bottleneck patterns early, pinpoint exactly where waiting is happening, route alerts to the owning team, and provide runbooks safe enough to mitigate impact during investigation.

After this lesson, learners can:

- Distinguish between an application waiting for a connection, a database waiting on locks, and a slow-running query.
- Read pool, session, transaction, lock wait, query latency, and queue backlog metrics on a single timeline.
- Identify blocking sessions, long-open transactions, and expensive queries using database observability tools.
- Choose mitigations suited to each bottleneck type while understanding the risks before canceling queries or terminating sessions.
- Design alert thresholds based on wait duration, resource utilization, SLOs, and user impact.
- Test the alerting pipeline from metrics through to the on-call responder and runbook.

## 1. Identifying the three bottleneck layers

A request or job can pass through several steps: acquiring a connection from the pool, sending statements to the database, waiting on locks, executing the query plan, reading/writing data, and returning the connection to the pool. Total elapsed time therefore does not equal the time the database spent executing SQL.

| Symptom | Layer with the issue | Questions to answer |
|---|---|---|
| Connection acquisition wait rises, pool runs out of available connections, requests time out before a query starts | Application or connection pool | Which requests/jobs are holding connections? Is there a leak, higher concurrency, or transactions holding connections too long? |
| Sessions in lock-wait state, multiple sessions blocked by another session, transaction age rising | Locking and transaction mechanism in the database | Which session holds the lock? When did the transaction start? Is it still working or idle in transaction? |
| Query execution time, I/O, CPU, rows read, or temp spill rises; unfavorable query plan | Queries and database capacity | Which query is consuming resources? Did data, execution plans, statistics, or traffic change? |

All three patterns can occur at once. A slow query holds a connection longer; held connections exhaust the pool; new jobs wait on the pool and backlog grows. A long-open transaction can hold locks, block many other queries, and cause many workers to hold connections while waiting. Therefore, find the first waiting point in the chain rather than treating only the final symptom.

### Do not confuse the time intervals

- **Pool acquisition time:** time the application waits to acquire an available connection.
- **Query execution time:** time the database spends processing a statement after receiving the query.
- **Lock wait time:** portion of time a query/session waits for another transaction to release a lock.
- **Transaction duration:** time from when a transaction starts until it commits or rolls back; can be long even when the session is not continuously running queries.
- **End-to-end job duration:** time from when a job is picked up until final completion, including queue wait, pool wait, lock wait, query execution, and application processing.

Measuring only query time at the database can miss application-side pool wait time. Measuring only job duration prevents the on-call engineer from knowing which phase dominates. Collect layer-specific metrics and correlate them by service, database, job type, worker, region, and time window.

## 2. Assessing impact before deep investigation

High CPU on a database does not automatically mean users are impacted. Conversely, a pool can be exhausted in a small service even while the overall database still has CPU and connection capacity left. Start from the relevant business journeys and SLOs:

- Are critical requests or jobs timing out, failing, or running slower than committed?
- Is the oldest message/job age rising enough to threaten processing SLAs?
- Have completion rate, throughput, and failed job counts changed compared to baseline?
- Is the impact isolated to one worker group, tenant, database, or shard, or is it widespread?
- How fast is the error budget of the relevant SLO burning?

| Condition | Response priority |
|---|---|
| Pool acquisition timeouts causing request or critical job failures; backlog growing fast | Mitigate immediately, check pool and concurrency; escalate if no known safe action exists |
| Sustained lock waits blocking business flows or increasing the transaction queue | Identify the blocker and blocked scope; coordinate with the transaction owner before canceling/terminating |
| A slow query driving high load, causing other workloads to slow down | Isolate the query and workload; consider throttling concurrency or pausing non-essential batches |
| Abnormal database metrics with no SLO or SLA impact yet | Investigate in a controlled manner, monitor trends, and set severity escalation conditions |
| Duplicate alerts from multiple services waiting on the same database | Group by database/cluster and retain the direct user-impact signal |

Do not close an incident merely because database metrics dropped or alerts stopped firing. Verify completion rate, latency, backlog, and the data state of the business flow.

## 3. Detecting connection pool exhaustion

### How a connection pool works

A connection pool keeps a set of connections ready for application reuse, avoiding the cost of opening a new connection for every request or job. An in-use connection is typically tied to a database operation or transaction. When all connections in the pool are busy, subsequent requests must wait until a connection is returned or the wait times out.

Core metrics to have per pool:

- `connections_active` or `connections_in_use`: number of connections currently borrowed.
- `connections_idle`: number of idle connections.
- `connections_max`: maximum pool limit.
- `connections_pending` or waiter count: number of requests waiting for a connection.
- `connection_acquire_duration`: distribution of time spent waiting to acquire a connection.
- `connection_acquire_timeout_total`: count of acquisition timeouts.
- `connection_create_total` and connection creation errors: detects database connection rejections or continuous connection churn.
- Connection hold duration and connections held by workload type, if supported by the library.

Pool utilization can be computed as:

\[
PoolUtilization = \frac{ConnectionsInUse}{ConnectionsMax}
\]

Sustained high utilization is a signal to investigate, but alone it is not enough to page. A pool can reach 90% during peak hours while acquisition wait stays near zero; conversely, a small pool can start timing out at lower utilization if connections are held too long or traffic arrives in bursts. Combine utilization with waiters, acquisition latency, timeouts, and request/job impact.

### Common causes

**Concurrency exceeding capacity:** concurrent workers or requests grow faster than the database can process. Adding workers can exhaust the pool faster and amplify load on the database.

**Connections held too long:** a job performs CPU work, calls external APIs, or waits on users while still holding a transaction/connection. Limit connection hold scope and move non-database work outside transactions.

**Connection leaks:** a code path fails to return a connection to the pool upon completion or exception. In-use connections climb over time and do not drop proportionally when load decreases.

**Long-open or idle-in-transaction transactions:** the application opens a transaction and fails to commit/roll back promptly. Connections remain held, locks may persist, and database vacuum/cleanup can be affected depending on the engine.

**Slow queries or lock waits:** connections are being used legitimately, but queries cannot finish. Pool exhaustion is a downstream symptom of an underlying bottleneck.

**Pool configured too small or too large:** a pool that is too small causes application-side waiting; a combined pool that is too large across many instances can exceed database limits, increasing context switching, memory usage, and resource contention. Account for total connection potential across all replicas, worker groups, and administrative tasks.

### Calculating system-wide capacity

Do not look only at `maximumPoolSize` on a single instance. With multiple replicas, each replica maintains its own pool. For example, 8 replicas with a max pool of 20 can open up to 160 connections against the same database. If the database allocates only 120 connections to application workloads, this configuration is unsafe even though each pool looks reasonable in isolation.

A practical connection budget should account for:

1. The database connection limit minus headroom reserved for administration, migrations, monitoring, and other services.
2. Maximum replicas that can run concurrently during autoscaling or rollouts.
3. Maximum pool size for each service and worker group.
4. Connections reserved for batch jobs, consumers, schedulers, and maintenance tasks.
5. Safety margin for failover or short traffic spikes.

Never set the sum of max pools equal to the database's `max_connections`. Leave headroom and consider workload-based limits. A larger pool size does not make the database process faster when the bottleneck is CPU, I/O, locks, or query plans.

### Separating pool wait from query time

Compare timestamps on the application and database sides:

1. When did the request/job start waiting for a connection?
2. When was the connection granted?
3. When was the query sent to the database and when did it finish?
4. When did the transaction commit/roll back and when was the connection returned to the pool?

If acquisition wait increases without corresponding queries appearing in the database, the issue may lie in the pool, connection leaks, transactions holding connections, or client networking. If queries reach the database and execution time increases, investigate locks, query plans, I/O, and database load. If queries finish but connections are not returned, inspect code holding connections after queries or unclosed transactions.

## 4. Observing sessions and transactions in PostgreSQL

The statements in this section target PostgreSQL. View names, permissions, and observed columns vary across database engines; for MySQL, SQL Server, or managed databases, use equivalent tools and check the documentation for the running version. These queries only read catalog/statistics views, yet they still require appropriate permissions and should be scoped to avoid adding extra load when a database is already overloaded.

### Viewing sessions, states, and query/transaction age

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    wait_event_type,
    wait_event,
    CASE WHEN state = 'active' THEN now() - query_start END AS active_query_age,
    CASE WHEN state = 'idle in transaction' THEN now() - state_change END AS idle_in_transaction_age,
    now() - xact_start AS transaction_age,
    left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, query_start NULLS LAST;
```

Fields to watch:

- `state = 'active'`: the backend is executing a query; check `wait_event_type` to see whether it is waiting on a resource.
- `state = 'idle'`: the backend is waiting for a new command; usually not an error.
- `state = 'idle in transaction'`: a transaction is open, but the session is not executing a query at the moment of observation. Prolonged duration in this state can hold locks and connections.
- `wait_event_type = 'Lock'`: the session is waiting for a lock; find the blocker.
- `active_query_age`: age of the currently running statement; for inactive sessions, `query_start` may only indicate when the most recent statement started, so it should not be treated as a currently running query.
- `idle_in_transaction_age`: how long the session has been idle in a transaction, complementing `transaction_age` to identify sessions holding open transactions without running queries.
- `transaction_age`: how long the transaction has been open; often critical when tracking down long-held locks.

Do not assume every long-lived session is abnormal. A legitimate reporting query can run for a long time; cross-check the workload, expected duration, wait events, impact, and the owning team's runbook.

### Finding sessions blocking other sessions

PostgreSQL provides `pg_blocking_pids()` to find PIDs blocking a backend. The query below joins blocked sessions with each blocker:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.application_name AS blocked_app,
    now() - blocked.query_start AS blocked_query_age,
    blocked.wait_event_type,
    blocked.wait_event,
    left(blocked.query, 160) AS blocked_query,
    blocker.pid AS blocker_pid,
    blocker.application_name AS blocker_app,
    blocker.state AS blocker_state,
    now() - blocker.xact_start AS blocker_transaction_age,
    left(blocker.query, 160) AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocker_pid
WHERE blocked.datname = current_database()
ORDER BY blocked.query_start NULLS LAST;
```

The output helps identify a blocker causing many sessions to wait. An `idle in transaction` session can still be a blocker even after its latest query has finished. Check transaction age and the application owner before deciding on an action.

### Distinguishing lock wait from deadlock

A lock wait occurs when one session waits for a lock held by another session; it can proceed on its own once the blocker commits or rolls back. A deadlock occurs when transactions form a wait cycle where none can advance. PostgreSQL typically detects deadlocks and aborts one transaction to break the cycle; database logs and deadlock counters help identify these cases.

Therefore:

- Sustained lock waits require finding the blocker, transaction age, and scope of blocked sessions.
- Deadlocks require inspecting logs, lock acquisition order, participating transactions, and recurrence.
- Do not use a deadlock alert as a substitute for a lock-wait alert; the two situations require different investigations and responses.

## 5. Detecting long-held locks and resource-holding transactions

### Why long-open transactions are dangerous

Transactions usually hold locks until commit or rollback. If a transaction updates a row and then processes large amounts of data, calls an external API, or waits on an unrelated step before finishing, other transactions may have to wait. A single blocker can create a queue of waiting sessions, driving up active connection counts and spreading backlog.

Signals to watch:

- Number of lock-waiting sessions and total lock wait duration.
- Longest transaction age by database, application, and workload.
- Count of `idle in transaction` sessions and time spent in that state.
- Number of blocked sessions per blocker; a blocker with many waiters needs priority review.
- Deadlock count and recurrence frequency by query/workload.
- Job/request timeout rate, transaction rollbacks, and queue age.

### Finding idle-in-transaction sessions

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    now() - xact_start AS transaction_age,
    state_change,
    wait_event_type,
    wait_event,
    left(query, 200) AS last_query
FROM pg_stat_activity
WHERE datname = current_database()
  AND state = 'idle in transaction'
ORDER BY xact_start NULLS LAST;
```

The output shows how long a session has kept a transaction open and its most recent statement. Correlate this with the lock graph to see if that session is blocking other workloads. A short idle transaction can occur naturally between statements; alert thresholds must account for duration, workload type, and real impact.

### Reducing lock risk

- Keep transactions short and include only data operations that require atomicity.
- Do not make HTTP calls, wait on queues, or run heavy CPU work inside a transaction holding locks.
- Update multiple tables in a consistent order to reduce deadlock risk.
- Split large batches into smaller chunks with checkpoints and safe resumption.
- Set appropriate lock wait and statement timeouts by workload type; timeouts that are too short can fail valid jobs, while timeouts that are too long hold resources longer.
- Design bounded, idempotent retries with backoff; immediate retries can amplify lock contention.

If a query must be canceled or a session terminated, assess rollback impact, data consistency, and workload ownership. In PostgreSQL, `pg_cancel_backend(pid)` requests cancellation of the current query; `pg_terminate_backend(pid)` terminates the backend and rolls back any uncommitted transaction. These are production-impacting actions—execute them only per runbook and granted permissions. Never act on a stale PID from an outdated snapshot; re-verify the session right before taking action.

## 6. Detecting bottleneck queries

### Query patterns that commonly cause bottlenecks

- Full table scans or overly broad range scans when an appropriate index is missing.
- Joins, sorts, or aggregations on large datasets spilling to temporary storage.
- N+1 queries causing many round trips for the same piece of work.
- Non-selective filters or expressions preventing the database from using the expected index.
- Oversized batch updates holding locks long and generating heavy WAL/I/O.
- Excessive concurrent queries competing for CPU, I/O, memory, or cache.
- Query plan changes caused by stale statistics, shifting data distributions, or differing parameters.
- A query called too frequently even though each individual execution is not very slow.

### Do not look only at the single slowest query

To determine overall impact, examine at least four dimensions:

1. **Per-execution latency:** which queries have high p95/p99 or exceed SLAs?
2. **Frequency:** which queries execute very often and consume high cumulative time?
3. **Resources:** which queries read many blocks, write temp files, consume CPU, or cause locks?
4. **Impact scope:** which service/job owns the query, which workloads does it block, and which SLOs are affected?

A query running in 200 ms but called tens of thousands of times can consume far more resources than a reporting query running for 30 seconds once an hour. Conversely, a long query can still be a critical blocker if it holds locks on frequently updated rows.

### Using pg_stat_statements to inspect workloads

If the `pg_stat_statements` extension is enabled and the responder has read permissions, statistics can be inspected by query fingerprint:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    max_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_written,
    left(query, 180) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

These are cumulative statistics since reset or startup depending on configuration; they are not a real-time latency chart. Compare intervals or use a dedicated query monitoring system to detect changes. `mean_exec_time` does not replace percentiles; if histograms or traces by query fingerprint exist, inspect p95/p99 and distributions.

### Reading query plans safely

`EXPLAIN` shows the plan the database expects to use. `EXPLAIN (ANALYZE, BUFFERS)` actually executes the statement to collect timing and buffer metrics; never run it carelessly on write queries or heavy queries in production. Test on staging or an appropriate data copy, or follow an approved production diagnostics procedure.

When reading a plan, check:

- Estimated rows vs. actual rows: large discrepancies can lead the optimizer to choose a poor plan.
- Sequential scans/index scans and actual rows read versus rows returned.
- Join strategy, join order, and loop counts (*loops*).
- Whether sorts/hashes spill to disk or use temp blocks.
- Buffer hits/reads and I/O wait time.
- Whether filters discard large numbers of rows after reading huge amounts of data.

Do not add an index immediately just because you see a sequential scan. For small tables or queries reading most of the data, a sequential scan can be the right choice. New indexes add write overhead, storage cost, and maintenance; validate with query plans, workload analysis, and testing.

## 7. Connecting signals to actionable alerts

### Minimum signal set

| Layer | Metrics or signals | Used to answer |
|---|---|---|
| Connection pool | in-use, idle, max, pending, acquisition wait p95/p99, timeout count | Is the application waiting for connections? |
| Database connection | active/total sessions, connection limit, and headroom | Can the database still accept connections? |
| Transaction | transaction age, idle-in-transaction count, transaction timeouts | Are connections/locks being held too long? |
| Lock | waiting sessions, lock wait duration, blocker count, deadlocks | Which session is blocking workloads? |
| Query | execution latency, calls, total time, rows, buffer reads, temp spill | Which query is consuming resources? |
| Workload | job duration, queue age, throughput, retries, failure rate | What is the impact on background processing and users? |
| Service/SLO | success rate, latency, availability, error budget burn | Do we need to page right now? |

Metrics need labels sufficient for routing and investigation, such as `service`, `database`, `pool`, `workload`, `environment`, and `region`. Avoid putting raw SQL, user IDs, sensitive tenants, or high-cardinality values into labels. Use normalized query fingerprints or workload groups; keep sample queries in an access-controlled query inspection system.

### Setting thresholds on combined signals

There is no single utilization threshold right for every pool or database. Thresholds should be calibrated to baselines, pool sizes, acquisition times, job SLAs, criticality, and the rate of impact growth.

Example principles:

- Warn when pool utilization stays high and acquisition p95 increases above baseline.
- Page when acquisition timeouts rise or critical requests/jobs fail while the pool has no headroom left.
- Warn when lock-waiting sessions or transaction age exceed thresholds suited to the workload.
- Page when sustained lock waits impact SLOs or the backlog of a critical flow grows rapidly.
- Warn when query latency or total execution time for a query fingerprint rises significantly.
- Page when a bottleneck query pushes service completion rates, latency, or error budget beyond thresholds.

An alert built on multiple signals can reduce noise, but avoid relying on metrics that are not continuously collected. If an exporter or database telemetry stops reporting, maintain a separate alert for lost observability.

### Illustrative PromQL examples

The metric names below are illustrative conventions, not default names from every connection pool exporter. Map them to real metrics and standardize units and labels before deploying.

Ratio of connections in use to pool limit:

```promql
sum by (service, database, pool) (db_pool_connections_in_use)
/
sum by (service, database, pool) (db_pool_connections_max)
```

Current waiters per pool:

```promql
sum by (service, database, pool) (db_pool_connections_pending)
```

Rate of connection acquisition timeouts over 5 minutes:

```promql
sum by (service, database, pool) (
  rate(db_pool_connection_acquire_timeouts_total[5m])
)
```

Example warning rule when a pool stays nearly full and requests are already waiting:

```yaml
groups:
  - name: database-pool-health
    rules:
      - alert: DatabaseConnectionPoolSaturated
        expr: |
          (
            sum by (service, database, pool) (db_pool_connections_in_use)
            /
            sum by (service, database, pool) (db_pool_connections_max)
          ) > 0.85
          and on (service, database, pool)
          sum by (service, database, pool) (db_pool_connections_pending) > 0
        for: 5m
        labels:
          severity: warning
          category: database-pool
        annotations:
          summary: "Connection pool nearing saturation"
          description: "Pool of {{ $labels.service }} has waiters; check acquisition wait and connection holders."
          runbook_url: "https://runbooks.example/database-pool-saturation"
```

This is a structural example. Before using it, verify that the `max` metric is emitted with matching labels and is not duplicated across instances; if each replica emits a max value, calculate per pool instance or normalize the metric to avoid summing limits multiple times. Page conditions should add timeout signals or SLO impact according to service policy.

### Example lock-wait alert

If the system provides standardized metrics for lock-waiting session count and oldest lock wait age, a combined condition can be used. Illustrative metrics:

```yaml
- alert: DatabaseLockWaitSustained
  expr: db_lock_waiting_sessions > 0 and db_lock_wait_oldest_seconds > 30
  for: 2m
  labels:
    severity: warning
    category: database-lock
  annotations:
    summary: "Sessions waiting on locks for an extended time"
    description: "Check blockers, transaction age, and affected workloads on {{ $labels.database }}."
    runbook_url: "https://runbooks.example/database-lock-wait"
```

The 30-second duration and `for` interval are illustrative values only. Batch jobs may tolerate longer waits than interactive requests; payment or inventory update flows may require shorter thresholds. Alerts should classify by workload or database role when SLAs differ significantly.

## 8. Grouping, inhibition, and routing for database alerts

One blocker can trigger alerts across dozens of queries and services at the same time. If each query pages separately, the on-call engineer receives multiple notifications describing effects of the same root cause. Grouping by database, cluster, service, or incident key consolidates related signals.

Inhibition can suppress secondary alerts when a higher-level root-cause alert is already active. For example, once the database is confirmed unable to accept connections, repeated pages from individual pool timeouts can be suppressed. Still, keep an alert reflecting user impact or job SLA if it helps assess scope, severity, and recovery time.

Routing must distinguish owners:

- Application/worker teams own connection lifecycle, pool configuration, transaction scope, and concurrency.
- Database/platform teams own capacity, lock telemetry, query performance, and database configuration.
- Data teams own batch logic, schedules, batch sizes, idempotency, and pipeline SLAs.
- Service on-call teams receive pages when user impact or SLOs require immediate response.

An alert may require coordination across multiple teams, but one person or team must own coordination. Annotations should state the database, workload, symptom, impact, dashboard, and runbook. Do not route solely by metric name if `service` or `team` labels are unreliable.

## 9. Runbooks: from alert to safe action

Runbooks must help the on-call engineer identify the right bottleneck layer before changing production. Each action should state applicability conditions, expected impact, how to verify results, stop conditions, and a rollback path.

### Connection pool exhaustion runbook

1. Confirm which pool is saturated; inspect in-use, idle, max, pending, acquisition p95/p99, and timeout rate.
2. Check replica count, worker concurrency, autoscaling, and recent rollouts; compute total connection potential across the system.
3. Identify which workloads hold connections; compare transaction age, query time, and connection hold time.
4. If a non-essential batch is driving load, reduce concurrency or pause new batch intake per procedure; do not increase pool size before confirming the database has spare capacity.
5. If a leak is detected, escalate to the application owner and apply approved load-limiting measures.
6. Verify acquisition wait, timeouts, completion rate, and queue age drop; monitor to ensure the backlog did not merely shift downstream.

### Sustained lock-wait runbook

1. Identify the database, count of blocked sessions, longest wait time, and affected workloads.
2. Query the lock graph and session activity; find the blocker, transaction age, state, and application name.
3. Check whether the blocker is a coordinated migration, legitimate batch, or administrative task.
4. Contact the transaction owner; consider waiting for commit, halting the batch at a safe point, or canceling the query per runbook.
5. Terminate the backend only after assessing rollback, data impact, and authorization, and after re-verifying the current PID.
6. Monitor waiter count, lock wait duration, job retries, and data consistency after the action.

### Bottleneck query runbook

1. Identify the query fingerprint, calls, latency, total execution time, buffer reads, temp spill, and associated workload.
2. Check the query plan, recent releases, data statistics, and traffic near the onset time.
3. Assess whether the query is holding locks, increasing I/O, or consuming connections.
4. If immediate load shedding is needed, limit concurrency or pause non-essential batches per policy; avoid editing queries or adding indexes directly during an incident without a safe process.
5. Verify latency, throughput, queue age, and SLOs after the change; create a follow-up to optimize the query and add regression tests.

### Actions requiring extra caution

- **Increasing pool size:** helps only when the database has spare capacity and the pool itself is the bottleneck. Raising pool limits when the database is already saturated can worsen the incident.
- **Adding workers:** can raise throughput when headroom exists; can also multiply concurrent queries and worsen lock contention.
- **Restarting the application:** can temporarily clear leaked connections, yet can also trigger a connection storm if all instances restart together.
- **Killing the blocker:** can unblock many waiters, yet forces transaction rollback, generates rollback load, and forces jobs to rerun.
- **Creating indexes or modifying queries directly:** can cause locks, I/O spikes, and plan changes; requires a migration workflow, impact assessment, and rollback plan.

## 10. Real-world example: batch worker holding transactions and exhausting the pool

An ingestion pipeline runs 12 workers per replica. After autoscaling grows from 3 to 7 replicas, total workers jump from 36 to 84. Each worker acquires a connection, opens a transaction, reads a batch of records, calls an external data-normalization service, and only then updates status and commits.

Minutes later, pool utilization on several replicas nears the limit, acquisition p95 climbs, waiters increase, and some jobs time out. Database CPU rises only moderately, yet active sessions and transaction age climb. The dashboard shows that a large portion of connection hold time happens outside query execution.

The on-call engineer confirms impact: oldest job age breaches the SLA, pipeline throughput drops, and a downstream flow is waiting on data. The runbook recommends reducing batch concurrency, briefly pausing new batch intake, and keeping enough workers to safely finish in-flight transactions. The team does not increase pool size because total connection potential after autoscaling is already near the database budget.

Investigation reveals that workers hold transactions open while calling the external normalization service. The long-term fix is to read data in small batches, close the transaction before calling the external service, and then open a short idempotent transaction to write results. The team adds a connection-hold-duration metric, alerts combining acquisition wait with waiters, and load testing at maximum replica count.

Mitigation lowered concurrency and paused new batches; investigation identified extended transaction scope combined with autoscaling as the contributing factor. Recovery metrics confirmed acquisition wait dropped, job throughput returned, queue age stayed within SLA, and no records were duplicated or lost.

## 11. Real-world example: lock-holding transaction blocking data updates

A reconciliation job opens a transaction to update statuses across multiple records. A processing branch hits a logic error, yet the application fails to roll back; the session transitions to `idle in transaction`. Jobs updating the same group of records begin waiting on locks. Pool pending counts rise, completed jobs drop, and oldest message age increases.

The on-call engineer inspects the lock graph and finds a blocker with high transaction age whose `application_name` matches the reconciliation job. Several waiters have queries updating the same table. The responder verifies that the batch has stopped accepting new records, contacts the data owner, and assesses rollback scope. Following the runbook, the team terminates the blocker session after confirming safety and prepares to rerun the job using idempotency keys.

After the action, lock waits and waiters drop; the job is reprocessed in small batches. Investigation discovers that an exception path skipped rollback and lacked a transaction timeout. The team adds structured transaction management ensuring closure on every branch, per-workload idle-in-transaction alerts, and mid-transaction failure tests.

## 12. Testing the alerting pipeline

An alert rule with a valid expression can still fail if metrics are not scraped, labels miss routing rules, inhibition hides an important alert, or runbooks fail to open. Test the entire chain:

1. **Signal generation:** apply controlled load in staging or a test environment to induce pool wait, lock wait, and query latency.
2. **Collection:** verify exporters and application instrumentation emit metrics with the right units, labels, and frequency.
3. **Rule evaluation:** check thresholds, `for`, missing data, counter resets, label matching, and warning/page distinction.
4. **Grouping/inhibition:** verify related alerts group cleanly while required user-impact alerts remain visible.
5. **Routing:** verify `service`/`team`/`database` labels route to the right on-call team and escalate on missed acknowledgement.
6. **Notification content:** summary, impact, dashboard, and runbook links provide enough context for the responder to start acting.
7. **Runbook:** rehearse verification steps, concurrency reduction, blocker lookup, and outcome assessment in a safe environment.
8. **Recovery:** verify alerts resolve when signals return to normal, not merely when telemetry disappears.

### Minimum test scenarios

| Scenario | Expected outcome |
|---|---|
| Pool nearly full with zero waiters and low acquisition wait | Do not page solely on high utilization; record trend or baseline-based warning if appropriate |
| Pool has sustained waiters and rising acquisition timeouts | Pool saturation alert fires and routes to the pool/service owner |
| One transaction holds locks causing multiple sessions to wait | Lock-wait alert groups by database; runbook explains how to find the blocker |
| Long-running query is a known reporting workload with no SLO impact | Do not page at the wrong severity; send a warning or ticket per workload policy |
| Slow query threatens job SLAs and user SLOs | Page the relevant on-call team with specific impact and runbook |
| Exporter loses data | Missing telemetry alert triggers; disappearing metrics are never treated as a healthy database |
| Inhibition from a higher-level database alert | Suppresses duplicate child alerts while retaining essential user-impact signals |

Testing needs evidence: signal injection time, alert fingerprint, receiving group, notification payload, acknowledgement time, opened runbook, and recovery metrics. Never generate test load or deliberately hold locks in production without an approved test plan.

## 13. Common mistakes

- **Simply increasing pool size on timeouts:** can push total connections past database limits. First determine where connections are held and whether the database has headroom.
- **Looking only at active connections:** misses application-side acquisition wait and database-side idle-in-transaction sessions.
- **Treating query duration as lock wait:** queries can be slow due to I/O or plans; lock-waiting sessions must be identified separately via wait events and blocker graphs.
- **Killing sessions using stale PIDs:** the session may have ended or the PID may have been reused. Re-verify identity, transaction, and impact right before acting.
- **Adding workers to clear backlog without checking DB capacity:** higher concurrency can worsen pool, lock, and I/O contention.
- **Running EXPLAIN ANALYZE carelessly:** it executes the query; write queries or heavy queries can create real impact.
- **Setting rigid thresholds across all workloads:** batch jobs, interactive requests, and reporting queries have different SLAs.
- **Overly broad grouping or overly aggressive inhibition:** can mask independently affected services or user journeys.
- **Not checking data state after mitigation:** releasing locks or retrying jobs can cause duplicate processing if idempotency is missing.
- **Not testing telemetry loss:** an exporter failure can make alerts vanish while database health remains unknown.

## 14. On-call checklist

### When a pool shows signs of exhaustion

- [ ] Identified the exact affected service, database, and pool instance.
- [ ] Checked in-use, idle, max, pending, acquisition p95/p99, and timeout rate.
- [ ] Calculated total connection potential across all replicas and worker groups.
- [ ] Separated pool wait from query execution and transaction duration.
- [ ] Checked database headroom before proposing pool or worker increases.
- [ ] Concurrency reduction steps have clear scope, owner, and recovery criteria.

### When lock wait is sustained

- [ ] Identified waiter count, wait duration, and affected workloads.
- [ ] Found the blocker and checked transaction age/state.
- [ ] Verified the owner and purpose of the transaction.
- [ ] Assessed rollback, consistency, and risk before cancel/terminate.
- [ ] Checked lock wait, queue age, and job retries after the action.

### When a query causes a bottleneck

- [ ] Identified the query fingerprint and owning workload.
- [ ] Checked latency, calls, total time, I/O, temp spill, and locks.
- [ ] Checked query plans and recent changes using safe methods.
- [ ] Assessed concurrency and the impact of index/query changes.
- [ ] Created an owned follow-up to fix root cause and add regression tests.

### When closing the incident

- [ ] SLOs/SLAs, completion rates, and backlogs have returned to acceptable levels.
- [ ] No unexplained blockers or abnormal sessions remain.
- [ ] Data state and safe job rerun capability have been verified.
- [ ] Alerts, grouping, inhibition, routing, and runbooks have been updated if needed.
- [ ] An owner and due date exist for preventive follow-ups.

## 15. Self-check

**Scenario A:** pool utilization reaches 95%, yet there are zero waiters, acquisition p95 is normal, and job throughput is stable. Should you page immediately?

Expected answer: do not page based solely on utilization. Monitor headroom and trends; a warning may fit if the level persists or climbs rapidly. Page when waiters/timeouts appear or SLOs/SLAs are impacted.

**Scenario B:** many sessions are waiting on locks, all blocked by a single `idle in transaction` session. Should you increase the pool so other jobs have more connections?

Expected answer: no. Increasing the pool does not release locks and can increase the number of waiters. Verify the blocker, transaction owner, and rollback impact, and act per the runbook.

**Scenario C:** one reporting query runs for 40 seconds once per hour; another query runs in 150 ms yet is called thousands of times per minute. Which query should be investigated first?

Expected answer: compare total time consumed, resources, locks, and impact scope. The short, high-frequency query may consume far greater total resources; the long query still takes priority if it holds locks or threatens an SLA.

**Scenario D:** the lock-wait alert resolves after the blocker disappears, yet queue age still exceeds the SLA. Can the incident be closed?

Expected answer: not yet. Verify that jobs have resumed, the backlog is draining, and data is consistent. Alert resolution only confirms the lock-wait condition is no longer true at that moment.

## Conclusion

Connection pool exhaustion, long-held locks, and bottleneck queries are often intertwined, yet represent distinct waiting points. On-call engineers must separate pool wait time, lock wait time, query execution time, and transaction duration, then connect them to throughput, backlog, and SLOs. Good alerts pair technical signals with real impact, route to the right team, and link to safe runbooks. When mitigating, verify results via job completion and data consistency, then continue investigating to prevent recurrence.
