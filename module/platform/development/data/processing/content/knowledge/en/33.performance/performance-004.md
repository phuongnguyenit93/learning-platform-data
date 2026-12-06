# Measuring Queue Depth and Wait Time

In the **Performance** chapter of the **DATA_PROCESSING** module, a pipeline typically performs multiple steps: reading data, normalizing, filtering, transforming, joining, grouping, and aggregating. Java Collections and the Stream API help express transformations; `ExecutorService`, batch engines, or streaming/distributed systems allow concurrent execution. When the data ingestion rate exceeds the processing rate, work begins to **queue up**. Even when CPU has not reached 100%, users can still suffer high latency or timeouts because tasks wait for their turn.

To tune performance, measuring total task execution time alone is insufficient. We need to know **how many tasks are waiting**, **how long they wait**, **how many are actively running**, **at what rate they complete**, and **how many are rejected or fail**. These measurements guide thread-pool sizing, batch sizing, DB/API concurrency caps, and load-shedding/throttling (*backpressure*) mechanisms.

After this lesson, you will be able to:

- Distinguish `queue depth`, `queue wait`, execution duration, and end-to-end latency.
- Measure core `ThreadPoolExecutor` metrics and per-task wait times using `System.nanoTime()`.
- Evaluate averages, p95/p99, queue depth over time, throughput, and rejections.
- Explain the relationship among throughput, wait time, and queued work using Little's Law.
- Use bounded queues, backpressure, and concurrency limits to protect pipelines.
- Design reliable measurements for batch, streaming, and distributed workers while preserving data correctness.

## 1. Where do queues form?

Suppose a pipeline receives transactions, normalizes them, and enriches customer info from an API. **Multiple distinct queues** may exist:

```mermaid
flowchart LR
    A["Data source"] --> B["Input queue"]
    B --> C["Worker pool"]
    C --> D["Wait for permit/API quota"]
    D --> E["API / DB"]
    E --> F["Wait to write output"]
    F --> G["Writer / report"]
```

| Location | What is the work waiting for? | Example measurement |
| --- | --- | --- |
| Input queue | To be picked up by a worker | `executor.getQueue().size()`, broker queue depth |
| Permit queue | Permission to call DB/API | `Semaphore.acquire()` duration, waiter count |
| Connection pool | An available connection | Pending connections, connection acquisition time |
| DB/API | Query or request completion | Query duration, request latency, timeouts |
| Writer/output | Batch write or flush | Pending writes, writer batch duration |
| Streaming source | Consumer keeping up with events | Consumer lag, age of unprocessed events |

Watching only the Java executor queue misses DB pool waits or API quota waits. Map out the **enqueue → dequeue → process → write** boundaries clearly before selecting metrics.

### Which milestones does a task pass through?

```text
t0: data received / task created
t1: submitted to executor (submit/execute)
t2: worker starts running
t3: task computation / I/O finishes
t4: result successfully written / published
```

Time intervals:

- **Executor queue wait**: `t2 - t1`, the delay from submission until execution starts. If measured right before `execute`, this also includes a bit of `execute` call overhead, serving as a close *submit-to-start latency*.
- **Task run duration**: `t3 - t2`, which may include DB connection waits, API response waits, I/O, and CPU work.
- **Writer wait time**: `t4 - t3`, if writing occurs in a separate stage.
- **End-to-end latency**: `t4 - t0`, reflecting how long data actually takes to reach the output.

A task with `queue wait = 800 ms` and `run time = 50 ms` cannot be called fast just because its runtime is 50 ms. Conversely, a task with `queue wait = 0` that waits 4 seconds on an API needs investigation at the I/O layer.

## 2. Defining metrics before measuring

| Metric | Definition | Unit |
| --- | --- | --- |
| `queue_depth` | Number of tasks **waiting** in the queue at sampling time | Tasks |
| `queue_capacity` | Configured capacity of a bounded queue | Tasks |
| `queue_utilization` | `queue_depth / queue_capacity` when capacity is fixed and finite | Percentage % |
| `active_workers` | Estimated number of workers actively executing tasks | Threads |
| `submitted_total` | Number of submissions into the executor | Count |
| `accepted_total` / `rejected_total` | Number of tasks accepted / rejected | Count |
| `started_total` / `finished_total` | Number of tasks started / finished | Count |
| `queue_wait` | Interval from submission to execution start | ms or ns |
| `run_duration` | Interval from task start to task finish | ms or ns |
| `end_to_end_latency` | Interval from data receipt to completed output | ms |
| `throughput` | Items or batches completed per second | Items/s or batches/s |
| `failure_total` / `timeout_total` | Failed / timed-out task counts | Count |

