# Connecting a Trace Pipeline to a Metric Pipeline with a Connector

## Objectives

Jaeger v2 primarily stores and queries traces, yet span data can also yield operational metrics such as request counts, error rates, and processing durations. The OpenTelemetry Collector uses a **connector** to link two pipelines: a connector receives data at the end of a source pipeline acting as an exporter, and then emits output at the start of a target pipeline acting as a receiver.

In distributed tracing, a common pattern is connecting a traces pipeline to a metrics pipeline using the Span Metrics connector. The connector aggregates spans into RED metrics (Request, Error, Duration). The very same spans can continue onward to the Jaeger storage exporter for persistence while also feeding the connector to generate metrics. This lets operators track request rate, error rate, and latency trends, and then drill into concrete traces in Jaeger for investigation.

After this lesson, you will be able to:

- Explain how a connector serves as an exporter in a source pipeline and a receiver in a target pipeline.
- Distinguish connectors from standard processors and exporters.
- Configure the Span Metrics connector linking a traces pipeline to a metrics pipeline.
- Keep the trace persistence path intact while generating metrics from the same span data.
- Connect the metrics pipeline to Prometheus and configure Jaeger Query to read the metrics backend.
- Control cardinality, verify RED metrics, and troubleshoot an empty Monitor tab.

## How Does a Connector Work?

Each Collector pipeline handles a single telemetry signal: traces, metrics, or logs. A connector is a dual-role component. In the source pipeline, it acts as an exporter receiving data after processors. In the target pipeline, the same connector acts as a receiver emitting the data it generated or forwarded.

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Traces processors]
    B --> C[Jaeger storage exporter]
    B --> D[Span Metrics connector<br/>traces exporter]
    C --> E[(Jaeger trace storage)]
    D --> F[Span Metrics connector<br/>metrics receiver]
    F --> G[Metrics processors]
    G --> H[Prometheus exporter]
    H --> I[Prometheus scrape endpoint]
    I --> J[(Prometheus metrics storage)]
    E --> K[Jaeger Query]
    J --> K
    K --> L[Jaeger UI / Monitor]
```

A connector is not a standalone pipeline. It activates only when declared and referenced in both pipelines. The connector name must match between the source pipeline's exporter list and the target pipeline's receiver list.

For example, the `spanmetrics` connector receives spans from the traces pipeline, computes metrics, and emits metrics into the metrics pipeline. The traces pipeline still needs an exporter to write traces to Jaeger. Listing the connector as the sole exporter generates metrics while dropping original spans from trace storage.

## How Does a Connector Differ from Processors and Exporters?

| Component | Role | Examples in This Lesson |
|---|---|---|
| Processor | Transforms, filters, or samples data inside one pipeline | `attributes`, `filter`, `batch` |
| Exporter | Sends pipeline data to a destination | `jaeger_storage_exporter`, `prometheus` |
| Connector | Receives data from one pipeline and emits data into another pipeline | `spanmetrics` or `span_metrics` |

A processor cannot convert a traces pipeline into a metrics pipeline on its own. It can alter span attributes, yet cannot emit a separate metrics stream for a metrics pipeline. Connectors bridge that boundary by supporting pairs of input/output signal types.

Not every connector bridges traces to metrics. Each connector supports specific signal pairs. The Span Metrics connector supports traces → metrics; the Forward connector forwards telemetry between pipelines across its supported signal pairs. Always check the Supported Pipeline Types table for the exact connector and version.

## What Metrics Does the Span Metrics Connector Produce?

The Span Metrics connector aggregates span information into RED metrics:

- **Request:** count of operations observed within a time interval.
- **Error:** count or rate of operations with error status.
- **Duration:** distribution of operation execution time, typically represented as a histogram.

Metrics are aggregated across dimensions such as service, span name, span kind, and status code. For instance, request counts for `GET /orders/{id}` in `checkout-service` can be grouped by span kind and status to separate successful requests from failed ones.

The Span Metrics connector does not replace trace storage. Metrics provide aggregated signals suited for trend charts and alerting. Traces still need to be stored to inspect individual requests, child spans, attributes, events, and service relationships.

### Dimensions and cardinality

Every added dimension multiplies the number of time series. Common dimensions include:

- `service.name`
- `span.name`
- `span.kind`
- `status.code`
- Custom dimensions such as `http.method`, `http.route`, or deployment environment

Avoid high-cardinality values like request ID, user ID, order ID, session ID, or URLs with dynamic IDs as metric dimensions. For example, `/orders/1001`, `/orders/1002`, and `/orders/1003` should be normalized to `/orders/{orderId}` before becoming a dimension. If every ID generates its own time series, Prometheus memory usage climbs steeply and queries turn expensive.

Pick dimensions that aid operational categorization rather than turning every span attribute into a metric label. Detailed per-request context belongs in trace storage.

## Configuring Traces Pipeline Fan-Out to Storage and Connector

A connector is normally declared under top-level `connectors`. Inside `service.pipelines.traces`, list the connector alongside the Jaeger storage exporter so spans go to both destinations.

Structural example:

```yaml
connectors:
  spanmetrics: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, spanmetrics]

    metrics/spanmetrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
