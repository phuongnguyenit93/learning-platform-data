# Distinguishing Jaeger Health Monitoring from Application SPM

When operating Jaeger v2, you must monitor two different targets: the Jaeger system itself and the performance of the services observed by Jaeger. Jaeger health monitoring tells you whether the receiver, processor, exporter, Query service, and storage are operating stably. Service Performance Monitoring (SPM) uses span data to describe application traffic, errors, and latency by service or operation. The two perspectives are related, but they do not replace each other.

For example, Jaeger can be healthy while the checkout application continuously returns HTTP 500. Conversely, the application may be processing requests quickly while the Jaeger exporter is failing and traces are not being saved. If you look at only one dashboard, the operations team can easily misdiagnose the root cause. You need separate dashboards, alerts, and investigation workflows for each layer, then correlate them by service, time, and trace.

## 1. Two Different Operational Questions

Jaeger health monitoring answers: **is the system for ingesting, processing, storing, and querying telemetry working properly?**

SPM answers: **how are the observed services serving requests in terms of traffic, error rate, and latency?**

~~~text
                     Telemetry from applications
                               |
                               v
                          OTLP receiver
                               |
                               v
                        Processor pipeline
                         /          \
                        /            \
                       v              v
               Trace storage     Span metrics
                       |              |
                       v              v
                 Jaeger Query    Metrics backend
                       |              |
                       v              v
                  Trace UI        SPM panels

Jaeger self-monitoring observes the receiver, processor, exporter,
Query service, storage, and the resources of the process itself.
~~~

SPM is typically built by converting spans into metrics—for example via the OpenTelemetry span metrics connector—and writing those metrics to the backend that Jaeger Query/UI is configured to use. Self-monitoring collects telemetry emitted by the Jaeger/Collector process itself. Both streams can be scraped or stored in the same metrics backend, but their labels and semantics must be kept separate.

## 2. What Is Jaeger Health Monitoring?

Jaeger health monitoring focuses on the operational capability of the components in the system:

- **Receiver:** whether it receives OTLP requests and spans; whether it refuses them or encounters decode errors.
- **Processor:** whether it drops spans, hits memory limiter saturation, builds batch backlogs, or encounters processing errors.
- **Exporter:** whether it can send spans to storage or Kafka; whether retries and queue depth are increasing.
- **Storage:** whether the backend is available, has sufficient capacity, and can write/read.
- **Query service:** whether it responds to queries within an acceptable time.
- **Runtime:** whether the process has sufficient CPU, memory, file descriptors, network, and threads/goroutines.
- **Kubernetes:** whether Pods are Ready, restarting repeatedly, OOMKilled, or experiencing volume errors.

These signals help answer whether Jaeger is stably accepting and serving traces. They do not directly tell you whether the application is serving requests well.

### Health, Readiness, and Liveness

Three concepts are often confused:

- **Liveness:** whether the process is still alive and able to continue running. If the probe fails, Kubernetes may restart the container.
- **Readiness:** whether the instance is ready to receive new traffic. If the probe fails, the Pod is typically removed from serving endpoints.
- **Component health check:** status checking according to the mechanism provided by the extension or service.

A successful liveness probe does not prove that storage can write traces. A successful readiness probe also does not prove that a newly received trace has been indexed and can be found. To verify end-to-end behavior, you need synthetic traces or a separate test from OTLP through to Query.

Jaeger v2 uses the OpenTelemetry Collector component architecture; the health-check extension, admin endpoints, and telemetry metrics depend on configuration and image version. Do not assume the port or path of a health endpoint without verifying the actual config.

## 3. Metric Groups to Monitor for Jaeger

Specific metric names vary by Collector version, Jaeger distribution, and exporter. Explore the metrics endpoint of the running image and select metrics with the corresponding semantics. Operationally, group them as follows:

| Group | Signals to monitor | Meaning |
|---|---|---|
| Receiver | Accepted/refused spans, request failures, request latency | Whether ingestion can receive data |
| Processor | Dropped spans, memory limiter refusals, batch state | Whether data is being dropped or bottlenecked mid-pipeline |
| Exporter | Sent spans, send failures, retries, queue size/capacity | Whether spans are leaving the Collector to the backend |
| Storage | Write/read latency, errors, connection pool, disk usage | Whether the backend has sufficient capacity to write and serve queries |
| Query | Request rate, latency, error rate, timeout | Whether users can query traces |
| Runtime | CPU, memory, GC, file descriptors, restarts | Whether the process is under resource pressure |
| Kafka (if used) | Produce errors, consumer lag, under-replicated partitions | Whether the buffer can receive and forward data in time |

Pay particular attention to the gap between spans accepted by the receiver and spans successfully sent by the exporter. A continuously growing gap can indicate a queue backlog, processor drops, or exporter failure. Use component-specific metrics and account for batching, retries, sampling, and pipeline branches before reconciling counts.

## 4. What Is Application SPM?

Service Performance Monitoring is a performance view by service, operation, or request group. SPM typically focuses on RED signals:

- **Rate:** number of requests or operations per unit of time.
- **Errors:** count or rate of failed requests/spans.
- **Duration:** processing time, usually expressed via histograms and percentiles.

In the Jaeger ecosystem, SPM can use span metrics generated from the trace pipeline. Spans contain information about service, operation, span kind, status, start/end timestamps, and attributes. A connector or processor converts that information into metrics so a metrics backend can query it.

SPM helps answer:

- Which service is receiving the most requests?
- Which operation has an increasing error rate?
- How are the service's p50, p95, or p99 latencies changing?
- Which service or operation are errors concentrated in?
- When did the incident start?

SPM is not a Jaeger health metric. A chart showing a request rate of 0 could mean the application has no traffic, spans are not being sent, sampling dropped them, the connector is broken, or the metrics backend cannot scrape them. Cross-check against self-monitoring and pipeline logs.

## 5. How Are RED Metrics Generated from Spans?

Each span represents a unit of work with a start time, end time, and context. From spans, the system can generate:

- A counter incremented by the number of spans/requests in the defined group.
- An error counter when a span has status ERROR or matches the chosen error rule.
- A histogram recording duration across buckets.

A conceptual model:

~~~text
Span
  +-- service.name
  +-- span.name / operation
  +-- span.kind
  +-- status
  +-- start_time
  +-- end_time
          |
          v
    Span metrics connector
          |
          +-- request count
          +-- error count
          +-- duration histogram
          |
          v
     Metrics backend
          |
          v
      Jaeger SPM
~~~

Duration is computed from the span's start and end timestamps. You must standardize which spans represent a request for that service. For example, a SERVER span usually reflects the time a service spends handling an incoming request; a CLIENT span reflects an outbound call. If you sum both types indiscriminately, the dashboard may count a single request multiple times.

Not every span is a request. Internal spans, background jobs, messaging consumers, or database clients have different semantics. Choose the appropriate span kind and operation so SPM accurately reflects the workload.

## 6. Span Metrics Configuration Flow

In the OpenTelemetry Collector, the span metrics connector can receive spans from the traces pipeline and emit metrics to the metrics pipeline. The configuration below illustrates the wiring structure; exact field names, component availability, and schema must match the Collector/Jaeger v2 image version in use.

~~~yaml
connectors:
  spanmetrics:
    namespace: traces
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
      - name: deployment.environment.name

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

This example only shows the flow from traces to span metrics and then to the metrics exporter. For Jaeger UI to display SPM, you must configure metrics storage/query integration according to the exact Jaeger v2 release and supported metrics backend. Having only the connector and a Prometheus scrape endpoint does not automatically ensure the SPM panel is enabled.

Verify the following points:

1. The Jaeger v2 image contains the required spanmetrics connector and metrics exporter.
2. The traces pipeline sends spans to the connector.
3. The metrics pipeline receives output from the connector.
4. The metrics backend scrapes or receives metrics successfully.
5. Jaeger Query/UI is configured to point to the appropriate metrics backend.
6. Metric names and labels match the queries/dashboards.
7. Sampling/filtering does not distort the meaning of the figures.

## 7. How Does Sampling Affect SPM?

SPM is computed from the spans observed by the connector. If a span is dropped before reaching the connector, the metrics cannot count that span. This can make the request rate and error rate lower than actual traffic.

For example:

- Head sampling drops a fraction of traces right at the SDK; the Collector never receives those spans.
- Tail sampling keeps traces conditionally after all spans have arrived; if spanmetrics sits after the tail sampling processor, the connector only sees the kept traces.
- A filter processor can drop certain services or span kinds before the connector receives the data.

If you need RED metrics representing all traffic, design the pipeline so span metrics are generated from the full span stream before intentional sampling/dropping, or use direct application metrics instrumentation as the primary RED source. In the Collector, the connector receives data at the exporters position of a traces pipeline after the processors in that pipeline; therefore, pipeline order and branching determine which spans the connector sees.

Do not assume a fixed sampling rate can be used to scale all metrics back up. Tail sampling usually retains data conditionally, making the sample non-random; multiplying by a sampling ratio can produce wrong estimates. Clearly document whether the dashboard is based on all requests or only sampled spans.

## 8. Cardinality and Dimensions of Span Metrics

Each label/dimension creates additional time series in the metrics backend. If a dimension has too many unique values, cardinality and metrics storage grow rapidly, queries slow down, and the backend can become overloaded.

Commonly useful dimensions:

- service name.
- normalized operation/span name.
- span kind.
- deployment environment.
- HTTP method.
- HTTP status code or status group.

High-cardinality risk dimensions:

- trace ID and span ID.
- user ID, session ID, or customer ID.
- full URL with path parameters.
- query string.
- request ID.
- verbatim SQL statements.
- custom exception messages.

Do not put trace IDs into metric labels. Trace IDs have very high uniqueness and are suitable for looking up traces, not as metric dimensions. If you need to navigate from a metric to a trace, use exemplars or a linking mechanism supported by the metrics backend.

Normalize operations and routes. For example, use `/orders/{orderId}` instead of `/orders/938471`, so requests to the same endpoint are grouped into a single time series.

## 9. Reading Latency Histograms and Percentiles

SPM typically displays p50, p95, and p99 from duration histograms. A percentile indicates the boundary below which a given percentage of observations fall within the measurement window:

- p50 reflects the median.
- p95 reflects requests slower than the majority of traffic.
- p99 helps reveal tail latency, though it is sensitive to sample count and bucket boundaries.

Do not use averages as a substitute for percentiles when investigating tail latency. A small number of very slow requests can be masked by the average.

A conceptual PromQL example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(traces_spanmetrics_duration_bucket[5m])
  )
)
~~~

The metric and label names in the example must be replaced with the actual names produced by your connector/exporter. Verify the duration unit, temporality, and bucket boundaries before using them. If the metric stores milliseconds while the dashboard assumes seconds, charts will be off by a scaling factor.

Bucket boundaries must cover the actual latency distribution. If all requests fall into one large bucket, p95 will not be accurate enough. If there are too many buckets, cardinality and storage costs increase.

## 10. Self-Monitoring and SPM Dashboards Should Be Layered Separately

An operations dashboard can have two separate panel groups:

| Jaeger health dashboard | Application SPM dashboard |
|---|---|
| OTLP accepted/refused spans | Request rate by service |
| Exporter send failures | Error rate by service/operation |
| Exporter queue depth/capacity | p50/p95/p99 duration |
| Storage write latency/errors | High-latency operations |
| Query API latency/errors | RED comparison across environments |
| CPU, memory, restarts, disk | Services with anomalous traffic |
| Kafka lag (if applicable) | Dependencies/operations to investigate |

The health dashboard tells you whether the pipeline can process telemetry. The SPM dashboard tells you whether application workloads are healthy. During an incident, open both over the same time range.

For example:

- SPM shows `payment-api` error rate rising, while Jaeger health is normal: focus on traces, downstream dependencies, and the application.
- SPM drops to 0 at the same time exporter failures rise: metrics data may be lost due to the ingestion pipeline.
- SPM is normal while Query latency rises: the problem may lie in the storage/query path, not the application.
- Jaeger Pods restart and exporter queue grows: check for potential trace loss even while the application remains healthy.

## 11. Alerts for Jaeger Health

Alerts should reflect the ability to ingest and serve traces:

- Receiver refused spans increasing abnormally.
- Sustained exporter send failures.
- Queue utilization near capacity or rising enqueue failures.
- Storage write latency/errors exceeding thresholds.
- Query API error rate or latency increasing.
- Increasing Pod restarts/OOMs.
- Disk or PVC nearly full.
- Kafka consumer lag exceeding the outage budget.
- Health/readiness probes failing.

Alerts should include a runbook along with component, instance, namespace, and backend details. Avoid alerting solely on a single process metric like high CPU without observable impact.

## 12. SPM Alerts for Applications

SPM can support RED alerting:

- Error ratio exceeding a threshold over a sufficiently long window.
- p95 or p99 duration rising relative to baseline.
- Request rate dropping abnormally when the service is expected to have traffic.
- A specific operation experiencing a sudden spike in latency or errors.
- RED divergence across environments or deployment versions.

Error ratio can be calculated as:

~~~text
Error ratio = failed requests / total requests
~~~

When total requests are very low, a single error can spike the ratio sharply. Use a minimum traffic condition or evaluation window to avoid noisy alerts.

Span-based SPM can also have missing data due to sampling, instrumentation, or filters. If you need high-reliability SLO alerting, consider direct application or gateway metrics as the primary source; use SPM for analysis and drilling down into traces.

## 13. Checking Consistency Between RED Metrics and Traces

When a dashboard shows a service had 10,000 requests but trace search only returns 1,000 traces, the pipeline is not necessarily broken. Sampling may be keeping 10%, or one request may generate multiple spans while only some spans belong to the counted group.

To reconcile:

1. Identify the rate source: application metrics, gateway metrics, or spanmetrics.
2. Identify which span kind and operation are counted.
3. Check sampling policies at both the SDK and Collector.
4. Check filter processors and the branching of the spanmetrics connector.
5. Check metrics temporality, aggregation window, and scrape interval.
6. Check dropped/refused spans and exporter failures.
7. Compare over the same time range and for the same service/environment.

Do not compare total spans directly with total requests. A single request can produce multiple spans; a single trace can include multiple services and operations.

## 14. Troubleshooting: Jaeger Is Healthy, but SPM Is Empty

| Symptom | Possible cause | How to check |
|---|---|---|
| Jaeger UI can query traces, but SPM has no data | Span metrics connector is not configured or not emitting metrics | Inspect traces pipeline and metrics pipeline |
| Metrics backend has no span metrics | Exporter endpoint is not scraped or remote write is failing | Check targets, exporter logs, and scrape status |
| Backend has metrics, but Jaeger SPM is empty | Query service is not configured with metrics storage or queries the wrong metric name | Check metrics integration for the Jaeger v2 release |
| SPM only shows some services | Filters, resource mapping, or dimension config | Check `service.name` and processors |
| Request rate is lower than application traffic | Sampling or spanmetrics placed after tail sampler | Inspect pipeline branches and sampling |
| Latency histogram has no buckets | Wrong histogram config or metric type | Inspect metric descriptor and exporter |
| SPM queries are slow | High cardinality or large time range | Reduce dimensions, optimize retention and queries |
| Metrics backend fills up rapidly | Labels include trace ID, user ID, or dynamic URLs | Remove high-cardinality dimensions |

## 15. Troubleshooting: SPM Looks Good, but Jaeger Is Unhealthy

SPM may still show stale data while Jaeger ingestion or the Query service is failing. The metrics backend has its own retention and dashboards can continue displaying historical data.

If SPM has fresh data but traces cannot be found:

- Check the Jaeger storage exporter and write errors.
- Check whether trace sampling/filtering differs from the metrics branch.
- Check the trace storage backend and retention.
- Check that the Query service is pointing to the right storage.
- Check index/refresh delay and the trace ID.

If SPM is not updating while self-monitoring looks good:

- Check the spanmetrics connector.
- Check the metrics exporter and scrape/remote write.
- Check metrics storage/query integration.
- Check cardinality limits or ingestion rejections on the metrics backend.

Do not use a single dashboard to infer the state of the entire pipeline.

## 16. Designing the Pipeline to Separate Both Telemetry Types

Clearly name and organize the streams:

~~~text
Jaeger/Collector internal telemetry
    -> Prometheus scrape
    -> Jaeger health dashboard

