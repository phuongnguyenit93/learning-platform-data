# Data Flow from Backend to the Chart Users See

When opening a dashboard, users only see a line graph, a big number, or a log table. Behind that output sit multiple steps: the application emits signals, the observability system collects and stores them, Grafana sends an appropriate query, returned data is normalized, and the panel turns that data into visuals. Understanding each step helps build accurate dashboards and pinpoint where things broke when a chart looks unexpected.

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana acts as the query, analysis, and visualization layer for metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible data sources. Grafana typically stores dashboard definitions, users, and data source configurations in its own configuration database; **raw observability data** normally lives in specialized backends, not inside dashboards.

## 1. The Big Picture: Two Related but Separate Flows

Two flows must be distinguished:

- **Write flow (ingestion):** Services and infrastructure generate metrics, logs, and traces; collection pipelines ship them to Prometheus, Loki, and Tempo. This flow keeps running even when nobody has a dashboard open.
- **Read flow (query and render):** A user opens a dashboard or Explore; Grafana queries data sources with a time range and filters, receives results, and renders charts in the browser.

```mermaid
flowchart TB
    APP["Applications / infrastructure"] --> INS["Instrumentation, exporters, collectors"]
    INS --> PROM[("Prometheus • Metrics")]
    INS --> LOKI[("Loki • Logs")]
    INS --> TEMPO[("Tempo • Traces")]

    USER["User"] --> UI["Browser: Grafana UI"]
    UI -->|"Panel queries, time range, variables"| SERVER["Grafana server / data source plugin"]
    SERVER <-->|"PromQL"| PROM
    SERVER <-->|"LogQL"| LOKI
    SERVER <-->|"TraceQL / trace ID"| TEMPO
    SERVER -->|"Results / data frames"| UI
    UI --> TRANS["Transformations + field options"]
    TRANS --> PANEL["Time series / Stat / Table / Logs / Trace view"]
    PANEL --> USER
```

The diagram shows the common path for data sources queried through the Grafana server. Details can vary by plugin and access mode, yet the core idea remains: **backends supply data, queries select data, and panels decide how to present it**.

### Which Backend Owns Which Signal?

| Signal Type | Common Generation and Storage | Query Language | What Grafana Can Display |
|---|---|---|---|
| **Metrics** | App/exporter exposes counters, gauges, histograms; Prometheus typically *scrapes* endpoints or receives via compatible write paths | PromQL | Time-series curves, Stat, Gauge, Heatmap |
| **Logs** | App writes logs; Grafana Alloy or a compatible collector/agent collects and ships them to Loki | LogQL | Timestamped log lines with labels and content; log counts over time |
| **Traces** | App creates spans with OpenTelemetry or compatible SDK; collector forwards traces to Tempo | TraceQL or trace ID lookup | Spans, parent–child relationships, and durations in a trace waterfall |

A single checkout operation may simultaneously increment a request counter, emit an error log line, and produce a multi-span trace. These three signals share a common origin, yet **they do not link automatically** just because three backends have been added to Grafana: matching labels, trace IDs, and link configurations are required.

## 2. How Is Data Generated and Shipped to Backends?

Suppose the `checkout` service handles an HTTP request:

1. The application increments `http_server_requests_total{service="checkout",status="500"}` on an error response. If a duration histogram is configured, it also updates the corresponding buckets.
2. The application emits a log record, such as `level=error service=checkout trace_id=abc123 message="payment timeout"`. An agent/collector reads the log and forwards it to Loki with configured labels.
3. The tracing SDK creates spans for the request and outbound calls to downstream services; spans sharing the same trace ID are sent via a collector to Tempo.
4. Each backend stores and indexes data according to its own model. Prometheus primarily stores numeric time series with labels; Loki indexes log stream labels; Tempo stores traces and supports search according to backend capabilities and configuration.

Two important notes:

- **Scrape vs. push:** Prometheus usually pulls metrics actively from `/metrics` endpoints; logs and traces are usually pushed by agents/collectors. Never assume applications push all telemetry straight into Grafana.
- **Labels determine queryability:** Metrics might use `service="checkout"`, logs `service_name="checkout"`, and traces `resource.service.name="checkout"`. Understand the mapping across systems; never assume identical field names or syntax.

