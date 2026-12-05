# Span Name, Trace ID, and Span ID

## 1. Why Understanding These Three Elements Matters

In a Spring Boot application using **Micrometer Tracing**, an operation can be recorded as a *span*. Multiple causally related spans are assembled into a *trace*, helping the development team follow a request's journey through controllers, services, databases, HTTP clients, and application modules.

Three pieces of information appear constantly when reading traces:

- **Span name**: a name describing the operation being measured, e.g., `orders.place-order`.
- **Trace ID (`traceId`)**: the identifier for the logical journey; spans belonging to the same trace share the same trace ID.
- **Span ID (`spanId`)**: the identifier for a specific span within the trace; each span has its own ID.

They answer three different questions: **what work is happening, which journey does it belong to, and which exact execution segment is it?** Confusing these three concepts makes searching traces, correlating logs, analyzing latency, and identifying failing modules error-prone.

In the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module, Micrometer Tracing combines with Spring Modulith to observe interactions between application modules in a Spring Boot application. The module graph shows static structure and dependencies; spans/traces record instrumented runtime operations. Attributes such as `module.identifier` and `module.name` identify the module on a module entry span, while span name, trace ID, and span ID pinpoint the operation and execution journey.

## 2. What Are a Trace and a Span?

A **trace** represents the path of a logical activity through one or more components. A **span** represents a single operation along that path, such as handling an HTTP request, calling a service, querying a database, or sending a request to another service.

Example of an order placement request:

```mermaid
flowchart TD
    A[HTTP POST /orders] --> B[orders.place-order]
    B --> C[orders.save-order]
    B --> D[inventory.reserve-stock]
    B --> E[orders.publish-event]
    E --> F[notifications.send-confirmation]
```

Each node can correspond to a span if supported by instrumentation at that point. Spans belonging to the same trace share `traceId`; each span has its own `spanId` and records its direct parent span if one exists.

| Concept | Scope | Question Answered |
| --- | --- | --- |
| **Trace** | Entire logical journey | Which steps did this request pass through? |
| **Span** | A single operation in the journey | When did this step start/end, and how long did it take? |
| **Span name** | Type of recorded operation | What work is this span performing? |
| **Trace ID** | Group of spans in the same trace | Which spans belong to the same journey? |
| **Span ID** | A specific span | Which exact execution segment am I viewing? |
| **Parent span ID** | Direct parent relationship | Which operation initiated this span? |

A trace is not necessarily a single object transmitted by the application. Backends typically ingest independent spans and group them by trace ID and parent-child relationships or links to render the trace view. Consequently, a trace can appear missing some spans if sampling, an exporter, a collector, or the backend drops data.

## 3. Span Name: The Name of the Operation

A **span name** is a concise string describing the class of operation the span represents. Names should be stable and meaningful when grouping many executions of the same kind of work.

Examples:

| Span Name | Assessment | Reason |
| --- | --- | --- |
| `GET /orders/{orderId}` | Good | Expresses the route without embedding a specific ID |
| `orders.place-order` | Good | Clear, stable business operation name |
| `inventory.reserve-stock` | Good | Distinguishes an operation in the inventory module |
| `GET /orders/ORD-2026-001` | Avoid | Every order could generate a distinct name |
| `place-order-8f32a9` | Avoid | Dynamic IDs in names cause high cardinality |
| `request` | Too generic | Hard to distinguish between operation types |

Key principle: **span names describe the class of operation, while data for a specific execution belongs in attributes**. For example, `orders.get-order` can remain constant; `order.id` is an attribute if tracing a specific order is needed and permitted by data policy.

Never put emails, access tokens, card numbers, personal information, or sensitive payloads into span names or attributes. Trace data can be shipped to a centralized observability system and accessed by multiple operations teams.

### 3.1. Span Name vs. Module Name

In Spring Modulith, a module entry span can carry tags such as `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`.

Example:

```text
service.name             = shop-app
span.name                = orders.place-order
module.identifier        = orders
module.name              = Orders
module.method            = placeOrder
module.invocation-type   = bean
```

