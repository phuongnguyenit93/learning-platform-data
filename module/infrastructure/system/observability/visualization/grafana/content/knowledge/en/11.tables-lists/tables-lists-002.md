# Choosing Columns, Column Order, Width, and Per-Field Formatting

> **Chapter:** Tables and Lists  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Learning scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

A Time series chart answers **"when did the system change?"** well, but when you need to know **"which service has the most errors, what is its p95, which deployment is running, and where can I open supporting evidence?"**, a table is often easier to scan. However, a Table panel does not automatically know which columns matter, which columns contain sensitive data, whether `0.02` means 2% or 0.02%, or whether a long trace ID belongs at the front of the table.

This lesson guides you through designing a Grafana Table panel using a repeatable workflow: **inspect returned data → select needed fields → order columns → set widths → format each field → test when data changes**. The running example is a health table for `checkout`, `payment`, and `inventory`; extended sections show how to use Table for Loki logs, Tempo trace links, and integration with system observability dashboards.

**Learning outcomes:** Learners can tell whether data is tabular or time-series shaped, select/hide/rename/reorder columns with transformations, use field overrides for units and formatting, tune column widths to fit the screen, sort rows with proper data types, create safe data links, and diagnose broken tables even when queries succeed.

## 1. A Grafana Table Is a Data Presentation, Not a Data Source

**Table** is a **visualization** type. Data can come from Prometheus, Loki, Tempo, SQL, or compatible sources; Grafana converts results into one or more **data frames** containing **fields** (columns) and **rows**. A field has a name, data type, values, and display options.

~~~mermaid
flowchart LR
    P["Prometheus / Loki / SQL / ..."] --> Q["Query: select data"]
    Q --> F["Data frames: fields + rows"]
    F --> T["Transformations: select, join, rename, reorder columns"]
    T --> O["Field options / overrides: unit, color, width, link"]
    O --> V["Grafana Table panel"]
~~~

Example of a normalized service health table result:

| service | request_rate | error_ratio | p95_seconds | last_seen |
|---|---:|---:|---:|---|
| checkout | 125.7 | 0.024 | 0.82 | 10:20:30 |
| payment | 68.2 | 0.004 | 0.24 | 10:20:30 |
| inventory | 41.0 | 0.000 | 0.12 | 10:20:30 |

These numbers are **illustrative data only**. Read each column's meaning accurately:

- `service`: service identifier key, string type, not a quantity to average.
- `request_rate`: numeric measurement in **requests/second**.
- `error_ratio`: **0–1** ratio, e.g., `0.024` is **2.4%**, not 0.024%.
- `p95_seconds`: numeric measurement in **seconds**, `0.82` equals **820 ms**.
- `last_seen`: observation timestamp; verify whether it is a real timestamp or just a string `"10:20:30"` missing date/timezone.

Renaming a column or changing its display unit **does not turn the underlying data into a different quantity**. If a query counts total requests but the panel labels it "requests/s", the table is semantically wrong no matter how nicely formatted.

## 2. Select Columns by Operational Question, Not Every Available Field

Before opening the panel editor, write down **the table's purpose** and pick columns that help viewers take action:

| Question | Required columns | Columns to consider omitting from overview |
|---|---|---|
| Which service is at risk? | Service, 5xx ratio, p95, requests/s | Long instance IDs, low-relevance labels |
| Which deployment has errors? | Service, environment, version, error count/rate, time | Full raw pod metadata |
| Which logs aid investigation? | Timestamp, service, level, message, trace ID | Parsed fields unhelpful to human readers |
| Which dependency responds slowly? | Service/operation, duration, error status, trace link | Sensitive or overly long payload contents |
| Who should be contacted? | Service, team, runbook/link, status | Unused technical fields |

For a `Service health` overview table, a recommended layout is:

| Order | Display column name | Type/unit | Why place it there |
|---:|---|---|---|
| 1 | **Service** | Text | Viewers identify the entity first |
| 2 | **HTTP 5xx** | Percent (0.0–1.0) | Prioritize error level |
| 3 | **p95 latency** | Seconds, auto-scaled to ms when appropriate | Assess request experience |
| 4 | **Requests/s** | requests/second | Provide denominator/traffic context |
| 5 | **Last seen** | Date & time | Spot stale or delayed data |
| 6 | **Investigate** | Data link | Pivot to detail dashboard/Explore |

