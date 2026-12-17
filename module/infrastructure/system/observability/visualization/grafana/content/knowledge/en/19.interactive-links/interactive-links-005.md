# Distinguishing Raw Values from Formatted Values

## Lesson Objectives

A Grafana panel displays an HTTP error rate of **3.8%**. The on-call engineer clicks the data point to open a detail dashboard. However, the destination dashboard receives `var-error_ratio=3.8%`, while the destination filter or query expects a numeric value on the **0–1** scale, such as `0.038`. Another data link captures the **“Critical”** label instead of the raw numeric code `2`, causing the receiving system to fail to locate any records. The link appears valid, yet **it passed a presentation value instead of a machine-processable value**.

Grafana allows a single value to carry multiple representations:

- **Raw value**: underlying data or field value after any applied processing, prior to final display formatting.
- **Formatted / display text**: how the viewer sees the value after Unit, Decimals, Value mappings, or corresponding presentation rules are applied.
- **Numeric value**: the numeric form of the value if the data and context support it.
- **Data point timestamp**: a distinct attribute separate from the Y value or status label.

In **Data links**, which interpolation variable you choose can determine whether the URL carries **0.038 or “3.8%”**, **503 or “Server error”**, or **the original trace ID or a truncated display string**. You must understand these forms before designing interactive links.

This lesson belongs to the **Interactive Links** chapter in the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Its scope covers designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, you can:

1. Clearly distinguish **raw value, formatted text, numeric value, and timestamp** of a datapoint or cell.
2. Properly use common data-link variables such as `${__value.raw}`, `${__value.text}`, `${__value.numeric}`, and `${__value.time}` in supported contexts.
3. Recognize the impact of **Unit, Decimals, Value mappings, Thresholds, Field overrides, and Transformations** on values.
4. Choose the URL-passing form matching the **destination dashboard/API contract**, rather than relying on the label visible to users.
5. Distinguish **Data links** from **Dashboard links and Panel links**, and distinguish **data-point variables** from **dashboard variables**.
6. Handle status codes, percentages, durations, sizes, timestamps, strings, IDs, and null/missing values.
7. Pass accurate context by **series label, row field, time range, and trace ID** when drilling down from Prometheus to Loki or Tempo.
8. Inspect **URL preview, Query inspector, Inspect → Data, and Explore** to catch errors from formatting, encoding, scope, or permissions.
9. Design test cases to protect links when schemas, value mappings, formatters, or provisioning change.

> **Foundational rule:** **The value users see is not necessarily the value the destination application needs to receive.** To link accurately, first identify the data's **actual type, unit, scale, and identifier**, then select the appropriate data link variable.

---

## 1. A Single Value Has Multiple Representation Layers

Consider an HTTP error ratio sample:

```text
Data source / query result:    0.038
Field type:                    Number
Display Unit:                  Percent (0.0–1.0)
Decimals:                      1
Visible value:                 3.8%
Value passed to math API:      0.038
```

There is **no contradiction** between `0.038` and `3.8%`. They represent the same ratio if the formatter converts a 0–1 fraction to a 0–100 percentage.

However, if the destination API expects a **0–100** percentage, its valid value is `3.8` **without the `%` sign**. Thus the right question is not merely “raw or text?”—it is **“Which data contract does the destination expect?”**

### 1.1. Data Flow from Query to Link

```mermaid
flowchart TD
  A["Data source<br/>Prometheus / Loki / Tempo / SQL"] --> B["Query response<br/>fields + labels + timestamps"]
  B --> C["Transformations<br/>filter / calculate / convert / reduce"]
  C --> D["Field configuration<br/>Unit / Decimals / mappings / overrides"]
  D --> E["Displayed in panel<br/>human-readable"]
  C --> F["Post-processed field value<br/>Data link context"]
  D --> G["Formatted text<br/>display / link context"]
  F --> H["Data link interpolation"]
  G --> H
  H --> I["Destination URL / dashboard / API"]
  I --> J["Query per destination contract"]
```

Here, “raw value” in a Data link typically means the **unformatted value of the point/cell referenced by the link**, **not necessarily the original byte sent by the exporter**. If a transformation converted `420` into `0.42` or calculated ratio `0.038`, the new resulting field's raw value may be the **post-transformation value**.

### 1.2. Quick Examples

| Data used in panel | Possible visible display | Raw value used when linking | What to check |
| --- | --- | --- | --- |
| Error ratio `0.038` | `3.8%` | `0.038` | Percent 0–1 formatter |
| Latency `0.42` seconds | `420 ms` | `0.42` | Do not assume unit changed just because text differs |
| Bytes `1048576` | `1 MiB` | `1048576` | Binary vs decimal units |
| Status code `503` | `Server error` | `503` | Value mapping may replace text |
| Priority `2` | `Critical` | `2` | Status code and label are different |
| Trace ID `"00ab…"` | Text may be truncated on display | Intact ID string if field is preserved | Do not truncate/convert ID when passing |
| Timestamp at 10:10 UTC+07 | `08/12/2026 10:10` | Do not infer from Y value | Use appropriate timestamp variable |

These are **illustrative examples** of raw and formatted representations. The exact string interpolated by a Data link depends on field type, visualization, Grafana version, data, and active formatters.

---

## 2. Distinguishing Data Link, Panel Link, and Dashboard Link

Not every link in Grafana has the same data context.

| Mechanism | Trigger source | What can it use? | Example |
| --- | --- | --- | --- |
| **Data link** | Clicking a point, series, or cell/row supported by visualization | Field/value/time of the clicked position; dashboard variables | Click error ratio at 10:10 to open logs |
| **Panel link** | Link on the panel, not necessarily tied to a specific point | Dashboard variables, time range, supported static/dynamic URLs | Open p95 latency runbook |
| **Dashboard link** | Dashboard-level link | Current time range and template variables per settings | Overview to Service detail |

`${__value.raw}` is meaningful when a Data link receives **a value context**. In a plain Dashboard link, no datapoint is clicked, so you cannot assume `__value.raw` always exists.

### 2.1. Why Is a Data Link More Specific Than a Static URL?

A Time series has many points, each carrying:

- Timestamp.
- Value.
- Series name/labels.
- Possibly additional field metadata.

A Data link lets the URL be built around the **specific point** the user selected. For example, clicking a `payment-api` point while dashboard variable `service=All` must carry **the series's `payment-api`**, not the `All` list.

### 2.2. A Data Link Does Not Automatically Know Data in Other Tables

A Time series panel showing error ratio does not automatically know a Loki log row's trace ID. To link directly to a trace:

- The metric point must carry an appropriate exemplar/trace context, **or**
- Link from metrics to logs by service/time, **then**
- Click the log row containing `trace_id` to open Tempo.

Do not take `${__value.raw}` of an error rate and use it as a trace ID just because it was a clicked value.

---

## 3. Key Data Link Variables

In Grafana-supported Data link contexts, common placeholders include:

```text
${__value.raw}
${__value.text}
${__value.numeric}
${__value.time}
${__value.calc}

${__field.name}
${__field.labels.service}
${__data.fields["trace_id"]}

${service}
${environment}
${__url_time_range}
```

**Not every variable is available for every visualization, clicked point, or Grafana version.** The Data link editor usually provides suggestions/a variable picker; choose from variables actually present in context and verify the preview.

### 3.1. `${__value.raw}` — Raw Value

This is the **value without final display formatting** of the selected point/cell.

Example:

- Query returns `0.038`.
- Panel displays `3.8%`.
- A data link using `${__value.raw}` aims to pass the raw number `0.038`, not the text `3.8%`.

**Use case:** destination APIs or dashboards capable of accepting the exact raw representation and knowing the unit/scale.

### 3.2. `${__value.text}` — Text Representation

This is the **text representation** of the value according to display context.

Example:

- Raw priority `2`.
- Value mapping `2 → Critical`.
- Displayed text may be `Critical`.
- A data link uses text when the destination expects the **display keyword** `Critical`, not to filter by numeric code `2`.

Displayed data can be affected by Unit, Decimals, and Value mappings. **Do not build investigative logic relying on a display string containing an exact `%` character or specific whitespace** without checking the URL preview in your actual Grafana version.

### 3.3. `${__value.numeric}` — Numeric Form

In contexts with a numeric value, `${__value.numeric}` represents the **numeric form**.

Points to remember:

- For a raw Number like `0.038`, numeric form may match raw in value.
- For a String or mapped text, do not assume numeric form always exists or automatically parses as desired.
- Numeric form **does not automatically convert a 0–1 fraction to a 0–100 percentage**.
- Numeric form **does not automatically convert seconds to milliseconds**.
- Do not use it to process trace IDs, request IDs, or IDs with leading zeros.

If the goal is a numeric threshold at the destination, confirm whether the destination expects `0.038`, `3.8`, or `"3.8%"`, then decide if scale conversion is needed in the query/transform/backend.

### 3.4. `${__value.time}` — Data Point Timestamp

This variable provides the **timestamp attached to the value** in supported contexts, typically represented in Unix milliseconds.

