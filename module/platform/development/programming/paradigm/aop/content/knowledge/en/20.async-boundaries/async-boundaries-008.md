# Clearly Defining the End of Behavior Wrapped by Advice

## 1. The Core Problem: "Return" and "Completion" Are Two Different Events

In Aspect-Oriented Programming (AOP), **advice** is cross-cutting behavior applied at a **join point** (an interceptable execution point), usually selected by a **pointcut**. With a synchronous method, when the method returns or throws an exception is usually also when the work the caller waited for ends. Hence, timing, logging, or cleaning up resources around the call feels natural.

With asynchronous methods, that assumption no longer holds. A method can **immediately return an object representing a future result**, while the actual work is still running or has not even started. Advice must identify which event it observes instead of lumping everything together as "finished."

There are at least three boundaries to distinguish:

1. **End of execution at the join point:** the intercepted method/block has returned a value or thrown a synchronous exception. This is the default boundary of advice wrapping a method call or execution.
2. **End of the asynchronous operation per API contract:** the result object emits a signal of completion—success, failure, or cancellation; for multi-element streams, the termination event of each consumption/subscription session.
3. **End of all side effects and resource lifecycles:** auxiliary tasks, background logging, sending notifications, closing connections, releasing resources, etc., may continue after the primary result completes. Never equate this boundary with the two above.

**Principle:** by default, advice wraps *join point execution*; only with a dedicated asynchronous result observation design can we say the advice tracks the *logical lifecycle of the task*.

## 2. Looking Along the Timeline

Example of a method that starts background work and returns a `CompletionStage` object:

~~~text
Calling thread:
t0  -> advice before proceed()
t1  -> target method call begins
t2  -> target method returns CompletionStage (may be incomplete)
t3  -> proceed() returns; after-returning/around advice finishes
t4  -> caller receives CompletionStage
          ...
t5  -> async work completes or fails
t6  -> completion-monitoring callback is triggered
~~~

The interval **t1–t3** is the execution time of the wrapped method. The interval **t1–t5** is closer to the duration of the *logical task*, if `t1` is indeed when the task started. These two intervals measure two different things.

The timeline above illustrates the common case, not a mandatory ordering. A very fast task can complete **before** the method returns. Even then, the returned object is already completed; nonetheless, returning and completion remain two events with independent meanings.

### Key point about proceed()

In around advice, calling **`proceed()`** transfers control to the wrapped behavior and then returns control to the advice per the semantics of the AOP mechanism in use. If that behavior only *initiates* a task and returns a handle, `proceed()` **does not automatically wait** for that task to finish.

Likewise, **after returning** advice typically receives the *return value* (such as an incomplete `CompletionStage`), while **after throwing** catches exceptions thrown *during that join point execution*. They do not automatically turn into callbacks receiving the final outcome of an asynchronous task. **After/finally** advice also ends with the join point execution, even when background work continues.

## 3. "Completion" Must Be Defined According to the Return Contract

| API Form | When does the method call end? | When can the logical work be considered finished? | What advice must do to track to the end |
| --- | --- | --- | --- |
| Returns synchronous value | Upon return/throw | Normally at the same boundary | Ordinary advice suffices if there are no auxiliary tasks |
| `CompletionStage` or `CompletableFuture` | When the stage/future object is returned | When the stage representing the result completes normally or exceptionally | Attach a completion observer handling errors as well |
| Classic `Future` | When the `Future` is returned | When the `Future` completes/cancels per its contract | Needs a dedicated notification/monitoring mechanism; plain `Future` lacks completion callbacks |
| Callback API | When the registration/scheduling method finishes and returns | When the contractual callback reports the final outcome | Wrap the callback or result emitter, not just the registration function |
| Java `Flow.Publisher` | When the `Publisher` is returned | Per subscription: ends with `onComplete`, `onError`, or `cancel`; distinguish cancel from terminal signals | Track each subscription's lifecycle and cancellation requests |
| Submitting work with no returned handle | After enqueue/start finishes or on synchronous throw | Cannot be determined reliably from the initial call | Design an API with a handle/completion signal or instrument at the actual execution point |

For APIs emitting multiple results, **returning a `Publisher` does not mean it has run**: a publisher may begin producing data only when subscribed to (`cold`), or may already be emitting (`hot`). A single publisher can have multiple subscriptions with different completion times. Never record a single `"task completed"` entry when the publisher is returned.

Do not infer the logical lifecycle solely from data types. For instance, stage A might signal `"request submitted to queue"`, while stage B signals `"business work processed"`; A and B have different completion criteria. **The method's contract** determines which stage represents the result to observe.

