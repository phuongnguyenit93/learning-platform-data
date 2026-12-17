# Measuring Active Threads, Queue Depth, Task Age, and Rejections

A thread pool can remain alive while already overloaded. Workers stay busy, queues grow steadily, tasks wait too long before running, and some new requests get rejected. If dashboards display only CPU or total thread count, operations teams struggle to distinguish a healthy busy pool from one waiting on I/O or falling behind submission rates.

Measuring **active threads, queue depth, task age, and rejections** reveals executor health across both capacity and latency. These signals are central to **RUNTIME_RESOURCE_MANAGEMENT**, where learners manage threads, CPU, heap, files, sockets, connection pools, and buffers; enforce load limits; monitor JVM/container metrics; and troubleshoot bottlenecks or leaks.

## 1. Four Metric Groups Answer Four Questions

When operating an executor, answer:

1. **Active threads:** How many workers are executing tasks right now, and what is the maximum concurrency allowed?
2. **Queue depth:** How many tasks are waiting to be picked up by a worker?
3. **Task age:** How long have tasks been waiting, or how long have they existed since submission?
4. **Rejections:** How many times could the executor not accept a task under its configured policy?

These four metric groups complement one another. High active workers alone do not prove overload; a spike in queue depth that drains rapidly may simply reflect a short burst. Conversely, low average queue depth can still hide a few badly wedged tasks. Rising rejections indicate intake limits were hit, yet you must check whether the policy threw errors, ran tasks inline on callers, or dropped tasks silently.

| Group | Core Metrics | Operational Question |
|---|---|---|
| Workers | active, pool size, maximum pool size | How much execution capacity is the pool using? |
| Queue | depth, capacity, remaining capacity | Is backlog accumulating? |
| Task age | queue wait, oldest queued age, execution time | How long do tasks wait and are any tasks stuck? |
| Admission | rejected, caller-runs, dropped/discarded | Under overload, how is the system treating new tasks? |

Never collapse these signals into a single opaque "pool health" score. Keep each signal visible to isolate root causes and assess impact.

## 2. Active Threads in ThreadPoolExecutor

`ThreadPoolExecutor` provides several direct inspection methods:

- **`getActiveCount()`:** approximate number of workers actively executing tasks.
- **`getPoolSize()`:** current number of workers in the pool.
- **`getCorePoolSize()`:** configured core worker count.
- **`getMaximumPoolSize()`:** maximum worker limit.
- **`getLargestPoolSize()`:** peak worker count ever reached by the pool.
- **`getTaskCount()`:** approximate total tasks scheduled for execution.
- **`getCompletedTaskCount()`:** approximate total tasks completed.

Snapshot logging example:

~~~java
static void logExecutorSnapshot(ThreadPoolExecutor executor) {
    int active = executor.getActiveCount();
    int poolSize = executor.getPoolSize();
    int core = executor.getCorePoolSize();
    int max = executor.getMaximumPoolSize();

    int queueDepth = executor.getQueue().size();
    int remaining = executor.getQueue().remainingCapacity();

    long taskCount = executor.getTaskCount();
    long completed = executor.getCompletedTaskCount();

    logger.info(
            "pool active={}, poolSize={}, core={}, max={}, "
                    + "queueDepth={}, queueRemaining={}, "
                    + "taskCount~={}, completed~={}",
            active,
            poolSize,
            core,
            max,
            queueDepth,
            remaining,
            taskCount,
            completed
    );
}
~~~

`ThreadPoolExecutor` counters provide approximate snapshots at the moment of invocation. Values can change immediately afterward; never use them as synchronization primitives or hard conditions in business logic.

### Active Does Not Mean Consuming CPU

A worker counts as active whenever it is executing a task inside the executor. The task might be:

- Computing and consuming CPU.
- Waiting on a database or HTTP call.
- Waiting on a lock.
- Waiting on file or socket I/O.
- Performing another blocking operation.

