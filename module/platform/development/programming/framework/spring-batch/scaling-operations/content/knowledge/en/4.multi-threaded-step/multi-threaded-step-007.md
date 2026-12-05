# ThreadPoolTaskExecutor for Steady Load

## 1. Why Do You Need a Bounded Thread Pool?

In Spring Batch, a large data import job may read millions of records, transform them, and write to a database or external system. When per-record processing can run concurrently, `TaskExecutor` helps exploit multiple CPUs or overlap I/O waits. However, **adding threads does not guarantee a linear throughput increase**: reading/writing, connection pools, locks, network, and downstream APIs all have limits.

`ThreadPoolTaskExecutor` is Spring Framework's implementation backed by `java.util.concurrent.ThreadPoolExecutor`. It **reuses worker threads** and lets you define pool size, pending task queue capacity, saturation behavior, and application shutdown behavior. For repetitive or long-running Spring Batch workloads, it is usually a far more practical choice than `SimpleAsyncTaskExecutor`, which can spawn a new thread per task.

This lesson belongs to the **Multi-threaded Step** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The goal is not merely getting a pool configured and running, but **keeping throughput steady under load**, guaranteeing thread safety, preserving correct retry/restart behavior, and choosing an architecture matched to real resources.

After studying this lesson, you will be able to:

1. Explain the exact roles of `corePoolSize`, `maxPoolSize`, `queueCapacity`, and rejection policies.
2. Create a bounded `ThreadPoolTaskExecutor` and attach it to a Spring Batch step.
3. Distinguish the concurrency semantics of **Spring Batch 5.x vs. 6.x**.
4. Measure bottlenecks, alert on pool saturation, and choose parameters based on evidence.
5. Preserve data accuracy during task failures, timeouts, retries, or job restarts.

## 2. How Does ThreadPoolTaskExecutor Operate?

Whenever the application submits a `Runnable`/`Callable` to the executor, the pool decides whether to **run immediately, enqueue, add another worker, or reject the task**. The number of tasks actively running in parallel cannot exceed the threads currently allocated by the pool. The queue is only a **waiting area**—it does not make queued tasks execute in parallel.

```mermaid
flowchart LR
    A[Spring Batch submits task] --> P[ThreadPoolTaskExecutor]
    P --> T1[Worker thread 1]
    P --> T2[Worker thread 2]
    P --> T3[Worker thread 3]
    P --> T4[Worker thread 4]
    P --> Q[(Bounded queue)]
    Q -.->|When worker is idle| T1
    Q -.->|When worker is idle| T2
    P -.->|Workers and queue both full| R[Rejection policy]
    T1 --> D[Processor / assigned work]
    T2 --> D
    T3 --> D
    T4 --> D
```

With a fixed pool configuration of **4 threads and a queue of 64 tasks**, at most four tasks can be running in the pool and at most 64 tasks waiting at any given instant (excluding completed tasks or additional Spring Batch coordination). If no thread finishes in time and a 69th task arrives, whether it gets rejected depends on the executor policy. Never mistake a queue of 64 for 64 extra threads.

### 2.1. Core Parameters

| Property | Meaning | Consequence if misconfigured |
| --- | --- | --- |
| `corePoolSize` | Core workers the executor can create to run tasks | Too small causes queuing delays; too large wastes resources |
| `maxPoolSize` | Ceiling on worker threads in the pool | Not guaranteed to be reached in every scenario |
| `queueCapacity` | Maximum tasks queued while workers are busy | Overly large queues increase latency and heap, masking slow downstreams |
| `keepAliveSeconds` | Time idle threads above core wait before reclamation | Controls resource elasticity of a resizable pool |
| `allowCoreThreadTimeOut` | Allows core threads to expire when enabled | Saves idle resources, at the cost of re-creating threads later |
| `threadNamePrefix` | Prefix for worker thread names | Helps read thread dumps and distinguish batch from web threads |
| `RejectedExecutionHandler` | Action when no worker or queue slot remains | Default may fail the step with a rejection error; requires intentional policy |
| Shutdown/await termination | How the container stops the executor and waits for tasks | Does not guarantee job completion or transaction commits |