For a point:

```text
Time: 2026-12-08T03:10:05Z
Value: 0.038
```

There are two independent quantities:

- `${__value.raw}` → **Y value**, `0.038`.
- `${__value.time}` → **point timestamp**, not `0.038`.

**Do not** pass the timestamp into a parameter expecting an error ratio; likewise **do not** use raw Y as `from`/`to`.

Note: In a Table, a cell does not always have the same value-time context as a Time series point. If time from a same-row column is needed, check `${__data.fields["timestamp"]}` or variables suggested by the data link editor, rather than assuming `__value.time` exists.

### 3.5. `${__value.calc}` — Applied Reduction

Some visualizations, especially when clicking reduced values like Last/Mean/Max, may provide the calculation name context. `${__value.calc}` is **metadata about the calculation/aggregation in context**, **not a second numeric value**.

If a Stat displays **Last** of error ratio, the calculation metadata must be distinguished from the error ratio `0.038`. Do not use the calculation name as a query value.

### 3.6. `${__field.name}` and `${__field.labels.service}`

These are **field context** variables, not raw/text variables of a numeric sample.

Example Time series returns:

```text
series label: service="payment-api", region="ap-southeast-1"
point value: 0.062
```

A link intended to open a detail dashboard for the clicked service should use the **service field label** if it still exists, rather than taking `${__value.raw}` and treating `0.062` as the service.

If the query uses `sum without(service)` or a transformation strips label metadata, `${__field.labels.service}` may no longer hold the desired value.

### 3.7. `${__data.fields["trace_id"]}` — Another Field in the Same Row

In a Logs Table, a user may click a `message` cell while wanting to open Tempo with the trace ID in the `trace_id` column. A Data link can read same-row values via the corresponding field variable if supported by the visualization and frame.

Keep `trace_id` as the original String; the rendered text of a `message` cell is not the trace ID. Verify column names, aliases/transforms, and actual row context.

---

## 4. Table for Choosing Raw, Text, Numeric, and Time

| Destination link goal | Consider using | Do not default to |
| --- | --- | --- |
| Filter a metric by numeric raw ratio | `${__value.raw}` or `${__value.numeric}` if numeric | `${__value.text}` containing `%` |
| Display description “at this point is 3.8%” | Text representation | Raw `0.038` if readers need `%` |
| API expecting priority code `2` | Raw code from field | Mapped text `Critical` |
| Search severity by word `Critical` | Text **only if destination defines this exact token** | Raw `2` if destination API rejects numbers |
| API expecting epoch milliseconds | `${__value.time}` in datapoint context | Y value's `${__value.raw}` |
| Tempo link needing trace ID | Row's `trace_id` field or exemplar ID | Numeric latency value |
| Service detail link needing service name | Dashboard variable/field label/row field | Raw error ratio |
| Human-readable runbook link | Text if description needs readability | Forcing raw in every case |
| API expecting duration in ms | Raw only if source is already ms; if s, convert scale verifiably | Formatted text `“420 ms”` |
| API expecting byte count | Raw byte count | Text `1 MiB` without reliable parsing |

**There is no rule that “raw is always right” or “text is always right”.** Right means **the transmitted data matches the destination's schema, type, and unit**.

---

## 5. Impact of Unit and Decimals

### 5.1. Percent: 0–1 vs 0–100

A very common mistake is not knowing which scale a raw ratio uses.

| Actual value | Grafana Unit | Example display | Param if API expects fraction | If API expects percent number |
| --- | --- | --- | --- | --- |
| `0.038` | Percent (0.0–1.0) | `3.8%` | `0.038` | `3.8` |
| `3.8` | Percent (0–100) | `3.8%` | `0.038` | `3.8` |
| `0.5` | Percent (0.0–1.0) | `50%` | `0.5` | `50` |
| `50` | Percent (0–100) | `50%` | `0.5` | `50` |

Two panels can both display **3.8%**, yet their raw values are `0.038` and `3.8`. If destination links use raw, they will send **two different numbers**.

**Lesson:** The data contract must state `error_ratio_fraction` vs `error_percent`. Do not guess from the chart.

### 5.2. Duration: Seconds and Milliseconds

Suppose Prometheus returns:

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

A result of `0.42` means **0.42 seconds**. The formatter may display **420 ms** depending on Unit and magnitude.

If a destination performance API expects `duration_ms`, the parameter needs **420**, not `0.42` and not the string `420 ms`. You can normalize the numeric value in a separate query/field:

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

This expression produces **milliseconds** if histogram buckets are in seconds and the math is valid. Set the matching Unit and distinguish that field from the original query. Do not rely on `${__value.text}` to “extract 420” because text may include units or rounding.

### 5.3. Bytes and Binary Units

Source metric:

```text
memory_bytes = 1048576
```

With IEC bytes Unit, the panel may display **1 MiB**. A link to an API accepting `min_bytes` should carry `1048576`, not `1 MiB`.

If the API accepts decimal megabytes, a different rule applies: 1 MiB does not equal 1 MB. **Do not take display text, strip `MiB`, and assume raw bytes equals 1,000,000.**

### 5.4. Decimals Should Not Discard Precision

An actual ratio:

```text
raw:     0.0000472
display: 0.00%    (if 2 decimals chosen for display)
```

If a Data link uses text to filter a threshold, the value may be **rounded near zero**, causing the destination dashboard to misclassify it.

Principle:

- **Display:** round so readers can scan easily.
- **Lookup, comparison, calculation:** use numeric/raw values with sufficient precision.
- **Reporting:** state rounding conventions clearly, especially for SLOs/error budgets.

Raw values do not necessarily retain infinite digits: datasources, transforms, and number types have precision limits too. Still, **never discard extra digits simply due to presentation Decimals settings**.

### 5.5. Scientific Notation

A very small Number may render as `4.72e-5` or a percentage with few/many digits. A numeric API can usually parse scientific notation if supported by its parser, yet do not assume every URL validation accepts the same format. Verify the destination's **numeric contract** rather than forcing Grafana's text formatter to act as an API serializer.

---

## 6. Value Mappings: Raw Codes and Friendly Labels

Value mappings are the classic reason `__value.text` carries a different meaning than `__value.raw`.

### 6.1. Status Code Example

Suppose the source returns a numeric `health_code` field:

| Raw code | Value mapping | Possible display color |
| ---: | --- | --- |
| 0 | Healthy | Green |
| 1 | Degraded | Yellow |
| 2 | Critical | Red |

When clicking a cell showing **Critical**:

- Raw value: `2`.
- Text representation may be `Critical`.
- Red color is **presentation**, not automatically present in URL values.
- If the destination dashboard filters by `health_code=2`, use the **raw/numeric code**.
- If a runbook page has anchor `#critical`, a word token may be used, though avoid relying on text with spaces or changeable locales.

### 6.2. Range Mappings

A `latency_ms` field has Value mappings:

```text
0–199 ms    → Fast
200–499 ms  → Elevated
≥500 ms     → Slow
```

Both raw values `510` and `900` can display **Slow**. Passing text `Slow` to an API needing exact latency **loses information**: two distinct events collapse into one token.

A many-to-one mapping from raw values to display text cannot be accurately reversed.

### 6.3. Regex Mappings

A regex mapping can shorten long strings into brief labels. Turning `/api/orders/123` into “Orders endpoint” and passing that text as a `route` parameter will **no longer match the original path**. If filtering by route template is needed, pass the **real route label/template**, not a display name formatted for readability.

### 6.4. Special Value Mappings

Mappings for `null`, `NaN`, `Infinity`, or special values can change display text to:

```text
No data
Unknown
Not available
```

These are **display labels**, not proof that the raw value in the datasource is the string `"Unknown"`.

Specifically:

- Raw Number `0` differs from `null`.
- `NaN` differs from `0`.
- A query returning zero rows differs from a row with a `null` field.
- A data source query error differs from `null` data.

The destination link must understand these states; do not generate `status=Healthy` simply due to misconfigured value mappings.

---

## 7. Thresholds and Colors Do Not Alter Raw Data

A Time series has thresholds:

```text
error_ratio < 0.01   → normal
error_ratio ≥ 0.01   → warning
error_ratio ≥ 0.05   → critical
```

Thresholds can change background, line, cell, or display label colors depending on visualization. **Typically, thresholds do not alter the number returned by the query.**

For example, raw `0.038` remains `0.038` even if the panel highlights it yellow and displays `3.8%`.

If you want `severity=warning` in a URL, use **defined severity mapping logic** (Value mapping, query, or calculation) and inspect actual text/values; never assume yellow color turned the raw value into the string `warning`.

### 7.1. Field Overrides Can Differ by Series

A multi-field panel may have:

- `error_ratio` → Unit Percent (0.0–1.0).
- `latency_seconds` → Unit seconds.
- `queue_depth` → Unit count.

If a Data link applies to multiple fields and uses `${__value.text}`, the URL may carry **three different text formats** depending on which field was clicked. An API accepting `value` must know the corresponding **metric identity** and **unit**.

