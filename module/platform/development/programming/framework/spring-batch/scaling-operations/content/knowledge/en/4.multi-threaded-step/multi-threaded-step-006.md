# SimpleAsyncTaskExecutor and Practical Choices

## 1. Context: From Single-Threaded to Concurrent Execution

In the **SPRING_BATCH_SCALING_OPERATIONS** module, scaling Spring Batch for large data means increasing throughput **while** maintaining resource control, thread safety, transactions, retry/restart, and operability. When a step runs slowly because it processes many independent records, the simplest option to test concurrency is usually attaching a `TaskExecutor` to the step.

`SimpleAsyncTaskExecutor` is an implementation of Spring Framework's `org.springframework.core.task.TaskExecutor` interface. Spring Batch examples often use it to introduce how to enable parallel processing because it requires minimal setup. However, it is an **executor that creates a new thread for each task**; it is **not a thread pool** and **does not reuse threads**. By default, it also places **no limit on the number of concurrent tasks** at the executor level unless `setConcurrencyLimit(...)` is configured.

Therefore, the critical question is not just "how do I add `.taskExecutor(...)`?", but **when to use `SimpleAsyncTaskExecutor` for experimentation and when to use an executor with a pool, queue, bounds, and explicit lifecycle control**.

### Learning Outcomes

- Understand the thread-creation behavior of `SimpleAsyncTaskExecutor`, `setConcurrencyLimit`, and virtual threads.
- Configure a step with a `TaskExecutor` properly and understand **Spring Batch 5.x vs. 6.x** differences.
- Choose between `SimpleAsyncTaskExecutor`, `ThreadPoolTaskExecutor`, or another scaling architecture based on actual workload.
- Evaluate thread safety, transactions, restarts, duplicate-write prevention, performance measurement, and resource bounds.

## 2. How Does SimpleAsyncTaskExecutor Work?

Suppose Spring Batch asks the executor to run tasks A, B, and C. With `SimpleAsyncTaskExecutor`, each task is handed to a fresh thread; the thread is not retained in a pool to serve subsequent tasks:

```mermaid
flowchart TB
    B[Spring Batch submits tasks] --> E[SimpleAsyncTaskExecutor]
    E --> T1[New thread: task A]
    E --> T2[New thread: task B]
    E --> T3[New thread: task C]
    T1 --> D1[Complete and terminate thread]
    T2 --> D2[Complete and terminate thread]
    T3 --> D3[Complete and terminate thread]
```

With standard **platform threads**, continuously creating and destroying threads increases management overhead, stack memory, and OS scheduling work, especially when tasks are short and submitted in high volume. With the default unbounded concurrency, a sudden burst of tasks can overwhelm the JVM or downstream services.

### Key Properties Worth Knowing

| API / Characteristic | Meaning | Operational impact |
| --- | --- | --- |
| `new SimpleAsyncTaskExecutor("batch-")` | Creates executor with a thread-name prefix | Easy to filter in thread dumps/logs; **does not create a pool** |
| Unbounded concurrency by default | Executor imposes no ceiling on concurrent tasks | Must bound load at the executor or another coordination layer |
| `setConcurrencyLimit(4)` | Permits at most 4 concurrent tasks via the executor | Once full, the submitting thread blocks waiting for a slot rather than queuing in a thread pool |
| `setVirtualThreads(true)` | Uses virtual threads when supported by runtime/framework | Still creates a new virtual thread per task; does not solve DB/API limits |
| `setTaskTerminationTimeout(...)` | Supports waiting for tasks on `close()`, depending on Framework version | Adds task-tracking overhead; not equivalent to a pooled executor's full lifecycle |
| `setTaskDecorator(...)` | Wraps tasks with cross-cutting logic (context, metrics, etc.) | Does not automatically propagate transactions across threads |

**Distinguish two ideas:** `setConcurrencyLimit(4)` bounds how many tasks are **actively executing**, but it does not make the executor reuse 4 threads. Unlike `ThreadPoolTaskExecutor`, a new task arriving after an earlier task finishes still spawns a new thread (or a new virtual thread if enabled).

