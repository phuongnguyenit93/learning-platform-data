# Diagnosing Blank Monitor, Missing Operations, or Failed Metric Queries

## Objectives and Context

The Jaeger UI has a **Monitor** tab to track service performance using RED metrics: Request rate, Error rate, and Duration. This view aggregates spans into request counts, error rates, and latency percentiles at the service or operation level. It helps detect services with rising traffic, slow operations, or abnormal error rates without needing to know an operation name beforehand to begin searching.

When the Monitor tab is blank, a service does not show up, or charts report query errors, the cause can lie across multiple layers: the UI has not enabled Monitor, traces are not reaching the pipeline, `spanmetrics` is not generating metrics, Prometheus is not scraping data, Jaeger Query cannot connect to the metrics backend, or spans lack the kind/status the queries expect. With Elasticsearch/OpenSearch, the cause may lie in metric backend configuration or storage permissions.

This lesson belongs to the **Service Monitoring** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. Its goal is to distinguish the two Jaeger v2 Service Performance Monitoring (SPM) architectures, verify each hop from spans to RED metrics, resolve missing services/operations, and troubleshoot metric query failures.

## What Does Monitor Display?

Monitor is the Service Performance Monitoring (SPM) interface, aggregating spans into RED metrics:

| Metric | Meaning | Operational question |
|---|---|---|
| Request rate | Requests/operations over time, typically expressed as requests per second (RPS) | Is traffic rising, dropping, or spiking? |
| Error rate | Proportion of requests marked as errors | Is the service/operation returning more errors than baseline? |
| Duration | Latency percentiles, commonly including P50, P75, and P95 | How are typical requests and the slow tail changing? |
| Impact | Composite metric combining latency and request rate at the operation level | Which operation is both slow and high-volume and needs investigation priority? |

Monitor provides aggregations at both the service level and operation level. From a notable operation, the UI can pre-fill service, operation, and lookback period in the Trace Search page to locate specific traces.

RED metrics are calculated from spans, not from arbitrary logs or application metrics. Consequently, Monitor depends on instrumentation quality, sampling, pipelines, and metrics storage. A span can show up in Trace Search yet be excluded from Monitor queries if its span kind does not match default aggregation criteria.

## Two SPM Architectures Supported by Jaeger v2

Jaeger v2 has two ways to produce and query RED metrics. Identify the active architecture before inspecting configuration.

| Architecture | How RED metrics are generated | Metrics backend | SpanMetrics Connector |
|---|---|---|---|
| Pre-computed metrics | Collector generates metrics from spans on ingest | Prometheus or PromQL-compatible backend | Required in traces pipeline |
| Direct Elasticsearch/OpenSearch query | Jaeger Query computes RED metrics when querying trace storage | Elasticsearch or OpenSearch storing traces | No connector or separate metrics pipeline required |

### Architecture 1: SpanMetrics Connector and PromQL-Compatible Backend

Data flow:

```mermaid
flowchart LR
    APP[Application sends OTLP] --> R[OTLP receiver]
    R --> P[Processors]
    P -->|Spans| TEXP[Jaeger storage exporter]
    TEXP --> TS[(Trace storage)]
    P -->|Spans| SMC[SpanMetrics Connector]
    SMC -->|Metrics| PE[Prometheus exporter]
    PE --> PM[(Prometheus / PromQL store)]
    TS --> Q[Jaeger Query]
    PM --> Q
    Q --> UI[Jaeger Monitor]
```

The Collector receives spans, sends spans to the Jaeger storage exporter, and simultaneously routes spans through the SpanMetrics Connector. The connector aggregates spans into metrics; the Prometheus exporter opens an endpoint for Prometheus to scrape, or an appropriate push-style exporter can be used. Jaeger Query reads traces from trace storage and RED metrics from the metrics backend.

This architecture fits when you want Prometheus or a PromQL-compatible system to store metrics, leveraging existing metrics ecosystems. It requires properly configuring the connector, metrics pipeline, scrape target, and metrics storage in Jaeger.

