# Choosing a Reduction: Last, Last (not null), Mean, Min, or Max

> **Chapter:** Metrics and Thresholds  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to visualize metrics from Prometheus and compatible sources, while correlating with logs in Loki and traces in Tempo during incident analysis. This lesson focuses on choosing the appropriate **Reduce** operation in panels and transformations: **Last**, **Last (not null)**, **Mean**, **Min**, and **Max**; and how a single number reduced from a time series affects thresholds, No data states, and operational decisions.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why Stat, Gauge, and Bar gauge often need to reduce many data points to **one representative number**, whereas Time series retains point history.
2. Distinguish **Last**, **Last (not null)**, **Mean**, **Min**, and **Max**.
3. Compute the result of all five reductions on a series containing normal values, **0**, and **null**.
4. Choose a reducer based on the operational question: near-current state, typical value in a range, minimum, or maximum.
5. Recognize cases where **Last (not null) displays stale data as current**, or **Mean hides a short spike**.
6. Distinguish Grafana panel reduction from **PromQL aggregation** across series and Prometheus **range functions**.
7. Combine reducers with units, thresholds, colors, No data, and the time picker without distorting SLI semantics.
8. Verify results in Grafana using Explore, Table view, transformations, Query Inspector, and related metrics/logs/traces sources.

**Core question:** "Does the single number on this panel represent the **last point**, the **last valid sample**, the **typical level**, or an **extreme within a time range**?"

## 2. Why Is Reduction Needed?

A PromQL expression run in Range mode can return dozens to thousands of points per series. A **Time series panel** normally plots the entire line; however, **Stat** or **Gauge** must decide which single number to show. That is the job of Grafana's **calculation/reducer** or a pre-computed operation in the query.

For example, suppose a service has measured latency across five timestamps:

| Timestamp | Latency value (ms) | Meaning |
|---|---:|---|
| 10:00 | 120 | Value received |
| 10:01 | 150 | Value received |
| 10:02 | null | No value at this timestamp |
| 10:03 | 900 | Latency spike |
| 10:04 | null | Missing sample at the end point |

From the same series, a user may want to know:

- **Value at the last timestamp?** The Last result may be **null**.
- **Latest still-present value?** Last (not null) is **900 ms**.
- **Average latency of present values?** Mean is **390 ms**.
- **Lowest value?** Min is **120 ms**.
- **Highest value?** Max is **900 ms**.

All five results can be computed accurately, yet they answer **five different questions**. A red Gauge when Max = 900 ms cannot automatically be described as "current latency 900 ms". Nor does a Stat using Last (not null) = 900 ms tell you when the target stopped sending data.

