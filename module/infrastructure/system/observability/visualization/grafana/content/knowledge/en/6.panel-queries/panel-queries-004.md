# Choosing Table or Time Series Output

## 1. Objective: picking data shape for the question the panel must answer

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, and cross-signal links to investigate incidents. Within the **Panel Queries** chapter, choosing **Table** vs. **Time series** output determines whether viewers get a *comparative list of figures* or *how a metric evolves over time*.

Let us start with two different questions about a payment service:

- **"Over the last hour, which route had the most 5xx errors?"** → A **summary table** by route, with columns for errors, total requests, and error rate sorted descending, is usually the right answer.
- **"When did the payment error rate start rising, and did it rise alongside traffic?"** → A **time series** of error counts, error rate, and traffic preserving timestamps over time is a better fit.

Both can use the same underlying data source. Output selection must follow the **analytical goal**, not a habit of picking flashy charts. After this lesson, learners can:

1. Distinguish **query result format**, **instant/range query mode**, **Grafana data frame**, and **visualization**.
2. Choose Table or Time series for ranking, current state, trend, incident, and sparse-data questions.
3. Write SQL examples in **Format: Table/Time series**, understand Prometheus **Instant/Range** output, and LogQL **logs/metric queries**.
4. Use **Explore** and **Inspect** to verify fields, timestamps, labels, units, and transformation effects.
5. Spot errors that make tables or graphs look plausible while misrepresenting reality: missing time axes, broken series grouping, missing samples, or confusing count with rate.

> Button names and settings groups vary across Grafana versions and data source plugins. Examples in this lesson illustrate common mechanics; reuse queries verbatim only when metrics, schemas, labels, permissions, and time ranges in your environment genuinely match.

## 2. Four easily confused layers: source data, query, data frame, and visualization

A panel renders output from multiple processing layers. They are related, not interchangeable:

| Layer | Role | Example |
|---|---|---|
| **Source data** | Stores metrics, events, logs, or traces per the backend's model | Counter `http_requests_total` in Prometheus; SQL table `http_request_events` |
| **Query and result mode** | Selects data, scope, calculations; some data sources offer Format/Query type options | SQL `Format: Table` or `Time series`; Prometheus `Instant` or `Range` |
| **Grafana data frame** | Defines typed fields (time, number, string), labels, and metadata for Grafana to process | Frame with `time`, `service`, `error_pct` or two numeric series by labels |
| **Panel visualization** | Selects how users view the returned data | **Table**, **Time series**, **Stat**, **Bar chart**, **Logs**, **Trace view**... |

```mermaid
flowchart LR
    S["Datasource: SQL / Prometheus / Loki / Tempo"] --> Q["Query + format/query type"]
    Q --> D["Grafana data frames"]
    D --> X["Transformations (if needed)"]
    X --> V["Table / Time series / Stat / Logs ..."]
    V --> O["Operator reads and acts"]
```

**Key takeaway:** picking the **Table** visualization does not automatically turn a metric into a "table aggregated by route". Likewise, picking **Time series** cannot draw a trend if the query returns a single hourly total **without a time axis**. Configure the query and output data properly before adjusting display styles.

Nor should you confuse a *database SQL table* with *Grafana's Table format*: an event-level database table can be queried into a time series; a Prometheus metric can populate a ranking table after using an instant query and processing labels.

## 3. When to prefer Table and when to prefer Time series

| Operational question | Starting choice | Why |
|---|---|---|
| "Top 10 routes with the most errors in 1 hour?" | **Table** | Needs to compare and rank routes by aggregated counts |
| "Which minute did error rate start climbing?" | **Time series** | Needs onset time, duration, and fluctuation pattern |
| "How many healthy targets does each service currently have?" | **Table** or **Stat** | Needs a per-service snapshot; can compare labels and states |
| "Did p95 spike after deploy and come back down?" | **Time series** | Needs trend and deploy markers on a shared time axis |
| "10 slowest traces found in the investigation window?" | **Table/list** or trace search UI | Needs a list of trace ID, duration, service for drill-down |
| "Which logs contain timeout errors at 14:10?" | **Logs** or **Table** | Needs individual event records and exact messages |
| "How are error log lines per second changing?" | **Time series** via LogQL metric query | Needs log events aggregated into a numeric series over time |
| "What is the current pool utilization?" | **Stat/Gauge**; Table if multiple pools | Needs a selected single number or multi-row labeled view |

