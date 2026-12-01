# Alerting by User Symptoms and Saturation Thresholds

A database system can run at high CPU while users still receive fast responses; conversely, CPU may be moderate while users are already hitting timeouts due to an exhausted connection pool, lock waits, storage latency, or a lagging replica. Therefore, performance operations alerting should not rely on a single standalone resource threshold. Start from what users are experiencing, then use resource signals to explain, forecast, and isolate the cause.

In DATABASE_PERFORMANCE operations, good alerts must answer three questions: to what extent are users affected, which limit is the system approaching, and what should the on-call engineer do next. p95/p99 latency, error rate, throughput, and data freshness describe impact. CPU, I/O, memory, connection pool, locks, worker queues, and replication lag describe saturation. Thresholds need to be calibrated against baselines and SLOs, with sustained durations, hysteresis, and runbook links to reduce alert noise.

This lesson covers how to choose user-facing SLIs/SLOs, design symptom and cause alerts, determine saturation thresholds, use multi-window time ranges and burn rates, classify severity levels, monitor database resources, write actionable alert rules, and validate them through drills.

## 1. Starting from User Experience

A resource dashboard may report that the database is at 85% CPU, yet that figure alone does not indicate whether the service is experiencing an incident. If throughput is steady and latency remains within target, high CPU may reflect efficient utilization. Conversely, low CPU does not prove system health if requests are waiting on connections, locks, or the network.

Define metrics that reflect direct impact:

- **Latency:** the time a user waits for an operation to complete, typically tracked at p50, p95, and p99.
- **Error rate:** the proportion of requests or transactions that fail, time out, or return invalid results.
- **Throughput:** the number of requests, transactions, or business queries completed per unit of time.
- **Freshness:** the staleness of data read by users, especially when reading from replicas or materialized views.
- **Availability:** the proportion of critical operations that complete successfully during the measurement window.

Not every application needs all of the SLIs above. Choose metrics tied to critical business journeys. For example, an order lookup page needs latency and availability; an analytics dashboard needs freshness and report completion time; a payment write service needs commit success rate and confirmation latency.

### 1.1. SLI, SLO, and SLA

- **SLI (Service Level Indicator):** a measurement of service quality, such as the proportion of successful requests or the proportion of requests with latency under 300 ms.
- **SLO (Service Level Objective):** an internal target for an SLI over a time window, such as 99.9% of order read requests completing within 500 ms over 30 days.
- **SLA (Service Level Agreement):** a formal commitment to customers or stakeholders, potentially with clauses and penalties if missed.

Alerts should be designed primarily around SLOs and impact severity. CPU, memory, or connection thresholds are supporting signals, not replacements for service objectives.

### 1.2. Choosing the Right Denominator

Error rate must have a clear denominator:

\[
Error\ Rate=\frac{Failed\ Requests}{Total\ Requests}
\]

Do not mix health checks, internal requests, and business operations if they carry different meanings. Also distinguish client-canceled requests from server errors, database timeouts, and expected business errors.

When traffic is near zero, error rate can fluctuate wildly. One failed request out of one produces a 100% error rate yet may not warrant paging on-call. You can combine absolute error counts, error ratio, and availability signals for critical operations.

## 2. Symptom-Based vs. Cause-Based Alerts

The two alert groups serve distinct purposes:

| Type | Examples | Purpose |
|---|---|---|
| Symptom | p99 breaches SLO, rising error rate, excessive staleness | Confirm users are impacted |
| Saturation | Rising pool pending, high I/O latency, full worker queue | Detect resources near or at capacity |
| Cause | Long blocking chain, CPU quota throttling, failing storage volume | Aid root-cause isolation and action selection |
| Predictive (capacity) | Log space at 15% remaining, steadily growing backlog | Provide lead time before an incident occurs |

A symptom alert typically carries higher priority because it reflects user impact. Cause alerts help the responder know where to look. Predictive alerts need clear lead time and concrete actions; otherwise they easily turn into ignored background noise.

### 2.1. Example: High CPU Without User Impact

The database sustains 90% CPU during reporting hours, yet API p95 latency still meets its SLO, error rate is low, and throughput is steady. This may be a CPU-efficient workload. Monitor it and evaluate headroom, rather than necessarily paging on-call merely because CPU crossed a fixed number.

### 2.2. Example: Low CPU While Requests Time Out

An application pool has 40 connections and all 40 are checked out. Several transactions are waiting on an external service; new requests wait on the pool for 2 seconds and time out. Database CPU is only 25% because most sessions are not executing SQL. Pool pending and request latency alerts detect this far better than a CPU threshold.

## 3. Designing User-Facing SLIs

SLIs must accurately reflect business operations and be measured where the entire wait time is visible.

### 3.1. Latency

