# Relationship Between Data Sources, Queries, Panels, and Dashboards in Grafana

## 1. The Big Picture

Grafana is a platform for querying and visualizing system observability data. Inside a Grafana dashboard, four concepts—**data source**, **query**, **panel**, and **dashboard**—form a dependency chain:

1. **Data source** tells Grafana which system to connect to and which query mechanism to use.
2. **Query** specifies the data to retrieve: time series, log events, traces, or aggregated results.
3. **Panel** runs one or more queries and turns the results into charts, tables, stat tiles, or other visualizations.
4. **Dashboard** groups panels together and passes shared context such as time range and filter variables so operators can monitor a system from multiple perspectives.

```mermaid
flowchart LR
    B[(Observability backend<br/>Prometheus / Loki / Tempo)]
    DS[Data source<br/>connection and auth]
    Q[Query<br/>filter and aggregate data]
    P[Panel<br/>render results]
    D[Dashboard<br/>organize multiple panels]
    V[Time range / Variables<br/>dashboard context]

    B <--> DS
    DS --> Q
    Q --> P
    P --> D
    V --> Q
    V --> P
```

Key distinction: **Prometheus, Loki, Tempo, or compatible backends are what ingest, store, and serve signals under your deployment architecture; Grafana typically connects to and queries those systems for display**. Creating a data source in Grafana does not generate metrics, logs, or traces on its own. Likewise, a dashboard does not store a static copy of the displayed telemetry; it normally stores **configurations** for panels, queries, layout, variables, and options.

In the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, learners apply this relationship to design dashboards for metrics, logs, and traces, investigate incidents in Explore, parameterize queries with variables and transformations, link signals, and manage permissions and provisioning.

## 2. Four Structural Layers and Their Responsibilities

| Component | What Does It Hold or Decide? | Question to Answer | Example |
|---|---|---|---|
| **Data source** | Source type, endpoint, authentication, connection settings | *Where is the data and how does Grafana query it?* | Data source `prom-main` connects to Prometheus; `loki-prod` connects to Loki |
| **Query** | Expression, filters, aggregations, query time window | *Which measurements or records do we want to fetch?* | PromQL computing HTTP 5xx error rate; LogQL filtering `error` logs |
| **Panel** | One or more queries, visualization type, units, transformations, thresholds, data links | *In what format does the viewer need to see the result?* | Time series of error rate, Stat showing requests/sec, Logs panel |
| **Dashboard** | Multiple panels, layout, time range, refresh, variables, links, and access permissions | *Which views belong side by side to support decisions?* | Health dashboard for the `checkout` service |

This relationship is **many-to-one in configuration context**, not a strict one-to-one constraint at each layer:

- One data source can be reused by **multiple queries and multiple panels**.
- One panel can contain **multiple queries** (often labeled `A`, `B`, ...) and expressions combining them. With the *Mixed data source* option, a panel can even combine different sources, though differences in data shapes and units must be handled carefully.
- One dashboard contains **multiple panels**. Panels can pull metrics from Prometheus, logs from Loki, and trace data from Tempo.
- A query does not dictate the visualization type: the same data can fit a Time series, Stat, or Table depending on the operational question.

### A Data Source Is a Connection, Not the Data Itself

A data source configuration typically includes a name, plugin type, URL/endpoint, authentication credentials, and backend-specific options. After creating a source, clicking **Save & test** verifies connectivity at the level supported by the plugin. However, a successful connection test **does not guarantee** that the specific metrics, labels, log streams, or traces requested by a query actually exist.

| Signal | Common Backends | Query Language / Method | Typical Output |
|---|---|---|---|
| Metrics | Prometheus or PromQL-compatible stores | **PromQL** | Timestamped numeric series, aggregated by labels |
| Logs | Loki | **LogQL** | Timestamped log lines, filterable or usable to derive log metrics |
| Traces | Tempo | **TraceQL**, trace ID lookup, and compatible capabilities | Traces consisting of spans and inter-service execution relationships |

For instance, a system may collect metrics via exporters and Prometheus scraping, ship logs through a collector to Loki, and send spans through OpenTelemetry Collector to Tempo. Grafana uses three data sources to investigate those three signals. If an ingestion pipeline to one backend breaks, changing panel colors or dashboard layout will not fix the missing data gap.

## 3. How Do Queries Connect Data Sources to Panels?

When a user opens a dashboard, Grafana resolves the time range, selected variable values, and panel configurations. Each panel then sends its queries to the appropriate data source; the plugin forwards the request to the backend and receives results. Grafana processes the results for rendering based on the panel type and options.

```mermaid
sequenceDiagram
    actor U as Viewer
    participant D as Dashboard
    participant P as Panel
    participant S as Grafana data source
    participant B as Observability backend
    U->>D: Select time range and service variable
    D->>P: Provide time range, variables, refresh
    P->>S: Query with interpolated variables and time range
    S->>B: Send query via backend protocol
    B-->>S: Return data / query error
    S-->>P: Data frame / query result
    P-->>U: Chart, table, or error message
```

