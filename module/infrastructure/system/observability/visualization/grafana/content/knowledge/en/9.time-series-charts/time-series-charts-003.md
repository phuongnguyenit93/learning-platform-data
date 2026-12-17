# Configuring Axes, Units, and Value Ranges

## 1. Why Do Axes and Units Determine How a Chart Is Understood?

A *Time series* chart in Grafana does not only need an accurate query. The exact same data series can be misinterpreted if **the numeric axis lacks a unit**, **axis bounds hide variation**, or **two different quantities share the same scale**.

Suppose a checkout service returns the following values:

| Signal | Value from Query | Correct Interpretation |
| --- | ---: | --- |
| Request rate | `120` | Around 120 requests/s |
| HTTP 5xx ratio | `0.035` | 3.5% error rate if the result is on a 0–1 scale |
| p95 latency | `0.8` | 0.8 seconds, equivalent to 800 ms |
| In-flight requests | `34` | 34 requests currently being processed at measurement time |

If the author sets the unit to **Percent (0–100)** for the ratio `0.035`, viewers may read it as **0.035%** instead of **3.5%**. If they set **milliseconds** for `0.8` when it is actually in seconds without converting appropriately, viewers may underestimate latency. If they lock the Y-axis to `0–1` for latency while values occasionally reach `2.3 s`, the portion exceeding the frame can be clipped out of view.

This lesson belongs to the **Time Series Charts** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module focuses on designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. In this lesson, we focus on **how to configure axes, units, and value ranges of a Time series panel** so on-call engineers can read them quickly without misinterpreting their meaning.

After this lesson, you will be able to:

1. Distinguish between the **X time axis**, **Y value axis**, source unit, and display unit.
2. Select appropriate units for requests/s, error ratios, latency, and resources.
3. Use **Min, Max, Soft min, Soft max**, zero points, and scale modes intentionally.
4. Configure axis placement, axis labels, legends, and **field overrides** when multiple series are present.
5. Know when a chart with **dual Y-axes** helps and when it distorts intuition.
6. Verify charts using Explore, source data, and anomaly scenarios.

> **Principle:** Axis configuration changes **how viewers see the data**; it does not fix metric names, labels, numerators/denominators, or query calculations. To fix an incorrect measurement, you must return to the query and the data source.

## 2. The Time Series Model in Grafana

A Time series panel accepts results that can be plotted over time: at minimum, it needs **timestamps** and **numeric values** for the relevant series. Labels or other fields can be used to distinguish entities such as service, route, or instance.

```mermaid
flowchart LR
    A["Prometheus / compatible source<br/>Timestamped metrics"] --> B["Query / data frame<br/>Time · Value · Labels"]
    B --> C["Field configuration<br/>Unit · Min/Max · Scale · Overrides"]
    C --> D["Time series panel<br/>X = time, Y = value"]
    D --> E["Read trends and open Explore<br/>when anomalies occur"]
```

Suppose a source returns pairs of numbers:

| Timestamp | Checkout requests/s | Checkout p95 latency (seconds) |
| --- | ---: | ---: |
| 10:00 | 120 | 0.30 |
| 10:01 | 135 | 0.32 |
| 10:02 | 128 | 1.10 |
| 10:03 | 140 | 0.42 |

If both are plotted on a single `0–150` Y-axis, the latency line ranging roughly `0–1` sits flat near the bottom, making the 1.10-second spike hard to notice. That is a problem of **different units and different scales**, not an absence of latency variation.

### 2.1. X-Axis: Timestamps

In a standard Time series panel, the **X-axis represents time**, based on data timestamps and the time range Grafana queries. Related settings include:

- **Dashboard time picker**: choose `Last 15 minutes`, `Last 6 hours`, or an absolute From/To range.
- **Panel time overrides** if configured: Relative time or Time shift can make a panel view a different window than the global range under supported conditions.
- **Timezone**: displayed hour labels can be UTC or the dashboard/user timezone.
- **Resolution (step/interval)** and **max data points**: affect the number of points fetched and point density on the time axis.
- **Calculation range inside the query**, such as `[5m]` in PromQL `rate()`: the evaluation window at each point, not the length of the entire chart.

Do not use Y-axis `Min/Max` as a substitute for adjusting the **time range**. To inspect an error peak at 14:05, narrow the X-axis using the time picker, zooming, or opening Explore at that exact timeframe.

