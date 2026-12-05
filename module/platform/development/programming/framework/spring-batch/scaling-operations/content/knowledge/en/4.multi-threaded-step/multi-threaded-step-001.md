# Adding a TaskExecutor to a Step

## 1. Problem Statement and Learning Outcomes

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we explore how to scale Spring Batch for large data workloads, accurately measure bottlenecks, ensure safety during parallel processing, preserve retry/restart capabilities, and operate jobs in line with real-world resources. This lesson belongs to the **Multi-threaded Step** chapter and focuses on a concrete action: **attaching a `TaskExecutor` to a Step**.

Suppose a job must fetch 100,000 orders, compute a risk score for each order, and then write the results to a database. Initially, the job runs reliably on a single thread, but it takes too long because of the scoring step. We want to utilize more CPU or let multiple independent I/O tasks run concurrently. `TaskExecutor` is a simple extension point, yet its execution mechanism changed significantly between **Spring Batch 5.x and 6.x**.

After this lesson, you will be able to:

1. Explain where `TaskExecutor` is attached to a `Step` and which part of the work actually runs in parallel.
2. Configure a `ThreadPoolTaskExecutor` with a chunk-oriented Step in Spring Batch 6.x and recognize the Spring Batch 5.x syntax.
3. Identify the thread-safety requirements for the reader, processor, and writer according to the **specific version**.
4. Estimate parallelism based on CPU, chunk size, thread pool, connection pool, and data source load.
5. Design retry, restart, idempotency, and data verification tests when running multi-threaded.

## 2. What Is a TaskExecutor? Why Can't You Just Increase the Thread Pool?

`TaskExecutor` is Spring's interface for executing tasks. `SyncTaskExecutor` runs immediately on the calling thread; `SimpleAsyncTaskExecutor` creates asynchronous tasks; `ThreadPoolTaskExecutor` manages a pool with configurable bounds. Merely declaring an executor bean does **not** make a Step run in parallel automatically: you must pass the executor to the Step builder via `.taskExecutor(...)`.

**Key version difference:** the method name `taskExecutor` is the same, but the portion of work executed in parallel is not:

| Aspect | Spring Batch 5.2 / legacy Step model | Spring Batch 6.x / new chunk-oriented model |
| --- | --- | --- |
| Typical builder | `.chunk(size, transactionManager)` | `.chunk(size).transactionManager(transactionManager)` |
| Unit executed on worker | **Entire chunk**: read → process → write | **ItemProcessor**: asynchronous item processing |
| ItemReader | Can be called from multiple workers; must be thread-safe if shared | Reads sequentially on the Step coordinator thread |
| ItemProcessor | Runs inside the chunk worker | Multiple `process` invocations can run concurrently on workers |
| ItemWriter | Can be called from multiple workers; must be thread-safe if shared | Writes sequentially on the Step coordinator thread |
| Transaction | Chunk has a transaction on the worker executing the chunk | Chunk transaction is on the main thread; **not automatically propagated** to processor workers |
| Concurrency control | Executor and legacy throttling mechanism; `throttleLimit` deprecated since 5.0 | Asynchronous executor for processor, requiring appropriate pool and queue management |
| Suitable speedup profile | Read/process/write work across independent chunks | `process` work accounts for a significant share of total time |

Starting from Spring Batch 6.0, `ChunkOrientedStepBuilder` and `ChunkOrientedStep` are the new direction. The `taskExecutor(TaskExecutor)` API of `AbstractTaskletStepBuilder` in the legacy tasklet model has been deprecated; the replacement for a chunk-oriented Step is `taskExecutor(AsyncTaskExecutor)`. Therefore, **do not directly apply a Spring Batch 5.x description to a 6.x application**.

### Visualizing the Execution Flow

```text
Spring Batch 5.2, multi-threaded chunk model:

                      +--> worker-1: read -> process -> write -> commit
Step coordinator -----+--> worker-2: read -> process -> write -> commit
                      +--> worker-3: read -> process -> write -> commit
                  (shared reader/writer require thread safety checks)

Spring Batch 6.x, chunk-oriented model:

main thread: read 10 items -------------------------------> write chunk -> commit
                |                  ^         ^         ^
                +--> worker-1: process(item A) ------------+
                +--> worker-2: process(item B) -----+
                +--> worker-3: process(item C) --+
                ... (processor can be invoked concurrently)
```

This diagram is a conceptual model and does not depict exact internal task scheduling. Even with multiple workers, overall speed is still bounded by sequential processing sections, queues, and shared resources.

