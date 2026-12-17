# Reconciling Pre-Format and Post-Format Data When Exporting CSV

> **Chapter:** Diagnostics and Testing  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, cross-signal correlation, permissions, and provisioning to analyze incidents. This lesson focuses on inspecting CSV data before and after transformations/formatting to preserve semantic accuracy when transferring data from dashboards to external analysis tools.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish data returned by datasources, Grafana data frames, post-transformation data, and formatted display values.
2. Explain why a downloaded CSV can differ from the table/chart visible in a panel without indicating a query error.
3. Identify which export options capture raw, formatted, or post-transformation data in your running UI and version.
4. Analyze the effects of units, decimal precision, field overrides, value mappings, and null handling.
5. Distinguish underlying numeric values from formatted display strings such as `0.034` vs. `3.4%`.
6. Verify timestamps, timezones, epochs, time ranges, and `from`/`to` boundaries.
7. Reconcile labels, series names, field names, and column ordering upon export.
8. Recognize differences among wide format, long format, multiple data frames, and joined/reduced results.
9. Verify CSV quoting, delimiters, newlines, encoding, and spreadsheet compatibility.
10. Detect lost precision, rounding drift, null/zero/NaN confusion, duplicate rows, and truncation.
11. Protect sensitive data, avoid leaking tokens/PII, and mitigate CSV formula injection risks.
12. Build pre/post-format reconciliation workflows using row counts, sums, min/max, null counts, timestamps, and query checks.
13. Use Query Inspector, panel Inspect/Data, Explore, and schema-aware CSV readers to validate data.
14. Complete a lab exporting CSV from a Grafana panel, comparing export modes, and documenting discrepancies.

**Core question:** "Does the CSV file contain the exact data the operator intends to share, or merely an alternative representation of what is visible in the panel?"

## 2. CSV Is a Data Output, Not a Dashboard Replica

A Grafana dashboard can combine:

- Queries to Prometheus, Loki, or Tempo;
- One or multiple targets;
- Data frames;
- Transformations;
- Field configurations and units;
- Visualization options;
- Legends, thresholds, mappings, links, and annotations.

CSV primarily represents tabular fields and values in rows and columns. It does not preserve full UI layouts, colors, tooltips, thresholds, panel styling, or interactivity.

A CSV file may hold:

- Original query data;
- Data after specific transformations;
- Data formatted per field settings;
- One part or multiple frames depending on export actions.

Exact export mechanics depend on Grafana version, panel type, datasource plugin, and options inside Inspect/Data or the download menu.

### 2.1. Four Stages to Distinguish

~~~mermaid
flowchart TD
    A["Datasource query"] --> B["Raw response / data frames"]
    B --> C["Panel transformations"]
    C --> D["Field config and display formatting"]
    D --> E["Visualization shown in panel"]
    B --> F["CSV export path"]
    C --> F
    D --> F
    F --> G["CSV opened by spreadsheet or script"]
~~~

This diagram shows conceptual stages. Actual export paths can pull from different stages depending on selected options.

### 2.2. There Is No Universal Definition for "Download CSV"

Some interfaces provide toggles such as formatted data or apply panel transformations; exact labels and locations vary. Always verify against your running Grafana version.

Never assume from a button labeled "Download CSV" that the file is definitely raw response data or guaranteed to match panel display identically.

## 3. Data Model from Query to Panel

### 3.1. Datasource Response

Prometheus may return one or more time series. Loki may return log streams or metric-like series. Tempo may return trace search results or trace-related records.

Each datasource carries its own schema, labels/attributes, and data types.

### 3.2. Data Frames

Grafana typically models panel data as data frames consisting of fields, values, and metadata. A frame may include:

- Time;
- Numeric fields;
- String fields;
- Labels / field metadata;
- Field types;
- Ref ID or datasource metadata.

A panel can receive multiple frames from one query or multiple queries.

### 3.3. Transformations

Transformations can:

- Join frames;
- Merge series;
- Reduce time series into single values;
- Organize fields;
- Rename fields;
- Filter fields or rows;
- Group by;
- Add calculated fields;
- Convert field types.

These operations alter row counts, column counts, field names, data types, and output values.

### 3.4. Field Configuration and Display Formatting

Field configuration can define:

- Units;
- Decimals;
- Min/max;
- Thresholds;
- Value mappings;
- Display names;
- Colors;
- Overrides.

Some settings affect presentation only, whereas transformations alter the underlying data frame. Separate these two groups when reconciling CSVs.

### 3.5. Visualizations

Time series, Stat, Gauge, Table, Bar chart, and State timeline render frames differently. A number on a Stat panel may be a Reduce result, whereas an exported CSV might include the entire unreduced series if exported prior to Reduce.

## 4. Raw, Transformed, and Formatted Data

| Term | Meaning | Verification Question |
|---|---|---|
| Raw query result | Data close to datasource response | Which fields/series did the query return? |
| Data frame | Field/value structure processed by Grafana | How many frames and columns exist? |
| Transformed data | Output after applied transformations | What did joins/filters/reduces alter? |
| Formatted/display data | Values shaped by field formatting/presentation | Did units/decimals/mappings alter export? |
| CSV artifact | Actual generated file | Does the file match the chosen export mode? |

