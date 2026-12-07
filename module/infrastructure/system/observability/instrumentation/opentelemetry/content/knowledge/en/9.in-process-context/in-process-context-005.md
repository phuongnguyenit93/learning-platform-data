# Closing Scope on the right thread and in the right order

## Learning objectives

After this lesson, learners can:

- Explain the role of `Context`, current context, and `Scope` in OpenTelemetry Java.
- Distinguish between activating a span and ending a span.
- Close `Scope` on the right thread and in reverse nesting order of opening.
- Use try-with-resources to safely restore context on exceptions or early returns.
- Propagate context across executors and asynchronous callbacks without transferring `Scope` between threads.
- Detect context leakage in thread pools and test context restoration.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. Within a single request, multiple spans may successively become the current span. Activating and restoring the current context properly gives child spans the right parent while preventing context from one request from leaking into another.

In Java, OpenTelemetry typically stores the current context attached to the current execution thread. Calling `makeCurrent()` returns a `Scope` marking the region where the new context is active. Closing the Scope restores the previous context. If a Scope is forgotten, closed on the wrong thread, or closed out of order, subsequent calls can see the wrong span, especially in server applications using thread pools.

## 1. Context, current context, and Scope

### 1.1. Context stores execution context

`Context` is an immutable object used to pass contextual data across calls within the same processing flow. OpenTelemetry uses Context to carry information such as the current span and other context values.

`Context.current()` returns the context currently active at the call site. If processing inside an activated span, the current context typically contains that span. When creating a new span via `tracer.spanBuilder(...).startSpan()`, OpenTelemetry uses the current context as the parent by default unless another parent is specified.

Context is immutable: adding or replacing a value creates a new Context. Creating a new Context does not make it the current context. To activate that Context in the current execution scope, call `makeCurrent()`.

### 1.2. Scope activates and restores Context

`Context.makeCurrent()` activates the context on the current execution thread and returns a `Scope`. Calling `Scope.close()` causes OpenTelemetry to restore the context that was active before the Scope was opened.

You can picture this as:

1. Context A is current.
2. Activate Context B; B becomes current.
3. Close B's Scope; A is restored.

Scope manages the activation scope of context. It is not a span and does not end the span automatically. `Span.end()` ends the span lifecycle; `Scope.close()` restores the previous context. The two operations have distinct purposes and both usually need to be performed.

### 1.3. Current context is typically thread-bound

In standard Java configurations, current context is stored per thread via the Context Storage mechanism. Therefore, when one thread activates a context, another thread does not automatically see that context.

This matters in Spring Boot applications because a request may pass through servlet threads, executors, schedulers, or callbacks. When work switches threads, propagation is needed so context is captured at the submitting site and activated at the executing site. Do not pass a Scope object to another thread to close it there.

## 2. Rules for closing Scope

There are three practical rules to follow:

1. **Close on the exact thread that opened the Scope.** Scope represents context activation on the current thread; do not open on thread A and close on thread B.
2. **Close in LIFO order.** If you open an outer Scope and then an inner Scope, you must close the inner Scope first, then close the outer Scope.
3. **Close on every exit path.** Success, exceptions, early `return`, or conditional branches must all pass through the Scope closing mechanism.

Try-with-resources is the easiest approach to control because Java calls `close()` automatically when leaving the block, even on exceptions or returns.

## 3. Using try-with-resources for a single span

Example of creating and activating a span:

```java
Span span = tracer.spanBuilder("order.validate").startSpan();
try {
    try (Scope scope = span.makeCurrent()) {
        validateOrder(order);
    }
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

The sequence unfolds as follows:

- `startSpan()` creates the span without automatically activating it as current.
- `span.makeCurrent()` activates the span and returns a Scope.
- When the try block finishes, the Scope closes automatically and the previous context is restored.
- If an exception occurs, the catch block handles the error; the finally block still runs.
- `span.end()` ends the span whether the operation succeeds or fails.

In the example, the Scope is closed before the `finally` block ends the span. This is a clean ordering: finish the current-context scope, then complete the span lifecycle. `span.end()` does not replace `Scope.close()`.

### 3.1. Early return still closes Scope

Try-with-resources handles returns as well:

```java
Span span = tracer.spanBuilder("order.check").startSpan();
try {
    try (Scope scope = span.makeCurrent()) {
        if (order == null) {
            return CheckResult.invalid();
        }
        return performCheck(order);
    }
} finally {
    span.end();
}
```

When Java executes `return`, resources in try-with-resources are closed before the method returns. The `finally` block also executes, so both the Scope and the span are cleaned up.

### 3.2. Do not rely solely on manual close in finally

You can use `finally` to call `scope.close()`, but you must guarantee the Scope was successfully created and the variable is accessible in finally. This approach is prone to null branches or missed closes as code structure evolves. Try-with-resources expresses resource ownership clearly and reduces bugs.

## 4. Closing Scope in nested order

A request may have a server span, business spans, and child spans. Each time a new span or Context is activated, treat Scope as a stack frame.

Example of two nested Scopes:

```java
try (Scope requestScope = requestContext.makeCurrent()) {
    handleRequest();

    try (Scope businessScope = businessContext.makeCurrent()) {
        executeBusinessStep();
    }

    continueRequestWork();
}
```

Order:

1. `requestScope` opens; request context becomes current.
2. `businessScope` opens; business context becomes current.
3. `businessScope` closes; request context is restored.
4. `requestScope` closes; the context prior to the request is restored.

This is LIFO (last in, first out) order. The Scope opened last must close first. If the outer Scope is closed while the inner Scope is still active, the context stack can restore improperly and subsequent operations will no longer see the expected current context.

### 4.1. Parent span and child span

A more realistic example with two spans:

```java
Span parent = tracer.spanBuilder("order.submit").startSpan();
try {
    try (Scope parentScope = parent.makeCurrent()) {
        Span child = tracer.spanBuilder("order.reserve").startSpan();
        try {
            try (Scope childScope = child.makeCurrent()) {
                inventoryService.reserve(order);
            }
        } catch (RuntimeException error) {
            child.recordException(error);
            child.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            child.end();
        }
    }
} finally {
    parent.end();
}
```

When `child` is created while `parentScope` is active, child inherits the parent context by default. `childScope` closes first, restoring parent context; then `parentScope` closes, restoring pre-request context. Each span is ended separately.

In production code, this pattern can be encapsulated in a helper or handled via instrumentation abstractions to avoid repetition. Either way, the rule of closing Scopes in reverse order of opening still holds.

## 5. Why must Scope be closed on the right thread?

Scope modifies the current context of the thread that called `makeCurrent()`. If a Scope is created on thread A but closed on thread B, the close operation cannot restore thread A's state properly. Exact behavior depends on Context Storage, but closing on the wrong thread violates the Scope contract and can leave an incorrect context behind.

Example of what not to do:

```java
Scope scope = span.makeCurrent();
executor.execute(() -> scope.close()); // Wrong: closing on a different thread
```

Do not pass a Scope into a callback, queue, or task to close later. Instead, pass the captured Context and create a new Scope inside the callback when the callback runs.

## 6. Propagating Context across an executor

When submitting an asynchronous task, capture the current Context at the submission site. Use `Context.wrap(...)` to activate that context while the callback runs and restore the worker's context after the callback finishes.

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("order.recalculate").startSpan();
    try {
        try (Scope scope = span.makeCurrent()) {
            recalculationService.recalculate(orderId);
        }
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
```

`parentContext.wrap(...)` wraps the callback without moving an open Scope from the submitting thread to the worker. When the callback starts, the captured Context is activated on the worker; when the callback finishes, the wrapper restores the worker's previous context. The Scope of the `order.recalculate` span is opened and closed right inside the callback on the same worker thread.

### 6.1. Thread pools and context leakage

Thread pools reuse worker threads across many tasks. If an earlier task forgets to close its Scope, the next task can see the earlier task's span or context. Consequences may include:

- New spans receive the wrong parent.
- Trace ID from a previous request appears in a later request's logs.
- Metrics or logs are recorded with the wrong context.
- Bugs are hard to reproduce because they depend on which worker thread gets reused.

Try-with-resources inside each callback and a Context wrapper at the executor boundary prevent this issue. Do not store `Context.current()` in a static variable and use it as a default context for all tasks.

### 6.2. CompletableFuture and callbacks

