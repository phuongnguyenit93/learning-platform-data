# Choosing the Query Builder or Code Mode by Data Source in Grafana

## 1. Objective: choosing how to write queries based on the operational question

In Grafana, a panel displays correctly only when its query returns meaningful data. Dashboard designers generally have two ways to build a query:

- **Query builder (Builder, visual query editor):** select metrics, labels, filters, operations, or data fields through UI controls. This tool helps explore the data source structure and avoid certain syntax errors.
- **Code mode (Code, text editor):** enter expressions directly in the query language, such as **PromQL** for Prometheus, **LogQL** for Loki, **TraceQL** for Tempo, or SQL for supported sources. The author must manually manage semantics, syntax, scope, and performance.

The two modes are **two query-authoring interfaces for a single data source**, not two different types of data or storage engines. **Not every plugin provides both Builder and Code**, and features, button labels, and switching capabilities may vary across Grafana and plugin versions.

In the **Panel Queries** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, this skill helps learners design dashboards that query metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; and then use Explore, panels, variables, transformations, and signal linking to analyze system incidents.

After this lesson, learners will know how to:

1. Choose Builder or Code based on the **data source language**, the question to answer, complexity, and verifiability.
2. Read queries in terms of filters, aggregations, time ranges, and result units.
3. Distinguish between **query editing mode**, **query type**, **returned data format**, and **panel visualization**.
4. Run verification in Explore, inspect errors using Query inspector, and place verified queries into a dashboard.
5. Recognize limitations when using variables, Mixed data source, and conversions across metrics, logs, and traces.

## 2. From data source to panel result

A query in Grafana does not exist in isolation. It is configured according to the data source plugin, then evaluated in the context of the time range, dashboard variables, and access permissions.

```mermaid
flowchart LR
    D[Data source<br/>Prometheus / Loki / Tempo / SQL]
    E{What does the query editor<br/>support?}
    B[Builder<br/>select metrics, labels, conditions]
    C[Code<br/>write PromQL, LogQL, TraceQL, SQL]
    Q[Query sent<br/>with time range, variables]
    R[Data frames / logs / traces]
    P[Panel<br/>transformations, visualization]
    D --> E
    E -->|Has Builder| B
    E -->|Has Code| C
    B --> Q
    C --> Q
    Q --> R --> P
```

Designers need to distinguish **four layers of choice**:

| Layer | Example | What does it determine? |
|---|---|---|
| **Data source/plugin** | Prometheus, Loki, Tempo, PostgreSQL | API, data types, query language, and query capabilities |
| **Query editor** | Builder or Code | How the user creates/edits the query |
| **Query mode/format** | Range/Instant in Prometheus; logs/metric query in Loki; time series/table in some SQL plugins | How results are evaluated and formatted, depending on the source |
| **Panel visualization** | Time series, Table, Stat, Logs, Trace view | How Grafana presents results; does not make an invalid query valid |

For example, switching Prometheus from **Builder to Code** does not turn a Range query into an Instant query. Changing a panel from **Time series to Table** also does not turn a timestamped metric query into a list of log events.

## 3. Rules for choosing Builder or Code

| Need | When Builder is usually suitable | When Code is usually suitable |
|---|---|---|
| Initial exploration | Metric/label is unknown; want suggestions from the backend | Exact expression is already known or need to test an existing query |
| Simple filters | Filter `job`, `service`, `environment` via the UI | Need to combine filters with conditions, joins, or complex expressions |
| Built-in operations | `rate`, `sum`, `count`, group by if Builder supports them | Multi-layer aggregations, quantile handling, vector joins, subqueries |
| Log exploration | Select stream labels, built-in filters/parsers in Loki Builder | Need deep LogQL pipelines, `unwrap`, metric queries from logs |
| Trace search | Search form with service attributes, time, duration | TraceQL queries with multi-attribute conditions, operators/combinators |
| SQL and other sources | Form to select tables, columns, filter/group if the plugin provides it | JOIN, CTE, window function, conditional calculations |
| Learning and collaboration | Easy to see selected filters, easy to guide UI operations | Easy to copy, review, reuse, and version-control as text |
| Optimization | Useful for simple queries, easy to inspect each component | Need to fine-tune queries and analyze execution cost |

