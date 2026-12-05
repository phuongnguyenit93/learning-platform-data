# Rollback When a Chunk Worker Fails in Spring Batch

When a Spring Batch Step processes millions of records using **local chunking** and a `TaskExecutor`, multiple chunks can execute concurrently across worker threads. One chunk may fail in `ItemReader`, `ItemProcessor`, or `ItemWriter` while other chunks are committing successfully. The critical question is not simply "Does Spring Batch roll back?"—it is **which transaction rolls back, which data is already committed, which work will re-run, and how do we prevent lost or duplicated results?**

This lesson belongs to the **Local Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling large workloads via multi-threaded steps, parallel steps, partitioning, and appropriate distributed models while preserving thread safety, retry/restart guarantees, and safe operations. This lesson focuses on rollback inside **same-JVM chunk workers**; the transaction and idempotency principles also serve as the foundation when moving to partitioning or remote workers.

After this lesson, you will be able to:

- Map the transaction boundary of each chunk on a worker thread.
- Accurately explain the difference between **chunk rollback**, **Step failure**, **Job failure**, and **whole-job rollback**.
- Analyze read/process/write/commit failures, retries, skips, and side effects that do not roll back.
- Design idempotent writers, restartable checkpoints, and bounded retry policies.
- Test mid-flight failures across concurrent chunks to prove zero lost or duplicated records.

## 1. Opening Scenario: Three Workers, One Failing Chunk

Suppose a Step imports 120,000 transactions with chunk size 100 using an executor with three worker threads. Each chunk holds up to 100 items; in standard chunk processing, reading, processing, writing, and checkpointing are coordinated within a chunk transaction.

```mermaid
flowchart TB
    S["One StepExecution: importTransactions"] --> A["Worker A\nChunk A / Transaction TA"]
    S --> B["Worker B\nChunk B / Transaction TB"]
    S --> C["Worker C\nChunk C / Transaction TC"]
    A --> A1["COMMIT succeeded"]
    B --> B1["Writer throws error\nROLLBACK TB"]
    C --> C1["May still COMMIT\nor hit its own error"]
    A1 --> J["Step aggregates results"]
    B1 --> J
    C1 --> J
    J --> F["Step may become FAILED\nif B's error is unrecovered"]
```

If chunk B's writer throws an error that rolls back `TB`:

- Changes made **within transaction TB** on resources participating in that transaction can be undone.
- Chunk A's data, **already committed earlier**, is not rolled back along with TB.
- Chunk C may still be in flight and may commit or roll back independently depending on timing, coordination, and error policies.
- If B's error is not recovered via retry or skip, the Step usually ends in a failed state; this **does not mean every record from the start of the Job is undone**.
- Out-of-transaction side effects (API calls, file writes, emails, or messages) may **already have happened** even though chunk B's DB transaction rolled back.

**Principle:** in a multi-chunk model, **chunk atomicity is not Step or Job atomicity**. Spring Batch tracks progress and supports restarts; it does not create a global transaction wrapping already-committed chunks.

## 2. Real Transaction Boundaries of a Chunk

With `StepBuilder.chunk(100, transactionManager)`, Spring Batch establishes a transaction around each chunk execution per configuration. In normal synchronous chunk processing, read/process/write occur within the chunk transaction; `ExecutionContext` and metadata updates relate to commits, while cross-source/target atomicity depends on actual resources and transaction managers.

```mermaid
sequenceDiagram
    participant STEP as Worker chunk
    participant TM as TransactionManager
    participant READER as ItemReader
    participant PROC as ItemProcessor
    participant WRITER as ItemWriter
    participant DB as Database
    STEP->>TM: Begin transaction T1
    loop Read up to chunkSize items or until EOF
        STEP->>READER: read()
        READER-->>STEP: item
        STEP->>PROC: process(item)
        PROC-->>STEP: output or null to filter
    end
    STEP->>WRITER: write(Chunk<output>)
    WRITER->>DB: DML inside transaction T1
    alt Success
        STEP->>TM: Appropriate checkpoint/update; commit T1
        TM-->>STEP: Commit succeeded
    else Unrecovered error in chunk
        STEP->>TM: Rollback T1
        TM-->>STEP: T1 ends without commit
    end
```

**Distinguish these milestones:**

