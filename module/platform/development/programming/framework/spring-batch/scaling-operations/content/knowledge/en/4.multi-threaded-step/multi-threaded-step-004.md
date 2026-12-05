# Sequential Writers and Throughput Limits

## 1. Problem in a Multi-Threaded Step

When processing millions of transactions with Spring Batch, we often add multiple workers to shorten step execution time: one worker reads a group of items, processes them, and writes them as a chunk, while other workers run their own chunks. However, **increasing the number of workers does not automatically yield a proportional speedup in writing data**. If every worker must wait on a shared writer or contend on a single output resource, the sequential write segment can become the bottleneck that dictates throughput for the entire step.

In the **Multi-threaded Step** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, this lesson focuses on the case where **the writer must write sequentially** and how to evaluate whether to keep tuning the multi-threaded step, split into partitions, or change the large-data processing architecture. The core principles also apply to parallel steps and distributed processing: measure the actual bottleneck, ensure thread safety, manage transactions, handle retry/restart, and tune concurrency to available resources.

After this lesson, you will be able to:

- Explain why using a `TaskExecutor` **does not serialize** `ItemWriter.write()` by default.
- Distinguish stateful writers that require locking from writers safe enough to write from multiple threads.
- Identify bottlenecks at the writer, lock queues, database connections, transactions, and target resources.
- Estimate throughput limits when the write phase is an unavoidable sequential segment.
- Configure a synchronized writer when genuinely needed and understand its limitations.
- Choose between a multi-threaded step, partitioning, parallel steps, or a distributed write architecture.

> **Important note:** A "sequential writer" is a **design or resource constraint**, not a default Spring Batch rule. When a step uses a `TaskExecutor`, workers can invoke `write()` on the same writer bean **concurrently**. If you need sequential writes, the application must provide an appropriate synchronization mechanism; if you want safe concurrent writes, both the writer and the destination must support it.

## 2. From a Single-Threaded Chunk to Concurrent Chunks

### 2.1. The Chunk Cycle

For a chunk-oriented step, the typical cycle is:

```text
read()  ->  process()  ->  ...  ->  write(chunk)  ->  commit
```

Each chunk has its own transaction scope. In a single-threaded step, these operations execute in order. When a `TaskExecutor` is configured on the step, workers can run **multiple chunk cycles simultaneously**:

```text
Worker A: [read][process][write A][commit A]
Worker B:      [read][process][write B][commit B]
Worker C:           [read][process][write C][commit C]
                         Time  -------->
```

This model only illustrates concurrency potential. In practice, the reader, processor, writer, listeners, resource pools, and target data must all be verified for safe sharing across workers.

### 2.2. A Shared Writer Bean Does Not Automatically Have a Sequential Queue

Consider this configuration:

```java
new StepBuilder("importStep", jobRepository)
    .<InputRow, OutputRow>chunk(200, transactionManager)
    .reader(reader)
    .processor(processor)
    .writer(writer)
    .taskExecutor(chunkTaskExecutor)
    .build();
```

`writer` here can be **a single bean shared** by all workers. Sharing that bean reference does not make Spring Batch place a lock around `write()`. If the writer uses a mutable field, buffer, or shared output stream without protection, overlapping writes can cause lost data, duplicate writes, corrupted ordering, or exceptions.

Conversely, **not every writer needs synchronization**. For example, `JdbcBatchItemWriter` is designed to be usable from multiple threads once configured; each transaction uses JDBC resources within its own context. Arbitrarily wrapping such a writer in a global lock can reduce throughput without delivering any real benefit.

| Write style | Can `write()` be called concurrently? | What to inspect |
| --- | --- | --- |
| Stateless writer, destination supports concurrent transactions | Usually yes, if the implementation confirms thread safety | Connection pool, lock contention, indexes, batch size |
| Writer holding shared buffer/cursor/stream, not thread-safe | Must not be called concurrently without protection | Locks, write ordering, lifecycle, and checkpoints |
| Writer with a lock around `write()` | `write()` calls are serialized | Lock wait time, writer latency, commits outside the lock |
| Each partition has its own writer and independent output scope | Can write in parallel across partitions | Data partitioning, target resources, per-partition restart |
| Independent writers writing to a table with a hot lock | May still be serialized **in the database** | Lock waits, indexes, transactions, connection pool |

## 3. How Does a Synchronized Writer Create a Bottleneck?

