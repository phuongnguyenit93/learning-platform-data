# Post-Deployment Monitoring and Detecting Performance Degradation Over Time

In the **Performance Operations** chapter of the **DATABASE_PERFORMANCE** module, performance optimization is only considered sustainable when the system continues meeting its targets after deployment and as data, traffic, queries, and infrastructure evolve. An SQL statement can be fast on day one yet gradually slow down as tables grow, data distributions shift, statistics grow stale, caches no longer hold the working set, or a new execution plan is chosen. Background jobs, application releases, configuration changes, and rising concurrency can also surface new bottlenecks.

Post-deployment performance monitoring (*post-deployment performance monitoring*) is the practice of collecting, correlating, and analyzing metrics across the application, database, OS, and storage layers to spot degradation before users suffer severe impact. The focus goes beyond CPU or disk space—it requires tracking percentile latency, throughput, errors, wait events, query fingerprints, execution plans, logical/physical reads, lock contention, log flushes, memory pressure, and growth trends.

An effective operational workflow requires reliable baselines, clear SLI/SLOs, workload-oriented dashboards, contextual alerts, deployment markers, and before/after verification procedures. When an anomaly occurs, the operations team must identify which query or resource changed, the impact on SLOs, and safe actions to mitigate it.

## 1. Why Is Post-Deployment Monitoring Essential?

Pre-release benchmarks only describe the system under test conditions at a single point in time. Production continues to change:

- Row counts, index sizes, and working sets grow.
- Data distributions shift, with certain tenants or keys becoming hot.
- Read/write ratios, query mixes, and concurrency fluctuate over time.
- Statistics no longer reflect the current distribution.
- The optimizer chooses different plans after statistics, schema, or version changes.
- Caches face contention from new workloads or background jobs.
- Long transactions, lock contention, dead tuples, undo/version stores, or temp spills accumulate.
- Backups, checkpoints, vacuuming, purging, index maintenance, and batch jobs overlap with peak hours.
- Infrastructure changes: instance resizes, storage tiers, firmware, network routes, quotas, or cloud limits.
- Driver, ORM, database, or application versions alter SQL statement counts and data access patterns.

A change may cause no errors at launch yet steadily increase per-request cost. For instance, an API continues returning valid results while logical reads per request climb from 800 to 8,000; CPU has not hit 100%, yet capacity has dropped dramatically. Alerting only when CPU exceeds 95% detects the problem far too late.

Monitoring must catch both patterns:

1. **Immediate degradation:** latency spikes right after deployment, plan regressions, storage failures, or misconfigurations.
2. **Cumulative degradation:** data growth, bloat, cleanup backlogs, cache churn, statistics drift, or steadily shrinking capacity headroom.

## 2. Define Measurement Objectives Before Building Dashboards

Meaningful performance monitoring is impossible without defining whom the system serves, which workloads matter, and what constitutes degradation.

### 2.1. SLIs and SLOs

An SLI (*Service Level Indicator*) reflects service quality, such as latency, availability, error rate, or throughput. An SLO (*Service Level Objective*) is the quantitative target for an SLI over a time window.

Illustrative examples:

| SLI | Sample SLO | Measurement Scope |
|---|---:|---|
| Order read API | p95 under 150 ms | Specific endpoint and request type |
| Payment write transaction | p99 under 300 ms | From request receipt to commit/response |
| Request success rate | 99.9% | 30-day window, excluding client errors as defined |
| Reporting queries | p95 under 5 seconds | Defined reporting query group |
| Replication lag | p95 under 2 seconds | Replicas serving read APIs |
| Database timeout rate | Under 0.1% | Requests accessing the database |

The values above are examples only. Actual SLOs must align with business agreements and measurement definitions. Do not lump endpoints with different characteristics into one combined percentile; a slow reporting API can drag up overall p95 while transactional APIs remain healthy, or conversely get masked by high volumes of fast requests.

### 2.2. Choosing the Right Measurement Units

Track concurrently:

- **Per request:** latency, query count, rows returned, errors, and retries.
- **Per transaction:** transaction duration, statement count, lock waits, log bytes, and commit latency.
- **Per query fingerprint:** calls, total/mean/max latency, reads, writes, rows, and plan identity.
- **Per database:** throughput, active sessions, wait events, caches, checkpoints, and replication.
- **Per file/volume:** IOPS, throughput, request size, queues, and latency.
- **Per tenant or workload class:** load distribution, query cost, and resource fairness.

