# Specification, API, SDK, and Implementation Projects

OpenTelemetry (OTel) provides an open architecture for applications to emit traces, metrics, and logs following unified conventions. In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the goal is to integrate OpenTelemetry into Java/Spring Boot applications to collect all three signals with a shared context, design spans, propagate context, configure sampling, and export telemetry through the Collector to diagnose request flows across services.

To implement it properly, you need to distinguish four concepts that are often conflated: the **specification** defines the contract; the **API** is the surface that application code and instrumentation libraries call; the **SDK** implements the API and processes telemetry data; and **implementation projects** provide language-specific implementations, automatic instrumentation, the Collector, and integrations with observability systems.

## 1. Overall Architecture

A typical OpenTelemetry flow in a Spring Boot application consists of the following layers:

1. The application and libraries generate telemetry via automatic instrumentation or manual instrumentation.
2. The OpenTelemetry API provides types and operations independent of any backend vendor.
3. The OpenTelemetry SDK receives the data, attaches the Resource, applies sampling or aggregation, runs processors, and forwards data to the exporter.
4. The exporter sends telemetry over OTLP or an appropriate protocol to the OpenTelemetry Collector or directly to a backend.
5. The Collector receives, processes, and routes telemetry to one or more storage and analysis systems.

Common flow used in production environments:

```mermaid
flowchart LR
    A[Spring Boot application] --> B[Instrumentation]
    B --> C[OpenTelemetry API]
    C --> D[OpenTelemetry SDK]
    D -->|OTLP| E[OpenTelemetry Collector]
    E --> F[Trace backend]
    E --> G[Metrics backend]
    E --> H[Log backend]
```

The layers have clear boundaries. The application does not need to depend on backend-specific APIs. The SDK can change exporter configurations without forcing business code changes. The Collector can ingest data from multiple applications, apply centralized policies, and forward it to multiple destinations.

OTel is not a database, a dashboard UI, or a single observability backend. It standardizes how telemetry is generated, represented, transmitted, and processed so that different components can interoperate.

## 2. What Does the OpenTelemetry Specification Define?

The specification is the shared technical contract of the ecosystem. It describes the behavior and data structures that APIs, SDKs, instrumentation, exporters, and the Collector must follow. It enables an instrumentation library to emit telemetry compatible with multiple SDKs and backends.

Key parts include:

| Specification Component | Role |
| --- | --- |
| Trace API and trace data model | Describes how to create spans, parent-child relationships, events, links, and trace status |
| Metrics API and metrics data model | Describes instruments, measurements, aggregation, temporality, and metric representation |
| Logs data model and Logs API | Describes log records, severity, body, attributes, and correlation with traces |
| Context propagation | Defines how trace context and baggage are transmitted across process boundaries |
| Resource and instrumentation scope | Describes the entity emitting telemetry and the library that produced the telemetry |
| Semantic conventions | Standardizes attribute names, span names, metrics, and attribute values by business or technology domain |
| OTLP | Defines the protocol for transmitting telemetry between SDKs, the Collector, and supporting components |

The specification does not force every language to have the same code syntax. Java, Go, or Python may have different data types and syntax, but their behavior and data models must conform to the shared contract.

It is also important to distinguish the **specification** from the **implementation**. For example, the specification describes the API for creating spans; the OpenTelemetry Java project provides the corresponding Java interfaces and classes. The specification describes OTLP; the SDK or Collector provides the component that actually encodes, sends, and receives the data.

Each component in the ecosystem may have different stability and support levels depending on the version. When choosing a library or feature for production, check the support status of the exact version in use rather than assuming all signals and integrations share the same maturity level.

## 3. OpenTelemetry API: The Contract Used by Application Code

The API is the interface layer between application code, libraries, and the instrumentation ecosystem. Business code uses the API to create spans, record measurements, or emit structured logs without needing to know which backend the telemetry will be sent to.

In Java, the main API groups include:

- **Trace API:** `TracerProvider`, `Tracer`, `SpanBuilder`, `Span`, and context-related types.
- **Metrics API:** `MeterProvider`, `Meter`, and instruments such as Counter, UpDownCounter, Histogram, and Gauge.
- **Logs API:** types for creating log records and correlating logs with the current context.
- **Context API:** holds and retrieves the current context, supporting context propagation across synchronous and asynchronous operations.

Applications typically obtain a `Tracer` or `Meter` from an `OpenTelemetry` instance. The name and version of the instrumentation library are passed when obtaining this object to create an **instrumentation scope**. The scope helps analysts know which library and version generated the telemetry.

For example, an order-processing library might create a tracer named `com.example.orders`. Spans created from that tracer carry the corresponding scope information. This scope is distinct from a Resource: the scope describes the instrumentation library, whereas the Resource describes the service or process emitting the telemetry.

An important characteristic is that the API can exist without an active SDK. When no SDK is installed or enabled, a no-op implementation ensures that instrumentation calls emit no data. As a result, libraries can integrate the OpenTelemetry API without requiring every application using that library to configure a telemetry backend.

The API should be used at meaningful observability boundaries. Avoid creating spans for every tiny function or recording metrics with continuously changing label values. Instrumentation should help explain system behavior at a reasonable cost.

## 4. OpenTelemetry SDK: Where Telemetry Is Processed and Exported

The SDK is the runtime implementation of the API. The SDK receives generated data, applies configuration, manages the telemetry lifecycle, and forwards data to exporters. In Java, an application can configure the SDK directly, use the Spring Boot starter, or let the Java agent configure the SDK automatically.

Providers are typically configured separately for each signal:

- `TracerProvider` manages tracer creation and trace pipeline configuration.
- `MeterProvider` manages meters, readers, views, and aggregation for metrics.
- `LoggerProvider` manages log record creation and log processing.

### 4.1 Trace Pipeline

A trace pipeline typically consists of the following components:

- **Sampler:** decides which spans or traces are recorded according to the sampling policy.
- **SpanProcessor:** receives spans when they start or end, then forwards ended spans to an exporter or queue.
- **SpanExporter:** sends spans out of the process, usually via OTLP.
- **Resource:** attaches metadata about the service, version, environment, and running application instance.

For asynchronous processing, `BatchSpanProcessor` groups multiple spans into batches before exporting. This reduces the number of export calls and minimizes impact on business threads. `SimpleSpanProcessor` can be useful for testing or simple diagnostics, but is generally not suitable for high-volume production loads.

Sampling should be treated as a trace-level policy. With parent-based sampling, the parent span's decision is inherited so services within the same trace maintain consistency. Head sampling makes the decision early when a span is created. Tail sampling can decide after the Collector receives all spans of a trace, such as keeping traces with errors or high latency. Tail sampling requires routing spans of the same trace to the same Collector instance running the corresponding processor; if distributed arbitrarily, the Collector may lack sufficient data to make an accurate decision.

### 4.2 Metrics Pipeline

The Metrics SDK receives measurements from instruments, applies views and aggregations, and uses a `MetricReader` to collect and export data periodically or through an appropriate mechanism. Common instruments:

| Instrument | Typical Usage |
| --- | --- |
| Counter | Counts monotonically increasing events, e.g., number of processed orders |
| UpDownCounter | Tracks values that can increase or decrease, e.g., number of pending tasks |
| Histogram | Records distributions, e.g., processing duration or payload size |
| Gauge | Observes a value at the time of measurement, e.g., resource utilization |

Views allow adjusting how an instrument is aggregated or which attributes are retained. This is an important mechanism for controlling cardinality. If a metric includes attributes like `user.id`, `request.id`, or URLs containing identifiers, the number of time series can grow rapidly and increase storage and query costs.

### 4.3 Logs Pipeline

The Logs SDK processes log records and can work with bridges or appenders to bring logs from logging frameworks into the OpenTelemetry model. A log record can carry a timestamp, observed timestamp, severity, body, attributes, and trace context.

Do not assume that enabling a trace exporter will automatically collect all application logs. Integration depends on the Java agent, starter, bridge, appender, and logging library version. Clarify whether logs flow through the OpenTelemetry pipeline or continue to be collected by an existing logging agent to avoid duplicate delivery or dropped logs.