`span.name` describes the operation; `module.name` identifies the module. A modular monolith application can have many module spans sharing the same `service.name=shop-app`. There is no need to change `service.name` to each module's name to tell them apart.

## 4. How Do Trace ID and Span ID Differ?

Under the OpenTelemetry trace data model:

- **Trace ID** is 16 bytes, typically displayed as a 32-character hexadecimal string.
- **Span ID** is 8 bytes, typically displayed as a 16-character hexadecimal string.
- Valid IDs cannot be all zeros.
- Every span in the same trace shares the trace ID.
- Each span has its own span ID; a span is referenced by the `(traceId, spanId)` pair.

Example:

```text
Trace ID:  4bf92f3577b34da6a3ce929d0e0e4736

Span A:
  Span ID:        00f067aa0ba902b7
  Parent Span ID: (none - root span)

Span B:
  Span ID:        7c9e4f21a6b8d301
  Parent Span ID: 00f067aa0ba902b7

Span C:
  Span ID:        92bd3a4e8f107c65
  Parent Span ID: 00f067aa0ba902b7
```

In this example, A is the root span; B and C are two child spans. All three share the same trace ID, yet each span has a distinct span ID.

```mermaid
flowchart TD
    A[Span A<br/>traceId = T<br/>spanId = A] --> B[Span B<br/>traceId = T<br/>spanId = B]
    A --> C[Span C<br/>traceId = T<br/>spanId = C]
```

**A trace ID is not an order ID, user ID, or business request ID.** It is a technical identifier for one trace. One business transaction may create multiple traces if work is split into separate journeys, retried, or started at new processing boundaries. Conversely, a single trace can span multiple modules and services.

Nor is a span ID a global ID for locating an operation without its trace ID. The `(traceId, spanId)` pair identifies a span in the trace model. Do not use these IDs as metric labels because nearly every execution generates new values.

## 5. Parent Span, Child Span, and Root Span

A span can have **at most one direct parent span**. With no parent, that span is the **root span** and starts a new trace. When creating a child span:

1. The child keeps the parent's trace ID.
2. The child generates a new span ID.
3. The child's parent span ID equals the direct parent's span ID.

Example flow across two application modules:

```text
Trace ID = T1

HTTP server span
  spanId = S1
  parent = none
  name = POST /orders

  orders module span
    spanId = S2
    parentSpanId = S1
    name = orders.place-order

    inventory module span
      spanId = S3
      parentSpanId = S2
      name = inventory.reserve-stock
```

Parent-child relationships express **direct causal relationships**, not merely chronological order. Two spans sharing a trace ID are not necessarily parent and child; they can be siblings under the same parent.

A child span can outlive its parent span, or two sibling spans can execute in parallel. When reading a waterfall view, do not sum all child span durations and compare directly with the parent span duration, because intervals can overlap.

### 5.1. Span Links When There Is No Single Parent

Parent-child fits when an operation has one direct cause. For batch processing, fan-in, or aggregation tasks combining multiple messages, a span may be causally related to multiple other spans. **Span links** represent those relationships without forcing every source to be a parent.

Example of a consumer processing a batch of three messages arriving from three traces:

```mermaid
flowchart LR
    P1[Producer trace A] -. link .-> C[Batch consumer span]
    P2[Producer trace B] -. link .-> C
    P3[Producer trace C] -. link .-> C
```

A link does not merge three traces into a single trace. It simply records causal links between spans. For delayed event handling or retries after the original request has finished, consider starting a new trace with a link rather than attaching a child span to an already-closed parent.

## 6. W3C `traceparent`: Propagating Trace ID and Parent Span ID Over HTTP

When one service calls another, tracing context must be carried in the protocol so the receiving service can continue the trace. With **W3C Trace Context**, the standard header is `traceparent`.

Example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Structure:

```text
version - trace-id                         - parent-id       - trace-flags
00      - 4bf92f3577b34da6a3ce929d0e0e4736 - 00f067aa0ba902b7 - 01
```

