# Anti-pattern: Sharing a Stateful Reader Across Threads in Spring Batch

In a Spring Batch job processing millions of records, increasing the step's thread count is often the first scaling idea that comes to mind. However, if multiple threads **concurrently call `read()` on a reader with mutable state**—such as a current cursor, CSV line number, current page number, or checkpoint—the application can read duplicates, drop records, hit random errors, or restart at the wrong position. Worse still, the job may still report `COMPLETED` even while the output data is corrupted.

This lesson belongs to the **Anti-pattern** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: learning how to scale large-data workloads with multi-threaded steps, parallel steps, partitioning, and distributed processing while ensuring thread safety, retry/restart reliability, bottleneck measurement, and resource-aware operations. The focus is identifying and fixing **unsafe sharing of a stateful reader across multiple threads**.

After this lesson, you should be able to answer three questions: (1) what state is being shared; (2) whether the reader is truly safe under concurrent `read()` calls and restarts; and (3) whether to serialize reading, partition the reader, or change the architecture to reach target throughput.

## 1. What Is a Stateful Reader?

An `ItemReader<T>` returns items one by one for a chunk. A **stateful** reader holds internal state that changes with each read or checkpoint, such as:

- Current position in a file, byte offset, lines read, or an iterator.
- A database cursor and its associated connection, statement, or result set.
- Data page, index within a page, or next-page key.
- Read counters, end-of-input flags, or unprocessed buffers.
- An `ExecutionContext` used to recover when a job restarts.

This state is valid under a **single-reader-thread** model. Problems arise when multiple threads access the same instance and state reads/updates are not properly coordinated.

**`ItemReader` is not thread-safe by default.** Safety depends on the specific implementation and configuration. `ItemStreamReader` also has `open`, `update`, and `close` methods tied to lifecycle and restartability; checking the thread safety of `read()` alone is not enough to prove the entire step works correctly.

| Reader / Mechanism | Typical State | Question When Shared Across Threads |
| --- | --- | --- |
| `FlatFileItemReader` | Line number, counter, file read state | Will threads step on each other's read position and checkpoint? |
| `JdbcCursorItemReader` | JDBC cursor, `ResultSet`, connection | Will multiple threads share the same cursor/connection? |
| `JdbcPagingItemReader` | Page position, restart metadata | Can paging be shared incorrectly and drift across data? |
| Custom reader using `Iterator`/`List` | Pointer or incrementing `index` | Are fetching the item and advancing the position atomic? |
| Proven thread-safe reader | Depends on contract and configuration | Are checkpointing, transactions, and retry/restart guaranteed? |

Never infer solely from a class name that "every reader of type X always breaks" or "reader of type Y is always safe." With any specific framework setup, check the contract, Spring Batch version, and the reader's state management mechanics in your application.

## 2. What Does the Anti-pattern Look Like?

Example of a custom reader sharing a cursor index:

```java
import java.util.List;
import org.springframework.batch.item.ItemReader;

// Unsafe when multiple threads concurrently call read() on one instance.
public final class UnsafeOrderReader implements ItemReader<Order> {
    private final List<Order> orders;
    private int index = 0;

    public UnsafeOrderReader(List<Order> orders) {
        this.orders = orders;
    }

    @Override
    public Order read() {
        if (index >= orders.size()) {
            return null;
        }
        return orders.get(index++);
    }
}
```

The expression `index++` performs multiple operations (read old index, increment, write back) and **is not an atomic increment**. Suppose `index = 7`:

| Time | Thread A | Thread B |
| --- | --- | --- |
| 1 | Reads `index = 7` | |
| 2 | | Reads `index = 7` |
| 3 | Writes `index = 8`, returns item 7 | |
| 4 | | Writes `index = 8`, returns item 7 |
| 5 | Both processed the same item | `index` is still only 8 |

Some runs will not collide due to lucky timing; other runs can duplicate records or corrupt the read position. Even if `index++` is replaced with `AtomicInteger.getAndIncrement()`, the problem of **restart safety and commit boundaries** remains. An atomic counter only solves issuing unique in-memory sequence numbers during a single run.

