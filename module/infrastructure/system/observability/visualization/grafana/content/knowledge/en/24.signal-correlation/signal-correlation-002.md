# Using Exemplars to Jump from a Metric Data Point to a Representative Trace

## 1. Lesson Objectives

In the **Signal Correlation** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana helps operators observe metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Metrics show the trend and magnitude of a problem; traces show the detailed path of a request. **Exemplars** bridge these two views by attaching a representative trace ID to a specific measurement within a time window.

When a latency chart spikes, operators often have to open Explore, search traces by service and time range, and try multiple results to find a slow request. Exemplars shorten this step: on a metric point, Grafana displays a star marker; the user opens the exemplar, reads the trace ID, and queries the corresponding trace in Tempo.

After this lesson, learners can:

1. Explain what an exemplar is and why it creates a link between a metric sample and a trace.
2. Distinguish exemplar metadata from time series labels and from trace IDs inside logs.
3. Identify appropriate metric types and measurements for attaching exemplars, especially latency histograms and counters.
4. Instrument an application to emit exemplars containing trace IDs in the OpenMetrics format.
5. Distinguish two data paths: applications emitting exemplars directly and Tempo metrics-generator creating exemplars from spans.
6. Configure exemplar storage in Prometheus or forwarding via Grafana Alloy/remote_write.
7. Configure a Prometheus data source in Grafana to link exemplars to Tempo.
8. Enable exemplars on a Time series panel/Explore, read the star marker, and open a representative trace.
9. Diagnose missing exemplars, links returning 404, or traces absent in Tempo.
10. Understand limitations due to sampling, retention, buffers, time range, and access permissions.

> **Scope:** metric names, labels, trace IDs, and configurations in this lesson are examples. They only work when the application/exporter, Prometheus-compatible backend, Tempo, and Grafana are configured accordingly. The trace ID field name must match the actual exemplar data; do not assume every pipeline uses the same name.

## 2. What Is an Exemplar?

An **exemplar** is a representative sample attached to an aggregated measurement in a metric. It typically contains:

- A specific measured value, such as the duration of a single request.
- The timestamp of the measurement.
- A set of exemplar labels, usually including a trace ID.

Exemplars help shift from an aggregated view to a specific event. For example, a latency histogram shows checkout p95 rising; an exemplar can point to the trace of a request that took 2.4 seconds during that window.

### 2.1. Metrics, Exemplars, and Traces Answer Different Questions

| Component | Question | Example |
|---|---|---|
| Metric time series | What is changing and to what degree? | Checkout p95 latency rose from 200 ms to 900 ms |
| Exemplar | Is there a specific measurement representing this data point? | A 2.4 s latency observation with a trace ID |
| Trace | Which services/spans did that request pass through, and where was time spent? | checkout → payment API → database |

An exemplar does not replace a trace store and does not store the full trace. It only provides a reference to open a representative trace already stored in the tracing backend.

### 2.2. Correlation Diagram

~~~mermaid
flowchart LR
    A[Request flows through app] --> B[App creates trace]
    A --> C[Metric observation]
    B --> D[Trace ID]
    D --> E[Exemplar metadata]
    C --> F[Counter / Histogram]
    E --> F
    F --> G[Prometheus-compatible backend]
    G --> H[Grafana Time series]
    H --> I[Exemplar star]
    I --> J[Query with Tempo]
    J --> K[Detailed trace and spans]
~~~

An exemplar links a metric observation to a trace ID; Grafana uses the data source configuration to know which tracing backend should open that trace ID.

## 3. How Are Exemplars Different from Metric Labels?

This is a key design point. **Trace IDs should not become regular time series labels.**

| Property | Time Series Labels | Exemplar Labels |
|---|---|---|
| Attached to | Entire series | A single representative observation/sample |
| Purpose | Distinguish and filter series | Reference a specific event/trace |
| Cardinality | Needs to be low and stable | Can hold nearly unique trace ID values |
| Example | service=checkout, route=/checkout | traceID=4bf92f... |
| Impact | Creates new series for each new combination | Does not create new series just because trace ID changes |

