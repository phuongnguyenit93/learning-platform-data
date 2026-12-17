# Combining a Big Number with a Small Trend Line

## Lesson Objectives

On an on-call Grafana dashboard, the number **"HTTP 5xx = 3.8%"** helps operators see the current state. Yet that number alone does not reveal whether errors **just spiked, are steadily declining, or have stayed elevated for hours**. Conversely, a full time-series chart shows the trajectory, but takes up a lot of space and forces viewers to hunt for the immediate actionable number.

**Combining a big number with a small trend line (sparkline)** solves both needs within a single display area: *quickly reading the current state* and *seeing recent movement*. In Grafana, the **Stat visualization** usually fits this pattern best; a compact **Time series panel** or two complementary panels can also be used when independent layout control is required.

This lesson belongs to the **Metrics and Thresholds** chapter of the Grafana module used to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Content focuses on **panel design, queries, representative value calculation, thresholds, units, time range, and verification via Explore/Query inspector**; do not treat a sparkline as automatic proof of incident root cause.

After this lesson, you will be able to:

- Explain the difference between the **big number** and the **data series forming the sparkline**.
- Build a Stat panel displaying a prominent number and a trend line/area from a Prometheus query or compatible time-series data.
- Select **Last, Last (not null), Mean, or Max** according to the metric's meaning; avoid confusing "latest value" with "mean over the whole range".
- Configure **Unit, Decimals, Thresholds, Value mappings, Color mode, and Graph mode** consistently.
- Identify risks from **downsampling, late-arriving data, missing values, short fluctuations, and mismatched time windows**.
- Design a KPI row linking to detailed charts, Loki logs, and Tempo traces during error investigations.

> **Principle:** The big number answers **"what is the representative metric value?"**. The sparkline answers **"how has the metric changed over the viewed window?"**. Both should be computed from **the same data definition**, unless the dashboard intentionally and explicitly documents the difference.

---

## 1. How Do a Big Number and a Sparkline Complement Each Other?

### 1.1. Two Information Layers in One Metric Card

A KPI tile can contain:

```text
┌──────────────────────────────────────────┐
│ HTTP 5xx ratio — checkout-api / prod     │
│                                          │
│              3.8%                        │
│                                          │
│      ▁▁▂▂▃▂▃▄▅▆▇▆▅▄▃▂                   │
│                                          │
│  Trend: 30 minutes · last point: 10:25   │
└──────────────────────────────────────────┘
```

This is an **illustrative sketch**, not a UI screenshot or exact list of setting fields across every Grafana version.

- **3.8%** is the value computed for the large text. If Stat uses *Last* reduction on the returned series, this is the final point of the series within the time range, **not the full-range average**.
- The **Sparkline** depicts multiple samples in chronological order. A curve rising then falling suggests fluctuation, though it does not pinpoint the exact rise timestamp without an X-axis or tooltip.
- **Metric name, unit, service, and viewing window** are mandatory metadata so viewers never have to guess meaning from colors.
- **Colors and thresholds** help signal severity, but do not replace SLI/SLO definitions or alert rules.

### 1.2. Not Just Any Shrunken Chart

Sparklines typically omit **axis labels, ticks, and interactive details** to keep the layout compact. Viewers should treat it as **quick context**, not sufficient evidence for analyzing spike timing, rate of change, or distribution.

| Component | Question answered | What cannot be asserted |
| --- | --- | --- |
| **Big number** | "What level is p95 latency at under the chosen reduction?" | "It rose steadily for 30 minutes" |
| **Sparkline** | "What does the recent variation shape look like?" | "The exact peak occurred at 10:13:25" without a time axis |
| **Thresholds/color** | "Is the value inside a defined normal/warning band?" | "Alert firing conditions are met" if the rule uses a different query/window |
| **Detailed Time series** | "When did the spike happen, how long did it last, which series?" | Direct root cause of the incident |
| **Explore + logs/traces** | "Which log records/spans are related?" | Causation based purely on time correlation |

### 1.3. When Should You Use This Pattern?

**Well-suited for:**

- Top-of-page metric rows: error ratio, p95 latency, request rate, saturation, queue depth.
- Executive/on-call dashboards needing a fast scan across many services while still showing rise/fall cues.
- Summary tiles per `service`, `environment`, `region`, or `cluster` with controlled cardinality.

**Less suitable when:**

- You need to compare exact timestamps across multiple series, read per-second values, or detect periodic patterns.
- You need to analyze distributions and percentiles across many endpoints; one tiny curve lacks room.
- Data is extremely sparse or has only one sample: the sparkline may become a dot or flat line carrying little information.
- Multiple quantities with different units share one panel: one big number and one sparkline cannot clearly explain multiple scales.

When deeper analysis is required, link to or pair with a **Time series panel with an explicit time axis**.

---

## 2. Clearly Separating the Displayed Value from Trend Data

This is the most important decision when configuring a Stat panel.

Suppose a query returns an HTTP 5xx ratio series over 30 minutes:

| Timestamp | Error ratio |
| --- | ---: |
| 10:00 | 0.008 |
| 10:05 | 0.012 |
| 10:10 | 0.025 |
| 10:15 | 0.060 |
| 10:20 | 0.050 |
| 10:25 | 0.038 |

If the data above is a single time series with identical label sets and query:

- **Last** = `0.038` = **3.8%**.
- **Max** = `0.060` = **6.0%**.
- **Min** = `0.008` = **0.8%**.
- **Mean** over the *six sample points in the table* = `0.032166...` ≈ **3.22%**. This value is the arithmetic mean of the sample points, **not automatically equal to the aggregate error ratio across all requests**.
- The **Sparkline** can still show the entire variation curve if the panel receives time-series data and trend display is enabled.

**Keeping the same sparkline while changing Calculation** can yield very different big numbers. Therefore, the panel title should clarify whether it displays *latest*, *maximum*, *mean*, or another calculation.

### 2.1. Last and Last (not null)

- **Last:** Takes the final value in the point set Grafana uses for reduction; if the final point is null, display behavior depends on panel features/data handling.
- **Last (not null):** Finds the last valid value in received data; often handy for series with gaps.
- **Risk:** The final *non-null* value might be a **stale sample**. Stat keeps showing a clean number even though the collector stopped sending new samples.

Example:

| Timestamp | Value |
| --- | ---: |
| 10:00 | 0.02 |
| 10:05 | 0.03 |
| 10:10 | *null* |
| 10:15 | *null* |

With **Last (not null)**, the big number may stay **3% from 10:05** even when the clock is 10:15. Never label it "current 3%" without verifying **freshness**.

A dedicated tile for **last sample age** or explicit *No data* rules is essential for critical KPIs.

### 2.2. Can Max or Mean Be More Accurate Than Last?

It depends on the question:

| Goal | Commonly suitable calculation | Note |
| --- | --- | --- |
| Latest value of a gauge | Last / Last (not null) | Verify timestamp is recent |
| Peak queue depth over 1 hour | Max | Label clearly "Max (1h)", do not write "Current" |
| Average temperature of evenly spaced points | Mean | Careful if sampling is uneven or data is missing |
| Request count in a window | `increase` query or proper aggregation | Do not take Last of raw counter and call it "requests/5m" |
| Error ratio over 30 minutes | Query aggregate ratio directly from **sum of numerators and denominators** | Mean of per-point ratios is not always equivalent |
| p95 latency over latest window | Last of a `histogram_quantile` time series | Do not take Mean of p95s and call it "overall 30m p95" |

**Never choose Calculation just to make the number look better or match intuition.** Define the quantity first, then use the matching query/formula.

### 2.3. A Trend Line Can Hide the Use of Two Different Windows

A common pattern is **big number = last 5 minutes**, while **sparkline = last 60 minutes**. That is a valid need, yet running a single 60-minute range query and taking **Mean** makes the big number unrepresentative of the last 5 minutes.

There are two approaches:

1. **One unified series:** Build a 60-minute time series where each point computes a rate or percentile using a 5-minute lookback window; Stat uses Last. The big number is the final point of the series; the sparkline is the history of points calculated with the exact same formula.
2. **Two separate queries:** Query A computes the current 5-minute KPI and query B builds the 60-minute trend; present them as two clearly labeled panels/layouts or via controlled logic/transformations. Prove both queries share the exact same label definitions, units, and numerator/denominator.

Depending on Grafana version, feeding multiple frames into one Stat panel can generate **multiple big numbers** instead of one number plus one sparkline. Never assume an arbitrary Stat panel knows which query is the main number and which is the secondary line.

---

## 3. Data Architecture for a Stat Panel with a Sparkline

```mermaid
flowchart LR
  A["Application / exporter<br/>metric counters, histograms"] --> B["Prometheus or metrics backend"]
  B --> C["Grafana query range<br/>time-ordered series"]
  C --> D["Data frame<br/>Time + Numeric Value"]
  D --> E["Reduce calculation<br/>Last / Max / Mean"]
  E --> F["Big KPI number<br/>unit + thresholds"]
  D --> G["Graph mode / sparkline<br/>mini trend"]
  F --> H["Stat panel"]
  G --> H
  H --> I["Explore / Time series detail<br/>Loki logs / Tempo traces"]
```

The diagram shows the **conceptual flow**, not a claim that Grafana always executes two separate queries for the text and the sparkline. Stat can use the **exact same time series** for both the reduction and the background trend.

### Data Requirements

A meaningful sparkline usually requires:

- A **Time** field with valid timestamps.
- One or more **numeric** fields sharing the same semantics.
- Sufficient sample points in the selected time range, with timestamps properly ordered.
- Resolution suited to the fluctuation of interest.
- No transformations stripping the time column or collapsing the entire frame to a scalar before Stat draws the trend.

If the query returns **only a single instant scalar**, Grafana can still render a big number but **lacks multi-point history to draw a sparkline**. When the source/visualization supports it, select a **Range query** instead of Instant-only if you want a trend line.

---

## 4. Creating a Stat Panel Showing a Big Number and Trend Line

Control locations may vary by Grafana version or edition, but the standard workflow with the **Stat visualization** is below.

### Step 1 — Prepare the Time Series

Example Prometheus query producing a **request rate** series, assuming the metric has a `service` label:

```promql
sum(
  rate(http_requests_total{
    service="checkout-api"
  }[$__rate_interval])
)
```

The output is **requests/second**. Use a **Range query** in panel/Explore so the backend returns multiple evaluation timestamps. If you only want one number for "current request rate", an instant query can still be valid, but it will not produce enough history for a trend line in the same query.