Measure from the moment a request arrives until the application returns a response, not just server-side SQL execution. If measuring SQL separately, still maintain an application-layer SLI to catch pool waits, network latency, and post-query processing.

Useful percentiles:

- p50: the experience of a request in the middle of the distribution.
- p95: most requests fall below this level, useful for spotting widespread degradation.
- p99: tail latency, sensitive to slow outliers or transient queueing.

Do not average percentiles across multiple instances to create a system-wide percentile. Compute percentiles from properly aggregated histograms/latency buckets or appropriate event data.

### 3.2. Error Rate and Timeouts

Classify errors at least into:

- Connection acquisition timeouts.
- Query/statement timeouts.
- Lock wait timeouts or deadlock victims.
- Connection resets/refused.
- Database unavailable/failover.
- Application errors or business validation errors.

An aggregate error rate shows impact but is insufficient for diagnosis. Use error codes or cardinality-controlled labels; do not attach raw SQL, user IDs, or request IDs as metric labels because that causes cardinality explosion.

### 3.3. Throughput

Track completed business transactions per second, not just SQL statements sent. One request may issue many queries; one batch query may process thousands of rows. Choose a unit reflecting useful work.

Falling throughput paired with rising latency is usually a sign of saturation. However, falling throughput can also result from lower traffic; compare it against arrival rate or incoming request volume.

### 3.4. Freshness

For data read from replicas or summaries, measure the gap between when a source change commits and when that change becomes readable at the target. You can use a source watermark, log position, or business timestamp.

Freshness alerts should align with product requirements. Five seconds of replica lag may be acceptable for an aggregate dashboard but unacceptable for a screen requiring read-after-write.

## 4. SLOs and Error Budgets

Suppose the availability SLO is 99.9% over 30 days. The error budget is the fraction of requests that can fail while still meeting the target:

\[
Error\ Budget=1-SLO
\]

With a 99.9% SLO, the error budget is 0.1% of total requests in the evaluation window. If the system burns budget faster than the allowed rate, prioritize reliability and reduce risky changes.

### 4.1. Burn Rate

Burn rate indicates how fast the error budget is being consumed relative to the sustainable rate:

\[
Burn\ Rate=\frac{Observed\ Error\ Ratio}{Allowed\ Error\ Ratio}
\]

If the SLO allows a 0.1% error ratio and you observe 1% errors in a window, the burn rate is 10. If sustained, the budget will exhaust 10 times faster than the target pace.

Burn rate is more useful than an absolute error threshold when traffic fluctuates, because it ties directly to the SLO. Choose an appropriate time window and minimum request volume to avoid alerting on tiny samples.

### 4.2. Multi-Window Alerts

A rule can require a high burn rate in a short window while also remaining elevated in a longer window. This detects incidents quickly while avoiding pages from brief multi-second spikes.

Conceptual example:

~~~text
PAGE when:
  burn_rate_5m > high_threshold
  AND burn_rate_1h > confirmation_threshold
~~~

Thresholds must be derived from the SLO, response time, and traffic volume. Do not copy numbers from another system without understanding the windows and error budget.

## 5. What Are Saturation Thresholds?

Saturation occurs when a resource or queue approaches its sustainable processing limit. Symptoms usually appear not just as high utilization, but also as growing queues, waits, or latency.

Database resources to observe:

- CPU capacity and runnable queue.
- Connection pool and server session capacity.
- Data I/O and log I/O.
- Memory, buffer cache, memory grants, and temporary spills.
- Locks/latches and transaction duration.
- Worker/process/thread capacity.
- Network throughput, RTT, and connection establishment.
- Log storage, WAL/redo retention, and replication backlog.
- Disk capacity and growth rate.

### 5.1. Utilization and Queues

Utilization shows the percentage of resource capacity in use. Queues show work waiting. When utilization rises while queues and latency remain flat, the system may still have headroom. When sustained high utilization coincides with growing queues, saturation risk is clear.

Examples:

- 85% CPU with a low runnable queue and stable latency: may still be healthy.
- 65% CPU with one saturated core and rising query latency: aggregate CPU hides a hotspot.
- Low storage throughput with high read latency: may indicate random I/O or an IOPS-throttled volume.
- 100% pool utilization with rising pending requests: the pool has become a queue.

### 5.2. Thresholds Must Reflect Actual Capacity

An 80% CPU threshold does not mean the same thing on every system. A database with CPU-bound workloads and brief bursts might run normally at 90%; another needs ample headroom for checkpoints or peak traffic.

Identify the saturation knee through load testing and production history: the load level where increasing concurrency no longer yields proportional throughput increases, while latency or queueing begins to climb rapidly.

## 6. Static, Dynamic, and Baseline-Based Thresholds

### 6.1. Static Thresholds

A static threshold is a fixed value, such as disk free below 10% or connection pool pending greater than 20 for 5 minutes.

Advantages:

- Easy to understand and verify.
- Well-suited for hard limits like disk space, max connections, or replication retention.
- Easy to reference in runbooks.

Limitations:

- Does not reflect seasonality or scale changes.
- May trigger during normal peak hours.
- May miss relative degradation when the baseline shifts.

### 6.2. Dynamic Thresholds

Dynamic thresholds compare a metric against a baseline by hour of day, day of week, or historical distribution—for example, queries per minute exceeding 3 standard deviations above normal for that time slot.

The advantage is adapting to seasonality. The limitation is that baselines can mistakenly learn a degraded period as normal, sparse data makes models unstable, or prolonged special events become normalized.

### 6.3. Combining Thresholds

In practice, you can combine:

- Hard limits for non-negotiable boundaries such as disk exhaustion.
- Relative thresholds for deviations from baseline.
- User-facing SLO alerts for impact.
- Queue/latency thresholds to confirm saturation.

For example, a CPU alert only pages when high CPU persists alongside rising request latency or runnable queue depth. If CPU is high while SLOs remain met, create a capacity ticket or dashboard signal instead of paging.

## 7. Hysteresis, Duration, and Flapping Prevention

Metrics can oscillate around a threshold. If an alert repeatedly fires and resolves, on-call receives noisy notifications without stable remediation.

### 7.1. Pending Duration

Require a condition to hold for a sustained period before firing. For instance, pool pending must exceed the threshold continuously for 3 minutes before paging.

Too short a duration causes false positives from spikes; too long delays detection. Choose based on how fast an incident causes harm and your response time.

### 7.2. Hysteresis

Hysteresis uses separate firing and recovery thresholds:

- Fire alert when the metric exceeds 90%.
- Clear only when the metric drops below 80% and stays steady for a period.

These two numbers are examples only. The goal is to avoid rapid toggling when a metric hovers near the threshold.

### 7.3. Cooldown and Deduplication

Cooldown limits repeated notifications for the same event within a short interval. Deduplication groups multiple alerts sharing the same root cause or service into a single incident.

Do not use cooldown to mask a new incident. Distinguish repeated notifications for an ongoing incident from a recurrence after the system had recovered.

## 8. CPU and Worker Saturation Alerts

CPU must be observed across host, VM/container, and DBMS layers.

Metrics to include:

- Per-core and host-wide CPU utilization.
- Runnable queue or scheduler queue.
- Container CPU throttled time.
- VM CPU ready/steal if available.
- DB process CPU and top query CPU.
- Worker availability and active worker count.
- Parallel query workers planned/launched and imbalance.

### 8.1. Meaningful Alerts

A solid CPU saturation alert should combine:

- Sustained high CPU or quota utilization.
- Rising runnable queue or throttling.
- Degrading user-facing latency/throughput or low remaining headroom.

If CPU is high with no queueing, throttling, or user impact, classify it as a capacity warning rather than an urgent page.

### 8.2. Example Prometheus Alert Rule

~~~yaml
groups:
  - name: database-capacity
    rules:
      - alert: DatabaseCpuSaturation
        expr: |
          avg by (cluster) (
            rate(node_cpu_seconds_total{mode="idle"}[5m])
          ) < 0.15
          and on (cluster)
          database_runnable_tasks > 4
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Database CPU capacity is saturated"
          description: "CPU idle is low and runnable work is queued."
~~~

This is an illustrative example. The `database_runnable_tasks` metric and `cluster` label must be provided by your exporter; `node_cpu_seconds_total` must be interpreted properly by core count and topology. Fixed runnable thresholds must be tuned to available CPU cores.

## 9. Connection Pool and Session Capacity Alerts

The connection pool is a critical queue between the application and the database. Metrics to track:

- Total/max connections.
- Active/in-use connections.
- Idle connections.
- Pending/acquire queue.
- Acquire wait p95/p99.
- Acquire timeout count.
- Connection creation rate.
- Checkout duration.
- Leak detection and transaction age.

### 9.1. Pool Saturation Alerts

Strong signals:

- Active connections near max.
- Pending requests greater than 0 and sustained.
- Acquire wait exceeding its share of the request latency budget.
- Increasing timeouts.

A pool at 100% active for a few seconds does not necessarily warrant paging if there are no pending requests and latency meets SLOs. An 80% active pool with steadily growing pending requests can be more severe if requests are queueing.

### 9.2. Total Pool Capacity Across Replicas

Do not look only at per-process pools. Total potential connections:

\[
C_{total}=\sum_{i=1}^{N}PoolMax_i+C_{jobs}+C_{ops}+C_{other}
\]

Autoscaling, rolling deployments, and multiple services sharing a database can push total pools beyond the connection budget even when each individual instance is below its max. Alerts should compare total server connections and total pool capacity against a safe connection budget.

### 9.3. Alert Example

