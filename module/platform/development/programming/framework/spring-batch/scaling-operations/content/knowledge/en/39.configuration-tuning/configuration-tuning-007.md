# Tuning Queue Capacity When Scaling Spring Batch

## 1. How does queue capacity affect a batch job?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large workloads using multi-threaded steps, parallel steps, partitioning, and distributed models. As concurrent task execution grows, a critical decision is **how much work is allowed to wait in a queue** before the system must slow down intake or reject tasks.

**Queue capacity** limits the number of **waiting tasks** inside a queue-backed executor. It differs from active executing threads, created partitions, items in a chunk, and queued broker messages. If the queue is too large, the system accepts more work than it can finish, increasing wait time and memory usage. If the queue is too small, short load bursts trigger frequent task rejections even when a modest buffer would have sufficed.

Lesson objectives:

- Understand the relationship among **core pool size**, **max pool size**, **queue capacity**, and full-executor policies.
- Choose a queue capacity aligned with real concurrency, RAM, the JDBC connection pool, and downstream systems.
- Distinguish executor queues from message broker queues and partition counts in Spring Batch.
- Observe queue depth, wait times, throughput, and saturation signals to tune on solid evidence.
- Test backpressure, overload failures, and restarts while guaranteeing data correctness.

## 2. Queue mechanics in ThreadPoolTaskExecutor

A common choice in Spring Batch is Spring Framework's **ThreadPoolTaskExecutor**. This executor relies on Java's thread pool mechanics. When a new task arrives, the basic thread pool dispatch order is:

1. If current workers are fewer than **corePoolSize**, spawn a new worker to run the task.
2. Once core workers are full, attempt to enqueue the task.
3. If the queue is full, attempt to spawn additional workers up to **maxPoolSize**.
4. If no more workers can be spawned and the queue is also full, invoke **RejectedExecutionHandler**.

This order is crucial: **available queue space is usually filled before the executor scales from `corePoolSize` up to `maxPoolSize`**. Consequently, setting a large `maxPoolSize` does not guarantee the executor will eagerly spawn more threads. The larger the queue, the later scaling beyond core occurs.

~~~mermaid
flowchart TD
    A[New task] --> B{Workers < core?}
    B -->|Yes| C[Spawn worker, run task]
    B -->|No| D{Queue has space?}
    D -->|Yes| E[Enqueue task]
    D -->|No| F{Workers < max?}
    F -->|Yes| G[Spawn extra worker]
    F -->|No| H[Apply rejection policy]
~~~

### 2.1. Resource usage order example

Suppose an executor has **corePoolSize = 4**, **maxPoolSize = 8**, and **queueCapacity = 16**. If 25 tasks arrive nearly simultaneously before any finishes:

| Task batch | How the executor handles it |
|---|---|
| 1–4 | Spawns four core workers to execute them |
| 5–20 | Places 16 tasks into the queue |
| 21–24 | Spawns four additional workers because the queue is full |
| 25 | Applies the rejection policy because both pool and queue hit capacity |

This is an idealized illustration to clarify the rule; in practice tasks finish while others arrive, so instantaneous observations can differ.

### 2.2. Queue capacity of zero, positive, or very large

In `ThreadPoolTaskExecutor`, a positive `queueCapacity` creates a bounded **LinkedBlockingQueue**. A value of **0** uses a **SynchronousQueue**, meaning zero waiting tasks are buffered; each task must hand off directly to an idle worker or trigger spawning a new worker if capacity remains. Use 0 deliberately rather than treating it as a default throughput booster.

| Configuration | Primary behavior | Trade-off |
|---|---|---|
| queueCapacity = 0 | No task buffering in queue; scales workers from core to max sooner | Easily hits max and rejections on bursty arrivals |
| Small bounded queue | Absorbs moderate bursts; spawns extra workers when full | Must be tuned to processing speed and downstream limits |
| Large queue | Accepts many queued tasks, cutting short-term rejections | Inflates wait times, memory, and risk of hiding overload |
| Unbounded or oversized queue vs. load | Tasks accumulate indefinitely | `maxPoolSize` rarely activates until backlog is huge |

**Do not confuse capacity with data volume.** `queueCapacity = 16` means holding at most 16 waiting **Runnables/tasks** in that executor. Each task can reference multiple objects, buffers, or processing state. Actual items resident in memory depend on how readers, processors, writers, and task scheduling operate.

## 3. Queues across Spring Batch scaling architectures

Depending on the scaling model, queues sit in different places with separate limits:

| Architecture | Queue to observe | Key distinction |
|---|---|---|
| **Multi-threaded step** | Queue of `TaskExecutor` receiving chunk/repeat tasks | Actual concurrent threads may still be bounded by Step settings, Spring Batch version, and reader/writer capability |
| **Parallel steps** | Queue of executor running concurrent flows/steps | Each step may own a separate pool; sum total tasks and connections |
| **Local partitioning** | Queue of executor running worker `StepExecution`s | `gridSize` is the partition split count, not active running partitions |
| **Remote partitioning** | Broker/queue between manager and workers, plus each worker's executor | Monitor consumer concurrency, prefetch, in-flight work, and total connections across JVMs |
| **Remote chunking** | Broker backlog, in-flight messages, worker concurrency | Local executor `queueCapacity` does not directly cap broker message accumulation |

For instance, a manager creates 100 partitions with an 8-worker executor and queue capacity 16. That does not mean all 100 partitions run simultaneously. Task submission, queuing, and rejection behavior depend on the manager's partition handler implementation. Measure **active workers**, **queued task count**, and **`StepExecution` states**, not merely partition counts.

Some Spring Batch versions enforce step-level concurrency throttling alongside `TaskExecutor` limits; throttling APIs also vary across releases. Before explaining why 8 configured threads only keep 4 busy, inspect the exact **Spring Batch version** and the Step's task-submission mechanics.

## 4. Queues do not create extra processing capacity

A queue merely **shifts excess work into wait time**. Whenever arrival rate exceeds sustainable completion rate, backlog grows until arrivals slow, workers get faster, or admission control intervenes.

Let:

- **λ (lambda):** tasks submitted per second.
- **μ (mu):** tasks completed per second under current system conditions.
- **Q:** maximum waiting tasks in the queue.
- **Wq:** time a task waits in the queue.

During a temporary burst where λ exceeds μ, backlog grows roughly as:

~~~text
Additional backlog ≈ (λ - μ) × burst duration

Queue capacity needed for burst
    ≈ max(0, (λ - μ) × burst duration)
       + reasonable safety margin
~~~

For example, the system sustains 20 tasks/second while a 2-second burst submits 35 tasks/second. Without changing worker throughput, excess work generated is roughly **30 tasks**. A queue capacity of 32 buffers most of that burst in this simple model. However, the executor may spawn extra workers once the queue fills and task durations vary, so this math only narrows down values to benchmark.

In steady state, Little's law expresses the average relationship between waiting tasks and wait time:

~~~text
Lq = effective λ × Wq

Lq: average queued tasks
effective λ: throughput of tasks leaving the queue in steady state
Wq: average queue wait time per task
~~~

If average backlog is 40 tasks and actual throughput is 20 tasks/second, average wait time is roughly 2 seconds when steady-state assumptions hold. A larger queue capacity will not make those 2 seconds vanish; it simply allows even more tasks to wait longer.

### 4.1. Memory and latency

Estimating heap impact:

~~~text
RAM used by queue ≈ waiting tasks × memory retained per task
                     + queue data-structure overhead
~~~

You cannot substitute `chunkSize × itemSize` for memory retained per task in every implementation. Sometimes a task has not read items yet; other times it holds pre-loaded data or closures referencing large objects. Use heap profiles/GC metrics and live queued task counts to measure.

Large queues also hide "silent" latency: task submission succeeds immediately while execution starts much later. If timeouts only measure from execution start, standard metrics miss queue wait time. Measure both **queue wait time** and **execution time**.

## 5. Choosing values from the real bottleneck

Before growing queue capacity, determine what limits consumption rate:

| Bottleneck | Symptoms | Approach |
|---|---|---|
| CPU | Sustained high CPU, many runnable threads, adding workers yields no throughput gain | Cap workers to CPU quota; size queue only for brief bursts |
| Heap/GC | Queue grows alongside heap, GC pauses climb, OOM risk | Shrink queue, cut per-task/chunk retention, check object retention |
| JDBC pool | Active connections near max, pending/timeouts climb | Cap concurrent transactions, shorten connection hold time, check DB before growing pool |
| Database | High DB CPU/IO/lock waits, rising rollbacks | Tune SQL/transactions and lower write pressure; big queues cannot fix a slow DB |
| API/broker | HTTP 429/timeouts, growing lag and retries | Apply rate limits, controlled backoff, right-sized consumer concurrency/prefetch |
| File I/O | High disk latency, I/O wait, and open handles | Adjust read/write pacing, batch sizes, I/O resources, and handle cleanup |

