# Task Cancellation, Timeouts, and Cleanup at Asynchronous Boundaries in Aspects (AOP)

## 1. Problems an Aspect Needs to Solve

In Aspect-Oriented Programming (AOP), **task cancellation**, **timeouts**, and **resource cleanup** are cross-cutting concerns: many business operations need the same policy, yet timing, cancellation, and state-observation code should not be duplicated across every method.

The difficulty lies at the **asynchronous boundary**. A method can return a `Future` or `CompletionStage` almost immediately while the real work continues running on another thread. Therefore, "the method has returned" is not synonymous with "the task has ended." An Aspect wrapping only the initial call can miss later errors, outcomes, and resource releases.

Objectives of this lesson:

- Distinguish a cancellation request, a cancelled handle state, a result-wait timeout, and the actual stopping of background work.
- Determine how an Aspect should attach policies to the **call**, the **asynchronous result object**, and the **task lifecycle**.
- Manage deadlines, propagate cancellation signals, and perform cleanup by the true owner; avoid closing resources while a task is still using them.
- Recognize limitations of Java APIs such as `Future` and `CompletableFuture`, control race conditions, and make policies testable.

This lesson uses **general AOP**, illustrated with standard Java dynamic proxies/decorators to express around advice. The same principles apply to other weaving mechanisms provided they can intercept the appropriate join points.

## 2. Lifecycle Model: Invocation, Result, Task

Consider a `submit()` operation returning `Future<Result>`:

~~~text
Calling thread            Aspect                   Worker
    |                       |                        |
    |--- calls submit() --->|--- calls business ---->|
    |                       |<-- returns Future -----|
    |<-- receives Future ---|                        | working...
    |                       |                        |
    |--- get()/cancel() ---------------------------->|
    |                       |          completes / errors / receives cancel request
    |                       |                        | finally/close
~~~

There are **three milestones** to separate:

1. **End of synchronous call**: `submit()` returns a handle. "After returning" advice at this join point only observes the handle.
2. **Logical end of the handle**: `Future` reports success, error, or cancellation; a handle can also be synthetically completed via timeout.
3. **Actual end of the worker**: no longer uses resources; `finally` has run. Only this is the safe milestone to release worker-owned resources.

Milestones 2 and 3 **do not necessarily coincide**. Notably, `cancel(true)` may mark a `Future` cancelled while the worker is still handling interruption; `CompletableFuture.orTimeout(...)` may complete the result object while background computation keeps running.

A useful Aspect contract should answer: who owns the task, who is allowed to cancel, when does the deadline start, which object carries state, and which component is responsible for cleanup.

## 3. Task Cancellation: Cooperative Signal Instead of an Absolute Kill Switch

### 3.1. Meaning of the APIs

| Mechanism | What does it guarantee? | What does it NOT guarantee? |
| --- | --- | --- |
| `Future.cancel(false)` | Attempts to transition handle to cancelled; if the task has not started, it may be prevented from running | Does not forcibly stop an already-running task |
| `Future.cancel(true)` | Requests cancellation and **may interrupt** the executing thread in implementations like `FutureTask` | Does not guarantee business code stops immediately; interruption must be handled cooperatively |
| `Future.isCancelled()` | Cancelled state of the handle | Does not prove the worker has finished running `finally` |
| `Future.get()` after cancel | May throw `CancellationException` | Does not definitively show whether the caller cancelled or a deadline expired |
| `CompletableFuture.cancel(true)` | Completes the `CompletableFuture` in a cancelled state | The `mayInterruptIfRunning` parameter does **not** interrupt background computation per `CompletableFuture`'s contract |
| `CompletionStage` | Describes a processing chain and asynchronous result | The interface itself has no `cancel` method |

**Interruption is a cooperative signal.** Workers should check `Thread.currentThread().isInterrupted()` during long computations, or react to `InterruptedException` in interruptible blocking operations. When catching `InterruptedException` without rethrowing, usually restore the flag via `Thread.currentThread().interrupt()` before exiting. Never swallow interruption and silently keep running.