~~~yaml
groups:
  - name: application-db-pool
    rules:
      - alert: DatabasePoolQueueGrowing
        expr: |
          sum by (service) (db_pool_pending_requests) > 5
          and
          histogram_quantile(
            0.95,
            sum by (service, le) (rate(db_pool_acquire_seconds_bucket[5m]))
          ) > 0.2
        for: 3m
        labels:
          severity: page
        annotations:
          summary: "Requests are waiting for database connections"
          description: "Pool queue and acquire latency exceed the service budget."
~~~

Metric names are examples. Verify histogram buckets, second units, labels, and how the exporter records pending requests. You can add error rate or request latency conditions to confirm impact.

## 10. Data I/O and Log I/O Alerts

Data I/O and log I/O have different characteristics:

- Data I/O typically involves page reads/writes, checkpoints, and the buffer cache.
- Log I/O involves WAL/redo/transaction logs, commit durability, and replication.

Metrics to track:

- Read/write latency per volume.
- IOPS, throughput, and queue depth.
- Physical reads and bytes read by query.
- Buffer/cache hit ratio alongside absolute read volume.
- Log flush latency and log bytes/second.
- Checkpoint duration and write pressure.
- Log space or WAL retention.

### 10.1. Do Not Alert on Cache Hit Ratio Alone

A high cache hit ratio can hide massive absolute I/O volume. A drop in cache hit ratio can also be normal when workloads shift to scans. Inspect physical reads, latency, and query impact together.

### 10.2. Log Flush Alerts

Rising commit latency paired with rising log flush latency and falling transaction throughput can indicate that the log device or synchronous replication is the bottleneck. If log generation rises while flush latency remains stable and replicas keep up, it may simply be high write load.

### 10.3. Disk Capacity

Remaining capacity is an essential predictive alert:

- Low free space.
- WAL/redo/temp/log growth rate.
- Projected time until full.
- Replication slots or archives retaining logs.

Estimating remaining time:

\[
TimeToFull\approx\frac{FreeSpace}{GrowthRate}
\]

Growth rate must be calculated over an appropriate window and account for peaks. If logs grow at 10 GB/hour with 20 GB remaining, theoretical time-to-full is about 2 hours; leave a safety margin because growth rates can accelerate.

## 11. Memory Pressure and Temp Spill Alerts

Do not monitor memory utilization alone. Check:

- Available memory and swap activity.
- Buffer pool/cache pressure.
- Memory grants pending or query memory queues.
- Sort/hash spills.
- Tempdb/temp file usage.
- Per-query memory consumption.
- OOM kills or DB process memory limits.

A DBMS may intentionally use most of RAM for its buffer cache; high memory utilization is not automatically an incident. Alerts should be based on memory pressure, paging, grant waits, spills, or OOM risk.

Example:

~~~text
WARNING when:
  memory grant queue grows continuously
  OR temp spill bytes exceed baseline multiple times
  AND query latency is trending upward

PAGE when:
  system is near OOM or swap/thrashing impacts service
~~~

For SQL Server, inspect memory grants and tempdb spills; for PostgreSQL, inspect temp files/`temp_bytes`; for MySQL, inspect buffer pool and temporary table/disk activity; for Oracle, inspect PGA workareas and TEMP usage. Metric names and observability depend on version, configuration, and permissions.

## 12. Lock, Blocking, and Long-Transaction Alerts

Lock waits are a direct signal of contention. Required metrics:

- Number of blocked sessions.
- Total and p95 lock wait duration.
- Blocking chain depth.
- Blocker transaction age.
- Deadlock count/rate.
- Idle-in-transaction sessions.
- Long-running transaction count.
- Lock timeout and deadlock victim rates.

### 12.1. Impact-Based Alerts

A single deadlock may be safely retried by the application without breaching SLOs. However, a rapidly rising deadlock rate or a blocker holding locks for minutes can impact many requests.

Prioritize paging when:

- Many critical requests are blocked.
- Lock wait exceeds the latency budget.
- Blocking chains lengthen.
- Deadlocks/timeouts rise alongside error rate.
- Long transactions pin snapshots or create cleanup pressure.

### 12.2. Distinguishing Blockers from Victims

Alerts should include blocker session ID, database, application name, transaction age, object/resource, and query sample when possible. Do not merely report "50 sessions waiting on locks" without identifying the root blocker.

Never automatically kill a blocker based solely on transaction age. A long transaction may be a migration or legitimate job; require a runbook check to verify the owner and rollback impact.

## 13. Replication Lag and Freshness Alerts

For systems with replicas, separate:

- Send/transport lag: logs not yet transferred.
- Receive/flush lag: received by the replica but not yet durably flushed.
- Apply/replay lag: received but not yet finished applying.
- User-visible freshness: whether business changes are readable where the application queries.

