# Converting String, Number, and Time Types

## Lesson Objectives

A log table in Grafana displays request duration as `"420.5"`, timestamp as `"2026-12-08T03:10:05Z"`, and HTTP code as `"503"`. Although they look like numbers and a timestamp, all three may be **strings**. When users try to average latency, sort chronologically, or plot a Time series, Grafana may fail to apply those operations as expected because **the field types do not match**.

The **Convert field type** transformation converts a field's data type into an appropriate target type, particularly among **String, Number, and Time**. However, type conversion is a technical operation that can lose information or create nulls when input data is invalid. Mistaking **epoch seconds for epoch milliseconds** places samples at the wrong timestamp; mistaking **seconds for milliseconds** skews p95 latency by 1,000× even though the field is a valid Number.

This lesson belongs to the **Data Transformations** chapter in the `OBSERVABILITY_VISUALIZATION_GRAFANA` module on designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Distinguish **data type**, **value**, **measurement unit**, **display name**, and **data presence state** of a field.
2. Determine when to use **Convert field type** vs. converting types in the **query/source**.
3. Convert **numeric strings → Number** for proper sorting, calculations, charting, and thresholds.
4. Convert **time strings or epochs → Time**, handling date formats and timezones.
5. Understand the limitations of **Number → String** and **Time → String**, especially when downstream transformations require numeric or timestamp fields.
6. Order pipelines sensibly: **Extract fields → Convert field type → Filter/Join/Calculate/Sort → Visualization**.
7. Check parse errors, null/NaN, timezones, numeric precision, and the difference between value `0` and missing data.
8. Practice with Prometheus, Loki, Tempo, and PostgreSQL data, verifying via **Explore, Inspect → Data, and Query inspector**.

> **Principle:** **Right type does not mean right semantics.** A value `420` could be milliseconds, bytes, or a request count; Convert field type only determines how Grafana treats it as a number, not what physical unit it represents.

---

## 1. Understand the Three Core Types Before Converting

### 1.1. String — Character Text

A **String** field holds text such as:

```text
"420.5"
"503"
"2026-12-08T03:10:05Z"
"checkout-api"
"/api/v2/orders/{id}"
```

Here, `"420.5"` **looks like a number** and the ISO 8601 string **looks like a timestamp**, yet neither is guaranteed to be recognized by Grafana as Number or Time. Depending on the data source and plugin, fields may be parsed into the right type initially; never assume every JSON numeric value arrives as a string.

A string may also contain unit suffixes, locale formatting, or business codes:

```text
"420 ms"
"1,234.50"
"1.234,50"
"ERROR"
"00123"
```

Not every numeric-looking string should become a Number. For instance, `"00123"` might be an **account code or ID** needing leading zeros; converting to Number strips the `00123` representation.

### 1.2. Number — Numeric Values Usable in Arithmetic

A **Number** field is appropriate for:

- Durations normalized to numeric form, e.g., `420.5` milliseconds.
- `error_ratio = 0.038`.
- `request_rate = 84.7` requests/s.
- `memory_bytes = 1048576`.
- `queue_depth = 0`.
- Numeric status codes if numeric **Value mappings** are required.

Numbers support arithmetic and numeric visualizations, yet distinguish:

- **Measured floats:** `0.038` is a fraction.
- **Counts:** `42` is events.
- **Categorical codes:** `503` is an HTTP status code.
- **Epoch timestamps:** `179...` is a number representing an instant when defined by schema.

Once a field is Number, choosing **Unit = percent/seconds/bytes** only formats how it is read; it does not turn the Number into a different physical quantity.

### 1.3. Time — An Instant on the Time Axis

A **Time** field represents a point in time, typically used by Grafana for the X-axis of Time series, time boundaries, and timestamp-based operations.

Example representing the same instant:

```text
2026-12-08T03:10:05Z
2026-12-08T10:10:05+07:00
```

These two ISO 8601 strings denote **the exact same instant**: 03:10:05 UTC and 10:10:05 in UTC+07. Once parsed properly, Grafana can render them according to the dashboard timezone without treating them as two events seven hours apart.

**Time is not Duration.** `request_duration_ms = 420` is an elapsed duration; `occurred_at = 2026-12-08T03:10:05Z` is an instant. Converting duration into Time to plot on a time axis breaks the data's meaning.

### 1.4. Distinguishing Field Type, Format, Unit, and Content

| Property | Example | Effect |
|---|---|---|
| **Field type** | String / Number / Time | Governs the data type Grafana uses for processing |
| **Raw value** | `"420.5"` | Content returned by source or query |
| **Parsed value** | `420.5` | Output of converting String → Number |
| **Unit** | milliseconds | How the measurement is formatted/interpreted |
| **Decimals** | 1 | Displayed decimal digits; does not alter measurement meaning |
| **Display name** | `HTTP request duration` | Human-readable label |
| **Value mapping** | `503 → Server error` | Maps code display text; does not necessarily change type |
| **No value** | `—` | Text shown when value is missing in supported contexts |

**Do not use Unit as a substitute for Convert field type**, or vice versa. If a field is String `"420.5"`, setting Unit milliseconds will not make numeric calculations work. If a field is already Number `420.5` seconds, converting to Number again does not turn it into milliseconds.

---

## 2. Data Frames: Why Does Grafana Care About Field Types?

Grafana organizes results from data sources into **data frames**, where each field has a type and value array. A tabular frame might look like:

| Time (initially String) | service (String) | duration_ms (initially String) | status (String) |
| --- | --- | --- | --- |
| `2026-12-08T03:10:05Z` | checkout-api | `"420.5"` | `"503"` |
| `2026-12-08T03:10:06Z` | checkout-api | `"73.2"` | `"200"` |
| `2026-12-08T03:10:07Z` | payment-api | `"815.0"` | `"504"` |

To plot latency in a Time series, the visualization needs a **valid Time field** and a **valid Numeric field**; after conversion:

| Time (Time) | service (String) | duration_ms (Number) | status (String) |
| --- | --- | ---: | --- |
| 2026-12-08 03:10:05 UTC | checkout-api | 420.5 | `"503"` |
| 2026-12-08 03:10:06 UTC | checkout-api | 73.2 | `"200"` |
| 2026-12-08 03:10:07 UTC | payment-api | 815.0 | `"504"` |

Note:

- `status` remains **String**; there is no need to cast it to Number if used purely as a label/category.
- `service` remains String as the identifying dimension.
- `duration_ms` is now Number, enabling Mean/Max, numeric sorting, and value-axis plotting.
- `Time` is now Time, usable as the time axis.
- Type conversion **does not automatically group by service**, create separate series, or calculate p95. Those require separate logic.

### 2.1. A Field Named "Time" Is Not Guaranteed to Have Type Time

Column names like `Time`, `timestamp`, `created_at`, or `date` are merely metadata/aliases. If values are returned as strings or unparsed numbers, visualizations may still fail to recognize an X-axis.

Likewise, the name `latency_ms` does not prove a field is numeric: it could be `"420ms"`, `"420"`, or Number `420`. Always inspect the **actual field type**.

### 2.2. Converting Field Type Is Not Reshaping a Data Frame

Frequently confused operations:

- **Convert field type:** Changes a field's type.
- **Extract fields:** Parses fields out of JSON/text strings.
- **Labels to fields:** Converts series labels into columns.
- **Series to rows / Rows to fields:** Reshapes tables/series.
- **Organize fields:** Reorders/renames/hides columns.
- **Group by / Reduce:** Aggregates, not just type-casting.
- **Join by field:** Combines frames by key; does not coerce types arbitrarily.

Having `duration_ms` inside a JSON log line does not mean Convert field type can select it directly. First run **Extract fields** or use an appropriate query format so `duration_ms` becomes a top-level field.

---

## 3. When Is Convert Field Type Needed?

### Useful When

