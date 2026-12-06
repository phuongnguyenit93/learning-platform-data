# Monitoring Pool Size, Active Count, and Queue Metrics

## 1. Why monitor ThreadPoolExecutor?

A `ThreadPoolExecutor` may still be accepting requests yet already be near saturation: all workers are busy, the queue grows continuously, and new tasks begin waiting long. Looking only at thread count or CPU, operations teams may not know whether tasks are bottlenecked at the pool, the database, or a dependent service.

`ThreadPoolExecutor` provides observation methods such as:

- `getPoolSize()`: current number of workers in the pool.
- `getActiveCount()`: approximate number of workers executing tasks.
- `getLargestPoolSize()`: largest number of workers that ever existed simultaneously.
- `getTaskCount()`: approximate total number of tasks scheduled for execution.
- `getCompletedTaskCount()`: approximate total number of completed tasks.
- `getQueue().size()`: number of tasks waiting in the queue.

These values are useful for monitoring and diagnostics, yet most are **estimates at read time**, not an atomic snapshot of the entire pool. Combine multiple indicators and application-recorded metrics to accurately understand state.

This lesson explains how to read worker count, active tasks, backlog, and rejections; how to build metrics; appropriate alerts; and common mistakes when interpreting figures. These are standard APIs since Java 5 and still apply in modern Java.

## 2. Distinguishing workers, running tasks, and waiting tasks

Before reading metrics, distinguish three quantities:

| Concept | Meaning | Example |
|---|---|---|
| Worker thread | Thread managed by the pool | Pool has 8 workers |
| Active worker | Worker executing a task at observation time | 6 workers are busy |
| Queued task | Task accepted yet waiting for a worker to take it | 120 tasks are waiting |

`corePoolSize` and `maximumPoolSize` limit workers; `workQueue` holds waiting tasks. They are not the same kind of metric.

Example of a pool with 8 workers and a queue holding 120 tasks:

- All 8 workers may be running tasks while 120 other tasks wait.
- Only 2 workers may be running and 6 workers idle, while the queue still has tasks if state is changing or workers have not yet taken tasks.
- `getPoolSize()` is not the number of accepted tasks.
- `getActiveCount()` is not the number of waiting tasks.
- `getQueue().size()` does not include running tasks.

Diagram:

```text
Task đã được submit
        |
        v
  +-------------------+
  | ThreadPoolExecutor|
  +-------------------+
       |         |
       v         v
   Workers     Work queue
   8 threads   120 tasks
       |
       +-- active workers: 6 (ước lượng)
       +-- idle workers:   2 (ước lượng)
```

If you monitor only one metric, it is easy to confuse a pool with idle workers for one without backlog, or confuse an empty queue with a system having no running tasks.

## 3. getPoolSize(): current worker count

`getPoolSize()` returns the current number of worker threads in the pool. This value includes both busy workers and idle workers; it does not equal `getActiveCount()`.

```java
int poolSize = executor.getPoolSize();
System.out.println("workers = " + poolSize);
```

Read it alongside configuration:

- `corePoolSize` is the core worker threshold.
- `maximumPoolSize` is the upper limit on workers.
- `keepAliveTime` determines how long workers beyond core can stay idle before reclamation; if `allowCoreThreadTimeOut` is enabled, core workers can also be reclaimed.
- Workers are usually created on demand, unless the pool prestarts core threads.

For example, `core = 4`, `max = 12` does not mean `getPoolSize()` always returns 4 or 12. The value can be 0 when the pool has not created workers yet, grow gradually as tasks arrive, and shrink as idle workers are reclaimed.

**Do not use getPoolSize() as the actual concurrency metric.** To know worker utilization, also check `getActiveCount()`.

## 4. getActiveCount(): approximate workers executing tasks

`getActiveCount()` returns the **approximate** number of threads actively executing tasks. It is useful for tracking how busy the pool is:

```java
int active = executor.getActiveCount();
int poolSize = executor.getPoolSize();

System.out.println("active=" + active + ", pool=" + poolSize);
```

One reference indicator is the active ratio:

```text
activeRatio = activeCount / poolSize
```

