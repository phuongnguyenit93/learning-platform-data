# Distinguishing Formatting Changes from Data Value Changes in Grafana

## 1. Goal: Looking Different Does Not Mean the Numbers Changed

In Grafana, the exact same value from a data source can be displayed in multiple forms: `0.025`, `2.5%`, `0.03` after rounding, or a yellow status indicator. Viewers can easily mistake these different presentations for **different measurements**. In reality, some actions only **change the presentation (formatting)**, whereas other actions **compute, cast, filter, or aggregate**, altering the values or dataset that the panel uses.

This lesson belongs to the **Field Customization** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module: designing Grafana dashboards to query and visualize metrics from Prometheus, logs from Loki, traces from Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, learners will be able to:

1. Distinguish between **raw source data**, **query results**, **post-transformation data frames**, and **displayed values**.
2. Know when changing **unit, decimals, display name, value mappings, colors, and thresholds** does not alter numeric values in the data.
3. Identify operations that **actually produce new values**, such as PromQL/LogQL/SQL calculations, Calculate field, Reduce, Group by, and Convert field type.
4. Configure field standard options and overrides appropriately per series/column without misassigning units and thresholds.
5. Verify results using Explore, Table/Inspect, Query inspector, and boundary-value checks.
6. Avoid using visual changes to mask `No data`, create the illusion of a healthy system, or replace permissions and alert rules.

> **Core Principle:** Before editing a field, decide whether you want to **change the label/reading format** or **change the quantity/formula**. Units and colors can alter how viewers interpret a number, but they **do not fix metric definitions** or what the backend recorded.

## 2. Four Layers to Keep Separate

A value in a panel passes through these conceptual layers:

```mermaid
flowchart LR
    A[Data source<br/>raw metrics/logs/traces]
    B[Query / Expressions<br/>filter, rate, ratio, aggregate]
    C[Data frame<br/>Transformations, field types]
    D[Field configuration<br/>unit, decimals, name,<br/>mapping, thresholds]
    E[Visualization<br/>Stat, Table, Time series...]
    A --> B --> C --> D --> E
```

**Layer A — Storage source:** Prometheus stores counters, gauges, and histograms; Loki stores log lines; Tempo stores traces/spans. Changing a panel alone does not make Prometheus record extra samples or Tempo emit more traces.

**Layer B — Query:** PromQL, LogQL, TraceQL, SQL, or query/expression calculations can produce **result values different from** the raw source data. For example, `rate(http_requests_total[5m])` turns a cumulative counter into a requests/second rate.

**Layer C — Data frame and transformations:** Grafana receives results as fields and rows; it can convert types, compute new fields, reduce series, group, join, filter, or sort. These operations can change **the input data seen by the visualization**, though they do not update data stored in the backend.

**Layer D — Field configuration:** Standard options and overrides describe **how fields are presented**, such as display name, unit, decimal places, min/max, thresholds, and value mappings. Under normal conditions they **do not recalculate numeric values in the data frame**.

**Layer E — Visualization:** Table, Stat, Gauge, Bar gauge, Time series, Logs, or Trace view renders the data. A panel type may apply a Reduce operation to extract one representative value; viewers need to know **what calculation that is**, rather than concluding from appearance alone.

### 2.1. Running Example: HTTP 5xx Error Ratio

Suppose valid data for `checkout` yields an error ratio result:

```text
Raw query result:              0.025
Field unit:                    Percent (0.0-1.0)
Decimals:                      1
Displayed value:               2.5%
Data-frame numeric value:      0.025
```

If `Decimals` is changed from 1 to 0, the displayed result may become **3%**. The underlying numeric value **is still 0.025**, not because the error rate jumped from 2.5% to 3% due to new application errors. Conversely, adding a `value * 100` calculation in the query or transformation turns the new numeric result into **2.5**; in that case, you must use the unit corresponding to the **0–100** range.

## 3. Classification Table: Formatting Only vs. New Data?