Therefore, high `activeCount` does not imply high CPU utilization. If active count sits near maximum while CPU stays low, inspect thread states, stack traces, connection pool waits, locks, and dependencies. If active count is high while CPU hits quota, runnable threads climb, and throughput plateaus, CPU saturation is much more likely.

### Active Ratio

You can compute a reference ratio:

~~~text
active_ratio = active_threads / maximum_pool_size
~~~

For example, if a pool has a maximum of 8 workers and 6 are active, the active ratio is about 75%. This ratio tracks pool utilization, not CPU utilization, and is not standalone proof of a bottleneck. For pools with dynamic maximums, record the configuration alongside the ratio.

If maximum is 0 or the pool is shut down, handle those cases explicitly to avoid division by zero or misinterpretation.

## 3. Distinguishing Pool Workers from Total JVM Threads

`getPoolSize()` counts only that executor's workers. It is not the total number of platform threads in the JVM.

A JVM can also host threads from:

- HTTP servers and frameworks.
- Garbage collectors and JIT compilers.
- Schedulers and other executors.
- JDBC drivers, HTTP clients, and libraries.
- Threads created directly by application code.
- Runtime background services.

Use `ThreadMXBean` or thread dumps to inspect total threads, `RUNNABLE`/`BLOCKED`/`WAITING` states, and stack traces. Use executor metrics to understand a specific pool. Combine both perspectives when diagnosing.

Even a `RUNNABLE` worker is not necessarily burning CPU at the exact instant sampled; Java thread state does not replace CPU profiling. Use JFR, profilers, or OS/JVM per-thread CPU accounting to identify CPU consumers.

## 4. Queue Depth and Queue Capacity

Queue depth is the number of tasks waiting in the executor's queue. For a `BlockingQueue`, typically read via:

~~~java
int depth = executor.getQueue().size();
int remaining = executor.getQueue().remainingCapacity();
~~~

Interpret queue depth alongside capacity:

- **Bounded queue:** explicit limit; approaching capacity brings the system closer to rejection or triggering its rejection policy.
- **Unbounded queue:** no practical finite queue cap; backlogs keep growing whenever producers outpace consumers.
- **`SynchronousQueue`:** buffers no waiting tasks in the usual sense; handoff succeeds only when a worker immediately receives the task. Queue depth is normally 0, which does not prove the pool is not overloaded.

For bounded queues, you can track:

~~~text
queue_utilization = queue_depth / queue_capacity
~~~

Compute this only when capacity is finite and positive. For unbounded queues or `SynchronousQueue`, never invent a fake denominator to plot a utilization ratio.

### What Does Rising Queue Depth Tell Us?

If arrival rate exceeds worker completion rate, the queue tends to grow. Yet a short spike may drain cleanly right afterward. Key questions to ask:

- Is queue depth climbing steadily across multiple windows?
- Does the queue drain when traffic subsides?
- Is queue wait time rising alongside queue depth?
- How much remaining capacity is left?
- Have rejections started firing?
- Are active workers and CPU already at limits?

A low queue depth does not guarantee low wait times. One stuck task inside a worker can keep the queue small while that task's latency explodes.

### Why Are Unbounded Queues Dangerous?

`Executors.newFixedThreadPool(n)` pairs a fixed worker count with an unbounded queue. When producers submit faster than processing capacity, the queue retains more tasks and their referenced objects. This can cause:

- Heap growth from pending tasks, payloads, closures, and contexts.
- Rising task age and response times.
- Work expiring past deadlines before ever starting.
- Prolonged holding of resources acquired before enqueueing.
- Failure to trigger early rejections that would signal backpressure.

Queues do not manufacture processing capacity. They merely defer when the system must confront a mismatch between arrival and completion rates.

## 5. Task Age: Do Not Count Tasks Alone

Task age measures how long tasks have existed or waited in the system. Define start and end timestamps precisely so dashboards sharing a name do not measure incompatible quantities.

At least four distinct durations are useful:

| Quantity | Calculation | Meaning |
|---|---|---|
| Queue wait | start time − enqueue time | How long a task waited for a worker before starting |
| Execution time | finish time − start time | How long a worker spent executing the task |
| End-to-end task time | finish time − enqueue time | Total time a task spent inside the executor |
| Oldest queued age | now − enqueue time of oldest waiting task | How long the longest-waiting queued task has been waiting |

