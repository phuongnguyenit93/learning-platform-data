# Skipping Faulty Items in a Chunk with Spring Batch

In a job processing millions of records, a malformed CSV line or a business transaction with invalid data does not necessarily have to break the entire run. Spring Batch allows a **chunk-oriented step** to skip pre-classified faulty items, continue processing valid items, and record the error counts. This mechanism is especially useful in the **SPRING_BATCH_SCALING_OPERATIONS** module: when scaling with multi-threaded steps, parallel steps, or partitioning, recoverability must be designed alongside resource limits, thread safety, and restartability.

However, skipping can also hide system errors or cause data loss if configured too broadly. This lesson focuses on **skipping faulty items in a chunk**: when to use it, how to configure `faultTolerant()`, `skip()`, `skipLimit()`, how to track rejected items, and how to operate safely at scale.

> **Version scope:** Examples use Java 17+, Spring Batch 5.x, Spring Boot 3.x, and PostgreSQL. Some APIs may differ in Spring Batch 4 or 6; verify your application version before copying into production.

## 1. Distinguishing Skip, Filter, Retry, Rollback, and Restart

A chunk step typically runs through three phases:

```mermaid
flowchart TD
    R[ItemReader: read item] --> P[ItemProcessor: transform / validate]
    P --> W[ItemWriter: write valid items]
    R -->|Skippable read error| S[Skip item]
    P -->|Skippable business error| S
    W -->|Explicitly configured skippable write error| S
    R -->|Critical error| F[Step FAILED]
    P -->|Critical error| F
    W -->|Critical error| F
    S --> C{Total skips exceed limit?}
    C -->|No| N[Continue chunk / next item]
    C -->|Yes| F
    N --> R
```

| Mechanism | Meaning | Example | Impact |
| --- | --- | --- | --- |
| **Skip** | Skip an item with an allowed error | Malformed CSV line or order with a negative amount | Increments `readSkipCount`, `processSkipCount`, or `writeSkipCount` |
| **Filter** | Intentionally drop an item by returning `null` from the processor | Drop a cancelled order per business rules | Increments `filterCount`; **does not** count toward skip |
| **Retry** | Retry an operation after a recoverable error | Deadlock or transient connection error | May succeed without skipping |
| **Rollback** | Roll back the transaction when an operation in the chunk fails | SQL write statement fails mid-chunk | May lead to retry, skip, or step failure |
| **Restart** | Re-run a failed job instance based on metadata/checkpoint | Batch stops at the 80,000th record | Resumes from saved state according to the restart policy |

**Guideline for choosing a mechanism:** localized data errors that can be isolated to a single item are suited for skip. Network errors, deadlocks, or resource contention usually require bounded retry. Schema errors, misconfiguration, missing system data, or critical integrity violations should fail the step so they are resolved decisively.

## 2. Which Three Phases Can Skip Occur In?

### 2.1. Skip on Read — `onSkipInRead`

The reader may fail to convert an input line into an item. For example, a CSV file contains a non-numeric `id`:

```csv
id,customerCode,amount
1,C001,120.50
broken,C002,20.00
3,C003,80.00
```

When `FlatFileItemReader` uses `FieldSet.readLong("id")`, the second line can result in a `FlatFileParseException`. If this exception is declared as skippable, Spring Batch skips the faulty line and proceeds to the next line. There is no valid item object to pass into `onSkipInRead`; the listener receives the exception so it knows the reason.

Do not use `skip(Exception.class)` just to prevent the job from stopping. Complete file format changes, the reader losing connection to the source, or permission errors must be clearly detected.

### 2.2. Skip on Process — `onSkipInProcess`

The reader has read the record successfully, but the processor detects that the item violates a business rule. For example, a negative amount is unacceptable data:

```java
if (amount.signum() < 0) {
    throw new InvalidOrderException("Amount must not be negative");
}
```

If `InvalidOrderException` is configured with `skip`, only this item is skipped; other valid items are still processed. The exception should be a dedicated type for skippable rules rather than using a generic `IllegalArgumentException` for all issues.