| Operation in Grafana | Changes Display? | Changes Values/Dataset Used by Panel? | Note |
|---|---|---|---|
| **Unit** (seconds, bytes, percent...) | **Yes** | Normally **no** | Formats by unit; picking the wrong unit distorts the meaning |
| **Decimals** | **Yes** | **No** | Rounds for display; does not round query results |
| **Display name** | **Yes** | **No** | Renames displayed label; does not rename backend labels |
| **Color scheme, thresholds** | **Yes** | **No** | Display colors/thresholds are not alert rules |
| **Value mappings** | **Yes** | **No** | E.g., 1 → "UP", 0 → "DOWN"; raw values remain 1/0 |
| **Gauge Min/Max** | **Yes** | **No** | Display scale changes; does not edit raw values |
| **Field overrides** applying the above | **Yes** | Usually **no** | Applies only to matched fields; verify scope |
| **Query: rate, ratio, sum, histogram_quantile** | Can alter interpretation | **Yes**, produces new result values | Does not alter stored data in Prometheus |
| **Transformation: Calculate field** | Possibly | **Yes**, creates new field/values | E.g., multiply by 100, compute ratio |
| **Transformation: Reduce** | Possibly | **Yes**, reduces points to one value | `Last`, `Mean`, `Max` are not equivalent |
| **Transformation: Group by / Join** | Possibly | **Yes**, alters result table | Requires valid keys, units, and aggregation |
| **Transformation: Convert field type** | Possibly | **Possibly**, changes representation/type | Bad parsing can produce nulls or precision loss |
| **Transformation: Filter data by values** | Possibly | **Yes**, alters row set | Filtered rows are removed from the panel |
| **Query filter / dashboard variable** | Not just formatting | **Yes**, changes query scope | Variables are filters, not access controls |

**Distinguish two meanings of "values unchanged":** changing field configuration normally does not alter numeric values in the data frame; changing transformations/queries can alter **panel results**, yet still **does not overwrite samples/logs/traces stored in the backend**. Changing source data requires modifying instrumentation or pipelines and managing data lifecycle in the respective system.

## 4. Standard Options: Proper Field Formatting

In the Panel editor, field Standard options (exact names vary by Grafana version/visualization) typically include `Unit`, `Decimals`, `Display name`, `Min/Max`, `Color scheme`, `No value`, or related items.

### 4.1. Unit: How Numbers Are Read, Not a Numeric Formula

Some examples:

| Query Value | Actual Quantity | Appropriate Unit | Displayed Meaning |
|---|---|---|---|
| `0.025` | Error ratio (0–1) | **Percent (0.0–1.0)** | 2.5% |
| `2.5` | Error ratio multiplied by 100 | **Percent (0–100)** | 2.5% |
| `0.250` | Duration in seconds | **seconds** | 0.25 s or 250 ms depending on formatter |
| `250` | Duration in milliseconds | **milliseconds** | 250 ms |
| `1048576` | Bytes | **bytes** | Displayed as KB/MB or KiB/MiB per standard |
| `120` | HTTP requests/second | **requests/s** if available | 120 requests/s |
| `0.8` | CPU cores from CPU-seconds/second | **cores** | Not automatically 80% CPU |

Changing a field from **seconds** to **milliseconds** in the unit menu **does not guarantee the numeric data is multiplied by 1000**. If the query returns `0.250` seconds and you declare `milliseconds`, Grafana may interpret that number as `0.250 ms` instead of 250 ms. Choose **the actual unit of the raw number** so the formatter renders an appropriate prefix, or **compute a real unit conversion** and then declare the new unit. Always cross-check raw query output against unit labels.

**SI vs. IEC bytes:** rendering as `MB` (powers of 1000) vs. `MiB` (powers of 1024) differs. Raw byte counts do not change simply because you choose one display standard; do not label values "MB" when the system expects MiB or vice versa.

### 4.2. Choosing Between 0–1 and 0–100 Percent Scales

Grafana provides two common percent types:

- **Percent (0.0–1.0):** `0.025` renders around **2.5%**.
- **Percent (0–100):** `2.5` renders around **2.5%**.

These two options serve **two different raw value domains**. Choosing the wrong one can skew a dashboard's error rate by **100x**. For example, `0.025` with Percent (0–100) is read as **0.025%**, not 2.5%.

```promql
# Returns 0-1 ratio: use Percent (0.0-1.0)
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
```

If you write `100 * (the expression above)`, the query returns the **0–100** domain and requires the matching Unit. Do not both multiply by 100 in the query and select the 0–1 Unit. In this example `http_requests_total`/label `status` are illustrative and must be verified in Explore before production use.

