# StepExecution Status on Restart in Spring Batch

## Lesson Objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, or distributed workers is only safe when **execution statuses are interpreted accurately and incomplete work can resume reliably**.

This lesson belongs to the **Restartability** chapter, focusing on the question: **When a JobInstance is restarted, how does Spring Batch use the previous StepExecution status to skip, rerun, or reject a step?**

After completing this lesson, you will be able to:

- Distinguish a `StepExecution`'s `BatchStatus` from `ExitStatus` and `JobExecution` status.
- Explain why `COMPLETED` steps are normally skipped while `FAILED`/`STOPPED` steps can rerun during a valid restart.
- Understand the operational meaning of stale `STARTED`, `STOPPING`, `UNKNOWN`, and `ABANDONED` statuses without arbitrarily editing metadata.
- Master two key configuration flags: `allowStartIfComplete` and `startLimit`.
- Connect step reruns with `StepExecutionContext`, checkpoints, committed transactions, idempotency, and actual target data.
- Design multi-step restart test scenarios and distinguish restarts from creating a new `JobInstance`.
- Apply status principles to multi-threaded steps, parallel flows, local/remote partitioning, and remote chunking.

> **Illustrative version:** Spring Batch **5.2.x**, Java 17+, and Spring Framework 6.x. Examples may require additional imports, beans, and schemas to run in a specific project. Claims regarding business data accuracy hold only when transactions and idempotency are properly designed.

## 1. Three Status Layers That Must Not Be Conflated

Before examining `StepExecution.status`, identify the exact entity under discussion.

```mermaid
flowchart TD
    I["JobInstance: job name + identifying JobParameters"] --> E1["JobExecution run 1: FAILED"]
    I --> E2["JobExecution run 2: COMPLETED"]
    E1 --> S11["StepExecution prepare: COMPLETED"]
    E1 --> S12["StepExecution import: FAILED"]
    E2 --> S21["StepExecution import: COMPLETED"]
    E2 --> S22["StepExecution publish: COMPLETED"]
    S12 -. "saved checkpoint / state" .-> S21
```

**`JobInstance`** represents a logical unit of work, e.g., `settlementJob` for day D's snapshot. **`JobExecution`** is one attempt to run that instance. On restart, Spring Batch creates a **new JobExecution** rather than mutating the old execution into a fresh run.

**`StepExecution`** is one execution of a step inside a JobExecution. When a step must run again on restart, it gets a **new StepExecution** with its own ID, timestamps, and status. Old StepExecutions remain in the repository for auditing and state recovery.

| Property | Question It Answers | What Not to Infer |
| --- | --- | --- |
| `JobInstance` | Which logical unit of data is being processed? | Not each JVM startup |
| `JobExecution.status` | How did the overall job fare in this execution attempt? | Does not imply every step succeeded |
| `StepExecution.status` | How did this step fare in this specific execution? | Does not mean every external side effect committed exactly once |
| `StepExecution.exitStatus` | How should the flow interpret the step's outcome? | Does not replace `BatchStatus` |
| `StepExecution.executionContext` | What state was saved for continuation? | Does not automatically guarantee exactly-once |
| `JobRepository` | Where are metadata and history stored? | Does not replace business system transactions |

### `BatchStatus` vs. `ExitStatus`

`BatchStatus` is an enum representing the **technical lifecycle**: `STARTING`, `STARTED`, `STOPPING`, `STOPPED`, `FAILED`, `COMPLETED`, `ABANDONED`, `UNKNOWN`.

`ExitStatus` contains an **exit code** and optional description—typically `COMPLETED`, `FAILED`, or a custom code set by a listener or flow. Flow transitions like `on("FAILED")` evaluate the **exit code**, not simply the `BatchStatus` enum.

```java
StepExecution stepExecution = /* received by listener from Spring Batch */;
BatchStatus technicalStatus = stepExecution.getStatus();
ExitStatus flowResult = stepExecution.getExitStatus();

String exitCode = flowResult.getExitCode();
String exitDescription = flowResult.getExitDescription();
```

A listener may attach a warning code to `ExitStatus` while the StepExecution remains technically `COMPLETED`. Conversely, if a flow uses `end()` when a step fails, **JobExecution can finish as COMPLETED** and refuse default restarts even though an earlier step was `FAILED`. Always inspect **technical status, exit code, and flow definition** together.

## 2. `StepExecution.status` Matrix on Restart

The statuses below describe the **previous run's StepExecution**; they do not imply every case automatically allows creating a new JobExecution. **First, the JobInstance and JobExecution must be eligible for restart**, and only then is each step's status evaluated.

| Previous Status | Handling on Valid Restart | Operational Meaning |
| --- | --- | --- |
| **`COMPLETED`** | **Usually skips step** if `allowStartIfComplete=false`; may rerun if `true` | Framework recorded step as done; avoid needlessly repeating side effects |
| **`FAILED`** | **Eligible to rerun**, creating a new StepExecution using appropriate checkpoints | Must identify root cause and ensure retries/replays cause no duplicates |
| **`STOPPED`** | **Eligible to resume** when JobExecution is restartable and step policy permits | Controlled stop; still inspect transactions/in-flight work |
| **`ABANDONED`** | **Skipped on restart** under standard step restart mechanics | Used for steps the framework shouldn't auto-rerun; needs explicit operational decision |
| **`UNKNOWN`** | Not considered safe for auto-restart; requires inspection and state recovery | Unknown whether actual outcomes committed |
| **`STARTING` / `STARTED`** | Normally an active running state; **never launch concurrently** merely on suspicion of process death | Verify worker/manager processes and metadata |
| **`STOPPING`** | Not yet `STOPPED`; wait for stop completion or handle incident | Transactions/workers may still be active |

