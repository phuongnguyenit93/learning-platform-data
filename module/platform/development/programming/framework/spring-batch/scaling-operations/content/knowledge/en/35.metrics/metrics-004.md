# Commit Count and Rollback Count in Spring Batch: Reading Transaction Metrics Correctly When Scaling

> **Chapter:** Metrics  
> **Scope:** Measuring, interpreting, and operating the two `StepExecution` counters `commitCount` and `rollbackCount` when Spring Batch runs chunk-oriented steps, retry/skip, multi-threaded steps, parallel steps, partitioning, and remote processing. Examples use **Spring Batch 5.2.x**, Java 17, Spring JDBC, PostgreSQL, and Micrometer.  
> **Practical goal:** Avoid confusing transaction counts with item counts, pinpoint bottlenecks caused by rollbacks/retries, query metadata safely, and build dashboards without double-counting.

## 1. Scenario: Throughput Drops Even Though Item Count Does Not Change

A job ingests 2 million records across four partitions writing to PostgreSQL. After increasing workers from 4 to 12, runtime **increases**, even though CPU is not saturated. The dashboard shows:

```text
Run A: 4 worker threads
  writeCount    = 2,000,000
  commitCount   = 10,100
  rollbackCount = 30
  elapsed       = 18 minutes

Run B: 12 worker threads
  writeCount    = 2,000,000
  commitCount   = 10,320
  rollbackCount = 2,200
  elapsed       = 26 minutes
```

These are **hypothetical figures for learning how to read metrics**, not a real benchmark. The sharp jump in `rollbackCount` raises suspicion of DB lock contention, deadlocks, write errors, or retry/skip mechanisms reprocessing repeatedly. Meanwhile, `commitCount` can also shift due to chunk size, recovery scans, or partition structure.

If you look only at `writeCount`, both runs processed the same number of items and appear equivalent. If you look only at thread count, Run B looks like it should be faster. The two transaction counters help answer a different question: **How many times did the system have to open and terminate successful or failed transactions to process that volume of items?**

**Key point:** Commit/rollback counts are **Spring Batch metadata counters**, not database-wide transaction counters, and not counts of written items, errors, retries, or dead-letter messages.

## 2. What Do commitCount and rollbackCount Exactly Mean?

Under the Spring Batch 5.2 domain model:

| `StepExecution` property | Meaning | What it does NOT mean |
| --- | --- | --- |
| `getCommitCount()` | Number of step-managed transactions committed in that execution | Number of inserted rows, successful items, or writer invocations |
| `getRollbackCount()` | Number of times a step-managed business transaction rolled back in that execution | Number of skipped items, exact retry attempts, or application-wide transaction rollbacks |
| `getReadCount()` | Number of items successfully read per Batch semantics | Number of committed target DB rows |
| `getWriteCount()` | Number of items successfully written per the Batch contract | Number of new physical INSERTs when an idempotent writer no-ops |
| `getFilterCount()` | Number of items filtered by the processor returning `null` | Skips caused by exceptions |
| `getReadSkipCount()` | Number of items skipped during read | Read retries |
| `getProcessSkipCount()` | Number of items skipped during process | Failed processor invocations |
| `getWriteSkipCount()` | Number of items skipped during write | Writer transaction rollbacks |

In Java 5.2 code, read the two counters with:

```java
long commits = stepExecution.getCommitCount();
long rollbacks = stepExecution.getRollbackCount();
```

Both are tied to **one specific `StepExecution`** stored in metadata. When a job restarts, a new `JobExecution` typically creates new `StepExecution`s for the steps that need to run again. Do not treat the new run's counter as a continuation of the **same old execution ID**.

### Why Does commitCount Not Equal writeCount?

A single chunk may write **200 items** and then commit **one transaction**. That unit of work can increment `writeCount` by 200 while `commitCount` typically increments by 1. With a writer using `ON CONFLICT DO NOTHING`, all 200 items are accepted by the writer even though only 170 new rows are inserted. The framework can still record `writeCount=200` for the items Batch considers successfully written.

### Why Does rollbackCount Not Equal retryCount?

A write error can roll back the chunk, after which the framework retries, scans item-by-item to isolate skippable errors, or fails the step on an infrastructure error. Those paths can produce multiple rollbacks for the same item/chunk. Conversely, a retry inside an HTTP client may not cause a corresponding chunk transaction rollback.

**Therefore: `rollbackCount` measures transaction rollback pressure in the step; to know exact retry attempts, instrument the retry policy/listener separately.**

## 3. Chunk Lifecycle and Where Counters Are Updated

Chunk-oriented processing handles a batch of items within a transaction boundary managed by `TaskletStep`/the transaction manager:

```mermaid
flowchart TD
    START["Start StepExecution"] --> BEGIN["BEGIN chunk transaction"]
    BEGIN --> READ["Read items up to chunk boundary"]
    READ --> PROCESS["Process / filter"]
    PROCESS --> WRITE["ItemWriter.write(chunk)"]
    WRITE -->|Succeeded| META["Apply StepContribution<br/>update ExecutionContext/metadata"]
    META --> COMMIT["COMMIT transaction"]
    COMMIT --> C["commitCount increments for valid commit"]
    C --> NEXT{"More work?"}
    NEXT -->|Yes| BEGIN
    NEXT -->|No| END["End StepExecution"]
    WRITE -->|Exception requiring rollback| RB["ROLLBACK chunk transaction"]
    RB --> R["rollbackCount reflects rollback"]
    R --> RETRY{"Retry/skip/recovery<br/>still permitted?"}
    RETRY -->|Yes| BEGIN
    RETRY -->|No| FAIL["Step FAILED"]
```

This is a **conceptual diagram**, not a detailed trace of every `TaskletStep` execution path. Spring Batch includes buffering, `StepContribution`, listener hooks, write scanning, and in-transaction repository updates; counter updates and commit-failure recovery are internal framework responsibilities.

Key points:

1. A chunk is usually processed inside **one transaction**; when an error triggers rollback, DB writes participating in that transaction are undone.
2. A successful commit does not necessarily contain **exactly `chunkSize` items**, because the final chunk may have fewer items, items may be filtered/skipped, or a transaction may serve a final check iteration.
3. A custom `TaskletStep` may use one transaction per tasklet iteration with **no read/write item counts**.
4. A worker `StepExecution` can span many chunk transactions. In a multi-threaded step, multiple chunks of the same execution may run concurrently.
5. If different datasources/transaction managers are used for metadata and output, do not assume every counter strictly matches side effects committed elsewhere.
6. When commit fails or has an uncertain outcome, metadata may also need recovery; never infer transaction state from a number just observed in memory.

## 4. Why chunkSize Does Not Strictly Determine commitCount

Suppose there are 1,000 items and `chunk(100)`. A learner might calculate:

\[
\left\lceil \frac{1000}{100} \right\rceil = 10
\]

and conclude `commitCount` **must equal 10**. That is an **estimate of full item groups**, not a Spring Batch invariant.

A `TaskletStep` may run an extra iteration/transaction to detect that the reader is exhausted; the final chunk may be empty or smaller than the commit interval; callbacks, readers, filters, and skips affect execution flow. Thus, actual commit count may **not equal** the ceiling division above.

| Scenario | Why does commitCount change? |
| --- | --- |
| Final chunk has 37 items | Needs a transaction for the final chunk |
| Reader needs one read to confirm source exhaustion | May execute an extra transaction cycle writing zero items |
| Processor filters items | Number of items actually sent to writer differs from `readCount` |
| Writer hits errors with skip recovery | Framework may isolate items, executing multiple smaller transactions |
| Retries after rollback | Failed attempts increase `rollbackCount`; eventual success adds a commit |
| Tasklet loops multiple times | Each tasklet iteration has a transaction independent of item counts |
| Part of input committed before restart | New execution processes only the remaining portion |
| Multiple partitions | Each worker step has its own counters; manager may aggregate |

**How to verify:** Do not assert `commitCount == ceil(writeCount/chunkSize)` in production tests. Verify final data correctness, expected variance bounds, and actual transaction traces.

## 5. Rollback Can Be Normal Recovery, Not Step FAILED

A chunk contains items `[A, B, C, D]`:

```text
BEGIN TX #1
  write A
  write B
  write C → deadlock
ROLLBACK TX #1

Apply retryLimit/backoff per policy

BEGIN TX #2
  write A, B, C, D (or appropriate framework recovery path)
COMMIT TX #2
```

At the end, the step can completely legitimately have:

```text
BatchStatus  = COMPLETED
rollbackCount > 0
commitCount   > 0
```

`rollbackCount > 0` is not automatically a critical alarm if the system expects a small amount of transient errors and recovers. Conversely, a step that `FAILED` on a validation error **before any chunk transaction began** may have `rollbackCount = 0`.

**Never use a single rule `rollbackCount > 0 → job failed`.** Combine final status, exception family, retry exhaustion, skips, chunk duration, and business reconciliation.

### PostgreSQL Errors Often Require a Fresh Transaction

For example, a deadlock or SQL error marks a PostgreSQL transaction as aborted. Catching the exception and retrying SQL inside the **same broken transaction** will only cause further errors. Spring Batch must roll back the chunk transaction and retry inside a valid transaction per the retry policy.

`rollbackCount` reflects rollbacks managed by the step, but **does not by itself prove** a retry ran inside a proper fresh transaction; that must be verified with integration tests.

## 6. Relationship with retryLimit and skipLimit

Both transaction counters are valuable for diagnosing retries/skips, yet **they do not replace** those policies:

```java
.faultTolerant()
.retry(CannotAcquireLockException.class)
.retryLimit(3)
.skip(InvalidInvoiceException.class)
.skipLimit(5)
```

In Spring Batch 5.2, `retryLimit(3)` allows at most **three attempts including the initial try** per item in the retry context, not three extra retries. `skipLimit(5)` caps skips per `StepExecution`.

Example scenario table:

| Scenario | commitCount | rollbackCount | Skip counters | Possible outcome |
| --- | --- | --- | --- | --- |
| No errors, chunks commit | Increments per transaction | Usually does not increment | 0 | COMPLETED |
| Writer deadlock, retry succeeds | Increments on commits | May increment | 0 | COMPLETED |
| One bad item in processor, skipped | Transactions still commit | Depends on rollback/recovery path | `processSkipCount` increments | COMPLETED |
| Writer error triggers write scan to skip | May have multiple small commits | May have multiple rollbacks | `writeSkipCount` increments | COMPLETED |
| Retry exhausted, not skippable | Only prior transactions commit | Increments when error rolls back | May be 0 | FAILED |
| Missing table error before step starts | May be 0 | May be 0 | 0 | FAILED |
| HTTP client retries GET 3 times inside processor | May be one chunk TX | May be 0 if processor does not throw to Step | 0 | COMPLETED |
| Broker redelivery from lost ACK | Depends on worker protocol | Not automatically reflected in same `StepExecution` | Depends on processing | May be ambiguous |

The "possible" wording is intentional: **behavior depends on exception phase, transaction boundaries, fault tolerance, and version/runtime**. Do not turn this table into rigid numerical formulas.

### Write Scanning Makes commitCount Look "Strange" Yet Valid

When a writer receives a chunk containing a skippable failing item, Spring Batch fault tolerance can split/re-scan to isolate the offending item. Extra small transactions during recovery can push `commitCount` higher than the chunk count implied by `chunkSize`.

Do not disable retry/skip just to make a `commitCount` chart look prettier. First evaluate whether business rules allow omitting items, error quarantine, idempotency, and transaction cost.

## 7. Reading Counters with StepExecutionListener

A simple way to record end-of-step counts is `StepExecutionListener.afterStep`.

