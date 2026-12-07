# Distinguishing OTLP Metrics and Prometheus Format

## Learning objectives

After this lesson, learners can:

- Explain the OTLP Metrics data model and the Prometheus exposition format.
- Distinguish the OTLP protocol from the Prometheus metric sample format.
- Distinguish OTLP's push model from Prometheus's typical pull/scrape model.
- Select the right Collector exporter or receiver for each architecture.
- Explain how Resource attributes, metric attributes, metric names, units, and instrument types map to Prometheus labels/samples.
- Identify differences between Sum, Gauge, Histogram, ExponentialHistogram and Prometheus Counter/Gauge/Histogram/Summary.
- Understand temporality, resets, cardinality, exemplars, and conversion limitations.
- Test a Java/Spring Boot → OTLP → Collector → Prometheus-compatible backend pipeline.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module teaches integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context, then exporting telemetry through a Collector to diagnose cross-service request flows.

When implementing metrics, two terms are frequently used interchangeably: **OTLP metrics** and **Prometheus metrics**. They are related but not synonymous:

- **OTLP Metrics** is the metrics signal in OpenTelemetry, encoded and transmitted via OpenTelemetry Protocol (OTLP), typically over gRPC or HTTP/protobuf.
- **Prometheus exposition format** is a text/OpenMetrics-compatible format that Prometheus can scrape from an HTTP endpoint. It describes metric families and samples following Prometheus conventions.

A Collector can receive OTLP and expose metrics in Prometheus format for Prometheus to scrape. In another architecture, a Collector can send Prometheus Remote Write or forward OTLP to an OTLP-capable backend. Understanding the data models, protocols, and transport directions prevents misconfigured endpoints, wrong temporality, or lost Resource context.

## 1. OTLP Metrics and Prometheus exposition are two different layers

| Criterion | OTLP Metrics | Prometheus exposition format |
|---|---|---|
| Nature | OpenTelemetry metrics signal, transported via OTLP. | Representation of metric families and samples for Prometheus scraping. |
| Data model | `ResourceMetrics`, `ScopeMetrics`, `Metric`, `DataPoint`, `Attributes`, temporality, and exemplars. | Metric family, metric name, labels, sample value, optional timestamp, and optional exemplar depending on format. |
| Encoding | Protobuf over gRPC or HTTP/protobuf. | Text exposition or OpenMetrics; native histograms use dedicated protocol encoding. |
| Common transport direction | SDK pushes to Collector/backend. | Prometheus pulls/scrapes an HTTP endpoint. |
| Context | Resource and instrumentation scope are explicit parts of the data model. | Resource/attributes are usually mapped to labels or target metadata. |
| Temporality | Sum/Histogram carry cumulative or delta temporality. | Counter/Gauge/Histogram follow Prometheus conventions; no equivalent OTLP temporality field per sample. |
| Processed by | OTel SDK, Collector, OTLP backend. | Prometheus server, scrape targets, remote-write receivers, or Prometheus-compatible backends. |

OTLP is a protocol and data model. Prometheus exposition is a representation for scrapers to read. Prometheus can also receive data via Remote Write or an OTLP receiver in supported versions; those paths are not text exposition scrapes.

## 2. OTLP Metrics data model

OTLP Metrics organizes data into multiple hierarchical layers:

```text
ResourceMetrics
  Resource
    service.name = "orders-api"
    service.instance.id = "orders-api-7f8d"
  ScopeMetrics
    Instrumentation Scope
      name = "com.example.orders"
      version = "2.4.0"
    Metric
      name = "app.orders.created"
      unit = "{order}"
      Sum (monotonic, cumulative)
        DataPoint
          attributes = {region="west"}
          start_time = ...
          time = ...
          value = 125
          exemplars = [...]
```

Key components:

- **Resource:** describes the service/process/host/container emitting telemetry.
- **Instrumentation Scope:** describes the library or instrumentation component creating the metric.
- **Metric descriptor:** name, description, unit, and aggregation type.
- **DataPoint:** measured value along with attributes, timestamps, and exemplars.
- **Temporality:** for Sum/Histogram, indicates whether data is cumulative or delta.
- **Monotonicity:** for Sum, indicates whether the sum only increases (or stays flat) or can both increase and decrease.