| Field | Length in Hexadecimal | Meaning |
| --- | ---: | --- |
| `version` | 2 chars | Header version |
| `trace-id` | 32 chars | Trace ID being continued |
| `parent-id` | 16 chars | Sender's span ID, becoming the parent on the receiving side |
| `trace-flags` | 2 chars | Flags, including the sampled bit indicating the sampling decision |

When service B receives a valid header, it preserves the trace ID, treats the parent ID in the header as the remote parent span, and creates a new span ID for processing in B. When B calls service C next, B propagates the current span's context; the trace ID stays the same, while the parent ID in the new header becomes B's span ID.

**Propagating context** is distinct from **exporting spans**. A service may propagate valid trace context while neither recording nor exporting spans due to sampling or configuration. Downstream services can still create spans under the same trace ID, yet the trace shown in the backend will have a gap.

## 7. Where Does Micrometer Tracing Fit in Spring Boot?

**Micrometer Tracing** provides a unified facade for Spring Boot and applications to interact with tracer backends. Common implementations include:

- **OpenTelemetry**: typically exports data via OTLP to an OpenTelemetry Collector or compatible backend.
- **Brave**: typically paired with Zipkin or a matching reporter.

Spring Boot Actuator provides dependency management and auto-configuration for Micrometer Tracing. Spring Boot also integrates Micrometer Observation: when an observation completes, `TracingAwareMeterObservationHandler` can create the corresponding span if tracing is configured.

```mermaid
flowchart LR
    App[Spring Boot code] --> Observation[Micrometer Observation]
    Observation --> Handler[Tracing observation handler]
    Handler --> Facade[Micrometer Tracing]
    Facade --> Bridge[OpenTelemetry bridge or Brave bridge]
    Bridge --> Exporter[OTLP / Zipkin exporter]
    Exporter --> Backend[Collector / trace backend]
```

Spring Modulith Observability can add module entry spans for supported application module API entry points. HTTP, database, and custom observation instrumentations can emit additional spans. All can appear together in the trace when context is propagated properly.

## 8. Configuring Tracing in Spring Boot

The example below is based on **Spring Boot 3.5** with OpenTelemetry and OTLP. Manage versions with Spring Boot dependency management/BOM; do not pick incompatible Micrometer and OpenTelemetry versions manually.

```xml
<dependencies>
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
</dependencies>
```

Example sampling and OTLP HTTP endpoint configuration:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
```

`probability: 1.0` is helpful in development environments to inspect every trace easily. Spring Boot defaults to sampling roughly **10% of requests** to limit load on the trace backend; production requires choosing a sampling policy matching traffic and budget. With OpenTelemetry, Spring Boot also supports parent-based and trace-ID-ratio samplers.

In newer Spring Boot versions, starter dependencies and OTLP configuration namespaces may differ. Spring Boot 4.2 documentation uses `spring-boot-starter-opentelemetry` and `management.opentelemetry.tracing.export.otlp.*` properties. Always verify against your project's exact version before copying configuration.

**Having an exporter does not mean you will see traces.** You need a running collector/backend, the right endpoint, network connectivity, and sampling that allows traces to be recorded. For instance, with OTLP HTTP a collector typically receives data on port 4318, while OTLP gRPC typically uses port 4317, depending on collector configuration.

## 9. Naming and Creating Spans with the Micrometer Tracing API

Spring Boot auto-instruments many common operations. When you need to measure an uninstrumented business operation, you can create spans manually using `Tracer`.

```java
package com.example.shop.orders;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.TraceContext;
import io.micrometer.tracing.Tracer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
class OrderPricingService {

    private static final Logger log = LoggerFactory.getLogger(OrderPricingService.class);

    private final Tracer tracer;

    OrderPricingService(Tracer tracer) {
        this.tracer = tracer;
    }

