# Choosing High-Contrast Colors Without Relying Only on Red or Green

Imagine a Grafana dashboard for the checkout service projected in an incident room. The top row displays one **green** tile and one **red** tile with no text: the two tiles differ, yet the on-call engineer does not know which tile represents error ratio and which represents datasource health. One teammate has trouble distinguishing red–green; another views the dashboard on a tablet with a dim screen. Without labels and sufficient contrast, the most vital information becomes the hardest to read.

**Color must support understanding data, never serve as the sole way to understand data.** A dashboard can look attractive and still be unusable. This lesson equips you to choose high-contrast palettes, apply color consistently by semantics, and always transmit key signals through **at least one color-independent channel**, such as text, numbers, symbols, line styles, position, or sorting order.

This lesson belongs to the **Interface Design** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module scope covers designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate system incidents. The material below focuses on readability, contrast, and responsible color use in these interfaces.

After this lesson, you can:

- Distinguish **text/background contrast**, **graphical object contrast**, and **inter-series discrimination**.
- Explain WCAG reference thresholds: 4.5:1 for normal text; 3:1 for large text; 3:1 for essential non-text information.
- Design **Healthy / Warning / Critical / No traffic / No data** states with text or symbols, rather than relying only on green/red.
- Choose colors appropriate for categorical, sequential, diverging, and semantic data.
- Configure Grafana Stat, Time series, Table, Bar gauge, Gauge, Heatmap, State timeline, and investigation links for legibility.
- Test dashboards across dark/light themes, grayscale mode, color vision deficiency simulations, and small screens.
- Separate observation failures (No data, stale) from true zero values when coloring service status.
- Practice auditing and fixing a checkout dashboard against observable acceptance criteria.

## 1. Color Is an Encoding Channel, Not the Data

### 1.1. What Does the Viewer Actually Need to Know?

Before picking colors, write down the message the chart needs to communicate:

| Information | What the Viewer Needs to Know | Color-Independent Channel |
| --- | --- | --- |
| Service status | Healthy, degraded, critical, or missing data | Status text and SLI value |
| Error ratio | How many errors and when they spiked | % value, timeline, threshold label |
| Latency | How p50/p95/p99 compare | Named legend, line style, and tooltip |
| Data source | Fresh data or missing | No data label, Last updated, scrape check |
| Distribution | Low/high density zones | Axes, numeric scale, legend, tooltip |
| Logs | Which lines have Error/Warning level | Level name, timestamp, message |
| Traces | Which span is slow/failing and parent–child tree | Duration, span name, status, tree indentation |

Color can help the eye scan faster, yet viewers must be able to answer all of the above **with all color removed**.

### 1.2. Three Color Roles to Keep Separate

In Grafana dashboards, color typically plays one of three roles:

1. **Categorical color:** distinguishes series such as checkout, inventory, and payment. These colors carry no better/worse ranking.
2. **Quantitative color (sequential/diverging):** represents intensity or deviation of a quantity such as a latency heatmap, saturation, or variance around a baseline.
3. **Semantic status color:** tied to operational meaning such as normal, warning, critical, or unknown.

Do not mix these three roles arbitrarily. If the checkout line is always blue on dashboard A yet switches to red on dashboard B solely because of an auto palette, on-call staff have to relearn its meaning. If red on a traffic chart means “an arbitrary service” while next to it red means “critical failure”, provide crystal-clear labels to avoid confusion.

### 1.3. Quick Check Rule: Does It Still Make Sense Without Color?

For each panel, imagine it printed in black-and-white or shared in a compressed screenshot:

- Are series still identifiable by name or line style?
- Can errors and latency still be read as numbers?
- Does a critical panel display the text **CRITICAL**?
- Can viewers distinguish **0% error** from **No data**?
- Do tooltips, legends, and tables state service/route/time range context?

If the answer is “no”, add labels, numbers, symbols, line patterns, or layout structure before tweaking another color.

## 2. Understanding Contrast and WCAG Reference Thresholds

### 2.1. Contrast Is a Relationship Between Foreground and Background

No single color inherently has “high contrast”. Contrast depends on the **color pair**: text and background, chart line and plot area, border or focus state and surrounding colors.

For example, light gray text can be very readable on black yet illegible on white. A bright yellow line can stand out on dark theme yet vanish on light theme.

Using WCAG's relative-luminance contrast formula:

\[
\mathrm{ContrastRatio}=\frac{L_{\mathrm{lighter}}+0.05}{L_{\mathrm{darker}}+0.05}
\]

Where \(L\) is relative luminance from 0 (black) to 1 (white); the ratio ranges from **1:1** (no contrast) to **21:1** (black vs. white). Luminance is not a simple average of RGB channels; sRGB components must be linearized first.

### 2.2. Useful Reference Thresholds

| Element | Commonly Applied WCAG AA Target | Grafana Example |
| --- | ---: | --- |
| Normal text | At least **4.5:1** | Panel title, text, legend, value |
| Large text | At least **3:1** | Large Stat value, qualifying large headings |
| Essential non-text information | At least **3:1** against appropriate adjacent colors | Informative chart lines, status icons, recognizable control boundaries |
| Normal text at AAA level (enhanced reference) | **7:1** | Areas requiring extra legibility |

Under WCAG, “large text” corresponds to approximately **18 pt regular** or **14 pt bold**; not just any bolded text qualifies for the 3:1 threshold. Certain exceptions exist within WCAG criteria; treat these as practical design benchmarks, not a claim that hitting these numbers alone makes an entire dashboard WCAG compliant.

**Verifiable example:** black text `#000000` on white background `#FFFFFF` has a ratio of **21:1**. Gray text `#777777` on white has a ratio of approximately **4.48:1**, close to yet **below** the 4.5:1 target for normal text. Changing background or font size alters the evaluation requirement.

### 2.3. A Chart Can Pass Text Contrast and Still Be Hard to Read

A dashboard may have high-contrast white labels while pale yellow series lines nearly disappear on a white plot area. Conversely, a status bar may have vivid color while **text inside the bar** lacks contrast against the bar's own fill.

Check separately:

1. **Text–background:** metric names, numbers, legends, tooltips, value mappings.
2. **Graphical object–adjacent color:** series lines, threshold lines, cell boundaries, status indicators.
3. **Series–series discrimination:** are different lines easy to tell apart, even when each contrasts against the background?
4. **Focus/interaction:** when navigating by keyboard or hovering, are focus/selection states noticeable?

Two colors exceeding 3:1 against the background do not guarantee they are distinguishable from each other by every viewer. That is why non-color encoding is needed alongside color.

### 2.4. Thin Lines, Transparent Fills, and Small Fonts Reduce Legibility

Theoretical color ratios can be high while 1 px lines, low opacity, anti-aliasing, and screen glare still make data hard to see. When designing:

- Increase line width on important series instead of merely boosting saturation.
- Avoid heavy gridlines competing with data; yet keep needed axes and thresholds visible.
- Do not place small text over gradients or shifting colored cell backgrounds without checking contrast.
- Avoid very low opacity on key series or critical annotations.
- Test both dark and light themes; never view only the theme you built the dashboard in.

### 2.5. Measure Contrast on Rendered Colors