OTLP keeps these context layers distinct. When converting to Prometheus format, the exporter must decide how Resource and Scope are mapped because Prometheus samples primarily consist of a metric name and labels.

## 3. Prometheus data model and exposition format

Prometheus stores time series identified by a metric name and a set of labels. Each sample holds a numeric value and timestamp. A metric family is typically declared with metadata lines:

```text
# HELP app_orders_created_total Total orders created
# TYPE app_orders_created_total counter
app_orders_created_total{region="west",job="orders-api",instance="orders-api-7f8d"} 125
```

In the exposition format:

- `# HELP` describes the metric.
- `# TYPE` declares the metric family type such as `counter`, `gauge`, `histogram`, or `summary`.
- Sample lines hold the metric name, labels, and value.
- Timestamps may be supplied depending on format/producer.
- Exemplars can attach trace context if supported by the format and pipeline.

Prometheus scrapes the endpoint periodically, parses the response body, and stores samples. One endpoint can return multiple metric families.

### 3.1. Prometheus text format and OpenMetrics

Prometheus text exposition and OpenMetrics are related scrape formats and should not be treated as one single name. Scrapers and exporters negotiate content types via HTTP `Accept`/`Content-Type`. OpenMetrics supports certain metadata and exemplar behaviors that legacy Prometheus text format does not represent the same way. With the OpenTelemetry Collector Prometheus exporter, `enable_open_metrics: true` enables OpenMetrics; under current exporter behavior, exemplars are only exported in OpenMetrics and apply to `Histogram` and monotonic `Sum` (as Counter).

### 3.2. Metric identity in Prometheus

A time series is uniquely identified by its metric name and complete label set. For example:

```text
http_server_requests_total{method="GET",status="200",instance="10.0.1.8:8080"}
http_server_requests_total{method="POST",status="500",instance="10.0.1.8:8080"}
```

Two series can share the same name yet differ in label sets. Adding a new label or letting a label value vary without bounds creates many new series and raises cardinality.

### 3.3. Prometheus labels and OTLP attributes

OTLP `DataPoint` attributes are typically converted into Prometheus labels. Resource attributes may be converted into labels per exporter settings or represented via target/resource metadata. Never assume every Resource attribute automatically becomes a label across all pipelines.

Prometheus also attaches scrape labels such as `job` and `instance` from target configuration. Those are scrape target labels, not automatically identical to OpenTelemetry's `service.name` and `service.instance.id`.

With the Collector Prometheus exporter, the common convention combines `service.namespace` and `service.name` to form `job`, while mapping `service.instance.id` to `instance`. Remaining Resource attributes may appear in `target_info`; to filter by a Resource key, you can join the metric with `target_info`:

```promql
app_orders_created_total
  * on (job, instance) group_left(k8s_namespace_name)
    target_info{k8s_namespace_name="production"}
```

If you frequently query by a specific Resource attribute, consider copying that key to a metric label using `resource_constant_labels` or a `transform` processor. Evaluate cardinality before doing so.

## 4. Push OTLP vs. pull Prometheus scrape

### 4.1. OTLP push path

```mermaid
flowchart LR
    A[Java / Spring Boot OTel SDK]
    B[OTLP gRPC or HTTP]
    C[OpenTelemetry Collector]
    D[OTLP metrics backend]
    A -->|push metrics| B --> C --> D
```

The SDK or Java agent exports metrics periodically to the Collector. The Collector ingests OTLP, runs its pipeline, and sends data to the backend via its exporter. The application needs to know the Collector endpoint, protocol, TLS/authentication, and reader/exporter settings.

### 4.2. Prometheus scrape path

```mermaid
flowchart LR
    A[Java app or OTel Collector]
    B[Prometheus exposition endpoint]
    C[Prometheus server]
    D[PromQL / dashboards]
    A -->|expose HTTP samples| B
    C -->|scrape pull| B
    C --> D
```

