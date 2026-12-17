# Reading Rates, Cumulative Totals, and Instantaneous Gauges Accurately on Charts

On the very same Grafana dashboard, three lines may all carry the word "requests" while representing three distinct quantities: **cumulative requests since the process started**, **requests per second**, and **requests currently in flight at the moment of observation**. A steadily climbing line does not necessarily mean the system is busier; a line dropping to zero does not automatically mean the system is healthy; and summing the plotted points on a rate chart does not automatically equal total requests.

This lesson belongs to the **Time Series Charts** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. Before building a chart or drawing conclusions from a shift, you must understand **the measurement type, unit, and time window** of the series itself.

After this lesson, you will be able to:

- Distinguish a **cumulative counter**, **counter rate of change**, **total increase over a window**, and **instantaneous gauge**.
- Use PromQL `rate()`, `increase()`, and gauge aggregations with accurate semantics.
- Design Time series and Stat panels with consistent titles, units, calculation windows, and interpretations.
- Read counter resets, missing samples, zero traffic, and resolution shifts when zooming.
- Understand when logs and traces provide supporting evidence for a metrics chart.
- Explain why **Reduce → Total** on a rate time series is usually not the actual event count.

## 1. Four Different Questions About the Same Service

Suppose `checkout` handles HTTP requests. An on-call engineer may ask four questions:

1. **Cumulative to date:** how many requests has this process counted since the counter started?
2. **Current rate:** over the past few minutes, how many requests arrived per second on average?
3. **Period total:** between 10:00 and 11:00, how many new requests were recorded?
4. **Point-in-time concurrency:** right now, how many requests are being processed simultaneously?

Each requires a different metric type or calculation:

| Question | Suitable Source Data | Common Formula / Chart | Unit |
|---|---|---|---|
| Cumulative total since startup | Counter `http_requests_total` | Raw counter over time, subject to resets | requests since counter start |
| Processing rate | Same counter | `rate(counter[window])` | requests/second |
| Total requests in a period | Same counter | `increase(counter[window])` | requests in window |
| In-flight requests | Gauge `http_inflight_requests` | Gauge value at evaluation time | concurrent requests |

These are **illustrative metric names**. Always inspect actual instrumentation before using them. The `_total` naming suffix suggests a counter but never replaces metric-type documentation; a gauge can also rise over long spans without becoming a counter.

The distinction lies in **measurement semantics**, not whether the panel renders lines, bars, or a table.

## 2. Counter: Cumulative Count, Not Current Traffic

A **Counter** is a metric accumulating event occurrences or completed work. Under normal conditions, a counter only increases or stays flat; it can drop back to its initial value when the process or counter resets.

Suppose a checkout process is scraped by Prometheus every minute:

| Timestamp | `http_requests_total` | `http_inflight_requests` | Notes |
| --- | ---: | ---: | --- |
| 10:00 | 1,000 | 6 | Counter already has history before 10:00 |
| 10:01 | 1,120 | 9 | Increased by 120 requests in 1 minute |
| 10:02 | 1,240 | 4 | Increased by another 120 requests in 1 minute |
| 10:03 | 35 | 7 | Counter likely reset due to restart |
| 10:04 | 150 | 10 | New counter rose by 115 since prior sample |

In the **10:00–10:01** segment, assuming no reset and complete data, the estimated average rate is:

\[
\frac{1120-1000}{60\ \mathrm{s}}=2\ \mathrm{requests/s}.
\]

A steadily rising counter line may simply indicate the system serves a **steady** traffic rate. Slope—not absolute height—relates to the rate of events.

### Counter Reset: Why Not Subtract the First Sample from the Last?

Subtracting `150 - 1000` from the table gives a negative result, which does not mean the system processed **negative 850 requests**. The counter dropped between 10:02 and 10:03; for counters, use reset-aware functions like `rate` or `increase` in Prometheus.

Prometheus reset detection across scrapes has limits: if a process restarts and serves requests between two scrapes, counts can be estimated rather than guaranteed exact for every event. If multiple resets occur between two samples, no formula can reconstruct unmeasured intervals perfectly.

