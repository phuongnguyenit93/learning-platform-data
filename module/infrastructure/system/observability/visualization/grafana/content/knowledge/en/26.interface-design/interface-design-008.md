# Testing Readability in Light and Dark Themes

## Lesson Objectives

A Grafana dashboard monitors latency, error ratio, logs, and traces for the `checkout-api` service. On the designer's monitor in dark mode (dark theme), labels and chart lines look sharp. Yet when a teammate opens the dashboard in light mode (light theme), a pale yellow chart line nearly vanishes against the white background; notes inside a Text panel render in faint gray; and a Stat tile turns green without stating what green means. Both people are viewing **the exact same data**, yet can arrive at **two opposite conclusions** due to readability.

This lesson belongs to the **Interface Design** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module focuses on designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

**Primary goal:** An operational dashboard must not merely look good in the theme its author prefers. It must enable users to spot key signals, read values accurately, distinguish states, and execute investigation actions in **both light and dark themes**, even on reduced screens or with different color vision.

After this lesson, you can:

1. Identify all components that must be audited in Grafana's light and dark themes.
2. Distinguish UI colors, data colors, and alert colors; understand why a palette cannot be evaluated against a single background.
3. Apply contrast principles for text, labels, icons, chart lines, and non-text graphical elements.
4. Test readability of Time series, Stat, Gauge, Bar gauge, Table, Logs, Trace, and Text panels across both themes.
5. Pair color with labels, units, thresholds, line styles, markers, and ordering so information is never conveyed by color alone.
6. Test screens with live data, No data, query errors, and stale data.
7. Evaluate tooltips, legends, variables, annotations, and data links.
8. Design an evidence-backed test workflow with pass/fail criteria and remediation steps.
9. Understand limitations of fixed colors, custom HTML/CSS, and embedded images/screenshots in dashboards.
10. Perform regression testing across theme changes, Grafana upgrades, provisioning, or dashboard JSON updates.

> **Foundational Principle:** Never assume “readable on dark” means “readable on light”. **Test both themes using real data and real viewing conditions**; if any element is distinguishable only by color, add another visual signal.

---

## 1. Readability Is an Operational Requirement

### 1.1. Consequences of an Unreadable Dashboard

An observability dashboard is not decorative artwork. On-call engineers rely on it to decide:

- Is there a real incident or normal fluctuation?
- Which service is breaching its SLO?
- In which time window did errors begin?
- Are traffic, error ratio, and latency related?
- Which logs or traces should be opened in Explore?
- Does “No data” mean missing telemetry or healthy service?

When colors are faint, labels illegible, or legends confusing, users can miss error signals or misread numbers. This risk grows when dashboards run on laptops, NOC wall displays, high-glare monitors, screen shares, or pasted screenshots.

### 1.2. Themes Change Color Context

A chart line color never exists in isolation. Viewers see it layered against:

- Panel background.
- Plot area background.
- Gridlines and axes.
- Threshold bands or region fills.
- Tooltip overlays.
- Table cells with colored text or backgrounds.
- The light/dark theme selected by the viewer.

A single color like `#F4D35E` may pop on dark backgrounds yet fade on white; dark blue may read well in light theme yet vanish on dark theme. This is an **example of contrast dependency**, not a blanket claim that all yellow or blue colors fail.

### 1.3. Three Layers of Readability

| Layer | Audit Question | Example Failure |
| --- | --- | --- |
| **Visibility** | Do text, lines, points, and warning bands have enough contrast? | Gridlines and series blend together |
| **Comprehension** | Are value, unit, service, threshold, and state clear? | Two series share color without clear legend |
| **Actionability** | Can viewers locate filters, tooltips, links, or next steps? | Data links appear only on hover and lack visual cues |

All three layers must be tested—not just an overall screenshot glance.

### 1.4. Separate Data Quality from Presentation Quality

A readable panel does not guarantee correct data. Conversely, a correct query can still render misleadingly. During UI audits, hold queries and time ranges steady to distinguish presentation bugs from data bugs.

Examples:
- Prometheus returns accurate p95 latency, yet the milliseconds unit is omitted.
- Loki returns error logs, yet severity is distinguished only by text color.
- Tempo trace view shows a long child span, yet tooltips obscure labels or durations.
- A No data panel renders so faintly that viewers think it is still loading.

---

## 2. Themes in Grafana: Understanding Scope

### 2.1. Who Chooses Light and Dark?

Grafana supports light and dark appearance settings, typically configured per user profile/preferences and system defaults depending on version. Some deployments support following OS preferences.

When testing:

1. Open Grafana using an authorized test account.
2. Locate **Preferences / Appearance / Theme** according to your version.
3. Switch to **Light** and reopen the dashboard.
4. Inspect all panels, variables, tooltips, and links.
5. Switch to **Dark** and repeat the exact same scenario.
6. If system-theme sync is available, verify how it behaves.

Do not rely on fixed menu paths: Grafana UI changes across versions. Likewise, do not assume theme is stored inside dashboard JSON; in many setups, theme belongs to viewer preferences rather than panel configuration.

### 2.2. One Dashboard Renders Differently Across Users

Two users may have:
- Different themes.
- Different zoom levels or screen resolutions.
- Different font rendering across browsers and operating systems.
- Different color-vision or high-contrast accessibility settings.
- Dashboard View access without Edit/Explore permissions.

Always test under **realistic Viewer permissions** and outside the author's personal environment.

### 2.3. Elements That Adapt Automatically vs. Those That Do Not

Many standard Grafana components pull application theme tokens for backgrounds, text, borders, dropdowns, and tooltips. However, **designer-hardcoded colors** in field overrides, thresholds, Text panels, images, custom plugins, or HTML/CSS may not adapt automatically.

Never assume “Grafana has light/dark mode” will automatically adjust custom colors.

### 2.4. Never Design by Guessing Background Color

If a dashboard uses custom HTML/CSS or plugins:
- Prefer official theme-aware mechanisms of the component/plugin.
- Avoid hardcoding white or black backgrounds unless paired with adaptive theme tokens.
- Avoid CSS targeting Grafana internal DOM classes, which easily break across upgrades.
- For embedded SVG/PNG images, test on both backgrounds and provide alt text where needed.
- Avoid raster images containing tiny text or unreadable color legends.

### 2.5. Provisioning Does Not Replace Visual Testing

Dashboards provisioned via JSON or deployed from Git still require live inspection in both light and dark themes. Retest after edits to:
- Field color overrides.
- Threshold colors and alpha/opacity.
- Text/Markdown panels.
- Plugin versions.
- Dashboard variables.
- Grafana upgrades.
- Rendering/export/screenshot pipelines.

Configuration consistency via provisioning does not prove visual consistency.

---

## 3. Contrast: Turning Intuition into Measurable Criteria

### 3.1. What Is Contrast Ratio?

Contrast ratio between two colors is based on **relative luminance**, not subjective impressions of dark vs. light. For text, compare foreground text against the exact background underneath it. For chart lines, compare line color against plot background and neighboring lines.

Examples:

- Medium gray text on light gray background can fail in light theme.
- Dark gray text on black background can fail in dark theme.
- Pale orange lines on white can lack contrast while standing out on charcoal.
- Low-opacity area fills can blend into backgrounds over gridlines.

No blanket rule such as “blue is always readable” or “red always pops” holds across both themes.

### 3.2. WCAG Reference Thresholds

WCAG 2.2 targets commonly applied during UI design reviews:

| Element | Common AA Contrast Target | Note |
| --- | --- | --- |
| Normal-size text | At least **4.5:1** | Compare text against its immediate background |
| Large text | At least **3:1** | Typically ~18 pt regular or ~14 pt bold and up |
| Essential UI components or graphics | At least **3:1** | Against adjacent colors per non-text contrast criteria |
| Decorative/non-essential or disabled text | WCAG exceptions exist | Never abuse exceptions for critical operational data |

These are **design and testing benchmarks**. Not every chart element is evaluated identically to static prose; check specific roles and requirements. Critical operational data warrants stricter verification when viewing conditions are poor.

### 3.3. Computing Contrast Ratio

For two sRGB colors, compute relative luminance by linearizing each channel:

~~~text
C_srgb = channel_0_to_255 / 255

C_linear =
  C_srgb / 12.92                         if C_srgb <= 0.04045
  ((C_srgb + 0.055) / 1.055) ^ 2.4       if C_srgb > 0.04045

