# Pre-computing Metrics with the spanmetrics Connector and a PromQL-Compatible Store

Traces show which spans a request traversed and how long each operation took. Metrics help track continuous trends: request rate, error rate, and latency distributions by service or operation. With Jaeger v2, you can generate metrics from traces using the OpenTelemetry Collector's `spanmetrics` connector, then send those metrics to a Prometheus-compatible store for querying with PromQL.

This connector transforms span information into aggregated metrics across selected dimensions. The model is commonly known as RED metrics:

- **Rate:** number of calls or spans observed per unit of time.
- **Errors:** number or percentage of spans with an error status.
- **Duration:** distribution of span durations, typically stored as a histogram.

Metrics generated from spans help connect continuous monitoring with detailed investigation. Dashboards can detect a service experiencing rising latency or error rate; operators then open corresponding traces in Jaeger to inspect dependencies and slow spans. Remember that metrics reflect the spans the connector actually receives. Sampling, filtering, and ingest errors upstream of the connector can all cause figures to be incomplete or skewed.

## 1. Architecture from Spans to PromQL

The `spanmetrics` connector acts as a bridge between the traces pipeline and the metrics pipeline. In the trace pipeline, the connector is referenced as an exporter. In the metrics pipeline, the same connector is referenced as a receiver. The connector aggregates spans into metrics and forwards those metrics to the metrics exporter.

~~~text
OpenTelemetry Application
          |
          | OTLP traces
          v
Jaeger v2 / Collector pipeline
          |
          +------------------------------+
          |                              |
          v                              v
Jaeger storage exporter          spanmetrics connector
          |                              |
          v                              | metrics
    Trace storage                        v
          |                       Metrics pipeline
          v                              |
    Jaeger Query                         v
          |                       Prometheus exporter
          v                              |
       Jaeger UI                         v
                                  Prometheus scrape
                                         |
                                         v
                                Prometheus-compatible
                                   metrics storage
                                         |
                                         v
                                    PromQL
~~~

Jaeger stores traces for querying individual requests. The Prometheus-compatible backend stores metric time series for charting, rate calculation, and alerting. These are two complementary data types; the `spanmetrics` connector does not turn Prometheus into trace storage and does not replace Jaeger Query.

In the scrape model, the Collector opens a Prometheus exposition endpoint and Prometheus actively scrapes that endpoint. In the push model, an exporter such as Prometheus Remote Write can send metrics to a remote-write-compatible backend. Choose an approach based on architecture, security, and backend capabilities.

## 2. What Metrics Does the spanmetrics Connector Generate?

The `spanmetrics` connector aggregates spans into several common metric types:

| Logical metric | Metric type | Purpose |
|---|---|---|
| Calls | Counter | Counts observed spans/calls |
| Duration | Histogram | Distribution of span durations |
| Events | Optional counter | Counts events on spans if enabled in configuration |

The calls metric supports calculating request rates and operation counts. When combined with the span status dimension, error span counts and error rates can be computed. The duration histogram supports calculating quantiles such as p50, p95, or p99, and comparing latency by service, operation, span kind, or additional attributes.

Default dimensions typically center on service identity, span name, span kind, and status. Depending on the connector version, metric names, duration units, labels, and default dimensions may vary. Always check the actual metrics endpoint and component schema in the running Jaeger v2 image before writing dashboards.

### Why Use Histograms?

A histogram maintains buckets counting observations whose duration is less than or equal to each threshold, along with total observation count and total duration. PromQL can use `histogram_quantile()` to estimate percentiles from buckets.

Histograms are well-suited for latency because averages can hide tail latency. For example, most requests may complete in 30 ms while a small percentage take several seconds. p95/p99 helps surface that slow subset.

## 3. Configuring the spanmetrics Connector

The following example illustrates configuring the connector, Prometheus exporter, and the two traces/metrics pipelines. Memory storage is used to keep the example simple; real environments must replace it with a persistent trace backend supported by Jaeger v2.

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local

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
    spike_limit_mib: 256
  batch:
    send_batch_size: 1024
    timeout: 1s

connectors:
  spanmetrics:
    namespace: traces_span_metrics
    metrics_flush_interval: 15s
    histogram:
      explicit:
        buckets:
          - 5ms
          - 10ms
          - 25ms
          - 50ms
          - 100ms
          - 250ms
          - 500ms
          - 1s
          - 2.5s
          - 5s
    dimensions:
      - name: http.request.method
      - name: http.response.status_code
    exemplars:
      enabled: true

