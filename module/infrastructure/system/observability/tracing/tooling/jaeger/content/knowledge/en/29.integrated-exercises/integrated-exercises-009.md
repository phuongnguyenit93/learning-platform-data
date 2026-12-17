# Building SPM and Investigating from an Anomalous Metric to a Specific Trace

This lesson belongs to module **OBSERVABILITY_TRACING_TOOLING_JAEGER**: exploring Jaeger v2 as a distributed tracing backend, ingesting traces via OpenTelemetry/OTLP, and managing processing, storage, and query pipelines. Service Performance Monitoring (SPM) bridges two perspectives often operated separately: aggregated metrics tell you which service or operation is behaving anomalously, while traces show which spans a specific request traversed and where it slowed down.

The goal of this lesson is to set up SPM in Jaeger v2, verify that RED metrics are generated and queried, and then conduct an investigation starting from an anomalous metric in the Monitor tab down to the trace and span causing the problem.

## 1. What Questions Does SPM Answer?

SPM appears in the Jaeger UI under the **Monitor** tab. It aggregates span data into RED metrics:

- **Request rate:** request throughput per service or operation, typically expressed in requests per second.
- **Error rate:** proportion of requests with an error status according to SPM detection rules.
- **Duration:** distribution of processing time, typically showing p50, p75, and p95 percentiles.

SPM provides two aggregation levels. At the service level, operators can see which service is experiencing abnormal traffic, errors, or latency. At the operation level, endpoints or operations within the same service can be compared.

Jaeger also displays an **Impact** metric, calculated as latency multiplied by request rate. A very slow operation running once per day may affect users less than a moderately slow operation handling thousands of requests per second. Impact helps prioritize investigations based on both latency and traffic volume.

SPM is suited for post-deploy checks, trend monitoring, alert investigation, and capacity planning. It does not replace an alerting system: Prometheus or an external monitoring platform still fires alerts, while Jaeger Monitor helps narrow the scope and open specific traces to find the root cause.

## 2. Two Ways to Generate RED Metrics in Jaeger v2

Jaeger 2.23 supports two SPM architectures. Choose the approach matching your trace storage and existing metrics infrastructure.

| Architecture | How RED metrics are generated | Additional components | Supported backends |
|---|---|---|---|
| Pre-computing | SpanMetrics Connector calculates metrics as spans pass through the pipeline | Metrics pipeline and a PromQL-compatible store such as Prometheus | Any PromQL-compatible metrics backend |
| Direct to storage | Jaeger Query computes RED metrics when a user queries | No SpanMetrics Connector or separate metrics store needed | Elasticsearch or OpenSearch |

### 2.1. Pre-computing with the SpanMetrics Connector

The connector receives spans from the traces pipeline, aggregates them into metrics, and forwards them to a metrics pipeline. An exporter exposes an endpoint for Prometheus to scrape, or another exporter sends metrics to a PromQL-compatible system.

~~~mermaid
flowchart LR
    APP["Application / OpenTelemetry SDK"]
    OTLP["OTLP Receiver"]
    SM["SpanMetrics Connector"]
    TRACE["Jaeger Storage Exporter"]
    TRACE_DB[("Trace storage")]
    PROM_EXP["Prometheus Exporter"]
    PROM[("Prometheus / PromQL store")]
    QUERY["Jaeger Query"]
    UI["Jaeger UI: Monitor"]

    APP --> OTLP
    OTLP --> SM
    OTLP --> TRACE
    TRACE --> TRACE_DB
    SM --> PROM_EXP
    PROM_EXP --> PROM
    TRACE_DB --> QUERY
    PROM --> QUERY
    QUERY --> UI
~~~

The advantage is that RED metrics are pre-computed and queryable from the metrics store. This model fits when an organization already runs Prometheus or a PromQL-compatible backend, wants to reuse those metrics elsewhere, or wants to offload metric query costs from trace storage.

The trade-off is maintaining a metrics pipeline, scrape/exporter configuration, a metrics store, and connection settings from Jaeger Query. You must monitor both the span path and the metrics path.

### 2.2. Direct to Storage with Elasticsearch or OpenSearch

