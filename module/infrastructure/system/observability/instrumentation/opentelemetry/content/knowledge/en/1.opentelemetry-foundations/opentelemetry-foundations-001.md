# What OpenTelemetry (OTel) Is and What Instrumentation Problems It Solves

When a Java/Spring Boot application runs in a single process, finding the root cause of a slow request can start by reading logs and checking a few host metrics. When the application is split into multiple services, a single request may pass through an API Gateway, an order service, an inventory service, and a database. Each component might write logs in a different format, name metrics differently, and use its own tracking approach. Operators have to stitch pieces of data together manually, while the request trail often breaks when crossing service boundaries.

**OpenTelemetry (OTel)** solves the foundational part of that problem: it provides a vendor-neutral way for applications to generate, process, and export telemetry data using a unified model. As a result, traces, metrics, and logs can be collected with compatible context, correlated with one another, and forwarded to an appropriate observability system.

## Problems of Unstandardized Instrumentation

Instrumentation is the practice of adding the ability to record what is happening inside an application and while the application processes work. If each team chooses its own libraries, formats, and naming conventions, systems commonly run into the following problems:

- **Fragmented data:** logs from service A lack an identifier matching a trace in service B; response time metrics are calculated in inconsistent ways.
- **Lost cross-service context:** an HTTP request calls downstream to another service, but request identification metadata is not propagated, preventing spans from being assembled into a single trace.
- **Difficult comparison and automation:** teams name attributes differently for the same concept, such as HTTP method or service name, making dashboards and alerts hard to reuse.
- **Vendor lock-in:** application code directly calls the proprietary API of a monitoring platform. When switching backends, the development team must modify or replace many instrumentation blocks.
- **Increased operational cost:** every service has to independently configure connections, authentication, retries, and data export; changing collection policies becomes difficult to control.

In distributed systems, no single data type answers every question. Metrics tell you how often an issue is occurring; traces tell you where a specific request went and which step took time; logs record events and details at the moment of processing. There needs to be a way to produce and link all three data types.

## What Is OpenTelemetry?

OpenTelemetry is an open-source project under the Cloud Native Computing Foundation (CNCF) that defines APIs, SDKs, semantic conventions, and tools to generate, collect, process, and export telemetry. OTel is designed independently of the backend that stores or displays the data. Applications can keep the same instrumentation while changing the receiving telemetry system, provided that system supports the corresponding export format or protocol.

OTel is commonly used through the following components:

| Component | Role |
| --- | --- |
| **API** | Provides interfaces for application code or libraries to create spans, record metrics, and emit logs. The API describes how to use them without deciding how data is sent. |
| **SDK** | Implements the API and manages telemetry generation, processing, sampling, resource configuration, and exporting. |
| **Instrumentation** | Generates telemetry from libraries/frameworks or from business code. It can be automatic or manual. |
| **Semantic Conventions** | Standardizes attribute names and their meanings, such as attributes describing a service, an HTTP request, or a database query. |
| **OpenTelemetry Collector** | Receives telemetry, processes it through pipelines, and forwards it to one or more destinations. The Collector can run independently from the application. |
| **Observability Backend** | Stores, queries, visualizes, and alerts on the received data. This can be one or more specialized systems. |

OTel is not a dashboard product or a telemetry database. It standardizes how data is produced and transported so downstream systems can ingest it. The Collector is architecturally optional, but is often useful when centralized management of receiving, filtering, sampling, and exporting data is needed.

## The Three Core Telemetry Signals

### Traces: Tracking the Path of a Request

A trace describes the journey of a request or a unit of work across one or more components. A trace consists of **spans** in a parent-child relationship. Each span represents an operation with a start time, duration, name, attributes, and status.

For example, an order creation request might produce a trace like this:

```text
Trace: POST /orders
|
|-- Span: api-gateway.handle-request
    |
    |-- Span: order-service.create-order
        |
        |-- Span: inventory-service.reserve-items
        |
        |-- Span: postgres.insert-order
```

Spans within the same trace share a `trace_id`; each span has its own `span_id`, and child spans store a relationship to their parent span. When viewing a trace, operators can determine which service processed slowly, which call failed, or how much time was spent waiting on a dependent system.

### Metrics: Measuring Trends and Overall State

A metric is measurement data aggregated over time. It is well-suited for answering questions such as: how many requests per second are arriving, when did the error rate start rising, how is p95 latency changing, or what level of memory is being used.

Common instrument types in the OTel Metrics API include:

- **Counter:** records a monotonically increasing value, such as total requests processed.
- **UpDownCounter:** records a value that can increase or decrease, such as the number of active tasks.
- **Histogram:** records the distribution of measurements, such as request processing time; from this, the backend can compute appropriate percentiles.
- **Observable instruments:** collect values when the SDK observes a callback, commonly used for quantities such as memory usage or current thread count.

Metrics are usually tagged with attributes that have a bounded number of values. You should not put `user_id`, random order IDs, or URLs containing unique identifiers into metric labels because the number of time series can grow enormously.

### Logs: Recording Events and Details

A log records an event occurring in an application, typically containing a timestamp, severity level, body/message, and structured attributes. For example: a transaction being rejected, a retry to a dependent service failing, or an order state change.

OTel defines a data model for logs and how to link logs with trace context. When a log carries the matching `trace_id` and `span_id`, operators can pivot from a span to the logs emitted during that exact execution. Automatic log collection capability depends on the logging library, instrumentation, and SDK/agent version in use; do not assume all existing logs are automatically converted into OTel logs.

### Why Are All Three Signals Needed?

Suppose a metric shows that the p95 latency of `order-service` is increasing. Traces help find the slow requests and pinpoint the bottleneck span, while related logs provide details about errors or business state during that execution. The three signals complement one another:

| Signal | Suitable Questions |
| --- | --- |
| Metrics | How often is the issue happening, when did it start, and how widespread is its impact? |
| Traces | Which components did a specific request pass through and where was it slow? |
| Logs | What events or detailed information appeared during processing? |

## How OTel Preserves Cross-Service Context

To stitch together spans created across multiple processes, applications must pass trace context across communication boundaries. This mechanism is called **context propagation**.

With HTTP, W3C Trace Context is a common format. The `traceparent` header carries identification for the current trace and span; `tracestate` can carry additional information intended for participating systems. OTel instrumentation typically extracts context automatically from incoming requests and injects context into outgoing requests, if the corresponding library and configuration are supported.

```text
Client
  |  HTTP request + traceparent
  v
Order Service
  |  HTTP request + same trace context
  v
Inventory Service
```

If the receiving service does not extract context, or the calling service does not inject context, the trace can split into multiple independent parts. Therefore, when verifying distributed traces, you need to verify instrumentation on both the sending and receiving sides and ensure the context propagation protocol is consistently configured. Baggage can pass additional key-value pairs across services, but should only be used for necessary information and must avoid carrying sensitive data.

## Instrumentation in Java/Spring Boot Applications

For Java/Spring Boot, there are two commonly used approaches that can be combined:

- **Automatic instrumentation:** attach the OpenTelemetry Java agent when starting the JVM. The agent can instrument many supported libraries and frameworks without modifying individual call sites in business code. The scope of automatic coverage depends on the agent version and the libraries in use.
- **Manual instrumentation:** use the OTel API in application code to create spans or metrics for business operations that automatic instrumentation does not understand, such as calculating an order price or applying discount rules.

Example of launching a Spring Boot application with the Java agent and exporting OTLP to the Collector over gRPC:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.resource.attributes=service.namespace=commerce,deployment.environment.name=production \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.traces.exporter=otlp \
  -Dotel.metrics.exporter=otlp \
  -Dotel.logs.exporter=otlp \
  -jar app.jar