Especially in Kubernetes, pods get replaced frequently. Never take the **highest raw counter value** to claim a pod carried the highest traffic: an older pod naturally accumulates more than a newly created pod. Nor should you sum raw counter values across pods and call it "total requests in one hour."

### What Can Counters Represent?

| Example Metric | Type | When Analyzing |
|---|---|---|
| `http_requests_total` | Counter | `rate` for RPS; `increase` for requests in a window |
| `http_request_errors_total` | Counter | Error rate or count over time |
| `process_cpu_seconds_total` | Counter | `rate` yields CPU-seconds/second, roughly CPU cores used |
| `network_receive_bytes_total` | Counter | `rate` yields bytes/s; `increase` yields bytes in period |
| `http_request_duration_seconds_bucket` | Cumulative bucket counters of a classic histogram | `rate` per bucket, then appropriate `histogram_quantile` |

Counters across different pods reset independently, so **computing `rate` or `increase` per series first before summing/grouping** is usually the right pattern. Summing raw counters before `rate` can mask individual instance resets and corrupt results.

## 3. Rate: Taking the Counter's Rate Over a Window

**Rate** is event growth per unit time. For request counters, the common unit is **requests/second**, sometimes abbreviated RPS. In Prometheus, `rate()` estimates the per-second average increase of a counter over a lookback window.

### 3.1. PromQL Query for Requests/s

Suppose data has metric `http_requests_total` and labels `service`, `environment`, `instance`, `status`. In a Grafana panel using a Prometheus data source:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__rate_interval]
  )
)
```

This query executes in order:

1. Selects counters for the `checkout` service in the `lab` environment.
2. Estimates `rate` separately for each input series, accounting for observed resets.
3. Sums rates by `service` to obtain requests/s across measured instances.

When instances are instrumented properly without double-counting, the result reflects total checkout traffic. Name the panel **HTTP request rate** with unit **req/s** or `requests/s` per your Grafana version's unit formatter.

**`$__rate_interval`** is Grafana's built-in variable for Prometheus queries using `rate`/`increase`. It selects a window wide enough given configured resolution and scrape interval. It differs from `$__interval` and `$__range`; check the interpolated query when analyzing a specific point.

### 3.2. Why Does `rate` Change When Zooming?

On a 15-minute dashboard, Grafana typically requests points at fine resolution. Zooming out to 7 days, step and `rate` window widen to cap point counts and retain enough samples; a one-minute traffic spike gets smoothed out.

| Configuration | What Viewers Read | Caveat |
|---|---|---|
| `rate(counter[1m])` | Average rate over a 1-minute window | More sensitive to short spikes; requires dense scrapes |
| `rate(counter[5m])` | Average rate over a 5-minute window | Smoother; can soften brief peaks |
| `rate(counter[$__rate_interval])` | Dynamic window matched to configured cadence | Can shift when zooming and changing resolution |
| `irate(counter[5m])` | Rate from the last two samples in the window | Very spike-sensitive, good for volatile counters; usually avoided for alerting |

`irate` still uses a window to locate samples, taking the last two valid points, so it is **not** a window-wide average like `rate`. For stable SLIs and alerts, prefer `rate` with a window containing sufficient samples.

If a chart suddenly disappears when zooming, inspect scrape interval, sample count in the window, Query Inspector, and the final interpolated expression. **Never equate No data with 0 req/s.**

### 3.3. Can Rate Be Computed by Counting Logs?

In Loki, if each log line corresponds to an event per a verified convention:

```logql
sum(
  rate(
    {service_name="checkout", environment="lab"} |= "request_completed" [5m]
  )
)
```

LogQL `rate` over a log range returns **matching log lines/second**. This is the rate of **log events**, not automatically HTTP request rate: applications can log multiple lines per request, drop logs, or sample logs.

Prometheus request counters are usually better for defining service traffic. Loki supplies supporting evidence when inspecting error/timeout patterns in the same timeframe.

## 4. Window Growth: Use `increase` Instead of Summing Chart Points

**Cumulative growth within a selected range** is the number of units **added during that interval**, neither the raw counter's current value nor the sum of plotted rate points.

For Prometheus counters, use `increase()` to estimate counter growth over the window while accounting for resets:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__range]
  )
)
```

