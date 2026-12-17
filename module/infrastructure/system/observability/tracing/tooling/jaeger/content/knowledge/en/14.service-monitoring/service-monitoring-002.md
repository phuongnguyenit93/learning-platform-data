# RED Metrics: Request Rate, Error Rate, and Duration

When monitoring a service, three fundamental questions need to be answered: how many requests is the service processing, how many requests are failing, and how long do requests take to complete? The RED metrics suite (Rate, Errors, Duration) focuses on those three dimensions. RED helps quickly detect an overloaded service, rising error rate, or degrading latency; traces in Jaeger help drill down from the high-level signal to specific requests and spans.

In the Jaeger v2 module, traces are ingested via OpenTelemetry/OTLP, processed in pipelines, and stored for querying. Jaeger provides distributed context at the trace/span level. RED metrics are typically collected using the OpenTelemetry Metrics SDK or framework instrumentation, then sent to a metrics backend such as Prometheus. You can use metrics to detect anomalies and use Jaeger traces to investigate root causes. Do not assume that storing traces in Jaeger automatically produces a complete RED metrics suite or that the number of stored traces equals the actual request count.

## 1. What Are the Three RED Metrics?

| Component | Question | Common unit | Meaning |
|---|---|---|---|
| Rate | How many requests does the service handle per unit of time? | requests/second (req/s) | Measures load and traffic trends |
| Errors | How many requests fail or produce an unexpected outcome? | error/s and error rate (%) | Measures service reliability |
| Duration | How long does a request take to complete? | milliseconds or seconds | Measures performance and latency |

RED is typically computed per service and normalized operation/route. It can be broken down by HTTP method, RPC type, or business group, but dimensionality must be kept under control so the metrics backend does not generate excessive time series.

## 2. Rate – Request Throughput

Rate is the number of requests processed over a time interval. With a monotonically increasing counter, the rate is typically calculated as the counter increment divided by the observation window. In Prometheus, the rate() function estimates the per-second rate of increase of a counter over the selected window.

For example, a service receiving 3,000 requests in 5 minutes has an average rate of approximately 10 requests/second. Rate can spike sharply in a short interval even while the 5-minute average remains low, so dashboards commonly use multiple windows such as 1 minute, 5 minutes, and 1 hour depending on monitoring goals.

Measure Rate at the server/inbound boundary to answer how many requests the service receives. You can also measure client/outbound rate to know how often the service calls dependencies. The two figures serve different purposes: a single inbound request may trigger multiple outbound requests due to fan-out or retries.

Ways to analyze Rate:

- Compare current values against hourly/daily baselines to spot traffic spikes or abnormal drops.
- Break down by service and operation to pinpoint where load increased.
- Compare inbound requests against outbound requests to detect increased fan-out or retries.
- Track active in-flight requests alongside rate to identify service saturation.
- Cross-check with CPU, memory, connection pools, and queue depth to understand serving capacity.

A sudden drop in rate does not necessarily mean the system is healthier. Clients may not be sending requests, the gateway may be failing, the service may not be receiving traffic, or telemetry may be lost. Compare against metrics from layers before and after the service.

## 3. Errors – Error Count and Error Rate

Errors measure the number of requests with a failed outcome as defined by the service. You can track both errors per second and error rate over total requests:

\[
\text{Error rate} = \frac{\text{Error requests}}{\text{Total requests}} \times 100\%
\]

For example, if a service handles 2,000 requests in 5 minutes and 40 requests are classified as errors, the error rate is 2%. Display both error rate and error count: the rate can appear high when traffic is very low, while the absolute error count can surge when traffic is heavy even if the rate stays unchanged.

The error definition must match application semantics:

- For HTTP, 5xx can be treated as server errors; 4xx must be classified according to business rules because some codes are valid outcomes such as validation or authorization.
- For gRPC, status codes must be classified according to the service contract; not every non-OK status has the same operational meaning.
- For messaging, distinguish among retried, dead-lettered, rejected, or retry-succeeded messages.
- For business operations, an HTTP 200 may still contain a domain-level failure; a separate metric is needed if that matters.

