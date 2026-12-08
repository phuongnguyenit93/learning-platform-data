# When Should You Use Asynchronous Model-Specific Mechanisms in AOP?

## 1. The Core Problem: The Call Has Ended, Yet Work May Still Be Running

Aspect-Oriented Programming (AOP) separates cross-cutting concerns like logging, timing, tracing, metrics, security, and error observation from core business logic. Advice can execute before, after, or around a join point, usually a method invocation. In synchronous code, when a method returns or throws an exception is generally also when the invoked unit of work has finished.

In asynchronous code, **the method call** and **the work lifecycle** are two distinct events:

- The method may immediately return a future, promise, handle, subscription, or callback registration result.
- The work may be queued, start later, and only succeed or fail long after the original method has returned.
- Callbacks may be called multiple times, invoked immediately during registration, or run on a different thread.
- The outcome may fail, be cancelled, or finish partially under a dedicated protocol; exceptions do not necessarily escape through the original call's stack.

For example, a method returning `CompletionStage<String>` can return a stage object successfully while that stage is still pending. An after-returning advice observes **the call's return behavior**, yet cannot conclude the business operation succeeded. An after-throwing advice around the call only catches exceptions escaping at invocation time; errors occurring when the stage completes later require a different mechanism.

~~~text
t0: caller --> advice --> method submit() ----> returns handle/future --> advice ends
                              |
                              +--> work is scheduled / registered
t1:                         runtime executes work
t2:                         callback, success, error, or cancel
                              |
                              +--> observation point per async model
~~~

**Principle:** use general advice to observe the **invocation boundary**; use hooks, handlers, or decorators of the asynchronous model when observing the **completion boundary**, **callback execution**, **subscription lifecycle**, or **task lifecycle**.

## 2. What Is a Specialized Mechanism?

"Specialized mechanism" here does not mean switching to a different AOP library. It refers to the extension points provided by the asynchronous model itself to reflect actual state accurately:

| Model | Appropriate mechanism | Observable information |
| --- | --- | --- |
| Future/`CompletionStage` | Completion callbacks such as `whenComplete`, `handle`, completion listeners | Success, completion failure, cancellation, completion time |
| Single-shot callback | Wrapping result/error callbacks, dispatcher hooks | Which callback ran, invocation time, data errors or handler errors |
| Multi-shot listener | Registration, per-event, and unregistration lifecycle hooks | Events, errors, callback count, still-registered resources |
| Reactive stream / `Publisher` | `subscribe`, `onNext`, `onError`, `onComplete`, `cancel` hooks per stream protocol | Per-subscription lifecycle, error/completion/cancel signals, backpressure |
| Executor / queue / background task | `Runnable`/`Callable`/task decorators, completion handles, or task supervisors | Execution time, task outcome, task errors, and cancellation |
| Fire-and-forget | Worker-side error handlers, event/queue consumers, correlation and dedicated state | Outcome after the enqueue call has succeeded |
| Coroutine / continuation | Completion, cancellation, structured scope, and context hooks of that model | Logical task completion across multiple suspensions and resumptions |

This table describes mechanism categories; actual API names and guarantees depend on the environment. In Java 17, `CompletionStage`, `CompletableFuture`, and `ExecutorService` provide concrete examples easy to verify without extra libraries.

## 3. Decision Criteria: When to Use a Specialized Mechanism?

### 3.1. The final outcome appears after the call returns

Use a completion hook if the requirement is to:

- Measure time **until the task ends**, not just future creation time.
- Record `"success"` only after the result is ready.
- Record the failure cause if the outcome transitions to an exceptional state.
- Classify `canceled` states separately per contract.
- Compute metrics such as completed task count, error rate, or actual latency.

If you only need to measure request preparation, input validation, task enqueueing, or handle creation cost, synchronous advice is sufficient and usually simpler. Do not attach completion observers to every method merely because `"async"` appears in its name.

### 3.2. Errors do not traverse the initial call stack

If the target can return normally while business errors travel through a future, error callback, stream signal, or task supervisor, wrapping the target in `try/catch` only observes synchronous invocation errors. When your goal is the final outcome error of the work, you must observe the **actual error channel**.