The Prometheus server actively polls the endpoint on a scrape interval. The application or Collector must expose an HTTP endpoint in a Prometheus-compatible format. Prometheus does not require the application to push samples to the server in this scrape model.

### 4.3. Systems can combine both

An application can push OTLP to a Collector while a Prometheus scrape endpoint is exposed by the Collector's exporter. In that setup, the application only needs the Collector's OTLP endpoint, and Prometheus only needs the Collector's scrape endpoint.

Avoid enabling multiple collection paths for the same metric into the same Prometheus server without a clear goal. A metric scraped directly from the app and also scraped from the Collector can appear as two separate series with different label sets.

## 5. Common integration architectures

### 5.1. Application → Collector OTLP → Prometheus scrape

This is a common pattern when keeping OpenTelemetry instrumentation while using Prometheus for scraping:

1. The Java SDK/agent pushes OTLP Metrics to the Collector.
2. The Collector ingests OTLP and runs any required processors.
3. The Collector's Prometheus exporter opens an HTTP endpoint on a configured port.
4. Prometheus scrapes that endpoint periodically.

The advantage is that the application does not need its own Prometheus endpoint; the Collector centralizes Resource handling, filtering, batching, and translation.

### 5.2. Application → Collector → Prometheus Remote Write

The Collector can use the `prometheusremotewrite` exporter to push data over Prometheus Remote Write to a compatible endpoint. This is a push model to a remote-write receiver, distinct from Prometheus scrape exposition. Prometheus warns that its built-in remote-write receiver is not a high-performance ingestion path and is not meant to replace scraping; consider it only for appropriate low-volume use cases or use a dedicated remote-write backend.

Remote Write transmits time series over its own protocol—neither OTLP nor text exposition. Confirm that the receiver supports the Remote Write version emitted by the exporter.

### 5.3. Application → Prometheus OTLP receiver

Some Prometheus versions support ingesting OTLP Metrics directly via an OTLP HTTP receiver when enabled with the proper flag/configuration. This path receives OTLP rather than scrape exposition. Check your Prometheus version, endpoint, feature limits, and Resource attribute handling before adopting it.

### 5.4. Application → Direct Prometheus exposition

An application can use a Prometheus client library or the OpenTelemetry Prometheus exporter to expose an endpoint directly. Prometheus scrapes that endpoint directly. If also sending the same metrics via OTLP to a Collector, designate one authoritative path to prevent duplicate ingestion.

## 6. Configuring the Collector: ingest OTLP and expose Prometheus

Minimal pipeline example:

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
    limit_percentage: 75
    spike_limit_percentage: 15
  batch:

exporters:
  prometheus:
    endpoint: 0.0.0.0:9464
    enable_open_metrics: true
    translation_strategy: UnderscoreEscapingWithSuffixes
    resource_constant_labels:
      included:
        - service.version
        - deployment.environment.name

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheus]
```

In this example, the Collector receives OTLP gRPC on `4317` or OTLP HTTP on `4318`, then exposes a Prometheus endpoint on `9464`. `resource_constant_labels.included` picks additional Resource attributes to copy onto metrics as labels. This avoids unconditionally turning all Resource attributes into labels. `enable_open_metrics` enables OpenMetrics output to preserve exemplars per exporter capabilities; `translation_strategy` selects how metric/label names and suffixes are normalized.

In newer Collector releases, `resource_to_telemetry_conversion` was deprecated in favor of `resource_constant_labels`; older versions may have a different schema. This is an illustrative configuration for a Collector distribution including those components. Verify components and schemas against your exact deployed version. In production, add appropriate TLS/authentication, memory limits, queues/retries, and intentional Resource attribute controls.

### 6.1. Prometheus scrape config

```yaml
scrape_configs:
  - job_name: "otel-collector"
    scrape_interval: 15s
    honor_labels: true
    static_configs:
      - targets: ["otel-collector:9464"]
