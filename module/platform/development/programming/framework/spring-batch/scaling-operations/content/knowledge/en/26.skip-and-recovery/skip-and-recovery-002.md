# Exception-Based Skip Policy in Spring Batch

> **Chapter:** Skip and Recovery  
> **Goal:** Classify errors by exception to decide whether to **skip the record**, **retry**, or **stop the step**; control the number of faulty records, preserve recovery audit trails, and keep data accurate when scaling Spring Batch for large workloads.

## 1. Problem: Should Faulty Records Be Skipped?

A system imports 5 million customer rows every night. During processing, very different types of errors can occur:

- Malformed CSV line: missing required column, unparseable date of birth. Faulty lines can be separated to fix later while valid lines still get imported.
- Email violates business rules: the record can be skipped, but the reason must be logged and the error rate controlled.
- Database loses connection: continuing to skip records would hide an infrastructure outage; it should be retried with a limit and then fail if unrecovered.
- Source file not found or secret configuration missing: the job must stop and send an alert.

In Spring Batch, **skip** is the decision to accept not successfully processing a specific item and continue with the remaining items. This decision is only safe when the business allows omitting that item, there is a clear quality threshold, and there is a plan to handle the rejected data.

The goal of an **exception-based skip policy** is to move error classification out of scattered `try/catch` blocks into a consistent rule at the chunk-oriented step: which exceptions are skipped, up to how many times, and which exceptions force the step to fail.

## 2. Where Does Skip Happen in a Chunk?

A chunk-oriented step typically goes through three phases: `ItemReader.read()`, `ItemProcessor.process()`, and `ItemWriter.write(Chunk<O>)`.

```mermaid
flowchart TD
    R["Reader: read item"] --> P["Processor: validate & transform"]
    P --> W["Writer: write chunk"]
    R -->|exception| C{"SkipPolicy?"}
    P -->|exception| C
    W -->|exception| C
    C -->|skippable, quota left| Q["Skip faulty item; increment skip count"]
    C -->|not skippable / quota exhausted| F["Step FAILED"]
    Q --> R
    W -->|success, commit| N["Next chunk"]
    N --> R
```

The diagram only illustrates the **classification decision**. In practice, transactions, rollbacks, retries, and chunk re-scan logic on write errors also come into play:

| Phase | Example Exception | How Spring Batch Can Recover |
| --- | --- | --- |
| **Read** | `FlatFileParseException` when a CSV line is malformed | Skips the faulty line if the reader can advance to the next record and the exception is classified as skippable |
| **Process** | `InvalidCustomerException` due to data failing validation | Skips the current item and continues with the remaining items |
| **Write** | Write error caused by an item violating a recognized constraint | May roll back the chunk and attempt writing item by item to isolate the failing item; costs extra transactions and time |

Not every reader can advance past a read error: if the source is corrupted or the reader keeps throwing the same exception without advancing its position, skipping cannot move the system forward. You must design the reader carefully and verify restartability.

**Skip vs. filter:** `ItemProcessor` returning `null` is *filtering an item per business logic* and increments `filterCount`; it does not count as a skip error. Throwing a skippable exception *records an anomalous record* and increments one of the skip counts.

## 3. Configuring Skip by Exception Class

The following example targets **Spring Batch 5.2.x**. It assumes the application already provides `ItemReader<String>`, `ItemProcessor<String, String>`, and `ItemWriter<String>` beans for the import workflow; qualifier names can be adjusted to match your actual system.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.file.FlatFileParseException;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
class CustomerImportStepConfig {

    static class InvalidCustomerException extends RuntimeException {
        InvalidCustomerException(String message) {
            super(message);
        }
    }