Do not look solely at HEX values in configuration. Actual rendered colors depend on theme, opacity, background, hover, panel transparency, and browser rendering.

Reliable measurement workflow:

1. Sample foreground and background of the **actual rendered state** using a color picker/contrast checker.
2. Compute the contrast ratio and compare against the relevant threshold.
3. Remeasure when thresholds change colors, when tooltips open, when a panel is selected, and when switching themes.
4. Test at typical screen sizes and zoom levels.
5. Record findings per specific pair, e.g., “Warning Stat text on dark theme”, not simply “palette passes”.

Never assume a palette marketed as “colorblind safe” also achieves text contrast on every background.

## 3. Why Never Rely Only on Red and Green?

### 3.1. Red–Green Is Not a Universal Signal

Variations in color vision, particularly along the red–green axis, can make two states that seem “obvious” to the designer look nearly identical. Ambient lighting, monitor quality, age, visual impairments, or screenshots also degrade color differences.

A dashboard showing only two colored dots:

```text
● checkout     ● inventory
```

cannot tell you which dot is Healthy and which is Critical once color is stripped. Even viewers with full color vision still have to look up a legend elsewhere.

### 3.2. Convey the Same State Through Multiple Channels

Instead of a tile that merely changes color, design:

| State | Text Label | Supporting Symbol | Operational Meaning |
| --- | --- | --- | --- |
| Healthy | **OK** | ✓ | Valid data exists and criteria are confirmed met |
| Warning | **WARNING** | ! | A metric breached a warning threshold |
| Critical | **CRITICAL** | ✕ | Severe indicator per published policy |
| No traffic | **NO TRAFFIC** | – | Virtually no valid requests in window |
| No data | **NO DATA** | ? | Insufficient reliable data to evaluate |

Symbols are **supplementary**, never a replacement for labels. These state meanings are examples; actual logic must derive from each service's SLI/SLO, telemetry freshness, and policy.

### 3.3. Redundant Encoding in Charts

For two Time series “p95 latency” and “SLO threshold”:

- Use **different colors** where helpful.
- Use a **solid line** for data and a **dashed/dotted line** for the target line.
- Label `p95 latency` and `SLO 300 ms` in the legend or annotation.
- Configure tooltips to show values with units.
- If needed, add a Stat showing p95 value and state `ABOVE TARGET`.

Someone unable to distinguish line colors can still read the line style, name, and number.

### 3.4. Color Cannot Replace Position or Ordering

In a Table, sorting errors descending brings high-impact rows to the top. In a Time series, marking the incident window and showing full legend names anchors attention. In a Bar gauge, bar lengths alongside numbers and service names communicate magnitude. All of these convey priority and severity even without color.

### 3.5. Do Not Use Standalone Symbols to “Replace Color”

A bare ✕ icon without text can confuse readers unfamiliar with the convention or assistive technologies. Emojis can also render differently across operating systems. Pair symbols with **explicit text labels** and business meaning: “CRITICAL — 5xx 4.8%, above 2% threshold”.

## 4. Choosing Palettes Appropriate to Data Types

### 4.1. Categorical Palettes

When comparing unordered services or multiple series, choose colors distinct from each other and from the background. An illustrative starting set:

| Series | Example Color | Required Label |
| --- | --- | --- |
| Checkout | Blue `#0072B2` | `checkout` |
| Inventory | Orange `#E69F00` | `inventory` |
| Payment | Reddish purple `#CC79A7` | `payment` |
| Gateway | Bluish green `#009E73` | `gateway` |

These are illustrative colors commonly used to distinguish categories, **not a guarantee of 3:1 contrast on every theme**, nor a substitute for labels. If any color lacks contrast against the live background, adjust lightness or replace it. Keep series count low per panel; move larger lists to Tables or drilldowns.

### 4.2. Sequential Palettes

Sequential colors encode ordered values from low to high, such as duration, request counts, or histogram density. Sequential ramps should vary clearly in lightness, paired with a legend and numeric scale; avoid “rainbow” gradients that make continuous increases look like disconnected categories.

Latency Heatmap example:

```text
Request density (events/s) increasing:
low   →   medium   →   high
lighter               darker

Vertical axis: latency bucket (ms)
Horizontal axis: timestamp
Tooltip: bucket + time + count/rate
```

Important: in typical Heatmaps, color encodes **observation count/density in a bucket**, while latency is encoded by **vertical axis position**. Never say “redder cells mean slower latency” when color actually encodes count.

### 4.3. Diverging Palettes

Diverging palettes fit data with a meaningful midpoint, such as deviation from a baseline or above/below an SLO. Both ends must differ clearly in direction or hue, and also require:

- Explicit midpoint label (`0`, `baseline`, or `target`).
- Axis/legend with negative, positive, and unit labels.
- Magnitude readable via position or lightness, not hue alone.
- Tooltip showing exact values.

Never assume green is good and red is bad if the metric has inverse semantics—for instance, lower latency is good while higher throughput may be neutral.

### 4.4. Semantic Palettes

For operational states, prioritize **unified definitions** over rigid color choices:

| State | Usable Color | Required Accompanying Display |
| --- | --- | --- |
| Healthy | Bluish green or neutral | `OK`, value/unit, calculation window |
| Warning | Orange or deep amber | `WARNING`, amount over threshold |
| Critical | Dark red or high-contrast magenta | `CRITICAL`, symptom and threshold |
| No traffic | High-contrast gray | `NO TRAFFIC`, request rate |
| No data | Distinct neutral background | `NO DATA`, source and last update time |

Suggested colors represent **roles** that must be measured against each theme. Never assume “Critical must be red” or “Healthy must be green”; status color must never be the sole information channel.

### 4.5. Keep Palettes Consistent Across Dashboards

If checkout is always blue in service comparisons, keep it blue from overview dashboards to dependency dashboards. If Error uses a consistent emphasis style, keep that style across Stat, Table, and annotations. However, a series colored red categorically must not mislead viewers into thinking it is failing: include series names and separate semantic palettes from categorical palettes.

## 5. Contrast Must Be Verified per Theme

### 5.1. Dark Theme and Light Theme Have Different Backgrounds

Grafana allows users to view dashboards in light or dark themes via interface preferences. A deep blue line may vanish on dark theme, while bright yellow may fade into a light theme plot background. Never approve a palette from a screenshot of one theme alone.

A per-theme verification table:

| Component | Dark Theme | Light Theme |
| --- | --- | --- |
| Title/legend text | Measure on dark panel background | Measure on light panel background |
| Primary lines | Clear on dark plot area | Clear on light plot area |
| Threshold lines | Line style and label legible | Line style and label legible |
| Colored Stat tiles | Text does not sink into background | Text does not sink into background |
| Tooltips and dropdowns | Both text and focus readable | Both text and focus readable |
| No data / warning | Distinct text and sufficient contrast | Distinct text and sufficient contrast |

### 5.2. Do Not Flood Panels with Solid Color Just to Show State

Stat color mode can color either the **value** or the **background**. Saturated backgrounds attract immediate attention, yet applying them broadly fatigues on-call engineers trying to spot truly critical panels; colored backgrounds also easily break text and icon contrast.

