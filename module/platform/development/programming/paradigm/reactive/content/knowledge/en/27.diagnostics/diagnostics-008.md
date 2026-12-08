# Distributed Tracing Across Asynchronous Boundaries

In a reactive application, a single request may pass through multiple operators, switch schedulers, make HTTP calls, be written to a broker, and continue processing in another consumer. Each step can execute on a different thread and at a different time. When a request is slow or fails, isolated logs from individual components are rarely enough to answer: where did the request start, which services did it traverse, how long did each leg take, and at which step did the error occur?

**Distributed tracing** solves this problem by linking related operations into a single trace. Each significant operation is represented by a span with a start time, end time, causal relationship, attributes, and status. Trace context is propagated across HTTP, message broker, and asynchronous execution boundaries so downstream components can continue the original trace.

In Project Reactor, `Mono` and `Flux` compose asynchronous operations; `publishOn`, `subscribeOn`, `flatMap`, and event sources can introduce multiple execution boundaries. Switching threads must not break trace relationships. This lesson belongs to the **Diagnostics** chapter of `REACTIVE_PROGRAMMING`, focusing on maintaining tracing context from the initial request through callbacks, schedulers, services, and message-processing consumers.

## Traces, Spans, and Causal Relationships

A trace is a graph of related spans, typically representing an execution journey starting from a request or event. Each span describes a timed operation, for example:

- Receiving an HTTP request at the Order API.
- Querying the database to read an order.
- Calling the Payment Service over HTTP.
- Publishing `OrderPlaced` to a broker.
- A consumer receiving the message and updating inventory.

Common identifiers:

| Component | Meaning |
|---|---|
| `traceId` | Trace identifier; spans belonging to the same journey share a trace ID |
| `spanId` | Unique identifier of a span within a trace |
| `parentSpanId` | The parent span that causally created or triggered the current span |
| `traceFlags` | Flags in the trace context, typically including sampled state |
| `tracestate` | Additional vendor/tracing-system-specific state data |
| `baggage` | Key/value pairs propagated along the journey, when permitted by policy |

Example trace for a request checking order status:

```mermaid
flowchart TD
    A[HTTP server span: GET /orders/42] --> B[DB client span: SELECT order]
    A --> C[HTTP client span: GET payment]
    A --> D[Producer span: publish OrderViewed]
    D --> E[Consumer span: process OrderViewed]
    E --> F[DB client span: update view counter]
```

Child spans do not have to run nested on the same thread. A span may be started when sending a message, and the consumer span may start milliseconds or minutes later. Parent-child relationships describe causality, not synchronous call-stack nesting.

In batch processing or fan-in scenarios, a span may depend on multiple messages/trace contexts. In such cases, the tracing model can use **span links** to associate a processing span with multiple source spans instead of assuming a single parent. Choosing between a parent and a link depends on messaging semantics and the conventions adopted by the system.

## Why Do Asynchronous Boundaries Easily Lose Trace Context?

In traditional imperative code, some libraries store request state in `ThreadLocal`, such as logging MDC or tracing context. This relies on the assumption that an operation continues on the same thread or that the library copies context when switching threads.

Reactive pipelines do not guarantee that assumption:

- `publishOn` shifts downstream callbacks onto another worker.
- `subscribeOn` changes where subscription and the source begin executing.
- `flatMap` can run multiple inner Publishers concurrently.
- HTTP client, broker, or scheduler callbacks can run on library-managed threads.
- Messages are queued and processed after the original request has finished.

If trace context lives only in `ThreadLocal`, callbacks on another thread may not see the current span. Common consequences include traces splitting into disconnected traces, logs missing `traceId`, or child spans attaching to the wrong parent. Manually passing a `traceId` variable into a few lambdas also fails to cover full lifecycle, parent spans, sampling, and network propagation.

## Distinguishing Trace Context, Correlation ID, and Business ID

These three identifiers serve different purposes:

| Identifier | Purpose | Example |
|---|---|---|
| Trace ID | Links technical spans within one observability journey | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Correlation ID | Links logs/messages belonging to the same workflow by application convention | `corr-order-flow-847` |
| Business ID | Identifies a business entity | `order-847` |

A single trace can span multiple orders or messages; conversely, one order can appear across multiple distinct traces, such as order creation, payment, and shipping as separate journeys. Therefore, do not use `orderId` as a trace ID or assume a correlation ID replaces standard trace context.

