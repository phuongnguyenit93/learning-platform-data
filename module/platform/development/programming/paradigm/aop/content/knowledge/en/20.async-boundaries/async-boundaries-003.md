# Synchronous Exceptions vs. Callback Errors: Asynchronous Boundaries in AOP

## Learning Objectives

When applying **Aspect-Oriented Programming (AOP)** for logging, timing, error monitoring, or context management, it is necessary to distinguish two moments: **when the method call finishes** and **when the work initiated by that call finishes**. These two moments usually coincide in synchronous code, but they can differ when a method returns an object representing a future result, registers a callback, or emits events.

After this lesson, you will be able to:

- Distinguish exceptions escaping a synchronous call from errors occurring inside a callback, including callbacks that run immediately.
- Determine precisely which errors an advice wrapping a call can observe and which it cannot.
- Design supplementary observation points at the callback or asynchronous result boundary while preserving success, error, and cancellation semantics.
- Use Java 17+ to verify behavior with a program producing deterministic output.

## 1. Three Concepts to Keep Separate

An **Aspect** encapsulates a cross-cutting concern, such as logging, tracing, or latency measurement. A **join point** is an execution point that is observed/intercepted; **advice** is the logic running before, after, or around a join point. In this lesson, the join point considered is primarily a **method invocation**. The mechanism applying advice can be weaving, an interceptor, or a proxy; those mechanisms do not by themselves change Java's exception propagation rules.

A **synchronous exception** is an exception that escapes along the call stack of the current invocation. For instance, the target method throws `IllegalArgumentException` before returning; an around advice calling that method can use `try/catch` to record and rethrow it.

A **callback** is a function passed/registered to be invoked when an activity, event, or result occurs. Calling something a "callback" **does not guarantee asynchrony**: a library might invoke the callback immediately on the same call stack, on another thread, on an event loop, or when a `CompletableFuture` is already completed. To determine who catches an error, you must inspect **when the callback is actually invoked, which component invokes it, and that component's error-handling contract**.

Illustration of two timelines:

~~~text
A. Synchronous exception
caller -> around advice -> target() -> throw E
                    <- E via same call stack <- caller catches E

B. Callback triggered after the registration call has returned
caller -> around advice -> register(callback) -> return
                    <- advice ends
... event/result occurs ...
dispatcher / completion engine -> callback() -> throw E
                                 -> separate error handling mechanism
~~~

An **asynchronous boundary** is where control leaves the current call and work continues via scheduling, a callback, a queue, a future, or a completion handler. Being on a "different call stack" is the crucial point; being on a "different thread" is a common possibility, but not a strict requirement.

## 2. Synchronous Exceptions: What Does Around Advice See?

Suppose the target looks like:

~~~java
static String parse(String text) {
    if (text == null) {
        throw new IllegalArgumentException("text must not be null");
    }
    return text.trim();
}
~~~

Conceptually, an around advice works as follows:

~~~java
try {
    before();
    String value = parse(input);
    onNormalReturn(value);
    return value;
} catch (RuntimeException failure) {
    onSynchronousFailure(failure);
    throw failure;
} finally {
    onInvocationFinished();
}
~~~

If `parse` throws an error before returning, the error flows directly through the advice's `try/catch`. The advice can observe the error type, message, stack trace, cause, timestamp, and propagate that same exception to the caller.

Distinguish the observation milestones:

- **Before**: before the target is called; the result is not yet known.
- **After returning**: the target has **returned normally**. For a method returning `CompletionStage`, this only states that the stage object was returned, not that the work succeeded.
- **After throwing**: the target **threw an exception escaping the wrapped call itself**. Does not implicitly include errors occurring later inside a callback.
- **After/finally**: the wrapped call has exited the call stack, regardless of how it ended; does not implicitly mean the asynchronous task has finished.
- **Around**: can decide whether to proceed to the target, observe the returned value, and, if the contract allows, attach a completion observer.

You must clearly define the measurement scope: "method invocation time" ends at return/throw; "business operation completion time" ends at the final result of the asynchronous work.

## 3. Errors Inside Callbacks: Why Outer try/catch Is Not Enough

