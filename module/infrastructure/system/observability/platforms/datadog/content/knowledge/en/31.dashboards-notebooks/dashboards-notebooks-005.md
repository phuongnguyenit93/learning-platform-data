# Formulas, Units, Axes, and Display Thresholds

A Datadog dashboard can display accurate data yet still lead viewers to the wrong conclusion if formulas, units, axes, or color thresholds do not match. A duration value displayed as `500 ms` might still be threshold-evaluated in nanoseconds; a steeply rising line might come from a tightly cropped axis; a green ratio might average request sets of vastly different sizes.

This lesson belongs to the **Dashboards and Notebooks** chapter and guides connecting queries with presentation so infrastructure and application metrics can be interpreted clearly. All `lab.*` metrics, numbers, thresholds, and scenarios in this article are fabricated. They serve configuration learning; this article does not create dashboards, modify organization-wide metadata, alter monitors, or submit data to Datadog.

## 1. Go from Question to Displayed Value

Define a widget by both its calculation and how it is read. Saying "latency under 500" is incomplete unless you know which latency, which unit, how it is aggregated, and over what interval.

```mermaid
flowchart TD
    A[Data source and measurement meaning] --> B[Filters and grouping]
    B --> C[Time and space aggregation]
    C --> D[Formula on query results]
    D --> E[Numeric value of result]
    E --> F[Unit formatting and precision]
    E --> G[Axes, bounds, and markers]
    E --> H[Display threshold rules]
    F --> I[Operator interpretation]
    G --> I
    H --> I
```

This diagram is a mental model, not a claim that every widget and data source executes steps in an identical technical pipeline. The point to preserve is that calculation, formatting, and rules must all describe the same quantity.

Before tweaking the UI, answer:

| Decision | Example clear answer |
|---|---|
| What is being measured? | Duration of the last operation on a lab worker |
| Which dataset? | `env:lab`, `service:checkout`, `host:worker-a` |
| How is it aggregated? | Query isolates one host; query value uses `last` over 30 minutes |
| Which unit does the numeric result use? | Nanoseconds if no numeric conversion formula is applied |
| Which unit does the viewer read? | Milliseconds via appropriate formatter |
| What do thresholds mean? | Lab reference marks of 300 ms and 500 ms |
| What was verified? | Hypothetical values below, at, and above the mark |

