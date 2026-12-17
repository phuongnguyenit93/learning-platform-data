# Checking Reductions, Thresholds, and Value Mappings

## Learning Objectives

After this lesson, learners can:

- Explain how Grafana reduces time series or multiple fields into a single value in Stat, Gauge, Bar gauge, and Table panels.
- Distinguish Last, Last not null, First, Mean, Min, Max, Sum, Count, Range, Delta, and Difference; understand that exact available calculations depend on visualization and Grafana version.
- Select reduction methods aligned with operational questions, avoiding Mean when spike detection is required or Last when the latest sample is missing.
- Distinguish per-series, per-field, and per-frame calculations from PromQL/LogQL backend aggregations.
- Understand null, NaN, zero, missing series, and No data as distinct states; never automatically convert missing data into 0.
- Design thresholds with proper base steps, ascending order, Absolute/Percentage modes, and matching units.
- Distinguish visualization thresholds from alert rule evaluations and SLO policies.
- Configure value mappings for exact values, ranges, regexes, and special values.
- Verify how thresholds, mappings, units, decimals, colors, and display text interact in a panel.
- Test normal, breached, boundary, null, NaN, zero, negative, multi-series, and varying time-range cases.
- Document test outcomes with expected/actual values, evidence, and limitations instead of merely confirming a dashboard "renders."

## 1. Why Must Reductions, Thresholds, and Value Mappings Be Checked?

A Grafana panel can query accurate data yet still mislead responders if its display calculations are wrong. For example:

- CPU spikes to 95% for 10 seconds before returning to 40%. A Stat panel using Mean over an hour shows 42%, hiding the spike.
- Request error rate lacks a recent sample because scraping stalled. A Stat panel using Last not null keeps showing 2% from 10 minutes ago, leading viewers to assume it is live.
- A metric returns 0.95 (0–1 ratio), yet the threshold is set to 80 expecting 80%; the panel fails to change color as intended.
- HTTP status code 500 gets mapped to "OK" due to a misconfigured regex/range mapping.
- A Gauge panel has misconfigured min/max bounds, keeping the needle in green even after capacity is exceeded.

Three components must be reviewed together:

1. **Reduction/calculation:** collapses multiple samples/fields into a representative value.
2. **Thresholds:** assigns visual color bands/evaluations based on value.
3. **Value mappings:** translates raw values into human-readable labels.

Reduction decides **which value represents the data**, thresholds decide **the visual evaluation zone**, and mappings decide **how the value is interpreted as text/status**.

## 2. Data Flow Before Stat/Gauge Rendering

~~~mermaid
flowchart TD
    A["Prometheus / Loki / Tempo query"] --> B["Raw series or data frames"]
    B --> C["Transformations if present"]
    C --> D["Reduce / Calculation"]
    D --> E["Field value"]
    E --> F["Unit / decimals / display name"]
    E --> G["Threshold evaluation"]
    E --> H["Value mapping"]
    F --> I["Stat / Gauge / Bar gauge / Table"]
    G --> I
    H --> I
~~~

This is a conceptual flow. Exact ordering, field selection, and precedence between mappings and thresholds can vary across visualizations and Grafana versions. Always verify in the panel editor/preview of your actual version.

### 2.1. Query Output Is Not Yet What the Viewer Sees

A query may return a time series of hundreds of samples. Stat and Gauge panels require a calculation or reduce method to derive a representative number. When a panel receives multiple series or fields, calculations may apply per series/field or be further aggregated via transformations.

### 2.2. Same Query, Two Panels, Two Different Answers

A Time series panel reveals both spikes and recovery. A Mean Stat shows average load; a Last Stat shows the latest reading; a Max Gauge highlights the window peak. All three can be mathematically valid, yet only one answers the specific operational question intended for that panel.

## 3. Define the Question Before Picking a Calculation

| Operational Question | Typical Calculation | Watch Out For |
| --- | --- | --- |
| What is CPU usage right now? | Last or Last not null | Verify timestamps and staleness |
| What was peak CPU in the last 15 minutes? | Max | Brief spikes may also need a Time series view |
| What was average CPU over an hour? | Mean | Masks short spikes |
| How many samples did the service report? | Count | Sample count is not request count |
| How much did it fluctuate in the window? | Range or Max/Min | Clearly state the time range |
| How much did a counter increase? | Delta/Increase matching counter semantics | Counter resets and query windows |
| How many errors occurred? | Query count/increase from the right source | Do not use sample Count |
| How much did start and end differ? | Difference or matching calculation | Check ordering and nulls |

Calculation names do not replace business definitions. Before choosing one, write the question explicitly with subject, unit, and time window.

## 4. Reduction Across Time Series and Data Frames

Suppose a query returns:

| Time | CPU instance A |
| --- | ---: |
| 10:00 | 40% |
| 10:01 | 42% |
| 10:02 | 95% |
| 10:03 | 41% |

