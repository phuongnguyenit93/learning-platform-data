# Reducing Series to Values According to Panel Purpose in Grafana

## 1. Objective: One Time Series, Many Different Answers

A time series shows how a metric **fluctuates over time**. However, a dashboard often needs a concise single number to answer different operational questions:

- **“How long is the queue right now?”** → latest valid value, accompanied by a freshness check.
- **“How full did the queue get over 30 minutes?”** → maximum value within the range.
- **“What is the average observed load?”** → average under a known sampling rule.
- **“How many failed requests occurred in 20 minutes?”** → errors counted in that exact window, **not** summing points of a cumulative counter.
- **“What is the error ratio over the entire interval?”** → total errors divided by total requests, **not** by default the average of per-timestamp ratios.

In Grafana, collapsing **multiple samples/values of a series into one or more representative values** is commonly called **reduction**. This step can happen in the **query/backend**, in the **Reduce transformation**, or via **Value options/Calculation** in a visualization such as Stat or Gauge.

This lesson belongs to the **Data Joining and Calculations** chapter in the `OBSERVABILITY_VISUALIZATION_GRAFANA` module: designing dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners combine Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

### Learning Outcomes

After this lesson, learners will be able to:

1. Select **Last, Last not null, First, Min, Max, Mean, Sum, Count** based on the operational question rather than UI labels alone.
2. Distinguish **reduction along the time axis**, **aggregation across series/labels**, and **summarizing metrics over a window**.
3. Identify whether reduction occurs in **PromQL/LogQL/SQL**, **Grafana Reduce transformation**, or **Stat/Gauge calculation**.
4. Avoid invalid sums on **counters**, error ratios, percentiles, histograms, irregularly sampled data, and differently scaled units.
5. Preserve **labels, service, time range, units, freshness, and No data** when routing results to Table, Stat, Gauge, Bar gauge, or joining with other sources.
6. Use Explore, Query inspector, Inspect data, and edge cases to verify the number shown to viewers.

> **Rule of thumb:** Reduction is not a neutral “collapsing of many points.” **The selected calculation defines the final number**. Given the exact same time series, Last and Max can drive two completely different operational decisions.

## 2. What Is Reduction and How Does It Differ from Similar Operations?

Consider a service's series with points `(t₁, v₁), (t₂, v₂), …, (tₙ, vₙ)`. A reduction takes the values in the considered set and returns a **representative value**, for example:

\[
\operatorname{Last}(v_1,\ldots,v_n)=v_n,\qquad
\operatorname{Max}(v_1,\ldots,v_n)=\max_i(v_i)
\]

\[
\operatorname{Mean}(v_1,\ldots,v_n)=\frac{\sum_i v_i}{n}
\]

These formulas represent **mathematical meaning when data is finite, complete, and properly ordered in time**. When nulls, NaNs, uneven intervals, late samples, or multiple frames exist, exact behavior must be verified in Grafana against the specific data source.

### 2.1. Three “Collapsing” Operations Not to Equate

| Operation Type | Input | Typical Output | Question |
|---|---|---|---|
| **Reduction over time** | Multiple points of **one series** | One Last/Max/Mean for the series | “Checkout's peak queue over 20 minutes?” |
| **Aggregation by label** | Multiple `pod` series of the same `service` | Total CPU cores for the service at each timestamp | “How many cores are all checkout pods using?” |
| **Event summarization over a window** | Counter/log events over an interval | Number of request/log events in 20 minutes | “How many total errors occurred?” |

For example, `sum by (service)(rate(counter[5m]))` in PromQL **combines series by service at each timestamp**, yielding a new time series. It does not turn an entire 1-hour curve into **one number**. Conversely, Reduce Last on that series picks one representative point over time, yet cannot sum pods if the query failed to group properly.

### 2.2. Reduction Differs from Field Formatting

Given a raw ratio of `0.025`:

- Setting Unit **Percent (0.0–1.0)** to show **2.5%** is **formatting**; the raw value does not change.
- Using **Reduce Max** instead of Last, changing the output from `0.025` to a different peak, is a **calculation/value selection**.
- Using **Calculate × 100** to produce a new raw value `2.5` is a **calculation**, requiring Unit Percent (0–100).
- Coloring red with **Thresholds** only changes threshold display; it does not send Grafana Alerting notifications.

## 3. Diagram: Reduction Can Occur at Multiple Layers

```mermaid
flowchart LR
    A[Source telemetry<br/>counter / gauge / log / trace]
    B[Backend query<br/>rate, increase,<br/>aggregate by label]
    C[Data frame<br/>Time, labels, values]
    D{Need one value<br/>per series?}
    E[Reduce transformation<br/>Series to rows / Reduce fields]
    F[Panel Value options<br/>Last, Max, Mean...]
    G[Field config<br/>unit / decimals / color]
    H[Stat / Gauge / Table]
    I[Time series<br/>preserve historical curve]
    A --> B --> C --> D
    D -->|Yes: need reduced frame| E --> G --> H
    D -->|Yes: panel picks calculation| F --> G
    D -->|No| I
```

A single panel can apply **multiple chained reductions**: the query aggregates, a transformation Reduces, and the visualization selects another Calculation. Never apply reductions across three layers unconsciously. Every layer must have a justification and be verified on real data.

**Version note:** Option names and modes in Reduce transformation / Value options can differ by Grafana version and visualization type. The enduring rule is to **identify input, reduction function, output, and execution layer**, then inspect actual frames rather than guessing from UI labels.

## 4. Decision Table: Which Calculation for Which Question?

