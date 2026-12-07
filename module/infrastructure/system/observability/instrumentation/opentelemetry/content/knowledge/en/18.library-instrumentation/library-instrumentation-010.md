# Preserving Library Results, Exceptions, Cancellation, and Behavior

Instrumenting a Java library must add observability data without altering the contract callers rely on. Library users expect identical API signatures, identical return values, identical exception types and instances, identical timeout/cancellation rules, callback ordering, and synchronous or asynchronous characteristics. If instrumentation accidentally alters any of these behaviors, an observability bug becomes a business bug.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, custom instrumentation is typically used when the Java Agent does not yet support a library or a specific operation. The core principle is that **instrumentation must observe the library's behavior, not become a component that alters its semantics**. Create spans around appropriate boundaries, record outcomes and errors, and return control to the library in its original manner.

## 1. Behavioral Contracts to Preserve

A library API is not defined solely by method names and return types. Callers also rely on behavioral properties:

- Return values, including `null`, object identity, and boundary values.
- Exception types, checked/unchecked status, causes, and thrown instances.
- When exceptions surface: immediately during the call or later via Future/callback.
- Cancellation mechanics, return value of `cancel`, and `isCancelled`/`isDone` states.
- Timeouts and `InterruptedException` handling.
- Blocking vs. non-blocking behavior; which thread runs callbacks.
- Callback ordering, invocation count, and reentrancy behavior.
- Backpressure, demand, and signal ordering in reactive/stream APIs.
- Ownership and lifecycle of streams, iterators, connections, or resources.
- Laziness, side effects, and evaluation order.

Instrumentation may add spans, events, or attributes. It must never unilaterally alter any of the properties above.

## 2. Wrappers Must Be Transparent to the Caller

An instrumentation wrapper usually sits around the library call:

~~~mermaid
flowchart LR
    A["Caller"] --> B["Instrumentation wrapper"]
    B --> C["Library operation"]
    C --> D["Original result / exception"]
    D --> B
    B --> E["Record telemetry"]
    B --> F["Return same result or rethrow"]
    F --> A
~~~

The wrapper accepts inputs, invokes the operation exactly once, observes the result or exception, then returns the result or rethrows the exception. It does not retry, alter parameters, transform return values, or swallow errors.

Questions to answer before writing a wrapper:

1. Can the method return `null`?
2. Does the method throw checked exceptions?
3. Do callers depend on the object identity of the return value?
4. Can the method return a Future/CompletionStage/Publisher or lazy stream?
5. Is cancellation a normal API outcome?
6. Can the method be invoked reentrantly or concurrently?
7. Does the Java Agent already have instrumentation for the same method?

If the original contract is unclear, read the API documentation or test the library's behavior before adding instrumentation.

## 3. Instrumenting Synchronous Calls Without Changing Results

For synchronous methods returning a value, `Callable` can serve as an internal abstraction to preserve both the result and checked exceptions.

~~~java
<T> T instrument(
        Tracer tracer,
        String spanName,
        Callable<T> operation) throws Exception {

    Span span = tracer.spanBuilder(spanName)
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        return operation.call();
    } catch (Exception | Error failure) {
        span.recordException(failure);
        span.setStatus(StatusCode.ERROR);
        throw failure;
    } finally {
        span.end();
    }
}
~~~

Example calling the wrapper:

~~~java
Order order = instrument(
    tracer,
    "orders.load",
    () -> orderLibrary.load(orderId)
);
~~~

This preserves the operation's return value. If the operation throws an exception, the wrapper records it and rethrows the exact exception object; it does not convert checked exceptions into `RuntimeException` and does not wrap them in a new exception.

In production code, ensure internal instrumentation failures never obscure the library's result or exception. Exporters should run asynchronously through the SDK; never perform synchronous network exports inside a wrapper. If an instrumentation hook can throw runtime errors, isolate them on a best-effort basis and preserve the library's original error.

## 4. Do Not Change Exception Type or Identity

This is a common mistake when writing instrumentation:

~~~java
try {
    return library.execute(request);
} catch (Exception exception) {
    span.recordException(exception);
    throw new RuntimeException(exception);
}
~~~

The snippet above changes the exception received by the caller. A caller catching a specific exception type will no longer catch the error once the wrapper replaces it with `RuntimeException`.

The right approach is to record and rethrow the same exception:

~~~java
try {
    return library.execute(request);
} catch (IOException failure) {
    span.recordException(failure);
    span.setStatus(StatusCode.ERROR);
    throw failure;
}
~~~

Rules:

- Preserve the exception class.
- Preserve the exception instance when the contract allows rethrowing the same instance.
- Preserve causes and suppressed exceptions.
- Do not turn checked exceptions into unchecked exceptions.
- Do not replace an exception with a telemetry error.
- Do not retry after an exception unless the library itself defines those retry semantics.
- Do not record the same exception repeatedly across every wrapper layer if doing so creates trace noise.

With a generic wrapper using `Callable`, catching `Exception` and `Error` and rethrowing the same variable preserves the exact thrown object. Never catch `Throwable` and swallow it; `Error` types like `OutOfMemoryError` or `LinkageError` are not business errors for instrumentation to suppress.

## 5. Span Lifecycle and Scope Lifecycle Are Two Different Things

A span describes the duration of an operation. A Scope defines which Context is currently active on the executing thread. A Scope should typically stay open only while synchronous code is running; a span can live longer if the operation completes asynchronously.

~~~java
Span span = tracer.spanBuilder("cache.refresh").startSpan();

try (Scope scope = span.makeCurrent()) {
    cache.refresh(key);
} finally {
    span.end();
}
~~~

In the synchronous example, the operation finishes before the method returns, so both Scope and span close at the end of the call.

Do not hold a Scope open across thread boundaries or until a Future finishes. Scope represents the active thread's context state; holding it too long can cause unrelated logs or spans to pick up the wrong context. For async operations, capture the Context containing the span and activate it inside completion callbacks.

## 6. Do Not Alter Blocking, Threading, or Execution Order

Instrumentation should not:

- Spawn new threads solely to invoke the library method.
- Offload calls from the caller thread onto a different executor.
- Block waiting for a Future if the original API returns the Future immediately.
- Add `synchronized` blocks or locks around the method.
- Introduce sleeps, polling, or retries.
- Change callbacks from synchronous to asynchronous or vice versa.
- Alter callback invocation ordering.
- Invoke callbacks more than once.
- Hold locks while exporting telemetry.
- Call logging APIs that could re-enter the very library being instrumented.

A wrapper adding threads or blocking alters latency, thread affinity, transaction contexts, thread-local state, and processing order. To measure duration, rely on SDK timestamps/span duration; do not invent custom measurement logic that changes the execution path.

## 7. Instrumenting Methods Returning CompletionStage

For APIs returning `CompletionStage` or `CompletableFuture`, the method typically returns before the operation truly completes. The span must start before the library call and end when the stage reaches a terminal state.

An illustrative approach:

~~~java
<T> CompletionStage<T> instrumentAsync(
        Tracer tracer,
        String spanName,
        Supplier<CompletionStage<T>> operation) {

    Span span = tracer.spanBuilder(spanName).startSpan();
    Context spanContext = Context.current().with(span);

    CompletionStage<T> stage;
    try (Scope scope = span.makeCurrent()) {
        stage = operation.get();
    } catch (RuntimeException | Error failure) {
        span.recordException(failure);
        span.setStatus(StatusCode.ERROR);
        span.end();
        throw failure;
    }

    if (stage == null) {
        span.end();
        return null;
    }

    try {
        stage.whenComplete(
            spanContext.wrapBiConsumer((value, failure) -> {
                try {
                    if (failure != null) {
                        if (failure instanceof CancellationException) {
                            span.addEvent("operation.cancelled");
                        } else {
                            span.recordException(failure);
                            span.setStatus(StatusCode.ERROR);
                        }
                    }
                } finally {
                    span.end();
                }
            })
        );
    } catch (RuntimeException instrumentationFailure) {
        // Do not alter the stage or result received by the caller.
        span.end();
    }

    return stage;
}
~~~

This is an illustrative pattern; adapt it to your OpenTelemetry API version and actual `CompletionStage` semantics. Crucially, return the exact original stage. `whenComplete` creates a dependent stage; the wrapper must not return that dependent stage because doing so can alter object identity, cancellation propagation, or other semantics the caller relies on.

Never call `get()` or `join()` to wait for a stage just to end the span. Doing so turns a non-blocking API into a blocking one and can deadlock if callbacks require the current thread.

## 8. Cancellation Is an Outcome to Preserve

Cancellation can be a normal part of a library's contract. For example, callers cancel requests on client disconnect, timeout, or when results are no longer needed.

