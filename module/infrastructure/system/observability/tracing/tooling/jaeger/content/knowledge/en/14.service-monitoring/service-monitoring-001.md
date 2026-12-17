# Service Performance Monitoring (SPM) and the Purpose of the Monitor Tab

Jaeger primarily helps investigate a specific request using traces and spans. When you need to know how many requests a service is handling, how its error rate is changing, or which operation is experiencing increased latency, operators need an aggregated view over time. **Service Performance Monitoring (SPM)** provides this view in Jaeger through the **Monitor** tab.

SPM uses metrics generated from spans to describe service performance. The commonly used model is RED:

- **Rate**: the number of requests or operations processed per unit of time.
- **Errors**: the number or percentage of requests that fail.
- **Duration**: the distribution of processing time, typically observed through histograms and percentiles.

The Monitor tab helps start an investigation from the service and operation showing abnormal signs. Operators can identify a service with a rising error rate, an operation with high latency, or a traffic change, then open traces in Jaeger to inspect representative requests and find the span causing slowness or errors.

SPM does not replace traces, logs, infrastructure metrics, or alerting systems. It creates a service-level performance aggregation layer from tracing data; traces remain necessary for analyzing individual requests, while Prometheus or the metrics backend remains responsible for storing time series and serving query data.

## How Does SPM Differ from Viewing a Trace?

A trace describes a specific request across services and operations. SPM aggregates many spans to answer questions about a service's trends over a time range.

| Perspective | Trace in Jaeger | SPM / Monitor |
| --- | --- | --- |
| Unit of observation | A single trace and its spans | A service, operation, and time range |
| Purpose | Investigate the path, dependencies, errors, and latency of a specific request | Detect services or operations with abnormal performance |
| Primary data | Spans, parent-child relationships, attributes, events, status, and timestamps | Rate, error rate, and duration histograms/percentiles derived from spans |
| Common question | Which span is slow in this request? | Which service is slow or experiencing an increased error rate? |
| Storage component | Trace storage | Metrics backend, typically Prometheus or a compatible backend |
| Next investigation step | Open span details, compare branches and dependencies | Select a service/operation/time range, then open related traces |

For example, one trace shows a **POST /checkout** request taking 1.8 seconds because of a payment provider call. Another trace may show the same operation running normally. Looking at two individual traces alone is not enough to know whether the issue is widespread. SPM aggregates thousands of spans over a time range to show whether the operation's latency is increasing broadly or only appearing in a few requests.

## RED Metrics Generated from Spans

SPM typically focuses on three metric groups:

| Metric | Meaning | Example reading |
| --- | --- | --- |
| Request rate | Number of operations observed per second or per time interval | **checkout-api** receives 250 requests/second |
| Error rate | Percentage or count of operations with error status out of total operations | **payment.authorize** has 3% error spans |
| Duration | Distribution of operation processing time | P95 of **inventory.reserve** increased to 900 ms |

These metrics are typically computed from spans:

- Each matching span contributes to the operation/call count.
- Spans with a status or attribute indicating an error contribute to the error group according to the connector's rules.
- Span duration is recorded into a histogram to compute distributions and percentiles.

Error classification depends on how instrumentation sets span status and semantic attributes. If the application catches an exception and returns a successful response without recording the error on the span, metrics generated from spans may not reflect that business error. Conversely, if a failed retry attempt is recorded as an ERROR span while the operation ultimately succeeds, the span-based error count may differ from the business request failure rate. You must understand the counting unit of a metric before using it as an SLO.

### Rate

Rate indicates how many operations a service or operation is receiving and processing over a time period. It is useful for detecting traffic spikes/drops, abnormal traffic, or an operation that suddenly stops running.

Rate from spans is the number of spans observed by the connector. If a logical request creates multiple spans of the same type due to retries, the connector may count each span attempt depending on how instrumentation creates spans. Therefore, do not assume every call metric equals the number of requests users send into the system.

### Errors

Error metrics indicate the number or percentage of spans classified as errors. The condition may be based on span status, span kind, or attributes supported by the connector. If instrumentation does not mark errors consistently, the error rate will be unreliable.

When analyzing error rate, distinguish between:

- Errors on CLIENT spans when calling a dependency.
- Errors on SERVER spans when handling a request.
- Errors on individual retry attempts.
- Final errors of the logical operation or incoming request.

