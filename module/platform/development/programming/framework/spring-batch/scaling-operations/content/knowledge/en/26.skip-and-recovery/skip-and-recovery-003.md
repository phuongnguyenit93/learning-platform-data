# Skip Limit and Safety Bounds in Spring Batch

> **Chapter:** Skip and Recovery
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing. This lesson covers **limiting skippable errors**, how to avoid silent data loss, and how to stay safe during retries, restarts, or concurrent worker execution.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how `skipLimit` works for read (`read`), process (`process`), and write (`write`) errors within a `StepExecution`.
2. Distinguish **skip**, **retry**, **filter**, and **rollback**; identify why an error must not automatically be allowed to skip.
3. Configure `faultTolerant()`, `skip(...)`, `noSkip(...)`, `skipLimit(...)`, and `SkipListener` using the Spring Batch 5.x API.
4. Set safety bounds based on business risk, error rate, partitions, job-wide totals, and restarts.
5. Design boundary tests for skip limits, source–destination item reconciliation, and an incident runbook when a worker exceeds its threshold.

## 1. What Is Skip, and Why Is a Limit Necessary?

In chunk-oriented processing, not every error requires stopping the entire job. For example, a file contains 100,000 customer records, but three lines have malformed dates of birth. If the business contract allows **isolating faulty records for later inspection**, the job can skip those lines and continue with the rest.

That is **skip**: Spring Batch accepts an exception configured as *skippable* and drops the corresponding item according to the step's fault-handling mechanism. However, skipping an item still means that item **did not achieve its expected business outcome**. Skip cannot be treated as "fixing the error."

Without a safety threshold, a schema change or configuration bug could cause **every item to be skipped** while the job keeps running. `skipLimit` is the guardrail that **stops the step when the number of skips exceeds an acceptable level**.

~~~mermaid
flowchart TD
    A["Read / process / write item"] --> B{"Error occurred?"}
    B -- "No" --> C["Continue chunk"]
    B -- "Yes" --> D{"Is exception skippable?"}
    D -- "No" --> F["Step failure or configured retry branch"]
    D -- "Yes" --> E{"Skip budget remaining?"}
    E -- "Yes" --> G["Drop faulty item<br/>increment appropriate skip counter"]
    E -- "Exhausted" --> H["Limit exceeded → step FAILED"]
    G --> C
~~~

This diagram is a conceptual model; at runtime, **retry**, transaction rollback, and item-isolation logic in the writer may occur before concluding with a skip. Do not assume an exception always jumps straight to skip.

### When Is Skip Appropriate?

| Scenario | Consider Skip? | Conditions |
| --- | --- | --- |
| A malformed CSV line where the raw record can be saved for fixing | Yes | Faulty data is quarantined with a reason and a reprocessing plan |
| Invalid email in a non-mandatory marketing record | Possibly | Data contract allows it, with thresholds and reconciliation |
| Formatting error in a mandatory financial field | Usually **no** | May need to halt to avoid incomplete financial results |
| Database loses connection for a few seconds | Usually **retry**, not skip | Infrastructure issue can affect the whole batch, not an isolated item |
| Unexpected unique constraint or wrong DB schema | Usually **fail/investigate** | May indicate a design bug, duplicates, or inconsistent data |
| Programming bug `NullPointerException` | **No** by default | Never mask code bugs with broad skip rules |
| Sending payment with unclear success/failure state | **Do not auto-skip** | Requires status confirmation from the receiving system and idempotency |

**Rule:** Only skip exceptions **explicitly identified as item-level errors** that can be explained, recorded, and compensated later. Infrastructure or system errors require separate policies; do not use skip just to turn a job "green."

## 2. What Does `skipLimit` Count?

A `StepExecution` has three important counters:

- `readSkipCount`: number of items/read errors accepted as skipped during reading.
- `processSkipCount`: number of faulty items skipped in `ItemProcessor`.
- `writeSkipCount`: number of items skipped due to errors in `ItemWriter`.

The step-level skip total is exposed via `StepExecution.getSkipCount()`, conceptually:

~~~text
skipCount = readSkipCount + processSkipCount + writeSkipCount
~~~