### 4.3. Decimals: Fewer Digits, Not Higher Accuracy

Assume raw `0.02483` and unit Percent (0.0–1.0):

| Decimals | Example Display | Numeric Query Value |
|---|---|---:|
| 3 | 2.483% | 0.02483 |
| 2 | 2.48% | 0.02483 |
| 1 | 2.5% | 0.02483 |
| 0 | Around 2% with standard rounding | 0.02483 |

If a number is very small, e.g., raw ratio `0.00004`, displaying too few digits can make viewers see **0%** and assume there are truly no errors. Choose appropriate precision and context, using Tables/tooltips with more digits when needed. **More decimal places do not make a metric more accurate than the source measurement.**

### 4.4. Display Name: Renaming for Readability

Prometheus series can carry long names with many labels. Field display name or an override can render:

```text
Actual metric/query name: http_requests_total{service="checkout",environment="prod"}
Panel/legend name:        Checkout · HTTP requests/s
```

Changing the legend **does not rename the stored metric**, does not create a new `service` label, and does not make dashboard variables filter by the display name. If you need to rename a field inside the **data frame** for a subsequent transformation step, use an explicit query/transformation operation—do not assume `Display name` always alters the schema.

### 4.5. Min/Max and Scale: Changing the Ruler, Not the Number

On a Gauge displaying queue utilization raw `0.82`:

- Min=0, Max=1: the bar reflects 82% of the **0–100%** scale.
- Min=0, Max=0.9: the same raw `0.82` appears much closer to the end of the bar.

**No new measurement occurred.** Changing min/max only changes **the relative visual** and can trick viewers into thinking "utilization" increased when the scale changed. Only pick bounds with a clear basis (capacity, SLO, or clearly documented observation range); avoid auto-ranging when a dashboard needs state comparison across views.

Similarly, linear/logarithmic axes or null connection modes in Time series can change line shape without changing raw samples. Annotate clearly when scales differ.

## 5. Value Mappings and Thresholds: Changing Interpretation

### 5.1. Value Mappings Do Not Rewrite Raw Values

Suppose metric `up{job="checkout"}` returns:

| Raw | Value Mapping | Displayed Text |
|---:|---|---|
| 1 | Value=1 → `UP` | UP |
| 0 | Value=0 → `DOWN` | DOWN |
| null | Special value or explicit No value | No data / No samples |

`up` is the **target scrape status**, not a statement that the whole application is serving requests properly. Mapping 1 → "Operating normally" can be an **over-interpretation**; "Scrape OK" is usually more accurate.

Value mappings can map **a single value, a range, or special cases** depending on field type/version. For example, classifying error ratios into `Normal` / `Warning` / `Critical` at the display layer keeps the raw error ratio untouched unless a transformation is used. Do not use value mapping to hide queries returning null or stale measurements.

### 5.2. Thresholds Color by Value, Without Recalculating Ratios

Suppose a query returns 5xx ratio `0.025`, unit Percent (0.0–1.0), and the operations team selects **illustrative thresholds** of 1% warning and 3% critical. In **Absolute** threshold mode, configure raw values:

- Base: green;
- threshold `0.01`: yellow;
- threshold `0.03`: red.

The result `0.025` displays as **2.5%** and takes the yellow-zone color. **The color does not change 0.025 into 0.01 or 0.03.** There is no universal 1%/3% threshold for every system; thresholds must reflect real SLOs, configurations, and owning team responsibilities.

In **Percentage** threshold mode, breakpoints may be computed relative to the field's Min and Max. `Percentage=85` with Min=10, Max=30 corresponds to **27** (10 + 0.85×20), not raw 0.85 or 85. **Threshold Percentage is not the same as Unit Percent (0.0–1.0)**; these two concepts are frequently confused.

### 5.3. Panel Colors Differ from Alert Rules

Field thresholds, Color schemes, and Value mappings are **panel display settings**. They **do not configure Grafana Alerting**, do not create background evaluation rules, and do not send notifications.

Alerting requires a separate alert rule: query expression and reduction, condition/threshold, evaluation interval, pending period, No Data/Error behavior, and notification routing per the existing setup. Both places should share **the same quantity definition, unit, and time semantics**, but never assume changing panel colors changes alerts.