A single request can generate multiple ERROR spans. If the goal is the business request failure rate, identify which span represents that request and design an appropriate metric; do not sum all error spans and treat that as the number of failed requests.

### Duration and Percentiles

A duration histogram records span processing times. From the histogram, the metrics backend can compute or estimate percentiles such as P50, P90, P95, and P99.

- **P50** represents the median latency of the distribution.
- **P95** indicates that 95% of observations have a duration not exceeding that threshold.
- **P99** helps reveal the slow tail, but requires sufficient samples and appropriate histograms.

Percentiles are not averages. An operation with a low P50 but a very high P99 may have a subset of requests experiencing severe slowness. Conversely, when traffic is low, percentiles can fluctuate sharply due to a small sample size.

Histogram buckets determine the granularity of the distribution. If buckets are too coarse or do not cover the latency region you need to observe, percentiles will be less accurate. Choose buckets based on actual latency and SLO targets—for example, thresholds ranging from a few milliseconds to several seconds depending on the service type.

## SPM Architecture: From Spans to Monitor

Jaeger does not automatically turn trace storage into SPM metrics simply by enabling the Monitor tab. A pipeline must generate metrics from spans, send them to a metrics backend, and configure Jaeger Query to read from that backend.

General model:

~~~mermaid
flowchart TD
    A["Application / OpenTelemetry SDK"] -->|"OTLP traces"| B["OpenTelemetry Collector"]
    B --> C["Span Metrics Connector"]
    C --> D["Metrics pipeline"]
    D --> E["Prometheus exporter / remote write"]
    E --> F[("Prometheus or metrics backend")]
    B -->|"Trace exporter"| G["Jaeger v2"]
    G --> H[("Jaeger trace storage")]
    H --> I["Jaeger Query Extension"]
    F --> I
    I --> J["Jaeger UI: Monitor"]
    I --> K["Jaeger UI: Search / Trace"]
~~~

Each component has a specific role:

1. **Application** creates spans with appropriate resource attributes and status.
2. **OTLP receiver** receives traces from applications or agents.
3. **Span Metrics Connector** aggregates spans into metrics such as call counts and duration histograms.
4. **Metrics pipeline** processes and exports metrics to Prometheus or a compatible metrics backend.
5. **Jaeger trace pipeline** continues sending spans to trace storage.
6. **Jaeger Query Extension** reads traces from trace storage and reads SPM metrics from the metrics backend.
7. **Monitor tab** displays the service performance view based on metric queries.

Trace storage and metrics storage are two different types of backends. The fact that Jaeger Query can read traces does not mean metrics have been generated or that the metrics backend is ready.

## Generating Metrics from Spans with Span Metrics Connector

In OpenTelemetry Collector Contrib, the **Span Metrics Connector** receives spans from the traces pipeline and produces metrics for the metrics pipeline. The connector typically generates:

- A counter counting calls/spans.
- A histogram recording duration.
- Dimensions for grouping by service, operation, span kind, status, or selected attributes.

Illustrative configuration example:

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
  batch: {}

connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets:
          - 2ms
          - 5ms
          - 10ms
          - 25ms
          - 50ms
          - 100ms
          - 250ms
          - 500ms
          - 1s
          - 2s
          - 5s
    dimensions:
      - name: http.request.method
      - name: http.response.status_code

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true

  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger, spanmetrics]

    metrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
~~~

This is an illustrative configuration for an OpenTelemetry Collector Contrib deployment. The hostname **jaeger** must be resolvable from the Collector; **tls.insecure: true** is only suitable for test networks without TLS. In production, configure TLS and authentication according to your environment.

### Reading the Connector Configuration

| Component | Role |
| --- | --- |
| **receivers.otlp** | Receives traces via OTLP gRPC or HTTP |
| **processors.memory_limiter** | Limits memory and applies back-pressure when the Collector nears resource exhaustion |
| **processors.batch** | Batches data to reduce the number of exports |
| **connectors.spanmetrics** | Converts spans into counters and duration histograms |
| **dimensions** | Adds attributes used to group metrics |
| **exporters.otlp/jaeger** | Forwards traces to the Jaeger OTLP receiver |
| **exporters.prometheus** | Exposes a metrics endpoint for Prometheus to scrape |
| **pipelines.traces** | Sends spans to both Jaeger and the connector |
| **pipelines.metrics** | Receives metrics from the connector and exposes the Prometheus endpoint |