### 4.1. Raw Is Not Necessarily Backend Wire Format

A raw export usually downloads data frames prior to transformations rather than the raw network bytes returned by Prometheus, Loki, or Tempo. To inspect wire-level requests/responses, use Query Inspector or appropriate diagnostic tools.

### 4.2. Formatted Is Not Necessarily a Different Number Type

For example, raw ratio `0.034` may display as `3.4%`. The underlying number remains `0.034`; the panel applies Percent (0-1) unit to render it as a percentage.

Formatted CSVs may contain scaled/formatted numbers or display strings depending on the export path. Always open the file to verify.

### 4.3. Transformed Differs from Formatted

- Joining two data frames alters structure and data contents.
- Applying a percent unit primarily alters display formatting.
- Reduce replaces an entire time series with a single summary value.
- Decimals round displayed numbers.

Do not lump all of these under the word "format."

## 5. Ratio Example: `0.034` vs. `3.4%`

A query returns:

~~~text
service,ratio
checkout,0.034
payment,0.0125
~~~

A panel configured with unit Percent (0-1) and decimals=1 displays:

~~~text
service,Error ratio
checkout,3.4%
payment,1.3%
~~~

### 5.1. Two Representations Can Mean the Same Thing

| Service | Raw Ratio | Displayed |
|---|---:|---:|
| checkout | 0.034 | 3.4% |
| payment | 0.0125 | 1.3% |

`3.4%` equals `0.034 × 100`. Displaying 1 decimal place also rounds `1.25%` to `1.3%` per formatter rounding rules.

### 5.2. When Does This Break?

If a CSV recipient mistakes `0.034` for `0.034%`, they misread the metric by a factor of 100. If a downstream script tries to parse `3.4%` as text rather than a numeric ratio, math calculations fail.

### 5.3. Exporting for Analysis

When CSV feeds downstream math, prefer numeric values with explicit units documented in headers/metadata or accompanying notes. When CSV serves human reports, formatted percentages read cleanly provided documentation notes they are percentages and potentially rounded.

## 6. Units and Scale

Common units:

| Quantity | Illustrative Internal Value | Possible Displays |
|---|---:|---|
| Ratio | 0.25 | 25% |
| Seconds | 1.25 | 1.25 s |
| Milliseconds | 1250 ms or 1.25 s scaled | 1.25 s |
| Bytes | 1,048,576 | 1 MiB |
| Bytes decimal | 1,000,000 | 1 MB |
| Requests/second | 42.5 | 42.5 req/s |
| Celsius | 37.2 | 37.2 °C |

### 6.1. Do Not Look at Numbers Alone

1 MB and 1 MiB do not contain the same number of bytes. Seconds and milliseconds differ by 1,000×. Ratios and percentages differ by 100× in representation.

### 6.2. Inspecting Units in CSV

Record:

- Field's configured unit;
- Raw value;
- CSV cell value;
- Column header;
- Whether cells carry unit suffixes;
- Whether scaling occurred or only labels were added;
- Whether rounding occurred.

### 6.3. Do Not Trust Column Headers Alone

A column named `latency_ms` can hold seconds if a query divided by 1,000 without renaming the header. Cross-check query expression, field config, and actual values.

## 7. Decimal Precision and Rounding

### 7.1. Underlying Value vs. Displayed Digits

A floating-point value may be `0.03456789`. A panel with `decimals=2` displays `0.03` or `3.46%` depending on unit.

Raw CSVs typically preserve higher precision; formatted CSVs may preserve only displayed precision or differ in representation.

### 7.2. Cumulative Rounding Drift

If rows are rounded individually before summing, the sum of rounded cells can diverge from the rounded sum of raw values.

Example:

| Raw | Displayed (2 decimals) |
|---:|---:|
| 0.004 | 0.00 |
| 0.004 | 0.00 |
| 0.004 | 0.00 |
| **Raw sum** | **0.012** |
| **Sum of rounded cells** | **0.00** |

Never recompute totals from pre-rounded formatted cells when precision matters.

### 7.3. Floating Point

Decimal numbers cannot always be represented exactly in binary floating point. Use an appropriate numeric tolerance when reconciling rather than demanding identical decimal string matching.

### 7.4. Testing Precision

Record:

- Raw numeric values;
- Formatted values;
- Decimal setting;
- Rounding rule if known;
- Accepted tolerance;
- Downstream parsed values.

## 8. Value Mappings and Thresholds

### 8.1. Value Mappings

A raw value `0` may display as `Healthy`; `1` as `Critical`; `-1` as `Unknown`. Raw CSV may retain `0, 1, -1`, whereas formatted export may write text labels depending on export mode.

### 8.2. Thresholds

Thresholds color breached cells red. CSV files generally do not carry threshold colors as structured data. If an export holds only numeric fields, readers will not see colors or threshold rules.

### 8.3. Color Is Not a Stored Value

Red coloring may originate from thresholds or value mappings. When transferring CSVs to another system, supply threshold/mapping definitions if recipients must interpret operational status.

