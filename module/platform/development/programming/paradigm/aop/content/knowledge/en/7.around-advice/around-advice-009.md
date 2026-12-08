# Distinguishing Wrapping a Synchronous Call from an Entire Asynchronous Task

## 1. Core problem: "method returned" does not mean "work completed"

In **Aspect-Oriented Programming (AOP)**, **around advice** can wrap a **join point** selected by a **pointcut**. For an ordinary synchronous call, the interval from call start to receiving a value/exception roughly aligns with the work the caller cares about. Yet with asynchronous APIs, a method may merely **initiate or schedule work and immediately return** a handle such as `CompletionStage`, `CompletableFuture`, a promise, or an object representing an execution process.

Conceptual example:

```text
caller
  |
  v
around advice: start timing
  |
  v
target.fetchAsync() ----> enqueue task
  |
  v
returns CompletionStage immediately
  |
  v
around advice: stop timing, return stage to caller
                                      ... task still running ...
                                      -> completes with success or failure
```

If advice only times around **the `fetchAsync()` call**, the measurement is *invocation/dispatch latency*, **not necessarily** the actual time to fetch data. Future completion may happen milliseconds or seconds later, on another thread, or never complete if the task hangs or lacks timeout handling.

This lesson helps you:

1. Distinguish **synchronous calls**, **methods returning async handles**, **processing start time**, **completion time**, and **when callers observe results**.
2. Read the exact semantics of `before`, `after-returning`, `after-throwing`, `after/finally`, and `around/proceed` when a method returns `CompletionStage`.
3. Identify three distinct error paths: **synchronous throw before return**, **future completing exceptionally**, and **errors in observational callbacks/advice**.
4. Design measurements for **call time**, **queue time**, **execution time**, or **end-to-end latency** at the right boundaries.
5. Attach callbacks to observe final outcomes, understanding the difference between **returning the original stage** and **returning a dependent stage**, along with risks of altering semantics.
6. Analyze cancellation, timeouts, retries, context propagation, threading, and resource lifecycles.
7. Test with a complete Java 17 example having deterministic stdout across success, failure, synchronous errors, and proxy-bypass paths.

Scope here is **general AOP**, without assuming any library can automatically stretch a method-execution join point across an entire asynchronous task lifecycle.

## 2. Two boundaries to name explicitly

### 2.1. Method invocation boundary

This is the interval during which a method **is invoked and finishes its call**, i.e., returns normally or throws an exception outward. If a synchronous method performs work directly on the call stack, this boundary can suffice to evaluate outcome.

```java
String loadSync(String id) throws java.io.IOException {
    return queryRemote(id); // illustrative example, queryRemote undefined
}
```

If `queryRemote` runs synchronously and returns data, `loadSync` returns only once its call finishes. Around advice wrapping *execution of `loadSync`* (if supported and configured by the tool) can measure this call's duration, including synchronous work inside.

If the target throws `IOException` out of the method, after-throwing on that execution can see the error. If the target catches the error and returns a fallback, execution finishes normally and after-throwing for that execution does not automatically see the internally handled error.

### 2.2. Asynchronous task lifecycle boundary (task/completion boundary)

Consider:

```java
CompletionStage<String> loadAsync(String id) {
    return requestRemoteLater(id); // pseudocode, requestRemoteLater undefined
}
```

The method **can return normally** with a stage even when the work has not finished yet. The call's outcome is **returning a handle**, whereas the task's outcome is expressed by the **stage** at a later point.

```text
T0: caller calls loadAsync(id)
T1: method schedules/submits work
T2: method returns stage        <-- invocation finishes
T3: worker begins work
T4: stage completes             <-- task outcome becomes observable
T5: caller reads/forwards result or error
```

Marks T0–T5 represent **one illustrative scenario**, not a mandatory order for all APIs: the stage might complete even before T2; the task might start before method return; callbacks might execute before or after the caller depending on circumstances.

**Principle:** Never treat ordering in an idealized diagram as a scheduling guarantee. Identify which event the AOP tool actually selects and which event the asynchronous abstraction publishes.

### 2.3. At least three latencies must be distinguished

| Metric | Start mark | End mark | Meaning |
| --- | --- | --- | --- |
| **Invocation latency** | Right before method call. | Method return/throw. | Validation, request prep, scheduling, result-wrapping overhead. |
| **End-to-end task latency** | Task acceptance/request mark per contract. | Task completes success/failure/cancelled. | Total cost including queuing, processing, I/O, retries if inside the same task. |
| **Execution time** | Worker actually starts processing. | Worker actually finishes processing. | Does not necessarily include queue/dispatch wait time. |