A single aggregate "replication lag" number can hide where the backlog sits. Alerts need to know which stage is queueing.

### 13.1. Freshness SLO Alerts

Examples:

- Dashboards tolerate data up to 5 minutes stale.
- Order status lookup tolerates at most 2 seconds of lag.
- Read-after-write must read from primary or use a consistency token.

Set thresholds per these requirements. Do not page for 10 seconds of lag if all consumers tolerate 1 minute; conversely, do not dismiss 2 seconds of lag if the business requires immediate visibility.

### 13.2. Steadily Growing Backlogs

A replica with 30 seconds of lag whose backlog is shrinking may soon catch up. A replica with 10 seconds of lag whose backlog is growing rapidly may soon breach its SLO. Track current value, rate of change, and catch-up capacity.

### 13.3. Disk/WAL Retention

Replication slots, archives, or slow standbys can retain WAL/redo and cause log storage to grow. Alert on both lag and retained disk usage. Alerting only on lag can miss disk-full risks; alerting only on disk makes it hard to identify which consumer is holding logs.

## 14. Time-Based Thresholds and Forecasting

A static threshold is not always enough. Some metrics require trend inspection:

- Rapidly shrinking disk free space.
- Continuously growing WAL/redo backlog.
- Queue length with a positive slope.
- Connection usage rising with autoscaling.
- Query latency increasing with concurrent requests.
- Replica apply rate falling below log generation rate.

### 14.1. Rate of Change

Measure the rate of change:

\[
Slope=\frac{Metric_{t2}-Metric_{t1}}{t2-t1}
\]

If a queue grows by 1,000 records/minute for 10 consecutive minutes, a predictive alert can fire before the queue hits its limit. However, slope calculations must smooth out noise and check whether consumption rate is rising proportionally.

### 14.2. Time-to-Exhaustion

For bounded resources like disk or connection budgets, estimate time to threshold:

\[
TTE=\frac{Capacity-CurrentUsage}{GrowthRate}
\]

Compute this only when growth rate is positive and reasonably stable. If growth rate fluctuates sharply, use a high percentile or conservative forecast model and state assumptions clearly.

## 15. Severity and Routing

Not every alert warrants waking someone up.

| Level | Meaning | Examples | Action |
|---|---|---|---|
| Critical/Page | Severe user impact or imminent risk of service outage | Rapid SLO burn, database unavailable, disk filling shortly | Wake on-call, open incident |
| Warning | Sustained saturation or shrinking headroom without major impact yet | High CPU/IO queue, pool near max without timeouts | Alert owning team, investigate during business hours |
| Ticket/Info | Trends or optimization opportunities | Slight query cost rise, long-term storage growth forecast | Create capacity/performance ticket |

Severity must reflect impact, remaining lead time, and actionability. A critical alert should never just say "CPU 95%"; it must state which service is affected, which metric breached its SLO, for how long, and where the runbook is.

### 15.1. Ownership-Based Routing

Route alerts to the team able to act:

- Application team: pool exhaustion, connection leaks, request timeouts.
- Database team: blocking, query regressions, storage, checkpoints.
- Platform team: VM scheduling, CPU quotas, disk/network.
- Data platform team: refresh backlogs, replication/freshness, ETL.

An incident may require multiple teams, but one incident owner must coordinate to prevent multiple teams from making uncoordinated configuration changes simultaneously.

## 16. Alerts Must Be Actionable

A useful alert should contain:

- Service/database name and environment.
- Symptom or saturated resource.
- Current value, threshold, trend, and sustained duration.
- Affected SLI/SLO if applicable.
- Related query fingerprint, pool, or node when identified.
- Dashboard and runbook links.
- First safe action.
- Owner/team and severity.

Example alert payload:

~~~text
Alert: Order API database pool saturation
Severity: Page
Impact: p99 request latency > 1.2 s for 8 minutes
Pool: 48/50 active; 17 requests pending
Acquire p95: 420 ms
Database: CPU 42%; active sessions 31
Likely direction: connections are being held longer than SQL execution
Next checks:
  1. Open request traces and checkout-duration panel
  2. Find long transactions / idle-in-transaction sessions
  3. Inspect remote dependency latency for affected endpoints
Runbook: database/pool-saturation
~~~

This example shows the pool is saturated while database CPU is moderate; the first investigation path is connection hold duration and transactions, not scaling CPU.

## 17. Example SLO Alert Rules

A conceptual Prometheus rule:

~~~yaml
groups:
  - name: order-api-slo
    rules:
      - alert: OrderApiHighErrorRate
        expr: |
          (
            sum(rate(http_requests_total{
              service="order-api",
              status=~"5.."
            }[5m]))
            /
            sum(rate(http_requests_total{
              service="order-api"
            }[5m]))
          ) > 0.01
        for: 5m
        labels:
          severity: page
        annotations:
          summary: "Order API error ratio is above 1%"
          description: "Check database, dependency and application errors."