Do not simply count spans with status ERROR and call that the failed request count. One request may produce multiple error spans; conversely, an error may be represented on the root span without appearing on child spans. RED Errors should be instrumented at the request boundary or derived from a metric with clear semantics.

## 4. Duration – Request Latency

Duration measures the time from when a request starts until it completes at a defined boundary. For an HTTP server, this is usually server-side request processing time. For a client, duration may include network wait, server time, and response time. Set clear metric names and measurement boundaries to avoid comparing two different kinds of duration.

Do not track only the average. An average can hide a group of very slow requests. Use histograms to compute percentiles such as:

- p50: half of requests complete faster than or equal to this value.
- p90: 90% of requests complete faster than or equal to this value.
- p95: 95% of requests complete faster than or equal to this value.
- p99: 99% of requests complete faster than or equal to this value.

For example, a p50 of 80 ms with a p99 of 2,500 ms indicates that most requests are fast, while a small group experiences very high latency. In that case, examine distributions by route, dependency, deployment zone, or version.

Histograms store observation counts in buckets along with the total count, allowing the metrics backend to aggregate data across multiple instances. Summaries/quantiles computed independently on each instance are usually difficult to aggregate accurately into a service-wide percentile; choose the instrument type suited to your metrics backend.

## 5. Instrumenting RED with OpenTelemetry Metrics

OpenTelemetry provides a metrics API for applications to record request counts and durations. Modern HTTP semantic conventions define metrics such as http.server.request.duration (histogram, unit seconds) along with attributes describing method, route, status code, and server address. Metric names emitted to the backend may be normalized differently by the exporter or Prometheus translation; verify the actual names on the metrics endpoint.

A conceptual instrumentation pattern:

1. Increment a counter when a request completes at the server boundary.
2. Record duration into a histogram in seconds.
3. Attach low-cardinality attributes such as service, route template, method, and outcome.
4. Classify outcomes into success/error according to an agreed convention.
5. Export metrics to the metrics backend via OpenTelemetry Collector or an appropriate exporter.

Illustrative Java code example showing how to create a counter and histogram with the OpenTelemetry Metrics API:

    import io.opentelemetry.api.OpenTelemetry;
    import io.opentelemetry.api.common.Attributes;
    import io.opentelemetry.api.metrics.DoubleHistogram;
    import io.opentelemetry.api.metrics.LongCounter;
    import io.opentelemetry.api.metrics.Meter;

    public final class RequestMetrics {
        private final LongCounter requests;
        private final DoubleHistogram duration;

        public RequestMetrics(OpenTelemetry openTelemetry) {
            Meter meter = openTelemetry.getMeter("com.example.orders");
            this.requests = meter.counterBuilder("http.server.requests")
                .setDescription("Completed inbound HTTP requests")
                .setUnit("{request}")
                .build();
            this.duration = meter.histogramBuilder("http.server.request.duration")
                .setDescription("Inbound HTTP request duration")
                .setUnit("s")
                .build();
        }

        public void record(String method, String route, String outcome,
                           double durationSeconds) {
            Attributes attributes = Attributes.builder()
                .put("http.request.method", method)
                .put("http.route", route)
                .put("request.outcome", outcome)
                .build();
            requests.add(1, attributes);
            duration.record(durationSeconds, attributes);
        }
    }

This is an API example to illustrate instrumentation; in real applications, prefer built-in HTTP server instrumentation from the Java agent or framework to avoid double counting. If the framework already emits request/duration metrics, do not add a manual counter at the same boundary without defining how to reconcile them. Custom instrument names must also follow organizational naming conventions and must not be confused with standard semantic convention names.

## 6. Cardinality: Choosing Just Enough Labels

The metrics backend creates one time series per unique label combination. Attaching values that vary per request can cause the number of time series to grow very rapidly.

Typically suitable labels:

- service.name or a stable service label.
- http.request.method.
- Normalized http.route, e.g., /orders/{orderId} instead of /orders/839102.
- http.response.status_code or outcome group.
- deployment.environment.name.

Avoid using high-cardinality values as labels:

- User ID, order ID, session ID, or request ID.
- Full URLs containing query strings or dynamic IDs.
- Trace ID or span ID.
- Exception messages, full SQL queries, or arbitrary text.