Hooking only method return cannot accurately measure *execution time* or *end-to-end latency*. Having only a completion timestamp without knowing when the worker actually started cannot derive queue delay on its own.

## 3. What does around advice wrap?

Around advice typically follows the conceptual structure:

```text
around selectedJoinPoint:
    before()
    try:
        result = proceed()
        afterReturn(result)
        return result
    catch error:
        afterThrow(error)
        throw same error
    finally:
        cleanup()
```

This is **pseudocode**, not universal syntax. `proceed` continues into the inner advice/target chain per tool mechanics—not a promise that everything spawned for the future has already finished.

If the target returns an incomplete `CompletionStage`, `proceed()` can finish normally by returning that stage object itself. Then:

- The **after-returning** branch on *method invocation* runs.
- The **after-throwing** branch on *method invocation* **does not** run merely because the stage later completes exceptionally.
- `finally` of around advice on *method invocation* runs when the call returns the stage or throws synchronously.
- Callbacks on **stage completion** can run later if explicitly registered.
- If an AOP tool has a dedicated join point model for task completion, semantics may differ; check the specific API and contract.

### 3.1. Scenario table

| Scenario | Method invocation | Task outcome | What method-only advice observes |
| --- | --- | --- | --- |
| Sync returns `"OK"` | Returns `"OK"`. | No separate stage. | Normal return; can treat sync work as done. |
| Sync throws `IOException` | Throws. | No separate stage. | Synchronous throw. |
| Async returns incomplete stage | Returns stage. | Unknown yet. | Normal return with handle. |
| Async returns already-succeeded stage | Returns stage. | Already succeeded. | Still a stage return; can inspect state if abstraction allows. |
| Async returns already-failed stage | Returns stage. | Already failed. | Still a normal method return; does not become after-throwing automatically. |
| Async returns stage then fails later | Returns stage. | Failure after return. | Only knows method returned a stage unless completion hook is attached. |
| Async throws before creating stage | Throws directly. | No valid stage. | Invocation's after-throwing can record that error. |
| Async stage is cancelled | Returns stage. | Cancellation/terminal state per abstraction. | Does not automatically know cancellation if watching only return. |

When saying "an asynchronous method failed," specify whether you mean a **synchronous throw** or an **exceptional completion** of the stage.

### 3.2. A "normal" return can be a handle to failure

`CompletableFuture.failedFuture(new IOException("offline"))` creates an exceptionally completed future, yet the method **returning** this future can still finish **normally**. The exceptional state belongs to **the returned value**, not an exception escaping the call.

This matters deeply for metrics: "method return success" and "operation success" are not always the same definition.

## 4. `proceed` and control authority in asynchronous cases

Around advice can decide whether to call the continuation, yet that authority must be understood accurately when the result is a handle.

### 4.1. Not calling `proceed`

For instance, rate limiting can immediately return a **failed stage** instead of throwing a synchronous exception:

```text
if rateLimited:
    return failedStage(RateLimitError)
return proceed()
```

On the branch returning a failed stage, **the target may not run**, yet *the advice's method invocation* still returns a handle normally. Outer advice layers may report after-returning if checking only handle return.

Choosing `throw RateLimitError` versus `return failedStage(...)` exposes completely different semantics to the caller: immediate throw at call time versus receiving a stage reporting failure upon completion. An API with a published async contract should not switch randomly between the two without clear requirements.

### 4.2. Calling `proceed` once

`proceed` may return a `CompletionStage`. Advice can register a callback to observe completion and **return the original stage** to the caller.

However, attaching a callback neither proves the task has not yet run nor guarantees the callback runs on the current thread. `whenComplete` may trigger immediately if the stage already completed; otherwise it triggers upon completion per the implementation's execution policy.

### 4.3. Calling `proceed` multiple times

Retrying an async API by **calling `proceed` again** may spawn **multiple separate tasks**. This cannot be treated as retrying the same stage.

Conversely, retrying merely by calling `join()` again on **the same already-failed future** usually just re-reads the same failure state, **creating no new attempt**. Therefore distinguish:

- **Creating a new task:** re-invoking task creation or an explicit retry-contracted function.
- **Observing an existing stage:** registering callbacks or reading completion; does not restart work.
- **Composing a fallback chain:** when a stage fails, triggering another task if retry semantics and API permit.

Retry inside around advice must account for idempotency, uncertain commit states on network failure, backoff, overall timeouts, and preventing duplicate side effects.

