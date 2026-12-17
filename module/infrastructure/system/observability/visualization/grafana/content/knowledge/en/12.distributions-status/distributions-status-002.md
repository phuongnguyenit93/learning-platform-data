# Using Histograms for Observation Sets and Choosing Bin Width

> **Chapter:** Distributions and Status  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

A dashboard reporting `p95 latency = 620 ms` alerts operators that requests are slow, yet it **does not show the distribution of requests**. Are most requests clustered around a similar latency, or is there a small, extremely slow subgroup? Are there two distinct latency clusters? A **Histogram** is one way to answer: it divides numeric observations into **value intervals (bins/buckets)** and counts how many observations fall into each interval.

What determines chart quality is not merely selecting the **Histogram** visualization, but choosing **input data that truly represents observations** and a sensible **bucket size (bin width)**. Intervals that are too narrow create a jagged chart; intervals that are too wide obscure the distribution shape. In observability systems, you must also distinguish a **Histogram panel computed by Grafana from values** from a **histogram metric already bucketed in Prometheus**; the two concepts are related but cannot be swapped arbitrarily.

**After this lesson, learners can:** determine when a Histogram is needed instead of a Time series/Heatmap; read axes, observation counts, gaps, and outliers; calculate and verify sample counts per interval; configure bucket size/offset in Grafana; compare two observation sets without being misled by sample-size differences; and pivot findings back into Explore, logs, or traces for investigation.

## 1. What Questions Does a Histogram Answer?

A Histogram describes the **distribution of numeric values** across a set of observations. For example, each row of data is the duration of **one checkout request** recorded in a test environment.

| Question | Does Histogram help answer? | Often better tool if not |
|---|---|---|
| How long do requests usually take? | **Yes**: region where latency concentrates | — |
| Is there a high-latency tail or multiple value clusters? | **Yes**: examine sparse/dense intervals | — |
| Over 30 minutes, at what time did it start slowing down? | Only indirectly, if comparing multiple intervals | **Time series** or **time-based Heatmap** |
| Which specific request caused the slowdown? | **No**: Histogram aggregates observations | Logs and traces from **Loki/Tempo** |
| Did p95 cross the threshold in each minute? | Not directly from a single aggregated Histogram | Time series of properly computed percentiles |
| Is the service Running, Warning, or Failed? | Not suitable for discrete states | **State timeline**, **Status history**, or Table |

The **X-axis** of a Histogram is the **measured value**, such as latency in milliseconds; the **Y-axis** is typically the **observation count** in each interval. The X-axis is **not time**, unless the quantity whose distribution is being plotted happens to be duration or another time-unit metric.

~~~mermaid
flowchart LR
    A["20 latency observations (ms)"] --> B["Choose 100 ms intervals"]
    B --> C["Assign each observation to a bin"]
    C --> D["Count observations per bin"]
    D --> E["Histogram: X = latency, Y = count"]
    E --> F["Read center, spread, tail, and outliers"]
~~~

When investigating root cause, a high-latency interval only indicates **that slow observations exist**. To learn whether it is checkout or payment, which endpoint, which deployment version, or which span waited, you must preserve **original labels/attributes** and drill down with appropriate queries or links.

## 2. Standardizing Terminology: Observation, Bin, Bucket, Count

| Term | Definition | Example |
|---|---|---|
| **Observation** | A numeric value measured for a defined subject/event | One request with latency `205 ms` |
| **Sample** | A value collected for the dataset; in this lesson, typically one observation | 20 recorded request durations |
| **Bin / bucket** | A **value interval** used to group observations | 200–300 ms |
| **Bin width / bucket size** | Width of the interval along the X-axis | 100 ms |
| **Bin edge** | Boundary between intervals | 0, 100, 200, 300... ms |
| **Count / frequency** | Number of observations falling into a bin | 5 requests in bin 200–300 ms |
| **Relative frequency** | Ratio of a bin's count to total sample count | 5/20 = 25% |
| **Bucket offset** | Shift in bin boundary positions when supported by the visualization | Bins starting at 50, 150, 250... instead of 0, 100, 200... |

Note: in Prometheus, the term **histogram bucket** is also used for the `_bucket` metric series holding a **cumulative counter up to a threshold `le`**. This is not independent bin-count data for a Grafana histogram. This distinction is critical and is detailed in section 9.

### Boundary Convention

