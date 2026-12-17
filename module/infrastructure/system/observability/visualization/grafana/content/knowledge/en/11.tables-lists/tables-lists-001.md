# Use Table When You Need to Compare Multiple Attributes Simultaneously

A Grafana dashboard typically has multiple Time series panels for request rate, error rate, p95 latency, and in-flight requests. They help show **what changes over time**, but when you need to answer "Among 20 services, which service currently has high errors, high latency, and significant traffic?", reading 20 charts one by one can be slow and hard to cross-reference. **Table** puts multiple attributes of the same entity into **a single row**, making it easy to sort, filter, compare, and pick where to investigate next.

This lesson belongs to the **Tables and Lists** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module guides you through designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. This lesson focuses on **choosing the right use case for Table, modeling rows/columns, and avoiding tables that look clean but compare semantically mismatched values**.

After this lesson, you can:

- Recognize when Table is more effective than Time series, Stat, or Logs visualization.
- Define **the unit of a single row** (grain), the identifying key, and the set of attributes to compare.
- Build a service comparison table from Prometheus using queries that return values at the same timestamp, then apply transformations when needed.
- Distinguish missing rows, null cells, zero values, and undefined ratios when joining multiple results.
- Use number formatting, thresholds, colors, sorting, and data links to turn a Table into a starting point for drilldown.
- Verify performance, data completeness, access permissions, and dashboard maintainability via provisioning.

## 1. What Questions Does Table Solve?

Time series is suitable for detecting the *start time and shape* of fluctuations. Table is suitable for answering *which entities need attention and how they differ across attributes*. The two visualizations complement each other rather than completely replacing one another.

| Operational question | Preferred visualization | Why |
| --- | --- | --- |
| When did error rate start rising? | **Time series** | Time axis shows progression, peaks, and recovery |
| Which service has the most notable error rate, latency, and traffic? | **Table** | Each row is a service, with multiple metrics placed side by side |
| What is the current cluster-wide error rate? | **Stat** with context | One prominent number suffices for a narrow question |
| What are the contents of specific timeout logs? | **Logs/Explore**, optionally Table when comparing fields | Preserves timestamps, content, and record attributes |
| Which requests have a slow span in the inventory step? | **Trace view/Explore**, optionally trace list | Need to go from a result list into the trace waterfall |
| Which pods have high memory, frequent restarts, and belong to the same namespace? | **Table** | Compare multiple attributes of each pod simultaneously |
| Are two regions experiencing an incident at the same time? | Time series combined with Table | Table isolates entities, timeline cross-references progression |

**Signal to use Table:** you need to cross-reference **multiple attributes with different meanings across the same set of entities**. If there is only one number to emphasize, Stat can be more compact. If the primary goal is understanding second-by-second changes, Table may lose essential progression.

### A Good Table Helps the Reader Make Decisions

Suppose this is illustrative data from a lab environment, over the same evaluation window:

| Service | Request/s | 5xx (%) | p95 (ms) | In-flight | Next step |
| --- | ---: | ---: | ---: | ---: | --- |
| checkout | 120 | 7.2% | 1,840 | 65 | Open errors by route and trace |
| inventory | 90 | 0.8% | 930 | 31 | Inspect latency by dependency |
| catalog | 310 | 0.1% | 180 | 20 | Continue monitoring |
| payment | 15 | 5.0% | 420 | 4 | Check error count and low traffic |

This is an **example table**, not real data from an actual system. Readers can prioritize checkout, but should not conclude root cause simply because both p95 and 5xx are high. For payment, 5% at low traffic requires inspecting the actual request count and statistical window to assess confidence.

## 2. Design "What One Row Is" Properly Before Designing Columns

In data modeling, **grain** is the level of detail of each row. Without defining grain first, a Table easily creates duplicate rows, breaks joins, or causes readers to compare mismatched entities.

Consider three different designs:

| Grain | Row key | Reasonable attributes |
| --- | --- | --- |
| Each **service** in the lab environment | `environment + service` | Request/s, error rate, p95, replica count |
| Each **service in a region** | `environment + region + service` | RPS by region, 5xx by region, latency by region |
| Each **route of a service** | `environment + service + route` | RPS, errors/s, error rate, p95 by route |

