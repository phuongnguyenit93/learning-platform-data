# When to Use Time Series for Time-Varying Data in Grafana?

## 1. Objective: Choose a Chart Because the Question Needs a Time Axis

**Time series** is the right visualization when you want to observe **a numeric quantity changing over time**. For example: did checkout traffic drop after a deployment, at what minute did the error rate start rising, how long did elevated p95 latency last, or did memory usage trend upward over several hours? Time series places **time on the horizontal axis** and **the measured value on the vertical axis**, revealing trends, spikes, cycles, and missing-data intervals.

In the **Time Series Charts** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, learners design Grafana dashboards to query metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; combining Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, learners can:

1. Determine when **Time series** is more appropriate than **Stat**, **Table**, **Bar chart**, **Logs**, **State timeline**, or **Trace view**.
2. Verify that data has a **timestamp** field, a **number** value, and a reliable series identity.
3. Choose the right expression for counters, gauges, and histograms instead of plotting raw metrics alone.
4. Choose Range/Instant, time range, step, unit, legend, axes, missing-point display, and thresholds.
5. Use Time series to identify an anomalous period, then drill down into logs/traces without mixing up semantics.

> **Principle:** Use Time series when **the shape of change over time** helps the viewer make a decision. If you only need a single latest number, a list of records, or the execution path of one request, another visualization is usually more suitable.

## 2. What Data Structure Fits Time Series?

A point in a time series must have at least:

- **Time (timestamp):** the time a sample was recorded or the time a query was evaluated.
- **Value:** a numeric quantity with a clear unit, such as requests/s, seconds, bytes, or a 0–1 ratio.
- **Series identity:** the metric name, label set, or field name identifying the object and quantity.

Suppose a query calculates the request rate of two services:

| Time (UTC) | service | requests_per_second |
|---|---|---:|
| 03:00 | checkout | 110 |
| 03:01 | checkout | 118 |
| 03:02 | checkout | 123 |
| 03:03 | checkout | 79 |
| 03:00 | catalog | 82 |
| 03:01 | catalog | 84 |
| 03:02 | catalog | 80 |
| 03:03 | catalog | 81 |

Grafana can plot **two separate series**: checkout and catalog. The checkout line shows the drop at 03:03; a table with only the latest values (79 and 81 requests/s) cannot convey that.

```mermaid
flowchart LR
    S[Application / exporter / collector]
    D[(Prometheus or metric source)]
    Q[Query in Explore/Panel<br/>filter, calculate, group]
    F[Data frame<br/>Time, Value, labels]
    P[Time series<br/>trends, spikes, gaps]
    S --> D --> Q --> F --> P
```

**A table with a timestamp is not necessarily a numeric time series.** A log list containing `timestamp` and `message` is event data; to represent "error logs per second," you must **count/compute a rate over time**. Spans within a Tempo trace have timestamps, but they fit **Trace view/waterfall** better than a line representing service-wide p95.

### 2.1. Long Format, Wide Format, and Series Identity

Grafana uses **data frames** with typed fields. Data can be in **long** format (`Time, service, Value`) or **wide** format (`Time, checkout, catalog`). When converting through transformations such as Prepare time series, Labels to fields, or Convert field type (if supported by the plugin/version), verify that:

- `Time` has been parsed as a **time field**, not a string that looks like a date/time.
- Values are **numbers**, with the same unit within each series.
- Labels distinguishing service/pod/route are preserved properly so two objects are not merged by mistake.
- Misaligned or missing timestamps are handled intentionally.
- History is not inferred from a table that holds only **a single snapshot**.

If a source only has `service=checkout, cpu=0.8` at the current moment and does not store history, switching the visualization to Time series **cannot produce a 24-hour CPU chart**.

## 3. Selection Matrix: Time Series vs. Alternative Panels

