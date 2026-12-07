# Verifying Actual Data at the Destination Before Using Dashboards or Alerts

A meter registered in an application does not mean the monitoring system has received the right data. Data can be lost at many stages: the registry does not export the meter, the endpoint is not exposed, Prometheus fails to scrape, the OTLP exporter sends to the wrong endpoint, the Collector drops or transforms attributes, the backend rejects the payload, or metric names and labels at the destination differ from what dashboards query.

Therefore, before building dashboards or alerts, verify data at the destination itself. This process must answer four questions: does the metric appear, do values change as expected, are names and labels accurate, and is the data fresh enough for operations? This lesson walks through checkpoints from the application to the backend, using Prometheus and OTLP examples.

## Objectives

After this lesson, you will be able to:

- Trace a metric across stages from code to backend.
- Inspect export endpoints or OTLP submission status.
- Verify scrape targets, Collector pipelines, and backend ingestion.
- Cross-check actual metric names, units, data types, and labels.
- Verify samples are fresh, incrementing, and cover the right time range.
- Detect missing metrics, wrong tags, duplicate series, high cardinality, and stale data.
- Build dashboards or alerts only after confirming evidence of data at the destination.

## Metrics Path and Verification Checkpoints

Micrometer provides the instrumentation API and registries. The registry converts meters into formats or protocols supported by the receiving system. With Prometheus, Prometheus typically scrapes the application's endpoint actively. With OTLP, the application sends metrics to an OpenTelemetry Collector or a compatible endpoint; the Collector can process and forward them to a backend.

~~~mermaid
flowchart LR
    A[Code and Meters] --> B[MeterRegistry]
    B --> C[Endpoint or Exporter]
    C --> D[Scrape target or OTLP Receiver]
    D --> E[Collector / Processor]
    E --> F[Metrics storage backend]
    F --> G[Query]
    G --> H[Dashboards and Alerts]
~~~

Each stage requires a corresponding verification:

| Stage | What to verify | Common evidence |
|---|---|---|
| Instrumentation | Meter is created and updated properly | Unit tests, in-app registry inspection |
| Registry/export | Meter is converted into exported data | Prometheus endpoint or exporter diagnostics |
| Ingestion | Prometheus scrape or Collector OTLP receipt succeeds | Target health, receiver/exporter logs, debug telemetry |
| Processing | Processors do not drop or corrupt data | Collector logs, processor metrics, pipeline configuration |
| Backend | Metrics and labels are persisted | Direct queries in the backend |
| Dashboard/alert | Queries accurately reflect stored data | Query previews, alert evaluations, and rule tests |

Do not skip backend verification. The application endpoint may return valid data while Prometheus has not scraped or the Collector has not forwarded it. Similarly, the Collector may receive payloads successfully yet the backend rejects or maps metrics under a different name.

## 1. Create a Predictable Test

Before investigating metrics in a live traffic system, pick a meter that produces deterministic changes. For example, an application has a counter tracking created orders:

~~~java
Counter ordersCreated = registry.counter(
    "checkout.orders.created",
    "channel", "web"
);

public void createOrder(CreateOrderCommand command) {
    orderService.create(command);
    ordersCreated.increment();
}
~~~

Record the canonical metric name and expected tags:

| Property | Expected value |
|---|---|
| Name in Micrometer | checkout.orders.created |
| Tag | channel=web |
| Meter type | Counter |
| Test change | Increment 3 times |
| Expected outcome | Counter increases by 3 |

If possible, use a test environment or a safe business operation to trigger exactly three events. Note the timestamp and handling instance. When checking the backend, you can compare the increase before and after the test.

For a timer or summary, also use a deterministic number of samples. For instance, recording two durations of 100 ms and 300 ms should increase count by 2 and total time by 400 ms. For histograms, inspect count, sum, and buckets.

Do not use request IDs or user IDs as tags just to locate a test run. Log correlation IDs if you need to identify a specific request; metrics must keep labels with small, stable value domains.

## 2. Verify Data Directly at the Application Registry and Endpoint

