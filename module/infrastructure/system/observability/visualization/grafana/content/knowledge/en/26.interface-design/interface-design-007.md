# Avoiding Axis Truncation, Misleading Stacking, or Multi-Axis Distortion

## Learning Objectives

After this lesson, learners can:

- Explain how **coordinate axes, zero baselines, scales, stacking, and multiple Y-axes** influence how viewers judge change magnitude on Grafana dashboards.
- Spot charts that exaggerate fluctuations due to truncated Y-axes, non-zero-based bar charts, unlabeled log scales, or biased time ranges.
- Distinguish cases where a non-zero Y-axis helps detailed inspection from cases where it misleads about **absolute magnitude**.
- Apply stacking only when series are **additive parts with identical units, consistent denominators/semantics, and zero overlap**.
- Understand why Normal stacked, 100% stacked, total series, percentages, histogram buckets, quantiles, and trace spans are not interchangeable.
- Avoid using dual Y-axes to create fake visual correlation among CPU, throughput, latency, error rate, or log entry counts.
- Configure Grafana Time series, Bar chart, Standard options, Field overrides, axis placement, scale, and thresholds according to data meaning.
- Design PromQL and LogQL with consistent units, aggregation, label scope, and time windows before visualizing.
- Validate a dashboard by checking raw values, switching time ranges, testing No data, comparing multiple instances, and testing across screen sizes.
- Justify design choices based on operational questions rather than making charts “look pretty” or visually aligned.

## 1. Why Is Axis Design an Engineering Decision?

In observability systems, a dashboard does not merely display data. It directly shapes how an on-call engineer judges incident severity, decides whether to roll back, and chooses which component to inspect first.

For example, a service's CPU rises from 60% to 65%. If the Y-axis starts at 0, the shift looks relatively modest. If the Y-axis displays only 59% to 66%, the line nearly fills the entire panel height. Both charts plot identical data, yet convey very different impressions of change.

Three presentation choices to control carefully:

1. **Truncating axes or changing scales:** makes changes appear larger or smaller than reality.
2. **Stacking series:** leads viewers to believe quantities are additive or totals are changing.
3. **Using multiple axes:** makes lines share similar shapes or cross despite different units and scales.

The goal is not to ban all zooming or stacking. The goal is **honesty to the data and the question the panel answers**.

### 1.1. Questions About Variation Differ from Questions About Absolute Level

| Question | Usually Suitable Design |
| --- | --- |
| Did CPU rise by a few percentage points? | Time series with clearly annotated Y range |
| Is CPU approaching 100% or quota? | 0–100% axis or separate headroom panel |
| Is error rate breaching a 1% threshold? | Ratio panel with threshold and clear axis ticks |
| How much do failed requests contribute to total requests? | Non-overlapping partition, optionally 100% stacked |
| Do CPU and p95 latency move together? | Two panels sharing the time range, or numeric analysis rather than relying on dual axes |

A panel designed to catch subtle fluctuations may need zooming; a panel describing absolute impact generally needs a stable reference baseline.

## 2. How the Eye Reads Shapes Before Reading Numbers

Viewers typically perceive **height, slope, shaded area, line intersections, and area share** before reading axis labels. When visual proportions diverge from the underlying measurement, decisions skew.

### 2.1. Height

A bar twice as tall is naturally read as twice as large. If bars do not start at 0, height ratios no longer match value ratios.

### 2.2. Slope

Visual slope depends on both the Y-axis **and** X-axis length and panel aspect ratio. Two differently sized panels make the exact same rate of increase look dramatically different.

### 2.3. Shaded Area

Stacked areas convey “total volume” and “share of whole”. If series are independent ratios or subsets of one another, shaded areas create a meaningless total.

### 2.4. Line Intersections

Across two different Y-axes, crossing points are merely artifacts of each axis's chosen min/max. Intersections do not mean the two quantities are equal, causally linked, or crossing the same threshold.

## 3. Truncating the Y-Axis: Where Is the Problem?

A **truncated Y-axis** shows only a slice of the value range, such as 59–66 instead of 0–100 for CPU percentage.

Example:

| Time | CPU Usage |
| --- | ---: |
| 13:00 | 60% |
| 13:05 | 61% |
| 13:10 | 63% |
| 13:15 | 65% |

Two ways to view it:

~~~text
CPU, Y-axis = 0–100%

100 ┤
 80 ┤
 60 ┤ ●──●──●──●
 40 ┤
 20 ┤
  0 ┼────────────────→ time

CPU, Y-axis = 59–66%

 66 ┤          ●
 64 ┤       ●
 62 ┤    ●
 60 ┤ ●
 59 ┼────────────────→ time
~~~

The value increased by only **5 percentage points**, roughly an 8.3% relative rise over the initial 60%. Looking solely at the second chart without reading Y-ticks, viewers can misread CPU as having nearly “doubled”.

### 3.1. When Truncated Axes Are Risky

- Comparing heights of **bars** or shaded areas.
- Overview panels read by viewers who do not inspect every tick.
- Comparing multiple services across panels where each panel auto-scales differently.
- Having a fixed threshold like 80% hidden off-axis so viewers cannot see distance to threshold.
- Vague titles/legends lacking concrete values.

### 3.2. When Zooming Y Can Be Justified

A Time series examining voltage stability, temperature, or ultra-low error rates may need a tight Y range to expose micro-fluctuations. Even then, you must:

1. Show clear tick labels without hiding min/max.
2. Place an absolute-level panel, Stat, or reference threshold alongside it.
3. Avoid titles implying exaggerated severity.
4. Keep scales consistent if comparing multiple targets.
5. State explicitly that the chart is zoomed/truncated when sharing outside Grafana.

## 4. Zero Baseline Matters Most on Bar Charts

In a Bar chart, bar length/height is the primary encoding of **magnitude**. Starting away from 0 turns a 20% difference into a visual gap of several times.

Suppose two services have p95 latency:

| Service | p95 Latency |
| --- | ---: |
| checkout | 200 ms |
| payment | 240 ms |

The difference is 40 ms, or 20% above 200 ms.

~~~text
Correct length semantics (zero baseline)
checkout |██████████          | 200 ms
payment  |████████████        | 240 ms

Distorted perception when bars start at 190 ms
checkout |█                   | 200 ms
payment  |█████               | 240 ms
~~~

The second bar chart makes payment look roughly 5× slower than checkout even though 240/200 = 1.2. For bar charts comparing absolute values, **default to a zero baseline**.

To highlight small differences, consider a dot plot, labeled line chart, numeric table, or a “delta = 40 ms” panel rather than truncating bar baselines.

## 5. Time Series Y-Axis: From Zero Baseline to Fine Detail

Time series encode change over time; not every Time series must start at 0. Yet designers must be explicit about whether the panel shows **trend** or **absolute magnitude**.

### 5.1. Absolute-Level Panels

For “CPU usage per instance”, if the question is proximity to CPU limit, use a 0–100% scale when data is a percentage. When comparing multiple pods, shared Y bounds prevent exaggerating one pod.

### 5.2. Fine-Fluctuation Panels

For “error rate near a 0.1% SLO threshold”, zooming Y to 0–0.5% helps inspect individual spikes. Display the 0.1% threshold and pair with an overview Stat showing error budget or absolute impact.

### 5.3. Never Compare Independent Auto-Scaled Panels Blindly

Two CPU panels:

- Pod A: 30–35%, auto Y 29–36%.
- Pod B: 60–65%, auto Y 59–66%.

Visual slopes can look identical even though Pod B uses nearly twice the CPU. When comparing instances, apply **identical min/max and units** or combine into one panel if series count permits.

### 5.4. Never Hide Min and Max in Shared Screenshots

When capturing screenshots for incident reports, keep tick labels, units, and time range visible in the image. A rising curve without axes invites false conclusions once viewers lose hover interactivity.

## 6. Min, Max, Soft Min, and Soft Max in Grafana

In Grafana Time series and many axis-enabled visualizations, display bounds can be configured via **Standard options**, **Axis**, and **Field overrides** depending on version.

### 6.1. Min/Max

- **Min/Max** sets hard display bounds on the panel as supported.
- Very useful for bounded quantities such as 0–100% percentages.
- Dangerous if hard limits clip real spikes exceeding configured bounds.

For example, min 0, max 100 fits CPU utilization percent defined on 0–100. Never force 0–100 onto CPU cores or memory bytes.

### 6.2. Soft Min/Soft Max

Soft min/soft max suggests an axis range that expands automatically when data exceeds it. Use this to give breathing room without clipping real spikes.

For example, error rate normally stays below 2%: soft max 5% gives calm visual space, yet if error rate jumps to 12%, the panel expands to reveal the spike.

### 6.3. Axis Placement and Zero Alignment

Grafana lets you place axes Left/Right, hide axes, or align zeros depending on visualization/version. Never hide the Y-axis on a panel lacking unit context. If multiple axes exist, series names, units, and colors must be unmistakable.

### 6.4. Configuring via Field Overrides

Field overrides select series/fields by name or regex to apply units, min/max, axis placement, and styling. After adding an override:

- Verify it targets only intended series.
- Ensure display name edits do not unexpectedly break selectors.
- Verify newly appearing services/instances are not missed.
- Test when switching the panel to Table view or changing datasources.

Exact option names and positions vary by Grafana version; verify in the editor UI and preview.

## 7. Linear, Logarithmic, and Symlog: Not Just Aesthetic Choices

Scale determines how numeric spacing maps onto axis distance.

| Scale | How It Reads | When to Consider |
| --- | --- | --- |
| **Linear** | Equal differences occupy equal distance | Typical rates, latencies, bytes, percentages |
| **Logarithmic** | Equal ratios occupy equal distance | Positive values spanning multiple orders of magnitude |
| **Symmetric logarithmic (symlog)** | Combines a linear region near 0 with log compression on both sides | Data with both negative/positive values across huge amplitudes |

### 7.1. Linear vs. Log Example

Values 1, 10, 100, 1,000 requests/s:

- Linear emphasizes absolute differences; 100→1,000 dominates visually.
- Log emphasizes ratio differences; 1→10, 10→100, and 100→1,000 occupy equal visual distances.

Never describe a straight upward line on a log scale as a constant absolute rate of increase. On a log scale, a straight upward line represents proportional/exponential growth.

### 7.2. Zero and Negative Values

Standard log scales cannot plot 0 or negative numbers. If data contains zeros, missing values, or negatives, confirm how the panel handles them. Never silently replace 0 with 1 just to force a log plot if doing so distorts meaning.

Symlog handles positive and negative values, yet verify the linear transition threshold and label the scale explicitly on the panel.

### 7.3. Log Scales Must Be Labeled Clearly

Titles like “Traffic (log Y)” or panel descriptions alert viewers that visual distance no longer equals linear difference. Tooltips should display actual values rather than axis coordinates.

### 7.4. Log Scale Does Not Fix Broken Metrics

If a PromQL query sums incompatible units or computes a wrong ratio, switching to logarithmic does not make it right. Fix query semantics before adjusting scales.

## 8. Time on the X-Axis Can Also Mislead

It is not just the Y-axis; time range, step, min interval, and gap handling directly alter the chart's story.

### 8.1. Narrow Time Ranges

Showing only 10 minutes around a spike without a 24-hour baseline makes the spike look far more extreme than normal. Conversely, a 30-day range can smooth away a 2-minute spike due to lower resolution.

Investigation tips:

1. Inspect a wider range for baseline and daily/weekly cycles.
2. Zoom into the incident window for detail.
3. State absolute time ranges when reporting conclusions or before/after comparisons.
4. Compare matching hours or workloads when seasonality exists.

### 8.2. Step and Max Data Points