| Operational Question | Appropriate Visualization | Reason |
|---|---|---|
| "When did checkout traffic drop after deploy?" | **Time series** | Need to see the trajectory before/after the marker |
| "How long did the 5xx error rate spike last before recovering?" | **Time series** | Need the trend and duration of the spike |
| "How did p95 latency change over six hours?" | **Time series** | Need to track the quantile across windows |
| "Did memory increase steadily over a full day?" | **Time series** | A gauge with history shows the trend |
| "How many pods are currently Ready?" | **Stat**; Time series if history matters | Latest count vs. progression over time are two different questions |
| "Top 10 services by requests/s right now?" | **Table or Bar chart** | Focuses on comparing entities, not a time axis |
| "Latest ERROR log records?" | **Logs or Table** | Need the content of individual events |
| "When did the pod transition Pending → Running?" | **State timeline** | Discrete states, not continuous numeric values |
| "Which span slowed down a specific request?" | **Tempo Trace view** | Need the span tree and waterfall |
| "Total error logs per 1-minute bucket?" | **Time series as bars** or time-bucketed Bar chart | Need numeric counts aggregated per bucket |

**Ask yourself:** If removing the time axis causes the on-call engineer to **lose critical information**, Time series may be the right choice. If time is merely metadata on a record (such as a log event with a message), prefer displaying the records.

### 3.1. Patterns Well Represented by Time Series

**Trends:** queue depth gradually climbing when workers slow down; RAM rising steadily over many hours.

**Spikes:** HTTP 5xx surging right after a deployment or p95 latency spiking.

**Cycles:** peak-hour traffic patterns, scheduled batch jobs.

**Recovery time:** visible from when an anomaly starts, peaks, and returns to baseline.

**Telemetry gaps:** series losing points due to scrape/ingest interruption, which may itself be a signal requiring attention.

**Correlation:** multiple lines shifting near the same timestamp, forming an investigation hypothesis. **Temporal correlation does not prove causation.**

## 4. Handle Metric Types Properly Before Plotting

Time series only plots **the values returned by the query**. A query can execute successfully while still measuring the wrong business meaning.

| Data Type | Meaning | Common Query | What Not to Do |
|---|---|---|---|
| **Counter** | Cumulative total, can reset on restart | `rate()` for per-second rate, `increase()` for growth within a window | Call a raw counter total `requests/s` |
| **Gauge** | Current value, can go up or down | Plot directly, or `avg_over_time`/`max_over_time` | Treat an old gauge as the latest number; take `rate()` on every gauge |
| **Classic histogram** | Cumulative `_bucket` counters with `le` label | `histogram_quantile` over bucket rates | Average per-pod p95 values and call it service-wide p95 |
| **Native histogram** | Native histogram format, if supported by backend | Expression matching data type and version | Apply the classic formula to a metric without bucket series |
| **Summary** | Sum/count and optionally client-side quantiles | Rate of sum/count for average when valid | Aggregate/average instance quantiles to get an overall quantile |

### 4.1. Throughput: From Counter to Requests/s

Suppose an application instruments the counter `http_requests_total` with labels `service`, `environment`:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

The result is **requests/second** estimated over a sliding window, suitable for **Time series**. You must run `rate()` **before** `sum()` to handle counter resets per series before aggregating. `$__rate_interval` is determined by Grafana based on the Prometheus query context and scrape/resolution configuration; verify the statistical target and actual scrape interval before relying on the result.

If you only plot:

```promql
sum(
  http_requests_total{service="checkout",environment="prod"}
)
```

you are plotting the **cumulative total of currently present instances**, not the rate; the number can drop due to counter resets or changes in the instance set. A rising curve does not prove traffic is increasing.

### 4.2. HTTP 5xx Ratio: Combine Compatible Numerator and Denominator

```promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod", status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[$__rate_interval])
)
```

The result is a **ratio** in the range 0–1 when the numerator is a subset of the denominator and data is valid; for example, `0.025` equals **2.5%**. In Grafana, select the unit **Percent (0.0–1.0)**. If the expression already multiplies by 100, select **Percent (0–100)**; avoid scaling twice.

Limitations of this indicator:

- Requires the same population (same HTTP instrumentation, environment, time window, and matching labels).
- Does not automatically cover requests failing before reaching the HTTP server, such as ingress errors if not measured there.
- Zero total traffic, missing series, or scrape interruptions can prevent the query from returning useful values.
- **No data does not mean 0% errors.**

### 4.3. p95 Latency: Classic Histogram

