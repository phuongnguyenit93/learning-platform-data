# How Are Chunks Processed Concurrently in a Spring Batch Multi-threaded Step?

## 1. Problem: A Step Needs to Process Millions of Records

In the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal goes beyond merely configuring multiple threads. We need to understand precisely how Spring Batch distributes work, transactions, and state to increase throughput while preserving data correctness, retry/restart capability, and avoiding database contention.

Suppose a nightly job reads 2 million orders. Each order must have a business value recalculated and then written to the database. One chunk holds 100 orders; writing one chunk incurs significant database wait time. In a sequential step, the next chunk only starts after the current chunk finishes. A **Multi-threaded Step** allows multiple chunks to execute concurrently across threads within the same process.

Example configuration:

- `chunkSize = 100`: each chunk contains up to 100 input items before reaching commit; the final chunk may have fewer.
- `TaskExecutor` has four worker threads.
- The threads execute **a single Step definition and a single `StepExecution`**.
- Each chunk has its own processing/writing transaction boundary, but items and shared resources must satisfy thread-safety requirements.

In this lesson we will answer: who pulls items from the reader, when the processor/writer run, why chunks may complete out of order, which thread owns a transaction, where race hazards lie, and how to measure whether increasing concurrency actually helps.

## 2. First: How Does Sequential Chunk-Oriented Processing Work?

A typical chunk-oriented Step has three components:

1. **`ItemReader`:** calls `read()` repeatedly to fetch items until the chunk size is reached or data is exhausted.
2. **`ItemProcessor`:** processes each item; the processor can transform the item, filter it by returning `null`, or throw an error.
3. **`ItemWriter`:** receives `Chunk<? extends T>` and writes the batch of processed items.

Overview for a chunk of 3 items:

```text
Begin transaction
  reader.read() -> item 1
  reader.read() -> item 2
  reader.read() -> item 3
  processor.process(item 1)
  processor.process(item 2)
  processor.process(item 3)
  writer.write([result 1, result 2, result 3])
  save state/checkpoint as configured
Commit transaction
```

This is the typical logical sequence of a chunk processing cycle; exact transaction/checkpoint details depend on `PlatformTransactionManager`, the reader/writer types, and the Step configuration. **A chunk does not mean a single database transaction spanning every external system**. Calling an API, sending an email, or writing to another service does not automatically roll back with the JDBC transaction.

In a **sequential** Step, chunks complete one after another:

```text
Main thread:
  Chunk A: read -> process -> write -> commit
  Chunk B: read -> process -> write -> commit
  Chunk C: read -> process -> write -> commit
```

If time is mainly spent waiting on I/O and the components can safely run concurrently, this approach may underutilize available resources.

## 3. When TaskExecutor Is Enabled: The Entire Chunk Processing Cycle Is Distributed

In Spring Batch, configuring `taskExecutor(...)` on a chunk-oriented Step lets the framework run **chunk processing turns** on threads from the `TaskExecutor`.

The key point is that **the unit that can execute concurrently is a chunk processing turn**. By default, this is not a fixed three-thread pipeline like "thread A only reads, thread B only processes, thread C only writes." Depending on design and error handling, each turn performs the read/process/write/commit operations of a chunk on its worker thread.

```mermaid
flowchart TB
    S["One shared StepExecution"] --> E["TaskExecutor receives chunk execution turns"]
    E --> A["Worker thread 1: read / process / write / commit Chunk A"]
    E --> B["Worker thread 2: read / process / write / commit Chunk B"]
    E --> C["Worker thread 3: read / process / write / commit Chunk C"]
    E --> D["Worker thread 4: read / process / write / commit Chunk D"]
    A --> R["Target data / JobRepository"]
    B --> R
    C --> R
    D --> R
```

**Differences to remember:**

