# Viewing Pending Partitions in Spring Batch

When a Spring Batch job is split into multiple partitions, operators often need a quick answer to: **which partitions have completed, which are currently running, and which are still waiting to be processed?** This question becomes especially important when increasing `gridSize`, capping worker counts, using a `TaskExecutor`, or orchestrating partitions remotely. Misreading the state can lead to falsely concluding a job is hung, over-allocating threads, or launching duplicate work.

This lesson belongs to the **Operations** section of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for high-volume workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, preserving thread safety, guaranteeing retry/restartability, and selecting architectures aligned with real resource limits. The goal here is to establish a method for **observing pending partitions** accurately enough for day-to-day operations and incident triage.

## 1. Understanding the Term "Pending"

**`PENDING` is not a standard `BatchStatus` value in Spring Batch.** Statuses such as `STARTING`, `STARTED`, `STOPPING`, `STOPPED`, `COMPLETED`, `FAILED`, `ABANDONED`, and `UNKNOWN` are what batch metadata uses. The word *pending* is how operators describe a partition **scheduled for processing that has not yet begun actual execution**.

Distinguish between three scenarios:

| Scenario | Observable signals | Interpretation |
| --- | --- | --- |
| Partition has a `StepExecution`, not yet started | Step record exists; may be `STARTING` with `START_TIME` still `NULL` | **Pending candidate**; cross-check with executor or queue |
| Partition is planned but has no visible step record | Present in expected partition list, missing from metadata snapshot | **Not yet visible in repository**; may not be created yet or transaction uncommitted |
| Task submitted to executor/broker but worker has not picked it up | Queue depth or pending message count rises; worker shows no progress | **Waiting for resources/orchestration**; metadata alone cannot prove root cause |

A `FAILED` or `STOPPED` partition **is not automatically pending**. It may be a candidate for restart, but only once a restart mechanism actually schedules it to rerun can it be considered waiting for a new run turn. Similarly, `STARTED` with flat counters could indicate slow work, locking, or lost connectivity; do not relabel it as pending.

> **Principle:** metadata tells you `StepExecution` status; the executor/broker tells you queue depth and worker availability. To conclude *why it is pending*, you usually must inspect both.

## 2. Where Do Partitions Appear in the Processing Flow?

In a partitioned step, the manager creates or retrieves `StepExecution` records corresponding to partitions. `PartitionHandler` dispatches them to workers; workers process their assigned data slice and persist results back to metadata according to the deployment architecture.

```mermaid
flowchart LR
    P[Partitioner creates data partitions] --> M[Manager step / splitter]
    M --> R[(JobRepository)]
    M --> H[PartitionHandler]
    H --> Q[TaskExecutor or broker]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    W1 --> R
    W2 --> R
    R --> O[JobExplorer / monitoring query]
    Q --> O
```

For example: data is split into 8 partitions, but the executor only has 2 threads. Two partitions can start running immediately while the remaining partitions wait for a free thread. At a given instant, the metadata list may reflect a few `STARTED` and several `STARTING` records; the exact snapshot shifts depending on record creation timing, transaction commits, and when workers actually begin executing.

There is no guarantee that **`gridSize = 8` always creates exactly 8 pending records** in every deployment. The actual number of partitions is determined by the `Partitioner`; creation order, dispatch order, restarts, and metadata persistence timing also affect the snapshot.

## 3. Identifying the Right Job Execution and Partition Names

Before querying, confirm the identifying keys:

- **`JOB_INSTANCE_ID`** represents a job paired with its identifying parameters.
- **`JOB_EXECUTION_ID`** represents one specific run of the job. On restart, a new `JobExecution` typically appears under the same `JobInstance`.
- **`STEP_EXECUTION_ID`** identifies a single step execution; each partition is tracked via its corresponding `StepExecution`.
- **`STEP_NAME`** is the step name in the repository. Partitions are commonly named like `workerStep:partition0`, `workerStep:partition1`, etc., though exact names depend on the configured step and partitioner.

**Always filter by a specific `JOB_EXECUTION_ID`**, while matching your application's partition naming convention. Filtering only by `JOB_INSTANCE_ID` or step name prefix can mix previous runs with the current restart. Before relying on a prefix like `workerStep:`, verify the actual names stored in the repository for the running job.

## 4. Inspecting Snapshots from Metadata Tables

