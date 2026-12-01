# Dashboards by Service Objectives, Resources, and Critical Queries

In the **Performance Operations** chapter of the **DATABASE_PERFORMANCE** module, performance dashboards are where service objectives connect to the actual behavior of the application, database, and infrastructure. A useful dashboard must help operators answer three questions: whether the service is meeting its SLOs, which resource is limiting processing capacity, and which critical queries are consuming or degrading system capacity.

A dashboard is not merely a collection of CPU, RAM, and disk space charts. Low CPU does not prove a database is healthy if requests are waiting on locks or the connection pool; high IOPS does not tell you whether it is a table scan, random lookup, or backup; the slowest query is not necessarily the one causing the highest total load if it only runs once. Therefore, dashboards need to be organized around service objectives, linking application metrics with wait events, query fingerprints, execution plans, cache, logs, I/O, and data trends.

Good dashboard design starts from SLI/SLOs and operational questions, then selects metrics, data sources, resolution, alerts, and drill-downs. Every chart needs clear units, scope, time window, aggregation method, and next action. Dashboards must be fast enough to detect incidents, detailed enough to investigate them, and stable enough to compare before/after deployments.

## 1. What Decisions Should a Dashboard Serve?

A dashboard should help different roles perform specific tasks:

- **Application team:** identify which endpoint is slow, how many database calls a request makes, connection wait time, and which queries take the most time.
- **DBA/database engineer:** identify query fingerprints, execution plans, reads, writes, wait events, locks, log flushes, and replication lag.
- **Infrastructure team:** identify which CPU, memory, storage, network, or quota is near saturation.
- **SRE/operations:** assess SLOs, error budgets, trends, alerts, and incident impact.
- **Capacity management:** forecast growth, headroom, and when scaling is needed.

Do not cram all data onto a single screen. You can design an overview dashboard with leading indicators and specialized dashboards for services, databases, queries, storage, and capacity. Dashboards need to share consistent workload, environment, database, service, and deployment version names so drill-downs remain unbroken.

### 1.1. Three Main Question Layers

| Layer | Question | Required Evidence |
|---|---|---|
| Service objectives | Are users receiving service as committed? | Availability, request rate, p95/p99, error/timeout, SLO burn rate |
| Resources | Where is the system waiting or saturated? | CPU, memory, I/O, queue, connection, lock, log, network |
| Critical queries | Which SQL generates cost or regression? | Fingerprint, calls, total/mean latency, reads, writes, rows, plan, waits |

All three layers must be viewed for the same time window. If API p99 increases while database query latency remains stable, the bottleneck may lie in application workers, the connection pool, or the network. If both API and database queries are slow, drill down into plans and wait events. If a query is fast but total calls increase tenfold, total cost can still spike sharply.

## 2. Starting from SLIs, SLOs, and Workload Classes

An SLI (*Service Level Indicator*) is a metric measuring service quality. An SLO (*Service Level Objective*) is a quantitative target for an SLI over a time window. Dashboards should display SLOs prominently so viewers understand what resource numbers mean for users.

### 2.1. Choosing SLIs Based on User Experience

Common SLIs:

- **Availability:** the proportion of valid requests processed successfully.
- **Latency:** the time from when a request arrives at the system until a result is returned.
- **Throughput:** the number of requests or transactions completed per second.
- **Correctness:** the proportion of results valid according to business rules, if measurable automatically.
- **Freshness:** how up-to-date the data is, especially for replicas, CDC, and aggregation systems.

Illustrative SLO examples:

| Workload | SLI | Sample Target |
|---|---|---:|
| Order lookup API | p95 latency | under 150 ms |
| Payment write API | p99 latency | under 300 ms |
| Valid read requests | Availability | 99.9% over 30 days |
| Revenue dashboard | Data freshness | lag under 30 seconds |
| Replica read API | Replication lag | p95 under 2 seconds |

The thresholds above are examples only. Actual targets must be agreed upon based on product requirements, service agreements, and traffic characteristics. Do not use a single shared SLO for interactive endpoints and long-running reports if they have different requirements.

### 2.2. Separating Workload Classes

Group requests/queries by behavior and service requirements:

- OLTP read: point lookups, range lookups, paginated lists.
- OLTP write: insert/update/delete and transaction commits.
- Read-after-write or queries requiring the latest data.
- Reporting/analytics: scans, joins, aggregations, and long-running queries.
- Batch/ETL: ingest, export, cleanup, and batch processing.
- Background maintenance: checkpoints, vacuum/purge, backups, and index maintenance.

The overview dashboard can display the SLO for each group. Specialized dashboards need filtering by workload class so long-running reports do not obscure transactional API health.

