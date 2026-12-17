# Distinguishing Stacked Values from Percentage Charts

## 1. Objective: Viewing the Same Dataset Through Two Different Questions

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners build Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; combining Explore, panels, variables, transformations, and cross-signal links to investigate incidents. In the **Time Series Charts** chapter, one setting that looks purely visual yet directly affects operational conclusions is **absolute value stacking** (*normal stacking*) vs. **percentage stacking** (*100% stacking*).

Consider the checkout service with requests/second split into three outcome groups: `2xx`, `4xx`, and `5xx`. An engineer asks:

- **"Is total traffic rising or falling? How many failed requests per second are happening?"** → Needs **absolute values** and group sums, such as a normal stacked area in `req/s`.
- **"Out of observed requests, what share is 5xx? When did the status breakdown shift?"** → Needs **relative shares**, such as a 100% stacked area or an explicitly computed error-ratio series.

Both charts can use the **exact same source query**, yet they **do not answer the same question**. After this lesson, you will:

1. Distinguish **unstacked**, **normal stacking (Normal)**, and **100% stacking (100%)** in a Time series panel.
2. Read **total height**, **individual band thickness**, and **units** accurately without confusing cumulative coordinates with a series's own value.
3. Compute percentages from raw data and understand why **100% stacking only changes presentation** and never replaces a true SLI/error-rate query.
4. Recognize cases—**zero totals, dropped series, missing timestamps, mixed units, negative numbers, cardinality shifts**—that make percentage charts misleading.
5. Practice configuring Time series in Grafana, reading results in Explore/Inspect, and linking Metrics → Logs → Traces during incident investigation.

> Button locations and option names in the panel editor vary across Grafana versions, plugins, and permissions. Names like **Stack series**, **Normal**, **100%**, **Fill opacity**, and **Tooltip** refer to common controls; check the UI you are using.

## 2. Three Common Display Modes

| Mode | How Series Appear | Reading the Y-Axis | Best Suited When |
|---|---|---|---|
| **Unstacked (Off)** | Each line/area starts from the same baseline; may overlap visually | Individual value of each series in native units | Comparing per-service trends, spotting which series rose first |
| **Normal stacking (Normal)** | Each series is added atop those below it at the same timestamp | Top height represents the **sum of stacked values** | Observing **absolute volume** and component contributions |
| **100% stacking (100%)** | Each value is shown as a **fraction of the stacked group total** at that timestamp | Total height is normalized to **100%** when total is positive | Comparing **composition/shares** over time regardless of total scale shifts |

For non-negative data with identical units and mutually exclusive groups, two formulas describe the chart geometry:

**Normal stacking**, at time `t`:

```text
T(t) = x_1(t) + x_2(t) + ... + x_n(t)
Top edge height = T(t) in original units (req/s, bytes/s, cores...)
```

**100% stacking**, for `T(t) > 0`:

```text
p_i(t) = 100 * x_i(t) / T(t)
p_1(t) + p_2(t) + ... + p_n(t) = 100%
```

Here `x_i(t)` is series `i`'s value at time `t`; `T(t)` is only the sum of **series actually included in the same stacking group**. That may be a **subset** of system traffic. If the query omits a status class, a dashboard variable filters one route, or a series drops out, "100%" still looks full even when the denominator is no longer the intended total.

### 2.1. Stacking Is Not Summing Data at the Data Source

Stacking is a **panel presentation rule**. It does not ask Prometheus, Loki, or Tempo to record a summed series, nor does it turn backend math into totals or ratios. If you need a total series for comparison, alerting, or export, compute it in the query using proper aggregation. If you need an error ratio with thresholds, build a separate **error-ratio query**; do not rely on a panel's 100% stacking option to change raw data semantics.

## 3. Sample Dataset: When 100% Hides a Traffic Drop

Suppose we have aggregated rates over the same window and aligned timestamps. This dataset is **illustrative only**:

| Time | 2xx (req/s) | 4xx (req/s) | 5xx (req/s) | Total (req/s) |
| --- | ---: | ---: | ---: | ---: |
| 09:00 | 90 | 8 | 2 | **100** |
| 09:01 | 45 | 4 | 1 | **50** |
| 09:02 | 60 | 10 | 30 | **100** |
| 09:03 | 0 | 0 | 0 | **0** |