Measure queue wait and execution time separately. End-to-end time alone hides whether slowness comes from backlog queuing or slow task logic.

### Measuring with a Monotonic Clock

In Java, use `System.nanoTime()` for elapsed intervals. Never use `System.currentTimeMillis()` for durations, because wall-clock time can jump or drift.

Example wrapper measuring queue wait and execution time:

~~~java
final class TimedRunnable implements Runnable {
    private final Runnable delegate;
    private final long enqueuedNanos = System.nanoTime();
    private final Timer queueWait;
    private final Timer executionTime;
    private final Counter taskFailures;

    TimedRunnable(
            Runnable delegate,
            Timer queueWait,
            Timer executionTime,
            Counter taskFailures) {
        this.delegate = delegate;
        this.queueWait = queueWait;
        this.executionTime = executionTime;
        this.taskFailures = taskFailures;
    }

    @Override
    public void run() {
        long startedNanos = System.nanoTime();
        queueWait.record(
                startedNanos - enqueuedNanos,
                TimeUnit.NANOSECONDS
        );

        try {
            delegate.run();
        } catch (RuntimeException | Error failure) {
            taskFailures.increment();
            throw failure;
        } finally {
            executionTime.record(
                    System.nanoTime() - startedNanos,
                    TimeUnit.NANOSECONDS
            );
        }
    }
}
~~~

This example uses Micrometer's `Timer` and `Counter` (`io.micrometer.core.instrument`); imports and registry setup are omitted. Instantiate the wrapper right before calling `execute()` or `submit()` so `enqueuedNanos` matches submission time. Creating the wrapper early and holding it elsewhere inflates measured queue wait inaccurately.

With `submit()`, the executor wraps the `Runnable`/`Callable` in a `FutureTask`. An inner wrapper still measures actual start and finish times, though exceptions are captured by `FutureTask` rather than escaping the worker. To track tasks cancelled before running, instrument cancellation/removal paths as well; `run()` is never called if a task never starts.

### Measuring Oldest Queued Age

To know the oldest waiting task's age, attach an enqueue timestamp to tasks and inspect the oldest entry still in the queue. With FIFO queues, the head of the queue is typically the oldest waiting task, provided queue ordering and wrappers expose that timestamp.

Never scan the entire queue at high scrape frequencies if the queue can grow large. Iterating over large queues adds observation overhead. Maintain a dedicated tracker updated on enqueue/dequeue, or use bounded sampling. Account for cancelled and removed tasks so stale timestamps do not linger in the tracker forever.

## 6. Distinguishing Task Age from Deadlines

Task age is elapsed time. A deadline is the latest point at which a task still holds business value. They are related, not identical.

Suppose an export task has a 30-second deadline:

- Queue wait 2s, execution 5s: finishes within deadline.
- Queue wait 28s, execution 5s: finishes past deadline.
- Queue wait 35s: already expired before a worker starts.

A queue with high task age likely holds expired tasks no longer worth running. When tasks carry deadlines, check expiration before starting processing and skip or cancel per business contract. Never execute expired tasks merely to bump completion counters.

Track:

- Tasks expired before starting.
- Tasks completed past deadline.
- Deadline slack remaining at start time.
- Queue wait p50/p95/p99 relative to the executor's time budget.

## 7. Measuring Rejections and Full-Queue Policies

Rejection triggers when an executor cannot accept a task under its current state and configuration—for example, when shut down or when neither the queue nor worker pool has capacity left.

`ThreadPoolExecutor` takes a `RejectedExecutionHandler`. Built-in policies behave differently:

| Policy | Behavior | Metrics to Record |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Rejection count and cause |
| `CallerRunsPolicy` | Runs task on calling thread if executor not shut down | Caller-runs count (this is backpressure/fallback) |
| `DiscardPolicy` | Silently drops the new task | Discarded task count |
| `DiscardOldestPolicy` | Drops head of queue and retries new task | Evicted task count and retry/submit outcome |

