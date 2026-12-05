# Aggregating BatchStatus from workers

## 1. Why must PartitionStep aggregate worker status?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, partitioning lets you process large data workloads with multiple workers executing independent data slices concurrently. A manager-side **PartitionStep** coordinates work while each worker runs its own `StepExecution`. The question is: if one worker finishes, three other workers are still running, and one later fails, **how should the manager determine the overall step status?**

Spring Batch uses **aggregating `StepExecution` instances** from workers to update the manager's outcome. The standard aggregator is `DefaultStepExecutionAggregator`, implementing the `StepExecutionAggregator` interface. It combines worker `BatchStatus`, `ExitStatus`, and execution counters so the manager has a unified outcome for job orchestration and operations.

After this lesson, you will be able to:

- Distinguish `BatchStatus`, `ExitStatus`, and `FlowExecutionStatus` in partitioning.
- Trace the path from `Partitioner`, `PartitionHandler`, and worker `StepExecution` instances to `StepExecutionAggregator`.
- Explain why **a single failed partition can fail the manager**, even when many other partitions succeeded.
- Track individual workers and the manager's aggregated result in `JobRepository`, avoiding double-counting.
- Configure local partitioning in Spring Batch 5.x and read outcomes on the manager.
- Design safe retry/restart when some data has already been committed by other workers.
- Assess the impact of timeouts, missing replies, custom aggregators, and real resource constraints.

> **Core principle:** The **manager PartitionStep**'s status reflects the aggregated outcome from worker executions. `BatchStatus` describes the execution lifecycle, while `ExitStatus` supports outcome interpretation and flow routing. Status aggregation **does not create a single shared transaction** and does not by itself verify business data accuracy.

## 2. Which objects have status?

Suppose 1,000 records must be processed, split into four ranges:

| Unit | Illustrative step execution name | Data | Independent status |
| --- | --- | --- | --- |
| Manager | `paymentManager` | Orchestration and aggregation | Manager's `StepExecution.status` |
| Worker 0 | `paymentWorker:partition0` | IDs 1–250 | Partition 0's `StepExecution.status` |
| Worker 1 | `paymentWorker:partition1` | IDs 251–500 | Partition 1's `StepExecution.status` |
| Worker 2 | `paymentWorker:partition2` | IDs 501–750 | Partition 2's `StepExecution.status` |
| Worker 3 | `paymentWorker:partition3` | IDs 751–1,000 | Partition 3's `StepExecution.status` |

Each worker has its own `ExecutionContext` to hold data boundaries and checkpoints. `JobRepository` records metadata for the manager alongside each worker. Consequently, a single `JobExecution` can contain multiple rows in `BATCH_STEP_EXECUTION`, including one manager row and the partition rows.

```mermaid
flowchart TD
    J["JobExecution"] --> M["Manager StepExecution<br/>paymentManager"]
    M --> P["Partitioner + Splitter"]
    P --> H["PartitionHandler"]
    H --> W0["worker:partition0<br/>COMPLETED"]
    H --> W1["worker:partition1<br/>COMPLETED"]
    H --> W2["worker:partition2<br/>FAILED"]
    H --> W3["worker:partition3<br/>COMPLETED"]
    W0 --> A["StepExecutionAggregator"]
    W1 --> A
    W2 --> A
    W3 --> A
    A --> R["Aggregated manager result<br/>typically FAILED"]
    R --> JR["JobRepository<br/>manager / worker metadata"]
```

The diagram shows an **orchestration** relationship: worker `StepExecution` instances do not become child records inside one manager transaction. Each partition retains its own lifecycle; the aggregator collects results and records the overall state once the handler finishes gathering outcomes per its contract.

### Component responsibilities

| Component | Responsibility |
| --- | --- |
| `Partitioner` | Produces map of partition name → `ExecutionContext`; one partition corresponds to one logical slice of work |
| `StepExecutionSplitter` | Determines which worker `StepExecution` instances to initialize or rerun based on metadata |
| `PartitionHandler` | Dispatches worker executions to an executor or remote processes; collects results per the handler contract |
| `StepExecutionAggregator` | Aggregates status and counters from the supplied worker executions into the manager execution |
| `JobRepository` | Persists status, `ExitStatus`, counters, checkpoints, and history for manager/workers |
| `Job` / flow | Uses the manager step's final outcome to decide whether to advance to the next step or branch on failure |