```

Prometheus polls the endpoint exposed by the Collector. `otel-collector` must resolve from Prometheus's network namespace. `honor_labels: true` preserves the `job`/`instance` labels attached by the Collector exporter from each service's Resource; if left at the default `false`, Prometheus can rename colliding labels to `exported_job`/`exported_instance` and overwrite them with scrape target labels. Enable this only after securing trusted scrape sources and clarifying label ownership. In Docker Compose or Kubernetes, use internal service DNS and ports rather than assuming `localhost` points to another container.

### 6.2. Resource attributes and label mapping

In the Collector's Prometheus exporter, `service.name` and `service.namespace` are typically combined into the `job` label; `service.instance.id` maps to `instance`. Other Resource attributes are usually placed in the `target_info` metric or omitted depending on configuration. To copy specific Resource attributes onto every metric as labels, use `resource_constant_labels.included`/`excluded` to select specific keys.

Inspect actual output to see how the exporter normalizes label names, handles keys with dots, and resolves collisions with `DataPoint` attributes. To filter by a Resource attribute in `target_info`, join on `job` and `instance`; for simpler queries, consider selectively copying into metric labels after evaluating cardinality.

Never convert every Resource attribute into a label unconditionally. `service.instance.id` creates per-instance series; pod UIDs, container IDs, or deployment revisions can cause high series churn as workloads rotate.

## 7. Configuring Prometheus Remote Write from the Collector

Separate exporter configuration example:

```yaml
exporters:
  prometheusremotewrite:
    endpoint: http://prometheus:9090/api/v1/write

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheusremotewrite]
```

The Prometheus server must enable its remote-write receiver if ingesting directly, or the target endpoint must be a Remote Write-compatible system. On Prometheus server, the receiver is typically enabled with `--web.enable-remote-write-receiver`; check documentation for your version and protect the endpoint with appropriate network policies/authentication.

Never put an OTLP URL such as `/v1/metrics` into `prometheusremotewrite.endpoint`. They are two different protocols: the OTLP exporter sends OTLP protobuf, while the Remote Write exporter sends requests using the Prometheus Remote Write protocol.

## 8. Prometheus OTLP receiver

If your Prometheus version supports an OTLP receiver, you can send OTLP HTTP metrics directly to the receiver endpoint documented for that release. In versions supporting the standard receiver, the endpoint typically looks like:

```text
http://prometheus:9090/api/v1/otlp/v1/metrics
```

The receiver must be enabled explicitly via `--web.enable-otlp-receiver`. Verify your exact version because features, endpoints, and Resource/temporality handling can differ.

Example enabling the receiver and configuring the Java SDK/agent for OTLP HTTP:

```bash
# Prometheus server
prometheus --web.enable-otlp-receiver