Do not lump every policy into a single "rejection" bucket. With `AbortPolicy`, the task is refused and the caller gets an exception. With `CallerRunsPolicy`, the caller may run the task, slowing producers. With `DiscardPolicy`, the task is dropped quietly. With `DiscardOldestPolicy`, an older queued task is evicted to make room for the new one.

### Counting Rejections with AbortPolicy

Wrap the handler to increment a counter before delegating:

~~~java
LongAdder rejectedTasks = new LongAdder();

RejectedExecutionHandler countingAbortPolicy = (task, pool) -> {
    rejectedTasks.increment();
    new ThreadPoolExecutor.AbortPolicy()
            .rejectedExecution(task, pool);
};

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500),
        threadFactory,
        countingAbortPolicy
);
~~~

The counter increments only when the executor invokes the rejection handler. `AbortPolicy` still throws `RejectedExecutionException` for the caller to handle. Callers must still decide whether to return errors, perform bounded retries, or route work elsewhere.

Imports for `LongAdder`, `RejectedExecutionHandler`, `ArrayBlockingQueue`, and `threadFactory` declaration are omitted. In real applications, register counters with a metrics registry rather than keeping local variables.

### Measuring CallerRunsPolicy

When using `CallerRunsPolicy`, maintain a dedicated metric for tasks executed on caller threads. It signals that the pool pushed work back onto producers. Once shut down, default `CallerRunsPolicy` skips tasks without running them. Distinguish shutdown skips from saturation fallbacks.

### Measuring Discard and DiscardOldest

Task-dropping policies require dedicated counters. With `DiscardOldestPolicy`, count evicted old tasks rather than only handler invocations, since the newly submitted task may succeed on retry. If evicted tasks hold buffers, files, or resource leases, the discard path must clean up ownership properly. Never use task-dropping policies for mandatory work unless another durability or failure-notification path exists.

## 8. Distinguishing Rejections, Caller-Runs, and Task Failures

These outcomes are not interchangeable:

- **Rejected:** the executor refused to admit the task under its admission policy.
- **Caller-runs:** the task executed on the submitting thread instead of a pool worker.
- **Discarded/evicted:** a task was dropped from the system or queue.
- **Task failure:** the task ran and terminated with an error.
- **Cancelled:** the task was requested to cancel or no longer needed.

If dashboards only count `RejectedExecutionException`, silent discards and caller-runs fallbacks go unseen. If they only count task failures, unaccepted work is invisible.

Record separate metrics per outcome and explicitly document the active policy. Whenever changing policies, update dashboard interpretations to match.

## 9. Correlating Metrics to Diagnose Pool Health

A single metric is rarely sufficient. The table below summarizes common patterns:

| Active | Queue Depth / Age | Rejections | Possible Interpretation |
|---|---|---|---|
| Low | Low | None | Pool has spare capacity or low load |
| High | Low | None | Workers are busy; not necessarily overloaded if latency and throughput are good |
| High | Steadily rising | None or rising | Producers outpace capacity; backlog is building |
| High | Near capacity, oldest age rising | Rising | Pool has hit intake limits |
| Low | High and task age high | None | Tasks may be stuck due to stalled workers, locks, or dependencies; or pool misconfiguration |
| High | Low | Caller-runs rising | Producers are running tasks inline because pool refuses more |
| Low | Low | Rejections rising | Check executor shutdown, policy, handoff, or broken instrumentation |
| High | Queue low, execution time rising | None | Tasks run slower due to slow code, slow dependencies, or heavier inputs |

Always cross-check patterns against CPU, thread states, GC, downstream latency, connection pools, and request rates. For instance, high active workers, low CPU, and rising execution time suggest workers waiting on a database. Adding more workers there can overload the connection pool or database further.

## 10. What Charts Belong on a Dashboard?

An operational executor dashboard can be organized into four groups:

**Worker capacity**

- Active workers.
- Current pool size and maximum pool size.
- Active ratio.
- Workers created/replaced if instrumented.
- Total JVM threads and thread states for context.