Consider calling `register(onResult)`: if it stores the callback and returns, a `catch` wrapping `register` only catches errors from the **registration** process. When the event occurs later, the callback is invoked from a different stack; a `throw` there cannot automatically "travel back in time" into the `catch` of a `register` call that has already finished.

How callback errors are handled depends on the API:

| Callback execution mode | Outcome when callback throws an exception | Does advice around the registration call catch it? |
| --- | --- | --- |
| Directly calls `callback.run()` inside `register` without catching errors | Throw propagates through `register`'s stack | Yes |
| Calls callback after `register` returns, on an executor/event loop | Error goes to the callback caller, uncaught handler, error reporter, or log depending on the API | No |
| Calls callback in `thenApply`/`thenAccept` of `CompletableFuture` | Error typically causes the **dependent stage** to complete exceptionally | No, if the registration call already returned |
| Returned `CompletionStage` already/later completes exceptionally | Error is stored in the stage's completion state | `catch` around returning the stage only sees an error if that return operation itself throws |
| Callback has an error parameter or dedicated error channel | Error is delivered via callback protocol; there may be no throw at all | Must observe that error channel |

**An exception occurring inside a callback** and **an asynchronous result reporting failure** are related but not identical:

1. Underlying work can fail and report via an error callback/failed stage without throwing on the registrant's thread.
2. Underlying work can succeed while the result-processing callback itself throws; the stage created by the callback can fail.
3. A library might catch and log exceptions inside a callback, or let them escape to a dispatcher. You cannot assume every exception is placed into a future.
4. A callback can run synchronously inside the API call itself. Therefore, you must examine **how the callback is actually invoked**, not just the word "callback."

In particular, a `try/catch` placed around an expression returning a future does not catch errors completing that future **after** the expression has returned. Only by using the corresponding API's completion/error mechanism can you observe late states.

## 4. Two-Layer Observation in AOP

An aspect tracking asynchronous tasks typically needs **two observation layers with distinct semantics**.

**Layer 1 — invocation boundary:** records the entry point, sanitized inputs, errors thrown before returning, method return time, and the returned asynchronous object if any. This is what a synchronous advice can know with certainty.

**Layer 2 — completion/callback boundary:** observes the callback actually executing or the result of the future/promise/stream; records success, failure, or cancellation, completion time, and correlation context. This layer requires a hook that genuinely represents completion: an error/result callback, completion stage, event-emitter handler, or execution monitor.

~~~text
                       +--------------------+
request / caller ----> | around invocation  | ----> target()
                       +--------------------+            |
                         | sync throw                     +--> throws now -> sync failure
                         | normal return                  |
                         v                                +--> returns CompletionStage
                    invocation ended                                  |
                                                                       v
                                                      completion observer/callback
                                                        | success | error | cancelled
                                                        v
                                                   async outcome recorded
~~~

If the target returns a stage, a common approach is to observe that stage:

~~~java
CompletionStage<T> stage = invokeTarget(); // can still throw immediately here
return stage.whenComplete((value, error) -> {
    // Observe completion of the stage.
    // The observation callback should avoid throwing errors of its own.
});
~~~

Note: `whenComplete` **returns a new stage**; the call above is a design choice affecting the stage returned to the caller. If the observation callback itself throws, the new stage may fail even if the original stage succeeded. If the original stage already failed, the original error normally takes precedence per the `CompletionStage` contract. Therefore, keep observation logic non-throwing, or handle logger/metrics errors internally, and check the API contract before decorating the result.

If you only call `stage.whenComplete(...)` and discard the returned stage, any exception thrown by the observer itself may sit in an unchecked dependent stage that nobody inspects. If you return the decorated stage, you must intentionally preserve completion semantics and understand stage object identity differences. In systems requiring **preserving the exact returned object instance**, you can attach an observer without replacing the return value, paired with an explicit policy for monitoring observer errors.

## 5. Runnable Java 17+ Example: Comparing Three Error Paths

Create **`AspectBoundaryExample.java`**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.function.Supplier;

