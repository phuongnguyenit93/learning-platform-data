# Partition Completion Time

## 1. The Problem: Many Partitions Are Done Yet the Whole Job Is Still Slow

A Spring Batch job ingests 24 million records using **remote partitioning** across eight workers. The dashboard shows 31/32 partitions `COMPLETED`; one last partition is still running. CPU across seven workers is nearly idle, yet the business report cannot be published due to missing data. Operations looks at the **average partition duration** and sees each partition only took 90 seconds, whereas the entire job has been running for 14 minutes.

Why are the two numbers so far apart? Possible causes include:

- The last partition contains many more records (data skew / straggler).
- The partition waited in the executor or broker before starting; **queuing** time does not show up inside worker execution time.
- One worker experienced slow DB connections, high filesystem RTT, API retries, or frequent checkpoints.
- One partition `FAILED`, restarted, and ran again, yet the dashboard only tracks the final successful attempt.
- The manager had to wait to aggregate status or received a late reply after business data already committed.
- Some partitions completed in an **earlier `JobExecution`** and do not appear in a view showing only the current restart.

**Partition completion time** is the group of measurements that clarifies when a logical partition actually finishes, how long each `StepExecution` takes, the impact of queues, and how **tail latency** drives overall job completion time.

This lesson belongs to the **Metrics** chapter in the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed processing, while measuring bottlenecks, thread safety, retries/restarts, and operating large workloads. This is a performance observability topic—**not** merely how to display elapsed time.

> **Core principle:** the completion duration of a single worker `StepExecution` is **different** from the time from when a partition was created/dispatched until the manager acknowledges it, and **different** from the makespan of the entire partition group. Do not substitute a single timer for all three measurements.

### Learning Objectives

After this lesson, you will be able to:

1. Clearly define worker execution duration, queue/dispatch wait, end-to-end partition latency, group makespan, and recovery latency.
2. Measure timing from `StepExecution.startTime`, `endTime`, `JobRepository`, and supplemental telemetry.
3. Analyze P50/P95/P99, max, skew ratio, stragglers, and throughput across comparable partitions.
4. Distinguish local/remote partitioning from multi-threaded steps, parallel steps, and remote chunking.
5. Use Micrometer, `StepExecutionListener`, `JobRepository` SQL, and logs/traces to build dashboards.
6. Avoid high cardinality, clock skew, active executions with `endTime=NULL`, and double-counting attempts after restarts.
7. Design alerts, benchmarks/fault injection, and runbooks that cut tail latency without sacrificing data correctness.

## 2. What Does "Partition Completed" Mean?

In Spring Batch partitioning, the manager `PartitionStep` splits a logical step into named partitions, for example:

```text
job: invoiceImportJob
manager step: invoiceManagerStep
worker step:
  invoiceWorkerStep:range-0000
  invoiceWorkerStep:range-0001
  invoiceWorkerStep:range-0002
  invoiceWorkerStep:range-0003
```

Each worker partition has a **`StepExecution`** and an `ExecutionContext` holding its source scope (range, file ID, snapshot ID, etc.). The manager uses a `PartitionHandler` to dispatch execution and then aggregates results.

Under the normal contract, a logical partition is considered complete when its **worker `StepExecution` reaches a valid `COMPLETED` status**, metadata is saved, and the manager can aggregate it into the result. However, **having a `COMPLETED` `StepExecution`** does not by itself prove side effects outside `JobRepository` are accurate or that the whole job has published its data; business reconciliation is still required.

### 2.1. Distinguish at Least Five Clocks

| Time | Start point | End point | Meaning |
| --- | --- | --- | --- |
| **Worker execution duration** | Worker `StepExecution.startTime` | Worker `StepExecution.endTime` | Time the worker step executed, including processing and internal waits |
| **Dispatch/queue wait** | Manager enqueues logical partition / sends request | Worker actually starts the step | Idle wait time due to pool/broker/scheduler |
| **End-to-end partition latency** | Partition first accepted/dispatched | Manager acknowledges final result | Includes wait, execution, reply transport, retries, and recovery |
| **Partition-group makespan** | Dispatch start / worker start of group per contract | Last required partition completes | Critical-path duration of the group |
| **Job completion/publish latency** | Business window ready / `JobExecution` started | Results reconciled and published | True user-facing SLA target |

**A `StepExecution` does not include all five clocks out of the box.** It stores `createTime`, `startTime`, `endTime`, `lastUpdated`, and status, but does not by default persist **manager dispatch timestamp**, **broker enqueue timestamp**, **reply received timestamp**, or **business publish timestamp**. If you need those, instrument them explicitly.

### 2.2. Do Not Confuse createTime, startTime, endTime, and lastUpdated

| `StepExecution` property | What is it for? | What you must NOT infer |
| --- | --- | --- |
| `createTime` | When the execution object was created | Not equivalent to when the manager published the task |
| `startTime` | When the step execution began running | Does not mean the partition entered the queue at this instant |
| `endTime` | When execution ended, if recorded | Can be `null` while running or after an abrupt process crash |
| `lastUpdated` | Most recent metadata update timestamp | **Not** an end time or a reliable default heartbeat |
| `status` | `STARTING/STARTED/COMPLETED/FAILED/STOPPED`... | `COMPLETED` does not prove data is business-correct |

In Spring Batch 5.x, `StepExecution.getStartTime()` and `getEndTime()` use `LocalDateTime`; Java objects carry no timezone. Default SQL timestamps must also be interpreted under system conventions. For a worker running on a single node, elapsed time measured with a **monotonic clock** like `System.nanoTime()` is better suited for runtime duration; wall-clock timestamps are better suited for auditing and event correlation **when standardized on UTC/NTP**.

### 2.3. Measurement Formula for a Finished Execution

```text
workerDurationSeconds =
    endTime - startTime

Calculate only when:
  startTime != NULL
  endTime   != NULL
  endTime >= startTime
  status is explicitly classified
```

You can compute failed-attempt duration when a `StepExecution` ends `FAILED` with an end time. Do not mix it into the **successful completion time** distribution without an outcome label.

For an execution still `STARTED`, you can measure **running age**:

```text
runningAgeNow = now() - startTime
```

However, this is **in-flight age**, **not completion time**. Across multiple nodes, subtracting timestamps from two hosts can err due to clock skew; use in-process active/long-task timers and normalized audit timestamps.

## 3. Timeline of a Partition Across Manager, Broker, and Worker

```mermaid
sequenceDiagram
    participant M as Manager
    participant R as JobRepository
    participant B as Broker / executor
    participant W as Worker
    participant D as Business sink
    M->>R: Create StepExecution + context
    M->>B: Dispatch partition (t_dispatch)
    Note over B,W: Wait in queue / for worker capacity
    B->>W: Deliver
    W->>R: Step start (t_start)
    W->>D: Read / process / write chunks
    D-->>W: Commit transaction(s)
    W->>R: Step status/end (t_end)
    W->>B: Reply / result per transport
    B-->>M: Manager receives (t_ack)
    M->>R: Aggregate manager status
    Note over M,D: Publish/reconciliation may happen later
```

**Diagram ordering is illustrative.** In some topologies, workers do not update the repository the same way, or the manager polls instead of receiving replies. Broker ACKs, DB commits, `StepExecution` status, and manager aggregation may live in separate transactions.

If you start measuring at `t_start`, you miss queue time. If you stop at `t_end`, you miss the return path. If you look only at `t_ack`, you cannot tell which segment was slow.

### 3.1. Breaking Down Completion Latency

```text
T_end_to_end ≈
    T_manifest_and_dispatch_wait
  + T_worker_start_wait
  + T_worker_execution
  + T_reply_or_reconciliation
  + T_retry_recovery_gaps

Phases may overlap; do not sum overlapping intervals.
```

With remote partitioning, part of the wait resides in the broker/transport; with local partitioning, it may reside in the `TaskExecutor` queue. **Not every component must share one timestamp source** if you observe durations/spans; however, subtracting two wall timestamps from two nodes requires a clock-sync strategy and clock-skew checks.