**`skipLimit(10)` allows at most 10 accepted skips in one step execution; the 11th skip prevents the step from continuing under that skip policy.** This limit is **not** 10 read errors plus 10 process errors plus 10 write errors.

Example:

| Point in Time | readSkipCount | processSkipCount | writeSkipCount | Total | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| After chunk 1 | 1 | 2 | 0 | 3 | Budget remaining |
| After chunk 2 | 1 | 6 | 1 | 8 | Budget remaining |
| After chunk 3 | 2 | 7 | 1 | 10 | Still within allowed threshold |
| Next skippable item error | 2 | 8 (attempted) | 1 | 11 (attempted) | **Threshold exceeded → failed** |

The skip that exceeds the limit is not accepted as a successful skip for the job to continue; the exact counter values and how the exception is recorded at failure time depend on the transaction flow and implementation. What matters is that **no further items can be handled by the skip mechanism** once the budget is exhausted.

### What Does Not Count Against `skipLimit`

| Counter or Event | Consumes Skip Budget? | Notes |
| --- | --- | --- |
| Processor returns `null` per filter rules | **No** | Increments `filterCount`; this is intentional filtering, not an exception |
| A transient error is retried and succeeds | **Does not create a skip** | May increment retry/rollback-related metrics depending on phase |
| Transaction rolls back, item is reprocessed and succeeds | **Not by default** | Rollback count is not the same as skip count |
| Writer succeeds but `ON CONFLICT DO NOTHING` inserts nothing | **No** | That is SQL/writer logic, not a framework skip |
| Exception not in the skippable group | **Not skipped** | Step may fail even with plenty of budget left |
| Accepted skip in read/process/write | **Yes** | Shares the same `StepExecution` budget |

`skipLimit(0)` is a valid choice when the business **does not allow skipping any items**. Do not replace a fail-fast rule with a huge threshold just to prevent the job from stopping.

## 3. How Do Skip, Filter, Retry, and Recovery Differ?

### Filter: Item Outside the Output Scope

`ItemProcessor.process(item)` returning `null` is a **filter**. For example, dropping cancelled orders per known rules. Filtering can be normal business logic, not a data error.

~~~java
@Override
public OutputOrder process(InputOrder item) {
    if ("CANCELLED".equals(item.status())) {
        return null; // Filter: does not consume skip limit.
    }
    return transform(item);
}
~~~

### Retry: Retrying Potentially Transient Errors

Retry fits transient errors such as recoverable timeouts. When retry succeeds, the item does not need to be skipped. When retries are exhausted, the exception continues to be handled by the active policy: it may fail or be skipped **if the error type and limit allow**. Do not assume every retryable error should also be skippable.

### Skip: Accepting Removal of a Faulty Item from Output

For example, `InvalidOrderRecordException` for an invalid data field. Within the allowed limit, the step continues with other items; the faulty item requires an audit/quarantine/reprocess path.

### Rollback: Reverting Uncommitted Transactions

A writer exception can roll back the entire chunk before the framework pinpoints the failing item. A chunk rollback **does not** mean every item in the chunk is skipped. Valid items may be re-attempted for writing; the writer must be designed to handle transactions and retry/replay properly.

~~~text
Exception
    ├─ Not retryable/skippable → may fail step
    ├─ Retryable → retry within limit
    │     ├─ Succeeds → item not skipped
    │     └─ Retries exhausted → evaluate skip/fail policy
    └─ Skippable and budget left → skip appropriate item
              └─ Record/audit and continue
~~~

This is a simplified decision model; the exact retry/skip order in each phase depends on the fault-tolerant step configuration, exception type, and transaction state.

## 4. Configuring `skipLimit` in Spring Batch 5.x

Suppose a reader reads a CSV file, a processor validates data, and a writer writes to a database. Only two error types are allowed to be skipped:

1. `FlatFileParseException`: an input line cannot be parsed.
2. `InvalidOrderRecordException`: an item violates defined data validation rules.