An executor sharing a datasource with `JobRepository` must leave connection headroom for metadata and job control. Across multiple instances, database capacity must handle the **sum** of connections and concurrency, not just one executor. If a writer causes long transactions, raising `maxPoolSize` from 8 to 32 and queue capacity from 16 to 1000 adds waiting, locks, and retries, slowing the batch job down.

### Initial sizing steps

1. Define target throughput, burst arrival rates, and real downstream concurrency tolerance.
2. Set `corePoolSize` and `maxPoolSize` for CPU, database, heap, and workload; never pick arbitrary maxes expecting the queue to regulate everything.
3. Test a few bounded queue sizes small enough to keep wait times measurable while buffering normal bursts.
4. Decide the full-queue policy: slow down, reject, bounded retry, or throttle producers.
5. Benchmark on representative data and infrastructure; pick the size meeting throughput **as well as** latency, memory, and restartability.

## 6. Spring Batch configuration example

The example uses **`ThreadPoolTaskExecutor`** with 4 core workers, max 8 workers, and max 16 queued tasks. The Step uses chunk-oriented processing in Spring Batch 5.x style. Reader and writer in this example must be implemented safely for concurrent multi-threaded calls.

~~~java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class BatchQueueTuningConfig {

    @Bean("batchChunkExecutor")
    ThreadPoolTaskExecutor batchChunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(16);
        executor.setKeepAliveSeconds(30);
        executor.setThreadNamePrefix("batch-chunk-");

        // Apply backpressure on the submitting thread when pool and queue are full.
        // Carefully evaluate impact on Step and shutdown behavior.
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.CallerRunsPolicy()
        );
        return executor;
    }

    @Bean
    Step tunedImportStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<String> threadSafeReader,
            ItemProcessor<String, String> processor,
            ItemWriter<String> threadSafeWriter,
            @Qualifier("batchChunkExecutor")
            ThreadPoolTaskExecutor batchChunkExecutor) {

        return new StepBuilder("tunedImportStep", jobRepository)
            .<String, String>chunk(200, transactionManager)
            .reader(threadSafeReader)
            .processor(processor)
            .writer(threadSafeWriter)
            .taskExecutor(batchChunkExecutor)
            .build();
    }
}
~~~

**Why `CallerRunsPolicy`?** When both pool and queue are full, this policy forces the submitting thread to execute the task itself, slowing submission rate. It provides **local** backpressure; it does not globally throttle message rates from brokers or across multiple instances. When the executor is shut down, this policy may skip running rejected tasks. Test exact job stop and restart behavior on your framework version.

If overload must surface as an explicit error so an orchestrator can retry, consider **`AbortPolicy`** (throws `RejectedExecutionException`) paired with error handling at the right layer. However, inside a Spring Batch `Step`, rejections can mark the Step **`FAILED`**; never flip policies casually in production. Both policies require thorough testing.

**Special note on `ItemReader`:** cursor-based stateful readers are not thread-safe. Adding `@StepScope` does not create a separate reader per thread within the same `StepExecution`. Use a concurrency-safe reader, synchronize where appropriate, or partition data into independent `StepExecution`s/readers. For writers, verify transactions, write ordering, and idempotency before raising concurrency.

### 6.1. What queue capacity does NOT control

- **Chunk size:** `chunk(200)` sets items processed per chunk/transaction here; `queueCapacity(16)` counts waiting tasks, not 16 × 200 items.
- **Grid size:** partition count cannot be inferred from queue capacity.
- **Actual running workers:** beyond core/max, this depends on Step scheduling mechanics and whether tasks arrive fast enough.
- **JDBC connection pool:** the executor has no awareness of datasource connection limits; budget database capacity separately.
- **Broker backlog:** a local queue does not cap external message queues or how many jobs a scheduler launches.

## 7. Measuring queues before and after tuning

Export metrics on the same timeline to connect cause and effect. On an initialized `ThreadPoolTaskExecutor`, basic metrics can be read from its underlying `ThreadPoolExecutor`:

~~~java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

// Invoke once the Spring bean has been initialized.
ThreadPoolExecutor pool = batchChunkExecutor.getThreadPoolExecutor();
int active = pool.getActiveCount();
int poolSize = pool.getPoolSize();
int queued = pool.getQueue().size();
int remaining = pool.getQueue().remainingCapacity();
long completed = pool.getCompletedTaskCount();
~~~

This snippet is for **observation**—never put it in a per-item hot loop. Export metrics via Micrometer/Actuator or your existing metrics stack. Alongside pool gauges, measure:

| Metric | Question to answer |
|---|---|
| Executor active / pool size / max | Are workers running at full capacity? |
| Queue depth / capacity / remaining | Is backlog climbing steadily or draining after each burst? |
| Queue wait p50/p95/p99 | How long does a task wait from submission to execution start? |
| Task execution duration | Are tasks slow from processing or just from waiting? |
| Rejections or `CallerRuns` count | How often are limits hit? Is the producer being throttled? |
| Item throughput, chunk duration, commits/rollbacks | How fast and accurately does the batch complete data? |
| Heap/GC, CPU, JDBC active/pending, DB locks/IO | Does the bottleneck sit in the executor or downstream? |

**Note:** queue wait and `CallerRuns`/rejection counts often need extra instrumentation at submission/execution sites. They are not automatically exposed in every Actuator or Spring Batch version. `completedTaskCount` is also not equivalent to successful items or committed chunks.

Correlating metric series together:

- Queue grows while pool stays at **core**, CPU/DB have spare headroom, max not reached: queue may be too big and delaying worker scaling.
- Queue full, active near **max**, DB pending/lock waits climbing: downstream is overloaded; growing the queue only lengthens wait times.
- Queue nearly empty, active low, yet throughput is poor: inspect how the Step submits tasks, reader, queries, or I/O times; raising capacity will not help.
- Queue fills briefly during bursts, then drains cleanly back to 0 with zero data errors: a small bounded buffer may fit well.
- Queue and heap climb steadily over time while p99 worsens: inspect object retention and wait times before raising concurrency.

## 8. Queue capacity benchmark matrix

A meaningful experiment holds **dataset**, workload, concurrent job count, chunk size, JDBC pool, and CPU/RAM/DB resources fixed. Vary only the queue capacity of **the exact target executor**, then compare:

| Trial | core / max | queue capacity | What to watch |
|---|---|---:|---|
| A | 4 / 8 | 0 | Threads scale rapidly on bursts; rejections trigger earlier |
| B | 4 / 8 | 8 | Modest buffer; can still spawn extra workers early |
| C | 4 / 8 | 16 | Balances burst buffering and waiting tasks; verify with metrics |
| D | 4 / 8 | 64 | May cut rejections while inflating queue wait and delaying extra workers |

These are **test values**, not benchmark results or blanket recommendations. Evaluate each configuration across five phases:

1. **Baseline:** steady load, capturing throughput and queue wait after warm-up.
2. **Ramp:** increase job/partition counts or submission rate in controlled steps.
3. **Spike:** inject a brief burst to watch how the queue absorbs and drains backlog.
4. **Soak:** sustain load over time to catch non-draining backlogs, heap growth, connection leaks, or prolonged GC.
5. **Recovery:** reduce load or restore dependencies; confirm the queue returns to baseline and jobs resume accurate processing.

Figures below are **purely hypothetical** for analytical practice. On real workloads and hardware, outcomes can differ:

| Queue | Throughput (item/s) | p95 queue wait | Overload events | Heap after GC |
|---:|---:|---:|---:|---:|
| 0 | 3,100 | 5 ms | 50 | 420 MiB |
| 8 | 3,700 | 80 ms | 8 | 450 MiB |
| 16 | 3,750 | 140 ms | 2 | 470 MiB |
| 64 | 3,500 | 700 ms | 0 | 620 MiB |

In this example, queue = 64 has zero rejections yet worse latency and heap. Queue = 8 or 16 may be strong candidates if throughput, latency, error, and backpressure goals are met. You must also inspect **CPU, active threads, JDBC pending, DB latency, and output data** before deciding.

### 8.1. Defining PASS/FAIL thresholds

Base criteria on system goals, such as:

- At design load, throughput meets target and p95 queue wait stays within SLO.
- Queue can grow during bursts yet **drains completely within the defined window** once load subsides.
- Post-GC heap, active connections, and open file handles do not trend upward in soak tests.
- Under overload, the queue stays bounded with explicit errors/backpressure; zero infinite retries or unrecoverable backlogs.
- Target records reconcile cleanly, and restarts finish without dropping or duplicating business side effects.

Never judge success from a single queue-depth number. Queue depth 0 can mean the system is comfortable—or that producers are blocked and unable to submit work.

## 9. When the queue fills: backpressure, retry, and restart

A full queue signals work is arriving faster than current completion capacity. Behavior must be designed intentionally:

**Backpressure:** Cap work generation rate or slow producers when downstream saturates. `CallerRunsPolicy` can help within one executor in one JVM; distributed workloads also need limits at schedulers, gateways, broker consumers, prefetch, or active partitions.