**Distinguishing `ABANDONED`:** An **`ABANDONED` StepExecution** specifically means that step is skipped on restart under default handling, whereas an **`ABANDONED` JobExecution** is not treated as a normally restartable run. Never assign `ABANDONED` to mask an error or force a workflow forward if business rules truly require reprocessing the data.

Do not reduce the table above to naive logic like:

```java
// Wrong: deciding restarts from a raw status string alone.
if ("FAILED".equals(previousStatus)) {
    forceRunStepAgain();
}
```

Spring Batch evaluates `JobRepository`, StepExecution history of **the same JobInstance**, `Step` configuration, start-limit policies, JobExecution status, and flow rules. Forcing steps outside the framework can bypass checkpoints and produce duplicate side effects.

## 3. Three-Step Example: `prepare` → `import` → `publish`

Suppose job `dailySettlement` has three sequential steps:

1. `prepareSnapshot`: builds an immutable input snapshot; may already be done.
2. `importPayments`: chunked reader/processor/writer with checkpoints and an idempotent writer.
3. `publishSummary`: verifies completeness and publishes final reports.

```mermaid
flowchart LR
    P["prepareSnapshot"] --> I["importPayments"] --> U["publishSummary"]
```

First run fails inside `importPayments` after several chunks committed:

| Execution | `prepareSnapshot` | `importPayments` | `publishSummary` | JobExecution |
| --- | --- | --- | --- | --- |
| Run 1 | **COMPLETED** | **FAILED** | Not yet executed | FAILED |
| Run 2, default restart | **Skipped**, not re-executed | **Rerun** with new StepExecution | Runs after import succeeds | COMPLETED |

Run 1's `StepExecution` rows are not "mutated to COMPLETED" when Run 2 succeeds. The repository preserves **full attempt history**.

### What If Failure Happens in `publish`?

If `prepareSnapshot` and `importPayments` are `COMPLETED` while `publishSummary` is `FAILED`, normal restart skips the first two steps and reruns only the publish step. This is a primary benefit of restartability: **no reprocessing of the entire dataset when only the tail step failed**.

However, if `publishSummary` already called an external API successfully and failed right before recording status, restarting can call that API again. A `FAILED` status does not reveal whether the API call executed. You need idempotency keys or an outbox/manifest.

## 4. Rerun Decisions Rely on More Than the Final Status

Spring Batch evaluates at least four factors:

1. **Is the JobInstance restartable?** Same job name and identifying `JobParameters`; a `COMPLETED` JobInstance cannot be relaunched as a restart under default behavior.
2. **Did the prior JobExecution finish clearly / qualify?** `FAILED`/`STOPPED` allow restarts; active `STARTED` or `UNKNOWN` require verification and safe recovery.
3. **What is the latest status of that step name in the JobInstance?** `COMPLETED` typically skips, `FAILED`/`STOPPED` can rerun, and `ABANDONED` follows special skip rules.
4. **Do step policies permit it?** `allowStartIfComplete`, `startLimit`, flow transitions, restartability flags, and step dependencies can govern the outcome.

```mermaid
flowchart TD
    S["Request to resume job"] --> J{"Is JobInstance restartable?"}
    J -->|No| X["Reject or plan new JobInstance reprocess"]
    J -->|Yes| E{"Did prior execution end cleanly?"}
    E -->|No / uncertain| Q["Inspect manager, workers, JobRepository, and business sink"]
    E -->|Yes| C{"Latest step status?"}
    C -->|COMPLETED| A{"allowStartIfComplete?"}
    A -->|false| K["Skip completed step"]
    A -->|true| L["Check startLimit and rerun"]
    C -->|FAILED / STOPPED| L
    C -->|ABANDONED| K
    C -->|STARTED / UNKNOWN / STOPPING| Q
    L --> R["Create new StepExecution, load checkpoint when applicable"]
```

Note that this diagram is simplified; Spring Batch may check additional flow/JobRepository metadata and policies. Do not treat the diagram as a substitute for the actual behavior of your installed version.

## 5. `allowStartIfComplete`: Allowing a Completed Step to Rerun

By default, a step already `COMPLETED` within the same JobInstance **does not rerun** on restart. Still, certain steps are meant to rerun—such as re-validating data, cleaning temporary staging, or regenerating reports from persisted data. In those cases, consider `allowStartIfComplete(true)`.

```java
@Bean("validateSnapshotStep")
Step validateSnapshotStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("validateTasklet") Tasklet tasklet) {

    return new StepBuilder("validateSnapshot", jobRepository)
            .tasklet(tasklet, transactionManager)
            .allowStartIfComplete(true)
            .build();
}
```

**Exact meaning:** When the **JobInstance is eligible for restart**, the framework is allowed to re-execute this step even if a prior `StepExecution` of it ended `COMPLETED`.

`allowStartIfComplete(true)` **does not mean**:

- Allowing relaunch of an **already-`COMPLETED` JobInstance** with the same identifying JobParameters.
- Automatically guaranteeing that running the step's side effects multiple times is safe.
- Forcing the step to execute even when flow transitions bypass it.
- Bypassing `startLimit` or other repository checks.

### When Should You NOT Enable It?

Suppose `prepareSnapshot` overwrites the snapshot table from a live changing source. If Run 1 fails during import and Run 2 restarts `prepareSnapshot`, the snapshot may shift while `importPayments`'s reader checkpoint still points into the old input. The result can **miss or misprocess items**.

Therefore, for a step that **creates input snapshots for downstream steps**, you normally want it `COMPLETED` and **not rerun** on restart, unless explicit versioning and checkpoint migration exist.

## 6. `startLimit`: Capping How Many Times a Step Starts

`startLimit(n)` caps how many times a step may start within **one JobInstance**; exceeding it causes Spring Batch to throw `StartLimitExceededException` or an execution-context-specific failure.

