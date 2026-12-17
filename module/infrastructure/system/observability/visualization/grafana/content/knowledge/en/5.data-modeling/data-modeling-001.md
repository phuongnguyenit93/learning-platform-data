# Data frames as the bridge between queries and visualization

A PromQL query can return multiple time series, a LogQL query can return log lines, and Tempo can return a trace structure with many spans. However, Grafana panels still need a common way to **receive, identify, and process data** before rendering. In Grafana, the **data frame** is the key intermediate data model for solving that problem.

This lesson belongs to the **Data Modeling** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module: designing dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Understanding data frames helps learners use **Explore, panels, variables, transformations, field options, signal linking, permissions, and provisioning** purposefully when analyzing system incidents.

By the end of the lesson, learners should be able to:

1. Distinguish between raw data at the backend, **query results**, **data frames**, and **visuals on a panel**.
2. Read the concepts of *frame, field, value, type, labels, metadata, configuration* and know what shape data needs to have for display.
3. Explain why the same query result can be represented as Time series, Stat, or Table with different meanings.
4. Choose appropriate transformations, avoiding mismatched joins or interpreting *No data* as zero.
5. Use **Explore, Query inspector, and Inspect → Data** to find which layer caused a data issue.

## 1. Why does Grafana need an intermediate data model?

Consider an on-call operations dashboard displaying:

- Requests/second and p95 latency from **Prometheus**.
- Log lines containing `timeout` from **Loki**.
- Spans of a failed request from **Tempo**.

Each backend has its own query language and response format. Prometheus has instant vectors, range vectors, and sample data with timestamps; Loki has streams, labels, log lines, or statistical results; Tempo has traces, spans, and attributes. If every panel had to understand every API detail of each backend directly, developing and reusing visualizations would be very difficult.

Grafana uses **data source plugins** to convert the results they support into a unified data model for shared features. **Data frames** act as the data interface between the querying layer and many parts of the display system.

```mermaid
flowchart LR
    U["User selects time range, variables"] --> Q["Panel queries"]
    Q --> DS["Data source plugin"]
    P[("Prometheus")] --> DS
    L[("Loki")] --> DS
    T[("Tempo")] --> DS
    DS --> F["Data frames: fields, values, labels, metadata"]
    F --> X["Transformations (if any)"]
    X --> V["Visualization + field options"]
    V --> UI["Time series / Stat / Table / Logs / Trace"]
    UI --> U
```

The diagram shows the common **logical flow**; actual execution may vary by plugin, query mode, and panel type. Some data sources process results on the server side, while some operations happen in the frontend; trace results may go through specialized structures/renderers. The core point is that **panels receive structured data rather than querying and directly interpreting every backend storage format themselves**.

It is important to distinguish:

| Layer | Responsibility | Example |
|---|---|---|
| **Signal origin** | Application/exporter/SDK produces metrics, logs, spans | Counter `http_requests_total` increments when receiving a request |
| **Backend** | Receives/stores signals, executes queries in its dedicated language | Prometheus computes `rate()` and `sum by()` |
| **Data source/plugin** | Sends queries with context and transforms results for Grafana | Converts time samples into Time and Value fields |
| **Data frame** | Represents a typed dataset with metadata | A time field, a numeric field, and series labels |
| **Transformation** | Transforms returned data for display needs | Rename fields, join by time, Reduce |
| **Visualization** | Decides how fields are read and drawn | Time series puts Time on the X-axis, Value on the Y-axis |

**Data frames do not replace the job of the query.** If an error rate needs to be calculated accurately from a counter, statistically meaningful calculations should still be performed with appropriate PromQL/LogQL at the backend when feasible. Data frames primarily make results easier to handle and display in Grafana.

## 2. What is a data frame?

You can think of a **data frame** as a table whose **columns have declared data types**. In Grafana, each column is called a **field**; the values in a field form an array ordered by row.

Example result of requests/second for the `checkout` service:

| Time (UTC) | Value |
|---|---:|
| 10:00:00 | 24.0 |
| 10:01:00 | 28.5 |
| 10:02:00 | 26.2 |

