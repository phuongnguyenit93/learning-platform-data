# Wide and long time series formats

## 1. Why does data shape affect dashboards?

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners use Grafana to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; and from there design panels, variables, transformations, and incident-investigation links. In the **Data Modeling** chapter, an essential skill is recognizing whether a **time series is represented in long format or wide format**. Both representations can contain the same measurement information, yet lead to different querying, transformation, and series-labeling approaches.

For example, a service has two components, `api` and `worker`. Every minute we compute **average** processing latency in milliseconds. An engineer wants to plot two lines on the same panel and see which component is slower. In long data, each row records *timestamp, component, value*. In wide data, each row records *timestamp and one column per component*. Both can produce two lines on a dashboard, provided we preserve the exact meaning of timestamps, aggregations, and series.

After this lesson, you will be able to:

- Identify **time field**, **value field**, and **dimension/label** in Grafana data frames and distinguish them from source table column names.
- Convert accurately between long, wide, and multi-frame models; detect data loss caused by **duplicate timestamps**, `null` values, and time-alignment errors.
- Write sample SQL queries returning long/wide output, while understanding why Prometheus can return multiple labeled series without SQL pivoting.
- Use **Explore**, **Table/Time series** panels, and transformations such as **Prepare time series** to inspect data before creating dashboards.
- Choose the structure suited to series count, maintainability, and operational question type.

**Note:** tab and transformation names may vary by Grafana version or datasource plugin; prefer checking the final output in Explore/Inspect rather than guessing structure from panel visuals.

## 2. Two ways to represent the same dataset

Suppose the system returns average latency of two components over three consecutive minutes. These are **illustrative numbers**, not measurements from an existing backend. We use the same timezone and exact per-minute boundaries.

### 2.1. Long format

| time | service | value_ms |
| --- | --- | ---: |
| 10:00 | api | 120 |
| 10:00 | worker | 200 |
| 10:01 | api | 135 |
| 10:02 | api | 150 |
| 10:02 | worker | 245 |

One row represents **one value of one series at one timestamp**. `service` is the series identifier field; the pair `(time, service)` identifies the observation point, and `value_ms` is the measurement. In the example above, there is no `worker` row at 10:01. That means **no sample/no data exists for that timestamp**; there is no basis to say latency was 0.

Other string/dimension fields such as `environment`, `region`, and `route` may appear, but understand that they create distinct label combinations. Long format is often convenient for aggregated event tables or SQL queries grouped by dimension.

### 2.2. Wide format

| time | api_ms | worker_ms |
| --- | ---: | ---: |
| 10:00 | 120 | 200 |
| 10:01 | 135 | NULL |
| 10:02 | 150 | 245 |

Each row corresponds to **one shared timestamp**; each value column is a different series. `NULL` at 10:01 means **missing value** for `worker`, not 0. In Grafana, each numeric field can become a line when using the **Time series** visualization.

Both tables convey the same five data points; the wide table merely makes missing-value positions more explicit. You do not need to store the source table in wide format to plot a wide chart: transformation can happen in SQL, the datasource plugin, or Grafana's DataFrame/transformations layer.

### 2.3. Shape conversion diagram

```mermaid
flowchart LR
    A["Long: time | service | value_ms"] -->|Pivot by service| B["Wide: time | api_ms | worker_ms"]
    B -->|Unpivot value columns| A
    A -->|Group each service into a frame| C["Multi-frame: api frame + worker frame"]
    C -->|Align by time| B
```

**Be careful:** “pivoting” only rearranges layout after clearly determining **which value represents a given timestamp and series**. It is not an operation that automatically computes mean, p95, or `rate`. If source data has multiple points for the same key pair, you must decide on the business-accurate aggregation before pivoting.

## 3. Grafana DataFrame: typed data, not just a table

Grafana exchanges data between datasources and visualizations using **data frames**: each frame is a collection of **fields** with data types, values, and metadata; within a frame, fields generally share the same row count. The following concepts help read data correctly:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Time field** | Timestamp of an observation; requires a valid time type | `time = 10:02` |
| **Numeric/value field** | Value used for plotting or computation | `value_ms = 150` |
| **String/dimension field** | Groups rows in long format | `service = api` |
| **Field labels** | Metadata identifying a series on a field; may be created from dimensions during reshaping | `service=api, environment=prod` |
| **Field name/display name** | Display name of a series or column, configurable in the panel | `api_ms` or `Latency · api` |
| **Frame** | A unit of data containing multiple fields; a response may hold multiple frames | Frame `api` and frame `worker` |