## 3. Spring Batch 6.x Configuration Example

This is a sample configuration that runs locally with a small dataset. `IteratorItemReader` and a console-printing writer help observe execution threads; **they are for demo purposes only and do not guarantee restartability or production data durability**.

```java
import java.util.List;
import java.util.stream.LongStream;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.infrastructure.item.ItemProcessor;
import org.springframework.batch.infrastructure.item.ItemReader;
import org.springframework.batch.infrastructure.item.ItemWriter;
import org.springframework.batch.infrastructure.item.support.IteratorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class OrderStepConfiguration {

    public record Order(long id, long amountInCents) {}
    public record ScoredOrder(long id, long riskScore) {}

    @Bean("orderProcessorExecutor")
    public ThreadPoolTaskExecutor orderProcessorExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("order-processor-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        return executor;
    }

    @Bean
    public ItemReader<Order> orderReader() {
        List<Order> input = LongStream.rangeClosed(1, 40)
                .mapToObj(id -> new Order(id, id * 1_000))
                .toList();
        return new IteratorItemReader<>(input);
    }

    @Bean
    public ItemProcessor<Order, ScoredOrder> orderProcessor() {
        return order -> {
            // Simulate a time-consuming computation, just to observe concurrency.
            Thread.sleep(25);
            System.out.printf("process id=%d, thread=%s%n",
                    order.id(), Thread.currentThread().getName());
            return new ScoredOrder(order.id(), order.amountInCents() / 100);
        };
    }

    @Bean
    public ItemWriter<ScoredOrder> orderWriter() {
        return chunk -> {
            for (ScoredOrder item : chunk.getItems()) {
                System.out.printf("write id=%d, thread=%s%n",
                        item.id(), Thread.currentThread().getName());
            }
        };
    }

    @Bean
    public Step scoreOrders(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<Order> orderReader,
            ItemProcessor<Order, ScoredOrder> orderProcessor,
            ItemWriter<ScoredOrder> orderWriter,
            @Qualifier("orderProcessorExecutor")
            ThreadPoolTaskExecutor executor) {

        return new StepBuilder("scoreOrders", jobRepository)
                .<Order, ScoredOrder>chunk(10)
                .transactionManager(transactionManager)
                .reader(orderReader)
                .processor(orderProcessor)
                .writer(orderWriter)
                .taskExecutor(executor)
                .build();
    }
}
```

**How to read the configuration:**

- `corePoolSize(4)` and `maxPoolSize(4)` set a level of four workers for the `process` stage; these are experimental values, not a universal optimal number.
- `queueCapacity(100)` allows tasks to queue up when the four workers are busy. If the queue fills up, the executor may reject tasks; you need to test that behavior under real load.
- `chunk(10)` configures up to 10 items per normal commit. Chunk size and pool size **are two different parameters**.
- `.transactionManager(transactionManager)` specifies the transaction manager for the chunk. In Spring Batch 6.x, workers running `process` **do not inherit the main thread's transaction**.
- `@Qualifier` specifies the exact executor in case the application has multiple beans of type `TaskExecutor`.
- During the demo run, `process` logs can appear with multiple thread names starting with `order-processor-`, while the writer runs on the Step coordinator thread.

For production use, replace `IteratorItemReader` with a reader that supports proper checkpointing/restart, replace the console writer with a transactional data writer, and design the computation in the processor to be **stateless** and independent of execution order.

### Why Adding More Threads Might Not Make It Faster

Suppose reading and writing together take 70% of the time, while item processing takes 30%. In the 6.x model, even if the process stage parallelizes perfectly across four workers, the ideal speedup is approximately:

```text
Speedup <= 1 / (0.70 + 0.30 / 4) = 1.29x
```

This is the theoretical limit according to Amdahl's law, before subtracting overhead from task creation, result coordination, memory, and contention. If the processor only performs a few very fast additions, dispatching items to a thread pool can actually make the job **slower**.

## 4. When Your Project Uses Spring Batch 5.x

With Spring Batch 5.2, a typical Step configuration looks like this:

```java
@Bean
public Step scoreOrdersLegacy(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Order> reader,
        ItemProcessor<Order, ScoredOrder> processor,
        ItemWriter<ScoredOrder> writer,
        @Qualifier("orderProcessorExecutor")
        ThreadPoolTaskExecutor executor) {

    return new StepBuilder("scoreOrdersLegacy", jobRepository)
            .<Order, ScoredOrder>chunk(10, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(executor)
            .build();
}
```