In this model, Jaeger Query computes RED metrics directly from trace data stored in Elasticsearch or OpenSearch. Neither the SpanMetrics Connector nor a standalone Prometheus instance is needed solely for SPM.

~~~mermaid
flowchart LR
    APP["Application / OpenTelemetry SDK"]
    OTLP["OTLP Receiver"]
    EXP["Jaeger Storage Exporter"]
    DB[("Elasticsearch / OpenSearch")]
    QUERY["Jaeger Query<br/>Trace + RED query"]
    UI["Jaeger UI: Monitor"]

    APP --> OTLP
    OTLP --> EXP
    EXP --> DB
    DB --> QUERY
    QUERY --> UI
~~~

This is a simpler architecture if your trace storage is already Elasticsearch or OpenSearch. However, SPM queries hit the same backend serving traces; monitor query load, response latency, and backend index capacity.

Direct to storage is not a universal mode for every storage backend. Jaeger 2.23 documentation restricts this direct calculation to Elasticsearch and OpenSearch. If using Cassandra or another backend, choose the pre-computing model with a PromQL-compatible metrics store.

## 3. Enabling SPM with Prometheus and the SpanMetrics Connector

This section sets up the pre-computing architecture. The example uses Jaeger v2, Prometheus, and a pre-configured trace backend. Backend names `primary` and `spm_metrics` are illustrative; keep them consistent across extensions.

### 3.1. Declaring the Metrics Exporter and Connector

In the Jaeger config file, declare the Prometheus exporter and SpanMetrics Connector:

~~~yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889

connectors:
  spanmetrics: {}
~~~

The exporter opens a metrics endpoint on port 8889 for Prometheus to scrape. The connector generates metrics from spans; if customizing histogram buckets or dimensions, configure it per SpanMetrics Connector documentation and evaluate cardinality before adding labels.

### 3.2. Wiring the Connector into Traces and Metrics Pipelines

~~~yaml
service:
  extensions: [jaeger_storage, jaeger_query]

  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]

    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

In the `traces` pipeline, the Jaeger Storage Exporter writes traces to primary storage while the SpanMetrics Connector receives spans to aggregate RED metrics. The connector acts as a receiver in the `metrics/spanmetrics` pipeline, and the Prometheus Exporter exposes metrics for Prometheus scraping.

If the pipeline includes processors such as `memory_limiter`, `attributes`, or `tail_sampling`, understand where they sit in the pipeline. The connector only sees spans that reach it. If sampling or filtering runs ahead of the connector, RED metrics reflect only the surviving spans rather than all requests. Never treat sampled counts as full request rates without accounting for sampling effects.

### 3.3. Declaring Prometheus as the Metric Backend

In the `jaeger_storage` extension, declare a metric backend using a PromQL-compatible store:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

    metric_backends:
      spm_metrics:
        prometheus:
          endpoint: http://prometheus:9090
~~~

The example above uses Elasticsearch for traces and Prometheus for RED metrics. If your environment uses another trace backend, replace `primary` with your running storage configuration. The Prometheus endpoint must be reachable from Jaeger Query, not just from a developer laptop or browser.

Reference both backends in `jaeger_query`:

~~~yaml
extensions:
  jaeger_query:
    traces: primary
    metrics_storage: spm_metrics
~~~

The name `primary` must match the declared trace backend, and `spm_metrics` must match the metric backend. If names mismatch, Jaeger Query cannot locate where to read traces or RED metrics.

### 3.4. Configuring Prometheus Scraping

Example `prometheus.yml`:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: jaeger-spanmetrics
    static_configs:
      - targets:
          - jaeger:8889
~~~

The hostname `jaeger` must resolve from Prometheus's network namespace. In Kubernetes, use the appropriate Service DNS. Do not use `localhost` if Prometheus and Jaeger run in different Pods or containers without a shared network namespace.

### 3.5. Enabling the Monitor Tab and Internal Telemetry

Configure the Jaeger UI to show the Monitor tab:

~~~json
{
  "monitor": {
    "menuEnabled": true
  }
}
~~~

