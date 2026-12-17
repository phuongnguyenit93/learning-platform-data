# Configuring Units, Decimals, and Display Names via Standard Options

## Lesson Objectives

A Grafana dashboard displays three numbers in the same row: **`0.042`**, **`8493200`**, and **`0.3567`**. The on-call engineer does not know which number is an error rate, which is memory size, and which is latency. After a designer mistakenly selects **Unit = milliseconds** for a field containing **seconds**, the dashboard can even misreport the severity of an incident even though the query runs successfully.

In Grafana, the **Standard options** configuration group defines how a **field** is displayed: selecting **Unit**, **Decimals** (number of decimal places), **Display name**, and several other common settings. The first three options are the foundation for viewers to understand numbers quickly, accurately, and consistently across panels.

This lesson belongs to the **Field Customization** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module: designing dashboards that query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to support system incident investigation.

After this lesson, you will be able to:

1. Distinguish between **raw data values**, **post-query/transformation values**, and **display formatting** in Grafana.
2. Accurately configure **Unit, Decimals, and Display name** in **Field → Standard options** for supported panel types.
3. Choose the right unit family for **duration, byte, bit, throughput, percent, count, CPU, and timestamps**, and know when values must be converted in the query.
4. Avoid misinterpretation caused by **rounding**, ambiguous labels, duplicate dynamic labels, or field overrides applied to the wrong series.
5. Use **Field overrides** to display multiple fields with different names, units, or precision within the same panel.
6. Verify results with **Explore, Inspect → Data, and Query inspector**, understanding that panel formatting does not alter backend data and does not automatically change alert rule thresholds.
7. Establish formatting conventions and store configurations via dashboard provisioning for maintainability.

> **Guiding Principle:** **Get the unit right first, then make it look good.** Standard options primarily govern how Grafana **presents existing values**; they are not a tool for fixing broken queries, correcting instrumentation bugs, or creating new precision for data.

---

## 1. Where Do Standard Options Sit in the Data Flow?

A value can pass through multiple layers before appearing on screen:

```mermaid
flowchart LR
  A["Application / exporter<br/>http_latency = 0.42 s"] --> B["Data source<br/>Prometheus / Loki / Tempo / SQL"]
  B --> C["Query<br/>returns 0.42"]
  C --> D["Transformations<br/>optional"]
  D --> E["Field data frame<br/>Value = 0.42"]
  E --> F["Standard options<br/>Unit / Decimals / Display name"]
  F --> G["Panel<br/>e.g., p95 latency = 420 ms"]
  E -.-> H["Inspect Data / Query inspector<br/>cross-check actual values"]
```

For example, suppose an exporter reports a latency of `0.42` **seconds**:

- The source measures `0.42 seconds`.
- PromQL may return the raw `0.42`.
- The field in Grafana holds the numeric value `0.42`.
- Select **Unit = seconds** so Grafana formats a valid duration; depending on the display mode, the system may use an appropriate prefix to represent it as **420 ms**.
- If the designer selects **Unit = milliseconds** while the field still holds `0.42` **seconds**, Grafana interprets it as **0.42 milliseconds**, introducing a 1,000x semantic error.

If you want the query to return `420` **milliseconds**, you must perform the conversion **`0.42 × 1000`** in the query or a transformation before selecting Unit milliseconds for the new field.

### 1.1. Distinguish Three Questions

| Question | Example | Where Is It Primarily Decided? |
| --- | --- | --- |
| **What is being measured?** | HTTP request duration | Instrumentation/schema and query |
| **What unit does the returned number carry?** | `0.42 seconds` | Instrumentation, query operators/functions, and transformations |
| **How will users read the number?** | `420 ms`, label "p95 checkout" | Standard options, overrides, and visualization |

Choosing the display name "Response time" **does not automatically turn a counter into a duration**. Selecting Unit percent **does not automatically fix the denominator** of an error ratio. Setting Decimals to 0 **does not turn a decimal number into an exact integer count**.

### 1.2. What Is a Field?

Grafana typically organizes results into **data frames**, where each frame contains **fields** (for example `Time`, `Value`, `service`, `region`). A field can carry a type, labels, metadata, and values.

Example:

| Time | Value | Label service |
| --- | ---: | --- |
| 10:00 | 0.20 | checkout-api |
| 10:01 | 0.42 | checkout-api |
| 10:02 | 0.50 | checkout-api |

A Time series panel can use the `Time` field as the X-axis and the `Value` field as the Y-axis. When there are multiple series with different labels, a panel may have multiple fields or frames that need different naming and formatting.

**Standard options** can serve as default configurations across multiple fields of a panel; **Field overrides** allow changing selections for specific fields. Which properties apply varies by visualization type and Grafana version.

---

## 2. Finding Standard Options in the Grafana UI

Typical workflow:

1. Open the dashboard containing the panel to edit.
2. Open the panel menu and select **Edit** (or the equivalent edit action).
3. Confirm the data source, query, and returned data. If the panel has no data, resolve the query first.
4. In the right-hand configuration pane of the panel editor, locate **Field → Standard options** or the **Standard options** section depending on the version.
5. Expand **Unit**, **Decimals**, and **Display name** in turn.
6. Observe the panel **preview**, checking the value, legend, tooltip, table cells, and display across different panel sizes.
7. If multiple fields require different rules, use **Overrides** instead of setting a single wrong global configuration for everything.
8. Save the panel/dashboard according to your granted permissions, then verify it on the actual dashboard.

In some UIs, the location of the **Field** section or related options differs between Stat, Time series, Table, Bar gauge, and plugin visualizations. Do not memorize a single click path as an immutable rule.

### Common Options to Recognize

| Common Standard Option | Role | Key Consideration |
| --- | --- | --- |
| **Unit** | Number formatting and unit suffix/prefix | Must match the actual unit of the field |
| **Decimals** | Number of digits after the decimal point when rendered | Does not alter raw data or sensor accuracy |
| **Display name** | Displayed field/series name | Does not necessarily rename the metric at the source |
| **No value** | Fallback string when a field lacks a value in supported contexts | Not synonymous with handling all query No data cases |
| **Min / Max** | Display bounds for the field/axis or supported visualization | May clip values beyond the axis; does not filter raw samples |
| **Field min/max** (if available) | Computes min/max per field instead of globally | Must be checked when comparing multiple series |
| **Color scheme** (if available) | How colors are chosen for fields/values | Does not replace alert rules or change data semantics |

