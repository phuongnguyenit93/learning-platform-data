# Preserving Context Across Thread Switches, Executors, and Asynchronous Processing

## Objectives and Context

A request entering Spring Boot may start on an HTTP server thread, call another service using an HTTP client, hand off work to an `ExecutorService`, create a `CompletableFuture`, run `@Async`, or push a message onto a queue for a worker to process later. A trace captures the complete journey only if all operations continue carrying the correct trace context.

In OpenTelemetry, context holds information associated with the current operation; most importantly for tracing, it holds the active span and trace context. Context is typically stored using a thread-bound mechanism in Java. When execution shifts to another thread, a thread pool may not carry the original request's context. As a result, an asynchronous span may become a new root span with no parent, or accidentally attach to another request if context is not restored properly.

This lesson focuses on preserving context within the same process across thread switches, and propagating context across process boundaries when using messaging. Examples apply to Java, Spring Boot, and Jaeger v2: applications use the OpenTelemetry API/SDK or Micrometer Tracing to create spans, export OTLP to Jaeger, and verify traces have proper parent–child relationships.

## Context, Span, and Scope in OpenTelemetry Java

`Context` is an immutable object carrying values attached to the current operation. In tracing, it typically holds the active span; it may also contain baggage and context data used by instrumentation. When creating a child span, the SDK uses the span in the current context as its parent per sampling and span creation rules.

Three essential APIs:

- `Context.current()` returns the context currently active on the present execution thread.
- `context.with(span)` creates a new context containing the specified span without mutating the old context.
- `context.makeCurrent()` sets the context as current within the bounds of a `Scope`; closing the Scope restores the previous context.

Example creating a span and making it current:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

void validateOrder(Tracer tracer) {
    Span span = tracer.spanBuilder("order.validate").startSpan();
    try (Scope scope = span.makeCurrent()) {
        // Spans created within this scope can use the current span as parent.
        validateItems();
    } catch (RuntimeException error) {
        span.recordException(error);
        throw error;
    } finally {
        span.end();
    }
}
```

`makeCurrent()` neither creates a span nor transfers context to another thread. It solely makes an existing context current on the present thread within a controlled scope. `try-with-resources` is critical: when the Scope closes, the prior context is restored even if the code throws an exception.

Do not keep a `Scope` open across multiple threads or across an incomplete asynchronous gap. A Scope is bound to the thread where it was opened; closing it on a different thread can cause errors or corrupt the thread's context state. When switching threads, pass the `Context` and open a new Scope in the target thread.

## Why Is Context Easily Lost When Using Thread Pools?

Suppose a request runs on thread `http-nio-8080-exec-1` and the current context holds span `GET /orders`. The application submits a task to pool `order-worker-2`. Worker threads are reused threads; they do not automatically inherit the `ThreadLocal` state of the submitting thread.

```text
HTTP thread                         Worker thread
GET /orders                        order-worker-2
Context = span A                   Context = root / stale context
       |
       +---- submit(task) --------> run task
                                    create span B
                                    B may lack parent A
```

If the task creates a span without restoring context, the new span may start a separate trace. If a library holds onto `ThreadLocal` without cleaning up, the thread pool also risks leaking stale context into the next request's task. Therefore, propagation must both **capture context at submission** and **restore context at execution**, then restore the thread's prior state once the task finishes.

## Using Context.wrap or Context.taskWrapping for Executors

OpenTelemetry Java provides wrappers to propagate context across asynchronous tasks. The simplest approach is to capture the current context and wrap a `Runnable` or `Callable` before submitting.

```java
import io.opentelemetry.context.Context;
import java.util.concurrent.ExecutorService;

void scheduleWork(ExecutorService executor) {
    Context parentContext = Context.current();

    executor.submit(parentContext.wrap(() -> {
        // The request's context at submission time is made current here.
        performAsyncWork();
    }));
}
```

`Context.wrap(Runnable)` returns a task that, when executed, sets the captured context as current, runs the body, and restores the previous context afterward. This approach suits wrapping a specific task or maintaining explicit control over capture timing.

If you want all tasks submitted through an executor to automatically carry the submitting thread's context, you can wrap the executor once:

```java
import io.opentelemetry.context.Context;
import java.util.concurrent.Executor;

