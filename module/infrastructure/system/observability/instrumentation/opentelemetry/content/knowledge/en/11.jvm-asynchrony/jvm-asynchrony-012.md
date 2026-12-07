# Combining Manual Context Propagation with Built-in Automatic Mechanisms

In a Java/Spring Boot application, OpenTelemetry context must follow work as a request passes through executors, `CompletableFuture`, `@Async`, Reactor, or message brokers. Context can be propagated explicitly in code—such as `Context.wrap()`, `Context.taskWrapping()`, or Spring `TaskDecorator`. The Java Agent and several instrumentation libraries can also automatically propagate context across supported executors and frameworks.

When a system already has automatic mechanisms active, adding manual wrappers everywhere can introduce multiple propagation layers and make it hard to tell where context is captured. Conversely, relying solely on automatic mechanisms when a custom executor is unsupported breaks traces. An effective approach is to map each asynchronous boundary, verify existing mechanisms on the exact runtime version, and add manual propagation only at gaps.

## 1. Distinguishing SDK initialization from automatic instrumentation

An application can initialize the OpenTelemetry SDK via the Java Agent, Spring Boot starter/autoconfiguration, or programmatic SDK configuration. Having the SDK initialized does not imply every asynchronous call is instrumented and propagates context.

- **SDK/autoconfiguration** configures providers, samplers, processors, readers, exporters, `Resource`, and propagators.
- **Automatic instrumentation** observes supported frameworks/libraries and can create spans, inject/extract context, or propagate context across executors.
- **Manual propagation** uses OpenTelemetry APIs or framework extension points to carry context across boundaries not covered automatically.

The Java Agent uses bytecode instrumentation to support many common libraries and executors. Coverage depends on agent version, library version, executor type, and configuration. A Spring Boot starter can autoconfigure the SDK and certain built-in instrumentations; do not assume merely adding the starter automatically propagates context across custom executors or callbacks.

Therefore, before writing code, determine whether the application uses the Java Agent, starter, programmatic SDK, or a mix. Then check the actual instrumentation list and versions to see which boundaries are already handled.

## 2. An asynchronous boundary needs one clear context propagation mechanism

In-process context propagation captures context on the submitting thread and restores it while the task runs on a worker. Automatic mechanisms perform this when an executor is supported. Otherwise, application code can wrap tasks with `Context.wrap()` or use an executor wrapper.

```mermaid
flowchart TD
    A[Request thread: current span] --> B{Is executor auto-instrumented?}
    B -->|Yes| C[Instrumentation auto-captures and restores Context]
    B -->|No| D[Application code captures Context]
    D --> E[Context.wrap or TaskDecorator]
    C --> F[Worker thread executes task in Context]
    E --> F
    F --> G[Child spans and logs preserve trace context]
```

The goal is for the worker to see the right context at task submission time. Propagation itself does not create new spans; spans appear only if automatic instrumentation or application code creates them. Wrappers also do not transmit context over the network: HTTP and messaging require inject/extract over a carrier.

## 3. Checking automatic mechanisms before adding wrappers

With the Java Agent, verify that the specific executor or framework falls under the instrumentation coverage of the running version. Commonly supported types may include standard implementations of `Executor`, `ExecutorService`, scheduled executors, `CompletableFuture`, and async frameworks. Do not assume every custom implementation, internal library, or homegrown callback is recognized.

With Spring Boot, identify precisely which executor `@Async` uses. An application may have multiple `TaskExecutor` beans, Spring's default executor, library-created executors, and separately declared executors. Configuring one bean does not mean all tasks execute through it.

A short verification workflow:

1. Record the exact agent/starter/SDK and versions in use.
2. Identify the actual executor at each call site: `ExecutorService`, `ThreadPoolTaskExecutor`, common pool, or custom executor.
3. Initiate a request with a parent span, submit a task, and verify the worker span has the same trace ID and right parent span ID.
4. Repeat for `CompletableFuture`, `@Async`, and custom code paths if used by the application.
5. Also check baggage and log correlation if those components depend on context.

If testing shows automatic mechanisms already propagate context accurately, do not add a manual wrapper for that same boundary. If context is lost, pinpoint the unsupported executor or callback and add propagation there.

## 4. When to rely on automatic propagation?

Prefer automatic instrumentation when the library and version in use are fully supported. This reduces adapter boilerplate in application code, stays consistent across call sites, and often handles framework internals invisible to business code.

Typical suitable cases:

- The Java Agent already instruments the executor in use and tests confirm context propagates.
- HTTP clients/servers or messaging clients are instrumented and handle inject/extract themselves.
- Reactive frameworks have compatible instrumentation bridging Reactor Context with OpenTelemetry Context.
- Libraries are upgraded to versions covered by supported instrumentation.