If you add trace_id to histogram labels, every request can create a separate time series. Cardinality will grow rapidly, increasing memory, index, ingestion, and query costs.

Instead, metrics keep stable labels like service, route, and method; exemplars attach the trace ID specifically to an observation.

### 3.1. Example Data Structure

Metric series:

~~~text
http_server_request_duration_seconds_bucket{
  service="checkout",
  route="/checkout",
  le="0.5"
}
~~~

An exemplar of one observation might contain:

~~~text
traceID="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

The trace ID belongs in exemplar metadata, not as a label creating new histogram series. The field name may be traceID, trace_id, or another name configured by instrumentation/generator; Grafana must be configured to match that exact name.

## 4. When Should Exemplars Be Used?

Exemplars are especially useful when a dashboard already indicates an anomaly and the operator needs to open a representative trace.

| Scenario | Suitable Metric | Trace to Open for Investigation |
|---|---|---|
| Rising p95/p99 latency | Request duration histogram | Slow request, spans with large durations |
| Rising error rate | Error counter or request counter with exemplars | Failed request, exceptions, and dependencies |
| Slow database query | Query duration histogram | Trace with slow database/client spans |
| RPC timeout | Timeout counter or RPC duration histogram | Trace with related client/server spans |
| Prolonged queue processing | Job duration histogram | Trace of a long-running job |

An exemplar is an **investigation starting point**. It does not determine root cause by itself, prove all requests are affected, or represent the entire population.

### 4.1. Prefer Histograms for Latency

Histograms record the distribution of observations. Each observe call can attach an exemplar with the corresponding trace ID. When a histogram panel reveals an anomalous latency region, exemplars help open the trace of a specific observation.

Counters can also carry exemplars, such as an error counter increment attached to the trace of the failing request. However, for latency distribution questions, histograms usually provide a more informative view.

## 5. System Prerequisites

To move from a metric point to a representative trace, the entire data path must work:

1. The application creates traces and retrieves the trace ID of the current request.
2. The application or metrics-generator attaches the trace ID to the metric observation's exemplar.
3. Metrics are exported in OpenMetrics format when using direct instrumentation.
4. A Prometheus-compatible backend ingests and stores exemplars.
5. The Grafana Prometheus data source can read exemplars.
6. Grafana configures the exemplar destination pointing to the right Tempo data source.
7. The corresponding trace has been ingested and remains within Tempo's retention.
8. The user has permissions to access both the metrics and trace backends.

If any link is missing, the chart may still display normal metrics without showing exemplars or without being able to open the trace.

### 5.1. Data Source Support

Grafana displays exemplars through the **Prometheus data source**. The underlying backend must support the exemplar API; specific capabilities depend on the backend type and version. For example, current Grafana documentation notes support in Prometheus 2.26+ and Mimir, while Thanos/Cortex in the capability matrix do not support this feature.

Do not assume every PromQL-compatible data source supports exemplars. Check the backend capabilities and deployed version before configuring dashboards.

## 6. Two Ways to Generate Exemplars

There are two common deployment paths. Choose the one fitting your existing architecture; do not mix up their configurations.

### 6.1. Path A — Application Emits Exemplars Directly

The application retrieves the trace ID from the request context, then attaches the ID to a counter or histogram observation. The metrics endpoint exposes data in OpenMetrics format; Prometheus scrapes and stores exemplars.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[OpenTelemetry / tracing SDK]
    B --> C[Trace ID in request context]
    A --> D[Prometheus client metric observation]
    C --> D
    D --> E[OpenMetrics exposition]
    E --> F[Prometheus scrape]
    F --> G[Exemplar storage]
    G --> H[Grafana]
    H --> I[Tempo trace link]
~~~

Python example with Prometheus client (API illustration; use a client version that supports exemplars):

~~~python
from prometheus_client import Histogram