### 7.2. Name-Based Overrides Break After Transforms

If field `error_ratio` is aliased to `Errors` after a transformation, an override matching only the old name may fail to apply Unit Percent. Data link text from a series suddenly flips from `3.8%` to `0.038`, affecting URLs or runbook displays.

Avoid using formatted text as a technical identifier. Audit overrides/aliases and retest links after every schema change.

### 7.3. Keep Metadata Alongside Values

An investigation URL may need:

```text
metric=error_ratio
value=0.038
unit=fraction
service=checkout-api
timestamp=...
```

Passing raw **with semantics** is easier to verify than passing `value=3.8%` alone where the destination does not know the denominator/scale.

---

## 8. Formatted Text Can Be Non-Unique and Unstable

Suppose raw values are:

| Raw | Display rounded to 1 decimal |
| ---: | --- |
| 1.21 | 1.2 |
| 1.24 | 1.2 |
| 1.25 | 1.3 depending on rounding rules |
| 1.249 | 1.2 or 1.25 depending on Decimals |

If text is used as a lookup key, multiple raw values can **collide into the same display value**. Conversely, the same raw value can display differently when:

- Unit changes.
- Decimals change.
- Locale or separator characters change.
- Value mappings are added.
- Label language changes.
- The panel moves to another visualization.
- Grafana or a plugin updates.
- Field overrides change.

**Keys must be stable in data, not presentation.** To find a request, use request ID; to find a trace, use trace ID; to filter a service, use the label value. Do not pick a mutable display string like “p95 = 420 ms” as a key.

---

## 9. Distinguishing Clicked Field Value from Dashboard Variables

A dashboard has variables:

```text
environment = prod
service = All
region = ap-southeast-1
```

Time series has two lines:

```text
checkout-api  error_ratio=0.038
payment-api   error_ratio=0.062
```

The user clicks **payment-api**, value `0.062`.

Three different contexts:

1. `${service}`: **dashboard variable** selection — here `All` or a configured list.
2. `${__field.labels.service}`: label of the **clicked series** — expected `payment-api` if the query preserved this label.
3. `${__value.raw}`: value **of the clicked point** — `0.062`.

Passing `${service}` into the destination dashboard's `var-service` parameter may open **all services**, contradicting single-series drill-down. Passing `${__value.raw}` into `var-service` is even worse: the destination receives `0.062` as a service name.

### 9.1. Table for Choosing Data to Pass

| Destination parameter | Right source when clicking payment-api |
| --- | --- |
| `var-environment` | Dashboard variable `environment` |
| `var-service` | Series `service` label or row field |
| `var-region` | Field label or dashboard variable, per semantics |
| `selected_error_ratio` | Point raw/numeric value |
| `selected_time` | Point timestamp |
| `trace_id` | **None** if metric series carries no trace context |

### 9.2. Labels Can Be Lost During Aggregation

Example query:

```promql
sum (
  rate(http_requests_total{
    service=~"checkout-api|payment-api",
    status=~"5.."
  }[5m])
)
```

This query collapses into one series **with no `service` label**. A Data link using `${__field.labels.service}` may fail to interpolate a value.

If drill-down by service is needed:

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"checkout-api|payment-api",
    status=~"5.."
  }[5m])
)
```

Output preserves the `service` label. Do not use a numeric value's formatter to “recreate” a label that the query dropped.

### 9.3. Field Name Does Not Always Equal Label Value

`${__field.name}` may be `Value`, `error_ratio`, or an alias generated by the datasource/transformations. It is **not necessarily** the service. Use the proper label/row field when an identifier is required.

---

## 10. Data Links with Tables: Click One Cell, Capture Multiple Same-Row Fields

A Logs Table contains:

| Time (UTC) | service | http_status | duration_ms | trace_id |
| --- | --- | --- | ---: | --- |
| 03:10:05 | checkout-api | 503 | 420 | `4bf92f3577b34da6a3ce929d0e0e4736` |
| 03:10:06 | payment-api | 200 | 73 | `11111111111111111111111111111111` |

The user clicks cell **duration_ms=420** to open a trace. Using `${__value.raw}` passes **420** — that is latency, **not the trace ID**.

To capture the row's trace ID:

```text
${__data.fields["trace_id"]}
```

Scenarios to verify:

- Does the `trace_id` field still exist in the data frame after transformations?
- Was the field renamed to `Trace ID`?
- Are there two fields with the same name from different queries?
- Is the link attached to the right cell/row context?
- Is the trace ID value complete, not truncated as in the UI?
- How does the link behave on a row where trace ID is `null`?
- Does the Grafana version/plugin support name-based field lookup in that context?

### 10.1. ID Strings Should Never Be Converted to Numbers

Trace IDs, span IDs, request IDs, accounts, or route IDs are **identifiers**, not numeric quantities.

```text
Original Trace ID:  00ab17...
Convert to Number:  may fail, strip leading zeros, lose digits, or alter representation
```

An ID exceeding the safe integer limit of the numeric type used can suffer precision loss. Keep Strings intact, using raw field values or appropriate field-based links.

### 10.2. Clicking Status Code

In a Table where status `503` is mapped to display `Server error`:

- To query Loki `http_status=503`, pass **raw 503** or the status code row field.
- To open documentation explaining HTTP statuses, a URL based on code `503` can be used.
- To display a title `“Logs for Server error”`, text representation can be helpful.
- If status is a String `"503"`, `__value.numeric` is not mandatory; the destination may expect the exact raw string.

---

## 11. Time in Data Links: Y Value, Point Timestamp, and Time Range

Separate three concepts:

- **Y value:** numeric value of the clicked point, e.g., `0.038`.
- **Point time:** timestamp of the point, e.g., `2026-12-08T03:10:05Z`.
- **Dashboard time range:** current window, e.g., `03:00–03:30 UTC`.

None automatically substitutes for another.

### 11.1. `${__value.time}` Is Not `${__url_time_range}`

| Variable | Meaning |
| --- | --- |
| `${__value.time}` | Timestamp attached to the datapoint/cell if present |
| `${__url_time_range}` | Current time range formatted for URL insertion in supported link contexts |
| `${__from}` | Time range start timestamp in supported contexts |
| `${__to}` | Time range end timestamp in supported contexts |

A destination dashboard using a time picker usually needs **from/to** or a range passed via link settings. Sending only the point timestamp into `from` without setting `to` may yield an unintended search window.

### 11.2. Keep Original Range or Zoom Around Point?

**Keep dashboard range** when investigating a trend: e.g., errors climbed over 30 minutes, and you want logs across the whole window.

**Zoom around point** when inspecting a specific request: e.g., ±5 minutes around a spike.

Do not assume inserting math like `${__value.time}-300000` into a URL will make Grafana evaluate subtraction inside the template. Grafana variable interpolation **is not an arbitrary JavaScript math runtime**. Use only time range/link editor features or formulas documented for your version; if dynamic window calculation is required, perform it in a controlled destination page/backend.

### 11.3. Unix Milliseconds and Date Formats

A timestamp represented in ISO:

```text
2026-12-08T03:10:05Z
```

can be sent in URLs as epoch milliseconds via data-link time variables. **Do not confuse with epoch seconds or nanoseconds.** If the destination API expects seconds, convert per contract. Do not use display text `“08/12/2026 10:10”` as a technical timestamp when timezone/seconds/milliseconds matter.

### 11.4. Display Timezone Does Not Change the Instant

`2026-12-08T03:10:05Z` and `2026-12-08T10:10:05+07:00` are the exact same instant. Dashboard timezone settings can make displayed text differ. If a Data link passes raw time/epoch accurately, the destination understands the same event; passing text without an offset easily causes two systems to interpret it seven hours apart.

---

## 12. URL Encoding Differs from Value Formatting

These are **two independent steps**:

1. **Value selection:** Raw, text, numeric, timestamp, label, or field value?
2. **Encoding for URL insertion:** Use URL encoding/query parameter handling to preserve special characters.

A valid String value such as:

```text
route = /api/v2/orders/{orderId}/confirm?source=mobile&retry=1
```

must not be pasted verbatim into a URL query string without encoding. `?`, `&`, `#`, `%`, spaces, Unicode, and `=` can alter URL structure.

### 12.1. Two Commonly Confused Mistakes

**Mistake A — Choosing the wrong representation**

```text
Raw error_ratio: 0.038
Text display: 3.8%
API expects fraction: 0.038
```

Using text violates the contract even if URL encoding is flawless.

**Mistake B — Choosing the right representation without encoding**

```text
Raw route: /checkout?channel=web&country=VN
```

Using the unencoded raw string allows `country` to break out as a separate parameter outside the route value.

**Solution:** Select the right value **and** encode the URL component per context.

### 12.2. Dashboard Variable Formatters Are Not `__value.raw`

Grafana supports formatters for **dashboard variables**, such as:

```text
${service:regex}
${service:sqlstring}
${service:text}
${service:percentencode}
${service:queryparam}
${service:raw}
```