## 3. How do BatchStatus and ExitStatus differ?

### 3.1. `BatchStatus`: execution lifecycle state

`BatchStatus` is a Spring Batch enum used on `JobExecution` and `StepExecution`. Common values:

| BatchStatus | Operational meaning |
| --- | --- |
| `STARTING` | Preparing to start |
| `STARTED` | Started, currently running |
| `STOPPING` | Processing stop request |
| `STOPPED` | Stopped before completion |
| `COMPLETED` | Completed according to execution mechanics |
| `FAILED` | Execution failed |
| `ABANDONED` | Execution marked abandoned under administrative/special lifecycle handling |
| `UNKNOWN` | Indeterminate status; requires investigation |

Never treat `STOPPED`, `ABANDONED`, or `UNKNOWN` as success. These statuses require dedicated operational and recovery policies.

### 3.2. `ExitStatus`: outcome used for transitions

`ExitStatus` is a step's terminal outcome, containing `exitCode` and `exitDescription`. Normally a finished step has code `COMPLETED` and a failed step has code `FAILED`; applications can create custom business codes such as `COMPLETED_WITH_WARNINGS`.

In partitioning, **both `BatchStatus` and `ExitStatus` are aggregated**, yet they are not the same field and you should not rely solely on the exit code string to infer exact lifecycle state. With custom listeners/transitions, `ExitStatus` can be extended or altered.

### 3.3. `FlowExecutionStatus`: outcome used for flow routing

At the job flow level, Spring Batch uses execution status to evaluate `.next(...)`, `.on(...).to(...)`, `.fail()`, or `.stop()`. In the normal success path:

```text
Worker executions -> Aggregator -> Manager StepExecution
                                      |
                                      v
                            Job flow decision
                                      |
               +----------------------+------------------+
               |                                         |
            success                                   failure
               |                                         |
        next(validateStep)                      does not take next
```

Do not design logic like "publish as long as three out of four workers completed," unless the business **explicitly permits missing data** and you define custom status/flow handling, reconciliation, compensation, and restart logic. The default model must handle failed partitions.

## 4. What does DefaultStepExecutionAggregator aggregate?

Spring Batch interface:

```java
import java.util.Collection;
import org.springframework.batch.core.StepExecution;

public interface StepExecutionAggregator {
    void aggregate(
        StepExecution result,
        Collection<StepExecution> executions
    );
}
```

`result` is the manager `StepExecution` to update; `executions` are the worker `StepExecution` instances supplied for aggregation. The default `DefaultStepExecutionAggregator` combines:

- **`BatchStatus`:** computes an aggregated status according to Spring Batch precedence rules; if a worker fails, the manager cannot be considered normally completed simply because other workers succeeded.
- **`ExitStatus`:** merges worker exit statuses. Spring Batch supports `ExitStatus.and(...)` to combine outcomes; custom codes can affect flow transitions.
- **Counters:** sums worker counters such as `readCount`, `writeCount`, `filterCount`, skip counts, `commitCount`, and `rollbackCount` onto the manager result.

This is aggregation of **execution metadata**. It does not re-run business logic, scan written records to catch gaps/duplicates, or coordinate already-committed worker transactions.

### Case 1: all succeed

| Worker | `BatchStatus` | Read count | Write count |
| --- | --- | ---: | ---: |
| `partition0` | `COMPLETED` | 250 | 250 |
| `partition1` | `COMPLETED` | 250 | 250 |
| `partition2` | `COMPLETED` | 250 | 250 |
| `partition3` | `COMPLETED` | 250 | 250 |
| **Manager (aggregated outcome)** | **`COMPLETED`** | **1,000** | **1,000** |

The figures are **illustrative** for a worker chunk step reading/writing all 250 items/partition. They are not fixed outcomes: a processor may filter, a writer may skip/retry, a chunk may roll back, and total counts reflect specific execution attempts.

### Case 2: one worker fails

| Worker | `BatchStatus` | Read count | Write count |
| --- | --- | ---: | ---: |
| `partition0` | `COMPLETED` | 250 | 250 |
| `partition1` | `COMPLETED` | 250 | 250 |
| `partition2` | `FAILED` | 180 | 100 |
| `partition3` | `COMPLETED` | 250 | 250 |
| **Manager (typical aggregated outcome)** | **`FAILED`** | **930** | **850** |