Configuration example:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.file.FlatFileParseException;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step importOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputOrder> reader,
        ItemProcessor<InputOrder, OutputOrder> processor,
        ItemWriter<OutputOrder> writer,
        SkipListener<InputOrder, OutputOrder> skipListener) {

    return new StepBuilder("importOrdersStep", jobRepository)
            .<InputOrder, OutputOrder>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .skip(FlatFileParseException.class)
            .skip(InvalidOrderRecordException.class)
            .noSkip(IllegalStateException.class)
            .skipLimit(10)
            .listener(skipListener)
            .build();
}
~~~

`InputOrder`, `OutputOrder`, and `InvalidOrderRecordException` are project-defined types. `SkipListener` belongs to `org.springframework.batch.core.SkipListener`; the example omits `@Configuration` and Spring bean annotation imports.

Configuration breakdown:

- `faultTolerant()` enables the builder supporting retry/skip for a chunk step.
- `skip(...)` specifies the **exception types** eligible for skipping.
- `noSkip(...)` specifies exceptions that **must not be skipped**, even if a superclass is configured as skippable; use this for fail-fast cases.
- `skipLimit(10)` is the **combined threshold** of read/process/write skips for that step execution.
- `listener(skipListener)` allows observing skipped items for audit/quarantine.

**Do not carelessly configure `skip(Exception.class)` or `skip(Throwable.class)`.** Doing so can turn runtime errors, database failures, programming bugs, and critical faults into skipped items. Create dedicated validation exceptions and allow skips **from an explicit allowlist**.

### Dedicated Business Exception Example

~~~java
public class InvalidOrderRecordException extends RuntimeException {
    public InvalidOrderRecordException(String message) {
        super(message);
    }
}
~~~

The processor can throw this exception for isolatable input errors, while other exceptions still fail the step or route to a dedicated retry branch:

~~~java
public OutputOrder process(InputOrder input) {
    if (input.orderCode() == null || input.orderCode().isBlank()) {
        throw new InvalidOrderRecordException(
                "Missing order code for source record " + input.sourceId());
    }
    return mapToOutput(input);
}
~~~

Avoid putting PII or sensitive data in exception messages; source IDs can be hashed or replaced with safe reference codes per logging policy.

## 5. Combining Retry and Skip Without Masking Outages

When transient fault tolerance is needed, configure retry for the designated error group:

~~~java
.faultTolerant()
.retry(TransientDataAccessException.class)
.retryLimit(3)
.skip(InvalidOrderRecordException.class)
.skip(FlatFileParseException.class)
.skipLimit(10)
~~~

This is an **additional builder snippet**; `TransientDataAccessException` is from Spring DAO. It expresses the strategy:

- Validation/parse errors belong to the skippable group, avoiding **pointless retries** when the input has not changed.
- Transient database errors get a chance to retry.
- When transient retries still fail and are not in `skip(...)`, **do not automatically drop the item**; the step should stop so operations can address the infrastructure issue.

`retryLimit(3)` applies under Spring Batch's retry mechanism (including the initial attempt in standard API semantics); when writing tests, verify actual method invocation counts on your specific version rather than guessing from the parameter name.

### Why Is Write Skip More Complex Than Process Skip?

If the processor throws a validation exception for a known item, the framework can identify the offending item fairly directly. But when the writer receives an entire chunk and throws an exception, it does not always indicate **which item** failed.

For example, a chunk has 100 items; the batch `INSERT` writer fails due to a unique constraint. The fault-tolerant infrastructure may roll back and re-attempt writes in a way that isolates the failing item, depending on transaction and writer capabilities. Valid items in the chunk may be processed multiple times before committing.

This leads to several requirements:

- The processor must not produce non-rollbackable side effects; reprocessing an item must be safe.
- The writer must be safe to re-invoke and respect transaction boundaries.
- Do not broadly `skip(DataIntegrityViolationException.class)`: a constraint failure may indicate a bug, bad input, or a business conflict that must be resolved.
- If the writer calls an HTTP/API endpoint or message broker outside the transaction, it must have an **idempotency key** and external state reconciliation.

## 6. `skipLimit` Is a `StepExecution` Budget, Not Job-Wide

This is especially critical in **SPRING_BATCH_SCALING_OPERATIONS** when scaling from a single step to multiple partitions.