Instrumentation must:

- Never invoke `cancel` unless the caller requests it.
- Never convert `CancellationException` into a different exception.
- Never turn cancellation into success.
- Never automatically mark every cancellation as a system error.
- Record cancellation as an event or distinct outcome where appropriate.
- End the span when the operation actually transitions to a terminal state.
- Preserve the boolean return value of `Future.cancel(mayInterruptIfRunning)`.

With `CompletableFuture`, completion callbacks may receive `CancellationException`. Distinguish cancellation from ordinary execution failures. Whether to set span status `ERROR` depends on operation semantics and telemetry policy; do not default to treating every cancellation as an error.

## 9. Do Not Alter the Future Contract

`Future` exposes behaviors such as `get`, `get(timeout)`, `cancel`, `isCancelled`, and `isDone`. Instrumentation must neither wait for results nor change how callers control the `Future`.

If you must wrap a `Future` to observe cancellation, the wrapper must delegate faithfully:

| Method | Behavior to Preserve |
|---|---|
| `get()` | Preserve blocking and exception semantics of the delegate |
| `get(timeout, unit)` | Preserve timeout, `TimeUnit`, and exception semantics |
| `cancel(boolean)` | Return exact boolean from delegate and forward parameter unchanged |
| `isCancelled()` | Return exact delegate state |
| `isDone()` | Return exact delegate state |

However, a `Future` wrapper creates a new object and can change identity, concrete type, equality, or implementation-dependent behavior. Only wrap when the API allows it and you have tested those properties. Otherwise, instrument at the task execution boundary or use a library-supported hook.

## 10. Timeouts and Interruption

Timeouts can surface in various ways: a method throwing `TimeoutException`, `Future.get(timeout)` throwing `TimeoutException`, an HTTP client returning a timeout response, or the library cancelling the operation itself.

Instrumentation must record the timeout at the layer where it occurs. Do not impose new timeouts not present in the library. Do not modify caller-supplied timeouts. Do not extend wait times just for telemetry.

If catching `InterruptedException` to record it before rethrowing, preserve interrupt semantics. If code does not rethrow `InterruptedException` and handles it instead, restore the interrupt flag according to the API contract.

~~~java
try {
    return library.awaitResult(timeout, unit);
} catch (InterruptedException failure) {
    span.addEvent("operation.interrupted");
    Thread.currentThread().interrupt();
    throw failure;
} catch (TimeoutException failure) {
    span.recordException(failure);
    span.setStatus(StatusCode.ERROR);
    throw failure;
}
~~~

This example assumes the method declares both exceptions and restoring the interrupt flag fits the library's contract. Do not restore the flag mechanically if the original API has its own interruption rules; always preserve what callers expect.

## 11. Callback APIs and Callback Identity

Some libraries accept callbacks such as `Listener`, `Handler`, `CompletionHandler`, or `Consumer`. Creating spans around callbacks may require wrapping the callback. Because wrapping can change callback identity and concrete type, treat it as a risky modification.

When wrapping is unavoidable:

- Forward every method required by the interface.
- Invoke the original callback the exact same number of times and in the same order.
- Pass arguments unchanged and preserve `null`.
- Preserve exceptions thrown by callbacks per contract.
- Never invoke callbacks during registration or cancellation.
- Never change which thread invokes the callback.
- Never retain callbacks longer than necessary.
- Consider `equals`/`hashCode`/`toString` if the library uses callbacks as map/set keys.

Prefer official library extension points or instrumentation hooks if available. If callback identity is part of the contract, do not wrap callbacks at the public API layer; instrument at the internal execution point or use a Java Agent extension.

## 12. Reactive Publishers: Preserve Backpressure and Signals

With Reactor, RxJava, or Reactive Streams, a method can return a `Publisher` before work begins. Execution usually starts only when a subscriber subscribes.

Instrumentation must respect the lifecycle:

- Create a span per subscription when each subscription represents an execution.
- Never subscribe internally just to measure timing.
- Never request extra elements beyond the subscriber's demand.
- Never buffer or drop elements.
- Never reorder `onNext`, `onError`, and `onComplete`.
- Forward `cancel` exactly once.
- Preserve error signals and error objects.
- Never alter schedulers or threads.
- Activate the appropriate Context when callbacks process signals.

Do not create a single span when the `Publisher` is constructed and end it right as the method returns; that measures pipeline assembly rather than execution. Also avoid holding a `ThreadLocal` Scope open across a reactive pipeline, since signals can hop across threads.

