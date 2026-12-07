# Relationship between OTel, Micrometer, and Spring Observation

## Learning objectives

After this lesson, learners will be able to:

- Distinguish the roles of OpenTelemetry, Micrometer, and Spring Observation in Java/Spring Boot applications.
- Explain how a single Observation can generate both metrics and traces through handlers.
- Understand the role of the Micrometer Tracing bridge when using OpenTelemetry as the tracing implementation.
- Design separate export paths for traces, metrics, and logs; avoid assuming all three signals always flow through the same SDK or exporter.
- Configure instrumentation, context propagation, cardinality, and testing to prevent duplicate data or missing context.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context, from span design and propagation to sampling, semantic conventions, and exporting telemetry via the Collector.

In the Spring ecosystem, an application can use Spring Observation to describe an operation to observe, Micrometer to record metrics and tracing, and a bridge to connect tracing with OpenTelemetry. At the same time, the OpenTelemetry Java agent can also instrument HTTP, JDBC, or messaging. Without understanding the boundaries of each layer, teams easily produce two spans for one call, export duplicate metrics, or assume enabling the tracing bridge automatically sends all logs to OpenTelemetry.

## 1. Three components solving three layers of problems

OpenTelemetry, Micrometer, and Spring Observation are closely related, yet are not three names for the same library.

| Component | Primary role | Question the component answers |
|---|---|---|
| Spring Observation | Abstraction in the Spring ecosystem to describe an observable operation and supply context to handlers. | "What operation is running, what context does it have, and when does it start/stop?" |
| Micrometer | Metrics instrumentation facade and tracing abstraction for Java applications; provides registries, instruments, and integrations with many systems. | "How do we record and export measurements or tracing using an application-friendly API?" |
| OpenTelemetry (OTel) | Open standard for telemetry, including data model, API/SDK, context propagation, semantic conventions, and OTLP. | "What structure and semantics does telemetry have, and how is it propagated and processed?" |

Spring Observation is built on top of the Micrometer ecosystem. An Observation can be handled by multiple handlers: one handler records metrics, another creates spans, and others can add behavior as needed. Micrometer Tracing provides the tracing abstraction; a bridge such as `micrometer-tracing-bridge-otel` connects that abstraction to OpenTelemetry.

OpenTelemetry can be used directly via its API/SDK, or underneath an abstraction like Micrometer Tracing. Using Spring Observation does not make OpenTelemetry disappear; it provides an integration layer tailored to Spring applications.

## 2. Observation: the starting point at the Spring application level

### 2.1. Observation describes an operation

An Observation represents a meaningful operation to track. That operation could be handling an HTTP request, calling a dependency, processing a message, or performing business logic such as creating an order.

An Observation has a name, context, and lifecycle. Depending on the operation, the context can hold the operation name, selected input details, outcome, exceptions, and key-value pairs for metrics or tracing. An Observation typically passes through states such as created, started, and stopped; it can record errors and events during execution.

Crucially, business code can create an Observation without separately creating both a timer and a span. Handlers registered with `ObservationRegistry` decide what data is produced from that Observation.

### 2.2. ObservationRegistry and handlers

`ObservationRegistry` coordinates Observations and registered handlers. A handler receives lifecycle callbacks and translates context into a concrete data type or behavior.

Common roles include:

- **Meter observation handler:** creates or updates meters, typically a timer or measurements related to duration and invocation counts.
- **Tracing observation handler:** uses Micrometer Tracing to create spans and update span status.
- **Observation convention:** standardizes the Observation name and key-values used for a class of operations.
- **Observation filter:** enriches or adjusts context when an Observation is processed.
- **Observation predicate:** decides which Observations are allowed to be created based on application policy.

A single Observation can be processed by multiple handlers. As a result, one operation can produce both a timer and a span. Handlers are configured by the framework or application; without matching handlers, an Observation does not automatically become data sent to a backend.

### 2.3. Example creating a business Observation

The following example describes an order creation operation:

```java
public Order createOrder(String channel, String orderId, OrderRequest request) {
    return Observation.createNotStarted("order.create", observationRegistry)
        .lowCardinalityKeyValue("order.channel", channel)
        .highCardinalityKeyValue("order.id", orderId)
        .observe(() -> orderRepository.save(map(request)));
}
```

This example assumes `observationRegistry` has been injected into the service. The Observation is given a stable name `order.create`; `order.channel` is a low-cardinality key when the channel value set is finite. `order.id` is a high-cardinality key and should only be recorded when truly needed for traces or diagnostics, under access control, retention, and sensitive-data protections.