| Responder Question | Suggested Function | Why | What to Check |
|---|---|---|---|
| What is the queue right now? | **Last**, or Last not null with freshness check | Need latest meaningful sample | Is last sample fresh? Were trailing nulls skipped? |
| What was a pod's peak CPU cores? | **Max** on cores series with proper window | Need observed peak | Rate window, granularity, and scrape gaps |
| What is average observed utilization? | **Mean** when sampling is uniform | Summarizes samples | Spacing between samples and time weighting |
| What is minimum remaining capacity? | **Min** | Lowest value may signal danger | No nonsensical negatives or missing points |
| How many points exceeded threshold? | Conditional **Count** in proper query/transform | Counts matching samples | **Point count** is not independent incident count |
| How many HTTP requests in 20 minutes? | **increase(counter[20m])** or controlled event count | Counters are cumulative | Resets, scrape gaps, scope |
| How many timeout log lines in 20 minutes? | **count_over_time(log stream[20m])** then sum valid labels | Counts log lines | Log line ≠ HTTP request; sampling/drops |
| 5xx ratio across entire 20 minutes? | **Total 5xx / total requests** | Uses true denominator | Do not unconditionally Mean per-bucket ratios |
| Service-wide p95 latency? | Appropriate histogram/quantile query | Needs distribution, not an average | Buckets, sampling, population |
| How many targets are down? | **Count by predicate** at a snapshot | Need target count, not arbitrary 0/1 sum | Missing target differs from `up=0` |

When the question is **“when did the spike appear?”**, reduction destroys the time axis. Keep a **Time series** alongside Stat/Gauge or provide a data link to Explore. A single number cannot replace historical curves during root-cause investigation.

## 5. Running Example: Four 5-Minute Buckets for Checkout

Suppose a system has **four disjoint buckets**, each 5 minutes long, totaling 20 minutes. Every request is counted **exactly once at the same measurement point**, all under `service=checkout, environment=prod`.

| Bucket Start | HTTP 5xx | All HTTP Requests | Bucket 5xx Ratio |
|---|---:|---:|---:|
| 10:00 | 1 | 100 | 1% |
| 10:05 | 7 | 100 | 7% |
| 10:10 | 2 | 200 | 1% |
| 10:15 | 0 | 100 | 0% |

This is **hypothetical data for learning**, not production telemetry. “Bucket 10:00” represents `[10:00,10:05)`; buckets are **non-overlapping**. If live queries return `rate[5m]` at closely spaced timestamps, windows overlap; you cannot arbitrarily sum them like this illustrative table.

### 5.1. Last: State in the Most Recent Bucket

Last of the bucket-ratio series = **0%** at 10:15. Valid interpretation: **“The final 5-minute bucket in the selected dataset had 0 errors out of 100 requests.”**

Never conclude: **“Checkout had zero errors over 20 minutes.”** Earlier buckets saw 10 total errors, including a 7% spike at 10:05. Nor should you call this **current** if the 10:15 sample is stale compared to when the viewer opened the dashboard.

### 5.2. Max: Spotting Peaks in the Range

Max of the bucket-ratio series = **7%**. Valid interpretation: **“Across the four 5-minute buckets, the highest observed error ratio was 7%.”**

Title the panel **“Peak 5xx ratio (5m buckets, last 20m)”**, not “Current 5xx ratio,” lest responders assume the incident is still ongoing.

### 5.3. Mean: Average of the **Four Bucket Values**

\[
\operatorname{Mean}(1\%,7\%,1\%,0\%)=\frac{1+7+1+0}{4}\%=2.25\%
\]

Mean returns **2.25%**, because every bucket receives **equal weight** in a simple average. Even though the buckets share a 5-minute duration, they **do not share the same request count**. Mean of bucket ratios **does not** represent the error ratio over all requests when traffic varies across buckets.

### 5.4. Error Ratio Over the **Entire 20 Minutes**

\[
\text{HTTP 5xx ratio}_{20m}
=\frac{\sum \text{5xx}}{\sum \text{requests}}
=\frac{1+7+2+0}{100+100+200+100}
=\frac{10}{500}
=2\%
\]

The result is **2%**, not **Mean 2.25%**. This is a **request-weighted ratio**.

### 5.5. Summing Bucket Ratios Usually Lacks Meaning

`1% + 7% + 1% + 0% = 9%` adds independent ratios; **9% is not the 20-minute error ratio**. Sum makes sense only for quantities **additive under their measurement method**. For instance, total 5xx of **10 requests** and total requests of **500 requests** are valid because buckets are disjoint.

### 5.6. Summary Table to Remember

| Reduction/Aggregation Method | Result | Correct Interpretation |
|---|---:|---|
| Last(5xx ratio) | **0%** | Ratio in the final bucket |
| Max(5xx ratio) | **7%** | Peak ratio of a single bucket |
| Mean(5xx ratio) | **2.25%** | Arithmetic mean of four ratios |
| Sum(5xx ratio) | **9%** | A sum usually **meaningless as an SLI** |
| Sum(5xx count) | **10** | Total failed requests across 4 disjoint buckets |
| Sum(request count) | **500** | Total requests across 4 disjoint buckets |
| Sum(5xx count)/Sum(request count) | **2%** | Error ratio over the entire 20 minutes |

**Key takeaway:** Sometimes **you should not Reduce an already-divided series directly**. Keep numerator and denominator, sum across the right window, then divide—instead of picking a Reduce function over pre-computed step ratios.

## 6. Second Example: Queue Depth and “Current” vs. “Peak”

Suppose queue depth (unit: **items**) at four timestamps is:

| Time | Queue depth |
|---|---:|
| 10:00 | 12 |
| 10:05 | 8 |
| 10:10 | 31 |
| 10:15 | 4 |

Then:

- **Last = 4 items:** queue at the final observation is 4.
- **Max = 31 items:** peak observed backlog is 31.
- **Min = 4 items:** smallest of the four samples is 4.
- **Mean = (12+8+31+4)/4 = 13.75 items:** arithmetic mean of the four samples.
- **Sum = 55 items:** **usually not total processed work**; it merely sums **snapshots of the same queue across timestamps**.

For a “Queue now” Gauge, `Last` makes more sense than `Max` **when samples are fresh**. For a “Queue peak – last 20m” Stat, `Max` fits. Never switch Max to Last just to turn a post-incident panel green; the two calculations answer two different questions.

### 6.1. Last Value Does Not Mean “Fresh”

Suppose the collector stopped at 10:15, yet the dashboard is viewed at 11:00:

- `Last not null` can still return **4 items** if the time range is wide enough.
- Text reading “Current queue = 4” is misleading.
- Include sample age checks (`observed_at`, ingestion/collection health) or separate **stale/No data** states.

