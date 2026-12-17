# Slow, Failing, and Overlapping Periodic Tasks

## Objectives

Periodic tasks are commonly used to refresh caches, sync data, check dependency health, clean up expired data, or aggregate metrics. When a task runs longer than its period, throws an exception, or gets registered multiple times, the system can suffer schedule drift, missed runs, accumulating work, or duplicate business operations.

Java provides `ScheduledExecutorService` to schedule one-shot or recurring tasks. The two key periodic modes are `scheduleAtFixedRate()` and `scheduleWithFixedDelay()`. Picking the wrong mode or failing to manage errors can silently halt a task without anyone noticing.

After this lesson, you will be able to:

- Distinguish fixed-rate from fixed-delay scheduling.
- Predict behavior when execution duration exceeds the period.
- Understand why uncaught exceptions escaping a periodic task cancel all subsequent runs.
- Distinguish a single periodic task overlapping itself from overlaps caused by duplicate registration or asynchronous handoffs.
- Design error handling, cancellation, timeouts, and shutdown for periodic tasks.
- Monitor task duration, schedule lag, failures, and skipped runs.
- Keep tasks safe under retries or multi-instance deployments.

The Java snippets below focus on scheduling mechanics and error handling. Helper methods such as `refreshCache()`, `recordFailure()`, or `log.warn()` represent application logic and metrics instrumentation; replace them with real implementations. Imports not directly relevant to the point being explained are omitted.

## 1. ScheduledExecutorService and Periodic Tasks

`ScheduledExecutorService` extends `ExecutorService`, providing time-based scheduling methods:

- `schedule()` runs once after a delay.
- `scheduleAtFixedRate()` runs repeatedly at a fixed cadence.
- `scheduleWithFixedDelay()` runs repeatedly with a delay measured from when the previous run finished.

Example creating a scheduler:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);
~~~

The scheduler has two worker threads to execute due tasks. Worker count determines how many independent tasks can run concurrently; it does not make a single periodic task run in parallel with itself.

`ScheduledThreadPoolExecutor` is the standard implementation. It uses a delay queue to hold tasks whose scheduled time has not yet arrived. If one task runs long, another task may have to wait for a free worker even after its scheduled time passes.

## 2. Fixed-Rate: Keeping Cadence to Expected Start Times

`scheduleAtFixedRate(task, initialDelay, period, unit)` schedules the first run after `initialDelay`, then uses a `period` cadence anchored to the previous run's nominal start time.

Example:

~~~java
scheduler.scheduleAtFixedRate(
    this::refreshMetrics,
    0,
    10,
    TimeUnit.SECONDS
);
~~~

Meaning: the first run is scheduled immediately with 0 delay; subsequent runs target a 10-second cadence.

Suppose the task is scheduled for seconds 0, 10, 20, 30. If the run at second 10 takes 14 seconds, the next run cannot start at second 20 because the previous run is still active. It starts late as soon as the previous run finishes and a worker is free, then continues following the fixed schedule.

### When a Task Runs Longer Than the Period

For a single periodic task registered once, consecutive executions never overlap. If one run exceeds the period:

- The next run starts late relative to its nominal time.
- Once the task finishes, the next due run may start promptly right afterward to catch up.
- Multiple copies of the same periodic task are never run concurrently by the scheduler.

This is an important contract of `ScheduledThreadPoolExecutor` and `ScheduledExecutorService`: consecutive executions of the same periodic task never overlap, and memory effects of one run are guaranteed visible to the next via a happens-before edge.

Fixed-rate fits when target cadence matters, such as sampling metrics every 10 seconds. However, if a task routinely takes longer than its period, it may run almost back-to-back with no pause between runs.

## 3. Fixed-Delay: Waiting After Previous Completion

`scheduleWithFixedDelay(task, initialDelay, delay, unit)` schedules the next run after the previous run finishes plus a pause of `delay`.

Example:

~~~java
scheduler.scheduleWithFixedDelay(
    this::refreshCache,
    0,
    10,
    TimeUnit.SECONDS
);
~~~

If `refreshCache()` takes 14 seconds and `delay` is 10 seconds, the next run starts about 10 seconds after the previous run completes. The interval between start times is roughly 24 seconds.

Fixed-delay fits when:

- Each run must finish before the next starts.
- Processing time varies and a cool-down gap is required after every run.
- Strict wall-clock cadence is unnecessary.
- You want to avoid back-to-back catch-up bursts after one slow run.

### Quick Comparison

| Criterion | Fixed-Rate | Fixed-Delay |
|---|---|---|
| Anchor for next run | Nominal cadence from previous run | Completion time of previous run |
| When task exceeds period | Next run lags; may start promptly to catch up | Next run still waits full `delay` after completion |
| Gap after task finishes | Can approach 0 when behind schedule | Equals configured `delay` |
| Best suited for | Work requiring steady periodic cadence | Work needing a rest gap after each execution |

Neither mode solves infinitely running tasks by itself. Both require timeouts, cancellation, and an appropriate shutdown policy.

## 4. A Single Periodic Task Does Not Overlap Itself

A common misconception is that with a multi-threaded pool and a period shorter than runtime, `scheduleAtFixedRate()` will launch a new copy on another thread before the previous one finishes.

That does not happen for the same periodic task registered once on `ScheduledExecutorService`: successive executions do not overlap. The scheduler may use a different worker for the next run, but only after the prior run completes.

Example:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(4);

ScheduledFuture<?> future =
    scheduler.scheduleAtFixedRate(
        this::reconcile,
        0,
        1,
        TimeUnit.SECONDS
    );
~~~

Even with four workers, `reconcile` within that same future never runs concurrently with itself. The other three workers can run other due tasks.

### When Overlap Still Happens

Overlap can still occur if:

1. The same business job is registered multiple times—for example, calling `scheduleAtFixedRate()` on every component re-initialization.
2. Multiple schedulers or multiple application instances schedule the same job.
3. The periodic task merely dispatches work to another executor and returns; the scheduler sees the run finish while actual work keeps executing.
4. One run spawns asynchronous child tasks and the next periodic tick starts before those children finish.
5. Multiple independent entry points or triggers invoke the same business method.

Always distinguish the lifetime of the `Runnable` managed by the scheduler from the lifetime of asynchronous work initiated by that `Runnable`.

## 5. Asynchronous Handoffs Can Cause Overlap

The following example does not guarantee sequential completion of `refreshData()` runs:

~~~java
scheduler.scheduleAtFixedRate(
    () -> workerExecutor.submit(this::refreshData),
    0,
    5,
    TimeUnit.SECONDS
);
~~~

The scheduler's `Runnable` only submits the task and exits immediately. If `refreshData()` takes 12 seconds while the schedule runs every 5 seconds, `workerExecutor` can end up running multiple refresh tasks concurrently or queuing them up. That is overlap of the actual work, even though the periodic `Runnable` itself did not overlap.

### Approach 1: Run Directly Inside the Periodic Task

If the work can safely run on a scheduler worker, call it directly:

~~~java
scheduler.scheduleWithFixedDelay(
    this::refreshData,
    0,
    5,
    TimeUnit.SECONDS
);
~~~

The scheduler schedules the next run only after `refreshData()` finishes and `delay` elapses.

### Approach 2: Use a Guard When Handoff Is Required

If you must dispatch to another executor, track state so only one execution is active at a time:

~~~java
private final AtomicBoolean running = new AtomicBoolean();

private void triggerRefresh() {
    if (!running.compareAndSet(false, true)) {
        recordSkippedRun();
        return;
    }

    try {
        workerExecutor.submit(() -> {
            try {
                refreshData();
            } finally {
                running.set(false);
            }
        });
    } catch (RejectedExecutionException e) {
        running.set(false);
        recordRejectedRun(e);
    }
}
~~~

The guard must be released inside the `finally` block of the actual task, not immediately after `submit()`. If the executor rejects the task, reset the state as well. In more complex systems, manage state via an abstraction with explicit ownership and cancellation.

This example assumes the task is allowed to start and reach `finally`. If the task can be cancelled or removed from the queue before running, the inner `Runnable`'s `finally` will not run; the owner must handle that cancellation path to release the guard and any held resources.

### Skip or Queue Delayed Runs?

When a run is already active, the next trigger can:

- Skip and increment a skipped metric.
- Coalesce multiple triggers into one pending latest run.
- Queue a single run with a strictly bounded queue.
- Wait with a bounded timeout.

