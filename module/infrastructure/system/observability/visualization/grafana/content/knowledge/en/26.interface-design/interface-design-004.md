# Keeping Units, Color Conventions, and Labels Consistent

A Grafana dashboard can query Prometheus, Loki, and Tempo accurately and still lead readers to the wrong conclusion if panels do not share consistent units, colors, or naming. For example, a panel labeled **Latency (ms)** returns values in seconds; a panel displays errors in green because automatic palette selection picked it; or two series carry the label “Total” where one is request count and the other is error ratio. These presentation flaws slow down incident detection and analysis, especially when people switch back and forth between overview dashboards, diagnostic dashboards, and Grafana Explore.

This lesson belongs to the **Interface Design** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module scope covers designing Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. The focus here is establishing a **verifiable design convention** for **units, colors, and labels**, so each panel conveys exact data meaning and dashboards are read consistently.

> **Core Principle:** Units describe the quantity; labels describe **the subject and measurement**; colors indicate **meaning or state under a published convention**. Never let colors, legends, or panel titles substitute for metric definitions. **Changing a unit in Grafana usually alters presentation only—it does not fix a wrong calculation in the source query.**

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish raw value, data unit, display unit, scale, and format.
2. Select accurate units for ratios, percentages, seconds/milliseconds, bytes, bytes/s, requests/s, and counts.
3. Recognize common errors when converting rates, percentages, throughput, and histogram latencies.
4. Design a **semantic color convention** table for application and infrastructure dashboards.
5. Consistently use **Thresholds, Value mappings, Color scheme, and Field overrides** in Grafana.
6. Avoid relying on color alone to distinguish states; ensure legibility for colorblindness, grayscale prints, or low-contrast displays.
7. Name panels, fields, series, legends, axes, and variables using a shared glossary.
8. Distinguish **0**, **No data**, **Error**, **Unknown**, and **Stale** in Stat/Gauge/Table panels.
9. Apply unified conventions across Time series, Stat, Table, Bar gauge, State timeline, and logs/traces.
10. Verify conventions in Query inspector, Inspect Data, Explore, and saved dashboards.
11. Avoid distorting data meaning via transformations or unit overrides.
12. Build a UI review checklist before sharing or provisioning dashboards.

## 2. Three Layers to Distinguish: Data, Presentation, and Meaning

In Grafana, a panel combines **query result**, **field configuration**, and **visualization**.

~~~mermaid
flowchart LR
    S["Source<br/>Prometheus / Loki / Tempo"] --> Q["Query<br/>quantity and calculation"]
    Q --> D["Data frame<br/>field names, labels, values"]
    D --> F["Field options<br/>unit, decimals, mappings"]
    F --> V["Visualization<br/>color, legend, axis"]
    V --> R["Reader<br/>state interpretation"]
~~~

For example, the checkout service had 200 failed requests out of 10,000 requests over 5 minutes.

- **Mathematical value** of error ratio: 200 / 10,000 = **0.02**.
- **Intrinsic unit**: dimensionless ratio (fraction).
- **Desired display**: **2%**.
- **Operational meaning**: whether a 2% error ratio is severe depends on the SLO and actual traffic.
- **Color**: assigned only after defining thresholds and “good/bad” direction.

If the query returns 0.02 yet the panel chooses Percentage (0–100), the screen may show **0.02%**, 100× lower than reality. If the query already multiplied by 100, choosing Percentage (0–1) inflates the displayed number 100×.

### 2.1. A Convention Must Follow the Quantity, Not the Panel

Dashboards interpreting HTTP error ratio must share the same naming, unit, and threshold direction, whether one uses Stat and another uses Time series. Never invent ad-hoc units per panel.

### 2.2. Do Not Equate “Pretty” with “Clear”

More colors, extra decimal places, or verbose legends do not equal more information. A good interface quickly answers:
- What is this quantity?
- What is the scope and calculation window?
- What is the unit?
- Is the current value trustworthy?
- What is the state relative to defined thresholds?
- Where should I click to investigate?

## 3. Build a Measurement Dictionary Before Choosing Units

Before creating panels, an operations team should maintain a **measurement dictionary**. Each quantity defines a name, formula, source unit, display unit, good/bad direction, and notes.

| Quantity | Query Example | Source Unit | Display Unit | Interpretation |
|---|---|---|---|---|
| Request rate | `rate(http_requests_total[5m])` | requests/s | req/s | Request speed |
| Error ratio | `errors / total` | 0–1 | Percent (0.0–1.0) | Failed request ratio |
| p95 latency | `histogram_quantile(...)` | seconds | seconds/ms per format | 95th percentile duration |
| CPU usage ratio | CPU busy / CPU capacity | 0–1 | Percent (0.0–1.0) | Resource utilization level |
| Memory bytes | Working set | bytes | bytes (IEC if appropriate) | Capacity size |
| Network throughput | `rate(bytes_total[5m])` | bytes/s | bytes/s | Data transfer speed |
| Queue depth | Gauge | messages | Count | Pending work items |
| Queue oldest age | Gauge | seconds | Duration | Age of oldest message |
| Loki log rate | `rate(log-range[5m])` | entries/s | logs/s | Log entry frequency |
| Trace duration | Tempo span duration | duration | ms/s | Operation duration |

**Note:** Metric names in the table are illustrative only. Actual units must be verified from the documentation/instrumentation of the queried metric.

### 3.1. Terms Must Not Be Mixed