~~~

This is a simplified example. In production, handle zero denominators, exclude out-of-scope SLI traffic, group labels properly by service/region, and combine with multi-window burn rates. A 1% threshold is not a universal standard; derive it from your SLO.

Example histogram latency alert:

~~~yaml
- alert: OrderApiP95LatencyHigh
  expr: |
    histogram_quantile(
      0.95,
      sum by (le, service) (
        rate(http_request_duration_seconds_bucket{
          service="order-api"
        }[5m])
      )
    ) > 0.5
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Order API p95 latency exceeds 500 ms"
~~~

Histograms must be instrumented consistently across all instances. If request volume is very low, percentiles can be unstable; combine with a traffic threshold or SLO event count.

## 18. Example Saturation Threshold Alerts

### 18.1. Connection Pool

~~~yaml
- alert: DbPoolAcquireTimeouts
  expr: sum by (service) (rate(db_pool_acquire_timeout_total[5m])) > 0
  for: 2m
  labels:
    severity: page
  annotations:
    summary: "Database pool acquire timeouts are occurring"
    description: "Inspect pool queue, checkout duration and database sessions."
~~~

Do not page simply because an old cumulative counter is greater than 0; use `rate` or `increase` over an appropriate window. If an isolated timeout is acceptable, set a count/rate threshold and require SLO impact.

### 18.2. Replication Apply Lag

~~~yaml
- alert: ReplicaApplyLagHigh
  expr: database_replica_apply_lag_seconds > 60
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Replica apply lag exceeds freshness budget"
    description: "Check log generation rate, apply throughput and replica resources."
~~~

`database_replica_apply_lag_seconds` is a hypothetical exporter metric. Verify it measures apply lag rather than send lag or another estimate. A 60-second threshold is only appropriate if the freshness SLO allows it.

### 18.3. Disk Exhaustion

~~~yaml
- alert: DatabaseVolumeLowSpace
  expr: database_volume_free_bytes / database_volume_size_bytes < 0.10
  for: 5m
  labels:
    severity: page
  annotations:
    summary: "Database volume free space is below 10%"
    description: "Check data, log, temp and retained replication files."
~~~

In practice, alert on both percentage and absolute capacity, because a large volume may still have many GB left at 5%, whereas a small volume can run out of space even at 20%. Time-to-full forecasting is more useful when growth rate is steady.

## 19. Metrics and Data Sources by DBMS

Actual metric names depend on the exporter, version, and deployment. The table below outlines data categories to collect.

| DBMS | Session/query | Wait/lock | I/O/log/replication |
|---|---|---|---|
| PostgreSQL | pg_stat_activity, pg_stat_statements | pg_locks, wait_event | pg_stat_io (supported versions), pg_stat_wal, pg_stat_replication, replication slots |
| MySQL | Performance Schema statement digest, process list | InnoDB status, Performance Schema waits/locks | InnoDB metrics, redo/binlog status, replica applier status |
| SQL Server | Query Store, sys.dm_exec_requests, sessions | wait stats, lock DMVs, Extended Events | file I/O DMVs, transaction log, availability group queues |
| Oracle | V$SESSION, V$SQL, SQL Monitor | V$SESSION wait/blocking, system/session events | file statistics, redo/archive, Data Guard transport/apply views |

Do not expose the entire database catalog directly to every dashboard or user. Use exporters/collectors with least privilege, limit query frequency, and avoid high-cardinality metric labels.

## 20. PostgreSQL-Specific Alerting

Signals worth monitoring:

- `pg_stat_activity`: active sessions, idle in transaction, and wait events.
- `pg_stat_statements`: query calls, total/mean time, and block reads/hits.
- `pg_locks`: lock waits and blockers.
- `pg_stat_database`: transactions, deadlocks, temp files, and block activity.
- `pg_stat_io`/`pg_stat_wal`: I/O and WAL metrics depending on version.
- `pg_stat_replication`: write/flush/replay positions and lag.
- `pg_replication_slots`: WAL retention caused by slots.
- `pg_database_size`/`pg_relation_size`: storage growth.

Alerts must compute deltas for cumulative counters and account for counter resets on restart. For replication, monitor both LSN distance and WAL generation/apply rates, not just a single lag field.

Some states are normal briefly. For example, autovacuum running is not inherently an incident; alert when long transactions, dead tuples/bloat, I/O, or latency show real impact.

## 21. MySQL-Specific Alerting

Signals:

- `Threads_connected` and `Threads_running`.
- Connection errors and aborted connections.
- Performance Schema statement digests.
- InnoDB row lock waits, deadlocks, and history list length.
- Buffer pool reads and page flushing.
- Redo log capacity/pressure and binlog growth.
- Replica receiver/applier status and queues.
- Temp tables to disk and sort merge passes.