## 4. Worked Example: 6 Partitions, 4 Workers

Suppose a manager dispatches six partitions at once. Four worker slots run in parallel. Measured **worker execution** durations (illustrative only):

| Partition | Worker start from t=0 | Worker end from t=0 | Worker duration |
| --- | ---: | ---: | ---: |
| `p0` | 0 s | 20 s | 20 s |
| `p1` | 0 s | 23 s | 23 s |
| `p2` | 0 s | 21 s | 21 s |
| `p3` | 0 s | 100 s | 100 s |
| `p4` | 20 s | 40 s | 20 s |
| `p5` | 21 s | 43 s | 22 s |

```mermaid
gantt
    title Illustration of 6 partitions running on 4 worker slots
    dateFormat X
    axisFormat %s
    section Slot 1
    p0 :a, 0, 20
    p4 :b, 20, 40
    section Slot 2
    p2 :c, 0, 21
    p5 :d, 21, 43
    section Slot 3
    p1 :e, 0, 23
    section Slot 4
    p3 (straggler) :crit, f, 0, 100
```

Calculations:

```text
Total worker effort = 20 + 23 + 21 + 100 + 20 + 22 = 206 worker-seconds
Mean worker duration = 206 / 6 ≈ 34.3 seconds
Median worker duration = (21 + 22) / 2 = 21.5 seconds
Max worker duration = 100 seconds
Skew ratio (max / median) ≈ 100 / 21.5 ≈ 4.65
Group makespan (first worker start to last finish) = 100 seconds

Ideal with 4 slots and no other constraints:
total effort / 4 = 51.5 seconds (work lower bound)
Actual: 100 seconds, dominated by partition p3.
```

**Nothing in this example proves "P95 = 100s" is a stable operational metric.** With only six observations, high percentiles are sensitive to interpolation method; prefer displaying **max, partition ID, and timeline**, then accumulate distributions across comparable batches.

A reference efficiency measure:

```text
Worker slot efficiency (estimate) =
    sum(worker durations) / (configured parallel slots × makespan)
  = 206 / (4 × 100)
  = 51.5%
```

This is an **estimated slot work utilization in the example**, not CPU efficiency or database utilization. If worker duration includes waiting on the DB, this figure can remain high while CPU sits idle. If you scale out from 4 to 8 slots while `p3` still takes 100 seconds, makespan may barely improve.

### 4.1. Why Track Both Duration and Start Offset?

`p4` takes 20 seconds to process but started 20 seconds late. With manager dispatch at `t=0`:

```text
p4 worker duration = 40 - 20 = 20 seconds
p4 end-to-end from dispatch ≈ 40 - 0 = 40 seconds
p4 dispatch wait ≈ 20 seconds
```

If a dashboard plots only worker duration, viewers might misread `p4` as "finished in 20 seconds." To analyze backlog, add **queue wait** and **dispatch-to-complete latency** (measured reliably).

### 4.2. What Is a Straggler?

A **straggler** is a partition that runs disproportionately long compared to partitions **with similar work/cost**. Do not inspect max duration alone:

- A partition with 10 million rows while others have 100k rows: long duration may be **due to workload size**.
- A partition with 100k rows taking 10× longer than same-sized peers: may be network, DB locks, worker GC, HTTP 429s, or node CPU throttling.
- A partition that `FAILED` and restarted after 15 minutes: the final worker attempt may look fast, yet **logical completion latency** is long.
- A partition that finished early whose reply got lost: **worker duration** is short, **manager acknowledgement** is long.

## 5. Never Overload One Metric Name with Different Things

| Metric | How it is defined | When useful |
| --- | --- | --- |
| `partition_worker_duration_seconds` | `StepExecution.end - start` | Processing performance on workers |
| `partition_queue_wait_seconds` | Worker start − dispatch accepted | Executor/broker backlog; needs instrumentation |
| `partition_dispatch_to_complete_seconds` | Manager receives completion − dispatch | End-to-end dispatch contract |
| `partition_attempts_total` | `StepExecution`/attempt count for logical partition | Retry/restart amplification |
| `partition_running_age_seconds` | Start to now for active step | Stalled/straggler alerting |
| `partition_group_makespan_seconds` | Group start → group end at chosen milestone | Critical path / partition phase SLA |
| `partition_recovery_latency_seconds` | From failure to final confirmed completion | Operational RTO |
| `partition_items_per_second` | Unique committed items / worker duration | Cost and efficiency comparison |
| `partition_input_bytes_per_second` | Actual bytes read / worker duration | I/O bottlenecks |
| `partition_completion_status_total` | Completed/failed/stopped attempt counts | Health; does not replace coverage |

**Metric names in this table are suggestions**, not built-in Spring Batch defaults. Exported names may be transformed by Prometheus/OTel/backends; always verify against live endpoints.

### 5.1. Where Should Distribution Thresholds Be Measured?

- **P50**: typical worker duration.
- **P90/P95**: slow tail, useful when many comparable partitions exist.
- **P99**: requires enough samples and a long time window; unstable with only a few partitions/job.
- **Max**: identifies the straggler governing makespan.
- **P95/P50 or max/median**: measures relative skew across comparable partitions.
- **Absolute level**: does 20 minutes breach the SLA?
- **Paired with input volume**: `seconds/1,000 rows`, `MiB/s`, item cost; separates big from slow.

Split distributions by **job/worker-step type**, input size class, source type, or region when those drive legitimate differences. Do not compare P95 across jobs with completely different schemas, parsers, or chunk sizes and conclude a worker is slow.

### 5.2. Percentiles Do Not Replace Expected Completion Time

A job requires all 10 partitions; nine take 5 seconds and one takes 10 minutes. A low P50 does not finish the job; **makespan is determined by the slowest partition**. For close-of-day batches or publish barriers, prioritize watching the **last incomplete partition + its age + estimated remaining work**.

## 6. Spring Batch Metadata: Where to Get Measurements

Default JDBC Spring Batch `JobRepository` includes:

- `BATCH_JOB_INSTANCE`: one logical job by name + identifying parameters.
- `BATCH_JOB_EXECUTION`: each run/restart attempt.
- `BATCH_STEP_EXECUTION`: each worker partition execution and manager step; holds `START_TIME`, `END_TIME`, `STATUS`, `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, `ROLLBACK_COUNT`.
- `BATCH_STEP_EXECUTION_CONTEXT`: checkpoint/required app metadata; **not** a default full store for dispatch/reply telemetry.

Table names may use a custom prefix/schema; columns and APIs vary by Spring Batch/database version. SQL examples below use the **default JDBC schema** and PostgreSQL for illustration; run with a read-only metadata user and never mutate `BATCH_*` tables.

### 6.1. Query Each Worker StepExecution Belonging to a JobInstance

```sql
SELECT
    ji.JOB_INSTANCE_ID,
    je.JOB_EXECUTION_ID,
    je.STATUS AS JOB_STATUS,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS AS STEP_STATUS,
    se.START_TIME,
    se.END_TIME,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    CASE
      WHEN se.START_TIME IS NOT NULL
       AND se.END_TIME IS NOT NULL
       AND se.END_TIME >= se.START_TIME
      THEN EXTRACT(EPOCH FROM (se.END_TIME - se.START_TIME))
      ELSE NULL
    END AS worker_duration_seconds
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME LIKE 'invoiceWorkerStep:%'
ORDER BY se.STEP_NAME, je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
```

Why filter `invoiceWorkerStep:%`? Because `invoiceManagerStep` is the **manager `StepExecution`**, not a worker partition. If you put manager and worker on the same timer and sum them, you count **overlapping** time as if it were separate work.

Actual worker step names depend on how the `Partitioner` names them, e.g., `invoiceWorkerStep:range-0007`. Do not hardcode prefixes on dashboards if your application uses a different naming convention.

### 6.2. Common Query Mistakes

1. Fetching `StepExecution`s only from the **latest `JobExecution`** after restart: omits partitions that already `COMPLETED` on the first run.
2. Counting every `STEP_NAME` row as a distinct logical partition without handling attempts: double-counts the same partition.
3. Including the manager step as a partition: corrupts counts and duration sums.
4. Using `LAST_UPDATED` as end time: that is merely the last metadata update timestamp, not completion.
5. Treating `END_TIME=NULL` as 0 seconds in percentiles: artificially makes numbers look blazingly fast.
6. Counting only `COMPLETED` without inspecting failed attempts: hides recovery time and failure rates.
7. Treating `readCount` summed across attempts as **unique records**: replays inflate counts even when the business sink deduplicates.
8. Failing to distinguish `JobInstance` and `JobExecution`: confuses reruns with restarts.
9. Forgetting clock skew or differing timezones/precision across worker nodes.
10. Running full-scan metadata queries on the primary DB every second: can **create a `JobRepository` bottleneck itself**.

## 7. SQL: Computing P50/P95 and Finding Stragglers on Completed Partitions

If the goal is a single **final successful duration** per logical partition within a `JobInstance`, pick the last successful execution per `STEP_NAME`.

```sql
WITH successful_worker_attempts AS (
    SELECT
        ji.JOB_INSTANCE_ID,
        se.STEP_NAME,
        se.STEP_EXECUTION_ID,
        EXTRACT(EPOCH FROM
          (se.END_TIME - se.START_TIME))::double precision
            AS duration_seconds,
        se.READ_COUNT,
        se.WRITE_COUNT,
        ROW_NUMBER() OVER (
          PARTITION BY ji.JOB_INSTANCE_ID, se.STEP_NAME
          ORDER BY se.END_TIME DESC, se.STEP_EXECUTION_ID DESC
        ) AS success_rank
    FROM BATCH_JOB_INSTANCE ji
    JOIN BATCH_JOB_EXECUTION je
      ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
    JOIN BATCH_STEP_EXECUTION se
      ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
    WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
      AND se.STEP_NAME LIKE 'invoiceWorkerStep:%'
      AND se.STATUS = 'COMPLETED'
      AND se.START_TIME IS NOT NULL
      AND se.END_TIME IS NOT NULL
      AND se.END_TIME >= se.START_TIME
)
SELECT
    COUNT(*) AS completed_logical_partitions,
    ROUND(AVG(duration_seconds)::numeric, 2) AS mean_seconds,
    ROUND(
      (percentile_cont(0.50) WITHIN GROUP (
          ORDER BY duration_seconds))::numeric, 2
    ) AS p50_seconds,
    ROUND(
      (percentile_cont(0.95) WITHIN GROUP (
          ORDER BY duration_seconds))::numeric, 2
    ) AS p95_seconds,
    ROUND(MAX(duration_seconds)::numeric, 2) AS max_seconds,
    SUM(WRITE_COUNT) AS write_count_of_selected_attempts
FROM successful_worker_attempts
WHERE success_rank = 1;
```

**Limitations to understand:**

- PostgreSQL `percentile_cont` uses interpolation; P95 from 4–8 partitions is rarely statistically meaningful.
- `write_count_of_selected_attempts` is **not** unique business output; if a failed partition committed a few chunks and the new attempt replayed, this sum may miss prior commits.
- If `allowStartIfComplete(true)` intentionally reruns completed steps, last success is not the whole history. For auditing, retain **all attempts**.
- This SQL does not prove all expected partitions have a completed attempt; compare against the **manifest/partition plan**.
- If a special workflow has a failed attempt after a completed attempt, picking "last successful" does not automatically mean the logical partition is stable; inspect the workflow.

### 7.1. Finding the Slowest Partitions

```sql
SELECT
    se.STEP_NAME,
    je.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    EXTRACT(EPOCH FROM
      (se.END_TIME - se.START_TIME)) AS duration_seconds
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME LIKE 'invoiceWorkerStep:%'
  AND se.START_TIME IS NOT NULL
  AND se.END_TIME IS NOT NULL
ORDER BY duration_seconds DESC NULLS LAST
LIMIT 20;
```

This query shows **slow attempts**, which may include failed attempts; useful for investigation. Do not use this list directly as a ranking of logical partitions if one partition ran multiple times.

### 7.2. Measuring Still-Running Workers

```sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.START_TIME,
    se.LAST_UPDATED,
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - se.START_TIME))
       AS observed_running_age_seconds
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME LIKE 'invoiceWorkerStep:%'
  AND se.STATUS IN ('STARTED', 'STARTING', 'STOPPING')
  AND se.START_TIME IS NOT NULL
ORDER BY observed_running_age_seconds DESC;
```

**Especially important:** a worker killed with `kill -9` can leave `STARTED` behind without updating to `FAILED`. The age column in SQL does not prove the worker is **still alive**. Cross-check separate heartbeats, pod/process ownership, broker request state, and data-plane activity.

If the DB uses `timestamp without time zone` and JVM/nodes use different timezones, `CURRENT_TIMESTAMP - START_TIME` may miscalculate age; unify timestamp storage and calculation policies. Never use this age query to trigger automated edits to `BATCH_*`.

## 8. Should You Use Built-In Micrometer Metrics?

Spring Batch integrates with Micrometer to time jobs, steps, items, and chunks. For Spring Batch **5.2.x**, documentation lists:

| Built-in metric | Type | Meaning | Typical tags in 5.2 |
| --- | --- | --- | --- |
| `spring.batch.job` | `TIMER` | `JobExecution` duration | `name`, `status` |
| `spring.batch.job.active` | `LONG_TASK_TIMER` | Active jobs | `name` |
| `spring.batch.step` | `TIMER` | `StepExecution` duration | `name`, `job.name`, `status` |
| `spring.batch.step.active` | `LONG_TASK_TIMER` | Active steps | `name` |
| `spring.batch.item.read` | `TIMER` | Item read duration | `job.name`, `step.name`, `status` |
| `spring.batch.item.process` | `TIMER` | Item process duration | `job.name`, `step.name`, `status` |
| `spring.batch.chunk.write` | `TIMER` | Chunk write duration | `job.name`, `step.name`, `status` |

Spring Batch **6.x** documents **Micrometer support/Observability**, and API/tag semantics differ somewhat from 5.2. Verify your actual version; for example, the `status` tag on 5.2 timers is often `SUCCESS`/`FAILURE`—do not assume it always equals `BatchStatus.COMPLETED`. Prometheus names are usually **normalized** (e.g., `spring_batch_step_seconds_*`) by the registry/exporter.

**What works out of the box?**

- Worker `StepExecution` duration if the worker exposes a meter registry that gets scraped and has the right **step name tag**.
- Manager step duration (in a separate series): close to manager coordination time, though not full business publish latency.
- Item read/process/chunk write timers: point out which stage is slow.
- Active long-task timers: show unfinished steps.

**What is missing by default from these timers?**

- Dispatch accepted → worker started.
- Broker queue wait per logical partition.
- Correctness/expected record counts and output reconciliation.
- Per-partition **logical** duration across failed attempts + restarts.
- Shared source snapshot/version, node generation, broker ACK/reply latency.

### 8.1. Do Not Abuse Step Name as a High-Cardinality Tag

In partitioning, step names can look like:

```text
invoiceWorkerStep:tenant-00000001
invoiceWorkerStep:tenant-00000002
...
invoiceWorkerStep:tenant-00999999
```

If a metric time series uses a `name` tag equal to **each logical partition name**, it can create **millions of time series** by partition ID. That is a major risk in distributed metrics: memory, Prometheus scrape size, query cost, and retention all spike.

Instead:

- For aggregate metrics, use `jobName`, **worker step type** (`invoiceWorkerStep`), `outcome`, and a **bounded size class** (small/medium/large) if genuinely needed.
- **Do not** use `JobExecutionId`, `StepExecutionId`, `partitionName`, `filePath`, or high-cardinality `tenantId` as histogram labels.
- Put partition IDs in **structured logs/traces/audit tables**, using exemplars if your observability stack supports them.
- Configure a `MeterFilter`/tag normalization or custom metrics with controlled cardinality; **do not let built-in step-name tags explode** across millions of partitions.
- When benchmarking individual partitions, query **`JobRepository` by job instance** rather than turning each partition into a long-lived Prometheus series.

## 9. Java: Measuring Worker Elapsed Time with StepExecutionListener

If you need self-controlled low-cardinality metrics, attach the listener to the **worker step**, not only the manager. Spring Batch 5.x offers `StepExecutionListener.beforeStep` and `afterStep`. A listener shared across multiple `StepExecution`s must be **thread-safe**.

### 9.1. Listener Pattern Without Tagging Partition ID

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class PartitionDurationListener
        implements StepExecutionListener {

    private final MeterRegistry meterRegistry;
    private final ConcurrentMap<Long, Timer.Sample> samples =
            new ConcurrentHashMap<>();

    public PartitionDurationListener(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    @Override
    public void beforeStep(StepExecution execution) {
        Long id = execution.getId();
        if (id != null) {
            samples.put(id, Timer.start(meterRegistry));
        }
    }

    @Override
    public ExitStatus afterStep(StepExecution execution) {
        Long id = execution.getId();
        Timer.Sample sample =
                id == null ? null : samples.remove(id);

        if (sample == null) {
            return null; // Preserve framework exit status.
        }

        String outcome = execution.getStatus() == BatchStatus.COMPLETED
                ? "success" : "non_success";

        String workerStepType = baseStepName(execution.getStepName());

        sample.stop(
            Timer.builder("batch.partition.worker.duration")
                 .description("Worker processing duration")
                 .tags(
                     "job", execution.getJobExecution()
                             .getJobInstance().getJobName(),
                     "worker_step", workerStepType,
                     "outcome", outcome)
                 .publishPercentileHistogram()
                 .register(meterRegistry));

        return null;
    }

    private static String baseStepName(String name) {
        int colon = name.indexOf(':');
        return colon < 0 ? name : name.substring(0, colon);
    }
}
```

