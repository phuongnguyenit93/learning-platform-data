# Instrumentation Scope: Name, Version, and Meaning

A Java/Spring Boot application can emit telemetry from multiple sources: the OpenTelemetry Java Agent instruments Spring MVC and JDBC, an internal library creates spans for order business logic, another library records payment metrics, and a logging integration forwards log records to OpenTelemetry. When inspecting a trace, metric, or log, we need to know both which service emitted the data and which instrumentation component produced it.

OpenTelemetry represents telemetry origin at two distinct levels. **Resource** describes the running entity, such as the `orders-api` service in production. **Instrumentation scope** describes the instrumentation library or component that created the telemetry, such as `com.example.orders.instrumentation` version `2.4.0`. Scope distinguishes data origins within the same resource and preserves information about how telemetry was generated.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, scope matters when designing consistent spans, metrics, and logs for Java/Spring Boot applications. The scope name should be stable, the scope version should reflect the instrumentation library version, and the schema URL should indicate the semantic conventions followed by the data when an applicable schema is used.

## 1. What Is Instrumentation Scope?

Instrumentation scope identifies the instrumentation source that produced a group of telemetry. In the OpenTelemetry data model, a scope typically has these fields:

| Field | Meaning | Example |
|---|---|---|
| `name` | Name of the instrumentation library or component | `com.example.orders.instrumentation` |
| `version` | Version of the instrumentation library | `2.4.0` |
| `schema_url` | Schema address describing semantic conventions applied to the scope's data | Corresponding OpenTelemetry schema URL, if applicable |
| `attributes` | Additional metadata describing the scope, if supported by the API and pipeline | `instrumentation.mode=manual` |

Scope does not describe a single operation. One scope can emit many spans, metric instruments, or log records. For example, the `com.example.orders.instrumentation` library can create the `order.create` span, the `order.validate` span, and the `app.orders.created` counter; all can carry the same scope information.

Scope is typically attached to data as `InstrumentationScope` in the telemetry model. When exported over OTLP, spans, metrics, or log records are grouped by their corresponding resource and scope. Backends can use this metadata to display instrumentation origins, filter data, or assist investigation when multiple libraries emit signals within a single process.

## 2. Distinguishing Resource, Scope, and Record Attributes

These three metadata layers answer three distinct questions:

| Layer | Question | Example |
|---|---|---|
| Resource | Which entity is emitting telemetry? | `service.name=orders-api`, `service.version=1.4.0`, `deployment.environment.name=production` |
| Instrumentation scope | Which instrumentation component created the telemetry? | `name=com.example.orders.instrumentation`, `version=2.4.0` |
| Span/log/metric attributes | What characteristics does the specific event or measurement have? | `app.order.channel=web`, `http.request.method=POST`, `error.type=TimeoutException` |

For example, an `orders-api` process may use the Java Agent to instrument HTTP and JDBC while also using manual code to create business spans. The signals can share the same Resource because they come from the same service. Their scopes differ because the Java Agent and the internal instrumentation library are two distinct telemetry-producing sources. Each span's attributes further describe its specific operation.

```mermaid
flowchart TD
    R[Resource: service.name=orders-api] --> S1[Scope: OpenTelemetry Java Agent]
    R --> S2[Scope: com.example.orders.instrumentation]
    S1 --> A[HTTP / JDBC Spans]
    S2 --> B[Span order.create]
    S2 --> C[Metric app.orders.created]
    A --> D[Span attributes]
    B --> E[Span attributes]
```

Do not use `service.name` as the instrumentation scope name. `service.name` identifies the service in the system; scope name identifies the library or component creating telemetry. Similarly, a span name like `order.create` describes an operation, not a scope name. Putting request names, user IDs, or transaction IDs into the scope name causes metadata to change continuously and breaks grouping.

## 3. Choosing a Stable and Meaningful Scope Name

The scope name should identify a library or instrumentation component with clear ownership. For internal libraries, you can use a reverse-domain package name or a stable module name:

- `com.example.orders.instrumentation` for shared instrumentation of the orders service.
- `com.example.payments.instrumentation` for payment business instrumentation.
- `com.example.platform.messaging` for an internal library instrumenting message producers and consumers.

For custom instrumentation written directly inside an application, choose a name representing the module or package that owns the code. If multiple classes share a tracer and meter managed by the same library, they should share the same scope identity. If two independent libraries have separate release lifecycles, they should have separate scopes so telemetry origins remain identifiable.

Scope names should follow these principles:

1. Non-empty and stable across restarts.
2. Free of per-request, user, tenant, thread, or instance values.
3. Identifiable to the library or module owning the instrumentation.
4. Never using `service.name` in place of the library name.
5. Unchanged even if the deployed service name differs between staging and production.

Avoid creating a new scope per class or per request when they belong to the same instrumentation library. Too many granular scopes make metadata hard to manage and understand. Conversely, sharing a single scope across independent libraries obscures telemetry origins and complicates independent upgrades.

## 4. What Should Scope Version Describe?