Configure Jaeger's internal telemetry on a separate port from the SpanMetrics scrape endpoint:

~~~yaml
service:
  telemetry:
    resource:
      service.name: jaeger
    metrics:
      level: detailed
      address: 0.0.0.0:8888
~~~

In this example:

- Port **8889** is the Prometheus scrape endpoint exposed by SpanMetrics's Prometheus Exporter.
- Port **8888** is Jaeger's internal telemetry, used to monitor metric queries sent by Jaeger Query to Prometheus.

Do not share the same port for both. UI, pipeline, and storage configurations are distinct: enabling the Monitor menu does not generate metrics; having metrics in Prometheus does not tell Jaeger Query where the metrics store endpoint is.

## 4. Enabling SPM Directly on Elasticsearch or OpenSearch

If primary trace storage is Elasticsearch or OpenSearch, you can share the same backend settings for traces and metrics. This avoids needing the SpanMetrics Connector or a metrics pipeline.

Elasticsearch example using YAML anchors to avoid duplicating backend settings:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      elasticsearch_trace_storage: &elasticsearch_config
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

    metric_backends:
      elasticsearch_trace_storage: *elasticsearch_config

  jaeger_query:
    storage:
      traces: elasticsearch_trace_storage
      metrics: elasticsearch_trace_storage
~~~

With OpenSearch, the structure is analogous using the `opensearch` backend type and matching backend name:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      opensearch_trace_storage: &opensearch_config
        opensearch:
          server_urls:
            - http://opensearch:9200

    metric_backends:
      opensearch_trace_storage: *opensearch_config

  jaeger_query:
    storage:
      traces: opensearch_trace_storage
      metrics: opensearch_trace_storage
~~~

These are illustrative configuration snippets for SPM. When integrating into a complete configuration, still declare receivers, processors, the Jaeger Storage Exporter, the query extension, UI settings, and service pipelines matching the Jaeger role being run. Production deployments must configure TLS, authentication, timeouts, and backend settings for the live cluster.

Direct to storage eliminates a separate metrics pipeline, at the cost of increased read queries against Elasticsearch/OpenSearch. Monitor CPU, heap, search latency, thread pools, shards, and index size while opening the Monitor tab under representative load.

## 5. Understanding RED Metrics and Cardinality

With the SpanMetrics architecture, the connector generates two main metric groups:

- **`calls_total`:** a counter tracking spans, including error spans. Error states are distinguished by a status dimension.
- **`duration` histogram:** a histogram of span duration distributions. Metric names may include a namespace and unit, e.g., `traces_span_metrics_duration_milliseconds_bucket`.

Prometheus histograms produce `_count`, `_sum`, and `_bucket` series. Jaeger uses histogram data to compute latency percentiles displayed in Monitor.

SPM focuses on server spans by default to avoid double-counting the same request across both client and server spans. Consequently, a service or operation may appear in Trace Search yet be absent from Monitor if instrumentation emits span kind `client` or `unspecified`. Set span kinds properly according to span role instead of altering queries to force every span type into RED tables.

### 5.1. Metric Cardinality

Each operation can produce many time series due to combinations of status codes, span kinds, and latency buckets. Jaeger documentation gives an estimation formula for the PromQL architecture:

**Time series count ≈ status codes × span kinds × (1 + latency buckets) × operations**

With the defaults used for illustration in the documentation, a typical count is around 72 time series per operation, reaching up to 324 in the maximum case. Customizing dimensions or buckets alters this number.

Avoid adding dimensions whose values change almost per request, such as:

- user ID or customer ID.
- request ID, trace ID, or session ID.
- full URLs containing path parameters.
- SQL statements or free-form error strings.
- timestamps or random values.

Such dimensions inflate cardinality and waste memory and metrics store resources. SPM also does not support querying arbitrary custom dimensions; dimensions outside the supported set may be aggregated away when computing RED metrics. Only add dimensions with small value sets and clear operational utility.

## 6. Preparing Data for Hands-On Practice

SPM needs realistic spans or sufficiently diverse simulated data. You can use demo apps like HotROD or Microsim from the Jaeger ecosystem. In a lab environment, generate multiple services and operations covering successful, failing, and slow requests.