The syntax `${service:raw}` is a **format option of dashboard variable `service`**. It is **completely different** from `${__value.raw}`, which is the **raw value of the clicked point/cell** in a data link.

You cannot replace:

```text
${__value.raw}
```

with:

```text
${service:raw}
```

and expect identical results: one reads the datapoint, the other reads the dropdown selection.

### 12.3. Destination Dashboard Query Parameters Example

Grafana dashboard URLs commonly use parameter names:

```text
var-service=checkout-api
var-environment=prod
from=...
to=...
```

An illustrative link template:

```text
/d/service-detail/service-detail?var-service=${__field.labels.service}&${environment:queryparam}&${__url_time_range}
```

**Verify this template on a real version:** some `queryparam` formatters already emit `var-environment=...`; combining them directly into a URL with field-label interpolation must be **encoded and preview-checked**. Do not assume placeholders in every link editor are handled identically, especially with special characters.

### 12.4. Multi-Select and All

A `service` variable with two selected values may require **multiple query parameters**:

```text
var-service=checkout-api&var-service=payment-api
```

Do not manually join `"checkout-api,payment-api"` and assume equivalence. Use the include template variables feature or an appropriate formatter like `:queryparam` **when supported by the link context**, and inspect the real URL.

When dashboard variable `service=All` and you want to drill down to the **exact clicked series**, use the series's field label—do not pass `All` into `var-service`.

### 12.5. Avoid Double Encoding

A value URL-encoded before entering a link mechanism that encodes again may show `%25` instead of `%`. Always inspect the **final URL** opened by the browser, not just the template string in the editor.

Do not assume Grafana always encodes or never encodes every variable: behavior depends on link location, formatter, version, and URL construction method.

---

## 13. Designing Links According to the Destination Contract

A proper link needs a **parameter specification**, not just a template.

### 13.1. Simple Contract Table

| Parameter | Target type | Meaning | Suggested source |
| --- | --- | --- | --- |
| `service` | String | Actual label value | Field label or row field |
| `environment` | String | Env code `prod` | Dashboard variable value |
| `metric` | String | Standard metric name | Reliable field/query metadata |
| `value` | Number | Raw 0–1 fraction | Numeric/raw value if valid |
| `timestamp_ms` | Integer | Unix ms at point | Point time variable in supported context |
| `from`, `to` | Time range | Viewing window | Dashboard link time range |
| `trace_id` | String | Intact Trace ID | Same-row data field/exemplar |
| `status_code` | String/Integer | HTTP code per API | Raw status field |

When a parameter is ambiguous, rename it to make the unit explicit:

- `latency_seconds` instead of `latency`.
- `latency_ms` if numbers are normalized to ms.
- `error_ratio_fraction` instead of `error_rate` if the API expects a 0–1 fraction.
- `timestamp_ms` to avoid confusion with epoch seconds.
- `route_template` to distinguish from raw URLs containing request IDs.

### 13.2. When the Destination Only Accepts Formatted Text

A ticketing/reporting system might only need a description “HTTP 5xx = 3.8%”. Here formatted text makes sense because a human reader is the primary consumer, not a math parser.

However, if the link also uses that same text as an SQL/PromQL filter, separate them:

```text
label = "HTTP 5xx = 3.8%"    (for humans)
value = 0.038                (for queries, if required by contract)
```

Do not force an API to reverse-parse a prose description that operators might alter via Unit/Decimals.

---

## 14. Prometheus Scenario: From HTTP 5xx Ratio to Detail Dashboard

### 14.1. Query Measuring Ratio as a Fraction

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

The result is a fractional Number when data is valid. Example:

| service | Raw fraction | Text if Unit Percent (0.0–1.0) |
| --- | ---: | --- |
| checkout-api | 0.038 | 3.8% |
| payment-api | 0.062 | 6.2% |

**There is no guarantee** every service appears: if one side lacks a series, vector matching may yield no result; if the denominator is 0, the ratio may be unusable.

### 14.2. Link Design

When clicking `payment-api`:

- Take `service` from the field label.
- Take the raw fraction value from `${__value.raw}` or appropriate numeric form.
- Take point time or dashboard time range as needed.
- Preserve environment `prod`.

A destination URL might have semantics:

```text
/dashboard-detail
  ?var-service=payment-api
  &var-environment=prod
  &selected_error_ratio_fraction=0.062
  &from=...
  &to=...
```

This is a **schema illustration**, not a Grafana URL you can copy verbatim line by line. The destination dashboard must have corresponding variable names, or translate parameters to a supported configuration.

### 14.3. Two Wrong Link Patterns

**Wrong 1 — Sending text into a numeric field**

```text
selected_error_ratio_fraction=6.2%
```

Destination expects a fractional Number but receives text with a `%` sign.

**Wrong 2 — Taking dashboard variable `service` while `All` is selected**

```text
var-service=All
```

Destination no longer knows you clicked `payment-api`.

### 14.4. When Building a Threshold Filter

If the destination dashboard accepts `min_error_ratio_fraction`:

- Raw value `0.062` can be the clicked threshold.
- Do not use display text `6.2%` unless the destination defines a parser.
- If the destination filters by percent number `6.2`, convert scale explicitly in the right place.
- Check Number precision and decimal separators, especially for very small rates.

### 14.5. Warning About Aggregated Graphs

`sum by(service)` keeps the `service` label; changing it to `sum(...)` without labels leaves no `service` field label for a Data link. Panel titles or dashboard variables cannot reliably recover lost identity when users are viewing `All`.

---

## 15. Loki Scenario: Status Text, Log Message, and Route

### 15.1. Example JSON Log

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "environment": "prod",
  "route": "/checkout",
  "http_status": 503,
  "duration_ms": 420.5,
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

A Table can be created from a Loki query and suitable transformations to expose separate fields. `http_status` is a Number in the JSON above; `message` is a String; `trace_id` is a String.

### 15.2. Mapped Status

The Table panel displays status `503` as **Server error** via Value mapping.

When clicking status to open a `Logs by status` dashboard:

- If the destination uses `http_status="503"`, take the raw status code.
- If the destination uses category `category=server-error`, that is a different **business mapping** requiring explicit rules.
- If `${__value.text}` sends `Server error` into a Loki selector, the selector may **find no logs** because logs store code `503`, not the words `Server error`.

### 15.3. Example LogQL at Destination

If logs have status as a JSON field and use an appropriate parser, a query can filter:

```logql
{environment="prod",service="checkout-api"}
| json
| http_status = 503
```

Exact filter syntax depends on field type/LogQL mode and log structure; do not build queries from uncontrolled URL values.

If searching by raw route:

```logql
{environment="prod",service="checkout-api"}
| json
| route="/checkout"
```

A route with `/` works fine inside a properly quoted LogQL string, yet when passed through a URL it must be **encoded** appropriately. Do not map a route template to text “Checkout endpoint” and expect raw log filtering to still match.

### 15.4. From Log Row to Tempo

The Data link needs the **row's `trace_id`**, not `${__value.raw}` if the user clicks status or duration. Only when clicking the `trace_id` cell directly with the data link attached to that exact field will raw value match the ID to pass.

---

## 16. Tempo Scenario: Exact Raw ID Matters More Than Pretty Text

Trace IDs and Span IDs are **identifiers**, not measurement values.

### 16.1. What You Must Never Do to a Trace ID

- Do not Convert String → Number.
- Do not round.
- Do not take text truncated with an ellipsis `…`.
- Do not alter letter casing without understanding the ID's contract.
- Do not strip leading zeros.
- Do not use numeric Duration or Error ratio values as a trace ID.
- Do not build unencoded URLs if ID/metadata contains special characters.

### 16.2. A Trace ID Link Can Succeed at URL Level Yet Still Find No Trace

Reasons:

- Trace was sampled out.
- Ingestion delay or pipeline drop.
- Trace exceeded retention.
- Wrong tenant/data source.
- Trace ID corrupted/lost during transforms.
- Unrelated search time range.
- User lacks permission to view Tempo.

**Not finding a trace does not prove the request did not exist.** Do not try to fix it by swapping the raw ID for another field's text.

### 16.3. One Log Can Correlate with Multiple Spans

If the goal is opening a trace to investigate, a Data link by `trace_id` makes more sense than joining a log row with all spans (which multiplies log counts). Verify the **exact trace ID** before drawing conclusions about the data source.

---

## 17. Placeholder Syntax and Panel Configuration

General steps, depending on Grafana version:

1. Open a dashboard with a data source/query and a panel containing real data.
2. Select **Edit panel**.
3. Open **Data links** in the configuration section matching the visualization/field.
4. Add a new link; set a title describing the destination, e.g., `Investigate raw error ratio`.
5. Choose a destination URL controlled by the organization.
6. Use the **variable picker** or syntax supported by your Grafana version to reference clicked data.
7. If passing dashboard variables/time range is needed, use appropriate link editor options or formatters.
8. Save the panel and dashboard.
9. Click **real data**: a point, cell, or Stat value.
10. Inspect the URL preview/resulting link before considering it complete.
11. Retest after changing Unit, Value mapping, Decimals, and variable selections.
12. Check permissions, tenant, and time range on the destination dashboard.