```

This is an illustrative configuration: you need to check the Java agent version, supported instrumentations, and actual Collector configuration in your environment. `service.name` identifies the service in the backend; `service.namespace` groups related services; `deployment.environment.name` describes the deployment environment. Do not use a generic service name like `java-app` for all applications, as that destroys the ability to distinguish them.

When you need to describe a specific business operation, you can create a span manually using the API. The example below assumes the application already has a configured `OpenTelemetry` instance:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public long calculateOrderTotal(int itemCount) {
    Tracer tracer = GlobalOpenTelemetry.getTracer("com.example.orders");
    Span span = tracer.spanBuilder("order.calculate-total")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("cart.item_count", (long) itemCount);
        return calculateTotal(itemCount);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

The span is ended in `finally` so it is not leaked when an error occurs. `makeCurrent()` places the current span into context within the processing scope, allowing subsequent instrumented operations to create child spans with the proper relationship. Only add attributes useful for diagnostics; do not record tokens, passwords, payment information, or personal data in spans.

## Semantic Conventions: Unifying the Meaning of Data

Semantic Conventions are a set of rules for naming and describing attributes for common concepts. They help backends and analysis tools understand the same meaning even when telemetry comes from many different services or libraries.

Examples of common attributes:

| Attribute | Meaning |
| --- | --- |
| `service.name` | Name of the service generating telemetry; usually placed on the Resource. |
| `service.version` | Service version. |
| `deployment.environment.name` | Deployment environment, such as `staging` or `production`. |
| `http.request.method` | HTTP method of the request. |
| `http.response.status_code` | HTTP status code of the response. |
| `db.system.name` | Database management system in use. |

**Resource** describes the entity producing telemetry, such as the service, version, and environment. Span attributes describe a specific operation, such as the HTTP method or query operation name. Separating these two groups avoids repeating service identity information on every span and keeps data querying consistent.

When choosing attributes, prefer Semantic Conventions matching the library version in use. Do not invent custom replacement names when a standard convention already exists. Some attribute names may change between versions of Semantic Conventions; you need to standardize the version and data mapping across the system.

## OpenTelemetry Collector and the Telemetry Path

The Collector is a standalone process that receives telemetry from applications or agents, processes the data, and exports it to backends. A Collector pipeline typically has three groups of components:

1. **Receiver:** receives data over a configured protocol or format, such as OTLP over gRPC or HTTP.
2. **Processor:** processes data before exporting, such as batching, filtering attributes, or sampling traces.
3. **Exporter:** sends data to a backend or another receiving system.

General flow:

```mermaid
flowchart LR
    A[Java / Spring Boot] -->|OTLP| B[OpenTelemetry Collector]
    B --> C[Receiver]
    C --> D[Processor]
    D --> E[Exporter]
    E --> F[Trace Backend]
    E --> G[Metrics Backend]
    E --> H[Logs Backend]
```

Minimal illustrative Collector configuration receiving OTLP over both protocols and exporting all three signals to an OTLP endpoint:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

This is an example for a test environment with an internal endpoint; `insecure: true` does not encrypt connections and is not suitable to copy verbatim into a production environment. In actual deployments, use TLS and appropriate authentication mechanisms, restrict access to data ingestion ports, and check which exporters and pipeline components are included in the running Collector distribution. Not every Collector distribution bundles every receiver, processor, or exporter.

The Collector can run alongside the application (agent/sidecar) or centrally as a gateway. The sidecar/agent model helps telemetry leave the application process via a nearby destination; the gateway model helps centrally manage filtering, sampling, and routing. Large systems can combine both tiers.

## Sampling and Collection Costs

A high-traffic application can generate a very large volume of spans. Sending all telemetry can increase storage, bandwidth, and processing costs. **Sampling** selects a subset of traces to retain according to a policy.

- **Head sampling** decides early when the trace begins, usually based on a percentage or already-known attributes. This approach reduces data volume right at the SDK, but cannot rely on an error appearing at the end of the trace to decide whether to keep the entire trace.
- **Tail sampling** decides after the Collector has received enough data for the trace, enabling it to prioritize error traces or slow traces. This approach requires buffering data temporarily, sufficient resources, and routing spans of the same trace to the right processing instance.

The sampling policy must be weighed alongside diagnostic goals. If you only take a small random percentage, some rare errors may not be retained. If you need to prioritize errors, you can consider tail sampling or dedicated policies for critical flows. You also need to monitor the rate of dropped data and overload conditions on the Collector.

Beyond sampling, control the number of attributes, avoid sensitive data, set appropriate limits on queues and batches, and monitor the resources of the agent/SDK and Collector. Instrumentation adds extra work for the application; configuration must balance granularity with operational cost.

## What OpenTelemetry Solves and What Still Needs Other Systems

OTel helps standardize generating and transporting telemetry, link context across services, apply shared attribute conventions, and reduce dependency on proprietary backend APIs. It creates the foundation for development teams to investigate incidents from metrics to traces and then to logs.

For complete observability, the system still needs storage and query backends, dashboards, alerts, operational procedures, and data protection rules. OTel also does not automatically guarantee that every business flow has been instrumented or that every error has sufficient telemetry. Observability quality depends on how measurement points are chosen, how context is propagated, sampling policies, and maintaining consistent conventions.

When starting to integrate OTel into a Java/Spring Boot application, identify the service and environment to represent, choose automatic instrumentation for supported frameworks, add manual spans for key business operations, verify context is propagated across inter-service calls, and then configure OTLP and the Collector to deliver data to the backend. Afterward, verify with a real request: does the trace have complete spans, do the metrics make sense, and can logs be linked to the trace?
