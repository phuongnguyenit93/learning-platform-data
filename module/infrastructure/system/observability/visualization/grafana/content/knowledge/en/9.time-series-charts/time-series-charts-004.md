# Distinguishing Hard Axis Bounds from Soft Axis Bounds

## Lesson Objectives

In a Grafana dashboard, a **Time series** panel displays the latency of `checkout-api`. The Y-axis is labeled from **0 to 1,000 ms**, yet the Prometheus query sometimes returns **1,450 ms**. If unsuitable axis limits are chosen, the anomalous point can be clipped out of the plot area, leading an on-call engineer glancing at the chart to assume latency never exceeded 1 second.

Two easily confused groups of options are **hard bounds** and **soft bounds**. Both affect the displayed Y-axis range, but how they respond when data crosses the threshold is different.

This lesson belongs to the **Time Series Charts** chapter in the module on designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners apply this knowledge when building panels and using Explore, variables, transformations, and signal linking to investigate incidents.

After this lesson, you will be able to:

1. Explain the difference between **fixed Min/Max** and **Soft min/Soft max** when Grafana computes the Y-axis domain.
2. Know when to lock a scale for comparison and when to preserve expansion capability for out-of-range anomalies.
3. Identify **clipping**: points exist in the query result but are not fully shown on the chart.
4. Configure axes for error rate, latency, CPU, memory, throughput, and fields with different units; use **Field overrides** when needed.
5. Check consistency across **raw data, Unit, Min/Max, Soft min/Soft max, thresholds, and alert rules**.
6. Practice on a hypothetical dashboard and correctly interpret cases with points outside the display range.

> **Principle:** Fixing axis bounds is a decision **about how to view data**. It does not alter the samples Prometheus/Loki/SQL returns and does not mean the system eliminated values outside the bounds.

---

## 1. What Does the Y-Axis Represent?

In a Time series panel, the **X-axis** is usually time; the **Y-axis** represents the quantity's value at each timestamp: requests/second, duration (ms or s), error rate (%), memory (bytes), or network speed (B/s).

To draw the chart, Grafana determines the **displayed value domain** of the Y-axis, such as `[0,100]` or `[0,150]`. This domain differs from the **actual queried value domain**.

Suppose the data is:

| Time | p95 latency (ms) |
| --- | ---: |
| 10:00 | 220 |
| 10:01 | 340 |
| 10:02 | 510 |
| 10:03 | 1,450 |
| 10:04 | 430 |

The dataset includes **1,450 ms**. If the author sets a hard Y-axis of `0–1,000 ms`, **the 10:03 point may exceed the plot area or be clipped at the top edge**. The query can still return `1,450`. With a soft domain using `Soft max = 1,000`, Grafana can **expand the axis** to include 1,450 ms.

### Diagram of Two Ways to View the Same Dataset

```mermaid
flowchart TB
  D["Returned data<br/>220, 340, 510, 1450, 430 ms"]
  D --> H["Hard axis<br/>Min = 0, Max = 1000"]
  D --> S["Soft axis<br/>Soft min = 0, Soft max = 1000"]
  H --> HC["Point 1450 exceeds display range<br/>risk of clipping"]
  S --> SC["Axis expands when data exceeds 1000<br/>point 1450 can be shown in full"]
```

The diagram illustrates the principle. Exact bound rendering also depends on Grafana version, visualization type, multiple axes/fields, and other settings; **never rely on axis-edge pixels to confirm exact values**.

## 2. What Are Hard Axis Bounds?

**Hard min/hard max** are values explicitly set as the **lower and/or upper limit** of the displayed domain. In Grafana's Time series UI, users typically find **Min** and **Max** under **Standard options** (or the corresponding field/axis section depending on version).

Example:

- `Min = 0`
- `Max = 100`
- Actual points: `10, 35, 70, 120`.

The axis is set to the **0–100** domain; the point **120** lies outside that domain. Grafana may clip the line/point segment exceeding the plot area. **You cannot conclude "the highest value is only 100" from this visual.**

### Advantages of Hard Bounds

