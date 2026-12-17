# Fixing Thread Leaks and Backlogs in Executors

## Lab Objectives

This lab reproduces two bugs that frequently occur together in Java services:

1. Threads or executors are created without an owner managing their lifecycle, causing the live thread count to grow over time.
2. An executor uses an unbounded queue. When submission rate exceeds completion rate, backlog grows continuously, retaining tasks and payloads in heap, lengthening wait times, and potentially leading to OOM.

You will reproduce the bugs, collect evidence, identify thread owners and queue pressure, fix executor configuration, add backpressure, handle cancellation/shutdown, and write tests proving resources return to baseline.

After this lab, you will be able to:

- Distinguish thread leaks, legitimate thread growth, and executor backlogs.
- Use thread dumps, JFR, and thread metrics to locate thread creation sources.
- Measure pool size, active workers, queue depth, queue age, and rejections.
- Explain why default fixed thread pools can retain unbounded queues.
- Design shared executors tied to the service lifecycle.
- Size worker caps and queue capacities based on latency/memory budgets.
- Choose rejection/backpressure policies suited to callers.
- Handle interrupts, `Future` cancellation, and graceful shutdown.
- Detect `ThreadLocal` retention and uncleaned scheduled tasks.
- Write load tests, soak tests, and acceptance criteria for resource recovery.

The lab uses Java 17+ and `ThreadPoolExecutor`. Virtual threads are covered separately because they exist since Java 21 and use a different concurrency-bounding model than platform-thread pools.

## 1. Lab Architecture

~~~text
HTTP request
    |
    v
Admission / validation
    |
    v
Executor.submit(task)
    |
    +------> Worker threads
    |             |
    |             v
    |        Downstream I/O
    |             |
    |             v
    |        Task completion
    |
    +------> Work queue
                  |
                  v
             Queue backlog

Metrics:
pool size / active / queue / oldest age
task wait / run time / rejection
JVM thread count / heap / GC
~~~

Two kinds of resources must be observed simultaneously:

- Threads are workers currently executing or waiting.
- The queue holds accepted work that has not yet started.

When workers block for long periods, the queue can grow even with low CPU. When creating unbounded threads to avoid queueing, thread stacks and native memory can grow until the process or container runs out of resources.

## 2. Preparing the Environment

Build a test service with:

- An endpoint accepting workload and submitting tasks.
- An executor processing the work.
- A mock dependency with controllable processing duration.
- A metrics endpoint or periodic logging.
- A service stop mechanism with graceful shutdown.

Run locally or in an isolated test namespace. Do not generate load against production databases, APIs, or queues.

Record before running:

| Parameter | Value to Record |
| --- | --- |
| JDK | Vendor and version |
| CPU | Available CPUs and container quota |
| Memory | Container limit and JVM max heap |
| Executor | Core/max workers and queue type |
| Workload | Arrival rate, task duration, payload size |
| Dependency | Simulated latency and concurrency cap |
| SLO | Queue wait, task completion, and request latency |

## 3. Creating the Buggy Version: Thread-per-Task

The following code spawns a platform thread for every task without any concurrency bound:

~~~java
void handle(Request request) {
    new Thread(() -> process(request)).start();
}
~~~

When arrival rate rises or processing waits long on I/O, live thread count grows with active work. Each platform thread carries stack/native overhead and participates in scheduling.

If tasks retain request bodies, buffers, trace contexts, or connections while waiting, memory footprint also climbs with concurrency.

Do not use this pattern on request paths with unbounded load. It is suitable only for tiny, finite examples with an explicit lifecycle.

## 4. Creating the Buggy Version: New Executor per Request

Another bug is creating an executor inside a handler without shutting it down:

~~~java
void handle(Request request) {
    ExecutorService executor = Executors.newFixedThreadPool(4);
    executor.submit(() -> process(request));
}
~~~

Every request creates a new pool. Workers can stay alive after the task completes because the executor was never shut down. As traffic increases, the number of pools and threads grows over time.

Characteristics:

- Each executor has its own queue and lifecycle.
- No single place manages total worker count.
- The default thread factory does not auto-terminate the pool after each task.
- There is no `shutdown`/`awaitTermination`.
- Metrics are fragmented and hard to observe.

The proper fix is managing the executor at application/service scope and closing it on service shutdown.

## 5. Creating the Buggy Version: Fixed Thread Pool with Unbounded Queue

`Executors.newFixedThreadPool(n)` uses a fixed worker count and an unbounded queue. If submission outpaces processing, the queue can grow very large:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(8);

void handle(Request request) {
    executor.submit(() -> process(request));
}
~~~

Worker count does not grow unboundedly, but waiting tasks can. Each queued task can retain:

- `Callable`/`Runnable` objects.
- Captured requests or responses.
- Byte arrays/direct buffer references.
- Trace/log contexts.
- Futures and callbacks.
- References to large object graphs.

An unbounded queue turns overload into memory retention and prolonged latency.

## 6. Backlog Model

Let:

- `lambda`: task submission rate.
- `mu`: task completion rate.
- `Q`: number of waiting tasks.

Over a short interval:

\[
\frac{dQ}{dt} \approx \lambda - \mu
\]

If `lambda` exceeds `mu` for a sustained period, the backlog grows. For example, submitting 120 tasks/s while the executor completes only 90 tasks/s:

\[
\Delta Q \approx (120 - 90) \times 60 = 1800
\]

After one minute, the queue can grow by roughly 1,800 tasks if rates hold steady and no rejections occur.

A large queue does not make the service process faster; it only delays when callers see overload and retains extra resources.

## 7. Building a Controlled Backlog Scenario

Simulate a task taking 200 ms with an executor of 8 workers. Under ideal conditions, each worker completes roughly 5 tasks/s; total service rate is around 40 tasks/s before overhead and downstream variance.

If the generator submits 70 tasks/s:

- Workers quickly reach an active count of 8.
- The queue begins to grow.
- Queue wait increases over time.
- Older tasks may expire before starting.
- Payloads remain held in the queue longer.

This is predictable overload from arrival/service rates, not a thread leak.

## 8. Distinguishing Thread Leaks from Executor Backlogs

| Symptom | Thread Leak | Executor Backlog |
| --- | --- | --- |
| Live thread count | Grows and fails to drop reasonably | Can remain stable at pool size |
| Pool active | Does not necessarily hit max | Usually near max |
| Queue depth | May be low or unrelated | Grows over time |
| Thread dump | Many unwanted or identical retained threads | Workers waiting on I/O/locks or actively processing |
| Memory | Stack/native and `ThreadLocal` retention grow | Queued task/payload retention grows |
| After load drops | Leaked threads remain | Queue can drain back to baseline |

Both issues can occur simultaneously. For example, pools may be repeatedly created anew while each pool also builds its own queue.

## 9. Collecting Baseline Thread Counts

The JVM exposes thread counts via `ThreadMXBean`:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

int live = bean.getThreadCount();
int peak = bean.getPeakThreadCount();
long started = bean.getTotalStartedThreadCount();
int daemon = bean.getDaemonThreadCount();
~~~

Monitor:

- Live thread count.
- Peak thread count.
- Total started thread count.
- Daemon/non-daemon counts.
- Thread counts by name/prefix.
- Thread state distribution.

An increasing `totalStartedThreadCount` is normal as workers are created and reused; what is concerning is live count climbing unexpectedly or threads failing to exit after the workload subsides.

## 10. Counting Threads by Name

Name threads by executor/service to make classification easy:

~~~java
ThreadFactory factory = runnable -> {
    Thread thread = new Thread(runnable);
    thread.setName("orders-worker-" + sequence.incrementAndGet());
    return thread;
};
~~~

In production, use `AtomicInteger` or a thread-safe naming mechanism. Thread names should have a stable prefix and an index; avoid embedding user IDs, request IDs, or sensitive data.

Thread names help filter dumps and metrics. Do not use unbounded dynamic names as metric labels.

## 11. Taking Thread Dumps

While an incident is unfolding:

~~~bash
jcmd <pid> Thread.print
~~~

Or:

~~~bash
jstack <pid>
~~~

Capture at least two dumps a few seconds apart. Compare:

- Which threads appear in both dumps?
- Are stacks making progress?
- Which workers are waiting on sockets, JDBC, locks, or `Future`s?
- Are there unexpected thread name prefixes?
- Are there multiple duplicate executor worker groups?
- Which threads hold monitor locks?

A long-lived thread is not automatically a leak; legitimate worker pools usually live for the lifetime of the service. Know the owner and expected lifecycle.

## 12. Reading Thread States Properly

Java thread states:

- `NEW`: created but not yet started.
- `RUNNABLE`: running or ready to run; may include native I/O.
- `BLOCKED`: waiting for a monitor lock.
- `WAITING`: waiting indefinitely for a condition/event.
- `TIMED_WAITING`: waiting with a timeout.
- `TERMINATED`: finished.

Do not equate `RUNNABLE` with CPU-bound. Do not equate `WAITING` with a thread leak. Combine stack traces, CPU samples, lock owners, and I/O metrics.

## 13. Using JFR to Inspect Thread Lifecycles

Java Flight Recorder can capture thread start/end events, execution samples, parks, monitor contention, and socket/file I/O depending on JDK/settings.

Example timed recording:

~~~bash
jcmd <pid> JFR.start name=executor-lab settings=profile duration=120s filename=/tmp/executor-lab.jfr
~~~

In the recording, inspect:

- Thread start/end frequency.
- Thread names and creation stacks if events are available.
- Worker execution samples.
- Thread parks and monitor contention.
- Socket/file I/O durations.
- Allocations during task submission and queueing.

JFR settings and event availability vary by JDK. Verify recording configuration before interpreting missing events.

## 14. Inspecting Executor Metrics

For `ThreadPoolExecutor`, basic numbers:

~~~java
int poolSize = executor.getPoolSize();
int active = executor.getActiveCount();
int largest = executor.getLargestPoolSize();
long completed = executor.getCompletedTaskCount();
long taskCount = executor.getTaskCount();
int queueSize = executor.getQueue().size();
int remaining = executor.getQueue().remainingCapacity();
~~~

These are approximate snapshots that can change immediately after being read. Do not treat multiple separate getters as a transactionally consistent snapshot.

Monitor additionally:

- Submitted count.
- Started count.
- Rejected count.
- Queue wait histogram.
- Task execution histogram.
- Oldest queued task age.
- Cancellation count.
- Shutdown/termination state.

## 15. Measuring Queue Wait and Task Duration

Record timestamps upon submission and when the worker starts:

~~~java
final class TimedTask implements Runnable {
    private final Runnable delegate;
    private final long submittedNanos = System.nanoTime();

    TimedTask(Runnable delegate) {
        this.delegate = delegate;
    }

    @Override
    public void run() {
        long startedNanos = System.nanoTime();
        recordQueueWait(startedNanos - submittedNanos);
        try {
            delegate.run();
        } finally {
            recordExecutionTime(System.nanoTime() - startedNanos);
        }
    }
}
~~~

`System.nanoTime()` is suited for measuring elapsed duration within the same process; do not use it as a wall-clock timestamp or compare across processes.

When using `submit`, the executor wraps tasks in `FutureTask`. You can use `beforeExecute`/`afterExecute` or a custom wrapper, ensuring cancellations and exceptions are recorded accurately.

## 16. Measuring Oldest Queue Age

Queue depth does not tell you how long the oldest task has waited. You can attach an enqueue timestamp to tasks and update oldest age when inspecting the queue head.

Suggested metrics:

- `executor_queue_depth`
- `executor_queue_capacity`
- `executor_queue_wait_seconds`
- `executor_queue_oldest_age_seconds`
- `executor_active_workers`
- `executor_pool_size`
- `executor_completed_total`
- `executor_rejected_total`

Do not iterate the queue too frequently if the queue is large because measuring also consumes CPU. Use sampling or a queue implementation with appropriate instrumentation.

## 17. Identifying the Source of Thread Creation

When live thread count rises:

1. Group threads by name prefix.
2. Compare thread dumps over time.
3. Find thread creation stacks in JFR or a profiler.
4. Search for calls to `new Thread`, `Executors.new*`, `new ThreadPoolExecutor`, and `new ScheduledThreadPoolExecutor`.
5. Check whether executors are stored at application scope or created per request/task.
6. Check `Timer`s, schedulers, client libraries, and framework background workers.
7. Check `ThreadLocal`s or classloaders retaining threads after redeploy.

Focus on the owner and creation path, not just the thread name.

## 18. ThreadLocal Retention in Pooled Threads

`ThreadLocal` values attach to threads. In a pool, workers are long-lived and retain values across tasks if not cleaned up.

Buggy example:

~~~java
static final ThreadLocal<byte[]> REQUEST_BUFFER =
    ThreadLocal.withInitial(() -> new byte[4 * 1024 * 1024]);

void process() {
    byte[] buffer = REQUEST_BUFFER.get();
    use(buffer);
}
~~~

Each worker can retain a 4 MiB buffer for the lifetime of the thread. If the value contains a request context or objects from an old classloader, memory retention becomes even harder to spot.

## 19. Cleaning Up ThreadLocals Properly

~~~java
void process() {
    try {
        RequestContext.set(currentContext());
        handleRequest();
    } finally {
        RequestContext.remove();
    }
}
~~~

Call `remove()` when the task completes, including on exceptions or cancellation. If using a context propagation library, follow the library's contract to restore previous context and clean up in the right order.

Do not call `set(null)` as a general substitute for `remove()`: the entry can still remain in `ThreadLocalMap`.

## 20. Forgotten Scheduled Executors

A `ScheduledExecutorService` created per component without being shut down can keep threads alive after the component stops.

Common sources:

- Retry schedulers.
- Periodic metrics reporters.
- Cache refresh tasks.
- Timeout wheels.
- Background pollers.

Manage schedulers in component lifecycles. Cancel scheduled futures when no longer needed; shut down the scheduler when the component/service closes.