Given a classic histogram metric `http_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout", environment="prod"
      }[$__rate_interval]
    )
  )
)
```

The output unit is **seconds**. This is an **estimated p95 over the window** from histogram buckets; it is neither the maximum duration nor the duration of an individual request. To break down by route, you can preserve the label in the aggregation `sum by (le, route)` if buckets are compatible. **Do not average individual pod p95 values and call that the service-wide p95.**

### 4.4. Gauge: Queue Depth and Utilization

Suppose `checkout_queue_depth` is a gauge counting waiting items across shards:

```promql
sum(
  checkout_queue_depth{service="checkout",environment="prod"}
)
```

The result is **items at each evaluation timestamp**, which is valid if shards are independent and do not double-count work. Plot Time series to watch the queue build up; use Stat when you only need the most recent number. Do not rename the result to `items/s`.

For `rate(container_cpu_usage_seconds_total[5m])`, the output is **CPU cores**, because it is CPU-seconds/second. A result of `0.8` does not automatically mean **80% CPU**; you need to determine the proper capacity/quota denominator before calculating a percentage.

## 5. Prometheus Range vs. Instant: Same Formula, Different Question

| Query Type | How It Evaluates | Typical Appropriate Visualization |
|---|---|---|
| **Range** | Evaluates the same expression at multiple timestamps between From/To at a step | Time series to view history |
| **Instant** | Evaluates the expression once at the evaluation time | Stat/Table to compare values at a single point in time |

An Instant query containing `rate(counter[5m])` **still uses counter samples across 5 minutes** for the calculation, but evaluates only once. A Range query evaluates at many timestamps; each point can depend on samples **prior to that timestamp** rather than being an independent observation at a single millisecond.

Switching the visualization from Stat to Time series **does not synthesize history** if the query only returns a snapshot; you need a Range query with a backend that retains historical samples.

## 6. Three Time Layers: From/To, Step, and Calculation Window

1. **Dashboard/Explore time range:** an interval such as `now-1h → now` or absolute bounds `09:00–10:00`.
2. **Query step/resolution:** spacing between evaluation points, influenced by max data points, min interval, panel width, and query options.
3. **Calculation window:** for example, `rate(counter[5m])` looks back 5 minutes at each timestamp.

```mermaid
flowchart LR
    R[Dashboard range<br/>09:00–10:00]
    S[Step<br/>e.g. 30 seconds]
    W[Statistical window<br/>5-minute rate]
    O[Time series<br/>resulting points]
    R --> S --> W --> O
```

**Longer time ranges can lose detail.** When viewing 30 days, point count is capped, the backend may downsample, and a 20-second spike gets smoothed out. Narrow down with an **absolute time range** around the incident, inspect the step, and check raw data in Explore before concluding a spike never happened.

**Auto-refresh is not the scrape interval.** A 5-second refresh does not make Prometheus scrape every 5 seconds if the target's scrape interval is 15 seconds. Querying too frequently can increase load without adding data. Logs/traces also have ingest delay, so do not assume data right up to `now` is complete.

### Choosing Time by Purpose

- **Relative** such as `now-1h → now`: monitoring current state, with a sliding window on refresh.
- **Absolute** such as 09:50–10:20 on 08/12/2026 in `Asia/Ho_Chi_Minh`: reproducing an incident and cross-referencing other sources.

At UTC+07:00, **10:05 on 08/12/2026** is **03:05 UTC** on the same day. The dashboard timezone can change how hours are displayed without changing the underlying timestamp; if an application or collector clock is wrong, fix it at the source.

## 7. Choosing Lines, Points, Bars, Legend, and Axes

Grafana Time series can use lines, points, or bars depending on configuration and version. Each option should reflect the nature of the quantity.

