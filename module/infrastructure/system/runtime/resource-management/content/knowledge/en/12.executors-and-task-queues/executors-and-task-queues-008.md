# ScheduledExecutorService and Periodic Task Lifecycle

## 1. Periodic Tasks Are Long-Lived Resources

Applications frequently need periodic work: refreshing caches, running health checks, cleaning up temporary files, syncing state, generating reports, or scanning expired data. Java provides `ScheduledExecutorService` to schedule one-shot delayed tasks or recurring periodic tasks.

A periodic task is not just a callback function. It has its own lifecycle, holds a `ScheduledFuture`, retains references to application objects, occupies a slot in a queue, and uses a scheduler thread during execution. Registering a new task on every deploy or request without canceling the old one can lead to duplicate executions, leaked old `ClassLoader` references, growing queues, and wasted CPU.

In the `RUNTIME_RESOURCE_MANAGEMENT` module, schedulers must be managed alongside threads, queues, heap, connections, files, and native resources. This lesson focuses on using `ScheduledExecutorService` and managing the periodic task lifecycle from registration through cancellation or shutdown.

Key questions:

- Should the job run at a fixed cadence or wait an interval after the previous run finishes?
- What happens when a single run takes longer than the expected period?
- If a task throws an exception, do subsequent runs still happen?
- On cancellation, is an in-progress run interrupted?
- Does the queue retain cancelled or unneeded tasks?
- Who owns the scheduler and who is responsible for shutting it down?
- How do we prevent periodic tasks from retaining stale requests, sessions, or `ClassLoader`s?
- How do we observe schedule lag, execution duration, failures, and skipped runs?

## 2. What Schedules Does ScheduledExecutorService Provide?

`ScheduledExecutorService` extends `ExecutorService` and offers four main scheduling methods:

- `schedule()`: runs once after a delay.
- `scheduleAtFixedRate()`: runs periodically at a fixed rate.
- `scheduleWithFixedDelay()`: runs periodically with a fixed delay measured from the end of the previous run.
- Overloads accepting `Runnable` or `Callable` and returning `ScheduledFuture`.

Example of creating a scheduler:

    ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

    ScheduledFuture<?> future = scheduler.schedule(
        this::refreshOnce,
        10,
        TimeUnit.SECONDS
    );

`refreshOnce` is scheduled to run once after roughly 10 seconds. `ScheduledFuture` lets you check status, wait for the result of a one-shot task, or cancel the job.

Do not create a scheduler per request. A scheduler typically belongs to application/service scope and lives for the lifetime of the component requiring those schedules.

## 3. scheduleAtFixedRate vs. scheduleWithFixedDelay

The two periodic methods have different semantics. Picking the wrong one can cause unexpected execution cadences or load spikes.

### 3.1. scheduleAtFixedRate: Keeping a Nominal Start Cadence

`scheduleAtFixedRate(command, initialDelay, period, unit)` attempts to start runs according to nominal schedule times:

    initialDelay
    initialDelay + period
    initialDelay + 2 * period
    initialDelay + 3 * period
    ...

Example:

    scheduler.scheduleAtFixedRate(
        this::publishMetrics,
        0,
        30,
        TimeUnit.SECONDS
    );

This schedule targets a nominal start every 30 seconds. If a run takes 5 seconds, the next run still aligns to the 30-second cadence from the initial schedule. If a run takes longer than `period`, the next run can start late immediately after the previous one completes, and subsequent runs may keep falling behind.

Successive executions of the same periodic task do not run concurrently. If one execution has not finished, the next will not overlap with it. However, when work regularly exceeds `period`, the schedule can no longer maintain the desired cadence.

Use fixed-rate when start timing matters—such as periodic sampling, sending heartbeats, or emitting metrics on a beat. Measure execution duration to know whether tasks frequently overrun `period`.

### 3.2. scheduleWithFixedDelay: Waiting After Previous Completion

`scheduleWithFixedDelay(command, initialDelay, delay, unit)` places a fixed pause between the completion of one run and the start of the next:

    previous run finishes
        |
        v
    wait delay
        |
        v
    start next run

