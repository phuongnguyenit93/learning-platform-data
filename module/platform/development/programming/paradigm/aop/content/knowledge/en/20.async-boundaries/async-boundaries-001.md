# Proxy Return Time vs. Work Completion Time in AOP

## 1. The Problem: The Method Ends Before the Task Does

In Aspect-Oriented Programming (AOP), aspects are commonly used to log, measure latency, track errors, or create traces around method calls. If a synchronous method returns a value after finishing its processing, "the call has returned" is usually close to "the work promised by the method has completed." However, with **asynchronous methods**, these two events can be far apart.

Consider the signature:

~~~java
CompletionStage<Report> generateReportAsync();
~~~

The method may only create/schedule a task and immediately return a `CompletionStage<Report>`. The report is still being generated on an executor or another system. When an aspect sees the call return normally, it only knows that **a proxy object representing the future result has been returned**; it cannot yet declare that the report has completed successfully.

The key point to grasp is: **method return** ends the current Java call path; **work completion** is signaled by the proxy object's contract or by the system executing the work. An aspect that only wraps the method call does not automatically wrap the entire lifecycle of the task launched after return.

The goal of this lesson is to pinpoint both boundaries accurately, choose where to record logs/metrics with the right meaning, handle both synchronous and asynchronous errors, and preserve the non-blocking nature of the API.

## 2. Timeline and Event Milestones

~~~text
Caller                  Aspect/advice                 Target / worker
  | --- calls method ------> |                                |
  |                          | ---> calls target -----------> |
  |                          |        schedules work          |
  |                          | <--- returns Future/Stage ---- |
  | <--- receives handle --- |                                |
  | continues other work     |                  work continues
  |                          |                  success / error / cancel
  |                          | <--- completion signal ------- |
  |                          |       observer runs            |
~~~

We can denote the milestones as:

| Milestone | What happens | What the aspect can conclude |
| --- | --- | --- |
| **T0** | Advice begins wrapping the call | The call is starting |
| **T1** | Target method returns the proxy object | The target method has returned normally |
| **T2** | Advice returns the handle to the caller | The caller has received the final return value of the call |
| **T3** | Task/handle emits a terminal state | The work **according to the handle contract** has ended in success, failure, or cancellation |
| **T4** | Completion observer is executed | Completion recording logic has run; may lag behind T3 |

For a typical asynchronous task, T2 occurs before T3. However, **there is no absolute ordering**: a stage might already be completed before being returned, or the task might complete just as the advice is executing. If a callback is registered when the stage is already completed, the callback may execute immediately on the registering thread. Therefore, you should not rely on the assumption that "the return log must always appear before the completion log."

The interval T0→T2 measures the cost of the call up to returning the handle. The interval T0→T3 represents the time until the work's completion signal. The interval T3→T4 reflects the callback observation delay (if any). Naming these three intervals accurately is essential so that metrics are not misleading.

## 3. "Proxy Result" vs. "Actual Result"

With a synchronous `T read()`, the caller receives `T` when the method returns normally. With `CompletionStage<T> readAsync()`, the caller receives a *handle* to observe or obtain the result later; `T` may not exist yet.

| API Contract | Meaning of method return | Milestone confirming work is done |
| --- | --- | --- |
| Synchronous `T method()` | Returns actual result or throws exception | Usually result is already available at return, within the contract scope |
| `Future<T> method()` | Returns a handle that may not be completed yet | Future is done and outcome is determined |
| `CompletionStage<T> method()` | Returns a stage | Stage completes normally or exceptionally |
| `void method(Callback cb)` | Registration/initiation call has finished | Callback reports status, if the contract specifies one |
| `Flow.Publisher<T> stream()` | Returns an object describing the stream | Follows subscription lifecycle, onComplete/onError/cancel |

A proxy object does not necessarily represent actively running work: a cold publisher may not start doing work until there is a subscriber; a future may already be completed before being returned.

It is necessary to distinguish **done** from **success**. `Future.isDone()` can be `true` when the task completes normally, is cancelled, or terminates with an exception. For `CompletableFuture`, `complete(value)` signals normal completion, `completeExceptionally(error)` signals abnormal termination; `cancel(...)` attaches a cancelled state, considered a special form of completion. Logging "success" based solely on `isDone()` is wrong.

