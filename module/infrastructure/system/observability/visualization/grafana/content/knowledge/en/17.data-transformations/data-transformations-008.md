# Converting Series to Rows or Reorganizing Data Tables

## 1. Why Must Data Be Reshaped Before Rendering a Table?

On the `checkout` service's Grafana dashboard, on-call engineers want to see:

- **Per-sample history:** what were requests/s for `checkout` and `payment` at each timestamp?
- **Summary table:** for each service, what are the **latest**, **peak**, and **average** values over 15 minutes?
- **Event table:** for Loki logs, each row displays timestamp, service, severity, message, and trace ID.
- **Investigation table:** for a service with high error rates, click directly from that row to open logs or Tempo traces in context.

A query may already return accurate data yet have a **shape incompatible with a Table panel**. For example, Prometheus returns multiple time series in separate frames, whereas the table expects rows with `Time`, `Metric`, and `Value` columns. Other times, viewers do not need every timestamp and want **one summary row per series**.

Grafana provides **transformations** to solve this in the panel's data-processing layer: converting series to rows, computing representative reductions, renaming/reordering/hiding columns, turning labels into fields, or extracting fields from JSON. However, transformations with similar-sounding names **cannot be swapped unconditionally**.

This lesson belongs to the **Data Transformations** chapter in the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module focuses on designing dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources, using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

This lesson focuses on **"Converting series to rows or reorganizing data tables,"** specifically:

1. **Series to rows transformation**: combines time series into a long `Time | Metric | Value` table.
2. **Reduce transformation → Series to rows mode**: summarizes each field/series into one row with calculation columns such as `Last` and `Max`.
3. **Organize fields by name**: renames, reorders, and hides/shows fields to keep tables readable.
4. Related transformations: **Prepare time series, Labels to fields, Rows to fields, Extract fields, Convert field type, Join by field, Merge, Sort by, Limit**.

> **Principle:** Before dragging a transformation onto a panel, define **what each row represents**, **what unit/type each column has**, and **whether viewers need history or a summary**.

## 2. Learning Objectives and Prerequisites

After this lesson, you will be able to:

- Read **Grafana data frame** structures including fields, values, labels, and timestamps.
- Distinguish **long**, **wide**, and **one-row-per-series** post-reduction tables.
- Use Series to rows to view observations from multiple series in one Table panel.
- Use Reduce → Series to rows to build summary tables by service or instance.
- Reorganize columns with Organize fields by name while respecting the **compatible single-query/frame** constraint.
- Determine transformation order and inspect data after every step.
- Preserve labels, timestamps, and raw values needed for data links to Explore/Loki/Tempo.
- Identify risks involving missing data, units, cardinality, performance, permissions, and provisioning.

**Lab prerequisites:** Grafana with dashboard create/edit permissions, Prometheus (or compatible metrics source) holding time series per service/instance, and, for the log lab, Loki with suitable log data. Tempo is optional for trace link verification. Metric and label names in examples are **hypothetical** and do not automatically exist in every environment.

## 3. Data Frames: Defining Rows and Columns Before Transforming

Grafana receives query results as one or more **data frames**. A frame contains **fields**; each field has a name, data type, value list, and optional labels/configuration. Time series typically have a **Time** field and one or more numeric fields.

### 3.1. Two Series in Two Frames

Suppose Queries A and B both measure **requests/s** for two different services:

**Frame A — checkout**

| Time | Checkout RPS |
| --- | ---: |
| 14:00 | 120 |
| 14:01 | 135 |
| 14:02 | 150 |

**Frame B — payment**

| Time | Payment RPS |
| --- | ---: |
| 14:00 | 80 |
| 14:01 | 90 |
| 14:02 | 100 |

When a Table receives two frames, depending on visualization capabilities they may appear as two separate tables or selectable datasets rather than one six-row table. A transformation such as **Series to rows** can combine them.

### 3.2. Three Ways to Arrange Data Side by Side

**Wide format — one row per timestamp, multiple value columns:**

| Time | Checkout RPS | Payment RPS |
| --- | ---: | ---: |
| 14:00 | 120 | 80 |
| 14:01 | 135 | 90 |
| 14:02 | 150 | 100 |

**Long format — one row per observation of a series:**

| Time | Metric | Value |
| --- | --- | ---: |
| 14:00 | checkout | 120 |
| 14:00 | payment | 80 |
| 14:01 | checkout | 135 |
| 14:01 | payment | 90 |
| 14:02 | checkout | 150 |
| 14:02 | payment | 100 |

**Summary table — one row per series:**

| Field/Metric | Last | Max | Mean |
| --- | ---: | ---: | ---: |
| checkout | 150 | 150 | 135 |
| payment | 100 | 100 | 90 |

These three tables answer **different questions**. The long table preserves individual sample timestamps; the summary table drops per-point time detail to show one representative summary per series.

### 3.3. Pick the Operational Question Before Picking the Transformation

| Operational Question | Shape to Consider |
| --- | --- |
| "Which checkout sample spiked unusually at 14:01?" | Long table with Time/Metric/Value or Time series |
| "Which service had the highest peak in 15 minutes?" | One-row-per-series table with `Max` |
| "At 14:02, how much did checkout and payment differ?" | Time-aligned wide table or properly Time-joined table |
| "Reorder columns and use shorter headers" | Organize fields |
| "Turn each service into its own field for plotting" | Rows to fields or appropriate Prepare time series |
| "Turn JSON messages into separate columns" | Extract fields/LogQL parser before Organize |

## 4. Overview of the Transformation Pipeline

```mermaid
flowchart LR
  Q["Queries A/B<br/>Prometheus / Loki / data source"] --> F["Raw data frames"]
  F --> T1["Series to rows<br/>or Reduce / Labels to fields"]
  T1 --> T2["Filter / Convert / Sort / Organize"]
  T2 --> P["Table visualization"]
  P --> D["Data link<br/>Explore, Loki, Tempo"]
```