For manual calculation, we use **left-closed, right-open** intervals; for example, `[100, 200)` includes 100 and values less than 200, excluding 200. A value exactly on the 200 edge is counted in `[200, 300)`. Tools may have their own bin-edge rules, so check descriptions/tooltips and verify with small test data in your running Grafana version; do not infer the exact rules of all plugins from an illustrative convention.

## 3. Manual Calculation from 20 Latency Observations

Suppose the `checkout` service records **20 request latency values**, in **milliseconds**, sorted ascending:

~~~text
45, 73, 91, 104, 126,
148, 165, 184, 199, 205,
226, 248, 273, 289, 305,
338, 362, 415, 489, 620
~~~

This is **simulated data for learning**, not built-in default logs/traces or metrics. A small sample lets you verify grouping by hand, but it is **insufficient** to draw conclusions about error/latency rates in a production system.

Choose **bucket size = 100 ms**, offset so boundaries are 0, 100, 200, ...:

| Latency bin (ms) | Observations in bin | Count | Share of 20 samples |
|---|---|---:|---:|
| [0, 100) | 45, 73, 91 | 3 | 15% |
| [100, 200) | 104, 126, 148, 165, 184, 199 | 6 | 30% |
| [200, 300) | 205, 226, 248, 273, 289 | 5 | 25% |
| [300, 400) | 305, 338, 362 | 3 | 15% |
| [400, 500) | 415, 489 | 2 | 10% |
| [500, 600) | None | 0 | 0% |
| [600, 700) | 620 | 1 | 5% |
| **Total** | **20 observations** | **20** | **100%** |

Text representation example:

~~~text
Latency (ms)    Count
  0–100         ███         3
100–200         ██████      6
200–300         █████       5
300–400         ███         3
400–500         ██          2
500–600                     0
600–700         █           1
~~~

**Valid observations:** Many observations lie in 100–300 ms; one observation at 620 ms forms a right tail; the 500–600 ms bin has no samples in this illustrative set. **Unsupported claims:** “95% of production traffic is faster than 500 ms” or “errors only happen on 620 ms requests”. More samples, sampling awareness, error correlation, and source verification are required.

### Minimum Verification Checks

1. Sum of counts equals total observations: **3 + 6 + 5 + 3 + 2 + 0 + 1 = 20**.
2. Every value from 45 to 620 ms is placed in **exactly one** bin.
3. The X-axis unit is **ms**, not seconds or requests/second.
4. Count is the number of observations, **not** total latency in ms.
5. If null or non-numeric values exist in the source, decide whether to exclude them and state the remaining valid sample count.

## 4. Why Does Bin Width Change the Distribution Shape?

Using the same 20 observations, change to **bucket size = 200 ms**:

| Bin (ms) | Count |
|---|---:|
| [0, 200) | 9 |
| [200, 400) | 8 |
| [400, 600) | 2 |
| [600, 800) | 1 |
| **Total** | **20** |

At 200 ms/bin, the chart has only four bars. It looks **smoother and cleaner**, but you can no longer distinguish the 100–200 ms cluster from 200–300 ms. Reducing to **20 ms/bin** on this sample creates many very short or empty bars; random fluctuations are easily misread as multiple “peaks”.

### Two Extremes to Avoid

| Too narrow | Too wide |
|---|---|
| Many empty bins, jagged shape | Few bins, hiding multiple observation clusters |
| Easily exaggerates noise with small samples | Easily hides outliers/small tails |
| Takes up space and hard to explain | Poor resolution near thresholds |
| Better at distinguishing small shifts when data is abundant | Better for overview but loses detail |

**Bucket width is an analytical decision**, not a decorative setting. If the goal is spotting a latency group right near a 300 ms SLO threshold, a 500 ms bucket makes the 300 ms boundary invisible.

### Bucket Offset Also Affects Visual Conclusions

With a 100 ms width, bins `[0,100), [100,200)` differ from `[50,150), [150,250)`. Even with the same width, shifting boundaries can split or merge an observation cluster into different bars.

Therefore, when **comparing two service groups or two deployments**, lock **both width and offset/boundaries**, keeping the same units and X-axis range. Do not place two histograms side by side where one bins at 100, 200, ... and the other at 50, 150, ... and conclude the distribution changed based on bar heights.

## 5. How to Choose Bucket Size Methodically

There is no single width right for all data. Start from **units, sample precision, investigation goal, dataset size, and distribution shape**.

### Approach 1 — Based on Operational Meaning

If latency typically spans 0–2,000 ms and the target threshold is 300 ms, you can test:

- **25–50 ms** if there are plenty of observations and you need to inspect shifts around 300 ms.
- **100 ms** for a clear sub-second distribution overview.
- **250–500 ms** when primarily interested in slow regions spanning multiple seconds.

These widths are **illustrative starting points**, not Grafana-specific standards. For CPU durations in microseconds or payload sizes in bytes, the numbers are completely different.

### Approach 2 — Based on Target Bin Count

If the dataset spans from `min` to `max` and you want roughly `k` bins, a rough width is:

\[
h \approx \frac{\max(x)-\min(x)}{k}
\]

For the 45–620 ms example and roughly 6 bins:

\[
h \approx \frac{620-45}{6} \approx 95.8\text{ ms}
\]

Rounding to **100 ms/bin** is a readable choice. Then pick a sensible starting point, such as 0 ms.

This is a **rough width selection formula**, not an optimal statistical threshold rule. If extreme outliers pull `max` very high, using the full min–max span can leave many empty bins in the dense region.

### Approach 3 — Statistical Rules When Data Is Sufficient

With `n` observations, some reference rules are:

| Rule | Idea | Limitation |
|---|---|---|
| **Sturges** | Estimated bin count `k ≈ 1 + log₂(n)` | Can produce too few bins for large data or complex distributions |
| **Square-root** | Bin count roughly `k ≈ √n` | Easy to use, ignores data spread |
| **Freedman–Diaconis** | Width `h = 2 × IQR × n^(-1/3)` | Fairly robust to outliers, but unhelpful when IQR = 0 or few distinct values exist |

`IQR` is the interquartile range `Q3 − Q1`. These rules provide **starting points to test**, not substitutes for the operational question. Grafana can estimate width automatically in auto mode, but **do not claim Grafana necessarily uses a specific rule** without checking its version and implementation.

### Practical Selection Workflow

1. Check **min, max, valid observation count, median, and p95** if validly precomputed.
2. Pick an initial width based on units and the question: for latency, try 100 ms.
3. View the histogram at **one narrower width and one wider width** (e.g., 50, 100, and 200 ms).
4. Verify whether the main shape holds steady: major clusters, long tail, gaps, and share exceeding threshold.
5. Fix width/offset when **comparing** multiple services or periods.
6. Document width and time range in the panel title/description so later readers understand the statistics shown.

## 6. Preparing Data for Grafana Histogram

Histogram requires **suitable numeric values** or a statistical data structure supported by the panel. A safe learning format is **one row per observation and one numeric measurement column with clear units**.

Table example:

| request_id | service | duration_ms |
|---|---|---:|
| r-001 | checkout | 45 |
| r-002 | checkout | 73 |
| r-003 | checkout | 91 |
| r-004 | checkout | 104 |

`request_id` is only for identification in the example; do not put personal identifiers or sensitive data in the panel. Histogram uses the **numeric values of `duration_ms`** to form bins and cannot accurately build a distribution from just a total or p95.

### Data Sources That Can Supply Observations

| Source | How measurements are retrieved | What to check |
|---|---|---|
| **SQL / compatible tabular source** | One row per request or measurement | Numeric column, time range filter, correct unit, and sample count |
| **Loki** | Logs with numeric `duration_ms` after parse/extract, if supported by version/plugin | Logs not missing events, field parsed as number, log line limit |
| **Prometheus gauge** | Time-sampled value series | This is the **distribution of scraped gauge points**, not per-request distribution |
| **Prometheus histogram metric** | `_bucket` counters representing cumulative observation counts per threshold | **Do not** feed cumulative `_bucket` numbers directly as raw observations |
| **Tempo trace data** | Span/trace durations from search or table with suitable numeric duration | Sampling, retention, span type, and representativeness; do not assume all plugins return raw observations for Histogram |

A **string** field `"245 ms"` is not automatically equivalent to the number `245`. When needed, use query functions or an appropriate **Convert field type** transformation to cast types and standardize units. Unparseable values should be handled and accounted for in excluded counts.

### SQL Example When a Request Observation Table Exists

If a hypothetical PostgreSQL source has table `request_events` with columns `event_time`, `service`, and `duration_ms`:

~~~sql
SELECT duration_ms
FROM request_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
  AND duration_ms IS NOT NULL;
~~~

This is an **illustrative input-structure query**, not a requirement to create PostgreSQL yourself. The `$__timeFilter` macro must be processed by Grafana in a compatible SQL data source; if run directly outside Grafana, replace it with an explicit time condition. Check query permissions and row limits before reading a very large dataset.

### Example When Raw Data Resides in Loki