1. An SQL/plugin query returns `duration_ms` as String while all valid values are numeric text.
2. A Loki JSON log has `"duration_ms": "420.5"` and users want arithmetic or time-series plotting.
3. A CSV/API-compatible source returns ISO 8601 timestamps as strings needing placement on the Time axis.
4. A field holds a well-defined epoch timestamp that Grafana has not yet recognized as Time.
5. You need numeric transformations such as **Sort by number, Add field from calculation, or Reduce** after parsing.
6. You want date/time formatting in the panel instead of raw unparsed timestamp text.

### Unnecessary or Undesirable When

- Prometheus returns standard time series with **Time + Number**; re-converting is redundant or error-prone.
- `"00123"` is an ID that must keep leading zeros.
- `"500"` is a status code meant for text mapping without numeric math.
- `"420 ms"` is unnormalized; direct casting may fail or misparse.
- The field is a duration rather than an instant; do not convert it to Time.
- The query errors out or returns no fields; Convert cannot create missing source data.
- The real problem lies in **Unit**, **display timezone**, **query filter**, **field override**, or **transformation order**, not field type.

### Ownership Layer Decision Table

| Context | Preferred Approach |
| --- | --- |
| SQL source supports clean `CAST`/`TRY_CAST`, reused across dashboards | Normalize in query/view/schema |
| Loki needs numeric metrics from log values | Use LogQL extraction/`unwrap` or an appropriate metrics pipeline |
| A plugin returns a string frame while one panel needs numeric | Convert field type in Grafana |
| Source timestamps lack timezone | Fix schema/producer or query to supply explicit timezone |
| Multiple dashboards share the same contract | Standardize upstream/recording view; avoid duplicating transformations |
| Only need to relabel "503 → Server error" | Value mappings; conversion not strictly needed |
| Only want to display 0.42 s as 420 ms | Unit seconds or proper `×1000` conversion, not just type conversion |

---

## 4. Using Convert Field Type in the UI

Grafana's UI can vary by version, plugin, and visualization; the steps below describe the core workflow:

1. Open the dashboard and click **Edit panel** on the target panel.
2. Run the query and preview results; if the query is empty, fix the query first.
3. Open the **Transformations** tab/section.
4. Click **Add transformation** and locate **Convert field type** (exact label may vary by version).
5. Choose the **Field** to convert.
6. Choose the **Destination type**: e.g., String, Number/Numeric, or Time; some versions also support Boolean/Enum.
7. When converting to **Time** from non-standard string formats, configure **Date format / Input format** if provided by the UI.
8. Inspect the preview immediately after the transformation. Check whether values parsed cleanly or became null/invalid.
9. If other transformations exist, verify **order**: Extract fields must precede Convert for values inside JSON strings.
10. Check the visualization (Time series/Stat/Table/State timeline) and **Standard options Unit/Decimals/Display name**.
11. Open **Inspect → Data**; if your version allows toggling before/after transformations, compare both.
12. Open **Query inspector** or **Explore** to confirm the raw response from the data source remains consistent.
13. Save the dashboard and re-test against staging/production data, nulls, invalid strings, and other time ranges.

### 4.1. Three Questions Before Applying

- **What is the source value's current type?** Number, String, Time, Boolean?
- **What type does the target need?** For math, for the Time axis, or for labeling?
- **Is the format unambiguous for parsing?** E.g., numbers with commas, timestamps lacking offsets, IDs with leading zeros?

If you cannot answer these, hold off on bulk conversion.

### 4.2. Never Skip the Preview

After converting `duration_ms` to Number:

- Did all rows parse?
- Did `"0"` become numeric 0?
- Were `""`, `"-"`, and `"N/A"` turned into 0, null, NaN, or errors?
- Did numeric values preserve negative signs and decimals?
- Are downstream steps actually consuming the converted numeric field?

Do not infer parser behavior from a couple of short samples; **test on real data** in your deployed version.

---

## 5. Converting String → Number

### 5.1. Basic Case

Source returns:

```text
duration_ms
"420.5"
"73.2"
"815.0"
```

After selecting **Convert field type → Number/Numeric**, expected output:

```text
duration_ms
420.5
73.2
815.0
```

The field can now be used for:

- Numeric **Sort by**.
- **Reduce** with Mean, Max, Min, Last...
- **Add field from calculation** where mathematically valid.
- Time series, Bar chart, Stat, numeric Table cells.
- Numeric thresholds.

### 5.2. String Sorting vs. Numeric Sorting

Suppose data contains:

| Raw Text | Sorted as String (Ascending) | Sorted as Number (Ascending) |
| --- | --- | --- |
| `"10"` | `"10"` precedes `"2"` | 10 follows 2 |
| `"2"` | `"2"` may follow `"10"` | 2 precedes 10 |
| `"100"` | `"100"` sits near `"10"` | 100 is largest |

If a Table displays Top N by latency, **sorting while still String produces wrong rankings**. Convert to Number first, then sort.

### 5.3. Strings Containing More Than Digits

| String Value | Directly Convertible to Number? | Approach |
| --- | --- | --- |
| `"420.5"` | Usually yes | Convert and verify preview |
| `" 420.5 "` | Depends on parser and whitespace | Trim/normalize upstream if needed |
| `"-17.25"` | Usually yes | Preserve negative sign |
| `"0"` | Usually yes | Keep as numeric 0, not missing |
| `""` | Do not assume | Handle empty as null per contract |
| `"N/A"` | Not a number | Preserve error/status metadata or exclude explicitly |
| `"420 ms"` | Not pure numeric text | Strip/split unit from number first |
| `"1,234.56"` | Depends on parser/locale | Standardize thousands and decimal separators |
| `"1.234,56"` | Locale-dependent | Standardize per contract; avoid guessing |
| `"NaN"` | Not a valid measurement | Handle separately; never turn into 0 |
| `"00123"` | Becomes 123, losing leading zeros | Keep String if an ID |
| `"503"` | Becomes 503 | Convert only if numeric math/range mapping is required |

Specify **one verifiable input number format**. Whether Grafana's field converter trims whitespace or parses thousands commas must be tested on your version. Never rely on parsers guessing between locales where `,` and `.` swap meanings.

### 5.4. Distinguishing Value and Unit

A log records:

```json
{"duration": "420.5ms"}
```

To display milliseconds:

1. Separate the number `420.5` from the `ms` suffix in an appropriate query/pipeline/Extract fields step.
2. Convert the pure numeric field to **Number**.
3. Set **Unit = milliseconds**.
4. Set Display name = `Request duration`.
5. Test with logs carrying other suffixes, such as `"0.5s"`.

**Danger:** If data mixes `"500ms"` and `"2s"`, stripping letters and parsing gives 500 and 2—two incompatible units. **Normalize to a single unit** (all milliseconds or all seconds) before computing Mean or Max.

### 5.5. Booleans and Enums Are Not Continuous Measurements

For a `state_code` field returning String `"0"`, `"1"`, `"2"`:

- You may convert to Number for numeric **Value mappings** 0/1/2 if required by the data contract.
- Do not compute **Mean(state_code)** and call it an average state, since 1.5 may be an invalid code.
- You can keep String and apply Value mappings on string values if suitable.
- For True/False, some versions support casting to Boolean directly; never assume `"false"` maps to numeric 0 in every parser.

If the goal is **counting objects per state**, use an explicit aggregation/grouping; Convert does not count.

### 5.6. Large Numbers and Precision Limits

Identifiers such as trace IDs, snowflake IDs, or account IDs can exceed the exact integer range of JavaScript Numbers (IEEE-754 double precision, max safe integer `2^53 - 1`). Converting a very long numeric ID to Number **can alter its trailing digits**.

**Never convert trace IDs or long business IDs to Number** just to sort or shorten them; keep them as String. The same applies to strings with leading zeros. In observability, trace IDs must match exactly—losing a single digit breaks Tempo links.

---

## 6. Converting Number → String

### 6.1. When Is It Useful?

Converting Number to String can help when:

- A field is actually a **categorical code** needing text display or supported string concatenation.
- A table needs to prevent accidental numeric aggregations on an ID code.
- You need a category label derived from a defined numeric code.
- A plugin or data link requires text input for a small, clean field.

For example, numeric `HTTP status code = 503` can be displayed via mapping as `"5xx Server Error"` **without forcing a String conversion**. Convert only with a clear reason.