L = 0.2126 * R_linear
  + 0.7152 * G_linear
  + 0.0722 * B_linear

Contrast ratio = (L_lighter + 0.05) / (L_darker + 0.05)
~~~

Values range from 1:1 (identical) to 21:1 (standard black and white). In practice, use reliable contrast checkers on **rendered pixels**, because opacity, overlays, theme tokens, and hover states alter final colors.

### 3.4. Why Hardcoded Hex Codes Are Not Enough

Suppose one panel defines a line color:

~~~text
Chart line: #F4D35E  (illustrative color)
Light theme: near-white background
Dark theme:  near-black background
~~~

Contrast must be evaluated separately per background, including:
- Default background.
- Open tooltip background.
- Highlighted/selected region.
- Annotation overlay.
- Colored table cells.
- Hover/focus states where UI/device supports them.

Never sign off on a design from a single screenshot on white and assume dark mode is fine (or vice versa).

### 3.5. Never Use Color as the Sole Signal

Per accessibility principles, color must never be the sole channel conveying state or differences.

**Weak design:**
- Red line = error, green line = normal; legend says nothing else.
- p50/p95/p99 lines differ only by shades of one hue.
- Red/green status cell with no text.
- Log severity shown only by background color.

**Stronger design:**
- Clear legend text: `error_rate`, `request_rate`, `p95_latency`.
- Threshold values and units stated on axes/tooltips.
- Threshold breaches annotated/labeled.
- Text states: `HEALTHY`, `DEGRADED`, `ERROR`, `NO DATA`.
- Where panels support it, vary line style/width/point markers/series naming to distinguish series.

### 3.6. Do Not Rely on Numeric Contrast Checks Alone

Color pairs passing contrast against the background can still be indistinguishable from each other. Two lines of similar luminance may both stand out from the plot yet blur together in legends and overlaps. Perform **two distinct checks**:

1. Contrast of each element against its background.
2. Discrimination **among data elements themselves**.

Verify in grayscale or color-vision simulations where helpful. Do not treat simulators as automatic accessibility certification; pair them with user checks and clear text labels.

---

## 4. Typography, Font Size, and Information Density

### 4.1. Typographic Hierarchy

On operational dashboards, readers typically scan in this order:

1. Dashboard title, environment, time range.
2. High-level health KPIs: request rate, error ratio, p95 latency.
3. Panel titles and filter context.
4. Axis labels, legends, threshold markers.
5. Tooltips, table cells, log lines, span attributes.
6. Investigation instructions and data links.

Font sizes and weights must reinforce this order. Making everything equally large destroys rapid scanning.

### 4.2. Never Shrink Fonts Just to Cram a Panel

A wide Table with many columns is no excuse for microscopic text. Prefer:

- Keeping only decision-relevant columns.
- Short, meaningful column headers.
- Fewer decimal places.
- Explicit units.
- Ordering columns by importance.
- Adequate panel width/scrolling rather than squeezing every column onto one screen.
- Splitting panels by operational question.

### 4.3. Inspect Fonts Across Both Themes

When toggling themes, verify:
- Regular vs. bold weights remain clearly distinct.
- Secondary text (subtitles, timestamps, units) does not fade out.
- Digits 0, 6, 8 and characters I, l, 1 remain distinguishable.
- Diacritics (e.g., Vietnamese accents) render completely without clipping.
- Uppercase state labels remain legible and uncrowded.
- Icons/emojis accompanying states render consistently.

### 4.4. Testing Zoom and Window Sizes

Test at minimum:
- 100% browser zoom on standard desktop viewport.
- 125% or 150% zoom.
- 200% zoom for magnified readability where applicable.
- Narrow laptop/split windows.
- NOC/wallboard displays if applicable.

At each level, check whether titles/legends/axis labels clip, tooltips block lines, variable dropdowns overflow, tables scroll cleanly, and links remain clickable.

### 4.5. Units and Precision Are Part of Readability

A Stat showing `450` without ms or requests/s invites misinterpretation. Configure:
- Standard options → Unit.
- Sufficient Decimals for investigation needs.
- Display name showing service/operation.
- Tooltips exposing full precision when displayed numbers are rounded.

For example, `p95 latency 450 ms` beats `450`; `error ratio 1.8%` beats `0.018` if the panel does not explain fraction scale.

---

## 5. Reading Time Series Charts in Both Themes

### 5.1. Four Elements That Must Stay Visible

Every Time series panel must let viewers clearly see:
1. Curves/series.
2. Axes and units.
3. Gridlines sufficient for orientation.
4. Essential thresholds/annotations.

Overly heavy gridlines overpower data; overly faint gridlines make axis reading guesswork. Evaluate visual balance across all layers.

### 5.2. Avoid Multiple Series in Similar Shades

Suppose a panel plots:

~~~text
requests/s
errors/s
retries/s
timeouts/s
~~~

If all four curves use close shades of blue, on small displays they merge together. When color separation across both themes cannot be guaranteed:

- Use clear legend names.
- Split differing units into separate panels.
- Display only key series by default.
- Vary line width/point markers/line styles if supported.
- Use tooltips and table legends for exact values.
- Cap series count reasonably for panel dimensions.

### 5.3. Thresholds in Time Series

A threshold line typically has a color and vertical position. Color alone cannot tell readers whether the threshold is 500 ms or 1 s.

Example:
- p95 latency threshold: `500 ms`.
- Danger zone: `> 500 ms`.
- Tooltip records value and timestamp.
- Panel description links SLO or runbook.

Check threshold visibility in both light and dark themes, both near overlapping series and over area fills.

### 5.4. Area Fills Can Hide Details

Area fills help show volume, yet high opacity can:
- Hide gridlines.
- Obscure smaller curves underneath.
- Hide annotations.
- Create harsh neon blocks in dark theme.
- Wash out contrast of overlapping lines in light theme.

Lower fill opacity or switch to line-only when comparing multiple series. Never use opacity tricks instead of reducing dimensions.

### 5.5. Negative Values, Zero Lines, and Logarithmic Scales

For metrics spanning positive/negative values:
- The zero baseline must be clearly visible.
- Tick labels must not blend into gridlines.
- Tooltips must preserve negative signs.
- Log scales or secondary axes must be documented clearly to prevent misjudging magnitude.

Scale readability goes beyond color: tick labels, spacing, and units determine comprehension.

### 5.6. Tooltips During Investigation

Test tooltips when:
- Hovering near clustered series.
- Series carry long label-heavy names.
- Values have differing units.
- Cursor approaches panel edges.
- Browser zoom is high.
- Switching light/dark themes.
- Tooltips span many lines.

If tooltips cover the entire chart or have low-contrast text, adjust panel layout, legend placement, or series count.

### 5.7. Legends Are Chart Reading Maps

A solid legend includes:
- Meaningful series names.
- Colors matching lines.
- Current/min/max/mean values when genuinely helpful.
- Clear units and decimals.
- Zero truncation of distinguishing tokens.

Use contextual display names like `checkout-api — p95 latency`, while keeping shared global labels in variables or panel titles rather than repeating them on every legend row.

---

## 6. Stat, Gauge, and Bar Gauge: Large Numbers Must Carry Context

### 6.1. Stat: Big Numbers Lack Context by Default

Stat panels suit headline KPIs, yet need title, unit, time window, and data status. Example:

~~~text
Panel: 5xx error ratio
Value: 1.8%
Window: Last 5 minutes
Threshold: Warning >= 1%, Critical >= 5%
Service: checkout-api
Environment: production
~~~

Users should never have to decode red/green font color from memory to know what 1.8% represents.

### 6.2. Inspect Text Color and Background Color

Stats may color values or fill backgrounds based on thresholds. Verify:

- Does the value have sufficient contrast against the background?
- Does the title stay legible when threshold backgrounds change?
- Does threshold color look decorative rather than semantic?
- Is No data clearly separated from Healthy?
- Do value mappings create long labels that get clipped?
- Does the unit scale cleanly with the number?

### 6.3. Gauge and Bar Gauge Have Secondary Tracks

Gauges contain not just the filled arc/bar, but also the unfilled track/background, min/max ticks, name, and value. In dark theme, unfilled tracks may disappear; in light theme, filled segments may look washed out.

Verify:
1. Is the numeric value readable?
2. Is progress along the track clear?
3. Are min/max and units clear?
4. Are threshold markers visible?
5. Are adjacent gauges distinguishable?
6. Does it remain readable in black-and-white?

