# Propagating MDC, Tracing, and Security Context Through Appropriate Executors

When a request is processed asynchronously, work can move from the request-receiving thread to a worker of an `ExecutorService`. Data bound to the current thread—such as MDC, tracing context, or security context—does not automatically appear on the worker. Without proper propagation, logs lose request IDs, traces break apart, or tasks run under an unexpected security identity.

The solution is to identify which contexts must follow the task, capture them at submission time, install them while the task runs, and restore the worker's prior state once the task completes. Java 21 still uses the standard executor APIs; logging, tracing, and security libraries provide wrappers tailored to each context type.

## Learning Objectives

After this lesson, you will be able to:

- Explain why `ThreadLocal` does not automatically propagate context across executors.
- Propagate SLF4J MDC across an `Executor` and avoid context leakage between tasks.
- Propagate OpenTelemetry `Context` to preserve trace and span links across asynchronous tasks.
- Use `DelegatingSecurityContextExecutor` to propagate security context in Spring Security.
- Choose Micrometer Context Propagation or framework-managed mechanisms when multiple context types are involved.
- Handle context across `CompletableFuture`, virtual threads, and nested async boundaries.
- Restrict propagated security data and test context restoration.

## 1. Why Is Context Lost When Switching Executors?

`ThreadLocal` stores values per `Thread` object. When a request thread puts a request ID into MDC or `SecurityContextHolder`, that value belongs to the request thread. When submitting a `Runnable` to a thread pool, the worker may be a different Java thread and does not automatically receive those values.

```java
MDC.put("requestId", "req-42");
SecurityContextHolder.getContext().setAuthentication(authentication);

executor.execute(() -> {
    logger.info("Processing background task");
    // Cannot assume the request's MDC or SecurityContext is present here.
});
```

Workers in a pool are also reused. If one task sets a `ThreadLocal` and fails to clear it, the next task can mistakenly read the previous task's data. Therefore, propagation requires two parts: installing the task's context onto the worker and restoring whatever context the worker held beforehand.

```mermaid
sequenceDiagram
    participant R as Request thread
    participant E as Context-aware Executor
    participant W as Worker thread
    R->>R: Capture context on submit
    R->>E: Submit wrapped task
    E->>W: Dispatch task to worker
    W->>W: Save worker's current context
    W->>W: Install request context
    W->>W: Run task
    W->>W: Restore original context
```

A standard Java executor defines no policy for propagating MDC, tracing, or security context. You must use wrappers or integrations provided by libraries or frameworks.

## 2. General Rule: Capture, Install, Restore

A safe context-propagation mechanism typically follows this sequence:

1. **Capture:** snapshot the values to propagate at task submission time.
2. **Install:** before running the task, install those values into the worker's context mechanism.
3. **Execute:** run the business work.
4. **Restore:** in `finally`, restore the worker's previous context or clear the context if none existed before.

Capture timing is critical. If you capture context when the task starts running on the worker, the request context may no longer be present. Context must be captured on the thread submitting the task.

Propagate only the data the task genuinely needs. Request IDs, tenant IDs, or trace context are usually appropriate to propagate; avoid blindly propagating every `ThreadLocal`, large request objects, or full security state to every background task.

## 3. Propagating SLF4J MDC

MDC (Mapped Diagnostic Context) stores key/value pairs used to enrich logs, such as `requestId`, `tenantId`, or `jobId`. The `org.slf4j.MDC` API provides `getCopyOfContextMap()`, `setContextMap()`, and `clear()` to read, set, and clear the current map.

MDC is typically backed by the logging implementation. Verify that your logging backend supports MDC; the SLF4J API may act as a no-op with certain providers lacking MDC support.

### 3.1. Manually Wrapping a Runnable

The example below captures MDC on the submitting thread, installs it when the task runs, and restores the worker's MDC in `finally`:

```java
import org.slf4j.MDC;

import java.util.Map;

static Runnable withMdc(Runnable task) {
    Map<String, String> captured = MDC.getCopyOfContextMap();

    return () -> {
        Map<String, String> previous = MDC.getCopyOfContextMap();
        try {
            if (captured == null) {
                MDC.clear();
            } else {
                MDC.setContextMap(captured);
            }

            task.run();
        } finally {
            if (previous == null) {
                MDC.clear();
            } else {
                MDC.setContextMap(previous);
            }
        }
    };
}
```

