# Time Series Volume and Controlling Attribute Value Diversity

Cardinality is the number of distinct values an attribute can take. In an observability system, cardinality most noticeably affects the number of time series created in the metrics system. When multiple attributes are combined as metric labels, each value combination can produce a separate series. Labels such as request ID, user ID, full URL, or trace ID cause combinations to grow very rapidly, consuming Prometheus memory, increasing storage costs, and slowing down queries.

With Jaeger v2, two concerns must be distinguished. Span attributes are stored alongside traces to investigate individual requests; they do not automatically turn into a time series. They only increase metrics cardinality when a pipeline such as the OpenTelemetry Collector `spanmetrics` or `servicegraph` connector uses them as dimensions/labels. Attributes can still increase trace size and storage index/search costs depending on the backend, but that is a different cost than the number of time series in Prometheus.

This lesson explains how to calculate cardinality, how to identify high-diversity attributes, how to design dimensions for span-derived metrics, how to control data before exporting, and how to monitor impact in Prometheus/Grafana. The goal is to preserve trace analysis capabilities in Jaeger without creating a metric series per request or per user.

## 1. What Are Cardinality and Time Series?

A time series in Prometheus is uniquely identified by its metric name and its complete set of labels. Two samples sharing the same metric name but differing in at least one label value belong to two distinct time series.

Example:

~~~text
http_server_requests_total{
  service_name="checkout-api",
  http_route="/orders",
  method="POST",
  status_class="2xx"
}

http_server_requests_total{
  service_name="checkout-api",
  http_route="/orders",
  method="POST",
  status_class="5xx"
}
~~~

These two series differ because the `status_class` label differs. Adding labels such as `region`, `version`, or `tenant` can multiply combinations rapidly.

The cardinality of a label is the number of distinct values that label can take. The cardinality of a metric is the number of label combinations that actually occur. For independent labels, you can estimate an upper bound using the product of each label's cardinality:

\[
C_{\text{metric}} \approx \prod_{i=1}^{n} C_i
\]

Where \(C_i\) is the number of possible values of the \(i\)-th label. This is a conservative estimate; actual data may be lower if values do not occur in every combination. Even so, a single label with tens of thousands of values can drive cardinality up sharply.

### 1.1. Combination Calculation Example

Suppose a system's metrics have the following dimensions:

| Dimension | Assumed value count |
|---|---:|
| service.name | 12 |
| http.route | 30 |
| http.request.method | 4 |
| status class | 6 |
| region | 3 |

Maximum combinations:

\[
12 \times 30 \times 4 \times 6 \times 3 = 25{,}920
\]

If a histogram metric uses 12 finite buckets, a Prometheus classic histogram also includes the `+Inf` bucket, `_sum`, and `_count`. Each label combination generates roughly 15 time series for that histogram:

\[
25{,}920 \times (12 + 1 + 2) = 388{,}800
\]

A single histogram can generate hundreds of thousands of series even when every individual label looks reasonable. Adding user ID or full URL can increase series count by several orders of magnitude.

The formula above applies to classic histograms with explicit buckets. Native histograms have a different representation and cost profile; check which histogram type your pipeline exports and Prometheus stores.

### 1.2. Cardinality vs. Sample Count

One time series can receive thousands of samples over time. Sample count reflects the volume of data points written; cardinality reflects how many distinct series exist or remain active.

For example:

- A metric with 1,000 series scraped every 15 seconds over one hour: roughly 240,000 samples.
- A metric with 100,000 series scraped every 15 seconds over one hour: roughly 24 million samples.

Both series count and sample rate affect resources. Reducing the scrape interval does not solve cardinality; it only changes the number of samples per series.

### 1.3. Cardinality and Label Churn

Label churn occurs when many series are created and then stop receiving data continuously, typically because a label contains values that vary per request or short-lived instance. For example, if every request creates a new `request_id` label, Prometheus must continuously manage new series.

Churn puts pressure on the head block, index, compaction, and memory. A series that no longer receives samples can remain in the head or blocks for a period according to storage and retention mechanisms. Therefore, completing a request does not immediately eliminate the series cost.

## 2. Distinguishing Attribute Cardinality in Traces vs. Metric Cardinality