### 17.1. Not All Visualizations Provide the Same Placeholders

A Time series has clearly timestamped datapoints; a Stat may only have a reduced value; a Table has cell/row context; a Logs panel has a different log structure. Do not rely on one URL formula and apply it blindly across every visualization.

### 17.2. Multiple Data Links

When a panel has multiple links, users may see a link selection menu on click. Name them to distinguish intent:

- `Open logs for service/time`.
- `Open trace from trace_id`.
- `Explain numeric error ratio`.
- `Open service runbook`.

Do not create two identically named links where one passes raw and the other passes text without explanation; this causes confusion during urgent incidents.

### 17.3. One-Click Links

Some visualizations have an option to open a link on a single click or trigger a direct action. Verify interaction behavior so users do not accidentally open external URLs, and never assume the clicked value field behaves identically across all visualizations.

---

## 18. Inspect the Final URL Before Concluding a Link Is Right

A URL template **is not** proof that the URL interpolated accurately.

### 18.1. Test Input Data

```text
environment = prod
service = checkout-api
error_ratio (Number) = 0.038
Unit = Percent (0.0–1.0)
Decimals = 1
display text = 3.8%
```

### 18.2. Expected Results

If the destination needs fraction:

```text
...&service=checkout-api&error_ratio_fraction=0.038
```

If the destination needs text for a ticket description:

```text
...&description=HTTP%205xx%20is%203.8%25
```

`%25` in the URL is encoded to represent the `%` symbol. This is an **illustration of URL encoding**, not a guarantee that Grafana always produces that exact string for every placeholder.

### 18.3. What to Scrutinize

- Do parameter names match the destination schema?
- Do raw values have the right type and scale?
- Were text values altered by formatting or rounding?
- Are there unencoded `&` signs breaking parameter values?
- Are there unencoded `%` signs or double encoding?
- Is `var-service=All` appearing even though a specific series was clicked?
- Are `from`/`to` valid and in the right timezone/epoch scale?
- Does the destination query expect String `"503"` or Number `503`?
- Are any secrets or PII exposed in the URL?
- Does the browser navigate to the right tenant/datasource?

### 18.4. URL Preview Does Not Replace Checking Destination Data

A link carrying `error_ratio_fraction=0.038` may look right while the destination dashboard filters on **percent 0–100** and drops all data. Confirm both the **request/URL** and **how the destination interprets it**.

---

## 19. Post-Transformation Raw Differs from Original Data Source Raw

Another diagnostic mistake is thinking `__value.raw` always equals the value emitted by the exporter.

### 19.1. Scale Transformation Example

Original data:

```text
latency_seconds = 0.42
```

A transformation or new query computes:

```text
latency_ms = latency_seconds × 1000 = 420
```

If the Data link is attached to the **resulting `latency_ms` field**, that field's raw value can be **420** — completely different from the original field's raw `0.42`.

Ask:

- Which field was clicked?
- Is the link attached to the original field or the newly computed field?
- In what order did transformations run?
- What does Query inspector show?
- At which stage is Inspect → Data viewing?
- What is the Unit of the resulting field?

### 19.2. Reduce

A Time series has 300 `error_ratio` samples, Reduced to **Max** = `0.062`. Stat displays **6.2%**. The Stat's raw value may be `0.062`, **not each original sample**. It is the computed Max result.

If the destination link needs the **exact timestamp that produced the Max**, raw `0.062` alone is insufficient. Reduce Max does not necessarily preserve the Max sample's timestamp in Data link context. You need a query/transform designed to return the timestamp as well, or open Explore with the original range to locate the corresponding point.

### 19.3. Join/Merge Can Alter Field Identity

After Join by field or Merge series/tables:

- A field may be renamed.
- Two fields with the same name may be disambiguated.
- Labels may no longer be intact.
- A clicked row may hold data from multiple sources without guaranteeing every field shares the same grain if joined improperly.

Do not read `${__value.raw}` from the `error_ratio` column and assume it came straight from Prometheus query B; it could be a calculation A/B output and could be wrong if the join misaligned rows.

### 19.4. Query Inspector and Inspect Data Are Not Always the Same Layer

- **Query inspector** lets you inspect raw requests/responses from the data source.
- **Inspect → Data** lets you inspect data frames at a display stage; depending on UI it may already have transformations applied or offer a toggle.

If a Data link's raw value does not match expectations, compare **raw response → transformation output → field value → display text** in order.

---

## 20. When Status Labels Differ from Codes: Design Two Separate Links

A dashboard Table has:

| service | health_code | mapped label |
| --- | ---: | --- |
| checkout-api | 2 | Critical |
| payment-api | 1 | Degraded |
| catalog-api | 0 | Healthy |

There are two link goals.

**Link A — Filter technical events**

Destination accepts `health_code=2`. Suitable source: raw code Number or original status-code field.

**Link B — Open explanatory runbook**

Destination has content `critical` or a page using a defined text token. The source can be a label text, **but must use a standardized token** rather than depending on a display label that might change to `Severe` or a translated phrase.

### Better Design

Store separately:

```text
status_code  = 2
status_token = "critical"
status_label = "Severe"
```

- `status_code`: machine/API.
- `status_token`: stable, untranslated URL slug.
- `status_label`: humans.

Do not use Value mapping as the mechanism to produce an API-contract slug if mappings are treated as UI customization.

---

## 21. Null, NaN, No Data, and Zero Values

### 21.1. Four Distinct States

| Situation | Meaning | Data link |
| --- | --- | --- |
| Number `0` | Numeric value zero | Pass `0` if destination accepts this value |
| Field `null` | Missing value on row/point | Avoid passing as `0` without basis |
| `NaN` / Inf | Non-finite/undefined numeric result | Destination must have its own valid handling |
| No row/series | No datapoint to click | Point-based data link may not appear |
| Query error 403/timeout | Data cannot be verified | Do not convert into “healthy” |

### 21.2. Text Mapping of Null Does Not Make Null a String

A Value mapping may display `null` as **Unknown**. That does not mean the source returned the string `"Unknown"`. If the destination accepts enum `missing`, define missing-value handling explicitly rather than taking the current display text.

### 21.3. A Valid Zero Is Not No Data

In error counts, `0` can mean zero errors during the measurement window **if telemetry is complete**. Raw zero is a valid numeric value to pass, yet the destination link still needs time range/service scope. A data link carrying only `value=0` does not prove the system is healthy.

### 21.4. Data Links and Query Errors

When a data source query fails, do not try to generate a `value=0` link on the panel just to “avoid breaking UX”. Display the error or missing-data state; operators need to know observability was interrupted.

---

## 22. Security, Access Control, and Information in URLs

Raw values **are not inherently safer than formatted text**. Both can contain sensitive data.

### 22.1. Do Not Pass Secrets/PII into URLs

Dangerous fields:

- API tokens, session IDs, access keys.
- Customer IDs or emails if forbidden by policy.
- Internal URLs containing credentials.
- SQL parameters or log text containing secrets.
- Full request bodies or queries containing personal data.

URLs can be saved in browser history, proxy/access logs, analytics, tickets/chat, and referrer headers. Do not use data links to send internal data to an external site without an authorizing policy.

### 22.2. Permissions Live at the Destination and Data Source

A data link to Tempo does not grant trace-viewing permissions. Dashboard variable `environment=prod` does not replace Prometheus/Loki/Tempo permissions. If a user is unauthorized:

- The link may open the destination page and return 403.
- Do not infer the trace/log does not exist.
- Do not bypass by altering tenant URLs or passing tokens in query strings.

### 22.3. Encode to Preserve Values, Not to Bypass Controls

URL encoding only ensures valid URL syntax; it **does not enforce authorization** and **does not automatically prevent every form of injection** on the target system. The backend must validate parameters and access permissions.

### 22.4. Links to External Domains

For links opening websites outside the organization:

- Do not pass `${__all_variables}` if it contains unrelated internal data.
- Send only the minimum required information.
- Verify the external hostname and data handling policy.
- Do not pass long raw log lines potentially containing PII as URL parameters.

---

## 23. Provisioning and Variability Across Grafana Versions

Dashboards managed via JSON/provisioning can hold data links, field overrides, transformations, and variable definitions. A minor change in a formatter or query alias can break a link silently without throwing errors.

### 23.1. Illustrative JSON Snippet

```json
{
  "panels": [
    {
      "title": "HTTP 5xx ratio",
      "fieldConfig": {
        "defaults": {
          "unit": "percentunit",
          "decimals": 1,
          "links": [
            {
              "title": "Investigate raw ratio",
              "url": "/d/service-detail/service-detail?ratio=${__value.raw}"
            }
          ]
        }
      }
    }
  ]
}
```

This is an **illustrative conceptual excerpt**, not complete importable JSON. Link schemas, migrations, `fieldConfig`, and plugin options depend on Grafana version; to provision reliably, **configure in the target version's UI → export JSON → review diff → test in staging → deploy**.