```java
package com.example.batch.metrics;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public class StepTransactionSummaryListener
        implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(StepTransactionSummaryListener.class);

    @Override
    public ExitStatus afterStep(StepExecution stepExecution) {
        long commits = stepExecution.getCommitCount();
        long rollbacks = stepExecution.getRollbackCount();

        log.info(
            "jobExecutionId={} stepExecutionId={} step={} " +
            "status={} commits={} rollbacks={} read={} written={} " +
            "filtered={} readSkip={} processSkip={} writeSkip={}",
            stepExecution.getJobExecutionId(),
            stepExecution.getId(),
            stepExecution.getStepName(),
            stepExecution.getStatus(),
            commits,
            rollbacks,
            stepExecution.getReadCount(),
            stepExecution.getWriteCount(),
            stepExecution.getFilterCount(),
            stepExecution.getReadSkipCount(),
            stepExecution.getProcessSkipCount(),
            stepExecution.getWriteSkipCount());

        // null preserves the current ExitStatus.
        return null;
    }
}
```

Register it on the step:

```java
@Bean
Step importInvoicesStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("invoiceReader") ItemReader<Invoice> reader,
        @Qualifier("invoiceWriter") ItemWriter<Invoice> writer,
        StepTransactionSummaryListener listener) {

    return new StepBuilder("importInvoicesStep", repository)
            .<Invoice, Invoice>chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .listener(listener)
            .build();
}
```

The `Step` bean snippet is a **Spring Batch 5.2 configuration fragment**: `Invoice`, reader, writer, `JobRepository`, and transaction manager must be declared by your application.

**Limitations to understand:**

1. `afterStep` runs when the framework finishes the step normally or along an error path while the process is still alive; if the JVM gets `kill -9`, the listener may not run and the final log will not exist.
2. This **reads a snapshot of counters**, not incrementing metrics or altering lifecycle.
3. `StepExecutionListener.afterStep` should not mutate `commitCount`/`rollbackCount` just to make a dashboard look right; the framework owns those counters.
4. `afterStep` runs near the end of the step lifecycle, and final metadata persistence depends on repository lifecycle. Do not treat an `afterStep` log as proof that business DB output has been reconciled.
5. Attaching a listener to a partition manager can observe **aggregated counts**, unlike a listener on each worker partition.

## 8. Observing Each Chunk with ChunkListener

`ChunkListener` in Spring Batch 5.2 has these callbacks:

- `beforeChunk(ChunkContext)`: before chunk processing, **inside the transaction**.
- `afterChunk(ChunkContext)`: after the chunk, **outside the transaction**, on the success path.
- `afterChunkError(ChunkContext)`: on the chunk rollback path; per Javadoc, the callback occurs after rollback, though transaction-bound resources may still be active.

This is a useful hook for observing state, not a reason to hand-write metadata.

```java
package com.example.batch.metrics;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.stereotype.Component;

@Component
public class ChunkTransactionLogListener implements ChunkListener {

    private static final Logger log =
            LoggerFactory.getLogger(ChunkTransactionLogListener.class);

    @Override
    public void afterChunk(ChunkContext context) {
        logCounts("AFTER_CHUNK", context);
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        logCounts("AFTER_CHUNK_ERROR", context);
    }

    private void logCounts(String phase, ChunkContext context) {
        StepExecution step =
                context.getStepContext().getStepExecution();

        log.debug(
            "phase={} jobExecutionId={} stepExecutionId={} " +
            "step={} commits={} rollbacks={} read={} write={}",
            phase, step.getJobExecutionId(), step.getId(),
            step.getStepName(),
            step.getCommitCount(), step.getRollbackCount(),
            step.getReadCount(), step.getWriteCount());
    }
}
```

Register the listener:

```java
new StepBuilder("importInvoicesStep", repository)
        .<Invoice, Invoice>chunk(200, transactionManager)
        .reader(reader)
        .writer(writer)
        .listener(chunkTransactionLogListener)
        .build();
```

**Do not put business writes inside `afterChunkError`** just to "log errors into the same DB": the previous transaction may already be rolled back or in an invalid state. If durable independent auditing is required, use a separate transaction with clear semantics, and **never write a "success" marker before the chunk commits**. For normal logging/metrics, use a logging system or out-of-transaction telemetry.

### Is Per-Chunk Logging Expensive?

With 100 million items and chunk size 100, there can be roughly **1 million** chunk callbacks, excluding recovery. Writing an INFO log per chunk can create heavy I/O overhead.

Prefer to:

- Log DEBUG/SAMPLED per chunk.
- Log INFO summaries per `StepExecution`.
- Feed timing and load numbers into Micrometer.
- Record detailed error causes in separate structured logs when retries/rollbacks spike abnormally.

**Warning:** `afterChunkError` does not mean "one failed item." It can be invoked during rollback/recovery paths; callback counts do not always equal `rollbackCount` across all configurations.

## 9. Reading Metadata with JobExplorer While a Job Is Running

If dashboards or runbooks need saved state, use `JobExplorer` instead of directly reading a `StepExecution` object being mutated live by a worker.

```java
package com.example.batch.metrics;

import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.stereotype.Service;

@Service
public class StepCountersQueryService {

    private final JobExplorer jobExplorer;

    public StepCountersQueryService(JobExplorer jobExplorer) {
        this.jobExplorer = jobExplorer;
    }

    public record StepCounters(
            long jobExecutionId,
            long stepExecutionId,
            String stepName,
            String status,
            long commits,
            long rollbacks,
            long read,
            long written,
            long skipped) {}

    public StepCounters find(
            long jobExecutionId,
            long stepExecutionId) {

        StepExecution step =
                jobExplorer.getStepExecution(
                        jobExecutionId, stepExecutionId);

        if (step == null) {
            throw new IllegalArgumentException(
                    "StepExecution not found or not in JobExecution");
        }

        return new StepCounters(
                jobExecutionId,
                stepExecutionId,
                step.getStepName(),
                step.getStatus().name(),
                step.getCommitCount(),
                step.getRollbackCount(),
                step.getReadCount(),
                step.getWriteCount(),
                step.getSkipCount());
    }
}
```

Benefits:

- Reads metadata via the Spring Batch API rather than guessing SQL structures.
- Returns a typed DTO for monitors or REST APIs.
- Does not modify `JobRepository` or touch checkpoints.
- Works for finished steps even after the worker process is gone.

**Limitations:** `JobExplorer` data is a **persisted snapshot**, which can lag behind in-memory counters or the business DB. In a multi-threaded step, metadata may update at commit boundaries; changes are not guaranteed to appear instantaneously. If a worker crashes mid-transaction or mid-metadata update, reconcile state and input/output rather than trusting only the final snapshot.

**Do not poll too aggressively** when there are thousands of partitions: querying `JobRepository` multiple times per second from a dashboard can help exhaust the DB pool used by the batch workload itself.

## 10. Read-Only Queries Against BATCH_STEP_EXECUTION

Spring Batch stores transaction counts in the `BATCH_STEP_EXECUTION` metadata table (when using JDBC `JobRepository` with default schema/table prefix).

Read-only PostgreSQL/SQL example:

```sql
SELECT
    s.STEP_EXECUTION_ID,
    s.JOB_EXECUTION_ID,
    s.STEP_NAME,
    s.STATUS,
    s.COMMIT_COUNT,
    s.ROLLBACK_COUNT,
    s.READ_COUNT,
    s.WRITE_COUNT,
    s.FILTER_COUNT,
    s.READ_SKIP_COUNT,
    s.PROCESS_SKIP_COUNT,
    s.WRITE_SKIP_COUNT,
    s.START_TIME,
    s.END_TIME,
    s.LAST_UPDATED
FROM BATCH_STEP_EXECUTION AS s
WHERE s.JOB_EXECUTION_ID = ?
ORDER BY s.STEP_EXECUTION_ID;
```

The `?` is a `PreparedStatement`-style bind parameter; **do not** interpolate execution IDs from REST requests via string concatenation.

SQL example joining job name:

```sql
SELECT
    i.JOB_NAME,
    e.JOB_EXECUTION_ID,
    e.STATUS AS JOB_STATUS,
    s.STEP_EXECUTION_ID,
    s.STEP_NAME,
    s.STATUS AS STEP_STATUS,
    COALESCE(s.COMMIT_COUNT, 0) AS COMMIT_COUNT,
    COALESCE(s.ROLLBACK_COUNT, 0) AS ROLLBACK_COUNT
FROM BATCH_JOB_INSTANCE AS i
JOIN BATCH_JOB_EXECUTION AS e
  ON e.JOB_INSTANCE_ID = i.JOB_INSTANCE_ID
JOIN BATCH_STEP_EXECUTION AS s
  ON s.JOB_EXECUTION_ID = e.JOB_EXECUTION_ID
WHERE e.JOB_EXECUTION_ID = ?
ORDER BY s.STEP_NAME, s.STEP_EXECUTION_ID;
```

**SELECT only.** Never manually edit `COMMIT_COUNT`, `ROLLBACK_COUNT`, `VERSION`, `STATUS`, or `LAST_UPDATED` to prettify numbers; doing so can break `JobRepository` optimistic locking and restarts.

### Per-Run Metrics, Not Automatic Accumulation Across Restarts

`BATCH_JOB_EXECUTION` can hold multiple rows for the same `JobInstance` upon restarts. Each `BATCH_STEP_EXECUTION` row belongs to one specific `JOB_EXECUTION_ID`. If you want **total attempted work** across restarts, define explicitly whether executions should be summed and exclude manager aggregates/duplicate work.

For business throughput, reconcile actual output by business event key. Summing `writeCount` across all `JobExecution`s can **double-count** replayed items, even when idempotency keeps only one output row.

## 11. A Worked Calculation Example with Explicit Limits

Suppose a finished `StepExecution` reports:

```text
readCount     = 200,000
writeCount    = 190,000
filterCount   =  10,000
commitCount   =     970
rollbackCount =      30
status        = COMPLETED
elapsed       = 600 seconds
chunkSize     = 200
```

From these two counters, you can compute several **diagnostic indicators**, without labeling them "item error rate."

### 11.1. Rollback Pressure Ratio by Transaction Outcomes

\[
p_{\text{rollback}} =
\frac{\text{rollbackCount}}
{\text{commitCount}+\text{rollbackCount}}
\]

With the illustrative numbers:

\[
p_{\text{rollback}} = \frac{30}{970+30} = 0.03 = 3\%
\]

**This is an operational proxy**, not "3% corrupt items," not the failure probability of a single item, and not the error rate of the entire DB. Counted attempts, internal commits/rollbacks, and callbacks have different semantics across step types and configurations.

When the denominator is 0, the metric is **undefined**; do not report 0% to disguise a job that has not run.

### 11.2. Successful Writer Items per Commit (Approximate)

\[
a = \frac{\text{writeCount}}{\text{commitCount}}
= \frac{190000}{970} \approx 195.9
\]

This value is **not the actual chunk size**: a commit may serve a final empty read iteration, filtering/skipping, or recovery; the writer may also no-op duplicates. It only helps spot glaring anomalies—for instance, `a` dropping sharply while `chunkSize` stays constant.

### 11.3. Throughput by Batch-Recorded Items

\[
q_{\text{batch}} =
\frac{\text{writeCount}}{\text{elapsed seconds}}
= \frac{190000}{600}
\approx 316.7\ \text{items/s}
\]

This is throughput **according to `writeCount` metadata**, not necessarily newly inserted business rows. If the writer uses `ON CONFLICT DO NOTHING` or external APIs, measure `newlyApplied`/business outcomes separately.

### 11.4. Rollbacks per 1,000 Commits

\[
r_{1000} =
1000 \times \frac{\text{rollbackCount}}
{\max(1,\text{commitCount})}
\]

Here: `1000 × 30 / 970 ≈ 30.93` rollbacks per 1,000 commits. This metric compares runs **with the same configuration**, not failure probability.

**No single formula from `commitCount` + `rollbackCount` yields the number of lost rows.**

## 12. Common Dashboard Formula Mistakes