## 6. Field Overrides: Formatting the Right Field Without Touching Backend

When a panel has multiple series/columns, applying a single unit or decimal count to **every field** causes errors. Grafana supports **field overrides** to apply display options to fields matched by **name, regex, or field type** (exact matchers vary by version).

Example Table returning three fields:

| service | error_ratio | p95_seconds |
|---|---:|---:|
| checkout | 0.025 | 0.320 |
| catalog | 0.004 | 0.145 |

Configure:

- `error_ratio`: Percent (0.0–1.0), Decimals 1, Display name "HTTP 5xx ratio".
- `p95_seconds`: seconds, appropriate Decimals, Display name "p95 latency".
- `service`: string, Display name "Service"; **do not** attach a numeric unit.

If a single Percent unit is set for the whole Table, latency `0.320 seconds` may be misdisplayed as **32%**, completely corrupting its meaning.

### 6.1. A Workflow for Creating Overrides

1. In the Panel editor, run the query and inspect raw data first.
2. Open **Overrides** and choose a matcher for the exact field (`error_ratio`, `p95_seconds`, or a controlled regex).
3. Add properties such as Unit, Decimals, Display name, Thresholds, or Color.
4. Preview the panel with **multiple series or multiple fields** to verify the override does not match unintended fields.
5. Change dashboard variables/time range and verify whether field names/labels change and whether matchers still hold.
6. Use Inspect/Table to compare raw vs. formatted values. Document key override rationales in the panel description.

**Regex pitfall:** an overly broad regex override might match both `error_ratio` and `success_ratio`; both share the same unit, yet **good/bad direction is inverted**. Applying red to high values of both would suggest a high success ratio is bad. Configure thresholds separately for each quantity.

### 6.2. Transformation Rename Differs from Display Name

**Display name** changes how a field name is displayed. By contrast, a transformation like **Organize fields by name** can **rename a field in the panel's resulting data frame**, reorder, or hide fields before display; this impacts downstream processing depending on transformation order. Neither alters the schema stored in Prometheus, Loki, or Tempo. Standardizing metric labels at the source requires instrumentation/collector/backend changes, not just editing fields in Grafana.

## 7. Operations That Actually Change Query Values or Data Frames

### 7.1. Query Calculations: PromQL, LogQL, and SQL

In Prometheus, from a request counter you can compute throughput:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Raw `http_requests_total` is a **cumulative count**; the new query returns **requests/second**. Changing the raw counter's unit to "requests/s" is **not** equivalent to using `rate()`.

Loki has metric queries:

```logql
sum by (service) (
  rate({service="checkout", environment="prod"} |= "timeout" [5m])
)
```

This query returns **log lines/second** computed from log records; it differs from a raw log query returning individual lines. Changing the unit on a Logs panel cannot turn text lines into a log rate.

PostgreSQL example in Grafana:

```sql
SELECT
  service,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600)
    * 100.0 / NULLIF(COUNT(*), 0) AS error_percent
FROM http_requests
WHERE $__timeFilter(created_at)
GROUP BY service;
```

This is an illustrative SQL query, not universal syntax across all data sources. Because it multiplies by **100**, `error_percent` lies in **0–100** and should use Percent (0–100); for 0–1, drop `*100.0` and set Unit (0.0–1.0). `NULLIF` avoids division by zero, though the query still relies on meaningful source records. Tables and columns are examples to verify when implementing.

### 7.2. Calculate Field: Calculations Creating New Fields

Suppose a data frame contains:

| service | error_ratio |
|---|---:|
| checkout | 0.025 |
| catalog | 0.004 |

Using the **Add field from calculation** transformation (or equivalent field calculation) to multiply `error_ratio × 100` adds `error_percent`:

| service | error_ratio | error_percent |
|---|---:|---:|
| checkout | 0.025 | **2.5** |
| catalog | 0.004 | **0.4** |

This is a **new data value at the panel result layer**, not just formatting. The unit of `error_percent` is Percent (0–100). If you keep using Percent (0–1), the value will effectively be multiplied by 100 again when rendered.