| Option | When Useful | Caveat |
|---|---|---|
| **Lines** | Trends of repeatedly sampled measurements | Connecting lines do not prove continuous measurement between two samples |
| **Points** | Sparse data or when actual samples must be visible | Too many points can clutter the chart |
| **Bars in Time series** | Event counts per time bucket | State bucket size clearly; do not confuse count/bucket with rate/s |
| **Fill opacity** | Emphasizing magnitude or area under a line | Heavy fill can obscure other series and gaps |
| **Stacking** | **Additive** components, such as req/s by route | Do not stack p95, independent ratios, or quantities with different units |
| **Legend** | Distinguishing series and showing Last/Min/Max/Mean | Last is not Mean; statistics depend on the visible range |
| **Tooltip** | Reading timestamp and per-series values | Series with different steps may lack samples at the exact same timestamp |
| **Thresholds** | Comparing against SLOs or grounded limits | Thresholds require the right unit and definition; they do not identify root cause |
| **Y-axis scale** | Linear normally, log when clearly justified | Log does not represent 0 or negative values like linear |
| **Field overrides** | Custom formatting per series/field | Do not make lines with different units appear directly comparable |

### 7.1. Why Not Stack Arbitrarily?

Three **requests/s by route** series measured at the same point without double-counting can be summed to get total throughput. However, **three p95 latencies** cannot be added to yield an overall p95; likewise, stacking percentage ratios with different denominators is usually meaningless. Do not enable stacking just to make a chart look pretty.

### 7.2. When Multiple Units Are Present

`requests/s`, `error_ratio (%)`, and `p95 seconds` are three different quantities. Putting them on a single Y-axis easily distorts the view. You can use dual axes when necessary with clear labels/units, but **splitting into three Time series panels with a synchronized time range** is usually easier to read and avoids spurious correlation.

| Query Value | Suggested Right Unit | Interpretation Mistake to Avoid |
|---|---|---|
| `rate(http_requests_total[5m])` | requests/s | Calling it the number of requests in exactly 5 minutes |
| `increase(http_requests_total[5m])` | requests in window | Calling it requests/s |
| `0.025` from errors/total requests | Percent (0–1) → 2.5% | Choosing Percent 0–100 and seeing 0.025% |
| `0.250` from a `_seconds` metric | seconds (equivalent to 250 ms) | Converting units twice |
| `rate(container_cpu_usage_seconds_total[5m])=0.8` | CPU cores | Calling it 80% without knowing the denominator |
| `queue_depth=40` | items | Calling it 40 jobs/s |

## 8. No Data, Null, and Gaps on the Line

A continuous line can give the impression of uninterrupted observability, even though a series may actually be missing samples due to target scrape stoppages, restarts, label changes, queries outside retention, or ingest pipeline errors.

**You must distinguish:**

- **0:** the query genuinely computed zero for the measured quantity.
- **Null/gap:** a valid value is missing over a time segment.
- **No data/absent series:** the query returned no matching series in the viewed range.

**Do not automatically treat No data as a healthy system.** If `checkout` stops being scraped, the 5xx error rate disappearing does not prove errors are zero. Avoid using `or vector(0)` or transforms replacing null with 0 just to make a panel look "clean" when that hides a telemetry failure.

Depending on the version, Time series provides options like **Connect null values** and point display modes. If scrape gaps are operationally meaningful, **keeping gaps visible** is usually more honest than connecting lines. If you decide to connect or interpolate, there must be a reason consistent with the measurement semantics, along with monitoring pipeline freshness and health.

## 9. Loki and Tempo: When Should Data Become Time Series?

### 9.1. Loki: From Log Events to Numeric Time Series

A simple LogQL query returns **log lines**:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

These records belong in **Logs/Explore**. If you want to observe **the frequency of logs containing timeout over time**, use a metric query:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The output is **log lines/second**, suitable for Time series. If you need **the count of log lines within a 5-minute window**:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The second query returns **lines/window**, not lines/s. **Do not call either series the HTTP 5xx error ratio**, because one request may emit multiple logs or none at all. Label names in selectors are illustrative; always verify real stream labels and tenants.

### 9.2. Tempo: Traces Usually Need a Waterfall, Not an Aggregated Line

A trace contains spans with start times, durations, and parent–child relationships; **Trace view** answers which span slowed down a specific request. For example, finding traces with a resource attribute:

```traceql
{ resource.service.name = "checkout" }
```