### Inspecting the In-Memory Registry

In unit tests, SimpleMeterRegistry confirms instrumentation creates the right meters and updates values properly:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter counter = registry.counter(
    "checkout.orders.created",
    "channel", "web"
);

counter.increment(3);

assertEquals(3.0, counter.count());
assertEquals(
    3.0,
    registry.get("checkout.orders.created")
        .tag("channel", "web")
        .counter()
        .count()
);

registry.close();
~~~

This check only proves code recorded into the registry. It does not prove the endpoint or exporter sent data out.

### Inspecting the Prometheus Endpoint

With Spring Boot Actuator and the Prometheus registry, the appropriate dependency is needed and the Prometheus endpoint must be exposed. Web exposure configuration can use:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

Once the application starts, call the endpoint:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Locate the corresponding metric. For instance, exported names may be converted from canonical Micrometer names to Prometheus conventions:

~~~text
# TYPE checkout_orders_created_total counter
checkout_orders_created_total{channel="web",application="checkout"} 42
~~~

Names and tags in this example are illustrative. Actual names depend on naming conventions, registry, common tags, and library version. Read the actual output instead of assuming canonical Java names will appear verbatim.

If the endpoint returns 404, verify the endpoint is exposed on the right port and path. If it returns 401 or 403, check security rules and access permissions. If it returns 200 without the metric you are looking for, check whether the meter has been registered, whether filters deny it, and what its actual name/tags are.

### Checking Meter Types and Units

For Prometheus exports, check the following indicators:

- Counters typically have an appropriate suffix such as _total.
- Timers typically produce count and sum series with a time unit in the name; histograms may include buckets as well.
- DistributionSummary has count, sum, and buckets if histograms are enabled.
- Gauges represent a current value and can increase or decrease.
- Label names and values accurately reflect configured tags.

Do not check only whether the metric exists. A timer might export count and sum while lacking buckets because histograms are not enabled. A p95 dashboard cannot be computed from data containing only count and sum.

## 3. Verify Prometheus Scrape Targets

When using the Prometheus pull model, having data on the application endpoint is not enough. Prometheus must scrape the right address and succeed.

Example scrape configuration:

~~~yaml
scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - checkout:8080
~~~

Open Prometheus's Targets page or query:

~~~promql
up{job="checkout"}
~~~

A value of 1 indicates the target's latest scrape succeeded; 0 indicates scrape failure. Also check last scrape, scrape duration, and scrape error on the Targets page to diagnose connection errors, timeouts, HTTP status codes, or exposition format parsing errors.

A healthy target does not prove every metric is present. It only tells you Prometheus scraped the endpoint successfully. You still need to query the specific metric:

~~~promql
checkout_orders_created_total{job="checkout"}
~~~

If up equals 1 yet the metric does not exist, compare endpoint output against the query, and check relabeling, metric relabeling, and application-side filters. The metric may have been renamed or dropped along the way.

### Checking Sample Freshness

You can use sample timestamps to see if data has been updated recently:

~~~promql
time() - timestamp(checkout_orders_created_total{job="checkout"})
~~~

The result shows sample age in seconds at query time. A large value may mean scrapes are not running, the metric is not being updated, or the metric is a gauge that only updates when its underlying state changes. For counters, samples are still scraped periodically even when the value does not increment; do not confuse an unchanged value with a stale sample.

Prometheus may retain the last sample for a period after a target disappears or a series stops being exported. Therefore, check both target health and timestamps rather than merely seeing a value in a chart.

## 4. Verify the OTLP Exporter and Collector

With OTLP, the application actively sends metrics to a receiver. An HTTP endpoint typically looks like:

~~~text
http://otel-collector:4318/v1/metrics
~~~

If using OTLP/gRPC, the application sends to the Collector's gRPC endpoint, typically port 4317. Confirm protocol, port, TLS, and endpoint path match between exporter and receiver. Do not use an HTTP /v1/metrics URL for an exporter configured for gRPC.