**Rejection:** If using a rejection policy, track rejection counts and clarify which layer handles retries. Immediate tight-loop retries on rejections amplify overload.

**Retry/backoff:** Retry only transient errors with bounded attempts, backoff, and jitter. JDBC connection exhaustion caused by a slow DB is rarely cured by thousands of concurrent retry requests.

**Restart:** An in-memory queue is **not durable task storage**. If the JVM crashes, queued tasks vanish. Never rely on executor queues for delivery guarantees. Spring Batch uses `JobRepository`, `StepExecution`, `ExecutionContext`, and transactions/checkpoints to support restarts per reader/writer semantics; final correctness still depends on idempotent writes and tracking committed progress.

During failure testing, trigger overload or sever dependencies in an isolated environment, then:

1. Capture Job/Step statuses, errors, commit/rollback counts, and backlogs before recovery.
2. Restore resources and restart the **exact `JobInstance`** via the proper mechanism.
3. Reconcile unique keys, total record counts, and side effects against expectations.
4. Confirm executor queues, connections, and heap return to steady baseline afterward.

If a scheduler automatically relaunches the whole job with fresh `JobParameters`, you may accidentally spawn a new `JobInstance` instead of restarting the failed one—skewing test results and raising duplicate-processing risk.

## 10. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Setting a huge queue to "never reject" | Long task waits, rising memory, delayed overload detection | Size bounded queues for bursts and measure queue wait |
| Raising `maxPoolSize` while keeping an oversized queue | Workers stay stuck at core count for long periods | Remember core → queue → max order and test smaller queues |
| Assuming queue capacity equals processable item count | Misjudged heap and concurrency | Distinguish Runnables, chunks, items, partitions, and broker messages |
| Growing the queue when the DB is out of connections | Turns congestion into longer waits and timeouts | Throttle concurrent transactions; tune DB/connections |
| Measuring only final job throughput | Misses p95/p99 queue waits, GC, and burst backlogs | Track time-series metrics in both app and downstream |
| Treating executor queues as durable storage | Lost queued tasks on process crash, broken restarts | Rely on checkpoints, `JobRepository`, idempotency, and brokers where needed |
| Assuming every `TaskExecutor` has `queueCapacity` | Misconfigured executor class or silent no-op | Check actual implementation; `SimpleAsyncTaskExecutor` has separate concurrency rules |

## 11. Practice exercise

**Scenario:** A 5-million-record import job is split into partitions. The system has 8 vCPUs, a max 12-connection JDBC pool with several connections needed for `JobRepository` and auxiliary tasks. The executor is currently set to `corePoolSize` 4, `maxPoolSize` 12, `queueCapacity` 1,000. Dashboards show hundreds of queued tasks while active threads hover around 4; p95 processing start delay climbs even though CPU is not saturated.

Execute in order:

1. State a hypothesis for why `maxPoolSize` 12 has not kicked in. Verify using pool size, active count, queue depth, and active running workers/partitions.
2. Test `queueCapacity` values of 0, 8, 16, and 64 while holding workload, chunk size, and system resources fixed.
3. For each run, record throughput, p95/p99 queue wait, executor rejections/`CallerRuns`, heap/GC, JDBC pending waits, and total job duration.
4. Inject a brief bounded burst; verify whether the queue drains after load drops and inspect p95 impact.
5. Select a queue capacity with enough burst headroom without masking DB bottlenecks. Verify restarts, output data, and duplicate counts after a controlled failure.

**Self-check questions:**

- Why does `maxPoolSize = 12` not guarantee 12 active workers when `queueCapacity = 1,000`?
- When should you test `queueCapacity = 0`, and what risk does it pose for bursty workloads?
- Why is rising queue depth alongside rising JDBC pending waits a sign to inspect the database before growing the queue?
- What is the difference between the manager executor's queue capacity and broker message backlogs in remote partitioning?
- If throughput improves by 5% while p99 queue wait jumps 10x, what additional metrics do you need to make a decision?

## 12. Key takeaways

Queue capacity controls **how much work is permitted to wait**, while sustainable throughput depends on real worker and downstream capacity. In `ThreadPoolTaskExecutor`, **queuing before scaling from core to max** makes queue capacity directly affect both thread creation and latency. Tuning queues must go hand in hand with monitoring active workers, queue wait, heap/GC, JDBC connections, databases, and retry/restart mechanics. A good setting absorbs required bursts, surfaces overload explicitly, and finishes accurate data within real resource boundaries.