### Step 2 — Choose Visualization and Reduction

In **Edit panel**, select **Stat**. Under value configuration (typically **Value options**):

- **Show → Calculate:** Displays the value computed from each series/field using the chosen Calculation; ideal for obtaining one representative number.
- **Calculation → Last** or **Last (not null):** Suitable when wanting the latest point.
- Options like **Mean, Max, Min** apply when the KPI title describes an average/peak, not "current".
- **Show → All values** (if present): usually renders a separate number for multiple rows/values; not the best default for "one big number + one small trend".

Control names may vary slightly across Grafana versions and returned data types. The most important step is **testing with real data** and verifying the reduced value.

### Step 3 — Enable the Trend Line

In Grafana versions with the corresponding Stat UI, find **Graph mode** and select **Area** to show a mini trend area/line (*sparkline*). Select **None** to display only the number; some versions arrange or name controls differently.

Other common controls:

- **Text mode:** Choose to display value, name, or both depending on title conventions.
- **Color mode:** Color the value or background based on thresholds/mappings; pick an option ensuring readable text contrast.
- **Orientation / Text size:** Arrange content for actual panel dimensions.
- **Wide layout** (if supported and multiple fields exist): inspect how it affects number placement.

**Tip:** Enabling a sparkline only works when the data frame has proper time points. If the trend area is blank, check data and query mode before changing themes or colors.

### Step 4 — Set Unit and Thresholds

For request rate, choose a Unit matching **requests/sec** or per-second rate. For example, a field returning `75` means 75 requests/second, **not** 75 requests over the entire hour.

Add thresholds when a meaningful standard exists: HTTP 5xx >2% warning, >5% critical per *hypothetical policy*. Do not apply arbitrary thresholds to request rate because **high traffic** can be good or bad depending on capacity.

### Step 5 — Scope the Window and Verify

- Select a dashboard time range such as **Last 30 minutes**.
- Enable auto-refresh appropriate to the scrape interval and query cost, avoiding overly aggressive refresh rates.
- Give the panel a clear title: `Checkout requests/s — latest (30m trend)`.
- Inspect tooltips/sparkline to verify sample changes, and confirm the big number matches the selected Calculation.
- Cross-check values in **Explore**, **Inspect → Data**, or **Query inspector**, especially when the big number appears inconsistent with the detailed chart.

---

## 5. Example 1 — HTTP 5xx Ratio Card with Sparkline

### 5.1. Query Producing a Time Series

Assuming `http_requests_total` is a counter with labels `service` and `status`, the PromQL query is:

```promql
sum(
  rate(http_requests_total{
    service="checkout-api",
    status=~"5.."
  }[$__rate_interval])
)
/
clamp_min(
  sum(
    rate(http_requests_total{
      service="checkout-api"
    }[$__rate_interval])
  ),
  1e-9
)
```

The output is a **fraction** expected in 0–1. Select **Unit: Percent (0.0–1.0)**. If the query returns `0.038`, the big number should display roughly **3.8%**.

> **Denominator definition:** A ratio is only meaningful if numerator and denominator cover the same request set using consistent labels/filters. Using `clamp_min` to prevent division by zero does not guarantee reliability when traffic is too low or samples are missing.

### 5.2. Illustrative Configuration

| Property | Suggested value / choice | Why |
| --- | --- | --- |
| Visualization | **Stat** | Renders a compact big number |
| Query type | **Range** | Needs multiple points to draw a trend |
| Show | **Calculate** | One representative value per series |
| Calculation | **Last (not null)** with freshness check | Reads latest valid point |
| Graph mode | **Area** | Shows sparkline |
| Unit | **Percent (0.0–1.0)** | Query returns 0–1, not 0–100 |
| Decimals | E.g., **1** | Easy to read; avoids hiding tiny deviations |
| Color mode | **Value** or theme-appropriate | Colors number according to thresholds |
| Hypothetical thresholds | Normal below `0.02`, warning from `0.02`, critical from `0.05` | Thresholds use **raw fraction**, equivalent to 2% and 5% |
| Title | `Checkout 5xx — latest · 30m trend` | Avoids mistaking big number for mean/max |

The 2%/5% levels are illustrative only; replace them with real **SLOs, error budgets, or operational standards**.

### 5.3. Two Classic Color/Threshold Bugs

**Bug 1:** PromQL already multiplied by `100` to return `3.8`, yet Unit remains **Percent (0.0–1.0)**. The number may render as **380%**; thresholds `0.02`/`0.05` are also broken.

**Bug 2:** The query returns fraction `0.038`, yet thresholds are entered as **2** and **5** because the author assumes the panel converts 2 into 2%. Result: color rarely triggers even when users see 3.8% errors.

**Rule:** Both the **numeric value returned by the query** and the **threshold values** must match the unit **held in the data frame after querying and transformations**.

### 5.4. What If the Big Number Does Not Match the Trend Curve?

Suppose the big number is **3.8%**, while the sparkline shows an earlier higher peak. That can be **completely accurate**: the number is *latest*, not *maximum*. To display the **30-minute peak**, change Calculation to **Max** and rename it "Peak 5xx (30m)". The sparkline can remain the same, while the big number's meaning changes.