### Architecture 2: Direct Elasticsearch/OpenSearch Querying

With Elasticsearch or OpenSearch, Jaeger Query can compute RED metrics directly from trace data in the backend. This approach needs no SpanMetrics Connector, no separate metrics pipeline, and no Prometheus solely to feed Monitor.

Data flow:

```mermaid
flowchart LR
    APP[Application sends OTLP] --> R[OTLP receiver]
    R --> P[Processors]
    P --> E[Jaeger storage exporter]
    E --> ES[(Elasticsearch / OpenSearch)]
    ES --> Q[Jaeger Query: trace and RED queries]
    Q --> UI[Jaeger Monitor]
```

This is a simpler option if trace storage is already Elasticsearch/OpenSearch and your running Jaeger version supports direct metrics querying for that backend. Do not apply Prometheus `metrics_storage` settings to this architecture; configure trace and metrics storage against the same Elasticsearch/OpenSearch backend per the Jaeger v2 schema.

## Enabling Monitor in the Jaeger UI

Even when backend metrics are working, the Monitor menu may stay hidden if the UI has not enabled the feature. In the UI configuration JSON, set:

```json
{
  "monitor": {
    "menuEnabled": true
  }
}
```

The default value of `monitor.menuEnabled` is `false`. Verify Jaeger Query is loading the correct UI configuration file and restart/reload components per your deployment process if changes are not picked up.

You can customize empty-state text to guide users when data is absent, but changing the message does not generate RED metrics. You must fix the pipeline or metrics backend if Monitor genuinely has no data.

## Configuring SPM with Prometheus

### Enabling the SpanMetrics Connector

Condensed Collector pipeline configuration example for Jaeger v2:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s

connectors:
  spanmetrics:
    namespace: traces_span_metrics
    dimensions:
      - name: service.name
      - name: span.name
      - name: span.kind
      - name: status.code

exporters:
  jaeger_storage_exporter:
    trace_storage: trace_backend
  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
```

Key points:

- `spanmetrics` must be declared under `connectors`.
- The connector must appear in the `exporters` of the traces pipeline to receive spans.
- The connector must appear in the `receivers` of the metrics pipeline to emit metrics.
- The Prometheus exporter exposes endpoint `8889` in the example; Prometheus must scrape this endpoint.
- Retain the `status.code` dimension so Jaeger can distinguish error spans when computing Error rate.
- Namespace, buckets, and dimensions must align with the metric queries Jaeger Query expects.

Exact metric names can vary by namespace configuration, duration unit, and Collector/Prometheus exporter version. Examples below use namespace `traces_span_metrics` and millisecond duration.

### Configuring Prometheus Scraping

Example Prometheus scrape config:

```yaml
scrape_configs:
  - job_name: jaeger-spanmetrics
    static_configs:
      - targets: ["jaeger:8889"]
    scrape_interval: 15s
    metrics_path: /metrics
```

Endpoint `jaeger:8889` is the SpanMetrics Connector's Prometheus exporter endpoint in the example. The hostname must resolve from Prometheus; if Prometheus runs outside the Docker/Kubernetes network, use an address and port reachable from that environment.

### Declaring the Metrics Backend in Jaeger

In the `jaeger_storage` extension, declare the trace backend and metrics backend separately:

```yaml
extensions:
  jaeger_storage:
    backends:
      trace_backend:
        # Actual trace storage configuration here
        memory:
          max_traces: 100000
    metric_backends:
      prometheus_metrics:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    traces: trace_backend
    metrics_storage: prometheus_metrics
```

`trace_backend` is where Jaeger stores spans; `prometheus_metrics` is where Jaeger Query reads RED metrics. The two backends can be independent services. In production, replace the memory example with persistent trace storage and ensure the Prometheus endpoint is reachable from Jaeger Query.

Do not confuse the Prometheus scrape endpoint `jaeger:8889` with the Prometheus query API address `http://prometheus:9090`. Jaeger Query reads metrics from the Prometheus server; the Prometheus server reads metrics from the exporter.

## Configuring SPM with Elasticsearch/OpenSearch