Spring Batch normally persists `StepExecution` rows in `BATCH_STEP_EXECUTION`. With the default schema, the following SQL lists partitions for a single run:

```sql
-- Sample parameters:
-- :jobExecutionId = 42015
-- :partitionNamePattern = 'workerStep:%'
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.CREATE_TIME,
    se.START_TIME,
    se.END_TIME,
    se.LAST_UPDATED,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
  AND se.STEP_NAME LIKE :partitionNamePattern
ORDER BY se.CREATE_TIME, se.STEP_EXECUTION_ID;
```

This illustrative SQL uses **named parameters**. Bind parameters using a JDBC/SQL client that supports them; if running directly in a console, substitute placeholders according to your database's syntax. The `BATCH_` prefix may also be customized per environment.

To find **pending candidates**, you can add a filter:

```sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.CREATE_TIME,
    se.LAST_UPDATED
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
  AND se.STEP_NAME LIKE :partitionNamePattern
  AND se.STATUS = 'STARTING'
  AND se.START_TIME IS NULL
ORDER BY se.CREATE_TIME, se.STEP_EXECUTION_ID;
```

This query returns **candidates**, not an official Spring Batch-certified pending list. A partition may briefly sit in `STARTING` during initialization, prior to dispatch, or while awaiting a worker; or it may be stuck before transitioning to `STARTED`. Moreover, partitions whose records have not yet been committed will not appear in SQL results.

For an overall summary, group counts by status:

```sql
SELECT se.STATUS, COUNT(*) AS PARTITION_COUNT
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
  AND se.STEP_NAME LIKE :partitionNamePattern
GROUP BY se.STATUS
ORDER BY se.STATUS;
```

To inspect **wait duration**, you can measure from `CREATE_TIME` to the observation timestamp for records lacking `START_TIME`. Do not equate this duration with true queue wait time: `CREATE_TIME` is recorded when metadata is created, which may not coincide with when a message was published or a task was submitted.

### When expected partitions are missing

Do not immediately assume missing records mean a worker failure. Check whether the manager reached the partition step, whether the `Partitioner` returned all expected keys, whether the step-execution creation transaction committed, whether partition names match your query prefix, and whether the partition list changed on restart. To count partitions **not yet created**, you need an *expected partition keys* set sourced from the run's configuration/manifest and compare it against actual `STEP_NAME` values; `BATCH_STEP_EXECUTION` itself does not store an independent expected list for comparison.

## 5. Inspecting via `JobExplorer` in a Java Application

In Spring Batch, `JobExplorer` provides a **read-only** interface for viewing metadata. The example below targets Java 17+ and Spring Batch 5+, taking a `jobExecutionId` and the resolved worker step name prefix:

```java
import java.time.LocalDateTime;
import java.util.Comparator;
import java.util.List;

import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.stereotype.Service;

@Service
public class PartitionPendingInspector {

    private final JobExplorer jobExplorer;

    public PartitionPendingInspector(JobExplorer jobExplorer) {
        this.jobExplorer = jobExplorer;
    }

    public List<PartitionView> snapshot(long jobExecutionId, String workerStepName) {
        JobExecution job = jobExplorer.getJobExecution(jobExecutionId);
        if (job == null) {
            throw new IllegalArgumentException("Unknown jobExecutionId: " + jobExecutionId);
        }

        String partitionPrefix = workerStepName + ":";

        return job.getStepExecutions().stream()
                .filter(step -> step.getStepName().startsWith(partitionPrefix))
                .map(step -> new PartitionView(
                        step.getStepName(),
                        step.getStatus(),
                        step.getStartTime(),
                        step.getLastUpdated(),
                        step.getReadCount(),
                        step.getWriteCount(),
                        classify(step)))
                .sorted(Comparator.comparing(PartitionView::name))
                .toList();
    }

    private String classify(StepExecution step) {
        if (step.getStatus() == BatchStatus.STARTING
                && step.getStartTime() == null) {
            return "PENDING_CANDIDATE";
        }
        if (step.getStatus() == BatchStatus.STARTED) {
            return "RUNNING_OR_BLOCKED";
        }
        if (step.getStatus() == BatchStatus.COMPLETED) {
            return "DONE";
        }
        if (step.getStatus() == BatchStatus.FAILED
                || step.getStatus() == BatchStatus.STOPPED) {
            return "NEEDS_RESTART_DECISION";
        }
        return "INSPECT";
    }

    public record PartitionView(
            String name,
            BatchStatus status,
            LocalDateTime startTime,
            LocalDateTime lastUpdated,
            long readCount,
            long writeCount,
            String classification) {
    }
}
```