request_duration = Histogram(
    "http_server_request_duration_seconds",
    "HTTP server request duration in seconds",
    ["service", "route"],
)

def record_request(duration_seconds, trace_id):
    request_duration.labels(
        service="checkout",
        route="/checkout",
    ).observe(
        duration_seconds,
        {"trace_id": trace_id},
    )
~~~

In a real application, trace_id must come from the active span context of the request itself, never a dummy ID or hardcoded value. The metric client must actually expose exemplars via OpenMetrics; calling observe with an exemplar does not guarantee every exposition format transmits it.

### 6.2. Path B — Tempo Metrics-Generator Creates Exemplars

Tempo metrics-generator processes spans as they are ingested, generates span metrics, and attaches trace IDs as exemplars. Metrics-generator then remote-writes metrics with exemplars to a Prometheus-compatible backend.

~~~mermaid
flowchart TD
    A[App emits spans] --> B[Tempo]
    B --> C[Metrics-generator]
    C --> D[Span metrics + exemplar trace ID]
    D --> E[Remote write<br/>send_exemplars=true]
    E --> F[Prometheus / Mimir]
    F --> G[Grafana Prometheus datasource]
    G --> H[Tempo trace destination]
~~~

Minimal conceptual configuration example:

~~~yaml
metrics_generator:
  storage:
    path: /var/tempo/generator/wal
    remote_write:
      - url: http://prometheus:9090/api/v1/write
        send_exemplars: true

overrides:
  defaults:
    metrics_generator:
      processors:
        - span-metrics
~~~

This is an illustrative configuration that must be adapted to your deployment. The Prometheus instance receiving remote writes must enable the remote-write receiver endpoint per its version/configuration, and Tempo metrics-generator must be deployed, authorized, and configured for remote write appropriately.

### 6.3. Comparing the Two Paths

| Criterion | App Emits Exemplars | Tempo Metrics-Generator |
|---|---|---|
| Where exemplar is created | In application code/instrumentation | When Tempo processes spans |
| Trace ID source | Request/span context | Trace ID of ingested span |
| Metric | App-created counters/histograms | Span metrics/service graph metrics |
| Metrics target | Prometheus scrape or Alloy remote write | Prometheus-compatible remote write |
| Application changes | Requires metric client instrumentation | Can reduce metric instrumentation changes if spans already exist |
| Dimension control | In metric instrumentation | In metrics-generator processors/dimensions |
| Caveat | Requires OpenMetrics and exemplar-capable client | Requires enabling processor and send_exemplars |

There is no need to generate exemplars from both paths for the same measurement without a clear purpose. Choose a primary metric source to avoid two panels with different semantics sharing the same name.

## 7. Enabling Exemplar Storage in Prometheus

For self-managed Prometheus, enable exemplar storage according to your version.

### 7.1. Feature Flag

Startup argument example:

~~~bash
--enable-feature=exemplar-storage
~~~

Current Prometheus documentation describes exemplar storage using a fixed-size circular buffer storing exemplars across series. The `storage.exemplars.max_exemplars` setting controls buffer capacity; the documented default is 100,000 exemplars.

Exemplar storage has finite capacity and is not a long-term trace store. Exemplars can be evicted when the buffer fills; retention duration depends on volume and configuration. Original traces remain stored in Tempo under its separate retention.

### 7.2. OpenMetrics Exposition

Exemplars are transmitted via OpenMetrics exposition. When scraping directly from an application:

- The client library must support exemplars.
- The endpoint must expose OpenMetrics, not just standard Prometheus text format.
- Prometheus must have exemplar storage enabled.
- Scraping must succeed and samples must contain exemplars.

You can check the endpoint using content negotiation:

~~~bash
curl -H "Accept: application/openmetrics-text" \
  http://application:8080/metrics
~~~

Look for the exemplar section in the output of the metric being inspected and confirm the trace ID field is present. Do not put production URLs/hosts or sensitive data into widely shared check logs.

### 7.3. If Using Grafana Alloy

