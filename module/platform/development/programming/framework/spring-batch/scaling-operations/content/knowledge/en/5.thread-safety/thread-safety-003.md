# Unsafe Readers Under Multiple Threads

> **Chapter:** Thread Safety
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing. This lesson focuses on protecting the read path, measuring bottlenecks, and preserving correctness across retries and restarts.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why an `ItemReader` that works properly in a sequential step can duplicate, skip items, or corrupt state when multiple threads call `read()` concurrently.
2. Distinguish between **reader thread safety**, **checkpoint/restart correctness**, and **end-to-end pipeline safety**.
3. Choose among keeping reading sequential, locking `read()` with `SynchronizedItemStreamReader`, creating independent readers per partition, or redesigning the processing architecture.
4. Design data verification tests and throughput measurements before increasing thread counts in production.

## 1. When Does the Problem Appear?

A chunk-oriented step typically executes the cycle **read → process → write → commit**. In a sequential configuration, only one thread calls `reader.read()` to fetch each item. When a `TaskExecutor` is attached to the same step, multiple chunks can run concurrently and multiple threads can call **the same reader instance**.

~~~mermaid
flowchart TD
    R["Single shared ItemReader<br/>cursor / file position / buffer"]
    T1["Thread A<br/>read → process → write"]
    T2["Thread B<br/>read → process → write"]
    T3["Thread C<br/>read → process → write"]
    R --> T1
    R --> T2
    R --> T3
    T1 --> DB[("Target store")]
    T2 --> DB
    T3 --> DB
~~~

The arrows from the reader to the three threads depict **state sharing**, not each thread owning a separate reader copy. Several pieces of state can mutate during `read()`: current line number, JDBC cursor, page index, iterator, internal buffer, end-of-data flag, and state stored in `ExecutionContext`.

**Thread-safe** means concurrent calls do not break the reader's invariants. This must be confirmed from the documentation or the specific synchronization mechanism of the implementation; the `ItemReader<T>` interface itself provides no such guarantee. Adding `@StepScope` also **does not** create a separate reader per thread within the same `StepExecution`: that scope is bound to the step, not the thread.

### Small Race Condition Example

~~~java
// Bug illustration; do not use in production.
final class UnsafeSequenceReader implements ItemReader<Long> {
    private long nextId = 1;
    private final long maxId = 1_000;

    @Override
    public Long read() {
        if (nextId > maxId) {
            return null;
        }
        return nextId++; // Read and increment is multi-step, not atomic.
    }
}
~~~

If two threads both observe `nextId == 42` before either writes the new value, both can return `42`; another value may be skipped. Unsynchronized reads and writes also suffer from cross-thread visibility issues. Changing `nextId` to `AtomicLong` only fixes part of this example; in a reader with **multiple interdependent state variables** (cursor, buffer, checkpoint state), a single atomic variable does not protect the full read operation.

| Symptom | Common cause | Consequence |
| --- | --- | --- |
| Same item returned twice | Two `read()` calls observe/modify the position concurrently | Duplicate writes; wrong counts; unique key violations |
| Skipped items | Read position incremented or updated inconsistently | Silent data loss |
| Random exceptions | Cursor, stream, or iterator used concurrently | Intermittent job failures |
| Written output differs from input order | Chunks run and commit concurrently | Unsuitable if business logic requires ordering |
| Restart mismatches committed data | Checkpoint reflects shared read position while chunks finish out of order | Re-reading or skipping items after a failure |

Cursor/stream-based readers such as `FlatFileItemReader` and `JdbcCursorItemReader` hold internal state and should not be assumed safe for sharing across multiple threads. Paging readers or custom readers also need to be checked against **the exact implementation and Spring Batch version in use**; the word "paging" does not automatically mean thread-safe.

## 2. Why Locking the Reader Alone Is Sometimes Not Enough

To evaluate whether a parallelized step is correct, examine three separate layers:

- **Reading:** Can two concurrent `read()` calls corrupt the read position, return duplicates, or drop items?
- **Processing/writing:** Can `ItemProcessor`, `ItemWriter`, caches, collections, and shared connections withstand concurrent calls? Must the output preserve order?
- **Transactions and restarts:** After a chunk rolls back or a process stops abruptly, which items can be reprocessed on the next run? Does writing prevent duplicates and preserve consistency?

For example, locking `read()` ensures thread A reads item 101 before thread B reads item 102, yet thread B can **commit 102 before A commits 101**. If A fails and the reader checkpoint has already moved past it, looking solely at the read position cannot safely tell whether 101 was successfully written. Synchronizing read calls does not automatically establish commit order or end-to-end exactly-once guarantees.

