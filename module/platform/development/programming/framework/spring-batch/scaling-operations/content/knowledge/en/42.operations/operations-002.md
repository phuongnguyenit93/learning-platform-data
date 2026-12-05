# Checking Running JobExecutions in Spring Batch

In operational environments, asking "Is the Spring Batch job running?" is not simply checking whether a Java process is alive. A job may execute asynchronously, split into multiple steps, run concurrently across multiple threads, or distribute partitions to workers. Sometimes metadata still reads `STARTED` even though the process has crashed; conversely, the manager may be waiting for a reply while workers are still processing data.

This lesson belongs to the **Operations** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module and focuses on identifying running `JobExecution` instances, reading execution states accurately, analyzing progress, and distinguishing active jobs from hung jobs. This is foundational for monitoring high-volume workloads, measuring bottlenecks, operating multi-threaded steps, parallel steps, partitioning/remote processing, and making safe stop, retry, or restart decisions.

## 1. Distinguishing Job, JobInstance, and JobExecution

Spring Batch has three concepts that should be clarified immediately when querying:

| Concept | Explanation | Example |
| --- | --- | --- |
| `Job` | Batch job definition: job name, step configuration, and flow. | `dailySettlementJob` |
| `JobInstance` | A logical business run identified by **job name and identifying JobParameters**. | Daily transaction settlement for `2026-11-25`. |
| `JobExecution` | A **specific execution attempt** of a JobInstance, with its own ID, status, start/end times, and metadata. | Execution `815` failed, and a restart later created execution `823` for the same instance. |
| `StepExecution` | An execution of a step inside a JobExecution, storing step progress and status. | Step `aggregatePayments` of execution `823`. |

A job named `dailySettlementJob` can have multiple concurrent `JobExecution` instances corresponding to **different JobInstances** (such as different business dates), if the system allows it. Conversely, Spring Batch prevents two `JobExecution` instances from running concurrently for the same active `JobInstance` through `JobRepository` enforcement.

**When asking "is it running?", always clarify the scope:** are you querying by `Job` name, by a set of `JobParameters`/JobInstance, or by a specific `JobExecution` ID? Each can yield a different answer.

## 2. Observation Sources: JobRepository, Runtime, and Target Systems

`JobRepository` is where Spring Batch stores job and step metadata, typically through `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and related parameter/`ExecutionContext` tables.

However, to draw an accurate real-world conclusion, distinguish between:

1. **Recorded status:** the most recently persisted `JobExecution.status` in the JobRepository.
2. **Process health:** are the JVM/container/job launcher and workers still alive, with active threads or blocked threads?
3. **Processing progress:** are `readCount`, `writeCount`, `commitCount`, checkpoints, logs, and target system outputs advancing?
4. **Distributed orchestration:** are request/reply queues, consumers, brokers, and partitions making progress?

For example: `JobExecution.status = STARTED` indicates that metadata was saved with a running status. That **does not prove** workers are still alive at inspection time. After an abrupt machine crash, metadata might not transition to `FAILED`; runtime signals and recovery mechanisms are required.

`JobRepository` and `JobExplorer` provide durable metadata queryable from monitoring processes; logs, tracing, and metrics help verify liveness and pinpoint bottlenecks.

## 3. Properly Understanding BatchStatus Values

Common statuses for `JobExecution` and `StepExecution`:

| `BatchStatus` | Operational meaning | Considered running per metadata? |
| --- | --- | --- |
| `STARTING` | Execution created and entering the startup phase. | Yes. |
| `STARTED` | Execution has begun and has not been marked complete. | Yes. |
| `STOPPING` | Stop requested; stopping may still be waiting for a checkpoint or processing boundary. | Yes, in the process of stopping. |
| `STOPPED` | Execution has stopped. | No. Can be restarted if conditions allow. |
| `COMPLETED` | Execution ended successfully per job/step rules. | No. |
| `FAILED` | Execution failed. | No. Can be evaluated for restartability. |
| `ABANDONED` | Marked as abandoned; do not assume it can be restarted like `FAILED`. | No. |
| `UNKNOWN` | Status cannot be reliably determined; investigate before acting. | Cannot be concluded from status alone. |

In Spring Batch, `BatchStatus.isRunning()` treats active lifecycle states such as `STARTING`, `STARTED`, and `STOPPING` as running. It checks **the state of the metadata record**, not a JVM heartbeat.

In addition to `BatchStatus`, there is `ExitStatus`, which represents **the outcome or flow-control condition** of a step or job. For example, an `ExitStatus` can carry a custom exit code used for conditional branching. When checking whether a job is running, prioritize `BatchStatus`; when diagnosing causes and deciding next steps, also inspect `ExitStatus` and error descriptions.

**Note:** `END_TIME = NULL` is common while an execution is running, but is insufficient to confirm it is actively running. An execution can die abruptly without updating `END_TIME`.

## 4. Standard Approach: Using JobExplorer to Find Running Executions

`JobExplorer` is Spring Batch's read-only metadata API. When your application has access to the `JobRepository`, this is the cleanest way to list running executions by **job name** without coupling to database-specific table names or SQL dialects.

In Spring Batch 5.x, the core method is:

```java
Set<JobExecution> executions =
    jobExplorer.findRunningJobExecutions("dailySettlementJob");
