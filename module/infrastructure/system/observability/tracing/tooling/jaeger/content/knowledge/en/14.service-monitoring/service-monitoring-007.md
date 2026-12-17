# Configuring the Metrics Store, Referencing It in Query, and Enabling the Monitor Tab

The **Monitor** tab in the Jaeger UI provides Service Performance Monitoring (SPM): RED metrics (Request, Error, Duration) aggregated from spans to view request traffic, error rates, and latency by service or operation. For this page to work, Jaeger Query must be able to read a metrics backend and the UI must have the Monitor menu enabled. Merely flipping the UI switch without configuring where metrics are stored and queried is not enough; conversely, if the metrics backend is working while the UI option is disabled, users still will not see the Monitor tab.

Jaeger v2 supports two ways to supply RED metrics. The first uses the SpanMetrics Connector inside the OpenTelemetry Collector pipeline to turn spans into metrics, exports them to Prometheus or a PromQL-compatible backend, and configures Jaeger Query to reference that metrics store. The second uses Elasticsearch or OpenSearch as both trace storage and the metrics query source; Jaeger Query computes RED metrics directly from trace data, requiring neither the SpanMetrics Connector nor a separate metrics pipeline.

This lesson walks through configuring both architectures, referencing the right backend in Jaeger Query, enabling `monitor.menuEnabled` in the UI config, verifying RED data, and troubleshooting common issues such as Monitor not appearing, empty charts, missing error rates, or Jaeger failing to query Prometheus.

## Learning Objectives

After this lesson, you will be able to:

- Explain SPM and RED metrics in Jaeger Monitor.
- Distinguish trace storage from metrics storage.
- Configure a PromQL-compatible metrics backend and the SpanMetrics Connector.
- Wire the traces pipeline to the metrics pipeline through the connector.
- Configure Prometheus to scrape the metrics exporter endpoint.
- Reference the right metrics backend in `jaeger_query.storage.metrics`.
- Configure Elasticsearch/OpenSearch to query metrics directly from trace storage.
- Enable the Monitor menu using the UI configuration file.
- Understand the role of span kind, `status.code`, operation names, and cardinality.
- Verify metrics using Prometheus and Jaeger internal telemetry.
- Diagnose configuration mistakes, authorization errors, missing data, and metric naming mismatches.

## 1. What Are Monitor and Service Performance Monitoring?

SPM is a feature that aggregates span data into performance metrics by service and operation. In the Jaeger UI, this capability appears under the **Monitor** tab. The goal is to help operators spot services or operations with high traffic, rising error rates, or abnormal latency without needing to know an operation name in advance to search for traces.

Jaeger displays three RED metric groups:

| Group | Meaning | Example question |
|---|---|---|
| Request rate | Request/call rate over time | How many requests per second is the service receiving? |
| Error rate | Percentage or count of requests with error status | Did the error rate rise after the deployment? |
| Duration | Processing time distribution, commonly viewed via P50/P75/P95 | Is tail latency rising even while the median remains stable? |

Monitor aggregates at two levels:

- **Service-level:** view across services to detect where traffic, errors, or latency stand out.
- **Operation-level:** open a service to compare operations within that service.

At the operation level, Jaeger also displays the Impact metric calculated from latency and request rate. This metric helps distinguish an inherently slow but rarely called operation from an operation with moderate latency and very high traffic.

From Monitor charts, Jaeger can pre-fill a Search query with the matching service, operation, and time range. Operators can pivot from a RED symptom to specific traces to inspect spans, downstream calls, and request errors.

### Monitor Does Not Replace System Metrics

SPM is built from spans. It helps answer request performance questions by service/operation, but does not replace CPU, memory, disk, queue depth, JVM metrics, or business metrics. Combine Monitor with Prometheus/Grafana and logs to find root causes.

SPM also does not automatically guarantee counts equal total real requests. If applications sample traces before sending, or spans are dropped in the collector, metrics generated from received spans reflect the observed dataset. When interpreting request rate and error rate, account for sampling policies and instrumentation coverage.

## 2. Overall Architecture: Trace Storage and Metrics Storage

