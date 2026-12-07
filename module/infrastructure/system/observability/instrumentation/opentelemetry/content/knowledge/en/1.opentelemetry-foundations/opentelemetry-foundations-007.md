# OpenTelemetry Does Not Automatically Replace Storage Systems or Analysis UIs

OpenTelemetry helps applications generate, standardize, and transmit telemetry data to downstream processing. It is not a complete telemetry database, nor is it an interface for operators to query traces, view dashboards, or configure alerts. When integrating OpenTelemetry into a Java/Spring Boot application, you must design the entire data path: the application emits telemetry, the OpenTelemetry Collector receives and processes it, backends store and query the data, and analysis UIs present the results to operators.

Clearly distinguishing these roles prevents mismatched expectations during deployment. Installing the OpenTelemetry Agent or SDK and seeing the application send data successfully only verifies the start of the pipeline works; for long-term incident diagnosis, the system still needs backends, data retention policies, and appropriate analysis tools.

## Where Does OpenTelemetry Have Responsibility?

OpenTelemetry is an open-source, vendor-neutral set of standards and tools for generating and transporting telemetry. Its core scope includes:

- **API and SDK:** provide ways to create spans, metrics, and logs; manage context; configure samplers, resources, and exporters.
- **Instrumentation:** libraries or agents that automatically record activity of frameworks, HTTP servers, databases, and supported libraries. For custom business logic, developers can add manual instrumentation.
- **Semantic conventions:** attribute naming and meaning conventions so data from different applications can be understood uniformly, such as service name, HTTP method, route, and database information.
- **OTLP (OpenTelemetry Protocol):** the standard protocol for transmitting telemetry between applications, the Collector, and OTLP-capable systems.
- **OpenTelemetry Collector:** a standalone component that can receive, process, and forward telemetry to one or more destinations.

These components help applications emit data consistently and reduce dependency on a specific observability vendor. They do not inherently provide full long-term storage, querying, dashboards, alerting, or data governance capabilities.

## Distinguishing Three Layers in an Observability System

| Layer | Responsibility | Example Tasks |
|---|---|---|
| Instrumentation and OpenTelemetry SDK/Agent | Generate telemetry, attach context and resource, sample, encode, and send data | Create spans for HTTP requests; record processing duration; attach trace ID to logs |
| Collector and transport layer | Receive, regulate, transform, filter, sample, and route telemetry | Ingest OTLP; batch data; limit memory; send traces to a trace backend |
| Storage backend and analysis UI | Retain, index, query, visualize, and alert | Find slow traces; view latency charts; filter logs; create error-rate alerts |

A single backend may integrate both storage and UI, or a system may combine multiple specialized products. For example, traces can be stored in Jaeger or Tempo, metrics in Prometheus or Mimir, logs in Loki or Elasticsearch; Grafana can provide dashboards and cross-source linking. These are implementation choices, not mandatory OpenTelemetry components.

The Collector sits at the ingestion and transport layer. It can batch, filter, transform, sample, or temporarily queue data per configuration, but the Collector itself does not replace a datastore capable of long-term retention and serving queries. A persistent queue configured on an exporter only supports delivery reliability during outages; it is not equivalent to a telemetry backend with indexing, querying, and retention policies.

## The Telemetry Path

A typical pipeline looks like this:

~~~mermaid
flowchart LR
    A["Java / Spring Boot Application"] --> B["OpenTelemetry Agent or SDK"]
    B -->|"OTLP: traces, metrics, logs"| C["OpenTelemetry Collector"]
    C --> D["Trace backend"]
    C --> E["Metrics backend"]
    C --> F["Logs backend"]
    D --> G["Query UI / dashboard"]
    E --> G
    F --> G
~~~

**At the application**, the Agent or SDK captures activity and generates telemetry. Resource describes the data source, such as service.name, service.version, service.namespace, and deployment environment. Context propagation ensures spans across multiple services belong to the same trace.

**At the Collector**, receivers ingest data from one or more protocols; processors process the data; exporters forward the data to destinations. The Collector can receive OTLP over gRPC or HTTP. A pipeline is configured separately for each signal, so traces, metrics, and logs can go to different backends.

**At the backend**, data is stored, indexed, or aggregated according to the product's capabilities. Operators use the corresponding UI to search and analyze. For example, a trace backend can display span trees; a metrics backend allows querying time series; a logs backend supports log filtering and searching.

The Collector is a helpful stage for centrally managing transport, though not always mandatory. Applications can export telemetry directly to a backend supporting OTLP. In multi-service environments, the Collector often reduces duplicated configuration in applications and creates a shared control point for security, routing, sampling, or data processing.

## Example Java/Spring Boot Application Configuration

With the Java Agent, many supported libraries and frameworks can be automatically instrumented without editing source code at every call site. Example launch command:

~~~bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

The following environment variables illustrate configuring service identity and sending telemetry to the Collector via OTLP/gRPC:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
~~~

If the SDK configuration and logging bridge support exporting logs via OTLP, you can additionally enable:

~~~bash
OTEL_LOGS_EXPORTER=otlp
~~~

Simply setting the logs export variable does not mean every application log line is automatically collected. You must integrate an appropriate logging appender or bridge, and verify that logs receive trace_id and span_id when context exists. Automatic instrumentation also depends on library versions and Agent configuration; domain-specific business operations often require manual spans to carry sufficient semantics.

When using the SDK directly or a Spring Boot starter, the same principles apply: define the resource, configure exporters, set up context propagation, and choose instrumentation points. Do not put high-variability identifiers such as user ID or order ID into the shared service resource; those values belong in the appropriate span or log context or attributes.