Example OTLP configuration in Spring Boot:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
        step: 30s
        resource-attributes:
          service.name: checkout
          service.version: 1.4.0
          deployment.environment: staging
~~~

Property names and configuration capabilities may vary by Spring Boot/Micrometer version. Cross-check dependencies and configuration metadata for your running project version.

### Checking the Collector Pipeline

The Collector needs a matching OTLP receiver, processors, and exporters. Example minimal pipeline using a debug exporter to inspect payloads and a Prometheus exporter to serve a scrape endpoint for Prometheus:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  debug:
    verbosity: detailed
  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug, prometheus]
~~~

This configuration illustrates OTLP ingestion and two export destinations. In production, add memory limiter processors, endpoint security, TLS/authentication as needed, and an exporter to a real backend. Do not expose receivers or debug output publicly if payloads may contain internal data.

Check Collector logs for signs such as:

- Receiver accepted metrics requests.
- Batch processor flushed data.
- Exporter succeeded or reported errors.
- Any telemetry was rejected, dropped, or retried.
- Backend returned authentication, quota, schema, or payload-size errors.

The Collector may receive data successfully while a processor drops metrics or an exporter fails to reach the backend. Always inspect receiver, processor, and exporter alike.

### Checking Resource Attributes

Resource attributes describe the source emitting telemetry, typically including:

- service.name
- service.version
- deployment.environment
- service.namespace
- cloud.region or appropriate infrastructure attributes

These attributes distinguish services and deployments in the backend. Verify actual values at the destination, not just application.yml configuration. If service.name is missing or differs across replicas of the same service, dashboards may split data into unintended groups.

Resource attributes differ from metric attributes/tags. Resource describes the source; metric attributes describe dimensions of a specific metric. Do not place request IDs or user IDs into resource attributes just to correlate a single request.

## 5. Cross-Check Names, Units, and Data Types at the Destination

Registries and backends may transform metric names, units, or data types. Some examples:

| Micrometer | Exported data you may see | What to verify |
|---|---|---|
| Counter orders.created | orders_created_total or monotonic Sum over OTLP | Whether the counter has proper cumulative semantics |
| Timer request.duration | count/sum/buckets with time unit | Whether name and unit are seconds, milliseconds, or another unit |
| DistributionSummary payload.size | count/sum/buckets per base unit | Whether sum shares the same unit as the application |
| Gauge queue.depth | Gauge data point | Whether the value reflects current state |
| FunctionTimer | Cumulative count and total time | Whether input TimeUnit and exported unit are correct |

With OTLP, the backend may display metrics using canonical names, normalized names, or system-transformed names. With Prometheus, Micrometer typically applies Prometheus naming conventions, including underscores and type/unit suffixes. Use the backend's actual name as your reference when writing queries.

### Checking Histograms

If p95/p99 is needed, verify whether actual histograms contain buckets. With Prometheus classic histograms, you typically see:

~~~text
http_server_requests_seconds_bucket{le="0.1",route="/orders"} 120
http_server_requests_seconds_bucket{le="0.3",route="/orders"} 180
http_server_requests_seconds_bucket{le="+Inf",route="/orders"} 200
http_server_requests_seconds_count{route="/orders"} 200
http_server_requests_seconds_sum{route="/orders"} 32.4
~~~

Classic buckets are cumulative counters: a bucket with a larger threshold must contain at least as many observations as any smaller-threshold bucket. The +Inf bucket must equal count if the histogram is exported completely.

If only _count and _sum appear without buckets, current data is insufficient to compute histogram percentiles via histogram_quantile. Check publishPercentileHistogram or SLO configuration, filters, and registry mapping.

With OTLP Histograms or Exponential Histograms, bucket structures differ from classic Prometheus histograms. Consult the backend's data model and query functions; do not apply classic PromQL queries to an OTLP metric that has not been converted into the matching format.

## 6. Check Actual Labels and Cardinality

Having the right metric name with wrong labels can still leave dashboards blank or create excessive series. Check:

- Whether tag keys were renamed by MeterFilter or naming conventions.
- Whether tag values are normalized to the expected set.
- Whether extra tags were added from common tags or resource attributes.
- Whether dynamic labels like request_id, user_id, order_id, or raw URLs are present.
- Whether all replicas use the same metric name and label conventions.

With Prometheus, you can run queries to inspect series combinations:

~~~promql
count by (route, method, status) (
  http_server_requests_seconds_count
)
~~~

To check series count for a metric:

~~~promql
count(http_server_requests_seconds_count)
~~~

Abnormally high series counts can stem from tags with large value domains, many instances, histogram buckets, or multiple versions of metric names coexisting. Inspect each factor rather than merely increasing scrape intervals or stripping labels in dashboards.

Do not use label_replace or aggregations to mask cardinality issues in dashboards. Fix tag sources in instrumentation or MeterFilter, then verify the newly exported data.

## 7. Verify Values Increment Correctly with Controlled Tests

For counters, snapshot the value beforehand, trigger a known number of events, wait for the next scrape/export, and read again. For example, if three more orders are created:

~~~promql
increase(checkout_orders_created_total{channel="web"}[5m])
~~~

The result might not equal exactly three if the query window includes other events or scrape boundaries do not align with the test timing. In a quiet test environment, record before/after values and compare the delta.

For timers, verify count and sum increase by the number of recordings and total duration. For gauges, change the underlying state and verify samples reflect the new value on the next scrape/export. For function-tracking meters, ensure the source function is cumulative and non-decreasing.

Do not expect a gauge that only changes on events to emit a new sample solely because its value remained constant. Distinguish periodic sample scraping from changes in the measured value.

## 8. Distinguish Missing Data, Zero Values, and Stale Data

These three states have different meanings:

| State | Meaning | How to check |
|---|---|---|
| No series | Metric not created yet, filtered out, not exported, or backend not receiving | Check endpoint, target, Collector, and query |
| Series with value 0 | Metric exists and currently has a value of 0 | Verify meter is registered and check meter semantics |
| Stale series | Latest data is old or source stopped sending | Check timestamp, target health, and exporter errors |

A Counter at 0 can be valid when no events have occurred yet. A Gauge at 0 may reflect an empty queue. Missing series usually indicates a different issue and should not be automatically coerced to 0 on dashboards if doing so hides collection failures.

Some queries can use absent(metric_name) to detect when a metric is completely missing:

~~~promql
absent(checkout_orders_created_total)
~~~

For a target, monitor up separately. For critical metrics, you can alert when a series fails to appear within an expected period, bearing in mind that some meters are only created upon first event. If a metric is not created until the first event happens, an absent alert immediately after startup can trigger false positives.

## 9. Write Dashboard Queries After Verification

Once the metric is present in the backend, define the question before writing the query. Examples:

| Question | Illustrative query |
|---|---|
| Order creation rate | sum(rate(checkout_orders_created_total[5m])) |
| Rate by channel | sum by (channel) (rate(checkout_orders_created_total[5m])) |
| Observed requests by route | sum by (route) (rate(http_server_requests_seconds_count[5m])) |
| Average duration | rate(http_server_requests_seconds_sum[5m]) / rate(http_server_requests_seconds_count[5m]) |
| Service-wide p95 from histogram | histogram_quantile(0.95, sum by (le) (rate(http_server_requests_seconds_bucket[5m]))) |

These are illustrative Prometheus queries. Replace metric names and labels with names verified in the backend. With OTLP, the backend may use a different query language or naming; preserve aggregation logic while adapting syntax to the receiving system.

When building panels, verify display units. A duration metric exported in seconds with a panel unit set to milliseconds will display values off by a factor of 1,000. Similarly, ratios from 0 to 1 need proper percentage formatting to avoid multiplying by 100 twice.

## 10. Build Alerts from Verified Data

Alerts must validate both metric conditions and data source reliability. Example alert for HTTP 5xx error ratio over five minutes:

~~~promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
> 0.05
~~~

The expression above is only valid if the actual metric has a status label and count exported as shown. If the label is named status_class or status_code, adjust the query according to verified data.