Compute only when `poolSize > 0`. A ratio near 1 over a long period can show workers are always busy; however, it is not enough to conclude the pool lacks workers. Tasks may be waiting on I/O, or downstream may be slow. Adding workers when the database is already overloaded can worsen the situation.

`getActiveCount()` is not an exact counter to drive business logic. When tasks start/finish concurrently with reading, the value can change immediately; treat it as an observational gauge.

## 5. getLargestPoolSize(): peak workers used

`getLargestPoolSize()` returns the largest number of workers that ever existed simultaneously since the pool was created (or since the last stats reset if an implementation provides such an operation; standard `ThreadPoolExecutor` has no reset for this metric).

```java
int current = executor.getPoolSize();
int peak = executor.getLargestPoolSize();

System.out.println("current workers = " + current);
System.out.println("peak workers = " + peak);
```

Example:

- `maximumPoolSize = 16`.
- A burst load once pushed the pool up to 14 workers.
- Load dropped, excess workers beyond core were reclaimed, and now only 4 remain.
- `getPoolSize()` may return 4; `getLargestPoolSize()` still shows the peak of 14.

This metric helps show how much of the configured maximum has ever been used. If peak always equals core, either the queue is large enough that the pool has not needed to scale, or load has never exceeded core. Do not automatically raise/lower maximum based solely on one peak number without latency, queue, and rejection data.

## 6. getTaskCount() and getCompletedTaskCount()

`getTaskCount()` returns the approximate total number of tasks ever scheduled for execution; `getCompletedTaskCount()` returns the approximate total number of tasks that have completed execution.

```java
long scheduled = executor.getTaskCount();
long completed = executor.getCompletedTaskCount();

System.out.println("scheduled estimate = " + scheduled);
System.out.println("completed estimate = " + completed);
```

These two numbers can be used to observe trends:

- `getTaskCount()` rising fast indicates the pool is receiving many tasks.
- `getCompletedTaskCount()` rising more slowly over the same interval can signal slow task processing or a bottlenecked pool.
- The difference `taskCount - completedTaskCount` is only an **approximate number of incomplete tasks**, not an exact queue count or snapshot of running tasks.

The difference can include both running tasks and waiting tasks; it is also affected by how the executor counts submitted, cancelled, or completed tasks. Use `getQueue().size()` to observe waiting backlog, and `getActiveCount()` to observe busy workers.

To measure throughput, take the delta between two reads of `completedTaskCount` separated by an interval:

```text
completedPerSecond ≈
    (completedCountNow - completedCountBefore) / elapsedSeconds
```

This is the pool's task completion throughput over the measurement window, not business success throughput. Tasks ending in an exception or cancelled may also be counted in completed tasks per executor semantics; if a success count is needed, record outcome metrics yourself.

## 7. Queue size and remaining capacity

`ThreadPoolExecutor` exposes the queue via `getQueue()`:

```java
int queued = executor.getQueue().size();
int remaining = executor.getQueue().remainingCapacity();

System.out.println("queued = " + queued);
System.out.println("remaining = " + remaining);
```

These two values are useful with bounded queues such as `ArrayBlockingQueue` or `LinkedBlockingQueue(capacity)`.

With a finite-capacity queue `Q`, utilization can be estimated:

```text
queueUtilization = queued / (queued + remainingCapacity)
```

For example, queue capacity 200, currently 150 tasks and 50 slots left:

```text
queueUtilization = 150 / (150 + 50) = 75%
```

Distinguish:

- `size()` is the number of waiting tasks, excluding active tasks.
- `remainingCapacity()` is the remaining capacity per the queue contract.
- With `LinkedBlockingQueue` without a passed capacity, remaining capacity is very large per configuration; the ratio may not be operationally useful.
- With `SynchronousQueue`, size and remaining capacity are usually both 0 because the queue stores no elements; do not compute utilization ratio using this division.
- Values are read separately and may not reflect the exact same instant if producers/consumers are active.

With unbounded queues, tracking absolute queue depth and backlog growth rate is usually more useful than a meaningless capacity percentage.

## 8. Reading metrics together

A single metric is rarely enough. Read metrics in combinations:

| Observation | Possibility to check |
|---|---|
| Active near pool size, queue rising steadily | Workers are busy and arrival rate exceeds processing rate |
| Low active, yet high queue | Tasks may be waiting for worker creation, executor is paused/shut down, or metrics were read mid-transition |
| Pool size near maximum, queue full | Pool saturated; check rejections and wait time |
| Queue rising while completed/second steady | Incoming load may be exceeding throughput |
| Low queue, low active, high latency | Bottleneck may lie in pre-submit request handling, downstream, or another part of the app |
| High peak yet low current | Pool scaled up during burst and already reclaimed idle workers |
| Rejections rising | System is exceeding acceptance capacity or has shut down |

Diagnostic diagram:

```mermaid
flowchart TD
    A["Quan sát pool metrics"] --> B{"Queue tăng liên tục?"}
    B -->|"Có"| C{"Active gần pool size?"}
    C -->|"Có"| D["Kiểm tra throughput, task duration và downstream"]
    C -->|"Không"| E["Kiểm tra lifecycle, worker creation và task blocking"]
    B -->|"Không"| F{"Rejection tăng?"}
    F -->|"Có"| G["Kiểm tra maximum, queue capacity và shutdown"]
    F -->|"Không"| H["Đối chiếu latency và tải ở các tầng khác"]
```

This is an investigation guide, not an automatic conclusion rule. Compare metrics over the same time window and per individual executor.

## 9. Rejection count is not built into ThreadPoolExecutor

`ThreadPoolExecutor` does not provide a standard getter like `getRejectedTaskCount()`. To measure rejection counts, the application must wrap `RejectedExecutionHandler` or record at the submission layer.

Example with `AbortPolicy`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

final AtomicLong rejectedCount = new AtomicLong();

RejectedExecutionHandler countingAbort = new RejectedExecutionHandler() {
    @Override
    public void rejectedExecution(
            Runnable task, ThreadPoolExecutor executor) {
        rejectedCount.incrementAndGet();
        throw new RejectedExecutionException(
                "Executor saturated or shut down");
    }
};

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        countingAbort
);
```

`rejectedCount` counts how many times this handler was invoked. With custom handlers, distinguish:

- **Rejection event:** executor invoked the handler.
- **Dropped task:** handler neither ran the task nor forwarded it elsewhere.
- **Caller-runs:** handler ran the task directly on the calling thread; task was not lost yet may slow the producer.
- **Retried task:** application layer may resubmit the task, making total submissions differ from business work items.

If using `CallerRunsPolicy` or a discard handler, do not name the counter "lost tasks" without measuring tasks actually lost. Name by semantics such as `rejectionHandlerCalls` or `callerRunsCount` to avoid misunderstanding.

## 10. Measuring task duration with beforeExecute and afterExecute

`ThreadPoolExecutor` has protected hooks:

- `beforeExecute(Thread, Runnable)` runs right before the worker calls the task.
- `afterExecute(Runnable, Throwable)` runs after the task finishes.
- `terminated()` runs when the executor has completely terminated.

You can subclass to measure execution duration:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

class MeasuredThreadPool extends ThreadPoolExecutor {
    private final ThreadLocal<Long> startedAt = new ThreadLocal<Long>();
    private final AtomicLong completedRuntimeNanos = new AtomicLong();
    private final AtomicLong measuredTasks = new AtomicLong();

    MeasuredThreadPool() {
        super(4, 8, 30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<Runnable>(100));
    }

    @Override
    protected void beforeExecute(Thread thread, Runnable task) {
        super.beforeExecute(thread, task);
        startedAt.set(System.nanoTime());
    }

    @Override
    protected void afterExecute(Runnable task, Throwable failure) {
        try {
            Long start = startedAt.get();
            if (start != null) {
                long elapsed = System.nanoTime() - start;
                completedRuntimeNanos.addAndGet(elapsed);
                measuredTasks.incrementAndGet();
            }
        } finally {
            startedAt.remove();
            super.afterExecute(task, failure);
        }
    }

    long getMeasuredTasks() {
        return measuredTasks.get();
    }

    long getCompletedRuntimeNanos() {
        return completedRuntimeNanos.get();
    }
}
```

From the two counters, approximate average runtime can be calculated:

```java
long count = pool.getMeasuredTasks();
long totalNanos = pool.getCompletedRuntimeNanos();

long averageNanos = count == 0 ? 0 : totalNanos / count;
```

This is a simple metric example. In real systems, record histograms to observe percentiles such as p50, p95, p99; an average can hide a group of very slow tasks.

Hooks run on the worker execution path. Do not perform slow operations like HTTP calls, heavy synchronous logging, or database queries inside `beforeExecute`/`afterExecute` because instrumentation itself can reduce throughput.

## 11. Why can afterExecute receive failure = null even if a task failed?

An easily missed detail: `submit(task)` usually wraps the task in `FutureTask`. `FutureTask.run()` catches exceptions and stores them in the Future; hence `afterExecute(r, t)` can receive `t == null` even though the computation failed.

To observe errors of submitted tasks, check the completed Future and retrieve the result to detect `ExecutionException`:

```java
@Override
protected void afterExecute(Runnable task, Throwable failure) {
    super.afterExecute(task, failure);

    Throwable actualFailure = failure;

    if (actualFailure == null
            && task instanceof java.util.concurrent.Future<?>) {
        java.util.concurrent.Future<?> future =
                (java.util.concurrent.Future<?>) task;

        if (future.isDone()) {
            try {
                future.get();
            } catch (java.util.concurrent.CancellationException ex) {
                // Ghi nhận cancellation riêng nếu cần.
            } catch (java.util.concurrent.ExecutionException ex) {
                actualFailure = ex.getCause();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }

    if (actualFailure != null) {
        System.err.println("Task failed: " + actualFailure);
    }
}
```

Because `isDone()` is checked first, `get()` does not wait for task completion in this case. Still, the hook must handle cancellation and interruption; never swallow the interrupt signal.

In production applications, route errors into a structured metrics/logging system and avoid logging sensitive data. Do not assume `Throwable failure` always holds exceptions for all submitted tasks.

## 12. Measuring queue wait time differs from execution time

`beforeExecute` starts when the worker is about to run the task, so the time measured from `beforeExecute` to `afterExecute` is **execution duration**. It excludes the time the task spent sitting in the queue.

Two metrics to separate:

| Metric | Definition | What it reflects |
|---|---|---|
| Queue wait time | From submit/accept until worker begins running | Backlog level and delay waiting for a worker |
| Execution time | From worker starting execution until task finishes | Task processing duration |
| End-to-end latency | From request start until result is returned | Caller's overall experience |

To measure queue wait, attach a timestamp at submit and read the timestamp when the task starts. A wrapper task or submit-layer instrumentation can be used. If wrapping tasks, preserve `Future` semantics, cancellation, identity, exceptions, and rejection; do not lose cancellation or task management merely to record metrics.

Use `System.nanoTime()` to measure intervals, not the wall-clock `currentTimeMillis()` for elapsed time measurements needing stability.

## 13. Queue depth is not total incomplete work

`getQueue().size()` only counts tasks waiting in the queue. Currently running tasks are not in the queue.

Example:

```text
Pool:
  8 worker
  6 active tasks
  2 idle workers
  queue size = 120

Tổng công việc được pool giữ có thể xấp xỉ:
  active + queued = 6 + 120 = 126
```

Do not use queue size alone to conclude total work. Conversely, the difference `getTaskCount() - getCompletedTaskCount()` is only an estimate and can include both active and queued tasks; it does not replace queue depth.

With a bounded queue of capacity `Q`, the utilization ratio:

```text
queue utilization = queue size / Q
```

is meaningful only when the queue genuinely has finite capacity and values are read closely together. With `SynchronousQueue`, the queue stores no tasks so queue size is always 0; this metric does not reflect tasks waiting at the submit layer.

## 14. Which metrics belong on a dashboard?

A minimal dashboard for each executor should have the following groups:

| Group | Metric | Type |
|---|---|---|
| Worker | pool size, active count, largest pool size | Gauge |
| Queue | queue depth, remaining capacity, utilization if bounded | Gauge |
| Throughput | completed task delta per second | Rate/counter |
| Task latency | queue wait p50/p95/p99, execution p50/p95/p99 | Histogram |
| Overload | rejection handler calls, caller-runs, discards if any | Counter |
| Errors | task failures, cancellations, timeouts | Counter |
| Lifecycle | shutdown, terminating, terminated | State/gauge |