Database-wide aggregates can hide a very hot tenant or query. Conversely, splitting metrics into too many labels explodes cardinality and burdens the monitoring backend. Choose analytical dimensions with clear operational value.

### 2.3. Defining Time Windows

Latency can be aggregated over 1 minute, 5 minutes, 1 hour, or 1 day. Short windows catch spikes; long windows reveal trends. Use multiple resolutions:

- Short windows for alerts and incident investigation.
- Hourly/daily windows to compare traffic cycles.
- Weekly/monthly windows to forecast growth and capacity.

When comparing, match time of day, day of week, seasonality, and load levels. Comparing Monday morning against Sunday night without normalizing for traffic leads to false conclusions.

## 3. Building a Performance Baseline

A baseline is the reference dataset of the system operating normally under a well-described workload. It separates normal variation from genuine degradation.

### 3.1. What Should a Baseline Include?

- Query/transaction throughput by workload class.
- p50, p95, p99 latency and sample counts.
- Error, timeout, retry, and deadlock rates.
- Per-core CPU utilization, run queues, and top query CPU.
- Memory, buffer/cache hits, page evictions, and memory spills.
- Logical reads, physical reads, writes, and temp I/O.
- IOPS, MB/s, request sizes, queue depths, and I/O latency.
- Log generation, flush latency, checkpoints, and archive backlogs.
- Active sessions, connection pool waits, lock waits, and transaction ages.
- Replication lag, send/apply queues, and downstream backlogs.
- Data/index/log/temp sizes and growth rates.
- Execution plans/fingerprints of critical queries.

### 3.2. Baseline by Workload, Not Just by Server

A server at 50% CPU may be handling the current workload well, yet that figure does not tell you how much CPU each request consumes. Normalize further:

\[
CPU\ per\ transaction = \frac{CPU\ time}{Completed\ transactions}
\]

\[
Reads\ per\ request = \frac{Logical\ reads}{Completed\ requests}
\]

\[
Log\ bytes\ per\ write = \frac{Log\ bytes\ generated}{Committed\ write\ transactions}
\]

If throughput holds steady while CPU/transaction doubles, processing efficiency has dropped even before CPU utilization breaches a threshold. These ratios must use consistent definitions and measurement windows; avoid dividing by zero requests or mixing failed and successful requests without stating so.

### 3.3. Baselines Require Cache and Data Context

Record database size, index sizes, working set, buffer pool, cache state, tenant count, cardinalities, and data distribution. A warm-cache benchmark on small tables cannot be compared directly to production after data grows tenfold.

When establishing a post-deployment baseline, observe both warm-up and steady-state phases. Save representative plan hashes or query plans alongside statistics at that time so you can compare when the optimizer picks new plans.

### 3.4. A Baseline Is Not an Immutable Threshold

Baselines should be updated in a controlled manner when workloads, SLOs, or configurations legitimately change. Never automatically raise the baseline whenever the system slows down; doing so normalizes degradation. Maintain baseline history, update rationale, and metrics proving the change meets targets.

## 4. Layered Monitoring Metrics

### 4.1. Application Layer

Monitor:

- Request rate and completed throughput.
- p50/p95/p99 latency by endpoint and business operation.
- Error rates, timeouts, retries, and circuit breakers.
- Application worker and connection pool wait times.
- SQL statements per request.
- JDBC execution time, transaction duration, and commit latency.
- Payload sizes, rows/bytes returned, and serialization time.

If an API is slow while database query spans remain fast, the bottleneck may be in thread pools, connection acquisition, networking, or application processing. Do not blame all API latency on the database.

### 4.2. Database Layer

Monitor:

- Transaction/query throughput and active sessions.
- Top queries by total time, mean/p95 where available, CPU, reads, writes, and calls.
- Wait events over time and by session/query.
- Logical/physical reads, buffer hits, and cache churn.
- Lock waits, blocking chains, deadlocks, and long transactions.
- Temp files/spills, sorts/hashes, and memory grants.
- Log flushes, WAL/redo generation, checkpoints, and archiving.
- Statistics freshness, plan changes, and query regressions.
- Replication lag, apply rates, and retained logs.

### 4.3. OS and Storage Layers