## 5. Observing the whole task: completion hooks

In Java, `CompletionStage<T>` allows attaching behavior upon completion, such as `whenComplete`, `handle`, `thenApply`, `exceptionally`. Yet they are not synonymous:

| API / operation group | Typical meaning | Risks to watch |
| --- | --- | --- |
| `whenComplete` | Runs action observing value or error, returns **dependent stage**. | Callback can throw; dependent stage can alter outcome. |
| `handle` | Computes new value from success or failure. | Can turn failure into success or vice versa. |
| `exceptionally` | Can recover from exceptional completion. | Can mask original error if returning fallback. |
| `thenApply` | Transforms value on success. | Can introduce new errors; does not run on normal failure. |
| `whenCompleteAsync` or async variants | Schedules callback on executor/default pool. | Thread, scheduling, context, latency, and callback errors must be controlled. |
| `toCompletableFuture().join()` | Waits/reads result at caller if unfinished. | Can block; failures may surface wrapped in `CompletionException`. |

Every operation on `CompletionStage` returns a **new stage**, unless documented otherwise. Thus two distinct designs arise.

### 5.1. Returning the original stage: observing without altering the caller's handle

Illustrative Java-style pseudocode (variable names represent existing context):

```java
CompletionStage<Result> original = invokeAsync();
original.whenComplete((value, failure) -> {
    if (failure == null) {
        recordSuccess();
    } else {
        recordFailure(failure);
    }
});
return original;
```

Here **the caller receives `original`**, not the stage returned by `whenComplete`. Hence a callback exception can cause the **dependent stage to fail** without necessarily changing `original`'s state; ignoring the dependent stage can lose callback error signals. Design where instrumentation errors are reported, or observe the dependent stage when policy requires.

This snippet is not a standalone program; `Result`, `invokeAsync`, and `record...` are illustrative names.

### 5.2. Returning the dependent stage: can alter caller semantics

```java
CompletionStage<Result> original = invokeAsync();
return original.whenComplete((value, failure) -> record(value, failure));
```

Here the caller receives the **dependent** stage. Under `CompletionStage.whenComplete`'s contract, results pass through if the action does not error; however, a callback error can make the dependent stage exceptional, and priority rules when both source and callback fail are part of the API contract. That means **changing a single `return` line** can turn supposedly "observational-only" advice into something affecting what callers receive.

You cannot promise "attaching a callback never alters the contract" without controlling **which stage is returned** and callback errors.

### 5.3. Callbacks can run at unexpected times

With `CompletableFuture`, a non-`Async` callback may be executed by whichever thread completes the future or interacts with completion. If the stage already completed, registering a callback may execute the action immediately. Never rely on a **fixed thread** or relative log order elsewhere unless using a scheduler/executor with an explicit contract.

Callbacks must not block for long, hold locks that risk deadlock, or assume thread context is already present. For heavy telemetry I/O, use a separate pipeline with backpressure control or a dedicated executor.

## 6. Complete Java 17 example: handle return vs completion

The program below uses a **JDK dynamic proxy** to illustrate around advice at an interface method boundary. `JobApi.schedule` returns `CompletionStage<String>`; the target retains an incomplete `CompletableFuture`, and the test driver controls when it completes.

Controlling completion on a single thread keeps **stdout deterministically ordered** without depending on sleep, network, or schedulers. This example is **not a general AOP engine**, and storing a single current future serves only sequential demonstration—**unsafe for multiple concurrent jobs**.