Example:

    scheduler.scheduleWithFixedDelay(
        this::cleanupExpiredFiles,
        5,
        60,
        TimeUnit.SECONDS
    );

If cleanup takes 20 seconds and `delay` is 60 seconds, the next run starts about 60 seconds after the previous run ends. Start-to-start time is therefore roughly 80 seconds.

Use fixed-delay when a rest interval is needed after each execution—such as directory scans, data syncs, or jobs with variable runtime. It avoids trying to catch up to a rigid start-time schedule when work runs long.

### 3.3. Comparison Table

| Criterion | Fixed-Rate | Fixed-Delay |
|---|---|---|
| Schedule anchor | Nominal start timestamps | Completion timestamp of previous run |
| Target cadence | Start-to-start by `period` | End-to-start by `delay` |
| When task runs long | Later runs lag; may fire promptly right after previous finishes | Always waits full `delay` after completion |
| Same periodic task overlap | No | No |
| Best suited for | Heartbeats, sampling, fixed-beat updates | Cleanup, polling needing rest between runs |
| Risk | Sustained schedule drift when task overruns `period` | Effective cycle lengthens if task is slow |

Both modes are affected by scheduler saturation, GC pauses, CPU throttling, and other tasks occupying workers. These are relative execution schedules, not real-time timers.

### 3.4. ScheduledExecutorService Is Not a Civil-Calendar Scheduler

The periodic methods use relative delays/periods. They work well for intervals such as every 30 seconds or every 5 minutes, but do not directly express requirements like "daily at 09:00 Vietnam time."

If you need calendar scheduling accounting for timezones and daylight saving time, use a cron-capable scheduler or compute the next run from `ZonedDateTime` and reschedule. Never translate "daily at 9 AM" into a fixed 24-hour delay if it must track local wall-clock time across timezone or DST transitions.

## 4. What Happens When a Run Throws an Exception?

This is a crucial property of `ScheduledExecutorService`: if any execution of a periodic task terminates with an uncaught exception, subsequent executions of that task are suppressed—they will no longer be scheduled.

Example:

    scheduler.scheduleAtFixedRate(
        () -> {
            refreshCache();
            validateCache();
        },
        0,
        1,
        TimeUnit.MINUTES
    );

If `refreshCache` or `validateCache` throws an exception out of the `Runnable`, the periodic future completes exceptionally and the recurring schedule stops. Later runs never happen.

This can cause a system to silently stop running cleanup or synchronization after a transient glitch.

### 4.1. ScheduledFuture Captures the Failure

For a periodic task, `get()` does not return a normal result while the schedule remains active. If the task fails, `get()` throws `ExecutionException`; if cancelled, it throws `CancellationException`. You can inspect `isDone()` and `isCancelled()`, or run a dedicated monitor to detect schedules that halted unexpectedly.

Never call `get()` on a periodic future from a monitoring thread unless you intend to block indefinitely while the task continues running normally.

### 4.2. Catching Errors at the Task Boundary

If a task should continue to the next cycle after a recoverable error, handle the exception at the `Runnable` boundary:

    Runnable guardedTask = () -> {
        try {
            refreshCache();
        } catch (RecoverableRefreshException error) {
            recordFailure(error);
        }
    };

    scheduler.scheduleWithFixedDelay(
        guardedTask,
        0,
        1,
        TimeUnit.MINUTES
    );

This example catches only exceptions classified as recoverable. You can log, increment metrics, apply backoff, or mark degraded status. Do not catch all `Throwable` and ignore them; severe errors like `OutOfMemoryError` or VM errors can make continuing unsafe.

### 4.3. Distinguishing Schedule Continuation from Operation Retries

Keeping a periodic schedule alive does not mean retrying a failed operation immediately. When a dependency is failing, retrying every cycle can add load. Classify errors, enforce timeouts, apply backoff, and cap retry budgets.

For example, a sync job runs every minute. If a remote call fails once, the next scheduled cycle can try again. If faster retries are needed, build bounded retry logic with a max attempt count and deadline; never spin in an unbounded retry loop inside a scheduler thread.