**Queues and latency**

- Queue depth and capacity.
- Queue utilization for bounded queues.
- Remaining capacity.
- Queue wait p50/p95/p99.
- Oldest queued age.
- Execution time p50/p95/p99.

**Admission and outcomes**

- Rejection rate.
- Caller-runs count/rate.
- Discarded/evicted task count.
- Task failures and cancellations.
- Task completion rate.

**Runtime impact**

- Process/container CPU and CPU throttling.
- Heap used, post-GC occupancy, and allocation rate.
- GC pauses/overhead.
- Connection pool active/pending counts.
- Downstream latency and timeouts.

Align all charts on the same timeline to see causal chains: queue wait rising before rejections; CPU throttling rising with execution time; or connection pool pending counts climbing before active workers saturate.

## 11. Designing Consistent Metric Names and Labels

Metrics can follow a conceptual naming scheme such as:

| Metric | Type | Unit |
|---|---|---|
| `executor_active_threads` | Gauge | threads |
| `executor_pool_size` | Gauge | threads |
| `executor_max_pool_size` | Gauge | threads |
| `executor_queue_depth` | Gauge | tasks |
| `executor_queue_capacity` | Gauge | tasks |
| `executor_queue_wait_seconds` | Histogram/Timer | seconds |
| `executor_task_execution_seconds` | Histogram/Timer | seconds |
| `executor_oldest_queued_age_seconds` | Gauge | seconds |
| `executor_rejected_total` | Counter | tasks |
| `executor_caller_runs_total` | Counter | tasks |
| `executor_discarded_total` | Counter | tasks |
| `executor_task_failed_total` | Counter | tasks |
| `executor_task_completed_total` | Counter | tasks |

These are suggested metric names, not mandatory library identifiers. Follow your monitoring stack's naming conventions.

Keep labels/tags low-cardinality, such as:

- `service`
- `executor_name`
- `workload_type`
- `outcome`
- `rejection_policy`

Never put request IDs, user IDs, task IDs, full URLs, or exception messages into metric labels, as unbounded cardinality explodes metrics memory. Put high-detail fields in controlled logs or traces.

Counters increase monotonically so dashboards compute windowed rates. Gauges report point-in-time snapshots. Histograms/Timers suit queue wait and execution times because percentiles and distributions matter far more than averages.

## 12. Basing Alert Thresholds on Behavior, Not Just Raw Numbers

No universal active ratio or queue utilization threshold fits every executor. Thresholds depend on SLOs, capacity, workload variance, and recovery time.

Useful alert conditions:

- Queue depth grows steadily over multiple windows and queue wait p95 exceeds budget.
- Oldest queued age approaches the task type's deadline.
- Non-zero rejection rate on workloads that do not tolerate rejections.
- Sudden surge in caller-runs paired with climbing request latency.
- Non-zero discarded count for mandatory work.
- Active workers pinned at maximum alongside rising queue age.
- Completion rate lagging arrival rate over a sustained period.
- Worker count dropping unexpectedly or unexpected executor shutdown.

Alerts can be tiered by severity:

- **Warning:** queue age or queue utilization rising while still within recovery margins.
- **Critical:** rejections/discards occurring, deadlines violated, or queue failing to drain.
- **Incident:** sustained backlog growth, loss of critical tasks, or degraded downstream/runtime health.

Add a sustained duration condition (`for` window) to prevent flapping on brief bursts. For short-deadline workloads or discard policies, however, immediate alerting on occurrence may be warranted.

## 13. Example: Calculating Backlog Growth and Drain Time

Suppose an executor completes an average of 400 tasks/second while producers send 520 tasks/second for 2 minutes.

Approximate backlog growth rate:

~~~text
520 - 400 = 120 tasks/second
~~~

After 120 seconds, backlog can grow by:

~~~text
120 x 120 = 14,400 tasks
~~~

This assumes constant arrival and processing rates, all tasks retained in the queue, and zero rejections or cancellations.