```

Data flow in this example:

1. OTLP receiver ingests spans from applications.
2. Traces processors handle spans.
3. `jaeger_storage_exporter` writes spans to trace storage.
4. `spanmetrics` receives the same spans and aggregates them into metrics.
5. The metrics pipeline receives metrics from the connector.
6. Batch processor groups metrics if configured.
7. Prometheus exporter exposes an HTTP endpoint for Prometheus scraping.

Having two exporters in the traces pipeline is intentional. The Collector fans out data to both the storage exporter and the connector. Monitor errors in each branch independently; a working metrics pipeline does not prove trace storage writes are succeeding, and vice versa.

### Component naming: `spanmetrics` vs `span_metrics`

Jaeger v2.23 Service Performance Monitoring documentation currently illustrates the connector name `spanmetrics`. Upstream OpenTelemetry Collector Contrib changed the component type to `span_metrics` following snake_case conventions and marked the legacy `spanmetrics` name deprecated. Which name your Jaeger binary accepts depends on the component version compiled into the binary.

Therefore, before applying configurations, check documentation and the component registry of your exact Jaeger release. If the binary expects `span_metrics`, replace it consistently across the connector declaration, traces pipeline exporter list, and metrics pipeline receiver list. Never mix both names in the same configuration.

## Connecting the Metrics Pipeline to Prometheus

The Collector's Prometheus exporter opens an endpoint for the Prometheus server to scrape. Example:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
```

Endpoint `:8889` is where Prometheus scrapes metrics produced by the connector. It differs from Jaeger's internal metrics endpoint, such as `:8888`, which monitors the Jaeger process itself. Do not configure Prometheus to scrape the internal telemetry endpoint when your goal is collecting span-derived RED metrics.

A minimal Prometheus scrape config could look like:

```yaml
scrape_configs:
  - job_name: jaeger-span-metrics
    static_configs:
      - targets: ["jaeger:8889"]
```

The hostname `jaeger` must resolve from Prometheus. If Jaeger and Prometheus run in separate containers or pods, use the appropriate service DNS name and ensure network policies permit access to the scrape port.

## Configuring Jaeger Query to Read the Metrics Backend

To display RED metrics in the Jaeger UI, Jaeger Query needs to know about the Prometheus metrics backend. Jaeger v2 declares metrics backends under `jaeger_storage.metric_backends` and references them from `jaeger_query.storage.metrics`.

Example:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_primary:
        memory:
          max_traces: 100000
    metric_backends:
      metrics_prometheus:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true

  jaeger_query:
    storage:
      traces: traces_primary
      metrics: metrics_prometheus
    http:
      endpoint: 0.0.0.0:16686
```

Here `endpoint: http://prometheus:9090` is the address Jaeger Query uses to run PromQL queries against Prometheus. It is not the `:8889` scrape endpoint that Prometheus reads from Jaeger's exporter.

Two connection paths must be kept clear:

- Prometheus scrapes `http://jaeger:8889/metrics` to collect span-derived metrics.
- Jaeger Query calls `http://prometheus:9090` to read metrics and render the Monitor tab.

`normalize_calls` and `normalize_duration` help Jaeger Query match metric naming conventions added or normalized by the Prometheus exporter. Enable only as needed and verify actual scraped metric names.

In addition to backend settings, the Monitor tab must be enabled in Jaeger UI configuration, e.g., `monitor.menuEnabled: true`. How the UI config file is passed into Jaeger depends on your deployment method; refer to UI configuration docs for your running Jaeger version.

## Combined Reference Configuration