Some Spring Framework versions allow rejecting submissions when hitting the concurrency limit via `setRejectTasksWhenLimitReached(true)`. With `SimpleAsyncTaskExecutor`'s default settings, throttling typically **waits for a slot**; do not assume the executor always uses a rejection policy or a bounded queue like a thread pool.

## 3. Major Differences: Spring Batch 5.x vs. 6.x

Because the Java API and concurrency model changed, determine your project's Spring Batch version **before reasoning about transactions and thread safety**.

| Topic | Spring Batch 5.x (traditional chunk-oriented step) | Spring Batch 6.x (new concurrency model) |
| --- | --- | --- |
| When attaching `taskExecutor` | Can execute **chunks** across multiple worker threads | `ItemProcessor` executes on worker threads, while reads/writes run sequentially on the coordinator thread |
| `ItemReader` | Can be called by multiple threads; stateful readers require thread-safety checks | Standard step reader is called sequentially; usually does not need synchronization for processor concurrency |
| `ItemWriter` | May face concurrent chunk calls; implementation must be checked | Standard step writer is called sequentially by the new design |
| `ItemProcessor` | May be called concurrently; must be thread-safe | Can still be called concurrently; must be thread-safe |
| Transactions | Chunk transaction is bound to the thread executing the chunk | Read/write transaction does not automatically spread to worker threads running the processor |
| `throttleLimit` | Exists, but **deprecated since 5.0**; not for new development | Do not use this legacy API for concurrency control |
| If full independent chunk read/process/write is needed | Must audit reader/writer and checkpoints, or use partitioning | Consider **local chunking** or partitioning rather than expecting `taskExecutor` to parallelize the writer |

**Why does this difference matter?** If your processor queries the database inside `@Transactional(propagation = MANDATORY)`, running on Spring Batch 6.x can fail because the worker thread **has no chunk transaction**. If the processor needs its own transaction, design it explicitly using `TransactionTemplate` or `@Transactional` via a Spring proxy with appropriate propagation; never assume the step's transaction crosses threads.

Conversely, never take "reader/writer are called sequentially in Batch 6" and apply it to **Batch 5.x** code; in the older version, sharing a non-thread-safe cursor reader can cause duplicate reads, skipped items, or corrupt checkpoints.

**Version convention:** examples in Section 4 use **Spring Batch 6.x** syntax per current documentation. Section 4.3 highlights how to adjust the builder for **5.x** projects. Code snippets omit imports, domain models, and infrastructure declarations to focus on executor selection.

## 4. Configuration Example with Spring Batch

Suppose an invoice import step reads `InvoiceRow`, transforms it into `InvoiceRecord`, and writes to the database. `ItemProcessor` is designed to be **stateless**: it mutates no shared fields and holds no thread-bound session/connection dependencies.

### 4.1. Using SimpleAsyncTaskExecutor to Test Concurrency

```java
@Configuration
class InvoiceBatchConfig {

    @Bean("invoiceDemoExecutor")
    TaskExecutor invoiceDemoExecutor() {
        SimpleAsyncTaskExecutor executor =
                new SimpleAsyncTaskExecutor("invoice-demo-");
        executor.setConcurrencyLimit(4);  // Do not leave default unlimited
        return executor;
    }

    @Bean
    Step importInvoices(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<InvoiceRow> reader,
            ItemProcessor<InvoiceRow, InvoiceRecord> processor,
            ItemWriter<InvoiceRecord> writer,
            @Qualifier("invoiceDemoExecutor") TaskExecutor executor) {

        return new StepBuilder("importInvoices", jobRepository)
                .<InvoiceRow, InvoiceRecord>chunk(100)
                .transactionManager(transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .taskExecutor(executor)
                .build();
    }
}
```

**Reading the meaning accurately:** `chunk(100)` sets the maximum number of items per chunk; **not 100 threads**. `setConcurrencyLimit(4)` limits concurrent task execution in `SimpleAsyncTaskExecutor`; it **does not** change `chunkSize`, does not guarantee a 4x speedup, and does not turn the step into four `StepExecution`s.