Create file `AsyncBoundaryDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;

public class AsyncBoundaryDemo {
    interface JobApi {
        CompletionStage<String> schedule(String id);
    }

    static final class JobService implements JobApi {
        private CompletableFuture<String> current;

        @Override
        public CompletionStage<String> schedule(String id) {
            System.out.println("TARGET schedule " + id);
            if ("BAD".equals(id)) {
                throw new IllegalArgumentException("invalid-id");
            }
            current = new CompletableFuture<>();
            return current;
        }

        void succeed(String value) {
            current.complete(value);
        }

        void fail(String message) {
            current.completeExceptionally(
                    new IllegalStateException(message));
        }
    }

    static JobApi observed(JobApi target) {
        return (JobApi) Proxy.newProxyInstance(
                JobApi.class.getClassLoader(),
                new Class<?>[] { JobApi.class },
                (proxy, method, arguments) -> {
                    System.out.println("AROUND enter " + method.getName());
                    try {
                        Object result = method.invoke(target, arguments);
                        System.out.println("AROUND return-handle "
                                + method.getName());

                        if (result instanceof CompletionStage<?> stage) {
                            stage.whenComplete((value, error) -> {
                                if (error == null) {
                                    System.out.println("ASYNC success " + value);
                                } else {
                                    System.out.println("ASYNC failure "
                                            + error.getClass().getSimpleName()
                                            + ": " + error.getMessage());
                                }
                            });
                        }
                        return result;
                    } catch (InvocationTargetException wrapped) {
                        Throwable cause = wrapped.getCause();
                        System.out.println("AROUND sync-throw "
                                + cause.getClass().getSimpleName());
                        throw cause;
                    } finally {
                        System.out.println("AROUND exit-call "
                                + method.getName());
                    }
                }
        );
    }

    public static void main(String[] args) {
        JobService target = new JobService();
        JobApi proxy = observed(target);

        CompletionStage<String> a = proxy.schedule("A");
        System.out.println("CALLER received A");
        target.succeed("done-A");
        System.out.println("CALLER joined A="
                + a.toCompletableFuture().join());

        CompletionStage<String> b = proxy.schedule("B");
        System.out.println("CALLER received B");
        target.fail("network-down");
        try {
            b.toCompletableFuture().join();
        } catch (CompletionException ex) {
            System.out.println("CALLER caught "
                    + ex.getClass().getSimpleName() + ": "
                    + ex.getCause().getClass().getSimpleName());
        }

        try {
            proxy.schedule("BAD");
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER caught sync " + ex.getMessage());
        }

        CompletionStage<String> direct = target.schedule("DIRECT");
        System.out.println("CALLER direct received");
        target.succeed("done-direct");
        System.out.println("CALLER direct joined "
                + direct.toCompletableFuture().join());
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac AsyncBoundaryDemo.java
java AsyncBoundaryDemo
```

**Expected stdout:**

```text
AROUND enter schedule
TARGET schedule A
AROUND return-handle schedule
AROUND exit-call schedule
CALLER received A
ASYNC success done-A
CALLER joined A=done-A
AROUND enter schedule
TARGET schedule B
AROUND return-handle schedule
AROUND exit-call schedule
CALLER received B
ASYNC failure IllegalStateException: network-down
CALLER caught CompletionException: IllegalStateException
AROUND enter schedule
TARGET schedule BAD
AROUND sync-throw IllegalArgumentException
AROUND exit-call schedule
CALLER caught sync invalid-id
TARGET schedule DIRECT
CALLER direct received
CALLER direct joined done-direct
```

### 6.1. Success path A: method returns before completion

1. `proxy.schedule("A")` enters the proxy: prints `AROUND enter schedule`.
2. Target prints `TARGET schedule A`, creates a pending `CompletableFuture`, and **returns the handle**.
3. Handler prints `AROUND return-handle schedule`, registers `whenComplete` on the original stage, then prints `AROUND exit-call schedule` in `finally`.
4. Caller prints `CALLER received A`: at this moment **return-handle has occurred, yet ASYNC success has not**.
5. `target.succeed("done-A")` completes the future. Because the demo is sequential with a non-async callback, `ASYNC success done-A` appears at completion before `CALLER joined A=...`.
6. `join()` reads the completed result and prints `done-A`.

What is illustrated are **two separate events**. Never use this demo's log order to infer that callbacks in multithreaded executor apps always run on the same thread or always precede logs on other threads.

### 6.2. Path B: method returns normally, task fails

`proxy.schedule("B")` also prints `AROUND return-handle schedule`, meaning **the method invocation succeeded in returning a handle**. Afterward `target.fail("network-down")` completes the future exceptionally with `IllegalStateException`. The callback prints `ASYNC failure IllegalStateException: network-down`.

Caller calls `join()` on the exceptional future and catches `CompletionException`; `getCause()` here is `IllegalStateException`. `AROUND sync-throw` **does not appear** for B because the target **did not throw before returning the stage**.

### 6.3. Path BAD: synchronous error right inside the call

Target prints `TARGET schedule BAD` and throws `IllegalArgumentException` before returning any future. `Method.invoke` wraps the cause in `InvocationTargetException`; the handler unwraps it and prints `AROUND sync-throw IllegalArgumentException` before rethrowing.

On this branch:

- No `AROUND return-handle`.
- No `whenComplete` registered because no stage was received.
- `AROUND exit-call` still runs in `finally`.
- Caller catches the exception **right at the `schedule` call**, not at `join`.

### 6.4. Path DIRECT: bypassing the proxy