In Grafana, use an **Instant query** (evaluated at the end of the selected range) and a **Stat panel** when the goal is "requests during the entire dashboard range." Changing the time picker from 15 minutes to 1 hour updates `$__range` and answers a new question: **how many requests occurred in the new range?**

`increase` extrapolates around window boundaries from collected samples. Consequently, estimated counts can be fractional even though real requests are integers. Treat the value as **an estimate derived from counters and sampling**, not an exact log of individual requests.

### A Quick Calculation Showing the Difference

Suppose traffic stays steady at 2 req/s for exactly 5 minutes, with no resets or missed samples:

\[
\text{Requests in 5 minutes} \approx 2\ \frac{\text{requests}}{\text{s}}\times 300\ \text{s}=600\ \text{requests}.
\]

If a Time series displays 2 req/s across 60 points spaced 5 seconds apart, **adding sixty values of `2` gives only 120**, not 600 requests. Integrating a rate over time requires multiplying by elapsed duration; for counters, `increase` already handles window growth estimation and resets, making it the right tool.

### Period Total Differs from "Sliding Sum"

| Query | Mode | Meaning |
|---|---|---|
| `increase(counter[5m])` | Range | At **each point**, growth during the 5 minutes immediately prior |
| `increase(counter[$__range])` | Instant | Single estimated growth over the entire selected range at evaluation time |
| `increase(counter[$__range])` | Range | At **each point**, a rolling lookback total spanning the full dashboard range |
| Raw counter value at period end | Instant | Lifetime cumulative total of the counter, possibly just reset |

Summing points of `increase(counter[5m])` at a 1-minute step **overlaps** 5-minute windows and counts requests multiple times. Never call that the dashboard's total requests.