### 8.4. Pre/Post Comparison

| Raw Value | Mapping | Threshold | Meaning |
|---:|---|---|---|
| 0 | Healthy | Below threshold | Normal |
| 1 | Critical | Above threshold | Error |
| null | No data | Unevaluated | Missing data |

Never map `null` to `Healthy`.

## 9. Null, Zero, NaN, and Infinity

Keep these states strictly distinct:

| Value | Possible Meaning | Do Not Mistake For |
|---|---|---|
| `0` | Measured zero | No data |
| `null` / empty | No value for field/row | Zero |
| `NaN` | Undefined / non-numeric result | `0` |
| `+Inf` / `-Inf` | Infinity from arithmetic or zero denominator | Finite number |
| Missing row | No record at that timestamp | Healthy |
| Stale sample | Data exists, yet outdated | Current value |

### 9.1. Division by Zero Ratios

Error ratios can produce `NaN` or `Inf` when denominators equal zero depending on the expression. Decide how queries should handle this and document semantics clearly; never replace blindly with `0` if `0` implies zero errors across positive traffic.

### 9.2. CSV Representation

CSV lacks a universal typed `null`. Empty cells may parse as empty string, `null`, or missing depending on the importer. Strings `"NaN"` or `"Inf"` may parse as text or numeric special values.

### 9.3. Validation

Count separately:

- Rows containing numeric zero;
- Empty cells;
- Nulls;
- `NaN` / `Inf`;
- Missing timestamps;
- Missing series.

Do not count only total non-empty cells.

## 10. Timestamps and Timezones

### 10.1. Time Fields Take Many Formats

- Unix epoch seconds;
- Unix epoch milliseconds;
- RFC3339 / ISO 8601;
- Local wall-clock strings;
- Timestamps formatted in dashboard/browser timezone.

Never guess timestamp units solely from digit count or file length; verify field type and export options.

### 10.2. UTC vs. Local Time

Same instant represented two ways:

~~~text
UTC:                 2026-12-08T02:00:00Z
Asia/Ho_Chi_Minh:    2026-12-08T09:00:00+07:00
~~~

If a spreadsheet strips the timezone suffix, the timestamp may be reinterpreted in the viewer's machine timezone.

### 10.3. `from`/`to` Boundaries

Range query start/end points depend on step and query API semantics. When reconciling CSVs, record:

- `From`;
- `To`;
- Timezone;
- Step;
- Boundary inclusivity;
- Timestamp count;
- Span between first and last timestamps.

### 10.4. DST and Differing Timezones

Some timezones observe daylight saving time. When comparing CSVs by calendar day, transition days can have 23 or 25 hours. Never assume every day spans 24 hours in DST zones.

### 10.5. Never Let Excel Guess Formats Automatically

For critical timestamps, load CSVs via an explicit import wizard defining column formats and timezones; retain the raw timezone-aware original for verification.

## 11. Labels, Legends, and Field Names

### 11.1. Legends Are Not Always Schema Fields

Prometheus series carry labels such as `service`, `region`, and `status`. Grafana legend formats may render concise display names; CSV exports may output separate label columns, series names, or differing frame fields depending on export mode.

### 11.2. Preserve Critical Labels

If a query groups by `service` and `region`, the CSV must preserve both dimensions so recipients know which scope each row belongs to.

### 11.3. Display Names Can Replace Field Names

Field display names or overrides alter visible headers. Raw exports typically retain original names, while formatted exports may use display names depending on export path.

### 11.4. Check for Label Loss

Before distributing CSVs, compare query grouping labels against CSV columns. Dropping `region` while keeping aggregated numbers misleads readers into assuming regions behave identically.

### 11.5. Labels Can Contain Sensitive Information

Hostnames, user identifiers, tenant names, and internal URLs can appear inside CSVs even when panels render abbreviated legends. Audit raw columns as well.

## 12. Wide Format vs. Long Format

### 12.1. Wide Format

~~~csv
Time,checkout,payment
2026-12-08T09:00:00Z,42,18
2026-12-08T09:01:00Z,45,21
~~~

Each series becomes a column; convenient for spreadsheet comparison, though schema shifts whenever a service is added.

### 12.2. Long Format

~~~csv
Time,service,value
2026-12-08T09:00:00Z,checkout,42
2026-12-08T09:00:00Z,payment,18
2026-12-08T09:01:00Z,checkout,45
2026-12-08T09:01:00Z,payment,21
~~~

Each series/timestamp becomes a row; ideal for record-oriented ingestion pipelines.

### 12.3. Grafana Does Not Guarantee Identical Export Shapes Across Panels

Data frames, multiple queries, transformations, and export toggles all affect CSV layout. Inspect the actual exported CSV.

### 12.4. Never Pivot Without Understanding Keys

Pivoting from long to wide requires unique keys such as `Time + service`. If `region` or `status` also exists, omitting them collides and merges unrelated rows.

## 13. Multi-Frame Panels and Multiple Queries

A panel may combine:

- Query A returning time series;
- Query B returning scalars or another series;
- Query C from another datasource;
- Transformations joining those frames.

### 13.1. Exports May Produce Multiple Files or Sections

