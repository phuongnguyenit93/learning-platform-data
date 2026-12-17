# Reducing Points, Rows, and Response Size

## 1. Goal: Fast Dashboards Without Losing Signals

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents. Within the **Dashboard Performance** chapter, this lesson focuses on **reducing data points, result rows, and response size** while preserving sufficient evidence for on-call engineers to make accurate decisions.

For example: a production dashboard has 30 panels, each querying several hundred series over 24 hours with several thousand points per series. A Table panel returns tens of thousands of request/log rows, while viewers only want top errors or a single page of results. Multiple problems can occur simultaneously:
- Prometheus/Loki/SQL/Tempo takes long to execute queries.
- Grafana backend must transfer large results to the browser.
- The browser spends memory building data frames, running transformations, and rendering.
- Legends, tooltips, or tables become hard to read.
- Continuous auto-refresh creates extra load even when no new data exists.

The optimization goal is **not simply forcing every panel to return the fewest bytes possible**. Blurring a 30-second spike, omitting a rare incident from Top N, or applying `LIMIT` in the wrong order can make a dashboard faster while misleading viewers.

After this lesson, you can:
1. Distinguish **series**, **point/sample**, **row**, **field/column**, **response bytes**, **query cost**, and **render cost**.
2. Set point/row/response-size budgets matched to each panel's purpose.
3. Use Grafana **Max data points, Min interval, step, `$__interval`, and `$__rate_interval`** according to their true behavior.
4. Apply aggregation, downsampling/rollups, recording rules, and datasource-level scope filtering.
5. Write SQL with semantically accurate `WHERE`, time grouping, `ORDER BY`, and `LIMIT`.
6. Reduce Loki log lines and bound Tempo trace queries without misinterpreting sampled data.
7. Separate reducing result size from reducing backend scan volume.
8. Measure before/after using Grafana Inspect, Query Inspector, stats, and incident checks.
9. Design lightweight overview dashboards with drilldown paths to raw data when needed.

> **Note on versions and datasources:** Option names in Grafana can change; SQL macros depend on plugin/dialect. Metric names and labels below are examples. Inspect actual queries in **Explore** and **Inspect / Query Inspector** on your running Grafana instance rather than copying schema assumptions.

## 2. Distinguish the Three Quantities to Reduce

A query can be “large” in several distinct ways:

| Quantity | What Does It Measure? | Example | Why Care? |
| --- | --- | --- | --- |
| **Series count** | Number of distinct time series/categories | 120 services | Too many series clutter charts and increase processing |
| **Points per series** | Number of timestamps with values | 2,880 points/series | Line drawing consumes CPU/memory; payloads grow |
| **Total points** | Total samples in result | 120 × 2,880 = 345,600 | Affects transfer/parse/render |
| **Row count** | Number of table rows or log results | 20,000 log entries | Large tables are hard to read and inflate response bytes |
| **Field/column count** | Schema width of the result | 45 columns | Every row carries redundant data |
| **Response size** | Serialized payload size returned | MB of JSON/Arrow/gzip depending on protocol | Network latency, memory, parsing |
| **Query scan cost** | Data backend must read/process | 10 million log entries scanned | Can be high even when result is small |
| **Rendering cost** | Work done by Grafana/browser post-query | 400 series + transformations | Impacts interaction speed |

**Rows and points are not two words for the same quantity.** In time series, one data frame may carry a time field and multiple value fields. In a Table, 1 row may contain 20 columns and a large JSON column. In Logs, one log entry may contain several kilobytes of text, so even 1,000 rows can be heavy.

### 2.1. Some Changes Improve Only One Layer

- `sum by(service)` can reduce **returned series**, without automatically reducing source cardinality.
- Increasing query step can reduce **returned points**, without guaranteeing the backend reads correspondingly fewer raw samples.
- `LIMIT 100` can reduce **output rows**, yet an SQL query with `ORDER BY`/aggregation may still scan/sort vast numbers of rows.
- Hiding a column in a Grafana transformation can reduce **displayed info**, without necessarily shrinking bytes transferred from the datasource.
- Picking a shorter time range can cut both backend scan and payload, yet may exclude the incident you need to inspect.

Always state: **which layer is optimized, by which metric, and at what semantic trade-off**.

## 3. Calculate Point Budgets Before Opening the Dashboard

Suppose a dashboard queries 120 services, 3 metrics per service, over 24 hours with a 15-second step.

```text
Approximate steps = 24 × 3,600 / 15 = 5,760
Total points ≈ 120 services × 3 metrics × 5,760
             = 2,073,600 points
```

If output step is changed to 3 minutes (180 seconds) for a 24-hour overview chart:

```text
Approximate steps = 24 × 3,600 / 180 = 480
Total points ≈ 120 × 3 × 480 = 172,800 points
Estimated reduction ≈ 12x
```

This is only an **estimate based on step count**. Range query APIs may include start/end endpoints (N+1), series may have missing samples, and backends/Grafana organize data frames in their own ways. Do not multiply like this to predict exact byte counts or CPU usage.

### 3.1. Estimating Step from Time Range and Panel Width

Starting formula:

```text
estimated_step ≈ time_range_duration / target_point_count

24 hours / 1,000 ≈ 86.4 seconds per step
24 hours / 480   = 180 seconds per step
6 hours  / 720   = 30 seconds per step
```

A ~900-pixel-wide chart rarely needs tens of thousands of points **per series** merely to show an overall trend. However, there is no mandatory “1 pixel = 1 point” rule: spikes, threshold crossings, annotations, dashboard zoom, and visualization type affect needed detail.

**Do not use one budget for every panel.** A p95 panel with short spikes may need more points than a slowly changing heap usage panel.

## 4. Start from Operational Questions and Data Granularity

| Question | Preferred Output | Data Reduction Rule |
| --- | --- | --- |
| Is system-wide error rate rising? | A few time series by service | Filter environment, aggregate labels |
| Which service has the highest RPS right now? | Top N Table/Bar | Instant/range aggregation then documented ranking |
| Exactly when did p95 spike? | Time series | Keep enough resolution to catch spikes |
| What are the details of a failed request? | Logs/trace drilldown | Query with specific time/service/trace ID |
| What are the latest 20 events? | Table/Logs | Sort by timestamp then limit |
| What is the 7-day trend? | Rolled-up time series | Use larger step/recording rule if suitable |
| How many SQL errors occurred per hour? | Time-bucketed table/time series | Aggregate directly in SQL |
| How many tracing spans per operation? | Trace metrics if pipeline supports | Do not mistake sampled traces for total traffic |