    void calculateTotal() {
        Span span = tracer.nextSpan()
            .name("orders.calculate-total")
            .start();

        try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
            TraceContext context = span.context();

            log.info("traceId={}, spanId={}, parentSpanId={}",
                context.traceId(), context.spanId(), context.parentId());

            span.tag("currency", "VND");
            span.event("pricing-calculation-started");

            // Execute total price calculation logic.
        }
        finally {
            span.end();
        }
    }
}
```

Explanation:

1. `tracer.nextSpan()` creates a new span; if a current span exists in scope, that current span becomes the parent.
2. `.name("orders.calculate-total")` assigns a stable operation name.
3. `.start()` starts timing.
4. `tracer.withSpan(span)` sets the span as the current span in scope, allowing instrumented operations inside to create child spans.
5. `span.context()` returns the `TraceContext`, from which `traceId()`, `spanId()`, and `parentId()` can be read.
6. `span.end()` completes the span. It must be called even if logic throws an exception.

You do not generate trace IDs or span IDs manually. The tracer is responsible for generating and managing them. If code runs inside an already-instrumented HTTP request, the manual span typically becomes a child of the active span; if no parent context exists, it starts a new trace.

### 9.1. Creating a Child Span

When a parent span is in scope, you can create a child span for a sub-step that warrants separate analysis:

```java
Span child = tracer.nextSpan()
    .name("orders.load-pricing-rules")
    .start();

try (Tracer.SpanInScope scope = tracer.withSpan(child)) {
    // Load pricing rules.
}
finally {
    child.end();
}
```

The child keeps the parent's trace ID, receives a new span ID, and sets its parent ID to the direct parent span. Do not create spans for every small statement; instrument only steps meaningful for diagnostics, latency, or communication boundaries.

## 10. Using Micrometer Observation When Both Metrics and Spans Are Needed

If an operation needs both metrics and a span, it is generally better to use **Micrometer Observation** rather than creating only a low-level span.

```java
package com.example.shop.inventory;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class InventoryService {

    private final ObservationRegistry observationRegistry;

    InventoryService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    void reserveStock() {
        Observation.createNotStarted("inventory.reserve-stock", observationRegistry)
            .contextualName("reserve stock")
            .lowCardinalityKeyValue("module.identifier", "inventory")
            .observe(() -> {
                // Inventory reservation logic.
            });
    }
}
```

With a tracing handler configured, the observation can become a span. Low-cardinality key values can flow into both metric tags and span attributes; high-cardinality key values fit only spans and still require data/cost governance. Using `Observation` keeps names and tags consistent between metrics and traces.

If you only need a span without a corresponding observation metric, Spring Boot allows using the lower-level `Tracer` API shown in the previous section. Avoid wrapping the exact same block of logic with both an Observation and a manual span unintentionally, as that produces overlapping spans and clutters dashboards.

## 11. Trace ID and Span ID in Logs

Spring Boot with Micrometer Tracing can automatically put `traceId` and `spanId` into **MDC**. By default, log correlation IDs are built from those two values, making it easy to find logs related to a span/trace.

Log example:

```text
[4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7] INFO  OrderService - Order accepted
```

The first part is the trace ID, and the second part is the current span ID. When entering a child span, the trace ID stays the same while the span ID changes; hence logs from different steps in the same trace share the same trace ID but have different span IDs.

You can customize Logback's correlation ID format:

```yaml
logging:
  pattern:
    correlation: "[${spring.application.name:},%X{traceId:-},%X{spanId:-}] "
  include-application-name: false
```

If you configure `logging.pattern.correlation` yourself, that value replaces the default format; keep MDC key names accurate if you customized them. Whether correlation IDs appear in logs also depends on **context propagation**: when a task hops to another thread without propagating trace context, MDC may lack the expected IDs.

Do not treat a correlation ID as a stable business identifier to store in a database. It exists for telemetry investigation. If you need to link an order across retries or across multiple traces, use a dedicated business ID/correlation ID per your domain design.

## 12. Spring Modulith: Placing Trace IDs Alongside Module Spans

In a modular monolith, multiple modules reside inside a single deployable service. Spring Modulith Observability can create module entry spans for components belonging to supported module APIs. Tags include:

- `module.identifier`: technical identifier of the application module.
- `module.name`: readable module name in traces.
- `module.method`: method executed.
- `module.invocation-type`: invocation type such as `bean` or `event listener`.

Abbreviated trace example:

```text
service.name = shop-app
traceId = T1

