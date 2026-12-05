# ExitStatus of each partition in Spring Batch PartitionStep

When a Spring Batch job splits a large dataset into multiple **partitions**, each worker Step processes a slice of data and has its **own `StepExecution`**. That means each partition has its own execution status, exit code, read/write counts, error counts, and restart metadata. The manager Step must then **aggregate** these outcomes to decide whether the entire partitioned step succeeded or failed.

A common operational mistake is seeing the manager Step report `FAILED` and assuming *every partition rolled back*, or seeing two partitions report `COMPLETED` and thinking the whole job is done. In reality, workers that committed successfully retain their data; failed workers may need to re-run, and the meaning of `ExitStatus` sometimes differs from `BatchStatus`. To restart safely and route Job flows accurately, you need to understand **both each partition's individual status and the manager's aggregated status**.

This lesson belongs to the **PartitionStep** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Within the scope of scaling Spring Batch using multi-threaded steps, parallel steps, local/remote partitioning, and distributed workloads, we will learn how to track each worker's `ExitStatus`, design business statuses, verify correctness, and integrate that information into production monitoring.

## 1. From one Step to many worker StepExecutions

A `PartitionStep` acts as the **manager**: it uses `StepExecutionSplitter`/`Partitioner` to determine the work units, dispatches worker executions through `PartitionHandler`, and collects results. In local partitioning, the handler can use a `TaskExecutor` to run worker Steps in parallel inside the same JVM. In remote partitioning, workers can run across different JVMs via messaging protocols.

```mermaid
flowchart TB
    J["JobExecution"] --> M["PartitionStep / manager StepExecution"]
    M --> P["Partitioner: creates names and ExecutionContext"]
    P --> W0["workerStep:partition0\nStepExecution P0"]
    P --> W1["workerStep:partition1\nStepExecution P1"]
    P --> W2["workerStep:partition2\nStepExecution P2"]
    W0 --> E0["BatchStatus + ExitStatus\nread/write/skip/commit"]
    W1 --> E1["BatchStatus + ExitStatus\nread/write/skip/commit"]
    W2 --> E2["BatchStatus + ExitStatus\nread/write/skip/commit"]
    E0 --> A["StepExecutionAggregator"]
    E1 --> A
    E2 --> A
    A --> R["Manager StepExecution\naggregated status"]
    R --> F["Job flow / next step"]
```

In a run with three partitions, you might observe sample data like:

| StepExecution | `BatchStatus` | `ExitStatus.exitCode` | Successfully written |
| --- | --- | --- | ---: |
| `workerStep:partition0` | `COMPLETED` | `COMPLETED` | 4,000 |
| `workerStep:partition1` | `COMPLETED` | `COMPLETED` | 3,980 |
| `workerStep:partition2` | `FAILED` | `FAILED` | 2,000 before failure |
| `managerStep` | `FAILED` in this scenario | Aggregated code per aggregator | Does not auto-rollback everything |

These figures are purely illustrative: each worker can commit multiple chunks before failing. The manager reflects the overall outcome and **does not open a global transaction to undo every chunk committed by individual workers**. In the example, the 2,000 rows of partition 2 are considered written only if they actually committed, not merely because the writer callback ran.

Names like `workerStep:partition0` are the typical format produced by the default splitter and corresponding partition names; exact names can vary with custom partitioners/splitters. In operations, rely on the **actual names persisted in `JobRepository`**, not guesses based on thread order.

## 2. Distinguishing `BatchStatus`, `ExitStatus`, and business outcome

Each `StepExecution` carries distinct pieces of information:

- **`BatchStatus`** from `getStatus()`: describes the **lifecycle status** managed by the framework, such as `STARTED`, `COMPLETED`, `FAILED`, `STOPPED`, `UNKNOWN`. It supports orchestration and restart eligibility decisions.
- **`ExitStatus`** from `getExitStatus()`: consists of `exitCode` and `exitDescription`. It describes **how the Step ended** and can be customized to represent business outcomes for Job flow routing.
- **`StepExecution` metrics**: `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount`, etc., clarify workload volume and issues.
- **Data outcome**: written key counts, checksums, business aggregates, non-DB events; these require independent reconciliation rather than inferring from status.

