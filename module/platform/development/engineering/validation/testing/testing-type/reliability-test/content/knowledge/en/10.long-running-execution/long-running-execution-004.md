# Tracking Growth of Queues, Caches, Logs, and Temporary Data

In a long-running test, a system may keep handling requests successfully while steadily exhausting memory, disk capacity, or background processing capacity. Slowly growing queues, caches retaining ever more keys, logs generated faster than storage rates, or uncleaned temporary files may not cause errors during the first few minutes. After hours or days, however, these trends can push queue age past SLAs, spike cache evictions, fill up disks, trigger process OOMs, or prevent business operations from completing.

Long-term reliability testing must therefore monitor growth trends rather than taking a few instantaneous snapshots. For queues, you must know whether work arrives faster or slower than it completes. For caches, you must know whether memory and key counts stabilize around the working set or keep climbing. For logs, compare generation rates, ingestion rates, retention, and actual storage usage. For temporary data, verify lifecycles, TTLs, cleanup, and reclamation after abnormal process termination.

This lesson shows how to establish baselines, measure growth rates, forecast threshold breaches, design soak test scenarios, and verify cleanup mechanisms. The goal is to detect uncontrolled growth early, separate valid load from resource leaks, and prove the system sustains quality over long durations.

## 1. Distinguishing Current Usage from Growth Trends

A metric at a single point in time shows how much of a resource the system currently uses. A time-series metric shows whether usage is growing, shrinking, or stable. Both must be read together.

For example:

- A current queue depth of 2,000 messages may be acceptable if consumers are draining the backlog and oldest message age stays low.
- A cache using 70% of memory may be normal if the working set is stable and evictions stay within expectations.
- Disk usage at 60% may be alarming if logs and temporary files grow steadily by 5 GB per hour.
- A low current count of temporary files does not prove cleanup works if every new run creates files and none ever deletes old ones.

When tracking growth, answer:

1. What is the current value and how much does it change over a given interval?
2. Is the growth rate steady, periodic, or accelerating?
3. Is growth expected behavior or a sign of abnormal accumulation?
4. Are retention, TTL, eviction, or cleanup mechanisms actually operating?
5. If the trend continues, when will the resource reach operational thresholds?
6. How do user quality and SLIs/SLOs change over the same timeframe?

Do not conclude a memory leak merely because memory grows during warm-up or while a cache loads its working set. Observe behavior after load stabilizes, after cleanup cycles, and after the workload drops. If usage fails to return to a stable band or keeps climbing across equivalent cycles, investigate deeper.

## 2. Building Growth Measurements

Before running a soak test, choose metrics, units, sampling intervals, and data sources. Each metric needs a clear scope: process, container, node, queue, cache instance, filesystem, or entire cluster.

### 2.1. Measuring Growth Rate

For a gauge quantity such as bytes used or pending messages, the average rate of change over an interval can be calculated as:

\[
\text{Growth rate} =
\frac{\text{End value} - \text{Start value}}
{\text{Elapsed time}}
\]

For example, if a log directory grows from 12 GB to 18 GB in 3 hours:

\[
\frac{18-12}{3}=2\text{ GB/hour}
\]

If 20 GB of free space remain and the growth rate stays genuinely steady at 2 GB/hour, the theoretical time until exhausting that capacity is 10 hours. This is only a short-term extrapolation; logs can vary with traffic, retention, or batch cycles. Use multiple windows and load scenarios to understand variability.

### 2.2. Measuring Net Rate

For queues or data stores with both incoming and outgoing flows, separate arrival rates from completion rates:

\[
\text{Net growth} =
\text{Ingress rate} - \text{Completion rate}
\]

If 150 messages/second enter and consumers complete 140 messages/second, the backlog grows at a net rate of roughly 10 messages/second. If the completion rate exceeds the ingress rate, the backlog can shrink. Similarly, when measuring temporary data or logs, compare creation rates against deletion, rotation, compression, or expiration rates.