public class AspectBoundaryExample {
    static <T> T aroundInvocation(String name, Supplier<T> target) {
        System.out.println("BEFORE " + name);
        try {
            T result = target.get();
            System.out.println("RETURN " + name);
            return result;
        } catch (RuntimeException error) {
            System.out.println("SYNC FAIL " + name + ": " + error.getMessage());
            throw error;
        }
    }

    static <T> CompletionStage<T> aroundCompletion(
            String name, Supplier<CompletionStage<T>> target) {
        CompletionStage<T> stage = aroundInvocation(name, target);
        return stage.whenComplete((value, error) -> {
            if (error == null) {
                System.out.println("ASYNC SUCCESS " + name);
            } else {
                System.out.println("ASYNC FAIL " + name + ": " + message(error));
            }
        });
    }

    static String message(Throwable error) {
        while (error instanceof CompletionException && error.getCause() != null) {
            error = error.getCause();
        }
        return error.getMessage();
    }

    public static void main(String[] args) {
        // (1) Error escapes immediately through the wrapped call.
        try {
            aroundInvocation("parse", () -> {
                throw new IllegalArgumentException("invalid input");
            });
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER SYNC: " + error.getMessage());
        }

        // (2) Call returns a stage normally, but the stage fails later.
        CompletableFuture<String> pending = new CompletableFuture<>();
        CompletionStage<String> observed = aroundCompletion("fetch", () -> pending);
        pending.completeExceptionally(new IllegalStateException("timeout"));
        try {
            observed.toCompletableFuture().join();
        } catch (CompletionException error) {
            System.out.println("CALLER ASYNC: " + message(error));
        }

        // (3) Input data succeeds, but the data-handling callback throws an error.
        CompletableFuture<String> event = new CompletableFuture<>();
        CompletableFuture<Void> callbackStage = event.thenAccept(value -> {
            throw new IllegalArgumentException("invalid callback");
        });
        event.complete("event");
        System.out.println("EVENT COMPLETE RETURNED");
        try {
            callbackStage.join();
        } catch (CompletionException error) {
            System.out.println("CALLBACK FAIL: " + message(error));
        }
    }
}
~~~

Compile and run:

~~~bash
javac AspectBoundaryExample.java
java AspectBoundaryExample
~~~

Deterministic output:

~~~text
BEFORE parse
SYNC FAIL parse: invalid input
CALLER SYNC: invalid input
BEFORE fetch
RETURN fetch
ASYNC FAIL fetch: timeout
CALLER ASYNC: timeout
EVENT COMPLETE RETURNED
CALLBACK FAIL: invalid callback
~~~

**Explanation of each case:**

1. `parse` throws `IllegalArgumentException` before `aroundInvocation` returns, so the advice sees **SYNC FAIL** and the caller also catches the error when calling the method.
2. `fetch` returns a pending `CompletableFuture`. The synchronous advice prints **RETURN fetch**, meaning only that the call ended. Afterward, `completeExceptionally` causes the stage to fail and the completion observer prints **ASYNC FAIL fetch**. Only when the caller explicitly calls `join` does `CompletionException` appear at the `join` site.
3. `thenAccept` registers a callback and returns a **dependent stage**. When `event.complete("event")` is called, the callback throws, but `CompletableFuture` records the error into the dependent stage. `complete` returns normally; only `callbackStage.join()` throws `CompletionException`.

The example intentionally calls `complete`/`completeExceptionally` from the same `main` thread so the print order is always deterministic. This proves that **asynchronous completion failure is a result and control-transfer boundary**, not necessarily requiring two threads. In real systems, the observer may run on the stage-completing thread; `"async"` callback variants may run on a separate executor. Do not rely on log ordering across threads without a synchronization relationship.

**Scope of illustration:** `aroundInvocation` and `aroundCompletion` are wrapper functions around calls to explain advice semantics. They are not a full AOP weaving engine. The `message` helper only unwraps `CompletionException` for printing messages; production code should preserve causes, stack traces, and error details as needed.

## 6. Three Ways to Manage Callback Errors

### 6.1 Plain callback APIs: take responsibility where the callback is actually invoked