## 4. Java 17+ Example: Proving the Two Boundaries Are Independent

The following example is a plain Java wrapper **simulating the observation semantics of around advice**, allowing experimentation without an AOP weaver. It intentionally returns an incomplete future so the output order is clear.

Create **`AsyncBoundaryDemo.java`**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.function.Supplier;

public class AsyncBoundaryDemo {
    static CompletableFuture<String> around(
            Supplier<CompletableFuture<String>> invocation) {
        System.out.println("advice: before");

        // Equivalent to calling target behavior / proceed().
        CompletableFuture<String> future = invocation.get();

        // This line runs immediately after the target method returns the future.
        System.out.println("advice: after return, done=" + future.isDone());

        // Observe completion of the future without blocking the caller.
        future.whenComplete((value, failure) -> {
            try {
                if (failure == null) {
                    System.out.println("advice: async success=" + value);
                } else {
                    System.out.println("advice: async failure");
                }
            } catch (RuntimeException observerFailure) {
                // Telemetry/logging errors must not alter the business outcome.
            }
        });

        // Preserve the business future itself.
        return future;
    }

    public static void main(String[] args) {
        CompletableFuture<String> pending = new CompletableFuture<>();

        CompletableFuture<String> returned = around(() -> {
            System.out.println("target: returning a future");
            return pending;
        });

        System.out.println("caller: received future");
        pending.complete("OK");
        System.out.println("caller: value=" + returned.join());
    }
}
~~~

Compile and run:

~~~bash
javac AsyncBoundaryDemo.java
java AsyncBoundaryDemo
~~~

Output:

~~~text
advice: before
target: returning a future
advice: after return, done=false
caller: received future
advice: async success=OK
caller: value=OK
~~~

Here **after return** appears while the future is still pending. The **async success** event occurs when the future is completed. Calling `complete()` in `main` makes the example run deterministically, independent of thread scheduling. In real applications, completion typically occurs on another thread.

Note: `whenComplete` creates **a new dependent stage**; the example intentionally uses it solely as an observer and **returns the original future**. A `whenComplete` callback without the `Async` suffix may run right on the future-completing thread or in execution contexts permitted by `CompletableFuture`; never assume it runs on a separate thread.

## 5. Three Failure Modes That Must Be Reported Differently

### 5.1. Synchronous throw before returning a handle

~~~java
CompletableFuture<String> load() {
    throw new IllegalArgumentException("invalid request");
}
~~~

No future is returned. Advice wrapping execution sees the exception in the synchronous throw branch; no completion callback can be attached to the return value because that value does not exist.

### 5.2. Returning a handle and then completing with an error

~~~java
CompletableFuture<String> load() {
    CompletableFuture<String> result = new CompletableFuture<>();
    result.completeExceptionally(
            new IllegalStateException("remote service failed"));
    return result;
}
~~~

The method call **returns normally** even though the result is marked failed. After-returning advice sees a future; after-throwing advice for this call does not see `IllegalStateException` as a synchronous throw. The completion observer must inspect the failure branch. Errors may be wrapped, e.g., in `CompletionException`, depending on how completion occurred and how the caller retrieves the result.

### 5.3. Cancellation or timeout

Cancellation is usually represented as a special completion state. For `CompletableFuture`, `cancel(...)` completes the future exceptionally with `CancellationException`; it **does not guarantee stopping running work**. Which layer sets a timeout must also be identified: it could mean completing the future exceptionally, cancelling waiting, or merely one observer losing interest while the underlying task continues.

At minimum, classify outcomes into **success**, **failure**, **cancel**, and **timeout** when the contract supplies enough signals to distinguish them. Avoid logging `"success"` simply because the method returned a future.

## 6. Two Ways to Design Around Advice and Their Trade-offs

### A. Observe completion only; return the exact original handle

Conceptual behavior:

~~~text
on join-point entry:
    record start timestamp
    call proceed()
    if proceed throws sync error -> record error -> rethrow
    if handle received:
        attach observer on handle completion
        return that exact handle to the caller
~~~

Pros: generally preserves object identity, how consumers use the handle, and cancellation propagation of the original object. Well-suited for pure-observation telemetry/logging.

Limitations: attaching an observer still has observable resource/scheduling effects; a slow or throwing observer can affect performance or a dependent stage it creates. All observation work must be fast, exception-safe, and avoid retaining large references for too long. If the API allows no callbacks, you cannot claim to observe completion.

### B. Return a transformed or wrapped stage

Composition can be used to add a step that must finish **before** the caller receives the final outcome state, such as a business-meaningful result-processing step.

~~~text
original stage -> additional processing -> new stage returned
~~~

