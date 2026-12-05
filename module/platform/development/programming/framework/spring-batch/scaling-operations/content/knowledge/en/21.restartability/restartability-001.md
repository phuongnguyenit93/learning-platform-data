# Restarting a Job After Failure

## 1. What Problem Does Restartability Solve?

A batch job importing 5 million transactions can run for several hours. If the database connection drops after 4 million transactions have already been written, starting over from the first record wastes resources and risks creating duplicate data. **Restartability** in Spring Batch is the ability to resume a failed or controlled-stopped execution based on the state persisted in the **JobRepository**.

This is the core topic of the **Restartability** chapter in the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing an architecture based on actual resources. Under heavy loads, recovery time after an incident is just as important as throughput during normal job execution.

It is important to distinguish three operations:

| Operation | Meaning | Impact on State |
|---|---|---|
| **Retry** | Retrying an operation that failed due to a transient error, such as writing a chunk that encountered a deadlock | Usually occurs **within** the same `StepExecution`, according to the fault-tolerance policy |
| **Restart** | Resuming a `JobInstance` whose previous execution failed or was stopped | Creates a **new `JobExecution`** for the same `JobInstance`, leveraging metadata/checkpoints |
| **Run a new instance** | Processing a new batch of data or intentionally redoing the work | Changes identifying `JobParameters` or the job name; old checkpoints are not inherited |

**Restart is not equivalent to "replaying exactly the uncommitted work" in every case.** Spring Batch stores checkpoints and manages transactions, but the ability to resume accurately depends on the reader, writer, source data stability, and side effects outside the transaction.

## 2. Understanding the `JobInstance` – `JobExecution` – `StepExecution` Model

In Spring Batch, the identity of a processing run is defined by:

~~~text
JobInstance = jobName + identifying JobParameters
~~~

For example:

~~~text
jobName           = ordersImportJob
inputFile         = /data/immutable/orders-2026-11-26.csv (identifying)
batchId           = 2026-11-26                         (identifying)
~~~

With the same two identifying parameters and the same job name, Spring Batch looks up **the same `JobInstance`**. A `JobExecution` represents a single attempt to run that instance. Each successful restart attempt gets its own `JobExecution`—for example, the first one `FAILED` and the next one `COMPLETED`. Inside each execution are `StepExecution` instances tracking read, write, and rollback counts, status, and `ExecutionContext`.

~~~mermaid
flowchart TD
    I["JobInstance: ordersImportJob + batchId=2026-11-26"] --> E1["JobExecution #101: FAILED"]
    I --> E2["JobExecution #102: COMPLETED (restart)"]
    E1 --> S11["validateInputStep: COMPLETED"]
    E1 --> S12["importOrdersStep: FAILED after checkpoint"]
    E2 --> S21["validateInputStep: skipped"]
    E2 --> S22["importOrdersStep: resumes from checkpoint"]
    S22 --> D["Reads remaining data and performs idempotent writes"]
~~~

`validateInputStep` in the diagram above has already completed and **is skipped by default** upon restart. `importOrdersStep`, which previously failed, will be executed again under a new `StepExecution` with the appropriate state for recovery.

| Previous Status | Meaning for Restart |
|---|---|
| `FAILED` | Can be restarted if the job allows it and no other blocking conditions apply |
| `STOPPED` | Can be restarted after stopping has completed |
| `COMPLETED` | Cannot restart the **same JobInstance** as a new run; typically throws `JobInstanceAlreadyCompleteException` |
| `STARTING` / `STARTED` / `STOPPING` | Concurrent execution of the same instance is not allowed; must verify that the current execution has actually finished |
| `ABANDONED` / `UNKNOWN` | Requires reviewing metadata and a recovery plan; do not assume the framework can resume safely |

In practice, the system must have a **persistent JobRepository**, storing Spring Batch metadata in a database preserved across deployments and application restarts. Using an in-memory metadata store and restarting the process will lose the basis needed to properly restart the previous execution.

## 3. Conditions for a Job to Restart Safely

### 3.1. Reusing the Exact Identifying `JobParameters`