### 6.2. What Can Be Lost

If you convert `duration_ms=420.5` to String:

- Sorting becomes lexicographical instead of numeric.
- Reduce Mean/Max or arithmetic may no longer apply.
- Time series may stop plotting the field on a numeric Y-axis.
- Numeric thresholds may no longer evaluate as expected.
- Formatted strings like `"420.5"` carry no unit metadata.
- Once a Number is rounded prior to conversion, casting to String cannot restore precision.

If the goal is simply displaying `420.5 ms`, **keep Number and set Unit milliseconds**.

### 6.3. Never Convert IDs to Number and Back to String

Example identifier `"0000000123"`:

```text
String "0000000123"
       ↓ Convert Number
Number 123
       ↓ Convert String
String "123"
```

Leading zeros are gone and cannot be recovered from `123` without an external width schema.

A long hex trace ID such as `4bf92f3577b34da6a3ce929d0e0e4736` is not a base-10 number and **must remain String**.

---

## 7. Converting String → Time

### 7.1. Prefer Timestamps with Explicit Timezones

The easiest inputs to verify are ISO 8601/RFC 3339 strings with explicit offsets:

```text
2026-12-08T03:10:05Z
2026-12-08T10:10:05+07:00
2026-12-08T04:10:05+01:00
```

All three represent **the exact same instant**, given accurate offsets: 03:10:05Z.

When converting field type → **Time**:

1. Select the field holding the timestamp string.
2. Select destination **Time**.
3. If the UI requests/allows an input format, declare the exact format.
4. Check the preview to verify hours, minutes, seconds, and timezone parsed accurately.
5. Confirm the dashboard time range covers the parsed instant.
6. Compare the timestamp in Inspect/Explore against the original event time.

### 7.2. Strings Without Timezones Are a Major Hazard

Example:

```text
2026-12-08 10:10:05
```

This string **does not specify a timezone**. It could mean UTC, Asia/Ho_Chi_Minh, the database server's timezone, or the log emitter's local timezone.

If parsed as UTC when the producer logged in UTC+07, events shift by **seven hours**, misaligning charts from logs/traces and making on-call responders believe a deployment happened before or after an incident when it did not.

The best fix is having the **producer or query emit timestamps with explicit timezones**, e.g., `2026-12-08T03:10:05Z` or `2026-12-08T10:10:05+07:00`. Never use Display name/Unit to patch a timestamp that lost timezone context.

### 7.3. Custom Date Formats

Some sources return:

```text
08/12/2026 10:10:05
2026/12/08 10:10:05
2026-12-08 10:10:05.123
```

Some Grafana versions let you specify **Date format/Input format** when casting to Time. Format tokens must match **your exact Grafana version and UI**—never assume a Java/Python/Go format string works identically.

Safe verification:

- Test day vs. month order with an **unambiguous date**, such as `13/12/2026` vs. `12/13/2026`.
- Test fractional seconds, milliseconds, and timezone offsets.
- Check preview or Inspect Data after conversion.
- If formats are mixed, **standardize upstream** instead of forcing one parser across all variants.

### 7.4. String Sorting Can Scramble Chronology

Date strings formatted as `DD/MM/YYYY` do not sort chronologically as text:

```text
"02/01/2026"
"15/12/2025"
"24/06/2026"
```

Text sorting starting with the day groups by `02`, `15`, `24` rather than year/month. Convert to valid Time before chronological sorting.

Even with uniform-timezone ISO 8601 strings where text order *happens* to match chronology, do not skip conversion if the visualization requires a Time field.

---

## 8. Epoch Timestamps: Seconds or Milliseconds?

### 8.1. Two Common Units

An integer can represent Unix time elapsed since 1970-01-01T00:00:00Z.

- **Epoch seconds:** seconds since epoch.
- **Epoch milliseconds:** milliseconds since epoch.

Relationship:

```text
epoch_milliseconds = epoch_seconds × 1000
epoch_seconds = epoch_milliseconds ÷ 1000
```

Illustrative examples:

| Raw | Source Declared Unit | What to Do Before Reading as Time |
| --- | --- | --- |
| `1700000000` | Epoch **seconds** | Ensure parser expects seconds, or convert to ms |
| `1700000000000` | Epoch **milliseconds** | Ensure parser expects milliseconds |
| `1700000000000000` | Epoch **microseconds** | Divide by 1000 to yield milliseconds if pipeline expects ms |
| `1700000000000000000` | Epoch **nanoseconds** | Divide by 1,000,000, watching out for overflow/precision |

Numbers in this table only illustrate **scale**, not the incident timestamp in this lesson. Never guess units purely from digit count (10 vs. 13 digits); read the source schema.

### 8.2. Seconds-vs.-Milliseconds Mistakes

Suppose a query returns `timestamp_s = 1700000000`, yet Time conversion interprets it as milliseconds. The resulting instant lands near the start of the Unix epoch (1970) instead of 2023. The current dashboard time range will miss all points, causing **No data on the chart even though the source returned rows**.

Conversely, interpreting milliseconds as seconds pushes timestamps far into the future or outside valid bounds.

**Verification steps:**

1. Read the field schema: `created_at_s`, `created_at_ms`, `event_time_unix_nano`?
2. Confirm a sample raw value and the actual event time.
3. Apply the right multiplication/division in query or transformations when needed.
4. Convert to Time.
5. Compare the parsed timestamp against the expected ISO 8601 instant.
6. Open the dashboard with an **absolute time range** covering that instant.

### 8.3. Converting Epochs in SQL When Possible

In PostgreSQL:

```sql
SELECT
  event_id,
  to_timestamp(event_epoch_seconds) AS event_time,
  duration_ms
FROM request_events
WHERE event_epoch_seconds IS NOT NULL;
```

`to_timestamp(double precision)` expects epoch **seconds** in PostgreSQL and returns a timezone-aware timestamp. If stored in **milliseconds**, divide accordingly:

```sql
SELECT
  event_id,
  to_timestamp(event_epoch_ms / 1000.0) AS event_time,
  duration_ms
FROM request_events
WHERE event_epoch_ms IS NOT NULL;
```

When the database already returns a proper Time field via the data source plugin, Grafana may need no further conversion.

### 8.4. Nanosecond Values and Precision

With Unix nanoseconds, integers can exceed IEEE-754 Number precision. Converting a full nanosecond string to Number before dividing **risks corrupting trailing digits**. Standardize epoch precision in the **backend/SQL or a pipeline supporting exact 64-bit integers** and emit milliseconds or ISO timestamps instead of passing 19-digit time values through multiple Number steps unverified.

---

## 9. Time → String and Time → Number: When to Be Careful

### 9.1. Time → String

Sometimes a table needs a text timestamp column, such as displaying `2026-12-08 10:10:05`. However, converting the `Time` field to String before a Time series causes the chart to **lose its valid time field**.

Instead of turning Time into String:

- Keep the Time field for visualization time handling.
- Use dashboard/panel **timezone and date/time display options**.
- If a separate text column is truly needed, create a display column or format via supported query/transform features **without destroying the original Time field**.

### 9.2. Time → Number

Occasionally you need epoch milliseconds to compute sample age. However, not all plugins or Grafana versions convert Time → Number with identical epoch semantics.

A more reliable approach in Prometheus is computing freshness in PromQL:

```promql
time() - timestamp(up{job="checkout-api"})
```

The output is **seconds elapsed since the queried sample's timestamp** (for series still present at evaluation time). It does not measure ingestion latency across all backends and does not represent targets already dropped from lookback.

In SQL, compute epoch/age using database functions with proper timezones. Never extract substrings from formatted timestamp strings to compute elapsed differences.

### 9.3. Duration Is Not Time

A column `duration_ms = 420.5` is a **Number measuring elapsed time**. Choose Unit milliseconds; do not cast it to Time expecting it to display as `00:00:00.420`.

To display a duration as `00:00:00.420`, use an appropriate **duration** formatter or explicit calculation. An absolute timestamp and a duration are fundamentally different quantities even though both relate to seconds.

---

## 10. Transformation Order Determines the Outcome