Alloy can scrape metrics with exemplars and remote-write them to a backend. With `prometheus.remote_write`, enable `send_exemplars = true` on the endpoint:

~~~river
prometheus.remote_write "default" {
  endpoint {
    url            = "https://prometheus.example.invalid/api/prom/push"
    send_exemplars = true
  }
}
~~~

The URL above is only an example. Use the endpoint and authentication provided by your organization; never put real credentials in dashboard files or study materials.

Grafana documentation notes that Alloy does not require the `exemplar-storage` feature flag like Prometheus server. However, verify that Alloy actually scrapes exemplars and the remote-write endpoint accepts them.

### 7.4. Checking Forwarding Status

To verify whether Alloy is sending exemplars, monitor exemplar-related internal metrics such as:

- prometheus_remote_write_wal_exemplars_appended_total
- prometheus_remote_storage_exemplars_in_total

Metric names and availability depend on component/version. Increasing values indicate exemplars are being processed at the corresponding step; you still need to verify that the backend receives them and Grafana can read them.

## 8. Configuring Exemplar Destination in Grafana

Grafana needs to know which tracing data source should open an exemplar trace ID and what field name holds the ID.

### 8.1. Prepare Two Data Sources

Configure:

- **Prometheus data source:** queries metrics and exemplars.
- **Tempo data source:** queries traces by trace ID.

Both sources must point to the same environment/tenant. If Prometheus is production while Tempo is staging, links may open the wrong trace or return 404.

### 8.2. Configuring the Prometheus Data Source

1. Open **Connections → Data sources**.
2. Select the Prometheus data source used by the dashboard.
3. Locate the **Exemplars** section in Settings.
4. Click **+** to add an exemplar destination.
5. Enable **Internal link** if traces are stored in a Grafana data source.
6. Select the Tempo data source under **Data source**.
7. Fill **Label name** matching the trace ID field name in the exemplar labels.
8. Optionally set **URL label** to customize the link's display text.
9. Click **Save & test** or save the data source per admin permissions.

If Internal link is unchecked, you can configure an external URL for the tracing backend. When using an external URL, build the link safely and map the trace ID properly; do not append credentials or raw user input to the URL.

### 8.3. Label Name Must Match Exactly

Examples:

| Actual Exemplar Labels | Label Name in Grafana |
|---|---|
| traceID="..." | traceID |
| trace_id="..." | trace_id |
| traceid="..." | traceid |

Tempo metrics-generator defaults to `traceID`; OpenTelemetry or direct instrumentation may use `trace_id`. Do not guess. Inspect exemplar labels in real data before configuring.

### 8.4. Provisioned Data Sources

If the Prometheus data source is provisioned via YAML/Terraform, some configuration fields may be read-only in the UI. In that case, update the provisioning configuration per governance procedures instead of trying to edit via the UI.

Condensed data source configuration example:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    url: http://prometheus:9090
    jsonData:
      exemplarTraceIdDestinations:
        - datasourceUid: tempo_uid
          name: traceID
~~~

`tempo_uid` is the UID of the Tempo data source in Grafana, not a URL and not a trace ID. Replace it with the actual UID of the target environment.

## 9. Displaying Exemplars on Grafana Time Series

Exemplars are displayed alongside metric data points in the **Time series** visualization. Grafana uses a prominent star marker to indicate where an exemplar exists.

### 9.1. Creating a Panel

1. Open the dashboard and add a panel.
2. Select the Prometheus data source.
3. Write a PromQL query for a metric with exemplars.
4. Choose the **Time series** visualization.
5. Open query/panel options and enable **Exemplars** if the option appears.
6. Choose query type **Range**; exemplars are not returned with Instant query type.
7. Choose a time range covering the metric observations that emitted exemplars.
8. Save the panel and confirm star markers appear on the chart.

Do not use the legacy Graph panel for this flow; current Grafana documentation requires the Time series panel.

### 9.2. Latency Query Example

Suppose the application exposes a histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m])
  )
)
~~~

