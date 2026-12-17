# Caller-Runs and Its Impact on Submitting Threads

`CallerRunsPolicy` is a rejection policy of `ThreadPoolExecutor`. When the executor cannot accept more tasks, this policy can execute the task directly on the thread that called `execute()` or `submit()`. That behavior creates natural backpressure: the submitting thread must spend time executing the work instead of continuing to submit more.

However, a rejected task executes in the caller's context. If the caller is a request thread, event loop, scheduler, a thread holding locks, or a thread inside a transaction, synchronous task execution can alter latency and behavior across that entire component. `CallerRunsPolicy` is also not a hard cap on total concurrency: when multiple callers submit concurrently, multiple rejected tasks can run concurrently across those submitting threads.

Using this policy safely requires knowing exactly when it triggers, which thread runs the task, what resources the caller holds during execution, and what happens once the executor is shut down.

## 1. When Does Rejection Happen?

`ThreadPoolExecutor` manages workers and a task queue. When `execute()` is called, the executor attempts to hand the task to a worker or place it in the queue based on its current state and configuration. Rejection can occur when:

- The executor is running, workers have reached `maximumPoolSize`, and the queue cannot accept more tasks.
- The executor has shut down or is stopping, so it no longer accepts new tasks.
- A zero-capacity queue, such as `SynchronousQueue`, cannot hand off the task to a waiting worker and the executor cannot create more workers.
- A specific configuration or queue causes enqueueing to fail while the executor is at its worker limit.

Rejection does not mean the task ran or failed in business logic. It simply means the executor could not accept the task through its normal path and delegated the decision to `RejectedExecutionHandler`.

### 1.1. Bounded Executor Example

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.CallerRunsPolicy());
```

This pool has up to 8 workers and a queue of up to 100 tasks. When all 8 workers are busy and the queue is full, the next task is rejected and `CallerRunsPolicy` can execute it on the submitting thread. The numbers are illustrative; worker counts and queue capacity must be chosen based on CPU, memory per task, wait times, and SLOs.

### 1.2. General Flow

```mermaid
flowchart TD
    A[Caller calls execute task] --> B{Can executor accept task?}
    B -->|Workers below core| C[Create worker to run task]
    B -->|At core workers| D{Queue accepts task?}
    D -->|Yes| E[Task waits in queue]
    D -->|No| F{Can create worker up to max?}
    F -->|Yes| G[Create worker to run task]
    F -->|No| H[RejectedExecutionHandler]
    B -->|Executor shut down| H
    H --> I{CallerRunsPolicy and executor not shut down?}
    I -->|Yes| J[Task runs on caller thread]
    I -->|No| K[Task is not run by this policy]