With partitioning, a manager step may spawn 8 worker `StepExecution` instances. Suppose each worker step is configured with:

~~~java
.faultTolerant().skip(InvalidOrderRecordException.class).skipLimit(10)
~~~

Each worker has its own **skip counter and step policy** for that execution. If all eight workers use up their 10 skips, the overall job could accumulate up to **80 faulty records skipped across those executions**, even though each worker remained within its limit.

| Partition | read skip | process skip | write skip | Total worker skips | Hit limit of 10? |
| --- | ---: | ---: | ---: | ---: | --- |
| `range-0000` | 1 | 9 | 0 | 10 | Yes |
| `range-0001` | 0 | 5 | 0 | 5 | No |
| `range-0002` | 0 | 10 | 0 | 10 | Yes |
| `range-0003` | 2 | 4 | 1 | 7 | No |
| **Sum of four workers** | **3** | **28** | **1** | **32** | No "job-wide limit of 10" |

**There is no default `skipLimit` spanning the sum of all workers in the same job.** With parallel steps, you must also distinguish each step's budget. In remote partitioning, workers in separate JVMs still carry `StepExecution`-level budgets; a broker does not automatically enforce global business error thresholds.

### Example Business Requirement: "At Most 15 Faulty Items Job-Wide"

If the business allows at most 15 bad items across the entire dataset, setting `skipLimit(15)` on each worker is **not sufficient**. Several strategies exist:

1. **Pre-partition validation step:** Scan and classify the input; only launch the main load if total errors are within bounds. Fits when the input snapshot/manifest is fixed and fail-fast is needed.
2. **Shared quarantine/ledger table:** Each faulty item has a business key and specific error code; count total **unique faulty items**, not just raw callbacks.
3. **Global limit coordinator:** Use a durable store with atomic check-and-increment quota operations to block exceeding the threshold before accepting a skip; must handle consistency with rollbacks and workers dying mid-transaction.
4. **Post-run reconciliation:** After workers finish, if total errors exceed the threshold, **mark the job/audit step failed** and block publishing data downstream. Only suitable if intermediate results are isolated, since data may already be written before checking.

Do not use a `static AtomicInteger` variable in the manager as a global error threshold: it is not reliable across multiple JVMs, crashes/restarts, or jobs running across multiple pods.

### Error Rate Matters Too

An absolute skip limit treats a 50-item partition and a 5-million-item partition asymmetrically.

Example:

~~~text
Partition A: 10 skips / 50 items        = 20% error rate
Partition B: 10 skips / 5,000,000 items = 0.0002% error rate
~~~

With the same skip count, data quality differs dramatically. A safe policy can combine both an **absolute cap** and a **percentage**, for example "at most 10 errors/worker, at most 100 job-wide errors, and final error rate ≤ 0.1%" (these numbers are **illustrative**, not default recommendations).

Note that the ratio needs a **well-defined business denominator**: total input records in the snapshot, total eligible records, or total items returned by the reader? `readCount` may exclude lines that failed right during reading; therefore do not arbitrarily compute percentages from `readCount` while ignoring `readSkipCount` and filters.

## 7. Custom `SkipPolicy`: When the Rule Is More Than a Number

Spring Batch lets you replace how item skipping is decided via `SkipPolicy`. A policy can classify exceptions and inspect the skip count.

~~~java
import org.springframework.batch.core.step.skip.SkipPolicy;
import org.springframework.batch.item.file.FlatFileParseException;

public final class StrictInputSkipPolicy implements SkipPolicy {
    private final long limit;

    public StrictInputSkipPolicy(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must not be negative");
        }
        this.limit = limit;
    }

    @Override
    public boolean shouldSkip(Throwable failure, long skipCount) {
        boolean eligible =
                failure instanceof InvalidOrderRecordException
                || failure instanceof FlatFileParseException;

        if (!eligible) {
            return false; // System error not in the allowlist.
        }

        // Framework may pass a negative skipCount when probing classification
        // without deciding to accept an actual skip yet.
        if (skipCount < 0) {
            return true;
        }

        return skipCount < limit; // A skip exceeding the limit is rejected.
    }
}
~~~

With this strategy, replace `skip(...)`/`skipLimit(...)` with:

~~~java
.faultTolerant()
.skipPolicy(new StrictInputSkipPolicy(10))
~~~

This is a **replacement** example; no additional `skipLimit(10)` is required alongside a custom policy. When using a custom policy, thoroughly test all limit conditions and exception classifications yourself; do not assume two limit mechanisms combine additively as expected.

**Caution:** `SkipPolicy.shouldSkip(...)` decides skipping based on the exception and the skip count supplied by the framework; it does not inherently provide a **job-wide error rate**, unique business record counts, or distributed transactions. A percentage-based or job-wide policy requires designing a reliable counting source and testing concurrency/restarts. For simple cases, prefer the `skip(...).skipLimit(...)` builder because it is easier to understand and operate.

## 8. Recording Skipped Items: `SkipListener` and Quarantine

A step that "completes while skipping 9 items" is only acceptable if the system can **answer what those nine items were, why they failed, and who will handle them**.

Spring Batch provides `SkipListener<I,O>` with these callbacks:

~~~java
public interface SkipListener<I, O> {
    void onSkipInRead(Throwable t);
    void onSkipInProcess(I item, Throwable t);
    void onSkipInWrite(O item, Throwable t);
}
~~~

Example listener logging technical identifiers:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.SkipListener;

public final class OrderSkipLogger
        implements SkipListener<InputOrder, OutputOrder> {

    private static final Logger log =
            LoggerFactory.getLogger(OrderSkipLogger.class);

    @Override
    public void onSkipInRead(Throwable failure) {
        // An item object may not exist when the reader fails to parse.
        log.warn("Read skip: type={}",
                failure.getClass().getSimpleName());
    }

    @Override
    public void onSkipInProcess(InputOrder item, Throwable failure) {
        log.warn("Process skip: sourceId={} type={}",
                item.sourceId(),
                failure.getClass().getSimpleName());
    }

    @Override
    public void onSkipInWrite(OutputOrder item, Throwable failure) {
        log.warn("Write skip: sourceId={} type={}",
                item.sourceId(),
                failure.getClass().getSimpleName());
    }
}
~~~

`InputOrder` and `OutputOrder` are illustrative types with `sourceId()`; replace them with your actual models. Logs are not a **durable quarantine store**. If errors need fixing and reprocessing, store the source/raw payload or a safe reference in a dedicated store.

### What Does a Reliable Audit/Quarantine Store Need?

| Field | Role |
| --- | --- |
| JobInstance/JobExecution/StepExecution or partition key | Trace the run and scope |
| Business/source ID (or file + line number) | Identify the **unique faulty item** |
| Error type / validation code | Categorize for remediation |
| Input version/snapshot | Avoid fixing the wrong data version |
| Remediation status | New, triaged, fixed, replayed, rejected |
| Timestamp and processing version | Auditing and SLA tracking |

If the same item can be encountered again on rollback/restart, the quarantine record should have a **unique key / idempotency key** so duplicate error rows are not created. Invoking the callback within the transaction lifecycle does not mean writes to external HTTP services or queues will roll back. Prefer persisting audits via an appropriate transaction or an outbox with safe replay.

For CSV read errors, the reader cannot necessarily construct an `InputOrder`. You can store the file ID, line number, and error code from `FlatFileParseException` in a way that **does not expose sensitive content**; do not blindly log the entire raw line.

## 9. Safety Limits: Not Just `skipLimit`

A production policy needs several additional "guardrails."

### 9.1. Allowlist of Skippable Error Types

Do not skip infrastructure exceptions, schema errors, security errors, balance/financial errors, or core business-invariant violations. Use exceptions that clearly separate a **bad record** from a **system failure**.

### 9.2. Absolute and Percentage Limits

Cap maximums by:

- **Per worker `StepExecution`:** `skipLimit`.
- **Per dataset / `JobInstance`:** audit table or validation/reconciliation step.
- **Per critical business category:** for example, "never skip any mandatory payment transaction," even if overall errors are tiny.
- **Rate per segment:** tenant, file type, transaction date, data region; avoid letting concentrated errors in one partition get masked by the job-wide average.