- There is **one `StepExecution`** for this multi-threaded Step; all threads participate in that single execution.
- `ItemReader`, `ItemProcessor`, and `ItemWriter` may be the **same bean instances** shared by multiple threads. Spring does not automatically clone them into one instance per thread.
- If a reader has a cursor, counter, buffer, or mutable resource, it needs an explicit protection mechanism.
- Chunks **are not guaranteed to finish in input order**. A chunk that started later may commit before a chunk that started earlier.
- A typical transaction manager binds the transaction context to the active thread; chunk transactions are generally independent across different threads. Do not rely on a `ThreadLocal` set on the main thread assuming worker threads will inherit it intact.

### Illustrative Timeline

Suppose each chunk has 3 items and there are three worker threads. The threads contend for calling `reader.read()` on the same data source; a safe reader can hand out each item exactly once, but which thread receives which item also depends on execution scheduling.

| Time | Thread 1 | Thread 2 | Thread 3 |
|---|---|---|---|
| T0 | Starts chunk A, reads items | Starts chunk B, reads items | Starts chunk C, reads items |
| T1 | Enough items, runs processor | Enough items, runs processor | Enough items, runs processor |
| T2 | Waits for DB lock in writer | Writer writes quickly | Processor calls slow service |
| T3 | Still waiting on DB | **Commits chunk B** | Waiting on service |
| T4 | **Commits chunk A** | Starts chunk D | Waiting on service |
| T5 | Finishes turn D | — | **Commits chunk C** |

This table only illustrates possible interleaving; actual timing depends on the executor, reader, processor, writer, database, and transaction configuration. If input IDs are 1–9, **do not assume** that A always receives 1–3, B receives 4–6, and C receives 7–9. Calls to `read()` can interleave, even when the read operation itself is synchronized.

Thus, **"concurrent chunks" does not mean "writing results in the original item order"**.

## 4. Transaction Boundaries of Concurrent Chunks

A general execution flow model:

```mermaid
sequenceDiagram
    participant S as StepExecution
    participant E as TaskExecutor
    participant T1 as Worker T1
    participant T2 as Worker T2
    participant DB as Business DB
    S->>E: Schedule chunk executions
    E->>T1: Execute chunk A
    E->>T2: Execute chunk B
    T1->>T1: Read + Process A
    T2->>T2: Read + Process B
    T2->>DB: Write B in transaction B
    DB-->>T2: Commit B
    T2-->>S: Report chunk B result
    T1->>DB: Write A in transaction A
    DB-->>T1: Commit A
    T1-->>S: Report chunk A result
```

Note: in standard transaction configurations, the transaction may begin before read/process rather than only when the writer runs. The diagram omits begin/rollback commands to emphasize that two transactions can run in parallel and commit out of order.

Three consequences follow from this:

**One chunk rolling back does not undo other already-committed chunks.** If thread T1 fails and chunk A's transaction rolls back, T2's chunk B may already be committed. When the overall step becomes `FAILED`, the target data may be in a **partially completed** state; restart must account for already-written data.

**A single `StepExecution` holds aggregated counters.** `readCount`, `writeCount`, `commitCount`, and `rollbackCount` reflect the entire step, not one execution per thread. Aggregated statistics and checkpoints in a concurrent environment must be interpreted carefully: counters may update at different times and do not by themselves indicate which specific items have committed.

**JDBC transactions do not automatically cover external side effects.** Worker T1 may call an API successfully and then roll back the DB transaction. On retry, the API may be called again; an idempotency key or transactional outbox is required if the operation has business side effects.

## 5. Configuring a Multi-threaded Step with Spring Batch 5.x

The following example illustrates Java 17 + Spring Batch 5.x. Suppose we have a `business.orders` table:

```sql
CREATE TABLE business.orders (
    id BIGINT PRIMARY KEY,
    batch_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    processed_amount NUMERIC(18, 2)
);
CREATE INDEX idx_orders_batch_id_id
    ON business.orders (batch_id, id);
```