| Scenario | Possible `BatchStatus` | Possible `ExitStatus` | Meaning |
| --- | --- | --- | --- |
| Worker processes normally | `COMPLETED` | `COMPLETED` | Finished per Batch mechanics |
| Worker reads zero items | `COMPLETED` | `COMPLETED` or custom business code | An empty partition is not necessarily an error |
| Worker finishes with valid skipped items | `COMPLETED` | `COMPLETED` or `COMPLETED_WITH_SKIPS` | May want to signal data quality status |
| Worker exhausts retries on writer error | `FAILED` | Typically `FAILED`, with error details | Needs investigation and restart consideration |
| Worker receives stop request | `STOPPED` or transitional status | Exit code matching lifecycle | Must not be treated as normal completion |
| Distributed worker disconnects | May be unknown or not yet updated | Must inspect metadata, heartbeats/acks | Never infer "did not run" just from a missing notification |

**A custom code in `ExitStatus` does not automatically change `BatchStatus`.** If a listener returns `COMPLETED_WITH_SKIPS`, the Step can still have `BatchStatus.COMPLETED`. Conversely, a genuine exception causing a worker to become `FAILED` must never be masked with a "nice" `ExitStatus` code just to force the Job onward.

### Components of ExitStatus

```java
ExitStatus status = stepExecution.getExitStatus();

String exitCode = status.getExitCode();
String description = status.getExitDescription();
BatchStatus lifecycle = stepExecution.getStatus();
```

For example, `exitCode="FAILED"`, `exitDescription="Deadlock while writing bucket 7"`. `exitDescription` should aid investigation, though its length may be capped when persisted in `JobRepository`; do not store large payloads or sensitive data inside it.

## 3. A partition processes multiple chunks and can commit before failing

In a chunk-oriented worker Step, each chunk has its own transaction and checkpoint per Step mechanics. A partition can commit earlier chunks and then fail on a later chunk:

```mermaid
sequenceDiagram
    participant M as Manager Step
    participant W as Worker P2
    participant DB as Database
    participant JR as JobRepository
    M->>W: Assign partition P2
    W->>DB: Chunk 1: BEGIN / write / COMMIT
    W->>JR: Save lifecycle progress
    W->>DB: Chunk 2: BEGIN / write / COMMIT
    W->>JR: Save lifecycle progress
    W->>DB: Chunk 3: BEGIN / write error
    W->>DB: ROLLBACK chunk 3
    W-->>M: Worker FAILED
    Note over M,DB: Already-committed Chunks 1 and 2 are not rolled back automatically
```

A worker Step reporting `FAILED` **does not mean `writeCount=0`**. `writeCount` and `commitCount` can reflect chunks that succeeded before the error. Still, framework counters do not replace verifying the real DB, especially when `JobRepository` and target data use two different resources/transaction managers or when a commit encounters an indeterminate outcome.

Likewise, a `COMPLETED` worker may still have:

- Filtered items because the processor returned `null`.
- Skipped bad items under a `faultTolerant()` policy.
- Invoked the processor/writer multiple times due to retries.
- Emitted non-transactional external API side effects that target data did not record as expected.

Hence you must verify **result semantics**, not just completion status.

## 4. Aggregation flow: from workers to manager

In the standard partitioning model, components have distinct responsibilities:

1. **`Partitioner`** creates the set of logical partitions and each partition's `ExecutionContext` (e.g., `bucketId=0…7`).
2. **`StepExecutionSplitter`** creates/selects the `StepExecution` instances to run and consults `JobRepository` to support restarts.
3. **`PartitionHandler`** dispatches worker executions, waits/collects results per its implementation, and returns the `StepExecution` instances.
4. **`StepExecutionAggregator`** rolls up counters and statuses from the worker set into the manager `StepExecution`.
5. **Job flow** inspects the **manager Step** outcome, not each worker's individual `ExitStatus` by default.

Spring Batch provides `DefaultStepExecutionAggregator` to sum counters like read/write/skip and aggregate statuses across child `StepExecution` instances. `BatchStatus` and `ExitStatus` are combined according to the aggregator's logic. Therefore:

- If a worker suffers a fatal error, **the manager normally receives an unsuccessful status**.
- If one worker carries a custom exit code, the manager's aggregated code **does not necessarily match that exact string**.
- `ExitStatus.and(...)` follows specific merge and precedence rules; never assume multiple distinct codes are preserved as an ordered list.
- A custom aggregator can define different business rules, yet **must preserve genuine failures**, stopped states, and restartability info.
- Exceptions in the manager/partition handler before collecting all results can fail the Step **without enough child statuses to aggregate**; investigate this failure path separately.

### Example: three partitions, one worker fails

| Partition | Worker outcome | What the manager must reflect |
| --- | --- | --- |
| P0 | `COMPLETED`, 0 skips | Finished processing |
| P1 | `COMPLETED`, 5 valid skips | Finished processing, with data-quality warning |
| P2 | `FAILED` due to DB timeout exhausting retries | **Not fully complete**; P2 requires recovery |
| Summary | One worker unsuccessful | Manager must not report `COMPLETED` simply because the majority succeeded |