**Distinction from filter:** if a cancelled order is intentionally excluded from the pipeline and that is normal behavior, the processor can `return null`. That increments `filterCount`, does not increment skip, and does not trigger `SkipListener`.

### 2.3. Skip on Write — `onSkipInWrite`

The writer encounters an error for an item in the chunk, such as a value failing a data constraint. If the exception is specified as skippable, Spring Batch can roll back and re-execute the necessary operations to isolate the failing item, then continue with the remaining items. Identifying the faulty item can significantly increase the number of writer invocations, especially when a chunk is large.

Skipping in the writer is only safe when the failing item can be **isolated and dropped accurately** without corrupting the outcome of other items. For write operations with non-rollbackable side effects such as HTTP calls, sending emails, publishing messages, or non-idempotent writers, enabling `skip` must not be treated as a default solution. The example below **does not skip database errors**: transient access errors are retried; remaining data or infrastructure errors fail the step.

## 3. Skip Limits and Exception Classification Policy

Core configuration of a chunk step:

```java
new StepBuilder("importOrdersStep", jobRepository)
    .<RawOrder, AcceptedOrder>chunk(100, transactionManager)
    .reader(orderReader)
    .processor(orderProcessor)
    .writer(orderWriter)
    .faultTolerant()
    .skip(FlatFileParseException.class)
    .skip(InvalidOrderException.class)
    .skipLimit(2)
    .retry(TransientDataAccessException.class)
    .retryLimit(3)
    .build();
```

In this example:

- `faultTolerant()` enables fault-handling options for the chunk step.
- The two `skip(...)` calls define the **exception types** allowed to be skipped in the appropriate phase; subclasses of these exceptions can also be classified by inheritance hierarchy.
- `skipLimit(2)` allows **at most two skipped items in a single `StepExecution`**, summed across all three phases: read, process, and write. A third skippable error exceeding the budget causes the step to fail.
- `retry(TransientDataAccessException.class)` allows retrying transient data access errors; `retryLimit(3)` specifies the total number of attempts for a retryable operation, including the initial attempt.
- Because `TransientDataAccessException` is not configured for skip, when retries are exhausted and the error persists, the step fails.

`skipLimit` is an item-count budget, **not a percentage** of faulty data. With 1 million lines, `skipLimit(2)` means something very different than with 100 lines. If the business requirement is no more than 0.1% errors, you need a measurement and decision policy based on a clearly defined total input, such as post-processing quality monitoring or implementing an appropriate `SkipPolicy`; do not arbitrarily raise the threshold just so the job stays green.

```text
Example with skipLimit = 2

Line A: malformed read           => readSkipCount    = 1
Line B: invalid business data    => processSkipCount = 1
Line C: skippable error          => 3rd skip, limit exceeded
Result: step FAILED; previously committed transactions do not automatically disappear.
```

When you need to exclude a specific exception from a broader skip group, the API also provides `noSkip(...)`; this rule must be evaluated alongside exceptions that share an inheritance hierarchy. For example, avoid skipping a generic `RuntimeException` because it covers programming and configuration bugs as well.

## 4. Complete Example: Import CSV, Skip Faulty Lines, Write Valid Orders

Suppose `src/main/resources/data/orders.csv` contains:

```csv
id,customerCode,amount
1,C001,120.50
2,C002,-15.00
broken,C003,19.90
4,C004,250.00
```

Goal: import rows 1 and 4; skip row 2 due to a negative amount in the processor; skip row 3 due to a malformed ID field in the reader. `skipLimit(2)` is sufficient for this sample dataset.

Create the PostgreSQL table to store the results:

```sql
CREATE TABLE accepted_orders (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL
);
```

Java configuration:

```java
package example.batch;

import java.math.BigDecimal;
import javax.sql.DataSource;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.SkipListener;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.FlatFileParseException;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class SkipOrdersJobConfig {

    private static final Logger log =
        LoggerFactory.getLogger(SkipOrdersJobConfig.class);

    record RawOrder(long id, String customerCode, String amountText) {}

    record AcceptedOrder(long id, String customerCode, BigDecimal amount) {}

    static class InvalidOrderException extends RuntimeException {
        InvalidOrderException(String message) {
            super(message);
        }
    }

    // Reader maintains cursor state and checkpoint.
    @Bean("skipOrderReader")
    @StepScope
    public FlatFileItemReader<RawOrder> skipOrderReader() {
        return new FlatFileItemReaderBuilder<RawOrder>()
            .name("skipOrderReader")
            .resource(new ClassPathResource("data/orders.csv"))
            .linesToSkip(1)
            .delimited()
            .names("id", "customerCode", "amount")
            .fieldSetMapper(fields -> new RawOrder(
                fields.readLong("id"),
                fields.readString("customerCode"),
                fields.readString("amount")))
            .saveState(true)
            .build();
    }

    @Bean("skipOrderProcessor")
    public ItemProcessor<RawOrder, AcceptedOrder> skipOrderProcessor() {
        return raw -> {
            BigDecimal amount;
            try {
                amount = new BigDecimal(raw.amountText());
            } catch (NumberFormatException ex) {
                throw new InvalidOrderException(
                    "Invalid amount for order " + raw.id());
            }
            if (amount.signum() < 0) {
                throw new InvalidOrderException(
                    "Negative amount for order " + raw.id());
            }
            return new AcceptedOrder(
                raw.id(), raw.customerCode(), amount);
        };
    }

    // UPSERT supports re-execution when the job restarts or a chunk is retried.
    @Bean("skipOrderWriter")
    public JdbcBatchItemWriter<AcceptedOrder> skipOrderWriter(
            DataSource dataSource) {

        return new JdbcBatchItemWriterBuilder<AcceptedOrder>()
            .dataSource(dataSource)
            .sql("INSERT INTO accepted_orders "
                + "(id, customer_code, amount) VALUES (?, ?, ?) "
                + "ON CONFLICT (id) DO UPDATE SET "
                + "customer_code = EXCLUDED.customer_code, "
                + "amount = EXCLUDED.amount")
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setLong(1, item.id());
                ps.setString(2, item.customerCode());
                ps.setBigDecimal(3, item.amount());
            })
            .build();
    }

    @Bean("skipOrdersListener")
    public SkipListener<RawOrder, AcceptedOrder> skipOrdersListener() {
        return new SkipListener<>() {
            @Override
            public void onSkipInRead(Throwable cause) {
                // No valid RawOrder exists when the reader fails.
                log.warn("Skipped invalid input line: {}",
                    cause.getClass().getSimpleName());
            }

            @Override
            public void onSkipInProcess(RawOrder item, Throwable cause) {
                log.warn("Skipped invalid order id={}: {}",
                    item.id(), cause.getMessage());
            }

            @Override
            public void onSkipInWrite(AcceptedOrder item, Throwable cause) {
                // Only called if an appropriate write error is allowed to skip.
                log.warn("Skipped write for order id={}: {}",
                    item.id(), cause.getMessage());
            }
        };
    }

    @Bean("importOrdersStep")
    public Step importOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("skipOrderReader")
                FlatFileItemReader<RawOrder> reader,
            @Qualifier("skipOrderProcessor")
                ItemProcessor<RawOrder, AcceptedOrder> processor,
            @Qualifier("skipOrderWriter")
                JdbcBatchItemWriter<AcceptedOrder> writer,
            @Qualifier("skipOrdersListener")
                SkipListener<RawOrder, AcceptedOrder> listener) {

        return new StepBuilder("importOrdersStep", jobRepository)
            .<RawOrder, AcceptedOrder>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .skip(FlatFileParseException.class)
            .skip(InvalidOrderException.class)
            .skipLimit(2)
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .listener(listener)
            .build();
    }

    @Bean("importOrdersJob")
    public Job importOrdersJob(
            JobRepository jobRepository,
            @Qualifier("importOrdersStep") Step step) {

        return new JobBuilder("importOrdersJob", jobRepository)
            .start(step)
            .build();
    }
}
```

The application needs `DataSource`, `PlatformTransactionManager`, `JobRepository`, Spring Batch metadata tables, and the CSV resource location configured. The example uses `ClassPathResource` for illustration; in scheduled production systems, use an immutable input source tied to `JobParameters` (for example, a versioned file or snapshot) to prevent file contents from changing between restarts. `ON CONFLICT` is PostgreSQL syntax; on other databases, replace it with an equivalent mechanism.

