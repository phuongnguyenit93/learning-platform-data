# JobInstance and JobExecution: Identity, Runs, and Restarts in Spring Batch

## Lesson Objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, or distributed processing. Regardless of the architecture, safe operations still begin by distinguishing two foundational concepts from the **Restartability** chapter:

- **`JobInstance`**: a **single logical processing run** of a job definition, identified by **job name and identifying JobParameters**.
- **`JobExecution`**: a **single attempt to execute** that JobInstance; one JobInstance can have multiple JobExecutions across failures, stops, and restarts.

After this lesson, you will be able to:

1. Answer accurately which JobInstance "today's job" is and which JobExecution attempt a restart represents.
2. Choose identifying vs. non-identifying `JobParameters` without accidentally creating new JobInstances or reusing stale results incorrectly.
3. Explain `BatchStatus`, `ExitStatus`, `StepExecution`, `ExecutionContext`, and how `JobRepository` records execution history.
4. Write Spring Batch 5.2.x Java DSL to launch a job, restart after failure, and prevent re-running an already-completed JobInstance.
5. Distinguish **restart**, **rerun/reprocess**, **retry**, and **`RunIdIncrementer`**.
6. Diagnose incidents in local/multi-threaded/partitioned/remote jobs via metadata, business keys, and commit-boundary failure windows.
7. Test identity, restarts, idempotency, and contention when multiple jobs run concurrently.

> **Version:** This article targets Spring Batch **5.2.x**, Spring Framework 6.x, and Java 17+. APIs, JobRepository schemas, or terminology in other versions should be checked against their respective docs. Java/SQL snippets below are illustrative configuration fragments requiring appropriate imports and infrastructure to run in a real application.

## 1. Relationship Model: One JobInstance, Multiple JobExecutions

A `Job` bean is a **job definition**, not an execution record. The same definition can process many dates of data, snapshots, or tenants; each set of identifying parameters corresponds to one **JobInstance**.

```mermaid
flowchart TB
    D["Job definition: settlementJob"] --> I1["JobInstance A<br/>businessDate=2026-11-25<br/>datasetVersion=v1"]
    D --> I2["JobInstance B<br/>businessDate=2026-11-26<br/>datasetVersion=v1"]
    I1 --> E11["JobExecution #101<br/>FAILED"]
    I1 --> E12["JobExecution #102<br/>COMPLETED after restart"]
    I2 --> E21["JobExecution #201<br/>COMPLETED"]
    E11 --> S11["StepExecution import #1"]
    E12 --> S12["StepExecution import #2"]
    E21 --> S21["StepExecution import #3"]
```

Numbers `#101` and `#102` in the diagram are illustrative IDs only. Real IDs are assigned by the repository, not how you should identify a business dataset.

A helpful mental checklist:

| Concept | Question It Answers | Survives Across Restart? |
| --- | --- | --- |
| **`Job`** | Which steps/flow make up the processing definition? | Yes, configured by the application |
| **`JobInstance`** | Which logical run of that Job is this? | **Yes** when restarting with matching identifying parameters |
| **`JobExecution`** | Which execution attempt of the JobInstance is this? | **Each launch/restart creates a distinct record** |
| **`StepExecution`** | How did a step execute inside a JobExecution? | A rerun of the step gets a new StepExecution and metadata |
| **`JobParameters`** | What are the inputs and JobInstance-identifying components? | Attached to each JobExecution |
| **`ExecutionContext`** | What state must readers/steps/jobs remember to resume? | Yes, when properly persisted and restored |
| **`JobRepository`** | Where are identity metadata and history stored? | Must be persistent if restarts are needed |

**Key point:** Do not say "restart an old JobExecution to rerun that same record." The framework creates a **new JobExecution** for **the same JobInstance**, using metadata/checkpoints from the prior execution when appropriate.

## 2. The JobInstance Identity Formula

Logically:

```text
JobInstance identity
    = jobName + identifying JobParameters
```

Where **jobName** is the Spring Batch `Job` name, and **identifying JobParameters** are parameters marked `identifying=true`. Other parameters are still passed into the job but do not participate in forming JobInstance identity.

### Three-Launch Example

```text
Job name = settlementJob

A:
  businessDate = "2026-11-25"   identifying
  datasetVersion = "v1"          identifying
  traceId = "request-a"          non-identifying

B:
  businessDate = "2026-11-25"   identifying
  datasetVersion = "v1"          identifying
  traceId = "request-b"          non-identifying

C:
  businessDate = "2026-11-25"   identifying
  datasetVersion = "v2"          identifying
  traceId = "request-c"          non-identifying
```

- **A and B:** Same JobInstance, because `traceId` is non-identifying. If A is already `COMPLETED`, B cannot be launched as a new JobInstance merely by changing `traceId`.
- **A and C:** Two distinct JobInstances, because the identifying `datasetVersion` changed. They can run at the same time if infrastructure allows, so target tables still need business isolation.
- If A `FAILED`, B **can create a subsequent JobExecution** for the same JobInstance when the job is restartable. However, changing `traceId` must never be used to silently alter business logic on restart.

### Java: Creating Identifying and Non-Identifying Parameters

```java
JobParameters params = new JobParametersBuilder()
        .addString("businessDate", "2026-11-25", true)
        .addString("datasetVersion", "v1", true)
        .addString("runKey", "settlement-2026-11-25-v1", true)
        .addString("traceId", "request-a", false)
        .toJobParameters();
```

`JobParametersBuilder.addString(key, value, identifying)` lets you specify this explicitly. Calling the overload without the boolean typically defaults the parameter to **identifying**.