Good organization: **low-point, low-group overview → filtered breakdown → Explore for raw data**. Not every dashboard needs 50,000 log lines crammed into a Table to feel “complete.”

## 5. Cost Pipeline: Earlier Optimization Pays Off Most

```mermaid
flowchart LR
    A["Raw telemetry: metrics / logs / traces / rows"] --> B["Backend scan + query"]
    B --> C["Filter + aggregation + bucketing"]
    C --> D["Result: series / rows / fields"]
    D --> E["Grafana datasource/backend"]
    E --> F["Serialization + network"]
    F --> G["Transformations + browser rendering"]
    G --> H["Dashboard panel / tooltip / table"]
```

Points where data can be reduced:
1. **Scope/time filter** as close to storage as possible, while keeping the dataset needed to answer the question.
2. **Aggregation/bucketing** at the datasource cuts data crossing the network.
3. **Top N/Limit** after properly defining ranking and totals that must remain intact.
4. **Projection**: fetch only needed columns/log fields instead of `SELECT *`.
5. **Grafana query options** cut data points/step or apply plugin result limits.
6. **Frontend transformations/render options** handle presentation, without solving raw scan load by themselves.

For instance, a Table running `SELECT * FROM logs` and using Grafana Transformations to hide 40 columns usually costs far more payload than an SQL query returning 5 columns from the backend.

## 6. Distinguish Grafana Max Data Points, Min Interval, and Query Step

In many Grafana time series panels, Query options include:
- **Max data points**: caps target data points per time series based on how Grafana/datasource plugins construct requests or downsample; the default often relates to panel width.
- **Min interval**: sets a floor for calculation/step spacing, often set no smaller than useful data collection resolution or scrape interval where appropriate.
- **Interval / Step**: spacing between evaluation timestamps in a range query.
- **Relative time / Time shift**: overrides panel time window; use only when required by the question.
- **Query caching** (if supported by datasource/edition): optimizes repeated queries without changing point-count semantics.

Do not treat Max data points as a switch meaning “Prometheus will read at most N raw samples.” A range request evaluated at N timestamps can still read many raw samples to compute `rate`/aggregation, and datasource plugins may behave differently.

### 6.1. Example

Dashboard selects Last 24 hours, panel width 1,000 px, Max data points 1,000. Grafana may request a step around 86 seconds or rounded per min interval. If Min interval is 5m, step may exceed ~86 seconds. If a metric is scraped every 30s, picking a 1s step generates no extra **actual measurement information** between scrapes, even though the expression evaluates repeatedly over the same raw samples.

Do not set a large Min interval arbitrarily: a 30-second spike may not appear adequately in a 5m panel, especially with an `avg` reducer.

## 7. `$__interval` and `$__rate_interval`: Different Functions

In Grafana's Prometheus datasource:
- `$__interval` is a dynamic interval based on time range, panel width, target point count, and interval settings; commonly used for bucketing/aggregation.
- `$__rate_interval` is an interval tailored for **counter `rate`/`increase`**, accounting for scrape interval and panel interval to ensure enough samples and stability.
- `$__range` and other time variables represent the selected time range where supported by datasource/query context.

Example total request rate by service:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
```

Example estimated requests per display bucket:

```promql
sum by (service) (
  increase(http_requests_total{
    environment="prod"
  }[$__interval])
)
```

**Warning:** `increase(...[$__interval])` can be unstable/empty if `$__interval` is too small relative to scrape interval; use a count window with enough samples or a specifically designed window. For displaying rates, `rate(...[$__rate_interval])` is generally the safer default. `$__rate_interval` does not guarantee immunity against every missing-sample or stale-data scenario.

### 7.1. Rate Window and Step Differ

- **5m range window:** each value is computed from samples in a 5-minute lookback.
- **1m query step:** expression evaluates once every minute.
- Using a 5m window with a 1m step is completely normal.

Raising step from 15s to 2m while keeping a 5m range window cuts returned points; smoothness and detail change as well. Raising the window itself to 30m can flatten brief spikes. **Do not equate evaluation step with statistical window length.**

## 8. PromQL Queries for Less Output While Keeping Correct Semantics

Suppose an HTTP metric has labels `service`, `instance`, `region`, `route`, `status`, and `environment`. Raw query:

```promql
rate(http_requests_total{environment="prod"}[5m])
```

can return many series. If the overview only needs RPS by service:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

If only the Checkout service is needed:

```promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[$__rate_interval])
)
```

Distinguish:
- **Filtering service/region/environment** typically narrows the series examined by the datasource.
- **`sum by(service)`** reduces output series; the backend may still read many raw series to aggregate.
- **Increasing step / Max data points** reduces evaluation timestamps, not necessarily full scan work.
- **Recording rules** can move heavy aggregation to pre-recording time when appropriate.

### 8.1. Why `rate` Before `sum`?

Counters reset per instance upon restart. For HTTP counters:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

is more accurate than attempting `rate` over a sum of counters across instances, because each series needs reset handling individually. Never optimize output by reversing measurement order.

### 8.2. Histograms Have Many Buckets Yet p95 Panels Need Few Series

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[$__rate_interval])
  )
)
```

For **classic histograms**, keep `le` inside `sum by`, while final output needs only one p95 series per service. Do not plot every bucket as a line if the question only asks for p95.

Do not compute service-wide p95 by averaging per-instance p95 values; that optimization breaks semantics. If using native histograms or another schema, the appropriate query differs.

## 9. Downsampling: Pick the Aggregation Function Matching Each Signal Type

“Reduced from 1,000 points to 100 points” describes only count, not **preserved information**.

| Signal Type | Reducers to Consider | Risk |
| --- | --- | --- |
| Slowly changing gauge (heap used) | Mean/last over window | Mean can hide peaks |
| Peak-critical gauge (queue depth) | Max over window | Does not show peak duration |
| Dip-critical gauge (available capacity) | Min over window | Does not reflect average state |
| Counter (requests total) | Rate/increase then aggregate at right scope | Taking mean of raw counter misleads |
| Error ratio | Sum(errors)/sum(requests) over same window | Unweighted average of ratios |
| Latency histogram | Rate buckets, aggregate, quantile | Averaging p95 is wrong |
| Sparse alerts/events | Count/sum by window + raw annotations | Large buckets can blur timing |
| Binary health 0/1 | Min/max/count_over_time per goal | Average hides brief outages |