exporters:
  jaeger_storage_exporter:
    trace_storage: local
  prometheus:
    endpoint: 0.0.0.0:8889
    namespace: traces_span_metrics

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

Data flow:

1. The OTLP receiver accepts spans from SDKs or agents.
2. The trace pipeline processes data with `memory_limiter` and `batch`.
3. The Jaeger storage exporter writes traces to the backend.
4. The `spanmetrics` connector aggregates spans into calls, duration, and enabled metrics.
5. The metrics pipeline receives metrics from the connector.
6. The Prometheus exporter publishes metrics on port 8889.
7. Prometheus scrapes that endpoint and stores time series for PromQL queries.

This is an example of how to wire the two pipelines, not a complete production configuration. The Jaeger v2 image must include the `spanmetrics` connector and Prometheus exporter. Not every Jaeger distribution bundles the exact same set of OpenTelemetry Collector components. Check the component list and schema for your exact image/tag/digest. Connector configuration fields can also change across releases.

If the backend uses Prometheus Remote Write, replace the scrape exporter with an appropriate remote-write exporter and configure endpoint, TLS, authentication, and queue/retry settings according to the component documentation. Do not declare both export styles unless there is a clear requirement.

## 4. Inspecting the Metrics Endpoint Before Configuring Dashboards

After starting the Collector, verify the metrics endpoint is listening and reachable by Prometheus:

~~~text
http://<collector-service>:8889/metrics
~~~

In the output, look for metrics belonging to the configured namespace. With the Prometheus exporter, metric names may be normalized from OTLP names; dots are typically converted to underscores and counters/histograms receive suffixes according to Prometheus conventions.

Common example names when using the `traces_span_metrics` namespace might look like:

~~~text
traces_span_metrics_calls_total
traces_span_metrics_duration_milliseconds_bucket
traces_span_metrics_duration_milliseconds_sum
traces_span_metrics_duration_milliseconds_count
~~~

These are illustrative names. Actual names depend on connector version, unit, namespace, and exporter conversion rules. Before writing PromQL, confirm:

- Exact metric names.
- Label names and label values.
- Duration unit.
- Whether the metric type is counter, histogram, or gauge.
- Whether metrics appear after sending sample traces.

If the endpoint has no metrics, check whether the component is compiled into the image, whether the connector is declared and wired into the traces pipeline, whether the metrics pipeline references the connector, and whether spans are actually reaching the connector.

## 5. Configuring Prometheus Scraping

With the Prometheus scrape model, configure a scrape job pointing to the Prometheus exporter endpoint:

~~~yaml
scrape_configs:
  - job_name: jaeger-spanmetrics
    scrape_interval: 15s
    static_configs:
      - targets:
          - jaeger-collector.monitoring.svc.cluster.local:8889
~~~

The DNS name is an example for a Kubernetes Service. In other environments, use an address and port reachable from Prometheus. If the Collector runs multiple replicas, scrape all endpoints or use an appropriate discovery mechanism so no replica's metrics are missed.

If using Prometheus Operator, you can declare a ServiceMonitor or PodMonitor instead of `static_configs`. In that case, the Service's selector, namespace, port name, and labels must match the monitor resource. Verify the Prometheus target is in the UP state and metrics receive fresh samples.

The scrape interval should align with the connector's `metrics_flush_interval`. If the connector flushes every 15 seconds while Prometheus scrapes every 60 seconds, metrics can still be collected, but visibility latency increases and intermediate flushes are not observed as separate samples. Set both intervals deliberately and verify end-to-end delay.

## 6. PromQL Examples for RED Metrics

The queries below assume metric names have been verified against the namespace and exporter example above. Labels may be renamed or have different values across versions; adjust queries based on the actual `/metrics` output.

### Request Rate by Service

~~~promql
sum by (service_name) (
  rate(traces_span_metrics_calls_total[5m])
)
~~~

`rate()` calculates the per-second average rate of counter increase over a 5-minute window. The result approximates spans per second per service. The calls metric is generated from spans, so determine which span kind is being counted; if both CLIENT and SERVER are recorded, the same distributed operation may produce multiple spans.

### Error Rate by Service

~~~promql
sum by (service_name) (
  rate(traces_span_metrics_calls_total{status_code="Error"}[5m])
)
/
sum by (service_name) (
  rate(traces_span_metrics_calls_total[5m])
)
~~~

This query illustrates the ratio of spans with Error status to total spans. Verify the actual status label and its value on the metrics endpoint; some versions may use a different label name or value. Multiply the result by 100 to display percentages.