Do not mark every parameter non-identifying just to "create fewer JobInstances": when values that genuinely determine the dataset or processing logic change, an old checkpoint could be applied to different inputs.

### Which Parameters Should Be Identifying?

| Parameter | Initial Recommendation | Explanation |
| --- | --- | --- |
| `businessDate` / accounting period | Identifying | Defines the data scope |
| `tenantId` / processing entity | Identifying if each tenant is a logical job | Prevents two tenants from accidentally sharing a JobInstance |
| `snapshotId` / datasetVersion | Identifying | Pins a fixed dataset across restarts |
| `pipelineVersion` changing output contract | Consider identifying or versioned reprocess | Avoid applying old checkpoints to incompatible logic |
| `runKey` as stable business data key | Usually identifying | Links inputs/outputs across all restart attempts |
| `traceId` / request correlation | Non-identifying | Observability only |
| `operator` / requester name | Non-identifying if it does not affect logic | Do not split JobInstances just because a different operator triggered it |
| `debug` | Use caution | If it alters business behavior/skip policies, never change arbitrarily on restart |
| `run.id` from `RunIdIncrementer` | Usually identifying | Intentionally creates a new JobInstance, **not a restart** |

**Rule of thumb:** Identifying parameters answer "is this the same logical unit of business work and dataset?" Non-identifying parameters should only be operational metadata safe to vary across executions.

## 3. Distinguishing JobInstance, JobExecution, and StepExecution by Example

Suppose `settlementJob` has two sequential steps:

```text
settlementJob (Job definition)
    |
    +-- importPayments (chunk step)
    |
    +-- publishReport (tasklet step)
```

First run:

1. `JobExecution #41` is created for JobInstance `(settlementJob, 2026-11-25, v1)`.
2. `importPayments` processes 4/6 payments then fails: step `FAILED` and JobExecution `FAILED`.
3. Committed chunks remain in the DB; checkpoints are persisted per StepExecution/ItemStream.

Restart run:

1. Spring Batch creates **`JobExecution #42`**, still under **the old JobInstance**.
2. Step `importPayments` gets a new StepExecution and resumes from its checkpoint if the reader/step supports it.
3. Once import finishes, `publishReport` runs per the flow.
4. If JobExecution #42 ends `COMPLETED`, that JobInstance is done.

Another scenario: import was `COMPLETED` while `publishReport` `FAILED`. On restart, Spring Batch **typically skips the already-completed import step** and reruns the incomplete portion, unless `allowStartIfComplete(true)` or special flow/policy configuration changes that behavior.

```mermaid
flowchart TD
    I["JobInstance: settlementJob / 2026-11-25 / v1"] --> E1["JobExecution #41 FAILED"]
    I --> E2["JobExecution #42 COMPLETED"]
    E1 --> A1["importPayments FAILED"]
    E2 --> A2["importPayments COMPLETED (restart)"]
    E2 --> B2["publishReport COMPLETED"]
    A1 -. "persisted checkpoint" .-> A2
```

**Each `StepExecution` is not a new JobInstance**. In local partitioning, a manager `PartitionStep` also creates multiple child worker StepExecutions, all still belonging to the job's single logical JobInstance.

## 4. What Does JobRepository Store?

`JobRepository` is the central store for state and restarts. In standard relational database setups, key metadata tables include:

| Table | Primary Contents |
| --- | --- |
| `BATCH_JOB_INSTANCE` | `JOB_INSTANCE_ID`, `JOB_NAME`, and `JOB_KEY` representing identifying parameters |
| `BATCH_JOB_EXECUTION` | Each execution attempt: `JOB_EXECUTION_ID`, `JOB_INSTANCE_ID`, status, timestamps, exit code |
| `BATCH_JOB_EXECUTION_PARAMS` | JobParameters of each JobExecution, type/value, and `IDENTIFYING` flag |
| `BATCH_JOB_EXECUTION_CONTEXT` | Job-scoped ExecutionContext |
| `BATCH_STEP_EXECUTION` | StepExecution, status, read/write/skip/commit/rollback counts |
| `BATCH_STEP_EXECUTION_CONTEXT` | Checkpoint state per StepExecution |

`JOB_KEY` is a framework-generated hash from identifying parameters, **not a custom business key**. Never compute or update `JOB_KEY` via SQL to "fix" a JobInstance.

### SQL: Inspecting Execution History of an Instance

```sql
SELECT ji.JOB_INSTANCE_ID,
       ji.JOB_NAME,
       je.JOB_EXECUTION_ID,
       je.STATUS,
       je.EXIT_CODE,
       je.CREATE_TIME,
       je.START_TIME,
       je.END_TIME
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.JOB_EXECUTION_ID;
```

In our earlier example, this query returns two rows corresponding to `JobExecution #41 FAILED` and `#42 COMPLETED` for the same JobInstance.

### SQL: Inspecting Identifying Parameters of an Execution

```sql
SELECT p.PARAMETER_NAME,
       p.PARAMETER_TYPE,
       p.PARAMETER_VALUE,
       p.IDENTIFYING
FROM BATCH_JOB_EXECUTION_PARAMS p
WHERE p.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY p.PARAMETER_NAME;
```

These column names match the standard Spring Batch 5.x schema. For other versions, custom migrations/schemas, or specific DB vendors, check the actual schema. Never manually edit these rows once a job has been created.

### SQL: Inspecting Steps and Committed Work

```sql
SELECT se.JOB_EXECUTION_ID,
       se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS,
       se.READ_COUNT,
       se.WRITE_COUNT,
       se.COMMIT_COUNT,
       se.ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY se.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
```