**Note on imports:** Spring Batch 5.x examples use item interfaces in the `org.springframework.batch.item.*` package; in Spring Batch 6.x, the corresponding interfaces moved to `org.springframework.batch.infrastructure.item.*`. Be sure to align dependencies and imports with your actual version.

In 5.x, multiple chunks can concurrently invoke the reader, processor, and writer. Therefore, **you should not take `IteratorItemReader` or a standard cursor reader from the 6.x example and run it directly in the 5.x model** without verifying thread safety and the restart policy.

Some 5.x versions have a default throttle limit of **4** for the legacy chunk execution style, even when the thread pool has more threads. `throttleLimit(...)` has been **deprecated since 5.0**. Official documentation mentions replacing the throttling mechanism with a custom `RepeatOperations` passed via `stepOperations(...)`. Do not increase the thread pool to 16 and assume 16 chunks will run concurrently by default.

### Reader and Writer in Spring Batch 5.x

`SynchronizedItemStreamReader` can wrap a non-thread-safe `ItemStreamReader` to synchronize `read()` calls:

```java
// Spring Batch 5.x; conceptual example.
SynchronizedItemStreamReader<Order> synchronizedReader =
        new SynchronizedItemStreamReaderBuilder<Order>()
                .delegate(existingStreamReader)
                .build();
```

This decorator protects read calls but does not solve everything: checkpoint state in `ExecutionContext`, rollbacks, replays, and item ordering still need testing. The Javadoc warns that using a synchronized reader may make a job **not restart-safe** if reprocessing items causes side effects. A stateful writer or one accessing a resource that does not support concurrency also needs an appropriate safety mechanism. If locking the reader bottlenecks overall throughput, consider partitioning.

## 5. Thread Safety: Inspecting the Right Shared Components

A class simply annotated with `@Component`, `@Bean`, or `@StepScope` is not thread-safe by default. You must examine mutable state during execution:

| Component / state | Error-prone pattern | How to handle |
| --- | --- | --- |
| Singleton processor (especially 6.x) | Incrementing a `long count` field, using a shared `HashMap`/`ArrayList` | Prefer a stateless processor; if statistics are truly needed, use concurrent counters, not for checkpointing |
| `SimpleDateFormat`, mutable buffers | Multiple threads mutating shared state | Use `java.time`, immutable data, or create per-task instances |
| Reader / writer in 5.x | Cursor/index mutated from multiple workers | Choose an implementation with concurrency guarantees; try a synchronized decorator or partitioning |
| `ExecutionContext` | Multiple workers modifying checkpoints concurrently | Do not mutate shared state arbitrarily; establish a consistent write/checkpoint mechanism |
| HTTP/DB clients | Sharing a non-thread-safe connection/session | Use a framework-managed pool; acquire resources per operation with proper lifecycle |
| `ThreadLocal`, logging MDC | Assuming parent thread context propagates to workers | Pass required data explicitly, or configure propagation mechanisms if needed |

**Example of a dangerous processor under concurrent execution:**

```java
class RiskProcessor implements ItemProcessor<Order, ScoredOrder> {
    private long processedCount = 0; // Shared mutable state

    @Override
    public ScoredOrder process(Order order) {
        processedCount++; // Updates may be lost
        return new ScoredOrder(order.id(), order.amountInCents() / 100);
    }
}
```

In business processing, it is best to keep `process(order)` as a pure transformation from input to output with no side effects. If metrics are needed, use Micrometer or thread-safe counters; **metrics do not replace durable restart state**.

## 6. Transactions, Retry, and Restart After Adding a TaskExecutor

### Transactions by Version

**Spring Batch 6.x:** the reader and writer run sequentially on the main thread, while the processor can run on workers. Spring transactions are bound to threads, so a processor running on a worker **is not inside the chunk transaction** simply because the Step declared a `transactionManager`. If the processor needs to query the DB with its own transaction, it can start its own transaction with `@Transactional(propagation = REQUIRED)` on a Spring-managed bean invoked through a proxy. `MANDATORY` may fail because the worker has no active transaction. Avoid performing DB writes or external calls with side effects inside the processor assuming chunk rollback will undo them.

**Spring Batch 5.x:** chunks execute on workers and each chunk manages its own transaction. However, shared reader/stream state and non-transactional resources must still be inspected; rollback does not make all side effects atomic.

### Real-World Failure Scenario