**Never use a "majority of partitions succeeded" rule** to let a Job complete in ETL pipelines requiring complete data. If business rules allow partial success, you must explicitly define which data scope may be omitted, which records/partitions were excluded, and how reconciliation works—rather than cosmetically downgrading `ExitStatus`.

## 5. Local partitioning: manager and worker Step configuration

Java example with Spring Batch 5.x. We assume `partitionReader`, `partitionProcessor`, and `partitionWriter` beans are defined for the domain; the reader must receive partition details (typically via `@StepScope`). The goal is observing status flow without tying to one specific reader type.

### 5.1. Worker Step with a listener classifying outcomes

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step workerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputRow> partitionReader,
        ItemProcessor<InputRow, OutputRow> partitionProcessor,
        ItemWriter<OutputRow> partitionWriter,
        StepExecutionListener partitionExitListener) {

    return new StepBuilder("workerStep", jobRepository)
            .<InputRow, OutputRow>chunk(200, transactionManager)
            .reader(partitionReader)
            .processor(partitionProcessor)
            .writer(partitionWriter)
            .listener(partitionExitListener)
            .build();
}
```

`InputRow` and `OutputRow` are illustrative types. This article does not assume every singleton writer is safe when multiple workers run concurrently; verify actual implementations and dependencies.

### 5.2. Manager Step using TaskExecutor

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean
public Step managerStep(
        JobRepository jobRepository,
        Step workerStep,
        Partitioner orderPartitioner,
        TaskExecutor partitionExecutor) {

    return new StepBuilder("managerStep", jobRepository)
            .partitioner(workerStep.getName(), orderPartitioner)
            .step(workerStep)
            .gridSize(8)
            .taskExecutor(partitionExecutor)
            .build();
}
```

Key points:

- The manager determines partitions to run via `orderPartitioner`.
- `gridSize(8)` is a slice-count hint for the partitioner/handler, **not a hard guarantee that a custom `Partitioner` only returns eight slices**.
- `partitionExecutor` controls concurrent worker threads and queueing inside the local JVM.
- Each worker Step has its own `StepExecution`, `ExecutionContext`, and sequence of chunk transactions.
- The manager aggregates worker results into `managerStep`'s status; one worker finishing **does not make the manager finish early**.

In production, worker limits must align with DB connections, CPU, memory, API rate limits, and queue capacity. Do not confuse concurrency (e.g., 8 threads) with total logical partition count (which can exceed 8).

## 6. Assigning business-meaningful ExitStatus per partition

A worker that `COMPLETED` while processing an **empty partition** or encountering **skips** can still be considered successful at the lifecycle level, while dashboards need to distinguish it. You can use `StepExecutionListener.afterStep` to return a supplementary `ExitStatus`.

```java
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.context.annotation.Bean;

@Bean
public StepExecutionListener partitionExitListener() {
    return new StepExecutionListener() {

        @Override
        public ExitStatus afterStep(StepExecution execution) {

            // Do not mask existing error or stop status.
            if (execution.getStatus() != BatchStatus.COMPLETED) {
                return null;
            }

            if (execution.getReadCount() == 0) {
                return new ExitStatus("COMPLETED_EMPTY")
                        .addExitDescription("No input in partition");
            }

            if (execution.getSkipCount() > 0) {
                return new ExitStatus("COMPLETED_WITH_SKIPS")
                        .addExitDescription(
                                "skipCount=" + execution.getSkipCount());
            }

            return null; // Keep ExitStatus already set by framework.
        }
    };
}
```

**Reading the code accurately:**

- Check `getStatus() == BatchStatus.COMPLETED` first so you **never replace** a worker's `FAILED`/`STOPPED` result with a "success" label.
- `readCount == 0` marks a partition with no items; depending on business rules, that may be normal.
- `skipCount > 0` marks completion with items skipped by policy; alert or reconcile if complete data is mandatory.
- `afterStep` returns an `ExitStatus`; Spring Batch **combines** the return value with the existing `ExitStatus` per listener lifecycle rules. Never assume the final string will be verbatim `COMPLETED_WITH_SKIPS` across every combination/version.
- Only inspect `getExitCode()` on the worker after the Step finishes to confirm the exact persisted string; if used in Job flow routing, test the manager's aggregated code as well.

**Do not treat listeners as a rescue mechanism for a failed Step.** Exceptions thrown inside `afterStep` may not be handled like main chunk business errors; keep listeners simple, avoid risky I/O, and never trigger non-idempotent side effects inside the callback.