When returning a new stage, this **alters the observable contract**: completion timing, error propagation, handle identity, cancellation behavior, and even the concrete runtime type of the returned object may differ. Never wrap just to record metrics without checking the contract. A method declared to return a specific subclass of `Future` or `CompletableFuture` may not accept a transformed stage of a different type.

**Selection rule:** if you only need completion metrics, prefer controlled observation; if you need to transform results or enforce an extra processing step, design and test the returned stage's contract as an actual behavioral change.

## 7. What Lies Within the Scope Wrapped by Advice?

Start and end points must align with the **join point type** and **pointcut condition**:

- For a **method execution** join point, the direct boundary is running the method body, even when the body merely schedules other work.
- For a **method call** join point, the boundary is the call operation instrumented at the call site, with specific semantics depending on the AOP weaver. It likewise does not automatically encompass the whole spawned task.
- With advice around callbacks, child tasks, or the actual background worker function, *a different boundary* can be observed. That boundary must be explicitly defined and selected; it is not an automatic consequence of a pointcut on the initiating method.

There are two common responsibility models:

**Model 1 – measure invocation:** the metric name must reflect handle creation/acquisition time, e.g., invocation duration. The end point is the return/throw of the join point. This is the right choice when measuring scheduling or adapter overhead.

**Model 2 – measure logical task:** the metric name must reflect the time from operation start until contractual completion, e.g., operation duration. Advice initializes measurement at start and registers an appropriate observer on the handle. The end point is the determined terminal outcome, not the initial return.

A system can use both metrics, provided they are named and described so they are never mixed on the same graph.

## 8. Advanced Points Easily Done Wrong

### 8.1. One method may initiate multiple tasks

If a method starts three tasks and returns an aggregated stage, the call ends when the aggregated stage is **returned**. The logical task ends when **the aggregated stage completes** according to the chosen combinator. For example, `allOf` completes when all component futures complete; if a component completes exceptionally, the aggregated future completes exceptionally per `allOf`'s specification. Do not infer from one subtask completing that the entire business operation has completed.

Background tasks not included in the aggregated stage may keep running even after the aggregated stage completes. If waiting for those tasks is required, the result contract must include them.

### 8.2. Completion can happen before or right during observer registration

Do not build designs assuming `"return first, callback later"`. With an already-completed stage, registering a callback may execute that callback immediately. Use the API's official completion-registration mechanism to avoid races between status checking and registration. A pattern like `"if not done then register callback"` can lose outcomes if the state changes between the two steps.

### 8.3. Context does not travel automatically with threads

Data such as correlation IDs, trace context, initiator identity, or start timestamp can be stored in an appropriate context object. If stored solely in a `ThreadLocal` and read in a completion callback, callbacks running on another thread may lack that value. Capture needed data at the initial boundary and propagate/restore context explicitly using the runtime's mechanism. Never assume after-advice and completion callbacks always share a thread.

### 8.4. Do not hold resources with the wrong lifetime

For example: opening a resource before `proceed()`, returning a future, and closing it in `finally` right after `proceed()`. If background work still uses that resource, it may be closed prematurely. Conversely, tying resource closure to a completion callback without handling synchronous throws, cancellation, and timeouts can leak resources.

You must ask **who owns the resource** and **which event proves nobody uses it anymore**. Do not tie cleanup to completion if auxiliary tasks still need the resource, and do not extend lifetime merely to measure duration.

### 8.5. Blocking inside advice can break the design

Calling `get()`, `join()`, or an equivalent blocking mechanism directly inside around advice to `"wait until done"` destroys asynchrony, wastes threads, causes deadlock when the runtime needs the blocked thread to complete the result, or breaks timeout expectations. Observing completion should use non-blocking notifications/composition instead of forcing blocking.

### 8.6. Instrumentation errors must have their own policy

Logging/metrics errors must not turn a business outcome into an unintended failure. If an observer throws, dependent stages can complete exceptionally even when the source future did not fail. If the system intentionally requires an extra step as a mandatory condition, explicitly document that as a contract change rather than calling it `"harmless logging"`.

### 8.7. One operation can create multiple layered boundaries

For example: enqueue succeeded, worker started, main processing completed, data durably persisted, post-processing callback finished. Each event has a different meaning. Advice on the enqueue function only knows with certainty that enqueue was acknowledged per that function's contract. To measure `"durable business completion"`, obtain the appropriate confirmation signal.

## 9. How to Pinpoint the Right Boundary When Designing an Aspect

Before writing pointcuts and advice, answer these questions in order:

1. **Which join point is wrapped?** A call, method execution, callback, or background processing point?
2. **What are the method's inputs and outputs?** Synchronous value, `CompletionStage`, `Future`, `Publisher`, callback, or fire-and-forget?
3. **Which signal proves the target goal has ended?** Return/throw, success/failure completion, `onComplete`/`onError`, `cancel`, or confirmation from an external system?
4. **Who emits that signal?** The method itself, an executor, another thread, a subscriber, or a storage layer?
5. **Can there be multiple signals?** Multiple subscriptions, retries, subtasks, callbacks, or the same operation observed by multiple aspects?
6. **How are synchronous exceptions and asynchronous failures recorded?** Two separate handling paths and exactly one final outcome per logical operation are needed.
7. **Does observation alter behavior?** Check blocking, future wrapping, cancellation propagation, observer exceptions, context, and resource hold times.
8. **Which duration do metrics/logs represent?** Invocation duration and end-to-end operation duration must have separate names with clearly described start and end points.

A brief design table can be drafted before implementation:

| Goal | Start | End | Outcome |
| --- | --- | --- | --- |
| Measure method call duration | Before `proceed()` | Immediately after return or synchronous throw | Returned / synchronous failure |
| Measure async processing via `CompletionStage` | Before initiating operation | Contractual stage completes | Success / exceptional / cancellation, further classifying timeout if known |
| Observe `Publisher` processing | At subscription (or appropriate start point) | Per subscription: terminal signal or cancel | Complete / error / cancel |
| Observe work sent to a queue | At chosen business milestone | Corresponding acknowledgement from queue/worker | Accepted / processed / durable… strictly per contract |

## 10. Common Mistakes and Fixes

**Mistake 1: logging `"task completed"` inside after-returning advice of a future-returning function.** At that instant you only know the function returned a handle. Fix by renaming the event to `"handle returned"` or observing terminal completion of the handle.

**Mistake 2: catching synchronous throws and assuming all errors are covered.** A future can complete exceptionally later. Fix by separately handling pre-return throws and completion failures; include deduplication if instrumentation covers multiple layers.

**Mistake 3: using around advice's `finally` to close resources still used by async work.** Fix with a lifecycle-aligned resource ownership policy covering all termination paths.

**Mistake 4: adding `join()` inside advice to log the final result.** Fix with non-blocking callbacks/composition; blocking is permissible only when the call contract itself requires synchronous waiting and impact has been evaluated.

**Mistake 5: treating cancellation as success or claiming the worker stopped.** Fix by classifying cancellation distinctly and verifying the API's actual cancellation semantics.

**Mistake 6: returning a different stage without checking compatibility.** Fix by verifying signature, runtime type, handle identity, error/cancellation propagation, and completion timing.

**Mistake 7: assuming a single completion for a `Publisher`.** Fix by scoping measurements per subscription, since each subscriber has its own lifecycle; cancellations must also be recorded even without a terminal callback.

## 11. Self-Check Scenarios

**Scenario A.** A method returns a `CompletableFuture` after 2 ms; 500 ms later the future completes. Around advice runs `proceed()` and finishes right after receiving the future. What are the two measured durations?

**Answer:** default advice measures roughly 2 ms for the call (if the start point is before initiation); a completion observer can measure roughly 500 ms for the logical operation. Exact numbers depend on start milestones and actual overhead, but the two intervals differ in nature.

**Scenario B.** A method returns a `CompletableFuture` that already had `completeExceptionally` called. Is after-returning or after-throwing triggered for *that call*?

**Answer:** under normal semantics, the call **returns normally** with a handle; after-returning receives the handle. The handle's error state is only recognized when observing completion or retrieving the result.

**Scenario C.** Advice registers a callback after the future already completed. Is completion lost?

**Answer:** no, provided the `CompletionStage`/`CompletableFuture` API is used properly: the dependent callback may execute immediately or per the API's execution schedule. What is dangerous is manually checking state and skipping callback registration.

**Scenario D.** A publisher is returned, yet there is never a subscriber. Does advice around the returning function prove data processing has finished?

**Answer:** no. Returning only proves the publisher was created/obtained. To track consumption, you must observe subscriptions and related signals per the publisher contract.

## 12. Technical Conclusion

When defining the end of behavior wrapped by advice, explicitly state the **observed subject** and **completion signal**:

- **Join-point-scoped advice:** ends at the return/throw of the intercepted execution.
- **Tracking asynchronous tasks:** ends at the completion/terminal signal/cancellation defined by the API contract, handling exceptions and context accordingly.
- **Tracking resources or side effects:** ends when that obligation itself actually completes, sometimes later than completion of the primary result.

A sound aspect clarifies this boundary in its pointcuts, advice, event names, and observation contracts; otherwise, logs may report `"done"` while the real work is still running.