**There is no rule that "Builder is always better than Code" or vice versa.** The final output is what must be checked: whether the expression uses the right quantity, denominator, labels, time window, and unit. Builder is just an interface; it does not know every assumption about instrumentation or system SLOs.

A practical workflow is to **use Builder to explore**, verify the data, and then switch to Code **when the expression exceeds Builder's capabilities** or the team needs to manage the formula explicitly. If the plugin does not support full bidirectional conversion, back up the query or record the conditions before switching: advanced expressions might not be represented intact in Builder.

## 4. Common workflow in Explore and Panel editor

### 4.1. Starting from Explore

1. Open **Explore**, select the data source, and set a time range with actual data.
2. Check whether the plugin provides Builder, Code, or specialized query forms. For plugins with two modes, choose the appropriate mode.
3. Start with a minimally restrictive condition and confirm the backend returns data. Add filters, aggregations, and grouping labels step by step.
4. Read the results: series names, labels, timestamps, values, log fields, or span attributes. Check units at the source.
5. When needed, open **Query inspector** or your Grafana version's request/response view to inspect the interpolated query, response time, and backend errors.
6. Move the verified query into an appropriate panel; configure visualization, unit, transformations, and document limitations.

**Explore** is suited for independent experimentation; **Panel editor** is where you integrate the query into a dashboard and adjust display options. Do not debug a broken query by changing colors or chart types before verifying the backend returns the right data.

### 4.2. Common components in a panel

| Component | Purpose | Notes |
|---|---|---|
| **Data source selector** | Select plugin/backend for the query | Must match the right environment, tenant, and access permissions |
| **Query A, B, ... / Ref ID** | Identify each query in the panel | Ref ID lets expressions reference a query; it is not a metric name |
| **Builder/Code toggle** | Switch editing interface if supported | May not preserve expressions that Builder does not support |
| **Query options** | Limit sampling step, data points, cache/timeout depending on features | Changing resolution can change presentation or backend load |
| **Time range and variables** | Define time span and context filters | A panel may have a time override; label names across sources may differ |
| **Format / query type** | For example Prometheus Range/Instant; SQL Time series/Table | Plugin-dependent, not synonymous with switching Builder/Code |
| **Transformations** | Process data frames after querying | Cannot replace proper aggregation at the backend |
| **Visualization + unit** | Charts, tables, logs, seconds, bytes, percent | Display unit must match the returned quantity |

For example, a panel has **Query A** computing total requests/second and **Query B** computing error requests/second. You can use an appropriate expression or a single combined PromQL query directly to compute the error ratio; it must be clear which queries are applied and whether they share the same scope and time range.

## 5. Prometheus: from selecting metrics in Builder to PromQL in Code

Prometheus uses **PromQL** to query metrics. In Grafana, the Prometheus query builder typically allows selecting metrics, label filters, and operations such as rate, aggregation, or group by; Code mode lets you write expressions directly.

### 5.1. Problem: request traffic by service

Suppose an application exposes the counter `http_requests_total` with labels `service` and `environment`. We need a chart of requests/second for each service in `prod`.

**Thinking when using Builder:**

1. Select the Prometheus data source and the metric `http_requests_total`.
2. Add the label filter `environment = prod`. If there is a service variable, add a `service` filter with an appropriate operator.
3. Add a **Rate** operation on the counter; choose an appropriate evaluation range (in panels, you can usually use the `$__rate_interval` macro).
4. Add **Sum** and group by `service`. The order rate-then-sum matters because counters can reset per instance.
5. Run the query as **Range** to view the traffic curve over time.

Equivalent expression in **Code mode**, without a service variable:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

If the dashboard has a `service` variable and needs to support multiple values, you can use:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

When using `${service:regex}`, ensure the `service` variable has been created and its values are formatted as a **valid regex**. Exact formatting syntax, escaping, and "All" behavior must be verified using the interpolated query; do not assume all plugins format variables identically.