With `CompletableFuture`, callbacks may run on different threads depending on the executor and when the future completes. Capture context before registering the callback and wrap the callback with the corresponding Context.

```java
Context parentContext = Context.current();

return CompletableFuture.supplyAsync(
    parentContext.wrapSupplier(() -> loadOrder(orderId)),
    executor);
```

`wrapSupplier` activates the captured context while the supplier executes and then restores the executing thread's context. For `thenApply`, `thenAccept`, or `whenComplete` callbacks, apply the corresponding wrapper for the functional interface and verify the actual executor used by the callback.

If the Java agent or framework already instruments the CompletableFuture/executor in use, inspect actual traces before adding manual wrappers. Avoid double propagation or creating a different parent context than the one managed by the framework.

### 6.3. Context propagation does not extend parent span lifetime

Capturing Context only keeps a reference to the context and span context; it does not keep the parent span open longer. If the request finishes before the background task completes, the parent span may already have ended when the task span starts or finishes.

For work that is genuinely a synchronous continuation of the request, design the lifecycle so the parent remains open for the needed duration if architecture permits. For independent jobs or work processed long after the request, consider creating a separate trace/job span and using a span link to represent the relationship to the request that triggered the work. Do not hold the request's Scope open over a long period just to preserve a parent relationship.

## 7. Context in Spring and reactive code

### 7.1. Spring MVC and servlet threads

In synchronous Spring MVC, a request typically runs on a single thread across controller/service calls. The Java agent or Spring Observation can manage spans and propagation automatically for supported frameworks. When adding manual instrumentation, use local Scopes and close them within the same method or callback.

### 7.2. `@Async`, schedulers, and executors

`@Async` methods, scheduled tasks, or executors can run on different threads. Check propagation integration for the Spring Boot/agent version in use. If manual propagation is needed, capture Context before submitting and wrap the task. Do not transfer a Scope from the calling thread to the worker thread.

### 7.3. Spring WebFlux and Reactor

Reactive pipelines can switch threads during subscribe, publishOn, or subscribeOn. Reactor Context and OpenTelemetry Context are two separate mechanisms; do not assume ThreadLocal context automatically follows signals when a pipeline switches schedulers.

Prefer the Reactor/OpenTelemetry integration supported by your agent or framework version. If bridging manually, use a propagation mechanism compatible with Reactor Context and ensure Scope is only active inside synchronous callbacks on the thread executing that callback. Do not keep a Scope open from pipeline declaration until pipeline completion on a different thread.

## 8. Distinguishing Scope from Span lifecycle

Scope and Span have related yet independent lifecycles:

| Operation | Effect | Does it replace the other? |
|---|---|---|
| `span.startSpan()` | Creates a new span | Does not automatically activate the span as current. |
| `span.makeCurrent()` | Activates the span via Context and returns a Scope | Does not end the span. |
| `scope.close()` | Restores the previous context | Does not call `span.end()`. |
| `span.end()` | Marks the span complete | Does not automatically close an open Scope. |

A span can be created without ever being made current; in that case it still requires `end()`. Conversely, a Context can be activated via Scope without creating a new span. When using spans manually, both operations are usually needed: closing the Scope and ending the span.

## 9. Common mistakes and how to diagnose them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Child span has the wrong parent | Previous operation's Context was not restored or Scope was closed out of order. | Use try-with-resources; inspect nested Scopes. |
| Subsequent request has the previous request's trace ID | Scope was forgotten in a thread pool. | Ensure all exit paths close Scope; add worker reuse tests. |
| Context lost after executor submission | Context was not captured/wrapped. | Capture Context at submission site and wrap callback. |
| Closing Scope produces inconsistent state | Closed on another thread or closed out of order. | Scope must be closed on the opening thread and in LIFO order. |
| Current context still holds span after operation completes | Scope not closed. | Use try-with-resources for every `makeCurrent()` call. |
| Span does not appear even though Scope closed | Span was not `end()`ed or SDK/sampler is not recording it. | Inspect span lifecycle, sampler, and exporter separately. |
| Reactive trace breaks on scheduler switch | Thread-local context does not follow Reactor signals. | Use Reactor-compatible propagation integration. |