Best practices:

- Prefer labeled text, large numbers, and neutral backgrounds on dense overviews.
- Reserve full background color for select high-priority alert states.
- Test both normal threshold colors and warning/critical states.
- When coloring backgrounds, select text color specifically for **that background**, rather than assuming white or black text always works.

### 5.3. Distinguish Line Color, Fill Area, and Opacity

Time series panels support line styles, fill opacity, gradients, or overrides depending on Grafana version. When filling under curves, do not let fill opacity hide other series or obscure threshold lines. On stacked charts, layered fills can become confusing: legends, tooltips, and series ordering must stay clear without color.

### 5.4. Do Not Treat Hex Codes as a Contrast Guarantee

HEX codes in this lesson illustrate concepts only. A color that passes contrast on `#FFFFFF` may fail on a differently shaded Table cell. When configuring Grafana colors, measure **the final rendered colors after opacity and theme tokens**. If an override changes colors dynamically by metric value, measure every possible state, not just the default state.

## 6. Implementing in Grafana: Field Options, Thresholds, and Value Mappings

### 6.1. Start from Data Before Picking Colors

In an editable dashboard:

1. Open the panel to adjust and select **Edit**.
2. Inspect **Query** and output data. Verify field name, type, unit, labels, and time range.
3. Choose a visualization matching the question: Stat, Time series, Table, Gauge, or another type.
4. Under **Standard options**, set Unit, Decimals, Min/Max, and Display name if needed.
5. Configure **Thresholds** or **Value mappings** per confirmed policy.
6. Use **Overrides** when fields within the same panel require different formatting.
7. Preview the panel across OK, Warning, Critical, No traffic, and No data states.
8. Save the dashboard, switch dark/light themes, and verify with a contrast checker.

Exact group names and positions depend on Grafana version/visualization. The key rule is that values and semantics must be right **before** styling colors.

### 6.2. Thresholds Require Clear Values, Direction, and Units

Example checkout service convention for **HTTP 5xx error ratio**:

| Error Ratio in 5-Minute Window | Example State | Rendered Display |
| ---: | --- | --- |
| Below 0.5% | OK | `OK — 5xx 0.2%` |
| 0.5% to below 2% | WARNING | `WARNING — 5xx 1.1%` |
| 2% and above | CRITICAL | `CRITICAL — 5xx 4.8%` |
| No valid traffic | NO TRAFFIC | `NO TRAFFIC — 0 req/s` |
| Missing / stale data | NO DATA | `NO DATA — scrape missing` |

Thresholds 0.5% and 2% are **learning examples only**, not universal standards. Error ratio is a fraction from 0 to 1, so the corresponding data-field thresholds are **0.005** and **0.02**, not 0.5 and 2 unless the query multiplies by 100.

**Note:** Thresholds style numeric values and do not handle No traffic or No data conditions on their own. A system with 0 requests and 0 errors must **not** be labeled “OK” simply because division or mapping replaced an empty result with 0.

### 6.3. Example Threshold Config Fragment in Dashboard JSON

