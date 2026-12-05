# Limiting Concurrency with Pool Size

## 1. Why Must You Cap Concurrent Tasks?

In **SPRING_BATCH_SCALING_OPERATIONS**, increasing thread count is one way to improve throughput when processing large data. However, a Spring Batch job may simultaneously compete for CPU, memory, database connections, API quotas, and resources shared with other jobs. If you keep spawning threads when processing slows down, the system can shift from "slow" to **overloaded**: connection pools exhaust, lock waits surge, requests time out, retries pile up, and jobs become hard to restart.

**Concurrency** here means the number of tasks executing **simultaneously at one point in time**, not total items/chunks read, total threads ever created, `chunkSize`, or items sitting in a queue. `ThreadPoolTaskExecutor` is the standard way to cap concurrency at the **executor level**.

Example: a pool has 4 workers and 16 queue slots. When 20 tasks arrive together, assuming none have finished yet, 4 tasks are running and 16 tasks are waiting. Only **4 tasks are occupying pool workers**. If another task arrives, the executor must apply its saturation policy.

> **Core point:** `maxPoolSize` caps the number of **worker threads managed by that pool**; it is not an absolute cap on every application request. Caller threads, other pools, multiple JVMs/pods, downstream resources, and Spring Batch's own limits still count.

### Desired Outcomes

After this lesson, you can read `corePoolSize`/`maxPoolSize`/`queueCapacity` configurations; predict when an executor spawns more threads or rejects tasks; configure a bounded fixed pool; understand the differences between Spring Batch 5.x and 6.x; choose concurrency from measurements; and verify retry/restart correctness after scaling up load.

## 2. Four Concepts You Must Not Confuse

| Term | Example | Meaning |
| --- | --- | --- |
| `chunkSize` | `chunk(100)` | Maximum items grouped into one chunk; **not** thread count |
| Pool concurrency | `core=max=4` | At most four workers in **that pool** executing tasks simultaneously |
| Queue capacity | `queueCapacity=16` | At most 16 tasks waiting for a worker, not 16 running tasks |
| Total application concurrency | 3 jobs, each with a pool of 4 | Up to 12 workers if three independent pools, or 4 total if sharing one pool of 4 |

With Spring Batch, you must also distinguish **what task is handed to the executor**: in Spring Batch 5.x, a traditional multi-threaded chunk step can execute chunks across different threads. In Spring Batch 6.x's multi-threaded step model, `ItemProcessor` runs concurrently on worker threads, while a standard step's `ItemReader` and `ItemWriter` are called sequentially on the coordinator thread.

Therefore, "pool 8" in Batch 6.x **does not mean 8 writers writing to the database concurrently**. If the writer is the bottleneck, increasing processor threads will barely push throughput past the writer's ceiling. Consider local chunking or partitioning when you need to distribute reading, processing, and writing together.

## 3. Task-Handling Rules of ThreadPoolTaskExecutor

`ThreadPoolTaskExecutor` wraps Java's `ThreadPoolExecutor` mechanics. With `queueCapacity > 0`, it uses a bounded or very large queue depending on configuration. A new task generally follows these branches:

1. If workers are below `corePoolSize`, the pool creates a worker to process the task.
2. Once core workers are full, the pool tries to **place the task in the queue**.
3. If the queue is full and workers are below `maxPoolSize`, the pool creates an additional worker.
4. If the queue is full and workers are at max, the pool invokes `RejectedExecutionHandler`.

```mermaid
flowchart TD
    A[New task received] --> B{Workers below corePoolSize?}
    B -->|Yes| C[Create worker, run task]
    B -->|No| D{Queue has capacity?}
    D -->|Yes| E[Enqueue task]
    D -->|No| F{Workers below maxPoolSize?}
    F -->|Yes| G[Create additional worker, run task]
    F -->|No| H[Rejection policy]
    C --> I[Complete / worker takes next task]
    G --> I
    E -.->|Wait for idle worker| I
```

