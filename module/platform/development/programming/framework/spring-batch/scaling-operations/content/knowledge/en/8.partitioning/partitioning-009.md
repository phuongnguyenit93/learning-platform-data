# Rerunning Only Failed Partitions in Spring Batch

> **Chapter:** Partitioning
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed processing models. This lesson focuses on how to **selectively recover incomplete worker partitions**, avoid redoing already-succeeded work, and protect thread safety, checkpoints, idempotency, and operational performance.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **restart same JobInstance** mechanism and why `COMPLETED` partitions normally do not need to run again.
2. Distinguish `FAILED`, `STOPPED`, `COMPLETED`, and ambiguous outcomes; avoid equating "rerun only failed slices" with filtering strictly by one status string.
3. Describe the roles of `SimpleStepExecutionSplitter`, `JobRepository`, `ExecutionContext`, and worker `StepExecution` when choosing partitions to restart.
4. Configure a restartable partitioned step in Java/Spring Batch 5.x and compare runs via metadata.
5. Build a safe recovery checklist for local/remote partitioning, including when workers partially committed or replies were lost.

## 1. What Does "Rerun Only Failed Partitions" Mean?

Suppose a job imports one million orders split into four partitions. Each partition is an independent unit of work with its **own worker `StepExecution`**, its own `ExecutionContext`, and its own chunk transactions.

| Logical Partition | Input Range | First-Run Status |
| --- | --- | --- |
| `range-0000` | `[1, 250001)` | `COMPLETED` |
| `range-0001` | `[250001, 500001)` | `FAILED` |
| `range-0002` | `[500001, 750001)` | `COMPLETED` |
| `range-0003` | `[750001, 1000001)` | `COMPLETED` |

Once the cause of `range-0001`'s failure is resolved, the goal of a restart is:

- **Do not wastefully rerun** the three already-completed partitions.
- **Resume/rerun** `range-0001` using valid state/checkpoints.
- **Do not delete** `range-0001`'s already-committed data merely because that worker did not reach `COMPLETED`.
- **Reconcile** final outcomes by business key rather than looking only at status.

~~~mermaid
flowchart TD
    A["JobExecution #1: failed"] --> B["range-0000: COMPLETED"]
    A --> C["range-0001: FAILED"]
    A --> D["range-0002: COMPLETED"]
    A --> E["range-0003: COMPLETED"]
    A --> R["Restart same JobInstance"]
    R --> S["StepExecutionSplitter<br/>checks JobRepository"]
    S --> F["range-0001: re-executes<br/>from valid checkpoint"]
    B -. "Skipped if already completed" .-> S
    D -. "Skipped if already completed" .-> S
    E -. "Skipped if already completed" .-> S
    F --> G["JobExecution #2: may be COMPLETED<br/>once all steps succeed"]
~~~

**Accurate interpretation:** Spring Batch aims to **restart partitions that need execution**, including `FAILED` partitions and potentially `STOPPED` or other incomplete states depending on policy. The aim is to **skip `COMPLETED` partitions**, unless explicitly configured to rerun. Do not assume only partitions whose status string equals `FAILED` are eligible to run.

## 2. Identifiers to Understand Before Restarting

| Concept | Meaning | Impact on Restart |
| --- | --- | --- |
| `JobInstance` | Job name plus **identifying JobParameters** | Restarting the same work creates a new `JobExecution` under the same instance |
| `JobExecution` | A single execution/attempt of a job | Gets a new ID on restart |
| Manager `StepExecution` | Worker-coordination step for the current run | May get a new execution when the job restarts |
| Worker `StepExecution` | One step execution for **one partition** | May get a new ID when the partition reruns |
| Partition key | E.g., `range-0001` | Must maintain **the same slice meaning** across runs of the same plan |
| `ExecutionContext` | Range/file ID and per-worker checkpoint | Must be restored accurately for the restarting partition |
| Business key | E.g., `order_id` | Guards against duplicate side effects during retry/replay |

One `JobInstance` can have multiple `JobExecution`s. **Avoid launching the job with a new identifying parameter just to "restart"**: that normally creates a new logical job and will not automatically recognize and skip old completed partitions.