| Wrong formula / conclusion | Why is it wrong? | Correct interpretation |
| --- | --- | --- |
| `commitCount = writeCount` | One commit can write many items | The two counters measure different units |
| `commitCount = ceil(readCount/chunkSize)` | Final/empty iterations, skips/recovery, tasklets occur | Only a rough workload estimate |
| `rollbackCount = retry attempts` | Retries can happen in processor/client/broker, recovery creates rollbacks | Instrument retries separately |
| `rollbackCount = skipped items` | Skips can happen after varying numbers of rollbacks | Use skip counters and quarantine |
| `commitCount - rollbackCount = total success` | Neither counter is item success/failure | Read status, `writeCount`, and business outcomes |
| `rollbackCount > 0 → BatchStatus.FAILED` | Retry/skip can recover | Combine status and error family |
| `rollbackCount = 0 → no errors` | Errors can occur before TX, outside Step, or inside clients | Track exceptions/health separately |
| `writeCount = rows inserted` | Writer may no-op duplicates, upsert, or write multiple tables | Reconcile DB business keys |
| `sum(all step rows) = job totals` | Manager partition may already aggregate worker totals | Pick a single aggregation level |
| `commitCount increased = all DB side effects committed` | External resources/multi-transaction/uncertain outcomes exist | Idempotency and reconciliation |

**Never use transaction counters as your sole data-quality criterion.** A `COMPLETED` job with `rollbackCount=0` can still suffer from upstream bugs, masked duplicates, bad mapping, or dropped items due to buggy reader/checkpoint design.

## 13. Multi-threaded Step: One StepExecution, Many Chunk Transactions

With a `TaskExecutor`, a chunk-oriented step can run multiple chunks **inside the same `StepExecution`**. Each chunk gets its own transaction while counters aggregate into the same step metadata object/row.

```mermaid
flowchart LR
    S["StepExecution ID=501"] --> EX["TaskExecutor<br/>4 worker threads"]
    EX --> A["Thread A<br/>chunk 1 / TX-A"]
    EX --> B["Thread B<br/>chunk 2 / TX-B"]
    EX --> C["Thread C<br/>chunk 3 / TX-C"]
    EX --> D["Thread D<br/>chunk 4 / TX-D"]
    A --> DB[("Business database")]
    B --> DB
    C --> DB
    D --> DB
    DB -. "deadlock" .-> C
    A --> SE[("BATCH_STEP_EXECUTION<br/>commit/rollback metadata")]
    B --> SE
    C --> SE
    D --> SE
```

**Implications when reading counters:**

- `rollbackCount` may increment from a chunk on thread C while A/B/D keep committing.
- If `commitCount` increases, do not conclude all threads have finished.
- With multi-threading, commit order can differ from item read order.
- A single `StepExecution` does not automatically give each thread a separate checkpoint; readers/state must be thread-safe and restart-safe.
- `JobRepository` can experience metadata contention if `StepExecution` updates are not properly coordinated.
- `TaskletStep` and Spring Batch include certain synchronization, but **do not automatically make arbitrary custom readers/processors/writers thread-safe**.

### Measuring the Right Bottleneck

If scaling workers from 4 to 16 causes `rollbackCount` to jump, measure simultaneously:

1. DB lock waits/deadlocks and connection pool pending requests.
2. Executor queue depth and active threads.
3. Chunk duration p50/p95/p99.
4. Retry attempts and exception types.
5. Item throughput and newly applied business rows.
6. CPU, memory, disk I/O, and skew by business key.

Do not raise `retryLimit` to hide continuous contention if the cause is a **hot row** or inconsistent lock ordering.

## 14. Partitioning: The Manager and Worker Double-Counting Trap

In partitioning, `PartitionStep` acts as the **manager**; each partition has its own worker `StepExecution`.

Example:

```text
loadManager             : commitCount=40, rollbackCount=4
loadWorker:partition0   : commitCount=10, rollbackCount=1
loadWorker:partition1   : commitCount=10, rollbackCount=0
loadWorker:partition2   : commitCount=10, rollbackCount=2
loadWorker:partition3   : commitCount=10, rollbackCount=1
```

Here, assume `loadManager` uses `DefaultStepExecutionAggregator` to sum child counters. The manager can show **40 commits and 4 rollbacks, matching the sum of the workers**.

If a dashboard runs:

```sql
SELECT
    SUM(COMMIT_COUNT) AS commits,
    SUM(ROLLBACK_COUNT) AS rollbacks
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?;
```

the result will be **80 commits and 8 rollbacks** — **double-counting** workers + manager, not 40 extra real business transactions.

Spring Batch 5.2 provides `DefaultStepExecutionAggregator`; the Javadoc confirms `commitCount`, `rollbackCount`, and similar counters are aggregated **by addition** from child executions into the manager `StepExecution`.

### Aggregation Rule

Pick **one** of the two scopes for reporting:

- **Manager aggregate:** Use the manager `StepExecution` as the partition work summary once its implementation and aggregation timing are verified.
- **Worker leaves:** Sum **only the participating child `StepExecution`s**, useful for finding which partition has high rollbacks.

Never sum both. Never mix `StepExecution`s from a **previous `JobExecution`** into a new execution unless a dashboard intentionally displays total retries/restarts.

SQL example fetching each worker partition using an application step-naming convention:

```sql
SELECT STEP_EXECUTION_ID, STEP_NAME, STATUS,
       COMMIT_COUNT, ROLLBACK_COUNT,
       READ_COUNT, WRITE_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
  AND STEP_NAME LIKE 'loadWorker:partition%'
ORDER BY STEP_NAME;
```

The `LIKE` clause is an **example based on this lesson's convention**. If partitions are named differently or other flows exist, filter by actual topology and metadata instead of assuming every name ends with `:partitionN`.

### Data Skew

If `partition0` has `rollbackCount=250` while all other partitions have 0, possible causes include:

- `partition0`'s key range contains many duplicate/hotspot events.
- DB contention with another concurrent flow.
- A data shard/file has bad records or uneven volume.
- `partition0`'s writer uses a misconfigured connection/transaction.