### 6.4. Never Equate “Green” with “Healthy”

A Stat may render green under threshold rules even when the query is stale. Confirming Healthy requires fresh data and sufficient coverage. Without data, display Unknown/No data instead of defaulting to green.

### 6.5. Pair Numbers and Words Instead of Icons Alone

A bare red tile leaves viewers guessing why it turned red. Clearer layout:

~~~text
STATUS: DEGRADED
Reason: p95 latency above 500 ms
Observed: 780 ms
Last sample: 14:08:32
~~~

Color accelerates scanning, while words and numbers confirm meaning.

---

## 7. Table: Rows, Columns, Cells, and Colored Statuses

### 7.1. Tables Should Read Without Requiring Tooltips

Tables typically hold breakdown details: service, instance, namespace, error count, p95 latency, health status. Readers should understand headers, values, and relationships without hovering.

Example:

| Service | Error Ratio | p95 Latency | Status |
| --- | ---: | ---: | --- |
| checkout-api | 0.3% | 220 ms | HEALTHY |
| payment-api | 2.1% | 780 ms | DEGRADED |
| inventory-worker | — | — | NO DATA |

Status is written explicitly in text. Color aids rapid scanning, never acting as the only signal.

### 7.2. Inspect Text Contrast in Cell Display Modes

Grafana Tables can style colored text, colored backgrounds, or gauge/gradient bars depending on version and field options. When coloring cell backgrounds:
- Measure text contrast against background **after thresholds apply**.
- Check text legibility on hover/row selection.
- Ensure negatives, nulls, and string mappings render cleanly.
- Avoid overly saturated cell backgrounds drowning out text.
- Even when cell color reflects value, **value and unit** must remain legible.

A cell styling that looks sharp in dark theme often fails in light theme if custom colors or overlays are used.

### 7.3. Column Widths and Ellipses

When service names or labels are long:
- Avoid narrow columns that truncate every service to `checkout-…`.
- Use titles/descriptions or tooltips to inspect full names.
- Drop secondary columns and move details into data links.
- Verify keyboard users can reach cell content/links where supported.

### 7.4. Alternating Rows and Gridlines

Tables use alternating row shading, dividers, and backgrounds. In dark theme, overly similar row shades make wide rows hard to track; in light theme, heavy borders turn tables into harsh grids.

Pick subtle separation that guides scanning without competing with numbers. Test with realistic row and column counts, not three toy rows.

### 7.5. Multi-State Tables

Never implicitly treat:
- `0` = HEALTHY.
- `null` = HEALTHY.
- `-1` = UNKNOWN colored identically to HEALTHY.
- Query error = NO DATA without explanation.

Ensure value mappings, No value, and thresholds never mask telemetry loss. Surface missing data transparently rather than giving false assurance.

---

## 8. Logs Panel: Text Density and Severity

### 8.1. Log Challenges Across Two Themes

Logs typically pack together:
- Dense lines and timestamps.
- Severity levels.
- Service names, labels, structured metadata.
- Long JSON payloads.
- Trace IDs / Span IDs.
- Search/filter term highlights.
- Data links to Tempo.

In dark theme, subtle color differences fade into the background. In light theme, pale text or light yellow search highlights can become nearly unreadable.

### 8.2. Never Read Severity by Color Alone

Example:

~~~text
2026-12-08T14:08:01Z  INFO   checkout-api  request accepted
2026-12-08T14:08:02Z  WARN   checkout-api  payment retry
2026-12-08T14:08:03Z  ERROR  checkout-api  payment timeout
~~~

Viewers see both severity text and event message. Where the UI colors ERROR lines, the text label must remain sharp in both light and dark modes.

### 8.3. Timestamps and Source Metadata

Verify:
- Timestamps have sufficient contrast and do not clip.
- Timezone/time format matches the dashboard.
- Service/namespace/pod labels do not fade out.
- Expanded metadata views avoid low-contrast text on background.
- Long log lines wrap or scroll sensibly.
- JSON keys/values stay distinct without relying solely on syntax colors.

### 8.4. Search and Filter Highlighting

When filtering `|= "timeout"`, highlighted `timeout` terms (if supported by the UI) must stay readable in both themes, even when:
- The line also carries severity coloring.
- Hover/selection alters background color.
- Text sits inside a JSON value.
- Viewed on small screens.

A yellow highlight behind white text quickly becomes unreadable. Do not just glance globally; try selecting and copying text to verify contrast.

### 8.5. Trace Links in Logs

Having a trace ID in log lines does not help investigation if the link is tiny or looks like plain text. Verify:
- Links have clear labels or interactive styling.
- Hover/focus clearly indicates interactivity.
- Clicking opens the right Tempo datasource/Trace ID.
- Viewers do not have to guess “blue text means clickable link”.
- Viewer permissions allow opening the target.

### 8.6. Never Hide No Data in Logs Panels

An empty Logs panel could mean no logs matched the filter, pipeline failure, or wrong time range. Empty states should distinguish “no matching logs” from “pipeline outage”, offering Explore and runbook links where useful.

---

## 9. Trace View: Reading Parent–Child, Duration, and Attributes

### 9.1. Traces Are More Than Colored Bars

A Tempo trace spans gateway, checkout-api, payment-api, and database. Timeline bars show duration and overlap, yet viewers also need:
- Operation names.
- Service names.
- Parent–child indentation.
- Start/duration values.
- Error Status.
- Attributes/Events.
- Trace ID and navigation.

If bar colors alone distinguish services, viewers struggle when colors look similar or shift across themes.

### 9.2. Selecting a Span in Light and Dark

Verify:
1. Selected span highlight/focus is unmistakable.
2. Name and duration remain readable.
3. Parent–child hierarchy stays clear.
4. Resource attributes / Span attributes have strong text contrast.
5. Events and status descriptions render clearly.
6. ERROR spans include text/icon labels beyond color.
7. Tooltips do not hide operation names when zoomed.
8. Data links back to logs remain recognizable and usable.

### 9.3. Span Status vs. Error Severity

In OpenTelemetry, Span Status can be UNSET, OK, or ERROR. Always check status code/description and HTTP/RPC attributes. A brightly colored span does not prove an error; color may denote service grouping or duration rather than failure.

Provide legends/context so viewers never confuse **service identity colors** with **error status colors**.

### 9.4. Parent–Child Relationships and Bar Length

Never treat bar length alone as proof of root cause. A long span may be waiting on a downstream call, sitting on the critical path, or wrapping child spans. Inspect numeric durations and related spans.

### 9.5. Sampling and Missing Traces

No traces found does not prove no requests occurred, because sampling, retention, ingestion, and context propagation apply. When Grafana displays empty trace search results, viewers must understand it means **No traces found** for the query, not Healthy service status.

---

## 10. Variables, Controls, Tooltips, and Data Links

### 10.1. Dashboard Variables

Common filters:
- `$environment`.
- `$service`.
- `$cluster`.
- `$namespace`.
- `$version`.

Across both light and dark themes, inspect labels, selected values, dropdown menus, search inputs, disabled states, and width. Never let a variable with 20 long values crowd out the dashboard title or time picker.

### 10.2. Multi-Value and All

When a variable selects multiple services or All:
- UI must clearly indicate broad scope.
- Panel titles/legends must reflect the expanded scope.
- Never rely solely on differing colors to separate services.
- Test dropdown scrolling and search under many choices.
- Check contrast of selected vs. unselected items.

### 10.3. Time Picker and Refresh

Viewers must easily read time range and refresh settings. Check:
- Absolute/relative range text.
- Dropdown menus.
- Refresh button and loading indicator.
- Timezone label.
- Icon/shortcut tooltips if present.
- Layout on narrow screens.

A non-refreshing dashboard can show stale numbers despite looking crisp; indicate freshness separately.

### 10.4. Hover Tooltips, Focus, and Keyboard Navigation

If an action appears only on hover, keyboard and touch users struggle. Where supported by Grafana/plugins, test:
1. Tabbing across controls.
2. Recognizing focus indicators.
3. Opening dropdowns via keyboard.
4. Activating links.
5. Reading tooltips/focus popovers.
6. Closing popovers and returning focus cleanly.

Never claim full keyboard accessibility merely because some controls accept Tab; test your live Grafana version and plugins.

### 10.5. Data Links and Dashboard Links

