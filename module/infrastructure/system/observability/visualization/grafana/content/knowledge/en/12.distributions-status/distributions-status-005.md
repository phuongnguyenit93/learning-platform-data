# Choosing Color Scales, Axes, and Value Ranges to Read Heatmaps Accurately

## 1. Objectives and Context

In the **Distributions and Status** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. A Time series chart shows when p95 latency rose, yet does not reveal **the full distribution of requests**: how many requests are fast, how many are slow, whether the value range shifted, and whether the “tail” of the distribution changed. **Heatmap** is a useful view for those questions.

The hardest part is not turning on the Heatmap panel, but understanding three visual decisions:

1. **Color scale:** does color represent count, rate, or density? How should linear, square root, or logarithmic scales be chosen so rare groups are not hidden?
2. **Axes:** which timezone is the X-axis using for time, which quantity's buckets form the Y-axis, should Y be linear or logarithmic, and in what units?
3. **Value ranges:** how do you set axis bounds, bucket edges, time ranges, and color scale limits so you neither drop the distribution tail nor make two heatmaps look different when their underlying numbers match?

After this lesson, learners can read a heatmap semantically, configure a panel from suitable histogram data, compare two periods fairly, spot common traps, and use Explore to cross-check logs/traces when an anomalous latency band appears.

**Running scenario:** the `checkout` service dashboard needs to analyze HTTP request processing time. Around 14:10, p95 latency rises. On-call operators want to know whether most requests slowed down or only a small group fell into 1–5 seconds. A Heatmap of **latency distribution over time** helps distinguish the two cases.

> Examples use **illustrative** metric names, labels, buckets, and values. They return data only when the backend actually collects matching metrics. Without source data, a heatmap does not fabricate latency, logs, or traces.

## 2. How Does a Heatmap Encode Information?

A latency heatmap typically splits data into *cells* along **two dimensions**: time and value band. The **color** of each cell encodes a third quantity, usually **observation count** or **observation rate** in the corresponding band.

| Component | Meaning in a latency heatmap | Example |
|---|---|---|
| **X-axis** | Timestamp or time window | 14:00, 14:05, 14:10 |
| **Y-axis** | Value range divided into buckets | 0–100 ms, 100–300 ms, 300 ms–1 s |
| **Cell** | Intersection of one timestamp/window and one bucket | Requests taking 300 ms–1 s in 5 minutes |
| **Color** | Magnitude of count/rate/density in the cell | Darker color = more observations |
| **Legend/color scale** | Maps colors to numbers with units | 0, 10, 50, 100 requests/5m |

A dark cell around **50–100 ms** usually means many requests fall in that fast band. It does **not** mean those requests are “dangerous” or “hot”. Color has meaning only after reading the **legend and query calculation**.

### 2.1. Visualizing the Data Grid

Suppose each time column represents a 5-minute window and each cell is **request count** in that latency band:

| Latency bucket | 14:00–14:05 | 14:05–14:10 | 14:10–14:15 |
|---|---:|---:|---:|
| 1–5 s | 2 | 3 | 35 |
| 300 ms–1 s | 18 | 21 | 80 |
| 100–300 ms | 110 | 106 | 105 |
| 0–100 ms | 370 | 370 | 280 |
| **Total** | **500** | **500** | **500** |

In the final period, total traffic stays 500 requests/5m yet requests in buckets **over 300 ms** rose sharply. Watching only a **total requests** Stat would miss that shift. Heatmap shows the distribution moving upward into higher latency while total load stays constant.

If total traffic also grew 10×, a heatmap using **absolute counts** can darken across every bucket even if the **share** of slow requests did not change. Thus you must determine whether you are answering “how many requests?” or “what percentage of requests?”.

### 2.2. Distinguishing Heatmaps from Similar Visualizations

| Visualization | Used to read | When it should not replace a heatmap |
|---|---|---|
| **Time series** | Values of one or more series over time; p50/p95/p99 | A few percentiles cannot show the entire distribution shape |
| **Histogram** | Distribution of a value set over an analysis range, without emphasizing timing | Does not show when a value band began increasing |
| **Heatmap** | Density/count by **time × value band** | Should not be used to show 1-to-1 discrete states |
| **State timeline / Status history** | States like OK/WARN/ERROR, deploy, health per interval | States are categories, not buckets of a continuous quantity |
| **Table** | Exact values and labels, top N, counts by group | Hard to visually grasp continuously evolving distribution structure |

For example, pod states **Ready**, **NotReady**, and **Unknown** belong in State timeline/Status history, not arbitrarily converted into three latency buckets. Conversely, a multi-bucket latency histogram is a natural heatmap input.