Executor contextAwareExecutor = Context.taskWrapping(rawExecutor);
```

Then submit tasks normally:

```java
contextAwareExecutor.execute(() -> {
    performAsyncWork();
});
```

The wrapper captures context when `execute` is called and restores it when the task runs. Corresponding overloads exist for `ExecutorService` or `ScheduledExecutorService` in the OpenTelemetry Context API. Create the wrapper once during executor initialization rather than wrapping repeatedly in multiple layers per request.

## Preserving Context in CompletableFuture

`CompletableFuture` often executes callbacks on whichever thread completes the future or on a designated executor. When using `supplyAsync`, `runAsync`, or stages like `thenApplyAsync`, ensure callbacks run under the context of the request that registered the work.

Example capturing context and wrapping a `Supplier`:

```java
import io.opentelemetry.context.Context;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

CompletableFuture<Order> loadOrderAsync(Executor executor) {
    Context requestContext = Context.current();

    return CompletableFuture.supplyAsync(
            requestContext.wrapSupplier(() -> loadOrder()),
            executor);
}
```

With a multi-stage chain, each async callback must execute in the desired context. You can capture once and wrap the functions:

```java
Context requestContext = Context.current();

CompletableFuture.supplyAsync(
        requestContext.wrapSupplier(this::loadOrder), executor)
    .thenApplyAsync(
        requestContext.wrapFunction(this::calculateTotal), executor)
    .thenAcceptAsync(
        requestContext.wrapConsumer(this::publishResult), executor);
```

Do not assume every stage of a `CompletableFuture` uses the same thread. `thenApply` can run on the thread that completed the previous stage; `thenApplyAsync` without an explicit executor may use `ForkJoinPool.commonPool()`. When you need control over propagation and resources, specify an appropriate executor and wrap callbacks with the context to preserve.

Another option is using an executor already wrapped by `Context.taskWrapping`. When callbacks are submitted via this executor, context at submission time is captured. For complex future chains, clearly decide whether the context to preserve is the one at callback registration time or from the preceding stage, then inspect the resulting trace.

## Integrating with Spring `@Async`

`@Async` dispatches a method to another `TaskExecutor`. If the task needs to continue the caller request's trace, the executor must have a context propagation mechanism. Two common approaches are using the OpenTelemetry Context wrapper directly or using Spring/Micrometer Context Propagation.

### TaskDecorator using OpenTelemetry Context

Spring's `TaskDecorator` lets you wrap a task right before the executor executes it. For applications using OpenTelemetry Context, you can capture context at task submission time:

```java
import io.opentelemetry.context.Context;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;

@Configuration
class AsyncTracingConfiguration {

    @Bean
    TaskDecorator tracingTaskDecorator() {
        return task -> Context.current().wrap(task);
    }
}
```

Attach the decorator to the `ThreadPoolTaskExecutor` used by `@Async`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncExecutorConfiguration {

    @Bean(name = "applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor(TaskDecorator tracingTaskDecorator) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("application-async-");
        executor.setTaskDecorator(tracingTaskDecorator);
        executor.initialize();
        return executor;
    }
}
```

Ensure Spring actually uses this executor bean for `@Async`; if multiple executors exist, specify the qualifier in `@Async("applicationTaskExecutor")`. This TaskDecorator propagates OpenTelemetry `Context` directly. It does not automatically propagate every custom application `ThreadLocal`.

### TaskDecorator using Micrometer Context Propagation

Spring Framework provides `ContextPropagatingTaskDecorator` to capture and restore values registered in Micrometer Context Propagation. This approach is helpful in Spring Boot applications using Micrometer Observation/Tracing or having multiple context types to propagate.

```java
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Bean
TaskDecorator contextPropagatingTaskDecorator() {
    return new ContextPropagatingTaskDecorator();
}
```

The decorator can only propagate values that have a `ThreadLocalAccessor` registered in `ContextRegistry`. Confirm that your application's bridge/tracing integration registers the corresponding accessor for the context to propagate. Do not assume every `ThreadLocal` or every OpenTelemetry context is copied automatically just by adding the decorator.

Choose one consistent propagation mechanism per executor. If you both wrap tasks with `Context.current().wrap` and apply another decorator for the same context, understand the capture/restore order to avoid overwriting or redundant wrapping.

## Preserving Context in Reactor and Reactive Pipelines

Reactor can execute operators across multiple schedulers and threads. Reactor Context is a subscription-bound context mechanism, not a typical `ThreadLocal`. Therefore, calling `Context.current()` inside an arbitrary callback does not guarantee retrieving the request's span unless context has been bridged onto the current thread.

With Spring WebFlux or Reactor:

- Prefer instrumentation compatible with your running Reactor/Spring version, such as the OpenTelemetry Java agent or Micrometer Observation/Context Propagation integration.
- Keep subscription-scoped data in Reactor Context; do not store trace context in static variables or self-managed `ThreadLocal`s.
- If enabling Reactor/Micrometer automatic context propagation mode, confirm required accessors are registered and measure overhead.
- Avoid calling `makeCurrent()` around an operation returning a `Mono`/`Flux` and closing the Scope immediately. Pipelines normally execute later, so the Scope closes before callbacks run.
- For callbacks outside pipelines or library async APIs, use supported instrumentation or wrappers to capture/restore context at actual execution time.

Reactor Context and OpenTelemetry Context are two separate abstractions. A bridge is required between them; merely carrying metadata in both does not mean they synchronize automatically across all schedulers.

## Propagating Context Across Message Brokers

When a producer sends a message and a consumer processes it in another process, `ThreadLocal` cannot travel across the network with the message. The application must inject trace context into message metadata/headers. The consumer extracts headers to restore the parent context or create a span link relationship per the messaging model.

OpenTelemetry uses `TextMapPropagator` to inject/extract context into a carrier. The example below uses `Map<String, String>` as an intermediary carrier for illustration; Kafka headers, AMQP properties, or broker metadata serve as actual carriers.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapPropagator;
import java.util.HashMap;
import java.util.Map;

Map<String, String> headers = new HashMap<>();
TextMapPropagator propagator = openTelemetry.getPropagators().getTextMapPropagator();

propagator.inject(Context.current(), headers,
        (carrier, key, value) -> carrier.put(key, value));
```

With the W3C Trace Context propagator, the carrier may contain `traceparent` and `tracestate`; if baggage is enabled, the `baggage` header may also appear. Do not construct or modify `traceparent` strings manually when a propagator is available.

Consumer extracts context before processing:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;
import java.util.Map;

Context extracted = propagator.extract(
        Context.root(),
        headers,
        (carrier, key) -> carrier.get(key));

try (Scope scope = extracted.makeCurrent()) {
    processMessage();
}
```

In production applications, create a consumer span aligned with messaging semantic conventions and set the extracted context as parent or link according to the processing model. With a batch consumer, a batch may contain messages from multiple traces; the batch processing span may then need links to each message's context instead of arbitrarily picking one message as parent.

If using the Java agent or supported Kafka/RabbitMQ library instrumentation, the agent usually injects/extracts context automatically. Do not enable auto-instrumentation and manually inject/extract the same headers simultaneously without understanding how they integrate, as this can produce duplicate spans or overwrite context.

## W3C Trace Context and Baggage

W3C Trace Context defines headers for transmitting trace and span identifiers over HTTP. `traceparent` holds version, trace ID, parent span ID, and trace flags; `tracestate` can carry vendor info. The OpenTelemetry propagator reads these headers to continue the trace in the receiving process.

Illustrative header example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

Do not hardcode these values in applications. The propagator generates corresponding values from the active context and parses incoming headers. Upon receiving a valid trace context, the SDK can create child spans carrying the same `trace_id` and a parent span ID equal to the propagated span.

Baggage is key-value metadata propagated alongside context, commonly used to carry classification info across services. Baggage does not replace span attributes and can be transmitted across many services, so never place passwords, tokens, personal data, or sensitive payloads in baggage. Propagate only essential keys, cap size, and control forwarding across trust boundaries.

## Inspecting Propagation in Jaeger

Jaeger cannot repair a trace context that was already lost on the application side. When opening a trace, check:

- Whether the root span has the right `service.name` and contains child spans created by async tasks.
- Whether async spans share the same `trace_id` as the calling span or became a separate trace.
- Whether `parent_span_id` of the async span points to the expected span.
- Whether downstream HTTP calls show client/server span pairs with the same trace ID.
- Whether message consumers link to producer context via parent or span links per the model.
- Whether spans are duplicated due to both agent and manual instrumentation running together.

An example trace when context is preserved properly:

```text
checkout-service  SERVER  POST /checkout
  |
  +-- checkout-service  INTERNAL  reserve-inventory
  |     |
  |     +-- inventory-service  CLIENT  POST /reserve
  |           |
  |           +-- inventory-service  SERVER  POST /reserve
  |
  +-- checkout-service  INTERNAL  async.calculate-total
```

The `async.calculate-total` span runs on a worker thread yet remains nested under the checkout span. If that span has a different `trace_id` or lacks the expected parent, check context capture timing and executor wrappers. If downstream spans form a separate trace, inspect propagation headers, client instrumentation, and server extraction.

## Common Errors and Fixes