### 2.3. Forecasting Time to Threshold

Under roughly linear growth during the measurement interval:

\[
\text{Time to threshold} =
\frac{\text{Capacity limit} - \text{Current usage}}
{\text{Growth rate}}
\]

Use this calculation only when the growth rate is positive and the measurement window is representative. If growth fluctuates with peak hours, batches, or retry storms, forecast across multiple scenarios rather than relying on a single number.

### 2.4. Selecting Resolution and Windows

Sampling too sparsely can miss short spikes; sampling too densely generates high telemetry volumes and adds overhead to the observability system. Choose sampling intervals based on rates of change and detection objectives. For queue age or disk growth, minute-level data may be needed; for daily total log volume, hourly and daily reporting can be helpful.

Keep units consistent when comparing, such as bytes with bytes, messages with messages, and seconds with seconds. Record timestamps, time zones, counter resets, and topology changes. Counters may reset when processes restart; never interpret a counter reset as negative growth.

## 3. Monitoring Queues

Queues accumulate when producers enqueue work faster than consumers complete it, or when a subset of messages fails repeatedly. A queue can grow even while consumers remain running and trigger no process alerts.

Recommended metrics to track:

| Metric | Meaning | Question to answer |
|---|---|---|
| Queue depth | Number of waiting messages | How much work is accumulating? |
| Oldest message age | Age of the oldest incomplete message | Is work falling behind SLA deadlines? |
| Ingress rate | Messages entering per second | Is incoming load rising or falling? |
| Completion rate | Messages processed and committed per second | Are consumers keeping up? |
| Consumer lag | Distance between write position and processed position | How far behind are consumers? |
| In-flight count | Messages fetched but not yet acked/committed | Is work getting stuck mid-processing? |
| Retry rate | Redelivery or reprocessing rate | Are dependencies or payloads failing repeatedly? |
| Dead-letter count | Messages routed to the dead-letter area | Is work dropping out of the normal flow? |
| Drain rate | Net rate at which backlog decreases | Can the system clear backlogs after an incident? |

### 3.1. Reading Queue Depth Alongside Oldest Age

High queue depth is not necessarily an error if consumers process steadily and messages remain within deadlines. Conversely, low queue depth does not guarantee health if one critical message has been stuck for hours. Oldest message age reflects wait time closer to business contracts.

For partitioned queues, track lag and oldest age per partition or key group. Cluster-wide total lag can hide a single stalled partition caused by a hot key or poison message.

### 3.2. Distinguishing Normal and Abnormal Growth

Backlogs can rise briefly during producer bursts while consumers have enough capacity to drain afterward. This is acceptable if the queue is bounded, messages do not expire, and drain time remains within targets.

Growth is concerning when:

- Ingress rate stays consistently higher than completion rate.
- Oldest message age climbs across multiple windows.
- Rising retries cause the same messages to consume consumer capacity repeatedly.
- One partition grows faster than others.
- Dead-letter counts rise with no processing workflow.
- The backlog fails to shrink after incoming load returns to baseline.

### 3.3. Estimating Backlog Drain Time

If a backlog holds 36,000 messages, producers keep sending 80 messages/second, and consumers complete 200 messages/second, the net drain rate is 120 messages/second. Theoretical time to drain:

\[
\frac{36,000}{200-80}=300\text{ seconds}
\]

If the completion rate is less than or equal to the ingress rate, the backlog cannot shrink under current conditions. Recovery tests must measure actual drain rate, oldest message age, retries, and dead-letter counts rather than relying solely on the formula.

## 4. Monitoring Caches

Caches are normally designed to hold a working set within memory bounds. Usage can rise during warm-up and then stabilize. If key counts, memory, or metadata keep climbing while workload and working set stay flat, there may be keys without expiration, broken invalidation, or unexpected cardinality growth.

Useful metrics:

- Memory used and memory limit.
- Current key count and key creation/deletion rates.
- Cache hit ratio and miss rate.
- Eviction rate and expiration rate.
- Remaining TTL or key age distribution if supported by the platform.
- Connections, client counts, and commands per second.
- Memory fragmentation or engine overhead.
- Value sizes and key/value size distributions.
- Invalidation, refresh, and refresh failure rates.

### 4.1. Warm-Up and Steady State

After a cache starts fresh, memory and key counts rise as the application loads its working set. Do not judge long-term trends solely from this phase. Record warm-up, steady-state measurement, and load-reduction phases separately.

If workload is flat yet memory keeps climbing after warm-up, verify:

- Whether keys have a TTL.
- Whether TTLs are set correctly across all write paths.
- Whether keys embed IDs or timestamps causing unbounded key growth.
- Whether invalidation fails or runs on only one instance.
- Whether values grow over time or append extra metadata.
- Whether clients open unclosed connections or subscriptions.

### 4.2. Hit Ratio Alone Is Insufficient to Evaluate a Cache

A high hit ratio can coexist with stale data or memory approaching limits. High evictions can indicate a working set larger than capacity, overly short TTLs, or heavy key churn. Read hit ratios together with freshness, evictions, memory, and origin store latency.

For example, if cache hit ratio drops from 95% to 60%, database QPS rises, and read p95 increases, the cache may be evicting too aggressively or invalidation may be wiping hot keys. If hit ratio stays 95% while old data versions breach freshness limits, the issue lies in correctness and invalidation.

### 4.3. Hot Keys and Cardinality

Some keys receive very high traffic while others are read only once. Hot keys cause contention or concentrated load; excessive cardinality causes caches to retain many infrequently reused keys.

In soak tests, track key counts by namespace or data type, value sizes, TTLs, and key creation rates. Avoid placing individual keys or user IDs in metric labels if doing so causes telemetry cardinality explosions; use logs or controlled trace sampling to inspect specific keys.

## 5. Monitoring Logs and Storage Capacity

Logs are vital evidence during incident investigations, yet logs themselves consume resources. A retry storm or repeated exception can generate logs faster than ingestion and storage rates. Without rotation, retention, and storage caps, logs can fill application or node filesystems.

Monitor:

- Log bytes generated per second/minute/hour.
- Log bytes ingested and indexed.
- Open log file size and total directory usage.
- File counts, file creation rates, and unrotated old files.
- Compression ratio and post-compression storage size.
- Actual retention and days of data retained.
- Dropped logs, ingest errors, and internal queues of log collectors.
- Free disk space, inode usage, and usage per mount point.

### 5.1. Estimating Log Volume

Raw log volume over an interval can be estimated as:

\[
\text{Log volume} =
\text{Events per second}
\times \text{Average bytes per event}
\times \text{Seconds}
\]

For example, 500 events/second averaging 800 bytes/event over one day:

\[
500 \times 800 \times 86,400
=34,560,000,000\text{ bytes}
\]

That is roughly 34.56 decimal GB of raw logs per day before accounting for compression, indexes, replicas, and metadata. Actual storage platform footprint can be substantially larger.

When estimating retention, account for ingestion rates, compression factors, backups, index overhead, and retention periods. Do not assume compression shrinks storage costs by the same factor for every log type.

### 5.2. Rotation and Retention

Rotation splits logs into files or segments by size or time. Retention defines how long or how much data is kept before deletion. Verify:

- Does rotation trigger at the right threshold?
- Do processes keep writing to old unlinked files after rotation?
- Are compressed files created and source files deleted on time?
- Does retention delete the intended data groups on schedule?
- Do log collectors retain unintended local copies?
- Are storage caps enforced when ingestion or indexing is disrupted?

Overly short retention can wipe out diagnostic evidence; overly long retention raises costs and risks running out of space. Choose based on operational needs, auditing, and data policies.