In Spring Batch 6.x, `ItemProcessor` concurrency design must also consider the number of items staged in internal queues. Concurrent executor behavior does not mean all reads and writes in a chunk are replicated across multiple threads.

### 4.2. Processor Without Shared State

```java
@Bean
ItemProcessor<InvoiceRow, InvoiceRecord> invoiceProcessor() {
    return row -> {
        // Illustrative example: read input only and create a new result object.
        BigDecimal net = row.amount().subtract(row.discount());
        return new InvoiceRecord(row.id(), net);
    };
}
```

A processor like this is far easier to reason about than one updating an `int processedCount` or mutable `HashMap` on every `process()`. If metrics are needed, use thread-safe counters; if restart state is needed, use a checkpoint mechanism with clear semantics rather than tracking the highest processed position in a shared map.

### 4.3. If Your Project Uses Spring Batch 5.x

In Spring Batch 5.x, the builder accepts the transaction manager directly in `chunk`:

```java
return new StepBuilder("importInvoices", jobRepository)
        .<InvoiceRow, InvoiceRecord>chunk(100, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .taskExecutor(executor)
        .build();
```

More important than syntax differences: in 5.x, multiple chunks can process and commit out of order. Stateful readers/writers must be concurrency-safe; `SynchronizedItemStreamReader` can help serialize `read()` in some cases, yet **does not automatically guarantee safe restarts**, especially when chunk commits happen out of order.

`throttleLimit(int)` used to cap tasks in legacy steps (traditionally defaulting to 4), but this API has been **deprecated since Batch 5.0** and slated for removal in Batch 6. When tuning threads, account for limits at the Spring Batch, executor, queue, and connection pool levels; do not rely on `throttleLimit` as a general recommendation for newer versions.

## 5. Practical Choice: Bounded ThreadPoolTaskExecutor

For jobs that run repeatedly with many chunks/tasks under production load, `ThreadPoolTaskExecutor` is usually a better fit: it **reuses threads**, provides `corePoolSize`/`maxPoolSize`, `queueCapacity`, overload policies, thread naming, and Spring-managed bean lifecycle.

Example of a fixed pool of **4 threads** and a queue holding at most **16 pending tasks**:

```java
@Bean("invoiceWorkerPool")
ThreadPoolTaskExecutor invoiceWorkerPool() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("invoice-worker-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    executor.setWaitForTasksToCompleteOnShutdown(true);
    executor.setAwaitTerminationSeconds(60);
    // Spring manages initialize()/shutdown() for this @Bean.
    return executor;
}
```

In the step configuration, replace `@Qualifier("invoiceDemoExecutor")` with `@Qualifier("invoiceWorkerPool")` to pass the pool into `.taskExecutor(executor)`. Do not wire both executors into the same step without an explicit coordination purpose.

**Parameter meanings:**

- `corePoolSize = maxPoolSize = 4`: a fixed pool of 4 workers, preventing unbounded thread growth.
- `queueCapacity = 16`: limits tasks waiting in the executor; **distinct from** `chunkSize = 100`, which is the item count per chunk.
- When both workers and queue are full, `ThreadPoolTaskExecutor` may **reject tasks** under its default policy. This condition should be handled/measured and load matched to Spring Batch's submission rate.
- `setWaitForTasksToCompleteOnShutdown(true)` and `setAwaitTerminationSeconds(60)` are lifecycle choices; still align them with the job's stop/restart semantics and actual transaction completion time.

**Large queues are not always good:** the longer the queue, the more work piles up in memory, increasing wait latency and masking a congested downstream. With `corePoolSize < maxPoolSize` and a large queue, the pool prioritizes queuing tasks before growing threads toward `maxPoolSize`; therefore, setting `maxPoolSize = 16` with core 2 and a huge queue **does not guarantee 16 threads will run**.