When total rate is 0, division may yield an unhelpful result. Dashboards can use `clamp_min()` or conditionals to avoid displaying NaN/Inf, but preserve the "no data" meaning rather than automatically showing 0% errors.

### p95 Duration by Service

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(traces_span_metrics_duration_milliseconds_bucket[5m])
  )
)
~~~

If the histogram metric uses milliseconds as in the example name, the result is also in milliseconds. If the connector/exporter publishes a different unit, update thresholds and dashboard labels accordingly. When computing quantiles, preserve the `le` label so Prometheus knows bucket boundaries.

### p99 by Operation

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service_name, span_name) (
    rate(traces_span_metrics_duration_milliseconds_bucket[5m])
  )
)
~~~

Querying by `span_name` helps locate operations with high tail latency. Do not add too many arbitrary dimensions because each label combination creates a separate time series.

### Total Spans in a Window

~~~promql
sum by (service_name) (
  increase(traces_span_metrics_calls_total[1h])
)
~~~

`increase()` estimates the counter increase over one hour, accounting for counter resets. The result does not necessarily equal the number of user HTTP requests because spans can represent multiple operation kinds, including CLIENT, SERVER, INTERNAL, producer, and consumer.

## 7. Choosing Histogram Buckets by Workload

Histogram buckets determine percentile resolution. If all buckets are lower than actual latencies, p95 may cap at the highest finite bucket or become difficult to interpret. If buckets are too wide, dashboards cannot distinguish nearby latency levels.

Example bucket choices:

| Workload type | Bucket range to consider |
|---|---|
| Cache or very fast internal service | A few ms to a few hundred ms |
| Synchronous API | A few ms to a few seconds |
| Database or RPC with long tail latency | A few ms to many seconds |
| Batch/background job | A few seconds to several minutes, depending on the task |

Choose buckets based on SLOs and actual distributions. If an API SLO is p95 under 300 ms, include fine-grained buckets around 100–500 ms. If the system runs jobs lasting several minutes, buckets ending at 5 seconds are unsuitable.

Histogram buckets affect time series count and quantile accuracy. Changing buckets across collector replicas or across deployments can make data hard to aggregate. Roll out configuration uniformly and review dashboards after changes.

## 8. Cardinality: Limiting Dimensions Deliberately

Each dimension added to a metric creates additional label combinations. If a dimension has nearly unique values per request, the number of time series can explode rapidly.

Dimensions to consider:

- `service.name`: usually has moderate cardinality if service names are stable.
- `span.name`: useful for operations, but avoid names containing dynamic IDs.
- `span.kind`: small value set.
- `status.code`: small value set.
- `http.request.method`: usually small value set.
- `http.response.status_code`: bounded value set.
- `deployment.environment.name`: useful for distinguishing environments.

Dimensions to avoid:

- `trace_id` or `span_id`.
- `user_id`, `session_id`, `order_id`, or `request_id`.
- Full URLs with dynamic path parameters or query strings.
- Raw SQL statements.
- Client IPs or arbitrary high-volume values.
- Exception messages or request bodies.

Do not put trace IDs into Prometheus labels. Trace IDs have extremely high cardinality; doing so can drive RAM, disk, index, and query costs high enough to destabilize the metrics backend. Use exemplars or log/trace links to connect metrics to specific traces.

Monitor series count, label combinations, Collector memory, and metrics backend storage after adding dimensions. If cardinality spikes, identify which dimension generates dynamic values and remove or normalize it.

## 9. Exemplars: Linking Metrics to Traces

An exemplar is a reference sample attached to a metric data point, typically containing a trace ID and span ID. When the metrics backend, scraper, and dashboard UI support exemplars, operators can select a p95 point or bucket carrying an exemplar and open the corresponding trace in Jaeger.

Investigation flow:

1. The dashboard shows rising p95 or an abnormal error rate.
2. The operator selects an exemplar in that time range.
3. The UI reads the trace ID/span ID from the exemplar.
4. A link opens Jaeger to the corresponding trace ID.
5. The operator inspects spans, dependencies, events, and status to find the root cause.

Exemplars do not replace metrics and do not store entire traces. They are links to a concrete example. Using them requires enabling exemplars in the connector/exporter and backend support for storing/displaying them. Being Prometheus-compatible does not guarantee every product or version has identical exemplar capabilities; verify backend and dashboard support.

## 10. How Does Sampling Affect Span Metrics?

The `spanmetrics` connector only counts spans it receives. If SDK head sampling drops traces before sending, the connector cannot count calls or durations for those traces. If Collector tail sampling or filtering runs before the `spanmetrics` connector, metrics also reflect only the spans remaining after processing.