For string-encoded JSON logs, a sensible pipeline is usually:

```mermaid
flowchart LR
  A["Raw log JSON String"] --> B["Extract fields<br/>time, service, duration_ms, status"]
  B --> C["Convert field type<br/>time → Time<br/>duration_ms → Number"]
  C --> D["Filter / Join / Calculate<br/>per goal"]
  D --> E["Organize / Rename fields"]
  E --> F["Visualization + Standard options"]
```

This is a **conceptual workflow**: exact transformation names and availability vary by version.

### 10.1. Extract First, Convert Afterward

Log:

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "duration_ms": "420.5",
  "status": "503"
}
```

If the data source returns only a `Line` field containing the entire JSON string, parse/extract first to materialize `timestamp`, `duration_ms`, `service`, and `status`. Convert field type cannot target a `duration_ms` field that does not yet exist.

### 10.2. Convert First, Calculate/Sort Afterward

Suppose you want `slow_request = duration_ms > 500` or average duration:

- While `duration_ms` is String, comparisons/calculations may fail or misbehave.
- After converting to Number, operations carry numeric semantics.
- If strings like `"N/A"` exist, define how nulls/invalids are handled before aggregating.

**Do not simply take Mean over successfully parsed rows and call it complete average latency.** If slow requests were logged as `"timeout"` instead of a number, dropping them introduces **selection bias**, artificially lowering Mean.

### 10.3. Joins Require Matching Key Types

Suppose SQL Query A returns `event_id` as String `"00123"` while Query B from another source returns `event_id` as Number `123`. Join by field may fail to match or join with mismatched identities.

To join cleanly:

1. Confirm keys share the same **type and definition**.
2. For IDs, prefer keeping them consistently as Strings without stripping leading zeros.
3. Check uniqueness and cardinality; multiple rows per key can duplicate rows.
4. Verify timestamps share timezone and resolution when joining on time.
5. Check for null keys.
6. Compare row counts before and after Join, not just final appearance.

### 10.4. Renaming Can Cause Convert to Miss the Target Field

If `Organize fields` or `Rename by regex` changes `duration_ms` to `Duration` before Convert, a converter targeting the old name may stop working. You should:

- Know exact field names **at the step where the transformation executes**.
- Keep stable technical names until conversions complete.
- Apply friendly **Display names** at the end for cosmetic relabeling.
- Re-check whenever queries or data sources change schemas.

### 10.5. Where Should Filtering Happen?

To view only production, prefer filtering **directly inside PromQL/LogQL/SQL** to reduce transferred series/rows rather than querying everything and applying Filter data by values in Grafana.

Transformations suit presentation shaping or small datasets. **Never use client-side filters as authorization or security controls**; the backend must enforce access control.

---

## 11. Example 1 — Loki: Duration from JSON Logs to Number

### 11.1. Input Log

Suppose an application writes JSON logs like:

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "route": "/checkout",
  "duration_ms": "420.5",
  "http_status": "503",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Here `duration_ms` and `http_status` are **Strings** because they are quoted in JSON. `timestamp` is also a String. `trace_id` must stay a String.

### 11.2. Inspect Raw Logs in Explore

A LogQL selector:

```logql
{service="checkout-api"} | json
```

`| json` parses log content into extracted fields/labels depending on query mode; whether a Table receives separate columns depends on the data source plugin, query format, and transformations. **Never assume `| json` automatically turns every JSON key into a Number/Time column.**

### 11.3. Preparing the Table

In Grafana:

1. Open Explore and confirm logs contain `timestamp`, `duration_ms`, and `trace_id`.
2. Create a Table panel with the appropriate log fields/data.
3. If `Line` is still a JSON String, use **Extract fields** or a structured query mode.
4. Convert `duration_ms` from String to **Number**.
5. Convert `timestamp` to **Time** if the visualization needs that field's instant and the parser respects timezone.
6. Keep `service`, `route`, and `trace_id` as Strings.
7. Keep `http_status` as String if only displaying codes; convert to Number only if downstream numeric range mappings require it.
8. Set Unit `milliseconds` and Display name `Request duration`.
9. Open Inspect Data to confirm `420.5` retains its decimal precision after Convert.

### 11.4. Computing Average from Logs via LogQL When Appropriate

To run a metric query for average duration over a 5-minute window when `duration_ms` contains valid numeric text:

```logql
avg_over_time(
  {service="checkout-api"}
  | json
  | unwrap duration_ms
  | __error__="" [5m]
)
```

This illustrates a Loki LogQL metric query. `unwrap` extracts a numeric field/label into samples for aggregation. Filtering `__error__=""` excludes lines failing parsing/unwrapping where supported.

**Warnings:**

- Output remains in **milliseconds** if the source value is milliseconds.
- Logs may not cover every request due to sampling, rate limiting, drops, or error-only logging.
- Dropping unparseable lines can skew statistics; monitor parse error counts.
- `avg_over_time` is not equivalent to p95 latency from a Prometheus histogram.
- If the app mixes `"420ms"` and `"0.5s"` inside `duration_ms`, normalize units upstream first.

### 11.5. Linking to Tempo

`trace_id` stays String; when clicking an error row, a Table data link to Tempo reads the row's trace ID via context variables supported by the visualization. Converting trace IDs to Number corrupts identity and breaks trace lookups.

---

## 12. Example 2 — SQL: Have the Database Return Proper Types When Possible

### 12.1. Initial Source Table

Suppose PostgreSQL has table `request_events_raw`:

| Column | Database Type | Sample Value |
| --- | --- | --- |
| `event_time_text` | text | `2026-12-08T03:10:05Z` |
| `service` | text | `checkout-api` |
| `duration_ms_text` | text | `420.5` |
| `status_text` | text | `503` |
| `trace_id` | text | Long hex string |

In a dashboard Table, you can use Convert field type on text columns. However, when data feeds multiple dashboards and requires efficient filtering/sorting, **casting to the right types inside the query/view** is usually easier to maintain.

### 12.2. Casting Query When Inputs Are Clean

```sql
SELECT
  event_time_text::timestamptz AS "time",
  service,
  duration_ms_text::double precision AS duration_ms,
  status_text::integer AS status_code,
  trace_id
FROM request_events_raw
WHERE event_time_text IS NOT NULL
  AND duration_ms_text IS NOT NULL
ORDER BY "time";
```

Here:

- `::timestamptz` parses timezone-aware timestamps in PostgreSQL.
- `::double precision` parses numeric text.
- `::integer` parses status codes.
- `trace_id` stays text.

**Use this query only when inputs are guaranteed valid.** A single row with `duration_ms_text='timeout'` causes PostgreSQL to raise a cast error rather than silently returning null.

### 12.3. Dirty Data Requires Explicit Validation

Suppose data includes:

```text
duration_ms_text:
"420.5"
"73.2"
"N/A"
"timeout"
""
```

Never replace `N/A` with 0, as doing so artificially drags Mean down. Better options:

1. **Normalize during ingestion/ETL**: best if widely consumed.
2. **Validate format before casting** in SQL/view and track parse-error states.
3. In Grafana, Convert field type and inspect which values become null/invalid; handle them explicitly in calculations.
4. Add a panel/metric tracking **parse error rate** if it impacts observability quality.

In PostgreSQL, a simple numeric check for decimal-dot numbers with optional minus signs:

```sql
SELECT
  service,
  CASE
    WHEN btrim(duration_ms_text) ~ '^-?[0-9]+([.][0-9]+)?$'
    THEN btrim(duration_ms_text)::double precision
    ELSE NULL
  END AS duration_ms
FROM request_events_raw;
```

This pattern covers a **simple subset**, excluding scientific notation like `1e3`, leading plus signs, locale commas, or all PostgreSQL numeric formats. It merely illustrates **validate → cast**. In real systems, document the schema and monitor malformed rows instead of silently ignoring failures.

### 12.4. Querying by Dashboard Time Range

When an `occurred_at` column is already `timestamptz`, use:

```sql
SELECT
  $__time(occurred_at),
  service,
  duration_ms,
  status_code
