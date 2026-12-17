# Using Logarithmic Axes and Multiple Axes When Clearly Justified

A Grafana chart can plot data accurately and still lead viewers to **misjudge incident severity**. For example, a service using 10 MB of RAM can virtually vanish on the same linear axis as a service using 10 GB. In another situation, lines for *requests/second* and *error ratio (%)* overlaid together can look like they fluctuate in lockstep solely because the author tuned two Y-axes. Both presentation techniques require careful consideration before use.

This lesson belongs to the **Time Series Charts** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents. The focus here is **how to choose and explain Time series axes**: when to use a logarithmic axis, when dual Y-axes are warranted, and how to prove those choices improve data reading.

## 1. What Should You Be Able to Do After This Lesson?

Learners should be able to:

1. Explain why a linear axis emphasizes **absolute differences**, whereas a logarithmic axis highlights **ratios and orders of magnitude**.
2. Recognize the key requirement of a log scale: values must be **positive**; zeros and negative values need transparent handling.
3. Decide when two quantities with **different units** belong in two panels vs. one panel with dual Y-axes.
4. Configure **Scale, Unit, Axis placement, Axis label, and Field overrides** in Time series according to the capabilities of the Grafana version in use.
5. Use **Explore, Query inspector, and Inspect → Data** to confirm the chart has not hidden gaps, altered metric meaning, or created spurious correlation.
6. Write acceptance criteria, add annotations/notes, and validate the dashboard with target users.

## 2. Linear and Logarithmic Axes Interpret Values in Two Different Ways

### 2.1. Linear Axis: Equal Distance for Equal Absolute Difference

On a **linear axis**, the distance from 10 to 20 equals the distance from 90 to 100 because both increase by **10 units**. This is usually the easiest-to-read default for requests/second, error percentage, CPU usage, latency within a narrow band, or capacity levels evaluated against thresholds.

Example with values 10, 20, 30, 40:

```text
Linear
40 |                         *
30 |                  *
20 |           *
10 |    *
 0 +------------------------------> Time
      t1     t2     t3     t4

Each 10-unit increment produces the same vertical spacing along the Y-axis.
```

When a very large value sits next to a very small one, the smaller values get compressed near the bottom. That does not mean small values are unimportant; it only means **one unit has the same height anywhere along the axis**.

### 2.2. Logarithmic Axis: Equal Distance for Equal Ratios

With a **logarithmic (log) scale**, the distance between 1 and 10 equals the distance between 10 and 100 when using base 10: both represent a **10× increase**. Underlying values remain 1, 10, or 100; the axis only changes how points are positioned on the plot.

| Original Value | `log10(value)` | Relative Position on log₁₀ |
|---:|---:|---|
| 0.1 | -1 | One tier below 1 |
| 1 | 0 | Reference mark |
| 10 | 1 | One tier above |
| 100 | 2 | Two tiers above |
| 1,000 | 3 | Three tiers above |
| 10,000 | 4 | Four tiers above |

**Negative numbers in the `log10(value)` column do not mean the data values are negative.** For example, `log10(0.1) = -1` while the original value 0.1 is still positive.

```text
Linear axis for 1, 10, 100, 1000
1000 |                     *
 100 |
  10 |
   1 | *    *     *
     +---------------------------> Time

Logarithmic axis, base 10
1000 |                     *
 100 |              *
  10 |       *
   1 | *
     +---------------------------> Time

Diagram illustrates Y-axis positioning only; it does not represent real data.
```

On a log scale, a line rising from 1 to 10 has the same **visual rise** as a line rising from 100 to 1,000. Yet:

- Rising from 1 to 10 adds 9 units.
- Rising from 100 to 1,000 adds 900 units.
- Both represent a **10× ratio increase**.

Thus a log scale fits when the question is **"how many times larger/smaller?"**, whereas it can mislead viewers who need to know **"how many absolute units did it increase?"**.

### 2.3. Changing the Axis Differs from Taking a Logarithm in the Query

The following two actions are **not equivalent** in terms of returned data:

- **Switching Axis Scale to Logarithmic in Grafana:** the query still returns original measurements; the Y-axis spaces ticks logarithmically, and axis labels must state the original quantity and unit.
- **Applying `log10()` to data in the query or a transformation:** the result becomes the logarithm of the original value; units and numeric interpretation change. On a linear axis, `2` now represents an original value of `100` if using log₁₀.

When you only want to **view multiple orders of magnitude**, prefer changing the **axis scale**. Do not transform all raw values with `log()` and also set a log scale, which doubles the transformation and misleads readers on values and units.

## 3. When Is a Log Scale Truly Useful?

A decision to use a log scale should stem from **data distribution, the question being answered, and the audience**.

### 3.1. Situations with Clear Justification

| Situation | Why Log Scale Helps | What Must Be Documented |
|---|---|---|
| Multiple services with memory usage differing by hundreds or thousands of times | Small lines are not flattened against the 0 axis | Service names, byte/MiB/GiB units, true values |
| Traffic from a few requests/s to tens of thousands of requests/s | Easy to see **proportional** changes in both small and large services | Log scale, time window, handling of 0 values |
| Positive durations spanning milliseconds to many seconds | Multiple orders of magnitude can be read simultaneously | Original latency, units, p50/p95/p99 definitions |
| Log/record counts spanning a wide positive range | Prevents large series from hiding smaller series | Logs per window vs. logs/s; do not confuse units |
| Analyzing exponential growth trends | A nearly straight line on a log scale suggests roughly constant growth rate | Explain that shape alone does not prove causation |

For example, a panel comparing **working set memory** across processes from a few MB to tens of GB can use a log scale so smaller processes remain visible. However, if the question is **"how many GB remain before RAM fills up?"**, a linear panel in actual capacity is usually better.

### 3.2. When to Keep a Linear Axis

- **Percentages with clear thresholds** such as 0–100% CPU utilization, success rates, or SLO error rates. A linear axis lets on-call engineers read gaps in *percentage points* relative to thresholds.
- **Counts/capacities needing absolute differences:** an increase of 500 requests/s may matter more than a 10% relative rise depending on system scale.
- **Data where 0 or negative values carry meaning:** e.g., 0% error rate, sub-zero temperatures, cash-flow changes, or positive/negative deltas.
- **Series within a narrow band:** e.g., latency from 110 ms to 180 ms, where a log scale adds no clarity.
- **When thresholds must be read accurately:** e.g., disk free bytes compared to the minimum space needed to run a job.

If the goal is comparing **relative change** across differently sized services, computing **percentage growth (%)** and plotting on a linear axis is sometimes clearer than applying a log scale to absolute values.

### 3.3. Quick Decision Flowchart

```mermaid
flowchart TD
    A["Want to compare series of the same quantity"] --> B{"Does data span multiple orders of magnitude?"}
    B -->|No| C["Prefer linear axis"]
    B -->|Yes| D{"Need to read proportional growth/decline?"}
    D -->|No| C
    D -->|Yes| E{"Are 0 or negative values important?"}
    E -->|Yes| F["Consider separate panels, linear, or supported specialized scale"]
    E -->|No| G["Try log scale, verify labels and readability"]
    G --> H["Check Explore/Inspect and target users"]
```

This is a selection guide, not an automatic rule. If a log panel confuses viewers, **two linear panels separated by scale** may be easier to read.

## 4. Important Limitations: Zero, Negative Numbers, Nulls, and Sparse Data

The ordinary logarithm of a real number is defined only when the number is **strictly greater than 0**. Therefore:

- `log10(1) = 0` is valid.
- `log10(0)` is **undefined**.
- `log10(-2)` has no real value.
- `null` points or *No data* remain missing data regardless of the axis chosen.

How invalid points are **skipped, hidden, or rendered** by Grafana can vary across versions, visualizations, and scale options. Never rely on assumed default behavior without testing.

### 4.1. Counterexample: 0% HTTP Errors

An error ratio panel returns:

| Time | Error ratio (%) |
|---|---:|
| 10:00 | 0 |
| 10:05 | 0.2 |
| 10:10 | 4.5 |
| 10:15 | 0 |