Suppose a job importing `orders-2026-11-26.csv` fails. If you run it again with `batchId=2026-11-27` or add a new `run.id` as an identifying parameter, Spring Batch treats it as **a different instance**. The system starts over from the beginning without using the previous run's checkpoint.

If you use `RunIdIncrementer` with `startNextInstance`, that behavior is meant for creating **a new run**, not for restarting a failed run. You must retain the failed `JobExecution.id`, or pass the exact same identifying parameters again when launching via `JobLauncher`.

Some parameters, such as the timestamp when an operator triggers the command, can be marked as *non-identifying*, yet they should not be changed arbitrarily on restart either: business logic might read that parameter and produce results incompatible with the checkpoint. The safe rule is to reuse the exact parameter set from the failed run.

### 3.2. Reader Supporting `ItemStream` and Checkpointing

For a chunk-oriented step, readers such as `FlatFileItemReader`, `JdbcCursorItemReader`, or `JdbcPagingItemReader` can persist reading state into `ExecutionContext` via the `ItemStream` interface. Spring Batch invokes `open` at the start, `update` at checkpoint boundaries, and `close` at the end. The state is persisted alongside step metadata.

Key points to maintain:

- Give the reader a stable name that does not collide with other `ItemStream` instances in the same step, e.g., `ordersCsvReader`. This name is used to generate checkpoint keys.
- Keep `saveState(true)` for restartable readers; do not disable it just to work around thread-safety issues.
- If using a stateful custom reader/writer, implement `ItemStream` to restore necessary data; if an `ItemStream` is used indirectly inside a composite bean, register it with the step if the framework does not detect it automatically.
- Source resources must remain stable: do not overwrite the file being read, do not shuffle record ordering, and do not let a paging query change its result set during restart.

Checkpoints are typically tied to **successful chunk commits**, not every item read. Therefore, when an error occurs mid-chunk, items in the uncommitted chunk may be read again.

### 3.3. Writer and Side Effects Must Be Consistent

A writer operating under the same transaction manager as the chunk can roll back uncommitted statements when the step fails. However, sending emails, calling HTTP APIs, publishing messages, or writing to systems not participating in the transaction are **external side effects**; Spring Batch does not roll them back automatically.

For large sources/destinations or distributed systems, you should design for **idempotency**: reprocessing the same record must not alter business outcomes in unintended ways. Examples include using a unique business key with `UPSERT`, an outbox table, an idempotency key, or deduplication on the receiving side.

### 3.4. The Job Must Actually Allow Restart

Spring Batch allows restarts by default unless disabled by configuration. If the job definition calls `.preventRestart()`, that job cannot be restarted even if the previous execution failed. In addition, a step's `startLimit` can cap how many times a step may be started; reaching this limit blocks subsequent attempts.

## 4. Java Config Example: CSV Import and Restart After Failure

This example uses **Spring Batch 5.x**, Java 17, and PostgreSQL. The CSV file is stored on the filesystem at a fixed path, and its contents are not modified throughout the lifecycle of the `JobInstance`. Each record uses `id` as its business key.

~~~csv
id,amount
1,125000.00
2,52000.00
3,80000.00
~~~

Target table:

~~~sql
CREATE TABLE imported_orders (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(18,2) NOT NULL
);
~~~

**Job configuration:**

~~~java
import java.math.BigDecimal;