### Expected Results

With the sample CSV, records 1 and 4 appear in `accepted_orders`. Record 2 is skipped in the processor; the line with ID `broken` is skipped on read. The step can reach `COMPLETED` even though two items were skipped, because the total has not exceeded the limit.

| `StepExecution` Metric | Illustrative Value |
| --- | ---: |
| `readSkipCount` | 1 |
| `processSkipCount` | 1 |
| `writeSkipCount` | 0 |
| `skipCount` | 2 |
| `writeCount` | 2 |
| `filterCount` | 0 |

Counters should be reviewed alongside `ExitStatus`, `BatchStatus`, execution duration, specific exceptions, and business error rates. Success should not be judged solely by the `COMPLETED` status.

## 5. How Does a Chunk Transaction Handle Skips?

With `chunk(100, transactionManager)`, Spring Batch writes and commits per chunk. Skipping an item **does not mean** all prior changes are rolled back; nor does it mean a single transaction spans the entire job.

Depending on the phase where the error occurs and the rollback classification:

1. Reader throws `FlatFileParseException`: the framework checks the skip policy; the faulty item is not passed to the processor. For non-transactional file-based readers, the read position and checkpoint must be managed so the faulty line is not infinitely looped.
2. Processor throws `InvalidOrderException`: if skipped, the item is not forwarded to the writer. Typically, skipping in the processor does not require rolling back the entire chunk transaction, though other rollback/retry configurations may affect this behavior.
3. Writer throws an exception: whether a rollback and item retry/isolation occur depends on the exception type, transaction manager, and fault-tolerance configuration. Writes already executed in the same transaction that have not yet committed must be able to roll back cleanly.
4. After the chunk transaction commits, metadata/checkpoints enable Spring Batch to restart; changes outside the transaction may require idempotency or compensating procedures.

For example, consider a chunk containing items `A`, `B`, `C`: `A` is valid, `B` has a negative amount (process skip), `C` is valid. The writer receives the valid items and commits per chunk. If the database writes `A` and `C` via JDBC within the same transaction, a rollback reverts both when a write error requires rollback.

**Caution with `noRollback(...)`:** arbitrarily configuring no-rollback for exceptions in the writer can leave partial inconsistent changes behind. Only use it after thoroughly understanding the writer, transaction boundaries, and recovery mechanism.

## 6. Observing and Recording Skipped Items with `SkipListener`

`SkipListener<I,O>` provides three callbacks:

| Callback | Data Received | Purpose |
| --- | --- | --- |
| `onSkipInRead(Throwable t)` | Exception, no successfully mapped item | Record an input line that failed to read |
| `onSkipInProcess(I item, Throwable t)` | Input item and exception | Quarantine an item violating business rules |
| `onSkipInWrite(O item, Throwable t)` | Output item and exception | Record an item that failed to write |

Spring Batch attempts to invoke the callbacks for skipped items right before the commit of the appropriate transaction, to support consistent audit/quarantine operations. However, **do not assume the callback is an exactly-once channel across process crashes**: if the callback sends HTTP requests, messages, or emails externally, those operations do not necessarily roll back with the chunk. You may need an idempotency key and an outbox pattern.

In large-data systems, a quarantine table typically stores:

```text
job_instance_key | step_name | partition_name | input_key
source_reference  | failure_phase | exception_type
reason_code       | recorded_at | resolution_status
```

Avoid writing raw sensitive data or huge stack traces into logs. For CSV sources, you can store the line number or input path and an error code; for personal data, follow data-masking policies. Define a unique key for the quarantine record to avoid creating duplicate records due to retries or restarts.

If writing quarantine records to a database, clarify whether it participates in the **same transaction** as the processing step or is dispatched via an outbox. Calling an external system directly from a listener can produce a quarantine record even if the chunk ultimately rolls back.

### Tracking Actual Error Counts

Counters on `StepExecution` include:

- `readCount`, `writeCount`, `filterCount`.
- `readSkipCount`, `processSkipCount`, `writeSkipCount`; the sum of these three counters forms `skipCount`.
- `rollbackCount`, `commitCount`, status, and execution duration.
- Most frequent exceptions/causes, and error distribution by file, partition, or business group.

