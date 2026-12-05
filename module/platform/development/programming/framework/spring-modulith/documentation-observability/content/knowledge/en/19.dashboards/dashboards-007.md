# Request-Related Trace Panel

When an order placement request traverses the `order`, `inventory`, `payment`, and `notification` application modules, dashboards typically show rising request rates, high p95 latency, or abnormal error rates. Those aggregated charts answer **what is happening**, but do not pinpoint **which specific request caused the issue and which steps it went through**.

A useful dashboard needs a path from aggregated metrics to the trace of the relevant request. In Grafana, links can be established in three directions:

- **Metrics → trace:** click an exemplar on a Prometheus chart to open the corresponding trace in Tempo.
- **Log → trace:** click a trace ID in a log panel to open the trace.
- **Trace → logs/metrics:** from a span in Tempo, open related logs and metrics for deeper investigation.

This lesson belongs to the **Dashboard** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on building panels to locate request-related traces, connecting Prometheus, Loki, and Tempo, and distinguishing the module graph from the service graph.

After this lesson, you will be able to:

- Design a dashboard to pivot from request rate/latency to specific traces.
- Use Prometheus exemplars to link a metric sample to a trace ID.
- Build TraceQL panels to find slow or failing requests in Grafana Tempo.
- Link logs to traces using trace IDs and Loki derived fields.
- Configure bidirectional trace-to-logs and trace-to-metrics links.
- Organize panels around request flows across Spring Modulith modules.
- Diagnose panels missing exemplars, trace links, or log correlation.

> **Example scope:** Spring Boot 3.5.x, Micrometer Tracing, Prometheus, Grafana, Loki, and Tempo. Metric names, labels, spans, and Grafana menus may differ by version, registry, and application conventions. Verify actual data before finalizing queries.

## 1. Why Does a Dashboard Need Links to Traces?

A dashboard containing only aggregated numbers usually includes panels such as:

- Request rate by route.
- HTTP 4xx/5xx ratio.
- p50/p95/p99 latency.
- Number of events published/consumed.
- CPU, memory, and connection pool utilization.

For example, a latency panel shows p95 for `POST /orders` jumping from 120 ms to 2.4 seconds. That indicates there is a problem, but cannot answer:

- Which request was slow?
- At which step did the `order` module spend time?
- Did calls to `inventory` or `payment` experience long waits?
- Did any exceptions or retries occur?
- Do slow requests share one root cause or multiple different causes?

A trace represents a single execution via spans in a parent-child hierarchy. When a dashboard links to traces, operators can click an anomalous point and inspect the waterfall of the corresponding request.

```mermaid
flowchart TD
    REQ["Request POST /orders"]
    METRIC["Metrics: rate, errors, latency"]
    EX["Exemplar: trace_id"]
    TRACE["Tempo: trace and spans"]
    LOG["Loki: logs with trace_id"]
    MODULE["Module spans: order / inventory / payment"]
    REQ --> METRIC
    REQ --> TRACE
    REQ --> LOG
    METRIC --> EX --> TRACE
    LOG --> TRACE
    TRACE --> MODULE
```

The dashboard acts as the starting point for investigation. Prometheus stores aggregated metrics, Tempo stores traces, and Loki stores logs. Linking by trace ID locates all data for the same execution without stuffing entire request payloads into metrics or logs.

## 2. Required Components

To build a request-related trace panel, prepare the following components:

| Component | Role | Key Data |
| --- | --- | --- |
| Spring Boot Actuator | Provides metrics and tracing integration | HTTP request metrics, trace/span context |
| Micrometer Tracing | Creates and manages trace context | `traceId`, `spanId` |
| Spring Modulith observability | Instruments interactions across module boundaries per config/version | Module observations/spans |
| Prometheus | Scrapes and stores metrics | Counters, timers, histograms, exemplars |
| Loki | Stores and queries logs | Log lines, structured fields, trace ID |
| Tempo | Stores and queries traces | Traces, spans, attributes |
| Grafana | Dashboards and signal linking | Panels, data links, exemplars, TraceQL |

