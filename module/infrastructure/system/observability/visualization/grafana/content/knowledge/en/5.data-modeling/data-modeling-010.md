# Identifying data types incompatible with the selected chart

A query succeeds in **Grafana Explore**, returning many data rows without errors, yet on the dashboard the **Time series** panel is blank, **Gauge** shows no value, or **Stat** renders text instead of a number. This is not necessarily caused by Prometheus, Loki, or Tempo disconnecting. A frequent cause is that **the data type or data frame structure does not meet the requirements of the selected visualization**.

This lesson belongs to the **Data Modeling** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Within the scope of designing dashboards using metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible backends, learners must know how to trace query results, inspect fields and transformations, pick appropriate panels, and verify via **Explore, Inspect → Data, Query inspector**. Those practices also underpin variables, signal linking, permissions, and provisioning when dashboards enter production use.

After this lesson, learners can:

1. Distinguish **empty-data query** issues, **incompatible field type** issues, and **panel data-shape mismatch** issues.
2. Recognize `time`, `number`, `string`, `boolean` field types, labels, and `null` values in data frames.
3. Identify which fields/shapes a visualization requires before modifying queries or transformations.
4. Resolve common scenarios: numbers stored as strings, timestamps stored as text, series collapsed losing labels, log line queries fed into Time series, and traces fed into numeric panels.
5. Verify fixes against real data without masking issues by replacing *No data* with 0.

## 1. Getting it right: data type, data shape, and semantics

When saying “incompatible data type”, check **three distinct aspects**.

| Aspect | Question to answer | Bad example |
|---|---|---|
| **Field data type** | Are each field's values time, number, string, or boolean? | `latency_ms` column has values `"120"`, `"250"` typed as *string* |
| **Data shape** | How many fields, frames, rows; are there a time axis, numeric fields, and grouping keys? | Time series panel receives a table with only `service` and `count`, no time field |
| **Semantic meaning** | Does data actually represent the quantity stated in the panel title? | Cumulative counter labeled “requests/second” without `rate()` |

A query can have the right numeric type yet **wrong semantics**: plotting raw `http_requests_total` as “RPS” produces a monotonically rising line even though Time series renders normally. Conversely, a valid list of logs is unsuitable for Time series because the core payload is **text lines**, not numeric series.

### 1.1. Where do data frames sit in the display flow?

Grafana receives results from data source plugins as one or more **data frames**. Each frame has **fields** with names, types, and value arrays; fields can carry labels, config, and metadata. Transformations can modify frames before the visualization receives them.

```mermaid
flowchart TD
    A["Prometheus / Loki / Tempo / compatible source"] --> B["Query + response"]
    B --> C["Data source plugin"]
    C --> D["Data frames: fields, types, values, labels"]
    D --> E["Transformations (if any)"]
    E --> F{"Structure compatible with visualization?"}
    F -->|Yes| G["Field options + panel render"]
    F -->|No| H["Blank panel, missing field, type error, or confusing output"]
    H --> I["Inspect Data / Query inspector"]
    I --> J["Fix query, transform, field options, or switch panel"]
    J --> F
```

The diagram shows the **logical flow**. Representations like traces use specialized data structures/metadata; do not assume every backend response is a simple table with `Time` and `Value`.

### 1.2. Minimal example of field types

Suppose a post-query data frame contains the table:

| timestamp | service | latency_ms | success |
|---|---|---:|---|
| `2026-12-08T03:00:00Z` | checkout | `"120"` | `true` |
| `2026-12-08T03:01:00Z` | checkout | `"250"` | `false` |

If the plugin reports both `timestamp` and `latency_ms` as **string**, characters resembling times/numbers may not be used by Grafana as time/number. The `success` column may be boolean; `true` does not automatically equal 1 successful request without conversion and aggregation rules.

Distinguish **text that looks like a number** from a **number-typed field**, and **strings that look like timestamps** from a **time-typed field**. You cannot confirm types merely by reading text in a table; check field metadata and data in Inspect mode.

## 2. Which visualization needs which data shape?