~~~mermaid
flowchart TD
    A["Data returned by query: one or more series"] --> B["Time range / field to evaluate"]
    B --> C{"Panel question?"}
    C -->|At the end point| D["Last"]
    C -->|Last sample with a value| E["Last not null"]
    C -->|Typical level of samples| F["Mean"]
    C -->|Lowest level| G["Min"]
    C -->|Highest peak| H["Max"]
    D --> I["Stat / Gauge / Table"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["Units, thresholds, colors, and decisions"]
~~~

## 3. Conditions That Must Be Held Constant When Comparing Reducers

A reduction is meaningful only when you know **what data** it operates on. Before comparing Last with Mean or Max, record:

| Factor | Verification question |
|---|---|
| **Datasource** | Which Prometheus instance does the query hit? Is the environment right? |
| **Expression** | Does it return requests/s, error ratio, p95 latency, or counter total? |
| **Series count** | Does the query return one aggregated series or multiple series by service/region? |
| **Time range** | Last 5m, Last 1h, Last 24h, or an absolute historical window? |
| **Query mode** | Instant once at timestamp T, or Range repeatedly from start to end? |
| **Query step** | How far apart is each evaluated point? Could a spike be skipped? |
| **Function window** | `rate(counter[5m])` or `avg_over_time(gauge[1h])`? |
| **Null and No data** | Is there a final sample? Are series absent, or does a series have null points? |
| **Unit** | Milliseconds, seconds, requests/s, bytes, 0–1 ratio, or 0–100 percent? |
| **Transformations** | Were frames joined, merged, grouped, or reduced multiple times before display? |

**Keep the query, time range, and filters identical before testing a different reducer.** If two panels differ in both expression and reduction, the difference in output cannot be attributed solely to the reducer.

## 4. Last — The Final Value

**Last** takes the **final value in a field/series** in the data order received and processed by Grafana. For a Time series sorted in ascending timestamp order, that is usually the value at the **last point present in the result**.

In our example:

~~~text
10:00       10:01       10:02       10:03       10:04
 120         150         null         900        null
                                                ↑
                                       Last = null
~~~

Last reflects the state at the final point of data fed into the reducer; how null is rendered depends on the panel and version. **Do not assume** Grafana always generates a null point at the end of the time range when the backend stops returning a series. If the backend returns no points after 10:03, the actual last point in the frame may be 900, in which case Last also picks 900 even though the current time is already 10:04.

### 4.1. When to Choose Last?

- A query returns a gauge series with regular samples and you want the value at the end of the display range.
- You need a Stat of the latest state where a **null at the end point must be noticed** if the data explicitly has a null point.
- Data has reliable timestamps, proper ordering, and an appropriate time range/step.
- You want to compare an end point against first or historical values without aggregating the whole window.

Example: when a **queue_depth** series updates regularly, Last represents queue depth at the final queried point.

### 4.2. Limitations of Last

- **Last does not automatically check freshness**: the last value may be older than the current wall-clock time.
- If the time picker is set to a historical range, Last reflects the **end point of the historical range**, not the current state.
- When the end point has no data, the result depends on the actual data and how the panel represents null.
- With multiple series, each series has its own Last; they do not automatically form one service-wide number.
- If the query already uses rate or sum, Last is the final value **of the processed calculation**, not the raw counter value.

**Naming tip:** "Queue depth — last recorded value" is clearer than "Current queue depth" if freshness has not been verified.

## 5. Last (not null) — The Last Valid Value

**Last (not null)**, often labeled **Last \*** or **Last (not null)** in Grafana depending on version, skips **null** values and selects the **final non-null sample** in the field/series.

In the illustrative series:

~~~text
10:00       10:01       10:02       10:03       10:04
 120         150         null         900        null
                                   ↑
                         Last not null = 900
~~~

The calculation returns **900 ms**, even though the 10:04 point is missing. This is convenient when data has brief null gaps due to query behavior, joins, or sparse metrics, but easily misleads viewers when the backend stops ingesting.

### 5.1. When to Choose Last (not null)?

- You want to show the **last available measurement** rather than letting a trailing null leave the panel blank.
- Some series are emitted on events and have natural gaps; the prior state remains useful for reference.
- The dashboard clearly states this is the **"last observed value"**, without claiming the data is live.

Example: a panel about the latest occurrence of an error log may care about the last existing value/record, but must include the **event timestamp**, because the absence of new logs could be normal or could mean a broken pipeline.

### 5.2. Biggest Risk: Keeping a Stale Number as "Current"

Suppose a service stops emitting metrics at 10:03. By 10:20, a Stat using Last (not null) can still show **900 ms** if queried over a range that still includes the 10:03 sample. Viewers can easily mistake this for "latency at 10:20 is 900 ms".

To mitigate this:

1. Explicitly label **"Last recorded sample"** instead of **"Current"**.
2. Display or check the **newest sample timestamp**.
3. Maintain an independent **freshness** measurement or target scrape health check.
4. Use missing-data thresholds aligned with the collection interval.
5. On operational dashboards, never treat Last not null as the sole proof that a service is healthy.

### 5.3. Never Ignore Zero

**0 is a valid value**, not null.

~~~text
Series B: [15, null, 8, 0, null]
Last            = null
Last not null   = 0
Mean            = 7.666... 
Min             = 0
Max             = 15
~~~

Last (not null) selects **0**; it must not skip back to **8** just because a dashboard author assumes 0 is "unimportant". If the metric is **request rate**, 0 may mean no traffic; if the metric is **error ratio**, 0 may mean no errors given traffic; if the metric is a broken signal, 0 may be an erroneous result requiring source verification.

## 6. Mean — Arithmetic Mean of Values in the Field

**Mean** computes the arithmetic average of the numeric values present in a field/series received by the reducer. Typically, null points do not participate in the calculation:

~~~text
[120, 150, null, 900, null]
Mean = (120 + 150 + 900) / 3
     = 390 ms
~~~

### 6.1. What Question Does Mean Answer?

Mean suits questions like:

- "What is the **average of the queried points** in this range?"
- "What was the **typical** CPU load or queue depth during the shift?"
- "Did the gauge fluctuate around an acceptable level?"
- "Did the value drop over time or was there just a brief spike?"

It is not automatically a time-weighted average or a request-weighted average.

### 6.2. Pitfall: Mean of Points Is Not an Exact Time-Weighted Average

Suppose a Grafana result only contains three samples at 10:00, 10:01, and 10:10. Taking the arithmetic mean of three samples gives each point **equal weight**, even though the 10:01–10:10 gap is longer than 10:00–10:01.

When the query step is uniform, data is complete, and the expression is appropriate, the Mean of points may approximate the period average. However, when points are missing, downsampled, sparse, or rounded differently by the backend, Mean must not be treated as an exact **time-weighted average**.

### 6.3. Pitfall: Mean Hides Spikes

In the example, the **900 ms** spike is "smoothed down" to **390 ms**. If the error threshold is 700 ms:

- Mean = 390 ms → the panel may be green.
- Max = 900 ms → the threshold was breached among the queried points.

Thus, Mean works well for a **general overview** but can miss brief anomalies. On SLO or incident dashboards, consider adding **Max**, **p95/p99**, or Time series to expose tail risk.

### 6.4. Mean of Ratios Is Not Necessarily the System-Wide Ratio

Suppose there are two regions:

| Region | Requests in window | Errors | Error ratio |
|---|---:|---:|---:|
| A | 1,000 | 10 | 1% |
| B | 10 | 5 | 50% |

The arithmetic mean of the two regional ratios is **(1% + 50%) / 2 = 25.5%**. Yet the system-wide error ratio is **(10 + 5)/(1,000 + 10) ≈ 1.49%**.

These are two different quantities. To compute the overall ratio, aggregate the **numerators and denominators appropriately** before dividing, rather than taking the Mean of two ratios with vastly different traffic volumes.

## 7. Min — Minimum Value

**Min** picks the lowest numeric value in the field/series within the queried range:

~~~text
[120, 150, null, 900, null]
Min = 120 ms
~~~

### 7.1. When to Choose Min?

- You want to know the **lowest level** of free capacity, available replicas, or queue depth in a window.
- Tracking the **floor** of a metric where low values are dangerous, such as free disk space or minimum healthy replicas.
- Finding when or how sharply a value dropped after an event.

For example, for **free disk percent**, a Stat "Min free disk in 24h" reveals the riskiest point observed in that window. If only Last were displayed, the disk might have been cleaned up and the panel would hide the danger that occurred.

### 7.2. Avoid Using Min for "Lower Is Better" Metrics When Answering a Different Question

If an error ratio has a single **0%** point among many 20% points, Min = 0% can make a dashboard look spotless without reflecting actual service quality. To know the **worst error level**, use Max; to know if errors are still occurring now, use an appropriate Last/Instant query; to see the full trajectory, use Time series.

### 7.3. Min Depends on Resolution

If data is queried only every 5 minutes, a low value occurring between two timestamps might be absent from the frame. Min is the **minimum of the returned data points**, not a guarantee of the continuous absolute minimum of the system.

If you genuinely need the minimum of a raw gauge over a window, you can use a PromQL function like **min_over_time** so the backend inspects samples in the window, then verify stored resolution.

## 8. Max — Maximum Value

**Max** picks the highest numeric value in the queried field/series:

~~~text
[120, 150, null, 900, null]
Max = 900 ms
~~~

### 8.1. When to Choose Max?

- You want to know **how high a metric peaked** during the window.
- Finding spikes in CPU utilization, queue depth, latency, or connection count.
- Evaluating threshold breaches for metrics where higher is worse.
- Comparing versions/regions by observed maximum, clearly stating the window and resolution.

Example: "Max checkout p95 latency — 1 hour" can sit usefully beside "p95 latency — last 5 minutes". One panel captures the historical peak, while the other shows the state near the end timestamp.

### 8.2. Max Does Not Measure Incident Duration

Max = 900 ms does not tell you whether the spike lasted **one point**, **five minutes**, or **one hour**. To assess impact, you need:

- A Time series with sufficiently granular timestamps and step.
- Traffic/request counts during the threshold breach.
- Well-defined breach duration or breach count statistics.
- Logs, traces, and deployment timestamps to identify the cause.

**Max is overly sensitive to outliers** when data is noisy or contains bad samples. Do not let a single unreliable anomalous sample automatically drive production actions; verify signal quality.

### 8.3. Max Can Also Miss True Peaks

When a panel runs a Range query with a 5-minute step, Max only sees the points evaluated by the backend. A 30-second spike between two timestamps may not show up. Using a smaller query step can help if the backend holds enough raw samples and the expression does not smooth spikes; increasing panel resolution cannot recreate samples that were never collected.

If you need the raw peak of a gauge over time, **max_over_time(metric[1h])** in Prometheus can reflect the maximum of input samples over 1 hour, unlike the Max of points after querying and transformation.

## 9. Comparison Table of the Five Reductions

Using the example series **[120, 150, null, 900, null]** (ms), assuming points are ordered by time:

| Reducer | Result | Question answered | Common risk |
|---|---:|---|---|
| **Last** | null | What is the value at the last point in the frame? | Missing end sample or frame lacks trailing null |
| **Last (not null)** | 900 | What is the last present sample? | Stale number mistaken for current |
| **Mean** | 390 | What is the arithmetic mean of valid points? | Hides spikes; not automatically time-weighted |
| **Min** | 120 | What is the lowest value among the points? | Makes bad metrics look good if wrong direction chosen |
| **Max** | 900 | What is the highest value among the points? | Does not indicate duration; vulnerable to outliers |

| Practical goal | Suggested reducer | Recommended panel title |
|---|---|---|
| CPU at end of window, with freshness check | Last | "CPU — last sample" |
| Last measured value of a sparse series | Last (not null) | "Last observed value — with timestamp" |
| Typical queue depth level over 1h | Mean | "Average queue depth of points — 1h" |
| Worst free disk level in 24h | Min | "Lowest free disk — 24h" |
| Highest p95 latency in 1h | Max | "Peak p95 latency — 1h" |
| When did error rate start rising | **Do not reduce to one number** | "Error rate over time" (Time series) |

Choose the reducer **after deciding what action the viewer needs to take**. Many questions should not be forced into a single number.

## 10. Configuring in Grafana Stat, Gauge, and Bar Gauge

Menu labels may vary by Grafana version, but the general workflow is:

1. Open the dashboard and click **Edit** on the target panel, or create a new panel.
2. Select the right datasource, query, and time range.
3. Set query type to **Range** if you want the backend to return a time series so the panel computes Last/Mean/Min/Max over its points.
4. Choose the appropriate **Stat**, **Gauge**, or **Bar gauge** visualization.
5. Under **Value options**, set **Show = Calculate** (if available) and select **Calculation**: Last, Last (not null), Mean, Min, or Max.
6. Set a panel title/description clearly stating the reducer, time range, and unit.
7. Check which **field** is targeted: if the query returns multiple series or fields, the panel may display multiple values or require further aggregation.
8. Only then configure **Thresholds**, **Value mappings**, **Standard options/Unit**, and colors.
9. Open **Table view/Inspect** or **Explore** to verify values before and after reduction.

### 10.1. Show = Calculate and Show = All values

Many visualizations provide options along these lines:

- **Calculate:** computes one reducer per field/series processed by the panel.
- **All values:** displays multiple data values from the frame, often with options to limit item count and select fields.

Do not confuse **picking one calculation** with **limiting to a single field**. If PromQL returns 12 series by region, a Last calculation can produce **12 numbers**, one per region, instead of a single "system-wide Last".

### 10.2. One Query, Multiple Series

Suppose the query is:

~~~promql
sum by (region) (
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

The query returns one series per **region**. If Stat selects Last:

- Region A has one Last value.
- Region B has another Last value.
- Without aggregating them first, there is no basis to treat their mean or sum as a single default value.

If you want the **overall checkout request rate**, change the query to:

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

Only then apply Last or Mean **over time** depending on the question. These are two computations along two different dimensions: **summing across series** and **reducing across timestamps**.

### 10.3. Gauge Does Not Automatically Decide the Right Threshold

Gauge displays one number and its level relative to min/max or thresholds. If **Max** over 24h is selected, Gauge shows the 24h peak, not instantaneous CPU. If **Mean** is selected, Gauge shows the average of the queried points.

Set the unit and title accurately. A Gauge showing a red zone is not automatically a formal operational alert.

## 11. Reduce Transformation vs. Query-Layer Reduction

Grafana has **Transformations → Reduce** to compute operations such as Last, Last not null, Mean, Min, and Max on received data frames. Many visualizations also have **Value options → Calculation**.

These two places are related but not identical in usage:

| Approach | Where it runs | Meaning |
|---|---|---|
| **Value options → Calculation** | Panel visualization layer | Chooses the representative number Stat/Gauge displays from each field/series |
| **Transformations → Reduce** | After querying data, before visualization | Turns fields/series into reduced results for downstream processing steps |
| **PromQL avg_over_time / max_over_time** | Prometheus backend | Computes directly on raw samples inside a window at each evaluation timestamp |
| **PromQL sum / avg / min / max** | Prometheus backend | Aggregates across multiple series at each timestamp via vector matching/grouping |
| **Recording rules** | Backend, prior to Grafana query | Produces precomputed series on a rule evaluation schedule |

### 11.1. The Reduce Transformation Can Change Table Structure

Depending on the Grafana version, the Reduce transformation offers result modes such as **reduce fields** or **series to rows**:

- **Reduce fields:** replaces series fields with the corresponding reduced results in the output structure.
- **Series to rows:** turns each series/field into a row with calculation columns, convenient for Tables or ranking.

Inspect the result after each transformation because **downstream steps operate on the transformed structure**, not the original raw time series.

For example, selecting **Mean** and **Max** per region can yield a table like:

| Region | Mean latency | Max latency |
|---|---:|---:|
| A | 180 ms | 450 ms |
| B | 280 ms | 900 ms |
| C | 120 ms | 150 ms |

These numbers are illustrative; if a Time series goes through Reduce and loses its time column, you may lose the ability to drill down by timestamp within that panel.

### 11.2. Transformation Order Matters

Consider a panel with multiple queries:

~~~text
Prometheus Query A/B
       ↓
Join / Merge / Filter
       ↓
Reduce (Mean, Max, Last not null)
       ↓
Sort / Organize fields
       ↓
Table / Stat
~~~

If **Join** before Reduce is swapped to **Reduce** before Join, the result can differ, especially when series have unsynchronized timestamps or many nulls. When debugging a panel, inspect the **transformation order**, input fields, and how nulls are introduced during joins.

### 11.3. Avoid Unintentionally Reducing Twice

A PromQL query already computing **avg_over_time** may return a 5-minute rolling average series. If Grafana then applies Mean to that series over 1 hour, you are taking the **average of 5-minute rolling averages**. That is not necessarily the raw sample average or user latency across the full hour.

Write a clear description: "Mean of 5m p95 points over 1h" is completely different from "p95 latency of all requests over 1h".

## 12. Comparing Panel Reducers and PromQL Range Functions

Prometheus provides functions such as:

~~~promql
last_over_time(node_memory_MemAvailable_bytes[1h])
~~~

~~~promql
avg_over_time(node_memory_MemAvailable_bytes[1h])
~~~

~~~promql
min_over_time(node_memory_MemAvailable_bytes[1h])
~~~

~~~promql
max_over_time(node_memory_MemAvailable_bytes[1h])
~~~

These expressions are evaluated **on the Prometheus side**, using samples in the one-hour window before each timestamp T. Return values do not necessarily match the same-named panel reducers:

| Feature | Data scope typically evaluated | Why can it differ? |
|---|---|---|
| Grafana **Last** | Final point in received field/frame | Query step, frame structure, and timestamp |
| Grafana **Last not null** | Final non-null point in field/frame | May pick a stale number across the whole query range |
| PromQL **last_over_time(metric[1h])** | Last sample of metric inside the 1h window at T | Window controlled by PromQL; backend ignores data outside window |
| Grafana **Mean** | Mean of numeric points in frame after query | May have undergone step, aggregation, and transformations |
| PromQL **avg_over_time(metric[1h])** | Mean of raw samples in 1h window | May use more samples than Range query returned points |
| Grafana **Min/Max** | Extremes of returned points | May miss peaks between evaluation steps |
| PromQL **min_over_time/max_over_time** | Extremes of samples in selected window | Depends on raw sampling, retention, and window |

### 12.1. Example: 30-Second CPU Spike and 5-Minute Step

Suppose CPU hits 95% for 30 seconds then drops to 25%. Prometheus scrapes every 15 seconds; Grafana runs a Range query for **cpu_usage_ratio** with a 5-minute step.

- Panel Reduce **Max** sees only the points in the Range query frame; it may miss the 95% spike.
- An Instant query using **max_over_time(cpu_usage_ratio[1h])** at the end of the range can see the 95% sample if the spike falls inside the window and raw samples are still retained.
- If the source never collected a sample during those 30 seconds, neither approach can recover the spike.

**Backend calculation is not always better than panel Reduce.** Choose where to compute based on semantics, verifiability, backend cost, and expression reusability.

### 12.2. Distinguishing avg_over_time and avg Across Series

~~~promql
avg_over_time(node_load1{instance="node-a"}[1h])
~~~

Computes the average **over time** for the node-a series over a 1-hour window.

~~~promql
avg by (cluster) (node_load1)
~~~

Computes the average **across series** per cluster at each evaluation timestamp.

Combining both requires thinking through both dimensions, such as averaging over time first and then aggregating by cluster, or vice versa. Results may differ if instances have missing data or unequal sample counts.

## 13. Instant and Range Change Reducer Meaning

In the Grafana Prometheus datasource, the same expression can be executed as **Instant** or **Range**.

| Mode | Data fed to panel | Reducer meaning |
|---|---|---|
| **Instant** | Single evaluation at T, usually one value per series | Last/Mean/Min/Max on one point usually match per series |
| **Range** | Multiple evaluations from start to end with a step | Mean/Min/Max summarize points across range; Last takes final point |
| **Range + Reduce** | Series collapsed into numbers | Must clearly state range length and resolution |
| **Instant with over_time function** | Backend aggregates raw samples in range selector before returning | One number, but computed over an explicit data window |

Example with the same expression:

~~~promql
sum(rate(http_requests_total{service="checkout", env="prod"}[5m]))
~~~

- **Instant:** RPS value for the 5-minute window before T.
- **Range:** RPS series at each evaluation timestamp corresponding to a rolling 5-minute window.
- **Range + Mean:** mean of the rolling 5-minute RPS points across the dashboard time range.
- **Range + Max:** peak among the rolling RPS values returned by the query.

If you want the **total number of requests across the whole range**, do not treat Mean or Max of RPS as total requests. Use an integral or proper counter-increase expression, such as **increase(counter[1h])** with defined scope and semantics.

### 13.1. Question to Ask Yourself When Using Stat

"In this panel, Calculate = Mean is the average of **which points**?"

If you do not know the answer, first open Time series/Table view or Explore to inspect point counts and timestamps. This simple step prevents many semantically broken dashboards.

## 14. Reducers and Thresholds: One Threshold, Many Interpretations

Thresholds in Grafana are typically used to apply colors, change display status, or mark limits on a panel. **Thresholds evaluate only the number entering the visualization**, so changing the reducer can change colors even when underlying telemetry has not changed at all.

Suppose latency in ms has illustrative thresholds:

| Value | Level |
|---:|---|
| Less than 300 ms | Green |
| 300 ms to under 700 ms | Yellow |
| 700 ms and above | Red |

With the series **[120, 150, null, 900, null]**:

| Calculation | Value | Color under thresholds above | True message |
|---|---:|---|---|
| Last | null | Depends on No data/value mapping | Final point has no value in illustrative frame |
| Last (not null) | 900 ms | Red | Final valid sample is high, but check timestamp |
| Mean | 390 ms | Yellow | Average of queried points is in yellow zone |
| Min | 120 ms | Green | There was at least one good point |
| Max | 900 ms | Red | There was at least one point exceeding threshold |

**The threshold is not wrong; the question asked of the reducer may be wrong.** If a dashboard aims to reflect "current latency", using Max over 24h keeps the panel red even after the service has recovered. If a dashboard aims for "worst today", using Last makes a resolved incident disappear from the summary number.

### 14.1. Visual Thresholds Are Not Automatically Grafana Alerting

A red Stat **does not mean an alert rule** is running, sending notifications, or managed in Grafana Alerting. Alert rules have their own evaluation schedule, expressions, conditions, No data/error handling, pending period, and notification policies.

If you need threshold alerting, define an **independent alerting expression**, calculation window, and notification workflow. Do not rely solely on panel color settings.

### 14.2. Threshold Direction Depends on the Metric

- **HTTP 5xx errors, latency, CPU saturation, queue depth:** higher is usually worse, so Max can help spot peaks.
- **Free disk, available replicas, cache hit rate:** lower is usually worse, so Min can find the worst moment.
- **Throughput/request rate:** either high or low can merit attention depending on expected load, so a simple one-sided color scheme can mislead.
- **Error ratio:** needs traffic as denominator. 0/0 is not "0% good errors".
- **SLO burn rate:** must calculate time and burn level accurately; Mean/Max of a burn rate series must explicitly state the range.

### 14.3. Units and Thresholds Must Share the Same Scale

If PromQL returns **error ratio = 0.05**, that is **5%**. With a Grafana percent unit on the **0–1** scale, thresholds for 1% and 5% are set as **0.01** and **0.05**. If the query multiplies by 100 to return **5**, you must use a 0–100 unit and thresholds **1**, **5**.

Similarly, a histogram latency returning **seconds** on a panel configured as **milliseconds** without proper conversion will break thresholds. Verify raw values and unit/scale before applying colors.

## 15. No Data, Null, NaN, 0, and Stale Data

A reduction can return a "healthy-looking" number even while the source is failing. Distinguish these situations:

| State | Example | What must be checked |
|---|---|---|
| **Valid 0** | Error rate is 0 with sufficient requests and samples | Denominator/traffic, query, scope |
| **null in frame** | Point 10:04 has no value | Frame after join/transform, how panel handles it |
| **No data / no series** | Prometheus returns no series for query | Targets, labels, staleness, time range |
| **NaN/Inf** | Division by 0 or abnormal arithmetic | Denominator, expression, datasource/panel rendering |
| **Stale sample** | Latest point 10:03, now 10:20 | Timestamp, scrape health, ingestion delay |
| **Query/backend error** | Timeout, auth error, or syntax error | Data source API, permissions, expression |

### 15.1. Last not null Is Not a Freshness Checker

One way to check sample age in Prometheus for a series still selected in an instant query:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

The result expresses the age of the **up** sample in seconds at evaluation time, if the series is still present in the result. Because Prometheus uses **staleness/lookback**, once a target no longer has valid series, the query may return **No data** rather than a very large age number.

Combine:

- Scrape health of **up** for the exact job/instance.
- Sample freshness on critical series.
- Ingestion pipeline lag if the source uses batches/collectors.
- Clear **No data** display rules instead of silently replacing null with 0.
- Freshness criteria based on the actual scrape interval (e.g., a 15s target differs from a 60s target).

### 15.2. Do Not Confuse No Data with "No Events"

No error logs in Loki can mean **no error logs were emitted**, **no traffic**, **broken pipeline**, **wrong filter**, or **retention expired**. A Reduce operation on a LogQL metric query cannot determine the reason on its own.

A trace missing from Tempo can be due to **sampling**, **missing instrumentation**, **receiver error**, **wrong time range**, or **trace retention expiry**. Taking Max/Mean on a panel does not solve missing traces.

## 16. Using LogQL and Traces Semantically

Grafana does not display only Prometheus. The same reducer concepts appear in panels using **log metric queries** or metrics derived from traces.

### 16.1. Metric Queries from Loki

Example counting error logs in each 5-minute window, assuming streams have labels and JSON logs following an illustrative schema:

~~~logql
sum(
  count_over_time(
    {service_name="checkout", env="lab"}
    | json
    | level="error"
    [5m]
  )
)
~~~

If the Range query returns rolling 5-minute error log counts:

- **Last:** error log count for the window near the end point.
- **Mean:** average of rolling 5-minute error log counts across the time range.
- **Max:** peak error log count among evaluated windows.
- **Min:** window with the lowest error log count among queried points.
- **Last not null:** last point with a value, which can be stale if streams or queries are missing.

**Important:** error log count does not necessarily equal failed HTTP request count. One request may emit multiple logs or none. Do not use "Max logs in 5m" as "Max failed requests" without defining the correlation.

### 16.2. Traces and Trace-Derived Metrics

Tempo stores spans/traces; in Explore, query TraceQL to inspect specific traces:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Results are typically used to **open traces/spans and analyze the request path**, not by default as a metric series reducible via Mean/Max like Prometheus.

If the system has **TraceQL metrics** or a compatible metrics-generator, numeric series for latency, errors, or throughput **derived from traces** may exist. In that case, check:

- Datasource version and feature support.
- Whether sampling prevents traces from representing all traffic.
- Duration units and query scope.
- How the base statistic is computed before Grafana runs Reduce again.

When investigating a Max latency spike, open slow traces from the same time frame, filter by service/operation, and inspect slow spans. **A reducer does not replace reading traces.**

## 17. Designing a Dashboard Combining Last, Mean, Min, and Max

A good operational dashboard usually does not force viewers to pick **one reducer for every question**. It provides complementary views.

Suppose you want to monitor checkout during a 1-hour shift:

~~~text
┌───────────────────────────────────────────────────────────────────────┐
│ Checkout | env=prod | Time range: Last 1h | Refresh: 30s             │
├─────────────────────┬─────────────────────┬───────────────────────────┤
│ Stat: Error ratio    │ Stat: Latest RPS    │ Stat: sample freshness    │
│ Last or Instant      │ Last or Instant     │ Instant + clear No data   │
├─────────────────────┼─────────────────────┼───────────────────────────┤
│ Stat: Mean RPS 1h    │ Stat: Max 5xx 1h   │ Stat: Min free disk 1h    │
│ Mean                │ Max                │ Min                       │
├─────────────────────┴─────────────────────┴───────────────────────────┤
│ Time series: Error ratio, RPS, p95 — preserves full 1-hour trend      │
├───────────────────────────────────────────────────────────────────────┤
│ Links Explore Prometheus → Logs Loki → Traces Tempo                   │
└───────────────────────────────────────────────────────────────────────┘
~~~

**Design recommendations:**

- Each Stat clearly states its **window** and **calculation**.
- Stats for **current state** have explicit freshness/No data indicators.
- Stats for **worst/best** sit alongside Time series to show timing and duration.
- With multiple series by region, provide a Table comparing regions rather than aggregating without basis.
- For critical SLIs, PromQL aggregates traffic/errors accurately before sending results to Grafana.
- Include data links to logs/traces during spikes if instrumentation and linking are configured.
- Dashboard/descriptions never treat red color as a formal alert.

## 18. Hands-on Practice in Grafana

### 18.1. Prerequisites

Assume an environment with Grafana and a queryable Prometheus datasource. Many lab environments have the **up** metric from Prometheus self-scraping; if not, choose an existing gauge or counter metric.

The exercise has two tracks:

- **Track A:** practice reducers using a series with real data from Prometheus. With **up** steady at 1, reducers may all return 1; that result still demonstrates proper configuration.
- **Track B:** use an illustrative value set in this lesson to calculate results by hand and explain nulls/spikes. To display sample numbers directly in Grafana, TestData DB or pre-installed fixtures can be used **if the environment supports them**; do not assume test plugins/data exist by default.

Do not cause outages or alter production scrapes just to create null examples.

### 18.2. Step 1 — Verify Source Data in Explore

Open Explore, select the Prometheus datasource, and run:

~~~promql
up
~~~

Pick a job/instance that has series and data in the time range. Inspect labels, timestamps, and target status. If **up=1**, conclude only that the target scrape succeeded at that sample; it does not mean the business application is healthy.

If fluctuating metrics like queue depth, CPU, or request rate are already available, prefer them for Mean/Min/Max so differences are visible.

### 18.3. Step 2 — Create a Stat with Last

1. Open the lab dashboard and create a **Stat panel**.
2. Choose a Range query for a verified series.
3. Set the time range to **Last 1h**.
4. Under **Value options**, choose **Show = Calculate**, calculation **Last**.
5. Record the result and how the panel represents missing trailing data.
6. Save a meaningful panel name like **"Target up — last sample in 1h"**.

If the query returns multiple targets, each target may produce a separate Stat; filter to one target or manage displayed series count appropriately.

### 18.4. Step 3 — Compare Last and Last not null

Duplicate the Stat:

- Panel A: **Last**.
- Panel B: **Last (not null)**.

Keep datasource, query, time range, and variables identical. If the source always emits valid samples, both panels may show the same output. **Do not conclude the setting does nothing.** Use an illustrative dataset with nulls or a safe lab fixture to explain the difference, and discuss how Last not null retains stale values.

### 18.5. Step 4 — Try Mean, Min, and Max

Create three Stat panels from the same Range query, changing only the calculation:

- **Mean:** average of returned points.
- **Min:** lowest level.
- **Max:** highest level.

Record the time range, query step if available, and each panel's result. Switch the same query to **Time series** to locate lows/highs; observe why a single number like Max cannot tell how long a spike lasted.

### 18.6. Step 5 — Test Thresholds

On a latency or CPU series with a verified unit, set an illustrative threshold set.

Example with latency in **milliseconds**:

| Band | Value range |
|---|---|
| Green | Under 300 ms |
| Yellow | From 300 to under 700 ms |
| Red | 700 ms and above |

Compare the colors of Mean and Max on the **same data**. If Mean is green/yellow and Max is red, note that they are two different summary measures, not a Grafana contradiction. Verify raw values, field unit, and threshold direction.

### 18.7. Step 6 — Try with an Error-Rate Query

If a demo service exposes labeled HTTP request counters:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="lab", status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{service="checkout", env="lab"}[5m])
)
~~~