When using Elasticsearch or OpenSearch for trace storage, configure the same backend under `metric_backends` and reference it for both traces and metrics.

Elasticsearch example:

```yaml
extensions:
  jaeger_storage:
    backends:
      elasticsearch_trace_storage: &elasticsearch_config
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          index_prefix: jaeger
    metric_backends:
      elasticsearch_trace_storage: *elasticsearch_config

  jaeger_query:
    storage:
      traces: elasticsearch_trace_storage
      metrics: elasticsearch_trace_storage
```

OpenSearch has an identical structure, using the `opensearch` component and the same backend name for `metric_backends`, `traces`, and `metrics`.

In this architecture:

- No `spanmetrics` connector is needed.
- No separate metrics pipeline is needed solely to power Monitor.
- No Prometheus is needed solely to compute RED metrics.
- Jaeger Query executes metrics queries directly on Elasticsearch/OpenSearch.

Changing the trace storage backend while forgetting the metrics backend or referencing a different name can leave Trace Search working while Monitor fails. Verify both query paths whenever modifying storage configs.

## Distinguishing Common Metrics Ports

A frequent misconfiguration is mixing up Jaeger's internal port and the `spanmetrics` export port.

| Example port | Component | Purpose |
|---:|---|---|
| `4317` | OTLP receiver | Applications send traces over OTLP/gRPC. |
| `4318` | OTLP receiver | Applications send traces over OTLP/HTTP. |
| `8888` | Jaeger internal telemetry | Prometheus scrapes metrics emitted by Jaeger itself, including metrics store query status. |
| `8889` | SpanMetrics Prometheus exporter | Prometheus scrapes RED metrics generated from spans. |
| `9090` | Prometheus server (example) | Jaeger Query sends PromQL queries to the metrics backend. |
| `16686` | Jaeger Query/UI (common default) | Users open the UI and query traces. |

`8888` and `8889` do not replace each other. Scraping `8888` monitors Jaeger's health; scraping `8889` collects metrics produced by the SpanMetrics Connector. Jaeger Query must read the Prometheus server on `9090` in the example, not the exporter scrape endpoint `8889` as if it were a Prometheus API.

## Runbook When the Monitor Tab Is Completely Blank

Follow in order to identify the layer losing data:

1. **UI:** confirm `monitor.menuEnabled=true` and Jaeger UI is using the right UI config.
2. **Are traces present?** Open Trace Search, select the service, and verify spans exist in the same time window.
3. **Is span input arriving?** Check `otelcol_receiver_accepted_spans` and `otelcol_receiver_refused_spans` on Jaeger's internal telemetry endpoint.
4. **Are traces processed and written?** Check `otelcol_exporter_sent_spans` and `otelcol_exporter_send_failed_spans`.
5. **Confirm SPM architecture:** identify whether a PromQL backend or direct Elasticsearch/OpenSearch querying is used.
6. **If using Prometheus:** confirm the connector is in the traces pipeline, the metrics pipeline receives from the connector, the exporter exposes an endpoint, and Prometheus is scraping it.
7. **If using Elasticsearch/OpenSearch:** confirm the metrics backend is declared and `jaeger_query.storage.metrics` points to the right backend.
8. **Query the metrics backend directly:** verify RED series have data in the right time window.
9. **Check Jaeger Query:** inspect internal `jaeger_metricstore_*` metrics and query logs.
10. **Check span kind:** verify spans are emitted with the appropriate kind, especially `SERVER` for default ingress operations.

If Trace Search is also empty, resolve ingest/sampling/storage first. If Trace Search has traces while Monitor is blank, focus on the SPM pipeline, metrics backend, UI config, and span kind.

## Verifying Whether Jaeger Query Can Read the Metrics Backend

Enable Jaeger's internal metrics endpoint, for example:

```yaml
service:
  telemetry:
    resource:
      service.name: jaeger
    metrics:
      level: detailed
      address: 0.0.0.0:8888
```

Then query:

```bash
curl -s http://jaeger:8888/metrics | grep jaeger_metricstore
```