Never queue identical refresh jobs without bound. If the job only needs the latest state, skipping or coalescing triggers is usually better than running every missed tick back-to-back.

## 6. Uncaught Exceptions Halt Periodic Execution

This is the most frequently overlooked rule: if one execution of a periodic task terminates with an exception, all subsequent executions of that task are suppressed.

Example:

~~~java
scheduler.scheduleAtFixedRate(
    () -> {
        refreshCache(); // If RuntimeException is thrown, the recurring schedule stops.
    },
    0,
    30,
    TimeUnit.SECONDS
);
~~~

If `refreshCache()` throws an exception that escapes the `Runnable`, the `ScheduledFuture` completes exceptionally. The scheduler does not automatically schedule the next periodic cycle.

This differs from a one-shot task scheduled with `schedule()`: a one-shot task failing with an exception is simply a single failed run; there are no subsequent cycles to suppress.

### Why Failures Can Be Hard to Spot

A periodic task does not necessarily print exceptions to the console the way applications expect. `ScheduledFuture` captures the exception and completion state. If the application discards the future, never checks for failure, and has no metrics, the job can stop silently.

A telltale sign is seeing normal logs up to the last run, followed by neither success nor failure logs ever again. Track last-start, last-success, last-failure, and future state.

### Observing Failures via ScheduledFuture

~~~java
ScheduledFuture<?> future =
    scheduler.scheduleAtFixedRate(
        this::refreshCache,
        0,
        30,
        TimeUnit.SECONDS
    );
~~~

For a periodic future, `isDone()` becomes `true` when cancelled or terminated exceptionally. Calling `get()` before completion blocks; once terminated exceptionally, `get()` throws `ExecutionException` wrapping the original cause. Never call `get()` on an active periodic future from a thread that must stay responsive, as it can block indefinitely.

You can inspect the future from a health monitor or separate watchdog thread:

~~~java
if (future.isDone() && !future.isCancelled()) {
    try {
        future.get();
    } catch (ExecutionException e) {
        reportPeriodicFailure(e.getCause());
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
}
~~~

If the application self-heals by re-registering the task, prevent duplicate schedules and enforce backoff, retry limits, and lifecycle cleanup.

## 7. Handling Exceptions Under an Explicit Policy

Not every exception deserves the same treatment. Classify them:

- **Transient errors:** downstream timeouts, temporary connection drops, or rate limits. Log, apply backoff, and allow the next cycle if business rules permit.
- **Data or configuration errors:** invalid input, missing credentials, or bad config. It may be better to stop the task and alert rather than looping errors endlessly.
- **Programming errors:** broken invariants or unexpected `NullPointerException`. Make failures loud instead of swallowing them and continuing in a corrupted state.
- **Interrupt/cancellation:** honor stop signals and propagate them per contract.

### Selective Error Handling

Example keeping a periodic task alive on transient failures:

~~~java
private void refreshSafely() {
    try {
        refreshCache();
    } catch (TransientRefreshException e) {
        recordFailure(e);
        log.warn("Cache refresh failed; next cycle may retry", e);
    }
}
~~~

When an exception is caught inside the `Runnable` and the method returns normally, the scheduler considers the run normally completed and schedules the next cycle.

Catch only error types the application knows how to handle. Never catch `Throwable` or swallow all `RuntimeException`s without logging, metrics, or state transitions; doing so hides severe bugs and lets bad state propagate.

### Handling Interruption

If a task is interrupted while waiting:

~~~java
private void refreshSafely() {
    try {
        refreshFromRemote();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
            "Refresh interrupted during shutdown", e
        );
    } catch (TransientRefreshException e) {
        recordFailure(e);
    }
}
~~~

This example treats interruption as a stop signal: it restores the interrupt flag and lets an exception escape, terminating the periodic future. If the application uses another cancellation mechanism, represent stop state explicitly and cancel the future via its owner; never keep scheduling cycles as if the task succeeded.

## 8. Measuring Duration, Lag, and Skipped Runs

A periodic task must be observed as an independent operational component. Logging only when a run starts is insufficient to detect drifting or halted schedules.

Metrics to track:

| Metric | Meaning |
|---|---|
| Run count | Total executions started |
| Success count | Executions completed successfully |
| Failure count | Failed executions |
| Duration | Execution duration per run |
| Schedule lag | Delay relative to scheduled time |
| Last success timestamp | Time of most recent successful run |
| Consecutive failures | Count of consecutive failures |
| Skipped/coalesced count | Triggers skipped or coalesced |
| In-progress | Whether an execution is currently active |
| Queue depth | Tasks waiting in the executor |

For fixed-rate, compute schedule lag as actual start time minus expected start time. For fixed-delay, track actual pause duration and previous completion time. Use a monotonic clock such as `System.nanoTime()` for durations; use wall clock time for display timestamps and log correlation.

### Execution Timing Example

~~~java
private void runMeasured() {
    long start = System.nanoTime();
    recordStarted();
    try {
        refreshCache();
        recordSuccess();
    } catch (TransientRefreshException e) {
        recordFailure(e);
        log.warn("Transient refresh failure", e);
    } finally {
        long elapsed = System.nanoTime() - start;
        recordDurationNanos(elapsed);
    }
}
~~~

The snippet handles only a defined transient exception. Unhandled failures escape and halt the periodic future; duration is still recorded in `finally`.

### Alerting When a Task Stops Running

Alert when:

- Time since last success exceeds the allowed threshold.
- Consecutive failures keep rising.
- Duration approaches or exceeds the period across multiple cycles.
- Schedule lag grows steadily.
- Queue depth or active task counts exceed thresholds.
- `ScheduledFuture` transitions to done unexpectedly.

For critical jobs, health checks should verify the last success timestamp rather than merely checking whether scheduler threads are alive.

## 9. Pool Size and Periodic Tasks Blocking One Another

`ScheduledThreadPoolExecutor` uses `corePoolSize` to control worker count. If a pool has only one thread and one task runs long or blocks, other periodic tasks get delayed even though they are due.

Example:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(1);

scheduler.scheduleAtFixedRate(
    this::slowHealthCheck,
    0,
    5,
    TimeUnit.SECONDS
);

scheduler.scheduleAtFixedRate(
    this::publishMetrics,
    0,
    5,
    TimeUnit.SECONDS
);
~~~

If `slowHealthCheck` occupies the worker for 20 seconds, `publishMetrics` has to wait. Neither task overlaps with its own periodic schedule, yet both contend for the single worker.

### Separating Scheduler and Workers

You can use a small scheduler to trigger work and another executor to run heavy work. When doing so, use guards, bounded queues, or coalescing to prevent asynchronous overlap as shown earlier.

Do not create one scheduler thread per task when there are many tasks. Group tasks by latency and isolation needs: short tasks, long I/O tasks, and CPU-heavy tasks may belong on different executors.

### Limitations of ScheduledThreadPoolExecutor

In `ScheduledThreadPoolExecutor`, `maximumPoolSize` does not function as a useful scaling mechanism the way it does in `ThreadPoolExecutor` with a bounded queue, because the executor uses an unbounded delayed work queue. Size `corePoolSize` and separate schedulers according to how many independent tasks need to run concurrently.

If a task may block long, move I/O or heavy work to a separately managed executor. Always bound queues and concurrency on the receiving executor.

## 10. Calendar Schedules and Misfires

`scheduleAtFixedRate()` uses relative intervals. It works for cadences like every 10 seconds or every 5 minutes, but does not directly express wall-clock schedules like 9:00 AM daily local time.

For daily/weekly schedules, compute the next run from clock and timezone, handle daylight saving time (DST) where applicable, and define a policy when the application was down across a scheduled run.

Cases requiring an explicit policy:

- The application restarts after the scheduled time.
- A task runs past the next scheduled trigger.
- A machine temporarily loses connectivity or the scheduler stops.
- Two instances compute the same scheduled run.
- Local wall-clock time skips or repeats due to DST.

A misfire is a scheduled run that was missed or could not start at its expected time. No single policy fits every business case:

- Run catch-up for every missed trigger.
- Run once to sync up to the latest state.
- Skip missed runs and wait for the next scheduled time.
- Enqueue work into a durable queue for later processing.

Catching up on all missed triggers can cause a load burst upon recovery. For jobs that only need current state, coalescing missed runs into a single run is usually better.