Not every high-cardinality key automatically becomes a metric tag. Even so, conventions should be clear so handlers or conventions do not push continuously changing values into metrics. Metrics need bounded dimensions; traces can carry selective extra detail.

## 3. Micrometer Metrics and Micrometer Tracing

### 3.1. Micrometer Metrics

Micrometer provides familiar meter types such as counters, timers, gauges, distribution summaries, and observable instruments. Meters are registered with a `MeterRegistry`. The concrete registry decides how data is recorded and exported to target systems.

In Spring Boot, Actuator and Micrometer typically supply metrics for the JVM, HTTP server, connection pools, and select framework components. Spring Observation can integrate with Micrometer to generate timers and tags for instrumented operations.

Key concepts to distinguish:

- **Meter:** a registered measurement, such as request count or processing duration.
- **MeterRegistry:** manages meters and connects to a concrete registry/exporter.
- **Tag:** a classification dimension of a metric. Value sets should be finite and meaningful.
- **Timer:** records invocation counts and duration; can provide distributions depending on registry configuration.
- **Counter:** records monotonically increasing values, such as successful operations.

Micrometer Metrics can export to many backends depending on the registry used. When OTLP is needed, select an OTLP registry or integration compatible with your Spring Boot/Micrometer version. Do not assume all Micrometer metrics automatically flow through the OpenTelemetry SDK metrics exporter.

### 3.2. Micrometer Tracing

Micrometer Tracing provides a tracing abstraction so applications or frameworks can create spans, access the current span, propagate context, and interact with a tracer without coupling tightly to one tracing implementation.

A bridge implements this abstraction using an underlying tracing library. Common options in the Micrometer ecosystem include bridges to Brave or OpenTelemetry. When selecting `micrometer-tracing-bridge-otel`, Micrometer Tracing uses OpenTelemetry as the tracing implementation.

A bridge does not mean the entire OpenTelemetry SDK and every signal are configured. Distinguish:

- The Micrometer Tracing bridge connects Micrometer's tracing API to OpenTelemetry.
- The OpenTelemetry SDK and exporter handle processing and exporting traces as configured by the integration.
- Micrometer `MeterRegistry` manages metrics and has its own export path.
- The logging framework continues managing log records; tracing integration may add trace/span IDs to MDC.

### 3.3. OpenTelemetry directly vs via Micrometer

Two integration styles are common:

1. **Spring Observation/Micrometer as the instrumentation layer:** application code creates Observations or relies on Spring's built-in instrumentation; handlers generate metrics and tracing; the Micrometer Tracing bridge connects spans to OpenTelemetry.
2. **Direct OpenTelemetry API:** application code obtains `Tracer`, `Meter`, or corresponding APIs to create telemetry; the SDK manages processing and export.

Both styles can coexist when boundaries are clearly divided. For instance, use Observation for HTTP and business flows following Spring conventions, while using the OpenTelemetry API directly for a standalone library or cases needing features not exposed by the abstraction. Avoid instrumenting the exact same operation with both Observation and a custom span unless intentionally establishing a distinct parent-child relationship.

## 4. Data flow in a Spring Boot application

A typical architecture can be represented as follows:

```mermaid
flowchart TD
    APP[Spring Boot application]
    OBS[Spring Observation]
    REG[ObservationRegistry]
    MH[Micrometer meter handler]
    TH[Micrometer tracing handler]
    MET[MeterRegistry]
    BRIDGE[Micrometer Tracing bridge for OTel]
    OSDK[OpenTelemetry tracing SDK]
    OTLP[OTLP exporter]
    COL[OpenTelemetry Collector]
    BACKEND[Telemetry backend]
    LOG[Logging framework / MDC]
    APP --> OBS
    OBS --> REG
    REG --> MH
    REG --> TH
    MH --> MET
    TH --> BRIDGE
    BRIDGE --> OSDK
    OSDK --> OTLP
    OTLP --> COL
    COL --> BACKEND
    APP --> LOG
    TH -. trace context .-> LOG
```

The diagram shows that an Observation can produce two data streams: metrics via MeterRegistry and traces via the Micrometer Tracing bridge. Logs remain managed by the logging framework; tracing integration can add trace context so logs correlate with spans. The metrics export path depends on the configured registry. The traces path depends on the bridge, SDK, and exporter.

