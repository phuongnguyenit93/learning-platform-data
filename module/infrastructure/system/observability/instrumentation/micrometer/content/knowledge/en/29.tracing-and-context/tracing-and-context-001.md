# How Micrometer Tracing Connects the Observation Lifecycle to a Tracer

Micrometer Observation provides a unified lifecycle for an observed operation; Micrometer Tracing connects that lifecycle to a tracer to create and manage spans. When an observation starts, a tracing handler can create a corresponding span. When an observation opens a scope, the span becomes the current context on the thread. When an error occurs, the observation passes the error information to the handler. When an observation stops, the tracing handler ends the span and forwards it to the exporter or corresponding tracing system.

Thanks to this integration, the same observation can be processed by multiple handlers: a metrics handler produces Micrometer measurements, and a tracing handler creates spans. Business code only interacts with `ObservationRegistry` and the Observation API; a bridge connects Micrometer's common tracing API to an implementation such as Brave or OpenTelemetry.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Counter, Gauge, Timer, DistributionSummary, and tags help describe the behavior of a service. Micrometer Tracing adds the correlation dimension across requests and dependencies: an observation of the same operation can simultaneously produce metrics for aggregation and spans for investigating a request's path across multiple components.

## 1. Observation, Tracer, and Span Have Distinct Roles

Three concepts need to be distinguished:

| Component | Role | Question answered |
| --- | --- | --- |
| `Observation` | Describes an operation with a lifecycle and context | What operation is being observed? |
| `Tracer` | Common API to create spans, access the current span, and manage scope | How are spans created and linked? |
| `Span` | Represents a unit of work in a distributed trace | How does the work start, end, fail, and relate in a parent-child hierarchy? |

`ObservationRegistry` coordinates the Observation API and registered handlers. The tracing handler receives lifecycle callbacks from the registry and uses `Tracer` to manage spans. The bridge translates Micrometer Tracing API calls to a specific tracer backend.

```mermaid
flowchart TD
    A[Application code] --> B[Observation API]
    B --> C[ObservationRegistry]
    C --> D[Tracing ObservationHandler]
    C --> E[Metrics ObservationHandler]
    D --> F[Micrometer Tracer API]
    F --> G[Brave or OpenTelemetry bridge]
    G --> H[Span and TraceContext]
    H --> I[Tracing exporter]
    E --> J[MeterRegistry]
    I --> K[Tracing backend]
    J --> L[Metrics backend]
```

Observation is the common integration point. Tracer and span are the tracing implementation layer used by the handler to represent the relationships and timing of an operation.

## 2. ObservationRegistry Coordinates Handlers

When creating an observation from `ObservationRegistry`, the registry applies configured predicates, conventions, and handlers. Each handler can declare the context type it supports via `supportsContext(...)`.

In an application using Micrometer metrics and tracing, the registry typically has at least two groups of handlers:

- **Metrics handler**: translates the lifecycle into meters such as Timer or LongTaskTimer.
- **Tracing handler**: translates the lifecycle into spans and manages trace context.

Handlers receive lifecycle events for an accepted observation together. Business code does not need to call one API separately for metrics and another API for tracing.