### 5.3. Log Storms and Log Quality

A recurring failure can emit an error log on every request or retry. Under heavy load, a log storm increases disk footprint while consuming CPU, network, and collector capacity. Rate limiting or sampling may be needed for repetitive logs, provided critical events needed for reconciliation or alerting are not lost.

Monitor dropped logs and collector lag. If logs stop being ingested, dashboards may appear quiet even while services fail. Maintain independent metrics on logging pipeline health.

## 6. Monitoring Temporary Data and Short-Lived Resources

Temporary data can appear in many places:

- Files in **/tmp** or scratch directories.
- Export, import, and intermediate report files.
- Incomplete multipart uploads.
- Temporary tables, staging tables, and batch tables.
- Sessions, token caches, and temporary locks.
- Checkpoints, intermediate snapshots, and replay files.
- Test runner or CI artifacts.
- Write buffers, spool files, and retry-pending data.
- Object storage objects under temporary prefixes or incomplete multipart uploads.

A temporary file may be created properly yet never deleted if a worker crashes. A job may finish without dropping staging tables. An aborted upload can leave behind multipart parts. These leftovers accumulate across runs.

### 6.1. Defining Owners and TTLs

Each type of temporary data should have:

- An owner or creating component.
- Purpose and lifecycle states.
- Creation time and expiration time.
- Conditions for safe deletion.
- Cleanup mechanism upon normal completion.
- Reclamation mechanism when processes are stopped or crash.
- Metrics tracking remaining counts and sizes.

Do not delete data solely by age if it might belong to a long-running active workflow. Use job states, leases, owner IDs, or completion markers to identify truly orphaned data.

### 6.2. Normal Cleanup and Post-Crash Cleanup

Cleanup along the success path does not prove crash resilience. Test killing workers at different points: before file creation, after creation, mid-write, after completing side effects but before marking completion, and during deletion.

After restarts, verify:

- Are orphaned files or records detected?
- Does cleanup accidentally delete data belonging to active jobs?
- Do leases or locks expire and get reclaimed?
- Are multipart uploads aborted per policy?
- Can jobs resume or re-run safely?

### 6.3. Temporary Data in Databases

Temporary tables and staging tables can grow across batches or imports. Track table counts, row counts, storage usage, record ages, and job statuses. Verify both transaction rollbacks and post-failure cleanup.

If staging tables are shared, enforce partitions or run IDs so one job does not wipe another job's data. For session-scoped temp tables, verify that connection pools do not hold sessions or transactions longer than expected.

## 7. Monitoring Filesystems, Inodes, and Memory

Growth in queues, caches, logs, and temporary data eventually manifests in underlying infrastructure resources. Monitor per filesystem or container mount:

- Total capacity, used space, and free space.
- Space growth rate over time.
- Used and remaining inodes.
- File counts and file creation rates.
- I/O throughput, IOPS, and I/O wait.
- Container ephemeral storage usage.
- Working set memory, heap, RSS, and memory limits.
- OOM kills, restart counts, and GC pause durations.

A filesystem can run out of inodes despite free byte capacity if too many small files are created. Containers can be evicted when ephemeral storage exceeds limits even if the host still has disk space. Therefore, do not monitor disk usage solely at the host level.

Cache memory and process memory must also be separated. Cache growth can be expected behavior; heap rising after every processing cycle can indicate retained objects or buffers. Read memory metrics across the process, cache engine, container limits, and host.

## 8. Correlating Sources of Growth

Different types of growth are frequently interconnected. A slow dependency can slow consumers; queue backlogs rise; retries generate extra logs; pending data and spool files accumulate; caches hold additional transient state. Watching only isolated dashboards risks missing the causal chain.

Example:

~~~mermaid
flowchart TD
    A[Slow dependency] --> B[Consumer completion drops]
    B --> C[Queue backlog and oldest age rise]
    C --> D[Retries and log volume increase]
    C --> E[Pending state and temp files increase]
    D --> F[Disk and collector pressure]
    E --> F
    F --> G[Latency and error rates rise]
    G --> H[Slower recovery]