Suppose four workers are processing four chunks. If the writer holds an exclusive lock around every `write()` call, only one worker at a time can invoke the delegate writer:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant C as Worker C
    participant L as Writer Lock
    participant W as Shared Writer
    Note over A,C: read/process can run concurrently
    A->>L: acquire lock
    L-->>A: granted write
    A->>W: write(chunk A)
    W-->>A: write complete
    A->>L: release lock
    B->>L: acquire lock
    L-->>B: granted write
    B->>W: write(chunk B)
    W-->>B: write complete
    B->>L: release lock
    C->>L: acquire lock
    L-->>C: granted write
    C->>W: write(chunk C)
    W-->>C: write complete
    C->>L: release lock
```

While worker A is writing, B and C may have finished processing but must wait. Adding more workers increases the number of requests waiting for the lock; **the exclusive write section does not get any faster on its own**.

You should distinguish three levels of "sequential":

1. **Sequential in Java:** The application places `synchronized`/`Lock` around `write()`, allowing one thread at a time into that code block.
2. **Sequential at the target resource:** The writer itself may be thread-safe, yet transactions still wait on a row/table lock, a rate-limited endpoint, an output stream, or a resource that permits only one write operation at a time.
3. **Sequential by business requirement:** Some systems must preserve strict publication sequence; this is a business constraint requiring dedicated design and cannot be inferred merely from synchronizing `write()`.

**Locking around `write()` does not mean serializing transactions or commits.** In a chunk-oriented step, the transaction typically opens before calling the writer and commits after `write()` returns. Worker A may release the writer lock before committing; worker B may enter `write()` while A's transaction is still open. Thus, the order of `write()` calls, the commit order, and the final data order can differ.

## 4. Throughput Limits When a Writer Must Hold a Lock

Let:

- `C`: average number of items in a chunk.
- `T_w`: average time a chunk **holds the exclusive lock** in the writer, in seconds.
- `N`: number of workers able to process chunks concurrently.

If every chunk must pass through the same exclusive write section, the ideal throughput ceiling for the write phase is:

\[
R_{\text{chunk}} \lesssim \frac{1}{T_w},
\qquad
R_{\text{item}} \lesssim \frac{C}{T_w}
\]

For example, with `C = 200` items/chunk and average lock hold time `T_w = 0.15` seconds/chunk:

\[
R_{\text{chunk}} \lesssim 6.67\text{ chunks/s},
\qquad
R_{\text{item}} \lesssim 1\,333\text{ items/s}.
\]

This is the **ideal throughput ceiling from the writer alone** assuming chunks are always full and lock hold time is steady. Actual throughput is further constrained by the reader, processor, transactions, network, database, queues, thread scheduling, contention, and rollbacks. If chunk sizes vary, use actual written item counts and measured durations.

When `T_w` is the primary constraint, raising `N` from 4 to 8 will not lift the `1 / T_w` ceiling. Sometimes throughput even drops as thread lock contention, context switching, memory overhead, and connection pressure increase.

### Illustrative Measurement Example

| Workers | Measured items/s | Writer lock wait time (relative) | Observation |
| ---: | ---: | --- | --- |
| 1 | 620 | Nearly none | Both CPU processing and writer stay busy |
| 2 | 1,090 | Low | Effective gain from overlapping work |
| 4 | 1,270 | Moderate | Approaching writer ceiling |
| 8 | 1,255 | High | Adding workers does not increase write rate |

The numbers above are **synthetic data meant for learning how to interpret results**, not an official Spring Batch benchmark. Before optimizing, test on production-equivalent data and infrastructure.

## 5. Java Example: Only Serialize the Writer When Truly Necessary

One clear way to express the locking mechanism is to build a decorator for `ItemWriter`. The example below uses Spring Batch 5.x's `ItemWriter.write(Chunk<? extends T>)` interface:

```java
import java.util.Objects;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

public final class SerializedItemWriter<T> implements ItemWriter<T> {

    private final ItemWriter<T> delegate;
    private final Object writeLock = new Object();