HTTP POST /orders
  spanId = S1

  orders.place-order
    spanId = S2
    parentSpanId = S1
    module.identifier = orders

    inventory.reserve-stock
      spanId = S3
      parentSpanId = S2
      module.identifier = inventory

    notifications.on-order-placed
      spanId = S4
      parentSpanId = S2
      module.identifier = notifications
```

This diagram illustrates span relationships. For asynchronous event listeners, parent/trace relationships depend on how events are dispatched and how context is propagated; a listener may get its own trace or a span link depending on design. Do not assume every listener is a direct child span of the producer.

Module graph and tracing answer two different questions:

| Source | Information |
| --- | --- |
| `ApplicationModules` / `Documenter` | Which modules exist, and which direction do static dependencies point? |
| `GET /actuator/modulith` | How does the running application recognize modules and dependencies? |
| Span with `module.identifier` | Which module is the instrumented runtime operation executing in? |
| Trace ID / span ID | Which journey and which specific span does the operation belong to? |

A span carrying the right module ID does not prove all dependencies are valid; use `ApplicationModules.verify()` to enforce static architectural rules. Conversely, a module appearing in the graph does not mean it must appear in every trace: a request may simply not traverse that module.

## 13. Sampling, Export, and Why Traces Can Be Missing

**Sampling** decides which traces/spans are recorded and shipped to the backend. Spring Boot defaults to sampling roughly 10% of requests. Setting `management.tracing.sampling.probability=1.0` in dev raises the sampling ratio to 100% under the matching sampler configuration.

Missing traces in the backend can happen because:

1. The request was not selected by sampling.
2. The span was not instrumented or the observation handler was not configured.
3. The exporter lacks an endpoint or cannot connect to the collector.
4. The backend rejected, filtered, or has not yet finished processing the span batch.
5. The trace split into another journey due to lost context propagation or an intentional new trace boundary.
6. Some spans were truncated by span limits configuration or dropped during processing.

Sampling does not mean an ID does not exist. A `traceId` can still propagate through requests/messages even when some spans are not exported. As a result, a trace in the backend can be an **incomplete fragment**.

With OpenTelemetry, Spring Boot lets you configure limits on attributes, events, links, and string attribute value lengths via `management.opentelemetry.tracing.limits.*`. These limits protect memory and payload sizes, though they can also drop attributes that exceed the thresholds.

## 14. Common Mistakes When Reading Span Names and IDs

| Symptom / Observation | Possible Cause | How to Check |
| --- | --- | --- |
| Multiple spans share the same `traceId` | Normal: they belong to the same journey | Compare `spanId` and `parentSpanId` |
| Two different spans share the same `spanId` | Misread trace or corrupted/altered data | Use the `(traceId, spanId)` pair and inspect raw data |
| `traceId` differs between two services | Context not propagated, header not injected/extracted, or new trace boundary | Check `traceparent`, HTTP client builders, and propagation config |
| Child span missing despite logs at target service | Sampling, exporter, instrumentation, or lost trace context | Check sampling, export, and trace ID in logs |
| Span name contains order ID | Dynamic span naming creating many distinct names | Move IDs to appropriate attributes; keep operation names stable |
| Span name is overly generic like `process` | Hard to distinguish operations | Use specific, stable business/route names |
| Logs have trace ID, yet backend shows no trace | Log correlation and export are separate pipelines; sampling or export error likely | Check sampled flag, exporter, collector, and backend |
| Child span appears before parent in backend | Out-of-order batch export/arrival or incomplete data | Rely on parent IDs, not arrival order alone |
| Module name differs from span name | Two fields describe two different concepts | View `module.identifier`/`module.name` alongside span name |
| Child duration exceeds parent duration | Async execution or overlapping intervals; also check clock skew in distributed systems | Inspect parent-child links, timestamps, and context boundaries |

When using `RestClient` or `WebClient`, build clients from Spring Boot's auto-configured builders so tracing context propagates automatically. Manually creating clients without the right builder can prevent trace headers from being injected.

## 15. Hands-On Exercise: Reading a Trace Across Three Modules

**Scenario:** the `shop-app` application has modules `orders`, `inventory`, and `notifications`. A `POST /orders` request creates an order, calls inventory, and publishes an event for the notifications module.

| Step | Action | Completion Criterion |
| --- | --- | --- |
| 1 | Enable Actuator and Micrometer Tracing with an exporter/backend | Traces exist for test requests |
| 2 | Set sampling to 100% in dev | Repeated runs are easy to observe |
| 3 | Send `POST /orders` | Backend finds a trace for the request |
| 4 | Open the HTTP root span | Note span name, trace ID, and span ID |
| 5 | Open the `orders` module entry span | Confirm `module.identifier=orders` and parent ID |
| 6 | Open the `inventory` span | Confirm trace ID stays the same, span ID differs, and parent matches the synchronous flow |
| 7 | Open the `notifications` listener span | Inspect `module.identifier`, invocation type, and actual async relationship |
| 8 | Cross-check logs | Use trace ID to find log lines, and span ID to match the exact segment |
| 9 | Cross-check the module graph | Confirm static modules and dependencies are valid |
| 10 | Temporarily drop context propagation on a test client | Observe the trace splitting or losing its expected parent span |

### 15.1. Self-Check Questions

1. **If a trace has multiple spans, do the spans share the same span ID?** No. They share the trace ID; each span has its own span ID.
2. **Does a root span have a parent span ID?** No; a root span has no parent.
3. **When creating a child span, does the trace ID change or stay the same?** It stays the same; the child gets a new span ID and its parent span ID points to the parent span.
4. **Is `GET /orders/ORD-123` a good span name?** Avoid it; use `GET /orders/{orderId}` or a stable route name and put specific IDs in attributes when appropriate.
5. **Can you reliably look up a span using only span ID without trace ID?** Avoid doing so; the `(traceId, spanId)` pair uniquely identifies a span.
6. **Why might logs contain a trace ID while the trace backend is missing spans?** Because propagation and export are separate operations; sampling, export failures, or data limits can omit spans.
7. **Can a single trace span multiple modules under the same service name?** Yes; this is the standard case in a modular monolith.
8. **If a consumer processes a batch from multiple traces, must it pick a single parent?** No; span links can represent relationships to multiple producer spans.

## 16. Key Takeaways

**Span name describes the operation; trace ID groups spans in one journey; span ID identifies a specific span.** Spans in the same trace share a trace ID, have distinct span IDs, and express parent-child relationships via parent span IDs. A root span has no parent; a child span keeps the parent's trace ID and generates its own ID.

Choose stable span names and avoid putting dynamic IDs into names. Use attributes to describe individual executions, govern sensitive data, and avoid unnecessary cardinality. In Spring Boot, Micrometer Tracing combines Observation handlers, a tracer bridge, and an exporter to create, propagate, and ship spans. Spring Modulith adds module identity to align traces with application modules.

When investigating incidents, use trace ID to find the full journey, span ID to select the exact operation, parent IDs/links to understand causality, and log correlation to inspect details. Always check sampling, export, and context propagation before concluding that a module or span never executed.

### References

- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing, dependencies, sampling, log correlation, propagation, and custom spans.
- [Micrometer Tracing — Using Micrometer Tracing Directly](https://docs.micrometer.io/tracing/reference/api.html): creating spans, naming, scopes, tags, and ending spans.
- [Micrometer Tracing — Span and Baggage Scopes](https://docs.micrometer.io/tracing/reference/context-contracts.html): current span and scopes.
- [OpenTelemetry — Traces Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): Trace ID, Span ID, parent, links, span names, and trace assembly.
- [OpenTelemetry — Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): span lifecycle and span creation rules.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` format and propagation across systems.
