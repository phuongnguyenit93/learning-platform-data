# The Idea Behind Local Chunking in Spring Batch

## 1. Problem and Objectives

A job that imports millions of records typically cannot hold the entire dataset in memory before writing the results. Spring Batch solves this problem with **chunk-oriented processing**: reading a moderate batch of records, processing them, writing them, and then committing the transaction. As the workload grows, you can run multiple chunks concurrently across threads within the **same application** to take advantage of CPU capacity and I/O wait time.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, local chunking is the starting point for understanding how to scale Spring Batch according to actual resources: evaluating bottlenecks before increasing thread counts, keeping readers/processors/writers safe under concurrent execution, and designing retry/restart logic so that it does not produce corrupted data.

After this lesson, you will be able to:

- Explain the scope of a chunk, transaction boundaries, and the difference between sequential chunks and chunks running concurrently within the same JVM.
- Describe what changes when adding a `TaskExecutor` to a chunk-oriented step.
- Identify the risks of sharing `ItemReader`, `ItemProcessor`, `ItemWriter`, and checkpoint state across threads.
- Choose when local chunking is appropriate and when to switch to parallel steps, partitioning, or remote chunking.
- Design a small benchmark to evaluate throughput, errors, retries, and restarts before going into production.

## 2. What Is Local Chunking, Really?

A **chunk** is a group of items read and processed by a step before writing and committing. For example, `chunk(200, transactionManager)` means the step aims to process up to 200 read items in a single chunk (except for the final chunk, filtered items, or termination/exception conditions). It does **not** mean that exactly 200 rows are always written: a processor can return `null` to filter an item out, or a writer can receive a different number of outputs than inputs in an appropriate processing model.

**Local** indicates where the work happens: in the same process/JVM as the Spring Batch job. This is an architectural description, **not** an official step class named `LocalChunkingStep`.

Two levels should be distinguished:

| Execution level | Meaning | Concurrent chunks |
| --- | --- | --- |
| Standard chunk-oriented step | Reader → processor → writer, one chunk after another on a single processing thread | Typically 1 |
| Local multi-threaded chunk-oriented step | The same step uses a `TaskExecutor` to execute multiple chunks across worker threads in a single JVM | Can be more than 1 |

Therefore, when a team says "enable local chunking to scale," you need to ask whether they mean **chunking to bound memory** or a **multi-threaded step to increase concurrency**. Plain chunking is already Spring Batch's standard processing model; adding threads is a decision that alters execution semantics and data safety requirements.

### What Path Does a Chunk Take?

In a straightforward processing flow:

1. Spring Batch opens a transaction for the chunk.
2. The reader fetches items one by one; the processor transforms or filters each item.
3. The writer receives the group of processed items and writes them to the target.
4. If successful, the transaction commits and the step updates progress metadata accordingly; if an error causes a rollback, changes belonging to that transaction are not committed.
5. The step repeats until the reader signals there is no more data.

`JobRepository` stores job and step metadata; `ExecutionContext` can persist checkpoint state when the reader/writer implements and enables appropriate state persistence. **Chunk-based commits** reduce the amount of data that must be reprocessed on failure, but they do not automatically provide exactly-once semantics for every external system.

```mermaid
flowchart LR
    A["Read item"] --> B["Process item"]
    B --> C{"Chunk full or end of data?"}
    C -- "No" --> A
    C -- "Yes" --> D["Writer writes chunk items"]
    D --> E{"Transaction succeeded?"}
    E -- "Yes" --> F["Commit and continue to next chunk"]
    E -- "No" --> G["Rollback / handle error per configuration"]
```

**Example:** There are 10,000 orders and the chunk size is 200. Without filtering or read errors, the step typically goes through about 50 chunks. With 2,000,000 items, that is about 10,000 chunks. This is the number of batch read/write cycles, **not** the number of threads.

## 3. Scaling Locally by Running Multiple Chunks Concurrently

In a single-threaded model, one chunk waits for DB or I/O operations to finish before the next chunk proceeds. If the application still has spare CPU, RAM, and DB connections, using worker threads can utilize that wait time.