    @Bean
    Step importCustomersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("customerReader") ItemReader<String> reader,
            @Qualifier("customerProcessor") ItemProcessor<String, String> processor,
            @Qualifier("customerWriter") ItemWriter<String> writer) {

        return new StepBuilder("importCustomersStep", jobRepository)
                .<String, String>chunk(100, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                // Identified data errors: acceptable to drop the item.
                .skip(FlatFileParseException.class)
                .skip(InvalidCustomerException.class)
                .skipLimit(10)
                // Transient infrastructure errors: retry, do not silently skip.
                .retry(TransientDataAccessException.class)
                .retryLimit(3)
                .build();
    }
}
```

This is a **Step configuration**, not a complete standalone runnable application. Reader, processor, and writer must be supplied via their corresponding beans. `InvalidCustomerException` should be thrown from the processor when a record is determined to have a skippable data error. Use a stable step name and a persistent `JobRepository` to support tracking and restart.

### How Is the Skip Limit Calculated?

- `skipLimit(10)` allows **at most 10 skipped items** within a single `StepExecution`. The next skippable error (the 11th) causes the step to fail.
- The limit uses the **sum** `readSkipCount + processSkipCount + writeSkipCount`, not 10 times *per phase*.
- If `skipLimit` is not called when using the default skip policy, Spring Batch 5.2 uses a default limit of **10**; declare it explicitly so the code expresses the quality requirement.
- `skipLimit(0)` means **no skips allowed**.
- A class declared in `skip(...)` includes its subclasses. An exception not classified as skippable is treated as fatal by the skip logic.

Example with `skipLimit(10)` and end-of-step statistics:

| Read skip | Process skip | Write skip | Total skip | Threshold Evaluation |
| ---: | ---: | ---: | ---: | --- |
| 2 | 3 | 4 | 9 | Quota remains for one more item |
| 2 | 4 | 4 | 10 | Quota exhausted; if no further errors occur, the step can complete |
| 2 | 4 | 5 | 11 | The 11th skip is **not accepted**, step fails |

In the last row, 11 represents **the number of skips that would have been requested if execution continued**; the actual accepted skip count may stop at 10 before the step fails.

### `skip` and `noSkip`

`skip(FooException.class)` allows skipping the specified error type, while `noSkip(BarException.class)` excludes an error type from the skippable set. They evaluate the exception **inheritance hierarchy**: the closest match in the class hierarchy applies; the call order of `skip` and `noSkip` does not determine precedence.

```java
.faultTolerant()
.skip(Exception.class)
.noSkip(java.io.FileNotFoundException.class)
.skipLimit(10)
```

The example above illustrates how to **exclude** `FileNotFoundException` from the skippable `Exception` group. **Do not use `.skip(Exception.class)` in production imports**: it can skip other critical business or infrastructure errors. Declare a specific set of exceptions and expand it only after reviewing the impact of each error type.

If a library or driver wraps an error inside another exception, inspect the exception **actually thrown at the reader/processor/writer boundary** and build an accurate mapping. Do not assume the classifier always traverses the entire `cause` chain.

## 4. Customizing `SkipPolicy.shouldSkip(Throwable, long)`

When rules are more complex than a few `.skip(...)` and `.noSkip(...)` calls, you can implement `org.springframework.batch.core.step.skip.SkipPolicy`. The Spring Batch 5.x/6.x contract is:

```java
boolean shouldSkip(Throwable error, long skipCount);
```

Where:

- `error` is the error passed by the framework to the classification policy.
- `skipCount` is the **number of items already skipped** in the step execution context, prior to evaluating the current error.
- `true` means allow continuation by skipping; `false` means the error is not skipped.
- The framework may pass `skipCount < 0` to **probe whether an exception type is skippable** without actually performing a skip. A custom policy must handle this case validly.

Example allowing only two data error types, up to 20 items:

```java
import org.springframework.batch.core.step.skip.SkipPolicy;
import org.springframework.batch.item.file.FlatFileParseException;
import org.springframework.context.annotation.Bean;