### 23.2. Changes That Can Break Links

1. Query changes ratio from fraction `0.038` to percent `3.8`.
2. Unit changes from Percent (0.0–1.0) to Percent (0–100).
3. Field rename causes override matching to fail.
4. Value mapping changes from `Critical` to `Severe`.
5. Query aggregation drops the `service` label.
6. Transformation converts a row field from Number to String.
7. Table drops the `trace_id` column required by a data link.
8. Dashboard variable `service` is renamed to `application`.
9. Data link target renames param `ratio` to `ratio_fraction`.
10. A visualization plugin upgrade alters which variables are exposed in link context.

### 23.3. Contract Tests for Links

For critical dashboards:

- Use a **test datapoint** with raw Number `0.038`, display `3.8%`.
- Confirm links to numeric APIs receive `0.038`.
- Set status code `2` mapped to `Critical`.
- Confirm code-links receive `2` and runbook-links receive the right token.
- Test a String ID with leading zeros.
- Test routes with `&`/`?`.
- Test dashboard variable = `All` while clicking a specific series.
- Test absolute time ranges.
- Test user roles with and without destination permissions.

Test data is valuable because it catches **semantic bugs** that valid JSON schemas cannot flag.

---

## 24. Case Study 1 — 3.8% Error Rate Breaks Threshold Filtering

### Context

Panel has:

```text
Raw error_ratio: 0.038
Unit: Percent (0.0–1.0)
Decimals: 1
Display: 3.8%
```

A Data link to an investigation dashboard passes `min_ratio` via `${__value.text}`. The destination dashboard expects a fractional Number.

### Symptom

The destination dashboard returns no data or filters wrongly; the URL may contain `3.8%` or its encoded text form.

### Investigation

1. Check Query inspector: what is the raw ratio at the source/transform?
2. Check field Unit/Decimals.
3. Check the Data link variable: `__value.text` or `__value.raw`?
4. Inspect the actual opened URL.
5. Read the destination dashboard contract: does `min_ratio` expect a fraction, percent number, or string?
6. If it expects a fraction, use raw/numeric value `0.038` per context.
7. Temporarily change Unit/Decimals and confirm the technical URL **does not change due to presentation**.
8. Test a tiny number `0.0000472` to catch rounding-to-zero bugs.

### Conclusion

The bug was caused by **passing formatted text into a numeric parameter**, not Prometheus lacking metrics. Changing the display Unit is only presentation; the link contract governs selecting raw/numeric.

---

## 25. Case Study 2 — “Critical” Label Does Not Match Status Code 2

### Context

Stat displays a health code with Value mapping:

```text
0 → Healthy
1 → Degraded
2 → Critical
```

The on-call engineer clicks Stat and opens dashboard `Health history`, yet the URL sends `var-state=Critical`. The destination dashboard filters `state_code="2"`.

### Symptom

The destination dashboard displays No data even though the source has state code `2` rows.

### Investigation

- Check the raw Number in Inspect.
- Confirm mapping `2 → Critical`.
- Check which placeholder the link uses.
- Check whether the destination query filters by code or label.
- If the destination accepts code, pass raw/numeric `2`; if text is needed for a title, use a separate label parameter.

### Lesson

**Mappings help viewers scan quickly but do not change the stored value's contract.** Codes and text labels are two distinct properties.

---

## 26. Case Study 3 — Bytes Passed as MiB Text

### Context

A memory usage panel receives `1048576` bytes and displays `1 MiB`. The designer passed text to an external diagnostics API with parameter `used_bytes`.

### Discrepancy

- The API expects Integer bytes.
- Text contains `MiB`, breaking the parser.
- If the ops team simply extracts `1` and multiplies by one million, the result becomes `1,000,000` bytes instead of `1,048,576`.

### Fix

1. Confirm the original metric has Unit bytes.
2. Pass raw numeric bytes `1048576` to `used_bytes`.
3. If the API expects a MiB number, convert scale using verified `÷ 1024²` math.
4. Keep `1 MiB` text in human-facing descriptions.
5. Test both `1 MiB` and `1 MB` to catch binary/decimal confusion.

---

## 27. Case Study 4 — Clicking `payment-api` Errors Yet Detail Dashboard Opens `All`

### Context

Dashboard variable `service=All`, Time series split by service. A user clicks the `payment-api` series at a point with raw error ratio `0.062`.

Data link uses:

```text
${service}
```

to set parameter `var-service`.

### Error

That placeholder is the dashboard selection **All**, not the clicked series's identity.

### Fix

- Pull `service` from field label `${__field.labels.service}` if labels remain intact.
- Pull ratio from `${__value.raw}` if the destination needs a fraction.
- Pull time range per link context.
- Verify the URL carries `payment-api` and `0.062`, not `All` and `6.2%`.
- Test single, multi, and All selections.

**Lesson:** Right raw value combined with wrong **field/series context** still produces an inaccurate drill-down.

---

## 28. Case Study 5 — Duplicate Status Name After Changing Value Mapping

### Context

An external runbook URL has an anchor based on `__value.text`:

```text
/runbooks#Critical
```

An editor changes the mapping `Critical` to `Severe`. The destination URL lacks the new anchor, so the link jumps to the wrong section.

### Architectural Fix

Do not use a human-editable/translatable label as a technical URL slug. Use:

```text
status_code  = 2
status_token = "critical"
status_label = "Severe"
```

Pass `status_token` from reliable data; keep labels strictly for display. If no token exists yet, map the code in the backend using a version-controlled lookup table.

**Lesson:** Raw values preserve identity, while formatted text aids communication. They serve two separate needs.

---

## 29. Case Study 6 — Tempo Cannot Find Trace Due to Lost ID Digits

### Context

A logs table has long trace IDs in JSON. The designer accidentally converted field `trace_id` from String to Number to align visually with other columns, then created a Data link to Tempo.

### Symptom

URL contains rounded IDs, stripped leading zeros, or invalid digits. Tempo reports trace not found.

### Diagnosis

1. View the raw log in Loki/Explore to get the real String ID.
2. Inspect `trace_id` after transformations.
3. Spot the String → Number conversion on an identifier.
4. Restore the original String, avoiding rounding/truncation steps.
5. Attach the Data link using the `trace_id` row field.
6. Verify time range, tenant, and permissions once the ID is accurate.

### Lesson

**A field's raw value after a bad transformation can still diverge from the source's raw value.** Preserve identifier data types from the beginning; you cannot “use `__value.raw`” to rescue an ID that already lost precision.

---

## 30. Case Study 7 — Displayed Clock Time Looks Right, Yet Link Timestamp Is Wrong

### Context

A Table displays an event at **10:10 UTC+07**. A Data link to logs sends the formatted string `08/12/2026 10:10` without a timezone.

The destination system interprets it as **10:10 UTC**, seven hours later than the real event.

### Remediation

- Keep the original timestamp with timezone `2026-12-08T03:10:00Z` if the destination API expects ISO.
- Or pass epoch milliseconds per contract.
- Use `${__value.time}` if clicking a datapoint provides point-time context and outputs valid Unix ms.
- For Tables, consider the same-row `timestamp` field if needed.
- Never use display text without an offset as a time key.
- Check both the current time range and point timestamp.

**Lesson:** Formatted date/time serves humans; **instant identity** requires explicit timezone/epoch.

---

## 31. Checking via Explore and Query Inspector

When a data link opens wrong results, verify in order to avoid editing source queries if the bug is only in formatting.

### Step 1 — Lock Down Context

Record:

- Dashboard and panel UID/ID.
- Datasource UID/tenant and active permissions.
- Time range/refresh and timezone.
- Dashboard variables `environment,service,region,route`.
- Clicked series/row/cell.
- Field Unit, Decimals, Value mappings, Overrides.
- Data link title, URL template, and actual URL.

### Step 2 — Query Inspector

Check:

- Does the source return the expected raw value?
- Is the numeric field type accurate?
- Do labels such as `service`/`route` still exist?
- Did Query A/B change scale relative to design?
- Are time range and query evaluation windows accurate?
- Did the query return an error or no data?

### Step 3 — Inspect → Data

Inspect values/fields **before and after transformations when supported by the UI**. If the Grafana version only shows transformed data, temporarily disable transformations to compare before/after field values.

### Step 4 — Verify Link Interpolation

- Did it use `__value.raw`, `__value.text`, `__value.numeric`, or `__value.time`?
- Did it mistakenly take a dashboard variable instead of a field label?
- Did it mistakenly take a numeric point value instead of a row trace ID?
- Were URLs encoded and time ranges passed appropriately?

### Step 5 — Check Destination

- Which type/unit does the destination API/dashboard expect?
- Are parameter names exact?
- Are destination data source and tenant permitted?
- Does the destination query use real values or text labels?
- Is No data due to filters rather than a broken link?

### Step 6 — Retest After Fixing

Retest the exact same datapoint with the exact same absolute time range, then test edge cases around units, decimals, mappings, nulls, and All/multi-select.

---