A practical dashboard often **places Table beside Time series**: the error (%) curve narrows down the anomalous window; the route table for that selected range identifies the hardest-hit group. Both panels must agree on **error definition, filters, window, and units**.

## 4. Table output: what does a row mean?

Table output works well when each row represents **an entity, group, or event** and columns clarify comparison.

Example summary table from HTTP events over one hour:

| route | requests | errors_5xx | error_pct |
|---|---:|---:|---:|
| /checkout | 4,000 | 160 | 4.0 |
| /cart | 8,000 | 40 | 0.5 |
| /catalog | 12,000 | 12 | 0.1 |

Here, **each row is one route over the selected time window**; `requests` is total call count, `errors_5xx` is the count of requests meeting the error condition, and `error_pct` is the ratio. The table **does not tell you** which minute errors spiked. Do not plot these three rows onto a time axis: the `route` column is a dimension, not a timestamp.

To make a table actionable, design:

- **Row key:** service, normalized route, region, or pod. If mistakes in grouping emit multiple rows for the same key, the table becomes misleading.
- **Units:** counts are totals; `error_pct` is percent; durations are ms/s. Never label every column "value".
- **Sorting:** e.g., `ORDER BY errors_5xx DESC` when asking about **impacting error volume**, whereas when ranking by error rate you must also weigh sample size.
- **Limits/sample sufficiency:** a top-N table must clarify what it sorts by and whether low-sample groups are filtered. A route with 1 error out of 1 request has a 100% rate, which is not equivalent to 5,000 errors out of 10,000 requests.
- **Investigation links:** route or service cells can open detail dashboards, Loki logs, or Tempo traces if data links are configured.

### 4.1. A Table can also include timestamps

A Table is not required to lack a `time` column. A raw events table may contain `time`, `status`, `message`, `trace_id` to inspect individual requests/logs. The difference is **each row here is an event**, not an aggregated trend point. Seeing a timestamp column does not automatically mean Time series is appropriate: you need a **meaningful numeric field over time** and an appropriate time axis.

## 5. Time series output: preserving trajectory

Time series requires numeric values bound to **measurement timestamps**. Example average latency of two services per minute:

| time | service | avg_duration_ms |
|---|---|---:|
| 14:00 | checkout | 180 |
| 14:00 | catalog | 80 |
| 14:01 | checkout | 230 |
| 14:01 | catalog | 82 |
| 14:02 | checkout | 620 |
| 14:02 | catalog | 85 |

Each `(time, service)` pair forms a point on a series. From those points Grafana can draw **two lines** once the data source or transformations normalize data into time series. Distinguish:

- **X-axis:** real timestamps and timezone; unlike row ordinal `1, 2, 3`.
- **Y-axis:** a metric with a clear unit such as `ms`, `req/s`, or `%`.
- **Series key:** labels `service`, `route`, `region`... decide how many lines are drawn.
- **Resolution/window:** "per minute", "5-minute rate", or interval comes from the query, not line-smoothing style.
- **Missing data:** having no sample at 14:01 does not mean the value was 0; line-connection settings in the visualization can mask gaps.

Time series can enter Grafana as a **wide frame** (`time` and multiple numeric columns), a **long frame** (`time`, dimension, and value), or **multiple independent frames/series**, depending on data source and version. Inspect output metadata if a series fails to appear; never tweak visualization settings alone to "fix" broken labels or timestamps.

## 6. SQL: choosing Format = Table for summary reports

Consider an **illustrative** PostgreSQL table `http_request_events`:

| Column | Suggested type | Meaning |
|---|---|---|
| `event_time` | `timestamptz` | Request completion timestamp |
| `service` | `text` | Handling service |
| `route` | `text` | Normalized route pattern such as `/orders/{id}` |
| `status_code` | `integer` | Resulting HTTP code |
| `duration_ms` | `double precision` | Request duration in ms |