Jaeger v2 uses OpenTelemetry Collector pipelines to receive and process traces. The Jaeger Storage extension manages the backends used by other components. Trace storage stores spans for querying individual traces; metrics storage serves RED time series for Jaeger Query to read.

Backend names in the configuration are reference identifiers chosen by the operator. For example, `trace_store` and `spm_metrics` are not fixed Jaeger keywords; they must match between declaration and reference.

```mermaid
flowchart TB
    A["OpenTelemetry Application"] -->|OTLP spans| B["Jaeger v2 receiver"]
    B --> C["Traces pipeline"]
    C --> D["Trace exporter"]
    D --> E["Trace storage"]
    C --> F["SpanMetrics Connector"]
    F --> G["Metrics pipeline"]
    G --> H["Prometheus exporter"]
    H --> I["Prometheus"]
    E --> J["Jaeger Query"]
    I --> J
    J --> K["Jaeger UI - Monitor"]
```

In the Prometheus architecture, one span stream serves two purposes:

1. Write spans to trace storage for searching and timeline inspection.
2. Route spans through the SpanMetrics Connector to generate metrics and write them to a Prometheus-compatible backend.

Jaeger Query needs to know both backends. If only trace storage is configured, Search works but Monitor has no metrics source. If only metrics storage is configured, Monitor may have data while trace search lacks data to drill into details.

## 3. Choosing One of the Two Metrics Architectures

Jaeger v2.23 supports two primary ways to produce RED metrics:

| Criterion | SpanMetrics + Prometheus | Direct Elasticsearch/OpenSearch |
|---|---|---|
| Where RED metrics are computed | SpanMetrics Connector in Collector pipeline | Jaeger Query querying trace storage |
| Metrics backend | Prometheus or PromQL-compatible backend | The same Elasticsearch/OpenSearch storing traces |
| Separate connector | Required | Not required |
| Separate metrics pipeline | Required | Not required |
| Additional resources | Metrics exporter, Prometheus, and time series | Aggregation queries on the trace backend |
| Best fit | Already running Prometheus, want decoupled metrics and PromQL | Already using Elasticsearch/OpenSearch and want fewer components |
| Watch out for | Cardinality, scrape interval, metric naming | Direct query load on trace storage |

Do not configure both just to "be sure Monitor works." Pick the architecture suited to your current storage, operational capacity, and query goals. The two options have different configuration structures; in particular, do not reference a Prometheus backend when nothing is generating metrics from spans.

## 4. Option A: SpanMetrics Connector and Prometheus

This is the pre-computed architecture: the SpanMetrics Connector turns spans into RED metrics before Jaeger Query needs to read them. Prometheus scrapes metrics from the exporter endpoint and stores time series.

Data flow:

```mermaid
flowchart LR
    A["OTLP receiver"] --> B["Traces pipeline"]
    B --> C["Jaeger storage exporter"]
    C --> D["Trace storage"]
    B --> E["SpanMetrics Connector"]
    E --> F["Metrics pipeline"]
    F --> G["Prometheus exporter :8889"]
    G --> H["Prometheus scrape"]
    H --> I["Metrics storage"]
    D --> J["Jaeger Query"]
    I --> J
    J --> K["Monitor UI"]
```

### 4.1. Declaring the SpanMetrics Connector

In YAML, declare the metrics exporter, the connector, and both pipelines. Minimal example:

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

connectors:
  spanmetrics: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: trace_store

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

Meaning:

- The traces pipeline continues writing spans via `jaeger_storage_exporter`.
- The same pipeline sends spans into the `spanmetrics` connector.
- The connector produces metrics and acts as the receiver for the metrics pipeline.
- The metrics pipeline exports metrics through the `prometheus` exporter.
- Prometheus scrapes endpoint `8889/metrics`.

The connector must appear in the exporter list of the traces pipeline and the receiver list of the metrics pipeline. Merely declaring `connectors.spanmetrics` without wiring both sides means metrics are neither generated nor exported.

The snippet above only illustrates pipeline wiring. In a full configuration, declare the Jaeger Storage and Query extensions and use the exact trace backend declared for the exporter. Verify that the SpanMetrics Connector and Prometheus exporter exist in your Jaeger binary/distribution using `jaeger components`; do not assume every Collector distribution includes the same component set.