**A trap in the defaults:** `ThreadPoolTaskExecutor` defaults to `corePoolSize = 1`, a very large `maxPoolSize`, and a very large `queueCapacity`. When the queue practically never fills, the executor keeps a single core worker and queues everything else; therefore, **merely setting `maxPoolSize(16)` without tuning core/queue does not create 16 processing threads**.

### 2.2. Priority Order: Workers vs. Queue

With a positive queue (`LinkedBlockingQueue`), the baseline behavior of `ThreadPoolExecutor` is:

1. If active workers are fewer than `corePoolSize`, spawn a worker to run the task.
2. Once core is reached, attempt to **put the task in the queue**.
3. If the queue is full and active workers are below `maxPoolSize`, spawn an additional worker.
4. If both the pool is at max and the queue is full, invoke `RejectedExecutionHandler`.

With `queueCapacity = 0`, Spring uses direct handoff similar to `SynchronousQueue`, holding no queued tasks; the pool can scale workers up to max faster. This easily causes resource spikes and rejections if load exceeds the ceiling.

Illustrative examples:

| Configuration | Behavior when 20 tasks arrive together and none finish yet |
| --- | --- |
| `core=2, max=8, queue=100` | Roughly 2 tasks run, 18 wait; pool never scales to 8 |
| `core=2, max=8, queue=2` | Up to 8 tasks run, 2 wait; excess tasks are rejected |
| `core=4, max=4, queue=16` | 4 tasks run, 16 wait; keeps worker count steady |
| `core=4, max=4, queue=0` | 4 tasks run; additional tasks are rejected while all workers are busy |

The table assumes no tasks complete before submission finishes and no external throttling intervenes. In reality, submission rate, task duration, and Spring Batch internal limits affect observed active task counts.

## 3. Distinguishing Spring Batch 5.x and 6.x Before Configuring

This is a critical technical distinction to avoid configuring a valid pool while misunderstanding which work runs in parallel.

| Criterion | Spring Batch 5.x | Spring Batch 6.x |
| --- | --- | --- |
| `taskExecutor(...)` on chunk step | Can run **chunks** across different worker threads | Runs `ItemProcessor` on worker threads; reads and writes items **sequentially** on the coordinator thread |
| `ItemReader` | Can be accessed concurrently within the same step; stateful readers must be checked | In the standard 6.x multi-threaded step model, reader is called sequentially |
| `ItemWriter` | Can receive concurrent chunk writes; implementation must be checked | In the standard 6.x multi-threaded step model, writer is called sequentially |
| `ItemProcessor` | Multiple threads may invoke it concurrently | Multiple threads may invoke it concurrently |
| Chunk transaction | Chunk runs on the thread executing the chunk | Processor worker threads **do not automatically inherit** the chunk transaction |
| Legacy concurrency limit | Has `throttleLimit` (traditionally defaulting to 4), **deprecated since 5.0** | Use the new executor API properly; do not rely on legacy `throttleLimit` |
| If whole chunks must run on separate threads | Chunks could already run concurrently in the 5.x model | Consider **local chunking** or partitioning |

In Spring Batch 6.x, if 90% of time is spent in a **sequential writer**, configuring a 32-thread executor will barely raise throughput. The pool only accelerates work actually dispatched to worker threads. If the processor calls an independent blocking API per item, running multiple processors concurrently can improve total runtime.

> **API note:** the primary Java examples below target **Spring Batch 6.x**. For 5.x, `chunk` and certain throttling mechanisms differ; see Section 4.3. Never copy an example from one version to the other without verifying dependencies and APIs.

## 4. Configuring a Steady Pool with Explicit Bounds

Suppose a job reads `InvoiceRow`, transforms it via a processor into `InvoiceRecord`, and writes results via an `ItemWriter`. We start with a **fixed pool of 4 threads**, a **queue of 128 tasks**, and a **chunk size of 50 items**. These are hypothetical numbers to illustrate the methodology; production must benchmark before selecting values.

### 4.1. Declaring ThreadPoolTaskExecutor as a Spring Bean

```java
@Configuration
class InvoiceExecutorConfig {

    @Bean("invoiceBatchExecutor")
    ThreadPoolTaskExecutor invoiceBatchExecutor() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setThreadNamePrefix("invoice-batch-");
        pool.setCorePoolSize(4);
        pool.setMaxPoolSize(4);
        pool.setQueueCapacity(128);
        pool.setKeepAliveSeconds(60);
        pool.setAwaitTerminationSeconds(60);
        return pool;  // Spring manages initialization and destruction
    }
}
```