| Calculation | Result |
| --- | ---: |
| Last | 41% |
| Mean | 54.5% |
| Min | 40% |
| Max | 95% |
| Range (Max − Min) | 55 percentage points |
| Count | 4 samples |

If the question is "current CPU," Last fits. If the question is "peak CPU in window," Max fits. Mean is not wrong—it just answers a different question.

### 4.1. Reducing Multiple Series

Suppose 10 instances exist. Reducing per series produces 10 values; a further aggregation can yield a single service-wide value. Do not confuse:

- Max of each instance displayed as 10 rows.
- Max across all samples/instances collapsed into one value.
- Mean of 10 Last values.
- Mean across all samples weighted unevenly by sample counts.

These diverge whenever missing data, scrape intervals, or sample counts differ.

### 4.2. Reduce Fields

In the Reduce transformation, mode and field settings govern whether calculations run per field or across frames. Inspect the preview after the transformation: check surviving fields, new field names, and row counts.

## 5. Common Calculations

Exact names and calculation lists vary by Grafana version, visualization, and transformation.

| Calculation | Meaning | Best Suited For |
| --- | --- | --- |
| First | First sample in the processed series | Starting value in window |
| First not null | First non-null valid sample per null rules | First recorded measurement |
| Last | Final sample in data order | Most recent value |
| Last not null | Final non-null value | Latest available measurement |
| Min | Minimum value | Lowest level |
| Max | Maximum value | Peak |
| Mean | Arithmetic mean of samples | Average level |
| Sum | Sum of values/samples | Total when semantically additive |
| Count | Number of values/samples | Data point count |
| Range | Max − Min | Spread / amplitude |
| Delta | Difference between last and first per calculation rules | Net change |
| Difference | Subtraction per calculation/frame definition | Delta between values |

Do not assume every menu exposes every calculation above. Check tooltips/docs and test with a short data series to verify exact behavior.

## 6. Last vs. Last Not Null

### 6.1. Last

Last picks the final sample in processed data. If the final sample is null/missing per datasource/frame representation, the output can be null or show no value.

### 6.2. Last Not Null

Last not null scans backward for the last valid non-null value supported by the transformation/visualization. It can display a value older than the newest timestamp.

Example:

| Time | CPU |
| --- | ---: |
| 10:00 | 40% |
| 10:01 | 45% |
| 10:02 | 48% |
| 10:03 | null |
| 10:04 | null |

- Last can yield null / no value.
- Last not null continues displaying 48%.

When using Last not null, display the last sample timestamp or a freshness indicator, place a scrape/target health panel nearby, and never use it to hide collection failures.

## 7. Mean, Min, and Max

### 7.1. Mean

Mean computes the arithmetic average of samples fed into the calculation. It answers questions about sample averages, though it is not automatically a time-weighted average if timestamps are irregularly spaced. Varying scrape intervals or missing samples can skew sample Mean away from time-weighted mean.

### 7.2. Min and Max

Min surfaces the lowest reading. Max highlights spikes, though a single outlier sample can dominate the entire Stat or Gauge. When an unexpected peak appears, check the Time series panel and sample timestamp.

### 7.3. Never Use Mean as a Substitute for Peaks

Latency samples 100, 110, 120, 1,500 ms have Mean = 457.5 ms and Max = 1,500 ms. When SLOs care about tail latency, Mean conceals the spike. For p95/p99, query histogram buckets directly with accurate semantics rather than taking Max over a time series of precomputed p95 values if the question requires fleet-wide percentiles.

## 8. Sum and Count: Two Frequently Misused Calculations

Sum is meaningful only when values are additive:

- CPU cores across instances can be summed for total used cores under matching definitions.
- Requests/s across non-overlapping partitions can be summed.
- Error rates (%) of separate services cannot be summed to get fleet error rate.
- p95 latencies cannot be summed to get end-to-end p95.

Count typically counts data points/samples, not requests or log events. A series with 60 samples over an hour has Count = 60; that does not mean the service served 60 requests.

To count HTTP requests, query counters/rate/increase properly. To count log entries, use LogQL metric queries such as `count_over_time`. Never use sample Count to measure event counts.

## 9. Range, Delta, and Difference

### 9.1. Range

Range is typically `Max − Min`. For CPU ranging between 40% and 95%, range is 55 percentage points. It tells you neither current load nor oscillation frequency.

### 9.2. Delta

Delta generally represents the difference between last and first sample per calculation semantics. For cumulative counters, avoid raw subtraction if resets can occur; PromQL `increase` or `rate` handles counter resets cleanly.

### 9.3. Difference

Difference depends on frame/field ordering and exact calculation definitions. When comparing two fields, verify whether it computes `A − B` or `B − A`, whether units match, and whether rows align on keys.

### 9.4. Test with a Small Sequence

~~~text
Values: 10, 15, 12, 20
First = 10
Last = 20
Min = 10
Max = 20
Mean = 14.25
Range = 10
Last - First = 10
Count = 4
~~~