The query above calculates p95 latency by service/environment. Exemplars are attached to histogram observations; Grafana displays corresponding exemplars if the backend returns them within the query range and panel display is enabled.

Note: exemplars attach to observation/bucket data, so not every aggregated p95 point has its own exemplar. Star markers appear at the exemplar's timestamp rather than necessarily on every data point.

### 9.3. Reading Exemplars on the Chart

1. Locate a star marker on the Time series.
2. Hover over the star to inspect exemplar details.
3. Read the key/value containing the trace ID, e.g., traceID.
4. Click **Query with Tempo** (button label depends on data source).
5. Grafana opens trace details in Explore/trace view.

If a point has multiple exemplars, the UI may show multiple values or a list depending on version and backend.

## 10. From Exemplar to Trace in Tempo

After selecting an exemplar, Grafana uses the trace ID to query the configured Tempo data source.

### 10.1. Reading a Trace

In the trace view, operators can:

- View the trace ID and start time.
- Inspect all spans in timeline format.
- Expand parent/child spans.
- Compare durations across services.
- Inspect span status, events, and attributes.
- Identify which span accounts for most of the latency.

### 10.2. Slow Request Investigation Example

Metrics show checkout p95 rising from 250 ms to 1.4 s. The exemplar opens a representative trace:

| Span | Service | Duration | Observation |
|---|---|---:|---|
| POST /checkout | checkout | 1,400 ms | Overall server span |
| authorize payment | checkout | 1,250 ms | Child span taking most of the time |
| POST /authorize | payment-provider | 1,180 ms | Slow downstream |
| SELECT payment_status | database | 12 ms | Not the main bottleneck |

This trace suggests the payment provider may be the bottleneck. However, inspect additional traces, logs, and dependency metrics before concluding root cause for the entire incident.

### 10.3. Going from Trace Back to Metrics

The exemplar flow in this lesson is **metric → trace**. Grafana also supports the reverse direction via **Trace to metrics**: opening queries for existing metrics in a Prometheus-compatible data source from a span in a trace. Trace to metrics does not require Tempo metrics-generator; it requires the corresponding metrics to already exist and be configured.

Combining both directions helps:

- Metrics → exemplar → trace to find a representative request.
- Trace → metrics to view trends/resources around a service or span.

## 11. Exemplars from Tempo Metrics-Generator

If using Tempo metrics-generator, exemplars can be generated from spans and forwarded to a Prometheus-compatible backend.

### 11.1. Prerequisites

- Metrics-generator target is deployed and running.
- A remote_write endpoint exists such as Prometheus, Mimir, or Grafana Cloud Metrics.
- At least one processor is enabled, e.g., span-metrics.
- `send_exemplars: true` is set on the remote_write endpoint.
- The backend receives exemplars and the Grafana Prometheus data source can read them.

Metrics-generator only creates metrics from spans as they are ingested after the processor is enabled. It does not backfill metrics for previously ingested traces.

### 11.2. Notes on Span Metrics

Metrics-generator can generate metrics such as:

- traces_spanmetrics_calls_total
- traces_spanmetrics_latency
- traces_spanmetrics_size_total

Metric names, labels, and histogram schemas depend on processor version/configuration. Before writing PromQL, inspect actual metrics in Prometheus and identify enabled dimensions.

### 11.3. Notes on Exemplars and Tail Sampling

Exemplars may be generated when metrics-generator processes spans, while tail sampling decides whether to keep or drop the trace at another stage. Consequently, an exemplar can reference a trace ID that Tempo no longer stores, resulting in a 404 link.

This is not necessarily a link configuration bug. Check the sampling policy, decision timing, retention, and whether the trace was kept in Tempo.

## 12. Limitations and Accurate Understanding