# Java process / OpenTelemetry Java Agent
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus:9090/api/v1/otlp
```

With the signal-specific variable `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`, the SDK appends `/v1/metrics`; therefore the value is the base URL `/api/v1/otlp`, without adding the signal suffix again. The final endpoint will be `/api/v1/otlp/v1/metrics`.

Prometheus notes that its built-in OTLP receiver is not a high-performance ingestion option and does not replace regular scraping. Use it intentionally for suitable, typically lower-volume workloads; for large production pipelines, consider a Collector and an appropriate metrics backend.

This path bypasses the Collector Prometheus exporter in simpler architectures, though a Collector remains valuable when you need enrichment/filtering, routing, retries, authentication, or fan-out to multiple backends. Starting in Prometheus v3.2, there is an option to convert delta temporality to cumulative via the `otlp-deltatocumulative` feature, enabled with `--enable-feature=otlp-deltatocumulative` alongside the OTLP receiver if needed. Example:

```bash
prometheus --web.enable-otlp-receiver --enable-feature=otlp-deltatocumulative
```

Check version documentation before enabling. Earlier versions or other pipelines require handling delta via an appropriate Collector processor before Prometheus receives the data.

## 9. Mapping between OpenTelemetry and Prometheus

When converting OTLP Metrics to Prometheus, the exporter bridges different data models. Not every field has a one-to-one equivalent.

| OpenTelemetry | Prometheus | Notes |
|---|---|---|
| Metric name | Metric family/sample name | Dots/characters may be normalized and unit/type suffixes added. Rules depend on exporter. |
| `DataPoint` attributes | Labels | Each label combination creates a series. |
| Resource attributes | `job`, `instance`, `target_info`, or constant labels | Collector Prometheus exporter has specific rules; other Resource keys need selective configuration to appear as labels on all metrics. |
| Instrumentation Scope | Scope metadata or labels depending on pipeline | May not be fully preserved in the Prometheus sample model. |
| Counter / monotonic Sum | Counter | Requires cumulative semantics matching Prometheus counters. |
| UpDownCounter / non-monotonic Sum | Gauge-like representation | Must not be interpreted as a monotonic counter. |
| Gauge | Gauge | Typically maps to a last-value sample. |
| Histogram | Classic Histogram or native histogram if supported | Bucket/count/sum mapping depends on exporter. |
| ExponentialHistogram | Native histogram or converted | Do not assume all exporters/backends support the same representation. |
| Exemplars | Prometheus exemplars | Requires exporter, scrape path, and backend to preserve exemplars. |
| Start/end timestamps | Sample timestamp/stream handling | Prometheus samples do not carry full OTLP temporality metadata. |

### 9.1. Metric names and units

OTLP metric names can contain dots and separate units. Prometheus metric names typically use letters, digits, underscores, and certain allowed characters per metric naming rules. An exporter may normalize `app.orders.created` to `app_orders_created_total` or add unit/type suffixes.

Do not hard-code translated Prometheus names if the exporter can change translation strategies across versions/configurations. Inspect the actual exposition endpoint and write PromQL using the actual exported names.

For durations, seconds are commonly denoted by the `_seconds` suffix; bytes commonly use `_bytes`. Keep units consistent and never convert values without updating suffixes.

### 9.2. Attribute keys and label names

OTLP attribute keys can include dots, while Prometheus label names allow a narrower character set. Exporters normalize keys, reject them, or transform them depending on configuration. Inspect keys after translation, especially when two distinct keys could collide into the same label name after normalization.

### 9.3. Resource and scrape labels

`service.name` describes the service emitting telemetry; `job` typically describes the scrape job; `instance` typically describes the scraped target. Never automatically substitute these three concepts for one another. Design label mapping so queries can distinguish logical service, service instance, and Collector scrape target.

## 10. Mapping instrument types

### 10.1. Counter and monotonic Sum

An OpenTelemetry `Counter` produces a monotonic `Sum`. A Prometheus Counter likewise represents an increasing cumulative value, except for resets when a process/stream restarts. Prometheus typically uses the `_total` suffix for counter metric names.

Example PromQL:

```promql
rate(app_orders_created_total[5m])
```

`rate()` computes the per-second rate of increase from counter samples and handles resets according to Prometheus rules. If an exporter feeds delta values as if they were a cumulative counter, `rate()` will be wrong. Check temporality and convert before feeding data into Prometheus.

### 10.2. UpDownCounter and non-monotonic Sum

An OpenTelemetry `UpDownCounter` allows values to increase or decrease. In Prometheus, such values usually must be represented as a Gauge because Gauges can go up and down. Do not attach `_total` or apply `rate()` as though it were a monotonic Counter simply because the original instrument name contains "Counter".

Example active requests:

```promql
app_requests_active
```

Current values are queried directly or via `avg_over_time`/`max_over_time` depending on your goal. Pick queries matching state semantics rather than counter rates.

### 10.3. Histogram

An OpenTelemetry `Histogram` carries count, sum, and bucket counts. A Prometheus classic Histogram is typically exposed as multiple series:

```text
app_request_duration_seconds_bucket{le="0.1"} 42
app_request_duration_seconds_bucket{le="0.5"} 91
app_request_duration_seconds_bucket{le="+Inf"} 100
app_request_duration_seconds_sum 18.7
app_request_duration_seconds_count 100
```

Buckets are cumulative across `le` bounds. Percentile queries typically use `histogram_quantile()` combined with `rate()` on bucket counters:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(app_request_duration_seconds_bucket[5m]))
)
```

Verify bucket boundaries, units, temporality, and label dimensions. Misconverted histograms can yield inaccurate percentiles or counts.