Links to Explore, logs/traces, runbooks, and other dashboards need:
- Destination-descriptive text.
- Visible interactive states in both light and dark.
- Clear distinction from plain static labels.
- Time range/service/environment preservation where needed.
- Correct target datasource or dashboard.
- No huge raw URLs breaking layout.

### 10.6. Annotations and Events

Annotations mark deploys, config changes, alerts, or incidents. Verify:
- Markers/lines do not blend into series.
- Annotation text has adequate contrast.
- Events are distinguishable beyond color alone.
- Tooltips display full timestamps, titles, and descriptions.
- Overlapping annotations remain individually inspectable.

---

## 11. Empty, No Data, Error, and Loading States

### 11.1. No Data Does Not Mean Healthy

States to distinguish clearly:

| State | Example | Representation |
| --- | --- | --- |
| Loading | Query running | Clear spinner/progress; never fake stale text as live data |
| No data | Query returned zero samples | High-contrast `NO DATA`/`Unknown` text |
| Query error | Datasource timeout or permission denied | Error message and troubleshooting hint |
| Stale | Latest sample too old | Last sample timestamp and `STALE` label |
| Partial | Some instances missing telemetry | Coverage indicator and missing list |
| Healthy | Fresh data, sufficient SLI/coverage | `HEALTHY` text and supporting metrics |

### 11.2. Avoid Default Green on No Data Panels

When Prometheus returns an empty vector, a Stat panel may show No data or custom text. Never set `No value = 0` with a green threshold below 1%, because absence of data is not a measured zero.

### 11.3. Error and No Data Must Look Different

A Loki query returning zero matches and a Tempo query failing with permission denied are different problems. Ensure:
- Empty states explain no matching results.
- Error states explain query failure.
- Links open Query inspector/Explore or runbook.

Test messages and colors in both themes; never show only a tiny red border without text.

### 11.4. Hover/Selected States Must Not Obscure Messages

On panels with overlays or custom Text panels, verify Loading/No data/Error messages are never washed out by panel backgrounds, hover highlights, or translucent fills.

---

## 12. Colors, Shades, and Discrimination

### 12.1. Data Palettes and Status Palettes Serve Different Purposes

- **Categorical colors:** distinguish series/services without implying good/bad.
- **Sequential colors:** show low-to-high magnitude.
- **Diverging colors:** show negative/positive spread around a baseline.
- **Semantic status colors:** flag normal/warning/critical/unknown.

Never use status colors arbitrarily to identify services, lest viewers mistake “red service” for “failing service”.

### 12.2. Do Not Insist on One Fixed Hex Code at All Costs

A fixed hex helps recognize a service across dashboards, yet may fail contrast in the opposite theme. To preserve cross-dashboard identity safely:
1. Pick palettes tested in both light and dark.
2. Keep display names and service labels consistent.
3. Test theme toggling with identical data.
4. Supplement with line styles, markers, or grouping as needed.
5. Rely on legends and tooltips for identity, not color alone.

### 12.3. Clear State Labeling Table

Example:

| State | Displayed Text | Supporting Color Only |
| --- | --- | --- |
| Normal | HEALTHY — p95 220 ms | Green |
| Warning | WARNING — p95 620 ms | Yellow/orange |
| Critical | CRITICAL — 5xx 8.2% | Red |
| No data | NO DATA — no recent sample | Gray/neutral |
| Query error | QUERY ERROR — datasource timeout | Distinct technical alert tint |

Never rely on red/green alone. Text and numbers must remain accurate across theme toggles, black-and-white prints, and poor displays.

### 12.4. Grayscale Check

Quick check:
- Capture the same dashboard in light and dark.
- View grayscale versions or color-vision simulations.
- Identify series, states, and thresholds **solely via labels and shapes**.
- If indistinguishable, add non-color cues or trim series count.

Grayscale is an evaluation aid, not a substitute for real user testing with accessibility needs.

### 12.5. Do Not Bold or Brighten Everything

If the entire dashboard screams with alert colors, viewers cannot prioritize actions. Reserve vivid emphasis for threshold breaches, errors, missing telemetry, and drilldowns; use calm neutrals for structural chrome.

Fewer meaningful colors consistently outperform busy, random palettes.

---

## 13. Other Visualizations Requiring Testing

### 13.1. Heatmap

Heatmaps encode intensity with color, such as request duration distribution over time. The main risk is background colors and low-intensity buckets blending together in one theme.

Check:
- Color scale includes a legend or colorbar explaining numbers.
- Low-value bins stay visibly distinct from empty/no-data areas.
- Bins expose tooltips with exact counts/values.
- Time axis, Y-axis buckets, and units are sharp.
- Empty cells never look like the lowest non-zero bucket.
- Palette maintains a meaningful luminance gradient across light/dark and grayscale.
- Log scales (if used) are noted in panel title/description.

### 13.2. Bar Chart and Histogram

For bar charts:
- Category labels stay legible.
- Bars have enough spacing/borders to separate cleanly.
- Missing bars are not misread as zero if data is absent.
- Zero/negative baselines are crisp.
- Tooltips display numbers and units.

For histograms:
- Bin labels and count/density semantics are clear.
- Faint gradients never make bars disappear.
- Comparing multiple distributions avoids opaque fills hiding overlaps.

### 13.3. State Timeline and Status History

These panels rely heavily on color—green for HEALTHY, yellow WARNING, red CRITICAL, gray NO DATA. Ensure:

- Every state has text labels, tooltips, or legends.
- Viewers see exact time windows and durations.
- Very brief state transitions remain inspectable.
- NO DATA and UNKNOWN are distinct.
- State colors remain separable in both themes.
- Green is never stretched across missing-sample gaps due to improper connect/interpolate settings.

### 13.4. Pie Charts and Proportions

Pie charts display shares, yet similar slice colors blur together—especially in dark theme with long legends. Prefer:
- Moderate category counts.
- Legends with names and percentages.
- Tooltips with exact values.
- Never relying purely on slice color to tell the story.
- Switching to a Bar chart when accurate comparison across many categories matters.

### 13.5. Text/Markdown Panels

Text panels often hold runbooks, links, guides, or written statuses. Verify:
- Clear heading hierarchy.
- Links distinguishable without relying solely on color.
- Inline code/monospace blocks and blockquotes maintain strong contrast.
- Markdown tables do not overflow narrow viewports.
- Custom HTML/CSS (if allowed) never hardcodes foreground/background colors that clash with either theme.
- Avoid raw HTML faking status tiles when dedicated panels support labels and thresholds natively.

### 13.6. Third-Party Panels

External panel plugins may ignore Grafana theme tokens or lag behind Grafana updates. Check:
- Plugin version and compatibility.
- Default colors in light and dark.
- Custom overrides.
- Responsive rendering.
- Tooltips and keyboard focus.
- No data/error states.
- Export/screenshot behavior if needed.

If a plugin fails theme compatibility, prefer core Grafana panels before writing brittle CSS workarounds.

---

## 14. Repeatable Light/Dark Test Matrix

### 14.1. Never Test Ad-Hoc by Intuition

“Looks fine on my machine” cannot be reproduced. Testing requires:
- Dashboard URL/UID and version.
- Grafana/plugin version where relevant.
- Viewer role.
- Theme.
- Viewport/zoom.
- Dataset and time range.
- Expected outcome.
- Observed evidence and defects.

### 14.2. Minimum Test Matrix

| Scenario | Light | Dark | Must Verify |
| --- | --- | --- | --- |
| Desktop, normal data | Test | Test | Titles, values, series, legends, thresholds |
| Desktop, alert states | Test | Test | Warning/critical separated by text and color |
| No data | Test | Test | NO DATA clear, not turned into Healthy |
| Query error | Test | Test | Readable error notice, distinct from empty state |
| Many series | Test | Test | Lines and legends distinguishable |
| Narrow screen | Test | Test | Variables, axes, tables, tooltips unbroken |
| 200% zoom | Test | Test | Essential text/controls not clipped |
| Long logs | Test | Test | Severity, timestamps, JSON, trace links |
| Complex trace | Test | Test | Parent–child, Resource, Events, Status |
| Hover/focus/selected | Test | Test | Tooltips, selected state, keyboard focus |
| Grayscale | Test | Test | Content understandable without relying solely on color |
| Screenshot/export | If used | If used | Output artifact stays legible |

Crucially, **run the identical data scenario in both themes**. Screenshotting light with healthy data and dark with alert data prevents proper comparison.

