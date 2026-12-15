# ExecutorService, Future, and Scheduling with ScheduledExecutorService

## 1. The problem to solve: who manages concurrently running work?

In Java applications, not all work should execute directly on the thread handling an incoming request. Reading data from multiple sources, processing background tasks, sending notifications, or running scheduled jobs often requires a component responsible for **accepting tasks, dispatching execution, returning results, and managing thread lifecycles**.

**ExecutorService** addresses most of these needs without forcing each task to create and manage a `Thread` manually. **Future** represents the result or status of submitted work. **ScheduledExecutorService** adds the ability to run work after a delay or periodically.

~~~mermaid
flowchart LR
    A["Caller: submit / schedule"] --> B["ExecutorService"]
    B --> C["Queue / scheduling policy"]
    C --> D["Worker thread runs Callable/Runnable"]
    D --> E["Result / exception"]
    E --> F["Future or ScheduledFuture"]
    F --> G["Caller: get, timeout, cancel"]
    B --> H["shutdown / close: lifecycle management"]
~~~

The goal of this lesson is to select the right API for each requirement, distinguish **submitted task** from **completed task**, handle failures and controlled cancellation, and avoid operational pitfalls such as creating too many threads, waiting forever, or misinterpreting periodic schedule timing.

**Version scope:** The APIs presented here are official Java SE components that continue to apply in **Java 27**. `ExecutorService` has been `AutoCloseable` since Java 19; the virtual-thread executor has been an official API since Java 21. This lesson does not depend on preview APIs or deprecated legacy mechanisms.

## 2. Distinguishing Executor, ExecutorService, ScheduledExecutorService, and Future

| Interface / Class | Role | Key Points to Remember |
|---|---|---|
| **Executor** | Accepts a Runnable via **execute(Runnable)** | Does not provide Future or shutdown APIs itself |
| **ExecutorService** | Accepts Runnable/Callable, manages lifecycle, runs task groups | Has **submit**, **invokeAll**, **invokeAny**, **shutdown**, **close** |
| **ScheduledExecutorService** | ExecutorService supporting delayed and periodic tasks | Has **schedule**, **scheduleAtFixedRate**, **scheduleWithFixedDelay** |
| **Future<V>** | Handle for awaiting results, checking completion, canceling | Has **get**, **cancel**, **isDone**, **isCancelled** |
| **ScheduledFuture<V>** | Future of a scheduled task | Combines Future with delay information |
| **Executors** | Factory class for creating common executors | Choose factories based on load and resource policies |
| **ThreadPoolExecutor** | Finely configurable thread pool implementation | Pool size, queue, rejection policy |
| **ScheduledThreadPoolExecutor** | Configurable scheduler implementation | Policies for retaining/removing scheduled tasks |

**Inheritance relationships**: `ScheduledExecutorService` **extends ExecutorService**, and `ExecutorService` **extends Executor**. **ScheduledFuture** extends `Future` and `Delayed`; it is not an `ExecutorService` itself.

An executor is **not** a thread. It is an execution coordinator that may use a single thread, multiple platform threads, or create a virtual thread per task, depending on the implementation.

## 3. Tasks as Runnable or Callable

Two common task forms:

- **Runnable**: has method **void run()**, returns no value, and declares no checked exceptions.
- **Callable<V>**: has method **V call() throws Exception**, returns a value of type `V`, and may declare checked exceptions.

~~~java
import java.util.concurrent.Callable;

Runnable notifyUser = () ->
    System.out.println("Notification requested");

Callable<Integer> calculate = () -> 7 * 7;
~~~

Use `Runnable` when no task result needs to be returned through a `Future`. Use `Callable` when a return value is needed, or when checked exceptions should be captured in the asynchronous result.

Do not assume `Runnable` always has side effects and `Callable` is always pure. Both are ordinary Java code; both can read/write state, perform I/O, and throw unchecked exceptions.

## 4. Creating an ExecutorService with Executors

Common current options:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService fixed = Executors.newFixedThreadPool(4);
ExecutorService sequential = Executors.newSingleThreadExecutor();
ExecutorService virtual = Executors.newVirtualThreadPerTaskExecutor();
~~~

Factories serve different models:

| Factory | Characteristics | Suitable When |
|---|---|---|
| **newFixedThreadPool(n)** | Up to `n` active platform threads; task queue can grow | You want to cap worker count for relatively controlled load |
| **newSingleThreadExecutor()** | Executes tasks sequentially through one worker | Ordering is required and two tasks must not overlap |
| **newCachedThreadPool()** | Reuses idle threads; can spawn very many platform threads under high load | Only when work generation is controlled and risks are understood |
| **newVirtualThreadPerTaskExecutor()** | Creates a virtual thread per task, not a fixed-size pool | Many I/O-waiting tasks with proper resource limits |
| **newScheduledThreadPool(n)** | Pool of workers executing delayed/periodic tasks | Schedulers with multiple tasks to run on schedule |

**Load note:** Fixed thread pools typically use an **unbounded capacity** queue; they bound the number of workers, not the number of queued tasks. Cached thread pools impose no strict thread limit. Place bounds at the ingestion layer or use `ThreadPoolExecutor` configured with a bounded queue and rejection policy when load can spike.

In modern Java, prefer **try-with-resources** for short-lived `ExecutorService` instances, or manage them explicitly at the application lifecycle level. Do not create a fresh executor per request without closing it.