The same anti-pattern appears when using a stateful `FlatFileItemReader` inside a **multi-threaded step**:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.core.task.TaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

// Illustrates a risky configuration; do not deploy to production with a non-thread-safe reader.
Step unsafeStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        TaskExecutor taskExecutor,
        ItemReader<Order> sharedStatefulReader,
        ItemWriter<Order> writer) {

    return new StepBuilder("unsafeImportStep", jobRepository)
            .<Order, Order>chunk(100, transactionManager)
            .reader(sharedStatefulReader)
            .writer(writer)
            .taskExecutor(taskExecutor)
            .build();
}
```

When `taskExecutor` allows multiple chunks to run concurrently, multiple threads can enter the shared reader. Having Spring manage the reader as a singleton or `@StepScope` bean does not automatically make stateful reads safe under multi-threading.

> **Understanding `@StepScope` accurately:** a step-scoped reader is bound to **one `StepExecution`**, and does not by default create a separate reader per thread within **the same** multi-threaded step. By contrast, in a partitioned step, each partition usually has its own `StepExecution`, so a `@StepScope` reader can be instantiated per partition when configured properly.

## 3. Why Is This Bug Hard to Spot During Testing?

A reader suffering from race conditions rarely fails consistently:

- **Bugs depend on thread scheduling:** changing chunk size, worker count, DB speed, or GC pauses can make the bug appear or vanish.
- **Throughput still rises:** if items are processed faster while some are duplicated or dropped, an items/second chart is not enough to prove correctness.
- **`READ_COUNT` does not reveal item identity:** the same total read count can include duplicate items while other items are skipped.
- **Writers can mask the bug:** `UPSERT` or unique constraints can make target row counts look right despite duplicate reads/attempted writes; you must inspect business effects and suppressed errors.
- **Restarts become harder:** checkpoints may reflect reader progress in a different order than committed chunks, depending on implementation and transaction boundaries.
- **Resource errors mislead diagnosis:** adding threads also triggers contention on `ResultSet`, connection pools, file I/O, or DB locks.

For example, a batch job processes 5 million CSV lines successfully in 25 minutes on 1 thread. After configuring 8 threads, runtime drops to 9 minutes and `JobExecution` still ends `COMPLETED`. Yet reconciliation by `orderId` reveals 3,000 missing IDs and 3,000 duplicate IDs in raw output. Relying solely on `COMPLETED`, duration, or `READ_COUNT` misses this discrepancy.

```mermaid
flowchart LR
    S[Shared StepExecution] --> C1[Chunk thread A]
    S --> C2[Chunk thread B]
    S --> C3[Chunk thread C]
    C1 --> R[Shared stateful reader]
    C2 --> R
    C3 --> R
    R --> P[Cursor / index / checkpoint]
    P --> E[Race or broken commit boundary]
    E --> D[Duplicate reads, omissions, bad restart]
```

## 4. Three Layers of Safety to Distinguish

A common misconception is "since `read()` is `synchronized`, the reader is completely safe." In reality, three distinct layers must be examined:

1. **Single-operation thread safety:** can two concurrent `read()` calls grab the same item, corrupt the cursor, or corrupt in-memory state?
2. **Consistency between read and commit:** when chunks execute in parallel, does the read position saved into `ExecutionContext` accurately reflect committed records? If a thread processing later items finishes ahead of an earlier thread, checkpoints can become difficult to recover cleanly.
3. **End-to-end correctness:** is the writer idempotent, are transactions sized appropriately, and can retries/skips or external APIs trigger duplicate side effects?

**Solving Layer 1 alone does not guarantee Layers 2 and 3.** In Spring Batch, `ItemStream.update(ExecutionContext)` and chunk commits are critical points to verify under concurrency. Never promise "exactly once" just because a reader has a lock or the DB has a unique constraint.

| Seemingly Plausible Fix | What It Solves | What Still Must Be Verified |
| --- | --- | --- |
| Making `index` `volatile` | Improves visibility of updates across threads | Does not make `index++` atomic; does not fix checkpoints |
| Using `AtomicInteger` | Issues unique indices within a single process | Does not guarantee state after rollback/restart |
| Wrapping `read()` with a lock | Prevents two reads from running concurrently | Chunks can still process/commit out of order |
| Using `@StepScope` in the same step | Binds reader to `StepExecution` | Threads in the same `StepExecution` can still share it |
| `saveState(false)` | Disables persisting reader state for restarts on some readers | Does not make `read()` thread-safe; usually loses resume capability |
| Increasing the connection pool | Reduces connection wait if actually starved | Does not fix cursor/index contention |

## 5. Fix 1: Keep a Single Reader Thread and Offload Heavy Processing Appropriately

If the reader is unsafe to share, the easiest option to verify is **not having multiple threads read from the same instance**. A sequential chunk-oriented step is appropriate when processing cost is low or read I/O is the true bottleneck.

```java
// Spring Batch 5+ example: sequential read/write step.
// No taskExecutor configured on this chunk step.
return new StepBuilder("sequentialImportStep", jobRepository)
        .<Order, ProcessedOrder>chunk(100, transactionManager)
        .reader(orderReader)
        .processor(orderProcessor)
        .writer(orderWriter)
        .build();