| Milestone | What has happened | What is not yet guaranteed |
| --- | --- | --- |
| `read()` returns item | Reader supplied an item for this execution | Item is not guaranteed written or committed |
| `process(item)` returns output | Processor transformed the item | Output is not guaranteed accepted by writer or committed |
| `write(chunk)` returns | Writer threw no error on that call | DB commit may still fail afterward |
| `ItemWriteListener.afterWrite` runs | Lifecycle callback after writer call | Not confirmation of a durable commit |
| Transaction commit succeeds | Changes participating in the transaction are committed | External APIs/files/brokers may have separate state |
| `BatchStatus.COMPLETED` | Framework considers the Job/Step finished per managed states | Does not replace business data quality verification |

A JDBC transaction manager coordinates only the connections and resources truly enrolled in it. If the writer uses a different datasource than the Step's transaction manager, or if the processor calls external systems outside the transaction, assuming "everything rolls back" is false.

### Rollback Does Not Undo Java Program State

A DB rollback **does not undo** an `AtomicLong` increment in the processor, a `Map` mutation in RAM, a file write, or an external API call. Nor does it make spent CPU time or sent requests "never happen." Therefore, processors should be **deterministic and side-effect-free**, and writers must be safe to re-execute.

## 3. Which Thread Owns Transaction Rollback?

In a multi-threaded Step, multiple chunks of the same `StepExecution` can run on different threads. Each chunk execution runs its own transaction on its executing thread; Spring's imperative transactions **do not automatically propagate** from the task-submitting thread across `TaskExecutor`.

```mermaid
sequenceDiagram
    participant S as Step / coordinator
    participant EX as TaskExecutor
    participant A as Worker Thread A
    participant B as Worker Thread B
    participant DB as Database
    S->>EX: Submit chunk tasks
    EX->>A: Execute chunk A
    EX->>B: Execute chunk B
    A->>DB: Begin TA; write A
    B->>DB: Begin TB; write B
    A->>DB: COMMIT TA
    B->>DB: ROLLBACK TB
    A-->>S: Chunk A completed
    B-->>S: Chunk B failed
    Note over S,DB: COMMIT TA is not reverted by ROLLBACK TB
```

This carries operational consequences:

- **Transaction isolation and locking** interact across concurrent transactions. Two chunks writing the same key can suffer lock waits, deadlocks, or lost updates without proper design.
- **Transaction context is bound to the worker thread**. Never pass a caller's `Connection`, `EntityManager`, or `TransactionSynchronizationManager` state to a worker to try sharing a single transaction.
- **Reader/processor/writer may be accessed concurrently** in a multi-threaded Step. `@StepScope` scopes beans per `StepExecution`, **not per thread**, so mutable state can still be shared.
- When one chunk fails, the Step may still wait for or collect status from other in-flight tasks before terminating. Never assume all workers stop instantaneously or that running chunks roll back together.

When a Step reports failure, inspect `StepExecution`, checkpoints, and target DB reconciliation to determine what actually committed.

## 4. Failure Types and Chunk Responses

### 4.1. Reader Failure

Errors can happen when fetching from a DB, file, API, or message queue. Depending on the exception, reader type, and fault-tolerance settings, the Step may roll back/retry/skip or fail. Cursor/offset readers must maintain consistent checkpoints; a DB rollback does not automatically rewind a file cursor or out-of-transaction connections.

If a reader consumes from a queue with broker receive/rollback semantics, item buffering differs from file/database readers. Spring Batch offers options such as `readerIsTransactionalQueue()` in appropriate configurations, but you must understand queue protocols and reader contracts before using them.

### 4.2. Processor Failure

If the processor throws an exception not handled by retry/skip policies, the chunk can roll back and the Step fails. When retry or post-rollback recovery runs, **the processor may be called again** for the same item. Processors with external side effects risk duplicate execution.

Returning `null` from a processor **filters the item**—it is not an exception requiring rollback. Do not turn every invalid record into a retryable exception: deterministic business errors should fail or skip per policy rather than retrying repeatedly.

### 4.3. Writer Failure

The writer can hit constraint violations, deadlocks, connection timeouts, or downstream service errors. If the writer writes 40 of 100 items before throwing an exception, and **all those DB writes participate in the same chunk transaction**, rollback reverts the uncommitted writes in that transaction. However, if the writer called non-transactional APIs or committed items individually, an outer rollback cannot undo those side effects.

### 4.4. Commit Failure