## 5. How does execute differ from submit?

**execute(Runnable)** is a method on `Executor`: it submits work to run without returning a `Future` handle.

~~~java
import java.util.concurrent.*;

try (ExecutorService workers = Executors.newFixedThreadPool(2)) {
    workers.execute(() ->
        System.out.println("Running without a Future")
    );
}
~~~

**submit(...)** is a method on `ExecutorService`: it returns a **Future** so callers can wait, retrieve results, inspect status, or request cancellation.

~~~java
import java.util.concurrent.*;

try (ExecutorService workers = Executors.newFixedThreadPool(2)) {
    Future<Integer> answer = workers.submit(() -> 40 + 2);
    System.out.println(answer.get()); // 42
}
~~~

Key overloads:

~~~java
Future<?> first = workers.submit(
    (Runnable) () -> System.out.println("done")
);

Future<String> second = workers.submit(
    (Runnable) () -> System.out.println("saved"),
    "OK"
);

Future<Integer> third = workers.submit(
    (Callable<Integer>) () -> 21 * 2
);
~~~

- **submit(Runnable)** returns a `Future` whose normal completion value is **null**.
- **submit(Runnable, result)** returns the **result** object once the `Runnable` completes normally.
- **submit(Callable<V>)** returns the value from **call()**.

Both **execute** and **submit** can throw **RejectedExecutionException** when the executor rejects a task, such as after shutdown or when a pool's overload rejection policy triggers.

**Observing errors:** For tasks submitted via `submit`, an unchecked exception is normally captured inside the `Future` and surfaced when calling **get()**. If you discard the `Future`, failures can go unobserved where expected. Do not assume an **UncaughtExceptionHandler** will automatically handle every error from submitted tasks.

## 6. Future: results may not be ready yet

**Future<V>** represents a submitted computation. Right after `submit`, creating a `Future` **does not prove** the `Callable`'s code has run or finished.

~~~java
Future<String> result = workers.submit(() -> "completed");

System.out.println(result.isDone()); // May be true or false
System.out.println(result.get());    // Waits, then returns "completed"
~~~

Key APIs:

| Method | Meaning |
|---|---|
| **get()** | Waits until completion and retrieves the result; can wait indefinitely |
| **get(timeout, unit)** | Waits at most the specified duration |
| **cancel(mayInterruptIfRunning)** | Attempts to request task cancellation |
| **isDone()** | Future has entered a terminal state, including success, failure, or cancellation |
| **isCancelled()** | Future was canceled before completing normally |
| **state()** | Computation status via current Future API |
| **resultNow()**, **exceptionNow()** | Reads result/error immediately when in the matching state, without waiting |

**isDone() == true does not imply success.** A `Future` may have finished by failing or being canceled. **isCancelled() == true** indicates the `Future` state is canceled, yet does not necessarily prove all side effects of the task have stopped completely.

With **Future.state()**, states belong to **Future.State** such as `RUNNING`, `SUCCESS`, `FAILED`, `CANCELLED`. **resultNow()** is valid only when the task succeeded; **exceptionNow()** is valid only when the task failed. Calling them in the wrong state throws **IllegalStateException**.

## 7. Retrieving results with a timeout

Unbounded **get()** can make the calling thread wait forever if work gets stuck. For requests or time-bounded tasks, use the timeout overload:

~~~java
import java.util.concurrent.*;

try (ExecutorService workers = Executors.newFixedThreadPool(2)) {
    Future<Integer> future = workers.submit(() -> 2 * 21);

    int value = future.get(2, TimeUnit.SECONDS);
    System.out.println(value); // 42
}
~~~

If not finished in time, **get(timeout, unit)** throws **TimeoutException**. This means **the caller's wait timed out**, **not that submitted work was automatically canceled**. The task may keep running and producing side effects after the caller abandons waiting.

~~~java
Future<String> future = workers.submit(this::callRemoteService);

try {
    String value = future.get(500, TimeUnit.MILLISECONDS);
    use(value);
} catch (TimeoutException timeout) {
    future.cancel(true); // Requests cancellation; does not guarantee immediate stop
    handleTimeout(timeout);
}
~~~

Above, **callRemoteService**, **use**, and **handleTimeout** are illustrative application methods, not JDK APIs. Real operations need cancellation contracts and timeouts on the underlying I/O itself; **Future.get(timeout)** alone does not impose timeouts on every API called inside the task.

## 8. Three error branches in Future.get

A method awaiting a `Future` typically needs to distinguish:

- **InterruptedException**: the waiting thread was interrupted.
- **ExecutionException**: the computation failed; use **getCause()** to inspect the cause.
- **TimeoutException**: the caller's wait budget expired.
- Additionally, **CancellationException** is an unchecked exception thrown when the `Future` was canceled.

Example with an explicit strategy:

~~~java
import java.util.concurrent.*;

static <T> T await(Future<T> future, long timeoutMillis) {
    try {
        return future.get(timeoutMillis, TimeUnit.MILLISECONDS);

    } catch (InterruptedException interrupted) {
        future.cancel(true);
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Waiting was interrupted", interrupted);

    } catch (TimeoutException timeout) {
        future.cancel(true);
        throw new IllegalStateException("Task exceeded time budget", timeout);

    } catch (ExecutionException failed) {
        throw new IllegalStateException("Task failed", failed.getCause());
    }
}
~~~