**Watch the difference between tasks and items:** one task may process a single item or a 500-item chunk. Changing chunk size can lower `tasks/s` while raising `items/s`. Reports must clearly state the unit.

`queue_depth` is a point-in-time **gauge**. `accepted_total` and `rejected_total` are cumulative **counters**. `queue_wait` and `run_duration` must be recorded as **latency distributions** to compute average, median, p95, and p99. Never plot average queue depth as if it were wait time.

### Why p95/p99 matter

If 95% of tasks wait under 10 ms yet the remaining 5% wait several seconds, the average can look acceptable while many batches violate SLAs. Percentiles expose the tail of the distribution:

- **p50**: roughly 50% of observations do not exceed this value.
- **p95**: roughly 95% of observations do not exceed this value.
- **p99**: roughly 99% of observations do not exceed this value.

Percentiles require sufficient sample counts and meaningful time windows. Avoid averaging "p99 of p99s" across multiple instances and treating it as system-wide p99; merge properly using compatible histograms or mergeable distribution structures.

## 3. What does `ThreadPoolExecutor` provide?

The Java standard library offers basic inspection methods:

```java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(32),
    new ThreadPoolExecutor.AbortPolicy()
);

int waiting = pool.getQueue().size();
int active = pool.getActiveCount();
int workers = pool.getPoolSize();
long completed = pool.getCompletedTaskCount();
long totalScheduled = pool.getTaskCount();
```

This snippet assumes `java.util.concurrent.*` imports and that `pool.shutdown()` will be called at service shutdown.

`getActiveCount()`, `getCompletedTaskCount()`, and `getTaskCount()` are **approximations/point-in-time snapshots**, not an atomic consistent read across all threads. `getQueue().size()` also changes immediately as workers pull tasks or producers submit new ones.