~~~

When multiple metrics rise together, build a timeline and correlate:

1. Which metric started changing first?
2. Did ingress rise or did completion fall?
3. Did retries or log volume rise after the initial failure?
4. Did caches or temporary data grow due to new load, backlog, or failed cleanup?
5. Which resource hit its limit first?
6. When did end-to-end SLIs begin degrading?
7. After removing the fault, did metrics return to stable bands?

Correlation alone does not establish causality. Use traces, logs, event IDs, and timestamped controlled tests to validate hypotheses.

## 9. Establishing Baselines for Long-Running Tests

Before starting a soak test, understand each component's normal growth behavior. A useful baseline should cover:

- Application and dependency versions.
- Topology, instance counts, CPU/memory/disk limits.
- Operation mix, arrival rate, and data mix.
- Queue ingress/completion, depth, and oldest age.
- Cache memory, key counts, hit/miss, eviction, and expiration.
- Log generation/ingestion rates, storage usage, and retention.
- Temporary file volume, staging data, and active job counts.
- End-to-end SLIs/SLOs, latency, and error rates.

### 9.1. Measurement Phases

A long run can be divided into:

1. **Warm-up:** initialize caches, connection pools, and working sets.
2. **Steady baseline:** fixed workload, recording normal growth levels.
3. **Operational cycles:** run scheduled jobs, cleanup, log rotation, and batches.
4. **Fault or variable load:** introduce controlled scenarios if objectives require.
5. **Recovery:** restore dependencies and drain backlogs.
6. **Post-run:** reduce load, await cleanup, reconcile, and confirm stable utilization.

Exclude warm-up from leak trends if it represents expected working-set loading. Conversely, never exclude cleanup cycles from measurement, as cleanup itself is behavior that needs verification.

### 9.2. Selecting Duration

Duration must cover relevant cycles: cache TTLs, log rotation, retention jobs, batches, backups, compaction, or periodic cleanup. A 20-minute test cannot verify a job running every 6 hours.

If full cycles cannot be waited out, simulate time or trigger jobs in a controlled manner and document the limitation clearly. Never conclude long-term cleanup works solely from a single manual trigger.

## 10. Designing Growth Test Scenarios

Each scenario needs a hypothesis, load, data, metrics, stop thresholds, and exit criteria.

| Scenario | How to execute | What to verify |
|---|---|---|
| Slow consumer | Reduce concurrency or processing speed while producers sustain load | Net backlog, oldest age, and drain time |
| Consumer stop | Pause workers for a bounded duration then restart | Queue durability, retries, and drain capability |
| Cache churn | Generate many keys and update hot keys per profile | Memory, key count, TTL, eviction, and freshness |
| Cache invalidation failure | Delay or drop some invalidation events in the test environment | Stale duration and convergence ability |
| Log storm | Trigger controlled recurring errors | Log bytes, collector lag, disk usage, and dropped logs |
| Failed cleanup | Pause cleanup jobs or kill workers mid-file lifecycle | Orphaned data counts and post-restart reclamation |
| Temporary storage pressure | Generate files or staging data up to defined limits | Disk/inode growth, alerts, and safe rejection behavior |
| Recovery burst | Restore consumers while new traffic keeps arriving | Drain rate, oldest age, and convergence time |

Inject faults only on isolated test resources. Define stop limits before running, especially for disk, memory, and queues that can fill rapidly. If remaining capacity drops below safety thresholds, halt load generation and initiate recovery per runbook.

## 11. Trend-Based Alerting and Forecasting

Alerts based solely on absolute thresholds can fire too late. For example, a disk alert at 95% fires only when most space is already gone. For long-term growth, combine:

- Current thresholds, such as disk usage or cache memory.
- Growth rates across multiple windows.
- Forecasted time to threshold.
- Queue age or job deadlines.
- SLIs/SLOs and user impact.

For example, alert when forecasted time to disk watermark is shorter than the time required to remediate or expand capacity. Also alert when oldest message age exceeds business deadlines, even if queue depth remains small.

Principles to follow:

- Use multiple windows to avoid false alarms from brief spikes.
- Distinguish early warning thresholds from immediate action thresholds.
- Monitor metrics of the logging and monitoring pipelines themselves.
- Attach alerts to owners and investigation playbooks.
- Do not apply one percentage threshold across every resource.

For caches, memory thresholds should account for eviction policies and headroom. For queues, depth thresholds should account for throughput and SLAs. For logs, disk thresholds should account for growth rate, retention, and space reserved for other data.

## 12. Evaluating Recovery After Abnormal Growth

When workload decreases or faults are removed, metrics must return to steady states. Recovery is not merely a drop in error rate:

- Queue backlogs must shrink and oldest age return within limits.
- Caches must stabilize in memory/key counts, fresh data must converge, and evictions must not spike abnormally.
- Log collectors must ingest remaining backlogs per policy without losing critical logs.
- Expired temporary files and staging data must be reclaimed.
- Disk and inodes must retain enough headroom for subsequent workloads.
- End-to-end SLIs/SLOs and latencies must return to target bands.

Some resources do not need to return to exact pre-test levels. For example, caches may retain a hot working set after warm-up; logs remain stored per retention; databases may keep allocated storage space. Criteria should focus on stable utilization, bounds, and ability to keep processing, rather than requiring every figure to drop to zero.

### 12.1. Verifying Idempotent Cleanup

Cleanup jobs should be idempotent or protected against concurrent execution. Re-running cleanup must not accidentally delete active data, cause new errors, or increase storage consumption. Test scenarios where cleanup jobs are interrupted and resumed.

### 12.2. Post-Cleanup Reconciliation

After cleanup, inspect job manifests, temporary files, staging records, multipart uploads, and objects with temporary prefixes. Confirm canonical business records remain intact and no valid work was removed. Record before/after counts, reclaimed storage, and cleanup duration.

## 13. End-to-End Example: Order-Processing Workers in a Soak Test

Suppose a system receives orders via API, writes events to an outbox, publishes to a broker, and relies on workers to process notifications and projections. A cache holds order statuses for API lookups; both app and workers emit logs to a collector.

### 13.1. Baseline

- Producers generate 100 events/second.
- Consumers complete an average of 110 events/second.
- Queue depth and oldest age show no upward trend.
- Cache memory grows during warm-up and stabilizes around the working set.
- Log volume scales proportionally with request rate and fits within retention.
- Temporary files are created during export jobs and deleted upon completion.

Numbers are illustrative. Real baselines must come from the selected profile and environment.

### 13.2. Simulating Slow Consumers

Throttle consumer throughput to 80 events/second while producers sustain 100 events/second. Backlog increases at a net rate of 20 events/second. Monitor queue depth, oldest age, retries, log volume, and pending data.

If retries surge, log volume may climb faster than baseline. If workers write intermediate files per event, temporary file counts may also rise. Determine which growth is an expected consequence of the fault and which mechanisms must bound it.

### 13.3. Recovery

Restore consumer capacity to 140 events/second while producers continue at 100 events/second. Backlog shrinks at a net rate of 40 events/second. Measure drain duration, oldest age, dead-letter counts, and committed events.

Once the queue stabilizes, verify cache version convergence, confirm log collector lag clears, and ensure temporary files from old workers are cleaned up. Reconcile order counts, event IDs, and side effects to guarantee no losses or duplicates.

### 13.4. Illustrative Pass Criteria