A row `service=checkout` cannot simultaneously hold **global request/s** and **region A-only latency** without explicitly stating the scope. Two values may be individually accurate yet **incomparable as attributes of the same row**.

### Determine Whether the Key Is Stable

Keys should accurately represent the entity over the displayed time range:

- `service` alone may suffice for a **single-environment** dashboard; it is insufficient if multiple environments share the same service name.
- `pod` or `instance` can change after deployment; a pod-level table is suitable for observing runtime behavior, but a pod name should not be treated as an immutable business identifier.
- `route` must follow a normalization convention. Raw path values containing user IDs, such as `/orders/123`, can cause high cardinality; instrument route templates like `/orders/{id}` by system design.
- When data comes from two sources, `service` and `service_name` may represent the same concept but **do not automatically become the same key**. Map them explicitly.

**Avoid one row per sample:** if you want a "current status of services" table, you do not need one row per timestamp for every service. Choose **one appropriate value per service at the same timestamp/window**, or switch intentionally to a time-row historical design.

## 3. Distinguish Attribute Groups on a Row

Do not throw numbers into a table while ignoring metric types and calculation windows.

| Column | Nature | Unit | Window/condition to document |
| --- | --- | --- | --- |
| `request_rate` | Counter rate of increase | req/s | `rate(counter[5m])` or an intentional window |
| `errors_per_sec` | Error counter rate of increase | errors/s | Same request set and time window as request rate |
| `error_rate` | Ratio of errors/requests | % | Positive denominator, consistent filter conditions |
| `p95_latency` | Latency quantile | s or ms | Correct histogram type, bucket set, and window |
| `inflight` | Gauge | concurrent requests | Evaluated at an appropriate timestamp and pod scope |
| `last_seen` | Sample freshness | seconds or timestamp | Sample type, evaluation timestamp |
| `owner`, `runbook` | Metadata | text/link | Clear metadata governance source |

A strong table typically groups columns as **identity → health → capacity/load → operational telemetry quality → actions**. For example:

1. **Identification:** service, environment, or region.
2. **Health:** error rate, p95/p99 latency, availability per defined indicator.
3. **Scale/load:** requests/s, concurrent requests, or queue depth.
4. **Measurement reliability:** freshness, sample count, target scrape; missing data must be displayed clearly.
5. **Action:** data link opening a detail dashboard, Explore logs, or an authorized runbook.

You do not have to cram every column into one Table. If a table becomes so wide that readers must scroll horizontally constantly, split it into purpose-specific tables or use drilldown instead of forcing every attribute onto one view.

## 4. Preparing Data from Prometheus: One Value per Service

Suppose Prometheus has illustrative metrics:

- `http_requests_total{service,environment,status}`: counter of recorded requests.
- `http_request_duration_seconds_bucket{service,environment,le}`: bucket of a **classic histogram** for HTTP latency in seconds.
- `http_inflight_requests{service,environment,instance}`: gauge of in-flight requests per instance, if the system actually instruments this metric.

Metric/label names may differ in your system. The PromQL queries below describe the methodology, **not** Grafana default data.

### 4.1. Query A: Request Rate by Service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

The result is one **requests/second** value per service at the query evaluation timestamp. `rate` is computed on each counter series first, then `sum` aggregates across instances and dropped labels. This handles individual counter resets properly rather than summing raw counters before computing rate.

### 4.2. Query B: HTTP 5xx Ratio by Service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

The returned ratio has a form like `0.072`, corresponding to 7.2%, when data exists and the denominator is valid. Use Grafana unit **Percent (0.0–1.0)** to display it properly. Numerator and denominator share the same environment filter, rate window, and `service` label grouping.

If the denominator is 0, there are insufficient samples, or the metric is missing, the ratio may be empty, non-finite, or undefined. **Never automatically turn empty cells into 0%**: missing telemetry is different from genuinely having 0 error requests.

### 4.3. Query C: p95 from a Classic Histogram

With the classic histogram metric `http_request_duration_seconds_bucket` having label `le`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

The result is **p95 by service**, in **seconds**. This is an estimated quantile from histogram buckets, not the exact value of individual requests. If you want to display milliseconds, choose the appropriate unit in Grafana to adjust formatting, or multiply by `1000` in the query **and** set the unit to ms consistently.