Suppose a log line has JSON content:

~~~json
{
  "service": "checkout",
  "duration_ms": 245,
  "status": 200,
  "trace_id": "trace-example-001"
}
~~~

In Explore you can start with LogQL:

~~~logql
{service="checkout",env="staging"} | json | __error__ = ""
~~~

Then check whether log results can be converted into a **Table/Data frame with a numeric `duration_ms` field** using query modes/transformations supported by your plugin. Only once you have individual numeric values corresponding to individual events should you use Histogram to bin observations. **Do not** take per-minute log line counts or `count_over_time` output and call it a per-request latency distribution.

One request can emit multiple log lines; if you want a **per-request** latency histogram, ensure **exactly one observation per request** or apply appropriate filtering/deduplication rules. If logs are written only for errors, the resulting histogram is the distribution **within the error subset**, not all traffic.

## 7. Building a Histogram Panel in Grafana

Option names and control positions can vary by Grafana version and data source, but the main workflow is:

1. Navigate to the target dashboard, select **Add visualization** or edit an existing panel.
2. Select the data source tested in **Explore** and run the query returning **numeric observations**.
3. Under **Visualization**, select **Histogram**.
4. Open **Table view** or **Inspect → Data**, verify there is a true numeric column (e.g., `duration_ms`), values are in the expected unit, and row count is reasonable.
5. If results contain multiple numeric fields such as `duration_ms`, `status_code`, and `request_size_bytes`, select only the target field using **Filter fields by name** or an appropriate transformation. Do not combine quantities with different units in the same histogram.
6. In Histogram options, locate **Bucket size**. Choose a width such as `100` when the underlying data is stored in **milliseconds**.
7. If your version supports **Bucket offset**, set stable boundaries, e.g., an offset so bins start at 0, 100, 200... ms.
8. Set the proper **Field unit** for the value axis: milliseconds (or matching time unit). Give a clear panel title: `Checkout request duration distribution (100 ms bins)`.
9. Check axes and tooltips: each bar represents a latency interval and the observation count in that interval, not mean latency or requests/second.
10. Save the dashboard, change the time range, and observe how **input samples** and the histogram change; do not confuse a change in distribution with a change in width.

### Auto or Fixed Bucket Size?

- **Auto/default:** useful during quick exploration when the value range is unknown. However, the width can depend on data, panel size, or version behavior; **do not rely on it as a fixed standard width** across dashboards.
- **Fixed bucket size:** suitable for measurement tasks, SLOs, or comparing multiple panels. Specify the unit clearly; `100` on millisecond data is very different from `100` on second data.
- **Bucket offset:** when available, keep the same value across comparisons, because shifting the offset can change individual bar counts even when observations are unchanged.
- **Combine series:** when supported by your Histogram version, this option merges input series into one distribution. **Enable it only when the question truly asks for the combined distribution**; merging checkout and payment can mask differences between the two services.

**Never set `Bucket size = 100` without verifying the unit of the raw values.** A column `duration_seconds = 0.245` means 245 ms; you must calculate/set width in seconds, e.g., `0.1` seconds for 100 ms. Setting only the display unit to ms does not necessarily convert the underlying numeric values before the binning algorithm runs.

## 8. Reading Histograms Properly in Operations

### 8.1. Counts, Frequencies, and Sample Size

If a bin holds 50 observations out of **500 samples**, it represents 10% of this set; if it holds 50 observations out of **5,000 samples**, that is only 1%. When traffic fluctuates, **absolute count height alone cannot prove the proportion of slow requests increased**.

Therefore:

- Display **total observations `n`** and the time range on the dashboard or description.
- When comparing two periods with different traffic volumes, inspect **bin proportions** or a clearly defined normalization (if supported by the visualization).
- Do not assume the **Y-axis is always percentage**. A typical Histogram has counts on the Y-axis; percentages require explicit calculation/display support.
- With sampled data, chart counts reflect **collected samples**, not necessarily total system events.

### 8.2. Long Tails and Outliers

A distant bar at 620 ms in a 20-sample set shows there is an **observation slower than the majority**. However:

1. Check unit, timestamp, and observation reliability.
2. Check whether measurement errors/timeouts are encoded as artificially huge durations.
3. Inspect high-latency requests in logs or traces if correlation keys exist.
4. Compare checkout's histogram against its baseline and matching environment.
5. Do not infer **root cause** (CPU, I/O, database, or network) from the tail alone without supporting signals.

### 8.3. Skewed and Multimodal Distributions