### 9.3. Data Publishing Boundary

If post-processed output can be consumed immediately by downstream systems, post-run skip-limit checks **cannot undo side effects that already occurred**. For critical pipelines, consider writing to staging, checking total errors and data quality, and then **publishing in a separate step**.

### 9.4. Monitoring Consecutive Errors

A streak of 20 consecutive faulty items is more likely an input format change than 20 independent cases. `skipLimit` does not natively track **consecutive errors**. If needed, implement a guardrail in validation/reading or a supplementary policy with safely managed state, tested across rollback/restart and partitioning.

### 9.5. Do Not Automatically "Skip Until the Dashboard Is Green"

Thresholds should be approved based on **the cost of losing an item** and remediation capability. A job with `BatchStatus.COMPLETED` that dropped 100 critical items is not necessarily a successful business outcome.

## 10. Skip Limits Under Partitioning, Retry, and Restart

In a partitioned step, each worker has its own `StepExecution` and `ExecutionContext`. When one worker fails for exceeding its skip limit, other workers may have already committed many chunks or even reached `COMPLETED`.

~~~mermaid
flowchart TD
    M["Manager PartitionStep"] --> A["Worker A: 2 skips<br/>COMPLETED"]
    M --> B["Worker B: 11th candidate skip<br/>FAILED"]
    M --> C["Worker C: 0 skips<br/>COMPLETED"]
    A --> R[("JobRepository")]
    B --> R
    C --> R
    R --> D["Restart same JobInstance<br/>after fixing the error"]
    D --> E["Splitter selects workers to rerun"]
    E --> F["Worker B: appropriate checkpoint/context"]
~~~

**Key points to remember on restart:**

1. History and skip counters from prior `StepExecution` records remain valuable for auditing; a restart may create new `StepExecution` records for the work that needs rerunning.
2. Do not assume a `skipLimit` configured on a worker creates a **cumulative error budget for the entire `JobInstance` across all attempts**. If the business has an across-attempts budget, use an explicitly designed ledger/centralized rule.
3. Partition key → input range mapping must be stable; if the plan changes, checkpoints and skip reconciliation may point to different slices of work.
4. Partitions that already reached `COMPLETED` normally do not rerun under standard restart policies. Incomplete partitions are selected using metadata and configuration.
5. Quarantine records must tolerate replay; do not sum audit callbacks across multiple runs and treat that as the count of **unique faulty items** without deduplication.
6. If skipping dropped important business items, after fixing the data you may need a **controlled replay job**; restarting the old job does not automatically reprocess items that were skipped in `COMPLETED` partitions.

### Example Requiring Special Vigilance

The first run has four partitions, each worker with `skipLimit(5)`. Workers A and B reach `COMPLETED` after skipping 10 items total; worker C fails for exceeding the limit, and worker D finishes with zero errors. After fixing C's data and restarting, the splitter may rerun only C. **The ten items skipped in A/B will not automatically be reprocessed** just because the job was restarted. You need an error-list management process and a separate replay for those items.

## 11. Measuring Bottlenecks and Performance Impact

Skipping is not free. As error rates rise:

- Parsing/validation exceptions and stack traces can consume CPU.
- Excessive logging can create I/O overhead and increase storage costs.
- Write skips can trigger chunk rollbacks/retries, increasing write latency and transaction counts.
- Many workers failing simultaneously can cause an "exception storm," pressuring log pipelines, databases, and audit/quarantine stores.
- Metadata repositories and monitors must read counters across many `StepExecution` records.

### Metrics to Monitor

| Scope | Metric | Helps Answer |
| --- | --- | --- |
| Worker | `readSkipCount`, `processSkipCount`, `writeSkipCount` | In which phase are errors occurring? |
| Worker | `skipCount`, budget utilization (%) | Is it close to exceeding `skipLimit`? |
| Worker | `readCount`, `writeCount`, `filterCount`, `rollbackCount` | Are data throughput and transactions stable? |
| Manager/job | Count of `FAILED`/`COMPLETED` partitions and total skips | What is the quality of the whole workload? |
| Source/target | Unique business keys, quarantined items, missing/duplicates | Is the data accurate? |
| Infrastructure | CPU, DB connection pool, transaction latency, log throughput | Do errors become a bottleneck when scaling? |