The data frame above has:

- One `Time` **field** of type time.
- One `Value` **field** of type number.
- Three rows of data, with three values in each field.
- Possible **labels** such as `service=checkout` attached to the numeric field rather than created as a `service` column.

### 2.1. Components to read

| Component | Role | Example |
|---|---|---|
| **Frame** | A collection of fields representing a logical dataset | Frame containing Time and request rate |
| **Field name** | Technical/initial display name of a field | `Time`, `Value`, `status` |
| **Field type** | Data type so Grafana knows what it can do with values | `time`, `number`, `string`, `boolean` |
| **Field values** | Array of values for the field, corresponding to each row | `[24, 28.5, 26.2]` |
| **Field labels** | Metadata identifying the series/field | `service="checkout"`, `instance="a"` |
| **Field config** | Display hints/options such as unit, thresholds, name, mappings | Unit `req/s`, threshold |
| **Frame metadata** | Additional info from the plugin/query result | Topic/status/result type info depending on source |
| **Ref ID** | Reference label of the query in the panel | Query `A`, `B` |

Within the same frame, fields must have **the same number of values aligned by row**. Missing values may be represented by `null`, depending on the data and frame type. A single query or panel **can return multiple frames**, not just a single table.

Common field types include number, string, boolean, time, and additional types for specialized data. Not every visualization understands every field type; a panel may require a time field or a numeric field to render a chart.

### 2.2. Conceptual JSON representation

This is an **illustrative representation of logical structure**, not the exact JSON contract to send to the Grafana API:

```json
{
  "name": "checkout_request_rate",
  "fields": [
    {
      "name": "Time",
      "type": "time",
      "values": [
        "2026-12-08T10:00:00Z",
        "2026-12-08T10:01:00Z",
        "2026-12-08T10:02:00Z"
      ]
    },
    {
      "name": "Value",
      "type": "number",
      "labels": {
        "service": "checkout"
      },
      "values": [24.0, 28.5, 26.2]
    }
  ]
}
```

From the example we can see: **series display names** can come from the field name, labels, or panel display name configuration. Even though a Table can turn `service` into a column after a transformation, in the initial model `service` is just **metadata attached to the Value field**, not a standalone field by default.

### 2.3. Common misconceptions

- **Frame ≠ panel:** a single panel can receive multiple frames from one or more queries.
- **Field ≠ label:** a field is a typed array of values; a label describes a field/series and is used for identification.
- **Raw value ≠ display value:** `0.125` can be displayed as `12.5%` if the query/field option has 0–1 ratio semantics and an appropriate unit; choosing the wrong unit easily leads to misunderstanding.
- **Changing display name ≠ changing data in Prometheus:** display name changes how users read the panel; it does not write back to the backend.
- **Multiple frames ≠ multiple data sources:** a single Prometheus query can produce multiple frames for multiple series; a single panel can also combine queries from multiple sources.

## 3. From Prometheus range queries to frames for Time series

Suppose Prometheus has a counter `http_server_requests_total` with labels `service` and `status`. The user wants to view requests/second by two services, `checkout` and `payment`.

An illustrative PromQL query:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

When the query runs in Grafana, Grafana replaces the `$__rate_interval` macro with an appropriate time interval. After Prometheus computes `rate()` and aggregates by `service`, the query can return series like:

| Time (UTC) | checkout (req/s) | payment (req/s) |
|---|---:|---:|
| 10:00 | 24.0 | 18.0 |
| 10:01 | 28.5 | 19.2 |
| 10:02 | 26.2 | 20.1 |

This table is a **human-readable illustrative form**; the plugin is not required to return a single frame with three fields. Depending on format and plugin, Grafana may receive one frame per series, for example:

- Frame A: `Time` field; numeric `Value` field with labels `service=checkout`.
- Frame B: `Time` field; numeric `Value` field with labels `service=payment`.

The Time series visualization uses the time field and numeric fields to plot the corresponding two lines. The legend can use the `service` label to name the lines.

### 3.1. Why is keeping labels important?

If you write:

```promql
sum(
  rate(
    http_server_requests_total{
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

the query aggregates all series into **one** total value per timestamp; the `service` label can no longer be used to distinguish lines after `sum()`. At that point, the data frame cannot automatically know how to split `checkout` and `payment` back out from the combined sum.

**Principle:** decide the level of analysis by keeping or dropping labels **in the query** first, and only then format fields in Grafana.

### 3.2. How do instant queries and range queries differ?

- **Range queries** compute values at multiple timestamps across a range and are suitable for trend charts.
- **Instant queries** evaluate the expression at a single point in time; suitable for cases needing a current value, though how the panel further processes it still depends on query type and visualization.
- **Stat panels** can receive a time series and choose a reduction such as *Last*, *Last not null*, *Mean*, or *Max* to extract a single summary number. The Stat value differs by reduction even from the same source frame.

For example, the series `[24.0, 28.5, 26.2]` has a last value of **26.2 req/s** and a three-point mean of **26.23 req/s** (rounded to two decimal places). You must state clearly which reduction Stat uses; you cannot call the average of three samples “current traffic” if users need the latest value.

## 4. Long, wide, and multi-frame formats

A time series result can be represented in multiple ways. Understanding the difference helps choose the right transformation and avoid erroneous joins.

### 4.1. Wide format

Each series is typically a numeric column sharing a time axis:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 24.0 | 18.0 |
| 10:01 | 28.5 | 19.2 |
| 10:02 | 26.2 | 20.1 |

With this format, Time series can plot each numeric field as a line. If two series are sampled at non-matching timestamps, alignment may produce `null` in missing cells.

### 4.2. Long format

Instead of each service being a column, each row carries the service identity:

| Time | service | request_rate |
|---|---|---:|
| 10:00 | checkout | 24.0 |
| 10:00 | payment | 18.0 |
| 10:01 | checkout | 28.5 |
| 10:01 | payment | 19.2 |

Long format works well for Tables and certain grouping/transformation operations. If a visualization needs multiple series, supported data conversion/partitioning or pivoting mechanisms can be used to split series by service.

### 4.3. Multiple independent frames

A query can return:

- Frame `checkout`: Time and Value.
- Frame `payment`: Time and Value.

This does not mean the two frames must be manually joined before plotting. Many visualizations support multiple series/frames directly. Only use **Join by field, Merge, Labels to fields**, or similar transformations when you have a specific purpose, because joining on the wrong key alters the row set and introduces missing values.

### 4.4. When do you need to convert formats?

| Purpose | Commonly useful format | Note |
|---|---|---|
| View multi-series trends | Time + numeric fields; possibly multiple frames | Need labels/legend to distinguish |
| Comparison table per service | One row per service, metrics in columns | Need consistent join key by service |
| Stat per service | One reduced value per series | Choose appropriate reduction |
| Event/log table | Time + content + attributes/labels | Content is not a numeric series for direct plotting |
| Calculations between two queries | Compatible service key, time, and unit | Avoid arbitrarily joining two series with different timestamps |

Wide, long, or multiple frames are **ways of representing results**; they do not by themselves determine the correctness of backend calculations.

## 5. How do logs and traces flow through the data model?

Data frames are especially useful because dashboards can also display non-metric data. However, you should not force every signal into a two-column Time–Value table.

### 5.1. Loki: log lines vs. log count series

Log query:

```logql
{service_name="checkout"} |= "timeout"
```

Results for the Logs visualization can include timestamps, log content, labels, and related metadata. Illustration:

| Time (UTC) | Line | service_name | level |
|---|---|---|---|
| 10:01:10 | `payment gateway timeout` | checkout | error |
| 10:01:13 | `retry attempt timed out` | checkout | warn |

This is an **explanatory table**; it does not claim the Loki plugin always creates `service_name` and `level` columns as shown—they may be labels or fields parsed from log content that only become fields after appropriate operations.

If you want to plot **error log count over time**, you need a LogQL metric query, for example:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

This expression counts matching lines in each **5-minute** window, by service. It produces a numeric time series; it is **not** requests/second and is not the same as the original list of log lines. If you need logs/second, you can use LogQL `rate()` instead of `count_over_time()` and label the unit accurately.

Data frames help panels read typed results, but **the semantics of counting lines vs. displaying logs is decided by the query**.

### 5.2. Tempo: traces have a specialized structure

A trace consists of spans in parent–child relationships, start times, durations, operation names, services, and attributes. Example:

```text
Trace: 9b08a82b7b754b1dbdd0c19ff1d04af2
checkout POST /pay       0 ms ───────────────────── 480 ms
  inventory reserve     20 ms ─── 75 ms
  payment authorize    100 ms ─────────────── 430 ms
    database query     160 ms ─── 210 ms