```

The result reflects `JobExecution` records marked as running in repository metadata at query time. It may include executions "stuck" in `STARTED` after a crash; do not rely on this result alone as proof that a process is alive.

### 4.1. Example service for inspection and logging

The sample below uses Java 17 and Spring Batch 5.x APIs:

```java
import java.util.Comparator;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.stereotype.Service;

@Service
public class RunningJobInspector {

    private static final Logger log =
            LoggerFactory.getLogger(RunningJobInspector.class);

    private final JobExplorer jobExplorer;

    public RunningJobInspector(JobExplorer jobExplorer) {
        this.jobExplorer = jobExplorer;
    }

    public void inspect(String jobName) {
        var executions = jobExplorer.findRunningJobExecutions(jobName);

        if (executions.isEmpty()) {
            log.info("No execution marked as running for job={}", jobName);
            return;
        }

        executions.stream()
                .sorted(Comparator.comparing(JobExecution::getId))
                .forEach(execution -> {
                    log.info(
                        "job={} executionId={} instanceId={} status={} "
                            + "startTime={} endTime={} exitStatus={}",
                        jobName,
                        execution.getId(),
                        execution.getJobInstance().getId(),
                        execution.getStatus(),
                        execution.getStartTime(),
                        execution.getEndTime(),
                        execution.getExitStatus());

                    for (StepExecution step : execution.getStepExecutions()) {
                        log.info(
                            "executionId={} stepId={} step={} status={} "
                                + "read={} written={} skipped={} commits={} "
                                + "rollbacks={} lastUpdated={}",
                            execution.getId(),
                            step.getId(),
                            step.getStepName(),
                            step.getStatus(),
                            step.getReadCount(),
                            step.getWriteCount(),
                            step.getSkipCount(),
                            step.getCommitCount(),
                            step.getRollbackCount(),
                            step.getLastUpdated());
                    }
                });
    }
}
```

Key details to note:

- Returning an empty set means **the repository currently records no running execution** for that job name; it does not mean the job has never run. To inspect history, use the appropriate `JobInstance`/`JobExecution` lookup APIs.
- `JobExecution.getStepExecutions()` returns the steps recorded so far in the execution. If the job just entered `STARTING`, there may be no `StepExecution` yet.
- `startTime`, `endTime`, and `lastUpdated` may be `null`, depending on the lifecycle stage and update status.
- Log only monitoring-relevant fields. `JobParameters` or `ExecutionContext` may contain sensitive data; avoid logging them in full unnecessarily.
- A loaded `JobExecution` object does not auto-refresh over time. Call `JobExplorer` again whenever you need a fresh snapshot.
- For scheduled jobs, use an internal endpoint or scheduled monitor with a sensible polling interval; avoid hammering the DB at excessive frequency.

### 4.2. Checking by ID to verify a specific run

If you already have an ID, such as `823`:

```java
JobExecution execution = jobExplorer.getJobExecution(823L);