Monitor per-core CPU, run queues, context switches, available memory, swap, page faults, disk IOPS, throughput, request sizes, queues, latency, and network retransmissions. On cloud storage, also track quotas, burst credits, instance limits, and backend metrics.

Measure the right device/volume. A logical volume may share a physical device or storage pool with another volume. Looking only at mount points without knowing topology can miss backend contention.

### 4.4. Data and Growth Layer

Monitor:

- Data, index, log, temp, undo/version store, and backup sizes.
- Daily/weekly/monthly growth.
- Row counts, page counts, key distributions, and skew.
- Dead tuples, bloat, history lists, version stores, or fragmentation per engine.
- Index counts, index sizes, and usage levels.
- New partitions, hot partitions, and expired data ratios.

Growing storage is not solely a disk capacity issue. As tables/indexes grow, scans and cache misses can increase; statistics can go stale; backup windows lengthen; index rebuilds demand more temp space.

## 5. Monitoring Query Fingerprints and Execution Plans

A query fingerprint groups SQL statements sharing the same structure while differing in parameter values. Tracking fingerprints detects query patterns with rising cost without storing every individual SQL execution.

### 5.1. Key Metrics per Fingerprint

- Call counts (`calls`/`execution_count`).
- Total execution time.
- Mean time and percentiles if supported by tooling.
- CPU time, logical reads, physical reads, and writes.
- Rows returned/affected.
- Temp reads/writes or spills.
- Plan change count and plan identity/hash.
- Error, timeout, and retry rates.

Do not rank solely by mean time. A 2 ms query executed 200,000 times can consume more total resources than a 2-second query run once. Inspect both total cost and per-call cost.

### 5.2. Detecting Plan Regressions

A plan regression occurs when the same query fingerprint begins using an execution plan with worse cost or latency. Causes can include:

- Changed or stale statistics.
- Changed data distribution/skew.
- Different bind parameters causing the optimizer to pick an unsuitable plan.
- Added, dropped, or altered indexes.
- Changed schema, database version, compatibility level, or optimizer settings.
- Parameter sniffing/parameter sensitivity.
- Bad cardinality estimates.

Store plan identity alongside timestamps and compare actual rows, loops, buffers, join orders, scans/lookups, sorts/hashes, and parallelism. A changed plan hash does not automatically mean the new plan is bad; compare actual performance across a representative parameter workload.

### 5.3. Tracking Estimated Rows vs. Actual Rows

Large discrepancies between estimated rows and actual rows can cause the optimizer to choose unsuitable joins, memory grants, or access paths. Monitor critical queries with large cardinality misestimates, especially when misestimates occur near the bottom of a join tree.

Example:

| Metric | Baseline | One Month Later |
|---|---:|---:|
| Estimated rows | 500 | 500 |
| Actual rows | 520 | 85,000 |
| Logical reads | 3,200 | 94,000 |
| p95 latency | 80 ms | 1,400 ms |

This example shows the estimate no longer represents actual data. Investigation paths include statistics, histograms, skew, predicates, parameter sensitivity, and plans—not blindly adding memory or indexes.

### 5.4. Distinguishing Slow Queries from Frequent Queries

A query with high p99 that runs a few times a day differs from a 10 ms query executed tens of thousands of times per minute. Dashboards should offer at least two views:

- **Top latency:** slow queries by p95/p99 or bounded maximum.
- **Top total cost:** queries by total CPU, reads, elapsed time, writes, or calls.

This avoids missing small queries that generate massive aggregate load.

## 6. Collecting Metrics by Database Engine

The examples below illustrate common data sources. View names, columns, permissions, and semantics vary by version; verify against your running engine. Counters are typically cumulative, so compute windowed deltas instead of reading raw totals since startup.

### 6.1. PostgreSQL

If `pg_stat_statements` is installed and enabled, track queries with high total time:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       rows,
       shared_blks_hit,
       shared_blks_read,
       shared_blks_dirtied,
       shared_blks_written,
       temp_blks_read,
       temp_blks_written,
       query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

`pg_stat_statements` aggregates statistics by query identity with cumulative counters. `shared_blks_read` counts blocks loaded into shared buffers from lower layers; it does not necessarily equal a physical NAND read since OS/storage caches may satisfy it. Take periodic snapshots and compute deltas to find call rates, reads, and execution times per window.

Monitor active sessions and wait events:

```sql
SELECT pid,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - query_start AS query_age,
       left(query, 300) AS query_sample
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY query_start;
```

Monitor dead tuples and vacuuming:

```sql
SELECT relname,
       n_live_tup,
       n_dead_tup,
       last_autovacuum,
       autovacuum_count,
       last_autoanalyze,
       autoanalyze_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 20;
```

For I/O by backend/object/context, PostgreSQL 16+ provides `pg_stat_io`. Some timing fields require enabling appropriate I/O timing settings; correlate with OS metrics. `pg_stat_database`, `pg_stat_checkpointer`, or version-corresponding statistics views provide checkpoint, temp bytes, and block activity metrics.

### 6.2. MySQL/InnoDB

Performance Schema provides a per-digest summary table:

```sql
SELECT SCHEMA_NAME,
       DIGEST,
       COUNT_STAR,
       SUM_TIMER_WAIT,
       AVG_TIMER_WAIT,
       SUM_ROWS_EXAMINED,
       SUM_ROWS_SENT,
       SUM_CREATED_TMP_DISK_TABLES,
       DIGEST_TEXT
FROM performance_schema.events_statements_summary_by_digest
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
```

Timers in Performance Schema are typically expressed in picoseconds. Summary tables can reset or lose data on restarts/configuration changes; take periodic snapshots and verify active instrumentation.

To inspect file I/O:

```sql
SELECT FILE_NAME,
       EVENT_NAME,
       COUNT_READ,
       SUM_NUMBER_OF_BYTES_READ,
       SUM_TIMER_READ,
       COUNT_WRITE,
       SUM_NUMBER_OF_BYTES_WRITE,
       SUM_TIMER_WRITE
FROM performance_schema.file_summary_by_instance
ORDER BY SUM_TIMER_READ + SUM_TIMER_WRITE DESC
LIMIT 20;
```

Correlate with `SHOW ENGINE INNODB STATUS`, buffer pool metrics, history list length, long transactions, and replication status. `EXPLAIN ANALYZE` provides actual rows/loops on supported versions, but it executes the statement; use only with safe queries in appropriate environments.

### 6.3. SQL Server

Query Store retains query, plan, and runtime history when enabled. It is a vital source for comparing plans and runtimes before/after deployments. Configure capture mode, retention, and storage appropriately.

The `sys.dm_exec_query_stats` DMV provides plan-cache-level counters:

```sql
SELECT TOP (20)
       qs.execution_count,
       qs.total_worker_time,
       qs.total_elapsed_time,
       qs.total_logical_reads,
       qs.total_physical_reads,
       qs.total_logical_writes,
       st.text
FROM sys.dm_exec_query_stats AS qs
CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) AS st
ORDER BY qs.total_worker_time DESC;
```

DMV counters can reset when plans are evicted or the instance restarts. Query Store preserves longer history but still requires configuring retention and monitoring space. Read alongside wait statistics, actual plans, memory grants, spills, and file I/O.

### 6.4. Oracle

Dynamic performance views such as `V$SQL` track queries by `SQL_ID`:

```sql
SELECT sql_id,
       plan_hash_value,
       executions,
       elapsed_time,
       cpu_time,
       buffer_gets,
       disk_reads,
       rows_processed,
       sql_text
FROM v$sql
ORDER BY elapsed_time DESC
FETCH FIRST 20 ROWS ONLY;
```

`V$SQL` holds per-cursor statistics and can change due to cursor aging or instance restarts. Compare executions, elapsed time, CPU, buffer gets, and disk reads; treat plan hash as a change indicator rather than a standalone quality metric.

AWR/ASH views and certain historical reports may require Oracle Diagnostics/Tuning Pack privileges and licensing depending on version/edition. Use only when properly licensed; otherwise rely on licensed views and tools.

## 7. Detecting Degradation Over Time

Long-term degradation is hard to catch with an instantaneous threshold. Track trends and normalize by workload.

### 7.1. Comparing Equivalent Time Windows

Compare this Monday's p95 against last Monday's p95 at the same hour, same endpoint, and comparable request rates. For seasonal traffic, use baselines from the corresponding day of week or business cycle.

Never compare a low-traffic day against a triple-traffic day and conclude latency rose due to a database bug. Also check per-query latency, CPU/transaction, reads/request, and wait distributions to isolate load effects.

### 7.2. Tracking Growth Rates