For `ScheduledThreadPoolExecutor`, consider:

~~~java
ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2, threadFactory);
scheduler.setRemoveOnCancelPolicy(true);
~~~

This policy helps remove cancelled delayed tasks from the queue per implementation semantics. It does not replace shutdown and resource cleanup.

## 21. Designing a Shared Lifecycle-Managed Executor

Executors should be created once at application/service scope, injected into components that need them, and closed during the shutdown lifecycle:

~~~text
Application start
      |
      v
Create bounded executor
      |
      v
Inject into handlers/services
      |
      v
Submit tasks during service life
      |
      v
Stop admission on shutdown
      |
      v
Drain / cancel / shutdown
      |
      v
Await termination
~~~

Do not let individual requests create executors. Do not let components shut down a shared executor if they do not own the executor's lifecycle.

## 22. Choosing corePoolSize and maximumPoolSize

For `ThreadPoolExecutor`:

- `corePoolSize`: core workers maintained per policy.
- `maximumPoolSize`: maximum workers.
- `keepAliveTime`: idle duration before workers above core terminate.
- `workQueue`: queue receiving tasks before or during worker creation per executor semantics.

With an unbounded queue, `maximumPoolSize` usually does not grow workers past core size because tasks keep getting queued. For `maximumPoolSize` to take effect once core is busy, the queue must have a finite capacity or use `SynchronousQueue`.

Do not raise `maximumPoolSize` arbitrarily; extra workers can increase concurrency against dependencies and memory usage.

### Note on Virtual Threads (Java 21+)

Virtual threads reduce thread creation cost for blocking I/O workloads, but do not create additional capacity for databases, HTTP providers, file descriptors, or memory. `Executors.newVirtualThreadPerTaskExecutor()` creates one virtual thread per task and provides no bounded work queue.

If each task calls a dependency allowing only 50 concurrent operations, an admission limit is still required:

~~~java
Semaphore downstreamPermits = new Semaphore(50);

if (!downstreamPermits.tryAcquire()) {
    throw new ServiceOverloadedException();
}