**Missing data is not 0.** Losing the 10:15 point does not mean the queue drained; gaps must be surfaced and investigated.

## 7. Where Does the Reduce Transformation Operate in Grafana?

Grafana receives query results as **data frames**, typically containing a **Time field**, numeric fields, and metadata/labels. In the Panel editor, learners can add a **Reduce transformation** to collapse values.

### 7.1. Input/Output Model

Example Query A returns two series:

```text
Series: queue_depth{service="checkout"}
Time       Value
10:00      12
10:05       8
10:10      31
10:15       4

Series: queue_depth{service="catalog"}
Time       Value
10:00       2
10:05       7
10:10       3
10:15       1
```

With Reduce **Max**, we want one representative value per service:

| service | Max(queue_depth) |
|---|---:|
| checkout | **31** |
| catalog | **7** |

Always observe the **actual output frame shape**: Reduce modes can produce **one row per series/field**, or retain field structures according to their rules. When data has multiple frames and labels, pick a mode that preserves `service`.

### 7.2. Series to Rows and Reduce Fields

In many Grafana versions, the **Reduce transformation** provides modes such as:

- **Series to rows:** represents each reduced series/field as a row, convenient for building comparison tables across series by calculation.
- **Reduce fields:** reduces values of numeric fields with a different frame shape; useful when keeping representative fields in the output structure.

Option names, label retention rules, and available calculations can vary by version or frame type. **Do not assume every query auto-creates a `service` column**; sometimes `service` lives in **series label metadata**. When needing a Table/Join by service, inspect the output and apply compatible labels-to-fields/organize/prepare transformations if needed.

### 7.3. Workflow in the Panel Editor

1. **Run the raw query** and view it as a Time series or Table before applying Reduce.
2. Go to **Transformations** and add **Reduce**.
3. Pick the **mode** matching your goal: one row/series for service comparison or field summary for a panel.
4. Pick a meaningful calculation such as **Last**, **Max**, or **Mean**.
5. Use **Table/Inspect data** to verify values, labels, field types, and row counts after Reduce.
6. If joining with another table, confirm the `service` or `pod` key **actually exists** after this step.
7. Pick an appropriate visualization; set Unit/Decimals only after verifying raw numbers.
8. Switch time ranges and variables to verify whether “last”/“maximum” semantics still hold.

### 7.4. What Is Lost When Reducing

Reducing multiple timestamps to one value inherently **drops detailed timing information**. Viewers cannot tell automatically:

- When the peak occurred;
- How long the spike lasted;
- Whether samples were missing in between;
- Which timestamp or bucket the result represents.

For incident workflows, **keep related Time series on the same dashboard** or add a data link to Explore carrying the exact service and time range. **Never treat Max = 31 as proof the queue still holds 31 items.**

## 8. Visualization Reduce Differs from Reduce Transformation

A **Stat**, **Gauge**, or **Bar gauge** typically has a **Value options/Calculation** setting (name and placement vary by version) to pick a single representative value from a series, such as Last or Max.

| Mechanism | Where It Runs | Main Effect | When Appropriate? |
|---|---|---|---|
| **Reduce transformation** | Inside the **panel's data frame transformation pipeline** | Frame changes after transformation; downstream steps consume it | Need a Table post-Reduce, Join, Sort, or derived fields |
| **Stat/Gauge Calculation** | When the visualization picks a **value to render** | A series renders as a representative number; does not alter frame at pipeline stage | Panel needs to show one number with no downstream transforms |
| **Backend query aggregate** | Prometheus, Loki, SQL, or compatible engine | Query result is computed before Grafana receives it | Need exact backend/window semantics, query optimization, or reuse |

For example, a `queue_depth` Stat can select **Max** in Value options without adding a separate Reduce transformation. If someone later inserts Reduce **Last** before visualization while Stat keeps Max, Stat computes Max over a **frame containing only Last**, no longer the peak of the original curve.

**Consequence:** Two panels both titled “Peak queue”—one taking Max from raw series and the other having Reduce Last upstream—can show different numbers. Read the entire **query → transformations → visualization calculation** chain before comparing.

## 9. Last, Last Not Null, and Discontinuous Data

### 9.1. Trailing Nulls in a Series

Suppose:

| Time | queue_depth |
|---|---:|
| 10:00 | 12 |
| 10:05 | 8 |
| 10:10 | 31 |
| 10:15 | null |

Two distinct intents:

- **Last (retains null if final sample is null):** responders see the latest timestamp **lacks a valid value**.
- **Last not null:** picks **31** from 10:10, which is the **last known value**, not proof queue_depth at 10:15 remained 31.

Exact names and null-handling behavior of calculations in Grafana depend on version and data frames; check available `Last`, `Last not null`/`Last*` options and test with sample data containing nulls. Never infer engine null handling from a UI label alone.

### 9.2. Gaps from Collection Failures

Prometheus can suffer **scrape gaps**, Loki can face ingest delay, and Tempo can use sampling. A Reduce Mean over remaining points **skips periods lacking data** or follows its own null policy, shifting the representative figure without any real system change.

To make a “current” dashboard trustworthy:

1. Verify query time range and age of the latest sample.
2. Keep **No data** and **stale** states distinct from `0`.
3. Monitor scrape/ingest health for the underlying source.
4. Never use `Last not null` to paint a telemetry outage green.

### 9.3. Null, NaN, Inf, Zero, and Empty

| State | How to Interpret | What to Do |
|---|---|---|
| **True 0** | Query measured zero within a valid set | Display 0 with proper unit |
| **null** | A row/point lacks a valid value | Investigate cause; never auto-fill 0 |
| **No data** | No matching series/rows | Check selector, time range, source, permissions |
| **NaN/Inf** | Undefined operation, e.g., division by 0 | Guard formula and surface undefined state |
| **Stale** | Old value exists but no longer represents current state | Show freshness or exclude by sample age |
| **Small number rounded to 0** | Formatter lacks decimals | Check raw value and precision |

Reduce does not fix these issues. In particular, Sum of a field containing nulls **does not imply** null equals zero in business logic.

## 10. Is Mean of Samples Actually a Time-Weighted Average?

Suppose a CPU cores gauge has three samples:

| Time | cpu_cores |
|---|---:|
| 10:00 | 1.0 |
| 10:01 | 2.0 |
| 10:10 | 3.0 |

Mean of the **three samples**:

\[
\frac{1+2+3}{3}=2.0\ \text{cores}
\]

However, 10:01 to 10:10 spans **9 minutes**, unlike 10:00 to 10:01. If an application needs an average **over actual elapsed time**, you must define how values behave between samples—step-hold previous value, linear interpolation, or otherwise—and whether gaps count as unmeasured.

**Do not assume Mean(samples) equals a time-weighted mean.** With uniform timestamps and no dropped samples, arithmetic mean can be an adequate representation. With large scrape gaps, it can misrepresent average usage over the range.

In Prometheus, `avg_over_time(gauge[20m])` typically takes the **unweighted mean of samples present in the range**, without weighting by inter-sample spacing. When an integral or time-weighted metric is required, define the right formula at the source/pipeline matching sampling behavior rather than just tweaking Unit or Mean in Grafana.

### 10.1. “Occurrence Count” vs. “Duration”

If 3 out of 10 samples show CPU above a threshold, you can state **3/10 samples exceeded threshold**. You cannot directly claim **30% of the time exceeded threshold** if samples are irregular or telemetry dropped out. Similarly, **Count** of data points counts **samples**, not independent incidents.

## 11. Counters: Never Reduce Sum Raw Counter Values Directly

A Prometheus counter like `http_requests_total` holds a **cumulative total since process start/reset**, not requests inside discrete buckets.

Suppose raw counter values at three timestamps are:

| Time | counter |
|---|---:|
| 10:00 | 1,000 |
| 10:05 | 1,050 |
| 10:10 | 1,120 |

`Sum(1000,1050,1120)=3170` **is not 3,170 requests in 10 minutes**. Each sample already includes all earlier requests. With counters that can reset, raw difference `1120-1000` also has pitfalls.

To compute rates or total increases over a window, Prometheus provides `rate()` and `increase()`, which handle counter semantics including resets and engine-defined extrapolation. Choose appropriately:

- **requests/s:** `rate(http_requests_total[5m])`.
- **Estimated request increase over 20 minutes:** `increase(http_requests_total[20m])`.
- **Total across all pods:** typically sum per-series **increase/rate values first**, then aggregate by service with matching labels.

Applying Unit “requests/s” to a raw counter **does not** compute a rate. Reduce Sum on raw counter samples does not turn them into total requests either.

## 12. Prometheus: Compute at the Backend When Windows and Reset Handling Matter

### 12.1. Latest State of a Gauge

Suppose `queue_depth` is a gauge with labels `service` and `environment`:

```promql
queue_depth{service="checkout", environment="prod"}
```

This is an **instant vector query** when evaluated at a timestamp; Prometheus selects values per its lookback/staleness rules. It is not guaranteed to be a sample measured at that exact second. To fetch the latest sample within an explicit window:

```promql
last_over_time(
  queue_depth{service="checkout", environment="prod"}[10m]
)
```

`last_over_time` returns the **last sample inside the query window** when one exists; it can return a value nearly 10 minutes old even if the source just stopped reporting. Check sample age separately before labeling anything “current.”

### 12.2. Observed Peak and Average Over a Window

```promql
max_over_time(
  queue_depth{service="checkout", environment="prod"}[20m]
)
```

```promql
avg_over_time(
  queue_depth{service="checkout", environment="prod"}[20m]
)
```

- `max_over_time`: maximum value of **gauge samples** within the window.
- `avg_over_time`: average of **present samples** in the window, not automatically time-weighted.
- Both can run in an **Instant query** to produce a 20-minute summary snapshot.

Do not replace `max_over_time(queue_depth[20m])` with `max(queue_depth)` and call it “20-minute peak”: `max()` without a range vector aggregates across series at one evaluation timestamp only.

### 12.3. Total 5xx Count in a Range

Suppose `http_requests_total` is a counter with labels `service`, `status`, and `environment` (verify real names in Explore).

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[20m]
  )
)
```

The output is the **estimated 20-minute error request increase** by service. Prometheus may return fractional numbers due to interpolation/extrapolation; that does not mean events counted “fractional requests.” **Never Reduce Sum raw counter values** as a substitute for `increase`.

### 12.4. Error Ratio Over the **Entire Window**

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[20m]
  )
)
/
sum by (service) (
  increase(
    http_requests_total{
      environment="prod"
    }[20m]
  )
)
```

The result is a **0–1 ratio** when numerator and denominator share the same population, and the denominator exists and is non-zero. Select Unit **Percent (0.0–1.0)** in Grafana. On Section 5's hypothetical buckets, overall ratio is 2%. **Do not substitute `avg_over_time` of four ratios** when wanting the ratio of all requests.

If the backend metric uses `code` or `status_class` instead of `status`, adjust the selector. Verify cardinality, duplicate instrumentation, scrape gaps, and zero-denominator behavior.

### 12.5. p95 Is Not the Mean of p95s