Minimal dependency example for metrics and OpenTelemetry tracing:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Versions should be managed via the Spring Boot BOM. If you want to observe calls across application module boundaries, add the observability artifact/starter appropriate for your Spring Modulith version. `micrometer-registry-prometheus` provides the metrics registry; the tracing bridge and exporter handle traces. None of those dependencies alone guarantee that every method in the application gets a span.

### Actuator Configuration

Example application configuration:

```yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  tracing:
    sampling:
      probability: 0.1
```

A sampling rate of `0.1` is just an example for environments with real traffic. Locally, you can raise it to `1.0` when you want to observe every test request. Spring Boot's Micrometer Tracing puts `traceId` and `spanId` into MDC so logs can be correlated with traces.

The `/actuator/prometheus` endpoint must be exposed via Actuator configuration. Protect endpoints with network policies, authentication, or appropriate security controls; do not expose metrics endpoints publicly unnecessarily.

## 3. Distinguishing Traces, Metrics, Exemplars, and Logs

These four data types play different roles:

| Type | Question Answered | Example |
| --- | --- | --- |
| Metric | What is the trend across many requests? | p95 latency of `POST /orders` over 5 minutes |
| Trace | Which steps did a specific request go through? | Trace ID `4bf9...4736` with `order`, `inventory`, `payment` spans |
| Exemplar | Which trace corresponds to this metric sample? | A point on a histogram carrying `trace_id` |
| Log | What was recorded during a processing step? | `module=payment outcome=failure trace_id=...` |

**An exemplar is not a metric label.** It is metadata attached to a time-series sample to reference other data, usually a trace ID and span ID. Because an exemplar does not become a dimension/label of the time series, it does not inflate cardinality the way adding `trace_id` as a label does.

Do not create metrics like:

```text
http_requests_total{trace_id="4bf92f..."} 1
```

Each request can have a different trace ID. Putting this ID into labels creates huge numbers of time series. Use exemplars to connect metric samples to traces.

Logs also need proper design. Trace ID can be a field inside a log line or structured metadata, but should not become an indexed Loki label because the number of distinct values is huge.

## 4. Producing Trace-Linkable Metrics with Prometheus Exemplars

Spring Boot supports Prometheus exemplars when a suitable tracing context is present. When using Micrometer Tracing, Spring Boot auto-configures the component supplying `SpanContext` to the Prometheus registry. By default, only sampled traces are attached to exemplars.

Prometheus must receive data in **OpenMetrics** format and have exemplar storage enabled. According to Prometheus documentation, exemplar storage requires the `exemplar-storage` feature flag; check your running Prometheus version since this feature can evolve across versions.

Example running Prometheus with exemplar storage:

```bash
prometheus \
  --config.file=prometheus.yml \
  --enable-feature=exemplar-storage
```

Example scrape configuration for a Spring Boot application:

```yaml
scrape_configs:
  - job_name: shop-modulith
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - localhost:8080
```

Ensure scrape negotiation allows the OpenMetrics format according to Prometheus and exporter settings. You can test the endpoint directly with an OpenMetrics header:

```bash
curl -H "Accept: application/openmetrics-text; version=1.0.0" \
  http://localhost:8080/actuator/prometheus
```

An illustrative metric line with an exemplar may look like:

```text
http_server_requests_seconds_count{method="POST",uri="/orders",status="201"} 42 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 1.0 1795774521.25
```

This is an illustrative output; verify field names and format against your registry/version. If you see only the metric sample without the exemplar portion, check OpenMetrics negotiation, Prometheus exemplar storage, sampling, and whether tracing context existed when the metric was recorded.

### HTTP Request Metrics in Spring Boot

Spring Boot produces the `http.server.requests` metric for Spring MVC and WebFlux requests. Under Prometheus naming conventions, the Timer is typically exported as series like:

```text
http_server_requests_seconds_count
http_server_requests_seconds_sum
http_server_requests_seconds_max
```

If histograms are enabled, `_bucket` series may exist. Default label names usually include `method`, `uri`, `status`, `outcome`, and `exception`; check `/actuator/prometheus` to verify.

You can enable histograms for HTTP server requests when you need percentiles from buckets:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

Enable histograms only when dashboards/SLOs need them and you have evaluated series counts, buckets, and storage costs.

## 5. Creating a Time Series Panel with Exemplars in Grafana

First, add two data sources in Grafana:

- **Prometheus:** connects to the Prometheus server scraping `/actuator/prometheus`.
- **Tempo:** connects to the Tempo instance receiving traces from the OpenTelemetry Collector.

Then configure exemplar linking on the Prometheus data source:

1. Open **Connections → Data sources** and select Prometheus.
2. Locate the **Exemplars** section and add an exemplar configuration.
3. Enable **Internal link**.
4. Select the Tempo data source as the destination.
5. Enter the **Label name** matching the actual trace ID field name in the exemplar, e.g., `trace_id`.
6. Save and test the data source.

If the exporter outputs `traceID` instead of `trace_id`, use the exact field name present in the payload. Do not guess label names from how they are spelled in code.

### Creating the Request Rate Panel

In the dashboard, add a **Time series** panel and select the Prometheus data source.

Example PromQL to inspect request rate by route and method:

```promql
sum by (uri, method) (
  rate(
    http_server_requests_seconds_count{
      uri!~"/actuator.*"
    }[5m]
  )
)
```

The panel can be named **Request rate by route**. When exemplars exist and Grafana retrieves exemplars for the series, the chart displays markers at timestamps with sampled traces. Hover over a marker to inspect exemplar details, then click the link to Tempo to open the corresponding trace.

To verify exemplar rendering before adding aggregations or transformations, test a narrow query for a single series:

```promql
http_server_requests_seconds_count{
  method="POST",
  uri="/orders"
}
```

Once the query displays exemplars, expand it to the aggregated per-route panel. Some aggregations or transformations can strip the association with source series; if markers do not appear, test a simple selector query and verify exemplar querying separately.

**Note:** exemplars represent only selected samples, not an exhaustive list of every request. A panel showing 10,000 requests does not mean it will have 10,000 markers. Use the chart to recognize trends and exemplars to open sample traces.

## 6. Building a Direct Trace Panel with Grafana Tempo and TraceQL

Exemplars work well for pivoting from a metric sample to a trace. In addition, a dashboard can include a **Request-Related Traces** panel backed by the Tempo data source to search for slow or failing traces.

Create a new panel, select the Tempo data source, and enter a TraceQL query. For example, find failing traces for the service:

```traceql
{ resource.service.name = "shop-modulith" && status = error }
```

Find requests whose total trace duration exceeds 500 ms:

```traceql
{ resource.service.name = "shop-modulith" && trace:duration > 500ms }
```

Find HTTP error spans:

```traceql
{ resource.service.name = "shop-modulith" && span.http.status_code >= 500 }
```

Look up a trace by Trace ID:

```traceql
{ trace:id = "$traceId" }
```

Attributes such as `service.name`, `span.http.status_code`, span names, and routes depend on instrumentation/semantic conventions. Inspect real spans in Tempo and match conditions accordingly. For instance, a request span might be named `POST /orders`, though the exact name is not a fixed contract across all instrumentations.

In query options, select **Table Format: Traces** to display a list of traces. Clicking a Trace ID opens the trace diagram; clicking a span opens the waterfall and jumps to that span.

### Using Dashboard Variables

You can create variables:

| Variable | Purpose | Examples |
| --- | --- | --- |
| `$service` | Filter service | `shop-modulith` |
| `$environment` | Filter environment | `local`, `staging`, `production` |
| `$traceId` | Look up a specific request | ID copied from logs or exemplars |

Example query by service and environment:

```traceql
{
  resource.service.name = "$service" &&
  resource.deployment.environment = "$environment" &&
  status = error
}
```

Trace lookup panel by ID:

```traceql
{ trace:id = "$traceId" }
```

If the dashboard does not yet have a trace ID, grab it from an exemplar marker or a log panel. Do not push IDs into metric labels to create a separate series per request.

## 7. Building a Log Panel with Trace Links

Spring Boot and Micrometer Tracing can place `traceId` and `spanId` into MDC. With default logging patterns, correlation IDs are added to logs. For reliable Grafana/Loki linking, standardize log output into consistently named fields, such as JSON:

```json
{
  "timestamp": "2026-11-27T10:15:21.123+07:00",
  "level": "INFO",
  "service_name": "shop-modulith",
  "module": "order",
  "event": "OrderPlaced",
  "outcome": "success",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

This is illustrative log metadata, not an event payload. Do not log emails, tokens, or request bodies just to support trace lookup.

Ship logs to Loki. Use low-cardinality labels like `service_name`, `environment`, or `cluster` as Loki labels. Keep `trace_id` inside the log line or structured metadata; do not create an indexed label for each trace ID.

### Configuring a Derived Field in the Loki Data Source

To click a log line and open a trace:

1. Open **Connections → Data sources**, and select Loki.
2. Find **Derived fields**, and add a new field named `TraceID`.
3. Select the regex matcher in log lines.
4. If JSON logs have a `trace_id` field, an illustrative regex is:

```regex
"trace_id":"([0-9a-fA-F]{32})"
```

5. Enable **Internal link**, and select the Tempo data source.
6. Set Query to `${__value.raw}`.
7. Save and test.

If logs use a `trace_id=...` format, the regex can be:

```regex
trace_id=([0-9a-fA-F]{32})
```

The regex must match the real log line format exactly. If different services log the trace ID under different field names, configure corresponding derived fields or standardize the logging format.

### Querying Logs by Trace ID

An illustrative LogQL query when logs are written in JSON:

```logql
{service_name="shop-modulith"} | json | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

When a dashboard includes a Logs panel, operators can search logs by request and click the derived field to open the trace. This is how you build a table of recent requests that links to traces without storing payloads.

## 8. Configuring Reverse Links: Trace-to-Logs and Trace-to-Metrics

Log-to-trace links from the previous section let you open traces from logs. To open logs from a span inside a trace, configure the Tempo data source as well.

### Trace to Logs

In the Tempo data source:

1. Open the **Trace to logs** section.
2. Select the Loki data source.
3. Set time shifts before/after the span, such as `-2s` and `2s`, to capture logs emitted right around span boundaries.
4. Map `service.name` to the Loki label `service_name`.
5. Enable filtering by trace ID if logs contain the trace ID.
6. Save and test.

Both sides need configuration: Tempo knows which logs to query when a span is clicked; Loki knows how to extract the trace ID and link back to Tempo.

If the query returns too many logs, that can be expected behavior because filtering by trace ID fetches all logs in the trace, not just logs within the selected span. You can use a custom LogQL query to filter additionally by span ID if logs include that field.

### Trace to Metrics

In the Tempo data source, open **Trace to metrics**:

- Select the Prometheus data source.
- Map span/resource attributes to matching metric labels, e.g., `service.name` → `service_name`.
- Use the default query or a custom query.
- Configure a time shift around the span if you want to inspect metrics before and after the operation.

A custom query can use the span tag variable:

```promql
http_server_requests_seconds_count{${__tags}}
```

Grafana replaces `${__tags}` with matchers that are mapped and present on the span. The query works only if the actual metric has matching labels. If the metric uses `application` instead of `service_name`, map to the existing label.

Trace-to-metrics does not require Tempo's metrics generator if you only want to view metrics already stored in Prometheus. The metrics generator is a separate feature that derives metrics from span data.

## 9. Organizing the Dashboard for a Spring Modulith Flow

An operational dashboard can be arranged from overview to detail:

| Row / Panel | Content | Purpose |
| --- | --- | --- |
| 1. Request overview | Request rate, error rate, p95/p99 latency | Detect anomalies |
| 2. Request by route | Rate by URI template and method | Identify affected endpoints |
| 3. Trace exemplars | Markers on metric series | Open sample traces at anomalous moments |
| 4. Trace lookup | Tempo TraceQL table | Find error/slow traces or look up by Trace ID |
| 5. Request logs | Loki logs with trace ID | Read logs for a request |
| 6. Module observations | Module span timeline/attributes | Pinpoint slow processing steps in the app |
| 7. Service graph | Relationships between services | View service-level dependencies |

With Spring Modulith, the `order`, `inventory`, and `payment` modules may run inside **the same service/process**. Therefore, do not assume Grafana Service Graph will create a separate node for each application module. Service Graph typically depicts relationships between instrumented services. To observe module boundaries within the same application, inspect spans/attributes generated by Spring Modulith instrumentation and view them in the trace waterfall.

An illustrative trace:

```text
Trace: POST /orders
└── HTTP server span
    └── order.place
        ├── inventory.reserve
        ├── payment.capture
        └── event.publish OrderPlaced
```

Span names and relationships above are illustrative only. If the `notification` listener runs asynchronously, its span may belong to another trace if context is not propagated or if the architecture intentionally starts a new trace. The dashboard should surface approved trace IDs and event correlation to investigate relationships.

## 10. Building an Incident-Ready Request Lookup Panel

When an operator receives a request ID or trace ID from a ticket, the `$traceId` dashboard variable can open the trace directly.

A suggested layout:

- **Panel 1 – Request context:** displays service, environment, and trace ID.
- **Panel 2 – Trace detail:** Tempo data source with TraceQL `{ trace:id = "$traceId" }`.
- **Panel 3 – Logs:** Loki query filtering by `trace_id`.
- **Panel 4 – Related metrics:** request count, latency, and error rate around the trace timeframe.
- **Panel 5 – Module path:** inspect the span timeline to identify modules with abnormal duration or status.

For the logs panel, you can use the query:

```logql
{service_name="$service"} | json | trace_id="$traceId"
```

For the metrics panel, select a time range near the trace start/end times. Tempo's Trace-to-metrics link can automatically derive the time range from span timestamps and time shifts.

If you only have an order reference without a trace ID yet, search logs or business systems by that approved reference and retrieve the trace ID from the result. Never add order IDs to metric labels to locate requests.

## 11. Cardinality, Security, and Access Control

Having convenient trace links on a dashboard does not mean every piece of metadata should be indexed or displayed.

### Do Not Use Trace ID as a Metric/Loki Label

Trace IDs can change on every request. Used as a metric label, each request can create a new series. Used as a Loki indexed label, each trace can create a new stream. Both can cause cardinality explosions.

| Storage Location | Should You Use Trace ID? | How to Use |
| --- | --- | --- |
| Prometheus metric label | No | Use exemplars |
| Prometheus exemplar | Yes | Attach trace ID to samples |
| Loki indexed label | No | Keep trace ID in log lines/structured metadata |
| Loki derived field | Yes | Extract ID to create links |
| Tempo trace ID | Yes | Primary ID for looking up traces |
| Grafana dashboard variable | Yes | Enter ID to filter panels |

### Do Not Put Sensitive Data into Spans/Logs

Do not add passwords, access tokens, cookies, emails, card numbers, or request payloads to span attributes, baggage, or logs. A trace ID is a correlation ID, not a store for business payloads. Log only approved metadata such as module, event type, outcome, and error code.

### Restrict Access

- Protect Prometheus, Loki, and Tempo with appropriate authentication/RBAC.
- Do not share dashboards containing production logs with users lacking permission to read that data.
- Configure retention aligned with data policies.
- Restrict querying/exporting of traces and logs containing sensitive operational details.
- Do not expose Actuator metrics/tracing endpoints publicly beyond what is needed.

## 12. Common Issues When Panels Fail to Open Traces

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No exemplar markers on chart | Prometheus exemplar storage not enabled or scrape not using OpenMetrics | Check feature flag, scrape format, and exemplars in exposition |
| Exemplar has trace ID but clicking doesn't open Tempo | Grafana Prometheus data source missing internal exemplar link or wrong label name | Check exemplar label and Tempo data source |
| Tempo panel returns no results | No traces yet, wrong service name, too narrow time range, or dropped by sampling | Widen time range and test TraceQL in Explore |
| Clicking log doesn't open trace | Loki derived field regex doesn't match or internal link disabled | Test regex against sample log line and check datasource |
| Trace doesn't open logs | Trace to logs not configured in Tempo or missing tag mapping | Check both Tempo and Loki data sources |
| Trace-to-logs returns too many lines | Filtering only by trace ID pulls all logs in the trace | Add span ID or extra LogQL filters |
| Trace-to-metrics shows no link | Span missing mapped attribute or metric label has a different name | Inspect span attributes and Prometheus labels |
| Dashboard shows no module spans | Module instrumentation disabled or call did not cross an instrumented boundary | Check Spring Modulith observability and actual traces |
| Service Graph lacks module nodes | Modules run within the same service | View the trace waterfall; Service Graph does not replace the module graph |
| Logs exist but no trace | Issue with sampling, exporter, collector, or trace backend | Check trace pipeline and sampled flag |
| Trace ID doesn't match logs | Context propagation or inconsistent logging pattern | Check MDC, async executors, and trace ID field name |
| Slow query when filtering by trace ID | Trace ID indexed as a Loki label or query scans too many logs | Move trace ID to structured metadata/line field and filter in pipeline |