Label by bounded-cardinality executor names such as `reportExecutor`, `ioExecutor`, `cpuExecutor`. Avoid using request ID, user ID, or task ID as metric labels because they can create excessive cardinality.

Pool metrics should be correlated with:

- CPU utilization and load.
- GC pauses and heap usage.
- Database connection pool.
- HTTP client connection pool.
- Downstream latency and error rate.
- Incoming request rate.

If active count is high and the queue rises, while the database connection pool is also exhausted and query latency rises, the root cause may lie in the database; growing the thread pool may merely create more requests waiting for connections.

## 15. Alerting on trends, not only instantaneous thresholds

Some alert rules usable as starting points:

- Queue depth rising continuously over several minutes.
- Bounded queue utilization exceeding a high threshold for a sustained duration.
- Active count near pool size while execution latency rises.
- Rejection rate greater than 0 when the service expects zero rejections.
- Queue wait p95 exceeding SLA.
- Completed throughput dropping while incoming request rate has not dropped.
- Pool size frequently hitting maximum.

Do not fire alerts merely because `activeCount == poolSize` at a brief instant; a pool can be completely busy during a normal burst. Use time windows, ratios, and trends to reduce false alerts.

Metric example:

```text
queue_utilization > 0.85 for 2 minutes
AND active_ratio > 0.90
AND queue_wait_p95 > target
```

This is only an illustrative condition. Real thresholds must be based on SLOs, workload characteristics, and downstream capacity.

## 16. Instrumentation with ThreadPoolExecutor: a configuration pattern

You can create an executor with a name and dedicated rejection counter:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class ReportPoolFactory {
    private final AtomicInteger threadNumber = new AtomicInteger();
    private final AtomicLong rejected = new AtomicLong();

    public ThreadPoolExecutor create() {
        ThreadFactory namedFactory = new ThreadFactory() {
            @Override
            public Thread newThread(Runnable task) {
                return new Thread(
                        task,
                        "report-worker-" + threadNumber.incrementAndGet());
            }
        };

        RejectedExecutionHandler countingAbort =
                new RejectedExecutionHandler() {
                    @Override
                    public void rejectedExecution(
                            Runnable task, ThreadPoolExecutor pool) {
                        rejected.incrementAndGet();
                        throw new RejectedExecutionException(
                                "Report pool overloaded");
                    }
                };

        return new ThreadPoolExecutor(
                4,
                8,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<Runnable>(200),
                namedFactory,
                countingAbort
        );
    }

    public long getRejectedCount() {
        return rejected.get();
    }
}
```

A snapshot class to export metrics:

```java
final class PoolSnapshot {
    final int poolSize;
    final int activeCount;
    final int largestPoolSize;
    final int queueSize;
    final int remainingCapacity;
    final long taskCount;
    final long completedTaskCount;
    final long rejectedCount;

