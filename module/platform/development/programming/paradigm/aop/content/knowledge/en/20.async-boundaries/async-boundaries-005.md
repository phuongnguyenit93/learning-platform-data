# Asynchronous Boundaries in AOP: Do Not Hold Short-Lived Call Resources for Long-Running Work

## 1. The Core Problem

In Aspect-Oriented Programming (AOP), an advice can wrap a method call or execution to add logging, timing, tracing, authorization checks, or resource management. With synchronous methods, when the method ends is usually close to when the work ends. With asynchronous methods, these two points diverge:

1. **Short-lived call:** the method creates, registers, or submits work and returns very quickly (for instance returning a `CompletionStage`, `Future`, a stream publisher, or just `void`).
2. **Long-running work:** the actual processing continues on an executor, another thread, a scheduler, or after an external event; it may succeed, fail, time out, or be cancelled.

**Design rule:** resources whose lifecycle is tied to the short-lived call must be closed when that call ends. Resources needed for the long-running work must be owned, opened, and released according to the lifecycle of the work itself. Never extend a scope solely so the advice can see the final outcome.

Examples of short-lived call resources: a context scope bound to the current thread, a local guard/lock, timing state for the invocation, or a request proxy object valid only while the call is alive. Examples of task resources: connections to external systems, file handles, task-scoped transactions, or per-subscription resources. Each category has a different owner and closing rule; do not infer lifetime from class names.

## 2. Why Ordinary Around Advice Is Easily Misunderstood

Suppose a method initiates processing and immediately returns a `CompletionStage`:

~~~java
CompletionStage<Report> generateReportAsync(ReportRequest request);
~~~

This is an illustrative API declaration, not a standalone program. An around-style interceptor might execute as:

~~~text
Enter advice
  -> before proceed(): call starts
  -> proceed(): method returns CompletionStage
  -> after proceed(): call has returned, work may not be done
Leave advice
  -> later: CompletionStage completes, fails, or is cancelled
~~~

Consequences for common advice kinds:

| AOP interception point | What can be concluded | What cannot be concluded |
| --- | --- | --- |
| Before | Method is about to be called/executed | Async work has started or will definitely complete |
| After returning | Method returned a value normally, possibly a work handle | That handle has succeeded |
| After throwing | Method threw a synchronous error during invocation/execution | All errors that will occur later in the work |
| After/finally | Intercepted execution has exited the method | The entire asynchronous task has finished |
| Around combined with completion callback | Can observe both return milestone and completion milestone, if API supports it | Callback automatically owns permission to close all related resources |

AOP must identify the right **join point** and **observed lifecycle**. Depending on weaving/proxy/interception style, an interceptor may apply at a call site, an execution, or a point inside a processing chain; not every asynchronous instruction automatically passes through the same join point.

## 3. Distinguishing Four Lifecycles

**Invocation lifecycle:** starts upon entering the join point and ends when the method returns or throws a synchronous error. Pre/post `proceed()` operations, short-call locks, and invocation-bound scopes belong to this lifecycle.

**Task lifecycle:** from when the work is scheduled or starts executing until the work actually stops. Resources used only within the task should be allocated at the execution site and closed in the task's `finally`/try-with-resources.

**Asynchronous result lifecycle:** a `CompletionStage` completes with a value or an error. This milestone is useful for outcome metrics and tracing. However, a stage can be forcibly completed due to timeout/cancellation while underlying code is still running; handle completion does not always prove underlying resources have been reclaimed.

**Cross-boundary propagated context lifecycle:** trace ID, correlation ID, minimal identity, or immutable metadata can be captured at submission time, then reattached in a controlled manner when the task actually runs. Never assume the calling thread's `ThreadLocal`, transaction context, request object, or locks travel automatically with the task.

Ask for every resource: **Who opens it? Who uses it? Who closes it? At which milestone does it close even on error, cancellation, or timeout?** Any resource without clear answers is a sign that ownership must be revisited.