**An easy-to-miss consequence:** if you set `corePoolSize=2`, `maxPoolSize=16`, and `queueCapacity=1000`, submitting 30 heavy tasks at once causes the pool to create roughly 2 workers and queue 28 tasks. `maxPoolSize=16` **is never used**, because the queue has not filled up.

### 3.1. Examples of Concurrency Bounds

Assume all tasks are slow, none complete while submitting 20 tasks, and the executor is not further throttled by Spring Batch:

| Core | Max | Queue | Theoretical state after 20 tasks |
| ---: | ---: | ---: | --- |
| 2 | 2 | 18 | 2 running, 18 waiting |
| 2 | 8 | 2 | 8 running, 2 waiting, 10 rejected by default |
| 2 | 8 | 100 | 2 running, 18 waiting, has not scaled to 8 |
| 4 | 4 | 16 | 4 running, 16 waiting |
| 4 | 4 | 0 | 4 running, 16 rejected when all workers are busy |

This table is a **theoretical state simulation**, not a timing guarantee on a live system. Other Step bounds, submission rates, and early worker completions can change what you observe in practice.

With `queueCapacity=0`, the executor uses direct handoff (`SynchronousQueue`) with no internal backlog to hold tasks. This lets workers scale to max faster, yet easily causes rejections if the submitter lacks backpressure.

### 3.2. Three Critical Parameter Settings

| Parameter | Meaning | Note |
| --- | --- | --- |
| `corePoolSize` | Core workers created as tasks arrive | Threads are not always pre-created on bean startup |
| `maxPoolSize` | Ceiling on pool worker threads | Not guaranteed that the pool will reach this ceiling |
| `queueCapacity` | Unstarted tasks allowed to wait | Long queues raise latency and memory; they do not increase concurrency |

`ThreadPoolTaskExecutor` defaults to a small core and a huge queue; changing only `maxPoolSize` without reviewing core/queue can leave the app running nearly sequentially. Therefore, **configuring concurrency limits requires tuning all three parameters**, not just one.

## 4. Configuring a Fixed Pool to Control Load

A straightforward starting strategy for production batch is a **fixed pool**: `corePoolSize = maxPoolSize`. It tells you the maximum number of tasks that can occupy executor workers, letting you measure whether that limit aligns with CPU, connection pools, and API rate limits.

### 4.1. Java Example with Spring Boot / Spring Framework

```java
@Configuration
class BatchConcurrencyConfig {

    @Bean("invoiceProcessorPool")
    ThreadPoolTaskExecutor invoiceProcessorPool() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        executor.setThreadNamePrefix("invoice-batch-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);

        // On overload, fail explicitly instead of silently dropping tasks.
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());

        // Must align with job lifecycle and pod termination timeout.
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(60);

        return executor;
    }
}
```

Spring manages `initialize()`/shutdown for `ThreadPoolTaskExecutor` when the bean participates in the application context lifecycle. Never instantiate a new executor **per item**: doing so defeats worker reuse, wastes resources, and makes pool usage hard to track.

The example configures these limits:

- At most **4 worker threads** executing tasks in the pool.
- At most **16 waiting tasks** in the pool queue.
- If both workers and queue are full, newly submitted tasks may be rejected. `ThreadPoolTaskExecutor` typically surfaces rejections as `TaskRejectedException` per Spring's contract.
- `setWaitForTasksToCompleteOnShutdown(true)` only coordinates shutdown behavior; it does not guarantee a Spring Batch job commits cleanly before the container is killed.

### 4.2. Wiring the Pool into Spring Batch 6.x

Example declaring a data-processing step using Spring Batch 6.x APIs. The `reader`, `processor`, and `writer` beans must be defined for your specific domain:

```java
@Bean
Step importInvoices(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InvoiceRow> reader,
        ItemProcessor<InvoiceRow, InvoiceRecord> processor,
        ItemWriter<InvoiceRecord> writer,
        @Qualifier("invoiceProcessorPool") TaskExecutor taskExecutor) {

    return new StepBuilder("importInvoices", jobRepository)
            .<InvoiceRow, InvoiceRecord>chunk(100)
            .transactionManager(transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(taskExecutor)
            .build();
}
```