```

If the **processor** is CPU-heavy or calls slow services, consider Spring Batch Integration's `AsyncItemProcessor`/`AsyncItemWriter` to offload processor work to an executor while keeping reading on the coordinator thread. Use this only after checking: processor thread safety, result ordering, timeouts, `Future` error handling, transaction boundaries, and how throughput is measured. Do not assume async processing automatically makes the whole job or side effects safe.

Another option is splitting work into multiple **independent parallel steps** if data streams, readers, and resources allow each step to own its own state. This is a key distinction between *multiple independent steps* and *multiple threads sharing one step execution*.

**Trade-off:** sequential reading is easy to reason about and restart; however, if reader speed limits the entire pipeline, adding processing threads cannot push throughput past what the reader supplies. Measure the bottleneck before choosing.

## 6. Fix 2: Partitioning — Each Partition Gets Its Own Reader and Checkpoint

For large workloads that can be split into **non-overlapping** data domains, partitioning is usually the more durable scaling approach. Each partition has its own `StepExecution` and `ExecutionContext`; a dedicated reader is instantiated per partition to keep state independent.

Suppose file data is split across `orders-000.csv`, `orders-001.csv`, etc. Each partition receives an `inputFile` path in its `ExecutionContext`, and the worker step builds its reader like this:

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.FileSystemResource;

@Bean
@StepScope
public FlatFileItemReader<OrderRow> partitionReader(
        @Value("#{stepExecutionContext['inputFile']}") String inputFile) {
    return new FlatFileItemReaderBuilder<OrderRow>()
            .name("partitionOrderReader")
            .resource(new FileSystemResource(inputFile))
            .linesToSkip(1)
            .delimited()
            .names("orderId", "amount")
            .targetType(OrderRow.class)
            .build();
}
```

In this example, `OrderRow` is a JavaBean with a no-arg constructor and `orderId`, `amount` properties matching the mapper. The manager's `Partitioner` must supply a **distinct** `inputFile` for each partition; if every partition receives the same file, creating separate readers will still reprocess the entire input. Files must be accessible where workers run; in distributed deployments, use controlled shared storage/paths.

Expected processing flow:

```mermaid
flowchart TD
    M[Manager / Partitioner] --> P0[Partition 0: file A]
    M --> P1[Partition 1: file B]
    M --> P2[Partition 2: file C]
    P0 --> R0[Step-scoped reader 0]
    P1 --> R1[Step-scoped reader 1]
    P2 --> R2[Step-scoped reader 2]
    R0 --> X0[ExecutionContext 0]
    R1 --> X1[ExecutionContext 1]
    R2 --> X2[ExecutionContext 2]
```

If the source is a database, you can partition by key ranges `[minId, maxId)` or independent key sets. For example:

```sql
-- Worker for partition P, using non-overlapping boundary predicates.
SELECT id, amount
FROM orders
WHERE id >= :minId
  AND id <  :maxId
  AND id <= :snapshotMaxId
ORDER BY id;
```