**When is a real calculation needed?** When the new value will be used in downstream calculations, joins, threshold comparisons with other normalized data, exports requiring a specific numeric range, or when the business formula actually changes. If you only want viewers to read "2.5%", setting the proper Unit on raw `0.025` is sufficient and less risky.

### 7.3. Reduce: Multiple Points into One Representative Value

A Range query might return these error ratio values:

| time | error_ratio |
|---|---:|
| 10:00 | 0.010 |
| 10:05 | 0.050 |
| 10:10 | 0.015 |
| 10:15 | 0.025 |

If Stat/Gauge applies a reduction (Reduce):

- **Last = 0.025**: the last value in the series.
- **Max = 0.050**: the highest peak among the points considered.
- **Mean = 0.025**: the simple average of the four values in this example.

With the same Unit Percent (0–1), they display **2.5%**, **5.0%**, and **2.5%** respectively, yet their **meanings differ**. The `Mean` of per-step error ratios does not necessarily equal **total errors / total requests** over the entire interval if traffic varies across timestamps. If the goal is the interval-wide error ratio, compute the exact numerator/denominator over the same population and window—do not expect Reduce Mean to do it automatically.

### 7.4. Convert Field Type: Changing Structure/Type, Not Just Printing

For example, a data source returns `"42"` as a **string**; Grafana's `Convert field type` transformation can parse it into **number** 42. Upon conversion, the values used for math and filtering change from strings to numbers; invalid strings may become null.

Similarly, parsing text timestamps into **time** requires matching format and timezone; a date-looking string does not automatically become an accurate timestamp. Do not call Convert field type "just cosmetics" because this step can lose information or create invalid values if parsing fails.

### 7.5. Group, Join, and Filter

**Group by** can sum multiple pods into one service; **Join by field** merges two tables by key; **Filter data by values** drops rows failing a condition. These alter **the panel's dataset**, not just colors or labels.

For example, summing CPU `cores` across three pods can yield total cores used, whereas averaging three pod **p95 latencies** does not produce the service-wide p95. Choose aggregations based on the mathematics of the quantity, not simply what transformations exist.

## 8. Distinguishing Raw Data, Post-Transform Values, and Displayed Values

A verification workflow should compare **three conceptual columns**:

| Verification Level | Example with 5xx Ratio | What Does It Help Catch? |
|---|---|---|
| **Query response / backend values** | `0.025` | Does the query return the expected 0–1 domain? |
| **Post-transformation data frame** | `0.025` or `2.5` if multiplied by 100 | Did Calculate/Reduce/Join/filter change the numbers? |
| **Displayed value** | `2.5%`, `3%`, or `Warning` | Do formatters/mappings/thresholds mislead viewers? |

**Recommended sequence:**

1. Run the query in **Explore**; inspect time range, labels, source, and raw numeric values.
2. In the Panel editor, switch to **Table/Inspect** to view received fields and numbers.
3. Inspect the **Transformations** list and check before/after outputs per step if the UI allows.
4. Open **Query inspector** to compare the query/request/response sent and returned by the plugin (feature and placement vary by version).
5. Check **Field standard options + Overrides** to see which unit, decimals, mapping, and thresholds apply to which field.
6. Compare visuals in Stat/Gauge/Time series against the values above; test a boundary value and a No data case.
7. Save a panel description stating raw quantity, formula, reduce method, unit, and color meanings.

In some Grafana versions, Inspect Data includes a toggle to apply/bypass transformations; defaults and button labels may differ. Do not assume the Inspect table is always "raw data" if the panel has transformations. Query inspector and running a minimal query in Explore provide an independent cross-check.

## 9. Common Traps with Metrics, Logs, and Traces

### 9.1. Prometheus: A Counter Does Not Become a Rate by Changing Unit

`http_requests_total = 900000` is the cumulative total of a counter at a point in time. Setting the unit "requests/s" on the raw field only **attaches a requests/s presentation**; it does not compute a rate.

To get a rate, you need a query such as `rate(http_requests_total[5m])` after verifying the metric is a counter; for total requests over 30 minutes, use `increase(counter[30m])` accounting for extrapolation and counter resets. Changing unit is not equivalent to changing the formula.

### 9.2. A CPU Cores Gauge Does Not Become CPU Percent Without a Denominator