A good dataset should include:

- Multiple `service.name` values to test service-level aggregation.
- Multiple span names/operations within the same service.
- Server spans with both `OK` and `ERROR` statuses.
- Durations distributed across short, medium, and long ranges so histograms are meaningful.
- Requests spanning multiple services to trace dependencies.
- Continuous traffic over a long enough window for Prometheus scrapes and Jaeger queries to have lookback data.

If you send only a few traces and open Monitor right away, charts may be empty or lack data points. Wait at least several scrape intervals, select a lookback window covering when traces were recorded, and verify system clocks across the app, Jaeger, and Prometheus.

You can check ingestion via Jaeger's internal metrics:

~~~bash
curl -s http://jaeger:8888/metrics | grep otelcol_receiver_accepted_spans
curl -s http://jaeger:8888/metrics | grep otelcol_exporter_sent_spans
~~~

If receiver accepted increases without exporter sent rising proportionally, the trace pipeline may have errors or a backlog. SPM cannot locate traces that trace storage never received.

## 7. Hands-On Workflow: From Monitor to a Specific Trace

This is the core investigation flow of the lesson. Assume the system just deployed a new release and an alert reports rising latency on certain payment requests.

### Step 1: Open Monitor and Select the Time Range

Open the Jaeger UI and select the **Monitor** tab. Set a lookback window covering the incident period, such as the last 30 minutes or the alert window.

Verify Monitor shows service-level data. If the table is empty, do not jump to concluding the application has no traffic. Check SPM configuration, the metrics backend, and the query time window first.

### Step 2: Identify the Anomalous Service

Compare services by:

- Did request rate spike or drop abruptly?
- Did error rate climb after the deployment?
- Did p95 latency jump while p50 stayed nearly flat?
- Did any downstream service change at the same time?

p50 reflects typical request experience; p95 highlights slow requests in the tail of the distribution. When p50 stays steady while p95 spikes sharply, look for a subset of requests delayed by retries, locks, queues, dependencies, or special inputs.

### Step 3: Drill Down to the Operation Level

Select the suspect service to inspect its internal operations. Compare calls, errors, p50/p75/p95, and Impact.

An operation with high p95 but very low request rate might be an inherently slow batch job or background task. An operation whose p95 rose alongside a high request rate usually deserves higher priority because it impacts far more requests.

Note the service, operation, time range, and anomaly type. Use these values to narrow Trace Search.

### Step 4: Open Trace Search from the Operation

Jaeger UI can pre-populate Trace Search from the active aggregation, filling in service, operation, and lookback period. Verify the filters before running the search.

If needed, add conditions:

- Status/error to locate failing requests.
- Minimum duration to focus on slow requests.
- A narrower time window around the p95 spike.
- Standardized tags or attributes from instrumentation.

Do not set the duration threshold too high initially, or you may miss moderately slow traces occurring in large volume. Start with the selected time range and operation, then refine based on the actual distribution.

### Step 5: Pick a Representative Trace and Inspect Spans

Open an error trace or high-duration trace. Read the timeline and span tree:

1. Identify the root span and total request duration.
2. Locate spans with large durations or sitting on the critical path.
3. Inspect service, operation, span kind, and status.
4. Read attributes and events around errors or long waits.
5. Check retries, timeouts, exceptions, database calls, or HTTP calls to other services.
6. Compare start/end times between parent and child spans.

A span with a large duration is not necessarily the sole cause. Parallel spans can run concurrently; summing all child span durations does not equal request duration. Use parent-child relationships and the critical path to identify what truly lengthened the request.

### Step 6: Follow Dependencies

If the slow span calls another service, note the downstream service and operation. Return to Monitor or Trace Search for that service over the same time range and examine downstream RED metrics.

Continue until you pinpoint the specific anomaly, such as a slow database query, service timeout, queue wait, retry storm, or saturated resource. A trace reveals a request's path; SPM shows whether the issue is widespread or isolated to a few requests.

### Step 7: Cross-Check Multiple Traces

Never conclude root cause from a single trace. Select several more traces in the same time window:

- Successful traces for the same operation.
- Traces with durations near p50.
- Traces near p95 or p99.
- Traces exhibiting the same error type.

Compare whether the anomalous span appears in all slow traces or only one branch. If the same downstream span is slow across many traces, that points to a dependency issue. If only one trace has a special input attribute, the cause may relate to specific data or a conditional code branch.

## 8. Example Checkout Incident Investigation

Suppose after a deployment, `checkout-service` shows these illustrative metrics:

| Metric | Before deploy | After deploy |
|---|---:|---:|
| Request rate | 420 req/s | 435 req/s |
| Error rate | 0.3% | 4.8% |
| p50 duration | 180 ms | 205 ms |
| p95 duration | 420 ms | 2,400 ms |
| Impact (p95 × request rate) | 176,400 | 1,044,000 |

These are simulated numbers for practice, not real system measurements. Request rate is nearly unchanged, yet error rate rose and p95 jumped several-fold. Operation `POST /checkout` shows a sharp Impact increase, making it the priority target.

In Trace Search, filter by `checkout-service`, operation `POST /checkout`, the post-deploy time window, and a minimum duration around 1.5 seconds. Open a trace lasting 2.7 seconds:

| Span | Service | Duration | Observation |
|---|---|---:|---|
| `POST /checkout` | `checkout-service` | 2,700 ms | Root span |
| `reserve_inventory` | `inventory-service` | 90 ms | Normal |
| `authorize_payment` | `payment-service` | 2,350 ms | Slow, has retry event |
| `SELECT payment_status` | `payment-db` | 2,100 ms | Nested under payment span |
| `publish_receipt` | `notification-service` | 40 ms | Not the bottleneck |

The trace suggests most time is spent in the payment service and its database. To confirm, inspect additional traces for the same operation. If slow traces consistently show long database spans and retry events, operations can focus on query plans, connection pools, locks, or post-deploy schema changes.

Do not conclude from one trace alone. Correlate attributes, events, related logs, and database metrics before making production changes.

## 9. Troubleshooting Empty Monitor Views or Incorrect Metrics

### 9.1. Monitor Tab Does Not Appear

Check that Jaeger UI config has `monitor.menuEnabled=true`. Enabling the menu only shows the UI tab; you must still configure one of the two SPM architectures and ensure Jaeger Query can read metrics.

### 9.2. Prometheus Has No Metrics from SpanMetrics

Check:

- Is the Collector/Jaeger receiving OTLP spans?
- Does the `traces` pipeline export to `spanmetrics`?
- Does the metrics pipeline use `spanmetrics` as receiver and `prometheus` as exporter?
- Is Prometheus scraping the right endpoint and is the target `UP`?
- Do metric names exist and do counters increment with traffic?

Metrics to look for:

~~~text
traces_span_metrics_calls_total
traces_span_metrics_duration_milliseconds_bucket
~~~

If these two metrics are missing or flat, the issue usually lies in the Collector pipeline, OTLP receiver, scrape target, or upstream instrumentation.

### 9.3. Jaeger Query Cannot Read Prometheus

Jaeger uses its internal telemetry endpoint to monitor metric store queries. Use a separate port, such as 8888:

~~~bash
curl -s http://jaeger:8888/metrics | grep jaeger_metricstore
~~~

Notable metrics:

- `jaeger_metricstore_requests_total`
- `jaeger_metricstore_latency_bucket`

Requests with label `result="ok"` should increment when Monitor reads metrics successfully. If `result="err"` rises, check Jaeger Query logs, DNS, network policies, the Prometheus endpoint, TLS, and credentials.

If Jaeger requires a bearer token to connect to Prometheus, configure the token file in the metric backend per your Jaeger version's documentation. Do not hardcode tokens in YAML or logs.

### 9.4. Error Spans Appear in Trace Search, but Error Rate Is Zero

SPM needs a status dimension to distinguish failed spans. Verify:

- Does instrumentation set `ERROR` status on spans when requests fail?
- Does the SpanMetrics Connector retain the `status.code` dimension?
- Did `exclude_dimensions` accidentally drop that dimension?
- Do raw metrics in Prometheus carry the error status label?