Do not use `writeCount` to infer new rows in the database if the writer performs upserts/no-ops. Do not sum `skipCount` across all attempts to conclude the number of unique faulty records without deduplicating.

### One Technical Threshold and One Business Threshold

Operational example (**illustrative** numbers):

- `skipLimit(10)` per worker: stop a slice early if too much data is corrupt.
- Alert when a worker reaches ≥ 5 skips to investigate before hitting the ceiling.
- End-of-job reconciliation step: accept only ≤ 20 **unique faulty business keys** in the snapshot and rate ≤ 0.05%.
- If exceeded, block the publish step or mark job quality as failed even if individual workers reached `COMPLETED`.

You must decide where metrics are stored and how **concurrency across workers** is handled, especially with remote partitioning. Do not rely solely on delayed metrics or an `AtomicInteger` in a single JVM to make transactional decisions.

## 12. Testing at Boundaries and Under Real Failure Scenarios

### 12.1. Testing the Exact `skipLimit` Boundary

With `skipLimit(3)` and items throwing `InvalidOrderRecordException`:

| Skippable Faulty Items | Expected |
| ---: | --- |
| 0 | Step processes normally |
| 1 | Skip accepted |
| 2 | Skip accepted |
| 3 | Still accepted, right at the threshold |
| 4 | Step fails for **exceeding the threshold** |

Also test a **non-skippable exception on the very first item**: the step must fail immediately per policy even with three skips remaining in budget. If the processor returns `null` for 20 valid items to be filtered, `filterCount` increases without consuming skip limit.

### 12.2. Integration Test Skeleton with `JobLauncherTestUtils`

~~~java
@SpringBatchTest
@SpringJUnitConfig(classes = ImportOrdersTestConfig.class)
class SkipLimitIntegrationTest {

    @Autowired
    private JobLauncherTestUtils jobLauncherTestUtils;

    @Test
    void fourthSkipCausesStepFailed() throws Exception {
        // Fixture: a fixed input snapshot containing four items
        // that throw InvalidOrderRecordException;
        // test job uses skipLimit(3).
        JobParameters params = new JobParametersBuilder()
                .addString("testRunId", "skip-limit-004")
                .toJobParameters();

        JobExecution result = jobLauncherTestUtils.launchJob(params);

        assertEquals(BatchStatus.FAILED, result.getStatus());

        // Complete assertions:
        // - verify worker StepExecution is FAILED;
        // - verify skip counters and exception per policy;
        // - reconcile output/quarantine;
        // - ensure the fourth item is not treated as a successful skip.
    }
}
~~~

This is a **test skeleton**; the project must define `ImportOrdersTestConfig`, data fixtures, job, repository, transaction manager, and imports for `org.springframework.batch.test.context.SpringBatchTest`, `JobLauncherTestUtils`, and JUnit 5. Do not treat this snippet as a standalone runnable test without environment setup.

### 12.3. Recommended Test Matrix

| Scenario | What to Prove |
| --- | --- |
| Exactly 10 skips with limit 10 | Does not fail merely for reaching the threshold |
| 11th skip | Step fails; does not continue silently |
| Error outside the allowlist | Fails even while budget remains |
| Processor returns `null` | Increments filter, does not increment skip |
| Transient error retried and succeeds | Does not count as a skip |
| Mixed read/process/write skips | Combined total consumes a single step-level budget |
| Write error rolls back chunk | Valid items are neither lost nor duplicated |
| Two partitions, each worker limit 3 | No default "job-wide limit of 3" |
| Remote message redelivered | Quarantine/idempotency creates no duplicate side effects |
| Worker fails then restarts | Partition identity, checkpoint, and cross-attempt business budget are accurate |
| `COMPLETED` worker that skipped items | Those items are reprocessed only through an intentional path |
| Audit callback fails | Failure policy, transaction behavior, and investigation path are clear |

**Key subtlety:** Tests should not assert only `BatchStatus`. A trustworthy integration test should compare the **set of source business keys**, **written set**, **quarantined set**, and **validly filtered set**, ensuring no item vanishes unaccounted for.