The snippet below illustrates field configuration for a panel using a 0–1 fraction:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percentunit",
      "min": 0,
      "max": 1,
      "thresholds": {
        "mode": "absolute",
        "steps": [
          { "color": "#475569", "value": null },
          { "color": "#A16207", "value": 0.005 },
          { "color": "#C026D3", "value": 0.02 }
        ]
      }
    },
    "overrides": []
  }
}
```

This is an **illustrative fragment**, not a complete dashboard JSON, and omits queries, text labels, and No data handling. These colors illustrate avoiding a red/green default. **Do not assume these HEX codes pass contrast** without measuring them against specific foreground/background pairs and themes. For panels using 0–100 percentages instead of fractions, adjust threshold numbers accordingly.

### 6.4. Value Mappings Must Communicate with Text

Value mappings help when a field genuinely represents discrete status codes or value ranges. For example, a query normalizes status to:

```text
0 → OK
1 → WARNING
2 → CRITICAL
3 → NO TRAFFIC
4 → NO DATA
```

In the panel editor, map by value or range, choosing clear text labels and colors as needed. Upstream **data logic** must compute those codes; value mappings merely display returned values without checking freshness or SLO attainment on their own.

When a state needs context, show it alongside numbers like `5xx 4.8%` or place an error ratio panel right beside it. A Stat showing only the word CRITICAL without value and threshold still leaves on-call short of actionable context.

### 6.5. Field Overrides Maintain Cross-Series Conventions

If a Time series has multiple fields:

1. Select **Overrides → Add field override**.
2. Match fields by name, regex, or property.
3. Set display name, color, line style, line width, show points, or other visualization-supported options.
4. Preserve series names in legends and tooltips.
5. Retest after labels/variables change to ensure overrides still match.

Example:

| Field | Color (theme-dependent) | Supporting Style | Legend |
| --- | --- | --- | --- |
| p50 | Categorical color A | Thin line | `p50 — ms` |
| p95 | Categorical color B | Thicker line | `p95 — ms` |
| p99 | Categorical color C | Dotted line if supported | `p99 — ms` |
| SLO target | High-contrast neutral color | Dashed line, or labeled threshold line | `Target — 300 ms` |

Do not assume every visualization supports identical line/point styles. If your version cannot differentiate series via line styling, split into small multiples or separate panels rather than relying only on extra hues.

### 6.6. Apply Transformations Only After Data Semantics Are Right

Transformations such as Organize fields, Reduce, Join by field, or Labels to fields shape data for Tables/Stats, yet **cannot repair wrong semantics**. Joining two metrics by service while omitting environment can merge production rows with staging rows; choosing Reduce Last on a stale series can present old numbers as “current”.

Put data correctness ahead of styling; after every transformation, verify:

- Which metric is each colored field bound to?
- Are units converted accurately?
- Is a null row getting mapped to 0?
- Do data links still preserve service/route?
- Do field names and colors stay stable when variables change?

## 7. Non-Color Encoding by Visualization Type

### 7.1. Stat: Prioritize Status Text and Numbers

Stats work well for error ratio, p95 latency, request rate, and SLO burn rate, yet easily degrade into “a green/red box”. Configure:

- Panel title stating metric and window: `5xx error ratio — last 5m`.
- Value with unit: `4.8%` or `420 ms`.
- Supporting text: `CRITICAL` or `ABOVE TARGET` if policy requires.
- Threshold color strictly as a secondary cue.
- Description stating thresholds and event population.
- Dedicated No data state, never disguised under normal color.

If a Stat lacks room for status label, value, and threshold, use two adjacent Stats or a compact Table with Status/Value/Threshold columns rather than cramming everything into background color.

### 7.2. Time Series: Names, Line Styles, Axes, and Legends

For p50/p95/p99 charts:

- Use legends with full names and units; avoid bare color swatches.
- Make key lines thicker where helpful.
- Use Solid/Dash/Dots overrides to distinguish target lines from measured data.
- Tooltips should show field name, timestamp, and value.
- Threshold lines need labels; if direct line labels are unsupported, state them in the panel title/description or a dedicated series legend.
- Avoid excessive same-colored series or illegible point clutter.

For error ratio charts, pick a Unit matching 0–1 or 0–100 scaling so axes and tooltips show **percentage values**. Warning line colors never replace numbers.

### 7.3. Table: Cell Color Is Only an Emphasis Layer

Tables excel at comparing multiple services/routes:

| Route | Requests/s | 5xx (%) | p95 (ms) | Status |
| --- | ---: | ---: | ---: | --- |
| `GET /catalog` | 120 | 0.1 | 85 | **OK** |
| `POST /orders` | 45 | 2.4 | 680 | **CRITICAL** |
| `GET /stock` | 0 | — | — | **NO TRAFFIC** |
| `POST /pay` | — | — | — | **NO DATA** |

Hypothetical data; dashes “—” do not equal 0. Depending on Grafana version, you can enable Colored text, Colored background, or Gauge cell types while keeping:

- Column names and units.
- Numeric values (when valid).
- Full text status.
- Meaningful sort order, e.g., Error count or traffic-aware ratio.
- Data links to investigate routes, not just colored cells.

Choose cell colors so text stays legible against cell backgrounds; otherwise use colored text on neutral backgrounds.

### 7.4. Bar Gauge and Gauge: Length, Numbers, and Markers

Gauges and Bar gauges must display:

- Value and unit.
- Meaningful Min/Max.
- Target/threshold marker.
- Service/instance name.
- Comparison order.

For instance, `CPU 0.82 cores` differs from `CPU 82% limit`; state the real unit. If a gauge turns red at 80% without numbers or labels, on-call cannot see by how much it breached the threshold.

### 7.5. Heatmap: Axes, Density Legend, and Tooltips

Heatmaps usually encode bucket density with color. Keep the time axis, latency buckets axis, and color legend showing the numeric range visible. When viewers cannot distinguish adjacent shades, tooltips/hover readouts provide exact bucket values.

If decisions depend on exact density levels, supplement with a p95/p99 Time series or numeric table rather than forcing viewers to estimate solely from Heatmap shades.

### 7.6. State Timeline and Status History: Must Include State Names

States such as `Ready`, `NotReady`, `Deploying`, and `Unknown` require value mappings with **visible text**. Configure tooltips for start/end/duration, provide a state legend, and inspect gaps when data is missing.

Never reuse normal color for `Unknown` simply because it lacks a mapping. A data gap on a timeline is not evidence that the workload was healthy.

### 7.7. Logs: Severity Is More Than Color

In Loki's Logs visualization, level colors aid quick scanning. However, viewers must still read:

- Timestamp.
- Severity text such as `ERROR`, `WARN`, `INFO`.
- Service/stream labels.
- Message.
- Trace ID or request ID if present.

Never color an entire log line red while hiding severity text. LogQL queries and filters must evaluate real field values; display colors do not replace error classification.

### 7.8. Traces: Structure and Duration Matter More Than Color

In Tempo Trace view, read span name, service, status, duration, start offset, indentation, and parent–child relationships. Color can highlight error spans or the critical path, yet cannot replace:

- Span status and error events.
- Operation/service labels.
- Numeric duration values.
- Timeline bars and overlap.
- Links to logs/metrics.

The critical path is not automatically the brightest span, and an Error span does not automatically prove the whole request failed. Inspect span details before concluding.

### 7.9. Annotations: Markers and Text Must Appear Together

An annotation marking a deploy or incident can draw a colored vertical line, yet should also carry a timestamp, title, description, and link to the release/incident record (where authorized). Adjacent annotations must not differ by color alone; event names and timestamps provide essential context.

## 8. Operational States: Avoid Confusing “Healthy” with “No Data”

### 8.1. A UI Bug Can Start from a Valid Calculation Missing Context

Suppose an error ratio query returns 0. That could mean:

- The service has traffic and genuinely had zero errors in the window.
- The service received zero requests, leaving the error ratio undefined or meaningless.
- No error series exists because no 5xx label was ever emitted.
- Telemetry dropped out and the panel retained its last value.
- Filters selected the wrong environment or service.

You cannot declare “Healthy” based solely on the color of a 0 value.

### 8.2. Distinguishing Five Core States

| State | Data and Meaning | Recommended Display |
| --- | --- | --- |
| OK | Fresh metrics, valid traffic, and meets policy | `OK — 5xx 0.1% / 110 req/s` |
| Warning | Fresh metrics, breached warning threshold | `WARNING — p95 420 ms > 300 ms` |
| Critical | Fresh metrics, breached critical threshold | `CRITICAL — 5xx 4.8% ≥ 2%` |
| No traffic | Active telemetry, zero or below-minimum requests | `NO TRAFFIC — 0 req/s` |
| No data | Missing or stale telemetry; cannot evaluate | `NO DATA — last sample 8m ago` |

This is an example **display contract**; calibrate thresholds to real SLOs and workloads. Some systems **normally have zero traffic** (batch jobs); for others, zero traffic signals an outage. Never let color decide instead of operational rules.

### 8.3. A Simple State Machine

```mermaid
flowchart TD
    A["Valid and sufficiently fresh metrics?"] -->|No| N["NO DATA: show reason and latest timestamp"]
    A -->|Yes| B{"Request volume sufficient to evaluate?"}
    B -->|No| T["NO TRAFFIC: show 0 req/s"]
    B -->|Yes| C{"Critical threshold breached?"}
    C -->|Yes| D["CRITICAL: label + value + threshold"]
    C -->|No| E{"Warning threshold breached?"}
    E -->|Yes| W["WARNING: label + value + threshold"]
    E -->|No| O["OK: label + value + timestamp"]