### Classifying filters, skips, and errors

| Event | Can worker still be `COMPLETED`? | What should be recorded |
| --- | --- | --- |
| Processor returns `null` to filter | Yes | `filterCount` and business filter reason |
| Bad item skipped within limit | Yes | `processSkipCount` / `readSkipCount` / `writeSkipCount` |
| Transient DB error, retry succeeds | Yes | Retry count, latency, backend signals |
| Error exceeds retry/skip limit | Usually no | Exception, `FAILED`, partition needing restart |
| Partition has no input | Yes | `readCount=0`, partition key, empty reason |

A filter is not a skip. A custom `ExitStatus` is only useful if code names are standardized and dashboards clearly know when a code denotes a warning versus a real failure.

## 7. When is a custom StepExecutionAggregator needed?

**No custom aggregator is needed** when Spring Batch's default logic, total counts, and standard error info suffice. Customize only when specific business aggregation is needed, such as counting empty partitions, computing skip ratios, or surfacing batch-wide data-quality warnings.

A safe pattern is **keeping the default aggregator and only adding exit descriptions**:

```java
import java.util.Collection;

import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.partition.StepExecutionAggregator;
import org.springframework.batch.core.partition.support.DefaultStepExecutionAggregator;
import org.springframework.context.annotation.Bean;

@Bean
public StepExecutionAggregator diagnosticAggregator() {
    DefaultStepExecutionAggregator delegate =
            new DefaultStepExecutionAggregator();

    return (StepExecution manager,
            Collection<StepExecution> partitions) -> {
        // Keep framework status and metrics aggregation logic.
        delegate.aggregate(manager, partitions);

        long withSkips = partitions.stream()
                .filter(p -> p.getSkipCount() > 0)
                .count();

        long empty = partitions.stream()
                .filter(p -> p.getStatus() == BatchStatus.COMPLETED)
                .filter(p -> p.getReadCount() == 0)
                .count();

        manager.setExitStatus(
                manager.getExitStatus()
                        .addExitDescription("partitionsWithSkips=" + withSkips)
                        .addExitDescription("emptyPartitions=" + empty)
        );
    };
}
```

This illustrates a `StepExecutionAggregator` implementation preserving status rules. When attaching the aggregator to the manager `PartitionStep`, use the API for your exact Spring Batch version (e.g., configuring the aggregator via the partition builder or `PartitionStep`) and verify results after restart. Never change `BatchStatus.FAILED` to `COMPLETED` merely to let the Job flow proceed.

**Why only append descriptions?** Aggregated exit codes tie into Spring Batch and Job flow logic. Replacing the code with a custom string like `PARTIAL_SUCCESS` without defining precedence, transition patterns, and restart rules can cause the Job to accidentally treat worker errors as success.

If you need **a single business exit code on the manager**, establish explicit decision rules:

1. If any worker is `FAILED`, `UNKNOWN`, or `STOPPED`, **do not return a success outcome**.
2. If all workers finish yet allowed skips occurred, attach an appropriate warning label.
3. If all workers finish with zero skips and all checksums/reconciliations pass, allow success.
4. When incomplete worker results arrive, timeouts happen, or the partition handler fails: prefer an investigable fail/stop outcome rather than defaulting to success.

Then **test with the real Job flow**, because `ExitStatus` merge order and wildcard matching can affect which branch is taken.

## 8. Job flow depends on the manager's ExitStatus, not individual workers

In Spring Batch flows, transitions like `.on("FAILED")` or `.on("COMPLETED")` inspect **the exit code of the Step in the flow**. With partitioning, that is the **manager Step**, not each individual `workerStep:partitionN` by default.

```mermaid
flowchart TD
    W["Worker P0, P1, P2...\nIndividual status"] --> A["Manager aggregates"]
    A --> C{"Manager ExitStatus"}
    C -- "Valid completion" --> NEXT["Run next Step"]
    C -- "FAILED / STOPPED / UNKNOWN" --> HOLD["Do not advance as success\nInvestigate / stop / restart"]
    C -- "Completed with warning" --> POLICY["Check policy\nAllow continuation or require reconciliation"]
```

A production flow must ensure that when **even one worker fails**, the job does not run a publish/export step requiring complete data. Keep in mind:

- `ExitStatus` can be customized; the manager's final code may differ from a worker's original code.
- Job flow patterns match on the **exit code string** and framework pattern rules.
- An unmapped custom exit code can send the flow down an unintended branch.
- The manager's `BatchStatus.COMPLETED` and business `exitCode` are not always the same concept.