To ask "which route had the most 5xx errors in the selected time range?", configure the SQL data source in the panel and select **Format: Table** if provided by the editor. Use the PostgreSQL query:

```sql
SELECT
  route,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS error_pct
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
GROUP BY route
ORDER BY errors_5xx DESC
LIMIT 10;
```

**Result meaning:** one row per route in the selected time span; `requests` and `errors_5xx` are total counts, `error_pct` is a percentage. The `$__timeFilter(event_time)` macro lets Grafana inject conditions from the time picker; macro details vary by SQL data source. `NULLIF` prevents division by zero if total is 0, even though grouped rows have positive `COUNT(*)`.

**On the Table panel**, configure columns, unit `%` for `error_pct` (already on a **0–100** scale), clarify units if adding duration columns, and enable sorting. This is an **exercise pattern**, not SQL directly applicable to Prometheus/Loki.

A common mistake is fetching all raw events and applying a **Reduce** transformation to get final numbers: Reduce does not infer `GROUP BY route` and your intended error-rate denominator. Aggregate directly in SQL when the goal is a summary table.

## 7. SQL: choosing Format = Time series to track error fluctuations

If the question shifts to "how did checkout's 5xx rate change every 5 minutes?", the query must **return timestamps**:

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  route,
  COUNT(*)::double precision AS requests_in_bucket,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  )::double precision AS errors_in_bucket
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
  AND route IN ('/checkout', '/cart')
GROUP BY 1, 2
ORDER BY 1 ASC, 2 ASC;
```

This is a PostgreSQL example using Grafana's SQL time-group macro. In the editor, select **Format: Time series**. Output has **each 5-minute timestamp × route**, with two numeric fields: `requests_in_bucket` and `errors_in_bucket`. **These values are counts per 5-minute bucket, not requests/second**; to express rate per second, you can divide counts by 300 when buckets are complete and uniform, while handling boundary/missing buckets explicitly.

If the panel only needs error rate (%) by route, a simpler query avoids mixing two units:

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  route,
  100.0 * COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) / NULLIF(COUNT(*), 0) AS error_pct
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
  AND route IN ('/checkout', '/cart')
GROUP BY 1, 2
ORDER BY 1 ASC, 2 ASC;
```

The panel unit is **percent (0–100)**. If a route receives no requests in a bucket, the query may **return no row** for that bucket; do not silently fill `0%` errors and conclude the service is healthy. Resolution and any gap-filling must be chosen deliberately.

In SQL data sources, time series generally require **at least one properly typed time column and one numeric field**, ordered ascending by time. Not every SQL plugin shares PostgreSQL's macros or options; check your data source syntax and inspect **Query Inspector**.

### 7.1. Why not use `SELECT route, COUNT(*) ...` and pick Time series?

The result lacks a time column, so it has no temporal points to plot a trend. Grafana may fail to form a valid Time series, or the visualization may display only a reduced summary number. You cannot deduce **when errors started** from an hourly total.

### 7.2. Can a time-series query be shown in a Table?

Yes. For instance, to inspect exact per-bucket figures, select the **Table visualization** or use **Inspect → Data** to read `time, route, error_pct`. The query still has a time axis; visualization merely changes presentation. Depending on frame structure, you might use a transformation to make each route a separate field or turn labels into columns.

## 8. Prometheus: how do Instant and Range differ from Table/Time series?

For Prometheus, Grafana's editor typically offers **Query type: Range, Instant, or Both** (depending on version). This selects the **PromQL evaluation mode**, distinct from SQL's Format Table/Time series.

| Query type | What does the backend return? | When to use |
|---|---|---|
| **Range** | Values at multiple evaluation timestamps across the selected span | Observing trends in Time series, comparing before/after incident behavior |
| **Instant** | Expression result at **a single evaluation timestamp** (usually end of range) | Snapshot by service/route for Stat, Gauge, or ranking tables |
| **Both** (when available) | Can produce both result shapes for display purposes | Use only when you clearly understand how the panel consumes and renders frames |

Example **Range** for request rate by service, assuming counter `http_requests_total` and labels `environment`, `service`:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Set query type to **Range**, choose **Time series** visualization, unit `req/s`. `$__rate_interval` is a Grafana variable that selects a `rate()` window suited to data source info and query resolution. **Do not** take raw counter `http_requests_total` and label it throughput.