## 11. Multiple Application Instances and Distributed Overlap

An in-JVM scheduler controls tasks only inside that single process. If a service runs three replicas, each replica can register the same periodic task and all three execute the business work.

~~~text
Replica A: scheduler -> refresh
Replica B: scheduler -> refresh
Replica C: scheduler -> refresh
~~~

This is cross-instance overlap, unrelated to the non-overlap guarantee of a single `ScheduledFuture` inside one `ScheduledThreadPoolExecutor`.

When work must run only once system-wide, use distributed coordination:

- Leader election or a leased distributed lock.
- A durable scheduler or job queue with claiming semantics.
- A database lock/lease with expiration and renewal.
- Idempotency keys so retries remain safe.

Distributed locks must handle lease expiration while a slow old worker is still running. Fencing tokens or monotonically increasing versions help target systems reject stale operations from expired owners. Never rely on a JVM-local boolean to enforce single-replica execution.

When a task can safely run multiple times with the same outcome, idempotent design is usually simpler and more resilient than trying to guarantee exactly-once execution via a single lock.

## 12. Cancellation and Periodic Task Lifecycle

`scheduleAtFixedRate()` and `scheduleWithFixedDelay()` return a `ScheduledFuture`. Retain this handle to cancel the schedule when the component or application shuts down:

~~~java
ScheduledFuture<?> refreshFuture =
    scheduler.scheduleWithFixedDelay(
        this::refreshCache,
        0,
        30,
        TimeUnit.SECONDS
    );

// When stopping the component:
refreshFuture.cancel(false);
~~~

`cancel(false)` prevents future executions without interrupting an active run. The current run is allowed to complete.

`cancel(true)` attempts to interrupt the executing thread if one is running. It remains a cooperative request; the task must check interrupts or call interruptible APIs. Never rely on `cancel(true)` to forcibly terminate uncooperative code.

### Removing Cancelled Tasks from the Queue

With `ScheduledThreadPoolExecutor`, you can enable:

~~~java
ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2);
scheduler.setRemoveOnCancelPolicy(true);
~~~

This policy removes cancelled tasks from the queue immediately rather than keeping them until their scheduled delay expires. It is especially helpful when applications frequently create and cancel long-delay tasks.

### Shutdown Policies

`ScheduledThreadPoolExecutor` has policies controlling delayed and periodic tasks after `shutdown()` is called:

- `setContinueExistingPeriodicTasksAfterShutdownPolicy(false)` prevents periodic tasks from continuing after shutdown; this is the default.
- `setExecuteExistingDelayedTasksAfterShutdownPolicy(...)` controls whether already-scheduled one-shot delayed tasks execute after shutdown; the default is typically `true`.

If the application should not execute pending delayed one-shot tasks after shutdown, set the corresponding policy to `false`. Verify exact JDK and implementation behavior rather than assuming defaults.

Example:

~~~java
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.shutdown();
~~~

Closing the scheduler does not automatically close resources held by tasks. Tasks need their own timeouts, cancellation, and cleanup for connections, files, buffers, or locks.

## 13. Designing Safe Periodic Tasks

A well-operated periodic task should have:

**Bounded execution time.** All I/O and lock waits need timeouts. Never let one task wait indefinitely and starve other tasks.

**Clear error policy.** Distinguish transient errors, data errors, and programming bugs. Only keep the schedule running after safely handling known error classes.

**Idempotency.** If tasks can retry or run across multiple instances, re-execution must not multiply unintended side effects.

**Concurrency and queue limits.** Do not let triggers generate unbounded waiting work.

**Cooperative cancellation.** Tasks check interrupts or cancellation tokens and release resources in `finally`.

**Metrics and alerts.** Monitor duration, lag, success, failure, skipped runs, and last success.

**Clear lifecycle.** Keep `ScheduledFuture`, cancel on component stop, and shut down executors with deadlines.

### Example Periodic Task with Guard and Instrumentation

~~~java
public final class CacheRefreshJob {
    private final AtomicBoolean running = new AtomicBoolean();

