# Distinguishing data tables from time series in Grafana

## 1. Why distinguish these two ways of organizing data?

In Grafana, the same data source can produce a **data table** or a **time series**. These two shapes serve different questions:

- **Data tables** help answer: *Which entities have which attributes? What is each entity's current value? Which records satisfy a condition?*
- **Time series** help answer: *How does a value change over time? When did a spike occur? What is the trend or periodicity?*

For example, at 10:05, a table shows `checkout` has a 2.1% error rate while `catalog` has a 0.4% error rate. A time series shows that `checkout`'s error rate rose from 0.2% to 2.1% starting at 09:58. Tables support **comparing across entities** at one point in time; time series support **comparing across timestamps** for the same measurement.

In the **Data Modeling** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, understanding the shape and semantics of query results is the foundation for choosing panels, using Explore, variables, and transformations, and linking metrics from Prometheus, logs from Loki, and traces from Tempo during incident investigation.

> **Note:** **Table** and **Time series** can refer both to *returned data structures* and to *panel visualization types*. Switching visualization type does not automatically generate timestamps, make numbers meaningful over time, or change the origin of the data.

## 2. Two models: row–column vs. time axis

### 2.1. Data table: each row represents an entity or record

Suppose we query the health of three services at the most recent point in time:

| service | environment | request_per_second | error_ratio | owner |
|---|---|---:|---:|---|
| checkout | prod | 120 | 0.021 | team-commerce |
| catalog | prod | 85 | 0.004 | team-search |
| payment | prod | 45 | 0.008 | team-payments |

This is a **data table** because each row has columns describing an entity (a service) and several measured values. **There is no time column** in this displayed table, so looking at the table alone does not reveal whether a service is improving or degrading. The numbers are illustrative assumptions; whether they represent “current values” depends on evaluation time, query window, freshness, and aggregation method.

Another table might contain many event rows, such as logs:

| timestamp (UTC) | service | level | message |
|---|---|---|---|
| 2026-12-08 03:04:00 | checkout | ERROR | payment timeout |
| 2026-12-08 03:04:02 | checkout | INFO | retry started |
| 2026-12-08 03:04:04 | payment | WARN | upstream slow |

This table **has a timestamp column**, yet each row is still an **event log with attributes**, not automatically a continuous numeric series. To plot “errors per minute”, you must define how events are filtered, counted, and bucketed over time intervals. One `ERROR` log line is not equivalent to one HTTP 5xx request.

### 2.2. Time series: the same quantity sampled at multiple points in time

Suppose `requests/s` has been calculated for the `checkout` service:

| time (UTC) | service | requests_per_second |
|---|---|---:|
| 2026-12-08 03:00:00 | checkout | 110 |
| 2026-12-08 03:01:00 | checkout | 117 |
| 2026-12-08 03:02:00 | checkout | 120 |
| 2026-12-08 03:03:00 | checkout | 94 |

This is a **time series**, because each measurement point has a **timestamp**, a numeric quantity, and labels identifying the series. In the example, `service="checkout"` identifies one series. If the query also returns `service="catalog"`, there may be an additional series with the same quantity name but a different label set.

```mermaid
flowchart LR
    T[Service table<br/>each row = one service]
    S[Time series<br/>each point = time + value]
    T -->|With data across timestamps<br/>and a defined numeric quantity| S
    S -->|Pick latest timestamp<br/>or aggregate over a window| T
```

The bidirectional arrows represent **deliberate transformations**, not arbitrary chart-type toggles. When taking a latest value from a time series to build a table, historical fluctuations are lost in the reduced result. When you only have a current-state table, you **cannot reconstruct history** if prior data was never collected or retained.

### 2.3. Quick comparison

| Criterion | Data table | Time series |
|---|---|---|
| Organizing unit | Rows and columns of records/entities | `(timestamp, value)` points of each series |
| Time axis | Optional; not required to be the primary axis | Required to describe evolution over time |
| Field types | Numeric, text, boolean, time, and other source structures | Needs a time field and at least one numeric value for standard line charts |
| Distinguishing key | ID, service, pod, event ID, or column combination | Label set / series identifier, plus sampling timestamp |
| Suitable questions | Top N, latest status, error lists, attribute lookup | Trends, spikes, fluctuations, correlation over time |
| Common panels | Table, Stat when reduced to a number | Time series, State timeline per appropriate semantics, Stat via reduce |
| Pitfall | A table with a timestamp is not necessarily a time series | Data with time points may not measure the same quantity or share resolution |

## 3. Grafana represents intermediate data using data frames