import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class RestartableOrdersJobConfiguration {

    public record Order(long id, BigDecimal amount) {}

    @Bean
    public Job ordersImportJob(
            JobRepository jobRepository,
            @Qualifier("importOrdersStep") Step importOrdersStep) {
        return new JobBuilder("ordersImportJob", jobRepository)
                .start(importOrdersStep)
                .build();
    }

    @Bean
    public Step importOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("ordersCsvReader") FlatFileItemReader<Order> reader,
            @Qualifier("ordersJdbcWriter") JdbcBatchItemWriter<Order> writer) {

        return new StepBuilder("importOrdersStep", jobRepository)
                .<Order, Order>chunk(100, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean
    @StepScope
    public FlatFileItemReader<Order> ordersCsvReader(
            @Value("#{jobParameters['inputFile']}") String inputFile) {

        return new FlatFileItemReaderBuilder<Order>()
                .name("ordersCsvReader")
                .resource(new FileSystemResource(inputFile))
                .linesToSkip(1)
                .delimited()
                .names("id", "amount")
                .fieldSetMapper(fs ->
                        new Order(
                                fs.readLong("id"),
                                fs.readBigDecimal("amount")))
                .saveState(true)
                .build();
    }

    @Bean
    public JdbcBatchItemWriter<Order> ordersJdbcWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Order>()
                .dataSource(dataSource)
                .sql("""
                    INSERT INTO imported_orders(id, amount)
                    VALUES (:id, :amount)
                    ON CONFLICT (id)
                    DO UPDATE SET amount = EXCLUDED.amount
                    """)
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource()
                                .addValue("id", item.id())
                                .addValue("amount", item.amount()))
                .build();
    }
}
~~~

This example focuses on a single CSV-processing step. A production system must configure `DataSource`, `PlatformTransactionManager`, `JobRepository`, and create version-compatible Batch metadata tables; Spring Boot can assist with this infrastructure configuration.

Points directly related to restartability:

1. `ordersCsvReader` is annotated with `@StepScope` to bind `inputFile` from `JobParameters` when the step runs. The bean method declares the concrete return type `FlatFileItemReader<Order>`, allowing Spring Batch to see the `ItemStream` methods needed for checkpointing.
2. `name("ordersCsvReader")` must remain stable across runs of **the same instance**; renaming it or swapping reader implementations on restart can invalidate stored state keys.
3. `saveState(true)` enables saving the read position. The header line is consistently skipped via `linesToSkip(1)`.
4. `chunk(100, transactionManager)` creates commit boundaries in groups of up to 100 items. Commit, retry, and rollback overhead varies with chunk size.
5. The writer uses PostgreSQL `ON CONFLICT` so the same `id` can be re-written without creating duplicate records. Another DBMS requires the corresponding upsert syntax.
6. The job and step **do not** enable `preventRestart()`, `allowStartIfComplete(true)`, or overly restrictive start limits.

**Scope of guarantee:** this configuration lets the reader resume from saved state and the writer perform safe repeated writes at the `id` key level. It **does not automatically solve** scenarios where the CSV is replaced, line order changes, or another system has already received side effects.

### 4.1. First Run with Explicit Identifying Parameters

~~~java
JobParameters parameters = new JobParametersBuilder()
        .addString("inputFile",
                "/data/immutable/orders-2026-11-26.csv", true)
        .addString("batchId", "2026-11-26", true)
        .toJobParameters();

JobExecution execution = jobLauncher.run(ordersImportJob, parameters);
Long executionId = execution.getId();
// Save executionId to inspect failures and restart when needed.
~~~

In this example, both `inputFile` and `batchId` are identifying parameters (`true`). The file path must exist on the host/JVM running the job and its contents must remain untouched. Never use a file that another process is still appending to during processing.

### 4.2. Restarting a Failed Execution

With a configured `JobOperator`, call:

~~~java
// failedExecutionId is the ID of the FAILED/STOPPED JobExecution;
// this is NOT the JobInstance ID.
long newExecutionId = jobOperator.restart(failedExecutionId);
~~~

`restart(...)` checks the previous execution, job name, job parameters, and restartable status, then creates a new execution for **the same JobInstance**. Depending on the launcher configuration, the call may return while the job is still running; you must monitor the status of `newExecutionId` rather than treating a successful API return as job completion.

An alternative is calling:

~~~java
JobExecution restarted = jobLauncher.run(ordersImportJob, parameters);
~~~

The requirement is that `parameters` has **the exact same identifying values** as the failed run, the previous execution finished in a restartable state, and no execution of that instance is currently running. If the previous run already completed, Spring Batch will not rerun the same instance; it may throw `JobInstanceAlreadyCompleteException`.

These two APIs are **alternative ways to launch**—do not invoke both for the same restart attempt.