Jaeger stores spans and attributes attached to spans. A trace can include `order.id`, `customer.id`, or a request correlation ID to investigate a specific case, if data policy permits. Those values increase trace size and can affect search/indexing depending on the storage backend and configuration, but they do not automatically create a separate time series.

Metric cardinality arises when a pipeline promotes span attributes or Resource attributes into metric dimensions. For example, the `spanmetrics` connector can produce request counts by service, route, method, and status. If configured to add `customer.id` as a dimension, each customer can produce a distinct set of series.

| Data | Where it appears | Primary impact |
|---|---|---|
| Span attribute | Inside spans of a Jaeger trace | Increases span size; may increase index/search cost depending on storage |
| Resource attribute | Describes the service/process producing telemetry | Helps group spans; promoting it to a metric dimension increases series |
| Metric label/dimension | Inside metrics exported by the Collector | Determines time series combinations |
| Event attribute | Inside a span event | Increases trace size; does not create metric series directly |
| Exemplars | Links a metric sample to a trace/span | Enables jumping from metrics to traces without using TraceId as a label |

Do not strip every attribute from traces solely out of concern for metric cardinality. Decide which data is needed for trace investigations and which dimensions are allowed into metrics. If sensitive data must be removed, apply data-protection policies to both traces and metrics, not just the metrics pipeline.

## 3. Identifying High-Cardinality Attributes

The following attributes typically have large or unbounded value sets:

| Attribute | Why it is risky | How to handle in metrics |
|---|---|---|
| trace_id, span_id | Nearly unique per request/span | Do not use as labels; use exemplars or trace links |
| request_id, correlation_id | Usually unique per request | Do not use as labels |
| user.id, customer.id | User count is large and grows over time | Avoid as dimension; use bounded groupings if needed |
| order.id, payment.id | Nearly one value per transaction | Keep in traces if permitted, do not put into metric labels |
| url.full, http.target | Query string/path may contain varying IDs | Use a route template such as `http.route` |
| client.address, remote.ip | Diverse source addresses | Use only with a clear use case and controlled cardinality |
| db.statement, SQL text | Queries and literals vary continuously | Use `db.operation.name` or normalized query type |
| exception.message | Error text may embed request data | Use `error.type` or a bounded error category |
| pod UID/container ID | Changes on rollouts and rescheduling | Use only in traces or instance investigation dashboards; consider dropping from metric dimensions |
| file path, object key | Paths or keys may embed IDs | Use operations and normalized resource categories |

An attribute may be safe in one environment and dangerous in another. For instance, `service.name` usually has relatively few values and is a useful dimension. However, if an application sets `service.name` to a request ID or pod UID, cardinality will spike abnormally.

### 3.1. Use Route Templates Instead of Raw URLs

Do not use full URLs as dimensions:

~~~text
/orders/ORD-10001?coupon=A
/orders/ORD-10002?coupon=B
/orders/ORD-10003?coupon=C
~~~

Use a route template:

~~~text
/orders/{orderId}
~~~

Similarly, do not name a span `GET /orders/ORD-10001`. Use `GET /orders/{orderId}` to group requests belonging to the same operation.

### 3.2. Classify Errors into Bounded Categories

Instead of putting `exception.message` into a label, use a bounded set of error types:

~~~text
error.type = timeout
error.type = connection
error.type = validation
error.type = unavailable
error.type = unknown
~~~

If specific exception classes are needed in traces, keep `exception.type` or exception events according to policy. For metrics, use normalized error categories so you do not create a series per exception message.

### 3.3. Do Not Hash as a Substitute for Controlling Cardinality

Hashing a user ID, order ID, or request ID does not reduce cardinality. Each distinct input value still generally produces a distinct hash value. Hashing may obscure readability of the original value, yet it still generates huge series counts and does not automatically guarantee anonymization.

If user grouping is needed, use bounded segments such as `plan=free/pro/enterprise` or defined cohorts. Do not use hashing as a way to make a high-cardinality label "safe."

## 4. Designing Metric Dimensions for spanmetrics and servicegraph

The OpenTelemetry Collector can generate metrics from spans via the `spanmetrics` connector and `servicegraph` connector. Connectors allow selecting dimensions to describe metrics. The dimension list should be a small allowlist that is operationally meaningful and has a predictable value set.

### 4.1. Core Dimensions for Span Metrics

A starting dimension set can include:

- `service.name`
- `span.name` or normalized operation
- `span.kind`
- `status.code`
- `http.request.method`
- `http.route`
- `http.response.status_code` or normalized status class

Attribute names must match the semantic conventions emitted by actual instrumentation. Different SDK/agent versions may use legacy or modern keys; inspect sample spans before configuring.

Illustrative configuration example:

~~~yaml
connectors:
  spanmetrics:
    metrics_flush_interval: 15s
    histogram:
      explicit:
        buckets: [10ms, 50ms, 100ms, 250ms, 500ms, 1s, 2.5s, 5s]
    dimensions:
      - name: http.request.method
      - name: http.route
      - name: http.response.status_code
    exemplars:
      enabled: true
~~~

This is an illustrative configuration for a Collector distribution with the `spanmetrics` connector. Verify the schema for your deployed version, including how the connector carries Resource attributes such as `service.name`, span name, span kind, and status into metrics. Do not add every span attribute to dimensions.

### 4.2. Dimensions for Service Graph

A service graph typically needs source/destination service identifiers and useful dimensions such as environment or namespace. Avoid putting user ID, full URL, request ID, or pod UID onto edge dimensions.

For example, an edge:

~~~text
client = checkout-api
server = payment-service
environment = production
~~~

is operationally meaningful and has predictable combinations. Adding `customer.id` to edges can produce a separate series set per customer, cluttering the graph and increasing cost.

### 4.3. Dimension Allowlist Instead of Denylist

A denylist only drops keys already known to be bad; when an application introduces a new attribute, it can accidentally become a dimension. An allowlist retains only approved keys, making it safer when span schemas evolve.

A dimension review process should document:

- Dimension name.
- Source generating the attribute.
- Expected value set.
- Estimated maximum cardinality.
- Query/dashboard use case.
- Owner and review schedule.

If there is no concrete operational question requiring a dimension, do not include that dimension in metrics.

## 5. Estimating Cardinality Budgets

Cardinality should be estimated before deploying dashboards or adding dimensions. Do not just count values of each label in isolation; multiply combinations and the histogram factor.

### 5.1. Budget Example for HTTP Metrics

Suppose:

- 8 services.
- 20 route templates per service.
- 4 HTTP methods.
- 6 status classes.
- 2 environments.

Maximum combinations:

\[
8 \times 20 \times 4 \times 6 \times 2 = 7{,}680
\]

A counter generates at most roughly 7,680 series if all combinations occur. A classic histogram with 10 finite buckets generates 13 series per combination (10 buckets + `+Inf`, sum, and count):

\[
7{,}680 \times 13 = 99{,}840
\]

Adding 50,000 user IDs as a dimension pushes theoretical combinations into the billions. This is why per-request or per-user identifiers must not be placed into metric labels.

### 5.2. Actual Cardinality vs. Upper Bound

The product of cardinalities is a simple upper bound, not the exact number of series guaranteed to appear. Some routes only use GET, some services never call a database, or some statuses never occur in certain environments.

Nevertheless, design against a reasonable upper bound and measure under load tests. When actual series stay below the estimate, that is headroom; do not spend that headroom adding arbitrary new dimensions.

### 5.3. Histogram Buckets as a Multiplier

Histograms provide duration distributions across buckets. With classic histograms, every label combination generates series for each bucket, plus sum and count. Increasing bucket count gives finer analysis at the cost of higher cardinality and sample volume.

Choose buckets according to latency SLOs and operation characteristics. For instance, interactive APIs may need buckets concentrated between 50 ms and 2 seconds; long batch jobs may need a different range. Do not apply an overly dense bucket set across every operation without a use case.

### 5.4. Label Churn and Ephemeral Values

Pod names, container IDs, build SHAs, or instance IDs can change across rollouts. Putting them into metrics dimensions causes every rollout to generate new series. Some dimensions have low point-in-time cardinality yet high monthly churn, expanding series count and stored data.

Keep instance metadata in trace Resources for investigating a specific pod. Only add instance dimensions to metrics if per-instance dashboards or alerts are required and churn cost has been budgeted.

## 6. Controlling Cardinality in the OpenTelemetry Pipeline

Cardinality can be controlled at multiple points:

1. In instrumentation: avoid emitting unnecessary dynamic attributes.
2. In Collector: select dimensions and normalize/drop attributes on the metrics branch.
3. In exporters: configure metric labels and histograms appropriately.
4. In Prometheus: monitor series count and scrape health.
5. In Grafana: design dashboards that do not query millions of series.
6. In Jaeger storage: control which attributes are stored/indexed per requirements and data policy.

### 6.1. Keeping Traces Detailed, Metric Dimensions Lean

A pipeline can send full spans to Jaeger while using a separate branch to generate metrics with controlled dimensions. If a shared processor deletes attributes upstream of both exporters, that information disappears from traces stored in Jaeger as well.

Logical model:

~~~mermaid
flowchart LR
    A["OTLP receiver"] --> B["Trace pipeline"]
    B --> J["Jaeger v2"]
    B --> C["Metrics aggregation branch"]
    C --> D["Dimension allowlist / normalization"]
    D --> E["Spanmetrics / Servicegraph"]
    E --> P["Prometheus"]
    P --> G["Grafana"]
~~~

In a real Collector config, you can create multiple traces pipelines sharing one receiver with separate processor chains, or deploy a dedicated metrics-tier Collector. Check fan-out capabilities and schema for your running version. Ensure sensitive data does not leak into the Jaeger branch; sensitive data must be dropped or masked before reaching any backend.

### 6.2. Two-Pipeline Example

The snippet below illustrates the idea of splitting paths: Jaeger receives traces, while the `spanmetrics` connector generates metrics from a selected set of dimensions. Complete configuration depends on your Collector distribution and version:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:
  attributes/metrics:
    actions:
      - key: user.id
        action: delete
      - key: request.id
        action: delete
      - key: url.full
        action: delete

connectors:
  spanmetrics:
    metrics_flush_interval: 15s
    dimensions:
      - name: http.request.method
      - name: http.route
      - name: http.response.status_code
    exemplars:
      enabled: true

exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true
  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces/jaeger:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/jaeger]

    traces/metrics:
      receivers: [otlp]
      processors: [attributes/metrics, batch]
      exporters: [spanmetrics]

    metrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

In this example, the `attributes` processor applies only in the metrics pipeline, so the trace pipeline to Jaeger still receives original span attributes. In production, ensure sensitive data is filtered in a shared pipeline prior to fan-out if it is not permitted in Jaeger. Do not copy this example verbatim without verifying components and exporter/connector configs for your running Collector Contrib version.

### 6.3. Aggregation Cardinality Limits

Some versions of the `spanmetrics` connector offer an option to cap the number of aggregated dimension combinations, though field names, behavior upon reaching the limit, and defaults depend on the version. Check component documentation for your exact release before using it.

Aggregation limits are a secondary safety net, not a replacement for dimension design. When the limit is reached, some combinations may be dropped or handled according to version behavior; monitor limit metrics/logs and understand the impact on figures. Do not assume the connector automatically rolls excess values into an overflow bucket unless documentation explicitly guarantees it.

### 6.4. Normalizing Values Before Creating Metrics

Certain attributes can be normalized before entering dimensions:

- Full URL → route template.
- Exception message → `error.type` or error category.
- HTTP status code → status class if dashboards only need 2xx/4xx/5xx.
- Region or zone → valid region/zone name set.
- Tenant ID → approved tier or segment.

Normalization must retain enough meaning for operational questions. Collapsing every HTTP status into success/error may lose the ability to distinguish 404 from 503. Choose just enough granularity rather than over-aggregating or keeping all raw values.

## 7. Exemplars: Linking Metrics to Traces Without a TraceId Label

A common need is jumping from an anomalous latency point in Grafana to the corresponding trace in Jaeger. The wrong approach is adding `trace_id` as a metric label. Because each trace ID is nearly unique, that creates extreme cardinality.

Exemplars allow attaching a trace reference to a metric sample without turning the trace ID into a time series label. Prometheus and Grafana can display exemplars when supported by the exporter, storage, datasource, and panel.

Model:

~~~text
Metric series:
  http_server_duration_seconds_bucket{
    service_name="checkout-api",
    http_route="/orders/{orderId}",
    le="1"
  }

Exemplar:
  trace_id = "..."
~~~

The series remains identified by stable labels. The exemplar attaches a trace example to the sample for deep investigation. Exemplar support must be enabled and compatible end-to-end across the Collector connector, Prometheus, and Grafana. Not every sample carries an exemplar, and exemplars do not replace trace retention.