**Column order is cognitive order:** identity → anomaly level → context → action. For teams where traffic volume matters most, Requests/s can take priority, provided a consistent rule is kept across equivalent tables.

### One Table Should Not Cover Every Scenario

If you have to scroll horizontally across 30 columns to spot an error, the table has lost its ability to support rapid decisions. Separate a **lean overview table** from **detail tables** or link out to Explore. Fields useful only during deep investigation belong on the target dashboard, where there is space to display them and proper access controls.

## 3. Inspect Real Data Before Configuring the Table

In Grafana, create a new panel or edit an existing one; select the right data source and query. Then:

1. Run the query in **Explore** or in the panel **Queries** tab.
2. Open **Table view** (if available) to inspect row counts, field names, labels, and actual values.
3. For saved panels, use **Inspect → Data** or **Query inspector** depending on version to inspect returned data and requests.
4. Determine whether each row is a **service**, **time point**, **log event**, or **span**; do not let a service appear in 100 rows when the table is designed for "one row per service."
5. Check field types and missing values before choosing Unit, Sort, or Color.

### Distinguish Three Data Shapes

**One row per service** is the target shape for a `Service health` table:

| service | request_rate |
|---|---:|
| checkout | 125.7 |
| payment | 68.2 |

**Multiple rows per service over time** is long-format time series:

| Time | service | request_rate |
|---|---|---:|
| 10:20:00 | checkout | 120 |
| 10:20:30 | checkout | 126 |
| 10:20:00 | payment | 72 |
| 10:20:30 | payment | 68 |

To get one row per service, you need an **Instant query**, aggregation, or an appropriate transformation like **Reduce** to collapse data into a table. Do not merely hide the `Time` column and leave four rows, because that does not resolve duplicate keys.

**One row per log event** means something completely different:

| Time | level | service | message |
|---|---|---|---|
| 10:20:16 | error | checkout | payment timeout |
| 10:20:17 | info | checkout | retry scheduled |

Do not aggregate by service on a detail log table if the goal is reading individual events; in that case, **Time** and **Message** are usually more important than ratio columns.

## 4. Filter and Reorder Columns Using Transformations

Grafana offers many transformations; this lesson focuses on **Organize fields by name**, **Filter fields by name**, **Join by field**, **Merge series/tables**, and **Sort by**. Exact display names in the editor may vary slightly by version.

### 4.1. Organize Fields by Name: The Core Operation

Once the panel has properly shaped tabular data:

1. Select the **Table** visualization.
2. Open **Transformations → Add transformation**.
3. Choose **Organize fields by name** or **Organize fields** depending on version.
4. In the field list, use the **Hide/eye** toggle to drop columns you do not want displayed.
5. Use **reorder/drag** to move `service` first, followed by `error_ratio`, `p95_seconds`, `request_rate`, and `last_seen`.
6. Use **Rename** to set display labels (for example, `error_ratio` → `HTTP 5xx`).
7. Save and reload the panel/dashboard; confirm column order and names persist as intended.

**Important condition:** Organize fields by name typically applies when data comes from **one suitable query/result frame**. If multiple queries A/B/C return separate tables, you first need **Join by field** or an appropriate combining transformation; otherwise, Grafana may report that Organize fields cannot operate across multiple unmerged frames. Joining must use valid keys and cardinality—selecting Join does not automatically make it valid.

### 4.2. Filter Fields by Name: Select an Explicit Set of Fields

If results contain many technical fields, add **Filter fields by name** to keep a list such as:

~~~text
service
error_ratio
p95_seconds
request_rate
last_seen
~~~

The transformation supports matching by exact name and/or regex in supported versions. It works well across multiple formats, though regex patterns must be checked to avoid accidentally matching similar fields like `service` and `service_id`.

**Do not treat "hiding a field" as removing it from queried data.** Transformations execute after Grafana receives the data in typical execution paths. To reduce sensitive data or payload size, select only needed fields at the **query/backend source**, alongside proper access permissions.

### 4.3. Ordering Columns Is Not Sorting Rows