For remote requests or I/O that does not support interruption, cancellation may require a dedicated API to abort the request, close connections in a controlled manner, or pass a cancellation token. Do not equate interrupting a thread with the remote server having stopped processing.

### 3.2. Ownership and Propagation of Cancellation Requests

An Aspect should cancel a background task only if **the contract grants it cancellation ownership**. If multiple callers share one computation (single-flight, shared cache, multi-subscriber), one caller timing out does not automatically mean stopping the task for everyone.

Distinguish two policies:

- **Caller-scoped timeout/cancel**: a single caller stops waiting, detaches its subscriber, or returns its own error; the shared computation continues.
- **Operation-scoped timeout/cancel**: the deadline belongs to the task itself; if exceeded, the coordinator may request cancellation and release resources when the worker stops.

When an asynchronous chain has child tasks, propagation direction must be defined: does cancelling the parent cancel children, does one failing branch cancel remaining branches, does cancelling one shared branch affect others? Never assume all libraries propagate cancellation the same way.

### 3.3. State Transitions and Race Conditions

"Completion", "expiration", and "caller cancellation" events can occur almost simultaneously. Establish a policy where **whichever wins first publishes the corresponding state**, using atomic operations or library-provided completion mechanisms. An Aspect must never report both success and timeout for the same logical outcome.

Cases to account for:

- Task finishes before timer fires: timer inspects state and does not cancel.
- Timer fires before completion: handle may become cancelled, yet the worker must complete its exit path and cleanup.
- Cancelled before worker starts: resources allocated **only inside** the worker will not exist, so there is no cleanup on that path.
- Repeated cancellation: behavior should be idempotent; a single resource must not be closed twice by two threads handling timeout and cancel.
- Late-arriving results: if the caller already timed out, do not overwrite the timeout reply or reuse closed resources; handle/discard late results intentionally.

If you need to distinguish termination reasons precisely (deadline, caller, shutdown), store the reason separately using synchronized/atomic state; inspecting `CancellationException` alone is usually insufficient.

## 4. Timeouts: Distinguishing Waiting, Logical Completion, and Physical Stopping

### 4.1. Waiter timeouts

`future.get(200, TimeUnit.MILLISECONDS)` bounds **the wait time of the `get` call**. When it throws `TimeoutException`, the background task **can still be running**. The system only requests cancellation if policy explicitly calls `future.cancel(true)` or another stopping mechanism.

`CompletableFuture.orTimeout(duration, unit)` schedules completing **exceptionally with `TimeoutException` on that `CompletableFuture` itself** if it has not yet completed. It **does not interrupt** a running worker. Similarly, `completeOnTimeout(fallback, ...)` completes that object with a fallback value and also does not stop background work. Never use these APIs as proof that resources are safe to close.

### 4.2. Operation timeouts and overall deadlines

Per-step relative timeouts can exceed the overall budget. For example, a request with a 600 ms budget where three sequential steps each get 500 ms can take well over 600 ms. A coordinating Aspect should use an **overall deadline** and compute remaining budget at each boundary.

For measuring elapsed time within one process, use a monotonic clock:

~~~java
long deadlineNanos = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(600);

// Before each blocking operation:
long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Time budget exhausted");
}
String result = future.get(remainingNanos, TimeUnit.NANOSECONDS);
~~~

This snippet illustrates part of a method having a `future` variable of type `Future<String>` and declared `throws InterruptedException, ExecutionException, TimeoutException`. `System.nanoTime()` is for measuring elapsed intervals, **not** wall-clock time for logging or direct transfer across machines. When propagating deadlines between services, agree on representation and clock skew handling; typically a bounded remaining budget is transmitted.

A timeout policy must state clearly whether it measures from **when the caller begins the call**, **when the task is queued**, or **when the worker begins executing**; these three starting points yield very different numbers when an executor is overloaded. Also separate queue wait time, execution time, I/O timeout, and result-wait time.