Notes:

- This query is for a **classic histogram**. Native histograms have different syntax and aggregation; do not copy bucket formulas if the metric lacks `_bucket` and `le`.
- You must aggregate buckets with matching `le` boundaries per group; do not take the **average of per-pod p95s** to compute service-wide p95.
- A service emitting no buckets, having few samples, or lacking data can yield empty/hard-to-interpret results. The table should communicate those limits rather than coloring missing values green.

### 4.4. Query D: In-Flight Gauge by Service

```promql
sum by (service) (
  http_inflight_requests{
    environment="lab"
  }
)
```

This sums the **in-flight counts at the evaluation timestamp**. It is only appropriate if each instance gauge counts a disjoint set of requests, not if instances emit a shared global value. Do not mechanically apply `rate()` to a gauge.

### 4.5. Choose Instant to Build a "Current" Table

To get a table with **one row per service at the observation timestamp**, typically use an **Instant query** (in Prometheus data source query options, depending on the version UI). That way A/B/C/D each evaluate at a single timestamp, while `$__rate_interval` still defines the lookback window used for rate.

If you run A/B/C in **Range** mode, the result contains many points over time. Turning that into one table per service requires Reduce, selecting the last value, or another rule; this approach can produce discrepancies compared to Instant when end timestamps/steps differ.

**Last not null** can return a stale measurement even after new samples have stopped arriving. If the table is used for on-call operations, additionally verify **freshness** and source health. A stale value that looks valid can be more dangerous than a clear "No data" cell.

## 5. Building a Table Panel in Grafana Step by Step

Menu locations such as **Edit panel**, **Queries**, **Transformations**, **Field options**, **Cell options**, or **Data links** may vary by version/edition; the workflow below is based on general concepts.

### Step 1 — Define the Decision the Table Serves

Write a title specifying the entity, scope, and time window, for example: **Service health — lab, last 5m window** or **Checkout routes — current rates**. Avoid a generic title like `Metrics` because users will not know whether they are looking at gauges, rates, or cumulative totals.

Choose **grain = one service in one environment**. If the dashboard fixes `environment=lab`, a `service` key column may suffice. When spanning multiple environments, keep `environment` in both the key and the queries.

### Step 2 — Write Queries with Matching Grain and Time

Add A/B/C/D corresponding to `request_rate`, `error_rate`, `p95_latency`, `inflight`. Use the same Prometheus data source and environment conditions. Verify each query in Explore or the panel data view to confirm:

- A/B/C/D return metrics for the **same set of services** or any missing cases are known.
- Rate calculations use the same window, sufficient samples, and aligned timestamps.
- A/B/C/D all have the `service` label with equivalent semantics.
- Whether D actually exists in instrumentation; if not, omit the column instead of fabricating numbers.

### Step 3 — Select Table Visualization and Inspect Data Frames

Select **Table**. In **Inspect → Data** or the query results view (depending on version), confirm the input data has a `service` column/field and the corresponding numeric fields.

Do not start by changing colors and hiding columns. If the input data already has the wrong aggregation level, all subsequent display settings only make inaccuracies look prettier.

### Step 4 — Normalize and Join Data When Needed

Prometheus results may be presented by Grafana as series or table data frames depending on **Format** and **Instant/Range**. When needed, use:

- **Labels to fields** to turn `service` into a field/column easy to join.
- **Join by field** on `service` when frames share a key and each service has only one value at the compared timestamp/window.
- **Organize fields by name** to rename, select, and reorder columns once the desired structure is ready.
- **Filter fields by name** to drop columns readers do not need to see.
- **Convert field type** if values are returned as strings but need numeric comparison.

For multiple queries that each have a `Value` field, **clearly distinguish A/B/C/D results** before or after joining, depending on version support for aliases/transforms. If duplicate column names or incompatible `Time` fields appear after joining, inspect the intermediate frame and adjust rather than assuming Table joined them accurately.

**Note on join keys:** if data contains both `environment` and `service`, joining solely on `service` can mix lab with production. Safe approaches are keeping the dashboard fixed to one environment, building a normalized composite key matching the grain at the source, or using a verified join mechanism capable of representing the full key. Do not assume every **Join by field** variant supports composite keys identically.