Conversely, a callback invoked immediately during registration without error interception by a dispatcher can throw an exception straight through the registration call itself. Never equate `"callback"` with `"runs on another thread"`. Choose the observation point by **how the callback is invoked and its error-propagation contract**, not by function name.

### 3.3. There are multiple lifecycle milestones or multiple emissions

A stream typically has `onSubscribe`, zero or more `onNext`, and one terminal signal `onError`/`onComplete`; cancellation may be initiated by the subscriber. Under such a model:

- After-returning from a `Publisher`-creating function does not correspond to a subscription or processed data.
- A `Publisher` can be subscribed to multiple times; each subscription creates its own observation lifecycle.
- `"Receiving the first item"` is not `"stream completed"`.
- Stream errors must be observed at the error signal; errors caused by the observer itself are a separate issue.
- Cancellation is not equivalent to `onComplete`; read the stream contract accurately.

This is the classic situation needing stream-level mechanisms instead of advice wrapping only the `Publisher`-returning method.

### 3.4. Context must be propagated across scheduling boundaries

An aspect might put a correlation ID, trace ID, or caller context into `ThreadLocal` on the initial thread. When the task runs on another executor, this `ThreadLocal` does not automatically appear on the execution thread. To trace across callbacks, you need **capture, propagation, restore, and cleanup** at the appropriate boundaries.

Hooks attached to tasks, callbacks, completions, or subscriptions allow reinstalling context when callbacks actually execute. Do not leave context permanently on shared threads, because thread pools reuse threads for other requests.

### 3.5. Cancellation, timeouts, retries, or lifecycle resources must be handled

An operation may create a future and later be cancelled; results may also arrive late after the caller has given up. If advice frees resources when the method returns while callbacks still use them, lifecycle bugs occur. Use completion callbacks or task-scoping mechanisms when cleanup truly depends on completion/cancellation.

Retries and timeouts must also be designed around **actual outcomes**: retrying a post-return error cannot be achieved simply by retrying the initial call if the code does not wait for or observe the outcome. However, never retry automatically just because a completion callback saw an error; doing so can duplicate side effects and violate business idempotency.

## 4. When Is General AOP Advice Already Enough?

Specialized mechanisms are not the default choice for every join point. Use synchronous advice when the goal is to observe or intercept at the call itself:

1. Validate inputs or access controls **before** starting work registration.
2. Record enqueue timestamp, job type, and initial request ID.
3. Measure initialization/scheduling latency.
4. Catch errors thrown immediately while constructing a future, creating a handler, or submitting a task to a queue.
5. Rate-limit or bound how many operations are registered under the appropriate execution policy.
6. Normalize invocation input metadata without needing to know how the work eventually ends.

If business logic returns a normal value and creates no separate asynchronous lifecycle, there is even less need for future or callback hooks.

The decision point is **the question you need to answer**:

- "Can this method be called?" → advice around the call.
- "Did registering the work succeed?" → advice around the registration operation.
- "Did the work complete successfully?" → completion/error hook.
- "Did the callback throw an error while processing data?" → wrap the callback itself or observe the dependent stage.
- "What did a subscription receive and how did it terminate?" → stream lifecycle hooks.
- "Did the task actually run on the executor?" → execution-side wrapper/hook.

## 5. CompletionStage: A Canonical Example

Suppose a method returns `CompletionStage<T>`. Upon normal return, advice only knows the method created and returned a stage. To measure completion outcome, attach an observer:

~~~java
// Illustrative snippet inside a generic method; not a standalone program.
CompletionStage<T> stage = invokeTarget(); // Can throw synchronous errors.
return stage.whenComplete((value, failure) -> {
    if (failure == null) {
        recordCompletedSuccessfully();
    } else {
        recordCompletedExceptionally(failure);
    }
});
~~~

**`whenComplete`** returns **a new `CompletionStage`**, not always the exact original object. The observation callback may run on the calling thread if the stage is already complete, or on the thread completing the stage. Never assume a separate worker thread is always used. To preserve success/failure semantics:

- Observation logic should avoid throwing exceptions, because an exception in the observer can cause the dependent stage to fail even when the original stage succeeded.
- Do not use `exceptionally` to supply a fallback if the requirement is purely metrics: it can turn an error into a successful value.
- Do not call `join`/`get` directly inside advice `"just to be sure"`, as that forfeits non-blocking pipeline benefits and can cause deadlocks under thread starvation.
- Do not assume the new stage and original stage share identity, cancellation propagation, callback timing, or completion handling across all implementations.
- If the protocol mandates keeping the exact returned object, you can register a side observer and return the original stage, while explicitly designing how errors in the **dependent stage** created by the observer are reported.

Similarly named methods are not interchangeable:

| API | Typical semantics | AOP consideration |
| --- | --- | --- |
| `whenComplete` | Observes result/error, creates dependent stage | Completion telemetry; observer should not fail |
| `handle` | Transforms both success/error branches into a new result | Use when intentionally transforming outcomes |
| `exceptionally` | Recovers or transforms the error branch | Do not use in a way that swallows errors accidentally |
| `thenApply` / `thenAccept` | Processes when preceding stage succeeds | Errors inside callback fail the dependent stage |
| `join` / `get` | Consumes result, may block; reports error on consumption | Appropriate at intentional result-awaiting boundaries, not as a default observer |

In `CompletableFuture`, exceptional completion and callback failures can surface via `CompletionException` or `ExecutionException` when callers read results. Inspect the cause to record the underlying error while preserving the API contract.

### 5.1. Java 17+ Lab: Invocation vs. Completion

Create file **`AsyncAdviceSelectionDemo.java`**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Supplier;

public class AsyncAdviceSelectionDemo {
    static <T> CompletionStage<T> observe(
            String operation,
            Supplier<? extends CompletionStage<T>> action) {
        System.out.println("CALL " + operation);

        CompletionStage<T> stage;
        try {
            stage = action.get();
        } catch (RuntimeException failure) {
            System.out.println("INVOCATION ERROR " + operation
                    + ": " + failure.getMessage());
            throw failure;
        }

        System.out.println("RETURN " + operation);

        return stage.whenComplete((value, failure) -> {
            if (failure == null) {
                System.out.println("COMPLETE SUCCESS " + operation);
            } else {
                System.out.println("COMPLETE ERROR " + operation
                        + ": " + rootMessage(failure));
            }
        });
    }

    static String rootMessage(Throwable failure) {
        while (failure instanceof CompletionException
                && failure.getCause() != null) {
            failure = failure.getCause();
        }
        return failure.getMessage();
    }

    public static void main(String[] args) {
        CompletableFuture<String> pending = new CompletableFuture<>();
        CompletionStage<String> monitored = observe("fetch", () -> pending);

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            executor.execute(() -> pending.completeExceptionally(
                    new IllegalStateException("upstream unavailable")));

            try {
                monitored.toCompletableFuture().join();
            } catch (CompletionException failure) {
                System.out.println("CALLER ERROR: " + rootMessage(failure));
            }
        } finally {
            executor.shutdown();
        }

        CompletableFuture<String> source =
                CompletableFuture.completedFuture("input");
        CompletableFuture<Integer> dependent = source.thenApply(value -> {
            throw new IllegalArgumentException("invalid mapping");
        });

        System.out.println("SOURCE VALUE: " + source.join());

        try {
            dependent.join();
        } catch (CompletionException failure) {
            System.out.println("CALLBACK ERROR: " + rootMessage(failure));
        }
    }
}
~~~

Compile and run on Java 17+:

~~~bash
javac AsyncAdviceSelectionDemo.java
java AsyncAdviceSelectionDemo
~~~

Output:

~~~text
CALL fetch
RETURN fetch
COMPLETE ERROR fetch: upstream unavailable
CALLER ERROR: upstream unavailable
SOURCE VALUE: input
CALLBACK ERROR: invalid mapping
~~~

**Why is this order deterministic?** `observe` prints `CALL` and `RETURN` before submitting the future-completing action to the executor. Calling `join` on the dependent stage only throws the error after the observer's completion callback finishes. Only after the first block finishes does `main` move to the second stage example. The example uses a separate single-thread executor to illustrate execution boundaries, though the stage state and callback mechanics themselves define completion boundaries.

**Meaning:**