In Spring Batch, `ItemStream` provides `open`, `update`, and `close` hooks, while `ExecutionContext` stores state for restarts. With a shared reader, both reader lifecycle and checkpoint updates must be scrutinized. Specifically, **do not enable state saving and assume a shared cursor's checkpoint accurately represents chunks committing out of order**.

## 3. Options and Limitations

| Option | How it works | When to choose | Main limitation |
| --- | --- | --- | --- |
| **Keep step sequential** | One thread reads, processes, and writes | Reading is hard to split, workload does not yet require parallelism | Throughput is bounded by a single thread |
| **Lock read calls** | `SynchronizedItemStreamReader` serializes `read()` on a delegate | Reader is hard to replace, processing/writing takes much longer than reading | Reading remains a bottleneck; restarts require dedicated design |
| **Separate reader per partition** | Split input into **non-overlapping** parts; each `StepExecution` opens its own reader | Independent files, clear ID ranges, tenants, or key ranges | Requires a partitioner, stable data boundaries, and load distribution control |
| **Distributed processing** | Remote partitioning or remote chunking depending on the problem | One machine is CPU/I/O saturated or multiple workers are needed | Higher complexity for messaging, failures, retries, ordering, and idempotency |

No single option is optimal for every workload. If most time is spent in a sequential read query, adding threads behind a locked reader rarely increases throughput much. If time is spent in CPU transformation or independent I/O writes, running multiple chunks in parallel can still help even when reads are serialized.

## 4. Protecting a Reader with `SynchronizedItemStreamReader`

Spring Batch provides `SynchronizedItemStreamReader` to synchronize `read()` calls to an underlying `ItemStreamReader`. It is useful when multiple threads are needed in the same step but the underlying reader is not thread-safe.

The example below illustrates a **Spring Batch 5.x** configuration style. The input file contains one text record per line; `processor` and `writer` are separate beans **already verified as thread-safe**. File paths and transaction settings must be adapted to the actual application.

~~~java
@Configuration
class OrdersImportStepConfig {

    @Bean
    FlatFileItemReader<String> ordersFileReader(
            @Value("file:/data/input/orders.txt") Resource resource) {
        return new FlatFileItemReaderBuilder<String>()
                .name("ordersFileReader")
                .resource(resource)
                .lineMapper((line, lineNumber) -> line)
                // Do not share a read-position checkpoint across parallel chunks.
                .saveState(false)
                .build();
    }

    @Bean
    SynchronizedItemStreamReader<String> ordersSynchronizedReader(
            FlatFileItemReader<String> ordersFileReader) {
        return new SynchronizedItemStreamReaderBuilder<String>()
                .delegate(ordersFileReader)
                .build();
    }

    @Bean
    ThreadPoolTaskExecutor ordersStepExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("orders-step-");
        return executor;
    }

    @Bean
    Step importOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            SynchronizedItemStreamReader<String> ordersSynchronizedReader,
            ItemProcessor<String, String> processor,
            ItemWriter<String> writer,
            ThreadPoolTaskExecutor ordersStepExecutor) {

        return new StepBuilder("importOrdersStep", jobRepository)
                .<String, String>chunk(100, transactionManager)
                .reader(ordersSynchronizedReader)
                .processor(processor)
                .writer(writer)
                .taskExecutor(ordersStepExecutor)
                .build();
    }
}
~~~

In this example, `SynchronizedItemStreamReaderBuilder` creates a decorator solely to serialize **read** operations. Having up to 4 threads in `ThreadPoolTaskExecutor` does not mean 4 threads read the file concurrently. Threads can process and write different chunks at the same time, depending on executor state and writer capabilities.

**Important restart warning:** `saveState(false)` prevents the reader from saving its read-position checkpoint in `ExecutionContext`. This is a deliberate choice for the shared-reader example, **trading away the ability to rely on the reader checkpoint to resume from the exact last line on restart**. Re-running may read from the beginning; therefore, outputs must be idempotent, have business-key deduplication, or have a cleanup/recovery plan. The `SynchronizedItemStreamReader` documentation also notes that restartability may be unsuitable if reprocessing an item causes issues.

What the decorator does **not** solve:

- Does not automatically synchronize `ItemProcessor`, `ItemWriter`, shared caches, or shared file writing logic.
- Does not guarantee output order matches input line order.
- Does not speed up reading because `read()` calls still pass through a single lock.
- Does not turn checkpoints/transactions across multiple parallel chunks into a single global transaction.
- Does not replace retries, connection limits, error monitoring, or restart strategies.

If you simply need safety with your current writing flow without an immediate throughput requirement, **keeping the step sequential** may be the most accurate and lowest-risk option.

## 5. A Better Approach for Parallel Reading: Partitioning

When the data source can be split into independent subsets, partitioning is usually cleaner than sharing a single cursor. A **manager step** creates `ExecutionContext` entries for the partitions. Each **worker step** gets its own `StepExecution`, its own reader, and its own checkpoint state.

~~~mermaid
flowchart TB
    P["Manager step / Partitioner"]
    P --> A["Partition A<br/>file-01.csv<br/>Reader A"]
    P --> B["Partition B<br/>file-02.csv<br/>Reader B"]
    P --> C["Partition C<br/>file-03.csv<br/>Reader C"]
    A --> O[("Target store")]
    B --> O
    C --> O
~~~

Suppose the partitioner assigns each file path to the `fileName` key in `stepExecutionContext`. The worker reader can be built from the partition context as follows:

~~~java
@Bean
@StepScope
FlatFileItemReader<String> partitionFileReader(
        @Value("#{stepExecutionContext['fileName']}") Resource file) {

    return new FlatFileItemReaderBuilder<String>()
            .name("partitionFileReader")
            .resource(file)
            .lineMapper((line, lineNumber) -> line)
            // Each partition has its own ExecutionContext for checkpointing.
            .saveState(true)
            .build();
}
~~~

**This example is for use in a worker step with a partitioner**, not a way to make a reader safe when multiple threads share one `StepExecution`. Each partition must receive a distinct input slice and execute once at a time; the number of partitions can exceed the number of threads. For database inputs, a partitioner can split by ID ranges or shard keys, and each partition's reader filters with its own predicate such as `WHERE id >= :minId AND id < :maxId`.

For partitioning to be truly correct:

1. **Non-overlapping:** Ranges or files must not overlap, must not omit data regions, and partition IDs must remain stable across restarts.
2. **Consistent source:** If source data changes while running, consider watermarks, snapshots, or fixed selection rules; range splits alone do not protect against new/updated records.
3. **Independent checkpoints:** Each partition persists its position in its own `StepExecution`; configure reader/state names and worker concurrency limits appropriately.
4. **Safe writes:** If multiple partitions write to the same table, proper unique keys, transactions, and upserts/idempotency are required; avoid row/table locks causing contention.
5. **Intentional retry/restart:** Failures in a partition should retry using that partition's state. Writes to external systems outside transactions still require duplicate-prevention mechanisms.

Compared to locking a shared reader, partitioning can parallelize **the read phase itself**, while establishing clearer boundaries for observability and restarts. The trade-off is higher design cost for the partitioner and load balancing.

## 6. Retry, Restart, and the Risk of Duplicate Processing

"No exceptions when adding threads" is not enough to conclude a job is correct. Distinguish these cases:

| Situation | What to understand | Mitigation |
| --- | --- | --- |
| A chunk rolls back | Some read but uncommitted items may be retried | Processor tolerates re-invocation; writer is transaction-compatible |
| Job stops mid-run | Reader checkpoint and committed chunks can diverge in a multi-threaded step | Prefer partitioning + isolated checkpoints; for shared readers use replay/idempotency policies |
| Calling external APIs or emitting events | Side effects may have occurred even if the DB transaction rolled back | Idempotency keys, outbox, or confirmation/dedup mechanisms |
| Job restarts after `saveState(false)` | Reader may pass over already-processed data | Upsert, unique constraints, staging tables, or deduplication logic |
| Input changes between runs | Item set on restart differs from the previous run | Freeze dataset by batch ID, snapshot, or watermark |

For example, if the business key is `order_id`, the destination can enforce a unique constraint on `(batch_id, order_id)` and perform upserts or idempotent writes as required. A unique constraint only *detects/blocks* duplicates; you must define when a duplicate counts as success versus a data error. Never promise "exactly once" solely from `synchronized`, `retry()`, or checkpoints.

## 7. Testing and Measuring Before Deployment

### 7.1. Verifying Correctness

Use a fixed input dataset with **unique IDs**, such as 100,000 records; record the expected count and checksum. Run a single-threaded baseline, then repeat with 2, 4, and 8 threads under identical conditions and check:

- **Completeness:** Valid source IDs match expected target IDs after subtracting intentionally filtered/skipped items.
- **No duplicates:** Group/count by business key; compare total records against distinct IDs.
- **No content corruption:** Compare checksums or aggregates of critical fields, not just `readCount`/`writeCount`.
- **Correctness on failure:** Deliberately inject exceptions in process/write, source timeouts, and chunk rollbacks, then restart; verify no lost items and no duplicated side effects.
- **Stability across multiple runs:** Race conditions may appear only under specific loads and thread schedules. Repeat enough iterations with varied data and failure timing.

Spring Batch metrics such as `readCount`, `writeCount`, `filterCount`, `readSkipCount`, `processSkipCount`, `writeSkipCount`, `commitCount`, and `rollbackCount` aid diagnostics, but **do not replace** input–output reconciliation. `readCount` and `writeCount` can legitimately differ when filters or skips occur.

### 7.2. Finding Bottlenecks Instead of Guessing Thread Counts

Observe total job time, items/sec, p95 read/write time, CPU, DB wait time, connection pool utilization, disk/network I/O, executor queue depth, lock contention, and GC. Increase concurrency in small increments.

| Measurement result | Likely cause | Adjustment direction |
| --- | --- | --- |
| Throughput nearly flat, threads waiting around `read()` | Locked reader is the bottleneck | Consider partitioning or optimizing the read source |
| CPU saturated and throughput grows slowly | CPU-heavy processor | Cap threads based on core count and GC cost |
| Connection pool exhausted, queries wait long | Concurrent writers/readers exceed DB capacity | Tune pool, batch size, indexes, and controlled concurrency |
| Rollbacks/lock timeouts increase | Chunks contend on write targets | Reduce overlapping data ranges, order keys, partition target |
| Memory rises sharply | Too many large chunks, large queues, or processor retaining data | Reduce chunk size, queue capacity, and in-memory data |

A simple experiment is holding dataset, database, chunk size, and infrastructure fixed, changing only thread count `1 → 2 → 4 → 8`, and recording throughput and errors. Changing multiple parameters at once makes it very hard to tell which factor caused an improvement or regression.

## 8. Decision Workflow for a Real System

**Problem:** Import millions of orders from files, enrich them with CPU-intensive work, and write to a database. Operations wants to shorten the nightly runtime while remaining restartable after failures.

1. **Measure a sequential baseline.** Separate read, process, and write times; verify output data and restartability. If reading takes a small fraction while CPU processing dominates, locking `read()` can be a reasonable short-term experiment.
2. **Audit each component's implementation.** The file reader shares a cursor; the processor must avoid mutable shared state; the writer must support concurrent writes and transactions. `@StepScope` in a multi-threaded step does not grant a separate reader per thread.
3. **Test reader synchronization in a staging/test environment.** Wrap with `SynchronizedItemStreamReader`, configure a bounded thread pool, and document the replay policy when the reader does not save state. Verify correctness and performance.
4. **If parallel reading or precise restartability is needed, split by file/ID range.** Each partition creates its own reader and checkpoint; enforce unique keys on output and test restarting individual partitions.
5. **Operate by measurements.** Monitor per-partition progress, DB wait times, rollback counts, and data completeness; cap concurrency according to real resources rather than maximum creatable threads.

**Self-check question:** A `FlatFileItemReader` annotated with `@StepScope` is used in a step attached to an 8-thread `TaskExecutor`. Output writes occasionally contain duplicates; after restart, some lines are missing. Why did `@StepScope` not solve the problem? If you must process accurately and remain restartable from the read position, would you prefer a locked reader or file-based partitioning, and what conditions must be guaranteed?

**Guidance answer:** All eight threads in the **same** `StepExecution` still share the step-scoped reader. A locked reader can prevent races inside `read()` but does not automatically resolve commit/checkpoint ordering. When files can be split, partitioning with separate per-file readers and `ExecutionContext`s is usually better, provided inputs do not overlap and writes are idempotent.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, and partitioning models.
- [Spring Batch API — SynchronizedItemStreamReader](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/item/support/SynchronizedItemStreamReader.html): synchronization scope and restartability caveats.
- [Spring Batch Reference — ItemReader and ItemWriter](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-reader-writer-implementations.html): reader implementations, state configuration, and read behavior.

> **Takeaway:** "Reading concurrently" and "recovering accurately after failure" are two distinct problems. When scaling Spring Batch, measure bottlenecks, protect shared state, isolate checkpoints per partition when possible, and reconcile data even after retries and restarts.