### 2.3. Defining the Exact Denominator and Scope

Success rate must define which requests are counted, whether client errors are excluded, and how retries are counted. Latency needs to specify from which point in time to which point in time it is measured. Throughput needs to distinguish arrived requests, accepted requests, and completed requests.

For example, if an API returns HTTP 200 but internally timed out a secondary query and returned incomplete data, counting only HTTP status codes can evaluate availability too optimistically. If retries are counted as separate requests, throughput may appear to rise even though completed business operations did not increase. Document metric definitions directly in the panel description or dashboard documentation.

## 3. Overview Dashboard Structure

An overview page should guide the viewer from impact to cause. It can be arranged in the following order:

1. SLOs and service status.
2. Request rate, completed throughput, and errors/timeouts.
3. Latency p50/p95/p99 by workload class.
4. Application queue and database connection pool.
5. Database waits, active sessions, and transactions.
6. CPU, memory, I/O, log, and network.
7. Top query fingerprints by latency and total cost.
8. Deployment markers, migrations, and background jobs.
9. Replication lag, storage space, and capacity headroom.

Each overview panel should link to a detailed view. For example, clicking on API p99 can open traces; from traces, open the query fingerprint; from the fingerprint, open the execution plan and wait metrics. If the monitoring system supports template variables, dashboards should share common filters: `environment`, `service`, `database`, `instance`, `workload`, and `time range`.

### 3.1. Status Table at the Top of the Dashboard

A compact status table can display:

| Component | Status to Display | Detail Link |
|---|---|---|
| Transactional API | SLO, p95/p99, error rate | Service dashboard and traces |
| Primary database | Query throughput, active sessions, waits | Database dashboard |
| Read replicas | Health, lag, apply rate | Replication dashboard |
| Storage | Latency, queue, free space | I/O and capacity dashboard |
| Critical queries | Top regressions, plan changes | Query dashboard |
| Background jobs | Backup, vacuum, checkpoint, ETL | Operations dashboard |

Do not rely on green/red color as the sole indicator. Show values, thresholds, duration sustained, and last data update status so viewers understand why a panel changed state.

## 4. Service-Objective Dashboards

### 4.1. Request Rate and Completed Throughput

Display separately:

- Offered/request arrival rate.
- Accepted rate.
- Completed success rate.
- Failed/rejected/timeout rate.
- Retry rate.
- Queue depth or age of the oldest request/message.

The gap between arrival and completion shows whether a backlog is accumulating. If arrival is steady at 500 requests/second but completion drops to 350, the queue may grow even while the server is still accepting requests.

### 4.2. Latency Percentiles

Display p50, p95, and p99 by endpoint/workload class. Average latency can serve as a secondary signal, but it does not replace percentiles because a small subset of very slow requests can cause a poor experience.

When using distributed histograms across multiple instances, merge buckets/counts first and then compute percentiles over the combined distribution. Do not average per-instance p99 values to produce a system-wide p99. Histograms must have sufficiently fine buckets around the SLO threshold and in the tail region.

### 4.3. Error Rate and SLO Burn Rate

Error rate should be broken down by type:

- Application errors.
- Database timeouts or connection failures.
- Lock timeouts/deadlocks.
- Rejections due to admission control or pool exhaustion.
- Downstream errors such as replica or network failures.
- Client errors per SLI policy.

Burn rate indicates how fast the error budget is being consumed relative to the allowed rate. Alerting on high burn rate over a short window enables fast incident detection; longer windows detect sustained degradation. Specific calculation formulas depend on the SLO definition and alerting system.

### 4.4. Data Freshness

For workloads reading from replicas, dashboards need to show replication lag and the timestamp of the latest data. For CDC or materialized views, display the age of the processed record/offset. An API with good latency that returns stale data still fails business requirements.

## 5. CPU Resource Dashboards

CPU utilization must be viewed alongside throughput, latency, and run queue. High CPU with stable latency may indicate efficient utilization; low CPU while queries wait on locks or I/O is not proof of ample usable capacity.

### 5.1. Recommended CPU Panels

- Overall and per-core CPU utilization.
- User/system/steal/iowait if provided by the OS.
- Run queue or runnable threads.
- Container/VM CPU throttling.
- Context switches and interrupts if relevant.
- CPU time by query fingerprint or workload class.
- CPU per transaction/request.

### 5.2. Normalizing CPU by Work Done

\[
CPU\ per\ transaction = \frac{CPU\ time}{Completed\ transactions}
\]

If CPU utilization rises because transaction rate rises proportionally, the system may still be operating efficiently. If CPU/transaction increases while the query mix is unchanged, there may be a plan regression, higher call counts, more data to process, or contention generating wasted work.

