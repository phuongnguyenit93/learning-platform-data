# Choosing Color Palettes and Rules by Series or Value

## 1. Color in Grafana Is Part of Data Semantics

On an observability dashboard, on-call engineers often notice **colors** before reading individual numbers: green suggests normal, orange suggests attention needed, and red suggests abnormal. However, a chart using colors without clear rules can mislead viewers:

- The `checkout` line was green, but after series order shifted, it became purple on the next load.
- HTTP error ratio is `0.025` (i.e., 2.5%), yet the threshold was entered as `3`, so the panel never transitions to the intended warning state.
- String `"DEGRADED"` renders in the same color as `"HEALTHY"` because the panel applies one fixed color to the whole field.
- A Prometheus source stopped sending data, yet the UI keeps showing the last green value so viewers assume the system is healthy.
- Two similar panels use red for opposite meanings: **high error rate** is bad, whereas **high traffic** is not necessarily bad.

Therefore, choosing a color scheme is not decoration. It is the step of mapping **data values or identities** into visual signals that operators can verify.

This lesson belongs to the **Field Customization** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module covers designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Distinguish among **color by series identity**, **color by numeric magnitude**, and **color by string state**.
2. Choose meaningful Color schemes/palettes for Time series, Stat, Gauge, Table, and other appropriate visualizations.
3. Use **Thresholds** to color by numeric values and **Value mappings** to color by codes, strings, or special states.
4. Use **Field overrides** to keep colors consistent for key series.
5. Check **units, percentage scales, null, No data, and out-of-range values** before trusting colors.
6. Design color schemes readable for color-vision deficiency, across different themes, and as dashboards scale.
7. Practice end-to-end from Prometheus/Loki queries to panels with color rules and drilldown to evidence sources.

> **Central Principle:** To assign colors properly, first know whether the question being answered is **"Which series is this?"**, **"How high/low is the value?"**, or **"Which state category does this belong to?"**. Three questions require three distinct rule types.

## 2. Three Types of Color Rules and Typical Examples

| Coloring Mode | Input to Understand | Example | Best Suited For |
| --- | --- | --- | --- |
| **By series/identity** | Field name, labels, series ID | Checkout blue, payment purple | Comparing services on Time series |
| **By numeric value** | Numeric value sharing unit/scale | Error rate <1% green, ≥1% orange, ≥3% red | Stat, Gauge, numeric Table, series/bars supporting thresholds |
| **By string or status code** | Strings/enums or discrete codes with semantic contract | `healthy` green, `degraded` orange, `down` red | Table status, Stat, State timeline/Status history |

All three can be combined on one dashboard without conflating them. For example:

- A **Time series RPS** of three services should use **stable per-service colors** to compare curves.
- A **Stat HTTP 5xx (%)** should change color by **ratio value** against operational thresholds.
- A **Status history** of `app_health_state` should change color by **defined state values**, not a continuous temperature gradient.
- A **Table of log events** should use string mappings on `level` and numeric thresholds on `duration_ms`.

### 2.1. Same Color, Different Purpose

A checkout Time series line colored red because the team picked that color to identify the service **does not mean checkout is failing**. Conversely, a red Stat background may mean **a value exceeded a threshold**. If both appear on the same dashboard, make legends, labels, and descriptions explicit so readers do not equate the two meanings.

You can adopt a design convention:

- **Identity colors:** distinguish entities without implying good/bad.
- **Status colors:** carry consistent operational meaning, e.g., "Scrape failed" is red.
- **Severity colors:** carry documented thresholds, units, and good/bad direction.
- **Unknown color:** neutral or labeled "Unknown", never mapped to normal.

This is a team design convention, not a mandatory Grafana palette.

## 3. Which Configuration Layers Does Data Pass Through?

Color is not determined solely inside a PromQL or LogQL query. It is governed by returned data, transformations, and field/visualization configurations.

```mermaid
flowchart LR
    A["Data source<br/>Prometheus, Loki, Tempo"] --> B["Query / Data frame<br/>Time, fields, labels, values"]
    B --> C["Transformations<br/>Reduce, Organize, Convert, Join"]
    C --> D["Field configuration<br/>Standard options, overrides"]
    D --> E{"Color rules"}
    E --> F["Color scheme<br/>By series/value"]
    E --> G["Thresholds<br/>By numeric value"]
    E --> H["Value mappings<br/>By string/enum/special"]
    F --> I["Visualization<br/>Time series, Stat, Gauge, Table..."]
    G --> I
    H --> I
```

Key distinctions:

1. **Data source/query** determines real value types, units, and labels. Color schemes do not fix data.
2. **Transformations** can rename fields, calculate new values, or convert numbers to strings. As a result, color rules may start or stop matching.
3. **Standard options** generally apply across fields, such as Unit and Color scheme.
4. **Field overrides** apply custom settings via matchers, e.g., only field `checkout` or fields matching a regex.
5. **Value mappings** change how a value is presented as text/color without changing source values.
6. **Thresholds** define value breakpoint zones; they do not automatically create Grafana Alerting rules.
7. **Visualization** determines whether color applies to lines, points, bars, text, or cell backgrounds; not every panel type supports the same Color schemes or cell displays.

Precedence among defaults, overrides, mappings, and color schemes depends on the case and version. When multiple mechanisms target one field, **verify the final rendered output** using known sample data rather than guessing from menu names.

## 4. Choosing Color Schemes and Series Palettes

In supported visualizations, the section commonly called **Standard options → Color scheme** offers single-color or multi-field/series palettes. Exact names vary across Grafana versions, visualization types, and plugins.