| Goal | Tool | Action |
|---|---|---|
| Move Service to the first column | **Organize fields** | Reorder fields |
| Move HTTP 5xx to the second column | **Organize fields** | Reorder fields |
| Put the service with highest HTTP 5xx in the first row | **Sort by** or interactive Table sort | Sort `error_ratio` descending |
| Keep only high-traffic services | Filter data by values / query filter | Filter **rows**, not columns |
| Rename `p95_seconds` to `p95 latency` | Organize fields / Display name | Change display label; does not alter meaning/unit |

In Table, viewers can **click column headers to sort interactively** depending on version. To preserve a default order in configuration that remains stable on load, use `ORDER BY` in the query if supported by the backend or the **Sort by** transformation; verify after reload. Browser-side sorting **does not necessarily** sort the full backend dataset if the query returned a subset due to limits/pagination.

## 5. Use Field Overrides to Format Individual Fields

**Standard options** apply defaults across multiple fields; **Overrides** assign specific rules to fields matching a name, regex, data type, or supported condition. For Table panels, this is where most decisions around Unit, Decimals, Display name, No value, and cell options are managed.

### Steps to Create an Override

1. Go to **Edit panel → Overrides → Add field override**.
2. Select **Fields with name** and pick the actual field, e.g., `error_ratio`; if already renamed via transformation, verify which name the matcher recognizes.
3. Click **Add override property** and set the required properties.
4. Repeat for `p95_seconds`, `request_rate`, `last_seen`, and other fields.
5. Inspect the preview after each change; verify on **a row with real data**, not only empty rows.

Some versions allow opening a menu directly from the column header or selecting a field to create an override quickly. Either way, review the **Overrides** list before saving to confirm which rules apply and check for conflicts.

### Recommended Formatting Table

| Original field | Display name | Unit | Decimals | Special rules |
|---|---|---|---|---|
| `service` | Service | None/Text | Not applicable | Keep casing and service name intact |
| `error_ratio` | HTTP 5xx | **Percent (0.0–1.0)** | 1–2 | Threshold aligned with actual SLO if defined |
| `p95_seconds` | p95 latency | **Seconds** | 1–2 depending on auto-scale | Formatter can auto-display ms |
| `request_rate` | Requests/s | **requests/second** or equivalent unit | 1 | Can use number formatting |
| `last_seen` | Last seen | **Date & time** if field is a timestamp | Depends on time format | Verify timezone |
| `trace_id` | Trace | Text | Not applicable | Link to trace only when URL/source is configured |

**Common issue:** `error_ratio = 0.024`. Choosing Percent (0.0–1.0) displays around **2.4%**. If the query already multiplied by 100 and returns `2.4`, choose **Percent (0–100)**. Never "fix" a unit mismatch by renaming the column from ratio to percent.

### No Value, Null, Zero, and Stale Data

| Raw value | Presentation to consider | What to avoid |
|---|---|---|
| Valid `0` | `0` or `0%` matching unit | Changing to "No data" |
| `null` or missing field | `—` or `No data` | Coercing to 0 without evidence |
| `NaN`, `+Inf`, `-Inf` | Warning/indicator requiring inspection | Rounding into a normal number |
| Stale timestamp | Show actual timestamp, optionally with lag info | Labeling as "current" when source stopped ingesting |

Depending on the data source and Grafana version, the **No value** field option only affects how empty values render; it does not turn an empty query result into a populated row. When a query returns zero rows, inspect the data source, time range, labels, and permissions in Explore.

## 6. Column Width: Balancing Readability and Screen Space

A table can have completely accurate data and still be hard to use if `Message` takes nearly the whole screen or `HTTP 5xx` wastes too many pixels. In a Table panel, designers can adjust **Column width** per field using the mechanisms available in their version.

### Workflow for Adjusting Widths

1. Open **Table panel → Edit**; locate **Table options** and column sizing options.
2. In **Overrides**, choose a specific field such as `service`.
3. Add the **Column width** property (if supported in field overrides for your version) and enter a suitable pixel value, such as `180`.
4. Set widths for `error_ratio` and `p95_seconds` around `120–150` px to fit headers and numbers.
5. For a `message` column, consider `320–480` px or enable **Wrap text** when appropriate; avoid turning every row into a tall paragraph.
6. Test on full-screen monitors, laptop displays, and actual panel widths. Adjust based on results.

The following numbers are **starting points to test**, not Grafana default widths:

| Column | Trial width | Reason |
|---|---:|---|
| Service | 170 px | Short-to-medium names |
| HTTP 5xx | 115 px | Short percentage values |
| p95 latency | 140 px | Number and unit |
| Requests/s | 130 px | Values with decimals |
| Last seen | 180 px | Date and time |
| Log message | 380 px | Longer text content |
| Trace | 160 px | Link/abbreviated ID |

### Auto-Sizing or Fixed Width?

- **Auto/min width:** useful when column lists change frequently and screens are wide. Depending on version, Table offers options like **Minimum column width** or **Auto size columns**.
- **Fixed column width:** useful for columns with stable meanings/lengths; creates consistent visual rhythm across panels.
- **Wrap text:** fits important message columns, though it increases row height and can make scanning many events harder.
- **Text truncation:** acceptable only if readers can still view the full value via tooltip, cell inspect, or an appropriate link.
- **Horizontal scrolling:** not an error for detail tables with many fields; however, overview tables should limit column count so critical information is not hidden off-screen.

Do not squeeze a long `trace_id` into a tiny column that breaks traceability; you can render an `Open trace` button/link while keeping the real trace ID in underlying data/detail tooltips where appropriate.

## 7. Cell Formatting: Text, Color, Thresholds, Gauge, and Sparkline

Beyond Unit, Grafana Table supports **Cell type** or per-field display options depending on version. Common types include **Auto**, **Colored text**, **Colored background**, **Gauge**, **Sparkline**, **Data links**, and specialized display modes.

| Cell type / presentation | When appropriate | What to verify |
|---|---|---|
| **Auto** | Basic text/numeric columns | Unit, decimals, and data type |
| **Colored text** | Numeric values needing threshold emphasis | Colors have documented meaning; sufficient contrast |
| **Colored background** | Risk levels that need to stand out | Do not let excessive colored cells overwhelm data |
| **Gauge** | Comparing values against meaningful min/max | Do not treat current data's min/max as business thresholds |
| **Sparkline** | Small time-series trend inside a cell | Needs time-series/sparkline-shaped data; do not invent trends from a single number |
| **Data links** | Columns navigating to dashboards or traces | Target link works, preserves time range/labels, permissions checked |
| **Other JSON/Markdown views** (if supported by version) | Complex content fields | Security, rendered output, and readability |

### Threshold Colors vs. Service Identity Colors

For `error_ratio`, you might design:

- Normal level: neutral background.
- Above warning threshold: warning color.
- Above critical threshold: critical color.

Thresholds must come from **actual SLOs or operational rules**, not arbitrary `1%` or `5%` values that flag every service as failing. If a dashboard uses fixed colors to identify services in Time series charts, **the Table's HTTP 5xx column can still use threshold colors**; clearly indicate that cell colors represent **status**, not service color codes.

### Value Mappings

If you have a status column like `health_code`:

| Raw value | Display text |
|---|---|
| `0` | OK |
| `1` | Warning |
| `2` | Critical |
| `null` | Unknown |

Configure **Value mappings** on `health_code` so readers understand it. Verify that it is genuinely a **defined status code**, not an ordinary numeric metric that happens to equal 1. Value mappings change only **presentation**, not backend access permissions or data types.

## 8. Row Sorting, Pagination, and Result Limits

Sorting rows usually answers **“which entity should I look at first?”**. For a service health table, you might pick **descending by HTTP 5xx**, or **p95 latency** when investigating slowness.

### Type-Safe Sorting

| Values | If numeric | If converted to string |
|---|---|---|
| 2, 10, 100 | 2 < 10 < 100 | May sort lexicographically as 10, 100, 2 |
| 0.01, 0.2 | 0.01 < 0.2 | May break with commas, `%` signs, or mixed formatting |
| Timestamp | Chronological order | Differently formatted date strings may sort incorrectly |

**Keep numeric data as numbers** and set Unit so Grafana renders `%`, `ms`, or bytes. Do not concatenate `"2.4%"` directly in SQL/transformations if you still expect reliable numeric sorting.

### Pagination and Limits