Use official Reactor or library instrumentation when available. Custom operators must be tested with multiple subscriptions, cancellation, retries, errors, empty completion, and backpressure.

## 13. Streams, Iterators, and Lazy APIs

Some libraries return a `Stream`, `Iterator`, `Iterable`, or cursor where data is only read when the caller consumes it. Ending the span as soon as the factory method returns only measures object creation, not data reading.

Consumption can be instrumented via an iterator or stream wrapper, though wrapping can alter identity, concrete type, characteristics, close behavior, or parallel semantics.

Principles:

- Never eagerly consume the stream ahead of the caller.
- Never call `iterator()` or `spliterator()` an extra time to measure.
- Never change element ordering.
- Never buffer all elements in memory.
- Preserve exceptions thrown during lazy evaluation.
- Preserve close handlers and resource ownership.
- Never change parallel/sequential execution modes.
- Avoid leaking open spans if callers abandon iteration without closing resources; define explicit completion and cleanup rules.

For database cursors/results, never close resources owned by the caller. If the API provides an explicit close hook, you can end the span on cursor close; ensure `close` is not called twice and close exceptions are not altered.

## 14. Align Span Boundaries with Library Semantics

Span names should describe stable operations without dynamic data. Span kinds must reflect the actual role:

- `INTERNAL` for in-process library logic.
- `CLIENT` for calls to external dependencies when the library acts as a client.
- `SERVER` for request ingress points if the library genuinely provides a server boundary.
- `PRODUCER`/`CONSUMER` for messaging operations per corresponding semantics.

Do not wrap every minor method in an `INTERNAL` span. Pick diagnostically meaningful operations like `cache.lookup`, `database.transaction`, or `message.publish`. If HTTP client instrumentation already creates a `CLIENT` span, custom instrumentation should not add another `CLIENT` span for the same outbound call.

Span boundaries must match actual execution duration. With lazy or async APIs, do not end the span merely because a factory method returned.

## 15. Attributes and Semantic Conventions

Attributes add context to query and classify spans. Prefer current semantic conventions when a library interacts with HTTP, databases, RPC, messaging, or networks.

Example of an internal cache operation using stable attributes:

~~~java
span.setAttribute("cache.system", "redis");
span.setAttribute("cache.operation", "get");
span.setAttribute("server.address", redisHost);
~~~

Attribute names should match the semantic conventions for the signal and operation type. Before inventing a custom key, check if a standard convention already covers that concept.

Never put secrets, tokens, sensitive payloads, or unique IDs into attributes without clear justification. High-cardinality values inflate backend costs and hinder querying.

## 16. Recording Errors Without Modifying Original Errors

When an operation fails, a span can record the exception and `ERROR` status. Doing so never grants instrumentation permission to handle errors on behalf of the library.

~~~java
try {
    return client.fetch(resource);
} catch (IOException failure) {
    span.recordException(failure);
    span.setStatus(StatusCode.ERROR);
    throw failure;
}
~~~

Notes:

- Record exceptions only at layers with enough context to describe the operation.
- Do not log stack traces repeatedly at every wrapper layer.
- Do not alter the exception's message or cause.
- Do not turn retryable attempt failures into a final error while the library is still retrying.
- For cancellation, timeouts, and interruptions, record appropriate outcomes rather than lumping them all into one generic failure.
- If the library intentionally converts an exception per its contract, record the exception at the boundary the caller actually observes and avoid double-recording in lower layers.

## 17. Avoiding Duplicate Instrumentation

Before writing custom instrumentation, inspect the Java Agent and existing integrations. If the agent already instruments a method, a custom wrapper can produce duplicate spans or repeated attributes.

| Sign | Possible Cause |
|---|---|
| Two spans with same kind and nearly identical duration | Agent and custom instrumentation both instrument one operation |
| Two `CLIENT` spans for one HTTP call | HTTP client instrumentation enabled twice |
| Custom span unexpectedly becomes root | Context was not captured or parent scope was inactive |
| Duplicate exception events | Multiple wrappers record the same exception |
| Latency rises after adding agent | Wrapper added blocking, logging, or synchronous export |

Choose one owner for automatic instrumentation per operation. Custom spans should add business boundaries the agent cannot see, not duplicate existing spans.

## 18. Best-Effort Instrumentation and Telemetry Errors