Depending on Grafana version and panel data inspector, multiple frames may download separately, concatenate, or serialize in a specific CSV format. Never assume everything merges into one clean table automatically.

### 13.2. RefId

Track `A`/`B`/`C` mapping during testing. If a CSV contains multiple frames, document which frame originated from which query.

### 13.3. Joining Before Export

If recipients expect a single joined table, confirm the export option applies panel transformations. Raw exports may output separate frames requiring manual joining.

### 13.4. Never Join by Row Position

Always join on explicit keys such as `service`, `time`, and `region`. Joining purely by row index misaligns records whenever rows are missing or ordered differently.

## 14. How Transformations Affect CSVs

| Transformation | Visible Data Impact | What to Verify |
|---|---|---|
| Filter fields by name | Drops columns | Compare field inventory |
| Organize fields | Renames, reorders, or hides columns | Compare headers |
| Reduce | Collapses series into summary values | Check row count and calculation |
| Join by field | Combines frames by key | Check duplicate and missing keys |
| Merge | Combines frames | Check labels and timestamps |
| Group by | Aggregates rows | Check aggregation math |
| Add field from calculation | Adds computed columns | Recompute independently |
| Filter data by values | Drops rows | Check filter predicate |
| Labels to fields | Promotes labels to columns | Check cardinality |
| Sort by | Reorders rows | Check sort key |

### 14.1. Raw Export vs. Transformed Export

Where export toggles allow switching Apply panel transformations on/off:

- Off: typically exports frames prior to transformations;
- On: typically exports results after transformations.

This is the conceptual behavior; verify in your actual UI/version and panel type exactly which stage each toggle targets.

### 14.2. Field Formatting Can Apply at a Separate Stage

Even when transformations are applied, units, decimals, and value mappings may be handled separately. Never assume "Apply transformations" automatically equals "Formatted data."

### 14.3. Reduce and Last Not Null

A Stat panel may show Last not null for a series. Raw CSV holds the entire series; transformed CSV holds one reduced row; formatted CSV adds units. Those are three distinct artifacts.

## 15. Example: Raw Series vs. Reduced Table

Raw response:

~~~csv
Time,Value
2026-12-08T09:00:00Z,10
2026-12-08T09:01:00Z,14
2026-12-08T09:02:00Z,12
~~~

Panel using Reduce → Last:

~~~csv
Metric,Value
Checkout RPS,12
~~~

Panel with unit `requests/sec` displays:

~~~text
12 req/s
~~~

### 15.1. Different Files Answer Different Questions

- Raw: trend over time;
- Reduced: single representative value per Reduce method;
- Formatted: human-readable display with unit and precision.

You cannot call the raw CSV "wrong" simply because it holds three rows instead of the Stat panel's single row.

## 16. Query Inspector and Reference Sources

### 16.1. Query Inspector

Use Query Inspector to view:

- Dispatched requests;
- Datasource;
- Query targets and refIds;
- Time range and interval;
- Responses;
- Timing;
- Errors;
- Data frames/results where provided.

Exact tab names and details vary by version.

### 16.2. Inspect Panel Data

The panel menu usually exposes Inspect/Data or an equivalent action. This is where you inspect panel data and access download options when supported.

### 16.3. Explore

Use Explore to run the exact or equivalent query under identical time range and variables. Compare against the panel to isolate transformation effects.

### 16.4. Backend Query APIs

When deep verification is needed, use documented datasource/backend endpoints matching your version and permissions. Never use undocumented APIs or Admin tokens to extract data beyond your authorized scope.

### 16.5. Four Artifacts to Archive

- Query/target definition;
- Redacted Query Inspector request/response;
- Raw CSV;
- Transformed/formatted CSV.

Record time range, timezone, variable values, Grafana version, datasource UID, and export options for full reproducibility.

## 17. Reconciling Data Before and After Formatting

Never accept a CSV simply because it opens cleanly. Enforce verifiable invariants.

### 17.1. Row and Column Counts

Compare:

- Raw row count;
- Transformed row count;
- Pre/post column counts;
- Frame count;
- Timestamp count;
- Unique series/label count.

If a Reduce transformation drops rows, verify why; if rows vanish unexpectedly with no transformation, investigate export limits or truncation.

### 17.2. Sums and Aggregations

Without filters or aggregations, sums of raw and formatted numeric values should match within defined rounding tolerance. With Group by, grouped sums must match an independent calculation.

### 17.3. Min/Max

Compare min/max before and after. Rounding can collapse close values into ties; filters or Top-N limits can strip extrema.

### 17.4. Null Counts

Count null/empty cells separately from zeros. If formatted export turns null into `"N/A"`, document that mapping explicitly.

### 17.5. Timestamp Boundaries

Compare first/last timestamps, timezone, step, and sample counts. Missing start/end points may stem from range boundaries, missing data, or export truncation.

### 17.6. Numeric Tolerance

For error ratios, you might set an absolute tolerance of `0.0001` or match business requirements. Never apply one arbitrary tolerance across every metric type.

### 17.7. Row-Key Verification