if (execution == null) {
    // Does not exist or cannot be retrieved for this ID in the repository.
} else {
    boolean runningInMetadata = execution.getStatus().isRunning();
    // Also inspect steps, timestamps, progress, and runtime health.
}
```

Querying by ID prevents confusing a new execution with an older run of the same job name. In an operations console, display **job name, instance ID, execution ID, status, start time, and last update** side by side.

If a job runs via `TaskExecutorJobLauncher` or an asynchronous scheduler, the value returned right at launch does not confirm completion. Query `JobExplorer` again whenever you need updated status.

## 5. SQL Queries Against Metadata Tables During Production Investigations

When Java APIs are not directly accessible, operators can inspect Spring Batch tables using a **read-only** account. The examples below assume the standard Spring Batch 5.x metadata schema; schema names, table prefixes, and permissions vary by deployment.

### 5.1. List running JobExecutions by job name

```sql
SELECT
    ji.JOB_NAME,
    je.JOB_INSTANCE_ID,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.EXIT_CODE,
    je.CREATE_TIME,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED
FROM BATCH_JOB_EXECUTION AS je
JOIN BATCH_JOB_INSTANCE AS ji
    ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = 'dailySettlementJob'
  AND je.STATUS IN ('STARTING', 'STARTED', 'STOPPING')
ORDER BY je.CREATE_TIME DESC, je.JOB_EXECUTION_ID DESC;
```

Sample output:

| JOB_EXECUTION_ID | STATUS | START_TIME | LAST_UPDATED | What to do? |
| ---: | --- | --- | --- | --- |
| 823 | STARTED | 02:00:05 | 02:17:42 | Check steps and progress rate. |
| 799 | STOPPING | 01:30:00 | 01:45:10 | Check stop request, cleanup, and workers. |

Timestamps in the table are **illustrative examples**. Depending on database and application timezone configuration, normalize UTC/offsets before computing runtime duration or concluding staleness.

To view the **most recent run**, including `COMPLETED` or `FAILED`, remove the status filter and limit results using your database's syntax. However, "most recent run" and "currently running" are two distinct queries.

### 5.2. Inspect all steps of an execution

```sql
SELECT
    se.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.EXIT_CODE,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.FILTER_COUNT,
    se.READ_SKIP_COUNT,
    se.PROCESS_SKIP_COUNT,
    se.WRITE_SKIP_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.START_TIME,
    se.END_TIME,
    se.LAST_UPDATED
FROM BATCH_STEP_EXECUTION AS se
WHERE se.JOB_EXECUTION_ID = 823
ORDER BY se.STEP_EXECUTION_ID;
```

Evaluate the following:

- Which steps are `COMPLETED`, and which are still `STARTED`, `STOPPING`, or `FAILED`?
- Across consecutive samples, are `READ_COUNT`/`WRITE_COUNT`/`COMMIT_COUNT` increasing?
- Are `ROLLBACK_COUNT` and skips climbing abnormally?
- Is one specific partition taking much longer than the rest, or have all stalled together?
- How long has the step been running compared to historical baselines and SLAs?

`LAST_UPDATED` is when metadata was last updated, **not an independent heartbeat**. For very long chunks or custom tasklets that do not flush metadata frequently, this timestamp may look stale even while the thread is actively working. Never mark a job as failed automatically just because the timestamp age exceeds a generic threshold.

### 5.3. Find potentially "stale" records (PostgreSQL illustration)

```sql
SELECT
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.START_TIME,
    je.LAST_UPDATED
FROM BATCH_JOB_EXECUTION AS je
JOIN BATCH_JOB_INSTANCE AS ji
    ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.STATUS IN ('STARTING', 'STARTED', 'STOPPING')
  AND je.LAST_UPDATED < CURRENT_TIMESTAMP - INTERVAL '30 minutes'