Here `snapshotMaxId` is a bound confirmed at planning time, which **is not enough by itself to create a consistent snapshot** if records can be updated or deleted mid-run. Depending on requirements, pin the scope by `businessDate`, watermark, snapshot isolation, or a materialized key list. Readers must use queries with deterministic ordering and appropriate checkpoints; avoid `OFFSET` paging over mutating datasets.

Also verify:

- **No gaps and no overlaps:** the union of partitions equals the expected input domain; test boundary cases and empty ranges.
- **Stable partition names on restart:** keys like `partition0`, `partition1`, ... must stay mapped to their corresponding data ranges and remain recoverable on re-run.
- **Dedicated reader per `StepExecution`:** `@StepScope` is applied properly and delegates do not accidentally share a singleton cursor or buffer.
- **Workers and writer can handle the load:** concurrency does not exceed DB connection, CPU, disk I/O, broker, or downstream API limits.
- **Idempotency and retries:** re-running a partition does not produce duplicates even if a failure occurs after calling an external API.

**Do not try to force per-thread readers with `ThreadLocal` inside the same step**: thread pools reuse threads across chunks, whereas the framework manages state and checkpoints per `StepExecution`, not per thread. Partitioning makes ownership and checkpoint boundaries explicit.

## 7. Fix 3: Synchronize Reads Only When Sharing a Reader Is Unavoidable

If you must keep a multi-threaded step with a stateful reader, you can serialize `read()` calls using a decorator. Spring Batch provides `SynchronizedItemStreamReader` to synchronize delegate reads; illustrative configuration:

```java
import org.springframework.batch.item.support.SynchronizedItemStreamReader;
import org.springframework.batch.item.support.builder.SynchronizedItemStreamReaderBuilder;

SynchronizedItemStreamReader<OrderRow> synchronizedReader =
        new SynchronizedItemStreamReaderBuilder<OrderRow>()
                .delegate(flatFileItemReader)
                .build();
```

The decorator addresses the risk of **two concurrent `read()` calls** touching the delegate; reading is serialized, so read throughput does not automatically scale with thread count. Inside a concurrent chunk step, items read can still be processed or committed out of order. Therefore, **do not treat this as a restartability guarantee** if re-reading an item causes issues; test mid-chunk failures, rollbacks, and restarts. The `ItemStream` interface also involves `open/update/close`, so you must understand the lifecycle and how the reader persists checkpoints.

A manual approach is writing a wrapper with `synchronized read()`, but if the reader implements `ItemStream`, the wrapper must also forward `open/update/close` calls along the step lifecycle. Writing `synchronized` around `read()` while dropping `ItemStream` can break restartability. Prefer the standard decorator and verify in real tests.

**Consider this approach when:** data tolerates the verified recovery semantics, reading is not the bottleneck, and downstream processing benefits from concurrency. If every item must be processed strictly once across rollbacks and restarts, prefer independent partitions, idempotent writers, and reconciliation.

## 8. Do Not Use `saveState(false)` as a "Race Fix Switch"

A misleading shortcut is setting `saveState(false)` on `FlatFileItemReader` or another reader and concluding multi-threading is now safe. Distinguish clearly:

- `saveState(false)` (if supported by the reader) disables writing reader state into `ExecutionContext`.
- It **does not synchronize** operations on cursors, line counters, or underlying resources.
- When a job stops midway and restarts, the ability to resume from the exact position may be lost; you must evaluate replay strategies, reconciliation, and idempotency.
- In designs that intentionally omit checkpoints and can safely re-read inputs, disabling state is a deliberate choice; clearly document the **expected restart behavior**.

Similarly, **changing a reader bean between singleton and prototype** does not automatically fix races: what matters is which instance threads actually share and which checkpoint belongs to it. Declaring a `prototype` bean yet injecting **one instance** into a shared step still creates the same bug.

## 9. Consequence Example: Job Succeeds While Reports Miss Transactions

**Hypothetical scenario:** a job imports 1 million transactions from CSV using `FlatFileItemReader`, chunk size 200, and a 6-thread `TaskExecutor` for parallel processing. Transactions are sent to a writer with a side effect inserting into `settlement_event`.