Example of creating an observation:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class OrderService {
    private final ObservationRegistry observationRegistry;

    public OrderService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public OrderResult process(Order order) {
        return Observation.createNotStarted(
                        "shop.order.process", observationRegistry)
                .contextualName("process-order")
                .lowCardinalityKeyValue("operation", "process")
                .observe(() -> doProcess(order));
    }

    private OrderResult doProcess(Order order) {
        // Execute business logic.
        return new OrderResult();
    }
}
```

`observe(...)` manages the synchronous lifecycle: starts the observation, opens a scope while running the callback, records an error if the callback throws an exception, and stops the observation. If the registry has a tracing handler, the handler can create a span for this operation; if it has a metrics handler, the handler can record its duration.

## 3. Bridges Connect the Micrometer API to a Concrete Tracer

Micrometer Tracing provides a common API so the application does not depend directly on the Brave or OpenTelemetry SDK. A bridge implements the common API using the chosen ecosystem's tracer.

| Bridge | Underlying tracer | When to use |
| --- | --- | --- |
| `micrometer-tracing-bridge-brave` | Brave | The system uses the Brave or Zipkin ecosystem. |
| `micrometer-tracing-bridge-otel` | OpenTelemetry | The system uses the OpenTelemetry SDK and exporter. |

Exporter dependencies typically accompany the corresponding bridge, such as a Zipkin reporter for Brave or an OTLP exporter for OpenTelemetry. Add only the bridge that matches the backend and Spring Boot/Micrometer version in use; avoid bringing multiple competing bridges into the same application context unless there is a specific architecture for it.

A bridge is not a storage backend. It translates the Micrometer Tracing API to a tracer implementation. The exporter is responsible for sending spans to the receiving system; the tracing backend stores them and provides trace search and visualization.

## 4. The Observation Lifecycle Maps to a Span

The tracing handler participates in Observation lifecycle callbacks. Conceptually, the mapping works as follows:

| Observation lifecycle | Role of the tracing handler | Result in trace |
| --- | --- | --- |
| Create observation | Receives initial name and context | Does not necessarily create a span immediately. |
| `start()` | Creates and starts a span matching the context | The span has a start timestamp and trace context. |
| `openScope()` | Places the span into the current tracer context | Nested code can look up the current span. |
| `scope.close()` | Restores the previous span/context | The closed scope's span is no longer considered current on the thread. |
| `error(Throwable)` | Records the error in context and passes it to handlers | The span can be marked as errored or have an exception event/tag attached per the bridge. |
| `stop()` | Ends the span | The span has an end timestamp and is processed by the exporter. |

This is how the lifecycle is interpreted at the integration layer. Exact details of attributes, status, and events recorded on the span depend on the tracing handler, bridge, and backend conventions.

### 4.1. start Creates the Span

When an observation is started, the tracing handler can call the tracer to create a new span. The span receives a name based on the observation name or contextual name according to the convention. The tracer also determines the parent relationship based on the current trace context, if one exists.

If the observation is rejected by an `ObservationPredicate`, the registry uses a no-op observation and the tracing handler does not create a span for that operation.

### 4.2. Scope Makes the Span Current

A span existing does not mean it is automatically the current span on the thread. When code opens an `Observation.Scope`, the tracing handler places the corresponding span into the tracer context. Operations instrumented inside the scope can find the current span and create child spans.

When the scope closes, the previous context is restored. Therefore, scopes must be closed on the right thread and in proper nesting order.

### 4.3. error Records Failure

When code calls `observation.error(exception)`, the exception is stored in the context for handlers to process. The tracing handler can translate the error into a span status or exception event according to the bridge's convention. `error()` does not end the span by itself; `stop()` is still required.

### 4.4. stop Ends the Span

When the observation stops, the tracing handler ends the span. The span receives an end timestamp and can be forwarded to the exporter. Forgetting to call stop can leave the span incomplete; stopping too early causes the trace to reflect only part of the operation.

## 5. Trace, Span, and TraceContext

A trace describes the entire journey of a request or distributed activity across multiple components. A trace consists of multiple spans with parent-child relationships or links according to the tracing model.

| Concept | Meaning |
| --- | --- |
| Trace ID | Identifier of a trace across multiple services. |
| Span ID | Identifier of a unit of work within a trace. |
| Parent Span ID | Links the current span to its parent span. |
| TraceContext | Carries the information needed to connect spans, including trace ID, span ID, and relevant flags. |
| Baggage | Context attributes that can be propagated across process boundaries according to a propagation policy. |

A request passing through a gateway, order-service, inventory-service, and payment-service can share a single trace. Each service creates spans for its own processing; HTTP client/server instrumentation propagates and extracts the trace context to link spans across services.

## 6. Nested Observations Create Parent-Child Span Relationships

When a parent observation has an open scope, a child observation created in the same context can receive the corresponding parent span. There is no need to pass trace IDs or span IDs manually through every method.

```java
public OrderResult process(Order order) {
    Observation parent = Observation.createNotStarted(
            "shop.order.process", observationRegistry).start();

    try (Observation.Scope parentScope = parent.openScope()) {
        Observation child = Observation.createNotStarted(
                "shop.inventory.reserve", observationRegistry).start();
        try (Observation.Scope childScope = child.openScope()) {
            inventoryService.reserve(order);
        } catch (RuntimeException | Error error) {
            child.error(error);
            throw error;
        } finally {
            child.stop();
        }

        return createResult(order);
    } catch (RuntimeException | Error error) {
        parent.error(error);
        throw error;
    } finally {
        parent.stop();
    }
}
```

The parent observation opens its scope before creating the child observation. Because the parent span is the current span, the tracing handler can create the child span with the appropriate parent context. The child scope closes before the parent scope, and the child span stops before the parent span.

In production code, `Observation.observe(...)` can be used to reduce lifecycle boilerplate. What matters is maintaining accurate operation boundaries and not letting a child's scope outlive its parent's scope.

## 7. Observation Name and Span Name

An observation can have a technical name and a contextual name:

- `name`: a stable identifier of the observation type, typically important for metrics conventions.
- `contextualName`: a more readable name in traces, usually describing the specific operation in operational terms.

Example:

```java
Observation.createNotStarted("shop.payment.authorize", observationRegistry)
        .contextualName("authorize-payment")
        .observe(() -> paymentGateway.authorize(command));