Run Range, creating:

- Stat **Last**: error ratio near the end timestamp.
- Stat **Mean**: average of rolling 5-minute error-ratio points.
- Stat **Max**: highest error ratio at queried timestamps.
- Time series: error trajectory curve for comparison.

Do not treat Mean ratio as the overall request ratio if traffic varies sharply over the hour. If real counters are missing in the lab, do not fabricate results; use synthetic labeled data or complete the theoretical analysis.

### 18.8. Step 7 — Verify in Query Inspector and Transformations

For a panel displaying a number:

1. View **Table view / Inspect data** to identify input points/fields.
2. View **Query Inspector** if permitted to see mode, time range, and actual step.
3. Check whether transformations include **Reduce** and inspect their **order**.
4. Temporarily disable a transformation in the lab environment, observe data before/after to see how it changes the result.
5. Revert or save changes only after the panel's semantics are clearly explained.

### 18.9. Acceptance Table Template

| Panel | Query | Time range | Calculation | Value | Assessment |
|---|---|---|---|---|---|
| A | selected target's `up` | 1h | Last | Record actual | Status at last received point |
| B | Same as A | 1h | Last not null | Record actual | Could be stale sample; check freshness |
| C | Known gauge/latency | 1h | Mean | Record actual | Average of points in frame |
| D | Same as C | 1h | Min | Record actual | Lowest queried value |
| E | Same as C | 1h | Max | Record actual | Highest queried value |
| F | Demo error ratio if available | 1h | Last/Max | Record actual | Current state vs. historical peak |