## 3. Choose the Right Data Before Choosing Colors

A heatmap cannot be read accurately if its author does not know **what each cell's data represents**. Three common forms exist:

1. **Raw observations:** each request/log/trace has a timestamp and a value like `duration_ms`. The backend or Grafana must **bucket** observations in two dimensions.
2. **Bucket counts:** the backend already returns **non-overlapping** buckets with observation counts per bucket for each interval.
3. **Cumulative histogram buckets:** systems like Prometheus classic histograms return cumulative `le` series. You must handle **cumulativeness** properly rather than plotting each `le` bucket as an independent count.

### 3.1. Classic Prometheus Histogram Data

A classic histogram for request duration typically provides:

- `http_request_duration_seconds_bucket{le="0.1"}`: total requests observed since start with latency **≤0.1 s**.
- `..._bucket{le="0.3"}`: total requests with latency **≤0.3 s**.
- `..._bucket{le="1"}`: total requests with latency **≤1 s**.
- `..._bucket{le="+Inf"}`: total requests of all latencies counted.
- `_sum` and `_count` series serve total duration and observation count; they **do not** replace buckets when viewing distribution.

In Prometheus, classic `_bucket` metrics are usually **counters**. Use `rate()` or `increase()` to compute change over a window before turning them into a heatmap, instead of coloring a cumulative counter growing since application startup.

Example **cumulative rate by threshold**:

~~~promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{service="checkout"}[5m]
  )
)
~~~

This expression returns the rate of requests/second **with latency ≤ each `le` value**, **not yet** the rate of each **non-overlapping band**. To display a correct heatmap, use the **Format as Heatmap / histogram buckets data mode** of the Grafana–Prometheus plugin if supported by your version, and verify how the plugin converts cumulative buckets into cell distributions. If the pipeline/plugin does not convert automatically, compute the **difference between consecutive cumulative buckets** using a suitable conversion mechanism before relying on cell numbers.

**Do not apply a manual difference a second time** if the plugin already handles cumulativeness, as that transforms the data **twice**. Check Query Inspector and cell legends to verify each cell genuinely represents one band.

### 3.2. Illustrating Why Cumulative Buckets Must Become Bands

Suppose data in a 5-minute window is:

| Boundary `le` | Cumulative requests `≤ le` | Exclusive band requests |
|---|---:|---:|
| 0.1 s | 10 | 10 in (0, 0.1] s |
| 0.3 s | 25 | 25 − 10 = **15** in (0.1, 0.3] s |
| 1 s | 38 | 38 − 25 = **13** in (0.3, 1] s |
| +Inf | 40 | 40 − 38 = **2** in (1, +Inf) s |

**True total:** 10 + 15 + 13 + 2 = **40 requests**.

If you treat the four cumulative numbers 10, 25, 38, 40 as four independent bands and add them, you get **113** — counting the same request across multiple buckets. No matter how attractive the color palette, that heatmap would be wrong.

Some systems use **native histograms** instead of classic `_bucket`. Bucket structure and direct visualization support depend on Prometheus, Grafana, and plugin versions. Do not assume classic histogram queries in examples apply verbatim to native histograms.

### 3.3. Rate and Count Must Be Explicitly Labeled

Both expressions below relate to histograms yet have **different units**:

~~~promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
)
~~~

~~~promql
sum by (le) (
  increase(http_request_duration_seconds_bucket{service="checkout"}[5m])
)
~~~

`rate` returns **requests/second** by cumulative bucket over 5 minutes; `increase` returns **estimated request count** over 5 minutes and may contain decimals due to extrapolation. Both require proper conversion from cumulative buckets to exclusive bands if colors are meant to represent individual bands.

If you need to compare **actual counts across nearly independent intervals**, pick a **query step** aligned with the `increase` window and inspect time buckets. For example, `increase(...[5m])` evaluated with a 1-minute step produces **overlapping 5-minute windows**; it does not make each cell an independent five minutes.

## 4. Choosing Color Scales: Linear, Square Root, Logarithmic

A color scale translates **cell values** into color intensity. Always read the legend: does dark color mean **many observations**, **high rate**, or another quantity? In Grafana, options like **Color scheme**, **Color scale**, and **Color range/min/max** may vary in name/location by version.

### 4.1. Linear — Easy to Interpret When Values Are Not Heavily Skewed

**Linear** maps color intensity proportionally to cell value. If display bounds run from 0 to 100, cell 50 sits midway up the scale and cell 100 sits at the top.

Suitable when:

- Cell counts do not span many orders of magnitude.
- Viewers need to compare **absolute** increases and decreases.
- One dashboard uses fixed color bounds across panels to compare periods.

**Pitfall:** if the 0–100 ms bucket has 50,000 requests while the >1 s bucket has only 3 requests, a 0–50,000 linear scale can make the 3-request cell virtually indistinguishable from an empty cell.

### 4.2. Square Root — Increases Visibility of Small Cells

A **Square root (sqrt)** scale compresses large values, making sparse cells stand out better than linear, without compressing as aggressively as log across multi-order-of-magnitude gaps.

For example, under square-root normalization, the visual jump between 1 and 16 does not scale linearly as 1 vs. 16 does in Linear. Underlying values **do not change**; only the color-mapping function changes.

Suitable for exploring bands with many low-count buckets **while keeping a steady progression feel**. However, if viewers do not know sqrt is active, they may assume linear proportionality. Label the legend clearly.

### 4.3. Logarithmic — Revealing Rare Tails Across Orders of Magnitude

A **Logarithmic** scale highlights relative jumps across orders of magnitude, such as 1 → 10 → 100 → 1,000 observations. It fits when most requests are fast and abundant, yet a handful of slow requests still matter.

Example bucket distribution:

| Latency band | Requests | With Linear 0–50,000 | With Log |
|---|---:|---|---|
| 0–100 ms | 50,000 | Darkest | Dark |
| 100–300 ms | 4,000 | Much lighter | Clearly distinct |
| 300 ms–1 s | 100 | Very faint | Still recognizable |
| >1 s | 3 | Near background | Visible |

**Point to verify:** mathematical log is **undefined at 0**. Grafana/plugins may render 0 cells with a special color, omit them, clamp to a floor, or apply internal rules. Never assume **no data**, **0 observations**, and **1 observation** render identically. Inspect tooltips, legends, and zero/empty cell behavior when enabling a log scale.

### 4.4. Quick Decision Table

| Question to answer | Starting color scale | Why |
|---|---|---|
| Traffic varies 20 → 80 events/bucket | **Linear** | Absolute magnitude is intuitive |
| Buckets range from 1 → a few hundred | **Square root** | Balances visibility of small and large cells |
| Fast bucket has 100,000; tail >2 s has 1–10 | **Logarithmic** | Rare buckets are not completely buried |
| Need to compare last week vs. this week | **Fixed color bounds** with consistent scale | Same color carries the same meaning across charts |

No single color scale is always right. Learners should test at least **two scales** on the **same query, time range, and color bounds** and read tooltip values. Changing scale changes only **how it looks**, never turning slow requests into fast ones.

## 5. Choosing Color Palettes and Color Semantics

### 5.1. Sequential Palette When Data Increases Unidirectionally

For **non-negative** counts, rates, or densities, a **sequential** palette (light → dark in one direction) is usually easiest to read: more observations map to stronger color. Avoid arbitrarily picking a red–yellow–green spectrum that makes viewers read red = danger and green = safe when **color actually only measures frequency**.

For instance, a low-latency bucket with huge request volume can appear darkly colored; that **may actually be a good sign** because most requests are fast. Using a bright red palette for high values can mislead on-call engineers into thinking the system is failing.

### 5.2. Diverging Palette When a True Neutral Point Exists

A **diverging** palette separates two directions around a midpoint, fitting **signed quantities with a 0/target baseline**, such as post-minus-pre latency difference or deviation from baseline. It is **not the default choice** for per-bucket request counts, which start at 0 and grow in one direction.

To visualize **percentage change vs. baseline**, write a query or transformation computing that signed value and label the legend clearly. Do not arbitrarily map counts onto red–blue and call it “hot/cold” without a baseline reference.

### 5.3. Readability and Audience

- Choose a palette with **clear contrast** on both light and dark themes; test in the theme your ops team uses.
- Prefer color scales distinguishable from a distance or in screenshots, without relying solely on red–green contrast.
- Always enable **tooltips showing real values**, bucket, timestamp, and unit.
- Place a **legend** beside the chart so viewers do not have to guess color values.
- Keep palette and light → dark direction consistent across panels being compared.

**Color is quantitative encoding**, not an alert rule. To alert on p95 exceeding an SLO, implement dedicated queries, thresholds, alerting, and verification procedures; relying solely on a patch of color risks missing a small number of critical requests.

## 6. Color Min, Max, and Value Bounds: Do Not Let Auto-Scaling Mislead

A common reason two heatmaps are hard to compare is **auto color range**: Grafana automatically selects min-to-max bounds per panel and time range.

### 6.1. Example: Auto-Scaling Makes Identical Colors Hide a 10× Data Difference