People sometimes configure `CallerRunsPolicy` so the producer runs the task itself upon saturation, creating a form of backpressure. However, this can **switch the executing thread** and break transaction/context assumptions; apply it only after tracing the full call path and testing thoroughly. Never treat it as a universal fix for `TaskRejectedException`.

### Executor Comparison Table

| Criterion | SimpleAsyncTaskExecutor | ThreadPoolTaskExecutor | Virtual threads via SimpleAsyncTaskExecutor |
| --- | --- | --- | --- |
| Mechanism | New thread per task | Reuses threads in a pool | New virtual thread per task |
| Default limit | Unbounded at executor level | Bounded by pool/queue and policy | Unbounded unless limit is set |
| Platform thread creation cost | Can be high for many short tasks | Reduced via thread reuse | Lighter than platform threads, still has overhead |
| Backpressure | `setConcurrencyLimit`; defaults to waiting for a slot | Pool + bounded queue + rejection policy | Still needs concurrency/rate limits |
| Lifecycle | Limited shutdown control; `close()`/termination timeout on supported Framework versions | Stronger Spring lifecycle integration | Does not replace pool/resource governance |
| Best suited for | Demos, PoCs, low load, or simple bounded configurations | Production batch needing resource control and load visibility | Many blocking I/O tasks, validated after benchmarking |

**No single option wins for every workload.** If the processor is CPU-bound, more threads than available cores rarely yield linear speedups. If the bottleneck sits in a sequential reader/writer (especially in Spring Batch 6.x), swapping executors will not make that part parallel.

## 6. Virtual Threads: Lighter, Not Magic

Starting in **Spring Framework 6.1 on Java 21+**, `SimpleAsyncTaskExecutor` offers a virtual thread option:

```java
@Bean("invoiceVirtualExecutor")
TaskExecutor invoiceVirtualExecutor() {
    SimpleAsyncTaskExecutor executor =
            new SimpleAsyncTaskExecutor("invoice-vt-");
    executor.setVirtualThreads(true);
    executor.setConcurrencyLimit(32); // Bound according to downstream resources
    return executor;
}
```

Virtual threads shine when the processor performs **many blocking I/O operations** that can run concurrently (such as HTTP calls) with compatible libraries. They **do not** add CPU cores, expand database connection pools, eliminate lock contention, or guarantee thread safety. Using `synchronized` or native code in some libraries can pin carrier threads; always measure on the target runtime.

If the processor calls an external API capped at 20 requests/s, spawning 1,000 virtual threads will not make the API accept 1,000 requests/s. You still need concurrency limits, rate limiting, backoff, and timeouts. Virtual threads also do not propagate `@Transactional` from the read/write thread to processors running on other threads.

## 7. Thread Safety, Transactions, and Restart

### 7.1. Which Components Can Be Invoked Concurrently?

| Component | With Spring Batch 5.x | With Spring Batch 6.x |
| --- | --- | --- |
| `ItemReader` | Check cursors, page state, concurrent `read()`; may require synchronization | Standard step reads sequentially; still must design state and restart properly |
| `ItemProcessor` | Must be thread-safe if run concurrently | **Must be thread-safe** when executor runs processors concurrently |
| `ItemWriter` | Check concurrent writes, mutable files/connections, transactions | Standard step writes sequentially; still requires idempotency and proper transactions |
| `ExecutionContext` | Do not use arbitrarily as a concurrent mutable map | Do not misuse for processor cross-thread communication/checkpointing |
| `@StepScope` | One bean per `StepExecution`, not per thread | Same: **does not create a separate bean per thread** |

Example of an **unsafe** processor:

```java
class UnsafeProcessor implements ItemProcessor<Input, Output> {
    private int sequence = 0; // Multiple threads can overwrite each other

    @Override
    public Output process(Input item) {
        int next = ++sequence;
        return new Output(item.id(), next);
    }
}
```

You can replace `int` with `AtomicInteger` if you only need a statistical counter. If `sequence` is genuinely a business sequence number that must increment strictly in source order, switching to an atomic counter **still fails ordering requirements**; you must redesign the data/transactions/partitioning.