**Meaning:** `rate()` on a counter returns **requests/second** over a sliding window; `sum by (service)` sums series belonging to the same service. This is **traffic rate**, not total requests over the entire dashboard time range. If you only want a single number at evaluation time, consider **Instant** with Table/Stat; if you want a trend, use **Range** with Time series.

### 5.2. When Code is more suitable: HTTP 5xx error ratio

To compute the ratio of requests returning 5xx status over total requests, you must keep the same measurement point, scope, and statistical window across numerator and denominator:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[$__rate_interval])
)
```

Set the panel unit to **Percent (0.0–1.0)** because the result is a `0..1` ratio when data is complete and the numerator's scope is a subset of the denominator's. Do not multiply by `100` if you have selected the 0–1 percentage unit. The query may yield no useful result when total traffic is 0, or when series lack the status label; **No data does not mean 0% errors**.

Builder can help create individual `rate`/`sum` operations, but multi-layer divisions and special conditions are usually easier to control in Code. Even when using Code, you must verify the metric name, `status` label, and how instrumentation counts requests: the backend does not automatically prove that HTTP 5xx covers errors at the ingress/gateway.

### 5.3. Latency percentiles: avoiding semantic errors from aggregation

If the backend exposes a **classic histogram** `http_request_duration_seconds_bucket`, the service-wide p95 can be written as:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="prod"
      }[$__rate_interval]
    )
  )
)
```

The result is in **seconds**, suitable for Time series. This is a **bucket-dependent p95 estimate**. Do not average per-pod p95 values and call it the service-wide p95. With native histograms or different metric naming, the expression must match the actual structure. Code makes each step explicit and facilitates reviewing mathematical meaning.

## 6. Loki: Builder for filtering logs, Code for expressing LogQL pipelines

Loki provides **LogQL**, consisting of **log queries** that return log lines and **metric queries** that return numeric series computed from logs. This distinction is critical when choosing a panel type.

### 6.1. Builder helps explore streams and filter events

Suppose Loki already has stream labels `service="checkout"` and `environment="prod"`. In Builder, select stream labels and content filter conditions if supported by the plugin/version; observe the results in Explore before adding complex pipelines.

In Code, an equivalent simple log query can be:

```logql
{service="checkout", environment="prod"} |= "error"
```

The result is **log lines**, each with a timestamp, stream labels, and message content. The filter `|= "error"` is a case-sensitive string filter; lines with uppercase `ERROR` may not match. Do not call a log line an HTTP error request.

If the logs are actually JSON containing a `level` field, you can use a pipeline:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

`| json` extracts fields from the log line content; `level="error"` here filters on the parsed label/field. If logs are not JSON, have a different field name, or fail to parse, the query must change. `service` in the selector must be an **actual stream label**; a JSON field with the same name does not automatically become an indexed label in the selector.

### 6.2. Code fits metric queries from logs

To compute **error log lines per second** over a 5-minute window:

```logql
sum(
  rate(
    {service="checkout", environment="prod"}
      | json
      | level="error"
    [5m]
  )
)
```

The result is **lines/second**, which can be used with Time series. Distinguish this from `count_over_time(...[5m])`, which returns the **estimated count of log lines within each 5-minute window**, not a rate/second. For metric queries like this, a simple Builder may not yet support all parsing, filtering, and aggregation steps; in that case, use Code and verify each stage in Explore.

When log volume is low or the pipeline drops logs, the query may still run without reflecting full request traffic. Do not use **log error lines/s** as a substitute for **HTTP 5xx requests/s** without cross-checking the emitting source and sampling.

### 6.3. Dashboard variables in Loki

If there is a `service` variable with single or multi-select values, an example selector in Code is:

```logql
{service=~"${service:regex}", environment="prod"} |= "error"
```

The regex matcher `=~` is typically suited for multi-value; verify the interpolated query when "All" is selected, especially if label values contain regex metacharacters. In Loki, stream label filters strongly affect query scope: choosing labels with reasonable cardinality reduces the number of streams scanned. Do not turn high-uniqueness `trace_id` or `request_id` into stream labels just for filtering convenience.