    PoolSnapshot(ThreadPoolExecutor pool, long rejected) {
        this.poolSize = pool.getPoolSize();
        this.activeCount = pool.getActiveCount();
        this.largestPoolSize = pool.getLargestPoolSize();
        this.queueSize = pool.getQueue().size();
        this.remainingCapacity = pool.getQueue().remainingCapacity();
        this.taskCount = pool.getTaskCount();
        this.completedTaskCount = pool.getCompletedTaskCount();
        this.rejectedCount = rejected;
    }
}
```

This snapshot is convenient for logging/debugging, but fields are read sequentially so it is **not a consistent state at a single point in time**. Dashboards should export each metric independently and treat them as observational values near sampling time.

## 17. Lifecycle states to monitor

Beyond workers and the queue, know whether the executor still accepts tasks:

```java
boolean shutdown = executor.isShutdown();
boolean terminating = executor.isTerminating();
boolean terminated = executor.isTerminated();
```

- `isShutdown()` returns true after `shutdown()` or `shutdownNow()` has been called.
- `isTerminating()` indicates the executor has shut down yet has not completed termination.
- `isTerminated()` returns true once all tasks have finished after shutdown.

If the queue still has tasks while `isShutdown()` is true, new tasks will be rejected. If the system shows high queue depth while the executor is shutting down, check the task draining procedure and shutdown timeout.

Do not use `getPoolSize() == 0` to conclude an executor has shut down; an executor that has never received tasks can also have pool size 0 yet still accept new tasks.

## 18. Pitfalls when using getQueue() and getters

`getQueue()` is provided primarily for observation and debugging. Avoid using the internal queue as a business management API:

- Do not insert tasks directly into the queue to "bypass" `execute`; doing so can break worker creation rules and state checks.
- Do not delete tasks arbitrarily without coordinating with lifecycle/Futures.
- Do not use queue size as a check-then-act condition to guarantee space exists; the queue can change right after reading.
- Do not assume a snapshot containing pool size, active count, and queue size is atomic.
- Do not call getters in such a tight loop that metric collection itself creates significant overhead.

If accepted tasks need to be bounded, configure a bounded queue and rejection policy; if tasks need to be cancelled, use Future/cancellation or a cleanly designed task-management API.

## 19. Practice lab

**Context:** A report-generation service uses a pool with core 4, maximum 8, and queue capacity 100. A dashboard is needed to know when the pool saturates.

### Exercise A — Reading workers and queue

1. Create a `ThreadPoolExecutor` with the configuration above.
2. Use `CountDownLatch` to hold tasks running.
3. Submit 4, then 20, then 120 tasks sequentially.
4. Observe `getPoolSize`, `getActiveCount`, `getLargestPoolSize`, and `getQueue().size()`.
5. Explain why pool size and active count are not the same number.

### Exercise B — Calculating throughput and backlog

1. Read `getCompletedTaskCount()` at two moments 10 seconds apart.
2. Compute delta/10 to estimate completed tasks per second.
3. Compare with submission rate and queue depth.
4. Explain why completed count is not synonymous with business-successful task count.

### Exercise C — Counting rejections

1. Use a custom `RejectedExecutionHandler` counting invocations.
2. Saturate the queue and maximum workers.
3. Verify the counter increments.
4. Try `CallerRunsPolicy` and explain why handler invocation does not mean tasks were lost.

### Exercise D — Measuring execution duration

Subclass `ThreadPoolExecutor`, record timestamp in `beforeExecute`, and compute elapsed in `afterExecute`. Output total duration and measured task count. Note limitations of averages and propose percentile histograms.

### Exercise E — Distinguishing queue wait and execution time

Design a wrapper task recording `submittedAt` at submit and `startedAt` when a worker runs. Compute queue wait and execution time. Explain why `beforeExecute` alone cannot know the exact submission time without additional instrumentation.

**Completion criteria:** properly distinguish worker/active/queued, know which metrics are estimates, compute throughput using deltas, measure rejections with a separate handler, and never treat metric snapshots as atomic state.

## 20. Key takeaways

- `getPoolSize()` is the current number of workers, including idle workers and active workers.
- `getActiveCount()` is an estimate of workers executing tasks, not queue depth.
- `getLargestPoolSize()` indicates the peak workers ever used, not the current worker count.
- `getTaskCount()` and `getCompletedTaskCount()` are total task estimates; their difference only approximates incomplete tasks.
- `getQueue().size()` only counts waiting tasks, excluding running tasks. `remainingCapacity()` is useful with bounded queues.
- `ThreadPoolExecutor` has no standard rejection counter; measuring requires a custom handler or submit-layer instrumentation.
- `beforeExecute`/`afterExecute` help measure execution time; queue wait requires a timestamp from submission time.
- Submitted tasks are wrapped in `FutureTask`, so `afterExecute` can receive `Throwable == null` even if a task failed; inspect completed Futures if error detection is needed.
- Getters return observational values while the pool may be changing; do not treat consecutive getters as an atomic snapshot.
- Monitor queue depth, active workers, throughput, latency, rejections, and downstream together; alert on trends and SLOs.
- Use `getQueue()` for observation, not manual task insertion/deletion to control business logic.

### Standard reference documentation

- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — RejectedExecutionHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html)
- [Java SE API — ThreadFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html)
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE API — AtomicLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html)