### Diagnostic Flow

```mermaid
flowchart TD
    A["Panel cannot open trace"] --> B{"Is there a trace ID?"}
    B -->|No| C["Check sampling, instrumentation, and request context"]
    B -->|Yes| D{"Does the trace exist in Tempo?"}
    D -->|No| E["Check exporter, collector, tenant, and time range"]
    D -->|Yes| F{"Opening from exemplar or log?"}
    F -->|Exemplar| G["Check OpenMetrics, Prometheus exemplar storage, and Grafana link"]
    F -->|Log| H["Check Loki field, regex, and internal link"]
    G --> I["Open trace and inspect spans"]
    H --> I
```

Do not tweak PromQL, regexes, or data links before confirming that the trace actually exists in Tempo. If the backend has no trace, a panel link cannot conjure one.

## 13. Hands-On Exercise: Building a Request-Related Trace Dashboard

**Scenario:** A Spring Modulith application has `order`, `inventory`, `payment`, and `notification` modules. Spring Boot exports HTTP request metrics, Micrometer Tracing produces spans, Prometheus stores metrics, Loki stores logs, and Tempo stores traces.

Steps:

1. Add Actuator, Prometheus registry, Micrometer Tracing bridge, and exporter; enable module instrumentation matching your Spring Modulith version.
2. Expose `/actuator/prometheus`, configure Prometheus to scrape the app, and enable exemplar storage.
3. Verify Prometheus scrapes OpenMetrics and receives exemplars containing trace IDs.
4. Add Prometheus and Tempo data sources in Grafana; configure an exemplar internal link from Prometheus to Tempo.
5. Create a Time series panel for request rate by `uri` and `method`; verify exemplar markers on samples.
6. Create a Tempo TraceQL panel to find error traces and traces with `trace:duration` above a threshold.
7. Standardize logs to include `trace_id`/`span_id`; send logs to Loki.
8. Configure a Loki derived field to extract trace ID and link to Tempo.
9. Configure Tempo Trace to logs and Trace to metrics; verify both directions.
10. Send a successful order request and a failing payment request. Open traces from exemplars/logs and inspect instrumented module spans.
11. Create a `$traceId` dashboard variable and a lookup panel `{ trace:id = "$traceId" }`.
12. Verify `trace_id` does not appear in Prometheus labels or Loki indexed labels; confirm trace ID appears only in exemplars, the trace store, or log fields/metadata.
13. Write a short runbook: from a high-latency panel, click an exemplar, locate the failing/slow span, open related logs, and view metrics around the request timestamp.

**Expected result:** The dashboard lets you move from an anomalous metric to a specific trace, from logs to traces, and from spans to metrics/logs; operators can pinpoint the module/span associated with a request without inflating cardinality with trace ID labels.

## References

- [Spring Boot 3.5 — Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): HTTP request metrics, Prometheus endpoint, and exemplar support.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing, sampling, and correlation IDs in logs.
- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): configuring exemplar links from metrics to traces.
- [Grafana — Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/): displaying exemplars and opening traces from metric samples.
- [Grafana Tempo — Configure trace to logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): bidirectional linking between Tempo and Loki.
- [Grafana Tempo — Configure trace to metrics](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-metrics/): linking spans to Prometheus metrics.
- [Grafana Tempo — TraceQL query examples](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-query-examples/): querying error traces, slow traces, and traces by service.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): enabling exemplar storage.
- [Micrometer — Prometheus implementation](https://docs.micrometer.io/micrometer/reference/implementations/prometheus): exemplars, trace IDs, and OpenMetrics exposition.

**Takeaway:** A request-related trace panel needs a path connecting aggregated signals to a trace ID. Prefer exemplars for metrics, derived fields for logs, and TraceQL for trace panels; keep trace IDs out of metric/Loki labels to avoid high cardinality.