### 4.4. Do Not Let One Failing Task Break Other Critical Schedules

When independent jobs share a scheduler, an exception from one periodic future stops only that schedule—it does not automatically cancel other tasks. However, a misbehaving task can hog a worker, delay other tasks, or flood logs with repeated failures.

Track per-job metrics: last success time, last failure time, consecutive failure count, and schedule state. Seeing live scheduler threads does not prove every periodic job is still running.

## 5. Canceling Tasks and What `cancel` Means

`scheduleAtFixedRate` and `scheduleWithFixedDelay` return a `ScheduledFuture`. Callers can invoke `cancel`:

    boolean cancelled = future.cancel(false);

`cancel(false)` prevents future runs without requesting interruption of an in-progress run. If the task is currently executing, it is normally allowed to finish.

    boolean cancelled = future.cancel(true);

`cancel(true)` attempts to interrupt the currently executing thread if possible. This is purely a cooperative signal; the task must check interrupts or call interruptible APIs. Native calls, blocking I/O, or non-interruptible libraries may continue running.

### 5.1. Cancellation Does Not Mean Immediate Stop

The boolean returned by `cancel` indicates whether the future transitioned to cancelled per `Future` semantics. It does not guarantee side effects ceased instantly.

If a task writes files, updates a database, or calls native libraries, design safe cancellation:

- Check interrupts at sensible boundaries.
- Enforce timeouts on I/O and dependencies.
- Close owner-held resources once cancellation is confirmed.
- Prevent tasks from writing after the owner has closed its context.
- If an operation cannot abort safely, wait for completion up to a deadline before cleaning up.

### 5.2. Handling InterruptedException Properly

If a task uses interruptible APIs such as `sleep`, `take`, or `await`, `InterruptedException` can be thrown. Depending on contract, exit cleanly or restore the interrupt flag when not propagating further:

    try {
        performInterruptibleWork();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return;
    }

Never catch `InterruptedException` and keep looping as if nothing happened. Doing so prevents `shutdownNow` or `cancel(true)` from stopping the task properly.

### 5.3. Canceling When a Job Is No Longer Needed

When configuration reloads, a tenant is removed, or an application reloads, cancel the old schedule before registering a new one. Otherwise, two versions can run concurrently and produce duplicate side effects.

Track `ScheduledFuture` instances by owner and job key. When replacing a schedule, cancel the old future, update the registry, and schedule the new future under proper synchronization.

## 6. Queue and Memory Retention of ScheduledThreadPoolExecutor

`Executors.newScheduledThreadPool` creates a `ScheduledThreadPoolExecutor`. Internally, pending tasks live in a delayed work queue. This queue is not bounded like a `ThreadPoolExecutor` configured with `ArrayBlockingQueue`.

### 6.1. Cancelled Tasks May Remain in the Queue

By default, a cancelled periodic or delayed task may stay in the delayed queue until its scheduled time arrives or the queue is cleaned. Meanwhile, it retains its `Runnable`, closures, and object graphs.

`ScheduledThreadPoolExecutor` provides a remove-on-cancel policy:

    ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

    scheduler.setRemoveOnCancelPolicy(true);

Enabling this policy removes cancelled tasks from the queue immediately, reducing retention when applications frequently reschedule or cancel long-delay tasks.

Do not hold thousands of cancelled `ScheduledFuture` handles in an application registry forever. Drop references to futures once cleanup finishes and tracking is no longer needed.

### 6.2. Unbounded Queue Increases Schedule-Sprawl Risk

Every scheduled call creates an entry held in the scheduler. If an application registers schedules per request or per user without limits, task counts can grow with traffic or user base.

Before registering schedules, bound job counts, deduplicate by key, and cancel schedules when business entities expire. When schedule counts are large, consider a central scheduler scanning deadlines or a dedicated job system with persistence and admission control.

### 6.3. Core Pool Size Controls Scheduler Concurrency

`ScheduledThreadPoolExecutor` primarily uses `corePoolSize` to control execution threads. `maximumPoolSize` does not expand capacity as many expect because its delayed queue is unbounded.

