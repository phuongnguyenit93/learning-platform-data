# Skip Count and Retry Count in Spring Batch: Measuring Errors Correctly When Scaling Workloads

A Spring Batch job processing 10 million orders can finish with `BatchStatus.COMPLETED` even though some records were **skipped** under policy. Conversely, a job may finish **without skipping any items** yet have to **retry** thousands of operations due to database deadlocks or transient connection errors. If you monitor only throughput and completion status, those two situations are very hard to distinguish.

The topic **"Skip count and retry count"** in the **Metrics** chapter belongs to the **SPRING_BATCH_SCALING_OPERATIONS** module — scaling Spring Batch using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, ensuring thread safety, handling retries/restarts, and operating large data workloads. This lesson focuses on the **exact semantics of the counters**, how to collect and observe them, and how to make operational decisions without corrupting data.

**Most important takeaway:**

> Spring Batch persists **read/process/write skip** counters in `StepExecution`. However, **there is no corresponding standard `StepExecution.retryCount` field to read persisted retry counts out of the box**. To obtain a meaningful retry count, you must clearly define the *unit of counting*, instrument the retry mechanism in use, and understand transaction, restart, and message redelivery boundaries.

After this lesson, you will be able to:

- Distinguish **skip**, **retry**, **rollback**, **filter**, **failure**, and **redelivery**.
- Read `readSkipCount`, `processSkipCount`, `writeSkipCount`, `skipCount`, and `rollbackCount` on `StepExecution`.
- Design retry telemetry with `RetryListener`/Micrometer without confusing **failed attempts** with **actual retries**.
- Configure a fault-tolerant Step in Spring Batch 5.x with controlled attempt and skip limits.
- Build low-cardinality metrics/alerts for local chunking, partitioning, and remote chunking.
- Write tests that inject transient/permanent errors, rollbacks, and restarts, then reconcile business outputs.

## 1. Distinguishing Six Commonly Confused Events

| Event | Nature | Example | Metric to observe |
| --- | --- | --- | --- |
| **Skip** | Bypassing an item or read error under an allowed policy; the job can continue | Malformed record that cannot be processed | `readSkipCount` / `processSkipCount` / `writeSkipCount` |
| **Retry** | Re-attempting a failed operation that may recover | Database deadlock, transient HTTP 503 | Separately instrumented attempt/retry events |
| **Rollback** | Undoing changes inside the current transaction | Chunk writer throws an exception | `rollbackCount` |
| **Filter** | `ItemProcessor` returns `null` under normal business logic | Excluding an out-of-scope order | `filterCount`, **not a skip** |
| **Terminal failure** | Error that cannot be retried/skipped or exhausts limits | Data corruption, prolonged DB outage | `BatchStatus`, `ExitStatus`, exception |
| **Message redelivery** | Broker re-delivers a message/request that may already have run | Worker commits DB then loses reply/ack | Broker redelivery count + idempotency/reconciliation |

**Most common confusion:** a single error can trigger **retry, rollback, and then skip**, yet these counters do not necessarily increment in a 1:1 ratio.

For example, an item fails transiently twice and succeeds on the third try:

- Number of item processing invocations: 3 in that retry model.
- Failed attempts: 2.
- Actual **retries after the initial attempt**: 2.
- Skipped items: **0**.
- Chunk rollbacks: depends on how Spring Batch wraps transactions/retries and the actual configuration; **do not assume it is 2**.

Therefore, never define `retryCount = rollbackCount` or `retryCount = processSkipCount`.

## 2. Where Does Spring Batch Store Skip Counts?

`StepExecution` provides the relevant fields/counters:

| `StepExecution` API | Meaning | Relationship |
| --- | --- | --- |
| `getReadSkipCount()` | Number of read errors decided as skips | Error occurred during the reader phase |
| `getProcessSkipCount()` | Number of items skipped in the processor phase | After applying policy |
| `getWriteSkipCount()` | Number of items skipped in the writer phase | After applying policy |
| `getSkipCount()` | Total read/process/write skips | Sum of the three skip groups at read time |
| `getFilterCount()` | Number of items filtered by the processor returning `null` | **Not added to skips** |
| `getRollbackCount()` | Number of transaction rollbacks recorded by the Step | **Not a retry count** |
| `getReadCount()` | Number of items recorded by the framework as successfully read per lifecycle | Not always the total physical input count |
| `getWriteCount()` | Number of items recorded by the framework as written via the writer | Does not replace DB or target API reconciliation |
| `getCommitCount()` | Number of commits recorded by the Step | Not the number of processed items |

In a standard chunk-oriented Step model, `StepContribution` tracks the current run's counters; `StepExecution` receives them and `JobRepository` persists metadata according to the lifecycle. You must read the **right `StepExecution` at the right time**; an object mutating in RAM is not equivalent to durably persisted state.

### Total Skip Formula

\[
S_{\text{total}}
=
S_{\text{read}}
+
S_{\text{process}}
+
S_{\text{write}}
\]

Example of a `StepExecution` after a job finishes:

```text
readSkipCount    = 2
processSkipCount = 3
writeSkipCount   = 1
skipCount        = 6
filterCount      = 15
rollbackCount    = 4
```

There are **6 skips** and **15 filters**. Never report "21 failed items" because filtering can be normal business logic. Likewise, never report "4 retries" based on `rollbackCount`.

### Is Skip Count Equal to Unique Business Items?

Not always. For a reader parse error, **no complete item object exists yet** to identify; `readSkipCount` reflects a read-skip event under the reader's contract. In the writer, fault-tolerant Spring Batch may have to roll back and **retry chunks/items to isolate the failing item**; callbacks and retries may occur multiple times. Framework skip counts are processing metrics **per execution and policy**, not automatically the set of unique business keys excluded across all restarts.

To know exact excluded keys, you need a **quarantine/error table** or skip audit with a stable contract, not `getSkipCount()` alone.

## 3. Retry Count: Why Can't It Be Read Directly from StepExecution?

Spring Batch includes fault-tolerance mechanisms to retry read/process/write operations, typically via Spring Retry in compatible versions. However, `StepExecution` **does not have a standard `getRetryCount()` getter alongside `getReadSkipCount()`**.

Spring Retry's `RetryContext` may hold `getRetryCount()` **within a specific retry session**, but that is not a durable aggregated retry count for a `JobInstance`/`StepExecution`:

- A retry context lives for the duration of a single retry operation, not as a mandatory persisted field in `JobRepository`.
- When an item is reprocessed due to a rollback or chunk re-delivery, it may go through a **different retry operation**.
- When a Job restarts, an in-memory counter for a retry operation is typically not preserved as a checkpoint.
- When a worker crashes, events emitted to metrics may already have been recorded while metadata has not committed.
- When a remote message is redelivered, extra **execution attempts** can occur without the Step retry listener knowing.

So before creating a metric, state explicitly **what is being counted**:

| Possible custom metric name | Unit | Interpretation |
| --- | --- | --- |
| `batch_item_attempt_failure_total` | One failed callback attempt | May include terminal failures, **not true retries** |
| `batch_item_retry_attempt_total` | One additional attempt after the first | Accurate only if instrumented where extra attempts begin |
| `batch_retry_operation_total` | One logical retry session/operation opened | Does not reflect how many attempts occurred |
| `batch_retry_exhausted_total` | A retry operation ending because attempts were exhausted | Not automatically equal to a skip |
| `batch_broker_redelivery_total` | One broker request redelivered | Not an item-level retry |
| `batch_business_replay_total` | One business operation executed again | Requires business key/dedupe to define |

**Name metrics after the event actually observed.** A `RetryListener.onError(...)` lets you count **failed attempts**, but you should not name that counter `retry_attempt_total` and claim every count represents a retry that occurred.

## 4. Failure Lifecycle: Retry First, Skip Later If Allowed

```mermaid
flowchart TD
    A["Read/process/write item or chunk"] --> B{"Succeeded?"}
    B -- "Yes" --> C["Continue processing and commit"]
    B -- "No" --> D{"Retryable error and budget remaining?"}
    D -- "Yes" --> E["Backoff if configured / retry"]
    E --> A
    D -- "No" --> F{"Skippable error and skip budget remaining?"}
    F -- "Yes" --> G["Skip by stage/policy\nadjust contribution"]
    G --> H["Continue and commit per lifecycle"]
    F -- "No" --> I["Step FAILED / propagate exception"]
```