```

The diagram outlines the high-level flow. Exact details of worker creation, queuing, and re-checking running state depend on the `ThreadPoolExecutor` implementation; what matters to callers is that the rejection handler can execute synchronously right inside the submission call.

## 2. What Does `CallerRunsPolicy` Do?

The standard JDK policy has this core behavior:

```java
public static class CallerRunsPolicy implements RejectedExecutionHandler {
    public void rejectedExecution(Runnable task, ThreadPoolExecutor executor) {
        if (!executor.isShutdown()) {
            task.run();
        }
    }
}
```

When the executor is not shut down, `task.run()` is invoked directly on the thread handling the rejection call. No new worker is created for that task. The caller returns only after `run()` completes or throws an exception.

Once the executor is shut down, the standard implementation neither runs the task nor throws an exception; the task is silently skipped. This is a critical difference from `AbortPolicy`. If the application needs to know a task was not accepted during shutdown, do not rely on the default `CallerRunsPolicy` without additional controls.

### 2.1. `execute()` Becomes a Synchronous Call on Rejection

Example:

```java
void handleRequest(Request request) {
    executor.execute(() -> generateReport(request));
    writeAcceptedResponse();
}
```

When the executor accepts the task, `execute()` typically returns as soon as the task is handed to a worker or placed in the queue. But if the task is rejected and caller-runs triggers, `generateReport(request)` completes right on the request thread before `writeAcceptedResponse()` is called.

A code path designed as an asynchronous submission can thus turn into synchronous execution under high load. That is an observable behavioral shift, not just an internal executor detail.

### 2.2. The Caller Absorbs Task Execution Time

If a task takes 300 ms, the caller is delayed by at least the task execution duration plus overhead. If the task blocks on DB or HTTP, the caller blocks for that wait time too.

This can delay:

- Sending the response for the current request.
- Accepting and handling the next request on the same server thread.
- Dispatching the next event on an event loop.
- Running the next tick of a scheduler.
- Completing a transaction or releasing a lock held by the caller.

The longer or more unpredictable the task, the greater the impact on the caller.

## 3. How Does Caller-Runs Create Backpressure?

Backpressure is a mechanism that slows down the source of work when downstream systems cannot process more. With `CallerRunsPolicy`, producers must perform part of the work themselves when the executor saturates, reducing their submission rate.

For example, a producer sends 1,000 tasks in a loop. Once the pool and queue are full, subsequent submissions can run directly on the producer. The producer cannot advance its submission loop until each task finishes.

### 3.1. Conditional Backpressure

Caller-runs exerts effective backpressure when:

- The producer is a thread that can accept running the task.
- The producer generates work in a stream that can be slowed down.
- Task runtime and resource consumption are bounded.
- The caller does not hold resources or locks needed by the task.
- Extending the caller's execution time does not break that component's SLO.

If multiple independent producers submit concurrently, each producer can run a rejected task on its own thread. Total concurrently executing tasks then equals active workers plus callers running tasks inline. Hence, `maximumPoolSize` is not a hard cap on total concurrent tasks when using caller-runs.

### 3.2. Multiple Producers Example

Suppose a pool has 8 workers. Twenty request threads submit tasks concurrently while the queue is full. Some tasks run on the 8 workers, while rejected tasks can run directly on the submitting request threads.

Total concurrent tasks can exceed 8. If each task uses CPU, memory, connections, or downstream resources, actual load can exceed budgets sized solely around `maximumPoolSize`.

To enforce a hard cap on total concurrency, introduce an independent limit such as a semaphore, admission control, or a controlled scheduler/dispatcher. Caller-runs can supplement backpressure, but it does not replace system-wide concurrency limits.

### 3.3. Caller-Runs Does Not Guarantee Arrival Rate Drops Enough

Backpressure only propagates to a producer if the producer is actually blocked by calling `execute()` or `submit()`. If a producer is just one of many independent sources, other sources keep submitting. If the producer is a dedicated network-event thread that cannot stop reading, running tasks on that thread may merely shift the backlog to another layer instead of eliminating it.

In multi-replica systems, each JVM may throttle its own callers while aggregate load on a shared database or API still exceeds limits. Budget concurrency and connections across the entire fleet.

## 4. Impact on Submitting Thread Latency

Caller-runs folds task execution time into the submission call whenever rejection occurs.

If submission sits on a request path, request latency can jump from microseconds/milliseconds for enqueuing to the entire task runtime. This commonly shows up in p95/p99 latency as the pool nears saturation.

### 4.1. Latency Varies by Load State

| Executor State | `execute()` Behavior | Typical Impact on Caller |
|---|---|---|
| Pool has worker/queue capacity | Hands task to worker or queue | Returns quickly after handoff |
| Pool saturated, executor not shut down | Caller executes task | Caller stays blocked until task finishes |
| Executor shut down | Standard `CallerRunsPolicy` skips task | Call can return without the task running |

An application can thus exhibit two distinct latency regimes: fast async handoff under normal load and synchronous execution under overload. Measure and test both regimes.

### 4.2. Cascading Effects on Server Threads

If request threads run heavy tasks, fewer threads remain available to serve incoming requests. Other requests wait in server queues, connections stay open longer, and timeouts climb. A mechanism meant to apply backpressure at the executor can end up choking ingress if callers are request-serving threads.

In a web server, identify which thread types run rejected tasks: request workers, acceptors, selectors, event loops, or dedicated executors. Never let blocking tasks run on an event loop or a thread responsible for multiplexing many connections.

## 5. Risks When Callers Hold Locks or Resources

Caller-runs executes the task right at the rejection call site. If the caller is inside a critical section, transaction, or holding a connection/permit, the task runs in that same context.

### 5.1. Deadlock from Lock Reentrancy or Lock Dependencies

Example:

```java
synchronized (stateLock) {
    executor.execute(() -> {
        synchronized (stateLock) {
            updateState();
        }
    });
}
```

When another worker runs the task, that worker waits for `stateLock` until the caller exits the synchronized block. If the task is rejected and caller-runs triggers, the task executes on the very thread already holding the monitor. Java intrinsic monitors are reentrant, so the same thread can re-enter the monitor; this example does not automatically deadlock solely on that lock.

However, reentrancy can allow `updateState()` to run mid-way through an incomplete invariant—a subtle logic bug. And if the task waits on another thread that needs the lock held by the caller, deadlock still occurs.

A safe rule is never to submit tasks that might run inline via caller-runs while holding locks needed by the task or its dependencies, unless reentrancy semantics are explicitly designed and tested.

### 5.2. Holding Connections or Permits During Inline Execution

Suppose a caller acquires a DB connection and then submits a task that also needs a connection from the same pool. When the executor saturates, caller-runs can execute the task while the caller still holds the first connection. If the DB pool has no free connections left, the task blocks waiting for a connection while the caller cannot release its connection until the task completes: a classic resource deadlock.

The same applies to semaphores, file locks, transactions, buffer leases, or any bounded pool.

Before using caller-runs, verify whether tasks can require resources already held by callers. If so, release resources before submitting, split pools, or choose a more appropriate policy.

### 5.3. Transactions and Business Context

If the caller is inside a transaction, an inline-executed task may join the same transaction context depending on the framework and propagation mode. A task expected to run independently on a worker can unintentionally execute inside the caller's transaction.

This affects isolation, rollbacks, connection lifetimes, and DB lock hold times. Never assume an async task is always transactionally isolated; caller-runs can alter execution context. Define transaction propagation explicitly and keep long tasks out of request transactions.

## 6. Risks with Event Loops and Latency-Sensitive Threads

Certain threads must return quickly to an event loop to process other events. Running blocking tasks on them causes wide blast-radius stalls.

Threads requiring extreme caution:

- Netty or reactive framework event loops.
- Selector threads multiplexing many sockets.
- UI threads.
- Scheduler threads running deadline-sensitive periodic tasks.
- Threads receiving messages or client-library callbacks.
- Health-check or control-plane threads.

If `CallerRunsPolicy` is attached to an executor whose producer is an event loop, saturation traps the event loop inside the task. Every connection sharing that event loop slows down together, triggering timeouts and retry spikes.

In such systems, prefer a rejection policy that fails explicitly or an admission control mechanism that never runs blocking work on the event loop. Even if inline tasks are short, non-blocking, and bounded, benchmark worst-case latency.

## 7. Impact on ThreadLocal, MDC, and Security Context

A task running on the caller thread observes the caller's thread-local state. That differs from running on a worker thread with its own context or one managed by a context-propagation framework.

State that can be affected:

- `ThreadLocal` holding request or transaction context.
- MDC/logging context holding trace IDs and user IDs.
- Security context or tenant context.
- Context class loader.
- Thread name, priority, and uncaught exception handling.
- Interrupt status of the submitting thread.

Because the task shares the thread, if the caller already has its interrupt flag set, the task observes that flag too. A blocking call inside the task may immediately throw `InterruptedException`; conversely, if the task calls `Thread.interrupted()`, it may clear an interrupt flag that subsequent caller code relies on. Tasks running inline need strict rules for checking and restoring interrupt state, just like any shared thread code.

### 7.1. Context Can Leak or Be Cleared Accidentally

If a task sets a `ThreadLocal` and calls `remove()` on exit, it can wipe out values belonging to the active caller request. Conversely, if a task mutates context without restoring it, code after submission executes under altered context.

Tasks should save the previous context, apply their own context for the execution scope, and restore the previous context in `finally` whenever running on reused or caller threads.

### 7.2. Saving and Restoring MDC Example

```java
Map<String, String> previous = MDC.getCopyOfContextMap();
try {
    MDC.setContextMap(taskContext);
    runTask();
} finally {
    if (previous == null) {
        MDC.clear();
    } else {
        MDC.setContextMap(previous);
    }
}
```

This snippet demonstrates the context-restoration principle. Exact MDC APIs depend on the logging framework. Never blindly clear context without checking previous values if tasks might execute inline on caller threads.

## 8. Task Exceptions and Differences Between `execute()` and `submit()`

When caller-runs calls `Runnable.run()` directly, how exceptions surface depends on how the task was submitted.

### 8.1. `execute(Runnable)`

If you pass a plain `Runnable` to `execute()` and the task is rejected, `CallerRunsPolicy` calls `run()` on the caller. If `run()` throws an unchecked exception, that exception escapes straight out of `execute()` and disrupts caller control flow.

```java
try {
    executor.execute(() -> {
        throw new IllegalStateException("task failed");
    });
} catch (IllegalStateException failure) {
    // Can be caught if the task triggers caller-runs.
}
```

When a worker executes the task, the exception is not thrown back to the thread that called `execute()` in this manner. Exception behavior can therefore differ between normal capacity and caller-runs overload.

### 8.2. `submit(Callable/Runnable)`

`submit()` typically wraps the task in a `FutureTask`. When `CallerRunsPolicy` calls `FutureTask.run()` on the caller, exceptions from the task are captured inside the `Future` rather than thrown straight out of `submit()`.

The caller receives a `Future` and observes errors via `get()`, usually wrapped in `ExecutionException`. If the caller ignores the `Future`, failures can go unobserved.

```java
Future<Result> future = executor.submit(this::calculate);

