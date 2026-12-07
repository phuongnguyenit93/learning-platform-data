# Choosing Instant or Range Queries for Tables and Charts

## Lesson Objectives

In the **Grafana** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, choosing the right query type determines whether a dashboard answers **"what is it right now?"** or **"how did the value change over the recent window?"**. An inventory table expecting a snapshot can become huge if it uses Range; conversely, a trend chart shows only a single point if Instant is selected. Choosing the right query type also reduces load on Prometheus, prevents misunderstanding `rate` windows, reduces No data errors, and produces verifiable dashboards.

This lesson explains the three options in the **Grafana Prometheus query editor**:

- **Instant**: evaluates a PromQL expression at **one timestamp**, returning a snapshot of each series.
- **Range**: evaluates the **same expression** at multiple timestamps from `start` to `end` by `step`, producing time series.
- **Both**: runs **both Instant and Range**. According to current Grafana documentation, this is the default choice, though not optimal for every case; it generates two requests.

An independent selection axis is **Format** (`Time series`, `Table`, `Heatmap`), which is separate from **Type** (`Instant`, `Range`, `Both`).

After this lesson, you will be able to:

1. Distinguish **Instant/Range queries** from **instant vectors/range vectors** in PromQL.
2. Read `/api/v1/query` and `/api/v1/query_range` requests and responses.
3. Choose Type and Format for **Table**, **Time series**, **Stat**, **Gauge**, **Bar gauge**, and **Heatmap**.
4. Design current-state tables and historical tables, choosing `Last`, `Last not null`, `Max`, or `Mean` reducers based on the question.
5. Understand the difference between `[5m]` in `rate`, `step`, dashboard time range, refresh interval, and scrape interval.
6. Use `$__interval`, `$__rate_interval`, and `$__range` properly in the Grafana environment.
7. Check labels, units, cardinality, dashboard variables, null/staleness, and No data.
8. Use Query inspector to inspect the actual request and catch cases where results are wrong.
9. Practice with `up`, `vector()`, CPU/memory, HTTP throughput, and histograms.
10. Self-assess through scenarios, a runbook, and a checklist before promoting panels to production.

**Scope:** Metric/label names such as `http_requests_total`, `node_cpu_seconds_total`, and `cluster` are examples. Real configurations must follow your exporter, relabeling, Grafana version, and Prometheus-compatible backend.

## 1. Difference Between Query Evaluation Mode and PromQL Data Types

Prometheus has two **execution** modes:

- Instant query: evaluates the expression **once**.
- Range query: evaluates the expression **multiple times** at evenly spaced timestamps.

Meanwhile, PromQL has **value types**:

| PromQL Type | Example | Meaning |
| --- | --- | --- |
| Instant vector | `up`, `rate(counter[5m])` | One sample per time series at a single evaluation time |
| Range vector | `up[5m]`, `counter[5m]` | Multiple historical samples per series |
| Scalar | `1`, `time()` | A single number |
| String | Rarely used directly in practical queries | String |

**Important:** `rate(counter[5m])` takes a **range vector** as input and returns an **instant vector**. That expression can run in Type Instant **or** Type Range. The `[5m]` notation does not turn Grafana Type into Range.

### 1.1. Same PromQL, Two Differently Shaped Results

Expression:

```promql
sum by (job) (up)
```

If queried as **Instant**, illustrative output:

```text
{job="prometheus"} 1
{job="node"}       3
```

If queried as **Range** over 30 minutes with a 1-minute step, each evaluation computes `sum by(job)(up)` at the corresponding timestamp:

```text
12:00  node=3
12:01  node=3
12:02  node=2
...
12:30  node=3
```

The aggregation condition **does not change**, only the number of evaluations differs. Each Range evaluation still returns an instant vector; Grafana uses that sequence of results to draw history.

### 1.2. Selection Table by Question

| Question | Choose Type | Visualization Suggestion |
| --- | --- | --- |
| How many targets are DOWN right now? | Instant | Table or Stat |
| What is the current CPU across hosts? | Instant | Table, Gauge, Bar gauge |
| How did CPU fluctuate over the past 6 hours? | Range | Time series |
| What is the HTTP requests/s per service over the day? | Range | Time series |
| Top 5 pods by memory right now? | Instant | Table |
| Top 5 pods with high CPU over several hours? | Range | Time series (understand top-k changes membership) |
| What is p95 latency at the end of the time range? | Instant | Stat, Gauge |
| When did p95 latency spike? | Range | Time series |
| How did the latency bucket distribution shift? | Range | Heatmap |
| Current value plus sparkline underneath? | Range or Both | Stat, with verified reducer/fields |

### 1.3. Decision Flowchart

```mermaid
flowchart TD
  A["What question do you want to answer?"] --> B{"Need to see variation over time?"}
  B -->|No| C["Instant"]
  C --> D["Snapshot Table, Stat, Gauge"]
  B -->|Yes| E["Range"]
  E --> F["Time series, Heatmap, Historical Table"]
  A --> G{"Need both snapshot and trend?"}
  G -->|Yes| H["Range + Reduce or Both/separate query"]
  H --> I["Check cost and reducer semantics"]
```

## 2. Instant Query: Evaluating an Expression at One Timestamp

Prometheus endpoint:

```text
GET /api/v1/query?query=<promql>&time=<timestamp>
```

Example:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'time=2026-12-06T00:00:00Z'
```

The timestamp in the example is illustrative only; replace it with a time that actually has data. `time` can be RFC3339 or a Unix timestamp, and if omitted, Prometheus evaluates near the server's current time.

### 2.1. Response Has `resultType=vector`

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__":"up","job":"node","instance":"node-a:9100"},
        "value": [1796515200, "1"]
      },
      {
        "metric": {"__name__":"up","job":"node","instance":"node-b:9100"},
        "value": [1796515200, "0"]
      }
    ]
  }
}
```

This response is **illustrative**. Each `result[]` entry is one series with **a single timestamp/value pair**. Instant does not mean the whole query returns one row: if the selector matches 10,000 targets, it can return 10,000 elements.

### 2.2. "Instant" Does Not Always Mean a Sample Scraped at That Exact Second

An instant selector finds the **closest valid sample at or before the evaluation timestamp** according to lookback and staleness semantics. A query at 12:00:07 may pick a sample scraped at 12:00:00. If a target becomes stale or leaves discovery, the series can **disappear** rather than automatically becoming `up=0`.

### 2.3. Instant Queries Can Inspect Historical Data

```promql
rate(http_requests_total[5m])

max_over_time(node_memory_MemAvailable_bytes[1h])

avg_over_time(up[30m])
```

All three expressions return an instant vector at a single evaluation time. They compute over historical samples, yet the output is still **one value per series**. Therefore, a "5m request rate" Stat tile can properly use **Instant**.

## 3. Range Query: Evaluating Multiple Times Over a Span

Prometheus endpoint:

```text
GET /api/v1/query_range?query=<promql>&start=<timestamp>&end=<timestamp>&step=<duration>
```

Example:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:10:00Z' \
  --data-urlencode 'step=1m'
```

If both bounds fall on exact minute marks and have data, a 10-minute range with a 1-minute step has **11 evaluation timestamps** (including start and end). This does not mean a scrape ran every minute; underlying data still depends on `scrape_interval`.

### 3.1. Response Has `resultType=matrix`

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"__name__":"up","job":"node","instance":"node-a:9100"},
        "values": [
          [1796515200, "1"],
          [1796515260, "1"],
          [1796515320, "0"]
        ]
      }
    ]
  }
}
```

`values` contains multiple timestamp/value pairs for the same labelset. `matrix` is the **Range API response type**, not the name of a unique PromQL selector type.

### 3.2. Range Queries Repeat the Entire Expression

Suppose the query:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

is evaluated with `step=1m`. At 12:00, `rate[5m]` reads roughly the 11:55–12:00 window; at 12:01, it reads roughly 11:56–12:01. The windows **overlap**.

`step` determines **which points Grafana receives**, without changing `[5m]` inside the expression. With `scrape_interval=15s`, `step=1m`, and `rate[5m]`: Prometheus scrapes every 15 seconds, Grafana receives one aggregated value per minute, and each value is computed from multiple samples over 5 minutes.

### 3.3. Range Queries Require a Suitable Root Expression

The Range API repeatedly evaluates an **instant-vector or scalar expression**. A bare range selector `up[5m]` returns a **range vector**, which is not a valid root expression to pass directly to `query_range`. Use:

```promql
avg_over_time(up[5m])

count_over_time(up[5m])

rate(http_requests_total[5m])
```

These functions turn samples in the range into instant-vector values at each evaluation step, and the Range API builds the history of those values.

## 4. Grafana Query Editor: Type and Format Are Two Separate Choices

In Grafana Explore/Edit panel with the Prometheus datasource, the current query editor provides these options:

| Option | Values | Effect |
| --- | --- | --- |
| **Type** | Instant / Range / Both | Single timestamp, multiple timestamps, or both |
| **Format** | Time series / Table / Heatmap | How data is interpreted for panel display |
| **Legend** | Auto / Verbose / Custom | Series naming based on labels |
| **Min step** | 15s / 1m / ... | Lower bound between points; affects `$__interval`/`$__rate_interval` |
| **Exemplars** | On/off when supported | Marks trace-linked observations on graphs; Range only |

Per current Grafana query editor documentation, **Both is the default Type**: it runs **both Instant and Range**. While sometimes convenient, it also increases request load. For a pure snapshot Table, **Instant** is clearer; for Time series, choose **Range**.

### 4.1. Type Controls *When to Evaluate*

- **Instant:** once at the **end of the dashboard time range** (not necessarily wall-clock now if viewing a historical incident).
- **Range:** at each step across the dashboard time range.
- **Both:** two queries, not "pick the better value" or "automatically merge data".

### 4.2. Format Controls *How to Represent Data*

- **Time series:** returns timestamped fields, suitable for graphs.
- **Table:** table of labels and values; per query editor documentation, intended only for the **Table** panel.
- **Heatmap:** meant for histogram data, converting classic cumulative buckets into independent buckets sorted by `le`.

Do not confuse **Format=Table** with **Type=Instant**: they are two different settings. A historical table can use Type=Range. A Stat panel can use Type=Range reduced via a reducer.

### 4.3. Quick Selection by Visualization

| Panel | Preferred Query Type | Typical Format | Goal |
| --- | --- | --- | --- |
| Current-state Table | Instant | Table | One row per current target or service |
| Historical Table | Range | Table, or Time series + transformations | Rows containing timestamps |
| Time series | Range | Time series | Lines/points/bars over time |
| Single-value Stat | Instant | Time series/Table per mapping | Value at the end of the range |
| Stat with sparkline | Range or Both | Time series | Final value plus trend |
| Gauge | Instant | Time series/Table | Current utilization |
| Bar gauge | Instant | Time series/Table | Compare multiple entities |
| Heatmap | Range | Heatmap | Distribution over time |

For a Time series panel needing a **constant threshold line** from an Instant value, Grafana may support a field override **Transform → Constant**; however, this is a special presentation case and does not replace a Range query when real history is needed.

## 5. Snapshot Table: Entities at a Single Point in Time

A **current-state Table** typically needs one row per instance, pod, mountpoint, or service **at the end of the dashboard time range**.

### 5.1. DOWN Targets Table

```promql
up{job="node-exporter"} == 0
```

Settings: **Visualization = Table**, **Type = Instant**, **Format = Table**. Keep `cluster`/`job`/`instance` columns if actually present in the result. Label Value as **scrape state `up=0`**, not "down for 0 minutes".

Illustrative output:

| cluster | job | instance | Value |
| --- | --- | --- | ---: |
| prod-a | node-exporter | node-b:9100 | 0 |
| prod-b | node-exporter | node-c:9100 | 0 |

If there are no rows, it only means **no currently present series satisfies `up==0` at evaluation time**. A target removed from discovery may have no `up` series at all; detecting **missing targets** requires inventory, `absent`, or cross-checking the service discovery source.

### 5.2. Top 5 Instances by CPU Table

```promql
topk(
  5,
  rate(process_cpu_seconds_total{job="checkout"}[5m])
)
```

Choose Instant Table. Each row is an instance (if labels are preserved) with Value in **CPU cores**. A value of 2.1 means the process uses about 2.1 cores on average, **not 2.1% of host CPU**.

**Difference when choosing Range:** `topk(5, ...)` is recomputed at every step. Across the full window, **more than five distinct series** may enter the top 5 at different times, so a transformed table can contain more than five entities. That is the correct behavior of per-timestamp top-k, not necessarily a Grafana bug.

### 5.3. Available Filesystem Space Table

```promql
100 *
node_filesystem_avail_bytes{
  job="node-exporter",
  fstype!~"tmpfs|overlay"
}
/
node_filesystem_size_bytes{
  job="node-exporter",
  fstype!~"tmpfs|overlay"
}
```

Instant Table, unit **Percent (0–100)** if metric labels match properly. To focus the table on at-risk mountpoints, filter:

```promql
(
  100 * node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"}
  / node_filesystem_size_bytes{fstype!~"tmpfs|overlay"}
) < 10
```

Filtering without `bool` retains filesystems **below 10% available**. Keep `device`/`mountpoint` labels so the on-call engineer knows which disk is affected.

If numerator and denominator have different labels or multiple series share the same key, division may fail to match. Inspect raw labelsets instead of treating an empty vector as 0%.

### 5.4. Inventory Tables Are Not Historical Statistics Tables

```promql
count by (cluster,job) (up)
```

with Type Instant gives the number of targets **currently known** at evaluation time. To ask "did it ever drop below N targets in 24 hours?", you need a Range query or an appropriate range aggregation, not only the current count.

## 6. Time Series: Range Queries to See Trends

A Time series panel needs **multiple timestamps** to show trends, spikes, dips, periodicity, and state transitions.

### 6.1. HTTP Throughput by Service

```promql
sum by (cluster, service) (
  rate(
    http_requests_total{
      cluster="prod-a",
      service=~"$service"
    }[$__rate_interval]
  )
)
```

In Grafana:
- **Visualization:** Time series.
- **Type:** Range.
- **Format:** Time series.
- **Legend:** Custom `{{service}}` (include cluster if mixing multiple clusters).
- **Unit:** requests/second.
- Dashboard time range: e.g., Last 6 hours.
- Verify what `$__rate_interval` expands to in Grafana.

Variables `$service` and `$__rate_interval` are **Grafana-specific syntax**; do not copy them verbatim into the Prometheus expression browser or an alert rule. `service=~"$service"` is helpful when the variable allows multiple values or All; when one value is selected, the regex matcher remains valid.

### 6.2. Error Ratio Over Time

```promql
100 *
(
  sum by (cluster,service) (
    rate(http_requests_total{
      cluster="prod-a",
      service="checkout",
      status=~"5.."
    }[$__rate_interval])
  )
  /
  sum by (cluster,service) (
    rate(http_requests_total{
      cluster="prod-a",
      service="checkout"
    }[$__rate_interval])
  )
)
```

Use Range Time series, unit **Percent (0–100)**. If the panel already uses Percent (0.0–1.0), **remove the `* 100`** in PromQL. Both sides of the ratio must share the same unit (requests/s), matching labels, and rate window.

**Risk:** If the Counter only creates a status series when a 5xx occurs and there are no errors in the interval, the numerator may be empty rather than emitting 0. The dashboard may show gaps; do not call a gap "0% errors" without verifying the source/target.

### 6.3. CPU by Host

```promql
100 * (
  1 -
  avg by (cluster,instance) (
    rate(node_cpu_seconds_total{
      job="node-exporter",mode="idle"
    }[$__rate_interval])
  )
)
```

Type Range, Format Time series; unit % 0–100. The formula averages across logical cores with an `idle` metric; if core series disappear, the average can shift even if real usage has not changed. Use `count by(cluster,instance)(node_cpu_seconds_total{mode="idle"})` to check completeness.

