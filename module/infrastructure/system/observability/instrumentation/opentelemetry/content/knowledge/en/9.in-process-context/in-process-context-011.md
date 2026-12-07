# Inspecting and diagnosing misused Scopes

In OpenTelemetry Java, Context determines which contextual values are currently in effect, while Scope manages the period during which a Context is activated on the current execution flow. Calling makeCurrent() returns a Scope to the application; closing the Scope restores the previous Context. This mechanism enables child spans to inherit the right parent, baggage, and correlation values within the processing scope.

Scope must have its lifecycle managed properly. If forgotten, closed out of order, or closed on a different thread than the one that opened it, Context can leak into subsequent work or be restored incorrectly. The consequence usually does not crash the application immediately; instead, traces may link unrelated requests, spans may get unexpected parents, logs may carry wrong trace IDs, or one task's baggage may appear in another task.

For Java/Spring Boot applications, the fundamental safeguard is using try-with-resources, keeping Scopes within short synchronous blocks, and propagating Context across executors/callbacks via wrapping. When issues arise, determine the thread opening the Scope, the thread closing the Scope, the nesting order, and the Context before and after each scope. This lesson focuses on how to recognize, reproduce, and fix common Scope bugs.

## What does Scope do?

Context is an immutable data structure; Scope is the handle for activating that Context within an execution scope. Calling context.makeCurrent() will:

1. Remember the Context that was previously in effect.
2. Activate the new Context as Context.current() on the current flow.
3. Return a Scope for the application to close when the scope ends.

When Scope.close() is called properly, ContextStorage restores the previous Context. If Scopes are nested, closing must follow the reverse order of opening:

~~~mermaid
sequenceDiagram
    participant T as Thread
    participant S as ContextStorage
    T->>S: Context A.makeCurrent()
    Note over T,S: A is current
    T->>S: Context B.makeCurrent()
    Note over T,S: B is current
    T->>S: B.close()
    Note over T,S: A is restored
    T->>S: A.close()
    Note over T,S: Initial context is restored
~~~

Scope is not a copy of Context and is not an object to pass to another thread. Context can be retained or propagated across asynchronous tasks; Scope represents a single Context activation on the thread where it was created.

## Lifecycle rules to uphold

| Rule | Meaning | How to follow |
|---|---|---|
| Close every opened Scope | The previous Context must be restored | Use try-with-resources or finally |
| Close in LIFO order | The Scope opened later must close first | Nest try-with-resources matching the call structure |
| Close on the same thread | Scope is bound to the ContextStorage of the thread that activated it | Do not pass Scope to another executor or callback |
| Close only once | Each makeCurrent() has one corresponding close | Do not call close() across multiple independent branches |
| Keep scopes short | Avoid keeping Context active outside the work that needs it | Close Scope as soon as the operation finishes |
| Pass Context, not Scope | Other tasks need a Context snapshot to activate themselves | Capture Context then use wrap or makeCurrent() on the receiving thread |

These rules apply to Context Scopes, including Scopes returned from span.makeCurrent(). Calling span.end() and closing Scope are two distinct responsibilities: end() finishes the span lifecycle; close() restores the active Context.

## Bug 1: forgetting to close Scope

Unsafe example:

~~~java
public void processRequest() {
    Scope scope = requestContext.makeCurrent();
    orderService.process();
    // Scope is not closed.
}
~~~

After processRequest() returns, requestContext's Context may remain current on that thread. If the thread is reused by a thread pool, the next task can see the previous request's span or correlation values. This causes new traces to attach to old traces or logs to carry unrelated trace IDs.

Fix:

~~~java
public void processRequest() {
    try (Scope scope = requestContext.makeCurrent()) {
        orderService.process();
    }
}
~~~

try-with-resources guarantees Scope closes when the block finishes normally, returns early, or throws an exception. If try-with-resources cannot be used, place close() in finally:

~~~java
Scope scope = requestContext.makeCurrent();
try {
    orderService.process();
} finally {
    scope.close();
}
~~~

Do not make closing Scope depend on the success branch. Every exit path after makeCurrent() succeeds must go through the close point.

## Bug 2: closing Scope out of order

Suppose Context A is activated first, then Context B is activated inside A. The expected state is B active within B's scope; when B closes, A is restored; when A closes, the initial Context is restored.

Incorrect example when managing close() manually:

~~~java
Scope scopeA = contextA.makeCurrent();
Scope scopeB = contextB.makeCurrent();

scopeA.close(); // Wrong: A is closed before B.
scopeB.close();
~~~