Use a per-partition table to isolate the issue; looking only at the manager aggregate loses that context.

## 15. Parallel Steps and Remote Chunking: Know Whose Counters You Are Reading

### Parallel Steps

Two independent flows have separate `StepExecution`s. There is no mandatory aggregating manager step like `PartitionStep`, yet summing counters still requires checking:

- Do both flows operate on the **same business events**?
- Does the first step read/write staging while the second publishes, each with its own transactions?
- Does "total job transactions" mean staging plus publish, or target output only?

If the same record is written across two stages, the combined `writeCount` of both steps is **not** unique business records. Likewise, commit totals describe transaction activity across phases, not business units.

### Remote Partitioning

A worker `StepExecution` can run on another JVM and report status back to the manager. With a shared repository or compatible partition handler protocol, the manager can aggregate workers.

If connectivity drops after the worker committed but before the reply arrives, an **unknown outcome** can occur; `JobRepository`/status and the business database need reconciliation. Never conclude from "manager `rollbackCount=0`" that no worker had errors.

### Remote Chunking

In remote chunking, the manager sends `ChunkRequest`s and receives `ChunkResponse`s. A worker may be a Spring Integration listener invoking `ChunkProcessor`, **not automatically a `TaskletStep` with its own `StepExecution` per request**.

```mermaid
sequenceDiagram
    participant M as Manager Step
    participant Q as Message broker
    participant W as Worker listener
    participant DB as Business database
    M->>Q: ChunkRequest #42
    Q->>W: Deliver request
    W->>DB: Business writes (worker TX if configured)
    DB-->>W: COMMIT
    Note over W: Reply/ACK may be lost
    Q->>W: Redelivery per broker policy
    W->>DB: Idempotent replay
    W-->>M: Correlated ChunkResponse
```

**Do not equate:**

- the manager step's `commitCount`;
- the number of physical transactions committed by workers;
- the number of chunk messages delivered/ACKed by the broker;
- the number of times a remote API executed side effects.

Each system has its own transaction and retry boundaries. To know "business commits on workers," add dedicated telemetry on workers or the target DB—**do not rely solely on manager `StepExecution.commitCount`**.

## 16. Micrometer: Which Metrics Exist Out of the Box, Which Must You Add?

According to the Spring Batch **5.2** reference, the framework provides Micrometer metrics under the `spring.batch` prefix such as:

| Metric | Type | Meaning |
| --- | --- | --- |
| `spring.batch.job` | Timer | Job execution duration |
| `spring.batch.job.active` | Long-task timer | Currently active jobs |
| `spring.batch.step` | Timer | Step execution duration |
| `spring.batch.step.active` | Long-task timer | Currently active steps |
| `spring.batch.item.read` | Timer | Item read duration |
| `spring.batch.item.process` | Timer | Item process duration |
| `spring.batch.chunk.write` | Timer | Chunk write duration |

**Important:** Spring Batch 5.2 **does not list `commitCount` and `rollbackCount` as two built-in Micrometer counters** in the default metrics table. They are **`StepExecution` metadata**, so charting transaction outcomes requires reading metadata or adding application instrumentation.

### Do Not Double-Count in Micrometer

Anti-pattern:

```java
// ANTI-PATTERN: every poll adds the full cumulative value again.
Counter counter = registry.counter(
        "app.batch.rollback.total", "step", stepName);
counter.increment(stepExecution.getRollbackCount());
```

If `rollbackCount=5` and a dashboard polls 10 times, the application counter can jump to **50** even though only 5 rollbacks actually happened. Similarly, re-processed `afterStep` logs can inflate totals if summed without deduplication.

**Proper design depends on your goal:**

1. **Durable reporting:** Query `JobExplorer` or metadata SQL by execution ID, aggregating at the query layer according to topology.
2. **Live telemetry:** Instrument transaction/chunk/retry lifecycle events with an explicit convention, without assuming one callback always equals one commit/rollback.
3. **Snapshot exporter:** For Prometheus, build an exporter that snapshots and publishes gauges/derived metrics with **low-cardinality** labels, or a proper deduplicating/delta pipeline; never increment a `Counter` by the cumulative total on every poll.
4. **Event-based counters:** Increment only upon a **verified transaction event**, avoiding double-counting when listeners, recovery, or remote replies re-run.
5. **DB-backed statistics:** Prefer durable metadata as the reconciliation source for reporting rather than assuming a process-local Micrometer registry survives restarts.

### Be Careful with Metric Labels

Never add high-cardinality `jobExecutionId`, `stepExecutionId`, `eventId`, `sourceRowId`, or `partitionId` to every Prometheus label set. Keep IDs in logs/traces or on-demand query dashboards; metric labels typically use `jobName`, `stepName`, `status`, `exceptionFamily`, and worker/manager role.

With very large partitioning, creating a series for **every partition** can blow up cardinality fast. Enable detailed per-partition telemetry only when bounded or sampled.

## 17. Companion Metrics to Observe Alongside Commit/Rollback

To diagnose bottlenecks accurately, place transaction counters next to these signals:

| Group | Metric/counter | Why is it needed? |
| --- | --- | --- |
| Batch progress | `readCount`, `writeCount`, `filterCount` | Understand work volume |
| Data quality | `readSkipCount`, `processSkipCount`, `writeSkipCount` | Distinguish data errors from recovery |
| Transaction | `commitCount`, `rollbackCount` | Transaction termination pressure |
| Retry | Attempts, exhausted, backoff duration | Understand retry causes and cost |
| Latency | Chunk p50/p95/p99, writer SQL p95 | Find slow steps |
| Database | Deadlocks, lock waits, active/pending connections | Spot contention |
| Runtime | Executor active threads, queue depth | Check saturation |
| Messaging | Broker redeliveries, DLQ backlog, reply timeouts | Separate middleware from Step retries |
| Correctness | Business applied events, duplicates/conflicts, reconciliation mismatches | Verify no lost/duplicated data |
| Lifecycle | Job/step status, duration, `restartCount` | Track final success and recovery |