### 4.3. Timers are resources too

An Aspect often uses a `ScheduledExecutorService` to trigger cancellation upon expiration. The timer must be cancelled once task completion can be confirmed; a scheduler should be shared with a well-defined lifecycle, avoiding creating a thread/timer service per request. With a plain `Future` lacking completion callbacks, a short-lived watchdog until the deadline may be acceptable, or add a completion-monitoring layer if early timer reclamation is needed.

Timing out does not make background tasks vanish: when cancellation is ineffective, concurrency limits, backpressure, and monitoring for overdue still-running tasks are required. Otherwise, the system may return timeouts very quickly while still exhausting threads, connections, or memory.

## 5. Lifecycle-Appropriate Resource Cleanup

### 5.1. Whoever creates it is responsible for closing it

Pragmatic rules:

- **Worker owns** files, sockets, cursors, buffers, or resources created to perform the work: close via `try-with-resources` or `finally` **right inside the worker**, after the last use.
- **Aspect owns** timers, context snapshots, timing measurements, callback registrations, or concurrency-limiting permits: reclaim these resources at the point matching the lifecycle it manages.
- **Caller owns** waiting for results: when the caller times out, the caller may stop waiting without arbitrarily closing resources the worker is still using.
- **Shared resources**: the owner manages reference counts/leases or service lifecycle; individual invocations must not close them arbitrarily.

A dangerous anti-pattern:

~~~java
// WRONG if background task still uses resource:
CompletableFuture<String> answer = computeUsing(resource)
        .orTimeout(200, TimeUnit.MILLISECONDS);
answer.whenComplete((value, error) -> resource.close());
~~~

Here `orTimeout` can mark `answer` as finished before the computation stops, so the `close()` callback runs prematurely. This is only an **erroneous illustration**, not a standalone Java program; the fix is for the actual task to own and close `resource` in `finally`, or to have a **physical completion** signal separate from the timed-out result.

### 5.2. Completion callbacks: strengths and limits

- `whenComplete((value, error) -> ...)` suits recording metrics/logs for both success and exceptional paths; do not assume it runs on a specific thread.
- `whenCompleteAsync(..., executor)` moves the callback to the specified executor; that executor must be managed and delayed or shutdown-rejected callbacks considered.
- `thenApply(...)` only runs on the success path and is **not** sufficient as cleanup for all terminations.
- Callbacks can throw errors. Do not let cleanup/telemetry errors mask the business root cause; handle cleanup errors separately when appropriate. `try-with-resources` has suppressed-exception mechanics that preserve traces when both the body and `close()` fail.

Crucially: a callback on a `CompletionStage` only reflects **that stage's logical lifecycle**. If the stage completes early due to a timeout, the callback does not prove the worker has exited.

### 5.3. Cleanup principles during cancellation

Inside the worker, place resource usage inside `try/finally`; when receiving an interrupt, take a valid exit path and let `finally` execute. Avoid manually invoking cleanup from **both** the Aspect's timeout branch **and** the worker's `finally` if both target the same resource. If multiple release paths are unavoidable, guard them with synchronized state and a well-designed idempotent `close()` contract.

After a handle transitions to cancelled, never assume all side effects rolled back. Operations that already sent emails, wrote to databases, or called remote APIs may have partially completed. Memory/connection cleanup and **business compensation** are two separate concerns; an Aspect cannot automatically undo every side effect.

## 6. Where Does the Aspect Attach Its Policy?

An around advice can:

1. Read configuration/contract: deadline, whether cancellation is permitted, error reporting strategy, and resource ownership.
2. Call the original method **exactly once**, record the start timestamp, and receive the `Future`/`CompletionStage`.
3. Attach a timer, observation callback, propagation token, or return a coordinating wrapper; avoid blocking the calling thread unless the API genuinely requires synchronous semantics.
4. Upon completion/timeout/cancel, report the proper status and reclaim **Aspect-owned resources**.
5. Keep worker cleanup ownership inside the worker; handle races among completion, timeout, and caller cancellation.