ORDER BY je.LAST_UPDATED;
```

This is only a **screening** query. A running job might not update its `BATCH_JOB_EXECUTION` row while steps are executing. Check `BATCH_STEP_EXECUTION.LAST_UPDATED`, counters, metrics, and runtime signals before drawing conclusions. A 30-minute threshold must be tuned to chunk cadence, tasklet behavior, actual duration, and SLA targets; do not use it as a blanket rule to kill or restart jobs.

## 6. "Running" Differs from "Making Progress" and "Alive"

Consider four signals:

| Signal | Question | Example |
| --- | --- | --- |
| `BatchStatus` in JobRepository | Is the execution **recorded** as running? | `STARTED` |
| JVM/container/worker health | Are the process and threads still alive? | Pod Running, worker heartbeat present |
| Data progress | Are there new items/commits or new checkpoints? | `READ_COUNT` increases after 1 minute |
| Resources and orchestration | Is it blocked on DB, queues, locks, I/O, or APIs? | Thread `WAITING`, queue backlog growing |

Commonly confused scenarios:

| Observation | Likely interpretation | Verification path |
| --- | --- | --- |
| `STARTED` + increasing read/write | Job is genuinely making progress. | Monitor throughput and ETA. |
| `STARTED` + static counters, high CPU | Possibly heavy CPU work, GC, retries, or tight loops. | Thread dump, CPU/GC profile, retry logs. |
| `STARTED` + static counters, low CPU | Possibly waiting on DB locks, APIs, broker, thread pool, or I/O. | Thread dump, timeouts, DB waits/locks, broker metrics. |
| `STARTED` + no matching process/worker | Stale metadata possibly left behind after a crash. | Check deployment, scheduler, restart history, and JobRepository. |
| Prolonged `STOPPING` | Stop request has not reached a safe stopping point. | Inspect chunks/tasklets, workers, and commit times. |
| `FAILED` yet messages/workers still processing | Distributed pipeline may not have drained completely. | Verify request/reply, broker retries, impact on target data. |

**Operational rule:** `STATUS='STARTED'` is a trigger to **investigate further**, not sufficient proof of a healthy job. Unchanged counters over a few seconds also do not imply a hung job if chunks are large or batch steps are working.

## 7. Tracking Actual Progress from StepExecution

`StepExecution` metadata provides very useful counters:

| Counter | Meaning | When to alert? |
| --- | --- | --- |
| `readCount` | Number of items returned by the reader. | Flat for too long compared to the reading step's baseline. |
| `writeCount` | Number of items written per step logic. | Reads increase while writes do not, after accounting for filtering. |
| `filterCount` | Items filtered out by the processor. | Sudden spike compared to expected data distribution. |
| `skipCount` | Total skipped items when enabled on a fault-tolerant step. | Exceeds error budget or concentrated in a single partition. |
| `commitCount` | Number of chunk/step commits per metadata. | Unusually flat; inspect chunk size/transactions. |
| `rollbackCount` | Number of rollbacks. | Continuously rising, potentially cratering net throughput. |

Counters are scoped to a **specific StepExecution**. On restart, Spring Batch typically creates a new `JobExecution` and new `StepExecution` records per restart lifecycle; do not sum all historical records to infer unique items processed. Retries, rollbacks, and non-transactional side effects further diverge raw counter sums from actual target data.

### 7.1. Estimating throughput from two snapshots

Suppose for the same `StepExecution ID = 9125`:

| UTC Time | `READ_COUNT` | `WRITE_COUNT` | `COMMIT_COUNT` |
| --- | ---: | ---: | ---: |
| 02:10 | 300,000 | 299,000 | 600 |
| 02:15 | 450,000 | 448,500 | 900 |

Over five minutes, average read throughput:

\[
T_{\text{read}} =
\frac{450{,}000-300{,}000}{5\times60}
=500\text{ items/sec}
\]

Average write throughput:

\[
T_{\text{write}} =
\frac{448{,}500-299{,}000}{5\times60}
\approx498.3\text{ items/sec}
\]

If a step is expected to read 900,000 items and speed remains steady, estimated remaining time at 02:15:

\[
ETA\approx\frac{900{,}000-450{,}000}{500}
=900\text{ seconds}=15\text{ minutes}
\]

**ETA assumptions:** total workload is known and relatively fixed; measured interval speed is representative; partitions are not heavily skewed; excludes startup, finalization, retries, failures, and downstream step bottlenecks. In distributed jobs, total completion time usually depends on the **slowest partition**, not simply total read count divided by aggregate throughput.

### 7.2. Establishing baselines to detect anomalies

Record duration, throughput, P50/P95 latency, record counts, run time, and application version. A job processing 10 million rows takes different time than one processing 100 thousand rows; alerting solely on static duration triggers false positives as workloads fluctuate. A better combination:

- `items/sec` or `MB/sec` rate compared against comparable workloads.
- Time elapsed without a new commit compared against P95 chunk duration.
- Skip/rollback/retry rates and read/write error rates.
- Remaining time budget before the SLA deadline.
- CPU, heap, connection pool, locks, network, broker, and DB health.

## 8. Parallel or Distributed Spring Batch: What Else to Inspect?

### 8.1. Multi-threaded step

A step can use multiple threads to process chunks. `StepExecution` gives aggregate counters for the step, but does not show what each thread is doing or whether any thread is blocked. When suspecting a hang, inspect thread dumps, task executor queues, connection pools, transaction locks, and reader/writer thread safety.

**Do not equate** "8 threads configured" with "actively processing 8 chunks." Threads may be waiting on I/O or starved of connections; `StepExecution` counters alone do not explain that.

### 8.2. Parallel steps

A job may have multiple flows/steps running concurrently. `JobExecution` remains `STARTED` while some steps are `COMPLETED` and others are `STARTED`. Inspect **all StepExecutions**, flow dependencies, and whichever step is blocking job completion.

### 8.3. Local partitioning and remote partitioning

In partitioning, the manager creates multiple partition step executions. With **remote partitioning**, workers can run in separate JVMs/machines. The manager must receive results from workers via reply messages or by polling `JobRepository`, depending on configuration.

```mermaid
flowchart TD
    A["JobExplorer: JobExecution STARTED"] --> B["Inspect manager StepExecution"]
    B --> C["List partition StepExecutions"]
    C --> D["Partition 1: COMPLETED"]
    C --> E["Partition 2: STARTED"]
    C --> F["Partition 3: COMPLETED"]
    E --> G["Check worker / broker / DB / checkpoint"]
    G --> H["Assess progress, timeouts, and restartability"]
