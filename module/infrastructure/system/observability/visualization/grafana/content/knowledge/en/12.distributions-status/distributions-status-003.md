# Using Heatmaps to Represent Distributions Changing Over Time

When a service starts slowing down, a p95 latency chart may jump from 300 ms to 1,500 ms. However, **a single p95 line** does not tell you what happened across all requests: did every request slow down, is only a small subgroup very slow, or did two clusters of fast and slow requests appear simultaneously? A **Heatmap** helps reveal how values are **distributed across bands** and **shift across time intervals**.

This lesson belongs to the **Distributions and Status** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Within the module scope, Grafana uses Explore, panels, variables, transformations, metrics–logs–traces linking, permissions, and provisioning to investigate incidents using data from Prometheus, Loki, Tempo, or compatible sources. Here we focus on **Heatmaps for measurement distributions over time**, especially request latency; at the same time, we learn how to inspect data types and choose the right visualization rather than simply picking an attractive colorful chart.

After this lesson, you can:

- Explain the three dimensions of a Heatmap: **time**, **value band**, and **intensity/observation count**.
- Distinguish Heatmap from Time series, static Histogram, Stat, State timeline, and Status history.
- Recognize **cumulative** Prometheus histogram buckets and distinguish them from **counts per individual band**.
- Configure a Heatmap with axes, units, intervals, color palette, and filters that help on-call engineers read it accurately.
- Read signals of distribution shifts, long tails, bimodal shapes, missing data, and fluctuations caused by sample size.
- Use Heatmaps alongside request rate, error rate, logs, and traces to form investigation hypotheses.
- Test and document a reproducible Heatmap without masking data errors through smoothing.

## 1. What Question Does a Heatmap Answer?

Imagine observing the **latency of the checkout service** over 15 minutes. If you plot a p95 Time series, each timestamp collapses into a single representative number. If you plot a Heatmap, each time column has multiple cells corresponding to different latency bands; color indicates how many observations fall into each band (or the corresponding density/ratio, depending on how data is normalized).

| Dimension | Meaning | Example |
| --- | --- | --- |
| **X-axis** | Time bucket/interval | 10:00–10:05, 10:05–10:10, 10:10–10:15 |
| **Y-axis** | Bucket/band of the measured quantity | 0–100 ms, 100–300 ms, 300 ms–1 s, over 1 s |
| **Cell color** | Data intensity at the **intersection** of time × band | 25 requests with latency over 1 s during 10:05–10:10 |

Importantly: **color has no single default unit**. It can represent request count, observations/second, density, or percentage after processing. You must read the title, legend, and input semantics before drawing conclusions.

### Numerical Example Before Coloring

Suppose the following data is the **actual number of requests in each band**, grouped into **non-overlapping** intervals with complete coverage. This is not production data:

| Latency band | 10:00–10:05 | 10:05–10:10 | 10:10–10:15 |
| --- | ---: | ---: | ---: |
| 0–100 ms | 130 | 100 | 135 |
| Over 100–300 ms | 70 | 80 | 75 |
| Over 300 ms–1 s | 20 | 40 | 18 |
| Over 1 s | 5 | 25 | 7 |
| **Total requests** | **225** | **245** | **235** |

A Heatmap built from this table will show the **over 1 s** cell clearly darker during **10:05–10:10**. Total traffic only rose from 225 to 245 across five-minute intervals; therefore higher request volume cannot explain the entire change. In this example, the **share of requests over 1 s** jumped from about 2.2% to 10.2%, then returned to about 3.0%.

Thus the next question becomes: **which requests were slow, on which route/region, and what coincided with the start of the incident?** A Heatmap detects distribution characteristics; it does not automatically pinpoint root cause.

### A Visual Workflow Model

```mermaid
flowchart LR
    A["Per-observation request latency"] --> B["Group into time intervals"]
    B --> C["Group further into latency bands"]
    C --> D["Count or compute density per cell"]
    D --> E["Heatmap: X=time, Y=latency, color=intensity"]
    E --> F["Select anomalous region to drill down"]
    F --> G["Prometheus metrics / Loki logs / Tempo traces"]
```

## 2. When to Choose a Heatmap, and When Not To