In the panel editor, Grafana processes transformations **in top-to-bottom order**: the output of step `n` feeds step `n+1`. Reordering steps can change output or prevent a downstream transformation from finding its target field.

Examples:

- **Series to rows → Organize fields**: converts multiple series into a table whose `Time`, `Metric`, and `Value` columns can then be renamed.
- **Organize fields → Series to rows**: may fail or misbehave if the input consists of multiple frames or uncombined fields.
- **Reduce → Series to rows (mode) → Sort by Max**: summarizes first, then ranks.
- **Limit before Sort**: sorts only the truncated subset; **does not** guarantee global top-N.
- **Sort before Limit**: appropriate for selecting top-N **within the dataset received by the panel**.

Official documentation highlights the ability to inspect **input/output for each transformation** via the editor's debug tool. Use it whenever a table is blank or values diverge from expectations.

## 5. Series to Rows Transformation: Turning Series into Time–Metric–Value Rows

**Series to rows** is a standalone transformation used to **combine results from multiple queries or multiple time series** into a single long table. Standard output has three columns:

| Time | Metric | Value |
| --- | --- | --- |

The `Metric` column identifies which series or query produced each value. Display names can usually be customized via **legend/alias** or corresponding settings on the input query.

### 5.1. Illustration Using Section 3 Data

With the checkout and payment frames, the post-Series-to-rows table looks like:

| Time | Metric | Value |
| --- | --- | ---: |
| 14:00 | checkout | 120 |
| 14:01 | checkout | 135 |
| 14:02 | checkout | 150 |
| 14:00 | payment | 80 |
| 14:01 | payment | 90 |
| 14:02 | payment | 100 |

**Row order is not guaranteed to match this example.** Add **Sort by Time** if you want chronological order, or Sort by Metric/Value depending on your goal.

This reshaping **does not add 120+80 into 200**, nor does it compute an average. It preserves individual samples as rows for easier inspection in a Table.

### 5.2. Steps in the Panel Editor

1. Create a Table panel, pick the data source, and write queries returning the series to compare.
2. Run queries over a time range containing data; inspect each frame/series before transforming.
3. Open **Transformations → Add transformation**.
4. Locate and select **Series to rows**.
5. Switch to Table view to check whether **Time, Metric, Value** columns appear.
6. Verify row counts and series names, especially when queries share duplicate legends.
7. Add **Sort by** if chronological or value ordering is needed.
8. Add **Organize fields by name** once the output is a compatible single frame.
9. Set Unit on `Value` for a **consistent physical quantity**, then Save.

Tab labels and button locations can vary across Grafana versions, but what matters is **input data, chosen transformation, and output shape**.

### 5.3. Are `Metric` Names and Labels Preserved?

If inputs carry labels like `service`, `namespace`, and `instance`, series names/legends may encode part of them into `Metric`. However, **do not assume every label automatically becomes a separate column** after Series to rows.

For example, `Metric="checkout / pod-3"` is a single display string. To filter or build links independently on `service` and `instance`, preserve labels through queries/transformations and consider **Labels to fields** instead of parsing display names.

### 5.4. When Not to Use Series to Rows

- Want **a single row per service** with Last/Max: use **Reduce → Series to rows mode**.
- Want **one column per service at each shared timestamp**: use wide format/Prepare time series or appropriate joins.
- Want **to merge two tables on Time + service**: use Join/Merge with the right keys.
- Want **log messages and trace IDs**: do not feed metric series into a Table expecting log events.
- Want **request counts over an interval**: do not sum sampled requests/s points over time and call it a request count.

## 6. Reduce → Series to Rows: One Row per Field, Multiple Calculation Columns

Grafana also has a **Reduce transformation** with a **mode named "Series to rows"**. This is a frequent source of confusion.

| UI Name | Where It Lives | Core Output |
|---|---|---|
| **Series to rows transformation** | Standalone transformation | Every sample becomes a row in a `Time, Metric, Value` table |
| **Reduce → Series to rows mode** | Mode inside Reduce transformation | Every field/series becomes **one row**, with calculation columns like First, Last, Mean, Min, Max |
| **Reduce → Reduce fields mode** | Mode inside Reduce transformation | Keeps field structure while reducing each field to a single value |

Both can sound like "converting series to rows," yet **row counts and Time semantics differ completely**.

### 6.1. Example Computing Last/Max/Mean

From two series:

```text
checkout: 120, 135, 150
payment:   80,  90, 100
```

Select **Reduce**, mode **Series to rows**, calculations **Last, Max, Mean**; example table:

| Field | Last | Max | Mean |
| --- | ---: | ---: | ---: |
| checkout | 150 | 150 | 135 |
| payment | 100 | 100 | 90 |

If you pick **First** and **Last**, the output has First/Last columns. Exact field names depend on data frame/legend formatting.

Key point: **per-sample timestamp detail has been collapsed**. A row `checkout, Max=150` does not tell you the peak occurred at 14:02 unless captured separately. To inspect peak timing, open Time series or Explore.

### 6.2. Choosing Reductions by Operational Question

| Calculation | Question | Caveat |
|---|---|---|
| **Last** | What is the final point of the series? | May be null |
| **Last not null** | What is the latest non-null point? | May be stale, not necessarily "current" |
| **Mean** | Arithmetic mean of received samples? | Not automatically time-weighted |
| **Min** | Lowest observed sample? | Does not indicate duration |
| **Max** | Highest observed sample? | Can miss sharper spikes depending on step/resolution |
| **Sum / Total** | Sum of samples in the field? | Not total requests when the field is requests/s |
| **Count** | Count of values included in reduction? | Not business request count |

Never use **Sum of RPS samples** as total HTTP requests over an interval. For Prometheus counters, compute interval increments using counter semantics such as `increase()`.

### 6.3. Multi-Service and Null Risks

Suppose payment has no data after 14:01:

| Time | payment |
| --- | ---: |
| 14:00 | 80 |
| 14:01 | 90 |
| 14:02 | null |

`Last` and `Last not null` produce different results. `Last not null` returning 90 **does not prove** payment was running at 90 RPS at 14:02. Check timestamps/telemetry freshness and represent missing data explicitly when needed.