You must also ask clearly: "what work is being represented?" If a stage completes when a job **is placed into a queue**, that signal only confirms the enqueue operation. It does not prove that a worker has finished processing the job. An aspect must not infer the state of a downstream step from the completion of a handle that only represents the preceding step.

## 4. How Far Does AOP Advice See?

Common AOP advice types have specific meanings at the call boundary:

- **Before**: runs before the target call; the future result is not yet known.
- **After returning**: runs when the target method returns normally. If it returns `CompletionStage<T>`, what the advice sees is the stage; `T` is not necessarily produced yet.
- **After throwing**: receives exceptions escaping directly from the target call. Errors surfacing through the stage **after return** are not thrown through the already-finished call stack, so they do not automatically flow through this branch.
- **After/finally**: runs when the call ends whether by return or throw; does not implicitly wait for background tasks to finish.
- **Around**: wraps the target call; can measure invocation time, observe the returned object, and register a completion listener before returning the handle to the caller.

Logging `method.returned` in after returning is reasonable; logging `operation.succeeded` at the same point is only reasonable if the contract truly guarantees that return means the task has succeeded. For methods returning an asynchronous handle, this is usually false.

### Distinguishing an immediately thrown exception from a failed stage

~~~java
CompletionStage<String> start(boolean valid) {
    if (!valid) {
        throw new IllegalArgumentException("Invalid argument");
    }
    return CompletableFuture.failedFuture(
            new IllegalStateException("Worker failed"));
}
~~~

This is an **illustrative snippet inside a method**, not a standalone Java file; class declarations and imports are required. Calling `start(false)` causes the method call itself to throw `IllegalArgumentException`. Calling `start(true)` **returns normally** with a stage that is already in a failed state. Both cases involve errors, but the errors travel through two different channels: synchronous exception and exceptional completion. An aspect that wants complete failure statistics must cover both channels.

A task may fail very early, right at return time, or many seconds later. When the error occurs does not change the fact that a stage reports failure via its completion state.

## 5. Complete Java 17 Example with Deterministic Output

The following example simulates the observation functionality of around advice using a Java function wrapping the call. The purpose is to understand AOP boundaries without requiring external proxy or weaving machinery. `CompletableFuture` is explicitly completed in `main` so that the output always has a deterministic order.

Save as **`AsyncAspectBoundaryDemo.java`**:

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.function.Supplier;

public class AsyncAspectBoundaryDemo {
    static <T> CompletionStage<T> around(
            String operation,
            Supplier<? extends CompletionStage<T>> targetCall) {

        System.out.println("[enter] " + operation);
        CompletionStage<T> stage;

        try {
            stage = Objects.requireNonNull(targetCall.get(), "stage");
        } catch (RuntimeException | Error error) {
            System.out.println("[throw-now] " + error.getClass().getSimpleName());
            throw error;
        }

        System.out.println("[return-stage] " + operation);

        stage.whenComplete((value, error) -> {
            if (error == null) {
                System.out.println("[complete-ok] " + value);
            } else {
                System.out.println("[complete-error] "
                        + unwrap(error).getClass().getSimpleName());
            }
        });

        // Keep the original stage returned by the target.
        return stage;
    }