### 4.2. Prometheus Scrape Endpoint

Prometheus needs to scrape the endpoint exposed by the exporter. Example scrape configuration:

```yaml
scrape_configs:
  - job_name: jaeger-spanmetrics
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets:
          - otel-collector:8889
```

The hostname `otel-collector` is an example. If the connector and exporter run inside Jaeger all-in-one, the target must be Jaeger's hostname/Service on port 8889. If the metrics pipeline runs in a separate Collector, Prometheus must scrape that Collector's address.

Do not confuse this endpoint with Jaeger's internal telemetry. Port 8889 is where the Prometheus exporter publishes span-derived metrics; an example port like 8888 may be used to expose Jaeger's own internal telemetry. The two endpoints serve different purposes and should remain separate.

### 4.3. Declaring the Metrics Backend in Jaeger Storage

In Jaeger v2, the metrics backend is declared under `metric_backends` of the `jaeger_storage` extension:

```yaml
extensions:
  jaeger_storage:
    backends:
      trace_store:
        memory:
          max_traces: 100000

    metric_backends:
      spm_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true
```

Explanation:

- `backends.trace_store` is where traces are written.
- `metric_backends.spm_metrics` is where Jaeger Query reads RED metrics.
- `endpoint` is the address of Prometheus or the PromQL-compatible backend reachable by Query.
- `normalize_calls` and `normalize_duration` adjust how Jaeger looks up metrics when names normalized by the Prometheus exporter differ from what Query expects.

Normalization flags should be enabled when actual metrics carry suffixes/units differing from the names Jaeger Query queries; verify metrics in Prometheus first before using them. Do not toggle them by guesswork without checking time series names.

The memory trace backend in the example is suitable only for local/demo use. For production, replace it with a configured persistent trace backend. The Prometheus metrics backend can be independent of the trace backend.

### 4.4. Referencing the Metrics Store in Jaeger Query

Jaeger Query must reference the exact backend name declared in `metric_backends`. Jaeger v2 configuration uses the `storage.metrics` section:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: trace_store
      metrics: spm_metrics
    ui:
      config_file: /etc/jaeger/ui-config.json
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685
```

The name `trace_store` must match the key in `jaeger_storage.backends`; `spm_metrics` must match the key in `jaeger_storage.metric_backends`. A single character mismatch can prevent Query from initializing the metrics reader or cause Monitor to return errors.

Do not use Jaeger v1 settings such as `METRICS_STORAGE_TYPE=prometheus` to replace this YAML block. Jaeger v2 is configured with OpenTelemetry Collector-style YAML; backends are explicitly named and referenced.

## 5. Option B: Elasticsearch or OpenSearch as the Metrics Backend

If traces are already stored in Elasticsearch or OpenSearch, Jaeger v2 can compute RED metrics directly from trace data at the time Query handles a request. This option requires no SpanMetrics Connector, Prometheus exporter, or separate metrics pipeline.

In the `jaeger_storage` extension, declare the same backend configuration in both `backends` and `metric_backends`. You can use a YAML anchor to avoid repeating configuration:

```yaml
extensions:
  jaeger_storage:
    backends:
      es_store: &es_config
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

    metric_backends:
      es_store: *es_config

  jaeger_query:
    storage:
      traces: es_store
      metrics: es_store
    ui:
      config_file: /etc/jaeger/ui-config.json
```

The example above uses Elasticsearch. For OpenSearch, change the backend type to `opensearch` and use the corresponding endpoint:

```yaml
extensions:
  jaeger_storage:
    backends:
      os_store: &os_config
        opensearch:
          server_urls:
            - http://opensearch:9200

    metric_backends:
      os_store: *os_config

  jaeger_query:
    storage:
      traces: os_store
      metrics: os_store