### 14.3. Test Data Should Cover All States

A useful test dataset includes:

~~~text
Service A: Healthy, p95 = 220 ms, error ratio = 0.2%
Service B: Warning, p95 = 620 ms, error ratio = 1.8%
Service C: Critical, p95 = 1200 ms, error ratio = 8.1%
Service D: No data, no recent samples
Service E: Stale, latest sample 20 minutes old
Service F: Query error, datasource timeout
Logs: INFO / WARN / ERROR, long JSON, trace_id
Traces: Multiple services, one ERROR span and one exception event
~~~

Values are illustrative only. In real tests, avoid injecting faults on production or capturing sensitive data in screenshots.

### 14.4. Hold Measurement Conditions Constant

When comparing before/after or light/dark:
1. Use the same dashboard version.
2. Lock time range, preferring absolute ranges for repeatability.
3. Keep variables identical.
4. Keep browser zoom and viewport identical.
5. Wait for all panels to finish loading; note any query errors.
6. Switch theme and reopen the same dashboard.
7. Capture matching views.
8. Log every discrepancy instead of cherry-picking the “nicest” screenshot.

If live data shifts rapidly, freeze the time range or use stable test datasources.

### 14.5. Combine Automated Tools with Visual Inspection

Contrast tools measure text/background pairs well, yet cannot automatically confirm:
- Whether series lines separate visually.
- Whether legends are overcrowded.
- Whether a Heatmap makes missing bins look like zero.
- Whether viewers spot trace links in Logs.
- Whether tooltips block charts under zoom.

Combine contrast measurements, visual checks, keyboard checks, and task-based user tests.

---

## 15. Testing Workflow Using Grafana Tools

### 15.1. Start from the Live Dashboard

1. Record Dashboard UID, folder, and owner.
2. Lock time range and variables.
3. Inspect core panels first: service health, latency, errors.
4. Switch to Light and log legibility issues.
5. Switch to Dark and log legibility issues.
6. Test Logs/Trace cross-signal navigation links if present.
7. Verify under Viewer role, not Editor mode alone.

### 15.2. When the Issue Is Series Color

In panel editor:
- Open Time series visualization options.
- Inspect Standard options → Color scheme.
- Inspect Field overrides or series-specific colors.
- Inspect line width, fill opacity, points, and legend.
- Test colors with strong contrast and separation on both backgrounds.
- Re-read the same time series/trace in light and dark.

Never alter a correct query just to work around a styling/color flaw.

### 15.3. When the Issue Is Thresholds

Inspect:
- Threshold values.
- Threshold mode (absolute/percentage where supported).
- Threshold colors.
- Background vs. text color mode.
- Value mappings.
- Unit and min/max.
- Threshold visibility in tooltips/annotations.

A threshold line sharp on dark yet faint on light may need a new color or line style—not a changed business threshold value.

### 15.4. When the Issue Is Labels

Inspect:
- Display name.
- Field labels/tags.
- Legend placement and width.
- Axis labels.
- Decimals.
- Panel title/description.
- Dashboard variables.

Making fonts larger will not fix meaningless series names like `A` and `B` when users do not know what they represent.

### 15.5. Use Query Inspector to Isolate Data Bugs

If a panel is blank or renders an unexpected zero:
1. Open Query inspector.
2. Inspect datasource request.
3. Verify whether response succeeded, returned empty, or errored.
4. Inspect data frames before transformations.
5. Compare query against dashboard variables.
6. Adjust color/no-value display only after verifying data semantics.

Never paint green over a query error or lost telemetry.

### 15.6. Inspecting Panel JSON / Provisioning

When dashboards are managed as code:
- Review diffs in color schemes/overrides/thresholds.
- Document the intent of custom colors.
- Retest on the deployed Grafana version.
- Verify plugin dependencies.
- Store screenshots/QA evidence alongside dashboard releases where appropriate.
- Never bypass review/authorization workflows when editing JSON.

A valid color code in JSON does not prove it meets contrast in the live rendered UI.

---

## 16. Triage Rules by Impact Severity

### 16.1. Priority Levels

| Level | Example | Recommended Action |
| --- | --- | --- |
| **P0 — Misleading conclusion risk** | NO DATA colored green as HEALTHY; critical line invisible | Block release or fix immediately before operational use |
| **P1 — Obscures key signal** | Error severity unreadable; threshold nearly invisible | Fix before promoting to primary dashboard |
| **P2 — Significant friction** | Overflowing legend, tiny table text, tooltip truncating info | Fix during UI polish cycle |
| **P3 — Cosmetic** | Uneven spacing, suboptimal secondary color still readable | Address after data and readability priorities |

Levels P0–P3 are an **illustrative triage convention**, not a built-in Grafana standard; teams may adapt their own severity models.

### 16.2. Fix the Root Cause

| Issue | Preferred Fix |
| --- | --- |
| Low text/label contrast | Pick higher-contrast foreground/background or theme-aware components |
| Two series look identical | Improve legend, color, line style/marker, or split panel |
| Unclear threshold | Add value/unit label, adjust rendering, color/opacity |
| Unreadable table cell status | Add status text, adjust cell background/text mode |
| Unclear log severity | Show severity text, refine colors and metadata layout |
| Hard-to-distinguish trace spans | Clarify span/service names, duration, selection/focus, tooltips |
| Overcrowded dashboard | Trim panels/series/columns, group by question |
| No data looks Healthy | Fix no-value semantics, mappings, query fallback |
| Hardcoded colors in Text panel | Switch to safe Markdown/theme-aware styling; remove custom CSS |
| Theme-broken plugin | Upgrade plugin or replace with core visualization |

### 16.3. Every Defect Needs Evidence

An actionable bug report includes:
- Dashboard/panel ID.
- Theme and viewport.
- Reproducible description.
- Screenshot (scrubbed of sensitive info).
- Contrast measurements if applicable.
- Impact on readability or decisions.
- Proposed fix.
- Light/dark retest results.

### 16.4. Never Fix Light and Break Dark

After every color, width, layout, or text change:
1. Check light.
2. Check dark.
3. Check hover/focus/tooltip.
4. Check mobile/zoom on the failing scenario.
5. Verify data and thresholds did not shift unexpectedly.

Theme-safe design is a **two-way verification loop**, not two disconnected edits.

---

## 17. Structured Test Report Example

### 17.1. Sample Results Table

| ID | Panel | Theme | Viewport | Condition | Result | Severity |
| --- | --- | --- | --- | --- | --- | --- |
| UI-01 | p95 latency | Light | Desktop | Pale yellow warning line blends into plot | FAIL | P1 |
| UI-02 | p95 latency | Dark | Desktop | Warning line clear, legend readable | PASS | — |
| UI-03 | Service status | Dark | Desktop | No data mapped to 0/Healthy | FAIL | P0 |
| UI-04 | Logs | Light | Laptop | Trace link visible only on hover | FAIL | P2 |
| UI-05 | Trace view | Dark | 150% Zoom | Event attributes unclipped | PASS | — |
| UI-06 | Variables | Light | Narrow viewport | Service dropdown overflows viewport | FAIL | P2 |

This table is a template. Verify real numbers and outcomes against live dashboards; never cite these rows as bugs in a specific Grafana version.

### 17.2. Sample Issue Description

~~~text
Issue: UI-01
Panel: p95 latency
Grafana dashboard: app-checkout / UID: illustrative
Theme: Light
Viewport: 1366 x 768
Browser zoom: 100%

Expected:
  p95 curve, 500 ms threshold, and legend clearly visible.

Observed:
  Pale yellow threshold line nearly blends into plot background.

Impact:
  Viewers may miss SLO threshold breaches.

Fix:
  Adjust color/line style and add 500 ms threshold label.

Retest:
  Light: PASS/FAIL
  Dark:  PASS/FAIL
~~~

### 17.3. Reporting Is Part of Dashboard Lifecycle

When dashboards are provisioned:
- Track issues in your team's issue tracker.
- Link to commit/change request.
- Record reviewer and retest date.
- Include the test matrix in release checklists.
- Scrub tokens, sensitive usernames, raw SQL, or customer details from screenshots.

### 17.4. Release Acceptance Criteria for On-Call Use

A dashboard passes UI verification when:
- Zero open P0/P1 defects affecting state interpretation.
- Every critical panel displays sharp text/units/thresholds in both light and dark.
- No data, stale, error, warning, and critical are identifiable without relying on color alone.
- Variables/tooltips/links work on at least one target operational viewport.
- UI edits did not alter underlying data or metric semantics.
- An on-call user reviewed at least one incident scenario.