In Spring Batch, a common configuration is attaching a `TaskExecutor` to a chunk-oriented `Step`. Chunk work can then execute across multiple threads within the **same `StepExecution`**. Each chunk execution has its own transaction boundary; chunks may finish and commit in a different order from the order in which they started.

```mermaid
flowchart TB
    J["One Job / one chunk-oriented Step"] --> T["TaskExecutor in the same JVM"]
    T --> W1["Worker 1: read → process → write → commit"]
    T --> W2["Worker 2: read → process → write → commit"]
    T --> W3["Worker 3: read → process → write → commit"]
    W1 --> DB[("Target DB / file / API")]
    W2 --> DB
    W3 --> DB
```

The diagram above shows **chunk tasks running concurrently**, not that each worker owns a separate reader. In a standard multi-threaded step, workers may access **shared step components** simultaneously. This is the key risk.

Three common misconceptions:

- **Increasing thread count does not automatically partition the data domain.** If the reader uses a shared cursor and is not thread-safe, workers can read duplicates, miss records, or corrupt state.
- **There is no guarantee on write order.** A chunk that starts later may commit before a chunk that started earlier, especially when per-item processing cost varies.
- **It is not one giant transaction for the whole job.** Some committed chunks can remain persisted after another chunk fails and causes the step to fail.

If business rules require strict ordering, or if a later item's data depends on the output of an earlier item, this model is usually not the right choice.

## 4. Illustrative Configuration with Spring Batch 5.x

The following example assumes the application already has `Order`, `OrderView`, and reader/processor/writer beans **verified to be safe under concurrent calls**. It focuses on execution configuration and does not represent a complete copy-and-run job setup.

```java
@Configuration
public class LocalChunkConfiguration {

    @Bean("localChunkExecutor")
    public ThreadPoolTaskExecutor localChunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("local-chunk-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Step importOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<Order> orderReader,
            ItemProcessor<Order, OrderView> orderProcessor,
            ItemWriter<OrderView> orderWriter,
            @Qualifier("localChunkExecutor") TaskExecutor taskExecutor) {

        return new StepBuilder("importOrdersStep", jobRepository)
                .<Order, OrderView>chunk(200, transactionManager)
                .reader(orderReader)
                .processor(orderProcessor)
                .writer(orderWriter)
                .taskExecutor(taskExecutor)
                .build();
    }
}
```

The corresponding imports belong to `org.springframework.batch.core`, `org.springframework.batch.core.repository`, `org.springframework.batch.core.step.builder`, `org.springframework.batch.item`, `org.springframework.context.annotation`, `org.springframework.core.task`, `org.springframework.scheduling.concurrent`, and `org.springframework.transaction`. When configuring in Spring Boot, ensure that the `JobRepository` and transaction manager beans are configured appropriately for the application.

Parameter explanation:

| Component | Role | What to check |
| --- | --- | --- |
| `chunk(200, transactionManager)` | Chunk processing size and transaction manager used by the step | Rollback behavior with the actual source/target; commit overhead |
| `corePoolSize = maxPoolSize = 4` | Caps the executor's worker threads at 4 | CPU, I/O wait time, connection pool, and concurrent jobs |
| `queueCapacity = 8` | Task queue of the executor | Under overload, tasks may be rejected; monitor queue depth and operational policies |
| `taskExecutor(taskExecutor)` | Enables chunk executions to run via the executor | Shared components must be thread-safe |
| `@Qualifier` | Selects the right executor if the application has multiple `TaskExecutor` beans | Avoid accidentally using an executor meant for other tasks |

**Do not treat the four-thread configuration above as an optimal value.** It is a starting point for benchmarking. Pool size, queue capacity, and chunk size must be tuned based on DB capacity, CPU, memory, and data source speed. Simply adding an executor does not guarantee higher throughput.

Version note: APIs and concurrency throttling policies can change across Spring Batch releases. In newer versions, rely on executor configuration and throttling mechanisms suited to the version in use; do not use the legacy `throttleLimit` (deprecated in the Spring Batch 5.x line) as a default solution.