```java
@Bean("importPaymentsStep")
Step importPaymentsStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemStreamReader<Payment> reader,
        ItemProcessor<Payment, ProcessedPayment> processor,
        ItemWriter<ProcessedPayment> writer) {

    return new StepBuilder("importPayments", jobRepository)
            .<Payment, ProcessedPayment>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .startLimit(3)
            .allowStartIfComplete(false)
            .build();
}
```

For example, `startLimit(3)` sets a **step launch cap**, not "three retries per item" and not "three failures plus one extra restart." Each time the step actually starts inside the same JobInstance counts against metadata; skipping an already-`COMPLETED` step does not necessarily consume an additional start.

To retry transient errors inside a chunk, use fault-tolerance settings like `retry(...)/retryLimit(...)` at the item/chunk level—never confuse them with `startLimit`.

### Distinguishing Three Limit Layers

| Limit | What It Controls | Example |
| --- | --- | --- |
| `startLimit` | Number of **Step** starts within a JobInstance | At most three import runs |
| `retryLimit` | Number of processing retries per fault-tolerance policy | Retrying transient DB errors |
| Broker max redelivery | Number of middleware message redeliveries to workers | Three attempts before DLQ |

Limits can multiply: one JobExecution can retry items many times, and multiple JobExecutions can rerun the same step. Never use `startLimit` as a substitute for broker retries or idempotency.

## 7. Checkpoints: `STEP FAILED` Does Not Mean All Data Rolled Back

Chunk-oriented steps normally commit chunk by chunk. If a step fails on the fourth chunk, **previously committed chunks still remain**.

Example with `chunk(2)` and an immutable input snapshot of IDs 10, 20, 30, 40, 50, 60:

| Point in Time | StepExecution Status | Committed DB State | Durable Reader Checkpoint |
| --- | --- | --- | --- |
| Before running | STARTING / STARTED | Empty | 0 |
| After chunk 1 | STARTED | 10, 20 | After item 20 |
| After chunk 2 | STARTED | 10, 20, 30, 40 | After item 40 |
| Chunk 3 fails before commit | FAILED after error handling | **Still has 10–40** | **Still after item 40** |
| Restart JobInstance | New StepExecution STARTED | Retains 10–40 | Reader resumes from checkpoint |
| After completion | COMPLETED | 10–60 | End of input |

This is the **ideal model** with immutable input, a single appropriate transaction manager, and a reader/writer honoring `ItemStream` lifecycles. For outputs in external APIs/queues/separate DBs, checkpoints **do not guarantee** side effects committed atomically together.

### Step `ExecutionContext` on Restart

`StepExecutionContext` stores resume state such as reader position, last sort key, file offset, or partition bounds. `ItemStream.open(context)` reads persisted state at initialization; `ItemStream.update(context)` updates position at checkpoint boundaries before commit.

```java
@Override
public void open(ExecutionContext context) {
    currentIndex = context.getInt("paymentReader.nextIndex", 0);
}

@Override
public void update(ExecutionContext context) {
    context.putInt("paymentReader.nextIndex", currentIndex);
}
```

This snippet is only the state contract of a custom reader, not a full implementation. Key names must be stable and not collide with other `ItemStream`s in the same StepExecution.

**`JobExecutionContext` differs from `StepExecutionContext`:** Job context is meant for inter-step data handoffs and is typically persisted at step boundaries, not used as a per-chunk checkpoint or concurrent accumulator for parallel steps.

### When Can Restarts Not Trust Checkpoints?

- Reader queries a **live** source mutated via updates/deletes/inserts between JobExecutions.
- Sort key is non-unique or changes across runs.
- Reader `name`, `saveState`, serialization schema, or paging logic changed.
- Multi-threaded step has multiple chunks committing **out of order** while the reader only stores a linear offset.
- Remote worker committed yet manager-side reply/metadata failed to persist.
- Writer performs side effects outside the checkpoint transaction.

In those cases, you need snapshots/watermarks, idempotency, process indicators, stable range partitioning, or a controlled reprocessing plan.

## 8. Spring Batch 5.2.x Example: A Three-Step Job with Status Listener

The snippets below present a reference configuration focusing on statuses and restarts; `DataSource`, `JobRepository`, transaction manager, migrations, and supporting beans are assumed configured.

### 8.1. Input, Output, and Job Identity

```java
public record Payment(long id, BigDecimal amount) {}

public record ProcessedPayment(
        String runKey,
        long paymentId,
        BigDecimal netAmount) {}
```

```java
JobParameters params = new JobParametersBuilder()
        .addString("businessDate", "2026-11-25", true)
        .addString("snapshotId", "snapshot-2026-11-25-v1", true)
        .addString("runKey", "settlement-2026-11-25-v1", true)
        .addString("traceId", "operator-req-001", false)
        .toJobParameters();
```

Identifying parameters define the **JobInstance**. When restarting the same JobInstance, keep identifying values unchanged; changing an identifying `run.id` creates another JobInstance rather than **resuming the old checkpoint**.

### 8.2. `@StepScope` Reader with Checkpointing

```java
@Bean("paymentReader")
@StepScope
JdbcPagingItemReader<Payment> paymentReader(
        DataSource dataSource,
        @Value("#{jobParameters['snapshotId']}") String snapshotId) {

    return new JdbcPagingItemReaderBuilder<Payment>()
            .name("paymentReader")
            .dataSource(dataSource)
            .selectClause("SELECT payment_id, gross_amount")
            .fromClause("FROM payment_snapshot")
            .whereClause("WHERE snapshot_id = :snapshotId")
            .parameterValues(Map.of("snapshotId", snapshotId))
            .sortKeys(Map.of("payment_id", Order.ASCENDING))
            .pageSize(200)
            .rowMapper((rs, rowNum) -> new Payment(
                    rs.getLong("payment_id"),
                    rs.getBigDecimal("gross_amount")))
            .saveState(true)
            .build();
}
```