Example preserving peak queue depth over 5 minutes:

```promql
max_over_time(
  queue_depth{service="checkout"}[5m]
)
```

This is a **sliding-window maximum**, not a single point per non-overlapping 5-minute block. Raising query step is still needed to cut returned point count. For an ordinary gauge:

```promql
avg_over_time(
  jvm_memory_used_bytes{area="heap"}[5m]
)
```

`avg_over_time` averages available samples inside the window, not strictly a time-weighted mean under uneven scrapes. When both average and peak must be preserved, use **two clearly labeled series/panels** rather than one ambiguous aggregation.

## 10. Do Not Let Large Steps Hide Spikes and Rare Events

Suppose a 5xx spike lasts only 45 seconds within a 1-hour span. Averaging over 10-minute buckets can dilute the spike drastically.

Strategy:
1. **24h Overview** uses a larger step to show overall trends.
2. **Error/outlier panel** keeps Max/increase/alert annotations to preserve brief events.
3. **15m or 1h Drilldown** uses a smaller step and targeted queries.
4. **Alerting/SLO** evaluates independently via proper rules/windows, not tied to chart point budgets.
5. When zooming in, verify raw data or equivalent Explore queries.

Example creating two perspectives:
- “Average queue depth (5m)” to observe baseline load.
- “Peak queue depth (5m)” to spot saturation.

If exact **start/end timestamps** of a brief outage are needed, a downsampled chart may not suffice; use logs, annotations, traces, or raw/high-resolution time series.

## 11. Recording Rules and Backend Downsampling

For PromQL queries reused across many dashboards that burn significant CPU aggregating large raw series sets, **Prometheus recording rules** can precompute aggregated series.

Illustrative rule example (substitute real metrics/labels):

```yaml
groups:
  - name: service-rates
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total[5m])
          )
```

Grafana can query:

```promql
service:http_requests:rate5m{environment="prod"}
```

Benefits:
- Panel queries read fewer pre-aggregated series.
- Heavy computation shifts to rule evaluation.
- Dashboards share a consistent metric definition.

Trade-offs:
- Rules add series, consuming storage and evaluation capacity.
- Update lag depends on rule interval and scrape freshness.
- Aggregation drops omitted labels; drilldown must keep the raw metric separately.
- A 1m recording rule **is no substitute** for raw 15s metrics if 15s event granularity is required.
- For remote stores with downsampling tiers, inspect backend resolution and rollup semantics (OSS Prometheus by itself does not automatically create multi-tier downsampling like long-term metrics systems).

Do not create recording rules for every combination just to dodge Max data points limits.

## 12. SQL Time Series: Group by Time in the Database Instead of Returning Every Event

Suppose a PostgreSQL datasource has table `http_request_events` with columns:
- `event_time` (timestamp).
- `service` (text).
- `status` (integer).
- `duration_ms` (numeric).

A raw query across 24 hours:

```sql
SELECT event_time, service, status, duration_ms
FROM http_request_events
WHERE $__timeFilter(event_time)
ORDER BY event_time;
```

can return millions of rows, poorly suited for a Time series panel. If the question is **request count per 5 minutes and service**, aggregate directly in SQL:

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  service,
  COUNT(*) AS requests
FROM http_request_events
WHERE $__timeFilter(event_time)
GROUP BY 1, service
ORDER BY 1, service;
```

This is a macro example for **Grafana PostgreSQL datasource**; verify generated SQL in Query Inspector and Time series formatting. Here `COUNT(*)` counts stored request event rows—it does **not** automatically equal Prometheus request count if ingestion uses sampling or has duplicates.

### 12.1. Pick Buckets and Time Ranges Intentionally

Over 24h at 5m/bucket:

```text
24 h × 60 / 5 = 288 buckets/service
20 services × 288 ≈ 5,760 grouped rows
```

Using 1h/bucket yields just 24 buckets/service, yet can hide sub-hour spikes. If using `$__interval` instead of `'5m'`, verify how the datasource macro handles dynamic intervals; ensure the SQL plugin supports the variable and bucket sizing makes sense.

### 12.2. Counting 5xx Accurately

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  service,
  COUNT(*) FILTER (WHERE status BETWEEN 500 AND 599) AS errors_5xx,
  COUNT(*) AS requests
FROM http_request_events
WHERE $__timeFilter(event_time)
GROUP BY 1, service
ORDER BY 1, service;
```

This uses PostgreSQL-specific `FILTER` syntax. For SQL Server/MySQL or other plugins, adapt syntax and time-bucketing. For error ratio, compute `errors_5xx / requests` within the same bucket/scope with numeric casting as needed; do not average ratios across differing volumes.

## 13. SQL Table: Filter, Project Columns, Sort, Then LIMIT

If users want **the 100 latest error requests**, there is no need for `SELECT *` across all events.

```sql
SELECT
  event_time,
  service,
  status,
  duration_ms
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND status BETWEEN 500 AND 599
ORDER BY event_time DESC
LIMIT 100;
```

This query:
1. Filters time range and error statuses.
2. Selects only four columns.
3. Sorts newest first.
4. Takes 100 rows in deterministic order.

**`LIMIT 100` does not automatically mean “latest 100 rows”** without `ORDER BY`. Nor does it guarantee scanning only 100 rows: the database may still filter/sort many rows depending on indexes and execution plans.

If `event_time` ties occur and stable pagination is needed, add a unique key such as `event_id` in `ORDER BY event_time DESC, event_id DESC`. Offset pagination slows down at large offsets and drifts under concurrent inserts; for large tables, consider keyset/cursor pagination on a stable order.

### 13.1. Large Columns Inflate Payloads

Avoid querying extra columns like:
- Multi-KB JSON payloads.
- Full verbatim stack traces.
- Raw HTTP bodies.
- Sensitive user metadata.
- Unrendered data.

When details of a single request are needed, let viewers **click an authorized detail link** from the Table rather than shipping full raw bodies for every row on the overview.

## 14. SQL Top N: Limit Properly After Aggregation

“Top 20 services with the most errors in the time range” differs from “20 latest error event rows.”

Correctly ranking services:

```sql
SELECT
  service,
  COUNT(*) AS errors_5xx
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND status BETWEEN 500 AND 599
GROUP BY service
ORDER BY errors_5xx DESC, service ASC
LIMIT 20;
```

For a Table, this returns 20 rows after aggregation and sorting. However:
- The database may still read many events to compute error counts.
- Top N **drops services outside the Top 20** from results.
- When error counts are very low, other services' denominators can matter.
- Do not use Top N errors to compute **system-wide total errors**; keep a separate totals query.

### 14.1. Avoid `LIMIT` Before `GROUP BY`

Anti-pattern example:

```sql
SELECT service, COUNT(*) AS errors_5xx
FROM (
  SELECT service
  FROM http_request_events
  WHERE $__timeFilter(event_time)
    AND status BETWEEN 500 AND 599
  LIMIT 100
) AS partial_events
GROUP BY service;
```

This ranks Top services **across only 100 arbitrary events**, not across the full time range. If learners genuinely want a **100-event sample**, name and document it explicitly as “sample”; for production ranking, this calculation is wrong.

## 15. SQL Performance: Small Responses Do Not Guarantee Small Scans

Suppose query:

```sql
SELECT service, COUNT(*) AS total
FROM http_request_events
WHERE $__timeFilter(event_time)
GROUP BY service
ORDER BY total DESC
LIMIT 5;
```

The result is only 5 rows, yet the database may scan/aggregate millions of events before sorting. Backend improvements typically require:
- Time predicates capable of index/partition pruning.
- Indexes tailored to filters/order per actual workload.
- Time-based partitioning/chunking.
- Materialized views/continuous aggregates for repetitive workloads.
- Pre-aggregation for periodic dashboards.
- Avoiding functions on indexed columns inside `WHERE` that defeat index usage.
- Tight time ranges and filters.
- Using `EXPLAIN (ANALYZE, BUFFERS)` only in authorized environments and scopes, mindful of overhead and sensitive data in plans.

**Do not run `EXPLAIN ANALYZE` on ultra-heavy production queries** without authorization and planning. In PostgreSQL, `EXPLAIN ANALYZE` actually executes the query; test under controlled conditions.

## 16. Loki Logs: Few Result Lines Differ from Few Scanned Bytes

In Loki, a log query can return thousands of entries over a short span while viewers only need:
- Recent errors for a single service.
- Error log lines per minute.
- A trace ID or request ID for investigation.
- Lines surrounding an incident timestamp.

Example fetching Checkout log lines containing “timeout”:

```logql
{environment="prod", service_name="checkout"} |= "timeout"
```

If the question is **rate of timeout lines**, switch to a metric query:

```logql
sum by (service_name) (
  rate(
    {environment="prod", service_name="checkout"} |= "timeout" [5m]
  )
)
```

The second query returns an aggregated time series without sending every log line to Grafana. However, it measures **log lines/second**, which does not automatically equal failed request count: one request can emit multiple log entries.

### 16.1. Limit Entries in Logs Results

In the Loki datasource / Explore / Logs visualization, a **Line limit/Limit** may cap returned log lines. Check Query options in your plugin/version. Examples:
- Quick investigation: 100–500 latest log entries around the incident.
- Further narrowing: narrow service, severity, time range, or trace ID.
- To export full logs, use a paginated/batched workflow governed by policy rather than using a dashboard panel to export millions of rows.

These numbers are **illustrative starting points**, not Grafana/Loki defaults. Forward/backward direction, tied timestamps, and retention affect which entries return.

### 16.2. Select Streams First, Filter Lines Second

```logql
{environment="prod", service_name="checkout", level="error"} |= "timeout"
```

If `level` is truly a **stream label**, including it in the selector narrows streams. If `level` only resides inside JSON log bodies, `level="error"` in the stream selector cannot filter properly; parse instead:

```logql
{environment="prod", service_name="checkout"}
  | json
  | level="error"
  |= "timeout"
```

Verify how parsers extract `level` and how filter pipelines behave in your Loki version. Do not add `trace_id` or request IDs to **stream labels** just to speed up queries: those labels have high cardinality. When searching trace IDs, keep them in structured metadata/log bodies or appropriate fields and filter suitably.

### 16.3. Trim Bytes per Log Entry

For JSON logs with bulky payloads, `line_format` can display only fields worth reading:

```logql
{environment="prod", service_name="checkout"}
  | json
  | level="error"
  | line_format "{{.ts}} {{.service}} {{.message}}"
```

Verify actual keys such as `ts`, `service`, `message`. This is a display/query-pipeline transform, **not a guarantee that Loki reads fewer raw bytes from storage**. Use it to return cleaner output when suitable; to shrink raw stored data, address log ingestion, retention, structured metadata, and pipeline governance separately.

## 17. Loki Metric Queries: Fewer Rows, Yet Do Not Equate Logs with Events

Example counting `level="error"` log lines over 5-minute windows:

```logql
sum by (service_name) (
  count_over_time(
    {environment="prod"} | json | level="error" [5m]
  )
)
```

This returns metric results per service rather than a raw entry list. For charting over time, align step with Grafana and `[5m]` window with operational needs.

**Note:**
- `count_over_time` counts matching log entries, which may include duplicates or multiple entries per request.
- Under ingestion delay or log sampling, results do not automatically match total request counts.
- If `| json` parsing burns CPU and the selector is wide, a few-series response can still incur heavy scanning.
- For HTTP error rates, prefer instrumented and verified Prometheus HTTP counters.
- When details of a rare error are needed, keep a data link to Logs/Explore over the matching time range.

### 17.1. Top N on Logs

```logql
topk(
  5,
  sum by (service_name) (
    rate({environment="prod"} |= "timeout" [5m])
  )
)
```

In range queries, Top 5 membership can shift across timestamps; the legend across the full window may show **more than five** services. Do not replace total error counts with Top N if system-wide measurement is required; keep a separate totals query if needed.

## 18. Tempo/TraceQL: Limit Results and Search Scope

A TraceQL search can match many traces, each containing many spans. On performance-focused dashboards, avoid running full-trace lookups for thousands of trace IDs just to render a traffic overview.

Example TraceQL finding traces/spans for Checkout:

```traceql
{ resource.service.name = "checkout" }
```

To constrain by duration:

```traceql
{ resource.service.name = "checkout" && duration > 200ms }
```