## 4. The Mistake: Stretching the Invocation Scope Across Asynchronous Work

An error-prone design is opening a resource before `proceed()`, then holding it until the `CompletionStage` completes:

~~~text
around:
    resource = openShortLivedResource()
    stage = proceed()
    registerOnCompletion(stage, () -> resource.close())
    return stage
~~~

This pseudocode depicts an **anti-pattern**, not implementation advice. It can cause:

- **Holding resources too long:** connections, locks, permits, or request objects remain held while the task sits in a queue or waits on I/O.
- **Wrong thread:** a scope bound to thread A is closed inside a callback on thread B; abstractions with thread affinity may fail or corrupt state.
- **Leaks:** the task never completes, there is no callback, or the synchronous exception path fails to close the resource properly.
- **System exhaustion:** a short request consumes a limited resource for the duration of a multi-minute job, exhausting pools and inflating tail latency.
- **Broken transaction boundaries:** an invocation resource/transaction is used outside the span in which it is guaranteed valid.

More precisely, **not every resource must close the moment the method returns**: a resource designed specifically for the task may live longer. The mistake lies in taking a short-scoped resource and turning it into a long-scoped one by default.

## 5. The Right Pattern: Separate Call Scope and Execution Scope

A sound design can have three layers of responsibility:

1. **Advice at invocation:** capture timestamps and minimal metadata, identify the operation, call `proceed()` exactly once, handle synchronous errors, and release all short-lived scopes before returning.
2. **Task owner:** when the processing code actually executes, acquire needed resources and close them in the task's own `finally`/try-with-resources; pass across the boundary only necessary data with an independent lifecycle.
3. **Completion observer:** if the return type exposes a completion signal, register a lightweight callback to update outcome and duration. The callback must not hold invocation locks/connections and must not swallow or alter business errors unintentionally.

Conceptual example:

~~~text
Caller / advice            Executor / task                  Completion observer
----------------           ----------------                 -------------------
capture immutable context
open invocation scope
try:
    stage = proceed()
finally:
    close invocation scope
return stage                 start task
                             open task resource
                             try: do real work
                             finally: close task resource
                             finish stage ----------------> record outcome/duration
~~~

Here the short call may already have finished before the task starts. If the task cannot run or is rejected from scheduling, the error path of the submit/`proceed` operation must be handled separately.

## 6. Runnable Java 17 Example: Around-Style Wrapper Observing CompletionStage

The following example simulates the responsibilities of around advice with a plain Java function so it can be compiled and tested directly without depending on a specific weaving library. It demonstrates closing the task resource at the right time and observing completion at the right time.

Create **`AsyncBoundaryDemo.java`**:

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Supplier;

public final class AsyncBoundaryDemo {

    static final class TaskResource implements AutoCloseable {
        TaskResource() {
            System.out.println("RESOURCE_OPEN");
        }

        String process() {
            return "done";
        }

        @Override
        public void close() {
            System.out.println("RESOURCE_CLOSE");
        }
    }

    static <T> CompletionStage<T> observeAround(
            Supplier<? extends CompletionStage<T>> proceed) {

        long startedNanos = System.nanoTime();
        final CompletionStage<T> original;

        try {
            // Equivalent to proceed(): this call only returns a handle.
            original = Objects.requireNonNull(proceed.get(), "stage");
        } catch (RuntimeException | Error failure) {
            System.out.println("SYNC_FAILURE");
            throw failure;
        }

        System.out.println("METHOD_RETURNED");

        // Measure stage result without pulling TaskResource outside the task.
        return original.whenComplete((value, failure) -> {
            long elapsedNanos = System.nanoTime() - startedNanos;
            // In a real system, record elapsedNanos into metrics.
            if (failure == null) {
                System.out.println("ASYNC_SUCCESS");
            } else {
                System.out.println("ASYNC_FAILURE");
            }
        });
    }