A writer returning successfully does not guarantee commit succeeds. The transaction can fail at commit time due to network drops, database errors, or rollback-only flags. On certain connection failures, the client may **not even know whether the server committed the transaction**. On restart, the writer must tolerate re-writes instead of assuming "commit failure always means the DB saved nothing."

### 4.5. Worker Unresponsive or Killed

A worker can die mid-processing or before returning completion. Uncommitted DB transactions are normally rolled back by the DB/connection once the socket drops, though exact timing and visibility vary by system. Other already-committed chunks do not vanish. Inspect `JobRepository` and target data before deciding on a restart.

| Failure point | Notable risk | Evidence to capture |
| --- | --- | --- |
| Reader | Skewed checkpoint, re-read or missed items | `ExecutionContext`, input keys, source error |
| Processor | Repeated callbacks, out-of-transaction side effects | Item ID, retry count, API traces, target data |
| Writer | Partial writes, locks, writes on separate resources | Transaction state, unique keys, reconciliation queries |
| Commit | Ambiguous commit outcome | DB state, `JobRepository`, transaction logs, idempotency |
| Worker/JVM crash | Lost in-RAM tasks, lost transient context | `StepExecution`, committed data, checkpoints |

## 5. Multi-Threaded Chunk Step Example with Rollback and Retry

The snippet targets Spring Batch 5.x. `InputOrder`, `OutputOrder`, reader/writer, and executor beans are provided by the application. **This illustrates Step configuration**, not a claim that any arbitrary reader is safe across threads.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step importOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputOrder> concurrentSafeReader,
        ItemProcessor<InputOrder, OutputOrder> processor,
        ItemWriter<OutputOrder> idempotentWriter,
        TaskExecutor chunkExecutor) {

    return new StepBuilder("importOrdersStep", jobRepository)
            .<InputOrder, OutputOrder>chunk(100, transactionManager)
            .reader(concurrentSafeReader)
            .processor(processor)
            .writer(idempotentWriter)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .skip(InvalidOrderException.class)
            .skipLimit(20)
            .taskExecutor(chunkExecutor)
            .build();
}
```

**Meaning:**

- `chunk(100, transactionManager)` sets chunk size and transaction manager. It does not open a separate transaction for **every** `process()` call.
- `.retry(...)` and `.retryLimit(3)` instruct the framework to retry allowed errors within the configured limit. Verify exact retry behavior per exception and version; never treat this as "infinite retries."
- `.skip(...)` and `.skipLimit(20)` allow skipping declared error items up to the framework's step-level cap. Skipping is a business decision and must be recorded and reconciled.
- `.taskExecutor(chunkExecutor)` enables concurrent chunk execution per Step/executor policy.
- The names `concurrentSafeReader` and `idempotentWriter` are **requirements you must prove**, not built-in Spring Batch guarantees. If reader state and restartability cannot be verified, choose partitioning over stable data slices instead of forcing a multi-threaded reader.

### Bounded Executor Configuration

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public ThreadPoolTaskExecutor chunkExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("chunk-worker-");
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    return executor; // Spring manages bean initialization and destruction.
}
```

The pool limits active tasks to four and queued tasks to eight in the executor's queue. **A full queue is not a rollback**: submission rejection happens before that task executes. The Step must receive and handle orchestration failures properly. Never use `DiscardPolicy` to drop mandatory chunks silently; an unsubmitted chunk must never count as processed.

**Version note:** a Step's concurrency limit does not always equal the executor's max threads. Throttling APIs vary across Spring Batch releases. Measure active threads, queue waits, and actual concurrent chunks instead of guessing from a single property.

## 6. Processor Safe for Re-Execution

A strong processor for multi-threaded chunks should be **stateless**, deterministic given input and immutable configuration, and free of out-of-transaction side effects.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import org.springframework.batch.item.ItemProcessor;

record InputOrder(long id, String batchId, BigDecimal amount) {}
record OutputOrder(long id, String batchId, BigDecimal amount) {}

final class InvalidOrderException extends RuntimeException {
    InvalidOrderException(long id) {
        super("Invalid order: " + id);
    }
}