- **Table pagination** (if enabled) splits rows into pages in the UI; it does not automatically mean the backend was queried for only one page of rows.
- If a SQL query has `LIMIT 100` or Loki hits a log line limit, the table only holds **the returned subset**. Sorting 100 loaded rows will not find the largest row across unqueried data.
- If you need **Top 10 services** by error count, perform the appropriate aggregation/sort/limit **at the source** whenever possible; use Table to display and interact with the result.
- Measure query duration, row count, and payload size when a table holds thousands of log lines or large fields.

Never rely on hiding columns, pagination, or background colors to limit sensitive logs already sent by the backend. Filtering to the right scope at the source is always the priority for controlling load and data exposure.

## 9. Complete Prometheus Example: Service Health Table

**Goal:** One row per service showing requests/s, HTTP 5xx ratio, and p95 latency. This example assumes Prometheus has counter `http_requests_total` with labels `service, env, status` and classic histogram `http_request_duration_seconds_bucket` with labels `service, env, le`. Verify actual metrics and labels in **Explore** before using.

### 9.1. Prepare the Queries

**A — Requests/second:**

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging"}[$__rate_interval])
)
~~~

**B — HTTP 5xx ratio (0–1):**

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging",status=~"5.."}[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{env="staging"}[$__rate_interval])
)
~~~

**C — p95 latency in seconds:**

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{env="staging"}[$__rate_interval]
    )
  )
)
~~~

In the panel editor, set Prometheus queries to **Instant** and **Format = Table** (or equivalent option), because an overview table needs **one value at the evaluation timestamp** per service rather than hundreds of historical points. This differs from Time series panels that use **Range queries**.

### 9.2. Inspect Results Before Joining

Each query result usually has a `service` field, a numeric value, and possibly `Time` or other metadata. Actual field names—such as `Value #A`, `Value #B`, or `Value`—depend on Grafana and data format; **check Inspect → Data** rather than assuming all versions name them identically.

When A/B/C return separate tables, you can use **Join by field** on `service` to produce one row per service, provided **each query has only one row per service** at the same evaluation timestamp. If labels like `instance` or `route` remain, aggregate down to the `service` key first.

**Important note on missing data:** Prometheus may **omit 5xx series** for services that had no 5xx status series in the window. When joining results, the join type (inner/outer) can drop the whole service or produce null in `error_ratio`. Do not blindly set `null = 0%` just to fill rows. Verify the data retrieval semantics/zero fallback logic before deciding how to display it.

### 9.3. Configure Transformations

1. Add **Join by field**, choose key `service` and a join type suited to retaining services missing data in one query.
2. Verify after joining: one row per service, three numeric columns corresponding to A/B/C; if rows multiply, go back and check labels and join keys.
3. If duplicate time/label fields remain unnecessarily, use **Organize fields by name** to hide them; keep `service` and the target metrics.
4. Use Organize to rename fields A/B/C to `Requests/s`, `HTTP 5xx`, `p95 latency` matching the actual results, then order them **Service → HTTP 5xx → p95 latency → Requests/s**.
5. Use Overrides to set Unit/Decimals respectively: percent 0–1, seconds, requests/second.
6. Test Sort by `HTTP 5xx` descending and verify real numeric values are sorted rather than formatted strings with `%`.
7. Save the dashboard and test changing the time range, service variable, or simulating missing data in one query.

**Timing caveat:** Instant queries return one value at the evaluation timestamp, yet `rate()` still calculates over a **lookback window**; thus "current" does not mean a single request at that exact microsecond. If learners need hour-by-hour historical comparisons, use Range queries and redesign grouping/reducing rather than silently reusing an Instant table.

## 10. Loki Example: Incident Log Table and Trace Column

A log table has a different goal than a health table. Suppose Loki stores JSON logs for checkout such as:

~~~json
{
  "level": "error",
  "service": "checkout",
  "message": "payment timeout",
  "trace_id": "abc123",
  "latency_ms": 950
}
~~~

This is **illustrative JSON**, not logs produced by a real system. Example LogQL query:

~~~logql
{service="checkout",env="staging"} | json | level="error"
~~~

To build a Table from logs:

1. Verify the Loki query returns data for the right time range and labels. In many versions, initial results arrive in logs format; you may need **Format Table** or the **Extract fields** transformation to break JSON contents into fields.
2. Inspect actual fields in **Inspect → Data**: timestamp, message, level, trace_id, latency_ms, and other labels.
3. Select columns **Time → Level → Service → Message → Trace**, optionally adding `Latency (ms)` if properly defined.
4. Sort **rows by Time descending** so the newest logs appear first, keep Message relatively wide, and consider Wrap text.
5. On `trace_id`, configure a **Data link** to Tempo/Explore or an investigation dashboard accepting a trace ID parameter if supported; test opening a **real** trace ID.
6. Show only necessary information; avoid putting tokens, session IDs, personal data, or full sensitive payloads onto operational tables.

**A Data link is not a trace join:** the link opens another investigation view when Tempo actually stores that trace and the user has permission. A trace ID found in logs may not be found in Tempo due to sampling, TTL/retention, or pending ingest.

### Safety Rules for Links

- Use accurate organization dashboard/Explore URLs and pass **only required parameters**; avoid injecting secrets, raw log messages, or sensitive strings into URLs.
- For links referencing other columns, use the **Data links variables** syntax supported in your Grafana version; test interpolation when field values contain special characters.
- Viewers must have permissions on the target dashboard and data source; **hiding the trace ID column** does not enforce access control.
- If multiple logs share the same trace ID, those rows are still distinct events; do not deduplicate solely by trace ID if doing so drops critical timestamps/messages.

## 11. Common Mistakes and How to Fix Them

| Symptom | Likely cause | How to check and fix |
|---|---|---|
| Organize fields reports unsupported | Panel has multiple separate queries/tables | Join/merge into an appropriate single frame before organizing |
| One service appears in multiple rows | Range query returns multiple timestamps or join key is not unique | Switch to Instant or Reduce; check labels and join keys |
| Table only shows services with 5xx | Inner join drops services lacking error series | Use outer join/check missing data; do not coerce null to 0 arbitrarily |
| `0.024` displays as `0.024%` | Selected 0–100 percent unit instead of 0–1 | Pick the right unit or adjust query, verify 2.4% |
| p95 shows `0.82 ms` | Query returns seconds but field is set to milliseconds | Select seconds; do not multiply/divide by 1000 arbitrarily |
| Sorts as 10, 100, 2 | Field is a string rather than a number | Keep numeric type, format via field options |
| Changing width leaves column too narrow | Override does not match field, auto-sizing/viewport intervenes | Check field name, Column width, panel size, and wrapping |
| Time column disappears from log table | Filter/Organize accidentally hid the time field | Re-enable Time, verify timestamp and sort |
| Renaming column breaks colors | Override matcher targets old name | Inspect field name vs. display name and update matcher |
| Table is empty while Explore has data | Different data source, time range, query format, or transformations | Compare queries, disable transformations step by step |
| Table is slow and sluggish to scroll | Too many rows, long fields, heavy cell rendering | Filter/aggregate/limit at source, reduce columns/cell effects |
| Trace link opens wrong target or trace not found | Uninterpolated link, wrong target data source, sampling/retention | Check ID, URL, permissions, Tempo data |
| Hidden field is still queryable | Transformation/override only changes display | Enforce permissions and filtering at the source |
| Table presents very old data as current | Query/ingest lag, missing timestamp column | Display Last seen, verify real timestamps |

### Troubleshooting Sequence

**Underlying query → row count and field types → transformations → column order → field overrides → cell type/width → sorting/links → target permissions and data.**

If a column disappears, disable transformations/overrides one by one first to pinpoint where the field was dropped. If a value looks wrong, check **raw data** in Explore before tweaking colors or decimal places.

## 12. Comprehensive Lab: Designing a Service Health Table

**Context:** The SRE team wants an overview table on a Grafana dashboard showing HTTP status for three services and an investigation path when a service misbehaves. The lab provides Prometheus; Loki/Tempo are used if data is available.

### Part A — Produce Table Data

1. Select the Prometheus data source and verify existing metrics in the real environment. If they differ from `http_requests_total` or `http_request_duration_seconds_bucket`, record valid metric/label names.
2. Create queries A/B/C as in Section 9 using **Instant + Table**.
3. Inspect fields and verify how many rows exist per service. Record an example raw value of `error_ratio` and `p95_seconds`.
4. If multiple frames exist, Join by field `service` after confirming unique keys; do not proceed if rows multiply.

### Part B — Select, Order, and Size Columns