---

## 18. Case Study 1 — p95 Latency Line Disappears in Light Theme

### Context

A `checkout-api` dashboard plots p50, p95, and p99 latency. In dark theme, the bright yellow p95 curve stands out clearly. In light theme, p95 nearly vanishes into the white background, especially near gridlines.

### Symptoms

- Tooltips still show exact p95 values at every timestamp.
- Legend lists p95 properly.
- Prometheus query returns no errors.
- Only visual visibility of the line degraded.

### Root Cause

A field override hardcoded a custom color tested only in dark theme.

### Remediation

1. Record series name, color override, line width, and fill opacity.
2. Measure line-to-plot contrast across both themes.
3. Choose a color legible on both backgrounds.
4. Increase line width or apply markers/line styles if supported.
5. Keep p50/p95/p99 legends and ms units clear.
6. Verify overlap zones between p95, p99, and the 500 ms threshold.
7. Retest light/dark over the identical time range.

### Pass Criteria

Testers can visually point out p95 and verify values via tooltips in both themes without relying on color memory.

---

## 19. Case Study 2 — No Data Stat Misread as Healthy

### Context

A “5xx error ratio” Stat panel configured No value = `0`. Threshold below 1% painted green. When the scrape target went down, the query returned zero datapoints yet the Stat showed `0` on a green background.

### Consequence

On-call believed error ratio was 0% while the service was actually unmonitored.

### Root Problem

Not just color: an empty response was converted into a zero carrying health semantics. In both light and dark, green reinforced the false conclusion.

### Remediation

1. Confirm empty query result in Query inspector.
2. Remove `No value = 0` fallback when lacking business justification.
3. Display explicit `NO DATA` or `UNKNOWN` text.
4. Show freshness and target coverage separately.
5. Apply Healthy green only to verified SLI values with fresh data.
6. Verify No data text in both light and dark themes.
7. Test with an actual zero-value sample to ensure it is not confused with No data.

### Pass Criteria

Valid zero and No data differ in **text and status**, not merely shade.

---

## 20. Case Study 3 — Area Fill Obscures Thresholds

### Context

A “requests/s” Time series uses heavy area fill. Warning threshold lines get partially hidden in light theme; in dark theme, saturated fills overpower smaller curves.

### Investigation

- Check fill opacity and gradient.
- Inspect panel/plot background contrast.
- Check threshold lines where curves cross.
- Open tooltips to verify numbers.
- Check legend and smaller curve colors.

### Remediation

- Lower fill opacity or switch to line-only.
- Label thresholds or add annotations stating numeric values.
- Move differently scaled series out of the panel.
- Verify line width and legend clarity.
- Retest peak and low-traffic windows, not just averages.

### Lesson

Aesthetic fills must never diminish visibility of numbers or SLO thresholds.

---

## 21. Case Study 4 — Table Status Illegible Due to Cell Background

### Context

A table lists Service, p95, and Status. `CRITICAL` cells have dark text on a dark red fill; `WARNING` cells have white text on pale yellow, nearly disappearing in light theme.

### Root Cause

Custom background colors ignored text-on-cell contrast and were tested only against normal rows.

### Remediation

1. Test with fixture rows covering HEALTHY/WARNING/CRITICAL/NO DATA.
2. Inspect every state background across both themes.
3. Adjust text/background mappings or switch display modes.
4. Keep explicit text status inside cells.
5. Check hover/selected row states.
6. Test narrow views and long service names.
7. Measure contrast on rendered cells.

### Pass Criteria

Every state stays readable in normal viewing, grayscale, and row selection.

---

## 22. Case Study 5 — Faint Log Severity and JSON Highlights

### Context

Logs panel shows INFO, WARN, and ERROR from Loki. In dark theme, severity text reads cleanly; in light theme, pale yellow WARN fades and gray JSON keys/values are hard to read.

### Investigation

- Compare text vs. background colors.
- Inspect actual selectors and log lines.
- Read ERROR and WARN lines without relying on color.
- Test keyword filter highlight `timeout`.
- Open expanded log details.
- Check trace ID links.

### Remediation

- Ensure severity labels remain visible text.
- Cut unnecessary decorative colors.
- Prioritize timestamp, service, and message legibility.
- Check highlight and JSON metadata contrast.
- Keep trace links clearly interactive.

### Lesson

Logs are text-dense; styling severity colors alone while neglecting typography leaves logs hard to read.

---

## 23. Case Study 6 — Colorful Yet Confusing Trace View

### Context

A Tempo trace traverses gateway, checkout-api, payment-api, and database. Viewers see colorful span bars yet cannot tell whether colors denote service, status, or duration.

### Investigation

1. Select root span and read service name.
2. Select child span and inspect Resource attributes.
3. Inspect Span Kind, duration, Events, and Status.
4. Trace parent–child indentation.
5. Open linked logs.
6. Switch light/dark to check selected span and tooltips.

### Remediation

- Keep operation/service names clear.
- Ensure selected state differs clearly beyond a faint tint.
- Show numeric duration and status description.
- Avoid implying errors via color if color encodes service identity.
- Test long traces with deep nesting and vertical scrolling.

### Lesson

Color requires legends or context; operation names, hierarchy, and numeric metrics remain primary evidence.

---

## 24. Case Study 7 — Unusable Dashboard at 200% Zoom

### Context

On a laptop, a dashboard has a long variable bar and many small panels. At 200% zoom, the `$service` dropdown overflows offscreen, legends truncate, and tooltips cover entire plots. Both light and dark suffer differently.

### Investigation

- Record viewport and zoom.
- Hold variables and time range fixed.
- Check scrollbars and dropdown placement.
- Test click/keyboard focus.
- Check titles, units, and tooltips.

### Remediation

- Trim non-essential variables from the main bar.
- Use concise variable names.
- Increase panel height / reduce legend density.
- Show fewer series by default.
- Split dashboards along the investigation flow instead of stuffing one page.
- Maintain drilldown links to detail dashboards.

### Lesson

Passing contrast ratios does not save a broken layout. Zoom testing is an essential part of accessibility QA.

---

## 25. Case Study 8 — Hardcoded Text Panel Colors Erase Text

### Context

A Text panel uses custom HTML/CSS to build a “service status” card with white text on a transparent background. Dark theme looks fine; light theme renders white text on light background nearly invisible.

### Root Cause

Custom styles skipped theme-aware tokens and assumed a dark backdrop.

### Remediation

1. Identify CSS/HTML hardcoding text or background colors.
2. Prefer native Markdown and theme-aware components.
3. If custom widgets are necessary, use official plugin theme APIs.
4. Never hack internal Grafana DOM selectors to switch theme colors.
5. Use meaningful text statuses and thresholds.
6. Test after deployment/provisioning in both light and dark.
7. Check screenshot/export rendering and Viewer access.

### Lesson

Custom widgets do not magically become theme-aware just because Grafana's outer shell adapts.

---

## 26. Lab Workflow A — Auditing a Dashboard in Light/Dark

**Objective:** produce a repeatable audit report for a Grafana application dashboard.

**Prerequisites:** a test dashboard containing at least one Time series, one Stat, one Table, and one Text panel; access to view both light and dark themes. If the primary dashboard lacks all panel types, use staging or an authorized copy.

### Steps

1. Record dashboard UID, Grafana version if known, time range, and service/environment.
2. Lock a fixed time range, e.g., an absolute window over test data.
3. Select Light theme in preferences.
4. Inspect titles, variables, and time picker.
5. Read every panel: value, unit, axis, legend, and threshold.
6. Open tooltips for a normal point and an above-threshold point.
7. Read Table rows covering HEALTHY, WARNING, CRITICAL, and NO DATA if data supports them.
8. Capture scrubbed evidence free of sensitive data.
9. Switch to Dark theme.
10. Repeat identical checks keeping time range and variables unchanged.
11. Log defects appearing in only one theme.
12. Fix one field color override or label at the root cause.
13. Retest both themes after the fix.
14. Record PASS/FAIL per component group.

### Practice Results Table