```

Grafana has a dedicated trace viewer to preserve **span structure and relationships**. Some result data may pass through specialized frames, frame types, or plugin metadata; **do not assume** every trace query can always be used as a two-field `Time` and `Value` Time series.

If you want a Time series showing request duration or span counts over time, you typically need appropriate **metrics** (e.g., span metrics generated from a tracing pipeline) or a data source/expression returning numeric series. Having a Tempo data source does not automatically turn every trace into metrics.

### 5.3. Signal linking and the role of labels/fields

Suppose Prometheus uses label `service="checkout"`, Loki uses `service_name="checkout"`, and traces use resource attribute `service.name="checkout"`. These are **three different naming conventions**.

To open logs and traces from a metrics panel, appropriate links are needed:

- **Dashboard variables and data links:** pass the exact service, environment, and time range values to the target panel/Explore view.
- **Loki derived fields:** extract `trace_id` from logs to open the specific trace in Tempo.
- **Tempo trace-to-logs/trace-to-metrics:** map service name and relevant fields to Loki/Prometheus labels.
- **Exemplars (if available):** some metric points carry a trace ID that can link directly to a trace.

Data frames help Grafana recognize fields and labels to present/configure links, but they **do not automatically infer** the relationship between `service` and `service_name`, nor do they generate trace IDs if the application has not emitted them.

## 6. Transformations: changing data frames after querying

A **Transformation** is a step where Grafana processes returned data to suit a visualization. Its typical logical position is:

```text
Backend query
  → Result via data source plugin
  → One or more data frames
  → Transformations (in configured order)
  → Field options / visualization
  → Panel seen by the user