A `COMPLETED` job with thousands of skips can still indicate a **data quality incident**. Operational reporting should include skip alert thresholds, input-to-output reconciliation, a list of quarantined items, and a mechanism to reprocess them once the data is fixed.

## 7. Combining Skip with Retry and Restart

### Retry Before Deciding on a System Failure

Do not immediately skip an item simply because of a DB timeout. For example, a `TransientDataAccessException` might stem from a temporary lock or flaky connection; retrying three times might succeed. If all three attempts still fail, the step should fail so the job can restart after infrastructure stabilizes.

| Error | Recommended Policy | Why |
| --- | --- | --- |
| Malformed CSV field or unparseable ID | Bounded skip and quarantine | Localized error on a single line |
| Negative amount violating business rule | Bounded skip, record reason code | Isolated business data issue |
| Record out of processing scope | Filter (`return null`) | Normal behavior, not an error |
| Deadlock or transient DB error | Bounded retry | May succeed on retry |
| Missing DB table, invalid SQL/schema | Fail step, alert | System error; skipping would mask the problem |
| Prolonged DB connection loss | Finite retry, then fail/restart | Avoid infinite loops or overloading |
| Partial non-DB side effect already occurred | Design idempotency/outbox upfront | Transactions do not cover external systems |

### Restart After Exceeding `skipLimit`

Suppose the processing step has committed 10 chunks and then encounters skips exceeding the limit in the next chunk. When restarting the same **job instance**, Spring Batch uses the saved `ExecutionContext` and metadata to resume from a valid checkpoint. Already-committed chunks are not automatically rolled back; items around the checkpoint may be re-read/re-processed depending on the transaction and timing of the error.

Therefore:

- The reader must support appropriate state persistence (`ItemStream`, `saveState(true)` where applicable), with a **stable reader name**.
- Files/sources should be immutable for the same job instance; do not modify a file and expect the old checkpoint to automatically locate the right item.
- The writer must be idempotent or support full rollback to avoid duplicates during reprocessing.
- Restarting with the same identifying parameters for a job instance differs from creating a new job instance with different `JobParameters`.
- When a record is skipped and the input data is later corrected, a clear **controlled reprocess** strategy must be chosen. Do not rely on automatic restart to reprocess items that were already successfully skipped in the previous run.

A practical approach is: write faulty items to quarantine with a reason code; complete the valid batch within budget; create a separate reprocess job after the data has been corrected and approved.

## 8. Skip When Scaling with Parallel Processing

In **SPRING_BATCH_SCALING_OPERATIONS**, the skip policy must be evaluated alongside the execution model:

| Architecture | How Are Skips Counted? | What to Watch Out For |
| --- | --- | --- |
| Sequential chunk step | Per single `StepExecution` | Easy to control budget and ordering |
| Multi-threaded step | Chunks can run concurrently within one `StepExecution` | Reader/writer/listener need thread safety; checkpoints and item ordering are harder to predict |
| Local partitioning (`TaskExecutorPartitionHandler`) | **Each partition has its own `StepExecution`** and can apply its own skip threshold | Job-wide total skips must be aggregated across partitions |
| Remote partitioning | Worker partitions run on separate nodes; metadata and results aggregate on the manager | Monitor network failures, coordinate restarts, and handle duplicate messages |
| Parallel steps | Each step has its own skip statistics | Aggregate reporting at the job level; do not confuse with a single step |

For example, a manager creates 8 partitions, each worker step configured with `skipLimit(10)`. That **does not mean the entire job can skip at most 10 items**: if every worker reaches its allowed threshold, total errors can reach 80 before any job-wide budget is enforced. For a strict requirement like "no more than 10 faulty items across the entire dataset," a separate job-level aggregation and decision mechanism is needed; in a distributed environment, a naive synchronized counter can become a bottleneck or a source of race conditions.

**Thread safety:**