**Long/wide** data shape refers to **frame/time series shape**, not SQL table naming. A database table structured as “long” can still be queried to return wide results; conversely, a single datasource can return multiple frames.

There is also **multi-frame time series**: each series sits in its own frame with its own time/value fields. Two series then **do not necessarily share identical timestamps**, suiting data sampled at different frequencies. This differs from wide: wide must share a single time axis for value columns in the same frame.

### 3.1. Do not equate “field label” with a text column

In long-format SQL, `service` is a string column whose value changes across rows. When normalized into series, Grafana may represent `service=api` as a **label** on the value field. In Prometheus, the `service` label is already part of series identity; the Prometheus plugin can attach it directly to field labels from the start. Dashboard designers should inspect **Inspect → Data** and actual series names/labels instead of assuming every datasource exposes a visible `service` column.

Some SQL plugins recognize a special column named `metric` by convention in Time series mode. For modern data, prefer clearly defined labels/dimensions and inspect results rather than relying on `metric` column behavior across all plugins.

## 4. When to use long vs. wide?

| Criterion | Long | Wide | Multi-frame |
| --- | --- | --- | --- |
| Layout | `time, dimension, value` across rows | One shared `time`, multiple numeric columns | One frame containing one series |
| Adding a service/route | New dimension values appear | Usually requires adding a field/column | Adds a frame/series |
| Timestamps across series | Can repeat across rows | Must align on shared time axis | Each series has its own time axis |
| Sparse data | Omits rows without samples | Uses `null` for missing cells | Series has no sample at missing timestamps |
| SQL query grouped by service | Natural and easy to scale | Requires pivoting/columnizing services | Datasource may return separate frames |
| Use for Time series | May need plugin/Grafana conversion to series | Directly usable if time + numeric fields are valid | Directly usable across separate frames |
| Very large/dynamic service count | Easy to return rows, still risks too many series | Can create excessive columns | Can create excessive frames |
| Summary tables with many dimensions | Suits grouping/filtering by dimensions | Easy comparison of a fixed set of series | Often fits when each series needs independent timestamps |

**Choose based on display goal and data source:** for two or three stable metrics compared side by side, wide is often easy to read; when service count varies by query, long is cleaner in SQL and converted to series in Grafana; with Prometheus, keep labels to distinguish series without forcing SQL column pivots.

More numeric fields are not always better. A panel with 100 routes can be unreadable and resource-intensive whether represented as long or wide.

## 5. SQL queries producing long-format data

Suppose PostgreSQL has an **illustrative** table `request_measurements` with columns:

| Column | Suggested type | Meaning |
| --- | --- | --- |
| `recorded_at` | `timestamptz` | Time the request was observed |
| `service` | `text` | Processing component |
| `duration_ms` | `double precision` | Request processing duration in ms |

To compute **average latency per minute and per service**, returning long-format results within Grafana's selected range:

```sql
-- PostgreSQL; assumes datasource supports the $__timeFilter macro.
SELECT
  date_trunc('minute', recorded_at) AS "time",
  service,
  AVG(duration_ms)::double precision AS "value_ms"
FROM request_measurements
WHERE $__timeFilter(recorded_at)
  AND service IN ('api', 'worker')
GROUP BY 1, 2
ORDER BY 1 ASC, 2 ASC;
```

Results have multiple rows sharing the same `time` because services share minute timestamps. **Sorting by ascending time** is crucial for SQL time series datasources and long-to-wide conversion. Select **Format = Time series** in the SQL editor if required by the plugin and inspect data in Explore/Inspect.

In the query above, `AVG` is the chosen aggregation: each `(minute, service)` pair yields one row. If a service has thousands of requests per minute, this is their **average duration**, **not p95**. The panel name should accurately reflect meaning and unit, e.g., `Average request duration (ms)`.