Compare Grafana output against expected numbers and confirm exact calculation naming/semantics in your running version.

## 10. Reduction vs. PromQL/LogQL Aggregation

### 10.1. Reduction in Grafana

Typically collapses already-fetched data frames/series for presentation or reshaping. Because data has already been sent to Grafana, browser-side reduction does not necessarily cut backend or transfer costs.

### 10.2. Aggregation in PromQL

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

PromQL aggregates series by `service` before returning results to the panel. If you only need service totals, query-side aggregation drastically cuts returned series compared to fetching all instances and running Reduce/Group by in Grafana.

### 10.3. Aggregation in LogQL

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "ERROR" [5m]
  )
)
~~~

This returns aggregated metrics from log entries per service. If responders need raw log lines, create a dedicated Logs query.

### 10.4. Not All Calculations Belong in the Backend

Some calculations exist purely for presentation or cross-frame combination in Grafana. Choose where computation happens based on semantics, backend capabilities, and reuse—never rewrite a Reduce blindly into PromQL without verifying identical input populations.

## 11. Null, Zero, NaN, and No data Are Distinct States

| State | Typical Meaning | Do Not Infer |
| --- | --- | --- |
| Zero (0) | Measured and equal to 0 | Not missing data |
| Null | Field/sample lacks a value in the frame | Not automatically 0 |
| NaN | Calculation yielded an invalid non-numeric result | Not zero |
| No data | Query returned no series/rows in context | Does not prove service is idle |
| Stale/missing sample | No recent update within expected cadence | Does not mean value stayed constant |
| Empty string | Zero-length text value | Not necessarily null |

### 11.1. Error Rate Example

If no requests occur during a 5-minute window, the denominator can be 0 or the query returns no series. Error rate does not naturally become 0%; having zero traffic is fundamentally different from having traffic with zero errors.

### 11.2. CPU Scrape Example

If Prometheus fails to scrape a target, an empty CPU panel does not mean CPU is 0%. Pair it with `up`/scrape health to distinguish the two.

### 11.3. Null Handling

Null value modes, connect null values, and transformations alter how gaps render. Inspect query output; never connect lines or fill zeros just to make a chart look smooth.

## 12. Stat Panel: Selecting the Right Representative Value

Stat panels excel at displaying one or a few summary values.

Options to review:

- **Value/Calculation:** Last, Mean, Max, or another calculation.
- **Fields:** all fields or a single specific field.
- **Text mode:** value, name, or both per configuration.
- **Graph mode:** sparkline or none if supported.
- **Color mode:** color by value, background, or value mapping.
- **Unit/Decimals:** number formatting and units.
- **Thresholds/Mappings:** color bands or labels.

### 12.1. One Stat for One Service

If a query returns multiple series per instance, clarify whether Stat selects a specific instance, reduces each series into multiple Stats, aggregates across the service in PromQL, or takes Max/Mean across instances in the browser. Never leave Grafana picking an arbitrary field/series while viewers assume it represents the entire service.

### 12.2. Stat with Sparkline

Sparklines show trends, yet the primary headline number still depends on the calculation. A Last Stat of 42% can sit atop a sparkline showing a 95% spike; titles/descriptions should clearly state the headline represents "current."

## 13. Gauge and Bar Gauge: Min/Max Shape Perception

Gauge typically plots a single value along a min/max arc. Bar gauge plots one or more values as horizontal/vertical bars.

### 13.1. Set Min/Max to Match Units

Example CPU utilization 0–100%:

- Min = 0
- Max = 100
- Thresholds in 0–100 percent

If the query outputs 0–1, choose matching units/scaling or convert consistently. Never set Max=100 for a 0–1 ratio without knowing how the panel scales it.

### 13.2. Capacity Gauges

For memory used bytes, Max should match actual capacity/limit. If instances carry differing memory limits while the panel hardcodes one Max, gauges mislead viewers. Consider querying `used/limit` ratio per instance or showing both bytes and capacity in a Table.

### 13.3. Gauges Do Not Replace Trends

A Gauge shows state for a single point or aggregation window; it hides when a spike occurred or how long it lasted. Place a Time series panel beside gauges whenever operators need trend visibility.

### 13.4. Multiple Values

Bar gauges can display multiple fields/series. Verify each bar maps to the right label/instance, sort cleanly, and cap limits sensibly; prevent field names from disappearing or collapsing improperly.

## 14. Thresholds: Defining Value Zones

Thresholds associate numeric bands with visual colors/states in supported visualizations. Configurations typically define a **base step** followed by ordered threshold steps.

Example CPU percent:

| Step | Starting Value | Color / Meaning |
| --- | ---: | --- |
| Base | from lowest value | Normal |
| Warning | 70 | Monitor closely |
| Critical | 85 | Approaching limit |
| Emergency | 95 | Near saturation |

These are illustrative values, not universal SLOs. Thresholds must derive from real capacity, SLOs, and operational response procedures.