With a bounded queue like `ArrayBlockingQueue`, you can read `remainingCapacity()` alongside `size()` to estimate fullness. However, those two reads are not a perfectly synchronized snapshot either. With the default `LinkedBlockingQueue` used by `Executors.newFixedThreadPool(n)`, the queue has no practical capacity bound for load control (beyond the structure's huge limit), so there is no realistic `queue_utilization` ratio to alert on.

**Important:** the executor API approximates *how many tasks are waiting*, yet **does not natively provide per-task wait times**. You must instrument submission and execution start, or use an appropriate framework/observability library's instrumentation.

## 4. Complete Java 17 example: measuring queue depth and queue wait

The example below uses:

- **3 workers** and a bounded queue of **8 tasks**.
- **40 tasks**, each simulating roughly **120 ms** of work.
- `AbortPolicy` to observe rejections once pool and queue fill up.
- A `Runnable` wrapper storing submission and start timestamps, updating metrics with thread-safe primitives.
- Timing via `System.nanoTime()`.

This is a standalone program requiring no database or external libraries.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public class QueueWaitMeasurement {

    static class Metrics {
        final LongAdder accepted = new LongAdder();
        final LongAdder rejected = new LongAdder();
        final LongAdder started = new LongAdder();
        final LongAdder succeeded = new LongAdder();
        final LongAdder failed = new LongAdder();
        final LongAdder finished = new LongAdder();
        final LongAdder queueWaitNanos = new LongAdder();
        final LongAdder runNanos = new LongAdder();
        final LongAdder submitToFinishNanos = new LongAdder();
        final LongAccumulator maxQueueWaitNanos =
            new LongAccumulator(Long::max, 0L);
        final LongAccumulator peakQueuedSample =
            new LongAccumulator(Long::max, 0L);

        static double millis(long nanos) {
            return nanos / 1_000_000.0;
        }

        void report(ThreadPoolExecutor executor) {
            long n = finished.sum();
            System.out.printf(
                "accepted=%d rejected=%d started=%d finished=%d%n",
                accepted.sum(), rejected.sum(), started.sum(), n
            );
            System.out.printf(
                "succeeded=%d failed=%d peakQueueSample=%d%n",
                succeeded.sum(), failed.sum(), peakQueuedSample.get()
            );
            if (n > 0L) {
                System.out.printf(
                    "avgQueueWait=%.2f ms, maxQueueWait=%.2f ms%n",
                    millis(queueWaitNanos.sum()) / n,
                    millis(maxQueueWaitNanos.get())
                );
                System.out.printf(
                    "avgRun=%.2f ms, avgSubmitToFinish=%.2f ms%n",
                    millis(runNanos.sum()) / n,
                    millis(submitToFinishNanos.sum()) / n
                );
            }
            System.out.printf(
                "finalQueue=%d, finalActive=%d%n",
                executor.getQueue().size(), executor.getActiveCount()
            );
        }
    }

    // Measures from before execute() to worker start and completion.
    static Runnable measured(Runnable job, Metrics metrics) {
        long submittedAt = System.nanoTime();
        return () -> {
            long startedAt = System.nanoTime();
            long wait = Math.max(0L, startedAt - submittedAt);
            metrics.started.increment();
            metrics.queueWaitNanos.add(wait);
            metrics.maxQueueWaitNanos.accumulate(wait);
            try {
                job.run();
                metrics.succeeded.increment();
            } catch (RuntimeException | Error failure) {
                metrics.failed.increment();
                throw failure;
            } finally {
                long finishedAt = System.nanoTime();
                metrics.runNanos.add(
                    Math.max(0L, finishedAt - startedAt)
                );
                metrics.submitToFinishNanos.add(
                    Math.max(0L, finishedAt - submittedAt)
                );
                metrics.finished.increment();
            }
        };
    }

    public static void main(String[] args) {
        Metrics metrics = new Metrics();
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            3, 3,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(8),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int id = 0; id < 40; id++) {
                final int taskId = id;
                Runnable job = () -> {
                    try {
                        TimeUnit.MILLISECONDS.sleep(120);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(
                            "Task interrupted: " + taskId, e
                        );
                    }
                };

                try {
                    executor.execute(measured(job, metrics));
                    metrics.accepted.increment();
                } catch (RejectedExecutionException e) {
                    metrics.rejected.increment();
                }
                metrics.peakQueuedSample.accumulate(
                    executor.getQueue().size()
                );
            }
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                    System.err.println("Executor shutdown timed out");
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }

        metrics.report(executor);
    }
}
```

In a typical run, you will observe `accepted` below `40`, some `rejected` tasks, `peakQueueSample` not exceeding `8`, and tasks waiting longer as the queue fills up. **Do not assume exact accepted/rejected counts or timings**: they depend on thread scheduling, machine speed, and whether workers pull tasks while the submission loop runs.

Notes on reading the output:

1. The wrapper captures the timestamp before `execute()`, measuring approximate **submit-to-start delay** without isolating time inside `execute()` itself.
2. `LongAdder` and `LongAccumulator` are safe for concurrent worker updates. Read counters after the executor finishes to avoid mid-flight snapshot confusion.
3. `peakQueuedSample` is the **peak observed across submission-time samples**, not the absolute peak; the queue can grow or shrink between samples.
4. `finished` counts both tasks completing normally and tasks throwing `RuntimeException`/`Error`. Hence `succeeded` and `failed` must be tracked as well.
5. Rejected tasks never start running and thus produce no wait-time sample. Do not include rejected tasks in the averages of completed tasks.
6. The example uses `AbortPolicy` to surface overload clearly. Switching to `CallerRunsPolicy` lets a task **run on the submitting thread** when the pool saturates; producer latency changes and caller-executed tasks should be tracked separately.
7. `shutdownNow()` only attempts to interrupt workers and returns unstarted queued tasks; it does not guarantee running tasks stop immediately. If the executor does not terminate within the timeout, the printed report is an incomplete snapshot.

The example uses `sleep` to simulate I/O. With real DB/API work, measure connection acquisition wait, permit wait, network time, and writer time separately; otherwise `runDuration` only reports total inside-task time without pinpointing the bottleneck.

## 5. Measuring time-in-queue properly

### Choosing the right clock

Within the same JVM process, use:

```java
long startNanos = System.nanoTime();
doWork();
long durationNanos = System.nanoTime() - startNanos;
```

`System.nanoTime()` is a **monotonic time source for measuring elapsed intervals**, not a UTC calendar timestamp. Do not take `nanoTime()` values from two different JVMs and subtract them: they do not share a common origin. For tracing across services, use reasonably synchronized wall-clock timestamps, trace spans, and send/receive metadata, accounting for clock skew.

`Instant.now()` is useful for timestamps in logs/audits, but the system clock can jump or be adjusted, making it less suitable than `nanoTime()` for short durations.

### Separating executor wait from dependency wait

A task may wait across several nested layers:

```text
submit
  └── [executor queue: 50 ms]
       └── start worker
            ├── [wait semaphore: 30 ms]
            ├── [get DB connection: 80 ms]
            ├── [query: 20 ms]
            └── [process: 5 ms]
                 └── write / publish