If the sparkline shows a low tail while the big number is high, inspect data freshness, query/transformations, missing samples, and evaluation timestamps—not just colors.

---

## 6. Example 2 — p95 Latency: Big Number Is Not the Whole Range's p95

When an application exports a **classic histogram** `http_request_duration_seconds_bucket`, you can use:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[$__rate_interval])
  )
)
```

The output is in **seconds**, because `le` bucket boundaries are measured in seconds. To build a p95 + trend panel:

1. Choose **Range query** to obtain a p95 series across multiple evaluation timestamps.
2. Create **Stat**, **Show = Calculate**, **Calculation = Last**.
3. Select **Unit = seconds** (Grafana can automatically format into milliseconds for small values).
4. Enable **Graph mode = Area**.
5. Title it `Checkout p95 latency — latest (30m trend)`.
6. Add a hypothetical threshold of **0.5 seconds** if the SLO requires p95 under 500 ms.

### Why Is Mean Misleading Here?

If you choose Calculation **Mean** over the per-point p95 series across 30 minutes, you take the **average of p95 values computed across multiple windows**. The result is **not the p95 of all requests over the entire 30 minutes**.

If you need the true p95 for the full 30 minutes, query the histogram directly with a 30-minute window (or logic matching the histogram type), e.g.:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[30m])
  )
)
```

This query computes a p95 value from bucket growth rates over a 30-minute window at **each evaluation timestamp**. Using an Instant query at the end of the time range yields **one end-of-range representative number**, but **does not provide multiple points for a sparkline in the same query**. To get both, design the trend line and aggregate number with transparent semantics, potentially as two separate panels/queries.

Do not compare the p95 of a single request in Tempo with the p95 of the entire population: a span duration is an observation of **one span**, not a service-wide percentile.

---

## 7. Example 3 — Request Rate, Queue Depth, and Memory

### 7.1. Request Rate

```promql
sum(rate(http_requests_total{
  service="checkout-api"
}[$__rate_interval]))
```

- **Unit:** requests/s.
- **Calculation:** Last.
- **Sparkline:** Shows whether traffic is rising or falling.
- **Color:** Only turn red when a **concrete capacity limit** exists; rising traffic is not inherently abnormal.

Placing an **error ratio** card next to **request rate** helps distinguish "more errors due to higher traffic" from "error ratio actually rising".

### 7.2. Queue Depth

Assuming gauge metric `payment_queue_depth` exists:

```promql
sum(payment_queue_depth{service="payments"})
```

- **Unit:** waiting items/requests.
- **Calculation:** Last, paired with freshness.
- **Sparkline:** Helpful to see whether backlog grows steadily or spikes suddenly.
- **Threshold:** Based on queue drain capacity, processing SLA, and tolerable wait time; never set purely because "a rising line looks bad".

If a query returns an instant number, switch to **range data** in an appropriate panel when you want a sparkline rather than relying on an instant-only result.

### 7.3. Resident Memory

```promql
sum(process_resident_memory_bytes{
  job="checkout-api"
})
```

- **Unit:** bytes (SI or IEC per convention).
- **Calculation:** Last.
- **Sparkline:** Shows longer-term upward drift, though a short 15-minute sparkline is insufficient to prove a memory leak.
- **Threshold:** Tie to the corresponding container/host limit if saturation is the goal. A fixed bytes threshold does not mean the same thing across pods with different memory limits.

For memory, adding a **ratio relative to limit** is often more useful when properly defined telemetry exists, rather than coloring absolute bytes uniformly across all services.

---

## 8. Can Logs and Traces Produce Small Trend Lines?

**Yes**, provided the source or query returns a **numeric time series**, and viewers understand exactly what is being counted.

### 8.1. Loki: Timeout Log Line Count in a Window

Example LogQL:

```logql
sum(
  count_over_time(
    {service="checkout-api"} |= "timeout" [5m]
  )
)
```

The result is the **number of matching log lines in a trailing 5-minute window** at each evaluation timestamp. In a **Stat + sparkline** panel:

- The **Last** big number is the count of matching lines in the latest window, not the total lines across all 30 minutes.
- The sparkline plots the history of **rolling count[5m]**.
- The proper unit is **lines per trailing 5 minutes**, not logs/second unless an appropriate rate expression is used.
- A single request can emit multiple logs, and logging may be rate-limited/sampled; **do not equate** timeout log count with failed HTTP request count.

If you want to show **logs/second**, use a suitable LogQL rate calculation and set the matching unit.

### 8.2. Tempo: Trace Count Differs from Trace Duration

Tempo is designed to inspect individual traces or query spans/traces per the TraceQL/query capabilities supported by your deployment. A trace returned as a span structure **does not automatically become a numeric time series** for a sparkline.

To create a `slow requests/s` or `span error rate` card, you can use **span metrics** generated from tracing (e.g., metrics-generator/OTel spanmetrics) stored in a metrics backend like Prometheus/Mimir, and then query the numeric series. That metrics source must be available; Grafana cannot conjure a reliable trend line simply by opening a trace.

### 8.3. Links to Drill Deeper

A KPI row might include:

- **HTTP 5xx** from Prometheus.
- **p95 latency** from Prometheus.
- **Timeout log count** from Loki.
- **Trace search link** to Tempo via Explore/data links and trace IDs/correlations if configured.