High `Threads_connected` with low `Threads_running` may simply mean many idle sessions. High `Threads_running` alongside rising CPU/run queue or lock waits may indicate excessive concurrency.

`Seconds_Behind_Source` should not be the sole signal for replication freshness. Inspect applier status, relay logs, and log positions according to version/configuration.

## 22. SQL Server-Specific Alerting

Signals:

- Query Store runtime stats and plan changes.
- `sys.dm_exec_requests`, sessions, and worker availability.
- Wait statistics by delta.
- Blocking/deadlocks from Extended Events.
- Memory grants pending and query spills.
- Tempdb usage and contention.
- Transaction log usage, log reuse wait, and log backups.
- Availability group log send queue and redo queue.

`CXPACKET`/`CXCONSUMER`, `PAGEIOLATCH`, `WRITELOG`, `RESOURCE_SEMAPHORE`, or `LCK_M_*` are example waits that require context. Never page merely because a wait type appears; verify which window it increased in and whether it correlates with SLO impact.

## 23. Oracle-Specific Alerting

Signals:

- Active sessions and wait classes via `V$SESSION`.
- SQL elapsed/CPU/buffer gets in `V$SQL`.
- Blocking sessions and row locks.
- PGA workareas, TEMP usage, and sort/hash spills.
- Redo generation and log switch frequency.
- Tablespace/datafile free space.
- Data Guard transport lag and apply lag.
- Resource Manager consumer group pressure.

ASH, AWR, and SQL Monitor can provide historical/detailed diagnostics, though permissions and usage terms depend on version, edition, and licensing. Do not assume every environment has identical features enabled.

## 24. Alert Fatigue and Alert Quality Management

Alert fatigue occurs when on-call engineers receive too many non-actionable alerts. Consequently, critical alerts risk being missed.

Reduce alert fatigue by:

- Ensuring every alert has an owner and an action.
- Using symptom alerts to confirm impact and cause alerts to guide investigation.
- Grouping alerts by incident and deduplicating.
- Using sensible pending durations, hysteresis, and cooldowns.
- Paging only when an out-of-hours response is required.
- Routing long-term capacity trends to tickets instead of pages.
- Eliminating high-cardinality metrics and unstable labels.
- Using time-bounded silences during planned maintenance with an owner and reason.
- Reviewing alerts that never lead to action or miss real incidents.

Never silence an alert merely because it fires frequently. Fix the threshold, metric, or underlying system generating the noise.

## 25. Runbooks Linked to Every Alert Type

An alert without a runbook forces the on-call engineer to rediscover context during an outage. A runbook should cover:

1. Metric meaning and calculation.
2. Affected services, databases, and workloads.
3. Dashboards and safe observation queries.
4. Normal thresholds and how to compare against baseline.
5. Common root causes.
6. Steps to distinguish between causes.
7. Available mitigation actions.
8. Side effects/risks of each action.
9. How to verify recovery.
10. Escalation criteria and owner.

Example pool saturation runbook:

~~~text
1. Confirm whether API p95/error rate breached the SLO.
2. Inspect pool active/max, pending, and acquire wait.
3. Compare DB active sessions, CPU, and I/O.
4. Find long transactions, idle-in-transaction sessions, and connection checkout duration.
5. Check remote dependency latency and request traces.
6. If the DB is saturated: throttle admission/concurrency per policy.
7. If the app holds connections too long: shrink transaction scope or fix leaks with the owner.
8. Verify pending/acquire wait and API p95 drop.
9. Monitor through one peak cycle before closing the incident.
~~~

Runbooks should not instruct automated session kills, database restarts, or `max_connections` increases without verification conditions and proper operational approval.

## 26. Testing Alerts Before Production

Alert rules must be tested as part of the system:

- Replay historical metrics to verify alerts fire and resolve at the right times.
- Run controlled load tests to hit CPU, pool, I/O, or lock thresholds.
- Inject synthetic errors in staging to verify SLO alerts.
- Test missing metrics, exporter downtime, and scrape gaps.
- Verify label grouping, routing, deduplication, and notifications.
- Confirm runbook, dashboard, and owner links work.
- Verify alerts do not fire on brief spikes within allowed limits.

### 26.1. Scenario-Based Alert Testing

| Scenario | Expected Outcome |
|---|---|
| Brief CPU spike, normal SLO | Do not page; optionally record metric |
| Sustained high CPU and rising p99 | Alert according to impact severity |
| Pool full without pending requests | Not necessarily a page |
| Pool pending and rising acquire wait | Fire pool saturation alert |
| Replica lag rising but still under freshness SLO | Warning or no page per policy |
| Replica lag continuously breaches freshness SLO | Fire freshness alert |
| Short disk time-to-full | Page before space runs out |
| Exporter drops metrics | Fire telemetry missing alert |
| Announced maintenance deployment | Time-bounded silence per procedure |