@Bean
SkipPolicy customerDataSkipPolicy() {
    final long maxSkips = 20;

    return (error, skipCount) -> {
        boolean dataError =
                error instanceof FlatFileParseException
                || error instanceof InvalidCustomerException;

        if (!dataError) {
            return false;  // Do not skip errors outside the allowed list.
        }

        // When the framework only probes exception type, do not apply quota yet.
        if (skipCount < 0) {
            return true;
        }

        // Once 20 items have been skipped, the next error must fail the step.
        return skipCount < maxSkips;
    };
}
```

Attach the policy to the step:

```java
// Following .reader(...).processor(...).writer(...) on StepBuilder:
.faultTolerant()
.skipPolicy(customerDataSkipPolicy())
.build();
```

**Important note:** When `skipPolicy(customPolicy)` is provided, `skipLimit(...)` **is not enforced by the framework on behalf of the custom policy**. In this example, the `skipCount < maxSkips` condition enforces the limit itself. If you remove that condition, the system may skip far more errors than intended. When you need class-hierarchy classification with a limit, you can also use built-in implementations such as `LimitCheckingExceptionHierarchySkipPolicy` (Spring Batch 6) or `LimitCheckingItemSkipPolicy` (Spring Batch 5), after verifying the exact API of your version.

Design principles for `SkipPolicy`:

1. **No side effects:** `shouldSkip` may be called multiple times, including during probe phases; do not write to a database, publish messages, or increment custom counters inside this callback.
2. **Do not store skip counts in mutable singleton fields:** use the `skipCount` passed in by the framework to avoid miscounting when multiple steps/jobs run concurrently.
3. **Classify intentionally by error:** the policy only receives `Throwable` and the count; it does not directly know the original item or the read/process/write phase. If rules depend on data, classify in the processor and throw an appropriate business exception; if you need to log item details, use a skip listener.
4. **Fail by default for unrecognized errors:** newly encountered exceptions should be evaluated before being added to the whitelist.

## 5. How Do Skip, Retry, Rollback, and Recovery Differ?

| Mechanism | Meaning | Suitable Errors | Final Behavior |
| --- | --- | --- | --- |
| **Skip** | Drop the faulty item and continue | Clearly invalid input data accepted by the business | Increments skip count; item is not written |
| **Retry** | Retry the failed operation a number of times | Deadlock, temporary timeout, or flaky API | Succeeds after retry or exhausts retries and transitions to configured error handling |
| **Rollback** | Revert uncommitted transaction/chunk on failure | Write error, transaction error | May trigger replay/reprocessing of items in the chunk |
| **Restart** | Resume a FAILED/STOPPED JobInstance from metadata | Job interrupted or step failed | Continues at an appropriate checkpoint; not equivalent to retrying one item |
| **Recovery/quarantine** | Preserve faulty item details for fix/reprocess workflows | Records skipped per policy | Provides an audit trail, root-cause fix, and controlled re-ingestion |

With the configuration in section 3, an `InvalidCustomerException` is not retryable: the step can skip the item immediately if quota remains. A `TransientDataAccessException` is retryable but not skippable; if it does not recover within the retry limit, the step fails. Putting the same exception in both retry and skip requires understanding the exact retry and rollback sequence; test it separately before applying.

Especially in the **write phase**, the writer receives the *entire chunk* rather than a single item. On a skippable write error, Spring Batch may roll back the chunk and switch to scanning/writing items individually to isolate the failing item. Therefore:

- A single write failure can cause the number of writer invocations to spike; do not estimate throughput from chunk size alone.
- Transaction rollback **does not undo** external side effects, such as sending emails, calling payment APIs, or writing files on another system. To use skip/retry safely, you must design idempotency, an outbox, or keyed staging writes.
- If the writer mutates the objects passed to it, caching processor outputs across retries can create invalid state. Only use `processorNonTransactional()` when you have proven the output can be safely reused after rollback.

```mermaid
flowchart TD
    E["Exception thrown"] --> D{"Is exception retryable?"}
    D -->|Yes| T["Retry per retry policy"]
    T -->|Success| OK["Continue processing/commit"]
    T -->|Retries exhausted| S{"Is exception skippable & quota left?"}
    D -->|No| S
    S -->|Yes| Q["Skip item, record for recovery"]
    S -->|No| FAIL["Step FAILED / consider restart"]
```

This flowchart illustrates the **policy design mindset**; the exact execution path depends on the error phase and Spring Batch's transaction/rollback handling.

## 6. Recording Skipped Records with `SkipListener`

If dropping records is accepted, the system must be able to answer: **which record was rejected, why, which job did it belong to, and where is it waiting to be handled?**

Spring Batch provides `SkipListener<I, O>` with three callbacks:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.SkipListener;
import org.springframework.stereotype.Component;

@Component
public class CustomerSkipListener implements SkipListener<String, String> {
    private static final Logger log =
            LoggerFactory.getLogger(CustomerSkipListener.class);

    @Override
    public void onSkipInRead(Throwable error) {
        // No item available because the reader did not read successfully.
        log.warn("SKIP_READ cause={}",
                error.getClass().getSimpleName());
    }

    @Override
    public void onSkipInProcess(String item, Throwable error) {
        log.warn("SKIP_PROCESS cause={}",
                error.getClass().getSimpleName());
        // In production, save a safe identifier + error code to quarantine.
    }

    @Override
    public void onSkipInWrite(String item, Throwable error) {
        log.warn("SKIP_WRITE cause={}",
                error.getClass().getSimpleName());
    }
}
```

Register the listener in the step configuration:

```java
.faultTolerant()
.skip(FlatFileParseException.class)
.skip(InvalidCustomerException.class)
.skipLimit(10)
.listener(customerSkipListener)
.build();
```

Here `customerSkipListener` is an injected bean matching the data types of the reader/processor/writer. The snippet above is a continuation of building the step, not a standalone configuration. The listener logs only the **error type**, avoiding putting PII or full customer records into logs.

