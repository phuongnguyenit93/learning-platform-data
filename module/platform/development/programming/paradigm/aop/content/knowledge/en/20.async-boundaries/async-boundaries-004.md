# Preserving and Restoring Observation Context in Asynchronous Processing (AOP)

## 1. Objectives and Scope

When a call observed by **Aspect-Oriented Programming (AOP)** hands off work to another thread or task, information used to correlate logs, traces, and metrics is easily lost, misused, or kept alive too long. This lesson presents how to **capture, propagate, install, restore, and finish** observation context across asynchronous boundaries.

After this lesson, you can:

- Explain why advice wrapping a call does not automatically wrap the entire asynchronous runtime duration.
- Propagate context properly across executors, tasks, and callbacks; avoid mixing context between requests sharing a thread.
- Distinguish **restoring thread-local state** from **finishing a span or observation**.
- Design advice that records outcomes when the task *actually completes*, including errors and cancellations.
- Verify correctness and evaluate performance and security risks of context propagation.

This covers AOP at a general conceptual and technical level. Examples run on Java 17 using JDK dynamic proxies as the interception mechanism; the model applies similarly to other weaving/interception styles that support corresponding join points.

## 2. What Is Observation Context?

**Observation context** is the set of data accompanying a unit of work so that observability signals can be correlated. A context typically contains:

| Component | Role |
|---|---|
| Trace ID | Links spans belonging to the same processing journey |
| Span ID and parent span ID | Represents parent–child relationships between steps |
| Correlation/request ID | Connects related log lines or events |
| Baggage/propagated attributes | Carries selected necessary information across boundaries in a controlled way |
| Sampling state and trace flags | Supports observability collection decisions |

**Context** differs from a **span**: context carries the identity and relationships needed to continue work; a span is a record of an activity with start/end times, status, attributes, and events. A span can finish while a snapshot of the context still exists elsewhere; holding a snapshot does not mean the span is still running.

**Context** also differs from where it is stored. A `ThreadLocal` or MDC-style logging context is merely a way to place data on the *current thread*; it does not automatically send data to another thread. In distributed systems, propagation commonly uses protocol fields such as `traceparent` and `tracestate` per W3C Trace Context; that is a network boundary, distinct from handing off a task within the same JVM.

You should not by default carry entire request objects, personal data, tokens, or access credentials. Data serving observability should be minimal, immutable where possible, and governed by a clear lifecycle policy.

## 3. Why Is Synchronous Advice Not Enough?

Consider a method:

```java
CompletableFuture<Result> loadAsync(String id);
```

A typical `around advice` performs:

1. Record the start timestamp.
2. Call `proceed()` (or the target method through an interceptor).
3. Immediately receive an **incomplete** `CompletableFuture<Result>`.
4. Run `finally` and return the future.
5. Later, on another thread, the task succeeds or fails.

If you close the span at step 4, the measurement reflects **scheduling/future-return time**, not **task completion time**. If you only put the trace ID into `ThreadLocal` before step 2, step 5 on a worker thread is not guaranteed to see that trace ID. Two independent problems must be solved:

- **Context propagation problem:** does the work beyond the boundary have the right parent trace/span?
- **Observation lifecycle problem:** does the activity end when the future is returned or when the future completes?

Timeline:

```text
Calling thread: [advice opens] -- [proceed -> return future] -- [advice returns] ---- ...
                                              |
Executor:                                     +--> [task runs] --> [complete]
Callback:                                                         +--> [record/end]
```

In a synchronous call, `finally` can usually finish the observation. In a call returning an asynchronous result, the advice must attach an appropriate completion mechanism while still clearing the context installed on the calling thread as soon as it leaves the invocation.

## 4. Invariant Rule: capture → install → execute → restore

At every asynchronous boundary, execute four steps:

1. **Capture:** snapshot the work's context *at task registration/submission time*, before leaving the calling thread. An immutable snapshot is generally safer than a reference to a mutable state object.
2. **Install:** on the execution thread, save the context currently present on that thread and install the snapshot for the task's execution scope.
3. **Execute:** run the work, emit logs, create child spans, or collect events under the newly installed context.
4. **Restore:** in `finally`, return the previous context to its exact prior state; if there was none previously, clear the thread's value.

Key invariant:

> After a task or callback finishes (successfully or by throwing an error), the execution thread must have the **exact context it had before install**.

Therefore, **restore does not mean always calling `remove`**: with nested scopes, unconditionally clearing loses the outer context. Conversely, calling `set` without restoring leaks request A's context into request B on the same thread pool worker.

For a thread accepting multiple tasks, each submission must have **its own snapshot**. Capturing once when creating an executor and reusing it forever causes all subsequent tasks to receive the same stale context.