**Time note:** `date_trunc('minute', recorded_at)` in PostgreSQL uses timezone handling matching data type and session; verify Grafana's display timezone, the data's timezone, and bucket boundaries. Timestamps in the datasource must be interpreted consistently; do not assign a timezone merely by changing a panel label.

## 6. SQL queries pivoting into wide format

If there are only two fixed services, PostgreSQL SQL can return one column per series:

```sql
WITH minute_service AS (
  SELECT
    date_trunc('minute', recorded_at) AS "time",
    service,
    AVG(duration_ms)::double precision AS avg_duration_ms
  FROM request_measurements
  WHERE $__timeFilter(recorded_at)
    AND service IN ('api', 'worker')
  GROUP BY 1, 2
)
SELECT
  "time",
  MAX(avg_duration_ms) FILTER (WHERE service = 'api') AS "api_ms",
  MAX(avg_duration_ms) FILTER (WHERE service = 'worker') AS "worker_ms"
FROM minute_service
GROUP BY "time"
ORDER BY "time" ASC;
```

Here, the `minute_service` CTE guarantees **at most one value per `(time, service)` pair**. `MAX` in the pivot merely extracts that single remaining value; it **does not mean we want the maximum request latency**. Removing the initial aggregation and applying `MAX` directly to raw events would turn it into a different metric.

The advantage of wide SQL is a clear output schema: `time`, `api_ms`, `worker_ms`. The downside is that adding a third service requires editing the SQL or writing complex dynamic pivots. With a large/dynamic set of services, do not turn a dashboard into a query generating hundreds of columns just to plot a few series.

**SQL pivoting is not needed in every situation.** Many Grafana datasources normalize long results into a Time series format suitable for visualization. Pivot in SQL only for a clear reason (fixed schema, source-side computation, processing cost) or when required by the environment's plugin/transformations.

## 7. Converting in Grafana: Prepare time series and other transformations

When a query returns a table not yet shaped as expected by the visualization, check **Explore → Table view** or **Panel editor → Inspect/Data**, then evaluate **Transformations**. Depending on version, the **Prepare time series** transformation can convert between **Wide time series**, **Long time series**, and **Multi-frame time series** formats.

A verification workflow:

1. **Open raw results:** identify which field is `time`, which is numeric, and which is dimension. Do not start by tweaking colors/legends while the query is still wrong.
2. **Verify series keys:** in the sample long format, the expected key is `(time, service)`; each key must have one value after necessary aggregations.
3. **Sort by time:** ensure the SQL query returns ascending time; verify valid timestamp format and timezone.
4. **Choose Prepare time series if available:** test **Wide** for a shared time axis; test **Multi-frame** to inspect each series independently. Observe field names and labels after transformation.
5. **Cross-check results:** 10:01 must have `api=135` and `worker=null/missing`; `worker=0` must not appear if the source never returned that sample.
6. **Check the Time series panel:** the chart must show exactly two series, not ten lines from mismatched labels. Then set unit to milliseconds and a clear legend.

Transformations with other purposes:

| Transformation | Suitable purpose | Common misunderstanding |
| --- | --- | --- |
| **Prepare time series** | Convert among supported time series shapes | Does not fix source data with duplicate timestamps/keys or wrong metrics |
| **Labels to fields** | Expose series labels as fields/columns for analysis/display | Can lead to merge/join steps requiring time alignment checks |
| **Rows to fields** | Convert row values into fields, useful for specific tables/metrics | Not automatically a suitable time series pivot tool for every long dataset |
| **Join by field** | Combine data on keys like time | Wrong join type/mismatched resolution can create nulls or multiply rows |
| **Organize fields** | Rename, reorder, hide fields | Presentation only; does not re-aggregate data |
| **Reduce** | Collapse series into last/mean/max/min or corresponding stats | Drops time axis; no longer point-by-point history |

If a transformation has a different name or is unavailable, use the shape-conversion capabilities of the **datasource query** or appropriate plugin. When real computations like `rate`, histogram quantiles, or error ratios are needed, prefer executing semantically correct math in the backend query before reshaping.

### 7.1. Subtlety: a time series can be multiple frames