| Limitation | Practical Meaning |
|---|---|
| Exemplars are only representative samples | Not every observation has a trace ID |
| Finite buffer | Older exemplars may be evicted when buffer is full |
| Independent trace retention | Metric/exemplar may remain while expired trace can no longer open |
| Sampling | Referenced trace may be dropped by head/tail sampling |
| Missing trace context | Metric observation cannot attach accurate trace ID if app lacks context |
| Not all backends support it | Prometheus-compatible does not guarantee exemplar API support |
| Mismatched time range | Query may miss exemplars outside query range |
| High-cardinality metadata | Trace ID must stay in exemplar metadata, not time-series labels |
| Exemplars do not replace alerting | Alerts still require dedicated metric/rule/alerting pipelines |

### 12.1. Exemplars Are Not a Complete Trace List

If a histogram receives 100,000 observations but only a few carry exemplars, those exemplars are selected examples, not all requests. Use them to open a representative trace and continue searching by service/time/status if more samples are needed.

### 12.2. Exemplars Are Not Trace Retention

Prometheus stores exemplars in a separate buffer; Tempo stores trace spans according to Tempo's retention and storage. These two lifecycles are independent. Increasing the exemplar buffer does not extend Tempo retention, and increasing Tempo retention does not guarantee Prometheus retains the corresponding exemplar.

### 12.3. Exemplars in TraceQL Metrics Are a Different Mechanism

Tempo TraceQL metrics can also return exemplars for range queries, depending on query frontend configuration such as `query_frontend.metrics.max_exemplars` or query hints. Those are exemplars returned by TraceQL metrics queries; they differ from the exemplar flow attached to Prometheus metric samples and Prometheus data source configuration covered in this lesson.

## 13. Security and Governance of Trace IDs

Trace IDs are not passwords or bearer tokens, but they can allow authorized users to locate traces and internal metadata. Therefore:

- Do not use trace IDs as regular metric labels.
- Do not put trace IDs in dashboard titles or public URLs.
- Restrict Tempo and Prometheus read permissions by tenant/role.
- Do not share screenshots containing trace details outside authorized scope.
- Verify data source UID, authentication, and tenant when configuring links.
- Do not put credentials into exemplar labels or custom URLs.

Exemplar labels should only contain the identifiers needed to find traces. Avoid putting emails, customer IDs, raw URLs, or personal data into exemplar metadata.

## 14. Lab: From Histogram Exemplar to Trace in Tempo

### 14.1. Lab Prerequisites

Required:

- Grafana with Prometheus and Tempo data sources.
- Prometheus/Mimir receiving exemplars or Tempo metrics-generator remote-writing exemplars.
- Demo app emitting traces and histogram exemplars, or metrics-generator creating span metrics exemplars.
- Time series panel and Explore access.

If exemplars are not yet available in the environment, configuration steps can be practiced with mock data; do not assume trace links will work if the backend has not ingested real traces.

### 14.2. Step 1 — Verify Exemplars Are Emitted

For the direct application path:

1. Generate a demo request with an active trace context.
2. Record the trace ID from context.
3. Inspect the metrics endpoint using OpenMetrics content negotiation.
4. Check the histogram/counter for an exemplar label containing the trace ID.
5. Confirm Prometheus scrapes the target successfully.

For the Tempo metrics-generator path:

1. Send a demo trace into Tempo.
2. Verify the span-metrics processor is enabled.
3. Confirm the remote_write endpoint enables send_exemplars.
4. Check the metric and exemplar in the metrics backend.

### 14.3. Step 2 — Enable Exemplar Storage and Remote Write

If using Prometheus directly, check the exemplar storage feature flag and buffer configuration. If using Alloy, verify exemplars are scraped and `send_exemplars = true` is set on the right endpoint. If using Tempo metrics-generator, confirm `send_exemplars: true` in remote_write.

### 14.4. Step 3 — Configure Grafana Data Source

1. Open the Prometheus data source.
2. Add an exemplar destination.
3. Enable Internal link.
4. Select the Tempo data source.
5. Enter Label name matching the exemplar labels, e.g., traceID.
6. Save configuration and verify access permissions.

### 14.5. Step 4 — Create Time Series Panel

Use a histogram query:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
~~~