```

Authentication, TLS, indices, shards, and other storage options depend on the environment. Merge the SPM section with the full Elasticsearch/OpenSearch configuration tested for your running Jaeger version.

The key point is that `traces` and `metrics` both reference the corresponding backend declared in `jaeger_storage`. With this direct architecture, Query uses trace storage to compute metrics; no SpanMetrics Connector configuration is required.

### Pros and Cons

Pros:

- Fewer components, no separate Prometheus needed solely to power Monitor.
- No metrics pipeline and scrape endpoint to maintain.
- Can use the existing trace storage.

In exchange, RED metric queries run directly on Elasticsearch/OpenSearch. This can increase load on the trace backend, especially with concurrent Monitor queries or wide time windows. Monitor query latency, CPU, heap, shards, and storage capacity; do not assume this option is always cheaper than Prometheus.

## 6. Enabling the Monitor Tab in the Jaeger UI

The Monitor menu is controlled by the UI configuration file. The property to enable is:

```json
{
  "monitor": {
    "menuEnabled": true
  }
}
```

Save the content above as a JSON file, e.g., `/etc/jaeger/ui-config.json`, then reference it from the Query extension:

```yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/ui-config.json
```

The default value of `monitor.menuEnabled` is `false`. Therefore, if no UI file is configured or the property is set to false, the Monitor menu will not appear.

In containers or Kubernetes, the UI config file must be mounted at the exact path read by the Query extension. For example, use a ConfigMap to supply the JSON file without secrets. After making changes, roll out/restart the Query service according to your deployment workflow and check startup logs to confirm the file was read successfully.

### Enabling the Menu Does Not Generate Data by Itself

There are two independent requirements:

1. Query must have a metrics backend referenced in `storage.metrics`.
2. The UI config must enable `monitor.menuEnabled: true`.

If only the UI is enabled, Jaeger may not advertise metrics storage capability and Monitor will not work. If the metrics backend is configured while the menu stays hidden, check the UI config file, mount path, JSON syntax, and rollout status.

## 7. A More Complete Jaeger Query and UI Configuration

The example below illustrates the extensions enabled together. Replace the trace backend and metrics backend sections according to one of the two options above:

```yaml
service:
  extensions:
    - jaeger_storage
    - jaeger_query
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      trace_store:
        memory:
          max_traces: 100000
    metric_backends:
      spm_metrics:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    storage:
      traces: trace_store
      metrics: spm_metrics
    ui:
      config_file: /etc/jaeger/ui-config.json
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685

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
    trace_storage: trace_store