If long tasks run on a small scheduler, other tasks get delayed. Adding threads improves concurrency for independent tasks, yet also increases stack memory, context switching, and concurrent load on dependencies.

Do not treat a scheduler as an unbounded worker pool. Size threads based on how many independent jobs must run concurrently and their actual durations.

## 7. Separating Scheduling from Heavy Execution

Scheduler threads should primarily decide when work starts. If a task performs long I/O, heavy CPU work, or waits on dependencies, it ties up a scheduler worker and delays other schedules.

One pattern is having the scheduler dispatch work to a separate executor:

    ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(1);

    ExecutorService workers =
        new ThreadPoolExecutor(
            4,
            4,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(100),
            new ThreadPoolExecutor.AbortPolicy()
        );

    scheduler.scheduleWithFixedDelay(
        () -> workers.execute(this::runHeavyJob),
        0,
        1,
        TimeUnit.MINUTES
    );

The worker executor uses a bounded queue to cap load. However, this snippet can submit a new job every minute even while the previous job is still executing. If processing takes longer than the interval, multiple runs of the same job can overlap in the worker pool.

### 7.1. Preventing Overlap During Asynchronous Dispatch

You can use an `AtomicBoolean` so only one instance of the job runs at a time:

    AtomicBoolean running = new AtomicBoolean();

    Runnable trigger = () -> {
        if (!running.compareAndSet(false, true)) {
            recordSkippedRun();
            return;
        }

        try {
            workers.execute(() -> {
                try {
                    runHeavyJob();
                } finally {
                    running.set(false);
                }
            });
        } catch (RejectedExecutionException rejected) {
            running.set(false);
            recordRejectedRun(rejected);
        }
    };

If submission is rejected, reset `running`. Otherwise, the job gets stuck in the running state and every subsequent trigger is skipped.

Skipping a trigger while the previous run is active is just one option. Depending on business needs, you can coalesce multiple triggers into a single follow-up run, keep a pending flag, or enqueue jobs into a durable queue.

### 7.2. Defining an Overload Policy

When the worker queue is full, decide whether to:

- Skip the run and record a metric.
- Coalesce multiple triggers into one run.
- Keep only the latest run.
- Retry submission with backoff and deadline.
- Persist the job to a durable queue for later execution.

Never blindly use `CallerRunsPolicy` for a scheduler. When the worker queue fills, it runs heavy work directly on the scheduler thread, blocking every other schedule.

### 7.3. CPU-Bound vs. I/O-Bound

If periodic work is CPU-bound, balance worker count against CPU quotas and request workloads. If I/O-bound, concurrency can be higher, yet connections, file descriptors, and downstream load must remain bounded.

Do not size solely from host core counts when running inside a container with a smaller quota. Monitor CPU throttling and primary request latency when raising worker counts.

## 8. Shutdown Policies of ScheduledThreadPoolExecutor

Shutdown is part of the lifecycle, not an optional step on application exit.

### 8.1. shutdown()

`shutdown()` stops admitting new tasks while letting already-accepted tasks proceed according to shutdown policies. It does not automatically interrupt running tasks.

`ScheduledThreadPoolExecutor` exposes relevant policies:

- `executeExistingDelayedTasksAfterShutdownPolicy`: whether pending one-shot delayed tasks are allowed to run after shutdown.
- `continueExistingPeriodicTasksAfterShutdownPolicy`: whether periodic tasks continue after shutdown.

By default, one-shot delayed tasks are allowed to run after shutdown while periodic tasks do not continue. You can set them explicitly:

    scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
    scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);

For services requiring fast shutdown without running pending delayed work during teardown, set delayed-task execution to `false` before calling `shutdown()`.

### 8.2. shutdownNow()

`shutdownNow()` attempts to stop running tasks via interrupt and returns a list of unstarted tasks. It cannot force native calls or uncooperative code to stop instantly.

Returned tasks may hold command objects retaining data. If the application owns those tasks, clean up prepared-but-unprocessed state according to the business contract.

### 8.3. Awaiting Termination with a Deadline