`target.schedule("DIRECT")` calls the target directly, so no `AROUND` or `ASYNC` lines appear from the handler. Target still creates the future and the future still completes; only **the proxy's observation mechanism** was bypassed. That is a limitation of the proxy technique in this demo, not a claim that all AOP mechanisms share the same limit.

### 6.5. Which stage does the handler return?

The handler calls `stage.whenComplete(...)` to attach observation while **ignoring the dependent stage returned by registration**, then executes `return result`: the caller receives the target's original stage. This separates attaching an observation hook from replacing the handle. In production, still handle callback errors, lifecycles, resources, masking, and best-effort telemetry so errors in ignored dependent stages are not lost.

### 6.6. Explicit limitations of the example

- `JobService.current` supports only **one pending job at a time** in this sequential demo; not a concurrent production design.
- No executor, network I/O, or timer: completion events are driven directly by `main` for deterministic stdout.
- `whenComplete` is Java's completion mechanism, while the proxy handler is the around advice boundary; the two are **not the same join point**.
- No pointcut DSL, bytecode weaving, or other join point kinds.
- Errors inside the logging callback are not fully handled; the example focuses on return-handle versus completion semantics.
- `System.out.println` only serves to observe order, not safe, non-blocking, controlled production logging.

## 7. When the goal is measuring latency, place start and end marks in the right places

A safe technique for *end-to-end latency* of a stage: **capture `System.nanoTime()` right before invocation** and **compute the delta upon completion**. In Java, `System.nanoTime()` suits relative intervals; do not use `System.currentTimeMillis()` assuming wall clocks cannot jump.

Pseudocode:

```text
started = monotonicClock()
try:
    stage = proceed()
catch synchronousError:
    recordSyncFailure(synchronousError, monotonicClock() - started)
    rethrow

registerCompletionObserver(stage, (value, error) -> {
    duration = monotonicClock() - started
    if error == null:
        recordTaskSuccess(duration)
    else:
        recordTaskFailure(duration, error)
})
return originalStage
```

Note that **a single invocation** should emit only one terminal outcome in your chosen metric model. Never record `operation_success` at *method return* and `operation_failure` in the failure callback and then merge them into one final metric; they measure **two different outcome definitions**.

### 7.1. Synchronous throw vs async failure: same metric or different?

An async method can:
- **Throw synchronously:** never returned a handle.
- **Return a failed stage:** returned a handle, already exceptional.
- **Return a pending stage then fail:** failed later at completion.

If the metric is **logical task outcome**, all three can be classified as "operation failed," emitted **exactly once** per logical invocation. If the metric is **invocation outcome**, synchronous throws are failures while returning a stage is a normal return regardless of later stage failure. These are two distinct metrics and must never share a name.

### 7.2. Measuring queue wait time

To separate **queue wait** from **execution time**, you need a timestamp when the worker starts. Advice wrapping only task submission cannot automatically know when a scheduler actually begins running it. Instrumentation inside the queue/executor/worker or cross-system context/tracing may be required.

### 7.3. Timeout does not always mean the task stopped

A future may complete exceptionally due to timeout while underlying work continues running, depending on cancellation/deadline mechanics and executors. Thus "time to timeout signal" differs from "when the worker releases resources." Never treat handle timeout as proof a remote operation cancelled or did not commit.

## 8. Exceptions, cancellation, and async results

### 8.1. `CompletionException` and `ExecutionException`

With `CompletableFuture`, `join()` can throw `CompletionException` upon exceptional completion; `get()` per the `Future` contract can throw `ExecutionException` for computation errors alongside `InterruptedException` and related exceptions. A `whenComplete` callback may receive a `Throwable` representing either the stored error or a wrapper; never assume every path delivers the exact same `Throwable` class.

Do not blindly call `getCause()` and throw the unwrapped cause to every caller. Error wrapping is part of the concrete contract; for error classification, inspect deeper causes to **record metrics**, while leaving stage state intact if the goal is pure observation.

### 8.2. Cancellation is a terminal state worth classifying separately

`CompletableFuture.cancel(...)` marks the future cancelled per Java semantics. In some stages, cancellation manifests as exceptional completion where callbacks see `CancellationException`. Yet **cancelling a handle does not guarantee the worker stopped**, especially for work already dispatched to external systems.

Classifying cancellation as an operational failure can trigger false alarms on dashboards; omitting cancellation can leave resource tracking blind. Define outcomes such as `success`, `failed`, `cancelled`, `timed_out` per actual abstraction rather than checking `error != null` and treating all errors identically.