## 32. Quick Diagnostic Table

| Symptom | Possible cause | How to verify and fix |
| --- | --- | --- |
| URL has `3.8%`, API expects fraction | Used `__value.text` | Use raw/numeric per contract |
| API expects `3.8` but receives `0.038` | Missing scale conversion | Compute `fraction × 100` verifiably |
| Status `Critical` fails to filter code `2` | Captured mapped label | Pass raw code/field |
| Runbook link breaks after language change | Used translated text as slug | Use stable token/code |
| URL has `1 MiB`, API expects bytes | Used formatted Unit | Pass raw bytes |
| Link filters wrongly on tiny values | Display was rounded | Check numeric/raw precision |
| Clicking payment opens All | Used dashboard variable | Pull series label/row field |
| Data link lacks `service` | Aggregation query dropped label | Retain label in query/field context |
| Clicking duration opens wrong trace | Used duration cell's raw value | Pull row `trace_id` |
| Trace ID has corrupted digits | Converted String → Number | Keep original String |
| Logs open seven hours shifted | Used display datetime lacking timezone | Use epoch/ISO with offset |
| Route truncated at `&` in URL | Missing encoding | Encode value, inspect final URL |
| Unexpected repeated `%25` in URL | Double encoding | Check formatting/encoding pipeline |
| Destination query No data despite valid URL | Filtered with wrong scale/scope | Check contract and destination query |
| Link fails to open when Stat lacks value | No point/value context | Check null/No data and visualization |
| Field loses link after transform | Field rename/filter/override | Inspect final frame/field config |
| Text value changes after editing Decimals | Link depends on presentation | Use raw for numeric lookups |
| SQL/API expects String `"503"` while link sends Number differently | Type mismatch | Check backend parser, normalize |
| Tempo URL returns 403 | Permissions/tenant | Do not treat as missing trace; resolve permissions |
| Query inspector errors | Source provides invalid data | Fix query/source before evaluating link |

---

## 33. Practice A — 0–1 Percent and Numeric Contract URL

**Goal:** Detect the difference between raw ratio and formatted percentage.

**Setup:** Panel has Number `0.038`, Unit Percent (0.0–1.0), Decimals 1.

**Execution:**

1. Record the raw Number from Inspect Data.
2. Record the displayed text on the panel.
3. Create a Data link to an authorized test/destination page using `${__value.raw}`.
4. Create a second link using `${__value.text}`.
5. Click the exact same datapoint; record actual URLs of both links.
6. Change Decimals from 1 to 0; repeat.
7. Change display Unit; record impact on text and raw.
8. Test the `0.0000472` case.
9. Pick the link suitable for an API expecting **0–1 fraction**.

**Pass criteria:** Distinguish numeric values from text without relying on visuals; explain why text rounding can break filters.

---

## 34. Practice B — Value Mapping Code and Label

**Goal:** Use raw codes for technical APIs and text for descriptions.

**Setup:** Numeric `health_code` field with mappings `0 Healthy`, `1 Degraded`, `2 Critical`.

**Execution:**

1. Verify raw = `2`, display = `Critical`.
2. Create Data link A passing the raw code.
3. Create Data link B passing text.
4. Compare the URLs of A and B.
5. Change mapping `Critical` to `Severe`.
6. Observe how A and B change.
7. Explain why slugs/runbooks should not rely on translatable labels.

**Pass criteria:** Code-based links remain stable when editors change labels; text-based links are used only when the contract requires exact text.

---

## 35. Practice C — Bytes and Duration

**Goal:** Prevent Units from distorting technical data.

**Setup:** Two fields:

```text
memory_bytes = 1048576
latency_seconds = 0.42
```

**Execution:**

1. Set Units to IEC bytes and seconds.
2. Confirm displays can be `1 MiB` and `420 ms`.
3. Create Data links passing raw values.
4. Write the API contract for `used_bytes` and `latency_ms`.
5. Identify which field already has raw matching its contract.
6. Normalize latency to ms via a verified query/transformation.
7. Test `1 MiB` vs `1 MB`.
8. Confirm no unit-suffixed text is used as a numeric value.

**Pass criteria:** Know how to convert scale explicitly without confusing Unit formatting with data conversion.

---

## 36. Practice D — Data Point and `service=All`

**Goal:** Pass the exact series identity.

**Setup:** `error_ratio` Time series across two services, dashboard variable `service=All`.

**Execution:**

1. Click a point belonging to `payment-api`.
2. Inspect `${service}` and `${__field.labels.service}` in supported link context.
3. Inspect `${__value.raw}` of the point.
4. Pass the series's service to the detail dashboard.
5. Pass point time or current range per goal.
6. Switch `service` from `All` to multi-select, then single-select.
7. Confirm the link always opens the clicked service.

**Pass criteria:** Never let an `All` selection imply the clicked point belongs to all services.

---

## 37. Practice E — Log Row to Trace

**Goal:** Avoid confusing a cell's raw value with a trace ID.

**Setup:** Loki Table with `service, message, duration_ms, trace_id`.

**Execution:**

1. Verify the trace ID in the raw log.
2. Click the `duration_ms` cell.
3. Observe `__value.raw` is duration, not ID.
4. Configure the Data link to capture `${__data.fields["trace_id"]}` when supported.
5. Keep the trace ID String intact.
6. Open Tempo and check time range/tenant/permissions.
7. Test a row missing `trace_id`.
8. Test a trace ID with leading zeros.

**Pass criteria:** Data link sends the row's exact trace ID without corrupting the ID during formatting/conversion.

---

## 38. Practice F — Timestamp and Timezone

**Goal:** Pass the exact instant instead of displayed clock time.

**Setup:** Event timestamp `2026-12-08T03:10:05Z`; dashboard timezone `Asia/Ho_Chi_Minh`.

**Execution:**

1. Confirm UI can display `10:10:05` Vietnam time.
2. Check point time/row timestamp in link context.
3. Create a link passing the exact timestamp per destination contract (epoch ms or ISO with offset).
4. Switch dashboard timezone to UTC.
5. Confirm the technical link still represents the exact same instant when handled properly.
6. Test a timezone-less string and explain why it is unreliable.
7. Cross-check the event in Loki/Tempo if available.

**Pass criteria:** Distinguish instant from clock-time presentation; avoid shifting logs/traces by seven hours.

---

## 39. Self-Check Questions

### Question 1 — Raw and text

A Time series has raw error ratio `0.038`, Unit Percent (0.0–1.0), display `3.8%`.

**Ask:** If the API expects a 0–1 fraction, which form should be taken?

### Question 2 — Different percentage scale

Another API expects numeric percent `3.8`, without `%`.

**Ask:** Should `${__value.text}` be passed directly? What must be done?

### Question 3 — Decimal rounding

Raw value is `0.0000472`, yet the panel rounds display to `0.00%`.

**Ask:** When filtering by threshold, is raw or text more suitable?

### Question 4 — Value mapping

Raw health code is `2`; panel displays `Critical`.

**Ask:** If the destination dashboard filters by code `2`, what should be used?

### Question 5 — Runbook text

Runbook URL uses slug `critical`. UI changes label `Critical` to `Severe`.

**Ask:** Why should text mappings not be used as slugs?

### Question 6 — Threshold

A ratio field `0.062` is colored red for exceeding a threshold.

**Ask:** Does red color turn the raw value into the String `critical`?

### Question 7 — Seconds and milliseconds

Prometheus returns `p95=0.42` seconds, panel displays `420 ms`.

**Ask:** What number does an API accepting `latency_ms` need? Is raw directly correct yet?

### Question 8 — Bytes

Source has `memory_bytes=1048576`, panel displays `1 MiB`.

**Ask:** Does API `used_bytes` need raw or text?

### Question 9 — Datapoint and dashboard variable

Dashboard `service=All`, user clicks `payment-api`.

**Ask:** Choose `${service}` or `${__field.labels.service}` to drill down to a single service, if the field label still exists?

### Question 10 — Label dropped by aggregation

Query uses `sum(...)` without `by(service)`.

**Ask:** Can the Data link reliably capture `${__field.labels.service}`?

### Question 11 — Trace ID

User clicks `duration_ms=420` in a log Table and wants to open Tempo.

**Ask:** Why is `${__value.raw}` insufficient? Which field should be taken?

### Question 12 — ID and Number

Hex trace ID has leading zeros.

**Ask:** Should it be Converted to Number for URL passing?

### Question 13 — Time and value

A datapoint has raw error ratio `0.038` at `03:10:05Z`.

**Ask:** How do `${__value.raw}` and `${__value.time}` differ?

### Question 14 — From/to

Want to open a logs dashboard covering the same 30 minutes currently viewed.

**Ask:** Is passing only `${__value.time}` guaranteed to be enough?

### Question 15 — Encoding

Route is `/checkout?channel=web&region=VN`.

**Ask:** Even after taking the right raw route, what else must be done before assembling the URL?

### Question 16 — Different placeholders

Do `${__value.raw}` and `${service:raw}` mean the same thing?

### Question 17 — Reduce