Converting checked exceptions to unchecked here is **an adapter choice**, not a mandatory rule. If callers need to handle `InterruptedException` or `TimeoutException` directly, declaring matching **throws** clauses on the method is often cleaner.

**Do not swallow InterruptedException.** When not propagating it as a checked exception, normally restore the interrupt flag via **Thread.currentThread().interrupt()** before exiting the waiting control flow.

**Do not turn every task error into null or a default value.** Doing so easily causes infrastructure failures to be misinterpreted as valid business outcomes.

## 9. cancel(false), cancel(true), and cooperative cancellation

**Future.cancel(boolean mayInterruptIfRunning)** requests execution cancellation. Behavior:

| Call | Intent | Limitation |
|---|---|---|
| **cancel(false)** | Cancel an unstarted task; if running, do not attempt to interrupt the thread | An already running task may finish executing its code |
| **cancel(true)** | Cancel and attempt to interrupt the executing thread if known | The task may ignore interrupts or be in an uninterruptible operation |

**cancel(true) is not "kill thread"**. Java provides no general safe mechanism to forcibly abort arbitrary computations. Interruption is a cooperative signal; tasks must be written to observe and handle it.

~~~java
Callable<Integer> cooperativeTask = () -> {
    int processed = 0;

    while (!Thread.currentThread().isInterrupted()) {
        // Simulate interruptible work.
        Thread.sleep(50);
        processed++;

        if (processed == 5) {
            return processed;
        }
    }

    throw new InterruptedException("Task cancelled");
};
~~~

**Thread.sleep** can throw `InterruptedException` and clears the interrupted status when throwing; inside a task allowed to declare **throws Exception** like `Callable`, propagating this exception ensures cancellation is not swallowed.

Once side effects such as DB writes or external requests have occurred, canceling a `Future` does not roll them back. Dedicated transactions, idempotency, or recovery mechanisms are needed.

## 10. Happens-before relationships and data safety

The Java Memory Model specifies several key guarantees:

1. Actions in a thread **prior to submitting a Runnable/Callable** to an `ExecutorService` *happen-before* the execution of that task.
2. Actions of a task **happen-before** the caller successfully retrieves the result via the corresponding **Future.get()**.

This gives data publication across `submit`/`get` deterministic memory semantics, yet **does not make arbitrary concurrent accesses thread-safe**.

For example, an **AtomicInteger** lets multiple tasks increment a counter atomically:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

try (ExecutorService workers = Executors.newFixedThreadPool(4)) {
    Future<?> a = workers.submit((Runnable) counter::incrementAndGet);
    Future<?> b = workers.submit((Runnable) counter::incrementAndGet);

    a.get();
    b.get();
}

System.out.println(counter.get()); // 2
~~~

If you replace `AtomicInteger` with a shared mutable `int` variable and let multiple tasks execute **counter++** without synchronization, **data races** and lost updates can occur. `ExecutorService` only schedules execution; it does not protect shared mutable state on its own.

## 11. Lifecycle management: shutdown, shutdownNow, and awaitTermination

An application must define **who owns the executor** and when to close it.

~~~text
RUNNING
  | shutdown()
  v
SHUTDOWN (rejects new tasks, processes already submitted tasks)
  | all tasks complete
  v
TERMINATED
~~~

Methods:

| Method | Behavior |
|---|---|
| **shutdown()** | Initiates orderly shutdown, rejects new tasks; does not wait |
| **shutdownNow()** | Attempts to interrupt running tasks and drains unstarted queued tasks; does not wait |
| **awaitTermination(timeout, unit)** | Waits for executor termination or timeout expiry |
| **isShutdown()** | Whether shutdown has been requested |
| **isTerminated()** | Whether termination has completed |
| **close()** | Closes ExecutorService, initiating orderly shutdown and awaiting termination |

**shutdownNow() is best effort**. It does not guarantee every task actually stops; tasks that ignore interrupts may keep running. The returned list contains tasks that never started; decide explicitly whether to cancel, persist, or reprocess them.

**close()** on `ExecutorService` has been an official API since Java 19. With **try-with-resources**, it awaits task completion before leaving the scope:

~~~java
try (ExecutorService workers = Executors.newFixedThreadPool(3)) {
    workers.submit(() -> System.out.println("task A"));
    workers.submit(() -> System.out.println("task B"));
} // close() waits for executor to terminate
~~~

Do not use **close()** as a timeout mechanism. If tasks hang or never terminate, **close() can wait indefinitely** as well. With uncanceled periodic tasks, pay extra attention to lifecycle before closing the scheduler.

## 12. Example shutdown with timeout and interrupt handling

For an executor living across a long-running application's lifecycle, stop it proactively with an explicit sequence:

~~~java
import java.util.concurrent.*;

static void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

This illustrates a lifecycle strategy: after requesting `shutdown` and exhausting the budget, try `shutdownNow`; if the waiting thread is interrupted, escalate to `shutdownNow` and restore the interrupted status.

If tasks manage critical data, define completion/rollback/checkpoint policies before requesting cancellation. Do not blindly copy a 5-second deadline into every system: appropriate durations depend on requirements and SLAs.

## 13. invokeAll: running a batch of tasks and receiving a Future list

**invokeAll(tasks)** submits the entire collection of `Callable`s and waits for all to finish. It returns a **List<Future<T>>** in **the order of the input task list**, not actual completion order.