The code uses `Timer.Sample.stop(...)` to record **actual duration**, rather than faking a constant duration or double-recording into two timers. `Timer.Sample` uses monotonic elapsed time from `MeterRegistry`'s clock. It measures from `beforeStep` to `afterStep`, which can differ slightly from `startTime/endTime` duration due to listener invocation points and repository commits. Do not use this sample to measure queue wait before the step starts.

**Lifecycle note:** if a worker is hard-killed, `afterStep` may not run, the sample stays in the dead process, and no completed duration is emitted; monitor active/stale executions via the repository/cluster control plane. If a singleton listener serves multiple concurrent worker steps, `ConcurrentHashMap` prevents state overwrite; `StepExecutionId` is normally already assigned by the repository before the worker runs.

### 9.2. Attaching to the Worker Step

```java
@Bean("partitionDurationListener")
PartitionDurationListener partitionDurationListener(
        MeterRegistry registry) {
    return new PartitionDurationListener(registry);
}

@Bean("invoiceWorkerStep")
Step invoiceWorkerStep(
        JobRepository repository,
        PlatformTransactionManager txManager,
        @Qualifier("invoiceReader") ItemStreamReader<InvoiceRow> reader,
        @Qualifier("idempotentInvoiceWriter") ItemWriter<InvoiceRow> writer,
        @Qualifier("partitionDurationListener")
            PartitionDurationListener listener) {

    return new StepBuilder("invoiceWorkerStep", repository)
            .<InvoiceRow, InvoiceRow>chunk(250, txManager)
            .reader(reader)
            .writer(writer)
            .listener(listener)
            .build();
}
```

`InvoiceRow`, `invoiceReader`, and `idempotentInvoiceWriter` are application-defined dependencies. This is an **illustrative Spring Batch 5.x configuration**, omitting full imports, `Job`, `DataSource`, and the manager `PartitionHandler`.

A minor note: `afterStep` can alter `ExitStatus` if it returns a non-`null` value, so the sample returns `null` to **preserve** the step result. A timing listener should not drive business status or throw exceptions hoping the framework fails the job: exceptions in `afterStep` are typically only logged under the listener contract.

### 9.3. Avoid Unbounded Histograms

`publishPercentileHistogram()` creates buckets for backend-side percentiles but also multiplies series count. With thousands of step types/outcomes, cost becomes high. Consider **bounded SLO buckets** with a few stable tags—such as 30s, 2m, and 10m thresholds; align configuration with your Micrometer version and SLAs.

If the metrics backend only stores `count/sum/max` timers without histograms, dashboards **cannot** compute accurate P95 from averages. Enable histograms/SLO buckets or compute distributions from audit SQL/batch reports.

## 10. Distinguishing Micrometer Live Metrics from JobRepository Audits

| Criterion | Micrometer/Prometheus | JobRepository SQL |
| --- | --- | --- |
| Purpose | Real-time aggregation/alerting | History of each `StepExecution` |
| Per-partition detail | Easy cardinality explosion if tagging each partition | Has `STEP_NAME`/`STEP_EXECUTION_ID` |
| Hard worker crash | Final sample may never be exported | Orphaned `STARTED` still has metadata |
| P95 across executions | Convenient via histograms if configured | SQL percentiles over chosen set |
| Restart history | Does not natively link logical attempts | Joins `JobInstance` → `JobExecution`s → Steps |
| Queue/dispatch latency | Needs custom instrumentation | No dispatch timestamp by default |
| Business correctness | Unaware of unique sink rows | Only counters; must reconcile sink |
| Retention | Depends on monitoring backend | Depends on repository cleanup |
| Cross-cluster comparison | Needs scrape/push/gateway architecture | Centralized DB if topology fits |

**Conclusion:** use Micrometer to **quickly detect tail time/overload**, use `JobRepository` to **investigate specific attempts**, and use source/sink audits to **prove business work completed accurately**.

## 11. Illustrative PromQL: P95 When Histograms Exist

If the custom `Timer` `batch.partition.worker.duration` is exported via Prometheus registry with histogram buckets and the listener's labels:

```promql
histogram_quantile(
  0.95,
  sum by (le, job, worker_step) (
    rate(batch_partition_worker_duration_seconds_bucket{
      outcome="success"
    }[30m])
  )
)
```

**This is illustrative PromQL; verify actual metric/label names at `/actuator/prometheus` and your Micrometer version.** The query only works when bucket series are exported. Low partition frequency or too narrow a time window produces noisy or NaN percentiles.

### 11.1. Sample Count per Window Matters Greatly

If only **3 successful partitions** finish within 30 minutes, a histogram "P99" chart has no reliable statistical meaning. Instead:

- Use a wider window or aggregate across multiple `JobInstance`s of the same workload class.
- Display **sample count** alongside percentiles.
- For groups of just a few partitions, use **min/median/max + a per-partition table**.
- Separate `success` and `failure`; showing only success hides time lost to retries.
- When tracking long-running partitions, add an active-age metric because histograms exclude **unfinished** jobs.

### 11.2. Investigate a Partition via Logs/Traces, Not Metric Labels

Sample log event:

```json
{
  "event": "partition-completion",
  "jobName": "invoiceImportJob",
  "jobInstanceId": 77,
  "jobExecutionId": 121,
  "stepExecutionId": 8802,
  "partitionName": "range-0007",
  "workerStepType": "invoiceWorkerStep",
  "workerGeneration": "worker-03-g2",
  "manifestId": "invoice-2026-11-v1",
  "inputRowsPlanned": 180000,
  "readCount": 180000,
  "writeCount": 179995,
  "filterCount": 5,
  "workerDurationSeconds": 311.6,
  "workerStatus": "COMPLETED",
  "dispatchToCompleteSeconds": 328.4
}
```

This is a **custom-designed log schema**, not framework-generated logging. `dispatchToCompleteSeconds` must come from reliable manager/worker instrumentation. For financial data, never log PII, full payloads, or secrets. Attach a correlation ID from dispatch to link manager and worker spans.