## 5. How Do Checkpoints Work When a Job Fails?

Suppose a file has 1,000 data lines and `chunkSize=100`. The step successfully commits two chunks, then fails at line 250 before the third chunk commits.

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant S as Chunk step
    participant DB as Database
    participant JR as JobRepository

    R->>S: Read lines 1..100
    S->>DB: Write chunk 1; commit
    S->>JR: Save checkpoint at line 100
    R->>S: Read lines 101..200
    S->>DB: Write chunk 2; commit
    S->>JR: Save checkpoint at line 200
    R->>S: Read lines 201..250
    S--xDB: Error occurs before chunk 3 commits
    Note over DB,JR: Uncommitted chunk is rolled back
    Note over S,JR: JobExecution ends as FAILED
    JR-->>S: Restart from committed checkpoint
    R->>S: Resume reading from line 201
~~~

The diagram illustrates **checkpoint logic**, not the exact internal SQL statement ordering. `ItemStream` state and transaction commits are coordinated by Spring Batch through the JobRepository and transaction manager. In the example, the third chunk was not committed, so the 50 lines just read may be read again in the next execution.

When restarting the right instance:

- The two committed chunks are not re-read if the reader restores its checkpoint accurately and the source has not changed.
- The failed chunk is re-read from the last checkpoint; the writer must handle replay safely across all retry, rollback, or out-of-DB side-effect scenarios.
- If the process crashes abruptly, execution metadata may sometimes remain in `STARTED` instead of `FAILED`. In that case, an operational procedure is needed to verify the job is no longer running and handle metadata via supported administrative mechanisms—do not spawn competing executions or manually edit metadata tables on a whim.

**A checkpoint is not a data snapshot.** A reader querying `ORDER BY id` when the underlying table changes between runs can still miss or reprocess records. For queried data, use a fixed snapshot/cutoff, a unique sort key, and consistent filter conditions; for files, record a checksum and protect the file from modification.

## 6. How Does Restart Affect Multiple Steps and Partitions?

### Multi-step Jobs

Suppose the flow is:

~~~text
validateInputStep -> importOrdersStep -> publishSummaryStep
~~~

First run:

| Step | Status |
|---|---|
| `validateInputStep` | `COMPLETED` |
| `importOrdersStep` | `FAILED` |
| `publishSummaryStep` | Not yet run |

On restart, Spring Batch **skips by default** the already-completed `validateInputStep`; `importOrdersStep` runs again with the required state, and `publishSummaryStep` only runs once the import step completes. For a completed step that must be intentionally rerun, `.allowStartIfComplete(true)` can be set on `StepBuilder`; this is a special behavior that must be reviewed carefully because it can repeat side effects.

### Multi-threaded Step

A `StepExecution` whose items are processed by multiple threads struggles to maintain a reliable sequential read position if the reader holds unsafe state. `FlatFileItemReader` and many other stateful readers are not thread-safe by default. Wrapping them with synchronization can protect read calls, but does not automatically guarantee processing/commit order or restartability. Disabling checkpoints with `saveState(false)` removes the ability to resume from a read position and forces the application to manage duplicates/replays itself.

### Partitioning

In partitioning, each partition has its **own StepExecution** along with its `ExecutionContext`, such as a `minId/maxId` range. Partitions that are already `COMPLETED` are typically skipped on restart, while failed partitions are rerun. Key conditions:

- Use consistent partition names so the manager can match new partitions with execution history.
- Fix the processing scope for the run; do not repartition the dataset into completely different ranges upon restart.
- Use a separate `@StepScope` reader per partition; do not share mutable cursors across workers.
- Ensure the writer is idempotent because a partition or work message may be redelivered when the system encounters failures.

### Remote Partitioning and Remote Chunking

When manager and workers run across multiple JVMs, you must also account for network interruptions, middleware, redelivered messages, and disconnected worker processes. State in the JobRepository remains critical, yet **message delivery does not automatically mean business-level exactly-once**. You need stable partition/message IDs, appropriate transactions or outbox patterns, deduplication mechanisms, and monitoring for missing workers.