| Symptom | Common cause | Resolution |
|---|---|---|
| Async span becomes a new root span | Context was not captured before task submission | Use `Context.wrap`, `Context.taskWrapping`, or an appropriate `TaskDecorator`. |
| Async span attaches to a previous request | Thread pool retained stale `ThreadLocal` because Scope was never closed | Use `try-with-resources`, ensure wrapper restores context after the task. |
| `@Async` loses parent span | `TaskExecutor` lacks a decorator or decorator is not applied to the active executor | Check bean qualifiers and `TaskDecorator` configuration. |
| `CompletableFuture` loses context at a stage | Callback runs on common pool or future-completing thread | Specify an executor and wrap callbacks with captured context. |
| Reactor trace breaks after `publishOn`/`subscribeOn` | Confusing Reactor Context with `ThreadLocal` current context | Use Reactor-compatible agent/bridge and verify context propagation mode. |
| Producer has trace but consumer starts a new trace | Header not injected or consumer fails to extract | Check `traceparent`, propagators, and messaging instrumentation. |
| Batch consumer attaches all messages to one wrong parent | Batch contains messages from multiple traces | Use span links or a parent model aligned with semantic conventions. |
| Two span branches appear for the same call | Auto-instrumentation and manual instrumentation both run | Choose one instrumentation mechanism per operation. |
| Baggage or attributes contain sensitive data | Uncontrolled metadata propagation | Remove sensitive keys, restrict baggage, and filter at trust boundaries. |

## Verification Lab Workflow

1. Create a Spring Boot endpoint starting a `POST /checkout` span.
2. Inside the request, submit a `Runnable` through an executor wrapped with `Context.taskWrapping` or `Context.current().wrap`.
3. Inside the task, create a `checkout.async-work` span and end the span in `finally`.
4. Make a downstream HTTP call via an instrumented client, or send a message with propagation headers.
5. Open the Jaeger UI and search for traces under service `checkout-service`.
6. Confirm the async span has the same trace ID, proper parent–child relationship, and downstream spans continue the same trace.
7. Re-run with an unwrapped executor to observe the difference; do not use the unpropagated test setup in production.
8. Send multiple concurrent requests to detect context leaks across thread pool tasks.

When testing concurrency, do not verify only a single passing trace. Verify that spans from request A never appear under request B's trace, especially with reused thread pools. Every Scope must be closed and every callback must capture the exact context of the request owning the work.

## Operational Principles

- Capture context on the thread owning the request before submitting tasks.
- Restore context on the execution thread using a wrapper or a Scope with a clear lifecycle.
- Close Scopes in `finally` or `try-with-resources` to prevent context leaks across thread pools.
- Use `Context.taskWrapping` for shared executors or `Context.wrap` for individual tasks needing specific control.
- With `CompletableFuture`, designate an executor and wrap each async callback when preserving specific context.
- With Spring `@Async`, configure the proper `TaskExecutor` and `TaskDecorator`; confirm accessors/bridges if using Micrometer Context Propagation.
- With Reactor, respect Reactor Context and use compatible instrumentation/bridges instead of holding a Scope across reactive boundaries.
- With messaging, inject context into the carrier when publishing and extract when consuming; use links when a batch consumer handles multiple traces.
- Use W3C Trace Context consistently, restrict baggage, and never propagate sensitive data.
- Inspect trace ID, parent span ID, and span links in Jaeger to confirm actual propagation.

## Key Takeaways

OpenTelemetry Context in Java is typically bound to the current thread. Moving to a thread pool, `CompletableFuture`, or `@Async` does not guarantee context transfer. Capture context at submission time, restore it on the execution thread, and close Scopes to return the thread to its prior state. For Reactor, context is tied to the subscription and requires an appropriate bridge; for message brokers, context must be injected/extracted via headers or metadata because `ThreadLocal` cannot cross the network.

Jaeger displays the propagation results sent by applications. A trace whose spans share `trace_id`, exhibit logical parents/links, and carry accurate service attributes provides solid evidence that context has been preserved across asynchronous steps.

## References

- [OpenTelemetry Java – Context](https://opentelemetry.io/docs/languages/java/api/): Context, Scope, and context propagation APIs in Java.
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/): creating spans, context, and instrumentation integration.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): injecting/extracting context across service boundaries.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` formats.
- [Spring Framework – Context Propagation](https://docs.spring.io/spring-framework/reference/integration/observability.html): Micrometer Context Propagation and observability integration in Spring.
- [Spring Framework – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, `@Async`, and `TaskDecorator`.
- [OpenTelemetry – Messaging Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/messaging/): trace and span relationships for producer/consumer messaging.