In Spring Batch 6.x's standard multi-threaded step, the **processor** can run concurrently across the pool while reads and writes remain sequential. Thus, pool size 4 bounds workers for **this executor**, whereas items being read/written and chunk size have separate semantics. Never infer from the config above that the writer runs four concurrent write transactions.

With processors running on worker threads, Spring transactions on the read/write thread **do not automatically propagate** to worker threads. If a processor relies on `@Transactional(propagation = MANDATORY)`, it can fail due to no active transaction; design explicit transactions or move side effects to the writer.

### 4.3. When Your Project Uses Spring Batch 5.x

Builder syntax differs:

```java
return new StepBuilder("importInvoices", jobRepository)
        .<InvoiceRow, InvoiceRecord>chunk(100, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .taskExecutor(taskExecutor)
        .build();
```

In Batch 5.x, multiple chunks can execute and commit concurrently on worker threads. You must therefore verify thread safety of **reader, processor, writer**, and how restart state is persisted.

Another Batch 5.x limit is **`throttleLimit`** in the legacy chunk repeat mechanism (historically defaulting to 4). This API has been **deprecated since Spring Batch 5.0** and should not be used in new code. If a pool has 8 workers yet only 4 chunks run concurrently, inspect both the 5.x throttle limit and other system bounds. Batch 5.2 docs cover custom `RepeatOperations` over a bounded executor when fine-grained control is needed.

> **Do not treat `poolSize=N` as a promise that the step always uses N workers.** The step must actually submit enough independent work without being gated earlier by sequential stages, throttling, or downstream limits.

## 5. What Does Pool Size Limit, and What Does It Not Limit?

### 5.1. Internal Limits of a Single Executor

If `core=max=4`, one `ThreadPoolTaskExecutor` will not allocate more than four worker threads for tasks **it manages**. `activeCount` reports workers actively executing at the moment of observation; `poolSize` reports workers currently created in the pool.

However, if `CallerRunsPolicy` is used when the queue fills, **the thread calling `execute(...)` may run the task itself**, causing business work to run outside the pool's four workers. Thus total threads performing work can **exceed `maxPoolSize`**, even though the pool stays within its ceiling. If you strictly require "no more than four concurrent API requests," add a semaphore, rate limiter, or quota check right at the API boundary.

### 5.2. Multiple Executors in the Same Application

Three concurrent jobs can be configured as:

- Job A has pool 4, Job B has pool 4, Job C has pool 4: total **can reach 12 workers** across three independent pools.
- Three jobs share **a single pool of 4**: the shared pool still caps at 4 workers, though a long-running job can monopolize workers and starve others.

To enforce an application-wide ceiling, you can share a centrally managed executor or add admission control. A shared pool simplifies resource budgeting, but requires checking **fairness**: a job flooding short tasks can fill the queue and delay critical jobs.

### 5.3. Multiple Pods or JVMs

If the same app runs 6 pods, each with a pool of 4, there can be **24 worker threads** cluster-wide (6 × 4). You cannot cite `maxPoolSize=4` in one pod to claim the cluster makes at most 4 concurrent requests.

System-wide limits must align with load sources and shared layers: DB max connections, Kafka partitions, broker consumers, API quotas, or distributed rate limiters. When autoscaling adds pods, total concurrency budget grows unless cluster-level throttling exists.

### 5.4. Downstream Bottlenecks

Suppose a pool has 16 workers, but an API only allows 5 concurrent requests. Even though the executor can fire 16 requests, the API may return 429s, refuse connections, or spike latency. Here, the right cap at **the API boundary** might be 5 or lower to leave headroom; enlarging the pool will not increase valid throughput.

A practical mental model:

```text
Effective concurrency <= available tasks to run
Effective concurrency <= executor / step execution limit
Actual throughput     <= capacity of reader, processor, writer, and downstream bottlenecks
```

This is a **qualitative design relationship**, not an exact throughput formula. A thread-bounding pool controls only one layer in the pipeline.

## 6. Fixed Pool, Elastic Pool, and Queue: Which to Choose?

