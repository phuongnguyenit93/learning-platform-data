# Drill-Down from Metric to Trace

## 1. From the Big Picture to a Specific Request

In the **Dashboard** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we learn how to design dashboards to observe application module boundaries and interactions across parts of a Spring Boot application. The module graph shows which module depends on which; event metrics show how frequently events are published; module spans and distributed traces record the path of a single execution.

Metrics are time-series aggregations. They answer questions such as: Is the failed request rate climbing? What is the p95 latency of the `payment` module? How many events per minute is the `order` module publishing? Traces zoom into a single execution: Which modules did that request cross? Which span was slow? Did the error happen in a database call or at the payment gateway?

**Drill-down from metric to trace** bridges these two levels of observability. When a dashboard shows rising latency or an abnormal error rate, an operator can open a representative trace to find the root cause. After identifying the slow span, they can pivot back to metrics to check whether the issue affects many requests or just one case.

This lesson focuses on Grafana, Prometheus, Tempo, and Micrometer, though the same signal correlation principles apply to compatible backends.

**Learning Objectives**

1. Distinguish metrics, traces, exemplars, and dashboard links.
2. Design a dashboard organized by service, application module, and domain event.
3. Use Prometheus exemplars to open a trace from a metric data point.
4. Configure Spring Boot/Micrometer to produce exemplars carrying trace context.
5. Configure Prometheus, Grafana, and Tempo to link metrics to traces.
6. Configure the reverse direction: from a span inside a trace back to metrics.
7. Link traces with logs to trace the details of a single request.
8. Diagnose cases where exemplars do not appear or trace links fail to open.

## 2. Metrics and Traces Answer Two Different Questions

| Signal | Scope | Typical Question | Example |
| --- | --- | --- | --- |
| **Metrics** | Aggregated over time series | Is the system slow or failing? | Request rate, error rate, p95 latency |
| **Traces** | A single execution linked by trace ID | Which steps did a specific request go through? | HTTP span → `order` module → `payment` module → database |
| **Exemplars** | A representative sample attached to a data point | Is there a specific trace illustrating this metric point? | Trace ID of a high-latency request |
| **Logs** | Event records | During that execution, what did the app record? | Validation failure, gateway timeout, retry |

A dashboard usually starts with metrics because they summarize thousands or millions of requests. Upon spotting an anomalous region, operators pick an exemplar to jump to a trace. Traces supply spans, timing, statuses, and attributes; logs supply event details attached to the same trace ID.

```mermaid
flowchart TD
    A["Metrics dashboard"] --> B["Detect rising latency / errors"]
    B --> C["Select exemplar on chart"]
    C --> D["Open trace in Tempo"]
    D --> E["Locate slow or failing module span"]
    E --> F["Open corresponding logs"]
    E --> G["Trace to metrics"]
    G --> H["Compare trends and scope of impact"]
```

**Exemplars are the key bridge in the metric → trace direction.** An exemplar stores a small piece of metadata referencing a specific trace alongside a measurement point. Trace ID does not become a metric label, so it does not create a new time series for every request. Micrometer describes an exemplar as metadata attached to a measured value, not a tag/dimension of the meter. [Micrometer – Prometheus exemplars](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html).

## 3. What Are Exemplars?

An exemplar is a representative sample for a measurement at a point in time or within an interval. With tracing, an exemplar typically carries fields such as `trace_id` and `span_id` to reference the corresponding trace.

Simplified OpenMetrics format example:

```text
# TYPE http_server_requests_seconds_count counter
http_server_requests_seconds_count{method="POST",uri="/orders",status="200"} 120 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 1 1732700100.0
```

In this example:
- The primary metric still keeps a fixed label set: `method`, `uri`, `status`.
- The portion after the metric value is the exemplar, containing the trace ID/span ID of a representative measurement.
- An exemplar is not an independent time series.
- A time series can accumulate multiple exemplars over time, though backends typically retain only a bounded number.

### 3.1. Why Not Add `traceId` as a Metric Label?

