# Choosing Lines, Areas, or Bars Based on Metric Characteristics

## 1. Lesson Objectives

In the **Time Series Charts** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners use Grafana to display metrics from Prometheus or compatible sources and cross-reference Loki logs and Tempo traces during incident investigation. The same numeric sequence over time can be rendered as **lines**, **filled areas**, or **bars**. Choosing the wrong representation makes it easy for readers to mistake **an instantaneous value** for **a count over an interval**, mistake **utilization** for **total traffic**, or miss a brief burst of errors.

After this lesson, learners can:

1. Explain the meaning of lines, areas, and bars in Grafana's **Time series** panel.
2. Select a visual style based on data nature: **gauge**, **counter**, **rate**, **window total**, **additive components**, **ratio**, or **quantile**.
3. Configure **Draw style**, **Fill opacity**, **Line width**, **Stack series**, **Unit**, **Min/Max**, **Legend**, **Tooltip**, and **Field overrides** as needed.
4. Write and explain appropriate PromQL/LogQL; recognize the effects of `rate()`, `increase()`, `count_over_time()`, and interval width.
5. Avoid misleading charts caused by area fills, series stacking, Y-axis changes, bridging missing data, or overly sparse sampling.
6. Build three panels sharing the same time range and explain why they use three different drawing styles.

**Running scenario:** the `checkout` system experiences rising p95 latency, fluctuating request traffic, and bursts of error logs. On-call operators want to know **when** anomalies peak, **how large** the anomalies are, and **which groups** generate the total load.

> Core point: In Grafana, an **area chart** is typically created using **Time series → Draw style: Lines** combined with **Fill opacity greater than 0**; when summing components, also set **Stack series: Normal**. There is not necessarily a separate "Area" option in the Draw style list. **Bars** inside Time series also differ from the **Bar chart** visualization designed for categorical groups.

## 2. Data Determines the Drawing Style, Not Color Preference

Before opening the panel editor, answer four questions:

1. Is each data point **a state at that timestamp** or **an amount accumulated over an interval**?
2. Can values be **summed across series** to form a meaningful total?
3. Is the priority **continuous trend**, **composition share**, or **how many events occurred in each interval**?
4. If there is a data gap, should it remain blank, or is there evidence the value was genuinely 0?

| Metric Type | Example | Operational Question | Starting Drawing Style |
|---|---|---|---|
| **Gauge**: measures state, can go up/down | Active CPU (%), memory used (bytes), queue depth | When did it rise, and for how long? | **Lines** |
| **Rate**: speed per unit of time | requests/s, bytes/s | When did the rate change? | **Lines**, sometimes area to emphasize scale |
| **Additive rate components** | requests/s by service or HTTP status class | Which components contribute to total load? | **Stacked area** |
| **Count per window** | Failed requests/5m, ERROR logs/5m | Which interval had the most events? | **Time-based bars** |
| **Quantile latency** | p95/p99 response time | When did latency peaks occur? | **Lines** |
| **Ratio** | HTTP 5xx / total requests, CPU utilization | How did the percentage change? | **Lines** with percent unit |
| **Raw counter** | `http_requests_total`, `process_cpu_seconds_total` | What is the cumulative total since startup? | Usually **convert to rate or increase** before picking style |
| **Discrete states** | Pod Healthy/Unhealthy, deploy status | What state was the system in during an interval? | Consider **State timeline / Status history** instead of filled Time series |

These are **starting suggestions**, not rigid rules. A gauge like queue depth might need bars if readers want to compare individual samples; a rate can certainly be shown as a filled area when highlighting total load. What matters most is matching the drawing style to the **semantics and resolution** of the data.

## 3. Three Drawing Styles Inside the Same Time Series Panel

### 3.1. Lines: Prioritizing Progression and Anomaly Peaks

Lines connect points along the time axis, helping observers read **trend trajectories**, slopes, peaks, and anomaly durations.

Choose lines for:

- **CPU utilization**, memory working set, queue depth, and gauges where trends matter.
- **Latency p95/p99** or average response time.
- **Request rate**, per-second error rate, and error ratios.
- Two or a few series requiring direct comparison, such as `checkout` vs. `payments`.

For example, a p95 latency line jumping from 0.15 seconds to 1.2 seconds at 14:03 clearly shows the timing and magnitude of the slowdown. Lines are usually easier to read than bars when points arrive every 15 seconds and the panel holds hundreds of points.