Suppose `rate(container_cpu_usage_seconds_total[5m])=0.8`. This value is normally interpreted as **0.8 CPU cores**. To get CPU ratio relative to a 2-core quota, you need reliable quota data and the calculation `0.8/2 = 0.4` (40%). Selecting Unit Percent (0–1) on raw 0.8 renders 80%, but that is **80% of what?** Without a denominator, that percentage has no basis.

### 9.3. Loki: Renaming Log Levels Does Not Turn Logs into Metrics

A JSON log event like:

```json
{
  "service": "checkout",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4f2c8ab40ff14708a68237b613bad4d1"
}
```

Value mapping `error → "Error"` only changes displayed text. To chart the rate of **error log lines/second**, you need a LogQL metric query with `rate(...[5m])` and real filters/labels; to get **HTTP 5xx ratio**, you need a request denominator and proper HTTP instrumentation. An ERROR log line may be emitted outside a request, or multiple lines may come from one request.

### 9.4. Tempo: Formatting One Span's Duration Does Not Yield Service-Wide p95

In Tempo, a trace contains multiple spans with durations. Switching duration display from seconds to milliseconds improves span readability, yet it cannot turn **a single 800 ms span** into **800 ms p95 latency** across thousands of requests. p95 requires aggregating over a **sample distribution** with appropriate collection and sampling; use instrumented histogram metrics or pipeline-generated span metrics if supported.

Moreover, changing a trace/span display name in the UI does not change the resource/span attributes that TraceQL queries search against. Standardizing `service` identifiers across sources requires configuring telemetry and corresponding links.

## 10. Illustrative Panel Setup: One Query, Three Ways to Display

Suppose a verified Prometheus query returns `error_ratio = 0.0248` for checkout at evaluation time.

### Option A — Display Formatting Only

In a **Stat panel**:

- Value: `0.0248` (unchanged).
- Unit: **Percent (0.0–1.0)**.
- Decimals: **2**.
- Display name: **Checkout · HTTP 5xx ratio**.
- Absolute Thresholds: 0.01 warning, 0.03 critical, per **illustrative** policy.

The panel displays around **2.48%**, colored by thresholds. **No actual multiplication by 100 occurs in the data frame just because Unit is Percent (0–1).**

### Option B — Changing Data at the Panel Layer

Keep the raw query 0.0248, but use the **Calculate field × 100** transformation to create `error_percent=2.48`, then:

- Unit: **Percent (0–100)**.
- Absolute Thresholds: **1** and **3**.
- Decimals: **2**.

Viewers still see **2.48%**. However, the post-transformation data frame contains a different numeric field, and downstream transforms operate on 2.48; failing to update thresholds from 0.01/0.03 to 1/3 causes wrong alerting colors.

### Option C — Changing the Query at the Backend

Change the PromQL expression to `100 * (numerator/denominator)` to return **2.48** directly; unit and thresholds match Option B. Raw counter records in Prometheus remain untouched. This is convenient when many panels share the 0–100 domain, provided formulas are consistent and transformations do not multiply by 100 a second time.

| Scenario | Query Result | Post-Transform Frame | Correct Display | Raw Warning Threshold |
|---|---:|---:|---|---:|
| A: Format Percent 0–1 | 0.0248 | 0.0248 | 2.48% | 0.01 |
| B: Calculate ×100 | 0.0248 | 2.48 | 2.48% | 1 |
| C: Query ×100 | 2.48 | 2.48 | 2.48% | 1 |

**Identical "2.48%" text does not guarantee identical numeric fields.** When joining series, setting thresholds, exporting data, or building alert rules, you must know whether the data is in 0–1 or 0–100.

## 11. No Data, 0, NaN, and Stale Values: Do Not "Beautify" Away Failures

| Case | Possible Meaning | Safe Handling |
|---|---|---|
| **0** | Numeric result is genuinely 0 per current query and telemetry | Display 0 after verifying source |
| **Null/No data** | Query returned no valid value/series | Flag missing data; check labels, time range, scrape/ingest |
| **NaN/Inf** | Undefined calculation, often zero denominator | Fix formula; handle undefined cases intentionally |
| **Stale last value** | Reduce Last/Last not null holds a point from before pipeline stopped | Show freshness or check timestamp/scrape |
| **Small value rounded to 0** | Formatter has too few digits | Increase decimals, inspect raw, document detection floor |
| **Mapping null to "OK"** | Misleading display rule | Use "No data" or a distinct state |