In Grafana, two lines on a Time series do not guarantee the data was sent as **one wide table**. A plugin may return **two independent frames** or two labeled fields. Inspect **Inspect → Data** and metadata, especially when combining multiple queries or datasources. Displayed chart shape and underlying frame structure are two separate things to distinguish.

## 8. Labels in Prometheus are not like SQL dimension columns

Prometheus stores time series by **metric name + label set**. For example, two series can be:

```text
http_requests_total{service="api",environment="prod",status="200"}
http_requests_total{service="worker",environment="prod",status="200"}
```

To see requests/second per service, use an illustrative query (assuming the counter and labels exist):

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

The result creates **one series per `service` label value**, semantically equivalent to grouping by `service` in a long table. The Grafana Prometheus datasource returns frames/fields with labels so Time series plots the lines; you **do not need** to turn Prometheus metrics into a wide SQL table.

In the panel, set the legend using actual labels (e.g., `{{service}}` if supported by the datasource's legend configuration) and use variable `$service` to filter. If multi-select is enabled, a regex matcher `service=~"$service"` may fit better than `service="$service"`, depending on variable setup and version.

**Do not equate format with math:** `rate()` computes counter rate and handles resets before `sum by`. p95 latency series from histograms cannot be arbitrarily summed or averaged just because they were placed in a wide column. Perform proper histogram aggregation in Prometheus before displaying.

## 9. Timestamps, resolution, missing values, and data types

Long ↔ wide conversion often fails or introduces errors not because of the “pivot command”, but because the data lacks clear **time and series keys**.

### 9.1. Unsynchronized timestamps

Suppose `api` reports at 10:00:00 and 10:00:15 while `worker` reports at 10:00:05 and 10:00:20. Both series can be valid even without samples at the exact same second. If pivoted by **exact timestamp**, the wide table will have four rows and many `null` cells. To compare by minute, decide on an appropriate **bucket/aggregate** rule before pivoting; do not merely truncate seconds to force samples together.

For metrics over sampling windows, distinguish:

- **Resampling/aggregation:** grouping multiple points into buckets via mean, sum, or last; changes resolution and can change measurement meaning.
- **Alignment/join:** placing series on a shared time axis; does not inherently fabricate values at missing timestamps.
- **Interpolation/connect null values:** drawing lines across gaps (if configured) can mislead readers into thinking measurements existed where no data actually occurred.

### 9.2. Duplicate keys

Here is an **unaggregated** data table:

| time | service | duration_ms |
| --- | --- | ---: |
| 10:00 | api | 100 |
| 10:00 | api | 140 |
| 10:00 | worker | 200 |

Two `api` rows at 10:00 are two observations, not two arbitrary columns. If the goal is **average latency per minute**, you must `AVG` them into 120 before pivoting. If the goal is **request count**, use `COUNT`; for **p95**, compute the quantile from proper data/distribution. Picking `MAX` or “last” just to deduplicate can inadvertently produce a different metric.

### 9.3. `null` is not `0`

| Value | Possible meaning | How to handle |
| --- | --- | --- |
| `0` | Valid zero measurement, e.g., requests/second genuinely zero when observed | Keep as-is if confirmed by measurement |
| `NULL` or missing row | No matching sample at that time; query or pipeline returned no data | Check scrape gaps, time range, labels, retention before deciding to fill |
| `NaN` / `+Inf` | Non-finite calculation result, e.g., division with denominator 0 | Check query semantics and data quality |
| Stale previous value carried forward | Gauge/step or fill/last methods can make charts look continuous | Document fill rules; do not treat as fresh measurement |

During an incident, replacing `null` with `0` can make a dashboard report “no errors” while metric collection has stopped. For panels with fill or **Connect null values**, recognize it as a **display choice**, not proof the system was healthy across the gap.

## 10. Do not turn raw logs and traces into time series simply by reshaping

In a complete observability system:

- **Prometheus/metrics** provide numeric series over time; long/wide/multi-frame are suitable ways to organize and plot them.
- **Loki/logs** usually return log lines with timestamps, messages, and labels; these are **text events**, not automatically a numeric series. To plot log-rate, run an aggregation query counting lines per unit time via LogQL or equivalent.
- **Tempo/traces** contain traces/spans with start, end, duration, attributes, and parent–child links; this is structured distributed data, not a time series table just because each span has a timestamp.

Example counting **log lines** containing `"error"` per second, grouped by `service_name` label (assuming labels and Loki data exist):

```logql
sum by (service_name) (
  rate({service_name=~"api|worker"} |= "error" [5m])
)
```

The result is a numeric time series plottable in Time series per service. Yet it is **log lines per second**, not necessarily failed requests/second: one request can emit multiple logs or none. The query uses a fixed `[5m]` window for illustration; in dashboards, pick a window matching actual log frequency and resolution.

Linking signals does not require forcing logs, traces, and metrics into one wide table. Grafana works better using metric panels to spot anomalies, then **data links/Explore** to jump to logs or specific trace IDs in Tempo. Such links require matching labels/trace IDs, permissions, and configured datasources.

## 11. Cardinality, panel size, and data reliability

Long format makes it easy to add many dimension values, which can generate **very many series** when rendered. Wide turns dimension combinations into **very many columns**; multi-frame creates very many frames. All three consume substantial resources when combinations grow large.

For instance, with 20 services, 5 regions, 6 status groups, and 100 normalized routes, theoretical combinations equal `20 × 5 × 6 × 100 = 60,000`. Putting 60,000 lines on one panel makes no sense just because the query runs. Filter to key environments/services, keep meaningful top-N, create separate route-detail dashboards, or proactively aggregate along needed dimensions.

Avoid using `request_id`, `trace_id`, `user_id`, or URLs with dynamic IDs as metric labels due to extreme cardinality growth. Those IDs belong in logs/traces and investigation links. Pivoting long → wide on a high-cardinality label still retains column/series bloat; **pivoting does not reduce cardinality**.

**Check query and panel cost:** time range, series count, query interval, refresh rate, and transformation count. Prefer computing accurately in the datasource (PromQL/SQL/LogQL) and reshaping just enough for visualization. Do not fix performance issues by arbitrarily dropping operationally meaningful series.

## 12. Hands-on in Grafana: from long data to two time series lines

This exercise uses the illustrative table from Section 2 or an actual SQL datasource with equivalent columns. Do not create new databases if the environment disallows it; you can practice by **reading sample results** and comparing with Explore queries.

### Step 1: Define expected output

Plot two lines for **Average request duration (ms)** for `api` and `worker`, covering 10:00–10:02. At 10:01, the `worker` series has no sample. Write down expected values as a reference baseline after transformations.

### Step 2: Check the query in Explore

Select the appropriate SQL datasource and run the **long** query from Section 5, replacing table/column names with real ones in your environment. If the datasource requires **Format = Time series**, enable it. Check **Table view** or **Query inspector** if available to identify `time`, `service`, `value_ms`; verify unit (ms), time range, and row count.

If no SQL datasource is available, select Prometheus in Explore and test the PromQL in Section 8 with real metrics/labels, observing multiple series identified by `service`. This is an alternative path to learn series representation and **will not produce the exact illustrative latency numbers**.

### Step 3: Add a Time series panel

Create a practice dashboard or editable copy. Add a **Time series** visualization with the tested query. If the panel detects multiple series automatically, do not force manual reshaping; if it only displays as a table or misidentifies series, check **Prepare time series** and datasource settings. Pick a legend showing service, set title, and set unit `milliseconds (ms)` for latency.

### Step 4: Compare long and wide

Try the **wide** query from Section 6 on the same datasource. Verify each timestamp has one row, field names `api_ms`/`worker_ms` match, and five equivalent measurement points remain. If using transformations, inspect post-transform data for row/field counts and `null` values.

Do not judge solely by two charts “looking similar” zoomed out: inspect **specific samples** and legends, especially at missing-data points.

### Step 5: Test the impact of missing data

Inspect `worker` at 10:01 in Table view/Inspect. Toggle gap-connecting options if offered by the visualization, then turn them off and compare. Document why the rendered line may look continuous even though **the source had no sample** at 10:01. Do not enable auto-fill 0 without a matching measurement requirement.

### Step 6: Save and reload

Save the dashboard in your practice space, reload, and confirm the panel preserves query, unit, two series, and labels. If the dashboard is managed via provisioning, follow the source-config editing workflow or use an editable copy; UI edits may not survive reload.

## 13. Case study: panel shows worker latency dropping to 0 at peak load

Suppose during a checkout incident, the dashboard shows `api` slowing down while `worker` drops to 0 starting at 10:01. Operators initially assume `worker` got faster. Inspecting raw long-format data reveals three `api` rows and two `worker` rows; **there is no worker record at 10:01**. A wide conversion or panel fill value turned the gap into 0 and misled viewers.

Proper response:

1. Open **Inspect/Data** and check `time, service, value` of the raw query; confirm 10:01 has no worker value.
2. Check the collection pipeline: worker instrumentation, scrape jobs, new labels, query filters, tenant, time range, or backend retention.
3. Adjust representation to **preserve missing/null** unless a verified business fill rule exists.
4. Use Loki logs and Tempo traces to see if worker was processing, retrying, or blocked on a dependency during the gap; **do not infer from one missing point that worker stopped**.
5. After fixing the root cause, verify both source data and chart, and add monitoring for missing series if needed.

Another variant: raw data has two rows for `(10:00, api)`, yet the pivot used `MAX` instead of `AVG`, turning 120 into 140. That is a **wrong metric**, not a plotting bug; confirm the latency definition and fix the query aggregation.

## 14. Common mistakes and how to avoid them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating long/wide as different metric types | Changes data meaning when pivoting | Keep measurement definition unchanged and cross-check samples |
| Thinking a Time series panel always gets one wide table | Confusion over datasource fields/labels | Inspect DataFrame, field metadata, and multi-frame output |
| Pivoting without handling duplicate `(time, series)` keys | Dropped points or accidental max/last selection | Apply business-correct aggregation before pivoting |
| Bucketing different timestamps arbitrarily | Misalignment and smoothed-out spikes | Define resolution and aggregation explicitly |
| Filling `null` with `0` unverified | Masks scrape gaps or pipeline failures | Keep missing values, investigate cause |
| Averaging per-instance p95s | Incorrect aggregated quantile | Aggregate histograms properly at backend per metric type |
| Using transformations just to “patch” a bad query | Chart looks plausible while numbers are wrong | Fix query and units first |
| Plotting excessive series from dynamic labels | Slow, unreadable, high cardinality | Filter dimensions sensibly, avoid dynamic IDs |
| Treating log lines as request errors | Double-counting or missing errors | Define denominator properly and measure failures via metrics/SLI |
| Forgetting to check Inspect after conversion | Overlooks field names, metadata, and missing data | Review data per timestamp/series |

## 15. Checklist and self-assessment exercises

Before relying on a time series panel for operational decisions, verify:

- [ ] Does the data have a valid **time field**, numeric values, and clear **series keys**?
- [ ] Do I know whether series are identified by a **string dimension**, **field labels**, or **separate fields/frames**?
- [ ] If converting long to wide, does each `(time, series)` have **at most one value** after aggregation?
- [ ] Have I checked **offset timestamps**, timezones, resolution, `null`, and `0` values?
- [ ] Does the query use the right metric definition (mean, sum, rate, p95...) before reshaping?
- [ ] Do legends and units distinguish series without reading query code?
- [ ] Did I inspect **Explore/Inspect Data** instead of just glancing at the graph?
- [ ] Are series count, refresh rate, and transformations lean enough for the dashboard's purpose?

**Self-study exercise:** using the `api` and `worker` data from Section 2, (1) rewrite the long table into wide format, (2) state row count, column count, and `null` position, (3) add a point `worker=210` at 10:01 and compare both representations, (4) add another row `api=125` at 10:00 and explain why an aggregation rule must be chosen before pivoting, (5) propose how to organize panels when service count grows from 2 to 200. Finally, describe **one scenario** where transformations improve clarity and **one scenario** where only fixing the datasource calculation ensures accurate numbers.

**Key takeaway:** long and wide are **presentation shapes**. What makes a Grafana dashboard trustworthy is **metric definition, series keys, time axis, missing data handling, and aggregation**; transformations are only helpful once those fundamentals are verified.