### 8.3. Errors caused by observation callbacks

`whenComplete` produces a dependent stage. If the callback throws and you **discard the dependent stage**, the callback error may not surface where expected. If you **return the dependent stage** to the caller, callback failure can affect the caller's outcome.

A best-effort instrumentation strategy tries not to let telemetry break business logic, while still routing errors to a controlled channel and avoiding throws under resource exhaustion. A mandatory auditing strategy has a different contract. Never apply one catch-all blindly to every policy.

## 9. Context propagation and thread-local limits

A synchronous around advice may open a trace scope on one thread:

```text
around:
    context.open(traceId)
    try:
        return proceed()
    finally:
        context.close()
```

With async APIs, `finally` above usually runs when **the method returns the handle**, not when the job finishes. Closing context too early strips correlation IDs from callbacks/workers; leaving `ThreadLocal` open until task completion on the caller thread **leaks context** and pollutes subsequent requests reusing that thread.

Questions to settle:

- Is context stored per **thread**, **logical task**, **request context**, or stage-attached object?
- Is a context snapshot propagated to executors/workers?
- Do completion callbacks restore and clean up context in exact scope?
- If a task spawns child tasks, how does parent-child relationship info propagate?
- If a stage completes on an externally managed thread, is mutating `ThreadLocal` there safe?
- Can cancellation or failure before callback registration leak resources?

No language automatically propagates `ThreadLocal` cleanly across every executor, promise, coroutine, or event loop. AOP thinking identifies hook boundaries, while **async context propagation** must be designed explicitly.

## 10. Resource lifecycles and cleanup: where `finally` easily misleads

### 10.1. Cleanup for the synchronous call itself

If around advice allocates resources needed only for the *invocation* (e.g., temporary counters or request-creation scope), cleaning up in `finally` after `proceed` can make sense.

### 10.2. Cleanup for the entire task

If a resource must live until the job completes (e.g., a span covering a network call), closing it inside `finally` of a future-returning method is **too early**. Manage resources via terminal callbacks, lifecycle objects, or dedicated async abstractions.

Conversely, never open a resource at invocation and close it solely on future completion if a stage might **never complete**. You need timeouts/deadlines, cancellation, monitoring of pending tasks, and handling for callback registration failures. For sensitive resources, choose APIs providing explicit scopes instead of ad-hoc combinations of `ThreadLocal` and callbacks.

### 10.3. Cleanup can throw exceptions

In Java, cleanup errors can mask original errors if mishandled. With async callbacks, cleanup errors can impact dependent stages or be dropped depending on design. Preserve work errors when the policy is observation, and manage suppressed errors or dedicated alerts if cleanup fails.

## 11. Multiple advice ordering and the meaning of "success"

A chain might look like:

```text
Metrics(Trace(Retry(TaskScheduler)))
```

Depending on each advice's position:

- **Metrics outside Retry:** can measure one logical operation across multiple attempts, if the continuation/abstraction spans the entire retry lifecycle.
- **Metrics inside Retry:** can record each attempt.
- **Metrics wrapping only submit method:** may measure only **scheduling time** per attempt, not task completion.
- **Trace closed on stage return:** may miss downstream worker events.
- **Trace closed inside completion callback:** can cover more of the task lifecycle, provided context and error handling are structured properly.

Never infer from an aspect's name that it measures end-to-end. Draw **start points, end points, and which result objects are handed off**.

### 11.1. Skip and cache

Around advice can return `CompletableFuture.completedFuture(cached)` without calling the target. Invocation-wise, the caller receives a stage normally; task-wise, the stage is already successful. If a cache hit generates no remote work, "remote execution time" metrics must not count it as a remote call—whereas "request resolved" metrics may include cache hits.

### 11.2. Asynchronous retries

When needing to retry after **a stage fails later**, catching `Throwable` around `proceed()` normally misses that failure. Compose retry logic at completion or in a dedicated task abstraction, complete with stop conditions, overall timeout, backoff, idempotency, and separation of attempt versus logical outcomes.

## 12. Do not force every async style into one future pattern

Some APIs return **eager** promises/futures; some abstractions like streams/publishers are **lazy**, meaning work starts only when consumers *subscribe* or signal demand. In event-driven systems, a method registering a callback without returning a handle gives callers no way to await completion. With coroutines, suspend/resume and context propagation create distinct execution boundaries.

### 12.1. Eager future/promise

The method invokes an API and returns a handle to work already started or scheduled. Hooking future completion observes outcomes.