The connector must be declared both as an exporter of the traces pipeline and as a receiver of the metrics pipeline. If either side is missing, metrics are not passed from spans into the metrics pipeline.

Metric names and Prometheus normalization depend on the connector and exporter versions. Open the Collector's metrics endpoint to verify the actual metric names, labels, and histogram buckets before building dashboards or alerts on top of them.

### Choosing Dimensions with Reasonable Cardinality

Dimensions help group metrics by service, operation, status, or protocol. However, each dimension can increase the number of time series. Prioritize:

- **service.name** to distinguish services.
- **span.name** or operation name to distinguish operations.
- **span.kind** to separate CLIENT and SERVER when needed.
- **status.code** or an equivalent status attribute to classify errors.
- HTTP method or route template if endpoint-level breakdown is genuinely needed.

Avoid dimensions with unique or continuously changing values such as user ID, request ID, trace ID, session ID, and full URLs containing IDs. High cardinality increases Prometheus memory usage, storage footprint, and query cost.

Route names should be stable templates, such as **/orders/{orderId}**, instead of **/orders/12345**. Do not put personal data or tokens into labels.

## Configuring Prometheus as the Metrics Backend

Prometheus scrapes the endpoint provided by the Collector Prometheus exporter. Example configuration:

~~~yaml
scrape_configs:
  - job_name: otel-spanmetrics
    scrape_interval: 15s
    static_configs:
      - targets:
          - otel-collector:8889
~~~

The host **otel-collector** must be resolvable from Prometheus and port 8889 must be exposed on the internal network. When running on Kubernetes, create an internal Service for the metrics endpoint and configure Prometheus Operator or the corresponding scrape job.

Prometheus is responsible for scraping, storing time series, managing retention, and executing PromQL. The Collector exporter only exposes the data; it does not replace Prometheus storage. If using another Prometheus-compatible backend, verify how metrics are ingested and which endpoint Jaeger Query can query.

### Verifying That Metrics Are Generated

Before configuring Jaeger Monitor, verify:

1. The Collector receives traces and the traces pipeline has no errors.
2. The Span Metrics Connector is active and reports no configuration errors.
3. The Prometheus exporter endpoint returns metrics.
4. The Prometheus scrape target is in the UP state.
5. Prometheus has time series for the test service and operation.
6. The counter increments when sending new requests; the histogram receives corresponding durations.

If the Collector endpoint has metrics but Prometheus has no data, check the scrape target, network, and scrape errors. If the endpoint has no span-derived metrics, check whether the connector is wired into both the traces and metrics pipelines.

## Connecting Jaeger Query to the Metrics Backend

Jaeger v2 configures trace storage and metrics storage through the Jaeger Storage Extension. The Query Extension must reference the exact metrics backend name to read SPM data.

Example storage/query configuration:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_main:
        memory:
          max_traces: 100000

    metric_backends:
      metrics_prometheus:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    storage:
      traces: traces_main
      metrics: metrics_prometheus
    ui:
      config_file: /etc/jaeger/ui-config.json

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

The example uses memory storage for traces to illustrate backend naming; memory is not suitable for production or multiple independent query processes. In a real deployment, replace it with a persistent trace backend and configure connection, authentication, and index/namespace settings according to that backend. The metrics backend **metrics_prometheus** must point to the Prometheus instance receiving data from the Collector.

Two reference names must match:

- **jaeger_query.storage.traces** points to the trace backend declared under **jaeger_storage.backends**.
- **jaeger_query.storage.metrics** points to the metrics backend declared under **jaeger_storage.metric_backends**.

If Jaeger Query points to the wrong Prometheus instance or an incorrect endpoint, the Monitor tab may fail to load data even though another Prometheus instance has the metrics.

## Enabling the Monitor Tab in the Jaeger UI

The Monitor tab is a UI component for viewing service performance metrics. You can enable the Monitor menu in the UI configuration file:

~~~json
{
  "monitor": {
    "menuEnabled": true
  }
}
~~~

The file path is referenced in Jaeger Query:

~~~yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/ui-config.json
~~~