Abbreviated sample output:

| Partition | `BatchStatus` | Operational classification | Next suggestion |
| --- | --- | --- | --- |
| `workerStep:partition0` | `COMPLETED` | `DONE` | No further dispatch needed |
| `workerStep:partition1` | `STARTED` | `RUNNING_OR_BLOCKED` | Monitor `READ_COUNT`, `WRITE_COUNT`, update timestamp |
| `workerStep:partition2` | `STARTING` | `PENDING_CANDIDATE` | Check queue/executor and creation timestamp |
| `workerStep:partition3` | `FAILED` | `NEEDS_RESTART_DECISION` | Check error and restart policy |

The `JobExplorer` result is a **point-in-time snapshot**, not a live status stream. If your system uses a different partition naming scheme, replace `startsWith` with a more exact matching rule. For tens of thousands of partitions, consider paginated SQL queries or controlled metric aggregation to avoid repeatedly loading every `StepExecution`.

## 6. Cross-Checking with Executors, Brokers, and System Resources

A `STARTING` status does not explain **why** a partition has not started running. Depending on your deployment model, measure additionally:

| Model | What to observe | Common explanation |
| --- | --- | --- |
| Local partitioning with `TaskExecutor` | Active thread count, queue size, pool size, rejected tasks | Partitions are queued because the worker pool is busy or executor lacks capacity |
| Remote partitioning via broker | Ready/pending messages, unacked/in-flight messages, consumer count, redeliveries, worker heartbeats | Messages not yet consumed, too few consumers, or worker consumed without replying |
| Workers reading/writing a database | Active/waiting connection pool, DB locks, query latency, deadlocks/timeouts | Worker is running but blocked on I/O, easily mistaken for pending |
| Multiple concurrent jobs | Shared worker count, CPU/memory, container/pod limits | Resource contention across multiple executions |

Note: an **unacked/in-flight** message has typically already been picked up by a consumer, so do not simply add it to unconsumed messages to infer "pending not yet started." Each broker/executor defines queue depth and update lag differently. Use the actual metric names, semantics, and units of your platform.

A useful per-`jobExecutionId` dashboard displays: partitions visible in repository, counts by `BatchStatus`, `PENDING_CANDIDATE` count, oldest candidate age, queue depth, active workers, `FAILED` count, plus `READ_COUNT`/`WRITE_COUNT` and `LAST_UPDATED` of running partitions. Poll snapshots at a moderate cadence (e.g., every 15–30 seconds during investigation) adjusted to real load; there is no need to query metadata multiple times per second.

## 7. Analyzing a Realistic Scenario

Suppose a job processes 40 million records, the `Partitioner` splits them into **8 partitions**, and the `TaskExecutor` allows at most **2 partitions running concurrently**. After the manager dispatches work, you observe:

| Metric | Value at observation time |
| --- | ---: |
| Expected partitions | 8 |
| `COMPLETED` | 0 |
| `STARTED` | 2 |
| `STARTING` with no `START_TIME` | 6 |
| Busy worker threads | 2/2 |
| Executor queue | 6 queued tasks (per live metrics) |

Here, six partitions are very likely **waiting their turn due to concurrency limits**. This can be completely normal behavior, not an incident. The right assessment is to check whether the two running partitions are making steady progress, achieving good throughput, and freeing threads so the next partitions can begin.

If after several minutes the two partitions remain `STARTED` with unchanged `READ_COUNT`, `WRITE_COUNT`, and `LAST_UPDATED` while the queue stays full, inspect worker thread dumps, connection pools, database locks, I/O waits, and error logs. If the queue is empty yet six `STARTING` candidates persist, check submit/dispatch failures, transactions, manager/worker health, and whether metadata failed to sync as expected. **Do not automatically increase pool size** before identifying the bottleneck; raising concurrency can overload the DB or worsen contention.

When restarting a job after failure, re-analyze under the **new run's `JOB_EXECUTION_ID`** and review partition states from the prior run to explain restart decisions. Never simply grab the `FAILED` list and force-run the same partition concurrently; Spring Batch must govern restart mechanics and data boundaries to prevent duplicate processing.