The diagram shows the **policy concept**, not an absolute internal model for every failure type. In a fault-tolerant chunk Step, read, process, and write follow different retry/skip/rollback paths. In particular, the writer may have to roll back/replay to identify the offending item.

### Retry Does Not Guarantee Skip

An exception marked retryable but **not skippable** will cause the Step to fail once the retry budget is exhausted if no other recovery exists. Conversely, a skippable error does not have to be retried first.

### Skip Does Not Have to Follow Retry

For instance, a CSV line violating schema can be skipped immediately under policy, whereas a DB deadlock should be retried and usually **must not skip mandatory data**. Marking every `Exception` as both retryable and skippable is an anti-pattern: prolonged infrastructure failures can silently turn into dropped data.

## 5. Three Types of Skip and How to Interpret Them

### 5.1. Read Skip

A reader encounters a parse error on a record; if policy allows skipping, Spring Batch continues reading the next record.

```text
CSV:
  line 1 -> valid
  line 2 -> bad format -> read skip
  line 3 -> valid

readSkipCount increments for the skipped read error
```

There is no `ItemProcessor`/`ItemWriter` item object for line 2 if the reader could not construct an item. To audit bad input, safely capture **file, line number/snapshot, and error code** if the reader/exception provides sufficient detail.

### 5.2. Process Skip

The reader returns an item, and the processor throws an exception classified as skippable (e.g., business validation). That item never reaches the writer.

```text
read -> Order(id=101)
process -> BadOrderException
policy -> skip
processSkipCount increments
```

**Filter** differs from process skip:

```java
@Override
public NormalizedOrder process(RawOrder order) {
    if (!order.isInScope()) {
        return null; // filterCount, NOT processSkipCount
    }
    if (order.amount().signum() < 0) {
        throw new InvalidOrderException("Negative amount");
    }
    return normalize(order);
}
```

`RawOrder`/`NormalizedOrder` are application models; this snippet illustrates semantics rather than a complete Java project.

### 5.3. Write Skip

The writer fails to write an output item and the error is skippable by policy. With a multi-item chunk, the framework may retry and isolate the failing item; depending on the transaction/reader/writer, it may invoke multiple callbacks again.

```text
Chunk output: [A, B, C]
writer.write(...) fails due to B
framework runs the appropriate recovery/scan path
B is determined skippable
writeSkipCount increments per policy
A and C can be committed when conditions allow
```

Do not assume **every writer** supports isolating a single corrupt item safely. If the writer calls an external API outside the transaction or writes to multiple resources, committed DML or HTTP side effects may not roll back; design for idempotency and test against a real DB.

## 6. Configuring a Fault-Tolerant Step in Spring Batch 5.x

Example using application-provided reader, processor, and writer. Two failure categories are cleanly separated:

- `TransientDataAccessException`: transient data access error from Spring DAO, retried with a limit.
- `InvalidOrderException`: business validation error explicitly decided as skippable.
- Do not skip broad SQL/infrastructure exceptions just to keep a job running.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.core.SkipListener;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step normalizeOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<RawOrder> reader,
        ItemProcessor<RawOrder, NormalizedOrder> processor,
        ItemWriter<NormalizedOrder> writer,
        SkipListener<RawOrder, NormalizedOrder> skipListener) {

    return new StepBuilder("normalizeOrdersStep", jobRepository)
            .<RawOrder, NormalizedOrder>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .skip(InvalidOrderException.class)
            .skipLimit(10)
            .listener(skipListener)
            .build();
}
```

`RawOrder`, `NormalizedOrder`, `InvalidOrderException`, and the reader/processor/writer/listener are application types/beans you must define. This pattern suits **Spring Batch 5.x** policy discussions; verify signatures against the exact dependency version you use when building a real project.

### What Does Skip Limit Mean?

`skipLimit(10)` permits at most 10 skips under the Step contract; the **11th error** exceeds the limit and fails the Step unless a different custom policy applies. This is the **Step's skip budget**, not 10 skips **per read/process/write stage**. The check sums across skip categories to evaluate the threshold.

Some Steps use a custom `SkipPolicy`, so do not assume every job has a fixed skip limit.

### What Does Retry Limit Mean?

`retryLimit(3)` sets the limit under **Spring Batch's retry policy**. With Spring Retry's standard `SimpleRetryPolicy`, **`maxAttempts=3` covers the initial attempt plus up to two additional attempts**. However, with a custom `RetryPolicy`, stateful retry, retries at another layer, or an exception classifier, actual callback counts may differ from intuition. **Test against the exact framework/version and error type**, rather than assuming from the name `retryLimit` that three re-runs occur after the first try.

### Avoid Overly Broad Policies

```java
// Anti-pattern: can turn infrastructure failures into data loss.
.faultTolerant()
.retry(Exception.class)
.skip(Exception.class)
.skipLimit(100_000)
```

Only skip errors for which there is an **explicit business decision** accepting item omission. Connection drops, timeouts, uncertain commits, or broken output schemas should generally retry/fail and alert rather than silently skip.

## 7. Why Is rollbackCount Not retryCount?

A transaction rollback can happen due to:

- Process/write retry paths.
- Writer failures while attempting to isolate a skippable item.
- Commit errors, deadlocks, or transaction timeouts.
- A retry/recovery policy requiring rollback.
- Non-retryable/non-skippable exceptions causing the Step to transition to `FAILED`.

Conversely, a retry operation can execute multiple attempts **without each attempt corresponding to a separate chunk rollback**, depending on where retry is applied.

| Observation | What you can conclude | What you must NOT conclude |
| --- | --- | --- |
| `rollbackCount=5` | Step recorded 5 rollbacks per lifecycle | There were exactly 5 item retries |
| `skipCount=0` | Framework recorded no skips in that `StepExecution` | No errors or transient retries occurred |
| `processSkipCount=2` | Two skips in the process phase under Step policy | Only two processor exceptions were thrown |
| `writeCount=1000` | Writer contribution recorded per lifecycle | External API committed exactly 1,000 side effects |
| `retry failure events=20` | Observed 20 failure callbacks in retry mechanism | Exactly 20 retry attempts ran after failures |
| `BatchStatus.COMPLETED` | Step/Job finished per framework | Source and target data reconciled accurately |

This matters especially when a database rolls back transactions while a writer/API does not participate in that transaction, or when multiple systems commit independently.

## 8. Measuring Skip Counts with StepExecution and StepListener

Aggregated `StepExecution` data works well for end-of-Step reporting. Use `StepExecutionListener.afterStep` to log metrics when the Step finishes **if the process stays alive through that callback**.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;

public final class StepCountsReporter
        implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(StepCountsReporter.class);

    @Override
    public ExitStatus afterStep(StepExecution step) {
        log.info(
            "event=batch_step_counts step={} stepExecutionId={} "
            + "status={} readSkip={} processSkip={} writeSkip={} "
            + "totalSkip={} filter={} rollback={} commit={} "
            + "read={} write={}",
            step.getStepName(),
            step.getId(),
            step.getStatus(),
            step.getReadSkipCount(),
            step.getProcessSkipCount(),
            step.getWriteSkipCount(),
            step.getSkipCount(),
            step.getFilterCount(),
            step.getRollbackCount(),
            step.getCommitCount(),
            step.getReadCount(),
            step.getWriteCount()
        );

        // null: do not alter the ExitStatus determined by the Step.
        return null;
    }
}
```

Configure it on the Step builder:

```java
return new StepBuilder("normalizeOrdersStep", jobRepository)
        .<RawOrder, NormalizedOrder>chunk(200, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .listener(new StepCountsReporter())
        .build();
```

The second snippet only demonstrates registering the listener; **it does not replace the full fault-tolerant Step from the previous section**. In production code, attach the listener to that builder while keeping `faultTolerant`/`retry`/`skip` policies intact.