Trace search results **do not automatically represent service-wide p95**. If the pipeline includes span metrics/metrics-generator (with clearly defined sampling, measurement point, and denominator), generated metrics can be stored in a metrics backend for Time series queries. A single very slow trace can still be an outlier above p95.

### 9.3. Time Series Guides Operators into Drilldown

```mermaid
flowchart LR
    M[Prometheus Time series<br/>5xx / p95 spike]
    L[Loki Logs / Explore<br/>same service and time range]
    T[Tempo Trace view<br/>by trace_id]
    H[Root-cause hypothesis<br/>further verification]
    M -->|Select anomalous period| L
    L -->|Has trace_id| T
    T --> H
```

Data links, Loki derived fields, and exemplars (when instrumented and supported) help pivot from metrics to logs/traces. Always pass the right **time range**, **service/environment**, and **trace ID** if available; check backend query permissions, tenant, and retention. Links aid investigation rather than proving causation on their own.

## 10. Practice: Checkout Dashboard and the 10:05 Incident

**Hypothetical scenario:** checkout instruments HTTP metrics to Prometheus, logs to Loki, and traces to Tempo. After a deploy, 5xx responses rise around 10:05 Vietnam time. The task is to design a view that highlights when the change occurred and enables drilldown.

### 10.1. Proposed Panels

| Panel | Source / Formula | Visualization | Unit / Goal |
|---|---|---|---|
| **Checkout throughput** | Prometheus `sum(rate(http_requests_total[...]))` | Time series | requests/s; see traffic increases/drops |
| **Checkout 5xx ratio** | Prometheus `sum(rate(5xx))/sum(rate(all))` | Time series | Percent (0–1); track error ratio |
| **Checkout p95 latency** | Prometheus `histogram_quantile(...)` when classic histogram exists | Time series | seconds; track latency quantile |
| **Checkout queue depth** | Gauge if instrumented by the app | Time series | items; see queue buildup |
| **Recent error logs** | Loki log query by service/time | Logs | Inspect individual events, not called requests/s |
| **Selected trace** | Tempo by trace ID | Trace view | Inspect spans of a specific request |

Do not build a queue panel without the proper metric; missing telemetry must be addressed in the application/collector and cannot be backfilled with history via transformations.

### 10.2. Procedure Steps

1. **Verify in Explore:** confirm `http_requests_total` is a counter, the latency histogram has the right labels, and `service`/`status`/`environment` labels are present.
2. **Write Range queries:** check throughput, 5xx ratio, p95, and units; run the error-ratio numerator/denominator separately if needed.
3. **Create Time series panels:** enter verified queries, name each panel, and document the measurement point, source, population, window, and limitations.
4. **Format:** choose units, legends, and lines/points/bars; do not stack ratios or p95; check axes and thresholds.
5. **Select time:** monitor with `Last 1 hour`; once the 10:05 spike is spotted, lock absolute `09:50–10:20` in the confirmed timezone.
6. **Check gaps:** compare the panel against raw data and `up`/scrape signals if a series drops points; do not force gaps to 0.
7. **Drill down:** open Loki logs in the same time window, locate a `trace_id` to open in Tempo; note when traces are absent due to sampling/retention.
8. **Test filter variables:** create a `service` variable if needed; for multi-value use a regex matcher and verify `=~"${service:regex}"` interpolation; Loki may use different label names than Prometheus.
9. **Check performance:** test expected time ranges/refresh rates, bound series cardinality, and choose a reasonable resolution.
10. **Governance:** save the dashboard in a folder with appropriate permissions; if using provisioning, manage changes through review/version control.

### 10.3. Simulated Situation

During the same window, throughput drops from **120** to **80 requests/s**, 5xx ratio climbs **0.2% → 3%**, and p95 rises **0.20 → 0.75 seconds**. These three Time series panels show the progression and pinpoint the **suspect timeframe**; they **do not by themselves prove** that a payment dependency caused it. Concluding root cause requires checking logs, traces, dependency metrics, deployment history, scrape health, and alternative hypotheses.

## 11. Diagnosing Misleading Charts