- **Request count:** number of requests in a window.
- **Request rate:** requests per second.
- **Error count:** number of errors, per error event definition.
- **Error ratio:** error count / eligible observations.
- **Error percentage:** error ratio multiplied by 100.
- **Latency:** duration.
- **Duration percentile:** percentile of a duration set.
- **Availability:** success ratio or percentage per contract.

“Traffic”, “Errors”, and “Performance” are useful topic groupings, not substitutes for specific quantity names.

## 4. Rules for Choosing Units in Grafana

Grafana lets you set **Standard options → Unit** per field. Control names and positions vary by version, yet the principles stay identical.

### 4.1. Unit Types

| Data Type | Example Value | Suggested Presentation |
|---|---:|---|
| Count | 1250 | 1.25k messages or Count, depending on context |
| Fraction 0–1 | 0.025 | 2.5% with Percent (0.0–1.0) |
| Percentage 0–100 | 2.5 | 2.5% with Percent (0–100) |
| Duration seconds | 0.42 | 420 ms or 0.42 s |
| Milliseconds | 420 | 420 ms |
| Bytes | 1048576 | 1 MiB if using IEC |
| Bytes per second | 1048576 | 1 MiB/s |
| Bits per second | 8000000 | 8 Mb/s if using SI |
| Temperature | 45 | 45 °C when measuring temperature |
| Epoch seconds | Unix timestamp | Convert to proper date/time format |

### 4.2. Units Change Display Only, Not Calculations

If a metric returns duration in **seconds**, do not merely rename the panel label to “ms”. Choose an appropriate Duration/seconds format so Grafana scales it properly, or **multiply the query by 1000** and set the milliseconds unit. Never do both unintentionally.

### 4.3. Automatic Prefix Scaling

Grafana can automatically switch between ms, s, KiB, MiB, k, or M depending on unit type and value. This aids readability, yet can hinder comparison if two panels switch to different prefixes. For panels compared directly side by side, lock units or state them explicitly in axes/tooltips when needed.

### 4.4. Choosing Decimal Places

- Message count: typically 0 decimals for integer-counting gauges.
- Request rate: 1–2 decimals depending on traffic volume.
- Error ratio: enough precision to reveal meaningful shifts without fabricating precision.
- Latency: few decimals when displayed in ms; more when values are tiny.
- Timestamp: use a proper datetime format rather than displaying an epoch number as a count.

**Rates and `increase()` can be fractional** due to interpolation/extrapolation; do not force them into integers just because the source metric is a counter.

## 5. Percent: Avoiding the Factor-of-100 Error

This is the first mistake to check whenever a dashboard shows implausible ratios.

### 5.1. Query Returning Fraction 0–1

PromQL example:

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

If result = 0.025, that is **2.5%**. In Grafana choose **Percent (0.0–1.0)** or its equivalent.

### 5.2. Query Returning Percentage 0–100

~~~promql
100 *
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

If result = 2.5, choose **Percent (0–100)**.

### 5.3. Both Ways Are Valid, Never Mix Them

| Query Result | Grafana Unit | Rendered Output |
|---:|---|---|
| 0.025 | Percent (0.0–1.0) | 2.5% |
| 2.5 | Percent (0–100) | 2.5% |
| 0.025 | Percent (0–100) | 0.025% — wrong intended meaning |
| 2.5 | Percent (0.0–1.0) | 250% — wrong intended meaning |

When using thresholds, they must also be on the **raw value scale received by the field**. For a fraction, a 5% threshold is **0.05**; for a percentage, that threshold is **5**.

### 5.4. Zero Denominator

With no traffic, the error ratio can be undefined or No data. Never force it to 0% and color it green to declare the system healthy. Display “No traffic” or “Insufficient data” when appropriate evidence exists.

## 6. Time Units: Seconds, Milliseconds, and Microseconds

### 6.1. Prometheus Histogram Latency

A histogram instrumented in seconds can be queried as:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{env="prod"}[5m])
  )
)
~~~

The output of `histogram_quantile` is in **seconds**, because `le` bucket boundaries are defined in seconds. Choose the matching duration unit.

### 6.2. Explicit Conversion to Milliseconds

~~~promql
1000 *
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{env="prod"}[5m])
  )
)
~~~

This query returns milliseconds; the panel can use the milliseconds unit. Note in the panel description that the query intentionally multiplies by 1000.

### 6.3. Tempo Span Duration and Loki Numeric Fields

- Tempo span duration is typically a duration value; check units when backends/plugins return tables/metrics.
- Loki may contain a JSON `duration_ms` field; using `unwrap duration_ms` to compute mean or quantiles returns values in ms unless converted.
- SQL sources may return durations in milliseconds, microseconds, or timestamp differences; inspect the SQL expression.

Do not place three series with different units on the same axis without normalizing first.

### 6.4. Timezone Differs from Duration

Timezone affects timestamp rendering, **not** duration scaling. 500 ms remains 500 ms whether the dashboard displays UTC or Asia/Ho_Chi_Minh. Never apply timezone offsets to durations.

## 7. Throughput, Bytes, and Bits: Avoiding Factor-of-8 and 1024 Errors

### 7.1. Bytes/s from a Counter

~~~promql
sum by (service) (
  rate(app_network_transmit_bytes_total{env="prod"}[5m])
)
~~~

If the metric is a bytes counter, `rate` produces **bytes/second**. Choose the matching bytes/s unit.

### 7.2. Bits/s Requires Conversion

To display bits/second:

~~~promql
8 *
sum by (service) (
  rate(app_network_transmit_bytes_total{env="prod"}[5m])
)
~~~