## 8. Cardinality in Jaeger Storage and Trace Queries

Jaeger stores traces, spans, Resources, and attributes for querying. Span attribute cardinality can impact:

- Trace data volume.
- Indexing/search cost if the storage backend indexes those fields.
- Number of distinct terms or values in the index.
- Query latency and cost when filtering by attribute.
- Ability to maintain stable backend schemas/mappings.

Exact impact depends on the storage backend and Jaeger configuration. Not every attribute is indexed by default or carries the same cost. With Elasticsearch/OpenSearch, mappings and field indexing must be designed deliberately; with other backends, query mechanics and costs differ.

### 8.1. Distinguishing Trace Queries and Metrics

A trace query by order ID can be useful when looking up a specific transaction, if that attribute is stored and queryable. However, order ID should not become a metric label merely to filter a dashboard. Traces and metrics serve two different query patterns.

- Traces: investigate a specific request, span, or transaction.
- Metrics: aggregate trends, rates, latencies, and utilization across many requests.
- Logs: record detailed events according to policy and log backend search capabilities.

Using the right signal avoids turning metrics into a per-request identifier store.

### 8.2. Limiting Indexed Data

If storage supports configuring attribute/tag indexing, index only fields that are queried frequently and have stable values. Attributes used purely for display inside traces may not need indexing. Review mappings, field types, and backend limits before enabling broad indexing.

Do not change mappings or index templates in production without testing migrations and queryability of historical data. For major changes, check backup/restore and index rebuild times.

## 9. Monitoring Cardinality in Prometheus

Prometheus exposes internal metrics to monitor active series and scrape health. Useful queries include:

### 9.1. Current Total Series

~~~promql
prometheus_tsdb_head_series
~~~

This metric reflects the number of series in Prometheus's head block. Track its trend over time to detect sudden cardinality spikes.

### 9.2. Series Count by Metric Name

~~~promql
topk(20, count by (__name__) ({__name__=~".+"}))
~~~

This query identifies which metrics contribute the most series. When a metric grows rapidly, inspect its labels and check newly added dimensions.

### 9.3. Distinct Values of a Label

Replace the example metric and label names with actual ones:

~~~promql
count(count by (http_route) (spanmetrics_calls_total))
~~~

This query counts how many route values appear in the metric. Metric names emitted by the `spanmetrics` connector vary by version and configured namespace; inspect the metrics endpoint or Prometheus series browser before running.

### 9.4. Checking Scrape Limits

Prometheus provides options such as `sample_limit` in scrape configuration to cap accepted samples per target per scrape. This is not a cardinality design mechanism and should not replace a dimension allowlist. If a scrape exceeds the limit, the scrape fails and all samples from that scrape are dropped.

Monitor target health, scrape duration, scrape sample count, and scrape errors. Do not simply raise `sample_limit` on errors; first identify which metric or label is driving series growth.

### 9.5. Monitoring Series Growth Rate

Set up dashboards for active series, newly created series, and ingested samples. Compare against rollout times or instrumentation changes. If series jump abruptly after adding a dimension, that dimension likely has higher cardinality than expected or varies per request.

## 10. Workflow for Handling Abnormal Cardinality Growth

When Prometheus series counts grow rapidly, proceed in order:

1. Identify when the growth began and recent releases/deployments.
2. Use the top metrics by series count query to narrow down.
3. Inspect labels of the fast-growing metric.
4. Find the dimension whose distinct value count increased abnormally.
5. Cross-check span attributes and Resources from the applications generating metrics.
6. Determine whether the dimension originates from instrumentation, a Collector connector, or a processor.
7. Apply an allowlist, normalize, or drop the unnecessary dimension.
8. Retest with a representative workload.
9. Monitor active series, scrape health, Prometheus memory, and query latency after rollout.
10. Document dimension changes and cardinality budgets in operational docs.

Do not drop labels arbitrarily at the end of a pipeline if doing so merges distinct series into the same label set without proper aggregation rules. The best controls usually sit before metric series are created—in instrumentation or connector dimensions.

## 11. Example: Controlling Cardinality for the Checkout Service

Suppose `checkout-api` produces HTTP spans and payment spans. Initially, metrics are generated with dimensions:

~~~text
service.name
http.route
http.request.method
http.response.status_code
customer.id
order.id
trace_id
~~~

The last three dimensions can generate enormous combinations. A controlled dimension set:

~~~text
service.name
http.route
http.request.method
status_class
payment.provider
~~~

Where:

- `service.name` has a known number of services.
- `http.route` uses route templates.
- `http.request.method` has a small value set.
- `status_class` is normalized to 2xx, 3xx, 4xx, 5xx, or other.
- `payment.provider` uses a configured provider list.

Traces in Jaeger can still retain order ID or correlation ID if allowed and needed for targeted investigation. Metrics do not use those IDs as labels. To jump to traces from dashboards, enable exemplars instead of adding `trace_id` to dimensions.

### 11.1. Before and After Estimates

Suppose there are:

- 6 services.
- 25 route templates.
- 4 HTTP methods.
- 5 status classes.
- 3 payment providers.

Maximum combinations:

\[
6 \times 25 \times 4 \times 5 \times 3 = 9{,}000
\]

Adding 100,000 customer IDs raises the upper bound to:

\[
9{,}000 \times 100{,}000 = 900{,}000{,}000
\]

This illustrates the upper bound, not an exact prediction of actual series. It demonstrates how a single identifier dimension can overwhelm every operationally useful dimension.

### 11.2. Verifying in Jaeger and Grafana

After applying the change:

1. Send a workload with many distinct customer/order IDs.
2. Open traces in Jaeger and verify spans still carry required data per policy.
3. Check the Collector's metrics endpoint.
4. Open Prometheus and inspect series by metric.
5. Confirm `customer.id`, `order.id`, and `trace_id` do not appear in label sets.
6. Verify exemplars can open traces if enabled and supported.
7. Compare active series counts and query latency before and after.

If series counts do not drop, check whether the dimension is injected via default Resource attributes or another connector. Deleting a span attribute in one processor may not remove a Resource dimension added independently.

## 12. Cardinality Design Rules for Jaeger and Metrics Pipelines

- Use stable `service.name` and normalized route templates.
- Select dimensions using an allowlist with clear ownership.
- Do not use TraceId, SpanId, request ID, user ID, or order ID as metric labels.
- Do not put full URLs, SQL statements, or exception messages into dimensions.
- Keep investigative attributes in traces when permitted; split the metrics pipeline to bound dimensions.
- Use exemplars to link metrics to traces instead of a `trace_id` label.
- Choose histogram buckets based on SLOs and operation types.
- Evaluate label churn from pod, container, build, and instance identifiers.
- Check cardinality upper bounds before adding a dimension.
- Monitor active series, series per metric name, and distinct label value counts.
- Verify connector cardinality limit behavior for your exact version.
- Do not treat Prometheus `sample_limit` as a cardinality control mechanism.
- Evaluate Jaeger storage index/search policy separately from metric series.
- Do not hash IDs and put hashes into labels expecting to reduce cardinality.
- Load-test dimension changes before rolling out.

## 13. Completion Checklist

- [ ] Distinguish label cardinality from sample count over time.
- [ ] Understand each combination of metric name and label set creates a time series.
- [ ] Calculate cardinality upper bounds from dimensions.
- [ ] Understand how histogram buckets multiply series counts.
- [ ] Distinguish span attribute cardinality from metric label cardinality.
- [ ] Recognize TraceId, request ID, user ID, full URLs, and SQL text as risky dimensions.
- [ ] Use route templates and bounded error taxonomies.
- [ ] Do not use hashing as a substitute for removing high-cardinality labels.
- [ ] Choose an allowlist of dimensions for `spanmetrics`/`servicegraph`.
- [ ] Keep trace details in Jaeger per data policy.
- [ ] Use exemplars instead of a `trace_id` metric label.
- [ ] Check cardinality budgets and label churn.
- [ ] Monitor Prometheus active series and top metrics by series count.
- [ ] Distinguish `sample_limit` from cardinality control.
- [ ] Check impact on Jaeger storage indexing/search.
- [ ] Test series counts before and after pipeline changes.

## References

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Configuration and scrape limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [OpenTelemetry Collector Contrib — Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [OpenTelemetry Collector Contrib — Service Graph Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector)
- [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
- [OpenTelemetry — Exemplars](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#exemplars)
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