A right-skewed histogram may indicate many fast requests and a few very slow ones. Multiple peaks can come from mixing different endpoints/routes, payload sizes, or operation types; they can also be artifacts of bin width/offset. Filter or split by route/service before concluding there are “two operational modes”.

A Histogram shows only the **aggregated distribution** over the selected time range. If a 1-minute spike happens and disappears inside 24 hours of data, a full-day histogram may hide it. When the goal is seeing **how the distribution changes over time**, choose **Heatmap**, or Time series percentiles and drill down.

## 9. Do Not Confuse Grafana Histogram with Prometheus Histogram Metrics

A Prometheus **classic histogram** typically exposes series like:

~~~text
http_request_duration_seconds_bucket{le="0.1",service="checkout"}
http_request_duration_seconds_bucket{le="0.3",service="checkout"}
http_request_duration_seconds_bucket{le="1.0",service="checkout"}
http_request_duration_seconds_bucket{le="+Inf",service="checkout"}
http_request_duration_seconds_sum{service="checkout"}
http_request_duration_seconds_count{service="checkout"}
~~~

**`_bucket` series are cumulative counters:** `le="0.3"` counts all observations **≤ 0.3 seconds**, not solely the 0.1–0.3 second bin. In a hypothetical snapshot at one moment, you might see:

| Threshold `le` | Cumulative count |
|---|---:|
| 0.1 s | 3 |
| 0.3 s | 14 |
| 1.0 s | 20 |
| +Inf | 20 |

To count observations in **(0.1, 0.3] seconds**, you must **subtract `14 − 3 = 11`** for the same label set and time scope. **Do not** treat 14 as the exclusive count of the 0.1–0.3 second bin. For counters over a time interval, compute the change/rate of each cumulative bucket before deriving non-overlapping counts.

### p95 Example from a Classic Histogram

To estimate p95 latency over Grafana's window, you can use:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        env="staging"
      }[$__rate_interval]
    )
  )
)
~~~

This is a **percentile estimate from bucket counters**, not a list of individual raw requests. It fits **Stat/Time series** of p95 over time and requires checking the resolution of instrumented buckets. To see the distribution **over time** from a classic histogram, consider a **Heatmap** with properly configured bucket/rate data rather than feeding cumulative `_bucket` series directly into a Histogram expecting raw observations.

### Why “Re-Plotting a Histogram” from Prometheus Is Not Simple

1. Classic histograms **fix bucket boundaries at instrumentation time**. You cannot accurately reconstruct observations inside 100–200 ms if the source only has buckets at 100 and 300 ms.
2. `_bucket` is **cumulative**; you must apply `rate/increase` and take differences between consecutive thresholds to obtain non-overlapping counts.
3. **Native histograms** in Prometheus have a different structure and query functions than classic `_bucket`; do not copy formulas verbatim across the two types.
4. A Histogram over `rate(http_requests_total[5m])` values is a **distribution of evaluated rate points over time**, not a per-request latency distribution.
5. Any comparative conclusion must account for scrape interval, time range, sampling/retention, and label differences.

Therefore, with Prometheus histogram metrics, design must start from the **source data and the question**, rather than picking a visualization named “Histogram” and assuming Grafana will recover every request automatically.

## 10. Histogram, Heatmap, Time Series, or Bar Chart?

| Visualization | X-axis | Y-axis | Primary goal |
|---|---|---|---|
| **Histogram** | Observation **value** intervals | Count/share of observations per interval per config | Inspect **distribution** of an observation set |
| **Heatmap** | Usually **time** | **Value** buckets | Inspect distribution shifts **over time** via color |
| **Time series** | **Time** | Metric value | Track trends like p95, RPS, error ratio |
| **Bar chart** | Categories | Numeric value per category | Compare services, endpoints, or error types |
| **State timeline / Status history** | Time | States or entity rows | View active/warning/failure intervals |

Examples:

- **Histogram:** “Over 30 minutes, how many requests did checkout have in each 100 ms interval?”
- **Heatmap:** “At which minute in 30 minutes did the latency distribution shift from 100–300 ms to 500–1,000 ms?”
- **Time series:** “When did checkout p95 increase?”
- **Bar chart:** “Which service has the highest 5xx error rate?”
- **State timeline:** “When did the pod transition Ready/NotReady?”

Panels complement one another. During an incident, you can use Time series to detect a p95 spike, Heatmap to confirm the distribution shifted at that timestamp, Histogram to examine a **selected time window**, and logs/traces to open slow requests.