## 12. Counting Completion by Logical Partition Across Restarts

This is the trickiest part of metrics. Within the same `JobInstance`:

```text
JobInstance #77, manifest=M-001

JobExecution #120 (first run):
  worker:range-0000   COMPLETED  35s
  worker:range-0001   COMPLETED  41s
  worker:range-0002   FAILED     120s
  worker:range-0003   COMPLETED  38s

JobExecution #121 (restart same JobInstance):
  worker:range-0002   COMPLETED  44s

=> Logical partitions completed: 4/4
=> Completed worker attempts: 4
=> Total worker attempts: 5
=> range-0002 had 2 attempts; logical completion time was longer
   than just the 44 seconds of the final attempt.
```

If a query looks only at `JobExecution #121`, you might wrongly conclude only **1/4 partitions** finished. If a query counts **5 `StepExecution`s** as 5 partitions, it errs the other way.

### 12.1. Separate Attempt Duration from Logical Completion Latency

A partition experiences:

```text
10:00:00  First dispatch
10:00:10  Worker starts attempt #1
10:05:10  Worker attempt #1 FAILED (300 seconds)
10:10:00  Restart permitted, manager re-dispatches
10:10:20  Worker starts attempt #2
10:12:20  Attempt #2 COMPLETED (120 seconds)
10:12:23  Manager confirms completion

Final successful attempt worker duration: 120 seconds
Total worker attempt durations: 420 seconds
Recovery gap: 310 seconds from failure to restart start
End-to-end logical completion: 12 minutes 23 seconds
```

**Be careful:** the gap `10:05:10 → 10:10:20` is 310 seconds; total from `10:00:00 → 10:12:23` is 743 seconds, which differs from the sum of worker durations because of queue/restart/reply waits.

If you report only "P95 worker completion time" from completed attempts, an outage can **vanish from the chart** because failed durations and recovery gaps were excluded. Track these in parallel:

- `attempt_duration_seconds` split by success/failure.
- `logical_partition_completion_latency_seconds` from first dispatch to confirmed success.
- `restart_attempt_count` and `recovery_gap_seconds`.
- `stale_started_count` and lost-reply/timeout counters.

### 12.2. Completed Partitions Do Not Automatically Rerun on Restart

Spring Batch partitioning normally **does not rerun completed worker partitions** when restarting a `JobInstance` by default, while the manager still aggregates their status/counts from the repository. Settings like `allowStartIfComplete(true)`, custom splitters, or rerun workflows can change this behavior. Never build completion metrics assuming "every `JobExecution` contains a `StepExecution` for every partition."

### 12.3. An "All Partitions Done" Metric Needs a Manifest

```text
expectedPartitions = immutable set of partition names in manifest

completedPartitions =
  set of logical partition names with a valid completed execution
  across all JobExecutions of the JobInstance, per policy

Completion coverage =
  |completedPartitions ∩ expectedPartitions| / |expectedPartitions|
```

If a partition was never dispatched at all (missing name mapping, splitter bug), `JobRepository` may have **no row** to flag an error. To prove 100% coverage, compare against the expected names from the manifest rather than merely counting `BATCH_STEP_EXECUTION`.

**Never change name→input mapping between restarts.** If `range-0002` points to records A on the first run and records B on the next, the same step name **no longer represents the same logical partition**.

## 13. Issues When Measuring Distributed Workers: Clock Skew and Missing Events

### 13.1. Skewed Clocks Produce Negative Latency

```text
Manager clock: 10:00:05 -> dispatch
Worker clock:  09:59:58 -> start

Naive queueWait = -7 seconds  (nonsensical)
```

Do not "clamp" negative numbers to 0 and treat them as real queue wait. Record a **clock skew anomaly** and pick a different measurement source.

Recommendations:

- Standardize UTC/NTP/PTP per operational requirements.
- Measure **durations within the same process** using a monotonic clock/`Timer.Sample`.
- For cross-node spans, use distributed tracing and check skew; a span does not magically fix skewed clocks.
- If broker queue time is needed, use **broker-side timestamps/ages** with verified semantics.
- Document the clock source and observation point in metric specifications.
- Check timezone and precision when joining Java `LocalDateTime`, PostgreSQL `TIMESTAMP`, ISO UTC logs, and Unix timestamps.

### 13.2. Sudden Worker Crash

On `kill -9` or node power loss, a worker may:

- Fail to emit `afterStep`/completion metrics.
- Fail to persist `StepExecution.endTime`.
- Have committed several chunks/business sink writes while metadata remains `STARTED`.
- Leave in-flight requests/replies in the broker unacknowledged by the manager.

**Never substitute 0 for missing durations or mark `COMPLETED` by timeout.** These are **censored/missing observations**; dashboards must distinguish active/stale/unknown, and recovery runbooks must verify whether the old worker stopped or could still write.

### 13.3. Metric Scraping on Short-Lived Workers

If a worker container runs for a few seconds and exits, Prometheus pull scraping may **miss** the final timer. Relying purely on in-memory metrics can drop the fastest samples and introduce selection bias.

Depending on topology:

- Keep worker services long-lived, exposing a Micrometer endpoint for regular scraping.
- Keep per-partition audits in `JobRepository` (`StepExecution` already exists).
- Use OTLP/collector/exporter matched to the lifecycle, with proper flush/termination grace periods.
- Do not spin up standalone worker Jobs pushing every partition ID as a metric label.
- Set an observability SLA of its own: missing metrics must be detected and reconciled.

## 14. Distinguishing Scaling Mechanisms When Reading Completion Time

| Spring Batch mechanism | Separate `StepExecution` per unit of work? | How to read duration |
| --- | --- | --- |
| **Local partitioning** | **Yes** per worker partition | Each worker `StepExecution` start/end |
| **Remote partitioning** | **Yes** per worker partition | Same, plus dispatch/reply telemetry |
| **Multi-threaded step** | Usually **one** `StepExecution` for many chunks/threads | Step duration does **not** give per-thread/per-chunk duration |
| **Parallel steps / split flows** | One `StepExecution` per step in each flow | Step durations may overlap; do not sum into job wall time |
| **Remote chunking** | Workers handle **chunk requests**, without a separate `StepExecution` per chunk like partitioning | Measure chunk request/reply, worker processing, and manager `StepExecution` separately |
| **Remote step** (supported in newer versions) | Step metadata depends on the specific remote step model | Check API/version and transport semantics |

In **remote chunking**, calling `ChunkRequest.sequence` or a broker message ID a "partition ID" will break dashboards. To measure chunk completion, instrument request/reply correlation and business sink commits—**do not** assume a separate `StepExecution` per chunk.

### 14.1. Parallel Steps: Sum of Durations Does Not Equal Wall Time

Suppose two flows run concurrently:

```text
Flow A step duration = 4 minutes
Flow B step duration = 6 minutes

Total duration: 10 worker-step-minutes
Job makespan: ~6 minutes + overhead, not 10 minutes
```

The same happens when multiple partition workers run concurrently. To evaluate scaling gains, measure **job wall time + stage makespan + resource utilization** instead of merely summing `StepExecution` durations.

### 14.2. Remote Partitioning Has Another "Wait"

A worker may already be `COMPLETED` in the repository while the manager is still waiting on replies/aggregation. In that case:

- Worker duration stays unchanged.
- Manager step duration rises.
- End-to-end completion latency rises.
- The dashboard may show **100% completed yet the job is not finalized**.

Monitor manager liveness, reply queues/timeouts/correlation, and `JobRepository` state; do not blame reader/processor/writer if they already finished cleanly.

## 15. Combining Duration with Input Cost and Throughput

If partition `A` processes 20,000 records in 40 seconds and partition `B` processes 2 million records in 160 seconds:

```text
A throughput ≈ 20,000 / 40 = 500 records/s
B throughput ≈ 2,000,000 / 160 = 12,500 records/s
```

Partition B is slower in absolute completion time yet **much higher in per-record processing efficiency**. Both **load balancing** and **processing efficiency** matter.

### 15.1. Useful Normalized Metrics