The YAML snippet below ties the key sections together into a reference configuration. It assumes the Jaeger binary includes the OTLP receiver, Span Metrics connector, Prometheus exporter, and corresponding Jaeger storage components. Memory storage suits only local testing; production environments require persistent trace backends.

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_primary:
        memory:
          max_traces: 100000
    metric_backends:
      metrics_prometheus:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true

  jaeger_query:
    storage:
      traces: traces_primary
      metrics: metrics_prometheus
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
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_primary
  prometheus:
    endpoint: 0.0.0.0:8889

connectors:
  spanmetrics: {}

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
```

This is an architectural reference showing how components connect. Before running, verify the connector name matches your binary, configure the UI Monitor tab, configure the Prometheus scrape target, and pick a suitable storage backend. If using the Jaeger storage exporter with `queue.wait_for_result: true` for durability, follow Jaeger v2 guidance regarding the batch processor; do not add the batch processor in a way that breaks write-acknowledgment guarantees.

## Impact of Sampling and Filtering on Metrics

The Span Metrics connector calculates metrics solely from spans it receives. If SDK head sampling drops a trace before export, the connector cannot count requests or latency for that trace. If a filter processor precedes the connector and drops spans, those dropped spans are excluded from metrics as well.

This means RED metrics reflect the span subset remaining after sampling/filtering in the traces pipeline—not necessarily the application's true total request count. When accurate request rates are required for SLOs, account for sampling policies, metric sources, and data representativeness.

Connector placement relative to processors matters. It receives post-processor data. If you want metrics based on normalized attributes or enriched environment tags, place those processors ahead of the connector in the traces pipeline.

Do not confuse connector-generated metrics with Jaeger internal metrics. Internal metrics describe collector/query health, such as export requests or backend errors. Span-derived metrics describe application behavior such as request rate, error rate, and latency by service/operation.

## Cardinality, Histograms, and Operational Cost

The Span Metrics connector can produce high series counts because metrics are grouped by dimensions. Operation counts, span kinds, status codes, histogram buckets, and custom dimensions directly impact cardinality.

Controls to apply:

- Use route templates instead of URLs containing dynamic IDs.
- Add only dimensions genuinely needed for dashboards or alerts.
- Keep user IDs, order IDs, request IDs, or session IDs out of dimensions.
- Bound histogram buckets to the latency range you actually monitor.
- Measure generated series counts after enabling the connector before rolling out fleet-wide.
- Account for the `collector.instance.id` dimension in multi-replica deployments and the connector's Single Writer Principle.

Duration histograms enable percentile calculations such as P50, P75, and P95 in the metrics backend. More buckets raise series counts and storage costs. Pick buckets aligned with SLO latency thresholds rather than overly fine-grained bucket ranges.

The Span Metrics connector is currently at alpha stability upstream. Check stability status, metric name changes, duration units, and feature gates for your packaged version. Version changes can break legacy dashboards and PromQL queries.

## End-to-End Verification

Follow this sequence in local or staging environments:

1. Start Jaeger v2 with a traces pipeline containing the OTLP receiver, storage exporter, and Span Metrics connector.
2. Start Prometheus with a scrape target pointing to Jaeger's `:8889` endpoint.
3. Configure Jaeger Query to read the Prometheus metrics backend at `:9090`.
4. Enable the Monitor tab in Jaeger UI.
5. Send successful and failed requests from an instrumented application.
6. Open the Prometheus UI and inspect span-derived calls and duration metrics.
7. Open the Jaeger UI, go to the Monitor tab, and confirm request rate, error rate, and latency appear per service/operation.
8. Select an anomalous service or operation, switch to trace search, and open an individual trace.
9. Compare RED figures against actual traces and check whether sampling/filtering lowered input span counts.

The expected outcome is that a single request yields two forms of data: spans stored in Jaeger trace storage and aggregated metrics scraped into Prometheus. Jaeger Monitor uses the metrics backend for trends, while trace search uses trace storage for request-level detail.

## Diagnosing Empty Metrics or Monitor Tab

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Traces exist in Jaeger yet Prometheus has no metrics | Connector not wired into traces pipeline or metrics pipeline lacks connector | Inspect `connectors` and both pipelines under `service.pipelines` |
| Prometheus cannot scrape endpoint | Wrong target, port, DNS, or network policy | Check `jaeger:8889` target, Prometheus logs, and `/metrics` endpoint |
| Prometheus has metrics yet Monitor tab is empty | Jaeger Query not pointing to right metrics backend or Monitor disabled in UI | Check `jaeger_query.storage.metrics`, Prometheus endpoint, and UI config |
| Jaeger Query reports metrics read error | Prometheus unreachable or auth failed | Check `jaeger_storage.metric_backends`, token/TLS, and Query logs |
| Calls appear but error metrics missing | Status dimension stripped or spans lack error status | Check dimensions, span status, and connector config |
| Service/operation missing | Span kind does not match Monitor queries or instrumentation omits kind | Check SERVER spans and metric label values |
| Metrics exist yet names mismatch queries | Prometheus exporter changed suffixes or histogram units | Inspect raw metrics and `normalize_calls`/`normalize_duration` |
| Prometheus memory climbs rapidly | High cardinality from dimensions or dynamic operations | Remove unneeded dimensions and normalize routes |
| Metrics lower than actual request count | Head sampling, filtering, or missing instrumentation | Check sampling rates and span counts reaching connector |

Isolation procedure:

1. Confirm the traces pipeline still writes spans to Jaeger storage.
2. Verify the connector is declared and listed as an exporter in the traces pipeline.
3. Verify the same connector is listed as a receiver in the metrics pipeline.
4. Inspect the Prometheus scrape endpoint and raw metric names.
5. Verify Jaeger Query connects to the right metrics backend.
6. Confirm the Monitor tab is enabled and metric queries use expected names/labels.
7. Cross-check sampling, filtering, and span kinds if counts are low or services are missing.

## When Is the Span Metrics Connector Not Needed?

Jaeger SPM offers another option when trace storage is a supported Elasticsearch or OpenSearch backend: Jaeger Query can compute RED metrics directly from stored trace data. That architecture requires neither the Span Metrics connector nor a separate metrics pipeline.

With PromQL-compatible backends like Prometheus, pre-computation via the Span Metrics connector is the typical pattern: the connector generates metrics, Prometheus stores them, and Jaeger Query reads them. With Elasticsearch/OpenSearch, direct querying is an option per Jaeger v2.23 SPM docs. Pick an architecture based on storage backend, query load, cardinality costs, and operational requirements.

## Configuration Review Checklist

- [ ] Connector is declared under top-level `connectors`.
- [ ] Connector is used as an exporter in the traces pipeline.
- [ ] Traces pipeline retains the Jaeger storage exporter to persist raw spans.
- [ ] The same connector is used as a receiver in the metrics pipeline.
- [ ] Metrics pipeline has a suitable exporter, e.g., Prometheus exporter.
- [ ] Prometheus scrapes the exact endpoint exposed by the exporter.
- [ ] `jaeger_storage.metric_backends` points to the right metrics backend.
- [ ] `jaeger_query.storage.metrics` references the right metrics backend name.
- [ ] Jaeger Query and Prometheus can connect in their respective directions/roles.
- [ ] Monitor tab is enabled in UI configuration.
- [ ] Dimensions are bounded to prevent high cardinality.
- [ ] Checked metric names, units, status labels, and span kinds.
- [ ] Verified sampling/filtering does not distort interpretation of RED metrics.
- [ ] Connector component name matches the running Jaeger binary.

## Key Takeaways

A connector links two pipelines by serving as an exporter in the source pipeline and a receiver in the target pipeline. The Span Metrics connector turns spans into RED metrics while the Jaeger storage exporter continues storing original traces. The metrics pipeline can export metrics to Prometheus; Jaeger Query reads Prometheus to power the Monitor tab. Monitor both data branches, keep cardinality under control, and remember that sampling/filtering ahead of the connector directly impacts generated metrics.

## References

- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — packaged OpenTelemetry components, including the Span Metrics connector.
- [Jaeger Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/) — configuring the connector, Prometheus metrics backend, and Jaeger Monitor tab.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — `jaeger_storage.metric_backends` and `jaeger_query.storage`.
- [OpenTelemetry Collector Configuration](https://opentelemetry.io/docs/collector/configuration/) — connectors acting as exporters and receivers bridging two pipelines.
- [OpenTelemetry Collector Connectors](https://github.com/open-telemetry/opentelemetry-collector/blob/main/connector/README.md) — supported signal pairs and connector usage.
- [Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector) — RED metrics, dimensions, histograms, and `spanmetrics`/`span_metrics` naming changes.