**Pass criteria:** The learner accurately states the **quantity measured**, **time scope**, **where the calculation runs**, **impact of nulls**, and knows when threshold colors alone are insufficient for incident decisions.

## 19. Analysis Scenario: Checkout Failed Then Recovered

Suppose during the past hour checkout had error ratios at the following valid evaluation points (illustrative numbers only):

| Timestamp | Error ratio | Note |
|---|---:|---|
| 14:10 | 0.2% | Normal |
| 14:20 | 0.5% | After deployment |
| 14:25 | 12% | Error spike |
| 14:30 | 5% | Recovering |
| 14:40 | 0.1% | Near normal |
| 14:45 | 0.1% | Last timestamp |

If these points are passed into the reducer as shown in the table:

- **Last = 0.1%**: level near the end.
- **Last not null = 0.1%**: equals Last because there is no trailing null.
- **Mean ≈ 2.98%**: arithmetic mean of the 6 points (17.9/6).
- **Min = 0.1%**: lowest observed level.
- **Max = 12%**: peak at 14:25.

Note that 3.15% is only an average of **queried error-ratio points**, not necessarily the request error rate over the entire hour. If the service handled thousands of requests during 14:10–14:20 but very few at 14:25, the true error ratio over total requests can differ substantially.

### 19.1. What Decision Does Each Panel Support?