The Collector typically receives OTLP, applies processors, and forwards data to backends. If metrics are exported via another registry, configure matching receivers/exporters or move to a unified OTLP path per the chosen architecture.

## 5. Integrating with Spring Boot

### 5.1. Auto-configuration

Spring Boot can auto-configure many observability components based on classpath dependencies and application configuration. Actuator provides endpoints and observability infrastructure; Micrometer provides metrics; Spring Observation connects Spring instrumentation with handlers; Micrometer Tracing can supply the tracing abstraction and bridge.

When adding dependencies, understand what each dependency activates. For example, adding the OpenTelemetry bridge provides the tracing implementation for Micrometer Tracing. Adding the OTLP exporter supports the trace export path. An OTLP metrics registry, if chosen and supported in the running version set, handles exporting metrics along Micrometer's path.

Do not check only whether the application starts cleanly. Verify in practice that Observations are created, spans/metrics appear, resources are accurate, and the Collector receives data.

### 5.2. Illustrative dependencies

The Gradle example below shows common dependency groups; versions should be managed by a compatible Spring Boot dependency management/BOM:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Micrometer Tracing using OpenTelemetry as the tracing implementation
    implementation("io.micrometer:micrometer-tracing-bridge-otel")

    // OTLP exporter for OpenTelemetry tracing
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

This is an illustrative dependency set for the tracing path. Metrics need a `MeterRegistry` matching the desired backend; if using OTLP metrics via Micrometer, add the corresponding registry per your version's documentation. Logging correlation also requires matching logging/MDC configuration. Do not add multiple registries or exporters simultaneously just because they all support OTLP.

### 5.3. Service and export configuration

Service identity and endpoint settings should be supplied per environment, typically via environment variables or deployment configuration. For OpenTelemetry, values such as service name, resource attributes, OTLP endpoint, protocol, and TLS must align with the Collector.

Example variables commonly used when the tracing path uses OpenTelemetry:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Variable names and how the bridge reads configuration depend on the Micrometer Tracing bridge version, OpenTelemetry SDK, Spring Boot, and how the application initializes the SDK. Confirm the configuration is consumed by the intended component. An unencrypted internal endpoint is only suitable for controlled test environments; production requires TLS, authentication, secret management, and network policies.

## 6. Conventions, metric names, and semantic conventions

### 6.1. ObservationConvention

ObservationConvention standardizes the name and key-values of an Observation for a class of operations. For example, an HTTP server convention selects the observation name and required HTTP attributes. A business convention can define `order.create` along with stable key-values.

Conventions keep data consistent across services of the same kind. If every team invents its own metric and span names, shared dashboards and queries become difficult to maintain. Define conventions for critical business operations and keep names stable across releases.

### 6.2. Low-cardinality and high-cardinality key-values

Micrometer Observation distinguishes low-cardinality and high-cardinality key-values. This distinction helps handlers decide which data suits metrics and which should stay restricted to tracing or detailed context.

| Type | Example | Usage guidance |
|---|---|---|
| Low-cardinality | HTTP method, route template, status class, order channel from a finite set | Can be used as metric tags and span attributes where appropriate. |
| High-cardinality | Request ID, order ID, user ID, URLs with dynamic IDs | Do not place in metric tags; consider only for controlled traces/logs. |

For example, route `/orders/{id}` can be a bounded dimension; `/orders/983721` creates a distinct value for every order. Normalize routes before feeding them into metrics.

### 6.3. Mapping to OpenTelemetry semantic conventions

Micrometer and Spring have their own naming conventions for meters and Observations; OpenTelemetry has semantic conventions for span attributes, metrics, and resources. Do not assume Micrometer metric names and OTel metric names are always identical or mapped one-to-one.

When bridges or instrumentations translate data, inspect the actual mapping of your running version. For telemetry created directly via the OTel API, prefer corresponding semantic conventions. For Spring Observations, use conventions and tags supplied by the framework or customize them per version guidelines. When swapping bridges or upgrading, verify dashboards, alerts, and queries because names or attributes may change.

## 7. Context propagation and log correlation

### 7.1. Context across HTTP and messaging

Micrometer Tracing provides abstractions for tracers and propagators. When using the OpenTelemetry bridge, tracing context can be propagated using OpenTelemetry's propagation mechanisms, commonly W3C Trace Context for HTTP. On the sending side, context is injected into a carrier; the receiving side extracts context to continue the trace.