For `payment_snapshot`, `(snapshot_id, payment_id)` should be unique; the item set must stay immutable across restarts. `@StepScope` enables late binding per StepExecution, yet **does not guarantee a separate reader per thread** in a multi-threaded step.

### 8.3. Stateless Processor and Idempotent Writer

```java
@Bean("paymentProcessor")
@StepScope
ItemProcessor<Payment, ProcessedPayment> paymentProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    BigDecimal factor = new BigDecimal("0.98");
    return payment -> new ProcessedPayment(
            runKey,
            payment.id(),
            payment.amount()
                    .multiply(factor)
                    .setScale(2, RoundingMode.HALF_EVEN));
}
```

```java
@Bean("paymentWriter")
JdbcBatchItemWriter<ProcessedPayment> paymentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<ProcessedPayment>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO processed_payment
                    (run_key, payment_id, net_amount)
                VALUES (:runKey, :paymentId, :netAmount)
                ON CONFLICT (run_key, payment_id)
                DO UPDATE SET net_amount = EXCLUDED.net_amount
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("runKey", item.runKey())
                            .addValue("paymentId", item.paymentId())
                            .addValue("netAmount", item.netAmount()))
            .build();
}
```

The SQL targets **PostgreSQL** and requires a unique key on `(run_key, payment_id)`. This provides row-level idempotency for the same payload/version; if inputs change, UPSERT overwrites old results, so snapshots and versioning policies must be enforced.

### 8.4. Listener Observing Step Status

```java
@Bean("stepAuditListener")
StepExecutionListener stepAuditListener() {
    return new StepExecutionListener() {
        @Override
        public void beforeStep(StepExecution stepExecution) {
            System.out.printf(
                    "START step=%s execution=%d jobExecution=%d%n",
                    stepExecution.getStepName(),
                    stepExecution.getId(),
                    stepExecution.getJobExecutionId());
        }

        @Override
        public ExitStatus afterStep(StepExecution stepExecution) {
            System.out.printf(
                    "END step=%s status=%s exit=%s read=%d write=%d "
                    + "commits=%d rollbacks=%d%n",
                    stepExecution.getStepName(),
                    stepExecution.getStatus(),
                    stepExecution.getExitStatus().getExitCode(),
                    stepExecution.getReadCount(),
                    stepExecution.getWriteCount(),
                    stepExecution.getCommitCount(),
                    stepExecution.getRollbackCount());

            return null; // Do not alter computed ExitStatus.
        }
    };
}
```

`beforeStep` and `afterStep` fire only when the **step actually executes** per step lifecycle. For a step skipped on restart, do not expect its listener to run again; query JobRepository to view old StepExecutions.

**Never** use a listener updating a singleton `lastStepStatus` field across concurrent jobs: statuses will interleave across StepExecutions. In production, use structured logging and metrics with bounded tag cardinality.

### 8.5. Two Tasklets and Processing Step

```java
@Bean("prepareSnapshotStep")
Step prepareSnapshotStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("prepareSnapshotTasklet") Tasklet tasklet) {

    return new StepBuilder("prepareSnapshot", repository)
            .tasklet(tasklet, transactionManager)
            .allowStartIfComplete(false)
            .listener(stepAuditListener())
            .build();
}

@Bean("importPaymentsStep")
Step importPaymentsStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("paymentReader") ItemStreamReader<Payment> reader,
        @Qualifier("paymentProcessor")
        ItemProcessor<Payment, ProcessedPayment> processor,
        @Qualifier("paymentWriter")
        ItemWriter<ProcessedPayment> writer) {

    return new StepBuilder("importPayments", repository)
            .<Payment, ProcessedPayment>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .startLimit(3)
            .allowStartIfComplete(false)
            .listener(stepAuditListener())
            .build();
}

@Bean("publishSummaryStep")
Step publishSummaryStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("publishSummaryTasklet") Tasklet tasklet) {

    return new StepBuilder("publishSummary", repository)
            .tasklet(tasklet, transactionManager)
            .listener(stepAuditListener())
            .build();
}

@Bean("dailySettlementJob")
Job dailySettlementJob(
        JobRepository repository,
        @Qualifier("prepareSnapshotStep") Step prepare,
        @Qualifier("importPaymentsStep") Step importStep,
        @Qualifier("publishSummaryStep") Step publish) {

    return new JobBuilder("dailySettlement", repository)
            .start(prepare)
            .next(importStep)
            .next(publish)
            .build();
}
```

`prepareSnapshotTasklet` and `publishSummaryTasklet` are **application-supplied beans**. Skeleton example:

```java
@Bean("prepareSnapshotTasklet")
Tasklet prepareSnapshotTasklet() {
    return (contribution, context) -> {
        // Verify snapshot already exists and is immutable;
        // do not overwrite snapshot during restart.
        return RepeatStatus.FINISHED;
    };
}

@Bean("publishSummaryTasklet")
Tasklet publishSummaryTasklet() {
    return (contribution, context) -> {
        // Reconcile business keys and emit idempotent publish marker.
        return RepeatStatus.FINISHED;
    };
}
```

The tasklet comments highlight the contract that real production code must implement. Do not treat this skeleton as an immediately failure-resilient publish solution.

## 9. Testing `FAILED` → Restart and `StepExecution` History

An essential test must verify **different JobExecution, same JobInstance**, that an already-`COMPLETED` step **does not rerun**, that the `FAILED` step reruns, and that committed data has no duplicates.

### 9.1. Single-Shot Fault Injection in the Writer

Create a decorator in the **test profile** that throws right before writing the chunk containing `paymentId=30`:

```java
public final class FailOnceWriter
        implements ItemWriter<ProcessedPayment> {

    private final ItemWriter<ProcessedPayment> delegate;
    private final AtomicBoolean failOnce;

    public FailOnceWriter(
            ItemWriter<ProcessedPayment> delegate,
            AtomicBoolean failOnce) {
        this.delegate = delegate;
        this.failOnce = failOnce;
    }

    @Override
    public void write(Chunk<? extends ProcessedPayment> items)
            throws Exception {

        boolean has30 = items.getItems().stream()
                .anyMatch(p -> p.paymentId() == 30L);

        if (has30 && failOnce.compareAndSet(true, false)) {
            throw new IllegalStateException("Injected writer failure");
        }

        delegate.write(items);
    }
}
```

Keep `AtomicBoolean(true)` scoped across **both launches** in the test; wire the decorator into `importPaymentsStep` instead of the original writer. With chunk size 2 over IDs 10,20,30,40,50,60, the first run commits chunk 1 while chunk 2 fails before reaching the delegate.

**Caveat:** The production step example above configures `chunk(200)`. To trigger the chunk-2 failure fixture and assert **2 committed rows after the first run**, the test profile must explicitly configure `chunk(2)`. Never assert "2 rows" under `chunk(200)` with only 6 input items.

### 9.2. JUnit + Spring Batch Test

Configure a test context using `@SpringBatchTest`, `@SpringBootTest`, `JobLauncherTestUtils`, `JdbcTemplate`, and a test datasource/schema. This is a **logic skeleton**, not runnable as-is without beans, fixtures, and fault injection wired up.

```java
@Test
void failedStepRestartsButCompletedStepIsSkipped() throws Exception {
    JobParameters params = new JobParametersBuilder()
            .addString("businessDate", "2026-11-25", true)
            .addString("snapshotId", "fixture-v1", true)
            .addString("runKey", "fixture-run-1", true)
            .toJobParameters();

    JobExecution first = jobLauncherTestUtils.launchJob(params);
    assertEquals(BatchStatus.FAILED, first.getStatus());

    StepExecution firstPrepare = findStep(first, "prepareSnapshot");
    StepExecution firstImport = findStep(first, "importPayments");

    assertEquals(BatchStatus.COMPLETED, firstPrepare.getStatus());
    assertEquals(BatchStatus.FAILED, firstImport.getStatus());

    JobExecution restarted = jobLauncherTestUtils.launchJob(params);
    assertEquals(BatchStatus.COMPLETED, restarted.getStatus());

    assertEquals(
            first.getJobInstance().getInstanceId(),
            restarted.getJobInstance().getInstanceId());
    assertNotEquals(first.getId(), restarted.getId());

    StepExecution secondImport = findStep(restarted, "importPayments");
    StepExecution secondPublish = findStep(restarted, "publishSummary");

    assertEquals(BatchStatus.COMPLETED, secondImport.getStatus());
    assertEquals(BatchStatus.COMPLETED, secondPublish.getStatus());
    assertNotEquals(firstImport.getId(), secondImport.getId());

    // A step COMPLETED in attempt 1 normally does not re-execute.
    assertTrue(restarted.getStepExecutions().stream()
            .noneMatch(s -> s.getStepName().equals("prepareSnapshot")));
}

private StepExecution findStep(JobExecution execution, String name) {
    return execution.getStepExecutions().stream()
            .filter(s -> s.getStepName().equals(name))
            .findFirst()
            .orElseThrow();
}
```

This test requires a linear job/flow like Section 8 and idempotent fixtures. In harnesses using custom decorators/flows, **count invocations of the prepare tasklet** rather than relying solely on presence/absence in an in-memory collection; what matters is that the step **never re-executed**.

### 9.3. Assert Output and Checkpoints, Not Status Alone

```java
Long count = jdbcTemplate.queryForObject(
        "SELECT COUNT(*) FROM processed_payment WHERE run_key = ?",
        Long.class,
        "fixture-run-1");

assertEquals(6L, count);
```

With 6 valid input IDs and an idempotent writer, final output must contain exactly 6 business keys. Also verify the full ID set or use a `LEFT JOIN` to catch missing items; `COUNT(*)=6` alone is sufficient only when unique key constraints and coverage are verified.

### 9.4. Testing `allowStartIfComplete`

With a job where `validateSnapshot` is `COMPLETED` and a subsequent step failed, restart:

- If `allowStartIfComplete=false`, expect validation not to run again.
- If `true`, expect the validation listener/tasklet to be invoked again **once inside the new JobExecution** when flow reaches that step.
- Both tests must leave the job **not yet `COMPLETED`** before restarting. Never use an already-`COMPLETED` JobInstance to test this flag.

### 9.5. Testing `startLimit`

Intentionally fail `importPayments` across multiple runs of the same JobInstance with `startLimit(2)`. Two step starts are permitted in this example; the next attempt exceeds the limit and the job cannot resume the step normally. The test must keep `JobRepository` metadata **unpurged between launches**; resetting the DB each run invalidates the start count.

## 10. Reading State from JobRepository

When investigating restarts, never look only at logs from the latest run; inspect the history of **all JobExecutions of the same JobInstance** and their associated StepExecutions.

### 10.1. SQL Listing StepExecutions by JobInstance

```sql
SELECT ji.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.STATUS AS JOB_STATUS,
       se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS AS STEP_STATUS,
       se.EXIT_CODE,
       se.READ_COUNT,
       se.WRITE_COUNT,
       se.COMMIT_COUNT,
       se.ROLLBACK_COUNT,
       se.START_TIME,
       se.END_TIME
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
```

One JobInstance can return rows such as:

| JobExecution | StepExecution | Step Status |
| --- | --- | --- |
| E1 (FAILED) | prepareSnapshot | COMPLETED |
| E1 (FAILED) | importPayments | FAILED |
| E2 (COMPLETED) | importPayments | COMPLETED |
| E2 (COMPLETED) | publishSummary | COMPLETED |