    static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new CompletionException(e);
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch mayStart = new CountDownLatch(1);

        try {
            CompletionStage<String> result = observeAround(
                    () -> CompletableFuture.supplyAsync(() -> {
                        await(mayStart);
                        // Task-owned resource: opened when running, closed before
                        // the supplier finishes, even if process() throws.
                        try (TaskResource resource = new TaskResource()) {
                            return resource.process();
                        }
                    }, executor));

            System.out.println("CALLER_CONTINUES");
            mayStart.countDown();

            // join() is only for the demo program to wait and print the result.
            System.out.println(
                    "RESULT=" + result.toCompletableFuture().join());
        } finally {
            mayStart.countDown();
            executor.shutdown();
        }
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac AsyncBoundaryDemo.java
java AsyncBoundaryDemo
~~~

Output deterministic due to `CountDownLatch` and completion chaining:

~~~text
METHOD_RETURNED
CALLER_CONTINUES
RESOURCE_OPEN
RESOURCE_CLOSE
ASYNC_SUCCESS
RESULT=done
~~~

**Explanation:** `mayStart` prevents the work from opening `TaskResource` while the short call is still running; after the caller continues, the resource is created inside the supplier. Try-with-resources closes the resource before the supplier's stage completes. The `whenComplete` callback observes the stage outcome; it holds no resource. You must not place `join()`/`get()` into around advice on a request thread because doing so accidentally turns an asynchronous API into a synchronous wait.

Notes when applying this pattern:

- `whenComplete()` creates **a new dependent stage**. If the observation callback itself throws an error, the returned stage can be affected (especially when upstream succeeded). Therefore, the callback must be lightweight, safe, and never throw exceptions outward; if preserving the exact identity/semantics of the original stage is required, carefully choose how to register the side effect and return the original stage itself.
- If upstream failed, the callback receives a `Throwable` representing the failure; depending on the path, a `CompletionException` may wrap the cause. Logging may unwrap to classify, but must not accidentally swallow the error.
- The callback does not necessarily run on the caller's thread and may run immediately upon registration if the stage is already completed. Do not rely on the current `ThreadLocal`; a slow callback can stall the completing thread.
- The dependent stage returned by `whenComplete` does not automatically propagate cancellation backward to the original task. Cancellation policy must be defined where the work is owned.

## 7. Separating Result Observation from Resource Ownership

**Observation** and **ownership** are two distinct responsibilities. An aspect observing completion to record metrics does not mean the aspect should open/close the task's files, transactions, or network connections. Placing cleanup on the unit that owns the resource ensures all exit paths are covered:

~~~java
// Illustrative snippet placed INSIDE the task body itself.
try (InputStream input = openInput()) {
    process(input);
} finally {
    releaseTaskPermit();
}
~~~

The snippet above is only a fragment, requiring `openInput()`, `process()`, and `releaseTaskPermit()` to be defined by the application. If `releaseTaskPermit()` could be called when the permit was never acquired, track ownership with local state; `finally` does not automatically fix partial allocation failures.

For a thread-scoped context:

~~~text
invoke thread:
    attach context for invocation
    try: submit immutable context snapshot + task
    finally: detach invocation context

worker thread:
    attach reconstructed task context
    try: process task
    finally: detach worker context
~~~

Do not directly pass an open scope for another thread to close on your behalf. For retried or forked tasks, each branch needs its own context/scope, avoiding closing the same object multiple times unless the public API contract permits it.

## 8. Choosing Completion Points by API Type

| API Type | Invocation end milestone | How to observe long-lived outcome | Risks to handle |
| --- | --- | --- | --- |
| `CompletionStage` / `CompletableFuture` | When the stage is returned | `whenComplete` or equivalent completion hook | Callback errors, dependent stage, cancellation, and timeouts |
| Plain `Future` | When the `Future` is returned | Task/executor owner reports result; a properly managed adapter can be used | No standard completion callback; do not block advice with `get()` |
| Publisher/lazy stream | When the stream descriptor is returned | `subscribe`/`onNext`/`onError`/`onComplete`/`cancel` signals in subscription lifecycle | May not run until subscribed; multiple subscriptions and cancellations |
| `void submit` / fire-and-forget | After submitting work | Job ID, event, task wrapper, or dedicated tracking system | No handle for advice to infer final state |
| Callback-based API | After registering callback | Wrapper on result callback, obeying callback contract | Multiple callbacks, sync vs. async invocation, altered ordering |
| Branched task chains | After submitting initial branch | Observe the official business aggregation/join stage | One branch finishing is not the entire workflow finishing |

With `Publisher`, **never subscribe on your own just to measure**: doing so can trigger the work an extra time. AOP tooling must understand the terminal or cancellation signals of each subscription. With plain `Future`, calling `get()` inside advice both blocks and risks deadlock if it holds a resource that the worker needs.

## 9. Synchronous and Asynchronous Errors Must Have Separate Handling Paths

An around advice can encounter at least the following scenarios:

- **`proceed()` throws directly:** return/propagate the synchronous error and close the invocation scope right there. There is no valid stage on which to register an observer.
- **`proceed()` returns an already-failed stage:** the call itself returned normally; the completion observer sees the error. Do not treat it as a success merely because after-returning ran.
- **Task fails after return:** the task closes its own resources in `finally`; the completion observer records failure; the business error must continue to the stage's consumer per the API contract.
- **Task rejected by executor:** submission can throw `RejectedExecutionException` right inside `proceed()`, which is a synchronous error; do not fabricate a mythical workflow that was never scheduled.
- **Task cancelled/timed out:** know exactly which signal completes the handle and which confirms the background code actually stopped. Exceptional completion or timeout on a `CompletableFuture` does not guarantee running code was interrupted or cleaned up.
- **Observer itself fails:** guard the metric/logging recording path to avoid turning a successful task into a spurious failure or masking the root cause.

It is often helpful to record distinct state fields such as **INVOCATION_RETURNED**, **SCHEDULED/REJECTED**, **TASK_STARTED**, **COMPLETED/FAILED/CANCELLED**, and **RESOURCE_RELEASED** when they carry real architectural meaning. Do not emit unprovable states.

## 10. Timeout, Cancellation, and Cleanup: Three Non-Identical Events

Suppose a job performs long-running I/O. The caller times out after 2 seconds, while the background task needs more time to stop or does not support interruption.

- **Waiter timeout** means stopping waiting for the result; it does not prove I/O has finished.
- **Handle cancellation** may only transition the state of the result proxy. Whether an interrupt signal is sent and whether execution actually stops depends on the API/implementation.
- **Actual resource cleanup** must run in the owner/task when processing code leaves the scope using the resource.

Therefore, do not attach closing a connection still actively used by a task to an external timeout callback without a safe stopping protocol. Design cooperative cancellation: the task checks the cancel signal, sets timeouts on appropriate I/O operations, releases resources in `finally`, and then emits the real termination signal. If early close is used to force a background operation to stop, that must be allowed by the resource's API and properly synchronized.

In particular, completion of a dependent stage is not necessarily identical to the lifecycle of the original task; measure at the exact level you are reporting.

## 11. Context Propagation Across Boundaries

An Aspect commonly captures a correlation ID or trace information at method entry. When handing off work via an executor, transfer only **a minimal, permitted, immutable data snapshot**. On the worker, create a new scope and close it on the worker itself.

**Do not:**

- Rely on `ThreadLocal` propagating automatically from caller to pool thread.
- Pass mutable request/session objects or an open caller transaction into a background task.
- Hold an active tracing scope belonging to the caller thread and close it in a completion callback running on another thread.
- Store sensitive data in high-cardinality metric labels or unnecessary attributes.

**Do:**

- Capture trace ID/correlation ID, deadline, and necessary data in explicit form.
- Separate the submission span from the task span if the two lifecycles differ; represent parent/child or link relationships according to your tracing system.
- Reattach and detach context on the worker in `try/finally`, even when the executor reuses threads.
- Pass the deadline as a value; let the task manage its own timeout and cleanup.

## 12. Advanced Pointcut and Advice Design

To apply these principles consistently, establish:

**Pointcut scope.** Select the right public methods with async contracts or submit/execute points requiring observation. Do not indiscriminately scan every method returning `CompletionStage`: they could be wrappers, helpers, or internal callbacks, causing duplicate measurements and causing the observer to re-trigger the advice itself.

**Return value types.** Do not implicitly cast every result to `CompletionStage`. If the API can return `null`, have a clear policy (treat `null` as a contract violation or handle as a normal return). If a method returns `void` or a plain `Future`, select the appropriate hook technique from the table above.

**Call `proceed()` only once.** Calling it twice can submit two tasks or cause duplicate side effects. If the advice intentionally supports retry, that is a separate business policy requiring idempotency and per-attempt resource ownership.

**Correctness under nested advice.** If multiple Aspects attach callbacks, clearly define ordering and timing milestones; avoid closing the same resource twice, double-counting successes, or mistaking a wrapper stage's completion for the original task's completion.

**Reentrancy and recursion.** Metric loggers or callbacks may invoke methods that also match the pointcut; exclude internal calls or use a guard with guaranteed cleanup. Be careful with `ThreadLocal` guards when callbacks run on another thread.

**Execution overhead.** Every callback adds allocations and may retain references to captured objects until the stage completes. Never capture entire requests, resources, large objects, or closures tied to a closed scope. Bound metric labels and log sizes.

**Separate synchronous duration from end-to-end duration.** Duration of `proceed()` is method return time; duration of completion is time until the completion signal. If the task sits in a queue, the end-to-end figure also includes wait time; add a task-start milestone if you want pure processing duration.

## 13. Essential Test Scenarios

Test with latches/barriers to control timing rather than using `sleep()` and hoping on random thread scheduling:

1. **Return before task starts:** the call exits and the invocation scope is already closed; the task only opens its resources after being permitted to run.
2. **Successful completion:** observer sees exactly one success; task resource has been closed; no blocking in advice.
3. **Synchronous error on submit:** invocation scope closes; error propagates; no callback created for a non-existent stage.
4. **Asynchronous error:** completion is recorded as failure, exception remains observable by the caller, task resource closes via `finally`.
5. **Cancellation and timeout:** verify handle state, actual task stopping, and resource-closed milestones separately; do not infer one milestone from another.
6. **Thread pool thread reuse:** previous task's context does not leak to the next task; scope attach/detach runs on the right thread.
7. **Nested/recursive pointcuts:** no unintended duplicate measurements, no multiple `proceed()` calls, no instrumentation loops.
8. **Observer failure:** metric/logging logic does not corrupt business results per the chosen policy.

One especially valuable assertion: at the moment the method has returned while the task is still held by a latch, **the number of open invocation scopes must be 0**, whereas the task resource may not yet be open. After the real task finishes, **the number of open task resources must also be 0**.

## 14. Practical Design Checklist

- Identify invocation, task, completion, and context boundaries rather than lumping them together.
- Bind open/close to the true owner; use `finally` or try-with-resources where the resource is actually used.
- Pass across the async boundary only small, valid data with an independent lifecycle.
- Observe completion through the mechanism provided by the API type itself; never block inside advice.
- Preserve error propagation behavior, cancellation, and return value semantics.
- Distinguish handle timeout from the task having stopped and resources having closed.
- Test success, error, timeout, cancel, rejected submission, callback error, and thread reuse paths.

**Enduring principle:** a method returning only tells you that *the call* ended. Long-lived work must own its own resources and release them at the right time; an Aspect can observe the completion milestone without forcing short-lived resources to live along with it.