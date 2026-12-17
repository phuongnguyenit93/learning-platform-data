# Signal Boundaries: Sending Traces to Jaeger and Routing Logs and Metrics to Appropriate Stores

OpenTelemetry can collect three common telemetry signals: **traces**, **metrics**, and **logs**. All three can be transmitted over OTLP, but sharing a transport protocol does not mean every backend can store and query all three signal types. Jaeger v2 is a backend focused on distributed tracing: it ingests spans, stores traces, and provides APIs/UI to search and analyze request paths. Logs and metrics must be routed to storage, query, and alerting systems designed for those respective data types.

In a well-structured observability architecture, applications can instrument with the OpenTelemetry SDK and send telemetry to an OpenTelemetry Collector. The Collector classifies signals and routes each type to the appropriate backend:

- **Traces** go to Jaeger to inspect traces, spans, parent-child relationships, and execution timing.
- **Logs** go to a logging system such as Loki, Elasticsearch, or OpenSearch for searching events and log contents.
- **Metrics** go to Prometheus, Mimir, or a compatible metrics backend for time-series storage, querying, and alerting.

The core boundary to maintain is that Jaeger is not a general-purpose log or metrics store. Do not send logs and metrics into Jaeger expecting them to appear alongside trace data in the Jaeger UI. Use the Collector to ingest telemetry and split it into independent per-signal pipelines.

## Three Signal Types Answer Three Different Questions

| Signal | Core Data | Operational Question | Appropriate Backend |
| --- | --- | --- | --- |
| **Trace** | Trace ID, spans, duration, parent, attributes, events, and links | Which services did a request pass through? Which hop was slow or failed? | Jaeger |
| **Log** | Timestamp, severity, body, attributes, and resource | What event occurred? What was the error message or detail at that moment? | Loki, Elasticsearch, OpenSearch, or logging service |
| **Metric** | Measurements over time, dimensions/labels, and temporality | How are traffic, errors, latency, or resource utilization changing? | Prometheus, Mimir, Thanos, or compatible metrics backend |

### Traces

Traces describe the path of a request or job across multiple components. Each span represents an operation with start time, duration, status, attributes, and relationships to other spans. Jaeger uses trace IDs to group spans and help operators inspect timelines, spot failed spans, identify dependencies, and analyze critical paths.

Traces excel at investigating individual requests. When metrics show P95 latency rising, operators can open a trace to identify the service or operation causing the delay. When a log reports an error, the trace ID helps retrieve the spans tied to that request.

### Logs

Logs record discrete events and descriptive text. A log record can carry timestamp, severity, body, resource attributes, and fields such as HTTP status code, component name, or error code. Logs are valuable when you need exact messages, stack traces, check results, or business events.

Logs can be correlated with traces by including **trace_id** and **span_id** in log records. When opening a span, operators can use those two identifiers to locate matching logs in the log backend. This links two separate systems; Jaeger does not become a log store merely because logs contain trace IDs.

### Metrics

Metrics are numerical measurements aggregated over time, such as requests per second, error rates, latency histograms, CPU, memory, or queue depth. Metrics backends store time series and support querying by label, building dashboards, and evaluating alerts.

Metrics are suited for detecting trends and continuous alerting. A metric like request rate reveals widening impact; traces then uncover root causes inside specific requests. Metrics do not retain full per-request details like traces or logs.

## Why Not Route All Signals into Jaeger

Jaeger v2 is built on the OpenTelemetry Collector and can use Collector components in its pipelines. Nevertheless, Jaeger's product purpose remains trace-focused: the Jaeger Storage Extension persists traces and the Jaeger Query Extension queries traces. The Jaeger UI is likewise tailored to searching and analyzing traces.

OTLP is a transport protocol supporting traces, metrics, and logs. An OTLP receiver in an OpenTelemetry Collector distribution can accept multiple signals, yet receiver ingestion capability does not prove the downstream backend can store and query all of them. Inspect which receivers, processors, exporters, and extensions are actually compiled into the running distribution.

For Jaeger:

- Configure the **traces** pipeline to receive spans via OTLP and write them using the Jaeger storage exporter or forward them to a trace backend.
- Do not treat logs or metrics as spans; never disguise log records or metric data points as spans to push them into Jaeger.
- Route logs and metrics through a suitable OpenTelemetry Collector to dedicated log and metrics backends.
- If you need metrics derived from traces, use the Span Metrics Connector or an equivalent metric-generating component in the Collector, and send those generated metrics to a metrics backend.