- Do not share a stateful `FlatFileItemReader` across multiple threads. With partitioning, use a `@StepScope` reader bound to the partition context so each worker reads its exact data range.
- Shared listeners should be stateless or use thread-safe concurrent collectors; do not store the "most recent failed item" in a shared instance field.
- The quarantine writer needs a natural key / idempotency key to prevent duplicate writes from retries and restarts.
- Increasing concurrency can trigger more transient DB errors; do not turn those into skips just to achieve a prettier "success" rate.

**Resources:** write skips can cause the framework to re-run or probe items individually, causing a spike in SQL statements, transactions, and logs. With large chunks or parallel partitions, measure retry duration, `rollbackCount`, read/write throughput, connection pool size, and DB contention rather than measuring throughput alone.

## 9. Testing Recovery Before Production

You should build an intentional test dataset:

| Scenario | Expected Outcome |
| --- | --- |
| 100 valid items | `skipCount = 0`, complete output |
| One CSV line with invalid ID | `readSkipCount = 1`, other valid lines written |
| One negative amount | `processSkipCount = 1`, negative item quarantined |
| Processor `return null` for business reasons | `filterCount` increments, `skipCount` does not increment |
| Three faulty items with `skipLimit(2)` | Step `FAILED` on the skip exceeding the threshold |
| Recoverable DB timeout | Operation retries and succeeds, not counted as skip |
| Unrecoverable DB after retries | Step `FAILED`, metadata records the error |
| Process killed after a committed chunk | Restart produces no duplicate or missing output |
| 4 partitions, each containing faulty data | Skip counts accurate per worker and aggregated at job level |
| Multiple write failures in a large chunk | Measure retry/rollback counts, verify output consistency |

When testing restart, use a real database and `JobRepository` or an equivalent test environment, intentionally throw an exception after several commits, and then re-run the **same job instance**. Reconcile inputs, filtered items, skipped items, outputs, quarantine records, and metadata counters. Also verify alerting when skips exceed the data-quality threshold, even if the step still completes.

## 10. Common Configuration Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| `skip(Exception.class)` or `skip(RuntimeException.class)` | Masks logic/infrastructure bugs; hard-to-detect data loss | Specify the exact skippable business exceptions |
| Very high `skipLimit` so the job always completes | Massive data dropped silently without alerts | Establish a quality budget, quarantine, and alerting |
| Treating `return null` as skip | Confuses `filterCount` and `skipCount` | Distinguish business filtering from error skipping |
| Retrying every invalid data error | Wastes time while the data remains invalid | Retry transient errors, skip classified data errors |
| Skipping a writer with external non-transactional side effects | Duplicate writes or partial output that cannot roll back | Use transactions, idempotency, or an outbox |
| Sharing a stateful reader across multiple threads | Race conditions, mixed or missing data | Dedicated reader per partition/step scope |
| Modifying the source file before restart | Checkpoint no longer aligns with data | Pin immutable snapshot/version and partitions |
| Checking only `BatchStatus.COMPLETED` | Misses dangerous skip rates | Track reason codes, skip counters, and data reconciliation |

## 11. Self-Check Questions

1. A chunk contains 100 items; 3 items return `null` in the processor and 2 items throw a skippable `InvalidOrderException`. With `skipLimit(2)`, explain why the step can complete and distinguish `filterCount` from `processSkipCount`.
2. Suppose 8 partitions run across 4 threads, each worker having `skipLimit(5)`. Propose a way to enforce a job-wide error budget of at most 10 items while still observing total errors after execution.
3. A writer sends data over HTTP and fails mid-chunk. Analyze the risks of enabling skip for all exceptions and redesign it so retries/restarts do not produce duplicate side effects.
4. Simulate an invalid input on the 10th read, a transient DB error on the 20th write, and a process crash after the 3rd chunk. Identify which case should skip, retry, and restart, and describe the expected counters.

**Conclusion:** Skipping faulty items is a tool for controlling data quality and improving chunk-step resilience when a small fraction of data has isolatable errors. Using it properly requires strict exception classification, meaningful `skipLimit` values, tracking rejected items, ensuring transactionality/idempotency, and testing restarts. When scaling Spring Batch with multi-threaded steps or partitioning, you must also account for `StepExecution` scope, thread safety, and the job-wide error budget.