Without the status dimension, Jaeger can count total requests but cannot separate error series accurately.

### 9.5. Service Appears in Trace Search, but Is Missing from Monitor

SPM queries `server` span kind by default to avoid double-counting client and server spans for the same request. If instrumentation emits spans with kind `client` or `unspecified`, the service/operation shows up in Trace Search while missing from Monitor.

Check span kinds in instrumentation. Use `SERVER` for spans representing incoming server request handling; use `CLIENT` for outbound dependency calls. Do not mark every span as `server` just to populate Monitor, as that causes double counting and skews RED metrics.

### 9.6. Metrics Exist in Prometheus, but Monitor Is Still Empty

Jaeger Query may expect slightly different metric names depending on Prometheus Exporter version or counter/histogram normalization. Inspect raw metrics and Jaeger Query debug logs. With a Prometheus backend, you may need:

~~~yaml
metric_backends:
  spm_metrics:
    prometheus:
      endpoint: http://prometheus:9090
      normalize_calls: true
      normalize_duration: true
~~~

These two normalization options help Jaeger locate counter/histogram names when exporters append suffixes like `_total` or units to duration metric names. Enable them only after checking actual metric names and the guide for your running version.

### 9.7. SPM Data Is Missing or Diverges from Real Traffic

SPM computes from ingested spans. If SDK sampling, Collector filters, or exporter drops discard spans before metrics are generated, RED metrics will not represent all requests. Check sampling policies, filter processors, receiver refusals, exporter send failures, and queues.

Also check scrape intervals, flush intervals, lookback windows, and clocks across components. Too short a window or freshly enabled SPM may lack sufficient buckets to compute stable percentiles.

## 10. Results to Save After Each Investigation

An investigation is repeatable when enough detail is recorded:

| Information | Details to save |
|---|---|
| Time window | Anomaly window and start/end timestamps |
| Service | Service name showing anomalous RED metrics |
| Operation | Operation with notable error rate, p95, or Impact |
| Metrics | Request rate, error rate, p50/p75/p95 before and during the incident |
| Trace IDs | Several error traces, slow traces, and normal traces for comparison |
| Suspect span | Service, operation, duration, status, attributes, and events |
| Dependency | Involved downstream service or database |
| Hypothesis | Expected cause and supporting/refuting evidence |
| Action | Proposed change, owner, and verification result |

Do not paste full trace JSON into tickets unnecessarily. Share only trace IDs, relevant spans, and attributes scrubbed of sensitive data. If traces must be shared outside the operations team, follow anonymization and access-control procedures.

## 11. Lab Acceptance Checklist

- [ ] Selected an appropriate SPM architecture: SpanMetrics + PromQL or direct Elasticsearch/OpenSearch.
- [ ] Traces pipeline writes spans to Jaeger storage.
- [ ] If using SpanMetrics, the connector is wired into both traces and metrics pipelines.
- [ ] Prometheus scrapes the metrics endpoint and raw metrics increase with traffic.
- [ ] Jaeger Query references the matching trace backend and metric backend.
- [ ] Jaeger UI has `monitor.menuEnabled=true`.
- [ ] Monitor displays service-level and operation-level RED metrics.
- [ ] Span kinds are properly declared by instrumentation, especially server spans.
- [ ] Error spans carry status dimensions for error rate calculation.
- [ ] Selected an anomalous service/operation and opened Trace Search with the matching time range.
- [ ] Opened a trace, traced the critical path, and identified the slow/error span.
- [ ] Cross-checked multiple traces and downstream dependencies before concluding.
- [ ] Evaluated cardinality, sampling/filtering, and trace data protection.

## References

- [Jaeger 2.23 — Service Performance Monitoring (SPM)](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [Jaeger 2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger 2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger 2.23 — Monitoring Jaeger](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [OpenTelemetry Collector Contrib — SpanMetrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [Prometheus — Metric types and histograms](https://prometheus.io/docs/concepts/metric_types/)
- [Jaeger — SPM configuration example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-spm.yaml)
- [Jaeger — SPM Elasticsearch configuration example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-spm-elasticsearch.yaml)