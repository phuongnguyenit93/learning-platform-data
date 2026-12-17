# Duration Buckets, Units, Metric Names, and Related Configuration Normalization

Jaeger Service Performance Monitoring (SPM), displayed in the Jaeger UI under the **Monitor** tab, aggregates span data into RED metrics: Request rate, Error rate, and Duration. These charts help identify services or operations with high traffic, elevated errors, or rising latency without having to start by searching for a specific trace.

For SPM to display properly, components must align on histogram buckets, time units, metric names, and labels. A setup can ingest traces normally while the Monitor tab remains blank if the Collector emits `calls_total` while Jaeger Query looks for `calls`, or if histograms are emitted in milliseconds while Query expects seconds. Therefore, verify both actual metrics in Prometheus and Jaeger's normalization rules.

## 1. How Does SPM Generate RED Metrics from Traces?

Jaeger SPM aggregates spans into three metric groups:

- **Request:** number of operations observed per time interval.
- **Error:** number of operations with an error status.
- **Duration:** distribution of span durations, from which percentiles such as P50, P75, and P95 are computed.

Jaeger v2.23 supports two architectural approaches:

1. **Pre-computed via SpanMetrics Connector:** Collector receives traces, the connector produces metrics, and an exporter sends metrics to Prometheus or a PromQL-compatible backend. Jaeger Query reads this metrics store to populate Monitor.
2. **Direct Elasticsearch/OpenSearch querying:** Jaeger Query computes RED metrics from traces stored in Elasticsearch or OpenSearch. This approach requires neither the SpanMetrics Connector nor a separate metrics pipeline.

~~~text
Option A: pre-computed

Application --OTLP--> Jaeger/Collector
                         |
                         +--> Trace storage
                         |
                         +--> SpanMetrics Connector
                                   |
                                   v
                             Prometheus exporter
                                   |
                                   v
                             Prometheus storage
                                   |
                                   v
                             Jaeger Query --> Monitor UI

Option B: direct query

Application --OTLP--> Jaeger v2 --> Elasticsearch/OpenSearch
                                      |
                                      v
                                  Jaeger Query
                                      |
                                      v
                                  Monitor UI
~~~

The bucket, unit, and metric-name settings in this lesson apply primarily to Option A. If using Option B, Jaeger Query reads trace storage to compute RED metrics, so configuring the SpanMetrics Connector solely to build SPM histograms is unnecessary. Both options require span data with valid service identity and span kind.

## 2. Duration Histograms and the Meaning of Buckets

The SpanMetrics Connector calculates duration as the difference between span start and end times, then records that observation into a histogram. With an explicit histogram, configuration defines monotonically increasing bucket boundaries.

Example:

~~~yaml
histogram:
  unit: ms
  explicit:
    buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2.5s, 5s]
~~~

Each boundary represents a duration threshold. In Prometheus, a classic histogram exports the series:

- **_bucket:** number of observations with a value less than or equal to the `le` boundary.
- **_count:** total number of recorded observations.
- **_sum:** total sum of durations across all observations.

Prometheus buckets are cumulative. If the `le="100"` bucket has value 900 and the `le="250"` bucket has value 970, that means 900 observations took at most 100 ms and 970 observations took at most 250 ms. There are 70 observations falling in the range greater than 100 ms and at most 250 ms.

Buckets are not fixed percentiles. Prometheus estimates quantiles from the histogram distribution using `histogram_quantile()`. The closer bucket boundaries align with the latency region of interest, the more useful the estimate around that region becomes. Too few buckets produce coarse percentiles; too many buckets increase time series count, storage footprint, and query cost.

## 3. Choosing Buckets Based on SLOs and Actual Behavior

Do not choose buckets merely by copying defaults. Base them on:

- SLOs or latency thresholds users care about.
- Actual distributions from existing traces or metrics.
- Typical latencies of each operation type.
- Dependency timeout, retry, and deadline thresholds.
- Cardinality cost and metrics backend capacity.

For example, an API has a 300 ms SLO. You can place several boundaries around this threshold:

~~~yaml
histogram:
  unit: ms
  explicit:
    buckets:
      - 5ms
      - 10ms
      - 25ms
      - 50ms
      - 100ms
      - 150ms
      - 200ms
      - 250ms
      - 300ms
      - 400ms
      - 500ms
      - 750ms
      - 1s
      - 2s
      - 5s
~~~