### 5.3. Avoiding CPU Misinterpretation

- Low overall CPU does not rule out a single core or worker being saturated.
- High CPU does not automatically prove insufficient vCPUs; queries may be performing redundant scans/joins.
- High I/O wait requires checking storage and workload; do not mechanically add it to user/system CPU.
- Container CPU limits can cause throttling even when the host has idle CPU.
- Parallel queries can increase CPU usage while reducing elapsed time; measure throughput and impact on other workloads.

## 6. Memory and Cache Dashboards

Memory panels need to distinguish physical RAM, database memory usage, cache hits, memory grants/workspaces, and memory pressure.

### 6.1. Metrics to Track

- Host and container available/used memory.
- Swap-in/swap-out, major page faults, and OOM events.
- Database buffer pool/cache size and hits/misses.
- Page eviction, cache churn, and working set.
- Memory grant requested/granted/used.
- Sort/hash spills and temp bytes.
- Memory per session/worker if supported by the engine.

### 6.2. Cache Hit Ratio Is Not the Only Goal

A high cache hit ratio does not guarantee fast queries if a query reads too many logical pages. Overall cache hit ratio can mask a hot query missing cache or a tenant working set that does not fit in memory.

Display physical reads/request, logical reads/request, page read latency, and cache eviction alongside it. When cache hits drop, check data growth, new workloads, memory pressure, large scans, and buffer pool configuration.

### 6.3. Tracking Spills

Increased temp spills can indicate insufficient memory grants, inaccurate estimates, or high concurrency. Panels should link to query fingerprints and execution plans with sort/hash spills. Do not just increase memory based on total spill volume; check whether queries produce large intermediate results or whether the optimizer misestimated cardinality.

## 7. Storage and I/O Dashboards

I/O panels should separate data, log, temp, and backup if possible. A single volume may share multiple file types; in that case, display the topology or note the shared backend.

### 7.1. Core Metrics

- Read IOPS and write IOPS.
- Read throughput and write throughput.
- Average request size.
- Queue depth/average queue length.
- Read/write latency, preferring p95/p99 if supported by the backend.
- Device utilization or busy time.
- Free space, growth rate, and provisioned limits.
- Burst credits or throttling on cloud storage.

### 7.2. Distinguishing Scans from Random Access

| Pattern | Common Signals | Drill-down |
|---|---|---|
| Large scan | High read throughput, potentially large requests, many pages | Query plan, scanned rows, backup/report jobs |
| Random lookup | High IOPS, small requests, cache misses, and per-request latency | Index lookups, nested-loop joins, working set |
| Background writes | Periodic spikes in write throughput/queue | Checkpoint, vacuum/purge, rebuild, batch, backup |
| Log flush | Increased commit latency and log waits | Log volume, fsync/flush, group commit, durability path |
| Temp spill | Increased temp reads/writes while queries run | Sort/hash, memory grant, cardinality estimate |

High IOPS does not necessarily mean storage is saturated; high throughput does not necessarily mean primary queries are generating the load. Correlate database counters, processes, files/volumes, and storage backend metrics over the same time range.

### 7.3. File- or Volume-Level Dashboards

If the database places data, log, and temp on separate volumes, display each volume individually. If volumes are logical disks on a SAN, RAID, or cloud pool, include backend metrics so separate mount points are not mistaken for isolated physical resources.

## 8. Transaction Log, Checkpoint, and Commit Dashboards

Write workloads can be bottlenecked by the transaction log even when the data volume has spare capacity.

### 8.1. Essential Metrics

- Log bytes generated per second.
- Log flushes/second and flush latency.
- p95/p99 commit latency.
- Transactions per flush/group commit if provided by the engine.
- Checkpoint duration, dirty pages, and write rate.
- Archive/log shipping backlog.
- Log file size, free space, and autogrowth.
- Replication send/apply lag.

### 8.2. Interpretation

If commit p99 rises alongside log flush latency, check the log device, flush semantics, and group commit. If write I/O spikes periodically at checkpoints while commits stay stable, the impact may primarily be on data writes. If log generation exceeds archive/replication throughput, backlogs can accumulate and threaten disk space.

Never disable durability or flushing just to make the dashboard green. Preserve recovery requirements and optimize transaction size, batching, log storage, group commit, or background write schedules.

## 9. Connection Pool, Sessions, and Concurrency Dashboards

Many slow requests originate from waiting for a connection or worker, not from database SQL execution time.

### 9.1. Application Metrics

- Pool size, active, idle, and pending/waiting connections.
- Connection acquisition latency p95/p99.
- Connection timeouts and pool exhaustion.
- Connection lifetime, idle timeout, and creation rate.
- Number of active transactions and transaction duration.