```

This is a **conceptual model**, not logic Grafana generates automatically via value mappings alone. Queries, expressions, or upstream systems must determine health, traffic, and freshness. Do not claim this state machine works if underlying signals are missing.

### 8.4. Staleness Must Be Stated in Words

A Time series can look “still green” when its latest value is stale. Check scrape timestamps/data freshness and datasource lookback limits. If data has not updated within acceptable bounds, display `STALE` or `NO DATA`; avoid letting Reduce Last turn stale points into “current”.

### 8.5. Do Not Equate Display Thresholds with Alert Rules

Panel thresholds control **presentation**. Grafana Alerting has separate conditions, evaluation intervals, pending periods, NoData/Error handling, contact points, and notification policies. A red panel does not prove an alert is firing; a gray panel does not prove alerts are safely silent.

### 8.6. States Can Be Distinguished by UI Structure

Suggested overview row layout:

```text
┌──────────────────┬──────────────────┬──────────────────┐
│ CHECKOUT STATUS  │ 5xx ERROR RATIO  │ p95 LATENCY      │
│ CRITICAL         │ 4.8%             │ 820 ms           │
│ Error > 2%       │ Window: last 5m  │ Target: 300 ms   │
├──────────────────┴──────────────────┴──────────────────┤
│ Telemetry: FRESH (last update 14:26:10)                 │
│ Requests: 110 req/s   |   Environment: production      │
└─────────────────────────────────────────────────────────┘
```

Viewers can read exactly what is wrong without seeing color. Color simply reinforces the layout.

## 9. Illustrative Queries: Separating Values, Missing Data, and Status

This section uses Prometheus examples because most service health dashboards show RED metrics. Metric/label names are illustrative only; Loki and Tempo data must also be checked against actual schemas before linking. Before styling colors, queries must return accurate metrics, units, and populations.

### 9.1. RPS as Context for Error Ratio

Suppose the application emits counter `http_requests_total` with labels `service`, `environment`, and `status_code`. Request rate query:

```promql
sum(
  rate(
    http_requests_total{
      service=~"$service",
      environment=~"$environment"
    }[$__rate_interval]
  )
)
```

Output is requests/second. If valid, returning 0 means no requests occurred in the window, **not proof** that the service is healthy. If no series returns, inspect selectors, ingestion, and target health.

### 9.2. Error Ratio Needs a Denominator and Traffic Guard

Illustrative query computing 5xx/total:

```promql
(
  sum(
    rate(
      http_requests_total{
        service=~"$service",
        environment=~"$environment",
        status_code=~"5.."
      }[$__rate_interval]
    )
  ) or vector(0)
)
/
sum(
  rate(
    http_requests_total{
      service=~"$service",
      environment=~"$environment"
    }[$__rate_interval]
  )
)
```

`or vector(0)` in the numerator illustrates returning 0 when no 5xx series exists yet; **it does not handle** zero traffic or all series missing. If denominator = 0, the division does not yield a meaningful error ratio. Provide a separate traffic/freshness panel and a state check verifying request volume before labeling OK.

On a Stat, if ratio is a 0–1 fraction, choose Unit **percent (0–1)**. For 0.024, viewers must read **2.4%**, not merely see a critical background color.

### 9.3. p95 Latency and Target Line

With a classic Prometheus histogram having `_bucket` suffix and `le` label:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service=~"$service",
        environment=~"$environment"
      }[$__rate_interval]
    )
  )
)
```

Output unit is seconds. Set the matching Unit; if displaying milliseconds, ensure query/field config converts scale properly. Never compute service-wide p95 by averaging per-pod p95 values; aggregate histogram buckets before computing quantiles.

Example 300 ms target p95 policy:

- Data line: `p95 latency` with value in tooltip.
- Reference/threshold line: labeled `Target 300 ms`.
- Where line styling is supported, use solid for data and dashed for target.
- A companion Stat or subtitle can show `ABOVE TARGET — 820 ms > 300 ms`.

### 9.4. Independent Observability Checks

Scrape target query example:

```promql
up{job=~"$job"}
```

`up == 1` indicates Prometheus scraped the target successfully; it does not prove HTTP business endpoints are serving customers properly. `up == 0` and **no series** also mean different things. Depending on environment, also verify service readiness, scrape freshness, external availability probes, or request metrics.

### 9.5. Query Intervals and Color States Must Not Contradict

`$__rate_interval` depends on datasource config and resolution. If a Time series uses a 5-minute window while a companion Stat uses 1 hour, one panel can show Warning while the other shows OK. Both can be mathematically valid, yet each title/description must state **its window explicitly**.

Color thresholds must match agreed SLI/SLO/alert policies; never use color to mask differences between evaluation windows.

## 10. Interaction, Drilldown, and Color-Independent Supporting Info

### 10.1. Tooltips Must Never Be the Sole Home of Essential Info

Tooltips are great for inspecting exact timestamps, values, and labels, yet viewers should never have to hover just to learn a panel is CRITICAL. Display labels and numbers by default; tooltips add details like route, instance, and timestamp.

Especially on touch screens or shared screenshots, hover is not a reliable way to convey core status.

### 10.2. Data Links Must Describe Concrete Actions

Instead of a colored Table row alone, provide Data links named:

- `View route errors in Explore`.
- `Open inventory dependency dashboard`.
- `Search trace by Trace ID`.
- `Open checkout runbook`.

Link names state what clicking yields; never label links “Click here” or rely on a lone colored icon. Preserve environment/service/time range and access permissions across navigation.

### 10.3. Annotations and Alert States Need Text

A deploy annotation drawn only as a purple line cannot tell viewers which release shipped. Include titles such as `Deploy checkout 2.4.1` and timestamps; tooltips/links can attach change tickets. Likewise, alert states should name Firing, Pending, Normal, NoData, or Error aligned with Grafana version and rule state rather than inferring from panel color.

### 10.4. Color Is Not a Security Control

Hiding a series using low opacity or matching text color to background is **not** data protection. Anyone with datasource query access can still read data via queries, tooltips, or Explore. If logs/traces contain personal data, enforce folder/datasource/backend permissions and proper masking rather than “hiding” via styling.

### 10.5. Keep Layout Focused on Key Signals

In a service health dashboard:

1. Top row holds status text, RPS, error ratio, p95, and telemetry freshness.
2. Next row holds Time series with labeled thresholds.
3. Next comes a routes/dependencies Table with investigation links.
4. Underneath sit USE metrics, Logs/Traces, or Explore links.
5. Release/incident annotations appear on relevant charts.

Accent colors should draw eyes to symptoms, never saturate every panel until priority disappears.

## 11. Real-World Scenario: Unusable Checkout Dashboard During an Incident

### 11.1. Initial Design

Suppose on-call sees four tiles:

```text
Checkout: [green]    Inventory: [red]
Payment:  [green]    Database:  [green]
```

No status labels, numbers, time range, or freshness. On-call cannot tell whether inventory is failing requests or merely above a CPU warning, or whether checkout is green due to zero errors or lost telemetry.

Below them, a Time series plots two close lines distinguished only by red and green; the legend shows “A” and “B”. Switching from dark to light theme makes the light green line nearly disappear.

### 11.2. Redesigning Around Operational Questions

Before choosing a palette, the team agrees on:

- **OK:** fresh telemetry, sufficient request volume, and error ratio below warning.
- **WARNING:** fresh telemetry, error ratio above 0.5% over 5 minutes.
- **CRITICAL:** fresh telemetry, error ratio 2% or higher over 5 minutes.
- **NO TRAFFIC:** telemetry active, zero valid requests.
- **NO DATA:** telemetry stale or missing.

Thresholds are illustrative only. Live dashboards must follow approved SLOs and incident policies.

### 11.3. After Redesign

| Service | 5xx (%) | Requests/s | Freshness | Status |
| --- | ---: | ---: | --- | --- |
| Checkout | 0.1 | 120 | 15 s | **OK** |
| Inventory | 4.8 | 68 | 12 s | **CRITICAL** |
| Payment | 0.7 | 25 | 18 s | **WARNING** |
| Database gateway | — | — | 8 min | **NO DATA** |

Instead of guessing from colors, on-call reads that **inventory has high 5xx**, payment is in warning, and database gateway **lacks data**. The status column can use color accents without requiring color to understand the table.

### 11.4. How the Time Series Was Fixed

The p95 latency chart includes:

- `Inventory p95` line with full legend and ms unit.
- `Checkout p95` line with distinct color and line style.
- `SLO target — 300 ms` marker with label and distinct dash style.
- Tooltip stating timestamp values for precise reading.
- Stat `Inventory p95: 860 ms — ABOVE TARGET` directly above.

Converted to black-and-white, the target line remains distinguishable by dash style; legends and Stats convey the conclusion directly.

### 11.5. From Recognition to Verification