Do not create metrics like:

```text
# Not recommended: each trace ID creates a new label set.
http_server_requests_total{uri="/orders",trace_id="trace-001"} 1
http_server_requests_total{uri="/orders",trace_id="trace-002"} 1
http_server_requests_total{uri="/orders",trace_id="trace-003"} 1
```

If every request gets a new trace ID, the number of time series grows with request volume. This creates very high cardinality, inflating memory, indexing, scrape, and query costs.

Using exemplars keeps the trace ID next to an aggregated data point without turning it into a series label. That connects metrics and traces while keeping metric cardinality under control. [Prometheus – Exemplar storage](https://prometheus.io/docs/prometheus/latest/feature_flags/).

### 3.2. Exemplars Do Not Represent Every Request

An exemplar is a selected sample, not a complete record of every request. Therefore:
- Not every point on a metric line has an exemplar.
- Not every trace is sampled and stored.
- An exemplar may point to a trace whose retention expired or that was dropped by a tail sampler.
- Exemplars help locate a sample to investigate; they do not replace metric statistics or trace retention policies.

Grafana displays exemplars as highlighted markers on time-series charts; hovering lets users see the trace ID and open the trace via the configured tracing data source. [Grafana – Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/).
## 4. Dashboard Architecture for Spring Modulith

With an application containing `order`, `payment`, `inventory`, and `notification` modules, the dashboard should enable moving from application-wide overview down to individual modules and specific requests.

```mermaid
flowchart LR
    A["Spring Boot + Spring Modulith"] --> B["Micrometer Observation / Tracing"]
    B --> C["Metrics + exemplars"]
    B --> D["Trace spans"]
    A --> E["Module event metrics"]
    C --> F["Prometheus"]
    D --> G["Tempo"]
    E --> F
    F --> H["Grafana dashboard"]
    G --> H
    H --> I["Click exemplar → trace"]
```

A dashboard can be split into four areas:

| Dashboard Area | Suggested Panels | Goal |
| --- | --- | --- |
| **Application overview** | Request rate, error ratio, p50/p95/p99 latency, JVM health | Detect whether the system has issues |
| **Module overview** | Event publication rate, latency/error by module, module span count | Narrow down affected modules |
| **Event flow** | Event publish rate by module and event type, retries/failures if separate metrics exist | Detect anomalous event flows |
| **Trace drill-down** | Time series with exemplars, links to Tempo and logs | Open representative requests for investigation |

### 4.1. Dashboard Variables

Filter variables let operators choose an environment, service, or module without creating a separate dashboard for each module.

| Variable | Example Values | Used For |
| --- | --- | --- |
| `environment` | `dev`, `staging`, `prod` | Filter environment |
| `service` | `shop-application` | Filter service |
| `module` | `order`, `payment`, `inventory` | Filter module |
| `namespace` | `shop-prod` | Filter deployment namespace |
| `instance` | Pod/instance name | Isolate a problematic replica |

Actual label names depend on resource attribute/common tag configuration. Inspect series stored by Prometheus before declaring variables; do not assume every application exposes `environment` or `module_identifier` labels.

Example query fetching module IDs for a Grafana variable when event metrics are exported:

```promql
label_values(module_events_published_total, module_identifier)
```

If that metric family or label does not exist in your system, substitute actual metric/label names from `/actuator/prometheus`.

### 4.2. Suggested Dashboard Layout

```text
┌─────────────────────────────────────────────────────────────────┐
│ Environment: prod     Service: shop-application   Module: all   │
├───────────────────────┬───────────────────────┬─────────────────┤
│ Request rate          │ Error ratio            │ p95 latency     │
├───────────────────────┴───────────────────────┴─────────────────┤
│ Module event publication rate                                   │
├─────────────────────────────────────────────────────────────────┤
│ Module / endpoint latency and error breakdown                   │
├─────────────────────────────────────────────────────────────────┤
│ Request duration time series  ★ exemplar → open trace in Tempo   │
├─────────────────────────────────────────────────────────────────┤
│ Event flow / retry / publication failures                        │
└─────────────────────────────────────────────────────────────────┘
```

This is a reference layout. Prioritize panels that answer concrete operational questions; avoid adding so many charts that users don't know where to start.

## 5. Preparing Spring Boot to Emit Metrics and Exemplars

### 5.1. Dependencies

Example for Spring Boot 4.x; use your project's BOM to manage versions:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"

    // Registry exporting metrics in Prometheus/OpenMetrics format.
    runtimeOnly "io.micrometer:micrometer-registry-prometheus"

    // Tracing to provide span context for exemplars.
    implementation "org.springframework.boot:spring-boot-starter-opentelemetry"

    // Module actuator, module spans, and event metrics.
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
```

`spring-modulith-starter-insight` adds Spring Modulith's actuator and observability support. `spring-boot-starter-opentelemetry` provides Micrometer Tracing with OpenTelemetry for trace export. `micrometer-registry-prometheus` creates the Prometheus meter registry.

Pick a Spring Modulith version compatible with your Spring Boot version and let the BOM manage dependencies. Starter names or exporter configurations may differ across major versions; consult documentation matching your project version.

### 5.2. Exposing Prometheus and Modulith Endpoints

Example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"

  tracing:
    sampling:
      probability: 0.1
```

`/actuator/prometheus` exposes metrics for Prometheus scraping; this endpoint is not exposed by default. `/actuator/modulith` exposes module structure and dependencies. A 10% sampling rate is an example to bound trace volume; in local environments you can raise it for learning and testing, while production requires choosing a rate based on load and policy.

Spring Boot automatically configures `SpanContext` for Prometheus exemplars when Micrometer Tracing is present. By default, only sampled traces are included in exemplars. For Prometheus, the `all` value of `management.tracing.exemplars.include` is not supported. [Spring Boot – Metrics and Prometheus exemplars](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).

### 5.3. Inspecting OpenMetrics Output

Use a request with content negotiation to verify that the endpoint emits exemplars:

```bash
curl -H "Accept: application/openmetrics-text; version=1.0.0" http://localhost:8080/actuator/prometheus
```

Look for lines containing exemplar metadata, such as `trace_id` or `span_id`. Key names depend on registry/client versions; Grafana configuration must use the exact key actually emitted.

If no exemplars appear:
- Verify the request was sampled and had an active current span.
- Verify Micrometer Tracing is auto-configured.
- Verify the Prometheus registry supports exemplars.
- Verify the endpoint outputs OpenMetrics format.
- Send a fresh request after tracing context is initialized.

## 6. Configuring Prometheus to Store Exemplars

Prometheus must have exemplar storage enabled. Example running Prometheus with the feature flag:

```bash
prometheus --config.file=prometheus.yml --enable-feature=exemplar-storage
```

Exemplar storage is a fixed-size circular buffer. You can configure the maximum number of exemplars in the `storage.exemplars` block of the Prometheus config file. Check the feature flag and storage sizing for your running Prometheus version. [Prometheus – Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/).

Prometheus's exemplar buffer holds only sample references within its configured limit; it does not store full traces. Full traces must still be sent by the exporter to a tracing backend like Tempo and retained per that backend's retention policy.

Example scrape configuration:

```yaml
scrape_configs:
  - job_name: shop-application
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - shop-application:8080
```

Prometheus must scrape an address reachable from its deployment environment. If the application runs in Docker/Kubernetes, use service DNS or appropriate target discovery; `localhost` inside a container does not automatically resolve to the host or another container.

**OpenMetrics is a critical requirement:** exemplars are exposed only via OpenMetrics format, not in the standard Prometheus text exposition format. Verify negotiation between Prometheus and the application, then confirm Prometheus is actually storing exemplars.

## 7. Configuring Grafana: Metric → Trace

Grafana needs two data sources:
- **Prometheus:** queries metrics and reads exemplars.
- **Tempo:** opens traces by trace ID.

The Tempo data source is built into modern Grafana; for self-managed Tempo, configure Tempo's query endpoint URL. This is the address Grafana uses to read traces, distinct from the OTLP ingest endpoint applications use to send spans. [Grafana – Configure the Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/).

### 7.1. Adding an Exemplar Link in the Prometheus Data Source

In Grafana:

1. Go to **Connections → Data sources** and select Prometheus.
2. Find the **Exemplars** section and click **Add exemplar**.
3. Enable **Internal link**.
4. Select the Tempo data source as the target.
5. Set **Label name** to match the trace ID key appearing in OpenMetrics exemplars.
6. Set URL label if you want a readable link name, such as `Open trace`.
7. Save with **Save & test**.

For example, if exemplars output `trace_id`, the label name must be `trace_id`. If the client outputs `traceID`, use that exact key. Grafana extracts the value from the exemplar label to open the corresponding trace. [Grafana – Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/).

### 7.2. Enabling Exemplars on a Panel

On the dashboard:
1. Create a **Time series** panel using the Prometheus data source.
2. Enter a range/time-series metric query.
3. Enable the **Exemplars** option in the query or panel options for your Grafana version.
4. Save the panel.
5. Send requests that generate traces and wait for Prometheus to scrape.
6. Observe exemplar points (typically rendered as highlighted markers along the metric line).
7. Hover over a marker, view the trace ID, and click the link to Tempo.

Exemplars are not displayed with instant queries. The panel must use time-series mode and a Prometheus data source supporting exemplars. [Grafana – Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/).

### 7.3. Operator Workflow

Suppose the dashboard shows p95 latency of `POST /orders` climbing from 300 ms to 1.8 seconds:

- Select the time range containing the spike.
- Locate an exemplar on the latency or request count chart.
- Open the trace in Tempo.
- Expand the span tree and locate the `payment` module span.
- Compare the duration of `PaymentOperations.authorize` with child HTTP client/database spans.
- If the payment span is slow, use Trace to metrics to view latency and error rates by service/module in the same timeframe.
- Open logs by trace ID to inspect gateway errors or retries.

An exemplar is a representative trace for a data point, enabling a fast start to investigation. Afterwards, compare additional traces and metrics to determine the scope of impact.
## 8. PromQL Examples for Module Dashboards

Actual metric and label names depend on versions, registries, and conventions. Inspect `/actuator/prometheus` before using the sample queries below.

### 8.1. Event Publication Rate by Module and Event Type

```promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
```

This query shows the event publish rate by module and event type over 5 minutes. It measures **publication rate**, not proof that listeners handled events successfully.

### 8.2. Request Throughput

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count[5m])
)
```

You can add label filters for environment or service if metrics carry those labels. Use route templates rather than raw URLs with IDs to avoid cardinality growth.

### 8.3. p95 Latency by Route

```promql
histogram_quantile(
  0.95,
  sum by (le, uri, method) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

This query requires the timer to be exported as histogram buckets. If the registry lacks bucket series, enable histograms via Micrometer/Spring Boot config and assess the resulting series count.

### 8.4. HTTP 5xx Error Ratio

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count[5m])),
  1e-9
)
```

This is the ratio of requests with 5xx status out of total requests in the filtered metric. Adjust filters if your application uses different labels or metric names.

### 8.5. Comparing Event Volume with Request Volume

You can place two panels side by side:
- `http_server_requests_seconds_count` for request rate.
- `module.events.published` (typically normalized by Prometheus to `module_events_published_total`) for event publish rate.

If request volume is steady while event publication spikes abnormally, check which event is being published repeatedly, retried, or emitted from a new business flow. Do not infer directly that event listeners are running fast or succeeding solely from publication counters.

**Note on module span metrics:** Spring Modulith creates module entry spans, but a span does not automatically equate to a Prometheus time series. If you want duration/count panels per module, you can query traces in Tempo, configure span metrics/metrics-generator, or instrument an aggregated meter yourself with low-cardinality tags. Label the panel's data source clearly so readers do not confuse span-derived data with default metrics.

## 9. Configuring the Reverse Direction: Trace → Metrics

While inspecting a trace in Tempo, an operator may want to view metrics for that service/span over the same timeframe. Grafana calls this feature **Trace to metrics**.

Requirements:
- Tempo data source in Grafana.
- Prometheus or a Prometheus-compatible data source.
- Metrics instrumented for the corresponding service/span.
- Spans carrying attributes mappable to metric labels.

In Grafana:
1. Open **Connections → Data sources → Tempo**.
2. Locate the **Trace to metrics** section.
3. Select the Prometheus data source.
4. Configure a time shift around the span timestamp; common defaults are 2 minutes before and 2 minutes after.
5. Map span attributes to metric labels.
6. Save and verify the **Metrics for this span** link in the trace view.

Example mapping:

| Span Attribute | Metric Label | Purpose |
| --- | --- | --- |
| `service.name` | `service_name` | Filter service |
| `module.identifier` | `module_identifier` | Filter module |
| `k8s.namespace.name` | `namespace` | Filter namespace if present |
| `k8s.pod.name` | `pod` | Filter instance/pod when needed |

When using custom queries, you can declare a metric query and use the `$__tags` variable so Grafana automatically injects mapped tags. For example:

```promql
http_server_requests_seconds_count{$__tags}
```

Ensure the actual metric has matching labels. If a span carries `module.identifier` while the metric lacks `module_identifier`, the link may appear yet the query returns no data or fails to filter properly. Grafana supports custom queries and tag-name remapping in Trace to metrics configuration. [Grafana – Configure trace to metrics correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-metrics/).

**Trace to metrics does not require Tempo metrics-generator.** This linking feature queries metrics that already exist in Prometheus. Metrics-generator is a separate mechanism that produces new metrics from span data.

## 10. Linking Traces with Logs

During an investigation, traces show which span was slow, while logs often contain error messages or detailed business context. You can connect Tempo and Loki bidirectionally:

- From a span in Tempo, click **Logs for this span** to open logs in Loki.
- From a log line containing a trace ID, click the link to the trace in Tempo.

To make it work:
1. Configure the Tempo data source with the Loki data source under **Trace to logs**.
2. Map span attributes such as `service.name`, `namespace`, and `pod` to actual Loki labels.
3. Set a time shift around the span; logs may be emitted slightly before/after span timestamps.
4. Enable filtering by trace ID if you want to see logs for the entire trace.
5. Configure Loki **Derived fields** to extract the trace ID from log lines and create an internal link to Tempo.
6. Ensure logs carry the trace ID injected by Micrometer Tracing/trace context.

Log example:

```text
2026-11-27T10:15:22.184+07:00 WARN
service=shop-application
module=payment
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
message="payment gateway timeout"
```

If the log format contains `trace_id=<VALUE>`, a Derived field regex can use:

```regex
trace_id=(\w+)
```

Select an internal link to Tempo and pass the extracted trace ID value. Both sides must be configured: configuring Tempo alone is not enough for log lines to gain links back to traces. [Grafana – Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/).

**Watch Loki cardinality:** do not turn trace IDs or span IDs into stream labels. Use structured metadata or log message content to store high-cardinality values; use only bounded-value labels such as service, namespace, or cluster.
## 11. Sample Dashboard for Spring Modulith

A dashboard can be organized around these operational questions.

### Row 1 – Application Overview

| Panel | Query / Source | Question |
| --- | --- | --- |
| Request rate | HTTP request counter | Is load rising or falling? |
| Error ratio | HTTP 5xx / total requests | Are errors spiking abnormally? |
| p95/p99 latency | Histogram quantile | Are users waiting too long? |
| JVM memory/GC | JVM metrics | Is there resource pressure inside the process? |

### Row 2 – Module and Event Flow

| Panel | Query / Source | Question |
| --- | --- | --- |
| Event publication rate by module | `module.events.published` | Which modules are emitting the most events? |
| Event type distribution | Event type tag | Which event is spiking abnormally? |
| Module entry span duration | Tempo traces or span-derived metrics | Which module takes the most time? |
| Module dependency map | `/actuator/modulith` | Do module relationships match the design? |

### Row 3 – Trace Drill-Down

- Time series of p95 latency by endpoint with exemplars enabled.
- Request count or error rate with exemplars.
- Links to Tempo and Loki.
- Dashboard variables filtering by service/module/environment.

### Row 4 – Deep Investigation

- Trace timeline with module spans.
- Span attributes: module identifier, method, invocation type.
- Logs carrying the trace ID.
- Related metrics over the same time range.
- Event publication state or retry metrics if provided by the application.

**Do not mix the module graph and the service graph:** the module graph represents static dependencies in source code; the service graph/trace represents observed interactions at runtime. Dashboards should label each graph type clearly to avoid confusion.

## 12. Diagnosing When Drill-Down Does Not Work

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No exemplars on metric panel | Panel is not Time series, query is Instant, or Exemplars disabled | Select range query, Time series panel, and enable exemplars |
| Prometheus endpoint has no trace ID | No sampled span, missing Micrometer Tracing/`SpanContext`, or not serving OpenMetrics | Check dependencies, trace sampling, and `Accept` header |
| Prometheus scrapes metrics but doesn't store exemplars | `--enable-feature=exemplar-storage` not enabled | Check startup flags and exemplar storage |
| Hovering exemplar has no Tempo link | Exemplar link not configured or wrong label name | Compare actual `trace_id`/`traceID` key and Tempo data source |
| Link opens Tempo but reports trace not found | Trace not stored yet, different sampling, expired retention, or tail sampler dropped it | Check trace backend and sampling policy |
| Trace has no module spans | Missing Modulith observability or call didn't cross an instrumented API component | Check Insight starter and module API boundaries |
| Trace to metrics link shows no data | Span tags don't map cleanly to metric labels | Compare span attributes with Prometheus labels |
| Metrics for this span does not appear | Tempo Trace to metrics not configured or missing Prometheus datasource | Check data source and tag mappings |
| Logs for this span does not appear | Tempo Loki tag/time shift mapping wrong or logs lack trace ID | Check both datasources and trace context in logs |
| Log has link but wrong trace ID | Derived field regex captures wrong group or inconsistent log format | Test single-capture-group regex and standardize log fields |
| Dashboard has too many series or is slow | Dynamic IDs used as labels or overly broad queries | Check cardinality, use module/route templates, and bound time range |
| Trace link opens wrong environment | Multiple Tempo datasources or link points to wrong backend | Check target datasource and resource/service labels |

### 12.1. Layer-by-Layer Checklist

**In the Spring Boot application**
- Micrometer Tracing and Prometheus registry are present.
- Requests actually create sampled spans.
- Prometheus endpoint returns OpenMetrics exemplars.
- Trace ID in exemplars matches the trace ID in the backend.

**In Prometheus**
- Scrapes the right endpoint in OpenMetrics format.
- Exemplar storage is enabled.
- Exemplars appear when querying metrics.

**In Grafana**
- Prometheus datasource supports exemplars.
- Exemplar link points to the right Tempo datasource.
- Panel has Exemplars enabled.
- Trace to metrics and Trace to logs are configured if needed.

**In Tempo/Loki**
- Traces are stored and within retention.
- Tempo query endpoint is working.
- Loki logs carry trace IDs and labels map accurately.
- Users have access permissions to all relevant datasources.
## 13. Security and Cardinality When Designing Dashboards

Dashboards centralize rich data that can expose internal structure and system behavior. Be sure to:
- Protect Prometheus, Tempo, Loki, and Grafana with authentication/authorization.
- Never expose `/actuator/prometheus` or `/actuator/modulith` directly to the Internet.
- Never put tokens, emails, order IDs, or payment details into metric labels.
- Never turn trace IDs into metric labels or Loki stream labels.
- Attach only necessary attributes to spans; redact sensitive data before export.
- Restrict dashboard viewing permissions by environment and operations group.
- Set retention for metrics, traces, and logs per investigation needs and data policies.
- Use dashboard variables to scope queries instead of querying all series in every panel.

Exemplars contain trace IDs, so their links lead to data that may hold internal details. Protect Tempo access accordingly, not just the dashboard itself.

## 14. Hands-On Exercise

A Spring Modulith application has `order`, `payment`, and `inventory` modules. The dashboard shows p95 latency for `POST /orders` climbing sharply over the last 10 minutes. The error ratio remains low.

**Tasks:**

1. Name the panels to inspect before opening a trace.
2. Explain why you should not add trace ID to metric labels to create links.
3. List the configuration needed for Spring Boot to emit exemplars to Prometheus.
4. State the conditions Prometheus must meet to store exemplars.
5. Describe the steps to configure Grafana to open traces from exemplars.
6. After opening a trace, which module spans and attributes should you inspect?
7. Configure Trace to metrics so that from a `payment` span you can return to the per-module latency chart.
8. If the trace has no corresponding logs, what should you check?

**Suggested Answers:**

- Inspect request rate, error ratio, p95/p99 latency, event publication rate, and module span duration.
- Trace ID has nearly one unique value per request; exemplars attach the ID alongside a measurement point without creating a new label set.
- You need Micrometer Tracing/`SpanContext`, the Prometheus registry, an OpenMetrics endpoint, and requests with sampled spans.
- Prometheus must enable `--enable-feature=exemplar-storage` and scrape OpenMetrics.
- In Grafana's Prometheus data source, add an exemplar internal link to Tempo with the label name matching the output; enable Exemplars on the Time series panel.
- Open the trace and inspect module identifier, method, invocation type, duration, and child spans for the payment gateway/database.
- In Tempo Trace to metrics, select Prometheus, map `module.identifier` to `module_identifier`, and build a query for the corresponding metric.
- Check Tempo Trace to logs, Loki Derived fields, trace ID injection into logs, time shifts, and tag mappings.

## 15. Takeaway

**Drilling down from metric to trace moves you from an aggregated anomaly to a concrete execution.** With Prometheus and Grafana, the standard approach is **exemplars**: the trace ID is attached to a measurement point without becoming a metric label. Spring Boot automatically provides `SpanContext` for Prometheus exemplars when Micrometer Tracing is configured; Prometheus must store exemplars and Grafana must link exemplars to Tempo.

In a Spring Modulith dashboard, organize metrics by service/module/event, attach exemplars to key latency or request charts, and use traces to read module spans and pinpoint slow steps. Configure the reverse direction with Tempo Trace to metrics and link traces with Loki logs to complete the investigation loop. Always manage sampling, cardinality, retention, and access control so dashboards remain both useful and safe.

## References

1. [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Prometheus endpoint, OpenMetrics, `SpanContext` bean, and exemplar sampling.
2. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module actuator, module spans, and event metrics.
3. [Micrometer – Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): exemplar metadata and how trace context is attached to measurements.
4. [Prometheus – Feature Flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): enabling exemplar storage.
5. [Prometheus – Exposition Formats](https://prometheus.io/docs/instrumenting/exposition_formats/): OpenMetrics format and exemplars.
6. [Grafana – Introduction to Exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/): displaying exemplars and opening traces from metrics.
7. [Grafana – Configure Prometheus Data Source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): configuring exemplar internal links.
8. [Grafana – Prometheus Query Editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): enabling exemplars on time-series panels.
9. [Grafana – Configure Tempo Data Source](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/): connecting Tempo to Grafana.
10. [Grafana – Trace to Metrics](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-metrics/): linking from spans to metrics.
11. [Grafana – Trace to Logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): bidirectional linking between traces and logs.