### Step 5 — Set Clear Names and Units

| Display column name | Source | Suggested unit | Notes to explain |
| --- | --- | --- | --- |
| Service | Label `service` | Text | One row per service |
| Requests/s | Query A | requests/sec | Average rate over the rate window |
| 5xx (%) | Query B | Percent (0.0–1.0) | Error ratio, not errors/s |
| p95 latency | Query C | seconds or ms | Quantile from histogram, same window |
| In-flight | Query D | Count | Gauge at evaluation timestamp |

Grafana **field options** like Unit/Decimals/Display name handle presentation. They do not change the measurement formula. If a query returns `0.072`, set the % unit to 0.0–1.0 to display `7.2%`; using 0–100 will misrepresent the result.

### Step 6 — Color Purposefully and Enable Drilldown

Common Table capabilities include:

- **Thresholds and cell/text color** to highlight error rate or latency exceeding selected thresholds; color is a visual cue, not an automatic Grafana alert rule.
- **Cell display mode** such as colored text/background, gauge, or sparkline (capabilities vary by version and data) to spotlight key signals.
- **Sorting** by 5xx, p95, or traffic to prioritize which service to check first.
- **Data links** on the Service field or numeric columns to open a detail dashboard/Explore with the appropriate service, environment, and time range.
- **Column width and text wrapping** to prevent long service names from crowding out KPI columns.

When coloring error rate, use **thresholds aligned with the system's SLO targets or policy**, rather than declaring "above 5% is always red" for every service. With low traffic, coloring a 100% ratio red can help catch failing requests, provided request count is placed nearby so viewers see the impact scale.

## 6. Transformations: Order Changes Results

Transformations operate on **returned data frames**, not as a new query language inside Prometheus. They are useful for organizing a Table, but cannot fix wrong labels or complete a missing measurement.

```mermaid
flowchart TD
    A["A: request/s by service"] --> L["Convert labels to fields if needed"]
    B["B: 5xx rate by service"] --> L
    C["C: p95 latency by service"] --> L
    D["D: in-flight by service"] --> L
    L --> J["Join on service key matching grain"]
    J --> O["Organize fields / rename / select columns"]
    O --> F["Units, thresholds, sorting, data links"]
    F --> T["Table: one row per service"]
```

### Hypothetical Results Before and After Join

Query A:

| service | requests_per_sec |
| --- | ---: |
| checkout | 120 |
| catalog | 310 |

Query B:

| service | error_rate |
| --- | ---: |
| checkout | 0.072 |
| catalog | 0.001 |

After joining on the proper key and formatting:

| service | Requests/s | 5xx (%) |
| --- | ---: | ---: |
| checkout | 120 | 7.2% |
| catalog | 310 | 0.1% |

If one query returns **multiple rows with the same service**, a join can multiply rows or produce unintended results depending on join type. For instance, if Query A still has the `instance` label while Query B is aggregated by `service`, A might have three checkout rows while B has one. Before joining, **bring both to the exact same grain** using PromQL `sum by (service)` or the corresponding source-side method.

### Joining by Time vs. Joining by Service

Joining by `Time` makes sense when you want a table where each row is **one timestamp** with multiple numeric fields over time, such as traffic and CPU at the same evaluation point. Joining by `service` makes sense when you want **one row per service**. Do not choose a join key merely because it is the first field displayed.

If one source has timestamps every 15 seconds and another every 1 minute, an exact join on Time can drop many rows. In that case, establish an appropriate resampling/window step or query Instant to compare at a unified timestamp, rather than filling 0 for mismatched timestamps.

### Calculating Columns in a Table

If A is requests/s and B is error requests/s, a Table can create a new column via **Add field from calculation** with `B / A` after joining. For the result to be valid:

- A and B must share the same request definition, service/environment/route, and calculation window.
- Columns must be numeric, not text strings with `%` characters.
- Denominator must be positive; `0/0` must be represented according to policy, not treated as 0%.
- Rows must have stable keys and not be multiplied by joins.

For **critical SLIs**, a PromQL query computing the ratio at the source is generally easier to verify and reuse in alerting than a calculation living solely in a panel transformation. **Panel transformations do not automatically participate in Grafana-managed alert rule evaluation**.