With a log scale, **the two 0 values have no valid position on the logarithmic axis**. Viewers might miss the "errors cleared" event or mistake the gap for missing telemetry. For this type of ratio, usually pick a **linear axis** with clear percentage thresholds. If very small error rates need inspection, consider an additional panel, dedicated notes, or a method suited to the data; never turn 0 into a positive number just to plot it.

### 4.2. Why You Should Not Arbitrarily Add Epsilon

A common trick is replacing `0` with `0.001` in the query or transformation to make a log scale work. For example:

```promql
clamp_min(
  sum(rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])),
  0.001
)
```

This expression forces **present values smaller than 0.001** up to 0.001. It **does not create a series for an empty vector**. The 0.001 floor also makes all smaller values look identical, changing the chart's meaning.

Therefore, **this trick is not recommended for default operational reporting**. If a research case genuinely needs a display floor, document the rule, display the original data alongside it, and test cases with 0, absent series, and nulls. Never label clamped numbers as "raw measurement results."

### 4.3. Symlog or Mixed Scales

Some tools/versions offer scale modes that handle the region near 0 and negative values differently from pure log, such as **symmetric logarithmic**. If your Grafana version and visualization actually provide such an option, read its version documentation and test sample data to understand the transition, linear region near 0, and tick meanings.

**Do not assume an option named similarly to log will handle 0 or negatives the way you intend.** If unverified, the clearest option is keeping linear or splitting panels.

### 4.4. Gaps Differ from Zero Points

A time series returning 0 is an observation computed from data per the query definition; a null point or absent series can result from collector, scrape, sampling, or transformation behavior. Changing the scale does not create new data.

When using a log scale, always test at least four cases:

1. Small positive values.
2. Large positive values.
3. Zero values.
4. Missing/null intervals or empty query results.

If valid negative data exists, add a fifth case. Inspect the plotted line, tooltips, and Inspect → Data so hidden points are never mistaken for 0.

## 5. Multiple Y-Axes: Same Time, Different Scales

A Time series normally has **X as time** and **Y representing value**. When placing two quantities with different **units** or vastly different **magnitudes** in the same panel, Grafana may allow assigning series to **left/right** Y-axes via axis configuration and field overrides depending on version.

For example, the checkout service has two quantities:

- **Traffic:** 800–1,600 requests/s.
- **Error ratio:** 0.2–6%.

Forcing both onto a single linear 0–1,600 Y-axis pushes the percentage curve flat near 0. Moving error ratio onto a **right axis of 0–100%** makes both lines readable within one timeframe.

```text
Left axis (req/s)                      Right axis (%)
1,600 |          traffic /\           | 10
1,200 |   traffic  ____/  \___        |  7
  800 |  __________            \__   |  4
      |          error ratio  /\      |  2
      |                     _/  \_    |  0
      +------------------------------------> Time

Illustrative diagram; true values are determined only from the query.
```

**Left/right Y-axes do not turn traffic into error ratio or prove causation.** Two axes merely place differently scaled data in the same viewport. Choosing min/max can make two lines appear more positively or inversely correlated than they really are.

### 5.1. Conditions for Using Dual Y-Axes

Consider it only when **all** of these conditions hold:

1. The two metrics have an **operational relationship needing temporal comparison**, such as traffic and error ratio around a deploy.
2. The two metrics have **different units** or ranges too far apart for one axis to be readable.
3. Viewers need to compare **timing of changes**, not use line positions to conclude the values are equal.
4. **Axis names, units, legends, and series** can be labeled clearly—even in static screenshots.
5. You have evaluated whether **two vertically stacked panels with the same time range** would be simpler, more faithful, and easier to operate.

Combining two quantities just to "save space" is rarely enough reason.

### 5.2. Cases Where Splitting Panels Is Better

| Situation | Why Splitting Panels Helps |
|---|---|
| CPU utilization (%) and memory usage (bytes) both have separate thresholds | Two axes, two thresholds, and two reading modes at once cause clutter |
| Error rate (%) and p95 latency (ms) each have separate SLOs | Each metric needs its own viewport and thresholds |
| One series uses a log scale, the other uses linear | Hard to read relative growth; same height easily misread as same meaning |
| More than two units | Left/right axes cannot clearly present every quantity |
| On-call needs to read exact numbers during an incident | Separate panels provide more consistent axes and units |
| Dashboard viewed on narrow screens | Dual-axis labels and legends can overlap or truncate |

