# Job Duration and Step Duration in Spring Batch

In Spring Batch, a job processing large data volumes can be slow due to database queries, network writes, connection waits, retries, or uneven work distribution across workers. **`Job duration`** tells you how long an entire job execution takes; **`step duration`** helps pinpoint which part of the work is consuming time. These are the two foundational timing metrics when evaluating the effectiveness of **multi-threaded steps**, **parallel steps**, **partitioning**, and distributed processing in the `SPRING_BATCH_SCALING_OPERATIONS` module.

Do not assume that more threads always make a job faster. You must measure actual elapsed time, recognize which parts run concurrently, identify bottlenecks, and compare across equivalent data volumes.

## 1. Definitions and Units of Measurement

A single job run in Spring Batch is represented by a `JobExecution`; each step run is represented by a `StepExecution`. These objects hold the start time, end time, status, and processing counters.

| Metric | Scope | Formula when finished | Meaning |
| --- | --- | --- | --- |
| **Job duration** | One `JobExecution` | `jobEndTime - jobStartTime` | Elapsed wall-clock time from when the job starts running until it ends |
| **Step duration** | One `StepExecution` | `stepEndTime - stepStartTime` | Elapsed wall-clock time during one step execution |
| **Worker/partition duration** | One worker `StepExecution` | `workerEndTime - workerStartTime` | How long a specific partition took |
| **Job end-to-end latency** | From when the run request is accepted until the result is produced | `resultTime - requestedTime` | May include scheduler wait, message queue wait, and application startup time |
| **Throughput** | Job or step within the measurement window | `completed records / seconds` | Amount of work completed per unit of time |

`Job duration` and `step duration` are **wall-clock time**, not CPU time. If a worker waits 20 seconds for a JDBC connection, sleeps 5 seconds for backoff, and uses 3 seconds of CPU processing, the duration can be nearly 28 seconds even though only about 3 seconds of CPU were used. This very discrepancy helps detect non-CPU bottlenecks.

Use consistent units when displaying metrics: seconds for technical figures, minutes for operational dashboards. For example, `75000 ms = 75 s = 1 minute 15 seconds`. When reporting multiple runs, use p50, p95, or p99 over a time window; a single average easily hides very slow runs.

### Do Not Confuse `JobInstance` and `JobExecution`

- **`JobInstance`** identifies a logical processing run by job name and its *identifying job parameters*.
- **`JobExecution`** is a single execution attempt of a `JobInstance`. A `JobInstance` can have multiple `JobExecution`s if the job fails and is then restarted.
- **`StepExecution`** belongs to a `JobExecution`. A step may run again on restart; each run is a separate execution.

For example, a job processing data for November 20 fails after 4 minutes, and then succeeds on restart in 3 minutes. These may be **two separate job durations: 4 minutes and 3 minutes**, not one 7-minute run. If the business wants to measure *the completion time from the first attempt until final success*, define an additional metric at the `JobInstance` or workflow level; do not mistakenly use the duration of the final `JobExecution`.

## 2. Interpreting Duration with Multiple Steps

### Sequential Jobs

For sequential steps `extract -> transform -> load`, we have:

```text
JobExecution:          |----------------------------- 110 s -----------------------------|
extract:               |---- 30 s ----|
transform:                             |----------- 55 s -----------|
load:                                                                |--- 20 s ---|
overhead / transition: ~5 s total
```

Job duration is usually **approximately** the sum of sequential step durations plus overhead (initialization, step transitions, metadata updates, listeners, etc.). Do not assume exact equality. Moreover, a job's `startTime` is not the time the request was enqueued; to measure from request receipt, capture that timestamp separately.

### Parallel Steps: Do Not Add All Step Durations Together

Suppose a job has a 30-second `extract` step, two steps `transform-A` and `transform-B` running concurrently for 70 and 55 seconds, and then a 12-second `publish` step. Add a total of 8 seconds of overhead/waiting between phases:

```text
Timeline:        0         30                    100      108     120 (seconds)
Job             |--------------------------------------------------------|
extract         |--- 30s --|
transform-A                |---------- 70s ----------|
transform-B                |------- 55s ------|
publish                                                   |-- 12s --|
```

The sum of `step duration = 30 + 70 + 55 + 12 = 167 seconds`, whereas the **job duration is only 120 seconds**. Because the two transform steps overlap, adding their durations double-counts time. The execution path that determines the completion time (*critical path*) runs through the longer `transform-A`. Speeding up `transform-B` when it already finishes earlier than A generally will not make the job finish any sooner.

### Partitioned Steps: Manager and Workers Have Overlapping Time Intervals

A manager step assigns three partitions to workers. Suppose the workers run concurrently:

| Component | Duration | Notes |
| --- | ---: | --- |
| Worker `partition-000` | 90 s | Slowest partition |
| Worker `partition-001` | 45 s | Finished earlier |
| Worker `partition-002` | 30 s | Finished earlier |
| Manager step | 100 s | Includes coordination, waiting, and result aggregation |
| Entire job | 104 s | Includes time outside the manager step |

The total duration of the three workers is **165 seconds**, but the manager only took 100 seconds because the workers overlapped in time. **Do not add the manager's duration to the workers' durations:** the manager is waiting for the workers, and these intervals overlap. Instead, inspect the manager time, the distribution of worker durations, and coordination wait time separately.

`gridSize` is only the target/suggested number of partitions. If there are 20 partitions but the pool only runs 4 workers concurrently, the manager time also includes subsequent waves of workers waiting their turn. With remote partitioning, add message transmission time, time waiting for a worker to pick up work, processing, and returning results. Do not infer concurrency level from the number of partitions created.

## 3. Measuring Duration from Spring Batch Metadata

`JobRepository` stores execution information; `JobExplorer` helps retrieve metadata to inspect runs. For a **finished** execution, you can obtain the start and end times from `JobExecution`/`StepExecution`.

The example below uses the **Spring Batch 5.x** time API (`LocalDateTime`):

```java
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.Optional;

import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;

public final class BatchDurationReader {
    private BatchDurationReader() {}

    public static Optional<Duration> jobDuration(JobExecution execution) {
        return elapsed(execution.getStartTime(), execution.getEndTime());
    }

    public static Optional<Duration> stepDuration(StepExecution execution) {
        return elapsed(execution.getStartTime(), execution.getEndTime());
    }

    private static Optional<Duration> elapsed(
            LocalDateTime start, LocalDateTime end) {
        if (start == null || end == null || end.isBefore(start)) {
            return Optional.empty();
        }
        return Optional.of(Duration.between(start, end));
    }
}
```

A running job/step usually **does not have an `endTime` yet**. Do not turn this case into a duration of `0`, as that will skew statistics; use an observation timer for *in-flight elapsed time* or compute `now - startTime` when displaying current status. To measure time accurately across timezone changes or clock adjustments, use a monotonic clock/timer from your monitoring system; subtracting `LocalDateTime` values in metadata is useful for comparing recorded executions, provided stored timestamps are managed consistently.

In Spring Batch 4.x, some time APIs use `Date`; the example above needs to be adjusted accordingly. Do not assume a single snippet works across all version lines.

### Querying Metadata to Investigate Runs

Spring Batch typically uses the metadata tables `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, and `BATCH_STEP_EXECUTION`. The following **PostgreSQL** SQL example finds the duration of finished runs:

```sql
SELECT
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.START_TIME,
    je.END_TIME,
    EXTRACT(EPOCH FROM (je.END_TIME - je.START_TIME)) AS duration_seconds
FROM BATCH_JOB_EXECUTION AS je
JOIN BATCH_JOB_INSTANCE AS ji
    ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.START_TIME IS NOT NULL
  AND je.END_TIME IS NOT NULL