- `RETURN fetch` means **the call creating/obtaining the future** returned, not that fetch succeeded.
- `COMPLETE ERROR fetch` records the failure at the completion boundary.
- `CALLER ERROR` appears when the caller consumes the stage via `join`, where `CompletionException` is thrown.
- `source` succeeded, yet the `thenApply` callback throws `IllegalArgumentException`. The error belongs to **dependent**, without flipping `source` to a failed state.
- The `thenApply` callback may run immediately upon registration because `source` is already completed. Callbacks do not necessarily run asynchronously merely because `CompletionStage` is used.

The `observe` pattern only illustrates an extension point equivalent to advice. It does not automatically weave join points. In real applications, attach hooks via your system's interception/weaving mechanism or appropriate wrappers.

## 6. Callback APIs: Observing Both Outcomes and Handlers Properly

With APIs accepting callbacks such as `onSuccess(value)` and `onFailure(error)`, the registration call may finish before callbacks are invoked. An aspect around registration should record `"registered"`, while a wrapper on the callback knows whether the task succeeded or failed. At the same time, distinguish **task errors** from **errors thrown by the user's own handler**.

The following snippet is illustrative code that can live in a Java program with the corresponding interface:

~~~java
interface ResultCallback<T> {
    void onSuccess(T value);
    void onFailure(Throwable failure);
}

static <T> ResultCallback<T> instrument(
        ResultCallback<T> delegate) {
    return new ResultCallback<>() {
        @Override
        public void onSuccess(T value) {
            recordTaskSuccess();
            try {
                delegate.onSuccess(value);
            } catch (RuntimeException handlerFailure) {
                recordCallbackFailure(handlerFailure);
                throw handlerFailure;
            }
        }

        @Override
        public void onFailure(Throwable failure) {
            recordTaskFailure(failure);
            try {
                delegate.onFailure(failure);
            } catch (RuntimeException handlerFailure) {
                recordCallbackFailure(handlerFailure);
                throw handlerFailure;
            }
        }
    };
}
~~~

Here, `recordTaskSuccess` and `recordTaskFailure` record **work outcome signals**; `recordCallbackFailure` records **execution failures of the delegate callback**. The `record...` methods are illustrative hooks with no standalone definition in the snippet. The wrapper rethrows the handler error to respect the dispatcher's existing exception-handling mechanism. If the library requires handlers never to throw, follow the library's error policy.

Checklist before wrapping callbacks:

1. Can the callback be invoked zero, one, or multiple times? Is there a separate terminal callback?
2. Can callbacks be invoked concurrently or reentrantly?
3. Is there a dedicated error callback? Are handler exceptions swallowed/logged by the runtime?
4. Does the API require callback identity for `removeListener`/`unsubscribe`? If so, maintain a wrapper ↔ original callback mapping.
5. Does adding a wrapper change ordering, retry policies, or callback threads?
6. When the delegate callback fails, should the exception propagate or does the API require converting it into an error signal? The API contract decides.

If a callback is only registered and the caller gets no result object, you cannot infer outcomes from `register`'s return. If a callback reports multiple events, do not count each `onSuccess` as `"entire job finished"` unless the protocol defines it so.

## 7. Executors and Fire-and-Forget: Observing Where Tasks Run

Suppose a `submitTask` method only places a `Runnable` onto an executor:

~~~java
// Illustrative example; executor and runnable are already declared.
executor.execute(runnable);
return;
~~~

Advice around `submitTask` only sees the submission action. To measure execution time, propagate context, or catch errors inside `Runnable`, you need a **task decorator**:

~~~java
static Runnable observedTask(Runnable delegate) {
    return () -> {
        long startedAt = System.nanoTime();
        try {
            delegate.run();
            recordSuccess(System.nanoTime() - startedAt);
        } catch (RuntimeException failure) {
            recordFailure(failure, System.nanoTime() - startedAt);
            throw failure;
        }
    };
}
~~~

This is an illustrative snippet using `recordSuccess`/`recordFailure` hooks provided by the implementer. It measures from when the `Runnable` actually executes, excluding queue time. For end-to-end latency, also save the submission timestamp and combine it with execution start and completion timestamps.