**Limitations of afterStep:**

- If the JVM is killed abruptly, the callback may not run.
- If the container has not flushed logs before crashing, logs may be lost.
- A Step may be restarted in a new `JobExecution`; logging IDs helps distinguish executions.
- `afterStep` does not prove output was committed in an **external system**.
- Do not treat these logs as authoritative database counters when durable reporting is needed; query `JobExplorer`/`JobRepository` once metadata stabilizes.

## 9. Reading Durable Skip Counters via JobExplorer

`JobExplorer` lets you inspect `JobExecution` and `StepExecution` records persisted by `JobRepository`. It is a reliable source for post-restart investigation after an old process dies.

```java
import java.util.Comparator;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;

public final class BatchSkipInspector {
    private final JobExplorer explorer;

    public BatchSkipInspector(JobExplorer explorer) {
        this.explorer = explorer;
    }

    public void inspect(long jobExecutionId) {
        JobExecution job = explorer.getJobExecution(jobExecutionId);
        if (job == null) {
            throw new IllegalArgumentException(
                    "Unknown JobExecution");
        }

        job.getStepExecutions().stream()
            .sorted(Comparator.comparing(StepExecution::getId))
            .forEach(step -> System.out.printf(
                "jobExecution=%d stepExecution=%d step=%s "
                + "readSkip=%d processSkip=%d writeSkip=%d total=%d "
                + "rollback=%d status=%s%n",
                jobExecutionId,
                step.getId(),
                step.getStepName(),
                step.getReadSkipCount(),
                step.getProcessSkipCount(),
                step.getWriteSkipCount(),
                step.getSkipCount(),
                step.getRollbackCount(),
                step.getStatus()
            ));
    }
}
```

**Why are IDs needed?** After a restart, old and new `StepExecution`s may share the same Step name but have different `StepExecutionId`s; without controlled aggregation, it is easy to double-count or include re-executed work.

### Illustrative Metadata SQL Query

```sql
SELECT
    je.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_SKIP_COUNT,
    se.PROCESS_SKIP_COUNT,
    se.WRITE_SKIP_COUNT,
    se.ROLLBACK_COUNT,
    se.READ_COUNT,
    se.WRITE_COUNT
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_EXECUTION_ID;
```

This is a **read-only** query for the common JDBC `JobRepository` schema; table/column prefixes and data types may vary by database, configuration, or version. Never edit counters directly via SQL to "reduce skips" or make a Step look `COMPLETED`.

## 10. SkipListener: Observing Stages and Writing Controlled Audits

`SkipListener<I,O>` has three skip-related callbacks:

```java
import org.springframework.batch.core.SkipListener;

public final class OrdersSkipListener
        implements SkipListener<RawOrder, NormalizedOrder> {

    @Override
    public void onSkipInRead(Throwable error) {
        // No successfully parsed item object exists to extract an ID from.
        recordSkip("read", null, error);
    }

    @Override
    public void onSkipInProcess(RawOrder item, Throwable error) {
        recordSkip("process", item.orderId(), error);
    }

    @Override
    public void onSkipInWrite(NormalizedOrder item, Throwable error) {
        recordSkip("write", item.orderId(), error);
    }

    private void recordSkip(
            String phase, Long itemId, Throwable error) {
        // Illustrative: write redacted event, do not log raw item/error message.
        // Do not send emails or trigger non-idempotent side effects here.
    }
}
```

`RawOrder`/`NormalizedOrder` are application models exposing `orderId()`, which the application must define. `recordSkip` is a placeholder explaining responsibility, **not a guarantee that an audit event was durably written**.

### SkipListener and Transactions

Spring Batch places skip callbacks close to commit time so skip auditing occurs in the right context. However, there is no automatic global transaction spanning the **Step DB**, **metrics backend**, **log collector**, **broker**, and **notification API**.

- A callback may be observed even if the transaction ultimately fails.
- Job restarts or message redelivery can produce duplicate events in external metrics/audit systems.
- If you need **exactly-once business auditing** by business key, use an audit/dedupe table with a unique constraint and proper transactions—not just `Counter.increment()`.
- For `onSkipInRead`, when no parsed item object exists, pick an event key based on file+line/snapshot or source key provided by the reader; do not invent a fake ID.
- Do not log raw `Throwable` messages if they might contain SQL payloads, customer data, or tokens; classify errors into safe categories.

**`SkipListener` is a convenient event hook; `StepExecution` counters are the per-execution aggregate source.** The two sources can diverge upon rollback/crash, so state each source's purpose clearly.

## 11. Distinguishing "Skip Event Observed" from "Persisted Skip Count"

Monitoring systems typically receive metrics at a moment that does not coincide with `JobRepository` commit time.

```mermaid
sequenceDiagram
    participant S as Spring Batch Step
    participant L as SkipListener
    participant M as Metrics backend
    participant JR as JobRepository
    participant DB as Output database
    S->>S: Process failing item
    S->>L: onSkipInProcess(...)
    L->>M: Emit metric event
    S->>DB: Write valid items
    S->>JR: Update StepExecution contribution
    S->>S: Commit per transaction topology
    Note over M,JR: Metrics and metadata do not share an atomic commit
```

Name them clearly:

- `batch_item_skip_event_total`: **skip callbacks observed** at the application.
- `StepExecution.processSkipCount`: **skip count in execution metadata**.
- `business_quarantine_count`: **failing records persisted in the quarantine table** by business key.

These three metrics serve three purposes: near-real-time trend observation, Spring Batch progress auditing, and business error reconciliation.

### Example of a Valid Discrepancy

A processor fails, the listener emits a metric, and then the JVM crashes right before the DB/repository commits. The metrics backend incremented by 1, whereas persisted `StepExecution` metadata may not have recorded that contribution. On restart, the item runs again and the callback may emit another event. **Do not treat that discrepancy as a Micrometer bug**; it is a consistency boundary between two resources.

## 12. RetryListener: What Can It Count Accurately?

Spring Retry provides `RetryListener`, with callbacks such as `open`, `onError`, and `close` across the retry operation lifecycle in compatible versions.

**Caution:** `onError` runs when an attempt throws an error; by itself, it **does not prove a subsequent retry actually happened**. If the retry policy decides to stop immediately, terminal failures also appear in this callback.

### Example: Instrumenting Failed Attempts Without Calling Them Retry Counts

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.retry.RetryCallback;
import org.springframework.retry.RetryContext;
import org.springframework.retry.RetryListener;

public final class RetryFailureMetricsListener
        implements RetryListener {

    private final Counter transientFailureCounter;
    private final Counter otherFailureCounter;

    public RetryFailureMetricsListener(
            MeterRegistry registry, String logicalStepName) {

        this.transientFailureCounter = Counter.builder(
                    "batch.item.attempt.failure")
                .description("Observed failed attempts in retry operations")
                .tag("step", logicalStepName)
                .tag("error_group", "transient")
                .register(registry);

        this.otherFailureCounter = Counter.builder(
                    "batch.item.attempt.failure")
                .tag("step", logicalStepName)
                .tag("error_group", "other")
                .register(registry);
    }

    @Override
    public <T, E extends Throwable> void onError(
            RetryContext context,
            RetryCallback<T, E> callback,
            Throwable throwable) {

        Counter counter = isTransient(throwable)
                ? transientFailureCounter
                : otherFailureCounter;
        counter.increment();
    }

    private boolean isTransient(Throwable t) {
        return t instanceof org.springframework.dao
                .TransientDataAccessException;
    }
}
```

This example directly illustrates `RetryListener` with Micrometer; **attaching `RetryListener` to a fault-tolerant Step must follow the builder/framework API of the exact version** you are deploying, and you must verify the listener fires on the retry path you intend to measure. Do not create a second `RetryTemplate` if the Step already has a retry engine, or you may inadvertently **multiply retry attempts**.

### Why Name the Metric Attempt Failure?

Suppose an operation runs as follows:

```text
Attempt #1: throws DeadlockLoserDataAccessException
Attempt #2: throws DeadlockLoserDataAccessException
Attempt #3: succeeds