    public void trigger() {
        if (!running.compareAndSet(false, true)) {
            recordSkipped();
            return;
        }

        long start = System.nanoTime();
        try {
            refreshCache();
            recordSuccess();
        } catch (TransientRefreshException e) {
            recordFailure(e);
            log.warn("Cache refresh failed", e);
        } finally {
            recordDuration(System.nanoTime() - start);
            running.set(false);
        }
    }
}
~~~

This example fits when `trigger()` runs directly on a scheduler worker and executes synchronously within the call. If `trigger()` submits to another executor, move resetting `running` into the `finally` block of the actual worker task. Also distinguish handled transient exceptions from unexpected failures that should halt the schedule and alert.

## 14. Procedure for Investigating Delayed or Stopped Periodic Tasks

When a task stops running on schedule, check in order:

1. Verify the task was registered exactly once.
2. Check `ScheduledFuture.isDone()` and `isCancelled()`.
3. If the future completed unexpectedly, call `get()` from a watchdog thread to inspect the cause.
4. Check logs for exceptions on the last execution.
5. Measure execution duration and schedule lag.
6. Inspect scheduler pool size, active workers, and queue depth.
7. Check whether the task is blocking on network, database, locks, or I/O.
8. Check whether async handoffs to another executor are causing actual work overlap.
9. Check replica counts and per-instance schedules.
10. Check cancellation, shutdown policies, and scheduler lifecycle.

### Thread Dumps

Use `jcmd <pid> Thread.print` to inspect where scheduler workers are:

- `RUNNABLE` inside loops or heavy CPU processing.
- `BLOCKED` waiting on monitor locks.
- `WAITING` or `TIMED_WAITING` waiting on queues, latches, or timers.
- Stacks inside JDBC, HTTP clients, or socket reads indicating I/O waits.

A single thread dump is a point-in-time snapshot. Capture multiple dumps spaced apart to see whether stacks progress or remain wedged. Combine with task duration and downstream timeouts to pinpoint root causes.

## 15. Examples: Choosing Fixed-Rate vs. Fixed-Delay

| Use Case | Recommendation | Reason |
|---|---|---|
| Sampling CPU every 10 seconds | Fixed-rate | Keeps sampling cadence nearly uniform |
| Refreshing cache after previous run finishes | Fixed-delay | Needs a rest interval after each refresh |
| Cleaning up expired data with variable duration | Fixed-delay | Avoids consecutive catch-up runs |
| Emitting heartbeats on a fixed interval | Fixed-rate, with timeouts and metrics | Timing cadence is part of the requirement |
| Data sync that can take several minutes | Fixed-delay or durable scheduler | Avoids piling up runs if one sync runs long |
| Daily 9:00 AM schedule | Calendar scheduler | Needs timezone, DST, and misfire policy |

These recommendations depend on business requirements. Heartbeats, for instance, may carry strict deadlines; measure schedule lag and alert if the scheduler fails to meet the cadence.

## 16. Periodic Task Checklist

- [ ] Fixed-rate or fixed-delay chosen based on business requirements.
- [ ] Understood how tasks slower than the period cause schedule drift.
- [ ] Non-overlap rule of a single periodic future not confused with asynchronously submitted tasks.
- [ ] Duplicate registration within the same process prevented.
- [ ] Multi-replica execution accounted for.
- [ ] Exceptions that continue vs. exceptions that halt the task explicitly defined.
- [ ] `ScheduledFuture` monitored for exceptional completion.
- [ ] Duration, schedule lag, last success, failures, and skipped counts measured.
- [ ] All I/O and lock waits have timeouts.
- [ ] Executor queues and concurrency are bounded.
- [ ] Asynchronous handoffs have explicit guards or coalescing policies.
- [ ] Tasks are idempotent or use distributed coordination when required.
- [ ] `ScheduledFuture` is retained and cancelled according to lifecycle.
- [ ] Scheduler has appropriate shutdown policies and deadlines.
- [ ] Thread dumps checked when tasks slow down or the scheduler stalls.

`ScheduledExecutorService` provides two recurring cadences: fixed-rate tracks nominal scheduled start times, while fixed-delay waits a pause after the previous execution ends. A periodic task never overlaps itself, yet uncaught exceptions suppress future runs; duplicate registrations, async handoffs, and multiple replicas can still cause business-level overlap. Managing futures, timeouts, metrics, idempotency, and shutdown keeps periodic tasks observable and under control.