Key metrics:

| Metric | Meaning |
|---|---|
| `jaeger_metricstore_requests_total` | Number of times Jaeger Query called the metrics store, labeled by `operation` and `result`. |
| `jaeger_metricstore_latency_bucket` | Latency distribution when Jaeger Query reads the metrics store. |

Common operations include `get_call_rates`, `get_error_rates`, `get_latencies`, and `get_min_step_duration`. When connectivity works, series with `result="ok"` should increment on each query. If `result="err"` increments, Jaeger Query is encountering errors reading the metrics backend; inspect logs for DNS, timeout, authentication, query syntax, or backend availability errors.

If endpoint `8888` is unreachable, verify `service.telemetry.metrics.address`, port publishing, and network policies. This is Jaeger's internal observability endpoint, not the `spanmetrics` endpoint `8889`.

## Querying Prometheus Directly

In the SpanMetrics Connector architecture, check whether Prometheus receives series generated by the connector. Common example metric names:

```promql
traces_span_metrics_calls_total
```

```promql
traces_span_metrics_duration_milliseconds_bucket
```

The calls counter and duration histogram must increment as new traces are ingested and processed by the connector. If neither has data:

- Prometheus may not be scraping endpoint `8889`.
- SpanMetrics Connector may not be wired into the traces/metrics pipelines.
- Applications may not be sending spans or sampling drops traces.
- A filter processor may be dropping spans upstream of the connector.
- The exporter may be bound to the wrong interface or Prometheus cannot reach the endpoint.
- Metric namespace or actual metric names may differ from query configuration.

If series have data while Monitor remains blank, move on to inspecting metric normalization, dimensions, and Jaeger Query logs.

## Fixing Metric Name Mismatches

Some Prometheus exporter versions append a `_total` suffix to counters and add units to histogram names. Jaeger Query may search for logical names such as `calls` or `duration_bucket`, whereas Prometheus actually stores `calls_total` and `duration_milliseconds_bucket`.

When Jaeger logs show queries looking for different names than the series in Prometheus, enable the corresponding normalization in the Prometheus metric backend config:

```yaml
extensions:
  jaeger_storage:
    metric_backends:
      prometheus_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true
```

Enable these options only when actual metric names match those forms. Before changing settings, compare names in the Prometheus UI/API with the queries logged in Jaeger debug logs. If namespace or unit is customized, verify they still align with normalization rules.

## Monitor Missing a Service or Operation

A confusing case: services and operations appear in the Trace Search dropdown yet are missing from Monitor. The common culprit is span kind.

Default Monitor queries focus on span kind `SERVER`. The intent is to count ingress operations once, avoiding double-counting both the server span on the receiver and the client span on the caller. Therefore:

- Server spans typically represent incoming requests to a service and drive service/operation RED metrics.
- Client spans typically represent outgoing calls; they do not necessarily appear as separate operations in Monitor.
- Spans with kind `UNSPECIFIED` or mismatched kinds may not aggregate as expected.

If instrumentation does not set `SpanKind.SERVER` for inbound requests, the service may have traces while Monitor sees no operations. Fix instrumentation or the semantic instrumentation layer so server/client kinds reflect their roles accurately. Do not change every span to `SERVER`, as that breaks semantics and causes double counting.

Inspect raw spans or trace JSON to verify `kind`. For HTTP server instrumentation, confirm middleware/agents actually produce server spans. For RPC, database, and messaging, use the span kind defined by that operation type's semantic conventions.

## Monitor Not Showing Error Rate

If traces show Error span status while Error rate stays 0 or shows no data, check the `status.code` dimension in the SpanMetrics Connector. Jaeger needs the status label to identify failing requests.

Example required dimensions:

```yaml
connectors:
  spanmetrics:
    dimensions:
      - name: service.name
      - name: span.name
      - name: span.kind
      - name: status.code
```

If configuration contains `exclude_dimensions: ["status.code"]`, metrics may lose the label Jaeger relies on to detect errors. Remove that exclusion or ensure an alternative Jaeger-supported dimension is present. After making changes, verify raw metric labels in Prometheus before concluding Monitor is fixed.