This is a **fixed pool** because `corePoolSize` equals `maxPoolSize`. The pool reuses threads across tasks and does not scale up extra workers when the queue grows. `setKeepAliveSeconds` mainly applies to threads above core or when core thread timeout is enabled; in this core=max configuration it does not vary worker count with load.

When registered as a Spring bean as shown above, `ThreadPoolTaskExecutor` is initialized by Spring via the bean lifecycle; you do not need to call `initialize()` inside the `@Bean` method. If you instantiate an executor outside the container, you are responsible for calling initialize/shutdown properly.

`setAwaitTerminationSeconds(60)` gives Spring a wait window for the pool to finish during container shutdown; this is **not** a guarantee that every job completes within 60 seconds. Align this with graceful shutdown policies, Batch job stop signals, transaction timeouts, and the termination grace period granted by the platform (e.g., Kubernetes pod termination).

### 4.2. Attaching the Executor to a Spring Batch 6.x Chunk Step

```java
@Configuration
class InvoiceJobConfig {

    @Bean
    Step importInvoices(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<InvoiceRow> reader,
            ItemProcessor<InvoiceRow, InvoiceRecord> processor,
            ItemWriter<InvoiceRecord> writer,
            @Qualifier("invoiceBatchExecutor") ThreadPoolTaskExecutor pool) {

        return new StepBuilder("importInvoices", jobRepository)
                .<InvoiceRow, InvoiceRecord>chunk(50)
                .transactionManager(transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .taskExecutor(pool)
                .build();
    }
}
```

Here:

- `chunk(50)` is the chunk size, **not the thread count**.
- `taskExecutor(pool)` delegates concurrent execution under the Spring Batch 6.x model. `ThreadPoolTaskExecutor` implements `AsyncTaskExecutor`, matching the builder.
- `processor` must be thread-safe: no shared mutable counters, buffers, or non-concurrent `EntityManager`.
- In the standard 6.x step model, reader and writer are called sequentially, yet still require proper transaction, retry, and restart logic.
- This single step still corresponds to **one `StepExecution`**; adding a pool does not automatically create partitions or distributed workers.

Even with 4 fixed workers and a queue of 128, a heavy submission burst can still exceed capacity. Spring may throw `TaskRejectedException`. Treat the configuration above as **a baseline example for benchmarking**—test peak load, inspect full-queue behavior, and monitor rejections before deploying.

### 4.3. When Using Spring Batch 5.x

In Spring Batch 5.x, the same executor can be attached to the step, but the builder accepts the transaction manager inside `chunk`:

```java
return new StepBuilder("importInvoices", jobRepository)
        .<InvoiceRow, InvoiceRecord>chunk(50, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .taskExecutor(pool)
        .build();
```

You must additionally audit multithreaded safety of the **reader, processor, and writer**, since chunks can execute and commit out of order. `@StepScope` does not create a separate bean per worker thread: the scope is bound to `StepExecution`.

In Batch 5.x, `throttleLimit` historically bounded concurrent chunk tasks (defaulting to 4), but the API has been **deprecated since v5.0** and should not be used for new designs. If a pool has 8 workers yet the step only uses around 4 concurrent chunks, inspect both **Batch 5.x throttling** and the pool. The 5.2 docs suggest using custom `RepeatOperations` over a bounded executor when replacing the legacy throttle mechanism; avoid calling deprecated APIs in new code.

## 5. Choosing Fixed Pool or Elastic Pool?

Not every workload suits the same pool shape.

### 5.1. Fixed Pool: Favors Stability

```java
pool.setCorePoolSize(4);
pool.setMaxPoolSize(4);
pool.setQueueCapacity(128);
```

This option is generally easier to operate for long-running batch jobs: at most 4 tasks run in the pool at once, bounding concurrent connections/CPU and reducing surprises under load spikes. If 3 jobs launch concurrently **and each uses its own 4-thread pool**, total load can reach 12 workers; if all three share **a single pool bean**, the shared pool ceiling remains 4 and jobs may wait on one another. Size capacity at the **application-wide** level, not just one step.

### 5.2. Elastic Pool: Absorbs Bounded Bursts