**Symptoms:** after enabling concurrency, the job sometimes reports `COMPLETED`, yet the count of distinct transaction keys at the destination is lower than the input count. Some runs throw duplicate key errors; sequential runs do not reproduce it. When the job ends `FAILED` midway and restarts, the discrepancy grows.

**Investigation steps:**

1. Identify the actual reader bean and instance used by `StepExecution`; inspect `taskExecutor`, `gridSize`, chunk settings, and thread count.
2. Reconcile `COUNT(*)`, `COUNT(DISTINCT transaction_id)`, and source vs. target key sets; separate legitimately filtered records from missing ones.
3. Inspect `BATCH_STEP_EXECUTION` for the exact `JOB_EXECUTION_ID`: `READ_COUNT`, `WRITE_COUNT`, `FILTER_COUNT`, `SKIP_COUNT` (all types), `ROLLBACK_COUNT`, `COMMIT_COUNT`, `EXIT_CODE`.
4. Read the first exception and retry/rollback logs; inspect checkpoints before and after the failure along with writer side effects outside transactions.
5. Reproduce in an isolated environment with the same input and concurrency, then compare against a sequential run or a partitioned design with isolated readers.

**Plausible hypothesis:** the reader holds mutable state shared across chunks; as read calls interleave, read positions and checkpoints fail to preserve expected boundaries. This remains a **hypothesis** until backed by configuration, log, and reconciliation evidence. Duplicate keys could also stem from duplicate input data, side-effect retries, or writer bugs; check to rule those out.

**Recommended remediation:** temporarily run the step sequentially to ensure correctness while investigating, reconciling, and backfilling affected data per business rules. Then move to partitions with disjoint inputs, dedicated step-scoped readers, idempotent writers, and restart tests. Choose worker count based on measured performance and DB connection budgets; do not blindly raise pool sizes or retry limits before finding the root cause.

## 10. Measuring and Testing to Prove the Fix

Standard tests running on a single thread are insufficient to catch this anti-pattern. Test the same input across multiple configurations with verifiable invariants.

| Scenario | Verification Method | Passing Condition |
| --- | --- | --- |
| Single-thread baseline | Read full input and reconcile by ID | No missing or duplicate records beyond business rules |
| Increased concurrency | Repeat across 2/4/8 threads, small/large chunks | Target key set matches baseline with zero random drift |
| Increased thread interleaving | Inject artificial delays in processor/writer in test env | Does not break uniqueness, or ordering if business requires it |
| Mid-chunk failure | Inject exceptions before/after commit and restart | Complete data, zero duplicate side effects |
| Sudden worker termination | Kill a worker on a partition with progress | Partition recovers per policy; no input records dropped |
| Partition data skew | One partition holds far more records than others | Correct results, within SLA, no resource exhaustion |
| Mutating input mid-run | Simulate insert/update/delete if workload allows | Behavior matches defined snapshot/watermark contract |

Write invariants as automated checks or queries:

```sql
-- Total rows and distinct keys in raw output.
SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT order_id) AS distinct_orders
FROM imported_orders
WHERE batch_run_id = :runId;
```

```sql
-- Keys appearing multiple times in output for a single run.
SELECT order_id, COUNT(*) AS occurrences
FROM imported_orders
WHERE batch_run_id = :runId
GROUP BY order_id
HAVING COUNT(*) > 1;
```

These two queries are only the first step. Also compare **source key set minus target key set** and vice versa, accounting for valid filter/skip rules; verify checksums or monetary totals if business requires it. If the writer uses upsert, the final table may hide duplicate writes; in that case, use audit logs or event logs to detect duplicate side effects.

**Why `READ_COUNT == WRITE_COUNT` is not enough:** if a reader returns item X twice and omits item Y, read and write counts can still match. Correctness verification must rely on business identifiers and values, not just framework progress counters.

## 11. Runbook When Suspecting a Shared Stateful Reader