**The difference between `execute` and `submit` matters greatly:** With many `ExecutorService` implementations, `submit` creates a `Future` capturing the task's exception; that error normally surfaces when calling `Future.get`. With `execute`, exceptions are not wrapped in a `submit` `Future` because there is none, and uncaught exception handling depends on the executor/runtime. Never assume a uniform error-reporting policy across all executors.

If work is rejected right at submit because the executor is shut down or saturated, an exception may occur **synchronously at submission**; this is a separate outcome and does not mean the task ran or failed during execution. For tasks cancelled before execution, the `Runnable` wrapper may never run: you must also observe cancellation/queue lifecycle if every submission must be accounted for.

## 8. Reactive Publisher: Observing Each Subscription Instead of the Publisher Factory

A method can return a `Publisher` without having executed any work yet. For many publishers, execution begins when a subscriber subscribes. Each subscription can have its own lifecycle, and one `Publisher` can be subscribed to multiple times.

~~~text
buildPublisher() -> returns Publisher        (only builds pipeline description)
                         |
subscriber A --------> subscribe ----> onNext* ----> onComplete/onError
                         |
subscriber B --------> subscribe ----> onNext* ----> onComplete/onError
                         |
cancel signal --------> terminates per subscription cancellation policy
~~~

The right mechanism here is a hook/decorator that understands the signal protocol:

- **`onSubscribe`:** starts the subscription lifecycle and receives the subscription handle.
- **`onNext`:** observes each item; records count and processing duration if needed, without mistaking the first `onNext` for completion.
- **`onError`:** records terminal error of the subscription.
- **`onComplete`:** records normal completion.
- **`cancel`:** records subscriber-initiated cancellation; do not equate directly with success or failure.
- **`request`/backpressure:** if instrumentation forwards signals, it must preserve requested counts and protocol ordering, never emitting elements beyond demand.

Never observe a `Publisher` by subscribing to it yourself inside advice just to log: doing so can trigger work an extra time, create side effects, alter resources, or distort subscriber counts. Use observation operators/hooks provided by the model or protocol-preserving decorators. Never block waiting for the stream to finish inside the `Publisher`-building call.

If a `Publisher` emits multiple elements, completion latency runs from **the defined subscription milestone** to the terminal signal, not from creating the `Publisher` object. Distinguish a long-lived stream that never self-completes from a finite one-shot task.

## 9. Errors and Cancellation: Design the Observation Contract Before Implementing

A monitoring system should define exact states at every layer:

| Layer | Example states | Meaning |
| --- | --- | --- |
| Invocation | entered, returned, threw | How the call entered and exited |
| Registration/submit | accepted, rejected | Whether the runtime accepted the registration/task |
| Execution | started, finished | When the task actually started and ended |
| Completion | succeeded, failed, canceled | Final outcome of the operation per protocol |
| Callback execution | handler succeeded, handler failed | Whether the result-handling code itself ran safely |
| Subscription | active, completed, errored, canceled | How an individual subscription ended |

Layering avoids statistical errors such as: `"All submit calls succeeded"` even though most tasks failed later; or `"task failed"` when only the logging handler threw an exception.

**Classifying failures is not as simple as catching `Throwable` everywhere.** In Java, `Error` differs from `RuntimeException`; deciding whether to observe `Throwable`, log it, or rethrow it must rest on the contract and runtime stability. Never arbitrarily swallow `VirtualMachineError` or turn cancellation into success. If an error is wrapped in `CompletionException`/`ExecutionException`, preserve the root cause and record the cause accurately.

**Timing requires multiple timestamps across layers:** submission timestamp, execution start, invocation return, first result, terminal event. Queue latency = execution start − submit; task runtime = terminal − execution start; end-to-end latency = terminal − submit. Do not merge these quantities into one metric when they measure different phenomena.

**Event counting must prevent double-counting:** If completion observers are attached multiple times, each observer might write a completion log. If the same stage is observed at multiple layers, define metric ownership boundaries and use operation IDs/correlation keys to disambiguate.

## 10. Tracing and Context Propagation in Advanced AOP

In synchronous models, you can open and close a tracing scope around a call. In asynchronous models, a task may execute on another thread or callbacks may continue after the initial scope has closed.