### 9.2. Database Metrics

- Active/idle sessions.
- Sessions running, waiting on locks, or waiting on I/O.
- Worker/thread utilization and queues.
- Transaction age and idle-in-transaction.
- Deadlocks, lock waits, and blocking chains.

### 9.3. Do Not Increase Pool Size Just Because Requests Are Waiting

Pool waiting can be caused by a pool that is too small, but it can also be caused by slow queries holding connections too long or an already saturated database. Increasing the pool in the latter case increases concurrency, adding further lock, memory, and I/O pressure. Dashboards must place pool waits next to query latency, active sessions, DB waits, and CPU/I/O.

## 10. Wait Events and Contention Dashboards

Wait events indicate which resource or event a session is waiting for. This is a critical layer for distinguishing CPU-bound, I/O-bound, lock-bound, and log-bound workloads.

### 10.1. Wait Categories to Classify

- **Lock/blocking:** waiting for another transaction to release a lock.
- **I/O:** waiting for page/file reads or writes.
- **Log/commit:** waiting for transaction log flushes.
- **Memory/workspace:** waiting for memory grants or processing resources.
- **Latch/internal synchronization:** contention on internal structures.
- **Network/client:** waiting for the client or network communication.
- **Worker/scheduler:** waiting for a worker or CPU scheduling.

Wait names vary by engine. Do not mechanically sum wait times across sessions and compare against wall-clock time; multiple sessions can wait in parallel. Dashboards should show rates, total time, session counts, queries, and trends over the same window.

### 10.2. Lock Dashboards

Display:

- Number of blocked and blocking sessions.
- Longest blocking chain.
- Blocker transaction age.
- Lock wait time and deadlock count.
- Query fingerprints of blockers and waiters.
- Related table/index/key or resource if provided by the engine.

When a lock wait alert fires, drill down to the transaction holding the lock for a long time. Do not automatically kill sessions based on a single threshold; evaluate rollback cost, business impact, and the risk of cascading failures.

## 11. Critical Query Dashboards

Query dashboards should answer two separate questions: which queries are slowest per invocation, and which queries consume the most total resources.

### 11.1. Metrics by Query Fingerprint

- Query ID/fingerprint and workload name.
- Calls/executions.
- Total elapsed time and mean latency.
- p95/p99 if collected at the query level.
- CPU time/worker time.
- Logical reads/buffer gets.
- Physical reads/disk reads.
- Logical/physical writes.
- Rows examined, returned, or affected.
- Temp reads/writes and spills.
- Lock/wait time if correlatable.
- Plan hash/plan identity and timestamp of plan changes.
- Last seen, deployment version, or application name.

### 11.2. Two Essential Rankings

**Top latency per execution:** finds queries with very slow single runs, such as reports or queries with bad plans.

**Top total resource cost:** finds queries with high total CPU, elapsed time, reads, or writes. A 3 ms query running 500,000 times can matter more than a 3-second query running once.

Do not rank all resource types using an unexplainable composite score. Provide separate tabs for CPU, logical reads, physical reads, writes, total elapsed time, and calls.

### 11.3. SQL Normalization and Data Protection

Use fingerprints or normalized SQL to group statements that differ only by bind values. Do not put raw SQL with literals, user IDs, emails, tokens, or sensitive values into metric labels. If raw SQL text is needed for investigation, use tools with proper access control, masking, and retention.

### 11.4. Detecting N+1 and Increased Query Counts

Per-request dashboards can display SQL statement counts, JDBC spans, and query fingerprint counts. If an endpoint jumps from 4 queries/request to 40 queries/request after a deployment, it signals that an ORM or mapper may have introduced an N+1 issue. Drill down into traces to locate the mapper/getter triggering lazy loading, then review fetch joins, EntityGraphs, batch fetching, or DTO projections. After fixing, compare calls/request, p95/p99, and total DB time.

### 11.5. Query Regression and Plan Changes

Display plan identity alongside latency/reads/CPU over time. When a plan changes, mark the timestamp and compare actual rows against estimated rows, join order, scans/lookups, loops, memory grants, and spills. A changed plan hash is not automatically a regression; verify actual cost.

## 12. Data Sources by Database Engine

Dashboards can pull metrics from exporters/agents, database system views, APM, logs, and cloud monitoring. View and column names depend on version, permissions, and configuration. Cumulative counters must be snapshotted and converted to deltas.

### 12.1. PostgreSQL

Common sources:

- `pg_stat_statements`: calls, execution time, rows, shared blocks, temp blocks by query identity.
- `pg_stat_activity`: sessions, state, query age, and wait events.
- `pg_locks`: lock information and relationships with sessions.
- `pg_stat_database`: transactions, block activity, temp bytes, and deadlocks.
- `pg_stat_user_tables`: tuple counts, dead tuples, vacuum/analyze history.
- `pg_stat_io` from PostgreSQL 16: I/O by backend type/object/context.
- `pg_stat_replication` and WAL functions on primary/standby: send, flush, and replay status.
- `pg_stat_checkpointer` on newer versions or the corresponding checkpoint view for your version.

Example panel for top queries by total time:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       rows,
       shared_blks_hit,
       shared_blks_read,
       temp_blks_read,
       temp_blks_written,
       query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Example panel for active/waiting sessions:

```sql
SELECT pid,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - query_start AS query_age,
       left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY query_start;
```

These queries are snapshot sources; do not poll too frequently without measuring overhead. `pg_stat_statements` must be installed/enabled and can be reset; `pg_stat_io` is only available on supported versions; some timings depend on configuration. Dashboards must explicitly document version compatibility and metric collection status.

### 12.2. MySQL/InnoDB

Common sources:

- Performance Schema statement digest summary.
- `events_statements_current` and history tables if configured.
- `table_io_waits_summary_by_table`.
- `file_summary_by_instance`.
- `SHOW GLOBAL STATUS` and InnoDB metrics.
- `SHOW ENGINE INNODB STATUS` for transaction, lock, buffer pool, purge, and checkpoint clues.
- Replication status and GTID state.

Example top statement digest query:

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

Performance Schema timers are typically expressed in picoseconds. Summary tables can be reset and instrumentation can be disabled to reduce overhead; monitor data completeness. Do not store full sensitive bind values in dashboards.

### 12.3. SQL Server

Common sources:

- Query Store: queries, plans, and runtime statistics by interval.
- `sys.dm_exec_query_stats`: plan cache counters.
- `sys.dm_exec_requests`: running requests, waits, and elapsed time.
- `sys.dm_os_wait_stats`: cumulative wait statistics.
- `sys.dm_io_virtual_file_stats`: file I/O counts, bytes, and stall time.
- `sys.dm_db_index_usage_stats`: seek/scan/update counts per index since counter initialization.
- Performance Monitor counters and Extended Events for deep investigation.

Example query for top logical reads from the plan cache:

```sql
SELECT TOP (20)
       qs.execution_count,
       qs.total_logical_reads,
       qs.total_physical_reads,
       qs.total_worker_time,
       qs.total_elapsed_time,
       st.text
FROM sys.dm_exec_query_stats AS qs
CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) AS st
ORDER BY qs.total_logical_reads DESC;
```

Plan cache DMV counters can be lost when plans are evicted or the instance restarts. Query Store is generally better suited for historical comparisons, though capture, retention, and storage size must be configured. DMVs/permissions depend on SQL Server version and granted privileges.

### 12.4. Oracle

Common sources:

- `V$SQL`: executions, elapsed, CPU, buffer gets, disk reads, and plan hash.
- `V$SESSION`: sessions, waits, SQL_ID, blocking session, and module/action.
- `V$SYSTEM_EVENT`/`V$SESSION_EVENT`: wait events.
- `V$IOSTAT_FILE` and version-appropriate file I/O views.
- `V$SQL_PLAN` or plan display for viewing execution plans.
- AWR/ASH when the environment has the appropriate permissions and licensing.