Failed attempts observed = 2
Actual retry attempts   = 2
Skip count              = 0
```

In this example the two numbers match. But if attempt #3 also fails and the policy stops:

```text
Attempt #1: error
Attempt #2: error
Attempt #3: error, exhausted

Failed attempts observed = 3
Actual retry attempts   = 2
Whether skipped depends on SkipPolicy/skipLimit
```

Using `onError` to count "actual retries" **overcounts by one** in the exhausted case. Similarly, if an operation fails on the first try and is excluded from retry by policy, failed attempts = 1, retries = 0.

**To measure actual retry attempts**, instrument **the exact entry point of the second attempt onward**, or use a retry policy/decorator/callback contract that counts executed callback invocations and separates the initial attempt from subsequent attempts. Test success, exhausted, non-retryable, and interrupted cases to prove the formula. Never infer retry attempts generally from `rollbackCount`.

## 13. Defining Four Retry Counters Before Implementation

A practical monitoring design can separate four distinct counters:

| Custom counter | When it increments | When it does NOT increment |
| --- | --- | --- |
| `retry_operation_started_total` | A logical retry operation begins | Does not increment per other item if sharing one operation |
| `attempt_failed_total` | A callback inside a retry operation throws an error | Does not increment on successful attempts |
| `retry_attempt_started_total` | Attempt 2, 3, ... **actually starts** | Does not increment on terminal errors with no follow-up attempt |
| `retry_operation_exhausted_total` | Retry policy ends because attempt budget is exhausted | Does not increment when retry succeeds |

If you want to measure **success after retry**, you can add `retry_recovered_total` for operations that had at least one failure and then succeeded. That metric answers a very useful question: "How much work succeeded only because of retry?"

### Formula in a Simple Sequential Model

For a **specific retry operation** with `A` attempts actually executed:

\[
R = \max(0, A - 1)
\]

`R` is the number of **actual retry attempts** for that operation. It does not mean `getRetryCount()` on every implementation is always `A - 1`; APIs may count failures according to policy. When reading a number from `RetryContext`, verify the library/version contract and callback path.

**Choose the metric level:** item, chunk, HTTP request, or message? If a writer chunk is retried three times, that is **two chunk retry attempts**, not automatically `2 × chunkSize` item-level retries.

## 14. Micrometer: Designing Low-Cardinality Tags

Micrometer is useful for exporting metrics, but tag design directly affects system cost when running many workers.

| Tag | Use as a label? | Reason |
| --- | --- | --- |
| `job_name` | Yes, if job names are a stable set | Classifies workflow |
| `logical_step_name` | Yes, if normalized | Classifies phase |
| `phase=read/process/write` | Yes | Only three main values |
| `outcome=retry/skip/fail` | Yes | Small set |
| `error_group=validation/transient/io/other` | Yes | Controlled error groups |
| `worker_pool` | Conditionally | Bounded pool set |
| `partition_name` | Usually avoid on aggregate metrics | Can create thousands of time series |
| `JobExecutionId`/`StepExecutionId` | Avoid in every time series | Cardinality grows with every run |
| `itemId`/`correlationId` | **No** | Extremely high cardinality |
| Exception message, SQL, token | **No** | Security risk and high cardinality |

**Custom metric names** like `batch.item.attempt.failure` are examples only; depending on the export backend, they may translate differently (Prometheus typically converts dots to underscores and appends `_total` to counters). Do not claim these are built-in Spring Batch defaults.

### Do Not Assume Built-In Metrics Include Retry Counts

Spring Batch provides certain Job/Step/Chunk/Item observations/timers in compatible versions, often integrated with Micrometer/Observation when configured. **Built-in metric names and tag sets change across framework versions** and do not guarantee a standard retry-attempts counter. Inspect `/actuator/metrics` or your actual registry and verify semantics before building Grafana dashboards.

## 15. SkipListener Example with Micrometer

Count observed skip callbacks per phase, with a stable `logicalStep` tag:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.batch.core.SkipListener;

public final class SkipEventMetricsListener<I, O>
        implements SkipListener<I, O> {

    private final Counter readSkips;
    private final Counter processSkips;
    private final Counter writeSkips;

    public SkipEventMetricsListener(
            MeterRegistry registry, String logicalStep) {

        this.readSkips = newCounter(
                registry, logicalStep, "read");
        this.processSkips = newCounter(
                registry, logicalStep, "process");
        this.writeSkips = newCounter(
                registry, logicalStep, "write");
    }

    private Counter newCounter(
            MeterRegistry registry,
            String logicalStep,
            String phase) {

        return Counter.builder("batch.item.skip.event")
                .description("Observed Spring Batch skip callbacks")
                .tag("step", logicalStep)
                .tag("phase", phase)
                .register(registry);
    }

    @Override
    public void onSkipInRead(Throwable error) {
        readSkips.increment();
    }

    @Override
    public void onSkipInProcess(I item, Throwable error) {
        processSkips.increment();
    }

    @Override
    public void onSkipInWrite(O item, Throwable error) {
        writeSkips.increment();
    }
}
```

**Read the semantics carefully:** these are in-process *event counters* on skip callbacks, not a durable audit transaction. If the exporter loses connection or the process crashes, metrics can be lost; if callbacks run again during a restart, metrics can increment twice. Never use a Micrometer `Counter` instead of `StepExecution.getSkipCount()` for skip-limit decisions or post-job business reporting.

### Caution When Running Partitions Concurrently

Pass a **stable** `logicalStepName` instead of tagging raw worker partition names like `workerStep:range-0042` if there are thousands of partitions. You can add a bounded `worker_pool` group; use structured logs to look up individual partitions.

## 16. Example End-of-Step/Job Report Table

An operational report should separate **official metadata** from **application telemetry**.

| Metric | Example | Source | Meaning |
| --- | ---: | --- | --- |
| Read skip | 12 | `StepExecution` | Skipped read errors |
| Process skip | 18 | `StepExecution` | Items skipped in processor |
| Write skip | 3 | `StepExecution` | Items skipped in writer |
| **Total skip** | **33** | `StepExecution` | Total skips for the execution |
| Filter | 200 | `StepExecution` | Intentionally excluded items |
| Rollback | 75 | `StepExecution` | Chunk transaction rollbacks |
| Failed attempt events | 120 | RetryListener/Micrometer | Observed attempts throwing errors |
| Actual retry attempts | 95 | Verified attempt instrumentation | Additional attempts actually started |
| Retry exhausted operations | 6 | Retry policy instrumentation | No attempts remaining |
| Broker redeliveries | 14 | Middleware metrics | Re-delivered messages |
| Missing business keys | 0 | SQL reconciliation | No mandatory outputs missing |

This table is a **hypothetical example**, not real measured data or framework-guaranteed values. `120 failed attempts` and `95 retry attempts` can differ because some failures do not lead to a next attempt. `Rollback=75` can be higher or lower than both depending on architecture.

**Never add `SkipListener` events and `StepExecution` skip counts together**: they are two observations of the same class of event, not two distinct groups of discarded items.

## 17. How Should Skip and Retry Rates Be Calculated?

### Skip Rate

An ideal business metric is:

\[
\text{Skip rate}
=
\frac{\text{number of logical records skipped}}
{\text{number of logical records evaluated}}
\]

When you have an **identifiable input set**, compute numerator and denominator using business keys or reconciled quarantine data. That stays unambiguous when readers have parse errors, retries, and filters.

A common proxy formula for a Step:

\[
\text{Approx. skip rate}
=
\frac{S_{\text{read}} + S_{\text{process}} + S_{\text{write}}}
{\max(1,\text{readCount} + S_{\text{read}})}
\]

**Warning:** this is a proxy, not a guaranteed ratio of unique business records. `readSkipCount` can represent read failures that produced no item, different readers have different semantics, process/write skips may go through retries/rollbacks, and `StepExecution` counts can include lifecycle recovery behavior.

### Retry Pressure

With instrumentation that truly counts additional attempts:

\[
\text{Retry pressure}
=
\frac{\text{actual retry attempts}}
{\max(1,\text{logical operations completed})}
\]

If a chunk retries multiple times, the denominator must be **logical chunk operations** when the numerator is chunk attempts—do not use item counts without converting units.