### 2.2. Y-Axis: Values and Semantics

The Y-axis describes the **numeric quantity** of each series, such as requests/s, error percentage, or duration. Four primary decisions are:

1. **Unit**: whether viewers read requests/s, %, seconds, bytes, etc.
2. **Range**: whether the axis auto-scales, fixes Min/Max, or uses Soft min/Soft max.
3. **Scale**: linear, logarithmic, or symlog when supported by the visualization/version.
4. **Placement**: left, right, or hidden axis, and whether a secondary axis is used.

A readable chart usually measures **one type of quantity**. Plotting multiple series with the same unit is normal; mixing error percentage with memory capacity on the same axis requires very careful consideration.

## 3. Before Configuring Axes: Verify the Source Data

Do not pick a unit based solely on the panel title. Identify **metric semantics** and the **native unit** from instrumentation.

Suppose Prometheus hypothetically has:

| Illustrative Metric | Source Type | Native Meaning |
| --- | --- | --- |
| `http_requests_total` | Counter | Total counted requests |
| `http_request_duration_seconds_bucket` | Classic histogram buckets | Latency distribution, in seconds |
| `http_requests_in_flight` | Gauge | Requests currently being processed |
| `process_resident_memory_bytes` | Gauge | Resident memory size, in bytes |

These are **hypothetical names and labels** that do not automatically exist in every environment. In Explore, check the actual metrics and labels such as `service`, `environment`, `route`, and `status` before using any example.

### 3.1. Request Rate Is a Speed, Not a Cumulative Counter

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

The query returns **requests/s**. The panel should use the matching unit. If you plot `http_requests_total` directly and title it "Requests/s," the Y-axis still represents a cumulative counter, not throughput.

### 3.2. HTTP 5xx Ratio Is a Proportion

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

The result lies on a **0–1 scale** when the numerator is a proper subset of the denominator and the denominator is valid. A value of `0.035` corresponds to `3.5%`.

If you want the query to return a 0–100 scale, multiply by `100`:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  environment="prod",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

**The two variants must be paired with two different units**. If there are no requests or matching error series, the query may return missing data or undefined values. Do not assume `No data` means 0% errors.