Grafana uses the **data frame** concept to carry results from data sources to panels and transformations. A data frame consists of **typed fields**, each with a series of values aligned across the frame's rows. Fields commonly have types number, time, string, or boolean. Fields can also carry labels and display configuration.

A tabular data frame may contain `service` (string), `owner` (string), and `error_ratio` (number) fields. A time series data frame typically has `Time` (time) and one or more numeric fields, with labels distinguishing series. A query can return **multiple frames**, especially when there are multiple results or series groups.

### 3.1. “Long” representation

A quantity across two services can be laid out in **long** format:

| Time | service | Value |
|---|---|---:|
| 10:00 | checkout | 10 |
| 10:00 | catalog | 7 |
| 10:01 | checkout | 12 |
| 10:01 | catalog | 8 |

In this representation, each row is a measurement point and the `service` field identifies the series. The pair `(service, Time)` assigns a value to a series at a point in time. In practice, one series may have different timestamps from another and gaps without samples.

### 3.2. “Wide” representation

The same measurement points can be arranged in **wide** format:

| Time | checkout | catalog |
|---|---:|---:|
| 10:00 | 10 | 7 |
| 10:01 | 12 | 8 |

Here, `Time` is a shared column and each numeric column represents one series. When converting long ↔ wide, you must properly specify the label column, how non-matching timestamps are handled, and how to aggregate if there are **multiple values for the same series at the same timestamp**. Do not blindly average duplicate rows if they actually represent different requests or if an important label was dropped.

```mermaid
flowchart TD
    B[Query returns Data Frame]
    B --> L[Long table<br/>Time, service, Value]
    B --> W[Wide table<br/>Time, checkout, catalog]
    L <-->|Select label field,<br/>align by timestamp| W
    L --> V[Time series panel<br/>one series per service]
    W --> V
    B --> P[Table panel<br/>inspect rows / columns directly]
```

**Distinguish shape from meaning:** a `Time, value` table with only one row can still be a “point-in-time” result; it lacks enough points to observe trends. Conversely, a table containing a week of data with `Time, service, value` columns can be rendered as time series once field types and labels are properly identified.

## 4. Same Prometheus metric: instant result or time series?

Prometheus stores metrics as **labeled series**. Grafana can run PromQL queries in **Range** or **Instant** mode. The main difference is **how the query is evaluated over time**.

Suppose an application exposes counter `http_requests_total` with `service` and `environment` labels. To calculate requests/second per production service:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

This metric/label example is **illustrative**. Use Explore to verify metric names, counter type, labels, and scrape status before applying.

### 4.1. Range query: repeated evaluation at multiple timestamps

In **Range** mode, the system evaluates the expression at multiple timestamps across the dashboard time range and sampling step. Each `service` label value can produce a series:

```text
Time         checkout (req/s)    catalog (req/s)
10:00                 110                80
10:01                 117                83
10:02                 120                85
10:03                  94                86
```

A **Time series** panel plots the trajectory of each service. The `Time` column represents the evaluation timestamps of `rate()`, while `rate()` itself used multiple counter samples in a **sliding window** preceding each timestamp. A timestamp on the chart does not mean exactly 110 requests occurred *solely at the instant* 10:00.

### 4.2. Instant query: evaluated once at the query timestamp

In **Instant** mode, the same expression is evaluated **once at the evaluation timestamp** (usually near the end of the selected time range). Illustrative output:

| service | requests_per_second |
|---|---:|
| checkout | 94 |
| catalog | 86 |

If you pick table format and use a **Table panel**, viewers get a table comparing rates across services. If you want a **Stat panel** for `checkout`, filter to that service and choose an appropriate reduction/field. An Instant query is not a “fetch last raw sample” command; `rate()` is still computed over a sample window, differing only in how many times it is evaluated.

| Characteristic | Range query | Instant query |
|---|---|---|
| Number of evaluation timestamps | Many points across the time range | One timestamp |
| Convenient output | Time series for trend analysis | Comparison tables, Stats showing the value computed at the chosen time |
| Typical cost | Depends on step count × query complexity | Usually fewer evaluation steps, though the query can still be heavy |
| Do not infer | Every timestamp is an isolated instantaneous observation | The value reflects every second of the dashboard time range |

**Note:** Grafana can display a table from a Range query (viewing points row by row) or display a reduced number from a series in a Stat panel. **Query type, data frame shape, and visualization type are three separate choices.**

## 5. When should a table become a time series?

Only convert to a time series when there is a **clear numeric quantity**, **valid timestamps**, and **meaningful grouping/aggregation rules**. An error list table with timestamps and messages is not enough to draw a latency line; the measured quantity must be defined first.

### 5.1. Example: Loki event logs → error log count over time