Separating signals avoids confusing received telemetry with persisted telemetry. It also lets each backend apply appropriate retention, indexing, access controls, and capacity policies.

## Signal Routing Architecture

A common pattern is having applications send OTLP to a Collector gateway. The Collector runs three independent pipelines:

~~~mermaid
flowchart TD
    A["Application and OpenTelemetry SDK"] -->|"OTLP"| B["OpenTelemetry Collector gateway"]
    B --> T["Traces pipeline"]
    B --> L["Logs pipeline"]
    B --> M["Metrics pipeline"]
    T -->|"OTLP traces"| J["Jaeger v2"]
    J --> JS[("Jaeger trace storage")]
    J --> UI["Jaeger UI / Query API"]
    L -->|"OTLP logs"| LB["Log backend"]
    LB --> LQ["Log search / dashboard"]
    M -->|"Prometheus scrape or OTLP"| MB["Metrics backend"]
    MB --> MD["Metrics dashboard / alerts"]
~~~

The Collector gateway can receive multiple signals through a single receiver, while each pipeline declares only its respective signal. The traces pipeline exports to Jaeger; the logs pipeline exports to a log backend; the metrics pipeline exposes a Prometheus endpoint or exports to a metrics backend.

Two common layouts exist:

1. **Applications send traces directly to Jaeger, and logs/metrics to a separate Collector or backend.** This keeps things simple when only a trace backend is needed or applications already configure per-signal exporters.
2. **Applications send all three signals to a Collector gateway.** The Collector enforces centralized policies, enriches metadata, and routes each signal to its destination backend. This helps when managing endpoints, retries, batching, and security in one shared tier.

In multi-node clusters, Collectors can run as node-local agents plus centralized gateways. Agents collect telemetry near nodes/Pods and forward to gateways; gateways route to Jaeger, log backends, and metrics backends. Avoid stacking unnecessary queue layers, as each layer adds latency and operational surface area.

## Configuring Jaeger v2 to Receive and Store Only Traces

The following example illustrates Jaeger v2 all-in-one with an OTLP receiver, memory storage, and the Jaeger query extension. This is a local configuration for testing the trace path:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_local:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: traces_local
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686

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
  jaeger_storage_exporter:
    trace_storage: traces_local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

This pipeline declares only **traces**. Applications send traces via OTLP gRPC on port 4317 or OTLP HTTP on port 4318. Jaeger writes spans into the traces_local backend; the query extension serves the UI on port 16686 and gRPC queries on port 16685.

Memory storage keeps data only in process memory and loses it when Jaeger stops. For real deployments, replace it with a supported durable trace backend sized for capacity, retention, and query requirements.

To ingest logs and metrics within the same gateway, use an OpenTelemetry Collector distribution bundling components for all three signals. Never assume every Collector Contrib component is packaged inside the Jaeger binary.

## Configuring a Collector Gateway to Split Traces, Logs, and Metrics

The example below uses an **OpenTelemetry Collector Contrib** distribution. The Collector receives OTLP gRPC/HTTP from applications, forwards traces to Jaeger, sends logs to Loki over OTLP HTTP, and exposes metrics via a Prometheus endpoint for Prometheus scraping.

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
    limit_percentage: 75
    spike_limit_percentage: 15
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true

  otlphttp/loki:
    endpoint: http://loki:3100/otlp

  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/loki]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheus]
~~~

This configuration illustrates a gateway in a test network. Hostnames **jaeger** and **loki** must resolve from the Collector. Depending on Collector and backend versions, verify that the exporter components are included in the distribution and check the exact OTLP endpoint expected by each backend.

### Reading the Configuration by Signal

| Configuration Section | Role |
| --- | --- |
| **receivers.otlp** | Ingests OTLP gRPC and HTTP from SDKs or agents. |
| **processors.memory_limiter** | Protects the Collector when memory climbs; refused data must be monitored via Collector logs and telemetry. |
| **processors.batch** | Batches telemetry to reduce send calls and improve transport efficiency. |
| **pipelines.traces** | Carries traces only and exports to Jaeger via OTLP gRPC. |
| **pipelines.logs** | Carries logs only and exports to Loki via OTLP HTTP. |
| **pipelines.metrics** | Carries metrics only and exposes a Prometheus scrape endpoint. |

One receiver can feed multiple pipelines. The Collector routes signals by data type and pipeline; sharing a receiver does not turn logs or metrics into traces.