| Strategy | Example | Benefits | Trade-offs |
| --- | --- | --- | --- |
| Fixed pool | `core=4, max=4, queue=16` | Predictable worker ceiling, steady for scheduled batch | Under sudden spikes, tasks wait or get rejected |
| Elastic pool | `core=2, max=8, queue=16` | Can absorb bursty load | Only adds threads once queue fills; risk of resource spikes |
| Direct handoff | `core=2, max=8, queue=0` | No task waiting backlog in queue | Easily rejects or bursts workers on simultaneous arrivals |
| Huge queue | `core=2, max=8, queue=100000` | Reduces rejections during short bursts | Masks backlog, inflates memory and latency; may stick at 2 threads |

For Spring Batch workloads with clear run windows and stable downstream capacity, **fixed pool + bounded queue** is usually the easiest starting point to observe. Switch to an elastic pool only when data proves extra workers are utilized effectively without breaching shared limits.

Never arbitrarily set `queueCapacity` to total item count. The queue holds **tasks**, which do not necessarily map one-to-one to items across Batch versions; moreover, Spring Batch may have internal buffering. Monitor heap, latency, and actual queued tasks to choose a sensible queue size.

## 7. When the Pool Fills: Rejection and Backpressure

Submission outpacing processing long enough will fill the queue. This is a **high-load state that must be managed**, not just a technical exception.

| Policy | Behavior when queue and pool are full | Safe for completeness-critical batch? |
| --- | --- | --- |
| `AbortPolicy` | Rejects task, throws error | Usable if controlled job failure and clean restart are acceptable |
| `CallerRunsPolicy` | Submitting thread runs the task | Creates backpressure, but must test thread/transaction/call path |
| `DiscardPolicy` | Drops task | **Avoid**: risk of silent work loss |
| `DiscardOldestPolicy` | Drops oldest waiting task | **Avoid** when every item must be processed |
| Upstream throttling | Pause/slow submission or cap running jobs | Helpful when work admission controls exist |

**Use extreme caution with `CallerRunsPolicy` in Batch:** tasks can run on the thread calling the executor, affecting transaction context, tracking, and actual concurrency. This policy is not equivalent to a hard end-to-end bounded queue.

**`TaskRejectedException` is not an `ItemProcessor` data error.** It can happen right at task submission before chunk retry/skip ever sees it. Never configure unbounded retries for rejection errors—it keeps hammering a saturated executor. Classify errors by layer, preserve job metadata, and tune capacity/admission or restart after resolving the bottleneck.

### When Is a Queue Helpful?

A small queue can absorb a **short burst** when average processing speed still exceeds average arrival speed. However, if continuous submission constantly exceeds completion rate, no finite queue can protect the system indefinitely. You must reduce intake, increase actual processing capacity, or change the architecture.

## 8. Deriving Concurrency from Business Needs

Setting pool size to "CPU count × 2" without measuring is rarely accurate. Start from **SLAs**, average task latency, sequential pipeline segments, and downstream quotas.

### 8.1. CPU-Bound Workloads

If the processor executes heavy CPU transformations, test a pool near the CPU cores **actually allocated** to the container, then measure. Going far beyond core count mostly adds context switching; when sharing nodes with web apps, schedulers, and other jobs, reserve headroom.

### 8.2. I/O-Bound Workloads

If the processor mostly waits on HTTP or databases, multiple workers can hide wait latency. An estimation rule from **Little's law** under relatively steady state:

```text
Required concurrency ≈ target throughput × average processing time per task
Example: 100 items/s × 0.06s I/O wait processing ≈ 6 concurrent tasks
```

This is an **initial estimate** when each item maps to an independent processing task, not a guaranteed formula. P95/P99 tail latency, retries, bursts, reader/writer bottlenecks, and target systems can push real needs far from the average.

If an API permits only 5 concurrent requests while the formula calls for 6, optimize the API, cut latency, batch/cache calls, or adjust the target; inflating the pool to 20 will not remove that quota.

### 8.3. Tuning by Real Bottleneck