Choose bit/s. Do not choose bit/s for bytes/s values without multiplying by 8 or using an explicit conversion.

### 7.3. SI and IEC

| Prefix | Decimal SI | Binary IEC |
|---|---:|---:|
| kilo / kibi | 1 kB = 1,000 B | 1 KiB = 1,024 B |
| mega / mebi | 1 MB = 1,000,000 B | 1 MiB = 1,048,576 B |
| giga / gibi | 1 GB = 1,000,000,000 B | 1 GiB = 1,073,741,824 B |

RAM, filesystem capacity, and object sizes can use SI or IEC depending on team standards. Pick one convention and label clearly; do not title a panel “MB” when the unit scales as MiB.

### 7.4. Log Volume Is Not Request Rate

Loki:

~~~logql
sum by (service) (
  bytes_rate({env="prod", service="checkout"}[5m])
)
~~~

This is **log bytes/second**, not response bytes/second or requests/second. Title the panel “Log ingestion volume” or “Loki log bytes/s” instead of “Traffic”.

## 8. Count, Rate, Rolling Count, and Timestamp

Several metrics look like plain numbers yet read very differently.

| Expression | Meaning | Display Unit |
|---|---|---|
| `app_queue_messages_ready` | Ready messages at measurement time | messages |
| `rate(app_jobs_completed_total[5m])` | Job completions per second | jobs/s |
| `increase(app_jobs_completed_total[1h])` | Jobs completed in 1h | jobs/1h |
| `count_over_time(log-range[5m])` | Log entries in 5 minutes | log entries/5m |
| `time() - last_success_timestamp_seconds` | Time since last success | seconds/duration |
| `last_success_timestamp_seconds` | Unix timestamp of last success | datetime when properly converted/formatted |

### 8.1. A Result of 120 Can Mean Many Things

- 120 messages in queue.
- 120 requests/s.
- 120 log entries in 5 minutes.
- 120 seconds since the last successful run.

If the legend only says “120” or the panel only says “Current”, readers cannot tell what it means.

### 8.2. Rolling Count Is Not Rate

`count_over_time(...[5m])` returns log lines over a sliding 5-minute window. `rate(...[5m])` returns log lines/s. Two panels can share the exact same curve shape while having different Y-axes; distinguish **/5m** vs **/s** explicitly.

### 8.3. Timestamps Need Dedicated Formatting

Unix timestamps represent points in time, not durations. If using a Grafana date-time unit, verify the timestamp uses the expected resolution (seconds vs milliseconds). Choosing a date-time unit for seconds when a plugin expects milliseconds yields wrong dates; inspect in Inspect Data.

## 9. Color Conventions: Colors Must Carry Meaning

Color serves two distinct roles:

1. **Series identity:** distinguishing checkout, payment, and inventory on a chart.
2. **State indication:** normal, warning, critical, or unknown.

Do not mix both roles without explaining. Assigning purple to identify a service does **not** mean that service is in warning state.

### 9.1. Illustrative Convention Table

| Meaning | Suggested Representation | Accompanied By |
|---|---|---|
| **Normal / within objective** | Contrast-checked green | “OK”, value, threshold |
| **Warning / approaching limit** | Amber yellow | “Warning”, value above limit |
| **Critical / breached** | Red or high-contrast accent | “Critical”, threshold, timestamp |
| **Unknown / No data** | Neutral gray, pattern, or icon | “No data” |
| **Informational / neutral** | Blue or neutral palette | Series name/unit |
| **Maintenance / intentionally disabled** | Distinct neutral color | “Maintenance”, “Disabled” |

This is a starter example, **not a mandatory palette**. Organizations may adopt different palettes as long as conventions remain consistent, maintain sufficient contrast, and never misstate status.

### 9.2. Do Not Mechanically Color “Large Values” Red

Some large values are good:
- High job throughput when backlog is manageable.
- High cache hit ratio.
- High availability.

Some large values are bad:
- High error ratio.
- High oldest-message age.
- High p99 latency.

Some values have no fixed good/bad direction:
- High request rate.
- Moderate CPU utilization under autoscaling.
- Higher log volume after a deployment.
- Queue depth 0 in an idle environment.

Color must follow **metric semantics and agreed thresholds**, not merely numeric magnitude.

### 9.3. Same Color Does Not Mean Same Unit

Readers may compare red panels together, yet need to know each panel has its own threshold. Color is a navigational cue, not a replacement for SLO or SLA definitions.

## 10. Series Identity Colors and Legends

### 10.1. Keep Service Colors Stable When Useful

If checkout is blue on the overview dashboard and a different color on the diagnostic dashboard, viewers lose track. You can maintain a consistent color mapping by service across dashboards where continuous service identification matters.

### 10.2. Do Not Hardcode Too Many Colors

With dozens of services, manually mapping every color becomes unmaintainable and repetitive. Prefer:
- Showing top N series where appropriate.
- Filtering by service.
- Clear legends and tooltips.
- Palettes with sufficient separation for the series actually being compared.

### 10.3. Do Not Misuse Status Colors for Identity

If red always means Critical, do not also assign red arbitrarily to the payment service on every panel. Readers may mistake payment for constantly failing. Separate **series palette** and **state palette** consistently.

### 10.4. Color Plays a Supporting Role to Names

Legends must clearly state service/route/region; never force users to memorize “purple line is checkout” while hiding the legend.

## 11. Thresholds in Grafana

Grafana lets you configure **Thresholds** to define color-change points in many visualizations. Thresholds evaluate against the **numeric value of the field**, so they must match its scale.