**Limitation:** a line bridging two distant samples can trick viewers into assuming data was continuously observed between them. When the backend has gaps, check **Connect null values** and make gaps explicit.

### 3.2. Filled Area: Emphasizing Scale or Contribution

A filled area shades the region between the line and the baseline (typically the 0 axis when appropriate), helping the eye see **scale** and **each component's share**.

Two distinct uses:

- **Single area:** Lines with moderate **Fill opacity**, **Stacking: Off**. Useful for emphasizing utilization or traffic of a single series, though heavy opacity can overshadow small peaks.
- **Stacked area:** Lines + Fill opacity + **Stack series: Normal**. Suitable when series share the same unit and timestamps and represent **non-overlapping parts** of a whole.

For example, `checkout` request rate labeled with `status_class` values `2xx`, `4xx`, `5xx`. These three rate curves can sum to total request rate **if every request is classified into exactly one group**. A stacked area shows total load and error contribution.

**Do not enable stacking just because there are multiple lines.** Latency p50, p95, and p99 **are not additive**; stacking three quantiles into a combined latency is wrong. Likewise, CPU utilization (%) across multiple pods does not automatically sum to "system-wide CPU %" when core counts and denominators differ.

### 3.3. Bars: Emphasizing Individual Intervals or Event Bursts

In **Time series**, Draw style **Bars** draws bars along the time axis. It is intuitive when each point represents **an event count within a window** or **an aggregated value for a bucket**.

Examples:

- HTTP 5xx errors in each **5-minute** period.
- Logs containing `ERROR` in each **5-minute** interval.
- Retries or deployment events bucketed over time.
- Per-minute access rate if comparing discrete intervals clearly, with an accurate **unit label**.

**Distinction to keep in mind:** a bar of 120 at 14:05 **does not automatically mean** "120 requests at exactly 14:05." It may represent **120 requests in the window from roughly 14:00 to 14:05**, depending on how the backend evaluates the expression. Always document **the unit and window width** in the title/description.

### 3.4. Simple Visual Comparison

~~~mermaid
flowchart TD
    A[Reading a time-indexed numeric series] --> B{What does each point describe?}
    B -->|Level / rate / quantile| C{What do you want to emphasize?}
    C -->|Peaks and progression| D[Lines]
    C -->|Scale and additive components| E[Lines + Fill opacity<br/>Stack Normal if appropriate]
    B -->|Count within each interval| F[Time-based Bars]
    B -->|Discrete states| G[Consider State timeline]
~~~

## 4. Configuring Time Series in Grafana

### 4.1. Creating a Panel Using a Shared Data Source

1. Go to **Dashboards → New dashboard → Add visualization** (menu names may vary by version).
2. Select the **Prometheus** data source or a compatible metrics source and enter the query in **Query**.
3. Choose the **Time series** visualization; set a time range containing data, such as `Last 1 hour`.
4. In the panel configuration, locate the **Graph styles** section. Common fields include **Draw style**, **Line interpolation**, **Line width**, **Fill opacity**, **Gradient mode**, **Show points**, **Point size**, **Stack series**, and **Connect null values**. Locations/names may vary across versions.
5. Select Lines or Bars; if you need a filled area, use Lines and raise Fill opacity moderately.
6. Configure **Standard options → Unit**, **Min/Max**, **Display name**, and legend; save the panel to the dashboard.

**Recommended order:** verify the query and unit in **Explore** first; then choose the drawing style and shading. You cannot turn a rate metric into a count by switching Lines to Bars.

### 4.2. Example Configurations by Goal

| Panel Field | p95 Latency Line | Request Rate Area by Status Class | Errors per 5 Minutes Bars |
|---|---|---|---|
| **Draw style** | Lines | Lines | Bars |
| **Fill opacity** | 0–10 (minimal fill) | 40–70 (depending on readability) | Optional; Bars governs rendering |
| **Stack series** | Off | Normal | Off if single series |
| **Unit** | `seconds (s)` or `milliseconds (ms)` per query | `requests/sec` or appropriate rate | `none` / `short`, event count |
| **Y-axis minimum** | Consider 0 to avoid exaggerating variation | Usually 0 when viewing total load | Usually 0 so bar heights stay meaningful |
| **Legend** | Clear service/quantile | Per status class | Named `5xx / 5m` |
| **Tooltip** | Single/All as needed | All to see breakdown at each timestamp | Inspect bucket and count |