For jobs already `COMPLETED`, invoking the exact same `JobInstance` again is normally not a valid restart. If you need to reprocess all data under a new plan, define an explicit **re-run** and idempotency strategy instead of pretending a finished job is a retry.

## 3. Who Decides Which Partitions Must Rerun?

In partitioning:

1. **`Partitioner`** defines the logical partition set via `Map<String, ExecutionContext>`; keys like `range-0001`, values like ID/file bounds.
2. **`StepExecutionSplitter`**, typically `SimpleStepExecutionSplitter`, uses the partition plan and `JobRepository` metadata to decide which worker `StepExecution`s must run in this pass.
3. **`PartitionHandler`** executes the workers selected by the splitter, locally via `TaskExecutor` or remotely via messaging.
4. **`JobRepository`** persists execution history, outcomes, counters, and context for restarts.

~~~mermaid
sequenceDiagram
    participant O as JobOperator / JobLauncher
    participant M as Manager PartitionStep
    participant H as PartitionHandler
    participant S as StepExecutionSplitter
    participant R as JobRepository
    participant W as Worker Step
    O->>M: Restart same JobInstance
    M->>H: handle(splitter, managerExecution)
    H->>S: split(managerExecution, gridSize)
    S->>R: Look up worker history by partition name
    R-->>S: COMPLETED / FAILED / STOPPED + context
    S-->>H: Set of worker executions to execute
    H->>W: Execute only selected set
    W->>R: Write checkpoint/counters/status
    W-->>H: Result
    H-->>M: Aggregate worker executions
~~~

These steps represent the **typical architectural flow**, not a strict guarantee on the exact internal ordering of every metadata operation in every version. In particular, the handler normally invokes the splitter; do not add manual calls to `partition()` or `split()` each time you want to retry a worker.

### Why Not Simply Loop Over a Map and Re-Invoke "FAILED" Entries?

If you bypass `JobRepository` and write a custom loop over failed keys:

- You do not know which checkpoints were committed and must seed the new execution.
- You cannot guarantee those workers still belong to **the right JobInstance, step name, and input snapshot**.
- You may miss `STOPPED` workers or workers in an unknown state.
- Two processes risk restarting the same partition concurrently.
- Batch history and business outcomes easily fall out of sync.

Normally, prefer **Spring Batch's built-in restart mechanism** and let the splitter choose the worker set from metadata.

## 4. How Should You Interpret Statuses?

| Worker Status Before Restart | Interpretation | Typical Default Expected Action |
| --- | --- | --- |
| `COMPLETED` | Worker finished successfully per Batch | **Skipped** on restart unless completed steps are allowed to rerun |
| `FAILED` | Worker did not finish due to an error | **Eligible to rerun/resume** per restart policy |
| `STOPPED` | Worker stopped cleanly or remained incomplete | **Eligible to continue** when the job restarts |
| `STARTING` / `STARTED` left behind after crash | Final outcome unknown or execution may still be running | **Investigate and reconcile state**; avoid blind replay |
| `UNKNOWN` | Status cannot be reliably determined | **Do not assume safe to retry**; handle operationally |

**Note:** `BatchStatus` differs from `ExitStatus`. A worker has `BatchStatus` representing lifecycle state and `ExitStatus` describing completion outcome. When deciding on a restart, rely on actual status and how Spring Batch handles executions in the repository rather than grepping logs for a string.

### Configuring `allowStartIfComplete`

A step can be configured with `allowStartIfComplete(true)` to allow rerunning even when the previous run was `COMPLETED`. For **recovering only incomplete slices**, avoid enabling this arbitrarily on the **worker step**:

~~~java
new StepBuilder("ordersWorkerStep", jobRepository)
        .<OrderInput, OrderOutput>chunk(200, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .allowStartIfComplete(false)
        .build();
~~~

`false` is intentional for illustration; it matches the goal of not rerunning completed steps. `OrderInput`, `OrderOutput`, and reader/processor/writer are application-defined types and beans. Beyond worker policy, whether the manager itself runs on restart also depends on step outcomes and job-wide configuration.

Do not use `allowStartIfComplete(true)` as a "guarantee against data loss": it can increase replays, duplicate side effects, or unnecessary load.

## 5. Configuration Example for a Restartable Partitioned Job

Example using Spring Batch 5.x-style APIs: a manager step splits the orders table into four half-open ranges, and workers process each range via a `@StepScope` reader.

### 5.1. Partitioner Producing Stable Keys and Ranges

~~~java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.context.annotation.Bean;

@Bean
Partitioner ordersPartitioner() {
    return gridSize -> {
        // Example plan fixed for this JobInstance:
        // IDs from 1 to 100000, split into four half-open intervals.
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        for (int i = 0; i < 4; i++) {
            long min = 1L + i * 25_000L;
            long maxExclusive = min + 25_000L;

            String key = String.format(Locale.ROOT, "range-%04d", i);
            ExecutionContext context = new ExecutionContext();
            context.putLong("minIdInclusive", min);
            context.putLong("maxIdExclusive", maxExclusive);

            if (partitions.putIfAbsent(key, context) != null) {
                throw new IllegalStateException("Duplicate partition key: " + key);
            }
        }
        return partitions;
    };
}
~~~

**Why not use `UUID.randomUUID()` as the key on each run?** The splitter must match workers already persisted in metadata. Fresh keys will not match prior identities. Likewise, if you keep the name `range-0001` yet shift boundaries after the job has partially processed data, old checkpoints will no longer correspond to the new work.

### 5.2. Manager and Executor

~~~java
@Bean
ThreadPoolTaskExecutor ordersPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("orders-partition-");
    executor.initialize();
    return executor;
}