For example: item 29 sends an external payment request, and then item 30 causes the chunk to fail. Upon retry or restart, item 29 may be executed again. If the payment request is placed inside the processor without an idempotency key, the job can generate duplicate transactions.

A safer design:

1. The processor only computes data or business decisions; persist durable state in the writer/appropriate transaction.
2. Place a unique business key on the output, such as `order_id` or `job_id + business_key`; use idempotent writes, `UPSERT`, or unique constraints where supported by the database.
3. If calling external services, use a service-supported idempotency key or an outbox design to emit events post-commit via a separate mechanism.
4. Only retry transient errors (timeouts, recoverable deadlocks) with a bounded retry count and sensible backoff; invalid data errors should have explicit skip/fail decisions.
5. Test restarts by intentionally injecting failures between chunks, rerunning the **same JobInstance**, comparing output key sets, and verifying no missing or duplicate items.

`ExecutionContext` helps the reader/Step store checkpoints, but safety depends on the reader implementation, stability of source data ordering, and the concurrency model. `IteratorItemReader` in the example above does not provide a production checkpoint mechanism. For large workloads with strict restart requirements, partitioning by ID ranges or tracking processing status in the database is usually easier to control than sharing a stateful reader.

## 7. Choosing Pool Size and Chunk Size from Real Metrics

There is no universal `threads = cores × 2` formula that always holds. You must identify the bottleneck first:

- **CPU-bound:** the processor performs continuous computation; test pool sizes around available CPU count, and measure CPU utilization, context switching, and GC.
- **I/O-bound:** the processor calls APIs/DBs; more workers can hide latency, but must respect rate limits, connection pools, timeouts, and target service load.
- **Read/write-bound (especially 6.x):** adding processor workers helps little when the sequential reader/writer is already saturated. Consider local chunking, partitioning, or optimizing SQL/indexes/batch writes.
- **Contended:** multiple workers contend on row locks, hot partitions, connections, or memory; adding threads can slow the job down and increase deadlocks.

Example of an experiment plan, not a fixed standard configuration:

| Run | Workers | Chunk size | What to measure |
| --- | ---: | ---: | --- |
| Baseline | 1 | 100 | Total duration, items/s, DB/CPU, errors |
| Trial 1 | 2 | 100 | Any improvement? Per-item processing latency? |
| Trial 2 | 4 | 100 | CPU, DB connections used, queue wait |
| Trial 3 | 4 | 250 | Commit overhead, memory, and chunk latency |
| Trial 4 | 8 | 100 | Hitting DB ceiling, rate limits, or GC? |

When reading results, compare across **the same dataset, the same infrastructure conditions, and the same retry policy**. Track at minimum `items/second`, Step/Job duration, read/process/write time, rollback/retry/skip counts, CPU, heap/GC, active/queued threads, Hikari active/pending connections, and database/API latency.

### Constraints That Must Be Aligned

```text
Useful parallelism <= min(
    TaskExecutor capacity,
    number of independent tasks ready,
    CPU / I/O capacity,
    database / API / connection pool limits,
    sequential bottleneck of the pipeline
)
```

With `ThreadPoolTaskExecutor`, `maxPoolSize` does not mean the pool will always reach that level: it also depends on `corePoolSize`, `queueCapacity`, and how tasks are submitted. A queue too small for simultaneously submitted tasks can trigger `TaskRejectedException`; a queue too large can increase memory usage and mask bottlenecks. Test the peak load that can occur within a chunk and observe the task rejection policy. Do not tune the connection pool with a number independent of how many workers actually use the DB.

## 8. How to Prove the Step Runs Correctly and Faster

A verification suite should answer two questions simultaneously: **is it actually running in parallel?** and **is the data still correct?**

**Observing threads:**

- In Spring Batch 6.x, log the thread name directly inside the processor; expect to see multiple `order-processor-*` threads when the work is slow enough. Log in the reader/writer to verify they run sequentially on the main Step thread.
- In Spring Batch 5.x, log threads in the reader, processor, and writer; verify that chunks execute on worker threads without relying on completion order.
- Correlate active/queued thread pool metrics over time. Having a four-thread pool does not prove four tasks are running concurrently.

**Verifying correctness:**

- Input record count = succeeded + filtered + skipped + failed records according to business policy; verify business keys, not just total counts.
- Ensure no two output records share the same key if business rules require uniqueness.
- Inject network or DB faults mid-job, and verify rollback, retry/backoff, and restart behavior.
- Run with data large enough to expose contention, and test both unevenly ordered input data and abnormally slow items.
- Test job stopping and shutdown: ensure background tasks do not continue mutating out-of-scope data after the job reaches a terminal state.