### 12.2. Lazy publisher/stream

The method builds a pipeline description and returns **before pipeline execution begins**. If callers subscribe multiple times, depending on publisher type, **multiple executions** may occur from the same descriptor object. Around advice wrapping the *publisher-creation* method does not automatically wrap individual data, error, completion, or cancellation events. Hook the subscription/stream lifecycle when measuring real processing time.

### 12.3. Events/callbacks without handles

A `registerListener(...)` method may return immediately while callbacks receive multiple events over time. There is no single "completion" when listeners live until unsubscription. Define subscription lifetimes, events, errors, and cleanup separately.

**Section takeaway:** Never apply one "fast-returning method + single callback" recipe to all async forms. Know the contract of the chosen abstraction.

## 13. Testing both boundaries accurately

### 13.1. Mandatory test cases

| Case | Invocation outcome | Task outcome | What to verify |
| --- | --- | --- | --- |
| Sync returns result | Returns value. | Done with same call. | After-returning and call timing accurate. |
| Sync throws | Throws. | No handle. | After-throwing right at call; cleanup. |
| Pending future | Returns handle. | Not terminal yet. | Do not report task success/failure just because method returned. |
| Future succeeds after return | Returns handle. | Succeeds later. | Completion hook runs cleanly, no double counting. |
| Future fails after return | Returns handle. | Exceptional completion. | Not misclassified as sync-throw. |
| Future already succeeded before return | Returns handle. | Already succeeded. | Callback still observes completion; processing order valid. |
| Future already failed before return | Returns handle. | Already failed. | Sync after-throwing not invoked if method did not throw. |
| Cancellation | Returns handle. | Cancelled/terminal. | Classified distinctly; never claim worker definitely stopped. |
| Timeout | Returns handle. | May signal timeout. | Clarifies whether background task stops. |
| Handler bypasses proxy | Returns from target. | Task per target. | Advice does not run on bypass path. |
| Instrumentation callback throws | Returns handle. | Original vs dependent stage outcomes differ. | Which stage does caller receive; is telemetry error reported? |
| Multi-attempt retry | One logical call, many attempts. | May finally succeed/fail. | Metrics and idempotency accurate. |
| Concurrency | Multiple concurrent jobs. | Completions out of submission order. | No mixed trace IDs, attempts, or resource scopes. |
| Never-completing stage | Returns handle. | Never terminal. | Deadlines/watchdogs and resource cleanup designed. |

### 13.2. Writing tests without `Thread.sleep`

Use an incomplete `CompletableFuture`, invoke through advice, and assert:

1. Immediately after method return: `invocation-return = 1`; `task-success = 0`; `task-failure = 0`.
2. Call `future.complete(value)`: `task-success = 1`; `task-failure = 0`.
3. Create another future and call `completeExceptionally(error)`: `task-failure` increments, `sync-throw` **does not increment**.
4. Make target throw before returning future: `sync-throw` increments; no task callback runs from that branch.
5. Call target directly bypassing proxy: no markers/metrics written by proxy advice.

For multithreaded tests, replace sleep with synchronization primitives such as `CountDownLatch`, barriers, or controlled stages so assertions run after expected events occur. Relying purely on millisecond waits makes tests flaky.

### 13.3. The two most important assertions

- **Invocation returned** does not automatically increment **task completed**.
- **Stage completed exceptionally** does not automatically increment **method threw synchronously**.

If dashboards or tests treat those pairs as equivalent, measurement is looking at the wrong boundary.

## 14. Common design mistakes

**"Around advice measuring until `proceed()` returns measures the entire job."** False when `proceed` returns an incomplete handle.

**"If the stage completed exceptionally, the method's after-throwing must have run."** False if the method returned the stage normally. Failure occurred at the completion event, not as a synchronous throw.

**"Attaching `whenComplete` and returning either the dependent stage or the original stage is the same."** False. Callbacks throwing errors can alter the dependent stage's state.

**"To measure end-to-end, just `Thread.sleep` long enough."** No. Use real completion signals and a monotonic clock; guesswork wait times do not define outcomes.

**"The `whenComplete` callback always runs on the thread that called advice."** No such guarantee; non-async callbacks may run on whichever thread completes the stage, or upon registration if already completed.

**"Future cancellation always stops network requests."** No. Depends on the API and whether cancellation propagates to actual work.

**"Closing trace inside the method's `finally` is always right."** Only true when trace scope truly matches the synchronous call; if traces must cover the task, closing on method return can be too early.