5. Use **Organize fields by name** to keep `service`, requests/s, HTTP 5xx, p95; add Last seen if a useful timestamp exists.
6. Rename for immediate operator clarity and order **Service → HTTP 5xx → p95 latency → Requests/s → Last seen**.
7. Configure Column width using a trial sizing table, reviewing on both a laptop screen and a full dashboard display.
8. Enable descending sort by HTTP 5xx and verify order against real numeric values; verify again after refresh.

### Part C — Format and Validate

9. Override Unit for ratio (0–1), latency (seconds), and request rate. Set Decimals appropriately so viewers can distinguish 0.1% from 1%.
10. Use Colored text/background for HTTP 5xx **only if** clear lab/SLO thresholds exist; document the thresholds and their meaning.
11. Pick a row without 5xx data or use suitable test data to distinguish null from 0.
12. Change the time range and `service` variable if present; confirm column names, widths, overrides, and sort are preserved.
13. If Loki is available, create a log Table from a valid JSON query with a wide Message column and Time/Level first.
14. If trace IDs and Tempo exist, configure a valid data link and test opening a matching trace; if missing, explicitly note the missing pipeline/configuration.
15. Save the dashboard, reload, and capture evidence; if managed by provisioning, save changes back to the agreed configuration source.

### Evidence Submission Table

| Evidence | Acceptance criterion |
|---|---|
| Query and source results | Columns have correct types and quantities; one row/service where needed |
| Field list before/after | Clear record of which fields were hidden, renamed, reordered |
| Service Health table | Includes Service, HTTP 5xx, p95, Requests/s; clean layout |
| Column widths | Tested in actual dashboard frame; no important values truncated |
| Unit/Decimals | Ratio and latency render with accurate scale/units |
| Sort | High-error services ordered logically by numeric values |
| Missing data | Null, 0, and empty queries are not confused |
| Data link (if source exists) | Opens accurate target and respects permissions |
| Post-reload check | Columns, order, overrides, and widths remain intact |

### Self-Assessment Questions

1. Why is **reordering columns** not the same as **sorting rows**?
2. Two Prometheus queries both have a `service` column, yet each returns separate rows. Why might Organize fields fail immediately?
3. What happens when joining two tables where each has multiple rows for the same `service`?
4. If a query returns `0.024`, which Unit must you pick to display **2.4%**?
5. Field `p95_seconds` returns `0.82`. Which Unit choice displays the true meaning properly?
6. Why shouldn't you append `%` directly onto numeric values before sorting?
7. If `trace_id` is hidden via Organize, does that guarantee the data is neither queried nor exposed via Inspector?
8. A table displays 100 rows after a query limit. Can you conclude those are the top 100 rows system-wide?
9. When viewers cannot read long Messages, which width, wrap, or drill-through options should you consider?
10. Why is `null` data for a service missing a 5xx series insufficient to conclude a 0% error ratio?

## 13. Table Design Checklist for Operational Dashboards

1. **Define the question:** what entity and quantity does each row and each column represent?
2. **Inspect data frames:** row count, field names, types, timestamps, labels, nulls, and key uniqueness.
3. **Choose useful columns:** identity column first, then anomaly level, context, and action.
4. **Order columns with transformations:** use Organize fields on properly combined data; distinguish clearly from row sorting.
5. **Set clear names and units:** keep numbers numeric, and ensure percentages and durations match their scale.
6. **Format per field using overrides:** Unit, Decimals, No value, mappings, thresholds, and cell type aligned with the goal.
7. **Tune practical widths:** avoid truncating critical info or forcing excessive horizontal scrolling on overview tables.
8. **Verify sorting, limits, and performance:** draw conclusions only about the dataset actually queried.
9. **Keep investigation links valid:** logs/traces/data links must preserve context, data source, and proper permissions.
10. **Test under change:** vary time range, variables, missing data, screen sizes, and dashboard/provisioning syncs.

**Final principle:** In Grafana, a good table is not the one with the most columns. It is the one that **selects the right data, places columns in the right order, uses readable widths, formats semantically accurately, and guides viewers to the next piece of evidence**. When tables combine Prometheus metrics, Loki logs, or links to Tempo traces, every display choice must preserve data integrity without substituting for source-level access control.

### Official References

- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
