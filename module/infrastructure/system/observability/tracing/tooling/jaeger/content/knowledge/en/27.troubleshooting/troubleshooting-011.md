# Empty Monitor or Dependency Graph Missing Aggregated Data

## Objective and Context

The Jaeger UI includes two aggregation screen groups commonly used to observe architecture and performance: **Monitor** displays request rate, error rate, and latency (RED metrics) per service/operation; **Dependencies/System Architecture** displays call relationships between services. These screens are not necessarily generated from the same trace query. Monitor requires a metrics source configured for Jaeger Query; the dependency graph with distributed storage requires dependency data aggregated by an appropriate job.

Consequently, Trace Search finding spans does not prove Monitor or Dependencies have data. A trace can be saved cleanly yet fail to produce RED metrics due to a missing SpanMetrics Connector, wrong metrics backend, wrong span kind, or missing labels. Likewise, trace storage can hold complete traces while the Dependencies page stays empty if no service graph aggregation job has run.

This lesson belongs to the **Troubleshooting** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. The goal is to separate causes of an empty Monitor from missing dependency graph data, trace from the UI down to the Query service, metrics backend, and trace storage, identify missing pipeline/aggregation jobs, and restore aggregated data without confusing ingest errors with display issues.

## Distinguish the Three Screens and Data Sources

Before investigating, identify the exact screen experiencing the issue:

| Screen | Content | Data source | Data generation mechanism |
|---|---|---|---|
| Monitor (SPM) | Request rate, error rate, P50/P75/P95 latency per service/operation | PromQL-compatible metrics backend or Elasticsearch/OpenSearch | SpanMetrics Connector builds RED metrics upfront, or Jaeger Query computes from trace storage on supported backends. |
| System Architecture / Dependencies | Direct call edges between services | Trace storage or pre-aggregated dependency data | In-memory can compute on demand; distributed storage requires a Spark/Flink job per configuration. |
| Deep Dependency Graph | Transitive dependency chain through a chosen service | Traces in the current search results | UI builds the graph from the search results trace set; not from the RED metrics store. |

These three mechanisms are independent. Enabling the Monitor menu does not create metrics; having traces in storage does not create dependency indexes; having RED metrics does not mean the service graph has been computed.

### Confirm Underlying Trace Data First

Open Trace Search and check a time range known to have traffic. Pick a service, operation, and a lookback slightly wider than when requests occurred. If no traces appear:

- Check whether the application is instrumented and exporting OTLP.
- Check Jaeger receiver accepted/refused spans.
- Check exporter sent/failed spans and the storage backend.
- Check sampling, retention, and system clocks.

If Trace Search has data while Monitor or Dependencies lack data, focus on the aggregation/query layer of that screen. Do not alter sampling or receivers before confirming underlying traces are actually missing.

## Diagnosing Monitor (Service Performance Monitoring)

Monitor renders RED metrics aggregated from spans. In Jaeger v2, there are two valid architectures for the Query service to obtain metrics:

1. **Pre-computed metrics:** SpanMetrics Connector reads spans in the traces pipeline, generates metrics, and writes them to Prometheus or a PromQL-compatible backend.
2. **Direct query:** Jaeger Query computes RED metrics directly from Elasticsearch/OpenSearch trace storage; no SpanMetrics Connector or separate metrics pipeline is needed.

Before inspecting configuration, confirm which architecture the deployment uses. Do not look for a Prometheus exporter in a deployment using direct Elasticsearch/OpenSearch and mistakenly conclude a component is missing.

### Check Whether the Monitor Menu Is Enabled

The Monitor menu may be hidden by default in UI configuration. In the UI configuration JSON file loaded by the Query extension, you need:

```json
{
  "monitor": {
    "menuEnabled": true
  }
}
```

In Jaeger v2, the UI config file path is set at `extensions.jaeger_query.ui.config_file`. Relevant example snippet:

```yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/config-ui.json
```

If the Monitor menu does not appear, check whether the file is mounted properly, the Query service loads it cleanly, and browsers are fetching the updated UI config. Setting `menuEnabled` only reveals the menu; it does not generate RED metrics.

### Architecture A: SpanMetrics Connector and Prometheus

The data path must be complete from trace receiver to metrics backend:

```mermaid
flowchart LR
    APP[Application / OTLP] --> R[OTLP receiver]
    R -->|spans| T[Trace storage exporter]
    R -->|spans| S[SpanMetrics Connector]
    T --> DB[(Jaeger trace storage)]
    S -->|metrics| PE[Prometheus exporter :8889]
    PE -->|scrape| P[(Prometheus :9090)]
    DB --> Q[Jaeger Query]
    P --> Q
    Q --> UI[Monitor tab]
```