Also confirm instrumentation actually sets span status to Error when operations fail. Recording an exception event alone without setting status may not generate Error rate depending on instrumentation and query rules.

## Fixing 403 Errors When Jaeger Query Calls Prometheus

If logs contain an error similar to:

```text
failed executing metrics query: client_error: client error: 403
```

Prometheus or the metrics backend may require a bearer token. Jaeger must be configured to send the token when querying the metrics store.

Example:

```yaml
extensions:
  jaeger_storage:
    metric_backends:
      prometheus_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          token_file_path: /etc/jaeger/secrets/prometheus-token
          token_override_from_context: true
```

Ensure the token file is mounted at the right path, the Jaeger process has read permission, and the token is authorized to query the required metrics. Never hardcode tokens directly in committed YAML or logs. `token_override_from_context` controls how tokens from request context interact with the token file per backend configuration; enable it only per your system's authentication policy.

If the error is `401`, check for expired or missing tokens. If `403`, the token may be valid yet lack sufficient permissions. Also inspect reverse proxies, tenant headers, and metrics backend policies.

## Raising Log Level to Diagnose Query Errors

When `jaeger_metricstore_requests_total{result="err"}` rises or Monitor has no data despite Prometheus holding series, temporarily raise Jaeger Query's log level in a controlled environment:

```yaml
service:
  telemetry:
    logs:
      level: debug
```

Debug logs can reveal the exact queries Jaeger sends to Prometheus, time range, step, and metric names. Compare that query against actual series in Prometheus to spot:

- Wrong metric name or namespace.
- Missing labels such as `service_name`, `span_name`, `span_kind`, or `status_code`.
- Wrong duration histogram unit.
- Time range with no samples or overly long scrape interval.
- Metrics store returning authentication errors or query timeouts.

Do not leave debug logging enabled long-term in production if log volume is high or queries contain sensitive metadata. Return log level to a standard operational level once the cause is identified.

## Symptom and Remediation Matrix

| Symptom | Where to check first | Action |
|---|---|---|
| Monitor tab not visible | UI config | Enable `monitor.menuEnabled=true`, verify correct UI config |
| Monitor tab exists but all charts are blank | Metrics pipeline/storage | Identify SPM architecture; check connector or direct metrics backend |
| Trace Search also has no spans | Ingest/sampling/storage | Check OTLP receiver, sampler, exporter, and trace storage first |
| Traces exist but Monitor lacks service | Span kind and metrics aggregation | Check server span kind, `spanmetrics` series, and time window |
| Service present but some operations missing | Operation span kind/name | Check `SERVER` kind, span name, and instrumentation |
| Request rate shown but Error rate blank | Span status dimension | Retain `status.code`, check Error status and metric labels |
| P95/P75/P50 blank | Duration histogram | Check duration bucket series, unit, and normalization |
| Jaeger `metricstore` `result="err"` rises | Jaeger Query → metrics backend | Read logs, check URL, DNS, timeout, TLS, and authentication |
| Prometheus has series but UI is blank | Query/metric naming | Compare query logs, enable `normalize_calls`/`normalize_duration` if needed |
| 403 error | Token and authorization | Configure `token_file_path`, file permissions, and query permissions |
| Only old data appears | Scrape, flush interval, and time range | Check scrape interval, connector flush interval, and query window |
| Monitor works after sending many traces but starts blank | Insufficient data or scrape/flush has not fired yet | Generate test traffic, wait for flush/scrape, then re-query |

## End-to-End Verification Workflow