If keys are `Time + service + region`, compare key counts and duplicates before and after. A broken join can duplicate or mispair rows while leaving column totals unchanged.

## 18. Ratio Reconciliation Example

Raw:

~~~csv
service,errors,requests,ratio
checkout,34,1000,0.034
payment,25,2000,0.0125
~~~

Formatted:

~~~csv
service,Error ratio
checkout,3.4%
payment,1.3%
~~~

### 18.1. Independent Recomputation

- `checkout`: `34 / 1000 = 0.034 = 3.4%`;
- `payment`: `25 / 2000 = 0.0125 = 1.25%`, displaying `1.3%` when rounded to one decimal place.

### 18.2. Never Compare Strings

Do not compare `"1.3%"` against `"0.0125"` as raw strings. Parse both into numeric ratios or percentages in the same unit, then apply tolerance.

### 18.3. Catching Scale Bugs

If a formatted CSV reads `0.013%` instead of `1.3%`, scaling is likely off by 100×. Check unit formatters and downstream import logic.

## 19. CSV Delimiters, Quoting, and Encoding

### 19.1. Commas Inside Text Fields

A log message containing a comma must be quoted:

~~~csv
Time,Message
2026-12-08T09:00:00Z,"timeout, retrying request"
~~~

### 19.2. Quotes Inside Content

CSV escapes embedded double quotes by doubling them:

~~~csv
Message
"He said ""retry"""
~~~

### 19.3. Newlines Inside Fields

A log message containing newlines can span multiple physical lines inside one quoted field. Never count records by counting raw file newlines (`wc -l`).

### 19.4. Locale-Specific Delimiters

Certain locale-configured spreadsheets default to semicolons instead of commas. A valid CSV opens collapsed into a single column when an importer picks the wrong delimiter.

### 19.5. UTF-8 and Unicode Text

Verify UTF-8 encoding, fonts, and import methods. Certain spreadsheet tools require a UTF-8 BOM or import wizard to decode non-ASCII text cleanly; never alter encoding without preserving the original file.

### 19.6. Decimal Separators

Some locales use commas as decimal points. When the CSV delimiter is also a comma, configure quoting and importer locale explicitly. Never run global find-and-replace turning periods into commas across the whole file.

## 20. Excel and Downstream Tool Limits

CSV is plain text; Excel and other spreadsheet apps impose their own limits and behaviors.

### 20.1. Row and Column Limits

Spreadsheets cap maximum rows, columns, and numeric precision digits. A CSV exceeding application limits remains valid text yet truncates inside a worksheet.

### 20.2. Leading Zeros

`"00123"` may be auto-parsed by Excel into the number `123`. When values are service codes or identifiers, import that column explicitly as Text.

### 20.3. Long Integers

Long numeric IDs can turn into scientific notation or lose low-order digits. Keep IDs formatted as Text.

### 20.4. Date Auto-Conversion

Labels like `01-02` can auto-convert into calendar dates. Define explicit column schemas during import.

### 20.5. Never Treat Excel Preview as Ground Truth

Validate raw CSVs with a schema-aware parser or script first, then open in spreadsheets for human consumption.

## 21. CSV Formula Injection and Untrusted Data

CSVs can contain log messages, usernames, labels, or text ingested from external systems. Spreadsheets may interpret cells starting with characters like `=`, `+`, `-`, or `@` as executable formulas.

### 21.1. Risk

Untrusted text values can execute as formulas when recipients open the file in a spreadsheet app, potentially reading unintended data or triggering unsafe behavior on the recipient's machine.

### 21.2. Prevention

- Classify CSVs as raw data artifacts vs. spreadsheet-ready inputs;
- Scan untrusted text cells;
- Apply organization-approved sanitization/escaping workflows when preparing files for spreadsheets;
- Keep raw evidence separately in access-controlled storage;
- Never silently inject prefixes that alter data without documenting them;
- Instruct recipients to import columns as Text where appropriate;
- Never open untrusted CSVs with elevated spreadsheet privileges.

### 21.3. Never Silently Alter Evidence Files

When formula neutralization is needed, retain the access-restricted raw artifact and generate a clearly labeled sanitized copy. Document the processing so users never confuse altered artifacts with original data.

## 22. Security and Access Control When Exporting CSV

### 22.1. CSVs Can Expose More Data Than Panels

A panel may display 5 columns while the underlying frame holds extra labels and fields. Raw exports can expose fields hidden from the visualization.

### 22.2. Inspect for PII and Secrets

Audit for:

- User IDs / emails;
- IP addresses;
- Hostnames;
- Tenant identifiers;
- Internal URLs;
- Trace IDs;
- Session / correlation IDs;
- Log payloads;
- Tokens, passwords, and API keys.

Trace IDs are not authentication secrets, yet they can reference internal trace details and should be classified accordingly.

### 22.3. RBAC

Verify Dashboard Viewer access and data download permissions per deployment. Never assume hidden panels or UI variables restrict data access. Datasource/backend permissions and tenant isolation enforce real access control.

### 22.4. Files Leaving Grafana

Once a CSV is emailed or downloaded locally, Grafana RBAC no longer protects that copy. Enforce retention, encryption, recipient approval, and cleanup per policy.