```

Metric and span names can be handled differently by conventions. Keep the observation name stable and low-cardinality; do not put order IDs, customer IDs, or full URLs into the name. If specific information is needed for investigation, consider span attributes or baggage in accordance with appropriate security and cardinality policies.

## 8. Low-Cardinality and High-Cardinality Key-Values

Observation supports two groups of key-values:

| Type | Purpose | Example |
| --- | --- | --- |
| Low-cardinality | Can be used for both metrics and tracing | `operation=reserve`, `result=success`, `region=apac` |
| High-cardinality | Detailed data intended for tracing; should not become a metric label | `order.id=...`, `request.id=...` if policy permits |

Example:

```java
Observation.createNotStarted("shop.order.process", observationRegistry)
        .lowCardinalityKeyValue("operation", "process")
        .lowCardinalityKeyValue("channel", "web")
        .highCardinalityKeyValue("order.id", order.id())
        .observe(() -> doProcess(order));
```

Low-cardinality values can be used to create metric dimensions, so their value set must be bounded. High-cardinality values are better suited for trace details, but they can still increase telemetry size and risk exposing sensitive data. Do not put tokens, emails, or personal information into span attributes/baggage simply because they are not metric tags.

## 9. Propagation Over HTTP Between Services

When service A calls service B over HTTP, tracing instrumentation can inject the trace context into request headers. Service B extracts the context from the headers and uses it as the parent for the server span.

Common propagation formats:

- **W3C Trace Context**: uses headers such as `traceparent` and optionally `tracestate`.
- **B3**: header format used in the Brave/Zipkin ecosystem.

Basic flow:

1. Service A has a current span.
2. HTTP client instrumentation retrieves the trace context from the tracer.
3. The propagator injects the context into HTTP request headers.
4. Service B receives the request and the propagator extracts the context.
5. HTTP server instrumentation creates a server span linked to the extracted context.

When both sides are configured compatibly, the trace backend displays the spans within the same trace. Do not manually construct `traceparent` by string concatenation if HTTP instrumentation and the propagator already handle it.

## 10. Propagation Across Threads and Executors

The current trace context is typically bound to the thread's execution context. Opening an `Observation.Scope` on the submitting thread does not automatically make that span current on a worker thread.

For asynchronous tasks, an appropriate context propagation mechanism is required:

- Use an instrumented executor or configure a `TaskDecorator`/context propagation matching the Spring Boot and Micrometer versions.
- Capture context at submission time and restore it when the task runs.
- Close the scope on the worker thread before returning the thread to the pool.
- Do not keep a `SpanInScope` or `Observation.Scope` open across multiple threads.

If context is not propagated, spans inside a worker may become new root spans or fail to link to the parent trace. This fragments the trace even though the task executes properly.

When using `CompletableFuture`, Reactor, or message listeners, prefer the integration/context propagation provided by the framework. Test parent-child trace continuity across asynchronous boundaries rather than testing only synchronous code.

## 11. Configuring Micrometer Tracing in Spring Boot

Spring Boot can auto-configure `ObservationRegistry`, tracing handlers, tracer bridges, and exporters when the corresponding dependencies are present. The two common bridge options are Brave and OpenTelemetry.

Example Maven dependencies when using the OpenTelemetry bridge and OTLP exporter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
```

If using Brave and Zipkin, replace the bridge and exporter with the corresponding dependencies, such as `micrometer-tracing-bridge-brave` with a supported Zipkin reporter.

Example sampling configuration:

```yaml
spring:
  application:
    name: order-service

management:
  tracing:
    sampling:
      probability: 0.1
```

`probability` controls the proportion of sampled traces according to the version's supported configuration. A value of 0.1 corresponds to targeting roughly 10% of incoming traces in a probability sampling model. Development environments may use a higher rate; production needs a choice based on traffic volume, cost, and investigation requirements.

Exporter endpoints and tracing configuration properties vary across Spring Boot releases and chosen exporters. Use Spring Boot dependency management and version-accurate documentation to configure OTLP/Zipkin endpoints, TLS, authentication, and batching. Do not assume a property from one Boot version applies verbatim in another.

## 12. Using Tracer Directly When Specialized Spans Are Needed

In most business code, use Observation so the same lifecycle can serve both metrics and tracing. There are cases where the direct tracing API is needed, such as creating a span for a specialized code block or integrating with a library without Observation instrumentation.

Example with Micrometer `Tracer`:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

public final class LegacyOperation {
    private final Tracer tracer;

    public LegacyOperation(Tracer tracer) {
        this.tracer = tracer;
    }