| Metric | Approximate formula | Notes |
| --- | --- | --- |
| `records_per_worker_second` | committed unique items / worker duration | Needs unique sink count, not just `readCount` |
| `seconds_per_1000_items` | duration × 1000 / processed items | Skip/flag when items ≈ 0 |
| `MiB_per_second` | bytes read/written / duration | Distinguish uncompressed vs. compressed bytes |
| `time_per_file` | worker duration / files in partition | File sizes/complexity vary |
| `commits_per_second` | `commitCount` / duration | Counts commits, not data volume |
| `p95_db_wait_seconds` | tracing/timer connection wait | Separates processing from resource waits |
| `partition_size_skew` | max input size / median size | Explains duration skew before optimizing code |

**Never compare normalized metrics across different item types** while ignoring business cost; parsing a 10 MB JSON differs vastly from processing a 20-byte ID.

### 15.2. A Partition with readCount=0 Still Has a Duration

A worker opening a missing file and waiting 60 seconds for a connection before failing can have `readCount=0`. Dividing `duration/readCount` divides by 0; dropping zero-record partitions altogether hides a critical failure.

Classify `empty/zero-work`, `failed-before-read`, and `no-input-expected` separately. If business rules consider an empty partition an error, use a listener/policy to fail per contract rather than "cleaning up" metrics.

## 16. Diagnosing Slow Partitions

### 16.1. Decision Tree

```mermaid
flowchart TB
    A["Partition duration P95/max increases"] --> B{"Did partition input size increase?"}
    B -->|Yes| C["Check data skew, grouping, file sizes, source ranges"]
    B -->|No| D{"Is the worker waiting on a resource?"}
    D -->|Yes| E["DB pool, locks, filesystem RTT, API quota, broker"]
    D -->|No| F{"Did CPU/GC/serialization increase?"}
    F -->|Yes| G["Profile processor, allocations, compression"]
    F -->|No| H["Check retries, checkpoints, network, instrumentation"]
    C --> I["Re-benchmark a balanced workload"]
    E --> I
    G --> I
    H --> I
    I --> J["Reconcile data and restart semantics"]
```

### 16.2. Symptoms by Stage

| Symptom | Likely cause | Measure additionally |
| --- | --- | --- |
| Low `readCount` yet high worker duration | Waiting to open files, DB reader query, or API | File open P95, SQL query latency |
| High `readCount`, high CPU | CPU-bound parsing/transformation | CPU profiling, allocations, item process timer |
| Low `writeCount`, high `commitCount` | Chunk size too small or filters/skips | Chunk size, write latency, and business rules |
| Worker idle between chunks | DB/API contention, downstream throttling | Pool pending, 429s, retry backoff |
| Only one worker node slow | Node CPU throttling, memory/GC, network RTT | Pod metrics, GC pauses, disk/network |
| Many partitions slow simultaneously | Shared DB/storage saturated | DB wait events, WAL/IOPS, broker lag |
| Short worker duration, long dispatch latency | Executor queue / broker wait | Queue depth/age, active threads |
| Worker `COMPLETED`, manager still waiting | Reply/aggregation issue | Correlation, missing replies, DLQ |
| Long failed attempts, fast final success | Recovery gap/timeout | Attempt history + `JobOperator` logs |
| Huge partition count, tiny partitions | Dispatch/metadata overhead | `JobRepository` write rate, `StepExecution` count |
| P95 rises after scale-out | DB/API oversubscription | Cluster-wide connection budget |

**Adding workers helps only when the bottleneck is still parallelizable.** If one partition processes a single unsplittable 500 GB file, adding 20 pods will not magically split it into 20; if the DB is already saturated, adding workers slows everyone down.

## 17. Designing Alerts: Do Not Wait for JobExecution FAILED

A monitoring strategy should span three layers:

1. **SLA:** partition-group makespan and end-to-end batch publish must complete before the deadline.
2. **Performance:** max/P95 durations, queue age, normalized throughput, and resource saturation.
3. **Correctness:** expected partitions, unique business records, totals, and output versions.

### 17.1. Example Operational Rules

| Signal | Illustrative condition | Priority |
| --- | --- | --- |
| No progress | Completed partition count unchanged for 10 min while work active | High |
| Straggler | Active partition age > 3× peer P50 | Medium/High per SLA |
| Completion tail | Max completed duration > 10 min for a normally < 2 min job | Medium |
| Queue wait | P95 dispatch wait > 120 seconds | High near deadline |
| Recovery | One logical partition retried 3 times | High |
| Stale `StepExecution` | Old `STARTED` with no live worker matching | High; requires manual check |
| Manager waiting | Workers succeeded yet manager has not aggregated past timeout | High |
| Capacity | DB pending connections / 429s rise alongside P95 duration | High |
| Reconciliation | Expected vs. actual business records mismatch | Critical |
| Observability missing | Many workers emit no metrics despite repository metadata | Medium |

Thresholds are **illustrative only**, not universal recommendations. Base them on **baselines for the same workload class, business deadlines, and sample count**. Alerts should avoid splitting by every partition ID into hundreds of thousands of separate alerts; a job-level alert listing the top slow partitions with log links is far more actionable.

### 17.2. Never Auto-Kill a Worker Based Solely on a Duration Threshold

A partition running for 15 minutes might be validly processing a large file. Killing it at 10 minutes and retrying adds load and resets checkpoints. Before stopping:

- Check whether `readCount`/`writeCount` is advancing.
- Inspect input size and estimated remaining work.
- Compare resource wait, CPU, and retry activity.
- Verify whether the worker is still alive or metadata is stale.
- Confirm an idempotency/restart plan before killing.

## 18. Benchmarks: Does Increasing Worker Count Actually Reduce Makespan?

Suppose a job has **64 partition groups**, the same input snapshot, and mostly comparable groups. **Purely hypothetical** table:

| Concurrent worker slots | Group makespan | P50 worker duration | Max worker duration | Observation |
| ---: | ---: | ---: | ---: | --- |
| 1 | 128 min | 2.0 min | 3.2 min | Baseline |
| 2 | 68 min | 2.0 min | 3.5 min | Near-linear speedup |
| 4 | 36 min | 2.1 min | 4.0 min | Headroom remains |
| 8 | 21 min | 2.2 min | 5.5 min | Shared DB starts slowing |
| 16 | 18 min | 2.9 min | 8.0 min | Diminishing returns |
| 32 | 23 min | 4.5 min | 10.2 min | DB contention/429s rise |

From 8 to 16 workers, makespan drops 21 → 18 minutes while the average partition gets **slower**. Pushing to 32 drives makespan back up to 23 minutes—a clear sign scale-out is saturating downstream systems.

### 18.1. Variables to Hold Constant

- **Same snapshot/manifest and partition mapping** across benchmark runs.
- Same application build, business logic, DB schema, and writer semantics.
- Same dataset size distribution; never compare a run containing one giant file against a run of tiny files.
- Keep chunk size fixed while varying worker count; tune chunk size separately afterward.
- Document cold/warm caches and storage/network locality.
- Control DB connection pools, broker prefetch, autoscaling, and retry policies.
- Every run must include timeouts, reconciliation, and error counts.
- Measure **worker durations, queue waits, makespan, `JobExecution` runtime, and business publish time**.
- Repeat enough times for P95/P99 to be meaningful; avoid concluding from a single run.

### 18.2. Calculating Speedup and Parallel Efficiency

```text
speedup(N) = makespan_at_1_worker / makespan_at_N_workers

parallel_efficiency(N) = speedup(N) / N
```

From the hypothetical table, at 8 workers:

```text
speedup(8) = 128 / 21 ≈ 6.10
parallel_efficiency(8) ≈ 6.10 / 8 ≈ 76.2%
```

This measures overall benchmark efficiency under equivalent assumptions—it does **not** prove every node ran at 76% CPU. If retries occur or partition sizes shift across runs, the formula still computes a number, yet the efficiency comparison no longer shares the same baseline.