~~~java
import java.util.List;
import java.util.concurrent.*;

try (ExecutorService workers = Executors.newFixedThreadPool(3)) {
    List<Callable<Integer>> tasks = List.of(
        () -> 10 + 1,
        () -> 20 + 2,
        () -> 30 + 3
    );

    List<Future<Integer>> futures = workers.invokeAll(tasks);

    for (Future<Integer> future : futures) {
        System.out.println(future.get());
    }
}
~~~

Results print in order **11, 22, 33**, even though the three tasks may run on different workers.

The **invokeAll(tasks, timeout, unit)** overload waits until all finish or the shared budget expires; incomplete tasks are canceled before returning. Check **isCancelled** on each `Future` before retrieving its result.

**A task throwing an exception does not make invokeAll throw ExecutionException immediately at the invokeAll call.** The task's exception is observed when calling **get()** on its corresponding `Future`.

## 14. invokeAny: retrieving the first successful result

**invokeAny(tasks)** returns the result of **one task that completed successfully**, not necessarily the first task to finish if that earlier task failed.

~~~java
import java.util.List;
import java.util.concurrent.*;

try (ExecutorService workers = Executors.newFixedThreadPool(3)) {
    List<Callable<String>> replicas = List.of(
        () -> "response from A",
        () -> "response from B",
        () -> "response from C"
    );

    String response = workers.invokeAny(replicas);
    System.out.println(response);
}
~~~

The result is one of the three strings, depending on execution timing and scheduling. Once a valid result is obtained, remaining tasks are canceled per `invokeAny`'s contract; similarly, if no task succeeds, the API throws **ExecutionException**.

The timed overload lets you set an overall wait budget. Never use `invokeAny` for tasks with non-idempotent or uncancellable side effects—such as three payment-charging calls to three systems—because receiving one result does not automatically roll back the others.

**Use invokeAny** when you genuinely want one result from equivalent sources and have designed safe cancellation and resource cleanup.

## 15. Saturation, backpressure, and unbounded queues

A fixed thread pool bounds only **concurrently executing tasks**, not tasks waiting in the queue. If submission rate exceeds processing rate over time, the queue can grow and consume memory.

~~~text
Producer: 2000 jobs/s
        |
        v
Queue grows continuously
        |
        v
4 workers: process only 100 jobs/s
        |
        v
Latency and memory increase
~~~

Mechanisms to consider:

1. **Limit accepted work** at the API/consumer boundary before submission.
2. **Bounded queue** with `ThreadPoolExecutor` to cap backlog.
3. **RejectedExecutionHandler** with an explicit policy on saturation.
4. **Metrics** for queued tasks, active tasks, latency, and rejections.
5. **Cancellation and timeouts** for work that no longer has value.
6. **Separate pools by workload type** if slow tasks could starve critical tasks.

Example configuring a queue-bounded pool:

~~~java
import java.util.concurrent.*;

ThreadPoolExecutor workers = new ThreadPoolExecutor(
    2,                      // corePoolSize
    2,                      // maximumPoolSize
    0, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.AbortPolicy()
);

try (workers) {
    workers.execute(() -> System.out.println("Work"));
}
~~~

With **AbortPolicy**, when the pool can no longer accept work, **RejectedExecutionException** is thrown so the caller can apply backpressure, return an appropriate error, or coordinate controlled retries.

**CallerRunsPolicy** is another option: when the executor has not shut down and rejects due to saturation, the task runs directly on the submitting thread, throttling the producer. However, this alters caller latency, and the policy discards tasks once the executor has shut down; understand the full contract before applying it.

## 16. Naming workers and separating responsibilities

In production, thread names aid diagnosing thread dumps and logs. Java provides a modern `ThreadFactory` builder API:

~~~java
import java.util.concurrent.*;

ThreadFactory factory =
    Thread.ofPlatform().name("payment-worker-", 0).factory();

try (ExecutorService workers =
         Executors.newFixedThreadPool(3, factory)) {

    Future<String> future = workers.submit(
        () -> Thread.currentThread().getName()
    );

    System.out.println(future.get()); // payment-worker-0, ...
}
~~~

Name threads after their business responsibility rather than one generic label for all background work. This does not replace tracing or request IDs: a thread pool reuses the same worker across many distinct requests.

Consider dedicated pools for workloads with different resource profiles; avoid sharing a small pool between long-blocking tasks and short tasks that depend on that same pool.

## 17. Deadlock when awaiting a Future inside a pool that is too small

A dangerous situation:

~~~java
// Anti-pattern: do not run this snippet.
ExecutorService single = Executors.newSingleThreadExecutor();

Future<Integer> parent = single.submit(() -> {
    Future<Integer> child = single.submit(() -> 42);
    return child.get(); // Parent occupies the worker; child has no worker to run
});

System.out.println(parent.get()); // May wait forever
~~~

Because there is only one worker, the parent task holds that worker while waiting for the child task, while the child waits in the queue for an idle worker. This is **thread-starvation deadlock**.

Fixes depend on the problem:

- If the child task is just a small computation, call it directly instead of submitting it to the same pool.
- If multiple independent tasks are needed, structure coordination so a worker is never held blocked waiting on a task queued in the exact same pool.
- If the workload involves many I/O calls, consider virtual threads or an appropriate concurrency structure, while still bounding connections and dependent state.