With **Normal stacking**, the total band heights are **100 → 50 → 100 → 0 req/s**. It is immediately obvious that traffic halved at 09:01 and recovered to 100 req/s at 09:02.

With **100% stacking**, the shares at the three positive-total timestamps are:

| Time | 2xx Share | 4xx Share | 5xx Share | Total Share |
| --- | ---: | ---: | ---: | --- |
| 09:00 | 90% | 8% | 2% | 100% |
| 09:01 | 90% | 8% | 2% | 100% |
| 09:02 | 60% | 10% | 30% | 100% |
| 09:03 | Undefined | Undefined | Undefined | **No positive denominator** |

Timestamps **09:00 and 09:01 look identical** on the 100% chart even though absolute traffic dropped from 100 to 50 req/s. Meanwhile, at 09:02 the 5xx band visibly thickens from **2% to 30%**. That is why 100% stacked charts excel at revealing **composition shifts**, yet cannot show **impact in absolute volume**.

At 09:03, `0/0` is **neither 0% nor 100%**. Plugins/versions differ in whether they render a gap, break the line, or apply zero/null rules. Authors must inspect source values and never treat an empty region on a 100% chart as proof of health.

### 3.1. How to Read Stacked Area Bands

In a stacked chart, each series occupies a **band**; its own value is the **band thickness at that timestamp**, not automatically the Y coordinate of the band's **upper boundary**.

For example, at 09:02 with 2xx at bottom, 4xx in the middle, and 5xx on top:

- The 2xx band spans `0` to `60` req/s in Normal; or `0%` to `60%` in 100%.
- The 4xx band spans `60` to `70` req/s; or `60%` to `70%`. **4xx's own value is 10 req/s or 10%**, not 70.
- The 5xx band spans `70` to `100` req/s; or `70%` to `100%`.

**A band's top edge is a cumulative sum**, whereas **band thickness** reflects that series. When colors are close, rely on tooltips and legends rather than eyeballing edges alone.

## 4. Visualizing the Choice When Designing Dashboards

```mermaid
flowchart TD
    A["Need to analyze multiple series at the same time"] --> B{"What is the primary question?"}
    B -->|"How does each series move?"| C["Unstacked (Off)"]
    B -->|"Total volume and contributions?"| D["Normal stacking"]
    B -->|"Group shares shifting?"| E["100% stacking"]
    C --> F["Check units, time range, labels, and series count"]
    D --> F
    E --> G{"Do groups form a valid sum?"}
    G -->|"Yes, same unit, non-negative"| F
    G -->|"No or missing groups"| H["Fix query/grouping or compute ratio with right denominator"]
    F --> I["Inspect data; place total/traffic panel alongside"]
```

Whichever mode you choose, define first: **which series are included**, **which unit applies**, **what window one point covers**, and **what decision the viewer needs to make**.

## 5. Configuring a Grafana Time Series Panel

Suppose you have a practice dashboard, an active Prometheus data source, and a query returning three series `2xx`, `4xx`, `5xx`. General steps:

1. Open the practice dashboard; click **Edit** → choose panel → **Edit** or add a new **Visualization** if permitted.
2. In **Queries**, pick the right data source, run the query, and inspect preview; set a time range like `Last 1 hour`. Do not configure stacking before verifying the query returns the right three series.
3. Choose **Time series** visualization. Verify series/legend names and native **unit**: for request rate, `requests/sec (req/s)`.
4. Locate **Stack series/Stacking** in panel or field options. Test **Off**, then **Normal**. With Area/Line, raise **Fill opacity** to a clearly visible level to see area shares.
5. With **Normal**, read the total height in req/s; open the tooltip at one timestamp and compare against individual raw values in **Inspect → Data**.
6. Switch mode to **100%**. Inspect the percentage axis and bands at the same timestamp. **Do not assume tooltips always display normalized values**: tooltip/legend and unit rendering vary by version, field config, or visualization; check raw source when exact numbers matter.
7. Save the practice panel with a clear title/description, e.g., `Checkout HTTP status share (100% of selected responses)`. If both perspectives are needed, **keep two separate panels**: one Normal and one 100%.

In many Time series versions, stacking can also be set via **field overrides** and **stacking groups**. If two series live in different groups, do not assume every line enters the same sum. Group settings and overrides must be verified directly in the panel editor as UI details change across versions.

### 5.1. Keep Units and Descriptions Consistent