## 7. Missing Data and Skew When Joining Multiple Attributes

Suppose a route detail table for checkout shows:

| Route | Requests/s | Errors/s | 5xx (%) | Latency p95 |
| --- | ---: | ---: | ---: | --- |
| `GET /items` | 100 | 0 | 0% | 150 ms |
| `POST /orders` | 40 | 3 | 7.5% | 1,500 ms |
| `POST /refunds` | 0 | 0 | — | — |
| `GET /health` | — | — | — | — |

The last two rows are **not the same**:

- **POST /refunds:** suppose there is evidence that request/error counts were recorded as 0 in the window. The ratio `0/0` is undefined and p95 lacks enough requests to compute; display "—" or **No data** intentionally.
- **GET /health:** no matching query result. The metric may not be instrumented, labels may be wrong, target may be missing, or the query excludes this route. Never replace everything with 0.

### Cases a Table Must Represent Honestly

| Data state | Example | How to handle |
| --- | --- | --- |
| Valid zero | Errors/s = 0 while traffic > 0 and data is sufficient | Display 0; can be treated as no errors recorded per measurement |
| Null value | Join has a service row but lacks p95 | Display blank/No data, investigate the missing source |
| Missing entire row | No series for an expected service | Verify expected service/target list, do not silently omit |
| NaN or Infinity | Division by 0, undefined calculation | Do not coerce to a healthy KPI value |
| Stale value | Using Last not null on a stopped time series | Add freshness and ingest status |
| Delayed data | Logs/traces arrive later than metrics | Note update timestamp; do not compare strictly unless aligned |

An **Inner join** can completely drop an entity missing one attribute, producing a table that looks complete while hiding the exact service with broken instrumentation. An **Outer join** preserves the row and shows empty cells, though you still need a reliable source of expected services to know which entities are missing from all queries.

For on-call operations tables, **missing data is itself a signal**. When possible, add a `data_freshness` or `scrape_status` column so responders can distinguish a healthy service from a monitoring system that has lost visibility.

## 8. Sorting and Color: Prioritization Tables Need Clear Rules

Tables are often used as **investigation priority queues**. However, a sort order is only meaningful if you know what is being optimized.

### Sorting by Errors, Latency, and Traffic

- **5xx (%) descending:** surfaces services with high failure ratios, but easily prioritizes a very low-traffic service if there is no scale column.
- **Errors/s descending:** closer to the volume of failing requests occurring; still requires understanding business severity.
- **p95 latency descending:** isolates slow services; inspect requests/s and histogram sample counts alongside it.
- **Requests/s descending:** finds high-load services; high traffic does not equate to an unhealthy service.

You can build a composite risk ranking column, but the formula must be transparent and validated—do not meaningfully add error % to milliseconds. When two metric groups have different thresholds and priorities, placing columns side by side and letting users sort directly is usually easier to explain.

### Choosing Non-Misleading Thresholds

If a service has a 99.9% success SLO over a defined window, error rate thresholds must tie to actual targets and calculations. An illustrative color policy:

| Color | Purpose | How to describe |
| --- | --- | --- |
| Neutral | No notable condition or not yet evaluated | "No alert from this rule" |
| Yellow | Reached review threshold | "Check traffic, duration, and trend" |
| Red | Exceeded confirmed operational threshold | "Prioritize drilldown, do not assume root cause" |

Do not color missing-data cells green. "0% errors" and "cannot compute error %" must be visually distinct. When a Table uses color thresholds, support color-vision accessibility with **text, numbers, and status labels**.

## 9. Table as a Drilldown Gateway to Metrics, Logs, and Traces

An effective comparison table does not stop at sorting numbers: on-call engineers can select a row to **drill down with context**.

```mermaid
flowchart LR
    T["Table: service health"] --> P["Service detail dashboard"]
    T --> M["Explore Prometheus: RPS / 5xx / p95"]
    P --> L["Explore Loki: logs by service/time"]
    L --> R["Tempo trace by trace_id if available"]
    R --> P
```

### Data Links from Service or Value Columns

A data link should preserve at minimum:

- **Service** of the selected row and **environment/region** of that row or dashboard.
- **Time range** used for comparison; when investigating a past incident, prefer absolute ranges when sharing.
- **Data source/target dashboard** appropriate for the environment and access permissions.
- **Route** or **instance** if the table grain is finer than service.

For example, clicking row `checkout` can open the "Checkout detail" dashboard with `service=checkout` and `environment=lab`, preserving From–To. If the viewer wants error logs, the next link to Loki might use `service_name="checkout"`. **Prometheus and Loki label names do not necessarily match**, so configure explicit mapping.

### Other Link Types

- **Runbook link:** points to approved, up-to-date incident handling documentation.
- **Logs link:** opens Explore Loki with the right selector and time range.
- **Trace link:** when a log row or trace row has `trace_id`, links to Tempo with the right UID/backend.
- **Dashboard link:** navigates to a service/route-specific page to inspect Time series and annotations.

Do not fabricate or synthesize a Trace ID in a Table if the source does not provide one. A **service-aggregated metric row** typically represents thousands of requests and has no single Trace ID attached to the whole row. Drilling down metrics → logs → specific trace requires selecting a request/log/exemplar with proper correlation.

### Permissions and Sensitive URLs

A Table only displays data that queries/transformations have fetched; **hiding columns** is not an access control mechanism. If production or tenant data needs restriction, enforce limits at the datasource/backend and with appropriate Grafana permissions.

Do not put tokens, cookies, personal data, or sensitive log content into data links. A URL can be recorded in browser history, proxy logs, or tickets; pass only permitted labels/identifiers.

## 10. Log Tables and Trace Lists: When Should You Use Them?

Tables are not just for metrics. However, you must distinguish comparing **multiple attributes of a record** from reading **an event stream over time**.

### 10.1. LogQL: List of Records with Multiple Fields

Suppose Loki has JSON logs for checkout containing `status`, `route`, `duration_ms`, and `trace_id`. Illustrative query:

```logql
{service_name="checkout", environment="lab"}
  | json
  | status >= 500
```

This query is meaningful only if logs are actually valid JSON and `status` is extracted as a comparable value. A **log stream query** returns log/event lines; if you need timestamps, full message text, log levels, and context, **Logs visualization in Explore** can fit better than forcing fields into a Table.

Table works well when comparing:

| Timestamp (UTC) | Route | Status | Duration | Trace ID |
| --- | --- | ---: | ---: | --- |
| 10:20:01 | POST /orders | 504 | 2,180 ms | (actual ID if present) |
| 10:20:04 | POST /orders | 502 | 1,650 ms | (actual ID if present) |

This is an **illustrative table**. Check how the plugin returns fields and converts log lines to columns depending on version/transformations; do not assume every LogQL query produces Table-ready columns out of the box.

**Important limitation:** Explore or the data source may apply a log line limit. A Table only contains the returned log lines, not all logs in the system. Do not use the displayed row count to state total errors without running an appropriate LogQL **metric query**.

Example counting error logs by service per 5-minute window:

```logql
sum by (service_name) (
  count_over_time(
    {environment="lab"} |= "timeout" [5m]
  )
)
```

This value is the **count of log lines matching `timeout`**, not automatically equal to failed HTTP requests. To build a table of total errors over the user's selected time range, consider an Instant query with `[$__range]` and verified filters.

### 10.2. Trace Lists with Tempo

A TraceQL query can find spans for a service:

```traceql
{ resource.service.name = "checkout" }
```

Depending on Tempo and Grafana versions, Explore returns a trace search result list that may include Trace ID, start time, duration, and related fields. The **waterfall Trace view** remains the place to read the sequence and duration of spans for a specific request.

A trace list Table is useful for comparing multiple **collected** requests, but it is not a complete service error rate metric because tracing involves sampling and retention. If a trace does not appear, it could be due to sampling, dropped ingest, wrong time range, or expired retention—not proof the request never happened.

## 11. Performance: Many Columns Does Not Mean Lots of Raw Data

A 10-column Table for 30 services can be very useful; a Table pulling all samples, pods, routes, and log lines across multiple days can become unreadable and resource-intensive.

### Four Strategies to Keep Tables Lean