### 14.1. Threshold Ordering

Threshold steps must be ordered monotonically ascending by value. Verify base step and every threshold in preview; misordering causes unexpected color regions.

### 14.2. Thresholds Do Not Trigger Alerts

Panel thresholds primarily govern visual coloring. Grafana Alerting rules define their own queries, evaluation intervals, pending periods, no-data/error policies, and contact points. Never assume an alert is firing just because a Gauge turned red.

## 15. Absolute vs. Percentage Thresholds

Grafana may offer Absolute and Percentage modes in field/threshold config depending on visualization and version.

### 15.1. Absolute

Thresholds use values in the same unit as the field. For example:

- CPU percent (0–100): warning 70, critical 85.
- Latency milliseconds: warning 500, critical 1,000.
- Memory bytes: thresholds in bytes/GiB matching the configured unit.

Absolute thresholds fit when operational limits are fixed concrete numbers.

### 15.2. Percentage

Percentage mode interprets thresholds as percentages of the value range (min/max) as supported by the visualization/version. If min/max auto-scales or shifts, relative thresholds shift with it. Verify exact calculation semantics in the panel editor.

### 15.3. Do Not Confuse Percentage Mode with Percent Metrics

Having a CPU metric at 75% does not mean Percentage threshold mode requires entering 75 in every context. One concept is the metric's unit/value; the other is how Grafana computes thresholds relative to the displayed range.

### 15.4. Testing Changing Min/Max Bounds

When using Percentage thresholds, test fixed min/max, auto min/max, values below min or above max, and datasets with narrow ranges. If colors flip merely because auto-range narrowed, reviewers must understand and accept that behavior.

## 16. Thresholds, Units, and Decimals

A threshold of `80` makes sense only when the field value's unit and scale are known.

| Query Output | Appropriate Display Unit | Illustrative Threshold |
| --- | --- | --- |
| 0.75 ratio | Percent (0.0–1.0) | 0.8 |
| 75 | Percent (0–100) | 80 |
| 0.75 seconds | Seconds or milliseconds after conversion | 0.5 s or 500 ms |
| 750 milliseconds | Milliseconds | 500 |
| 1,073,741,824 bytes | Bytes/GiB per formatter | Concrete capacity |

### 16.1. Decimals Affect Formatting, Not Underlying Values

Decimals may round `79.96%` to display `80.0%`. Threshold evaluation can still test the raw `79.96` against configured steps. Never infer threshold rules from rounded display text.

### 16.2. Unit Conversion

Grafana can format units or apply prefixes/scaling depending on the unit. When a query already multiplies by 1,000 to convert seconds to milliseconds, choose `milliseconds`; avoid formatting as seconds again.

### 16.3. Threshold Boundaries

Test values immediately below, exactly equal to, and immediately above each threshold—for example `84.99`, `85`, and `85.01`. Never guess boundary color behavior from a sample far away from the threshold.

## 17. Thresholds Across Multiple Series

A panel may display multiple services or instances, requiring shared or per-series thresholds.

### 17.1. Shared Thresholds

Use when all values share identical units, SLOs, and capacity boundaries—for instance, error rate 0–100% under a uniform definition.

### 17.2. Per-Field Thresholds

Field overrides can apply custom thresholds/units to a specific series. Verify whether name/regex override matchers still hit after changing query labels or legends.

### 17.3. Never Share Thresholds Across Different Capacities

6 GiB of used memory is healthy on a 16 GiB limit yet critical on an 8 GiB limit. A uniform 6 GiB absolute threshold misrepresents utilization. Consider querying `used/limit` percentage or setting per-field overrides backed by capacity metadata.

### 17.4. Queries Returning Many Services

Under `All` services, thresholds remain meaningful only when metrics, units, and targets align. A single panel mixing CPU cores and CPU percent in one field cannot share one threshold.

## 18. Value Mappings: Turning Values into Labels

Value mappings replace raw values with human-friendly text and colors.

Example status mapping:

| Raw Value | Desired Label |
| ---: | --- |
| 0 | Healthy |
| 1 | Degraded |
| 2 | Failed |

Alternatively, a field might return strings `healthy`/`degraded`/`failed` from the source. Mappings must match field data types.

### 18.1. Value Mappings Differ from Transformations

Mappings typically govern how values render in the visualization. They do not alter raw values in query responses or backend results. If downstream calculations require normalized values, use queries or transformations and verify output.

### 18.2. Mappings Are Not Alert Rules

Rendering `"Failed"` visually does not fire an alert. Alert rules require independent logic evaluating raw numeric values and labels per configuration.

## 19. Common Value Mapping Types

Grafana generally provides these mapping types under field options, with exact labels/details varying by version:

| Type | Purpose | Example |
| --- | --- | --- |
| **Value** | Exact specific value | `0 → Healthy` |
| **Range** | Numeric interval | `80–100 → Critical` |
| **Regex** | String pattern match | `^5..$ → Server error` |
| **Special** | Special values like Null/NaN/empty as supported | Null → No sample |