Example top SQL by disk reads:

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
ORDER BY disk_reads DESC
FETCH FIRST 20 ROWS ONLY;
```

Dynamic views maintain per-cursor counters and can change due to cursor aging or instance restarts. AWR/ASH and certain diagnostic features are subject to licensing/edition terms; use only as authorized by your organization. Dashboards must clearly document data sources and scope.

## 13. Designing Metrics and Labels to Avoid High Cardinality

A dashboard can overload the monitoring backend if every request creates a separate metric series.

### 13.1. Do Not Use Unbounded Values as Labels

Avoid fields with near-infinite distinct values:

- Raw SQL text or bind parameters.
- User ID, order ID, email, session ID.
- URLs containing dynamic IDs or arbitrary query strings.
- Full exception messages.
- Exact timestamps.

More suitable labels are usually environment, service, endpoint template, database, query fingerprint, workload class, status class, and region. Query fingerprints also require a cap if the application generates uncontrolled dynamic SQL.

### 13.2. Metrics and Logs/Traces Serve Different Roles

- **Metrics:** trends, alerting, aggregation, and capacity.
- **Logs:** detailed events, errors, messages, and context.
- **Traces:** the path of a request across multiple services/database calls.
- **Query history/plan repository:** fingerprint, plan, and runtime details.

Do not stuff full SQL or traces into metrics. Dashboards use metrics to detect issues, then link to logs/traces/query details during investigation.

### 13.3. Sampling and Retention

Tracing every request can be expensive in storage/network. You can sample normal requests and increase sampling for errors or high latency if the platform supports it. Slow query logs need an appropriate threshold; too low generates excessive logs, too high misses fast queries repeated many times.

Keep high-resolution data long enough for incident investigation, then downsample/aggregate for long-term trends. Retention policies must balance cost, audit requirements, and analytical needs.

### 13.4. Protecting Sensitive Information

SQL text and bind values can contain personal data, tokens, or payment details. Mask/redact before storing; restrict access permissions; enforce retention and auditing. General-purpose dashboards should display fingerprints, normalized query samples, or business names instead of parameter values.

## 14. Panel Design and Presentation

A panel must have a title describing the quantity, unit, scope, and aggregation method.

### 14.1. Clear Titles

Good examples:

- `API checkout — p99 latency (ms), 5m window`.
- `Primary DB — completed transactions/s`.
- `orders query fingerprint — logical reads/call`.
- `Data volume — read IOPS and p95 latency`.
- `Replica A — replay lag (seconds)`.

Avoid vague titles like `Performance`, `Database status`, or `I/O` without specifying the data type.

### 14.2. Choosing Charts by Question

| Chart Type | Suitable For | Notes |
|---|---|---|
| Time series | Latency, throughput, CPU, I/O, lag | Use consistent time range and units |
| Stat/single value | Current value and SLO status | Show last updated and threshold |
| Table | Top queries, sessions, files, indexes | Include sorting, filtering, and drill-down |
| Heatmap/histogram | Latency or bucket distribution | Requires good bucket sizing and sample count |
| Bar chart | Comparing workloads/endpoints/resources | Avoid too many unreadable series |
| State timeline | Deployments, backups, checkpoints, failovers | Use markers to correlate events |
| Scatter plot | Latency vs. request rate or rows | Useful for finding saturation/skew regions |

### 14.3. Displaying Thresholds and SLOs

Draw SLO/threshold lines on time series charts. Color only assists recognition; it does not replace numbers. Display time above threshold and request/sample counts in the window to avoid interpreting percentiles from too small a sample.

### 14.4. Units and Conversions

Do not mix ms with seconds, bytes with MiB, or IOPS with MB/s in the same panel without clear labeling. Choose consistent conventions and add explanatory tooltips. For example, label throughput precisely as MB/s or MiB/s; latency in ms; log rate in bytes/s or MiB/s.

## 15. Filter Variables and Drill-Down

Common filters:

- Environment: dev, staging, production.
- Service/application.
- Database/cluster/instance.
- Workload class or endpoint template.
- Query fingerprint/SQL ID.
- Tenant class/region if needed and cardinality is controlled.
- Deployment version.
- Time range.

Filters need sensible defaults. If no instance is selected, the overview dashboard should display the whole cluster using proper aggregation; detail dashboards should allow selecting a single node. Do not let an empty filter variable cause a monitoring query to return millions of series.

### 15.1. Drill-Down from SLO to Query

Sample investigation flow:

```text
SLO panel: API p99 breached threshold
          |
          v
Endpoint panel: which request is slow?
          |
          v
Trace: is time spent in pool, DB, or application?
          |
          v
Query fingerprint: which SQL is repeated/slow/read-heavy?
          |
          v
Execution plan: scan, lookup, loops, spill, estimate?
          |
          v
Resource/wait: CPU, lock, I/O, log, or network?
          |
          v
Runbook: safe actions and verification steps
```

Each step must preserve the time range, environment, and workload context to avoid drilling down into unrelated data.

## 16. Alerts Tied to Dashboards

Dashboards display state; alerts notify when action is needed. Not every panel needs an alert.

### 16.1. SLO-Based Alerts

Prioritize:

- p95/p99 breaching SLO for a sustained duration.
- Increasing error/timeout rate.
- Completed throughput dropping while offered load stays steady.
- High SLO burn rate.
- Queue age or connection wait exceeding threshold.

### 16.2. Resource-Signal Alerts

- Storage p95/p99 latency and queue rising simultaneously.
- Low log free space or rising log flush latency.
- Memory pressure, swap, or OOM.
- CPU throttling or sustained run queue.
- Continuously rising replication lag.
- Sudden spike in temp spills or physical reads/request.
- Forecasted volume exhaustion before additional capacity can be provisioned.

### 16.3. Combining Conditions

A single alert for 85% CPU over one minute can be noisy if latency and throughput remain healthy. You can combine conditions:

```text
ALERT when:
  api_p99 > SLO for 5 minutes
  AND request_rate >= baseline_low_bound
  AND (db_wait_time increasing OR connection_pool_wait increasing)