A query to detect duplicate records by business key (substitute table/column names for your system):

```sql
SELECT order_id, COUNT(*) AS duplicate_count
FROM batch_result
GROUP BY order_id
HAVING COUNT(*) > 1;
```

When benchmarking, compare total runtime, throughput, and error rate. Higher throughput has no value if rollbacks, deadlocks, or compensating reruns grow faster.

## 9. Common Issues and How to Handle Them

| Symptom | Root cause to inspect | Resolution |
| --- | --- | --- |
| Added `taskExecutor` but only one thread works | `SyncTaskExecutor`, too few items, processor too fast, wrong model/version assumed | Log thread names in the **exact** component; inspect builder and executor bean |
| Multiple threads active but no speedup | Sequential reader/writer is the bottleneck (6.x), DB locks, small connection pool, queue wait | Measure time per stage; optimize source/destination or switch to partitioning |
| Missing/duplicate items in 5.x | Reader shared mutable state, checkpointing, or reprocessing after rollback | Thread-safe reader, unique business key, tested retry/restart procedure |
| 6.x processor reports no transaction | Main thread transaction does not propagate to workers | Move writes to the writer; if needed, open an independent transaction via Spring proxy in the worker |
| `TaskRejectedException` | Pool/queue full, too many tasks submitted | Tune pool/queue/backpressure controls, measure submission vs. processing rate |
| Results vary across runs | Shared mutable state, ordering assumptions | Make processor stateless, remove order dependencies or sort by business key where needed |
| Retry causes duplicate side effects | External API call or non-transactional write, missing idempotency | Idempotency key, outbox, unique constraint, retryable error classification |

## 10. When Should You Switch to Another Scaling Approach?

| Need | Approach to evaluate |
| --- | --- |
| Processor stage dominates runtime, independent items, single JVM | `TaskExecutor` on a 6.x chunk-oriented Step |
| Full read/process/write must run in parallel across independent data slices | **Partitioning** with per-partition `StepExecution`/`ExecutionContext` |
| Business stages can be separated into independent Steps | **Parallel Steps** via split flow |
| Want to decouple chunk processing from the read/write thread within the same JVM in 6.x | **Local chunking** (feature introduced in Spring Batch 6.0) |
| Workload exceeds a single JVM, requiring multi-machine workers | **Remote partitioning** or **remote chunking** depending on unit of work distribution |
| Slow due to SQL queries or row-by-row writes | Optimize queries/indexes, pagination, JDBC batching; avoid premature multithreading |

**Selection principle:** prefer designs where each worker owns a clear data range and recovery mechanism. Start with a sequential Step, measure the bottleneck, then add small parallelism and scale based on metrics. When correctness depends on ordering, checkpoints, or end-to-end transactions, decide on the architecture before increasing thread counts.

## 11. Self-Check Questions

1. In Spring Batch 5.2 and 6.0, both call `.taskExecutor(executor)`, yet which parts run concurrently? How can you confirm this via logs?
2. Why might `@Transactional(MANDATORY)` in a Spring Batch 6.x processor fail even though the Step declares a transaction manager?
3. Why does a synchronized reader protect `read()` yet still fail to guarantee safe restarts?
4. When increasing from four to eight workers causes throughput to drop, which metrics should you inspect first?
5. If a job sends an external payment request and then gets retried, how should keys/idempotency be designed?
6. When the processor accounts for only 10% of the time and reader/writer take 90%, how much can adding workers help according to Amdahl's law?

## Official References

- [Spring Batch 6.0 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/6.0/scalability.html): multi-threaded Step behavior, processor on workers, per-thread transactions, scaling patterns.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): running entire chunks on workers, thread safety, throttling, and restart.
- [Spring Batch 6.0 — What’s New](https://docs.spring.io/spring-batch/reference/6.0/whatsnew.html): new chunk-oriented model and builder.
- [API — ChunkOrientedStepBuilder](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/builder/ChunkOrientedStepBuilder.html): `taskExecutor(AsyncTaskExecutor)` signature.
- [API — SynchronizedItemStreamReader](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/infrastructure/item/support/SynchronizedItemStreamReader.html): synchronization scope and restart warnings.

**Key implementation takeaway:** `TaskExecutor` is only a work-distribution mechanism. The Spring Batch version determines **the unit executed in parallel**; data correctness, restartability, and observability are mandatory criteria before considering scaling a success.