### 19.1. Value Mapping

Ideal for status codes, enums, or booleans:

~~~text
0 → Stopped
1 → Running
2 → Failed
~~~

Check data types carefully. Number `1` and string `"1"` may not match identically in frames/mappings.

### 19.2. Range Mapping

Ideal when numeric intervals map to labels:

~~~text
0 to 69.999 → Normal
70 to 84.999 → Warning
85 to 100 → Critical
~~~

Verify boundary inclusive/exclusive behavior in your editor. Avoid unintended overlaps or gaps.

### 19.3. Regex Mapping

Example string HTTP codes:

~~~text
^2..$ → Success
^4..$ → Client error
^5..$ → Server error
~~~

Regex mappings operate on text values as supported by the field editor. If the query returns integers, you may need text formatting/casting or range mappings instead; never assume regex matches numeric fields as strings automatically.

### 19.4. Special Mapping

Handles null, NaN, or special states supported by the editor. Verify how your datasource encodes missing values: null, empty string, absent series, and No data are not identical cases.

## 20. How Mappings and Thresholds Interact

Thresholds and value mappings can simultaneously affect how Stat, Table, and Gauge render. Reviewers must clarify:

- What raw value evaluates against thresholds?
- Does the mapping change display text only, or also override visual styling in that visualization?
- Does final color come from thresholds or mappings?
- Are special values evaluated before or after coloring?
- Do tooltips/legends show raw values or mapped text?

Precedence between colors and labels varies across panel types and Grafana versions. Never assume precedence; build a small test panel with values below/at/above thresholds alongside mappings and inspect preview.

### 20.1. Status Enum Example

~~~text
0 = healthy
1 = degraded
2 = failed
~~~

Mapping:

~~~text
0 → Healthy
1 → Degraded
2 → Failed
~~~

Numeric thresholds 0/1/2 may be awkward if mappings already bind colors per state. Pick one clear source of color rules to prevent conflicting configurations.

### 20.2. Can Mappings Hide Real Numbers?

Displaying only `"Critical"` without showing `92%` hides severity and prevents comparison with earlier readings. Consider showing both text and value, or surfacing details in descriptions/tooltips.

## 21. PromQL Example: Current CPU vs. Peak CPU

Assume gauge metric `process_cpu_usage` reports a 0–1 ratio (illustrative schema). Current value:

~~~promql
100 *
avg by (service) (
  process_cpu_usage{
    environment="production",
    service="checkout"
  }
)
~~~

This returns average percent per service at evaluation/instant time; handling across instances depends on aggregation.

To view peak CPU over a window, use a Time series or Max calculation on a range query matching your goal. Never take Max of an instant gauge query and call it a 15-minute peak.

### 21.1. Querying Max Over a Window

~~~promql
100 *
max by (service) (
  max_over_time(
    process_cpu_usage{
      environment="production",
      service="checkout"
    }[15m]
  )
)
~~~

Valid only if the metric is a 0–1 ratio and semantics permit taking max per series then max per service. If fleet CPU utilization relative to core capacity is needed, a different aggregation and denominator are required.

### 21.2. Thresholds

If the query returns 0–100, thresholds can sit at 70/85/95 per policy. If the query returns 0–1, set thresholds to 0.70/0.85/0.95 or convert the query to 0–100; never mix scales.

## 22. PromQL Example: Error Rate and Zero Traffic

Assume HTTP counter:

~~~promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service="checkout",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
~~~

### 22.1. Zero Requests

If the denominator is 0, division can produce NaN or no valid value depending on data/evaluation. Never turn NaN into 0% unless an explicit SLI definition covers zero-traffic cases.

### 22.2. Absent 5xx Series

If no 5xx counter has ever been incremented, the numerator may return no series. Design zero-series handling intentionally while keeping denominator labels aligned; inspect query output before adding default operators.

### 22.3. Thresholds

Error rate thresholds might be warning 1%, critical 5% in a hypothetical SLO example. Never apply illustrative values to production without an approved policy. Test alert rules separately.

## 23. LogQL Example: Mapping Log Levels

Assume a log stream with `service`/`environment` labels and a JSON `level` field:

~~~logql
{service_name="checkout",environment="production"}
  | json
  | level=~"error|warn|info"
~~~

A Table can map:

~~~text
error → ERROR
warn  → WARNING
info  → INFO
~~~

### 23.1. Mappings Must Match Real Schemas

If one service logs uppercase `WARN` while another logs `warning`, regex/value mappings must cover all real variants. Never use mappings to hide inconsistent log-level standardization.

### 23.2. Log Count Differs from Log Level Enum

`count_over_time` returns log entry counts in a window, not severity enums. Never apply 0/1/2 value mappings to counts unless the value genuinely represents an enum.

## 24. Gauge Thresholds and Value Mappings for Health Status