### 7.2. Transactions Do Not Follow Threads Automatically

Spring transactions rely on thread-bound context. Especially in Spring Batch 6.x, an `ItemProcessor` running on a worker thread **does not automatically join the coordinator thread's chunk transaction**. If the processor causes side effects (writing to a DB, calling a payment API), a later failure during writer commit can leave those side effects un-rolled back.

How to handle this:

1. Prefer keeping the processor as a **pure data transformation**, letting only the writer perform business mutations inside the managed transaction.
2. If the processor must access transactional data, start an explicit transaction—such as via Spring `TransactionTemplate` or a `@Transactional` method invoked through a proxy—and understand consistency/visibility implications.
3. If you need **all processing and writing of a chunk** in one transaction on a worker thread, consider **local chunking** in Spring Batch 6.x or partitioning by data range.
4. For external non-DB APIs, use idempotency keys and proper retry/compensation policies; a DB rollback does not undo a succeeded HTTP request.

### 7.3. Retry and Restart Under Concurrency

- One worker failing does not mean other in-flight tasks have stopped; evaluate post-failure state, committed data, and restart rules per implementation/version.
- Spring Batch uses `JobRepository` to manage `JobExecution`/`StepExecution`, yet **does not guarantee exactly-once** for non-transactional side effects.
- In Batch 5.x, because chunks can commit out of order, saving a single global `lastProcessedId` and skipping all prior IDs on restart can cause **data loss**.
- In Batch 6.x, sequential reading/writing simplifies some thread-safety issues, but the processor can still execute non-transactional I/O and must retry safely.
- `saveState(false)` or `SynchronizedItemStreamReader` alone do not solve the entire checkpointing, deduplication, and recovery problem.

For financial or billing workloads, test crashes mid-processing, mid-write, and after writes before metadata updates; verify unique record counts at the sink after restart.

## 8. Resource Limits and Practical Measurement Strategy

Choosing an executor only pays off if you have measured the true **bottleneck**. Throughput:

```text
throughput = successfully completed items / runtime (seconds)
speedup    = 1-thread runtime / N-thread runtime
```

**Hypothetical** example importing 200,000 invoices with identical data and infrastructure:

| Target concurrency | Duration | Approx. throughput | Speedup |
| ---: | ---: | ---: | ---: |
| 1 | 400 s | 500 items/s | 1.00× |
| 2 | 235 s | 851 items/s | 1.70× |
| 4 | 145 s | 1,379 items/s | 2.76× |
| 8 | 142 s | 1,408 items/s | 2.82× |

These figures are strictly **to illustrate how to read a benchmark**, not actual Spring Batch measurements. Going from 4 to 8 concurrent tasks saves only about 3 seconds, so a concurrency of 4 may be far better for CPU, connections, and stability.

### Common Bottlenecks

| Symptom | Likely diagnosis | Decision |
| --- | --- | --- |
| High platform thread count, high scheduling CPU | Executor spawning too many short-lived threads | Use a pool or bound concurrency |
| CPU near saturation, more threads add no speed | Processor is CPU-bound | Optimize algorithm, keep concurrency near CPU capacity |
| Low CPU, many threads waiting on DB | Connection pool or SQL is the bottleneck | Optimize queries/indexes, pool, locks before adding threads |
| API returns 429 or rising timeouts | Rate limit overloaded | Bound concurrency, apply backoff and retry policy |
| Spring Batch 6 CPU idle while reader/writer dominate time | Sequential pipeline at read/write | Optimize I/O or consider local chunking/partitioning |
| GC and heap climb when raising queue/chunk | Too many queued items/tasks | Reduce queue/chunk size, monitor allocations |
| `TaskRejectedException` when queue fills | Pool/queue hit limit, producer submits too fast | Slow down submission, adjust policy carefully, or change architecture |

**Note on DB pools:** compare connection pool size against concurrency across the whole application—including Batch, concurrent jobs, repository updates, writers, and other traffic. Do not naively set DB connections equal to worker thread count, as each task may need multiple connections or another thread may contend on the writer.