This lesson focuses on **Unit, Decimals, and Display name**, while recognizing related properties so they are not confused with calculations or alerting.

---

## 3. Unit: Choosing the Right Unit for the Queried Value

### 3.1. Unit Is a Formatting Layer, Not a Measurement Contract

Grafana provides unit formatters for duration, data, percent, rate, time, currency, and many other categories. When you select a Unit, Grafana can format values using corresponding prefixes or appropriate presentation rules.

However, **Grafana cannot guess which unit an exporter used from the number alone**. If a query returns `500`, it could be:

- `500 seconds`;
- `500 milliseconds`;
- `500 bytes`;
- `500 requests/s`;
- `500 HTTP requests`;
- or a status code.

You must inspect the metric name, instrumentation documentation, query expressions, field type, and source schema to choose correctly.

### 3.2. Common Observability Unit Reference

| Quantity | Returned Field Value | Recommended Unit | Common Mistake |
| --- | --- | --- | --- |
| Prometheus duration with `_seconds` suffix | `0.42` seconds | **seconds (s)** | Setting milliseconds without multiplying by 1000 |
| Duration from log field `duration_ms` | `420` milliseconds | **milliseconds (ms)** | Setting seconds by confusing field type |
| Resident memory `_bytes` | `1048576` bytes | **bytes**, SI/IEC per convention | Labeling MB when MiB is intended |
| Network receive rate from `rate(..._bytes_total)` | `1250000` B/s | **bytes/sec** | Setting bits/sec without multiplying by 8 |
| Request counter increase over window | `2500` requests | **count / requests** | Setting requests/s when using `increase` |
| Request rate from `rate(..._total)` | `35` requests/s | **requests/sec** or matching rate unit | Labeling as "35 requests" |
| Error ratio computed as errors/total | `0.038` fraction | **Percent (0.0–1.0)** | Selecting percent 0–100 |
| Error ratio already multiplied by 100 | `3.8` percent | **Percent (0–100)** | Selecting percent 0–1, showing ~380% |
| CPU consumption via `rate(process_cpu_seconds_total)` | `1.2` CPU cores | **cores / none** with clear label | Interpreting as 1.2% CPU |
| Queue depth gauge | `52` items | **none/count** or explicit suffix | Setting requests/sec |
| Timestamp | Time value per schema | **Date & time** or dedicated time field | Confusing epoch seconds with milliseconds |

**Note:** Exact Unit names in the menu may vary across Grafana versions. Cross-check the meaning of the selected unit against the actual numbers in the preview rather than relying solely on similar names.

### 3.3. Seconds, Milliseconds, and Microseconds

Fundamental relationships:

```text
1 second      = 1,000 milliseconds
1 millisecond = 1,000 microseconds
1 microsecond = 1,000 nanoseconds

0.42 seconds  = 420 milliseconds
420 ms        = 0.42 seconds
```

Example PromQL calculating p95 from a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

With a `_seconds_bucket` histogram following Prometheus conventions, **the output is in seconds**, because the `le` bucket boundaries represent durations in seconds. If the result is `0.42`, select Unit **seconds**. If you want the actual field to carry **milliseconds**, apply multiplication:

```promql
1000 *
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

The second query yields around `420`; in this case, Unit **milliseconds** is appropriate.

**Do not apply a 1000 multiplication in both the query and a transformation** if you only intend to convert seconds → milliseconds. Every conversion must have a single responsible source, documented in the query/description.

### 3.4. Bytes, Bits, SI, and IEC

One byte has **8 bits**:

- `1 B = 8 b`.
- `1 kB = 1,000 B`; `1 MB = 1,000,000 B` under the **SI** system.
- `1 KiB = 1,024 B`; `1 MiB = 1,048,576 B` under the **IEC** system.

Examples:

| Raw Value | In SI | In IEC | Meaning |
| ---: | --- | --- | --- |
| `1,048,576 B` | ≈1.049 MB | 1 MiB | A single byte quantity, two scaling standards |
| `1,000,000 B` | 1 MB | ≈0.954 MiB | Do not call 1 MB and 1 MiB the same |
| `1,250,000 B/s` | 1.25 MB/s | ≈1.192 MiB/s | Rate in bytes/second |
| `1,250,000 B/s × 8` | 10 Mb/s | — | Converted to bits/sec by calculation |

If network metrics are already in `bytes/sec`, **selecting bit/sec in Unit does not automatically apply the factor of 8 to match your measurement intent**. To change the output semantics, verify the conversion in the query/transformation first, then apply the matching Unit.

Grafana can automatically scale large numbers into kB, MB, KiB, or MiB depending on the chosen Unit type. Standardize SI/IEC across panels within a dashboard, and state the convention explicitly if numbers are used for capacity or cost comparisons.

### 3.5. Percent: Distinguishing 0–1 Fraction and 0–100 Percent

Suppose there are 38 failed requests out of 1,000 requests:

```text
error_ratio    = 38 / 1000 = 0.038
error_percent  = error_ratio * 100 = 3.8 (%)
```

Configuration:

| Query Returns | Raw Meaning | Grafana Unit | Viewer Should Read |
| ---: | --- | --- | --- |
| `0.038` | Fraction 0–1 | **Percent (0.0–1.0)** | **3.8%** |
| `3.8` | Number 0–100 | **Percent (0–100)** | **3.8%** |
| `0.038` | Fraction 0–1 | Percent (0–100) | **0.038%: off by 100x** |
| `3.8` | Number 0–100 | Percent (0.0–1.0) | **380%: off by 100x** |

This is a dangerous error in SLO dashboards because it easily makes an incident look much more severe or much milder than reality.

Example query returning a **fraction**:

```promql
sum(
  rate(http_requests_total{
    service="checkout-api", status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_requests_total{
      service="checkout-api"
    }[5m])
  ),
  1e-9
)
```

Select **Percent (0.0–1.0)**. If you prepend `100 *` to the entire expression, change Unit to **Percent (0–100)** and adjust thresholds accordingly.

Do not call `0.038` "3.8%" unless you know it is actually the **error-to-total ratio**; another fractional value could represent a CPU fraction, cache hit ratio, or probability from a different formula.

### 3.6. Timestamps Are Not Durations

Both fields use the word "time", but their meanings differ:

- `created_at`, `Time`, `timestamp`: **points in time (timestamps)**.
- `duration_ms`, `latency_seconds`, `elapsed`: **time intervals (durations)**.

Do not set Unit "date & time" for a `420ms` latency. Conversely, do not assign Unit seconds to an epoch timestamp column without checking the schema:

- `1700000000` may be **epoch seconds**.
- `1700000000000` may be **epoch milliseconds**.

Designate the time field and convert the proper epoch unit in the query/data source when needed; changing Unit is unlikely to fix an improperly parsed timestamp.

---

## 4. Decimals: Digits After the Decimal Point

**Decimals** controls how Grafana presents the fractional part of a value, for example:

| Raw Value | Decimals | Illustrative Display |
| ---: | ---: | --- |
| `3.14159` | 0 | `3` |
| `3.14159` | 1 | `3.1` |
| `3.14159` | 2 | `3.14` |
| `0.0048` | 2 | `0.00` |
| `0.0048` | 4 | `0.0048` |
| `38.276` | 1 | `38.3` |

The table assumes standard number formatting with familiar rounding rules. **Thousands and decimal separators** may vary by locale/presentation settings; the raw value does not change.

### 4.1. Rounding Does Not Create Precision

If a sensor measures temperature with ±0.5 °C error, setting Decimals = 6 does not make the sensor accurate to micro-degrees. If a query only samples every 60 seconds, Decimals = 3 does not fill in missing observations.

For small error ratios, too few Decimals can be especially dangerous:

| Raw Fraction | Unit | Decimals | Suggested Reading |
| ---: | --- | --- | --- |
| `0.00048` | Percent (0.0–1.0) | 0 | Near `0%`, hiding active errors |
| `0.00048` | Percent (0.0–1.0) | 2 | Around `0.05%` |
| `0.042` | Percent (0.0–1.0) | 1 | `4.2%` |

**Do not use "0.0%" on a panel as proof that there are genuinely zero errors.** Check raw values, required precision, and the observation window.

### 4.2. Choosing Decimal Places by Quantity

| Field Type | Starting Suggestion | Note |
| --- | --- | --- |
| Exact counts of workers/requests | 0 | If `increase`/rate returns decimals due to extrapolation, do not assume raw is integer |
| CPU utilization percent | 1 or 2 | Enough to spot meaningful changes |
| Error ratio percent | 1–3 depending on error level/SLO | Very small rates need more digits |
| Latency displayed in ms | 0–2 depending on scale | Microsecond-level p99 may need another unit scale |
| Memory bytes displayed in MiB/GiB | 1–2 | Depends on capacity comparison needs |
| Throughput MB/s | 1–2 | Avoid misreading due to too few digits |
| Percentages below 0.01% | Need more digits or different presentation | Do not force to 0% |

These are **design suggestions**, not mandatory rules. On a dashboard with a **4.95%** threshold, displaying 1 decimal can make 4.94% and 4.96% both appear near 4.9%/5.0% depending on rounding; users cannot verify the exact threshold solely from the formatted label.

### 4.3. Decimals Does Not Change Threshold or Alert Rule Logic

Suppose raw `p95_latency_seconds = 0.496` and the SLO threshold is `0.5`:

- Decimals = 1 with Unit seconds may render near `0.5 s`.
- Raw is still `0.496 s`, which is below `0.5 s`.
- A rule comparing `p95 > 0.5` should not be inferred from the rounded text "0.5 s".

**Thresholds and alert evaluators operate on values after the relevant expression/transform, not on the rounded number rendered for viewers.** When close to a threshold, inspect raw data or tooltips with sufficient precision.

### 4.4. Do Not Use Decimals to Hide Calculation Errors

For example, `rate(http_requests_total[5m])` returns `9.73 requests/s`. If someone sets Decimals = 0 to display **10**, that is valid formatting for a rate quantity **provided the label clearly says "≈10 req/s"**. However, you must not rename the field to **"10 requests"** because rate and count are two different quantities.

Similarly, SQL `COUNT(*)` returns an integer that can be displayed with 0 decimals, whereas division `failed/total` returns a fraction that must retain enough precision so small errors are not turned into 0.

---

## 5. Display Name: Renaming Fields for Clarity

**Display name** specifies the field/series name as seen by users in legends, tooltips, table headers, Stat labels, and other visualization areas that support it. It does not necessarily change the metric name, labels, or alias at the data source.

For example, Prometheus returns:

```text
http_request_duration_seconds_bucket{service="checkout-api",le="0.5"}
```

After a p95 histogram query, the data frame may contain a field with an auto-generated name like `Value` or a hard-to-read expression label. Instead of forcing operators to guess its meaning, you can set **Display name = "Checkout p95 latency"**.

### 5.1. Three Naming Levels

| Layer | Example | Scope of Impact |
| --- | --- | --- |
| Metric/field at source | `http_requests_total` | Instrumentation, storage, query |
| Alias/legend in query | `checkout-api · 5xx` | Series name sent into Grafana by data source/query |
| Standard options → Display name | `HTTP 5xx requests/s` | Displayed field name per panel configuration |

All three can coexist. Avoid overlapping naming logic across too many layers without a convention; changing an alias can cause field overrides that match the old name to stop matching.

### 5.2. Names Must State the Quantity and Time Context

| Poor Name | Clearer Name | Why |
| --- | --- | --- |
| `Value` | `Checkout p95 latency` | Viewer knows the quantity |
| `Requests` | `HTTP request rate (req/s)` | Distinguishes rate from count |
| `Errors` | `5xx ratio, rolling 5m` | Distinguishes fraction from log line count |
| `Memory` | `Resident memory (MiB)` if field is actually MiB | Clear unit |
| `CPU` | `Process CPU usage (cores)` | Avoids misreading as percent |
| `Total` | `Payment failures in last 15m` | States scope |
| `Status` | `Payment worker state` | States entity and state type |

If **Unit** is already clearly displayed beside the number, Display name does not always need to repeat the unit symbol. However, in multi-field tables, including the unit in headers helps readability and data exports. Do not write "MiB" in the name if the raw field is still bytes and Unit does not match.

### 5.3. Dynamic Display Names from Fields and Labels

Some Grafana versions support **template variables for Display name** based on field metadata, such as:

```text
${__field.name}
${__field.labels}
${__field.labels.service}
```

When placeholders are replaced using the appropriate Grafana syntax, you can build labels containing the field name or service label. For example, if a field has label `service=checkout-api`, `${__field.labels.service}` can display **checkout-api**.

When using dynamic labels:

- Verify that the label **actually exists** in the data frame after the query and transformations.
- If multiple fields share the same `service` but differ by `region`, using only service can create **multiple series with identical names**.
- If a query strips all labels via `sum(...)`, you cannot expect Display name to recover lost labels.
- Field/label names pulled from metadata may change when the data source/plugin or query is modified.
- Interpolation syntax and empty-value rendering must be verified against the Grafana version in use.

### 5.4. Duplicate Names Are a Serious Debugging Hazard

Suppose there are three series:

```text
http_requests_total{service="checkout-api",region="ap-southeast-1"}
http_requests_total{service="checkout-api",region="eu-west-1"}
http_requests_total{service="checkout-api",region="us-east-1"}
```

If the static **Display name** for all three is `Checkout traffic`, the legend may show three entries with the exact same text. The on-call engineer will not know which line belongs to which region.

Better: use a dynamic name combining **service + region**, or use a clear query legend/alias:

```text
checkout-api · ap-southeast-1
checkout-api · eu-west-1
checkout-api · us-east-1
```

If the dashboard has a `region` variable and only one region is selected at a time, a shorter name may work. However, you must test selecting **All regions** or multi-select: the name must not become ambiguous.

### 5.5. Display Name Is Not the Panel Title

- **Panel title** describes the topic of the entire panel.
- **Display name** describes a **field/series** inside the panel.
- **Legend** shows series names and additional calculations depending on configuration.

For example, with panel title **"HTTP request rate by region"**, the three Display names are **"ap-southeast-1"**, **"eu-west-1"**, and **"us-east-1"**. Setting Display name for all of them to the full panel title makes the legend repetitive and hard to read.

---

## 6. Multi-Field Panels: Standard Options and Field Overrides

### 6.1. Why One Set of Standard Options Is Not Enough

Suppose a Table contains:

| service | error_ratio | p95_latency_seconds | memory_bytes |
| --- | ---: | ---: | ---: |
| checkout-api | 0.038 | 0.42 | 1,073,741,824 |
| payment-api | 0.021 | 0.78 | 2,147,483,648 |
| catalog-api | 0.005 | 0.12 | 536,870,912 |

If the panel-wide default Unit is set to **Percent (0.0–1.0)**, both latency and memory will be formatted nonsensically. Similarly, Decimals = 0 works for counts but hides small ratio values.

You need **Field overrides**, where each override applies specifically to fields requiring custom rules:

| Field | Unit | Decimals | Display name |
| --- | --- | ---: | --- |
| `error_ratio` | Percent (0.0–1.0) | 1–2 | `HTTP 5xx ratio` |
| `p95_latency_seconds` | seconds | 2–3 depending on scaling | `HTTP p95 latency` |
| `memory_bytes` | bytes (IEC if standardized) | 1 | `Resident memory` |

The `service` field is a text category; it needs no numeric Unit and should not have decimals forced onto it.

### 6.2. How to Create an Override

1. In **Edit panel**, navigate to the **Overrides** tab/section.
2. Select **Add field override**.
3. Choose an appropriate matcher, e.g., **Fields with name**, and enter the exact field `error_ratio`.
4. Add properties such as **Unit**, **Decimals**, and **Display name** for that field.
5. Create similar overrides for latency and memory.
6. Verify in **Inspect → Data** that the field names match after aliases/transformations.
7. Check rows with 0, null, and very small/large values to catch wrong formatters.
8. Return to the live dashboard and test changing variables/time range, as dynamic results can produce different field names.

### 6.3. Notes on Matching and Configuration Order

- **Standard options** are panel-wide shared/default values.
- **Overrides** specify exceptions for the set of fields selected by a matcher.
- If the same field matches multiple overrides with conflicting properties, the outcome may depend on how Grafana applies configurations; avoid overlapping rules with unclear ordering and verify directly on the panel.
- A **by name** matcher depends on the field name; renames from query aliases or **Organize fields** can break the match.
- When matching by **regex**, ensure the regex does not accidentally capture similarly named fields; test with all fields, including those appearing when All is selected.
- Do not overwrite **Display name** on fields serving as key identifiers to the point that legends and data links can no longer be distinguished.

### 6.4. Conceptual JSON Configuration Example for Provisioning

When dashboards are managed via JSON/IaC, part of a panel configuration may look like this:

```json
{
  "fieldConfig": {
    "defaults": {
      "decimals": 2,
      "noValue": "—"
    },
    "overrides": [
      {
        "matcher": {
          "id": "byName",
          "options": "error_ratio"
        },
        "properties": [
          { "id": "unit", "value": "percentunit" },
          { "id": "decimals", "value": 1 },
          { "id": "displayName", "value": "HTTP 5xx ratio" }
        ]
      },
      {
        "matcher": {
          "id": "byName",
          "options": "p95_latency_seconds"
        },
        "properties": [
          { "id": "unit", "value": "s" },
          { "id": "decimals", "value": 2 },
          { "id": "displayName", "value": "HTTP p95 latency" }
        ]
      }
    ]
  }
}
```

This is only an **illustrative snippet**, not a complete dashboard JSON ready for immediate import. IDs, properties, and the unit registry may differ by Grafana version and plugin. The safe provisioning workflow is to **configure via the UI in your target version, export the actual dashboard JSON, review the diff, and commit it to version control**. Avoid guessing the full schema from snippets.

**Note:** Provisioning stores display and query configurations; it does not alter metrics in Prometheus/Loki/Tempo. Hiding a field via display formatting also does not replace backend permissions.

---

## 7. Related Standard Options That Are Easily Confused

### 7.1. No Value Does Not Mean No Data

**No value** can specify a replacement string to display for a field/value lacking data in supported visualization contexts, for example:

- `—`
- `No samples yet`
- `Unknown`

However, distinguish carefully:

| Phenomenon | Example | What to Do |
| --- | --- | --- |
| Field has a `0` value | `failed_requests = 0` | Display actual 0; do not call it "No data" |
| Field is `null` | Row exists but `error_ratio = null` | Use an appropriate No value text and investigate why it is null |
| Query returns no frame/series | Wrong PromQL selector, Loki not ingesting | Check query/panel **No data** handling, not just No value |
| `NaN` or ±Inf value | Invalid calculation or numerical limit | Handle per data type and query conditions |
| Stale field value | Last not null from 10 minutes ago | Check freshness; No value does not warn about staleness |

**Do not set No value = "OK"** to mask telemetry outages. If a panel lacks data, users need to know that differs from a healthy system state.

### 7.2. Min/Max Are Display Bounds, Not Data Filters

Some field options allow setting **Min, Max** or computing field-level min/max.

For example, an error ratio lies in 0–1. A hard Max=1 can make sense when the metric is verified never to exceed that range, but if a miscalculation makes raw >1, the excess may be clipped on the chart. Use **Query inspector** to verify numbers; do not rely solely on the axis.

Min/Max **do not automatically turn `0.038` into `3.8%`**, do not drop samples, and do not change alerting conditions.

### 7.3. Color Scheme, Thresholds, and Mappings Serve Different Jobs

| Need | Tool |
| --- | --- |
| Display `0.038` as `3.8%` | **Unit** |
| Display `3.84%` as `3.8%` | **Decimals** |
| Rename label `Value` to `HTTP 5xx ratio` | **Display name** |
| Color yellow when error ratio exceeds 2% | **Thresholds/Color scheme** with correct raw threshold |
| Convert raw code `3` to "Failed" | **Value mapping** |
| Multiply by 100 or divide by 1000 | **Query calculation / transformation** |
| Alert when error ratio exceeds SLO over time | **Alert rule** with its own condition and evaluation |

Do not use Thresholds to fix a unit, do not use Display name to fix a field type, and do not use Value mapping to alter statistical computations.

---

## 8. Practice 1: Standardizing Prometheus p95 Latency

### Context

A Time series panel for `checkout-api` uses the query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout-api",
        environment="prod"
      }[$__rate_interval]
    )
  )
)
```