## 5. Thread Safety: What Determines the Correctness of Local Chunking

Speed only matters if output data remains correct. Every component must be evaluated by the **actual bean instance** shared across worker threads.

| Component | Typical risks | Mitigation approach |
| --- | --- | --- |
| `ItemReader` | Cursor, line index, buffer, or checkpoint state mutated concurrently | Choose a reader whose contract supports concurrency; synchronize reads where appropriate; consider partitioning so each partition owns its own reader |
| `ItemProcessor` | Shared `HashMap`, `SimpleDateFormat`, mutable counters, or unsynchronized caches | Prefer pure/stateless functions, immutable objects, and thread-safe libraries |
| `ItemWriter` | Mutable buffers, connection sessions, write ordering, or non-reentrant write operations | Use a thread-safe writer, synchronize where necessary, or isolate writers per partition |
| `ItemStream` / `ExecutionContext` | Workers cause save/restore state to drift from committed progress | Test `open/update/close` and restart behavior using deliberate failure tests |
| Target system | Deadlocks, duplicate keys, rate limits, or repeated side effects | Unique keys, controlled UPSERT, retry with backoff, connection and concurrency limits |

**A reader annotated with `@StepScope` does not automatically become a new reader per worker thread.** The scope relates to the step context; sharing the same instance across chunks must still be verified separately.

Spring Batch provides `SynchronizedItemStreamReader` to serialize `read()` calls to a delegate `ItemStreamReader`. It is helpful when the delegate is not thread-safe, but it has three limitations:

1. It only synchronizes access during reading; it does not make the processor, writer, or any state outside the reader safe.
2. A serialized reader can still become the primary bottleneck, making additional workers ineffective.
3. Once an item has been read and is processed on another thread, a mid-flight failure can make checkpoint/restart reasoning difficult; the wrapper does not guarantee safe restarts in all scenarios.

If you need independent readers and clear checkpoints per ID range or file, **partitioning** is usually easier to reason about than a multi-threaded step with a shared reader.

### Data Correctness Even When Completion Order Changes

Suppose chunks contain independent orders:

- Worker A starts first but blocks on a DB lock.
- Worker B starts later and commits first.
- Worker A eventually commits or rolls back.

A good design does not attach business meaning to commit order. Each record should have a clear **business key** (e.g., `order_id` + `report_date`), and write operations must behave deterministically when a record is retried. If strict ordering is mandatory, you may need an output aggregation/sorting step or a sequential processing model.

## 6. Transactions, Retries, and Restarts with Multiple Workers

Consider three chunks A, B, and C executing at the same time:

| Time | Chunk A | Chunk B | Chunk C |
| --- | --- | --- | --- |
| t1 | Processing | Processing | Processing |
| t2 | Committed | DB error, rolled back | Processing |
| t3 | Completed | Step may fail after retry policy | Commit may have occurred |

At the moment the job fails, **some data has already been committed**. When restarting the same `JobInstance` via Spring Batch's restart mechanism, the job must handle both previously written data and items that may need to be re-read. You cannot assume the system will execute each item exactly once simply because a chunk size was configured.

Practical principles:

- **Idempotent writes:** If the same order is processed again, the final result remains correct. Use unique constraints and an insert-if-absent/UPSERT strategy based on the business key where appropriate; do not rely solely on a "check if exists" followed by insert due to race conditions.
- **Selective retries:** Retry transient errors such as connection issues or deadlocks with a sensible policy and limit. Malformed data or business-rule violations typically belong in a skip/quarantine flow or should stop the job.
- **Traceable skips:** If skipping failed items is acceptable, log the record key, cause, and count for reconciliation; "job COMPLETED" does not mean every item succeeded.
- **Verified checkpoint/restart:** Verify reader `saveState`, deterministic data ordering, `ExecutionContext` state, and recovery under the actual multi-threaded configuration.
- **Side effects outside the transaction:** API calls, sending emails, exporting files, or publishing messages may not roll back with the DB. Use an idempotency key or the outbox pattern when duplicate execution must be avoided.