With a suitable **classic histogram**:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod"
      }[5m]
    )
  )
)
```

The calculation operates on **latency distribution buckets**; output is typically in **seconds**. A service-level p95 panel should never take the **Mean of per-pod p95s** or the **Max of a few sampled traces** and call it p95 across all requests.

If you want p95 over the **full 20 minutes** rather than p95 at a timestamp computed from a 5-minute rate window, design the query/distribution using the matching window and histogram type. Switching a Stat's Calculation from Last to Max on a 5-minute p95 series only yields the **peak of 5-minute p95s**, not the true 20-minute p95.

## 13. Labels, Multiple Series, and Pre-/Post-Reduce Aggregation

### 13.1. Three Pods and One Service Example

Suppose queue depth at the final point is:

| pod | service | Last queue_depth |
|---|---|---:|
| checkout-a | checkout | 4 |
| checkout-b | checkout | 7 |
| checkout-c | checkout | 2 |

**Sum at a single timestamp** yields total queue 13 if the **three queues are independent without duplicate work**. However, if all three pods **report the same shared queue**, Sum=13 is wrong; verify the metric definition and instrumentation point.

**Reduce Last per pod then Sum** is valid for a snapshot **only when final samples are fresh and share the same time context**. If pod-a's sample is from 10:15, pod-b's from 09:30, and pod-c's from 10:14, summing three Last not null values fabricates a “combined state” that never existed simultaneously.

When needing a system snapshot, prefer backend series aggregation with **clear evaluation time and staleness semantics**. When needing total/max over the **entire window**, clarify order: aggregate pods first then Reduce time, or Reduce each pod first then aggregate. The two can differ.

### 13.2. Swapping `sum` and `max` Order Changes Meaning

Example of two pods across two timestamps:

| Time | Pod A | Pod B | Total at Timestamp |
|---|---:|---:|---:|
| 10:00 | 10 | 1 | **11** |
| 10:05 | 1 | 10 | **11** |

- **Time Max of pod sum** = `max(11,11) = 11`.
- **Sum of per-pod time Maxes** = `max(10,1) + max(1,10) = 20`.

`20` **is not a combined usage peak that ever occurred simultaneously**; the two pods peaked at different times. Thus, to get **peak total CPU cores for a service**, sum pods **at each timestamp** first and then take Max over time, assuming aligned timestamps and valid data.

```mermaid
flowchart TD
    A[Time series by pod]
    B{Question?}
    C[Peak of service total]
    D[Sum of individual pod peaks]
    E[Aggregate pods per timestamp<br/>SUM by service]
    F[Reduce time<br/>MAX of total]
    G[Reduce each pod<br/>separate MAX]
    H[SUM of pod Maxes]
    A --> B
    B -->|True combined peak| C --> E --> F
    B -->|Sum of separate peaks| D --> G --> H
```

The two branches represent **two different quantities**. Never pick a branch based on which dashboard transformation is easier to drag and drop; choose based on the responder's question.

## 14. Loki: From Log Events to Representative Values

Loki stores **log streams**, typically read line by line in Logs visualizations or Explore. To put a **count** or **log rate** in a Stat, use an appropriate metric query rather than applying Mean/Last to text.

### 14.1. Total Timeout Log Lines in 20 Minutes

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [20m]
  )
)
```

This is the **number of log lines containing “timeout”** stored in the 20-minute window matching the selector. If evaluated as an Instant query returning a single number, Stat displays the value without needing another Reduce over a Range curve.

### 14.2. Log Lines/s Rate

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The value is **log lines/second**. Run as a Range query, it yields a rate series over timestamps; choose **Last** for the latest rate and **Max** for the peak observed rate. However, **Sum of rate samples** is not total log events over the range.

**Semantic limit:** a single HTTP request can emit multiple log lines, zero lines, or be sampled/dropped. Therefore, timeout line count from Loki **does not automatically** equal HTTP 5xx request count from Prometheus. When placing both on a dashboard, keep titles and units clearly distinct.

### 14.3. Logs Queries Do Not Automatically Have Numeric Fields

A Logs query:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

returns events over time. To count or aggregate, use a **LogQL metric query** or well-defined pipeline; Reducing a string message column in Grafana does not turn it into a request ratio. Log-level filtering or line counting must explicitly state data sampling and retention.

## 15. Tempo and Traces: Data Reduction Can Create Statistical Misconceptions

Tempo stores traces/spans; an example TraceQL query:

```traceql
{ resource.service.name = "checkout" }
```

Traces are typically used to **investigate the path and latency of a single request**. An 800 ms span duration is not service p95. Taking a trace results table and running Reduce/Max on a few durations:

- Reflects only the **traces/spans actually returned**.
- Search limits, sampling, ingestion delays, and retention can make the sample unrepresentative.
- Many spans belong to the same trace, so Summing durations does not automatically equal request latency.
- The peak of a few spans is not the p95 of the entire request population.

When needing durable service metrics like request rate, error ratio, or p95 latency, use instrumented metrics (Prometheus histograms or a span-metrics generator matching deployment capabilities/configuration), then reduce over defined windows and populations.

**Proper drilldown:** from Stat “Peak p95 5m = 820 ms” → open the Time series around the peak timestamp → search matching Loki logs by service/time → open a trace ID in Tempo if available. **Never** treat a Stat as having proved root cause from an isolated trace.

## 16. SQL: Compute Summaries at the Source When Row Counts Are High

For tabular sources, calculating representative numbers directly in SQL reduces data transfer to Grafana and clarifies the formula.

### 16.1. Error Count and Error Ratio Across the Full Range

Suppose PostgreSQL has a **hypothetical** table `http_request_events`, with each row representing **one non-duplicated request**, containing `created_at`, `service`, `environment`, and `status_code`:

```sql
SELECT
  service,
  COUNT(*) AS request_count,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  )::numeric / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_request_events
WHERE $__timeFilter(created_at)
  AND environment = 'prod'
GROUP BY service
ORDER BY service;
```

The query outputs **one row/service** for the dashboard time range:

- `request_count`: total requests.
- `errors_5xx`: total HTTP 5xx requests.
- `error_ratio`: **0–1** ratio over the entire window.

Set Unit Percent (0.0–1.0) on `error_ratio`. No need to Mean across buckets; the query computes the right denominator over the scoped event set. The `$__timeFilter` macro belongs to compatible Grafana SQL plugins and cannot be used directly in PromQL/LogQL.

### 16.2. “Latest Value” per Service from Snapshot Time Series

Suppose PostgreSQL has `queue_samples(service, observed_at, depth)`. A Postgres query fetching the **latest record in the time range** per service:

```sql
SELECT DISTINCT ON (service)
  service,
  observed_at,
  depth
FROM queue_samples
WHERE $__timeFilter(observed_at)
ORDER BY service, observed_at DESC;
```

In PostgreSQL, `DISTINCT ON (service)` with `ORDER BY service, observed_at DESC` picks the newest row per service **within the filtered set**. Check for **multiple rows sharing the exact same timestamp**; if possible, add a deterministic tie-breaker key matching the actual schema.

This still gives **Last within range**, not a guarantee the value is fresh when the dashboard is opened. For “Current queue” to be meaningful, verify real-time freshness and specify acceptable sample age.

### 16.3. Why `MAX(depth)` Differs from “Row with Latest Timestamp”