Scope version is the version of the instrumentation library that generated the telemetry. For internal libraries, use the release version of the instrumentation module. For external libraries, use the version published by the library developer when the instrumentation provides it.

Do not confuse scope version with:

- **`service.version`:** the version of the running application or service, which belongs on the Resource.
- **OpenTelemetry API/SDK version:** the dependency version providing the API or SDK, not automatically the instrumentation library version.
- **Java or Spring Boot version:** runtime/framework versions, which are also not the scope version.
- **`service.instance.id`:** identifier of a running instance, which belongs on the Resource and typically changes when an instance is recreated.

For example, a service can have Resource `service.name=orders-api`, `service.version=1.4.0`; the Java Agent carries a scope version matching the agent release; and an internal instrumentation library carries scope version `2.4.0`. These values coexist because they describe different things.

When upgrading instrumentation logic without changing the service version, the scope version should still be updated to reflect the instrumentation library release. This allows comparing telemetry before and after changes to span naming, attributes, or metrics. If the scope version is unknown, leave it unset as supported by the API rather than inventing an ungrounded value.

## 5. Declaring Scope in the OpenTelemetry Java API

The OpenTelemetry API provides methods to obtain a `Tracer` and `Meter` by instrumentation scope name and version. Create them once at the library or component level and reuse them rather than creating a new scope per operation.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.trace.Tracer;

public final class OrderInstrumentation {
    private static final String SCOPE_NAME =
            "com.example.orders.instrumentation";
    private static final String SCOPE_VERSION = "2.4.0";

    private final Tracer tracer;
    private final LongCounter createdOrders;

    public OrderInstrumentation(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(SCOPE_NAME, SCOPE_VERSION);

        Meter meter = openTelemetry.getMeter(SCOPE_NAME, SCOPE_VERSION);
        this.createdOrders = meter.counterBuilder("app.orders.created")
                .setDescription("Number of successfully created orders")
                .setUnit("{order}")
                .build();
    }

    public Tracer tracer() {
        return tracer;
    }

    public void recordCreatedOrder() {
        createdOrders.add(1);
    }
}
```

In this example, `SCOPE_NAME` and `SCOPE_VERSION` identify the same instrumentation library for both traces and metrics. `app.orders.created` is the metric name, not the scope name. If the service has another instrumentation library, such as a payments module, that module should obtain its tracer and meter using its own scope name and version.

The OpenTelemetry API provides overloads to supply a schema URL as well. Use those overloads when the instrumentation emits data conforming to a specific semantic schema:

```java
Tracer tracer = openTelemetry.getTracer(
        "com.example.orders.instrumentation",
        "2.4.0",
        schemaUrl);