## 11. Comparing Two Datasets Without Misleading Readers

Suppose you want to compare `checkout` latency before and after a deploy:

| Factor to keep consistent | Why it matters |
|---|---|
| **Unit and numeric type** | 0.3 seconds must match 300 ms |
| **Bucket size and offset** | Mismatched bins distort height comparisons |
| **X-axis range** | Avoid zooming each group differently to create false visual contrast |
| **Observation definition** | Do not compare per-request samples against per-scrape samples |
| **Time window/period length** | A longer period typically has more observations |
| **Total count and sampling** | Raw counts differ due to traffic or sampling ratio |
| **Service, route, environment, version** | Avoid comparing fundamentally different workloads |

### Count or Percentage?

Suppose pre-deploy had 1,000 requests and post-deploy had 2,000 requests. If the slow bin > 400 ms had 50 and 80 requests respectively:

- Count increased from **50 → 80**, yet
- Proportion decreased from **5% → 4%**.

Saying “slow requests increased by 60%” is true in **absolute count**, but saying “the slow-request rate worsened” is **false** in this example. When comparing system behavior, inspect both **count and proportion**, along with traffic, sampling, and threshold definitions.

If your Histogram version does not directly support percentage display, you can prepare **normalized per-bin data** in the backend/transformations and use an appropriate visualization. Do not simply change the count unit to percent: that does not divide by total observations.

### Combine Series Is Not Always Appropriate

In Grafana Histogram, merging two series can be useful when they are parts of the **same population** and you want the combined distribution. However, when checkout is fast and payment is slow, merging the two sets can create a confusing histogram that hides which service causes the tail. When the goal is isolating service bottlenecks, preserve **service grouping** or use separate panels with identical bins/units.

## 12. Data Pitfalls: Why a Nice Chart Can Still Be Wrong

### 12.1. Missing Observations or Row Limits

If Loki returns only **up to a maximum number of log lines** or a SQL query has `LIMIT`, the Histogram may omit many requests beyond the cap. Do not claim this is the distribution of “all requests” unless you have verified coverage, sampling, and limits.

### 12.2. Unrepresentative Data

If only timeout requests are logged, the Histogram describes only the **latency of logged timeouts**, not the latency of all requests. If tracing sampling favors slow/errored requests, a trace-derived Histogram will skew toward the long tail.

### 12.3. Wrong Units or Mixed Quantities

Do not combine `duration_ms` and `duration_seconds` into one column without converting. Likewise, do not mix request latency with payload size in a single Histogram just because both fields are numeric—their **units differ**.

### 12.4. Misinterpreted Counters and Gauges

A Histogram of `rate(http_requests_total[5m])` points returns a distribution of **requests/s at evaluation timestamps**, not an estimate of request counts per latency bucket. A Histogram of a CPU gauge can be useful to ask “which utilization bands did CPU usually occupy over 24 hours”, but each observation is **one scrape/evaluation**, which may not carry equal time weight if scrapes were interrupted.

### 12.5. Zero Bins and Out-of-Range Observations

Bin count = 0 means no valid samples fell in that interval within the processed data. That **differs** from a query returning no data. Extreme outliers can force the X-axis to expand, compressing the main bins; when adjusting display range, explicitly document any filtering or range clipping and report excluded observation counts.

### 12.6. Timezone, Time Range, and Dashboard Variable Drift

A full-day Histogram can differ from a 15-minute Histogram because the **observation set changed**, even when width stays constant. When cross-referencing metrics/logs/traces, verify identical service, environment, route, time range, and timezone. A “red” bar color does not prove error severity without a clearly defined threshold/legend.

## 13. Investigation Scenario: Checkout Tail Latency Increases After Deploy

**Hypothetical context:** a Prometheus dashboard reports checkout p95 increased after a deploy. The team wants to know whether latency increased for every request or only a small subgroup.

### Step 1 — Define Two Observation Sets

Pick **pre-deploy** and **post-deploy** windows of comparable duration and workload. Data must contain **per-request latency** or properly processed source histogram statistics; do not turn a per-minute p95 series into “raw latency per request”.

### Step 2 — Build Two Histograms

Using request duration data from a suitable source:

1. Select `checkout`, matching environment/route where possible.
2. Use a numeric `duration_ms` field and **100 ms** bucket size on both panels.
3. Keep identical bucket offset and X-axis range.
4. Note total sample count per period; consider per-bin proportions if traffic differs.
5. Check for extreme outliers, truncated values, or un-ingested logs/traces.