- **Normal:** data in `req/s`, `bytes/s`, `cores`, etc., must use the **absolute value unit**; avoid labeling the axis as percentages.
- **100%:** chart height depicts **the share of the group sum at a timestamp**, not the native unit. Verify how Grafana labels the axis in 100% stacking; do not multiply by 100 inside the query if feeding raw rate data to display normalization.
- **Query-computed ratios:** computed values may be `0–1` or `0–100`. Match the percentage unit accordingly and **never multiply by 100 twice**.
- **Legend/tooltip:** keep labels crisp (`2xx`, `4xx`, `5xx`); avoid `Mean`, `Total`, or `Last` in legends without noting they summarize **across the time range**, not necessarily instantaneous shares.

In an incident report, write "**2xx accounted for 60% of counted HTTP responses in the panel at 09:02**" rather than "2xx dropped to 60 requests/second" when reading a 100% chart without checking raw numbers.

## 6. Prometheus: Querying Proper Groups for Stacking

Suppose the exporter exposes counter `http_requests_total` with labels `service`, `environment`, `status_class`, where `status_class` takes exactly one value per HTTP response, such as `1xx`/`2xx`/`3xx`/`4xx`/`5xx`. This is a **data assumption**; not every system exposes this label out of the box.

To plot request rate by status class:

```promql
sum by (status_class) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

**Explanation:**

- `rate(counter[window])` estimates average per-second growth of the counter over the window, handling counter resets; **rate first, then sum** is the proper order to aggregate counters.
- `sum by (status_class)` produces one series per response group. When truly exhaustive and mutually exclusive, summing them equals total checkout request rate for the query scope.
- `$__rate_interval` is computed by Grafana for Prometheus from known interval/scrape constraints; it is **not** the dashboard auto-refresh timer.
- If `status_class` does not exist, the query will not return expected results. Use actual labels (`status`, `code`, etc.) or build transparent recording rules/groupings rather than assuming 4xx and 5xx are already labeled.

To verify the **original total** independently of stacking:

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

When all series are plotted with identical filters, the Normal stack height at each timestamp should match the raw total query within calculation tolerances. **If they disagree, look for missing groups, mismatched selectors, invalid label values, or stacking/transformation issues.**

### 6.1. Pick Status Groups Carefully

If the query filters `status_class=~"2xx|4xx|5xx"` while `1xx` or `3xx` traffic exists, a 100% chart reflects **only the composition within the selected 2xx/4xx/5xx subset**, not all HTTP responses. Similarly, filtering a single route gives **100% of that route**, not 100% of the service.

Dashboards often use variables like `$environment`, `$service`, `$route`. When changing a variable from single-select to multi-select, verify `=~`/regex interpolation and make sure each request is counted once. If some services omit the classification label, series can merge into an unnamed bucket or disappear from analysis.

## 7. When Should You Compute Ratios in PromQL Instead of Using 100% Stacking?

**100% stacking** is a visual tool for seeing composition of a sum. Yet for an **SLI, threshold, alert rule, numeric table, or verifiable semantic link**, define numerator and denominator explicitly in the backend.

For example, checkout's **HTTP 5xx ratio** in percent, assuming classification label `status_class="5xx"` and consistent counter instrumentation:

```promql
100 *
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
```

Here the ratio is:

```text
error_rate_pct(t) = 100 * 5xx_requests_per_second(t)
                         / all_requests_per_second(t)