## 5. Complete Java 17 Example: AOP Proxy and Context-Propagating Executor

The following example uses:

- `Context`: immutable observation value (trace ID, span ID).
- `install(...)`/`Scope`: save–install–restore context, even when errors occur.
- `contextAware(...)`: `Executor` decorator capturing context on submit and reinstalling it when the worker runs.
- `traced(...)`: dynamic proxy interceptor. It installs a child context on method invocation and uses `whenComplete` to record **when the future completes**.

Save verbatim to **`AsyncObservationDemo.java`**:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

public class AsyncObservationDemo {
    record Context(String traceId, String spanId) {}

    private static final ThreadLocal<Context> CURRENT = new ThreadLocal<>();

    @FunctionalInterface
    interface Scope extends AutoCloseable {
        @Override void close();
    }

    static Scope install(Context next) {
        Context previous = CURRENT.get();
        if (next == null) CURRENT.remove();
        else CURRENT.set(next);
        return () -> {
            if (previous == null) CURRENT.remove();
            else CURRENT.set(previous);
        };
    }

    static Executor contextAware(Executor delegate) {
        return command -> {
            Context captured = CURRENT.get(); // capture at submit time
            delegate.execute(() -> {
                try (Scope ignored = install(captured)) {
                    command.run();
                }
            });
        };
    }

    interface Job {
        CompletableFuture<String> execute(String text);
    }

    static final class JobImpl implements Job {
        private final Executor executor;

        JobImpl(Executor executor) { this.executor = executor; }

        @Override
        public CompletableFuture<String> execute(String text) {
            return CompletableFuture.supplyAsync(() -> {
                Context context = CURRENT.get();
                String trace = context == null ? "missing" : context.traceId();
                return text.toUpperCase(Locale.ROOT) + " | " + trace;
            }, executor);
        }
    }

    static Job traced(Job target, AtomicReference<String> completed) {
        return (Job) Proxy.newProxyInstance(
            Job.class.getClassLoader(),
            new Class<?>[] { Job.class },
            (proxy, method, args) -> {
                Context parent = CURRENT.get();
                Context child = new Context(
                    parent == null ? "new-trace" : parent.traceId(), "work-1");
                try (Scope ignored = install(child)) {
                    final CompletableFuture<?> future;
                    try {
                        future = (CompletableFuture<?>) method.invoke(target, args);
                    } catch (InvocationTargetException ex) {
                        completed.set("complete | " + CURRENT.get().traceId() + " | error");
                        throw ex.getCause();
                    }
                    return future.whenComplete((value, error) -> {
                        try (Scope completionScope = install(child)) {
                            completed.set("complete | " + CURRENT.get().traceId()
                                    + " | " + (error == null ? "ok" : "error"));
                        }
                    });
                }
            });
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(1);
        try {
            AtomicReference<String> completed = new AtomicReference<>();
            Job service = traced(new JobImpl(contextAware(pool)), completed);
            try (Scope requestScope = install(new Context("trace-42", "request-1"))) {
                System.out.println(service.execute("hello").join());
                System.out.println(completed.get());
                System.out.println(CURRENT.get().spanId());
            }
            System.out.println(CURRENT.get() == null);
        } finally {
            pool.shutdown();
        }
    }
}
```

Compile and run:

```bash
javac --release 17 AsyncObservationDemo.java
java AsyncObservationDemo
```

Expected output:

```text
HELLO | trace-42
complete | trace-42 | ok
request-1
true
```

Interpretation:

- `trace-42` is captured in `contextAware` when `supplyAsync` submits the work, so the worker reads the right trace ID.
- When `traced` exits `proceed` and returns the future, the calling thread's scope returns to `request-1`; it does not leave `work-1` hanging on the calling thread while waiting.
- The `whenComplete` callback reinstalls the activity's context to record the outcome and then restores whatever value was originally on the callback thread.
- `join()` waits for the future *already attached with the completion callback*, so the `complete ...` line has been recorded before printing.
- After closing `requestScope`, `main`'s `CURRENT` holds no data (`true`).

**Intentional limitations of the demo:** `work-1` and `new-trace` are fixed IDs for readability; in practice you must generate appropriate, unique IDs. `AtomicReference` simulates a status recorder rather than a real tracing system; a general-purpose interceptor must handle multiple method signatures, `Object` methods, return types other than `CompletableFuture`, errors in observation recording, and cancellation policies. This example illustrates one method of the `Job` interface, not a production AOP framework.

## 6. Covering Common Asynchronous Boundaries

### 6.1. Executor, Runnable, and Callable

For `Executor.execute(Runnable)`, the wrapper in the example is an appropriate insertion point: capture at task submission, install at execution, restore upon completion. For `ExecutorService.submit(Callable<T>)`, the principle is identical, except the wrapper must return the result and rethrow exceptions from `call()`:

```java
// Illustrative snippet placed inside a class that already has CURRENT, Context, and Scope.
static <T> java.util.concurrent.Callable<T> wrap(
        java.util.concurrent.Callable<T> task) {
    Context captured = CURRENT.get();
    return () -> {
        try (Scope ignored = install(captured)) {
            return task.call();
        }
    };
}
```

Note: do not wrap only the `submit` call on the calling thread; what needs wrapping is **the task body** that will run on the receiving thread. When a task spawns child tasks, each child task must capture the context of where it was spawned.

### 6.2. CompletableFuture and Callback Chains

A chain consisting of `supplyAsync`, `thenApply`, `thenCompose`, `handle`, and `whenComplete` can cross multiple boundaries:

- *Async* methods with an explicit executor can use a decorated executor. Omitting the executor usually causes execution on the default execution mechanism; do not assume a context is installed there.
- Callbacks **without the Async suffix** may run on the thread completing the previous stage or immediately on the registering thread if the stage is already completed. You cannot deduce the callback thread from the method name alone.
- If you need to ensure a callback receives the context **at registration time**, capture and wrap **the callback itself**. This differs from wrapping only the executor, because the actual submitter may be a completing thread with a different context.

Example callback wrapper function sharing the demo class's components:

```java
static <T, R> java.util.function.Function<T, R> wrap(
        java.util.function.Function<T, R> callback) {
    Context captured = CURRENT.get(); // callback registration time
    return value -> {
        try (Scope ignored = install(captured)) {
            return callback.apply(value);
        }
    };
}