### Benchmark Procedure

1. Run a **single-threaded baseline** with representative input; record total time, unique item count, `readCount`/`writeCount`, skips/retries, CPU, RAM, GC, DB latency, and pool usage.
2. Change **only one variable per run**: executor, concurrent task count, or chunk size; repeat runs to reduce cache and warm-up variance.
3. Define limits: max CPU/heap, queue size, DB connections, API rate limits, and job SLA window.
4. Test scaling 2–4–8 and check **correctness**, not just runtime. Capture thread dumps/metrics if waits, locks, or rejections appear.
5. Test interruption/restart; compare input ID count against unique output count, skipped records, and business totals.
6. Pick the configuration that meets the deadline with resource headroom; avoid optimizing a single thread count in isolation without considering concurrent workloads.

## 9. Choosing SimpleAsyncTaskExecutor or Another Architecture?

```mermaid
flowchart TD
    A[Slow Step] --> B{Measured bottleneck?}
    B -->|No| C[Measure throughput, CPU, DB, API, correctness]
    C --> B
    B -->|Yes| D{Is the main bottleneck parallelizable?}
    D -->|No| E[Optimize reader/writer or data design]
    D -->|Yes| F{PoC or small workload?}
    F -->|Yes| G[Try SimpleAsyncTaskExecutor with concurrencyLimit]
    F -->|No| H[ThreadPoolTaskExecutor with bounded queue and lifecycle]
    G --> I{Meets SLA and safe restart?}
    H --> I
    I -->|Yes| J[Deploy with monitoring]
    I -->|No| K{Need independent chunks / multiple machines?}
    K -->|Chunks/partitions| L[Local chunking or partitioning]
    K -->|Multiple machines| M[Remote chunking/partitioning for workload]
```

| Scenario | Initial selection |
| --- | --- |
| Demoing how to enable `TaskExecutor` or low-load testing | `SimpleAsyncTaskExecutor`, **with `concurrencyLimit` set** |
| Production running multiple jobs needing stable resources | `ThreadPoolTaskExecutor` with pool/queue/lifecycle and monitoring |
| Many small blocking I/O tasks, JDK 21+, compatible libraries | Test `SimpleAsyncTaskExecutor` with virtual threads and downstream bounds |
| CPU-heavy processor with sufficiently fast reader/writer | Multi-threaded step with a bounded executor |
| Spring Batch 6.x needing **whole chunks** processed on worker threads | Local chunking / partitioning |
| Multiple independent steps | Parallel steps |
| Data splittable by ID range needing isolated checkpoints | Local/remote partitioning |
| Steps must execute across different nodes/machines | Remote step or version-appropriate remote partitioning/chunking |

Swapping `SimpleAsyncTaskExecutor` for a pool controls threads, but it **does not** turn a step into distributed processing and **does not** make a stateful reader thread-safe. Architecture choice must follow data independence, transaction boundaries, and actual bottlenecks.

## 10. Practice Scenario: Processing 2 Million Transactions

Suppose every night 2 million transactions must be processed, where the processor evaluates several rules and calls a customer-info service. The sequential job takes 4 hours, while the window is only 2 hours.

- **Step 1 — Measure:** App CPU averages 25%, threads mostly wait on HTTP, and DB writer is not saturated. Check the backend API's concurrency/rate limits.
- **Step 2 — PoC:** use `SimpleAsyncTaskExecutor` with `concurrencyLimit(4)` on production-like input; measure concurrent requests, response times, and unique output transactions.
- **Step 3 — Operate:** switch to `ThreadPoolTaskExecutor` with 4 workers and a bounded queue to reduce thread churn, plus a policy for full queues.
- **Step 4 — Correctness:** keep DB writes out of the processor, make the writer idempotent by transaction ID; test HTTP timeouts and restarts after writer commits.
- **Step 5 — Architecture:** if throughput remains bottlenecked by sequential reader/writer in Spring Batch 6.x, consider partitioning by ID/month or local chunking instead of merely raising pool size.