public final class NormalizeOrderProcessor
        implements ItemProcessor<InputOrder, OutputOrder> {

    @Override
    public OutputOrder process(InputOrder order) {
        if (order.amount() == null || order.amount().signum() < 0) {
            throw new InvalidOrderException(order.id());
        }
        if (order.amount().signum() == 0) {
            return null; // Filter, not a rollback error.
        }
        BigDecimal normalized = order.amount()
                .setScale(2, RoundingMode.HALF_UP);
        return new OutputOrder(order.id(), order.batchId(), normalized);
    }
}
```

Given the same input, `process()` returns the exact same output. It does not increment shared business counters, send emails, or mark "processed" in an external out-of-transaction service. Place the `record` and exception types in appropriate Java files when integrating.

If you must query an external service such as a fee calculator, verify whether the call has side effects, whether responses stay stable across retries, and how configurations are versioned. A calculation relying on "current exchange rate" can yield different outputs between the initial run and a restart; pin a snapshot or version to the Job.

## 7. Writer That Can Re-Run Without Duplicating Data

On commit errors, timeouts, or restarts, a chunk that already wrote data may run again. A common PostgreSQL solution defines a **unique key by business identity** and uses an upsert with explicit semantics.

```sql
CREATE TABLE normalized_orders (
    batch_id    varchar(80) NOT NULL,
    order_id    bigint NOT NULL,
    amount      numeric(18, 2) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);
```

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

@Bean
public JdbcBatchItemWriter<OutputOrder> idempotentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<OutputOrder>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO normalized_orders (batch_id, order_id, amount)
                VALUES (?, ?, ?)
                ON CONFLICT (batch_id, order_id)
                DO UPDATE SET amount = EXCLUDED.amount
                """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setString(1, item.batchId());
                ps.setLong(2, item.id());
                ps.setBigDecimal(3, item.amount());
            })
            .build();
}
```

The SQL uses PostgreSQL syntax. When the Step's transaction manager manages the writer's datasource and the driver/config participates in the transaction properly, `INSERT/UPDATE` statements inside the chunk commit or roll back together.

However, upsert **is not enough for every domain**:

- If change history must be preserved, `DO UPDATE` can overwrite prior versions.
- If the writer accumulates via `balance = balance + delta` on every execution, retries can double-apply the delta.
- If two chunks can write the same `order_id` with **different values**, last-write-wins upsert is wrong even without creating duplicate rows.
- If source data changes between restarts, the same key may carry a new value. Use a snapshot/`batchId` or version for reproducibility.

Define idempotency by **final business outcome**, not just "no two rows share a key."

## 8. Why Is Retry Different from Rollback and Skip?

Each of the three mechanisms plays a distinct role:

- **Rollback:** terminates the transaction without committing changes participating in that transaction.
- **Retry:** re-attempts a failed operation within bounds, typically for transient errors.
- **Skip:** accepts dropping an unprocessable item per policy and continues with valid items.

The table below is a conceptual guide and does not enumerate internal callback ordering across all reader/writer types.

| Scenario | Policy behavior | What to reconcile |
| --- | --- | --- |
| Processor returns `null` | Filters item, continues chunk | `filterCount` and outputs |
| Processor throws error without skip/retry | Chunk fails; transaction may roll back; Step fails | `rollbackCount`, DB, Step status |
| Processor throws retryable error | Framework retries within configured limit | Processor call count may exceed 1 |
| Processor throws skippable error | Framework drops item per policy | `processSkipCount`, skipped keys |
| Writer throws retryable transient error | Chunk may roll back and retry | Zero duplicated side effects |
| Writer fails on a single item | Fault-tolerant logic may scan/isolate the bad item to skip per policy | Never assume writer runs only once |
| Uncertain commit outcome | May require retry/restart per metadata | Unique keys, durable state, reconciliation |

### Does Skip Always Mean No Rollback?

**No.** Marking an exception as skippable does not mean every path avoids rollback. Spring Batch applies rollback classifiers and fault-tolerant paths differently across read, process, and write errors. In some cases the framework must roll back to recover the writer or isolate the bad item; in others, handling a skip does not roll back the same way. Never write business logic assuming "skip always commits" or "skip always rolls back the whole chunk."

Likewise, `noRollback(SomeException.class)` (when supported by API/config) only changes rollback policy **within its configured scope**—it cannot rescue a transaction already marked rollback-only by the underlying resource. Never misuse `noRollback` to "ignore DB errors," as that causes partial writes and inconsistent checkpoints.

### Retries Must Be Bounded and Classified

Short-lived errors such as deadlocks or transient connection drops may merit retries. Deterministic data errors such as a missing required key should not be retried repeatedly. Always:

1. Classify business errors, transient infrastructure errors, and unrecoverable errors.
2. Cap retry/skip limits and monitor total failure counts.
3. Consider backoff, jitter, or lowering concurrency when the backend is overloaded.
4. Log failing item/partition keys in a controlled manner.
5. Reconcile data after the Step completes or restarts.

## 9. Processor Side Effects Can Survive Rollback

### 9.1. Anti-pattern: Sending Email Directly in `process()`

```java
public OutputOrder process(InputOrder input) {
    OutputOrder result = normalize(input);
    notificationClient.sendEmail(input.id()); // Outside the JDBC transaction.
    return result;
}
```

Suppose emails succeed for 100 items, then the DB writer fails and rolls back the chunk transaction. The framework retries the chunk, the processor runs again, and another email goes out. As a result, **each order can receive two emails** while the DB commits only once.

### 9.2. Anti-pattern: Committing Independently Inside the Processor

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAudit(long orderId) {
    auditRepository.insert(orderId);
}
```

If this call passes through a Spring transaction proxy, `REQUIRES_NEW` creates an independent transaction on the worker thread, suspending the active chunk transaction per manager rules. The audit row can commit while the outer chunk rolls back. With multiple workers, nested outer/inner transactions also consume extra connections and pressure the pool.

Never add `@Transactional` or `REQUIRES_NEW` just to "make sure it saves" without documenting transaction boundaries and recovery behavior.

### 9.3. Transactional Outbox: Persist Intent Alongside Data

When events must be emitted alongside committed DB writes:

1. The processor creates the output and event metadata (without sending the event directly).
2. The writer writes business data and an **outbox record with a unique event ID** inside **the same DB transaction**.
3. After commit, a separate publisher reads committed outbox rows and dispatches them to the broker/API.
4. Because the publisher can redeliver after missing an ack, consumers must be idempotent.

```mermaid
flowchart LR
    C["Chunk transaction"] --> D["Write DB results"]
    C --> O["Write outbox in the same transaction"]
    D --> COMMIT["Joint commit or rollback"]
    O --> COMMIT
    COMMIT --> PUB["Publisher reads committed outbox"]
    PUB --> BROKER["Broker / Idempotent consumer"]