```

This yields **a single series in % (0–100)** when both numerator and denominator exist and the denominator is positive. It differs from "how much area does the 5xx band occupy" via display settings because:

- Numerator and denominator are **explicitly defined** and verifiable across the same service, environment, route, and window.
- It can drive **SLO thresholds**, a dedicated **Time series/Stat** panel, and evaluation/alerting when supported by the data source and evaluator.
- It does not break if a viewer accidentally hides 2xx in the legend, changes stacking groups, filters the panel, or leaves a series out of the plot.
- When the denominator is 0, **the ratio is undefined**; it does not silently render 0% and look error-free.
- If the 5xx series does not exist at all because an exporter emits error series only after errors occur, a PromQL query filtering that label can return **no series** instead of 0. Design zero-error-with-traffic handling **based on real instrumentation and no-data policies**; do not blindly fill 0.

**Classification note:** 4xx often represents client or business-logic errors depending on the system, not automatically "application failures" under an SLI. SLI calculations must follow service contracts, not whichever status code happens to be colored red on a chart.

## 8. Why You Should Not Stack p95, Ratios, and Throughput

Stacking is additive only when series share **the same quantity and unit** and components sum sensibly at the same timestamp.

| Example Series Group | Should You Stack? | Reason |
|---|---|---|
| Request rate by status class, mutually exclusive categories | **Yes**, Normal or 100% per question | Groups sum to total request rate when exhaustive |
| CPU usage cores per container in a pod | **Possible**, Normal | Values share `cores` and sum meaningfully at the same time without double-counting |
| Total bytes/s by disjoint traffic types | **Possible**, Normal or 100% | Same unit, provided traffic partitioning is verified |
| p95 latency of `api` and `worker` | **No** | Latency quantiles cannot be added to produce total system latency |
| Error rate `%` and request rate `req/s` | **No** | Mixes units; sum is meaningless |
| 80% CPU, 60% memory, 40% disk | **No** | Different denominators/capacities; summing to 180% is invalid |
| Queue depth gauge across independent queues | **Possible** | Meaningful if queues are disjoint and total waiting jobs makes sense |
| Log lines/s by level | **Possible**, with proper notes | Classified log records can sum; never call it request error rate |

**Specifically:** "% per service" should not automatically go into a 100% stacked chart. Suppose two instances have 80% and 90% CPU utilization calculated against **two different CPU limits**. Normalizing them again with 100% stacking yields only a **ratio between two percentages**, telling nothing about total utilization vs. capacity. For cluster CPU, compute `used_cores / available_cores` or the right metric against total capacity.

### 8.1. Share Differs from Utilization

If one tenant uses 20 CPU cores and another uses 30 cores, a 100% stacked chart says the first tenant consumes **40% of the 50 observed cores**. It does **not** mean the system uses 40% of capacity. If the cluster has 200 available cores, total CPU utilization is **25% of capacity**. Two distinct denominators require two measurements or separate panels.

## 9. Shifting Denominators or Missing Series: The Biggest Trap of 100%

A 100% stacked chart **always normalizes against the sum of series currently present in the group**, which can hide source-data changes.

### 9.1. Traffic Drops by Half While Composition Stays Unchanged

At 09:00, traffic is 100 req/s with 2 req/s 5xx; at 09:01, traffic is 50 req/s with 1 req/s 5xx. Both have **2% 5xx errors**, yet absolute error counts differ. Alongside a 100% chart, you need a **Total requests/s** or Normal stacked panel to see load scale.

### 9.2. A Series Disappears During Scrape/Ingest Failures

Suppose 2xx and 4xx series still report data while the 5xx series suddenly **returns no samples** due to label changes or failed scrapes. The 5xx band vanishes and the 100% chart redistributes 100% across the remaining series. That **does not prove 5xx is 0**.

Use **Inspect → Data** and a total-traffic query to cross-check. If group sums fail to match the raw total, investigate labels, coverage, and data quality. Never rely on interpolation or bridging nulls as proof about a missing series's state.

### 9.3. Total Equals Zero

If `T(t)=0`, `x_i(t)/T(t)` is undefined. Rendering behavior varies by version or missing-value settings. Never use empty regions or zero-filled data to infer **0% errors**; pair with a **traffic** panel and explicit no-data handling.

### 9.4. A New Group Appears

Suppose at 10:00 the service begins emitting `3xx` when previously only 2xx, 4xx, and 5xx appeared. Adding the 3xx series **shrinks the percentage share of other groups** even if their absolute `req/s` never changed. When comparing before/after deploy on dashboards, keep grouping scope, label sets, and queries consistent.

## 10. Timestamps, Missing Points, and How Grafana Handles Stacking

Stacking aligns multiple series along the same **time axis**. In real telemetry, series can have skewed timestamps or different calculation windows; Grafana plugins/transformations align them into frames/fields for Time series.

- **Same time range:** a series querying the last 5 minutes and another querying a full hour should not be summed without understanding individual timestamps.
- **Same window semantics:** `rate(...[1m])` and `rate(...[15m])` share the req/s unit yet have different smoothing; comparing shares can mislead.
- **Same step/resolution:** plotted values may be evaluated at different timestamps; verify alignment before trusting sums.
- **Do not equate `null` with `0`:** a missing sample is not a measured zero.
- **Do not mask sample loss with `connect null values` while forgetting semantics:** bridging settings can hide gaps.

In **Explore**, verify that queries for each group return the right series count and labels. In **Panel Inspect → Data**, inspect frames/fields, timestamps, and values before/after transformations if supported by your version. If a stacked panel looks oddly shaped, temporarily toggle to **Off** or **Table** in a practice copy to read **actual values** first.

### 10.1. Long, Wide, and Multi-Frame Data

A data source can return:

- **Long format:** `time | status_class | requests_per_second`, one row per group per timestamp.
- **Wide format:** `time | 2xx | 4xx | 5xx`, each numeric column representing a group.
- **Multi-frame:** one frame per `status_class` with its own time/value/labels.

Grafana can draw identical stacked-area geometry from all three formats once properly normalized. **Stacking is not a pivot operation**; if series are missing or joined on the wrong key, toggling Normal vs. 100% cannot fix data modeling bugs.

## 11. Negative Numbers, Counter Resets, and Limits of Summation

The request-rate examples above use **non-negative values**. In some real datasets (inbound/outbound deltas, inventory changes, account balance shifts), series can be negative:

- Normal stacking may plot positive and negative parts on opposite sides of the 0 axis; "total height" cannot then be read like a sum of positive parts.
- With 100% stacking, dividing negative values by an algebraic sum stops being a "percentage of a finite positive set" in the ordinary sense. Handling of mixed signs varies by rendering algorithm/version; **never use 100% composition on signed data** without verifying semantics.
- For Prometheus counters, use **`rate()` or `increase()`** as appropriate rather than subtracting arbitrary raw samples and stacking like throughput; handle **counter resets**.
- For cumulative `le` histogram buckets, each bucket already **includes all earlier buckets**; **never stack cumulative buckets directly**, as that double-counts. Compute histogram quantiles or disjoint intervals via proper math before plotting.

When a "sum" lacks mathematical meaning, tweaking colors or fill opacity cannot make it meaningful.

## 12. Should You Use 100% Stacking with Loki and Tempo?

### 12.1. Loki: Share of Log Lines Is Not Share of Failed Requests

If Loki log streams carry a `level` label assigned **once per log record** and `info/warn/error` covers the dataset under analysis, a LogQL metric query can compute log lines/s by level:

```logql
sum by (level) (
  rate(
    {service_name="checkout",level=~"info|warn|error"}[5m]
  )
)
```

Plot **Normal** for total log lines/s and error lines/s, or **100%** for **log line share** by level. However:

- These are **log lines**, not request counts, since one request can emit many log records or none.
- Excluded levels (`debug`, `fatal`, etc.) and streams missing `level` **do not enter the denominator**. 100% applies only to the selected subset.
- Log sampling/retention and ingest pipelines can skew observed level distributions vs. reality.

Use Explore to inspect actual logs; never declare an SLO error-rate breach merely because the red slice of "error logs (%)" widened.

### 12.2. Tempo: Trace Sampling Skews Proportions

Tempo stores traces/spans searchable in Explore for investigation. If your system provides **span metrics** or trace-derived metrics, you can plot span counts by `status`. Yet proportions on a 100% chart when trace data uses **sampling** describe only **sampled spans/traces per the sampling policy**, not automatically all requests.

Specifically, "30% of sampled traces have errors" does not mean "30% of requests failed" if tail sampling keeps error traces at a higher rate than successful ones. To measure request/error SLIs, use metric sources with proper coverage and denominators; use Tempo to open specific traces rather than letting percentage stacking replace inspecting spans and dependencies.

## 13. Designing Two Complementary Dashboard Panels

An intuitive layout for on-call operators:

| Panel | Data | Display | Question Answered |
|---|---|---|---|
| **HTTP requests/s by status** | Rates for `2xx`, `4xx`, `5xx`, and remaining status classes | Time series **Normal** | How are total traffic and requests per type changing? |
| **HTTP status composition (%)** | Same rates by status class | Time series **100%** | When did the share of each group shift? |
| **Checkout 5xx error rate (%)** | Numerator = 5xx rate, denominator = all request rate | Time series **unstacked** or Stat | What is the 5xx SLI, and did it cross the defined threshold? |
| **Latency p95 (ms)** | Histogram quantile or properly computed metric | Time series **unstacked** | Did latency rise alongside errors? |

If screen space is tight, prefer **Normal + error-rate SLI** over showing only a 100% stacked panel. A 100% panel excels when composition across `status_class`, `region`, or `tenant` is the main question, yet **never replaces** a total-traffic panel when volume impact matters.

**Label scope accurately:** "100% of selected HTTP responses" is far clearer than "100% requests" when the query filters specific routes or status classes. Never mark a 100% band as "all healthy"; it is purely geometric normalization.

## 14. Guided Practice in Grafana

Practice on a sandbox dashboard or an editable copy. If Prometheus lacks a matching `http_requests_total` metric, use another data source returning three non-negative time series; keep the same comparison logic between Normal and 100%.

### Step 1 — Identify Source Data

In **Explore**, select Prometheus, `Last 30 minutes`, and run the `status_class` query from Section 6. Check series count, labels, units, and No data signs. If `status_class` does not exist, substitute an equivalent metric in your environment or use Section 3's illustrative data for theoretical analysis; **never assume example queries match metrics present in every environment**.

### Step 2 — Verify Additivity

Run the total request-rate query from Section 6. At the same timestamp, compare the sum of per-status-class series against total request rate. If they diverge noticeably, inspect missing groups, query filters, time range, step, label combinations, or missing values before picking 100%.

### Step 3 — Build the Normal Panel

Add a **Time series** panel, set `Stack series = Normal`, enable visible fill opacity, and assign unit `req/s`. Hover at a high-traffic timestamp and record each value plus the sum. Explain what happens if total traffic drops 50% while proportions stay unchanged.

### Step 4 — Build the 100% Panel

Duplicate the panel in your practice view (if supported), rename it **HTTP status composition (%)**, and set `Stack series = 100%`. Keep query and time range identical between both panels; cross-check at the exact same timestamp. Confirm total area normalizes across the selected groups and spot the 5xx band. If a timestamp has no data, mark it **missing/undefined** rather than calling it 0% errors.

### Step 5 — Compute 5xx Rate Separately

Use the ratio PromQL from Section 7 to build a **5xx error rate (%)** panel; use **Percent (0–100)** if the query multiplies by 100. Observe cases where the denominator is 0 or the 5xx series is absent, checking No data and traffic rather than filling 0 unconditionally. Compare against the 5xx band of the 100% chart when all groups and scopes match; if they differ, diagnose why.

### Step 6 — Check Legend, Tooltip, and Inspect

Open **Panel Inspect → Data/Query** if permitted. Confirm raw series stay identical between Normal and 100%, timestamps align, labels match, and no unexpected transformations exist. Try hiding one series via legend click **only in the practice view** to observe whether the displayed denominator shifts; behavior varies by version. Never assume SLI values changed simply because the UI shifted.

### Step 7 — Save and Cross-Investigate

Save the dashboard with **Save dashboard** after applying editor changes. From a 5xx spike timestamp, open Explore with the same time range to inspect Loki logs and Tempo traces if correlations exist in your environment. To inspect failing requests, follow specific trace IDs/spans when provided; never infer root cause solely from a 100% stacked area slice. If the dashboard is provisioned via Git/files, update the authoritative source per workflow or work in an editable copy.

## 15. Case Study: Looking at 100% and Missing a Traffic-Loss Outage

At 09:00, checkout receives **100 req/s**, of which **2 req/s** return 5xx. At 09:01, an upstream loses connectivity and half the requests **never reach checkout**; checkout metrics drop to **50 req/s**, with **1 req/s** 5xx. Both timestamps still show **5xx as 2% of requests reaching checkout**.

An operator checking only the **100% stacked status chart** still sees `90% 2xx, 8% 4xx, 2% 5xx` and may think things are steady. Yet on the **Normal stack**, total height dropped 100 → 50 req/s. Although checkout's own metric alone cannot prove an upstream failure, that drop prompts checking gateway/load-balancer traffic, connection logs, and caller-side traces if available.

By 09:02, total traffic returns to **100 req/s** while 5xx jumps to **30 req/s**. Now the 100% stacked chart shows **30% 5xx share**, and Normal shows **30 req/s** absolute errors. Both add value, while either alone misses critical context.

**Sound investigation takeaways:**

1. Check **total traffic** across measurement points: gateway, checkout app, and dependencies; never assume every request reached checkout.
2. Verify the **5xx SLI** using an explicit numerator/denominator rather than shares of an incomplete series set.
3. Cross-check **p95 latency, saturation, logs, and traces** in the same window to pinpoint causes like timeouts or connection-pool exhaustion.
4. During recovery, verify that **both served volume and error rate** return to expected levels.

Lesson: **100% stacked charts can mask volume drops**, whereas **Normal stacked charts can obscure share shifts** when totals are huge. The two views complement each other rather than replacing each other.

## 16. Common Pitfalls and Fixes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Using 100% stack to claim request volume is steady | Chart normalizes total to 100% | Place a total req/s or Normal panel alongside |
| Calling the top edge of the 4xx band the 4xx rate | Top edge is the **cumulative sum** including lower bands | Read band thickness, tooltips, and raw data |
| Stacking p95 latencies across instances | p95 is not additive | Compute proper histogram quantiles and plot separate lines |
| Stacking CPU%, memory%, disk% to 100% | Different denominators/capacities; percentages cannot sum | Compute utilization per resource against its own capacity |
| Using 100% stack on a filtered status subset missing groups | 100% reflects only the **subset**, easily mistaken for total | Define scope explicitly and verify raw total |
| One series vanishes → assuming its value is 0 | Denominator of remaining series changes | Check No data, labels, scrapes, ingest, and query |
| Total is 0 yet reporting 0% error rate | 0/0 is undefined | Include traffic panel; handle no-traffic/no-data clearly |
| Mixing `req/s` with bucketed `errors` counts | Same styling yet different units and windows | Normalize to same unit/time basis before comparing |
| Plotting raw counters with stacking | Cumulative counter sums are not throughput | Apply `rate()`/`increase()` before aggregating |
| Stacking cumulative histogram buckets | Double-counts due to `le` bucket structure | Convert to disjoint buckets or compute proper quantiles |
| Using 100% stack of sampled logs/traces to infer request SLOs | Denominator differs from actual requests | Use proper metrics/SLIs and account for sampling |
| Changing query, time range, and stacking all at once | Impossible to tell why shape changed | Change one variable at a time and check Inspect |

## 17. Checklist and Self-Check Exercises

Before making operational decisions from a stacked Time series panel, verify:

- [ ] Every series has the **same unit** and **adds meaningfully** at the same timestamp.
- [ ] I know whether groups are **disjoint and cover the intended total**.
- [ ] I distinguish **Normal (absolute values)** from **100% (shares)**.
- [ ] I read **band thickness** rather than mistaking the cumulative top edge for the series's value.
- [ ] I verified the **raw total** via a separate query, not just visually.
- [ ] I handle **No data, nulls, zero totals, missing labels, and data gaps** properly.
- [ ] I do not mix **rates, counts, percentiles, and percent utilization** in one stacking group.
- [ ] I use **query-computed SLIs/ratios** for thresholds/alerts instead of display normalization.
- [ ] I include a supporting **traffic/saturation** panel whenever a 100% chart could hide scale shifts.
- [ ] I checked Preview/Inspect and links from Explore → Loki/Tempo for incident triage.

**Exercise 1 — Compute by hand:** An API handles 200 req/s: 160 req/s 2xx, 20 req/s 4xx, and 20 req/s 5xx. Five minutes later, traffic falls to 100 req/s with 80 req/s 2xx, 10 req/s 4xx, and 10 req/s 5xx. Compute Normal stack height and 100% shares at both timestamps. Explain why the 100% chart barely changes despite the load drop.

**Exercise 2 — Find the right denominator:** On a dashboard, only 2xx and 5xx enter a 100% stack; 4xx is filtered out. At 10:00 there are 90 req/s 2xx, 8 req/s 4xx, and 2 req/s 5xx. What is the 5xx share **inside the chart**? What is the 5xx ratio out of **all HTTP responses**? (Hint: the two denominators are `92` and `100` req/s.) Explain why the two answers differ.

**Exercise 3 — Investigate a missing series:** A 100% stacked panel suddenly loses the 5xx band while gateway traffic stays steady. List three hypotheses and the query/Inspect checks needed to distinguish **genuinely zero errors** from **missing telemetry or bad filters**. How would you use Loki and Tempo for evidence without confusing log counts or trace sampling with a request-rate SLI?

**Key Takeaways:** **Normal stacking answers "what is the total, and how many units does each group contribute?"**; **100% stacking answers "what fraction of the plotted total does each group represent?"**. Always identify **the denominator, unit, timestamp, and series completeness**. A clean chart is useful only when viewers never confuse **percentage share** with **service traffic or reliability**.