// Usage example inside a scoped context:
// CompletableFuture<String> normalized =
//     source.thenApply(wrap(value -> value.trim()));
```

If the callback returns another `CompletionStage` (e.g., `thenCompose`), installing context during callback invocation **does not guarantee** propagation into deeper work inside the new stage. The boundaries used by that stage must still have their own propagation mechanisms.

### 6.3. Queues, Event Loops, and Schedulers

With queues, enqueue and dequeue can happen on two different threads. Capture context into an envelope holding the task/message at enqueue time, install it around the handler on dequeue, and then restore. Periodic tasks need a separate policy: inherit the context at schedule registration time or start a new trace on each trigger? Do not blindly carry the initial request's trace into a job repeating for hours.

In an event loop, the duration a scope is held must be short and tightly bound to the actually executing segment. Do not keep a request's `ThreadLocal` across an assumed `await` operation; when an event loop multiplexes multiple requests, one request's data can bleed into another.

### 6.4. Across Networks and Processes

In-JVM context propagation does not automatically generate network headers. On the sender side, serialize permitted propagation fields; on the receiver side, parse and validate them, construct an appropriate local context, and run the handler inside a scope. Trace IDs and span relationships can continue across processes, but **security/authorization context must not be trusted merely because it appears in trace headers**. Limit the size, format, and trust level of external baggage.

## 7. Designing Advice Along the Asynchronous Lifecycle

An observing around advice typically has two distinct scopes:

**Context installation scope on the calling thread:** starts before calling the target method and closes in `finally`/try-with-resources, regardless of whether the method returns synchronously, returns a future, or throws immediately.

**Observation/span lifecycle:** starts when intercepting the call; for operations returning an asynchronous result, ends when the corresponding completion signals success, error, or cancellation per the return type's contract.

A conceptual skeleton:

```text
around(joinPoint):
    parent = currentContext()
    span = startChildObservation(parent)
    try with install(span.context):
        try:
            result = proceed()
        catch immediateError:
            recordFailureAndEnd(span, immediateError)
            throw immediateError

        if result is supportedAsyncHandle:
            return observeCompletion(result, span)  // callback finishes the span
        else:
            recordSuccessAndEnd(span)
            return result
    finally:
        restoreCallerThreadContext()