| Benchmark observation | Hypothesis to verify | Appropriate action |
| --- | --- | --- |
| CPU near 100%, `activeCount` at max | Processor CPU-bound or CPU contention | Do not inflate pool endlessly; optimize algorithm or allocate CPU |
| Low CPU, `activeCount` at max, threads waiting on HTTP | Heavy blocking I/O | Try bounded pool increase if downstream still has quota |
| Queue stays deep, sequential writer in Batch 6.x | Writer bottleneck | Optimize batch writes, local chunking, or partitioning |
| DB pending connections and lock waits rise | DB saturated | Lower concurrency, optimize SQL/indexes, inspect pool |
| Queue near zero, `activeCount` always low | Insufficient submitted work or throttling active | Verify which stage truly runs concurrently and check Batch limits |
| `TaskRejectedException` increases | Pool/queue saturated | Throttle submission, monitor, and plan restarts |
| Adding workers lowers throughput | Overhead, locks, GC, API throttling | Compare metrics and revert to the efficient concurrency level |

## 9. Sample Benchmark: Finding the Sweet Spot

Suppose the same job processes **240,000 items** on identical infrastructure and equivalent data. The numbers below are **illustrative only**, not an official benchmark:

| Pool size | Duration | Approx. throughput | Speedup vs. 1 worker |
| ---: | ---: | ---: | ---: |
| 1 | 960 s | 250 items/s | 1.00× |
| 2 | 525 s | 457 items/s | 1.83× |
| 4 | 298 s | 805 items/s | 3.22× |
| 8 | 280 s | 857 items/s | 3.43× |
| 16 | 330 s | 727 items/s | 2.91× |

Increasing the pool from 4 to 8 shaves only 18 seconds; 16 is actually slower. If the requirement is finishing within **5 minutes**, pool 4 hits 298 seconds while likely consuming less CPU and fewer DB connections than pool 8. Still verify run-to-run variance and data accuracy before deciding.

### Repeatable Measurement Process

1. **Baseline** with one worker: record duration, `readCount`, `writeCount`, `filterCount`, `skipCount`, distinct target items, CPU, RAM/GC, DB, and API latency.
2. **Keep input/logic constant** across runs; if DB caching or data shifts, document the effect.
3. **Change one variable at a time**: pool 2, 4, 8; hold queue, chunk, transaction, and other limits steady when testing pool impact.
4. Record `activeCount`, `poolSize`, queue depth, rejected tasks, p95 latency, connection usage, and lock waits.
5. Also test **multiple concurrent jobs**, because a pool safe for one job can overload the node when the scheduler triggers two jobs together.
6. Test mid-commit faults, retry/restart, timeouts, and shutdown; reconcile **distinct** items after rerun.
7. Pick a steady operating point with resource headroom, not just the fastest single peak run.

## 10. Monitoring: Is the Pool Actually Reaching Its Limit?

`ThreadPoolTaskExecutor` exposes runtime metrics through APIs like `getPoolSize()`, `getActiveCount()`, and the underlying `ThreadPoolExecutor`. Export them as Micrometer/Actuator gauges or to an equivalent metrics system.

```java
@Component
class BatchPoolMetrics {

    private final ThreadPoolTaskExecutor pool;

    BatchPoolMetrics(
            @Qualifier("invoiceProcessorPool") ThreadPoolTaskExecutor pool) {
        this.pool = pool;
    }

    PoolSnapshot snapshot() {
        ThreadPoolExecutor delegate = pool.getThreadPoolExecutor();

        return new PoolSnapshot(
                pool.getPoolSize(),
                pool.getActiveCount(),
                delegate.getQueue().size(),
                delegate.getQueue().remainingCapacity());
    }

    record PoolSnapshot(int poolSize, int activeCount,
                        int queueDepth, int queueFree) {}
}
```

Measuring over time is far more meaningful than a single snapshot. When `activeCount == poolSize == maxPoolSize` stays high and the queue is frequently nearly full, the executor shows signs of saturation. However, with an elastic pool, `activeCount == poolSize == corePoolSize` does **not** prove max is reached; check queue depth and scaling policy.

Alert on indicators such as:

- Sustained high `active/max` ratio with continuously rising `queueDepth`.
- Any `TaskRejectedException` or non-zero rejected task count.
- Job duration breaching SLA, unusual retry/skip spikes, `writeCount` mismatching business output.
- Rising DB pool pending connections, API rate limiting, thread count, or GC per job.
- Incomplete shutdowns or job restarts failing to recover cleanly.

Avoid treating queue length as the sole signal: a queue of 0 with `SynchronousQueue` shows zero backlog yet can still reject heavily.

## 11. Thread Safety, Transactions, and Restart When Bounding the Pool

Limiting concurrency reduces pressure, yet **never makes a non-thread-safe component thread-safe**. In Spring Batch 5.x, chunks can read/write concurrently, so cursor readers, file writers, or mutable collections must be audited. In Spring Batch 6.x, the processor directly requires thread safety during parallel execution.

Example of a racy processor:

```java
class UnsafeProcessor implements ItemProcessor<InputRow, OutputRow> {

    private int nextSequence = 0;

    @Override
    public OutputRow process(InputRow input) {
        int sequence = ++nextSequence; // Non-atomic across multiple threads
        return new OutputRow(input.id(), sequence);
    }
}
```

Replacing `int` with `AtomicInteger` only fixes **counter update contention**; it does not produce valid business ordering or stable restart checkpoints. Ideally, keep processors stateless or maintain strictly isolated, synchronized state.

Failure-handling principles:

- **Never infer commit order from task completion order.** In Batch 5.x, a higher-ID chunk can commit before a lower-ID chunk; a `lastProcessedId` checkpoint can drop items on restart.
- **Set transaction boundaries accurately.** In Batch 6.x, processors on worker threads do not automatically join the chunk transaction; if performing side effects outside the writer, decide explicit transaction and idempotency rules.
- **Never mix business-error retries with executor-saturation retries.** Task rejection happens at submission, distinct from data validation errors inside the processor.
- **Design an idempotent writer** with unique keys/upserts or business statuses. `JobRepository` supports restart metadata, but does not guarantee exactly-once for non-transactional HTTP/file operations.
- **Test shutdown and restart** while the queue holds tasks, tasks are in flight, and some chunks have committed. The executor waiting for tasks on shutdown is not equivalent to the whole step committing or being marked `COMPLETED`.

## 12. Real-World Scenario: Processing 1.8 Million Invoices

A batch job must process **1,800,000 invoices in 60 minutes**, requiring a minimum target throughput of **500 items/second**. The processor calls a validation API averaging **20 ms/item**; the writer writes to PostgreSQL.

1. Rough initial estimate: around **10 concurrent processor tasks** (`500 × 0.02 = 10`), assuming every item hits the API with no other bottlenecks.
2. However, the target system allows only **8 concurrent requests**. Setting a pool of 10 or 16 without limiting the API can trigger 429s/timeouts. Request higher quota, batch calls, cache, or cut latency to hit the SLA.
3. Build a PoC with pool `core=max=4`, queue 16. Measure throughput, p95 API latency, queue depth, and correctness.
4. Test pool 6 then 8 once quota/throttling allows. Watch DB connections, writer latency, and lock waits; if the writer becomes the bottleneck, adding processor threads stops helping.
5. If running **4 pods**, pool 8 per pod can produce up to 32 processor workers cluster-wide; calculate API limits **system-wide**, not per pod.
6. Kill a pod after the writer commits but before the job records confirmation; after restart, verify **1,800,000 distinct output IDs**, not merely submitted task/message counts.

If 500 items/s cannot be met under current API quotas, the right fix is renegotiating downstream contracts or changing the processing architecture—not endlessly raising pool size and driving up retries.

## 13. Common Misconceptions

