# Relationship with Spring Observation and Micrometer Tracing

In a Spring Boot application, **Spring Observation** is the abstraction layer for describing an operation that needs to be observed, while **Micrometer Tracing** provides the trace/span model for that operation. When using the OpenTelemetry bridge, spans created by Micrometer Tracing are forwarded to the OpenTelemetry SDK and can be exported over OTLP to the Collector. The same Observation can also generate metrics through `MeterRegistry`, allowing the application to use a unified instrumentation model for both metrics and traces.

This separation of responsibilities keeps business code less coupled to a specific telemetry backend. The application creates an `Observation` to describe an operation; `ObservationHandler`s decide how to turn the operation into metrics or spans; the Micrometer Tracing bridge connects the tracing API to OpenTelemetry. Spring Boot auto-configures many of these components when matching dependencies are present, though the development team still needs to understand which component owns the SDK, where attributes belong, how `Context` propagates across threads, and how to avoid creating two spans for the same boundary.

This lesson explains the relationship among `ObservationRegistry`, `Observation`, `ObservationHandler`, `MeterRegistry`, and Micrometer Tracing; how to integrate the OpenTelemetry bridge in Spring Boot; how to create custom Observations; differences between low and high cardinality; context propagation; data verification; and handling duplicate instrumentation.

## The Big Picture

Spring Observation is the common entry point that Spring components and integrated libraries use to describe operations. When an `Observation` starts, `ObservationRegistry` coordinates the registered handlers. Handlers can record metrics, create spans, enrich logging context, or perform other observational actions.

~~~mermaid
flowchart TD
    A["Spring MVC / WebFlux / HTTP client / business code"] --> B["Observation"]
    B --> C["ObservationRegistry"]
    C --> D["ObservationHandler for metrics"]
    C --> E["ObservationHandler for tracing"]
    D --> F["MeterRegistry"]
    F --> G["Metrics exporter / backend"]
    E --> H["Micrometer Tracing"]
    H --> I["OpenTelemetry bridge"]
    I --> J["OpenTelemetry SDK / SpanProcessor"]
    J --> K["OTLP exporter"]
    K --> L["OpenTelemetry Collector"]
    L --> M["Trace backend"]
~~~

Each component has a distinct role:

| Component | Role |
|---|---|
| `Observation` | Describes an observed operation with name, context, and key-values |
| `ObservationRegistry` | Coordinates the `Observation` lifecycle and handlers |
| `ObservationHandler` | Receives start, stop, error, and scope events of an `Observation` |
| `MeterRegistry` | Stores and aggregates metrics recorded by handlers or application code |
| Micrometer Tracing | Provides backend-independent `Tracer`, `Span`, `Baggage`, and propagation APIs |
| OpenTelemetry bridge | Maps Micrometer Tracing to OpenTelemetry |
| OpenTelemetry SDK | Manages span processors, sampler, resource, and exporters |

An `Observation` does not automatically equate to a span. If the registry only has handlers for metrics, an `Observation` may produce metrics without creating a span. When a tracing handler is configured, the same `Observation` can create spans. This is critical when investigating issues because seeing a metric appear does not prove tracing is enabled.

## What Is Spring Observation?

An `Observation` describes an application- or framework-level operation, such as:

- Handling an HTTP server request.
- Making an HTTP client call to another service.
- Performing a data read or write operation.
- Executing a business step such as creating an order or reserving stock.
- Running a background task or workflow step.

An `Observation` typically has a name, a contextual name, a context holding operation data, and key-values. `ObservationRegistry` manages handlers and the current scope. Within that scope, downstream layers can access the active context using Micrometer/Spring's propagation mechanism.

Observation decouples instrumentation from deciding the backend. A single `Observation` can produce metrics, spans, or both depending on registered handlers. Thus, business code can describe an operation once while application configuration decides where and how telemetry is exported.

## ObservationRegistry and ObservationHandler

`ObservationRegistry` is the central coordinator for Observations in an application. Spring Boot typically auto-configures the registry along with handlers when Actuator and matching dependencies are present. Business code should inject the Spring-managed registry rather than constructing a separate registry per service.

`ObservationHandler` receives `Observation` lifecycle callbacks, typically including:

- Starting an `Observation`.
- Opening or closing the current scope.
- Recording events or errors.
- Stopping an `Observation`.

A single registry can hold multiple handlers. For instance, a metrics handler records timers/counters into `MeterRegistry`, while a tracing handler creates spans via Micrometer Tracing. When the `Observation` stops, each handler completes its respective work.

Avoid creating a custom handler merely to modify a simple tag when an `ObservationConvention` or attaching a key-value at the `Observation` site works. Handlers are appropriate when integrating an observability system or applying shared behavior across many Observations.

## Micrometer Tracing and the OpenTelemetry Bridge

Micrometer Tracing provides a unified tracing API for Spring applications. It supports different bridges, including:

- `micrometer-tracing-bridge-otel`: connects Micrometer Tracing to OpenTelemetry.
- `micrometer-tracing-bridge-brave`: connects Micrometer Tracing to Brave.

Within the OpenTelemetry module scope, choose the OTel bridge so spans created via Micrometer Tracing use the OpenTelemetry SDK and corresponding exporter. The bridge lets application code use the Micrometer Tracing API while telemetry flows through the OpenTelemetry model.

When the OTel bridge is configured, Micrometer's `Tracer`/`Span` APIs link with OpenTelemetry context. Spring components emitting Observations with tracing handlers create spans through this pipeline. Trace context can be injected/extracted over HTTP or messaging using configured propagators.

Do not install both the Brave bridge and OTel bridge for the same tracing setup without an intentional architecture. Choose one implementation as the trace management source to avoid multiple tracers, multiple exporters, or inconsistent context.

## Dependencies for Spring Boot

With Spring Boot 3.x, a common setup uses Actuator, the Micrometer Tracing OTel bridge, and the OTLP exporter. Let Spring Boot manage versions using the dependency management/BOM of your exact Spring Boot release:

~~~xml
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
~~~

Actuator provides observation and metrics integrations for Spring Boot. The bridge connects Micrometer Tracing to OTel; the exporter sends spans via OTLP. These dependencies do not imply that every logging event automatically becomes an OpenTelemetry `LogRecord`. Logs require a dedicated pipeline and matching appender/bridge if exporting logs via OpenTelemetry Logs.

Do not specify independent versions for individual dependencies when the Spring Boot BOM already manages them. Micrometer, OpenTelemetry API/SDK, and instrumentation must align along compatible version lines. When upgrading Spring Boot, inspect the dependency tree to avoid mixing incompatible Micrometer or OpenTelemetry versions.

## Configuring Exporter and Sampling

Example configuration in `application.yml` for tracing over OTLP/HTTP:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

In this example, a sampling probability of `0.10` is the target rate for new traces when no parent dictates otherwise. Child spans typically inherit the parent's sampled decision. The endpoint must match the Collector's protocol and receiver. OTLP/HTTP typically uses port `4318` and path `/v1/traces`; OTLP/gRPC typically uses port `4317` and its corresponding exporter setup.

Property names can vary across Spring Boot versions. Verify configuration metadata for the exact running release, especially when upgrading from Boot 2.x to 3.x or across minor releases. Do not mix an OTLP/HTTP endpoint with gRPC client configuration.

Resource attributes such as `service.name`, `service.version`, and deployment environment should be configured consistently. Use OpenTelemetry configuration or Resource attributes supported by your Spring Boot version. Do not use `service.name` as a per-request changing attribute.

## Relationship Between Observation and Metrics

An `Observation` can produce metrics through handlers integrated with `MeterRegistry`. For instance, Spring's HTTP server observation can produce request count and duration metrics; dimensions typically include method, route, status, or outcome per framework conventions.

Metrics reflect aggregations over many executions. They are suited for answering:

- How many requests arrived in a time window?
- How is the error rate changing?
- Are p95/p99 latencies exceeding targets?
- Is the number of in-flight operations rising abnormally?

`Observation` does not require metrics to be exported via the OpenTelemetry Metrics SDK. In Spring Boot, metrics are commonly managed via Micrometer's `MeterRegistry`; the exporter depends on configured registries such as Prometheus or OTLP. The OTel tracing bridge is a separate configuration. Distinguish both pipelines so you do not mistakenly assume installing the tracing bridge automatically configures an OTLP metrics exporter.

Example checking a metric via Actuator when the endpoint is exposed:

~~~text
GET /actuator/metrics/http.server.requests
~~~

Exact metric names depend on instrumentation and versions. The metrics endpoint is meant for local inspection inside the application; production backends can receive metrics via Prometheus scraping or an appropriate exporter.

## Relationship Between Observation and Traces

When a tracing handler is registered, an `Observation` can create a span. A span records a single execution with start/end timestamps, parent relationships, status, events, and attributes.

Traces are suited for answering:

- Which services did a specific request pass through?
- Which layer consumed the time?
- Which database or downstream HTTP call was slow?
- Which span failed and what exception occurred?

One `Observation` can create both a span and a timer. Metrics show overall trends; traces allow drilling into an individual execution. There is no need to create a second `Observation` just to count a metric if an existing observation already describes the operation boundary accurately.

## Creating Custom Observations in Business Code

Example service creating an `Observation` for an inventory reservation operation:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    private final ObservationRegistry observationRegistry;
    private final InventoryRepository repository;

    public InventoryService(
            ObservationRegistry observationRegistry,
            InventoryRepository repository) {
        this.observationRegistry = observationRegistry;
        this.repository = repository;
    }

    public void reserve(String sku) {
        Observation.createNotStarted(
                "inventory.reserve",
                observationRegistry)
            .lowCardinalityKeyValue("inventory.operation", "reserve")
            .highCardinalityKeyValue("inventory.sku", sku)
            .observe(() -> repository.reserve(sku));
    }
}
~~~

The name `inventory.reserve` describes the business operation. `inventory.operation` has a small value domain, making it suitable as a low-cardinality key. SKUs can have many distinct values, so the example places it as a high-cardinality key for tracing context only when supported by handlers, avoiding creating numerous metric time series.

`observe()` manages the start/scope/stop lifecycle for the block. If the operation throws an exception, `Observation` captures the error and stops according to API behavior. When multiple steps or manual events are needed, use `start()`, `openScope()`, and `stop()` with try/finally to ensure both scope and observation close cleanly.

Do not place sensitive data such as access tokens, emails, or payment details into key-values. High-cardinality does not mean unbounded or exempt from data protection.

## Low Cardinality vs. High Cardinality

Micrometer Observation distinguishes two groups of key-values:

| Group | Used for | Example | Impact |
|---|---|---|---|
| Low cardinality | Metrics and tracing | `operation=reserve`, `result=success` | Produces stable dimensions for grouping and comparison |
| High cardinality | Tracing | `sku=SKU-83921`, `order.id=...` | Can appear on spans; should not become metric dimensions |

Low-cardinality values should have finite, stable domains. For example, `result` only includes `success`, `rejected`, `error`; `channel` only includes `web`, `mobile`, `partner`. Never put request ID, user ID, or full URLs into low-cardinality keys.

High-cardinality values can help investigate a specific trace, yet cost and privacy still matter. Use them when clearly needed, limit data size, and avoid secrets. If detailed values are unnecessary on spans, do not record them simply because the API allows it.

## ObservationConvention and Standardizing Names/Tags

When multiple places create the same type of `Observation`, `ObservationConvention` standardizes the name, contextual name, and key-values. Conventions decouple naming/attribute rules from business logic so call sites do not choose arbitrary tags.

For example, a team can agree on:

| Attribute | Convention |
|---|---|
| Observation name | `inventory.reserve` |
| Low cardinality | `inventory.operation`, `result`, `warehouse.region` |
| High cardinality | `inventory.sku`, `reservation.id` if permitted |
| Contextual name | `reserve inventory` |

Conventions fit when instrumentation is shared across multiple modules or must enforce uniform metric/span naming. For a simple operation appearing in a single place, adding key-values directly on the `Observation` may be easier to read.

Do not create different Observation names just because each controller has a different name when they describe the same operation. Stable names keep dashboards and queries unfragmented.

## Spring Boot Auto-Creates Observations for HTTP

When Actuator and matching integrations are enabled, Spring Boot can create Observations for HTTP server requests and certain HTTP clients. These Observations provide metrics; when Micrometer Tracing is configured, they can also produce spans.