```

To determine why a JobExecution is still running, check independently:

1. **Manager:** how many partitions is it still waiting on, and are reply/timeout limits reasonable?
2. **Workers:** which partitions are `STARTED`, and are worker counters and logs advancing?
3. **Broker:** are request queues, reply queues, consumers, retries/DLQ, and correlation behaving properly?
4. **Shared repository:** do manager and workers point to the same metadata database, and are status updates delayed or locked?
5. **Business target:** transactions, locks, and write throughput across all workers.

When a worker dies after committing data but before sending its reply, the manager may remain waiting or time out. Do not conclude a partition has not run solely because a reply is missing. Verify repository state and target data before replaying messages.

### 8.4. Remote chunking

Remote chunking dispatches batches of items to workers for processing. The manager may remain `STARTED` while awaiting chunk replies. When investigating, inspect pending chunks, request/reply channels, retries, deduplication capabilities, and worker writer throughput. This differs from the `StepExecution` reply model of remote partitioning.

## 9. Playbook for Investigating an Overly Long JobExecution

Below is a practical runbook for on-call operators.

### Step 1 — Identify the exact execution

Record **job name**, identifying parameters of the JobInstance, `jobInstanceId`, `jobExecutionId`, current status, schedule, and deadline. Avoid confusing an old execution with a newly triggered scheduled run.

### Step 2 — Capture a metadata snapshot

Using `JobExplorer` or read-only SQL, record:

- JobExecution: `status`, `startTime`, `endTime`, `lastUpdated`, `exitStatus`.
- StepExecutions: `status`, counters, `lastUpdated`, step ordering/dependencies.
- Partitions: expected/completed/running/failed counts.
- Margin until SLA and remaining data volume.

Take another snapshot after an interval **aligned with commit cadence** to measure deltas, rather than relying on a single snapshot.

### Step 3 — Inspect runtime and dependencies

Cross-check JVM/container metrics, thread dumps, CPU/GC, heap, DB connection pools, DB locks, exception logs, API timeouts, broker backlog/consumers, and network. For distributed workers, check every worker receiving partitions, not just the manager.

### Step 4 — Diagnose the root cause

Use the scenario table in Section 6 to distinguish:

- Work is progressing normally, but workload volume is larger than expected.
- Resource contention is throttling throughput or causing backpressure.
- Partition data skew causes one worker to run far longer than others.
- Continuous retries/rollbacks due to bad data or connectivity errors.
- Worker died while metadata status never transitioned.
- Lost replies or correlation mismatch leaving the manager waiting indefinitely.

### Step 5 — Choose a safe action

Before deciding to stop/restart, verify continuation safety and duplicate-write risks at the target. If work is progressing without breaching SLA, continued monitoring may be the right call. If a clear failure exists, perform a controlled stop, restore dependencies, or execute the approved recovery runbook.

**Do not directly edit `STATUS` in metadata tables** to "unlock" or force an execution from `STARTED` to `FAILED`. Metadata tables enforce lifecycle constraints, version/optimistic locking, and `ExecutionContext`; manual tampering easily breaks restartability. For inconsistent post-crash states, follow a tested recovery procedure and confirm no worker is still writing data.

### Step 6 — Verify after recovery

Verify old/new executions, counters, checkpoints, target data, duplicate records, DLQ, and SLA outcome. Document timestamps and root cause to prevent recurrence.

## 10. Stopping and Restarting: What to Verify

`JobOperator` exposes operational APIs such as `stop(executionId)` and `restart(executionId)` in supported Spring Batch versions. These are **state-mutating system operations**; invoke them only with supporting evidence and operational authorization.

Key differences to remember:

- **Stop** is a controlled stop request. Not every step stops immediately: work may need to finish the current transaction/chunk or check the stop flag at an appropriate boundary.
- **Restart** creates a new execution respecting JobInstance semantics and existing metadata. Spring Batch uses step status and `ExecutionContext` to determine which steps must rerun per configuration.
- **Rerunning with different identifying parameters** usually creates a different JobInstance; it is not equivalent to restarting a failed execution.
- **Broker redelivery** in remote processing is a separate case; it may replay data writes if writers are not idempotent.
- **Do not restart until certain the old workers have stopped.** If an old process is still writing while metadata is stale, two concurrent streams can race, duplicate writes, or corrupt correctness.

After calling stop, re-read metadata by ID to verify `STOPPING` transitions to `STOPPED`, then check workers and target data. Never infer that stopping succeeded solely because the API accepted the request.

If a job terminates as `FAILED`, read `ExitStatus`, relevant stack traces, and step statuses to determine whether the error is retryable or requires data remediation. For `UNKNOWN` or corrupted metadata, halt automatic restarts and investigate first.

## 11. Designing Dashboards and Alerts for JobExecution

Dashboards should quickly answer: **which jobs are running, since when, which step is active, how far along it is, how much time remains before the deadline, and whether any worker is unhealthy**.

| Display field | Data source | Usage |
| --- | --- | --- |
| `jobName`, `jobInstanceId`, `jobExecutionId` | JobRepository/JobExplorer | Distinguish jobs and individual runs. |
| `status`, `startTime`, duration | JobExecution | Track lifecycle and long-running jobs. |
| Step/partition list + status | StepExecution | Pinpoint specific bottlenecks. |
| `readCount`, `writeCount`, `commitCount` | StepExecution | Measure progress deltas over time. |
| Runtime/container/worker health | Orchestrator, application metrics | Verify processes are alive. |
| CPU/GC, DB wait, pool usage, API errors | APM/metrics | Diagnose throughput degradation. |
| Request/reply queues, retries, DLQ | Broker | Investigate remote partitioning/chunking. |
| SLA deadline, projected ETA | Scheduler + observed progress | Prioritize incident response. |

Alerts more useful than "`STATUS=STARTED` for over 5 minutes":

- Job duration or ETA exceeds expected workload/SLA thresholds.
- One partition exceeds historical P95 duration while sibling partitions have finished.
- Multiple consecutive intervals with zero new commits **plus** abnormal error/wait signals.
- Continuously climbing `ROLLBACK_COUNT`, skips, or retries.
- Metadata shows `STARTED` while no matching runtime remains, after ruling out execution on another worker.
- Reply queue/backlog climbing and manager timing out.
- `FAILED`/`STOPPED` rates by job or instance rising above baseline.

Metrics tagged with `jobName`, `stepName`, and status are well-suited for aggregation. Avoid tagging every time series with `jobExecutionId` or `stepExecutionId` due to high cardinality; use structured logs and tracing for granular IDs. Be careful not to expose `JobParameters` containing personal data on dashboards or in logs.

## 12. Common Mistakes When Checking Running Jobs

1. **Checking only the Java process:** a live process does not guarantee progress; the job may be locked or waiting on a broker.
2. **Checking only `STARTED`:** crashes can leave stale metadata behind.
3. **Using `END_TIME IS NULL` to conclude running:** null also appears while still starting up or when a failure never updated the status.
4. **Inspecting only `JobExecution`:** misses failed or skewed steps/partitions.
5. **Summing counters across all restarts:** confuses attempted items with unique items processed.
6. **Applying identical timeouts to all jobs:** workloads, chunk durations, and SLAs vary, so thresholds must vary too.
7. **Assuming a job is hung solely from an old `LAST_UPDATED`:** metadata is not a heartbeat; correlate with actual progress and runtime state.
8. **Restarting immediately when no reply arrives:** the worker may have committed data and only lost the reply signal.
9. **Editing Spring Batch tables directly with SQL:** breaks status consistency, versions, and checkpoints.
10. **Confusing JobInstance with JobExecution:** accidentally creates a new run and processes data twice.
11. **Assuming more workers always raise throughput:** source/target DBs, pools, thread safety, and brokers may be the real bottleneck.

## 13. Practice Scenario: One Partition "Stuck"

A `dailySettlementJob` with `jobExecutionId = 823` is expected to finish in 30 minutes. The manager splits work into four partitions:

| Partition | Status after 20 minutes | `readCount` | `commitCount` | Observation |
| --- | --- | ---: | ---: | --- |
| `p0` | `COMPLETED` | 250,000 | 500 | Finished. |
| `p1` | `COMPLETED` | 250,000 | 500 | Finished. |
| `p2` | `STARTED` | 90,000 | 180 | Flat for 8 minutes. |
| `p3` | `COMPLETED` | 250,000 | 500 | Finished. |

`JobExecution` and the manager step are `STARTED`. On the worker running `p2`, CPU is low, the DB connection pool is exhausted, and thread dumps show threads waiting for connections. Here, the top priority investigation targets pool usage, long-running transactions, lock/connection leaks, and effective concurrency. Do not blindly add more workers: doing so can worsen connection starvation.

**Self-check questions:**

1. Why is `JobExecution.status = STARTED` expected even though three partitions are already `COMPLETED`?
2. Which metric indicates `p2` has slow progress, and why does even a single slow partition extend total duration?
3. What additional evidence do you need to distinguish DB connection exhaustion from a dead worker?
4. Why should you not restart `823` immediately while worker `p2` may still have pending transactions?
5. If `p2` has an old `LAST_UPDATED` because a single chunk takes 10 minutes to commit, how should monitoring interpretation adjust?

**Answer hints:** `JobExecution` completes only after step flows and required partitions aggregate according to job rules; measure per-partition progress, check runtime and target resources, wait for verified stop status, and only then decide on recovery/restart.

## 14. Operational Checklist Across Monitoring Phases

| Phase | Items to verify |
| --- | --- |
| **Before scheduled run** | No unresolved stale executions; sources/targets and brokers ready; sufficient batch window. |
| **Right after launch** | JobInstance/JobExecution ID created properly; `STARTING → STARTED` transition; steps started. |
| **During execution** | Duration, throughput, counter deltas, slow partitions, DB/broker/worker health, SLA pacing. |
| **When abnormally slow** | Capture snapshots, check threads/DB locks/retries, compare with baseline runs; isolate root cause. |
| **On stop/fail** | Confirm terminal status, committed data, checkpoints, and restart preconditions. |
| **After completion** | Terminal job and step statuses, total items processed, business reconciliation, open alerts, total duration. |

## 15. References for APIs and Implementation

- [Spring Batch Reference – JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): job repository and metadata configuration.
- [Spring Batch Reference – JobExplorer / JobOperator](https://docs.spring.io/spring-batch/reference/job/advanced-meta-data.html): metadata querying and operational actions.
- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, and distributed processing.
- [JobExplorer Java API (Spring Batch 5.2)](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/explore/JobExplorer.html): `findRunningJobExecutions` and single execution lookup by ID.
- [BatchStatus Java API (Spring Batch 5.2)](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/BatchStatus.html): status enum values and `isRunning()`.
- [JobExecution Java API (Spring Batch 5.2)](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/JobExecution.html): lifecycle info, status, and `StepExecution` relationships.

> **Key Takeaway:** Checking running JobExecutions starts with `JobExplorer` or metadata SQL, but operational conclusions must combine repository status, `StepExecution` progress, JVM/worker health, dependencies, and target data. An execution marked "running" in metadata tables may have lost its worker, while a "slow" execution may still be legitimately making progress. Stop/restart decisions are safe only after verifying both sides.