| Panel | Largest cell count | With auto max | Darkest cell |
|---|---:|---|---:|
| Before change | 100 | 100 | 100 observations |
| After change | 1,000 | 1,000 | 1,000 observations |

Both cells can share the exact darkest color because **each panel normalizes independently**, even though actual values differ **10-fold**. This is not a data source bug; it is rendering under different color bounds.

When the goal is **absolute comparison across environments or periods**, use the **same calculation**, **same buckets**, **same color scale**, **same suitable min/max**, and note if values are clamped at the color limit.

### 6.2. When Should Color Min/Max Be Fixed?

- **Comparing two periods** before/after deployment, when expected observation volume stays in a stable range.
- **Multi-cluster dashboards** where on-call engineers expect one color to represent the same load level.
- **Periodic reports** requiring reproducible visual appearance across periods.

**Do not set color max arbitrarily too low:** if every cell from 200 to 20,000 hits maximum color, viewers cannot distinguish big increases. Check **color saturation** and explicitly annotate “values ≥ max share the top color” if needed. Conversely, setting max too high can wash out most of the heatmap.

### 6.3. Should You Normalize by Traffic?

Sometimes the question is not “how many requests fell into this latency band?” but “what **share** of requests fell into this latency band?”. When traffic rises from 100 req/s to 1,000 req/s, a **count** heatmap changes dramatically even if relative distribution is unchanged.

If your backend and pipeline support computing **per-window share**, a complementary reading is:

`bucket share = observations in disjoint bucket / total observations in the same window`.

Disjoint bucket shares in one window sum to **100%** when all buckets are included and the denominator exceeds 0. This is a **different quantity** from count, so explicitly label unit `% per bucket`, document handling of zero-request windows, and verify plugin support for normalized data. Do not switch color units to 100% and claim the query itself was normalized.

## 7. Choosing the X-Axis: Time, Timezone, and Cell Width

### 7.1. Timezone Changes Labels, Not the Actual Instant

The X-axis in a time heatmap typically renders dashboard time or Browser time, per Grafana settings. An event at `2026-12-08T03:15:00Z` may appear as **10:15** in `Asia/Ho_Chi_Minh`. Both views mark the same instant, assuming source data was ingested with valid timestamps.

When investigating cross-service issues or sharing heatmap screenshots across timezones, state **UTC time range with explicit offset**. An event given a wrong timezone by a log parser at the source will not fix itself just by switching the dashboard to UTC.

### 7.2. Time Bucket and Query Step Are Not Automatically Identical

With Prometheus histograms, distinguish:

| Concept | Example | Meaning |
|---|---|---|
| **Scrape interval** | 15 s | Interval at which Prometheus collects counter samples |
| **Range window** | `rate(...[5m])` or `increase(...[5m])` | Data window used to compute one distribution snapshot |
| **Query step** | 1 minute or 5 minutes | Interval between evaluation timestamps of the distribution snapshot |
| **Heatmap X bucket** | One cell per time interval on X-axis | How time is grouped or displayed after query results arrive at the panel |

If query step = 1 minute while range window = 5 minutes, each time column can depict **overlapping sliding windows**. Reading five consecutive columns as five independent intervals **double-counts data**.

When nearly independent time buckets are needed, align step with window width and check how the panel groups results. Also check **Max data points**, **Min interval**, retention, and data source downsampling.

### 7.3. Overly Long Time Ranges Hide Rare Bursts

A 30-second latency burst in a “Last 30 days” heatmap can be blurred or lost inside wide time buckets. When an anomalous dark/red band appears:

1. Zoom into a narrow window around the incident on the dashboard or switch to **Explore**.
2. Keep the same query and check step and range window.
3. Inspect actual request counts, not just color shape.
4. If needed, open matching logs/traces near the timestamp to verify root cause.

Do not conclude “there is no latency tail” if resolution is too coarse or the backend downsampled the data.

## 8. Choosing the Y-Axis: Units, Scale, and Bounds

In a latency heatmap, the Y-axis shows the **measured value** or **bucket boundaries**, not request counts; request counts live in **color**.

### 8.1. Units Must Match the Source Metric

A classic histogram named `http_request_duration_seconds_bucket` usually indicates `le` bounds are in **seconds**. A bucket `le="0.3"` means **≤0.3 seconds = 300 ms**, not 0.3 milliseconds.

Set **Y-axis unit** to `seconds` or use an appropriate display conversion. If converting data to milliseconds, ensure **both values/bucket boundaries and labels** are converted consistently. Changing only the axis label from “s” to “ms” does not convert the underlying numbers.