- **Last:** Check whether the error ratio has returned to an acceptable level at the final timestamp.
- **Mean:** Compare the average error level across points with the previous shift, given sufficient data and matching configuration.
- **Max:** Detect that a threshold was exceeded at some point; do not treat it as an ongoing outage.
- **Min:** Rarely useful alone for errors, since having a 0.1% point does not negate a 12% spike.
- **Time series:** Identify start time, peak, recovery trajectory, and correlation with deployment.
- **Loki/Tempo:** Find error logs, slow traces, or dependency issues at 14:25 to investigate cause, if instrumentation and links are ready.

### 19.2. When Thresholds Are Used

A red threshold of error ratio >= 5% can make **Max red** while **Last is green**. Both colors accurately reflect two different questions:

- **"Are errors still occurring at the last point?"** — Last.
- **"Did it cross the threshold during the past hour?"** — Max.

When implementing real alerting, define alert conditions, evaluation windows, and sufficient impact rather than simply copying panel colors.

## 20. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using **Last not null** for "current status" without checking timestamp | Hides stopped telemetry | Display freshness/No data and label as last sample |
| Choosing **Mean** for "largest error peak" | Spikes get smoothed out | Use Max or Time series |
| Choosing **Max** for "is the system healthy now" | Past peak keeps panel red across the range | Use Last/Instant and keep Max as a historical panel |
| Choosing **Min** for error metrics | One good point hides many bad points | Use Max, trends, or proper aggregate ratio |
| Treating 0 as null | Loses valid zero measurements | Separate null/No data from 0 |
| Treating No data as 0% errors | Hides missing telemetry or zero traffic | Check denominator, scrape, time range |
| Taking Mean of regional ratios as overall ratio | Skewed by uneven traffic | Sum numerators/denominators before dividing |
| Taking Mean of p95 as system-wide p95 | Invalid quantile semantics | Use proper histogram/quantile aggregation |
| Unaware panel has multiple series | Shows multiple Stats or aggregates wrongly | Check labels, group/sum, and field count |
| Step too large while using Max | Misses spikes between timestamps | Reduce step with justification or use raw `max_over_time` |
| Wrong percent scale | 0.05 displays as 0.05% instead of 5% | Set proper unit/scale |
| Using Reduce transformation and then panel visualization Reduce | Hard-to-explain results | Inspect transformation order and input fields |
| Omitting time range from title/description | Viewers treat "Yesterday's Max" as current | Explicitly state window and reducer |
| Assuming a red Stat means an alert exists | No real notifications/conditions exist | Configure Grafana Alerting separately |
| Blaming datasource when logs/traces are empty | Could be missing ingestion, sampling, retention | Check exact pipeline and time range |