    public Result execute() {
        Span span = tracer.nextSpan()
                .name("legacy-operation")
                .start();

        try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
            return doExecute();
        } catch (RuntimeException | Error error) {
            span.error(error);
            throw error;
        } finally {
            span.end();
        }
    }

    private Result doExecute() {
        return new Result();
    }
}
```

`tracer.nextSpan()` creates a span based on the current context if one exists. `withSpan(...)` sets the span as current within the scope; `span.end()` finishes the span. This API creates a span directly and does not automatically generate the metrics that an Observation handler can produce. If both metrics and tracing should reflect an operation, prefer the Observation API.

## 13. Sampling and Why Spans Might Not Appear

Not every accepted observation necessarily appears in the tracing backend. A tracing sampler can decide not to record or export certain spans according to a sampling policy. This mechanism is distinct from `ObservationPredicate`:

| Mechanism | Decision layer | Impact |
| --- | --- | --- |
| `ObservationPredicate` | Observation creation | Rejects the observation for handlers; can affect both metrics and tracing. |
| Tracing sampler | Tracing implementation | Decides whether a span/trace is recorded or exported under the sampling policy. |
| Exporter/Collector filtering | Transport layer | Can drop or transform data after spans are created. |

If spans are missing, check whether the observation is created, whether any predicate permits it, whether the tracing handler supports the context, whether the sampler selects the trace, and whether the exporter sends it successfully.

## 14. Testing the Observation-to-Tracer Connection

Tests should verify both the lifecycle and trace relationships:

1. The observation is started and stopped.
2. The tracing handler creates a span for accepted observations.
3. The span has a name and attributes matching the convention.
4. Nested observations produce parent-child relationships.
5. Scopes close in the right order and restore the previous current span.
6. Exceptions are reflected on the span according to conventions.
7. Context is propagated over HTTP or executors if the application uses those boundaries.

With the OpenTelemetry bridge, an in-memory exporter or test span processor can collect spans instead of sending them to a real backend. With Brave, use an appropriate test span handler or reporter. Specific test APIs depend on the bridge and version.

Example of manual verification by inspecting `Tracer.currentSpan()` within a scope:

```java
Span current = tracer.currentSpan();
assertThat(current).isNotNull();
```

After the scope closes, the current span must revert to the previous span or `null` if there was no parent context. For integration tests, verify both the trace ID and the child span's parent span ID rather than only counting spans.

## 15. Common Pitfalls

- **Adding only a tracing bridge without an exporter:** spans may be created but never reach the backend.
- **Creating spans directly in every service:** bypasses the Observation pipeline and fragments metrics/tracing.
- **Forgetting to open a scope:** the span exists but does not become current for nested instrumentation.
- **Forgetting to close a scope:** the current span can leak to subsequent work on the same thread.
- **Forgetting stop/end:** spans lack an end timestamp or are not exported properly.
- **Confusing `Observation.Scope.close()` with `Observation.stop()`:** one restores context, the other ends the observation.
- **Not recording error before stop:** spans may lack error details expected by the handler/convention.
- **Not propagating across executors:** traces break at thread boundaries.
- **Manually constructing trace headers:** can produce invalid formats or overwrite propagator-managed context.
- **Using high-cardinality values as metric tags:** causes series explosion even if tracing still needs those details.
- **Mistaking sampling for a predicate:** tracing sampling does not mean metrics observations are dropped.
- **Comparing metric names directly with span names:** the two layers have different conventions and purposes.

## 16. Micrometer Tracing Implementation Checklist

- [ ] Use `ObservationRegistry` as the point for creating observations in the application.
- [ ] Choose one appropriate tracing bridge: Brave or OpenTelemetry.
- [ ] Configure the exporter and trace-receiving endpoint.
- [ ] Verify that the tracing observation handler is registered.
- [ ] Use stable observation names and readable contextual names.
- [ ] Use low-cardinality key-values for metric dimensions.
- [ ] Use high-cardinality key-values only for necessary, non-sensitive trace details.
- [ ] Ensure `start`, scope, error, and stop follow the proper lifecycle.
- [ ] Test parent-child spans when observations are nested.
- [ ] Configure appropriate propagation over HTTP.
- [ ] Configure context propagation across executor/reactive boundaries.
- [ ] Choose a sampling probability suitable for production traffic.
- [ ] Test that spans reach the exporter or an in-memory test processor.
- [ ] Monitor export errors and Collector/backend health.

Micrometer Tracing connects the Observation lifecycle to a tracer via a tracing observation handler and a bridge. Observation provides the start, scope, error, and end hooks; the handler translates those events into spans, sets the span into the current context, and ends the span when the observation stops. When the same registry has a metrics handler, one operation can simultaneously produce a timer and a span. Keeping Observation boundaries clear, selecting the right bridge/exporter, and propagating context properly across threads and HTTP keeps traces continuous end-to-end without coupling business code to a specific tracer.