1. **Aggregate to the target grain at the source.** Use `sum by (service)` or equivalent before sending data to Grafana. Avoid pulling thousands of instances into a Table just to display 20 services.
2. **Filter early.** Use query selectors for `environment`, `service`, `cluster`, or target groups. A transformation hiding rows **after the query** does not reduce backend execution cost.
3. **Choose Instant or range appropriate to the goal.** A "current" table does not need every point across 24 hours; a historical table may need time series/different aggregation.
4. **Limit columns/entities to what drives decisions.** Focus on actionable attributes; add links to detail dashboards for the rest.

### Cardinality and Joins

If query A returns 20 series per `service` because `instance` was not dropped, and query B returns one series per service, joining in Grafana can multiply results or consume excessive resources. Fix it at the source so both share the same grain, **not merely by hiding the instance column in the UI**.

A Table joining multiple data sources can face differences in ingest latency, retention, permissions, and timestamps. Join only when there are **compatible keys**, time alignment, and a clear operational reason; otherwise, separate panels with data links are better.

### Sorting and Row Limits

UI sorting may only sort **the rows already returned**. If a backend query applied a limit/top-k, viewers cannot see excluded entities regardless of how they re-sort. Explicitly label "Top N by 5xx rate" or "All services in lab" to match the query.

Do not sort solely by absolute counts when evaluating rates; likewise, do not sort solely by rates while ignoring traffic. For low-volume services, show numerator, denominator, or sample count to aid analysis.

## 12. Investigation Scenario: Using a Table to Pick Which Service to Dig Into

**Hypothetical context:** After a deployment, the team receives reports that "users are seeing timeouts when placing orders." Overview dashboards show p95 rising, but it is unclear which service to inspect first.

### Step 1 — Set Scope and Question

Set an absolute time range covering the deployment and anomaly period. Select the right environment/cluster. First question: **Which service simultaneously shows high errors, elevated latency, and significant traffic?**

### Step 2 — Build the Health Table

One row per service, showing request/s, 5xx (%), p95 latency, in-flight, and a data freshness indicator if available. Underlying queries use the same time range and filters, calculated on counters/histograms/gauges according to data type.

### Step 3 — Sort with Explanation

Sort descending by error rate while inspecting request/s. If payment has 50% errors on 2 requests and checkout has 7% errors on 120 req/s, do not automatically conclude which matters more without checking user impact and business criticality. This column helps **prioritize verification**, not determine root cause.

### Step 4 — Drilldown

Select checkout, open Time series for error rate and p95 by route. From the error spike timestamp, open Loki logs by service/time, then inspect a specific request's trace in Tempo if a Trace ID is present. Preserve region/environment and time range while navigating.

### Step 5 — Separate Evidence from Hypotheses

| Observation | Well-founded finding | What cannot yet be concluded |
| --- | --- | --- |
| Checkout p95 and 5xx increased | Checkout has a measurable anomaly | Inventory is the root cause |
| Inventory latency also increased | Need to check dependency and chronological order | Every checkout request is affected by inventory |
| "inventory timeout" log appeared | Matching timeout log exists | All failing requests produce this log |
| Checkout trace has slow inventory span | That specific request slowed down at this span | System-wide error rate from traces alone |

The table provides a **reasonable investigation target**. Time series, logs, and traces are what verify progression, scope, and hypotheses.

## 13. Hands-on Lab: Drilldown-Capable Service Health Table

### Preparation

Use Grafana and a lab Prometheus with request metrics, latency histograms, and gauges if instrumented. If suitable data is unavailable, describe expected results with an example table; explicitly note what could not be run rather than fabricating evidence. Do not perform disruptive actions in production.

### Part A — Design Grain and Columns

1. Choose **one row per service in lab**. Document actual key labels and why staging/production must not be mixed.
2. Design columns including at minimum: service, requests/s, 5xx (%), and p95 latency; add in-flight if the metric exists.
3. For each column, record data type, unit, source, calculation window, and how missing data is represented.

### Part B — Build Queries

4. In Explore, verify actual metrics/labels; run Query A for request rate, B for error ratio, and C for p95 from a compatible histogram.
5. Use **Instant query** so the table reflects a consistent timestamp/window; record the evaluation timestamp and interpolated `$__rate_interval`.
6. Verify each query returns only one value per service. If multiple instances/routes remain, fix aggregation at the source.