try {
    virtualExecutor.submit(() -> {
        try {
            callDownstream();
        } finally {
            downstreamPermits.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    downstreamPermits.release();
    throw rejected;
}
~~~

This illustrates a task running to completion. If the executor is shut down or the task is cancelled before starting, an idempotent lease attached to the task is needed to release the permit exactly once. Virtual threads should not be pooled like platform threads; bound expensive resources with semaphores, rate limits, and bounded admission.

Virtual threads can also retain `ThreadLocal` values and object graphs. Do not treat lower stack overhead as a license to accept an unbounded number of tasks.

## 23. Creating a Bounded ThreadPoolExecutor

Bounded configuration example:

~~~java
int workers = 8;
int queueCapacity = 200;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    namedThreadFactory("orders-worker"),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

In this example:

- At most 8 workers.
- Queue holds at most 200 tasks.
- When both workers and queue are full, submissions are rejected.
- Thread names have a prefix for observability.

Values are illustrative. Size them based on task duration, arrival rate, payload retention, downstream caps, and latency budgets.

## 24. Why ArrayBlockingQueue?

`ArrayBlockingQueue` has a finite capacity and holds at most the configured number of elements. It establishes a hard bound on waiting tasks.

Other options:

- `LinkedBlockingQueue(capacity)`: bounded if capacity is passed; the no-arg constructor has a very large capacity per API semantics.
- `SynchronousQueue`: stores no tasks; submission requires a worker to take directly or spawn a worker per executor policy.
- `PriorityBlockingQueue`: unbounded by default; requires building your own bound if needed.

Choose a queue based on processing order, fairness, memory budget, and rejection semantics. A bounded queue does not guarantee good latency on its own if capacity is too large.

## 25. Estimating Queue Capacity by Latency Budget

If a queue holds `Q` tasks and total worker service rate is `mu`, approximate wait time in the simple case is:

\[
W_q \approx \frac{Q}{\mu}
\]

This is only a rough estimate when task costs are relatively uniform and workers operate steadily.

For example, total service rate 40 tasks/s and queue 200 tasks:

\[
W_q \approx \frac{200}{40}=5s
\]

If the deadline permits at most 500 ms of queue wait, a queue of 200 may be too large even if memory suffices.

Size queue capacity by both memory cap and queue wait SLO; whichever limit is tighter governs.

## 26. Estimating Queue Capacity by Memory Budget

If tasks retain an average of `S` bytes and queue capacity is `Q`:

\[
B_{\text{queue}} \approx Q \times S
\]

For example, 200 tasks retaining an average of 256 KiB each:

\[
B_{\text{queue}} \approx 50\text{ MiB}
\]

This is a payload estimate; object headers, wrappers, captured references, and shared object graphs can change retained heap. Use heap profiling to calibrate.

If payload sizes have a heavy tail, use a conservative percentile or byte-weighted admission rather than relying solely on the average.

## 27. Rejection Policy Is Part of the API

When the executor is full, the service must decide whether to:

- Reject immediately.
- Run the task on the caller thread.
- Drop the task if semantics allow.
- Block the caller with a timeout.
- Return an overload response.
- Push to another durable queue if business semantics allow.

No single policy fits every workload. Rejection must be designed into the endpoint contract and observability.

## 28. AbortPolicy and Handling Rejections

`AbortPolicy` throws `RejectedExecutionException`. Callers must handle it:

~~~java
try {
    executor.execute(task);
} catch (RejectedExecutionException rejected) {
    rejectedCounter.increment();
    throw new ServiceOverloadedException();
}
~~~

For HTTP services, overload can map to 429 or 503 depending on semantics, retry guidance, and ownership. Do not return success if the task was neither accepted nor durably persisted.

Do not log full stack traces for every rejection at high rates; use counters, sampling, and rate-limited logging.

## 29. CallerRunsPolicy Can Cause Deadlocks or Latency Contagion

`CallerRunsPolicy` executes the task on the thread calling `execute`. It provides natural backpressure in some synchronous applications, but is dangerous if the caller is:

- An HTTP event loop.
- A UI/event dispatch thread.
- A thread holding a lock.
- A scheduler thread.
- A thread managing a transaction or scarce resource.

If the task blocks, the caller can block and slow down many other requests. Use it only when the caller is allowed to execute the task and does not violate thread affinity.

Once the executor has shut down, `CallerRunsPolicy` neither runs the task nor throws `RejectedExecutionException`; the task can be silently ignored. If work must not be lost, check lifecycle state and use a policy/caller contract that does not silently drop tasks.

## 30. Do Not Block Event Loops Waiting for Queue Slots

One backpressure approach is a semaphore/permit with a timeout before submission. However, waiting for a permit on an event loop blocks the event loop itself.

In reactive/non-blocking servers:

- Fail fast or return an overload signal.
- Use an async admission mechanism.
- Offload blocking work to a bounded executor.
- Do not call blocking `Semaphore.acquire()` on an event loop.

In servlet/platform-thread request models, timed waits may be acceptable if thread budgets allow and sufficient request deadline remains.

## 31. Admission Control with a Semaphore

A semaphore can bound total accepted work, spanning both queued and in-flight tasks:

~~~java
if (!admission.tryAcquire()) {
    throw new ServiceOverloadedException();
}

try {
    executor.execute(() -> {
        try {
            process();
        } finally {
            admission.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    admission.release();
    throw new ServiceOverloadedException();
}
~~~

This example illustrates synchronous task ownership. If the executor can cancel a task before it starts, you must ensure the permit is still released exactly once. A safer approach is attaching the permit to a task wrapper with atomic completion/release state and handling tasks returned by `shutdownNow()`.

Also note: a `FutureTask` cancelled before running may never invoke the `finally` block of its `Runnable` delegate. Therefore, if a permit is released only inside the delegate's `finally`, cancellation while queued can leak the permit forever. The cancellation path must remove the task and close the lease, or use a task envelope with atomic ownership states distinguishing queued, running, and completed.

## 32. Cancellation Does Not Mean the Task Has Stopped

`Future.cancel(true)` requests interrupting the running thread if possible. It does not force the task to stop if code ignores interrupts or is stuck in an unresponsive native call.

Tasks must:

- Check interrupts at safe checkpoints.
- Use blocking APIs with timeouts.
- Propagate cancellation to child operations.
- Close resources in `finally`.
- Never release buffers/permits while the worker is still using them.

Cancellation is a protocol between caller, task, and resource owner.

## 33. Handling InterruptedException

~~~java
try {
    doBlockingWork();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
} finally {
    cleanup();
}
~~~

If a method can declare `throws InterruptedException`, propagating it so the caller can handle it is usually best. If catching and unable to propagate, restore the interrupt flag after necessary cleanup.

Do not continue looping infinitely after receiving an interrupt during shutdown.

## 34. Future Timeouts While Tasks Keep Running

~~~java
Future<Result> future = executor.submit(task);
try {
    return future.get(300, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw timeout;
}
~~~

The timeout on `get` bounds only how long the caller waits. After `cancel(true)`, the task may keep running if non-cooperative. Do not assume resources are freed the moment `cancel` returns.

Set timeouts on individual I/O calls and end-to-end deadlines; monitor tasks still active after cancellation requests.

## 35. ThreadLocal and Context Propagation

In a pool, threads are reused across many requests. Context must be set/restored/removed cleanly:

~~~java
Context previous = ContextHolder.get();
try {
    ContextHolder.set(requestContext);
    delegate.run();
} finally {
    if (previous == null) {
        ContextHolder.remove();
    } else {
        ContextHolder.set(previous);
    }
}
~~~

If your framework provides context propagation wrappers, use the framework's official mechanism. Avoid copying entire request objects into `ThreadLocal`.

## 36. Thread Leaks via Classloader Retention

In application server or plugin reload environments:

- A thread is created by an application's classloader.
- Its thread context classloader holds a reference to the classloader.
- The thread outlives application undeployment.
- The old classloader cannot be GC'd.

When stopping a component:

- Shut down executors/schedulers owned by the component.
- Stop threads created by the component.
- Clear `ThreadLocal`s.
- Clear context classloaders if required by lifecycle/API and ownership is clear.
- Unregister MBeans/listeners.

Do not arbitrarily alter the context classloader of shared threads; clean up only threads owned by the component.

## 37. Scheduled Tasks and Delayed Queue Retention

Non-terminating periodic tasks can retain components and object graphs. Cancelled delayed tasks may remain in the scheduler queue depending on implementation/policy.

Check:

- Are scheduled futures cancelled?
- Does the scheduler shut down when its owner closes?
- Is remove-on-cancel policy appropriate?
- Do tasks catch exceptions so periodic execution does not stop unexpectedly?
- Do tasks overlap if a previous run has not finished?

Do not create a new scheduler for every refresh.

## 38. Graceful Shutdown of Executors

Basic sequence:

1. Stop accepting new tasks.
2. Call `shutdown()`.
3. Wait for current tasks to finish within a grace period.
4. If the deadline expires, call `shutdownNow()`.
5. Handle unstarted tasks returned by `shutdownNow()`.
6. Close dependencies/clients/resources.
7. Record incomplete states if tasks require recovery.

Example:

~~~java
executor.shutdown();
try {
    if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordNotStarted(neverStarted);
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            log.warn("Executor did not terminate");
        }
    }
} catch (InterruptedException interrupted) {
    List<Runnable> neverStarted = executor.shutdownNow();
    recordNotStarted(neverStarted);
    Thread.currentThread().interrupt();
}
~~~

Durations are illustrative. They must be shorter than the platform's termination deadline and fit the task contract.

## 39. Handling Tasks Returned by shutdownNow

`shutdownNow()` attempts to interrupt running tasks and returns the list of tasks that had not started. It does not guarantee running tasks have stopped.

If task wrappers hold semaphore permits, byte leases, or resource reservations, release reservations for unstarted tasks exactly once. Running tasks release only once cleanup actually completes.

If tasks were persisted in a durable queue/job store, mark them retryable/recoverable per semantics. Do not silently drop unstarted tasks if business logic requires processing them.

## 40. Shutting Down Executors from the Right Owner

A shared executor requires one clear lifecycle owner:

- Application/container creates the executor and shuts it down when the app stops.
- Components receive the executor via dependency injection and do not shut it down if they do not own it.
- Components that create their own private executor must close it when the component stops.
- Never shut down a shared executor from a request handler.

Clear ownership prevents both leaks and accidentally shutting down another component's resources.

## 41. Lab A: Reproducing a Thread Leak

Steps:

1. Run the thread-per-task or executor-per-request version.
2. Apply small load for a period of time.
3. Record live thread count every 5 seconds.
4. Drop load to 0.
5. Wait sufficiently long.
6. Capture two thread dumps.
7. Group threads by name and stack.

Expectations:

- Live thread count grows with requests/pool creation.
- Some threads remain alive after load drops.
- Thread dumps show many worker groups or threads lacking a shutdown owner.
- Thread count does not return to baseline.

Note: if tasks finish and threads exit quickly, the leak may not manifest visibly. Use bounded-wait tasks in the lab to make the lifecycle observable.

## 42. Lab B: Reproducing an Executor Backlog

Steps:

1. Use an 8-worker fixed thread pool with an unbounded queue.
2. Have each task simulate a 200 ms downstream call.
3. Submit 70 tasks/s for 60 seconds.
4. Measure active workers, queue depth, queue age, completion rate, and heap.
5. Stop the generator.
6. Observe queue drain time.

Expectations:

- Active workers quickly hit 8.
- Completion rate stays near the service rate limit.
- Queue depth grows while submission rate exceeds completion rate.
- Queue age climbs.
- Heap retains many tasks/payloads.
- After stopping the generator, the queue gradually drains if tasks can finish.

Do not queue millions of tasks in a small-memory environment; set an abort guardrail before running.

## 43. Lab C: Observing Both Problems Simultaneously

Combine:

- Creating executor-per-request in one code path.
- Using an unbounded queue in another code path.
- Tasks calling a slow mock dependency.

Monitor:

- JVM live thread count.
- Thread counts by prefix.
- Pool active/queue depth.
- Queue wait and execution time.
- Heap used/retained task bytes.
- CPU and runnable threads.

Results may show thread counts rising alongside growing queue backlogs. Classify each executor/thread group individually; do not attribute all symptoms to a single cause.

## 44. Fix 1: Moving the Executor to Application Scope

Replace executor-per-request with a single instance created in the service lifecycle:

~~~java
final class OrderService implements AutoCloseable {
    private final ThreadPoolExecutor executor;

    OrderService(ThreadPoolExecutor executor) {
        this.executor = executor;
    }

    void submit(Order order) {
        executor.execute(() -> process(order));
    }

    @Override
    public void close() {
        executor.shutdown();
    }
}
~~~

In real applications, the framework/container should manage shutdown hooks and await termination. If the executor is injected from an external owner, `OrderService` should not shut it down; this example applies only when the service owns the executor.

## 45. Fix 2: Bounded Queue and Rejection

Replace the unbounded queue with a bounded queue:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

When both workers and queue are full, the service rejects admission. Callers receive an explicit overload error instead of queueing tasks unboundedly.

Queue capacity should be derived from:

- Queue wait SLO.
- Task service time distribution.
- Retained payload bytes.
- Memory headroom.
- Downstream concurrency.
- Burst duration to absorb.

## 46. Fix 3: Timeouts and Deadlines

Every task should receive a deadline or timeout budget. Before starting, if the deadline has expired, drop the task per contract:

~~~java
if (deadline.isExpired()) {
    expiredBeforeStartCounter.increment();
    return;
}
~~~

For I/O, set appropriate connect/read/response timeouts. Do not set a timeout solely for the caller while the background task continues holding workers and connections.

Expired tasks sitting in the queue should be removed or marked cancelled safely; do not let the backlog hold work that is guaranteed to have no remaining value.

## 47. Cancelling Queued Tasks and Removing Them from the Queue

`Future.cancel(false)` can cancel unstarted tasks, though cancelled `FutureTask`s may stay in the queue depending on submission/queue mechanics. You can call `ThreadPoolExecutor.remove(task)` if you hold a reference to the enqueued `Runnable`, or call `purge()` to clear cancelled `Future` tasks.

`remove`/`purge` operations carry cost; do not call `purge` continuously on large queues. Design task wrappers/queues and cancellation paths for controlled cleanup.

If a task is already running, queue removal does not apply; the task must handle cancellation and resource cleanup itself.

## 48. Measuring Backlogs by Time and Bytes

Beyond queue count, measure:

- Queue bytes.
- Oldest task age.
- Queue wait p95/p99.
- Expired-before-start count.
- In-flight task count/bytes.
- Rejected task count.
- Completed throughput.

A queue of 100 tasks can hold 1 MiB or 1 GiB. With uneven payload sizes, combine a byte budget/admission permit alongside queue count.

When a task moves from queue to worker, it still retains memory. Decrement total outstanding bytes only when the task completes or truly drops its payload.

## 49. Testing After Fixing

Rerun the same workload for the same duration:

1. Start from baseline.
2. Ramp load past the service rate.
3. Confirm queue never exceeds capacity.
4. Confirm rejections increase under overload.
5. Confirm thread count never rises past pool cap plus valid background threads.
6. Reduce load.
7. Confirm queue drains and queue age returns to baseline.
8. Confirm active workers drop back to idle levels.
9. Check heap/`ThreadLocal`/resource retention.
10. Shut down the service and confirm executor termination.

The desired outcome is not zero rejections. The right outcome is controlled overload signaling, bounded resources, and recovery once load drops.

## 50. Soak Testing to Catch Slow Leaks

Run a steady workload for an extended duration to detect:

- Live thread count creeping up hour over hour.
- New thread groups appearing after each deploy/reload.
- Queues failing to return to baseline after bursts.
- `ThreadLocal`s retaining large objects.
- Scheduled tasks or timers still running after component stop.
- Connections/FDs not being returned.
- Heap retained set growing despite constant throughput and workload.

Record baseline, midpoint, and endpoint measurements. Compare live thread count, total started count, executor count, and thread names.

## 51. Acceptance Criteria

The lab is complete when:

- Thread counts do not grow linearly with request counts.
- Executor instances have clear owners and lifecycles.
- Pool size never exceeds maximum.
- Queue depth never exceeds configured capacity.
- Overload triggers policy-driven rejection/backpressure.
- Queue wait and oldest age are instrumented.
- Task timeouts/cancels do not prematurely release resources still in use by workers.
- `ThreadLocal`s are cleaned up.
- Graceful shutdown terminates executors within deadline.
- After ramp-down, queues and in-flight work drain.
- No service-owned workers remain alive after termination.
- Results are verified via thread dumps/metrics, not logs alone.

## 52. Troubleshooting When Thread Counts Keep Rising

1. Group live threads by name prefix.
2. Check thread start rates in JFR.
3. Search for executors/schedulers created repeatedly.
4. Check client libraries spawning private background threads.
5. Inspect thread dumps for stacks holding threads.
6. Check shutdown hooks and component lifecycles.
7. Inspect `ThreadLocal`s and context classloaders.
8. Check scheduled futures and timers.
9. Verify whether threads belong to the application or the runtime/container.
10. Repeat testing after fixing owner lifecycles.

Do not attempt to kill threads using deprecated `Thread.stop()`. Stop via cancellation, interrupts, and resource owner lifecycle APIs.

## 53. Troubleshooting When Queues Keep Growing

1. Compare submission rate against completion rate.
2. Check whether active workers hit max.
3. Measure task execution duration and queue wait.
4. Check downstream latency and connection acquisition.
5. Check lock contention and blocking calls.
6. Inspect task cost/payload distributions.
7. Check for retries or duplicate submissions.
8. Check whether workers are experiencing CPU throttling.
9. Reduce admission or increase capacity only if downstream has headroom.
10. Verify queue drains after load drops.

Do not increase queue capacity to mask low service rates. Doing so usually increases queue wait and retained memory.

## 54. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Spawning a thread per request | Threads/native memory grow with load | Shared bounded executor |
| Creating a pool inside a handler | Pool/thread leak | Application-scoped lifecycle |
| Fixed pool with unbounded queue | Backlog retains heap unboundedly | Bounded queue and rejection |
| Monitoring only thread counts | Misses queue saturation | Monitor active, queue, age, wait |
| Monitoring only queue count | Misses large payloads | Queue bytes and byte budget |
| Adding workers when downstream is slow | Increases concurrent calls and waiters | Bulkhead/dependency cap |
| Using `CallerRuns` on an event loop | Blocks event loop | Reject or async admission |
| Swallowing `InterruptedException` | Tasks fail to stop on shutdown | Propagate/restore interrupt |
| Assuming cancel means task stopped | Releases resources too early | Cooperative cancellation |
| Failing to remove `ThreadLocal`s | Workers retain request objects | Cleanup in `finally` |
| Failing to shut down schedulers | Threads and delayed tasks stay alive | Lifecycle owner closes scheduler |
| Shutting down shared executor from a child component | Breaks other components | Define ownership |
| Enlarging queues to avoid rejections | Latency/memory climb | Size caps to SLO and budget |

## 55. Checklist for Fixing Thread Leaks and Executor Backlogs

- [ ] Baseline live/peak/started thread counts recorded.
- [ ] Threads have name prefixes identifying owners.
- [ ] Multiple thread dumps captured during incident.
- [ ] Legitimate workers distinguished from ownerless threads.
- [ ] No threads/executors created on request paths.
- [ ] Executors managed at application/component scope.
- [ ] Pools have appropriate core/max sizes.
- [ ] Queues have finite capacity.
- [ ] Queue capacity derived from latency and memory budgets.
- [ ] Explicit rejection/backpressure policy configured.
- [ ] Event loops never block waiting for queue slots.
- [ ] Submitted/started/completed/rejected counts measured.
- [ ] Queue wait, execution time, and oldest queue age measured.
- [ ] Tasks have timeouts/deadlines and cooperative cancellation.
- [ ] `InterruptedException` handled properly.
- [ ] `ThreadLocal`/context cleaned up.
- [ ] Scheduled tasks and schedulers have clear lifecycles.
- [ ] Unstarted tasks from `shutdownNow` handled.
- [ ] Graceful shutdown has deadlines and `awaitTermination`.
- [ ] Queue/in-flight resources released only after actual owner termination.
- [ ] Load tests confirm bounded behavior under overload.
- [ ] Ramp-down confirms queue drain and stable thread counts.
- [ ] Soak tests show no creeping growth in threads or retained memory.

Fixing thread leaks and executor backlogs requires controlling both lifecycle and admission. Executors must have an owner living alongside the service, both workers and queues must be bounded, and overload must surface through intentional rejection or backpressure. Thread dumps/JFR locate ownerless threads, while queue wait, oldest age, and completion rates reveal whether backlogs are growing. Tasks must honor interrupts/deadlines and clean up `ThreadLocal`s and resources in the right lifecycle; shutdown completes only once executors drain or remaining work transfers to recovery. Verify results with identical before/after workloads, ramp-down, and soak tests.