- `MAX(depth)`: **highest** queue value in the range.
- `MAX(observed_at)`: **newest timestamp** in the range.
- `depth` on the **newest row**: queue value corresponding to the largest timestamp.

Never write `SELECT service, MAX(observed_at), MAX(depth)` and label the second column “queue at latest timestamp.” The two Max values can come from **two completely different rows**. When Last is needed, query the exact latest row as shown above or use a suitable window/ranking expression.

## 17. Joining Multiple Metrics After Reduce: Preserve Keys and Context

### 17.1. Service Table Dashboard Example

Suppose:

- Query A from Prometheus returns **requests/s** by `service`.
- Query B from Prometheus returns **5xx ratio** by `service`.
- Query C from an inventory source returns **service owner**.

Desired Table:

| service | Requests/s (Last) | 5xx ratio (Last) | Owner |
|---|---:|---:|---|
| checkout | 120 | 0.025 | commerce |
| catalog | 85 | 0.004 | platform |

Ensure:

1. Each metric is defined over the **same environment, tenant, and evaluation time or compatible window**.
2. After Reduce, `service` remains a **joinable key** (as a field or properly promoted label).
3. The inventory query has **one owner row/service**, or 1–n cardinality is resolved before Joining.
4. Table units are configured per field: requests/s differs from Percent (0–1).
5. Queries A/B do not miss services due to selectors/permissions; Join mode matches intent.

**Never Join solely on Time** if data has offset timestamps from scrape intervals or query steps. For a per-service snapshot Table, the `service` key makes sense; for Time series, define how **timestamps align** before computing fields across two sources.

### 17.2. Common Transformation Sequence

```mermaid
flowchart LR
    A[Query A: throughput by service]
    B[Query B: error ratio by service]
    C[Query C: owner by service]
    D[Reduce each numeric series<br/>Last / selected function]
    E[Normalize labels<br/>into service field]
    F[Join by service<br/>unique key]
    G[Organize / Overrides<br/>unit, title, color]
    H[Table for drilldown]
    A --> D
    B --> D
    D --> E
    C --> F
    E --> F --> G --> H
```

This diagram is **conceptual**: Grafana transformations run sequentially on **all frames received by the panel**; a single Reduce applied across all numeric fields from different queries may not automatically know your intent. Inspect each step and check how `service` is retained rather than assuming the GUI pipeline always executes as three independent branches.

### 17.3. Joining After Reduce Can Still Multiply Rows

If the owner table has **two rows** for checkout or Query A retains multiple timestamps/service, Joining can duplicate rows or vary by mode. Verify row counts **before and after Join**, key uniqueness, and services appearing in only one source. An Inner Join can drop services missing metrics; a join keeping unmatched rows must display null and explain which source is absent.

**Panel Filtering/Joining does not replace RBAC:** if a query returns sensitive emails/tenants, hiding a field post-Join does not stop users from reading it in responses or exports; enforce data controls at the source and backend permissions.

## 18. Time Range, Step, and Windows Alter Reduction Results

### 18.1. Last of a Range Query Does Not Always Equal an Instant Query

A Range query returns samples across **multiple evaluation timestamps** spaced by `step`; an Instant query evaluates at a **single timestamp**. Last of a Range curve is the **final point Grafana actually received**, which can differ from Instant if:

- The Range endpoint does not coincide with the Instant evaluation timestamp;
- Step and `$__rate_interval` lead to a different rate window;
- Scrape/ingest delays or timeouts occur;
- The panel has a time shift or relative time override;
- The source returns uneven data or misses the final sample.

Two panels with identical Units and titles may still be incomparable if query scopes, windows, or steps differ. When comparing against a “current” Stat, inspect the **interpolated query** and the latest sample's timestamp.

### 18.2. Max from a Low-Resolution Series Can Miss Spikes

If the live source experienced a brief 15-second spike while the dashboard queries one point every 5 minutes or takes a **per-bucket mean**, the Max of downsampled values can be **lower than the true peak**. Never treat Max over a downsampled series as the **absolute maximum of all original events**.

For spike analysis, choose an appropriate step/resolution, valid histogram/sampling source, and `max_over_time` over raw gauges where scrape frequency suffices. Never claim “exact peak” if the system lacks sufficient samples to prove it.

### 18.3. Relative vs. Absolute Time

On a “Last 1h” dashboard, every refresh shifts the range and can alter Max/Mean even if the system emitted no notable new values: old points **drop out of the window**. When writing incident reports, switch to an **absolute time range** so the reduction can be reproduced.

### 18.4. Preserve Units and Populations

Never Reduce Mean across:

- bytes mixed with CPU cores;
- unnormalized latency seconds and milliseconds;
- 5xx ratios of multiple services having different denominators;
- HTTP requests/s and Loki log lines/s;
- per-pod p95 latencies claiming to be overall p95.

Numeric fields can be aggregated **only when the operation makes sense for the quantity's definition**. “Both are numbers” is not enough to sum or average.

## 19. Guidelines by Panel Type

### 19.1. Stat: One SLI or Summary Number

**Question: “Current 5xx ratio?”**

1. Use a query computing **5xx rate / all request rate** over the same population and rate window.
2. Select Instant or Value option **Last** with a clear timestamp definition.
3. Unit Percent (0–1), appropriate decimals, thresholds aligned with SLOs.
4. Show `No data` when samples are insufficient; never default to green.
5. Link to a 5xx ratio Time series to view trends.

**Question: “Error count in 20 minutes?”**: query counter `increase` over 20 minutes (or exact event counts in SQL), then have Stat show the total. Never Sum raw counter samples or Sum 5xx ratios.

### 19.2. Gauge/Bar Gauge: Representative Value and Scale

For a queue utilization gauge `used/capacity`:

- If asking **current fullness**, pick Last of a valid ratio, Min=0 Max=1, Unit Percent (0–1).
- If asking **highest fullness in 20 minutes**, pick Max and label explicitly “Peak.”
- The same value `0.8` fills different bar proportions if the designer changes Min/Max; **display scales do not change raw values**.
- Never use Last not null to mask a queue that stopped reporting telemetry.