Business IDs are great for searching business logs or records. Trace IDs are great for opening a trace and viewing relationships between spans. Correlation IDs are helpful when a business workflow spans multiple traces or needs to tie steps together outside a single runtime trace.

## W3C Trace Context: Propagation Format Across Boundaries

W3C Trace Context defines how to propagate tracing context over HTTP via standard headers, most importantly:

- `traceparent`: carries version, trace ID, parent ID, and trace flags.
- `tracestate`: carries additional state according to participating tracing systems.

An illustrative `traceparent` looks like:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Segments are hyphen-delimited: version `00`, trace ID, parent span ID, and flags `01`. This is a format illustration; applications should not manually concatenate strings or synthesize trace IDs from UUIDs. Use an OpenTelemetry propagator or library instrumentation to inject and extract context properly.

When an HTTP client is instrumented, the tracing library usually injects `traceparent` and `tracestate` into outbound requests automatically. The receiving server extracts the context to create a child server span. Exact configuration depends on stack and versions, but the principle is that all components must share the same propagation standard.

## Reactor Context and ThreadLocal Have Different Roles

Reactor provides `Context` bound to a subscription. Context is neither a global map nor a `ThreadLocal`; it propagates along a pipeline's subscribe path. Operators can read context using `deferContextual` and write metadata using `contextWrite`.

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> response = Mono.deferContextual(context -> {
    String correlationId = context.get("correlationId");
    return Mono.just("handled request " + correlationId);
}).contextWrite(Context.of("correlationId", "corr-847"));
```

`contextWrite` sets the context for the subscription; `deferContextual` reads that context when the source is subscribed to. Because context travels with the subscription, it does not depend on which thread runs a callback. Remember the propagation direction: `contextWrite` affects operators upstream of it in the subscription chain, not operators downstream (to its right when reading left-to-right).

Example testing context across a scheduler boundary:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.context.Context;
import reactor.test.StepVerifier;

Mono<String> pipeline = Mono.just("request")
    .publishOn(Schedulers.parallel())
    .flatMap(value -> Mono.deferContextual(ctx ->
        Mono.just("processed-" + ctx.get("correlationId"))
    ))
    .contextWrite(Context.of("correlationId", "corr-847"));

StepVerifier.create(pipeline)
    .expectNext("processed-corr-847")
    .verifyComplete();
```

The context value remains readable inside the pipeline after switching schedulers. This is Reactor's context mechanism; making `ThreadLocal`-based MDC or tracing APIs see that context requires an appropriate bridge/instrumentation.

Do not store entire request objects or sensitive data in Reactor Context. Context suits small subscription-scoped metadata such as a correlation ID, authenticated tenant ID, or trace context. Avoid using it as shared mutable state.

## Integrating Tracing in Spring WebFlux

In Spring Boot WebFlux applications, the sustainable approach is usually Micrometer Observation / Micrometer Tracing or OpenTelemetry instrumentation rather than manually adding headers in every controller. When tracing is properly configured:

1. HTTP server instrumentation creates a span for the inbound request.
2. Trace context is bound to the request's execution context.
3. Instrumented HTTP clients create client spans and inject trace context into outbound requests.
4. Logging correlation can populate `traceId` and `spanId` in MDC when context propagation is enabled and configured properly.
5. An exporter sends spans to an observability backend such as OpenTelemetry Collector or a tracing backend.

With Spring Boot, common dependencies include Actuator, the appropriate Micrometer Tracing bridge (e.g., the OpenTelemetry bridge), and the corresponding OTLP exporter/registry. Let Spring Boot's dependency management coordinate compatible versions; avoid manually mixing incompatible versions of Micrometer, Reactor, and OpenTelemetry.

Example of a service calling `WebClient`:

```java
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
class PaymentClient {
    private final WebClient webClient;

    PaymentClient(WebClient.Builder builder) {
        this.webClient = builder
            .baseUrl("http://payment-service")
            .build();
    }

    Mono<PaymentStatus> getStatus(String paymentId) {
        return webClient.get()
            .uri("/payments/{id}", paymentId)
            .retrieve()
            .bodyToMono(PaymentStatus.class);
    }
}
```