For a table of "top 5 services currently having the highest request rate", try **Instant** with a fixed rate window:

```promql
topk(
  5,
  sum by (service) (
    rate(http_requests_total{environment="prod"}[5m])
  )
)
```

In a Table panel, results can appear as series/rows with labels and a value; depending on Grafana version and frame shape, use **Labels to fields** or **Organize fields** so the `service` column is readable. This query is a **snapshot of rate over the 5 minutes near evaluation time**, not "top 5 services by total requests over the whole hour".

**Pitfall:** running `topk(5, ...)` as **Range** applies top 5 at *each time step*, so top members can change from point to point; the output is not guaranteed to remain five fixed lines. For a full-hour summary table, redefine the aggregation and measurement window at the backend.

### 8.1. "One current point" does not mean the metric ignores time

An Instant query still has an evaluation timestamp, and `rate(...[5m])` still consumes **5 minutes of historical samples** to compute one value. "Instant" means **one output timestamp**, not necessarily an instantaneous measurement or sample-less snapshot.

## 9. Loki: log entries are lists, log metrics are time series

Loki can return **specific log lines** or **numeric series aggregated from logs**, depending on LogQL.

To view checkout error records in the selected range:

```logql
{service_name="checkout"} |= "timeout"
```

This is a **log query** returning log streams with timestamps and message text. Normally view it in **Logs visualization**, Explore, or a Table with time, label, and message columns. Forcing each log line into a numeric point on a Time series misuses the data type; not every line carries a meaningful number.

To see **how often timeout logs appear over time**, use a LogQL **metric query**:

```logql
sum by (service_name) (
  rate({service_name="checkout"} |= "timeout" [5m])
)
```

The expression returns **average log lines containing "timeout" per second over a 5-minute window**, suitable for Time series. It **does not equal failed requests/second**: one request can emit multiple logs, retries produce multiple lines, or errors can occur without logging. For a table of "timeout logs over one hour", use a range count covering the window or instant mode with an appropriate window, checking semantics and query cost rather than merely swapping visualizations.

Labels like `service_name` are illustrative. Production systems may use `service`, `app`, or `namespace`; pick labels actually indexed by Loki within your query permissions.

## 10. Tempo: trace results are not time series by default

Tempo stores **traces/spans**, answering questions such as "which trace was slow?", "which step took longest?", and "which dependency errored?". A TraceQL search query, when backend search is supported, returns a **list of traces** with trace ID, time, duration, and attributes; suitable output is a search/table list or trace viewer showing the span tree.

Illustrative TraceQL query:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

You cannot simply pick **Time series** and expect a trace to become a meaningful aggregated latency line. To plot latency trends or request counts from traces, you need **span-derived metrics** or **TraceQL metrics** capabilities where Tempo and your deployment version support them. Returning trace records does not automatically generate histograms or request rates.

An effective incident layout is: **Time series** from Prometheus to spot when p95 rose; **Table/Logs** to see error clusters or specific logs; **trace detail** from Tempo to isolate slow spans. Data links must carry matching time ranges, trace IDs, or labels when configured.

## 11. Transformations: reshaping post-query, not fixing semantics

Grafana transformations help adapt data to a visualization, especially when one query returns multiple frames or labels need to become columns. However, transformations run **after the query**; they cannot repair a wrong denominator or broken backend aggregation.

| Transformation or feature | When to use | Risk if misused |
|---|---|---|
| **Labels to fields** | Turn series labels into columns or organize a readable table | Join/merge can introduce extra rows and `null` cells if series are misaligned |
| **Prepare time series** (if available) | Convert between wide, long, and multi-frame shapes for output | Does not resolve duplicate timestamps/series with semantic conflicts |
| **Reduce** | Take last, min, max, mean of a series for a snapshot/Stat/Table | Loses trend context; `last` does not mean whole-range total |
| **Organize fields** | Rename, hide, reorder columns or fields | Does not alter underlying measurement values, real units, or query logic |
| **Join by field** | Merge results by key, typically time or ID | Can multiply rows, drop samples, or produce nulls if keys mismatch |
| **Sort by** | Order rows in a table | Does not perform semantically accurate backend top-N selection |
| **Filter data by values / Filter fields** | Restrict display when results are large | Can hide data while operators assume full aggregation occurred |