Measure growth rates of data, indexes, logs, temp space, and backups:

\[
GrowthRate = \frac{Size_{t2} - Size_{t1}}{t2 - t1}
\]

For example, an index growing 30 GB in 30 days equals roughly 1 GB/day. With 90 GB free at constant rate, simple division gives roughly 90 days until full; in practice, account for growth variance, maintenance space, and provisioning lead time.

### 7.3. Tracking Cost per Unit of Work

Normalized ratios reveal declining efficiency even while traffic grows:

- CPU milliseconds per transaction.
- Logical reads per request.
- Physical reads per query fingerprint.
- Log bytes per write transaction.
- Temp bytes per report.
- Connection wait time per request.
- Retries/deadlocks per thousand transactions.

If request rate grows 20% while CPU jumps 70%, hunt for new work or plan regressions. If CPU scales roughly with request rate and latency stays flat, that may simply be normal load growth—though headroom still needs evaluation.

### 7.4. Detecting Data Distribution Shifts

Track cardinality, distinct counts, skew, top values, and per-partition/tenant distributions. A previously uniform column can become heavily skewed; old indexes or histograms no longer reflect selectivity. Query plans can shift even without SQL or schema changes.

When a query slows over time, inspect actual data and statistics alongside the execution plan. Reading plan text without checking actual rows and parameter distributions can miss the root cause.

## 8. Monitoring Contention and Long Transactions

A system can still have CPU and I/O headroom while slowing down because transactions wait on locks or serialized resources.

### 8.1. Signals to Track

- Lock wait duration and blocked session count.
- Deadlock rate and transaction retries.
- Transaction age, idle-in-transaction, and snapshot age.
- Hot rows/keys, hot index pages, or latch waits.
- Connection pool active/waiting counts and acquisition time.
- Long-running queries and lock-holding transactions.

### 8.2. Distinguishing Lock Waits from I/O Waits

If sessions are waiting on locks, adding IOPS will not fix the root cause. Find the blocking chain, long-holding transactions, update ordering, and contending queries. If sessions are waiting on I/O, inspect volumes, queues, and page access. One session may wait sequentially on multiple resource types, so trace over time.

### 8.3. Monitoring Long Transactions

Long transactions can pin locks, snapshots, undo, or MVCC versions, stalling vacuum/purge/version cleanup. Track transaction age and identify sessions holding old snapshots. Never automatically kill a transaction solely for exceeding a threshold without understanding rollback cost and business impact.

## 9. Contextual Performance Alerting

Alerts should reflect impact and actionability. A single high metric is not always an incident.

### 9.1. SLO-Based Alerts

Prioritize alerting when:

- Critical endpoint p95/p99 continuously breaches SLO.
- Error/timeout rates rise.
- Completed throughput drops while offered load holds steady.
- SLO burn rate shows rapid error budget consumption.
- Queues or connection pool waits rise alongside latency.

### 9.2. Early-Warning Alerts

Early signals can include:

- I/O queues and p99 latency rising before throughput drops.
- Log flush latency rising while log free space falls.
- Continuously climbing replication lag.
- Rising buffer cache churn or physical reads/request.
- Sudden spikes in temp spills.
- Transaction age or blocking chains exceeding normal bounds.
- Index/data growth shrinking storage headroom.
- Query fingerprints showing plan changes with higher cost.

### 9.3. Combining Multiple Conditions

Avoid alerting solely because CPU crossed 80% for one minute while latency and throughput remain healthy. Combine conditions:

```text
ALERT when:
  p95_api > SLO for 5 minutes
  AND request_rate has not dropped significantly
  AND (db_wait increasing OR connection_pool_wait increasing)
```

Or a capacity alert:

```text
ALERT when:
  storage_free < operational_threshold
  OR projected to breach threshold within provisioning lead time
```

These illustrate logic only; exact syntax depends on Prometheus, Datadog, CloudWatch, or your monitoring system. Thresholds must reflect baselines and required response time.

### 9.4. Avoiding Alert Fatigue

- Differentiate warning and critical by impact severity.
- Group related alerts belonging to the same incident.
- Assign an owner, runbook, and next action to every alert.
- Use sustained duration or hysteresis to prevent flapping.
- Do not alert on metrics nobody acts on.
- Review false positives and obsolete metrics periodically.

## 10. Investigative Dashboards