The 250 ms, 300 ms, and 400 ms boundaries provide visibility around the SLO. If all buckets cluster in the first few milliseconds while requests routinely take several seconds, the histogram struggles to describe the tail. Conversely, if buckets only span multiple seconds, the difference between 50 ms and 250 ms is blurred.

A shared bucket set can be used across multiple services for consistent comparison. For operation groups with vastly different profiles—such as synchronous APIs and batch jobs—separate configurations or separate metrics pipelines may be needed. Do not change buckets continuously on every deployment, as historical data will have incompatible distribution structures.

The SpanMetrics Connector currently has a default explicit bucket set covering small thresholds from 2 ms to 10 ms, then 50, 100, 200, 400, 800 ms, 1 s, 1.4 s, 2 s, 5 s, 10 s, and 15 s. This is only the default for that connector version; declare buckets explicitly if dashboards and SLOs depend on specific thresholds.

## 4. Duration Units: Milliseconds and Seconds

Units must be consistent across three places:

1. SpanMetrics Connector histogram configuration.
2. Metric names and values written to the backend by the exporter.
3. Metric names queried by Jaeger Query.

The SpanMetrics Connector supports **ms** and **s** for duration histograms. For example, the same 250 ms span can be recorded as:

| Unit configuration | Duration value | Prometheus histogram suffix |
| --- | ---: | --- |
| `ms` | 250 | `duration_milliseconds_bucket` |
| `s` | 0.25 | `duration_seconds_bucket` |

Do not merely change the metric name when switching units. Observation values and bucket boundaries must use the same convention. If a dashboard assumes seconds while actual data is in milliseconds, latency can be off by a factor of 1,000.

In current SpanMetrics Connector documentation, the default duration unit is milliseconds with a deprecation warning that the default will change to seconds in a future release cycle to align with semantic conventions. Therefore, do not rely on another Collector version's default. Explicitly set `histogram.unit: ms` or `histogram.unit: s`, pin your Collector version, and check metric names after upgrading.

For PromQL SPM on Jaeger 2.23, normalization examples in Jaeger documentation map the logical name `duration_bucket` to `duration_milliseconds_bucket`. Thus, configuring `unit: ms` is the option directly compatible with documented examples. If choosing seconds, the metric carries the `duration_seconds_bucket` suffix; verify whether your running Jaeger Query version supports that name or deliberately convert metrics before Jaeger queries them. Do not assume `normalize_duration` automatically rescales time values or supports every unit.

## 5. Metric Names Before and After the Prometheus Exporter

The SpanMetrics Connector emits metrics following the OpenTelemetry model. With the default namespace, the two primary metrics are:

| Purpose | OTel metric name | Typical Prometheus form |
| --- | --- | --- |
| Call count | `traces.span.metrics.calls` | `traces_span_metrics_calls_total` |
| Duration histogram, unit ms | `traces.span.metrics.duration` | `traces_span_metrics_duration_milliseconds_bucket`, `_count`, `_sum` |
| Duration histogram, unit s | `traces.span.metrics.duration` | `traces_span_metrics_duration_seconds_bucket`, `_count`, `_sum` |

Metric names change due to Prometheus exporter conversion rules:

- Dots in namespaces are converted to underscores.
- Counters may be exported with a `_total` suffix.
- Histograms receive a time-unit suffix, e.g., `_milliseconds` or `_seconds`, plus `_bucket`, `_count`, and `_sum` series.

Jaeger SPM queries metrics using the names Jaeger Query expects. Jaeger 2.23 documentation describes the logical names `calls` and `duration_bucket`, whereas the Prometheus exporter may emit `calls_total` and `duration_milliseconds_bucket`. If the two sides do not match, metrics can exist in Prometheus while Jaeger Monitor cannot read them.

## 6. Normalizing Metric Names in the Jaeger Metric Backend

For PromQL-compatible backends, Jaeger allows normalizing metric names in the `metric_backends` configuration. Two important options are:

- **normalize_calls:** handles the difference between the calls metric Jaeger queries and the counter name carrying a `_total` suffix.
- **normalize_duration:** handles differences in duration histogram names and unit suffixes produced by the exporter.

Example Jaeger v2.23 configuration snippet:

~~~yaml
extensions:
  jaeger_storage:
    metric_backends:
      prometheus_metrics:
        prometheus:
          endpoint: http://prometheus:9090
          normalize_calls: true
          normalize_duration: true

  jaeger_query:
    storage:
      traces: primary
      metrics: prometheus_metrics