**Never blindly sum `READ_COUNT`/`WRITE_COUNT` across all StepExecutions** of a JobInstance to infer unique business items: retries/restarts/partitioning can create multiple processing attempts, and writers may upsert or skip. Reconciliation must rely on committed outputs by business key.

## 5. BatchStatus vs. ExitStatus: Are They the Same?

No. The two concepts serve different roles:

- **`BatchStatus`:** Technical execution status of a JobExecution/StepExecution, e.g., `STARTING`, `STARTED`, `STOPPING`, `STOPPED`, `FAILED`, `COMPLETED`, `ABANDONED`, `UNKNOWN`.
- **`ExitStatus`:** Logical/flow outcome of a step/job (exit code and optional description), e.g., `COMPLETED`, `FAILED`, or a custom code like `COMPLETED_WITH_WARNINGS`.

`ExitStatus` can drive flow transitions. Never infer **that a JobInstance is complete** from a custom exit code string alone; always inspect `BatchStatus` and history in JobRepository.

### Statuses Important for Restarts

| BatchStatus | Typical Meaning | When You Want to Resume |
| --- | --- | --- |
| `STARTING` | Metadata created, execution about to start | Monitor progress; do not create a competing execution |
| `STARTED` | Job/step currently running | Do not restart the same JobInstance while running normally |
| `STOPPING` | Stop requested, not yet fully stopped | Wait for stop confirmation |
| `STOPPED` | Stopped in a controlled manner | Can restart if job/policy allows |
| `FAILED` | Execution failed | Can restart after fixing the error, if job is restartable |
| `COMPLETED` | Completed successfully per flow | JobInstance finished; launching same identity is rejected by default |
| `ABANDONED` | Marked abandoned; that execution will not continue | Do not normally auto-restart abandoned steps/instances |
| `UNKNOWN` | Status unclear | Must investigate; never guess it is safe to restart |

If a **process is killed** or loses power, JobExecution in the repository may stay `STARTED` instead of flipping to `FAILED`. Never habitually run `UPDATE BATCH_JOB_EXECUTION SET STATUS='FAILED'`: verify that processes/workers/brokers/DB have truly stopped and use an established recovery procedure for your system.

### Relationship Between Job Status and Step Status

A step can be `COMPLETED` while the job is `FAILED` because another step failed. Conversely, a flow configured with custom error routing or transitions can emit a business-specific `ExitStatus`; do not generalize that any error always leaves the whole job `FAILED`. Read both the flow definition and `BatchStatus`/`ExitStatus`.

## 6. How New Launch, Restart, Reprocess, and Retry Differ

| Action | Creates New JobInstance? | Creates New JobExecution? | Data Processed |
| --- | --- | --- | --- |
| First launch with unseen identity | Yes | Yes | Starts a new unit of work |
| Restart after eligible FAILED/STOPPED JobExecution | **No** | **Yes** | Resumes the same unit of work via metadata/checkpoints |
| Relaunch same identity when instance is COMPLETED | No | Normally rejected | Not treated as a new run |
| Supply different identifying params to reprocess | **Yes** | Yes | Another logical processing run; must protect outputs |
| Item/chunk retry inside a JobExecution | No | No | Retries operation within the same execution |
| Broker redelivery in remote chunking | Not automatically | Not automatically | Message/item may reach worker multiple times |
| `RunIdIncrementer` generates next run.id | **Yes** when identifying run.id changes | Yes | A new JobInstance, not a restart |

### Why `RunIdIncrementer` Is Not a "Restart Button"

`RunIdIncrementer` generates an incrementing `run.id` parameter for the **next** run. When `run.id` is identifying (the common default), every new value changes JobInstance identity. This is useful when a new scheduled run needs to reprocess or mark a new cycle, **not for recovering checkpoints of a FAILED JobInstance**.

```java
@Bean
Job scheduledImportJob(JobRepository repository, Step importStep) {
    return new JobBuilder("scheduledImportJob", repository)
            .incrementer(new RunIdIncrementer())
            .start(importStep)
            .build();
}
```

If day D's job fails and you supply `run.id=42` instead of `run.id=41`, the framework treats it as a different JobInstance when both are identifying. Snapshots, output business keys, and side effects may be reprocessed from scratch; that is a **reprocess**, not a restart.

## 7. Java DSL: A Restartable Job and Step

Spring Batch 5.2.x example: read `payment_snapshot` for a `snapshotId`, compute amounts, and write `processed_payment`. The run key stays constant across JobExecutions of the same JobInstance.

### 7.1. Data Model and Unique Key

```java
public record Payment(long id, BigDecimal amount) {}

public record ProcessedPayment(
        String runKey,
        long paymentId,
        BigDecimal netAmount) {}
```

PostgreSQL schema example:

```sql
CREATE TABLE payment_snapshot (
    snapshot_id VARCHAR(100) NOT NULL,
    payment_id  BIGINT NOT NULL,
    amount      NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (snapshot_id, payment_id)
);

CREATE TABLE processed_payment (
    run_key     VARCHAR(100) NOT NULL,
    payment_id  BIGINT NOT NULL,
    net_amount  NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (run_key, payment_id)
);
```

`payment_snapshot` must genuinely be frozen for that snapshot before the job runs; if the source is updated after failure, the same checkpoint can read different data.

### 7.2. Reader Using an Identifying JobParameter