A good dashboard guides you from symptom to cause rather than merely displaying dozens of gauges.

### 10.1. Service-Level Dashboard

- Request rate and completed throughput.
- p50/p95/p99 by endpoint/workload class.
- Errors, timeouts, retries, and SLO burn rate.
- Queue age, in-flight requests, and connection pool waits.
- Deployment markers, application versions, and relevant configs.

### 10.2. Database Dashboard

- Transactions/queries per second.
- Active sessions, waits, locks/blocking, and deadlocks.
- Top query fingerprints by total time, CPU, reads, and calls.
- Plan changes and query regressions.
- Buffer cache, physical reads, temp spills, and memory pressure.
- Log flushes, checkpoints, WAL/redo, and replication lag.

### 10.3. Infrastructure Dashboard

- Per-core CPU, run queue, available memory, swap.
- Disk IOPS, throughput, request size, queues, and latency.
- Network throughput, retransmissions, and round-trip latency.
- Volume free space, growth rate, provisioned limits, and burst credits.
- VM/container resource limits and throttling.

### 10.4. Capacity and Trend Dashboard

- Data/index/log/temp/backup growth.
- Peak CPU, memory, and I/O utilization.
- Headroom by resource.
- Projected time to hit quotas or disk limits.
- Sustainable throughput by workload class.
- Failover capacity when a replica/node becomes unavailable.

Dashboards should provide links or drill-downs from endpoints to traces, from traces to query fingerprints, and down to execution plans and wait/resource metrics. Avoid exposing sensitive SQL text or bind values to all dashboard users.

## 11. Correlating Deployments with Performance

One of the fastest ways to spot degradation is overlaying release and config change markers onto metric timelines.

### 11.1. Recording Deployment Markers

Record timestamps and details for:

- Application versions/commits.
- Database migration/schema versions.
- Driver, ORM, and database versions.
- Index/statistics/configuration changes.
- Instance, storage, network, or pool size changes.
- Canary traffic shares and rollout expansion timestamps.

When latency rises after a deployment, markers narrow the investigation window. However, time correlation alone does not prove causation; compare query counts, plans, resources, and workloads.

### 11.2. Canaries and Before/After Comparisons

Route a slice of traffic first, keeping a control group if architecture permits. Compare identical endpoints, query mixes, payloads, tenant distributions, and timeframes. Monitor:

- p95/p99 and error rates.
- Query count per request.
- DB time, CPU/transaction, reads/request.
- Connection pool waits and transaction duration.
- Lock waits, log bytes, and replication lag.

If the canary shows significant latency or resource increases without corresponding benefit, halt expansion and investigate. Do not wait until CPU or storage hits 100% to roll back.

### 11.3. Checking Migrations and Index Changes

DDL can change plans, acquire metadata locks, increase logs, or raise write costs. Post-migration:

1. Confirm indexes/constraints were created properly.
2. Check statistics and plans of critical queries.
3. Compare logical reads, physical reads, rows, and latency.
4. Measure write throughput and index maintenance cost.
5. Check locks, replication lag, and storage usage.

A new index can lower reads while increasing INSERT/UPDATE costs and disk space. Evaluate both read and write workloads before keeping the change.

## 12. Investigation Workflow When Performance Degrades

### 12.1. Confirm Blast Radius

Identify affected endpoints, databases, tenants, query fingerprints, start time, and percentage of impacted users. Compare p50/p95/p99, throughput, and error rates against matching baselines.

### 12.2. Check Recent Changes

Inspect deployments, migrations, indexes, statistics, configurations, traffic mixes, batch jobs, backups, and infrastructure changes. Use deployment markers to narrow the timeframe.

### 12.3. Break Down Latency

Separate time spent in the application, connection pool, network, database execution, lock waits, I/O waits, and serialization. Traces show which layer consumes most of the request time.

### 12.4. Find Impactful Queries or Resources

Rank query fingerprints by total cost and latency; inspect plans, rows, loops, reads, temp spills, and waits. Concurrently inspect CPU, memory, storage, logs, network, and connection pools.

### 12.5. Form Testable Hypotheses

Examples:

- Plan switched from index seek to scan after statistics updated.
- Logical reads/request rose because the ORM generated extra queries.
- Physical reads rose because the working set outgrew the buffer pool.
- Log flush latency rose due to overly frequent transaction commits.
- Lock waits rose because a new transaction holds locks longer.
- Temp I/O rose due to changed memory grants or cardinality estimates.
- Replica lag rose because reporting queries contend with apply workers.