Both illustrate TraceQL conditions for supported Tempo/TraceQL backends; verify version and actual instrumentation. Bounding **time range**, **service**, **operation**, and **result limit** (where supported by UI/backend) prevents overload.

### 18.1. Fewer Returned Traces Does Not Mean Fewer Scanned Spans

- Setting a search result limit cuts displayed trace sets.
- Tempo may still scan metadata/blocks/indexes to locate candidate traces depending on backend and query.
- One huge trace can carry many spans and response bytes.
- Trace ID lookup returning a single trace is ideal once an ID is obtained from logs.
- Sampling/retention may cause a trace to be missing; **No data is not proof of zero errors**.
- Overly broad duration/attribute queries can time out even with a small result limit.

For service-level error/latency trends on dashboards, use **instrumented metrics or a configured metrics-generator** with clear awareness of sampling. Avoid querying all raw traces to infer RPS when only a fraction of requests are traced.

### 18.2. Sensible Drilldown

```mermaid
flowchart TD
  A["Prometheus: p95 or error ratio"] --> B["Select service + time range"]
  B --> C["Loki Logs: 100 error lines near timestamp"]
  C --> D["Extract trace ID from log"]
  D --> E["Tempo: single trace ID"]
  E --> F["Spans and dependency path"]
```

This design avoids transferring huge logs/traces on initial dashboard open while preserving deep evidence on demand.

## 19. A 100-Column Table Can Outweigh 1,000 Narrow Rows

Suppose a table has:
- 10,000 rows.
- 40 columns.
- One `payload_json` column averaging 2 KB/row.

That payload column alone amounts to roughly **20 MB of raw data** (10,000 × 2 KB), before counting other columns, timestamps, JSON key names, serialization, or memory overhead. Network compression shrinks wire bytes yet **does not eliminate parsing/retaining the data after decompression**.

If the dashboard only needs:
- `event_time`
- `service`
- `status`
- `duration_ms`

**project those four columns at the datasource**, filter scope, and limit/paginate per question. Never send 20 MB of payloads to Grafana only to hide them with Organize fields.

### 19.1. Response Size Spans Multiple Layers

| Layer | Measurable Quantity | Notes |
| --- | --- | --- |
| Datasource query | Backend scanned bytes/rows/timing | Not the same as response bytes |
| Datasource → Grafana | Internal payload/protocol size | May differ from browser wire bytes |
| Grafana → browser | Transferred bytes, JSON/binary framing/compression | Check Network/Query Inspector |
| Browser memory | Data frames, objects, parsed strings | Can exceed compressed bytes |
| Render | Chart/table/transform CPU | Does not scale linearly by bytes alone |

A 2 MB compressed HTTP response does not guarantee the browser uses only 2 MB of RAM. Conversely, a query returning 50 KB can still scan terabytes if the backend processes wide data before aggregating.

## 20. Transformations: Presentation Reduction vs. Real Result Reduction?

Grafana offers transformations such as:
- `Organize fields` to rename/hide/reorder columns.
- `Filter fields by name` to choose fields.
- `Reduce` to compute a single value/stat from a series.
- `Group by`, `Join by field`, `Labels to fields` to reshape data.
- `Limit` transformation in versions/panels that support it.

Example:
1. SQL returns 50,000 rows × 20 columns.
2. Grafana `Limit` keeps 100 rows.
3. The Table panel feels lighter, yet the datasource **may already have sent all 50,000 rows** to Grafana before the transform.

To cut actual responses and network bytes, write SQL with accurate `WHERE`, column projection, and `LIMIT`, or use datasources/plugins supporting **server-side limits**. Transformations remain helpful for UI, yet never serve as proof that upstream responses shrank.

### 20.1. Joins Can Bloat Results

If Query A has 100 rows/service and Query B has 10 rows/service, joining on a non-unique `service` key can generate over 1,000 rows. This happens even when each individual query looks small.

Before joining:
- Check **key cardinality**: one-to-one, one-to-many, or many-to-many?
- Aggregate to the required grain before joining.
- Check duplicate keys and timestamp alignment.
- Do not join time series solely on `service` label without handling time.
- Inspect Data before/after transform and compare totals.

Never generate millions of rows in a transformation and then slap Limit 100 on top to hide a broken join.

## 21. Tables: Pagination, Sorting, and Virtualization

A Table panel generally performs better when showing one page of results or sorted top rows. Distinguish:
- **Frontend pagination**: splits already-received rows into pages; does not necessarily reduce query response.
- **Server-side pagination**: queries one page/limit per backend request, cutting bytes per request.
- **Sorting in Grafana UI**: sorts already-loaded data; does not reduce backend scans.
- **Sorting in SQL**: `ORDER BY` determines top/latest rows prior to `LIMIT`.
- **Virtualized rows**: UI renders only visible rows; does not mean the server skipped sending remaining rows.

For large event tables, a strong approach is:
1. Set time range.
2. Filter service/status.
3. Query only needed columns.
4. Sort by timestamp and unique ID.
5. Use server-side limit/pagination if supported by plugin and UI.
6. Drill down into row details.

### 21.1. When to Use a Table Instead of Time Series

For “Top 50 services by error count,” a Table or Bar chart is far easier to use than a 50-line graph. For observing 15-minute progression of one service, Time series makes more sense. **Reducing output by changing visualization** can help viewers markedly, while still requiring query optimization to cut payload.

## 22. Tuning Auto-Refresh and Parallel Panels to Prevent Response Storms

A 30-panel dashboard with 5-second auto-refresh can execute roughly:

```text
30 panels × 12 refreshes/minute = 360 panel refreshes/minute
```

This is an **approximate** product excluding panel caching, request merging, paused panels, query batching, throttling, user interactions, and other sources. Even so, it shows load can exceed a single query many times over.

When optimizing:
- Match refresh to scrape/ingestion speed.
- Do not refresh every 5 seconds when metrics scrape every 60 seconds on a 24h overview.
- Avoid showing too many panels simultaneously when Rows or drilldowns can organize them.
- Where backend/Grafana caching exists, use it consistently with freshness SLAs.
- Curb duplicate queries and overly broad variable queries.
- Test with concurrent users, not just one user on a laptop.

**Fast refresh does not make data arrive sooner than scrape/ingestion.** It may simply inflate hourly bytes and query counts.

## 23. Datasource Query Caching, Precomputation, and Result Freshness