### 11.1. Error Ratio Example

Suppose the query returns a 0–1 fraction. Illustrative thresholds:
- Normal: below 0.01 (under 1%).
- Warning: 0.01 to below 0.05.
- Critical: 0.05 and above.

A Stat can color according to thresholds while displaying percentage format.

### 11.2. Latency Example

Suppose the query returns seconds:
- Normal: below 0.2 s.
- Warning: 0.2 to below 0.5 s.
- Critical: 0.5 s and above.

If the same panel switches its query to milliseconds, thresholds must update correspondingly to **200** and **500**. Changing Unit alone without reviewing raw values easily breaks thresholds.

### 11.3. One-Sided vs. Two-Sided Thresholds

- **Higher is worse:** error ratio, latency, queue age.
- **Lower is worse:** availability, success ratio, free disk capacity.
- **Target range:** some quantities have a healthy middle band where both too low and too high warrant investigation.

Do not apply identical threshold configs to every field simply because they share a dashboard.

### 11.4. Thresholds Differ from Alert Rules

A **display threshold** changes color or draws a marker inside a panel. It does not create a Grafana alert rule, send notifications, or define a pending period. For alerting, configure separate rules/evaluators and keep threshold definitions synchronized via operational processes.

### 11.5. Why Document Threshold Sources?

Panel descriptions should note whether a threshold comes from an SLO, business requirement, runbook, or illustrative example. An ungrounded 500 ms red threshold looks authoritative while lacking credibility.

## 12. Field Options, Overrides, and Value Mappings

A single data frame can hold multiple fields. Grafana provides **Standard options** and **Overrides** to format individual fields or field groups.

### 12.1. Common Standard Options

- **Unit:** display unit.
- **Decimals:** decimal places.
- **Min / Max:** display bounds, depending on visualization.
- **Display name:** label shown.
- **Color scheme:** color assignment method.
- **Thresholds:** color transition points.
- **Value mappings:** convert specific values into configured labels and colors.

Exact option names and placement depend on Grafana version and panel plugin.

### 12.2. Override by Field Name or Matcher

For example, a Table returns fields:
- `queue`
- `ready_messages`
- `oldest_age_seconds`
- `ack_rate_per_second`
- `health_status`

Do not set every field to “seconds”. Use overrides:
- `ready_messages` → Count.
- `oldest_age_seconds` → Duration/seconds.
- `ack_rate_per_second` → messages/s.
- `health_status` → Value mapping.

### 12.3. Choose Stable Matchers

Overrides by field name, regex, or query ID are helpful, yet break if transformations rename fields or query aliases change. Avoid overly broad regex matchers that accidentally reformat unrelated fields.

### 12.4. Value Mappings for Status

Example status code from a datasource:

| Value | Display Label | Meaning |
|---:|---|---|
| 0 | OK | Healthy signal observed |
| 1 | Warning | Needs monitoring |
| 2 | Critical | Needs action |
| null/absent | No data | Unknown |

Mappings must reflect the source's contract. Never assume “no result” equals status 0, and never turn “UNKNOWN” into “OK”.

### 12.5. Field Overrides Do Not Fix Source Data

If a query produces the wrong ratio, an override merely makes it look plausible; fix the query first. If a field is already milliseconds while set to unit seconds, change the unit rather than silently adding a multiplication/division transformation without explanation.

## 13. Panel Labels: Name the Right Question

A strong panel title specifies:
- Quantity.
- Target/scope.
- Time window or aggregation when needed.
- Unit if the visualization does not show it clearly.

### 13.1. Good vs. Vague Name Examples

| Vague | Clearer |
|---|---|
| Traffic | Checkout request rate (req/s) |
| Errors | HTTP 5xx request ratio — 5m |
| Latency | Checkout p95 request duration |
| CPU | CPU usage by instance (%) |
| Logs | ERROR log lines/s — checkout |
| Queue | Ready messages by queue |
| Jobs | Last successful job run age |
| Health | Service availability over 30d |

### 13.2. Avoid Naming Beyond What Data Supports

If Loki query `rate({service="checkout"} |= "ERROR" [5m])` returns **log lines/s**, do not title it **Failed requests/s**, because a single request can emit multiple ERROR lines.

If a Tempo query only searches sampled traces, do not title it **Total requests**.

### 13.3. Panel Description Explains the Source

Example descriptions:
- “HTTP 5xx responses divided by all HTTP requests, rolling 5m, production only.”
- “p95 of request duration histogram; raw source unit seconds.”
- “ERROR log entries/s from Loki, not request failure rate.”
- “No data does not mean zero.”

Description does not replace a clear title. Keep titles concise and descriptions thorough enough for definitions.

### 13.4. Keep Terminology Identical Within the Same System

If one dashboard uses “error rate” to mean errors/s and another uses it to mean error percentage, readers will be confused. Standardize:
- **Error event rate:** events/s.
- **Request error ratio:** percentage of requests.
- **Error count:** events in window.
- **Availability:** success percentage per contract.

## 14. Legend Names, Labels, and Display Name

### 14.1. Labels in Prometheus Identify Series

Example:

~~~promql
sum by (service, region) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

The result carries `service` and `region` labels. Legends can use:
- service + region.
- Structured name built from both labels.
- Only service if region is locked by a dashboard variable.

Never drop region from the legend when series from multiple regions appear together.

### 14.2. Legend Templates

With Grafana's Prometheus datasource, legends commonly use label templates such as:

~~~text
{{service}} / {{region}}
~~~