- **Consistent comparison:** Two CPU utilization panels across two environments locked to `0–100%` keep identical axis scales over time.
- **Easier interpretation when the domain is strictly defined:** A quantity genuinely bounded from 0 to 100 can share the same axis across dashboards.
- **Avoid auto-scale illusions:** A change from 1% to 2% would span most of the chart height if auto-scaled tightly to 1–2%, even though it is tiny in absolute terms.
- **Framing a region of interest:** Useful when highlighting a fixed operating band on a dedicated panel.

### Disadvantages and Risks

- **Clipping:** Values beyond min/max can be partially or completely hidden from the plot area.
- **Hiding real anomalies:** A `1,450 ms` spike may look like it only touched a `1,000 ms` ceiling or vanish at the peak.
- **Misinterpretation when queries change:** If a query originally returned a `0–1` ratio and was later multiplied by 100 into `0–100%`, the old hard `0–1` axis makes the panel nearly useless.
- **Misleading when data definitions are broken:** Unexpected CPU utilization >100% may signal an instrumentation bug or multi-core accounting; a hard 0–100 axis hides the clue needed for investigation.

**Core point:** Hard bounds are a **display rule**, not a backend data filter and not an alerting rule.

## 3. What Are Soft Axis Bounds?

**Soft min/soft max** are **desired baseline levels** when Grafana automatically computes the value domain. They provide a steady frame while data **stays within** those levels, while still allowing **expansion** when data goes outside them.

Example:

- `Soft min = 0`
- `Soft max = 100`
- Initial batch: `15, 35, 65` → axis may cover roughly `0–100`.
- Later batch: `15, 35, 125` → auto-scale can raise the ceiling to include **125**, rather than locking at 100.

Soft bounds **do not guarantee** Grafana will always pin ticks at exact 0 and 100 in all situations; depending on the algorithm, the chart may add padding, round tick marks, or be influenced by other series on the same axis.

### Why Is Soft min = 0 Often Useful?

Suppose a panel shows a strictly positive request rate ranging from `95` to `105 requests/s`. Tight auto-scaling can make a 10 requests/s fluctuation look like a dramatic swing spanning the entire panel height.

Setting **Soft min = 0** encourages the chart to show variation relative to zero, making scale easier to read. If actual data goes negative due to a delta calculation or anomalous metric, soft min can still let the axis expand downward without hiding the values.

**Do not apply Soft min = 0 mechanically** if the goal is spotting small fluctuations around a baseline or signed measurements: temperatures, latency deltas, or offsets from a threshold may call for another scale.

### Direct Comparison

| Property | Hard Bounds: Min/Max | Soft Bounds: Soft min/Soft max |
| --- | --- | --- |
| Role | Fixes the display domain | Suggests a display domain for autoscale |
| When data stays inside band | Axis follows configured limits | Axis typically covers the soft band, adjustable |
| When data exceeds Max | Risk of **clipping out of the plot area** | Axis can expand to cover the new value |
| When data drops below Min | Risk of clipping at the bottom | Axis can expand downward |
| Stability when comparing | Very high | Can shift when extreme values appear |
| Detecting out-of-band spikes | Requires checking other indicators/tables | Usually easier to see |
| Best suited for | Fixed scale with a clear purpose | Operational dashboards that must show anomalies |
| Main risk | Hides out-of-range data | Huge spikes compress normal values |

Neither bound type is universally better. Choose based on the **investigation question** and **quantity characteristics**.

---

## 4. Concrete Numeric Cases

### 4.1. No Points Out of Band

Data: `20, 40, 75`.

| Configuration | Visible Axis | Meaning |
| --- | --- | --- |
| Auto unconfigured | Axis tight around data range, with padding | Highlights differences across 20–75 |
| Hard Min=0, Max=100 | Fixed 0–100 | Easy comparison across dashboard views |
| Soft min=0, Soft max=100 | Typically covers roughly 0–100 | Good scale readability, still expandable when needed |

### 4.2. Point Exceeding Ceiling

Data: `20, 40, 125`.