## Example Collector Configuration

The following condensed configuration illustrates an OTLP receiver and three pipelines. Hostnames in the exporter section are example addresses of OTLP-capable backends; replace them with actual endpoints in your deployment environment.

~~~yaml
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
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend:4317
    tls:
      insecure: true
  otlp/logs:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
~~~

In this configuration:

- The OTLP receiver opens gRPC port 4317 and HTTP port 4318 to accept data.
- The memory_limiter processor reduces the risk of the Collector consuming excessive memory; batch groups data before sending to lower transmission overhead.
- Each pipeline explicitly declares its input signal, processors, and corresponding exporter.
- Exporters forward data to backends. If a backend does not accept OTLP, select an exporter or conversion component suited to the protocol the backend supports.

The value insecure: true is only appropriate for controlled test-network examples. In real deployments, configure TLS, authentication, and authorization according to infrastructure requirements. Also configure retries, sending queues, size limits, monitoring for the Collector itself, and persistent queue storage if operational requirements demand it. These options improve delivery reliability, but do not replace a telemetry storage backend.

## Connecting Traces, Metrics, and Logs to Investigate Incidents

The three signals complement each other:

- **Traces** describe the path of a request across components. A trace consists of multiple spans; each span represents an operation with start time, end time, attributes, and parent-child relationships.
- **Metrics** represent values aggregated over time, such as request counts, error rates, latency, or resource utilization.
- **Logs** record events and detailed information at the time they occur. Logs can include trace_id and span_id to correlate with the corresponding trace.

Context propagation commonly uses W3C Trace Context, where traceparent passes the trace identifier, current span, and relevant flags across service boundaries. When a service receives a request, instrumentation continues the existing trace rather than creating a disconnected trace. Baggage can pass certain attributes across services, though only necessary and non-sensitive data should be put in it.

Semantic conventions help backends and dashboards interpret attributes consistently. Resource attributes describe the service or environment emitting data; span attributes describe a specific operation. Avoid putting personal data, tokens, sensitive request contents, or high-cardinality identifiers into telemetry unless there is an explicit need and control measures.

Sampling also affects what data backends receive. Head sampling decides early at the SDK and saves transmission resources; tail sampling can decide after the Collector observes a trace's spans, such as retaining traces with errors or high latency. Tail sampling requires routing design so spans of the same trace reach the same processor instance and requires sufficient memory resources. Whichever approach is chosen, sampling must align with diagnostic goals and must not be treated as a storage feature.

## Choosing Backends and UIs Based on Needs

You do not have to use a single product for all three signals. Start from the operational questions to be answered:

| Need | Required Backend Capability | How the UI Is Used |
|---|---|---|
| Find slow requests or cross-service errors | Store spans, parent-child relationships, attributes, and trace search | Open trace, inspect timeline, identify slow span |
| Track load and latency trends | Store time series, support metric querying and aggregation | View dashboards, compare by service/route, configure alerts |
| Investigate detailed events | Store logs, index or support filtering by labels and time | Search logs by service, severity, trace ID, or span ID |
| Cross-check multiple signals | Ability to link data across time, resource, and trace context | Pivot from metrics or logs to related traces |

When selecting systems, evaluate ingestion formats, query languages, signal correlation capabilities, retention, search performance, storage cost, access permissions, and backup capabilities. Dashboards must also be configured separately: OpenTelemetry does not automatically create business dashboards or alerts just because an application exports metrics.

## Example Investigation of a Request in an Order System

Suppose an order creation request passes through order-service, inventory-service, and payment-service. Instrumentation creates spans for the incoming HTTP request, database queries, and inter-service HTTP calls. Services forward trace context so spans are linked into a single trace. Metrics record total request counts, latency, and error rates; logs record event information accompanied by trace ID when context is present.

The Collector receives all three signals, applies processors, and routes them to trace, metrics, and logs backends. When a dashboard shows order-service latency rising, operators filter metrics by service and route, open a representative trace to see which span takes most of the time, and then look up logs by trace ID to read related error information. Each tool handles one part of the job: OpenTelemetry generates and transports data, the Collector transports and processes, backends store and query, and the UI assists human analysis.

If a trace reached the Collector yet does not appear in the UI, check sequentially: exporter endpoint, pipeline health, export errors, backend ingestion, query time range, and UI filters. Do not conclude instrumentation is broken solely because a dashboard is not yet displaying data.

## Key Things to Verify During Deployment

- Confirm every application has a stable service.name and resource attributes accurately reflecting version, namespace, and environment.
- Check that spans are connected across services and logs carry trace_id/span_id when context exists.
- Verify the Collector receives each signal and exporters successfully deliver to the right backends.
- Check that backends have stored the data, it is queryable, and the UI uses the right datasource, time range, and filters.
- Set sampling, retention, and cardinality limits according to diagnostic needs, budget, and actual load.
- Protect OTLP endpoints with appropriate networking, TLS, and authentication; filter or mask sensitive data before storage.
- Monitor the Collector and backends themselves to detect growing queues, export errors, capacity shortages, or ingestion latency.

A complete OpenTelemetry deployment must therefore be evaluated end-to-end from instrumentation to the analysis UI. OpenTelemetry standardizes how telemetry is generated and transported; the Collector manages ingestion and forwarding flows; backends handle storage and querying; analysis UIs support diagnosis and operations. Understanding these boundaries helps design an observability system that can switch backends with minimal application changes while ensuring data is genuinely useful when investigating incidents.