Shutdown pattern:

    scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
    scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
    scheduler.shutdown();

    try {
        if (!scheduler.awaitTermination(30, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = scheduler.shutdownNow();
            cleanupUnstartedTasks(neverStarted);

            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                recordShutdownTimeout();
            }
        }
    } catch (InterruptedException interrupted) {
        List<Runnable> neverStarted = scheduler.shutdownNow();
        cleanupUnstartedTasks(neverStarted);
        Thread.currentThread().interrupt();
    }

This is an illustrative skeleton. `cleanupUnstartedTasks` must match the command types; do not assume every `Runnable` shares the same cleanup logic. Wait deadlines should align with service shutdown budgets and orchestration platform timeouts.

### 8.4. Shutting Down in Proper Owner Order

When a scheduler dispatches tasks to a worker executor, stop triggers before shutting down workers. Shutting down workers first causes the scheduler to keep submitting into rejections.

A generally sound order:

1. Stop registering new schedules.
2. Cancel periodic futures or shut down the scheduler per policy.
3. Wait for the scheduler to stop emitting triggers.
4. Shut down the worker executor.
5. Await worker completion within a deadline.
6. Cancel/clean up unstarted tasks and associated resources.
7. Clear registries, callbacks, and references to application contexts.

Exact order depends on tasks and dependencies. Never close connection pools or clients while workers are still using them.

## 9. ThreadFactory and Scheduler Thread Context

`ThreadFactory` governs how threads are created: name, daemon flag, priority, uncaught exception handler, and context classloader.

Example:

    ThreadFactory factory = runnable -> {
        Thread thread = new Thread(runnable, "cache-refresh");
        thread.setDaemon(false);
        thread.setUncaughtExceptionHandler((t, error) ->
            logSchedulerFailure(t.getName(), error)
        );
        return thread;
    };

    ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2, factory);

Thread names aid readability in thread dumps and profilers. `UncaughtExceptionHandler` helps observe exceptions escaping tasks, though it does not replace exception handling inside periodic `Runnable`s.

### 9.1. Daemon Threads Do Not Replace Shutdown

Daemon threads do not prevent JVM exit when only daemon threads remain. That does not mean resources are cleaned up properly. If a scheduler owns files, sockets, native handles, or active writes, process exit can cut work short mid-flight.

Choose the daemon flag based on service and container semantics. Whether daemon or non-daemon, always shut down executors explicitly.

### 9.2. Context ClassLoader and ThreadLocal

Long-lived scheduler threads can retain an application's context classloader or `ThreadLocal` values. If a scheduler is created inside a web application and not shut down on undeploy, its threads can pin the old `ClassLoader`.

When running tasks under an altered context, restore the TCCL in `finally`. Clear `ThreadLocal`s at task boundaries whenever frameworks or application code attach context to workers. When a scheduler belongs to a shared container, follow the container's context propagation and cleanup APIs.

## 10. Designing Periodic Tasks with Timeouts and Retries

Periodic tasks often call databases, HTTP services, filesystems, or caches. Each run must bound execution time and resource usage.

### 10.1. Dependency Timeouts

Enforce connect timeouts, read timeouts, and overall deadlines on calls inside tasks. If a single run hangs indefinitely, the scheduler thread may never execute the next schedule.

For tasks running directly on the scheduler, an untimed I/O call delays all other jobs in the same pool. When dispatched to workers, a hung task still occupies a worker, connection, and queue capacity.

### 10.2. Bounded Retries

Retries require:

- Maximum attempt count.
- Increasing backoff.
- Jitter when multiple instances may retry together.
- Overall deadline.
- Classification of retryable vs. non-retryable errors.
- Idempotency if operations have side effects.

Never nest unbounded retries inside a periodic task. A single outage can cause every cycle to launch a cascade of retries, overloading the dependency.

### 10.3. Multiple Replicas Running the Same Schedule

If an application runs 10 replicas and each registers the same periodic task, the system executes 10× the work per cycle. That suits local metrics, but is dangerous for global cleanup or sending a one-time report.