### 4.4 Resource and SDK Configuration

A Resource is a set of attributes describing the entity producing telemetry. For a Spring Boot service, commonly used attributes include:

- `service.name`: logical name of the service, e.g., `order-service`.
- `service.version`: application version.
- `service.instance.id`: identifier of a specific instance.
- `deployment.environment.name`: deployment environment such as staging or production.
- Other platform attributes when needed to describe containers, Kubernetes, or hosts.

The Resource should be attached consistently across all signals of the same service. Do not use Resource to store per-request data; such data belongs in span attributes, log attributes, or metric attributes depending on the purpose.

The SDK also needs proper lifecycle shutdown. When the application stops, processors and exporters must be given an opportunity to flush queued data before the process terminates. If the SDK is closed too early or does not wait for flushing, final telemetry may be lost.

## 5. Data Model and Shared Context

OpenTelemetry defines data models so traces, metrics, and logs can be correlated and analyzed together.

### 5.1 Traces and Spans

A trace describes the journey of a request or job across multiple components. A trace consists of one or more spans. Each span represents an operation with a start time, end time, and its own context.

A span can contain:

- Operation name, start time, and duration.
- Span context consisting of trace ID, span ID, and trace flags.
- Parent-child relationship with another span.
- Span kind such as internal, server, client, producer, or consumer.
- Attributes describing the operation, e.g., HTTP method, database name, or business state.
- Events recording significant milestones during the span's lifecycle.
- Links connecting the span to other span contexts without necessarily creating a parent-child relationship.
- Status indicating the outcome, especially when the operation fails.

Parent and child spans help break down processing time. For example, an HTTP request to an order service might contain a controller span, a database query span, and a span calling a payment service. When viewing the trace, operators can identify where time was spent and at which boundary an error occurred.

### 5.2 Metrics

Metrics represent measurements aggregated over time. They are well suited for tracking trends, load, latency, and error rates at scale. Histograms are commonly used to track latency distributions, enabling percentile calculation when supported by the backend.

Metrics do not replace traces. A metric showing an increased error count indicates a widespread issue; traces help investigate a specific request and pinpoint the failing path. When needing to link both data types, exemplars can be used if supported by the pipeline and backend.

### 5.3 Logs

Logs record detailed events, typically with a body and attributes describing the context. A log record can carry a trace ID and span ID so operators can navigate from a log entry to the corresponding trace. If the log is emitted within the current span's context and the bridge preserves context properly, this correlation is much more reliable.

### 5.4 Context, Resource, and Instrumentation Scope

These three types of metadata answer different questions:

| Concept | Question Answered | Example |
| --- | --- | --- |
| Context | Which trace/span does this data belong to and how is it propagated? | Trace ID, span ID, baggage |
| Resource | Which entity emitted the telemetry? | `service.name=order-service`, version, instance |
| Instrumentation scope | Which library or instrumentation created the telemetry? | `com.example.orders`, library version |

Do not put all metadata into span attributes. Resource and scope describe the source at a stable scope; Context carries the context of the active operation; span attributes describe details of an individual span.

## 6. Cross-Service Context Propagation

Context propagation transmits observability context across thread, process, and service boundaries. When a service receives an HTTP request, instrumentation reads the trace context from headers, creates a server span linked to the current trace, and propagates that context in subsequent HTTP or messaging calls.

OpenTelemetry commonly uses W3C Trace Context for trace propagation. The `traceparent` header carries the trace identifier, parent span, and trace flags. W3C Baggage allows passing additional key-value pairs across services. Baggage must be used carefully because it can propagate across many systems and expose data that should not be shared.

In Java applications, the current context is typically stored and retrieved via the SDK's context storage mechanism. For synchronous processing, a scope is opened when an operation starts and closed when it ends. For asynchronous tasks, thread pools, callbacks, or message listeners, the context must be propagated to the new task. If context is lost at an asynchronous boundary, the trace can split into disconnected segments.

Checkpoints when implementing propagation:

- HTTP clients and servers must use compatible instrumentation and agree on the propagation format.
- Message producers and consumers need to pass context through message metadata.
- When submitting to executors or creating asynchronous tasks, ensure context is properly captured and restored.
- Do not place secrets, access tokens, or personal data in baggage.
- When receiving context from untrusted sources, evaluate trust boundaries and acceptance policies before using it for sampling or authorization decisions.

## 7. Semantic Conventions: Consistent Attribute Naming

Semantic conventions standardize how spans, metrics, and attributes are named for technologies or business domains. As a result, dashboards and queries can share common conventions across services.

For instance, HTTP instrumentation should use the corresponding semantic convention attributes for method, route, status, and target. Database instrumentation should describe the database system, operation, and query details using the appropriate conventions. Service attributes like `service.name` and `service.version` should also be used consistently.

When defining custom business attributes, you should:

1. Choose names with a clear namespace, e.g., `order.payment.method`.
2. Keep data types consistent across emissions.
3. Only record values needed for diagnostics or analysis.
4. Avoid using high-cardinality identifiers as metric labels.
5. Never record passwords, access tokens, session cookies, or sensitive payloads.

Semantic conventions may evolve across specification versions. When upgrading instrumentation, review changes in attribute names and schema URLs so queries, dashboards, and alerts do not break.

## 8. OTLP and OpenTelemetry Collector

OTLP (OpenTelemetry Protocol) is the standard protocol for transmitting traces, metrics, and logs. OTLP supports transports such as gRPC and HTTP with Protobuf. The corresponding protocol and endpoint must be configured between the application's exporter and the Collector's receiver.

The Collector is an independent process capable of receiving telemetry, processing it, and exporting it to backends. The Collector is commonly deployed in two models:

- **Agent:** runs close to the application, such as a sidecar or node daemon, to receive telemetry locally.
- **Gateway:** runs as a centralized tier, receiving data from multiple agents or applications and routing it to backends.

A Collector pipeline consists of the following component groups:

| Component | Responsibility |
| --- | --- |
| Receiver | Ingests data from OTLP or other sources |
| Processor | Transforms, filters, samples, limits memory, or batches data |
| Exporter | Sends data to a backend or downstream system |
| Connector | Connects two pipelines, optionally transforming or generating data for another pipeline |
| Extension | Adds operational capabilities such as health checks or authentication |

The illustrative configuration example below receives all three signals over OTLP, limits memory, batches data, and forwards it over OTLP to a backend:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

This is a minimal configuration to illustrate pipeline structure. `insecure: true` is only suitable for controlled test environments; production environments require proper TLS, authentication, and network policies. Component names and configurations must match the deployed Collector distribution because not all distributions bundle the same set of receivers, processors, and exporters.

The Collector decouples routing and processing configuration from the application. However, the Collector is itself an operational component that must be monitored: track queues, retries, exporter errors, memory, CPU, and ingestion capacity during backend disruptions.

## 9. Implementation Projects in the OpenTelemetry Ecosystem

OpenTelemetry is an ecosystem comprising specifications, language libraries, instrumentation, and collection components. The following projects are directly relevant to a Java/Spring Boot system:

| Project | Scope |
| --- | --- |
| OpenTelemetry Specification | Defines APIs, SDKs, data models, propagation, semantic conventions, and OTLP |
| OpenTelemetry Java | Provides the API, SDK, and related modules for Java applications |
| OpenTelemetry Java Instrumentation | Provides the Java agent, library/framework instrumentation, and integrations for Java applications |
| OpenTelemetry Collector | Provides the process for receiving, processing, and exporting telemetry |
| OpenTelemetry Collector Contrib | Collection of additional community-contributed receivers, processors, exporters, and extensions |
| OpenTelemetry Operator | Assists with deploying and configuring OpenTelemetry in Kubernetes |
| Semantic Conventions | Maintains naming conventions and attribute structures for technologies, protocols, and business domains |

Projects may release independently with their own versioning cycles. When selecting versions of the Java agent, SDK, starter, and Collector, check the compatibility matrix as well as the support status of each integration. Do not upgrade just one component while ignoring protocol, configuration, or semantic convention changes in the remaining components.

### 9.1 Java SDK and Java Instrumentation