Example business rule: only when **all partitions finish**, expected record counts match, and data passes validation may the final reconciliation or publish Step run. If the domain allows skips, explicitly define permissible warning conditions and handle them transparently in the Job flow.

Never use `"*"` as a "continue as success" branch if that wildcard could match unforeseen error codes. For custom codes, test combinations of `COMPLETED`, `COMPLETED_WITH_SKIPS`, `FAILED`, `STOPPED`, and incomplete worker reports.

## 9. Example: is an empty partition a failure?

Not always. A `PartitionStep` split across 32 hash buckets can have an empty bucket, especially when item count is small or distribution is uneven. If a worker reads zero items yet the Step finishes cleanly:

- `BatchStatus` is normally `COMPLETED`.
- `readCount` and `writeCount` can be 0.
- `ExitStatus` can be tagged `COMPLETED_EMPTY` for observability, if desired.
- The manager can still succeed provided **the partition set properly covers the data** and no worker failed.

However, if every partition is supposed to contain data (e.g., an existing customer file, or a key range guaranteed non-empty by contract), `readCount=0` may indicate a partitioning bug, wrong `JobParameter`, wrong datasource, or wrong snapshot. You then need a dedicated **validation/reconciliation** step and clear failure policy; never just swap `ExitStatus` in a listener and assume all errors are caught.

### Reading everything does not mean writing everything

A worker with `readCount=1,000` yet `writeCount=950` may happen because:

- 40 items were filtered.
- 10 items were validly skipped.
- Valid outputs were grouped/split at a ratio other than 1:1 per business logic.
- Or a design flaw dropped outputs.

To tell them apart, know the business contract and reconcile input/output keys. Step metrics are **indicators**, not standalone proof that final data is accurate.

## 10. Restart: which status determines which partitions re-run?

When a `JobInstance` restarts under Spring Batch mechanics, the framework uses prior `StepExecution` rows and partition names/contexts to identify which workers need further execution. With proper default partitioning, completed partitions can be skipped while failed or incomplete partitions are reprocessed under restart rules.

Key principles:

1. **Partition names must stay stable** across restarts of the same `JobInstance`. For instance, `partition0` must still represent the same data range, not shift from bucket 0 to bucket 9.
2. **`ExecutionContext` and source data must stay consistent:** `batchId`, ID ranges, hash functions, bucket counts, business rule versions, and snapshots must remain unchanged or follow an explicit recovery plan.
3. **Never manually mark a failed partition `COMPLETED`** to "skip" it. That can silently lose data.
4. **Do not treat custom `ExitStatus` codes as restart predicates:** restart mechanics rely on `BatchStatus` and Step/Job metadata, not solely the exit code string.
5. **Writers must be idempotent or backed by reconciliation**, because crashing at a commit boundary can force reprocessing already-written data.

### Example restart by bucket

| Bucket | First run | Behavior to verify on restart |
| --- | --- | --- |
| 0 | `COMPLETED`, 8,000 records | Avoid unnecessary reprocessing when metadata allows |
| 1 | `FAILED` after committing 4,000/8,000 | Resume/recover per checkpoint and idempotent writer |
| 2 | `COMPLETED`, no input | Preserve completed status; do not assume error by default |
| 3 | Worker crashed, outcome uncertain | Inspect `StepExecution`/DB; do not guess from a lost ack |

**Restart correctness depends on the reader contract.** Readers using cursors/offsets over mutating inputs can miss or double-read rows; when a Step runs multiple threads inside itself, interleaved chunk commits make checkpoints even harder to prove. Local partitioning isolates progress per partition via separate `StepExecution` rows, yet does not automatically solve transaction and mutating-input hazards.

If workers execute in remote JVMs, distinguish whether the worker truly committed from whether the manager received the result. Lost result messages or timeouts can leave uncertain state, requiring architectural retry/redelivery and idempotency controls.

## 11. Reading per-partition status via JobExplorer and JobRepository

After a `JobExecution`, worker `StepExecution` instances can be inspected via Spring Batch metadata APIs or `JobRepository` queries. Illustrative Java snippet given a `JobExecution`:

```java
import java.util.Comparator;

import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;

public void reportPartitionExecutions(JobExecution jobExecution) {
    jobExecution.getStepExecutions().stream()
            .filter(se -> se.getStepName().startsWith("workerStep:"))
            .sorted(Comparator.comparing(StepExecution::getStepName))
            .forEach(se -> {
                String line = String.format(
                        "%s status=%s exit=%s read=%d write=%d skip=%d "
                                + "commit=%d rollback=%d",
                        se.getStepName(),
                        se.getStatus(),
                        se.getExitStatus().getExitCode(),
                        se.getReadCount(),
                        se.getWriteCount(),
                        se.getSkipCount(),
                        se.getCommitCount(),
                        se.getRollbackCount()
                );
                System.out.println(line);
            });
}
```