## 3. What Happens When a User Opens a Dashboard?

A dashboard holds multiple panels, and each panel may have multiple queries or data sources. For a typical Time series panel, the lifecycle follows these steps.

### Step 1 — The Browser Loads the Dashboard Definition

Grafana UI receives the dashboard definition: panel layout, queries, data sources, variables, display options, links, and access permissions. The user chooses a time range such as **Last 30 minutes** and a variable value `service=checkout`. This configuration defines the questions Grafana will ask, **not the chart data itself**.

### Step 2 — Grafana Builds the Concrete Query

Inside the panel, the dashboard author configures PromQL, LogQL, or the relevant query editor. Grafana substitutes variables and macros, passing start/end timestamps, query mode, desired resolution (such as `maxDataPoints`, `intervalMs`), and other options.

For example, a requests-per-second panel uses PromQL:

```promql
sum(
  rate(
    http_server_requests_total{
      service="$service"
    }[$__rate_interval]
  )
)
```

When `$service` is `checkout`, Grafana substitutes that value to build the actual query sent to Prometheus. `$__rate_interval` is a Grafana macro that picks a `rate()` window suited to both scrape interval and query resolution. These macros **are not native PromQL syntax** when querying Prometheus directly.

If a variable allows selecting multiple services or *All*, regex matching such as `service=~"$service"` is usually needed alongside proper variable formatting. Choosing `=` instead of `=~` is a frequent cause of blank panels.

### Step 3 — Grafana Sends the Request to the Data Source

For typical server-side data sources, the browser sends query requests to the Grafana backend, commonly via an API such as `/api/ds/query`. Grafana resolves the data source/plugin, applies access context, and uses the configured connection to query the underlying backend. For Prometheus, this usually hits instant or range query APIs; for Loki and Tempo, endpoints and response shapes differ.

Credentials and connection details must be configured properly on the data source; end users should never need to embed backend passwords inside panel queries. Some plugins use different execution paths or access mechanisms, so do not assume every query follows an identical network hop.

### Step 4 — The Backend Executes the Query

Prometheus selects metric series matching the label selectors and time range, computes `rate()` and `sum()`, and returns timestamped numeric samples. Loki filters streams/lines with LogQL and optionally computes log-based aggregations. Tempo searches traces or returns a trace by ID.

Here is an important distinction: **Prometheus evaluates PromQL; Grafana does not re-evaluate all PromQL over raw samples itself**. Likewise, LogQL is processed by the Loki backend, and TraceQL capabilities depend on Tempo.

### Step 5 — Grafana Receives and Normalizes Results

The data source plugin converts backend responses into a unified structure panels can consume; Grafana generally represents data as **data frames**. A frame contains typed fields such as `time`, `number`, and `string`, optionally with labels and metadata. A conceptual view of a request-rate series:

| Time (UTC) | Value | Labels |
|---|---:|---|
| 10:00:00 | 42.6 | `service=checkout` |
| 10:00:15 | 45.2 | `service=checkout` |
| 10:00:30 | 44.1 | `service=checkout` |

This is an **illustration of computed requests/second data**, not the literal JSON wire format of the API. Logs may carry timestamp, line, and label fields; trace results carry span/trace structures suited to the trace viewer. Not every signal turns into a two-column numeric table.

### Step 6 — The Panel Turns Data into Visuals

In the standard dashboard pipeline, the Grafana frontend applies configured panel transformations—such as filtering fields, renaming columns, computing derived values, or joining frames. Next, the panel applies field and visualization settings: units, axis orientation, colors, legend, thresholds, value mappings, and navigation links.

For example:

- **Time series** plots timestamps on the X-axis and requests/sec on the Y-axis.
- **Stat** reduces a series to a single value such as the last value or mean using the chosen calculation.
- **Table** renders columns with optional renaming, sorting, and value mappings.
- **Logs** highlights timestamps, labels, and log line content.
- **Trace view** plots spans across time and call hierarchy.

Not all processing happens in the browser: data sources, server-side expressions, and certain plugins can also transform data before returning it. Standard panel transformations, however, should be understood as a **post-query step**, distinct from operations written inside PromQL or LogQL.

## 4. Factors That Make the Same Backend Render Differently