### 6.4. Classic Histogram p95 Latency

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[$__rate_interval]
    )
  )
)
```

Type Range/Time series, unit seconds if the source metric is in seconds. For milliseconds:

```promql
histogram_quantile(
  0.95,
  sum by (cluster,service,le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
) * 1000
```

**Classic histograms must retain the `le` label during aggregation before `histogram_quantile`.** Do not average per-instance p95 values and call it the service-wide p95. For native histogram Counters, aggregation differs and typically **does not use `le`**.

### 6.5. Viewing Scrape Status Over Time

```promql
up{job="node-exporter"}

sum by (job) (up{job="node-exporter"})
```

With Type Range, the first query gives each instance a 0/1 line over time, and the second gives the history of **UP target count**. These are two different questions; do not conflate summing `up` series of a job with unverified expected replicas.

## 7. Stat, Gauge, and Bar Gauge: Instant or Range + Reduce?

"Single-number/bar" panels can display an **Instant result** directly or a **Range result reduced** to one value.

### 7.1. Single-Value Current Stat

```promql
sum(up{job="node-exporter"})
```

Choose **Stat + Instant**, unit "targets". At the end of the range, the value equals the number of present targets with `up=1`. If the query returns an empty vector because the job completely disappeared, Stat may display **No data**, not 0.

### 7.2. Stat with Sparkline Needs Historical Data

Use **Stat + Range** with:

```promql
sum(up{job="node-exporter"})
```

and enable sparkline/trend display in the panel. If Stat is configured with **Calculation = Last**, the main value is the **last point in the Range data** (per reducer), while the sparkline uses the preceding points.

Another option is **Both** if you need Range data for the trend and Instant for the current value from the same query. **Do not default to Both** when Range + Last already answers the question: Both runs two requests and can produce multiple result frames requiring careful configuration.

### 7.3. Instant Snapshot Is Not Equivalent to Reduce=Last

Compare the options:

| Design | Data | Meaning of "Main Value" |
| --- | --- | --- |
| Stat + Instant | One evaluation time | Expression value at the end of the time range |
| Stat + Range + Last | A sequence of timestamps | Value of the **last point** in the Range series |
| Stat + Range + Last not null | Multiple timestamps | Last valid value, **can be stale** if recent data is missing |
| Stat + Range + Max | Multiple timestamps | **Highest** among the returned query points, not current |
| Stat + Range + Mean | Multiple timestamps | Average of returned query points, not necessarily the event-weighted mean |

**Warning:** `Last not null` can keep displaying a healthy-looking number from an earlier time when the source has gone stale or the target is lost. If the panel represents "current online state", show **data freshness/No data** clearly instead of hiding an outage behind the last valid point.

### 7.4. Gauge Uses Instant for Current State

```promql
100 *
(
  1 -
  node_memory_MemAvailable_bytes{job="node-exporter"}
  /
  node_memory_MemTotal_bytes{job="node-exporter"}
)
```

Type Instant for Gauge or Bar gauge, unit Percent (0–100), min 0 / max 100. With multiple instances, Bar gauge can compare instances side by side; Gauge/Stat can render multiple tiles or a single field depending on configuration.

The expression above measures the portion of **memory no longer available** per the Linux kernel, not exact total process RSS. Do not label the panel "RAM used exactly" if the definition differs.

### 7.5. Comparing Peak and Current Requires Two Queries or a Window Function

To display **current CPU** and **24h peak**:

- Current CPU: Instant query of a 5m CPU expression.
- Peak sampled CPU over 24h: a Range query + Reduce=Max may suffice for display purposes.
- If you want peak from historical samples **independent of dashboard step**, consider a PromQL subquery/range function with explicit resolution, checking cost and semantics.

**Do not assume Reduce=Max is always the true exact peak.** It is only the max of **the retrieved points**, and can miss spikes between two steps when resolution is coarse.

## 8. Historical Tables: Time-Based Rows Differ from Current-State Tables

A historical table answers "**at which times** did events occur?". It does not have just one row per target.

### 8.1. UP/DOWN History per Instance

```promql
up{job="node-exporter"}
```

Choose Range + Table (if supported by query format/panel in your version), or **Time series format converted to a Table panel with appropriate transformations**. The table can include `Time`, `job`, `instance`, and `Value` columns, with **multiple rows for the same instance**.

These are query samples at each `step`, not an exact event log of when an instance went down. With a 1-minute step, a 10-second DOWN outage falling between two evaluation times can be **missed** even if Prometheus scraped multiple times.

### 8.2. One Row per Series with Historical Summary Statistics

Suppose you want min/max/last for each filesystem over 24h. You can run a Range query:

```promql
100 *
node_filesystem_avail_bytes{job="node-exporter"}
/
node_filesystem_size_bytes{job="node-exporter"}
```

then in the Table panel use **Transformations → Reduce → Series to rows** choosing `Last`, `Min`, and `Max`. The result is **one row per field/series** with summary columns (depending on the transformation pipeline).

However, Min/Max here are computed over **the points returned by the Range query**. If step is too large, it can miss fast swings. Also check `Last` vs. `Last not null` and how Grafana handles null/missing data.

### 8.3. Comparison with Instant + Range Aggregation

Another option when you only need **one historical summary statistic** is an Instant query with a range function:

```promql
min_over_time(
  node_memory_MemAvailable_bytes{job="node-exporter"}[24h]
)
```

This computes the **lowest raw sample value in the 24h preceding evaluation time**; the table has one value per series. By contrast, Range + Reduce=Min on `node_memory_MemAvailable_bytes` takes the minimum of **evaluation points returned to Grafana**, which can differ when step is coarse.

**Design rule of thumb:** A "24h low watermark" table can use Instant + `min_over_time[24h]` for an exact window definition; an "hourly memory trajectory" table requires Range and timestamps.

## 9. Rate Window Differs from `step`, `$__interval`, and `$__rate_interval`

This is the most common source of discrepancy when switching a panel from Instant to Range.

### 9.1. Separate These Time Parameters

| Component | Example | Meaning |
| --- | --- | --- |
| `scrape_interval` | 15s | Cadence at which Prometheus collects samples from targets |
| `[5m]`/`$__rate_interval` | 5m or macro | Sample window used to calculate each `rate` |
| `step`/`$__interval` | 30s or 1m | Spacing between **evaluation timestamps** of a Range query |
| Dashboard time range | Last 6h | Span Grafana requests to display |
| Refresh interval | 10s | How often Grafana re-runs queries; **does not change scraping** |
| Rule evaluation interval | 30s | Cadence at which Prometheus evaluates recording/alerting rules; not Grafana query step |

A **Range 6h / step=1m** panel with `rate(counter[5m])` has about 361 evaluation timestamps, each reading a five-minute window. **Do not mistake 361 points for 361 scrapes.**

### 9.2. `$__interval` and `$__rate_interval` Are Different

According to Grafana Prometheus datasource documentation, `$__interval` depends on **time range and panel width/resolution**. It is used to pick query step or interactive bucket/range widths across zoom levels, but can be **too short to use directly with `rate`**.

`$__rate_interval` is designed for `rate`/`increase` and has the current formula:

```text
max($__interval + scrape_interval, 4 * scrape_interval)
```

In Grafana, `scrape_interval` for this formula usually comes from **the query's Min step if set**, otherwise from **the data source's Scrape interval**.

Example with 15s scrape and `$__interval=30s`:

```text
max(30s + 15s, 4*15s) = max(45s, 60s) = 60s
```

So the macro may expand to `1m` (example). If actual scraping is 60s while the Grafana data source is set to 15s, the macro may pick too short a window, causing `rate` to lack samples or return No data.

### 9.3. Using Macros in Grafana

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"$service"
  }[$__rate_interval])
)
```

When moving to a **Prometheus recording rule/alerting rule**, use a designed fixed range literal such as `[5m]` or SLO-based windows; never copy `$__rate_interval` verbatim because it **is not PromQL syntax understood by the server**.

### 9.4. A Coarse Step Can Hide Incidents

Suppose `scrape_interval=15s`, and Grafana Last 7d picks a 10m step. A 2-minute incident may not appear in an `up` chart if all evaluation times fall outside the outage window. Increasing Min step yields even fewer points; that is a trade-off between cost and visibility into short events.

To investigate a short incident, narrow the dashboard time range and reduce step appropriately, or use state/event metrics, alerts, or recording rules with suitable retention.

### 9.5. Step Alignment Can Shift Displayed Times

Grafana can **align** start/end to interval/step for stable caching, causing slight differences at the right edge or start compared to raw selected timestamps. When comparing Instant and the Range last point, inspect the **actual evaluation timestamps** in Query inspector/API; do not demand identical numbers if timestamps differ by seconds or the `rate` window shifted.

## 10. Time Range, Refresh, Overrides, and Timestamps During Incident Investigation

### 10.1. Instant Is the Value at the **End of the Selected Range**

If the dashboard Time picker is **Last 1h**, Type Instant evaluates at the end mark (usually near "now"). But if a user selects a fixed range **yesterday 10:00–11:00 UTC**, Instant is a snapshot at **11:00 yesterday**, not "now".

Therefore, labeling a panel "Current CPU" can mislead when the dashboard is pinned to a historical incident. Write "value at end of selected range" in the description or use clear time labels/tooltips.

### 10.2. Per-Panel Relative Time and Time Shift

Grafana provides panel-level time range options such as **Relative time** and **Time shift** (depending on context/time picker). One panel can specify its own `Last 24h` while the dashboard is `Last 6h`, or use time shift to compare against yesterday/last week.

For example, when viewing request rate:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
```

If two panels have different time overrides, their values can differ despite identical PromQL text and units. When cross-checking, record **the actual start/end range** of each panel from Query inspector.

### 10.3. Auto Refresh Does Not Increase Scrape Resolution

Setting dashboard refresh to 5 seconds when `scrape_interval=30s` only queries Prometheus more often; it **does not create more metric samples**. Most refreshes select the same sample while increasing query load.

Choose a refresh rate proportional to scrape interval, dashboard size, and operational need. Do not use a very short refresh to "fix" a slow exporter scrape.

### 10.4. Comparing Instant and Range Last Point Requires Matching Timestamps

With the same query expression at the **same evaluation timestamp**, Instant and Range at that matching endpoint will match under PromQL semantics (assuming identical underlying data and no backend/timeout differences). However, Grafana may **align start/end to step**, and Time series does not necessarily have a sample at the exact instant chosen by Instant.

Example:

```text
Dashboard end:       12:00:17
Range step:          60s
Range last evaluated:12:00:00  (e.g., due to step alignment)
Instant evaluated:   12:00:17
```

If a new scrape arrived at 12:00:15 or a counter reset occurred, the two values can differ. **Do not call a small difference a Type bug** before comparing timestamps and labels.

### 10.5. Plotting Historical Data and `offset`

```promql
sum by (service) (
  rate(http_requests_total[5m])
)

sum by (service) (
  rate(http_requests_total[5m] offset 1w)
)
```

The second expression queries the rate at the same point **one week earlier**; when plotted together as Range, Grafana displays last week's line on the current time axis using the query offset technique. Make sure the legend clearly states that one series is "previous week".

If you want to compare the same local clock hour across daylight saving time transitions, `offset 1w` is a duration shift and does not understand business calendars; verify timezones and operating schedules.

## 11. No Data, Null, Stale, and Zero Across Different Types

### 11.1. Four Non-Equivalent States

| State | Example | Meaning |
| --- | --- | --- |
| Sample equal to `0` | `up{instance="a"} 0` | Series exists with value 0 |
| **No data** | Selector matches no metric/labels | No valid element at timestamp |
| **Stale series** | Target/metric stops publishing | Instant selector may no longer return the series |
| Query error/timeout | Backend returns HTTP error | No valid result received |
| `NaN`/`Inf` | Division by zero denominator | Special sample, not equivalent to zero |

**Do not automatically convert No data to zero in dashboards** if zero means "observed zero errors / zero traffic". When scraping or discovery breaks, a `Last not null` Stat can keep an old value and make the dashboard look healthy.

### 11.2. `up=0` Differs from `absent(up)`

```promql
up{job="checkout"} == 0

absent(up{job="checkout"})
```

The first expression returns known targets whose **scrape failed**. The second signals when **no `up` series remains at all for the selector**. If a job has three replicas and one vanishes while two remain UP, neither expression necessarily indicates a missing replica. Cross-check against desired inventory.

With an Instant Table using `up==0`, an empty result only means "no currently present target is DOWN"; **you cannot conclude all expected targets are still there**.

### 11.3. `rate` Window Without Enough Samples

```promql
rate(http_requests_total[15s])
```

on a system scraped every 30s may repeatedly lack two samples and return an empty vector. In a Range query, you may see gaps; in Instant, Stat may report No data. Set the **actual scrape interval** in the datasource and use `$__rate_interval` or a sufficiently long range literal; do not expect Type Range to increase sample count.

Inspect with:

```promql
count_over_time(http_requests_total[5m])

resets(http_requests_total[1h])
```

`count_over_time` counts **samples** in the window, not HTTP requests. `resets` shows Counter restarts; always compute `rate` per series before `sum`.

### 11.4. Reducers Can Hide Missing Data

Suppose a host last reported CPU=45% at 10:00 and then lost metrics, while the dashboard views 10:00–11:00.

- **Instant at 11:00:** the host may have no series left, yielding No data.
- **Range with Reduce=Last not null:** may still show 45% from 10:00.
- **Range with Reduce=Max:** keeps the old peak if data existed; does not prove the host is still online.
- **Range with Reduce=Last:** depends on series frame/null handling; inspect how Grafana picks the final point and handles series without points near the end.

For **current-state** tables, prefer Instant and add a scrape health panel. For **historical summary** tables, use Range+Reduce while clearly documenting the window and missing-data handling.

### 11.5. `irate` Differs from `rate` in Dashboards

```promql
rate(http_requests_total[$__rate_interval])

irate(http_requests_total[$__rate_interval])
```

`rate` uses all samples in the window to estimate an average rate. `irate` uses **the last two samples**, making it sensitive to bursts. A Range query with `irate` and a coarse step easily misses peaks, especially when multiple spikes occur between evaluation times.

For alerting, `rate` is generally more stable than `irate`; adding `irate` to a dashboard does not automatically make the numbers better.

## 12. Dashboard Variables, Legends, and Labels: Differences After Interpolation

### 12.1. Query with Service Selection

Suppose a dashboard has a `service` variable selecting one or more services:

```promql
sum by (cluster,service) (
  rate(http_requests_total{
    cluster="prod-a",
    service=~"$service"
  }[$__rate_interval])
)
```

With multi-value/All, Grafana typically interpolates the variable into a **regex alternation** (e.g., `checkout|cart`). Therefore the `=~` matcher is appropriate; using `=` against a regex string may match nothing.

`$service` is a **Grafana variable**, not a variable in the Prometheus rule engine. When debugging, check Query inspector to see what `$service` actually expanded into rather than assuming Grafana sent literal `$service`.

### 12.2. `$__range`, `$__range_s`, and Dashboard Duration

Macros:
- `$__range`: total duration of the dashboard range, e.g., `6h`.
- `$__range_s`: range duration in seconds.
- `$__interval`: time step chosen by Grafana, typically influencing query step.
- `$__rate_interval`: window for `rate`/`increase`, accounting for scrape interval.

For example, an Instant query asking for Counter increase over **the entire dashboard range**:

```promql
sum by (service) (
  increase(http_requests_total{
    service="checkout"
  }[$__range])
)
```

Choose **Type Instant + Table/Stat** when you want a single number for "estimated request increase across the entire dashboard range". `increase` uses extrapolation and Counter reset handling; values may be non-integers. This is not a Range query merely because it uses the `$__range` macro.

If you switch this expression to Range while keeping `$__range`, each step computes `increase` over a span equal to **the entire dashboard range** looking back from that step, producing a hard-to-read and expensive "rolling range". Choose the Type that matches the output semantics.

### 12.3. Custom Legends Must Match Output Labels

Example:

```promql
sum by (cluster,service) (
  rate(http_requests_total[$__rate_interval])
)
```

Custom legend `{{cluster}} / {{service}}` distinguishes services across clusters. If you use `{{instance}}` when `instance` was dropped by `sum by`, the legend will be blank or duplicated.

**Do not tweak the legend to hide missing identity labels.** If two different clusters were accidentally merged by `sum by(service)`, changing the legend cannot recover aggregated-away series. Fix the PromQL grouping instead.

### 12.4. Dynamic Labels Cause Very High Cardinality

Metric labels such as `request_id`, `trace_id`, `user_id`, or raw URLs containing individual IDs can explode series count. If a Range panel queries millions of series × thousands of points, both Prometheus and Grafana can overload.

Keep labels bounded, filter early by `cluster`/`namespace`/`service`, and aggregate with `sum by(...)` to the required dimension. When you need to drill into a single request, use logs/traces/exemplars rather than putting trace IDs in metric labels.

## 13. Transformations and Format: When Should You Actually Use Table?

Grafana has **Format** in the Prometheus query editor and **Transformations** after data arrives. They address two different layers.

### 13.1. Format=Table Is Not Equivalent to Transformations

- **Format=Table** determines how Grafana interprets the Prometheus response as tabular data (per query editor, applies to the Table panel).
- **Transformations** run **after** the query returns, e.g., `Reduce`, `Organize fields`, `Labels to fields`, `Join by field`.
- **Visualization=Table** is the final presentation.

A simple snapshot Table rarely needs many transformations: **Instant + Table** is sufficient.

### 13.2. Reduce Series to Rows on Range Data

To build a "max CPU per host over six hours" table from multiple Range series:

```promql
100 *
(
  1 -
  avg by (cluster,instance) (
    rate(node_cpu_seconds_total{
      mode="idle"
    }[$__rate_interval])
  )
)
```

Choose Type **Range**, then in the Table panel use Transformations → **Reduce** → **Series to rows** (exact name/UI varies by Grafana version) with calculations `Last`, `Max`, `Mean`.

The result can be one row per series with the time column removed and summary columns added. Clearly label it **"Max of returned points"** rather than calling it continuous max across all measurements if the query step is coarse.

### 13.3. Labels to Fields Makes Labels Readable as Columns

With an Instant Table on `up`, Grafana generally includes label data. If the default query Format/transform packs labels into an unwanted cell, use **Labels to fields** to split `job`, `instance`, and `cluster` into columns, then **Organize fields** to rename, reorder, or hide unneeded fields.

If a Grafana variable uses `namespace` while a panel groups by `kubernetes_namespace`, transformations cannot guess they mean the same label; align the query/source.

### 13.4. Joining Data Frames Requires a Key

When combining two Instant queries into one table:

```promql
node_memory_MemTotal_bytes{job="node-exporter"}

node_memory_MemAvailable_bytes{job="node-exporter"}
```

You can use the **Join by field** transformation on an appropriate identity key (e.g., `instance` plus `cluster` when fields are structured accordingly), or write a **single PromQL expression**:

```promql
100 * node_memory_MemAvailable_bytes
/
node_memory_MemTotal_bytes
```

PromQL division is usually simpler when both metrics share matching labels. Joining solely on `instance` across multiple clusters can cross-multiply rows; verify uniqueness before using Join.

### 13.5. Multi-Row Time Tables Do Not Always Need Reduce

If the question is "how did `up` change every minute?", keep Type Range and the **Time field** rather than reducing to Last and losing all history. That is why you must lock down **what one row represents** before configuring:
- One row per **current target** → Instant.
- One row per **target × timestamp** → Range, keeping Time.
- One row per **target with historical summary** → Range+Reduce or Instant+range function.

## 14. Heatmaps, Histograms, and Exemplars

### 14.1. Heatmaps Answer a Different Question than p95 Time Series

A **p95 Time series** returns an estimated quantile at each evaluation time, such as `0.5s`. A **histogram Heatmap** displays **observation density across latency buckets over time**. Both require **Range** to show progression over time.

With classic histogram metric `http_request_duration_seconds_bucket`:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    service="checkout"
  }[$__rate_interval])
)
```

When selecting **Format=Heatmap**, the Grafana Prometheus query editor handles histograms by **converting cumulative buckets into independent buckets** and sorting by `le`. The Heatmap panel colors bucket/time-slice density. Verify against your Grafana/backend version because schemas/supported samples may differ.

### 14.2. Avoid Mistakenly Summing Cumulative Buckets

Classic `*_bucket{le="0.5"}` already includes all observations ≤0.5s. `*_bucket{le="1.0"}` includes observations ≤0.5s as well, not just the `(0.5, 1]` interval. Feeding cumulative bucket values directly into a heatmap without converting to non-cumulative skews colors and distorts the distribution.

**Format=Heatmap** is designed to handle this case. Do not both compute manual bucket differences and enable a formatter that converts cumulative to non-cumulative, or you will double-convert.

### 14.3. Native Histograms Differ from Classic

Native histograms store the bucket layout inside a **histogram sample**, rather than separate float series split by an `le` label. Querying/displaying native histograms depends on the Prometheus/Grafana/backend version and sample-type support. **Do not** assume a Format=Heatmap query written for classic histograms works unchanged for native histograms.

When troubleshooting, first determine whether the input is classic `*_bucket` or a native sample metric, check your datasource version docs, and inspect the raw API response.

### 14.4. Exemplars Typically Require Type Range

Grafana can overlay exemplars on graphs when supported by instrumentation, Prometheus exemplar storage, and a tracing backend. **Grafana documentation confirms exemplars do not display with the Instant query type.** If a panel uses Type Instant and exemplar markers do not appear, that may be a query type limitation rather than a broken trace ID.

To drill down into a spike, use Range Time series/Heatmap as supported, enable Exemplars, and verify Prometheus `query_exemplars` and Tempo/Jaeger links are configured.

## 15. Query Cost, Cardinality, and Deliberate Use of `Both`

### 15.1. Estimating Range Query Points

For a **6-hour = 21,600-second** range and `step=30s`, there are approximately:

```text
21600 / 30 + 1 = 721 evaluation timestamps
```

With 300 series per timestamp, returned values are on the order of **721 × 300 = 216,300** (before staleness, label, or missing-data exceptions). This is an approximate point count, not exact for every query.

Instant with the same selector returns around **300 elements** at one timestamp, which can be much cheaper when only a snapshot is needed.

### 15.2. `Both` Adds Unnecessary Requests When Only Drawing a Chart

For a Time series using only Range, Type Both makes **an extra unused Instant request**. For a snapshot Table needing only Instant, Both generates an unused Range query. On a 50-panel dashboard, redundant requests can add significant load under continuous refresh.

**Choose Both** when:
- The same panel genuinely needs both **current snapshot** and **trend**.
- You have inspected data frames, reducers, and semantics and are not accidentally rendering duplicate fields.
- Query cost remains acceptable.

Do not use Both just because it is the default.

### 15.3. Reduce Load with Proper Labels and Aggregation

```promql
sum by (service) (
  rate(
    http_requests_total{
      cluster="prod-a",
      namespace="payments"
    }[$__rate_interval]
  )
)
```

is usually far lighter than returning every instance/route/status across multiple clusters for Grafana to aggregate client-side. Aggregating in PromQL reduces output series and leverages server processing, though it cannot cure excessive source cardinality if each labelset already produces millions of series.

### 15.4. Min Step and maxDataPoints

Increasing `Min step` reduces evaluation points on multi-day overview panels, but **reduces visibility into short spikes**. `maxDataPoints`/panel width also influences the step Grafana picks. Do not raise Min step indefinitely just to stop timeouts; first filter labels, reduce cardinality, and consider recording rules.

### 15.5. Recording Rules for Repeated Queries

If many panels continuously run:

```promql
sum by (cluster,service) (
  rate(http_requests_total[5m])
)
```

consider a recording rule storing:

```yaml
groups:
  - name: service-rates
    interval: 30s
    rules:
      - record: cluster_service:http_requests:rate5m
        expr: |
          sum by (cluster,service) (
            rate(http_requests_total[5m])
          )
```

Then Grafana queries the recording rule name with **Instant or Range depending on the panel**, not automatically Range just because recorded data spans time. Recording rules create new time series evaluated on a fixed interval and add storage series, so review cost, cardinality, and units.

### 15.6. Query Timeout Is Not No Data

If Grafana reports a timeout, query error, or "too many data points", Prometheus did not return zero. Check Query inspector, narrow the time range/labels, raise step appropriately, and inspect datasource/auth/limits and Query stats. **Do not convert HTTP errors into 0 in a Stat panel.**

## 16. Designing a Prometheus Dashboard: Choosing Type per Panel

Suppose the `checkout` team has Prometheus scraping the application, Node Exporter, and HTTP metrics. The dashboard must answer both current-state and trend questions.

### 16.1. Six-Panel Design Table

| Panel | Question | Main PromQL | Type | Visualization |
| --- | --- | --- | --- | --- |
| A. Targets DOWN | Which targets are failing scrapes? | `up{job="checkout"}==0` | Instant | Table |
| B. Requests/s | How did traffic vary over 6h? | `sum by(service)(rate(http_requests_total[$__rate_interval]))` | Range | Time series |
| C. Total UP targets | How many targets are UP at the end of the range? | `sum(up{job="checkout"})` | Instant | Stat |
| D. Current CPU | Which instance uses the most CPU? | `rate(process_cpu_seconds_total[5m])` | Instant | Bar gauge |
| E. p95 latency 6h | When did p95 increase? | `histogram_quantile(0.95,sum by(le,service)(rate(duration_bucket[$__rate_interval])))` | Range | Time series |
| F. CPU 24h min/max/last | How did each instance vary? | CPU utilization ratio | Range + Reduce | Summary Table |

Each panel also needs a clear data source, time range, unit, legend, variable scope, thresholds, and missing-data policy.

### 16.2. Panel A: Target Down Table Does Not Need Range

```promql
up{job="checkout"} == 0
```

**Instant/Table** returns one row per target currently known by Prometheus to be DOWN. If Range is used and the table includes timestamps, a target that was DOWN 5 minutes ago but is now UP still appears in the historical table—appropriate for an **incident history panel**, but wrong if the title says "Targets DOWN now".

### 16.3. Panel B: Requests/s Trend Must Not Use Raw Counter

```promql
sum by (service) (
  rate(http_requests_total{
    service="checkout"
  }[$__rate_interval])
)
```

**Range/Time series**, unit requests/s. Plotting raw `http_requests_total` yields an ever-growing cumulative line that drops to 0 on restart; that is not traffic rate. Use `rate` on the Counter and sum the rates to handle per-instance resets.

### 16.4. Panel C: Current Stat and Inventory Check

```promql
sum(up{job="checkout"})
```

**Instant/Stat**. If you need the count of **discovered targets** rather than only UP ones:

```promql
count(up{job="checkout"})
```

Place two Stat tiles side by side, and add an inventory source if comparing against desired replicas. Do not divide `sum(up)` by desired replicas without confirming service discovery found all targets.

### 16.5. Panel D: Per-Instance Bar Gauge with Accurate Unit

```promql
rate(process_cpu_seconds_total{
  job="checkout"
}[5m])
```

**Instant/Bar gauge**, legend `{{instance}}`, unit CPU cores. A value of 2.5 means the process uses 2.5 CPU cores, not 2.5% of the host. If you need a percentage, choose a denominator (quota/cores) that actually answers the question.

### 16.6. Panel E: p95 Trend and Metric Type

```promql
histogram_quantile(
  0.95,
  sum by (le,service) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
)
```

**Range/Time series** for classic histograms, keeping `le` before quantile. Unit seconds. If the backend emits native histograms, use the matching formula instead of assuming `*_bucket` exists.

### 16.7. Panel F: Tables from Range Must Name the Reducer Explicitly

Use the CPU utilization Range query as in Section 11, reduced to one row per instance with `Last`/`Min`/`Max` via Transformations. Name the columns:
- CPU at last available point (%)
- Min of returned points (%)
- Max of returned points (%)

Do not label `Last not null` as "current" when the backend may have lost metrics for the past half hour. Add a sample freshness column from an Instant query or a separate panel.

### 16.8. Design Conclusion

**Series units and scope do not change just because Type changes**, but the output frame, evaluation timestamps, and point count do. Reviewers should know why each panel uses Instant or Range and why Both is not left on by default.

## 17. Self-Guided Lab: One PromQL Under Instant and Range

This lab requires no config changes or custom exporters. You only need Grafana with a working Prometheus data source, or you can use the Prometheus expression browser and API. If Prometheus has no targets yet, use the `vector()` expressions below to inspect both Types' behavior.

### 17.1. Step 1 — Reading a Constant

Run:

```promql
vector(5)
```

**Type=Instant:**
- An instant vector with one empty-label element and value 5 at the end of the range.
- Table has one row; Stat displays 5.

**Type=Range:**
- Each evaluation step produces a sample with value 5.
- Time series draws a constant line at y=5 across the time range.
- This data is **computed by the query**, not samples scraped from an exporter into TSDB.

**Ask yourself:** With the exact same PromQL, why is the result once a single-value table and once a series over time? Answer: Type determines **how many timestamps are evaluated**, without changing `vector(5)`.

### 17.2. Step 2 — Verifying Timestamps with `vector(time())`

```promql
vector(time())
```

**Instant:** the value is the Unix timestamp (seconds) at evaluation time—just one point.

**Range:** each step gets a different Unix timestamp value, forming a linearly increasing line over time; the X-axis timestamp and the sample value in seconds have a direct relationship. For readability, use Table with Time/Value columns and do not attach a "requests/s" unit.

Note: `time()` is a scalar; `vector(time())` converts it into an instant vector. No real scraped backend metric is required to generate this data.

### 17.3. Step 3 — Checking Real `up` If Targets Exist

Run:

```promql
up

count by (job) (up)

sum by (job) (up)

sum by (job) (up == bool 0)
```

With **Instant/Table**, you see an `up` snapshot per job/instance; `count` gives targets with series; `sum(up)` gives UP count; `sum(up==bool 0)` gives DOWN count among present targets.

With **Range/Time series**, the same aggregations produce target-count history at each evaluation step.

If the system has no `up` or cannot scrape targets, do not alter production configs just for the lab; stick to the `vector()` steps or use an authorized lab environment.

### 17.4. Step 4 — Distinguishing a Five-Minute Window from Type Range

```promql
avg_over_time(up[5m])
```

Try in **Instant/Table**: each target gets one value equal to **the average of `up` samples over the 5 minutes before evaluation time**. It is not automatically a user-facing availability SLI.

Try in **Range/Time series**: a 5-minute average **at each step**, showing rolling scrape health averages. The meaning of `[5m]` has not changed—the expression is simply evaluated repeatedly.

**Question:** Does "5 minutes" change to "6 hours" when the dashboard selects Last 6h? No. Last 6h is the span of query timestamps; `[5m]` remains the window at each evaluation step.

### 17.5. Step 5 — If a Real Counter Exists, Try `rate`

Common example metric:

```promql
process_cpu_seconds_total

rate(process_cpu_seconds_total[5m])

rate(process_cpu_seconds_total[$__rate_interval])
```

The last expression runs only in **Grafana after macro interpolation**. If using the Prometheus expression browser, replace `$__rate_interval` with a range literal such as `[5m]`.

In Instant, `rate` yields an **estimated CPU cores value at the final timestamp** over a five-minute window. In Range, it yields **CPU cores history** across steps. If the Counter is absent or lacks at least two samples, `rate` can return empty; do not call that 0 CPU.

### 17.6. Step 6 — Comparing the Range Last Point Against Instant

Pick a stable expression such as:

```promql
count(up)
```

In Grafana:
1. Create panel A: Type Instant, Format Table or Stat.
2. Create panel B: Type Range, Format Time series.
3. Set the same datasource, dashboard time range, and label scope.
4. Open Query inspector and record Instant's timestamp and Range's **last evaluated timestamp**.
5. If they match, compare values. If they differ, check step alignment and scrapes occurring in between.

**Expected result:** The same expression at the same timestamp over the same data produces the same aggregate value. Differences between query steps can come from different evaluation timestamps, not from "Grafana Instant calculating wrongly".

### 17.7. Step 7 — Calling the API Directly to Verify Shape

Instant:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(5)' \
  --data-urlencode 'time=2026-12-06T00:00:00Z'
```

Range:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(5)' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:03:00Z' \
  --data-urlencode 'step=1m'
```

Adjust URL/time to your environment. **Expected:** Instant returns `resultType=vector` with one value; Range returns `resultType=matrix` with four timestamps (00:00, 00:01, 00:02, 00:03) when the API covers the full span. This lab does not run commands automatically; execute them yourself in an authorized environment.

### 17.8. Step 8 — Deliberately Testing Type/Format Mistakes

- Switch a Time series panel from Range to Instant. Observe a single point / missing trend; if your Grafana version shows an insufficient-data message, read the panel notice.
- Switch a snapshot Table from Instant to Range. Observe the Time field and multiple rows if format/transformations allow.
- Switch a Stat from Instant to Range and pick the **Max** reducer. Did the current value change? If so, that is the peak within the Range data, not a snapshot.
- Select Both and inspect Query inspector: are both Instant and Range queries/requests sent?
- Set Min step very large and zoom into a spike; observe dropped points or shifted timestamps.

### 17.9. Lab PASS Criteria

| Step | Passing Condition |
| --- | --- |
| Instant `vector(5)` | One value 5, no history |
| Range `vector(5)` | Multiple points equal to 5 along the time axis |
| Instant `vector(time())` | One numeric timestamp |
| Range `vector(time())` | Values change according to evaluation timestamps |
| Instant `up` (if present) | One sample per target at evaluation time |
| Range `up` (if present) | Multiple samples/target by step |
| Instant vs. Range last | Identical when evaluation timestamp and data match |
| Query inspector | Clearly shows Type, start/end/step/time, and interpolated query |
| Reducer | Can explain which points Last/Max/Mean aggregates over |
| No data | Not turned into a 0 sample by default |

If a Prometheus datasource is missing or you lack access to Query inspector, record **INSUFFICIENT_DATA** for infrastructure-dependent steps; do not declare the whole lab PASS.

## 18. Scenario Exercises with Answers

### Exercise 1 — Current-State Table

The team needs a table of Pods with `up=0` right at the end of the time range. Which Type should they choose?

**Answer:** **Instant + Table** with `up{job="checkout"}==0` and Format=Table. Use Range only when the goal is state history. Note that a Pod removed from discovery may no longer have `up`, so check inventory when coverage is needed.

### Exercise 2 — Six-Hour CPU Line

A Time series panel uses Type=Instant with query `rate(process_cpu_seconds_total[5m])`. Why is no full graph displayed?

**Answer:** Instant evaluates only one timestamp, so there is no historical series to plot. Choose **Range + Time series**. `[5m]` is only the rate window; it does not request six hours of history.

### Exercise 3 — "Instant" Yet `rate[5m]` Still Returns Data

A learner says "Instant queries cannot use `[5m]` because that is a Range query". Is that true?

**Answer:** **False.** `rate(counter[5m])` takes a **range vector input** and returns an instant vector. Type Instant evaluates that expression once at the end timestamp. Type Range evaluates that expression multiple times across timestamps.

### Exercise 4 — Table Has 500 Rows for One Target

An `up` table suddenly shows many rows for the same `instance` after switching Type from Instant to Range.

**Answer:** Type Range creates multiple evaluation timestamps. For a current-state table, switch back to Instant. For history, keep Range and show the Time column; for one row per instance with Last/Min/Max, use Reduce/transformations intentionally.

### Exercise 5 — Top 5 Becomes 18 Series

Query:

```promql
topk(5, rate(process_cpu_seconds_total[5m]))
```

in a Range Time series displays 18 different labels over a day.

**Answer:** `topk(5)` re-runs at every step, so which instances enter the top 5 can change. More than 5 **distinct series across the full range** can appear, even though each step picks at most 5. For the **current** top 5, use an Instant Table.

### Exercise 6 — Stat Last Not Null When Target Disappears

Host CPU has stopped scraping for 30 minutes, yet a Stat using Range+Last not null still shows 45%.

**Answer:** The reducer picks the last valid value in the range data, which can be very old. If the goal is current state, consider an Instant query and stale/No data alerting, or display sample freshness. Do not read 45% as current CPU when the source is gone.

### Exercise 7 — Peak Stat vs. Current Stat

A Stat using Range+Max over 24h shows 99%, while Instant with the same query shows 40%. Is there a contradiction?

**Answer:** No. Range+Max is the **peak among queried points**, while Instant is the **value at the last timestamp**. The two panels measure different quantities; titles should distinguish "Peak last 24h" from "Current".

### Exercise 8 — When to Choose Both?

A dashboard has 60 Time series panels, all using Type Both while only plotting history.

**Answer:** Switch every history-only panel to **Range**; Both executes an unnecessary extra Instant request. Use Both when a single query genuinely needs snapshot + trend and you have verified data frames and cost.

### Exercise 9 — Confusing Format and Type

Someone sets **Format=Table** and assumes Grafana definitely sends an Instant query.

**Answer:** False. **Format** controls representation, while **Type** controls Instant/Range/Both. Check both in the query editor and verify the real request in Query inspector.

### Exercise 10 — 5m Window and 24h Dashboard

Does `rate(counter[5m])` on a Last 24h dashboard mean "compute requests across all 24h"?

**Answer:** No. In a Range query, each point is the **rate over a 5-minute window looking back from that timestamp**. Dashboard Last 24h only determines the range of evaluation timestamps. For total increase across the full range in one tile, Instant + `increase(counter[$__range])` can be used when the definition fits.

### Exercise 11 — 10m Query Step Hides a 2-Minute Outage

A Grafana Range query of `up` over 7 days with a 10-minute step looks continuous and misses a 2-minute target DOWN event.

**Answer:** The outage may fall completely between two evaluation timestamps. Narrow the time range and reduce step to investigate, or use alerts, recording metrics, or separate historical event logs. You cannot reconstruct every short event from coarsely queried points.

### Exercise 12 — Rate Macro with 60s Scrape

Scraping runs every 60s, but the Grafana datasource Scrape interval is set to 15s. `rate(metric[$__rate_interval])` occasionally returns No data.

**Answer:** `$__rate_interval` relies on the scrape interval configured in Grafana/Min step; if set too low, the window may lack enough samples. Set Scrape interval to match Prometheus or set an appropriate per-query Min step; inspect `count_over_time` and Query inspector.

### Exercise 13 — Different Values Between Instant and Range Last Point

With the same expression across two panels, Instant gives 100.7 while Range's last point gives 99.8.

**Answer:** Check timestamps: Instant may evaluate at dashboard end while Range was aligned to step and ended earlier. Also check datasource, dashboard variables, backend HA dedup, and sample changes. Only call it a semantic discrepancy when comparing at the **exact same evaluation timestamp**.

### Exercise 14 — Doubled Percent

A query returns `100*(errors/requests)` with value 2.5, and the Grafana panel uses unit Percent (0.0–1.0) and shows 250%.

**Answer:** The query is already on a 0–100 scale. Switch the panel unit to Percent (0–100) or drop `* 100` in PromQL. This is not an Instant/Range bug.

### Exercise 15 — Empty Table Turned Into "0 Errors"

An Instant table `http_errors_total{...}` is empty; a transformation fills zero automatically.

**Answer:** There is not enough evidence to claim zero errors. The metric may not have been emitted yet, the selector may be wrong, the exporter may be down, or the target may be stale. Check `up`, raw Counter, metric names/labels, traffic denominator, and missing-data policy.

### Exercise 16 — Heatmap Has Only One Column

A histogram Heatmap is set to Type=Instant.

**Answer:** Instant has only one evaluation timestamp, so there is no distribution history. Switch to **Range + Heatmap** with properly formatted histogram metrics, and check `le`/bucket schema and cumulative→non-cumulative conversion.

### Exercise 17 — Grafana `All` Variable Slows Queries

Variable `service` selects "All", and selector `service=~"$service"` slows the dashboard down.

**Answer:** The query may expand to many services/series. Inspect the interpolated query in Query inspector, filter by cluster/namespace, limit selections or raise aggregation level, and consider recording rules. Do not blame Type=Range before checking scope and cardinality.

### Exercise 18 — Memory Low-Watermark Table

You want one row per instance showing the **lowest available memory in 24h**, without needing per-minute history. Which design should you pick?

**Answer:** Use **Instant + `min_over_time(node_memory_MemAvailable_bytes[24h])`** with bytes/MiB unit, giving one sample per instance. Range + Reduce=Min can also display a table, but risks missing values between query steps; explain the difference clearly.

### Exercise 19 — Range Max CPU Table with `Min step=1h`

A dashboard labeled "CPU peak 24h" uses Range step 1h and gets only 25 values. Could it miss a 2-minute spike?

**Answer:** Yes. The max of retrieved points is only the max **across those 25 evaluation points**, with no guarantee of capturing the peak of all raw samples. Use finer resolution, a recording metric, or a properly scoped range/subquery function for a more accurate peak.

### Exercise 20 — Semantics of `Both`

A learner thinks `Both` merges Instant and Range into a "more reliable" PromQL result.

**Answer:** No. Both simply executes **two request types** for display purposes. It does not change the semantics of `sum`, `rate`, or `histogram_quantile`. Choose Both when both data shapes are needed and the cost is acceptable.

## 19. Diagnostic Runbook When a Table or Chart Is Wrong

### 19.1. Common Error Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Time series shows only one point | Type Instant | Switch to Range; inspect time range/step |
| Table has too many Time rows | Type Range on a snapshot task | Switch to Instant or Reduce as intended |
| Stat shows old numbers when target is stale | Range + Last not null | Try Instant; check sample freshness and `up` |
| Stat Max is larger than Instant | Historical max differs from current | Title accurately; pick the right reducer |
| Two panels with same query have different final values | Instant and Range differ in evaluation timestamps | Compare Query inspector: time/start/end/step |
| `rate` shows No data at various zoom levels | `$__rate_interval` calculated from wrong scrape interval | Update datasource Scrape interval/Min step |
| Zooming out hides short spikes | Coarse step or long rate window smoothing | Inspect via Query inspector, zoom into incident window, check raw |
| Target DOWN table is empty even though a replica vanished | Target removed from discovery, no `up=0` | Check expected inventory, `absent`, target API |
| Range `topk` table has more than k series | Top k changes per timestamp | Use Instant for current ranking |
| Heatmap distribution looks wrong | Cumulative buckets/format or histogram type mismatch | Check Format Heatmap, `le`, and backend |
| Exemplars do not appear | Type Instant or missing support | Use Range; verify exemplar setup |
| Grafana reports timeout | High cardinality, dense Range, Both requests | Filter labels, raise step carefully, check Stats |
| Literal `$__rate_interval` errors in Prometheus UI | Macro not interpolated by Grafana | Replace with a literal like `[5m]` when testing directly |
| Repeated or missing legend names | Output lacks labels used in legend | Check `by(...)` and raw labelsets |
| Table join multiplies rows | Non-unique join key | Use full identity (cluster/instance/...) or a single PromQL query |
| Panel shows 0 when source is empty | Transformation/zero fallback | Inspect raw API; never treat No data as zero |
| Too many queries after deploy | Default Type Both across panels | Switch to Range or Instant per question |
| 5s refresh does not yield new points | 30–60s scrape interval | Match refresh to scrape and SLO needs |
| Error ratio shows 250% instead of 2.5% | Percent (0–1) vs. PromQL `*100` | Define ratio/percent once |
| Native histogram panel renders nothing | Query/Format version lacks sample support | Check client/backend/Grafana version |

### 19.2. 12-Step On-Call Procedure

1. **State the panel's question:** current snapshot, trend, historical summary, or distribution?
2. **Check visualization** and the corresponding query **Type/Format**; do not rely on defaults.
3. **Open Query inspector** to read PromQL after variable interpolation, time range, evaluation time, and actual step.
4. **Verify datasource/backend:** raw Prometheus, Thanos, Mimir, or remote query with different dedup?
5. **Run the Instant expression** on the Prometheus API at a specific timestamp; inspect labelsets/resultType.
6. **Run the Range expression** over the same span with explicit `step`; inspect matrix resultType and point count.
7. **Compare timestamps:** do Instant and Range's last point actually share the same evaluation time?
8. **Separate the windows:** check `scrape_interval`, `[5m]` or `$__rate_interval`, `step`, and refresh.
9. **Check raw metrics/samples:** `up`, `count_over_time`, Counter/Gauge/Histogram type, staleness.
10. **Check transformations/reducers:** is it using Last not null, Max, Mean, or converting No data to zero?
11. **Cross-check one scenario:** logs, inventory, raw Counter delta, or another metric with matching unit/scope.
12. **Document conclusion:** fix Type, Format, query/labels, time range/step, transformations, or datasource; re-verify after the change.

### 19.3. Debug Ticket Template

```text
PANEL_TITLE:
BUSINESS_QUESTION:
VISUALIZATION:
PROMETHEUS_DATASOURCE:
GRAFANA_QUERY_TYPE: Instant | Range | Both
GRAFANA_QUERY_FORMAT: Time series | Table | Heatmap
PROMQL_AFTER_VARIABLE_INTERPOLATION:
DASHBOARD_START_UTC:
DASHBOARD_END_UTC:
INSTANT_EVALUATION_TIME:
RANGE_STEP:
RATE_WINDOW:
SCRAPE_INTERVAL:
SERIES_COUNT:
RESULT_TYPE: vector | matrix | scalar | error
OUTPUT_UNIT:
LABEL_IDENTITY:
REDUCE_CALCULATION:
NO_DATA_POLICY:
BASELINE_SOURCE:
OBSERVED_DISCREPANCY:
DECISION: PASS | NEEDS_FIX | INSUFFICIENT_DATA
```

**Never mark PASS** simply because a chart looks nice. Prove the data has the right Type, timestamps, units, labels, and business objective.

## 20. Pre-Production Panel Checklist

- [ ] Clearly identified whether the question is "current snapshot" or "history/trend over time".
- [ ] **Type=Instant** when only a single timestamp is needed; avoid default Both unless needed.
- [ ] **Type=Range** when a multi-timestamp series is needed for charts.
- [ ] **Type=Both** only when both snapshot and trend are needed; cost of two requests verified.
- [ ] Selected **Format=Table**, **Time series**, or **Heatmap** matching the visualization.
- [ ] Current-state tables are not unintentionally turned into thousands of rows by Range.
- [ ] Historical tables retain the Time column or reduce cleanly for the question.
- [ ] Current Stat/Gauge/Bar gauge tiles do not accidentally pull historical Max/Mean.
- [ ] If Stat uses Last not null, the risk of showing stale data is accounted for.
- [ ] Instant values at the end of the time range are clearly documented, not assumed to always be "now".
- [ ] Verified `/api/v1/query` returns a snapshot vector and `query_range` returns a historical matrix.
- [ ] `rate[5m]` window is distinguished from query step and dashboard range.
- [ ] `$__rate_interval` uses the scrape interval/Min step matching the underlying source.
- [ ] `$__interval`/`$__range` are used as intended and not copied verbatim into Prometheus rules.
- [ ] Query Range step fits the outage duration being observed and backend cost.
- [ ] Refresh interval is not needlessly shorter than the scrape cadence.
- [ ] Multi-value/All variables interpolate cleanly with `=~` and do not unintentionally broaden scope.
- [ ] Legends reference labels that still exist after aggregation.
- [ ] Output units are req/s, %, bytes/MiB, seconds/ms, or CPU cores matching the formula.
- [ ] Classic histograms retain `le` for quantiles; Heatmaps do not double-count cumulative buckets.
- [ ] Native histogram support is verified across Grafana and the backend.
- [ ] Exemplars are only expected on panels/query Types supporting Range with an exemplar pipeline configured.
- [ ] Distinguished 0, No data, stale, NaN/Inf, and query error.
- [ ] `up==0` tables are not used as proof that all expected targets exist in discovery.
- [ ] Checked `Reduce`, `Labels to fields`, `Organize fields`, and `Join` transformations.
- [ ] Avoided dynamic labels like request/user IDs that cause high cardinality.
- [ ] Considered recording rules if many panels run the same expensive expression.
- [ ] Query inspector checked for time/start/end/step and interpolated query.
- [ ] Verified against a hand calculation or independent reference source at matching timestamp/scope.
- [ ] Panel documented: owner, question, query, Type/Format, units, labels, window, missing-data policy.
- [ ] Tested under normal state, outage/No data, and historical dashboard time ranges.
- [ ] If data or backend access is lacking for testing, record **INSUFFICIENT_DATA** rather than PASS.

## 21. Official References

- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): **Type Instant/Range/Both**, **Format Time series/Table/Heatmap**, Min step, Exemplars, Builder/Code, and Query inspector.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): Scrape interval, query timeout, Prometheus-compatible backends, and data source options.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__interval`, `$__rate_interval`, `$__range`, label/multi-value variables, and scrape interval settings.
- [Grafana — Prometheus troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): No data errors, slow queries, discrepancies, and Exemplars limitation with Instant.
- [Grafana — Time series](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): how timestamped data is displayed on charts.
- [Grafana — Table](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/): data columns, cell options, sparklines, and limits.
- [Grafana — Stat](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/): reducers, current value, sparklines, and display calculations.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Reduce, Series to rows, Labels to fields, Join by field, and Organize fields.
- [Grafana — Heatmap](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/): histogram distributions over time and buckets.
- [Grafana — Histograms and heatmaps explained](https://grafana.com/docs/grafana/latest/fundamentals/intro-histograms/): cumulative/pre-bucketed and histogram heatmap semantics.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vectors, range vectors, staleness, lookback, evaluation timestamps, and `offset`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query` and `/api/v1/query_range`, time/start/end/step parameters, and vector/matrix responses.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, comparison, vector matching, and `topk`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `avg_over_time`, `min_over_time`, `count_over_time`, and `histogram_quantile`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): materializing repeated queries to reduce load.
- [Prometheus — Instrumentation naming practices](https://prometheus.io/docs/practices/naming/): label and unit design, avoiding cardinality explosion.