On-call clicks `View inventory logs` to open Loki, confirms event time range and service. Next they open Tempo to inspect inventory/DB spans; if Trace IDs exist, navigate via derived fields or Trace to logs.

This is an **investigation workflow**, not proof that inventory is definitely root cause. Metrics show symptoms; logs/traces and dependency data verify timing, error types, and blast radius.

### 11.6. Evaluation Criteria for the Fix

Someone viewing only a grayscale image must be able to answer:

1. Which service is Critical?
2. Critical on which metric, at what value, against which threshold?
3. Which service lacks data?
4. Which line is p95 and which line is target?
5. Where to click to find related logs/traces?

If any question goes unanswered, the design fails—no matter how appealing the colors look.

## 12. Process for Auditing Readability and Contrast

### 12.1. Checking Text and Graphical Elements

For every key panel, list foreground/background pairs:

| Area to Measure | Actual Color Pair | Target Benchmark | Evidence |
| --- | --- | --- | --- |
| Panel title | Text and panel background | 4.5:1 if normal text | Ratio + theme |
| Legend | Text and legend background | 4.5:1 if normal text | Ratio + theme |
| Large Stat value | Text and background or threshold color | 3:1 if qualifying large text | Ratio + font |
| WARNING/CRITICAL label | Text and color-changing background | 4.5:1 if normal text | Ratio across all states |
| Key data line | Line and plot background | 3:1 reference for non-text discrimination | Ratio + visual check |
| Essential boundaries/indicators | Indicator and adjacent color | 3:1 reference when in Non-text Contrast scope | Ratio + interaction check |

Do not apply 3:1 to all text merely because it appears inside a Stat. Measure actual font size and weight. Conversely, a line chart with good background contrast can still fail usability if multiple lines are indistinguishable from each other.

### 12.2. Calculating Ratios for sRGB Colors (Optional)

A plain JavaScript helper for **preliminary checks** on two six-digit HEX colors:

```javascript
function luminance(hex) {
  const raw = hex.replace("#", "");
  if (!/^[0-9a-fA-F]{6}$/.test(raw)) {
    throw new Error("Expected six-digit HEX color");
  }
  const rgb = [0, 2, 4].map((i) => parseInt(raw.slice(i, i + 2), 16) / 255);
  const linear = rgb.map((c) =>
    c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  );
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}

function contrastRatio(a, b) {
  const x = luminance(a);
  const y = luminance(b);
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}

console.log(contrastRatio("#000000", "#FFFFFF").toFixed(2)); // 21.00
console.log(contrastRatio("#777777", "#FFFFFF").toFixed(2)); // about 4.48
```

This snippet computes on **selected HEX values**, ignoring alpha compositing or browser effects. For blended panel colors, sample rendered foreground/background colors or use an accessibility contrast checker. This exercise never requires running scripts in production.

### 12.3. Grayscale Verification

Convert a dashboard capture to grayscale or use an appropriate simulation tool:

1. Remove hue without hiding text.
2. Review Overview row: which states are Critical, No data?
3. Inspect charts: does p95 differ from target by line style/label?
4. Inspect Table: can priority order be sorted and read?
5. Inspect Heatmap: do axes, legend, and tooltip clarify values?
6. List any panel understandable only with color; prioritize fixing it.

Grayscale does not replace simulating specific color vision deficiencies; it is a quick supplementary check.

### 12.4. Testing Multiple Color Vision Simulations

If simulation tools are available, check types commonly termed **protanopia, deuteranopia, and tritanopia**. Evaluate not “what color did red turn into”, but:

- Can a viewer still tell which of two series maps to which metric?
- Are Warning and Critical distinguishable via text/numbers/thresholds?
- Are legends and labels still sharp?
- Does any color vanish into the background?

Never treat a single simulator's output as proof everyone perceives identically. Feedback from real users remains invaluable.

### 12.5. Testing Keyboard, Focus, and Small Devices

Within the capabilities of your Grafana/browser version:

- Tab/Shift+Tab through key controls; verify focus indicators.
- Verify dashboard/panel link names make sense without hovering.
- Test opening tooltips, variable dropdowns, and menus via keyboard where supported.
- Zoom browser to 200%; check whether vital text/legends clip or disappear.
- Test narrow screens: is vital content pushed too far down or truncated?
- If your team supports screen readers, test with your deployed product/browser; never assume chart widgets automatically expose complete descriptions.

This is a usability audit, not a blanket WCAG certification claim for all of Grafana.

### 12.6. Testing Negative and Edge Cases

Do not test only when everything is healthy. Use safe lab fixtures or real edge states to verify:

- Error ratio equals 0 with active traffic.
- Error ratio above Warning.
- Error ratio above Critical.
- Request rate equals 0 while telemetry stays alive.
- Query returns No data.
- A series missing in a Table join.
- Target line and data line overlapping at the same value.
- A panel containing 8–12 series.

Every scenario must include text, numbers, or non-color cues, and must never confuse data failures with healthy status.

### 12.7. Verifiable Acceptance Criteria

A dashboard passes **color design** when:

1. Text meets contrast benchmarks appropriate for its size and weight.
2. Key informative lines/icons separate clearly from adjacent colors.
3. Grayscale review still identifies OK/Warning/Critical/No data.
4. Key series carry labels, units, and hue-independent differentiation.
5. Both dark and light themes have been tested.
6. Thresholds and value mappings align with error/latency policies.
7. No traffic and No data are handled transparently.
8. No link or action is represented solely by an unlabeled color.

If numeric contrast passes yet a viewer still struggles to read the chart, usability still **fails**; refine layout, line styles, or labels.

## 13. Common Color Mistakes in Grafana

| Symptom | Possible Cause | Fix or Verification |
| --- | --- | --- |
| Stat text hard to read in Warning state | Text foreground lacks contrast on threshold background | Measure color pair in Warning; switch text/background mode |
| Good on dark, invisible on light | Tested only one theme | Check both, adjust override/palette |
| Critical is just a red box | Missing value mapping/status text | Add `CRITICAL`, value, and threshold |
| Viewers confuse two series | Similar hues; identical line styles | Vary dash pattern, legend, or split panels |
| SLO line unclear | Unlabeled threshold or overly thin line | Add `Target` label, boost visibility |
| Heatmap misread as “red = error” | Color legend encodes density, not status | Label density, latency buckets, tooltips |
| Table cell colored background hides text | Text color unmeasured per cell background | Use high-contrast pairs or Colored text |
| Every Grafana panel looks “red” | Semantic color applied to categorical series | Separate categorical and semantic palettes |
| Gauge changes color without showing excess | Missing numbers and units | Display value, min/max, and target marker |
| No data colored green | Null/no data replaced with 0 or wrong mapping | Inspect query output, preserve Unknown/No data |
| Zero traffic reported Healthy | Based solely on 0 error ratio | Check traffic and freshness before labeling Healthy |
| Color reflects stale value | Reduce Last picked old sample | Check timestamp, ingestion, freshness |
| Percent unit renders wrong number | Threshold used 0–100 scale on 0–1 values | Confirm field value scale and unit |
| Override hits wrong series | Overly broad field name/regex matcher | Retest after switching service/route |
| Changing variable strips series labels | Dynamic labels with hardcoded display name | Use contextual field/legend templates |
| Logs red without level label | Colored severity only | Show level text, timestamp, and message |
| Tempo span colored red without reason | Span details not inspected | Inspect status, attributes, events, trace context |
| Annotation is an unnamed purple line | Missing title/time/link | Add release name, timestamp, and description |
| Tooltip shows values, screenshot does not | Essential info hidden in tooltip | Display labels and numbers outside tooltips |
| Focus ring invisible when Tabbing | Focus color blends into background | Check focus state contrast in live theme |
| “Colorblind safe” palette still faint | Unchecked against plot background or line width | Measure on live plot, tune width/opacity |
| Text passes 4.5:1 yet chart is cluttered | Contrast alone cannot separate crowded lines | Reduce series, add line patterns, small multiples |
| Query shows No data due to bad selector | Mismatched field/label names or environment | Verify Prometheus/Loki/Tempo in Explore |