```

This is the skeleton for Query/UI and trace ingestion. To complete the Prometheus option, add the SpanMetrics Connector, Prometheus exporter, and metrics pipeline as shown in Section 4. For the Elasticsearch/OpenSearch option, update the backend and query references as shown in Section 5 without adding a separate metrics pipeline.

Do not use this memory backend configuration as-is in production. It only illustrates how to name and reference backends; real deployments need persistent backends, authentication/TLS, resource limits, and proper monitoring.

## 8. Understanding the Metrics Used by Monitor

In the SpanMetrics + Prometheus architecture, the connector creates two main metric groups:

| Metric | Type | Meaning |
|---|---|---|
| `calls_total` | Counter | Total observed spans/calls, including error spans |
| `duration_[units]` | Histogram | Span duration/latency distribution |

The call counter is segmented by status labels. Jaeger identifies errors via the `status_code` label having the value `STATUS_CODE_ERROR`. The duration histogram emits series such as count, sum, and buckets to calculate percentiles.

Common time series names seen in Jaeger examples:

```promql
traces_span_metrics_calls_total
traces_span_metrics_duration_milliseconds_bucket
```

Exact names depend on namespace, connector configuration, and Prometheus exporter behavior. When Jaeger Query cannot find metrics, compare the names Query looks up against actual names in Prometheus.

### Span Kind and Avoiding Double-Counting

Monitor defaults to focusing on span kind `SERVER`. This prevents counting both the client span and server span of the same inter-service call as two independent requests. If a service/operation only has client spans or its span kind is `UNSPECIFIED`, it may show up in Trace Search while remaining absent from Monitor.

Instrumentation must set span kind accurately:

- Server spans describe requests received by the service.
- Client spans describe outgoing calls to another service.
- Internal spans describe internal operations, not ingress requests.

If you need to change how span kinds are aggregated, evaluate Jaeger's metrics schema and queries before customizing the connector. Do not drop span kind arbitrarily because doing so can inflate numbers by counting both sides of the same request.

### Cardinality and Time Series Volume

Each operation can generate multiple time series across status codes, span kinds, and duration buckets. With the default configuration described in Jaeger documentation, a typical count may be around 72 series per operation; the maximum under the documentation's assumptions can be around 324 series per operation.

Actual cardinality varies with the number of operations, status codes, span kinds, duration buckets, and dimensions. Avoid putting request IDs, user IDs, emails, URLs with dynamic IDs, or unbounded values into dimensions. Operation names should be normalized, e.g., `GET /users/{userId}` instead of a distinct name per user.

## 9. How Instrumentation Quality Affects RED Metrics

SPM is built from spans, so span quality determines metric quality:

- Services must have a stable `service.name`.
- Server spans need the appropriate span kind.
- Operation names need to be normalized.
- Errors must be recorded on span status properly so error metrics detect them.
- Do not drop the `status.code` dimension if errors need to be distinguished.
- Trace context must be propagated properly so spans represent the right service and operation.
- Sampling and dropped spans must be accounted for when comparing against actual request counts.

If Trace Search has a service while Monitor does not, check span kind and metric dimensions before concluding storage is broken. Jaeger filters by server span kind by default to avoid double-counting client/server.

If error spans appear in Jaeger while the error rate stays at zero, check whether connector-generated metrics include the `status.code` label. SpanMetrics Connector configuration may inadvertently exclude that dimension, preventing Jaeger from distinguishing error series.

## 10. Verifying Configuration and Data

Once configuration is complete, verify in order from pipeline to storage to UI.

### Step 1 — Verify Components

Run the command:

```bash
jaeger components
```

Check that the distribution includes needed components such as the SpanMetrics Connector, Prometheus exporter, and corresponding storage backend. If running a standalone Collector, check the component list of that exact distribution.

### Step 2 — Validate YAML

With Jaeger v2:

```bash
jaeger validate --config ./jaeger.yaml
```

Verify:

- `jaeger_storage` and `jaeger_query` are declared.
- `service.extensions` enables the extensions.
- `storage.traces` references an existing trace backend.
- `storage.metrics` references an existing metrics backend.
- The connector is in both the traces pipeline and metrics pipeline.
- The Prometheus exporter has a valid endpoint.
- The UI config path exists inside the container.

### Step 3 — Verify Prometheus Scraping

Open the Prometheus Targets page or query the corresponding API/status to confirm the `spanmetrics` exporter target is UP. Then query the metric:

```promql
traces_span_metrics_calls_total
```

and the histogram:

```promql
traces_span_metrics_duration_milliseconds_bucket
```

Metric names may differ depending on namespace/exporter; use the actual metric list in Prometheus.

### Step 4 — Verify Jaeger Query Reads the Metrics Backend

Jaeger v2 exposes internal telemetry to track Query calls to the metrics store. Enable metrics telemetry on a separate endpoint, for example:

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

Key metrics to watch:

- `jaeger_metricstore_requests_total`
- `jaeger_metricstore_latency_bucket`

The `operation` label distinguishes calls such as `get_call_rates`, `get_error_rates`, `get_latencies`, and `get_min_step_duration`. When operating normally, `result="ok"` increases; if the backend fails, `result="err"` increases.

Port 8888 in the example is Jaeger's internal telemetry; do not share it with port 8889 of the Prometheus exporter if both endpoints exist.

### Step 5 — Open Monitor

Open the Jaeger UI, select the Monitor tab, and choose a service with span data. If charts do not appear yet, wait long enough for Prometheus to scrape and accumulate time series. Check the UI's selected time range and ensure the service has sufficient spans within that window.

## 11. Troubleshooting Common Issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| Monitor tab does not appear | UI config not enabled or Query lacks metrics backend | Check `monitor.menuEnabled`, `storage.metrics`, and UI config mount |
| Monitor tab appears but is empty | Metrics backend has no data or Query cannot reach it | Check Prometheus targets, metricstore telemetry, and time range |
| Jaeger reports metrics storage not found | `storage.metrics` name does not match key in `metric_backends` | Compare exact backend names in both locations |
| Prometheus target DOWN | Wrong hostname/port, network policy, or exporter not listening | Check endpoint 8889 and scrape target |
| Prometheus has metrics but Monitor is empty | Metric name/schema does not match Query | Check raw series and consider `normalize_calls`, `normalize_duration` |
| Error rate always 0 | Missing `status.code` label or span status not instrumented | Check connector dimensions and span status |
| Service in Search but missing in Monitor | Spans are not SERVER or span kind is unspecified | Check span kind instrumentation |
| Query returns HTTP 403 | Prometheus requires a bearer token | Configure `token_file_path` and secret read permissions |
| High Query latency | Direct queries on ES/OS or overloaded Prometheus | Monitor storage, query range, cardinality, and resources |
| Metrics lag behind traces | Scrape interval, metrics flush interval, or ingestion delay | Check flush, scrape intervals, and query window |
| One operation creates too many series | Operation name or dimensions have high cardinality | Normalize operation names and drop unbounded dimensions |

### Metrics Backend Returns 403

If Prometheus requires a bearer token, the Jaeger metrics backend supports reading a token from a file:

```yaml
extensions:
  jaeger_storage:
    metric_backends:
      spm_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          token_file_path: /var/run/secrets/prometheus/token
          token_override_from_context: true