    static Throwable unwrap(Throwable error) {
        while (error instanceof CompletionException && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    public static void main(String[] args) {
        CompletableFuture<String> pending = new CompletableFuture<>();

        CompletionStage<String> stage = around("load", () -> {
            System.out.println("[method] return pending stage");
            return pending;
        });

        System.out.println("[caller] received, done="
                + stage.toCompletableFuture().isDone());

        pending.complete("DATA");
        System.out.println("[caller] result="
                + stage.toCompletableFuture().join());

        CompletableFuture<String> failed = new CompletableFuture<>();
        CompletionStage<String> errorStage = around("send", () -> failed);
        System.out.println("[caller] second stage received");

        failed.completeExceptionally(new IllegalStateException("boom"));

        try {
            errorStage.toCompletableFuture().join();
        } catch (CompletionException error) {
            System.out.println("[caller] caught="
                    + error.getCause().getClass().getSimpleName());
        }
    }
}
~~~

Compile/run with JDK 17+:

~~~bash
javac AsyncAspectBoundaryDemo.java
java AsyncAspectBoundaryDemo
~~~

Output:

~~~text
[enter] load
[method] return pending stage
[return-stage] load
[caller] received, done=false
[complete-ok] DATA
[caller] result=DATA
[enter] send
[return-stage] send
[caller] second stage received
[complete-error] IllegalStateException
[caller] caught=IllegalStateException
~~~

**Analysis:**

1. When `around("load", ...)` starts, the advice prints `[enter]`. The target returns `pending`, which is not yet completed, so the advice prints `[return-stage]` and the caller receives the stage with `isDone()==false`.
2. Only when `pending.complete("DATA")` runs does the future get its final result; the `whenComplete` listener reports `[complete-ok] DATA`.
3. With `send`, the normal return happens **before** `failed.completeExceptionally(...)`. The completion listener sees the error; when the caller calls `join()`, it receives a `CompletionException` whose cause is `IllegalStateException`.
4. `whenComplete` itself returns a new dependent stage, but the example does not return that dependent stage outward. The advice returns the **original stage**, reducing the risk of accidentally altering handle semantics merely for logging purposes.
5. In the example, completion is invoked by `main` after attaching the listener, so the callback is triggered directly in the completion path and the stated output is reliable. In a multithreaded program, the callback may run on the completing thread or at registration time if the stage is already done; this output ordering must not be taken as a general invariant.

A real-world logging callback should handle its own internal errors and avoid doing heavy work. If the callback throws an exception, the dependent stage returned by `whenComplete` may fail even though the original stage retains its initial outcome.

## 6. Two Kinds of Latency and How to Measure Them

If you write:

~~~java
long start = System.nanoTime();
CompletionStage<?> stage = targetCall.get();
long elapsed = System.nanoTime() - start;
~~~

then `elapsed` is only **the time for the target to return the stage**. It does not measure how long data processing takes. If the method returns after 2 ms while the worker finishes after 4 seconds, the `2 ms` metric must not be named "work completion time."

Define them consistently:

| Metric | Boundary | Meaning |
| --- | --- | --- |
| *Return/invocation latency* | T0→T2 (or T0→T1, state the choice clearly) | How long it takes to receive the handle |
| *Completion latency* | T0→T3 | How long until the work is confirmed finished by the handle |
| *Observation delay* | T3→T4 | How long after completion the callback runs |

You can observe the approximate latency up to callback invocation:

~~~java
long startedAt = System.nanoTime();
CompletionStage<Result> stage = targetCall.get();

stage.whenComplete((value, failure) -> {
    long observedLatencyNanos = System.nanoTime() - startedAt;
    recordLatency(observedLatencyNanos, failure);
});

return stage;
~~~

This is **illustrative code**: `Result`, `targetCall`, and `recordLatency` are components provided by the application. Measuring inside the callback gives us the time up to **T4**, which may include scheduler delay after T3. To measure T3 accurately, you must capture a timestamp right at the completion emitter or obtain a timestamp provided by the contract; `whenComplete` does not carry a T3 timestamp on its own.

`System.nanoTime()` is suitable for measuring elapsed intervals because it is a monotonic clock. `System.currentTimeMillis()` reflects wall-clock time, which can be adjusted. If the problem requires deeper analysis, further break down **queue wait**, **actual execution**, **retry/backoff**, and **downstream wait** times; those milestones must be instrumented where they actually happen.

If `targetCall.get()` throws an exception immediately, record that branch's outcome separately. Do not fabricate data claiming a stage was returned when in reality the call never produced a handle.

## 7. Observing Asynchronous Results with the Right Abstraction

### 7.1. `CompletionStage<T>`

`whenComplete((value, failure) -> ...)` is used to observe both normal and abnormal completion without blocking the call. However, you need to understand the differences:

| Operation | Meaning | Risk if used for logging |
| --- | --- | --- |
| `whenComplete` | Observes outcome and returns a dependent stage | A failing callback can affect the dependent stage |
| `handle` | Transforms outcome into a next value | May alter the result or error channel |
| `exceptionally` | Handles error and produces a recovery value | May turn a failure into a success |
| `thenApply` | Transforms result on success | Does not run on all exceptional completions |
| `whenCompleteAsync` | Schedules callback on an executor | Adds scheduling delay/context propagation |

If an aspect only performs telemetry, **avoid returning a different dependent stage unnecessarily**; replacing the stage can alter identity, error/cancellation propagation semantics, and dependent completion relationships. Also do not use `exceptionally` to "just log" and return a default value, because that changes business behavior.

`whenComplete` does not guarantee that the callback runs on a fixed thread. The callback may run when already completed or on the thread triggering completion. Lightweight behavior, concurrency safety, and observer error handling must be explicitly designed.

### 7.2. Plain `Future<T>`

`java.util.concurrent.Future` supports `get()`, `isDone()`, `isCancelled()`, and `cancel(...)`, but **this interface has no completion listener**. If an aspect only receives a `Future` from return, it has three design options:

- Observe directly at the task/executor where the result is produced.
- Use an abstraction that supports callbacks if the API allows.
- Build a wrapper/bridge with a clear contract regarding success/failure/cancel/timeouts if truly needed.

Do not call `get()`/`join()` inside advice just to wait to log the result: the call will block, potentially causing congestion or deadlock. Do not busy-loop on `isDone()` because it wastes resources and still requires retrieving the outcome to classify it. `Future.get()` can throw `ExecutionException` if the task failed, `CancellationException` when cancelled, or `InterruptedException` when the waiting thread is interrupted — these states are distinct.

### 7.3. Callback-based and fire-and-forget

With `void requestAsync(Callback cb)`, the method return usually only means "registered or initiated." Completion must be measured at the success/failure callbacks per the contract. If the aspect wraps the callback, the wrapper must forward the exact number of invocations, in the exact order, preserving exceptions and concurrency semantics.

For a `void startJob()` method that returns no handle, takes no callback, and emits no completion signal, advice at return **cannot reliably determine** when the background job finishes. If completion tracking is required, you must instrument at the task source or upgrade the API contract. Do not infer "work done" from "submitted to executor."

### 7.4. Publisher, subscription, and terminal events

With `Flow.Publisher<T>` or an equivalent publisher, returning a publisher may only construct a description of a data stream. A *cold* publisher does not run the task until a subscriber subscribes. Therefore, distinguish:

- **Returning publisher:** the proxy object exists.
- **Subscribe:** creates/starts a consumption session.
- **onNext:** emits one element; not yet completion of the entire stream.
- **onComplete:** stream ends normally.
- **onError:** stream ends with an error.
- **cancel:** subscriber requests cancellation; does not prove all auxiliary tasks have stopped immediately.

The same publisher can receive multiple subscriptions, each with its own lifecycle. Stream completion metrics should be attached **per subscription**, rather than lumping everything onto a single publisher return. An aspect that subscribes on its own just to observe may inadvertently trigger an extra processing run, consume data, or alter demand/backpressure; this is a behavior change.

A publisher can be long-lived without emitting a terminal event. Thus completion latency may have no final value; timeout and cancellation policies must be clearly defined.

## 8. Preserving Semantics When Adding Aspects

**Observation** needs to be separated from **controlling the work**. The following actions can alter the API:

1. Calling `join()`/`get()` before returning: loses non-blocking behavior and holds the caller thread.
2. Replacing a handle with a wrapper or dependent stage without checking: can affect handle identity, error propagation, cancellation, or deadlines.
3. Using `handle`/`exceptionally` to produce a replacement result: can swallow errors.
4. Calling `complete`, `completeExceptionally`, `orTimeout`, or `cancel` on a future the aspect does not own: manipulates business state.
5. Subscribing to a publisher on its own to find completion: triggers an additional processing stream.
6. Performing heavy logging/metrics directly in the callback: can occupy the thread emitting the completion signal.

If you truly need to create a wrapper to instrument, you must thoroughly verify success, failure, cancellation, timeout, callback timing, identity, and concurrency of the API. Never assume two objects implementing the same interface behave identically.

### Failure, cancellation, and timeout

- **Success:** the handle is confirmed completed normally.
- **Failure:** the handle is confirmed completed due to an error; sometimes the exception has a wrapper class such as `CompletionException`.
- **Cancellation:** the handle or subscription reports cancelled/cancellation received per protocol, but side effects that already occurred do not roll back automatically.
- **Observation timeout:** the observation system has not received completion within the wait limit; do not infer that the actual task has stopped. Using an API to force a future to time out by mutating its state is a different action from merely recording an expiration.

Metrics should have clear outcomes: `success`, `failure`, `cancelled`, `timeout`, and `unknown` if needed. Only unwrap exception layers that have a clear contract, preserving the cause for tracing and diagnostics.

### Propagating correlation context across threads

Advice at T0/T2 usually runs on the caller thread; the completion callback may run on a different worker thread or immediately on the registering thread if the stage is already done. `ThreadLocal` **does not propagate automatically** across all executors and callbacks. If you want to correlate logs for the same request, capture the correlation ID at instrumentation time and propagate it via the application's safe context mechanism, avoiding reliance on thread names.

Listeners can execute concurrently with caller code; shared metric structures, trace state, or correlation maps must be properly synchronized. Do not assume that a callback always runs after the line of code immediately following return in every execution schedule.

### AOP pointcuts and scope of interception

AOP can be implemented via decorators/proxies or weaving at different times. If you only intercept calls passing through a wrapper, internal calls bypassing the wrapper will not be covered. Weaving can widen pointcuts via configuration, but **method call/execution join points still have a boundary separate from work completion**. To know about completion after return, you must observe the completion protocol or the actual task completion point.

## 9. Choosing Observation Milestones by Scenario

**Case A — validate input, create job, then return handle:** measure return latency to know initialization overhead. Observe the stage if you want to know when the job finishes processing.

**Case B — generate report:** if the stage only completes when the report is ready, stage completion is the right milestone for measuring report generation SLA; return latency is a different metric.

**Case C — enqueue job:** completion of the enqueue stage only confirms queue submission, not worker processing. To measure worker latency, you need a signal from the worker or the job system.

**Case D — lazy data stream:** returning the publisher has not started execution yet. Observe subscribe→terminal event, and optionally measure first-item latency separately when needed.

**Case E — fire-and-forget without signal:** only log "command sent/scheduled" at return; to measure completed, you must instrument at the task source.

## 10. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Logging "success" in *after returning* of a stage | Only a handle exists, no real outcome yet | Log return separately, log completion separately |
| Counting errors only in *after throwing* | Errors arising after return do not traverse the old stack | Observe exceptional completion |
| Calling return latency "processing time" | Only measures creating/obtaining the handle | Separate invocation latency and completion latency |
| Calling `join()` inside advice | Turns a non-blocking call into a blocking one, risks deadlock | Use a completion listener |
| Treating `isDone()==true` as success | Done includes failure/cancellation | Classify outcome according to the contract |
| Replacing the stage to add logging | Can affect identity and propagation | Return the original stage if appropriate; use a wrapper when designed for it |
| Using `exceptionally` to log then recover with a default | Accidentally swallows errors | Keep telemetry separate from result transformation |
| Subscribing to a publisher yourself | Can trigger extra task execution | Instrument per actual subscription |
| Relying on `ThreadLocal` on a single thread | Thread switches in callbacks lose context | Propagate correlation context |
| Treating observation timeout as task stopped | The task may continue running | Distinguish timeout, cancel, and unknown |

## 11. Checklist for Designing an Asynchronous Aspect

1. Is the return type actual data, `Future`, `CompletionStage`, callback, publisher, or `void`?
2. Which contract defines completion: return, future done, callback, or terminal event?
3. **Which exact work** does that completion confirm: enqueue, actual processing, or a downstream leg?
4. Do you need to measure return latency or completion latency; must queue wait and execution be separated?
5. Which errors are thrown immediately, and which surface when the handle completes?
6. Are success, failure, cancellation, timeout, and unknown states distinguished?
7. Does the advice block, swap handles, swallow errors, self-cancel, or self-subscribe?
8. Can the callback run immediately, run on another thread, or have multiple subscriptions?
9. Are correlation context, metric storage, and callbacks concurrency-safe?
10. If the API has no completion signal, have you acknowledged the limitation and chosen an appropriate instrumentation point?

## 12. Conclusion

**Returning a proxy object** is an event of the method call; **work completion** is an event of the asynchronous lifecycle according to the handle contract. The two events may be close together, far apart, or completion may happen before the advice finishes returning the handle. In AOP, you must measure and log at the right boundary, observe asynchronous errors in addition to directly thrown errors, and preserve the non-blocking semantics of the API.