FROM request_events
WHERE $__timeFilter(occurred_at)
ORDER BY occurred_at;
```

Depending on plugin/dialect, macros emit a Time field Grafana natively recognizes. Once the data source returns valid Time and Number fields, extra panel Convert steps are unnecessary.

### 12.5. SQL Strings vs. Data-Link Text

For a numeric `status_code` column holding `503`, the SQL query can return Number while the panel uses **Value mappings** to display "Server error." There is no need to CAST status to text solely for display labels. If multiple dashboards need 2xx/4xx/5xx buckets in queries, create a `status_class` column in SQL logic or proper metric labels.

---

## 13. Example 3 — Prometheus Already Returns Time + Number: Do Not Misconvert Labels

### 13.1. Typical Time Series Metrics

Query:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"checkout-api|payment-api"
  }[5m])
)
```

Prometheus range queries return **timestamps** and **numeric samples**; the standard Grafana data source already maps these into fields suited for Time series. You do not need Convert String → Number merely because a PromQL expression includes string labels.

### 13.2. Status Code in a Label Differs from the Numeric Sample

Suppose a series is:

```text
http_requests_total{service="checkout-api",status="503"} 8200
```

- `status="503"` is a **String label**.
- `8200` is the **Number counter**.
- Sample timestamps are converted into a Time field by the data source where appropriate.

Do not run Convert field type on numeric sample `8200` thinking you are converting the HTTP status code to Number. To group by status, query or transform labels accordingly.

### 13.3. Rate and Increase Differ in Units, Not Type

```promql
sum(rate(http_requests_total{service="checkout-api"}[5m]))
```

Unit is **requests/second**.

```promql
sum(increase(http_requests_total{service="checkout-api"}[5m]))
```

Unit is **requests increased over 5 minutes** (may be non-integer due to extrapolation). Both have type **Number**, yet **different meanings**.

Convert Number → Number does not turn `requests/s` into `requests`; use the appropriate function/expression.

### 13.4. Warning About Missing Samples

An empty query selector returns **no series**, which differs from a present series with value `0`. Convert cannot fabricate series for metrics never exported.

If a Grafana Stat panel uses Last (not null) on stale data, Convert also cannot restore freshness. Inspect the last timestamp and scrape/ingestion health.

---

## 14. Example 4 — Tempo: Span Timestamps, Duration, and Trace IDs

Tracing involves at least three data categories:

| Component | Appropriate Type | Example |
| --- | --- | --- |
| **Span start/end time** | Time or well-defined timestamp | ISO 8601, epoch nanos |
| **Span duration** | Number + duration unit | 0.42 seconds / 420 ms |
| **Trace/span ID** | String identifier | Long hex ID |

A trace displayed in Tempo/Explore does not automatically become a numeric Time series across all spans. When converting trace data into tables or metrics (via span metrics/metrics-generator/OTel pipeline), verify field types and units **after the data source returns them**.

### Common Mistakes

1. **Converting duration to Time:** `420 ms` is interpreted as an epoch timestamp.
2. **Converting trace ID to Number:** loses precision or causes parse errors.
3. **Confusing epoch nanoseconds with milliseconds:** shifts timestamps by orders of magnitude.
4. **Switching Unit from seconds to milliseconds while raw stays seconds:** displayed numbers are off by 1,000×.
5. **Treating one span duration as service-wide p95:** statistically invalid.
6. **Omitting timezone on export:** logs and traces appear misaligned.

For investigations, keep trace IDs as Strings and build links with proper time range, tenant, and permissions. If Tempo search finds no trace, check sampling, ingestion, retention, and permissions; **never conclude a request did not happen** solely because a conversion or chart is blank.

---

## 15. Time Series, Stat, Table, State Timeline: Different Type Requirements

### 15.1. Time Series

A Time series panel typically requires:

- A valid Time field.
- Numeric field(s) to plot on Y.
- Series identity (labels/field names) when plotting multiple curves.
- Ordered timestamps.
- Appropriate units for the measurements.

Converting timestamps from String to Time and duration from String to Number is a prerequisite, yet **does not automatically group rows into per-service series**. If data is in long format ("Time, service, duration"), use query pivoting/grouping or appropriate transformations to produce the wide/multi-frame structure Grafana Time series expects.

### 15.2. Stat

Stat applies a reduction over a numeric series: Last, Mean, Max... If `duration_ms` is String, numeric reductions may fail. Convert to Number first.

However, `Last (not null)` can pick a stale sample. Check freshness, not just field type.

### 15.3. Table

Table can display String, Number, and Time. Not every numeric-looking column needs conversion:

- To **sort/calculate** numerically, convert it.
- If it is an **identifier**, keep String.
- If it is a **status field** using Value mappings, pick a type consistent with the mapping.
- If it is a timestamp needing chronological sorting, use true Time.

### 15.4. State Timeline / Status History

These visualizations plot states over time from compatible series/frames. A String enum state field such as `RUNNING`/`FAILED` can be more meaningful than numeric codes; the Time field must still parse accurately.

**Never cast enum states to Number and compute Mean**, and do not extend states across telemetry-gap intervals just because the timeline shows continuous color.

### 15.5. Bar Chart

"route | error_count" data requires:

- Route = String category.
- Error count = Number.
- Appropriate count/requests unit.

If `error_count` remains String, value sorting becomes lexicographical, breaking rankings.

---

## 16. Timezones, Dashboard Time Range, and Shifted Events

### 16.1. Timestamp Is an Instant; Display Uses a Timezone

Suppose a log contains:

```text
2026-12-08T03:10:05Z
```

When the dashboard timezone is `Asia/Ho_Chi_Minh` (UTC+07), that instant renders as:

```text
2026-12-08 10:10:05 +07:00
```

Switching the dashboard timezone to UTC displays the same instant as 03:10:05. **These are not two different events.**

Adjust **display timezone** only once the source already parses cleanly into Time. If a source logs local wall time without an offset, fix the input data; tweaking display timezone masks the bug rather than fixing it.

### 16.2. Wrong Timezone Can Cause Fake "No Data"

If String `"2026-12-08 10:10:05"` is actually UTC+07 yet parsed as UTC, the sample lands **seven hours later**. A dashboard set to an absolute range of 10:00–10:30 Vietnam time will miss the misparsed sample.

Checklist:

1. Does the original timestamp have `Z` or `±HH:MM`?
2. Which timezone does the producer specify?
3. What type does the data source/SQL driver parse it into?
4. What is the dashboard timezone set to?
5. After Convert, what UTC instant appears in Inspect Data?
6. Does the time picker cover that instant?
7. When comparing Prometheus against Loki/Tempo, do event times share the same basis?

### 16.3. Wrong Epoch Scale Produces Nonsensical Time Ranges

An epoch seconds field parsed as milliseconds lands points in 1970. Viewing "Last 30 minutes" shows no data, leading responders to think the source has no events.

Warning signs:

- Time axis shows unexpected years.
- Query inspector still returns rows.
- Inspect Data shows timestamps far in the past or far in the future.
- Epoch integer magnitude differs from expectation.

Fix the **epoch unit/parse logic**—do not widen the time picker to 1970 just to "make data appear."

---

## 17. Error Values: Null, Empty, NaN, Inf, and Stale Data

### 17.1. Intentional Parse Test Matrix

| Raw | Distinction Needed | Recommended Action |
| --- | --- | --- |
| `"0"` | String containing digit 0 | Parse to Number 0 when it is a measurement |
| `0` | Number 0 | Keep; do not label missing |
| `""` | Empty string | Handle per contract; usually not 0 |
| `null` | Missing value | Keep missing unless an explicit fill rule applies |
| `"N/A"` | Not applicable / unmeasured | Separate from numeric data or tag status |
| `"timeout"` | Failure event, not a duration | Never turn into 0 ms |
| `"NaN"` | Invalid value | Handle separately; do not treat as valid average |
| `"Infinity"` | Outside normal finite range | Investigate division/quantity |
| `"420ms"` | String containing unit | Parse and normalize unit first |
| `"420.5"` | Valid numeric text per format | Convert and verify |