In this snippet, `workerStep:` is the name prefix of child worker `StepExecution` instances generated by the sample config. In production, use structured logging and exact names from `JobRepository`. `JobExplorer` APIs for fetching `JobExecution`/`StepExecution` are great for post-run inspection; during **live** runs, repository data may lag behind actual thread/remote worker state.

An illustrative SQL metadata query for a typical relational Spring Batch schema:

```sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    EXIT_MESSAGE,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

Table/column names in the example follow common relational repository schemas; check your application's vendor/schema/version. **Only read** metadata during investigations; never mutate `STATUS` or `EXIT_CODE` directly via SQL to force a restart, as doing so can break Spring Batch orchestration invariants.

### What can be inferred from these fields?

| Field | Question it answers |
| --- | --- |
| `STEP_NAME` | Which logical partition? Is the name stable? |
| `STATUS` | Did the worker complete, fail, stop, or end unknown? |
| `EXIT_CODE` | Exit code from framework/business listener? |
| `EXIT_MESSAGE` | Error/warning description present? |
| `READ_COUNT / WRITE_COUNT` | How much data was processed per Step metadata? |
| `*_SKIP_COUNT` | Were items skipped during read/process/write? |
| `COMMIT_COUNT / ROLLBACK_COUNT` | Were there excessive rollbacks or abnormal transactions? |

**Note:** metadata statuses are persisted at checkpoint/Step lifecycle boundaries. Do not treat `StepExecution` rows as your sole real-time telemetry system; combine with worker logs, pool metrics, and downstream metrics.

## 12. Designing per-partition logs and metrics

At scale, there can be hundreds or thousands of partitions. Monitor:

- **Total partition counts**: expected, started, `COMPLETED`, `FAILED`, `STOPPED`, missing results.
- **Duration** and p95/p99 per partition to detect skew (uneven data distribution).
- **Read/write/filter/skip** per partition, alongside expected output totals.
- **Retry/rollback counts**, error types, timeout rates, deadlocks, and DB errors.
- **Executor**: active workers, queue wait, task rejections, shutdowns.
- **DB/API**: connection pool wait, lock wait, write throughput, rate limits.
- **Correctness**: checksums, missing/duplicate key counts, and items processed outside partition bounds.

Time-series metrics should use low-cardinality labels (`jobName`, `stepName`, `workerPool`, `resultClass`). Avoid attaching `jobExecutionId`, `partitionId`, or individual item keys to every metric series when counts are large; those details belong in structured logs and batch reports.

A useful dashboard shows **partition counts by `BatchStatus`** along with "worst partition," p95 duration, and partitions with skips. If the manager is `FAILED` yet all recent workers appear `COMPLETED`, check for handler errors, missing results, un-flushed metadata updates, or run/restart mismatches; do not immediately blame a framework bug.

## 13. Pitfalls when customizing ExitStatus

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Returning `COMPLETED` in `afterStep` for a `FAILED` worker | Masks failures during aggregation/routing | Never override errors; check `BatchStatus` first |
| Treating one worker's `ExitStatus` as the manager's code | Job flow branches incorrectly | Verify aggregator behavior and the manager's actual exit code |
| Adding custom warning codes without testing `ExitStatus.and(...)` | Unexpected merged code, wrong wildcard match | Test all status combinations in the Job flow |
| Assuming `COMPLETED` means `writeCount == readCount` | Overlooks filters, skips, and non-1:1 output rules | Reconcile by business rules |
| Assuming a `FAILED` worker wrote nothing | Previously committed chunks may persist | Inspect committed chunks and the real DB |
| Changing partition names/mappings on restart | Can omit or reprocess data | Keep partition names and snapshots stable |
| Editing `JobRepository` via SQL to "mark done" | Broken restarts and inconsistent metadata | Use supported APIs/recovery flows |
| Assuming `gridSize` equals fixed partition count | Miscounts workers with custom `Partitioner` | Count actual `StepExecution` rows and verify partitioner |
| Ignoring `STOPPED`/`UNKNOWN` states | Risk publishing incomplete data | Fail-safe rules; never advance when state is unclear |
| Reporting only `COMPLETED` worker count | Hides which partitions are missing, duplicated, or skipped | Report keys, checksums, and per-partition stats |

### Should "partial success" be stored in ExitStatus?

Yes, if the business genuinely accepts missing certain slices and **has an explicit policy** for incomplete portions. Still, distinguish:

- **Partial processing:** some partitions failed; the job must not be marked complete as if data were whole.
- **Completed with warning:** all workers finished, with permissible skips or quality warnings; can emit warnings and pass through reconciliation.
- **No data:** zero input; could be a valid outcome or an upstream source error depending on contract.

Build an independent validation/reconciliation step rather than relying solely on worker exit codes. If partial results will be published, metadata identifying unprocessed data ranges must be persisted and visible downstream—never hidden behind a generic exit code.

## 14. Matrix testing ExitStatus and restarts

Running once on clean data is not enough. Test the following scenarios under the same snapshot and stable partition mapping:

| Scenario | Expected child status | Expected manager / data outcome |
| --- | --- | --- |
| All workers succeed | All `COMPLETED` | Manager succeeds; checksums match |
| One valid empty partition | That worker `COMPLETED`, possibly `COMPLETED_EMPTY` | Does not auto-fail if rules permit |
| Worker skips 3 items | `COMPLETED` with accurate skip metrics | Warning per policy; skip list reconciled |
| One worker hits non-retryable processor error | Worker `FAILED` | Manager cannot publish as success |
| One worker hits transient DB error, retry succeeds | Worker finishes `COMPLETED` | No duplicate outputs; retry metrics accurate |
| Worker rolls back after some committed chunks | Worker `FAILED` with prior progress preserved | Other chunks stay committed; clean restart of failed part |
| Worker is STOPPED | Stop status per actual mechanism | Manager/Job not falsely marked completed |
| Executor rejects task | Missing successful worker execution | Explicit orchestration failure; never silently drop task |
| Remote worker commits yet ack is lost | Metadata may not reflect final state yet | Redelivery/idempotency handling and reconciliation |
| Restart with unchanged partition names | Framework re-runs only needed slices | Total output accurate, zero duplicates |
| Custom `ExitStatus` code | Child carries new code | Manager aggregates and Job flow matches as intended |
| Custom aggregator with a `FAILED` worker | At least one child `FAILED` | Manager still fails; errors never masked |

### Simple listener unit test

A Java unit test can verify custom status policy at the `StepExecution` level before running full manager integration tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.JobExecution;

class PartitionExitListenerTest {

    @Test
    void marksEmptySuccessfulPartition() {
        var listener = new PartitionStatusPolicy();
        var step = new StepExecution(
                "workerStep:partition0", new JobExecution(1L));
        step.setStatus(BatchStatus.COMPLETED);

        ExitStatus returned = listener.afterStep(step);

        assertEquals("COMPLETED_EMPTY", returned.getExitCode());
    }

    @Test
    void neverConvertsFailureIntoSuccess() {
        var listener = new PartitionStatusPolicy();
        var step = new StepExecution(
                "workerStep:partition1", new JobExecution(2L));
        step.setStatus(BatchStatus.FAILED);

        assertNull(listener.afterStep(step));
    }
}
```