Unlike `ItemReadListener.onReadError` or `ItemWriteListener.onWriteError`, an **error occurrence** might be retried and succeed; **`onSkip...`** indicates the item has definitively been skipped. Spring Batch designs skip callbacks to support recording near commit time, but rollbacks, crashes, or event replays still require **idempotent** audit persistence.

A quarantine table can contain:

| Field | Meaning |
| --- | --- |
| `source_id`, `source_offset` or `record_key` | Stable source record identifier |
| `job_instance_id`, `step_name` | Identifies the run/step |
| `error_code`, `error_phase` | Error classification and read/process/write phase |
| `event_time`, `attempt` | Supports observability and reprocessing |
| `payload_ref` | Path to a protected data store to look up the original record, avoiding logging sensitive data |
| `recovery_status` | `NEW`, `FIXED`, `REPLAYED`, `REJECTED` |

When writing audits to a database, consider using the **same transaction** as business operations for tasks requiring consistency, or an outbox architecture capable of replay. Define a unique key on the record identifier and processing context to avoid duplicating quarantine rows on restart.

## 7. Monitoring Skip Counts and Ensuring Data Quality

At the end of a `StepExecution`, Spring Batch provides useful counters:

```java
long readSkipped = stepExecution.getReadSkipCount();
long processSkipped = stepExecution.getProcessSkipCount();
long writeSkipped = stepExecution.getWriteSkipCount();
long allSkipped = stepExecution.getSkipCount();
long filtered = stepExecution.getFilterCount();
long rollbacks = stepExecution.getRollbackCount();
```

These counters support monitoring and investigation; `filterCount` is not included in `skipCount`. Depending on the version, counts may be `long` or `int`; the example assigns to `long` for safe reading.

Monitoring absolute error counts alone is not enough. For jobs whose daily volume varies, you should have:

- **Absolute threshold:** for example, `skipLimit=10` for a sensitive step.
- **Percentage threshold:** for example, if more than 0.1% of items are rejected, do not publish data; computed from a consistently defined denominator (e.g., total source records processed).
- **Per-error-type threshold:** a minor data error may be acceptable, but a primary-key consistency failure must halt immediately even on a single item.

Hypothetical monitoring example:

| Metric | Baseline | Current Run | Action |
| --- | ---: | ---: | --- |
| Total source records | 1,000,000 | 1,000,000 | Verify completeness |
| Skips due to format | 120 | 1,200 | 10x spike, investigate upstream |
| Skips due to validation | 30 | 80 | Evaluate data errors |
| DB retries | 2 | 1,700 | Check connection pool, lock contention |
| Skip rate | 0.015% | 0.128% | Block publish step if max threshold is 0.1% |

The numbers above are illustrative data only. `SkipPolicy.shouldSkip` only receives the exception and skip count—it **does not have a denominator** to compute a job-wide ratio. To gate publishing by percentage, use a **dedicated quality-check step** after import that reads the recorded metrics and marks a failure when the threshold is exceeded.

## 8. Skip Policy in Large Workloads, Multi-Threaded Steps, and Partitioning

The Spring Batch scaling module must treat skip as part of the scaling strategy:

| Model | Monitoring Boundary | Key Considerations |
| --- | --- | --- |
| Sequential step | One `StepExecution` | Skip limit applies directly per step |
| Multi-threaded step | One step, multiple threads/chunks | Policy must be stateless; never track quota in unsynchronized mutable fields; reader/writer must be thread-safe |
| Parallel flows (`split`) | Each branch has its own steps | One branch completing with skips does not mean all branches are valid; the join step must check output quality |
| Partitioning | Each partition typically has its own `StepExecution` | If each worker allows 10 skips, the total can exceed the business quota; metrics must be aggregated in the manager/validation step |
| Remote chunking/partitioning | Cross-process | Requires item identifiers, duplicate-handling protocol, centralized audit, and job-wide statistics |

A common pitfall: `skipLimit(10)` **does not automatically mean at most 10 faulty records across the entire distributed job**. The limit is enforced per step execution unit; when splitting data across multiple partitions/workers, you must aggregate to enforce the overall business limit.

Skip can also distort performance evaluations. A job that runs "faster" because it skips too many records is not scaling effectively. Monitor **successfully written record throughput**, skip rate, retries, rollbacks, and quarantine backlog together.

## 9. Restart and Replaying Skipped Data

**Restarting a failed JobInstance** and **replaying skipped items** are two distinct operations:

1. **Restart:** Spring Batch uses `JobRepository`, `StepExecution` state, and reader/writer checkpoints to resume according to the restart mechanism. If a step completed with skipped items, it can still be marked `COMPLETED`; restarting does not automatically reprocess previously skipped items.
2. **Replaying skipped data:** a separate job reads from the quarantine source after the data is fixed, re-applies validation, and writes output using idempotent keys. A deduplication policy is needed for items that already succeeded in the earlier run.
3. **Full rerun:** creating a new JobInstance can reprocess all data. You must control side effects and record identifiers; changing JobParameters does not resume an old checkpoint.

When crashing mid-chunk, uncommitted items may be re-read or recomputed. If the system triggers side effects outside the database in the processor or writer, reprocessing can produce duplicate outcomes. Design writes with unique constraints, upserts, or an outbox; monitor the reader's actual checkpoint position.

Do not keep a set of skipped IDs solely in RAM and treat it as recovery data: a restart or worker moving to another machine will lose it.

## 10. Common Configuration Issues and Troubleshooting

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| Invalid data still makes the step FAILED | Thrown exception does not match skipped class, or quota exhausted | Check root cause, wrapper exception type, and skip counts |
| Job `COMPLETED` but severely missing data | Skip too broad such as `Exception.class`, threshold too high | Narrow the whitelist; add quality-rate checks before publishing |
| Configured `skipLimit(10)` but custom policy skips more | `skipPolicy(...)` replaces the default limit policy | Enforce the quota inside the custom policy, including the probe case |
| Writer invoked many times | Write errors cause rollback and chunk re-scanning | Monitor rollbacks/transactions; make writer idempotent; pinpoint item-level errors |
| Same error occurs thousands of times without progress | Reader cannot advance past the faulty record, or systemic source error | Fix reader/source; distinguish fatal errors from single-record errors |
| Quarantine contains many duplicate records | Restart, rollback, or audit write lacks an identifier key | Use an idempotency key and appropriate transaction/outbox |
| Worker partitions all succeed but total skips exceed SLA | Quota applies per `StepExecution` | Aggregate job-wide skips and validate after joining |

## 11. Practice: Designing and Verifying a Skip Policy

**Exercise A — Error classification.** With a dataset of 1,000 records, create 4 malformed CSV lines, 3 invalid email lines, and simulate a DB connection error. Configure `skipLimit(10)`, skip the two data error types, and retry the DB error. Expect faulty data records to be skipped (if the reader can advance) and DB errors retried; if the DB does not recover, the step fails.

**Exercise B — Quota exhaustion.** Create 11 malformed records with a skip limit of 10. Verify the step fails on the 11th skippable error; read metadata to confirm total accepted skips and failure reason.

**Exercise C — Custom policy.** Replace `.skip(...).skipLimit(...)` with a `SkipPolicy` with a limit of 5. Test three cases yourself: an exception not on the whitelist, `skipCount < 0`, and `skipCount == 5`. Ensure the policy has no side effects.

**Exercise D — Recovery.** Write the identifier + error code of skipped items to quarantine with a unique key; fix the data and run the replay job. Run replay a second time and verify no duplicate output records are created.

**Exercise E — Scale.** Split the data into 4 partitions, allowing 5 skips per partition. If the job-wide quota is 5, demonstrate why the local configuration does not meet the SLA and add a total-check step after the partitions finish.

### Pre-Production Checklist

- [ ] Skippable exception list is reviewed for business impact.
- [ ] Infrastructure, security, and data-inconsistency errors always have proper fail/retry paths.
- [ ] Job-wide skip limits and error rates have a designated owner.
- [ ] `SkipPolicy` is stateless, handles `skipCount < 0`, and has no side effects.
- [ ] Dropped data has audit/quarantine tracking and a replay plan.
- [ ] Reader/writer and idempotency are tested under rollback, restart, multithreading, and partitioning.
- [ ] Dashboards display read/process/write skips, retries, rollbacks, successful write throughput, and recovery backlog.

## 12. Official Documentation

- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Intercepting Step Execution, SkipListener](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/intercepting-execution.html)
- [Spring Batch 5.2 — FaultTolerantStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.1/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html)
- [Spring Batch 6 — SkipPolicy API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/skip/SkipPolicy.html)
- [Spring Batch 6 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html)

> **Version note:** Builder code in this lesson uses Spring Batch **5.2.x** with `chunk(size, transactionManager)`. Spring Batch 6 changes builder APIs and several item infrastructure packages; consult the corresponding documentation before copying code into a Spring Batch 6 project.

**Key takeaway:** Skip is a decision about the **acceptability of output data**, not just a trick to keep a job from failing. A sound skip policy must distinguish data errors from system errors, enforce explicit quotas, record sufficient recovery trails, and be verified under retry, rollback, restart, and parallel execution.