### 17.2. Convert Is Not a Data Quality Validator

Just because most rows parse to Number does not mean all rows are valid. Out of 1,000 log lines, if 50 say `duration_ms="timeout"`:

- Dropping those 50 rows artificially lowers Mean.
- Replacing them with 0 lowers Mean even more.
- Replacing them with an arbitrary large number artificially inflates Mean.

Track **parse-failure counts** or a separate status field, especially when using results for SLO analysis.

### 17.3. Missing Rows Differ from Null Fields

If a query returns no row at all, Convert has no row to act on. If a row exists with `duration_ms=null`, the entity/timestamp exists while the field value is missing.

**Never fabricate 0 for missing rows** without an explicit service inventory and data policy. A dashboard showing 0 errors due to missing telemetry is more dangerous than showing No data.

### 17.4. Accurately Parsed Numbers Can Still Be Stale

Stat panels can use Last (not null) and show an old value. Convert field type does not address freshness. Inspect the last timestamp and build separate panels/alerts for ingestion/scrape health.

---

## 18. Type Conversion and Downstream Operations

### 18.1. Computing Rates Differs from Numeric Conversion

A counter `requests_total` is already a Number, yet obtaining requests/second requires `rate` in Prometheus or a time-aware derivative. Convert field type does not produce rates.

### 18.2. Computing Percentages Differs from Applying Percent Unit

Suppose `errors=38` and `requests=1000`:

```text
error_ratio = 38 / 1000 = 0.038
error_percent = error_ratio × 100 = 3.8
```

If the query returns 0.038, use Unit Percent (0.0–1.0). If it returns 3.8, use Percent (0–100). Both are Numbers and **need no conversion between them**; they need the right formula and right Unit.

### 18.3. Computing p95 Differs from Converting Duration

After converting `duration_ms` to Number, you have measured latency samples. Taking **Mean** does not yield p95; p95 requires an appropriate quantile calculation over the dataset/window. If logs are sampled, log-based p95 may not represent the entire request population.

### 18.4. Panel Transformations Differ from Backend Queries

Grafana transformations operate on **results already returned by the data source**; they do not modify stored data in Prometheus, Loki, or SQL. When filtering a million rows at source is needed to cut load, panel-side Convert cannot replace optimized queries.

For dashboards with many users and frequent refreshes, heavy transformations on large datasets hurt performance. When schemas are stable, standardize types during ingestion, SQL views, or source queries.

---

## 19. Practical Workflow: From JSON Logs to a Latency Chart

### Context

On-call engineers see rising HTTP 5xx on `checkout-api`. Loki logs have string-encoded fields:

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "route": "/checkout",
  "duration_ms": "420.5",
  "status": "503",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Goals:

- Plot a Time series of duration over time.
- Display a Table with timestamp, route, status, duration, and trace ID.
- From a failed request, drill down to Tempo if the trace exists.
- Distinguish field-type issues from missing logs/traces.

### Step 1 — Verify Data Source and Raw Logs

1. Open **Explore → Loki** with the right data source/tenant.
2. Pick an absolute time range covering `2026-12-08T03:10:05Z` in your dashboard timezone.
3. Query the service with appropriate filters.
4. Confirm JSON lines actually contain `duration_ms` and `timestamp`.
5. Check whether `duration_ms` is a JSON String or Number.
6. Note samples with `0`, decimals, errors, or missing fields if present.

### Step 2 — Build the Table and Extract Fields

1. Create a Table panel.
2. Configure query/Extract fields to materialize separate fields.
3. Check names/types of `timestamp`, `duration_ms`, `service`, `route`, `status`, `trace_id`.
4. If `duration_ms` is String, Convert to Number.
5. If `timestamp` is String, Convert to Time with explicit timezone.
6. Do not convert `trace_id` to Number.
7. Set Display names and per-field Units via Standard options/Field overrides.

### Step 3 — Verify Numbers in the Table

Expected sample:

| Time | Service | Duration | HTTP status | Trace ID |
| --- | --- | ---: | --- | --- |
| 2026-12-08 03:10:05 UTC | checkout-api | 420.5 ms | 503 | Hex string |
| 2026-12-08 03:10:06 UTC | checkout-api | 73.2 ms | 200 | Hex string if present |

Sort descending by Duration: `420.5` must precede `73.2`. If `"73.2"` sorts ahead of `"420.5"` lexicographically descending, check whether the field is still String.

### Step 4 — Build the Time Series

1. Keep the Time field and numeric Duration field.
2. If long-format data has `service`/`route`, normalize series shape for the visualization.
3. Never plot `status` or `trace_id` as numeric time series simply because they contain digits.
4. Set Unit milliseconds.
5. Use a separate panel for Prometheus HTTP 5xx ratio when quantifying error rates; do not treat log durations as an SLI replacement.
6. Configure thresholds in **milliseconds**: e.g., 500 ms → raw threshold 500 when the field holds ms.

### Step 5 — Create a Tempo Data Link

1. Keep `trace_id` as an exact String.
2. Use a Table Data link reading the trace ID from the **clicked row** where supported by the visualization.
3. Pass the right tenant and time range.
4. If no trace is found, check sampling, ingestion, retention, and permissions—do not cast trace ID to Number to "fix the link."

### Step 6 — Handle an Unparseable Row

Add log:

```json
{
  "timestamp": "2026-12-08T03:10:07Z",
  "service": "checkout-api",
  "duration_ms": "timeout",
  "status": "504"
}
```

Actions required:

- Check how your Grafana version's Convert Number handles `"timeout"`.
- Never turn it into 0 ms.
- Track timeout rows in an **error analysis branch** or dedicated status field.
- If computing average duration only over parseable rows, document that condition and its impact on representativeness.

### Step 7 — Cross-Check Against Prometheus

Query HTTP 5xx ratio:

```promql
sum(rate(http_requests_total{
  service="checkout-api",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

Output is a 0–1 fraction requiring Unit Percent (0.0–1.0). Do not convert this ratio to Time or String. Compare **spike timestamps** between metrics and logs after aligning timezones, yet claim only **correlation** until trace/dependency evidence confirms causality.

### Step 8 — Post-Save Verification

- Query inspector confirms the source still returns valid data.
- Inspect Data shows expected Time/Number/String types.
- Time series plots within the expected time range.
- Table sorts Duration numerically, not lexicographically.
- Trace ID remains intact.
- Invalid rows were not converted to 0.
- No Data stays distinct from parse errors.
- Changing `environment` or `service` leaves transformations targeting the right fields.

---

## 20. Case Study: Chart Shows "No Data" Because Epoch Was Misread

### 20.1. Symptom

A dashboard pulls data from an API via a data source/plugin. JSON returns:

```json
{
  "event_time_epoch_s": 1700000000,
  "queue_depth": "42"
}
```

The author:

1. Converts `queue_depth` from String to Number successfully.
2. Converts `event_time_epoch_s` to Time.
3. Views the Time series over the expected event date and sees no points.

### 20.2. Hypotheses

- Epoch seconds interpreted as milliseconds.
- Timestamps actually lie outside the time range.
- Only a single point exists or frame shape does not fit Time series.
- A transformation removed the Time field.
- A data source filter selects a different time window.
- The query returns insufficient rows in Range mode.

### 20.3. Investigation

1. **Query inspector:** verify raw numeric `1700000000` is returned.
2. **Inspect Data:** check which timestamp Time displays after conversion.
3. **Source schema:** confirm `_s` suffix denotes epoch seconds.
4. **Normalize:** multiply by `1000` for epoch milliseconds if the parser expects ms, or configure the parser for seconds if supported by UI/source.
5. **Check corresponding ISO:** compare against actual event wall time with offset.
6. **Pick absolute range:** cover the properly parsed timestamp.
7. **Keep `queue_depth` as Number:** apply Unit count/items, no further casting.

### 20.4. Conclusion

Data did not vanish in the backend; **the timestamp unit was misread, placing points outside the plotted time range**. Converting `queue_depth` String → Number alone is insufficient; the Time field must also use the right epoch scale.

### 20.5. Prevention

- Name schema fields `event_time_epoch_seconds` or `event_time_epoch_ms`.
- Include test value/expected ISO checks in data contracts.
- Standardize timestamps upstream when shared across dashboards.
- Review all conversions whenever plugins or API formats change.
- Never treat `No data` as "queue depth = 0."

---

## 21. Case Study: Error Rate Miscalculated Because Numeric Text Has Locale Formatting

### Context

A CSV exported from a reporting system contains:

```text
service,error_percent
checkout-api,"3,8"
payment-api,"0,5"
catalog-api,"12,4"
```

In the source locale, comma is the decimal separator; `"3,8"` means 3.8%. A designer applies Convert String → Number without checking how the parser handles commas.

### Risks

- The parser may fail, producing null/invalid.
- The parser may interpret commas under another rule, corrupting values.
- If the author blindly strips commas, `"3,8"` becomes `38`—a 10× error.
- If raw is already 0–100 percent yet Unit is set to Percent (0.0–1.0), `3.8` renders as `380%`.

### Right Workflow

1. Confirm the source uses **decimal commas**, not thousands separators.
2. Normalize safely to `3.8` in query/ETL or a locale-aware parsing step.
3. Convert to Number.
4. Since raw `3.8` means **3.8%**, choose Unit **Percent (0–100)**.
5. If a 0–1 fraction is preferred, divide by `100` to `0.038` and apply Percent (0.0–1.0).
6. Test `0,5`, `3,8`, `12,4`, and verify whether values > 100 are valid under the contract.
7. Cross-check against failed/total request counts if available to confirm the formula.

### Lesson

**Right field type with wrong scale is still a severe bug.** Converting to Number is necessary for math, yet does not resolve locale, unit, or ratio denominators on its own.

---

## 22. Distinguishing "No Data" from Parse Failures and Missing Telemetry

Even after Convert, a Time series can appear empty. Never jump to the conclusion that the source has no data.

### Diagnostic Table

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| `duration_ms` remains String | Convert targets wrong field or precedes Extract | Check transformation order and field names |
| Numeric field is all null | Unparseable strings or empty inputs | Check raw samples and formats |
| Time field lands in 1970 | Epoch seconds read as ms | Check schema and raw timestamp values |
| Time field lands in far future | Epoch ms read as seconds | Check scale prior to Convert |
| Time series says "No data" yet Table shows rows | Invalid Time field, wrong numeric type, different query range | Inspect Data and visualization schema |
| Numeric sort order is wrong | Field is still String | Check type and test 2/10/100 |
| Mean is too low | Parse errors replaced with 0, or log sampling | Check invalid row count and formula |
| Thresholds fire wrongly | Raw unit mismatch | Compare raw + unit + thresholds |
| 0 treated as missing | Wrong Value mappings / No value | Inspect raw 0 vs. null |
| Logs lack trace links | Trace ID cast to Number or filtered out | Keep String, inspect row data |
| A Table field vanished | Filter/Organize fields, changed query alias | Compare response before/after transforms |
| Query inspector shows 403 error | Permissions/tenant/data source | Fix permissions, not conversions |
| Query timeout error | Backend overload, overly broad query/filter | Optimize query; not a field-type issue |
| Source returns empty frames | Query filters/time/retention/ingestion | Check Explore and source health |
| Stat shows stale value | Last (not null), stale samples | Check last timestamp and freshness |

### Six-Step Workflow

1. **Lock down time range, timezone, service, environment, and data source UID.**
2. **Query inspector:** check raw request and response; fix query errors first.
3. **Inspect Data:** inspect fields and types before/after transformations per UI.
4. **Transformation chain:** toggle/reorder steps individually to isolate where fields turn null or disappear.
5. **Explore:** run an equivalent query; inspect raw samples/rows and defined units.
6. **Visualization:** only once data frames are right, adjust Unit, Decimals, Display name, thresholds, legends, and axes.

If you cannot inspect raw data due to permissions, record **permission limitation**. Never assert "the source has no data" when the query wasn't permitted to execute.

---

## 23. Performance, Security, and Provisioning

### 23.1. Panel-Level Type Conversion Has a Cost

Convert field type processes data already delivered to Grafana. Parsing hundreds of thousands of log lines or joining large frames adds load to browser, server, or plugins.

For sources with controllable schemas:

- Standardize types during instrumentation/ingestion.
- Use SQL CAST/views with validation or appropriate query formats.
- Use LogQL `unwrap` when computing numeric metrics from logs.
- Shrink query volume via labels/time ranges rather than post-query filtering alone.
- Avoid redundant transformation chains or back-and-forth String → Number → String casts.

### 23.2. Type Conversion Is Not a Security Control

Converting or hiding a `trace_id` column does not change log/trace read permissions. Never use transformations to hide secrets or PII from users authorized to query the backend. Enforce permissions at source/data source/tenant layers and keep sensitive data out of dashboards, Query inspector screenshots, and data links.

### 23.3. Provisioning Must Capture Data Contracts

When dashboards are managed via JSON/IaC:

1. Store queries, transformations, field options, and data source UIDs in version control.
2. Document expected field names/types (e.g., `duration_ms: number`, `Time: time`).
3. Re-verify schemas when data source or plugin versions change.
4. Test parsers against valid data, nulls, invalid strings, epoch seconds/ms, and timezones.
5. Export dashboard JSON from the **target Grafana version** rather than hand-writing transform JSON by guesswork.
6. After staging deployment, compare raw query responses with panel outputs.
7. During production rollout, have a rollback plan if fields break due to alias/type changes.

For example, a team can document an external data contract alongside the dashboard:

```yaml
fields:
  timestamp:
    source_type: string
    expected_format: ISO8601_with_timezone
    display_type: time
  duration_ms:
    source_type: numeric_string
    display_type: number
    unit: milliseconds
  trace_id:
    source_type: string
    display_type: string
    preserve_exact_value: true