~~~java
static void dispatch(Runnable callback) {
    try {
        callback.run();
    } catch (RuntimeException failure) {
        // Record at the callback execution boundary.
        System.err.println("Callback failed: " + failure);
        // Subsequent policy depends on protocol: report, retry, or forward error.
    }
}
~~~

If `dispatch` runs after a registration call, advice around **the registration call** does not own this `catch`. For library-invoked callbacks, API users must read the protocol carefully regarding exception handlers, completion/error callbacks, and how context is attached per event.

### 6.2 `CompletionStage`: observing dependent chains

- **`whenComplete`**: observes both value/error; normally preserves the previous result if the observer does not throw. Suitable for telemetry, though avoid side effects that can fail.
- **`handle`**: receives both value/error and **transforms** them into a new result; suitable when there is an explicit recovery or error-translation policy.
- **`exceptionally`**: handles only the failure branch, typically supplying a fallback value; if used in an aspect merely to log while accidentally returning a fallback, it **alters error semantics**.
- **`thenApply`/`thenAccept`**: executes processing when the preceding stage succeeds; errors thrown inside the handler fail the dependent stage.
- **`join`/`get`**: retrieves the result in a way that can block the thread if incomplete; `join` can throw `CompletionException`, `get` can throw `ExecutionException` (and `InterruptedException`). This is a caller observation point; **do not block threads just so an aspect can fetch the result**.

Example of **observation** vs. **recovery**:

~~~java
CompletionStage<String> observed = work.whenComplete((value, error) -> {
    recordOutcome(error); // observer must not throw errors
});

CompletionStage<String> recovered = work.exceptionally(error -> {
    return "fallback"; // intentionally turns a failed result into success
});
~~~

These two lines serve different purposes. Turning an error into a fallback must be a business decision, not a side effect of a monitoring advice.

### 6.3 Events, streams, background tasks, and fire-and-forget

A method returning `void` after enqueuing work has no "result future" for an aspect to inspect. You must actively place observation points where actual execution happens: error callbacks, subscriber errors, task supervisors, queue consumers, or appropriate executor hooks. If a callback can fire multiple times, the **first callback invocation** cannot be treated as task completion; a concrete complete/error/cancel contract must be defined. Callbacks can run concurrently, so tracking counters and state must be concurrency-safe.

## 7. Advanced Edge Cases Easily Misunderstood

**A callback may run immediately during registration.** A stage already completed before `whenComplete` is called can trigger the callback immediately upon registration. Therefore, do not assume "the callback always runs after the next line of code." If the callback throws an error, `CompletionStage` may still route that error into the dependent stage rather than throwing out of the registration call; behavior depends on the contract.

**A callback error is not always the original work's error.** If `work` succeeded but `thenAccept` throws, `work` may remain in a success state while the dependent stage fails. The aspect must clearly know whether it is observing **the original stage, an intermediate stage, or the whole pipeline** to avoid mislabeling outcomes.

**Instrumentation errors are errors too.** Logging, tracing, or metrics logic can throw `RuntimeException`. In synchronous advice, that exception can replace the target's error/semantics; in an asynchronous observer, it can cause the dependent stage to fail. Handle internal errors according to monitoring policy, minimize side effects, and never inadvertently swallow business errors.

**Do not lose the original error type.** `CompletionException` and `ExecutionException` are typically wrappers. When classifying/recording, inspect the `cause`; when propagating to the caller, prefer preserving the API contract and cause chain. With proxy/reflective invocation mechanisms, errors may also be wrapped by reflection; determine which layer is catching and unwrap intentionally.

**Cancellation can be a distinct state.** A cancelled future may be represented by `CancellationException` or a `"cancelled"` outcome; do not automatically count every cancellation as a business failure. If the system supports cancellation, separately record the reason, timing, and cancellation semantics.

**Context is not uniform across threads.** Information stored in a `ThreadLocal` of the initial calling advice is not guaranteed to exist on another executor/callback thread. Propagate correlation ID/trace context using a proper propagation mechanism, setting up and cleaning up context around callback execution to avoid leaking data to subsequent tasks.