Enable Exemplars in query/panel options, choose Time series visualization, and select a time range containing observations. Confirm star markers appear.

### 14.6. Step 5 — Open Trace

1. Hover over the exemplar star.
2. Confirm the trace ID is displayed.
3. Click **Query with Tempo**.
4. Read the trace timeline and spans.
5. Check whether trace ID, service, start time, and duration match the demo request.

### 14.7. Step 6 — Record Results

| Check | Expected Result |
|---|---|
| Metrics endpoint | Contains exemplar trace ID |
| Prometheus/metrics backend | Query returns metric and exemplar |
| Grafana Time series | Displays exemplar star |
| Exemplar details | Shows accurate trace ID |
| Tempo link | Opens exact trace |
| Trace details | Shows matching spans and service |

**Completion criteria:** from a metric point with an exemplar, the learner opens the representative trace and identifies the span associated with the anomalous metric value.

## 15. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Metric has data but no exemplars | App does not attach exemplars or exporter does not output OpenMetrics | Inspect metrics endpoint and client library |
| Prometheus scrapes metric but does not store exemplars | Exemplar storage not enabled or backend unsupported | Check feature flag/version and capabilities |
| Alloy sends metrics without exemplars | Exemplars not scraped or send_exemplars disabled | Check Alloy components and internal metrics |
| Tempo span metrics exist without exemplars | Metrics-generator processor/remote_write misconfigured | Check processors and send_exemplars |
| Exemplar appears without Query with Tempo | Exemplar destination unconfigured or wrong label name | Check Prometheus datasource → Exemplars |
| Link opens wrong trace backend | Wrong Tempo data source UID selected | Check internal link destination |
| Link returns 404 | Trace not stored, tail-sampled out, or expired retention | Search trace ID directly in Tempo and check sampling |
| Exemplar star missing on dashboard | Panel is not Time series or Exemplars disabled | Check visualization and query options |
| Exemplars missing on Instant query | Prometheus exemplar queries only support Range queries in Grafana | Switch query type to Range and re-check time range |
| Explore shows exemplars but dashboard does not | Different panel/query config or different time range | Compare datasource, query, and time |
| Only some observations have exemplars | Instrumentation attaches exemplars to a subset of samples | Check exemplar sampling/reservoir and client library |
| Trace ID not recognized | Label name mismatch with traceID/trace_id | Inspect actual exemplar labels |
| Trace opens but wrong tenant | Prometheus and Tempo use different tenants | Check datasource headers/tenant mapping |
| Link is slow | Tempo query/storage or network slow | Check Tempo health, backend, and query latency |
| Old exemplars disappear | Finite buffer or backend retention | Check exemplar buffer and time range |

### 15.1. Diagnostic Sequence

~~~mermaid
flowchart TD
    A[Cannot open trace from metric] --> B{Exemplar on metrics endpoint?}
    B -->|No| C[Check instrumentation / OpenMetrics]
    B -->|Yes| D{Backend stores exemplars?}
    D -->|No| E[Check feature flag / remote_write]
    D -->|Yes| F{Grafana shows star?}
    F -->|No| G[Check datasource, panel, and query options]
    F -->|Yes| H{Query with Tempo works?}
    H -->|No| I[Check label name, Tempo UID, tenant]
    H -->|Yes but 404| J[Check sampling, retention, and trace ingest]
    H -->|Yes| K[Read trace and spans]
~~~

## 16. Self-Check Exercises

### Exercise A — How Are Exemplars Different from Labels?

A team adds trace ID to the `trace_id` label of a histogram so they can look up requests. What is the consequence?

**Answer:** each trace ID can create a new series, causing cardinality to surge. Trace ID should live in exemplar labels attached to observations, while metric series retain stable labels like service/route.

### Exercise B — Why Is OpenMetrics Needed?

An application calls the observe API with an exemplar, yet Prometheus sees no exemplars.

**Guided answer:** check whether the client library supports exemplars, whether the endpoint exposes OpenMetrics rather than only Prometheus text format, whether Prometheus has exemplar storage enabled, and whether scrapes succeed.