## 7. Tempo: Search/Builder and TraceQL Code have different semantics from logs/metrics

Tempo queries **traces**, where each trace consists of multiple spans with resource attributes, span attributes, timestamps, durations, and parent–child relationships. In Grafana Explore, the Tempo plugin may provide **trace ID lookup**, an attribute-based search form, and **TraceQL**; tab names and Builder/Code capabilities depend on the version, so do not assume every release has a Builder/Code toggle like Prometheus.

### 7.1. Searching via form when attributes are known

For initial investigation, use form fields to search by service, time, duration, or span status **if supported by the plugin UI**. For example, to find traces belonging to service `checkout` around an error time:

1. Select the Tempo data source in Explore.
2. Choose the corresponding search type, enter service `checkout` and the time range covering the incident.
3. Run the search, open a trace from the results, and inspect the span tree/waterfall, durations, and tags.
4. If you already have a **trace ID** from logs, direct ID lookup is usually more accurate than a broad search.

### 7.2. TraceQL in Code

An example TraceQL query filtering by a resource attribute:

```traceql
{ resource.service.name = "checkout" }
```

This expression finds traces having matching span/resource attributes within the search scope. It **does not produce a p95 latency time series**, nor does it guarantee capturing every request, because instrumentation, sampling, retention, and search limits affect results. Advanced TraceQL conditions must match the deployed Tempo version; test queries in Explore and inspect actual attribute fields.

Querying traces in Code is often needed when search criteria exceed simple forms, yet you must not automatically infer that a single slow trace represents all traffic. To derive metrics from traces, some deployments have **metrics-generator/span metrics/service graphs**; in that case the output is already a metric with its own collection rules and must be queried and interpreted accordingly.

### 7.3. Linking logs to traces

If Loki logs contain `trace_id` and Tempo stores the corresponding trace, you can configure **derived fields/data links** to open the trace directly from a log line. Even when the panel pulls data from Loki, the link still requires the right Tempo data source, a valid trace ID, access permissions, and matching retention. Switching Builder ↔ Code does not establish correlation; the underlying data and link configuration create the investigation flow.

## 8. SQL sources and other plugins: non-uniform editing capabilities

Some SQL data sources such as PostgreSQL, MySQL, and Microsoft SQL Server provide a form-based query builder and Code mode, though details vary by plugin/version. For example, to count transactions per minute from an `orders` table:

```sql
SELECT
  date_trunc('minute', created_at) AS time,
  COUNT(*) AS orders_per_minute
FROM orders
WHERE $__timeFilter(created_at)
GROUP BY 1
ORDER BY 1;
```

This example is for **PostgreSQL in Grafana**, using the plugin-supported `$__timeFilter(created_at)` macro to receive the dashboard time range; it is not generic SQL for every database and does not apply to Prometheus/Loki/Tempo. Ensure the `created_at` data type, timezone, and result format suit a time series. The names `orders`/`created_at` are illustrative.

With SQL, Builder works well for simple column selection, filters, and grouping; Code is necessary for **JOIN**, **CTE**, **window functions**, or complex domain logic. Read-only SQL queries should be executed using an account with **least-privilege permissions**. Do not inject unescaped variable values directly into SQL expressions; use macros, variable formatting, and parameterization mechanisms appropriate to the plugin.

For other plugins, consult their specific documentation and UI instead of assuming "Builder" works identically across all data sources.

## 9. Variables, time, and query options: effects in both Builder and Code

### 9.1. Variables

Suppose a dashboard has a `service` variable fetching `checkout` and `catalog` from Prometheus. If users can select multiple values, use the regex matcher `=~` and variable formatting matching the query language. The `${service:regex}` syntax in the PromQL/LogQL examples illustrates formatting values as regex.

Things to verify:

- Value when **All** is selected: is it a match-all regex, a list of label values, or a custom string?
- Actual label names: Prometheus may have `service`, while Loki might use `service_name`; Tempo has `resource.service.name`.
- Are Builder and Code referencing the **same variable**?
- If variable values contain special characters like `.`, `+`, or `-`, is regex interpolation properly escaped?
- Is there data within the selected time range? The list of values from a variable query may differ from the panel's scope.