After the burst, suppose producers drop to 300 tasks/second while the executor still processes 400 tasks/second. Spare capacity to drain the queue is:

~~~text
400 - 300 = 100 tasks/second
~~~

Ideal drain time:

~~~text
14,400 / 100 = 144 seconds
~~~

Dropping ingress traffic does not mean the pool recovered instantly. Continue monitoring queue depth and oldest queued age until the backlog drains. If tasks expire before running, apply controlled expiration/cancellation instead of keeping stale backlog alive pointlessly.

## 14. Common Observability Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Watching only active threads | Misses waiting tasks and backlog age | Pair active count with queue depth and queue wait |
| Treating active count as CPU usage | Workers may be blocked on I/O or locks | Track CPU and thread states separately |
| Watching only queue depth | One task can stall long even with a small queue | Measure queue wait and oldest queued age |
| Computing depth/capacity for unbounded queues | No finite capacity exists for a ratio | Label queue type and omit utilization when unbounded |
| Counting only `RejectedExecutionException` | Misses caller-runs and silent discards | Instrument each policy and outcome |
| Using task count as waiting tasks | `taskCount` is cumulative/approximate | Use queue size for backlog snapshots |
| Measuring durations with `currentTimeMillis` | Wall clocks can jump | Use `nanoTime` for durations |
| Scanning entire queues on every scrape | Adds overhead on large queues | Use dedicated trackers or bounded sampling |
| Putting task IDs into metric labels | Unbounded cardinality | Put IDs in logs/traces; keep labels coarse |
| Alerting only on high CPU | Pools can stall on I/O, locks, or downstreams | Combine queue age, pool wait, and dependency metrics |

## 15. Instrumentation Rollout Procedure

1. **Name executors:** assign each pool a stable functional name so metrics and logs distinguish them.
2. **Capture worker snapshots:** active, pool size, core/max, and completed task count.
3. **Measure queues:** depth, capacity, remaining capacity, and queue type.
4. **Instrument tasks:** record enqueue, start, and finish timestamps with a monotonic clock.
5. **Instrument rejection policies:** count rejections, caller-runs, discards, and evictions accurately.
6. **Export metrics:** gauges for snapshots, counters for cumulative events, histograms for durations.
7. **Correlate runtime metrics:** CPU, GC, heap, thread states, connection pools, and downstream latency.
8. **Configure alerts:** base on SLOs, deadlines, capacity, and sustained trends.
9. **Test overload:** drive load above capacity to verify queue growth, task age, and policy behavior.
10. **Test recovery:** reduce load and measure backlog drain time alongside expired and dropped task counts.

Keep instrumentation overhead bounded. Metric recording should be lightweight, never make synchronous network calls inside workers, and avoid allocating large objects per scrape. Benchmark heavy task wrappers under representative load.

## 16. Review Checklist

- [ ] Active workers distinguished from total JVM threads and CPU utilization.
- [ ] Pool size, core size, maximum size, and active count collected.
- [ ] Queue depth interpreted alongside queue type and capacity.
- [ ] Queue utilization omitted when capacity is unbounded or undefined.
- [ ] Queue wait and execution time tracked separately.
- [ ] Oldest queued age or a way to detect stalled tasks implemented.
- [ ] Durations measured with `System.nanoTime()`.
- [ ] Rejections counted according to the actual rejection policy.
- [ ] Caller-runs, discards, and evictions metered separately.
- [ ] Task failures, cancellations, and rejections not lumped together.
- [ ] Metric labels kept low-cardinality.
- [ ] Dashboards correlate executors with CPU, GC, heap, and dependencies.
- [ ] Alerts reflect SLOs, deadlines, and backlog trends.
- [ ] Bursts, saturation, rejections, and recovery tested.

Measuring active threads shows how busy workers are; queue depth shows current backlog; task age shows how long work has been waiting; rejections show how the system behaves once capacity runs out. When these metrics are clearly defined, aligned on one timeline, and correlated with CPU, GC, and dependency metrics, operations teams detect pool saturation early, isolate bottlenecks, and select effective load bounds.