Depending on Grafana edition, datasources, caching layers, and backends:
- **Query caching** can cut work on repeated queries; weigh TTL against data freshness.
- **Recording rules** shift repeated aggregations from dashboards to scheduled evaluations.
- **Materialized views/continuous aggregates** can accelerate SQL time-series queries.
- **Precomputed summaries** can cut overview payloads.
- **Long-term metrics downsampling** can be used on backends supporting multiple resolutions.

However:
1. Caches can serve stale data within TTL.
2. Recording rules have evaluation lag or gaps.
3. Materialized views have refresh lag.
4. Downsampling can lose spikes.
5. Precomputed totals cannot replace raw data when explaining root causes.
6. Never use caching to paper over metric label mismatches or broken queries.

When introducing caching/precomputation into operations, document **freshness expectations** in panel descriptions or dashboard metadata as needed. Ask: “How many seconds/minutes of lag can on-call tolerate for this decision?”

## 24. Verifying with Grafana Inspect and Query Inspector

In a Grafana panel, typical checks (UI labels vary by version):
1. Open panel menu → `Inspect`.
2. Check `Data` for actual received frames, fields, rows, and series.
3. Check `Query` or `Query Inspector` for requests/responses, interpolated queries, and errors.
4. Check `Stats` if the datasource/plugin provides query duration, processing time, or other stats.
5. Inspect post-query tables/time series before blaming visualization slowness.
6. If needed, use browser Developer Tools Network/Performance per organizational permissions and policy to measure transfer size/render without exposing production tokens/credentials in shared screenshots/logs.

Metrics to record:

| Metric | Before Optimization | After Optimization | Interpretation |
| --- | ---: | ---: | --- |
| Time range | 24h | 24h | Keep scope identical when comparing |
| Series returned | 200 | 20 | Labels aggregated |
| Approx. points/series | 2,880 | 480 | Step increased |
| Approx. total points | 576,000 | 9,600 | ~60× reduction |
| Response bytes | Measured | Measured | Do not extrapolate linearly from points |
| Query duration | Measured | Measured | Run repeatedly and check variability |
| Render latency | Measured | Measured | Use same browser/device |
| Missing incident signals | Checked | Checked | Must not increase due to optimization |

**Values 200, 20, 2,880, and 480 are purely illustrative**; they are not measurements from any specific system. Response bytes and durations must come from actual measurements.

### 24.1. Do Not Compare Two Differently Scoped Queries and Claim Speedup

If the before-query scanned all of production while the after-query only read checkout, speedups may come from filtering rather than interval/Max data points. When benchmarking a change:
- Keep time range, service, environment, datasource, and network conditions consistent.
- Change **one variable** at a time to isolate its effect.
- Run multiple iterations to observe cold vs. warm cache effects.
- Record timestamps and final query expressions.
- Verify identical data semantics/totals and spikes.

## 25. Detecting “Response Too Large” Issues Beyond No Data

Performance symptoms:
- Panels load slowly or spin continuously.
- Queries return timeout, resource exhausted, result limit, or max series/points exceeded errors.
- Browser stutters when hovering tooltips or scrolling Tables.
- A Table displays only 100 rows yet Network response is huge.
- Query Inspector reports unexpectedly many frames/fields/samples.
- Queries succeed at 15m yet fail at Last 7d.
- Auto-refresh causes multiple panels to fail together.
- Same datasource responds fast in Explore, yet panel transformations crawl.

Investigation workflow:
1. Verify datasource/target still works.
2. Separate query latency from render latency.
3. Identify series, points, rows, columns, and bytes.
4. Inspect query scope/time range/step and variables.
5. Eliminate `SELECT *`, dynamic-field grouping, or redundant JSON payloads.
6. Push computations into the datasource where appropriate.
7. Test targeted Max data points/Min interval/limit settings.
8. Verify semantic consistency and ensure rare events are not lost.
9. Test concurrent load and auto-refresh.
10. Record before/after; never just bump timeouts or resource limits.

## 26. Case Study: A Heavy Checkout Dashboard During On-Call

### 26.1. Context

A hypothetical Grafana dashboard has:
- **12 Prometheus** Time series panels.
- Each panel returns **150 series × 2,880 points** for the active time range.
- **2 SQL Tables** returning 25,000 rows × 18 columns.
- **1 Loki Logs panel** returning thousands of long lines, each with a JSON payload.
- Auto-refresh **10 seconds**.
- One Tempo panel running trace searches across a wide time range.

This is a **simulated scenario**. Goal: on-call spots 5xx errors, p95, and dependency saturation within 15 minutes and can drill down into detail when needed.

### 26.2. Initial Diagnosis

| Component | Finding | Possible Cause |
| --- | --- | --- |
| Time series | Many services/instances/routes in overview | Redundant grouping and small step |
| SQL Table | 25,000 unpaginated rows from source | Missing sensible filter/order/limit |
| Loki Logs | Many unneeded messages and payloads | Broad selector, overly high line limit |
| Tempo | Searching traces all day | Missing service/duration/time filters |
| Refresh | 10s for 30s-scraped sources | Repeated queries before new samples |
| Browser | Heavy data frames/transformations | Joins/hidden columns occurring post-fetch |

### 26.3. Semantically Sound Optimization Plan

**Panel A — RPS by service:**

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Drops instance/route/status from output while keeping one series per service to show distribution.