A writer may be idempotent, yet a shared reader can still drop items. Conversely, a safe reader cannot prevent duplicate writes if the writer does not handle retries. Both layers must be right.

**Deliberate restart test:** Force one chunk to fail on write after several other chunks have committed, verify DB state, restart the job, and compare the set of output business keys against the expected input set. Also verify there are no missing records, no duplicates, and no unintended side effects. Repeat across different concurrency levels.

## 7. Choosing Chunk Size and Thread Count

There is no universal configuration for all workloads. Two parameter groups solve different problems:

- **Chunk size** determines how much work fits in one transaction: larger chunks typically reduce commit count, at the cost of larger rollbacks, higher memory footprint, and longer lock hold times.
- **Worker count** determines concurrency: increasing it can utilize waiting I/O, but also increases resource contention and pressure on the DB.

A rough estimate of items being processed concurrently:

```text
in_flight_items ≈ worker_count × chunk_size
memory_for_items ≈ in_flight_items × average_item_footprint
```

For example, with 4 workers, 200 items per chunk, and an average of 5 KiB per item during processing: the "in-flight" items take roughly `4 × 200 × 5 KiB ≈ 3.9 MiB`. This only estimates payload size; the JVM also incurs object overhead, reader/writer buffers, page/fetch buffers, queues, caches, GC, and library overhead.

**The connection pool is a real-world limit.** If each worker holds a DB connection while writing, four workers plus read queries, job metadata updates, and other application load may require more than four connections. Do not scale the executor pool beyond what the DB connection pool can handle and conclude that Spring Batch is slow.

### Bottlenecks to Measure Before Scaling

| Symptom | Metrics to watch | Diagnostic hints |
| --- | --- | --- |
| CPU near saturation | High CPU utilization, high per-item processing time | Optimize the processor; more threads may only add context switching |
| DB/I/O wait | Query latency, connection-pool wait, disk I/O | Check indexes, batch writes, locks, pool size, and reduce DB round-trips |
| Slow reader | High `read()` time, workers waiting for input | Evaluate the source, fetch/page size; consider partitioning if the reader is a sequential bottleneck |
| High memory/GC | Heap usage, allocation rate, GC pauses | Reduce chunk size, cap workers and queue size |
| Target write contention | Deadlocks, lock waits, rising rollbacks/retries | Partition data by key, enforce consistent access order, lower concurrency |
| External rate limits | HTTP 429, timeouts, growing queues | Apply backoff, rate limiting, and fewer workers |

A basic metric is `throughput = successfully processed items / execution time` (items/second). Compare using the same dataset and load conditions while also checking **data correctness**. High read speed with dropped writes or excessive retries is not an improvement.

Track at least job/step duration, read/write/filter/skip counts, commit/rollback counts, retries and exception types, CPU, heap/GC, active threads, executor queue, connection pool, query latency, and throughput over time intervals. `commitCount` is the number of step commits, not the number of completed items.

## 8. Comparing with Other Spring Batch Scaling Approaches

| Model | Unit of parallelism | Characteristics | Consider when |
| --- | --- | --- | --- |
| Sequential chunking | Chunks one after another within a step | Easy to understand, simpler checkpoints, easy to control ordering | Moderate data size or strict ordering required |
| **Multi-threaded step (local chunks)** | Multiple chunks of the same step in the same JVM | Compact setup; shared state/components require strict thread safety | Independent items, parallelizable work, spare capacity on one JVM |
| Parallel steps | Multiple independent steps in the same job, optionally in the same JVM | Each step has its own responsibility; flow controls orchestration | Independent business branches: e.g., loading customers and loading products |
| Local partitioning | Multiple `StepExecution`s/partitions in the same JVM | Each partition has its own data slice, context, and reader | Dataset can be split by ID/range/file and needs isolated state and restarts |
| Remote partitioning | Manager assigns partitions to workers in other processes | Scales out across multiple instances/nodes | One JVM lacks resources or clear data distribution is needed |
| Remote chunking | Manager reads and sends chunks over middleware; workers process/write | Adds messaging, acknowledgment, and distributed ops overhead | Heavy processing/writing, many independent workers needed, higher complexity acceptable |