Do not simply bump pool size to 2 and consider the bug permanently solved: if nesting depth or concurrent task count increases, deadlock/starvation can reappear.

## 18. ScheduledExecutorService: delays and periodic scheduling

**ScheduledExecutorService** extends `ExecutorService` to run work after a delay or repeatedly at intervals. Main methods:

| Method | Effect | Return Value |
|---|---|---|
| **schedule(Runnable, delay, unit)** | Runs Runnable once after a delay | `ScheduledFuture<?>` |
| **schedule(Callable<V>, delay, unit)** | Runs Callable once and returns result | `ScheduledFuture<V>` |
| **scheduleAtFixedRate(Runnable, initialDelay, period, unit)** | Repeats with start cadence anchored from initial start | `ScheduledFuture<?>` |
| **scheduleWithFixedDelay(Runnable, initialDelay, delay, unit)** | Repeats with wait interval measured from previous completion | `ScheduledFuture<?>` |

Creating a scheduler:

~~~java
import java.util.concurrent.*;

ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);
~~~

A scheduler can have multiple workers to run independent tasks. It does not guarantee nanosecond precision: actual execution time depends on worker availability, the OS, execution latency, and machine load.

**Delay and period arguments are relative durations**, not wall-clock calendar timestamps. This scheduling does not directly replace a "09:00 AM daily by time zone" job scheduler when DST transitions and calendar-rule changes must be handled.

## 19. Running a task once after a delay

One-shot scheduling:

~~~java
import java.util.concurrent.*;

try (ScheduledExecutorService scheduler =
         Executors.newSingleThreadScheduledExecutor()) {

    ScheduledFuture<String> future = scheduler.schedule(
        () -> "ready",
        100,
        TimeUnit.MILLISECONDS
    );

    System.out.println(future.get(2, TimeUnit.SECONDS)); // ready
}
~~~

**schedule** returns a `Future` immediately; actual execution is scheduled to run after at least the specified delay under normal conditions. Zero or negative delays request immediate execution. Zero or negative periods/delays are **invalid** on the two periodic scheduling methods.

**ScheduledFuture.getDelay(unit)** can inspect the remaining delay in the desired unit. This value changes over time and can even be negative when a task is overdue and not yet executed; do not treat it as an absolute clock.

If a task only needs to run once, use **schedule** rather than scheduling a periodic task and maintaining a manual counter to cancel after the first run unless there is a special reason.

## 20. scheduleAtFixedRate: aiming to preserve start cadence

Syntax:

~~~java
ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
    () -> pollStatus(),
    0,
    5,
    TimeUnit.SECONDS
);
~~~

Here **pollStatus()** is an illustrative method. Eligible execution targets are defined roughly as:

~~~text
run 1: initialDelay
run 2: initialDelay + period
run 3: initialDelay + 2 * period
run 4: initialDelay + 3 * period
...
~~~

If a task takes longer than `period`, subsequent runs start late. **Executions of the same periodic task never overlap concurrently**, even when the executor has multiple workers; however, *different* periodic tasks may execute concurrently.

For example, with a 5-second period and an 8-second run, the next start is delayed, with no guarantee that run counts keep up with the ideal rate. This method fits when the goal is **maintaining a polling cadence** and typical execution time is small compared to `period`.

**Do not equate fixed rate with exactly-once scheduling**. It does not persist schedule state durably; process stops/restarts lose scheduled runs, and task execution itself can fail.

## 21. scheduleWithFixedDelay: waiting after the previous run ends

Syntax:

~~~java
ScheduledFuture<?> periodic = scheduler.scheduleWithFixedDelay(
    () -> refreshCache(),
    0,
    5,
    TimeUnit.SECONDS
);
~~~

Here **refreshCache()** is an illustrative method. This method measures delay between:

**Completion of one run → eligibility to start the next run.**

~~~text
Task starts ── runs 8 seconds ── finishes
                                 └── waits 5 seconds ── next task
~~~

Unlike fixed-rate, fixed-delay does not attempt to hit **initialDelay + n × period** targets. It fits tasks needing **a cooldown interval after each execution**, such as queue scanning or cache syncing so consecutive runs do not crowd together.

Like fixed-rate, executions of **the same periodic task** never overlap. Other tasks may still run on other threads if executor capacity permits.

| Property | Fixed rate | Fixed delay |
|---|---|---|
| Next-run calculation anchor | Ideal start schedule | Previous completion time |
| Slow task execution | Next run may start late, back-to-back | Always preserves wait gap after finishing |
| Overlapping runs of same task | No | No |
| Best fit | Fixed-cadence checks | Polling/syncing needing a rest interval |

## 22. Exceptions in periodic tasks stop the entire schedule

A critical detail: if a `Runnable` scheduled via **scheduleAtFixedRate** or **scheduleWithFixedDelay** throws an unhandled exception, **subsequent executions of that periodic task are canceled**.

~~~java
ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
    () -> {
        throw new IllegalStateException("polling failed");
    },
    0, 1, TimeUnit.SECONDS
);
~~~

After the first failure, **periodic.isDone()** becomes `true` and **periodic.get()** throws **ExecutionException** wrapping the root cause. **Future.get() on a healthy periodic task never returns normally**, because it is an open-ended task; it terminates only on cancellation, executor shutdown, or error.