### Retry Operation Exhaustion Rate

\[
\text{Exhaustion rate}
=
\frac{\text{retry operations exhausted}}
{\max(1,\text{retry operations started})}
\]

A high attempt failure rate paired with a low exhaustion rate means the system may be "surviving on retries"—the Job has not failed yet, but latency and cost are rising. Investigate locks, DB pools, broker timeouts, or downstream throttling.

## 18. Skip Limit and Business Error Budget

`skipLimit` is a **guardrail on permitted data loss**, not a throughput optimization lever.

For example, a batch ingesting 1,000,000 invoices:

- At most 100 invalid records per an approved business rule.
- Every skipped item must be audited with source and error code.
- Any DB/infrastructure error must never automatically turn into a skip.
- Report `COMPLETED` only once input, output, and quarantine reconcile.

Do not casually set `skipLimit(10_000)` just so the job "fails less often." If a new parser bug causes thousands of records to be skipped, the job might finish `COMPLETED` with unacceptable data quality.

### Absolute Limit or Percentage?

`skipLimit` is typically an **absolute threshold** in Step policy. A **percentage** such as 0.1% can be added via a custom `SkipPolicy` or an end-of-job check over business data, provided you account for denominator, concurrency, and restarts.

In partitioning, each worker Step has its own policy/skip limit; **10 skips per partition** is not **10 skips for the whole Job**. For a global error budget, you need an independent coordination/audit mechanism rather than summing across manager and workers and assuming local policies protect the global limit.

## 19. Retry Budget, Backoff, and Retry Storms

When many workers simultaneously retry a database deadlock or HTTP 503, the system can amplify the outage itself.

```mermaid
flowchart LR
    A["16 worker threads"] --> R["Each worker retries immediately"]
    R --> DB[("Overloaded DB / API")]
    DB --> E["More timeouts/deadlocks"]
    E --> R
    R --> Q["Latency and queue backlog rise"]
```

Consider:

- A finite **retry limit** per operation.
- Bounded **backoff** and **jitter** if supported by the library/configuration.
- Accurate transient vs. permanent error classification.
- Total concurrency, connection pools, broker prefetch/in-flight limits, and rate limits.
- A **timeout budget** for the whole Job/Step/message, not just per-attempt timeouts.
- Circuit breakers/throttling at the proper layer, avoiding uncontrolled nested retries.

**Nested retries example:** Spring Batch retries the writer up to 3 attempts, the underlying HTTP client also retries 3 attempts, and the broker redelivers 5 times. Actual API calls can far exceed `retryLimit=3` without coordinated policies. Therefore, logs and metrics must separate **Step-layer retries**, **client-layer retries**, and **broker redeliveries**.

### When Should You NOT Retry?

- Deterministic business validation errors where input data has not changed.
- Persistent permission failures (HTTP 403) until config/IAM is fixed.
- Syntax-invalid queries, schema mismatches, or serializer bugs.
- Non-idempotent APIs lacking an idempotency contract.
- Errors caused by inconsistent snapshots or partition mappings.

Retrying these errors usually just inflates fake throughput (attempt counts) and prolongs failure.

## 20. Retry, Transactions, and Atomicity

In a typical chunk Step, the writer executes DML inside the chunk transaction. When an exception triggers rollback, DML **participating in that same transaction** is rolled back.

However:

- Sent HTTP API requests are not rolled back by JDBC.
- Broker message acks do not automatically roll back with the DB.
- `JobRepository` may use a different transaction/resource than the writer.
- A commit can have an uncertain outcome if the connection drops at the exact commit moment.
- Metrics emitted outside the transaction by `SkipListener`/`RetryListener` do not roll back automatically.

Hence, counting actual retries does not guarantee data correctness. Design an **idempotent writer**, unique business keys, outbox, or compensation aligned with business contracts.

### Example Writer with a Business Key

```sql
CREATE TABLE normalized_orders (
    batch_id varchar(80) NOT NULL,
    order_id bigint NOT NULL,
    normalized_amount numeric(18,2) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);

-- PostgreSQL, suitable for the current state of the same batch/version:
INSERT INTO normalized_orders
    (batch_id, order_id, normalized_amount)
VALUES (:batchId, :orderId, :amount)
ON CONFLICT (batch_id, order_id)
DO UPDATE SET normalized_amount = EXCLUDED.normalized_amount;
```

Upsert is only idempotent on **row state** when the same business operation always yields the same output. It does not by itself solve append-only ledgers, cumulative updates, versioning, or external non-DB side effects. If inputs have multiple versions, include version in the contract and handle update ordering.

## 21. Restart: Do Not Sum Metrics Mechanically

When a `JobInstance` fails and is restarted:

```text
JobInstance #41, batchId=B2026-11

JobExecution #1501 (FAILED)
  StepExecution #7001
  readSkip=3 processSkip=5 writeSkip=1

JobExecution #1510 (COMPLETED after restart)
  StepExecution #7050
  readSkip=0 processSkip=2 writeSkip=0
```

Do not conclude "11 unique business records were skipped" simply by summing `3+5+1+2`. The same inputs may have been reprocessed, or earlier skips may already have been recorded/reconciled in outputs/quarantine.

### Distinguish Three Levels of Reporting

1. **Execution-level:** `StepExecution` belonging to a specific `JobExecution` — suitable for inspecting errors in one run.
2. **JobInstance-level:** multiple `JobExecution`s of the same `JobInstance` — requires aggregation rules across restarts.
3. **Business batch-level:** the logical record set of a `batchId/snapshotId` — requires business-key deduplication or audit/quarantine.

The same metadata skip count can be summed in an operational dashboard by **attempts**, but must never be blindly translated into unique discarded business records.

### Completed Steps May Be Skipped on Restart

A `COMPLETED` `StepExecution` may not run again in a new `JobExecution`. When aggregating, do not assume every Step in a job has a new row on every restart. If a Step is allowed to rerun via `allowStartIfComplete(true)`, verify writer idempotency and how unique counts are reported.

## 22. Multi-threaded Step: Count by StepExecution, Not by Thread

A Step running multiple chunk threads usually shares **one `StepExecution` and its associated context**. Listeners can be invoked concurrently.

### Common Pitfalls

- Using an `int retryCount` field on a singleton listener with `retryCount++` is a **race condition**.
- Using an unsynchronized mutable `HashMap<Exception, Integer>` to track stages can lose updates.
- Uncleaned `ThreadLocal` values can cause pooled threads to reuse stale state across items/chunks.
- Using thread names as business identity for deduplication breaks on retry/migration.
- A shared stateful reader can produce wrong checkpoints when chunks commit out of order.

### Choose the Right Tool for the Purpose

- `StepExecution` counters: let the framework serve as the per-execution aggregator.
- Micrometer `Counter`: thread-safe for **event observations** per registry implementation.
- If you need per-partition/per-item histograms or details: persist **durable events/audits** with business keys and proper transactions, rather than using globals/`ThreadLocal` as a data store.
- Do not store full error lists in `ExecutionContext`: bloated state, contention, and heavy serialization on every checkpoint.

**`SkipListener` and `RetryListener` can also be invoked from multiple worker threads** in a multi-threaded Step. Implementations must be stateless or properly guard mutable state; `MeterRegistry` manages counters far better than an unsynchronized `long` increment.

## 23. Local Partitioning: Do Not Double-Count Manager and Workers

In partitioning, the manager creates multiple worker `StepExecution`s. Each worker normally has its own skip counters; the manager may aggregate `StepContribution`/`StepExecution` values via partition aggregation.

```mermaid
flowchart TB
    M["Manager PartitionStep"] --> P["Partitioner"]
    P --> A["workerStep:range-000\nreadSkip=2 processSkip=1"]
    P --> B["workerStep:range-001\nreadSkip=0 processSkip=4"]
    P --> C["workerStep:range-002\nreadSkip=1 processSkip=0"]
    A --> AG["Partition aggregator / manager"]
    B --> AG
    C --> AG
    AG --> MET["Report per execution\navoid double-counting"]
```