| Configuration | Consequence |
| --- | --- |
| Hard Max=100 | Point 125 **exceeds Y domain**, likely clipped |
| Soft max=100 | Autoscale can **expand to ≥125** (usually with padding) |
| No Max set | Autoscale follows data, typically includes 125 |

### 4.3. Negative Points

Data: `-8, 12, 20` (valid delta/offset values).

| Configuration | Consequence |
| --- | --- |
| Hard Min=0 | Value -8 may be clipped |
| Soft min=0 | When -8 appears, axis can expand below 0 |
| No Min | Auto-scales across both negative and positive regions |

**Do not set Min=0 on every metric** if the metric itself can be negative. Examples: temperature offset from baseline, signed rate of change, forecast error, or difference between two regions.

### 4.4. Extreme Outliers

Data: `20, 40, 1,000,000`.

Soft max prevents clipping the spike, yet autoscaling to 1,000,000 can squash 20 and 40 into a nearly flat line. In that case:

- Keep an **overview** panel showing the extreme outlier.
- Add a **zoomed or narrow time-range** panel to inspect normal behavior, noting its scope clearly.
- Consider a **logarithmic scale** if data is strictly positive and fits the question; log scales do not read like linear axes and require handling zeros/negatives properly.
- Add a **Stat/Table** showing the peak value or percentile with clear units.
- Avoid setting an arbitrary hard max just to make the chart "look nice"; if an intentional limit is needed, annotate it and give viewers a path to the full data.

---

## 5. Setting Min/Max and Soft min/Soft max in Grafana

The exact UI can vary by Grafana version, theme, permissions, visualization type, and field options. The common workflow for **Time series** is:

1. Open the dashboard, pick the Time series panel to adjust, and open **Edit**.
2. Verify the **data source, query, unit**, and time range. Before touching the axis, know whether the query returns `0.85 s` or `850 ms`.
3. Under **Standard options**, locate **Min** and **Max** to apply hard bounds when needed.
4. Under **Axis** (or the corresponding axis settings), locate **Soft min** and **Soft max**; set suggested bounds when the axis should expand if data exceeds them.
5. Inspect the **preview** over a time range containing both normal behavior and spikes.
6. If the panel has multiple fields with different units/axes, open **Field overrides** and verify axis options target the right field/series.
7. Save the panel and return to the dashboard at its actual size and time range; hover or open **Inspect → Data / Query inspector** to verify out-of-range samples.

**Do not set both hard and soft bounds on the same side of an axis unintentionally.** A hard max usually prevents "soft max expanding with data" from working. Check the preview and live data whenever mixing options.

### Reference Configuration Table

| Scenario | Unit in Grafana | Suggested Bounds | Why |
| --- | --- | --- | --- |
| HTTP request rate | requests/s | **Soft min=0**, Max auto | No fixed natural ceiling |
| HTTP error ratio `0–1` | Percent (0.0–1.0) | Soft min=0, Soft max matching 1 if field stays a fraction | Prioritizes seeing out-of-expectation values; verify actual unit |
| HTTP error rate `0–100` | Percent (0–100) | Soft min=0, Soft max=100 | Has an expected range while allowing invalid/anomalous metrics to show |
| Normalized CPU utilization | Percent (0–100) | Soft min=0, Soft max=100 | Reveals cases where source reports >100 for debugging |
| CPU usage in cores | CPU cores | Soft min=0; no hard max=100 | Value 1.8 is 1.8 cores, not 1.8% |
| p95 latency | seconds or milliseconds per query | Soft min=0, Max auto; optional soft max near SLO | Large spikes must be fully visible |
| Memory used | bytes (SI/IEC) | Soft min=0, Max auto | Memory capacity depends on node/pod |
| Queue depth | items | Soft min=0, Max auto | Abnormal backlog growth must not be hidden |
| Failed request count | count or requests/s | Soft min=0, Max auto | Data can surge sharply |
| Delta/offset from baseline | Unit of the delta | Leave Min/Max auto or soft min/max covering negative/positive | Do not clip negative values |