```

Transformation order can affect the result. If an earlier transformation removes a field, a later transformation can no longer use that field. Panel transformations generally process **already returned data** and do not modify metric samples, logs, or spans stored in the backend.

### 6.1. Common transformations

| Transformation | Purpose | When to apply |
|---|---|---|
| **Organize fields by name** | Rename, hide, reorder fields | Tables with hard-to-read or redundant columns |
| **Filter fields by name** | Keep/drop fields by name | Keep only needed Time and Value fields |
| **Labels to fields** | Convert series labels into fields/columns for use in tables or joins | Expose a service column from labels |
| **Join by field** | Join frames on a common key | Combine traffic and error rate for the same service |
| **Merge series/tables** | Combine frames with compatible fields/keys | Combine results for a Table |
| **Reduce** | Collapse a series into one or a few statistical values | Create Stat panels, per-service summary tables |
| **Add field from calculation** | Create a computed field from existing fields | Compute a ratio from error count and total requests |
| **Convert field type** | Convert field type if data permits | Convert parsed numeric strings to numbers |
| **Partition by values** | Split a table into series based on a grouping field's values | Split each service from long format |

Exact names and options may vary across Grafana versions. Not every transformation suits every result set or supports multiple frames the same way; check the **preview and result after each step** before continuing.

### 6.2. Example: joining traffic and error rate into a per-service table

Suppose two queries are computed in Prometheus:

**Query A — requests/second by service**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

**Query B — 5xx requests/second by service**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service=~"checkout|payment",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

If you want a Table for a single point in time, you can configure instant queries, then use appropriate transformations to turn labels into a `service` column, rename numeric fields, and **join by the `service` key**:

| service | traffic (req/s) | errors (req/s) |
|---|---:|---:|
| checkout | 24.0 | 1.2 |
| payment | 18.0 | 0.2 |

Then you can create a computed field `error_ratio_percent = 100 × errors / traffic`, with illustrative data:

| service | traffic (req/s) | errors (req/s) | error_ratio_percent |
|---|---:|---:|---:|
| checkout | 24.0 | 1.2 | 5.00 |
| payment | 18.0 | 0.2 | 1.11 |

**Conditions for a meaningful join:** both queries use the same label scope, evaluation timestamp, `rate()` window, and filter conditions; error values must be a subset of total requests. Behavior must be defined when traffic is 0 or a series is absent. Unmatched rows must not be treated as 0 by default.

For a ratio that needs to be computed accurately under Prometheus semantics, it is usually **better to calculate it directly in PromQL** rather than joining and dividing in the panel:

```promql
100 *
sum by (service) (
  rate(http_server_requests_total{
    service=~"checkout|payment",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_server_requests_total{
    service=~"checkout|payment"
  }[$__rate_interval])
)
```

This lets Prometheus handle division with label-based vector matching. You still need to check cases with missing denominators, absent series, or zero traffic; the expression may return no valid value and **No data is not 0%**.

### 6.3. Example: Reduce turns a series into a single number

A frame contains:

| Time | checkout request rate |
|---|---:|
| 10:00 | 24.0 |
| 10:01 | 28.5 |
| 10:02 | 26.2 |

If you choose **Last**, Stat can be `26.2 req/s`. If you choose **Max**, it is `28.5 req/s`. If you choose **Mean** over the three points, it is approximately `26.23 req/s`. All three numbers can be correct for their reductions, yet they **answer three different questions**.

If there is a `null` at the last point, *Last* and *Last not null* can produce different results. Confirm the reduction and null handling so missing data is not masked.

## 7. From data frame to how a panel selects fields

The panel decides **which fields are read and how they are rendered**. That is why a query succeeding is not enough to guarantee the panel displays correctly.

| Visualization | Required/preferred data | Notes when choosing |
|---|---|---|
| **Time series** | Time field and one or more numeric fields | X-axis from time, Y-axis from number; multiple series can use labels |
| **Stat** | A summary number or reduction on a numeric field | Specify Last/Mean/Max and unit |
| **Gauge** | A numeric value with meaningful min/max range | Set thresholds and bounds matching the quantity |
| **Bar chart** | Category field and appropriate numeric field | Do not arbitrarily coerce timestamps into categories |
| **Table** | Multiple field types; typed columns and rows | Good for inspecting data, label columns, and join results |
| **Logs** | Log data with properly formatted timestamp and content | Check query type and log fields from Loki |
| **Trace** | Trace/span structure supported by the panel | Do not use in place of regular numeric Time series |

### 7.1. Field options do not necessarily change query values

Configuring **Standard options, Overrides, Value mappings, Thresholds, Display name, Unit** affects how a field is displayed. For example:

- A query returns `0.245` seconds; setting the appropriate time unit allows Grafana to display `245 ms`.
- A query returns `0.052` on a 0–1 scale; to show `5.2%`, choose the unit matching the 0–1 ratio, or scale the query to 0–100 and choose the corresponding percent unit.
- A query returns `5000` bytes; field options can display it in appropriate KB/KiB units.
- Thresholds change colors when crossed; **red color does not automatically create an alert rule**.

Panel configuration is only correct when you know the exact **unit before display**. A wrong unit can cause on-call responders to misjudge an incident dramatically even when the query returns valid results.

### 7.2. One field can carry many display attributes

Imagine a `Value` field with labels `service=checkout` and `environment=production`. You can set a display name from labels, unit `req/s`, threshold colors, and a data link to open `checkout` logs.

These attributes help users understand and navigate, but they do not alter the labels ingested in Prometheus or automatically add missing labels to Loki.

## 8. Data errors easily mistaken for chart bugs

### 8.1. No data, null values, and zero

| State | Possible meaning | How to handle |
|---|---|---|
| **No matching frame/series** | Query found no metrics, logs, or traces in the requested scope | Check query, labels, time range, ingestion |
| **Frame contains `null`** | A value at a row/timestamp does not exist or is undefined | Analyze missing source, join behavior, and null display policy |
| **Value equals `0`** | System actually returned 0 per query definition | Verify whether this is a valid 0 or a replacement for missing data |
| **Query error** | Syntax, permission, backend, or timeout error | Read error/query inspector, fix connection or expression |
| **NaN/Inf or undefined division** | Calculation did not produce a finite value, often when denominator is 0 | Define handling policy and interpretation in query/panel |

For example: `error_ratio = errors / requests` is undefined when `requests = 0`. If *No data* is automatically replaced with 0%, the dashboard might claim the service is healthy right when traffic can no longer be observed.

### 8.2. Misaligned timestamps when joining

Frame A has points at `10:00:00` and `10:00:15`; frame B has points at `10:00:05` and `10:00:20`. If joined **strictly on Time**, points may not match even though both reflect the same period.

Decide based on semantics:

- Align queries to matching time steps and evaluation windows.
- Compute ratios or combinations in the backend if the query language supports it.
- Only resample or fill when you understand the meaning of interpolation.
- Do not automatically replace missing points with 0 and call it real measured data.

### 8.3. Losing labels during aggregation

Using `sum()` without `by (service)` can lose the ability to distinguish individual services. After the query, even if a transformation converts labels to columns, it cannot recover service identities that were already aggregated away.

### 8.4. Cardinality and oversized data

A query with labels `pod`, `instance`, `endpoint`, `user_id`, or `request_id` having too many values can generate thousands of series/frames. This increases data transferred, transformation processing, legend clutter, and slows down panels.

Ways to reduce load:

1. Apply clear query filters by service, environment, and time range.
2. Choose aggregations that keep **only labels that serve decisions**.
3. Keep time range and resolution reasonable.
4. Avoid joining too many frames with inconsistent labels or timestamps.
5. Consider recording rules or suitable backend summary tables for heavy queries.

Do not use transformations to “patch” a query returning excessive data if you can narrow the data at the backend.

## 9. Inspecting data frames with Grafana Explore and Inspect

When a chart is wrong, find the first point where the data became incorrect. Suggested workflow:

### Step 1 — Check source results in Explore

Open **Explore**, select the right data source, and run a simple query:

```promql
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

Pick a time range known to contain data. If the metric in your environment has a different name, substitute the real name. Use Table or an appropriate view mode to confirm labels and values computed by Prometheus.

If Explore returns no results, do not rush to tweak panel transformations: verify the metric/label/time range, backend, and access permissions first.

### Step 2 — Check the panel's Query inspector

From the dashboard panel, open **Inspect → Query** or **Query inspector** depending on the Grafana version. Check:

- Selected data source and query Ref ID.
- The query **after variables/macros are interpolated**, if shown by the tool.
- Start/end times, interval, max data points, or relevant parameters.
- Execution time, errors, and response data when available.

If the panel's query differs from Explore, it may be due to variables, query format, instant/range, time range, or panel-specific settings. The exact same PromQL with **a different time range or sampling step** can also produce different data.

### Step 3 — Inspect → Data

In many Grafana versions, **Inspect → Data** displays panel data in table form, often with an option to view data with or without transformations applied depending on UI/version.

Focus on:

- **Which fields are present?** Is there Time? Is there a numeric Value?
- **How many frames/series are there?** Are labels preserved?
- **Are values null?** Were points lost during a join?
- **Did field names change after transformations?** Was any field filtered out mistakenly?
- **Are data frames using the right time and unit?**

If the data table is correct but Time series does not show, check field types, visualization, axis/field options, or series-hiding settings. If the table after transformations is already wrong, fix it directly at the transformation that introduced the discrepancy.

### Step 4 — Disable transformations one by one to isolate

Suppose a panel has this pipeline:

```text
Query A, B
   → Labels to fields
   → Join by field
   → Organize fields
   → Add field from calculation
   → Table
```

If the Table is missing rows, check which key and join type **Join by field** is using; if columns are missing, check **Organize/Filter fields**; if the ratio is wrong, check **Add field from calculation** and the denominator.

Do not change multiple transformations at once, or you will not know which operation broke the data.

## 10. Hands-on lab: from query to three display types

**Prerequisites:** Grafana and a Prometheus data source with a request counter metric carrying a `service` label. Can be extended with Loki/Tempo if the test environment already ingests logs/traces.

### Part A — Create frames from metrics

1. In Explore, select Prometheus and verify whether `http_server_requests_total` exists. If not, find an equivalent counter and substitute its name in the examples.
2. Run PromQL with `sum by (service)` over a time range containing data.
3. Switch between Time series and Table views if available to identify the time field, value field, and series labels.
4. Note any two services that appear. If only one appears, adjust filters or use available lab data.
5. Compare the query result with a dashboard Time series panel using **the exact same data source, time range, and query**.

### Part B — Experiment with visualizations and reductions

1. Switch the panel from **Time series** to **Stat**.
2. Select *Last not null*, *Mean*, and *Max* in turn.
3. Record the three values and describe the question each value answers.
4. Set an appropriate unit such as requests/second matching the query definition.
5. Switch to **Table**, and check whether the `service` field is in labels or has become a field after transformation.

### Part C — Transform and detect data loss

1. With at least two series, use an appropriate transformation to convert labels into columns or join into a per-service table.
2. Add an Organize fields transformation to name columns clearly.
3. Check the data **before and after** transformations in Inspect → Data.
4. Try removing `by (service)` from the query and note the change: series are combined into a total.
5. Revert the query to keep labels, then intentionally pick a time range with no data. Distinguish *No data* from a zero denominator.

### Part D — Extend to logs and traces

If Loki has logs, run:

```logql
{service_name="checkout"} |= "error"
```

Observe the difference between **log lines with timestamps/content** and a numeric metric series chart. To create a numeric series from logs, switch to a LogQL metric query such as `count_over_time()` and compare the data shape.

If Tempo has a valid trace ID, open the trace in Explore and inspect span relationships. Explain why a trace waterfall is **different** from a numeric Time series and why plotting aggregated latency requires numeric data or an appropriate query.

### Self-verification table

| Criterion to demonstrate | Passed when |
|---|---|
| Understand frame structure | Can point out fields, types, values, and labels of at least one series |
| Understand query vs. visualization | Same query can show as Time series/Stat and explain reduction differences |
| Understand labels | Know why `sum by(service)` preserves multiple series while `sum()` can collapse into one |
| Understand transformations | Identify how results change after a transformation and verify via Inspect → Data |
| Understand missing data | Distinguish 0, null, No data, and query errors in a test scenario |
| Understand multiple signals | Explain that log lines, log counts, and trace spans are three distinct result shapes |

## 11. Self-check questions

1. Where does a data frame sit between a query and a visualization?
2. Does a panel receiving three Prometheus series necessarily receive exactly three frames? Why?
3. How does a `service=checkout` label in field metadata differ from a field named `service` in a table?
4. When viewing requests/second per service, why is `sum by (service)` more useful than `sum()`?
5. When switching Time series to Stat, what determines whether the last, mean, or maximum value is shown?
6. Why is a log line with a timestamp not necessarily a numeric data point for a Time series?
7. When joining two results by timestamp, what should you check before trusting the joined table?
8. If Explore returns correct data but the panel is wrong, which tools help inspect the query and data after transformations?
9. If a panel displays 0 at a timestamp where the backend returned no sample, what issue should be investigated?
10. Do data frames automatically map Prometheus's `service` label to Loki's `service_name`?

## Key takeaways

**A data frame is the structured bridge between query results and how Grafana processes/displays data.** A frame consists of **typed fields**, arrays of **values**, and optional **labels, config, and metadata**; a single query or panel can produce **multiple frames**. The query defines metric semantics, transformations change the data shape, and the visualization and field options control how the user sees it.

When a dashboard has an issue, trace the exact chain **backend → query → data frames → transformations → panel**. Understanding each layer helps build accurate, verifiable Grafana dashboards that are effective when investigating from metrics to logs and traces.