```java
pool.setCorePoolSize(2);
pool.setMaxPoolSize(8);
pool.setQueueCapacity(16);
pool.setKeepAliveSeconds(60);
```

This pool can scale up to 8 threads **after the queue of 16 fills**, then shrink excess threads back toward core when idle. If the queue is set too large, workers may stay at 2 for a long time despite `maxPoolSize=8`. If the API or DB only tolerates 4 concurrent tasks, scaling up to 8 will trigger more timeouts, locks, and retries.

### 5.3. Zero Queue for Direct Handoff

```java
pool.setCorePoolSize(2);
pool.setMaxPoolSize(8);
pool.setQueueCapacity(0);
```

With queue capacity 0, tasks are not held in an internal backlog; the executor scales threads quickly up to max and then rejects if all workers are busy. This fits when a dedicated submission throttler/rate limiter exists, but **easily triggers bursts** if used without careful control.

**Practical decision:** start with a fixed pool and a bounded queue that are easy to measure, and switch to an elastic pool only when real data shows bursty arrivals and downstream resources can absorb the peak.

## 6. When the Queue Fills: Backpressure and Rejection Policy

A thread pool **does not make unbounded load disappear**. When task submission outpaces completion long enough, the queue fills up. The default behavior of the underlying `ThreadPoolExecutor` is `AbortPolicy`; Spring's layer may raise `TaskRejectedException`. That is a signal that the system is **overloaded or misconfigured**—do not try to hide it with an unbounded queue.

Options:

| Policy | Behavior | Risks / conditions |
| --- | --- | --- |
| `AbortPolicy` (default) | Rejects tasks when full | Job may fail; makes overload visible, requires a restart plan |
| `CallerRunsPolicy` | The thread calling `execute` may run the task directly | Slows down the producer, but **changes the executing thread**; inspect Spring Batch transaction/context impact |
| `DiscardPolicy` | Drops tasks silently when full | **Unsuitable** for batch jobs requiring completeness because tasks can be lost |
| `DiscardOldestPolicy` | Drops oldest queued task to make room for new ones | **Unsuitable** if every item must be processed |
| Upstream throttling | Slow submission, split workload, cap concurrent jobs | Requires backlog metrics and throughput-aligned capacity settings |

Never configure `CallerRunsPolicy` just to make `TaskRejectedException` go away. In certain Spring Batch flows, the task will execute on the coordinator thread; assumptions around transactions, MDC, timing, and executor accounting can change. Test on your **exact Batch version** and treat the policy as an architectural decision.

When rejection occurs during task submission, do not assume processor/writer fault-tolerant `retry(...)` will handle it. **Retrying business errors inside a chunk is different from retrying executor submission failures.** Inspect the root-cause exception, preserve metadata for restarts, and address the source load.

### Saturation Flowchart

```mermaid
flowchart TD
    A[Task submitted] --> B{Workers below core?}
    B -->|Yes| C[Create worker to run task]
    B -->|No| D{Queue has space?}
    D -->|Yes| E[Enqueue task]
    D -->|No| F{Workers below max?}
    F -->|Yes| G[Create new worker]
    F -->|No| H[Apply rejection policy]
    C --> I[Task completes]
    E --> I
    G --> I
```

This diagram reflects standard queue-backed pool mechanics; in practice, races between submission/worker completion and shutdown policies also exist.

## 7. Transactions, Thread Safety, and Restart

### 7.1. Processors Should Be Independent of Shared State

Example of a pure processor:

```java
@Bean
ItemProcessor<InvoiceRow, InvoiceRecord> invoiceProcessor() {
    return row -> {
        BigDecimal amount = row.amount().subtract(row.discount());
        return new InvoiceRecord(row.id(), amount);
    };
}
```

If a processor holds a field `int processed = 0` and runs `processed++` from multiple threads, the count can become corrupted. `AtomicLong` can work for **metrics**, but it never replaces business ordering, transaction locks, or restart checkpoints.

Never share a mutable `EntityManager`/`Session` or connection across worker threads. If the processor needs database or HTTP calls, verify client pooling, timeouts, retries, and per-item idempotency.

### 7.2. Batch 6.x: Transactions Do Not Cross to Worker Threads

Spring transactions are bound to threads. In the new multi-threaded step, `ItemProcessor` executes on a worker thread and **does not automatically join the chunk transaction** on the read/write thread. A processor annotated with `@Transactional(propagation = MANDATORY)` can fail if that thread has no active transaction.