For advice running only around **a method returning a handle**, "after returning" sees the handle rather than necessarily the final value; "after throwing" at the call does not catch errors arising later inside the worker. To observe the final result, attach a callback or wrap an appropriate asynchronous abstraction.

When using advanced AOP, identify the exact **woven join point** (service call, submit operation, callback handler, or an executor layer), avoiding multi-layer double interception that schedules two timers or counts cleanup twice. Whether using proxies or weaving, internal calls that do not cross the corresponding interception boundary may bypass advice; exact behavior depends on the AOP mechanism.

## 7. Runnable Example: Aspect Applying a Deadline to a Future via JDK Dynamic Proxy

The example below uses Java 17+, standard library only. `DeadlineAspect` intercepts an interface method, receives a `Future`, and sets a watchdog. After 250 ms, the Aspect **requests** cancellation via `cancel(true)`. The sleeping worker reacts to interruption and always runs `finally`.

Create file `DeadlineAspectDemo.java`:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public class DeadlineAspectDemo {
    interface JobService {
        Future<String> submit();
    }

    static final class JobServiceImpl implements JobService {
        private final ExecutorService workers;

        JobServiceImpl(ExecutorService workers) {
            this.workers = workers;
        }

        @Override
        public Future<String> submit() {
            return workers.submit(() -> {
                System.out.println("worker: started");
                try {
                    Thread.sleep(1_200);
                    return "OK";
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw e;
                } finally {
                    System.out.println("worker: cleanup");
                }
            });
        }
    }

    static final class DeadlineAspect implements InvocationHandler {
        private final JobService target;
        private final ScheduledExecutorService scheduler;

        DeadlineAspect(JobService target, ScheduledExecutorService scheduler) {
            this.target = target;
            this.scheduler = scheduler;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            Object returned;
            try {
                returned = method.invoke(target, args);
            } catch (InvocationTargetException e) {
                throw e.getCause();
            }

            if (returned instanceof Future<?> future) {
                scheduler.schedule(() -> {
                    if (!future.isDone() && future.cancel(true)) {
                        System.out.println("aspect: requested cancel due to timeout");
                    }
                }, 250, TimeUnit.MILLISECONDS);
            }
            return returned;
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService workers = Executors.newSingleThreadExecutor();
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();
        try {
            JobService service = (JobService) Proxy.newProxyInstance(
                    JobService.class.getClassLoader(),
                    new Class<?>[] { JobService.class },
                    new DeadlineAspect(new JobServiceImpl(workers), scheduler));

            Future<String> result = service.submit();
            try {
                System.out.println("caller: " + result.get());
            } catch (CancellationException e) {
                System.out.println("caller: future was cancelled");
            }
        } finally {
            workers.shutdown();
            scheduler.shutdown();
            if (!workers.awaitTermination(2, TimeUnit.SECONDS)) {
                workers.shutdownNow();
            }
            if (!scheduler.awaitTermination(2, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }
}
~~~

Compile/run:

~~~bash
javac DeadlineAspectDemo.java
java DeadlineAspectDemo
~~~

When the worker starts in time and is interrupted after the deadline, messages like these appear:

~~~text
worker: started
aspect: requested cancel due to timeout
caller: future was cancelled
worker: cleanup
~~~

**The order of the middle/last two lines may vary**: the caller can receive `CancellationException` while the worker is still entering `finally`, and the scheduler may print its log after `Future` transitions state. If the worker did not start before cancellation, `"worker: started"` and worker cleanup may not appear. That is the nature of concurrency, not a syntax bug.

Intentional limitations of the example:

- JDK proxy intercepts calls through the `JobService` **interface**; it does not automatically intercept all methods or self-invocations.
- The timer sets the deadline from when the Aspect receives the `Future`. This milestone may differ from when queued work starts.
- `cancel(true)` works with `Thread.sleep` because sleep reacts to interruption. An uncooperative worker may keep running.
- In this minimal example, the watchdog stays scheduled for 250 ms even if the task finishes early. A production version should cancel the timer on actual completion, track cancellation reason, and manage executor lifecycle.
- `result.get()` receives `CancellationException`, **not `TimeoutException`**: this is a timeout policy expressed via handle cancellation. If the API requires distinguishing "expired" from "user cancelled", a dedicated status/result wrapper is needed.

## 8. Runnable Example: CompletableFuture and Cooperative Cancellation Token

`CompletableFuture.cancel(true)` does not interrupt background computation like `FutureTask`. One option when designing workers under your control is a shared **cancellation token**. The example below limits caller wait time and then trips the token; the worker checks the token at each step and closes its own resource only after truly exiting.

Create file `CooperativeCleanupDemo.java`:

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class CooperativeCleanupDemo {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() {
            System.out.println("resource: closed");
        }
    }

    static CompletableFuture<String> start(
            ExecutorService executor, AtomicBoolean cancelled) {
        return CompletableFuture.supplyAsync(() -> {
            try (Resource resource = new Resource()) {
                for (int step = 0; step < 5; step++) {
                    if (cancelled.get()) {
                        throw new CancellationException("Cancellation requested");
                    }
                    Thread.sleep(100);
                }
                return "OK";
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new CompletionException(e);
            }
        }, executor).whenComplete((value, error) -> {
            System.out.println("observer: worker finished");
        });
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        AtomicBoolean cancelled = new AtomicBoolean(false);
        try {
            CompletableFuture<String> result = start(executor, cancelled);
            try {
                System.out.println("caller: " + result.get(180, TimeUnit.MILLISECONDS));
            } catch (TimeoutException e) {
                cancelled.set(true);
                System.out.println("caller: timed out, cancel signal sent");
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Compile/run:

~~~bash
javac CooperativeCleanupDemo.java
java CooperativeCleanupDemo
~~~

Normally the program prints these three messages (the order of observer/resource lines relative to the caller line may interleave due to thread scheduling):

~~~text
caller: timed out, cancel signal sent
resource: closed
observer: worker finished
~~~

Here `get(180, ...)` only bounds **waiting**; `AtomicBoolean` is the signal the worker cooperatively checks. `Resource` is created and closed inside the worker; the caller does not close it at the exact timeout instant. The program keeps the executor alive long enough for the worker to finish its cleanup path.

Do not assume a token can immediately halt an operation that never checks the token: to cancel long I/O promptly, dedicated I/O timeouts/cancellation must be designed. In this example, the worker may take up to roughly one more sleep step before observing the signal, depending on scheduling.

## 9. Error Handling at Asynchronous Boundaries

An Aspect must distinguish error categories and propagate them per contract:

| Scenario | What the caller typically sees | Handling approach |
| --- | --- | --- |
| Error thrown immediately on method call | Exception at synchronous join point | Synchronous advice handles, logs, then propagates per contract |
| Worker fails while executing `Callable` | `ExecutionException` on `Future.get()`; cause in `getCause()` | Observe the cause; do not classify every exception as timeout |
| `CompletableFuture` completes with error | `CompletionException` via `join()`, or `ExecutionException` via `get()` | Preserve cause chain and asynchronous context |
| Caller `get(timeout)` expires | `TimeoutException` at wait operation | Decide whether to only stop waiting or request operation cancellation |
| `Future` is cancelled | `CancellationException` when retrieving result | Distinguish cancellation reason via dedicated metadata/state if needed |
| Worker receives interrupt | May be `InterruptedException` or code-specific exit path | Restore interrupt flag when appropriate, run `finally` |
| Cleanup failure | Exception when closing resource/callback | Preserve primary cause, record cleanup error; avoid false success |

If an Aspect turns an error into a fallback, note explicitly that fallback **only resolves the logical result** and does not necessarily stop the physical task. With retries, each attempt must use the remaining deadline budget, and must not retry on cancellation or after the timeout budget expires unless explicitly permitted by policy. Never blindly retry operations with non-idempotent side effects.

## 10. Advanced Design Scenarios

### 10.1. Context across thread boundaries

Trace metadata, correlation IDs, caller identities, or `ThreadLocal` values do not automatically transfer reliably to another executor. If an Aspect captures context before `submit` and restores it in the worker, it must:

- Capture **needed values**, avoiding references to unsafe mutable data.
- Install context as soon as the worker starts, then restore/clear it in `finally` so it does not leak to the next task reusing the thread.
- Propagate appropriate context into callbacks that may run on another thread.
- Never use caller timeout time to wipe context the worker still needs; separate caller context from worker context.

### 10.2. Bulkhead, concurrency, and shared resources

If an Aspect acquires a semaphore permit before submitting, it must determine when the permit is released. **Releasing the permit as soon as a `Future` is marked cancelled can be wrong** if the worker is still running and using the bounded resource. When limiting actually active workers, release the permit only when the physical worker exits in `finally`. When limiting waiting callers, lifetime may differ. The two limit kinds should not share one ambiguous counter.

For tasks already accepted by a queue but not yet run, cancelling before start requires the coordinator to reclaim the queued task's slot/permit; relying purely on worker `finally` will not handle the "never executed" path.

### 10.3. Nested async, fan-out, and partial success

An operation may invoke multiple concurrent branches. When one branch times out, policy may wait for remaining branches, cancel the whole group, return partial results, or wait for all cleanup before declaring `"operation drained"`. The Aspect must choose explicit semantics and an overall deadline; never assume `allOf`, `thenApply` chains, or cancelling a `CompletableFuture` automatically cancels all underlying computations.

### 10.4. Late results and callbacks running after cancellation

If an observer receives two signals along competing paths (timeout and completion), use atomic state to publish **a single logical terminal event**. A separate event for `"worker actually exited"` may still be needed for resource management and metrics. Never conflate the `"request timeout"` metric with `"task stopped"`.

If a callback both records results and performs cleanup, ensure correctness if a timeout arrives between those two steps; decouple cleanup from result publishing and use appropriate synchronization primitives for shared resources.

## 11. Design and Testing Checklist

Before applying a timeout/cancel/cleanup Aspect to an asynchronous API, verify:

1. **Correct join point scope**: which calls are intercepted, which bypass proxy/weaving, is there duplicate interception?
2. **Correct lifecycle**: record invocation return, logical completion, and physical completion separately; define owner for each resource.
3. **Consistent deadline**: from which milestone is it measured, how does parent budget pass to children, is elapsed time measured with a monotonic clock?
4. **Contractual cancellation**: who may cancel, cancel handle or worker, are interrupt/token/transport actually supported, do subscribers share work?
5. **Safe cleanup**: runs when resource is no longer used, covers success/error/cancel, preserves original error, and prevents double-close.
6. **Complete observability**: distinguish deadline expiration, explicit cancellation, worker failure, and cleanup failure; alert on workers still alive after timeout.
7. **Race testing**: use `CountDownLatch`, `Phaser`, or deterministic executors instead of only `Thread.sleep`; create cases completing right at timeout, cancelled before running, cancelled while running, repeated cancel, cleanup errors, workers ignoring interrupts, and concurrent shutdown.
8. **Resource conservation testing**: verify each resource is reclaimed exactly once, never used after closing, timers/permits are returned at the right time, and no orphan tasks remain after the caller exits.

When a timeout occurs, the key question is not merely "did the caller receive an error?", but also "**is the physical task still running, who holds the resources, and who will bring it back to a safe state?**" That is the core responsibility of an AOP policy properly designed at the asynchronous boundary.