Each hypothesis should specify expected metric shifts and how to verify them.

### 12.6. Mitigate First, Optimize After

During an incident, prioritize restoring SLOs with reversible actions: halt rollouts, reduce concurrency, throttle batches, route reporting to an appropriate replica, bound long queries, or revert recent config changes. Avoid changing multiple parameters at once, as that obscures root cause and increases risk.

Only after the service stabilizes should you apply query/index/statistics fixes or architectural changes in test environments with controlled rollouts.

## 13. Example: API Gradually Slowing Over Weeks

An order lookup API initially had a p95 of 90 ms. After six weeks, p95 climbed to 420 ms even though request rate grew only about 15%. Database CPU rose from 45% to 65%, and physical reads/request nearly quadrupled.

Dashboards and query history show:

| Metric | Baseline | After Six Weeks |
|---|---:|---:|
| Request rate | 400/s | 460/s |
| API p95 | 90 ms | 420 ms |
| Logical reads/request | 1,200 | 1,350 |
| Physical reads/request | 20 | 78 |
| Query calls/request | 4 | 4 |
| Estimated rows | 300 | 300 |
| Actual rows | 320 | 24,000 |
| Index size | 18 GB | 27 GB |

Query count did not increase, yet actual rows diverged sharply from estimates and physical reads climbed. This suggests data distribution or statistics drifted, making the plan suboptimal.

Investigation steps:

1. Capture the actual plan during slow periods and compare against the baseline plan.
2. Inspect predicates, histograms, statistics age, and key distribution by tenant.
3. Determine whether skewed parameter values make one plan unsuitable for all tenants.
4. Test updating statistics or tuning indexes/SQL in a representative environment.
5. Benchmark across small tenants, large tenants, and mixed workloads.
6. Canary the change and compare p95, reads/request, CPU/transaction, write cost, and replication.

Suppose the new plan brings physical reads/request back near baseline and p95 to 110 ms, yet slows INSERTs by 4%. Evaluate the read/write ratio and SLOs of both workloads before deciding to keep the index or plan change. Never judge overall optimization from the read API alone.

## 14. Example: Immediate Latency Spike After Deployment

A new application release keeps the same endpoints, yet p99 triples. Total database CPU and I/O have barely risen. Traces show JDBC spans per request jumped from 5 to 42; many spans share the fingerprint `SELECT ... WHERE id = ?`.

This signals repeated queries generated by the application, such as an N+1 from lazy associations in a mapper or serializer. Remediation path:

1. Compare query counts and fingerprints before/after deployment.
2. Locate the code path accessing associations inside a loop.
3. Choose fetch joins, EntityGraphs, batch fetching, or DTO projections as needed.
4. Add regression tests asserting query count relative to entity count.
5. Canary the fix and re-measure JDBC spans, DB time, p95/p99, and memory.

Low aggregate CPU does not rule out a database bottleneck. Many short round trips can inflate latency through network and connection overhead well before CPU saturates.

## 15. Capacity Trends and Pre-Saturation Forecasting

Performance monitoring is not just for active incidents. Forecast when resources will hit limits and scale before SLOs break.

### 15.1. Tracking Headroom

For each resource, track:

- Average and peak utilization.
- Benchmarked sustainable capacity.
- Growth-adjusted projected load.
- Time required to provision/resize/migrate.
- Reserve needed for failovers or maintenance.

Never equate standalone utilization with capacity. 70% CPU may still have headroom if latency is flat; rising storage queues and high I/O p99 at low utilization signal a bottleneck earlier.

### 15.2. Storage Capacity Forecasting

If data grows on average 500 GB/month and a volume has 3 TB free, simple division yields 6 months remaining. A real capacity plan must subtract space for index rebuilds, temp space, backups, logs, snapshots, and expansion lead time; growth rates may also be non-linear.

### 15.3. Compute Throughput Forecasting

Monitor CPU/transaction, reads/request, and log bytes/write transaction. If workload grows 10% per month while per-transaction cost also grows 5% per month, total resource demand rises faster than traffic. Decomposing both factors clarifies whether to tune queries or scale infrastructure.

## 16. Monitoring Data Quality and Observability Overhead