A variable is a **query-filtering aid**, not an authorization boundary. Users permitted to run queries can alter expressions; tenant isolation and query permissions must be enforced at Grafana/backend/gateway layers appropriately.

### 9.2. Time range, Range/Instant, and resolution

| Concept | Meaning | Example |
|---|---|---|
| **Dashboard time range** | Observed data window | Last 30 minutes |
| **Range query** (Prometheus) | Evaluates expression at multiple timestamps in the range | 5xx ratio graph over time |
| **Instant query** (Prometheus) | Evaluates expression at a single point in time | Table of latest requests/s by service |
| **Range selector** | Data window inside a PromQL/LogQL expression | `rate(counter[5m])` |
| **Step / $__interval** | Query point resolution computed by Grafana for the context | 30-second step when viewing a few hours, depending on panel |
| **$__rate_interval** | Grafana macro for Prometheus `rate()` windows | Picks a reasonable window accounting for scrape interval/resolution |
| **Refresh interval** | How often the panel re-sends the query to update | 30 seconds, 1 minute... |

A **1-hour Range query** can use a **5-minute rate window** at each timestamp; these are two distinct time dimensions. Changing resolution or refresh changes point counts and cost, without altering the metric's definition. For counters, `rate()` requires enough scrape samples; too short a window produces gaps or noise.

### 9.3. Cost and performance

Builder does not guarantee a lightweight query, and Code is not inherently heavy. Governing factors are **number of series/streams, time range length, evaluation step, operation complexity, raw data returned, cardinality**, and backend capacity.

Recommended practices:

- For Prometheus, filter useful labels and perform proper aggregations at the backend; avoid requesting millions of raw series just for one Stat.
- For Loki, choose selective stream label selectors before parsing/filtering log content; bound the time range when searching errors.
- For Tempo, set reasonable time range, service, and search conditions; look up by trace ID when known.
- For SQL, check how queries use indexes, limit returned rows; distinguish database aggregation from panel transformations.

When a panel is slow, inspect the sent query and latency in Query inspector or backend tools, then optimize based on evidence. **Do not judge performance solely by the number of lines of PromQL/LogQL/SQL code.**

## 10. Combining multiple queries and sources in one panel

Grafana can hold multiple queries `A`, `B` in a single panel. For certain data source types and configurations, there is also **Mixed data source** so each query uses its own source; expressions or transformations can combine results when data types are compatible.

```mermaid
flowchart TD
    PA[Query A: Prometheus<br/>requests/s by service]
    PB[Query B: Prometheus<br/>5xx requests/s by service]
    EX[Error ratio calculation<br/>align scope, time, labels]
    VIS[Time series / Stat<br/>percent unit]
    PA --> EX
    PB --> EX
    EX --> VIS
```

**Mathematical note:** dividing `B/A` is valid only if both queries cover the same population, use the same aggregation, align in time, and have a non-zero denominator. In many situations, writing **one complete PromQL expression** directly is easier to verify than combining frames in the panel.

Do not divide Prometheus metrics by Loki error log counts and label it "HTTP error ratio" without proving equivalence across signals. Logs, metrics, and traces differ in semantics, sampling, identifiers, and timing. Use **data links**/`trace_id` to support investigation, while calculations should rely on mathematically related quantities.

## 11. Troubleshooting workflow when Builder or Code yields wrong results