## 27. Missing Telemetry Is Also a Risk

No metrics does not mean the system is healthy. If an exporter stops scraping, dashboards may show gaps or stale values.

Monitor:

- Scrape success and scrape duration.
- Last sample timestamp.
- Exporter process health.
- Metric freshness.
- Missing series for databases/nodes/services.
- Clock skew across applications, databases, and monitoring.

Set up dedicated alerts for the monitoring pipeline. When data is missing, alerts must clearly state "unobservable" rather than showing 0 and giving a false sense of health.

## 28. End-to-End Alert Design Workflow

1. **Select business journeys.** Identify critical user operations and SLOs.
2. **Define SLIs.** Choose latency, errors, throughput, availability, or freshness with clear denominators.
3. **Establish error budgets.** Calculate allowed error ratios and evaluation windows.
4. **Find the saturation knee.** Benchmark concurrency and resources to locate where queues/latency begin climbing.
5. **Choose cause metrics.** CPU, pool, I/O, memory, locks, workers, logs, replication, and disk.
6. **Set thresholds and durations.** Apply appropriate hard limits, baselines, multi-windows, and hysteresis.
7. **Assign severity.** Page for severe user impact or imminent risk; warning/ticket for headroom and capacity.
8. **Design alert payloads.** Include values, thresholds, trends, service, owner, dashboard, and runbook.
9. **Configure routing/dedup.** Group alerts for the same incident and avoid duplicate notifications.
10. **Test.** Historical replay, fault injection, and staging load tests.
11. **Review post-rollout.** Measure false positives, missed incidents, time to detect, and time to mitigate.
12. **Calibrate periodically.** Update when workload, topology, SLOs, or capacity change.

## 29. Common Mistakes

- **Paging solely on high CPU.** CPU utilization does not directly prove users are impacted.
- **Alerting only on symptoms without diagnostic signals.** On-call knows the system is slow but does not know where to start.
- **Alerting only on resources without tracking SLOs.** Can miss pool waits, locks, or application errors when CPU is low.
- **Using averages instead of percentiles.** Tail latency can degrade severely while averages barely move.
- **Ignoring low traffic.** One error out of one request yields a 100% error rate.
- **Static thresholds without baselines.** Easily fires during normal peak traffic or misses relative degradation.
- **Omitting duration/hysteresis.** Alerts flap around the threshold.
- **Using cumulative counters as rates.** Large values may merely reflect long uptime.
- **Using replica lag metrics with unclear semantics.** Send lag, receive lag, and apply lag are not the same.
- **Not summing pools across all replicas.** Autoscaling can exceed the connection budget.
- **Not alerting on missing telemetry.** A dead exporter can be mistaken for a zero metric.
- **Alerts without owners/runbooks.** Responders do not know who owns it or the next steps.
- **Indefinite silences.** Critical alerts can remain hidden indefinitely.
- **Not testing alerts.** Rules may have wrong units, labels, or fail to fire during real incidents.

## 30. Production Alerting Checklist

- [ ] Defined SLIs/SLOs for critical user journeys.
- [ ] Measured p50/p95/p99 latency, error rate, throughput, and freshness as appropriate.
- [ ] Clearly defined SLI denominators and request exclusions.
- [ ] Configured error budgets and burn-rate alerts for critical SLOs.
- [ ] Separated symptom alerts from cause and capacity alerts.
- [ ] Based saturation thresholds on benchmarks/baselines and actual capacity.
- [ ] Monitored queues, waits, and latency alongside utilization.
- [ ] Configured alerts as needed for CPU, connection pool, data/log I/O, memory, locks, workers, disk, and replication.
- [ ] Distinguished send/receive/apply lag from user-visible freshness.
- [ ] Configured sensible pending durations, hysteresis, and deduplication.
- [ ] Aligned severity with impact and required response time.
- [ ] Included owner, dashboard, current value, threshold, and runbook in alerts.
- [ ] Properly converted counter metrics to rates/deltas.
- [ ] Configured alerts for missing exporters/scrapes/telemetry.
- [ ] Controlled metric label cardinality.
- [ ] Tested alerts with historical data and staging scenarios.
- [ ] Established a process for time-bounded silences with owners.
- [ ] Reviewed false positives, missed incidents, and alert fatigue.

Performance alerting should start from user symptoms such as latency, errors, throughput, and freshness; thresholds for CPU, connections, I/O, memory, locks, and replication explain saturation. A meaningful threshold must be grounded in SLOs, baselines, and measured saturation knees while accounting for queues, sustained duration, and trends. Classify severity by impact, link alerts to owners and runbooks, test both firing conditions and missing telemetry, and calibrate against real workloads. The goal is to detect early enough to act without distracting operations teams with meaningless noise.