## 13. Runbook When Exceeding Skip Limit in Production

When a partition fails due to exceeding the threshold:

1. **Identify the target:** Record `JobInstance`, `JobExecution`, `StepExecutionId`, partition key, step name, and input snapshot/manifest.
2. **Inspect the root error:** Which exception type, did it occur in read/process/write, and is there a systemic parser/schema/DB failure?
3. **Classify faulty data:** Retrieve business IDs or file/line numbers from the audit store, avoiding logging sensitive data.
4. **Check scope:** Do errors appear in only one partition/tenant or across many workers simultaneously?
5. **Check transactions:** How many chunks committed, how many rolled back, and does the writer have external non-transactional side effects?
6. **Reconcile processed data:** Reconcile by business key, not merely by adding `readCount`/`writeCount`.
7. **Fix the root cause:** Fix data/snapshots properly or fix the parser, code, schema, or infrastructure. Do not raise the limit as a knee-jerk reaction.
8. **Evaluate the budget:** If the business accepts more errors, policy changes must be approved and account for job totals, partitions, and multiple runs.
9. **Controlled restart:** Keep partition key → input and checkpoints stable; verify old workers have truly stopped, especially in remote partitioning.
10. **Post-completion reconciliation:** Verify source–target data, quarantine, duplicates, and transaction totals; publish only when quality standards are met.

### When Should You Stop Instead of Increasing the Limit?

Prefer stopping when errors spike across the board after a deployment, an important financial data category is being dropped, the parser is reading the wrong schema, the writer can produce uncontrolled side effects, or total rejected items have breached quality SLAs. In these situations, changing `skipLimit(10)` to `skipLimit(1000000)` only hides the bug and can worsen the damage.

## 14. Case Study Exercise

**Context:** An import job splits 2 million orders into 8 partitions. Each worker has `skipLimit(10)` and the processor skips `InvalidOrderRecordException`. First run:

- Six partitions reach `COMPLETED`, each skipping 7 items.
- One partition reaches `COMPLETED`, skipping 10 items.
- The last partition exceeds the limit on its 11th faulty item and becomes `FAILED`.
- A downstream system already read committed data from the first seven partitions.

The tech lead says: "The limit is 10, so there are at most 10 bad records across the whole job. Just raise `skipLimit` to 20 and restart."

**Questions:**

1. Why is the claim "only 10 bad records job-wide" wrong?
2. Upon restart, will partitions that are already `COMPLETED` automatically reprocess their skipped items?
3. Why does changing `skipLimit` fail to fix data quality or side effects already published downstream?
4. If the business requires total unique job-wide errors ≤ 20, what needs to be added?
5. At which boundaries would you test to guarantee no silent data loss?

**Answer Guidance:** The limit is **per `StepExecution`**, not job-wide. The seven completed partitions already skipped `6 × 7 + 10 = 52` items, not counting the failed worker. Restart normally selects only incomplete work; items skipped in completed workers are not automatically reprocessed. You need quarantine, reconciliation by business key, a job-wide `JobInstance` cap, and a staging/publish boundary so failing results can be blocked. Test exact limit, over-limit, non-skippable errors, filters, retries, writer rollbacks, restarts, and remote replays.

## References

- [Spring Batch Reference — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): `skip`, `skipLimit`, and configuration examples.
- [Spring Batch Reference — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retry mechanisms for transient errors.
- [Spring Batch Reference — Intercepting Step Execution](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/intercepting-execution.html): listeners and step lifecycle.
- [Spring Batch API — SkipPolicy](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/step/skip/SkipPolicy.html): custom policy for skip decisions.
- [Spring Batch API — SkipListener](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/SkipListener.html): callbacks on read/process/write skips.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, and remote processing.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoint/restart and `StepExecution` semantics.

> **Key Takeaway:** `skipLimit` is a **selective error-tolerance threshold within a single `StepExecution`**. It sums read/process/write skips and **does not** count filters or successful retries. When scaling across multiple partitions or restarts, you must add **job-wide business limits, quarantine, reconciliation, idempotency, and publishing boundaries**; never use broad skips to hide system errors.