When computing **error rate**, divide numerator and denominator accurately in SQL/PromQL over the same scope; when computing **cluster-wide p95**, compute from histograms or proper distribution data rather than averaging per-instance p95s. Only then apply transformations for presentation.

**How to verify:** in the panel editor, compare data **before and after** transformations via Preview/Inspect or temporarily disabling transformations. If a table suddenly multiplies rows or Time series sprouts hundreds of lines, check join keys and labels.

## 12. Time range, buckets, units, and no data

### 12.1. Same source does not imply same statistical window

Suppose the dashboard is set to **Last 1 hour**:

- A SQL `COUNT(*)` Table with `$__timeFilter(event_time)` can return **total errors in one hour**.
- A SQL Time series grouped by `5m` can return **errors per 5-minute bucket**, so values do not share the same time unit as a 1-hour total.
- Prometheus **Instant** with `rate(...[5m])` returns the **average rate over the 5 minutes near evaluation time**, even though the time picker says Last 1 hour.
- Prometheus **Range** with `rate(...[$__rate_interval])` creates multiple step values; observed spans may also differ if a panel time override is set.

Document this in the **panel title, description, and unit**. Never compare a Stat reading "2,000 errors in 1 hour" directly with a peak of "30 errors/second" without understanding windows and measurements.

### 12.2. Per-bucket counts are not rates

If a 5-minute bucket has 300 requests, the average is **1 request/second inside that bucket**, assuming the bucket actually spans 300 seconds and consistent recording. Assigning unit `req/s` to the raw count 300 without dividing inflates displayed throughput by 300x.

### 12.3. Missing points are not zero

**`0` is a measurement; `null`/No data is a missing result.** SQL `GROUP BY time bucket` queries commonly omit rows for buckets with zero events; Prometheus may lack series when targets vanish or scrapes fail. If connecting lines across gaps or applying fill-zero, know that this is an interpolation/fill rule, not a new observation. A snapshot table showing a single 0 can also mask a **zero denominator** in error rates; place traffic alongside error rate.

### 12.4. Timestamps and timezones

SQL time-series queries need a properly typed time column, usually **sorted ascending**. Check storage timezone, SQL session timezone, macros, and time picker. If epoch timestamps are in seconds vs. milliseconds and the plugin misreads the unit, data can render on completely wrong dates. Query Inspector and Table view are where you verify actual time fields before tweaking graph axes.

## 13. Practice: same incident, two complementary outputs

Suppose the SRE team spots high checkout error rates at 14:20. The goal is to build a practice dashboard with two panels, then use Explore to verify them.

### Step 1. Define the question for each panel

**Panel A — "Checkout 5xx rate by route (%)"**: Time series, one line per route, showing error rate per 5-minute bucket. **Panel B — "Top routes by 5xx errors (selected range)"**: Table listing routes and total errors across the time picker span. Add shared `service`/`environment` variables only when both queries actually use them.

### Step 2. Verify queries in Explore

Select a SQL data source containing `http_request_events` or adapt examples to your real schema. Use the time-series query from Section 7 for Panel A and the summary query from Section 6 for Panel B. Check fields:

| Check | Panel A: Time series | Panel B: Table |
|---|---|---|
| Time field | Present, time buckets | Optional; totals over whole range |
| Series/row key | `route` identifies series | `route` identifies rows |
| Numeric fields | `error_pct` per bucket | `requests`, `errors_5xx`, `error_pct` over range |
| Unit | % (0–100) | count, count, % (0–100) |
| Behavior with zero traffic | May omit buckets/series | No route row if zero requests |
| Reading meaning | "**When** did errors spike?" | "Which route had the **most errors**?" |

If no SQL data source is available, build the Prometheus equivalent: Range `sum by (service) (rate(...))` in Time series and Instant `topk(5, ...)` in Table. Remember to rename the panels to **request rate**, since that is not the SQL 5xx ratio example.

### Step 3. Pick visualizations and check data