Verify templates on real data; if a label is missing, the legend can become blank or duplicated. How labels are formatted in Query options and Display name depends on datasource/panel.

### 14.3. Do Not Give Multiple Series the Same Label

If two series are both named “Checkout” yet belong to different regions or versions, legend collisions prevent distinguishing them. Keep at least the grouping dimensions remaining in the query.

### 14.4. Labels Must Survive Transformations

Transformations like Rename by regex, Join by field, and Organize fields can alter field names. After transforming, check:
- Do unit overrides still match fields?
- Does the legend still distinguish series?
- Do data links using `__field.labels` still resolve values?
- Are Table column names still clear?

### 14.5. Do Not Put High-Cardinality IDs in Overview Legends

Trace IDs, request IDs, and user IDs do not belong in overview Time series legends. Keep them in Logs/Trace details or scoped diagnostic Tables with appropriate permissions.

## 15. X-Axis, Y-Axis, and Chart Bounds

### 15.1. Time Series Share the Time Axis

When two panels compare the same incident directly, use the same dashboard time range, timezone, and refresh context; mark any panel with a custom time override clearly.

### 15.2. Y-Axis Must Use Clear Units

Do not put requests/s, error %, CPU %, and latency seconds onto one Y-axis. Use dual-axis only when truly necessary, label axes/units clearly, and avoid implying shared scale.

### 15.3. Min/Max by Quantity

- Ratio fraction: can lock 0–1 to compare across the full scale.
- Percentage: 0–100 when multiplied by 100.
- Queue depth: no universal max unless capped by a finite capacity.
- Latency: can auto-scale to reveal shifts, while avoiding truncated axes that exaggerate differences.

When an axis does not start at 0, exercise extra care with bar charts and gauges because bar length can distort visual proportions.

### 15.4. Log Scale and Zero Values

Logarithmic scales help for data spanning orders of magnitude, yet zero/negative values cannot be plotted normally on a log scale. When using log scale, state it explicitly and avoid silently dropping or altering zeros/negatives without explaining data semantics.

### 15.5. Do Not Use Excessive Decimals to Fake Precision

p95 computed from histogram buckets is an approximation; displaying 0.123456789 s does not make the data accurate to nanoseconds. Choose rounding aligned with instrumentation and operational decisions.

## 16. Applying Conventions to Each Visualization

| Visualization | Display Priority | Common Mistake |
|---|---|---|
| **Time series** | Y-axis unit, legend, threshold bands | Mixing units, duplicate series names |
| **Stat** | Current value, unit, state, freshness | Null forced to 0, unclear colors |
| **Gauge** | Min/Max, thresholds, good/bad direction | 100% bar on unnormalized fraction |
| **Bar gauge** | Comparing same quantity across groups | Bars comparing mixed units, clipped axis |
| **Table** | Headers, field-level units, value mappings | One unit override applied to all columns |
| **State timeline** | State labels, colors, transition timestamps | Color only, missing state label |
| **Logs** | Level, timestamp, labels, text | ERROR level color matching service identity color |
| **Traces** | Span duration, status, service, operation | Reading total duration as sum of child durations |

### 16.1. Stat: Never Leave a Number Alone

A Stat displaying “4.2” is insufficient. Include title “Checkout 5xx request ratio”, unit 4.2%, and appropriate status or threshold context.

### 16.2. Table: One Formatting Contract per Column

Example queue table:

| Queue | Ready messages | Oldest age | Ack rate | Status |
|---|---:|---:|---:|---|
| payments | 12 | 4m 30s | 3.2 msg/s | Warning |
| email | 0 | — | 5.1 msg/s | OK |
| analytics | — | — | — | No data |

The **—** mark must be explained: not applicable vs. no data. Never reuse the same dash for both states if readers need to distinguish them.

### 16.3. State Timeline: Pair Color with Text

In a State timeline, every colored region needs a state label such as “Running”, “Pending”, “Failed”, or “Disabled”. Never force users to distinguish states by red/green alone.

### 16.4. Time Series: Legends Reflect Real Series

If `sum by(service, region)` yields multiple series, tooltips and legends must preserve both dimensions or provide filters narrowing down to one.

## 17. No Data, Zero, Null, Stale, and Error

This is where color and value mappings cause some of the worst misunderstandings.

| State | Meaning | Recommended Display |
|---|---|---|
| **0** | Measured and actually zero | 0 with proper unit |
| **No data** | Query returned no series/points with data | “No data” |
| **Null/gap** | A point in the series lacks a value | Gap or missing marker |
| **Stale** | Telemetry no longer updates reliably | “Stale data” when verifiable |
| **Query error** | Datasource/permission/timeout failure | “Query error” |
| **Not applicable** | Quantity does not apply to target | “N/A” |
| **Unknown** | Insufficient evidence to determine state | “Unknown” |

### 17.1. Why Never Color No Data Green?

A service error ratio Stat showing No data does not prove the service has zero errors. Prometheus might have stopped scraping or the query filter might be wrong. Green should only appear when **evidence confirms** a healthy state by definition.

### 17.2. Connect Null Values

Some Time series panels offer a setting to connect across gaps. While helpful for reading trends, it can hide telemetry outages. For service health or incident analysis, consider leaving gaps visible or noting interpolation clearly.

### 17.3. Zero Query Result vs. No Returned Series

`sum(rate(...))` may return no series when there is no data. If applying zero-filling, ensure absent series truly means zero rather than a down target or misconfigured data source.

### 17.4. Color Scheme for Unknown

Use neutral colors with clear labels for unknown; never reuse “OK” green merely because a default mapping treats null as 0.