### 8.2. Linear Y-Axis

A linear Y-axis reflects **absolute** differences: the visual gap from 0.1 s to 0.2 s equals that from 0.9 s to 1.0 s.

Suitable when:

- Data lies in a relatively narrow range.
- SLOs use an absolute threshold like 300 ms or 1 second.
- Viewers want to compare `+100 ms` shifts uniformly across bands.

**Limitation:** if buckets span 1 ms to 60 seconds, most of the 1–300 ms range gets compressed against the bottom and becomes unreadable.

### 8.3. Logarithmic Y-Axis

A logarithmic Y-axis spaces levels evenly by **ratio**, e.g., 0.01 → 0.1 → 1 → 10 seconds. It allows viewing both very fast requests and an extreme slow tail on one chart.

**Do not equate Log Y-axis with Log color scale.** They are independent options:

- **Logarithmic Y:** changes spacing of **latency levels** on the vertical axis.
- **Logarithmic color:** changes mapping of **a cell's observation count** to color.

You can use Log Y with Linear color, Linear Y with Log color, or both, depending on the question. Under log Y, values **≤0** have no standard logarithmic position; plugins may handle them specially, hide, or clip them per config. Inspect the zero bucket/invalid values and how they render in your actual version.

### 8.4. Y Min/Max and Hidden Tails

If the Y-axis shows only 0–1 second, requests slower than 1 second **may not be fully visible** depending on how buckets/axis are clipped, even though they matter most for incidents. Even if an SLO dashboard threshold is 500 ms, keep enough Y range to observe the **tail above threshold**, such as up to 5 seconds when the system has matching data.

You do not need an infinite Y max: pick a range wide enough to reveal the tail under investigation and state display limits clearly. For the `+Inf` bucket, it is an **unbounded upper bucket**, not an arbitrary huge number on the axis. Check how the panel renders open-ended buckets and label legend/title clearly.

### 8.5. Fixed Bucket Boundaries for Comparisons

Some Prometheus histograms are instrumented with illustrative bounds such as:

~~~text
0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, +Inf (seconds)
~~~

This list is **illustrative**, not guaranteed to match your schema. Bounds are not evenly spaced linearly. To compare staging and production with heatmaps, check whether they share the **same bucket boundaries**. If two sources define different buckets, heatmap shapes can differ due to instrumentation layout rather than actual latency changes.

**You cannot recover exact request positions inside a wide bucket** from a classic histogram. Adding more colors, interpolating axes, or increasing display resolution does not turn a 0.5–1 s bucket into exact raw measurements.

## 9. Hands-On in Grafana: From Histogram to a Trustworthy Heatmap

### 9.1. Prerequisites

Prepare Grafana with dashboard edit permissions and a working **Prometheus data source**. A sample app or service should already instrument `http_request_duration_seconds_bucket` or an equivalent metric. If the lab only has Prometheus self-scrape without app latency histograms, you can practice UI settings using the **TestData** source with a suitable distribution scenario if supported by your plugin, without claiming that heatmap proves real checkout latency.

**Version note:** heatmap creation menus, data format option names, classic/native histogram handling, and y-bucket mapping can differ across Grafana OSS, Enterprise, Cloud, or versions. Below is a **goal-oriented verification workflow**, not a guarantee that every UI button sits in one fixed place.

### 9.2. Step 1 — Check the Histogram in Explore

Select Prometheus, set time range **Last 1 hour** or a range containing actual data, and run:

~~~promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{service="checkout"}[5m]
  )
)
~~~

Verify:

1. Returned series have **`le` labels forming ordered numeric bounds**, possibly with `+Inf`.
2. Cumulative bucket values are **non-decreasing as `le` grows** (ignoring minor arithmetic noise/broken metrics). Large drops require inspecting instrumentation, label aggregation, or data.
3. Data exists in the selected range; if No data, try the actual metric name and verify targets and service labels.
4. Query semantics represent **cumulative rate per second**, not yet counts in disjoint bands.

### 9.3. Step 2 — Create the Heatmap

1. In the lab dashboard, click **Add visualization**, choose Prometheus and the **Heatmap** visualization.
2. Use the verified `sum by (le) (rate(...[5m]))` query, or `increase` if you want **counts per window**.
3. If supported by your plugin version, select **Format as: Heatmap** or the matching **time series histogram buckets** input mode; avoid **Calculate from raw observations** when input is already cumulative buckets if that mode would mistakenly re-bin cumulative totals as raw observations.
4. Confirm the **Y-axis** is parsed as latency intervals from `le`, rather than randomly ordered series names.
5. Confirm each cell shows **non-cumulative bucket count/rate** after plugin conversion. When unsure, check one time column manually against the cumulative differencing in section 3.2.
6. Set title `Checkout — Latency distribution` and Description: “X-axis: time; Y: latency seconds; color: requests/s per latency bucket from 5m histogram rate” (or “requests/5m” if using increase).