In the panel editor, pick **Time series** for A and **Table** for B. Read previews across a short and then a longer time range. If a Table-mode SQL query produces no time field, do not switch visualization to Time series expecting it to invent buckets.

### Step 4. Try deep-dive investigation

In Time series, highlight the window containing the error peak. Open Explore with the corresponding query to inspect timestamps and labels. From an affected route in the Table, open Loki logs or Tempo traces via **data links** if configured in your environment; preserve the matching time range and filters. The table selects *what* to investigate, while Time series selects *when* to investigate.

### Step 5. Verify and save

Use **Inspect → Data/Query** (tab names vary by version) to check the actual sent query, time field, labels, sample counts, values, and error notices. After applying edits in the panel editor, **Save dashboard** if permitted and verify reopening the panel preserves everything. If the dashboard is provisioned from code, follow your managed source-update workflow or use a practice copy.

**Takeaway to explain:** both panels can display checkout data while giving **two different answers**. Panel A is not meant to rank total hourly errors, and Panel B cannot pinpoint when errors began.

## 14. Common mistakes when choosing output format

| Symptom | Possible cause | Fix |
|---|---|---|
| Selected Time series but no lines appear | Query returns only group list and totals, missing valid time/numeric fields | Add time grouping and order by time in the query |
| Table shows many rows per service when one was wanted | Used Range query or time buckets instead of snapshot/aggregation | Use Instant or aggregate by service over the desired span |
| Requests/s graph looks abnormally high | Counted per bucket but assigned unit `req/s` | Convert count to rate properly or label unit "requests/5m" |
| Top 5 table and Time series show different services | `topk` evaluated per timestamp or two queries use different windows | Align ranking definition and scope; clarify evaluation timestamps |
| Table shows `error_pct=100` on a route with 1 request | Small sample makes ratio unstable | Add total requests column and minimum-sample thresholds |
| Time series plots zero lines during missing data | Fill missing with zero or gap connection | Inspect raw query/Inspect; preserve no-data where appropriate |
| Logs table shows many lines while "errors/s" chart is low | One log does not equal one failed request, different windows | Label clearly as log lines/s and cross-check real metrics |
| `service` label missing as a Table column | Field labels sit in metadata rather than SQL columns | Inspect DataFrame and use an appropriate transformation |
| Extra rows or nulls appear after transformation | Join on misaligned timestamps/keys or duplicate keys | Inspect data before join, choose proper keys and alignment |
| Panel errors regardless of Table/Time series switch | DNS, authentication, data source/API, or query syntax failure | Use Explore, Query Inspector, and check data source—not just visualization |

## 15. Decision checklist and self-check questions

Before finishing a panel, check:

- [ ] Can I clearly state the panel's **question**: ranking, state, event list, or trajectory over time?
- [ ] Does the query return the right **unit of work, groups, denominator, time range, and aggregation**?
- [ ] If Time series, does output contain a **time field**, numeric values, proper labels, and reasonable resolution?
- [ ] If Table, does each row cleanly represent an **entity or event**, with clear column names, units, and sort order?
- [ ] Did I distinguish **SQL Format Table/Time series**, **Prometheus Instant/Range**, and **panel visualization**?
- [ ] Do transformations avoid dropping samples, mis-joining labels, or converting missing data into zero?
- [ ] Did I inspect real data in **Explore/Inspect**, rather than trusting chart colors/lines alone?
- [ ] Does the panel provide an investigation path to logs/traces or detail dashboards where needed, with tested links?

**Self-check exercise:** You have Prometheus with `http_requests_total{service,route,status}` and Loki with logs for the same service. Design a **Table** for the routes with highest error impact *over 30 minutes* and a **Time series** of 5xx error rate to detect when the incident began. Describe each panel's query or aggregation, unit, and filters; state how to inspect a very low-traffic route. Then explain why a log query returning text lines cannot directly substitute for a time-series metric of failed requests, and what data in Tempo helps locate the slow dependency.

**Key takeaway:** **Table** best answers "*who/what, how many, what rank, what status?*"; **Time series** best answers "*when, rising or falling how, lasting how long?*". Good decisions start with the **query and data semantics**, while visualization and transformations make that answer easy to read.