| Claim | Assessment |
| --- | --- |
| "`maxPoolSize=16` means 16 workers are always running." | False; the pool only scales when tasks, queue saturation, and core/max permit. |
| "`core=2, max=16, queue=1000` definitely runs 16 tasks concurrently." | False; tasks can sit in the queue with only 2 workers active. |
| "`queueCapacity=100` means 100 extra threads." | False; 100 tasks only **wait**, they do not execute. |
| "`chunk(100)` means 100 concurrent items." | False; chunk size differs from pool size; concurrency depends on version and executor. |
| "`CallerRunsPolicy` still keeps total concurrency below max." | False; submitting threads can execute tasks outside the pool. |
| "Pool 4 per pod means at most 4 concurrent requests system-wide." | False across multiple pods/pools. |
| "Lowering `maxPoolSize` suffices to stay under API rate limits." | Insufficient with multiple pools/pods and retries; enforce quotas at the API boundary. |
| "Thread pools guarantee restartability and exactly-once." | False; checkpoints, transactions, and idempotent writers are still required. |
| "If the queue isn't full, the system isn't bottlenecked." | False; a zero-capacity queue can reject, and reader/writer or downstreams may already be saturated. |

## 14. Self-Check

**Question 1.** A pool has `core=2`, `max=8`, `queue=20`, and 12 slow tasks arrive immediately. How many workers will be created before the queue fills?

*Suggested answer:* Normally the pool creates 2 core workers and puts the remaining 10 tasks in the queue; it does not scale toward 8 yet because the queue still has capacity.

**Question 2.** A pool is configured `core=max=4`, but three independent instances exist. What is the maximum concurrent tasks those pools can run system-wide?

*Suggested answer:* Up to 12 worker tasks if all three instances have load; still account for tasks running outside pools and downstream limits.

**Question 3.** In Spring Batch 5.x, a pool has 12 workers, yet the step runs only 4 chunks concurrently. What should you inspect besides the pool?

*Suggested answer:* The 5.x `throttleLimit` (traditionally defaulting to 4), submission rate, reader/writer, and other resource pools. The throttle API has been deprecated since 5.0.

**Question 4.** When does a queue of 0 make sense?

*Suggested answer:* When explicit upstream throttling exists, you want to avoid queued backlogs in the pool, you handle rejections properly, and you have headroom to scale up to max.

**Question 5.** Is an 8-worker pool already optimal for an API with a 5-concurrent-request quota?

*Suggested answer:* No. Bound concurrency right at the API call site while accounting for all pools/pods, wait times, rate limits, and target throughput.

## 15. Pre-Production Checklist

- [ ] Identified Spring Batch version and which code actually executes concurrently.
- [ ] Explicitly configured `corePoolSize`, `maxPoolSize`, `queueCapacity`, thread prefix, and rejection policy.
- [ ] Estimated total concurrency across jobs, executors, JVMs/pods, and upstream APIs.
- [ ] Bounded downstream resources: DB connections, API concurrency/rate limits, brokers, and file handles.
- [ ] Metrics cover active workers, queue depth, rejected tasks, throughput, p95 latency, CPU/GC, and DB pool.
- [ ] Backpressure or saturation policy is defined; never drop tasks silently.
- [ ] Processor/reader/writer are thread-safe per the exact Batch version.
- [ ] Clear transactions and checkpoints; tested retry/restart during mid-commit failures.
- [ ] Reconciled distinct items, not just `readCount` and `writeCount`.
- [ ] Picked a pool size meeting the SLA with headroom; load-tested multiple concurrent jobs and pods.

## References

- [Spring Batch Reference — Scaling and Parallel Processing (6.x)](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, resource limits, and local chunking.
- [Spring Batch Reference — Scaling and Parallel Processing (5.2)](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): chunk concurrency, throttle limits, and thread-safety notes.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor` and pool/queue configuration.
- [Spring Framework API — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): pool/queue settings, saturation, metrics, and lifecycle.
- [Java Platform — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): core/queue/max rules and rejected execution.
- [Spring Batch 5.2 API — TaskExecutorRepeatTemplate](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/repeat/support/TaskExecutorRepeatTemplate.html): meaning of the 5.x throttle limit.

**Takeaway:** Limiting concurrency via pool size establishes **an explicit worker budget**, yet you must still factor in queues, rejections, Spring Batch bounds, and total instance load. A good configuration hits target throughput within resource bounds, behaves cleanly under overload, and recovers accurately after failures.