    public SerializedItemWriter(ItemWriter<T> delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    @Override
    public void write(Chunk<? extends T> chunk) throws Exception {
        synchronized (writeLock) {
            delegate.write(chunk);
        }
    }
}
```

All workers must share **the exact same `SerializedItemWriter` instance** so they contend on the same lock. Creating a separate wrapper and lock **per worker** does not serialize access to a shared resource.

This decorator protects **only `write()`**. If the delegate also implements `ItemStream` with `open()`, `update()`, and `close()`, you must provide proper lifecycle and checkpoint management—for instance, a decorator implementing `ItemStreamWriter` and registering streams properly with the step. Never assume locking `write()` protects all writer state.

### Wiring the Decorator into a Multi-Threaded Step

The configuration snippet below shows usage. The beans `sourceReader` and `businessProcessor` are assumed to be configured elsewhere; **the reader must be verified thread-safe or properly protected**, and the processor must not share unsynchronized mutable state:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class ImportStepConfiguration {

    record InputRow(long id, BigDecimal amount) {}
    record OutputRow(long id, BigDecimal adjustedAmount) {}

    @Bean
    JdbcBatchItemWriter<OutputRow> jdbcOutputWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<OutputRow>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO processed_record (source_id, adjusted_amount)
                VALUES (:id, :adjustedAmount)
                """)
            .itemSqlParameterSourceProvider(item ->
                new MapSqlParameterSource()
                    .addValue("id", item.id())
                    .addValue("adjustedAmount", item.adjustedAmount()))
            .build();
    }

    @Bean
    ItemWriter<OutputRow> exclusiveWriter(
            JdbcBatchItemWriter<OutputRow> jdbcOutputWriter) {
        // ONLY use this decorator if sequential writing is truly required.
        // JdbcBatchItemWriter is inherently concurrent-safe once configured.
        return new SerializedItemWriter<>(jdbcOutputWriter);
    }

    @Bean
    TaskExecutor chunkTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("chunk-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step importStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("sourceReader") ItemReader<InputRow> sourceReader,
            @Qualifier("businessProcessor")
                ItemProcessor<InputRow, OutputRow> businessProcessor,
            @Qualifier("exclusiveWriter") ItemWriter<OutputRow> writer,
            @Qualifier("chunkTaskExecutor") TaskExecutor taskExecutor) {

        return new StepBuilder("importStep", jobRepository)
            .<InputRow, OutputRow>chunk(200, transactionManager)
            .reader(sourceReader)
            .processor(businessProcessor)
            .writer(writer)
            .taskExecutor(taskExecutor)
            .build();
    }
}
```

In this example:

- The pool can execute up to four workers concurrently, depending on workload and scheduling; a queue capacity of 8 **does not mean** eight threads.
- All chunks use a single `exclusiveWriter` singleton, so `write()` calls to the delegate are serialized by the lock.
- `JdbcBatchItemWriter` here serves solely as **an illustrative target for the decorator**: with this writer, you can normally remove the decorator to allow concurrent writes after verifying database load capacity. Wrapping it with a lock is a choice that can **slow down** the step.
- You need a unique key on `processed_record.source_id` and a business-safe replay strategy. A plain `INSERT` does not guarantee safe restarts if a transaction or side effect is replayed.
- Exposing the writer as `ItemWriter` prevents Spring Batch from automatically managing the lifecycle of an `ItemStream` delegate hidden inside the adapter. When integrating stateful writers, handle this separately.

Another alternative, if the workload requires business-ordered sequential output, is to design **a component that collects results in a deterministic order** after parallel processing stages. That approach requires durable queues, backpressure, offset tracking, and recovery mechanisms; adding a Java lock alone is insufficient to guarantee commit order or replay order.

## 6. Why a Synchronized Writer Does Not Solve Everything

### 6.1. Thread Safety Is Different from Throughput

Adding a lock can eliminate race conditions inside a non-thread-safe writer. However, if exclusive writing dominates chunk cost, the lock forces other workers to wait. Protecting correctness may be **necessary**, but you must recognize the bottleneck it introduces.

### 6.2. A JVM Lock Is Different from a Database Transaction

`synchronized` only protects code executing across **the same Java monitor** within a single JVM. It does not span a cluster, does not replace database transactions, does not detect duplicate business writes, and does not preserve commit order.

Even if each worker invokes `delegate.write(chunk)` one at a time, worker transactions can still overlap. If you need multi-process coordination or business-level exactly-once processing, you need a data-driven solution and proper commit/idempotency mechanisms.

### 6.3. The Reader Must Also Be Safe

A step using `TaskExecutor` can have workers calling `read()` concurrently on a shared reader. If the reader holds a cursor or non-thread-safe state, protecting only the writer **is not enough**. You may need to synchronize the reader, use a reader designed for concurrent access, or move to partitioning with independent readers.

Synchronizing both the reader and the writer creates **two sequential segments**, drastically reducing the benefit of multithreading. Furthermore, guarding `read()` or `write()` calls does not automatically guarantee accurate checkpoints/restarts in every scenario.

### 6.4. Database Contention Still Exists Even When the Writer Is Safe

A writer can be thread-safe yet exhibit low throughput because:

- The connection pool lacks enough connections for the active workers.
- Transactions hold row/index locks too long, or multiple workers update the same hot key.
- Batch size is poorly tuned, causing excessive round-trips or flushes.
- Storage I/O, WAL/redo logs, replication, or database write limits are saturated.
- The job writes to an external service with rate limits or high tail latency.

Therefore, **long `write()` times** alone are not enough to conclude you need a writer lock: separate application lock wait time from JDBC/network/DB time and commit time.

## 7. Measuring the Bottleneck at the Writer

To evaluate the writer, measure on a representative dataset and track at least these metric groups:

| Group | Metrics | Question answered |
| --- | --- | --- |
| Throughput | Items/s, chunks/s, total job duration | Does adding workers make the job finish faster? |
| Writer | Lock acquisition wait time, time inside `write()`, actual chunk size | Is the bottleneck at the application lock or the write operation itself? |
| Transaction | Commit time, rollback count, deadlocks, lock waits | Does the destination become a bottleneck after `write()` returns? |
| Executor | Active threads, queued tasks, wait time | Are workers genuinely running in parallel or just building a backlog? |
| Connections | Connection pool active/idle/pending | Are workers waiting too long for connections? |
| CPU and memory | CPU, heap, GC pauses | Are too many workers or chunks retaining data? |
| Correctness | Distinct business keys, committed record counts, duplicates/skips/retries | Did speeding up alter business results? |

You should measure `lockWait` and `lockedWrite` separately. For example:

```java
long beforeLock = System.nanoTime();
synchronized (writeLock) {
    long afterLock = System.nanoTime();
    try {
        delegate.write(chunk);
    } finally {
        long afterWrite = System.nanoTime();
        long lockWaitNanos = afterLock - beforeLock;
        long writeNanos = afterWrite - afterLock;
        // Record both durations in the application's metrics/timer.
    }
}
```

This snippet **illustrates the instrumentation idea**, not a complete decorator: the two durations are only computed in local variables and need to be recorded in a thread-safe metrics tool for monitoring. `lockWaitNanos` may include OS thread scheduling time before entering the monitor. With `synchronized`, waiting to acquire the monitor does not throw `InterruptedException`.

Pay special attention: measuring `write()` does not include the full transaction/commit duration if the commit occurs outside the writer call. To confirm the database is the bottleneck, add metrics from the transaction manager, connection pool, and database engine.

### Small Experiments, Changing One Variable at a Time

1. Run a **single-worker** baseline keeping the same data profile, reader config, chunk size, and database settings.
2. Increase workers to **2, 4, and 8**, measuring job duration, items/s, waiting/locked write times, and errors.
3. Compare configurations **with and without a writer lock** when the writer is documented and tested as thread-safe; never remove locks from an unsafe writer.
4. Verify you obtain the exact same distinct destination record count and follow the same retry/skip policy.
5. Stop increasing concurrency when throughput barely grows while lock wait, row lock, or connection wait times climb.

Comparisons require multiple runs and equivalent data to minimize effects from caching, warm-up, record skew, and background database load.

## 8. Choosing the Right Approach by Bottleneck Type

| Scenario | Suitable design direction |
| --- | --- |
| `process()` is CPU-heavy, writer is thread-safe, and database has headroom | Multi-threaded step, matching worker count to CPU |
| Writer has a single non-thread-safe resource, small-to-medium dataset | Synchronize writer and measure limits; simple, but has a throughput ceiling |
| Writer writes to one shared file and you want to scale I/O | Partition into separate output files, then merge cleanly |
| Source can be split by ID range, date, tenant, or shard | Partitioning: dedicated reader/writer and `StepExecution` per partition |
| Multiple independent processing paths with independent outputs | Parallel steps, avoiding contention on a shared writer |
| Need multiple machines/workers and the destination can scale | Remote partitioning or remote chunking as appropriate, managing delivery/ack/retry |
| Destination has a strictly sequential single point | Optimize batching, protocol, and queue/backpressure; more workers won't break this limit |

**Partitioning does not automatically eliminate all write bottlenecks.** If 16 partitions still update the same summary row or write into a hot-locked database partition, all workers can still stall at the target resource. Only scale up parallelism after verifying both the data and destination can distribute the load.

### Choosing the Right Chunk Size

Chunks that are too small often cause excessive `write()` calls, commits, and round-trips; larger chunks can improve batch write efficiency. However, overly large chunks also increase resource hold time, memory usage, amount of work lost on rollback, and interval between checkpoints. Measure several chunk sizes, such as 100, 200, and 500, on representative data. There is no single optimal number for every database or workload.

### Backpressure and Bounding Workers

When the writer is slower than the processor, adding workers only increases the number of chunks "ready to write" and raises memory/queue pressure. Bound workers, queues, and connections to the destination's actual capacity; if using an asynchronous architecture, apply backpressure so the source does not push data faster than it can be consumed.

## 9. Retry, Restart, and Data Ordering

### 9.1. Retry Does Not Mean the Writer Runs Only Once

When the writer throws an exception, the transaction can roll back and Spring Batch may retry according to the step's fault-tolerance policy. A chunk or items within a chunk may be reprocessed. Therefore:

- Database writes should use business keys and consistent transactions.
- Sending HTTP requests, messages, or calling external services requires idempotency keys or deduplication mechanisms.
- Never rely on an in-memory counter inside the writer as the sole source of truth for "successfully written."
- Non-transactional side effects may persist even if the database transaction rolls back.

### 9.2. Do Not Infer Write Order from Read Order

In a multi-threaded step, chunk A may be read first but take longer to process than chunk B. Even when `write()` is synchronized, chunk B can acquire the lock before A. Once transaction commits are added, commit order further depends on database behavior.

If business logic requires global ordering, define the order via sequence/source records, design a step to collect/sort/write in order, and evaluate how much throughput that requirement limits. **`synchronized` is not a tool for guaranteeing business ordering**.

### 9.3. Restart Requires Consistent Checkpoints

A locked writer only forces individual `write()` calls through a critical section; it does not synchronize the full state of readers, writers, checkpoints, and commits across multiple chunks. For writers implementing `ItemStream`, ensure the `open/update/close` lifecycle is properly managed. With multiple in-flight chunks, checkpointing and restarting can get complex, especially when processing/commit order is non-deterministic.

When you need to resume work cleanly by data region, partitioning with per-partition `ExecutionContext`/`StepExecution` is usually easier to observe and recover. Whichever model you choose, **inject intentional failures**, restart the same `JobInstance`, and reconcile the output business key set against the input.

## 10. Practice Exercise and Self-Check

**Scenario:** A job must process 2 million invoices. The processor evaluates many pricing rules; the writer currently writes to a single CSV file using a shared buffer. The team tried increasing workers from 2 to 8, yet job duration dropped very little.

Tasks:

1. Measure `read/process/write/commit` durations; add metrics for writer lock wait time, CPU, and queue depth.
2. Determine whether the CSV writer is safe under concurrent calls; apply synchronization if sharing a single writer is mandatory.
3. Compare throughput with 1, 2, 4, and 8 workers and confirm no duplicate or missing invoice IDs.
4. Design a plan to split data into four partitions outputting four separate files, then merge them deterministically; explain how to verify checkpoints and restarts.
5. Inject a failure mid-write, restart, and verify there are no duplicate writes or corrupted/incomplete files.

**Self-check questions:**

- When adding a `TaskExecutor`, are `ItemWriter.write()` calls serialized by default?
- If a writer must hold a lock for 150 ms/chunk and each chunk has 200 items, roughly what is the maximum ideal throughput in items/s from the writer alone?
- Why does locking around `write()` not guarantee commit order?
- Why can a thread-safe `JdbcBatchItemWriter` still write slowly when workers increase?
- When should you keep a sequential writer, and when should you switch to partitioning?

**Takeaway:** A sequential writer is a segment of work that cannot be accelerated simply by adding threads. Synchronization may be necessary to protect a non-thread-safe writer, but it imposes a throughput ceiling and does not automatically solve commits, ordering, or retry/restart. Measure both lock wait time and destination capacity, then choose concurrency and architecture matched to real resources.