This affects interpretation:

- Request rate from `spanmetrics` can be lower than actual traffic if sampling is active.
- Error rate can be skewed if sampling does not retain error traces at the same probability as normal traces.
- p95/p99 may not represent the entire workload if the sampler prioritizes or drops certain trace groups.
- Filtering health checks or internal spans changes the definition of "request" being counted.

If you need RED metrics representing all requests, place the `spanmetrics` connector on a data path receiving all spans before sampling/filtering drops them, or create a separate metrics branch. If you want metrics to mirror the exact trace set retained in Jaeger, place the connector after the corresponding sampling policy. Document clearly whether metrics represent all traffic or only sampled traces.

When creating a separate branch, a receiver can be referenced in multiple pipelines. Evaluate the extra CPU/memory load, processor ordering, and redaction policies. Do not assume a connector at the end of a pipeline after tail sampling represents all traffic.

## 11. Separating Metric Generation from Trace Storage

A deployment may need to store permitted traces in Jaeger while generating metrics before a filtering or sampling step. You can split into two pipelines:

~~~yaml
service:
  pipelines:
    traces/jaeger:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
    traces/metrics:
      receivers: [otlp]
      processors: [memory_limiter/metrics]
      exporters: [spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

The snippet above only illustrates the idea of separating metrics and storage paths. You must declare separate processor instances, connectors, and full exporters; verify shared receivers and semantics for your Collector version. Both pipelines receive the same OTLP input, so each span is processed twice across the two branches. Evaluate capacity and ensure both branches apply appropriate data protection policies.

Do not split into two pipelines merely to work around a configuration issue without understanding the data flow. Splitting branches needs a clear measurement goal: all-traffic metrics, post-filter metrics, or metrics for stored traces. Document that definition in dashboards and runbooks.

## 12. Metrics Do Not Replace Traces

Spanmetrics produces aggregated statistics; it does not preserve full parent-child relationships, events, links, and per-request attributes. PromQL can point out a service or operation with rising latency, but it cannot fully explain why.

| Question | Appropriate source |
|---|---|
| How much did request rate increase? | Calls counter and PromQL |
| What is the error rate by service? | Calls grouped by status dimension |
| What are p95/p99 durations? | Histogram and `histogram_quantile` |
| Which dependencies did a specific request call? | Trace in Jaeger |
| Which span recorded the exception? | Trace span events/status |
| Parent-child relationships or async links? | Trace context and span graph |
| Service CPU/memory? | Host/container/application metrics |

Metrics provide trends and alerting; traces provide per-request investigation. Combining both sources enables faster detection and deeper isolation.

## 13. Diagnosing Missing Metrics

If Prometheus has no `spanmetrics` metrics, trace the path step by step:

1. **Application:** Is the SDK creating and exporting spans? Is the OTLP endpoint correct?
2. **Receiver:** Is Jaeger v2 receiving spans? Are there protocol, TLS, or request-size errors?
3. **Trace pipeline:** Is the connector referenced in the traces pipeline's exporters?
4. **Connector:** Is the component compiled into the image and is the configuration parsed without error?
5. **Metrics pipeline:** Is the connector referenced in the metrics pipeline's receivers?
6. **Prometheus exporter:** Is the endpoint bound to the right address/port and returning metrics?
7. **Scrape:** Is the target UP, with zero scrape errors and fresh samples?
8. **Query:** Do metric names, labels, and PromQL match actual data?

If traces appear in Jaeger while metrics are missing, focus on the connector and metrics pipeline. If metrics appear on the endpoint but not in Prometheus, check the scrape target and network. If Prometheus has metrics while queries return empty, check metric names, labels, time range, and the counter rate window.

## 14. Diagnosing Incorrect or Abnormal Numbers

| Symptom | Possible cause | How to check |
|---|---|---|
| Calls lower than request count | SDK sampling, filters, span kind, or metric counts only a subset of spans | Confirm sampling and metric definition |
| Calls higher than request count | One request creates multiple spans; both CLIENT and SERVER are counted | Group by `span.kind` and service |
| Error rate always 0 | Status not recorded or wrong label value | Inspect `status.code` dimension on the endpoint |
| p95 unchanged despite slow traces | Unsuitable buckets, slow scrape/flush, or biased sampling | Check histogram buckets, flush interval, and sampling |
| p95 always hits highest bucket | Latency exceeds the last bucket | Add higher buckets aligned with SLO |
| Series count spikes | High-cardinality dimension or dynamic label | Inspect label values and remove dynamic IDs |
| Metrics lost after restart | Collector keeps aggregation state in memory | Check flush and scrape behavior; do not treat connector as a persistent queue |
| Exemplars have no links | Backend/dashboard unsupported or not enabled | Check connector, exporter, and metrics backend |
| One replica has metrics, another does not | Inconsistent config/image or scrape discovery | Compare image digests, config hashes, and targets |

Metrics derived from spans may be flushed periodically. When the Collector restarts, aggregation state held in memory can be lost before the next flush. Prometheus scrapes can also miss an endpoint if a pod is replaced or discovery has not updated. Monitor replicas, flush intervals, and scrape targets to distinguish transient metric loss from ingest failures.

## 15. Alerting Based on PromQL

Example alert for p95 exceeding 500 ms over 10 minutes:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(traces_span_metrics_duration_milliseconds_bucket[5m])
  )
) > 500
~~~