`PartitionStatusPolicy` in the test example is an application class implementing `StepExecutionListener` with the logic from Section 6; if you use an anonymous bean in `@Bean`, extract a named class or helper so it can be unit tested. This unit test only verifies **what the listener returns**, not the final `ExitStatus` merged and persisted by Spring Batch. Add integration tests running an actual `PartitionStep` and querying manager/worker metadata.

### Result acceptance criteria

For a job producing one output per input with zero filters/skips, final output key counts must match the locked input key counts. When filters, skips, or aggregations apply, use a proper business check rather than forcing `readCount == writeCount`. For monetary or point amounts, reconcile group totals as well as missing keys; matching row counts alone do not guarantee accurate values.

## 15. Runbook when the manager is FAILED

1. **Identify the exact `JobExecution` and manager `StepExecution`:** job name, parameters, timestamp, current status.
2. **List every worker `StepExecution`**, grouped by `STATUS`, `EXIT_CODE`, and rollback/skip counts—do not read only manager logs.
3. **Separate worker failures from handler/manager failures:** missing results, timeouts, executor rejections, transport errors, or aggregation exceptions.
4. **Determine what already committed:** query the target database by `batchId`/partition key; never assume `FAILED` means 0 rows written.
5. **Check side effects** in APIs, brokers, or files if they are outside chunk transactions.
6. **Confirm partition mapping and snapshot stability** before restarting.
7. **Fix the root cause, verify idempotency and retry budget;** if data is inconsistent, execute business reconciliation runbooks.
8. **Restart through supported Spring Batch mechanisms** when valid, then compare metadata and final results.
9. **Never publish downstream** until the manager and validation step satisfy full data completeness criteria.