Grafana selects step/interval based on panel width and query options. Large steps can soften or miss brief spikes, especially with mismatched aggregation/rate windows. Missing a spike visually does not mean the metric never spiked.

### 8.3. Connect Null Values

Bridging missing data makes a curve look continuous as if telemetry never stopped. Handle nulls deliberately:

- **No data** does not mean 0.
- Scrape loss is an observability failure, not CPU dropping to 0%.
- If connecting tiny gaps, document interpolation and acceptable gap limits.

### 8.4. Rate Lookback Window

A `rate(counter[5m])` point at time `t` reflects a 5-minute lookback window ending at `t`. Do not read a chart point as an event strictly isolated to instant `t`; log investigations should cover the matching window.

## 9. What Does Stacking in Grafana Actually Do?

Stacking places series on top of each other at each X timestamp. Common modes in Time series include **Normal** and **100%** depending on version/visualization.

- **Normal stacking:** cumulative height represents the sum of series at each timestamp.
- **100% stacking:** normalizes each timestamp column to 100%, showing relative share across components.

Both are valid only when series can legitimately be summed together.

### 9.1. Prerequisites

Before enabling stacking, ask:

1. Do all series share **the exact same unit**?
2. Do they measure the same type of subject?
3. Are the groups **mutually exclusive**?
4. Do they share timestamp, step, window, and service/environment scope?
5. Is the sum operationally meaningful?
6. Is a `total` series that already includes the components accidentally included?

If any answer is unclear, default to **no stacking**.

### 9.2. Additive Example

An application classifies requests by status class:

| Type | Requests/s |
| --- | ---: |
| 2xx | 90 |
| 4xx | 5 |
| 5xx | 5 |
| **Total** | **100** |

If every request belongs to exactly one status class, groups form a non-overlapping partition sharing units (requests/s). Normal stacking lets viewers see both the 100 requests/s total and the 5xx contribution.

### 9.3. Non-Additive Example

| Series | Value |
| --- | ---: |
| Total requests | 100 requests/s |
| HTTP 5xx | 5 requests/s |

Stacking 100 + 5 to display 105 is **double-counting**, because HTTP 5xx is already a subset of total requests. The true total remains 100.

## 10. Normal Stacking: When to Use and When to Avoid

### 10.1. Use for Components of a Total

Examples: throughput broken down by route when each request hits one route, or broken down by HTTP status class. Normal stack helps inspect total traffic alongside component breakdown.

Hypothetical PromQL with mutually exclusive `status_class` label values:

~~~promql
sum by (status_class) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

In Grafana Time series, set Graph style = Bars/Lines and Stack series = Normal when viewing the total is the goal. Preserve legend, tooltip, and requests/s unit.

### 10.2. Never Stack Total with Subsets

A panel containing both `total` and `5xx` must not be stacked. To display total + 5xx, plot two unstacked lines; or decompose total into 2xx/4xx/5xx parts.

### 10.3. Never Stack Independent Percentages

CPU usage % of pod A and pod B are ratios over potentially different denominators/CPU limits. Stacking them to 150% does not mean “service CPU usage = 150%”. To sum CPU, convert to **CPU cores** or a shared denominator first.

### 10.4. Never Stack Latency and Throughput

`p95 latency = 300 ms` and `request rate = 50 requests/s` differ in units and quantities. Stacking them is wrong even if Grafana draws a shape.

### 10.5. Never Stack Series with Mismatched Scopes

If series A uses `rate(...[5m])` and series B uses `increase(...[1h])`, their units and windows differ. Stacking produces a meaningless “sum”.

## 11. 100% Stacking: Share Is Not Scale

100% stacked area/bar answers: **out of the observed total, what percentage share does each component hold?** It does not tell you how large total traffic is.

Example:

| Time | 2xx | 5xx | Total | 5xx Share |
| --- | ---: | ---: | ---: | ---: |
| 13:00 | 95 rps | 5 rps | 100 rps | 5% |
| 13:15 | 9 rps | 1 rps | 10 rps | 10% |

100% stacking shows error share doubled from 5% to 10%, yet total traffic dropped from 100 to 10 rps. Looking solely at the 100% stack, viewers might think error volume surged; in reality, absolute errors **fell from 5 to 1 rps**.

### 11.1. Always Place a Total Panel Beside It

If using 100% stacking for status classes, place alongside it:

- Total request rate.
- Absolute 5xx error rate.
- Error rate %.

That way viewers see both composition and magnitude.

### 11.2. Missing Groups Corrupt the Denominator

If a 100% stack includes only 2xx and 5xx while the system emits many 4xx, 3xx, or other responses, the chart normalizes **within the selected subset**, not all requests. Title it clearly “Share within 2xx/5xx” or include all valid classes.

### 11.3. Never Substitute 100% Stack for True Error Ratio

If your goal is the 5xx SLO error rate, write an explicit numerator/denominator PromQL query. Do not eyeball visual percentages from a stacked chart whose denominator completeness is unverified.

## 12. Series That Must Never Be Stacked

| Series | Why Stacking Is Wrong | Alternative |
| --- | --- | --- |
| p50, p95, p99 latency | Quantiles are not additive | Separate unstacked lines sharing unit/axis |
| Heap used, committed, max | Three nested/inclusive levels | Three unstacked lines |
| Total requests and 5xx requests | 5xx is already inside total | Partition status classes or two unstacked lines |
| Error rate % by service | Different denominators | Unstacked lines / small multiples |
| CPU % across pods with different limits | Different denominators | CPU cores or per-pod panels |
| Cumulative histogram `le` buckets | Larger buckets include smaller ones | `histogram_quantile` or non-cumulative bins |
| Log entries and HTTP requests | Different quantities | Separate panels |
| Trace parent span and child spans | Nested/overlapping durations | Trace waterfall |
| Average GC pause across two JVMs | Averages are not additive | Per-instance panels or proper weighted average |
| Unique users per route | Same user may hit multiple routes | Needs global distinct definition |