If the system requirement is to continue running after **expected recoverable errors**, handle them inside the task and emit operational signals:

~~~java
Runnable resilientPolling = () -> {
    try {
        pollOnce();
    } catch (TemporaryDependencyException expected) {
        recordFailure(expected);
    }
};
~~~

In this example, **pollOnce**, **recordFailure**, and **TemporaryDependencyException** are assumed application components. Catch only errors with defined recovery policies; never use **catch (Throwable)** to swallow critical errors or keep running over corrupted state.

When errors are unrecoverable, stopping the task and alerting is usually better than looping forever without observability.

## 23. Canceling schedules and scheduler shutdown policies

Periodic tasks typically require explicit cancellation:

~~~java
ScheduledFuture<?> handle = scheduler.scheduleAtFixedRate(
    () -> System.out.println("heartbeat"),
    0, 1, TimeUnit.SECONDS
);

// Once stop condition is met:
handle.cancel(false);
~~~

With **cancel(false)**, an in-progress run may finish; future scheduled runs stop per `Future`'s contract. With **cancel(true)**, the executor attempts to interrupt an active run.

**Important when closing a scheduler:**

- On `ScheduledThreadPoolExecutor`, periodic tasks **do not continue repeating after shutdown under the default policy**.
- One-shot delayed tasks whose delay has not yet expired **may still execute after shutdown** under the default policy.
- **close()** waits for executor termination; if a delayed task sits far in the future and policy allows it to run, `close` can wait a long time.

If you own a `ScheduledThreadPoolExecutor` and need to adjust policies, configure:

~~~java
import java.util.concurrent.ScheduledThreadPoolExecutor;

ScheduledThreadPoolExecutor timer =
    new ScheduledThreadPoolExecutor(2);

timer.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
timer.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
timer.setRemoveOnCancelPolicy(true);
~~~

- **setExecuteExistingDelayedTasksAfterShutdownPolicy(false)**: do not run pending one-shot delayed tasks after shutdown.
- **setContinueExistingPeriodicTasksAfterShutdownPolicy(false)**: do not continue periodic tasks after shutdown.
- **setRemoveOnCancelPolicy(true)**: removes canceled tasks from the delayed queue promptly, avoiding retaining references when canceling many far-future tasks.

Configure only the policies you genuinely need; verify defaults and effects in the corresponding implementation's documentation.

## 24. Do not use a 24-hour fixed rate for a daily 09:00 schedule

A job to "send a report at 09:00 daily in the user's time zone" is **not equivalent** to "run every 24 hours," especially across DST transitions.

**ScheduledExecutorService** takes relative delays. To schedule by civil calendar time:

1. Identify the **ZoneId**, **LocalTime**, eligible day rules, and DST policy.
2. Compute the next **ZonedDateTime** run per calendar rules.
3. Convert to an **Instant** and compute the delay from the current clock.
4. Call **schedule** for a single run.
5. After execution, recompute the next run from the calendar rules (never add 24 hours to the old `Instant`).
6. Handle restarts and missed executions per business requirements.

Example computing the next run date/time in a zone:

~~~java
import java.time.*;

static ZonedDateTime nextDailyRun(
        Clock clock, ZoneId zone, LocalTime localTime) {

    ZonedDateTime now = ZonedDateTime.now(clock.withZone(zone));
    ZonedDateTime candidate = now.toLocalDate()
        .atTime(localTime)
        .atZone(zone);

    if (!candidate.toInstant().isAfter(now.toInstant())) {
        candidate = now.toLocalDate().plusDays(1)
            .atTime(localTime)
            .atZone(zone);
    }

    return candidate;
}
~~~

Once **candidate** is computed, obtain the delay:

~~~java
Instant current = Instant.now(clock);
Duration delay = Duration.between(current, candidate.toInstant());

long delayMillis = Math.max(0, delay.toMillis());

ScheduledFuture<?> alarm = scheduler.schedule(
    () -> runDailyJob(),
    delayMillis,
    TimeUnit.MILLISECONDS
);
~~~

This is an illustrative skeleton; **runDailyJob()** is the business function. Real systems must define **DST gaps/overlaps**, rounding resolution handling, missed runs, time-zone changes, and clock drift. If schedules must survive restarts, an in-memory scheduler alone is insufficient: persist schedules and execution state or use a dedicated job scheduler.

## 25. Virtual threads and ExecutorService in Java 27

**Executors.newVirtualThreadPerTaskExecutor()** has been an official API since Java 21. It creates a dedicated virtual thread for each submitted task, rather than a fixed pool of platform threads.

~~~java
import java.util.concurrent.*;

try (ExecutorService tasks =
         Executors.newVirtualThreadPerTaskExecutor()) {

    Future<String> result = tasks.submit(() -> {
        // Illustration: I/O-waiting task can use a virtual thread.
        return "done";
    });

    System.out.println(result.get()); // done
}
~~~

Virtual threads are especially helpful when there are many **I/O-waiting** tasks. Do not assume they speed up **CPU-bound** tasks proportionally or remove the need to bound DB/API connections. Finite resources in database connections, network, memory, and downstream rate limits still require protection.

**There is no standard equivalent like "newScheduledVirtualThreadPerTaskExecutor" among the common factories.** You can use a `ScheduledExecutorService` to trigger scheduled work and then dispatch I/O tasks to a virtual-thread executor with its own lifecycle if truly needed. When doing so, carefully design cancellation, interruption, and closing of both executors.