When only one instance may run a job, use leader election, a leased distributed lock, or a centralized job scheduler. Leases need expirations and fencing tokens if work can outlast a lease; never rely on an in-heap boolean inside individual replicas.

If each replica handles a separate partition, define partition ownership clearly to prevent duplication or gaps.

## 11. Managing Schedule Counts and Configuration Changes

One scheduler can serve multiple periodic jobs, provided registration and cancellation are managed by owner.

### 11.1. Idempotent Registration by Job Key

When configuration reloads multiple times, do not blindly register duplicate schedules. Keep a registry keyed by job key:

    Map<String, ScheduledFuture<?>> jobs =
        new ConcurrentHashMap<>();

When replacing a schedule, cancel the old future and install the new future atomically. If multiple threads update configuration concurrently, synchronize or use compute/replace logic so two schedules are never created for the same key.

### 11.2. Do Not Retain ScheduledFutures Indefinitely

The registry should hold only futures still under management. Remove entries when jobs are deleted or completed. When tasks are cancelled, enable remove-on-cancel policy and clear future references to avoid retaining object graphs.

### 11.3. Rebuilding Schedules After Restart

`ScheduledExecutorService` is an in-memory scheduler. Registered schedules do not survive process restarts. If jobs must not be lost on restart, store schedules and state in a durable store or use a dedicated job scheduler.

Never confuse an in-JVM periodic task with a durable workflow. An in-memory periodic task can be missed during stops, kills, or node failovers.

## 12. Observing Schedulers and Detecting Delayed Schedules

A healthy scheduler needs metrics beyond live thread counts.

Track:

- Number of registered periodic jobs.
- Tasks in the delayed queue.
- Active thread count and pool size.
- Runtime per execution.
- Scheduled time vs. actual start time.
- Task duration and completion time.
- Success, failure, rejected, skipped, and cancelled counts.
- Timestamp of last success.
- Consecutive failures and job health state.
- Shutdown duration and tasks still alive past deadline.

### 12.1. Schedule Lag

Schedule lag is the difference between expected start time and actual start time. Rising lag can indicate:

- Scheduler thread pool is too small.
- Other tasks are running too long.
- CPU quota throttling.
- GC pauses or safepoints.
- Host CPU starvation.
- A periodic task consistently overrunning its period.
- Threads blocked in I/O or locks.

For fixed-rate tasks, keep the expected timestamp to compute lag. For fixed-delay tasks, the next run is computed from completion time, so track duration and delay separately.

### 12.2. Queue Size Alone Is Insufficient

`ScheduledThreadPoolExecutor`'s queue holds tasks scheduled for future execution times. A large queue size may simply reflect many valid future schedules rather than an overdue backlog.

Inspect remaining delays, overdue task counts, schedules per owner, and duplicate registrations. Queue size by itself does not reveal whether the scheduler is keeping up.

### 12.3. Thread Dumps

Thread dumps show what scheduler threads are doing:

- Executing inside job methods.
- Waiting on databases or sockets.
- Blocked on monitors.
- Waiting on queues or sleeping.
- Stuck inside native calls.

Capture multiple spaced snapshots to verify whether tasks are progressing or wedged. Combine with task duration and schedule lag to pinpoint the offending job.

## 13. Example: Periodic Job Design with Lifecycle