When diagnosing, distinguish context propagation bugs from export bugs. Improperly closed Scopes corrupt parent/context right inside the application; exporter failures usually prevent spans from reaching the backend even when instrumentation created them.

## 10. Testing Scope and Context

Tests should verify that context is restored, not just that a span was created.

### 10.1. Testing context restoration

Test steps:

1. Record `Context.current()` before opening a Scope.
2. Activate a different Context.
3. Assert current context is the new context within the Scope.
4. Close the Scope.
5. Assert the original context is restored.

You can use a `ContextKey<String>` in tests to distinguish contexts without depending on a telemetry backend.

### 10.2. Testing nested Scopes

Open Scope A, then Scope B. Verify B is current; close B and verify A is current; close A and verify the initial context is current. Test success, exception, and early-return branches to verify try-with-resources always closes in the right order.

### 10.3. Testing thread pools

Use a single-worker executor so two tasks run sequentially on the same thread. The first task activates context A and finishes; the second task must see the worker's baseline context, not A. Repeat with a task that throws an exception to confirm both the wrapper and Scope restore context.

### 10.4. Testing parent propagation

Create a parent span, capture Context, submit a wrapped callback, and create a child span inside the callback. Verify the child has the parent's trace ID and the right parent span ID. If the work outlives the request, re-verify the lifecycle or link decision according to the design.

## 11. Workflow for applying this in a Java/Spring Boot application

1. **Identify where spans are created.** Document whether the Java agent, Spring Observation, or OpenTelemetry API code owns each span.
2. **Open Scope right before work needing current context.** Do not open earlier than necessary.
3. **Use try-with-resources.** Ensure Scope closes on return or exception.
4. **Preserve nesting structure.** Inner Scope closes before outer Scope.
5. **End the span separately.** Call `span.end()` in `finally` or the equivalent lifecycle hook.
6. **At thread boundaries, capture Context.** Wrap callbacks or use supported propagation integrations.
7. **Do not pass Scope between threads.** Each callback opens and closes its own Scope.
8. **Test thread reuse.** Ensure context from a prior request does not leak into a later task.
9. **Evaluate async lifecycle.** If a task outlives the request, consider span links or a separate trace/job.

## 12. Common misconceptions

- **Closing Scope also ends the span.** Scope only restores Context; the span requires `end()` separately.
- **Ending a span automatically restores Context.** `span.end()` does not replace `Scope.close()`.
- **Scope can be closed on any thread.** Scope must be closed on the thread that activated it.
- **Nested Scopes can be closed in any order.** They must be closed in LIFO order.
- **Context automatically propagates across every executor.** Requires agent/framework instrumentation or capturing and wrapping callbacks.
- **Scope can be kept open until a future completes.** Scope is tied to the current thread; activate context inside the executing callback instead.
- **Thread pools automatically clear context after each task.** If Scope is not closed, context can leak into subsequent tasks.
- **Capturing Context keeps the parent span alive.** Capturing only propagates context; it does not extend span lifecycle.

## 13. Self-assessment checklist

- [ ] I can explain Context, current context, and Scope.
- [ ] I know `makeCurrent()` activates Context and `close()` restores the previous context.
- [ ] Every Scope is closed on the exact thread that opened it.
- [ ] Nested Scopes are closed in LIFO order.
- [ ] I use try-with-resources to handle exceptions and early returns.
- [ ] I call `span.end()` separately from closing the Scope.
- [ ] I capture/wrap Context when dispatching to executors or callbacks.
- [ ] I do not pass an open Scope to another thread.
- [ ] I test for context leakage when a thread pool reuses workers.
- [ ] I understand Context propagation does not extend the parent span's lifetime.

## Conclusion

`Context` carries processing context; `makeCurrent()` activates Context on the current thread and returns a `Scope`; `Scope.close()` restores the previous context. For traces to have accurate parent-child relationships and avoid leaking context between requests, every Scope must be closed on the right thread, in LIFO order, and on all exit paths. Try-with-resources is the clearest way to guarantee this. When work moves to an executor or callback, capture and propagate Context and open a new Scope inside the callback itself; never pass an open Scope across threads. Finally, always manage `span.end()` separately because closing Scope and ending a span are two distinct responsibilities.