Recorded results should include completion duration, `writeCount`, unique ID count in the database, error/retry rate, API latency, DB lock waits, CPU/GC, and post-failure recovery behavior.

## 11. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`SimpleAsyncTaskExecutor` is a 4-thread pool if limit is set to 4." | It still spawns a new thread per task, merely capping concurrent executions at 4. |
| "By default this executor runs at most 4 threads." | `SimpleAsyncTaskExecutor` has **unbounded concurrency** by default; Batch 5.x had a separate deprecated throttle limit. |
| "8 threads are definitely 8x faster." | Overhead and CPU/DB/network/reader/writer bottlenecks limit speedup. |
| "Enabling virtual threads makes the database faster." | They do not enlarge connection pools, IOPS, or database throughput. |
| "`@StepScope` gives each thread its own bean." | Scope is bound to `StepExecution`, not threads. |
| "Reader and writer always need to be thread-safe when attaching an executor." | Must **check your version**: Batch 5.x and 6.x have different concurrency models. |
| "Transactions automatically carry over to worker threads." | Spring transactions are thread-bound; design boundaries explicitly. |
| "With `JobRepository`, duplicate writes are impossible." | Non-transactional side effects, retries, and crashes can still cause duplicate processing. |
| "Just raising `queueCapacity` eliminates errors." | It can mask bottlenecks while increasing RAM usage and wait times. |

## 12. Self-Check Questions

**Question 1.** Does `SimpleAsyncTaskExecutor` with `concurrencyLimit(4)` always keep just four threads alive throughout the job?

*Answer:* No. It has no thread pool; concurrent running tasks are capped at 4, while new threads are typically created as tasks arrive.

**Question 2.** In Spring Batch 6.x, what error can occur if an `ItemProcessor` using `@Transactional(MANDATORY)` runs via an executor?

*Answer:* Because the chunk transaction does not automatically propagate to worker threads, the processor may have no active transaction and fail. Consider an explicit transaction via proxy/`TransactionTemplate`, or move side effects to the writer/local chunking.

**Question 3.** Why does a shared cursor reader require closer inspection in Batch 5.x than in a standard Batch 6.x step?

*Answer:* Batch 5.x can run multiple chunks concurrently and invoke the reader from multiple threads; Batch 6.x reads sequentially on the coordinator thread while running the processor in parallel.

**Question 4.** Increasing threads from 4 to 8 keeps throughput nearly unchanged while the DB pool is full. What should you do?

*Answer:* Measure SQL/connections/locks, optimize downstream bottlenecks, or lower concurrency. Adding more threads will likely just increase waiting and errors.

**Question 5.** When should you choose `ThreadPoolTaskExecutor` over `SimpleAsyncTaskExecutor`?

*Answer:* When you need to reuse platform threads for large/repetitive workloads, enforce explicit pool and queue bounds, and manage saturation, shutdown, and production monitoring.

## References

- [Spring Batch 6.1 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): new multi-threaded step model, processor/transactions, and scaling choices.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): legacy multi-threaded chunk execution, throttle limits, and thread safety.
- [Spring Batch 6 — What's New](https://docs.spring.io/spring-batch/reference/6.0/whatsnew.html): revamped producer–consumer model and local chunking.
- [Spring Framework — SimpleAsyncTaskExecutor API](https://docs.spring.io/spring-framework/docs/6.2.12/javadoc-api/org/springframework/core/task/SimpleAsyncTaskExecutor.html): thread creation, concurrency limits, virtual threads, and lifecycle.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, `ThreadPoolTaskExecutor`, and pool/queue settings.

**Key takeaway:** `SimpleAsyncTaskExecutor` enables concurrency with minimal setup, yet it does not reuse threads and defaults to unbounded concurrency at the executor level. For large Spring Batch workloads, choose an executor only after identifying your Batch version, what truly runs in parallel, CPU/DB/API limits, data accuracy, and restart needs. The fastest configuration on a benchmark is only worth adopting if the system can still operate safely.