A LogQL stream query returns **log lines**:

```logql
{service="checkout"} |= "error"
```

In Explore, results are typically viewed as log records: timestamp, labels, and text content. These are **discrete events**, not a precomputed `error_rate` series. To get the **number of matching log lines in a 5-minute window**, use a LogQL metric query:

```logql
sum(
  count_over_time({service="checkout"} |= "error" [5m])
)
```

The second query returns the count of log lines over a 5-minute sliding window at each evaluation timestamp. To get **log lines per second**, use `rate(...)` instead of `count_over_time(...)`:

```logql
sum(
  rate({service="checkout"} |= "error" [5m])
)
```

The three results have different meanings and units: **log lines**, **lines/5-minute window**, and **lines/s**. Do not call the third value “HTTP 5xx rate”, because one request can emit zero, one, or multiple log lines. The string `"error"` is case-sensitive, and the example only works if `service` is actually a **Loki stream label**.

### 5.2. Example: SQL event table → per-minute series

Suppose an SQL source holds `payments` records with `created_at`, `service`, and `status`. A payments table lets you inspect individual events; to track **payments per minute**, you must **count by time bucket**. PostgreSQL syntax example:

```sql
SELECT
  date_trunc('minute', created_at) AS time,
  service,
  count(*) AS payments_per_minute
FROM payments
WHERE created_at >= timestamp '2026-12-08 03:00:00'
  AND created_at < timestamp '2026-12-08 04:00:00'
GROUP BY 1, 2
ORDER BY 1, 2;
```

This is a **PostgreSQL-specific SQL example**, not a universal query for every data source. Table/column names and times are illustrative; in real dashboards, use the plugin's time filter macro to receive Grafana's time range, ensuring accurate timezone and timestamp types.

The result contains `time`, `service`, and `payments_per_minute`. Grafana can interpret it as per-service series when format/field types are configured properly. **Do not multiply or divide by 60** if the goal is *transactions per minute*. If you want *average transactions/second*, divide by the bucket length in seconds provided the bucket width is well defined; per-minute counts are not instantaneous rate metrics.

### 5.3. Tempo traces: timed data, not a metric time series

A trace contains multiple **spans** with start times, durations, attributes, and parent–child relationships. The trace viewer presents the execution structure (waterfall), showing which span took the most time and which dependency failed. Even though spans have timestamps/durations, placing spans in a `start_time, duration` table and plotting a line **does not automatically produce service-wide p95 latency**.

To calculate request rates/latencies across many traces, clearly define the **denominator, observation scope, and sampling**. Some deployments generate **span metrics/service graphs** from traces via a processing pipeline or metrics generator; in that case, query results are metric time series produced by pipeline rules, so check collection details before deriving SLOs. Specific traces can still be linked from logs via `trace_id` or from metric exemplars if infrastructure supports them.

## 6. Transformations in Grafana: changing shape without changing measurement reality

Transformations run on query/data frame results at the Grafana layer. They are useful for converting between tables and time series, but you must verify the output after every step.

| Transformation / mechanism | Appropriate purpose | What to verify |
|---|---|---|
| **Labels to fields** | Convert series labels into columns, for tables or multi-series comparisons | Which labels become fields/columns; whether column count grows too large |
| **Prepare time series** (when available) | Reshape wide/long data into a usable time series format | Time field, Value field, series labels, mismatched or duplicate timestamps |
| **Convert field type** | Convert string to time/number when source data is valid | Timestamp format, timezone, numbers parsed incorrectly or turning into null |
| **Group by** | Group rows by field and compute count, sum, mean, etc. | Whether population stays accurate and whether the time dimension is lost |
| **Join by field** | Join frames on a shared key such as `time` or `service` | Unique keys, nulls, order, resolution, and accidental row multiplication |
| **Reduce** | Collapse a series to Last, Mean, Max, Min, etc. for Stat/Table | Which reduction is appropriate and how nulls are handled |
| **Organize fields** | Select, reorder, and rename columns in tables | Renaming a field does not turn one quantity into another |

Depending on version and plugin, transformation names or capabilities may differ. For very large data volumes, consider filtering/aggregating inside the **backend query** rather than shipping all raw events or samples to Grafana to transform.

### Example: from two series to a latest-status table

Suppose a Range query returns `cpu_usage_cores` for two pods. An operations dashboard might need a table:

| pod | cpu_usage_cores | sampled_at |
|---|---:|---|
| checkout-a | 0.42 | 10:05 |
| checkout-b | 0.61 | 10:05 |