### 3.3. Latency Must Preserve Its Seconds Unit

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="prod"
      }[5m]
    )
  )
)
```

The result is **p95 latency in seconds**, because the source metric is a classic histogram measured in seconds. When choosing to display milliseconds, verify how Grafana formats and scales the unit you select. One transparent approach is to **multiply by 1,000 in the query** to return milliseconds and choose the milliseconds unit; if you rely on an auto-scaling unit in Grafana, test it against a known value.

Do not calculate "service-wide p95" by averaging per-instance p95 values; with classic histograms, aggregate bucket rates by `le` and the grouping scope before calling `histogram_quantile()`.

## 4. Choosing Units: Meaning Matters More Than Decoration

In Grafana, **Standard options → Unit** or the equivalent field configuration section lets you pick formatting/display behavior. Menu location and section names can vary by version and visualization.

| Quantity | Query Value | Unit to Consider | How It Reads |
| --- | ---: | --- | --- |
| Request rate | `120` | Requests/s or matching rate unit | 120 requests/s |
| Error ratio (0–1) | `0.035` | **Percent (0.0–1.0)** | 3.5% |
| Error percent (0–100) | `3.5` | **Percent (0–100)** | 3.5% |
| Latency in seconds | `0.8` | Seconds; verify auto-scaling behavior | 0.8 s, which may render as 800 ms with appropriate formatting |
| Latency multiplied by 1,000 | `800` | Milliseconds | 800 ms |
| Memory | `1073741824` | Bytes (IEC) if GiB is desired | 1 GiB |
| Open connections | `34` | None or appropriate count unit | 34 connections |
| CPU ratio 0–1 | `0.75` | Percent (0.0–1.0) if defined as a fraction | 75% |
| Network throughput | A bits/s or bytes/s value | Pick the exact unit family | Do not confuse b/s with B/s |

### 4.1. Two Percentage Units Frequently Confused

**Percent (0.0–1.0)** is used when the query returns **a fraction of one**. For example, `0.035` → `3.5%`.

**Percent (0–100)** is used when the query returns **a value already expressed as a percentage**. For example, `3.5` → `3.5%`.

If you both multiply by `100` in PromQL and pick a unit expecting a 0–1 fraction, the display scales up again; if you omit both, viewers see a tiny misleading ratio. Decide **which scale the query returns** before picking the unit.

### 4.2. Bytes, Bits, SI, and IEC

**Bytes (SI)** units normally use decimal multiples (kB, MB, GB); **Bytes (IEC)** use binary multiples (KiB, MiB, GiB). For example, `1,073,741,824 bytes` equals exactly `1 GiB`, but does not equal `1 GB` in base 10.

Similarly, `8 bits` equals `1 byte`. If the source measures **bytes/s**, do not set the axis to **bits/s** and assume automatic conversion without verifying. Unit formatters support different formatting/scaling rules; the safe way is to compare a known raw value from the query against the rendered display.

### 4.3. Decimals and Precision

**Decimals** controls how many fractional digits are displayed without altering the underlying data. For instance, an error rate of 0.042% can round to **0.0%** if only one decimal place is shown. When SLO thresholds are very tight, choose matching display precision.

Conversely, showing 10 decimal places on an operational panel creates clutter. Match decimal places to measurement precision and the decision required, not mere aesthetics.

## 5. Configuring Y-Axis Placement and Readability

In the Time series editor, the axis configuration group typically offers options such as **Placement**, **Label**, **Width**, **Show/Hide**, or equivalents depending on the version and visualization.

### 5.1. Left, Right, and Hidden Axes

- **Left:** the usual choice when plotting a single quantity, allowing viewers to read the scale quickly.
- **Right:** useful when a second axis is needed for another quantity or a specific layout change is desired.
- **Hidden:** may fit a specialized layout, but makes estimating values difficult without alternative labels/tooltips.

If both left and right axes are present, clearly indicate **which line belongs to which axis**. Having two independent auto-scaled axes can easily make two lines appear positively or inversely correlated purely from scale selection.

### 5.2. Axis Label and Width

Instead of leaving an axis showing only `0, 20, 40`, you can attach a label like **Requests/s**, **HTTP 5xx (%)**, or **Latency (ms)**. However, if Grafana already displays units directly on tick marks and legends, avoid redundant text that narrows the plot area.

When placing multiple panels side by side, automatic axis widths may differ because digit counts and unit strings vary. Some versions allow setting **Axis width** to align plot regions relatively; use that option only when it genuinely improves comparison.

### 5.3. Axes Cannot Fix a Wrong Measurement

If a PromQL query returns p95 `0.8 seconds` while the panel title claims "0.8 ms," swapping left/right axis placement or line colors solves nothing. First verify the source unit and any conversion.

## 6. Min, Max, and Y-Axis Value Range

**Value range** determines which values span from the bottom to the top of the plot area. When left on **auto**, Grafana typically chooses a range based on the available data and visualization settings. In some cases, constraining the axis helps preserve comparability or business meaning.

### 6.1. Min and Max (Hard Bounds)

Setting **Min = 0, Max = 100** for a panel displaying percentages on a **0–100 scale** can be helpful because viewers immediately know where 0% and 100% sit. For ratios on a 0–1 scale, the corresponding bounds must be **Min = 0, Max = 1**.

| Case | Reasonable Bounds to Try | Condition |
| --- | --- | --- |
| HTTP 5xx (%) query multiplied by 100 | `0–100` | Numerator is a subset of total requests and denominator is valid |
| Ratio on 0–1 scale | `0–1` | Query is not multiplied by 100 |
| CPU utilization in % | `0–100` | CPU definition is genuinely bounded in this range |
| Capacity usage gauge | `0–capacity` | Capacity is known in advance and updated when changed |
| p95 latency | **Do not fix max too low** | Latency can exceed expected thresholds |
| RPS | Usually start with autoscale | Traffic can surge unexpectedly |

**Risk of a hard Max:** if p95 latency climbs to `2.3 s` while Max = `1 s`, data outside the axis bounds can be **visually clipped** or fail to show the severity of the breach. On-call engineers must inspect tooltips/Explore and adjust the range so dangerous spikes are never hidden.

**Risk of Min greater than 0:** an error chart rising from 1.0% to 1.2% can look like a dramatic surge if the axis spans only 0.98% to 1.22%. That may help when inspecting minor drift, provided the axis is clearly labeled and not presented as rising from 0 to 1.2%.

### 6.2. Soft Min and Soft Max (Soft Bounds)

**Soft min/Soft max** establish desired reference bounds for auto-scaling without intentionally clipping data that goes beyond them. For example:

- A latency panel typically fluctuates between 0–300 ms, occasionally spiking to 1.5 s.
- Set **Soft min = 0**, **Soft max = 500 ms** (after ensuring the query and axis share the same scale).
- When values exceed 500 ms, the chart can still expand the axis to show the spike instead of clamping at 500 ms.

This is useful when you want a steady axis during normal operation while still **seeing outliers**. Exact behavior depends on the version/visualization; test with data containing real spikes.

| Option | Purpose | Risk When Misused |
| --- | --- | --- |
| **Auto** | Automatically fits range to data | Two panels from different timeframes get different scales and invite false comparisons |
| **Min/Max** | Sets hard limits on the axis | Can hide values exceeding the limit |
| **Soft min/max** | Keeps a preferred range while letting the axis expand | Does not replace checking tooltips/queries during spikes |
| **Centered zero** if supported | Centers the axis around 0 for mixed negative/positive data | Wastes empty space on strictly positive metrics |
| **Field min/max** or equivalent | Uses data range per field when appropriate | Harder to compare multiple series on one scale |

### 6.3. Distinguish Axis Bounds from Alert Thresholds

Suppose the operational target is **p95 latency must not exceed 800 ms**. These three things differ:

1. **Threshold = 800 ms**: visually marks a level of concern on the panel.
2. **Max = 800 ms**: sets an axis ceiling, risking hiding values above it; **discouraged** if you need to see incident severity.
3. **Soft max = 800 ms**: encourages a reference range up to 800 ms while still allowing expansion when values exceed it.

A threshold on a Time series panel **does not create an alert rule**; Grafana Alerting requires its own configured query and evaluation condition.

## 7. Linear, Logarithmic, and Symlog Scales

Many panels use a **linear** scale because equal distances on the Y-axis represent equal numeric differences. However, when values span multiple orders of magnitude—such as 1 request/s alongside 100,000 requests/s—a log scale can reveal detail in smaller series.

### 7.1. Linear: The Easy-to-Interpret Default

On a linear axis from 0 to 100, the gap between 0–10 equals the gap between 90–100. Suitable for:

- Error ratios and CPU within meaningful ranges.
- Service RPS when absolute differences matter.
- p95 latency within a range without many orders of magnitude.

When viewers want to know "how many more requests/s," linear is usually easier to understand than log.

### 7.2. Logarithmic: When Magnitudes Span Widely

A logarithmic scale changes distance mapping: ratios such as 1→10, 10→100, and 100→1,000 occupy equal spacing on base-10 log.

**Warnings:**

- A standard log scale **does not represent 0 or negative numbers** like a linear axis; such values may disappear or undergo special handling depending on the implementation.
- Rising from 1 to 10 and from 10 to 100 look like "the same step," yet the absolute differences are 9 and 90, respectively.
- When discussing percentages or errors near 0, log scales can confuse readers; explain the intent clearly.

In versions supporting a **logarithmic scale**, base selection and related options may vary; verify ticks and tooltips. Never enable log scale solely because it makes a line "look nicer."

### 7.3. Symlog: Data Around Zero and Both Signs

**Symmetric logarithmic** (*symlog*), where supported by Grafana Time series, can help with series containing both negative and positive values or needing visibility near 0 alongside very large values. It combines a linear-like region around 0 with logarithmic mapping outside it according to scale parameters.

For example, **deltas between two values** can be negative or positive, unlike `requests_total`, which should not be negative by counter definition. For delta charts, clearly state "positive means increase, negative means decrease" and verify axis behavior.

**Choose the scale based on the question**, not preference: error rates, latencies, and RPS typically use linear for on-call dashboards; log or symlog is reserved for genuinely needing multiple orders of magnitude or both sides of zero.

## 8. Dual Y-Axes in One Panel: Should You Use Them?

Sometimes you need to compare two signals with different units at the same timestamp, such as **RPS** and **p95 latency**. Grafana Time series may allow placing one series on the left axis and another on the right axis via **field overrides**.

```mermaid
flowchart LR
  A["Query A<br/>Requests/s"] --> L["Left Y-axis<br/>Requests/s"]
  B["Query B<br/>p95 latency"] --> R["Right Y-axis<br/>Seconds or ms"]
  L --> P["Single Time series panel<br/>Shared X-axis"]
  R --> P