```

This pattern solves "DB rolled back yet event already fired" on the post-commit emission side. It **does not guarantee exactly-once delivery out of the box**, because the publisher can resend if it crashes after broker acceptance and before marking the outbox sent.

## 10. Checkpoints After Rollback: What May Re-Run?

Spring Batch uses `JobRepository`, `StepExecution`, and `ExecutionContext` to persist progress and state, backed by stateful `ItemStream` readers/writers. When a chunk rolls back, the framework must ensure unfinished work can be reprocessed according to the reader/transaction contract and state persistence rules.

**Never use a processor field as a checkpoint.** For example, a processor saving `lastSeenId` after each `process()` call. If a chunk reads up to ID 500 and the writer rolls back the entire chunk, `lastSeenId=500` reflects **seen**, not **committed**. Using it to skip IDs ≤ 500 on restart drops records.

### Differences by Reader Type

| Reader / source | State characteristics | Rollback risks |
| --- | --- | --- |
| JDBC cursor | Mutable cursor and read position | May not rewind as expected if misconfigured; positional checkpoints require verification |
| JDBC paging | Page/offset and sort key | Source mutations between chunks/restarts cause missed/duplicate rows; requires unique, stable sort keys |
| File reader | Line number / file offset | JDBC rollback does not directly rewind the file; framework manages state |
| Transactional message queue | Broker receive/ack semantics | Message rollback/redelivery differs from non-transactional readers; configure accurately |
| Custom reader | Application-managed cursor/state | Must prove `ItemStream` contract and restart behavior |

In a **multi-threaded Step**, chunks of the same `StepExecution` can read and commit **out of order**. Guarding `read()` with a mutex alone does not prove positional checkpoints recover cleanly. Nor does `@StepScope` create a dedicated reader per thread inside the same `StepExecution`.

If strict restart guarantees are required, consider **local partitioning with a step-scoped reader per worker `StepExecution`**, using non-overlapping key ranges or buckets and an immutable source snapshot. Even then, each partition still needs an idempotent writer and clean checkpoints.

## 11. Restarting a Job After a Chunk Worker Fails

An illustrative sequence of events:

1. A Job starts a Step processing 1,000 items in chunks of 100.
2. Different chunks may run concurrently.
3. One chunk hits an unrecoverable writer error; that chunk's transaction rolls back.
4. Several other chunks may already have committed before the Step transitions to `FAILED`.
5. When an operator restarts the **same `JobInstance`** via Spring Batch under valid restart conditions, the reader/Step resumes from persisted metadata.
6. The writer and input source must tolerate re-reading and re-running unconfirmed work.

**Never assume chunks numbered 1, 2, 3... commit in read order.** In a multi-threaded Step, out-of-order commits can make a single positional checkpoint insufficient to describe which items committed. Restartability depends on the reader, chunk management, data source, and transactions.

### Scenarios to Distinguish

| Scenario | Recommended action |
| --- | --- |
| One chunk rolled back while others committed | Do not delete committed data without a clear business plan; determine what needs reprocessing |
| Step `FAILED` after unrecoverable error | Inspect root cause, checkpoint, and idempotency before restarting |
| Crash between DB commit and separate-resource metadata update | Reconcile source vs. target data; re-run with deduplication |
| Worker called out-of-transaction API before failing | Trace side effects and reconcile; never blindly re-send |
| Partition/bucket parameters or source snapshot changed on restart | Stop and launch a controlled new `JobInstance`; never swap work slices mid-instance |

A `FAILED` `JobExecution` does not tell you which tables committed cleanly. Framework status is orchestration metadata; target data must still be checked independently.

## 12. Local Partitioning: Worker Step Rollback vs. Chunk Rollback

Beyond multi-threaded Steps, a common architecture uses a **manager Step** creating multiple worker `StepExecution`s—each processing **chunks sequentially**—and executing those worker Steps concurrently via a `TaskExecutor`.

```mermaid
flowchart TD
    M["Manager Step"] --> P1["Worker StepExecution P1"]
    M --> P2["Worker StepExecution P2"]
    M --> P3["Worker StepExecution P3"]
    P1 --> C11["Chunk 1: COMMIT"]
    P1 --> C12["Chunk 2: COMMIT"]
    P2 --> C21["Chunk 1: ROLLBACK / FAIL"]
    P3 --> C31["Chunk 1: COMMIT"]
    P3 --> C32["Chunk 2: COMMIT"]