If a report pulls **both the worker `StepExecution` counters** and the **manager's aggregated counters**, the same skips can be counted twice.

### Proper Aggregation Strategy

- Pick **one data source**: report from each worker `StepExecution` and sum them, or use the manager's aggregated result **once verified to match the exact worker set**.
- Include `JobInstanceId`, `JobExecutionId`, Step name, and partition name in logs and metadata queries.
- On restart, reconcile old/new worker `StepExecution`s; do not assume worker retries erase event metrics from the previous run.
- Reconcile quarantine by business key/snapshot to find unique excluded records.
- If a global skip budget is required, enforce it at the coordination layer with explicit policy—do not rely on each worker's local `skipLimit` as a global threshold.

### Distinguishing gridSize from True Worker Count

`gridSize` is an input/hint to partition splitting, not necessarily the number of concurrently running threads. Increasing `gridSize` can create more `StepExecution`s and metadata rows, while throughput stays bounded by thread pools, DB connection pools, and data skew. Set alert thresholds on error rates **per logical workload** rather than arbitrary partition counts.

## 24. Remote Partitioning: Counters Belong to the Worker Step

In remote partitioning, worker JVMs can run a full worker `StepExecution`. Skip counters are recorded in the worker `StepExecution` and may be aggregated by the manager, depending on the `JobRepository`/response architecture.

Verify that:

1. Manager and workers use a compatible metadata protocol/`JobRepository`.
2. `StepExecutionId` in the request points to the right worker execution.
3. Replies/acks/redeliveries do not trigger duplicate runs on the same work identity.
4. Worker metric exporters do not lose data when a worker is killed.
5. Job-wide skip totals do not sum both manager aggregates and workers.
6. Fault-tolerant policies are applied on the **worker Step** when processors/writers run on workers.
7. Replays after restart reconcile against the input snapshot and business keys.

**Never use a broker message ID as the unique key for a skipped record.** One business item can appear in a different message when the manager republishes or restarts.

## 25. Remote Chunking: Manager and Worker Metrics Differ

Remote chunking usually has a **manager reader** packaging `ChunkRequest`s and sending them to remote workers running processors/writers. A worker handler does not automatically own an independent worker `StepExecution`, so **do not assume worker `StepExecution.getProcessSkipCount()` exists as it does in remote partitioning**.

```mermaid
flowchart LR
    M["Manager StepExecution\nread/checkpoint"] --> Q[("Request broker")]
    Q --> W["Worker chunk handler\nprocess/write"]
    W --> DB[("Worker DB")]
    W --> R[("Reply broker")]
    R --> M
    W --> OBS["Worker retry/skip/error metrics\ninstrumented at handler"]
```

Separate:

- Manager `StepExecution` metrics and `StepContribution`s recorded by the framework via the request/reply protocol.
- Worker handler telemetry: requests received, process/write attempt failures, retry mechanism if configured separately, and skip callbacks if the framework policy applies.
- Broker metrics: redeliveries, DLQ, queue lag, reply timeouts.
- Business reconciliation: committed outputs and unprocessed inputs.

A broker redelivery can make a worker reprocess an already-committed request, yet that is not `StepExecution.retryCount`. If the manager misses a response, worker-side skip/retry telemetry and manager-side metadata can **diverge** even though each side accurately recorded what it saw.

### Worker Transactions Are a Separate Responsibility

The manager's transaction does not automatically travel with the message to a worker JVM. If all-or-nothing writes per request are needed, the worker must configure appropriate transactions; and if the handler **returns a failed response without throwing an exception**, decide on rollback behavior explicitly. All of this affects **how successes, skips, and retries are counted**.

## 26. Metric Naming for Large-Scale Dashboards

A practical dashboard can be divided into four areas:

| Dashboard group | Metrics | Investigation questions |
| --- | --- | --- |
| **Result quality** | Read/process/write skips, skip rate, quarantine count | How much input was rejected? Does it exceed policy? |
| **Resilience** | Failed attempts, actual retries, exhaustion, rollbacks | Is the system recovering or saturating? |
| **Throughput** | Committed output items/s, chunk duration, DB commit latency | Did adding workers actually increase throughput? |
| **Distributed delivery** | Queue lag, redelivery, duplicate replies, DLQ | Are messages being redelivered or replies lost? |

Do not pick the biggest number as a sole KPI. **High retry rate while throughput still holds** can be an early warning of DB contention about to cause an outage. **High skips while the job is COMPLETED** may mean silent business data loss. **High rollbacks with low retries** may point to unclassified writer transaction failures.

### Illustrative PromQL Queries

If the application exports custom counters in Prometheus format:

```promql
# Skip callbacks/s over 5 minutes, summed across workers,
# grouped by logical step and phase.
sum by (step, phase) (
  rate(batch_item_skip_event_total[5m])
)
```

```promql
# Failed attempt events/s, NOT retry attempts/s.
sum by (step, error_group) (
  rate(batch_item_attempt_failure_total[5m])
)
```

```promql
# Valid only if you explicitly instrument actual retry attempts.
sum by (step) (
  rate(batch_item_retry_attempt_total[5m])
)
```

The Prometheus names above are **examples from an application naming convention**, not default names guaranteed by Spring Batch. If your Micrometer registry/exporter maps names differently, adapt queries to the live metrics endpoint instead of building dashboards with guessed names.

### Techniques to Avoid False Alerts

- Use `rate`/`increase` for counters rather than raw absolute values from newly restarted pods.
- Account for volume (logical records processed) to avoid firing skip-rate alerts when only a handful of items ran.
- Group multiple workers by logical Step instead of tagging item IDs.
- Classify errors into transient vs. validation vs. source-corruption.
- Correlate latency/queue-lag alerts with retry failures to find bottlenecks.
- When skips spike, check downstream quality/reconciliation rather than merely bumping the skip limit.

## 27. Alert Thresholds Aligned with Business Goals

An example policy (not a Spring Batch default):

| Condition | Suggested action level | Why |
| --- | --- | --- |
| Validation skips rise slightly but remain below approved limit | Report-level warning | Possible data quality issue |
| Skip rate exceeds batch error budget | Stop/pause/publish gate per policy | Prevent completing sub-standard data |
| Retry attempt failures rise continuously | Investigate transient bottleneck | DB/API contention or network degradation |
| Retry exhausted > 0 in a mandatory pipeline | High-priority alert | Work could not recover |
| `RollbackCount` rises alongside DB lock waits | Tune concurrency/SQL | Adding workers may worsen contention |
| Remote redeliveries rise after commit | Investigate replies/acks and idempotency | Data may be getting reprocessed |
| Step `COMPLETED` but quarantine unreconciled | Block downstream publish | Framework status alone cannot validate data |

Actual thresholds must reflect pipeline type, data contracts, and baselines. Never apply "1% skips is normal" across all systems—especially payment/financial data or regulatory jobs.

**Difference between alerts and policy:** alerts are observational signals that can arrive late; `skipLimit`/`SkipPolicy` are runtime rules inside the Step. A global error budget across partitions needs explicit coordination to fail at the right moment—you cannot rely solely on Grafana alerts.

## 28. Fault Injection: Proving Counters Increment Correctly

Tests should use a **durable `JobRepository`** and production-like writers/transactions. Unit testing a listener alone does not prove Step `skipCount` committed properly.

| Test | Injected fault | Expected outcome to verify |
| --- | --- | --- |
| Read skip | Unparseable CSV line; policy allows skip | `readSkipCount` increments, good items still process |
| Process skip | Processor throws `InvalidOrderException` | `processSkipCount` increments; output omits exact rejected item |
| Write skip | Writer throws item-specific skippable error | `writeSkipCount` increments per recovery path, no duplicate side effects |
| Filter | Processor returns `null` | `filterCount` increments, `skipCount` does not increment for filters |
| Retry succeeds | Processor/writer fails transiently a few times then succeeds | Actual attempts > 1, `skipCount=0` |
| Retry exhausted | Transient error persists beyond budget | Step fails/skips per policy; event metrics distinguish terminal attempt |
| `SkipLimit` exceeded | More skippable errors than `skipLimit` | Step fails per policy |
| DB rollback | Writer throws after DML in chunk | Output in same transaction rolls back; do not equate rollback=retry |
| Crash before metadata commit | Kill JVM mid-chunk | Event metrics may diverge from persisted Step counters |
| Restart same `JobInstance` | Fail then restart with same identifying params | Report separates old/new `StepExecution`s; output is accurate |
| Multi-threaded step | Let chunk B commit before A | Counters still track the execution accurately; check restart/data loss |
| Partitioning | Worker A/B have different skips | Sum workers or manager, do not double-count |
| Remote chunking | Worker commits then reply times out | Redelivery does not double business effects |
| Serializer/reader upgrade | Load old context on new code | Does not restore wrong position and cause spurious skips |
| Broker poison message | Message fails infinitely | Retry budget/DLQ/alert triggers, no retry storm |