**Expected result:** at each timestamp, multiple buckets cluster near common latency; when the tail grows, cells higher on Y appear or darken. If the panel shows only a single line or unordered `le` strings, stop and fix **data format/histogram conversion** before tweaking colors.

### 9.4. Step 3 — Test Three Color Scales on the Exact Same Dataset

Keep the query, time range, y-buckets, and calculation settings unchanged:

1. Select **Linear**; observe the color of low-count cells.
2. Switch to **Square root**; check whether the tail becomes clearer.
3. Switch to **Logarithmic** when skew is large; inspect zero/no-data rendering and read a few cell tooltips.
4. Record for each scale how a cell with 10 observations vs. 1,000 observations looks in color; **tooltip numbers must stay identical**.

A “good” color scale is one that answers the current question **while staying faithful to the numbers**; not the one making the dashboard flashiest.

### 9.5. Step 4 — Test Linear Y and Log Y Axes

Keep colors fixed, and test:

- **Y Linear** to inspect absolute latency differences around 100–500 ms.
- **Y Logarithmic** to view 10 ms, 100 ms, 1 s, and 10 s together.

Check where buckets `≤0.1`, `≤1`, and the tail sit. Choose proper **seconds** units and verify labels tell viewers this is request latency rather than request count.

### 9.6. Step 5 — Lock Ranges for Comparison

Duplicate the panel in the same lab or compare two time periods with data:

1. Set **identical query**, bucket boundaries, and Y-axis.
2. Set **identical color scale**, and **color min/max** for absolute comparison.
3. Pick time ranges of equal **length**, with matching window/step where possible.
4. Record **tooltip values for several cells**, not just visual color.
5. Note any clamped/saturated cells if fixed color max is below actual peaks.

**Sanity check:** if one panel displays 500 requests/5m and the other displays requests/s, matching colors or Y-axes **do not make them comparable**. Unify color units first.

## 10. Remembering the Relationship Between Heatmap and p95

A Heatmap shows the **distribution**, whereas p95 is a **single summary statistic** extracted from that distribution. A classic histogram can estimate p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

In classic histograms, `sum by (le)` merges bucket rates across the service, and `histogram_quantile` uses bucket boundaries to **estimate** p95; accuracy depends on bucket boundaries. For native histograms, syntax can differ. Never compute p95 by averaging per-pod p95 values; aggregate histograms/buckets semantically first.

| Question | What Heatmap answers | What p95 Time series answers |
|---|---|---|
| Are most requests fast or slow? | Inspect density across latency bands | Only gives the threshold below which 95% of samples lie (estimated) |
| Is there a small subgroup >2 s? | Can reveal rare tails if scale/buckets are sensitive | p95 may not move if the tail is under 5% |
| When did the distribution skew? | Compare color/Y-band shifts over time | Shows when p95 changed |
| How many requests are in the tail? | Can read bucket count/rate if queried properly | Does not directly report tail count |
| Which exact request was slow? | Does not supply request IDs from aggregated histograms | Does not supply request IDs; requires logs/traces with context |

For example, 1% of requests taking 5 s can leave p95 low if 95% of requests are much faster. A Heatmap with a good scale and tail-covering buckets makes that rare group visible. Yet **a heatmap also cannot recover request IDs**; finding which request slowed down requires linking other telemetry.

## 11. Drilldown When a High-Latency Band Appears in the Heatmap

Suppose the `checkout` heatmap suddenly develops many cells in 1–5 s near **2026-12-08T03:15:00Z**. This is a **hypothetical** scenario to practice the workflow:

~~~mermaid
flowchart TD
    H[Heatmap gains 1–5 s bucket cells] --> T[Lock UTC time,<br/>data source, units, and color scale]
    T --> P[Explore Prometheus:<br/>request rate, error rate, and p95]
    P --> L[Explore Loki:<br/>filter timeout logs in same window]
    L --> I{Related trace ID found?}
    I -->|Yes| TR[Tempo: open trace by ID]
    I -->|No| S[Tempo: search traces by service/time<br/>if Search/TraceQL supported]
    S --> TR
    TR --> C[Check slow spans, dependencies,<br/>errors, and timing match]
~~~

### 11.1. Cross-Check Metrics First

Check request volume to distinguish a **load spike** from a **latency distribution shift**:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