In Loki, to **count matching logs over an entire range** (when supported by source and query):

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [$__range]
  )
)
```

Likewise, pick **Instant** for the matching log count over the window. Log count is not automatically failed requests; verify instrumentation conventions before using it as a business metric.

## 5. Gauge: Point-in-Time Measurement

A **Gauge** is a measurement that can **rise or fall** according to live state—such as active requests, queue depth, memory in use, temperature, open connections, or free disk space.

In Section 2's table, `http_inflight_requests` shifts **6 → 9 → 4 → 7 → 10**. Those numbers are not requests completed per minute; they show **how many requests were executing concurrently at each sample timestamp**.

### 5.1. Querying Current Gauge

Suppose each pod exports `http_inflight_requests` for requests executing on **that pod only**, without double-counting across pods:

```promql
sum by (service) (
  http_inflight_requests{
    service="checkout",
    environment="lab"
  }
)
```

The result is active requests across observed pods at each query timestamp. Summing makes sense only if each pod counts a disjoint request set; if the metric reports **one global queue mirrored by every instance**, summing multiplies the value by replica count. Always verify measurement scope before picking `sum`, `max`, or another aggregation.

For a Stat showing "**In-flight requests now**," use **Instant** when you want the value at evaluation time or a suitable series reduction, while checking sample freshness.

### 5.2. Window Average and Maximum of a Gauge

To find the **sample-based average in-flight count** over the last 15 minutes:

```promql
avg_over_time(
  http_inflight_requests{
    service="checkout",
    environment="lab"
  }[15m]
)
```

This query returns results **per input series**. With multiple pods, decide whether to average across pods or sum based on your question. `avg_over_time` averages samples in the range and is **not automatically an exact time-weighted average** when sampling intervals are irregular.

To find the highest value **observed** on each series over 15 minutes:

```promql
max_over_time(
  http_inflight_requests{
    service="checkout",
    environment="lab"
  }[15m]
)
```

This is not automatically the **service-wide peak concurrent requests** if pods peaked at different timestamps. Summing per-pod `max_over_time` values can fabricate a "combined peak" that never occurred simultaneously.

To find the peak of **total service in-flight requests**, first compute the simultaneous sum at the source using `sum by (service) (http_inflight_requests{...})`, then take the peak of that summed series over the range with appropriate resolution and processing. When aggregating across multiple layers, verify sampling cadence and windows at each layer.

### 5.3. Do Not Apply `rate` Mechanically to Gauges

`rate()` in PromQL is built for **counters** and includes reset handling. Applying it to a gauge produces nonsensical results. For a gauge, if you genuinely want **amount of change or trend slope**, look at `delta()` or `deriv()` in an appropriate context after confirming units.

For example, memory usage moving from 500 MiB to 700 MiB is an **increase of 200 MiB**, not "700 MiB of requests occurred." `process_resident_memory_bytes` is a gauge; `process_cpu_seconds_total` is a counter whose `rate` expresses CPU-seconds/second. Match the function to the metric type, not merely the panel name.

## 6. Why Can the Same Number Carry Different Units?

Units tie directly to mathematical meaning:

| Displayed Value | Correct Interpretation | Common Mistake |
|---|---|---|
| `1200` | Cumulative counter value, if querying raw counter | Calling it "1200 requests in the last minute" |
| `20` with unit req/s | Rate of 20 requests/second over `rate` window | Calling it 20 total requests |
| `6000` with unit requests | Estimated new requests in `increase` window | Calling it a rate of 6000 req/s |
| `12` with unit concurrent requests | 12 requests executing at sample timestamp | Calling it 12 completed requests |
| `0.05` with unit Percent (0.0–1.0) | 5% ratio | Misdisplaying as 0.05% or 500% |
| `800000000` with unit bytes | 800 million bytes at measurement time | Calling it bytes/s without using `rate` |

**Field options** such as Unit, Decimals, Display name, Axis, and Threshold only alter how Grafana formats numbers. A panel titled "HTTP requests in last hour" whose query returns `rate(...[5m])` is still **req/s**, even if you change the unit label to requests.

### Reading Three Panels Side by Side

A checkout dashboard might place:

1. **Request rate (req/s)** — Time series from `sum(rate(http_requests_total[$__rate_interval]))`.
2. **Requests in selected range** — Stat from `sum(increase(http_requests_total[$__range]))` in Instant mode.
3. **In-flight requests (count)** — Time series or Stat from gauge `http_inflight_requests`.

When all three climb together, they represent three distinct observations: *traffic rate rose*, *total events in the window likely rose*, and *concurrency rose*. Causal relationships among them still require checking timing, errors, queues, latency, and related resources.

## 7. Time Series, Stat, Table: Choose Visualizations for the Question

Even a right query gets misread if the visualization lacks context.

| Question | Visualization | Naming and Reading |
|---|---|---|
| When did traffic start rising? | **Time series** | "Request rate (req/s, 5m window)" |
| How many requests occurred in the selected 1 hour? | **Stat** + Instant `increase` | "Requests in selected time range" |
| How many requests are currently processing? | **Stat/Time series** of gauge | "In-flight requests" |
| Which pod carries the highest load? | **Table** by instance + gauge/rate | State unit and timestamp clearly |
| Which routes are generating errors? | **Time series** by route or Table | Errors/s, traffic/s, and error rate across the same scope |
| Is the system still being measured? | **Stat/Time series** of scrape status and freshness | Separate "No data" from 0 |

### 7.1. Do Not Use Reduce → Total to "Count" from a Rate Chart

In Grafana, **Reduce → Total** on a time series usually adds up the returned point values. If the input points are in req/s, summing points still depends on **point count and step**, not the true area under the rate curve. For instance, 2 req/s across 60 points yields Total = 120, even though 5 minutes actually corresponds to ~600 requests.

Therefore:

- **Total requests in a period:** compute with `increase(counter[$__range])` or an equivalent event-total query, then show in Stat.
- **Sum of gauge samples:** rarely means "total work"; define an explicit purpose before using.
- **Average rate:** Reduce Mean on a rate series works when you accept it as the mean of returned points, though it is not automatically a traffic-weighted or exact time-weighted average.
- **Observed peak:** Reduce Max reflects the peak among **returned points**, which can miss spikes smoothed out or downsampled.

For critical KPIs, verify indicators at the source or use explicit backend formulas instead of relying on UI reducer labels.

### 7.2. Y-Axis, Stacking, and Multiple Units

Never place a **cumulative counter (requests)** and a **rate (req/s)** on the same Y-axis to argue which line is "bigger": they have different units. For vastly different measurements, prefer separate panels or clearly unit-labeled axes when supported.

Stacking **request rate by route** works if routes partition requests without overlap and share identical units/windows. Stacking error rates (%) by route is usually meaningless because each route has a different denominator; summing route percentages does not equal service-wide error rate.

Match Y-axis ranges and legends to the question. For latency or error rate, starting the axis at 0 avoids exaggerating tiny shifts; when inspecting minor fluctuations, document scale and context explicitly instead of applying one rigid rule.

### 7.3. Lines, Bars, Points, and Discrete Data

- **Line:** suits regularly sampled rates or gauges when observing trends.
- **Bar:** suits discrete time-bucketed event counts when bucket width and counting rules are clear.
- **Points:** clarify sparse measurements or actual sample timestamps, avoiding the illusion of continuous measurement.
- **Table:** suits comparing routes/regions side by side with numerator and denominator over the same window.

Never bridge missing-data gaps purely for a smooth curve. A continuous line created by `Connect null values` does not prove the exporter produced samples throughout the gap.

## 8. Timing and Missing-Data Traps

### 8.1. Four "Clocks" to Distinguish

| Factor | Description | Impact on Chart |
|---|---|---|
| **Scrape interval** | Cadence at which Prometheus collects raw samples | Too short a window can lack samples for `rate` |
| **Query step** | Spacing between range query evaluation timestamps | Fewer points can obscure brief spikes |
| **Calculation window** | Window of `rate`, `increase`, `avg_over_time` | Controls smoothing and calculation span |
| **Time picker** | Full time span the user is viewing | Determines From/To and `$__range` |

For example, scraping every 15 seconds does not guarantee `rate(metric[15s])` always has two samples at every evaluation point. In Grafana + Prometheus, `$__rate_interval` helps pick a safe window when scrape/min step are configured accurately.

When pivoting from a dashboard to Explore, preserve service/environment/time range, and check step and window if comparing **exact rate spike heights**. `$__interval` and `$__rate_interval` can interpolate differently when panel width or query options change.

### 8.2. 0, Null, and No Data Are Three Different Statements

In a given minute:

- If a request counter is fully measured and **did not increment**, estimated rate can be **0 req/s**.
- If the metric stopped receiving samples due to failed scrapes, `rate` may **return no series**.
- If a query frame has a `null` value, there is **no value at that field/timestamp**, not 0.
- If total requests equal 0, error ratio `0/0` is **undefined**; never display 0% errors automatically.

In Prometheus, `up{job="checkout"}` checks scrapes for surviving targets: **1** means scrape succeeded, **0** means scrape failed. When **no `up` series exists**, the target may be unconfigured, dropped, or filtered out; never equate it with `up=0`. `up=1` also does not guarantee all application metrics are properly instrumented.

In Stat panels, `Last not null` can keep displaying a stale number long after updates stopped. When presenting it as "current," pair with a **freshness** or collection-health indicator.

### 8.3. Rate at Low Traffic

At very low traffic, `rate` looks noisy or hard to read because events occur sparsely. A 100% error rate from 1 failed request out of 1 total carries very different impact from 10,000 failed requests out of 10,000. Place **traffic count** and **error count** alongside **error rate**, choose a window with enough samples, and note statistical confidence.

An error ratio `sum(rate(error_counter)) / sum(rate(total_counter))` must share **the same request population, window, and label filters** in numerator and denominator. Never average route error percentages across routes with wildly different traffic to represent overall service error rate.

## 9. Combining Metrics with Logs and Traces Within Proper Limits

Grafana lets you pivot from **rates or error ratios** in Prometheus to logs in Loki and traces in Tempo. This helps explain likely causes while respecting each signal's semantics:

| Signal | Usually Tells You | Does Not Automatically Prove |
|---|---|---|
| **Counter + `rate` from Prometheus** | Requests/s, errors/s, or bytes/s by labels | Why one specific request failed |
| **Counter + `increase`** | Units added in a selected range, subject to sampling error | Identity or payload of individual requests |
| **Gauge** | Value at each timestamp, e.g., queue depth or in-flight | How many events completed in the period |
| **Raw logs from Loki** | Content of recorded and ingested events | That every request logged or logs are complete |
| **LogQL `rate`/`count_over_time`** | Frequency or count of **matching log lines** | Real HTTP RPS if logging is not strictly 1:1 |
| **Traces from Tempo** | Span journey/durations of a collected request | System-wide traffic/error rate when tracing is sampled |

Example: on the dashboard, requests/s stays steady while p95 latency rises and `http_inflight_requests` (gauge) climbs too. This signals slower processing causing concurrent requests to pile up. A slow trace or timeout log pinpoints which step to examine next, yet is not enough by itself to confirm a dependency as root cause.

A good drilldown link preserves **service, environment, region, time range, and Trace ID if available**. Never share links pointing to `now` instead of the incident's absolute timeframe.

## 10. Real-World Scenario: Counter Drops, Traffic Did Not

Suppose an on-call engineer sees a **Total requests** panel plunge from 1,240 to 35 at 10:03, right around a deploy. They might jump to concluding traffic fell 97%.

In fact, the panel queried the raw counter `http_requests_total` for a single instance. One replica restarted and its counter reset. Check in sequence:

1. **Read the query** via Query Inspector/Explore: is it raw counter or `rate`/`increase`?
2. **Check `instance`/`pod` labels and deploy timestamps:** did a replica restart or a new series appear?
3. **Run the requests/s query** with `rate(counter[$__rate_interval])` per instance, then `sum` by service.
4. **Compare traffic and error rate** over the same time range and request population.
5. **Check the in-flight gauge** to see concurrent active requests without confusing them with completed totals.
6. **Open Loki/Tempo if needed:** did requests time out/fail, or did the counter merely reset?
7. **Rename panel and unit:** clearly label raw counters as cumulative since initialization, while operational dashboards prioritize **Request rate (req/s)** and **Requests in selected range**.

Another scenario: RPS drops to 0 while `up` also disappears. You cannot conclude zero requests arrived because telemetry itself may be lost. Inspect scrape status, application health, gateway metrics, or other traces before assessing impact.

### Signs and Hypotheses

| Observation | What Can Be Asserted | What Requires Further Proof |
|---|---|---|
| Raw counter drops after deploy | Counter decreased, indicating a reset | Did a replica restart or did metric labels change? |
| Multi-instance `rate` holds steady | Measured traffic did not drop like the raw counter | Were any targets dropped? |
| In-flight gauge rises | Concurrent active requests rose at sampled timestamps | Due to latency, concurrency spike, queuing, or retries? |
| Timeout logs at the same time | Logs matching timeout were emitted | How many requests were impacted; was logging sampled? |
| One trace has a slow span | That specific request had a slow step | Is it representative of most failing requests? |

Incidents are never concluded purely from a single Time series curve shape; understand **the measured quantity** and corroborate evidence.

## 11. Practice Lab: Building Three Panels from One Counter and One Gauge

### Preparation

Use Grafana and a Prometheus instance in a lab environment. If using an instructor-provided sample dataset, you may sketch panels while explicitly noting it is unverified against a live backend. Do not generate synthetic load or disrupt production.

Suppose you have:

- Counter `http_requests_total{service="checkout",environment="lab"}`, optionally with `instance`, `status`, `route`.
- Gauge `http_inflight_requests{service="checkout",environment="lab"}`, reported independently per pod.

If actual metrics or labels differ from the examples, substitute the exact names verified in Explore.

### Part A — Understand Raw Data

1. Open Explore and run the raw counter query for one instance over a 15-minute range. Observe climbs and any resets.
2. Run the raw gauge over the same range; record at least two timestamps where the gauge rises and falls.
3. Write down: what does the counter represent, what does the gauge represent, and why are they non-interchangeable despite both mentioning "requests"?

### Part B — Rate Panel

4. Create a **Time series** named **Checkout request rate** using `sum by(service)(rate(http_requests_total[$__rate_interval]))` with proper lab filters.
5. Set unit **req/s**, document calculation window and source in description; confirm summing across non-overlapping instances.
6. Switch time range from 15 minutes to 6 hours. Inspect `$__rate_interval`/step in Query Inspector and explain if a spike's height changes.

### Part C — Period Total Panel

7. Create a **Stat** named **Checkout requests in selected range** using `sum(increase(http_requests_total[$__range]))` in **Instant** mode with the same filters.
8. Switch time range from 15 minutes to 1 hour; explain why the value changes and how it differs from `Last` of the raw counter.
9. Test **Reduce → Total** on the rate series to compare, and explain why that result must not be used as period requests.

### Part D — Instantaneous Measurement Panel

10. Create a **Time series/Stat** for the in-flight gauge, picking an aggregation matching pod/service scope.
11. Try adding a panel showing `max_over_time(gauge[15m])` per series to see per-pod peaks; explain why summing per-pod peaks does not always equal the system-wide peak.
12. Handle missing data or disconnected targets: preserve **No data** and check the latest sample instead of filling 0 to make charts look "clean."

### Part E — Linking Signals

13. If Loki is available, run an Explore query for checkout logs when request rate or gauge shifts abruptly.
14. If Tempo and valid Trace IDs exist, open a related trace; never extrapolate a single trace into total requests.
15. Add concise notes on the dashboard: **quantity**, **unit**, **calculation window**, and **missing-data behavior**.

### Result Sheet

| Panel | Query or Source Data | Unit | Question Answered | Risk of Misreading |
|---|---|---|---|---|
| Request rate | `rate(counter[$__rate_interval])` then `sum` | req/s | How is traffic fluctuating? | Mistaken for total requests; window too short |
| Requests in selected range | `increase(counter[$__range])`, Instant | requests | How many new requests occurred in the range? | Confused with `Last` or Reduce Total |
| In-flight requests | Per-pod gauge, scope-aware aggregation | concurrent requests | How many requests are currently running? | Double-counting gauge; reading stale number as live |

**Completion criteria:** another person opening the dashboard can tell apart **cumulative counter**, **requests/s**, **new requests in selected range**, and **concurrent active requests**. Learners must explain counter resets, window/step effects, No data handling, and why summing rate points cannot replace `increase`.

## 12. Self-Check Questions

**1. A raw counter climbs from 1,000 to 1,120 in 60 seconds. Roughly what is the average rate, assuming no reset?**  
About **2 requests/s**. The new counter value is 1,120, not 120 req/s.

**2. A counter drops from 1,240 to 35 after a pod restarts. Were 1,205 requests subtracted?**  
No. That indicates a reset; use counter-aware functions like `rate` or `increase` and verify at the source.

**3. `rate(counter[5m])` equals 10. What is the unit, and were there exactly 10 requests in 5 minutes?**  
If the counter counts requests, the unit is **requests/second**. In an ideal steady scenario, 5 minutes corresponds to roughly 3,000 requests, not 10.

**4. Why can you not sum every point on a req/s chart to get total requests?**  
Because each point is a **rate**, not an independent count. You must account for duration between points or use `increase` on the counter.

**5. What does gauge `http_inflight_requests=12` mean?**  
In the described metric context, it indicates **12 requests currently executing** at the measured timestamp, not 12 completed requests.

**6. Does summing `max_over_time` across every pod produce the service-wide peak in-flight count?**  
Not necessarily. Pods may peak at different timestamps; compute the simultaneous sum series first, then find that series's peak.

**7. Does RPS equal to 0 automatically mean the system received no requests?**  
Only when sufficient counter samples exist and telemetry is reliable. Absent series, failed scrapes, or wrong filters can cause missing data instead of zero.

**8. Does the count of error traces found in Tempo equal total service errors?**  
No. Traces may be sampled, incomplete, or expired by retention; use an appropriate request/error counter source.

## Key Takeaways

**Raw counters** answer "how far has the counter counted over its lifetime?"; **`rate`** answers "how fast is it growing per second?"; **`increase`** estimates "how much did it grow within the window?"; **gauges** answer "what is the value at the measured instant?". Reading any Time series requires **unit, labels, calculation window, sampling cadence, and data state**. In Grafana, name panels after real questions, match queries to metric types, cross-check Prometheus with Loki/Tempo when needed, and verify raw values before drawing conclusions about system incidents.