Do not pull in preview structured-concurrency APIs just to solve basic `ExecutorService`/`Future` problems when stable APIs here already meet the requirements.

## 26. How does Future differ from CompletableFuture?

**Future** is a simple handle to check, cancel, or await a single piece of work. Its primary design is not pipeline-style callback chaining to transform results.

**CompletableFuture** adds methods such as **thenApply**, **thenCompose**, **thenCombine**, **exceptionally**, and **handle**:

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> answer =
    CompletableFuture.supplyAsync(() -> 21)
        .thenApply(value -> value * 2);

System.out.println(answer.join()); // 42
~~~

Distinguish:

- **ExecutorService + Future**: straightforward when actively managing workers, submitting multiple Callables, and awaiting results.
- **CompletableFuture**: convenient for composing asynchronous stages or registering actions upon result arrival.
- **ScheduledExecutorService**: suitable when delayed triggers or periodic execution are needed.

`CompletableFuture` does not replace a scheduler and does not automatically ensure tasks run in a bounded thread pool. With **supplyAsync** without passing an `Executor`, understand which default executor is used and its impact on overall load.

## 27. Complete example: executor, Future, and scheduler

Standalone example **ExecutorAndSchedulerDemo.java** combining `Callable`, timed results, one-shot scheduling, and a periodic task with explicit cancellation.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ExecutorAndSchedulerDemo {
    static int square(int number) {
        return number * number;
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService workers = Executors.newFixedThreadPool(2);
             ScheduledExecutorService timer =
                 Executors.newScheduledThreadPool(1)) {

            Future<Integer> first = workers.submit(() -> square(7));
            Future<Integer> second = workers.submit(() -> square(11));

            System.out.println("Results: "
                + first.get(2, TimeUnit.SECONDS)
                + ", "
                + second.get(2, TimeUnit.SECONDS));

            ScheduledFuture<String> once = timer.schedule(
                () -> "ready",
                100,
                TimeUnit.MILLISECONDS
            );

            System.out.println("One-shot: "
                + once.get(2, TimeUnit.SECONDS));

            CountDownLatch observedThree = new CountDownLatch(3);
            AtomicInteger counter = new AtomicInteger();

            ScheduledFuture<?> periodic = timer.scheduleWithFixedDelay(
                () -> {
                    int n = counter.incrementAndGet();
                    System.out.println("Tick " + n);
                    observedThree.countDown();
                },
                0, 75, TimeUnit.MILLISECONDS
            );

            try {
                boolean completed = observedThree.await(
                    3, TimeUnit.SECONDS
                );
                System.out.println("Observed three ticks: " + completed);

            } finally {
                // Cancel periodic schedule so close() does not wait forever.
                periodic.cancel(false);
            }
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ExecutorAndSchedulerDemo.java
java ExecutorAndSchedulerDemo
~~~

Typical output:

~~~text
Results: 49, 121
One-shot: ready
Tick 1
Tick 2
Tick 3
Observed three ticks: true
~~~

**Actual log order and timing can vary.** Never write unit tests depending on threads printing in an exact sequence unless required by contract. On an overloaded machine, a timed operation may also time out; in that case this demo propagates the exception via `main`'s **throws Exception**.

**Why can the demo terminate cleanly?** `Future.get` awaits the Callables; the one-shot scheduled task produces a result; `CountDownLatch` awaits three executions; `finally` calls **cancel(false)** to stop further periodic runs; try-with-resources closes both executor and scheduler.

## 28. Common mistakes and how to prevent them

| Symptom | Common Cause | Resolution |
|---|---|---|
| Request handles slowly despite submitting tasks | Caller immediately calls **get()** and blocks | Block only when necessary; use timeouts or another model |
| Future.isDone() is true but no result exists | Task failed or was canceled | Inspect state; handle ExecutionException/CancellationException |
| **get(timeout)** expires yet task keeps running | Timeout bounds only the wait | Consider cancel(true), I/O timeouts, and cooperative cancellation |
| **cancel(true)** does not stop work | Task ignores interrupts | Design interruption checks, resource timeouts, idempotency |
| Executor does not exit after main finishes | Pool still active or task never ends | Explicit close/shutdown and clear lifecycle |
| close() hangs a very long time | Stuck task or far-future delayed task | Bound tasks and configure scheduler shutdown policies |
| Fixed pool RAM usage grows | Unbounded queue, producer faster than consumer | Bounded queue, backpressure, rejection |
| Cached pool spawns too many threads | Unbounded workload ingestion | Control load; pick bounded pool or virtual threads appropriately |
| Nested Future.get hangs in single-thread pool | Parent task awaits child task in same pool | Restructure dependencies or change executors |
| Periodic task silently stops running | One run threw an exception | Observe ScheduledFuture; handle expected errors |
| **periodicFuture.get()** never returns | Periodic tasks have no final success value | Do not use get to await "one tick"; use latches/metrics/events |
| Fixed rate falls behind on slow tasks | Execution exceeds period | Evaluate fixed-delay, shrink work, scale capacity carefully |
| Daily report shifts by 1 hour on DST | Used 24-hour fixed-rate | Recompute local civil time using ZoneId |
| Shutdown rejects new tasks | Executor already shut down | Manage lifecycle and handle RejectedExecutionException |
| Data lost when tasks increment a counter | Unsynchronized shared state | AtomicInteger, locks, or concurrent collections |
| Task errors missing from logs | Future from submit was ignored | Retain and observe Futures with a logging policy |
| Assuming virtual threads grant infinite resources | I/O/downstream limits still exist | Semaphores/rate limits/connection pools |
| Task canceled yet side effects still happened | Cancellation does not roll back prior work | Idempotency and proper transactions |

## 29. Practice exercises

**Exercise 1 — Callable and Future:** Use a three-worker fixed thread pool to compute squares of numbers 1 through 10. Collect Futures in order and print results; explain why result order can differ from task completion order.

**Exercise 2 — Timeout and interruption:** Create a Callable sleeping for one second and call `get` with a 100 ms timeout. Catch `TimeoutException`, call `cancel(true)`, and have the task respond properly to `InterruptedException`. Do not rely on `isDone` alone to infer all side effects stopped.

**Exercise 3 — invokeAll/invokeAny:** Simulate three data sources with different response times. Compare `invokeAll` and `invokeAny` regarding return timing, ordering, and how remaining tasks are canceled. Add a case where one source fails.

**Exercise 4 — Two periodic modes:** With a Runnable taking 250 ms and a 100 ms schedule interval, observe fixed-rate vs. fixed-delay. Use `System.nanoTime` to measure **intervals between starts** rather than deriving deadlines from wall-clock timestamps.

**Exercise 5 — Periodic exception:** Schedule a Runnable that throws `RuntimeException` on its third run. Observe **isDone**, **get**, and how subsequent executions stop. Propose a retry policy or transition to stopping and alerting.

**Exercise 6 — Bounded pool:** Use `ThreadPoolExecutor` with two workers, a small queue, and `AbortPolicy`. Submit many slow tasks and inspect `RejectedExecutionException`. Define how callers respond under overload instead of retrying forever.

**Exercise 7 — Daily schedule:** Design computing the next 09:00 run in `America/New_York` for days before and after DST. Show how delay is computed from current `Instant` and how to reschedule after each completion.

**Exercise 8 — Lifecycle:** Write a service owning an `ExecutorService` with `start`/`stop` methods. On stop, reject new tasks, give existing tasks a deadline to finish, then request cancellation and emit metrics. Separately test the case where the waiting thread is interrupted.

## 30. Checklist for using ExecutorService in Java 27

- [ ] Choose **Runnable** when no return value is needed, **Callable** when a result or checked exception is needed.
- [ ] Clearly distinguish **execute** from **submit**.
- [ ] Never treat **submit** as proof that a task has completed.
- [ ] Use **get(timeout, unit)** or meaningful wait budgets instead of waiting indefinitely when deadlines exist.
- [ ] Distinguish **ExecutionException**, **TimeoutException**, **InterruptedException**, and **CancellationException**.
- [ ] Never swallow interrupts; restore interrupted status when not propagating checked exceptions to callers.
- [ ] Understand that **cancel(true)** only attempts interruption and does not roll back side effects.
- [ ] Ensure shared mutable state has appropriate synchronization.
- [ ] Decouple executor lifecycle from individual request lifecycles where needed.
- [ ] Use try-with-resources or `shutdown`/`awaitTermination` with clear ownership.
- [ ] Never treat **shutdownNow** as a guarantee of forcibly terminating every task.
- [ ] Bound backlogs or apply backpressure/rejection policies when load can surge.
- [ ] Avoid deadlocks where a task awaits subtasks running in the same small pool.
- [ ] Choose **schedule** for one-shot, **fixed-rate** for cadence, and **fixed-delay** for post-completion intervals.
- [ ] Never call **get()** on a periodic future to wait for a normal run.
- [ ] Monitor periodic errors; a single unhandled exception cancels the whole schedule.
- [ ] Cancel periodic tasks and understand delayed-task policies on scheduler shutdown.
- [ ] Never substitute a 24-hour period for a daily 09:00 schedule when `ZoneId`/DST applies.
- [ ] Use virtual threads when many I/O-waiting tasks fit, while still bounding external resources.
- [ ] Write tests for shutdown, cancellation, timeouts, rejection, interruption, and periodic errors.

**Conclusion:** `ExecutorService` separates "what work to do" from "which thread runs it and how to manage it." `Future` provides a channel to observe, await, and request cancellation of work. `ScheduledExecutorService` adds delays and periodic execution, though it does not automatically guarantee durability, civil-calendar accuracy, or stopping tasks that already caused side effects. In Java 27, reliable usage comes from explicitly defining **lifecycle**, **resource bounds**, **error contracts**, **cancellation mechanisms**, and **schedule semantics**.

## References

- [Java SE 27 — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, invokeAll/invokeAny, shutdown, close, and happens-before.
- [Java SE 27 — Future](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): get, cancel, isDone, isCancelled, state, resultNow.
- [Java SE 27 — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): schedule, scheduleAtFixedRate, scheduleWithFixedDelay.
- [Java SE 27 — ScheduledThreadPoolExecutor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html): schedule cancellation and shutdown policies.
- [Java SE 27 — Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): factory methods, fixed pools, and virtual-thread-per-task executor.
- [Java SE 27 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): queues, thread counts, and rejection policies.
- [Java SE 27 — TimeUnit](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/TimeUnit.html): time units for timeouts/scheduling.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads as an official feature since Java 21.