~~~

`primary` must match the trace backend declared in `jaeger_storage`. `prometheus_metrics` is the logical name of the metrics backend referenced in Jaeger Query. The endpoint must be a Prometheus address reachable by the Jaeger Query process.

The two normalize flags do not alter data inside Prometheus and do not convert time values. In Jaeger 2.23 examples, `normalize_calls` makes Jaeger query for the counter with the `_total` suffix; `normalize_duration` makes Jaeger query the histogram matching `duration_milliseconds_bucket`. After enabling them, still confirm actual metrics exist and labels are compatible. If using a custom namespace, seconds unit, or another exporter, inspect the actual queries Jaeger issues before concluding configuration is valid.

## 7. Collector Configuration Example for the SpanMetrics Connector

The example below uses the component name `spanmetrics` as in the Jaeger 2.23 SPM guide. Some newer OpenTelemetry Collector Contrib releases renamed the component under snake_case convention to `span_metrics`; the old name may still work while deprecated in corresponding versions. Use the exact name registered in your running Collector version and keep it consistent across the connector declaration and pipelines.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889

connectors:
  spanmetrics:
    namespace: traces.span.metrics
    histogram:
      unit: ms
      explicit:
        buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
    dimensions:
      - name: http.request.method
      - name: http.route
    metrics_flush_interval: 15s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]

    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

This is an illustrative snippet for a Jaeger/Collector pipeline whose trace storage exporter is declared separately. `spanmetrics` bridges the traces pipeline and the metrics pipeline: the connector receives spans as an exporter of the traces pipeline and emits metrics as a receiver of the metrics pipeline. Prometheus scrapes the Collector's port `8889`; Jaeger Query connects to Prometheus at endpoint `9090`.

If using the new component name `span_metrics`, update the key simultaneously in `connectors`, the traces pipeline exporter, and the metrics pipeline receiver. Do not rename it in one place while leaving the others referencing the old name.

In a real configuration, ensure `service.name`, `span.name`, `span.kind`, and status codes are emitted consistently. Do not drop the status code dimension if Jaeger needs it to distinguish error spans. In particular, avoid excluding `status.code` from the connector just to trim labels; Jaeger's SPM documentation relies on this label to compute error rate.

## 8. Dimensions, Span Kind, and Cardinality

The SpanMetrics Connector emits common dimensions, typically including:

- `service.name`
- `span.name`
- `span.kind`
- `status.code` (some configs/feature gates use `otel.status_code`)
- `collector.instance.id`

Additional dimensions can be drawn from span attributes or Resource attributes. Only add dimensions with bounded value sets and genuine filtering/grouping needs. Jaeger SPM 2.23 does not support querying these custom dimensions as separate grouping conditions; they may simply be aggregated away in Monitor. Use custom dimensions in other metrics or dashboards if deeper breakdown is required.

| Dimension | Characteristic | Recommendation |
| --- | --- | --- |
| `service.name` | Few values, stable | Keep |
| `span.name` via route template | Bounded operation set | Keep |
| `span.kind` | Small value set | Keep |
| `status.code` | Small value set | Keep for error calculation |
| `http.request.method` | GET, POST, PUT... | Can add |
| `http.route` | Normalized route | Can add if needed |
| `request.id` | Nearly unique per request | Avoid |
| `user.id` | Cardinality can grow very large | Avoid |
| URL containing product ID or query string | Continuously varying values | Normalize route before generating spans/metrics |

Cardinality grows with the product of dimension combinations, not just the number of dimension names. With 100 services, 200 operations, 3 span kinds, 3 status codes, and 10 buckets, time series counts grow quickly. Adding request IDs or raw URLs scales series count with traffic, consuming excessive Prometheus RAM and storage.

HTTP span names should use route templates such as `GET /products/{productId}`, not actual URIs like `GET /products/8f3a...`. When operation names have high cardinality, fix instrumentation or use a transform processor to normalize before the connector. Aggregation cardinality limits are only a secondary safeguard, not a substitute for naming spans according to semantic conventions.

## 9. How Span Kind and Error Status Affect Monitor

Jaeger Monitor typically aggregates services/operations by server span kind to avoid double-counting both client and server sides of a single request. Consequently, a service or operation may appear in Trace Search while missing from Monitor if instrumentation emits only `CLIENT` or `UNSPECIFIED` span kinds.

Verify:

- Ingress HTTP/RPC spans are set to `SERVER`.
- Outgoing HTTP/RPC spans are set to `CLIENT`.
- Status code is recorded for spans with errors.
- Connector preserves the required status code dimension.
- Service and operation names are stable.

If traces show ERROR span status while error metrics stay flat, inspect the status label in metric exposition. Jaeger 2.23 documents the `status_code` label with error value `STATUS_CODE_ERROR`; depending on connector version or feature gate, the label name may differ. Align Jaeger and Collector configurations to your exact versions.

## 10. Histograms and Percentile Queries in Prometheus

When Prometheus receives classic histograms, request rates and percentiles can be calculated. Example using illustrative metric names under the default namespace and millisecond units:

~~~promql
# Request rate by service and operation
sum by (service_name, span_name) (
  rate(traces_span_metrics_calls_total[5m])
)

# Error rate by service and operation
sum by (service_name, span_name) (
  rate(traces_span_metrics_calls_total{status_code="STATUS_CODE_ERROR"}[5m])
)

# P95 duration by service and operation, result in milliseconds
histogram_quantile(
  0.95,
  sum by (le, service_name, span_name) (
    rate(traces_span_metrics_duration_milliseconds_bucket[5m])
  )
)
~~~

Prometheus label names may be normalized from OTel attributes—for example, `service.name` becomes `service_name`, `span.name` becomes `span_name`. Check `/metrics` exposition or Prometheus's label browser to use exact names in queries.

With seconds units, Prometheus may provide `traces_span_metrics_duration_seconds_bucket` and percentile results in seconds. Do not multiply/divide by 1,000 twice. However, Prometheus being able to query seconds metrics does not mean Jaeger 2.23 SPM is configured to read that name; check Jaeger Query logs and normalization rules before relying on it for Monitor. When switching dashboards between milliseconds and seconds, update metric names, chart axes, alert thresholds, and SLO interpretations together.

Histogram percentiles are estimates from buckets. If buckets are too wide around a critical threshold, P95 can jump between two boundaries and fail to show subtle shifts accurately. Choose buckets based on measurement goals, not merely desired smoothness.

## 11. Direct Elasticsearch/OpenSearch Configuration

Jaeger 2.23 also supports computing SPM directly from Elasticsearch or OpenSearch. In this architecture, `jaeger_storage` declares a metrics backend using the same trace backend configuration; `jaeger_query` points both trace storage and metrics storage to that same backend.

Structural example:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      elasticsearch_trace_storage: &es_config
        elasticsearch:
          # endpoint, authentication, TLS, and index settings
          # declared per deployment environment
          ...
    metric_backends:
      elasticsearch_trace_storage: *es_config

  jaeger_query:
    storage:
      traces: elasticsearch_trace_storage
      metrics: elasticsearch_trace_storage
~~~

The example illustrates only the link between the two extensions; the `...` placeholder must be replaced with valid Elasticsearch configuration matching Jaeger 2.23's schema. For OpenSearch, use the `opensearch` component and the same backend reference pattern.

In the direct option, there is no need for the SpanMetrics Connector, Prometheus exporter, or connector-generated duration buckets. If choosing this architecture solely to enable Monitor, do not add a parallel metrics pipeline without a clear operational need. Weigh direct query load on trace storage and backend support capabilities.

## 12. Enabling Monitor and Verifying Connectivity

After configuring the metrics store, enable the Monitor menu in the UI per Jaeger configuration:

~~~text
monitor.menuEnabled=true
~~~

With the Prometheus option, both the Collector exporter and the Prometheus scrape target must work. For example, Collector exposes metrics on port `8889`; Prometheus scrapes this port; Jaeger Query queries Prometheus over an internal endpoint. Do not confuse the metrics port exported by the SpanMetrics Connector with Jaeger's internal telemetry endpoint. Port `8888` can be used for Jaeger internal telemetry and `8889` for connector metrics.

Verify step by step:

1. Applications send spans to the OTLP receiver.
2. Jaeger stores traces successfully.
3. SpanMetrics Connector receives spans and emits `calls` and `duration`.
4. Prometheus scrapes the Collector endpoint and holds the corresponding time series.
5. Jaeger Query connects to the metrics backend.
6. Jaeger UI has Monitor enabled and queries the right service/operation.

Jaeger internal metrics can help verify metrics store queries—for example, `jaeger_metricstore_requests_total` and `jaeger_metricstore_latency_bucket`. Exact metric and label names can vary by version; check the live telemetry endpoint rather than assuming fixed strings.