OpenTelemetry Java provides the API and SDK for Java applications or libraries to generate telemetry. OpenTelemetry Java Instrumentation adds instrumentation for popular libraries and frameworks. The Java agent can attach to a JVM process to automatically instrument supported components such as HTTP servers, HTTP clients, JDBC, and messaging.

Automatic instrumentation reduces code changes and creates spans at technical boundaries. However, the agent cannot infer all business semantics. Operations such as pricing calculation, discount policy application, or order confirmation may require custom spans and metrics added by the development team.

The Spring Boot starter can integrate configuration and instrumentation in a way aligned with the Spring lifecycle. Choose one consistent configuration approach, consult documentation for the exact version, and verify whether the agent and starter create duplicate instrumentation.

### 9.2 Collector and Distributions

The Collector can be packaged into distributions with different sets of components. The core Collector and the Contrib distribution do not necessarily share the same list of exporters or processors. An organization can also build a custom distribution containing only approved components.

When deploying, select components based on actual needs, validate the configuration against the exact binary, and pin versions. A reference configuration for one distribution is not automatically guaranteed to run on another.

## 10. Integrating into a Java/Spring Boot Application

There are three common ways to bring OpenTelemetry into an application:

1. **Java agent:** attach the agent to the JVM to automatically instrument supported libraries. Ideal when wanting fast telemetry across many technical boundaries with minimal code changes.
2. **Spring Boot starter or auto-configuration:** let Spring manage configuration and instrumentation integration according to the starter version.
3. **Manual instrumentation via the API:** create spans or metrics for custom business logic that automatic instrumentation cannot understand.

These approaches can be combined, but scope must be controlled to avoid duplicate spans or metrics. For example, if the agent already creates spans for the HTTP server and JDBC, application code typically only needs to add spans for critical business steps in between.

### 10.1 Creating Business Spans

The following example illustrates a span for an inventory reservation operation. In a real application, the `Tracer` should be obtained from the configured `OpenTelemetry` instance and injected via the application's dependency management mechanism.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class InventoryTelemetry {
    private final Tracer tracer;

    public InventoryTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry
            .getTracer("com.example.inventory", "1.0.0");
    }

    public void reserve(String sku, Runnable operation) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.sku", sku);
            operation.run();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

When a current span already exists, the new span automatically becomes its child span. Thus, when `reserve` is invoked during an instrumented request, the trace preserves the relationship between the request, the inventory reservation business step, and underlying technical operations.

The `Scope` ensures the span's context is set as the current context within the processing block and restored when the block exits. Calling `end()` in `finally` guarantees the span is ended even when business logic throws an exception. Do not keep a scope open across an asynchronous boundary without explicit context capture and restore mechanisms.

### 10.2 Creating Business Metrics

A Counter can be used to count processed orders. Conceptual example:

```java
Meter meter = openTelemetry.getMeter("com.example.orders");

Counter processedOrders = meter
    .counterBuilder("orders.processed")
    .setDescription("Number of orders processed")
    .setUnit("{order}")
    .build();

processedOrders.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order.channel"),
        channel
    )
);
```

The `order.channel` attribute is suitable if the number of distinct values is bounded and controlled. Avoid adding `order.id` to metrics because each order can create a separate time series. To locate a specific order, traces or contextual logs are usually more appropriate.

### 10.3 Configuration via Environment Variables

When using the Java agent or an SDK supporting standard configuration, values can be declared as follows:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

These variables illustrate a configuration that sends all three signals via OTLP and samples traces at a 10% rate with a parent-based sampler. Verify which variables are supported by the exact SDK or agent version in use. The endpoint, protocol, and port must match the Collector's receiver. For production, configure transport security and evaluate sampling rates based on load, cost, and incident investigation requirements.

## 11. Choosing an Instrumentation Approach

| Criterion | Java Agent | Spring Boot Starter | Manual API |
| --- | --- | --- | --- |
| Primary scope | Supported libraries and frameworks | Spring ecosystem integration | Team-defined business logic |
| Source code changes | Usually minimal | May require dependencies and configuration | Requires adding instrumentation code |
| Advantages | Rapid coverage of technical boundaries | Tied to application configuration and lifecycle | Accurately expresses business semantics |
| Points to check | JVM/library compatibility, overhead, duplicate instrumentation | Starter version, SDK config, conflicts with agent | Span lifecycle, context, cardinality, and cost |