You can use an **instant query** returning values at one evaluation time, or **Reduce/Last** on each series and organize fields into a table. If using Reduce, state clearly that `Last` differs from `Mean` and picking the last value can hide an earlier brief spike. A current-value table **cannot replace** a Time series chart when investigating a CPU spike at 10:02.

### Example: from a point-in-time table to a chart

If a table only has `pod, cpu_usage_cores` and **no timestamp history**, you cannot build a 30-minute CPU line chart from that table. You can use a Bar chart to compare pods at the current point, or run a Range query to retrieve time-stamped samples for a Time series. Do not fabricate fake timestamps or connect different entities into a time line.

## 7. Pitfalls when mixing tables, time series, and calculations

### 7.1. Time synchronization and timezones

Two series may have different steps/scrape intervals: Prometheus at 15 seconds, another backend at 1 minute. When joining on exact timestamps, **nulls** or dropped points can occur. Solutions depend on the goal: increase query resolution, use common buckets, align timestamps intentionally, or analyze each source separately. **Do not arbitrarily interpolate/fill 0** for missing intervals; `0` means something different from `No data`.

With SQL, distinguish timestamps with vs. without timezones, seconds vs. milliseconds, and the dashboard display timezone. A string column resembling dates/times is not guaranteed to be recognized by Grafana as a time field; parse it properly and cross-check against known events.

### 7.2. Cardinality and series identity

In metrics, each unique label set can create a series. Adding labels whose values vary per request (e.g., `request_id`, `trace_id`) often causes cardinality explosions and increases storage/query cost. Turning labels into table columns can also produce excessive columns or rows.

Conversely, dropping distinguishing labels too early can merge unrelated series incorrectly. For example, summing request counters across two clusters for total throughput can make sense if they serve distinct requests; if both ingress and backend count the **same request**, summing double-counts. Before choosing a table or series, define the **entity unit** and **aggregation rule**.

### 7.3. Rates and increases from counters

A cumulative counter `http_requests_total` monotonically increases and can reset on process restart. Plotting its raw value as a Time series shows the **cumulative total since the last reset**, not `requests/s`. To display throughput, use `rate()` or `increase()` with an appropriate window and unit. Taking one counter snapshot and dividing by an arbitrary duration does not reflect current rate.

With classic histograms, `_bucket` entries are cumulative counters per `le` boundary; computing p95 requires proper querying/aggregation. **Do not average per-pod p95 values** and treat that as service-wide p95. Table vs. Time series shape does not alter quantile math rules.

### 7.4. Missing data and the illusion of a “continuous chart line”

Time series can have **gaps** because a target failed to scrape, no requests occurred, or the backend lacked data. Depending on panel options, connecting points can make viewers think metrics were continuous. Preserve visibility of null/No data, check gap-connecting policies, verify sample freshness, and add pipeline health signals when needed.

### 7.5. A Stat number from a time series is a Reduce operation

Suppose a Stat panel displays **120 requests/s**. You must know whether that is `Last`, `Mean`, `Max`, or an Instant result. `Last=120` over a 1-hour window does not mean **an average of 120 requests/s over one hour**. Panel titles and descriptions should specify the quantity and reduction, especially when setting alert thresholds.

## 8. Choosing visualizations by operational question

| Observation goal | Data to prepare | Suggested panel | Questions to verify |
|---|---|---|---|
| View HTTP error rate fluctuations over 6 hours | Time, numeric error ratio, service labels | **Time series** | Same denominator, `%` unit, and aligned points? |
| Compare 20 services by current requests/s | Service + one value computed at the same evaluation time | **Table** or **Bar chart** | Are any services missing data? Does ranking share the same window? |
| View latest 5xx ratio for one service | One series reduced to a number or Instant query | **Stat** | Using Last, Mean, or Instant query? |
| List recent errors | Log events with timestamp, label, message | **Logs** or **Table** | Log lines are events; there may be multiple logs/request |
| See which service a slow request traversed | Trace with spans, hierarchy, and durations | **Trace view** in Explore/Tempo | Is the trace complete and affected by sampling? |
| Count error logs per minute | Numeric time series from LogQL `count_over_time()` | **Time series** or **Bar chart** | Unit is lines/window, not HTTP requests |
| View pod state transitions over time | Time + discrete states and pod identifiers | **State timeline** | Does state represent status over time rather than a continuous measure? |

Effective dashboards combine multiple panels: Time series to identify **when** an anomaly occurred; Table/Stat to learn **which entities** are affected; Logs and Trace view to investigate **what happened** during the incident. This combination only works when time ranges, variables, service labels, and source permissions are properly configured.

## 9. Practice workflow in Grafana Explore and Panel editor

### Scenario: Checkout has high errors and rising latency