**Panel B — p95 latency by service:**

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[$__rate_interval])
  )
)
```

Preserves `le` in aggregation; final panel does not plot individual buckets.

**SQL Table — Latest 100 errors:**

```sql
SELECT event_time, service, status, duration_ms
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND status BETWEEN 500 AND 599
ORDER BY event_time DESC
LIMIT 100;
```

**Loki Logs:**

```logql
{environment="prod", service_name="checkout"} |= "error"
```

Set a line limit matched to investigation context, e.g., 200 in sandbox, then filter route/trace ID as needed.

**Tempo:** search traces only for Checkout within the incident window; open specific trace IDs from logs instead of scanning all traces on the overview dashboard.

**Refresh:** change from 10s to 30s/1m if freshness SLAs and scrape/ingest cadence allow. Do not assume every panel should share the exact same refresh schedule.

### 26.4. Expected Outcomes and Verification

Targets might be:
- Hundreds of series → dozens of series in overview.
- Thousands of points/series → hundreds, based on panel width/time range.
- 25,000 SQL rows → 100 rows for “latest 100 errors.”
- Narrowed Loki log payload and targeted selector.
- Fewer queries/bytes transferred on refresh.
- Links to raw data preserved.

Yet target numbers **do not prove speed improved**; measure in Inspect/Query Inspector and the browser. Also verify:
- 5xx spikes and p95 anomalies remain visible.
- No data is not turned into zero.
- Critical data is not lost via improper `topk`/`LIMIT`.
- Total traffic/error ratio remains accurate.
- Viewers can drill down where authorized.

## 27. Hands-On Exercise: Verified Dashboard Optimization

Work in a **Grafana sandbox or copied dashboard** with edit permissions. Never modify production on-call dashboards directly without an approval workflow.

### Step 1 — Record Baseline

Select:
- One Prometheus Time series with many points.
- One SQL Table returning many rows (if a suitable datasource exists).
- One Loki Logs/Tempo panel if supported in the environment.

Record time range, interval/step, Max data points, Min interval, series/row counts, response bytes, and query duration using accessible tools. If a metric is missing, record `Unavailable` rather than guessing.

### Step 2 — Calculate Points Budget

For a 6h range targeting ~600 points/series:

```text
6 × 3,600 / 600 = 36 seconds per step
```

This is a preliminary calculation. Record actual scrape interval and panel Max data points to choose Min interval/step on solid grounds.

### Step 3 — Reduce Series in PromQL

Compare raw query:

```promql
rate(http_requests_total{environment="prod"}[5m])
```

against aggregated query:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Record series count and query duration. Compare total RPS to catch wrong filters/aggregations. If real data uses different labels, adjust selector names.

### Step 4 — Reduce Point Count

Keep the same aggregated query, time range, and service scope. Test suitable Max data points/Min interval settings. Check the actual sent query step and total returned data points. Watch whether older spikes become hidden.

### Step 5 — Compare Gauge Average/Peak

Pick a gauge such as queue depth or heap used:
- Compare trend from `avg_over_time(metric[5m])`.
- Compare peak from `max_over_time(metric[5m])`.
- Observe whether operational conclusions change under different reducers.

### Step 6 — SQL Time Grouping

On test event data, compare raw event table vs. `$__timeGroupAlias(event_time,'5m')` plus `COUNT(*)`. Compare row counts, time range, and totals. Never run unfiltered queries on huge tables.

### Step 7 — Semantically Correct SQL `LIMIT`

Build a “Latest 100 errors” Table using `WHERE`, `ORDER BY event_time DESC`, and `LIMIT 100`. Demonstrate why applying `LIMIT` before aggregation cannot rank Top services over the full range.

### Step 8 — Loki Logs and Log Metrics

Compare returning raw entries against count/rate metric queries. Explicitly note count/rate counts **log entries**, not independent HTTP errors. Test a smaller line limit after filtering service/time.

### Step 9 — Narrow Tempo Search Scope

Look up one trace by valid trace ID or a tight service + time range query. Compare result count and query time with a broader authorized query. Do not conclude a trace “does not exist” if the system samples.

### Step 10 — Inspect Transformations

If a Table uses Hide/Limit transformations, check Query Inspector to see how many rows/bytes the datasource actually returned. Try pushing projection/limit down into SQL and re-measure.

### Step 11 — Evaluate Refresh and Concurrent Load

Test a refresh cadence close to scrape/ingestion rate. If permitted, open multiple controlled users/test tabs; avoid generating load tests that impact production. Record backend query duration and browser responsiveness.

### Step 12 — Acceptance

After optimization, the dashboard must:
1. Preserve accurate totals and units.
2. Preserve visibility into critical spikes/outages.
3. Query and render reliably over target time ranges.
4. Provide drilldown paths to raw logs/traces.
5. Have a before/after table backed by **real measurements**.
6. Reload and display cleanly under appropriate Viewer permissions.
7. Document trade-offs (resolution, freshness, Top N) in dashboard/documentation.

## 28. Quick Diagnostic Table

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Time series query returns huge point count | Step too small for time range | Adjust Max data points/Min interval |
| Step increased yet backend stays slow | Raw sample scan/aggregation still heavy | Filter labels, recording rules, indexes/backend |
| Grafana cuts points yet loses spikes | Window/step too sparse or average reducer | Max/peak panel, high-resolution drilldown |
| `$__interval` makes `increase` empty | Window shorter than scrape interval | Use window with enough samples/`$__rate_interval` as appropriate |
| p95 wrong after aggregation | Dropped histogram `le` or averaged p95 | Sum buckets by `le` before quantile |
| SQL Table has 50,000 rows | Missing query-side filter/projection/limit | `WHERE`, select columns, sort + limit |
| `LIMIT 100` does not return latest 100 rows | Missing `ORDER BY` | Sort by timestamp and ID |
| SQL returns 5 rows yet times out | Query scans/aggregates huge row counts | Index, partition, materialization, query plan |
| Server response unchanged after Hide fields | Transform runs in Grafana | Project fields at datasource |
| Join transform creates millions of rows | Non-unique join key | Pre-aggregate, check cardinality |
| Browser lags scrolling Table | Large payload and columns, rendering | Server-side pagination/projection |
| Loki panel has too many log lines | Overly wide selector/time or high limit | Narrow scope, line limit, Explore |
| Loki metric query slow despite 1 series | Broad scan/parser pipeline | Pick precise stream labels, narrow range |
| Tempo search times out | Scanning many traces/spans | Filter service/time/duration, result limit |
| Tempo No data during incident | Sampling/retention/tenant/wrong query | Positive control, trace ID, backend |
| Query Inspector shows small response yet slow | Heavy backend scan or transformations | Compare query duration vs. render timings |
| Refresh every 5s while data scrapes every 1m | Repeating requests without new samples | Adjust refresh |
| Query cache speeds up load yet data is stale | TTL too long | Tune TTL per freshness SLA |
| Top N drops rare failing route | Ranked by traffic instead of errors | Include error count/ratio and drilldown |
| Panel loads fast yet Viewer sees No data | Different datasource permissions/tenant | Test Viewer and RBAC |
| Increasing timeout only makes users wait longer | Unoptimized query/data shape | Reduce scan and payload first |

## 29. Pre-Release Checklist for an Optimized Dashboard

- [ ] I clarified each panel's purpose before reducing points/rows.
- [ ] I distinguish series, points, rows, columns, payload bytes, query scan, and render.
- [ ] I know current time range, step, Max data points, and Min interval.
- [ ] I do not confuse `$__interval` with `$__rate_interval`.
- [ ] Counters apply `rate`/`increase` properly before aggregating.
- [ ] I preserve enough resolution for critical incidents/outages.
- [ ] When peaks must be preserved, Max/Min were considered instead of Avg alone.
- [ ] No invalid averaging of p95, error ratios, or raw counters.
- [ ] PromQL grouping/filtering keeps only useful dimensions.
- [ ] Recording rules/rollups have owners, cadence, freshness, and raw drilldown paths.
- [ ] SQL uses `WHERE $__timeFilter`, column projection, and time grouping when appropriate.
- [ ] SQL `ORDER BY` + `LIMIT` accurately serves Top/latest goals.
- [ ] Never apply `LIMIT` before aggregation and treat it as full-window results.
- [ ] For large tables, frontend pagination is distinguished from server-side pagination.
- [ ] Never rely on Hide/Limit transformations to claim smaller upstream responses.
- [ ] Joins verified not to multiply rows from non-unique keys.
- [ ] Loki Logs have stream/time filters, limits, and do not equate log lines with requests.
- [ ] Tempo queries bound service/time/results and account for sampling/retention.
- [ ] No high-cardinality trace ID/user ID used as metric labels.
- [ ] Dashboard auto-refresh matches scrape/ingest freshness without creating request storms.
- [ ] Response size, query duration, and actual point count measured from Inspector.
- [ ] Before/after numbers compared under identical scope, time range, and device.
- [ ] Tested `All` variable, 15m/6h/24h ranges, and small screens.
- [ ] Links to Explore/Loki/Tempo preserved for detailed investigation when needed.
- [ ] Reloaded as Viewer with proper datasource/tenant permissions.
- [ ] Trade-offs and rollback path documented in case of lost signals.

## 30. Self-Assessment Questions and Guided Answers

**Question 1 — Scale:** 120 services, 3 metrics/service, 24h time range, and 15s step yield roughly how many points? If step increases to 3m, by what factor does point count change?

**Question 2 — Max data points:** Does lowering Max data points guarantee Prometheus reads only that many raw samples from storage?

**Question 3 — Intervals:** Distinguish `$__interval`, `$__rate_interval`, and query step. Why shouldn't the rate window always equal a very short step?

**Question 4 — SQL:** Why doesn't `SELECT ... LIMIT 100` automatically return the 100 newest rows? What should be added to guarantee order?

**Question 5 — Top N:** To find the Top 20 services by errors, why must you not `LIMIT 100` raw error events before `GROUP BY service`?

**Question 6 — Backend:** An SQL query returns only 5 rows yet runs for 10 seconds. Why might that happen? What optimizations exist beyond `LIMIT`?

**Question 7 — Loki:** A LogQL metric query returns a series of 10 log lines/s. Can that be called HTTP error rate?

**Question 8 — Tempo:** Why does a trace search limit of 10 not mean Tempo scans only 10 spans?

**Question 9 — Client/server:** A Table uses Grafana's Limit transformation to display 100 rows, yet Query Inspector shows 20,000 rows returned. What was optimized and what was not?

**Question 10 — Spikes:** Why can averaging over 10m buckets cause on-call to miss a 30s outage?

**Question 11 — Refresh:** With 20 panels and a 10s refresh, roughly how many panel refreshes/minute occur under a naive calculation? Why might reality differ?

**Question 12 — Acceptance:** Which metrics must be compared before/after to verify a dashboard is both faster and retains adequate information?

### 30.1. Guided Answers

1. Approximately **2,073,600 points** at 15s step; roughly **172,800** at 180s step—about a **12×** reduction by step count.
2. No. It influences request resolution/output per datasource plugin; the backend may still read many raw samples to evaluate the query.
3. `$__interval` is the dynamic interval for bucketing/step, `$__rate_interval` is the rate window factoring in scrape interval, and query step is spacing between evaluation timestamps. Too short a window can lack samples and make `rate` noisy or empty.
4. `LIMIT` only caps rows after query stages; add `ORDER BY event_time DESC, event_id DESC` for newest rows with a stable tie-breaker.
5. Because it ranks across only 100 truncated events rather than the entire time range. Aggregate/filter over the proper scope first, then sort/limit grouped results.
6. It may scan/aggregate/sort huge volumes; check indexes, partition pruning, materialization, time filters, query plan, and workload.
7. Not automatically. It counts matching log entries; a single request can produce multiple logs or logs may be dropped.
8. Result limit only caps output; the backend may scan/index/filter many traces/spans to locate matches.
9. UI/rendering may be lighter, yet 20,000 rows were still sent upstream; use server-side filtering/limit/projection or pagination.
10. Averaging dilutes short events; use peak/outlier panels, higher-resolution queries, or proper alert rules.
11. Roughly `20 × 6 =` **120 panel refreshes/minute**, excluding caching, deduplication, disabled panels, batching, and scheduling.
12. Under identical scope/time range: series, points, rows, fields, response bytes, query duration, render latency, freshness, and accuracy of totals/spikes/drilldown.

## 31. Summary: Reduce Output at the Right Layer, Keep Evidence When Needed

To keep Grafana dashboards fast, ask: “**What am I sending from the data source to the viewer, and which part is truly needed for decisions?**”:

- **Metrics:** aggregate at the right scope, pick sensible steps, use `$__rate_interval` for counter rates, use recording rules when needed.
- **SQL:** time-bucket and aggregate in the database; filter, project columns, sort, and limit/paginate meaningfully.
- **Loki:** stream/time filter first, metric queries for aggregated counts, Logs/Explore for detailed entries.
- **Tempo:** scoped/limited searches, direct trace ID opens during investigations, mindful of sampling/retention.
- **Grafana UI:** Max data points and Transformations optimize display without guaranteeing low backend scans.
- **Performance:** measure before/after under identical conditions across Inspect/Query Inspector, network, datasource, and browser.
- **Reliability:** preserve spikes, error denominators, p95 semantics, accurate units, and drilldown paths.

**Key Takeaway:** **reducing points, rows, and response size is only a good optimization when operational answers stay accurate**. Trim data as close to the source as sensible without hiding critical events; measure actual gains and keep paths open to raw metrics/logs/traces whenever investigations demand deeper detail.