try {
    Result result = future.get();
} catch (ExecutionException failure) {
    handleTaskFailure(failure.getCause());
}
```

Note: if the executor is shut down and standard `CallerRunsPolicy` skips the task, the `Future` may never run or complete as expected. Callers should not treat the default policy as a guarantee that every submitted `Future` will execute.

### 8.3. Do Not Rely on Exception Propagation to Detect Rejection

With caller-runs, when the task succeeds, the caller receives no signal that the task was rejected and executed inline. If you need to track rejections, wrap the handler to record metrics before running inline, or count inline executions separately.

## 9. Shutdown and Task-Skipping Behavior

Standard `CallerRunsPolicy` only runs tasks when the executor is not shut down. Once shut down, the policy neither executes the task nor reports an error to the caller.

This poses a major risk for tasks carrying business obligations, side effects, or resources needing cleanup. If a task is silently skipped, the caller may assume work was accepted even though no worker will ever execute it.

### 9.1. Checking Executor State Before Submitting

A naive check does not eliminate races between checking and submitting:

```java
if (executor.isShutdown()) {
    throw new RejectedExecutionException("executor is shutting down");
}
executor.execute(task);
```

The executor can still shut down immediately after the check. For critical work, use a custom handler or a submit/acknowledgement protocol guaranteeing the caller knows whether the task was accepted.

### 9.2. Handler That Throws on Shutdown

You can write a custom handler to distinguish shutdown from saturation:

```java
RejectedExecutionHandler handler = (task, pool) -> {
    if (pool.isShutdown()) {
        throw new RejectedExecutionException("executor is shut down");
    }
    task.run();
};
```

This example still uses caller-runs when the pool is running and saturated, but throws an exception once shut down. It does not by itself resolve risks around event loops, locks, held resources, or total concurrency; those still require explicit design.

If an inline task throws an exception, it propagates to the caller. If the task is a `FutureTask` from `submit()`, business exceptions are still captured in the `Future`.

## 10. Comparing CallerRunsPolicy with Other Rejection Policies

`ThreadPoolExecutor` provides four standard policies:

| Policy | On Rejection | Advantages | Risks |
|---|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller immediately knows the task was not accepted | Calling layer must handle overload |
| `CallerRunsPolicy` | Runs task on caller if pool is not shut down | Exerts backpressure and avoids dropping tasks while pool is active | Caller blocks; can run on unsuitable threads; no hard cap on total concurrency |
| `DiscardPolicy` | Drops the new task | Keeps caller non-blocking | Silent task loss without metrics |
| `DiscardOldestPolicy` | Drops head of queue and retries new task | Favors newer tasks in some workloads | Can drop important old work; internal retry must be evaluated |

### 10.1. When to Use CallerRunsPolicy

Caller-runs can fit when:

- The producer is a coordinator thread that can afford to slow down.
- Tasks are short, non-blocking, or have bounded duration.
- Callers are not event loops or latency-sensitive threads.
- Tasks do not need resources currently held by callers.
- Context propagation and exception semantics are well defined.
- Total concurrency has an additional cap if multiple producers may run inline concurrently.
- Task skipping during shutdown is handled explicitly or via a custom handler.

### 10.2. When to Prefer AbortPolicy or Another Mechanism

Prefer `AbortPolicy` or an explicit error-reporting handler when:

- Callers must not execute tasks synchronously.
- Callers are event loops, acceptors, UI threads, or request threads with strict SLOs.
- Tasks can block long or consume heavy CPU.
- Tasks may need locks, connections, permits, or resources held by callers.
- The application must know definitively whether the executor accepted the task.
- Retries, durable queues, or upstream overload responses can be applied at a higher layer.

Discard policies fit only work that may be dropped by business semantics with sufficient observability. Never use discard for payments, critical state updates, or tasks requiring completion confirmation.

## 11. Common Failure Patterns

### 11.1. Caller Is an Event Loop

```java
void onMessage(Message message) {
    executor.execute(() -> callBlockingService(message));
}
```

If this callback executes on an event loop and the executor saturates, `callBlockingService()` can run directly on the event loop. The event loop blocks and stops handling other messages and connections.

Fix: use a rejection handler that signals overload, enforce admission limits before submitting, or ensure inline tasks are non-blocking with tiny worst-case latency.

### 11.2. Caller Holds a Connection and Submits a Task Needing Another

```java
try (Connection connection = dataSource.getConnection()) {
    executor.execute(() -> queryAgain(dataSource));
}
```

With caller-runs, the task may execute while the first connection is still held. If the pool runs out of connections, the task blocks waiting while the caller cannot close the first connection until the task completes—causing a deadlock or cascading timeouts.

Fix: do not submit while holding a connection if the task might need that pool; shorten connection hold times or enforce explicit concurrency budgets.

### 11.3. Submitting a Task and Waiting on Another Task in the Same Pool

An inline-running task may submit child work into the same executor and call `Future.get()`. If child tasks are queued with no free workers to run them, the inline parent holds the caller thread waiting on the child while other workers may also wait on similar resources or `Future`s. This dependency structure easily deadlocks.

Fix: avoid blocking waits on child tasks in the same bounded executor; use asynchronous composition, separate executors, or design tasks not to depend on peer workers to progress.

### 11.4. Callers Pulled Into Long-Running Tasks

A multi-second batch task can end up running on a request thread under saturation. Request threads stall, server queues grow, and users see timeouts. If many callers run tasks inline simultaneously, CPU and downstream load can surge abruptly.

Fix: cap task durations, isolate long batch jobs onto dedicated workers, and return overload signals instead of running inline on latency-sensitive threads.

## 12. Measuring CallerRunsPolicy Impact

Do not evaluate the policy solely by rejection counts. Measure tasks running on callers and the impact on submitting threads.

Useful metrics:

- Number of times the executor rejects a task.
- Number of tasks executed inline via caller-runs.
- Inline task duration (p50/p95/p99).
- Duration `submit`/`execute` calls are blocked.
- Thread name/type running inline tasks.
- Count of blocked request threads or event loops.
- Executor active count, queue depth, queue wait, and completed task rate.
- Downstream connection pool wait, timeouts, and error rates.
- CPU usage, context switches, run queue, and RSS.

### 12.1. Wrapper Handler Recording Inline Execution

```java
final class ObservedCallerRunsPolicy implements RejectedExecutionHandler {
    private final LongAdder rejected = new LongAdder();
    private final LongAdder inlineRuns = new LongAdder();