In the example, **tls.insecure: true** is suitable only for local or test networks without TLS. Across untrusted networks, configure TLS with appropriate CAs/certificates and disable insecure mode.

### Configuring Prometheus Scraping

Prometheus must scrape the endpoint exposed by the Collector's Prometheus exporter. Condensed example config:

~~~yaml
scrape_configs:
  - job_name: otel-gateway
    static_configs:
      - targets: ["otel-gateway:8889"]
~~~

Prometheus must reach host and port 8889 of the Collector gateway. In Kubernetes, expose this endpoint through an appropriate internal Service; avoid exposing metrics endpoints publicly unless required.

The Prometheus exporter serves a metrics endpoint from metric data received by the Collector. It does not store data in place of Prometheus; Prometheus remains responsible for scraping, storing time series, running queries, and evaluating alerts.

### Routing Logs to Loki

Loki supports ingesting logs over OTLP HTTP. In the example, the exporter's base endpoint is **http://loki:3100/otlp**; the OTLP HTTP exporter appends the signal-specific path automatically. Confirm the exact endpoint against your Loki version and gateway setup.

Log records should preserve resource attributes like **service.name**, namespace, environment, and workload for service- and deployment-level search. Store trace ID and span ID as structured metadata to pivot from logs to traces. Avoid turning unbounded values like user IDs, request IDs, or trace IDs into high-cardinality Loki labels; use structured metadata or log bodies per backend capabilities.

If your organization uses Elasticsearch or OpenSearch, swap the Loki exporter for an exporter compatible with that backend and your distribution. Keep the same principle: the logs pipeline routes log records only and never sends them to the Jaeger storage exporter.

## Configuring Applications to Send Each Signal

Applications can target the Collector gateway's single OTLP endpoint, provided each SDK/provider uses the right signal and protocol settings. Example sending traces over OTLP gRPC:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

These variables illustrate an application on the same network as a non-TLS gateway. For OTLP HTTP/protobuf endpoints, use port 4318 and protocol **http/protobuf**. In TLS-enabled environments, configure certificates and HTTPS endpoints per deployment policy.

OpenTelemetry SDKs allow separate exporter settings for traces, metrics, and logs when endpoints or policies differ. The shared variables **OTEL_EXPORTER_OTLP_ENDPOINT** and **OTEL_EXPORTER_OTLP_PROTOCOL** set global defaults; signal-suffixed variables like **OTEL_EXPORTER_OTLP_TRACES_ENDPOINT**, **OTEL_EXPORTER_OTLP_METRICS_ENDPOINT**, and **OTEL_EXPORTER_OTLP_LOGS_ENDPOINT** configure individual signals. Check your language SDK's supported variables.

Not every application emits all three signals. One service may emit traces and logs without custom metrics; another may export runtime metrics without tracing every operation. The Collector routes only the signals actually sent to its receiver.

## Correlating Logs, Metrics, and Traces

The three signals deliver far more value when you can pivot seamlessly across them:

1. Metrics alert that a service's error rate or P95 latency spiked.
2. Dashboards pinpoint the affected service and time window.
3. Operators open traces in Jaeger to locate slow or failed spans.
4. Trace ID and span ID from the span query matching log records in Loki or the log backend.
5. Logs reveal the exact error message, stack trace, or event context confirming the root cause.

To enable correlation:

- Keep **service.name** consistent across trace, log, and metric resources.
- Ensure log records include **trace_id** and **span_id** whenever logged inside an active span context.
- Maintain aligned timestamps and resource attributes to correlate the same request.
- Where backends support it, configure deep links from dashboards or log viewers to the Jaeger UI by trace ID.
- Avoid putting personal data, tokens, or sensitive payloads into traces/logs solely for convenience during correlation.

### Deriving Metrics from Traces

Some systems derive RED metrics (request rate, error rate, duration) from spans. You can use the **Span Metrics Connector** in an OpenTelemetry Collector distribution that includes it. The connector reads traces and produces aggregated metrics; those metrics enter the metrics pipeline and export to Prometheus or a metrics backend.

Logical flow:

~~~mermaid
flowchart LR
    A["Trace pipeline"] --> B["Span Metrics Connector"]
    B --> C["Metrics pipeline"]
    C --> D["Prometheus / Mimir"]
    A --> E["Jaeger"]
~~~

