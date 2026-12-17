# Setting Min, Max, and Fallback Values for Missing Data

A Grafana dashboard might show a Gauge bar "CPU 95%", an error table showing "0%", and a Stat tile saying "N/A". Yet viewers can only trust those numbers when they know the **scale range**, **data unit**, and **meaning of missing data states**. A `0.95` ratio with the wrong percent unit can be read as 0.95% or 95%; a 2,500 ms latency with Max 1,000 ms can peg the Gauge full without showing the overshoot; a dropped sample rendered as "0" can mislead on-call engineers into thinking errors vanished.

This lesson belongs to the **Field Customization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. In this module, learners design dashboards and query metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. The focus here is **Field standard options**—specifically **Min**, **Max**, and **No value**—along with designing field overrides so panels represent data faithfully.

After this lesson, you will be able to:

- Explain the differences among **source values**, **units**, **Min/Max display scales**, **thresholds**, and **missing-value states**.
- Choose appropriate Min/Max bounds for ratios, percentages, counts, latencies, capacities, gauges, and time series.
- Distinguish automatic scale determination, fixed bounds, per-field bound calculation options, and panel-specific axis options.
- Use **No value** and **Value mappings** to display "No data yet" instead of conflating null, empty series, and valid zero.
- Configure overrides by field name/type without accidentally applying one Min/Max across quantities with different units.
- Verify behavior in Stat, Gauge, Bar gauge, Table, Time series, and alerting scenarios.
- Test edge cases and document results clearly enough for others to reproduce.

## 1. Separate Data from Presentation Before Customizing Fields

Grafana receives data from sources as **data frames** containing fields and values. Next, the panel applies **transformations**, **field options**, **overrides**, and visualization-specific rendering. These four layers are related but distinct.

```mermaid
flowchart LR
    A["Sources: Prometheus / Loki / Tempo"] --> B["Query: numbers, series, tables"]
    B --> C["Data frames + transformations"]
    C --> D["Field options: Unit, Min, Max, No value"]
    D --> E["Visualization: Stat / Gauge / Table / Time series"]
    E --> F["On-call engineer reads result"]
    G["Thresholds / value mappings / overrides"] --> D
```

For example, a Prometheus query returns `0.072`, meaning **7.2%** if the metric is defined as a 0–1 ratio. Grafana can:

- Format the number as `7.2%` using the matching unit.
- Set Min = `0`, Max = `1` so a Gauge represents 7.2% of the full scale.
- Color yellow/red using thresholds aligned with operational targets.
- Display fallback text if the query yields no usable value.

These operations **do not modify the `errors / requests` formula** computed in Prometheus. A plausible-looking displayed value can still be wrong if the numerator, denominator, labels, or query window are incorrect.

| Concept | Example | Role | Must Not Be Mistaken For |
| --- | --- | --- | --- |
| **Data value** | `0.072` | Query or calculation result | Automatically carrying a percent unit if undefined |
| **Unit** | Percent (0.0–1.0) | On-screen formatting/interpretation of unit | Recomputing a ratio from counters |
| **Min/Max** | `0` and `1` | Sets display scale bounds for applicable fields/panels | Restricting backend to return values only inside range |
| **Thresholds** | Yellow from 2%, red from 5% | Classifies/colors values by condition | An active Grafana-managed alert rule |
| **No value** | "No data yet" | Fallback text when no suitable display value exists | Imputed or recomputed source data |
| **Value mappings** | `null → "Unknown"` | Maps specific values/states to intentional text/color | Creating real samples or fixing queries |
| **Transformation** | Add field, Join, Reduce | Can change panel input structure and values | Equivalent to field formatting |

**Principle:** if the question is **"how was the number calculated?"**, inspect the query and transformations. If the question is **"how should that number be read?"**, inspect unit, Min/Max, mappings, and visualization.

## 2. What Do Min and Max Do?

**Min** and **Max** in field configuration typically set lower and upper bounds of the **display scale**. They are especially visible in Gauge, Bar gauge, Table gauge cells, and visualizations that use bounds to compute fill level or axis range.

Example utilization gauge:

```text
Data value:          0.75
Unit:                Percent (0.0–1.0)
Min:                 0
Max:                 1
Expected display:    75%
Gauge bar:           ~75% of scale
```