## 7. Retry, Skip, Restart, and Failure Limits

In a chunk step, fault-tolerance configuration can allow retrying transient errors and conditionally skipping certain faulty items. Conceptual example:

~~~java
new StepBuilder("importOrdersStep", jobRepository)
    .<Order, Order>chunk(100, transactionManager)
    .reader(reader)
    .writer(writer)
    .faultTolerant()
    .retry(org.springframework.dao.DeadlockLoserDataAccessException.class)
    .retryLimit(3)
    .skip(org.springframework.batch.item.file.FlatFileParseException.class)
    .skipLimit(10)
    .build();
~~~

In a real system, retryable and skippable exceptions must be clearly defined according to business rules. The snippet above is an alternative for the earlier step configuration; verify the exact exceptions thrown by your driver and Spring JDBC. Skipping failed financial or payment records without a reconciliation flow can cause severe data loss.

| Question | Retry | Skip | Restart |
|---|---|---|---|
| When does it happen? | An operation fails inside a running step | An item fails, but policy allows skipping it | A job has failed/stopped and is launched again |
| Does it create a new `JobExecution`? | No | No | Yes |
| Goal | Recover from transient errors | Continue despite unprocessable items | Resume work after an incident |
| Main risk | Repeated side effects, excessive retries | Lost or missing business items | Corrupt checkpoint, changed source, duplicate writes |

Set retry and skip limits, classify errors by nature, log failed items/partitions in a controlled way, and provide reconciliation mechanisms. For large-scale batch jobs, restartability must be verified alongside retry/skip policies before scaling up concurrency.

## 8. Operational Runbook When a Job is FAILED

A recovery runbook can include the following steps:

1. **Confirm the job has truly stopped.** Check the application, workers, and JobRepository to ensure no execution or message is still processing the same instance.
2. **Capture the right execution ID.** Record `jobName`, `JobInstance.id`, `JobExecution.id`, status, timestamps, identifying parameters, and the failed step/partition.
3. **Identify the root cause.** Inspect exceptions, SQL timeouts/deadlocks, corrupted files, disk space, network state, CPU saturation, connection pools, and input data.
4. **Fix the cause without losing the checkpoint.** For example, enlarge the connection pool, fix access settings, or restore DB connectivity; if you must replace a file, change a schema, or alter processing logic, re-evaluate state compatibility before restarting.
5. **Verify data consistency.** Compare counts, business keys, batch IDs, checksums, and out-of-transaction side effects. For non-rollbackable failures, run compensation or deduplication before continuing.
6. **Restart the right instance.** Use `JobOperator.restart(failedExecutionId)` or relaunch with the original identifying parameters. Do not change `run.id` to "force a rerun."
7. **Monitor the new execution to its terminal state.** Track `BatchStatus`, `ExitStatus`, `readCount`, `writeCount`, `skipCount`, `rollbackCount`, execution duration, and abnormally slow StepExecutions/partitions.
8. **Run business reconciliation after completion.** A `COMPLETED` job does not guarantee all records were valid if skipping is enabled; reconcile totals, monetary sums, checksums, error line counts, and emitted side effects.

An example of inspecting metadata via SQL (table/column names may depend on your Spring Batch schema and configuration):

~~~sql
SELECT JOB_EXECUTION_ID, JOB_INSTANCE_ID, STATUS,
       EXIT_CODE, START_TIME, END_TIME
FROM BATCH_JOB_EXECUTION
WHERE JOB_EXECUTION_ID = :execution_id;

SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       READ_SKIP_COUNT, PROCESS_SKIP_COUNT, WRITE_SKIP_COUNT,
       ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :execution_id
ORDER BY STEP_EXECUTION_ID;
~~~

You can use `JobExplorer` or operational tooling to inspect metadata instead of direct SQL queries. Never arbitrarily `UPDATE` metadata tables to flip `STARTED` to `FAILED`: doing so can break duplicate-run protection if a worker is still active. Stuck executions or `UNKNOWN` statuses require dedicated incident-handling procedures.