Trace IDs should be used to link metrics with traces via exemplars if the metrics backend and instrumentation support them. Do not add trace IDs as a label on counters/histograms because each request could create a separate series.

## 7. PromQL RED Query Examples

Assume the metrics backend receives counter http_server_requests_total with labels service, route, and outcome, along with histogram http_server_request_duration_seconds_bucket. Metric and label names in the examples are illustrative conventions; replace them with the actual names produced by your exporter.

**Rate – requests per second:**

    sum by (service) (
      rate(http_server_requests_total[5m])
    )

**Errors – error rate by service:**

    sum by (service) (
      rate(http_server_requests_total{outcome="error"}[5m])
    )
    /
    sum by (service) (
      rate(http_server_requests_total[5m])
    )

**Duration – p95 by service:**

    histogram_quantile(
      0.95,
      sum by (service, le) (
        rate(http_server_request_duration_seconds_bucket[5m])
      )
    )

**Duration – p99 by route:**

    histogram_quantile(
      0.99,
      sum by (service, route, le) (
        rate(http_server_request_duration_seconds_bucket[5m])
      )
    )

When aggregating histograms, preserve the bucket label le in sum by. If using native histograms or another backend, query syntax may differ. Error rate must also handle cases where total requests equal zero so dashboards do not display misleading values.

## 8. RED for Inbound and Outbound Dependencies

A service may receive one request while making multiple outgoing calls. Separate the two groups:

| Metric group | Measurement boundary | Used for |
|---|---|---|
| Server RED | Requests entering the service | Measuring load, reliability, and latency as seen by callers at that service |
| Client RED | Outgoing calls to services/dependencies | Measuring which dependencies are called heavily, failing, or slow |

For example, checkout-service receives 100 requests/second, but each request calls inventory twice and payment once. The client call rate can be 300 calls/second even though the server request rate is only 100 requests/second. If retries increase, outbound rate can rise while inbound rate stays flat.

Do not add server request rate and client call rate into a single traffic total. They measure different boundaries and may count both sides of the same call. During an investigation, use server RED to identify the affected service, then use client RED and traces to identify the dependency involved.

## 9. Combining RED Metrics with Jaeger Traces

Metrics and traces serve two complementary purposes:

- RED metrics tell you which service/operation has an issue, when it started, and how many requests are affected.
- Traces tell you which spans a specific request traversed, which dependency was slow or errored, and how parent-child relationships look.

Typical linking flow:

    Application and OpenTelemetry
       |                         |
       | Metrics                 | Traces via OTLP
       v                         v
    Prometheus              Jaeger v2
       |                         |
       v                         v
    Dashboard/alert  ---->  Select representative traces
                                 |
                                 v
                          Analyze spans/dependencies

Example investigation workflow:

1. A dashboard shows p95 for POST /orders rose from 200 ms to 1,400 ms.
2. The route's error rate also increased from 0.2% to 4%.
3. Filter traces in Jaeger by the corresponding service, operation, and time range.
4. Open several error traces and slow traces; inspect payment, inventory, or database spans.
5. Compare multiple traces to identify dependencies with recurring issues.
6. Cross-check dependency metrics and logs by trace ID to confirm the root cause.

If the metrics backend supports exemplars, histogram observations can carry a trace ID to open the corresponding trace. Exemplars link selected metric observations to sample traces; they do not turn all metrics into traces and do not guarantee every request has an exemplar.

## 10. How Does Sampling Affect RED?

RED metrics instrumented independently of trace sampling can count every request, including requests not selected for tracing. This is the preferred model for Rate, Errors, and Duration at the service level.

If RED is computed from sampled traces, numbers can be biased:

- Proportional head sampling can produce estimates if the policy is truly random and sampling metadata is available, but sampling error still remains.
- Tail sampling that prioritizes errors/slowness makes the retained trace set no longer representative of the request distribution; error rate or p95 computed from this set may be inflated.
- Filters in the Collector can drop a group of spans or traces by condition, making data from trace storage no longer equivalent to incoming traffic.
- Traces missing spans due to exporter or context propagation failures can skew dependency analysis.

Therefore, do not divide the number of traces in Jaeger by time and call it the overall request rate. Use counter/histogram metrics instrumented at the request boundary to compute RED; use selected traces for detailed investigation.