**Invocation latency and completion latency are different.** Capture timestamps before invocation, after returning the stage, and when the stage completes. Record two separate metrics: invocation latency and end-to-end completion latency. If you measure only up to return, slow or subsequently failing tasks may still be reported as "fast success."

**Races can occur.** A task can complete before the caller receives the stage. When attaching an observer to an already-completed stage, the observer may run immediately; in multithreaded code, the order of BEFORE/RETURN/completion logs must be analyzed via actual happens-before and API synchronization guarantees, not guesses about CPU scheduling.

## 8. How to Design Error-Handling Aspects at the Right Boundary

1. **Define the join point and expected outcome.** Is the advice observing a method, a callback invocation, a stage, or an entire lifecycle? Explicitly declare which events count as success, failure, and cancellation.
2. **Observe immediately thrown errors.** Use `catch` at the target invocation layer to record pre-return exceptions while preserving rethrow behavior.
3. **Inspect the return type and contract.** If returning `CompletionStage`, you can attach a completion observer; if registering callbacks or fire-and-forget, hook where callbacks/tasks are invoked. Do not treat the method name `"async"` as sole evidence.
4. **Do not conflate states.** Returning an incomplete stage successfully differs from the task succeeding; the original stage succeeding while a callback fails differs from the original work failing.
5. **Protect observation logic.** Do not let telemetry errors alter business outcomes; do not block with `join`/`get` inside advice just to obtain an outcome; preserve cancellation and cause chains when needed.
6. **Propagate context across boundaries.** Attach the correlation ID at entry and restore it at callback/completion to link both log layers.
7. **Test independent cases.** Target throws synchronously; target returns a pending stage then fails; callback throws while processing result; callback runs immediately; observer itself fails; cancellation; two completions occurring close together.

Quick decision table:

| What needs to be observed | Appropriate advice/hook point | Mistake to avoid |
| --- | --- | --- |
| Call throws error before returning | Around/after-throwing of the call | Treating all subsequent exceptions as synchronous errors |
| Call returns future normally | After-returning of the call | Logging "business succeeded" at return time |
| Future fails/completes/cancels | Completion observer of the future | Blocking the entire pipeline waiting for results |
| Callback throws error when invoked | Callback execution boundary or dependent stage | Catching only around the `register` call |
| Callback error handled by framework/runtime | Error channel/handler per API contract | Assuming exceptions always reach the original caller |

## 9. Self-Check

**Question 1.** An advice prints `"RETURN"` upon receiving a `CompletableFuture`, and 200 ms later the future completes exceptionally. Is the advice wrong?

**Answer:** `"RETURN"` is accurate if it describes **that the call returned**; it is wrong if interpreted as **the business operation completed successfully**. A completion hook is needed to record late failures.

**Question 2.** When registering a callback inside a `try/catch`, why can errors inside the callback still miss the `catch`?

**Answer:** `try/catch` only applies to exceptions propagating through the currently executing call stack. If the callback is invoked after the registration operation returns, the original stack has ended; the error belongs to the new stack and handling mechanism. If the callback runs directly on the registration stack and errors are not intercepted, `catch` can still catch it.

**Question 3.** The original `CompletableFuture` completes successfully, but `thenAccept` throws an error. Where does the error belong?

**Answer:** The error belongs to the **dependent stage** created by `thenAccept`. It does not necessarily turn the original stage into failed. You must observe the exact stage the caller uses as the final result.

**Question 4.** Why shouldn't you use `exceptionally` with a fallback value just for an aspect to log errors?

**Answer:** Because `exceptionally` can turn a failure into a success, unintentionally changing the contract. Use an appropriate observer, handle observer errors separately, and leave business results intact.

## Knowledge Summary

A **synchronous exception** can escape through the same call stack that the advice wraps. **Errors inside a callback** follow the callback's timing and execution mechanism; they may propagate synchronously if the callback is invoked immediately, be stored in a dependent future, or be handled by a separate error channel. When designing AOP, always separate **call completion** from **activity completion**, and place monitoring points at the exact boundary that owns the results and errors.