For messaging, define how context travels via message headers and choose a suitable span relationship model. A consumer may process a message after a long delay; in batch or multi-message scenarios, span links may represent the relationship better than a single parent.

### 7.2. Context in asynchronous tasks

When tasks switch threads or execute in an executor, current context may not propagate automatically if frameworks/instrumentations lack support. Verify propagation for executors, `@Async`, schedulers, reactive pipelines, and callbacks used by the application. Where needed, capture context at submission time and restore it inside the task using the appropriate API.

Never start a fresh span on a worker without preserving its link to the originating context. If context is lost, traces fragment and operators cannot see the full request path.

### 7.3. Trace ID in logs

Micrometer Tracing and logging integrations can populate trace ID/span ID into MDC. The logging framework can then render these fields in log patterns or structured logs. This is log-to-trace correlation; it does not automatically mean logs have been converted into OpenTelemetry Log Records or exported over OTLP.

Verify actual logs contain trace ID/span ID while inside a span, and that those fields are cleared/restored properly when threads are reused. Avoid placing tokens, passwords, sensitive request payloads, or personal identifiers into MDC and logs.

## 8. Avoiding duplicate instrumentation

A Spring Boot application may simultaneously have Spring Observation, Micrometer Tracing, the OpenTelemetry Java agent, and manual instrumentation enabled. If multiple mechanisms instrument the same boundary, data can be duplicated.

Cases to watch for:

- Spring MVC creates an Observation for the HTTP server, while the Java agent also instruments the servlet container and creates a server span.
- Micrometer Tracing creates a client span for an HTTP client, while the agent instruments the same client library.
- An Observation handler creates a timer, while another instrumentation exports an equivalent metric.
- The Micrometer Tracing bridge and custom OTel API both create spans for a business operation without clear hierarchy.
- A log record is sent via an OTLP appender while simultaneously collected from stdout.

To resolve this, build a table identifying the instrumentation owner for each boundary: HTTP server, HTTP client, database, messaging, and business logic. Choose one primary mechanism per operation. If combining them, define the intended parent/child hierarchy and inspect real traces. Disable redundant instrumentation through supported agent or framework settings rather than arbitrarily dropping useful spans.

## 9. Sampling, resources, and cost

Trace sampling is typically configured in the tracing SDK or tracing management layer. When using the Micrometer Tracing bridge with OpenTelemetry, determine where the sampler is configured and verify the bridge/SDK actually picks up that setting. Do not assume one component's sampling setting automatically applies to all SDKs if an application holds multiple tracing implementations.

Metrics require managing cardinality, meter counts, tag combinations, and export intervals. Logs require managing volume, retention, redaction, and access controls. The Collector can batch, filter, limit memory, or route data, but does not replace controls inside the application.

Resource attributes should describe the service and environment stably: `service.name`, `service.namespace`, `service.version`, `deployment.environment.name`. Avoid attaching request ID or user ID to resources; those values are request-scoped and high-cardinality.

## 10. Testing Observation, Micrometer, and OpenTelemetry integration

Testing should verify each data path individually as well as the links between them.

### 10.1. Testing Observation

Create a test `ObservationRegistry` and register appropriate handlers to verify Observations start, stop, and record errors. For business Observations, check the name, low-cardinality key-values, and high-cardinality key-values. Confirm Observations are not created when a predicate intentionally skips the operation.

### 10.2. Testing metrics

Use an appropriate test registry to verify meters are created with expected names, units, and tags. Verify tags do not include individual IDs or dynamic values. Confirm one operation increments the measurement only once, preventing duplicate recording from two instrumentation owners.

### 10.3. Testing traces

With the Micrometer Tracing OpenTelemetry bridge, confirm spans are created from Observations and exported to the exporter/Collector. Check trace ID, parent span, span name, kind, status, and attributes. Send a request across at least two services to verify propagation.

### 10.4. Testing logs

Emit a log inside an active span and verify trace ID/span ID appear in structured logs or the MDC pattern as designed. If logs are sent over OTLP, verify log records in their own pipeline. Confirm there are no duplicate records from collecting both stdout and an appender.

### 10.5. Testing with the Java agent enabled

Run integration tests with the exact Java agent and framework versions planned for deployment. Compare traces before and after enabling the agent to catch duplicate spans at HTTP, JDBC, or messaging boundaries. Check metric counts and log correlation when both Observation and the agent are enabled.