### 6.4. System-Wide Aggregation Differs from Per-Series Reduction

Reduce → Series to rows computes **one result per field**. It does not sum checkout RPS and payment RPS into one combined series. To sum at matching timestamps before finding a system-wide Max, write a source query such as:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

Applying Reduce → Max to that summed series yields the **peak combined RPS across queried samples**. Summing two separate Max values can overstate peak load if the two services peaked at different timestamps.

## 7. Organize Fields by Name: Reordering, Hiding, and Renaming Columns

Once a table has the right shape, you often simply need to **organize columns** without extra math or grouping.

**Organize fields by name** is used to:

- **Reorder:** drag fields into display order.
- **Rename:** set custom display names per field.
- **Hide/show:** hide fields unnecessary for visualization.
- Where supported in the UI, **automatically sort fields** by name or labels, ASC or DESC.

**Important limitation in Grafana docs:** this transformation targets **panels with a single compatible query/result**. When a panel has multiple queries/frames, you typically need **Join by field, Merge series/tables, or Series to rows** first, depending on data shape and goal.

### 7.1. Example Loki Event Table Already Having Columns

Input:

| ts | svc | status_code | duration_ms | trace_id | msg |
| --- | --- | ---: | ---: | --- | --- |
| 14:05:42 | checkout | 504 | 1520 | 4bf92f… | payment timeout |
| 14:05:50 | checkout | 200 | 80 | 90f12c… | request completed |

Organize fields can present:

| Time | Service | HTTP | Latency (ms) | Trace | Message |
| --- | --- | ---: | ---: | --- | --- |
| 14:05:42 | checkout | 504 | 1520 | 4bf92f… | payment timeout |
| 14:05:50 | checkout | 200 | 80 | 90f12c… | request completed |

**No aggregation** occurs. Only column names and positions change. If `ts` is a string, renaming it to `Time` **does not convert its type to time**.

### 7.2. Organize Fields Is Not Filter Rows

Hiding `trace_id` in Organize fields does not remove sensitive data in the backend. The data may still be queried and sent to the client depending on the pipeline. If viewers must not see trace IDs or payloads, enforce restrictions at the source/permissions layer rather than relying on the hide button.

Likewise, Organize fields is not:

- **Filter data by values:** removes rows by condition.
- **Sort by:** sorts rows by a field.
- **Reduce:** computes summary statistics.
- **Convert field type:** casts strings to numbers/time.
- **Join/Merge:** combines multiple tables by key.

### 7.3. Field Overrides Play a Different Role

**Field overrides** configure **how values display**: units, decimals, colors, thresholds, cell types, data links, and display names. **Organize fields** adjusts **column structure**: order, visibility, and names.

Example for `duration_ms`:

- Organize fields: rename to "Latency".
- Field override: set **Unit = milliseconds**, threshold > 1000 ms, cell type Colored background.
- Convert field type (if needed): cast string `"1520"` to number so thresholds evaluate accurately.

All three have distinct jobs and can work together.

## 8. Prepare Time Series: Switching Wide ↔ Long When Visualizations Require It

Sometimes a data source returns a **long** table while a Time series panel expects **wide** or **multi-frame** data, or vice versa.

**Prepare time series** provides options to switch time series formats, including **Wide time series** and **Long time series** where supported by your version; a Multi-frame time series option may also be available.

### 8.1. Long Input

| Time | Service | Value |
| --- | --- | ---: |
| 14:00 | checkout | 120 |
| 14:00 | payment | 80 |
| 14:01 | checkout | 135 |
| 14:01 | payment | 90 |

### 8.2. Wide Output by Service

| Time | checkout | payment |
| --- | ---: | ---: |
| 14:00 | 120 | 80 |
| 14:01 | 135 | 90 |

Wide format expects a shared time field and values organized into numeric fields. When series timestamps do not align, verify **how timestamps are aligned/merged** and how gaps appear.

### 8.3. Prepare Time Series Differs from Series to Rows

| Requirement | Transformation to Consider |
|---|---|
| Multiple time series into a Time/Metric/Value table | **Series to rows** |
| Long time series to wide for charting | **Prepare time series → Wide** |
| Wide time series to long | **Prepare time series → Long** |
| One row/series with Last/Max | **Reduce → Series to rows mode** |
| Long table into one numeric field per object | **Rows to fields** or Prepare time series depending on data |
| Reorder or relabel columns only | **Organize fields** |

Avoid chaining wide–long–wide flips needlessly. Each hop adds complexity, alters ordering, risks introducing nulls, or drops metadata needed by links and visualizations.

## 9. Labels to Fields: Turning Labels into Explicitly Named Columns

Prometheus returns labels like `service`, `instance`, and `cluster` alongside time series. When you want dedicated table columns, **Labels to fields** is usually cleaner than trying to split display names.

### 9.1. Example Input

```text
Series A: Value=120, labels service=checkout, cluster=prod-eu
Series B: Value=80,  labels service=payment,  cluster=prod-eu
```

In a column-oriented mode, output can be:

| Time | service | cluster | Value |
| --- | --- | --- | ---: |
| 14:00 | checkout | prod-eu | 120 |
| 14:00 | payment | prod-eu | 80 |

Labels become explicit fields ready for:

- Filtering by service or cluster in the Table.
- Naming or applying value mappings.
- Building data links reading `service` from the same row.
- Using Group by/Sort on label keys.

### 9.2. Columns and Rows Modes

Grafana documentation notes that Labels to fields supports displaying labels as **columns** or **rows**. Inspect the post-transform data frame because row counts, column counts, and field names depend on the selected mode.

**Pitfall:** If an earlier query ran `sum(...)` and **stripped the `service` label**, Labels to fields cannot recover it. Retain needed labels in PromQL, e.g., `sum by(service)(...)`, when appropriate for the question.

### 9.3. High-Cardinality Labels