### Exercise C — Grafana Lacks Query with Tempo

Time series shows stars and trace IDs, but there is no Query with Tempo button. List what to check.

**Answer:** Prometheus datasource must have an exemplar destination; Internal link enabled; exact Tempo datasource selected; Label name matching the trace ID field; user must have access permissions.

### Exercise D — Tempo Link Returns 404

The trace ID in the exemplar looks valid, but Tempo cannot find the trace.

**Guided answer:** check whether the trace was ingested, tenant, retention, tail sampling, and data source UID. With Tempo metrics-generator, exemplars may be created before tail sampling decides whether to keep the trace.

### Exercise E — Does Every Request Have an Exemplar?

A histogram has 50,000 observations but displays only a handful of exemplars.

**Answer:** not every observation necessarily has an exemplar. Exemplars are representative samples, and their count also depends on instrumentation/client sampling, storage buffers, query range, and backend.

### Exercise F — Which Path to Choose?

An application does not yet have a metric client, but already sends spans to Tempo. The team wants span metrics with exemplars.

**Guided answer:** consider Tempo metrics-generator with the span-metrics processor and remote_write with `send_exemplars: true`; check the Prometheus-compatible receiver and Grafana datasource.

### Exercise G — Why Shouldn't the Dashboard Use the Legacy Graph Panel?

Metrics have exemplars, but the dashboard uses the legacy Graph visualization.

**Answer:** current exemplar display requires the Time series panel. Switch the panel to Time series and enable Exemplars in query/panel options.

### Exercise H — Do Exemplars Replace Alerts?

A panel has exemplar stars. Can that serve as an alert when latency increases?

**Answer:** no. Exemplars are investigative links from samples to traces; alerts require dedicated rules/conditions, evaluation, notifications, and response workflows.

### Completion Checklist

- [ ] Explain exemplars and their role connecting metrics with traces.
- [ ] Distinguish exemplar labels from time-series labels.
- [ ] Choose appropriate counter/histogram metrics.
- [ ] Know OpenMetrics and exemplar-capable client library prerequisites.
- [ ] Know how to enable exemplar storage in Prometheus.
- [ ] Know how to configure Alloy/Tempo metrics-generator remote_write.
- [ ] Configure Prometheus datasource pointing to Tempo with the exact label name.
- [ ] Enable Exemplars in Time series panels.
- [ ] Open traces via Query with Tempo and inspect spans.
- [ ] Understand sampling, buffer, retention, and tenant boundaries.
- [ ] Know how to diagnose missing stars, wrong links, or 404s.

## 17. Official References

- [Grafana — Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/).
- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/).
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/).
- [Grafana Cloud — Configure and use exemplars](https://grafana.com/docs/grafana-cloud/send-data/traces/configure/exemplars/).
- [Prometheus — Feature flags: exemplar storage](https://prometheus.io/docs/prometheus/latest/feature_flags/).
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/).
- [Prometheus — Configuration: exemplar storage](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).
- [Prometheus Python client — Exemplars](https://prometheus.github.io/client_python/instrumenting/exemplars/).
- [Grafana Tempo — Metrics-generator configuration examples](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-generator/configuration-examples/).
- [Grafana Tempo — Metrics from traces](https://grafana.com/docs/tempo/latest/metrics-from-traces/).
- [Grafana — Configure trace to metrics correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-metrics/).

**Key takeaway:** an exemplar is a reference from a **metric observation to a representative trace**. To use it, the application or Tempo metrics-generator must emit exemplars, a Prometheus-compatible backend must store/forward them, Grafana must map the exact trace ID to Tempo, and the trace must still exist in the right tenant. Keep trace IDs in exemplar metadata rather than time-series labels; enable Exemplars on Time series panels; when you see a star, open the trace to verify spans and find the cause. Exemplars shorten the investigation path, but they do not represent every request and do not replace trace retention, sampling policies, or alerting.