If Max is mistakenly set to `100` while data stays in 0–1, the Gauge bar fills only **0.75%** of the track even though the label reads 75%. Conversely, if the query returns `75` on a 0–100 scale and you set Max = `1`, the bar saturates very early.

### 2.1. Min/Max Are Not Data Filters

Setting Min = 0, Max = 100 on a latency field currently at 250 ms **does not change 250 into 100** in Prometheus. However, the visualization may **saturate**, clip drawing, clamp, or render out-of-range depending on panel type and version. Therefore:

- Never infer that the true value is capped at Max.
- Inspect raw values in Explore/Inspect Data whenever a Gauge hits its ceiling.
- If values can exceed Max, provide clear numeric text, overshoot indicators, and a reasonable scale.
- Never use Min/Max to cover up broken measurements or invalid data.

**Example:** actual p95 latency is **2,500 ms**, but Gauge Max is set to **1,000 ms**. A full bar indicates the value is at or above the visual cap, not "p95 = 1,000 ms". Labels, printed numbers, and tooltips must convey the real value; for investigating latency, a Time series with an appropriate axis is usually better than a tightly capped Gauge.

### 2.2. Consider the Domain of Each Quantity

| Quantity | Raw Data | Min/Max to Consider | Notes |
| --- | --- | --- | --- |
| Error ratio in 0–1 | `0.05` = 5% | `0` to `1` | Choose Percent (0.0–1.0) |
| Error ratio in 0–100 | `5` = 5% | `0` to `100` | Choose Percent (0–100) |
| Memory usage percent | 0–100 if query multiplies by 100 | `0` to `100` | Verify which scale the query returns |
| Queue fill with fixed capacity | 72 of 100 slots | `0` to `100` slots | Max should reflect **real** capacity, not an arbitrary guess |
| In-flight requests | Integer gauge | `0`, and Max when limit is known | Without a physical limit, avoid arbitrary caps |
| CPU utilization per core | Formula-dependent | 0–1 or 0–100 | Avoid confusing multi-core total with single-core % |
| p95 latency | ms or seconds | Usually Min `0`, Max per context | Do not use Max as a cap hiding outliers |
| Delta/gain or temperature | Can be negative | Min can be negative | Fixing Min = 0 hides negative values |
| Cumulative counter | Grows over lifetime and resets | No simple fixed total ceiling | Plot `rate/increase` for operational monitoring |

Good bounds depend on the question: for **percentage Gauges**, fixed 0–100% enables comparison; for **latency**, capping too low hides incident severity; for **signed deltas**, starting at 0 is wrong.

## 3. Automatic or Fixed Min/Max?

In many visualizations, Grafana can compute the range automatically from the data. Depending on version and panel type, related options include **Min**, **Max**, **Field min/max**, or axis bounds like **Soft min/Soft max**. Distinguish their intents instead of assuming they behave identically.

### 3.1. Automatic Scale

When the system auto-scales to current data, charts utilize panel space well. However, two Gauges can both look "80% full" even when one field is 8/10 and the other is 80/100 if each field normalizes to its own observed range.

**Pros:** makes variations within current data clearly visible.

**Cons:** changing time range or data shifts the scale, making visual comparison across panels/fields inaccurate.

### 3.2. Fixed Scale

Setting **fixed Min/Max** fits natural domains or agreed comparison benchmarks: 0–100 percent, a queue with known capacity, known total memory, or team-agreed SLO scales.

The benefit of fixed scales is that **colors/bar lengths can be compared across targets**. The downside is that when values exceed the domain, bars saturate and no longer show overshoot magnitude. Always inspect actual numbers and flag out-of-range states.

### 3.3. Per-Field "Field Min/Max"

In visualizations with a **Field min/max** option, the range can be computed independently per field/series instead of sharing one min/max. This helps when series have very different units or magnitudes, but easily creates an **illusion of equivalence**.

Example:

| Service | Actual Queue Depth | Max from Current Data | Expected Fill |
| --- | ---: | ---: | --- |
| checkout | 100 | 100 | 100% |
| payment | 5 | 5 | 100% |

If each service takes Max from its own current peak, both bars look full despite differing by 20x. For operational triage panels, choose a **shared scale** when comparing absolute magnitudes, or clearly label that each field has its own scale.

### 3.4. Soft Min/Max vs. Hard Min/Max