## 21. Self-Assessment Exercises

### Exercise A — Compute Five Reducers

A latency series across five timestamps is **[120, 150, null, 900, null]** ms.

Fill in Last, Last not null, Mean, Min, Max and explain why Last differs from Last not null.

**Reference answer:** Last = null (assuming the frame ends with a trailing null), Last not null = 900, Mean = 390, Min = 120, Max = 900.

### Exercise B — Zero Is Not Null

The series **[15, null, 8, 0, null]** represents a service's queue depth.

1. What is Last?
2. What is Last not null?
3. How many points is Mean computed over?
4. If the last valid queue depth is 0, should 0 be ignored?
5. If you want to know when backlog last existed, what question and extra data are needed?

**Guided answer:** null, 0, 3 points; 0 is a valid value. To know when backlog last existed, find the timestamp of the last positive event/value or query the corresponding range, rather than treating Last not null as "Last positive".

### Exercise C — Choose the Reducer for the Goal

For each question, pick Last, Last not null, Mean, Min, Max, or keep Time series:

1. CPU usage near the end timestamp with fresh samples.
2. Lowest free disk in 24h.
3. Peak queue depth during the shift.
4. Average queue depth of 1h points.
5. When did errors start rising and how long did they last?
6. Last observed value of a sparse series, with an illustrative timestamp.