```

Measuring only `execute-to-start` shows 50 ms; measuring only `runDuration` shows ~135 ms without revealing that most time went to waiting for a connection. Total observed latency also depends on how stages nest and when the writer finishes.

Permit wait time can be instrumented separately:

```java
long waitStart = System.nanoTime();
semaphore.acquire();
long acquireWaitNanos = System.nanoTime() - waitStart;
try {
    // Perform the rate-limited / bounded operation.
} finally {
    semaphore.release();
}
```

Call `release()` only after `acquire()` succeeds; in this snippet, if `acquire` throws `InterruptedException`, control never enters `try/finally`, so no permit is wrongly released. Put this inside a handler method or declare `InterruptedException`. When using `tryAcquire(timeout, unit)`, also count timeout failures and release the permit only when actually acquired.

### Measure distributions, not just averages

In production, total counters and averages like those in the Java example are not enough to expose **p95/p99**. Use a metrics library offering histograms/timers (such as Micrometer paired with an observability backend), with consistent names and units:

```text
data_pipeline_queue_wait_seconds
data_pipeline_run_seconds
data_pipeline_end_to_end_seconds
data_pipeline_queue_depth
data_pipeline_in_flight
data_pipeline_tasks_accepted_total
data_pipeline_tasks_rejected_total
data_pipeline_tasks_failed_total
```

These are **suggested metric names**, not metrics emitted automatically by Java. When exporting to Prometheus, distribution metrics may use histogram buckets with `_bucket`, `_sum`, and `_count` suffixes per backend conventions; exact settings depend on your observability stack.

Attach bounded-value labels such as `pipeline`, `stage`, `result`, and `worker_pool`. Never attach `recordId`, `orderId`, `requestId`, or `batchId` as high-cardinality metric labels; use structured logs/traces to track individual records.

## 6. Little's Law and system utilization

In a relatively stable system:

\[
L_q \approx \lambda \times W_q
\]

Where:

- \(L_q\): **average number of tasks waiting in the queue**.
- \(\lambda\): rate of **tasks accepted and eventually passing through the queue**, in tasks/second.
- \(W_q\): **average time a task waits in the queue**, in seconds.

For example, a worker pool steadily accepting and processing 30 tasks/second with an average queue wait around 0.2 seconds:

\[
L_q \approx 30 \times 0{,}2 = 6 \text{ tasks}
\]

If real observations show about 6 tasks waiting on average, the numbers agree fairly well. If the queue keeps growing while measured wait time also rises, the system is likely not in steady state, so do not apply the formula as a capacity guarantee.

**Little's Law is meaningful only within matching measurement scopes.** Do not multiply `items/s` by `batch/task` wait time; do not use cluster-wide rate to infer a single instance's queue if work is skewed. When rejections occur, separate *submitted* rate from *accepted* rate.

### Serving capacity of a worker pool

With `c` workers and average task duration `S` seconds, approximate theoretical capacity when tasks are uniform and there is no external bottleneck is:

\[
\mu_{\text{pool}} \approx \frac{c}{S}
\]

For instance, 4 workers taking 0.1 seconds per task yield roughly 40 tasks/second. If a producer continuously submits 55 tasks/second, the excess **15 tasks/second** accumulates in the queue (until rejected or throttled). With 300 queue slots and constant rates, theoretical time to fill is roughly `300 / 15 = 20 seconds`.

This is only an estimate: variable I/O, DB contention, GC, thread scheduling, retries, differing task sizes, and random arrivals make actual rates fluctuate. Base worker sizing decisions on measured throughput and downstream load.

## 7. Reading queue charts over time

Three common patterns:

| Chart pattern | Sign | Initial interpretation |
| --- | --- | --- |
| Queue spikes briefly then returns to baseline | Short burst of incoming data | Burst absorbed if p95 wait and memory stayed within bounds |
| Queue grows steadily over a long period | Arrival rate exceeds processing rate | Sustained bottleneck; will hit capacity or breach SLA |
| Low queue yet very high latency | Tasks are running/waiting on DB/API, or delay is at another layer | Inspect active workers, connection/acquire wait, I/O latency |
| Nearly full queue with rejections | System is shedding incoming work | Check protection policies and upstream/backpressure |
| Queue mostly empty, workers mostly idle | Low load or producer bottleneck | Adding threads will likely not help |

Plot `queue_depth` alongside `active_workers` and throughput to avoid wrong conclusions. A long queue does not automatically mean you need more workers: adding workers may slow the DB/API further via connection and quota contention. If `active_workers` stays near max, `run_duration` climbs, and DB pool pending counts are high, address downstream first.

A 1-minute data window can also mask hourly load cycles. For batch jobs, inspect the queue from start of ingestion through full drain; for streaming, track consumer lag trends and unprocessed event age as well.

## 8. Bounded queues, rejection, and backpressure

`Executors.newFixedThreadPool(n)` defaults to an effectively unbounded `LinkedBlockingQueue`. If producers submit tasks continuously faster than workers finish, the queue can swell and cause heap/GC pressure or out-of-memory failures.

A `ThreadPoolExecutor` with a bounded queue like the example forces an explicit policy when all workers are busy and the queue is full:

| Policy | Under saturation | Caveats |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Upstream receives errors and must retry or buffer |
| `CallerRunsPolicy` | Submitting thread executes task if executor is running | Creates backpressure yet can stall request threads/event loops |
| `DiscardPolicy` | Drops task, usually silently | Dangerous when data loss is forbidden; hard to spot without audits |
| `DiscardOldestPolicy` | Drops head of queue and retries submission | Can lose older data and break ordering; requires explicit policy |

For data pipelines where record loss is unacceptable, dropping tasks is valid only when durable fallback logging, retries, and reconciliation exist. Never pick `DiscardPolicy` just to make a queue-depth chart look clean.

**Backpressure** slows producers when consumers cannot keep up. It can be implemented via bounded queues, capped in-flight chunks, pausing source reads, adjusting poll/batch sizes, or returning overload signals. In event-stream systems, slowing reads can raise broker lag; evaluate event age, retention, and SLOs rather than optimizing only an internal queue.

### Bounding both waiting and active work

A 100-slot queue and 10 workers does not mean a pipeline can safely allocate unbounded `Future`s holding references to everything. Task emitters must also limit in-flight work, e.g., dispatching windows of N chunks and waiting before submitting more.

When downstream is an API capped at 20 requests/second and max 5 concurrent calls, enforce a separate **rate limiter** and **semaphore/connection limit**. A 20-worker thread pool does not automatically enforce those two quotas.

## 9. Measuring and optimizing by workload type

### CPU-bound work

String normalization, parsing, statistics, or aggregation can be CPU-intensive. When queues grow while CPU nears machine capacity and each worker is busy computing, raising workers past core count rarely helps and can increase context switching. Measure `process_duration`, CPU, allocation, and GC, and see if early filtering, local pre-aggregation, or better data structures help.

### I/O-bound work

When tasks wait mostly on DB/API calls, more workers can hide I/O wait only if downstream has capacity. Measure separately:

- `db_connection_acquire_wait` and active/pending connections.
- `db_query_duration` or `http_request_duration`.
- Counts of `429`/`503` errors, timeouts, and retries.
- `semaphore_wait_duration` and permits in use.

A 50-worker pool waiting on a 10-connection DB pool usually raises latency and memory footprint; extra workers create zero additional DB capacity.

### Multi-stage pipelines

If a pipeline runs `read → normalize → join → aggregate → write`, measure queues/waits per stage. Measuring only overall batch duration hides whether the bottleneck sits in the join, lookup API, or writer. Optimizing the slowest stage also interacts with **data-reduction ratios**: if early filtering drops 90% of items, downstream queues shrink dramatically.

In aggregation steps, a task may wait for all partitions before emitting results. Beyond queue depth, measure wait time for the **slowest partition**, group skew, merge duration, and checkpoint frequency.

## 10. Batch, streaming, and distributed differences

| Environment | Queues or backlogs to measure | Key timing metrics |
| --- | --- | --- |
| In-JVM batch | Executor queue, pending chunks, writer buffer | Submit-to-start, chunk duration, total job time |
| Spring Batch | Pending tasks/chunks, commit counts, skips/retries | Read/process/write time, transaction duration, restart time |
| Streaming | Consumer lag, mailbox/operator queues, pending sink requests | Event ingestion-to-output, processing latency, watermark lag |
| Multi-worker distributed | Per-node/partition task queues, shuffle buffers | Scheduling delay, straggler delay, network/shuffle wait |

### Batch

When processing a finite dataset, throughput matters, yet **total job completion time** and commit status matter equally. If the queue is empty because the job finished, that is normal; do not average queue depth over an entire day and conclude the executor is underutilized.

Measure active run intervals and job completion, received chunks, committed chunks, failed chunks, and processed items. Retrying a chunk can raise `tasks_started` without increasing **uniquely committed** items.

### Streaming

With continuous events, executor `queue_depth` reflects only one step. A broker can accumulate millions of messages while JVM queues remain empty if consumers read slowly. Monitor:

- **Consumer lag:** messages/offsets not yet processed within the relevant scope.
- **Event age:** elapsed time from event creation or broker receipt until processing.
- **Watermark lag:** how far the watermark trails event time or wall-clock time per engine semantics.
- **Window completion delay:** how long after its expected close time a window is published.

Do not lump everything into one generic "lag" metric. Late event-time arrivals do not mean the executor queue is long, and an empty queue does not prove streaming outputs are up to date.

### Distributed

Average queue depth across 10 workers may look healthy while one worker suffers **skew** and holds most of the work. Inspect per-worker/per-partition metrics—especially wait-time p95/p99, unfinished partitions, retries, and processing rate. Bound metric label cardinality; high-cardinality partition keys belong in logs/traces or top-N policy summaries.

## 11. Planning dashboards and alerts

A minimal pipeline dashboard should show:

1. **Input rate** and **completed rate** over the same interval, separating tasks and items.
2. **Queue depth** (average, sampled peak) and **queue capacity**.
3. **Queue wait p50/p95/p99**, alongside `run_duration` and `end_to_end_latency`.
4. **Active workers**, active connections/permits, and downstream wait times.
5. **Rejected, failed, retried, timed out** counts, plus commit status and output quality.

The starter thresholds below are **discussion examples only** and must be calibrated to real SLAs and baselines:

| Sample condition | Response direction |
| --- | --- |
| Queue > 80% capacity for 5 minutes | Check input rate, worker utilization, downstream |
| Queue wait p95 > 200 ms for 5 minutes | Identify waiting stage and end-to-end latency |
| Rejections appear in a zero-loss pipeline | Check retry/buffer paths and audit missing IDs |
| Low queue yet sharp rise in run duration | Check DB/API latency, GC, contention, locks |
| Streaming event age/consumer lag steadily climbing | Check consumer capacity, sink, and retention |

Never auto-scale workers reflexively on every alert: if the bottleneck is DB/API, raising concurrency can worsen an outage. After config changes, re-measure **both wait time and output correctness**.

## 12. Testing measurement correctness

Metrics are software too and must be verified. Intentional test scenarios include:

| Scenario | Expectation |
| --- | --- |
| Zero tasks | Empty queue, no divide-by-zero when computing averages |
| Fewer tasks than workers | Queue wait is typically small; do not assert strictly 0 |
| Tasks exceed capacity | Rejections occur per policy; queue never exceeds configured capacity |
| Task throws exception | `failed` increments, `finished` still increments, duration metric is not lost |
| Task interrupted at shutdown | Recorded with proper terminal state; not treated as success |
| Very fast producer, slow consumer | Queue depth/wait climb; once producer stops, queue drains |
| Slow API/DB with small executor queue | Dependency wait time rises; overall metrics capture it |
| Batch rerun after failure | Reconcile committed IDs; do not count retries as new business outputs |
| Multiple instances | Consistent units and tags; total counters aggregate accurately |

**Do not write tests that sleep a fixed number of milliseconds and assert an exact queue size.** Thread scheduling varies across machines. Instead, use synchronization barriers such as `CountDownLatch` to deterministically hold workers busy, enqueue tasks, and assert bounds/invariants under controlled states. Nanosecond timings need not match across runs.

A useful invariant after the system **completely finishes**, under `AbortPolicy` with no cancellations or queue removals:

\[
\text{submitted} = \text{accepted} + \text{rejected}
\]

\[
\text{accepted} = \text{succeeded} + \text{failed}
\]

These two invariants apply to the example's counter setup when **every accepted task starts and completes**, with none canceled beforehand or left unexecuted. If cancellation, `shutdownNow()` returning unstarted tasks, or other rejection policies are used, track `cancelled`/`dropped`/`callerExecuted` states for complete reconciliation.

For data pipelines, add the business invariant: `inputItems = committedItems + rejectedItems + pendingItems` after clear item classification and deduplicated retry counting. Queue metrics report coordination health; they do not prove join, dedup, or aggregation accuracy.

## 13. Common mistakes

1. **Measuring only `runDuration`:** misses queue wait and writer/commit waits.
2. **Treating queue size as an exact ground truth:** `size()` is a fluctuating snapshot; track it as a time series.
3. **Using unbounded queues to hide rejections:** trades rejection errors for OOM risk and runaway latency.
4. **Blindly enlarging thread pools:** can overload DB/APIs further and lengthen waits.
5. **Looking only at averages:** hides p95/p99 spikes or a single skewed worker.
6. **Conflating tasks/s with items/s:** changing chunk size shifts task metrics even when item throughput is unchanged.
7. **Timing with `currentTimeMillis()` subtraction:** vulnerable to wall-clock adjustments; use `nanoTime()` for in-JVM durations.
8. **Comparing `nanoTime()` timestamps across machines:** two JVMs lack a shared epoch; use proper distributed tracing/clocks.
9. **Assuming an empty executor queue means zero backlog:** backlog may sit in Kafka, DB connection pools, or API gateways.
10. **Ignoring dropped/rejected counts:** "clean" queue charts can mask silent item loss.
11. **Putting per-record IDs in metric labels:** creates high cardinality that overloads monitoring backends.
12. **Optimizing solely for throughput:** overlooks p99 latency, SLAs, failures, retries, and output reconciliation.

## 14. Practice exercises

**Exercise 1 — Observing a small pool.** Run the Java 17 program from Section 4, varying `workers` across 1, 3, and 6 on the same machine while keeping queue capacity at 8. Record `accepted`, `rejected`, sampled peak queue, average/max queue wait, and total duration. Explain why numbers vary across runs.

**Exercise 2 — Comparing bounded vs. unbounded queues.** Have a producer submit 10,000 short tasks, comparing `ArrayBlockingQueue(100)` against `newFixedThreadPool`'s default queue. Measure peak heap, queue depth, and wait time; avoid dataset sizes that exhaust practice machine memory. Choose an appropriate backpressure policy.

**Exercise 3 — Instrumenting DB/API waits.** Simulate a service allowing at most 3 concurrent requests via `Semaphore(3)`. Measure submit-to-start, semaphore-acquire wait, and service duration separately. Vary worker counts to locate the point where adding workers stops improving throughput.

**Exercise 4 — Little's Law experiment.** Generate steady load around 20–30 tasks/second over a stable window. Using accepted throughput and average queue wait, compute \(L_q \approx \lambda W_q\); compare against sampled average queue depth over that exact window. List reasons why the two numbers can differ.

**Exercise 5 — Multi-stage pipeline.** Design `read → normalize → join → write`, each stage having an individually measured queue or pending state. Suddenly slow down the writer, observing where queues build up and how backpressure propagates toward the source.

**Exercise 6 — Batch restarts and correctness.** Create a 500-item batch split into chunks of 50; fail one chunk and retry it. Measure queue depth/wait and reconcile committed IDs, failed IDs, and pending IDs. Show why good throughput/queue numbers alone cannot prove absence of duplicate writes.

**Exercise 7 — Streaming and worker skew.** Simulate 4 partitions with unequal arrival rates. Observe total queue depth vs. per-partition queue depth, event age, and p95 wait. Propose how to detect one choked partition hidden by system-wide averages.

## Key takeaways

**Queue depth** reveals how much work is waiting at a point in time; **wait time** reveals how long each unit is delayed before service. Measuring both alongside throughput, run duration, p95/p99, rejections, and DB/API load pinpoints real bottlenecks. Use `System.nanoTime()` for in-JVM durations, bounded queues and backpressure to keep load within capacity, and post-commit output verification to guarantee optimizations never corrupt results.

Across **DATA_PROCESSING**, this discipline applies from normalization, filtering, transformation, joining, grouping, and aggregation through scaling from batch to streaming and distributed execution. Solid performance requires **controlled latency, sustainable resource usage, recoverability, and verifiable data outputs**.