### Part C — Create the Table

7. Create a Table panel and inspect raw data frames before transforming.
8. If needed, apply Labels to fields and Join by field on the right key; rename and order columns with Organize fields.
9. Configure appropriate units, sensible decimal precision, and explained thresholds.
10. Sort the table by 5xx (%) or p95, cross-referencing Requests/s to avoid misinterpreting low-traffic services.

### Part D — Test Edge Cases

11. Test a service lacking p95 due to a missing histogram. Observe null/No data and explain why filling 0 ms is wrong.
12. Test a service with 0 total requests in the window: the `0/0` ratio is undefined; describe how the table distinguishes no traffic from no ingest.
13. If queries A and B have mismatched keys, observe the join output and fix it so rows are neither dropped nor multiplied.
14. Vary the time range or panel width; record how `$__rate_interval` affects numbers in the table.

### Part E — From Table to Investigation

15. Add a data link from the Service column to a detail dashboard or Explore with the same environment/time range.
16. If Loki is available, open logs for a selected service; if Tempo and a valid trace ID exist, open the corresponding trace waterfall.
17. Write a short report for one notable row: "at what time, which metrics deviated, what traffic level, what logs/traces evidence, and what remains unverified?"

### Evaluation Rubric

| Criterion | What must be demonstrated |
| --- | --- |
| Grain and key | Each service appears as exactly one row within the selected scope |
| Metric definitions | RPS, 5xx %, p95 have clear sources, units, and windows |
| Data joining | No dropped or multiplied rows from wrong keys or mismatched timestamps |
| Missing data | Null, NaN, and 0/0 are not turned into healthy states |
| Readability | Meaningful sorting, column names, units, and thresholds |
| Drilldown | Links preserve service/environment and time range, opening the right source |
| Performance | Not loading thousands of samples just to display a small table |

**Completion criterion:** A teammate can look at the Table to pick the right service to inspect deeper, understand how each column is computed, not confuse missing data with 0, and pivot to metrics, logs, and traces without losing context.

## 14. Self-Check Questions

**1. You have three separate charts for traffic, errors, and p95. When is Table more useful?**  
When you need to compare **all three attributes simultaneously across many services** and choose which service to investigate. Time series is still needed to inspect timing, progression, and temporal correlation.

**2. Why must you define grain before Join by field?**  
Because if query A has multiple rows per service while query B has one row, joining can multiply or drop data. Queries must align on keys and aggregation level.

**3. Should an empty p95 cell display 0 ms to make the table look tidy?**  
No. It may indicate a missing histogram, few samples, a wrong selector, or lost telemetry. 0 ms makes a completely different measurement claim.

**4. Can a 10% error rate on a service with 2 requests be compared directly to 5% on a service with 100,000 requests?**  
You must inspect counts, traffic, window, and business impact. Percentages compare relative rates, not incident scale or statistical certainty alone.

**5. Why shouldn't you compute service-wide p95 by averaging per-pod p95s?**  
Quantiles do not add or average directly like counts. With classic histograms, aggregate the buckets properly first, then compute the quantile per group.

**6. If a Table shows 500 log lines, can you state the system had exactly 500 error logs in that period?**  
No. Query/Explore may apply line limits and other filters. You need a LogQL metric query and an appropriate measurement scope to count all matching records.

**7. Does hiding a tenant column via transformation guarantee viewers cannot access other tenants?**  
No. Hiding columns is purely visual; permissions and data isolation must be enforced at the data source/backend and via Grafana policies.

**8. Does a Table turning red when 5xx is high automatically create an operational alert?**  
No. Panel thresholds are visual presentation. Alert rules require queries/expressions evaluated by a supported alerting mechanism.

## Key Takeaways

**Use Table when you must compare multiple attributes of the same set of entities and decide which entity to investigate next.** Define **what one row represents**, align keys and calculation windows, pull properly typed data from Prometheus/Loki/Tempo, and then use transformations to organize columns. Configure names, units, colors, and sorting purposefully; honestly represent missing cells, undefined ratios, and data freshness. A good Table is an **investigation priority map**—users can pick a row and move to Time series, Explore logs, and related traces without losing incident context.