## 8. Runbook: Handling Long-Waiting Partitions

1. **Confirm the execution:** obtain the exact `JOB_EXECUTION_ID`, manager/worker step names, and job start time; verify whether the manager is still `STARTED` or stopped.
2. **Capture a metadata snapshot:** list `STEP_NAME`, `STATUS`, `CREATE_TIME`, `START_TIME`, `LAST_UPDATED`, and progress counters. Separate `STARTING` + `START_TIME IS NULL` candidates from `FAILED`/`STOPPED` partitions.
3. **Compare against expected partition keys:** confirm the partition count and keys expected by the `Partitioner` for this execution; locate missing partition records and verify naming conventions.
4. **Check orchestration signals:** inspect queue depth, active workers, broker consumers/unacked messages, timeouts, retries, and submit/dispatch errors for your local or remote architecture.
5. **Inspect progress and resources:** compare at least two snapshots to verify whether completed partition counts are rising; correlate CPU, memory, DB pools, DB locks, I/O, and error logs.
6. **Decide on remediation:** if workers are busy and advancing, wait for capacity; if bottlenecked, resolve the bottleneck; if failed, follow standard stop/restart procedures grounded in reader/processor/writer idempotency and restart design.
7. **Verify post-action:** pending partition count decreases, `COMPLETED` increases, `FAILED` partitions are handled per policy, and no duplicate side effects occur.

Example practical alert condition: `PENDING_CANDIDATE > 0` continuously for 5 minutes **while** zero partitions transition to `STARTED`/`COMPLETED`, or queue depth climbs steadily while active workers equal 0. The 5-minute threshold is purely illustrative; calibrate it to chunk duration, SLA, grid size, and actual startup behavior to avoid false alarms when data volume varies widely across partitions.

## 9. Common Observation Mistakes

- **Assuming `STARTING = PENDING` in all cases:** `STARTING` also covers pre-execution setup, or may linger due to an error before the worker reports `STARTED`.
- **Counting every `StepExecution` as a partition:** the table also stores the manager step and other steps; filter strictly by partition naming group.
- **Ignoring `JOB_EXECUTION_ID`:** data across restarts can get mixed together, making partition counts appear to grow or shrink nonsensically.
- **Inferring pending via `gridSize - COMPLETED`:** this subtraction lumps together running, failed, stopped, and uncreated partitions; `gridSize` also does not necessarily equal the actual partition count.
- **Trusting only the queue:** the queue only shows what the broker/executor sees; it does not reflect complete processing state and metadata.
- **Treating `LAST_UPDATED` as an absolute heartbeat:** update frequency depends on transactions, commit intervals, and how workers persist metadata; lack of updates over a short span does not prove a worker is dead.
- **Scaling out before measuring the bottleneck:** adding workers can exhaust connection pools, increase lock contention, or hit resource limits.

## 10. Self-Check Practice Exercise

**Scenario:** a remote partitioning job creates 12 partitions. A repository snapshot shows 3 `COMPLETED`, 4 `STARTED`, 4 `STARTING` with no start time, and 1 `FAILED`. The broker reports 4 ready messages and 0 unacked; 4 consumers are actively processing and throughput continues rising.

Answer the following:

1. How many **pending candidates** exist based on the metadata rule in this lesson?
2. Why should you not conclude the job is hung just because several `STARTING` partitions remain?
3. Should the `FAILED` partition be counted as pending? What is the next operational step?
4. If ready messages stay unchanged for a long time, which metrics and logs should you check before adding workers?

**Reference hints:** (1) There are **4 candidates**; (2) four workers are still processing and making progress, so ready messages may simply be waiting for capacity; (3) the `FAILED` partition requires checking exceptions and restart policy, not automatically counting as pending; (4) check processing throughput, per-partition runtime, data skew, consumer health, connection pools, CPU/memory, DB locks, and retry/redelivery stats.

When operating Spring Batch at scale, the best "pending partitions list" is an **evidence-backed operational classification**: identify the exact run, inspect `StepExecution` metadata, cross-check queues/executors, and track progress over time. This approach distinguishes normal queuing, worker starvation, resource bottlenecks, and dispatch failures before you intervene in the system.