| Visualization | Best for the question | Limitation when used in the wrong context |
| --- | --- | --- |
| **Heatmap** | How do distributions of latency, payload size, or job duration change over time? | Requires sufficient data and valid buckets; hard to inspect exact values of individual requests |
| **Time series** | When did p95, p99, request rate, or error rate increase? | Percentile lines can hide bimodal clusters or distribution tails |
| **Histogram** (not emphasizing time axis) | What is the distribution of a quantity over **one selected interval**? | Does not clearly show when the distribution changed |
| **Stat/Gauge** | What is a single KPI or current status? | Discards distribution shape and fluctuations |
| **Table** | Compare multiple attributes across services/routes/regions? | Does not easily show full distribution over time |
| **State timeline/Status history** | When did discrete states (Healthy, Warning, Critical, Deploying) change? | Not a replacement for a Heatmap of continuous latency values |
| **Logs/Trace view** | What happened inside one specific event/request? | Does not automatically show statistical distribution of all traffic |

In the **Distributions and Status** chapter, avoid conflating Heatmap with **State timeline**. A Heatmap can have multiple latency bands active simultaneously at the same timestamp; a State timeline typically presents states per entity or state series. A “red” color on the two charts can mean completely different things: **many samples in one band** versus **a critical state**.

**Practical rule:** choose Heatmap when you need the **distribution shape** over time. When you only want to know whether p95 breached an SLO, Time series and alerting can be more direct; once an anomalous distribution appears, open logs/traces to locate concrete requests.

## 3. Which Data Sources Are Suitable for Heatmaps?

A Heatmap needs data indicating **how many observations fall into each value band in each time interval**. Conceptually there are two ways to supply this:

1. **Raw observations:** many numeric values with timestamps, such as individual request latencies. Grafana or an appropriate processing layer performs the binning. Verify that the panel/data source supports the input format and that the data volume is safe to transfer.
2. **Pre-aggregated buckets:** the source returns counts or rates per band over time, such as latency histograms from Prometheus. Ensure **each cell carries the observation count for that exact band**, without confusing it with cumulative counters.

| Source | Data format | What to verify |
| --- | --- | --- |
| **Prometheus** | Classic histogram `_bucket` with `le` label; native histogram if supported by version | Whether buckets are **cumulative** or already converted to non-cumulative; unit and `rate/increase` window |
| **Loki** | Logs containing a parsed duration field or metric queries from logs | Whether raw log lines convert into numeric bucketed data; line limits, sampling/filters |
| **Tempo** | Traces/spans with duration, possibly aggregated via metrics generator or compatible source | Traces are sampled; search results do not automatically form a complete histogram of all requests |
| **SQL/compatible source** | Table grouped by time bucket × value bucket, with count | Time field, lower/upper bounds, count, schema, and timezone |

**There is no rule that selecting the Heatmap visualization automatically turns any log or trace query into a histogram.** The plugin must return data frames structured for the panel you are using. Verify actual results via Explore and Inspect → Data.

## 4. Understanding Prometheus Classic Histograms Before Plotting

Request latency is commonly instrumented with histograms. For a **classic histogram**, Prometheus exposes these time series:

- `http_request_duration_seconds_bucket{le="..."}`: **cumulative counter** of observations with value **less than or equal to** boundary `le`.
- `http_request_duration_seconds_count`: total number of observations.
- `http_request_duration_seconds_sum`: sum of observed values, measured in seconds when duration is in seconds.

Metric names are illustrative; verify that your system actually instruments the metric and which bucket boundaries it defines.

### 4.1. Cumulative Buckets Are Not Counts per Individual Band

In the 10:05–10:10 interval from section 1, consider four boundaries: **0.1 s, 0.3 s, 1 s, +Inf**. The cumulative counts would be:

| Label `le` | Requests with latency ≤ boundary | Meaning |
| --- | ---: | --- |
| `0.1` | 100 | 100 requests with latency ≤ 100 ms |
| `0.3` | 180 | Includes the 100 requests in the previous bucket |
| `1.0` | 220 | Includes the 180 requests ≤ 300 ms |
| `+Inf` | 245 | Total requests in the interval |

To obtain observation counts in **each non-overlapping band**:

```text
0–100 ms:       100
>100–300 ms:    180 - 100 = 80
>300 ms–1 s:    220 - 180 = 40
>1 s:           245 - 220 = 25
```

If you directly color 100, 180, 220, 245 as if they were **four separate bands**, the `+Inf` row will always be darkest because it contains every observation. The Heatmap will be semantically wrong even though every source number is accurate.

**Distinguish two steps:**