Application spans
    -> trace storage exporter
    -> Jaeger trace query

Application spans
    -> spanmetrics connector
    -> metrics exporter
    -> metrics backend
    -> Jaeger SPM / RED dashboard
~~~

You can use the same Prometheus-compatible backend for self-monitoring and SPM, but separate jobs, labels, scrape targets, or metric namespaces to avoid confusion. If using remote write or a multi-tenant metrics backend, clearly define the tenant and retention for each source.

Keep the pipeline observable: the Collector must emit its own receiver, processor, and exporter metrics; the metrics backend must scrape that endpoint; and dashboards must have panels for export errors and queues. If you only monitor applications via SPM, the pipeline can drop traces without the dashboard explaining why.

## 17. Query and Dashboard Examples

The queries below are conceptual examples; replace metric/label names according to your actual data.

Request rate by service:

~~~promql
sum by (service_name) (
  rate(traces_spanmetrics_calls_total[5m])
)
~~~

Error rate by service:

~~~promql
sum by (service_name) (
  rate(traces_spanmetrics_calls_total{status_code="STATUS_CODE_ERROR"}[5m])
)
/
sum by (service_name) (
  rate(traces_spanmetrics_calls_total[5m])
)
~~~

p95 duration:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(traces_spanmetrics_duration_bucket[5m])
  )
)
~~~

Names such as `calls_total`, `duration_bucket`, `service_name`, and `status_code` are illustrative only. Connector version, namespace, exporter translation, and naming conventions can cause actual names to differ. Confirm metric types, labels, units, and semantics via metric exposition or backend metadata before creating alerts.

## 18. Implementation and Verification Workflow

1. Enable self-monitoring for Jaeger/Collector using appropriate telemetry metrics and health endpoints.
2. Confirm Prometheus or the metrics backend can scrape metrics for each component.
3. Build a health dashboard covering receiver, processor, exporter, storage, Query, and runtime.
4. Configure the spanmetrics connector in the traces pipeline if SPM is needed.
5. Connect the connector to the metrics pipeline and exporter.
6. Configure Jaeger Query/UI metrics storage integration according to the release.
7. Review sampling/filtering to understand whether SPM figures represent all spans or sampled spans.
8. Select dimensions with controlled cardinality.
9. Send sample traces including successes, errors, and multiple operations.
10. Confirm traces appear in Jaeger and RED metrics appear in the metrics backend/SPM.
11. Create separate alerts for Jaeger health and application SPM.
12. Test exporter, metrics backend, and Query service failures to verify dashboards distinguish the root cause.

## 19. Operational Checklist

Before production, verify:

- The Jaeger health dashboard is separate from the application SPM dashboard.
- Receiver, processor, exporter, and storage have observable metrics.
- Health, readiness, and liveness probes have proper semantics.
- The Query service has a separate synthetic check if end-to-end verification is required.
- The spanmetrics connector and metrics exporter are present in the right image.
- Jaeger SPM/query metrics storage is configured according to the exact release.
- RED metrics are defined by the appropriate span kind and operation.
- The impact of sampling/filtering on SPM is documented.
- Dimensions do not contain trace IDs, span IDs, or high-cardinality values.
- Histogram buckets and duration units match the workload.
- The metrics backend has sufficient scrape/ingest capacity and retention.
- SPM alerts and Jaeger health alerts have separate runbooks.
- Success traces, error traces, and backend-down scenarios have been tested.
- There is a way to correlate logs, metrics, traces, and incident timestamps.

## 20. Conclusion

Jaeger health monitoring tracks the operational capability of the tracing system: OTLP ingestion, span processing, export, storage, Query, and process resources. SPM tracks application performance from span metrics, typically via RED signals consisting of request rate, error rate, and duration. A healthy Jaeger system does not mean applications are healthy; good SPM metrics also do not prove trace storage and the Query service are working properly.

With Jaeger v2, build two separate views and link them by service, environment, time, and trace ID. Monitor Collector/Jaeger self-telemetry to detect data loss; use spanmetrics and a metrics backend to observe application performance; control sampling, cardinality, and histogram semantics. When the two layers are measured separately, the operations team can distinguish application incidents from issues in the tracing platform itself.