```

Mount the token using a Secret or secret provider. Never hardcode tokens directly in YAML, images, or command lines. The file path must exist and the Jaeger process must have read permission.

### Metric Naming Mismatch

Some Prometheus exporter versions append a `_total` suffix to counters or add units to histogram names. Jaeger provides normalization options:

```yaml
metric_backends:
  spm_metrics:
    prometheus:
      endpoint: http://prometheus:9090
      normalize_calls: true
      normalize_duration: true
```

Before enabling, inspect actual metric names. The goal is for Query to locate the exact time series being written, not to alter underlying data.

## 12. Deploying with Docker and Kubernetes

In Docker Compose, Jaeger Query must be able to resolve the Prometheus hostname via Compose network DNS. For example, `http://prometheus:9090` only works if the service is actually named `prometheus` and both containers sit on a network that can communicate.

In Kubernetes, Jaeger Query typically references Prometheus via Service DNS:

```yaml
metric_backends:
  spm_metrics:
    prometheus:
      endpoint: http://prometheus.monitoring.svc.cluster.local:9090
```

Adjust service, namespace, and cluster domain for your environment. NetworkPolicy must allow Query pods to reach the Prometheus Service. If running the SpanMetrics Connector in a separate Collector, Prometheus must also be allowed to scrape the Collector's exporter endpoint.

The UI config JSON can be stored in a ConfigMap and mounted into Query pods. Storage configs, certificates, and tokens should use Secrets or an appropriate secret management mechanism. After changing a ConfigMap, verify pods actually load the new config version; mounting a file does not guarantee the application hot-reloads every setting.

When deploying multiple Query replicas, all replicas must use the same metrics backend name and UI config. When using Prometheus, they should query the same metrics store or the same Prometheus-compatible cluster so users get consistent results.

## 13. Service Performance Monitoring APIs

The Jaeger UI uses an HTTP metrics API to fetch data for Monitor charts. Endpoints typically look like:

```text
/api/metrics/calls
/api/metrics/errors
/api/metrics/latencies
```

The API accepts service, time range, step size, and options such as grouping by operation or quantile. The HTTP JSON API is described by Jaeger SPM documentation as internal for use by the Monitor UI. When building long-lived programmatic integrations, use the gRPC `MetricsQueryService` defined in Jaeger IDL and check the API contract for your exact version.

Do not call internal UI endpoints as a stable public API if documentation does not guarantee compatibility. For integrations, manage versioning, timeouts, access control, and metrics backend error handling.

## 14. Lab: Enabling Monitor with Prometheus

Goal: generate RED metrics from traces and display them in Jaeger Monitor.

**Step 1 — Prepare components.** Start Jaeger v2, Prometheus, and the Collector/pipeline with the SpanMetrics Connector. Use the same Docker network or Kubernetes network so services resolve each other's hostnames.

**Step 2 — Wire the traces pipeline.** Include `spanmetrics` in the traces pipeline's exporters list and the metrics pipeline's receivers list. Keep the trace exporter writing spans to Jaeger storage.