Bar gauges can compare **Last/Max per service** once Reduce retains labels. When a service lacks results, display or cross-check against the source list so it is not read as 0.

### 19.3. Table: Multiple Services, Multiple Reductions

Tables fit well when responders need to compare:

| Service | Current 5xx ratio | Peak 5xx ratio (20m) | Requests (20m) |
|---|---:|---:|---:|
| checkout | 0.0% | 7.0% | 500 |
| catalog | 0.4% | 2.0% | 900 |

Catalog figures are **illustrative**. Set Units per field; column titles/descriptions must state **the reduction and window**. Never name every column “Error ratio” if one uses Last and another uses Max.

### 19.4. Time Series: Keep for Investigation

Do not Reduce away all history and expect a Time series to answer **“when did the incident start?”**. Instead:

- Keep Time series for trends, adding deployment annotations if supported.
- Place Stat/Gauge alongside to summarize Last/Max.
- Link from summary numbers to Explore with matching service and time range.
- For error ratios or p95, show denominator/traffic alongside to judge statistical confidence.

## 20. Common Mistakes and How to Check Them

| Symptom | Common Cause | How to Verify/Fix |
|---|---|---|
| “Current queue = 31” while Time series ends at 4 | Stat uses **Max** instead of Last | Inspect Calculation and title |
| Stat stays green when target loses scrapes | Last not null holds stale sample or null mapped to OK | Check freshness / No data |
| Whole-interval error ratio = 2.25% instead of 2% | Mean of bucket ratios, unweighted by requests | Sum numerators/denominators across disjoint buckets then divide |
| “Total 5xx = 9%” | Sum of bucket ratios | Never Sum ratios; use total errors / total count |
| Request totals grow absurdly | Summing raw counter samples | Use `increase`/`rate` per counter semantics |
| Inflated peak total pod CPU | Sum of per-pod Maxes from different timestamps | Sum at each timestamp, then Max over time |
| Service p95 is mean of pod p95s | Missing aggregated distribution/histogram | Compute histogram quantile over the proper population |
| Stat Last differs from Time series endpoint | Differing step/Instant/Range/time shift | Compare timestamps and interpolated queries |
| Table collapses to one row despite many services | Reduce mode stripped labels/frame shape | Inspect and promote labels to fields for Joining |
| Reduce returns null/NaN | Trailing null sample, division by 0, or wrong type | Inspect raw frames, null handling, type conversion |
| Shows 0% while errors still exist | Formatter rounds too aggressively | Increase decimals, check raw value |
| Max value lower than spike seen in logs | Query downsampling/aggregation smoothed peaks | Check resolution, scrape rate, metric source |
| Loki metric labeled “requests/s” | Query measures **log lines/s** | Fix title/unit; never equate with HTTP requests |
| Link from peak Stat misses the incident | Target dashboard lacks absolute time range | Pass exact From/To, labels, permissions |

### 20.1. Diagnostic Flow for Suspicious Summary Numbers

```mermaid
flowchart TD
    A[Stat/Gauge/Table summary wrong?]
    B{Raw query in Explore<br/>right population & unit?}
    C[Check source, labels,<br/>rate/increase, time range]
    D{Frames have right series<br/>and timestamps?}
    E[Check missing, types,<br/>step, freshness]
    F{Where is Reduce<br/>and does it fit question?}
    G[Check backend, Transformations,<br/>Value options & order]
    H{Is Sum/Mean mathematically<br/>valid?}
    I[Check numerator/denominator,<br/>counter, distribution, alignment]
    J[Check Unit, Decimals,<br/>Overrides, No data, and title]
    A --> B
    B -->|No| C --> J
    B -->|Yes| D
    D -->|No| E --> J
    D -->|Yes| F
    F -->|No| G --> J
    F -->|Yes| H
    H -->|No| I --> J
    H -->|Yes| J
```

## 21. Performance, Security, and Dashboard Governance

### 21.1. Panel-Level Reduce Does Not Automatically Reduce Backend Load

If a SQL query returns 200,000 rows or a Prometheus query returns thousands of series, the **Reduce transformation in Grafana** typically runs **after data has been queried and transferred**. It tidies up the panel but does not inherently reduce source CPU or network traffic.

When the goal is a single number or small summary table, consider:

- Aggregating in the backend via `sum by`, `increase`, `count_over_time`, or `GROUP BY`.
- Selecting only necessary labels/fields and bounding dashboard variable scopes.
- Using recording rules/views for queries repeated across many dashboards where architecture and process allow.
- Using Grafana transformations primarily to join/prepare **small frames**, or where panel-side calculation is appropriate.
- Measuring latency, series counts, and query cost with authorized tools rather than judging from final panel row count.

### 21.2. Reduce and Hiding Fields Are Not RBAC

If a backend returns another tenant's data, hiding it from a Table via Reduce/Filter/Organize fields **is not a security control**. Data may still reside in query responses, Inspect, or exports depending on mechanisms. Enforce data source permissions, folder ACLs, tenant isolation, database accounts, and API controls at the proper layers.

`environment` or `service` variables are convenience filters only; editing variables or URLs must never grant extra privileges. Never embed tokens, passwords, or PII in query parameters, field labels, or dashboard JSON.

### 21.3. Provisioning and Code Review

For dashboard-as-code, explicitly review:

1. **Query/expression:** did SLI formula, time window, reset handling, or population change?
2. **Transformations:** did Reduce mode, Calculation, order, data frame shape, or Join key change?
3. **Panel Value options:** did changing Last to Max/Mean alter the meaning of “current”?
4. **Field configuration:** do units, decimals, display names, thresholds, and null mappings fit the raw domain?
5. **Links/permissions:** are service/time range/tenant preserved and permissions enforced?

A small edit like **Max → Last** **changes the question the panel answers**, not just its colors. When provisioning dashboards, verify schema/options against the **target Grafana version**, test in staging, and commit changes to version control.

## 22. Hands-On Lab: Three Panels for Three Different Questions

**Context:** An SRE team operates `checkout` in `prod`. Prometheus has HTTP counters, a `queue_depth` gauge, and latency histograms; Loki has timeout logs, Tempo has traces. Section 5's four-bucket table provides **simulated data** for hand calculation and cross-checking.