1. Send test requests through a service with inbound server instrumentation.
2. Verify traces appear in Jaeger Trace Search.
3. Verify spans carry `service.name`, operation name, `SpanKind.SERVER`, and appropriate status.
4. For the PromQL architecture, verify SpanMetrics Connector receives spans and emits `calls_total` plus duration histograms.
5. Verify Prometheus scrapes the connector endpoint and new series are queryable.
6. Verify Jaeger Query reads the metrics backend via `jaeger_metricstore_*` showing `result="ok"`.
7. Verify UI config enables Monitor.
8. Select the right time range and service; inspect request rate, error rate, and duration percentiles.
9. From an operation with high latency/errors, open Trace Search to locate sample traces.
10. If using direct Elasticsearch/OpenSearch mode, skip connector/Prometheus checks and verify the metrics backend references the same trace storage.

A thorough test should include both successful requests and failing requests with span status Error, plus operations instrumented with the proper span kind. That validates Request rate, Error rate, and latency histograms together.

## Notes on Sampling and Cardinality

SPM computes RED metrics from spans received by the Collector. If SDK sampling is too low, metrics reflect the sampled trace subset rather than total real requests. Account for sampling policies when comparing Monitor request rates with application or gateway request counters.

The SpanMetrics Connector generates time series across dimensions such as service, operation, span kind, and status. Adding high-variance dimensions such as user ID, request ID, raw URLs, or order ID can drive cardinality sharply higher, inflating RAM, disk, and metrics backend cost. Use only low-cardinality, stable dimensions that are genuinely needed for queries.

Do not add trace ID as a `spanmetrics` dimension. Use trace IDs through exemplars or log links to jump from metrics to traces if supported; never create a separate time series per trace.

## Monitor Operations Checklist

- [ ] Enabled `monitor.menuEnabled=true` in UI configuration.
- [ ] Confirmed whether using a PromQL-compatible backend or direct Elasticsearch/OpenSearch querying.
- [ ] If using Prometheus, SpanMetrics Connector is wired into both traces and metrics pipelines.
- [ ] Prometheus scrapes the exact exporter endpoint, e.g., `8889`.
- [ ] Jaeger Query references the right metrics backend and Prometheus API endpoint, e.g., `9090`.
- [ ] If using Elasticsearch/OpenSearch, `traces` and `metrics` both reference the appropriate backend.
- [ ] Jaeger internal telemetry uses a separate endpoint, e.g., `8888`, distinct from the connector exporter.
- [ ] `status.code` is not excluded if Error rate is needed.
- [ ] Inbound operations carry semantically accurate `SpanKind.SERVER`.
- [ ] Metric names and duration units match Jaeger queries; normalization enabled only when needed.
- [ ] Jaeger `metricstore` queries show `result="ok"` without rising errors.
- [ ] Bearer token and metrics query permissions configured if required by the backend.
- [ ] Sampling and dimensions controlled so RED metrics remain meaningful with bounded cardinality.
- [ ] Tested Monitor with successful requests, failing requests, and multiple operations.

## Key Takeaways

Jaeger v2's Monitor tab is Service Performance Monitoring, displaying RED metrics by service and operation. There are two architectures: generating metrics from spans with the SpanMetrics Connector and storing them in a PromQL-compatible backend, or letting Jaeger Query compute metrics directly from Elasticsearch/OpenSearch. `monitor.menuEnabled` must be set in the UI config.

When Monitor is blank, inspect end-to-end from UI, trace ingest, `spanmetrics`, and metrics backend to Jaeger Query. If services/operations appear in Trace Search yet are missing in Monitor, check `SpanKind.SERVER`. If Error rate is missing, keep the `status.code` dimension. If Prometheus holds data while the UI is blank, compare metric names/labels against query logs and check normalization. Distinguish Jaeger's internal telemetry port (e.g., `8888`), the `spanmetrics` exporter port (e.g., `8889`), and the Prometheus query API (e.g., `9090`).

## References

- [Jaeger v2.23 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/): Monitor tab, RED metrics, two SPM architectures, and troubleshooting runbook.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): Collector pipeline, storage, and Jaeger Query extension configuration.
- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): internal telemetry, receiver/exporter metrics, and health checks.
- [OpenTelemetry Collector – SpanMetrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector): generating RED metrics from spans and configuring dimensions/buckets.
- [OpenTelemetry Collector – Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/): inspecting receiver, processor, exporter, and telemetry pipelines.