```

If a chunk in worker P2 rolls back and worker Step P2 fails:

- Already-committed chunks in P1 and P3 **are not automatically rolled back**.
- The manager aggregates worker statuses; the Job may fail depending on Step/Job flow rules.
- Partition names, `ExecutionContext`, and read ranges must remain stable so restarts resume the right slices.
- Each worker's `@StepScope` reader gets its own instance per `StepExecution`, avoiding shared-cursor hazards. Still audit singleton processors/writers/listeners for thread safety.

Unlike a **multi-threaded Step**, partitions have separate `StepExecution`s and checkpoints, giving cleaner work boundaries for many workloads. No architecture fixes everything automatically: disjoint partitions and idempotent writers remain mandatory.

## 13. Remote Workers and Distributed Transaction Boundaries

When moving to remote partitioning or remote chunking, a worker's local rollback **cannot automatically roll back** transactions on the manager or message broker.

Remote chunking example:

1. Manager sends a chunk message to a worker.
2. Worker writes to DB inside a local transaction and commits.
3. Worker hits a network failure before acknowledging success.
4. Broker/manager may redeliver the work.
5. Another worker executes the same chunk again.

In this situation, **a separate transaction's rollback does not undo the first commit**. You need stable idempotency keys, durable state tracking, proper ack/timeout protocols, and reconciliation when outcomes are uncertain.

With local chunking, you monitor threads within one JVM; with remote workers, you must also monitor consumer lag, message redeliveries, timeouts, worker heartbeats, and queue storage limits.

## 14. Measuring Rollbacks as Concurrency Scales

For large workloads, adding workers can boost throughput while also intensifying lock and connection-pool failures. Metrics to capture:

| Metric group | Examples | Meaning |
| --- | --- | --- |
| Overall Step speed | Wall-clock time, committed items/s | Actual throughput objective |
| Chunk | Chunk duration, committed and failed chunks | Workload volume and transaction behavior |
| Transactions | `commitCount`, `rollbackCount`, commit latency | Commit/rollback overhead and failure rate |
| Processor | Invocations, p95 latency, filtered items | CPU/API bottlenecks and callback re-runs |
| Writer | p95 write latency, SQL errors, lock waits | Spots DB bottlenecks |
| Retry/skip | Retry attempts, `processSkipCount`, `writeSkipCount` | Whether errors are handled or masked |
| Executor | Active threads, queue wait, rejected tasks | Whether the pool is overloaded |
| Database | Active/pending connections, deadlocks, transaction logs | Resource capacity and contention |
| Correctness | Missing/duplicate IDs, checksums/totals | Guards against silent data corruption |

**Be careful when summing durations:** when four workers run concurrently, summed processor/writer time can exceed Step wall-clock time. Never divide summed multi-thread timer totals by wall-clock time as a percentage of sequential runtime. Measure throughput from committed items over wall-clock time.

### Estimation Example

A job with 4 workers and 100-item chunks normally completes a chunk in 0.5 seconds. Ideal capacity is roughly:

\[
\frac{4 \times 100}{0.5} = 800 \text{ items/second}
\]

Yet if many chunks roll back and retry, *committed-item* throughput falls below raw read/process/write callback speed. Scaling to 8 workers when the database is lock-bound can raise rollbacks and deadlocks, causing effective throughput to **drop**. Measure both errors and resources—never just thread counts.

## 15. Pre-Production Rollback Test Matrix

Run on a fixed data snapshot with unique input keys and reconcilable outputs. Build controlled fault injection to trigger failures at multiple points.

| Test | How to inject fault | What to verify |
| --- | --- | --- |
| Processor throws business error | One item has a negative amount | Step fails or skips per policy; valid items are not lost |
| Processor hits transient error | Throw on first try, succeed on retry | Bounded retry; final result is accurate |
| Writer fails before DB write | Fail prior to SQL | Transaction rolls back; no partial output |
| Writer fails mid-SQL batch | Throw mid-batch inside the same DB TX | Zero uncommitted changes remain after rollback |
| Writer calls API then fails | External side effect before rollback | Detects duplicate; validates idempotency/outbox |
| DB commit timeout / disconnect | Inject failure on commit boundary | Uncertain outcomes reconciled; upsert prevents duplicates |
| 4 or 8 concurrent chunks | Synchronize start, fail one chunk | Other chunks may commit; Step never reports false success |
| JVM killed mid-chunk | Kill worker in test environment | Restart handles uncommitted data properly |
| Reader with positional checkpoint | Fail when chunks commit out of order | Detects duplicate/missed reads; evaluates partitioning need |
| Executor queue full | Spike submissions with small queue | Explicit rejection; no silent task loss |

### Illustrative Reconciliation Queries

```sql
-- PostgreSQL example, scoped to a single batch.
SELECT order_id, COUNT(*) AS duplicate_count
FROM normalized_orders
WHERE batch_id = :batchId
GROUP BY order_id
HAVING COUNT(*) > 1;

SELECT COUNT(*) AS output_count, SUM(amount) AS output_amount
FROM normalized_orders
WHERE batch_id = :batchId;

-- Compare processed keys against the finalized input set.
SELECT s.order_id
FROM staging_orders s
LEFT JOIN normalized_orders o
    ON o.batch_id = s.batch_id
   AND o.order_id = s.order_id
WHERE s.batch_id = :batchId
  AND o.order_id IS NULL;