In this example, one failed partition causes **the overall status to fail**. Still, `COMPLETED` partitions may have successfully committed data; those transactions do not automatically roll back when the manager receives `FAILED`. Illustrative counts alone also cannot tell you the exact final record count in the database after multiple retries.

### Case 3: incomplete results received

If a remote worker disconnects, a broker holds requests, or the handler times out, the manager may **not receive the complete set of terminal statuses**. The outcome then depends on the `PartitionHandler`, timeouts, exceptions, and metadata/recovery mechanisms. Never assume "unresponsive worker" always maps to a clean returned `BatchStatus.FAILED`: the handler may throw an exception, trigger timeout handling, or leave an execution unfinished.

## 5. Aggregator invocation sequence in PartitionStep

A normal execution progresses through these stages:

1. **The manager step starts** and receives its own `StepExecution`.
2. **Splitter/Partitioner prepares the partition list.** Each work slice gets its own name and `ExecutionContext`.
3. **`PartitionHandler` dispatches work** to workers: in the same JVM via `TaskExecutorPartitionHandler` or over messaging via a remote handler.
4. **Workers execute the step**, updating status, exit status, and counters; `JobRepository` saves metadata per step lifecycle and checkpoints.
5. **The handler returns worker executions** or reports failure per its implementation contract.
6. **The aggregator updates the manager execution** based on the returned results.
7. **The framework finishes the manager step**, persists results, and hands off to the job flow for transitions.

```mermaid
sequenceDiagram
    participant M as Manager PartitionStep
    participant P as Splitter / Partitioner
    participant H as PartitionHandler
    participant W as Worker Steps
    participant A as StepExecutionAggregator
    participant R as JobRepository
    M->>P: split work by gridSize
    P-->>M: worker StepExecution + context
    M->>H: handle(worker executions)
    par Independent workers
        H->>W: run partition0
        H->>W: run partition1
        H->>W: run partition2
    end
    W->>R: update each StepExecution
    W-->>H: final result or error
    H-->>M: collection of results
    M->>A: aggregate(manager, workers)
    A-->>M: aggregated status/exit status/counters
    M->>R: persist manager result
```

Workers can finish **out of dispatch order**. The aggregator does not rely on partition name order to detect failure; status outcomes must reflect the collective state of the relevant worker executions. In remote partitioning, request publishing, response collection, repository polling, and timeouts also depend on the handler version/implementation.

## 6. Java example: local partitioning and aggregated status

The example below uses Spring Batch **5.x** configuration. The job has a manager step splitting IDs 1 through 1,000 into four ranges; four workers share the same step definition while owning separate `StepExecution` instances.