**Do not use Value mapping/No value to turn null into "Healthy".** It does not restore lost data; it only hides pipeline failures from on-call engineers. In Grafana Alerting especially, configure No Data/Error handling in the alert rule instead of relying on panel colors.

A Stat using `Last not null` can still display 0.5% when the last sample arrived 2 hours ago. Calling something "current" requires data freshness checks, proper time range/rule settings, and source health visibility—not just setting Display name to "Current".

## 12. Security and Operational Boundaries of Field Customization

**Hiding fields, renaming, value mapping, and transformations are panel-level data presentation/processing**, and do not replace:

- Data source/folder/dashboard access permissions managed by Grafana and backend/gateways.
- Tenant isolation, query scoping, and removing PII/secrets at the backend or ingestion pipeline.
- Dashboard edit permissions, version control, and provisioning to prevent unreviewed changes to production thresholds/mappings.

For example, a table contains `user_email` alongside `error_ratio`. Using **Organize fields** to hide email from the table **must not be treated as PII protection**, because the data may still be returned in the query response/query inspector, exported, or exposed via data links depending on configuration. Sensitive fields must be stripped or restricted **at the source/query and access control layers**.

Similarly, if dashboards are provisioned from JSON/config, `fieldConfig.defaults` and `fieldConfig.overrides` may be defined as code; UI edits may be overwritten by provisioning. When updating units or thresholds, edit the dashboard's source of truth, review diffs between **formatting** and **query/transformations**, and verify against sample datasets.

## 13. Quick Check Flow When Panel Numbers "Change Unexpectedly"

```mermaid
flowchart TD
    A[Panel value looks different]
    B{Query in Explore<br/>returns expected raw number?}
    C[Check source, labels,<br/>time range, and query]
    D{Post-transform data frame<br/>has the same value?}
    E[Check Calculate, Reduce,<br/>Group, Join, Convert type]
    F{Only presentation differs?}
    G[Check Unit, Decimals,<br/>Display name, mappings,<br/>thresholds, overrides]
    H[Cross-check query/frame/display<br/>and quantity definition]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|Yes| G
    F -->|Unclear| H
    C --> H
    E --> H
    G --> H
```

### Pre-Save Dashboard Checklist

- [ ] Can you describe the quantity, measurement source, population, time range, and raw unit?
- [ ] Does Unit match the **data domain** (0–1 vs. 0–100, seconds vs. milliseconds)?
- [ ] Does Decimals only aid readability without masking tiny values as 0?
- [ ] Does Display name avoid claiming backend metric/label changes?
- [ ] Do Overrides match the right fields without misapplying colors/units?
- [ ] Are Absolute Thresholds entered in **raw values** or correctly matched post-transform values?
- [ ] Do Value mappings separate No data, 0, and error states?
- [ ] If using Calculate/Reduce/Join, are the new values and aggregation math verified?
- [ ] Are red/green panel colors clearly distinguished from configured alerting rules?
- [ ] Is sensitive data protected at the source/permissions layer rather than merely hidden in UI?
- [ ] Have raw query, data frame, displayed values, and boundary cases been compared?
- [ ] Does the dashboard/provisioning description document which fields changed formulas vs. formatting only?

## 14. Lab Exercise: One Formatting Bug, One Real Calculation

**Assumed Context:** A `prod` checkout dashboard uses Prometheus with counter `http_requests_total` having labels `service`, `environment`, `status`. Loki holds JSON logs with `level` and `trace_id`; Tempo stores traces. The on-call team sees panel `Checkout 5xx` showing 0.025% while the query returns raw 0.025.

### Part A — Identifying the Formatting Bug

1. In **Explore**, run the query computing 5xx ratio with matching numerator/denominator and rate window. Record raw `0.025`.
2. In the Stat panel, check the current Unit. Explain why **Percent (0–100)** displays 0.025%, whereas **Percent (0.0–1.0)** displays 2.5%.
3. Fix the Unit while keeping the query unchanged; capture/record both raw and formatted numbers. This is **formatting**, not a new query.
4. Change Decimals 2 → 1 → 0 and explain why the displayed value changes while raw remains 0.025.
5. Set Absolute thresholds to 1% warning and 3% critical; state the matching raw thresholds for a 0–1 query (**0.01, 0.03**).