```

### 8.1. When Dual Axes Actually Help

- Viewers need to see **whether the timing** of an RPS shift coincides with a latency shift.
- Both series share aligned timestamps.
- Each axis has a **clear name and unit**.
- Colors or legend entries make clear which line belongs to which axis.
- Notes clarify that two lines moving together **do not prove causation**.

### 8.2. Pitfalls

Two axes can auto-scale independently, making an RPS line moving from 100 to 120 and a latency line moving from 200 ms to 1,000 ms look like fluctuations of equal amplitude despite vastly different meanings.

Therefore:

- **Prefer two separate panels** for critical SLIs like RPS and p95 if viewers must read exact levels accurately.
- Use dual axes only when **timing comparison** is genuinely critical.
- Add a note in the panel description telling readers which axis to read.
- Avoid adding a third axis or plotting too many series that destroy readability.
- Cross-check data points in tooltips/Explore before inferring cause.

## 9. Field Overrides: Assigning Units and Axes to the Right Series

When a panel has multiple series, **Standard options** alone may not suffice. **Field overrides** let you select fields/series by name, regex, field type, or supported criteria to apply custom settings.

### 9.1. Example: RPS on the Left and p95 on the Right

Suppose two queries return:

- **Query A:** `checkout_rps`, values in requests/s.
- **Query B:** `checkout_p95_seconds`, values in seconds.

Typical steps in the Time series editor are roughly:

1. Select the **Time series** visualization and verify both A and B return proper data frames.
2. Give the two series distinguishable display names.
3. Under **Overrides**, create a rule matching the `checkout_rps` field or corresponding query; set Unit requests/s, axis **Left**.
4. Create a rule for `checkout_p95_seconds`; set Unit seconds, axis **Right**.
5. Set **Axis label** for both axes if supported by the UI; check the preview and tooltip.
6. Test changing the time range to verify overrides still match fields when labels or series change.
7. Save the dashboard and reload to verify persisted configuration.

If a query returns multiple series by `route` or `instance`, a plain name matcher may stop matching as expected for a single series. Inspect actual fields and consider matching by regex or query/ref ID if your version/plugin supports it.

**Do not use an Override to mask a query with the wrong unit.** If a numeric field holds values measured in seconds while the field is named `latency_ms`, fix the calculation or metadata before deciding axis settings.

### 9.2. Order of Configuration Application

A field can receive both Standard options and one or more overrides simultaneously. When multiple rules match, the outcome depends on how Grafana resolves configuration in that version. Read the **effective** value directly on the panel and test with sample data; never assume a regex matcher is right after a single test.

### 9.3. Why Preserve Series Names Alongside Labels?

If a query fetches RPS by service:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Grafana can display multiple series: `checkout`, `payment`, `catalog`. If overrides set every display name to "Request rate" without keeping the `service` label, the legend can no longer distinguish the lines. Axis and unit configurations must **preserve context** via proper display names or labels.

## 10. Graph Options That Support Axis Reading: Points, Lines, Stacking, and Missing Data

Beyond axes, Time series panels usually provide settings for line width, fill opacity, point visibility, draw style, stacking, and missing values. These do not change the measurement, but can affect how viewers judge magnitude.

### 10.1. Lines, Points, and Fill

- **Line** helps when data evolves relatively continuously over time.
- **Points** highlight actual samples, especially when data is sparse or gaps between samples need to be visible.
- **Fill** highlights the region beneath a line, but can allow large series to obscure smaller ones or make viewers perceive cumulative volume instead of rate.

If points are 5 minutes apart and you draw a continuous line, viewers might think data was sampled every second. When telemetry quality matters, inspect **step, scrape interval, and missing points**.

### 10.2. Stacking Does Not Fit Every Quantity

**Stacking** sums series heights visually according to the visualization's rules. It can help for:

- Traffic requests/s by **status group** or service when groups are **mutually exclusive**, share the same unit, and each request is counted once in exactly one group.
- Total resource usage across **additive** components when grouping labels are valid.

However, stacking **should not be used** to sum **p95 latencies**, **quantiles**, or **percentages from groups with different denominators**: total height has no operational meaning. To compare p95 across services, use separate lines or a table.

### 10.3. Missing Data Does Not Mean Zero

| Case | Meaning |
| --- | --- |
| **0** | A valid numeric value equal to 0 |
| **null / gap** | No value present at that position |
| **No data** | Query returned no matching series/data frame |
| **NaN or Inf** | Undefined or infinite calculation result |

If *connect null values* is enabled, the chart may look continuous even when the telemetry source lost samples. Bridge gaps only when data semantics allow; when monitoring telemetry availability, **showing gaps can be far more important than a smooth line**.

Conversely, forcing all missing values to 0 can make the system look as though traffic dropped to 0 or error rate hit 0%, when in reality the exporter or data source stopped sending data. Handle missing-data states at the appropriate layer.

## 11. Setting Up Three Foundational Observability Panels for Checkout

An operational dashboard may include:

| Panel | Primary Query | Unit | Range/Scale to Start With |
| --- | --- | --- | --- |
| **Checkout Requests/s** | `sum(rate(http_requests_total{...}[5m]))` | Requests/s | Linear, **Min = 0** if appropriate, Max auto |
| **Checkout HTTP 5xx (%)** | `100 × rate(5xx)/rate(total)` | Percent (0–100) | Linear, Min 0, Max 100 if measurement semantics guarantee bounds |
| **Checkout p95 Latency** | `histogram_quantile(0.95, ...)` | Seconds or ms after intentional conversion | Linear, Soft min 0; Max auto or Soft max near threshold |

### 11.1. Why Are Three Separate Panels Usually Easier to Use?

During an incident investigation, the on-call engineer needs to answer in sequence:

- Is traffic rising or dropping?
- Are 5xx errors increasing?
- How severely is latency affecting user experience?

Three panels sharing the time axis allow **timing comparison**, while each panel maintains **a single consistent Y-axis and unit**. Viewers spend less mental effort remembering which line belongs to the left or right axis compared to cramming everything into one panel.

If an indicator evaluates an SLO, document **the calculation window definition** in the description. For example, "p95 latency, computed over a 5-minute window" differs from "p95 over the entire 24-hour dataset."

### 11.2. Example p95 with Illustrative Threshold

Suppose the team agreed on a target of **p95 ≤ 800 ms**. You can:

1. Compute p95 from the source histogram measured in seconds.
2. Keep unit seconds with threshold **0.8 s**, or convert the query to milliseconds and set threshold **800 ms**.
3. Use **Soft max** near the threshold for context while allowing the axis to expand on spikes > 800 ms.
4. Do not set a **hard Max = 800 ms** if investigators need to tell whether a spike reached 1.2 s or 3 s.
5. Keep the same criteria in legends and descriptions so display thresholds are not confused with alerts.

This is an **illustrative threshold for learning configuration**, not a universal default SLO for every service.

## 12. Applying Properly to Loki Logs and Tempo Traces

This lesson on Time series focuses on timestamped numeric data, yet Grafana also visualizes logs and traces. **Not all log/trace data makes sense when forced onto a numeric Y-axis.**

### 12.1. Loki: Turning Log Lines into Event-Count Time Series

A logs panel is ideal for reading **individual events**, timestamps, and messages. To plot the count of logs containing `timeout` over 5-minute windows, use LogQL:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The result represents **matching log lines in each 5-minute window** when evaluated across points. The unit should clearly state **log lines / 5m window** or an appropriate count unit—never arbitrarily label it **logs/s**.

To estimate **logs/second** instead of window counts, use a LogQL-supported rate function/calculation with proper semantics and evaluate window impact; do not merely rename the Unit to `/s`.

One request can emit many logs, and some requests emit none. Therefore, a "timeout log count" axis is not equivalent to "HTTP 5xx request count."

### 12.2. Tempo: Trace Waterfalls Differ from Time Series

Tempo lets you explore traces/spans over time and view a **trace waterfall**. Axes in a waterfall show the **duration and relative offset of spans within a single trace**, unlike a Time series Y-axis showing continuous measurements across evaluation timestamps.

To build a time series chart for "error count from traces" or "latency from spans," you need a suitable metrics source, such as metrics generated and stored in a compatible system; never treat a TraceQL query returning traces as an RPS series.

To investigate when Time series p95 spikes, use **data links** or Explore to open Loki logs for the exact service/time range and follow `trace_id` into Tempo. Verify that links preserve **data timestamps**, labels, and access permissions; getting the axis right is not enough if viewers land on logs at the wrong timestamp.

## 13. Hands-On Lab: Verifiable Axis and Bound Configuration

**Hypothetical scenario:** the lab provides a `Checkout Observability` dashboard and Prometheus exposes `http_requests_total`, `http_request_duration_seconds_bucket`, and matching labels. If your environment lacks these metrics, substitute real metrics after checking Explore.

### Step 1 — Record the Baseline

1. Open the lab dashboard and pick an **absolute time range** with traffic and variation (if available) for clear comparison.
2. In Explore, verify that requests/s, error ratio, and p95 queries return data.
3. Record the data source name, time range, timezone, and native units.
4. Record a few known values to verify the unit formatter later.

The goal is **trustworthy input measurements** before adjusting the UI.

### Step 2 — Panel A: Requests/s

Create a Time series panel using the RPS query from Section 3.1. Configure:

- Title: **Checkout — Requests/s**.
- Unit: requests/s or matching equivalent.
- Axis scale: **Linear**.
- Axis placement: **Left**.
- Min: **0** if appropriate for a non-negative measurement; Max: Auto.
- Display name: preserve `service` if the query returns multiple services.

Confirm that a tooltip value matches the Explore query at the same timestamp. Change the time range to verify the Y-axis expands automatically when traffic rises.

### Step 3 — Panel B: HTTP 5xx (%)

Create a panel using the **×100 query** from Section 3.2. Configure:

- Title: **Checkout — HTTP 5xx (%)**.
- Unit: **Percent (0–100)**.
- Axis scale: **Linear**.
- Min: **0**, Max: **100** if the ratio definition is strictly bounded there.
- Threshold: choose a **clearly documented illustrative value**, such as 1%, to practice reading the panel.

Temporarily misconfigure it to **Percent (0.0–1.0)** and observe the difference, then **restore the correct unit**. If data is missing or traffic is absent, record `No data`/indeterminate according to actual data; do not call it a healthy 0%.

### Step 4 — Panel C: p95 Latency

Create a panel using the histogram query from Section 3.3. Configure:

- Title: **Checkout — p95 latency**.
- Unit: seconds if the query returns seconds; or convert to milliseconds consistently.
- Axis scale: **Linear**.
- Soft min: **0**.
- Soft max: try a reference value, e.g., **1 s** for a query returning seconds.
- Do not set a hard Max lower than the peaks you need to observe.
- If the lab defines an SLO threshold, draw the threshold in the same unit.

Check tooltips when data spikes. If a large spike expands the axis, explain why that behavior is better than clipping the peak.

### Step 5 — Test a Dual-Axis Panel

In a **separate test panel**, place both the RPS and p95 queries. Use overrides to put RPS on the **left axis — requests/s** and p95 on the **right axis — seconds**. Give the legend clear labels. Observe the same time range and answer:

- Did both lines actually rise at the same timestamp?
- If you change the time range, does auto-scaling alter the visual comparison?
- Is it easier to read than two separate panels?

If it is harder to read, **keep the split panels**. The lab goal is choosing a sensible representation, not forcing dual axes.

### Step 6 — Test Display Errors and Recover

| Experiment | What to Observe | Correct Action |
| --- | --- | --- |
| Set Max smaller than the latency spike | Peak is hidden/clipped in the plot area | Remove hard Max, use Auto/Soft max |
| Choose wrong percent scale | Displayed ratio is off by 100× | Match unit to actual query output |
| Share one axis between latency and RPS | Latency line sits flat on the bottom | Split panels or assign separate axes |
| Enable stacking for per-service p95 | Summed axis has no quantile meaning | Disable stacking; use separate lines |
| Connect gaps when data is lost | Chart looks continuous despite missing samples | Show gaps/check source |
| Choose logarithmic when many 0 values exist | 0 values do not appear like linear | Evaluate if log is needed; usually switch to linear |
| Widen the time range | Line appears less volatile | Inspect step, aggregation, and zoom |
| Reload dashboard after Save | Configuration persists | If reset, check permissions/provisioning |

### Step 7 — Record Results

A short report should include:

| Item | Notes |
| --- | --- |
| Dashboard name and UID | … |
| Data source and time range | … |
| Query for each panel | … |
| Native unit and display unit | … |
| Linear/log/symlog, placement | … |
| Min/Max or Soft min/Soft max | … |
| Spike, missing data, threshold status | … |
| Explore cross-check results | … |
| Save/provisioning permissions and post-reload state | … |

**Completion criteria:** all three panels have accurate units and semantics, do not hide critical anomalies with axis limits, use appropriate scales, demonstrate overrides when needed, and are verified against the source.

## 14. Common Configuration Mistakes and Diagnosis

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| Error ratio `0.035` displays as `0.035%` | Using Percent (0–100) for a 0–1 fraction | Switch to Percent (0.0–1.0) or multiply by 100 appropriately |
| Error rate displays over 100% | Multiplied by 100 twice or numerator/denominator mismatch | Compare query and unit; check request population |
| Latency `0.8 s` is read as `0.8 ms` | Misunderstood native unit/conversion | Use seconds, or multiply by 1000 and display ms |
| Panel looks normal despite latency spike | Hard Max is lower than actual value | Remove/update Max, check tooltip/Explore |
| Chart rises slightly yet fills the screen | Min set too close to data | Review axis range; state clearly that axis does not start at 0 |
| Small line looks nearly flat | Mixed series with different units/large scale gap | Split panels or use overrides and separate axes |
| Logarithmic drops zero points | Log does not handle 0 like linear | Consider linear or a scale compatible with 0 |
| Stacked p95 yields huge total | Stacking quantiles makes no sense | Do not stack p95; compare via lines/table |
| Same metric has different peaks on two panels | Different time range, step, `rate()` window, or data source | Align query options and source |
| Tooltip value differs from axis labels | Inconsistent formatter/unit/decimals or conversion | Check unit and raw data |
| No data yet line drops to 0 | Inappropriate null/No data handling | Distinguish missing samples from true 0 |
| Override stops working after adding a new service | Matcher no longer matches display name/labels | Check field names and rule |
| Viewer sees a different panel than editor | Different data source/dashboard permissions or organization | Check permissions in Grafana and the source |
| After provisioning update, axis reverts to old config | Dashboard JSON file was not updated | Edit the managed config source, then verify sync |

## 15. Checklist Before Sharing a Time Series Panel

Before publishing a chart to an operational dashboard, verify:

1. **Source:** Does the metric/LogQL result actually exist for the right service/environment?
2. **Definition:** Does the query return a counter, rate, gauge, ratio, or quantile?
3. **Native unit:** Is it requests/s, seconds, bytes, or a fraction of 1?
4. **Display unit:** Are scales consistent—especially Percent 0–1 vs. 0–100 and seconds vs. milliseconds?
5. **X-axis:** Are time range, timezone, step, and calculation window clearly documented?
6. **Y-axis:** Do placement, label, and scale match the quantity type?
7. **Range:** Could Min/Max hide out-of-range data? Would soft bounds be safer?
8. **Series:** Are dual Y-axes truly necessary, or should panels be split?
9. **Missing data:** Is Null/No data disguised as 0 or misleadingly bridged?
10. **Transformations/overrides:** Did any accidentally alter labels, units, or drop critical series?
11. **Investigation:** Do tooltips, legends, and data links lead to the right Explore/logs/traces for that timestamp?
12. **Maintenance:** Is the dashboard saved, do viewers have access, and is provisioning managing the intended version?

## 16. Summary

To configure Time series reliably, follow the sequence **understand source data → choose the right unit → determine Y-axis range → pick scale and axis placement → verify results in Explore**. The X-axis answers "when did the data happen?"; the Y-axis answers "how much is the quantity?" A visually polished panel with the wrong unit or clipped spikes can still mislead an on-call engineer.

In Grafana, **Min/Max** are intentional axis constraints, **Soft min/Soft max** keep a reference frame without intentionally hiding peaks, **field overrides** give each series its proper unit and axis, and **linear/logarithmic/symlog** serve different value distributions. Good configuration must support operational action: catching anomalies from metrics, preserving context when pivoting to Loki logs and Tempo traces, and ensuring teammates read the data the exact same way you do.