Configuration layers that are often confused:

| Layer | Example | Meaning |
|---|---|---|
| **Backend filtering** | `service=~"$service"` in PromQL/LogQL | Reduces returned data and defines the exact measurement scope |
| **Backend aggregation** | `sum(rate(...))` in PromQL | Evaluates computations inside the source's query engine |
| **Panel transformation** | Join, Organize fields, Reduce | Transforms data frames **after query results arrive**, for display purposes |
| **Panel visualization** | Time series, Table, Stat, Heatmap | Chooses how results are displayed; does not alter raw backend data |
| **Dashboard variable** | `$service`, `$environment` | Injects selected values into queries or links across multiple panels |

An empty panel can have many causes: unreachable data source, no series/logs matching the filter, wrong time range, invalid calculation output, or a transformation dropping the required field. Always trace **from the query result outward**, rather than assuming the visualization is at fault.

### Time Range and Resolution

Dashboards usually define a **shared time range** and **refresh interval**. Time-based queries inherit this context; individual panels can optionally set relative time overrides or time shifts. Viewing the last 15 minutes versus the last 24 hours with the same PromQL expression can yield a differently shaped curve because the data window and sampling step change.

Grafana provides time macros/variables such as `$__interval` and, for Prometheus, `$__rate_interval`. For `rate()` queries on Prometheus counters, `$__rate_interval` is generally safer than hardcoding `[1m]`, as it accounts for sampling step and scrape interval considerations. Even so, it should be verified against real data. Overly aggressive refresh intervals or too many heavy queries can overload backends.

## 4. End-to-End Example: Error Investigation Dashboard for the Checkout Service

Suppose an application includes `checkout` and `catalog` services. It sends metrics to Prometheus, logs to Loki, and traces to Tempo. To keep examples consistent, we **assume** both metrics and logs carry a `service` label, HTTP metrics carry a `status` label, latency histograms use a `_bucket` suffix, and traces carry `resource.service.name`. You **must verify these names against your actual instrumentation and pipeline**; Grafana does not automatically synchronize label names across backends.

### Step 1 — Create and Verify Data Sources

In Grafana configuration, create or select Prometheus, Loki, and Tempo data sources for your environment. Verify endpoints, permissions, and connection health as guided by each plugin. Use **Explore** to run a minimal query on each source before building panels. Explore lets you inspect labels, log structure, traces, and query outputs without modifying an active dashboard.

### Step 2 — Define a Shared `$service` Variable

In the dashboard, create a variable named `service` of type **Query**, using the Prometheus data source. An example expression to retrieve label values in Prometheus variable configuration is:

```text
label_values(http_requests_total, service)
```

Select `checkout` to focus on a single service. If multi-value or *All* selection is enabled, use the regex matcher `=~` in PromQL/LogQL and verify variable formatting/interpolation settings. Variables **do not create new labels**; they only list and inject existing values. If Loki uses `service_name` while Prometheus uses `service`, each query must map to the correct label name for that source.

### Step 3 — Panel A: HTTP 5xx Error Rate from Prometheus

Set the panel's data source to Prometheus. Use PromQL to compute the ratio of HTTP 5xx requests over total requests:

```promql
sum(rate(http_requests_total{service=~"$service", status=~"5.."}[$__rate_interval]))
/
clamp_min(
  sum(rate(http_requests_total{service=~"$service"}[$__rate_interval])),
  1e-9
)
```

`rate()` computes the per-second growth rate of the **counter** over time; `sum()` aggregates series; division yields an error ratio in `[0, 1]` when labels are complete. `clamp_min()` prevents division by zero, though when traffic is absent, a `0` or `No data` reading must be interpreted carefully—it does not prove the service is healthy. Set visualization to **Time series**, unit to **Percent (0.0–1.0)**, and reference thresholds aligned with actual SLOs. Confirm that the metric exists, `status` contains three-digit HTTP codes, and numerator and denominator share the same scope.

This panel answers **"When did the error rate change?"**, though it does not explain what caused the errors.

### Step 4 — Panel B: p95 Latency from Prometheus