### 22.5. Never Export Credentials into CSVs

Never export request headers, bearer tokens, datasource passwords, or secret-bearing URLs. Redact authorization headers when archiving Query Inspector evidence.

## 23. Multiple Datasources and Mixed Results

A panel can combine Prometheus metrics with Loki logs or other sources via transformations.

### 23.1. Heterogeneous Field Types

- Time;
- Number;
- String;
- Labels;
- Log body;
- Trace attributes.

CSV does not preserve rich type metadata. Recipients need a schema or data dictionary.

### 23.2. Timestamp Alignment

Metrics sampled every 15 seconds and event-timestamped logs rarely align row-for-row. Join using intentional time windows or keys rather than row indices.

### 23.3. Missing Matches

A service having metrics without logs in a time range does not mean queries broke. Joins may drop rows or insert nulls; document the exact semantics.

### 23.4. Never Mix Incompatible Units

Latency milliseconds and request counts cannot live summed in one column. In wide exports, ensure every field has a clear unit.

## 24. Testing Specific Transformations

| Transformation | Pre/Post Verification |
|---|---|
| Reduce | Reduction method, target fields, and surviving row count |
| Join by field | Join keys, cardinality, and unmatched rows |
| Merge | Frame alignment and duplicate timestamps |
| Group by | Grouping keys and aggregation functions |
| Organize fields | Headers, column order, and hidden columns |
| Filter data | Predicate logic and excluded rows |
| Labels to fields | Promoted label columns and unique keys |
| Add field from calculation | Formula math and unit |
| Sort by | Sort key without altering values |
| Limit | Confirm intentional truncation or Top-N |

### 24.1. Reduce Last vs. Last Not Null

These two options diverge if the final point is null. Check semantics and freshness.

### 24.2. Join by Field

For example, join on `service + region + Time bucket`. Joining on `service` alone when multiple regions exist multiplies rows or mismatches records.

### 24.3. Group By

When grouping by `status` and summing errors, confirm rows aggregate within the right scope. Reconcile against an independent total query.

## 25. Reproducible Export Workflow

1. Record dashboard UID and revision.
2. Record Grafana version and datasource/plugin versions.
3. Lock an absolute time range and timezone.
4. Record all variable selections.
5. Verify query status and freshness.
6. Open Query Inspector and save redacted request/response evidence.
7. Open panel Inspect/Data.
8. Record exact export options: raw/formatted, apply transformations, Excel mode if present.
9. Export raw CSV and preserve it unmodified.
10. If needed, export transformed/formatted CSV as separate files.
11. Parse files with a schema-aware reader.
12. Reconcile row counts, columns, units, timestamps, nulls, and totals.
13. Check for privacy leaks and formula injection.
14. Document discrepancies and conclude PASS/FAIL.
15. Archive artifacts and metadata per policy.

### 25.1. File Naming

~~~text
checkout-error-ratio_prod_2026-12-08T0900Z-1000Z_raw.csv
checkout-error-ratio_prod_2026-12-08T0900Z-1000Z_transformed.csv
checkout-error-ratio_prod_2026-12-08T0900Z-1000Z_formatted.csv
~~~

Filenames encode scope, time window, and representation. Use `raw`, `transformed`, or `formatted` suffixes only after verifying the exact export path.

### 25.2. Exports Do Not Replace Dashboard Links

CSV files lack interactivity. When recipients need deeper investigation, share an authorized dashboard URL covering the same time range.

## 26. Reconciliation Test Matrix

| ID | Check | PASS When |
|---|---|---|
| C-01 | Query identity | RefId, datasource, and query verified |
| C-02 | Time range | `From`/`to`/timezone/step documented |
| C-03 | Variables | Values and interpolation accurate |
| C-04 | Raw frames | Frame and field counts recorded |
| C-05 | Transformations | Export toggle matches intended stage |
| C-06 | Formatted mode | UI/version behavior verified |
| C-07 | Units | No scaling mismatches |
| C-08 | Decimals | Rounding and tolerance documented |
| C-09 | Value mappings | Text labels not confused with raw numbers |
| C-10 | Null/zero | Clearly distinguished |
| C-11 | NaN/Inf | Not silently altered |
| C-12 | Timestamps | Units and timezones accurate |
| C-13 | Boundaries | First/last samples align |
| C-14 | Labels | Scope keys preserved |
| C-15 | Wide/long | Shape fits downstream consumer |
| C-16 | Multi-frame | All frames accounted for cleanly |
| C-17 | Row count | No unintended truncation |
| C-18 | Column count | No critical fields lost |
| C-19 | Totals | Reconciled within tolerance |
| C-20 | Min/max | Discrepancies explained |
| C-21 | Duplicate keys | No unintended duplicates |
| C-22 | CSV syntax | Valid quoting and delimiters |
| C-23 | Encoding | Unicode/Vietnamese renders properly |
| C-24 | Spreadsheet import | IDs/timestamps protected from auto-conversion |
| C-25 | Formula injection | Untrusted text handled safely |
| C-26 | Privacy | No out-of-scope secrets/PII exposed |
| C-27 | RBAC | User authorized to export scope |
| C-28 | Reproducibility | Metadata and source revision recorded |
| C-29 | Downstream parse | Schema and units clearly understood |
| C-30 | Rollback / evidence | Original preserved with audit trail |