Putting `request_id` or `trace_id` into Prometheus labels just to extract them as table columns is an anti-pattern due to high cardinality. Trace IDs belong in logs and traces for correlation; do not create a separate time series per request for dashboard tables.

## 10. Rows to Fields: The Reverse Direction

**Rows to fields** converts **rows** into **separate fields**, useful when you want each service to become its own field with independent colors or thresholds.

Example input:

| service | last_rps |
| --- | ---: |
| checkout | 150 |
| payment | 100 |

Conceptual output:

| checkout | payment |
| ---: | ---: |
| 150 | 100 |

With Rows to fields, Grafana can choose one field as **field name** and another as **field value**, while using additional fields as labels or field config sources depending on available features.

**Do not confuse:**

- Series to rows: multiple series → **rows**.
- Rows to fields: **rows** → **fields**.
- Transpose: swaps table row/column axes without necessarily preserving data types and label semantics the same way.

Picking the right direction upfront saves effort compared to patching a table after converting in the wrong direction.

## 11. Other Transformations That Help Organize Tables

### 11.1. Convert Field Type: Strings to Numbers/Time

Suppose Loki JSON yields `duration_ms` with string `"1520"`. To sort numerically by latency and color-code thresholds, ensure it is **Numeric**, not String.

Select **Convert field type → Numeric** on the target field, then check for parse errors/nulls. For timestamps, if the source emits Unix epoch seconds while the transformer expects **milliseconds**, scale appropriately before casting to Time.

Examples:

| Source Value | Definition | Guidance |
|---|---|---|
| `1700000000` | epoch **seconds** | Scale to ms if formatter/parser expects ms |
| `1700000000000` | epoch **milliseconds** | Usually usable directly where supported |
| `"2026-12-08T07:05:42Z"` | UTC ISO timestamp | Parse as Time, preserving explicit timezone |
| `"1520"` | Numeric text | Convert to number before applying thresholds |

Never assume `"2026-12-08 14:00"` is UTC: missing timezone offsets may be interpreted using browser or default Grafana/source timezones.

### 11.2. Extract Fields: JSON/Messages into Columns

If a source returns a `log` field holding JSON text:

```json
{
  "service": "checkout",
  "level": "error",
  "status_code": 504,
  "duration_ms": 1520,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

**Extract fields → Format JSON** can materialize `service`, `level`, `status_code`, `duration_ms`, and `trace_id`, provided inputs are valid and supported by your version.

When enabling **Replace all fields**, you may need **Keep time** (if provided by the editor) so timestamps are not dropped. Losing Time strips incident context. Also, LogQL offers `| json` to parse at the source; parse where most appropriate rather than duplicating parsing needlessly.

### 11.3. Filter Fields by Name

Use when keeping only matching field names, such as `Time`, `service`, and `Value`. A regex matcher helps when field names vary dynamically, though an overly broad regex can accidentally drop fields needed by data links.

### 11.4. Sort By

Use to sort **rows** by a field once shaped into a suitable table. Examples:

- Sort Time descending to put newest samples at the top.
- Sort Max descending in a Reduce table to highlight the highest-peaking series.
- Sort Service ascending to list rows alphabetically.

**Sorting on mapped/formatted values can differ from raw numeric sorting** depending on the panel. To rank latencies, ensure the field is numeric and sorts numerically rather than comparing `"100"` against `"90"` as strings.

### 11.5. Limit

The Limit transformation caps **the number of rows received by the panel**; it does not make the source query lighter. For top-5 within returned data, you generally need:

1. Sort by the desired metric.
2. Then Limit 5.

Putting Limit first picks the first five rows in arbitrary arrival order, **not top-5**.

### 11.6. Merge Series/Tables and Join by Field

When two tables must align on the same row:

- **Merge** combines data on compatible shared fields.
- **Join by field** joins on a selected key, offering inner/outer variants depending on source and version.
- **Series to rows** does not join "A.Value next to B.Value at the same Time/service"; it **stacks observations into rows**.

**Watch cardinality on joins.** If A has two `service=checkout` rows at two timestamps while B has one `service=checkout` row lacking Time, joining on `service` can duplicate rows or merge out-of-context data.

### 11.7. Group By / Group to Nested Tables

Group by fits when summarizing a table by a key like `service` or `environment`, choosing aggregations per group. This differs from sorting or Organize.

For example, logs have multiple events with durations; Group by service + Max(duration) gives the **maximum across returned events**, not necessarily the p95 latency of all requests. Distinguish filtered event sets from full metric coverage.

### 11.8. Time Series to Table: Trend/Sparkline Fields

The **Time series to table** transformation produces a table with a **Trend field** suited for the **Sparkline** cell type, plus a summary calculation for display/sorting. This is **not** traditional Series to rows.

Choose it when you want **one row per service with a mini-chart and summary value**; do not choose it when you want a `Time | Metric | Value` row for every point.

## 12. Transformation Order: Three Concrete Scenarios

### 12.1. Scenario A — Per-Point Table for Two Series

```mermaid
flowchart LR
  A["Query A: checkout RPS"] --> C["Series to rows"]
  B["Query B: payment RPS"] --> C
  C --> D["Sort by Time desc"]
  D --> E["Organize fields"]
  E --> F["Table: Time / Service / RPS"]
```

**Result:** six rows if each series has three points, not two rows. If `Metric` carries unwanted legend text, adjust query legends first or rename columns afterward.

### 12.2. Scenario B — One Row per Series with Peak Values

```mermaid
flowchart LR
  A["Prometheus: RPS by service"] --> R["Reduce<br/>Mode Series to rows<br/>Last, Max, Mean"]
  R --> S["Sort by Max desc"]
  S --> L["Limit 5"]
  L --> O["Organize fields"]
  O --> T["Table: Service / Last / Max / Mean"]