### 13.1. Quick Diagnosis Order

1. **Query:** is actual data accurate, fresh, and within the right time range?
2. **Units:** does the query return fraction, percent, milliseconds, or seconds?
3. **Meaning:** is color categorical, sequential, or semantic?
4. **Labels:** without color, can on-call still identify metric and state?
5. **Contrast:** do text/background, line/background, and series/series separate well?
6. **Themes:** tested dark, light, hover, selection, and focus?
7. **No data:** are null, zero, No traffic, and stale kept separate?
8. **Interaction:** do tooltips, Table row links, and Explore preserve context?
9. **Form:** should you adjust hue, dash pattern, width, legend, or split panels?
10. **Verification:** retest with real users and grayscale captures.

Change one variable at a time so you know which edit improved legibility, rather than swapping the entire palette blindly.

## 14. Hands-On Exercise: Reworking Colors and Labels on the Checkout Dashboard

### 14.1. Objectives and Lab Conditions

In an authorized Grafana lab, build or edit a copy of the checkout service health dashboard so that:

- Stat shows OK/Warning/Critical via **text, numbers, and color**.
- No traffic and No data have distinct displays.
- Time series separates p95 from the SLO target without relying on color.
- Table displays states/values legibly in grayscale.
- Heatmap has accurate axes and color legend.
- Links to Explore, Loki, or Tempo have clear action names.
- Key text/background and graphical elements are contrast-checked in dark/light themes.
- Users can explain system health from a colorless screenshot alone.

Conditions:

- Permissions to create/edit dashboards in a lab folder; never modify production dashboards without change approval.
- Prometheus datasource or test data source for RPS, error ratio, and latency.
- Loki/Tempo optional for drilldown verification; if unavailable, record NOT_VERIFIED.
- Contrast measurement tool and means to generate grayscale/color-vision simulations.

### 14.2. Sample Dataset and Thresholds

The illustrative dataset below is **not production telemetry**:

| Service | RPS | Error Ratio | p95 | Freshness | Expected State |
| --- | ---: | ---: | ---: | --- | --- |
| checkout | 120 | 0.1% | 210 ms | 15 s | OK |
| inventory | 68 | 4.8% | 860 ms | 12 s | CRITICAL |
| payment | 25 | 0.7% | 340 ms | 18 s | WARNING |
| recommendations | 0 | — | — | 12 s | NO TRAFFIC |
| database-gateway | — | — | — | 8 min | NO DATA |

Practice thresholds for 5-minute error ratio: below 0.5% is OK; 0.5% to below 2% is Warning; 2% and above is Critical. Requires fresh data within 2 minutes and valid requests to evaluate error ratio. These are **lab conventions only**; real systems require SLO/alert contracts approved by service owners. Do not use this sample table to claim live Prometheus/Loki/Tempo queries work.

### Part A — Audit the Interface Before Editing

1. Record Grafana version, folder, dashboard UID, datasource UIDs, theme, and edit permissions.
2. Set time range to 1 hour and environment to lab; record variable values.
3. Open the sample dashboard, list existing panels and the question each answers.
4. Take before-screenshots in both themes; exclude sensitive data.
5. Identify panels relying purely on green/red backgrounds without status text.
6. Identify series pairs differing only by color, lacking legend/tooltip or unit labels.
7. Check whether any panel maps No data/null to 0 or OK color.
8. List text/background pairs requiring measurement, including Warning/Critical states.

### Part B — Fix Semantics and State Encoding

9. Define data rules for OK, Warning, Critical, No traffic, No data per lab policy; state 5-minute window explicitly.
10. Verify request rate and error ratio queries in Explore before styling.
11. Confirm whether ratio uses 0–1 fraction or 0–100 percent and assign the matching unit.
12. Create/update the error ratio Stat with title, value, and description stating thresholds.
13. Set example Thresholds at 0.005 and 0.02 if field uses fraction; test each state.
14. If a status code field exists, add Value mappings for OK, WARNING, CRITICAL, NO TRAFFIC, NO DATA.
15. If no status code field exists, combine Table/Stats to display clear labels; never treat color mapping alone as state logic.
16. Add a traffic/freshness panel or supporting label explaining No traffic and No data.
17. Verify database-gateway with missing data never renders as OK.
18. Verify inventory Critical displays both text and the number 4.8%.

### Part C — Fix Lines, Tables, and Distributions

19. Open the p50/p95/p99 Time series, name series/legends with units.
20. Remove unrelated series; keep 2–4 key lines for the scenario.
21. Use overrides to thicken the p95 line and vary dash styles where supported.
22. Add a named/labeled 300 ms target line with a distinct style, or a clearly documented threshold line.
23. Verify tooltips display timestamp, value, and series name while keeping essential info visible on the panel.
24. Build a Table with service, RPS, error ratio, p95, and text Status columns.
25. Sort the Table by published priority criteria, not cell color.
26. Choose Colored text or Colored background if helpful; measure text contrast on every cell background.
27. Build a latency Heatmap if suitable histogram bucket data exists; state clearly whether color encodes count/rate or another metric.
28. Verify Heatmap color legend, latency axis, time axis, and tooltip.
29. If using State timeline, add state-name value mappings; verify No data never shows as Ready.

### Part D — Contrast and Accessibility Testing

30. Measure text/background contrast for panel title, legend, tooltip, and each Stat state in dark theme.
31. Measure corresponding cases in light theme.
32. Record essential graphical objects to check against the 3:1 adjacent-color reference.
33. Adjust foreground, background, opacity, or line width as needed, then remeasure.
34. Create a grayscale capture of the dashboard; identify all five service states without color.
35. Run protanopia/deuteranopia/tritanopia simulations if available; verify series discrimination.
36. Test 200% browser zoom or narrow screen; check that labels and values are not obscured/clipped.
37. Tab through controls/links and inspect focus states in both themes per Grafana version support.
38. Verify tooltips are supplementary only, never the sole location for status/metric info.

### Part E — Drilldown and Handover

39. Create action-named links: open route details, Loki logs, or Tempo trace.
40. Test a link on a live row; verify service/environment/time range/tenant match.
41. If Loki/Tempo lack data, record NOT_VERIFIED instead of claiming the link works.
42. Test dashboard with All/multi-value variables and No data to ensure overrides do not misapply.
43. Record before/after screenshots, measured contrast ratios, remaining limitations, and owner review.
44. Complete the verification sheet and submit for approval before production deployment.