Business rule: read orders for a given `batchId`, compute `processed_amount = amount * 1.10`, and update the value by `id`. This is a **deterministic assignment derived from immutable input data**, so it can be repeated if the same batch must be reprocessed from the beginning. In a real system, the formula and rounding policy must match business requirements.

### 5.1. ThreadPoolTaskExecutor to Bound Concurrency

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class ConcurrentChunkConfig {

    @Bean("chunkWorkerExecutor")
    ThreadPoolTaskExecutor chunkWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-chunk-");
        executor.initialize();
        return executor;
    }
}
```

`corePoolSize = 4` and `maxPoolSize = 4` cap the pool's worker thread count in the example. `queueCapacity` manages queued tasks; it **does not create extra throughput** if the DB or target service is already saturated. This configuration is only a starting point for testing; measure throughput, lock waits, connection pool, and CPU before increasing it.

### 5.2. Reader: Using Step Scope and Synchronizing read()

A standard `JdbcCursorItemReader` holds cursor state and **must not have multiple threads calling `read()` simultaneously**. This example uses `SynchronizedItemStreamReader` to serialize `read()` calls to the underlying reader. Reading from a single cursor remains sequential; once chunks have their items, they can still process/write in parallel.

In the same configuration class above, add the following beans:

```java
import java.math.BigDecimal;

import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.item.support.SynchronizedItemStreamReader;
import org.springframework.batch.item.support.builder.SynchronizedItemStreamReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

// Declared inside ConcurrentChunkConfig.
record OrderRow(long id, BigDecimal amount) {}

@Bean
@StepScope
JdbcCursorItemReader<OrderRow> orderCursor(
        DataSource dataSource,
        @Value("#{jobParameters['batchId']}") Long batchId) {

    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("orderCursor")
            .dataSource(dataSource)
            .sql("""
                SELECT id, amount
                  FROM business.orders
                 WHERE batch_id = ?
                 ORDER BY id
                """)
            .preparedStatementSetter(ps -> ps.setLong(1, batchId))
            .rowMapper((rs, rowNum) -> new OrderRow(
                    rs.getLong("id"), rs.getBigDecimal("amount")))
            .saveState(false)
            .build();
}

@Bean
@StepScope
SynchronizedItemStreamReader<OrderRow> orderReader(
        JdbcCursorItemReader<OrderRow> orderCursor) {

    return new SynchronizedItemStreamReaderBuilder<OrderRow>()
            .delegate(orderCursor)
            .build();
}
```

**Explanation of choices:**

- `@StepScope` creates the bean per `StepExecution` and allows injecting `batchId` when the step starts. However, **threads within the same `StepExecution` still share the same target reader**. Therefore, Step Scope **does not replace** synchronization.
- `SynchronizedItemStreamReader` protects the delegate's `read()` method from concurrent invocations. It does not make all business operations of the reader parallel, and it can turn reading into a bottleneck.
- `saveState(false)` is chosen **deliberately for the example**. When a reader is stateful and multiple chunks are read/committed out of order, a cursor-position checkpoint may not accurately represent a committed prefix of the data. Disabling reader state means restarting a failed step **reads again from the beginning**; for instance, the writer must tolerate rewriting the same IDs.
- If the reader must restart at the exact position to avoid rescanning large datasets, evaluate independent partitioning strategies, durable work-marking using business keys, or a sequential processing model. **Simply adding a synchronized wrapper does not completely solve the restart problem.**
- `JdbcCursorItemReader` holds a single cursor read alternately by multiple threads. Its viability must be verified with the actual JDBC driver, connection management, and runtime environment; if unsuitable, choose a different reader/design rather than forcing unsafe resource sharing.

The query must read a **stable dataset**. Do not add a condition like `WHERE processed_amount IS NULL` if the writer concurrently modifies `processed_amount` and restarts still rely on read positions; that can cause the result set to shift.

### 5.3. Stateless Processor and Replay-Safe Writer

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

import javax.sql.DataSource;

import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

// Declared inside ConcurrentChunkConfig.
record ProcessedOrder(long id, BigDecimal processedAmount) {}

@Bean
ItemProcessor<OrderRow, ProcessedOrder> orderProcessor() {
    return item -> new ProcessedOrder(
            item.id(),
            item.amount()
                    .multiply(new BigDecimal("1.10"))
                    .setScale(2, RoundingMode.HALF_UP));
}

@Bean
JdbcBatchItemWriter<ProcessedOrder> orderWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<ProcessedOrder>()
            .dataSource(dataSource)
            .sql("""
                UPDATE business.orders
                   SET processed_amount = ?
                 WHERE id = ?
                """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setBigDecimal(1, item.processedAmount());
                ps.setLong(2, item.id());
            })
            .assertUpdates(true)
            .build();
}
```