### An Easy-to-Check Test Dataset

Assuming a simple pipeline, immutable input, and no other transaction errors:

```text
Input logical records: 100
Read parse errors:       2 -> read skips
Valid records read:     98
Processor validation:    3 -> process skips
Processor filter:        5 -> filter count
Writer business reject:  1 -> write skip
Expected valid outputs: 89

Total skip count = 2 + 3 + 1 = 6
Total filter count = 5
Retry attempts = depends on injected transient errors (measured separately)
```

In this example, 98 valid reads − 3 process skips − 5 filters − 1 write skip = **89 outputs**. If the test includes retries/rollbacks or different parser behavior, verify against framework semantics rather than pure arithmetic.

### Testing Pre- and Post-Restart State

Run the job initially until `FAILED` and fetch the persisted `StepExecution` via `JobExplorer`. Then restart the same `JobInstance` and fetch the new `StepExecution` and new counters. **Do not add both together and call it unique skipped records**, unless deduplication/quarantine proves it.

## 29. Unit Testing SkipListener and Metrics Semantics

Unit testing the listener confirms events receive the right phase tag and thread-safe counter updates are not lost.

```java
import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class SkipEventMetricsListenerTest {

    @Test
    void distinguishesReadProcessAndWriteEvents() {
        var registry = new SimpleMeterRegistry();
        var listener = new SkipEventMetricsListener<String, String>(
                registry, "normalizeOrdersStep");

        listener.onSkipInRead(
                new IllegalArgumentException("bad CSV"));
        listener.onSkipInProcess(
                "bad-order", new InvalidOrderException("invalid"));
        listener.onSkipInWrite(
                "bad-output", new InvalidOrderException("invalid"));

        assertEquals(1.0, registry.get("batch.item.skip.event")
                .tag("step", "normalizeOrdersStep")
                .tag("phase", "read")
                .counter().count());
        assertEquals(1.0, registry.get("batch.item.skip.event")
                .tag("step", "normalizeOrdersStep")
                .tag("phase", "process")
                .counter().count());
        assertEquals(1.0, registry.get("batch.item.skip.event")
                .tag("step", "normalizeOrdersStep")
                .tag("phase", "write")
                .counter().count());
    }
}
```

`InvalidOrderException` is an application-defined business exception. This test checks the listener/Micrometer **in memory only**; it does not verify Spring Batch skip decisions, `skipLimit`, `JobRepository` counter persistence, or rollbacks.

### Realistic Unit Test for Retry Counts

A proper unit test should instrument **callback invocation counts**:

```text
Case A: fail -> success
  callback invocations = 2
  failed attempts     = 1
  actual retries      = 1

Case B: fail -> fail -> success
  callback invocations = 3
  failed attempts     = 2
  actual retries      = 2

Case C: fail -> fail -> fail (policy exhausted)
  callback invocations = 3
  failed attempts     = 3
  actual retries      = 2

Case D: nonretryable fails immediately
  callback invocations = 1
  failed attempts     = 1
  actual retries      = 0
```

Test against **the same retry engine used by the Step**, rather than substituting a standalone `RetryTemplate` and assuming identical semantics without evidence.

## 30. Quarantine/Audit for Skipped Items

To know which exact records were skipped (instead of just a skip total), persist an audit record in a durably keyed table.

```sql
CREATE TABLE batch_skipped_items (
    batch_id varchar(80) NOT NULL,
    item_key varchar(160) NOT NULL,
    phase varchar(16) NOT NULL,
    reason_code varchar(64) NOT NULL,
    snapshot_id varchar(120) NOT NULL,
    first_seen_at timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (batch_id, item_key, phase, reason_code)
);
```

PostgreSQL example:

```sql
INSERT INTO batch_skipped_items
    (batch_id, item_key, phase, reason_code, snapshot_id)
VALUES
    (:batchId, :itemKey, :phase, :reasonCode, :snapshotId)
ON CONFLICT (batch_id, item_key, phase, reason_code)
DO NOTHING;
```

**This design is an example only**: the unique key must reflect what "same skip" means for your business domain and versioning. If the same item can fail with different errors across attempts, decide explicitly whether to record each reason or only the final state.

- For read skips, use a stable file+line/record locator if no business key is available yet.
- If the audit table shares the output DB transaction, include audit writes in that transaction for commit consistency.
- If the audit store is on another broker/API/DB, atomicity is not automatic; consider outbox and deduplication.
- Never store raw inputs, credentials, or sensitive exception messages.
- Enforce appropriate retention and access controls; quarantine is not `ExecutionContext` metadata.

A query for unique failing records by policy:

```sql
SELECT phase, COUNT(*) AS unique_skipped_records
FROM batch_skipped_items
WHERE batch_id = :batchId
GROUP BY phase;
```

This is a **business audit count**, not necessarily equal to `StepExecution` `skipCount` across retries/restarts. The two metrics answer different questions.

## 31. Reconciling Business Output After Skip/Retry

Suppose input and output share the business key `(batch_id, order_id)`. Check for missing/extra records:

```sql
-- Inputs missing output: exclude keys skipped/filtered
-- per business policy to find unexpected gaps.
SELECT s.id
FROM staging_orders s
LEFT JOIN normalized_orders o
  ON o.batch_id = s.batch_id
 AND o.order_id = s.id
WHERE s.batch_id = :batchId
  AND o.order_id IS NULL;

-- Outputs not belonging to the input snapshot.
SELECT o.order_id
FROM normalized_orders o
LEFT JOIN staging_orders s
  ON s.batch_id = o.batch_id
 AND s.id = o.order_id
WHERE o.batch_id = :batchId
  AND s.id IS NULL;

-- Total count and total amount written.
SELECT COUNT(*) AS output_count,
       SUM(normalized_amount) AS amount_sum
FROM normalized_orders
WHERE batch_id = :batchId;
```

If the processor filtered 5 items and skipped 6 items, compare output against the **expected input after filter/skip policy**, not just the raw initial input count. If the snapshot mutates, reconciling against live tables can mislead; always pin to the locked snapshot/version.

Clarify external side effects: if each item sends an email or HTTP request, `writeCount` or `skipCount` does not tell you how many times the receiver processed it. Use business idempotency keys or an outbox/acknowledgement contract.

## 32. Runbook: Sudden Skip Spike or Retry Storm

1. **Identify `JobInstance`/`JobExecution`/`StepExecution`** and logical Step, current status, and success rate.
2. **Query `JobExplorer`** for read/process/write skip counts and rollbacks/commits rather than relying on a single aggregate Counter chart.
3. **Compare retry telemetry**: failed attempts, actual retries, exhausted ops, plus broker redeliveries if distributed.
4. **Classify failures**: validation/data quality, parse/encoding, DB deadlock, connection, HTTP throttling, serializer/context, or logic regression.
5. **Check timing and snapshot**: did errors begin after a deployment, input version change, or concurrency increase?
6. **Review fault-tolerant policy**: `skipLimit`/`retryLimit`/skippable/retryable—is any classifier overly broad?
7. **Assess infrastructure load**: DB lock waits, connection pool pending threads, CPU, heap/GC, queue lag, downstream rate limits.
8. **Do not raise retry/skip limits indefinitely** while root cause is unknown. Reduce concurrency/throttle if fueling a retry storm.
9. **Inspect committed output** and skipped/quarantined items. Watch out especially for HTTP side effects and uncertain commits.
10. **Fix root cause**: repair data, validator, SQL/indexes, timeouts, backoff, or partition plan; run rollback/migration per runbook.
11. **Controlled restart/replay** on the same `JobInstance` when appropriate; writer must be idempotent.
12. **Final reconciliation** by business key/checksum, and publish downstream only once data quality is approved.