### 10.4. ExponentialHistogram and Prometheus native histograms

OpenTelemetry `ExponentialHistogram` structures buckets on an exponential scale, representing distributions with flexible resolution. Prometheus native histograms are a different data representation that can support appropriate conversion, though capability depends on the Collector exporter, Prometheus version, and backend.

The Collector Prometheus exporter can convert OpenTelemetry `ExponentialHistogram` into Prometheus native histograms. To scrape native histograms, Prometheus must be configured to accept native histograms and the scraper must use an appropriate protobuf scrape format. Verify support for your exact version and scrape configuration.

If the pipeline does not support native histograms end-to-end, deliberately convert to classic histograms or another supported representation. Conversion can lose resolution or alter bucket layouts. The Collector Prometheus exporter currently does not export exemplars for native histograms; if trace exemplars are required, check the histogram type and specific export path.

### 10.5. Prometheus Summary is not a direct equivalent of OTel Histogram

A Prometheus Summary can export client-calculated quantiles alongside `_sum` and `_count`. Per-instance quantiles cannot be accurately summed/aggregated into cluster-wide quantiles. OpenTelemetry `Histogram` stores bucket distributions so backends can aggregate them before computing quantiles.

When designing new instrumentation, `Histogram` is usually preferred if you need percentiles aggregatable across instances. Never convert an OTel `Histogram` into a Summary by computing per-process quantiles and adding them together.

## 11. Temporality: cumulative and delta

OTLP `Sum`/`Histogram` can use cumulative or delta temporality. Prometheus Counters and classic Histograms are typically interpreted as cumulative series; Prometheus scrapes have no separate OTLP temporality field stating whether a sample is delta or cumulative.

Therefore, when converting OTLP to Prometheus:

- Monotonic counters need cumulative semantics or a stateful delta-to-cumulative converter.
- Histograms need cumulative buckets/count/sum matching how Prometheus queries them.
- Non-monotonic `UpDownCounter`s must not be turned into monotonic counters.
- Resets must be detected per stream/resource identity.
- Never double-count deltas or ignore gaps during conversion.

Collector exporters/receivers may enforce specific temporality requirements by version. Check component docs and inspect actual values at the endpoint or backend. Never infer from an exporter's name that it automatically converts every temporality.

## 12. Exemplars and trace-metric correlation

OpenTelemetry metrics can attach exemplars containing the trace/span context tied to a measurement. OpenMetrics and certain backends support exemplars so users can jump from a metric spike to the corresponding trace. With the Collector Prometheus exporter, `enable_open_metrics: true` must be enabled; the exporter currently only emits exemplars for `Histogram` and monotonic `Sum` (such as Counter), not every metric type.

To preserve correlation:

1. The SDK must generate exemplars according to configuration and sampling behavior.
2. The Collector/exporter must preserve or convert exemplars; with the Prometheus exporter, enable OpenMetrics and verify supported metric types.
3. The Prometheus scrape path/backend must support ingesting exemplars.
4. The UI must be configured to open traces from the trace ID in the exemplar.

Never put trace IDs into ordinary labels across metric points. Trace IDs change on nearly every request, creating massive cardinality. Exemplars are the proper mechanism when supported by the pipeline.

## 13. Cardinality and cost

OTLP attributes and Prometheus labels can generate many series combinations. Prometheus is especially sensitive to label cardinality because each unique label set creates a separate time series.

Prefer dimensions with bounded value sets:

- `http.request.method`: GET, POST, PUT, DELETE.
- `http.response.status_code`: status groups or codes as needed.
- `http.route`: route templates such as `/orders/{orderId}`.
- `deployment.environment.name`: dev, staging, production.
- `job` (mapped from `service.name` and potentially `service.namespace`): stable service identifier in Prometheus exporter pipelines.

Avoid:

- User IDs, emails, session IDs, or request IDs.
- Full URLs containing dynamic paths/query strings.
- Trace IDs or Span IDs as labels.
- Exception messages, full SQL statements, or unbounded values.
- Pod UIDs/container IDs unless per-instance analysis is genuinely needed.