1. **Scope the incident:** identify `JOB_INSTANCE_ID`, `JOB_EXECUTION_ID`, step, partition list, and recent concurrency changes near the time discrepancy appeared.
2. **Preserve evidence:** save execution metadata, versions/configs, exception logs, executor thread info, checkpoints, and input/output reconciliation results. Scrub sensitive data before sharing.
3. **Inspect ownership:** is the reader instance singleton, step-scoped, or per-partition? Does it hold an internal shared delegate, cache, `Iterator`, or cursor?
4. **Assess correctness:** reconcile by business key, detect duplicates/missing items, and check whether the writer is idempotent or has external side effects.
5. **Contain impact:** until safety is proven, throttle concurrency or stop the pipeline via standard operational procedures; avoid repeated restarts that risk multiplying duplicate data.
6. **Choose the right fix:** sequential reader, partitioning with independent readers, or a synchronized decorator with restart testing, guided by the real bottleneck.
7. **Drill recovery:** test mid-chunk failures, rollbacks, restarts, and worker crashes on the same input; verify data rather than relying solely on `BatchStatus.COMPLETED`.
8. **Monitor after the fix:** track throughput, latency, active workers, DB pool, queue backlog, read/write/skip/rollback counts, and reconciliation errors; verify no recurrence under peak load.

If missing or duplicate data already occurred in production, remediation must include a **reconciliation/compensation plan** for affected records. Never manually edit `BATCH_STEP_EXECUTION` or `ExecutionContext` to force the framework to "skip" records; doing so can break restart history and business consistency.

## 12. Architecture Selection Rules

| Actual Conditions | Preferred Approach | Trade-offs to Account For |
| --- | --- | --- |
| Small input, correctness/restart critical, cheap reader | Sequential step, single-thread stateful reader | Read throughput capped at one thread |
| Lightweight reader, expensive processor | Keep reading sequential, consider async processor | Must verify thread safety and async error handling |
| Input splittable by stable file/ID/range | Partitioning, dedicated reader per `StepExecution` | Partitioning overhead, skew/restart management |
| Forced to share reader in multi-threaded step | Synchronized decorator and strict restart testing | Reads are serialized; checkpoint correctness must be proven |
| Need to scale across multiple machines | Remote partitioning with independent worker readers | Message delivery, idempotency, queues, distributed monitoring |

Never pick a technique solely for a higher thread count: **throughput only counts when outputs are accurate, restarts are predictable, and resources keep headroom**. If the bottleneck is in DB/IO, adding threads or partitions can simply increase contention; measure p95 latency, connection waits, and actual throughput.

## 13. Practice Exercise and Check Questions

**Scenario:** a step processes 500,000 transactions using `JdbcCursorItemReader`, chunk size 100. A new configuration adds a 4-thread `TaskExecutor` to the same step while leaving the reader `@StepScope`. The job runs faster, but during a restart duplicate writes to an external API are discovered. A colleague proposes `saveState(false)` and `AtomicInteger` for a "permanent fix."

Answer the following:

1. Why does `@StepScope` not guarantee an independent reader per thread in this step?
2. Which risk does `AtomicInteger` solve, and what risks remain for the JDBC cursor and checkpoint?
3. Why is `saveState(false)` not a default recovery solution?
4. Which two architectural options would you prioritize, and what metrics/tests are needed before production?
5. How can you verify whether the external API received duplicate submissions for the same transaction during a restart?

**Hints:** in a multi-threaded step, chunks belong to the same `StepExecution`, so they can share a step-scoped reader. `AtomicInteger` does not make a `ResultSet`, transactions, or checkpoints thread-safe; `saveState(false)` usually loses resume position. Consider sequential reading or partitioning with independent readers/cursors and non-overlapping data slices. Verify using failure/restart tests, business-key reconciliation, and durable idempotency keys on the API—not just call counts or `COMPLETED` status.

---

**Operational takeaway:** sharing a stateful reader across threads is a dangerous anti-pattern because bugs can silently corrupt data and only surface during retries or restarts. When scaling Spring Batch, explicitly define **who owns reader state**, **which execution unit owns checkpoints**, and **how data correctness is proven**. Partitioning with dedicated readers or keeping a single reader thread keeps state boundaries clear; every concurrency design must be validated with data reconciliation, failure testing, and resource measurements.