Do not add `Context.wrap()` merely because you see code running on another thread. First confirm whether context is actually lost. An unnecessary wrapper adds complexity and might capture a different context from the one managed by automatic instrumentation.

## 5. When is manual propagation needed?

Manual propagation fits when the application crosses a boundary that automatic instrumentation does not support or cannot configure:

- Internal or custom executors written by the application.
- Callbacks stored and invoked later at another time.
- Library asynchronous APIs lacking corresponding instrumentation.
- Tasks handed across internal abstractions unrecognized by the agent.
- Applications not running the Java Agent that must propagate context across thread pools themselves.

In these cases, place wrappers at the task submission site or at official framework extension points. Never scatter `Context.current()` throughout every business method; capture context at the execution-handoff boundary while the parent span is still current.

## 6. Context.wrap() for a specific task

`Context.wrap(Runnable)` and `Context.wrap(Callable)` wrap a single task with an existing context. This is clean when only a few call sites require manual propagation:

```java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    processOrder(orderId);
}));
```

With `Callable`, results and exceptions follow the callable contract:

```java
Context captured = Context.current();

Future<Invoice> future = executorService.submit(
    captured.wrap(() -> invoiceService.generate(orderId)));
```

Context is captured when `wrap()` is called. Therefore, perform this on the submitting thread while the desired context is still current. Calling `Context.current()` inside the runnable after the worker starts reads only the worker's context and does not restore the originating request's context.

When a task creates a span manually, place the entire span creation inside the wrapped runnable:

```java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span span = tracer.spanBuilder("order.rebuild_projection")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        projectionService.rebuild(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}));
```

The wrapper makes the parent context current; `startSpan()` uses that context as its default parent; `makeCurrent()` sets the new span as current for nested calls and logs inside the task. Both scopes must be restored in reverse order.

## 7. Wrapping an executor instead of individual tasks

If multiple call sites share an executor that is not auto-instrumented, you can create an executor wrapper. `Context.taskWrapping()` wraps `Executor`, `ExecutorService`, or `ScheduledExecutorService` to capture the current context per task submission:

```java
Executor contextAwareExecutor = Context.taskWrapping(delegateExecutor);
```

With `ExecutorService`:

```java
ExecutorService contextAwareService =
    Context.taskWrapping(delegateExecutorService);
```

Unlike capturing one fixed `Context` and reusing it for every task, a wrapped executor captures context at each submission. This matters when one pool handles request A, request B, and requestless background tasks.

Wrap the executor once at the composition root or dependency configuration layer. Do not re-wrap an executor already covered by agent or framework propagation without a clear reason and tests. When substituting an executor with a wrapper, preserve pool sizing, shutdown ownership, rejection policies, and operational metrics of the underlying executor.

## 8. Spring TaskDecorator for Spring-managed executors

With `ThreadPoolTaskExecutor`, `TaskDecorator` is the extension point for wrapping runnables before execution. Use it when the executor is not automatically covered by the Java Agent:

```java
@Bean
public TaskDecorator openTelemetryTaskDecorator() {
    return task -> Context.current().wrap(task);
}

@Bean(name = "applicationTaskExecutor")
public ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryTaskDecorator) {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(500);
    executor.setTaskDecorator(openTelemetryTaskDecorator);
    return executor;
}
```

When Spring invokes the decorator while preparing a task, `Context.current()` is read on the submitting thread. The wrapper restores that context on the worker. Verify that `@Async` methods or callers actually wire into the `applicationTaskExecutor` bean; if Spring picks another executor, this decorator will not apply to those tasks.

If the application already uses a `TaskDecorator` for MDC or another context, compose decorators in a clear order. Each decorator must capture state on the submitting thread and restore prior state after the task finishes. Never overwrite an existing decorator without checking its function.

## 9. Coordinating when the Java Agent and manual wrappers coexist

The Java Agent and manual wrappers can coexist in one application, provided it is intentional. For example, the agent automatically propagates context across standard `ThreadPoolExecutor`s while a custom executor is wrapped manually. That is boundary-by-boundary coordination and is straightforward to maintain.

If both the agent and `TaskDecorator` wrap the same task, two wrapper layers can form. Double-wrapping by itself does not necessarily create duplicate spans because wrappers only manage context; however, it is usually redundant and can obscure capture/restore timing, especially if layers capture context at different moments or carry additional context logic.

Follow these guidelines:

- Designate one mechanism responsible for propagation per executor boundary.
- Add manual wrappers only when tests show auto-instrumentation does not propagate context or when explicitly required.
- Never create new spans inside a decorator merely to "compensate" for propagation; decorators should manage context only.
- Do not manually inject/extract HTTP headers if HTTP client/server instrumentation already handles it.
- If keeping both auto and manual wrappers is unavoidable, test trace ID, parent span ID, baggage, and post-exception context restoration.
- Document why a manual wrapper exists so it can be removed once an agent upgrade covers that boundary.