A crucial distinction: **remote chunking** sends *chunk payloads* over middleware, whereas **partitioning** assigns *a data partition* for workers to read and process themselves. A local multi-threaded step uses no message broker and does not automatically scale across multiple machines.

Scaling workers in a multi-threaded step is bounded by JVM CPU/RAM and reader shareability. If you need to run across multiple nodes or need clean checkpoints per partition, the design must change—not just the thread count.

## 9. Practical Scenario: Loading End-of-Day Order Reports

**Requirement:** The system must normalize around 2 million order records and write them to the `daily_order_summary` table keyed by `(report_date, order_id)`. Data comes from a DB, and order completion sequence has no business significance.

A step-by-step testing plan:

1. Run a baseline with chunk size 200 on a single thread. Measure item counts, duration, query latency, DB metrics, and key reconciliation results.
2. Confirm the processor is stateless and the writer handles duplicate business keys safely; assess whether the reader truly supports multi-threading and restarts.
3. Run sequentially with 2 and then 4 workers while keeping the same dataset and chunk size. Observe throughput alongside lock waits, connection waits, retries/rollbacks, and heap usage.
4. Test chunk sizes 100, 200, and 500 at promising concurrency levels to see whether commit savings outweigh lock-hold and memory costs.
5. Deliberately inject a transient DB failure, restart, and reconcile: every `(report_date, order_id)` pair must have exactly one expected result, with no missing or corrupted records.

If the reader uses a shared cursor that must be synchronized and accounts for most of the time, scaling from 4 to 8 threads may yield no benefit. In that case, consider **local partitioning by `order_id` range or by date** so each partition reads an independent region; avoid skewed ranges that cause one partition to run much longer than the rest.

For a job sending invoices to an external API, parallel processing also requires controlling **rate limits** and **idempotency keys**, since a successful API call cannot be rolled back if a DB transaction rolls back.

## 10. Pre-Production Verification Checklist

Treat data correctness on par with speed.

| Check category | Acceptance question |
| --- | --- |
| Input/Output | Do total read, filtered, skipped, and written counts reconcile? Do output keys match the expected set? |
| Thread safety | Has concurrency safety been verified for every shared reader, processor, writer, stream, and client? |
| Transactions | If a chunk fails, is the rollback scoped properly? Are already-committed chunks safe on retry? |
| Restart | Does restarting after a mid-job failure cause missing/duplicate records or unwanted side effects? |
| Performance | How much does throughput improve across worker/chunk sizes? Is there headroom in the connection pool, DB locks, CPU, and heap? |
| Operations | Are job/step logs, metrics, alerts, retry limits, and failed-data handling in place? |

**Suggested exercise:** Generate 100,000 items with unique keys, have the processor sleep randomly for 0–20 ms to simulate latency, and configure the writer with a unique constraint. Compare runs with 1 and 4 workers, observe commit order, then inject errors on a few items and verify restart behavior. For a non-thread-safe reader, test only in a test environment and use the findings to demonstrate the risk—never promote that configuration to production.

## 11. Key Takeaways

- **Chunking** splits work into small transactions; **multi-threaded local chunking** advances multiple chunks concurrently within a single JVM.
- `TaskExecutor` provides concurrency, but does not automatically split input or make shared components thread-safe.
- Commit order is not guaranteed; reader/checkpoint state, retries, and restarts must be tested under concurrent load.
- Adding workers only helps when the workload has spare resources and parallelizable work; measure bottlenecks before tuning.
- If readers need independent state, data splits cleanly into ranges, or work must be distributed across multiple machines, consider partitioning or remote chunking based on real requirements.

**Self-check question:** If a step has 4 workers and a chunk size of 200, why can items still be missed during reading even when the writer uses UPSERT? Because UPSERT handles idempotency at the *target*, whereas a shared non-thread-safe reader can supply incorrect or incomplete data right at the *source*. Therefore, writer idempotency cannot replace verifying reader concurrency safety.