Usage:

```java
MDC.put("requestId", requestId);
try {
    executor.execute(withMdc(() -> {
        logger.info("Starting order processing");
        processOrder(orderId);
    }));
} finally {
    MDC.remove("requestId");
}
```

`getCopyOfContextMap()` returns a copy of the current MDC map and may return `null` if no context exists. `setContextMap()` replaces the current map with the supplied map. Restoring the previous map lets the wrapper behave correctly even when the worker already had its own context or tasks run nested.

### 3.2. Wrapping an Executor So Every Task Propagates MDC

If multiple components submit tasks, you can create an `Executor` decorator:

```java
import java.util.concurrent.Executor;

static Executor mdcPropagating(Executor delegate) {
    return task -> delegate.execute(withMdc(task));
}

Executor mdcExecutor = mdcPropagating(delegateExecutor);

mdcExecutor.execute(() -> processOrder(orderId));
```

The wrapper captures MDC on each `execute()` call, so every task receives the context of its submission site. If you use `ExecutorService.submit()` or overloads accepting `Callable`, you need a corresponding wrapper for `Callable`; a decorator implementing only `Executor` as above does not automatically cover the full `ExecutorService` API.

### 3.3. MDC Is Not Tracing Context

MDC is key/value diagnostic data printed into logs by the logging backend. Trace IDs and span IDs may be populated into MDC by OpenTelemetry instrumentation or a logging integration, but MDC itself does not manage parent/child span relationships.

If instrumentation already populates trace/span IDs into MDC, do not overwrite the same keys with a second mechanism. When tracing relationships must be preserved, propagate OpenTelemetry `Context`; MDC can be synchronized with that context by the appropriate integration.

The example above snapshots the MDC map. If the application uses the MDC deque via `pushByKey()`/`popByKey()`, ensure the corresponding stack context is also identified and propagated; map snapshots do not automatically include these deques.

## 4. Propagating OpenTelemetry Context

OpenTelemetry stores the current span, baggage, and related data in `io.opentelemetry.context.Context`. A context is attached to the execution scope via `makeCurrent()` and restored when closing the `Scope`.

When offloading work to another executor, use `Context.wrap()` or `Context.taskWrapping()` to propagate the current context.

### 4.1. Wrapping Individual Tasks

```java
import io.opentelemetry.context.Context;

Context captured = Context.current();
executor.execute(captured.wrap(() -> {
    processOrder(orderId);
}));
```

`captured.wrap()` returns a `Runnable` that makes that context current during execution. When the task completes, the scope is closed and the worker's previous context is restored, even if the task throws an exception.

### 4.2. Wrapping an Entire ExecutorService

If you want the current context captured on every submit or execute call, you can wrap the executor:

```java
import io.opentelemetry.context.Context;

ExecutorService tracedExecutor = Context.taskWrapping(delegateExecutor);

tracedExecutor.submit(() -> processOrder(orderId));
```

`Context.taskWrapping(ExecutorService)` returns an `ExecutorService` that delegates to the underlying executor and wraps task execution calls with the context current at call time. If you use this wrapper as the owning resource in try-with-resources, closing the wrapper closes the delegated executor; do not close both the wrapper and delegate twice.

Example with a short-lived executor:

```java
try (ExecutorService tracedExecutor = Context.taskWrapping(
        Executors.newFixedThreadPool(4))) {
    tracedExecutor.submit(() -> processOrder(orderId));
}
```

For long-lived application executors, manage shutdown according to the lifecycle of the underlying executor and wrapper based on proper ownership. Do not create a new executor per request solely to propagate context.

### 4.3. Preserving Context Across CompletableFuture

Each async boundary needs a propagating executor or corresponding task wrapping:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
Executor tracedExecutor = Context.taskWrapping(pool);

CompletableFuture.supplyAsync(
        () -> loadOrder(orderId), tracedExecutor)
    .thenApplyAsync(this::enrichOrder, tracedExecutor)
    .thenAcceptAsync(this::publishOrder, tracedExecutor);