```

Adjust missing-key queries when jobs apply **filtering/skipping** or one-to-many outputs; not every input must yield an output row. Even if a unique constraint keeps duplicate count at 0, you must still check for **missing keys, extra keys, and wrong values**.

When comparing against a sequential baseline, keep the input snapshot, business rules, and versions identical. Repeat tests multiple times at target concurrency, especially around rollback/commit boundaries.

## 16. Common Misconceptions

| Misconception | Reality | What to do |
| --- | --- | --- |
| "If one chunk fails, the whole Job rolls back automatically" | Only the affected transaction rolls back; committed chunks remain | Inspect checkpoints, DB state, and individual Step statuses |
| "Once the writer returns, commit is done" | Commit happens after the writer in transaction lifecycle | Check commit errors and design idempotency |
| "`@StepScope` = one reader per thread" | Scoped to `StepExecution`, not per thread | Audit shared state; consider partitioning |
| "Adding `synchronized` makes restarts safe" | Out-of-order commits can still break checkpoints | Test crashes/restarts with the real reader |
| "Skip never rolls back" | Depends on failure phase, rollback classifier, and policy | Test skips across read, process, and write |
| "`REQUIRES_NEW` rolls back with the chunk" | Inner transaction can commit independently | Avoid separate commits if chunk atomicity is required |
| "Queued task means processing is done" | Task is still in RAM, neither run nor committed | Let Batch track state; handle rejections |
| "Zero duplicate rows means valid data" | Upsert can overwrite with wrong values or miss keys | Reconcile checksums, values, and key sets |
| "Faster, more frequent retries are always better" | Can overload DB/APIs and prolong outages | Classify errors, set caps/backoff, measure bottlenecks |

## 17. Operational Checklist When a Chunk Worker Fails

- [ ] Identified the Step's transaction manager and every datasource/resource used by reader, processor, and writer.
- [ ] Know which chunks committed and which rolled back; never treat Step `FAILED` as a whole-Job rollback.
- [ ] Classified exceptions into retry/skip/fail with limits and metrics.
- [ ] Processor has no non-idempotent side effects; out-of-transaction changes are designed separately.
- [ ] Writer enforces unique keys or business-appropriate idempotency.
- [ ] Reader, processor, writer, and listeners audited for thread safety across concurrent chunks sharing a `StepExecution`.
- [ ] `ExecutionContext`/checkpoints recover cleanly when read order differs from commit order.
- [ ] Never use a processor counter/`lastSeenId` as a committed checkpoint.
- [ ] Logs identify failing items/partitions without leaking sensitive data.
- [ ] Executor defines bounded threads, queue size, and explicit rejection handling.
- [ ] Tested errors across read, process, write, and commit, plus worker/JVM crashes.
- [ ] Reconciled keys, counts, checksums, and values after retries/restarts.
- [ ] Benchmarked real throughput and DB lock/connection waits under production-like load.
- [ ] Runbook covers stopping jobs, preserving evidence, verifying commits, and deciding restart vs. manual remediation.

### Short Runbook for a `FAILED` Step

1. **Stop launching overlapping runs** over the same data unless explicit isolation exists.
2. Record `jobExecutionId`, `stepExecutionId`, exception root cause, rollback/retry counts, failure timestamp, and worker configuration.
3. Determine whether the transaction cleanly rolled back, committed, or sits in an ambiguous network/commit boundary; inspect target DB and source snapshot.
4. Reconcile written keys, unwritten keys, skipped records, API/broker side effects, and outbox state.
5. Fix the root cause and verify idempotency and restart preconditions; never restart repeatedly before understanding the failure.
6. Restart via Spring Batch if appropriate, then reconcile again and update incident documentation.

## 18. Hands-On Exercises

1. **Three concurrent chunks:** A commits, B throws a writer error, and C commits after B. Explain why the Step can end `FAILED` even though the DB holds results from A and C.
2. **Processor calling an API:** Processor sends a debit request and the DB writer later fails. Does rollback undo the debit? Propose an idempotency or outbox/saga design.
3. **Reader with shared offset:** Chunk 2 reads up to ID 200 and commits before chunk 1 (processing IDs 1–100). If checkpoint = 200 is saved, what risk arises when chunk 1 rolls back and restarts?
4. **Retry policy:** Given a transient network failure and a malformed data error, under what conditions would you retry, skip, or fail each?
5. **Commit boundary:** Writer returns normally, yet the DB connection drops during commit. How do you verify state, and how do unique constraints/upserts help?
6. **Partitioning:** Compare restartability between a multi-threaded Step sharing one reader and eight separate worker `StepExecution`s partitioned by key range.
7. **Tuning:** Scaling from 4 to 12 workers drops throughput and increases deadlocks. Which metrics and parameters do you inspect or adjust first?
8. **Reconciliation:** Design verification queries for missing/duplicate/wrong-value records after a restart involving 10 filtered items and 2 validly skipped items.

## Conclusion

**Rollback when a chunk worker fails protects only that chunk's transaction and the resources genuinely participating in it**—it does not automatically revert already-committed chunks or external side effects. In multi-threaded local chunking, chunks can commit out of order, making checkpointing and restarts harder than in sequential execution. To scale Spring Batch safely, keep processors re-executable, classify retries and skips, design idempotent writers, verify reader/thread safety, and prove correctness through deliberate fault injection and final data reconciliation.