These are metrics derived from spans, not duplicate traces stored inside Jaeger. Choose bounded dimensions such as service, operation, HTTP method, and status class. Never use trace ID, user ID, or request ID as metric labels, as cardinality explodes and overwhelms the metrics backend.

The Span Metrics Connector may require configuring histogram buckets, dimensions, and aggregations compatible with your Collector version. If the connector is absent from the running distribution, the Collector will fail at startup; choose a distribution containing it or use another metric generation approach.

## Limits, Batching, and Backpressure

Splitting signals into separate pipelines does not eliminate shared resource contention. Traces, logs, and metrics sharing one Collector compete for CPU, memory, network, and queues. A sudden log burst can degrade trace ingestion if resources are not monitored and isolated.

Key guidelines:

- Use **memory_limiter** and batch processors in each pipeline as appropriate; monitor refused items and queue depth.
- Separate Collector gateways by signal or workload group when load profiles or operational policies diverge.
- Configure retries, sending queues, and persistent queues when surviving restarts is required; verify exporter support and actual acknowledgment behavior.
- Never treat in-memory queues as durable storage. On OOM or restarts, unsent data can be lost.
- Size request, batch, queue, and memory limits using measured traffic.
- Monitor each backend independently: trace storage latency, log ingestion errors, metrics scrape failures, and Collector exporter queues.

Jaeger storage can become bottlenecked while Loki and Prometheus remain healthy, or vice versa. Never use a gateway's HTTP status as proof that all three backends persisted their data.

## Troubleshooting When One Signal Is Missing

| Symptom | What to Check |
| --- | --- |
| Traces missing in Jaeger while logs arrive | Check traces pipeline, Jaeger OTLP endpoint, sampling, Jaeger storage exporter, and query storage. |
| Logs appear in Collector but not in Loki | Check logs pipeline, OTLP HTTP exporter, /otlp URL, write permissions, TLS, and Loki ingestion. |
| Metrics missing in Prometheus | Check metrics pipeline, Prometheus exporter endpoint, scrape target, network, and scrape errors. |
| Only one signal drops under gateway overload | Check per-pipeline queues and exporters, memory limiter, CPU/memory limits, and retries. |
| Traces and logs fail to correlate | Check context propagation, log correlation emitting trace_id/span_id, and consistent service.name. |
| Trace-derived metrics show excessive cardinality | Inspect Span Metrics Connector dimensions and remove unique IDs from labels. |
| Collector fails on startup due to missing component | Verify the distribution and version include the declared receiver, processor, connector, or exporter. |

Investigate from source to destination:

1. Confirm the application actually emits the missing signal and targets the right endpoint/protocol.
2. Confirm the Collector OTLP receiver ingests the signal; inspect Collector logs and internal telemetry.
3. Identify which pipeline handles the signal and whether any processor filters or refuses data.
4. Inspect the exporter, queue, retries, and destination backend endpoint.
5. Query the backend directly: Jaeger query by trace ID, Loki query by service/trace ID, or Prometheus query by metric name and labels.
6. Compare event timestamps against ingestion times to distinguish lost data from delayed data.

If only traces are missing, focus on Jaeger and the traces pipeline. If logs and metrics reach their backends properly, do not touch their routing. If all signals drop simultaneously, investigate the receiver, networking, authentication, or overall health of the Collector gateway.

## Best Practices for Designing Signal Routing

- Define where each signal will be stored and queried before configuring receivers.
- Use Jaeger for traces, and select log and metrics backends based on query needs, retention, scale, and operational requirements.
- Use the OpenTelemetry Collector as the ingestion and routing layer for centralized multi-signal management.
- Create separate pipelines for traces, logs, and metrics; share receivers where appropriate while keeping exporters and backends signal-specific.
- Standardize resource attributes, especially **service.name**, environment, and workload.
- Link logs to traces via trace ID/span ID; use metrics to spot trends and traces to diagnose individual requests.
- Monitor queues, retries, drops, memory, and exporter errors per pipeline.
- Secure every backend with appropriate TLS, authentication, and authorization; traces and logs can contain sensitive data.
- Verify component availability in your Collector distribution before rolling out configurations.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry – Signals](https://opentelemetry.io/docs/concepts/signals/)
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector – Exporters](https://opentelemetry.io/docs/collector/components/exporter/)
- [Grafana Loki – OpenTelemetry](https://grafana.com/docs/loki/latest/send-data/otel/)
- [Prometheus – OpenTelemetry](https://prometheus.io/docs/guides/opentelemetry/)