This code does not create `traceparent` headers manually. When the `WebClient.Builder` and tracing instrumentation are configured in the application, client instrumentation creates spans and injects context automatically. If you instantiate `WebClient` manually bypassing the instrumented builder or use an uninstrumented HTTP client, propagation may break; verify configuration and actual traces.

### Do Not End Spans at Assembly Time

A common mistake is starting a span during pipeline assembly and closing it immediately after returning the Publisher:

```java
// Incorrect lifecycle: the Publisher may not have finished running when the span is closed.
Span span = tracer.nextSpan().name("load-payment").start();
Mono<PaymentStatus> result = paymentClient.getStatus(id);
span.end();
```

Assembly only builds the pipeline description. Work may start later upon subscription and complete asynchronously. A span must cover the execution interval being observed, even if it ends with an error or cancellation. Prefer Reactor-aware instrumentation; if creating spans manually, manage their lifecycle using reactive signals (`doOnError`, `doFinally`, or reactive observation APIs), and ensure context is properly restored in callbacks.

Do not keep a `ThreadLocal`-based `Scope` open across an asynchronous pipeline. A `Scope` should only wrap synchronous code running on the current thread; context must travel through reactive-aware propagation.

## Context Propagation Across Schedulers

Reactor Context and tracing context must be bridged when tracing libraries rely on `ThreadLocal`/MDC. Modern versions of Reactor and Micrometer support context propagation through corresponding integrations. Depending on versions and configuration, an application may need to enable automatic context propagation or use provided operators/bridges.

With Reactor versions supporting automatic context propagation, an application can enable the hook at startup:

```java
import reactor.core.publisher.Hooks;

// Execute once during application startup, before creating pipelines.
Hooks.enableAutomaticContextPropagation();
```

This hook helps restore `ThreadLocal` values registered with the context-propagation library whenever reactive callbacks execute. It does not automatically propagate arbitrary `ThreadLocal`s, replace HTTP/broker client instrumentation, or make mutable state thread-safe. Enable it only when supported by your versions and integrations; verify with tests across `publishOn`, `subscribeOn`, and asynchronous callbacks.

If you only need business metadata, Reactor Context is usually sufficient and clearer than relying on MDC. MDC is a thread-bound logging mechanism; Reactor Context is subscription-bound. A bridge synchronizes the two during callbacks, but they should not be treated as the same kind of state.

## Propagating Trace Context Through Message Brokers

HTTP requests have responses tied to relatively short processing windows. Message brokers introduce an even clearer asynchronous boundary: the producer may finish before the consumer starts. Trace context must be serialized into message headers on publish and extracted on consume.

High-level flow:

```mermaid
sequenceDiagram
    participant API as Order API
    participant B as Broker
    participant C as Inventory Consumer
    API->>API: Create producer span
    API->>B: Publish message + traceparent
    API-->>API: End request/producer span
    B->>C: Deliver message + headers
    C->>C: Extract context, create consumer span
    C->>C: Process inventory
```

For a single message, the consumer span usually has a causal relationship to the producer span. For batches containing multiple messages, span links can connect the consumer span to multiple source contexts. This accurately reflects that a batch consumer does not necessarily have a single parent.

### Injecting Context into Headers with OpenTelemetry

If a broker client is not auto-instrumented, an OpenTelemetry propagator can inject trace context into a header map. Illustrative injection snippet:

```java
import java.util.HashMap;
import java.util.Map;
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;

Map<String, String> headers = new HashMap<>();
TextMapSetter<Map<String, String>> setter = Map::put;

GlobalOpenTelemetry.getPropagators()
    .getTextMapPropagator()
    .inject(Context.current(), headers, setter);

// Attach headers to the message according to the broker client's API.
```

`Context.current()` must hold the producer span's context at injection time. If this snippet runs inside a reactive callback where context was not restored, headers may lack the desired parent. Use broker instrumentation when available; if injecting manually, call it at the publish boundary after establishing the right tracing context.

### Extracting Context at the Consumer

The consumer reads headers and extracts context before starting its processing span:

```java
import java.util.Map;
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;

TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier == null ? null : carrier.get(key);
    }

    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier == null ? java.util.List.of() : carrier.keySet();
    }
};

Context parent = GlobalOpenTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), headers, getter);

Tracer tracer = GlobalOpenTelemetry.getTracer("inventory-service");
Span span = tracer.spanBuilder("inventory.process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(parent)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    processMessage(message);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

This is a synchronous processing example inside a consumer callback; `GlobalOpenTelemetry` and `tracer` come from the configured OpenTelemetry SDK, while `headers` and `message` are supplied by the broker adapter. If `processMessage` returns a `Mono` or `Flux`, do not close the span immediately when the method returns the Publisher. Use reactive instrumentation or manage the span along the Publisher's terminal lifecycle while ensuring context propagates through callbacks. Broker APIs and header carrier types vary; swap only the adapter part while keeping the standard propagator inject/extract pattern.

Do not serialize entire Java `Context` objects across a broker. Only serialize standard carriers like `traceparent`, `tracestate`, and permitted baggage. The consumer constructs a fresh runtime context from the received headers.

## Retries, Redeliveries, and Trace Relationships

Retries can happen at several layers:

- Reactor retry resubscribes to a Publisher within the same process.
- HTTP client retry issues another call to a remote service.
- Broker redelivery resends a message after a consumer fails to acknowledge.
- A job scheduler may re-run a task at a later time.

Not every retry should create an entirely separate trace. If a retry is part of the same request journey, attempts can usually be represented as child spans or distinct spans within the same trace. If a message is redelivered after a long delay or via an independent workflow, how traces are linked depends on policy and whether the broker preserves trace context. Either way, preserve attempt number, message ID, and correlation ID to distinguish processing attempts.

When a consumer receives a duplicate message, each delivery can create a new span to observe that attempt. Business IDs and idempotency keys identify that it belongs to the same business operation, while trace ID identifies which trace a technical attempt belongs to. Never use trace IDs for message deduplication.

When handling errors, record exceptions and error status on the appropriate span. Cancellation is not necessarily an error: a client might cancel by leaving a page or no longer needing the request. Timeouts, dependency failures, and cancellations should be distinguished so dashboards do not misreport error rates.

## Baggage and Sensitive Data

Baggage consists of key/value pairs that can propagate alongside trace context across services. It is useful for small metadata such as tenant classification or experiment cohorts under clear policies. However, baggage can cross networks and be read by multiple services; never place passwords, access tokens, emails, card numbers, personal data, or business payloads into baggage.

Do not promote every baggage entry into span attributes or metric labels. High-cardinality attributes raise backend costs and can leak data. Record only attributes useful for diagnostics, vetted, and governed by retention rules.

If a tenant ID must be propagated, validate it on the server; do not trust client-supplied values merely because they arrive in baggage. Trace context is for observability, not authentication or authorization.

## Sampling and Tracing Overhead

Tracing every request and every span can produce massive data volumes. Sampling decides which traces are recorded and exported. Head sampling usually decides early at the start of a trace; tail sampling can decide after observing multiple spans, such as retaining traces with errors or high latency.

Sampling affects trace completeness: a child span cannot guarantee a complete trace if its parent was not sampled or context was lost. Systems should apply consistent policies across services and respect the sampled flag in trace context. When investigating rare bugs, tail sampling or temporarily raising sampling rates in a controlled manner can help.

Tracing must balance diagnostic value, CPU/network/storage overhead, and data policies. Avoid creating spans for every small operation inside a large loop if they add no useful insight. Reserve spans for meaningful boundaries: requests, dependency calls, publish/consume, batches, or critical business tasks.

## Reading Traces to Troubleshoot Across Asynchronous Boundaries

When a trace has broken spans or high latency, check in order:

1. **Ingress span:** did server instrumentation recognize the request? Does it have a valid trace ID and parent context?
2. **Scheduler boundary:** after `publishOn`/`flatMap`, are log correlation and current span still intact?
3. **HTTP client:** is there a client span, was `traceparent` injected, and did the target server continue the same trace?
4. **Publish message:** does the producer span carry a message ID and trace context headers?
5. **Consumer:** did the consumer extract headers and create a properly linked span? Does a gap between publish and consume reflect broker queue delay?
6. **Consumer dependencies:** which database or HTTP span accounts for most of the duration?
7. **Terminal signal:** did the span end in success, error, timeout, or cancellation? Were there retries or redeliveries?

A time gap between producer and consumer is not necessarily a propagation bug. It may be the time the message sat in the queue. If a consumer span appears with a different trace ID, check headers, instrumentation, and context propagation before concluding the broker stripped the trace.

If logs contain a `traceId` while the backend lacks the corresponding span, inspect sampling, exporters, and telemetry export errors. If the span exists while logs lack a trace ID, inspect the MDC bridge and logging context propagation. Tracing, logging, and metrics complement each other; none completely replaces the other two.

## Testing Reactor Context Across Asynchronous Boundaries

The first test should confirm that subscription-scoped metadata remains readable after a pipeline switches schedulers:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class ContextPropagationTest {
    @Test
    void keepsSubscriptionContextAcrossPublishOn() {
        Mono<String> pipeline = Mono.just("request")
            .publishOn(Schedulers.parallel())
            .flatMap(value -> Mono.deferContextual(ctx ->
                Mono.just("done-" + ctx.get("correlationId"))
            ))
            .contextWrite(Context.of("correlationId", "corr-847"));

        StepVerifier.create(pipeline)
            .expectNext("done-corr-847")
            .verifyComplete();
    }
}
```