```

Or a storage alert:

```text
ALERT when:
  storage_p99_latency > threshold for 5 minutes
  AND io_queue increasing
  AND workload_latency degrading
```

This is illustrative logic; actual syntax depends on Prometheus, Grafana Alerting, Datadog, CloudWatch, or your monitoring system. Every alert needs an owner, runbook, severity, evaluation duration, and remediation steps.

### 16.4. Hysteresis and Preventing Alert Fatigue

Set a recovery threshold different from the firing threshold or use a sustained duration to prevent flapping. Group alerts belonging to the same incident; avoid sending separate CPU, I/O, and latency alerts when they all stem from a single query or storage outage.

## 17. Deployment Markers and Change Correlation

Dashboards should mark:

- Application releases/commits.
- Database migrations/schema versions.
- Index creates/drops/rebuilds.
- Statistics updates or plan changes.
- Changes to pool size, timeout, isolation, and ORM fetch settings.
- Instance, volume, storage tier, or network resizes.
- Backups, maintenance, checkpoints, and failovers.

When latency increases after a deployment, markers help narrow down the timing but do not prove causation. Compare canary/control if available, hold workload comparable, and check query counts, plans, CPU/transaction, reads/request, locks, and logs.

## 18. Example Dashboard for an Order Lookup API

A service has three main groups: order read API, status update API, and revenue reporting. An overview dashboard can include these panels:

| Area | Panel | Question |
|---|---|---|
| SLO | Read/write API p95/p99 and error rate | Are users impacted? |
| Traffic | Arrival, completion, retries, and queue | Does incoming load exceed capacity? |
| Application | JDBC spans/request, pool wait | Are requests waiting on connections or queries? |
| Database | Active sessions, wait events, locks | Which resource is the DB waiting on? |
| CPU/memory | CPU/core, run queue, cache, spill | Is there CPU/memory pressure? |
| Storage | Data/log/temp IOPS, latency, queue | Which I/O is saturated? |
| Critical queries | Top SQL by total cost and p99 | Which query causes load or slowness? |
| Operations | Backup, checkpoint, vacuum, deployment markers | Are there concurrent tasks/events? |
| Capacity | Data/index growth, free space, headroom | When is scaling required? |

Suppose read API p99 jumps from 100 ms to 600 ms. The dashboard shows:

- Request rate is unchanged.
- JDBC spans/request jumped from 4 to 35.
- Database CPU increased slightly.
- Query fingerprint `SELECT ... WHERE customer_id = ?` increased 8x in calls.
- Storage latency is unchanged.

These signals point toward increased query count, likely due to an ORM N+1 issue, rather than a storage bottleneck. Drill down into traces to find the mapper/getter triggering lazy loading, then check fetch joins, EntityGraphs, batch fetching, or DTO projections. After fixing, compare calls/request, p95/p99, and total DB time.

Another example: p99 increases, query count is unchanged, `shared_blks_read` and read IOPS spike sharply, and actual rows diverge far from estimated rows. In this case, investigate statistics, data skew, and plan regression. Dashboards need to distinguish these two scenarios instead of merely reporting "database slow."

## 19. Conceptual Prometheus and Grafana Examples

The examples below illustrate how to express metrics already exported into Prometheus. Actual metric names depend on the exporter and version; do not copy queries without verifying the existing metric schema.

### 19.1. Request Rate

```promql
sum by (service, endpoint) (
  rate(http_requests_total[5m])
)
```

Counter metrics require `rate()` or `increase()` over an appropriate window. The endpoint label should be a route template, not a URL containing dynamic IDs.

### 19.2. Error Ratio

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
clamp_min(sum(rate(http_requests_total[5m])), 1)
```

An illustrative query for HTTP 5xx ratio; adjust to match your SLI success/failure definition and include or exclude statuses accordingly.

### 19.3. Histogram Percentile