```

Do not assume every `CompletableFuture` callback runs on the same thread. Callbacks without the `Async` suffix may run on the thread that completed the previous stage or the thread registering the callback, depending on completion timing. When explicit executor and context control are needed, specify the executor on async stages and use a propagating wrapper.

OpenTelemetry instrumentation may already propagate context automatically across certain supported executors or frameworks. Before wrapping manually, check existing integrations to avoid double capturing, unintended spans, or duplicate logging.

## 5. Propagating Spring Security SecurityContext

In Spring Security, `SecurityContextHolder` typically stores `SecurityContext` per thread. When a task runs on a different worker, the request's context does not appear automatically. Spring Security provides concurrency wrappers to propagate context and clear it after the task finishes.

### 5.1. Using DelegatingSecurityContextExecutor

```java
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;

Executor securedExecutor = new DelegatingSecurityContextExecutor(delegateExecutor);

securedExecutor.execute(() -> {
    securedService.processCurrentUserData();
});
```

The constructor taking only a delegate uses the current `SecurityContext` from `SecurityContextHolder` at task submission time. The wrapper runs the task with that context and clears `SecurityContextHolder` upon completion, ensuring reused workers do not carry one task's context into the next.

If you need to run tasks under a fixed security context, you can pass the context explicitly:

```java
SecurityContext systemContext = createBackgroundJobSecurityContext();

Executor systemExecutor = new DelegatingSecurityContextExecutor(
    delegateExecutor,
    systemContext
);
```

This is a suitable option for a group of background tasks designed to run under a specific system identity. Build the context in accordance with application security policy and restrict permissions to least privilege.

### 5.2. Do Not Propagate User Identity by Default

Propagating security context means the task can execute with the permissions of the submitting user. Before propagating, determine:

- Does the task genuinely need the original user's permissions?
- Does the task run immediately, or is it queued for execution after the request finishes?
- Could the user's permissions be revoked before the task runs?
- Should the background task run with a user context, a service account, or a previously recorded authorization decision?
- Should tenant, ownership, or access permissions be re-verified right before sensitive operations?

For long-running tasks or tasks persisted for later processing, do not serialize the request's entire `SecurityContext` and reuse it indefinitely. Store the required identity/tenant and business metadata, then authenticate or authorize per policy at execution time.

Do not enable `MODE_INHERITABLETHREADLOCAL` as a general mechanism for propagating security context across thread pools. Workers may be created before requests, reused across multiple users, and cause privilege leakage if context lifetimes are not properly managed. Use Spring Security wrappers or framework-supported context propagation.

## 6. Using Micrometer Context Propagation for Multiple Context Types

An application may need to propagate multiple kinds of data simultaneously: MDC, observation, tracing, or framework `ThreadLocal`s. Writing a separate custom wrapper for each type easily leads to deeply nested layers and missed cleanup steps.

Micrometer Context Propagation provides these abstractions:

- `ThreadLocalAccessor`: describes how to read, set, and reset a specific `ThreadLocal` type.
- `ContextAccessor`: reads/writes context from map-like structures or framework contexts.
- `ContextRegistry`: registers the accessors permitted to participate in propagation.
- `ContextSnapshot`: holds a snapshot of captured contexts and can wrap tasks.
- `ContextSnapshotFactory`: creates snapshots according to the configured registry and capture policies.

General example:

```java
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

ContextSnapshotFactory snapshotFactory = ContextSnapshotFactory.builder()
    .build();