    @Override
    public void rejectedExecution(Runnable task, ThreadPoolExecutor executor) {
        rejected.increment();
        if (executor.isShutdown()) {
            throw new RejectedExecutionException("executor is shut down");
        }

        inlineRuns.increment();
        task.run();
    }

    long rejectedCount() {
        return rejected.sum();
    }

    long inlineRunCount() {
        return inlineRuns.sum();
    }
}
```

This is an illustrative handler. In production, integrate a metrics library, record inline duration and thread types, and consider shutdown races. The custom handler throws on shutdown so callers do not lose tasks silently. If the task is a `FutureTask` from `submit()`, business exceptions are still stored in the `Future`.

### 12.2. Tracking Submission Duration

You can time around `execute()`:

```java
long started = System.nanoTime();
executor.execute(task);
long elapsed = System.nanoTime() - started;
submitDuration.record(elapsed);
```

When tasks are queued, duration is short. When caller-runs triggers, duration includes inline execution. This metric reveals when submission paths switch from asynchronous to synchronous under load.

Do not look at averages alone; p95/p99 distributions and correlation with queue depth/rejections reveal true latency impact.

## 13. Testing CallerRunsPolicy

Tests should verify which thread runs the task, when the handler triggers, shutdown behavior, and exception propagation.

### 13.1. Verifying the Task Runs on the Caller Thread

```java
@Test
void rejectedTaskRunsOnSubmittingThread() throws Exception {
    ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(1),
            new ThreadPoolExecutor.CallerRunsPolicy());

    CountDownLatch workerStarted = new CountDownLatch(1);
    CountDownLatch releaseWorker = new CountDownLatch(1);

    try {
        executor.execute(() -> {
            workerStarted.countDown();
            await(releaseWorker);
        });
        assertTrue(workerStarted.await(1, TimeUnit.SECONDS));

        executor.execute(() -> await(releaseWorker)); // Fill the queue.

        String callerName = Thread.currentThread().getName();
        AtomicReference<String> taskThread = new AtomicReference<>();

        executor.execute(() -> taskThread.set(Thread.currentThread().getName()));

        assertEquals(callerName, taskThread.get());
    } finally {
        releaseWorker.countDown();
        executor.shutdown();
        assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
    }
}
```

This test intentionally keeps the worker busy and fills the queue so the third task is rejected. That third task must run on the test thread. In real test suites, the `await()` helper must handle interruption properly without swallowing interrupts.

Helper usable in tests:

```java
static void await(CountDownLatch latch) {
    try {
        latch.await();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new AssertionError("test thread interrupted", interrupted);
    }
}
```

### 13.2. Testing That Tasks Do Not Run After Shutdown

```java
@Test
void standardCallerRunsPolicyDoesNotRunTaskAfterShutdown() {
    ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(1),
            new ThreadPoolExecutor.CallerRunsPolicy());

    executor.shutdown();
    AtomicBoolean ran = new AtomicBoolean();

    executor.execute(() -> ran.set(true));

    assertFalse(ran.get());
}
```

This test demonstrates standard JDK `CallerRunsPolicy` behavior: once shut down, the handler neither runs the task nor throws an exception. For critical work, use a custom handler and verify callers receive `RejectedExecutionException`.

### 13.3. Testing Exception Propagation

With `execute()` and a plain `Runnable`, verify unchecked exceptions from inline tasks propagate to callers. With `submit()`, verify exceptions are retained in the `Future` and surface on `get()`.

Write separate tests for both APIs because their observable semantics differ. Also test tasks executing on pool workers so the system does not rely on exceptions always propagating synchronously back to submitters.

### 13.4. Testing Latency-Sensitive Callers

If producers are event loops or request threads, write tests with controlled-duration blocking tasks. Verify:

- Whether the submission path stalls when the queue is full.
- Whether event loops/request workers miss deadlines or fail to process other events.
- How p95/p99 latency shifts.
- Whether lock/resource contention occurs during inline execution.

Avoid using `Thread.sleep()` to manufacture flaky races when latches or barriers can deterministically control pool state.

## 14. Choosing a Policy by Caller Context

| Producer Context | Is Caller-Runs Appropriate? | Reasoning / Conditions |
|---|---|---|
| Dedicated batch producer that can slow down | Possibly | Applies backpressure if task duration and memory are bounded |
| Internal coordinator thread holding no resources | Possibly | Must measure latency and total caller concurrency |
| HTTP request worker | Consider carefully | Inline task stretches request duration and reduces request-handling capacity |
| Event loop / reactive callback | Usually no | Blocking tasks can stall many connections/events |
| Scheduler thread | Consider carefully | Inline task can delay other ticks and scheduled jobs |
| Thread holding locks / connections / permits | Usually no | Task may re-enter logic or wait on caller-held resources |
| Critical work needing acceptance confirmation | Use custom handler / `AbortPolicy` | Caller must know whether task was accepted, especially on shutdown |
| Short, non-blocking, context-safe task | Possibly | Inline cost is bounded and tested |

## 15. Review Checklist Before Enabling CallerRunsPolicy

1. **Identify producers:** which threads call `execute()`/`submit()` at each call site?
2. **Identify saturation state:** what queue, worker, and maximum pool sizes trigger rejection?
3. **Evaluate tasks:** CPU-bound or blocking I/O, runtime duration, and memory/task?
4. **Check caller-held resources:** locks, transactions, connections, semaphores, buffer leases, or request contexts.
5. **Check thread types:** event loop, request worker, scheduler, or batch producer.
6. **Evaluate context:** could `ThreadLocal`, MDC, security context, or interrupt status be altered?
7. **Evaluate exceptions:** differences between `execute()` and `submit()`; what errors can tasks throw?
8. **Evaluate shutdown:** are silently skipped tasks detected?
9. **Enforce an independent concurrency cap:** how many callers can run inline concurrently?
10. **Benchmark and test:** full queue, shutdown, slow tasks, failing tasks, and latency-sensitive callers.

If you cannot answer which threads may run tasks inline and what resources those threads hold, do not enable this policy on that code path yet.

## 16. Practical Guidelines

- Understand `CallerRunsPolicy` as running `Runnable.run()` synchronously on the submitting thread when rejected and the executor is not shut down.
- Remember the standard policy skips tasks once the executor is shut down; never treat it as a task-delivery guarantee.
- Treat submission time as potentially including full inline task execution duration.
- Never run blocking or long tasks on event loops, UI threads, or threads serving multiple requests.
- Never assume `maximumPoolSize` caps total concurrency when multiple callers can execute tasks inline.
- Check whether callers hold locks, transactions, connections, permits, or buffers needed by tasks.
- Preserve and restore `ThreadLocal`/MDC/contexts whenever tasks may execute on caller threads.
- Distinguish exceptions escaping `execute()` from exceptions captured in a `Future` via `submit()`.
- Track dedicated metrics for rejections, inline execution counts, inline durations, and thread types.
- Pair bounded queues with admission control; caller-runs is only one part of backpressure.
- Use a custom handler or `AbortPolicy` when callers must be notified that tasks were not accepted during shutdown.
- Test full queues, shutdown, task exceptions, lock/resource interactions, and caller latency.

`CallerRunsPolicy` can slow producers down when an executor saturates, but it pushes work onto the submitting thread. Its backpressure benefit is safe only when callers can execute tasks, hold no conflicting dependencies, and tolerate the added latency. Include inline-running callers in concurrency budgets, monitor shutdown behavior, and verify exception/context semantics before enabling it in production.