Common palette groups:

| Palette Group | Intent | Notes |
| --- | --- | --- |
| **Single color** | Keep one color for a field/series | Makes multiple series hard to distinguish if all share one color |
| **Classic palette / by-series palette** | Distinguish multiple series with colors from a list | Colors may depend on name/order/series count depending on mode |
| **Name-stable palette** (when supported) | Same series name tends to keep its color | Name changes after query/transform can change color; not a substitute for fixed overrides |
| **Order-based palette** (when supported) | First, second… series receive distinct colors | Adding/removing/reordering series can shift colors |
| **Value-based palette** | Color encodes magnitude/data level | Requires defining bounds and good/bad direction |
| **From thresholds** | Pulls colors from configured thresholds | Thresholds must match post-transformation units and values |

### 4.1. Identity Colors Are for Comparison, Not Status

Example Time series showing RPS by service:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment|catalog"
    }[5m]
  )
)
```

With three series, a distinct-color palette lets viewers track each curve. Whether checkout is blue or purple is not an operational fact; **requests/s values, units, and timestamps of change** are the data.

To help on-call engineers recognize curves quickly, teams can standardize:

| Series | Suggested Identity Color | Purpose |
| --- | --- | --- |
| `checkout` | Blue | Keep checkout recognizable across related panels |
| `payment` | Purple | Identify payment dependency |
| `catalog` | Teal | Identify catalog |

Colors in this table are an **illustrative internal convention**, not Grafana defaults, and do not mean blue is better than purple.

### 4.2. Why Can Automatic Colors Shift?

Suppose a dashboard initially returns `checkout, payment, catalog` in that order. After a deploy, `payment` stops emitting data so the query returns only `checkout, catalog`, or a transformation reorders fields. If a palette assigns colors **by series order**, `catalog`'s color may change.

If certain curves need consistent recognition across dashboards or shifts:

1. Keep **display names/series names stable**, including distinguishing labels.
2. Choose a name-based palette if your Grafana version supports it and stability fits.
3. For critical series, use **Field overrides** to pin colors explicitly.
4. Test adding/removing a series or changing result order.
5. Document conventions in dashboard notes instead of relying on memory.

### 4.3. Where Should Single Color Be Used?

A panel with a single RPS series or a Stat without thresholds can use **Single color** to keep the visual language clean. However, if on-call wants values to change color based on abnormality, single color can suppress threshold colors if misconfigured.

A **fixed-color curve** and a **threshold-colored curve** serve different purposes. Choose based on whether you are distinguishing **entities** or expressing **severity**.

## 5. Value-Magnitude Palettes: Sequential and Diverging

When color encodes a **continuous quantity**, choose the gradient according to scale semantics.

### 5.1. Sequential: One Direction from Low to High

A sequential palette varies shade or hue in one increasing direction. It fits quantities representing **magnitude**: error counts, request counts, latency, capacity.

However, there is no rule that "higher is always worse":

- **High error rate:** usually bad.
- **High latency:** usually bad.
- **High CPU utilization:** may warrant attention, does not by itself prove failure.
- **High cache hit rate:** usually good.
- **High throughput:** may represent healthy demand or overload depending on context.

Thus, a "green when low, red when high" gradient is only valid for quantities with a **defined alert direction**.

### 5.2. Diverging: Having a Meaningful Center Anchor

A diverging palette has two branches representing deviations on either side of an anchor—commonly **0**, a target, or a baseline. It fits:

- Percentage deviation from baseline: negative and positive.
- Time difference between two groups.
- Traffic variance from forecast.

For instance, an expression computing **RPS deviation from baseline** might return -20%, 0%, +20%. Here 0 is equilibrium, and the two sides may carry different implications.

**Caution:** If a two-pole palette lacks a documented center anchor, viewers may think both extremes are dangerous or errors. With seasonal data, a negative deviation is not necessarily worse than a positive one. Explain the question before picking opposing hues.

### 5.3. Palette Bounds and Outliers

A color scale spanning 0 to 100 distributes colors differently from one auto-scaling from 0 to 4. If a heatmap or gauge relies on **automatic current min/max**, the exact same shade of red in two screenshots may represent completely different numbers.

When **comparing panels or days**, consider fixing sensible bounds and labeling units/legends. Do not fix Max below real peaks so out-of-range data gets hidden. **Soft bounds** in visualizations that support them can keep a reference frame while still showing overshoots.

### 5.4. Heatmaps and Specialized Palettes

In a Heatmap, color usually encodes sample count/density per bin rather than a single latency value. When visualizing latency histograms, distinguish:

- **Time axis:** when measurements occurred.
- **Bucket/value axis:** latency intervals.
- **Color:** count/frequency or whichever quantity the panel is configured to encode.

A red cell in the 500 ms bucket does not automatically mean "500 ms latency is an error". It may simply be the bucket with the **highest density** on the scale. Always inspect the color legend and how the data source/transformations generate bins.

## 6. Thresholds: Assigning Colors by Meaningful Numeric Breakpoints

**Thresholds** partition a numeric domain into color levels. They are useful when operational rules exist, such as "HTTP 5xx rate above 1% needs attention; 3% and above is critical."

### 6.1. HTTP 5xx Error Ratio Example

Suppose Prometheus has counter `http_requests_total` with labels `service`, `environment`, `status`. Query returning percentage on a **0–100** scale:

```promql
100 *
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

Set unit **Percent (0–100)** and illustrative thresholds:

| Value Range | Suggested Business Label | Color |
| --- | --- | --- |
| From 0% to under 1% | Normal monitoring in lab | Green |
| From 1% to under 3% | Needs attention | Orange |
| From 3% upwards | Critical | Red |

These thresholds are **for exercises only**, not default SLOs. A system with a different error budget and scale may use completely different rules.

### 6.2. Configuring in Grafana

In a panel supporting thresholds:

1. Open the panel editor and select the field containing HTTP 5xx percent.
2. Select **Unit = Percent (0–100)** so 2.5 reads as 2.5%.
3. Locate **Thresholds** under Standard options or appropriate field config.
4. Select **Absolute mode** for fixed numeric breakpoints in query units.
5. Set the base color below the first threshold, and add breakpoints 1 and 3 with chosen colors.
6. Set **Color scheme = From thresholds** (or the visualization's threshold-coloring mode) if colors should follow thresholds.
7. Choose color display style (**value, background, gauge fill, line/points**) as supported by the panel.
8. Test with values 0.5, 1.0, 2.5, 3.0, and 4.0 using test data or available real values.

**Boundary note:** Verify actual cell/bar behavior **at the exact threshold value**; Grafana thresholds typically define step intervals starting at the breakpoint, yet never infer behavior of another plugin or overlapping mapping from menu labels alone.

### 6.3. 0–1 Fraction Values Require Different Breakpoints

If the query **does not multiply by 100**, `0.025` represents 2.5%. In that case:

| Query Returns | Unit | 1% Threshold | 3% Threshold |
| --- | --- | ---: | ---: |
| `0.025` | Percent (0.0–1.0) | `0.01` | `0.03` |
| `2.5` | Percent (0–100) | `1` | `3` |

Putting threshold 3 on a 0–1 field causes **red to never appear**, yet Grafana will not automatically detect the scale mistake. Catch this through reviews and test cases with concrete numbers.

### 6.4. Range Percentage Thresholds Are Not Source Percentages

Some visualizations/versions offer **Threshold mode = Percentage** (relative to Min/Max). This is a percentage of **position within the displayed range**, not "what percent the error ratio is."

For example, a Gauge with Min=0, Max=200 has an 80% range threshold at 160. Changing Max=500 moves that same 80% to 400. For fixed operational goals like alerting when latency exceeds 750 ms, normally choose **Absolute** instead of a dynamic range fraction, unless intentionally measuring "percent of capacity."

### 6.5. Threshold Colors Do Not Replace Alert Rules

Color schemes from thresholds only help viewers **recognize** severity. They **do not create Grafana Alerting rules**, evaluation schedules, No Data/Error policies, or notification channels. If the goal is paging on-call at 3% errors, configure and test Alerting separately.

## 7. Value Mappings: Coloring by Strings or Status Codes

When a source returns states like `"HEALTHY"`, `"DEGRADED"`, and `"DOWN"`, a **continuous gradient** makes no sense. Here, **Value mappings** are the right tool to map raw values into **display text** and, when supported by the visualization, **colors**.

Common mapping types in Grafana include:

| Type | Effect | Example |
| --- | --- | --- |
| **Value** | Matches a specific value | `"healthy"` → "Normal" |
| **Range** | Matches a numeric interval | `500–599` → "HTTP 5xx" if numeric |
| **Regex** | Matches strings via regular expression | `^timeout:.*` → "Timeout" |
| **Special** | Matches null, NaN, or special cases supported by the version | Null → "No data" |

Exact labels and "special value" options vary across Grafana versions/visualizations; inspect actual options in the editor. Never assume every data source represents missing values identically.

### 7.1. Mapping Application Status Strings

Suppose a data source returns `health_state` per an application contract:

| Source Value | Display Text | Suggested Color | Meaning |
| --- | --- | --- | --- |
| `healthy` | Normal | Green | Application checks pass |
| `degraded` | Degraded | Orange | One or more checks degraded |
| `down` | Outage | Red | Critical check failed |
| `unknown` | Unknown | Gray | Insufficient evidence |
| Null | Missing data | Neutral | No value to classify |

**Do not infer these states from Prometheus's `up` metric**. `up=1` normally means scrape succeeded, not that the application passed comprehensive checks and is "healthy".

Setup:

1. Select the exact `health_state` field.
2. In Value mappings, add **raw value → display text/color** pairs.
3. Choose a color-supporting display mode: e.g., **Colored text/background** in Table, or Stat/Status history color options.
4. Test unlisted values, differing letter casing, and nulls.
5. Document the state contract so viewers know which checks define "degraded".

### 7.2. When One State Has Multiple String Variants

Log pipelines might emit `ERROR`, `Error`, `error`, or `err`; regex mappings classify them cleanly.

**Illustrative** regex examples:

| Pattern | Values Intended to Match | Display |
| --- | --- | --- |
| `(?i)^error$` | error, Error, ERROR | Error |
| `(?i)^(warn|warning)$` | warn, WARN, warning | Warning |
| `(?i)^info$` | info, INFO | Info |
| `(?i)^(ok|healthy)$` | ok, healthy | OK |

Notes:

- `^` and `$` anchor **the entire string**, reducing false matches like `not_error` matching `error`.
- `(?i)` denotes case-insensitivity in some regex dialects; test in your version's supported regex context.
- For complex inputs, **normalizing fields at the source or via transformations** is more reliable than maintaining sprawling regex lists.
- If mappings overlap, verify the precedence rules applied by the system; avoid letting one value match two states.

### 7.3. Mapping Numeric Codes Is Still State Mapping

Some sources return codes `0/1/2` with discrete meanings:

| Value | Hypothetical Meaning | Color |
| ---: | --- | --- |
| 0 | DOWN | Red |
| 1 | HEALTHY | Green |
| 2 | DEGRADED | Orange |

**Do not use a sequential numeric palette** just because codes are numbers. Code 2 is not "twice as good as 1"; code order is an application contract, not a continuous quantity. For discrete states, map each code semantically.

In particular, if the field is Prometheus `up`, proper mappings should be:

- `0` → **Scrape failed**.
- `1` → **Scrape OK**.
- Missing data → **Unknown/No data**, never defaulting to 0 or 1.

## 8. Value Mapping for HTTP Status: Avoid Overly Simplistic Coloring

Requests returning 200, 404, or 503 mean different things. You can color-code groups, yet **one HTTP 5xx row does not prove an entire service is down**.

| HTTP Status | Group | Display Suggestion | Limit of Conclusion |
| --- | --- | --- | --- |
| 2xx | HTTP success | Green or neutral | Does not guarantee end-to-end business transaction success |
| 3xx | Redirect | Blue/neutral | Redirection may be expected behavior |
| 4xx | Client error per HTTP class | Orange or distinct color | Many 4xx responses are expected |
| 5xx | Server/proxy error | Red | Check ratio/volume; do not assume all requests fail |
| Null | No status yet | Gray/Unknown | Missing data |

Suppose a Table has numeric `status_code`. Use **Range mappings** for 200–299, 300–399, 400–499, 500–599, or create a `status_class` field at the source. If the raw field is string `"503"`, check **data type**; numeric ranges may not apply as expected without converting the field properly.

**Boundary and order warning:** Some panels offer numeric thresholds instead of range mappings. If both mappings and thresholds exist, test 399, 400, 499, 500, and null cells to ensure the final rule behaves accurately.

## 9. Assigning Colors by Field and Series Using Field Overrides

**Field overrides** select one field or group of fields to configure custom colors without changing the whole panel. They are especially critical when auto-palettes shift colors after query or label changes.

### 9.1. Common Matchers

Matcher choices depending on Grafana version include:

- **Fields with name**: matches an exact field name.
- **Fields with name matching regex**: matches fields by regex.
- **Fields returned by query**: matches fields from a query Ref ID like A or B, when supported.
- **Fields with type**: targets number/string/time types as needed.

Use the narrowest matcher that fits; overly broad regexes accidentally recolor unintended series.

### 9.2. Example: Keeping Service Colors Stable

Suppose Query A returns `checkout`, `payment`, `catalog` as series. In a Time series panel:

1. Open **Edit panel → Overrides**.
2. Add a rule matching `checkout` (or the appropriate display name/label).
3. Set **Color → Fixed color** to checkout's identity color.
4. Add separate overrides for `payment` and `catalog`.
5. Test adding a new service or hiding one series, verifying the three key colors stay fixed.
6. Reload after Save and check other dashboards sharing the convention.

If display names include dynamic labels like `checkout-prod-eu`, fixed-name matchers may miss. With regex, prevent overlap between production and staging. Normalized display names or query/field matchers can help.

### 9.3. Overrides for Unit, Thresholds, and Color Scheme

Beyond colors, an override can set **Unit, Thresholds, Decimals, Display name**, or visualization-specific options. For a panel with A=RPS and B=latency:

| Field/Query | Unit | Identity Color? | Threshold Color? |
| --- | --- | --- | --- |
| Checkout RPS | requests/s | Yes, when comparing services | Do not assume "high is bad" |
| Checkout p95 | seconds | Can use fixed color | Helpful for highlighting SLO thresholds |
| Error ratio | Percent 0–1 or 0–100 per query | Unneeded if single field | Yes, per verified ratio |

For quantities with different units, **separate panels** are usually better so viewers do not confuse dual axes or conflicting palette meanings. If forced into one panel, use field overrides to separate units/axes and document which colors denote identity vs. severity.

### 9.4. Notes on Overlapping Overrides

One field may match multiple overrides, e.g., regex `.*checkout.*` and a Query A rule. Never assume unconditionally that one rule always wins across all versions and plugins. Read the final state in the panel editor/preview or test with known values; remove redundant overlapping overrides.

## 10. Value-Based Coloring by Panel Type

The same Value mapping or threshold can be consumed differently depending on the panel. Before standardizing dashboard colors, verify **whether the visualization actually consumes that color configuration**.

| Visualization | Common Color Purpose | Pitfall to Avoid |
| --- | --- | --- |
| **Time series** | Line/point colors per series; optional threshold display | Thinking line color change equals whole service status |
| **Stat** | Text/background color of reduced value | Not knowing whether reduction is Last, Mean, or Max |
| **Gauge / Bar gauge** | Fill color and threshold bands | Picking wrong Min/Max or percent scale |
| **Table** | Colored text, colored background, badges/compatible cell types | Setting mappings while cell type renders plain text |
| **Status history** | Color of status samples at each timestamp | Assuming two adjacent cells prove continuous state |
| **State timeline** | Color of state intervals | Inferring exact duration from discrete input samples |
| **Heatmap** | Color representing cell value/density | Misreading density color as latency or severity |
| **Logs/Trace views** | Color by severity, duration, span, or theme per UI | Assuming identical customization options as Table/Stat |

### 10.1. Stat: Color of Which Reduction?

Suppose p95 latency has points over one hour: `0.3`, `1.2`, `0.4` seconds. With a red threshold starting at `1.0 s`:

- **Calculate = Last not null:** Stat shows `0.4 s` → probably not red.
- **Calculate = Max:** Stat shows `1.2 s` → red.

The two results do not contradict each other. They answer different questions: *most recent* vs. *peak observed in window*. Titles should state **"Current p95"** or **"Peak p95 — 1h"** accordingly; do not let red/green tell a misleading story.

### 10.2. Table: Mappings Alone Do Nothing If Cells Do Not Render Color

If `health_state` maps `"down"` to "Outage" in red, yet the Table renders plain text, viewers see words without **background/text colors**.

Procedure:

1. Select the exact field in **Overrides**.
2. Configure Value mappings.
3. Set **Cell type = Colored text** or **Colored background** if supported by your version.
4. Test at least `healthy`, `degraded`, `down`, and an unknown value.
5. Verify raw values remain accessible via Explore/Inspect.

### 10.3. Status History: Colors Must Match Source States

For metric `up`:

```promql
up{job="checkout", environment="prod"}
```

Cells 0/1 should map to **Scrape failed/Scrape OK**. Inverting the map makes a neat-looking panel with false operational messaging. Furthermore, `No data` or a missing target is not automatically 0. If no series exists, "null → Unknown" does not always synthesize an "Unknown" row—you may need an expected-target inventory query by design.

### 10.4. Gauge: Absolute Thresholds and Axis Must Align

Suppose a Gauge tracks CPU fraction `0.75`. Select Percent (0.0–1.0) and Min=0, Max=1 if the query uses 0–1. Setting a threshold at `80` will fail to trigger at the intended 80%. The right breakpoint is `0.8`, or convert data consistently to 0–100.

## 11. Missing Data, Stale Values, and Unknown States

An observability setup must distinguish at least four situations:

| Situation | Meaning | Coloring Approach to Consider |
| --- | --- | --- |
| **Valid 0 value** | Measured and equal to 0 | Per metric definition; may be good or bad |
| **Null in field** | Data structure exists, value missing at that cell | Unknown / no data |
| **No data / empty series** | Query returned no matching series/field | No data message; never color green automatically |
| **Stale last value** | Number exists, telemetry stopped updating | Flag stale via freshness metric or separate panel |

### 11.1. Never Map Missing to Healthy

Suppose an application has states:

```text
healthy  -> green
degraded -> orange
down     -> red
unknown  -> gray
```

This mapping is valid **only when `unknown` genuinely represents indeterminacy**. If a data source query fails with 403 or timeout, the visualization may not even receive a field to map. Track and handle **query errors** separately rather than hiding them with colors.

### 11.2. Last Not Null Can Preserve Old Colors

If a Stat using `Last not null` pulls a `healthy` sample from 30 minutes ago while the source stopped sending data, the panel stays green. That differs from "healthy right now".

Add a **freshness metric** or collection-status panel. In Prometheus, `up` tracks target scrape status at evaluations, though it does not cover every case where a target vanishes from service discovery. Account for expected data, labels, and target management.

### 11.3. Never Infer Out-of-Range Values from Color

An error ratio query may return NaN/Inf on a 0 denominator, or exceed 100% if numerator/denominator definitions mismatch. Never force Gauge Max=100 so viewers assume data was validated. Fix the query, denominator, and invalid-value handling first.

## 12. Colors for Prometheus Metrics: Three Illustrative Scenarios

### 12.1. RPS by Service — Series Colors

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Goal: distinguish services. Use a series palette or overrides for key services. **Do not assume** the highest-RPS line is dangerous and must be red.

`$__rate_interval` helps Grafana choose rate windows in supported Prometheus setups; it does not replace understanding time range and step. When queries return multiple series with shifting labels, verify color matchers still apply.

### 12.2. HTTP 5xx (%) — Threshold Colors

```promql
100 *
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

Goal: evaluate error severity. Choose Unit Percent (0–100) and practice thresholds `1` and `3`. Red means the **error ratio reached/exceeded the configured threshold zone**, not a diagnosis of root cause.

Without traffic or 5xx series, the query may lack results. Never default `No data` to green without verification.

### 12.3. p95 Latency — Colors by Actual Duration

With a classic histogram from an illustrative metric:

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

The source returns **seconds**. Illustrative thresholds are `0.5 s` (attention) and `1.0 s` (critical), configured in matching units.

If changing the query to `1000 * histogram_quantile(...)` for milliseconds, update thresholds accordingly to **500 and 1,000 ms**. Changing display Unit does not fix query/threshold settings.

## 13. String Colors from Loki: Severity, Message, and Field Formatting

Loki can store JSON logs with a `level` field:

```json
{
  "timestamp": "2026-12-08T07:05:42.100Z",
  "service": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

This is a **hypothetical log** for design learning, not a real event.

### 13.1. Filtering and Parsing in Explore

Example LogQL:

```logql
{service="checkout", environment="prod"}
  | json
  | level=~"(?i)error|warn|warning|info"
```

This query illustrates JSON parsing followed by filtering on `level`. In real environments, verify LogQL version, log structure, and field names. Any `debug`, `fatal`, or empty level logs are excluded by the filter above; never conclude such logs do not exist without checking the unfiltered selector.

### 13.2. Table Display by Severity

In a Table panel:

1. Extract `time`, `service`, `level`, `message`, `trace_id` if supported by pipeline and plugin.
2. Keep `level` as string and configure Value mappings (Value or Regex).
3. Suggested colors: `error` red, `warn` orange, `info` blue/neutral, `debug` gray.
4. Apply Colored text/Colored background to the target field only.
5. For long log messages, use wrap/text view/Explore; avoid turning entire rows solid red and hurting readability.
6. If `trace_id` is real, add a Tempo data link using the **full raw ID** and verify permissions.

**Do not equate `level=error` log counts with HTTP 5xx requests.** One request can emit many logs, and an "error" log might reflect a handled secondary error. A red log row does not quantify user impact.

### 13.3. Logs Visualization vs. Table Rules

Grafana Logs/Explore has built-in severity rendering that varies by version/source; it does not necessarily apply full Table Value mappings. When building a custom status table, verify **actual cell types and field options** instead of assuming mappings behave identically across log views.

## 14. Color Across the Metrics → Logs → Traces Flow

Color is an **investigation hint**, while evidence must be queried from the right sources. Example:

```mermaid
flowchart LR
  A["Stat: HTTP 5xx = 3.5%<br/>Red from threshold"] --> B["Explore Prometheus<br/>Exact time range and labels"]
  B --> C["Loki: level=error logs<br/>Red from value mapping"]
  C --> D["Tempo: trace_id<br/>Inspect spans and duration"]
  D --> E["Incident notes<br/>Observations and hypotheses"]
```

Two red indicators do not necessarily share a single cause:

- A Stat is red from **error ratio over a request set**.
- A log row is red from **application/pipeline-assigned severity**.
- A Tempo span error flag comes from **span status or tracing metadata**.
- A red Time series line may simply be **the series identity color**.

When clicking from a panel to Explore or Tempo, preserve **service, environment, timestamp/time range, and trace ID**. Panel time shifts or timezones can open the wrong window if only the global time picker is passed.

If someone concludes "all three are red so payment is the root cause", they are mistaking visual correlation for causal proof. Verify traces, frequencies, and source conditions.

## 15. Accessibility and Cross-Dashboard Palette Standardization

A good color scheme works beyond the dashboard author's own laptop screen.

### 15.1. Do Not Rely on Color Alone to Convey Status

If two alert levels differ only by red vs. green, viewers with color-vision deficiency or grayscale printouts may miss the distinction. Always include:

- **Display text:** "Scrape OK", "Scrape failed", "Unknown".
- **Numeric values:** error rate 3.5%, latency 1.2 s.
- **Legend or tooltip:** clarifying color semantics.
- **Threshold/reference lines:** on numeric charts where helpful.
- **Markers or icons** if supported and helpful.
- **Contrast:** text on dark/light fills must remain legible in both light and dark themes.

A dark red background with slightly lighter red text does not help on-call read fast. Test colors under the actual themes and displays your team uses.

### 15.2. Maintain Consistent Team Conventions

Create a team convention table:

| Meaning | Recommended Color Usage | Must Not Be Read As |
| --- | --- | --- |
| Verified HEALTHY/OK | Green + label | Any green value automatically means "OK" |
| DEGRADED/WARNING | Orange + label | Every mid-range value is a warning |
| Verified DOWN/CRITICAL | Red + label | Any red series line is an error |
| UNKNOWN/NO DATA | Gray/neutral + label | Unknown equals DOWN |
| Service identity | Distinct palette, no good/bad meaning | Blue checkout means safe |

Pick stable identity colors via overrides for key services; avoid manually assigning fixed colors to thousands of ephemeral instances differing by one character.

### 15.3. Standardize Rules by **Semantics**, Not Hex Codes

Using identical red when one panel sets its threshold at **1% errors** and another at **10% errors** leads readers to assume equal severity. When standardizing, publish:

- Quantity name and unit.
- Calculation window: 5m, 1h, current, peak…
- Source SLO/policy behind thresholds.
- Null/No data/stale handling.
- Filter scope: service, environment, route.
- Whether color represents series identity or severity level.

This prevents "pretty dashboards where on-call engineers reach conflicting conclusions".

## 16. Practice A: Building an Error-Ratio Stat with Unit-Matched Thresholds

**Goal:** from a real metric, build a Stat colored by 1% and 3% thresholds and verify with known numbers.

**Environment Assumptions:** Grafana has a Prometheus data source and counter `http_requests_total` with labels `service`, `environment`, `status`. If the lab lacks this metric or label, substitute an actual metric found in Explore; never fabricate results.

### Step 1 — Verify Query and Unit

Open Explore → Prometheus production → choose a range with data. Run the 5xx percent query from Section 12.2. Verify:

- Does the query return a valid series?
- Do numerator and denominator share identical service/environment scope?
- Does the denominator have traffic?
- Does it return 0–100 or 0–1?
- Are there missing data or NaNs?

### Step 2 — Create the Stat Panel

Create a Stat panel using the same query. Set title **Checkout — HTTP 5xx (%)**, unit **Percent (0–100)**. For a range query, pick a meaningful calculation—e.g., **Last not null** for recent or **Max** for peak—and **state the choice** in the title/description.

If needing an exact point-in-time value, an Instant query may fit. Never take the Mean of per-group ratios with unequal traffic and call it the system-wide ratio.

### Step 3 — Configure Colors

Select Absolute thresholds:

| Breakpoint | Color | Target Label |
| --- | --- | --- |
| Base / under 1 | Green | Normal per lab convention |
| From 1 | Orange | Warning |
| From 3 | Red | Critical |

Under Standard options/Color scheme, choose **From thresholds** (or Stat's threshold coloring mode) and apply to value/background as needed.

### Step 4 — Test with Boundary Values

Use test data or verified lab outputs to verify each case:

| Raw Percent | Expected Color | Note |
| ---: | --- | --- |
| 0.0 | Green | When actually measured with valid denominator |
| 0.9 | Green | Under 1 |
| 1.0 | Orange | Exact breakpoint 1; verify panel behavior |
| 2.9 | Orange | Under 3 |
| 3.0 | Red | Exact breakpoint 3 |
| 4.0 | Red | Above 3 |
| null/NaN/No data | Inconclusive | Do not display "OK" via fallback |

If real data does not span all breakpoints, test with **authorized lab simulation data** and mark it explicitly as simulation; never report simulated numbers as real measurements.

### Step 5 — Verify After Save

Save, reload, and verify unit/thresholds/Color scheme persist. If the dashboard is provisioned, update the source file per team workflow. Also test Viewer permissions and time ranges in Explore.

**Passing Criterion:** learners explain why 0.025 with Percent 0–1 and 2.5 with Percent 0–100 both mean 2.5%, yet require different threshold numbers.

## 17. Practice B: String Coloring in Table and Series Colors

**Goal:** design two panels with two distinct coloring modes that do not contradict each other.

### Step 1 — Create Status Table

From a lab source with `service` and `health_state`, or Loki JSON with `level`, display fields as columns. Using illustrative data:

| service | health_state | description |
| --- | --- | --- |
| checkout | degraded | Some transactions timing out |
| payment | down | Dependency check failing |
| catalog | healthy | Checks passing |
| inventory | unknown | Insufficient data |

This is an **illustrative** table, not a prebuilt live query.

### Step 2 — Create Value Mappings

For `health_state`:

- Value `healthy` → Normal, green.
- Value `degraded` → Degraded, orange.
- Value `down` → Outage, red.
- Value `unknown` → Unknown, gray.
- Special null (if supported) → Missing data, neutral.

Set Table cell type to **Colored text** or **Colored background**. Ensure `description` is not colored if only status should stand out.

### Step 3 — Test Case Variants

Test `HEALTHY`, `Healthy`, `healthy` if lab data permits. If exact mapping misses case variants, use one of two strategies:

1. Normalize strings at the source/query/transformation, or
2. Use tested regex mappings such as `(?i)^healthy$`.

Never write a loose regex that accidentally matches `unhealthy` as `healthy`.

### Step 4 — Create Traffic-by-Service Time Series

Use the PromQL from Section 4.1 or real RPS metrics, picking a series palette. Add overrides pinning stable identity colors for checkout and payment. Change series order/limits and check whether names and colors shift unexpectedly.

### Step 5 — Explain the Difference

In your notes, explain:

- In the **Table**, red on `payment=down` means **a source-defined status**.
- In the **Time series**, purple on `payment RPS` only means **the payment series**.
- Never infer whether payment is healthy or failing from the RPS line color.
- On query errors/No data, never force either panel to green.

### Step 6 — Verify Logs/Tempo Drilldown

If the Table comes from logs with `trace_id`, configure a Tempo data link verifying **full ID**, permissions, and target service/time range. If no traces or Tempo exist, mark N/A; never use severity color as false proof that traces exist.

### Step 7 — Save and Hand Off

Document color conventions, mappings, thresholds, data source, dashboard UID, and ownership. Across multiple dashboards in the same module, ensure key service colors stay aligned; if auto-palettes cannot guarantee it, use explicit overrides.

**Passing Criterion:** the Table classifies string states semantically, Time series differentiates services stably, and the learner explains **why the two coloring modes do not share the same meaning**.

## 18. Practice C: Testing Missing Data and Conflicting Configurations

This verification is essential before putting color rules onto an on-call dashboard.

### 18.1. Test Cases

| Case | Data | Correct Interpretation |
| --- | --- | --- |
| **C1** | `up=1` | Scrape OK; does not prove whole app is healthy |
| **C2** | `up=0` | Scrape failed |
| **C3** | Query returns no series | No data/Unknown; never auto-green |
| **C4** | `health_state="DOWN"` | Matches normalized mapping/regex if source contract defines it |
| **C5** | `health_state="unexpected"` | Displays unclassified state; never coerced to healthy |
| **C6** | Error ratio `0.025` with unit Percent 0–100 | Catches 100x scale mismatch |
| **C7** | Multiple series under one regex matcher | Checks whether override misapplies |
| **C8** | Plugin/panel lacks Colored background | Alternative presentation or appropriate visualization chosen |
| **C9** | Stale Last not null | Do not conclude current value |
| **C10** | Red threshold set in ms while query returns seconds | Align both threshold and query to the same scale |

### 18.2. Verification Steps

1. Use Explore or Panel inspect to obtain **raw values** and timestamps.
2. Record data source/labels and unit before reading colors.
3. Cross-check labels/thresholds against raw values.
4. Switch themes or displays if available to evaluate contrast.
5. Test data source errors, nulls, and a disappearing series.
6. Reload the dashboard to verify edits saved and were not overwritten by provisioning.

Never break production just to test colors. Use approved test/mock data or historical windows with matching events.

## 19. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Checkout changes color when a new service is added | Positional/order-based palette | Use overrides by stable name/regex |
| Stat 5xx = 2.5% stays green despite 1% warning | Color scheme not using thresholds, or wrong unit | Verify From thresholds, Unit, and breakpoints |
| Error ratio 0.025 reads as 0.025% | Unit Percent 0–100 on 0–1 field | Use Percent 0–1 or multiply by 100 consistently |
| All HTTP 4xx and 5xx turn red | Overly broad rule or single threshold | Separate 4xx/5xx groups semantically |
| String `DOWN` misses mapping `down` | Exact mapping is case-sensitive | Normalize strings or use anchored regex |
| Regex mapping for `error` matches `not_error` | Missing anchors | Use `^error$` or stricter rules |
| Value mapping has colors but Table renders plain text | Cell type ignores mapping colors | Select Colored text/background if supported |
| Null renders green like healthy | Wrong Special mapping or No value fallback | Separate Unknown; inspect data frame |
| No series; panel completely blank | No field for Value mapping to process | Check selector, permissions, retention/source |
| Stat stays green despite huge past error spike | Calculate = Last when Max was intended | Align panel title and reduction mode |
| Red Heatmap cell misread as "error" | Color encodes density, not SLA threshold | Read color legend and binning math |
| Series has color but tooltip lacks service | Labels aggregated away or hidden by display name | Preserve identifying labels/field names |
| Override stops working after metric rename | Matcher targets old field name | Inspect post-transformation data frame |
| Two overrides recolor the same field | Overlapping matchers | Narrow or deduplicate rules; test render |
| Panel looks bad on light vs. dark theme | Poor contrast or unsuitable palette | Test themes and add text/labels |
| Clicking red cell opens Loki at wrong time | Data link drops effective time range | Verify From/To on target page |
| Dashboard reverts colors after redeploy | Provisioning overwrote UI-only edit | Update provisioned source and reload |
| Viewer sees No data while editor sees numbers | Different datasource/tenant permissions or variables | Check permissions, source, labels, time range |

## 20. Pre-Release Checklist for Color Rules

1. **Purpose:** does color distinguish series, status codes, or numeric severity?
2. **Source:** are field string/number types right and labels intact?
3. **Meaning:** are "healthy/degraded/down" rules or SLO thresholds backed by definitions?
4. **Unit:** do 0–1 vs. 0–100, seconds vs. milliseconds, and bytes vs. bits align?
5. **Thresholds:** Absolute or Range Percentage? Exact boundary behavior verified?
6. **Value mappings:** are values, ranges, regexes, and special values handled properly?
7. **Fallback:** how does an unexpected/unknown state render? Never green without cause?
8. **Missing data:** are null, No data, query errors, and stale samples distinguished?
9. **Visualization:** does the panel/cell type actually apply the chosen colors?
10. **Overrides:** do matchers select exact fields without relying on unstable series order?
11. **Accessibility:** are text/legends/values and contrast clear beyond color alone?
12. **Resolution:** do step/time range and reduction alter the value driving color?
13. **Consistency:** do shared quantities follow the same color rules across dashboards?
14. **Drilldown:** do links preserve service/environment/time/trace ID?
15. **Security:** no secrets in data links; viewers cannot bypass permissions?
16. **Maintainability:** saved/provisioned with clear ownership?
17. **Testing:** verified with boundary values, unmatched inputs, and nulls before acceptance?

## 21. Self-Check Questions

**Question 1.** A Time series line is red from a fixed palette. Can you conclude the service is failing?

*Answer:* No. Color may simply identify the series. Inspect the metric, unit, thresholds, and error evidence.

**Question 2.** A query returns error ratio `0.025`. For warning at 1% and critical at 3%, what thresholds should you enter on a 0–1 scale?

*Answer:* 0.01 and 0.03, paired with the 0–1 percent unit.

**Question 3.** A source returns `"degraded"`, `"healthy"`, and `"down"`. Should you use a linear palette or Value mappings?

*Answer:* String/enum Value mappings to preserve the semantics of each state. A linear palette implies no meaningful ordering for these three strings.

**Question 4.** Why can changing series order change line colors on a chart?

*Answer:* Some palettes assign colors sequentially by position. For stability, use a name-based palette when supported or explicit field/series overrides.

**Question 5.** Should `No data` be mapped to green HEALTHY so on-call does not worry?

*Answer:* No. Missing data is not evidence of normal state. Display Unknown/No data and investigate the cause.

**Question 6.** On a Gauge with Min=0, Max=200, what numeric value corresponds to an 80% range threshold?

*Answer:* 160. That is 80% of the axis span, not "80% error rate".

**Question 7.** In a latency Stat panel, why do Last and Max produce different colors even with identical thresholds?

*Answer:* Reduction produces different values, and color follows the displayed value. Last gives the most recent value, while Max gives the peak in the window.

**Question 8.** If both a Loki log cell and an error-rate Stat are red, is that enough to conclude the same root cause?

*Answer:* No. Log level and error ratio have different sources, scopes, and semantics. Verify with timestamps, labels, trace IDs, and additional checks.

## 22. Summary

In Grafana, **choosing color palettes and coloring rules** starts from data semantics. Series palettes distinguish entities. **Thresholds** turn numeric magnitudes into visual signals when units and breakpoints are well defined. **Value mappings** turn strings, enums, status codes, or special values into labels and colors. **Field overrides** target those rules to the right fields and stabilize colors across series.

A trustworthy observability dashboard separates **identity colors** from **severity colors**, never treats `0` as `No data`, never hides stale samples behind green, and never treats log coloring as root-cause proof. Across Prometheus, Loki, and Tempo, colors only guide attention; **queries, timestamps, labels, and signal links** provide verification. Documenting threshold definitions, testing edge cases, checking accessibility, and provisioning configurations keep dashboards accurate across upgrades and shift handoffs.