## 10. Spring Boot starter is not the same as the Java Agent

The Spring Boot starter and the Java Agent integrate differently. The starter typically uses Spring auto-configuration to build the SDK and application beans. The Java Agent uses runtime instrumentation to observe many libraries without declaring beans for each.

An application may use the starter for the SDK and built-in instrumentations, while specific executor propagation still depends on included modules. If the starter does not instrument the executor in use, `TaskDecorator` or `Context.taskWrapping()` may be the right addition. If running the Java Agent and the executor is already agent-supported, a manual decorator may be unnecessary.

Never decide based solely on "the application already has OpenTelemetry dependencies." Check the integration type, instrumentation module list, Spring/agent versions, and actual traces of asynchronous tasks.

## 11. Reactor and non-thread-pinned context models

In Spring WebFlux/Reactor, a request can traverse multiple threads during processing. Reactor has its own `Context`, while OpenTelemetry has `io.opentelemetry.context.Context`. These are two distinct context types.

For reactive pipelines, prefer Reactor-compatible instrumentation and library-supported context bridges. Do not assume `ThreadLocal` or a `TaskDecorator` on an arbitrary executor resolves all reactive boundaries. When integrating manually, define clearly where transitions between Reactor Context and OpenTelemetry Context occur, and avoid storing active spans in `ThreadLocal` outside signal lifecycles.

When the Java Agent already instruments Reactor, test propagation across your actual operators and schedulers before adding manual `Context` wrappers. For custom pipelines or unsupported schedulers, use integration mechanisms matching your deployed Reactor and OpenTelemetry versions.

## 12. Combining OpenTelemetry Context with SecurityContext and MDC

`Context.wrap()` propagates only OpenTelemetry Context. It does not automatically copy all `ThreadLocal`s or framework states. A task might keep trace context yet lose Spring Security's `SecurityContext`, custom MDC entries, locale, or transaction context.

If a task requires multiple context types, coordinate dedicated mechanisms:

| State | Mechanism to consider |
|---|---|
| OpenTelemetry spans and baggage | `Context.wrap()`, `Context.taskWrapping()`, or auto-instrumentation |
| Spring Security | `DelegatingSecurityContextExecutor`, `DelegatingSecurityContextRunnable`, or Spring Security mechanisms |
| Logging framework MDC | Logging instrumentation or an MDC capture/restore decorator |
| Reactor Context | Compatible Reactor instrumentation / context propagation |
| Transaction context | Framework transaction propagation and actual transaction boundaries |

When combining multiple decorators, ensure each restores prior state in `finally` or an equivalent wrapper. Do not use baggage as a replacement for `SecurityContext`, and never transmit tokens or credentials via trace metadata.

## 13. HTTP and messaging: avoiding double inject/extract

Thread boundaries inside the JVM use `Context.wrap()` or executor decorators. Process boundaries use propagators over protocol carriers. For HTTP, client instrumentation injects `traceparent`/`tracestate` and server instrumentation extracts them. For messaging, producer/consumer instrumentation can propagate context through message headers.

If the agent or client library already handles inject/extract, do not call `TextMapPropagator.inject()` or `extract()` a second time on the same carrier without a specific reason. Double injection can overwrite metadata or produce unpredictable headers; double extraction can produce spans with unintended parents.

For custom transports without instrumentation, use `TextMapPropagator` alongside `TextMapSetter` and `TextMapGetter`. Clarify the carrier, propagation format, and where spans start on the receiving side. For batches of messages from multiple traces, extract each message's context and use span links when one batch span relates to multiple sources.

## 14. Avoiding duplicate spans when supplementing manually

Propagation and span creation are separate concerns. An executor wrapper does not create spans; it only ensures spans created inside the task have the right parent context. If the Java Agent already creates spans for HTTP, JDBC, or framework calls, manual code should not wrap the exact same operation in another span unless it adds distinct business meaning.

When adding manual instrumentation:

- Create spans for business steps not described by the agent, such as `order.validate`.
- Let automatic instrumentation manage HTTP server/client or JDBC spans when supported.
- Inspect the span tree before adding new spans.
- Use `SpanKind` fitting the role; do not create fake `SERVER`/`CLIENT` spans just to propagate context.
- End spans in `finally` and close `Scope`s with `try-with-resources`.

If a trace shows two nearly identical spans for one HTTP request or one executor task, inspect both agent instrumentation and manual code before adjusting exporters or the Collector.

## 15. Testing to confirm which mechanism is active

A good test verifies parent context inside the worker rather than merely confirming task completion. Use the test SDK or an in-memory exporter to capture spans, then execute the same workflow across supported configurations.

Scenarios to verify:

1. Without the Java Agent, tasks use manual wrappers and child spans keep the right trace ID and parent span ID.
2. With the Java Agent, supported executors propagate context automatically without manual decorators.
3. Unsupported custom executors use manual wrappers.
4. `CompletableFuture` runs across async stages and chosen executors.
5. Spring `@Async` uses the expected `TaskExecutor` and `TaskDecorator`.
6. Tasks throw exceptions; worker context is still restored.
7. Two distinct requests share a pool; request B's task never receives request A's context.
8. Baggage and log correlation stay accurate within task boundaries.
9. If the app uses Reactor, context survives supported schedulers/operators.
10. If tasks invoke HTTP or publish messages, carrier propagation happens once and downstream gets the right parent.

Specific fields to assert:

- The worker span's `trace_id` must match the captured context's trace.
- `parent_span_id` must match the span that was current at submission time, unless the app deliberately selected another parent.
- The worker span must have the right name and kind; wrappers must not emit extra spans.
- After the task finishes, `Span.current()` on the worker must revert to its prior context.
- Logs inside the task contain trace fields only when logging integration is configured and a span/context is current.

## 16. Diagnosing coordination issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Worker task has no parent | Executor not auto-instrumented and lacks manual wrapper | Verify agent support, then add `Context.wrap()` or a decorator |
| Worker span has a stale parent | Context captured at wrong time or executor wrapper holds a fixed context | Capture on each submission while request span is current |
| Span appears twice | Both agent and app code instrument the operation | Inspect span tree and remove duplicate instrumentation |
| Multiple wrapper layers yet trace is correct | Both auto-instrumentation and decorator wrap the task | Pick one mechanism for the boundary after verification unless both are needed |
| `@Async` ignores decorator | Method runs on a different executor bean | Check qualifier, bean name, and actual executor |
| Trace accurate yet `SecurityContext` lost | Only OpenTelemetry Context was propagated | Add Spring Security's dedicated propagation mechanism |
| Trace accurate yet custom MDC lost | Logging context not propagated | Check logging instrumentation or MDC decorator |
| Reactor chain loses context | `ThreadLocal` wrapper applied at wrong boundary | Use compatible Reactor/OpenTelemetry context integration |
| Downstream starts separate trace | HTTP/message propagation missing or double-injected/extracted | Check instrumentation and carriers across every hop |
| Baggage lost while spans stay linked | Baggage propagator or context values not configured | Inspect baggage in `Context` and active propagators |

When a bug occurs on only one executor, do not rewrite the entire SDK configuration. Isolate that boundary, check auto-instrumentation on your exact version, and add a wrapper at submission if needed. When upgrading the agent or framework, re-run propagation tests to spot where new automatic coverage now handles executors previously wrapped manually.

## 17. Boundary-by-boundary rollout workflow

You can follow this sequence for a Spring Boot application:

1. **Inventory executors:** `ThreadPoolTaskExecutor`, `ExecutorService`, `ScheduledExecutorService`, `CompletableFuture`, Reactor schedulers, and library-created executors.
2. **Identify auto-instrumentation:** record agent/starter versions and supported boundaries.
3. **Test before changing code:** create a parent request span, run tasks, and observe parent spans in workers.
4. **Fill specific gaps:** use `Context.wrap()` for single tasks, `Context.taskWrapping()` for executors, or `TaskDecorator` for Spring executors.
5. **Coordinate other contexts:** handle `SecurityContext`, MDC, or Reactor Context with dedicated mechanisms if needed by tasks.
6. **Check for duplicate spans:** confirm wrappers only propagate context without adding spans; leave supported operations to automatic instrumentation.
7. **Verify downstream:** confirm HTTP/message inject/extract works accurately without duplication.
8. **Monitor production:** watch for split traces, duplicate spans, log correlation, and export errors after deployment.

When the agent or framework is upgraded, review manual wrappers. If new automatic mechanisms propagate context properly, redundant wrappers can be retired once tests confirm. If a boundary remains custom or unsupported, keep a tested adapter and document propagation ownership clearly.

## 18. Design principles

Choose the context propagation mechanism boundary by boundary. Rely on automatic instrumentation where the executor/framework and version are supported; use `Context.wrap()`, `Context.taskWrapping()`, or Spring `TaskDecorator` for remaining gaps. Never assume having the SDK or starter means every task propagates context automatically, and never add manual wrappers before checking automatic behavior.

Keep one clear owner responsible for propagation at each boundary, capture context at submission time, restore context within task scope, and verify context cleanup after exceptions. Coordinate `SecurityContext`, MDC, and Reactor Context separately, and let HTTP/message instrumentation manage inject/extract where supported. This allows Java/Spring Boot applications to leverage built-in instrumentation while cleanly covering custom executors, preserving continuous traces, and avoiding duplicate spans or context leakage.