The following example illustrates a component owning a scheduler, a periodic job, and cleanup on close:

    public final class CacheRefreshService implements AutoCloseable {
        private final ScheduledThreadPoolExecutor scheduler;
        private final AtomicBoolean closed = new AtomicBoolean();
        private ScheduledFuture<?> future;

        public CacheRefreshService() {
            ThreadFactory factory = runnable ->
                new Thread(runnable, "cache-refresh");

            scheduler = new ScheduledThreadPoolExecutor(1, factory);
            scheduler.setRemoveOnCancelPolicy(true);
            scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
            scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
        }

        public synchronized void start() {
            if (closed.get()) {
                throw new IllegalStateException("Service is closed");
            }
            if (future != null && !future.isCancelled()) {
                return;
            }

            future = scheduler.scheduleWithFixedDelay(
                this::runSafely,
                0,
                1,
                TimeUnit.MINUTES
            );
        }

        private void runSafely() {
            if (closed.get()) {
                return;
            }

            try {
                refreshCacheWithTimeout();
                recordSuccess();
            } catch (RecoverableRefreshException error) {
                recordFailure(error);
            }
        }

        @Override
        public synchronized void close() {
            if (!closed.compareAndSet(false, true)) {
                return;
            }

            if (future != null) {
                future.cancel(true);
                future = null;
            }

            scheduler.shutdown();
            try {
                if (!scheduler.awaitTermination(20, TimeUnit.SECONDS)) {
                    scheduler.shutdownNow();
                }
            } catch (InterruptedException interrupted) {
                scheduler.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

This is an illustrative skeleton; `refreshCacheWithTimeout`, `recordSuccess`, and `recordFailure` are application-specific. In production, ensure timeouts actually apply to I/O/dependencies and clean up resources in `finally`. If `close()` must wait for an active refresh to finish before freeing caches/clients, coordinate lifecycle synchronization so resources are not closed mid-use.

If tasks dispatch to another worker executor, the component must own and shut down both executors in proper order.

## 14. Common Mistakes

1. Creating a new scheduler per request or reload without shutting down the previous one.
2. Using `scheduleAtFixedRate` for jobs that regularly overrun and expecting exact start-beat cadence.
3. Using `scheduleWithFixedDelay` while expecting fixed wall-clock start times.
4. Failing to catch appropriate exceptions at the periodic task boundary, causing future runs to be suppressed.
5. Catching `Throwable` and ignoring it, masking critical failures.
6. Calling `cancel(false)` and assuming an active run has stopped.
7. Calling `cancel(true)` when tasks ignore interrupts or dependencies lack timeouts.
8. Leaving cancelled tasks in the queue retaining closures/object graphs longer than necessary.
9. Registering a schedule per user without bounding job counts.
10. Running long CPU/I/O work directly on scheduler threads, delaying other schedules.
11. Dispatching to workers without overlap guards, allowing the same job to run concurrently.
12. Using `CallerRunsPolicy`, forcing scheduler threads to run heavy work when worker queues fill.
13. Shutting down only the scheduler while forgetting worker executors, connections, or native contexts.
14. Not restoring TCCL or clearing `ThreadLocal`s, causing retention and classloader leaks.
15. Assuming a single-process schedule runs once system-wide; multiple replicas execute the same job.
16. Not measuring schedule lag, task duration, and last-success time, causing silent halts to go unnoticed long after happening.

## 15. Review and Operations Procedure

When adding or modifying a periodic job, confirm:

1. Whether the job is one-shot, fixed-rate, fixed-delay, or calendar-scheduled.
2. The scheduler owner and owner lifecycle.
3. Appropriate initial delay, period/delay, and time units.
4. Measured runtime and enforced dependency timeouts.
5. Behavior when the task throws an exception.
6. Retry policy and backoff if needed.
7. Whether cancellation interrupts active runs or only prevents future runs.
8. Whether async worker dispatch could introduce overlap.
9. Job count limits and queue/admission controls.
10. Enabling remove-on-cancel when using `ScheduledThreadPoolExecutor` with frequent cancellations.
11. Shutdown policies for delayed and periodic tasks.
12. Proper teardown order across scheduler, worker pool, and resources.
13. Restoring TCCL, clearing `ThreadLocal`s, and removing callbacks/registries.
14. Measuring queue, active threads, schedule lag, duration, failures, and last success.
15. Testing exceptions, timeouts, cancellation, overload, config reloads, and shutdown.
16. Across multiple replicas, whether the job runs per node or requires a single global owner.

`ScheduledExecutorService` fits in-memory schedules within a single process. To use it safely, pick fixed-rate or fixed-delay according to business semantics, handle exceptions so schedules do not silently stop, cancel tasks by owner, and shut down executors with deadlines. Monitoring queues, threads, task durations, and schedule lag catches drifting schedules before they impact primary application work.