Ensure the JSON file is mounted at the exact path and the Jaeger process has read permissions. If the UI config file already contains other settings, add **monitor.menuEnabled** to the existing object instead of replacing the entire configuration.

Enabling the menu only makes the Monitor tab appear in the interface. It does not automatically create the Span Metrics Connector, start Prometheus, or generate RED data. For the tab to display numbers, all three parts must be in place: the span metrics pipeline, the metrics backend, and Jaeger Query metrics storage.

## What Does the Monitor Tab Help Operators Do?

Monitor provides a per-service and per-operation view to identify where to investigate. Depending on the Jaeger UI version and backend data, the interface can display:

- Request/call traffic over time.
- Error count or error rate.
- Duration distribution and percentiles.
- A list of operations for the service along with their corresponding performance metrics.
- Time ranges with abnormal signs to pivot into traces.

A typical workflow:

1. Open Monitor and select the service to observe.
2. Select the time range where an alert or user report occurred.
3. Compare rate, errors, and duration to identify the type of anomaly.
4. Select the operation with an increased error rate or latency.
5. Use Search/Trace to open representative traces within the same time range.
6. Read the timeline, span status, dependencies, and events to find the root cause.
7. Cross-check logs and infrastructure metrics before drawing conclusions.

For example, Monitor shows **checkout-api** has a stable request rate, while the P95 of **POST /checkout** jumped from 250 ms to 1.4 seconds. The operator opens a trace for that operation and sees a CLIENT span calling **payment-service** taking nearly one second. They then inspect payment-side traces and provider metrics to identify timeouts, retries, or rate limits.

Monitor helps narrow down the scope; traces explain what happened within a single request. The two views complement each other.

## SPM Is Not Infrastructure Metrics

Metrics generated from spans describe operation performance at the application/service level. They do not by themselves provide complete information about CPU, memory, disk, network, thread pools, or connection pools.

| Need | Appropriate data source |
| --- | --- |
| Request rate, error rate, operation duration | Span Metrics Connector / SPM |
| CPU, memory, disk, network | Node exporter, kube-state-metrics, or infrastructure metrics |
| JVM heap, GC, threads | Java runtime metrics or JMX instrumentation |
| Database connections, locks, replication | Database metrics exporter |
| Exception details and fine-grained events | Log backend |
| Request path and slow dependencies | Jaeger traces |

Prometheus can store both span-derived metrics and infrastructure metrics, but metric names and labels must be kept clear. The Monitor tab focuses on service performance derived from spans; combined infrastructure dashboards are typically built in Grafana or a corresponding metrics tool.

## How Sampling Affects SPM

SPM only aggregates the spans that the Span Metrics Connector receives. If SDK head-sampling drops most traces before sending them, metrics generated from spans will reflect the sampled subset rather than all traffic.

For example, if the SDK sends only 10% of traces and the connector counts the received spans, the span-derived request rate may be significantly lower than actual traffic. If sampling is biased toward errors or latency, the error rate and duration distribution may also be skewed.

With tail sampling, the connector's position in the pipeline also matters. If the connector only receives spans after the tail-sampling processor, metrics are computed over the retained traces. If you need SPM to represent all spans, design a separate pipeline so the connector receives data before selective sampling or use a metrics branch that is not dropped by tail sampling.

Do not use SPM call counts as exact total request counts if an upstream pipeline applies sampling or filtering. For formal SLOs and official request/error rates, use metrics instrumented directly at the application/server or an unsampled statistical source; use SPM to observe and investigate service performance within the scope of data the connector receives.

## Data Quality and Limitations to Understand

### Inconsistent Instrumentation

If one service creates spans for every request while another service only instruments certain routes, SPM cannot be compared directly across services. Standardize instrumentation at HTTP/RPC boundaries and set **service.name** consistently.

If a request creates both a CLIENT span and a SERVER span for the same call, the connector may count both spans. When comparing call counts, identify the **span.kind** dimension and the counting unit in use. Do not sum CLIENT and SERVER metrics and treat that as incoming request count.

### Status Does Not Fully Reflect Business Errors

A service can return HTTP 200 while the response body indicates a business failure. If instrumentation does not set an appropriate span status or custom attribute, SPM may treat the span as successful. Conversely, a failed attempt where a subsequent retry succeeds can make the error span count higher than the failed business request count.