ORDER BY je.START_TIME DESC;
```

Similarly, look up steps for a given `JobExecution`:

```sql
SELECT
    se.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    EXTRACT(EPOCH FROM (se.END_TIME - se.START_TIME)) AS duration_seconds
FROM BATCH_STEP_EXECUTION AS se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
  AND se.START_TIME IS NOT NULL
  AND se.END_TIME IS NOT NULL
ORDER BY se.START_TIME, se.STEP_EXECUTION_ID;
```

`:jobExecutionId` is an application/query-tool bind parameter, not mandatory PostgreSQL variable syntax. For other databases, replace the time-difference expression according to the corresponding SQL dialect. In long-running systems, prefer pagination/time-range filtering and appropriate indexes rather than continuously scanning all metadata.

**Watch the status:** a `FAILED` execution has a valid duration, yet it did not complete the business task. Do not lump fast-failing jobs together with `COMPLETED` jobs when evaluating completion-time SLAs. Break down duration separately by `BatchStatus` and success rate.

## 4. Collecting Duration via Micrometer and Spring Boot Actuator

Metadata in `JobRepository` is suitable for investigating a single run. To see trends across multiple days, application instances, or workers, you can use **Micrometer**, **Spring Boot Actuator**, and metrics systems such as Prometheus/Grafana. In Spring Batch versions with Micrometer integration, the relevant timers at the Micrometer layer are typically named **`spring.batch.job`** and **`spring.batch.step`**; how metric names and tags are exposed/exported depends on the Spring Batch version, Micrometer version, and registry in use.

Example dependency declaration in a Spring Boot application (Gradle syntax):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Enable the endpoints used for inspecting and scraping metrics:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

This is a minimal illustrative configuration. Secure the endpoints using network/authentication controls appropriate for your deployment environment. Depending on the version, metrics only appear after a job/step has been measured and the metrics system is registered; check the list at `/actuator/metrics`, inspect `/actuator/metrics/spring.batch.job`, or inspect the actual output at `/actuator/prometheus` before writing dashboard queries. Do not assume every version auto-generates the same tag names or histogram types.

### How Does a Timer Differ from an In-Flight Job Tracker?

- **Timer for completed executions**: provides measurement count (`count`), total time (`totalTime`/`sum`), and often `max` depending on registry policy. Can be used to compute averages over a time window.
- **Long task timer or gauge for running executions**: shows how many jobs/steps are active and how long they have been running, helping detect hung jobs before they finish.
- **Histogram / percentile**: answers "how long do 95% of successful jobs take to finish?". Histograms may need to be enabled explicitly; not seeing `_bucket` series does not mean there is no timer.

Example PromQL query pattern, **only if the exporter actually emits the metric** `spring_batch_job_seconds_bucket` and histograms are configured:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(spring_batch_job_seconds_bucket[1h])
  )
)
```

This sample query aggregates all jobs/statuses in the input data. In a real dashboard, **filter for the right job and successful status** using the labels actually provided by the exporter before calculating percentiles. Do not use it verbatim to report the SLA of a specific job when the system has many job types of different sizes. For jobs that only run a few times per day, a one-hour window may contain too few samples for p95 to be meaningful; use a longer window or display per-run durations.

### Choosing Tags So Metrics Remain Usable

Useful tags are usually job/step names at a **stable grouping level**, status (`COMPLETED`, `FAILED`, etc.), and deployment environment. Avoid turning `jobExecutionId`, dynamic partition names, `orderId`, file names, tenant IDs, or exception messages into tags on aggregated timers, as this creates **high cardinality** and consumes monitoring system resources.

To investigate an individual partition, record `jobExecutionId`, `stepExecutionId`, `stepName`, partition range, and duration in structured logs or query reports from `JobRepository`. If you need a detailed per-partition dashboard, design a stable group naming scheme or only enable high granularity during investigation windows rather than emitting a new time series for every execution.

## 5. Using Duration to Identify Bottlenecks