| Component | Light | Dark | Evidence |
| --- | --- | --- | --- |
| Titles and variables | PASS/FAIL | PASS/FAIL | Clear text, unclipped menus? |
| Time series | PASS/FAIL | PASS/FAIL | Series, legends, thresholds |
| Stat | PASS/FAIL | PASS/FAIL | Units, values, No data |
| Table | PASS/FAIL | PASS/FAIL | Headers, status cells, links |
| Tooltip | PASS/FAIL | PASS/FAIL | Hover/focus, complete content |
| Text panel | PASS/FAIL | PASS/FAIL | Clear text/links, no hardcoded backdrop |
| Data links | PASS/FAIL | PASS/FAIL | Opens accurate target |

**Pass criteria:** no important panel requires viewers to know colors beforehand to understand metrics, status, or investigation paths.

---

## 27. Lab Workflow B — Auditing Threshold Colors and WCAG Contrast

**Objective:** find and fix a real contrast flaw rather than merely noting “color looks faint”.

### Preparation

- Time series containing two or three series.
- One key threshold, e.g., 500 ms.
- Stat or Table with value-based state colors.
- Approved contrast measurement tool or browser devtools.

### Steps

1. Open Light theme, sample p95 line color and actual plot background color.
2. Measure with a contrast checker or inspect rendered pixels clearly.
3. Classify which labels/texts need text targets vs. graphical targets.
4. Measure text over threshold backgrounds—not just default panel backgrounds.
5. Repeat in Dark theme.
6. Log failing or low-separation pairs.
7. Tune color overrides, line width, fill opacity, or background mode.
8. Add `Threshold 500 ms` label and status text if missing.
9. Inspect grayscale capture to verify series separation.
10. Open tooltips to verify numbers remain accurate.
11. Retest both themes with values on both sides of the threshold.
12. Record screenshots and measured contrast ratios if using a tool.

### Pass Criteria

- Key text meets appropriate contrast targets.
- Essential lines/markers are visible and distinguishable.
- Alert states remain understandable without color.
- Business thresholds and queries were not altered just to “look prettier”.

---

## 28. Lab Workflow C — Auditing Logs and Traces in Both Themes

**Objective:** ensure cross-signal incident investigation stays legible from dashboards to Explore and Tempo.

### Test Data

A valid test request containing:
- Response latency metric.
- Logs spanning INFO/WARN/ERROR.
- Linked Trace ID/Span ID.
- Multi-service trace with a safe staging ERROR span.
- Zero sensitive information in illustrative payloads.

### Steps

1. Select Light theme and open the application dashboard.
2. From the Logs panel, open Loki Explore.
3. Read timestamp, severity, service name, and message.
4. Filter a keyword and inspect highlight visibility.
5. Expand a long JSON log and inspect key/value contrast.
6. Follow trace ID to Tempo trace view.
7. Identify root span, child spans, Resource, Events, and Status.
8. Open tooltips or span details with long content.
9. Test data links from span back to logs if configured.
10. Switch to Dark theme and repeat.
11. Test 150% zoom while reading logs/traces.
12. Log issues with colors, clipping, selection, or link visibility.
13. Fix appropriate panels/fields/plugins if authorized; never alter underlying data to hide UI bugs.

### Pass Criteria

Testers read severity, timestamp, service, Trace ID/Span ID, operation name, duration, and Span Status clearly across both themes; drilldown actions work end-to-end.

---

## 29. Lab Workflow D — Testing No Data and Query Errors

**Objective:** ensure light/dark themes never turn missing telemetry into Healthy status.

### Scenarios

- Healthy: data present and within threshold.
- Warning/Critical: data present and above threshold.
- No data: query returns zero datapoints.
- Stale: data older than freshness requirement.
- Partial: subset of services/instances missing data.
- Query error: datasource/query fails.

### Steps

1. Create a `Service health` Stat on a staging dashboard.
2. Label Healthy/Warning/Critical/Unknown clearly.
3. Run a test query with valid samples.
4. Inspect Healthy and above-threshold states in Light theme.
5. Apply an empty selector to verify No data.
6. Confirm No value text is not `0`.
7. Test stale/partial fixtures if available.
8. Trigger a safe query error (e.g., syntax error in a test dashboard).
9. Confirm error notice differs from No data.
10. Switch to Dark theme and repeat.
11. Verify value mappings and thresholds never color No data green.
12. If the dashboard has alert rules, verify No Data/Error handling per runbook and policy.
13. Retest after adjusting colors/thresholds/No value.
14. Restore the valid query and log results.

### Pass Criteria

Viewers distinguish **data-confirmed** states from **insufficient-evidence** states regardless of theme.

---

## 30. Comprehensive Scenario Exercise

### Prompt

You are asked to review the `payment-api` dashboard after an organization-wide Grafana upgrade. Some users report it reads fine in dark theme yet fails in light theme. The dashboard includes:

- Time series p50/p95/p99 latency.
- Stat error ratio and request rate.
- Table by service instance.
- Loki Logs panel.
- Link to Tempo traces.
- Text panel containing runbook guidance.
- Variables `environment`, `service`, `cluster`.
- A panel showing `No data` due to a metrics sampling/collection gap.

**Tasks:**

1. Build a test matrix covering Light/Dark and two viewports.
2. Identify at least 5 high-risk spots for contrast or misinterpretation.
3. Propose non-color-dependent representations for thresholds, NO DATA, and ERROR.
4. Separate data/query issues from UI issues.
5. Write one issue report using the template in section 17.2.
6. Define release acceptance criteria before returning the dashboard to on-call use.

### Suggested Answer

A strong response should:
- Flag threshold lines, Stat text/background, Table cell status, Loki severity/highlights, and Text panel CSS as primary risks.
- Check labels/units, tooltips, theme switching, zoom, viewports, keyboard focus, and links.
- Use Query inspector to separate No data from Query error.
- Display explicit text `NO DATA`, `QUERY ERROR`, `DEGRADED` instead of color alone.
- Measure contrast against live backgrounds and fix via field overrides/panel settings.
- Retest both themes, not only the failing theme.
- Include scrubbed screenshots/notes, owner, and PASS/FAIL status.

---

## 31. Self-Check Questions

### Question 1 — Testing Scope

Why must a dashboard readable in dark theme still be tested in light theme?

### Question 2 — Theme Preferences

Is Grafana theme always stored inside the dashboard JSON?

### Question 3 — Color Overrides

Why can a hardcoded field color override cause trouble when themes change?

### Question 4 — Contrast

Which factors determine the contrast ratio between two colors?

### Question 5 — WCAG for Normal Text

What is the common AA reference contrast target for normal text?

### Question 6 — WCAG for Large Text

What is the common AA reference contrast target for large text?

### Question 7 — Graphics and UI

What non-text reference threshold typically applies to essential graphical elements?

### Question 8 — Color Alone

Why is using red/green alone for error/normal insufficient?

### Question 9 — Two Similar-Colored Series

What ways besides changing hue can distinguish two series?

### Question 10 — Tooltips

Why test tooltips in both themes and narrow viewports?

### Question 11 — Gridlines

How do overly heavy or overly faint gridlines affect charts?

### Question 12 — Units

Why does the number 450 in a Stat need a unit?

### Question 13 — Thresholds

How should a 500 ms threshold be presented beyond line color?

### Question 14 — Area Fill

How can high fill opacity hurt readability?

### Question 15 — Table Status

Where can colored cell backgrounds introduce contrast failures?

### Question 16 — Log Severity

What risk arises when logs distinguish INFO/WARN/ERROR solely by color?

### Question 17 — Trace View

Why isn't span bar color enough to conclude a span failed?

### Question 18 — No Data

Should `No value = 0` be colored green via thresholds when a query returns no data?

### Question 19 — Error vs. No Data

How should Query error differ visually from No data?

### Question 20 — Data Links

Should links be identifiable solely by blue color?

### Question 21 — Variables

What should you inspect on dropdowns at 200% zoom?

### Question 22 — Zoom

Is passing contrast ratios enough to declare a dashboard accessible at high zoom?

### Question 23 — Grayscale

What problems does grayscale testing catch?

### Question 24 — Custom CSS

Why can hardcoding white text in a Text panel make content vanish?

### Question 25 — Screenshots

Why capture identical time ranges and variables when comparing Light/Dark?

### Question 26 — Query Inspector

When a panel is blank, what does Query inspector help separate?

### Question 27 — Heatmap

How should empty regions be distinguished from low-intensity regions?

### Question 28 — Priority

What priority level in the illustrative triage model applies when NO DATA is colored green as HEALTHY?

### Question 29 — Retest