To keep focus on aggregation, the worker below is a **simulated Tasklet**. The tasklet only reads `ExecutionContext`, checks the range, and finishes; it **does not actually read/write 1,000 records**, so its default `readCount/writeCount` remain 0. To generate counts like the table in Section 4, replace it with a chunk step using real `ItemReader` and `ItemWriter` beans.

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class PartitionAggregationConfiguration {

    @Bean
    Partitioner paymentPartitioner() {
        return gridSize -> {
            Map<String, ExecutionContext> parts = new LinkedHashMap<>();
            long minId = 1L;
            long maxId = 1_000L;
            long numberOfIds = maxId - minId + 1;
            int requested = Math.max(1, gridSize);
            long span = (numberOfIds + requested - 1) / requested;
            int partIndex = 0;

            for (long fromId = minId; fromId <= maxId; fromId += span) {
                long toId = Math.min(maxId, fromId + span - 1);
                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", fromId);
                context.putLong("toId", toId);
                parts.put("partition" + partIndex++, context);
            }
            return parts;
        };
    }

    @Bean
    Step paymentWorker(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager) {

        return new StepBuilder("paymentWorker", jobRepository)
            .tasklet((contribution, chunkContext) -> {
                ExecutionContext context =
                    contribution.getStepExecution().getExecutionContext();
                long fromId = context.getLong("fromId");
                long toId = context.getLong("toId");

                if (fromId > toId) {
                    throw new IllegalArgumentException("Invalid ID range");
                }

                // Replace with actual read/process/write logic.
                // To test failure: throw an exception when fromId == 501L
                // in an intentional test environment.
                return RepeatStatus.FINISHED;
            }, transactionManager)
            .build();
    }

    @Bean
    TaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("payment-part-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step paymentManager(
            JobRepository jobRepository,
            Partitioner paymentPartitioner,
            @Qualifier("paymentWorker") Step worker,
            @Qualifier("partitionExecutor") TaskExecutor executor) {

        return new StepBuilder("paymentManager", jobRepository)
            .partitioner("paymentWorker", paymentPartitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
    }

    @Bean
    Job paymentJob(
            JobRepository jobRepository,
            @Qualifier("paymentManager") Step manager) {
        return new JobBuilder("paymentJob", jobRepository)
            .start(manager)
            .build();
    }
}
```

### Reading the configuration accurately

- `.gridSize(4)` passes a hint to split into four partitions; the partitioner in the example creates four ranges of 250 IDs.
- `.partitioner("paymentWorker", paymentPartitioner)` and `.step(worker)` configure the worker step name and the step definition to execute.
- `.taskExecutor(executor)` enables local partitioning to dispatch worker executions to the pool; typical maximum concurrency is four tasks given the pool settings.
- `PartitionStepBuilder` uses the default aggregation mechanism if no custom aggregator is supplied; you do not need to write code manually looping over workers to compute status.
- The worker tasklet only illustrates success/failure status and does not produce chunk reader/writer counters.
- When replacing it with a real chunk worker step, configure a `@StepScope` reader to receive `fromId`/`toId`; the reader, writer, and target resources must guarantee thread safety across shared scopes.

Note: the example omits `DataSource`, metadata schema, job launcher, and data-publishing steps. Those components must exist in a real runnable application. For Spring Batch 6.x, check the Javadoc and configuration corresponding to that branch.

### A small change to observe a failure outcome

Inside the example worker lambda, add a simulated check:

```java
if (fromId == 501L) {
    throw new IllegalStateException(
        "Simulated partition failure for training");
}
```

With `gridSize(4)` and the example ID range, the partition with `fromId=501` will be `FAILED`. Other partitions may already be `COMPLETED`. Once the handler returns results, the manager receives a failed status under standard aggregation logic; the job does not follow the success transition.

**To test restarting the same `JobInstance`**, remove the root cause of the error and rerun with **the exact same identifying `JobParameters`**; never alter an identifying job parameter just to disable the simulated fault, because doing so creates a new `JobInstance`. In real applications, use controlled fault-injection mechanisms dedicated to test environments.

## 7. When a custom StepExecutionAggregator is needed

`DefaultStepExecutionAggregator` is usually sufficient for aggregating status, exit status, and counters. When business rules need additional metrics such as valid customer counts per region, you can use a custom `StepExecutionAggregator`.

Example of the contract and delegating standard aggregation:

```java
import java.util.Collection;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.partition.support.DefaultStepExecutionAggregator;
import org.springframework.batch.core.partition.support.StepExecutionAggregator;

public final class CountingStepExecutionAggregator
        implements StepExecutionAggregator {

    private final DefaultStepExecutionAggregator delegate =
        new DefaultStepExecutionAggregator();

    @Override
    public void aggregate(
            StepExecution result,
            Collection<StepExecution> executions) {

        // Let the framework normalize status/exit status/counters first.
        delegate.aggregate(result, executions);

        long finishedWorkers = executions.stream()
            .filter(e -> e.getStatus() ==
                org.springframework.batch.core.BatchStatus.COMPLETED)
            .count();

        result.getExecutionContext()
            .putLong("finishedWorkerCount", finishedWorkers);
    }
}
```

If your version of `PartitionStepBuilder` supports configuring an aggregator, you can register it via:

```java
.aggregator(new CountingStepExecutionAggregator())
```

**Technical warnings:**

1. Never **unconditionally reset `BatchStatus.COMPLETED`** inside an aggregator to mask a `FAILED` or `STOPPED` worker.
2. When adding a custom counter, define clearly whether it counts **worker executions in the current collection** or **unique partitions across the entire `JobInstance` over multiple restarts**. These two concepts do not automatically match.
3. `ExecutionContext` must store values serializable by the active repository; custom fields must be managed across restarts.
4. Altering `ExitStatus` can change `.on("...")` transitions. Always test flows with custom exit codes.
5. If the handler times out or throws an exception before aggregation, the aggregator is **not guaranteed** to run on every error path. You still need dedicated logging, alerting, and recovery policies.

Implementing a custom aggregator should only be done when additional business semantics are required; the default already provides core operational data.

## 8. How does aggregated BatchStatus affect job flow?

Suppose a job has two steps: `paymentManager` runs partitioning; `publishResult` only publishes results once all workers succeed.

```java
@Bean
Job processAndPublish(
        JobRepository repository,
        @Qualifier("paymentManager") Step paymentManager,
        @Qualifier("publishResult") Step publishResult) {

    return new JobBuilder("processAndPublish", repository)
        .start(paymentManager)
        .next(publishResult)
        .build();
}
```

In the default flow:

- If the manager finishes `COMPLETED`, `publishResult` can execute next.
- If a `FAILED` worker causes the manager to become `FAILED`, `publishResult` **does not run along the `.next` success path**.
- If the manager is `STOPPED` or has a custom `ExitStatus`, transition behavior depends on flow policies and how status is configured.

Never use a listener to force the manager to `COMPLETED` just to publish when partitions are missing; doing so hides failures and causes the job to release incomplete data.

### A successful status still needs business reconciliation

`COMPLETED` means Spring Batch observed execution finish per technical rules; it is **not a mathematical proof** that source and target record counts match. For example, a processor filtering out out-of-window records can make `writeCount` smaller than `readCount` while still being business-correct. Conversely, a writer with non-transactional side effects can create duplicates even when the step completes cleanly.

For critical jobs, include a verification step checking **business keys, watermarks, checksums, or monetary totals**, separate from the manager's metadata aggregation logic.

## 9. Retry, restart, and the state of completed partitions

Suppose on the first run:

| Partition | First-run result | Committed data |
| --- | --- | --- |
| `partition0` | `COMPLETED` | Entire range 1–250 |
| `partition1` | `COMPLETED` | Entire range 251–500 |
| `partition2` | `FAILED` | Partial range 501–750 |
| `partition3` | `COMPLETED` | Entire range 751–1,000 |

When restarting **the same `JobInstance`** with consistent metadata:

1. Spring Batch re-identifies which partition executions need to run based on name, `ExecutionContext`, status, and restart policy.
2. `COMPLETED` partitions normally do not re-run under default behavior.
3. The `FAILED` partition re-runs or resumes from its checkpoint if the reader/writer support it; new `JobExecution` and `StepExecution` rows may be created for the new run.
4. The manager re-aggregates outcomes per the partition/restart mechanics of the active version.
5. The publish step runs only after overall completion criteria and business reconciliation are satisfied.

Never sum all `readCount` values across **every historical record over multiple restarts** and conclude that is the unique data total. An item can be re-read after a rollback/restart; historical executions can include counts from failed attempts.

### Three risks to guard against

**1. Changing partition mapping.** If `partition2` initially covered IDs 501–750, yet changing `gridSize` on restart makes it cover IDs 401–600, old checkpoints no longer match the same data. Keep partition keys and boundaries stable within the same `JobInstance`.

**2. Duplicate writes on retry.** If a worker commits and then loses connectivity before the manager receives the outcome, the request may be replayed or state may appear ambiguous. Use transactions, unique key constraints, idempotency, and target-table reconciliation.

**3. Late responses.** A remote worker may still be running even after the manager has timed out or failed. Never launch another worker on the same slice before checking actual worker status and preventing two workers from conflicting writes.

### Why is JobRepository critical?

`JobRepository` gives visibility into each worker's status, runtime, exceptions, counters, and `ExecutionContext`. In local partitioning, it determines what needs to re-run. In remote partitioning, all processes must agree on metadata and repository connectivity under an architecture supported by Spring Batch.

**The aggregator does not replace `JobRepository`.** The aggregator only builds **an aggregated summary**; failure details per partition remain in worker `StepExecution` rows and related infrastructure systems.

## 10. Reading manager and worker status from metadata

In the Spring Batch metadata database, `BATCH_STEP_EXECUTION` stores `STEP_EXECUTION_ID`, `JOB_EXECUTION_ID`, `STEP_NAME`, `STATUS`, `EXIT_CODE`, `START_TIME`, `END_TIME`, and counters.

Example query for all step executions in **one `JobExecution`**:

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

In the output, `paymentManager` is the manager step; `paymentWorker:partition0` ... are worker steps. Inspect **each worker** before looking at the overall status.

### Avoiding double-counting

`DefaultStepExecutionAggregator` can roll up worker counter sums onto the manager. If a dashboard computes:

```text
totalRead = manager.READ_COUNT + SUM(worker.READ_COUNT)
```

the result can **double-count** the exact same workload. Pick **one** of the two approaches: read the aggregated total from the manager, or sum the properly scoped worker executions yourself; never add both. Also explicitly state whether you are reporting items processed within a single `JobExecution` or unique business keys across the entire `JobInstance` after multiple restarts.

### Querying failed partitions across multiple runs

```sql
SELECT
    je.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.EXIT_CODE,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
    ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = ?
  AND se.STEP_NAME LIKE 'paymentWorker:%'
ORDER BY je.JOB_EXECUTION_ID, se.STEP_NAME;
```

This query lets you track a partition name across restarts. Do not treat `STEP_EXECUTION_ID` as a stable partition ID across runs.

## 11. How do local partitioning and remote partitioning differ?

| Aspect | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Where workers run | Typically in the same JVM as the manager | Separate JVMs/hosts over messaging |
| Dispatch mechanism | `TaskExecutorPartitionHandler` or equivalent local handler | `PartitionHandler` over messaging/remote infrastructure |
| `StepExecution` | One per partition | One per partition |
| Status aggregation | Via `StepExecutionAggregator` mechanics | Manager still must receive/resolve results and aggregate |
| Primary risks | Thread pool, shared data/beans, connection pool | Messaging, timeouts, redelivery, disconnected workers, repository |
| Observability | `JobRepository`, executor, logs in one app | `JobRepository` plus broker/worker logs and tracing |
| Restart | Recovers via metadata/chunk checkpoints | Recovers via metadata plus transport/worker considerations |

Worth remembering: **a worker's `BatchStatus.FAILED` reflects execution failure**, yet remote infrastructure errors can prevent the manager from **receiving the final status promptly**. Manager status may be governed by handler/timeout behavior before or during aggregation. To find the root cause, correlate the repository, worker logs, and message broker.

## 12. Performance bottleneck of the aggregation step

For large workloads, manager completion time is typically governed by the **slowest partition** (straggler), not the average time:

\[
T_{\text{manager}} \gtrsim
\max_{i=1..P}(T_i) + T_{\text{dispatch/aggregate}},
\]

where `P` is the partition count, `T_i` is the real-environment execution time of each partition, and `T_{\text{dispatch/aggregate}}` is the corresponding orchestration/aggregation cost. This is an intuitive model; partitions may run in **multiple waves** if the pool or remote workers are fewer than `P`, making total runtime longer.

### Example of data skew

| Partition | Actual items | Duration |
| --- | ---: | ---: |
| `partition0` | 250,000 | 40 seconds |
| `partition1` | 250,000 | 42 seconds |
| `partition2` | 250,000 but complex processing | 180 seconds |
| `partition3` | 250,000 | 39 seconds |

Even though 3 out of 4 partitions finish in under a minute, the manager must still wait for partition 2's outcome. Adding workers does not necessarily solve the issue if one partition has anomalous data or hits database locks.

### Metrics to collect

| Category | Metric | Purpose |
| --- | --- | --- |
| Status | Count of `COMPLETED`/`FAILED`/`STOPPED`/running partitions | Know exact progress and success rate |
| Timing | Duration per `StepExecution`, p95/p99, wait on slowest worker | Detect skew and stragglers |
| Work | Read/write/skip/commit/rollback counts per partition | Distinguish business errors from processing errors |
| Executor | Active threads, queue depth, saturation | Are there enough workers for the partitions? |
| Broker | Request/reply latency, redelivery, DLQ, queue age | Are workers receiving or returning results promptly? |
| Repository | Connection waits, metadata read/write duration | Is metadata becoming a bottleneck with many executions? |
| Business database | Lock waits, IOPS, connection pool pending | Are workers contending on read/write resources? |
| Correctness | Distinct business keys, checksums, missing/duplicate rows | Does aggregated status match trustworthy data? |

Increasing `gridSize` can break down heavy partitions and reduce skew, **provided** the partitioner splits cleanly and processing costs balance better. However, large `gridSize` adds metadata/dispatch/connection overhead; final choices must rely on measurements with representative data.

## 13. Common misconceptions

| Claim | Why it is wrong or incomplete | Mitigation |
| --- | --- | --- |
| "As long as one worker is `COMPLETED`, the manager succeeds." | Manager requires aggregated outcome across all relevant slices | Inspect all worker `StepExecution` rows and overall status |
| "Manager `COMPLETED` proves the target DB is missing no records." | Status only reflects technical execution | Add a business-key/checksum reconciliation step |
| "Manager `FAILED` rolls back data from other workers." | Each worker's transactions are independent | Design idempotency and staging tables |
| "`BatchStatus` and `ExitStatus` are the same thing." | Two distinct status types with different roles | Inspect `STATUS` and `EXIT_CODE` separately |
| "Just add manager counts to worker counts." | Manager may already have aggregated worker counts | Pick exactly one counting source |
| "If manager is `FAILED`, every worker must have `FAILED`." | A single failed worker or handler error can fail the manager | Inspect each worker execution individually |
| "A timed-out remote worker means it has stopped." | It may still be running and committing | Check logs, repository, broker, and destination |
| "Restart always reruns every partition." | `COMPLETED` partitions are normally skipped | Rely on metadata, restart policies, and checkpoints |
| "A custom aggregator can always force manager `COMPLETED` to publish." | Risks masking failures and missing data | Preserve failure semantics; verify all partitions |
| "Adding workers eliminates aggregation wait time." | Stragglers, DB, or broker can still be slow | Measure per partition and real bottlenecks |

## 14. Practice exercise: checking status from four workers

**Scenario:** A job aggregates 4 million transactions across four partitions. Each partition reads one million records and writes to the target table keyed by transaction key. The job may only run `publishSummary` after all partitions finish and data passes reconciliation.

Tasks:

1. Create a `Partitioner` splitting data into four parts with stable keys; record `fromId`/`toId` in each `ExecutionContext`.
2. Build a real chunk-step worker that reads/writes and persists `readCount`, `writeCount`, and status via `JobRepository`.
3. Run all four workers to success; observe `COMPLETED` workers and `COMPLETED` manager. Verify manager total counts are **not added together** with worker counts.
4. Intentionally inject an error in `partition2`; confirm worker 2 is `FAILED`, the manager does not complete normally, and `publishSummary` does not take the success path.
5. Inspect committed data from the three succeeded partitions **still present**; confirm no job-wide rollback occurred.
6. Fix the error and restart the same `JobInstance`; check which partition re-runs, status after restart, and distinct business keys in the target table.
7. In a simulated remote setup, have a worker receive a request yet delay sending its reply. Observe timeouts and compare manager, worker, and broker state before deciding whether to replay.
8. Make one partition cost 4x as much to process as the others; compare durations, identify the straggler, and tune the split bounds while preserving safe restartability.

**Self-check questions:**

1. Which interface aggregates worker `StepExecution` instances, and what is the common default implementation?
2. Why can a single `FAILED` worker cause the manager to become `FAILED` even if the remaining three workers are `COMPLETED`?
3. How do `BatchStatus`, `ExitStatus`, and `FlowExecutionStatus` differ in purpose?
4. Why can manager counts match the sum of worker counts?
5. When restarting the same `JobInstance`, why shouldn't you sum `readCount` across all historical executions?
6. If a worker times out yet might still be running, which sources should you inspect?
7. Why does status aggregation not guarantee commit ordering or all-or-nothing rollback?
8. When one partition is very slow, which metrics help decide between raising `gridSize`, optimizing queries, or adding workers?

## 15. References

- [Spring Batch Reference — Scaling and Parallel Processing: Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch Reference — JobRepository and Metadata](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 API — StepExecutionAggregator](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/partition/support/StepExecutionAggregator.html).
- [Spring Batch 5.2 API — DefaultStepExecutionAggregator](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/partition/support/DefaultStepExecutionAggregator.html).
- [Spring Batch 5.2 API — BatchStatus](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/BatchStatus.html).

**Key takeaway:** `PartitionStep` must aggregate `StepExecution` instances from all relevant workers to obtain the **manager's overall `BatchStatus`, `ExitStatus`, and counters**. `DefaultStepExecutionAggregator` handles the common case, yet aggregated status never substitutes for per-partition detail, transactions, and real target data. Check errors, timeouts, restarts, stragglers, and business-key correctness before letting downstream steps publish results.