```

Here, `schemaUrl` must be the schema URL actually applicable to the scope's telemetry, chosen according to the semantic conventions version the library follows. Do not put an arbitrary URL or a generic documentation URL just to populate the metadata field. If no specific schema applies, use the overload without a schema URL.

Log APIs and scope metadata support can vary across OpenTelemetry API versions and logging integrations. When creating log records via the OpenTelemetry Logs API or bridge, ensure the logger is obtained from the same instrumentation scope owned by the library. When a logging backend automatically injects trace context, that correlates logs with traces; it does not replace scope metadata.

## 6. Scope for Tracer, Meter, and Logger

OpenTelemetry uses scope identity across signals to identify the instrumentation source:

- **Tracer:** creates spans. Scope name identifies which library created those spans.
- **Meter:** creates instruments such as counters, histograms, and observable gauges. Scope identifies which library defined and recorded the measurements.
- **Logger:** creates log records via the OpenTelemetry Logs API. Scope identifies which library emitted the log records.

A library can use the same scope name and version for its tracer, meter, and logger. This helps backends group signals by instrumentation source. Avoid using one scope name for the entire service when internal libraries have distinct responsibilities and release lifecycles.

For example: the Java Agent can create HTTP spans; `com.example.orders.instrumentation` creates business spans and the order counter; and the application's logging integration emits log records. When analyzing data, the Resource identifies `orders-api`, while scope metadata identifies which component produced each group of spans, metrics, or logs.

Not every logging framework emits OpenTelemetry log records directly. SLF4J, Logback, or Log4j 2 can be connected through an appender/bridge or instrumented by the Java Agent to add trace context. Distinguish injecting `trace_id`/`span_id` into logs from emitting log records carrying instrumentation scope metadata.

## 7. Schema URL and Semantic Conventions

Semantic conventions define standard attribute names and meanings for domains such as HTTP, databases, messaging, RPC, processes, and services. For example, standard HTTP attributes allow multiple applications to represent method, route, status, and server info uniformly. This enables backends and dashboards to analyze data more consistently across languages and frameworks.

A Schema URL identifies the schema describing the structure and meaning of attributes used in telemetry. In OpenTelemetry, a schema URL can be attached to a Resource or an Instrumentation Scope. It tells downstream components which schema version the data follows and provides a basis for transformation when schemas change.

Distinguish:

- Resource schema URL describes the schema of resource attributes.
- Instrumentation scope schema URL describes the schema applied to telemetry emitted by that scope.
- Semantic conventions are the naming and attribute-meaning rules; a schema URL references a concrete schema release where applicable.

Not every instrumentation needs to set a schema URL manually. If a library uses semantic conventions while the current API or release does not declare a schema URL, data can still be emitted; however, automatic downstream schema transformation may be limited. Follow the guidance for your library and semantic convention version.

When a schema changes attribute names or field meanings, do not rename fields arbitrarily in code assuming the backend will understand. Identify the source schema version, whether transformation tools support it, and how existing dashboards/queries will behave after conversion. If compatibility must be preserved, you may need Collector transformations or staged consumer updates.

## 8. Scope Attributes and Additional Metadata

Some API versions or pipelines support scope attributes to add metadata about the instrumentation library. For example, they may describe the instrumentation mode or module category. These attributes belong to the scope, not to individual spans or metric data points.

Add scope attributes only when they are stable and useful for identifying or analyzing the instrumentation source. Do not put per-request changing values—such as user ID, tenant ID, trace ID, full URL, or order ID—into scope attributes. Those values do not describe the library and will fragment metadata.

To describe environment, cluster, or service version, use appropriate Resource attributes. To describe an operation, use span/log/metric attributes per semantic conventions. If the API in use does not support scope attributes yet, do not simulate them by attaching the same attribute to every span just for parity.

## 9. How to Inspect Scope in Exported Data

When inspecting a trace, metric, or log in the backend, select an identifiable operation such as `POST /orders`, then verify the metadata layers:

1. The Resource has `service.name=orders-api` and `service.version` matching the deployment.
2. Server spans created by the agent carry the scope matching the agent instrumentation.
3. The business span `order.create` carries the internal instrumentation library's scope.
4. Metric `app.orders.created` is grouped under the scope of the same library that defined the instrument.
5. Scope version reflects the instrumentation release; resource service version reflects the application release.
6. Schema URL appears in the right place if the scope or resource declared a schema.

If the backend does not display scope metadata, inspect raw OTLP data or an intermediate telemetry inspector to determine whether metadata was lost at the exporter, Collector, format conversion, or backend. Do not assume scope is missing just because the backend UI hides the field.

Common issues:

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Multiple telemetry items share one scope name despite coming from different libraries | Shared scope name used across separate responsibilities | Locate where tracers/meters/loggers are created and split scopes per library |
| Scope name changes across requests | Name constructed from dynamic values | Use a stable constant at the instrumentation library level |
| Scope version matches `service.version` | Library version confused with service version | Inspect scope and resource metadata separately |
| Scope version is missing | Version omitted or UI hides the field | Check tracer/meter initialization API calls and OTLP payload |
| Standard attributes have inconsistent names | Instrumentations use different schemas/conventions | Inspect schema URL, semantic convention version, and transformation config |
| Logs lack scope metadata | Logging path does not emit OTel log records or bridge drops scope | Inspect logging integration and actual log record payloads |

## 10. Designing Scope for Java/Spring Boot Applications

For a Spring Boot service, apply these guidelines:

1. Let the Java Agent manage scopes for its own instrumentations; do not rename agent scopes to the service name.
2. Create dedicated scopes for business instrumentation libraries owned by your development team, such as `com.example.orders.instrumentation`.
3. Use the same scope name and version for tracers and meters belonging to the same library.
4. Update the scope version according to the instrumentation library's release lifecycle; manage `service.version` independently per application release.
5. Set a schema URL only when telemetry conforms to a specific schema and its version can be identified.
6. Keep scope attributes strictly to stable metadata without per-request or sensitive details.
7. Verify scope metadata across traces, metrics, and logs after passing through the Collector to the backend.

In a multi-service system, scope naming conventions should be documented and used consistently. A shared instrumentation library used across multiple services can keep the same scope name/version while each service's Resource differs. This makes it possible to compare how the library emits telemetry across services and detect the impact of an instrumentation upgrade.

## 11. Pre-Release Instrumentation Checklist

- Scope name accurately identifies the library or module producing telemetry and stays stable across restarts.
- Scope version is the instrumentation library version, not `service.version`, Java version, or OpenTelemetry SDK version.
- Resource attributes accurately identify the service, version, and deployment environment.
- Span names describe operations; span attributes describe operation context; scope name contains no dynamic values.
- Tracer and meter from the same library share a consistent scope identity.
- Logger or logging bridge preserves scope metadata when emitting OpenTelemetry log records.
- Schema URL is placed at the right level and points to the actually applied schema; no arbitrary URLs.
- Scope attributes contain only stable, useful, and non-sensitive metadata.
- Collector and backend preserve scope/resource metadata needed for querying and investigation.

When Resource tells you telemetry came from `orders-api`, instrumentation scope tells you which component produced it, and record attributes explain the specific operation. Keeping these three layers separate gives traces, metrics, and logs clear provenance, simplifies comparisons across libraries, and makes instrumentation upgrades safer in Java/Spring Boot applications.