## 18. Accessibility: Dashboards Must Work Without Color Distinction

Some users have difficulty distinguishing red/green, blue/purple, or close shades. Monitor calibration, control room lighting, and grayscale printing also diminish color differences.

### 18.1. Color + Text + Number

An alert indicator should include:
- Actual value.
- Unit.
- Threshold.
- Text “Warning” or “Critical”.
- Optional icon or shape if supported by the visualization.

### 18.2. Contrast and Font Size

- Avoid very light gray text on light gray backgrounds or dim red text on dark backgrounds.
- Test dashboards in both light/dark themes if the team uses both.
- Do not shrink titles/legends to illegible sizes on operational screens.
- Use short yet unambiguous labels.

### 18.3. Do Not Default to “Healthy” Color Without Data

Some plugins apply automatic theme colors. When health has not been computed, keep colors neutral. Define explicit status mappings for meaningful states.

### 18.4. Tooltips and Keyboard/Interaction

If readers must hover to discover what quantity is shown, the dashboard lacks self-description. Tooltips add detail; they should never be the sole place containing units or legends. Where possible, test navigation and clicks with real user groups.

### 18.5. Colors for Log Levels

Log levels like DEBUG, INFO, WARN, and ERROR often follow their own color conventions, while service health uses a separate palette. Never conflate the two layers: one ERROR log line does not automatically make an entire service Critical if it does not impact the SLO.

## 19. Consistency Across Metrics, Logs, and Traces

### 19.1. Metrics Provide Overview

Prometheus queries typically return time series and labels. Panel titles should specify:
- Quantity.
- Scope.
- Aggregation.
- Unit.

Example: “Checkout request rate — prod (req/s)”.

### 19.2. Logs Provide Events

Loki queries return log entries or numeric LogQL metric queries:

~~~logql
sum by (service) (
  rate({env="prod", service="checkout"} |= "ERROR" [5m])
)
~~~

The unit is **log entries/s**, not requests/s. If the panel plots log rate, legend uses service. If the panel displays individual log entries, level colors/labels carry different semantics than Time series threshold colors.

### 19.3. Traces Provide Spans

Tempo TraceQL:

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

This query finds spans exceeding 500 ms; it does not produce a latency percentile or requests/s. When opening trace views, keep service name, span name, duration, and status clear. Never title a trace list “p95 latency”.

### 19.4. Link Signals Without Conflating Quantities

One incident might show:
- Prometheus: 5xx request ratio 3%.
- Loki: ERROR log entries 20/s.
- Tempo: payment span 900 ms in one trace.

These three numbers describe three distinct viewpoints; do not place them into a single column named “Errors” or color them with identical severity without explicit rules.

### 19.5. Shared Scope Naming

Keep **service**, **environment**, **region**, **cluster**, and **namespace** consistent across dashboard variables and links, while remembering label keys can differ across Prometheus/Loki/Tempo. Map them explicitly in queries/links rather than relabeling UI controls in ways that imply identical scope when underlying scopes differ.

## 20. Design Framework for an Operational Dashboard

A convention set can organize dashboards into three tiers:

~~~mermaid
flowchart TD
    O["Overview<br/>SLO/error ratio/latency"] --> D["Diagnostic<br/>service, route, dependency"]
    D --> E["Explore<br/>logs, traces, raw queries"]
    O --> R["Runbooks and alerts"]
    D --> R
~~~

### 20.1. Overview: Few Quantities, Very Clear Names

Display 4–8 core signals, for instance:
- Availability (%).
- Error ratio (%).
- Request rate (req/s).
- p95 latency (ms).
- Queue oldest age (duration).
- Active incidents (count).

### 20.2. Diagnostic: More Dimensions Without Losing Units

Can include series by route, region, pod, or dependency. Series names must include the separating dimension; consider a Table when legends grow too long.

### 20.3. Explore: Detailed Data Retains the Glossary

When linking to Loki/Tempo:
- Preserve time, service, env, and region where appropriate.
- Note clearly that log event count is not request count.
- Preserve definitions of duration and status.
- Ensure proper permissions to target data.

### 20.4. Same Measurement Type, Same View

If p95 latency on overview uses ms, p95 latency for the same scope in diagnostics should use ms or a clearly noted conversion. If error ratio on overview queries a 0–1 fraction yet renders as %, diagnostics should also render as %.

## 21. Configuring a Consistent Grafana Panel

These steps apply across many visualization types; UI details vary by Grafana version.

1. Open the dashboard and edit the panel.
2. Select the appropriate datasource.
3. Run the query and inspect raw results in Query inspector/Inspect Data.
4. Confirm what unit the metric returns before adjusting presentation.
5. Choose the suitable visualization: Time series, Stat, Table, or Gauge.
6. Open **Standard options** and pick the correct Unit.
7. Set appropriate Decimals.
8. Configure clear Display name, legend, or field aliases.
9. Configure Thresholds/Value mappings against the **raw value scale**.
10. Pick an appropriate Color scheme for identity or status.
11. Use Overrides when fields have mixed units.
12. Test No data, zero, and error cases.
13. Add a panel description stating metric definition, window, and thresholds.
14. Click **Apply** and **Save dashboard**.
15. Reopen the dashboard, vary time range/variables, and verify every panel.

### 21.1. Use Field Overrides for Mixed-Unit Tables

For a table with columns “Errors (count)”, “5xx ratio (%)”, “p95 duration (ms)”:
- Query or transformation keeps explicit field names.
- Override count to zero decimals.
- Override ratio with matching Percent scale.
- Override duration with milliseconds if raw values are in ms.
- Do not apply one blanket Standard unit across all columns.