The processor holds no mutable fields across items; each invocation uses local data, making it suitable for concurrent calls. The JDBC writer in this example uses the `DataSource`/pool and per-call SQL parameters without holding a shared write cursor. You must verify in practice that the chosen **writer implementation** supports sharing, and avoid adding mutable fields such as `currentItem` or `currentBatch` inside a singleton.

Regarding replay safety: updating a deterministically computed value by `id` does not accumulate on every replay, unlike:

```sql
-- Not idempotent if chunk is re-executed:
UPDATE business.orders
SET processed_amount = processed_amount + ?
WHERE id = ?;
```

When a job involves financial transactions, sending emails, or publishing events, you must have corresponding business keys, unique constraints, idempotency keys, or an outbox. You cannot infer that an entire processing step is replay-safe just because a single `UPDATE` statement in the example is idempotent.

### 5.4. Attaching the Executor to the Chunk Step

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.support.SynchronizedItemStreamReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

// Declared inside ConcurrentChunkConfig.
@Bean
Step concurrentOrderStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        SynchronizedItemStreamReader<OrderRow> orderReader,
        ItemProcessor<OrderRow, ProcessedOrder> orderProcessor,
        JdbcBatchItemWriter<ProcessedOrder> orderWriter,
        @Qualifier("chunkWorkerExecutor") ThreadPoolTaskExecutor executor) {

    return new StepBuilder("concurrentOrderStep", jobRepository)
            .<OrderRow, ProcessedOrder>chunk(100, transactionManager)
            .reader(orderReader)
            .processor(orderProcessor)
            .writer(orderWriter)
            .taskExecutor(executor)
            .build();
}
```

The code snippets are split by purpose for readability: place the `record`s and `@Bean` methods inside the corresponding `@Configuration` class, then declare a `Job` that runs `concurrentOrderStep`; `DataSource`, `JobRepository`, and `PlatformTransactionManager` configurations must be provided to the application. When using multiple datasources, use `@Qualifier`/dedicated configuration so the writer and transaction manager target the business DB while the repository points to the chosen metadata DB.

In Spring Batch 5 versions, the legacy `throttleLimit` API has been marked deprecated. You should proactively bound the executor, inspect the queue/task scheduling mechanism and specific Batch version; if tighter control over in-flight tasks is needed, consider configuring an appropriate `RepeatOperations` rather than relying solely on a deprecated throttling parameter.

**Important limitation of the example:** this demonstrates the mechanism and safe choices, not a promise that a shared cursor will deliver high performance. The reader has only one cursor and `read()` is serialized; this approach makes the most sense when the processor/writer take enough time to overlap work across threads. Run integration tests against the same driver and database intended for production.

## 6. Chunks Can Read Interleaved Items: An Easy-to-Miss Example

With input `1, 2, 3, 4, 5, 6` and `chunk(3)`, suppose a reader is synchronized **per `read()` call**:

```text
Thread A: read() -> 1
Thread B: read() -> 2
Thread A: read() -> 3
Thread B: read() -> 4
Thread A: read() -> 5
Thread A: chunk [1, 3, 5] full, start processing
Thread B: read() -> 6
Thread B: chunk [2, 4, 6] full, start processing
```

Even though the reader emits items in order 1, 2, 3, 4, 5, 6, **chunks A and B do not necessarily contain contiguous ranges**. Synchronizing `read()` ensures one call does not corrupt another call's state; it **does not lock all three reads of a chunk together**.

This affects:

- **Order preservation:** if output must follow the exact original order, a multi-threaded Step is usually unsuitable without a post-processing sort/merge step.
- **Dependencies:** you must not rely on "item N was written before processing N+1."
- **Lock contention:** two chunks may update different records yet contend on table locks, index locks, external resources, or triggers.
- **Checkpoint correctness:** a read position moving forward does not mean all preceding items have been committed.

If business rules require each worker to own **a stable set of items**, evaluate partitioning by ID range/file/shard. Each partition receives its own `ExecutionContext` and usually its own reader, making restart and tuning strategies much clearer to build.

## 7. Thread Safety: Which Components Are Shared?

A multi-threaded Step can invoke **the same bean** concurrently. Evaluate each component as follows:

| Component | Common state | How to handle |
|---|---|---|
| `ItemReader` cursor/file | Current row, cursor, file position | Usually not thread-safe; consider `SynchronizedItemStreamReader` or changing architecture |
| `ItemReader` stateless / thread-safe queue | Atomic offset, synchronized queue | Can be used concurrently, but must address item loss/restart and transactions |
| Pure-function `ItemProcessor` | Holds no mutable fields | Generally suitable for concurrency |
| `ItemProcessor` with mutable cache/counter | `HashMap`, `ArrayList`, counter | Use concurrent data structures or redesign; verify aggregation correctness |
| `ItemWriter` updating DB via pool | Per-request and per-transaction state | Can be suitable if the implementation supports sharing and holds no cross-thread mutable buffers |
| `ItemWriter` writing to the same file | File handle, write position | Must serialize/coordinate writes; consider separate writers or partitioning by file |
| Listener | Counters, accumulators, mutable context | May be called from multiple threads; avoid races and ordering assumptions |
| `ExecutionContext`/`StepExecution` | Restart state and metrics of **one step** | Do not store/checkpoint by mutating an uncontrolled shared cursor |
| `@StepScope` | Target bean per `StepExecution` | **Does not create one instance per worker thread**; does not resolve races automatically |

Example of an unsafe processor:

```java
class UnsafeProcessor
        implements ItemProcessor<OrderRow, ProcessedOrder> {

    private long processedCount = 0; // Updated by multiple threads concurrently.

    @Override
    public ProcessedOrder process(OrderRow item) {
        processedCount++; // Race condition: increments may be lost.
        return new ProcessedOrder(item.id(), item.amount());
    }
}
```

If you only need metrics, use a proper structured metrics tool or thread-safe counter; never use mutable fields on a singleton processor as recovery state. `AtomicLong` resolves the increment race, but it **does not** automatically handle rollbacks, recounting on retries, or synchronization with `JobRepository`.

### Why @StepScope Is Not Enough

In a multi-threaded Step, worker threads share **a single `StepExecution`**. Thus, a bean marked `@StepScope` still has **one target instance in that execution** and can be accessed by multiple threads concurrently.

By contrast, **partitioning** creates **one `StepExecution` per partition**. When using `@StepScope` with partitioning, each reader can have its own instance per partition. This is a difference in isolation model, not a minor syntax difference.

## 8. External Resources and Concurrency Limits

Suppose the executor has 8 threads and each chunk uses one JDBC connection to write. If the pool only has 4 connections, chunks will end up waiting on each other; increasing threads from 8 to 16 will not solve the DB bottleneck. If the writer holds transactions too long or updates the same index region, lock waits may even increase.

A useful **concurrency budget**:

```text
active_chunk_threads <= executor concurrency
DB writer connections  <= connection pool limit
actual throughput      = min(read capacity, process capacity,
                             write/commit capacity, external-service capacity)