### Distinguishing Two Common Scenarios

**A. High skips, low retries:** usually points to malformed/invalid input data or misconfigured skip policy. Prioritize checking parsers, validation, and quality gates.

**B. High retries/rollbacks, low skips:** usually points to transient infrastructure issues, contention/timeouts, or downstream overload. Prioritize measuring transaction latency, DB pools/locks, and brokers—do not raise skip limits.

These are **investigative signals**, not definitive diagnoses; a single root error can trigger both depending on policy.

## 33. Anti-Patterns and Fixes

| Anti-pattern | Why it is wrong | Proper approach |
| --- | --- | --- |
| `retryCount = rollbackCount` | Rollbacks have multiple causes | Instrument the retry engine separately |
| `retryCount = onError callbacks` | Terminal failures have no follow-up retry | Name as attempt failures or measure actual retry starts |
| `skipCount = filterCount + skipCount` | Filters are not skip errors | Report filters separately |
| Reading skip counts from a pod Counter after restart | In-memory counters reset/diverge from metadata | `JobExplorer` + business audit |
| Summing manager aggregate and worker counters | Double-counts partition skips | Pick a single reporting source |
| Summing executions and calling them unique records | Retries/restarts can reprocess the same key | Deduplicate by business key |
| `skip(Exception.class)` | DB errors can be discarded like bad data | Classify specifically and restrictively |
| Unbounded `retry(Exception.class)` | Poison items, retry storms | Budgets/backoff/exhaustion alerts |
| Ignoring skip stage | Cannot tell parser, processor, or writer apart | Analyze read/process/write separately |
| Putting item IDs in Micrometer tags | High cardinality and data leakage | Controlled logs/audits |
| Storing large error lists in `ExecutionContext` | Bloats metadata, slows restarts | Quarantine table/object store |
| Treating `StepExecution.COMPLETED` as valid data | Skips may be allowed, side effects may be wrong | Business reconciliation |
| Treating broker redelivery as an item retry | Different unit and lifecycle | Separate metrics + idempotency |
| Assuming `SkipListener` external metrics are atomic with DB | Crash/rollback causes drift | Transactional audit/deduplication |
| Using `long++` counter in a singleton listener | Race condition in multi-threaded Steps | `MeterRegistry`/proper atomic counters |
| Skipping writer rollback checks when testing skips | Can leave partial output | Integration transaction fault injection |
| Adding workers when DB is already deadlocking | Worsens retry storms | Tune workload, indexes/locks/pools |
| Changing `skipLimit` and restarting without auditing | Risks losing business records | Quality gates and runbooks |

## 34. Production Checklist: Skip Count and Retry Count

- [ ] Distinguished skip, retry, rollback, filter, terminal failure, and broker redelivery.
- [ ] `readSkipCount`, `processSkipCount`, `writeSkipCount`, and `skipCount` are read from `StepExecution` for the right execution.
- [ ] `rollbackCount` and `filterCount` are not treated as retry or skip counts respectively.
- [ ] Retry metrics have clear names/units: failed attempts, actual retry attempts, exhausted operations.
- [ ] `RetryListener.onError` counter is not labeled actual retries without verifying semantics.
- [ ] `retryLimit`/`skipLimit` policies are tested on the running framework version.
- [ ] Skippable errors reflect **explicit business decisions**, not blanket `skip(Exception.class)`.
- [ ] Transient errors have bounded retries with backoff/jitter/throttling where appropriate.
- [ ] No uncontrolled nested retries across Batch, client, and broker.
- [ ] `StepExecutionListener`/`SkipListener` are configured and do not log sensitive data.
- [ ] Micrometer counters use low-cardinality tags without `JobExecutionId`/`itemId`/exception messages.
- [ ] Separated `StepExecution` metadata from non-transactional event metrics.
- [ ] If unique skipped business records must be audited, durable quarantine/dedupe exists.
- [ ] Retry metrics are not mixed with broker redeliveries or Job restarts.
- [ ] Multi-threaded Step listeners are thread-safe with no unprotected mutable singleton counters.
- [ ] Partitioning reports avoid double-counting manager aggregates and worker `StepExecution`s.
- [ ] Remote partition worker Step counters are tracked with accurate `JobRepository`/Step identity.
- [ ] Remote chunking separates manager counters from worker handler telemetry.
- [ ] `JobInstance`/`JobExecution`/`StepExecution` IDs are tracked separately across restarts.
- [ ] Input snapshots, partition mappings, and business keys remain stable across replays.
- [ ] Writers are idempotent or have dedupe/compensation for side effects.
- [ ] Tested read/process/write skips, filters, and retry success/exhaustion.
- [ ] Tested rollbacks, crashes, restarts, out-of-order multi-threaded commits, and redeliveries.
- [ ] Dashboards cover skip quality, retry pressure, committed throughput, and broker metrics.
- [ ] Alerts exist for error budgets/exhaustion, alongside runbooks and pre-publish business reconciliation.

## 35. Self-Check Questions and Exercises

1. Which counters are combined to compute `StepExecution.getSkipCount()`?
2. Why is `filterCount` not included in skip counts?
3. If `retryLimit(3)` runs under a `SimpleRetryPolicy` with 3 max attempts, what is the maximum number of retry attempts after the initial try?
4. An item fails twice and succeeds on the third try: how many failed attempts, actual retries, and skips occurred?
5. An item fails all three attempts and the policy exhausts: why can the `RetryListener.onError` count exceed actual retry attempts?
6. Why does `rollbackCount` not equal total retry attempts?
7. Can an `InvalidOrderException` be both retried and skipped? Which policy governs this?
8. Why does `skipLimit(10)` not mean 10 skipped items per stage?
9. If a Step filters 100 records via `processor` returning `null`, should that be counted as 100 process skips?
10. On a read skip, when the reader cannot parse an item, what should you use to build a stable audit key?
11. If `SkipListener` emits a metric and the JVM crashes before commit, can it diverge from `StepExecution.skipCount`? Why?
12. When the manager aggregates `skipCount=12` and 3 partition workers also sum to 12 skips, should a dashboard sum them to 24?
13. A `JobInstance` restart creates a new `JobExecution` and reprocesses items. How do you determine the **number of unique business records** skipped?
14. Does a remote chunking worker automatically expose a worker `StepExecution` with `getProcessSkipCount()` to read?
15. How can HTTP client retries multiply with Spring Batch retries?
16. In a pipeline with 100 inputs, 2 read skips, 3 process skips, 5 filters, and 1 write skip, why is the expected output 89 if every valid input produces one output?
17. Design an integration test for retry exhaustion, then verify Step failure, `JobRepository` counters, and target data.
18. A Step finishes `COMPLETED` with total skips = 500; what conditions would you verify before publishing downstream?
19. Why should you avoid putting `orderId` or `correlationId` as tags on Micrometer `Counter`s?
20. When retry pressure increases while committed throughput drops, which bottlenecks should you check before increasing concurrency?

## Conclusion

**Skip count reflects errors Spring Batch is allowed to bypass; retry count reflects operations re-attempted under system-defined mechanisms and observation units.** `StepExecution` already exposes `readSkipCount`, `processSkipCount`, `writeSkipCount`, and total `skipCount`, whereas it has no equivalent durable `retryCount` field out of the box. `RollbackCount`, `filterCount`, and broker redeliveries are all **distinct from retry attempts**.

To operate Spring Batch at scale, measure **each skip stage separately**, instrument retries accurately, bound skip/retry budgets, avoid high-cardinality tags, and separate manager/worker metadata across restarts. Finally, **never substitute error counters for proof of data correctness**: combine `JobExplorer`, verified instrumentation, fault injection, quarantine/idempotent writers, and business reconciliation to ensure work completes without losing or duplicating business effects.