Stat displays Max error ratio = `6.2%` from 300 samples.

**Ask:** Is the Stat's raw value the entire 300-sample series or guaranteed to carry the Max timestamp?

### Question 18 — Null mapping

Panel displays `Unknown` due to a null mapping.

**Ask:** Can we conclude the datasource stores the String `"Unknown"`?

### Question 19 — Query error

Destination dashboard returns 403 after clicking Data link.

**Ask:** Can we conclude the raw value was wrong or the trace does not exist?

### Question 20 — Provisioning

After updating a panel, Unit changed from Percent (0.0–1.0) to Percent (0–100) while the query still returns `0.038`.

**Ask:** What happens to displayed text and text-based links? What about raw-based links?

### Question 21 — Numeric

A String field `"503"` is displayed as an HTTP code.

**Ask:** Is `${__value.numeric}` always reliable for sending `503`?

### Question 22 — Two links

You need link A to filter code `2` and link B to include the word `Critical` in an incident description.

**Ask:** Should both use the exact same representation?

### Question 23 — Unit and parameter name

Link passes `latency=0.42` without a unit.

**Ask:** Why is this risky? How should parameters/contracts be named?

### Question 24 — Timezone

Same timestamp displayed as `03:10 UTC` and `10:10 UTC+07`.

**Ask:** Are these two events or one instant? What should a technical link pass?

### Question 25 — Dashboard All

A point from `payment-api` has error ratio `0.062`, yet the URL has `var-service=All` and `ratio=0.062`.

**Ask:** Is the link right yet? What needs fixing?

### Question 26 — Table missing field

After a transformation, the `trace_id` column is dropped from output.

**Ask:** Will a Data link using `${__data.fields["trace_id"]}` reliably keep working?

### Question 27 — Numeric text

Raw duration String `"420 ms"` and API expects Number milliseconds.

**Ask:** Does merely switching the placeholder from text to numeric solve the problem?

### Question 28 — Privacy

A log row contains customer email and API token. The designer plans to put `__all_variables` and raw log lines in a URL to an external system.

**Ask:** What are the risks and how should it be handled?

### Question 29 — Empty result

A query returns No data; the panel has no points to click.

**Ask:** Can you default to generating `${__value.raw}=0`?

### Question 30 — Regression

After changing Field overrides and value mappings, the Data link still opens, yet the destination dashboard filters wrongly.

**Ask:** Which layers must be tested?

---

## 40. Reference Answers

1. Use the **appropriate raw/numeric value**, sending `0.038` per the fraction contract.
2. Do not pass a string with `%`. Normalize numeric `0.038 × 100 = 3.8` in an appropriate query/transform/backend and verify the URL.
3. **Raw/numeric** to avoid precision loss from Decimals and Unit.
4. Use raw code `2` or the corresponding technical code field.
5. Labels can be translated/renamed; slugs should be stable tokens like `critical` defined by contract.
6. **No.** Thresholds mainly control presentation; raw remains `0.062`.
7. Needs **420 ms**; raw `0.42 seconds` is wrong if passed into `latency_ms`. Convert scale verifiably.
8. **Raw `1048576` bytes**; text `1 MiB` is unsuitable for numeric bytes.
9. Use `${__field.labels.service}` in an appropriate Data link context, because `${service}` holds `All`.
10. No. The `service` label may no longer exist after aggregation; preserve `by(service)` or use another identifier source.
11. Raw of the duration cell is **420**. Take `trace_id` from an appropriate row field, e.g., `${__data.fields["trace_id"]}` when supported.
12. No. Keep String to preserve leading zeros, hex, and precision.
13. `__value.raw` is the **Y value**; `__value.time` is the **point's timestamp** when available.
14. Not guaranteed. Keep dashboard time range via supported link editor options or `${__url_time_range}`/`from`-`to`.
15. URL-encode the value; inspect `?`, `&`, `=`, `%`, and the final URL.
16. No. The first is the raw datapoint/cell; the second is the `:raw` format option of dashboard variable `service`.
17. No. A Stat's raw value is the calculation output, e.g., `0.062`; it does not automatically retain all samples or the Max timestamp.
18. No. `Unknown` may only be a presentation mapping for `null`; inspect the raw field and query response.
19. No. `403` usually relates to permissions/tenant/source; check permissions before concluding data does not exist.
20. Display text may change from **3.8%** to **0.038%**; text-dependent links may change, while raw may remain `0.038` if query/transforms did not change.
21. Not by default. Check String/Number parsing and actual link interpolation; pass raw string `"503"` if the API expects a string code.
22. No. Link A needs the technical code; Link B needs the defined text/label.
23. `0.42` could mean seconds or ms. Use `latency_seconds` or `latency_ms` and verify type/scale explicitly.
24. One instant. Pass epoch with explicit unit or ISO 8601 with offset/timezone per contract.
25. Not yet right regarding service identity. Keep raw ratio if contract matches, fix `var-service` to capture **`payment-api` from the series**.
26. No. Transforms can remove fields needed by Data links; verify the output frame/link context.
27. Not necessarily. Strings with unit suffixes must be parsed/normalized into Numbers first, then pull the right numeric field.
28. Risk of data exposure via URLs, browser history, proxy logs, and external systems. Never pass secrets/PII; send only minimal permitted fields per policy.
29. No. No data differs from numeric `0`. With no datapoint, never invent a raw value.
30. Compare raw source/query, transformation output, Unit/Decimals/Value mappings, link placeholders, URL encoding, service/row/time context, and destination dashboard contract/query.

---

## 41. Pre-Publish Checklist for Data Links

- [ ] Distinguished **Data link, Panel link, Dashboard link** and their corresponding contexts.
- [ ] Know the clicked field's **type, raw value, and unit**.
- [ ] Know which **Unit, Decimals, mappings, and overrides** shaped the displayed text.
- [ ] Confirmed whether the **destination wants raw, numeric, text, or timestamp**.
- [ ] Avoided using text containing `%`/`ms`/`MiB` as a Number unless supported by the API.
- [ ] When using raw Numbers, confirmed **0–1 fraction vs 0–100 percent**.
- [ ] Did not convert duration seconds to milliseconds solely through a formatter.
- [ ] Did not use a Value mapping label as a technical status code if the destination expects a code.
- [ ] Did not use translatable labels as URL slugs when stable identity is required.
- [ ] Verified raw values after Transformations; did not assume equality with exporter raw.
- [ ] For Stat Reduce, recognized raw is the **calculation output**, not the entire series.
- [ ] For Time series, distinguished **point time and Y value**.
- [ ] Passed the right **dashboard range** or point time per goal.
- [ ] When variable=`All`/multi, single-series links pull the clicked series's **field label**.
- [ ] For Tables, links pull the **exact row field** when `trace_id`/`status`/`route` is needed.
- [ ] Kept Trace ID/request ID as an intact String without rounding/truncation.
- [ ] Checked URL encoding for `&`, `?`, `#`, Unicode, and spaces.
- [ ] Avoided double-encoding or unintentionally passing duplicate `var-name` params.
- [ ] Destination dashboard has **exact variable names** and type/unit contract.
- [ ] Tested raw `0`, `null`, `NaN`/`Inf`, No data, and query error cases.
- [ ] Checked Query inspector and Inspect Data when link results are wrong.
- [ ] Tested links with real data in Explore/Loki/Tempo if applicable.
- [ ] Passed no secrets/PII or sensitive global variables to external URLs.
- [ ] Verified user permissions and destination tenant/datasource access.
- [ ] Regression-tested links after changing Unit/Decimals/mappings/aliases.
- [ ] When provisioning, exported JSON from the actual Grafana version and verified on staging.
- [ ] Link title clearly states “view metric”, “open logs”, or “open trace”.

---

## 42. Summary and Further Reading

The core point of **“Distinguishing Raw Values from Formatted Values”** is not memorizing a few placeholders. It is recognizing that **human-facing UI** and **machine-processable values** can be two different representations of the same data.

- **`${__value.raw}`:** Selects the raw value of the point/cell, suitable when the destination needs original data **from the field referenced by the link**, prior to final formatting.
- **`${__value.text}`:** Uses text representation when the destination is human readers or explicitly accepts display labels; watch out for Unit, Decimals, and Value mappings.
- **`${__value.numeric}`:** Uses numeric form when supported by data and context; **does not automatically convert units/scales**.
- **`${__value.time}`:** Uses the timestamp tied to the data point, distinct from Y value and current dashboard time range.
- **Field/row/dashboard variables:** Pass identities and filters like `service`, `route`, `environment`, and `trace_id`; they cannot be replaced by the clicked point's numeric value.

A Data link is only right when **the transmitted value and semantics match the destination's contract**, even if the panel displays a different format. Trace the path **source query → transformations → raw field → formatted display → placeholder → real URL → destination query**, especially after modifying Units/Value mappings or upgrading dashboards.

Official documentation to reference by Grafana version and related tools:

- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Data link variables](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/#data-variables)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Variable syntax](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/)
- [Grafana — Manage dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