Guidelines:

1. Keep the processor **pure** whenever possible, moving database side effects to the writer.
2. If the processor needs its own transaction to read data, use `TransactionTemplate` or `@Transactional` via a Spring proxy with intentional propagation; understand that this transaction is independent of the chunk transaction.
3. For external APIs, set idempotency keys, timeouts, and retry/backoff; a DB rollback will not undo a sent HTTP request.
4. If **an entire chunk** must run and commit independently on a worker thread in Batch 6.x, consider **local chunking** or **partitioning**, and verify the retry/skip semantics specific to that choice.

### 7.3. Batch 5.x: Readers/Writers May Not Be Thread-Safe

A reader holding a cursor/offset or a writer writing to a shared file may not tolerate concurrent calls from multiple chunks. You can synchronize `read()` in some cases with a decorator like `SynchronizedItemStreamReader`, yet synchronizing reads **does not automatically ensure safe restarts** when chunks commit out of order.

Example of a design bug: a chunk containing IDs 201–300 commits before chunk 101–200; if `lastProcessedId=300` is saved and lower IDs are skipped on restart, uncommitted items 101–200 may be lost.

### 7.4. When a Job Fails

Even with a 4-thread pool, one task failing does not mean all other tasks roll back simultaneously. Once chunks have committed or non-transactional side effects have fired, restarts must tolerate reprocessing. Design an **idempotent** writer using unique keys/upserts or business status markers, test timeouts occurring after write but before confirmation, and reconcile actual data.

`JobRepository` persists `StepExecution` metadata, but **does not guarantee exactly-once for all side effects**. Raising concurrency raises the likelihood of hitting race conditions, timeouts, and restart bugs if the design is flawed.

## 8. Monitoring the Pool with Metrics Instead of Guessing from Config Numbers

A pool with `maxPoolSize=8` yet `activeCount=2` for long periods may be bottlenecked by a large queue, Spring Batch's task submission rate, or sequential stages. To pick parameters, measure:

| Group | Suggested metrics | How to interpret |
| --- | --- | --- |
| Pool | `poolSize`, `activeCount` | How many workers exist and are actively processing |
| Queue | `queueSize`, `remainingCapacity` (if bounded) | Whether task backlog is growing |
| Saturation | `TaskRejectedException` count, queue wait time | Whether load exceeds executor intake capacity |
| Batch | Job duration, `readCount`, `writeCount`, `commitCount`, skip/retry counts | Processing speed and data correctness |
| JVM | CPU, heap, GC pauses, thread count | Whether the pool induces resource pressure |
| DB | Active/pending pool connections, query latency, lock waits, deadlocks | Whether downstream DB is bottlenecked |
| API | P95/P99 latency, 429s, timeouts, error rate | Whether rate limits or overload occur |

`ThreadPoolTaskExecutor` exposes instantaneous readings such as `getPoolSize()` and `getActiveCount()` (queue APIs depend on version). Collect them via Micrometer/Spring Boot Actuator or your application metrics system. A simple monitoring probe that avoids exposing business data:

```java
@Component
class BatchPoolProbe {

    private final ThreadPoolTaskExecutor executor;

    BatchPoolProbe(
            @Qualifier("invoiceBatchExecutor") ThreadPoolTaskExecutor executor) {
        this.executor = executor;
    }

    @Scheduled(fixedDelayString = "10000")
    void reportPool() {
        int active = executor.getActiveCount();
        int size = executor.getPoolSize();
        int queue = executor.getThreadPoolExecutor().getQueue().size();
        // Expose these three values as metrics/gauges in your monitoring system.
        // Avoid logging every 10 seconds in production unless needed.
    }
}
```

For this example to run, the app must enable scheduling (`@EnableScheduling`); in production, metrics exporters are preferred over a custom logging task. Never rely on a single `queueSize` snapshot to conclude there is a bottleneck: inspect **trends over time**, active threads, wait times, and throughput.

## 9. Benchmarking and Choosing Pool Size

Basic throughput formulas:

```text
throughput (items/s) = successfully processed items / actual runtime
speedup (N threads) = baseline runtime / runtime with N threads
```

Suppose the same job processes 1,200,000 invoices with identical input and infrastructure. The numbers below are **illustrative figures**, not an official Spring Batch benchmark:

| Pool size | Runtime | Approx. throughput | Speedup |
| ---: | ---: | ---: | ---: |
| 1 | 2,400 s | 500 items/s | 1.00× |
| 2 | 1,350 s | 889 items/s | 1.78× |
| 4 | 780 s | 1,538 items/s | 3.08× |
| 8 | 750 s | 1,600 items/s | 3.20× |
| 16 | 900 s | 1,333 items/s | 2.67× |

Going from 4 to 8 threads increases throughput only slightly; 16 threads runs slower, likely due to DB locks, connection pool limits, GC, or contention. If the target is completing under 15 minutes, the **4-thread** configuration already meets the goal while using fewer resources than 8 or 16 in this example.

### 9.1. Parameter Selection Workflow

1. **Measure baseline** on the same dataset: single-threaded, chunk size, total runtime, unique records, retries/skips, CPU/DB/API, and memory.
2. **Identify what actually parallelizes** per Batch version: in 6.x mainly the processor; in 5.x multiple chunks can run concurrently.
3. **Pick a modest initial cap:** e.g., 2–4 threads, bounded queue; check DB connection pool capacity alongside other jobs/apps.
4. **Scale incrementally:** test 2, 4, and 8 while recording `activeCount`, queue depth, rejections, latency, throughput, job duration, CPU/GC, and DB lock waits.
5. **Change one variable per run:** if testing `queueCapacity` or `chunkSize`, run a dedicated benchmark pass.
6. **Verify correctness:** unique output ID count, retries/skips, post-restart data; high throughput with missing records fails validation.
7. **Select a stable operating point:** leave headroom for traffic spikes, concurrent jobs, and resource caps instead of chasing the highest thread count.

### 9.2. Pool, Chunk, and Downstream Have Different Limits

Suppose `chunkSize=50`, a 4-thread pool, a 10-connection DB pool, and an external API capped at 120 requests/s. `chunkSize` is items per chunk; **never** count it as worker threads. If the API handles 120 req/s, raising the executor from 4 to 32 threads will not push valid throughput past 120 req/s when every item calls that API.

With multiple concurrent jobs, total concurrency must be summed across **different executors**; if jobs share a single executor, they share the pool but may starve each other of capacity. Consider separate quotas/budgets for critical workloads so one import job does not monopolize threads needed by a reconciliation job.

## 10. Real-World Scenario: Syncing 3 Million Invoices Nightly

A company needs to import 3 million invoices within a 90-minute window. The sequential version takes 210 minutes. Profiling shows the processor calls a data-validation service and spends most of its time waiting on the network; the writer takes 15% of the time; the database still has headroom.

Plan:

1. Check Batch version: on Batch 6.x, the processor runs on worker threads while the writer remains sequential. On 5.x, audit reader/writer thread safety when chunks run concurrently.
2. Benchmark with a fixed 4-thread `ThreadPoolTaskExecutor` and bounded queue of 128; measure concurrent API calls and rate limits.
3. Scale up to 8 threads if the API and DB retain headroom; monitor P95 latency, `TaskRejectedException`, DB locks, and RAM/GC.
4. Ensure each invoice has a unique business key and the writer supports upserts; test killing the job after writes complete but before metadata updates.
5. Keep `ThreadPoolTaskExecutor` as a Spring bean for clean lifecycle management; align graceful shutdown with scheduler/Kubernetes termination timeouts.
6. If throughput becomes bounded by sequential reader/writer in Batch 6.x, evaluate **local chunking or ID-range partitioning** rather than blindly inflating pool size.

For financial data, an acceptable decision is an outcome that is **accurate, recoverable, and finishes before the deadline**—never simply "more threads is better."

## 11. Common Configuration Mistakes