A large duration alone only says "it took a long time"; you must compare it against data volume and resource signals to know **why**.

| Symptom | Hypothesis to check | Additional data to measure |
| --- | --- | --- |
| Job duration increases, read step is slow | Database scan, missing index, query plan change, overloaded source | Query latency, I/O, DB CPU, rows/sec |
| Step processing takes long, high CPU | CPU-bound processing or GC | CPU utilization, GC pause, heap, throughput |
| Writer is slow, many rollbacks | Lock contention, large transactions, deadlocks, slow target system | Commit/rollback count, lock wait, pool wait |
| Step duration increases mainly on transient errors | Retry/backoff increases wait time | Retry count, error type, backoff time, HTTP 429/503 |
| One partition worker lags behind the rest | Uneven data split, partition contains "heavy" records | Duration + item count/bytes per partition |
| All workers are short, but manager job takes long | Scheduling wait, thread wait, pool limits, message queue/handshake | Queue wait, active threads, queue depth, pool utilization |
| Increasing worker count does not speed up job | Bottleneck shifted to DB/API/network or contention | Concurrency, CPU, DB throughput, connection/lock wait |

With partitioning in particular, look at **max worker duration**, p50/p95 worker duration, item count per partition, and manager wait time. In the earlier example, speeding up the 30-second worker does not improve completion time if the 90-second worker remains the slowest part.

### Duration Must Be Placed Alongside Throughput

Suppose two days have the following numbers:

| Day | Records processed | Job duration | Approximate throughput |
| --- | ---: | ---: | ---: |
| A | 1,000,000 | 10 minutes | 1,667 records/sec |
| B | 3,000,000 | 20 minutes | 2,500 records/sec |

Day B has a longer duration, yet throughput is roughly 50% better. Do not conclude the system degraded when the workload tripled. When comparing runs, also account for per-record complexity, file size, retry count, and target system load. If the workload is heterogeneous, you can use byte count, type-normalized item counts, or data groups with similar processing cost.

### Speedup When Scaling Is Not Linear

Let `T(1)` be the duration with one worker and `T(N)` be the duration with `N` workers running concurrently on the **same workload**:

```text
Speedup(N)    = T(1) / T(N)
Efficiency(N) = Speedup(N) / N
```

For example, if `T(1) = 40 minutes` and `T(4) = 15 minutes`, then `speedup = 40 / 15 ≈ 2.67x` and `efficiency ≈ 66.7%`. Sequential portions, coordination overhead, shared resource access, and load skew across partitions keep speedup below the worker count. That is why you need to measure both job duration and step/partition duration when tuning `gridSize`, thread pools, and remote worker counts.

## 6. Dashboards and Operational Alerting

A dashboard for large-data jobs should quickly answer three questions: **Did the job finish on time? Which step is dragging on? Are there signs of resource contention or excessive retries?**

| Display group | Suggested metrics/charts | How to use |
| --- | --- | --- |
| Job overview | Per-run duration, p50/p95 by job and status | Track SLAs and gradual slowdown trends |
| Availability | Running job count, `FAILED`, `STOPPED`, completion rate | Avoid fast-failing jobs pulling average duration down |
| Step breakdown | Top step durations per run; step read/write counts | Identify time-consuming stages |
| Partitioning | Worker duration distribution, max/min, and item count/worker | Detect lagging workers and skewed data distribution |
| Infrastructure | CPU, RAM, GC, connection pool, DB wait, message queue | Distinguish resource limits from job design issues |
| Recovery | Retry count, rollback count, restart count, backlog | Detect transient errors/disruptions before SLAs are breached |

Alert thresholds should align with actual business needs. For example, if a morning reporting job must **finish before 07:00**, alerting only on `job duration > 20 minutes` can miss cases where the job started late. Combine an absolute deadline, completion status, and elapsed time of running jobs. For long-running jobs, alert when in-flight duration exceeds the **expected duration conditioned on data volume**; do not wait until the run's completion timer finishes to detect an incident.