Telemetry is observational data; export failures must never cause library operations to fail. SDKs typically use asynchronous processors/exporters to decouple measurement recording from network I/O.

Instrumentation design must:

- Avoid calling the Collector directly on the library execution path.
- Avoid network I/O or heavy serialization on caller threads.
- Keep exporter failures contained inside the telemetry pipeline.
- Never throw instrumentation configuration errors into callers when the library can run normally.
- Never use a logger currently being instrumented to report telemetry errors in a way that causes recursion.
- Bound attributes and exception payloads.
- Close providers/exporters according to the application lifecycle, never closing resources owned by the library or caller.

Best-effort does not mean hiding every implementation bug. Report instrumentation issues through a separate diagnostic channel without replacing the result or exception of the instrumented operation.

## 19. Testing Behavioral Equivalence Before and After Instrumentation

Testing does more than verify spans are exported. It must prove instrumentation preserves the library contract.

| Scenario | What to Verify |
|---|---|
| Success | Return value equals original; `null` and object identity preserved if required by API |
| Checked exception | Same exception type, same instance where possible, same cause |
| Runtime exception/Error | Rethrown, never wrapped or swallowed |
| Cancellation | State and boolean return of `cancel` unchanged |
| Timeout | Same timeout, exception type, and observation timing |
| Interruption | Interrupt semantics intact |
| Callbacks | Count, order, thread, and exception propagation preserved |
| Async | Caller not blocked; exact stage/Future returned per contract |
| Reactive | Demand, signal ordering, errors, and cancellation preserved |
| Lazy streams | No eager consumption; close and ownership preserved |
| Concurrent calls | No Context/MDC leaks across operations |

A helpful strategy is running the same suite of contract tests against both the uninstrumented implementation and the instrumented implementation, then comparing observed behavior. Test telemetry separately: span parent, duration, status, attributes, and no duplicated span counts.

## 20. Example Test Preserving Exception Instance

~~~java
IOException expected = new IOException("library failure");

when(library.execute()).thenThrow(expected);

IOException actual = assertThrows(
    IOException.class,
    () -> instrument(
        tracer,
        "library.execute",
        library::execute
    )
);

assertSame(expected, actual);
~~~

This example verifies the wrapper does not replace the exception instance. You can add a test for return object identity:

~~~java
Object expectedResult = new Object();
when(library.load()).thenReturn(expectedResult);

Object actualResult = instrument(
    tracer,
    "library.load",
    library::load
);

assertSame(expectedResult, actualResult);
~~~

Use test framework identity assertions rather than checking only `equals`. Even if an API does not promise object identity, verify all values and semantics required by its public contract.

## 21. Behavior Preservation Checklist

- [ ] Public API signatures and return types are not altered outside design.
- [ ] Original operation is invoked exactly once.
- [ ] Return values, `null`, and identity are preserved per contract.
- [ ] Exception class, cause, and instance are preserved; no arbitrary wrapping.
- [ ] Cancellation and `cancel` return values remain unchanged.
- [ ] Timeouts and interruption preserve original semantics.
- [ ] No blocking, retries, threads, or locks added.
- [ ] Callbacks preserve invocation count, order, thread, and exception behavior.
- [ ] Exact `Future`/`CompletionStage` object returned when identity is part of the contract.
- [ ] Reactive demand, signals, and cancellation are preserved.
- [ ] Streams/Iterators stay lazy and preserve ownership/close behavior.
- [ ] Scopes close on the right thread; spans end when operations truly finish.
- [ ] No duplicate instrumentation with Java Agent or other integrations.
- [ ] Telemetry export never runs synchronously on the library execution path.
- [ ] Contract tests cover success, exceptions, cancellation, timeouts, and concurrency.

## 22. Conclusion

Custom instrumentation is trustworthy only when callers cannot tell library behavior changed. Preserve return values, exceptions, cancellation, timeouts, threading, callbacks, backpressure, and resource lifecycles. For synchronous APIs, spans tightly wrap the call; for asynchronous or lazy APIs, spans must follow until execution actually finishes without turning calls into blocking or eager execution.

Use OpenTelemetry Context for parentage, Scopes within exact execution boundaries, and SDK processors/exporters to ship telemetry asynchronously. Run library contract tests before and after instrumentation, check for duplicate spans, and isolate telemetry failures from business execution paths. That is the foundation for adding observability while keeping the results, exceptions, cancellation behavior, and semantics library users expect.