In Spring MVC, requests entering the servlet stack can be measured and traced by Spring instrumentation. In WebFlux, the framework creates observations inside the reactive pipeline. HTTP clients like `RestClient`, `RestTemplate`, or `WebClient` can receive corresponding observations when constructed via builders/auto-configuration managed by Spring Boot.

To leverage auto-configuration:

- Use the client builders provided by Spring Boot or customized through Boot mechanisms.
- Do not instantiate standalone clients and assume they automatically receive every customizer.
- Verify Observations and spans created at server/client boundaries.
- Confirm propagation inject/extract works when calling other services.
- Verify route metrics use route templates rather than URL paths containing dynamic IDs.

If the application constructs HTTP clients manually or replaces default beans, attaching `ObservationRegistry` or corresponding customizers may be necessary. Verify whether the actual client receives instrumentation.

## Micrometer Tracing and the Tracer/Span API

Micrometer Tracing also exposes a lower-level API for creating spans manually. This helps when a span does not fit `Observation` or needs fine-grained span control:

~~~java
Span span = tracer.nextSpan().name("inventory.reconcile").start();
try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
    reconciliationService.run();
} catch (RuntimeException error) {
    span.error(error);
    throw error;
} finally {
    span.end();
}
~~~

This example uses the Micrometer Tracing API. When the OTel bridge is configured, the span maps to OpenTelemetry. For typical business operations, prefer `Observation` if both metrics and tracing are desired from the same activity. Use the `Tracer`/`Span` API when needing direct tracing control or interacting with low-level tracing APIs.

Do not create a manual span around the same boundary where Spring already creates server/client spans. When additional detail is needed, create child spans for distinct steps such as `inventory.reconcile` inside the request span.

## Context Propagation and Asynchronous Boundaries

Observation scopes and tracing context typically rely on the current context of the executing thread. In synchronous processing, context opens when the request runs and downstream layers continue the same trace. When switching to an executor, `CompletableFuture`, or scheduler, context does not necessarily follow the new thread automatically.

For asynchronous tasks:

- Capture context at submission time while the request/observation is still active.
- Use Spring/Micrometer context propagation mechanisms suited to your executor.
- For custom `TaskExecutor`s, consider `ContextPropagatingTaskDecorator` if supported by your stack version.
- For Reactor/WebFlux, use compatible Reactor context propagation integrations; do not hold `ThreadLocal` scopes open across an entire reactive pipeline.
- Verify trace parents and log correlation in callbacks running on different threads.

Do not pass a `Scope` from the submitting thread to a worker thread to close it there. Pass a context snapshot so the worker thread activates and restores context within the task's own execution scope. If using the Java Agent alongside Spring context propagation, verify wrappers do not nest redundantly.

## Propagation Over HTTP and Messaging

Micrometer Tracing works with propagators to carry trace context across process boundaries. With W3C Trace Context, trace details travel in headers such as `traceparent` and optionally `tracestate`.

On the client side, instrumentation injects trace context into outbound requests. On the server side, instrumentation extracts context before creating the server span. Thus, spans on the receiving service link into the caller's trace.

With messaging, clearly define producer/consumer propagation and parent/link relationships matching the processing model. A message may be processed much later or by multiple consumers; not every scenario calls for a child span extending from the message-publishing request.

Observation and Micrometer Tracing do not automatically transmit arbitrary Java objects over the network. Only fields supported by the propagator are injected/extracted. Do not use baggage or trace headers to pass secrets or arbitrary business payloads.

## Avoiding Duplicate Spans or Metrics

Spring Boot Observation, Micrometer Tracing, and the OpenTelemetry Java Agent can coexist. Each component may instrument overlapping boundaries:

- Spring MVC/WebFlux server requests.
- HTTP client requests.
- JDBC or messaging.
- Manually created Observations.

If both the Java Agent and Micrometer Tracing create spans for the same HTTP server request, the trace may contain two boundary spans describing one incoming request. By contrast, a server span accompanied by a service span or database span is a valid structure. Compare Span ID, Parent Span ID, Span Kind, instrumentation scope, and operation names before concluding there is a duplicate.

Principles:

1. Choose one mechanism to own auto-instrumentation for each framework boundary.
2. Let custom Observations add spans for distinct business operations.
3. If using the Java Agent, identify instrumentations overlapping Spring Observation and disable unnecessary ones per the exact agent version's configuration.
4. Use one unified tracing bridge/SDK for Micrometer Tracing if targeting a single OpenTelemetry pipeline.
5. Do not create duplicate `MeterRegistry` or exporter configurations for the same metric stream.
6. Inspect Resource and instrumentation scope to distinguish legitimate emission sources.

Micrometer Observation can produce both metrics and spans. Do not treat a timer metric and a span as duplicates just because they share an operation name; they are two different signal types answering different questions.

## Testing Observation and Tracing

Test at both the `Observation` layer and the export layer:

- `Observation` is created with the expected name.
- Low-cardinality key-values have stable value domains.
- High-cardinality key-values do not appear as metric dimensions.
- Metrics handlers produce expected measurements.
- Tracing handlers create spans when the OTel bridge is enabled.
- Spans have the right parent when `Observation` runs inside a request.
- Context is restored after `Observation` finishes.
- Async callbacks preserve trace context when propagation is configured.
- HTTP client/server properly inject and extract W3C context.
- No two spans unintentionally describe the same framework boundary.

You can use `TestObservationRegistry` from Micrometer's test utilities to verify `Observation` lifecycle and key-values. Use `SimpleMeterRegistry` or an appropriate test registry to verify metrics. For tracing, use a test exporter/`SpanProcessor` or integration test to verify Trace ID, Span ID, parent, and attributes. Test artifact versions must match the Micrometer/Spring Boot release in use.

## Troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| Metrics exist but no traces | Missing tracing handler/bridge or tracing exporter unconfigured | Check bridge dependency, `Tracer`, and OTLP tracing endpoint |
| Traces exist but Observation metrics missing | `MeterRegistry` or metrics handler unconfigured | Check Actuator, registry, and metric exporter |
| Custom `Observation` does not appear | Using an `ObservationRegistry` different from Boot's managed registry | Inject the Spring-managed registry and inspect handlers |
| HTTP request has two server spans | Java Agent and Spring Observation both instrumenting server boundary | Compare Span ID, parent, kind, and instrumentation scope |
| Child span becomes root after async | Context not propagated across executor/callback | Check `TaskDecorator` or context propagation |
| Metric produces too many time series | Dynamic ID/path placed in low-cardinality values | Move detailed data to high-cardinality span attributes or drop |
| Trace disconnects between two services | Propagator not injecting/extracting or client uninstrumented | Inspect `traceparent` on request and server extraction |
| OTLP receives no spans | Wrong endpoint/protocol or exporter unconfigured | Match HTTP/gRPC endpoint against Collector receiver |
| Operation has multiple similar metrics | Manual `Observation` and auto-instrumentation measuring the same quantity | Compare metric name, scope, tags, and emission sources |

## Implementation Checklist in Spring Boot

- Use Spring Boot Actuator with BOM-managed dependency versions.
- Choose one Micrometer Tracing bridge; for OpenTelemetry use `micrometer-tracing-bridge-otel`.
- Configure the OTLP exporter and endpoint matching the Collector's protocol.
- Configure sampling probability based on traffic targets and parent-based policy.
- Use the `ObservationRegistry` managed by Spring Boot.
- Use `Observation` for operations needing both metrics and traces.
- Use low-cardinality key-values for metric dimensions.
- Add high-cardinality values to spans only when justified and permitted.
- Create an `ObservationConvention` when standardizing across multiple call sites.
- Verify HTTP server/client observations and W3C propagation.
- Configure context propagation for executor/reactive boundaries.
- Check whether the Java Agent instruments the same boundaries as Spring Observation.
- Distinguish Micrometer `MeterRegistry` export from OpenTelemetry tracing export.
- Test metrics, spans, parent relationships, attributes, and duplicates.
- Never place secrets or personal data into Observation keys, baggage, or logs.

Spring Observation provides a unified model for describing operations; Micrometer Tracing converts those operations into spans; the OpenTelemetry bridge routes spans into the SDK and OTLP pipeline. The same `Observation` can generate metrics via `MeterRegistry`, though the two pipelines have distinct configurations and purposes. By using the right `ObservationRegistry`, separating low/high cardinality, propagating `Context` across asynchronous boundaries, and assigning one owner per framework boundary, Spring Boot applications can combine metrics and traces while keeping telemetry consistent and verifiable.