If the backend exposes a **classic histogram** `http_request_duration_seconds_bucket`, you can compute p95:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service=~"$service"}[$__rate_interval])
  )
)
```

Visualize as **Time series** with unit **seconds (s)**. This formulation aggregates all filtered series into a single distribution; if you need p95 per endpoint or instance, retain those labels in `sum by (...)`. The formula applies to **classic histograms**; if the application emits native histograms or uses a different metric name, adjust the expression to match the actual format. p95 represents the 95th percentile latency, not the duration of a single individual request.

### Step 5 — Panel C: Error Logs from Loki

Select the Loki data source and use LogQL:

```logql
{service=~"$service"} |= "error"
```

Display using the **Logs** visualization and keep the time range aligned with the metrics panels. The `|=` substring filter in this example is case-sensitive; if logs use a JSON `level` field, inspect the real log format in Explore and use an appropriate parser/field filter. A sample log entry might look like:

```json
{"service":"checkout","level":"error","message":"payment timeout","trace_id":"4f2c..."}
```

This is illustrative data only. Loki stream labels and JSON fields inside the log **payload** are distinct concepts; `service` in the stream selector only works if it is actually an indexed **stream label**.

The log panel answers **"When the error rate spiked, what events did the system emit?"**. A log line containing `trace_id` can also serve as a bridge to the associated trace.

### Step 6 — Open the Corresponding Trace in Tempo

In the Tempo data source, use **Explore** to look up the trace ID found in logs or search for traces by collected attributes. Example TraceQL to find traces for the service:

```traceql
{ resource.service.name = "checkout" }
```

Search filters only work when the corresponding attributes are collected, retained, and indexed/searchable. When opening a trace, examine spans, parent–child relationships, execution durations, errors, and inter-service calls to answer **"At which step was the request slow or failing?"**. TraceQL returns trace search metadata; the trace viewer renders individual span details. Tempo data does not automatically turn into a time-series curve simply because Tempo was added as a data source.

### Step 7 — Arrange Panels on One Dashboard

Example layout:

| Dashboard Area | Panel | Operational Question |
|---|---|---|
| Top row | HTTP 5xx rate (Time series) | Is there an error spike, and when did it start? |
| Top row | Latency p95 (Time series) | Did request latency degrade at the same time? |
| Next row | Error logs (Logs) | What related error messages or exceptions appeared? |
| Investigation area | Links to Explore/Tempo | Which traces capture the affected requests? |

Place the `service` variable and time range at the dashboard level. Remember that each panel still holds its own query and data source configuration. A dashboard gives panels a **shared observability context**; it does not automatically merge all metrics, logs, and traces into a single unified dataset.

## 5. Linking Across Signals: From Chart to Root Cause

Effective incident investigation commonly flows **metrics → logs → traces**, though it does not strictly have to start with metrics:

```mermaid
flowchart TD
    M[Metrics: 5xx rate spikes<br/>Prometheus]
    L[Logs: timeouts in same window<br/>Loki]
    T[Trace: slow call span to payment<br/>Tempo]
    H[Hypothesis and verification<br/>root-cause investigation]
    M -->|Narrow timestamp / service| L
    L -->|Matching trace_id| T
    T --> H