Monitoring itself consumes resources and can create issues if collected too aggressively.

### 16.1. Metric Cardinality

Never attach raw SQL, user IDs, order IDs, or bind values as metric labels. Unbounded values explode cardinality, inflating monitoring backend memory, storage, and query costs. Use bounded labels like query fingerprint, normalized endpoint, database name, or workload class.

### 16.2. Sampling Traces and Slow Query Logs

Tracing every request can be expensive in storage and network. Use deliberate sampling, increasing sample rates for errors or high latency if supported. Slow query thresholds must match the workload; too low floods logs, while too high misses fast queries that repeat frequently and incur high total cost.

### 16.3. Protecting Sensitive Data

SQL text and bind parameters can contain emails, tokens, payment details, or personal data. Mask/redact before storing; restrict access; set retention limits; keep secrets out of dashboards and alerts. Log enough to identify fingerprints and plans without storing unnecessary sensitive data.

### 16.4. Time Synchronization

Synchronize clocks across applications, databases, OSs, and monitoring collectors so traces align with database events. For measuring durations within a single process, prefer monotonic clocks. Wall clocks can jump from NTP adjustments or clock drift; never compute durations by subtracting timestamps from two unsynchronized hosts.

## 17. Common Mistakes

- **Monitoring only CPU and RAM:** ignoring query costs, wait events, log flushes, locks, cache misses, and replication.
- **Using only average latency:** hiding p95/p99 and very slow outlier groups.
- **Failing to store baselines:** making it impossible to verify whether changes caused regressions.
- **Comparing mismatched workloads:** differing traffic mixes or data render comparisons invalid.
- **Ranking queries only by mean time:** missing fast queries executed very frequently.
- **Treating any plan hash change as a regression:** new plans must be evaluated by actual runtime and resource cost.
- **Not tracking actual rows:** bad cardinality estimates can produce poor plans undetected.
- **Reading cumulative counters as current rates:** requires deltas and uptime/reset context.
- **Alerting on a single standalone metric:** high CPU may not harm SLOs; high I/O queues must correlate with latency/workload.
- **Omitting deployment markers:** making it hard to link regressions to releases, migrations, or configs.
- **Automatically resetting baselines to current behavior:** legitimizes creeping degradation.
- **Uncontrolled SQL/bind collection:** creates high cardinality, massive logs, and data exposure risks.
- **Ignoring monitoring overhead:** overly heavy instrumentation can itself generate load.
- **Optimizing one query while ignoring other workloads:** cutting read costs can raise write costs, logs, and replication load.
- **Reacting only after overload:** failing to forecast headroom and provisioning lead times.

## 18. Post-Deployment Monitoring Checklist

- [ ] Defined SLIs/SLOs by endpoint and workload class.
- [ ] Saved baseline throughput, p50/p95/p99, error rates, and query mix.
- [ ] Saved query fingerprints, plan identities, and reads/CPU/rows for critical queries.
- [ ] Measured logical/physical reads, temp spills, log flushes, lock waits, and replication lag.
- [ ] Monitored per-core CPU, memory pressure, I/O queues/latency, and network.
- [ ] Measured query count, JDBC time, and connection pool waits per request.
- [ ] Tracked data/index/log/temp growth and headroom.
- [ ] Attached deployment markers for app, schema, index, database, and infrastructure changes.
- [ ] Compared matching time windows and equivalent workloads.
- [ ] Configured SLO-based, multi-signal, and capacity alerts.
- [ ] Built drill-down dashboards from endpoints to traces, queries, plans, and resources.
- [ ] Verified cardinality bounds, sampling, retention, and sensitive data protection.
- [ ] Prepared runbooks to confirm scope, classify bottlenecks, mitigate, and roll back.
- [ ] Tested canaries and measured before/after deployments.
- [ ] Forecasted growth and identified when scaling is required.
- [ ] Reviewed baselines in a controlled manner without normalizing degradation.

Post-deployment monitoring catches performance degradation before it becomes a user-facing outage. Correlate application SLOs with query fingerprints, execution plans, wait events, caches, logs, storage, and data trends. Workload-aware baselines, deployment markers, contextual alerts, and a consistent investigation workflow reveal what changed, which layer shifted, and which actions safely restore performance. Re-measure after every adjustment to confirm workload-wide improvement while retaining history to spot gradual cumulative degradation.