```

This is **pseudocode**, not complete Java. In a real implementation, avoid ending twice when completion, cancellation, and timeout callbacks race. A span finisher should be guarded by a once-only completion flag (e.g., `AtomicBoolean.compareAndSet(false, true)`) if multiple paths can call `end`.

**Return type considerations:** attaching `whenComplete` produces a *new* stage; if the contract requires the exact original future instance, attaching the observation may have to work differently. For `CompletionStage`, never assume every implementation can be cast to `CompletableFuture`. For lazy publishers/streams, the method call time may only construct a pipeline description: observation must follow **subscription, signals, termination, and cancel**, per contract, rather than closing when the publisher is returned.

**Errors and cancellation:** distinguish three cases: (1) `proceed` throws immediately, (2) the future completes exceptionally, (3) the future is cancelled. In `CompletableFuture`, cancellation is represented as exceptional completion with `CancellationException`; the callback should classify cancelled state distinctly if observability tools require a separate label. `whenComplete` may encounter `CompletionException` wrapper layers, so unwrap only when the contract is understood and always retain the cause for diagnostics.

**Errors in the interceptor itself:** errors while exporting logs/metrics/traces must not turn a succeeding business computation into an unintended failure. Choose an explicit policy (isolate telemetry errors, report on a separate diagnostic channel, and do not mask the original error); always restore context, even if the recorder throws.

## 8. Common Mistakes and How to Recognize Them

| Symptom | Typical cause | Fix |
|---|---|---|
| Worker logs lack trace ID | `ThreadLocal` set only on the calling thread | Capture at submit/registration and reinstall around task or callback |
| Request B carries A's trace ID | Context not restored/cleared on reused worker thread | Save previous context, restore in `finally` |
| Span ends too early | Advice measures up to future return | Observe completion of the async operation |
| Span never ends | Only listening for success, ignoring exceptional/cancel | Attach handlers for all relevant terminal states |
| Callback reads wrong parent span | Only wrapped executor; snapshot taken on completing thread | Capture context at callback registration time if that is the desired semantics |
| Outer scope vanishes after nested callback | Always calling `remove()` when closing scope | Restore the value saved before `install` |
| Significant memory/cost growth | Capturing large request objects, attaching too many attributes | Minimal, immutable snapshots; bound cardinality and baggage |
| Internal methods not observed | A proxy mechanism only intercepts calls passing **through the proxy** | Clarify join point scope, internal call paths, and weaving capabilities |

`InheritableThreadLocal` is not a universal solution for thread pools: it inherits state when **creating a thread**, does not reflect per-submission context, and can retain stale data indefinitely. Do not rely on implicit inheritance instead of controlled propagation. Even with virtual threads, you still must handle context where tasks are created and across all callbacks/handoffs; differences in threading models do not solve span lifecycle by themselves.

## 9. Testing Observation Behavior

Test using scenarios capable of catching context bugs rather than checking only business output:

1. **Reused worker thread:** use a single-thread pool, sequentially process requests A and B with different traces; B must never see A's trace.
2. **Failing task:** body throws an exception; verify the original exception is still returned, completion is recorded as an error, and worker context is restored.
3. **Immediately completed callback:** stage already completed before registering callback; callback may run immediately on the registering thread but must see the right snapshot.
4. **Nested scopes:** install parent then child; closing child must revert to parent, closing parent must revert to initial state.
5. **Fan-out/fan-in:** one call spawns multiple parallel branches; all branches share the trace but have distinct span IDs; each branch completes independently without interfering with others.
6. **Cancellation and timeout:** confirm the span/observation has the contract-defined status and is never ended twice.
7. **No initial context:** task does not accidentally inherit data from the worker; policy on creating a root trace vs. no trace must be explicit.
8. **Telemetry failure:** simulate the recorder throwing an error; context is still cleaned up, and business result follows the chosen policy.

In tests with concurrency, use `CountDownLatch` or barriers to control execution order, avoiding `Thread.sleep` as reliable proof. Assert trace ID/span ID and scope state directly at each checkpoint rather than inferring solely from log positions.

## 10. Performance and Design Decisions

Propagation incurs costs for capturing, wrapper allocation, install/restore, and recording operations. For very small tasks, this overhead can be noticeable; measure with realistic workloads before optimizing. Do not propagate every attribute and do not spawn child spans for every trivial transformation: choose granularity based on diagnostic value.

Clarify **which boundaries instrumentation owns**: wrapping at the executor, at callback registration APIs, at message handlers, or coordinating across multiple points. Wrapping the same boundary twice can create redundant scopes or duplicate spans; conversely, wrapping only the initial method call misses downstream continuations.

A good policy clearly answers:

- Is the snapshot taken at **call**, **submit**, **callback registration**, or **subscription** time?
- Does the span represent queue time plus execution, execution only, or full end-to-end outcome?
- When a parent span ends while a child is still running, how is the relationship represented?
- Who owns ending the observation, and how is exactly-once completion guaranteed?
- Which context crosses the network and which attributes must be stripped due to sensitivity or high cardinality?

## 11. Takeaways

**AOP observing a call is not synonymous with observing the whole asynchronous job.** To make traces and logs trustworthy, you must propagate a snapshot across the proper execution boundaries; to prevent context leaks, restore each thread's prior state in `finally`; to measure the lifecycle accurately, wait for the appropriate completion signal and record success, error, or cancellation. The three operations—**propagate, restore, finish**—complement each other, and none can replace the others.