### 12.1. Histogram Buckets Are Cumulative

In classic Prometheus histograms, bucket `le="1"` includes all observations ≤ 1, which already includes observations inside `le="0.5"`. Stacking both buckets counts the same observations multiple times.

To plot non-overlapping histogram bins, subtract adjacent cumulative buckets while handling boundaries and timestamps accurately. Or use `histogram_quantile` for latency quantiles, depending on the question.

### 12.2. Quantiles Are Not Additive

Never add API p95 latency + DB p95 latency to get end-to-end p95. Adding quantiles is invalid without knowing joint distributions and request relationships. Only sum quantities that are genuinely additive by semantics.

## 13. Dual Y-Axis: Two Scales, One Hazard

A dual Y-axis panel places one series on the left axis and another on the right axis, for example:

- CPU usage: 0–100%.
- p95 latency: 0–1,000 ms.

If axis ranges happen to put both series' peaks at similar heights, viewers feel CPU and latency are “obviously connected”. Yet visual alignment **proves no relationship**, because the two values live on completely separate coordinate scales.

### 13.1. Same Data, Two Visual Stories

| Time | CPU | p95 Latency |
| --- | ---: | ---: |
| 13:00 | 40% | 180 ms |
| 13:05 | 50% | 250 ms |
| 13:10 | 45% | 600 ms |
| 13:15 | 55% | 320 ms |

Setting CPU axis to 40–55% and latency axis to 180–600 ms can make ups and downs look visually synchronized even when numeric amplitudes and causes differ completely.

### 13.2. Crossing Points Are Artifacts of Axis Bounds

A 50% CPU line crossing a 400 ms latency line does not mean `50% = 400 ms`. Adjusting the right Y-axis min/max shifts the intersection without changing a single data point.

### 13.3. Rescaling One Axis While Holding the Other

When two axes auto-range independently, one series's spike can get squashed while the other is exaggerated. Visual correlation ends up depending on time range and query result bounds.

## 14. When Are Multiple Y-Axes Acceptable?

Dual-axis can help when **comparing timing order between two differently scaled quantities**, such as request rate and heap used during allocation pressure debugging. Even then, enforce:

1. Explicit units on both Y-axes.
2. Series explicitly bound to left/right axes via Field overrides/axis placement.
3. Series and axes clearly distinguishable without relying on color alone.
4. Sufficient grid/tick labels so intersections are not misread.
5. Zero stacking across mixed units.
6. No claims of correlation/causation based solely on curve shapes.
7. For broad audiences or alerting, prefer two small panels stacked vertically or side by side.

### 14.1. Small Multiples Are Usually Clearer

Instead of one dual-axis panel:

~~~text
┌───────────────────────────────┐
│ CPU (%) — 0 to 100            │
│ ▁▂▂▄▃▆                       │
└───────────────────────────────┘
┌───────────────────────────────┐
│ p95 latency (ms) — 0 to 1000  │
│ ▁▁▃▆▂▄                       │
└───────────────────────────────┘
   ↑ shared time range and grid
~~~

Two panels sharing an X-axis align event timing cleanly without suggesting Y-values belong on a shared scale.

### 14.2. If Using Dual-Axis, State Intent Explicitly

Panel description: “CPU uses left axis (%), p95 latency uses right axis (ms), intended to compare change timing only; do not infer causality from visual overlap.”

## 15. Choosing Visualizations Over Cramming Quantities

| Question | Usually Suitable Chart | What to Avoid |
| --- | --- | --- |
| Is CPU near quota? | Gauge/Time series 0–100% | Truncating axis so 60→65% looks extreme |
| Compare p95 across 4 services | Lines on shared ms axis or Table | Separate auto-ranged axis per service |
| Status class breakdown | Normal stack or 100% stack with total | Stacking total with errors |
| Error ratio by service | Time series lines on shared % axis | Summing error ratios across services |
| Heap used/committed/max | 3-line Time series | Stacking 3 heap levels |
| CPU vs. latency | Two panels sharing time range | Dual axis aligning peaks visually |
| Route request ranking | Zero-based Bar chart | Truncating Y-axis of bars |
| Latency distribution | Appropriate histogram/heatmap | Stacking cumulative quantiles/buckets |
| Slow trace | Trace waterfall | Stacking parent and child durations |

Sometimes a clean three-column table beats a dual-axis chart. Visualizations serve decisions, not cramming more series into one box.

## 16. Units and Denominators Are Part of the Axis

Before choosing min/max or stacking, verify what values actually measure.

### 16.1. Percent Fraction vs. Percent 0–100

A query returning `0.65` may mean 65%. Grafana offers percent units for 0–1 fractions and for 0–100 values. Multiplying by 100 while leaving a 0–1 unit renders 6,500%, severely distorting perception.

Example:

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

This query returns **0–100 percentage values**. The panel unit must match. Metric/label names are illustrative; assumes `status_class` is fully instrumented.

### 16.2. Rate vs. Count

- `rate(counter[5m])`: events per second, typically requests/s or errors/s.
- `increase(counter[5m])`: counter increase over the 5-minute window, in requests or errors.

Never stack rate (requests/s) with count (requests) or share an axis without explicit conversion/labeling.

### 16.3. Bytes vs. Percent

Heap used bytes and heap used/max percent have different units. To monitor both, separate panels or use thoroughly labeled dual axes; never stack. With heterogeneous JVM max heaps across instances, percentages require an accurate per-instance or weighted denominator.

### 16.4. Seconds vs. Milliseconds

0.3 seconds and 300 ms represent the same duration, yet misconfiguring units separates them by 1,000×. Normalize units in queries/field options before configuring axis bounds.

## 17. PromQL: Compute Right Before Styling Pretty

The following examples use hypothetical counter `http_requests_total` and labels `service`, `environment`, `status_class`. Adapt to your real schema.