Never sum `READ_COUNT`/`WRITE_COUNT` across **every execution** and assume that equals unique business items: items can be re-read/reprocessed during retries or restarts, while writers use UPSERTs or out-of-transaction side effects.

### 10.2. SQL Inspecting Step Checkpoint Contexts

```sql
SELECT se.JOB_EXECUTION_ID,
       se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS,
       sec.SHORT_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT sec
  ON sec.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_EXECUTION_ID;
```

`SHORT_CONTEXT` is a storage representation that may be truncated or formatted differently depending on serializer/schema. Never update/delete context rows via SQL to "reset a checkpoint" without a validated runbook and data verification.

### 10.3. Using `JobExplorer` Instead of Direct Schema Reads When Appropriate

`JobExplorer` provides a read-only API to query job history:

```java
JobInstance instance = jobExplorer.getJobInstance(jobInstanceId);
if (instance == null) {
    throw new IllegalArgumentException("Unknown JobInstance");
}

List<JobExecution> attempts = jobExplorer.getJobExecutions(instance);
for (JobExecution attempt : attempts) {
    System.out.printf("jobExec=%d status=%s%n",
            attempt.getId(), attempt.getStatus());

    for (StepExecution step : attempt.getStepExecutions()) {
        System.out.printf("  step=%s id=%d status=%s exit=%s%n",
                step.getStepName(),
                step.getId(),
                step.getStatus(),
                step.getExitStatus().getExitCode());
    }
}
```

The API may return snapshot copies of metadata; never mutate objects from `JobExplorer` to alter running state, and never assume a worker has stopped solely from an old `STARTED` row.

## 11. `STOPPED`, Stale `STARTED`, and `UNKNOWN`: How to Operate?

### Intentional `STOPPED`

An operator can request a job stop via `JobOperator.stop(jobExecutionId)`. This is a **controlled stop request**, not necessarily instantaneous:

1. Execution is marked stopping (e.g., `STOPPING`).
2. Step/worker reaches an appropriate stopping point.
3. Status transitions to `STOPPED` and metadata/checkpoints persist per lifecycle.
4. Once eligible, the JobInstance can be restarted.

A tasklet that ignores interruption or a long-running remote worker can delay stopping. **Never restart while status is still `STOPPING` without confirming execution has actually halted.**

### Stale `STARTED` After a Process Crash

If the manager JVM dies before writing `FAILED`, JobRepository may still show `STARTED`. This **neither confirms** the process is alive **nor confirms** all chunks/remote workers have stopped.

Safe runbook:

1. Verify manager and all old workers via logs, orchestrator, PID/session, and broker in-flight messages.
2. Block duplicate scheduler triggers; prevent two executions with the same run key from running concurrently.
3. Reconcile the business sink and in-flight transactions/messages.
4. Recover metadata via workflows/actions supported by the framework and operational tooling; never run arbitrary SQL UPDATEs.
5. Allow restart only after proving the old execution stopped and verifying replays will not duplicate side effects.

### `UNKNOWN` and `ABANDONED`

`UNKNOWN` signals an unreliable or indeterminate status; automatically treating it as `FAILED` can repeat already-committed effects. Inspect metadata, logs, broker, and business sinks before choosing reprocess/recovery.

`ABANDONED` at the step level is typically used to **skip a step on restart**, such as when a step failed but continuation is handled out of band. This carries major business impact: if that step produces required data, skipping it can leave downstream steps running on incomplete data.

**Never** use `ABANDONED` or `UNKNOWN` to hide data loss, and never edit database metadata directly without a tested procedure.

## 12. What Do Concurrency Models Change?

### 12.1. Multi-Threaded Step

A multi-threaded chunk-oriented step runs multiple chunk threads yet **still belongs to one StepExecution**. Status reports only the overall step outcome, not a separate status per chunk thread.

Chunks can commit out of order. If the reader stores only a linear offset, a `FAILED` StepExecution may have non-contiguous committed chunks. Adding `@StepScope` does not isolate readers per thread. Verify restart behavior or consider partitioning/process-indicators.

### 12.2. Parallel Steps

A job with two parallel flows has two independent StepExecutions. One step `COMPLETED` and another `FAILED` may fail the JobExecution depending on flow transitions. Restarts must preserve completed branches and decide reruns per flow config.

Never use a shared mutable singleton status/counter to track which steps succeeded; read JobRepository metadata for the exact JobInstance and committed business outcomes.

### 12.3. Local Partitioning

Manager `PartitionStep` spawns multiple child worker `StepExecution` instances, typically named like `worker:partition-0`. Each partition has its own status and `ExecutionContext`. On restart:

- Keep step names, partition names, ranges, and snapshots stable.
- `COMPLETED` partitions can be skipped per metadata.
- `FAILED` partitions can rerun with their corresponding context.
- Manager aggregates/coordinates results and owns its own StepExecution status.
- Never change partition naming or grid mappings between attempts while old checkpoints rely on those names.

```mermaid
flowchart TD
    M["Manager PartitionStep E1: FAILED"] --> P0["worker:partition-0 COMPLETED"]
    M --> P1["worker:partition-1 FAILED"]
    M --> P2["worker:partition-2 COMPLETED"]
    M2["Manager PartitionStep E2: restart"] --> Q0["partition-0: reuse completion"]
    M2 --> Q1["partition-1: rerun"]
    M2 --> Q2["partition-2: reuse completion"]
    P1 -. "checkpoint" .-> Q1
```

This is **typical behavior** when naming/metadata align under standard partition restart policies. Do not assume the manager always creates a new execution for every completed worker; splitter/handler logic and actual state decide which partitions get dispatched again.