```

This is a qualitative relationship: actual connection usage also depends on transactions, readers, other datasources, and background tasks. When using a long-lived cursor connection, remember to count the connection held by the reader as well.

In CPU-bound workloads, having too many workers compared to CPU cores can increase context switching. In I/O-bound workloads, concurrency can hide wait latency, but it puts pressure on the connection pool, database locks, and target service rate limits.

### How Chunk Size Interacts with Concurrency

| Chunk size | Potential benefits | Costs/risks |
|---|---|---|
| Small, e.g., 10 | Short transactions, easy rollback, shorter lock hold time | Frequent commits, high commit overhead |
| Medium, e.g., 100–500 | Balances commit count and data volume per chunk | Needs measurement against real workload |
| Very large, e.g., 5,000 | Reduces commit count in some cases | Long lock holds, higher memory usage, rollbacks discard more work |

There is no "optimal chunk size" for every system. Choose based on item processing time, statements per transaction, JDBC batch size, memory limits, locks, and error frequency.

### Do Not Treat Queue Capacity as In-Flight Chunks

`ThreadPoolTaskExecutor` distinguishes **running tasks** from **tasks waiting in the queue**. If workers are busy and the queue grows long, memory and latency can climb while throughput stays flat. Pool/queue configuration and rejection policies should be tested as part of flow control. Do not assume `queueCapacity=8` always means at most eight chunks are "in-flight" across the entire step.

## 9. Retry, Rollback, and Restart When Chunks Run Concurrently

Suppose three chunks are in progress:

- Chunk A has successfully committed 100 items.
- Chunk B fails due to a DB timeout and is rolling back or retrying.
- Chunk C has finished writing to the DB, but metadata/progress updates may not yet be durably persisted.

If an error causes the Step to fail, other chunks may have already committed. On restart, Spring Batch must rely on metadata/checkpoints and step policies; **it cannot simply resume reading from the "last read item"**. Because multiple chunks can commit out of order, a single cursor position does not accurately represent the set of committed items.

### Retry Within a Live JVM

Retry policies apply when the framework catches an exception, such as a deadlock or transient service error. Retrying can cause the same item/chunk to be reprocessed, depending on the exception and transaction configuration. Therefore, the processor/writer must account for:

- **Idempotency:** deterministic assignment by business key, valid upsert, unique constraints.
- **Transactions:** does rollback actually cover the DB side effects?
- **Side effects:** do emails, messages, and external APIs have idempotency keys or an outbox?
- **Order independence:** does the logic still work if chunk C completes before B?

Do not apply skip policies to ignore serious business errors just to force a job to reach `COMPLETED`; clearly define which errors are retryable, which are skippable, and the limit for each.

### Process Crash

If the JVM receives `SIGKILL` or `OOMKilled`, normal error-handling code may not run and metadata can remain `STARTED`. You then need a failover procedure to confirm the execution has truly stopped, inspect committed chunks, and resolve metadata state before restarting. Having multiple threads in `TaskExecutor` does not help a job automatically recover from a dead process.

In the `saveState(false)` example, the reader rescans the dataset from the beginning when the step restarts. If the writer updates `processed_amount` via a deterministic assignment and there are no external side effects, replaying the same items can be safe. However, this **trades restart cost for checkpoint simplicity**: with hundreds of millions of records, rescanning from the start can be prohibitively expensive.

To achieve better per-range restartability, you can use **partitioning with stable ID ranges** and independent `StepExecution`s. Each partition maintains its own checkpoint, allowing only unfinished slices to be rerun when orchestration and data sources are properly designed.

## 10. Comparing Multi-threaded Step with Parallel Steps and Partitioning

| Criterion | Multi-threaded Step | Parallel Steps | Partitioned Step |
|---|---|---|---|
| Concurrent unit | Chunk execution turns within **one** Step | Different Steps within a flow | Multiple `StepExecution`s of the same worker Step logic |
| `StepExecution` | **Shared** across threads | Separate per Step | Separate per partition |
| Data splitting | Shared reader/source must coordinate safely | Each Step handles its own data/function | `Partitioner` supplies source/ID range/context to each partition |
| `@StepScope` | Single target per step; threads can still share it | Isolated targets across step executions | Isolated targets across partition executions |
| Restart | Requires careful checkpointing and handling out-of-order commits | Per Step | Can be managed per stable partition |
| Architectural change | Minimal change if a step already exists | Splits business flow | Must design partitioner and data ranges |
| Scaling across JVMs | Not the goal of this approach | Not by default | Can combine with **remote partitioning** |

**Multi-threaded Step fits best** when per-item logic is independent, processing/writing can execute concurrently, ordering is not required, and shared components are proven thread-safe. If you need to read multiple files or independent data ranges with clean restart semantics, **partitioning** is usually easier to control. If you want to run distinct business stages concurrently, use **parallel steps/split flow**.

Do not choose an architecture just because it spawns many threads. Base the decision on actual bottlenecks, DB resources, ordering requirements, restart complexity, and side-effect risks.

## 11. Measuring Effectiveness: Does Concurrency Actually Increase Throughput?

Before enabling an executor, measure the baseline of the sequential Step on a representative dataset. Then change **only one primary variable at a time** (thread count, chunk size, or pool size) so you can interpret causality.

### Metrics to Collect

| Metric group | Indicators | Meaning |
|---|---|---|
| Step | `readCount`, `writeCount`, `commitCount`, `rollbackCount` | Check progress, completeness, rollbacks |
| Throughput | Items/second, chunks/second | Compare before/after tuning |
| Latency | Read, process, write, commit duration per chunk | Identify the bottleneck layer |
| Executor | Active threads, queue depth, rejected tasks | Detect thread/queue overload |
| HikariCP | Active/idle/pending connections, acquisition latency | See if DB pool blocks concurrency |
| Database | CPU, I/O, lock waits, deadlocks, transaction latency | Detect contention caused by concurrency |
| JVM | CPU, GC, heap, allocation | Detect memory pressure and context switching |
| Business | Unique business keys and accurate results | Ensure throughput doesn't trade away correctness |

Example per-chunk log:

```text
jobExecutionId=507 stepExecutionId=811 step=concurrentOrderStep
thread=batch-chunk-2 chunkItems=100
readMs=20 processMs=180 writeMs=75 commitMs=35
```

This is an example log/telemetry format; attaching `chunkItems` and detailed timings requires appropriate instrumentation, such as listeners/metrics and correlation context. Never assume all threads inherit MDC from the main thread: `TaskExecutor` may need a `TaskDecorator` or explicit context propagation to log job identifiers properly.

### Signs of a Problematic Configuration

- Increasing threads barely changes items/sec: synchronized reader or DB is already saturated.
- Increasing threads reduces items/sec: lock contention, CPU context switching, GC, or DB pool saturation.
- `rollbackCount` and deadlocks increase: DB contention, transactions holding locks too long, retry loops.
- Low CPU, deep task queue, high pending DB connections: I/O or pool bottleneck, not CPU starvation.
- Complete output but wrong order: cannot rely on completion order; architecture does not satisfy ordering requirements.
- Restart produces missing/duplicate output: reader, checkpoint, or side effects are not concurrency-safe.

## 12. Meaningful Testing Before Deployment

Tests must prove **correctness under unpredictable thread scheduling**, not merely prove that multiple thread names appear in logs.

1. **Completeness and uniqueness:** generate data with stable IDs; run with 1, 2, 4, and 8 threads. Compare unique business key counts and per-ID results against the sequential baseline.
2. **Order independence:** inject random delays in the processor in a test environment; verify logic remains correct when chunks finish out of order.
3. **Shared reader:** use a large countable input source; detect missing, duplicate, or misread items when multiple threads invoke `read()`.
4. **Rollback/retry:** deliberately inject transient failures into one chunk while other chunks complete; after recovery, verify no missing items and no duplicate side effects.
5. **Process crash and restart:** terminate the JVM at various points between processing and committing; compare outputs, checkpoints, and metadata. With `saveState(false)`, verify replaying from the start is safe.
6. **Backpressure:** slow down the writer and constrain the connection pool; verify queue depth, memory, and timeouts remain under control.
7. **Saturation:** measure throughput, p95/p99 latency, and lock waits as thread count increases; settle on optimal values against real SLAs.

Tests should use a database/driver close to production because thread scheduling, cursors, transactions, and locking can differ substantially between H2/in-memory and real PostgreSQL/Oracle.

## 13. Misconceptions to Avoid

**"With four threads, each thread automatically reads a quarter of the data."** False in a default multi-threaded Step. Threads can access a shared reader; Spring does not automatically assign disjoint data ranges. To split item sets cleanly, consider partitioning.

**"Each chunk runs on a different thread, so it gets its own StepExecution."** False. Concurrent chunks belong to the same `StepExecution`; a transaction is a different boundary from execution metadata.

**"Using @StepScope makes the reader automatically thread-safe."** False. The scope is bound to `StepExecution`, not to worker threads; synchronization or thread-safe design is still needed if the same instance is accessed concurrently.

**"A synchronized reader means the entire chunk runs sequentially."** False. The wrapper only synchronizes read calls; chunk processing, writing, and transactions can still execute concurrently.

**"Chunk A commits before B in read order."** No such guarantee exists. Do not rely on completion order for logic that requires business ordering.

**"Once the reader offset is saved, restart will never duplicate or skip items."** False when chunks commit out of order. A single position checkpoint does not completely represent committed items; you must design for replay or use a more checkpoint-friendly model.

**"More threads always means faster."** False when the reader, DB pool, CPU, locks, or external services limit throughput.

## 14. Checklist Before Enabling Multi-threaded Step

- [ ] Measured the sequential Step bottleneck and confirmed concurrency can address it?
- [ ] Aware that this uses **a single `StepExecution`** shared across multiple threads?
- [ ] Synchronized any stateful/cursor reader or replaced it with a thread-safe mechanism?
- [ ] Checked processors, writers, listeners, and shared singletons for race conditions?
- [ ] Eliminated assumptions about item order, chunk order, and commit order?
- [ ] Ensured chunk transactions and non-DB side effects have appropriate retry/idempotency handling?
- [ ] Verified reader checkpoints work under out-of-order commits—or if state is disabled, verified replaying from the start is safe?
- [ ] Measured and tuned executor, queue, database pool, and downstream resource limits?
- [ ] Tested with multiple threads, rollbacks, crash/restart, and large datasets?
- [ ] Identified when to switch to partitioning for cleaner data isolation and restartability?

## 15. Conclusion

**Chunks are processed concurrently** when Spring Batch uses a `TaskExecutor` to run multiple chunk read, process, write, and commit turns on worker threads. Chunk turns have independent transactions and can finish out of order, yet they still belong to **the same `StepExecution`** and may share the same reader/processor/writer.

The key to safe implementation is understanding sharing boundaries: protect stateful readers, design race-free processors/writers, never depend on commit order, choose proper checkpoint/replay semantics, and bound concurrency to real resources. A Multi-threaded Step is useful when there is sufficient independent per-item work to parallelize; when each worker needs to own its own data slice and checkpoint, partitioning is often the better architecture. Every scaling decision must be validated by both throughput **and** data accuracy after retry/restart.