**Hint:** 1 Last, 2 Min, 3 Max, 4 Mean, 5 Time series, 6 Last not null with freshness.

### Exercise D — Choose the Right Ratio Calculation

Region A has 1,000 requests and 10 errors; region B has 10 requests and 5 errors.

Compute:

1. Each region's ratio.
2. Mean of the two regional ratios.
3. System-wide ratio from total errors / total requests.
4. Why do the results in questions 2 and 3 differ?
5. Which value should be used when reporting "system-wide checkout error ratio"?

**Answer:** 1%, 50%; Mean = 25.5%; total ratio ≈ 1.49%; use total errors / total requests for a request-based system-wide SLI.

### Exercise E — Red Stat After Service Recovery

A "Checkout error ratio" Stat uses **Range query 1h + Max** and is red due to 12% errors at 14:25; the current Instant query is 0.1%.

Explain:

- Is there a contradiction?
- What should the Max Stat be renamed to?
- Which panel should be added to show the current level?
- Which window should logs/traces be checked in?
- Is there enough data to roll back the deployment immediately?

**Hint:** No contradiction; Max shows historical peak, Instant/Last shows near-current. Add trend, traffic, freshness, and root-cause evidence before acting.

### Exercise F — Where Does the Calculation Happen?

Compare:

~~~promql
max_over_time(node_memory_MemAvailable_bytes[1h])
~~~