```

To make context switching across sources meaningful, design **consistent identifiers** into your telemetry from the start:

- Keep service and environment identifiers reconcilable across metrics, logs, and traces, even if label names differ.
- Propagate **trace ID** across services and inject trace IDs into logs if you want to pivot from log lines to traces.
- Configure panel **data links**, Loki **derived fields**, or metric **exemplars** linked to traces (if supported) so users can open Explore/Tempo with context intact; these links must be declared and tested and do not appear automatically in every setup.
- Ensure time ranges, permissions, and retention across sources are sufficient to locate related signals. An expired trace cannot be opened even if the link still renders.

**Investigation example:** the 5xx panel shows a spike at 10:05; narrow the time range to 10:00–10:10, filter `checkout` logs, find `payment timeout`, open the trace ID from the log, and observe that the RPC span to `payment` took most of the duration. This forms a helpful **chain of evidence** to test a dependency hypothesis, though on its own it is not enough to declare root cause without also checking deployment events, system load, and corroborating facts.

## 6. Roles of Transformations, Variables, and Panel Options

### Variables: Controlling Query Scope

Variables can come from query results, custom lists, or other designer-configured sources. When a viewer picks `service=checkout` and `environment=prod`, only panels referencing those variables update their filters accordingly. Panels with hardcoded filters or no variable references do not respond to user selections.

With multi-value filters, pay close attention to how Grafana **formats/escapes** variables for each query language: PromQL/LogQL typically use regex matchers (`=~`) for multi-value selections, whereas TraceQL or SQL follow different syntax rules. Never interpolate uncontrolled variables into queries without checking the interpolated output in the query editor.

### Transformations: Post-Query Processing

For example, a Table panel may run two queries returning `service, error_rate` and `service, request_rate`. The **Join by field** transformation can merge both results by `service`; **Organize fields** renames and reorders columns; **Reduce** extracts the latest value for a Stat panel. Understand data frame structure, join keys, and field types: joining on mismatched timestamps or labels produces confusing values or blank rows. Whenever an aggregation can be performed in the backend, consider running it at the source to minimize data transfer.

### Visualization, Field Options, and Thresholds

The exact same value `0.042` displays as **4.2%** when the unit is set to 0–1 percent, or as **0.042%** or another number if the wrong unit is picked. Red thresholds do not alter the underlying query and **do not automatically create alert rules**; alerting has its own lifecycle, evaluation conditions, and configuration. A panel fed by accurate data can still mislead viewers if its unit, reduction method, or axis scale is configured incorrectly.

## 7. Saving Dashboards, Permissions, and Provisioning

Once designed, a dashboard must be **saved** to be shared. Distinguish configurations that have different lifecycles:

| Object | What Needs Management | Risk When Confused |
|---|---|---|
| Data source | Endpoint, credentials, query permissions, UID | Dashboards point to the wrong source or fail with permission errors |
| Query/panel | Query expression, thresholds, transformations, panel links | Incorrect numbers or heavy, slow dashboards |
| Dashboard/folder | Layout, variables, view/edit permissions, and version history (depending on config) | Users lose access or overwrite dashboards accidentally |
| Provisioning | Source configs and dashboard definitions managed via files or config automation | Direct UI edits can be overwritten by the managed configuration source |

**Permissions** must be considered at least at the dashboard/folder level and at data source/backend access level. Having view permission on a dashboard does not always imply permission to query every data source. Never put tokens, passwords, or secrets into dashboard JSON, public variables, or link URLs. In multi-team environments, scope data sources and permissions appropriately, especially when logs contain sensitive information.

**Provisioning** enables consistent, code-managed definitions of data sources and dashboards. When managed this way, the configuration source and sync/deployment pipeline should be treated as the source of truth. Stable data source UIDs, consistent naming conventions, and environment-aware links prevent dashboards from looking identical in name while querying the wrong backend.

## 8. Troubleshooting Workflow When Panels Are Empty or Wrong

| Symptom | First Check | Resolution Path |
|---|---|---|
| **No data** on a panel | Time range, variables, filters, whether the metric/label or log stream exists | Run the query directly in Explore; test a minimal query and add filters back incrementally |
| **Data source error** | Endpoint, authentication, network, query permissions | Inspect connection settings and specific error messages from the data source/backend |
| Chart shows all zeros | Is there traffic, do counter series exist, is division or `rate()` appropriate | Inspect numerator and denominator separately; verify metric type and scrape interval |
| Unexpected values or units | Unit, transformation, reduction, aggregation, percentile math | Compare raw query output against rendered value; verify seconds/milliseconds and percent scales |
| Changing variable does not update panel | Does the query actually reference `$service`; is multi-value syntax valid | Inspect interpolated query and check actual labels in the backend |
| Log has trace ID but trace will not open | Derived field mapping, data link, trace ID validity, retention, Tempo permissions | Look up the trace ID directly in Explore/Tempo; verify link configuration |
| Dashboard loads slowly | Panel count, time range, refresh rate, expensive queries, high cardinality | Optimize backend queries, reduce fan-out/resolution where suitable, increase refresh interval |

A practical debugging sequence isolates layers one by one: **(1) verify data source → (2) run query in Explore → (3) inspect panel query response → (4) check transformations/visualization → (5) check variables and dashboard context**. This locates the fault without having to delete and rebuild the whole dashboard.

## 9. Practice Exercise

**Scenario:** the ops team receives an alert that `checkout` has had an elevated error rate over the past 30 minutes. You have read access to metrics in Prometheus, logs in Loki, and traces in Tempo.

Complete the following steps:

1. In **Explore**, verify that request metrics and logs exist for `checkout`; record the actual metric and label names rather than assuming the example names.
2. Create a dashboard with a `service` variable and three panels: 5xx error rate, p95 latency, and error logs. Set the time range to 30 minutes and verify all panels update when switching `service`.
3. Explain why the error-rate panel shows `No data` when selecting a service with zero requests, and explain why `No data` should not be assumed to mean 0% errors.
4. From a log containing a trace ID, attempt to open the trace in Tempo; if no link exists, describe the derived field/data link configuration needed and how to verify the trace still exists.
5. Verify units for error rate and latency as well as the refresh interval. Save the dashboard in an appropriate folder; describe who can view/edit it and how updates should be handled if the dashboard is provisioned.

**Completion criteria:** every panel clearly identifies its data source and query; the dashboard presents panels with consistent filter and time context; the learner distinguishes backend query results from transformations/visualizations; and there is a concrete workflow to trace from a metric anomaly to related logs and traces.

## 10. Key Takeaways

**Data sources answer "where to query"; queries answer "what to fetch"; panels answer "how to display it"; dashboards answer "which signals belong side by side for monitoring and investigation".** Variables and time range supply shared context, transformations reshape results at the panel layer, and data links plus trace IDs bridge metrics, logs, and traces. A dashboard delivers operational value when this chain aligns with real telemetry, queries are verifiable, access is properly controlled, and configuration is maintained consistently.