### Step 3 — Form Hypotheses

| Signal in Histogram | Hypothesis to verify |
|---|---|
| Entire distribution shifted right | Average processing time increased for many requests |
| Only the right tail elongated | A small subgroup of slow requests or a different workload |
| Two clear peaks | Possible mixing of two endpoints/dependencies/code paths |
| Counts increased across all bins | Possibly just higher traffic/sample count, distribution may not have worsened |
| Histogram nearly unchanged while another p95 panel rose | Possible difference in time range, unit, sampling, data source, or calculation method |

### Step 4 — Drill Down with Other Signals

- **Prometheus / Explore:** check requests/s, error ratio, and p95 over time, paying attention to `rate()` and bucket schema.
- **Loki / Logs Drilldown:** filter slow requests in the suspect interval, looking for route, version, timeout messages, and `trace_id` if present.
- **Tempo / Traces Drilldown:** open a retained slow trace and inspect checkout/payment spans and wait times.
- **Provisioning/permissions:** if dashboards are managed via Git, store widths/queries/field options in versioned configuration; do not make ad-hoc edits in production. Links to logs/traces must respect data source permissions and avoid exposing sensitive IDs/metadata.

**Measured conclusion:** Histogram provides evidence about the **distribution shape of the sample set**. It does not directly isolate a bug in CPU, database, network, or deployment. Additional investigation correlating time/service/request is needed before confirming root cause.

## 14. Common Errors and Troubleshooting

| Symptom | Possible cause | How to verify |
|---|---|---|
| Histogram shows only one very tall bar | Bucket too wide, wrong unit, or values tightly clustered | Inspect min/max, reduce width, verify numeric field |
| Hundreds of thin bars and many gaps | Width too small for sample size | Increase width, check total count and sample reliability |
| Two histograms look different on similar data | Auto width/offset, axis, or sample count differs | Fix width/offset and compare same time range/units |
| Slow request tail disappears | Clipped axis, filter/limit, or source retains subset only | Inspect, check max value and log/query limits |
| X-axis says milliseconds but bars bin wrongly | Underlying values are in seconds; only display unit changed | Convert numeric values or set width in source units |
| Status codes appear in latency histogram | Wrong numeric field picked, such as `status_code` | Filter fields by name to keep only `duration_ms` |
| Grafana shows No data | No numeric field, empty query, wrong time range | Check Explore and Inspect → Data for types and values |
| Many log lines yet unusually low count | Line limit hit, parse errors, or dropped samples | Compare raw log count with post-transform observation count |
| Strange counts using Prometheus `_bucket` | Cumulative counters treated as raw observations | Use proper histogram processing or Heatmap on suitable bucket data |
| Histogram of RPS labeled as latency | Query takes `rate(http_requests_total)` instead of request duration | Verify unit and meaning of each observation |
| Merging two services hides outlier | Combine series masks per-service distribution | Split groups or use separate panels with identical bins |
| Missing data turns into `0 ms` | Unjustified replace-null-with-0 transform | Keep null/exclude invalid entries cleanly and report excluded count |
| Bars change after adding filter variable | Variable changed the observation cohort | Check sample count, service, environment, and time range |

**Diagnostic sequence:** verify query/source → inspect numeric fields and units → count valid observations → choose width/offset → check axes/tooltips → cross-check against raw data and correlated signals.

## 15. Lab Exercise: Choosing Bucket Size and Explaining the Distribution

**Task:** Build a Histogram for checkout latency using simulated data or real observation data in a lab environment; explain why you chose the bucket size and avoid confusing sample count with system-wide request count.

### Part A — Manual Calculation to Understand Histograms

1. Use the **20 observations** from section 3.
2. Build a count table with width **100 ms**, offset at boundaries 0, 100, 200,... ms. Verify counts equal **3, 6, 5, 3, 2, 0, 1**.
3. Recalculate with width **200 ms** and confirm counts **9, 8, 2, 1**.
4. Describe the concentration region, gap, and the 620 ms observation.
5. Calculate the share of observations at 400 ms or higher: 3/20, equal to **15%** in this illustrative set. This is neither p95 nor the share of all traffic.

### Part B — Building the Grafana Panel