Steps to configure queries and arithmetic in the graph editor are described in [Querying](https://docs.datadoghq.com/dashboards/querying/). After adding a formula or changing a reducer, re-read the widget description; an old alias may no longer hold true.

## 2. Lab Data Contract Enables Hand-Checking Units

Suppose the following metrics exist:

| Fabricated metric | Assumed type and unit | Meaning |
|---|---|---|
| `lab.checkout.requests` | COUNT | Completed requests per submission interval |
| `lab.checkout.errors` | COUNT | Failed requests within the matching request set |
| `lab.worker.last_duration_ns` | GAUGE, nanoseconds | Duration of the last operation reported by a worker |
| `lab.worker.memory.used_bytes` | GAUGE, bytes | Memory used on the worker |
| `lab.worker.memory.capacity_bytes` | GAUGE, bytes | Memory limit on the same worker |
| `lab.worker.cpu_pct` | GAUGE, 0–100 percent | CPU percentage of the worker |

Metrics have `env`, `service`, `host`, and needed tags designed in. Do not assume two metrics sharing tag names measure the exact same set of entities; verify each metric's actual scope.

COUNT in this lesson is interval generation, not a cumulative counter since process startup. Gauge duration is the value of the last reported operation, not a distribution of all requests, and cannot be used to derive p95.

A hypothetical duration sample:

```text
250000000 ns = 250 ms = 0.25 s
500000000 ns = 500 ms = 0.50 s
750000000 ns = 750 ms = 0.75 s
```

Expressions in formula inputs use editor numeric syntax, such as `a / 1000000`, without digit grouping separators common in prose formatting. These known sample numbers help catch off-by-a-thousand or off-by-a-million bugs before on-call engineers rely on a widget.

## 3. Write Formulas from Clear Queries

In the graph editor, queries are assigned letters like `a`, `b`. You can add arithmetic with `+`, `-`, `*`, `/`; `minimum()` and `maximum()` compare two queries point by point. Current docs use those two function names for arithmetic comparison, distinct from `min`/`max` aggregations. See [Advanced graphing](https://docs.datadoghq.com/dashboards/querying/#advanced-graphing).

Example for one worker:

```text
a = avg:lab.worker.memory.used_bytes{env:lab,service:checkout,host:worker-a}
b = avg:lab.worker.memory.capacity_bytes{env:lab,service:checkout,host:worker-a}

Formula: 100 * a / b
```

`a =` and `b =` are notation explaining how to set up two queries, not literal text to paste together into one metric query box. Enter each query separately, then enter the formula in the formula field.

If `a = 800000000` and `b = 1000000000`, the numeric result is `80`. This quantity is designed to be read as 80%, with a formatter that does not multiply by 100 again. If using `a / b`, the numeric result is `0.8`; you then need formatting and threshold conventions suited to fractions.

You can hide underlying queries from the chart to display only the formula output; hidden queries still participate in calculations. Do not delete a query referenced by a formula simply because you do not want its line shown. Docs also note that formulas are not assigned letters like queries for further arithmetic chaining between formulas; write expressions based on the needed queries.

For example, to add a hypothetical 5 percentage-point offset to memory percent:

```text
100 * a / b + 5
```

Do not assume a formula aliased as `Memory percent` becomes a variable name usable in another formula. Aliases help readers; they do not replace editor query syntax.

Use parentheses so expressions state intent clearly:

```text
100 * (a - b) / b
```

This is the relative change against `b`, different from `100 * a - b / b`. Do not keep a short expression merely because it runs; the calculation must read cleanly in words.

## 4. Check Dimensionality Before Setting Units

Dimensionality shows which quantities an operation combines. It helps catch formulas that produce plausible-looking numbers with no operational meaning.

| Expression | Possible meaning with valid inputs | What must be confirmed |
|---|---|---|
| `used_bytes / capacity_bytes` | Fraction of memory used | Same entity, time, unit, and positive denominator |
| `errors / requests` | Failed request ratio | Errors belong to counted requests |
| `bytes / seconds` | Bytes per second | Numerator is byte volume for that exact duration |
| `current - baseline` | Absolute difference | Both sides share unit and comparison scope |
| `100 * (current - baseline) / baseline` | Relative percentage change | Baseline is meaningful and non-zero |

Adding CPU percent to requests/sec does not create a self-explanatory "health score." If an organization needs a composite index, it must define normalization, weights, and meaning explicitly; an ad-hoc dashboard formula does not acquire those properties automatically.

Bytes and bits both describe data but differ by a factor of eight. Duration and Unix timestamps can both be expressed in seconds yet are different quantities: when an event occurred is not how long the event took. Renaming a label does not make them equivalent.

For CPU, a system may report a 0–1 fraction, 0–100 percentage, or core-based utilization. Verify the metric's real data contract before applying a 0–100 axis or an 80 threshold. Having `cpu` in the name is not enough to determine the value scale.

## 5. Scope and Aggregation Order Determine Ratios

Two queries can share a unit yet differ in scope. Dividing production errors by all-environment requests yields a purposeless ratio even though both queries return data.

A fabricated error example across two intervals:

| Interval | Requests | Errors | Error rate |
|---|---:|---:|---:|
| A | 1,000 | 10 | 1% |
| B | 10 | 5 | 50% |

The average of the two rates is 25.5%. The error rate of total requests across both intervals is:

```text
100 * (10 + 5) / (1000 + 10) ≈ 1.485%
```

If the question is the window-wide error rate, divide total errors by total requests. If the question is the per-interval rate progression, keep the per-interval rate series and note the aggregation method. Changing widgets or aliases does not make the two calculations equal.

For COUNT metrics, you may need counts or rates depending on purpose. Datadog provides `as_count()` and `as_rate()` which affect time aggregation; see [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/). Do not sum a requests/sec series and call the result total requests while ignoring interval length.

When grouping by host or region, keep numerator and denominator group sets compatible. Do not assume a formula automatically knows how to pair a service in the numerator with a host in the denominator. Inspect returned groups and test on cases with known answers.

For query values, the window-wide reducer is an additional choice. `avg`, `max`, `sum`, and `last` over a formula series answer different questions; note the reducer in the description if readers might mistake it for the period-wide total ratio.

## 6. Zero Denominators, Missing Data, and Rounding Require Explicit Decisions

A division must distinguish at least three cases:

| Input | Possible meaning | Presentation to consider |
|---|---|---|
| Errors = 0, requests > 0 | Requests were counted and none failed in that set | 0% rate grounded in data |
| Errors = 0, requests = 0 | No traffic in interval | Do not automatically interpret as all requests succeeded |
| One query has no points | Missing telemetry, unmatched filter, or delayed data | Indicate lack of matching data |

Do not inject a 0 or force a minimum denominator of 1 just to keep graphs continuous without accepting the new meaning. For example, dividing errors by a denominator clamped to at least 1 alters calculations at low-denominator points; that is not a neutral fix for missing data.

Options for handling missing/zero values also depend on sources and editor functions. Test real behavior in a lab instead of assuming every case displays `0`, `N/A`, or the same error.

Display precision makes a difference too. A value of 0.049% rounded to one decimal place can read as 0.0%. It is still non-zero. Pick precision to match needed distinctions and inspect tooltips/detailed values when checking near a threshold.

Formulas should preserve needed calculation precision; rounding for readability belongs in formatting where supported. Do not round early and use that rounded result to conclude a technical threshold was met.

## 7. Distinguish Base Unit, Formula Result, and Display Unit

Record three layers separately:

1. **Base data unit:** does `250000000` measure nanoseconds, bytes, or count?
2. **Formula result unit:** if dividing nanoseconds by one million to convert to milliseconds, the new numeric result is `250` ms.
3. **Display formatting for viewers:** formatters can display a duration in ms or s by configuration without altering source samples.

Datadog automatically picks readable formatting when a metric unit is known; without a unit, large numbers may format with k/M/G prefixes. Thus `3G` does not automatically prove the quantity is 3 gigabytes. See [Metrics Units](https://docs.datadoghq.com/metrics/units/).

In the lab duration example, the same duration can be presented in two designs:

| Design | Numeric value before formatting | Result unit | Viewer reads |
|---|---:|---|---|
| Keep base query and configure formatter properly | 250000000 | ns | 250 ms |
| Formula converts number then configure result unit properly | 250 | ms | 250 ms |

Both designs can display `250 ms`, yet the numeric values used to configure matching rules are not the same by default. Document the choice so later editors do not divide a second time.

Changing an alias to `Duration (ms)` only renames the label. It does not prove nanoseconds were converted to milliseconds. Conversely, dividing numbers to ms while leaving the result configured as ns causes the formatter to read a completely different duration.

## 8. Unit Override: Choose Labels and Scale Based on Actual Output

Unit override lets you customize a widget's unit and pick a fixed scale instead of autoscaling. Custom units provide context for unitless numbers; custom units do not autoscale along a recognized unit family. See [Customize your visualizations with unit override](https://docs.datadoghq.com/dashboards/guide/unit-override/).

In a duration table, autoscaling might produce cells reading ms, s, or min. This helps when values span orders of magnitude. If the goal is rapid comparison down a column, a fixed scale like milliseconds can be more convenient as long as numbers stay readable.

Fabricated example:

| Duration | Autoscale reading likely chosen | If standardized to ms scale |
|---|---|---:|
| 0.25 s | 250 ms | 250 ms |
| 1.5 s | 1.5 s | 1500 ms |
| 90 s | Appropriate minute/second format | 90000 ms |

This table illustrates scale selection reasoning, not exact formatter strings for every widget. Check the preview of the widget you are configuring.

If a result is a business count, custom units like `orders` or `attempts` can be clearer than an unlabeled number. Apply the label only when the query actually counts that entity. A log event containing the word "order" does not automatically equal one order, because a single order can emit multiple logs.

Distinguish edit scopes:

- Changing unit override on one widget affects only that widget's presentation.
- Changing a metric's unit metadata can affect how many places interpret the same metric.
- Changing emission pipelines/code alters how data is sent or its measurement meaning.

For this lab, prefer local configuration needed to understand the widget. If real source metadata is wrong, record the cause and owner; do not change org-wide settings just to make one tile look neat.

## 9. Percent, Fraction, and Conversion Factors Must Be Consistent

A ratio can be stored as a fraction or a percentage. Both are valid if formula, formatter, and thresholds agree.

Example with errors = 2, requests = 100:

```text
Fraction:  2 / 100       = 0.02
Percent:   100 * 2 / 100 = 2
```

To read 2%, choose formatting suited to the numeric representation produced. Do not multiply by 100 in a formula and also apply settings that scale by 100x again without checking. Nor label `0.02` as `%` and assume viewers are reading 2%.

Use fixtures 1/100, 50/100, and 100/100 to verify expected outputs of 1%, 50%, and 100% respectively. Record the pre-formatted numeric result too, since a `%` symbol on screen does not fully explain the math.

When targeting percentage change, distinguish it from percentage points:

```text
Error rate from 2% to 3%:
  Absolute difference: +1 percentage point
  Relative change:     (3 - 2) / 2 * 100 = +50%
```

Label **Increased by 1 percentage point** differently from **Increased by 50% vs. baseline**. Do not use "increased by 1%" for both because readers can interpret them differently.

A basic conversion table helps verify formulas:

| Conversion | Numeric operation if done via arithmetic |
|---|---|
| ns to ms | Divide by 1000000 |
| ms to s | Divide by 1000 |
| bytes to bits | Multiply by 8 |
| bytes to MiB | Divide by 1048576 |
| fraction to percent number | Multiply by 100 |

Decimal MB and binary MiB do not share the same factor. Pick the symbol matching the factor used; do not divide by 1048576 and label the unit MB if MiB was intended.

For counts/rates, a suffix does not perform time integration. Requests/sec must be processed with the appropriate interval if calculating request volume; changing the text `requests/s` to `requests` does not perform that calculation.

## 10. Linear Axes, Zero Baselines, and Viewports

Datadog timeseries allow configuring min/max, scale, and include-zero options. See [Timeseries Widget — Y-axis controls](https://docs.datadoghq.com/dashboards/widgets/timeseries/#y-axis-controls).

On a linear axis, equal distances represent equal value differences. Choose bounds to fit the question rather than just making lines look dramatic.

Example of lab CPU rising from 70% to 75%:

| Axis bounds | What viewers tend to perceive |
|---|---|
| 0–100 | Extent of change across the full percentage scale |
| 69–76 | Small fluctuations stand out, though the line may appear to surge steeply |

No single range is automatically right for every purpose. Tight bounds help analyze small variations if axis labels are clear; 0–100 bounds help read utilization within the lab scale. When comparing two panels, avoid using different bounds without alerting viewers.

For bars showing magnitude, a zero baseline usually needs preserving so bar lengths remain visually proportional. If cropping the bottom, consider whether readers will assume height ratios equal value ratios.

A fixed axis max can clip data exceeding the viewport out of view. It does not shrink large measurements, delete samples, or fix formulas. Setting 0–100 bounds on a metric that is not actually a 0–100 percentage can hide critical out-of-range values.

A lab mark of 500 ms must sit inside a readable viewport if it is a primary reference point. Do not place a marker outside the bounds and expect on-call engineers to see it.

## 11. Dual Y-Axes Aid Time Comparison but Create Illusion of Correlation

Datadog supports assigning graph requests to the left or right Y-axis. This allows displaying quantities of different scales on one timeline; see [Dual y-axis](https://docs.datadoghq.com/dashboards/widgets/timeseries/#dual-y-axis).

For instance, placing requests/sec on the left and duration on the right. Both lines may rise together, yet their slopes and intersection points also depend on the bounds chosen for each axis. Changing the right axis max can pull them visually closer or farther apart without changing any data.

If using dual axes:

1. Set clear units and aliases to bind each line to the right side.
2. Note non-default fixed bounds or scales.
3. Interpret timing and patterns; do not infer numeric ratios from visual line heights.
4. Use separate panels when comparing two scales on one chart forces readers to guess.

A duration marker must be interpreted against the duration axis viewers are reading. Do not treat a horizontal line as a shared threshold for both requests/sec and milliseconds. Check widget marker options to see which coordinate system it attaches to; if it cannot be expressed clearly, split the graphs.

Temporal correlation is an investigative clue. Traffic and latency rising together is not enough to prove traffic is the cause; check dependencies, versions, resources, and the matching request scope.

## 12. Logarithmic Axes Change How Distances Read

When duration spans from a few ms to many seconds, a log scale can reveal multiple orders of magnitude in one chart. On an appropriate log axis, intervals with the same ratio have equal spacing, unlike linear axes which preserve absolute differences.

Fabricated positive sequence example:

```text
10 ms → 100 ms → 1000 ms
```

Each step is 10x larger, not an addition of equal milliseconds. When changing scale, state it clearly so readers do not judge slopes as before.

Use log scales only after inspecting the value domain. Do not assume they handle zero or mixed-sign data. Datadog documentation notes value-sign constraints and empty graphs in unsupported cases; see [Y-axis controls](https://docs.datadoghq.com/dashboards/widgets/timeseries/#y-axis-controls). Lab durations here use positive values.

Do not add an arbitrary constant to force all points positive just to plot a log scale while keeping the old metric name. That addition changes the quantity represented, especially near 0.

Similarly, adjusting axes or bounds only changes visibility; it does not alter time aggregation. Zooming from one hour out to one week can change rollups and obscure short peaks. To explain a graph change, check timeframe, interval, and scale together.

## 13. Color Thresholds Must Match the Pre-Formatted Value

Query value has visual formatting rules. Datadog explicitly states rules evaluate against the raw value: if a metric has base unit nanoseconds while the widget autoformats to seconds, rule thresholds still use nanoseconds. See [Query Value — Visual formatting rules](https://docs.datadoghq.com/dashboards/widgets/query_value/#visual-formatting-rules).

Suppose you want a lab rule highlighting 500 ms and above:

| Query/formula design | Numeric value equal to 500 ms | Matching comparison threshold |
|---|---:|---:|
| Keep ns result, format only to read ms | 500000000 | 500000000 |
| Formula divides ns by 1000000, result is ms | 500 | 500 |
| Formula divides ns by 1000000000, result is s | 0.5 | 0.5 |

If you already converted numbers with a formula, confirm the rule targets the right query or formula result. "Raw value" in this context means the numeric value the rule receives before display formatting, not a requirement to revert to the input metric unit regardless of what the formula did.

Do not infer thresholds from autoformatted strings on screen. Record result unit, conversion, and rule values in the handoff description.

Example JSON fragment for **one red rule** when results remain in nanoseconds:

```json
{
  "conditional_formats": [
    {
      "comparator": ">=",
      "value": 500000000,
      "palette": "white_on_red"
    }
  ]
}
```

This is a fragment illustrating conditional formatting per widget schema, not a full dashboard definition. Place it in the appropriate query/request or formula section the editor configures. If using millisecond results, the matching example threshold is `500`; do not copy the nanosecond threshold verbatim.

The 500 ms threshold here is a lab mark. A production threshold must tie to requirements, historical data, and owning team actions; red color alone does not justify an operational target.

## 14. Rule Boundaries Must Be Written Explicitly

For a lab color plan, you can define:

```text
Under 300 ms:        low reference zone
300 to <500 ms:      attention zone
500 ms and above:    investigation zone
No data:             missing-data state, not marked good
```

This plan has non-overlapping intervals and explicitly assigns exact boundary points. How this is expressed via specific rule options depends on the widget/editor. If you must use one-sided rules that can overlap, test evaluation/order behavior with fixtures; do not assume every widget shares the same color precedence.

Reference values to check for millisecond results:

| Hypothetical value | Expected zone |
|---:|---|
| 299.9 | Below attention mark |
| 300 | Attention |
| 499.9 | Attention |
| 500 | Investigate |
| 500.1 | Investigate |

If a rule uses `>` instead of `>=`, the exact 500 case behaves differently. Choose deliberately and test with actual numeric values, not just rounded strings.

A value of 499.96 ms may display as 500.0 ms depending on precision while still being under 500. When color and text appear contradictory near a boundary, inspect the detailed value before editing the rule. Lowering precision shortens display; it does not discretize the underlying value domain.

Thresholds also have direction: rising latency usually warrants attention; falling free space may be more concerning. Set colors by the quantity's meaning instead of applying "higher is red" to every column.

## 15. Markers, Axis Bounds, and Color Rules Are Three Separate Decisions

A horizontal marker helps viewers compare data lines against a reference mark. Timeseries supports markers and line styles; see [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

For lab duration, you may need all three:

| Component | Purpose | Design example when numeric result is ms |
|---|---|---|
| Y-axis | Defines viewport and magnitude reading | Linear, range showing values and reference mark clearly |
| Marker | Shows reference mark on timeline | 500 ms, label "Lab reference mark" |
| Conditional format | Highlights applicable widget values | Rule for results 500 ms and above |

A marker does not truncate data above it. An axis max does not cap source values. A red rule does not move a data line to another axis. Reading each setting separately avoids lumping them together as one "threshold."

If a query keeps ns while the formatter reads ms, verify the numeric coordinates of markers and bounds in the editor rather than pasting `500` simply because the label says ms. If using a formula producing ms, recheck marks originally designed under the old unit.

With dual axes, describe which quantity a marker belongs to. If the current layout does not make that clear, place duration and traffic in two widgets. A technical mark helps only if readers attach it to the right data.

## 16. Tables Need Column-Specific Formatting

In a table, columns may include counts, durations, and percentages. Datadog supports per-column threshold/range/text formatting and trend info; see [Table Widget — Column formatting](https://docs.datadoghq.com/dashboards/widgets/table/#column-formatting).

Example plan for a lab worker table:

| Column | Value/result | Formatting to specify | Direction of concern |
|---|---|---|---|
| Request count | Total count in window | Requests, appropriate digits | Depends on traffic purpose |
| Last operation duration | Ns or ms per design | Time, fixed scale if comparing | Above lab mark |
| Memory used | `100 * used / capacity` | Percent on computed 0–100 number | Above lab mark |
| Available bytes | Measured/calculated free bytes | Byte family | Below lab mark |

Do not apply a blanket threshold of 80 to both memory percent and available bytes. Do not color a count column as success/failure without clear purpose: low request counts could reflect low user activity, a stopped producer, or a narrowed filter.

Table queries execute independently and join matching groups into rows; thus `N/A` cells can appear when group sets do not overlap sufficiently. Cross-check grouping, filters, and query limits before replacing missing cells with 0. This matching behavior is described in [Table Widget — N/A values](https://docs.datadoghq.com/dashboards/widgets/table/#na-values).

If using text formatting to replace numbers with a short label, make sure viewers still know the quantity, threshold, and how to inspect details. An "OK" label on a cell missing data hides critical information if the team's rules never agreed to that interpretation.

## 17. Display Thresholds and Monitors Have Different Scopes

A widget color rule aids reading data within the widget's scope. Metric monitors are configured to evaluate queries under their own windows and conditions; docs describe threshold monitors in [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/).

Suppose a query value uses `last` over 30 minutes and turns red at 500 ms. A separate monitor using average over 5 minutes with the same numeric mark can be in a different state with no contradiction. The two do not perform the same evaluation.

When placing a dashboard alongside a monitor, compare:

- Actual metrics/queries and formulas used.
- Environment, service, host filters, and grouping.
- Numeric unit of the mark, comparator, and breach direction.
- Widget timeframe/reducer vs. monitor evaluation window/aggregation.
- Missing-data configuration and related monitor evaluation options.

The goal is not forcing every tile to match colors. The goal is being able to explain what each measures or evaluates. If you want to show monitor status, choose an appropriate status widget rather than mimicking it with another query's color and labeling it as real monitor status.

Do not treat changing a color threshold as changing an alerting policy. Designing, modifying, and verifying monitors requires its own work scope; this lesson explains the boundary so readers do not miss it.

## 18. Complete Example: Same Duration, Two Consistent Designs

Lab question: **What is the duration of the last operation reported by worker-a in the 30-minute window, and does it meet the 500 ms reference mark?**

Base query:

```text
avg:lab.worker.last_duration_ns{env:lab,service:checkout,host:worker-a}
```

Assume only one matching series exists for this worker and the query value uses `last`. If multiple sources match, inspect aggregation first; do not assume the filter guarantees a single series.

**Design A — Keep ns unit.** Query value takes the query result, configures base unit ns and display scale to read ms. With sample `750000000`, viewers should read the equivalent of 750 ms. Reference rule `>= 500000000` attaches to the ns numeric result.

**Design B — Convert numbers via formula.** Assign base query as `a`, formula is:

```text
a / 1000000
```

Numeric result is `750`, defined as ms. Configure result unit/scale to read 750 ms properly; reference rule `>= 500` attaches to this formula result. Hide the base query from display if you only want the formula visible.

Both designs must be tested against the same fabricated data:

| Source sample ns | Numeric result A | Numeric result B | Readable duration |
|---:|---:|---:|---|
| 250000000 | 250000000 | 250 | 250 ms |
| 500000000 | 500000000 | 500 | 500 ms |
| 750000000 | 750000000 | 750 | 750 ms |

With `>=`, the last two rows hit the lab mark. If two widgets differ, check reducer/timeframe, series count, formula, unit attribution, and rule target before blaming the source.

Do not deploy both methods side by side just to have two tiles with the same info. The point of the example is choosing one consistent approach and understanding why pre-formatted numeric results can differ for identical durations.

## 19. Hands-On Exercise: Configuring with Fabricated Data

This exercise is meant for authorized environments and does not record actions executed in Datadog during lesson authoring.

**Step 1 — Describe inputs.** Pick a lab metric with clear unit/type. Record filters, group keys, and what each point represents. If using another source like logs/spans, confirm the numeric field's unit there.

**Step 2 — Calculate expected results.** Use at least one duration sample and one known used/capacity pair. Record numeric result, result unit, and the formatted string viewers should read.

**Step 3 — Pick a unit strategy.** For duration, choose either keeping ns + formatting or converting to ms via formula. Do not both convert the number and configure result units as the old source unit.

**Step 4 — Configure axes.** On a matching timeseries, try linear with a zero-inclusive range and a clearly labeled narrow range. If using log scale, pick positive data and explain the ratio between ticks. Do not alter formulas to force a prettier graph shape.

**Step 5 — Configure display marks.** Set a rule or marker using the right numeric unit. Test values below, equal to, and above the mark. If using multiple colors, inspect matched intervals and boundary behavior.

**Step 6 — Test missing data.** Observe when filters yield no points, queries arrive late, or denominators are 0. Record actual behavior instead of assuming it acts like 0 or healthy.

**Step 7 — Record limitations.** If a source, widget, or rule type was not tested, state what remains untested. Correct reading on one metric does not prove every other unit on the dashboard is right.

A sufficiently concrete note looks like: "In lab, the ns-preserving query uses rule 500000000 and the ms formula uses rule 500; three fabricated samples render the same duration and same `>=` evaluation. Dual axes and log-based sources were not tested."

## 20. Handoff Template for Formulas and Display Settings

```text
Operational question / reader:
Data source and measurement meaning:
Metric or numeric field:
Input type and unit:
Filters / grouping:

Queries a, b, and base queries:
Full formula:
Unit and value range of numeric result:
Reducer / timeframe / rollup:
Missing data and zero-denominator handling:

Display unit / fixed scale or autoscale:
Precision / alias / title:
Left-right axis / min-max / include zero / scale:
Marker and coordinate unit of the mark:
Color rules / targeted query or formula:
Comparator and interval boundaries:

Fabricated fixtures and expected outputs:
Executed checks / unverified parts:
Related monitor (if any) and evaluation differences:
Configuration owner:
```

Formulas determine numeric quantities; units interpret those quantities; axes govern how magnitude is perceived; thresholds highlight intervals needing attention. When all four rest on a shared data contract and clear test examples, dashboards and Notebooks help operations teams read data consistently and move forward to the right investigation.