All four assist investigation, yet the metrics **do not share the same denominator**. When a log sparkline rises alongside p95, that is **correlation**; inspect traces, deployments, saturation, and dependency telemetry before concluding causation.

---

## 9. Five Principles for Designing a Readable KPI Row

### 9.1. Pick 3–6 Key KPIs; Do Not Pack Everything into One Row

An on-call dashboard for `checkout-api` can use four cards:

| Card | Big number | Sparkline | Action on anomaly |
| --- | --- | --- | --- |
| **Traffic** | latest requests/s | 30 minutes | Compare against capacity and error sources |
| **5xx ratio** | latest % | 30 minutes | Break down by route, status, version |
| **p95 latency** | latest ms/s | 30 minutes | Drill down by dependency/span |
| **Queue depth** | latest items | 30 minutes | Check drain rate, retries, worker health |

Cards should share the same **environment, service, and time range**, unless intentionally different and explicitly noted. On-call engineers will be confused if error ratio looks at 5m while p95 looks at 1h without stating so in the titles.

### 9.2. The Big Number Must Have an Operational Definition

Naming a panel `Error rate` may be ambiguous: is it **requests/s** or **% requests**? Better titles:

- `Checkout 5xx ratio — latest, rolling 5m`.
- `Checkout p95 latency — latest, rolling 5m`.
- `Payment queue depth — latest gauge`.

When two cards use different lookback durations, state this clearly in the **description** or title.

### 9.3. Color Is a Secondary Cue, Not a Replacement for Semantics

A card with red text draws strong attention; use color only when backed by a clear standard. Combine:

- **Units and thresholds:** Match the metric.
- **Color mode:** Color value or background depending on desired prominence.
- **Sparkline:** Shows trend; the color of the trend area does not necessarily prove every point along the line is in a single state.
- **Description:** Documents formula, source, and data limitations.

Do not rely solely on color (red/green) for interpretation: viewers may have color-vision deficiencies or use different dark/light themes. Values, labels, and thresholds must be self-explanatory.

### 9.4. Mind Screen Dimensions

The smaller a sparkline is, the easier it is to miss short spikes and the harder it is to hover accurately. On multi-column dashboards:

- Test on the **actual screens on-call engineers use**.
- Keep panel titles short yet descriptive; prevent values from clipping units.
- Avoid excessive decimal places in the big number.
- When showing both value and graph, test panel sizes and layouts before publishing.
- To read exact spike timestamps, switch to a **detailed Time series**.

### 9.5. Every KPI Should Have an Escape Hatch to Detailed Data

An engineer seeing "5xx 5.2% and rising" needs an immediate next step:

1. Open **Time series** broken down by `route`, `version`, or `zone`.
2. Jump to **Explore/Loki** to search logs during the spike window.
3. From a log or exemplar, open the **Tempo trace** if trace context is present.
4. Inspect deploy events/annotations, resource limits, and backend dependencies.

Use **data links, panel links, or dashboard links** as supported by your Grafana version. Links must carry over the exact time range and variables/tenant; a URL opening an empty Explore page is not useful correlation.

---

## 10. Understanding Time Scale, Step, and Sparklines

### 10.1. Same Metric, Different Time Range Changes the Curve

Query:

```promql
sum(rate(http_requests_total{
  service="checkout-api"
}[$__rate_interval]))
```

With dashboard selection:

| Time range | Last-style big number | Sparkline shows | Risk |
| --- | --- | --- | --- |
| Last 15m | End point of 15-minute series | Shape very close to current | Hard to see longer baseline |
| Last 1h | End point of 1-hour series | Can spot short cycles and spikes | Resolution may be adjusted |
| Last 24h | End point of 24-hour series | Full-day trend | Brief multi-second spikes may be smoothed |
| Absolute 10:00–10:30 | End point **within fixed window** | History 10:00–10:30 | Do not call it "now" when viewing the past |

Changing the dashboard time range can change **both the sparkline and the end point** because the query evaluates at different timestamps. Always note relative/absolute times and refresh timing when comparing two screenshots.

### 10.2. A Sparkline Does Not Plot Every Raw Event

A narrow panel with a limited **Max data points** setting can cause Grafana/the source to increase the step. In Prometheus, range queries evaluate at each **step**; each `rate(...[$__rate_interval])` point is itself an estimate over a window.

A brief few-second spike can **vanish** in a 24-hour sparkline even though raw samples exist. Verification steps:

- Open a wider **Time series panel** or Explore.
- Narrow the time range and inspect samples near the spike timestamp.
- Check step/Min interval/`$__rate_interval` in Query inspector.
- To detect brief incidents reliably, build an alert rule with an appropriate query and evaluation interval; do not rely on a tiny sparkline as the primary detector.

### 10.3. The End Point May Be Late-Arriving Data

A Stat using **Last (not null)** can keep displaying a value even after Prometheus scrapes stop, Loki logs lag, or an SQL reporting batch is delayed. The sparkline might look "flat" or have a trailing gap while the big number stays visible.

For critical metrics, add a freshness indicator. For example, for a Prometheus series with current samples:

```promql
time() - timestamp(up{job="checkout-api"})
```

The unit is **seconds since the selected sample's timestamp** at evaluation time. This is **not** a universal ingestion-lag measurement for every backend, and if the series drops out of lookback, the query may return no result. Check scrape health and backend status when using it.