A status panel may receive a numeric enum:

~~~text
0 = healthy
1 = degraded
2 = failed
~~~

Design:

- Value mappings turn numbers into labels.
- Colors can bind via mapping or matching field/threshold settings.
- Descriptions state the status source and calculation.
- Tooltips expose raw codes and last-updated timestamps if available.

### 24.1. Never Infer Health from a Single Signal

If service health combines `up`, error rate, and latency, define that combination explicitly. A single exporter status `0` does not necessarily represent the entire SLO.

### 24.2. Stale Status

If the last reading was healthy before scraping stopped, the panel may keep showing stale healthy. Pair with freshness/target health; special mappings catch null yet cannot automatically catch every stale condition unless the query exposes timestamps/freshness.

## 25. Boundary Testing for Thresholds

With warning 70 and critical 85, test:

| Input | Purpose |
| ---: | --- |
| 0 | Base step |
| 69.99 | Just below warning |
| 70 | Exact warning boundary |
| 70.01 | Just above warning |
| 84.99 | Just below critical |
| 85 | Exact critical boundary |
| 85.01 | Just above critical |
| 100 | Max / critical range |
| 105 | Exceeds configured max |
| -1 | Below min |

Verify colors/steps in the panel editor. For Percentage threshold mode, repeat with varying min/max bounds to verify exact evaluation logic.

### 25.1. Check Field Overrides

If thresholds apply via name/regex overrides, add a new series or rename an alias to verify overrides still match. Overly broad regexes can recolor the wrong field.

### 25.2. Threshold Color Is Not a Severity Contract

Red on a dashboard is purely visual; pair it with runbooks defining actions, responders, and escalation paths. Never let viewers assume red means an alert was automatically paged.

## 26. Testing Value Mappings

For enum 0/1/2:

| Raw Value | Expected Mapping | Additional Checks |
| ---: | --- | --- |
| 0 | Healthy | Proper numeric type |
| 1 | Degraded | Proper color/label |
| 2 | Failed | Not shadowed by earlier range mappings |
| 3 | Unknown/unmapped | Clear fallback |
| null | No sample | Special mapping if supported |
| NaN | Invalid calculation | Never shows Healthy |
| empty string | Empty/unknown | Distinguished from null |

### 26.1. Mapping Precedence

If multiple mappings can match the same value, check precedence in your Grafana version/editor. Avoid broad catch-all regexes running ahead of specific value mappings.

### 26.2. Anchored Regexes

`^5..$` matches strictly three-character strings starting with `5`. Unanchored regexes like `5` can match substrings anywhere in unrelated values. Use precise anchored patterns and test unexpected inputs.

### 26.3. Range Boundaries

Inspect range endpoints, gaps between ranges, and overlaps. If 70 maps to `"Warning"` while threshold 70 turns the panel red (`Critical`), viewers see contradictory text and color.

## 27. Diagnosing Incorrect Colors or Values

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Gauge always green | Wrong threshold scale (0–1 metric vs 0–100 thresholds) | Inspect raw value and unit |
| Stat shows 0 with zero traffic | Query defaults to zero or null mapped to 0 | Inspect query output |
| Stat holds old number | Last not null during scrape gap | Check timestamp and `up` |
| Mean misses spike | Mean averages out peaks | Check Time series / Max |
| Max unexpectedly huge | Single outlier or bad sample | Inspect point and source |
| Count disagrees with requests | Count counts samples | Use counter/increase |
| Mapping fails to apply | Numeric/string type mismatch | Inspect field type |
| Every value gets one label | Overly broad regex or mapping order | Test anchored patterns |
| Null displays as Healthy | Broken special mapping | Test null/empty/zero separately |
| Threshold color unexpected | Base step, mode, or override | Inspect field config |
| Exceeding Gauge max unclear | Fixed min/max or clipping | Test out-of-range inputs |
| Threshold red, no alert fired | Panel threshold differs from alert rule | Inspect Grafana Alerting |
| One series missing thresholds | Override selector mismatch | Check field name and labels |
| Percent threshold shifts on zoom | Range-dependent Percentage mode | Check min/max and mode |
| Unit off by order of magnitude | Query scale vs formatter mismatch | Compare raw value with unit |

## 28. Stat/Gauge Panel Inspection Workflow

1. Write down the operational question the panel answers: current, peak, mean, count, or delta.
2. Verify metric type and query output in Explore.
3. Record unit, scale (0–1 vs. 0–100), label scope, and time range.
4. Select the exact field/series; verify input series count.
5. Pick the right calculation and verify with a small test sequence.
6. Test null, NaN, zero, and missing samples.
7. Set Gauge Min/Max to actual capacity/scale.
8. Set thresholds per SLO/capacity; test base step and boundary values.
9. Choose Absolute/Percentage threshold mode intentionally.
10. Add value mappings for enums, ranges, and special values where needed.
11. Verify numeric/string types, regex anchoring, and range overlaps.
12. Inspect tooltips, raw values, and last sample timestamps.
13. Cross-check against Time series or Table to ensure calculations do not hide spikes.
14. Test across differing services, instances, and time ranges.
15. Verify alert rules separately if the panel monitors alerting conditions.
16. Record expected/actual results and evidence in the review checklist.