This test verifies Reactor Context, not that MDC or OpenTelemetry is instrumented. To verify actual tracing, write integration tests with an in-memory tracer/exporter and check:

- A server/request span is created.
- HTTP client or producer spans are descendants/linked accurately per semantics.
- The consumer extracts trace context from message headers.
- Spans stay open until the Publisher terminates, including on error or cancellation.
- `traceId` and `spanId` in log correlation match the span in the corresponding callback.
- Contexts of two concurrent subscriptions do not leak into each other.

Do not assert a fixed random trace ID unless the test controls the ID generator. Assert parent relationships, links, and trace IDs using values captured from the exporter or a propagator seeded with an explicit test context.

## Common Design Mistakes

**Relying solely on `ThreadLocal` or MDC.** Reactive callbacks may run on different threads. Use Reactor Context with an appropriate context propagation bridge/instrumentation.

**Passing only a trace ID string while ignoring span context.** A bare trace ID cannot restore parent span, flags, `tracestate`, or sampling. Use a W3C Trace Context propagator.

**Manually assembling `traceparent`.** Bad formatting or invalid parent IDs can split traces. Use OpenTelemetry/Micrometer instrumentation.

**Closing spans during Publisher assembly.** Assembly is not when execution completes. Close spans on the Publisher's lifecycle or let instrumentation manage them.

**Holding a `ThreadLocal` `Scope` open across async callbacks.** Thread-bound scopes must not stay open across thread hops. Use supported context propagation and short scopes for synchronous sections.

**Skipping inject/extract across brokers.** In-JVM producer context does not travel automatically through message queues. Serialize carriers into headers and extract at the consumer.

**Using trace ID as a business ID or idempotency key.** Trace IDs belong to observability lifecycles; business workflows need their own stable identifiers.

**Putting sensitive data into baggage or span attributes.** Traces can be exported to external systems. Propagate only approved metadata and enforce retention limits.

**Creating too many spans or high-cardinality metric labels.** Observability data can balloon in cost and slow queries. Pick meaningful span boundaries and keep metric labels bounded.

**Treating cancellation as an error.** Client cancellation can be normal behavior. Classify terminal signals and record the true cause.

## Self-Check

1. How do trace, span, trace ID, and span ID differ?
2. Why can `publishOn`, `flatMap`, and broker queues lose context if tracing relies only on `ThreadLocal`?
3. How does Reactor Context differ from MDC in binding scope and propagation?
4. What roles do `traceparent` and `tracestate` play? Why shouldn't you build these headers manually?
5. When `WebClient` is instrumented, how is trace context propagated to the next HTTP service?
6. Why must trace context be injected into message headers and extracted at the consumer?
7. When a consumer processes a batch from multiple producers, how can span links fit better than a single parent?
8. Why shouldn't a span be closed right when a method returns a `Mono`?
9. What distinct purposes should correlation ID, business ID, and trace ID serve?
10. Which attributes should never be placed in baggage or span attributes?
11. What should you verify to ensure trace contexts do not mix across two concurrent subscriptions?

When trace context is preserved across Reactor Context, schedulers, and message headers, each component can produce spans with accurate causal relationships. Combining standard instrumentation, proper span lifecycles, logging correlation, and tests across asynchronous boundaries lets you trace a request from HTTP ingress through downstream processing, even when steps run on different threads or services.