**"`ThreadLocal` alone automatically carries correlation across all async jobs."** False. Context propagation and cleanup are needed across every executor/callback boundary.

**"Calling `join()` again retries the task."** False. `join` merely awaits/reads an existing stage's state without starting a new attempt.

**"Calling `proceed` twice is a harmless retry."** No. It can spawn two tasks/side effects, requiring idempotency and verification that the engine allows it.

**"Every async API returns an eager `CompletableFuture`."** False. Publishers/streams/callbacks and coroutines have distinct lifecycles.

## 15. Practice exercises

### Exercise 1 — Classifying outcomes

A `submit()` method returns `CompletableFuture<String>` immediately, and the remote call fails 300 ms later. Around advice prints "success" after `proceed()` returns.

**Question:** Is the log wrong?

**Explanation:** If "success" is defined as **method returned handle**, the log is consistent yet easily misunderstood. If used as **task success**, the log is wrong. Rename the metric or attach a completion hook at the task boundary.

### Exercise 2 — Two ways of throwing errors

One branch of `submit()` throws `IllegalArgumentException` before creating a future; another returns `failedFuture(new IllegalArgumentException(...))`.

**Answer:** The first branch is a synchronous throw. The second is a normal method return carrying an exceptional stage. Advice observing only method execution sees two different outcomes.

### Exercise 3 — Callback failure

Advice uses `return stage.whenComplete(logger)` and `logger` occasionally throws an exception. Is this still transparent instrumentation?

**Answer:** Not guaranteed. The caller receives the dependent stage, and callback failures can alter the observed outcome. Define an explicit handling policy, inspect `whenComplete`'s contract, and choose whether to return the original or dependent stage.

### Exercise 4 — Retry

A `CompletionStage` is already exceptional. You call `join()` three times.

**Answer:** It does not create three tasks; those are three reads of the same stage. To retry, create or compose new attempts with proper conditions and idempotency.

### Exercise 5 — Span and context

Around advice opens a span, calls an async method, and closes the span in `finally`. Work keeps running for one second after return.

**Answer:** The span covers only invocation. If the span must cover the task, manage its scope until completion without leaking `ThreadLocal` on caller threads, preventing resource leaks and handling timeouts/cancellations.

### Exercise 6 — Timing tests

A test uses `Thread.sleep(100)` and asserts a future finished. Why is this unreliable?

**Answer:** Schedulers, CI load, I/O, GC, and environment can delay tasks or finish them in different orders. Use controlled futures/latches/barriers and assert after completion signals.

### Exercise 7 — Bypass

Target returns a stage and is called directly instead of via proxy. Does the callback registered by proxy advice run?

**Answer:** No, because the proxy handler never received the invocation. The stage itself can still complete; other AOP tools with weaving may provide different coverage.

## 16. Pre-deployment checklist

1. **Join point:** Which point kind does around advice select, and which call paths does the AOP mechanism actually see?
2. **Abstraction:** Synchronous result, eager future, lazy publisher, or callback/subscription with its own lifecycle?
3. **Outcome:** Is "success" defined as return-handle, task completion, commit, or consumer data receipt?
4. **Timing:** Do start/end marks measure invocation, queue wait, execution, or end-to-end?
5. **Errors:** Are sync throws, exceptional completions, cancellations, timeouts, and callback failures distinguished?
6. **Result identity:** Does the caller receive the original stage or dependent stage? Are results/exceptions altered?
7. **Context:** Are trace IDs, security contexts, and `ThreadLocal` propagated/cleaned properly across executors/callbacks?
8. **Resources:** Must scopes live until method return or task terminal state? What if a task never completes?
9. **Retry/cache:** Can continuations be skipped or repeated, and is business logic idempotent?
10. **Concurrency:** Can multiple jobs coexist; does aspect state race or mix tasks?
11. **Observability:** Do metrics avoid double-counting attempts and logical operations, while restricting sensitive data?
12. **Validation:** Are there tests for pending, immediate completion, delayed success/failure, sync throw, cancel, bypass, and callback errors?

## Conclusion

**Wrapping a synchronous call** only gives around advice visibility from call start until the method **returns or throws**. When a method returns an asynchronous handle, that window can end **before work truly finishes**. Covering the entire task requires relying on **the completion/error/cancellation semantics of the async abstraction**, deliberately managing context, resources, and returned stages. The name "around" does not automatically stretch a method join point into the future. Measuring at the right boundary, preserving result/exception contracts, and testing return-handle timing separately from task-completion timing form the foundation for controlled AOP usage.