@Bean
Step ordersManagerStep(
        JobRepository jobRepository,
        @Qualifier("ordersWorkerStep") Step workerStep,
        @Qualifier("ordersPartitioner") Partitioner partitioner,
        ThreadPoolTaskExecutor ordersPartitionExecutor) {

    return new StepBuilder("ordersManagerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(ordersPartitionExecutor)
            .build();
}
~~~

`Step`, `JobRepository`, `StepBuilder`, `ThreadPoolTaskExecutor`, and `Qualifier` are the corresponding Spring APIs. `ordersWorkerStep` must be a separate chunk step bean. `gridSize(4)` sets the partition-count hint; in this example, the partitioner generates **exactly four work units** under a fixed plan. Executor thread count does not decide which partitions restart; **splitter and metadata** govern worker selection.

### 5.3. Worker Reader Reading Its Range from ExecutionContext

~~~java
@Bean
@StepScope
JdbcPagingItemReader<OrderRow> ordersByRange(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minIdInclusive']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxId) {

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersByRange")
            .dataSource(dataSource)
            .selectClause("SELECT id, order_code")
            .fromClause("FROM orders")
            .whereClause("WHERE id >= :minId AND id < :maxId")
            .parameterValues(Map.of("minId", minId, "maxId", maxId))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .rowMapper((rs, rowNum) ->
                    new OrderRow(rs.getLong("id"),
                                 rs.getString("order_code")))
            .pageSize(500)
            .saveState(true)
            .build();
}
~~~

This is an illustrative example; `OrderRow` is a business record/POJO, while `JdbcPagingItemReader`, its builder, and `Order` come from Spring Batch JDBC. `@StepScope` instantiates the reader per **worker `StepExecution`**; each worker has its own `ExecutionContext`. `saveState(true)` lets the reader persist checkpoints via `ItemStream`, though restart correctness also depends on reader type, transactions, immutable source data, and state naming.

Paging sorted by `id` must rely on a **unique, stable** key. Never let the reader run `SELECT * FROM orders` without range filters: different partitions will read duplicate data even if the restart mechanism works properly.

### 5.4. Restarting via Batch Mechanisms

When a job is `FAILED` or `STOPPED` and eligible for restart, you can use the application's configured `JobOperator`:

~~~java
// failedJobExecutionId is the confirmed failed run ID.
// Assumes JobOperator is configured with JobRepository/JobRegistry.
Long newJobExecutionId = jobOperator.restart(failedJobExecutionId);
~~~

This restart call only illustrates **the API path**; callers still must handle exceptions, authorize operations, confirm the job is not currently running, and inspect the resulting new `JobExecution`. `JobOperator.restart(...)` restarts an existing job via metadata—unlike calling `JobLauncher.run(...)` with a different set of identifying parameters.

**Do not** trigger a restart simply because you see one worker fail while the rest of the job still has other workers running; confirm the execution's final status and stop/recovery policy first.

## 6. Checkpoints: A Failed Partition Does Not Always Need to Reread from Scratch

Suppose `range-0001` owns 25,000 orders and commits in chunks of 200 items. After 60 chunks commit cleanly, the worker fails on the next chunk.

~~~text
range-0001: 25,000 items

12,000 items committed successfully ← 60 chunks × 200
200 items of the failing chunk      ← may roll back
remaining items not yet processed

Restart should use valid checkpoints and reader/writer policy,
not delete 12,000 committed results by default.
~~~

If the reader supports `ItemStream`, `saveState` is configured properly, and checkpoints persist at commit boundaries, the new worker **can resume from committed state**. Items in the rolled-back chunk may be re-read/rewritten during retry/restart. If the reader is non-restartable, the source mutates, or state is inconsistent, practical recovery may require replaying the slice alongside an idempotent writer.

### Transactions and Committed State

- **Writes in a transaction aligned with chunks:** Errors triggering rollback discard uncommitted writes while preserving earlier committed chunks.
- **Target on a separate transactional system:** Checkpoints and side effects may not be atomic; losing connectivity after an external write yields an ambiguous outcome.
- **HTTP calls, messages, emails:** `JobRepository` cannot automatically roll back side effects already accepted by external services.

Hence, you cannot claim that "retrying only FAILED partitions" inherently guarantees **exactly-once effects**. You need business keys, unique constraints, transactional outbox/inbox, or target-side idempotency keys depending on the side effect.

## 7. Distinguishing Failed Partitions from Stopped Partitions

A common mistake is writing code that **only selects `STATUS = 'FAILED'`** and reruns them manually. That can miss stopped incomplete partitions or fail to handle executions left in an unknown state after a crash.

| Scenario | Appropriate Action |
| --- | --- |
| One partition `FAILED`, the rest `COMPLETED` | Fix the root cause; restart the job so the splitter picks slices to run |
| One partition `STOPPED` after a valid stop request | Check restartability and checkpoints; resume via Batch mechanisms |
| Worker reports `STARTED` while host died | Verify actual process state, metadata/locks; reconcile before replaying |
| `UNKNOWN` or inconsistent metadata | Investigate the incident; never force `COMPLETED`/`FAILED` via arbitrary SQL |
| Want to rerun a `COMPLETED` partition because business rules changed | Requires a dedicated replay/reprocess plan; do not expect default restart to rerun it |

"Rerun only failed partitions" should be understood as **recovering incomplete work slices and avoiding rerunning succeeded ones**. In production systems, `STOPPED` statuses and edge cases must also be covered in operational runbooks.

## 8. Verifying with JobRepository

Worker executions can be queried through metadata. Commonly used tables:

| Table | Purpose |
| --- | --- |
| `BATCH_JOB_INSTANCE` | Identifies the JobInstance and job identity |
| `BATCH_JOB_EXECUTION` | Each run/restart of a job |
| `BATCH_STEP_EXECUTION` | Status, counters, timestamps, names of manager/worker executions |
| `BATCH_STEP_EXECUTION_CONTEXT` | Worker `ExecutionContext`: ranges/files and checkpoints |

### 8.1. Listing Workers of a JobExecution

~~~sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

The query also returns the manager step if it belongs to this execution; filter workers using your application's `STEP_NAME`. Partitioned worker names typically take the form `ordersWorkerStep:range-0001`.

### 8.2. Comparing Partition History Across Restarts

~~~sql
SELECT
    je.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME LIKE 'ordersWorkerStep:%'
ORDER BY je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
~~~

This syntax illustrates the default metadata schema; table names may change with custom prefixes. `LIKE` filters worker names based on **this example's convention**, not a universal rule for every job.

Expected output in the four-partition example:

| JobExecution | Worker step name | Status |
| --- | --- | --- |
| #1 | `ordersWorkerStep:range-0000` | COMPLETED |
| #1 | `ordersWorkerStep:range-0001` | FAILED |
| #1 | `ordersWorkerStep:range-0002` | COMPLETED |
| #1 | `ordersWorkerStep:range-0003` | COMPLETED |
| #2 | `ordersWorkerStep:range-0001` | COMPLETED |

If the restart pass contains only `range-0001`, that indicates the mechanism skipping already-completed partitions is working properly. Having a different `STEP_EXECUTION_ID` for `range-0001` in run #2 than in run #1 is normal.

**Do not sum all `readCount` or `writeCount` across every attempt and claim that as unique items written.** A worker may process partway before failing, then resume or replay. Unique business counts must be reconciled at the target by business key.

### 8.3. Observing with JobExplorer

~~~java
JobExecution execution = jobExplorer.getJobExecution(jobExecutionId);
if (execution == null) {
    throw new IllegalArgumentException("JobExecution does not exist");
}

execution.getStepExecutions().stream()
        .filter(step -> step.getStepName()
                .startsWith("ordersWorkerStep:"))
        .forEach(step -> System.out.printf(
                "%s: %s, read=%d, write=%d, rollback=%d%n",
                step.getStepName(),
                step.getStatus(),
                step.getReadCount(),
                step.getWriteCount(),
                step.getRollbackCount()));
~~~

`JobExplorer` is a suitable read API for building dashboards or diagnostic tools; the snippet assumes `jobExplorer` and `jobExecutionId` are provided. For full `JobInstance` history, inspect **all related JobExecutions**, not just one run. Never directly modify `STATUS`, `VERSION`, or serialized contexts in Batch tables to force the framework to treat a worker as complete.

## 9. How Do Local and Remote Partitioning Differ on Restart?

### Local: TaskExecutorPartitionHandler

Workers run via `TaskExecutor` in the same JVM. After a failure and restart, the handler receives **the set of worker executions chosen by the splitter**, not necessarily all partitions. The executor caps concurrency; for instance, with four partitions where only one needs restart, only one logical work unit is dispatched even if the pool has eight threads.

### Remote: MessageChannelPartitionHandler

The manager dispatches worker requests over a message transport. On restart, check additionally:

- Was the request **ACKed** by the broker or could it be redelivered?
- Has the old worker **truly stopped** or merely lost connectivity with the manager?
- Was `StepExecution` metadata updated after commit?
- Could two workers process the same partition simultaneously? Do you need a claim/dedup mechanism?
- Does the writer tolerate replay if a message is redelivered after a timeout?

~~~mermaid
flowchart LR
    M["Manager: restart JobInstance"] --> S["Splitter: select incomplete partitions"]
    S --> H["MessageChannelPartitionHandler"]
    H --> Q["Broker / request channel"]
    Q --> W["Remote worker"]
    W <--> R[("Shared JobRepository")]
    W --> D[("Business database/API")]
    M <--> R
~~~

A message may be redelivered due to infrastructure failures. Therefore, even though the splitter cleanly chose `range-0001`, that does **not** guarantee the transport delivers the request only once or that side effects happen once. Metadata and target-side idempotency must work together to ensure correct outcomes.

## 10. Runbook: Recovering Only Incomplete Work Slices

When alerted about a failed partitioned job, operators can follow this sequence:

1. **Confirm job-wide status:** Ensure the current JobExecution is in a restartable state; verify no old worker/process is still silently running.
2. **Identify the exact JobInstance:** Record job name, identifying `JobParameters`, input version, snapshot/watermark, and previous `JobExecutionId`.
3. **List worker executions:** Query `BATCH_STEP_EXECUTION` or `JobExplorer`; classify `COMPLETED`, `FAILED`, `STOPPED`, and unknown partitions.
4. **Analyze root cause:** DB deadlocks, network timeouts, resource exhaustion, bad data, stateful reader/processor/writer, or lost messages.
5. **Verify checkpoints and partition plan:** Key → range/file must match the first run. Do not change `gridSize` if doing so alters the mapping for the same JobInstance.
6. **Confirm writer safety:** Are transactions, unique constraints, idempotency keys, and external side effects protected under replay?
7. **Restart via the right API:** Use Batch's restart mechanism (e.g., `JobOperator.restart`) after resolving the blocker; never arbitrarily fabricate a new JobInstance.
8. **Monitor selected workers:** Confirm the splitter does not rerun `COMPLETED` partitions against policy; watch counters/rollbacks/lock waits of remaining workers.
9. **Reconcile final outcomes:** Verify against source and target business keys, inserted/duplicate/no-op rows, business rules, and partition statuses.
10. **Document the incident:** Record root cause, affected partitions, infrastructure changes, restart duration, and preventive actions.

### Operational Metrics to Record

| Metric | Why It Matters |
| --- | --- |
| Count of partitions in `COMPLETED`, `FAILED`, `STOPPED` | Defines recovery scope |
| New worker executions in the restart run | Confirms selectivity—no wasteful reruns |
| `readCount` / `writeCount` and per-partition error rates | Tracks progress and processing health |
| `commitCount` / `rollbackCount` | Reveals retries, deadlocks, and unstable transactions |
| Read/write latency, DB pool, CPU, I/O | Pinpoints the bottleneck that caused partition failure |
| Unique business keys, conflicts/dedups/no-ops | Verifies zero missed or duplicated data |
| Restart duration and total completion time | Measures recovery efficiency |

Optimizing "rerun only failed slices" saves cost, yet **data correctness** always outweighs how many workers rerun. A `COMPLETED` partition whose writer caused inconsistent side effects may need its own reconciliation/remediation plan rather than mere status filtering.

## 11. Mandatory Tests

| Scenario | What to Verify |
| --- | --- |
| Four partitions, only one `FAILED` | After restart, `COMPLETED` partitions are skipped per configuration |
| One worker commits 60 chunks then fails | Checkpoints/retries process only uncommitted work without losing prior data |
| Worker `STOPPED` via valid stop command | Workflow can resume if supported; not forgotten by filtering only `FAILED` |
| Restarting the same JobInstance | Gets a new `JobExecution` while partition keys/ranges stay stable |
| Launching with different identifying parameters | Recognized as a new JobInstance, not mistaken for a restart |
| Changing `gridSize` alters key → range | Risk detected and new plan blocked on old restart |
| Two partitions read overlapping ranges | Business-key reconciliation catches the bug even if all statuses are `COMPLETED` |
| Remote worker commits yet reply is lost | Reconciliation and idempotent writer prevent double side effects |
| Writer calls a non-idempotent API | Force timeout and retry to catch duplicate side effects |
| Metadata stuck in `STARTED` after crash | Runbook verifies real process state rather than replaying unconditionally |

### Case Exercise

A job splits into 8 partitions. After the first run, 5 partitions are `COMPLETED`, 2 are `FAILED`, and 1 is `STOPPED`. The engineering team writes a script that queries only `STATUS='FAILED'` rows from `BATCH_STEP_EXECUTION` and manually invokes workers for those two partitions.

**Questions:**

1. Why might this script fail to recover all missing data?
2. Which Spring Batch component should decide which worker executions must run on restart?
3. If a `FAILED` worker already wrote 10,000 items cleanly before failing, must you delete all its output?
4. Why can changing identifying `JobParameters` to create a new instance cause all eight partitions to rerun?

**Answer guidance:** The `STOPPED` partition may also need to resume; filtering strictly by `FAILED` is insufficient in many cases. `StepExecutionSplitter` works with `JobRepository` to select workers, and `PartitionHandler` executes them. Committed chunks are normally preserved; retries rely on checkpoints and idempotency rather than wiping data. A new instance does not automatically inherit completed history from the old instance.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, worker/manager, and restarts.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and step restart policies.
- [Spring Batch API — SimpleStepExecutionSplitter](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): selecting worker executions from partitions and metadata.
- [Spring Batch API — StepExecutionSplitter](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/StepExecutionSplitter.html): `split()` contract.
- [Spring Batch API — JobOperator](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/launch/JobOperator.html): job operation API, including restarts.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): metadata for `JobInstance`, `JobExecution`, and `StepExecution`.

> **Takeaway:** The goal of "rerunning only failed partitions" is **skipping already-completed partitions and accurately recovering incomplete work**. Use same-`JobInstance` restarts, let `StepExecutionSplitter` consult `JobRepository`, keep partition keys/inputs/checkpoints stable, and ensure writers are idempotent under replay.