A practical implementation typically starts with the agent or starter to get traces for HTTP, databases, and messaging. The team then adds manual instrumentation for critical business steps. Metrics should focus on counts, rates, latencies, and statuses with operational significance. Logs should be structured and carry context to correlate with traces.

## 12. Verification and Operations

After integration, verify the data flow from the application to the backend:

1. Confirm the Resource has the correct `service.name`, version, and environment.
2. Send a test request and verify the server span is created.
3. Verify that client or database spans have the correct parent-child relationships.
4. Call across another service and confirm trace context is propagated over HTTP or messaging.
5. Trigger a controlled error and check the exception, span status, and related logs.
6. Emit a metric measurement and confirm its name, type, attributes, and aggregation.
7. Verify the Collector receives the data, processes batches, and exports successfully.
8. Perform a graceful application shutdown to verify queued data is flushed.

Common issues:

- **No traces:** SDK not initialized, exporter disabled, wrong endpoint, or agent not loaded into the JVM.
- **Fragmented traces:** context not propagated across HTTP, messages, or executors.
- **Duplicate spans:** agent, starter, and manual instrumentation all instrumenting the same operation.
- **Too many metric time series:** attributes with continuously changing values used as dimensions.
- **Telemetry lost on shutdown:** processor did not flush or application shutdown timeout is too short.
- **Collector receives but fails to export:** misconfigured exporter, unreachable backend, or TLS/authentication mismatch.
- **Logs not correlated with traces:** logs emitted outside the active context or logging bridge not preserving trace context.

Monitor the Collector and exporters themselves via health checks, operational logs, queue metrics, and export error counts. When the backend is slow or disrupted, queues can grow and data may be dropped if memory limits or retry timeouts are exceeded. Define acceptable data loss thresholds and alerting strategies upfront.

## 13. Security and Telemetry Cost

Telemetry can contain sensitive information. Span attributes, log bodies, baggage, and Resources can all be stored or transmitted across multiple systems. Therefore:

- Never record tokens, passwords, cookies, secret keys, or sensitive payloads.
- Filter or mask personal data before sending it to the backend.
- Restrict access to the Collector and backend; use TLS and authentication when transmitting over untrusted networks.
- Control metric cardinality and attribute sizes.
- Choose appropriate sampling while retaining enough data for error investigation scenarios.
- Set Collector memory, batch, retry, and queue limits based on actual load.
- Review telemetry retention and access control policies just as you would for other operational data.

Sampling reduces stored trace volume, but does not replace sensitive data controls. Data should not be emitted in the first place without a valid purpose.

## 14. Pre-Production Design Checklist

- [ ] Select a Java agent, SDK, or Spring Boot starter version compatible with the application.
- [ ] Clearly define which component is responsible for instrumenting HTTP, database, messaging, and business logic.
- [ ] Configure consistent Resources for service name, service version, instance, and environment.
- [ ] Choose a propagation format and verify context across all synchronous and asynchronous boundaries.
- [ ] Establish conventions for spans, metrics, and attributes aligned with semantic conventions where available.
- [ ] Choose a sampler and sampling rate suitable for investigation needs, load, and cost.
- [ ] Configure OTLP endpoint, protocol, TLS, and authentication.
- [ ] Configure Collector pipelines, memory limiter, batch processor, and required exporters.
- [ ] Control cardinality, sensitive data, retries, and shutdown flushing.
- [ ] Verify traces, metrics, and logs in the backend using a realistic request flow.

When the boundaries between specification, API, SDK, and implementation projects are well understood, development teams can swap collection mechanisms or backends while keeping instrumentation consistent. For Java/Spring Boot, an effective approach is using automatic instrumentation for common infrastructure, supplementing with manual API instrumentation for business logic, standardizing Resources and semantic conventions, and routing telemetry through the Collector to apply centralized operational policies.