If an HTTP status counter exists:

~~~promql
sum(
  rate(http_requests_total{service="checkout",code=~"5.."}[5m])
)
~~~

These expressions return data only when matching instrumentation and labels exist. `HTTP 5xx rate` is in **requests/second**, not error percentage %. For %, divide by total requests/s and guard against zero denominator.

### 11.2. Open Logs for the Exact Interval

Choose Loki in Explore, keeping the time range around the anomalous instant, for example:

~~~logql
{service_name="checkout"} |= "timeout"
~~~

If Loki has not ingested logs or the service lacks a `service_name` label, results may be empty. Do not infer “no timeouts happened” simply from a wrong label filter or time range. Read UTC timestamps and `trace_id` from real log entries.

### 11.3. Open a Specific Trace

If logs contain a trace ID and Tempo ingested the trace, open the trace waterfall to find **slow spans** and corresponding dependencies. When no trace ID is present, search via TraceQL by resource attribute:

~~~traceql
{ resource.service.name = "checkout" }
~~~

TraceQL/search capabilities depend on version, config, and permissions. Links from Loki → Tempo, metric exemplars → traces, or correlations can speed up investigation, but require **trace context**, data source UIDs, and proper query permissions. A Heatmap by itself does not create or store trace IDs.

## 12. Common Configuration Errors

| Symptom | Common cause | How to verify |
|---|---|---|
| Heatmap steadily darkens over time | Using raw `_bucket` counters | Apply `rate`/`increase` over a window before plotting distribution |
| Sum of buckets far exceeds total requests | Adding **cumulative** `le` values as disjoint buckets | Subtract adjacent buckets unless the plugin converts automatically |
| 3-request tail cell invisible | Linear color scale dominated by a 50,000 cell | Try sqrt/log, read tooltips; keep legend clear |
| Same dark color across two heatmaps despite 10× traffic difference | Panels use different **auto color max** | Fix color scale/min/max for absolute comparison |
| “Lots of red” read as bad latency | Color encodes **count**, not severity | Use a sequential palette, read Y-axis/legend |
| Tail >1 s disappears | Y max 1 s or histogram lacks detailed buckets | Check limits, bucket bounds, and input distribution |
| Y-axis shows 0.3 while labeled ms | Metric is in **seconds**, only unit label changed | Fix unit/conversion expression properly |
| Low-latency buckets stack at the bottom | 1 ms–60 s span on Linear Y | Try Log Y or intentionally narrow display range |
| Zero cell and no-data cell look identical | Zero/null and Log color scale handled differently per plugin | Inspect tooltip, missing-data behavior, and source metrics |
| Heatmap shows repeated identical columns for minutes | `increase[5m]` evaluated every 1 minute, overlapping windows | Compare query step vs. range window; do not treat columns as independent buckets |
| This week's heatmap looks smoother than last week's | Different step, x-bucket width, or downsampling | Compare Max data points, range, step, retention |
| Changing colors does not change p95 | Edited visualization only, not underlying data | Expected behavior; verify raw query |
| Only admins see heatmap data | Different data source/backend permissions | Check RBAC, query permissions, and tenant |
| Cross-environment comparison invalid | Different metric/bucket schema, rate window, or units | Standardize measurement and config before comparing |
| No data in heatmap while another chart shows p95 | Heatmap Format/labels `le` unrecognized or different metric | Check Explore, data frames, Query inspector, and plugin support |

## 13. Inspecting with Query Inspector and Raw Values

When a heatmap's shape looks suspicious, check in this order:

1. **Data source:** correct Prometheus UID, environment, tenant, and query permissions.
2. **Metric and labels:** does the histogram metric actually have `le`? Are values in seconds or ms?
3. **Query expression:** using `rate`, `increase`, or raw counter? Grouping dimensions like instance, service, route properly without mixing tenants?
4. **Data format:** is the plugin interpreting series as **cumulative buckets** or **exclusive bucket counts**? How many times was conversion applied?
5. **Time range and step:** are UTC range, rate window, query step, and x-bucket size compatible?
6. **Y-axis:** do linear/log, min/max, units, and bucket bounds hide the tail?
7. **Color scale:** do linear/sqrt/log, color min/max, palette, and zero/no-data handling distort comparisons?
8. **Raw values:** open **Inspect → Query/Data** or **Query inspector** per version, check responses/frames and tooltips; verify one band against the illustrative bucket calculation.

Do not share raw inspector requests/responses if they expose sensitive endpoints, tenants, internal labels, or tokens. When filing an investigation ticket, attach the **sanitized query**, UTC time range, heatmap screenshot with color scale, and a few **raw cell values**.