PASS/FAIL/BLOCKED/NOT APPLICABLE statuses must carry supporting evidence. Simply opening a file is insufficient proof of accuracy.

## 27. Case Study: Ratio CSV Differs from Panel

### 27.1. Symptom

A Stat panel displays `3.4%`, yet the downloaded CSV holds `0.034`. A user reports that the CSV is wrong.

### 27.2. Investigation

- Query returns raw ratio `0.034`;
- Field unit is `Percent (0-1)`;
- Panel displays `3.4%`;
- CSV export path captured the numeric frame prior to display formatting.

### 27.3. Conclusion

Both values are mathematically equivalent. Raw CSV suits numeric analysis; formatted panel display suits quick human reading.

### 27.4. Remediation

- Document the ratio unit explicitly;
- Export a separate formatted version if needed for reporting;
- Never replace raw `0.034` with `3.4` without updating units and headers;
- Reconcile by normalizing both onto the same scale.

## 28. Case Study: CSV Missing Rows After Reduce/Filter

### 28.1. Symptom

A Table panel displays 100 services, yet a raw CSV contains 100 rows while a transformed export contains only 10 rows.

### 28.2. Assumed Cause

A panel `Filter data by values` transformation keeps the Top 10; the export toggle applying transformations was enabled. Another user exported raw and received all 100 rows.

### 28.3. Investigation

- Compare Query Inspector response;
- Compare data frames prior to transformations;
- Inspect transformation order;
- Inspect export toggle state;
- Compare row keys and filter predicates.

### 28.4. Conclusion

The two files answer different questions. Raw holds all source rows; transformed holds the Top-10 panel view. Name and describe each accurately so the Top-10 export is not mistaken for the complete dataset.

## 29. Case Study: Excel Corrupts Timestamps and IDs

### 29.1. Symptom

A CSV holds UTC timestamps and leading-zero identifiers. Double-clicking it in a spreadsheet shifts timestamps to local time and strips leading zeros from identifiers.

### 29.2. Cause

The spreadsheet auto-detected dates using local settings and converted numeric-looking IDs into integers.

### 29.3. Remediation

- Preserve the unmodified raw CSV;
- Load via an explicit import wizard;
- Specify UTF-8 and delimiter;
- Force identifier columns to Text;
- Specify timestamp format and timezone explicitly;
- Check first/last timestamps post-import;
- Save the imported workbook under a new filename.

## 30. Lab: Exporting and Reconciling Raw, Transformed, and Formatted CSVs

### 30.1. Prerequisites

- Grafana lab with a Table or Time series panel;
- Prometheus or TestData datasource with sample data;
- At least one transformation and field unit/decimals configured;
- Inspect/Data and download permissions under your role;
- No sensitive production data;
- A spreadsheet app or CSV parser for reconciliation.

If your UI/version lacks a specific export toggle, record **NOT APPLICABLE** rather than simulating that the feature exists.

### 30.2. Step A — Generate Ratio Data

Example PromQL if live lab metrics exist:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

If your metric schema differs, adapt selectors and document them.

### 30.3. Step B — Build the Panel

- Visualization: Table or Stat;
- Field unit: `Percent (0-1)` if raw ratio is in `[0,1]`;
- Decimals: `1`;
- Display name: `Error ratio`;
- Illustrative thresholds;
- Keep query refId clear.

### 30.4. Step C — Add Transformations

Add `Organize fields` or `Filter data by values` to modify columns or rows. Record row and field counts before and after.

### 30.5. Step D — Capture Raw Baseline

Use Query Inspector / Inspect Data to record:

- Query;
- Raw frames;
- Field names and types;
- Raw numeric values;
- Row count;
- Null count;
- Time range and timezone.

### 30.6. Step E — Export Available Modes

In Inspect/Data or panel menus of your running Grafana version, record which options genuinely exist:

- Raw / before transformations if present;
- Apply panel transformations if present;
- Formatted data if present;
- Download for Excel if present.

Never assume every option appears in every Grafana version or panel type.

### 30.7. Step F — Parse Files with a Script/Parser

Verify:

- UTF-8;
- Delimiter;
- Headers;
- Rows and columns;
- Quoting and embedded newlines;
- Decimal separators;
- Timestamps;
- Nulls;
- Units;
- Leading zeros.

### 30.8. Step G — Reconcile

Recompute ratios from errors/requests if available. Compare `0.034` against `3.4%` on a shared scale and check rounding. Verify transformed rows match filter/grouping rules.

### 30.9. Step H — Test Spreadsheet Import

Use import wizard rather than double-clicking when schema control is needed. Set IDs to Text and timestamp timezones explicitly. Confirm no unintended formula cells exist.

### 30.10. Step I — Security Review

Audit columns, labels, and log fields for PII, internal hostnames, tenant IDs, or secrets. Test export using an authorized Viewer role.

### 30.11. Step J — Report