A pipeline typically needs:

1. Create/capture a correlation context when the operation is registered.
2. Attach context to the task, callback, or model-supported metadata.
3. When executing the callback/task, temporarily restore the context.
4. Run business logic and instrumentation inside the right context.
5. Clean up/restore the previous context in `finally`, avoiding leaks on thread pools.
6. Record completion/cancellation events under the same operation ID.

~~~text
caller thread:
  begin trace A -> submit task (capture A) -> return -> close caller scope

worker thread:
  restore A -> run task -> signal completion -> cleanup A

completion observer:
  use captured A / native context -> record outcome -> cleanup
~~~

This is a conceptual illustration; in a concrete system, the model may support propagation natively or require explicit context passing. Never assume `ThreadLocal` follows a `CompletableFuture` across all callbacks. Never let concurrent callbacks share an unsafe mutable context, and never use a single global variable for multiple tasks.

When a completion callback fires immediately upon attaching an observer because the stage is already complete, context handling must still work properly. Designs must not rely on assuming callbacks always occur on a predetermined thread or time.

## 11. Behavioral Changes Instrumentation Can Introduce

Observation aspect code is real executable code, so it can also alter the system:

**Observer errors:** A metrics callback can throw. With `CompletionStage`, that error can affect dependent stages; with a `Runnable` wrapper, it can mask the original error. Minimize side effects, enforce a dedicated instrumentation error-handling policy, and avoid losing stack traces or altering completion contracts.

**Identity and result types:** A decorator creating a new object can break reference comparisons, cancellation rules, or concrete type contracts. `CompletionStage.whenComplete` does not guarantee returning the exact original stage. When API consumers need the exact original object, verify how to attach observers while returning the exact object and tracking observer errors separately.

**Cancellation propagation:** Cancelling a dependent future does not always mean cancelling the upstream task. Cancelling a subscription differs from terminating the source. Do not intuitively add cancellation propagation if the model does not promise it.

**Timing and scheduling:** Observation callbacks can execute inline and slow down the stage-completing thread. Moving the observer to another executor reduces blocking there, but changes ordering, completion timing, and shutdown management needs. Avoid heavy logging inside callbacks running on event loops.

**Cardinality:** A callback can run multiple times, a `Publisher` can have multiple subscribers, and a task can retry. Metricize per **operation**, **attempt**, **subscription**, or **event** as required; do not aggregate these units arbitrarily.

**Resource lifecycles:** Closing streams, files, buffers, or connections in the `finally` of the task-creating call may be too early. If a resource belongs to the asynchronous activity, cleanup belongs at the corresponding completion/error/cancel point, with idempotency guarantees under race conditions.

**AOP join point coverage:** Proxies/interceptors around calls do not automatically observe all callbacks, tasks, or internal invocations. Weaving can broaden observable join points, yet still does not inherently understand a protocol's completion semantics. Instrumentation depth must match the runtime contract.

## 12. Selection Process in Real Projects

Use the checklist below when deciding between general advice and specialized hooks:

| Question | If "yes" | Action |
| --- | --- | --- |
| Is the call ending enough to fulfill logging/measurement requirements? | Yes | Use call-wrapping advice, no extra hook needed |
| Is there a future/promise representing an outcome arriving after return? | Yes | Observe completion/error/cancel of the stage |
| Does the API return void/handle and report outcomes via callback? | Yes | Wrap the callback or use a dispatcher hook |
| Are there multiple events, multiple subscriptions, or non-immediate streams? | Yes | Use per-subscription lifecycle hooks |
| Do tasks pass through a queue/executor? | Yes | Instrument submission as well as execution when needed |
| Is tracing needed across multiple threads/continuations? | Yes | Propagate context across tasks/callbacks/continuations |
| Are there complex retries, timeouts, cancellations, or cleanup? | Yes | Observe true lifecycle states and side effects |
| Could observation hooks alter errors, object identity, or scheduling? | Yes | Review the contract and choose a safer decorator |

Then follow these steps:

1. **Define metrics:** invocation latency, queue time, execution time, completion latency, error rate, or callback failure? Each quantity has clear start/end milestones.
2. **Identify what is being measured:** a call, a submission, a task, a future, a subscriber, or an entire pipeline.
3. **Locate the owner of the terminal signal:** target stack, completion stage, callback, dispatcher, consumer, or subscription.
4. **Identify terminal branches:** success, failure, cancellation, timeout, and cases where callbacks themselves throw. Never infer terminal outcome from `"returned"`.
5. **Place the least invasive instrumentation:** a single reliable hook to observe outcomes; add invocation advice if measuring the registration step itself is genuinely needed.
6. **Preserve contracts:** do not swallow errors, trigger extra subscriptions, block event loops, alter callback order, or corrupt propagation/cancellation.
7. **Verify against real races:** completed before attaching callback, callback invoked synchronously, completed right after return, cancelled before execution, multiple listeners on the same operation, metrics callback itself throwing.

## 13. Common Misconceptions

**"After-returning means operation success."** Only true if the outcome belongs to the call itself. A normally returned future can fail later.

**"Callbacks always run on another thread."** False. A callback can run on the current thread, including when registered on an already-completed stage.

**"Around advice with try/catch catches all future errors."** False. `catch` only catches exceptions propagating through the currently executing call stack; futures/error signals need hooks on the proper channel.

**"Adding `whenComplete` never alters behavior."** Not always true. It creates a dependent stage, the callback can throw, it adds execution cost, and it may run on latency-sensitive threads.

**"A stream only needs to observe the first `onNext`."** False if the goal is the final outcome. A stream can emit many items, end with an error, or be cancelled.

**"You can log by subscribing yourself."** Doing so can trigger the source again, altering semantics, load, and side effects.

**"Wrapping just the submit call reveals errors when the task runs."** No. You must observe task execution or the task's future/error channel.

**"Cancellation is identical to a business error."** Not by default. Cancellation can be a normal caller decision or timeout; classification policy must be explicitly documented.

**"`ThreadLocal` travels with asynchronous calls."** Not guaranteed. Context must be propagated or restored by an appropriate mechanism.

## 14. Self-Assessment Exercises

**Scenario 1:** Advice measures 2 ms around a method creating a `CompletionStage`; the task takes 700 ms and fails. What should you do to report actual latency and task failure?

**Solution guide:** Keep 2 ms for invocation latency if needed, while attaching a completion observer to the stage to measure from business initiation to the terminal event. Observe exceptional completion; do not treat normal return as task success.

**Scenario 2:** An API accepts a callback invoked whenever a sensor emits data, provides `removeListener`, and has no automatic `"completion"`. Should you record success when the first callback runs?

**Solution guide:** No if the metric represents success of the whole subscription. Track event counts, error signals, and unregister/cancel events per protocol. If wrapping the listener, maintain a mapping so `removeListener` continues to work.

**Scenario 3:** A source stage is `completedFuture("ok")`, and `thenApply` processing it throws `IllegalArgumentException`. Did the source stage fail?

**Solution guide:** No. The dependent stage from `thenApply` completes exceptionally; the source stage retains the `"ok"` result. Hooks must attach to the exact stage representing the outcome scope being measured.

**Scenario 4:** An advice logs completion and closes a resource before the task on the executor actually runs. What should change?

**Solution guide:** If the resource belongs to the task lifecycle, use a completion/task lifecycle hook to release it after execution, error, or cancellation per contract. Ensure cleanup is idempotent and never closes while the operation still uses the resource.

**Scenario 5:** You want tracing across a shared executor while currently recording correlation ID via `ThreadLocal`. What is missing?

**Solution guide:** Capture context at submit, pass it into the `Runnable`/`Callable` or model hook, restore on execution, and clean up in `finally`, while protecting against worker thread reuse.

## Conclusion

Choose **asynchronous model-specific mechanisms** whenever AOP goals depend on outcomes or lifecycles occurring **after the method call has returned**, or when the model has dedicated semantics for errors, cancellation, subscriptions, callbacks, and context. General advice remains useful for recording invocation/registration milestones; completion hooks, callback wrappers, task decorators, or stream lifecycle hooks supply the visibility that the initial call stack cannot provide. Instrumentation quality is determined by attaching at the **true signal emitter**, understanding API contracts, and preserving business behavior.