| Symptom | Likely areas to check | Approach |
|---|---|---|
| Builder does not show metric/label | Wrong data source, time range, missing scrape, plugin not loading suggestions | Run a simple query in Explore, check the actual source |
| Code reports syntax error | Wrong language/plugin, missing brackets, invalid selector or operator | Simplify the expression and add parts step by step; read backend error |
| Switching Code → Builder loses formula | Builder does not support complex expressions or conversion is incomplete | Keep a backup of the verified Code query; compare results before/after switching |
| Query runs but shows `No data` | Wrong time range, mis-interpolated variable, mismatched labels, missing tenant/ingest | Inspect interpolated query and run piece by piece |
| Range has data, Instant has none (or vice versa) | Evaluation timestamp, lookback, stale data, format/query type | Check data timestamps and query type; do not guess from visualization |
| LogQL log query errors in Time series | Query returns logs, panel expects numbers | Use Logs panel or metric query `rate/count_over_time` |
| TraceQL returns no results | Missing spans/attributes, sampling, retention, search scope | Use a known trace ID, check timing and ingest |
| Values inflated 100x | Wrong percent unit or multiplied by 100 twice | Check raw query output and panel unit |
| Query slow or times out | Too many series/streams, wide time range, heavy scan/aggregation | Narrow scope, optimize selectors, inspect Query inspector |
| Two queries in panel hard to join | Different labels, timestamps, field types, missing values | Inspect individual frames, identify join keys and semantics |

**Layered troubleshooting workflow**:

1. Define the operational question and the **quantity** needed to answer it.
2. Select the data source and verify real data exists using a minimal query.
3. Choose Builder or Code based on plugin capabilities and expression needs.
4. Add filters → calculations → group by; inspect results and units at each step.
5. Check **query type/format**, variables, time range, and query options.
6. Cross-check results between Explore and Panel editor; inspect raw data in the inspector if discrepancies appear.
7. Only then configure transformations, visualization, thresholds, and data links.

## 12. Hands-on exercise: building two panels and an incident investigation path

**Scenario:** the `checkout` service had an anomaly at 10:05. Prometheus has counter `http_requests_total` with `service`, `environment`, `status`; Loki has JSON logs with stream labels `service`, `environment` and field `level`; Tempo stores traces with `resource.service.name`. This is a **hypothetical system**: before applying in practice, discover actual labels, metrics, and sampling.

### Requirements

1. In Explore, use **Prometheus Builder** to find the request metric and filter `service=checkout`, `environment=prod`. Add Rate, Sum, choose Range; record the generated query, verify the `requests/s` unit and grouping labels.
2. Switch to **Code**, edit or write the HTTP 5xx ratio expression from Section 5.2. Open a Time series panel, set **Percent (0.0–1.0)**, change the time range from 15 minutes to 2 hours, and explain why the curve shape changes.
3. Use **Loki Builder** to filter `checkout` logs; in **Code**, write a query filtering `level="error"` from JSON. Compare the **log query** returning lines and the **metric query** returning `lines/s`. Do not call it the 5xx ratio.
4. In **Tempo Explore**, try Search by service; then run the simple TraceQL from Section 7.2. If a `trace_id` is available in logs, open that trace to see which span is slow. Document limitations due to sampling or retention.
5. Create a dashboard variable `service` and update the Prometheus/Loki queries to safe multi-value filters. Test selecting `checkout`, `catalog`, and `All` by inspecting the interpolated query.
6. Open Query inspector, record the actual sent query/request, response, and query duration; test a condition with no data and distinguish syntax errors from `No data`.
7. Save a description for each panel: data source, query mode, expression meaning, rate window, unit, and possible missing-data behavior. Ensure another engineer can read and verify the dashboard.

### Passing criteria

| Item | Expected deliverable |
|---|---|
| Editor choice | Explain why Builder or Code was chosen for **each source** |
| Prometheus | Correct counter query type; Range/Instant clearly distinguished; accurate unit |
| Loki | Separate log records from metric queries calculating `lines/s` |
| Tempo | Query traces by service or trace ID, not confused with p95 |
| Variables | Correct label names per backend, multi-value and All tested |
| Verification | Verified queries run in Explore and error/No data diagnostic steps |
| Operations | Panel includes description, time range, data links, and proper query permissions |

## 13. Key takeaways

**Builder** suits exploring and assembling queries from plugin-supported components; **Code** suits full expressive control and logic review in PromQL, LogQL, TraceQL, or SQL. Choose the mode based on **the data source and question complexity**, then verify results with Explore, Query inspector, and real data units. **Editor, query type, data frame, and visualization are distinct layers**; changing one does not fix another. When designing Grafana dashboards for incident response, understand metrics–logs–traces semantics, variable filtering, time windows, aggregations, and access permissions before trusting the plotted curve.