Before enabling an alert:

1. Run the query in the backend and confirm data exists over a period longer than the alert window.
2. Check for non-zero denominators and handle zero-traffic cases.
3. Test alert evaluation when a service has no series.
4. Choose an appropriate `for` duration to avoid flapping from brief spikes.
5. Separate application alerts from metrics pipeline alerts.
6. Verify labels and annotations so on-call responders understand the service, environment, and next actions.

An error-rate alert cannot replace alerts for scrape failures or OTLP export failures. If telemetry stops arriving, error queries may have no data to evaluate. Maintain independent alerts for target down, Collector exporter failures, or backend ingestion errors.

## Pre-Dashboard and Pre-Alert Verification Checklist

- [ ] Meter is registered with the right name and type in the application.
- [ ] Tags have bounded value domains and do not contain individual IDs.
- [ ] Export endpoint returns data or exporter sends successfully.
- [ ] Prometheus target is UP or OTLP receiver confirms receipt.
- [ ] Collector processors/exporters do not drop or reject data.
- [ ] Backend contains the metric with expected name and resource attributes.
- [ ] Label keys/values match queries.
- [ ] Units and data types are accurate.
- [ ] Count/sum/buckets or gauge values change as expected under test.
- [ ] Sample freshness aligns with scrape interval or export step.
- [ ] Cardinality is within expected budget.
- [ ] Dashboard queries return accurate data with correct display units.
- [ ] Alerts handle no-traffic, missing-series, and telemetry-unavailable cases properly.
- [ ] Independent alerts exist for collection pipeline failures.

## Common Pitfalls

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Endpoint has metrics but dashboard is blank | Prometheus has not scraped, or query uses wrong name or labels | Check Targets and query directly |
| Target UP but metric missing | Meter not created yet, filter denied it, or metric relabeled/dropped | Compare endpoint against backend data |
| OTLP exporter reports success but backend shows nothing | Collector processor/exporter or backend mapping | Check Collector pipeline and backend ingestion |
| Metric appears under a different name | NamingConvention or backend transformation | Read actual endpoint/export payload |
| p95 has no data | Only count/sum present, missing histogram buckets | Check histogram/SLO configuration |
| Values off by 1,000x | Confusing seconds and milliseconds | Verify base unit and panel unit |
| Dashboard shows many unexpected lines | High tag cardinality or inconsistent resource attributes | Inspect label sets and tag sources |
| Data stays flat | No events, scrape/export stopped, or gauge source not updating | Check timestamps, targets, and meter sources |
| Alert does not fire when metrics disappear | Query has no series or lacks a separate pipeline alert | Add appropriate absent/target/export failure alerts |

## Key Takeaways

- A meter recorded in the application does not prove the backend received the data.
- Verify in order: instrumentation, registry/export, receiver/scrape, processor, exporter, and backend.
- Use predictable tests to cross-check count, sum, buckets, or gauge values.
- Read metric names, labels, resource attributes, and units at the destination; do not infer from Java names.
- Aggregated percentiles require appropriate histograms; count and sum are insufficient to compute p95.
- Distinguish missing series, zero values, and stale data.
- Monitor scrape/export freshness and pipeline errors separately from application errors.
- Build dashboards and alerts only after direct backend queries return accurate data.
- Alerts must handle no-traffic and telemetry-unavailable conditions, not just business error thresholds.

A reliable dashboard starts from verified data in storage. Once names, tags, units, timing, and data point types are all verified, queries carry real meaning, giving alerts a solid basis to guide operators toward action.

## References

- [Micrometer: Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html) — scrape endpoint, naming conventions, and Prometheus configuration.
- [Micrometer: OTLP Registry](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html) — OTLP export, step, resource attributes, and data point mapping.
- [Spring Boot Actuator: Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — configuring registries and metrics endpoints in Spring Boot.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — vector, series, and timestamp queries.
- [OpenTelemetry Collector configuration](https://opentelemetry.io/docs/collector/configuration/) — receivers, processors, exporters, and pipelines.