## 11. Example architecture and selection workflow

Suppose `orders-service` is a Spring Boot application already using Actuator. The team wants HTTP/JVM metrics, cross-service traces, business spans for order creation, and logs with trace IDs.

One way to assign responsibilities is:

| Need | Responsible component | Verification |
|---|---|---|
| HTTP Observation and timer metrics | Spring Observation + Micrometer MeterRegistry | Meter names, tags, number of time series. |
| Tracing from Observation | Micrometer Tracing + OpenTelemetry bridge | Spans have proper parents, attributes, and status. |
| Business spans | Spring Observation or OTel API, chosen per team convention | No duplicate spans; stable names and valid context. |
| Export traces | OpenTelemetry SDK/exporter via bridge to Collector | OTLP, TLS, retries, batching, and export errors. |
| Export metrics | Selected registry, e.g., an OTLP-capable registry or separate metrics backend | Confirm only one primary export path exists. |
| Logs with trace ID | Logging framework + MDC integration | Trace ID/span ID present and not leaking across requests. |

Implementation steps:

1. Inventory existing dependencies and instrumentation, including Actuator, Micrometer, tracing bridges, Java agent, and logging integrations.
2. Choose Observation as the default abstraction for Spring and suitable business operations.
3. Choose the OpenTelemetry tracing bridge; identify where the SDK, sampler, exporter, and resource are configured.
4. Choose the metrics registry and export path; check whether metrics actually travel through the OTel SDK or a Micrometer registry.
5. Define how logs are produced, how trace context is attached, and how log records are exported if OTLP Logs is needed.
6. Disable or adjust duplicate instrumentation in the agent or framework.
7. Run integration tests across HTTP, databases, and messaging; cross-check traces, metrics, and logs in the backend.
8. Configure sampling, cardinality budgets, redaction, TLS, retention, and alerts for the Collector/exporters.

## 12. Common misconceptions

- **Spring Observation is the OpenTelemetry API.** Observation is a Spring/Micrometer abstraction; bridges and handlers connect it to a tracing implementation or metrics registry.
- **Micrometer and OpenTelemetry compete to do the exact same job.** Micrometer provides Java-friendly abstractions/registries; OpenTelemetry provides the standard and telemetry implementation that can run underneath.
- **Adding `micrometer-tracing-bridge-otel` automatically turns all metrics into OTel metrics.** This bridge connects tracing; metrics still need a MeterRegistry and matching export path.
- **Having a trace ID in logs means logs are exported via OTLP.** MDC correlation only adds context to logs; the log export path is a separate configuration.
- **One Observation always produces only one type of data.** Multiple handlers can create both metrics and traces from the same Observation.
- **Enabling Spring Observation and the Java agent together is always safe.** Both can instrument the same HTTP/JDBC boundary and emit duplicate spans or metrics.
- **Low-cardinality and high-cardinality are just descriptive labels.** The distinction directly governs what is safe as metric tags versus what should be restricted to traces/logs.

## 13. Self-assessment checklist

- [ ] I can explain the roles of Spring Observation, Micrometer, and OpenTelemetry.
- [ ] I understand ObservationRegistry and how handlers produce metrics and traces.
- [ ] I can distinguish Micrometer MeterRegistry from the Micrometer Tracing bridge.
- [ ] I know how the OpenTelemetry bridge connects tracing and where the SDK/exporter are configured.
- [ ] I understand the separate metrics export path and do not assume metrics flow through the OTel tracing bridge.
- [ ] I distinguish trace correlation in MDC from exporting OpenTelemetry Logs.
- [ ] I choose low-cardinality and high-cardinality key-values for their intended purposes.
- [ ] I verify propagation across HTTP, executors, and messaging.
- [ ] I assign an instrumentation owner per boundary and check for duplicate spans/metrics.
- [ ] I test traces, metrics, logs, and the Collector with real data.

## Conclusion

Spring Observation provides an abstraction to describe observable operations in Spring applications. Micrometer handles metrics and provides a tracing abstraction; the OpenTelemetry bridge connects Micrometer tracing to OpenTelemetry. The OpenTelemetry SDK/exporter and Collector handle processing, transport, and routing telemetry according to the chosen architecture. Metrics, traces, and logs can take different paths, so clearly identify the registry, bridge, exporter, and logging integration for each signal. Understanding these boundaries lets teams leverage Spring instrumentation, uphold OpenTelemetry standards, and avoid duplicate data or lost context.