## 19. Failure Injection: Measuring Completion Across Restarts

A benchmark table containing only successful `StepExecution` durations skips the most critical time in distributed systems: **recovering from failures**.

### 19.1. Minimal Test Scenarios

| Test ID | Fault / load | Expected metrics and data |
| --- | --- | --- |
| T01 | No faults, 16 uniform partitions | Durations close together, makespan near lower bound |
| T02 | One partition has 10× input | Max duration/skew reflects the straggler |
| T03 | 4-thread pool, 100 logical partitions | Queue/dispatch wait is measurable, zero lost `StepExecution`s |
| T04 | Reduced DB pool capacity | Worker durations grow alongside DB wait |
| T05 | Worker throws before commit | Failed attempt duration/status tracked separately |
| T06 | Hard worker crash | Stale `STARTED` or missing end; never recorded as 0 seconds |
| T07 | Worker commits then loses reply | Manager wait rises, sink dedupes/reconciles properly |
| T08 | Manager crashes while workers run | Quiesce/fence before restart, history accurate |
| T09 | Restart same `JobInstance` | Previously completed partitions still count toward coverage |
| T10 | Force new `JobInstance` via `run.id` | Dashboard distinguishes rerun, does not merge attempts wrongly |
| T11 | Broker queue backlog | Queue wait rises while worker processing may stay flat |
| T12 | One worker node CPU throttled | Slow partitions correlate with node metrics |
| T13 | Missing Micrometer scrape | `JobRepository` audit still intact |
| T14 | Clock skew between nodes | Does not display negative queue waits as valid data |
| T15 | Input file/manifest changed on restart | Fails mismatch, does not mix durations from different inputs |
| T16 | Duplicate side effect after retry | Reconciliation FAILS even if status is `COMPLETED` |

### 19.2. Separating Pre-Commit and Post-Commit Fault Timing

- Throwing an exception **inside `ItemWriter.write`** typically rolls back the chunk transaction.
- To inject a fault **after DB COMMIT but before reply**, instrument the broker/network or a fault hook **after commit is proven**, then drop the reply or kill the worker.
- Post-commit faults can leave the manager waiting, trigger restart and replay while the first worker attempt already processed the data. Duration and correctness must be verified together.

### 19.3. Sample Test Report

```text
Scenario: T07 post-commit reply loss
JobInstance: 77
Manifest: invoice-2026-11-v1
Expected logical partitions: 16
Completed logical partitions after restart: 16
Total worker StepExecution attempts: 17
Failed/unknown worker attempts: 1
Completed worker duration P50: 48s
Longest completed worker duration: 91s
Longest logical partition completion latency: 9m20s
Manager dispatch-to-finalize: 12m30s
Business output unique IDs: expected == actual
Duplicate external effects: 0
Clock-skew anomalies: 0
Outcome: PASS
```

Numbers in this report are **illustrative only**, not an actual run. If source coverage cannot be proven or it is unclear whether an old worker is still running, report `BLOCKED/INCONCLUSIVE` instead of `PASS`.

## 20. Case Study: 50 Million Records, One Partition Dragging On

An organization ingests **50 million records** from 100 CSV files into a database. 16 worker pods execute 100 logical partitions. The job usually finishes in 35 minutes, yet one day 99 partitions complete in 30 minutes and the last partition runs for 50 more minutes.

### 20.1. Observed Data

- `p0..p98`: median worker duration 4 minutes; 300k–600k records/partition.
- `p99`: 5 million records, file has quoted newlines, slow parsing, and output writer hits DB lock waits.
- `p99` started 6 minutes late because the broker request dispatched after the initial burst.
- One failed attempt of `p99` ran 22 minutes, followed by restart and a completed attempt taking 18 minutes.
- The old dashboard showed only the last completed attempt at **18 minutes**, hiding dispatch wait and recovery.

### 20.2. Investigation Across Clocks

1. **`JobRepository` SQL**: fetch all `StepExecution`s for the same `JobInstance`; confirm `p99` had two attempts.
2. **Manager dispatch logs**: determine queue wait and reply acknowledgement timing.
3. **Per-partition cost**: compare input rows, file bytes, data complexity, and expected processing time.
4. **Worker telemetry**: inspect CPU, GC, file-open latency, DB lock waits, and retries/backoff.
5. **Source correctness**: verify manifest did not change across restarts and `p99` mapped to the exact same file/range.
6. **Sink reconciliation**: duplicate key conflicts, unique record count, and business totals.
7. **Makespan**: distinguish slowness caused by a straggler from slowness caused by all workers saturating together.

### 20.3. Optimization Directions

- If a large file **can be safely split along record boundaries**, split it before creating the manifest of a **new `JobInstance`**; never alter mappings mid-restart.
- If the file is unsplittable, consider upstream sharding or splittable columnar/row-group formats.
- If DB lock waits dominate, optimize writers/bulk updates, transaction/chunk sizes, and key ownership.
- Reduce contention via admission/connection budgets rather than blindly adding workers.
- Add **max active age, logical completion latency, failed attempt count, and queue wait** to dashboards—not just P50 successful worker duration.
- Re-test under the same workload class and data snapshot, and reconcile business outputs.

**A valid optimization** lowers makespan and error rates **without compromising data correctness**. If P95 drops only because failed partitions were excluded or input grouping changed incompatibly, that is not a proven improvement.

## 21. Runbook When Partition Completion Time Breaches SLA

### Step 1 — Identify the Run

Record `jobName`, `JobInstanceId`, current `JobExecutionId`, identifying parameters, and `manifestId`. Were there prior restarts? If so, do not look only at the latest execution.

### Step 2 — Count Logical Partitions Correctly

Get expected names from the immutable manifest. Join `JobRepository` for completed/failed/running/missing partitions across `JobExecution` history. Do not treat `BATCH_STEP_EXECUTION` row count as expected partition count.

### Step 3 — Classify the Latency

Is slowness in **worker processing**, **dispatch wait**, **manager reply/aggregation**, **recovery gap**, or **business publish**? Without dispatch instrumentation, report **UNKNOWN**—do not guess from `startTime - createTime`.

### Step 4 — Find the Critical Path

Inspect top max durations, active ages, and input sizes. Separate a volume-driven straggler from an abnormally slow worker.

### Step 5 — Check Resource Saturation

Check CPU/GC, DB pool pending, locks, network/storage RTT, HTTP 429s, broker queue depth/unacked, `JobRepository` latency, and worker pod generation.

### Step 6 — Verify Real Progress

Are `READ_COUNT`/`WRITE_COUNT` increasing? They may advance only per chunk commit. Combine business sink progress and telemetry; do not treat `LAST_UPDATED` as a flawless heartbeat.

### Step 7 — Decide on Intervention

If a worker is making valid progress and close to completion, do not kill it merely for high duration. If the worker is dead and metadata is stale, quiesce/fence the old process, reconcile the sink, and follow the recovery path supported by your Spring Batch version. Never manually edit `BATCH_*` as a routine action.

### Step 8 — Controlled Restart

Keep the manifest, partition names, source version, and identifying parameters unchanged; never bump `run.id` to fake a restart. Writers must be idempotent because chunks/partitions may replay after a crash.

### Step 9 — Reconcile and Publish

Verify expected vs. actual unique business rows, totals/checksums, side effects, all partitions completed, and publish markers. Duration metrics only measure performance—**they never replace correctness checks**.

### Step 10 — Record Benchmark Results

Record P50/P95/max, makespan, worker counts, queue waits, DB/API capacity, failed attempts, and which action actually helped. Distinguish gains from cache warm-up or different inputs from gains due to code/config changes.