### Sample incident report

```text
JobExecution: 412
Manager: managerStep — FAILED
Worker results:
  workerStep:partition0  COMPLETED  read=8000  write=8000  skip=0
  workerStep:partition1  COMPLETED  read=8000  write=7988  skip=12
  workerStep:partition2  FAILED     read=5000  write=4000  rollback=3
  workerStep:partition3  COMPLETED  read=8000  write=8000  skip=0
Action:
  - Reconcile all 4 partitions by batchId and business keys.
  - Analyze partition2 failure and verify the 4000 committed outputs.
  - Restart the necessary portion once checkpoint/snapshot are verified.
  - Re-run the validation step before publishing.
```

The report above illustrates an operational format; `write=4000` is Step metadata and still requires reconciliation against destination data. Do not blindly conclude 1,000 remaining rows of P2 must re-run merely by subtracting `read - write`, since filters, skips, rollbacks, or differing output granularities may apply.

## 16. Production checklist for partition ExitStatus

- [ ] Each partition has its own `StepExecution`, stable name, and `ExecutionContext`.
- [ ] `BatchStatus` (lifecycle) is clearly distinguished from `ExitStatus` (exit code).
- [ ] How `PartitionHandler` collects results and `StepExecutionAggregator` updates the manager is verified.
- [ ] Job flow checks the **manager `ExitStatus`** and blocks publishing while any worker is failed or indeterminate.
- [ ] Custom exit codes follow a unified convention and never mask `FAILED` or `STOPPED`.
- [ ] `afterStep` listeners emit no risky side effects and never force failed steps to succeed.
- [ ] Final merged worker/manager `ExitStatus` codes are tested after Spring Batch combines them.
- [ ] Monitoring tracks `COMPLETED`, `FAILED`, `STOPPED`, `UNKNOWN`, and missing worker results.
- [ ] Metrics cover read/write/filter/skip/commit/rollback and per-partition durations.
- [ ] Reporting highlights empty partitions, partitions with skips, and slow partitions.
- [ ] Input snapshot, partition names, hash/range/key splits, and business rules stay stable on restart.
- [ ] Readers checkpoint accurately, writers are idempotent, and business-key reconciliation runs.
- [ ] Chunk failures, worker crashes, executor rejections, and remote message redeliveries (if applicable) are tested.
- [ ] `JobRepository` metadata is never edited directly to cosmetically fix outcomes.
- [ ] Total record counts, checksums, and final data ranges are verified independently of `ExitStatus`.
- [ ] A runbook exists for manager `FAILED` incidents that preserves already-committed data safely.

## 17. Questions and exercises

1. A `PartitionStep` has 7 `COMPLETED` workers and 1 `FAILED` worker. Should the manager be `COMPLETED`? Why or why not?
2. How do `BatchStatus` and `ExitStatus` differ in purpose? Does it make sense for a worker to have `BatchStatus.COMPLETED` with `ExitStatus.COMPLETED_WITH_SKIPS`?
3. Why should an `afterStep` listener never return a success code when `getStatus() == FAILED`?
4. If the `Job` routes Steps based on `managerStep`, why can't you rely on `workerStep:partition3`'s exit code for branching by default?
5. A custom `StepExecutionAggregator` ignores all failed partitions and returns `COMPLETED`. What are the restart and publishing risks?
6. Partition P2 commits three chunks and fails on the fourth. On restart, can you assume P2 wrote nothing and delete all outputs?
7. Why is `readCount=0` for one bucket not necessarily a bug, yet also not proof that inputs are valid?
8. When a worker has `writeCount < readCount`, which additional counters and business checks should you inspect?
9. In remote partitioning, a worker committed yet the manager missed the response. How do you handle the uncertain state without writing duplicates?
10. Write an integration test with four partitions: one empty, one with skips, one failing, and one succeeding. Verify child `ExitStatus`, manager `ExitStatus`, and target data after restart.

## Conclusion

**Each partition's `ExitStatus` tells how that worker Step finished, while the decision to complete the Job must rest on the manager's aggregated state and data correctness.** A `FAILED` worker may have already committed multiple chunks, whereas a `COMPLETED` worker may have valid filters or skips. Keep partition names stable, never mask errors when customizing status, verify aggregation and Job flow with integration tests, and reconcile data after retry/restart. Only once all mandatory work slices are verified safe should a Spring Batch system allow downstream publishing steps to proceed.