| Item | Raw | Transformed | Formatted |
|---|---|---|---|
| Rows | | | |
| Columns | | | |
| Frames | | | |
| Units | | | |
| Decimals | | | |
| Nulls | | | |
| Timestamp / timezone | | | |
| Transformations | | | |
| Numeric totals | | | |
| Data privacy | | | |
| Export option | | | |

Conclude which file fits analysis, which fits reporting, and which pre/post-format discrepancies were accounted for.

## 31. Self-Assessment Exercises

### Exercise A — Ratio

Raw ratio is `0.034`; panel displays `3.4%`. Do these contradict each other? Which unit should be documented?

### Exercise B — Rounding

Three values of `0.004` display at 2 decimals as `0.00`. Why does summing the formatted cells differ from the raw sum?

### Exercise C — Null

A panel displays `No data`, and the CSV has an empty cell. Can you replace it with zero? Describe the impact.

### Exercise D — Timezone

CSV timestamp is `02:00Z`, and a spreadsheet shows `09:00` local time. Could these be the same instant? What metadata must be preserved?

### Exercise E — Transformations

Raw has 100 rows; transformed has 10. List at least three checks before concluding the export truncated data.

### Exercise F — Wide/Long

When does wide format suit spreadsheets, and when does long format suit ingestion/pivoting? Specify a key enabling accurate pivoting.

### Exercise G — Field Display Name

The legend displays `Checkout RPS`, while the CSV header says `Value`. Why can this happen, and where should you check?

### Exercise H — Units

CSV holds `1,048,576` bytes while the panel displays `1 MiB`. Are these equivalent?

### Exercise I — Excel Identifiers

Identifier `001234` turns into `1234`. How do you import it cleanly while preserving the evidence file?

### Exercise J — Formula Injection

A log message starts with `=`. What risk arises when opening the CSV in a spreadsheet, and how should it be mitigated?

### Exercise K — Multiple Frames

A panel has Query A and Query B, exporting two separate frames. Why can't you add both files together row-by-row by index?

### Exercise L — Percentiles

Post-Reduce CSV holds one p95 value, while raw holds histogram buckets. Which file lets you recompute quantiles, and what query is needed?

### Exercise M — Privacy

A raw export contains extra `hostname` and `tenant_id` columns hidden from the panel. What must change in your sharing workflow?

### Exercise N — Reconciliation

Design a checklist covering row count, unique keys, sums, min/max, nulls, and timestamp boundaries.

### Exercise O — Reproducibility

List the minimum metadata required for someone else to export the exact same CSV from Grafana.

## 32. Pre-Send CSV Checklist

- [ ] Confirmed whether recipient needs raw, transformed, or formatted data.
- [ ] Recorded Grafana version and datasource plugin.
- [ ] Recorded dashboard UID, panel, and query refIds.
- [ ] Recorded time range, timezone, and variables.
- [ ] Archived redacted Query Inspector evidence.
- [ ] Recorded exact export options used.
- [ ] Distinguished data frames from backend wire responses.
- [ ] Checked whether transformations were applied.
- [ ] Verified field units and scales.
- [ ] Verified decimals and rounding behavior.
- [ ] Checked value mappings and thresholds.
- [ ] Distinguished zero, null, NaN, Inf, and stale states.
- [ ] Verified timestamp units, timezones, and boundaries.
- [ ] Checked labels, legends, and display names.
- [ ] Verified wide vs. long format.
- [ ] Verified multi-frame behavior.
- [ ] Reconciled row and column counts.
- [ ] Reconciled totals, min/max, and unique keys.
- [ ] Verified CSV quoting, delimiters, and embedded newlines.
- [ ] Checked UTF-8 encoding and decimal locale settings.
- [ ] Checked Excel auto-conversions and precision caps.
- [ ] Checked for CSV formula injection.
- [ ] Audited for PII, secrets, hostnames, and tenant data.
- [ ] Tested export role/RBAC and datasource scope.
- [ ] Retained separate raw and sanitized copies where needed.
- [ ] Included a data dictionary / unit guide for recipients.
- [ ] Verified downstream parser compatibility.
- [ ] Documented pre/post-format differences.
- [ ] Provided dashboard URL/runbook if follow-up investigation is needed.
- [ ] Applied retention and cleanup policies.

## 33. Key Takeaways

**A CSV export is not automatically an exact mirror of what appears on a Grafana panel.** Data flows through datasource responses, data frames, transformations, field formatting, and export paths. A raw file may store ratio `0.034` while the panel shows `3.4%`; a transformed file may retain only Top-10 rows; formatted values may be rounded or converted into text. These differences remain valid only when understood, documented, and verified.

When exporting, lock the query, time range, timezone, variables, and export options. Reconcile units/scale, precision, null/zero states, labels, timestamps, row keys, totals, and frames; check CSV syntax, locale behavior, Excel auto-conversions, privacy, and formula injection. Preserve originals, document every transformation, and produce separate sanitized copies when needed.

A reliable workflow follows: **define purpose → archive query evidence → export each representation → parse with schema → reconcile → security review → distribute**. A CSV is ready for use only when recipients know exactly what the data represents, its units, its time window, and which transformations were applied.