Two panels **stacked vertically on the dashboard with a shared time range** still let you align timing without inducing strong visual false correlation. You can use dashboard links, shared crosshair/cursor, or corresponding explore actions if supported by your version.

## 6. Risk of Misinterpretation When Using Dual Axes

### 6.1. Spurious Correlation from Cherry-Picked Min/Max

Suppose traffic rises from 1,000 to 1,100 requests/s (**+10%**) and p95 latency rises from 100 to 180 ms (**+80%**).

If the traffic axis is cropped to 1,000–1,100 and latency is set to 100–180, both lines climb from bottom to top of the panel, creating the illusion that "both jumped equally." In reality, **growth percentages and units are completely different**.

Questions to ask:

- Were Min/Max chosen from operational thresholds or just to overlay the lines neatly?
- If Min/Max shifted slightly, would viewers still draw the same conclusion?
- Does the tooltip show both raw numbers and original units?
- Can readers tell **which line belongs to which axis**?
- Is there data/testing confirming causation, or are they merely co-moving in time?

**Two lines rising together do not prove traffic caused latency.** Both could be triggered by a deploy, CPU contention, downstream errors, or another factor.

### 6.2. Do Not Mix or Stack Different Units

Stacking makes sense only when series are **additive** within the same quantity and unit. Never stack:

- Requests/s with error percentage.
- CPU (%) with memory bytes.
- p95 latency (ms) with requests/s.
- Logs/second with request duration.

If you need the breakdown of **the same** total—such as requests/s by HTTP status code—you can consider stacking with the same unit, while still verifying additivity and chart intent. Ratios, quantiles, or averages **cannot be meaningfully summed**.

### 6.3. Do Not Equate "Intersecting Lines" with "Equal Values"

On dual Y-axes, where two lines cross is merely **an overlapping pixel position**, not proof that 1,000 requests/s "equals" 3% errors. Because the two axes use independent mappings, the intersection point shifts whenever you adjust scale or min/max.

Best practice is noting in the description: *"Dual axes have different units; compare timing of changes, not absolute height or line intersections."*

## 7. Configuration Workflow in Grafana Time Series

Option names and locations vary across Grafana versions and plugins. This section describes the **common logical workflow**; learners should verify their active UI and execute against a connected data source.

### 7.1. Start from a Meaningful Query

Suppose Prometheus has counter `http_server_requests_total` with labels `service` and `status`.

**Query A — traffic (requests/s):**

```promql
sum(
  rate(
    http_server_requests_total{
      service="checkout"
    }[$__rate_interval]
  )
)
```

**Query B — HTTP 5xx error ratio (%):**

```promql
100 *
sum(
  rate(
    http_server_requests_total{
      service="checkout",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_server_requests_total{
      service="checkout"
    }[$__rate_interval]
  )
)
```

Metrics and labels are **illustrative**: replace them with actual instrumentation definitions. For Query B:

- Result falls in **0–100** when the denominator is valid and numerator/denominator logic is consistent. Choose the percentage unit matching 0–100.
- If the 5xx series is absent, the ratio may return no series; if total requests equal 0, division can be undefined.
- Query B is unsuitable for a log scale when 0% is a frequent/meaningful state.
- With dashboard variables supporting multi-value/*All*, use proper selectors and interpolation such as `service=~"$service"` when variables are configured accordingly.

Test both queries independently in **Explore** first. Never fix a broken query by changing axes.

### 7.2. Setting Up a Dual-Axis Panel

1. Open the dashboard, add or edit a **Time series** panel, select the proper Prometheus data source, and enter queries `A`, `B`.
2. Confirm both queries share the same time range, service context, and window semantics, returning suitable time series results.
3. Under **Standard options**, set clear display names and proper units per field/series (typically via **Overrides** when a panel mixes unit types).
4. Assign **traffic** to the **left axis**, unit requests/second; assign **error ratio** to the **right axis**, unit Percent (0–100). Depending on version, these controls typically live under **Axis / Placement / Scale** and **Field overrides**.
5. Set **Axis label** describing quantity and unit, e.g., "Traffic (req/s)" and "HTTP 5xx ratio (%)".
6. Default to **Linear** for both examples; configure min/max when operationally justified. For percentages spanning 0–100, choose an appropriate range and note if the axis zooms into a sub-range.
7. Enable tooltips/legends clearly showing which axis each series belongs to; choose distinct colors that remain readable for color-vision deficiency.
8. Inspect data via **Inspect → Data** and queries via **Query inspector**; test across low traffic, high traffic, 0% error rate, and missing backend data.
9. Save the dashboard; **Apply panel** if required by the UI, then **Save dashboard** and reload to verify changes persist.

Versions differ in how they configure **scale per field or series group**. If the UI does not support mixing/placing scales as intended, **split panels** rather than forcing an under-explained chart.

### 7.3. Configuring a Log Scale for a Positive Quantity

Suppose you want to compare RSS memory across multiple services spanning orders of magnitude over time:

```promql
sum by (service) (
  process_resident_memory_bytes{
    service=~"checkout|payment|batch"
  }
)
```

This query works only if the exporter actually emits `process_resident_memory_bytes` with a `service` label as shown. In many systems, this metric uses other labels such as `job` or `instance`; adjust before using.

After testing the query:

1. Select **Time series**, inspect the real series and positive value range.
2. In axis options, select **Scale → Logarithmic** if supported by your version; check base/ticks if the UI exposes options.
3. Set unit **bytes** (matching the metric definition). Tooltips must display original values in readable units such as MiB/GiB when configured properly.
4. State in the panel title/description: **"Memory per service — logarithmic Y axis"** or an equivalent clear note.
5. Test cases for a new service, no series, 0 metric, or stopped scraping; confirm the chart hides no critical facts.
6. Place a linear panel or Table next to it when on-call engineers need to read **absolute usage and capacity thresholds**.

**Do not make log scale the default for every wide-amplitude chart.** If the question is "which service exceeded the 4 GiB limit?", a linear axis with a 4 GiB threshold drives clearer action.

### 7.4. Settings to Check During Save/Provisioning

Dashboard JSON or provisioning stores panel configurations, field options, and overrides alongside queries. Operational workflows should verify:

- Dashboard UID and data source UID are stable.
- Query Ref IDs match when field overrides target queries.
- Override field matchers do not rely on fragile display names.
- Axis placement, scale, unit, min/max, and labels apply to the **intended series** after deployment.
- The dashboard opens under on-call/Viewer permissions; query permissions for Prometheus/Loki/Tempo work.
- If managed via files/provisioning, manual UI edits are reconciled back to the primary config source per process.

Scale and axis settings are **presentation properties**; they do not change ingested data. When validating numbers, always inspect the source query.

## 8. When Data Comes from Loki or Tempo

Time series lines do not have to come only from Prometheus metrics, yet **the input must be time-indexed numbers with valid semantics**.

### 8.1. Loki: Count or Compute Log Rate Before Plotting

If Loki holds logs with label `service_name="checkout"`, the following query counts lines containing `timeout` per 5-minute window:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

The result is **log lines per 5-minute window**, not requests/s. For logs/second rate, use:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

When comparing **requests/s** from Prometheus with **logs/s** from Loki:

- The two quantities have different units and may use separate axes if viewers truly need to compare timing.
- One request can emit **multiple** log lines or none; logs/s must never automatically be called an error ratio.
- A LogQL query returning **raw log lines** is not directly a numeric time series for a Y-axis.
- If error logs are frequently 0, a log scale can hide zero points; linear or a separate panel is more sensible.
- Keep the same time range and understand sampling/aggregation intervals in both sources.

### 8.2. Tempo: Trace Waterfalls and Metrics from Traces Are Two Different Things

A Tempo trace contains spans, durations, and parent–child relationships; trace view is meant for investigating a specific request. **You cannot place an entire trace waterfall on the right Y-axis of a Time series panel** like a metric series.

To plot numeric series from traces, you need a mechanism generating/querying **span metrics, service graph metrics, or TraceQL metrics** if supported by your backend, version, and configuration. Results must be evaluated for units, labels, sampling, and reliability before using a log axis or dual axes.

During incident analysis, it is usually cleaner to:

1. Use Prometheus metric panels to spot when errors or latency spiked.
2. Use Loki to inspect logs for the same service and time range.
3. Use a trace ID from logs, exemplars, or data links to open the corresponding trace in Tempo.
4. Add trace-derived metric charts only when the pipeline and metric definitions are clearly established.

Connecting all three data sources in Grafana **does not automatically generate** numeric series for arbitrary trace queries.

## 9. Resolution and Calculation Windows Can Alter Line Shape

Before concluding that a log axis or dual axes "revealed a new trend," check **time and resolution**:

- **Time range:** 15 minutes differs from 24 hours. Over long ranges, brief peaks get smoothed out.
- **Query step / Max data points:** how many evaluation timestamps appear depends on resolution and query limits.
- **`$__rate_interval` or fixed `[5m]` windows:** `rate()` reads samples inside the window, so different windows yield different smoothness and peaks.
- **Refresh interval:** polling more often does not create extra backend samples.
- **Time shift/offset:** comparing two periods requires clarity on which timestamps historical values align to.
- **Labels and variables:** changing service/environment changes series count and value ranges.

For instance, if panel A uses `rate(counter[1m])` and panel B uses `rate(counter[15m])`, two curves appearing in different proportions **may stem from aggregation windows**, not axis scale. Compare directly only when definitions, step, and scope are compatible.

### 9.1. Keep Missing Values Separate from Zero

When a log-scale line breaks, distinguish:

| Observation | Possible Cause | Check |
|---|---|---|
| Value 0 exists in Inspect → Data, yet point does not appear on log axis | Log scale cannot mathematically represent 0 | Try linear, inspect tooltip/source values |
| No fields or series | Query returns empty, wrong label filter, backend has not ingested | Check Explore, time range, and data source |
| Frame contains null | Dropped samples or transformation introduced gaps | Inspect data before/after Join, Reduce, Convert |
| Negative value appears | Genuinely signed metric, calculation/query edit produced negative, or anomalous data | Check semantics; avoid forcing log |
| Line bridges missing segments | Connect nulls/display setting | Turn off connect nulls to expose gaps |
| Query error/timeout | Backend, permissions, syntax, or load | Check Query inspector and connectivity |

**A log axis only changes point placement**; it cannot recover lost series and is not a null-handling tool.

## 10. Three Design Scenarios Requiring Reasoned Choices

### Scenario A — Comparing CPU Across Three Services

Three services have CPU utilization of 15%, 35%, and 92%. The on-call question is which service is close to the 85% alert threshold.

**Choose a linear 0–100% axis**, display the threshold per its exact definition, and keep service names. A log scale can make lower values look disproportionately large, while the operator decides by **percentage points to the threshold**, not orders of magnitude.

### Scenario B — Comparing Load Across Two Differently Scaled APIs

A small API sees 1 to 15 req/s; a large API sees 800 to 12,000 req/s. The question is whether the small API experienced a similar **roughly 10× surge**.

You can try a **log scale** for both series if all relevant points are positive. Emphasize:

- The chart illustrates **proportional** variation.
- Tooltips must show true req/s numbers.
- Timestamps with 0 or missing samples require separate display/checking.
- If on-call needs absolute capacity planning, include a supplementary linear panel.

### Scenario C — Tracking Traffic and Error Ratio Around a Deployment

Traffic fluctuates 500–2,000 req/s; error ratio fluctuates 0–8%. Operators want to know whether error ratio started rising **before or after** traffic changed.

You may consider a Time series with **traffic on the left axis (req/s), error ratio on the right axis (%)**, both **Linear**, with a clear legend. However:

- Plot the error-ratio SLO threshold in the matching percentage scale.
- Do not assert traffic caused errors simply because both lines shifted near each other.
- Avoid tuning min/max just to make lines "look nice" or cross.
- Use Explore/logs/traces and deployment markers to find root cause.
- If readers struggle or other metrics are needed, split into two panels sharing the time range.

## 11. Process for Auditing a Suspect Log or Dual-Axis Chart

### Step 1 — Write Down the Question and Reading Criteria

For example, "Observe proportional change in service memory" or "Compare the timing of traffic rise vs. error ratio." If the goal cannot be stated clearly, avoid advanced axis settings for now.

### Step 2 — Read Raw Queries in Explore

Run each query with **the same time range, service, and data source**. Confirm:

- Raw values and units.
- Are there zeros, negatives, nulls, or absent series?
- Which values are counters, gauges, rates, ratios, or percentiles?
- Were labels aggregated away or filtered incorrectly by `$service`?

### Step 3 — Inspect the Data Frame

In the panel, open **Inspect → Data** and note:

- Time and numeric fields.
- Which series belong to Query A vs. B.
- Labels, point counts, raw min/max values.
- Did any transformation change values before visualization?

If numbers after transformations no longer match Explore, fix the transformation before evaluating axes.

### Step 4 — Compare the Same Data on Linear vs. Log

Create a test copy or temporarily toggle settings in the panel to compare:

- Does it make proportional growth/decline easier to understand?
- Are any 0 values or negative points hidden?
- Does it obscure absolute differences?
- Do operators clearly notice the **logarithmic scale** label and unit?

Never conclude "log is better" merely because the smaller line looks more visible. It must improve a **specific operational decision**.

### Step 5 — Test Single-Axis Panels vs. Dual Axes

When two metrics have different units, compare **one dual-axis panel** against **two vertically stacked panels**. Ask target users to answer questions such as:

- At 10:05, what was traffic in req/s? What was error ratio in %?
- Which chart shows which change began first?
- Would someone infer causation solely from slopes or intersections?
- Is it still readable in a static screenshot without tooltips?

If one setup causes frequent unit mistakes or misread relationships, pick the other.

### Step 6 — Readback After Saving

Save the dashboard, reload, and verify field overrides. When using provisioning/GitOps, confirm axis settings exist in the deployed dashboard from the authoritative source. Test with an actual viewer account; data source and folder/dashboard permissions can affect visibility even when axis settings are right.

## 12. Hands-On Lab: Deciding Whether Log Scale and Dual Axes Are Needed

### Lab Prerequisites

Have Grafana and an active Prometheus data source with permission to create/edit a test dashboard. If Loki/Tempo contain data, complete the extension part. Illustrative metrics/labels apply only when actually emitted by your environment; substitute equivalent series confirmed in Explore.

### Part A — Distinguishing Linear and Logarithmic

1. Open **Explore** with Prometheus and locate at least two positive series of the same quantity spanning clearly different ranges.
2. Create a Time series panel with both series, set the right unit, and record each series' min/max.
3. Observe with **Linear**; capture a screenshot or note whether the smaller series is readable.
4. Switch **Scale → Logarithmic** if supported by your version; re-read axis ticks and record true tooltip values.
5. Describe one case where log scale is better and one where linear is better.
6. Test data with 0 points or missing-data gaps; see how the chart renders differently without altering raw data.

### Part B — Dual Axes for Two Units

1. Write two PromQL queries with the same service and time range: **traffic (req/s)** and **error ratio (%)**.
2. Start with **two independent panels** to understand the data and thresholds.
3. Place both queries in one Time series panel and configure left/right axes via overrides if supported by the UI.
4. Add clear labels, accurate units, and a distinct legend. Check tooltips at least at three timestamps.
5. Adjust min/max in the test copy and record how perceived slopes/intersections shift even though raw values remain unchanged.
6. Choose the final approach (two panels vs. dual axes) with reasoning tied to on-call reading needs.

### Part C — Comparing Results Before and After Configuration

1. Use **Query inspector** and **Inspect → Data** to record raw values of Queries A and B.
2. Toggle Linear ↔ Logarithmic and Left ↔ Right in the test panel; verify raw values do not change.
3. If transformations or unusual min/max exist, inspect before/after transformation.
4. Save and reload the dashboard; confirm field overrides persist properly.
5. Document the semantics of a null point, a 0 value, and a query error if reproducible in the lab.

### Part D — Extending to Loki/Tempo

1. With Loki, build a metric query using `rate()` or `count_over_time()` and explain the log/s or log/window unit.
2. To compare against Prometheus traffic, weigh splitting panels vs. dual axes when justified.
3. With Tempo, open a specific trace via Explore or a data link; explain why a trace waterfall is not a numeric series for a right axis.
4. If the system exposes compatible span metrics/TraceQL metrics, verify semantics and units before adding them to Time series.

### Acceptance Criteria Table

| ID | Passing Criterion |
|---|---|
| **AC-01** | Correctly explains spacing by **absolute difference** on linear vs. **ratio** on log |
| **AC-02** | Explains that 0/negative values have no place on a pure log axis and distinguishes them from *No data* |
| **AC-03** | Demonstrates at least one scenario where log scale helps and one where linear is required |
| **AC-04** | Configures and explains traffic on left axis, error ratio on right axis, or justifies choosing two panels |
| **AC-05** | Does not confuse two lines crossing with equal values, and does not infer causation from co-movement |
| **AC-06** | Uses Inspect/Explore to verify query, field types, units, and raw values across axis changes |
| **AC-07** | Does not stack different units or fill missing data with 0 |
| **AC-08** | After Save/readback, dashboard retains axis overrides, units, and labels; readable by target viewers |

## 13. Pre-Handoff Chart Checklist

- [ ] Stated the **operational question** that the axis configuration addresses.
- [ ] Verified **raw values, units, time range, interval, and labels** in Explore.
- [ ] If using **logarithmic**, key values are positive; tested 0, negatives, and nulls.
- [ ] Documented the **logarithmic axis** directly in the title/description or appropriate label.
- [ ] Did not use `log()` or `clamp_min()` solely to mask 0/missing data without an agreed rule.
- [ ] If using **dual Y-axes**, each axis has clear units, labels, and distinguishable series.
- [ ] Tested **two vertically stacked panels** and kept whichever option is easier for users to read.
- [ ] Checked **min/max, thresholds, tooltips, legend, and null handling** to prevent spurious correlation.
- [ ] Did not **stack** non-additive metrics or different units.
- [ ] Tested across **normal points, peaks, zero values, and missing-data gaps**.
- [ ] Verified **Loki log metrics** and **Tempo traces** use proper data types when sharing a dashboard.
- [ ] Saved, reloaded, verified **overrides and viewer permissions**, and committed to provisioning/version control if required.

## 14. Self-Check Questions

1. Why do 1 → 10 and 100 → 1,000 occupy equal distance on a log₁₀ axis?
2. What does a log axis reveal that a linear axis can hide when series differ by orders of magnitude?
3. In an error-ratio chart containing 0%, why is a log scale usually a risky choice?
4. What is the difference between changing **axis scale** and applying `log10()` in the query?
5. Adding a small epsilon to every 0 can distort which conclusions?
6. When placing req/s and % on the same Time series panel, what must you do so users do not confuse axes?
7. Do two intersecting lines on a dual-axis chart prove the quantities are equal?
8. Why should p95 latency not be stacked with requests/s?
9. When reading traffic and error ratio during an incident, when are two linear panels better than one dual-axis panel?
10. Why must `$__rate_interval`, time range, and step be kept comparable when comparing line shapes?
11. Can a LogQL query returning log lines be placed directly onto a numeric Y-axis? What query type is needed to plot log/s?
12. Why does a Tempo trace not automatically become a service-wide p95 latency series?
13. When dashboards are provisioned from Git, why must axis overrides be verified after deployment?
14. If a log scale makes a "zero errors" curve disappear, which tools will you use to verify actual state?

## Key Takeaways

**Linear axes fit reading absolute differences; logarithmic axes fit comparing ratios across orders of magnitude when key data is positive.** Dual Y-axes can help align timing between two differently unitized quantities, yet they can also induce false visual correlation. In most operational dashboards, **one clear axis per quantity** or two panels sharing a time range is easier to verify.

Every decision to use a log scale or multiple axes must have **a rationale tied to the user's question**, transparent labels/units, and verification evidence in **Explore, Query inspector, and Inspect → Data**. The ultimate goal is helping dashboards support accurate system investigation rather than merely making lines look dramatic.