The Fill opacity values above are **suggested starting points**, not mandatory settings. For multi-group stacked areas, use distinguishable contrast, keep group order consistent, and avoid colors with misleading semantic connotations.

### 4.3. Standard Options and Field Overrides

**Standard options** apply across all fields/series in the panel, whereas **Field overrides** let you assign a specific drawing style, unit, color, axis, or setting to particular fields/series by name or match rule.

For example, in a panel with three series `success`, `client_error`, and `server_error`, you can configure color overrides to make `server_error` stand out. Do not use overrides purely for "decoration" in ways that put same-unit data on two differently scaled Y-axes without clear explanation.

**Beware of dual axes:** if you need to display latency (ms) alongside request rate (req/s), splitting into two time-synchronized panels is easier to understand; if you must use two Y-axes, clearly label the **unit and axis** of each series to avoid illusory correlation.

## 5. Example 1 — Choosing Lines for CPU Utilization and p95 Latency

### 5.1. CPU Gauge as a Line

If Prometheus collects node exporter metrics with the `mode="idle"` label, an illustrative expression for **average active CPU % per instance** is:

~~~promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

Explanation:

1. `node_cpu_seconds_total` is a counter accumulating CPU seconds in each mode; **do not plot the raw counter** to depict CPU usage.
2. `rate(...[5m])` estimates the fraction of CPU time spent idle over the 5-minute window.
3. `avg by (instance)` averages across CPU cores on each instance.
4. `1 - idle_rate` is the **non-idle** fraction; multiplying by 100 converts it to a percentage.

Use **Time series → Lines**, **Unit: Percent (0–100)**, set Y min to 0, and consider Y max 100 if the real data truly has 0–100% semantics. Each instance becomes a line; filter to a few relevant instances if there are too many series.

**Limitation:** the expression assumes node exporter metrics/labels are present and "non-idle" is accepted as CPU usage in the operational context. Container CPU, cgroup CPU, or core-based CPU measurements use different formulas; always read the actual metric definition.

### 5.2. p95 Latency as a Line