An example result is `0.42` seconds at the latest point. The designer wants:

- Easy latency reading, around **420 ms**.
- Sufficient information if latency rises to several seconds.
- Clear legend naming.
- A sensible number of decimal places.

### Procedure

1. Run the query in **Explore**, confirming the histogram metric exists and values/labels are correct.
2. Open **Edit panel → Standard options**.
3. Set **Unit = seconds (s)** because the query returns seconds.
4. Set **Decimals** according to required reading precision, e.g., 2 when displaying seconds or an appropriate value when Grafana auto-scales to ms.
5. Set **Display name = "Checkout p95 latency"**.
6. In the panel title, write **"HTTP p95 latency — checkout-api · prod"**.
7. Check tooltips/legend; if Unit auto-scales 0.42 s to around 420 ms, that is valid formatting.
8. Open **Inspect → Data / Query inspector** and confirm the raw value remains around `0.42`.
9. Create a data link from spike intervals to Loki/Tempo if correlation IDs and required permissions exist.
10. Save the dashboard or update provisioning accordingly.

### A Typical Misconfiguration

| Item | Wrong Approach | Why It Is Wrong |
| --- | --- | --- |
| Query | Returns `0.42` seconds | Query is correct |
| Unit | Select **milliseconds** | Interprets `0.42` as `0.42 ms` |
| Decimals | Set 0 | May display **0 ms**, hiding real latency |
| Display name | `Fast requests` | Biased name/conclusion unsupported by data |
| Threshold | `500` | Since raw field is seconds, this threshold means 500 s, not 500 ms |