| Symptom | Possible Cause | Verification Direction |
|---|---|---|
| Counter rises then drops suddenly | Counter reset or change in instance set | Use `rate()/increase()` matching the goal |
| CPU 0.8 shows as 0.8% | CPU cores assigned a % unit | Find quota/capacity and compute the accurate denominator |
| Error rate displays 250% | Wrong unit, incompatible numerator/denominator, or wrong ×100 | Run each query in Explore, check Percent 0–1 vs. 0–100 |
| p95 is lower than a slow trace's duration | Outlier, sampling, buckets, or aggregation | Check classic histogram, population, and individual trace |
| Time series shows only one point | Instant query, overly narrow time range, or missing history | Check Range query, retention, and time field |
| Series disappears but viewers think it is 0 | Scrape/ingest error or panel hides gaps | Expose gaps, check source and freshness |
| Too many series to read | High-cardinality grouping/labels | Aggregate appropriately, split panels, or use a table |
| Small spike disappears in a 30-day view | Large step, max data points, downsampling | Zoom to absolute range, check resolution and retention |
| Stacking p95 yields nonsense values | Quantiles are not additive | Do not stack; compute quantiles from distributions |
| Log query does not draw a numeric line | Result consists of log events | Use Logs panel or a LogQL metric query |
| Colleague gets 403 opening the dashboard | Different Grafana/backend/tenant permissions | Check permission policies; never embed tokens in URLs |

### Pre-Approval Checklist

- [ ] Does the question genuinely require **change over time**, not just a snapshot?
- [ ] Are time field, numeric value, and series identity clear?
- [ ] Have metrics/labels and queries been verified in Explore?
- [ ] Are counters, gauges, histograms, units, and aggregations handled properly?
- [ ] Are Range/Instant, dashboard time range, rate window, step, and refresh clear?
- [ ] Do legend, axes, thresholds, and stacking avoid misleading the reader?
- [ ] Are gaps/No data kept distinct rather than disguised as 0?
- [ ] Is there a path to pivot to logs/traces or runbooks at anomalous timestamps?
- [ ] Have query cost, backend permissions, and provisioning been considered?

## 12. Self-Practice Exercises

**Exercise 1 — Choose visualizations.** Four needs exist: (a) view the 6-hour p95 trend; (b) view the 20 latest ERROR logs; (c) top 10 services by current throughput; (d) open the span tree of a slow request. Pick the appropriate Time series, Logs, Table/Bar, or Trace view for each and explain why.

**Exercise 2 — Queries and units.** Given the counter `http_requests_total{service="checkout",status="500"}`, write a query for the rate of status 500 requests/s. To calculate the **total 5xx ratio**, what numerator/denominator are needed and which unit should be used in Grafana? Distinguish `status="500"` from `status=~"5.."`.

**Exercise 3 — Reading a spike.** Throughput drops, 5xx ratio rises, and one trace takes 8 seconds. List three hypotheses to test across metrics/logs/traces. Why does a single slow trace not by itself prove system-wide p95 has increased?

**Exercise 4 — Null/No data.** After a restart, the error Time series disappears for 2 minutes while a Stat panel still shows the latest value. Can you report that the service has recovered? How should sample timestamps, scrape status, and Stat reduction behavior be checked?

**Exercise 5 — Axes and stacking.** Three lines have units requests/s, %, and seconds. Should they share one Y-axis and be stacked? Propose a clear panel layout with a shared time range and sufficient legends to compare the incident period.

**Reference hints:** Time series is for numeric data over timestamps; `rate()` turns a counter into a rate; a 5xx ratio shares the same population in numerator and denominator; a single trace does not represent a quantile; logs require a metric query to draw a numeric line; gaps do not mean 0; series with different units should generally be placed in separate panels.

## 13. Key Takeaways

**Time series fits when the viewer needs to know how a numeric quantity changes over time:** trends, spikes, cycles, recovery, and missing telemetry. The reliability of the plotted curve depends on timestamps, metric types, units, labels, aggregations, Range queries, time range, and step. Prometheus typically supplies numeric time series; Loki can produce numeric series via log metric queries; Tempo is suited for inspecting specific traces or contributing metrics when supported by the pipeline. **Choose Time series based on the operational question, not habit**, then use Explore, logs, and traces to verify anomalies within the same time context.