The traces pipeline must send spans to both the storage exporter and the connector; the metrics pipeline must receive from the connector and export metrics:

```yaml
connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [2ms, 5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2.5s, 5s, 10s]

exporters:
  prometheus:
    endpoint: "0.0.0.0:8889"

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

This snippet illustrates pipeline wiring; merge it into your actual Jaeger v2 config with declared receivers, exporters, and processors. If the traces pipeline lists only `jaeger_storage_exporter` without `spanmetrics`, Monitor will have no RED metrics under the pre-computed architecture.

Jaeger Query must also point to the Prometheus-compatible metrics backend:

```yaml
extensions:
  jaeger_storage:
    backends:
      trace_backend:
        # Existing trace storage configuration
        elasticsearch:
          # server_urls, auth, index settings...
          server_urls: [http://elasticsearch:9200]
    metric_backends:
      metrics_backend:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    traces: trace_backend
    metrics_storage: metrics_backend
```

In this setup, Prometheus scrapes the Prometheus exporter's endpoint (e.g., port `8889`), whereas Jaeger Query calls the Prometheus server API (e.g., port `9090`). These two endpoints are distinct:

- `8889`: endpoint exposed by the Collector Prometheus exporter for Prometheus to scrape.
- `9090`: Prometheus HTTP API queried by Jaeger Query.
- `8888`: Jaeger/Collector internal telemetry, not the SpanMetrics exporter endpoint.

If `8889` is not scraped, metrics remain inside the Collector process and never reach Prometheus. If Jaeger Query points to `8889` instead of the Prometheus API, Monitor cannot retrieve metrics.

### Architecture B: Direct Elasticsearch/OpenSearch

When trace storage is Elasticsearch or OpenSearch, Jaeger v2 can compute RED metrics directly from the backend. This avoids needing the SpanMetrics Connector and a separate metrics pipeline.

Example with Elasticsearch:

```yaml
extensions:
  jaeger_storage:
    backends:
      es_backend: &es_config
        elasticsearch:
          server_urls: [http://elasticsearch:9200]
    metric_backends:
      es_backend: *es_config

  jaeger_query:
    storage:
      traces: es_backend
      metrics: es_backend
```

For OpenSearch, replace the `elasticsearch` block with `opensearch` and keep traces/metrics pointing to the declared backend. Exact storage backend syntax, authentication, TLS, and index prefixes must match your deployed Jaeger version.

If using Cassandra or another backend, do not assume direct-query SPM is supported like Elasticsearch/OpenSearch. Use a PromQL-compatible backend architecture if appropriate, or verify exact capabilities of your storage implementation.

## Layer-by-Layer Checks When Monitor Is Empty

### Layer 1: Does Trace Search Have Spans?

Select a specific time range and confirm traces have the corresponding service/operation. If traces exist yet Monitor lacks the service/operation, inspect span kind and resource attributes before checking Prometheus.

Monitor typically aggregates requests using span kind `SERVER` to avoid double-counting both the client span and server span of one call. Thus, a service can show up in Trace Search yet remain absent in Monitor if instrumentation emits `CLIENT` or `UNSPECIFIED` spans for inbound operations.

Check:

- Do inbound server operations have `SPAN_KIND_SERVER`?
- Does the service have a stable `service.name` in resource attributes?
- Are operation names meaningful rather than empty or dynamic?
- Is span status set properly when requests error?
- Do any processors filter/drop spans before the SpanMetrics Connector?

Do not switch every span to `SERVER` just to force Monitor to display data. Client spans must keep kind `CLIENT`; fix only server operations misreporting their kind.

### Layer 2: Does the Connector Receive Spans and Emit Metrics?

With the Prometheus architecture, verify:

1. `spanmetrics` is declared under `connectors`.
2. The traces pipeline lists `spanmetrics` under exporters.
3. The metrics pipeline lists `spanmetrics` as a receiver.
4. The metrics pipeline has a Prometheus exporter or suitable push exporter.
5. The Collector logs no startup errors for connectors, exporters, or pipelines.

Inspect the exporter endpoint, for example:

```bash
curl -sS http://otel-collector:8889/metrics \
  | grep -E 'traces_span_metrics_(calls|duration)'
```

Metric names may differ if connector namespaces/units are customized. With common defaults, look for series similar to:

- `traces_span_metrics_calls_total`
- `traces_span_metrics_duration_milliseconds_bucket`

If these metrics are absent from the exporter endpoint, the fault lies in the connector, traces pipeline, or metrics pipeline before Prometheus ever scrapes.

### Layer 3: Can Prometheus Scrape the Endpoint?

Check Prometheus Targets and scrape health:

- Does the target appear in Prometheus?
- Is `UP` equal to `1`?
- Are scrape errors timeouts, connection refused, DNS, or HTTP statuses?
- Is `scrape_interval` compatible with the connector's flush interval?
- Does label relabeling accidentally drop required series?

Example scrape config:

```yaml
scrape_configs:
  - job_name: jaeger-spanmetrics
    scrape_interval: 15s
    static_configs:
      - targets: [otel-collector.observability.svc:8889]
```

The endpoint must be reachable from Prometheus Pods/hosts, not just inside the Collector. Verify Services/EndpointSlices, port names, NetworkPolicies, and listener bind addresses.

### Layer 4: Does Prometheus Store Series for the UI's Query Window?

Run queries directly in the Prometheus expression browser or API:

```promql
sum by (service_name, span_name) (
  rate(traces_span_metrics_calls_total[5m])
)
```

Check the histogram:

```promql
sum by (service_name, span_name, le) (
  rate(traces_span_metrics_duration_milliseconds_bucket[5m])
)
```

If queries return empty:

- Confirm exact metric names on `/metrics`.
- Check `namespace`, units, and exporter suffixes.
- Check timestamps/clock skew and query time.
- Check metric retention and scrape history.
- Confirm service/operation labels match the data you are viewing.

Do not copy example PromQL into production without checking actual labels. Namespaces, metric suffixes, dimensions, and histogram units can vary across versions and configurations.

### Layer 5: Can Jaeger Query Read the Metrics Backend?

Jaeger Query needs `metric_backends` configured properly and referenced in `jaeger_query`. Verify the Prometheus API endpoint, DNS, TLS, authentication, and network access from the Query Pod.

Jaeger internal telemetry indicates whether metrics queries succeed or fail. Look for metrics such as:

- `jaeger_metricstore_requests_total`
- `jaeger_metricstore_latency_bucket`

The `operation` label typically distinguishes queries like `get_call_rates`, `get_error_rates`, `get_latencies`, and `get_min_step_duration`; the `result` label indicates `ok` or `err`. If `result="err"` rises, check Query logs for endpoints, status codes, or parse errors.

Jaeger internal metrics may be exposed on a separate port, such as `8888`. That is the process's own telemetry endpoint, not the SpanMetrics Prometheus exporter. Use the `service.telemetry.metrics.readers` schema matching your packaged Collector version; do not mix legacy `address` settings if your current version ignores them.

### Layer 6: Do Metric Names and Schemas Match What Jaeger Query Expects?

Prometheus exporter/Collector versions can alter counter and histogram naming. For example, the backend might store `calls_total` while Jaeger Query expects another normalized name, or duration metrics might carry unit suffixes.

With the Prometheus metrics backend, you may need to enable normalization:

```yaml
extensions:
  jaeger_storage:
    metric_backends:
      metrics_backend:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true
```

Enable these only after confirming actual metric names mismatch what Jaeger Query expects. Do not enable them arbitrarily if the backend already exports the expected schema, as incorrect normalization makes Query search for non-existent names.

### Layer 7: Error Metrics Missing While Error Traces Appear

Jaeger uses status dimensions to separate successful calls from errors. If `status.code` is excluded from SpanMetrics dimensions, Monitor can count calls yet fail to report error rates properly.

Check whether the connector config excludes `status.code`:

```yaml
connectors:
  spanmetrics:
    # Do not exclude status.code if Monitor needs error rates.
    exclude_dimensions: []
```

This snippet illustrates the principle; do not add `exclude_dimensions: []` if your connector version/schema does not require it. Ensure `status.code` is included in the metrics labels/dimensions Jaeger Query expects. If a processor strips status or instrumentation fails to set span status, error rates cannot be computed accurately either.

### HTTP 403 Errors When Querying Metrics

If Jaeger Query calls Prometheus and receives HTTP 403, check bearer tokens or authorization policies. Jaeger's metrics backend supports `token_file_path` to read tokens from disk; `token_override_from_context` can control whether tokens from request context take precedence where supported.

Never embed tokens in endpoint URLs or logs. Mount Secrets as read-only files with minimal permissions and confirm the Query Pod can read the exact file.

## Diagnosing Missing Data in Dependency Graphs

### Distinguish System Architecture and Deep Dependency Graph

The Jaeger UI offers two topology views:

- **System Architecture:** a one-hop graph showing service pairs with direct call relationships. With in-memory storage, it can be computed on demand; with distributed storage, a Spark/Flink job is required to aggregate the data.
- **Deep Dependency Graph:** a transitive graph centered on a focal service, such as `A → B → C`. In Jaeger v2.23, this graph is constructed from traces in the current search results; it does not automatically scan all of storage to build a global graph.

When using Deep Dependency Graph, pick a focal service and run search results containing traces spanning the service chain you want to inspect. If search results lack enough traces or use too narrow a time range, the graph may miss nodes/edges even when dependency aggregation jobs run fine.

### Distributed Storage Requires a System Architecture Aggregation Job

With Cassandra, Elasticsearch, or OpenSearch, Jaeger avoids scanning all trace storage whenever users open Dependencies because the cost is prohibitive. Dependency data must be generated by an external job:

- `spark-dependencies`: the legacy Spark job, typically scheduled periodically to read traces and build dependency graphs per time window.
- `jaeger-analytics`: newer Flink streaming jobs, currently described as experimental in Jaeger docs, capable of building service graphs continuously over shorter intervals.

When using distributed storage without deploying one of these jobs, the Dependencies page stays empty even though Trace Search works normally.

### Inspect the Aggregation Job

Verify against these questions:

1. Is the Spark/Flink job deployed in this environment?
2. Does the job use the exact same storage backend, index/table prefix, namespace, and credentials as Jaeger Query?
3. Does the job scan a time window containing trace data?
4. Does the job have permissions to read traces and write dependency data?
5. Has the job run cleanly and updated output recently?
6. Is the Query service configured with the matching dependency storage/reader?
7. Which time range is the UI querying, and does aggregated data cover that range?

With scheduled Spark jobs, data lags until the next run. For example, an hourly job means newly ingested traces will not appear in Dependencies right away. Inspect `endTs`, `lookback`, schedules, watermarks, and retention before concluding the job failed.

Do not run jobs with wildcards or overly wide time ranges without sizing load first. Jobs can scan massive trace volumes and stress storage. Use bounded time windows and monitor job duration, throughput, retries, and output freshness.

### Verify Traces Contain Service Relationships

Dependency graphs need traces showing inter-service calls. Check:

- Are inbound/outbound spans created on both sides of calls?
- Is trace context propagated across HTTP headers or message headers?
- Do downstream spans share the same trace ID and valid parent/link references?
- Is resource `service.name` accurate and stable?
- Does instrumentation create spans for network clients/servers or messaging operations?
- Do processors drop spans before storage writes?

If each service starts an independent root trace, Jaeger cannot infer call edges solely from nearby timestamps. Fix context propagation and instrumentation. For async messaging, inject/extract context via message headers; HTTP propagators do not carry context across Kafka automatically.

Sampling also affects graphs. Keeping only a small slice of traces can omit rare edges from aggregation windows. Inconsistent sampling across services or operation filters can skew graphs. Do not increase sampling cluster-wide just to thicken graphs; first verify trace context and existing policies.

### UI Dependencies Menu and Graph Limits

If the Dependencies menu does not appear, inspect UI config:

```json
{
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 200
  }
}
```

`menuEnabled` controls menu visibility. `dagMaxNumServices` caps service count before disabling the DAG view to avoid rendering overly large graphs; if exceeded, narrow data scope or tune the limit after evaluating UI performance.

An empty graph with a visible menu usually indicates missing dependency data, wrong time windows, or graph generation issues. A completely missing menu usually indicates UI configuration or display limits. Separate these two cases before checking storage.

## Symptom and Probable Cause Matrix

| Symptom | Probable cause | Check first |
|---|---|---|
| Monitor menu missing | `monitor.menuEnabled` is false or UI config not loaded | Query extension `ui.config_file`, JSON file, and browser cache. |
| Monitor opens but all charts are empty | Metrics backend unconfigured, no metrics, or Query cannot read backend | Check SPM architecture, metrics backend, and Prometheus queries. |
| Trace Search has spans yet Monitor misses service | Span kind is not `SERVER` or missing `service.name` | Inspect span kinds and resource attributes. |
| Calls appear yet error rate is zero | Missing `status.code`, span status unset, or dimension excluded | Check SpanMetrics labels and instrumentation. |
| Metrics exist on Collector yet absent in Prometheus | Prometheus not scraping right endpoint or target DOWN | Check `:8889` target, scrape errors, and NetworkPolicy. |
| Prometheus has metrics yet Monitor is empty | Jaeger Query wrong endpoint/auth, metric naming mismatch, or empty query window | `jaeger_metricstore_*`, Query logs, normalization, and PromQL. |
| Jaeger Query gets 403 | Missing bearer token or Prometheus permissions | Check `token_file_path` and policies. |
| Dependencies menu missing | UI config disables menu | `dependencies.menuEnabled`. |
| Dependencies menu present yet graph empty on ES/OS/Cassandra | Dependency job not running or not writing output | Check Spark/Flink job, storage prefix, and time window. |
| System Architecture shows some edges yet misses others | Incomplete sampling, propagation, job window, or instrumentation | Trace context, sampling, and aggregation freshness. |
| Deep Dependency Graph empty | Search results lack full chain traces or no focal service chosen | Select service/time range and inspect returned traces. |
| Graph shows services without operations | Viewing service-level graph or data lacks granularity | Check graph mode and span operation metadata. |

## End-to-End Investigation Procedures

### Runbook for Empty Monitor

1. Confirm Monitor menu is enabled in UI config.
2. Pick a service/time range with confirmed traces in Trace Search.
3. Identify whether SPM uses SpanMetrics + Prometheus or direct Elasticsearch/OpenSearch.
4. For SpanMetrics: verify connector in traces pipeline and metrics pipeline receiving connector output.
5. Curl the exporter endpoint (e.g., `:8889/metrics`) for `calls` and `duration` series.
6. Confirm Prometheus scrape target is UP and query metrics directly.
7. Confirm Jaeger Query `metric_backends` points to the Prometheus API, not the exporter scrape endpoint.
8. Inspect `jaeger_metricstore_requests_total` by `result=ok/err` and Query logs.
9. Check metric name normalization, `status.code`, `service.name`, and `SPAN_KIND_SERVER`.
10. Verify query time range, retention, and timestamps fall inside the UI window.
11. For direct ES/OpenSearch, verify `jaeger_query.storage.traces` and `storage.metrics` point to the right backend.
12. Refresh UI after new metrics are scraped and available in the query backend.

### Runbook for Empty Dependencies

1. Identify whether inspecting System Architecture or Deep Dependency Graph.
2. Confirm Trace Search has traces in the same time window and expected service chain.
3. For in-memory storage, check traces remain in memory and have not been evicted.
4. For distributed storage, confirm the Spark dependency job or Flink analytics job is deployed.
5. Inspect job logs, schedule, read/write permissions, and storage prefixes.
6. Confirm the job scans the right time window and writes output to dependency storage.
7. Confirm the Query service can read dependency data.
8. Verify trace context propagation, parent/link relationships, and `service.name`.
9. Assess whether sampling/filtering drops traces forming rare edges.
10. For Deep Dependency Graph, pick a focal service and search results with enough traces traversing the chain.
11. Check UI config `dependencies.menuEnabled` and `dagMaxNumServices`.
12. Run or wait for the scheduled aggregation job, then verify timestamp of latest data.

## Concrete Verification Commands

### Check Prometheus Exporter Endpoint

```bash
curl -fsS http://otel-collector:8889/metrics \
  | grep -E 'traces_span_metrics_(calls_total|duration_milliseconds_bucket)'
```

If this returns no series, verify connector/pipeline wiring before checking Jaeger Query.

### Check Internal Metric Store Requests

```bash
curl -fsS http://jaeger-query:8888/metrics \
  | grep jaeger_metricstore_requests_total
```

If `result="err"` increases, pull Query logs for the same window to identify Prometheus/backend errors. Port `8888` is illustrative; use your configured internal telemetry endpoint.

### Query Prometheus Directly

```bash
curl -G --data-urlencode \
  'query=sum(rate(traces_span_metrics_calls_total[5m]))' \
  http://prometheus:9090/api/v1/query
```

If Prometheus returns an empty vector, Jaeger Query cannot render RED metrics from that series. If Prometheus has data while Monitor stays empty, focus on Query metric backends, naming normalization, auth, and UI time range.

### Inspect Traces and Service Identities

Pick a sample trace spanning multiple services. On each span, verify resource `service.name`, span kind, operation name, status, and parent/link references. Compare service names in Trace Search against service labels in metrics. Discrepancies such as `checkout`, `checkout-api`, and `checkout-api-prod` create separate groups and make data appear missing.

## Notes on Sampling, Time Windows, and Retention

RED metrics and dependency graphs are built from ingested/sampled trace data. If the SDK head-samples at 10%, metrics count exported spans rather than automatically representing 100% of business requests. To use Monitor as an accurate RED source for SLOs, understand sampling semantics and consider emitting business metrics directly from applications or adopting suitable sampling policies.

Tail sampling can also add delay before spans reach storage or the metrics connector, depending on where the connector sits in the pipeline. With scheduled dependency jobs, graphs also reflect aggregation scheduling lag. A short lookback may not cover fresh runs yet.

Retention in the metrics backend and trace/dependency storage must cover the window users query. If Prometheus keeps metrics for only a few hours, Monitor cannot draw 7-day trends even if trace storage keeps traces for 30 days. Likewise, if traces expire before the dependency job runs, the graph cannot aggregate those edges.

## Changes to Avoid Without Evidence

- Do not raise sampling cluster-wide just because Monitor is empty; inspect connectors and metrics backends first.
- Do not restart all Jaeger Pods when Prometheus queries fail; restarts do not recreate missing metrics.
- Do not add a SpanMetrics Connector if your deployment uses direct Elasticsearch/OpenSearch SPM.
- Do not run Spark/Flink jobs scanning all of storage continuously without sizing resources and data windows.
- Do not change client spans to `SERVER` kind just to make services appear in Monitor.
- Do not delete retention or widen lookbacks infinitely trying to locate dependency data.
- Do not rely on internal Jaeger UI endpoints as long-term integration APIs; use documented APIs for automation.

## Recovery Verification Checklist

- [ ] Trace Search shows underlying traces inside the chosen time window.
- [ ] Identified clearly whether the issue is Monitor, System Architecture, or Deep Dependency Graph.
- [ ] Monitor menu or Dependencies menu is enabled in UI config.
- [ ] Confirmed which SPM architecture is in use.
- [ ] SpanMetrics Connector and metrics pipeline work when using a PromQL backend.
- [ ] Prometheus scrape target is UP with `calls`/`duration` series.
- [ ] Jaeger Query reads the metrics backend without ongoing auth/network errors.
- [ ] Metric names, units, labels, and normalization match Query expectations.
- [ ] Span kinds, `service.name`, and `status.code` are accurate.
- [ ] With distributed storage, dependency aggregation job is running with fresh output.
- [ ] Time windows, lookbacks, retention, and aggregation schedules align.
- [ ] Trace context propagates across service and message boundaries.
- [ ] Sampling/filtering does not drop most data needed for the graph.
- [ ] Post-recovery, verified a specific service/operation/edge using a sample trace.

## Key Takeaways

Monitor and Dependencies are separate aggregation flows. Monitor needs RED metrics and a metrics backend accessible to Jaeger Query. With PromQL-compatible backends, the SpanMetrics Connector must link the traces pipeline to the metrics pipeline, Prometheus must scrape the right exporter endpoint, and Query must point to the Prometheus API. With Elasticsearch/OpenSearch, Jaeger Query can compute metrics directly from trace storage without the SpanMetrics Connector. Moreover, `monitor.menuEnabled` only shows the menu—it does not produce data.

System Architecture graphs on distributed storage require a dependency aggregation job such as periodic Spark jobs or experimental Flink analytics; in-memory storage can compute on demand. Deep Dependency Graph in Jaeger v2.23 builds from current trace search results. When data is missing, verify underlying traces, span kinds, service identities, propagation, sampling, time windows, job schedules, storage permissions, and UI config in order. Modify only components with proven fault evidence.

## References

- [Jaeger v2.23 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/): the two SPM architectures, SpanMetrics Connector, metrics backends, and troubleshooting Monitor.
- [Jaeger v2.23 – Frequently Asked Questions](https://www.jaegertracing.io/docs/2.23/faq/): why the Dependencies page is empty on distributed storage and Spark/Flink jobs.
- [Jaeger v2.23 – Features](https://www.jaegertracing.io/docs/2.23/features/): System Architecture and Deep Dependency Graph.
- [Jaeger v2.23 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/): `monitor.menuEnabled`, `dependencies.menuEnabled`, and `dagMaxNumServices`.
- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): Jaeger internal metrics, logs, and telemetry.
- [OpenTelemetry Collector – SpanMetrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector): configuring the connector to generate metrics from spans.
- [Prometheus – Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): querying series and time ranges in Prometheus.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): span kind, status, attributes, and trace context relationships.