The operations team has Prometheus for metrics, Loki for logs, and Tempo for traces. You are asked to build a dashboard reflecting `checkout` health in `prod`. Metric names, labels, log fields, and trace attributes below are **examples to verify** on the deployed system.

**Step 1 — Inspect raw data.** In Explore, select Prometheus and test real metrics; verify `http_requests_total` counter and latency histogram if they exist. In Loki, check log lines and stream labels. In Tempo, open a known trace ID to inspect spans and attributes. Clearly classify which queries return **numeric series**, **log records**, and **traces**.

**Step 2 — Build the error ratio series.** Use PromQL with numerator/denominator sharing filters and window:

```promql
sum(rate(http_requests_total{
  service="checkout", environment="prod", status=~"5.."
}[$__rate_interval]))
/
sum(rate(http_requests_total{
  service="checkout", environment="prod"
}[$__rate_interval]))
```

Select **Range** and **Time series**, unit **Percent (0.0–1.0)**. Choose a 1-hour dashboard time range to see when errors rose. The query can return `No data` or unhelpful values when series are missing or denominator is 0; do not treat that as 0% errors. Verify the `status` label actually holds HTTP status codes and both numerator/denominator measure the same request set.

**Step 3 — Build a service comparison table.** Use PromQL to compute request rate by service:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Switch the query to **Instant**, select the table format supported by the plugin, and display `service`, `requests/s` columns in a Table panel. If labels remain in metadata, use appropriate transformations to extract labels into fields. Verify evaluation time and required unit; do not put raw counter counts into a column named `requests/s`.

**Step 4 — Cross-check logs and traces.** Use Loki to inspect `{service="checkout"}` over the same time range, filtering error logs by actual format. If `trace_id` is present, open that trace in Tempo when data links/derived fields are configured. **Do not force a log table into an HTTP error rate line** without defining the count and denominator; do not use a single found trace to calculate service-wide p95.

**Step 5 — Experiment with changing shapes.** For the Range query, open Table view/inspect data to view Time, fields, and labels. Try Reduce/Last to make a latest-value table, then switch back to Time series and note the trend info lost after Reduce. If an SQL or Loki metric query returns a text Time field, try Convert field type with the right format and check nulls and timezone.

**Step 6 — Validate the complete dashboard.** Arrange error ratio Time series, per-service requests/s Table, Logs panel, and trace links. Use a `service` variable (if available) to filter the same entity, while checking label names in each source since Prometheus/Loki/Tempo may use different naming conventions. Document data source, query, unit, window, Reduce method, and interpretation limits in panel descriptions; enforce query permissions per source, environment, and tenant.

### Self-check exercises

1. A result has three columns `time, pod, message`. It has a timestamp; is that enough to treat it as a latency time series? Why?
2. For the same expression `sum by (service) (rate(...[5m]))`, how do Range and Instant differ? Does Instant merely fetch the last raw sample of the counter?
3. A table only has `service, requests_per_second` at one timestamp. Can you build a 24-hour requests/s history just by changing visualization to Time series?
4. LogQL returns 60 `ERROR` lines in 5 minutes. What metric can be computed from that data, and why should you not conclude HTTP 5xx ratio equals 60 divided by total requests without checking instrumentation?
5. Two time series have timestamps offset by 15 seconds. When joining on `Time` produces nulls, what should you check before choosing a time alignment method?
6. When reducing series `latency_p95_seconds` to **Last=0.4**, can you describe the panel as “average latency 0.4 seconds over one hour”? How should it be described?

**Reference answers:** (1) Not enough: `message` is event text; you need a numeric quantity and grouping rules; (2) Range evaluates multiple timestamps, Instant evaluates one timestamp, though `rate()` still computes over a window; (3) No, because historical data is missing; (4) You can compute log count or lines/s, not synonymous with HTTP 5xx; (5) Check timezone, step, scrape, buckets, join type, and missing-sample gaps; (6) No, because Last is the final value of the p95 series per query window, not the one-hour average latency.

## 10. Key takeaways

**Tables** organize values into rows and columns to compare records/entities; **time series** organize values of the same quantity by timestamp and series identity to show evolution over time. In Grafana, **data frames**, **Instant/Range query modes**, **transformations**, and **visualizations** are distinct layers. For conversions to be meaningful, you must preserve proper time fields, numeric units, labels, and calculation methods. Prometheus generally provides numeric time series; Loki generally provides log events while also able to compute time series from logs; Tempo provides traces and can participate in metric-generation pipelines when configured. Distinguishing these models helps read dashboards accurately, debug in Explore, and coordinate metrics–logs–traces during system incident investigations.