**Examples of combined diagnosis:**

- `rollbackCount↑` + DB deadlocks↑ + worker threads↑: suspect lock contention; reduce concurrency or fix lock ordering.
- `rollbackCount↑` + `writeSkipCount↑` + validation errors: suspect data quality / skip recovery.
- `commitCount↑` + `writeCount` flat + average items/commit↓: suspect tiny chunks, recovery scans, or many empty/low-work transactions.
- `commitCount↓` + throughput↓ + DB pool pending↑: possible connection starvation, slow I/O, or long-held locks.
- `rollbackCount=0` yet remote redelivery↑ and duplicate effects↑: issue lies in middleware/idempotency outside Step transaction counters.

These are **diagnostic hypotheses**, not causal relationships proven by a single chart.

## 18. Designing Evidence-Based Alerts, Avoiding Noise

**Do not** alert on `rollbackCount > 0` for every `StepExecution`. A single rollback from a transient deadlock can be normal and recover quickly.

Consider designing indicators around:

```text
A. rollback pressure per step/job over an observation window
B. sudden spike compared to baseline for the same workload/chunkSize
C. retry exhaustion count or consecutive rollbacks
D. chunk/step duration exceeding SLO
E. Job status FAILED, STOPPING for too long, or quality gate mismatch
```

Illustrative policy example:

| Indicator | Illustrative threshold, needs tuning | Action |
| --- | --- | --- |
| Rollback pressure > 3× baseline in 5 minutes | Only above sufficient volume to avoid noise | Check deadlocks/lock waits/concurrency |
| Retry exhausted > 0 on a payment step | Depends on data contract | Page on-call and reconcile |
| Continuous rollback streak, zero commits | Stop worker via deadline/circuit breaker | Curb retry storm, protect DB |
| Step `FAILED` | Needs investigation | Inspect side effects and restart |
| One partition's rollbacks heavily skewed vs. others | Compare per-partition volume/size | Isolate hot key / data skew |
| `COMPLETED` with business reconciliation mismatch | Threshold usually 0 for mandatory data | Block publish, reconcile |

**Thresholds are examples only**, not Spring Batch defaults. When a step just started and `commitCount=0`, never divide `rollbackCount` by 0 and fire a 100% alert; require minimum transaction sample size and observation time.

### When a Retry Storm Hits

Do not just raise `retryLimit`:

1. Cap worker concurrency and queue backlog.
2. Adjust chunk size and transaction duration based on DB metrics.
3. Apply backoff/jitter for properly classified transient errors.
4. Identify hot business keys, lock ordering, and missing indexes.
5. Review connection pool and shared DB `JobRepository` load.
6. Apply an overall deadline/circuit breaker.
7. Resume from checkpoint with an idempotent writer when needed.

## 19. Failure Scenarios and Remedies

| Symptom | Common mistake | How to handle |
| --- | --- | --- |
| Dashboard commits 2× higher than workers | Summing manager aggregate and workers | Choose one aggregation level |
| High `rollbackCount` yet job `COMPLETED` | Retry/skip recovery succeeded | Inspect cause, data quality, and latency |
| `rollbackCount=0` yet job `FAILED` | Error occurred before TX or outside chunk | Analyze stack trace and lifecycle |
| `commitCount` != `readCount/chunkSize` | Assuming every commit has one full chunk | Check final chunk, recovery, tasklets |
| `writeCount` > newly inserted rows | Idempotent writer no-op, upsert, or multiple sources | Measure business `newlyApplied` separately |
| Step restarts and counts seem reset | New `JobExecution`/`StepExecution` | Report by execution ID and instance |
| Re-run day double-counts | Summing executions without separating replays | Identify business instance and unique effects |
| Rollback metrics differ from event listener counts | Callback semantics are not 1:1 | Read `StepExecution` + instrument retry/chunk properly |
| Polled metadata and counter didn't change immediately | Persistence follows commit/repository lifecycle | Use appropriate interval; don't assume strict real-time |
| Real DB rollbacks high while Batch counter is low | Transactions outside Step or separate business DB | Inspect transaction boundaries and DB telemetry |
| Adding workers increases rollbacks | Deadlocks/lock contention | Reduce concurrency, fix lock order/indexes |
| Remote worker commits but manager misses reply | Lost reply/ACK, redelivery | Idempotency and reconciliation, don't rely on `rollbackCount` |
| `OptimisticLockingFailureException` in metadata | Concurrent updates to `StepExecution` | Investigate ownership/thread safety; never edit `VERSION` |
| False alarm from tiny sample count | Rollback ratio divided by small commit count | Add volume threshold and baseline |
| Process `kill -9` leaves no `afterStep` log | Listener does not run after JVM crash | Query `JobRepository` + orchestration logs |
| Metric `Counter` multiplies every poll | Calling `increment(total)` instead of delta | Use accurate snapshot/dedup/delta |

## 20. Testing and Fault Injection

### Exercise A — Chunk Baseline

Create a job reading 1,000 immutable records, `chunk(100)`, JDBC writer sharing the transaction manager. Read `StepExecution` and SQL metadata. Record actual `commitCount` without forcing it to be strictly 10; verify `writeCount` and business row counts.

### Exercise B — Induce a Recoverable Rollback

Use a fake writer throwing `CannotAcquireLockException` on the first attempt and then succeeding. Configure `faultTolerant().retry(...).retryLimit(3)`, and observe `rollbackCount`, `commitCount`, and `BatchStatus`. Verify zero duplicate output.

### Exercise C — Retry Exhausted

Have the writer always throw a transient error without configuring skip for it. Verify `StepExecution` is `FAILED`, counters and failure exceptions are persisted/surfaced properly, and execution does not loop infinitely.

### Exercise D — Skip After Write Failure

Include one bad item in a chunk. Configure `skip(InvalidRecordException.class)` and `skipLimit(1)`. Observe rollback/commit counts while the framework isolates the bad item; verify `writeSkipCount=1` and valid business data committed.