### 21.2. Recheck Field Options Whenever the Query Changes

If an old query returned seconds and a new query multiplies by 1000, keeping the old unit breaks display. After any calculation/aggregation edit, verify:
- Unit.
- Threshold values.
- Legend.
- Axis min/max.
- Data links.
- Value mappings.

## 22. Lab A — Standardizing Error Ratio and Latency

**Objective:** create two panels with accurate units and colors inside the same checkout dashboard.

### 22.1. Error Ratio

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

1. Run the query and note the raw value in Inspect Data.
2. Select unit **Percent (0.0–1.0)**.
3. Set title “Checkout 5xx request ratio — 5m”.
4. Set illustrative thresholds 0.01 (Warning), 0.05 (Critical).
5. Add a description explaining numerator/denominator and sufficient-traffic requirement.
6. Test a window with no requests and observe No data; do not force to 0%.

### 22.2. Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

1. Verify raw value returns seconds.
2. Choose seconds/duration unit or multiply query by 1000 and pick ms.
3. Set title “Checkout p95 request duration”.
4. Define thresholds in raw units, e.g., 0.2 s and 0.5 s.
5. Verify 0.42 seconds displays accurately as 420 ms, not 0.42 ms.

**Pass criteria:** Both panels use exact scales, thresholds are not off by a factor, and No data is never confused with Healthy.

## 23. Lab B — Multi-Unit Queue Table

**Objective:** build a queue Table with independent units and labels.

Assume data contains fields:
- `queue`
- `ready_messages`
- `oldest_age_seconds`
- `ack_rate_per_second`
- `health_status`

Steps:

1. Write queries or transformations returning one row per queue.
2. Use **Organize fields** to order and name columns.
3. Set Unit “Count” for `ready_messages`.
4. Set Unit “Duration” or seconds for `oldest_age_seconds`.
5. Set unit messages/s for `ack_rate_per_second`.
6. Configure Value mappings for `health_status`.
7. Set thresholds based on `oldest_age_seconds` SLA, rather than reusing one threshold for count.
8. Add description “Queue age is oldest message age, not p95 wait”.
9. Test empty queues and metrics with missing data.
10. Open in light/dark themes if needed.

**Pass criteria:** Readers distinguish count, duration, throughput, and status using title/headers/units alone, even without color.

## 24. Lab C — Keeping Labels Consistent Across Dashboards

**Objective:** preserve legends and labels when navigating from overview to diagnostic.

### 24.1. Multi-Dimension Query

~~~promql
sum by (service, region) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

1. Create a Time series, set unit req/s.
2. Configure legend template showing service and region.
3. Pick one service/region pair, record its label and identity color.
4. Create a diagnostic dashboard for the same quantity, preserving name and unit.
5. Create a data link passing service, region, and time range.
6. Follow the link, verify target dashboard does not drop region or change unit.
7. Alter query or rename field, then recheck overrides and link.
8. Verify readers still understand when colors change or are removed.

**Pass criteria:** Series identity stays clear across both dashboards; color is supportive, not the sole identifier.

## 25. Lab D — Distinguishing No Data from Healthy

**Objective:** create a job freshness Stat and test missing data.

Assume a scheduler emits the Unix timestamp of the latest successful run:

~~~promql
time()
-
app_scheduled_job_last_success_timestamp_seconds{job="daily-reconciliation"}
~~~

1. Verify the output is **seconds since last successful run**.
2. Choose duration/seconds unit.
3. Set title “Age since last successful run”.
4. Set thresholds based on job schedule and grace period.
5. Test when the job has never succeeded (missing series or uninitialized timestamp).
6. Test when scraper/exporter stops.
7. Use “No data” or “Never succeeded” mappings only when data supports distinguishing them.
8. Never render green if the query returns no data.
9. Document rules and verify dashboard after Save.

**Pass criteria:** Learners explain why zero, No data, stale, and Never succeeded are four separate concepts.

## 26. Common Errors and Fixes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Error ratio 0.03 displays 0.03% | Chose Percent (0–100) for fraction | Switch to Percent (0.0–1.0) |
| Error ratio 3 displays 300% | Chose Percent (0–1) after ×100 | Use Percent (0–100) |
| p95 0.5 s labeled 0.5 ms | Renamed title without rescaling | Verify raw seconds and unit |
| Network byte/s wrong as bit/s | Chose bit/s without ×8 | Convert first or use matching unit |
| RAM shows “MB” on IEC scale | Mixed SI/IEC | Align unit and symbol consistently |
| Legend has two “Checkout” entries | Dropped region/version | Include distinguishing dimension |
| Table sets every column to “seconds” | Standard options unit applied globally | Override per field |
| Red appears on high throughput | Threshold assumed higher-is-worse | Clarify metric direction |
| Green Stat during No data | Null/No data mapped to zero | Separate No data from zero |
| Time series bridges downtime | Connect null values hides gap | Show gaps or note interpolation |
| Two dashboards color same ratio differently | Inconsistent thresholds/palettes | Standardize threshold/state palette |
| Query switched from seconds to ms, wrong color | Threshold still in seconds | Update threshold to raw scale |
| Legend breaks after transformations | Rename/Join altered field labels | Recheck Display name, overrides, links |
| Unreadable rainbow chart | Too many series | Filter/top N, Table, stable legend |
| Dark theme lacks contrast | Text/line colors too close to background | Check contrast on both themes |
| TraceQL search labeled p95 | Confused trace search with aggregate | Title accurately to query output |
| Log rate called request rate | Confused log entries with requests | Fix title/unit and source description |
| Excessive decimal places | Unsuited auto formatting | Set Decimals to useful precision |
| Job age 1.7e9 s | Subtracted from metric already an age, or zero timestamp | Verify metric definition |
| Dual-axis implies fake correlation | Two differently scaled series | Split panels or label axes clearly |
| Unknown colored “OK” | Default mapping omits missing state | Add Unknown/No data mapping |
| Vague panel title | “Status”, “Errors”, “Latency” | Add quantity, scope, window/unit |
| Color treated as sole identity | Missing legend/labels | Keep labels, tooltip, values, shapes if available |