## 29. Guided Hands-On Lab

**Prerequisites:** A Grafana lab with a Prometheus data source and dashboard edit permissions. Use simulated metrics or sample data to create known values. Never alter production alerting thresholds without authorization.

### Part A — Testing Reductions

1. Create a time series with values `10, 15, 12, 20`.
2. Create Stat panels using Last, Mean, Min, Max, Count, and Range as supported by the editor.
3. Write down hand-calculated expected values.
4. Insert a `100` spike in the middle and check Mean/Max/Last.
5. Append `null` as the final sample and compare Last vs. Last not null.
6. Create multiple series with differing sample counts; compare per-series Reduce vs. whole-frame Reduce.
7. Explain why sample Count is not request count.

### Part B — Testing Gauges and Thresholds

8. Create a CPU Gauge using 0–1 ratio or 0–100 percent.
9. Configure Min/Max to match scale.
10. Configure base, warning, and critical steps.
11. Test values `69.99, 70, 70.01, 84.99, 85, 85.01`.
12. Test one value below Min and one above Max.
13. If Percentage mode is available, change min/max and observe threshold shifts.
14. Alter unit/decimals and check whether formatted output could mislead readers.

### Part C — Testing Value Mappings

15. Create a `0/1/2` enum field.
16. Configure Value mappings for `Healthy/Degraded/Failed`.
17. Add a Range mapping and verify boundaries/overlaps.
18. Create a Regex mapping for string status codes.
19. Test null, NaN, empty string, and unmapped values.
20. Verify mapping colors and threshold colors do not conflict.

### Part D — Testing Semantics

21. Build an error rate query and test zero-traffic behavior.
22. Inspect whether the query returns zero, null, NaN, or No data.
23. Compare Stat Last against Time series to detect stale values or spikes.
24. If Loki is available, use LogQL count to separate log entry count from HTTP request count.
25. Test units and thresholds across two services with differing capacities.

### Acceptance Table

| Criterion | Evidence | Outcome |
| --- | --- | --- |
| Reduction | Expected/actual per calculation | PASS / FAIL / NOT TESTED |
| Last vs. Last not null | Null final sample tested | PASS / FAIL / NOT TESTED |
| Mean/Max | Spikes not hidden or misread | PASS / FAIL / NOT TESTED |
| Count | Samples distinguished from events | PASS / FAIL / NOT TESTED |
| Null/zero/NaN | States cleanly separated | PASS / FAIL / NOT TESTED |
| Gauge min/max | Scale matches metric | PASS / FAIL / NOT TESTED |
| Threshold steps | Base and boundary values accurate | PASS / FAIL / NOT TESTED |
| Absolute/Percentage | Mode understood and tested | PASS / FAIL / NOT TESTED |
| Value mappings | Value/range/regex/special accurate | PASS / FAIL / NOT TESTED |
| Units/decimals | Raw value and display consistent | PASS / FAIL / NOT TESTED |
| Alerting | Rules checked separately if applicable | PASS / FAIL / NOT TESTED |
| Evidence | Screenshots/queries/raw values attached | PASS / FAIL / NOT TESTED |

## 30. Self-Check Questions

### Question 1

CPU values are `40, 42, 95, 41`. If a Stat uses Mean, what question does that number answer?

**Hint:** Sample average; neither peak nor latest value.

### Question 2

When can Last not null mislead viewers?

**Hint:** When the newest sample is null/missing yet the panel keeps showing an old valid value without freshness context.

### Question 3

Does a Count of 60 samples in an hour mean 60 requests?

**Hint:** No. It counts samples, not events.

### Question 4

Why does summing the error rates of `checkout` and `payment` fail to yield fleet error rate?

**Hint:** Percentages have different denominators; compute total errors divided by total requests across the defined population.

### Question 5

A metric returns `0.85` while critical threshold is `85`. Why might the Gauge fail to change color?

**Hint:** The metric is on a 0–1 scale while the threshold is on a 0–100 scale.

### Question 6

Does a panel threshold turning red mean an alert was sent?

**Hint:** No. Alert rules run separate evaluations and notifications.

### Question 7

Does a Value mapping `0 → Healthy` convert the raw query value into the string `"Healthy"`?

**Hint:** Usually presentation only; never treat mappings as backend data transformations.

### Question 8

Why can regex `5` match values other than HTTP 5xx?

**Hint:** Unanchored patterns match substrings anywhere. Use exact patterns like `^5..$` for three-character strings.

### Question 9

How do No data and zero differ in error rates?

**Hint:** Zero is a valid measurement equal to 0; No data indicates missing traffic, missing series, failed scrape, or query mismatch.