Example alert for error ratio exceeding 2%:

~~~promql
(
  sum by (service_name) (
    rate(traces_span_metrics_calls_total{status_code="Error"}[5m])
  )
  /
  sum by (service_name) (
    rate(traces_span_metrics_calls_total[5m])
  )
) > 0.02
~~~

These are illustrative query conditions; real alert rules need `for` durations, no-data handling, environment labels, SLO-based thresholds, and verified backend metric/label names. Do not alert on sampled metrics as if they were exact error ratios when the sampling policy may bias by status.

To avoid noisy alerts, you can require a minimum span count within the window:

~~~promql
sum by (service_name) (
  increase(traces_span_metrics_calls_total[5m])
) > 100
~~~

The threshold of 100 is only an example. Choose a threshold suited to normal traffic and service characteristics. For low-traffic services, use a longer window or different condition instead of disabling alerts completely.

## 16. Operating in Kubernetes

In Kubernetes, Prometheus must be able to reach the exporter endpoint on collector pods or Services. Check:

- The Collector Service exposes the correct metrics port, e.g., 8889.
- Prometheus target discovery covers all replicas that need to be scraped.
- NetworkPolicy allows Prometheus to reach the collector metrics endpoint.
- The endpoint is exposed only on the required monitoring network, not exposed publicly without reason.
- ConfigMaps and image digests are identical across replicas.
- Resource requests/limits account for both trace processing and metric aggregation.
- Readiness reflects that the process has started the connector and exporter.
- The scrape interval is compatible with the metrics flush interval.

Example internal metrics Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-spanmetrics
  labels:
    app: jaeger
spec:
  selector:
    app: jaeger
  ports:
    - name: metrics
      port: 8889
      targetPort: 8889
      protocol: TCP
~~~

Selectors and labels must match actual pods. If using a shared Service across multiple replicas, Prometheus may scrape only one endpoint per resolve depending on discovery; to collect from every replica, use a PodMonitor/ServiceMonitor or appropriate discovery. Avoid scraping a single load-balanced ClusterIP if the goal is collecting per-replica metrics from each collector.

## 17. Deployment Checklist

Before moving `spanmetrics` to production:

- Jaeger v2 image/build contains the `spanmetrics` connector and required exporter.
- Trace pipeline references the connector in its exporters list.
- Metrics pipeline references the connector in its receivers list.
- Metric definitions clarified: calls, duration, events, and span kinds counted.
- Histogram buckets match SLOs and workloads.
- Dimensions are bounded; no trace ID, user ID, or request ID as labels.
- Sampling/filtering is positioned in alignment with measurement goals.
- Prometheus exporter endpoint is reachable and scrape target is UP.
- PromQL uses the exact observed metric names, labels, and duration units.
- Exemplars are enabled and supported if linking metrics to Jaeger traces is needed.
- Collector memory, flush interval, and Prometheus scrape interval are monitored.
- Dashboards document whether metrics reflect all spans or only sampled/filtered spans.
- Alerts have appropriate thresholds, evaluation windows, and no-data handling.

## 18. Conclusion

The `spanmetrics` connector converts spans into RED metrics to track calls, errors, and duration with PromQL. In Jaeger v2, the connector is wired as an exporter of the traces pipeline and a receiver of the metrics pipeline. A Prometheus exporter can expose metrics for Prometheus to scrape; a suitable remote-write exporter can push metrics to another compatible backend.

Metric reliability depends on connector placement in the pipeline, sampling, filtering, dimensions, and histogram buckets. Verify metric names/labels on the actual endpoint, control cardinality, and state clearly whether figures represent all traffic or only retained spans. Use metrics for trend detection and alerting, then open traces in Jaeger to understand specific requests, dependencies, and causes of latency or errors.