| Misconception | Accurate understanding |
| --- | --- |
| "`maxPoolSize(16)` means 16 workers immediately." | The pool prioritizes core workers and the queue; if the queue never fills, it may never grow to max. |
| "Bigger queue makes the job faster." | Queues only hold pending work, raising memory/latency and hiding overload. |
| "`ThreadPoolTaskExecutor` defaults to an 8-thread pool." | Defaults are typically core 1 with a huge queue; configure explicitly. |
| "`chunk(100)` spawns 100 threads." | Chunk size is items per chunk, independent of pool size. |
| "Adding an executor parallelizes reader, processor, and writer in all versions." | Spring Batch 5.x and 6.x have different concurrency semantics. |
| "`CallerRunsPolicy` is always safe under overload." | It can shift task execution back onto the submitting thread; check context/transaction impact. |
| "`TaskRejectedException` is an item error—just keep retrying." | It usually signals pool/queue saturation; blind retries worsen system pressure. |
| "`@StepScope` automatically creates a new bean per worker thread." | Scope is tied to step execution; it does not guarantee one bean per thread. |
| "Having `JobRepository` guarantees no duplicate writes." | Side effects and crashes can cause replays; idempotency is required. |
| "Virtual threads need no load bounds." | Virtual threads reduce thread overhead, not IOPS, API quotas, or connection pools. |

## 12. Self-Check Exercises

**Question 1.** A pool has `core=2`, `max=8`, `queue=100`. Why do you only see two busy workers after submitting 30 heavy tasks?

*Answer:* Once the two core workers exist, the executor prioritizes queuing tasks while queue capacity remains, so it does not spawn additional threads toward max yet.

**Question 2.** Running with `core=max=4`, `queue=64`, the queue frequently fills and `TaskRejectedException` occurs. What is the first step?

*Answer:* Measure submission vs. completion rates, `activeCount`, queue wait time, processor/DB/API bottlenecks, concurrent jobs, and Batch submission semantics. Only increase pool/queue if downstream headroom exists; otherwise, throttle submission or change architecture.

**Question 3.** In Batch 6.x, a processor has a `@Transactional(MANDATORY)` method, and adding a task executor causes a missing-transaction error. Why?

*Answer:* The chunk transaction on the coordinator thread does not automatically propagate to worker threads. If the processor needs a transaction, open one explicitly on purpose or move side effects to the writer.

**Question 4.** A 4-thread pool is configured across three independent jobs, each with its own pool bean of identical config. What is the maximum total workers?

*Answer:* Up to 12 workers across the three pools; if all three jobs share a single pool bean, the **shared pool** ceiling stays 4.

**Question 5.** Why can raising a pool from 8 to 16 make a job slower even when application CPU is not very high?

*Answer:* Bottlenecks can lie in the DB connection pool, lock waits, API quotas, queues, synchronization, or sequential writers. Measure all components rather than diagnosing solely from CPU.

## 13. Operations Checklist

- [ ] Identified Spring Batch 5.x/6.x and which code actually executes in parallel.
- [ ] Explicitly configured `corePoolSize`, `maxPoolSize`, `queueCapacity`, thread prefix, and shutdown.
- [ ] Pool is managed as a Spring bean with metrics on active workers/queue/rejections.
- [ ] Know what happens when the queue fills, avoiding policies that silently drop tasks.
- [ ] Reader/processor/writer satisfy thread safety for the specific version model.
- [ ] Transactions in processor/writer are well understood; side effects have idempotency keys.
- [ ] Tested retries, restarts, shutdowns, and interruptions between commit and metadata updates.
- [ ] Benchmarked CPU, DB pool, API quotas, GC, throughput, and data accuracy under representative load.
- [ ] Total concurrency across jobs/executors stays within resource budgets.
- [ ] Alert thresholds and a runbook exist for pool saturation or job deadline breaches.

## References

- [Spring Batch Reference — Scaling and Parallel Processing (6.x)](https://docs.spring.io/spring-batch/reference/scalability.html): how multi-threaded steps work, transaction notes, and local chunking.
- [Spring Batch Reference — Scaling and Parallel Processing (5.2)](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): chunk-based concurrency, throttling, and 5.x thread-safety notes.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): configuring `TaskExecutor` and `ThreadPoolTaskExecutor`.
- [Spring Framework API — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): core/max, queue, rejection, and lifecycle.
- [Spring Batch 6 API — ChunkOrientedStepBuilder](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/builder/ChunkOrientedStepBuilder.html): `chunk`, `transactionManager`, and `taskExecutor` APIs.

**Takeaway:** `ThreadPoolTaskExecutor` enables Spring Batch to use a **bounded, measurable, and reusable** thread budget. The most stable configuration is not the highest worker count, but the one that finishes the job inside the operational window, keeps data accurate, and recovers cleanly when failures happen.