### 10.4. When the Sparkline Has Data but the Big Number Says "No data"

If Query inspector shows raw series yet Stat computes No data, possible reasons include:

- Calculation does not match the field or the final row contains null.
- Transformations converted a numeric field to string, dropped the field, or emptied the result.
- Query refIds A/B/C and expressions reference the wrong target.
- **Value mappings** display custom text instead of a number.
- Unit, field overrides, or post-transformation field names mismatch settings.

Do not coerce `No data` to **0** just to "make the panel look clean"; 0 is a valid measurement, whereas missing data demands separate investigation.

---

## 11. Sparkline Scaling: Do Not Judge by Slope Alone

### 11.1. Autoscaling Makes Small Variations Look Huge

Sparklines usually **do not draw Y-axis labels**. Two cards can display identically steep upward lines:

- Card A: Error ratio from **0.1% to 0.2%**.
- Card B: Error ratio from **2% to 8%**.

Because each curve autoscales to its own data, their shapes look similar, yet **their operational severity is completely different**.

Always read the **big number, Unit, thresholds, and description**. To compare magnitudes across services, use a **detailed Time series with a shared axis** or a table with explicit absolute values.

### 11.2. Hard/Soft Bounds vs. Thresholds

Where a visualization/version supports **Min, Max, Soft min, Soft max**, they govern the plotted value domain rather than replacing query calculations. A hard max can clip points outside the range; a soft max acts as a hint for autoscaling until data exceeds it.

In Stat sparklines, axis rendering and options can be less detailed than in Time series panels. Do not assume Time series axis settings apply identically to every Stat version.

To prove exact extreme values, use a **Time series panel or Inspect → Data**. A sparkline is strictly a summary.

### 11.3. Thresholds Must Match the Field's Unit

Suppose a p95 query returns `0.65` **seconds**. A warning threshold of **500 ms** equals **0.5** in that seconds query. Never enter threshold `500` assuming Grafana knows milliseconds just because tooltips format 650 ms.

Similarly, ratio `0.05` equals 5%; a 5% threshold must be `0.05` if the field uses 0–1, or `5` if the query multiplies by 100 and the field holds 0–100.

---

## 12. When the Aggregate KPI Differs from the Sparkline's End Point

Suppose a product owner asks for:

- **Big number:** aggregate error % over **30 minutes**.
- **Sparkline:** error % for each **5-minute** window over time.

These two calculations are **not identical**. A 30-minute aggregate error ratio requires dividing total errors by total requests over 30 minutes—not taking the arithmetic mean of 5-minute ratios.

### 12.1. Computing the 30-Minute Aggregate Ratio

Example with Prometheus counters at a single evaluation timestamp:

```promql
sum(increase(http_requests_total{
  service="checkout-api",
  status=~"5.."
}[30m]))
/
clamp_min(
  sum(increase(http_requests_total{
    service="checkout-api"
  }[30m])),
  1e-9
)
```

Unit is **fraction 0–1**. Run as an **Instant** query, the expression returns one current value; it does not provide a 30-minute multi-point sparkline in the same single-point series.

### 12.2. Building the 5-Minute Trend Series