### Part B — Performing a Real Calculation

6. Create a new field `error_percent = error_ratio × 100` using Calculate field if your version supports it.
7. Select Percent (0–100), Absolute thresholds 1 and 3; compare results with Part A. Explain why both display 2.5% yet **post-transformation values differ**.
8. Switch Reduce from Last to Max over a window containing a spike; record that the number changes due to the **Reduce operation**, not formatting.
9. Remove the Calculate transformation and change only Unit without updating thresholds; observe why warning colors break.

### Part C — Cross-Signal Verification

10. Create a Table with `service`, `error_ratio`, and `p95_seconds`. Use overrides to set Percent (0–1) for ratio and seconds for latency; explain why the same unit cannot serve both.
11. In Loki, view an ERROR log and try mapping `error → "Error"`. Distinguish this text mapping from a `rate(...)` metric query counting log lines/s.
12. Open a Tempo trace with a duration and change duration formatting if UI supports it; explain why that does not yield service-wide p95 latency.
13. Test `No data`/Last not null with a stale value: propose a clear message instead of mapping to "OK".
14. Outline the drilldown path when 5xx ratio is high: Stat/Time series → Loki logs for same service/time range → Tempo by trace ID; verify viewer permissions and provisioning.

### Evaluation Criteria

| Competency | Evidence of Mastery |
|---|---|
| Layer separation | Identifies raw backend, query result, post-transform frame, and formatted display |
| Units and decimals | `0.025` displays as 2.5% without multiplying in the query |
| New values | Calculate ×100 outputs new raw `2.5`, using Percent (0–100) |
| Thresholds | Knows 0.01/0.03 differ from 1/3 due to domain |
| Reduce | Last/Max/Mean are calculations with distinct meanings |
| Overrides | Unit/formatting scoped per field without misapplication |
| Safety | Does not mask No data via mappings or hide PII solely in UI |
| Signal linking | Does not confuse log/trace formatting with metric calculation from logs/traces |

## 15. Self-Check

1. Raw `0.018` is the HTTP 5xx ratio. To display 1.8%, should you fix Unit or multiply by 100 in the query? Which one changes data-frame numbers?
2. Raw `0.4` is CPU cores. Why can setting Unit Percent (0.0–1.0) to show 40% be wrong?
3. `Decimals=0` makes a 0.4% error ratio display 0%. Can you conclude the service has zero errors?
4. Does mapping `up=1` to `OK` alter raw `up`? From `up=1`, can you conclude all requests succeed?
5. A Gauge has raw 0.85 with Min=0, Max=1, then Max is changed to 2. Does the numeric value change? What might viewers misread?
6. A Stat displays "Last=2%", while Time series shows a 10% spike. Switching Stat to Max—did the raw query change? What does the displayed value represent?
7. Why must both Unit and thresholds change when using a ×100 transformation?
8. Why does hiding an email column in a Table not replace data access control?

**Hints:** (1) Unit 0–1 only changes formatting, ×100 creates new values; (2) missing quota/capacity; (3) no, inspect raw; (4) no, `up` only reflects target scraping; (5) raw number unchanged, gauge fill ratio changes; (6) Reduce changes the representative statistic, not backend samples; (7) raw domain changes from 0–1 to 0–100; (8) data may still exist in the query/response.

## 16. Key Takeaways

**Changing formatting (field configuration)** makes numbers **present differently**: unit, decimals, display name, color, thresholds, min/max, and value mappings. **Changing data values at the result layer** computes or transforms numbers/fields: PromQL `rate/ratio`, LogQL `count_over_time/rate`, SQL calculations, and Grafana transformations like Calculate field, Reduce, Group by, Join, and Convert field type. Both groups can produce **the same on-screen text** while holding different values for downstream calculations or alerts. When designing Grafana dashboards across metrics–logs–traces, always verify **raw → query → frame → display**, keep units and denominators accurate, show `No data` honestly, and never use colors/formatting as substitutes for alerting or permissions.