## 13. Troubleshooting Buckets, Units, and Metric Names

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Prometheus has `calls_total` but Monitor is empty | Jaeger is looking for `calls` | Enable `normalize_calls: true` and verify query |
| Histogram exists but Jaeger cannot read it | `duration_*_bucket` name differs from what Jaeger expects | Enable `normalize_duration: true`; check unit and namespace |
| Latency off by a factor of 1,000 | Collector and dashboard/Jaeger disagree on milliseconds vs. seconds | Check `histogram.unit`, metric suffix, and axis units |
| Missing percentiles or histograms | Connector not wired into metrics pipeline or histogram disabled | Check connector traces exporter and metrics receiver |
| Request rate present but error rate is 0 | Missing status dimension or span status not set to ERROR | Check `status.code`/`otel.status_code` and do not exclude needed labels |
| Service in Trace Search but missing in Monitor | Span kind is not SERVER or is UNSPECIFIED | Check instrumentation and span kind |
| Monitor missing some operations | Operation name has high cardinality or span kind is filtered | Check span name, route template, and span kind |
| Prometheus has no new series | Scraping wrong endpoint, connector receives no spans, or exporter error | Check Collector logs, `/metrics`, and Prometheus targets |
| Jaeger returns errors querying metrics | Wrong endpoint, TLS, auth, or metric store backend | Check `metric_backends`, credentials, network, and Query logs |
| P95 jumps sharply around a threshold | Buckets too coarse in the critical latency region | Add buckets around the SLO and re-evaluate cardinality |

An effective diagnostic workflow:

1. Inspect raw metrics on the Collector endpoint.
2. Inspect time series in Prometheus using the exact names.
3. Confirm `_total`, `_milliseconds_bucket`, or `_seconds_bucket` suffixes.
4. Compare `service_name`, `span_name`, `span_kind`, and `status_code` labels.
5. Check `normalize_calls` and `normalize_duration` on the Jaeger metric backend.
6. Check Jaeger Query logs to see the exact PromQL query it sends.
7. Check `jaeger_metricstore_requests_total` to distinguish successful and failing queries.

Do not change buckets, units, namespaces, and normalizers simultaneously without recording current metrics. Change one piece at a time and re-verify exposition and queries so you know exactly which change resolved the issue.

## 14. Lab Exercise

Deploy Jaeger v2.23 with Collector and Prometheus for a checkout application. Emit spans with Resource `service.name=checkout`, span kind `SERVER`, operations following route templates, OK and ERROR statuses, and varying durations.

Steps:

1. Configure the SpanMetrics Connector with explicit buckets and `histogram.unit: ms`.
2. Wire the connector into the traces pipeline and metrics pipeline; configure the Prometheus scrape endpoint.
3. Verify `calls_total`, `duration_milliseconds_bucket`, `duration_milliseconds_count`, and `duration_milliseconds_sum`.
4. Enable `normalize_calls` and `normalize_duration` on the Jaeger Prometheus metric backend.
5. Enable Monitor and confirm request rate, error rate, and P50/P75/P95 appear.
6. Switch the unit to seconds in a test environment; inspect the new metric names and values. Verify whether Jaeger Query queries the seconds suffix properly; if unsupported in your version, keep SPM in milliseconds or convert metrics before Jaeger reads them.
7. Adjust buckets to place finer boundaries around a 300 ms SLO; compare percentile granularity and time series count.
8. Temporarily remove the status dimension in a lab environment to observe the impact on error rate, then restore the proper configuration.
9. Rename the connector from `spanmetrics` to `span_metrics` if your Collector version requires it, update all pipeline references, and restart to confirm a valid configuration.

Completion criteria: learners can explain cumulative buckets, distinguish milliseconds from seconds, recognize metric names before and after the Prometheus exporter, configure both Jaeger normalizers, and isolate issues when metrics exist in Prometheus while the Monitor tab stays blank.

## 15. References

- [Jaeger v2.23 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/): two SPM architectures, SpanMetrics Connector, metric names, normalizers, and troubleshooting.
- [OpenTelemetry Collector Contrib – Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector): histogram buckets, unit, metric namespace, dimensions, and connector rename.
- [OpenTelemetry Collector Contrib – Service Graph Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector): request, error, and latency metrics for the service graph.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cumulative buckets, count, sum, and quantile estimation.
- [OpenTelemetry – Metrics semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/metrics/): metric naming conventions and units.