After fixing a threshold color in Light theme, what must you do next?

### Question 30 — Completion Evidence

What minimum evidence should a UI audit report include?

---

## 32. Reference Answers

1. Because the same color/text/plugin yields different contrast across backgrounds, and viewers use different theme preferences.
2. No. In many deployments theme is a user/profile preference or UI setting, while dashboard JSON defines panels and queries.
3. Fixed colors ignore theme tokens, so they can pop on one backdrop yet vanish on the other.
4. Relative luminance of rendered foreground/background pairs, including opacity/overlays and UI states.
5. **4.5:1** for normal-size text under common WCAG AA targets.
6. **3:1** for large text under common WCAG AA targets.
7. **3:1** for essential UI components/graphics under applicable non-text contrast criteria.
8. Colorblind viewers may not see the difference; text, units, labels, or patterns are required.
9. Clear legends, display names, line width/style, points/markers, splitting panels, or reducing series count.
10. Tooltips can suffer low text contrast, clipping, or cover underlying data under zoom/narrow viewports.
11. Heavy gridlines overpower curves; faint gridlines erase value reference points.
12. 450 could mean milliseconds, seconds, or another quantity; units anchor meaning.
13. Label `Threshold 500 ms`, include units, annotations, or tooltips explaining the limit.
14. Can obscure gridlines, annotations, and smaller curves; creates overly bright or muddy overlaps.
15. Text may blend into threshold cell backgrounds, and selected/hover states alter final colors.
16. Users can miss warnings or confuse severities, especially in the opposite theme or grayscale.
17. Color may encode service grouping only; inspect Span Status, operation, duration, attributes, and Events.
18. No. Empty results are not zero samples; show No data/Unknown and check telemetry health.
19. No data means no matching samples/rows; Query error means execution failed, requiring dedicated messaging and handling.
20. No. Links need recognizable text/indicators, clear hover/focus states, and clear destinations.
21. Menu width/overflow, search input, selected-item contrast, focus, operability, and layout stability.
22. No. Text/legends/tooltips may clip or controls break even with high contrast.
23. Catches cases relying solely on hue to distinguish series, states, or thresholds.
24. White text disappears on light backdrops if the panel/HTML background is transparent or theme-switched.
25. Ensures visual differences reflect theme styling rather than shifting data, time, or filters.
26. Successful-yet-empty queries, null/zero values, query failures, and pre/post transformation differences.
27. Use clear legends/colorbars, tooltips, labels, and empty states so missing bins never resemble the lowest tier.
28. **P0** in the illustrative triage model, because it leads users to conclude a service is healthy without evidence.
29. Retest Dark, Light, hover/tooltip, all warning states, and the failing viewport/zoom.
30. Dashboard/panel, theme, viewport/zoom, dataset/time range, expected/observed, impact, screenshots/contrast if needed, fix, retest status, and owner.

---

## 33. Pre-Publish Dashboard Checklist

### Theme and Test Conditions

- [ ] Same dashboard/time range/variables tested in Light and Dark.
- [ ] Tested with Viewer role, not Editor alone.
- [ ] Recorded Grafana/plugin version where needed for reproduction.
- [ ] Tested on desktop and appropriate narrow viewports.
- [ ] Tested at high zoom for critical regions.
- [ ] Checked screenshot/export quality if images are used in workflows.

### Typography and Contrast

- [ ] Titles, numbers, units, axis labels, and legends readable in Light/Dark.
- [ ] Primary text meets appropriate contrast targets (4.5:1 reference).
- [ ] Large text meets appropriate targets (3:1 reference).
- [ ] Essential UI/non-text graphics meet applicable contrast targets.
- [ ] No faint low-contrast gray text on light or dark backgrounds.
- [ ] Diacritics and service names render without clipping.
- [ ] Text panels avoid hardcoded colors breaking in one theme.
- [ ] Hyperlinks and focus indicators remain recognizable.

### Time Series and Charts

- [ ] Overlapping series stay distinguishable.
- [ ] Legends show names and units without clipping essential info.
- [ ] Axes, gridlines, and zero baselines have appropriate emphasis.
- [ ] Thresholds have labels/values/units, not just colored lines.
- [ ] Area fills do not obscure series or annotations.
- [ ] Tooltips read cleanly on hover and narrow viewports.
- [ ] Heatmaps have colorbars/tooltips, keeping missing distinct from low intensity.
- [ ] Charts never rely solely on color to encode status.
- [ ] Tested grayscale or color-vision simulations where relevant.

### Stat, Gauge, and Table

- [ ] Stats show title, unit, time window, and context.
- [ ] Threshold backgrounds preserve value/title contrast.
- [ ] Gauge filled/unfilled/threshold segments stay distinct.
- [ ] Table headers and cells read cleanly across both themes.
- [ ] Status cells show HEALTHY/WARNING/CRITICAL/NO DATA text.
- [ ] Long names do not truncate past recognition.
- [ ] Hover/selected rows preserve readable text.

### Logs, Traces, and Interactions

- [ ] INFO/WARN/ERROR severities include clear text.
- [ ] Log timestamps, services, metadata, and JSON stay readable.
- [ ] Search/filter highlights do not obscure log messages.
- [ ] Trace span names, durations, Resource, Events, and Status stay readable.
- [ ] Service colors are never confused with error status.
- [ ] Variables, time picker, links, and dropdowns do not overflow layout.
- [ ] Data links to Loki/Tempo/Explore are clearly interactive.
- [ ] Keyboard focus and popups/menus tested where UI supports them.

### No Data, Alerts, and Presentation Integrity

- [ ] No data kept distinct from true zeros.
- [ ] Query errors kept distinct from No data.
- [ ] Stale/Partial/Unknown clearly labeled when present.
- [ ] Null/empty never mapped to HEALTHY via value mappings.
- [ ] Loading states never mistaken for live data.
- [ ] Thresholds/value mappings reflect accurate semantics.
- [ ] No fixed colors distort meaning after theme switching.

### Release, Provisioning, and Evidence

- [ ] P0/P1 defects per team policy resolved or blocking release.
- [ ] Every change retested in Light and Dark.
- [ ] Issue reports include expected/observed, theme, viewport, and impact.
- [ ] Screenshots scrubbed of sensitive details.
- [ ] Dashboard JSON/provisioning preserves metric/query semantics.
- [ ] Third-party plugins tested on target Grafana version.
- [ ] On-call engineer or representative Viewer walked through at least one investigation flow.

---

## 34. Summary and Official References

A Grafana dashboard readable in both **light and dark themes** satisfies three requirements simultaneously:

1. **Visible:** text, series, thresholds, states, and controls hold sufficient contrast across background/opacity/hover shifts.
2. **Understandable:** values include clear labels, units, legends, thresholds, and states; never relying on color alone.
3. **Actionable:** variables, tooltips, Logs/Trace links, focus, and drilldowns remain usable on real viewports.

Key reminders:

- **Test both Light and Dark** using identical datasets and time ranges.
- **WCAG contrast ratios** offer measurable targets; pair them with series discrimination, semantic color, and layout checks.
- **Time series** need clear series, axes, legends, thresholds, fill opacity, and tooltips.
- **Stat/Gauge/Table** need text-backed numbers and statuses without low-contrast text/backgrounds.
- **Loki Logs and Tempo Traces** need readable timestamps, severities, operations, Resource, Events, Status, and links.
- **No data, Query error, Stale, and Partial** must appear distinctly without painting Healthy green over absent data.
- **Custom CSS, fixed colors, and plugins** are top theme-breakage risks; prefer supported theme-aware rendering.
- **Matrix testing, evidence, and retesting** keep dashboards reliable across upgrades and provisioning.

Recommended workflow:

**Select data scenario → lock time range/variables → test Light → test Dark → measure/inspect contrast and states → fix fields/panels → retest both themes → record acceptance.**

### Official References

- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/)
- [Grafana — Configure dashboard preferences](https://grafana.com/docs/grafana/latest/administration/user-management/user-preferences/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Bar gauge visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-gauge/)
- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/)
- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/logs/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Alerting fundamentals](https://grafana.com/docs/grafana/latest/alerting/fundamentals/)
- [W3C — Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/)
- [W3C — Understanding Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
- [W3C — Understanding Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)
- [W3C — Understanding Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)

**Note:** UI layouts, visualization options, and documentation URLs may change across Grafana versions. Before editing production dashboards, verify against your deployed version and review/provisioning workflows.