6. Prepare a table of real numeric observations from an authorized data source, or sample data already provided in the lab. Do not create extra files inside the lesson module.
7. In Explore/Inspect, verify **number type, unit, observation count, and time filter**.
8. Create a Histogram panel on the duration field, set **bucket size 100 ms** matching stored data units, then try **50 ms** and **200 ms**.
9. If Grafana permits, adjust Bucket offset and observe how bars change while source values stay unchanged.
10. Record results and explain which width answers the operational question clearest, not merely which looks “nicest”.
11. Build a before/after or two-service comparison if data is available: **lock width/offset and X range**, and note total sample counts.
12. Open a few slow observations in logs/traces when `trace_id` and valid links exist. If absent, explain what instrumentation and retention would be needed.

### Part C — Distinguishing Histogram Sources

13. If a Prometheus classic histogram exists, query `_bucket` by `le` in Explore. Explain why `le="1"` is cumulative and differs from the 0.3–1.0 s bin count.
14. Test a p95 query with `histogram_quantile(...)` and plot Time series. Note explicitly that it **does not reconstruct** raw observations in a Histogram.
15. Describe one scenario where **Heatmap** is preferable to Histogram, e.g., latency distribution shifting minute by minute during an incident.

### Result Rubric

| Requirement | Meets standard when |
|---|---|
| Correct input data | Numeric observation with clear unit and data scope |
| Understands bins | Counts sum to valid observation count |
| Varying bucket width | Compares at least three widths and explains trade-offs |
| Controls offset/units | Boundaries and width match source data |
| Reads histogram | Describes clusters, tail, gaps, and sample limitations |
| Fair comparison | Identical bin definitions, states sample totals, does not confuse count with proportion |
| Distinguishes Prometheus histogram | Knows cumulative `_bucket` differs from raw data |
| Connects observability | When pivoting to LogQL/TraceQL, names fields/IDs and data conditions |
| Maintains dashboard | Panel title, width, and unit documented; permissions/links appropriate |

### Self-Assessment Questions

1. What is the X-axis value of a Histogram when plotting request latency? Why shouldn't it be called a “time-series chart”?
2. With the 20 samples in the lesson, what counts does a 100 ms width give? What is the sum?
3. Why can the same observation set produce two very different visual stories at 20 ms vs. 200 ms width?
4. How does shifting bin boundaries by 50 ms while keeping width constant affect the chart?
5. When post-deploy traffic doubles, does an increase in histogram counts prove performance degraded?
6. Is `http_request_duration_seconds_bucket{le="0.3"}` the count solely for the 0.1–0.3 bin or a cumulative count? What processing is needed?
7. What quantity's distribution is shown by a histogram built from `rate(http_requests_total[5m])`?
8. If Loki logs errors only, which request cohort does the resulting latency histogram represent?
9. Why can't you always just change the display unit from seconds to milliseconds while keeping bucket width `100`?
10. When an observation sits in the 620 ms tail, how do you find root-cause evidence via Loki and Tempo?
11. When is a Heatmap more appropriate than a Histogram?
12. Why can missing telemetry not be fixed by turning every `null` into 0?

## 16. Practical Dashboard Design Checklist

1. **Identify the observation:** one request, one span, one CPU sample, or one query evaluation point?
2. **Inspect raw data:** is the field truly numeric, with enough samples, right unit, and right scope?
3. **Choose the tool:** Histogram for static distribution; Heatmap for distribution over time; Time series for trends.
4. **Choose bucket width for a reason:** based on scale, sample count, operational thresholds, and narrower/wider tests.
5. **Document bin definitions:** width, offset if any, and X-axis range; keep them consistent when comparing.
6. **Count accurately:** total count, dropped data, sampling, and query limits; distinguish counts from proportions.
7. **Do not confuse histogram metric types:** in Prometheus classic histograms, `_bucket` is cumulative by `le`, not raw observations.
8. **Preserve incident context:** service, environment, time range, version, and links to logs/traces when data permits.
9. **Re-verify after every edit:** changing variables, units, time range, or Grafana version can affect how the distribution reads.
10. **State limitations:** Histogram helps formulate distribution hypotheses; confirming root cause requires additional evidence.

**Key takeaway:** Choosing Histogram is not just drawing adjacent bars. It means defining **which observations are counted**, **which value intervals are binned**, and **what viewers are allowed to conclude** from the distribution. A well-chosen bucket size reveals concentration zones, slow tails, and meaningful shifts, without replacing raw data, metric semantics, or tracing through logs and traces.

### Official References

- [Grafana — Histogram visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/histogram/).
- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/).
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Prometheus — Metric types: Histograms and summaries](https://prometheus.io/docs/concepts/metric_types/).
- [Prometheus — Histograms and summaries practices](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