### 12.4. Remote Partitioning

Workers live in other JVMs and execute child StepExecutions. The manager may time out or end `FAILED` while a worker **is still running**. Before restarting, verify whether old workers are still touching the DB; a `STARTED` status may be stale, yet updating metadata does not automatically kill that worker.

Checkpoints/StepExecutionStatus must be compatible with the shared JobRepository and broker/transport. Guard with idempotency, data range locking, and in-flight draining runbooks.

### 12.5. Remote Chunking

The manager holds the reader and orchestrating StepExecution, sending `ChunkRequest`s to workers over a broker. A worker may commit while its reply never arrives; a `FAILED` manager StepExecution does not mean every chunk failed. On restarting the same JobInstance, some items/chunks may replay.

With remote chunking, **per-business-item idempotency and worker result reconciliation** matter more than inferences from StepExecution status alone. `JobExecutionId` changes across attempts, so never use it as the sole unique key for business side effects.

## 13. When Should a Step Intentionally Rerun?

A `COMPLETED` step may legitimately need to rerun on job restart if it:

- Only reads and validates committed data state without producing new side effects.
- Rebuilds a transient cache not acting as a business source of truth.
- Recomputes validation/checksums after other steps were fixed.
- Cleans up temporary resources via a designed idempotent operation.

By contrast, these steps **should not automatically rerun** without careful design:

- Generating a fresh snapshot from a live source.
- Calling money-transfer APIs, sending emails, or publishing messages without idempotency keys.
- Appending to a shared file without a manifest/versioning.
- Generating new random IDs that alter business identities.
- Overwriting an output table currently used by another JobInstance.

If you need to reprocess after a job **already `COMPLETED`**, create a new JobInstance with intentional identifying parameters/versions and ensure destination outputs are versioned or safely replaced. Never abuse `allowStartIfComplete` to "rerun an entire job."

## 14. Anti-Patterns and Common Mistakes

| Anti-Pattern / Misconception | Consequence | Fix |
| --- | --- | --- |
| "`FAILED` means the DB must be empty" | Ignores earlier committed chunks | Reconcile checkpoints and actual output |
| "Step `COMPLETED` means the whole job finished" | Misses a downstream `FAILED` step | Inspect JobExecution and full flow |
| "If Job is `COMPLETED`, `allowStartIfComplete` will rerun it" | Relaunching same identity is rejected | Create a new JobInstance if reprocessing |
| "An `ABANDONED` step auto-retries like `FAILED`" | Skips critical work or surprises operators | Understand `ABANDONED` policy |
| "`STARTED` in DB means process is alive" | False after crashes, though may still be in-flight | Investigate processes/broker/workers |
| "Just flip `UNKNOWN` to `FAILED`" | Risks replaying already-committed side effects | Controlled recovery and reconciliation |
| "`startLimit=3` equals `retryLimit=3`" | Wrong layer capped; job halts prematurely | Separate step starts from item retries |
| "Old StepExecution flips to `COMPLETED` on restart" | Misreads history and metadata | New StepExecution; old execution stays |
| "`writeCount` equals newly inserted rows" | Wrong under UPSERT, skips, or side effects | Query business sink by run key |
| "`JobExecutionId` is a stable idempotency key" | Restarts assign new IDs, creating duplicates | Immutable business run key |
| "`@StepScope` gives one reader per thread" | Races/broken cursors in multi-threaded steps | Audit state; use partitioning if appropriate |
| "Renaming partitions doesn't affect restarts" | Checkpoints fail to match workers | Keep names/mappings stable |
| "Quickly `UPDATE STATUS` in SQL" | Concurrent writes or metadata corruption | Use verified runbooks/framework tools |

## 15. SQL Reconciling Business Data After Restart

Suppose the input snapshot is keyed by `(snapshot_id, payment_id)` and output has unique key `(run_key, payment_id)`.

### Source Items Missing at Destination

```sql
SELECT s.payment_id
FROM payment_snapshot s
LEFT JOIN processed_payment p
  ON p.payment_id = s.payment_id
 AND p.run_key = :runKey
WHERE s.snapshot_id = :snapshotId
  AND p.payment_id IS NULL
ORDER BY s.payment_id;
```

Once the JobInstance finishes, this query must return 0 rows **if the contract requires one output per valid item**. If business rules filter/skip items, include those exact valid predicates. A `COMPLETED` StepExecution alone does not prove target ID coverage is complete.

### Output Not Belonging to Expected Snapshot

```sql
SELECT p.payment_id
FROM processed_payment p
LEFT JOIN payment_snapshot s
  ON s.payment_id = p.payment_id
 AND s.snapshot_id = :snapshotId
WHERE p.run_key = :runKey
  AND s.payment_id IS NULL;
```

### Aggregation by Run Key

```sql
SELECT run_key,
       COUNT(*) AS committed_rows,
       SUM(net_amount) AS net_total
FROM processed_payment
WHERE run_key = :runKey
GROUP BY run_key;
```

If the system handles multiple currencies, **never sum amounts across different currencies into a single business total**. Add `currency` to the table, group by currency, or convert via a defined snapshot exchange rate. Persisted SQL results—not the sum of `writeCount` across StepExecutions—are the authoritative source for reconciliation.

## 16. Runbook for Restart Failures in Production