```promql
sum(rate(http_requests_total{
  service="checkout-api",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

With a Range query over a 30-minute window, this creates 5-minute window ratio points at evaluation steps. **Last** of this series is the latest 5-minute ratio, not the 30-minute aggregate ratio.

### 12.3. Presentation Design Without Mixing Meanings

Options include:

- One **Stat** for "5xx ratio, total over 30m" backed by the 30m aggregate query, paired with a small **Time series** for "rolling 5m ratio".
- Two adjacent panels inside a KPI group with titles/legends explaining the windows.
- A composition using **two queries and field selection/transformations** if supported by your version, verifying that **two big numbers do not appear and the sparkline uses the right source**.

When no clean single-panel composition exists, **two clear panels beat one ambiguous Stat**. The goal is faithful data communication, not cramming everything into one widget.

---

## 13. End-to-End Workflow for Building a KPI Row

### Context

An operations team runs `checkout-api` using:

- **Prometheus** storing request counters and latency histograms.
- **Loki** storing application logs.
- **Tempo** storing traces (when instrumented with trace context propagation).
- **Grafana** for dashboards, Explore, variables, transformations, links, permissions, and provisioning.

Requirement: when on-call engineers open the production dashboard, they must immediately see **current traffic, error ratio, p95 latency, and backlog**, along with a 30-minute trend.

### Step 1 — Define the Four Quantities

| KPI | Query/metric | Unit | Reduction |
| --- | --- | --- | --- |
| Request throughput | `sum(rate(http_requests_total[...]))` | requests/s | Last |
| HTTP 5xx ratio | `5xx rate / all requests rate` | fraction → % | Last |
| HTTP p95 latency | `histogram_quantile(0.95,...)` | seconds | Last |
| Queue depth | `sum(payment_queue_depth)` | items | Last |

Select **Last** only when "current number" is truly the goal. If the business question is "peak backlog over 30 minutes", choose **Max** and relabel accordingly.

### Step 2 — Build One Reference Panel Template

Start with the HTTP 5xx card. Configure:

- Range query with `$__rate_interval`.
- **Stat**, **Show Calculate**, **Calculation Last (not null)**.
- **Graph mode Area**, **Unit Percent (0.0–1.0)**.
- Thresholds based on hypothetical `0.02`/`0.05`.
- Title and description documenting window and environment.

Verify raw values and final point in Explore. If the panel is empty, check datasource/labels/interval before tweaking styles.

### Step 3 — Duplicate Structure, Not Blind Thresholds

Duplicating panels preserves layout and saves effort, but you must update:

- **Query** to the right metric.
- **Unit** to match the new quantity.
- **Thresholds** and Color mode per that quantity's policy.
- **Calculation** if not measuring current state.
- **Title/Description** so the p95 card does not still say 5xx.
- **Data links** to the matching source and investigation flow.

Specifically, 5% error thresholds do not apply to queue depth or memory bytes.

### Step 4 — Test Under Multiple Conditions

Test the dashboard in these states:

1. **Healthy:** Number and color normal; steady sparkline.
2. **Spike:** Big number changes; sparkline displays peak or variation history.
3. **Recovery:** Big number returns to normal zone; sparkline still shows the earlier spike within the time range.
4. **No data:** Panel does not silently display stale values as live.
5. **Low traffic:** Error ratio can swing wildly; view alongside request rate.
6. **Multi-series:** Card does not unexpectedly show multiple numbers or wrong Reduce.
7. **Refresh/time range:** Try 15m, 1h, and absolute ranges to observe time effects.

### Step 5 — Link Actions

Add links from panels to detailed dashboards/queries or Explore preserving service, environment, and time range variables. From HTTP errors in logs, jump to traces in Tempo if logging/tracing are wired up. The sparkline helps decide **where to go next**, rather than explaining "why errors increased" by itself.

### Step 6 — Provision and Manage Permissions

When using provisioning/IaC files, stably store **dashboard JSON, data source UIDs, query definitions, units, thresholds, and links**. Never just copy panel visuals: query configuration and reduction determine content.

Apply teams/folders/dashboard permissions and appropriate **data source access permissions**. Never treat hiding a KPI or locking panel edits as backend data security if users still have permission to query the data source.

---

## 14. Troubleshooting: Big Number and Sparkline Mismatch

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Big number right, no sparkline | Instant query or single numeric point | Check Range query, Time+Value frame, and Graph mode |
| Sparkline has points, big number is No data | Reduction hits null, transform altered field, expression error | Inspect Data, Value options, and field type |
| Big number disagrees with curve's final point | Mean/Max chosen or multiple fields returned | Check Calculation, refId, transformations |
| Final value looks fine though pipeline stopped | Last (not null) grabbed stale sample | Check last timestamp and freshness metric |
| KPI turns green/red wrongly | Thresholds set in % scale mismatched to query | Verify raw fraction vs. percent and Unit |
| Chart looks steep despite tiny change | Sparkline autoscaling | Open detailed Time series with explicit axis |
| Very brief peak disappeared | Resolution/aggregation window too coarse | Shrink time range, inspect step and raw data |
| Colors differ between dashboard and editor | Different time range/variables or series/field overrides | Compare query and fields in Query inspector |
| Panel shows many small numbers instead of one KPI | Show All values or multiple numeric fields | Choose Show Calculate, filter fields, check grouping |
| Error ratio spikes when traffic approaches 0 | Low denominator or missing series | Display request rate alongside; inspect numerator/denominator |
| Log count and HTTP 5xx differ | Log count counts lines, not requests | Clarify unit and source; they need not be equal |
| Sparkline is just a flat line | Unchanging data, heavy downsampling, or null filler | Inspect raw samples, step, missing-data handling |

### Using Query Inspector in the Right Order

1. Record **service, environment, time range, refresh, and data source UID**.
2. Open **Inspect → Query** (or Query inspector) to inspect interpolated expression, query type, interval/step, and response.
3. Check **Data** to verify time series exist and final timestamps are fresh.
4. Compare the raw final point with the big number computed by Reduction.
5. Inspect Transformations, Value options, Unit, Thresholds, and Graph mode.
6. Cross-check in Explore or a Time series panel with the same query to see explicit axes.
7. Change **one factor at a time**, then Refresh.

This lets you isolate source faults, calculation errors, delayed data, and display settings.

---

## 15. Misconceptions to Avoid

**"The big number is the system's current value."** Not necessarily. It is the output of **Calculation** on the dataset in the time range. Last can be stale; Max is a past peak; Mean is not necessarily the current value.

**"An upward-sloping line means the system is degrading."** Not for every metric. Rising throughput can be good; rising backlog can be bad; rising cache hit ratio is usually good; rising error ratio is usually bad. Good/bad direction depends on **quantity definition and context**.

**"The sparkline shows no peak, so there was no incident."** Brief peaks can be hidden by downsampling, delayed ingestion, or query smoothing windows. Open Time series/Explore and check raw data before concluding.

**"A red number means an alert is firing."** Panel color thresholds and the **alert evaluator** are two separate configurations. Alerting has its own rules, evaluation intervals, pending periods, No Data behavior, and expressions.

**"One panel is enough to find root cause."** Stat + sparkline is an **overview**. Pinpointing cause requires breaking down metrics, inspecting logs/traces, deployment timestamps, and competing hypotheses.

---

## 16. Practice Exercises and Solutions

### Exercise 1 — Last or Mean?

A `queue_depth` time series across five consecutive timestamps has values `5, 10, 20, 15, 8`. You want the card to show the **latest** waiting item count while still showing that the queue reached 20.

**Question:** Which Calculation do you choose? What should the big number be? What series should the sparkline show?

### Exercise 2 — Is Max Still "Current"?

A Stat panel shows `1500 ms` while p95 points are `200, 300, 1500, 400, 250 ms`. Calculation is set to **Max**.

**Question:** Is the title "Current p95" appropriate? How should the title or Calculation be changed?

### Exercise 3 — Ratio and Thresholds

PromQL returns `0.035` for error ratio. The panel uses **Percent (0.0–1.0)**. Hypothetical policy: warning ≥ 2%, critical ≥ 5%.

**Question:** What does the big number display? What numeric values should raw thresholds be set to?

### Exercise 4 — Missing Sparkline

You use a Prometheus **Instant query** for `sum(rate(http_requests_total[5m]))`. Stat displays `80 requests/s` with no mini curve.

**Question:** What conditions must be checked to obtain a sparkline?

### Exercise 5 — Card Shows 3% Using Stale Data

Stat uses **Last (not null)**. The latest point has value 3% but its timestamp is 12 minutes old, whereas Prometheus scrapes every 30 seconds.

**Question:** Should 3% be treated as the current metric? What should be displayed/checked?

### Exercise 6 — Averaging Ratios

In 5-minute window A there is **1 error / 10 requests = 10%**. In 5-minute window B there are **10 errors / 1000 requests = 1%**.

**Question:** What is the arithmetic mean of the two ratios? What is the combined error ratio over all 10 minutes? If you want a big number for "total 10m error ratio", how should it be calculated?

### Exercise 7 — Sparkline and p95

Four p95 points from small windows are `200, 300, 400, 500 ms`. A user takes Mean to report "whole-hour p95 = 350 ms".

**Question:** Is that statement accurate? What data is needed to calculate the whole-hour p95?

### Exercise 8 — Cross-Signal Linking

Error ratio and Loki timeout-log count rise together. Can you immediately conclude the DB is the root cause? List three drilldown steps from the KPI.

### Suggested Answers

1. Choose **Last/Last (not null)** if data is fresh and of good quality. Big number **8 items**. Sparkline renders **5 → 10 → 20 → 15 → 8**.
2. Not appropriate; 1500 is the **range peak**, not current. Rename to `Peak p95 (window)` or use Last to show **250 ms**.
3. Big number ~**3.5%**. Raw thresholds are **0.02** and **0.05**; do not enter 2 and 5 when the field holds fractions.
4. Check **Range query**, sufficient timestamped samples, Graph mode **Area**, numeric field, transformations, and query options; a single-point Instant query does not form a trend series.
5. **No.** This is a stale sample. Add a freshness/last-sample-age indicator, verify scrape health, ingestion, query lookback, and No Data handling; never label it "live" unverified.
6. Mean of the two ratios is **5.5%**, whereas combined ratio = **11/1010 ≈ 1.089%**. For whole-window ratio, divide total errors by total requests over the same 10 minutes, not the Mean of two ratios.
7. **No.** Mean of p95s does not equal aggregate p95. You need the distribution/histogram buckets of all requests in the hour (or an appropriate statistical estimator), then compute the quantile over the aggregated distribution.
8. **Not yet.** Open Time series broken down by route/version/zone; correlate Loki logs in the same window and find a trace ID; open Tempo to inspect slow spans and verify dependencies/configs/deployments before stating a root-cause hypothesis.

---

## 17. Pre-Publish Checklist for a KPI Card with Sparkline

- [ ] The big number has clear **quantity, unit, scope, and Calculation**.
- [ ] The sparkline comes from a **time series with sufficient timestamps and numeric points**, not an instant scalar.
- [ ] Big number and sparkline share the **same definition**, or differences in query/window are clearly stated.
- [ ] Distinguished **Last/Max/Mean** and avoided taking Mean of ratios/p95s as an aggregate value.
- [ ] Unit matches raw field after query/transformations; fractions are not confused with percents.
- [ ] Thresholds are grounded in SLOs/capacity and share the field's unit.
- [ ] Color mode and Graph mode are legible in both light/dark themes and on real monitors.
- [ ] Do not interpret sparkline slope without knowing whether **increasing is good or bad** for that metric.
- [ ] Tested against **spikes, low traffic, No Data, late data, and stale Last**.
- [ ] Verified final value in **Explore / Query inspector**, especially with transformations.
- [ ] Paths exist to **detailed Time series, Loki logs, and Tempo traces** when needed.
- [ ] Dashboard variables, data source UIDs, permissions, and provisioning are verified.

## 18. Summary and Further Reading

**The big number lets you read the state; the sparkline lets you read the movement.** In a Grafana Stat panel, both components commonly share one time series: **Calculation** picks the representative value, while **Graph mode** displays the mini trend. A strong KPI card is not merely visually appealing—it has a reliable metric definition, unit, time range, reduction, thresholds, and data freshness.

When a big number looks abnormal, open detailed charts and follow links to Explore/Prometheus, Loki, and Tempo for evidence. Never infer root cause purely from a sparkline's shape or a KPI's color.

Official documentation for your Grafana version:

- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