with a Range query:

~~~promql
node_memory_MemAvailable_bytes
~~~

followed by **Grafana Reduce → Max**.

Explain why the two results can differ if Range step = 5 minutes while the backend scrapes every 15 seconds. To find minimum free memory in 1h, how should the backend expression be changed?

**Hint:** `max_over_time` inspects raw samples inside the window; panel Max inspects only points returned at the step. To find the lowest level, use **min_over_time(node_memory_MemAvailable_bytes[1h])** matching the source's semantics and labels.

### Exercise G — Freshness Check

A Last not null panel displays 150 ms latency, yet the last sample is from 20 minutes ago.

List at least four checks: scrape target, sample timestamp, time range, query/filter, Grafana panel reduction, backend ingestion. Propose a display approach so viewers do not interpret 150 ms as current latency.

### Exercise H — Multiple Series and Transformations

PromQL returns separate RPS for 5 regions. A learner wants a "Total RPS" Stat and an "RPS by region" Table.

Explain when to use **sum()** in PromQL, when to keep **sum by (region)**, and why picking Mean/Last in Grafana does not turn per-region RPS into total RPS.

## 22. Pre-Publish Dashboard Checklist

- [ ] The panel clearly states **quantity**, **unit**, **service/env**, and **time range**.
- [ ] The right question is chosen: last, last valid, mean, min, or max.
- [ ] Verified whether the query returns one or multiple series/fields.
- [ ] Understands Last takes the final received point and does not guarantee freshness.
- [ ] Last not null does not mask collection outages; freshness/No data is present.
- [ ] Zero values are not confused with null or NaN.
- [ ] Mean of queried points is not mislabeled as a time-weighted average.
- [ ] Mean error ratio does not replace total ratio when group traffic differs.
- [ ] p95/p99 values are not averaged improperly.
- [ ] Min/Max align with the bad/good direction of the metric.
- [ ] Query step and calculation window have sufficient resolution for spikes of interest.
- [ ] Knows whether Reduce runs in the panel, transformation, or PromQL backend.
- [ ] Checked that transformations do not reduce wrongly or reduce twice.
- [ ] Thresholds use the exact unit and percentage scale.
- [ ] Panel color is not treated as a deployed alert rule.
- [ ] Time series, Explore, and log/trace links are available when investigation is needed.
- [ ] Tested with historical time ranges, missing data, and multi-series cases.
- [ ] Tooltips/descriptions help viewers make the right decision.

## 23. Takeaways

**Last** takes the final point of the returned series; **Last (not null)** takes the final non-null point, which may be stale. **Mean** summarizes the average of points, easily hiding spikes and not automatically equaling a request-weighted or time-weighted average. **Min** and **Max** show observed extremes in the input data without telling event duration or guaranteeing all raw samples were seen.

When designing a Grafana panel, start with the **operational question**, then define the **datasource, expression, series, time range, step, transformations, and reducer**. Choose thresholds matching the result's semantics, verify No data/freshness, and preserve the investigation path metrics → logs → traces. A trustworthy dashboard does more than show a clean number: it shows **where that number came from and what decision it supports**.