### Exercise E — Processor Failure

Have the processor throw `InvalidRecordException` for one item and skip it. Compare `rollbackCount` against the writer failure; observe differences in processing phase and actual callbacks.

### Exercise F — Tasklet Without Item Counts

Create a `TaskletStep` executing 3 transactional tasklet iterations without reading/writing items via `ItemReader`/`ItemWriter`. Observe `commitCount` incrementing while `readCount/writeCount=0`.

### Exercise G — Chunk Sizes 50/200/500

Keep source snapshot and worker count fixed, varying only chunk size. Measure `commitCount`, `rollbackCount`, runtime, DB lock duration, and JDBC batch I/O. Do not assume larger chunks are always optimal.

### Exercise H — Multi-threaded Step

Use pools of 1/4/8 with a JDBC writer; intentionally induce contention on a few business keys. Measure DB deadlocks/lock waits and both counters. Verify reader thread safety, commit order, and restart behavior.

### Exercise I — Partitioning and Double-Counting

Create manager `loadManager` and 4 partitions. Read per-worker and manager counters; verify manager aggregation. Write two queries and demonstrate that summing manager + workers causes double-counting.

### Exercise J — Parallel Steps

Create two independent flows running concurrently: flow A writes staging rows, flow B aggregates. Read per-step commits/rollbacks; define when summing transaction counts makes operational sense and when total `writeCount` is not unique business records.

### Exercise K — Remote Chunking

Have a worker commit business writes and then drop the reply. The broker redelivers the request; verify idempotent output, redelivered messages, manager counters, and DB telemetry. Explain why the numbers differ.

### Exercise L — Crash and Restart

Kill a worker after several chunks commit in a test environment. Read `JobRepository` before/after restart, comparing `JobExecution ID` and `StepExecution ID`; reconcile total output by stable event key.

### Exercise M — Micrometer Without Built-In Transaction Counters

Enable Spring Batch Micrometer monitoring and verify `spring.batch.step` and `spring.batch.chunk.write` timers. Read `commitCount/rollbackCount` from metadata; build a typed report that never increments a `Counter` by cumulative totals per poll.

### Exercise N — Per-Partition Dashboard

Build a dashboard with an overall manager summary and worker drill-down. Every commit/rollback figure must explicitly state which `StepExecution`, which `JobExecution` scope, and whether it is aggregated.

### Exercise O — Throughput and Rollback Pressure

From the hypothetical dataset in section 11, compute `writeCount/elapsed`, `rollbackCount/(commitCount+rollbackCount)`, and `writeCount/commitCount`. Write annotations for each metric so none are mislabeled as "data error rate."

### Exercise P — Multi-Signal Alerting

Simulate two cases: (1) low rollbacks, steady throughput, job `COMPLETED`; (2) continuously rising rollbacks, high lock waits, dropping throughput, retry exhaustion. Design alerts that distinguish the two cases.

### Acceptance Checklist

- [ ] Can distinguish `commitCount`/`rollbackCount` (transactions) from `readCount`/`writeCount` (items).
- [ ] Understands counters belong to a **`StepExecution`**, not a quota or automatic job-wide total.
- [ ] Does not assume `rollbackCount = retryCount` or `commitCount = full chunk count`.
- [ ] Reconciles business rows, duplicate effects, and input snapshots.
- [ ] Reads `StepExecution` via listeners, `JobExplorer`, or read-only SQL.
- [ ] Dashboard does not double-count manager aggregates and worker partitions.
- [ ] Tracks metrics for retry/backoff, latency, DB lock waits, concurrency, and data quality.
- [ ] Micrometer exporter does not increment cumulative totals on every poll.
- [ ] Defines derived metrics explicitly and handles zero denominators safely.
- [ ] Tested rollbacks, retry exhaustion, skip recovery, concurrency, and restarts.
- [ ] Never directly modifies `BATCH_STEP_EXECUTION.VERSION/COMMIT_COUNT/ROLLBACK_COUNT`.
- [ ] Distinguishes manager, worker, broker transactions, and non-DB side effects.

## 21. Official References

- [Spring Batch 5.2 — Domain Language: StepExecution counters](https://docs.spring.io/spring-batch/reference/5.2/domain.html)
- [Spring Batch 5.2.5 — StepExecution Javadoc](https://docs.spring.io/spring-batch/docs/5.2.5/api/org/springframework/batch/core/StepExecution.html)
- [Spring Batch 5.2 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html)
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — Controlling Rollback](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/controlling-rollback.html)
- [Spring Batch 5.2 — Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/5.2/transaction-appendix.html)
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2.6 — ChunkListener Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/ChunkListener.html)
- [Spring Batch 5.2.6 — DefaultStepExecutionAggregator Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/partition/support/DefaultStepExecutionAggregator.html)
- [Spring Batch 5.2.6 — JobExplorer Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/explore/JobExplorer.html)
- [Micrometer — Concepts and Meter Types](https://docs.micrometer.io/micrometer/reference/concepts.html)

> **Version and methodology scope:** Examples target **Spring Batch 5.2.x** with `org.springframework.batch.core.StepExecution` and `ChunkListener` from 5.2. Spring Batch 6 may change packages, builders, listeners, and metadata APIs. Numerical scenarios and benchmarks in this lesson are **hypothetical figures**; do not treat any derived formula as an exact transaction-count guarantee across all implementations, database drivers, or transaction managers. When using remote workers or a separate business database from `JobRepository`, add end-to-end telemetry and reconciliation.

**Key takeaway:** `commitCount` tells you **how many transactions of a `StepExecution` committed**, while `rollbackCount` reflects **how many times step-managed transactions rolled back**. Both are useful operational signals for retries, contention, and processing overhead, but they **do not replace** item counts, retry counts, skip counts, business effects, or Job/Step statuses. When scaling Spring Batch, always read metrics in the **right scope (step, execution, partition, manager/worker)**, measure failure causes, and verify actual outputs instead of inferring business results from those two counters alone.