ContextSnapshot snapshot = snapshotFactory.captureAll();
executor.execute(snapshot.wrap(() -> processOrder(orderId)));
```

The snapshot is captured on the submitting thread. When the task runs, `snapshot.wrap()` restores the contexts whose accessors are registered and uses a scope to restore the worker's state after the task finishes.

Micrometer does not automatically know about every `ThreadLocal` in the application. Only contexts with registered accessors that the factory is allowed to capture are propagated. Configure the registry explicitly and check integrations for logging, tracing, security, or Reactor used by your application.

If a framework such as Spring already configures context propagation for executors or task decorators, prefer that configuration. Avoid stacking both manual and automatic wrappers on the same context without understanding their ordering and semantics.

## 7. Choosing the Right Mechanism per Context Type

| Context | Preferred Mechanism | Things to Watch Out For |
|---|---|---|
| MDC/log correlation | SLF4J MDC wrapper or logging framework integration | Capture map on submit; restore worker map; check MDC deques if used |
| Trace/span/baggage | OpenTelemetry `Context.wrap()` or `Context.taskWrapping()` | Scope must be closed; do not start a new trace just to transfer context |
| Spring Security | `DelegatingSecurityContextExecutor` or Spring-managed integration | Propagate only needed permissions; clear context after task |
| Multiple ThreadLocals/framework contexts | Micrometer Context Propagation or runtime context propagation | Register accessors and define propagated/cleared policies |
| Custom business context | Pass an immutable value object as a parameter | Clear dependencies, easy to test, independent of current thread |

No single wrapper automatically solves every context. Multiple wrappers can be combined if needed, but prefer unified framework integration to avoid overlapping propagation layers.

## 8. Composing Context Wrappers in the Right Order

If the application must compose multiple mechanisms manually, each wrapper should own its specific context type. For instance, you can wrap the underlying executor with an MDC decorator and then apply OpenTelemetry or Spring Security wrappers on the outside.

```java
Executor mdcExecutor = mdcPropagating(delegateExecutor);
Executor tracedExecutor = Context.taskWrapping(mdcExecutor);
Executor securedExecutor = new DelegatingSecurityContextExecutor(tracedExecutor);

securedExecutor.execute(() -> processSensitiveOrder(orderId));
```

In this example, `securedExecutor` captures the security context on submission; `tracedExecutor` captures the OpenTelemetry context when its delegate is invoked; `mdcExecutor` captures MDC at that same submission boundary. At runtime, each wrapper installs its context and restores the previous state in `finally` or its corresponding scope.

Actual ordering must be verified against the framework and instrumentation in use. An integration may already populate MDC from trace context or propagate security context via a task decorator. When automatic propagation is present, do not mechanically add a second wrapper.

For long-lived executors, keep one configured wrapper and reuse it. Manage shutdown through the underlying executor according to application ownership; `Executor` wrappers do not necessarily expose lifecycle-management APIs.

## 9. Virtual Threads and Context Propagation

A virtual thread is its own Java `Thread`, so `ThreadLocal` and Java-thread-bound contexts can be used within a virtual thread's scope. However, context does not automatically propagate to another task merely because that task also runs on a virtual thread.

Example:

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> processOrder(orderId));
}
```

The snippet above does not automatically copy MDC, OpenTelemetry context, or Spring Security context from the submitting thread. Wrap tasks or use a context-propagating executor just as with platform thread pools.

Do not use `InheritableThreadLocal` as a general propagation mechanism. Inheritance occurs at thread creation time rather than following a per-task capture/restore policy. With a thread-per-task executor, inheritance may happen depending on the builder and configuration; with a pooling executor, context does not match individual submissions. Explicit passing or framework wrappers provide clearer semantics.

Virtual threads per task can create large numbers of threads. Avoid attaching large objects, connections, request bodies, or expensive resources to `ThreadLocal` merely for convenient access. Propagate only necessary values and bound their lifetimes.

## 10. CompletableFuture and Nested Async Boundaries

`CompletableFuture` can run stages across multiple executors. Context must be propagated at every boundary where a task moves to another executor.

```java
Executor contextAware = Context.taskWrapping(delegateExecutor);

CompletableFuture.supplyAsync(this::loadOrder, contextAware)
    .thenApplyAsync(this::validateOrder, contextAware)
    .thenApplyAsync(this::calculateTotal, contextAware)
    .thenAcceptAsync(this::saveOrder, contextAware);
```

Async stages use the wrapped executor so the context current at submission time is installed while callbacks run. If a stage submits further work to an unwrapped executor, context can be lost at that subsequent boundary.

For non-`Async` stages, the callback may execute directly on the thread completing the preceding stage or the thread registering the callback. Do not rely on callbacks always running on the request thread. When a callback needs a deterministic context or may block, specify an explicit executor and use an appropriate wrapper.

With tracing, keep the parent span active until child tasks complete according to your application's span model. Do not end the parent span right after submitting tasks if child tasks still belong under that trace. Use instrumentation or span lifecycle APIs to determine the exact end time.

## 11. Preventing Context and Access Leakage

Context leakage typically happens when workers are reused and a task fails to restore prior state. Key safeguards:

- Capture context from the submitting thread, not by reading request context after the task has moved to a worker.
- Install context immediately before invoking the task.
- Use `finally` or `Scope.close()` to restore state even when exceptions occur.
- Do not blindly `clear()` if the worker may hold a valid nested context; prefer restoring the previous snapshot.
- Do not propagate security context if the task does not need user privileges.
- Do not store credentials, secret tokens, or sensitive data in MDC.
- Do not pass expired request contexts to long-running background jobs.
- Do not use `InheritableThreadLocal` as a substitute for executor wrappers.
- Do not apply multiple propagation mechanisms to the same context without understanding how they interact.

MDC should generally contain only safe correlation data such as normalized request IDs or tenant IDs. Security context must be treated as authorization data; logging context is not the place to store authentication secrets.

## 12. Testing Context Propagation

Tests should not only verify that the task sees the right context; they must also verify that the worker does not retain the context after the task finishes.

A test suite should check:

1. A task submitted under request A sees A's MDC, trace, and security context.
2. A task submitted under request B sees B's context, not A's.
3. If a worker had no context before the task, it retains no context from the completed task afterward.
4. If a worker had a background context before the task, that background context is restored afterward.
5. If the task throws an exception, the context is still restored.
6. `CompletableFuture` stages using different executors receive context as designed.
7. Background tasks do not inadvertently run under a request user's privileges when only a service identity is needed.
8. Virtual-thread-per-task and platform-thread-pool behave consistently under the chosen propagation contract.

Use a single-worker executor in some tests to force multiple tasks to reuse the same worker; this makes leftover context bugs easy to catch. Use latches or barriers to control execution ordering instead of relying on `sleep()`.

## 13. Implementation Checklist

- Clearly classify which data is logging context, tracing context, security context, and business data.
- Capture context at task submission time.
- Select the matching wrapper: MDC, OpenTelemetry, Spring Security, or Micrometer.
- Ensure wrappers restore state in `finally`/scope.
- Audit all async boundaries and nested executors.
- Check automatic integrations to avoid duplicate propagation.
- Do not rely on `InheritableThreadLocal` for worker pools.
- Propagate security identity only when business logic requires it and permissions are bounded.
- Never place credentials or sensitive data in MDC.
- Test exceptions, worker reuse, CompletableFuture, and virtual threads.
- Manage executor lifecycle and shutdown according to ownership.

## 14. Design Principles

- Treat context as task data that must be deliberately captured and restored.
- Use SLF4J MDC for log data; use OpenTelemetry Context for trace/span/baggage.
- Use `DelegatingSecurityContextExecutor` or Spring Security integration to propagate security context.
- Use Micrometer Context Propagation when coordinating multiple context mechanisms with registered accessors.
- Prefer passing explicit immutable value objects for business data.
- Never assume `ExecutorService`, `CompletableFuture`, or virtual threads propagate all `ThreadLocal`s automatically.
- Always clean up or restore context so workers do not leak data between tasks.
- Propagate security context only within the privilege scope and duration the task requires.

Propagating context across executors is part of asynchronous design. When each data type uses the right mechanism, is captured at submission time, and is restored after task completion, logs retain correlation metadata, traces stay intact, and tasks execute under controlled security contexts.

## References

- [SLF4J API — `MDC`](https://www.slf4j.org/apidocs/org/slf4j/MDC.html): reading, copying, setting, and clearing the MDC context map.
- [OpenTelemetry Java API — Context propagation](https://opentelemetry.io/docs/languages/java/api/): `Context.current`, `makeCurrent`, `wrap`, and propagating context across executors.
- [OpenTelemetry Java — `Context`](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/Context.html): task and executor wrapping APIs.
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html): `DelegatingSecurityContextRunnable` and `DelegatingSecurityContextExecutor`.
- [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html): ThreadLocalAccessor, ContextSnapshot, and propagation between imperative/reactive contexts.
- [Micrometer Context Propagation — Reference](https://docs.micrometer.io/context-propagation/reference/index.html): registry, snapshots, and context propagation integrations.
- [Java SE 21 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): task execution and executor lifecycle.
- [Java SE 21 API — `ThreadLocal`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html): values bound to individual Java threads.