## 11. Choosing Appropriate Time Windows and Percentiles

The query window affects how fluctuations are seen:

- Short windows react quickly to spikes but can be noisy when traffic is low.
- Long windows are smoother but can hide brief incidents.
- p50 describes typical experience; p95/p99 reveal tail latency.
- When traffic is low, p99 can fluctuate widely due to small sample counts.

Use windows matched to dashboard refresh rates and incident detection times. When setting alerts, combine thresholds with a sustained duration (for duration) and minimum request volume conditions if needed to avoid alerts triggered by a few isolated requests.

## 12. Using RED as SLIs and Tracking SLOs

RED can provide service-level metrics to construct Service Level Indicators (SLIs):

- Availability/error SLI: proportion of requests succeeding according to the business definition.
- Latency SLI: proportion of requests completing below a time threshold.
- Traffic: context to understand the denominator and impact scope.

Example SLO: 99.9% of valid requests complete successfully over 30 days; or 95% of requests to a route complete under 300 ms. Clearly define which requests are in scope, which error codes count, and how client-canceled requests are handled.

An error budget is the portion of requests allowed to miss the SLO during the period. When the error budget burns rapidly, operations teams may prioritize stabilizing the service over shipping risky changes. Jaeger supports investigating sample traces of failed/slow requests; the metrics backend provides the denominator and trends to evaluate SLOs.

## 13. Common Mistakes When Implementing RED

| Symptom | Possible cause | Remediation |
|---|---|---|
| Request rate is double the expected value | Counting both inbound and outbound or duplicate instrumentation | Choose the server boundary for request rate and check for duplicate instrumentation |
| Error rate abnormally high | Classifying all 4xx or all non-OK gRPC statuses as errors | Define errors according to business and protocol semantics |
| p95/p99 lower than real experience | Histogram lacks suitable buckets or only measures a subset of requests | Check buckets, instrumentation, and sampling/filters |
| Metrics cardinality spikes | Attaching user ID, request ID, trace ID, or dynamic URLs as labels | Use route templates and low-cardinality labels |
| RED from traces differs from metrics | Trace sampling or tail policy makes the sample unrepresentative | Use independent metrics to compute overall RED |
| A service has no metrics | Instrumentation not enabled, exporter failing, or scrape failing | Check SDK, Collector/exporter, and metrics backend |
| Client latency high while server is low | Network, queue, proxy, or queuing time before the server | Cross-check client/server spans and intermediate infrastructure |
| Dashboard has rate but lacks errors | Metric lacks outcome/status or classification policy is missing | Add a stable outcome attribute at the request boundary |

## 14. Best Practices

- Instrument RED at the server request boundary and separately distinguish client/dependency metrics.
- Define consistently what constitutes a failed request across HTTP, gRPC, and business logic.
- Use counters for request counts and histograms for duration; track p50, p95, and p99 appropriately.
- Use route templates and low-cardinality labels; do not use trace ID/request ID as labels.
- Track both error rate and error count to avoid misinterpretation when traffic changes.
- Use unsampled metrics as the primary SLI source; use Jaeger traces to investigate specific requests.
- Link metrics to traces via exemplars if the backend supports them.
- Separate inbound server rate and outbound client call rate to avoid double counting.
- Organize dashboards by service/operation/environment and standardize time windows.
- Verify instrumentation does not emit duplicate metrics or spans at the same boundary.
- Monitor exporters, scrape failures, and missing series to distinguish a service with zero traffic from lost telemetry.

## 15. Summary

RED consists of Rate (request throughput), Errors (error count/rate), and Duration (request duration). Rate indicates load, Errors reflect reliability, and Duration shows latency experience; counters and histograms at the request boundary should be used to collect these metrics. Classify errors according to service semantics, track percentiles, and keep label cardinality low.

In the Jaeger v2 architecture, OpenTelemetry Metrics provides RED to the metrics backend, while OTLP traces are sent to Jaeger for span and dependency analysis. Do not use sampled trace counts as the overall request rate or error rate. Use RED to detect abnormal services/operations, select representative traces in Jaeger to investigate, and cross-check metrics, logs, and span details to confirm the root cause.