When enabling Resource-to-label conversion, check series counts after scraping. A single high-cardinality Resource attribute can multiply series across every `DataPoint` attribute set.

## 14. PromQL and querying after conversion

Once Prometheus scrapes successfully, query using the post-translation metric names and labels. Example:

```promql
# Total order creation rate by service
sum by (job) (rate(app_orders_created_total[5m]))

# Active requests by service
sum by (job) (app_requests_active)

# Error request rate by route
sum by (job, http_route) (
  rate(http_server_requests_total{status=~"5.."}[5m])
)
```

Metric/label names in these examples are hypothetical post-translation names. Before writing PromQL, inspect `/metrics` or Prometheus Targets/Graph to verify actual names and labels. Never copy pre-migration queries if an exporter changed metric naming or Resource mapping.

## 15. Testing the pipeline

### 15.1. Check OTLP ingestion

Send a metric with a fixed name, unit, Resource, and attributes from a Java test app to the Collector. Confirm the Collector receives the expected `ResourceMetrics`/`ScopeMetrics` and metric type. When configuring the SDK manually, you can verify first using an in-memory metric reader/exporter.

### 15.2. Check Prometheus exposition

Inspect the Collector exporter endpoint, for example:

```bash
curl -s http://localhost:9464/metrics
```

Verify:

- Metric family and `# TYPE` are correct.
- Metric name and unit suffix are correct.
- Labels contain the desired dimensions.
- Resource attributes are mapped as configured.
- No sensitive or high-cardinality labels exist.
- Counters/Histograms have appropriate cumulative values.

### 15.3. Check Prometheus scrape

- Open Prometheus Targets and confirm the `otel-collector` target is `UP`.
- Check scrape errors, scrape duration, and sample counts.
- Query exposed metrics with PromQL.
- Confirm series carry the desired service/environment labels.
- Verify no duplicates exist from scraping both the app and the Collector.

### 15.4. Check Remote Write or OTLP receiver

If using Remote Write, verify the receiver endpoint, protocol version, authentication, and metric labels. If using the Prometheus OTLP receiver, confirm the receiver is enabled, the endpoint is right, and OTLP data converts into Prometheus series as expected.

### 15.5. Check resets, temporality, and histograms

Trigger a process restart to verify counter reset handling. Run multiple collection cycles to confirm cumulative/delta handling. For histograms, check bucket counts, sum, count, and percentile queries. For exemplars, confirm trace IDs survive through the exporter and backend.

## 16. Common errors and resolutions

| Symptom | Possible cause | Resolution |
|---|---|---|
| Prometheus target DOWN | Collector exporter not bound to right interface/port or DNS/network error. | Check Collector logs, endpoint, and scrape target. |
| `/metrics` missing app metrics | OTLP receiver/pipeline not receiving data or exporter missing from pipeline. | Check SDK endpoint, Collector receiver, and service pipeline. |
| Metric name differs from OTel name | Exporter normalizes dots, appends unit/type suffixes, or uses a different translation strategy. | Inspect actual exposition output and update PromQL. |
| Missing service identity | Missing `service.name`/`service.instance.id`, or `job`/`instance` relabeled during scrape. | Check Resource, `resource_constant_labels`, `target_info`, and `honor_labels`. |
| Two series for the same metric | Scraping both app and Collector or differing Resource/target labels. | Pick one primary ingest path and standardize labels. |
| Wrong/negative counter rate | Delta treated as cumulative, missed reset, or mixed series. | Check temporality, start time, and stream identity. |
| Wrong histogram percentiles | Misconverted buckets/units/temporality. | Inspect `_bucket`, `_sum`, `_count`, and query. |
| ExponentialHistogram loses resolution | Exporter/backend lacks native histogram support or falls back to classic buckets. | Verify support and conversion config. |
| Cardinality spike | Dynamic attribute turned into Prometheus label. | Cap dimensions, remove dynamic IDs/URLs, and inspect Resource labels. |
| Missing exemplars | SDK not generating exemplars or exporter/backend dropping them. | Check sampling, exporter, scrape format, and backend support. |
| Remote Write rejected | Receiver disabled, wrong URL, or incompatible protocol version. | Check endpoint and receiver capabilities. |