Clearly define which errors need tracking and ensure instrumentation records status/attributes consistently. For business metrics, create dedicated metrics from application logic instead of deriving everything from spans.

### Histograms and Percentiles

Histogram buckets must match the service's latency profile. Buckets with overly wide intervals cannot distinguish small variations around an SLO threshold. Overly granular buckets increase series count and storage cost. Set buckets according to actual latency ranges and verify percentile accuracy.

Percentiles computed from histograms can be bucket-based estimates. When traffic is low, P99 can fluctuate wildly or lack sufficient samples. Display observation counts alongside percentiles whenever possible so operators can assess reliability.

### Cardinality and Retention

Each label combination creates a time series. Adding **user.id**, **trace.id**, full URLs, or request IDs to dimensions can cause the series count to grow rapidly. Keep dimensions to service, operation, kind, status, and a few attributes with bounded value sets.

Metrics retention and trace retention are two separate policies. Jaeger trace storage may retain traces for one period, while Prometheus retains SPM metrics under its own retention policy. When traces expire while metrics remain, Monitor can still show that a service was slow; however, old traces can no longer be opened if trace storage has deleted the data.

## Diagnosing When the Monitor Tab Is Empty or Inaccurate

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Monitor tab not visible | UI config has not enabled the menu or the file was not loaded | Check **monitor.menuEnabled**, config path, and Jaeger Query logs |
| Tab exists but shows no metrics | Metrics backend not configured or **storage.metrics** references wrong name | Check **jaeger_storage.metric_backends** and **jaeger_query.storage.metrics** |
| Prometheus has no span metrics | Connector not wired into traces/metrics pipelines | Check connector in traces exporters and metrics receivers |
| Prometheus target DOWN | Collector endpoint unreachable or exporter port not open | Check scrape target, Service, DNS, and port |
| Metrics exist but service/operation missing as expected | Missing **service.name**, different operation name, or unsuitable dimensions | Check resource attributes, span name, and labels |
| Request rate lower than actual traffic | Head sampling, tail sampling, or filter dropping spans before connector | Check sampler and connector position in the pipeline |
| Unusually high error rate | Failed retry attempts counted separately or status instrumentation does not reflect final request | Distinguish CLIENT/SERVER, attempts, and logical operations |
| Percentiles jump erratically | Too few samples, unsuitable histogram buckets, or traffic bursts | Check count, buckets, and time range |
| Monitor query errors | Query Extension cannot reach Prometheus or query timeout | Check endpoint, authentication, network, and query service logs |
| Metrics disappear earlier than traces or vice versa | Retention differs between the two backends | Check Prometheus retention and trace storage TTL |

Diagnostic order:

1. Verify UI config enables the Monitor menu.
2. Verify Jaeger Query references the correct metrics backend.
3. Open Prometheus and look for time series generated from spans.
4. Check that the Collector receives spans and the Span Metrics Connector exports metrics.
5. Check Prometheus scrape targets, queries, and retention.
6. Cross-check **service.name**, span name, kind, status, and dimensions.
7. Check sampling/filtering before the connector to understand what dataset is being aggregated.
8. Open representative traces to verify that abnormal metrics correspond to actual spans.

## Best Practices When Operating SPM

- Standardize **service.name**, operation names, and instrumentation across services.
- Use the Span Metrics Connector or an equivalent component to generate RED metrics from spans.
- Connect Jaeger Query to the exact Prometheus/metrics backend receiving the data.
- Enable Monitor in the UI config after the metrics pipeline is ready.
- Choose histogram buckets according to the latency profile and SLO of each service group.
- Keep dimensions low-cardinality; do not put unique IDs or sensitive data into labels.
- Clearly define whether metrics count CLIENT spans, SERVER spans, or logical operations.
- Evaluate the impact of head sampling, tail sampling, and filters on SPM representativeness.
- Use the metrics backend for alerting and SLOs; use Monitor to find services/operations to investigate.
- Open traces from abnormal operations to locate error spans, retries, timeouts, and slow dependencies.
- Independently monitor the health of the Collector, Prometheus, trace storage, and Jaeger Query.
- Manage metrics retention and trace retention independently according to operational requirements.

## References

- [Jaeger v2 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [OpenTelemetry Collector Contrib – Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [Prometheus – Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/)
- [OpenTelemetry – Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