## 22. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "One worker `StepExecution` duration equals total partition latency from dispatch." | Queue/dispatch/reply/recovery time may not be inside that duration. |
| "`lastUpdated - startTime` is completion time." | `lastUpdated` is not an end time. |
| "`endTime=NULL` means the partition ran 0 seconds." | It may still be running or orphaned by a crash. |
| "Summing 16 partition durations gives `JobExecution` time." | Partitions run in parallel; you need makespan. |
| "Good P50 means the job definitely finishes early." | A single straggler can dictate the entire group. |
| "P99 from 4 partitions is highly reliable." | Sample size is too small; show max and a detail table. |
| "Only successful attempts matter." | Failed durations and recovery gaps also consume SLA budget. |
| "Restart creates a new `JobInstance`." | A valid restart creates a new `JobExecution` for the same `JobInstance`. |
| "Post-restart `JobExecution` must contain every previously completed partition." | Completed partitions are usually retained from the prior run. |
| "Counting `STEP_EXECUTION_ID`s = number of partitions." | One partition can have multiple attempts. |
| "Manager step duration is a single worker partition duration." | The manager coordinates and waits on many workers. |
| "Remote chunking has a separate `StepExecution` per chunk." | It does not follow the remote partitioning model; use chunk-level telemetry. |
| "An empty queue means completion latency is 0." | Unacked/in-flight work or active stragglers may still remain. |
| "`readCount / duration` is always business throughput." | Filters, skips, replays, or side effects make it differ from unique output. |
| "Adding workers always makes partitions faster." | Shared DB/API contention can increase durations. |
| "`@StepScope` measures per-thread duration accurately." | It is scoped to `StepExecution`, not thread-level duration. |
| "Every partition ID should be a Prometheus tag." | Can cause a cardinality explosion. |
| "An in-memory Micrometer Timer suffices for audit on worker crash." | Final samples may never export on a hard kill. |
| "Subtracting clocks between two nodes is always accurate." | Clock skew/timezones can yield negative latency. |
| "Partition `COMPLETED` guarantees valid data." | Must reconcile sink, manifest, and business totals. |
| "Faster duration on changed input is still a fair benchmark." | Workload is no longer equivalent. |
| "On prolonged timeout, mark `SUCCESS` to clear the dashboard." | Hides failures and risks lost or duplicate side effects. |

## 23. Self-Check Questions

**Q1.** A partition starts on the worker at 10:02 and finishes at 10:05, while the manager dispatched it at 10:00. What are worker duration and dispatch-to-worker-end?

*Hint:* Worker duration is **3 minutes**; dispatch-to-worker-end is **5 minutes** if clocks are synchronized. Queue wait is roughly **2 minutes**, excluding reply time.

**Q2.** Four partitions have worker durations of 20s, 21s, 22s, and 300s, all starting at t=0. Roughly what is the job phase makespan?

*Hint:* At least **300 seconds**; the mean worker duration of about **90.75 seconds** does not reflect the critical path.

**Q3.** A restarted job has 10 partitions; 8 completed in the first execution, 2 failed and then completed in the next execution. How many partitions does a query filtering only the second execution see?

*Hint:* It may see only **two** new worker `StepExecution`s. To measure logical coverage, query all attempts across the **same `JobInstance`**.

**Q4.** A worker is killed, leaving `STARTED` and `END_TIME=NULL` in the repository. Should this partition's duration be included in completed P95 as 0?

*Hint:* No. That is an active/stale/unknown observation; verify process and recovery state separately.

**Q5.** Given the `spring.batch.step` timer, do you already know manager dispatch wait?

*Hint:* Not by default. The worker timer measures the step, whereas dispatch/queue wait requires additional instrumentation.

**Q6.** Why shouldn't you attach `partitionName=customer-00000001` to a histogram creating millions of tags?

*Hint:* Metric cardinality and scrape/retention costs will explode; use low-cardinality tags and look up detailed IDs via logs/`JobRepository`.

**Q7.** Worker duration grows when scaling workers from 8→32, while CPU remains low and DB pool pending rises. What is the likely bottleneck?

*Hint:* Database connections, locks, or I/O are saturated; adding workers can degrade performance further.

**Q8.** Why does `writeCount/duration` differ from unique business throughput after a restart?

*Hint:* Workers may reprocess already-committed items, filters, or skips; sinks with idempotent UPSERTs and external effects require independent reconciliation.

## 24. Production Checklist

- [ ] Defined **worker duration**, **dispatch wait**, **end-to-end partition latency**, **makespan**, and **publish time** separately.
- [ ] Dashboards distinguish `StepExecution` `createTime/startTime/endTime/lastUpdated` and `status`.
- [ ] Active/stale executions with `endTime=NULL` are excluded from completed percentiles.
- [ ] Distributions separate success/failure, failed attempts, and recovery gaps.
- [ ] Distinguished `JobInstance`, `JobExecution`, and logical partition names.
- [ ] Completed logical partitions are counted across **all executions of the `JobInstance`**.
- [ ] Expected partition names come from a **stable manifest/split plan**, not metadata rows alone.
- [ ] Manager `StepExecution` is not counted as a worker partition.
- [ ] Micrometer/observability tested against the exact Spring Batch 5.x/6.x version in use.
- [ ] Worker metrics are actually exported and scraped from remote JVMs/pods.
- [ ] Metric tags exclude high-cardinality partition IDs, file paths, and `JobExecution` IDs.
- [ ] Histogram/SLO buckets and sample counts suffice for P95/P99; never assume default `Timer` provides P95.
- [ ] Logs/traces capture partition ID, `StepExecutionId`, worker generation, and proper correlation.
- [ ] For distributed timestamps, clock sources/timezones are standardized and cross-node durations verified.
- [ ] Latency breakdown covers queue/executor/broker, processing, reply, and recovery if SLAs require it.
- [ ] Benchmarked worker counts 1–2–4–8–16 under the same snapshot and resource budget.
- [ ] Partition sizes/input costs are classified to identify meaningful skew.
- [ ] Worker `@StepScope` readers and transaction semantics fit concurrent execution.
- [ ] Measured CPU/GC, DB pool, source I/O, and API quotas alongside worker durations.
- [ ] Active-age/no-progress monitoring and stale `STARTED` runbooks are in place.
- [ ] Tested manager/worker crashes, lost broker replies, and restarts on the same `JobInstance`.
- [ ] Never manually edit `BATCH_*` metadata to make dashboards look "clean."
- [ ] Never declare completion from `BatchStatus.COMPLETED` alone without business reconciliation.
- [ ] Alerts exist for makespan/deadline, max straggler age, queue wait, attempts, and data mismatches.
- [ ] Dashboards explicitly label units (ms/s/min), time windows, sample counts, and normalization.
- [ ] `JobRepository` and metrics backend retention suffice for multi-restart analysis.

## References

- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): `spring.batch.step`, `spring.batch.step.active`, and built-in tags.
- [Spring Batch 6.x — Micrometer Support](https://docs.spring.io/spring-batch/reference/spring-batch-observability/micrometer.html): metrics/observability in newer versions.
- [Spring Batch — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, timestamps, and counters.
- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, `PartitionHandler`, worker `StepExecution`, and restart semantics.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): Java local/remote partitioning and resource constraints.
- [Spring Batch — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata persistence and transactions.
- [Spring Batch — Database Schema Appendix](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, and `BATCH_STEP_EXECUTION` tables.
- [Spring Batch — StepExecutionListener API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecutionListener.html): `beforeStep`, `afterStep`, and `ExitStatus`.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, `ItemStream`, and restarts.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, `Timer.Sample`, histograms, and SLOs.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile distributions and tradeoffs.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): `histogram_quantile`, bucket aggregation, and sample count.
- [PostgreSQL — Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html): `percentile_cont` ordered-set aggregate.
- [PostgreSQL — Window Functions](https://www.postgresql.org/docs/current/functions-window.html): `ROW_NUMBER()` for selecting attempts.

> **Key point to remember:** **Partition completion time** is meaningful only when you specify **from which milestone to which milestone**, whether the subject is a **worker attempt or a logical partition**, and whether the metric includes **queue, reply, and restart** time. Combine **`StepExecution` timestamps + low-cardinality Micrometer timers + per-partition audits + business reconciliation**, monitor **max/stragglers and makespan** alongside P50/P95, and optimize the true bottleneck without compromising Spring Batch correctness.