## 27. Self-Check Questions

**Question 1.** Query returns 0.025 and must display 2.5%. Which unit should you pick?

**Question 2.** Query already multiplied ratio by 100 and returns 2.5. Which unit should you pick?

**Question 3.** `histogram_quantile` returns 0.42 seconds. To show 420 ms, what are the valid options?

**Question 4.** Why must ratio thresholds change when a query switches from fraction to percentage?

**Question 5.** By what factor do bytes/s and bits/s differ?

**Question 6.** How do MB and MiB differ?

**Question 7.** Why avoid coloring every large value red?

**Question 8.** How do series identity colors differ from state colors?

**Question 9.** Why should “No data” not be mapped to 0 and colored green by default?

**Question 10.** In a Table with queue depth and age seconds columns, why are field overrides needed?

**Question 11.** A legend has two series both named “Checkout” for different regions. How should you fix this?

**Question 12.** What does LogQL `rate(...[5m])` measure given a log range?

**Question 13.** Do display thresholds in Grafana automatically send alerts?

**Question 14.** Why isn't p95 latency with 9 decimal places necessarily more accurate?

**Question 15.** When changing a query or transformation, which presentation settings must be rechecked?

### Suggested Answers

1. **Percent (0.0–1.0)**.
2. **Percent (0–100)**.
3. Pick a duration unit matching seconds, or multiply the query by 1000 and use milliseconds; do not multiply twice.
4. Thresholds evaluate against raw field values: 5% is 0.05 as a fraction, 5 as a percentage.
5. 1 byte = 8 bits, so multiply bytes/s by 8 to get bits/s.
6. 1 MB = 1,000,000 bytes; 1 MiB = 1,048,576 bytes.
7. Good/bad direction depends on the metric; high throughput may be good while high error ratio is bad.
8. One distinguishes services/series; the other encodes defined severity/status.
9. Absence of data proves neither zero value nor Healthy state.
10. The two fields have different units; each field needs its own unit and thresholds.
11. Keep region in the legend or filter down to a single region.
12. Matching log entries per second, not automatically requests/s.
13. No; separate alert rules are required.
14. Queries, histograms, and sampling limit accuracy; extra decimals do not improve measurement precision.
15. Unit, decimals, thresholds, value mappings, color scheme, legend, axis bounds, and data links.

## 28. Pre-Publish Dashboard Checklist

- [ ] Every panel has a title accurately stating quantity and scope.
- [ ] I know the exact unit of the raw query result.
- [ ] I do not confuse 0–1 fractions with 0–100 percentages.
- [ ] Thresholds match the query's raw value scale.
- [ ] Histogram p95/p99 units match the underlying bucket units.
- [ ] Duration seconds and milliseconds are never scaled twice.
- [ ] Bytes/s and bits/s are converted properly.
- [ ] SI/IEC conventions are consistent and labeled accurately.
- [ ] Count, rate, rolling count, and timestamp use distinct appropriate units.
- [ ] Legends retain dimensions that genuinely distinguish series.
- [ ] Display names and transformations do not strip required labels.
- [ ] Field overrides match only intended fields.
- [ ] Color schemes separate series identity from severity.
- [ ] Good/bad colors derive from semantics/SLO, not mere magnitude.
- [ ] Warning/Critical/No data have clear text labels and sufficient contrast.
- [ ] Status never depends on color alone.
- [ ] No data is never forced into zero/Healthy without evidence.
- [ ] Directly compared panels share time range and timezone.
- [ ] Dual-axis or log-scale usage is explicitly explained.
- [ ] Description states metric definition, query window, and threshold source.
- [ ] Decimal places match data accuracy.
- [ ] Links to dashboards/Explore preserve units and key variables.
- [ ] Tested light/dark themes, narrow viewports, and long tables/legends.
- [ ] Verified in Query inspector/Inspect Data.
- [ ] Saved, reopened, and tested with real values, zero, No data, and errors.

## 29. Key Takeaways

**Consistency in Grafana design starts with data definitions.** Units follow the measurement: requests/s is not request count, fraction is not percentage, seconds is not milliseconds, bytes/s is not bits/s. Configure Standard options and Field overrides to render values accurately; whenever a query changes scale, recheck thresholds and labels.

**Color must convey agreed meaning.** Separate series identification colors from status colors, align good/bad direction with SLOs, and never rely on color as the sole cue. Value mappings must distinguish zero, No data, Unknown, and Error, avoiding “Healthy” displays when telemetry is missing.

**Labels are a contract with readers.** Panel titles, axes, legends, and Table headers must specify quantity, scope, and unit. Maintain a shared glossary from Prometheus metrics to Loki logs and Tempo traces, verifying after transformations, links, and provisioning. A well-designed dashboard lets operators read data accurately even without color: **what is measured, where, over which window, in which unit, and what action to take**.