In some panels like Time series, **Soft min** and **Soft max** are axis suggestions: they ensure the axis spans a desired region while still expanding if data exceeds it. By contrast, hard limits or Standard options Min/Max can constrain the rendered region more strictly depending on the panel.

Do not assume every panel type shares the same names or behavior. When configuring, note:

1. Is this **field Min/Max**, **axis Min/Max**, or **Soft min/max**?
2. How are actual values exceeding Max displayed?
3. Does the scale apply panel-wide or per field?
4. Does changing the time range cause automatic bounds to shift?

**Verification:** test with an intentionally out-of-bounds value in lab data, observing raw values, axes, and gauge bars. Do not generate abnormal load on production systems.

## 4. PromQL Examples: Know the Scale Before Choosing Unit

### 4.1. HTTP 5xx Ratio on a 0–1 Scale

Suppose Prometheus has counter `http_requests_total` with labels `service`, `environment`, `status`. Error ratio query:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__rate_interval]
  )
)
```

A result of `0.072` means **7.2%** when total requests in the window are valid and the denominator is positive. For Stat/Gauge:

| Option | Illustrative Configuration |
| --- | --- |
| Unit | Percent (0.0–1.0) |
| Min | `0` |
| Max | `1` |
| Decimals | `1` or `2` as needed |
| No value | "Insufficient data" |
| Example Thresholds | Warning level per real SLO; in lab, 2% and 5% can be used |

**Failure case:** if numerator and denominator do not share identical filters, unit/Min/Max cannot fix a miscalculated ratio. If the denominator is 0, results may be non-finite or empty; do not set No value = `0%` to make things look normal.

If you change the query to `100 * ratio`, results move to 0–100. Update **both Unit and Min/Max** accordingly, not just the label.

### 4.2. Illustrative CPU Utilization

With node-exporter, counter `node_cpu_seconds_total` has labels `instance`, `cpu`, `mode`. One way to estimate average **non-idle CPU share across cores** per instance is:

```promql
1 - avg by (instance) (
  rate(
    node_cpu_seconds_total{
      mode="idle"
    }[5m]
  )
)
```

On properly instrumented instances, values are typically interpreted on a **0–1** scale; e.g., `0.83` ≈ 83% average non-idle time. You can set Min = 0, Max = 1, and unit Percent (0.0–1.0).

Do not confuse this expression with **total CPU cores consumed**. A different query summing across cores can exceed 1; setting Max = 1 on core consumption is misleading. CPU metrics have different bounds depending on labels, goals, and aggregation.

### 4.3. Memory Gauge: Percentage and Bytes

If Prometheus has memory gauges from node-exporter:

```promql
1 -
(
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
```

With proper vector matching on the same instance, the result is the fraction of memory **not available** per those two metrics' definitions; this is not identical to every OS definition of "used memory".

If displaying the **ratio**: Unit Percent (0.0–1.0), Min = 0, Max = 1.

If displaying **available bytes** directly: Unit bytes, Min = 0, and Max can be derived from `MemTotal` of the same instance when depicting capacity. Never set Max = 1 on a field returning billions of bytes.

### 4.4. Latency Should Not Treat a Display Cap as a Definition

A p95 query from a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

The sample metric uses **seconds**, not milliseconds. A result of `1.4` is **1.4 seconds**, or 1,400 ms. In Time series, use an appropriate duration/seconds Unit, Min = 0, and consider Soft max to still see spikes beyond expectations. In a Gauge capped at 1 second, operators must be informed when real numbers **exceed the scale**, rather than calling it "system max 1 s".

## 5. No Value: Replacing Display Text Without Inventing Measurements

**No value** in Standard options specifies text shown where a panel lacks a displayable value—e.g., "N/A", "No samples yet", "Unknown", or "—". This is a **presentation rule**, not a raw data fix.

### 5.1. Distinguish Four Situations

| State | Example | Meaning | What Should Appear? |
| --- | --- | --- | --- |
| **Valid zero value** | Error counter properly measured, `rate = 0` | Data exists and no errors recorded by this measure | `0` or `0%` with proper unit |
| **Field contains `null`** | Table has a service row, latency field is null | Row exists, field has no usable value | "No measurement" or "—" |
| **No series/frame** | Selector matches nothing, target vanished | Query returned no target object to read | "No data"/missing data state; investigate cause |
| **`NaN` or non-finite value** | `0/0`, undefined division | Mathematically invalid result for KPI | "Undefined" or verified special state |

In Grafana, **No value** is not guaranteed to handle every case identically: a frameless panel, a null field, a NaN value, a query error, or a missing series may take different code paths. **Test directly** in your visualization/version.

In particular, **No data** differs from **Error**: an empty query result is not the same as a query timeout, permission error, or backend failure. An "N/A" string on a Stat does not explain the cause, so operational dashboards need freshness/scrape signals or clear error reporting.

### 5.2. Choose Replacement Text Semantically

| Case | Recommended String | String to Avoid |
| --- | --- | --- |
| Insufficient observations to compute p95 | "No p95 data yet" | "0 ms" |
| Error ratio when denominator is invalid | "Undefined" | "0% errors" |
| Queue gauge lost samples | "No recent samples" | "Queue empty" |
| Expected service lacks series | "Missing telemetry" **only once verified** | "Offline" without evidence |
| Table field lacks metadata | "—" or "Undeclared" per source | "Does not exist" if unverified |

Never set No value to "Healthy", "OK", or 0 to hide telemetry gaps. This is especially dangerous for latency, error rate, availability, and metrics that trigger paging.

### 5.3. No Value vs. Value Mappings

**Value mappings** map values or state categories via rules such as exact value, numeric range, regex, or **special values** like Null/NaN when supported by your version. Mapping `0 → "No measured errors"` can help on verified counters; mapping `null → "No measurement yet"` is safer for missing data.

In practice:

1. Use **No value** as a general fallback where values are missing.
2. Use **Value mappings** when distinguishing multiple states with distinct text/colors/labels.
3. Document which items are **raw numeric data** vs. **display text only**.
4. Test null, empty series, NaN, and query errors to confirm rules take effect on the right display path.

If a mapping converts `null` to "Healthy", panels reading that field appear safe even when observability breaks. Value mapping is a reading UX choice, never a substitute for telemetry health monitoring.

## 6. Handling Missing Data Across Stat, Gauge, Table, and Time Series

The same data frame can render differently across visualizations.

### 6.1. Stat: Last vs. Last Not Null?

Stat usually requires a **calculation** (Reduce) to pick a representative value:

- **Last:** takes the final value in the result, which may reflect a trailing null if the frame ends with null.
- **Last not null:** picks the last **non-null** value available, which could be a measurement from minutes ago.
- **Mean/Max/Total:** summarizes the series by another calculation, requiring clear explanation of the question and unit.

If a collector disconnects after 10:15, a Stat using **Last not null** may keep showing p95 from 10:15 when the dashboard is at 10:30. Even though that is expected reducer behavior, **reading it as "current p95" is wrong**. When freshness matters, track the last sample timestamp or collection health alongside it.

If the query truly **returns no series**, Last not null cannot invent a real measurement. No value or the panel's No data state appears depending on reducer and visualization handling.

### 6.2. Gauge and Bar Gauge: Value and Scale Must Match

Gauge uses Min/Max to represent fill percentage. Examples:

| Field | True Value | Min/Max | Reasonable Display |
| --- | ---: | --- | --- |
| Error ratio | `0.08` | 0–1 | 8% |
| Memory utilization | `0.92` | 0–1 | 92% |
| Queue depth | `75` | 0–100 slots | 75 slots out of 100 capacity |
| p95 latency | `2.5` seconds | 0–1 second (too narrow) | Must show overshoot; do not interpret as "physical ceiling reached" |

In a multi-field **Bar gauge**, distinguish a **shared** scale from **per-field** scales. When two bars have different units—e.g., requests/s and milliseconds—it is better to split columns/fields or separate panels rather than force a meaningless single scale.

When Gauge receives No data, fallback text helps viewers understand the state, but it **must not be colored like value 0**. Check specifically how empty gauges, placeholders, or mapped colors render in your version.

### 6.3. Table: A Null Cell Is Not a Missing Row

Suppose a Table joins a traffic query and a latency query by `service`:

| Service | Requests/s | p95 | Note |
| --- | ---: | ---: | --- |
| checkout | 120 | 800 ms | Both measurements present |
| catalog | 100 | — | Latency query has no value |
| payment | — | — | Row exists from catalog/inventory source, telemetry missing |

With an **outer join**, rows are kept and unmatched cells hold null. With an **inner join**, a row disappears completely when one side lacks data. Setting No value **only replaces text in blank cells**; it does not restore dropped rows and does not prove values are 0.

If you need to see all **expected** services, pull the list from inventory or a reliable source; relying solely on two metric queries drops services whenever both lack series.

### 6.4. Time Series: Min/Max, Nulls, and Line Connection

In Time series, Min/Max or axis options adjust axis bounds. They **do not fill missing samples**. Gap-handling options like **Connect null values** (version/panel dependent) control drawing lines across nulls, which is completely different from No value in Stat/Table.

If CPU data has gaps due to scrape failures:

- **Do not connect:** preserve gaps so on-call engineers see missing measurements.
- **Connect across nulls:** lines look continuous without adding real samples.
- **Fill zero via query/transformation:** inserts synthetic 0s per rule, risking hiding telemetry outages.

Only use fill/connect when **source semantics permit**. A p95 query with no samples does not mean p95 = 0 ms.

## 7. Field Overrides: Applying Min/Max/No Value to the Right Targets

A Table panel might contain error rate (%), p95 latency (ms), and requests/s. Setting **defaults** Min = 0, Max = 1 for the whole table applies an unsuitable scale to milliseconds or requests/s. Use **Field overrides** to configure individual fields or groups.

### 7.1. Defaults vs. Overrides

| Configuration Scope | Effect | Example |
| --- | --- | --- |
| **Field defaults** | Applies to fields lacking more specific overrides | No value = "—" for entire Table |
| **Override by field name** | Sets custom options for matching field name | Error rate: unit %; Min=0, Max=1 |
| **Override by regex** | Applies to field names matching pattern | Names containing `latency` → time unit |
| **Override by field type** | Applies by supported field type | Number fields formatted numerically |
| **Override by query/Ref ID** | When matcher/panel/version supports it | Differentiate A/B/C results |

Matcher names and precedence can vary across versions. If multiple overrides match the same field and property, the outcome may depend on application order; **verify the final effect** on the panel rather than guessing.

### 7.2. Multi-Unit Table Example

Suppose a Table has three numeric fields:

| Field Name | Sample Value | Correct Configuration |
| --- | ---: | --- |
| `error_ratio` | 0.072 | Unit Percent (0–1), Min=0, Max=1, No value="Undefined" |
| `p95_latency_ms` | 1450 | Unit milliseconds, Min=0, leave Max uncapped if unnecessary |
| `requests_per_sec` | 280 | Unit requests/s, Min=0, Max per real capacity or auto |

Conceptual steps:

1. In **Field defaults**, set No value = "—" and only settings truly valid for all fields.
2. **Add override** matching `error_ratio`; set unit %, Min=0, Max=1, and a No value text appropriate for uncomputable ratios.
3. Add an override matching `p95_latency_ms`; set unit ms, Min=0, without leaving Max=1.
4. Add an override for `requests_per_sec` specifying its unit and bounds.
5. Use **Inspect Data** and test an abnormal/missing value to confirm which field received which override.

If field names change after `Organize fields` or query aliases, name-based matchers can **stop matching**. For maintainable dashboards, keep field names stable and re-verify overrides whenever queries/schemas change.

### 7.3. Notes on Regex and Scalability

A regex matching `.*latency.*` might accidentally apply milliseconds to `latency_seconds`. Distinguish **units encoded in field names** and write narrow regexes or exact matchers. Tempo trace data may use nanoseconds or microseconds depending on source/view; never assume every field containing "duration" is milliseconds.

Do not "reuse" a single Min/Max override across CPU ratio, HTTP error ratio, and latency merely because all are numbers.

## 8. Thresholds, Colors, and Value Mappings: Boundaries Distinct from Min/Max

**Min/Max set the scale**, whereas **Thresholds** classify values for colors/states. A threshold can lie inside, on the boundary of, or outside the display scale; wrong units make colors wrong even when queries are right.

Example for a 0–1 HTTP 5xx ratio in a lab:

| Raw Value | Display | Example Color Level |
| --- | --- | --- |
| 0.005 | 0.5% | Neutral/green if policy permits |
| 0.030 | 3.0% | Yellow from 2% |
| 0.072 | 7.2% | Red from 5% |
| `null` | "Undefined" | Do not color green simply due to missing number |

The **2%/5% thresholds are lab illustrations only**, not universal SLOs for every service. If the query returns 0–1, thresholds must be **0.02** and **0.05**; entering 2 and 5 fails to trigger proper % colors on raw values.

### 8.1. Colors Do Not Prove Alerting Conditions

A Gauge turning red because error ratio exceeds a threshold is purely **panel presentation**. Grafana-managed alerting requires a **server-evaluated query/expression** running on a schedule, with No Data/Error policies. Field Min/Max, No value, value mappings, and color changes **do not modify alert rule evaluation**.

Therefore:

- Configure thresholds for viewer experience based on team-agreed definitions.
- For incident notifications, configure separate alert rules and test with real data, No Data, and query errors.
- Never treat "No value = OK" as a way to silence alerts.
- When an alert differs from a panel, inspect query, reduction, time range, backend, permissions, and policies—not just gauge color.

### 8.2. Do Not Substitute Color Scales for Units

If a p95 column is **milliseconds**, threshold 1,000 means 1 second; if the query returns **seconds**, the same threshold 1,000 means 1,000 seconds. Whenever changing units, audit all of:

- Unit and actual numeric values returned by the query.
- Min/Max.
- Thresholds.
- Range-based Value mappings if any.
- Panel/tooltip descriptions.

A "red" number is only useful when scale, unit, and condition carry the right semantics.

## 9. Example `fieldConfig` Configuration for Dashboards as Code

In **provisioning** or version-control workflows, field customization options are typically saved in the panel's JSON configuration, such as under `fieldConfig` below. This is an **illustrative snippet for a 0–1 ratio field**, not a complete dashboard JSON or fixed schema across all Grafana versions:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percentunit",
      "min": 0,
      "max": 1,
      "noValue": "No data yet",
      "thresholds": {
        "mode": "absolute",
        "steps": [
          {"color": "green", "value": null},
          {"color": "yellow", "value": 0.02},
          {"color": "red", "value": 0.05}
        ]
      }
    },
    "overrides": []
  }
}
```

This example assumes the panel has only an **error ratio** and lab thresholds. If a table contains multiple field types, do not apply defaults Min=0/Max=1 to all of them; use overrides per field. Field names and JSON structures can vary across versions/visualizations; in operations, export the configuration **actually produced by Grafana** and verify after import.

### Post-Provisioning Verification

1. Does the data source UID match the target environment?
2. Are field names/Ref IDs from queries/transformations preserved?
3. Do Min/Max apply to the right fields and units?
4. Does No value render properly for nulls and empty data frames?
5. Are color thresholds on the same scale as the source data?
6. Do field data links preserve service/environment and time range?
7. Does the imported dashboard honestly display **values exceeding Max** and **No Data**?

A successful JSON import only proves the system accepted the syntax; it **does not prove** numbers are understood and presented accurately.

## 10. Investigation Scenario: A "0% Errors" Gauge Masks a Collection Outage

**Hypothetical Data:** Grafana has a **Checkout HTTP 5xx ratio** panel whose source query returns error ratio in 0–1; Gauge Min=0, Max=1, unit Percent (0.0–1.0). On-call sees an 8% error ratio, then suddenly the gauge drops to **0%** after 10:20.

Checking the data source reveals illustrative timestamps:

| Time | Total requests/s | Error requests/s | Scrape Status | Valid Ratio Conclusion |
| --- | ---: | ---: | --- | --- |
| 10:18 | 100 | 8 | `up=1` | 8% |
| 10:19 | 100 | 8 | `up=1` | 8% |
| 10:20 | — | — | `up=0` | **Unknown**, scrape failed |
| 10:21 | — | — | No `up` series | **Unknown**, inspect target/query |
| 10:22 | 0 | 0 | `up=1` | **Undefined** per 0/0 formula |
| 10:23 | 120 | 0 | `up=1` | 0% |

In this illustrative table, 10:22 shows semantic zero request/error measurements to discuss 0/0 division; `up=1` only reflects scrape success and **does not automatically guarantee every metric has complete data**.

### Why Was the Original Gauge Misleading?

The panel author set No value = "0%" or filled missing query/transformation outputs with 0. Viewers saw 10:20, 10:21, and 10:22 looking identical to 10:23, even though they reflect **three different states**:

- **10:20:** the pipeline failed to collect relevant samples.
- **10:21:** even the `up` series is absent; the target may have vanished, labels changed, or query broke.
- **10:22:** request count is 0, making error/request `0/0` undefined.
- **10:23:** requests were measured with zero recorded errors, making **0%** a valid result.

### Fixing the Design

1. Keep the ratio query accurate in Prometheus; **do not coerce every empty output to 0**.
2. On Gauge/Stat: Unit Percent (0–1), Min=0, Max=1; No value = "No ratio yet".
3. Use explicit mappings/notes for undefined states as needed, and test behavior with real NaN.
4. Add a requests/s panel and scrape/freshness status so on-call knows if telemetry is sufficient.
5. Verify 10:23 renders 0% and 10:20–10:22 are **not** conflated with it.
6. If alerting exists, independently verify the rule's No Data/Error policy and target state.

**Valid conclusion:** "After 10:20 error ratio data was unreliable until observation recovered. Only at 10:23 is there measurement evidence for 0% errors." Never conclude an incident resolved solely because a Gauge changed color.

## 11. Diagnosing Common Min/Max/No Value Misconfigurations

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| Gauge shows 75% but bar is tiny | Data 0–1, Max=100 | Check raw value; use Max=1 |
| Gauge bar hits full at 20% CPU | Data 0–100 but Max=1 or scale too low | Check query scale and unit |
| p95 suddenly "plateaus" at 1 s | Max=1 s saturates visualization | Open Explore to see true p95; adjust scale |
| Bar gauges with different values look equally full | Per-field automatic Field min/max | Check each field's scale; use shared scale for comparison |
| Table shows "0 ms" for service with missing metric | No value/mapping replaces null with 0 | Change to "No measurement"; inspect source |
| Stat keeps displaying old number | Last not null holds prior sample | Monitor sample freshness; do not call stale numbers current |
| Panel blank despite No value set | Query returns no frame/series or Errors | Inspect query response, permissions, datasource, version/panel |
| Latency column capped at Max=1 | Overly broad defaults or regex override | Pick exact matcher; verify field type and name |
| Percent turns red at unexpected levels | Threshold uses 5 instead of 0.05 on 0–1 scale or vice versa | Align data, unit, and thresholds |
| No Data interpreted as Healthy | Wrong fallback/null mapping meaning | Use neutral labels and separate collection alerting |
| Two Time series share scale despite differing units | Same axis/field Min/Max applied to all series | Split panels/axes; set proper units and overrides |
| Alert does not fire though Gauge is red | Panel colors are not alert rules | Check alert query, expression, evaluation, No Data/Error |
| Dashboard import loses field formatting | Field name/Ref ID matcher changed | Verify query schema and overrides after provisioning |

### Minimum Verification Sequence

1. **Inspect raw query** in Explore: are values 0–1, 0–100, ms, or seconds?
2. **Inspect transformation output**: did division, join, reduce, or fill change values?
3. **Inspect field options**: Unit, Min, Max, No value, and color scheme.
4. **Inspect final overrides**: which field actually received which options?
5. **Test boundary data**: zero, null, empty series, NaN, above Max, and negatives if allowed.
6. **Compare visualizations**: do Stat/Gauge/Table/Time series agree on data meaning?
7. **Check alerts and drilldowns separately**: display UI does not alter server-side evaluation.

## 12. Lab Exercise: Customizing Fields Without Hiding Incidents

### Preparation

Use a lab Grafana instance with Prometheus or a compatible data source. If real data is unavailable, use authorized sample/TestData to practice states `0`, `0.08`, `null`, empty series, and above-Max values; **explicitly note** which parts are simulated. Do not stop collectors or break production systems to induce No Data.

### Part A — Scales and Units

1. Create Stat and Gauge panels for a **0–1 error ratio**, using the PromQL query from Section 4 or verified sample data.
2. Set Unit Percent (0.0–1.0), Min=0, Max=1, No value="No data yet".
3. With value 0.08, confirm the number shows 8% and Gauge fills ~8% of the scale.
4. Try **Max=100** in the lab. Note how the bar changes and explain why the text may still show 8%.
5. Reset Max to 1. Test `1.2` and record overshoot behavior; do not conclude data was clamped to 1.

### Part B — No Value, Null, and 0

6. Create a Table or Stat containing 0, null, empty series, and NaN/0/0 if your lab can generate them.
7. Set No value="N/A" and observe which states trigger it in your version; document the observed state names.
8. Try a Special Value mapping for null (when supported) to "No samples yet"; keep 0 as a **valid 0**.
9. Compare **Last** and **Last not null** on a time series ending in null; highlight how stale values mislead.
10. Do not use `or vector(0)` or zero-fill as a blanket "fix" for empty queries; explain why it hides telemetry loss.

### Part C — Field Overrides

11. Create a Table with `error_ratio` (0–1), `p95_latency_ms`, and `requests_per_sec` sharing service and timestamp keys.
12. Set default No value="—". Add exact-name overrides so each column gets its own unit and Min/Max.
13. Test an overly broad regex override in the lab and observe affected columns; narrow the matcher so latency and requests/s stay accurate.
14. Add 2% and 5% thresholds **on the 0–1 scale**, noting they are illustrative.

### Part D — Investigation and Sharing

15. Reproduce the scenario table in Section 10. Indicate which timestamps show valid 0% errors and which have **insufficient data**.
16. Use Explore to verify raw query, Min/Max, unit, and mappings; if Loki/Tempo exist, preserve service/environment and time range when opening supporting evidence.
17. If dashboards are managed via provisioning, inspect exported `fieldConfig` and re-verify after applying to an authorized lab environment.
18. Document how the panel handles No Data vs. data source errors, and how alert rules evaluate per their own configuration.

### Result Sheet

| Verification | Notes |
| --- | --- |
| Grafana version / panel type / data source | … |
| Field name, data type, query Ref ID | … |
| Raw value and source unit | … |
| Display Unit | … |
| Default Min/Max or field override | … |
| Field min/max or axis soft bounds enabled? | … |
| No value / value mappings | … |
| How do valid 0, null, no series, NaN display? | … |
| Are values above Max still visible in raw form? | … |
| Are thresholds and alert policies kept distinct? | … |
| Reproducible link/query | … |
| Test result | PASS / FAIL / UNKNOWN |

**Passing Criteria:** learners demonstrate that **the same source value requires the right scale and unit**, **missing data does not become 0**, **values exceeding Min/Max are not misread**, and overrides do not misapply across fields of different semantics. Every change must be verified against source data, not just gauge fill or colors.

## 13. Self-Check Questions

**1. Error ratio from Prometheus is `0.05`. To show 5% in a Gauge, what should you configure?**  
If the query stays on 0–1: Unit Percent (0.0–1.0), Min=0, Max=1. Do not set Max=100 just because you want to see 100% at the end of the bar.

**2. Can Min/Max force Prometheus not to return values above Max?**  
No. Min/Max primarily control the display scale; changing data/queries must happen at the source or via intentional calculations with documentation.

**3. Why do two completely full Bar gauges not prove two services have equal values?**  
Because they might use per-field Field min/max, normalizing each bar to its own range.

**4. Does setting No value to "0" solve missing metrics?**  
No. It only alters displayed text and can mask failing collectors or queries.

**5. Does `0/0` mean 0% errors?**  
No. It is an undefined ratio lacking a valid denominator. You can only conclude 0% when total requests are positive and the error numerator is reliably measured as 0.

**6. Why use overrides instead of setting Max=1 for an entire Table?**  
A Table may contain error ratio (0–1), p95 (ms), and request rate (req/s). They do not share a common scale or unit.

**7. Does Last not null prove a value is "current"?**  
No. It can pick an old sample within the query range; check timestamps or freshness.

**8. Does a red Gauge panel automatically fire an alert in Grafana?**  
No. Panel field colors and thresholds are separate from alert rule evaluation; alerts must be configured and tested separately.

**9. How does missing `up` series differ from `up=0`?**  
`up=0` is a sample indicating a failed scrape for a monitored target. No series may mean the target disappeared, labels mismatched, or data fell outside the query range; never infer 0.

**10. When is Soft max more useful than fixed Max?**  
When you want an axis to include a reference benchmark while still showing data exceeding that benchmark, in panels supporting this option. Verify exact behavior in your version.

## Key Takeaways

**Min/Max define the display scale; No value defines how to render missing values; neither alters backend measurements.** Choose Min/Max from **metric definitions and units**, not visual appeal. Preserve the distinction among **valid 0, null, empty series, NaN, and query error**, use honest mappings, and verify overrides per field. In Grafana, a readable panel helps on-call engineers understand **what the value is, what scale it is compared against, and when data is insufficient to draw conclusions**.