1. **Identify the JobInstance:** capture job name and all identifying JobParameters; confirm whether this is a restart or a new versioned reprocess.
2. **Inspect latest JobExecution:** is it `FAILED`/`STOPPED`, `COMPLETED`, or anomalously `STARTED`/`UNKNOWN`? Is another scheduler triggering concurrently?
3. **Inspect all StepExecutions:** which steps are `COMPLETED`, `FAILED`, `ABANDONED`, or unstarted? Check `ExitStatus` and flow transitions.
4. **Read checkpoints:** `StepExecutionContext`, reader/step names, sort keys, snapshot IDs, and committed metadata. Never edit contexts via SQL by guesswork.
5. **Check in-flight work:** in parallel/partitioned/remote setups, locate old workers, broker messages, and unfinished transactions.
6. **Reconcile business data:** SQL by run key, business keys, and version; confirm committed rows and published events.
7. **Fix root cause:** malformed input, schema drift, deadlocks, exhausted pools, message timeouts, or side-effect logic.
8. **Execute valid restart:** use `JobLauncher`/`JobOperator` per framework policy, **preserving identifying JobParameters**; never accidentally create a new run ID.
9. **Verify post-restart:** new JobExecution history, new/skipped StepExecutions, counts, and business coverage; watch for late worker replies.
10. **Log audit & optimize:** catch retry storms, start limits, bottlenecks, and SLA impact; improve tests and dashboards.

### Metrics to Monitor

- JobInstanceId, JobExecutionId, StepExecutionId, `BatchStatus`, and `ExitStatus`.
- Step start count within a JobInstance; `FAILED`/`STOPPED` rate and recovery time.
- `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount`.
- Checkpoint age, `JobRepository` update latency, and serialized `ExecutionContext` size.
- CPU/GC, DB pool, lock waits, thread pool queues, partition skew, and broker in-flight counts.
- Business coverage by `runKey/snapshotId`, duplicate/upsert conflicts, and external side-effect statuses.

## 17. Checklist Before Enabling Automated Restarts

- [ ] JobInstance is identified by stable snapshot/run keys; `JobExecutionId` is never used as a business key.
- [ ] Flow definition is explicit and status/`ExitStatus` behavior is tested across all error branches.
- [ ] Default `COMPLETED` step skipping is distinguished from intentional `allowStartIfComplete(true)`.
- [ ] `startLimit` is sized for **Step** start attempts, not confused with item/broker retries.
- [ ] `FAILED`/`STOPPED` steps restart with accurate contexts and idempotent writers.
- [ ] `ABANDONED` steps are used only with an explicit business skip decision.
- [ ] Anomalous `STARTED/STOPPING/UNKNOWN` JobExecutions are never blindly restarted without investigation.
- [ ] Input snapshots, sort keys, reader names, and partition names remain stable across runs.
- [ ] Context/metadata and business outputs are protected per real transaction boundaries without assuming a global distributed transaction exists.
- [ ] Multi-threaded steps are tested for out-of-order chunk commits.
- [ ] Partitioning is tested with mixed `COMPLETED`/`FAILED` workers and restart mappings.
- [ ] Remote workers enforce drain, timeout, correlation, and idempotency policies.
- [ ] Fault-injection tests cover `FAILED → restart → COMPLETED`, stops, completed-step skipping, and start limits.
- [ ] Reconciliation SQL checks completeness, missing items, and duplicates by business key prior to publishing.
- [ ] Dashboards, alerts, and runbooks cover inconsistent metadata/worker states.

## Self-Check Questions

**1. When restarting a `FAILED` JobInstance, is a `COMPLETED` step's StepExecution mutated or rerun?** Normally no. Historical metadata stays intact; the step is skipped if `allowStartIfComplete=false` and flow reaches that step.

**2. Does `StepExecution FAILED` mean every write in the step rolled back?** No. Earlier chunks may have committed; only the rolled-back transaction loses its uncommitted writes.

**3. Does `allowStartIfComplete(true)` allow rerunning an already-`COMPLETED` JobInstance?** No. It permits an already-`COMPLETED` **step** to re-execute **during a valid job restart**.

**4. Does `startLimit(2)` mean two item retries?** No. It caps how many times the **step starts** within a JobInstance; item/chunk retries use separate settings.

**5. When seeing `STARTED` in the DB after a JVM crash, can you immediately update it to `FAILED`?** You should not. Verify whether manager/workers/broker are still active and what output committed, then follow a safe recovery procedure.

**6. Must a worker partition that `COMPLETED` in the prior run always rerun when the manager restarts?** No. The framework normally uses metadata to skip completed partitions per policy, provided naming/mapping/context remain stable.

**7. Why is idempotency still needed despite `StepExecution.status`?** Because status/checkpoints do not automatically commit atomically with external DB/API/broker side effects; replays can deliver the same business item again.

## References

- [Spring Batch 5.2 — Domain Language](https://docs.spring.io/spring-batch/reference/5.2/domain.html): `JobExecution`, `StepExecution`, statuses, and `ExecutionContext`.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `startLimit`, `allowStartIfComplete`, and step handling on restart.
- [Spring Batch 5.2 — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/5.2/step/controlling-flow.html): `ExitStatus`, flow transitions, end/fail/stop.
- [Spring Batch 5.2 — Running a Job](https://docs.spring.io/spring-batch/reference/5.2/job/running.html): JobLauncher, JobOperator, and restart conditions.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): commit intervals and rollbacks.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threading, partitioning, and remote execution.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest`, `JobLauncherTestUtils`, and restart testing.
- [Spring Batch 5.2 API — StepExecution](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecution.html): statuses, exit statuses, and counters.
- [Spring Batch 5.2 API — BatchStatus](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/BatchStatus.html): status values and lifecycle utilities.

**Key takeaway:** **`StepExecution.status` describes the outcome of a single step execution, not the entire committed business state.** When a JobInstance restarts validly, `COMPLETED` steps are normally skipped, `FAILED`/`STOPPED` steps can rerun under new StepExecutions, and anomalous `ABANDONED`/`UNKNOWN`/`STARTED` states require policy-driven investigation and operational evidence. For truly safe restarts, combine **JobRepository, ExecutionContext checkpoints, transactions, idempotency, and data reconciliation**—especially in parallel or distributed jobs.