## 9. Common Mistakes When Restarting

| Symptom | Possible Cause | How to Check and Resolve |
|---|---|---|
| `JobInstanceAlreadyCompleteException` | Instance is already `COMPLETED` | Verify instance identification; if business requires a new batch, use new identifying parameters |
| `JobExecutionAlreadyRunningException` | Another execution of the same instance is `STARTING/STARTED/STOPPING` | Check running processes/workers; do not launch concurrently |
| `JobRestartException` | Job is not restartable or status disallows restart | Check `preventRestart`, `JobExecution`, and status history |
| `StartLimitExceededException` | Step reached `startLimit` | Review attempt limit policy and the cause of recurring failures |
| Entire file reprocessed | Changed identifying parameter, `saveState(false)`, different reader name, or missing state | Match instance, checkpoint keys, and `ItemStream` |
| Lines re-read at wrong offset | Source file changed or unstable SQL paging | Lock file/snapshot, sort by a unique key, and fix cutoff |
| Target has duplicate records | Non-idempotent writer, missing unique key enforcement | Design a business key, upsert, or deduplication mechanism |
| Job `COMPLETED` but missing data | Step skipped items, filtered items, or partitioned incompletely | Reconcile counters, skipped records, data ranges, and business reports |
| Restart slower than initial run | Data skew, poor indexes, contention, heavy worker retries | Monitor I/O, pool wait times, per-step/partition runtime, and throughput |

## 10. Testing Restartability Before Production

To validate the CSV example, use a sufficiently large input dataset and a **persistent** JobRepository environment:

1. Run a job with 1,000 rows and chunk size 100; verify there are 1,000 unique `id` keys in `imported_orders`.
2. Inject an intentional failure at item 250 **before commit** (e.g., a test processor throwing an exception once); confirm the first execution is `FAILED`, the first two chunks committed, and the in-flight chunk rolled back.
3. Disable fault injection and restart using the **failed execution ID**; verify the new execution belongs to the same `JobInstance`, the job completes, and row counts and values are accurate.
4. Test failures at commit boundaries as well as abrupt process/host termination; ensure no side effects are duplicated. Distinguish controlled application exceptions from crashes leaving metadata in `STARTED`.
5. Test modifying CSV content and restarting in a test environment to observe the risk; in production, enforce policies forbidding overwrites or detecting checksum changes.
6. Verify multi-step and partitioned jobs: `COMPLETED` steps/partitions are skipped properly, failed steps/partitions resume properly, and partition names remain unchanged.
7. Repeat experiments at concurrency 1, 2, and 4 while measuring throughput, locks, connection waits, and recovery time; higher concurrency must never trade correctness for speed.

### Self-Check Questions

**If a job fails after writing 2,300/5,000 rows, will restarting read from row 2,301?** You cannot conclude that from those two numbers alone. You need to know which chunks committed, whether the reader saves checkpoints, whether the data source is stable, and whether out-of-transaction writes occurred.

**If you change `batchId` to rerun, is that still a restart?** No, if `batchId` is an identifying JobParameter. It creates a different `JobInstance` and does not use the old checkpoint.

**If the writer uses upsert, can you drop checkpointing?** You should still keep checkpointing to reduce I/O and recovery cost. Upsert prevents duplicate writes, but re-reading the entire source wastes resources and does not solve all side effects.

**Once a job is `COMPLETED`, can restart be used to rerun the report?** Not by default for the same instance. Design a new business run with corresponding identifying parameters or a controlled reprocessing flow.

## 11. Key Takeaways

Restartability in Spring Batch relies on a **stable JobInstance, persistent JobRepository, StepExecution/ExecutionContext, and valid checkpoints**. `JobOperator.restart(executionId)` or relaunching with the same identifying parameters creates a new execution for previous work when the status permits. For large datasets, multi-threaded steps, and partitioning, reliable recovery holds only when input sources do not change unexpectedly, workers do not share unsafe state, and writers/side effects are idempotent. Test real failure scenarios and reconcile your data rather than relying solely on seeing a `COMPLETED` status.