The table below describes common requirements. Exact behavior depends on Grafana version, plugin, and query mode.

| Visualization | Suitable data | Signs of mismatch | Usually reasonable action |
|---|---|---|---|
| **Time series** | One time field and at least one numeric field; optionally multiple series/frames | Only strings, missing time, time parsed as text | Provide proper time + value axes or pick another panel |
| **Stat** | One value field, usually numeric, with clear reduction; text in some cases | Running *Mean/Max* on strings; wrong field selected | Pick numeric field, convert type safely, specify reduction |
| **Gauge** | Numeric value with meaningful min/max range | Field holds only text or unconverted booleans | Produce semantically valid numbers, set unit and bounds |
| **Bar chart** | One category or time field plus one or more numeric fields | Missing numeric field, category string chosen as value | Keep grouping key and numeric field; consider Table for details |
| **Pie chart** | Numeric values representing parts/categories; parts and total consistently defined | Log lines or string lists instead of aggregated values | Aggregate counts/rates before plotting |
| **Table** | Many field types and table shapes | Few type errors, though joins/sorting can still be wrong | Inspect intermediate data, labels, and nulls |
| **Logs** | Log records with timestamp/body and suitable labels/metadata | Passing metric count results when wanting to read log text | Use log query and appropriate Logs/Explore panel |
| **Trace view** | Trace with spans, parent–child links, timing/attributes | Passing numeric series or log tables instead of traces | Use Tempo trace result or trace-returning query |
| **Heatmap** | Distribution/bucket data or values matching heatmap math | Passing raw log text or scalar lacking desired distribution | Compute histograms/buckets or change representation |

A dashboard can use both **Time series** and **Table** on numeric data. Choosing a visualization also depends on the user's question:

- “**When** did errors rise?” → Time series over time.
- “**How many** errors are in the current window?” → Stat with right aggregation/reduction.
- “**Which** service has the highest errors?” → Bar chart or Table grouped by service.
- “**What** do the errors say?” → Logs.
- “**Which spans** did the request traverse?” → Trace view.

**Switching panels never fixes source data.** If a time range has no series, changing Time series to Gauge will not create new samples.

## 3. Common symptoms when fields mismatch the panel

| Symptom | Suspected cause | First check |
|---|---|---|
| Time series reports missing time field or draws no lines | Query returns table without time field, or timestamp is string | Inspect → Data: name, type, and values of time |
| Time series has time axis but no numeric lines | No numeric field; values are strings; numeric field dropped by transform | Check fields before/after transformations |
| Stat shows text or cannot compute Mean | Selected text field, boolean, or missing numeric field | Select right field; check reduction type |
| Gauge is empty while Table has rows | Value column is text or structure has only labels | Check field type, not just displayed characters |
| Legend shows all `Value`, missing service names | Labels collapsed/dropped, display name omits labels | Check PromQL `by (...)` and field labels |
| Post-join table loses rows | Mismatched join keys, non-overlapping times, incompatible key types/values | Check both input frames, key types, and join mode |
| A column has `null` after merge | Missing value at that row or join found no partner | Separate missing from 0; check timestamps |
| Logs panel does not show expected log lines | Query is a LogQL metric query instead of log stream, or no log lines | Check query type and output in Explore |
| Trace view cannot render waterfall | Output is not trace/spans expected by the panel | Open a known trace ID in Tempo/Explore |
| Panel shows “No data” though query succeeded | No series in time range or incompatible format | Inspect raw response and data frames |

Symptoms **do not diagnose a single unique cause**. For example, a blank Time series can also result from a variable filtering the wrong label or an account lacking permissions. Check layer by layer before editing.

## 4. Ordered diagnostic workflow that minimizes bias

The following workflow avoids randomly swapping chart types without knowing which step broke the data.

### Step 1 — Confirm data source and query results

Open **Explore**, pick the right Prometheus/Loki/Tempo source, and run the panel's query with the **exact same time range, variables, and query mode**. Check:

- Did the backend respond successfully?
- Does the response contain data in the selected range?
- Does the query return metrics, log lines, log metrics, or traces?
- Which fields/labels carry the information to display?

For Prometheus, you can test:

```promql
vector(1)
```

This tests basic PromQL execution; it does not prove application metrics exist. Next check a real metric like `up` or a service counter.

### Step 2 — Compare the panel's actual query

In the panel, open **Inspect → Query** or **Query inspector** (menu name varies by version), and verify:

- Query after Grafana interpolates variables/macros, if provided by the inspector.
- Query type **instant/range** and output format.
- Start/end times, query interval, max data points.
- Data source UID, ref IDs like `A`, `B`, and backend error codes.

If Explore shows series yet the panel is empty, the cause may lie in **query context**, not data type yet.

### Step 3 — Inspect data frames in Inspect → Data

Open **Inspect → Data** (depending on version, toggles show pre-/post-transformation views). Record:

1. How many **rows** and **fields** does the frame have?
2. Which time field actually has type **time**?
3. Does the value field have type **number** or **string**?
4. Are labels attached to fields or converted to columns?
5. Are there `null` rows, missing series, or renamed columns?
6. How many frames exist—one or many? Do queries `A` and `B` share matching keys?

**Table is a great inspection tool**, yet Table rendering numbers as text does not prove the field became a number.

### Step 4 — Isolate the transformation dropping fields

If the panel uses:

```text
Query A + Query B
    → Labels to fields
    → Join by field
    → Organize fields
    → Convert field type
    → Visualization
```

Inspect results after each step or disable transformations one by one. For instance:

- After **Labels to fields**, was the `service` label turned into a column?
- After **Join by field**, was data dropped due to mismatched time or service?
- After **Organize fields**, was a required numeric field hidden?
- After **Convert field type**, did some values fail to parse and become null?

Do not add a **Reduce** transformation just to force Stat to appear before understanding the initial data series.

### Step 5 — Check field options and visualization

If time and numbers are already valid, check:

- Is the visualization targeting the right fields?
- Do field overrides hide series or alter units?
- Are time axis, min/max, reduction, and value mappings appropriate?
- Is the raw value's unit seconds, milliseconds, 0–1, or 0–100?
- Does null-handling policy mask missing-data gaps?

### Step 6 — Verify after fixing with a repeatable test

Run the same time range/query before and after, recording row/series counts, field types, and sample values. If the dashboard supports incident response, test under **actual operator permissions**; data source or RBAC errors can also appear as blank panels.

## 5. Example 1: numbers returned as strings

Suppose an SQL-compatible data source returns:

| time | service | request_count |
|---|---|---|
| 10:00 | checkout | `"120"` |
| 10:01 | checkout | `"135"` |
| 10:02 | checkout | `"142"` |

`request_count` looks numeric, yet the response declares type **string**. Time series or numeric statistics may fail to use this field as intended.

### How to verify

In Inspect → Data, check the `request_count` field. Do not rely on Table showing `"120"` like a number: some UIs strip quotes when rendering.

### How to fix

Prefer fixing **in the query or backend** so values are numeric at the source. For compatible SQL, conceptual example:

```sql
SELECT
  event_time AS time,
  service,
  CAST(request_count AS DOUBLE PRECISION) AS request_count
FROM service_metrics
ORDER BY event_time;
```

Type names in `CAST` vary by DBMS; adjust to your actual dialect and schema. When query/backend cannot be changed yet, consider **Convert field type → Numeric** in Grafana if values follow clean conversion rules.

**Do not convert blindly:** `"1,250"` may use a comma as thousands separator or decimal separator depending on locale; `"N/A"` is not a number; `"123 ms"` is a string with a unit suffix. Clean/normalize at the source or specify exact parsing and invalid-value handling before converting.

### Why does Table still display fine?

Table can display text; Gauge and many numeric reductions require number type. **A panel “having rows” does not mean “having usable numeric data”.**

## 6. Example 2: timestamps are text or wrong unit

Suppose the backend returns:

| ts | latency_seconds |
|---|---:|
| `"2026-12-08T03:00:00Z"` | 0.120 |
| `"2026-12-08T03:01:00Z"` | 0.150 |

The `ts` field looks like an ISO timestamp yet can still be **string**. Time series needs a properly recognized time axis.

### How to fix

- Prefer returning timestamps as **time** via proper query/plugin configuration.
- If the source lacks support, use **Convert field type → Time** with an explicit date/time format, then inspect parsed values.
- Check **timezone**: `Z` indicates UTC; strings without a timezone can be parsed differently across sources/parsers.
- For numeric Unix timestamps, know whether raw numbers are **seconds** or **milliseconds**. Wrong units shift data to the wrong year or outside the time range; convert appropriately per plugin capabilities.

Example:

| Value | Correct interpretation |
|---|---|
| `1765162800` | Unix timestamp in **seconds** |
| `1765162800000` | Same instant in **milliseconds** |

This illustrates a 1,000x unit difference; always cross-check against real source timestamps rather than relying solely on digit length.

**Note:** changing timezone only shifts how instants are interpreted/displayed; never “shift” timestamps to another hour to mask a parsing bug.

## 7. Example 3: Prometheus returns valid series yet panel lacks expected structure

Suppose the application exposes counter `http_server_requests_total` with labels `service` and `status`.

### 7.1. One total line or multiple lines by service?

Query A:

```promql
sum(
  rate(http_server_requests_total[$__rate_interval])
)
```

This query returns **one aggregated series** over time. If the panel needs to distinguish each service, the `service` label is no longer present to split lines.

Query B:

```promql
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

Query B keeps one series per `service` label value. Data may arrive in one or multiple frames depending on plugin/format, while Time series can use labels for legends and distinct lines.

**You cannot use Labels to fields to recover `service` after `sum()` removed it.** When data loses identity inside the query, fix the query.

### 7.2. Instant query missing time series

A Prometheus **Instant** query returns one value at evaluation time, suiting Stat or Table, whereas Time series needs points over a range to show trends. If the goal is “how did error rate change over the last hour”, use a **Range query** with a fitting time range.

Illustrative 5xx ratio query:

```promql
100 *
sum by (service) (
  rate(http_server_requests_total{
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

The query returns **percentage** if metrics and labels match total requests and 5xx definitions. Set the 0–100 percent unit, not the 0–1 ratio unit. Queries can lack data when denominators have no series or traffic is 0; that is a **semantics and data** issue, not purely a field type issue.

### 7.3. Counters and rates are both numbers yet not equivalent

`http_server_requests_total` is a cumulative count. `rate(http_server_requests_total[5m])` is the average per-second rate of change over a 5-minute window. Both can render on Time series, yet only one answers “how many requests/second”.

When reviewing panels, inspect both **field type** and **the calculation producing the field**.

## 8. Example 4: Loki log lines are not numeric series

A log lines query:

```logql
{service_name="checkout"} |= "timeout"
```

Results contain timestamps, message lines, and labels. This suits **Logs visualization** or Explore log mode, not a numeric requests/second series.

To get **timeout log count per 5-minute window**, use a numeric query:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

`count_over_time()` returns **matching line count per window**, plottable in Time series over time. It is not logs/second. For logs/second, use LogQL `rate()`:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

| Question | Suitable query/format | Suitable visualization |
|---|---|---|
| “What did the logs report?” | Log stream query with timestamp and line | Logs/Explore or Table |
| “When did timeout log counts rise?” | LogQL metric query `count_over_time()` | Time series |
| “Is the timeout log rate rising?” | LogQL metric query `rate()` | Time series or Stat with reduction |

Label `service_name` must be an actual label ingested by Loki. If the source uses `app` or another name, the query may return *No data* despite valid syntax.

### When should log text be turned into numbers?

Do not extract an arbitrary string and cast it to number. For example, `"HTTP 500"` contains 500, yet that is a **status code**, not a request count. To plot error frequency, **count records matching a condition**; to plot latency, parse the actual duration field and unit. Casting text to numbers without clear definitions produces wrong charts that look valid.

## 9. Example 5: Tempo trace waterfall is not a numeric Time series

A trace is a collection of spans with parent–child links, start times, durations, services, operations, and attributes. Query Tempo by trace ID or TraceQL, e.g.:

```traceql
{ resource.service.name = "checkout" }
```

Search results return matching traces; open one to inspect the span waterfall. A concrete trace might depict:

```text
trace_id: 9b08a82b7b754b1dbdd0c19ff1d04af2
checkout POST /pay    ─────────────────── 420 ms
  checkout validate   ───── 65 ms
  payment authorize        ─────────── 230 ms
    db query                  ─── 48 ms
```

**Trace view** is the right visualization to understand span relationships. You cannot feed this structure into Gauge/Time series by default for a single representative number, because you must first specify **which span, which field, and which aggregation**.

If the goal is a **p95 latency trend over time**, you need instrumented metric series or trace-derived metrics (span metrics) with suitable queries and data sources. Merely connecting Tempo and having a few traces **does not automatically** create a p95 metric.

If the goal is investigating failed requests, keep Prometheus metric panels, use Loki to find trace IDs in logs, and open the Tempo trace via data links. That is **correlating across data types**, not forcing everything into one field type.

## 10. Long, wide, and multi-frame shapes: valid types can still have the wrong shape

Suppose we have requests/second for two services:

**Long format:**

| time | service | rps |
|---|---|---:|
| 10:00 | checkout | 25 |
| 10:00 | payment | 18 |
| 10:01 | checkout | 30 |
| 10:01 | payment | 19 |

**Wide format:**

| time | checkout_rps | payment_rps |
|---|---|---:|
| 10:00 | 25 | 18 |
| 10:01 | 30 | 19 |

Both have time and numbers, yet not every visualization handles them identically. In long format, `service` is a grouping field; **Partition by values** or an equivalent transformation may be needed to plot multiple series. In wide format, each service already has a numeric field.

Prometheus can also return **multiple independent frames**, each containing time + value and series labels. Time series can generally plot multiple frames without joining.

### 10.1. Do not join on time when timestamps are misaligned

Suppose query A has points `10:00:00`, `10:00:15`; query B has `10:00:05`, `10:00:20`. **Join by field** on exact time may match zero rows even though both series reflect the same period.

Choose handling based on the goal:

- Perform aggregations/divisions in the backend when feasible.
- Align both queries to agreed intervals or resampling methods.
- Fill/interpolate only when measurement semantics permit.
- For per-service tables, consider **instant queries** or consistent reductions before joining on `service`, avoiding joins on incompatible timestamps.

**Do not auto-fill 0** just to make a Table look complete: an unmeasured point is not proof the true value was 0.

### 10.2. Transformations themselves can introduce type mismatches

Common pitfalls:

- **Organize fields** hides numeric or time fields required by the panel.
- **Convert field type** turns numbers to text, or fails string parsing.
- **Reduce** collapses multiple timestamps into one value, making trends disappear.
- **Labels to fields** changes shape so the visualization picks the wrong field.
- **Join by field** empties results because join keys do not match.
- **Add field from calculation** computes ratios on fields with mismatched units or missing denominators.

Because transformations execute sequentially, good diagnostics **inspect the data frame after each transformation** before concluding the panel does not support the data.

## 11. Choosing how to fix: fix query, convert type, or switch visualization?

There are three groups of fixes, each suited to a different cause.

| Situation | Priority | Why? |
|---|---|---|
| Returned data is text yet holds standardized measurements | Fix schema/query to return **number**, or convert with verification | Right type enables statistics and plotting |
| Timestamp is string | Return proper **time** from plugin/query, or parse time safely | Time series needs meaningful time |
| Query returns logs yet user needs errors over time | Write a **LogQL metric query** aggregating logs | Semantic shift, not just type |
| Query returns traces yet user wants span hierarchy | Choose **Trace view** | Preserves trace hierarchy |
| Need p95 latency from traces | Use valid metrics/derived metrics | Cannot derive p95 from a few isolated spans |
| Panel has multiple series yet lost service names | Retain label in query, fix display name | Labels may have been collapsed at backend |
| Stat shows wrong “current value” | Check **Instant vs. Range** and reduction | Last/mean/max carry different semantics |
| Join produces nulls/dropped rows | Fix keys/interval/join strategy | Not simply a string vs. number error |
| Users need to read detailed events | Choose **Table/Logs** | Not every dataset needs a chart |
| Types and shape are right yet display unit is wrong | Fix **field unit/override** | No need to transform source data |

### 11.1. Priority rule

1. **Fix at source/query** when the issue is correctness, unit, grouping, or aggregation logic.
2. **Use transformations** when data is accurate and only needs restructuring for the panel, e.g., renaming fields, turning labels into columns, or well-defined reductions.
3. **Change visualization** when the data type and user decision fit another panel better.
4. **Fix field options** when data and shape are already right, needing only presentation, unit, or display adjustments.

Avoid editing multiple layers simultaneously, as that can turn a simple bug into a complex, hard-to-verify configuration.

## 12. Incident investigation scenario: panel shows “no data” after a query edit

The operations team has dashboard `Checkout Operations`. Previously, a Time series panel plotted error log counts per minute from Loki. After a dashboard author edited the query to read log messages, the panel went blank.

**Old query:**

```logql
sum(
  count_over_time(
    {service_name="checkout"} |= "error" [1m]
  )
)
```

The old query returned numeric series counting error logs in 1-minute windows—data suited to Time series.

**New query:**

```logql
{service_name="checkout"} |= "error"
```

The new query returns log lines, helpful for reading error messages. Keeping the Time series panel with old settings leaves no numeric series in the output.

### Remediation workflow

1. Open Loki in Explore, run both queries over the same time range, and compare **result types**.
2. Inspect the old panel's Inspect → Data to verify whether numeric/timestamp fields still exist.
3. Clarify goal: do responders need **error count trends** or **individual log lines**?
4. For trends, revert the Time series panel to the metric query. For reading logs, add a Logs panel or link to Explore with the log-lines query.
5. If both are needed, keep **two panels or one panel + drill-down link**: Time series to spot when spikes happen, Logs to inspect root cause.
6. Test across ranges with and without logs, and under accounts with Loki read permissions.

**Lesson from the scenario:** same data source, same labels, and same time range, yet **changing query result format** alters the fields delivered to the visualization. A blank panel may indicate a query was legitimately changed for another purpose; adjust panel design to match the intended output.

## 13. Hands-on lab: intentionally create and fix mismatches

**Prerequisites:** permission to view/create panels in Grafana and a working Prometheus data source. Loki/Tempo parts are optional extensions when the environment has live data. No extra config files are needed.

### Part A — Verify time + number data

1. Open Explore, pick Prometheus, and run:
   
   ```promql
   vector(1)
   ```

   Inspect the output. This checks query capability, not a real time series.
2. If the `up` metric exists, run a range query:
   
   ```promql
   up
   ```

   Choose a time range with active scrape targets and view labeled series.
3. Create a Time series panel with `up`, identifying time field, numeric field, and series labels in Inspect → Data.
4. Switch to Stat and toggle reductions like *Last* and *Mean*. Note why the summary number changes.
5. Test Instant/Range modes if available and compare point counts before/after; note the active query mode.

**Evidence to record:** data source name, query, time range, series count, field types, and verified values. If `up` is absent, note why and substitute another real metric.

### Part B — Intentionally drop grouping

1. Pick a real counter with a service label or another grouping label.
2. Query `sum by (service) (rate(...[5m]))` preserving labels if that metric and label exist.
3. Replace with `sum(rate(...[5m]))` and observe series/label counts.
4. Check whether **Labels to fields** can recover service names once `sum()` collapsed them.
5. Revert to the label-preserving query and verify legends.

The `...` in steps 2–3 is a **placeholder for an actual metric**, not literal PromQL.

### Part C — Test two Loki data types

If Loki has active log streams:

1. Run log query `{service_name="checkout"} |= "error"`, or substitute a real label.
2. Inspect timestamps, log messages, and labels.
3. Run metric query `sum(count_over_time({service_name="checkout"} |= "error" [5m]))`.
4. Compare fields and test Logs visualization vs. Time series.
5. Explain why the second query produces plottable numbers while the first suits reading log lines.

### Part D — Check transformations

1. On a panel with multiple frames/series, open the **Transformations** tab.
2. Add an appropriate transformation to rename fields, turn labels into columns, or Reduce.
3. Inspect output step by step in Inspect → Data.
4. Intentionally hide the numeric field (in a test environment) and observe the chart; revert it.
5. If another query needs joining, inspect join keys, key types, and `null` rows.

### Part E — Open a trace

If Tempo has an existing trace ID:

1. Open that trace in Explore or trace view.
2. Read span names, durations, and parent–child links.
3. Explain why this data cannot automatically turn into service-wide p95 latency.
4. If Prometheus has latency metrics, open a metrics Time series and link to the trace via trace ID/exemplar if supported by infrastructure.

### Self-verification table

| Criterion | Passed when |
|---|---|
| **AC-01** | Accurately identifies **time** and **number** field types for at least one metric result |
| **AC-02** | Explains with real data how *Instant* and *Range* differ, or how two reductions differ |
| **AC-03** | Spots grouping labels lost after aggregation and fixes via appropriate query |
| **AC-04** | Distinguishes log lines from LogQL metric queries; selects Logs vs. Time series properly |
| **AC-05** | Pinpoints the exact transformation dropping fields/rows and restores the data |
| **AC-06** | Distinguishes 0, null, *No data*, and query errors in a test scenario |
| **AC-07** | Explains when Trace view must be used instead of a numeric series panel |

## 14. Quick troubleshooting checklist when a visualization shows no data

- [ ] Confirm **data source**, actual query, and time range; does the query return data?
- [ ] Check **Query inspector** for backend errors, macros/variables, and Instant/Range mode.
- [ ] In **Inspect → Data**, determine which fields are truly **time**, **number**, and **string/boolean**.
- [ ] Verify whether the panel needs a **time axis, single numeric value, categories, or trace/log structure**.
- [ ] Check **frame count**, series labels, and fields lost after aggregation.
- [ ] Disable **transformations** one by one to identify the step dropping/altering fields.
- [ ] Check **timestamps, timezone, unit, null, join key, and reduction** before changing colors/thresholds.
- [ ] If converting string → number/time, confirm **all sample values parse cleanly** with accurate units.
- [ ] If the query returns logs/traces, choose an appropriate panel or semantically clear aggregation query.
- [ ] Re-verify with **both normal data and no-data scenarios**; never replace *No data* with 0 without business justification.

## 15. Self-check questions

1. Why might a column containing strings `"42"` fail as a value for Gauge?
2. A Time series has a `timestamp` field yet renders no line: in what order would you check field type and query mode?
3. Why do a log-line query and a `count_over_time()` query both read Loki yet suit two different visualizations?
4. When Prometheus uses `sum()` instead of `sum by(service)`, can a transformation restore lost service identities?
5. Why can forcing `null` or undefined values to 0 make a dashboard falsely report “healthy”?
6. When Stat displays Mean different from Last, is that a data type error?
7. Is a Tempo trace containing many spans a direct input for a p95 latency Time series? What extra data is needed?
8. If Explore works yet the panel breaks after adding Join by field, what should you inspect in frames and join keys?
9. What is the difference between **changing type**, **changing shape**, **changing visualization**, and **changing query semantics**?

## Key takeaways

For a Grafana panel to render accurately, **the query must return meaningful data, the data frame must have compatible field types and structure, transformations must not break fields, and the visualization must match the question users need answered**. Numbers inside strings are not numbers; text timestamps are not time; log lines are not metrics; traces are not statistical Time series.

When encountering a blank panel or unexpected values, trace **backend → query → data frame → transformations → field options → visualization**. Systematic verification catches errors accurately without hiding observability gaps during incident investigation.