## 17. Architecture selection workflow

1. **Identify instrumentation source.** Java agent, Spring Boot starter, or manual SDK.
2. **Choose internal data model.** Use the OpenTelemetry Metrics API/SDK to preserve Resource, Scope, attributes, and the OTLP pipeline.
3. **Identify backend ingestion.** Whether the backend ingests OTLP, Prometheus scrape, Remote Write, or an OTLP receiver.
4. **Choose conversion path.** Collector Prometheus exporter, Remote Write exporter, or direct OTLP receiver.
5. **Verify temporality.** Counters/Histograms must have semantics compatible with Prometheus.
6. **Design Resource/labels.** Decide which Resource attributes become labels and control collisions/cardinality.
7. **Check histograms/exemplars.** Confirm format and backend support before relying on percentiles or trace linking.
8. **Write PromQL against actual schema.** Check the endpoint and metric names after translation.
9. **Test resets/duplicates/gaps.** Ensure metrics are neither double-counted nor lost on restart.
10. **Monitor operations.** Track scrape health, exporter failures, queues, sample counts, and series cardinality.

## 18. Common misconceptions

- **OTLP metrics is Prometheus format.** OTLP is a protocol/data model; Prometheus exposition is a scrape format.
- **Prometheus can only ingest via scrape.** Prometheus-compatible systems can also ingest via Remote Write or OTLP in supported versions.
- **The Collector Prometheus exporter pushes data to Prometheus.** This exporter exposes an endpoint for Prometheus to pull/scrape.
- **Remote Write is OTLP HTTP.** They are separate protocols with different endpoints and encodings.
- **Every OTel attribute automatically becomes a Prometheus label.** Mapping depends on exporter/configuration and Resource conversion.
- **`service.name` is identical to `job`, and `service.instance.id` is identical to `instance`.** They carry distinct meanings and require explicit mapping.
- **Every OTel Sum is a Prometheus Counter.** `UpDownCounter` is non-monotonic and usually must be represented as a Gauge.
- **Prometheus Summary equals OTel Histogram.** Summary quantiles cannot be aggregated like histogram buckets.
- **ExponentialHistogram always becomes a native histogram.** Both the exporter and backend must support it.
- **Trace ID should be a label.** Use exemplars to link metrics with traces when the pipeline supports them.

## 19. Self-assessment checklist

- [ ] I can distinguish OTLP Metrics from Prometheus exposition format.
- [ ] I can describe `ResourceMetrics`, `ScopeMetrics`, `Metric`, and `DataPoint`.
- [ ] I can explain OTLP push vs. Prometheus pull scrape.
- [ ] I know the Collector Prometheus exporter exposes an endpoint to be scraped.
- [ ] I can distinguish Prometheus Remote Write from OTLP.
- [ ] I understand how Resource attributes and DataPoint attributes map to labels.
- [ ] I can distinguish monotonic `Sum`, non-monotonic `Sum`, and `Gauge`.
- [ ] I understand how `Histogram`, `ExponentialHistogram`, and `Summary` differ.
- [ ] I verify temporality, resets, buckets, and exemplars.
- [ ] I control label cardinality and do not use trace IDs as labels.
- [ ] I test endpoints, Prometheus Targets, PromQL, and duplicate ingestion.

## Conclusion

OTLP Metrics is OpenTelemetry's data model and protocol, preserving Resource, instrumentation scope, attributes, aggregation, temporality, and exemplars. Prometheus exposition is a metric family/sample format for Prometheus scraping; Prometheus also offers other ingest paths such as Remote Write or an OTLP receiver depending on version. The Collector often acts as the bridge: receiving OTLP from Java/Spring Boot and then exposing a Prometheus endpoint, sending Remote Write, or exporting OTLP to a backend. During conversion, check names/units, label mapping, Resource, Counter/UpDownCounter, Histogram, temporality, and cardinality. Verify actual output and write queries against the post-translation schema; never assume the two data models map one-to-one.