```

**Result:** at most five rows per field/series within the queried dataset. If the source query returned fewer than five series, the Table has fewer than five rows. This is top-5 **by Max of returned samples**, not automatically top-5 total request count system-wide.

### 12.3. Scenario C — JSON Logs into an Investigation Table

```mermaid
flowchart LR
  A["Loki logs / JSON field"] --> B["Extract fields / LogQL json"]
  B --> C["Convert field type<br/>Numeric status + latency"]
  C --> D["Filter / Organize fields"]
  D --> E["Field overrides<br/>Unit + mappings + data links"]
  E --> F["Table: Time / Service / HTTP / Latency / Trace"]
```

**Result:** each row represents one **log record** if the source and pipeline maintain that grain. You cannot use a log table to manufacture traces that were never recorded in Tempo.

### 12.4. Why Does Early Reduce Break Event Tables?

If you Reduce messages or time series before preserving Time and labels, per-point details are dropped. Afterward, Organize fields cannot restore dropped timestamps or points.

Always keep **raw evidence accessible for drilldown**, and tailor transformations to each panel's goal. When you need both summaries and history, use two panels or data links to Explore.

## 13. Choose the Right Prometheus Query Before Transforming

Suppose Prometheus exposes counter `http_requests_total` with labels `service`, `environment`, `status`, and `instance`. This is a **hypothetical metric**—adjust for your real environment.

### 13.1. Per-Service RPS

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

Prometheus returns **requests/s** per service at each evaluation timestamp. In a Range query, each series has multiple points. Series to rows lists each point; Reduce → Series to rows yields one row per series with Last/Max.

### 13.2. When You Need Total Requests Over an Interval

Do not sum requests/s samples over time. Use counter semantics, e.g.:

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[30m]
  )
)
```

With an **Instant query** at evaluation time, this estimates counter growth over the 30-minute window per Prometheus rules. `increase()` can return decimals due to extrapolation. Running this as a Range query and summing overlapping `[30m]` windows will double-count.

### 13.3. Error Ratio: Keep Numerator and Denominator Aligned

```promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Unit is **Percent (0–100)**. If a service lacks a 5xx series or has zero traffic in the denominator, the result may be absent, null, or undefined; **never auto-map No data to a healthy 0%**.

When reducing to one row per service using `Max`, you are viewing the **peak 5-minute error rate among returned points**, not the overall error rate across the entire range.

## 14. Lab 1 — Series to Rows on Two Time Series

**Goal:** verify the `Time | Metric | Value` output of the standalone transformation without confusing it with a summary table.

### Step 1 — Prepare Data Source and Queries

In Prometheus, write two illustrative queries:

**A — checkout requests/s**

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

**B — payment requests/s**

```promql
sum(
  rate(
    http_requests_total{
      service="payment",
      environment="prod"
    }[5m]
  )
)
```

Set distinct legend/alias names `checkout` and `payment` per query editor options. Use a **Range query**, pick an absolute range with data, and note the query step.

### Step 2 — Inspect Raw Data

Before transforming, use Table view or Panel inspect to check:

- Are both Queries A and B present?
- Does each query have a timestamp and a numeric field?
- Are both in requests/s?
- Do series/legend names collide?
- Are there NaN/null rows or missing data?

### Step 3 — Add the Series to Rows Transformation

Add **Series to rows** under Transformations. Confirm the output has three fields `Time`, `Metric`, `Value`. If Query A has \(N_A\) points and B has \(N_B\) points, the table can hold roughly \(N_A + N_B\) rows when nothing is filtered/dropped; exact counts cannot be asserted if the source has missing data or the transformation handles gaps differently.

### Step 4 — Organize the Table

- Add **Sort by Time descending**.
- Add **Organize fields by name** once output is a compatible single frame; rename `Metric` to **Service**, `Value` to **RPS**, keeping Time.
- Set Unit `requests/s` on the numeric field via field options/overrides.
- To clarify each service further, use field/display names without stripping label semantics.

### Step 5 — Verify Against Two Samples

Pick one checkout row and one payment row and compare their values against Queries A and B at the exact same timestamp in Explore. If timestamps differ from the query step or source, check query interval and time range.

### Step 6 — Save/Reload

Save the dashboard, reload, and verify transformation order, column names, units, and row counts persist. If managed via provisioning, update the durable configuration source.

**Completion criterion:** explain why three points for checkout and three points for payment produce a six-observation table rather than just two rows.

## 15. Lab 2 — Reduce into a Service Ranking Table

**Goal:** build **one row per service** with Last/Max/Mean, sorted by Max, showing a clean top subset.

### Step 1 — Write a Multi-Series Query

Use the PromQL from Section 13.1, keeping `sum by(service)` over a 30-minute range. Confirm multiple services appear in Explore.

### Step 2 — Choose the Right Transformation

In the editor, pick **Reduce**, not the standalone Series to rows transformation. Inside Reduce:

- Mode: **Series to rows**.
- Calculations: **Last not null, Max, Mean** if supported simultaneously by the UI.
- Inspect output: `Field | Last not null | Max | Mean` or version-equivalent column names.

### Step 3 — Rank Properly

Add **Sort by Max descending**, then **Limit = 5**. Within the series received by the panel, the table shows up to five rows by peak RPS.

**Important:** this ranks by Max over already-queried series—it is not the lowest-cost backend option if the source returns thousands of services. When backend top-5 is needed, consider `topk()` per metric definition, keeping in mind how `topk()` behaves in Range queries as series enter and leave the top set over time.

### Step 4 — Organize Fields and Present

Order columns `Service | Last | Max | Mean`. Set Unit `requests/s` on all three numeric columns. Optionally highlight high Max values with thresholds **only when justified operationally**; high traffic does not automatically indicate an error.

### Step 5 — Check Freshness of Last

If a service lacks the latest sample, `Last not null` may display an old value. Because the summary table no longer shows per-point Time, verify freshness separately (via a dedicated query or Explore) rather than calling every Last not null value "current."

### Step 6 — Contrast Against the Wrong Transformation

Create a lab copy using the standalone **Series to rows** transformation. Observe that it lists **per-Time samples** instead of Last/Max/Mean columns. Document the difference in your report.

**Completion criterion:** demonstrate that the two options both containing "Series to rows" produce **completely different outputs**.

## 16. Lab 3 — Organize Fields for a Loki Log Table

**Goal:** from JSON logs, create a readable table with **Time, Service, HTTP, Latency, Trace, Message**, while preserving access to raw evidence.

### Step 1 — Check LogQL and Data

Example:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

If logs are JSON, test:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Do not assume every log contains `trace_id`, `status_code`, or `duration_ms`. Inspect in Explore, noting which fields are **stream labels** vs. **parsed content**.

### Step 2 — Expose Fields as Columns

Depending on source/plugin output, use a LogQL parser followed by transformations, or **Extract fields → JSON** from the message/log field. When enabling Replace all fields in Extract fields, keep **Time** via the available option so event timestamps are not lost.

### Step 3 — Convert Field Types

Check `status_code` and `duration_ms`:

- If numeric strings, Convert field type → Numeric.
- If `time` is a string needing parsing, Convert → Time with valid format and timezone.
- If a field is missing from data, do not fabricate 0 just to populate a column.

### Step 4 — Organize Fields

Once the output is a compatible single frame, use **Organize fields by name** to:

1. Move Time and Service to the left.
2. Rename `status_code` to **HTTP** and `duration_ms` to **Latency**.
3. Rename `trace_id` to **Trace**.
4. Place Message on the right with appropriate column width/wrapping.
5. Hide unwanted technical columns without treating hiding as access control.

### Step 5 — Field Overrides and Data Links

- Latency → unit milliseconds.
- HTTP → meaningful value mappings or thresholds.
- Trace → data link to Tempo **using the full raw trace ID**.
- Message → configure viewing full text via Table/Logs/Explore.

A trace link that opens the wrong tenant or drops the time range is an **investigation bug**, even if the table looks clean.

### Step 6 — Verify Two Rows

Pick two distinct log events and reconcile `time`, `service`, `status_code`, and `trace_id` with Explore. Click the Trace link if Tempo holds the trace and permissions permit. If unavailable, record N/A rather than claiming correlation succeeded.

### Step 7 — Save and Re-Test

Save/reload and confirm order, types, fields, and links stay intact. For provisioning, update the managed dashboard source per workflow.

**Completion criterion:** the table retains timestamps and raw values without merging distinct events into one row, and responders can pivot from a log row to correlated evidence.

## 17. Lab 4 — Wide vs. Long and Different Reshaping Approaches

**Goal:** compare three ways to build a table from a two-series dataset.

### Step 1 — Small Illustrative Dataset

| Time | checkout | payment |
| --- | ---: | ---: |
| 14:00 | 120 | 80 |
| 14:01 | 135 | 90 |
| 14:02 | 150 | 100 |

### Step 2 — Three Experiments

**A. Series to rows:** produces a long `Time/Metric/Value` table with six observations under complete data.

**B. Prepare time series:** test Wide/Long and compare whether a single shared Time column remains for both services.

**C. Reduce → Series to rows:** produces one row per service with Last/Max/Mean, totaling two rows.

### Step 3 — Compare Results

| Question | A | B | C |
|---|---|---|---|
| Preserves every timestamp? | Yes | Yes, if prepared appropriately as time series | No, reduced away |
| Has Metric/Value columns? | Usually yes | Depends on long/wide mode | Not in that three-column layout |
| One row per service? | No, unless each series has one point | Not by default | Yes |
| Auto-computes Last/Max/Mean? | No | No | Yes |
| Good for Table? | Event/observation table | Depends on goal | Summary table |
| Good for trend charts? | Table or Time series depending on format | Often very suitable | Loses time detail |

### Step 4 — Verify Nulls and Skewed Timestamps

Modify lab data so `payment` lacks a 14:01 sample or has a point at 14:01:30. Observe:

- Long format preserves each observation's actual timestamp.
- Wide format requires aligning/merging timestamps and can produce empty cells.
- Reduce computes over whatever samples the frame provides; it does not interpolate values at missing timestamps.

**Completion criterion:** learners distinguish **reshaping data** from **adding measurement points or interpolating data**.

## 18. Grafana Transforms, Prometheus Queries, and SQL: Where Should Processing Run?

There are two general places to turn data into tables:

- **At the source:** PromQL, LogQL metric queries, or SQL with semantically sound `GROUP BY`/`ORDER BY`/`LIMIT`.
- **In the panel:** Grafana transformations operating on returned data frames.

### 18.1. When to Prefer the Source

When retrieving top-5 from hundreds of thousands of series or millions of log lines, reducing data at the source limits network and client load much better. A **Limit transformation** post-query does not stop the source from sending a large payload to Grafana.

When you only need to rename or reorder columns, panel transformations work well without modifying source queries.

### 18.2. Do Not Confuse Compute Cost with Semantics

For example, taking Max of **sampled `rate[5m]` values** in Grafana differs from querying total counter increase over 30 minutes directly. Moving calculations between source and panel is valid only when **denominators, time windows, resolution, labels, and missing-data rules** preserve identical semantics.

### 18.3. Watch Data Links and Collapsed Dimensions

If the source query uses `sum(...)` and drops `service`, the panel cannot link accurately to per-service dashboards. If Reduce drops Time, a link from a summary row cannot know **when Max occurred** unless tracked separately.

For drilldown workflows, decide **which keys must survive** all transformations upfront.

## 19. Verify After Every Transformation

Do not judge transformations by visual appearance alone. Inspect **data frames** via Table view, Panel inspect, and step-by-step debugging.

### 19.1. Reproducible Debugging Workflow

1. **Before transforming:** open Explore with the same data source, time range, and query to verify source data.
2. **Count frames:** did the query return one frame or multiple frames? What labels/fields exist?
3. **Add one transform at a time:** inspect that step's input/output.
4. **Check schema:** are column names, types, row counts, timestamps, and units still right?
5. **Check keys:** are `service`/`instance`/`environment` preserved for filtering/linking?
6. **Test two different samples:** avoid verifying only one lucky row.
7. **Test null/No data:** do not map missing data to healthy 0 without an explicit definition.
8. **Change time range:** confirm series counts and sort/limit stay consistent with your goal.
9. **Check field overrides:** verify units/thresholds/data links still target renamed fields.
10. **Save/reload:** verify the transformation pipeline and panel JSON persist cleanly.

### 19.2. Ref IDs and Downstream Transformations After Merge/Join

Grafana notes that some combining transformations generate a **refId** derived from input queries (e.g., A and B). If queries change or return No data, the derived output refId can shift, breaking downstream **Filter data by query refId** steps.

In supported versions, you can assign a **static refId/transformation name** to specific transformations (including Series to rows, Join by field, Join by labels, Merge, and some Reduce modes). Avoid colliding with existing query or transform refIds and verify UI support.

**Never use a static refId to mask a broken schema**; it only stabilizes output identification for dependent steps.

### 19.3. Conditional Transformation Chains

Some editors allow per-query/per-field filtering on transformations or exhibit slightly different behavior per data source. When encountering an unexplained discrepancy:

- Temporarily disable transformations one by one in a lab environment where supported.
- Compare output immediately after the suspect step.
- Verify order after drag-and-drop reordering.
- Re-enable only genuinely needed steps.
- Record the exact configuration in dashboard JSON if managed via Git/provisioning.

## 20. Heterogeneous Data: Common Pitfalls

| Symptom | Common Cause | Resolution |
|---|---|---|
| Table renders two separate tables instead of one | Multiple uncombined frames | Consider Series to rows, Merge, or Join per goal |
| Series to rows produces far more rows than expected | Every **sample** becomes a row | For one row/series, switch to Reduce mode |
| Time vanishes after Reduce | Reduction collapsed the time dimension | Keep a history panel or link to Explore |
| Organize fields fails on two queries | Output is not a single compatible frame yet | Combine frames first or unify into one query |
| Rows lack service names | Legends/labels dropped, or `sum` stripped labels | Keep `sum by(service)` or use Labels to fields |
| Metric and Value show wrong units | Mixed RPS, seconds, and % into one Value field | Split tables or keep separate typed fields |
| Sorting by Max orders wrongly | Field is still String | Convert field type → Numeric, then re-sort |
| Limit 5 does not show top-5 | Limit placed before Sort or source returned subset | Sort then Limit; check source-side top-N |
| Long table filled with confusing nulls | Unaligned timestamps or missing data | Inspect frame alignment; do not force null=0 |
| Merge/Join inflates row counts unexpectedly | Non-unique key / missing environment or time | Use composite key or matching query granularity |
| Labels to fields produces no service column | Service aggregated away or present only in display name | Fix PromQL grouping/source |
| Extract JSON produces no columns | Field lacks valid JSON or parser mismatch | Inspect raw logs; pick right source field |
| Time shifted by hours | Missing timezone or seconds/ms epoch confusion | Verify UTC/timezone and epoch unit |
| Rows to fields looks wrong | Picked wrong name/value mapping fields | Inspect field mapping and output |
| Query edit breaks field overrides | Post-transform field names changed | Update matchers to match actual resulting fields |
| Tempo data link opens wrong trace | Link used truncated label or wrong row data | Use full raw ID from the same row |
| Sensitive values remain visible despite hidden column | UI hiding does not block source/client | Enforce authorization and filter data at backend |
| Panel becomes slow after transformation | Query returns excessive series/points | Trim data at source; adjust step/time range |
| Table shows No data while service still emits logs | Different source, filter, retention, or permissions | Check Prometheus/Loki/Tempo independently |
| Column order lost after redeploy | Dashboard provisioning overwrote UI edits | Update source JSON and re-test |

## 21. Safety, Access Control, and Reliability for Tables

### 21.1. Transformations Are Not Access Policies

Organize fields provides **Hide field**, yet hidden data may still remain inside data frames. Never use this option to conceal credentials, secrets, PII, or unauthorized tenant data.

Enforce controls at the data source/backend and configure Grafana permissions properly; never treat dashboard variables or transformations as authorization filters.

### 21.2. Data with Multiple Units

Series to rows puts multiple series into a single `Value` column. If one series is requests/s, another is latency seconds, and another is error percentage, **no single Unit can correctly format every row** via one field configuration.

Better alternatives:

- Split into separate tables by unit/quantity.
- Or keep wide/multi-column fields with dedicated units and clear labels.
- Or include a "Unit"/"Metric type" column when supported by source data, while carefully checking rendering and sorting.

Never cram `120` requests/s, `0.8` seconds, and `0.025` fraction into one column reading "120, 0.8, 0.025" under shared thresholds.

### 21.3. Missing Values and Query Errors

- **0**: an actual measurement equal to zero.
- **null**: a missing value at a row/field.
- **No data**: query returned no matching data.
- **Query error/403/timeout**: source failed to return a valid result.
- **Stale Last not null**: a number exists, yet does not prove current health.

When a Table uses Last not null, display the time window and freshness status explicitly to prevent misinterpretation.

### 21.4. Tempo Traces Do Not Appear Automatically from Transformed Metrics

A metrics Table with `service` and `Max RPS` cannot spontaneously supply `trace_id`. To open Tempo traces, correlate with log events or trace searches carrying real trace IDs. Never join aggregated metrics with trace events solely on `service` and claim each row represents a single request.

## 22. Maintenance: Persisting Transformation Pipelines in Dashboards

When dashboards contain multiple transformations, maintainers must understand the **dependency chain** from queries to rendered fields.

### 22.1. Documentation for Panel Descriptions / Runbooks

| Item | What to Document |
|---|---|
| Data source | Type and UID (Prometheus/Loki/other) |
| Query | PromQL/LogQL and assumptions about labels/metrics |
| Range/step | Dashboard window and resolution |
| Transformations | Order, configuration, and goal of each step |
| Rows | Does one row represent a sample, series, or log event? |
| Fields | Retained names, types, units, and labels |
| Missing data | Handling of null, No data, and errors |
| Data links | Source field/label names, destination, and time range |
| Ownership | Team owning metrics, dashboard, and provisioning |

### 22.2. Provisioning and Versioning

Dashboards may be stored and deployed via provisioning. UI edits to Organize, Reduce, or Series to rows can be **overwritten** by managed config files on redeploy. Therefore:

1. Edit and test in an authorized environment.
2. Save/export configuration per your team's dashboard lifecycle.
3. Review queries and transformations (especially order).
4. Update version-controlled config files.
5. Verify in staging and under Viewer permissions.
6. Deploy, reload, and compare against baseline data.
7. Keep a rollback plan when Grafana or plugin upgrades alter schemas.

Transformation names and features can evolve across Grafana versions. Never import JSON assuming identical behavior across mismatched source and target versions.

## 23. Pre-Publish Checklist for Transformed Tables

1. **Goal:** should each row represent a sample, a series, or a log event?
2. **Input:** how many queries/frames and fields exist?
3. **Series to rows:** are you using the standalone transformation or Reduce mode?
4. **Time:** are timestamps accurate, timezone-aware, and preserved when needed?
5. **Metric/labels:** are `service`/`instance`/`environment` kept for investigation?
6. **Unit:** are RPS, seconds, percentages, and bytes mixed into one Value field?
7. **Calculations:** do Last/Mean/Max/Sum match operational semantics and time ranges?
8. **Organize:** is it applied only after unifying into a compatible single frame?
9. **Convert:** were numeric/time strings cast accurately?
10. **Sort/Limit:** did numeric sorting precede Limit for top-N?
11. **Join/Merge:** are keys unique and at matching granularity?
12. **Missing:** are 0, null, No data, and query errors clearly distinguished?
13. **Performance:** does the transform handle data volume acceptably?
14. **Data links:** do links pass exact service, raw trace ID, and timestamps from the same row?
15. **Security:** is Hide field never treated as access control?
16. **Readback:** have you opened Table view/Inspect and checked step-by-step inputs/outputs?
17. **Maintenance:** are Save/reload, provisioning, and ownership verified?
18. **Version:** have feature names and behavior been checked on the running Grafana version?

## 24. Self-Check Questions

**Q1.** Two time series each have three samples. What output shape does **Series to rows transformation** produce?

*Answer:* A long `Time | Metric | Value` table with roughly six observations under complete data, not just two rows by default.

**Q2.** You want one row per service with Last, Max, and Mean columns. Which transformation should you pick?

*Answer:* **Reduce transformation**, mode **Series to rows**, selecting Last, Max, and Mean calculations.

**Q3.** You want a separate `service` column instead of encoding series names only inside `Metric`. What should you consider?

*Answer:* Keep the `service` label in the query and apply **Labels to fields** or an input format exposing separate fields, then arrange with Organize.

**Q4.** Why does Organize fields not work well out of the box on two unmerged queries?

*Answer:* As documented, Organize fields by name targets a single compatible query/result frame; multiple queries typically need Join/Merge/Series to rows first.

**Q5.** Does Sort after Limit 5 guarantee the top-5 Max RPS across the entire dataset?

*Answer:* No. Limiting first can discard higher values; sort then limit on received data, or apply backend top-N appropriately.

**Q6.** When computing the Mean of three RPS samples, can you call the result total requests?

*Answer:* No. Mean is average requests/s across samples; total requests over an interval requires counter semantics such as `increase()` over a defined window.

**Q7.** A string field `"1520"` needs to turn red at ≥1,000 ms. Which steps must you verify?

*Answer:* Convert field type to Numeric if needed, set unit milliseconds, and configure matching thresholds. Renaming the column does not change type.

**Q8.** Do Series to rows and Rows to fields transform in the same direction?

*Answer:* No. Series to rows stacks series samples into rows, whereas Rows to fields pivots rows into fields on compatible inputs.

**Q9.** A dashboard uses Organize to hide `trace_id` for viewers. Does that guarantee viewers cannot receive `trace_id` in the response?

*Answer:* No. UI column hiding is not a permission boundary; filter/authorize at the source.

**Q10.** Why must Time and `service` be preserved when turning JSON logs into a Table?

*Answer:* So responders can pinpoint exact events, cross-check in Explore, filter by service, and open correlated traces. Dropping Time or misjoining rows breaks investigative context.

## 25. References and Version-Verification Points

The transformations covered here are documented in Grafana, though option names, editor layouts, and multi-frame behavior vary by version. Check when implementing:

- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Series to rows; Reduce and Series to rows mode; Organize fields by name; Prepare time series; Labels to fields; Rows to fields; Time series to table; Extract fields; Convert field type; transformation order and debugging.
- [Grafana — Calculation types](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/calculation-types/): semantics of Last, Mean, Max, Sum/Total, Count, and version-supported reducers.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): Range/Instant queries, labels, and PromQL.
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/): LogQL, log labels, and log field extraction.
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/): querying traces and pivoting from logs carrying trace IDs.

Official docs verify **feature names**, yet cannot replace checking **schemas, labels, time ranges, units, and permissions** against live lab data.

## 26. Summary

**Converting series to rows** and **reorganizing tables** are two distinct tasks: **Series to rows transformation** turns multiple time series into `Time | Metric | Value` observations; **Reduce → Series to rows** collapses each field/series into a summary row with Last/Max/Mean columns; **Organize fields by name** adjusts column order, naming, and visibility on compatible single-query/frame results.

To build trustworthy Table panels, identify whether data is **long, wide, or reduced**, order transformations carefully, verify math via Explore/Inspect, and preserve labels, timestamps, units, and raw values needed for drilldown. **Labels to fields, Prepare time series, Rows to fields, Extract fields, Convert field type, and Join/Merge** handle diverse inputs, yet never fix flawed semantics or missing data.

An effective Grafana dashboard lets responders pivot seamlessly from **metrics summary tables** to **historical charts, Loki logs, and Tempo traces** without losing context. Successful data transformation is not merely "a neat-looking table"—it means **every row has clear meaning, every calculation is verifiable, and configurations survive saving and provisioning**.