**Step 3 — Open the Prometheus exporter.** Configure the endpoint, e.g., `0.0.0.0:8889`, and add the corresponding scrape target in Prometheus.

**Step 4 — Declare the metric backend.** Under Jaeger `jaeger_storage.metric_backends`, create key `spm_metrics` of type `prometheus` with the Prometheus endpoint.

**Step 5 — Reference in Query.** Set `jaeger_query.storage.metrics: spm_metrics`, while keeping `storage.traces` pointing to the right trace backend.

**Step 6 — Enable UI menu.** Create UI JSON with `monitor.menuEnabled: true`, mount the file, and reference it via `jaeger_query.ui.config_file`.

**Step 7 — Validate and start.** Run `jaeger validate`, check available components, and inspect startup logs.

**Step 8 — Send traces.** Use an instrumented application or trace generator to send spans over OTLP. Produce both successful and failing requests across multiple operations.

**Step 9 — Verify Prometheus.** Confirm the target is UP, and query the calls counter and duration histogram. Confirm the status code label is present.

**Step 10 — Open Monitor.** Select a service, view request rate, error rate, and latency percentiles. Pick an operation showing anomalies and pivot to Search to open corresponding traces.

Expected result: Jaeger receives spans, trace storage stores spans, SpanMetrics Connector generates RED metrics, Prometheus stores time series, and Jaeger Query reads the metrics backend to render Monitor.

### Trying the Elasticsearch/OpenSearch Option

If your system already uses Elasticsearch or OpenSearch, repeat the lab with the direct-query architecture:

1. Declare the same backend in `jaeger_storage.backends` and `jaeger_storage.metric_backends`.
2. Point both `jaeger_query.storage.traces` and `jaeger_query.storage.metrics` to that backend.
3. Omit the SpanMetrics Connector, Prometheus exporter, and metrics pipeline.
4. Keep the UI config enabling Monitor.
5. Send traces and open Monitor.
6. Monitor query latency and Elasticsearch/OpenSearch load while opening charts.

Expected result: Query computes RED metrics directly from trace storage without a separate metrics store.

## 15. Production Readiness Checklist

- [ ] Clearly selected either a PromQL-compatible backend or direct Elasticsearch/OpenSearch querying.
- [ ] Trace storage and metrics storage are clearly separated in configuration.
- [ ] Backend names in `jaeger_query.storage` match keys in `jaeger_storage`.
- [ ] With Prometheus, SpanMetrics Connector is wired to both traces and metrics pipelines.
- [ ] Prometheus scrapes the exporter endpoint, not the internal telemetry port.
- [ ] `jaeger_query.storage.metrics` is configured.
- [ ] UI JSON has `monitor.menuEnabled: true`.
- [ ] Query extension reads the correct UI config file.
- [ ] Instrumentation sets `service.name`, span kind, and status accurately.
- [ ] `status.code` dimension is not excluded if error rate is needed.
- [ ] Operation names and dimensions do not create excessive cardinality.
- [ ] Actual metric names verified in the backend.
- [ ] `metricstore` internal telemetry and query errors verified.
- [ ] Tokens/certificates managed via Secrets or a secret provider.
- [ ] Query latency and metrics/trace storage load are monitored.
- [ ] Monitor tested after rollout and after every Jaeger/Collector upgrade.

## Conclusion

To enable Monitor in Jaeger v2, configure where RED metrics are generated/stored, reference the metrics backend in `jaeger_query.storage.metrics`, and enable `monitor.menuEnabled` in the UI configuration. With Prometheus, the SpanMetrics Connector turns spans into metrics via a separate metrics pipeline; with Elasticsearch/OpenSearch, Jaeger Query can compute metrics directly from trace storage. After configuring, verify the pipeline, time series, metricstore connectivity, and span quality. Monitor reflects only received and processed span data, so sampling, span kind, status, and cardinality all affect the results.

## References

- [Jaeger v2.23 — Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [Jaeger v2.23 — Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger — Service Performance Monitoring Demo](https://github.com/jaegertracing/jaeger/tree/main/docker-compose/monitor)
- [OpenTelemetry Collector Contrib — SpanMetrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