### 17.1. Total Throughput, Unstacked with Errors

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

This is total requests/s per service. If adding a 5xx query, plot unstacked side by side because errors are a subset of total.

### 17.2. Additive Components for Stacking

~~~promql
sum by (service, status_class) (
  rate(
    http_requests_total{
      environment="production",
      service="checkout"
    }[5m]
  )
)
~~~

Each series is requests/s for one status class. Enable stacking only when status classes partition the exact same request set.

### 17.3. Error Rate %, Unstacked with Throughput

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status_class="5xx"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="production"
    }[5m]
  )
)
~~~

This panel uses percent (0–100) unit. Apply SLO/SLI thresholds if defined; never add it to stacked requests/s.

### 17.4. p95 Latency, Never Stack p50/p99

With hypothetical classic histogram `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
~~~

Unit is seconds. Display as milliseconds via formatting or consistent ×1,000 scaling. Plot p50, p95, and p99 as **separate unstacked lines**, as quantiles are non-additive.

### 17.5. Guarding Against Very Low Sample Counts

A 50% error rate across 2 requests in one minute carries very different operational weight than 50% across 100,000 requests. Place request rate/count panels beside error rate; enforce minimum traffic logic in alerts when appropriate.

## 18. LogQL: Log Entries Are Not Equivalent to Requests

Loki can generate metrics from logs, e.g.:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "ERROR" [5m]
  )
)
~~~

Result is **count of log entries containing ERROR in 5 minutes** per service, not failed HTTP requests.

### 18.1. Never Stack LogQL Counts with PromQL Requests

One request can emit many log lines; collectors can duplicate or split multiline entries. Adding log count to request count yields nonsense. Separate panels with clear source labels.

### 18.2. Comparing Trends

You can place a LogQL count panel beside a Prometheus error rate panel to check whether log events coincide temporally. Similar shapes indicate **correlation**, not proof that the logged error caused the 5xxs.

### 18.3. Aligning Timestamps and Windows

Log event timestamps can differ from ingestion timestamps. PromQL `rate(...[5m])` is a windowed rate/slope. When comparing two panels, keep time range, step, and window well documented.

## 19. Trace Durations and Waterfalls Are Not Stacked Series

In Tempo, parent spans enclose child spans and children can overlap in parallel:

~~~text
Root checkout: 1,000 ms
  ├─ inventory client: 200 ms
  └─ payment client:   700 ms
       └─ DB child:    500 ms
~~~

Never sum 1,000 + 200 + 700 + 500 to get 2,400 ms; DB sits inside payment and both sit inside root. Use trace waterfalls to inspect dependencies and critical paths.

### 19.1. p95 Trace Duration vs. p95 Span Duration

A p95 panel for one specific operation differs from end-to-end request p95. Name explicitly **p95 payment client span (ms)** vs. **p95 checkout request (ms)**; never combine both into a stacked latency chart.

### 19.2. Gaps in Traces

A gap between child spans is not necessarily queue wait; it may reflect uninstrumented code, thread scheduling, or dropped spans. Never shade gaps as a “latency component” without instrumentation backing it.

## 20. Arranging Panels for Comparison Without Skewing Intuition

An incident analysis dashboard can organize rows as:

~~~text
Service health – production / checkout
Environment | Cluster | Service | Instance | Time range

Row 1: SLO and impact
  [Request rate: rps]   [Error rate: %]   [p95 latency: ms]

Row 2: Traffic breakdown
  [Stacked 2xx/4xx/5xx: rps]   [Total requests: rps]

Row 3: System capacity
  [CPU utilization: 0–100%]   [Memory used/max: GiB]

Row 4: Investigation
  [HTTP 5xx events / logs]   [Slow traces and links]
~~~

### 20.1. One Panel, One Question

Ask one operational question per panel: “Is error rate rising?”, “Which route contributes most?”, “Is CPU hitting limits?” Never force CPU, errors, and latency into one panel just because they belong to the same incident.

### 20.2. Small Multiples

To compare CPU across replicas, use repeated Time series panels with **shared Y scale** or a single chart if series count remains readable. Independent auto-ranging per panel exaggerates minor variations.

### 20.3. Keep Axes and Layouts Consistent When Comparing

When comparing pre/post release or across environments, standardize:

- Time range or baseline offset rules.
- Units.
- Min/max or auto-range policy.
- Rate window/step.
- Series grouping.
- Thresholds and color rules.

## 21. Tooltips, Legends, and Axis Labels Provide Verification

A transparent design lets viewers trace from visual shapes back to exact numbers:

- Tooltips show real values, units, timestamps, service, and series.
- Legends carry identifiable names, never `Series 1`.
- When stacking, tooltips help verify individual components and totals at each timestamp.
- With dual axes, legends/axes identify which series belongs to which axis.
- Log scales or zoomed axes are noted explicitly in panel descriptions.
- Thresholds reflect business rules without obscuring axis ticks.

### 21.1. Tooltip “All” Does Not Fix Wrong Axes

Grafana's shared “All” tooltip helps inspect multiple series at the same timestamp, yet cannot make an invalid stack valid; viewers will still misread the shaded area visually.

### 21.2. Legend Calculations Need Proper Semantics

`Last`, `Min`, `Max`, and `Mean` behave differently depending on series type. Mean of error ratio points across a time window does not equal overall error ratio for the full window when traffic fluctuates heavily; window-wide ratios generally require numerator/denominator counters or histograms.

### 21.3. Thresholds Can Be Clipped Out of View

If CPU threshold is 80% while fixed Y max is 70%, the threshold disappears. Never let viewers think CPU is safely under threshold simply because the chart clipped it. Test Y ranges with threshold-breaching spikes.

## 22. Color, Fills, and Stacking Easily Overstate Impact

Shaded fills carry heavier visual weight than thin lines. In Time series:

- Use light fill opacity when emphasizing true volume/area.
- Avoid excessive opacity/gradients that obscure smaller series.
- Avoid stacking same-colored series where components blend together.
- Ensure contrast and encode meaning via labels/shapes, not color alone.
- Never color normal growth red just to attract attention.

### 22.1. Zero-Centered Axes for Positive/Negative Deltas

For deltas or derivatives that swing positive and negative, consider symmetric axes around 0 to reveal direction clearly. Never stack positive and negative values together as components of one sum unless business semantics explicitly define that addition.

### 22.2. 100% Stacked Is Not a Heatmap

A Heatmap plots value buckets on an axis and encodes count/rate via intensity. A 100% stacked area plots component shares. They answer different questions. For bucketed latency distributions, use distribution visualizations rather than stacking cumulative histogram buckets.

## 23. Three Common Mistakes and Their Fixes

### 23.1. Wrong: Truncated CPU Axis

**Data:** CPU rises 62→66% over 30 minutes. Panel auto-ranges 61–67% with heavy area fill; viewers assume a severe CPU spike.

**Fix:** overview panel uses 0–100% Y-axis, clear tooltips, and 85% threshold if operationally defined. If analyzing 4-point fluctuations, add a second panel titled “CPU zoom 60–70%” labeled clearly as zoomed.

### 23.2. Wrong: Stacking Total with HTTP 5xx

**Data:** Total 100 rps, 5xx 10 rps. Grafana stacked area renders a total of 110 rps.

**Fix:** split into 90 rps non-5xx + 10 rps 5xx if strictly partitioned; or plot total and 5xx as two unstacked lines.

### 23.3. Wrong: Dual Axis for CPU and Latency

**Data:** CPU 45–55%; p95 latency 180–600 ms. Two Y-axes tuned so peaks match heights, implying CPU directly drove the latency spike.

**Fix:** two panels sharing the time range; inspect traces, GC logs, request rate, queue depth, and CPU throttling. Never claim causality from two independently auto-ranged curves.

## 24. Investigation Scenario: Sudden Checkout Error Spike

**Hypothetical data** for checkout service:

| Signal | Normal | Incident |
| --- | ---: | ---: |
| Total requests | 1,000 rps | 1,200 rps |
| HTTP 5xx requests | 20 rps | 180 rps |
| Error rate | 2% | 15% |
| p95 latency | 250 ms | 900 ms |
| Process CPU | 40% | 72% |

### 24.1. Axis Check

If the error rate panel uses Y 14–16%, 15% looks like an isolated ceiling spike hiding the 2% baseline. Choose a range covering before/after the incident and show thresholds (if any). Read CPU 40→72% on a consistent percentage axis against capacity limits rather than auto-ranging 39–73%.

### 24.2. Stacking Check

Do not stack 1,200 rps total with 180 rps 5xx. Displaying 1,380 rps is false. Instead display:

| Component | Incident |
| --- | ---: |
| Non-5xx | 1,020 rps |
| 5xx | 180 rps |
| Total | 1,200 rps |

If every request belongs to one status class, Normal stacking by status class is valid. 100% stacking shows 15% errors yet must sit beside the 1,200 rps total.

### 24.3. Dual-Axis Check

CPU and p95 latency rising together does not mean CPU caused latency. Place both panels over the same time range, then open Loki logs and Tempo traces to inspect timeouts, database latency, GC, or queuing.

### 24.4. Assessing Impact Accurately

Compared to normal:

- Total requests rose 20%.
- 5xx requests jumped from 20 to 180 rps (9× increase).
- Error rate jumped from 2% to 15% (+13 percentage points).
- p95 latency rose from 250 to 900 ms.
- CPU rose from 40% to 72% (+32 percentage points).

Each change has a **different unit and denominator**. Never combine them onto one axis or into a stacked sum.

### 24.5. Accurate Incident Statement

“In the 15 minutes following deployment, checkout error rate rose from 2% to 15%, corresponding to 5xx requests/s rising from 20 to 180; total traffic also increased from 1,000 to 1,200 rps. p95 latency rose to 900 ms and CPU to 72%. The latter two shifts are temporal correlations requiring logs/traces to confirm cause.”

Never write “80% CPU growth caused 3.6× latency increase” simply because two curves were scaled to matching heights.

## 25. Pre-Publish Audit Workflow for a Grafana Panel

1. State the exact question the panel answers.
2. Confirm metric name, unit, data source, and type (counter/gauge/histogram).
3. Check query in Explore and view raw values or Table output to verify.
4. Check PromQL aggregation and post-calculation units.
5. For Bar charts, verify a zero baseline for magnitude comparisons.
6. If Time series Y auto-ranges, inspect min/max during both normal and spike windows.
7. If zoomed/truncated, label clearly and pair with an absolute-level panel.
8. If using logarithmic/symlog scales, verify zero/negative handling and state the scale.
9. If stacking, verify series form a non-overlapping partition of the same total.
10. If 100% stacking, place an absolute total/throughput panel nearby.
11. If using multiple Y-axes, evaluate replacing with small multiples.
12. If keeping dual-axis, explicitly bind units/axes via Field overrides.
13. Test at least two time ranges and different screen sizes.
14. Inspect No data, gaps, scrape errors, spikes, and threshold breaches above max.
15. Hover tooltips to cross-check chart visuals against query/table values.
16. Verify legends do not misstate series names or aggregations.
17. Test Viewer role and links to Explore/logs/traces where supported.
18. Capture screenshots including full axes, units, and time range for reports.
19. Document caveats and rationale whenever deviating from defaults.

### 25.1. Configuration Steps in Grafana Panel Editor

For Time series or Bar charts supporting these options, follow:

1. Open dashboard, open panel menu, select **Edit**.
2. Inspect **Query** and **Query options**: Prometheus data source, metric, aggregation, step/min interval.
3. Under **Standard options**, set **Unit** first; configure Min/Max and Soft min/Soft max as supported.
4. In **Time series**, open **Axis** settings for placement, label, Linear/Logarithmic/Symlog scale, and range controls per version.
5. Under **Graph styles** (or equivalent display group), locate **Stack series**; enable Normal/100% only after proving additivity.
6. Under **Field overrides**, select fields/series deliberately to set units, axis placement, or styling; check overrides against new series.
7. In **Bar chart**, confirm value axis starts at 0 when bar height/length encodes magnitude.
8. Use **Inspect / Data** or Explore to check real frames/values; hover tooltips and test a spike window.
9. **Apply/Save** after testing at least two services or instances and an abnormal time range.

Option names vary by Grafana version and panel plugin. If an editor lacks an option, never fake it via a transformation that alters data meaning; pick a better-suited visualization instead.

### 25.2. Decision Flowchart for Stacking and Multiple Axes

~~~mermaid
flowchart TD
    A["Multiple series to display"] --> B{"Same unit, same time window?"}
    B -->|No| C["Split into separate panels sharing time range"]
    B -->|Yes| D{"Non-overlapping, additive parts?"}
    D -->|Yes| E{"Need total or share?"}
    E -->|Total| F["Normal stacking and verify sum"]
    E -->|Share| G["100% stacking with absolute total panel nearby"]
    D -->|No| H["Independent lines, no stacking"]
    H --> I{"Need dual Y-axes for different units?"}
    I -->|No| J["Shared Y-axis, unit, and scale"]
    I -->|Yes| K["Prefer small multiples"]
    K --> L["If keeping dual-axis: state units, ranges, and correlation caveat"]
~~~

## 26. UI Failure Checklist and Fixes

| Symptom | Risk | Fix |
| --- | --- | --- |
| Bar axis starts at 190 ms | Exaggerates height differences | Zero baseline or switch chart type |
| CPU 60–65% fills whole height | Viewers assume massive jump | 0–100% Y or clearly labeled zoom panel |
| Two Time series each auto-range | Cannot compare absolute levels | Shared Y range or Table |
| Fixed Max below spike | Clips data and thresholds | Soft max or high enough fixed max |
| Unlabeled log scale | Viewers misread ratios and gaps | Add axis/title/description labels |
| Zeros silently dropped on log scale | Missing data misread | Switch scale or handle zeros explicitly |
| Normal stack total + errors | Double-counting | Stack mutually exclusive status classes |
| 100% stack with only 2xx and 5xx | Denominator misses 4xx/3xx | Add missing classes or rename title |
| 100% stack without total | Traffic scale hidden | Add request rate/count panel |
| Stacking p50/p95/p99 | Meaningless “total latency” | Plot separate unstacked lines |
| Stacking cumulative histogram buckets | Double-counts observations | Use non-overlapping bins / heatmap |
| Stacking heap used/committed/max | Sums nested bounds | Plot three unstacked lines |
| Stacking CPU % across instances | Mixed denominators | Use CPU cores or per-instance panels |
| CPU % and latency ms on auto dual-axis | False visual correlation | Small multiples sharing time range |
| Dual-axis intersection | Misread as equal values | Explain axes / split panels |
| `rate` and `increase` in one panel | Confuses requests/s with requests | Normalize units before comparing |
| Missing samples bridged by line | Hides scrape gaps | Show null/no data properly |
| Mean of per-series error rates | Skewed when traffic varies | Compute ratio from counters properly |
| Log entries called failed requests | Wrong impact scale | Separate metric and log semantics |
| Screenshot missing tick labels | Axis unverifiable | Capture full axes and time range |

## 27. Guided Lab

**Prerequisites:** Grafana with a Prometheus data source and edit permissions on a lab dashboard. Examples use hypothetical HTTP metrics; adapt metric/label names to your actual schema. No changes to production data required.

### Part A — Identifying Axis Truncation

1. Create a Time series for CPU or an instance gauge ratio using live data.
2. Record Min, Max, and current unit.
3. Inspect a normal time range and a range with a spike.
4. Set Y-axis to 0–100 if the metric is 0–100 percent; note how perception shifts.
5. Duplicate the panel for detailed inspection with a narrow Y range, clearly adding “Zoom” to the title.
6. Create a Bar chart comparing two services, verifying bars start at 0.
7. Capture screenshots of both views of the same values, including tick labels and time range.

### Part B — Verifying Stacking

8. Query requests/s grouped by status class.
9. Verify groups are disjoint and sum to total.
10. Enable Normal stacking and record the sum at a verification timestamp.
11. Enable 100% stacking and record each status class share.
12. Compare against total request rate on another panel to retain scale context.
13. Temporarily add a total query and observe double-counting; then **remove the invalid query**.
14. Plot p95 and p99 latency; keep lines unstacked on the same unit.

### Part C — Comparing Multiple Axes

15. Plot CPU usage percent and p95 latency ms from available data.
16. Combine into one panel with dual Y-axes and record axis bounds.
17. Alter one Y-axis range and observe how intersections and apparent slopes shift.
18. Split into two Time series panels over the same time range and compare again.
19. Document your decision to keep or drop dual-axis based on unit comprehension.

### Part D — Verifying Underlying Data

20. Cross-check values using Table/Explore instead of reading curves alone.
21. Switch short and long time ranges and inspect max data points/step.
22. Inspect gaps when lab scrapes drop out; never fill zeros arbitrarily.
23. If Loki is available, compare LogQL counts against PromQL request rates and state unit differences.
24. If Tempo is available, open a trace waterfall and explain why child durations must not be added to parent duration.
25. Write answers to the self-assessment questions.

### Acceptance Table

| Criterion | Evidence | Result |
| --- | --- | --- |
| Axis baseline | Bars and absolute panels use suitable baselines | PASS / FAIL / NOT TESTED |
| Zoomed axis | Clear title, unit, and tick labels | PASS / FAIL / NOT TESTED |
| Time range | Two options compared over identical range | PASS / FAIL / NOT TESTED |
| Soft/Fixed range | Neither spikes nor thresholds clipped | PASS / FAIL / NOT TESTED |
| Normal stack | Additive parts only, accurate sum | PASS / FAIL / NOT TESTED |
| 100% stack | Complete denominator and companion total panel | PASS / FAIL / NOT TESTED |
| Quantiles | p50/p95/p99 unstacked | PASS / FAIL / NOT TESTED |
| Dual-axis | Clear units/ranges or replaced with small multiples | PASS / FAIL / NOT TESTED |
| PromQL semantics | Rate/count/percent distinguished cleanly | PASS / FAIL / NOT TESTED |
| No data | Missing data never treated as zero | PASS / FAIL / NOT TESTED |
| Tooltips and legends | Values and units verifiable | PASS / FAIL / NOT TESTED |
| Drilldown | Logs/traces links preserve scope where available | PASS / FAIL / NOT TESTED |

## 28. Self-Assessment Questions

### Question 1

CPU rises from 60% to 65%. Why can a chart with a 59–66% Y-axis mislead?

**Hint:** A tight Y-axis makes small deltas span the full height; check numeric values and baselines.

### Question 2

Should a Bar chart comparing p95 latencies of 200 ms and 240 ms start at 190 ms?

**Hint:** Not if readers judge magnitude by bar length; use a zero baseline or switch visualizations.

### Question 3

Total requests 100 rps, 5xx 5 rps. Is Normal stacking them to show 105 rps valid?

**Hint:** No; errors are a subset of total. Stack only mutually exclusive groups.

### Question 4

Why doesn't a 100% stack tell the full story about failed requests?

**Hint:** It shows relative share only; total traffic volume may have changed sharply.

### Question 5

Can you stack p50, p95, and p99 to show “total latency”?

**Hint:** No. Quantiles are not additive.

### Question 6

CPU % and latency ms curves cross on a dual-axis panel. Does that mean they are equal?

**Hint:** No. Each curve uses a different axis, unit, and range.

### Question 7

When is a log scale reasonable, and what happens with zeros?

**Hint:** When positive values span orders of magnitude; standard log scales cannot plot zeros or negatives.

### Question 8

Why shouldn't cumulative histogram buckets be stacked?

**Hint:** Larger buckets already include smaller buckets, causing double-counting.

### Question 9

Why shouldn't `rate(counter[5m])` be plotted alongside `increase(counter[5m])` as if they shared units?

**Hint:** Rate is counts per second; increase is count over the window.

### Question 10

A dashboard shows No data during scrape loss. Can we fill zero to prevent gaps in the chart?

**Hint:** Avoid doing so; zero is a measured value, whereas No data is missing measurement.

## 29. Pre-Handover Checklist

- [ ] Panel title states exact measurement and scope.
- [ ] Metric/log query verified in Explore.
- [ ] Units match query values: bytes, seconds, rps, count, or percent.
- [ ] Bar chart axes start at 0 when length encodes absolute magnitude.
- [ ] Zoomed Time series axes are clearly labeled with absolute-level reference nearby.
- [ ] Compared panels share consistent Y ranges/scales.
- [ ] Fixed Max never hides spikes or thresholds.
- [ ] Soft min/max used appropriately.
- [ ] Linear/log/symlog chosen based on data and clearly labeled.
- [ ] Zeros/negatives not silently dropped on log scales.
- [ ] Time range, step, and rate lookback window verified.
- [ ] No data/gaps not replaced with unverified zeros.
- [ ] Stacked series share identical units and additive semantics.
- [ ] Total never stacked with subsets.
- [ ] Quantiles, cumulative histogram buckets, heap used/committed/max, and trace parent/child durations never stacked.
- [ ] 100% stack includes complete denominator and nearby absolute total panel.
- [ ] CPU % across differing instance denominators not wrongly summed.
- [ ] Dual-axis has explicit axis names, units, and justification; small multiples considered first.
- [ ] Tooltips, legends, and axis ticks allow inspecting raw values.
- [ ] Thresholds, colors, and fills do not exaggerate perception.
- [ ] Screenshots/reports retain full axes, units, and time range.
- [ ] Tested at least two time ranges, multiple instances, and spike scenarios.
- [ ] Path to logs/traces provided when root-cause verification is needed.

## 30. References

- [Grafana: Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/) — axes, styling, stacking, axis options, and displaying time series.
- [Grafana: Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/) — units, min/max, soft min/max, and standard field options.
- [Grafana: Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/) — overriding display styles, units, axes, and per-field settings.
- [Grafana: Bar chart visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-chart/) — bar charts, categories, and field display.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, labels, and timestamps.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile`, and semantics.
- [Grafana Loki: Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/) — functions like `count_over_time` to build metrics from log entries.
- [Grafana Tempo: TraceQL](https://grafana.com/docs/tempo/latest/traceql/) — querying spans and traces for latency investigation.

Grafana option names, defaults, and capabilities vary by version/plugin. Inspect the editor UI in your deployment environment; all PromQL/LogQL examples must be adapted to actual metric names and labels.

## 31. Key Takeaways

**A numerically accurate chart can still distort perception if axes, stacking, or multiple coordinate scales are not designed transparently.** For bar charts showing absolute magnitude, default to a zero baseline. For Time series, zoom the Y-axis only when inspecting fine fluctuations, and label the bounds clearly. Never cap max so tightly that spikes disappear, never mask zero/no data, and never use a log scale without explaining it.

**Stack only series with identical units, matching time windows, and zero overlap**; never stack total with errors, p95 with p99, heap used with max, cumulative histogram buckets, or trace parent with child durations. 100% stacking tells you share, not scale. Dual Y-axes can be useful yet easily manufacture fake visual correlation; prefer two aligned panels sharing the time range with clear units.

In Grafana observability and incident investigation, the ultimate goal is letting viewers trace from shapes back to **exact values, units, denominators, timestamps, services, and supporting evidence**. Visuals should clarify the incident, never create a second incident out of presentation flaws.