- Queues do not grow unbounded and drain within the defined deadline.
- Oldest message age stays within business limits after recovery.
- Cache memory and key counts stabilize around the working set; freshness meets requirements.
- Log volume, rotation, and retention keep disk usage below watermarks.
- Temporary files and staging data are cleaned up after both success and crashes.
- No events or side effects are lost or duplicated outside contract rules.
- End-to-end SLIs return to target bands and telemetry remains complete.

## 14. Evidence to Preserve

A growth report should contain:

- Experiment ID, application versions, dependencies, and configurations.
- Operation mix, arrival rate, data mix, and phase durations.
- Time series of queue depth, oldest age, ingress, completion, retries, and dead-letter counts.
- Cache memory, key counts, hit/miss, eviction, expiration, and freshness.
- Log bytes generated/ingested, file counts, rotation, retention, and dropped logs.
- Temporary data breakdown by type, age, owner, count, and size.
- Free disk, inodes, I/O, ephemeral storage, memory, and OOM/restart events.
- SLIs/SLOs, latencies, error rates, and fault/recovery timelines.
- Cleanup outcomes, reclaimed capacity, and data reconciliation.
- Dashboard queries, logs, traces, and growth rate calculation methods.

Preserve raw data or reproducible queries for charts. Standalone dashboard screenshots are insufficient to verify growth rates, sampling windows, and extrapolations.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Capturing usage only at test end | Misses trends and spikes | Store time series throughout the run |
| Watching only queue depth | Misses old stuck messages | Monitor oldest age, lag, and completion |
| Treating warm-up cache growth as a leak | Misjudges working-set behavior | Separate warm-up from steady state |
| Monitoring only cache hit ratio | Misses stale data and memory pressure | Monitor freshness, memory, eviction, and key counts |
| Failing to test log rotation | Logs fill disk after several hours | Monitor file sizes, retention, and disk headroom |
| Running cleanup only on success | Orphaned files accumulate after crashes | Test cleanup after restarts and mid-execution failures |
| Checking only disk bytes | Runs out of inodes despite free space | Monitor both inodes and file counts |
| Extrapolating from a short window | Inaccurate capacity exhaustion forecasts | Use multiple windows and load profiles |
| Ignoring the telemetry pipeline | Failures go unseen due to dropped logs/metrics | Monitor collector health and missing data |
| Ending test as soon as fault clears | Misses draining and cleanup behavior | Wait for recovery and post-run checks to complete |

## 16. Pre-Conclusion Checklist

- [ ] Baselines and warm-up, steady, fault, and recovery phases are clearly distinguished.
- [ ] Growth rates and net rates are computed in consistent units.
- [ ] Threshold forecasts use multiple windows and document assumptions.
- [ ] Queues track depth, oldest age, ingress, completion, lag, retries, and dead-letter counts.
- [ ] Caches track memory, key counts, TTL, eviction, hit/miss, and freshness.
- [ ] Logs track generation/ingestion rates, rotation, retention, dropped logs, and disk usage.
- [ ] Temporary data tracks owners, TTLs, states, and cleanup after success/crash.
- [ ] Filesystems track bytes, inodes, file counts, and ephemeral storage.
- [ ] Growth is correlated with SLIs/SLOs and user behavior.
- [ ] Long-running scenarios cover required cleanup, rotation, or retention cycles.
- [ ] Safety stop thresholds are set before resources hit hard limits.
- [ ] Post-recovery backlogs are drained, caches converge, and data is reconciled.
- [ ] Evidence and queries are saved before tearing down the test environment.

Tracking growth across queues, caches, logs, and temporary data uncovers problems that surface only after extended runs. Queues must be evaluated via arrival rates, completion rates, and work age; caches must be viewed alongside working sets, TTLs, evictions, and freshness; logs must be bounded by rotation, retention, and storage limits; temporary data needs clear owners, lifecycles, and post-crash cleanup. By measuring trends, forecasting thresholds, and verifying recovery, teams can separate valid growth from abnormal accumulation and prove long-term system reliability.