### Part A — Hand Calculations Before Picking Grafana Calculations

1. From the four-bucket table, calculate `Last(error_ratio)`, `Max(error_ratio)`, and `Mean(error_ratio)`.
2. Calculate total 5xx=10, total requests=500, and whole-interval ratio **2%**.
3. Explain why `Mean 2.25%` does not equal the whole-interval ratio 2%.
4. From queue depths `12, 8, 31, 4`, compute Last, Max, and Mean; give each number an accurate title.
5. State why `Sum(queue_depth)=55` does not mean “55 jobs were processed.”

### Part B — Build a Time Series and Two Stats

6. In Explore, confirm `queue_depth` has real labels and sufficient samples; check time range/step.
7. Build a Time series `Queue depth – checkout`, set Unit items, and show gaps when samples are missing if appropriate.
8. Build a Stat `Queue current` using Calculation **Last**; cross-check against the Time series endpoint.
9. Build a Stat `Queue peak – last 20m` using **Max** over the same window; cross-check against the curve's peak.
10. Build a copy using the **Reduce transformation** and inspect whether the post-Reduce frame preserves the `service` label; distinguish it from Stat Calculation.
11. Test a trailing null sample and compare Last vs. Last not null in your version; document when stale values appear.

### Part C — True Error Ratio and Error Total

12. Run PromQL `increase(http_requests_total[20m])` by service, then query 5xx/all using the **ratio of two summed increases**.
13. Compare against Meaning bucket ratios; explain the divergence when bucket request volumes differ.
14. Test `max_over_time(queue_depth[20m])`; verify how its meaning differs from `max(queue_depth)` at one timestamp.
15. If classic histogram `http_request_duration_seconds_bucket` exists, use `histogram_quantile` semantically; never compute p95 as Mean of pod p95s.

### Part D — Table Join and Drilldown

16. Prepare two series: requests/s and 5xx ratio by service. Intentionally Reduce **Last** to create a snapshot table, normalizing `service` into a join key as needed.
17. Join with a small `service → owner` table having unique keys; test a duplicate owner row to observe row-multiplication risk.
18. Set overrides for requests/s, ratio %, and queue items; never apply one Unit to all fields.
19. Add Stat “Timeout log lines – last 20m” from LogQL `count_over_time`; explain why it differs from HTTP 5xx count.
20. From a spike on the Time series, open Loki logs for the same service/time range; grab a trace ID and open Tempo if permissions/data exist. Explain why a single trace does not represent service-wide p95.
21. Test a collector outage lasting 15 minutes; check whether Stat using Last not null clings to stale values, and propose displaying freshness.
22. Save the dashboard with a description stating **calculations, windows, sources, units, datasets, and limitations**, compatible with version/provisioning.

### Passing Criteria

| Criterion | Result/Evidence |
|---|---|
| Last vs. Max | Queue current 4; peak 31 in simulated dataset |
| Mean | Queue mean 13.75; bucket ratio mean 2.25% |
| Weighted ratio | 10/500 = **2%**, not 2.25% |
| Counter | Uses `increase`/`rate`, never Sums raw counter samples |
| Panel Calculation | Distinguishes from Reduce transformation and backend aggregation |
| Labels & Join | Preserves service, time context, unique keys; never sums stale samples |
| Null/No data | Distinguishes 0, null, stale values, and missing data |
| Multi-signal | Does not treat log lines/trace spans as request counts/p95 |
| Operations | Links preserve range, Units are accurate, permissions/provisioning verified |

## 23. Knowledge Check

1. A queue depth series is 12, 8, 31, 4. Should a “Current queue” panel use Last or Max?
2. On the same series, does Sum=55 mean the queue processed 55 jobs? Why?
3. Four buckets have 5xx counts 1,7,2,0 and requests 100,100,200,100. What are the Mean of ratios and the whole-interval ratio respectively?
4. Why can `Last not null` keep a Stat green even after the collector stops?
5. Between the Reduce transformation and Stat Calculation, where lies the main pipeline difference?
6. Why is `avg_over_time(gauge[20m])` not automatically a **time-weighted** average?
7. Why is `sum_over_time(http_requests_total[20m])` wrong for counting requests over 20 minutes?
8. Does the time-Max of the sum of two pods always equal the sum of each pod's individual Max?
9. A 5-minute p95 Time series has a Max of 820 ms; can 820 ms be called the p95 for the entire 1 hour?
10. LogQL `count_over_time` returns 80 timeout lines. Can you conclude there were 80 HTTP 5xx requests?
11. When Joining summary tables by service, what must be checked regarding labels, timestamps, keys, and missing data?
12. Why can a “current” Stat using Range Last differ from an Instant query even with the same metric name?
13. If the `service` field vanishes after Reduce, what must be done before Joining on service?
14. When a reduced value renders as 0%, how do you distinguish **true 0** from **0 due to rounding** and **No data**?

**Hints:** (1) Last if sample is fresh; (2) no, summing snapshots over time is not throughput; (3) 2.25% and 2%; (4) preserves stale samples; (5) transformation alters frame, Calculation chooses rendered value; (6) averages present samples without weighting spacing; (7) cumulative counter, use `increase`; (8) no, peaks may occur at different times; (9) no, that is max of short-window p95s; (10) no; (11) uniqueness, scope, freshness; (12) differing step/evaluation time; (13) convert labels to fields / reshape deliberately; (14) inspect raw query/frame, decimals, and source status.

## 24. Key Takeaways

**Reducing a series to a value must serve the panel's question**: Last for final state **when data is fresh**, Max for observed peak, Min for trough, Mean for sample average under defined rules; Sum only when values are **additive**. For counters, compute `rate/increase` first; for ratios, sum numerator/denominator before dividing when needing whole-interval ratios; for p95, use proper distributions/histograms rather than averaging several p95s. In Grafana, distinguish **backend query**, **Reduce transformation**, **Value options/Calculation**, and **presentation-only Field options**. Always check time range, step, labels, aggregation order, null/No data, freshness, and permissions; keep Time series or links to Explore/Loki/Tempo so summary numbers remain traceable to real trends and incidents.