To identify root causes, a useful log entry can include:

```text
job=nightlyOrders jobExecutionId=812 step=workerStep:partition-007
status=COMPLETED start=2026-11-26T01:00:00 end=2026-11-26T01:03:45
durationMs=225000 readCount=45000 writeCount=45000 rollbackCount=3
```

Values are illustrative only. In distributed environments, synchronize clocks across machines, standardize timezones in logs, and include a correlation ID to compare manager/worker histories. Only expose data identifiers or detailed logs in appropriately authorized locations.

## 7. Common Mistakes When Reading Duration

1. **Summing all step durations and comparing to job duration:** wrong when steps run in parallel or a manager wraps worker durations. Inspect the critical path and overlapping segments.
2. **Adding manager duration to partition worker durations:** causes double-counting. Use manager duration to track total coordination and individual worker durations to spot skew.
3. **Measuring only successful executions:** misses failure/retry time and hung jobs. Separate `COMPLETED`/`FAILED`/`STOPPED` and active executions.
4. **Setting `duration = 0` for running jobs:** skews averages and hides infinitely stalled jobs. In-flight jobs need a separate current-elapsed measurement.
5. **Confusing one restart's duration with total time to solve the work:** multiple `JobExecution`s can belong to a single `JobInstance`.
6. **Comparing durations without controlling for workload size:** makes it hard to tell more records apart from lower processing throughput.
7. **Looking only at duration without tracking rollbacks, retries, pool waits, and queue depth:** can lead to fixing the wrong cause. Adding workers when the database is already saturated sometimes makes a job slower.
8. **Attaching dynamic IDs to every metric:** easily blows up cardinality, hurting storage and query efficiency. Use logs/metadata for per-execution investigation.

## 8. Duration Analysis Exercise

A job runs four partition workers with the following metrics:

| Partition | Records | Worker duration |
| --- | ---: | ---: |
| P0 | 100,000 | 50 s |
| P1 | 100,000 | 55 s |
| P2 | 100,000 | 52 s |
| P3 | 100,000 | 140 s |

The manager step takes 150 seconds; the entire job takes 155 seconds. Answer:

- Can you take `50 + 55 + 52 + 140` to say the job took 297 seconds?
- Which partition is determining the completion time?
- Should you increase the worker count immediately, or investigate data characteristics, queries, and retries on P3 first?

**Suggested solution:** 297 seconds is the sum of worker durations and therefore includes overlap, not job duration. P3 takes 140 seconds, forcing the other workers' results to wait; check actual byte count, record types, retries/rollbacks, query plan, and contention on P3 before increasing concurrency. Increasing from 4 to 8 workers is not guaranteed to reduce duration if P3 continues processing a large/slow partition that has not been split further.

## 9. Checklist Before Concluding Performance Improvements

- Confirm all comparisons use the same **duration definition**, compatible version/configuration, and equivalent workload.
- Distinguish the duration of a **single `JobExecution`**, multiple restarts, and business-schedule end-to-end latency.
- Read duration by `BatchStatus`, covering both completed and currently running jobs.
- For parallel steps/partitioning, identify the **critical path**, slowest worker, and manager wait time.
- Place duration alongside read/write counts, throughput, rollbacks/retries, CPU, I/O, DB locks, and connection pools.
- Re-measure after changing `gridSize`, thread pools, or data splitting strategies; verify how speedup and resource costs change together.
- Verify metric names and tags on the actual system before creating charts/alerts; keep per-execution details in metadata and logs.

> **Key takeaway:** `Job duration` answers **"how long did one job run take to finish?"**; `step duration` answers **"which part is taking time?"**. In Spring Batch systems scaled via parallel execution and partitioning, analyze duration along the *critical path that governs completion time*, combining throughput and resource metrics to choose the right architecture, concurrency level, and optimization strategy.