```java
@Bean("paymentReader")
@StepScope
JdbcPagingItemReader<Payment> paymentReader(
        DataSource dataSource,
        @Value("#{jobParameters['snapshotId']}") String snapshotId) {

    return new JdbcPagingItemReaderBuilder<Payment>()
            .name("paymentReader")
            .dataSource(dataSource)
            .selectClause("SELECT payment_id, amount")
            .fromClause("FROM payment_snapshot")
            .whereClause("WHERE snapshot_id = :snapshotId")
            .parameterValues(Map.of("snapshotId", snapshotId))
            .sortKeys(Map.of("payment_id", Order.ASCENDING))
            .pageSize(200)
            .rowMapper((rs, n) -> new Payment(
                    rs.getLong("payment_id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
```

`@StepScope` binds parameters at step execution time; `name` and `saveState(true)` enable the reader to save checkpoints in `StepExecutionContext`. `payment_id` must be a unique sort key within the snapshot and properly indexed.

### 7.3. Stateless Processor and Idempotent Writer

```java
@Bean("paymentProcessor")
@StepScope
ItemProcessor<Payment, ProcessedPayment> paymentProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    BigDecimal factor = new BigDecimal("0.98"); // Illustrative only.
    return input -> new ProcessedPayment(
            runKey,
            input.id(),
            input.amount().multiply(factor)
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
                VALUES
                    (:runKey, :paymentId, :netAmount)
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

The unique key prevents retries/restarts from creating duplicate rows. Still, an upsert can **overwrite values** if the same payment ID carries a changed amount; ensure immutable snapshots and clear versioning policies. For API calls or messages outside transactions, an idempotent DB writer does not automatically guard those side effects.

### 7.4. Step and Job

```java
@Bean("importPaymentsStep")
Step importPaymentsStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("paymentReader")
        ItemStreamReader<Payment> reader,
        @Qualifier("paymentProcessor")
        ItemProcessor<Payment, ProcessedPayment> processor,
        @Qualifier("paymentWriter")
        ItemWriter<ProcessedPayment> writer) {

    return new StepBuilder("importPayments", repository)
            .<Payment, ProcessedPayment>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean("settlementJob")
Job settlementJob(
        JobRepository repository,
        @Qualifier("importPaymentsStep") Step importStep) {

    return new JobBuilder("settlementJob", repository)
            .start(importStep)
            .build();
}
```

No `TaskExecutor` is needed for this baseline: it is a sequential chunk-oriented step to prove restart semantics before introducing concurrency. The `Step` bean is not `@StepScope`; that scope belongs on readers/processors needing late binding.

### 7.5. Launching a Specific JobInstance

```java
@Service
public class SettlementLauncher {
    private final JobLauncher jobLauncher;
    private final Job settlementJob;

    public SettlementLauncher(
            JobLauncher jobLauncher,
            @Qualifier("settlementJob") Job settlementJob) {
        this.jobLauncher = jobLauncher;
        this.settlementJob = settlementJob;
    }

    public JobExecution launch(
            String businessDate,
            String snapshotId,
            String runKey,
            String traceId) throws Exception {

        JobParameters params = new JobParametersBuilder()
                .addString("businessDate", businessDate, true)
                .addString("snapshotId", snapshotId, true)
                .addString("runKey", runKey, true)
                .addString("traceId", traceId, false)
                .toJobParameters();

        return jobLauncher.run(settlementJob, params);
    }
}
```

`JobLauncher.run(job, params)` launches according to JobRepository state; if synchronous, the call returns after the job finishes, whereas with an asynchronous task executor, it may return while the execution is still running. **Never assume the returned status is always COMPLETED.**

Typical outcomes:

- Identity does not exist yet: creates the JobInstance and its first JobExecution.
- Identity exists with a `FAILED` execution and restartable job: creates the next JobExecution for the same instance.
- Identity already `COMPLETED`: throws `JobInstanceAlreadyCompleteException`.
- Another execution of the same instance is currently running: `JobExecutionAlreadyRunningException` or repository/lifecycle error.
- Missing or invalid parameters: `JobParametersInvalidException` if the job defines a validator.
- Job is non-restartable: `JobRestartException` when attempting a restart.

Exact exceptions depend on timing and the JobRepository implementation; in error handling, check actual exception types rather than matching message strings.

## 8. Using `JobOperator` to Restart the Right Execution

`JobOperator` provides operational actions: start, restart, stop, and metadata queries (depending on API/version). In Spring Batch 5.2.x, you can request a restart from the **failed JobExecution's ID**:

```java
@Service
public class SettlementOperations {
    private final JobOperator jobOperator;

    public SettlementOperations(JobOperator jobOperator) {
        this.jobOperator = jobOperator;
    }

    public Long restartFailedExecution(long failedJobExecutionId)
            throws Exception {
        return jobOperator.restart(failedJobExecutionId);
    }
}
```

`restart(long executionId)` creates **a new JobExecution** for the specified execution's JobInstance if eligible; the input ID is `JobExecutionId`, **not JobInstanceId**.

**Never pass a different `run.id` to "restart"**. If you need to reprocess an already-completed date, design a new versioned JobInstance and output strategy rather than forcing the framework to bypass protections.

### Scenario: Process Killed While Status Is Still `STARTED`

If the manager/JVM is killed, metadata may stay in `STARTED` status in the DB even with no live process. Especially with remote workers, old workers might still be writing. Follow a runbook:

1. Verify manager/worker processes and broker in-flight messages have stopped/drained.
2. Query JobExecution, StepExecution, ExitStatus metadata, and logs.
3. Reconcile the business sink by `runKey`.
4. Follow the organization-approved recovery workflow supported by your infrastructure/framework.
5. Only then restart or reprocess with the proper identity.

Never arbitrarily flip `STARTED` to `FAILED` via SQL before verifying safety; doing so can allow two executions to mutate the same dataset concurrently.

## 9. JobExecution and StepExecution on Restart: Do All Steps Rerun?

No. Spring Batch uses JobInstance metadata to determine which steps have already completed or need to run.

Suppose a job has three steps:

```text
prepareSnapshot -> processPayments -> publishSummary
```

First run:

| Step | JobExecution #71 Status | Explanation |
| --- | --- | --- |
| `prepareSnapshot` | COMPLETED | Snapshot dataset created and persisted |
| `processPayments` | FAILED | Committed 5 chunks then failed on the next chunk |
| `publishSummary` | Not yet run | Depends on previous step succeeding |

Restart run:

| Step | Expected JobExecution #72 | Explanation |
| --- | --- | --- |
| `prepareSnapshot` | **Skipped by default** if already complete | Does not unexpectedly regenerate input snapshot |
| `processPayments` | **Reruns/resumes** | Reader `ExecutionContext` restores checkpoint |
| `publishSummary` | Runs once processing succeeds | Publishes finalized figures |

You can configure `allowStartIfComplete(true)` if you intentionally want a completed step to rerun on restart. Use sparingly: if a step generates a new snapshot or sends notifications, rerunning it can break consistency.

```java
new StepBuilder("prepareSnapshot", repository)
        .tasklet(prepareSnapshotTasklet, transactionManager)
        .allowStartIfComplete(false)
        .build();
```

For an already-`COMPLETED` job instance, `allowStartIfComplete(true)` **does not turn a relaunch with the same identifying params into a new run**; it only governs step handling during a **valid restart**.

### ExecutionContext and Checkpoints

`StepExecutionContext` stores per-step reader/writer state and is typically persisted at commit points. `JobExecutionContext` holds job-level state and inter-step handoffs, typically persisted at step boundaries.

`ItemStream.open(context)` can read state from a previous StepExecution; `ItemStream.update(context)` writes progress before commit. When a chunk rolls back, persisted checkpoints must not be treated as having advanced simply because in-memory reader variables moved.

Specifically:

- **`readCount` is not the count of new destination rows.**
- **`writeCount` does not prove exactly-once business side effects.**
- **`ExecutionContext` is not a distributed transaction.**
- **`JobExecutionId` changes across restarts**, so it must not serve as the sole idempotency key.

## 10. Test Scenario: `FAILED` → Restart → `COMPLETED`

To prove identity and restarts, use Spring Batch Test/JUnit 5 with a JobRepository on a test database that persists across **two launches**.

### 10.1. Sample Fixture

`payment_snapshot` contains 6 IDs: `10, 20, 30, 40, 50, 60`, all with `snapshotId="test-v1"`. Use `chunk(2)`. Wrap the writer in a **fail-once** decorator before delegating the chunk containing ID 30.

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

        boolean hasPayment30 = items.getItems().stream()
                .anyMatch(item -> item.paymentId() == 30L);

        if (hasPayment30 && failOnce.compareAndSet(true, false)) {
            throw new IllegalStateException("Injected failure");
        }

        delegate.write(items);
    }
}
```

This is a **fixture to wire into the writer bean in a test profile**; merely defining the class does not make Spring use it. `AtomicBoolean` keeps the same instance across both launches in one test. Never include a fault-injecting decorator in production.

### 10.2. Assertions on JobInstance and JobExecution

```java
@Test
void failedRunRestartsSameJobInstance() throws Exception {
    JobParameters params = new JobParametersBuilder()
            .addString("businessDate", "2026-11-25", true)
            .addString("snapshotId", "test-v1", true)
            .addString("runKey", "test-run-1", true)
            .toJobParameters();

    JobExecution first = jobLauncherTestUtils.launchJob(params);

    assertEquals(BatchStatus.FAILED, first.getStatus());
    assertEquals(2L, jdbcTemplate.queryForObject(
            "SELECT COUNT(*) FROM processed_payment WHERE run_key = ?",
            Long.class, "test-run-1"));

    JobExecution second = jobLauncherTestUtils.launchJob(params);

    assertEquals(BatchStatus.COMPLETED, second.getStatus());
    assertNotEquals(first.getId(), second.getId());
    assertEquals(first.getJobInstance().getInstanceId(),
                 second.getJobInstance().getInstanceId());

    assertEquals(6L, jdbcTemplate.queryForObject(
            "SELECT COUNT(*) FROM processed_payment WHERE run_key = ?",
            Long.class, "test-run-1"));
}
```

This test is an **illustrative skeleton** to place inside a `@SpringBatchTest`/`@SpringBootTest` class with `JobLauncherTestUtils`, `JdbcTemplate`, a test database/schema, and the wired decorator. Expected counts depend strictly on the fault injector throwing **before writing the second chunk**, transactions sharing the same DataSource, and valid checkpoints.

**Stronger verification:** Query both `BATCH_JOB_EXECUTION` rows sharing the same `JOB_INSTANCE_ID` with distinct `JOB_EXECUTION_ID` values. This proves restart behavior rather than looking only at JobStatus.

### 10.3. Once `COMPLETED`, Do Not Relaunch Same Identity as a New Run

```java
@Test
void completedInstanceIsNotStartedAgain() throws Exception {
    JobParameters params = new JobParametersBuilder()
            .addString("businessDate", "2026-11-25", true)
            .addString("snapshotId", "test-v1", true)
            .addString("runKey", "completed-test", true)
            .toJobParameters();

    JobExecution first = jobLauncherTestUtils.launchJob(params);
    assertEquals(BatchStatus.COMPLETED, first.getStatus());

    JobParameters changedTrace = new JobParametersBuilder()
            .addString("businessDate", "2026-11-25", true)
            .addString("snapshotId", "test-v1", true)
            .addString("runKey", "completed-test", true)
            .addString("traceId", "another-request", false)
            .toJobParameters();

    assertThrows(
            JobInstanceAlreadyCompleteException.class,
            () -> jobLauncherTestUtils.launchJob(changedTrace));
}
```

By changing only the non-identifying `traceId`, the job still resolves to the same completed JobInstance. Changing identifying `runKey` or `snapshotId` would create another JobInstance and fail to test what is intended.

### 10.4. Additional Cases to Test

| Test | What It Proves |
| --- | --- |
| Two JobExecutions with same identifying params and `FAILED` → `COMPLETED` | Restarting the same JobInstance |
| Non-identifying `traceId` changes without changing identity | Separating identifying vs. operational parameters |
| Identifying `snapshotId` changes | Creates a new JobInstance without reusing old checkpoints |
| JobInstance already `COMPLETED` | Launching same identity is rejected |
| Same identity already has a `STARTED` execution | Repository blocks illegal overlapping run |
| Step A `COMPLETED`, step B `FAILED` | Restart skips step A by default |
| `allowStartIfComplete(true)` | Completed step can rerun within a valid restart |
| `restartable(false)` | Job forbids restart despite `FAILED` execution |
| Writer fails before/after DB commit | Context and business outputs can diverge; requires idempotency |
| JVM kill leaving `STARTED` status | Requires inspection/recovery procedure, not unconditional relaunch |

### 10.5. Clean Test Metadata, Never Production

`JobRepositoryTestUtils.removeJobExecutions()` helps isolate tests, yet **must only be used against test databases**. When writing a restart test, never wipe the repository **between the `FAILED` run and the second launch**; doing so deletes the very history you need to verify.

## 11. Idempotency Must Anchor on Business Run, Not Execution Attempt

Suppose a JobInstance runs for 2026-11-25 with two JobExecutions:

```text
JobInstance 900
  businessDate=2026-11-25
  snapshotId=snapshot-v1
  runKey=settlement-2026-11-25-v1

JobExecution 901: FAILED
JobExecution 902: COMPLETED
```

If the writer uses unique key `(jobExecutionId, paymentId)`, every restart gets a **new `jobExecutionId`** and can insert a duplicate payment row. Use a business key invariant across restarts, such as `(runKey, paymentId)` or `(tenantId, snapshotId, paymentId, operationVersion)` matching business semantics.

### Why Distinguish Job Keys from Destination Keys?

- `JOB_INSTANCE_ID` is managed by JobRepository and may not exist or remain portable if moving repositories across environments or running independent reprocesses.
- `runKey` is business-defined to identify one logical processing run and is persisted in output.
- `paymentId` distinguishes items within the run; add `operation`/`version` when an item can be processed multiple times under distinct rules.
- `JobExecutionId` should only audit/trace **individual attempts**, never act as the sole deduplication key.

A system may use `JobInstanceId` for internal correlation within the same repository, yet should avoid turning it into the sole business key for external side effects without a strict integration contract.

### Commit-Boundary Failure Windows

If the business DB commits before JobRepository persists the checkpoint, a restart may re-read items. Conversely, if metadata advances while an out-of-transaction side effect fails, the job may miss that side effect. A single process does not guarantee atomic transactions across multiple resources.

| Case | Risk | Strategy |
| --- | --- | --- |
| DB write in same transaction as checkpoint/metadata | Better consistency | Verify transaction manager configuration |
| DB write in a different transaction manager | Two commits can diverge | Idempotency and reconciliation |
| Calling an external API inside processor | Retries may invoke it multiple times | Idempotency keys/outbox |
| Publishing messages via broker | Redeliveries and lost replies | Inbox/outbox, correlation, bounded retries |
| Writer appending to files | Replays can duplicate lines | Per-run/partition files, temp + atomic publish, or manifests |

**A `COMPLETED` JobExecution does not prove "exactly-once" for all side effects**. Business reconciliation must still rely on committed outputs and business constraints.

## 12. JobInstance in Scaled Architectures

### 12.1. Multi-Threaded Step

Chunks run via a `TaskExecutor` inside **one single StepExecution** of one JobExecution. On restart, the JobInstance stays the same and the JobExecution is new, but readers/writers must be genuinely thread-safe and checkpoints must handle out-of-order chunk commits. A linear cursor alone cannot accurately describe non-contiguous committed chunks.

Never cite `@StepScope` as proof of "one reader per thread": the scope binds to **StepExecution**, not individual chunk threads.

### 12.2. Parallel Steps

Two independent flows inside one JobExecution have two separate StepExecutions, yet share one JobInstance and may share singleton application beans or `JobExecutionContext`. If one flow succeeds and the other fails, restarts rely on step/flow metadata. Never use a mutable counter inside a singleton to "merge" outputs across parallel flows.

To aggregate results, place an aggregation step after a barrier/join reading committed data from staging by `runKey`.

### 12.3. Local Partitioning

The manager `PartitionStep` spawns multiple child worker `StepExecution` instances. All belong to the current JobExecution and logical JobInstance. On restart:

- Keep worker step names, partition names, and bounds stable.
- Already-`COMPLETED` workers can be skipped by the framework per metadata.
- `FAILED` workers must resume their corresponding `StepExecutionContext`.
- Never change `gridSize`/partitioner logic in ways that remap old partitions to different data without a plan.

**There is no separate JobInstance per partition**. If each worker runs an independent job with its own parameters, that is a different architecture requiring separate orchestration.

### 12.4. Remote Partitioning

Remote workers execute partition StepExecutions in other JVMs using consistent JobRepository metadata. A manager timeout **does not mean old workers have stopped**. Before restarting the JobInstance, check in-flight workers, transactional sinks, and idempotency to avoid two executions writing to the same data slice concurrently.

### 12.5. Remote Chunking

The manager owns the reader and JobExecution/StepExecution, sending chunks to workers over a broker. A worker may commit business data while its reply to the manager is lost. Restarting **the same JobInstance** can replay some items/chunks; per-item idempotency and reconciliation are mandatory for remote side effects.

In this model, `JobExecutionId` can change when the manager restarts, so never use it as the sole business deduplication key on workers.

## 13. Concurrent JobInstances: Avoiding Data Collisions

`JobRepository` manages JobInstance identity and status; it does not automatically isolate all business data. Two JobInstances with different identifying parameters **can run concurrently** and still write to the same table, account, or file.

For example:

- Instance A: `businessDate=2026-11-25, datasetVersion=v1`.
- Instance B: `businessDate=2026-11-25, datasetVersion=v2`.

If both write to a `settlement_summary` table keyed only by `businessDate`, one instance can overwrite the other's summary. You need versioning/routing policies, unique keys per `runKey`, or business locks determining which version may publish.

### Concurrency Decision Matrix

| Situation | Risk | Mitigation |
| --- | --- | --- |
| Two JobInstances for different dates, date-keyed outputs | Usually minimal overlap | Still audit shared resources and transactions |
| Two JobInstances for same date, different snapshot versions | Overwriting results, publishing wrong version | Stage by `runKey`/version; publish with CAS/locks |
| Two launches with same identifying params while one is running | Lifecycle conflict | Rely on JobRepository rejection; sensible scheduler retries |
| Broker redelivers items from an old execution | Duplicate side effects | Per-business-key idempotency |
| Two processes sharing job name with different code versions | Incompatible metadata/checkpoints | Versioning/migrations and deployment coordination |
| Multiple schedulers triggering the same logical unit simultaneously | Launch race | Protect with JobRepository + proper scheduler locks |

**Never** mistake "JobRepository blocks two concurrent JobExecutions of the same JobInstance" for a guarantee that data cannot be processed concurrently by **two different JobInstances**.

## 14. Incident Handling Runbook

When alerted that a job failed or cannot restart:

1. **Identify the JobInstance:** gather `jobName`, all identifying params, and `JOB_INSTANCE_ID`. Avoid asking only "which job ran today?" without snapshot/version.
2. **Inspect execution history:** query `BATCH_JOB_EXECUTION` to see whether the last run was `COMPLETED`, `FAILED`, `STOPPED`, or anomalously `STARTED`.
3. **Inspect steps/partitions:** query `BATCH_STEP_EXECUTION` for the JobInstance to see which steps committed, where failures occurred, and what work remains.
4. **Evaluate context:** inspect reader checkpoints, step names, snapshots, sort keys, and code versions. Never edit metadata SQL haphazardly.
5. **Check in-flight work:** in remote/parallel setups, confirm no old workers/processes are still mutating the same business keys.
6. **Inspect business sink:** reconcile source and output by `runKey`; never treat `writeCount` as confirmed inserted rows.
7. **Pick the action:** restart the same JobInstance if eligible; if already `COMPLETED` yet data fixes are needed, create an intentional versioned reprocess.
8. **Verify post-execution:** statuses, row coverage, checksums/business totals, duplicates/skips, and downstream publishing.
9. **Record audit trail:** who restarted, from which `JobExecutionId`, why, using which snapshot, and reconciliation results.

### Dataset Reconciliation SQL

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

Once the job is `COMPLETED`, this query must return **0 rows** if the business contract expects one output per source item. If the processor legitimately filters/skips items, include the exact predicates in the query; for multiple tenants or operation versions, expand the join keys.

### Metadata Retention

Never blindly delete `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, or execution contexts of a `FAILED` job if you still want **Spring Batch restarts**. Retention cleanup must distinguish long-completed jobs from jobs that may still need restarting, while preserving proper audit and reconciliation evidence.

## 15. Performance and Observability

In large data workloads, JobRepository writes substantial metadata; overly small chunks or over-frequent commits can introduce noticeable overhead.

Monitor:

- Count of new **JobInstances** per period/snapshot/tenant.
- Count of **JobExecutions** per instance; instances with repeated `FAILED`/restarts signal trouble needing investigation.
- `BatchStatus`/`ExitStatus` and post-failure time-to-recovery.
- `StepExecution` read/write/skip/filter, commit/rollback, duration, and partition skew.
- Metadata DB query/commit latency, active/pending pool usage, lock waits, and context payload size.
- Business coverage, duplicate/upsert conflict counts, and replayed item counts.
- Active workers, queue/broker lag, and timeouts in multi-threaded/remote models.

### Two Metrics with Distinct Meanings

```text
new_job_instances_per_day
    = number of new logical units of work

executions_per_job_instance
    = number of attempts needed to run one unit of work
```

If executions-per-instance rises, jobs may be failing often, operations may be over-retrying, or launches may be colliding. Never blindly enlarge threads/pools before diagnosing DB errors, checkpoints, business data, listeners, and infrastructure.

When benchmarking, measure throughput and SLAs across **fully completed JobInstances**, not just launched JobExecutions or started worker chunks.

## 16. Common Misconceptions

| Statement | Verdict |
| --- | --- |
| "`JobInstance` is a single JVM startup." | **False.** One JobInstance can span multiple JVMs and JobExecutions across restarts. |
| "`JobExecutionId` stays the same after restart." | **False.** Every execution attempt gets a new ID. |
| "Changing non-identifying `traceId` creates a new JobInstance." | **False.** That parameter does not participate in identity. |
| "`RunIdIncrementer` is used to restore checkpoints." | **False.** It usually creates a new identifying `run.id`, meaning a new instance. |
| "A `COMPLETED` instance can be relaunched with the exact same identity." | **False under default semantics.** The framework rejects it. |
| "A `StepExecution` can represent a worker partition." | **True.** Yet it still belongs to the job's JobExecution/JobInstance, not its own JobInstance. |
| "If JobExecution `FAILED`, all transactions rolled back." | **False.** Committed chunks/partitions may still persist. |
| "`JobRepository` prevents all duplicate side effects." | **False.** Unique constraints/idempotency are required at the business sink. |
| "JobExecution `STARTED` after a process crash means the job is still running." | **Insufficient to conclude.** Inspect actual processes and metadata. |
| "`allowStartIfComplete(true)` lets you launch an already-`COMPLETED` JobInstance." | **False.** It only governs step behavior during a valid restart. |
| "Two JobInstances with different versions are always safe concurrently." | **False.** They might write to the same business keys/files. |

## 17. Pre-Production Checklist

- [ ] Job name is stable and JobParameters clearly separate identifying vs. non-identifying per business rules.
- [ ] Values determining inputs—tenant, snapshot, business date, or version—are accurately marked identifying.
- [ ] Never use `JobExecutionId` or message IDs as the sole idempotency key across restarts.
- [ ] Readers use stable snapshots, unique sort keys, stable stream names, and restart-ready checkpoints.
- [ ] Writers have proper transactions/unique keys/upserts/outboxes; business `runKey` stays constant across attempts.
- [ ] Tested same identity: `FAILED` → new JobExecution → `COMPLETED` within **the same JobInstance**.
- [ ] Tested that a `COMPLETED` instance rejects relaunch and non-identifying params do not create new instances.
- [ ] `COMPLETED` steps are skipped by default on restart unless `allowStartIfComplete` is intentionally configured.
- [ ] Runbook exists for processes dying with `STARTED/UNKNOWN` status and in-flight remote workers.
- [ ] `RunIdIncrementer` is not abused to work around restart errors.
- [ ] Any concurrent JobInstances isolate business outputs, snapshots/versions, and publishing.
- [ ] SQL/metrics inspect all JobExecutions of a JobInstance and business outcomes by `runKey`.
- [ ] Metadata retention protects JobInstances that may still require restarts.
- [ ] Benchmarks measure end-to-end duration, recovery, and resource contention—not just thread or launch counts.

## Self-Check Questions

**1. Two launches have the same job name, businessDate, and snapshotId (both identifying) but different traceId values. How many JobInstances is that?** One JobInstance. If the first failed, the second can be a restart JobExecution; if the first completed, the second is rejected under default semantics.

**2. After a restart, is `JobExecutionId` reused?** No. Spring Batch creates a new JobExecution; StepExecutions for rerun steps are also new.

**3. Why shouldn't `jobExecutionId` be the writer's unique key?** Because the ID changes on restart; the same payment could be written again under a different execution ID.

**4. Do `RunIdIncrementer` and `JobOperator.restart` serve the same goal?** No. `RunIdIncrementer` targets a new instance; `restart` targets an eligible incomplete existing JobInstance.

**5. If a JobExecution `FAILED` after 9/10 chunks committed, are business tables empty?** Not necessarily. Committed chunks persist; restarts must account for checkpoints and idempotency.

**6. With partitioning, is each worker a separate JobInstance?** No. Each partition can be a child StepExecution; all belong to the logical job orchestrated by the manager.

## References

- [Spring Batch 5.2 — The Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html): definitions of `JobInstance`, `JobExecution`, `StepExecution`, `JobParameters`, and `ExecutionContext`.
- [Spring Batch 5.2 — Configuring and Running a Job](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html): JobBuilder, restartability, and job configuration.
- [Spring Batch 5.2 — Running a Job](https://docs.spring.io/spring-batch/reference/5.2/job/running.html): JobLauncher, JobOperator, JobParameters, and launch lifecycles.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `allowStartIfComplete`, `startLimit`, and reader checkpoints.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest` and `JobLauncherTestUtils`.
- [Spring Batch 5.2 API — JobInstance](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/JobInstance.html): instance identity.
- [Spring Batch 5.2 API — JobExecution](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/JobExecution.html): execution attempts, status, and metadata.
- [Spring Batch 5.2 API — JobParametersBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/JobParametersBuilder.html): marking identifying params.
- [Spring Batch 5.2 API — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): operations such as restart and stop.

**Key takeaway:** **`JobInstance` defines *which logical unit of work*; `JobExecution` defines *which execution attempt*.** Restarting after a failure creates a **new JobExecution of the same JobInstance**, so identifying JobParameters, snapshots, and business `runKey` must stay stable. Changing `run.id` to relaunch creates a new instance rather than resuming. When scaling workloads across multiple threads, partitions, or distributed workers, always combine **JobRepository + checkpoints + idempotent business sinks + reconciliation** so a JobInstance can complete accurately across multiple attempts.