```

This is an **illustrative contract description**, not a Grafana provisioning file you can import directly.

### 23.4. Never Build SQL Queries via Unsafe String Concatenation

When a dashboard variable controls an SQL filter, use the Grafana data source's built-in formatting/escaping, **read-only** database accounts, and least privilege. Convert field type cannot prevent SQL injection or prevent queries from leaking another tenant's data.

---

## 24. Self-Check Exercises

### Exercise 1 — Numeric Text

A Table has `duration_ms` with values `"5"`, `"20"`, `"100"`. Sorting descending yields `"5"` ahead of `"20"`.

**Question:** What is the issue? What must you do before sorting?

### Exercise 2 — Leading Zeros

An `invoice_id` field is String `"000142"`. A designer wants to convert it to Number so the chart looks "cleaner."

**Question:** Should you convert it? Why or why not?

### Exercise 3 — Duration with Mixed Units

Two log lines have `duration="500ms"` and `duration="2s"`. A learner simply strips `ms`/`s` and parses 500 and 2.

**Question:** What is wrong? How should it be normalized?

### Exercise 4 — Epoch Seconds

An `event_time_s` field contains `1700000000`; the Time parser expects epoch milliseconds.

**Question:** What must be done before converting? Why might the chart show No data?

### Exercise 5 — ISO with Timezone

Two strings: `2026-12-08T03:10:05Z` and `2026-12-08T10:10:05+07:00`.

**Question:** Do they represent the same instant? What wall time should appear when the dashboard timezone is UTC+07?

### Exercise 6 — String Without Timezone

`"2026-12-08 10:10:05"` has no offset.

**Question:** Can you tell from the string alone whether it is UTC or Vietnam time? What is the best fix?

### Exercise 7 — Null and 0

In a Table, `error_ratio` has two rows: `"0"` and `null`.

**Question:** After converting to Number, should both be displayed as 0%?

### Exercise 8 — Field Does Not Exist Yet

JSON logs currently present a single `Line` field containing the entire JSON string. The user configures Convert field type for `duration_ms` and cannot find the field.

**Question:** Which transformation must precede it?

### Exercise 9 — HTTP Codes in Prometheus

Series `http_requests_total{status="503"} 8200`.

**Question:** Is `8200` a 5xx code or a counter? Does converting to Number classify HTTP status?

### Exercise 10 — Count vs. Rate

PromQL queries `rate(http_requests_total[5m])` and `increase(http_requests_total[5m])` both return numeric values.

**Question:** Why must their Units still differ?

### Exercise 11 — Oversized ID

A trace ID is a 32-character hex string. A learner converts it to Number and then back to String for a data link.

**Question:** What is the risk?

### Exercise 12 — JSON Numeric vs. JSON String

Two log lines:
```json
{"duration_ms": 420.5}
{"duration_ms": "420.5"}
```

**Question:** Can you assume both fields receive the same type in the Data frame? What should you verify?

### Exercise 13 — Empty Time Series While Table Has Data

The Table displays rows with String timestamps and Number durations. Time series says No data.

**Question:** What must you inspect before concluding Loki has no logs?

### Exercise 14 — SQL Cast Error

`duration_ms_text` contains `"timeout"`; SQL `duration_ms_text::double precision` errors out.

**Question:** Should you turn it into 0? What solutions can be applied?

### Exercise 15 — p95

After converting 1,000 log duration values to Number, a learner computes Mean and labels it `p95 latency`.

**Question:** What is wrong? What is required to compute p95?

### Exercise 16 — Timezone and Incidents

A deployment occurred at 10:00 UTC+07, but timezone-less logs were parsed as 10:00 UTC.

**Question:** On a UTC+07 dashboard, how might the event appear shifted? Why is this dangerous?

### Exercise 17 — Transformations Order

The pipeline is currently `Convert(duration_ms) → Extract fields(JSON) → Reduce`.

**Question:** What is the ordering issue? How should it be reordered?

### Exercise 18 — State Code

Field `state_code` has values `"0"`, `"1"`, `"3"`. A learner converts to Number and applies Mean.

**Question:** Why can Mean be meaningless? To view the latest state, what should you do?

### Exercise 19 — Missing Series

A Prometheus query returns no series for `service=payment-api` over 5 minutes.

**Question:** Can Convert field type create data? What should you check?

### Exercise 20 — Field Renamed After Conversion

An SQL query changes alias `duration_ms` to `latency_ms` after the dashboard was provisioned.

**Question:** What can happen to a Convert step targeting the old name? What must be tested?

---

## 25. Reference Answers

1. The field is **String**, causing lexicographical sorting. Convert `duration_ms` to **Number**, verify all values, then sort numerically.
2. **No** if it is an ID; converting to Number strips leading zeros and risks precision loss. Keep String.
3. The two numbers have different units: 500 ms and 2 s = 2,000 ms. Parse **both value and suffix**, normalizing everything to ms or seconds before aggregating.
4. Multiply by `1000` for epoch milliseconds, or configure the parser for seconds if supported. Scale mismatch places timestamps outside the active time window.
5. **Yes.** Both represent 03:10:05 UTC = 10:10:05 UTC+07. A UTC+07 dashboard typically displays 10:10:05.
6. **No.** You need a producer/DB contract; preferably emit ISO 8601 with `Z` or explicit offset rather than guessing from viewer timezone.
7. **No.** `"0"` parses to numeric 0; `null` is a missing value and must not be equated with 0% without an explicit contract.
8. **Extract fields** or an appropriate query format/parser to materialize `duration_ms` as a field before Convert.
9. `8200` is the **numeric counter value**; `status="503"` is a String label. To classify HTTP statuses, use label selectors/queries or label-extracted fields, not counter conversion.
10. `rate` measures **requests/s**, while `increase` measures **requests gained over the window**. Same Number type, different units/semantics.
11. The trace ID may fail to parse, lose precision, alter hex/digits, or drop leading zeros. Keep **exact String** for Tempo links.
12. **No.** Parsers/plugins may infer different types or handle mixed types unpredictably. Inspect Data and raw logs, and standardize the schema.
13. Verify the Time field has type Time, check timestamp timezone/epoch scale, frame shape, time range, remaining fields after transformations, and query response—do not assume Loki is empty.
14. Casting fails because `"timeout"` is non-numeric. Validate before casting, separate timeout states, and count parse failures; do not turn into 0 ms.
15. Mean is not p95. Compute the **0.95 quantile** over valid data or a properly defined histogram, checking sampling/coverage.
16. If 10:00 UTC+07 is read as 10:00 UTC, a UTC+07 dashboard displays 17:00—shifted +7 hours. This easily reverses the perceived order of deployments and errors.
17. Convert before Extract cannot find the field. Reorder to **Extract fields → Convert Number/Time → Reduce** if Reduce makes sense.
18. Numeric enums have no meaningful average. Use **Last/Last (not null)** with freshness checks for latest code; use Value mappings per state contract.
19. **No.** Convert only processes fields already returned. Check selectors, labels, time range, scrape/ingestion, retention, permissions, and service inventory.
20. Matchers using the old name stop applying. Inspect post-query data frames/aliases, update transformations, test in staging/provisioning, and review schema contracts.

---

## 26. Pre-Publish Checklist for Panels Using Type Conversion

- [ ] Verified **source field and actual type**, not guessed from column name.
- [ ] Identified **data unit** and distinguished it from field type.
- [ ] Converted String → Number only when strings genuinely represent measurements or defined codes.
- [ ] Avoided converting IDs, trace IDs, or leading-zero strings to Number.
- [ ] Checked locale conventions for numeric text (thousands vs. decimal separators) and unit suffixes.
- [ ] Normalized numeric values to the same unit before Mean/Max/quantile.
- [ ] **Duration** stays Number + duration Unit, never misread as Time.
- [ ] ISO timestamps include explicit timezones or a verified time contract.
- [ ] Epoch seconds/ms/microseconds/nanoseconds scaled consistently.
- [ ] Tested at least one timestamp against its **expected ISO instant** to detect hour shifts.
- [ ] Checked precision limits on large numeric values.
- [ ] Distinguished 0, null, empty string, parse error, and No data.
- [ ] Did not convert `"timeout"` error rows into 0 duration.
- [ ] **Extract fields** precedes Convert when values reside inside JSON strings.
- [ ] Convert Number/Time precedes Sort/Calculate/Group steps requiring those types.
- [ ] Join keys have consistent types and semantics, with IDs intact.
- [ ] Field names/aliases after Rename/Organize still match Convert configuration.
- [ ] Query inspector and Explore confirm raw responses.
- [ ] Inspect Data/Transformation preview confirms field types after Convert.
- [ ] Visualization (Time series/Stat/Table/State timeline) receives compatible schema.
- [ ] Unit/Decimals/Display name and thresholds remain accurate post-conversion.
- [ ] Staleness and ingestion/scrape health are monitored separately.
- [ ] Dashboard variables, time ranges, timezones, and data source UIDs tested.
- [ ] Tempo links keep exact trace IDs without numeric conversion.
- [ ] Transformations re-reviewed whenever schemas or plugin versions change.
- [ ] Configuration version-controlled if dashboard uses provisioning.
- [ ] Convert/Filter/Hide never used to replace authorization or data security.

---

## 27. Summary and References

**Convert field type** is a small step that directly impacts every downstream calculation and visualization. **String → Number** enables accurate sorting, arithmetic, and numeric plotting; **String/epoch → Time** places events accurately on the time axis; **Number/Time → String** should be used only when text is truly required because it strips numeric capabilities or time semantics.

Three key reminders:

1. **Right type is not enough:** Numbers still need right units; Time still needs right timezone/epoch scale; String IDs must stay intact.
2. **Conversion order matters:** Parse/Extract → Convert → Calculate/Join/Sort → Format/Visualize, checking every step.
3. **Never confuse display errors with missing data:** when a panel is blank, check Query inspector/Explore and post-transformation field types before concluding the source has no samples.

Official documentation for version-specific reference:

- [Grafana — Transform data, Convert field type](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#convert-field-type)
- [Grafana — Transformation overview](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Data frames](https://grafana.com/developers/plugin-tools/key-concepts/data-frames)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [PostgreSQL — Date/Time functions and operators](https://www.postgresql.org/docs/current/functions-datetime.html)