| Factor | What Does It Change? | Common Mistake Example |
|---|---|---|
| **Time range** | The queried time window, e.g., 15 minutes vs. 24 hours | Incident happened yesterday while dashboard is set to Last 15 minutes |
| **Resolution / step** | Density of points over time; Grafana factors in chart width and minimum intervals | Step too coarse, smoothing out brief spikes |
| **Variables** | Values substituted into query filters | `service` label on metrics differs from label name on logs |
| **Query functions** | Statistical meaning of returned values | Plotting a cumulative counter directly instead of `rate()` and reading it as current traffic |
| **Transformations** | Which fields/rows/series are kept, joined, or recalculated | `Reduce` removes the time axis; `Join` without a matching key empties the table |
| **Field options** | How numbers are formatted and labeled | Latency measured in seconds displayed with a millisecond unit |
| **Timezone** | How timestamps map to local display time | Misreading incident timestamps when comparing against UTC logs |
| **Refresh interval** | How often new queries are dispatched | Chart appears frozen because auto-refresh is turned off |

Specifically, `maxDataPoints` and `intervalMs` act as hints/constraints for determining resolution; do not treat them as a guarantee that every backend always returns an exact fixed number of points.

## 5. End-to-End Example: From HTTP 500 to Charts and Traces

An operations team sees `checkout` error rates climb at 10:05. They can move from a high-level aggregate down to details across all three signal types.

**Step A — Metrics tell "how much, since when".** A Time series panel queries the HTTP 5xx response percentage:

```promql
100 *
sum(
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_server_requests_total{
    service="checkout"
  }[$__rate_interval])
)
```

If the application actually emits those metrics and labels, the result is the **percentage of failed traffic** over the `rate()` window. The panel unit should be set to **Percent (0–100)**. When there is zero traffic or missing series, the expression may yield *No data*; never interpret *No data* as 0% errors. Metric and label names must match your real data.