1. **Counter over time → increment/rate:** `rate` or `increase` on each `_bucket` series, handling counter resets.
2. **Cumulative buckets by boundary → disjoint buckets:** take differences between consecutive `le` boundaries for the same group/window.

Some Grafana versions and Prometheus plugins offer a query format or data conversion path for Heatmaps (e.g., a **Format = Heatmap** option depending on version capabilities). In that case, **inspect the final data frame** to verify whether cumulative → per-bucket conversion was already performed. Do not subtract a second time if the data source already converted it, nor skip conversion if the panel is receiving cumulative values.

### 4.2. Running a Prometheus Query for Latency Histograms

Suppose `http_request_duration_seconds_bucket` has labels `service`, `environment`, `instance`, and `le`; use:

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="lab"
    }[$__rate_interval]
  )
)
```

This query returns the **cumulative observation rate per second by `le` boundary** at each evaluation step. It is **not yet** the exclusive observation count in each band. To display it as a Heatmap, select the appropriate formatting/transformation flow for your Grafana version so each colored cell represents **the exact band**.

When Grafana uses a dynamic `$__rate_interval` window, results are smoothed over that window and depend on scrape cadence. After converting to disjoint buckets, if values remain rates, the color unit is **observations/second in each band**, not request count inside a time cell.

If you need the **estimated observation count in a window**, you can try:

```promql
sum by (le) (
  increase(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="lab"
    }[5m]
  )
)
```

Here each series is the **cumulative counter increment by `le` over a 5-minute lookback window**, still requiring conversion to disjoint buckets when plotted per band. Running it as a **Range** query every minute produces **overlapping** five-minute windows, so do not sum all cells across X and call that total requests for the period. If you need independent time intervals, design corresponding time bucketing at the source/panel and verify against total count over the period.

### 4.3. Choosing a Consistent Label Grouping

If you need a Heatmap **for one service**, use `sum by (le)` after filtering `service`/`environment`. If you want separate Heatmaps per route or region, preserve the matching grouping label and **define clearly which group is shown**; never mix buckets from different groups into one distribution.

Avoid preserving `instance`, `pod`, `path` containing IDs, or high-cardinality labels if the goal is a service-wide Heatmap. Some panels/versions handle multiple histogram groups unexpectedly. Before combining, verify that series share the same units, bucket schema, and aggregation rules.

### 4.4. Cross-Checking with Request Rate and p95

Query for total observations per second:

```promql
sum(
  rate(
    http_request_duration_seconds_count{
      service="checkout",
      environment="lab"
    }[$__rate_interval]
  )
)
```

For a well-formed histogram, the sum of **per-bucket rates** for the same group/window should approximate the rate from `_count` or the `+Inf` bucket. If they do not match, check labels, time window, counter resets, transformations, missing data, and unit conversions.

Query for p95 to place alongside the Heatmap:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

This is a **Time series of estimated p95 latency**, not a data source for reconstructing every Heatmap bucket. A p95 line computed from buckets loses substantial information about distribution shape. You cannot accurately invert a p95 series to recover request counts in each band.

### 4.5. Native Histograms Differ from Classic Histograms

Prometheus supports **native histograms** in compatible configurations/versions. Native histograms do not use the same `_bucket{le=...}` series layout as classic histograms, and Grafana/plugin support may vary across versions.

Do not copy `_bucket` queries verbatim or assume every Heatmap reads native histograms natively. Before designing, check the **actual metric type**, query/backend capabilities, returned data format, and how the deployed visualization converts data into bins.

## 5. Designing the X-Axis: Dividing Time Fine Enough to Catch Incidents

The X-axis typically divides the time range into **time buckets**. A two-minute latency spike will vanish if the dashboard aggregates every observation into a 30-minute cell.

| Purpose | Time range | Time bucket width to try | What to watch for |
| --- | --- | --- | --- |
| Investigating short error spikes | 30–60 minutes | 30 seconds–2 minutes, if data suffices | Sparse cells may appear under low traffic |
| Watching shift trends | 6–12 hours | 2–10 minutes | Balance granularity and cell count |
| Day-over-day comparison | 24 hours | 5–30 minutes | Short spikes may blend into the average |
| Multi-day exploration | 7 days | 15–60 minutes | Check retention, performance, and query load |

These intervals are **illustrative suggestions**, not fixed Grafana defaults. They depend on traffic, scrape interval, panel dimensions, and investigation goal.

### Distinguishing Step from Calculation Window

If Prometheus evaluates `rate(...[5m])` every **1 minute**, each point is computed over **five minutes of history** and windows overlap. The Heatmap X-axis may display one cell per minute, but that does not mean those are new requests occurring solely within that single minute.

Grafana's `$__interval` generally reflects desired resolution; `$__rate_interval` ensures the `rate/increase` window has enough samples in a Prometheus context. **The two variables are not interchangeable.** Swapping one for the other because colors look too faint can alter the statistical meaning.

When sharing results from a Heatmap cell during an incident, record:

1. Absolute **From/To** and timezone.
2. **Step/time bucket** along the X-axis.
3. Query **calculation window**, e.g., `[5m]` or the interpolated value of `$__rate_interval`.
4. **Color unit** and value bucket boundaries.

If changing the time range or widening the panel alters Heatmap peaks, compare these four parameters before concluding the backend returned wrong data.

## 6. Designing the Y-Axis: Which Value Bands Are Meaningful?

The Y-axis must display a **quantity and units** readers understand. For latency, Prometheus data often uses **seconds**, whereas operators prefer reading **milliseconds**. A boundary `le="0.5"` usually means **0.5 seconds = 500 ms**, not 0.5 ms.

### Linear Buckets vs. Logarithmic Buckets

| Division style | Latency band example | Best suited for |
| --- | --- | --- |
| **Linear** | 0–100, 100–200, 200–300 ms, ... | Distributions concentrated in a narrow range where uniform deviations matter |
| **Logarithmic** | 10–20, 20–40, 40–80, 80–160 ms, ... | Data spanning multiple orders of magnitude |
| **Source-defined buckets** | ≤ 0.1s; ≤ 0.3s; ≤ 1s; +Inf | Classic histograms with fixed boundaries in instrumentation |

With classic histograms, having log-spaced boundaries does not mean you can subdivide between two instrumented `le` values. If the source only has boundaries at 300 ms and 1 s, you **lack the raw data** to see details inside that band. A Heatmap cannot synthesize resolution that was never measured.

**Principle:** choose bins primarily based on **the quantity, SLOs, and observation needs**. If you need to detect requests over 1 s, you need suitable buckets around 1 s. Do not pick log bands just because the Heatmap looks appealing.

### The Last Bucket and the `+Inf` Notation

In classic histograms, the `+Inf` bucket is the **total of all observations**, not requests whose latency equals infinity. Once converted into disjoint bands, the segment above the last finite boundary represents **values greater than that boundary**.

If the Heatmap displays a top band labeled `+Inf`, the legend/description must clarify it is the **overflow tail**, not infinite measurements. For extreme latencies, inspect specific logs/traces for exact values.

## 7. Color and Legend: What Does Darker Mean?

On a Heatmap, color typically encodes the **intensity** of each cell. Without stating units, on-call engineers easily misinterpret it.

### Three Common Intensity Types

| Type | What a colored cell means | Advantage | Caveat |
| --- | --- | --- | --- |
| **Count** | 25 requests fell into the > 1 s band in the time bucket | Reflects scale of impact | High traffic makes many cells darker |
| **Rate** | Average 0.08 requests/s in that band over the calculation window | Easy to compare across valid windows | Must not be mislabeled as 25 requests |
| **Ratio per timestamp** | 10.2% of requests fell in that band during the window | Highlights shifts in distribution shape | With few samples, colors fluctuate easily; inspect traffic alongside |

For latency distributions, **count/rate** answers “how many slow requests occurred”; **normalized ratio** answers “did the percentage of slow requests rise or fall”. These two charts can lead to different operational priorities.

For example: one minute has only 5 requests and 1 very slow request → 20% slow; another minute has 5,000 requests and 100 very slow requests → 2% slow. A **ratio** Heatmap highlights the first minute; a **count** Heatmap highlights the second minute. Both are valid for two different questions.

### Color Palettes and Readability

- Use a color palette with sufficient contrast and a legend clarifying **what color values represent**.
- If a few huge cells wash out the rest, consider a non-linear color scale as supported by the panel, while **explicitly labeling** the scale so viewers do not assume linear progression.
- Distinguish **0 observations** from **no data**. Do not color both identically and imply the service has zero slow requests when the source actually stopped emitting samples.
- Heatmap color thresholds distinguishing high density **are not automatically SLO alerts**. To alert on p95 or error rate, use properly evaluated queries and alert rules.
- For accessibility requirements, do not convey meaning through color alone: include labeled axes with units, legend, tooltip, title, and description.

A good Heatmap tooltip should tell the reader the **time interval, value range, and count/ratio/rate** at the hovered cell. If the tooltip shows only a bare number without units, the panel configuration is incomplete.

## 8. Distribution Signals to Recognize

### 8.1. Upward Distribution Shift

Low-latency bands fade while medium/high bands darken across multiple time buckets. This suggests **many requests became slower**, not just a few outliers. Check downstream dependency latency, CPU, queues, or concurrency; logs/traces evidence is still required for diagnosis.

### 8.2. Emergence of a Long Tail

Most observations stay in low latency, yet cells above 1 s light up briefly. This suggests a **subgroup of particularly slow requests** or retry/timeout cases. Narrow down routes, regions, payloads, or traces with anomalous spans.

### 8.3. Two Dark Bands Simultaneously

If two very different latency regions light up at the same time, **two behavioral clusters** may exist: e.g., cache hits vs. cache misses, small vs. large requests, or two regions with different infrastructure. Do not declare “the system is bimodal” before inspecting how data is grouped and whether traffic mix shifted.

### 8.4. A Nearly Empty Column

Faint or empty columns can stem from **low request volume**, **no events emitted**, **scrape/ingest failure**, **wrong time range**, or insufficient samples for `rate`. An empty heatmap does not prove latency dropped to 0 ms.

### 8.5. Dark Bands Across All Values

When traffic surges, many bands darken together because **total observation count rose**. Inspect request rate and try normalizing distribution ratios per time bucket (if the data flow permits) to see whether **distribution shape** changed or only volume changed.

### Quick Interpretation Table

| Heatmap pattern | Plausible hypothesis | Metrics to cross-check |
| --- | --- | --- |
| Entire distribution moves to higher bands | Many requests are slower | p50/p95, queue depth, downstream latency |
| Only top tail intensifies | A subset of requests has slow outliers | p99, route, trace spans, timeout logs |
| Two separated value regions | Two distinct request classes or infrastructures | Route, region, cache hit/miss |
| All cells darken | Traffic increased or source bucketed differently | Request rate, count, color normalization type |
| Sudden empty cells | Low traffic or lost observations | `up`, `_count`, ingestion/freshness |
| Top band is always largest | Likely plotting cumulative buckets directly | Data frame, `le` labels, bucket conversion |

## 9. Workflow for Configuring a Heatmap in Grafana

Menu names, bucket-sizing options, and pre-bucketed data handling vary across Grafana versions and plugins. The workflow below intentionally emphasizes **verifying results** rather than relying on one specific UI screenshot.

### Step 1 — Define the Question and Input Data

Example: **“Over the last 60 minutes, how did checkout HTTP latency distribution in lab shift?”**

Specify:

- Quantity: request latency, stored in **seconds** from source (or milliseconds if converted properly).
- Grain: one service in one environment; add region/route only when the goal requires it.
- Source: Prometheus classic histogram for checkout, with buckets and sufficient samples.
- Desired intensity: **observations/second per band**, or **observations per time bucket**; do not write vague “density” without defining it.

### Step 2 — Verify the Histogram in Explore

1. Select the right **Prometheus data source** and time range.
2. Run `sum by (le)(rate(...[$__rate_interval]))` from section 4.
3. Inspect `le` values, verifying whether `+Inf` and necessary boundaries exist.
4. Run `_count` or cross-check the `+Inf` bucket to verify totals.
5. Confirm the query does not accidentally mix services/environments/regions.

If no histogram metric exists, **do not fabricate bucket data**. You can propose adding appropriate instrumentation or use a distribution from another source that genuinely has data.

### Step 3 — Create a Heatmap Panel and Select the Data Input Path

Create a new panel and choose **Heatmap**. Then check whether Grafana expects:

- Raw observations requiring **Calculate buckets** inside the panel, or
- **Pre-bucketed** data from the query/plugin (sometimes via a Heatmap format option or equivalent mechanism).

For Prometheus classic histograms, verify **cumulative buckets → non-cumulative buckets** conversion at the data input path. A wrong transformation here invalidates everything rendered afterward.

### Step 4 — Configure Time Buckets and Value Buckets

- Set the X-axis based on time range, point count, and the granularity of change you need to see.
- Set the Y-axis based on latency, original metric boundaries, or panel-supported bucket size.
- Set units: `s`, `ms`, or the right duration unit; check tooltips.
- Do not pick time buckets finer than the data can reliably support just to get more cells.
- Do not try to subdivide instrumented classic histogram boundaries when you only have cumulative counts of coarse buckets.

### Step 5 — Set Color Scale and Supporting Context

Configure legend/tooltip to state **count** or **observations/s** unambiguously. Test different color scales and verify one cell against source data. If you need to highlight slow-request proportions, add a **request rate** panel or an intentional normalized distribution rather than reading absolute color as a ratio.

### Step 6 — Verify Data After Transforms

Open **Inspect → Data** or Query Inspector (if supported by your UI) to confirm:

1. X is proper time; Y is latency bands, not instance names.
2. Bands do not overlap if color is labeled **count/rate per bucket**.
3. Sum across bands matches `_count` for the same service/window.
4. Empty cells, 0s, and query errors display distinctly when their meanings differ.
5. The query saves the right data source UID, variables, and time range.

**Never conclude the configuration is right merely because the Heatmap displays colors.** A panel colored from cumulative buckets can still mislead on-call engineers.

### Step 7 — Add Drilldown

Place the Heatmap beside **request rate**, **error rate**, and **p95 latency** panels. When the latency tail darkens during 10:05–10:10:

- Keep that exact absolute time range when switching to Explore.
- Filter by the relevant route or region if labels support it.
- Open Loki logs to look for timeouts/slow requests; use only real log fields.
- When a log or exemplar provides a Trace ID, open the right Tempo data source to inspect the waterfall.

In some versions, clicking a cell directly to extract time/value filters has limitations; verify how your Heatmap data links behave in practice. Do not guarantee that every Heatmap panel passes exact bucket boundaries on click.

## 10. Technical Mistakes That Make Heatmaps “Pretty but Wrong”

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Plotting cumulative `_bucket{le}` directly as band counts | `+Inf` band is darkest; observations double-counted | Convert to non-cumulative and verify against `_count` |
| Using raw counters instead of `rate/increase` | Color reflects counter lifetime and resets after restarts | Handle counter resets and windows before binning |
| Calling a rate value “request count” | Wrong unit and impact magnitude | Label **observations/s** or use proper count/window |
| Summing overlapping `increase(...[5m])` windows | Double-counts total requests | Use non-overlapping windows or query period totals |
| Comparing two colors under vastly different traffic without checking volume | Confuses volume surge with distribution shift | Place request rate beside Heatmap; consider per-bucket ratios |
| Time buckets too wide | Hides short latency tails | Zoom in and reduce step when data has enough samples |
| Time buckets too narrow | Many missing cells or noisy fluctuations from few samples | Check scrape cadence and sample count |
| Subdividing Y-axis finer than source data | Creates illusion of non-existent precision | Respect instrumented histogram buckets |
| Changing seconds to milliseconds in label without converting values | Wrong thresholds and latency reading | Convert units properly and verify one bucket |
| Filling every empty cell with 0 | Hides scrape/ingest/query failures | Preserve missing state and monitor freshness |
| Mixing buckets from regions with different behavior | Cannot tell which region produces the slow tail | Filter/group by region before aggregating |
| Building an “all-traffic” heatmap from a few sampled traces | Distribution is not fully representative | Use only when coverage/sampling is known; prefer full-traffic histograms |

### Critical Check: Are Observation Counts Self-Consistent?

Suppose in an interval, disjoint buckets have counts 100, 80, 40, 25. Sum = 245. If `_count` for the same interval is around 245, the result is coherent. If the Heatmap is labeled “request count” yet the bands sum to **745**, you likely summed `100 + 180 + 220 + 245`—re-adding cumulative counts. Fix the data before adjusting color palettes.

When using `rate`, values can be decimals and the sum across bands must be compared against **`rate(_count)`**, not against **`increase(_count)`** or historical counters.

## 11. Performance, Reliability, and Maintainability

### 11.1. Do Not Pull Every Request to the Panel If Histograms Exist

A backend serving millions of requests should not export every individual latency just so the browser can bin them into a Heatmap, unless data volume/limits genuinely permit and the goal requires it. Histogram metrics allow **pre-aggregation at the source**, reducing data transfer and avoiding log line limits.

However, a histogram only provides resolution at its defined buckets. If investigations require distinguishing 200 ms from 220 ms while source buckets only separate 100 ms and 1 s, update the instrumentation/source long-term rather than just tweaking the Y-axis.

### 11.2. Avoid Excessive Cardinality

A histogram with many buckets multiplied by `service`, `instance`, `route`, `status`, and `region` creates a huge number of series. Never add request ID/trace ID as a histogram metric label. Keep dimensions with clear investigative purpose and use drilldown to logs/traces for individual requests.

### 11.3. Watch Scrape, Retention, and Ingest Timing

An empty heatmap can mean the time range holds no samples or the service has not instrumented histograms. Keep a **scrape status** panel such as `up` and a request rate panel to distinguish low traffic from lost telemetry.

`rate/increase` values require sufficient samples. If a service just started or pods restart repeatedly, calculations can fluctuate or miss points; do not infer 0 latency from missing results.

### 11.4. Verify Plugins, Versions, and Provisioning

When migrating dashboards across environments or upgrading Grafana:

- Confirm the data source plugin and Heatmap panel support the **input data type** in use.
- Check query format, transformations, and cumulative bucket handling.
- Preserve tested data source **UIDs**, variables, time ranges, units, and Heatmap options.
- Re-check a sample cell and bucket totals after applying provisioning.
- Ensure viewers have permissions for the dashboard, data sources, and links to Loki/Tempo.

Successful JSON dashboard import **does not prove** the Heatmap still computes or renders colors identically after an upgrade.

## 12. Investigation Scenario: p95 Latency Rises, Yet Not All Requests Are Slow

**Illustrative scenario:** at 10:06 UTC, `checkout` p95 spikes sharply after a configuration change. The on-call engineer wants to distinguish **a global latency shift** from **a subgroup of very slow requests**.

### Step 1 — Inspect Time Series

The p95 panel rises from about 350 ms to 1,500 ms over a few minutes. Error rate has not risen proportionally and request rate remains nearly flat. This signals something to investigate, not enough to conclude root cause.

### Step 2 — Inspect Heatmap

In the 10:05–10:10 window, the illustrative data table shows observations over 1 s rose from 5 to 25, while the under-300 ms group still holds 180 requests. The Heatmap reveals a **larger slow tail**, rather than every request jumping to 1.5 s.

### Step 3 — Narrow Down Scope

Create or filter the Heatmap by route/region with suitable data and cardinality. If the slow band concentrates on `POST /orders` while `GET /catalog` stays normal, focus investigation on the order processing path. Verify this using actual labels rather than guessing from colors alone.

### Step 4 — Inspect Logs and Traces

In Loki Explore, search checkout logs around 10:05–10:10 for the matching environment and route if those fields are logged. If an `inventory timeout` log has a valid `trace_id`, open the corresponding trace in Tempo to examine spans and durations.

One slow trace represents only that traced request; gather multiple pieces of evidence or dependency metrics before concluding inventory is the root cause. When traces are sampled, not seeing another trace does not prove it did not occur.

### Step 5 — Record Reproducible Results

A brief incident log should capture: Grafana instance/data source UIDs; **absolute From–To + timezone**; PromQL histogram query and format; `le` boundaries/units; query options; whether color represents count or rate; reference p95/request rate charts; relevant LogQL/trace IDs; what is proven versus what remains a hypothesis.

**Conclusion matched to example evidence:** “From 10:05–10:10 UTC, checkout's latency tail above 1 s increased noticeably, while many requests remained below 300 ms. We need to verify which route/dependency produced the slow cluster.” Do not declare a config change the cause solely because it occurred near that timestamp.

## 13. Lab Exercise: Building a Verifiable Latency Heatmap

### Preparation

Use Grafana and Prometheus in a lab environment with a classic latency histogram, e.g., `http_request_duration_seconds_bucket`. If the backend has no histogram, perform only the design/verification portion on the illustrative data and clearly state the lack of execution evidence. Do not increase load or disrupt production to generate Heatmap colors.

### Part A — Distinguishing Cumulative vs. Per-Bucket

1. Open Explore, inspect actual `le` labels, and determine the latency metric unit.
2. Run `sum by(le)(rate(...[$__rate_interval]))` and verify results are **cumulative by boundary**.
3. Run `rate(_count)` with the same service, environment, and window; verify the `+Inf` bucket approximates the count rate.
4. Using the sample figures 100, 180, 220, 245 from section 4, recalculate disjoint bands: 100, 80, 40, 25 and explain why they sum to 245.

### Part B — Panel Configuration

5. Create a **Heatmap** panel using the lab histogram query.
6. Determine whether the panel receives pre-bucketed data or must calculate buckets; use your version's cumulative → per-bucket conversion capability.
7. Set time range, Y-axis latency with accurate units, and a color legend explicitly labeled **observations/s** or **count**.
8. Check Inspect → Data or query output and verify **one cell** against the number calculated from the source.
9. Zoom from 1 hour to 15 minutes; record changes in step, calculation window, granularity, and readability.

### Part C — Distribution Interpretation

10. Plot p95 and request rate alongside for the same service/window.
11. Locate an interval where the Heatmap darkens; determine whether it reflects a **volume** change, a **distribution shape** change, or insufficient evidence.
12. If suitable route/region labels exist, filter two groups to see whether the latency tail concentrates in one group.
13. Test a period with no valid data and explain the difference between **0 observations**, **no samples**, and **No data**.

### Part D — Drilldown and Handoff

14. Open Loki logs for the notable interval and corresponding service, if the source has data.
15. If a Trace ID is available, open the trace in Tempo, inspect slow spans, and document sampling/retention if known.
16. Record dashboard/Explore links with absolute time range and variables; confirm another engineer can reproduce the exact same scope.
17. Complete the result worksheet below.

### Result Worksheet

| Item | Result to record |
| --- | --- |
| Service / environment / data source UID | … |
| Histogram name / classic or native type | … |
| Value bucket boundaries and unit | … |
| Query and `rate/increase` window | … |
| Time range and step | … |
| Is color count, rate, or ratio? | … |
| Cumulative → per-bucket verified? | PASS/FAIL/UNKNOWN |
| Sum of per-bucket compared to `_count` | … |
| One anomalous cell, timestamp, and band | … |
| Reference request rate/p95 | … |
| Supporting logs/traces or limitations | … |
| Conclusion and hypotheses to test | … |

**Passing criteria:** The Heatmap displays **accurate observations per band in each time interval**, with clear unit labels, calculation, and time variables; the learner proves cumulative buckets were not confused, knows how to interpret distribution shifts relative to traffic, and links to logs/traces during incident investigation.

## 14. Self-Check Questions

**1. What do the X-axis, Y-axis, and cell color of a Heatmap typically represent?**  
X is time intervals, Y is bands of the measured quantity (e.g., latency), and color is the count, rate, or defined intensity for the intersection of those two dimensions.

**2. Does Prometheus bucket `le="1"` count only requests in the 300 ms–1 s band?**  
No. Classic histogram bucket `le="1"` accumulates **all observations ≤ 1 second**. To obtain the > 300 ms to 1 s band, subtract the `le="0.3"` bucket for the same group/window.

**3. Why shouldn't cumulative bucket counts be colored directly as Heatmap bands?**  
Because observations in smaller buckets reappear in every larger bucket. Color will double-count, especially in the `+Inf` bucket.

**4. A Heatmap shows lighter cells after 10:15. Can we conclude latency decreased?**  
Not necessarily. Traffic may have dropped or telemetry may be missing. Check total count/request rate, scrape status, and how the color scale behaves.

**5. Does replacing a Heatmap with a p95 chart preserve distribution shape?**  
No. p95 is a single percentile per timestamp and cannot show fast/slow clusters or bimodal shapes.

**6. Why isn't the count of slow traces found in Tempo automatically the total slow requests of the whole service?**  
Tracing may use sampling, drop spans, have retention limits, or hit search caps; you need a representative statistical source with known coverage.

**7. If you run `rate(...[5m])` every minute and sum all values to get total requests in the period, is that right?**  
No. Rate has units of observations/second and overlapping five-minute windows. To get a total, use an appropriate time/counter calculation instead of summing rate points directly.

**8. To make a per-service Heatmap meaningful, why inspect labels?**  
Because aggregating the wrong service/region/route mixes different distributions; keeping too many labels creates excessive series and unreadable tables. Group at the exact grain required by the investigation question.

## Key Takeaways

**A Heatmap shows how a quantity's distribution changes over time**, not merely a single average or percentile. Explicitly verify **X = time, Y = value bands, color = count/rate/ratio**. With Prometheus classic histograms, remember `_bucket{le}` is **cumulative**: before coloring by band, ensure data is truly **non-cumulative** and check its sum against `_count`. Maintain accurate units, `rate/increase` windows, missing-data handling, and color normalization; place the Heatmap beside request rate/p95 and pivot to Explore, Loki, and Tempo for concrete evidence. Then a Heatmap becomes an incident-isolation tool rather than just a colorful chart.