Closing A first causes ContextStorage to restore the state prior to A while B is still considered the active scope. When B closes afterward, it may restore A even though A has already ended. As a result, Context does not return to the expected state.

Nest scopes so code structure enforces LIFO automatically:

~~~java
try (Scope scopeA = contextA.makeCurrent()) {
    performOuterOperation();

    try (Scope scopeB = contextB.makeCurrent()) {
        performInnerOperation();
    }

    // Context A is current again here.
}
// Context before A is restored here.
~~~

If you must store Scopes in variables and close manually, organize nested finally blocks so the Scope opened later closes first. Avoid storing multiple Scopes in a collection and closing them in an indeterminate order.

## Bug 3: closing Scope on another thread

A Scope is created when a Context is activated on a thread. With ThreadLocal-based ContextStorage, calling close() on a different thread cannot restore the original thread's ThreadLocal. Therefore, do not pass Scope across CompletableFuture, executors, schedulers, or callbacks to close it elsewhere.

Lifecycle-incorrect example:

~~~java
Scope scope = context.makeCurrent();

executor.execute(() -> {
    // Do not close a Scope created on the calling thread.
    scope.close();
});
~~~

The submitting thread activated Context without closing Scope on that same thread. Meanwhile, the receiving thread attempts to close a Scope it does not own. Context on the submitting thread can leak, and state on the receiving thread can also be altered unexpectedly.

The right approach is passing Context to the task and creating a new Scope on the executing thread:

~~~java
Context captured = Context.current();

executor.execute(() -> {
    try (Scope scope = captured.makeCurrent()) {
        performBackgroundWork();
    }
});
~~~

In this example, the receiving thread opens and closes a Scope from the captured Context. You can use Context.wrap() so the wrapper manages Scope automatically, in which case you do not need to open an extra Scope for the same Context:

~~~java
Context captured = Context.current();
executor.execute(captured.wrap(() -> performBackgroundWork()));
~~~

The rule is to pass Context data and let the receiving thread activate and close its own Scope. Never pass Scope from the submitting thread.

## Bug 4: Scope closed twice or closed from multiple branches

A Scope represents a single activation. Each makeCurrent() requires one corresponding close(). Do not rely on assuming calling close() multiple times is always safe; checks and warning behavior can depend on ContextStorage and library version.

Error-prone example:

~~~java
Scope scope = context.makeCurrent();
try {
    performOperation();
} catch (RuntimeException error) {
    scope.close();
    throw error;
} finally {
    scope.close(); // May close a second time.
}
~~~

The fix is letting a single location own closing:

~~~java
Scope scope = context.makeCurrent();
try {
    performOperation();
} finally {
    scope.close();
}
~~~

Prefer try-with-resources so the compiler and block structure manage closing:

~~~java
try (Scope scope = context.makeCurrent()) {
    performOperation();
}
~~~

Do not call close() in catch and again in finally. If multiple layers manage Context, each layer should open its own Scope and close it within that exact scope.

## Bug 5: holding Scope across wait times or asynchronous callbacks

A Scope is typically activated on the current thread. Keeping it open while waiting on I/O or a future can keep that thread carrying Context even after it moves on to other work. If a callback runs on another thread, Scope cannot move along with the callback either.

Example of what not to do:

~~~java
Scope scope = context.makeCurrent();
try {
    return remoteClient.callAsync()
        .whenComplete((value, error) -> scope.close());
} catch (RuntimeException error) {
    scope.close();
    throw error;
}
~~~

The callback may run on a different thread; meanwhile the calling thread's Scope stays open for the entire waiting duration. Both make Context lifecycles unpredictable.

Instead, close Scope right after scheduling the work, and activate the captured Context inside the callback:

~~~java
Context captured = Context.current();
CompletionStage<Result> stage;

try (Scope scope = captured.makeCurrent()) {
    stage = remoteClient.callAsync();
}

return stage.whenComplete((value, error) -> {
    try (Scope callbackScope = captured.makeCurrent()) {
        continueWorkflow(value, error);
    }
});
~~~

If you need a span covering the full duration of the async task, keep the Span object until the callback completes and call span.end() inside the callback. However, Scope must still be opened only within each callback segment on its respective executing thread. Do not hold Scope across the entire waiting period.

## Bug 6: Context leakage in thread pools

Thread pools reuse threads across many tasks. If one task fails to close its Scope, a subsequent task can see the leftover Context. Symptoms are typically intermittent: only certain requests get wrong trace IDs, bugs surface under high load, or behavior depends on which thread the executor picks.

A typical scenario:

~~~mermaid
flowchart TD
    A["Task 1 on worker thread"] --> B["Activate request A's Context"]
    B --> C["Forget to close Scope"]
    C --> D["Worker thread is reused"]
    D --> E["Task 2 of request B"]
    E --> F["Leftover Context A is visible"]
    F --> G["B's trace or logs are misattributed"]
~~~

To investigate, record the thread name, trace ID, span ID, and a non-sensitive correlation ID at task start/end. Compare Context.current() before opening Scope, inside Scope, and after closing. In tests, run multiple tasks sequentially on a single-thread executor to increase the likelihood of reproducing Context leakage.

To prevent it:

- Use Context.wrap(Runnable) or Context.wrap(Callable) when passing tasks.
- Close every Scope using try-with-resources.
- Do not store Scope in singleton fields or objects shared across requests.
- Do not use static mutable variables to store current Context.
- Inspect Context.current() after a callback or task completes.
- Do not add extra wrapping if the Java Agent, Spring, or framework already manages context propagation; designate one clear mechanism.

## Diagnosing with Context.current() and Span.current()

When suspecting a misused Scope, inspect Context at key boundaries:

1. Before calling makeCurrent().
2. Immediately after Scope opens.
3. Before Scope closes.
4. Immediately after Scope closes.
5. When a task starts on an executor or callback.

You can log the current span identifiers without dumping the entire Context:

~~~java
private void logCurrentTrace(String location) {
    Span span = Span.current();
    SpanContext spanContext = span.getSpanContext();

    if (spanContext.isValid()) {
        logger.debug(
            "Context at {}: traceId={}, spanId={}, thread={}",
            location,
            spanContext.getTraceId(),
            spanContext.getSpanId(),
            Thread.currentThread().getName()
        );
    } else {
        logger.debug(
            "Context at {} has no valid current span; thread={}",
            location,
            Thread.currentThread().getName()
        );
    }
}
~~~

This example logs only trace ID, span ID, and thread name. Do not dump the entire Context, baggage, or environment into logs because they may contain sensitive data. If logging a custom correlation ID, log a controlled value and comply with the application's data policy.

Before/after Scope inspection pattern:

~~~java
logCurrentTrace("before-scope");
try (Scope scope = requestContext.makeCurrent()) {
    logCurrentTrace("inside-scope");
    handleRequest();
}
logCurrentTrace("after-scope");
~~~

The expected output is that Context inside reflects requestContext's span; after Scope closes, the previous span is restored. If after Scope you still see the just-closed span or another request's Context, check whether Scope was forgotten, closed out of order, or shared by another thread.

## Enabling strict checking in development environments

OpenTelemetry Java Context includes a strict context checking mode in some versions. You can enable it via a system property after confirming your library version supports it:

~~~bash
java -Dio.opentelemetry.context.enableStrictContext=true -jar app.jar
~~~

Strict mode helps detect issues such as Scopes not closed properly, closed out of order, or closed on the wrong thread. Use it in development and testing environments to catch bugs early. Do not treat the absence of warnings as sole proof that every Context propagates properly; still verify real traces and asynchronous branches.

If your library version does not support this property or uses a custom ContextStorage, consult the documentation for the exact version and loaded ContextStorage mechanism. Do not implement a custom ContextStorage just to suppress warnings, as doing so can break lifecycle guarantees.

## Spring MVC, @Async, and WebFlux integration

In Spring MVC, the Java Agent or Spring Boot instrumentation typically activates Context during request handling. Business code running synchronously within that scope can read Span.current(). Do not open another Scope for the same Context just to access the span; open a new Scope only when you genuinely need to activate a different Context.

With @Async methods or TaskExecutor, execution can move to a thread pool. Ensure the executor is configured with context propagation appropriate for the Spring/OpenTelemetry version in use. A TaskDecorator can wrap Runnables with Context captured at submit time, but do not install multiple propagation layers serving the same purpose simultaneously without verifying their order.

Spring WebFlux uses Reactor Context to carry data through chains of reactive operators. Reactor Context differs from OpenTelemetry Context and is not managed by holding a Scope open from publisher creation until subscription completion. Use the corresponding instrumentation and context propagation mechanism to bridge the two systems; for custom operators or schedulers, test thread transitions and Context restoration.

## Workflow for isolating Scope bugs

When encountering mislinked traces or unrestored Contexts, proceed in order:

1. **Identify threads:** record the thread opening Scope and the thread closing Scope; if they differ, inspect how tasks are dispatched.
2. **Find opening points:** locate makeCurrent() calls and determine who owns each corresponding Scope.
3. **Trace all exit paths:** check early returns, exceptions, cancellations, and callbacks to ensure all close Scope.
4. **Check ordering:** reconstruct open/close ordering of nested Scopes; confirm LIFO closure.
5. **Check close count:** look for close() calls in catch, finally, and callbacks that might execute together.
6. **Test thread pools:** run with a single-thread executor and multiple consecutive tasks to detect Context leaks.
7. **Check framework:** determine whether the Java Agent, Spring starter, TaskDecorator, or Reactor instrumentation already performs propagation.
8. **Enable strict checking:** if supported by your version, enable in tests or dev environments and fix warnings at the source.
9. **Verify traces:** inspect parent span ID, trace ID, span duration, and log correlation after fixing.

Do not fix bugs by calling Context.root() everywhere or proactively wiping Context before every task. That can mask symptoms while breaking valid traces. Restore the true previous Context by closing Scope on the right thread and in the right order.

## Testing Scope in Java

A test suite should verify Context is restored after both success and exceptions:

~~~java
Context before = Context.current();
Context request = before.with(REQUEST_ID, "req-test");

try (Scope scope = request.makeCurrent()) {
    assertThat(Context.current().get(REQUEST_ID)).isEqualTo("req-test");
    performOperation();
}

assertThat(Context.current()).isSameAs(before);
~~~

Verify the exception path:

~~~java
Context before = Context.current();
Context request = before.with(REQUEST_ID, "req-failure");

assertThatThrownBy(() -> {
    try (Scope scope = request.makeCurrent()) {
        throw new IllegalStateException("test failure");
    }
}).isInstanceOf(IllegalStateException.class);

assertThat(Context.current()).isSameAs(before);
~~~

Test propagating Context across an executor using a single-thread executor:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
Context captured = Context.current().with(REQUEST_ID, "req-async");

try {
    Future<String> result = executor.submit(
        captured.wrap(() -> Context.current().get(REQUEST_ID))
    );
    assertThat(result.get()).isEqualTo("req-async");
} finally {
    executor.shutdown();
}
~~~

These examples assume REQUEST_ID and the corresponding test libraries are declared. Beyond custom key values, check Span.current() before, inside, and after Scope; verify the next task on the same executor does not see the previous task's Context. When testing Scope, do not intentionally close on another thread in regular tests because doing so violates the contract; if verifying strict warnings, isolate that test so failures do not affect other tests.

## Symptoms and remediation table

| Observed symptom | Possible cause | Priority remediation |
|---|---|---|
| Trace of new request has parent from prior request | Scope forgotten or thread pool Context leaked | Close Scope in finally; inspect tasks on the same worker thread |
| Context after block does not return to initial value | Scope closed out of order or missing close | Use nested try-with-resources in LIFO order |
| Strict context reports close on different thread | Scope passed to callback/executor | Pass Context and open a new Scope on the receiving thread |
| Some callbacks have trace, some become root | Context not captured or inconsistent propagation | Capture Context at submit site and use wrappers |
| Logs have trace ID but span is not in expected trace | MDC or log correlation holds stale value, or active Context leaked | Compare Span.current() with MDC; check cleanup and logging instrumentation |
| Single test passes but test suite fails intermittently | Shared thread pool leaks Context across tests | Use isolated executors, close Scope, and shut down executors in finally |
| Context lost after switching to Reactor scheduler | Missing or misconfigured Reactor context propagation | Check instrumentation and the corresponding Reactor/OpenTelemetry mechanism |

## Pre-production checklist for Context handling

- Every makeCurrent() has one corresponding close().
- Scopes always close in try-with-resources or finally.
- Nested Scopes close in LIFO order.
- Scopes are closed only on the thread that created them.
- Never pass Scope across executors, CompletableFuture, or callbacks.
- Context is captured and passed to async tasks via wrappers or supported integrations.
- Never hold a Scope open while waiting on I/O or future completion.
- Never store Scope in shared fields or static mutable state.
- Context.current() after processing accurately reflects the prior Context.
- Java Agent, Spring starter, @Async, and Reactor do not have duplicate context propagation configured.
- Diagnostic logs do not expose baggage, secrets, or personal data.
- Strict context checking is considered in test/dev if supported by the version.
- Real traces are inspected to confirm parent, trace ID, and log correlation are accurate.

Scope is the mechanism that manages how long a Context is active, so Scope bugs typically manifest as data correlation bugs rather than obvious functional failures. Keep Scopes short, close them on the right thread, and close them in reverse order of opening. When work switches to another thread, pass Context so the receiving thread activates and restores it itself. Combining try-with-resources, before/after Scope Context checks, thread pool tests, and strict context checking helps catch leaks or improper Context restoration early in Java/Spring Boot applications.