To inspect p95 latency when the backend emits a classic histogram bucket metric:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
)
```

Results are in **seconds** if the bucket metric carries the `_seconds_bucket` suffix as defined. This query applies to classic histograms; native histograms or differently named metrics require an adjusted expression.

**Step B — Logs explain "what error messages occurred".** Using the same time range and service, open Explore with Loki:

```logql
{service_name="checkout"} |= "timeout"
```

Explore returns matching log lines. If a log record includes `trace_id`, the operator can follow a link to the corresponding trace when a **derived field/data link** and Tempo data source are configured. A Loki label like `service_name` only works if it actually exists in ingested log streams; Grafana does not infer it from metric labels.

**Step C — Traces explain "which step was slow or failed".** In Tempo, look up the trace by the trace ID copied from logs or search traces using TraceQL, for example:

```traceql
{ resource.service.name = "checkout" }
```

Opening a trace shows total duration, spans across `checkout` and downstream services, status codes, and timing for each segment. TraceQL queries depend on the span attributes actually collected and Tempo's search capabilities.

For the **metrics → logs → traces** journey to work seamlessly, explicit connectors must be in place: matching service labels, trace IDs logged in log lines, configured derived fields or data links, and—if using metric exemplars—emitted exemplars with matching query/display configuration. Simply adding three data sources to a dashboard does not link the signals automatically.

## 6. Three Places to Keep Distinct: Query, Transformation, and Visualization

Consider a requirement: "compute requests/sec, display a single number that turns red above a threshold":

1. **Query:** `rate()` and `sum()` in PromQL produce the requests/sec time series; this calculation runs in Prometheus.
2. **Transformation/reduction:** The panel may pick the last value of the series or transform fields. Selecting *Last* vs. *Mean* over the same window produces different final numbers.
3. **Visualization/field config:** Stat renders the number with unit `req/s` and colors it when exceeding the threshold. A threshold only controls formatting under configured conditions; it does not mean an alert fired.

Similarly, a Table panel might fetch error counts and total requests from two queries, join them by key/time, and compute a ratio. Still, whenever a statistical calculation belongs to time-series math, prefer computing it in the backend where feasible to preserve semantics and performance and avoid misaligning timestamps or labels.

**Grafana Alerting** is a separate execution path: alert rules are evaluated on a schedule by the alerting engine regardless of whether anyone has a panel open. A red threshold in a dashboard does not create an alert rule.

## 7. When a Chart Is Wrong or Empty, Where Should You Check?

Instead of tweaking colors or panel options blindly, work backward through the layers:

| Symptom | Likely Causes | Practical Check |
|---|---|---|
| *No data* across all panels | Data source connection failure, query outside data retention/window, backend not ingesting | Verify data source connection, run a minimal query in **Explore**, widen the time range |
| One panel empty while backend has data | Wrong metric name, label, variable, regex, query mode, or transformation | Inspect **Query inspector** to compare sent query vs. response; temporarily disable transformations |
| Curve climbs steadily even under steady traffic | Plotting a cumulative counter directly | Compare raw metric against `rate(counter[window])` |
| Latency values off by 1,000x | Confusing seconds and milliseconds | Verify metric name, instrumentation docs, and panel unit |
| Brief incident missing on chart | Time range or step/resolution too coarse | Zoom into a narrower range; inspect interval, min interval, and `maxDataPoints` |
| Slow panel | Long query range, high-cardinality label sets, expensive regex, or too many refreshing panels | Check query timing in inspector, narrow query scope, consider recording rules/backend tuning |
| Cannot jump from logs to traces | Missing trace ID, field parse error, unconfigured derived field/data link | Inspect actual log line, trace ID field, and Tempo link configuration |

A repeatable debugging workflow:

1. Open **Explore** and run a minimal query directly on the target data source.
2. Verify **time range, timezone, variable values**, and actual labels present in the data.
3. Use **Query inspector** on the panel to inspect the variable-expanded query, request, response, and timing metadata when available.
4. Compare returned data against display output; temporarily disable transformations or switch the panel to Table to inspect raw fields.
5. Fix the query, transformation, unit, or link based on whichever layer shows the discrepancy.

If the backend genuinely holds no samples, logs, or spans for the selected period, changing the chart type will never conjure new data.

## 8. Where Do Permissions and Query Costs Live?

- **Browser:** renders dashboards, handles interactions, triggers queries, and displays visuals; opening panels or changing variables dispatches new queries.
- **Grafana server and data source config:** enforces application-level sessions/authorization, connects to data stores, and handles security settings. Manage folder/dashboard and data source permissions per organizational policy; dashboard view access is not a replacement for backend data access controls.
- **Observability backends:** govern data availability, query limits, and compute cost. Long time ranges, high-cardinality series, broad log scans, or rapid refreshes can impose heavy load.

A 10-panel dashboard can fire numerous queries on every refresh; exact counts depend on targets, data sources, and caching. When building incident dashboards, favor sensible time windows, selective queries, meaningful labels, bounded resolution, and moderate refresh intervals. Caching, recording rules, or built-in optimizations can lower load depending on the backend and deployment version/configuration.

## 9. Mini Lab: Trace a Panel End to End

Assume Prometheus already collects `http_server_requests_total` with a `service` label. Practice in a lab environment where you have access:

1. Go to **Explore → Prometheus**, run `http_server_requests_total{service="checkout"}`, and observe the raw counter. If no data returns, verify actual metric and label names before continuing.
2. Run `sum(rate(http_server_requests_total{service="checkout"}[$__rate_interval]))` and compare it with the raw counter: this shows requests/sec rather than cumulative total requests.
3. Create a **Time series** panel, set a ~30-minute window and an appropriate unit; vary the time range to observe how point counts and curve shapes change.
4. Open **Query inspector**; examine the query after Grafana expands macros and inspect the response/data frames.
5. Switch visualization to **Stat**, testing *Last* vs. *Mean* reduction. Note why the same time series produces two different numbers.
6. If Loki and Tempo are available, query service logs and try opening a trace ID from a log; document any missing link settings if navigation fails.

After completing the lab, answer for yourself: **where was the data first emitted, where did the query execute, which step sets units and colors, and if a panel shows no data, which layer should you inspect first?** That mindset turns Grafana from a simple graphing tool into a system analysis instrument.

## Key Takeaways

A Grafana chart follows the pipeline **signal emitted → backend stores and executes query → Grafana receives data frames → transformations and field options → panel renders in browser**. To read charts accurately, always verify *data source, query, time range, transformations, and units*; to investigate deeper, connect metrics, logs, and traces through shared labels and identifiers explicitly instrumented and configured across layers.