The fix is **Unit seconds**, an accurate semantic display name, and threshold `0.5` when the SLO is 500 ms. **Do not just increase Decimals** to make the number "look right".

---

## 9. Practice 2: Error Ratio and Request Rate on One Dashboard

### Context

The operations team wants two Stat panels:

1. **HTTP 5xx ratio (%)**, displayed with 1 decimal place.
2. **HTTP request rate (req/s)**, displayed with 0–1 decimal places.

### Query A: Error Ratio

```promql
sum(rate(http_requests_total{
  job="checkout-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    job="checkout-api"
  }[5m])),
  1e-9
)
```

Output `0.038` is a **fraction**. Configuration:

- **Unit:** Percent (0.0–1.0).
- **Decimals:** 1.
- **Display name:** `5xx ratio · checkout-api`.
- **Illustrative thresholds:** `0.02` for 2%, `0.05` for 5%; must be based on real SLOs.

### Query B: Request Rate

```promql
sum(rate(http_requests_total{
  job="checkout-api"
}[5m]))
```

Example output `84.7` **requests/second**. Configuration:

- **Unit:** requests/s or the matching rate type in the unit menu.
- **Decimals:** 1.
- **Display name:** `HTTP request throughput`.
- **Thresholds:** Do not apply the 5% error ratio threshold to request rate; healthy/unhealthy traffic depends on capacity and system design.

### Takeaway

Both queries use `rate`, but one calculates a **ratio** while the other calculates **requests/s**. Both returning decimal numbers does not mean they share the same unit.

When placed together on a dashboard, titles and descriptions must state the **unit and window**. Avoid having all panels named "Value" sharing the same Unit/Decimals.

---

## 10. Practice 3: Multi-Field Table from PostgreSQL

Suppose a reporting database has a table `service_health_hourly`:

- `bucket_start`: bucket start timestamp.
- `service_name`: service name.
- `failed_requests`, `total_requests`: counts.
- `p95_duration_ms`: p95 milliseconds aggregated per system definition.
- `memory_bytes`: byte values.

Illustrative PostgreSQL query:

```sql
SELECT
  service_name,
  SUM(failed_requests)::double precision
    / NULLIF(SUM(total_requests), 0) AS error_ratio,
  MAX(p95_duration_ms) AS peak_p95_duration_ms,
  MAX(memory_bytes) AS peak_memory_bytes
FROM service_health_hourly
WHERE $__timeFilter(bucket_start)
GROUP BY service_name
ORDER BY error_ratio DESC NULLS LAST;
```

**Semantic warning:** `MAX(p95_duration_ms)` is the **peak of bucket p95s** in the interval, **not the overall p95 across all requests**. `MAX(memory_bytes)` is **peak memory**, not current memory. Field names are chosen to avoid ambiguity.

### Recommended Configuration per Field

| Raw Field | Unit | Decimals | Display Name |
| --- | --- | ---: | --- |
| `service_name` | Text, no numeric Unit needed | — | Service |
| `error_ratio` | Percent (0.0–1.0) | 2 | HTTP error ratio |
| `peak_p95_duration_ms` | milliseconds (ms) | 0 | Peak bucket p95 latency |
| `peak_memory_bytes` | bytes (IEC) | 1 | Peak memory |