## 14. Applied Exercises

### Exercise A — Reading Axes and Color Accurately

A Heatmap has time on X, latency (s) on Y, and color legend **requests/5m**. A cell at `0.3–1.0 s` at 14:10 has value `80`.

**Question:** what does the number 80 mean? Does it mean p95 = 80 or 80 ms?

**Guided answer:** 80 is the **request count (or estimated count) in the 0.3–1.0 second latency band for that time window**. It is **neither** a percentile nor a latency of 80 ms.

### Exercise B — From Cumulative to Independent Buckets

In a window, a cumulative histogram has:

| `le` | Cumulative value |
|---|---:|
| 0.1 | 12 |
| 0.3 | 30 |
| 1 | 45 |
| +Inf | 50 |

Compute observation counts in each band.

**Answer:** 0–0.1 s = **12**; 0.1–0.3 s = **18**; 0.3–1 s = **15**; over 1 s = **5**. Total is **50**, not 137. If returned data is already disjoint buckets, **do not** subtract again.

### Exercise C — Why Linear Color Hides Failures

The fast bucket has 25,000 requests, while the >2 s bucket has 4 requests. The panel's linear color scale runs from 0 to 25,000.

**Task:** name two ways to improve tail visibility and one mandatory step to avoid misreading.

**Guidance:** try **sqrt/log color scale**, narrow the analysis range, or add a panel focused on the tail; always **read tooltips and legends** so you neither equate dark color with severity nor turn “4 requests” into an unsupported percentage.

### Exercise D — Are Two Heatmaps Truly Comparable?

Panel A uses `increase(...[5m])`, step 5 minutes, auto color max 100. Panel B uses `rate(...[5m])`, step 1 minute, auto color max 20.

**Question:** can you compare the darkest cell of both panels to conclude B has fewer requests than A?

**Guidance:** **no**. A uses **requests/5m** with 5-minute spaced snapshots; B uses **requests/s** with overlapping sliding windows and a different color max. Standardize units, query semantics, window, step, buckets, and color scales.

### Exercise E — Choosing Linear Y or Log Y

An application has latency histograms spanning 5 ms to 20 s. On-call engineers must see both the common cluster below 100 ms and very slow requests >5 s.

**Guidance:** try a **Logarithmic Y-axis** if supported by the plugin, set proper bounds, and keep units/legend clear. Check how the plugin handles the 0/`+Inf` bucket. Color scale is an **independent choice**, either linear or log depending on the count distribution.

### Exercise F — Heatmap Drilldown

The checkout heatmap shows a 1–5 s band rising from 03:10 to 03:20 UTC, yet the p95 latency Time series barely moves.

**Question:** list at least four checks before concluding “Grafana is broken”.

**Guidance:** verify bucket counts are non-cumulative, color scale and axes are right; check what percentage of traffic sits in the tail, time range/step/window, and that p95 is computed properly from the histogram; open Loki to check timeouts in the same hour and Tempo for slow traces if instrumentation/trace IDs exist.

### Lesson Completion Checklist

- [ ] Can explain X-axis, Y-axis, cell values, and color legend of a heatmap.
- [ ] Distinguishes classic histogram **cumulative buckets** from exclusive band observation counts.
- [ ] Knows how to use `rate`/`increase` on histogram counters and label color units properly.
- [ ] Compared Linear, Square root, and Logarithmic color scales on the same data.
- [ ] Distinguishes **Log Y-axis** from **Log color scale**.
- [ ] Checks color min/max when comparing two heatmaps; recognizes saturation and auto-scaling.
- [ ] Verifies Y unit, bucket boundaries, `+Inf`, and display bounds so tails are not hidden.
- [ ] Distinguishes time step, window, and x-bucket when reading time columns.
- [ ] Knows how to check zero/no-data, Query inspector, and pivot to Explore/Loki/Tempo when needed.

## 15. Official References

- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — State timeline visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/state-timeline/).
- [Prometheus — Metric types: histograms and summaries](https://prometheus.io/docs/concepts/metric_types/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Grafana — Loki LogQL](https://grafana.com/docs/loki/latest/query/).
- [Grafana — Tempo TraceQL](https://grafana.com/docs/tempo/latest/traceql/).

**Key takeaway:** reading a heatmap requires knowing **what color encodes**, **which quantity's bands form the Y-axis**, **which window each time column represents**, and **whether buckets are cumulative**. Linear/sqrt/log, color bounds, Y scale, and axis limits highlight different features without **altering the truth of the data**. Verify raw values, units, and histogram structure before concluding incident root causes.