With a **classic bucket-style** Prometheus histogram metric `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

The query returns the estimated **p95 quantile** of request latency for `checkout`, in **seconds**, provided the histogram and label actually exist. Use **Lines** to track anomaly spikes, **Unit: seconds**, with tooltips showing timestamp and p95. If you want to display milliseconds, choose the corresponding display unit in Grafana; **do not** relabel as "ms" without converting values if the panel does not handle unit scaling itself.

**Do not stack p50, p95, p99**: they are distinct statistical quantiles, not independent components of a sum. For **native histograms** or newer metrics, the query may differ; the example above applies to classic histograms with buckets and the `le` label.

### 5.3. Why Not Prefer Bars?

CPU and p95 are typically evaluated across many timestamps, and the primary goal is recognizing **the trajectory of latency/load**. Dense bars at high frequency become hard to read; area charts with heavy fill can mask small peaks. Lines, tooltips, and a focused set of series usually help investigators spot spikes faster.

## 6. Example 2 — Choosing Stacked Area for Traffic Breakdown

Suppose an application emits the counter `http_requests_total` with labels `service="checkout"` and `status_class` (one of `2xx`, `4xx`, `5xx`; other groups may exist). To see **how total requests/s changes** and **which group contributes**:

~~~promql
sum by (status_class) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

On the panel:

1. Select **Time series**, **Draw style: Lines**.
2. Set **Fill opacity** around 40–70 so areas are clear while boundary lines remain visible.
3. Set **Stack series: Normal** when status classes are **non-overlapping** and represent all groups to be summed.
4. **Unit:** requests/sec or appropriate rate unit, **Y min: 0**.
5. Display the legend by `status_class`; **All** tooltip mode helps inspect the breakdown at a single timestamp.

If three series at the same timestamp have values `80`, `15`, and `5` req/s, the top edge of the stacked area is **100 req/s**. The `5xx` band contributes **5 req/s**, or **5%** of the displayed total when all groups are covered. These numbers are illustrative only and do not represent real data.

### 6.1. Normal Stacking vs. 100% Stacking

| Mode | What the Y-Axis Shows | Fits the Question | Risk |
|---|---|---|---|
| **Off** | Each series independently on the same axis | Comparing component trends | Total load is not immediately visible |
| **Normal** | Cumulative sum in original units | Total traffic and component contribution | Wrong if series overlap or differ in unit |
| **100%** | Share of each series out of the selected stack total | How did the request composition shift? | Total load can drop sharply while the chart stays full at 100%; hides absolute scale |

When enabling **100%**, set a percentage-compatible unit and check how Grafana normalizes/renders values in your version. **100% of selected groups** is not automatically 100% of all traffic if the query omits statuses/tenants/services. For assessing load capacity during an incident, prefer **Normal** or pair it with a line panel showing **total req/s**.

### 6.2. Cases That Must Not Be Summed

- **p50, p95, p99 latency:** never stack quantiles.
- **CPU% of node A and node B:** to sum capacity, convert via cores/capacity instead of adding percentages arbitrarily.
- **Total requests/s** stacked with **requests/s by status class**: the total already includes the components; stacking **double-counts**.
- **Two series from the same event log with different labels**: if an event belongs to both groups, stacked area creates an inflated total.
- **Series with different units**, such as MiB alongside req/s.

If you are unsure whether groups are **mutually exclusive** or **exhaustive**, start with Lines, verify the query/labels and an independent total, and only then enable stacking.

## 7. Example 3 — Choosing Bars for Error Counts per Interval

### 7.1. Number of 5xx Requests in a 5-Minute Window

With an application counter bearing the `code` label:

~~~promql
sum(
  increase(
    http_requests_total{service="checkout",code=~"5.."}[5m]
  )
)
~~~

`increase(...[5m])` estimates **the counter increase over a 5-minute window**, handling counter resets and potentially yielding non-integers due to extrapolation; it is not the request count at an instant. Unlike `rate(...[5m])`, which is **requests/second**, `increase(...[5m])` returns **requests in the window**.

Recommended display settings:

- **Draw style: Bars**, **Stack series: Off** when there is only one series, **Unit: short/none** (event count).
- **Title:** `HTTP 5xx (estimated per 5m)`; **Description:** "Value at each point is computed over the preceding 5 minutes."
- **Query step / Min interval:** consider a 5-minute interval if you want bars to represent nearly non-overlapping windows; verify the actual step in **Query inspector**.
- **Y min: 0** and tooltip showing timestamp and estimated count.

**Important note:** In PromQL, `increase(metric[5m])` is evaluated at **each evaluation timestamp**. If Grafana runs the query with a **30-second step**, adjacent bars represent **overlapping 5-minute windows**, not independent buckets. When using bars to state "per 5 minutes," configure step/bucket intentionally and document the calculation. Even a 5-minute step does not turn an extrapolated value into an exact discrete event count.

### 7.2. Loki ERROR Log Count

With Loki ingesting logs from `checkout`:

~~~logql
sum(
  count_over_time(
    {service_name="checkout"} |= "ERROR" [5m]
  )
)
~~~

This is a **LogQL metric query**: it counts matching log lines in the **5 minutes preceding each evaluation timestamp**. Using Time series with Draw style Bars highlights bursts of error logs. You can filter further by `namespace` or `pod` if those labels exist to narrow down scope.

Do not equate ERROR log counts with failed request counts: one request may emit multiple logs or none. `count_over_time` counts ingested **log lines**, which depends on log level, sampling, and retention. When no matching logs exist, the series may be absent rather than returning 0.

### 7.3. When to Use Time Series Bars vs. Bar Chart?

| Goal | What to Consider | Why |
|---|---|---|
| Compare error counts per **5 minutes** across a day | **Time series → Bars** | X-axis is time, supports time zooming |
| Compare total errors by **service name** over a period | **Bar chart** | Category axis is service name, not necessarily time |
| Compare continuous req/s across 300 timestamps | **Time series → Lines** | Less cluttered than hundreds of bars |
| View deployment timing and error impact | Time series combined with **annotations** if available | Annotations mark events without turning them into a fake bar series |

When using a categorical Bar chart, the query or transformations must shape the data into appropriate groups and values; changing the visualization does not automatically aggregate data by service.

## 8. Resolution, Step, and Chart Fidelity

### 8.1. Scrape Interval, Query Step, and Rate Window

Three parameters serve different functions:

| Parameter | Example | Meaning |
|---|---|---|
| **Scrape interval** | Prometheus scrapes every `15s` | Interval at which samples are collected from targets |
| **Query step** | Grafana evaluates query every `1m` | Spacing between values on a range query chart |
| **Range window** | `rate(metric[5m])` | 5 minutes of data used to compute one rate point |

For example, Prometheus scrapes every 15 seconds, Grafana query step is 1 minute, and `rate(...[5m])` is used. Each point on the line represents **the estimated rate over a 5-minute window**, evaluated 1 minute apart. Consecutive windows **overlap**; each point must not be interpreted as an independent 1-minute count.

### 8.2. Max Data Points and Min Interval

Narrow panels or very long time ranges can cause Grafana to pick a large step; brief peaks become less visible. In panel Query options, **Max data points** and **Min interval** let you tune point count and evaluation interval, depending on the plugin/data source.

For instance, if an incident lasted 20 seconds within a 7-day report range, a chart with a 30-minute step can obscure the impact. When investigating:

1. Narrow the **time range** around the suspected spike.
2. Check the actual **step** and the window width of rate/increase functions.
3. Compare the expression in Explore over a narrower range against available source data.
4. Check retention, downsampling, and backend limits before concluding data disappeared.

**Do not raise Max data points indefinitely**: many series × many points makes queries expensive and panels unreadable.

### 8.3. A Changed Shape Does Not Mean Source Data Changed

Lines and bars are simply two ways to render **the same numeric sequence**; however, **interpolation**, **stacking**, **fill**, **Y-axis**, and **step** can create different impressions. Before claiming "the incident just got worse," check:

- Are the query expressions identical?
- Are the data source/tenant and time range identical?
- Do both panels share the same step/interval, transformations, and unit?
- Is any series missing samples or bridging nulls?

Use **Query inspector** or view results as a Table in Explore to verify actual timestamps and values.

## 9. Nulls, Missing Points, Y-Axis, and Visual Pitfalls

### 9.1. No Data Does Not Mean Zero

A series can lose samples due to a DOWN exporter, timeouts, failed scrapes, terminated pods, or undelivered logs/traces. When plotting Lines, depending on **Connect null values**, Grafana may leave **a gap** or bridge across missing points.

**When hunting infrastructure failures**, consider leaving gaps visible so viewers see missing data. Only fill/convert null to 0 when **business semantics** permit and there is evidence that absence of events equals zero events. Especially never turn "metrics not collected" into "CPU is 0%."

### 9.2. Y-Axis Suited to the Metric Type

- **Count bars** should generally start at 0; cutting the axis at 90 makes bars of 100 and 110 look vastly different.
- **Latency lines** can use auto-scaling to show small shifts, provided the unit and Y range are visible; note explicitly if min is non-zero.
- **0–100% ratios** can use a 0–100 axis range so viewers see absolute scale; with auto range, read axis labels before claiming something "doubled."
- **Series with negative values** (e.g., deltas, inventory adjustments) need careful baseline and stacking handling. Do not fill "positive volume" on data without additive meaning.

### 9.3. Too Many Series and Color Palettes

With hundreds of pods, a stacked area turns into an unreadable color band and an oversized tooltip. Prefer:

1. Totals or top N key series via an appropriate query.
2. Grouping meaningfully by service, namespace, or status class.
3. Highlighting a few focus series with overrides or separate dashboard panels.
4. Legends showing the **unit**, metric description, and non-overlapping groups.

**Do not drop series just to tidy up the chart without explaining it**: if a stacked area retains only part of the data, the top edge is no longer the system-wide total.

### 9.4. Annotations, Thresholds, and Transformations

Annotations mark deployments, incidents, or config changes without altering metric data. Thresholds reveal SLO/SLA breaches; colors/thresholds must match verified units. Transformations can join, rename, reduce, or reshape fields before rendering, but **do not create real data** and can drop series if misfiltered.

When a panel looks wrong, verify the underlying query in **Explore** before tweaking overrides or transformations. Switching between Lines and Bars does not fix wrong labels, timezones, sampling, or permissions.

## 10. Practice: Creating Three Panels for the Checkout Service

### 10.1. Prerequisites

You need Grafana with a Prometheus data source returning metrics whose names and labels match the examples; if only Prometheus self-scrape is available, you can substitute the `up` metric or real lab metrics to practice visual settings. Running LogQL requires **Loki with ingested logs**. Do not use example queries to conclude your app has `checkout` data if it is not instrumented.

The goal is a dashboard `Checkout - Time Series Lab` with **three panels sharing the same time range**, e.g., `Last 6 hours`, displayed in a consistent timezone. Use an account with permissions to create/edit dashboards and query the data sources.

### Panel A — Line: p95 Latency

1. Open Explore with Prometheus, run the `histogram_quantile(...)` expression from Section 5.2, and confirm data and the seconds unit.
2. Create a Time series panel with **Draw style: Lines**, **Fill opacity near 0**, **Stack: Off**.
3. Set **Unit: seconds**, title `Checkout - p95 latency`, and a legend describing p95.
4. Save and verify that zooming into a latency spike clearly shows the peak and duration.

**Expected result:** readers can tell when p95 was high, how many seconds it reached, and how long it lasted; p95 is never summed with average or p99.

### Panel B — Area: Request Rate by Status Class

1. In Explore, run `sum by (status_class) (rate(...[5m]))` from Section 6.
2. Set **Lines** + **Fill opacity around 50**, **Stack: Normal**.
3. Set **Unit: requests/sec**, **Y min: 0**; use legend `status_class` and tooltip All.
4. Compare against an independent total requests/s query to verify that the components cover the whole.

**Expected result:** the total area height reflects total requests/s **when components are non-overlapping and complete**; users spot `5xx` rising during anomalous periods.

### Panel C — Bars: Error Requests per 5 Minutes

1. In Explore, run `sum(increase(http_requests_total{service="checkout",code=~"5.."}[5m]))`. If the data source uses `status` instead of `code`, adjust to the actual label.
2. Set **Draw style: Bars**, **Stack: Off**, **Y min: 0**, **count** unit.
3. Set **Min interval/step** near 5 minutes if the goal is comparing nearly independent windows; verify the **actual step** in Query inspector.
4. Set title `Checkout - HTTP 5xx over 5 minutes` and description "Value is the estimated counter increase over the 5 minutes preceding each evaluation timestamp."

**Expected result:** bars compare error intensity across intervals, without claiming each bar is a set of independent discrete events if query windows overlap.

### 10.2. Comparing Three Panels on the Same Timeline

Suppose all three panels spike near **2026-12-08T03:15:00Z** (**illustrative** timestamp):

1. Set the dashboard to a shared **UTC time range**, such as 03:00 to 03:30 UTC.
2. Find when p95 latency rose on the line and when the `5xx` area expanded.
3. Check the interval error bars; determine whether absolute error count increased or only the ratio changed.
4. Open **Explore** from a panel via the supported action to carry over the query and time range for investigation.
5. If Loki is available, run a LogQL query near the anomaly:

   ~~~logql
   {service_name="checkout"} |= "ERROR"
   ~~~

6. If logs contain `trace_id` and Tempo has ingested the trace, open the trace to inspect slow spans. Data links/correlations and permissions must be properly configured; changing the chart shape alone does not create cross-signal links.

## 11. Troubleshooting Table for Misleading Charts

| Symptom | Likely Cause | Fix |
|---|---|---|
| Plotting `http_requests_total` produces a continuously rising slope | Using raw counter instead of rate | Use `rate()` for req/s, `increase()` for count over a window |
| `increase(...[5m])` bars appear every 15 seconds | Query step is smaller than the window; bars **overlap in time** | Adjust step/time range and state each value is the prior 5-minute increase |
| Stacked area exceeds real total requests/s | Overlapping groups or mixing total with components | Check filters, labels, and summation; remove double-counted series |
| Stacked p95+p99 yields an abnormally high curve | Summing quantiles is meaningless | Switch to Lines, Stacking Off |
| 100% stacked is always full, hiding traffic drops | Share normalization obscures absolute scale | Add a total req/s panel or switch to Normal |
| Grafana shows 95 instead of 0.95 or 9,500% | Confusing 0–1 ratio with 0–100% | Pick Percent (0.0–1.0) or Percent (0–100) matching the data |
| CPU shows "0" when the exporter stops | Converting null/no data to 0 | Preserve gaps, check `up` and the data source |
| Short spike vanishes in a 7-day view | Large step, aggregation/smoothing | Zoom in, check Max data points, step, rate window, and downsampling |
| Latency panel has bytes on the Y-axis | Wrong unit/override selected | Fix unit to match metric definition; verify query |
| Lines and Bars on two panels show different numbers | Different query, time range, step, or transformation | Compare raw data in Explore and Query inspector |
| Daily bars shift by a day in local time | Different timezone or calendar bucketing | Check UTC start/end, dashboard timezone, and grouping rules |
| `No data` in error panel while Explore has results | Panel uses wrong data source, variable, time range, or transformation | Check UID, query, time window, and field overrides |

## 12. Guidelines for Choosing Drawing Styles During Incidents

1. **Identify metric semantics** before choosing a style: gauge, raw counter, rate, quantile statistic, or count per window.
2. **Lines** fit fluctuations and peaks, **areas** fit scale/additive components, and **bars** fit interval counts/aggregations.
3. **Choose the Y-axis and unit before visual flair**: s, ms, bytes, requests/s, request count, 0–1 or 0–100%.
4. **Check missing data**: gaps can reflect lost telemetry, not a value of zero.
5. **Keep time range and query step consistent** when comparing two panels; mind `rate()`/`increase()`/`count_over_time()` windows.
6. **Never stack non-additive quantities**, and do not use 100% stacked when absolute load must be seen.
7. **Verify in Explore** before drawing conclusions, and use Loki/Tempo for root-cause evidence when data and links are ready.

## 13. Self-Check Exercises

### Exercise A — Pick the Drawing Style

Choose Lines, Filled area, or Bars; explain why:

| Scenario | Suggestion |
|---|---|
| Track API p99 latency over 2 hours | **Lines**; need to see spikes and timing |
| View req/s by `2xx`, `4xx`, `5xx` groups | **Stacked area** if groups are mutually exclusive and complete |
| Compare HTTP 5xx counts across 5-minute windows | **Bars**, checking window and step |
| Monitor CPU usage % of two nodes | **Lines**; do not sum percentages into an arbitrary total |
| Track Ready/NotReady status over time | Consider **State timeline**, rather than forcing one of the three styles |

### Exercise B — Fix a Chart Error

A team plots `http_requests_total` using Bars and calls each bar "requests/minute." Point out at least two issues and write an alternative PromQL query when you need the request count in a 1-minute window.

**Guidance:** a raw counter is a cumulative total, not a count within one minute. If the metric has suitable labels:

~~~promql
sum(increase(http_requests_total{service="checkout"}[1m]))
~~~

Then verify scrape interval, time range, a ~1-minute query step, document the window, and note how Prometheus extrapolates counters.

### Exercise C — Normal or 100% Stacking?

At time A, a service has 100 req/s consisting of 90 successes and 10 errors; at time B, it has 10 req/s consisting of 9 successes and 1 error. With **100% stacked**, both A and B show 90% success and 10% error share.

**Question:** which chart shows the load drop from 100 down to 10 req/s? Why?

**Guidance:** **Normal stacking** or a total req/s panel shows the true scale; **100%** only depicts composition, not absolute load.

### Exercise D — Investigate a Missed Spike

In a 7-day dashboard, the 5xx rate line looks flat; opening Explore for 30 minutes around the incident reveals a spike. List the parameters to compare and how to verify.

**Guidance:** time range, step, Max data points, Min interval, rate window, query expression, backend downsampling/retention, and query permissions. Compare raw timestamps/values in Explore before concluding the data changed.

### Completion Checklist

- [ ] Can distinguish gauge, raw counter, rate, window total, quantile, and ratio.
- [ ] Know how to configure **Lines**, **Bars**, and **Filled area** in Time series.
- [ ] Know when to enable **Normal stacking**, when not to stack, and the limits of **100% stacking**.
- [ ] Choose accurate units, Y-axis, and legends for p95 latency, request rate, and error count.
- [ ] Correctly explain the roles of scrape interval, query step, rate window, and log count interval.
- [ ] Spot misleading charts caused by raw counters, missing data, dual axes, or too many series.
- [ ] Cross-check at least one chart against Explore query data and know when to pivot to logs/traces.

## 14. Official Documentation

- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Bar chart visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-chart/).
- [Grafana — State timeline visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/state-timeline/).
- [Prometheus — Functions: rate, increase, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/).

**Key Takeaways:** **Lines** help read trends and peaks of gauges, rates, and latencies; **filled areas** convey scale and components when additive; **bars** compare counts across time windows. A trustworthy chart must state **the quantity, unit, time range, and how each point is computed**, without hiding missing data or producing invalid totals via stacking.