These are **practical guidelines**, not mandatory presets. For a strictly bounded physical quantity, hard bounds can help. However, when monitoring data quality or hunting instrumentation bugs, letting the axis expand provides extra diagnostic signal.

## 6. Hard Axis Is Neither a Filter Nor a Unit Conversion

Before adjusting an axis, know where bounds sit in the data pipeline:

```mermaid
flowchart LR
    A["Exporter / application"] --> B["Prometheus / Loki / SQL"]
    B --> C["Query<br/>result can exceed 100"]
    C --> D["Data frames / transformations"]
    D --> E["Axis domain<br/>Min/Max or Soft min/max"]
    E --> F["Time series plot area"]
    C -.-> G["Inspect / Explore<br/>view raw values"]
```

Changing **Min, Max, Soft min, or Soft max** does NOT:

- **Filter series** via PromQL/LogQL/SQL conditions.
- **Limit results** returned from the data source.
- **Convert values**, such as multiplying by 100 to turn a fraction into a percentage.
- **Delete points** exceeding the limit from storage.
- **Configure an alert rule** in Prometheus, Loki, or Grafana Alerting.

If you want to cap values in a query, an expression like `clamp_max(metric, 100)` in PromQL **actually alters the returned values**. The panel then loses the true magnitude of points above 100. Use it only when business logic requires it and document its meaning clearly. Never use clamp to hide spikes from an investigation dashboard.

### Example: Error Ratio and Multiplying by 100

PromQL returning an error ratio as a **fraction from 0 to 1**:

```promql
sum(rate(http_requests_total{
  service="checkout-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

Assume `0.08` means **8%**.

There are two valid setups:

| Query | Raw Value | Unit | Soft Max Matching Raw Value |
| --- | ---: | --- | ---: |
| Keep fraction | 0.08 | Percent (0.0–1.0) | 1 |
| Multiply by 100 in PromQL | 8 | Percent (0–100) | 100 |

If the query already multiplies by 100 while hard Max=1, the chart risks **clipping nearly all data**. If an author sees "the axis exceeds 100," they must check whether the query is a fraction or percentage and whether `status`/denominator are consistent—rather than immediately forcing Max=100 and ignoring the bug.

### Example: Source Latency Is in Seconds

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

The output is **seconds**, because the classic histogram bucket `le` uses seconds.

- If the query returns `1.45` and you want to read it as 1,450 ms, keep **Unit = seconds** so Grafana formats appropriately, and set Soft max e.g. `1` (corresponding to 1 second).
- If you multiply the whole query by `1000` to return **1450**, set Unit to **milliseconds** and Soft max to `1000`.
- Do not set Max=1000 with raw `1.45 seconds` thinking you capped it at 1 second: `1000` in that case means **1,000 seconds**.

**Min/Max accept numbers in the unit of the field after query/transformation**; they do not infer "ms" from the panel title.

---

## 7. Choosing Bounds Based on the Operational Question

### 7.1. When Prioritizing Cross-System Comparison

Suppose two panels show normalized CPU ratio using the exact same definition:

- Cluster A: 35–55%.
- Cluster B: 80–92%.

If each panel auto-scales tightly to its data, Cluster A's line may look more volatile than B's despite lower absolute utilization. A shared **0–100%** scale makes utilization easy to compare.

Two approaches apply here:

1. **Hard 0–100%** for presentation dashboards showing normalized utilization, **provided** out-of-range values are handled or tracked via a complementary panel.
2. **Soft 0–100%** for operational dashboards, so anomalies appear if a source or query returns >100.

If using hard bounds to preserve comparability, include a **Stat for max value**, a table, or an out-of-range warning signal, and document clearly that the chart has fixed bounds. Otherwise, clipping out-of-band values can hide pipeline bugs.

### 7.2. When Prioritizing Incident Detection

p95 latency, queue depth, retry rate, and error count typically have long-tailed distributions. **Hard max** can be dangerous because the very spikes on-call engineers care about most exceed the threshold.

A usually better configuration:

- **Soft min=0** if the quantity is non-negative.
- **Soft max** near the normal operating band or SLO if an initial frame is desired.
- Allow auto-scale to raise the ceiling during spikes.
- Add a **threshold** reflecting the SLO/operating limit, keeping thresholds distinct from axis bounds.
- Provide **log/trace data links** to investigate peak timestamps.

When an extreme spike compresses other points, add a secondary panel with a narrower time range or percentile breakdown while keeping the view that reveals the spike.

### 7.3. When the Axis Must Show Both Negative and Positive Values

Latency delta between two versions can be **-50 ms** or **+100 ms**. Hard min=0 hides improvements below 0. Consider auto-scale or two-sided soft bounds, e.g., soft min=-100, soft max=100, with a `0` reference line.

Not every metric defaults to "minimum equals 0": throughput is normally non-negative, whereas **deltas, gauge rates of change, temperatures, or offsets** can be negative.

### 7.4. Multiple Series and Multiple Axes

A Time series panel might contain **request rate (requests/s)** and **error ratio (%)**. Do not put both on a single unexplained Y-axis; the larger-magnitude series will overwhelm the smaller one, and a hard max suited to a ratio would clip request rate.

Options:

- **Prefer splitting panels** when the two quantities have different units/questions.
- If combining is truly necessary, use **Field overrides** to assign units and matching **axis placement/scale** per field, with clear axis labels.
- Check which **axis/field** hard/soft bounds apply to; an override matching by series name can break if query aliases change.
- Document whether left and right axes share baselines, linear/log scales, and units.

When applying **axis soft bounds** with multiple series sharing an axis, the data domain includes all visible series. A single series spiking to 10,000 will expand the entire axis, even for another series staying within 0–100.

---

## 8. Related Display Settings That Are Not Hard/Soft Bounds

When a chart behaves unexpectedly, distinguish these separate options:

| Option | Effect | How It Differs from Min/Max |
| --- | --- | --- |
| **Unit** | Formats the value's unit | Does not turn 1.45 seconds into 1450 merely by setting Unit = milliseconds |
| **Decimals** | Number of decimal digits shown | Does not change data or clip the axis |
| **Thresholds** | Lines/colored regions marking limit breaches | Does not hard-lock the axis; can sit outside the visible domain |
| **Scale distribution** | Linear/logarithmic and tick spacing | Changes spacing between values, not Min/Max |
| **Center zero** if supported | Centers the axis around 0 | Does not replace checking actual negative/positive domain |
| **Fill opacity, line width, points** | Line and point drawing style | Does not alter raw query results |
| **Connect null values** | How lines bridge gaps with no points | Does not create real samples in the backend |
| **Stacking** | Adds/stacks multiple series visually | Can push the combined total beyond individual series bounds |
| **Transformations** | Filters, reduces, joins, calculates data frames | Can change plotted values before axis bounds apply |
| **Time range, step, Max data points** | Selects samples and time resolution | Affects the returned/displayed point set, unlike Y clipping |
| **Data source retention** | Determines whether historical data exists | Unrelated to soft/hard axis settings |

Note **stacking** in particular: if two series are 70% each and stacked to 140%, a hard 0–100 axis can clip the top. Even when each series is valid, the stacked presentation can exceed expected limits.

---

## 9. Verifying Clipping with Explore and Query Inspector

A very common mistake: a user sees the Y-axis stop at 100 and assumes the query never exceeded 100. Verify as follows:

1. **Lock the time range** around the known spike, e.g., 10:00–10:15, and note variables/service/environment.
2. Open **Inspect → Data** or **Query inspector** on the panel; inspect the response/data frames per your Grafana version.
3. Locate the 10:03 timestamp and raw value. If raw is `1450` while hard Max=1000, the data **reached the panel** but lies outside the display domain.
4. Open **Edit panel**, temporarily remove hard Max or switch to Soft max; check whether the 1450 point appears in full.
5. Inspect **transformations and Field overrides**: a Reduce/Filter/Calculation step may have altered results before the axis applied.
6. If the point is missing from raw data, inspect the query/time range, variables, scrape/step, time shift, retention, and source in **Explore**; there is not enough evidence yet to blame the axis.
7. Return to the dashboard at actual panel dimensions to confirm; document changes and rationale in the description/provisioning commit where appropriate.

### Two Diagnostic Questions

**Is there raw data outside the axis domain?**

- **Yes:** Most likely an axis choice or transformation/visualization issue. Fix Min/Max/Soft min/Soft max, review overrides and panel goals.
- **No:** Axis settings cannot make data appear that the backend never returned. Investigate query, datasource, sampling, ingestion, or time range.

**Is the out-of-range value valid?**

- **Valid:** e.g., p95 climbing over 1 second, queue depth rising; it should be shown clearly.
- **Potentially invalid:** e.g., a 120% ratio from a broken denominator; it should still be **detected and investigated** rather than silently clipped.

### Note on Using Tooltips

Tooltips help read exact values on rendered points, but **never treat the inability to hover over a clipped section as proof the point does not exist**. Raw data/Query inspector is the primary check for true values; tooltips are an aid.

---

## 10. Thresholds, Alerting, and the "Looks Safe" Risk

### 10.1. Threshold Lines Differ from Axis Bounds

Suppose the latency target is **p95 < 500 ms**. You configure:

- **Threshold = 500 ms** to shade regions or mark SLO breaches.
- **Hard Max = 1000 ms** to lock the axis.
- Actual p95 hits **1450 ms**.

The threshold line marks the **acceptable limit**, whereas Hard Max defines the **chart frame**. The 1450 point can extend past the plot area and still be a severe incident. Never conclude "it stayed under 1000" just because the plotted line looks capped at 1000.

With **Soft max=1000 ms**, the 1450 point is plotted in full, showing viewers the true severity of the breach.

### 10.2. Alert Rules Operate Independently of Axes

A Grafana Alerting rule or Prometheus alert rule normally evaluates **the query expression and threshold condition**; setting Max on a Time series panel **does not** make the alert evaluator use axis-clipped numbers.

For example, a PromQL query returning **seconds**:

```promql
histogram_quantile(
  0.95,
  sum by (le)(
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

If the SLO is 500 ms, the query threshold is **0.5 seconds**, not 500. Chart Min/Max do not convert units or rule thresholds.

When a chart and an alert disagree:

1. Compare whether **queries/expressions** are actually identical.
2. Check time range, window/step, and evaluation interval.
3. Verify Unit and seconds ↔ milliseconds conversion.
4. Check thresholds, hard/soft bounds, and field overrides.
5. Inspect the alert rule where it executes; do not infer solely from the panel UI.

### 10.3. Do Not Use Hard Max to Hide Alert Signals

Hard bounds can suit executive/presentation dashboards with fixed comparison targets, but an **incident response** dashboard must prioritize seeing extremes. If hard bounds are mandatory, pair them with a Stat/Top-value panel or an explicit indicator whenever data exceeds the plot bounds.

---

## 11. Practice: Investigating a p95 Spike with Two Axis Types

### Exercise Dataset

Assume `checkout-api` sends latency data to Prometheus as a classic histogram `http_request_duration_seconds_bucket`. Learners need to build a p95 panel for monitoring and incident investigation.

PromQL:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

The output is **seconds**. Set **Unit = seconds**, knowing Grafana can pick an appropriate time display format if millisecond readability is desired. If you explicitly multiply by `1000` in the query for `milliseconds`, apply the same convention across the entire panel.

Illustrative data converted to ms:

| Timestamp | p95 (ms) |
| --- | ---: |
| 10:00 | 220 |
| 10:01 | 340 |
| 10:02 | 510 |
| 10:03 | 1,450 |
| 10:04 | 430 |
| 10:05 | 310 |

### Part A — Hard Axis

1. Create a **Time series** panel with the query above; confirm the raw result is in seconds.
2. Set **Min = 0, Max = 1** if the query returns seconds (equivalent to 0–1000 ms).
3. View the 10:00–10:05 range and inspect the plot region at 10:03.
4. Open **Inspect → Data** or Query inspector and confirm the value at 10:03 is roughly `1.45` seconds if the live dataset includes the illustrative point.
5. Note: the point exceeds hard Max; it can be clipped in the chart even though raw data holds a higher value.

### Part B — Soft Axis

1. Remove hard Max from the panel; set **Soft min = 0, Soft max = 1** in seconds.
2. Open the same time range and query.
3. Observe Grafana expanding the axis domain to include `1.45` seconds.
4. Verify the illustrative SLO threshold, e.g., `0.5` seconds, appears in the right place.
5. Note the trade-off: the spike is fully visible, while the 220–510 ms baseline points look more compressed compared to zooming in.

### Part C — Comparing Both Panels

Place two panels side by side with the same query, unit, and time range:

| Panel | Bounds | Question | What Must Be Stated |
| --- | --- | --- | --- |
| **Latency with fixed range** | Hard 0–1 s | Compare scale within standard band | Values >1 s may be clipped; check raw/Stat |
| **Latency with flexible range** | Soft 0–1 s | Investigate all spikes | Axis rescales when extremes occur |

For production dashboards, pick the panel for the audience. If viewers are on-call engineers needing to catch unbounded spikes, **soft bounds or auto-scale** usually helps more. If viewers compare multiple clusters on a fixed scale, hard bounds can fit provided **out-of-range exposure is clearly communicated**.

### Part D — Linking Logs and Traces

If the 10:03 point rises to 1.45 seconds:

1. Use a data link or Explore to select the window around 10:03 and `service=checkout-api`.
2. Query Loki for `timeout`, `retry`, `connection pool`, or corresponding errors.
3. If a trace ID or exemplar exists, open Tempo to inspect slow spans.
4. Do not conclude root cause simply because the chart hit a hard ceiling; gather evidence from logs/traces, dependency status, and deploy timing.
5. Persist panel/axis options via dashboard provisioning if the team uses Git/IaC; document units, purpose, and clipping risks.

---

## 12. Common Mistakes When Configuring Axes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Line hits ceiling and loses its peak | Hard Max is smaller than actual value | Check raw data; remove Max or switch to Soft max |
| Chart is clipped at the bottom with negative values | Hard Min = 0 | Review metric definition; use appropriate auto/soft min |
| Chart suddenly looks "flat" after a spike | Auto-scale dominated by extreme outlier | Keep overview panel, add zoomed panel/max table |
| Soft max=100 selected yet axis exceeds 100 | Real data >100 exists or another series shares the axis | This may be expected behavior; check raw values |
| Chart shows "0–1" instead of "0–100%" | Query uses 0–1 fraction, Unit/axis mismatched | Select Percent (0.0–1.0) and set bounds in raw fraction |
| CPU exceeds 100 despite Soft max=100 | Query measures CPU cores, multi-core, or faulty data | Check unit/query; do not force percentage |
| Threshold 500 is "invisible" | Axis is 0–1 seconds or 0–100 ms | Align threshold and unit; inspect raw query |
| One series still clips despite soft bounds | Hard override still applies or different axis | Check Standard options, overrides, and axis placement |
| Dashboard panel differs from Edit panel | Different width, time range, variables, or Min/Max overrides | Check preview and live dashboard, open Query inspector |
| No data even after removing Max | Backend/query returns no frame, wrong labels/time range | Check datasource/Explore; axes do not generate data |

---

## 13. Y-Axis Design Checklist for Time Series

Before publishing a Grafana dashboard:

- [ ] Know the **quantity, metric type, and raw unit** of every series.
- [ ] Clarify the question: fixed-scale comparison or extreme-value detection?
- [ ] Know that **Min/Max (hard)** restricts the display domain and can cause clipping.
- [ ] Know that **Soft min/Soft max** are suggested limits allowing auto-scale beyond the band.
- [ ] Tested against data containing both baseline and above-threshold spikes.
- [ ] Did not set Hard Min=0 on potentially negative metrics when negative values must be seen.
- [ ] Did not set Hard Max=100 solely because a metric mentions "CPU" or "percent" without verifying normalization.
- [ ] Unit and bounds use the **same numeric unit returned after query/transformation**.
- [ ] Thresholds and alert rules match in unit and are verified independently.
- [ ] With multiple fields/axes, verified overrides actually target the intended series.
- [ ] Did not confuse clipping with sampling, retention, No data, or transforms dropping points.
- [ ] Provided a path to inspect **raw data / Query inspector / Explore** and documented fixed axis limits.
- [ ] Dashboard description/provisioning explains axis choices for maintainers.

## 14. Self-Check Questions

**Question 1 — Understanding the mechanism.** Data is `20, 50, 130`. If Hard Max=100 is set, does 130 disappear from the query result? If Soft max=100 is set, what can Grafana do?

**Question 2 — Display rules.** An Error rate panel returns `0.08` as a 0–1 fraction. The author sets Unit **Percent (0–100)** and Soft max=100. Why might viewers misread the error rate?

**Question 3 — Spotting spikes.** p95 latency has points 300, 420, 1450 ms. One panel has Hard 0–1000 ms, another has Soft 0–1000 ms. Which panel generally shows the 1450 ms spike more completely?

**Question 4 — Comparing two clusters.** Cluster A has 45–55% CPU, cluster B has 80–90% CPU, both measured as 0–100%. When comparing absolute utilization, what should be avoided in axis setup? What bounds can be used?

**Question 5 — CPU cores.** PromQL `rate(process_cpu_seconds_total[5m])` returns `1.6`. A learner states "CPU is only 1.6%, so set Max=100." What is wrong with this statement?

**Question 6 — Negative/positive.** A panel measuring delta latency has `-30`, `+20`, and `+50 ms`. What can happen with Hard Min=0? How does Soft min=0 differ?

**Question 7 — Alerting.** A latency query returns `1.45` seconds while the axis has Hard Max=1. Can an alert rule for p95 > 0.5 seconds still fire? Why?

**Question 8 — Isolating failures.** A panel is blank after setting Max=100. Query inspector also shows the response has no rows/series. Is there enough evidence to say Max=100 emptied the query?

### Reference Answers

1. **No.** Hard Max primarily affects the plot region, so 130 can still exist in the raw response. Soft max allows the axis to expand to show values >100.
2. `0.08` is **8%** if the source returns a fraction; Unit Percent (0–100) makes viewers see roughly **0.08%**, off by 100×. Use Percent (0.0–1.0) with bounds in fractions, or multiply by 100 in the query and use Percent (0–100).
3. **Soft 0–1000 ms** generally shows the full spike better; Hard Max=1000 can clip the excess.
4. Avoid letting each panel auto-scale tightly around its data, which makes comparing utilization levels difficult. A shared **0–100%** scale can be used; hard vs. soft depends on prioritizing fixed comparison vs. seeing out-of-range anomalies.
5. `1.6` means roughly **1.6 CPU cores** consumed on average, not 1.6%. Getting % capacity requires the right quota/core-count denominator, and bounds must match the query's actual unit.
6. Hard Min=0 can clip `-30 ms`. Soft min=0 lets the axis expand downward when negative values appear.
7. **Yes.** Alert rules evaluate their own query/threshold; a hard panel axis does not clamp the query value to 1 second. Check the actual rule expression and evaluation logic.
8. **Not yet.** Axes do not create or delete raw series. Check data source, query/time range, labels, permissions, ingestion, and response; if the raw response is empty, the problem is not simply clipping.

---

## 15. Takeaways and Further Reading

**Hard Min/Max fix the axis domain; Soft min/Soft max suggest an axis domain and allow expansion when data exceeds the range.** When the goal is observing dangerous fluctuations, never let hard bounds hide spikes. When comparing multiple panels on a uniform standard, hard bounds can help, provided they are clearly explained.

To use them properly, always trace **what number the query returns → which unit → which transformation → what domain the axis draws → which threshold/alert**. Use Query inspector/Explore to verify raw values before concluding a dashboard captures the full incident. When needed, pivot from anomalous events to Loki logs and Tempo traces for additional evidence.

Official documentation to reference by Grafana version:

- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