### 14.3. Verification Scorecard

| Item | Recorded Result |
| --- | --- |
| Grafana version / dashboard UID | … |
| Folder / owner | … |
| Datasource UID and scope | … |
| Status policy and time window | … |
| Error ratio unit / threshold | … |
| Stat has label + number + threshold | PASS / FAIL |
| No traffic distinct from No data | PASS / FAIL |
| Time series has legend and distinguishable lines | PASS / FAIL |
| Heatmap has accurate axes/legend for quantity | PASS / FAIL / NOT_APPLICABLE |
| Table has values and text status | PASS / FAIL |
| Text contrast AA per case | PASS / FAIL / NOT_VERIFIED |
| Essential graphic contrast | PASS / FAIL / NOT_VERIFIED |
| Dark theme | PASS / FAIL |
| Light theme | PASS / FAIL |
| Grayscale test | PASS / FAIL |
| Color vision simulation | PASS / FAIL / NOT_VERIFIED |
| Zoom/focus/keyboard check | PASS / FAIL / NOT_VERIFIED |
| Loki/Tempo links | PASS / FAIL / NOT_VERIFIED |
| Remaining issues | … |
| Final result | PASS / FAIL / NOT_VERIFIED |

**Pass criteria:** using text, numbers, and layout alone, readers identify inventory as CRITICAL 4.8%, payment as WARNING 0.7%, recommendations as NO TRAFFIC, and database-gateway as NO DATA; distinguish p95 from target in grayscale; and record measured color pairs on live themes. Fails if any critical state relies solely on color regardless of high contrast.

## 15. Self-Check Questions

**1. Why is “red is error, green is healthy” insufficient on a dashboard?**  
Some viewers have difficulty distinguishing those colors, colors shift across monitors/themes, and grayscale captures erase hue cues. Status must include text, numbers, or other encodings.

**2. Does contrast ratio depend on one color or two colors?**  
It depends on adjacent **foreground and background colors**. A single color has no fixed contrast ratio.

**3. Under WCAG AA, what is the reference threshold for normal text?**  
At least **4.5:1** in standard applicability cases.

**4. What contrast threshold is typically used for large text?**  
At least **3:1** when meeting WCAG size/weight conditions.

**5. What is the threshold for essential non-text information?**  
Reference **3:1** against adjacent colors per Non-text Contrast scope and exceptions.

**6. Why can't you declare “this palette is compliant” from series HEX codes alone?**  
Because contrast depends on background, theme, opacity, and rendered states; multiple series must also be distinguishable from each other, not only from the background.

**7. Beyond color, how should a p95 line and an SLO target line differ?**  
Include full names in legend, values, and units; use solid vs dashed/dotted line styles where visualization supports them.

**8. How do categorical, sequential, and diverging colors differ?**  
Categorical distinguishes unordered groups; sequential encodes one-directional magnitude; diverging encodes two-sided deviation from a central reference point.

**9. In a latency Heatmap, does red always mean high latency?**  
Not necessarily. In many Heatmaps, color encodes bucket count/rate while latency sits on the vertical axis. Always read legend and tooltips.

**10. Is a Stat with a red background and the number 4.8% enough?**  
Not necessarily. It needs metric name, unit, calculation window, text status, or threshold so viewers know what 4.8% means.

**11. What raw value corresponds to a 0.5% error ratio threshold if the query returns a 0–1 fraction?**  
**0.005**. A 2% threshold corresponds to **0.02**.

**12. Does a value mapping automatically verify whether a datasource lost data?**  
No. It renders based on field values; No data/freshness requires dedicated data logic and handling.

**13. How do Zero, No traffic, and No data differ?**  
Zero is an observed measurement equal to 0; No traffic means zero valid requests in the window while telemetry may still run; No data means insufficient reliable data to evaluate.

**14. Why avoid relying solely on Reduce Last to show status?**  
The latest value may be stale; inspect sample timestamp and ingestion/scrape health.

**15. How do Grafana Field overrides help with color?**  
They allow setting display name, color, line style, or other attributes per specific field, keeping series distinction and conventions intact.

**16. Why is testing a dashboard only in dark theme insufficient?**  
The same color can pop on dark backgrounds yet fail contrast on light backgrounds; measure foreground/background pairs per theme.

**17. Why run a grayscale check even after picking “colorblind safe” colors?**  
Grayscale tests whether information survives without hue. Colorblind-safe palettes do not automatically guarantee readable text, legends, patterns, or luminance separation.

**18. Can tooltips be the sole location containing a Critical label?**  
No. Viewers looking at screenshots, touch devices, or without hovering miss essential information.

**19. Does a panel threshold changing color mean a Grafana alert is firing?**  
No. Visualization thresholds and alert rules/notification states are separate mechanisms; check alert rules independently.

**20. What is the most important acceptance criterion?**  
Viewers still identify exact state, value, threshold deviation, and next investigation step **without relying on color**, while foreground/background contrast is measured across live rendered states.

## 16. Official References and Scope Limits

Official standards and Grafana documentation to consult during implementation:

1. [W3C WAI — WCAG 2.2: Use of Color (1.4.1)](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): information must not be conveyed by color alone.
2. [W3C WAI — WCAG 2.2: Contrast (Minimum) (1.4.3)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html): contrast thresholds for normal text and large text.
3. [W3C WAI — WCAG 2.2: Non-text Contrast (1.4.11)](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html): UI components and graphical objects required to understand content.
4. [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/): units, display names, decimals, min/max, and field options.
5. [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/): threshold steps, modes, and visualization-specific threshold rendering.
6. [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/): mapping values/ranges/regex/special values to text and colors.
7. [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/): controlling per-field display properties.
8. [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/): line styles, tooltips, legends, and panel options.
9. [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/): columns, units, cell types, colors, and data links.
10. [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/): color schemes, buckets, axes, and tooltips.
11. [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): linking panels/data to dashboards or Explore.
12. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, and functions used to calculate metrics accurately before styling.

Grafana `/latest/` documentation URLs can evolve across releases. Not all panels/plugins support the same line styles, mappings, cell types, thresholds, or keyboard interactions. **Only certify contrast compliance on rendered dashboards in your exact target version, theme, and environment.** JSON snippets, PromQL queries, and figures in this lesson are examples; verify metric schemas, live data, SLO thresholds, and permissions before production rollout.

## Key Takeaways

**Color is an emphasis channel, never the sole evidence of system state.** Measure contrast between text/lines/icons and live backgrounds; reference appropriate WCAG targets for text and non-text elements; test both dark and light themes. Use categorical colors for groups, sequential/diverging colors for quantities, and semantic colors for states — always paired with **labels, numbers, units, thresholds, line styles, position, or sorting**. In Grafana, configure Standard options, Thresholds, Value mappings, and Overrides only after queries are accurate. Above all, **never color No data green, never infer Healthy from 0 errors when traffic is zero**, and never rely on a red dot instead of answering “what is wrong, by how much, where, and what to investigate next”. A good dashboard remains readable even without color.