If the database returns `error_ratio = null` when total requests are 0, use an appropriate No value text such as **"Insufficient traffic"** if dashboard rules allow; do not force it to 0%, because 0/0 is not a 0% error rate.

To customize each field, use **Overrides**. In a Table containing text and multiple numeric fields, applying a single global Unit is a common layout mistake.

### Decimal Places When Exporting

Some export options in Inspector download **formatted data** or raw data depending on the version. If accurate reporting is needed, verify **whether you are exporting formatted/rounded numbers or raw values**. Do not treat a 2-decimal table screenshot as the source for financial/SLO calculations requiring higher precision.

---

## 11. Logs, Traces, and Field Customization

### 11.1. Loki: Extracting Duration from JSON Logs

Example log:

```json
{
  "time": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "duration_ms": 425.75,
  "status": 500,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

If a Loki pipeline/query turns `duration_ms` into a **numeric field** with value `425.75`, select:

- **Unit = milliseconds**.
- **Decimals = 1 or 2** depending on reading needs.
- **Display name = HTTP request duration**.
- Field `status` may need **Value mapping** or an appropriate count/status unit; never apply milliseconds to it.
- Field `trace_id` is a string identifier; keep it as an identifier to link to Tempo, and do not format it as a number.

A metric query from Loki might be:

```logql
avg_over_time(
  {service="checkout-api"}
  | json
  | unwrap duration_ms
  | __error__="" [5m]
)
```

If the source actually measures `duration_ms` in milliseconds, the output of `avg_over_time` remains **milliseconds**, since averaging durations preserves the unit. Set the appropriate Unit in Time series/Stat. If the log schema changes to `duration_seconds`, update the query and panel Unit together.

Not every JSON log field automatically becomes a numeric field usable with Standard options. Always check the **parser, field type, query output, and transformations** in Explore/Inspector first.

### 11.2. Tempo: Trace Span Duration

Tempo typically provides spans with start/end timestamps and duration following the tracing/OTLP schema. In Grafana Explore/trace view, the plugin may already format durations. If exporting trace data into a **numeric table** or **span metrics** in backend metrics, verify the **post-query unit of the field** before selecting Unit.

For example, a span duration of 0.75 seconds equals 750 milliseconds. Do not assume every exported trace field is already in milliseconds just because the waterfall displays "750 ms". Likewise, a single span duration **is not the p95 latency** of all HTTP requests.

### 11.3. Strings with Trailing Units Are Not Pure Numbers

If a log has `"duration": "425ms"` as a string, setting Unit = milliseconds on a text field is insufficient for numeric statistics. It must be parsed into **numeric 425** with the unit **milliseconds** established in the pipeline or an appropriate query/transformation.

Avoid using Display name to mask a wrong field type. If a table has a text duration column, lexicographical sorting can put `"100ms"` before `"20ms"`; to sort properly by duration, normalize to numeric values.

---

## 12. Dynamic Display Names with Variables and Multiple Series

### 12.1. Difference Between Dashboard Variables and Display-Name Variables

Grafana has **dashboard variables** like `$service`, `$environment` and **display-name variables** that pull field metadata. The two serve different purposes:

- **Dashboard variables:** Typically affect the query and the queried dataset (e.g., filtering a service).
- **Display-name variables:** Used to construct field/series names from existing metadata.

Do not assume changing Display name modifies the query selector. To filter a service, edit the query/variables. To make legend names readable, edit Display name/legend alias.

### 12.2. Three-Region Table/Chart Example

Suppose PromQL is:

```promql
sum by (region) (
  rate(http_requests_total{
    service="checkout-api"
  }[5m])
)
```

The result has three series, each with a `region` label. Setting a constant Display name `Checkout requests/s` for all three makes the legend collide.

A template using the label:

```text
Checkout · ${__field.labels.region}
```

Display result:

```text
Checkout · ap-southeast-1
Checkout · eu-west-1
Checkout · us-east-1
```

If a series lacks the `region` label because the query aggregated it away, the template lacks sufficient metadata. The fix is to **preserve the required label in the query** or choose another alias/name—never synthesize region names from series order.

### 12.3. Verifying Display Behavior

1. Select multiple values in the `region` variable if available.
2. Check **Inspect → Data** to verify actual labels.
3. Check the legend and tooltip: does each series have a unique name?
4. If there are multiple fields after transformations, check whether original names changed or collided.
5. Check narrow widths and dark/light themes; overly long Display names may get truncated.
6. Keep full names in tooltips, data links, or descriptions when needed.

The goal of Display name is to **improve identifiability**, not to strip away meaningful labels for visual minimalism.

---

## 13. Verifying with Explore and Query Inspector Before Concluding Correctness

A Unit/Decimals/Display name change can make a panel **look more plausible** while still hiding a data bug. Use a repeatable verification process.

### 13.1. Six-Step Process

**Step 1 — Lock down context.** Record the dashboard/panel, data source UID, service/region/environment, time range, and query refId A/B/C.

**Step 2 — Inspect the sent query.** In **Inspect → Query / Query inspector**, check the PromQL/LogQL/SQL after interpolating variables and macros, query mode Instant/Range, step/min interval, and from/to.

**Step 3 — Inspect raw response/data frames.** In **Inspect → Data** or the corresponding inspector tabs, locate actual numeric values, field names, labels, timestamps, and types.

**Step 4 — Confirm units at source and after calculations.** For example, `rate(bytes_total[5m])` is B/s, `increase(bytes_total[5m])` is bytes, SQL `AVG(duration_ms)` remains ms.

**Step 5 — Compare against Standard options.** Does Unit match the quantity? Does Decimals hide small values? Does Display name accurately reflect the metric/window/labels? Does any override match the wrong field?

**Step 6 — Verify on the dashboard.** Refresh within the exact time range, test healthy/spike/No data states, and check tooltips, legends, table headers, and separate alert rules if any.

### 13.2. Example Evidence Log

| Check Item | Observation | Meaning |
| --- | --- | --- |
| Query | `histogram_quantile(0.95,...)` on `_seconds_bucket` | Output is seconds |
| Raw field | `0.42` | 0.42 s |
| Unit | seconds | Appropriate |
| Display | ≈420 ms or 0.42 s per formatting | Two representations of the same duration |
| Decimals | 2 | Readable, without creating precision |
| Display name | `Checkout p95 latency` | Clear quantity |
| Query rule threshold | `0.5` seconds | Equivalent to 500 ms |

### 13.3. When Panel Differs from Explore

Possible reasons:

- Panel and Explore use different time ranges/steps.
- Panel uses custom Relative time or Time shift.
- Query differs after variable interpolation.
- Panel transformations alter field values/types/names.
- Unit/Decimals/Display name/overrides differ.
- Stat uses **Last (not null)** on stale data, whereas Explore uses Instant at another timestamp.
- Some plugins cache or handle queries differently by mode.

Do not diagnose solely by looking at formatted numbers. Compare **the same query, same data source, same from/to, and same calculation**.

---

## 14. Practice Scenario: Checkout Dashboard with Three Formatting Bugs

### Context

A production dashboard has these panels:

| Panel | Raw Query | Previous Display | Defect |
| --- | --- | --- | --- |
| HTTP p95 latency | `0.72` from seconds metric | `0.72 ms` | Wrong Unit attached |
| Error ratio | `0.041` from failed/total | `0.04%` | Percent (0–100) used for fraction |
| Network receive | `1250000` B/s | `1,250,000 b/s` | Confused bits and bytes, plus too many digits |

Additionally, all three fields have Display name `Value`, making tooltips/legends hard to distinguish.

### Step A — Check Raw Queries

1. Open Explore/Query inspector.
2. Record raw values and metric types.
3. Confirm p95 histogram bucket unit is seconds, error ratio is a fraction, and network is a rate of a bytes counter.
4. Do not modify queries just because displayed numbers look awkward if the raw query semantics are already right.

### Step B — Fix Units

| Field | Correct Unit | Interpretation After Fix |
| --- | --- | --- |
| p95 raw `0.72` | **seconds** | `0.72 s = 720 ms` |
| Ratio raw `0.041` | **Percent (0.0–1.0)** | `4.1%` |
| Network raw `1250000` | **bytes/sec** | `1.25 MB/s` (SI) or ≈1.192 MiB/s (IEC) |

If the business actually requires network **bits/sec**, multiply values by `×8` in the query/transformation and then use Unit bits/sec. Never change only the symbol.

### Step C — Choose Decimals and Display Name

| Field | Suggested Decimals | Display Name |
| --- | ---: | --- |
| p95 latency | Per display scale, e.g., 2 in seconds | `Checkout p95 latency` |
| Error ratio | 1 | `Checkout HTTP 5xx ratio` |
| Network | 2 | `Checkout receive throughput` |

Set titles and descriptions stating scope: production, service, and rolling window. If a panel contains multiple fields, create exact-name overrides so each field gets its own unit.

### Step D — Verify Thresholds

Assumed SLOs:

- p95 under 500 ms ⇒ raw seconds threshold **`0.5`**.
- Error ratio under 2% ⇒ raw fraction threshold **`0.02`**.

Both raw p95 `0.72` and ratio `0.041` exceed these thresholds. **Decimals and Unit do not change actual comparison logic.** Check thresholds in the panel and alert rules in the evaluator; they may be configured independently.

### Step E — Connect to Logs/Traces

If p95 spikes:

1. Open a Time series with a full time axis, not just a rounded Stat.
2. Use data links/Explore to open Loki logs filtered by service and the time range around the spike.
3. From logs containing a trace ID, open Tempo to inspect spans if correlation is instrumented.
4. Record deploys, retries, database waits, or contention causes.
5. Do not blame "Grafana 720 ms" just because Unit was fixed; other signals establish the source of slowness.

### Expected Outcome

The dashboard becomes readable **without altering source data**. All three values have proper units; operators can understand semantics and investigate further rather than reasoning from wrong symbols.

---

## 15. Common Pitfalls and How to Fix Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| p95 shows 0.5 ms while traces show ~500 ms | Raw p95 seconds given Unit milliseconds | Inspect raw; pick seconds or multiply by 1000 properly |
| Error ratio shows 0.04% instead of 4% | Raw 0.04 fraction, Unit percent 0–100 | Select Percent (0.0–1.0) |
| Panel shows 0.0% despite errors | Decimals too low | Increase decimals/change scale; check raw |
| HTTP request counts show decimals | Rate/increase/aggregation is extrapolated or wrong Unit/Decimals | Confirm query semantics; do not force integer assumptions |
| Memory shows MB while reports use MiB | SI and IEC mixed | Standardize unit type and state explicitly |
| Tooltip shows multiple "Value" entries | Display name/legend alias lacks identity | Name using field and labels |
| Region names collide | Static Display name across multiple series | Use `region` label template or legend alias |
| Override stops working | Query/transform renamed the field | Check Inspector Data and matcher |
| CPU shows 1.5% when raw is 1.5 cores | Wrong % Unit | Identify query and capacity denominator before converting to % |
| Metric empty yet panel shows OK | No value/Value mapping or Last not null hides missing/stale | Check No Data and timestamp |
| Alert fires critical while panel shows 0.5 | Panel rounds display; alert uses raw and possibly different query/window | Compare raw/threshold/evaluation independently |
| SQL duration column is string | Parser did not convert to numeric | Normalize field type before formatting |
| Network bits/sec off by 8x | Changed unit without converting value | Multiply ×8 or use bytes/sec |
| Names unreadable in Table | Display name too long, narrow width | Use short distinct names; keep metadata/drill-down |
| Override applies to all numeric fields | Regex matcher too broad | Narrow field matcher and test all cases |
| CSV export differs from screenshot | Raw vs formatted data | Confirm export mode; do not treat rounded values as raw |

---

## 16. Self-Check Questions

### Question 1 — Seconds and Milliseconds

PromQL over histogram `http_request_duration_seconds_bucket` returns `0.275`. A learner chooses Unit milliseconds and displays `0.275 ms`.

**Ask:** What unit is the raw value measured in, what is the equivalent latency in ms, and what are the two correct ways to configure this?

### Question 2 — Two Percent Formats

One query returns `0.075` from failed requests divided by total requests. Another query multiplies by 100 to return `7.5`.

**Ask:** Which Unit should be chosen for each field so both display **7.5%**?

### Question 3 — Misleading Decimals

Raw error ratio is `0.00048`, and Unit is set to Percent (0.0–1.0). The panel displays only `0%`.

**Ask:** Is there sufficient basis to conclude there are no failed requests? What should be checked?

### Question 4 — Duplicate Display Names

PromQL `sum by (region)(rate(http_requests_total[5m]))` returns three regions. Display name is hardcoded to `Traffic` for all three.

**Ask:** Why is the legend hard to read, and what naming approach is better?

### Question 5 — Field Overrides

A Table has `error_ratio`, `latency_seconds`, and `memory_bytes`. All three are formatted as % due to a shared Standard options Unit.

**Ask:** What needs to be configured so each column has the right unit and decimals?

### Question 6 — Rate vs. Count

`rate(http_requests_total[5m])` returns `25.5`; `increase(http_requests_total[5m])` returns `7650`.

**Ask:** What are the units of the two results? Can you simply pick different Units to treat them as the same quantity?

### Question 7 — Null Data

A Table has a row with `error_ratio=null` because the denominator is 0. The designer sets No value = `0%`.

**Ask:** What is wrong with this? How should it be displayed or interpreted?

### Question 8 — CPU

`rate(process_cpu_seconds_total[5m])` returns `1.5`. A learner sets Unit Percent (0–100) and Display name `CPU usage`.

**Ask:** What is wrong here? What additional information is needed to display % of CPU capacity?

### Question 9 — Alerting and Rounding

A p95 panel displays `0.5 s` due to Decimals=1, but raw is `0.496 s`. An alert rule evaluates `p95 > 0.5 s`.

**Ask:** Can you conclude the rule must be firing solely from the "0.5 s" text on the panel?

### Question 10 — Logs and Traces

Loki has field `duration_ms=420`; Tempo shows a span around `0.42 seconds`.

**Ask:** Could the two numbers represent equivalent durations? When configuring Grafana fields, what must be checked to avoid unit errors?

### Question 11 — Provisioning

Dashboard JSON is copied from dev to prod. In prod, the query renames alias `p95_latency_seconds` to `latency_p95_seconds`. The override matching the old name stops working.

**Ask:** How do you fix this and prevent the issue from recurring?

### Question 12 — Display Name and Dashboard Title

A panel title is `HTTP request rate by region`, and all three series have Display name `HTTP request rate by region`.

**Ask:** How should panel title and Display name be structured so identity is preserved?

### Suggested Answers

1. Raw is **seconds**; `0.275 s = 275 ms`. Either keep `0.275` + Unit seconds, or multiply by `1000` to get `275` and choose Unit milliseconds.
2. Use **Percent (0.0–1.0)** for `0.075` and **Percent (0–100)** for `7.5`. Both display **7.5%**.
3. **No.** The raw ratio equals **0.048%**, meaning errors exist; 0% is purely a rounding artifact. Check raw values, request counts, and increase Decimals appropriately.
4. A static name makes **the three series indistinguishable**. Use the `region` label in Display name/legend, e.g., `Checkout · ap-southeast-1`.
5. Create **Field overrides**: ratio → Percent (0–1), latency → seconds, memory → bytes/IEC; configure Decimals and Display name per field, and ensure Service/text does not receive a numeric Unit.
6. `rate` is **requests/s**; `increase` is **number of requests added over 5 minutes** (extrapolated). Their units differ because the calculations differ; formatting alone cannot equate them.
7. **Wrong.** Null from zero denominator is not equal to 0% errors. Use "Insufficient data / no requests" per contract, handle No Data, and review the query.
8. `1.5` is **1.5 CPU cores** consumed on average, not 1.5%. To show % of capacity, you need the exact core count/quota/resource limit and a proper normalization formula.
9. **No.** The rounded 0.5 does not tell whether raw exceeds 0.5. Raw `0.496 < 0.5`; verify the rule query and evaluation where it runs.
10. **Possibly:** 420 ms = 0.42 s. Verify log schema, span field/type, query/transformation conversions, and each field's Unit; never infer solely from Display name.
11. Inspect actual field names in Inspector, update the matcher or standardize stable names/labels, export JSON from the actual Grafana version, and commit changes to version control. Test dev/prod with differing data frames.
12. The panel title describes the **overall quantity**; Display names should differentiate **each region**, not repeat the full title.

---

## 17. Checklist Before Saving or Provisioning a Panel

- [ ] Know the **quantity, source unit, and post-query unit** for every numeric field.
- [ ] **Unit** is chosen based on actual numeric values, not guessed from the metric name.
- [ ] Distinguished **seconds/ms**, **bytes/bits**, **SI/IEC**, **0–1 ratio vs. 0–100 percent**.
- [ ] If mathematical unit conversion is needed, it is performed deliberately **in the query or transformation**.
- [ ] **Decimals** is sufficient to read important variations without pretending to add precision.
- [ ] Rounded display numbers are not treated as the values compared by alerts/thresholds.
- [ ] **Display name** describes the quantity, context, and window where needed; no colliding series names cause ambiguity.
- [ ] Distinguished **Panel title**, **query legend/alias**, and **Display name**.
- [ ] With multiple fields, **Overrides** are used and matchers are tested against real data.
- [ ] Field names/labels after transformations still match configuration rules.
- [ ] **No value** does not obscure the difference between null, zero, No data, and stale values.
- [ ] Query inspector/Inspect Data was used to cross-check raw vs. displayed values.
- [ ] Tooltips, legends, table headers, and Stat labels are readable on real screens.
- [ ] Thresholds and alert rules are verified independently of Unit/Decimals/Display name.
- [ ] Logs/traces retain required identifiers and field types for drill-down.
- [ ] Standard options/overrides configurations are saved and tested in dashboard provisioning.
- [ ] Formatting or hiding fields is not used in place of data security or data source permissions.

## 18. Summary and References

The three settings **Unit, Decimals, and Display name** turn raw technical data into readable numbers and labels on a Grafana dashboard:

- **Unit** defines which measurement system a value is expressed in and can enable appropriate formatting/scaling.
- **Decimals** controls fractional digit presentation, without creating new accuracy.
- **Display name** turns field/series names into clear labels and preserves data identity across multiple series.

When a panel shows misleading results, check **raw values, schema, query, and transformations** before adjusting Standard options. For multiple fields with different units, use **Field overrides**. Whenever queries, sources, or dashboard provisioning change, re-verify stored names and units so an old display setting does not distort how new data is read.

Official documentation for your Grafana version:

- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