### Question 10

Why must you test thresholds just below, exactly at, and just above each boundary?

**Hint:** To catch boundary/step comparison behavior and mapping overlaps.

## 31. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using Mean to represent peaks | Spikes hidden | Use Max and Time series |
| Using Last not null without freshness | Stale numbers look live | Show sample timestamp / target health |
| Using Count to count requests | Counts samples instead of events | Query counter/increase/`count_over_time` |
| Summing percentages | Meaningless totals | Compute total numerator / total denominator |
| Raw Delta on resetting counters | Negative/wrong deltas | Use PromQL `rate`/`increase` |
| Wrong Gauge max scale | Misaligned color zones | Align query scale, unit, and min/max |
| Threshold 85 on 0–1 metric | Critical zone never reached | Use 0.85 or scale query to 0–100 |
| Using Percentage threshold blindly | Colors shift with auto-scale | Test multiple min/max ranges |
| Forgetting base threshold | Lower band renders unexpectedly | Verify base step |
| Mapping numbers as strings | Matches fail | Inspect field type |
| Unanchored regexes | Accidental substring matches | Use anchored patterns and test edge cases |
| Overlapping range mappings | Ambiguous labels/colors | Design non-overlapping ranges |
| Mapping null to Healthy | Masks collection outages | Map to No sample / Unknown |
| Treating panel thresholds as alerts | No notifications sent | Build and test alert rules separately |
| Override misses new series | One field lacks colors | Retest selectors/regex after renames |
| Ignoring raw values | Confuses display text with source numbers | Inspect Data / tooltips |
| Uniform CPU threshold across unequal capacities | Misjudges utilization | Query `used/limit` ratio |
| No Time series alongside Stat | Misses spikes and trends | Keep trend/drilldown panels |

## 32. Pre-Handover Checklist

- [ ] Panel has a clear operational question and defined time window.
- [ ] Query output, metric type, labels, and units verified.
- [ ] Calculation accurately answers current/peak/mean/count/delta.
- [ ] Last vs. Last not null chosen deliberately.
- [ ] Freshness/staleness addressed when using Last not null.
- [ ] Sample Count not confused with event count.
- [ ] Sum used strictly on additive quantities.
- [ ] Mean does not conceal critical tails or spikes.
- [ ] Null, zero, NaN, missing series, and No data separated.
- [ ] Gauge Min/Max match metric scale and capacity.
- [ ] Base step and threshold steps ordered properly.
- [ ] Absolute/Percentage mode verified for running Grafana version.
- [ ] Boundary values below, at, and above thresholds tested.
- [ ] Units and decimals introduce no scaling errors.
- [ ] Value mappings match numeric/string field types.
- [ ] Value/range/regex/special mappings have clear fallbacks.
- [ ] Regexes anchored and tested against unexpected values.
- [ ] Mappings and thresholds have no color/label conflicts.
- [ ] Raw values and display text can be reconciled.
- [ ] Field overrides match target series after alias/label edits.
- [ ] Alert rules checked independently if panel tracks alerts.
- [ ] Tested across multiple services, instances, and time ranges.
- [ ] Documented expected/actual evidence, marking untested items NOT TESTED.

## 33. References

- [Grafana: Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/) — value selection and presentation in Stat panels.
- [Grafana: Gauge visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/gauge/) — min/max, thresholds, and Gauge display.
- [Grafana: Bar gauge visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-gauge/) — displaying multiple values as bars.
- [Grafana: Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/) — units, decimals, min/max, thresholds, and field options.
- [Grafana: Value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/) — value, range, regex, and special mappings.
- [Grafana: Reduce transformation](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#reduce) — reducing data frames and series.
- [Grafana: Thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/) — threshold steps and modes.
- [Grafana: Alert rule evaluation](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rules/) — distinguishing visualization thresholds from alert evaluation.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `max_over_time`, and histogram functions.
- [Grafana Loki: Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/) — `count_over_time` and log-based calculations.

Menu labels, calculation lists, and mapping/threshold features vary across Grafana versions, panel types, and plugins. Metric names, threshold numbers, and status codes in this lesson are illustrative examples; verify live schemas, units, and policies before deploying to production.

## 34. Key Takeaways

**Reduction picks which value represents the data; thresholds evaluate that value along a scale; value mappings translate values into human-readable labels.** All three must align with the operational question and raw query output. Last not null can mask scrape gaps, Mean can hide spikes, Count may only count samples, and Sum makes sense only for additive quantities.

Before handing over Stat, Gauge, or Bar gauge panels, verify units and 0–1 vs. 0–100 scales, base thresholds, boundary values below/at/above steps, numeric/string/regex/special mappings, and null/NaN/zero/No data states. **Panel thresholds are not alert rules; display mappings do not change raw data.** Cross-check with Time series, Explore, and Inspect Data, record expected/actual evidence, and clearly note any untested limits.