```promql
histogram_quantile(
  0.99,
  sum by (le, service, endpoint) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Percentiles from histograms require suitable buckets and sufficient samples. Do not average p99 values across instances.

### 19.4. CPU Utilization

```promql
100 * (1 - avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
))
```

This is a node exporter example. Also inspect per-core, iowait, steal, and container throttling to avoid misinterpreting aggregate CPU.

### 19.5. Storage I/O Rate

```promql
sum by (instance, device) (
  rate(node_disk_read_bytes_total[5m])
)
```

This metric represents bytes read per second by device. Combine it with read/write operations, time spent, queue, and database file metrics to distinguish scans, random access, and background workloads.

## 20. Dashboard Operational Principles

### 20.1. Data Freshness

Display the timestamp of the latest metric and alert when a collector/exporter stops sending data. A panel with no recent samples must not display as zero. Distinguish zero traffic from interrupted telemetry.

### 20.2. Resolution and Cost

Overly short scrape intervals can burden the database and monitoring backend. Heavy statistics queries or continuous execution plan collection can affect production. Choose frequency by purpose: lightweight metrics can be collected frequently; query plans, table sizes, or index usage can be snapshotted less often.

### 20.3. Retention and Downsampling

Retain high-resolution data long enough for incident investigation, then store long-term aggregates for trends. Do not keep only averages if tail latency analysis is needed; retain histograms or aggregatable percentile summaries.

### 20.4. Access Control

Overview dashboards can be shared across many roles, but raw SQL, bind values, session details, and sensitive information require access control. Use read-only service accounts for exporters; avoid granting DDL/DML privileges solely for metric collection.

### 20.5. Treating Dashboards as a Product

- Panels must have an owner and description.
- Dashboard queries must be tested when upgrading exporter/database versions.
- Alerts must be tested with appropriate simulated scenarios.
- Dashboards need linked runbooks.
- Unused metrics should be deprecated in a controlled manner.
- SLO or workload class changes must update related panels and alerts.

## 21. Common Mistakes

- **Building resource-only dashboards:** failing to connect CPU/I/O to SLOs and requests.
- **Showing only averages:** missing p95/p99 and tail latency.
- **Lumping all endpoints together:** different workloads mask each other.
- **Ranking queries only by mean latency:** missing fast queries called very frequently.
- **Ranking queries only by total time:** missing rare queries with extremely high p99.
- **Treating a plan hash change as an error:** must compare actual runtime, rows, and resource cost.
- **Reading cumulative counters as rates:** need windowed deltas and awareness of resets.
- **Using raw SQL or IDs as metric labels:** causes high cardinality and data leak risks.
- **Averaging per-instance p99s:** does not produce a valid system-wide percentile.
- **Failing to separate arrival from completion:** misses backlogs and overload.
- **Not displaying telemetry freshness:** missing data can be mistaken for zero load.
- **Polling statistics queries too aggressively:** the dashboard itself creates database overhead.
- **Alerting on standalone CPU:** generates false positives or misses lock/I/O/log bottlenecks.
- **Omitting deployment markers:** makes it hard to identify when changes started.
- **Lacking drill-downs/runbooks:** dashboards show there is a problem without helping resolve it.
- **Automatically raising baselines as the system slows down:** normalizes degradation.

## 22. Performance Dashboard Checklist

- [ ] Identified dashboard users and the decisions they need to make.
- [ ] Defined SLIs/SLOs, request scope, denominator, and measurement window.
- [ ] Grouped workloads into read, write, reporting, batch, and maintenance.
- [ ] Included request rate, completion throughput, errors, retries, and queues.
- [ ] Included p50/p95/p99 by endpoint/workload class and sample count.
- [ ] Linked application latency with connection pool and database time.
- [ ] Included per-core CPU, run queue, memory pressure, and cache/spill.
- [ ] Included data/log/temp IOPS, throughput, request size, queue, and latency.
- [ ] Included log flush, checkpoint, lock wait, deadlock, and replication lag.
- [ ] Included query fingerprints by calls, total cost, latency, reads, writes, and rows.
- [ ] Stored plan identity and detected plan changes/regressions.
- [ ] Provided dedicated views for long queries, high-total-cost queries, and critical workloads.
- [ ] Added deployment, migration, maintenance, and failover markers.
- [ ] Implemented consistent filters and drill-down from SLO to trace, query, plan, and resources.
- [ ] Bounded metric cardinality, sampling, polling overhead, and retention.
- [ ] Protected SQL/bind values and enforced dashboard/exporter permissions.
- [ ] Configured SLO-based and multi-signal alerts with owners/runbooks.
- [ ] Verified dashboards across exporter/database version changes.
- [ ] Included capacity, data growth, storage free space, and headroom panels.
- [ ] Verified monitoring data freshness and distinguished missing telemetry from zero values.

Dashboards organized around service objectives, resources, and critical queries shift monitoring from fragmented observation to linked investigation. SLOs show user impact; resource metrics and wait events show where the system is waiting; query fingerprints and execution plans pinpoint the work generating cost. When these layers share workload context, time ranges, and deployment markers, operations teams can detect regressions, isolate root causes, assess headroom, and verify change effectiveness without relying on a single isolated metric.
