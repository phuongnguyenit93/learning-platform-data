# Distinguishing Server-Side Expressions from Panel Data Transformations

> **Chapter:** Data Joining and Calculations  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

When designing a service health table, learners can calculate the **HTTP 5xx error ratio** in three ways: writing the division directly in **PromQL**, combining two queries with a **Grafana server-side expression**, or joining two tables and using a **panel transformation** to add a calculated column. All three paths can produce the exact same number on screen, yet their **execution location, input data, missing-data behavior, cost, and alerting eligibility differ substantially**.

This topic is easily confused because both **Expressions** and **Transformations** live in the panel editor and both can offer operations named “Reduce”, “Math”, or “Join”. However, these are two separate computation systems: the expression engine executes **on the Grafana server**, whereas the transformation pipeline processes **results for panel presentation**. Never assume every calculation configured in Grafana runs inside Prometheus, or that a table calculated in the frontend is automatically consumed by Grafana Alerting.

This lesson guides you through choosing the execution layer, using **RefID A/B/C**, applying Math–Reduce–Resample, understanding SQL expressions in supported versions, contrasting them with transformations such as **Join by field**, **Add field from calculation**, and **Organize fields**, and validating a realistic scenario before publishing to dashboards or alerting.

**Learning outcomes:** Learners can identify whether a calculation runs at the data source, Grafana server, or panel; construct unit-consistent metric divisions; handle label and timestamp alignment; distinguish absent series from 0; select the right join type; recognize alerting, performance, permission, and provisioning limits; and verify outputs using hand calculations and Inspect.

## 1. Three Processing Layers to Distinguish

~~~mermaid
flowchart TD
    S["Sources: Prometheus / Loki / Tempo / SQL"] --> Q["Query at data source: PromQL, LogQL, TraceQL, SQL..."]
    Q --> G["Grafana backend receives results"]
    G --> E["Server-side expressions: Math / Reduce / Resample / SQL"]
    E --> F["Data frames sent to panel"]
    F --> T["Panel transformations: Join, Merge, Reduce, Calculate, Filter..."]
    T --> V["Visualization + field overrides + data links"]
    E --> A["Grafana-managed alert rule: evaluated server-side when configured independently"]
~~~

The diagram above shows the **logical path**. When a panel uses no expressions, query data flows directly to panel processing; when an alert rule is configured separately, it executes the **rule's** own queries and expressions, regardless of whether anyone has a dashboard open.

| Layer | Where It Runs | Examples | Output / Purpose |
|---|---|---|---|
| **Source query** | **Prometheus/Loki/Tempo/SQL backend** by data type | `sum by (service)(rate(...))` | Select/aggregate data with source-native semantics |
| **Grafana server-side expressions** | **Grafana backend**, after fetching query results | Math `$A / $B`, Reduce, Resample, SQL expression | Derive new results from existing queries/expressions |
| **Panel transformations** | In the **frontend/panel processing path** before visualization | Join by field, Add field from calculation, Filter/Organize fields | Reshape, join, and calculate data for one panel to display |
| **Visualization/field options** | Panel presentation layer | Unit, decimals, color thresholds, legend | Help viewers read results accurately without changing source formulas |

**Key point:** A server-side expression is **not** PromQL or a SQL query running on the underlying database. Grafana **pulls data from the source first**, and then the expression engine processes it on the **Grafana server**. Therefore, if Prometheus can already compute a division accurately, consider letting Prometheus do it rather than transferring numerous series to Grafana merely to divide two columns.

## 2. Why Identical Results Are Not Enough to Treat Two Approaches as Equivalent

Suppose a dashboard needs to show:

~~~text
HTTP 5xx ratio = 5xx requests / all requests
~~~

With two numbers at a single timestamp, both a Math expression and Add field from calculation can compute `3 / 120 = 0.025 = 2.5%`. However, once the data involves:

- **Multiple services:** checkout, payment, inventory.
- **Multiple timestamps:** A and B may not share the same points.
- **Multiple sources:** errors stored in one system, total traffic in another.
- **Missing data:** a service has total requests but lacks a 5xx series.
- **An alert rule:** must run every minute even when nobody is viewing the dashboard.

the two approaches can yield **different row counts, unmatched series, gaps, or wrong ratios**.

### Quick Decision Table

| Need | Option to Consider First | Reason |
|---|---|---|
| Compute ratio on the **same Prometheus metric** | **PromQL at source** | Prometheus understands labels, vector matching, rates, and aggregation |
| Combine **two backend data sources** supporting expressions | **Server-side expression** | Math/Reduce/Resample run on the Grafana backend |
| Use SQL-like JOIN across results of multiple queries | **SQL expression** if version/source supports it | Provides JOIN, WHERE, GROUP BY over returned data |
| Join two tables to build a **display Table**, rename/hide columns | **Panel transformations** | Suited to shaping data structures for visualization |
| Run a **Grafana-managed alert** condition independently | **Queries and server-side expressions in the alert rule** | Alert rules evaluate server-side without consuming panel transformations |
| Recompute large datasets frequently | **Queries/recording rules at source** | Reduces data transfer and repeated Grafana computations where suitable |

A dashboard can **combine** layers: PromQL prepares metrics, an expression computes a lightweight comparison, and a transformation renames and orders columns. Every step needs a justification and must preserve traceability back to raw data.

## 3. What Is a Server-Side Expression?

Grafana calls calculations placed alongside queries in **Queries & Expressions** **expressions**. Every query or expression has a **RefID** (typically `A`, `B`, `C`). An expression references another query or expression's output using `$A`, `$B`, or `${refId name}` when the name contains spaces.

Example:

~~~text
Query A: requests_per_second, returning series by service
Query B: errors_per_second, returning series by service
Expression C (Math): $B / $A
Expression D (Math): $C > 0.05
~~~

For Math comparisons, the logical output is typically **0 (false) or 1 (true)** for properly matched data. `$C > 0.05` tests whether the ratio exceeds 5%, though that alone is not a complete **production alert rule**: it still needs an evaluation interval, pending period, No Data/Error handling, and routing.

### Key Characteristics

1. **Server-side evaluation:** Does not require an open browser, especially when the expression resides inside a configured Grafana-managed alert rule.
2. **Produces new output:** Expressions do not modify data inside Prometheus/Loki/Tempo; they compute new outputs from returned query results.
3. **RefID dependency:** Requires `A`/`B` outputs to reference. Disabling a source query so it stops executing breaks dependent expressions.
4. **Input constraints:** Math/Reduce/Resample target labeled **time series** or **number data**; arbitrary JSON/log/span tables are not always valid inputs.
5. **Data source plugin support:** Only supported **backend data sources** and query formats work with the expression engine. Frontend-only Dashboard data sources cannot be assumed compatible.

### “Server-Side Calculation” Has Two Different Meanings

| Phrase | Actual Execution Location |
|---|---|
| `rate()` or `histogram_quantile()` in **PromQL** | Prometheus or Prometheus-compatible backend |
| `$A + $B` in a **Grafana Math expression** | Grafana server |
| `SELECT ... FROM A JOIN B ...` in a **SQL expression** | Grafana's SQL expressions engine |
| `SELECT ... FROM metrics_table` in PostgreSQL query editor | PostgreSQL server |
| **Add field from calculation** in Transformations | Panel processing pipeline before visualization |

Using the word “server” **does not** mean calculations run on the same server, over the same data, with the same limits, or can substitute for one another in alerting.

## 4. Math Expression: Operations Across Numbers and Time Series

**Math** supports arithmetic, comparison, and logical expressions over existing results. Examples:

~~~text
$A + 1
$A * 100
$B / $A
$C > 0.05
~~~

If `A` and `B` are single-value **numbers**, math works like ordinary arithmetic. If both are **time series**, Math must **match series by labels and timestamps**.

### 4.1. Matching by Labels, Not Row Order

Suppose results are:

| A: total RPS | Value | B: 5xx RPS | Value |
|---|---:|---|---:|
| `{service="checkout"}` | 120 | `{service="checkout"}` | 3 |
| `{service="payment"}` | 40 | `{service="payment"}` | 0.2 |
| `{service="inventory"}` | 0 | No series | — |

Math `$B / $A` produces:

| Service | Output from Matched Pairs | Interpretation |
|---|---:|---|
| checkout | 3 / 120 = **0.025** | 2.5% |
| payment | 0.2 / 40 = **0.005** | 0.5% |
| inventory | **No valid B pair** | Do not infer 0% |

These are **illustrative values**, not default metric outputs. Missing 5xx series can occur because no `status=5xx` series was emitted in the window, due to query/retention limits, or wrong labels. Zero-filling is allowed only when **the data source and measurement definition warrant** concluding “no errors,” never merely to make charts look full.

### 4.2. When Labels Differ

Suppose `A` carries `{service="checkout",cluster="stg-a"}` while `B` only carries `{service="checkout"}`. Under Math expression rules, series **can match when one side's label set is a subset of the other's**; unlabeled series can match broadly across multiple labeled series. While sometimes useful, this easily causes division across the **wrong scope**.

**Safe rule:** Before computing ratios by service/cluster, bring both numerator and denominator to the **same meaningful label set**, e.g., `environment, cluster, service`. Never rely on subset label matching as proof that data belongs to the same entity.

If items within a single RefID possess **inconsistent label key sets** (one series has `cluster`, another lacks it), Grafana documentation warns matching behavior may be **undefined**. Standardize labels in the source queries.

## 5. Time Axis: Matching Labels Are Not Enough to Calculate

If two series share the same `service` yet have different timestamps, Math between two **time series** may evaluate only at timestamps **present on both sides**.

Suppose:

| Time A | Requests/s A | Time B | Errors/s B |
|---|---:|---|---:|
| 10:00:00 | 100 | 10:00:15 | 2 |
| 10:00:30 | 120 | 10:00:45 | 3 |
| 10:01:00 | 140 | 10:01:15 | 4 |

Both series belong to checkout, yet **no timestamps coincide**. `$B / $A` cannot magically produce a valid ratio by dividing row 1 of A by row 1 of B.

### Why Do Timestamps Differ?

- Two data sources return differing **query steps**.
- Systems collect/ingest data at different intervals.
- One query is range while the other is instant.
- Queries use different resampling/aggregation or misaligned time ranges.
- A series dropped samples in certain windows.

**Do not solve this with Join by field solely on Time** when two sources have offset points. An exact-time join drops all rows, whereas arbitrary timestamp rounding pairs mismatched events.

## 6. Resample Expression: Aligning Timestamps Before Math

**Resample** shifts series timestamps onto an even interval so two results can be compared. Typical settings include **Resample to**, **Downsample**, and **Upsample**.

~~~text
Query A (requests/s) ──→ Resample C (30s) ─┐
                                           ├─→ Math E: $D / $C
Query B (errors/s)   ──→ Resample D (30s) ─┘
~~~

In a real configuration, verify:

| Option | Question |
|---|---|
| **Resample to** | Does 30s, 1m, or another interval fit scrape/query cadence? |
| **Downsample** | When multiple points land in one window, which semantic fits: mean, last, or sum? |
| **Upsample: pad** | Does carrying the last value forward create an **illusion of fresh data**? |
| **Upsample: backfill** | Could copying future values onto earlier points distort incident timelines? |
| **Upsample: fillna** | Does filling NaN in empty windows help distinguish missing data? |

**Resample does not “recover lost data.”** If a system stops ingesting for 10 minutes, padding the last value makes dashboards look normal. Pad/backfill/fillna choices must be justified by metric semantics.

For `requests/s` and `errors/s`, per-window division makes sense only when **both rates represent comparable observation intervals**. Never divide a 5-minute error count by a 1-second RPS just because Resample aligned their timestamps.

## 7. Reduce Expression: Collapsing One Series into One Number

**Reduce** aggregates across points **within a single time series**, returning **one number per series** while preserving identifying labels. Common functions include Last, Mean, Min, Max, Sum, Count, and Median.

Suppose `A` is checkout's requests/s series:

~~~text
100, 120, 140  requests/s
~~~

Then:

| Reduce Function | Result | Meaning |
|---|---:|---|
| **Last** | 140 | Final value in the queried window |
| **Mean** | 120 | Arithmetic average of the three rate points |
| **Min** | 100 | Minimum value |
| **Max** | 140 | Maximum value |
| **Sum** | 360 | Sum of three **sampled rate values**, **not** 360 requests |
| **Count** | 3 | Three valid data points under active mode |

**Unit trap:** Summing three `requests/second` values does not turn them into total requests over the time interval. To count requests in a window, compute accurately at the **source**—e.g., `increase()` on a Prometheus counter where valid—instead of blindly running Reduce Sum.

### Reduce Before or After Math?

Two non-equivalent pipelines:

~~~text
A, B (two series) → Reduce Last on each series → Math errors/total at final point
~~~

~~~text
A, B (same timestamps) → Math errors/total per point → Reduce Mean of ratio over time
~~~

Pipeline 1 returns the ratio at the **latest point**. Pipeline 2 returns the **average of ratios across time steps**. Both differ from the **overall ratio across all requests** if traffic varies sharply. Example:

| Interval | Errors | Total | Ratio |
|---|---:|---:|---:|
| A | 2 | 100 | 2% |
| B | 9 | 900 | 1% |
| **Total** | **11** | **1000** | **1.1%** |

The simple arithmetic mean of 2% and 1% is **1.5%**, **different from** the overall ratio **1.1%**. Therefore, compute valid numerators/denominators over the interval before dividing, or use semantically accurate PromQL queries/recording rules rather than defaulting to Reduce out of habit.

### Handling Null, NaN, and Inf in Reduce

The Reduce expression offers modes such as **Strict**, **Drop Non-Numeric**, and **Replace Non-Numeric** to handle non-finite values.

- **Strict:** Any null/NaN/Inf yields NaN from Reduce, surfacing data quality issues.
- **Drop Non-Numeric:** Skips invalid points before calculating; check how many samples remain.
- **Replace Non-Numeric:** Substitutes a specified value; **never default to 0** when missing telemetry is meaningful.

Do not use Drop/Replace to “keep the dashboard green” while sources are dropping data. For alerting, **No Data** and **Error** behaviors must be configured separately in the alert rule.

## 8. SQL Expressions: Server-Side Processing Distinct from Source SQL Queries

In supported Grafana versions, **SQL expressions** process outputs of existing queries using **SQL/MySQL-like** syntax on the **Grafana backend**. You can reference `A` and `B` as tables using SELECT, JOIN, WHERE, GROUP BY, CTEs, etc., within engine capabilities and limits.

**Do not confuse:**

~~~text
PostgreSQL SQL query       → executes on PostgreSQL
SQL expression "FROM A"    → executes on Grafana server; A is RefID A's result
Panel Join by field        → executes in the panel transformation pipeline
~~~

### Example: Joining Results from Two Queries

Suppose two backend data source queries return scoped tables:

**Query A — total requests/second:**

| environment | cluster | service | total_rps |
|---|---|---|---:|
| staging | stg-a | checkout | 120 |
| staging | stg-a | payment | 40 |
| staging | stg-b | inventory | 0 |

**Query B — HTTP 5xx/second:**

| environment | cluster | service | error_rps |
|---|---|---|---:|
| staging | stg-a | checkout | 3 |
| staging | stg-a | payment | 0.2 |

Illustrative SQL expression:

~~~sql
SELECT
  A.environment,
  A.cluster,
  A.service,
  A.total_rps,
  B.error_rps,
  CASE
    WHEN A.total_rps > 0 AND B.error_rps IS NOT NULL
      THEN B.error_rps / A.total_rps
    ELSE NULL
  END AS error_ratio
FROM A
LEFT JOIN B
  ON A.environment = B.environment
 AND A.cluster = B.cluster
 AND A.service = B.service;
~~~

Expected result:

| service | total_rps | error_rps | error_ratio |
|---|---:|---:|---:|
| checkout | 120 | 3 | 0.025 |
| payment | 40 | 0.2 | 0.005 |
| inventory | 0 | *null* | *null* |

**Tables and queries are schema illustrations**, not pre-existing data. The JOIN must use the **complete identifying key** `environment + cluster + service`. Joining solely on `service` can merge production checkout with staging checkout.

**Why LEFT JOIN?** It keeps the service list from Query A (total traffic) even if B lacks an error series; an INNER JOIN would drop inventory from the table. However, **B's absence does not prove `error_rps = 0`**. You need complete statistical coverage before equating absence with zero.

### Specific Conditions and Limits of SQL Expressions

- Must use **compatible backend data sources**; **frontend-only Dashboard data sources** are unsupported.
- Queries A/B may need to be formatted as **tables with defined columns and types**; test `SELECT * FROM A LIMIT 10` before writing a JOIN.
- Per current Grafana docs, SQL expressions enforce limits (such as **input/output cell caps, timeouts, query length**), configurable by administrators. Therefore, never treat SQL expressions as a replacement for a multi-million-row warehouse ETL.
- In versions described by current documentation, a SQL expression **references only data-source queries**, **cannot chain from another SQL expression**, and is subject to per-panel/alert count limits. Verify exact version capabilities when planning multi-step logic.
- SQL expressions operate on **already-fetched results**, so they do not reduce the data volume Prometheus/PostgreSQL must return to Grafana.

**Safe testing approach:** Inspect Query `A`/`B` outputs individually in Table view first; then run `SELECT * FROM A LIMIT 10` in a SQL expression; only then add the LEFT JOIN and division. This separates source shape issues from JOIN syntax errors.

## 9. Panel Transformations: Joining and Calculating for Visualization

In the **Transformations** tab, Grafana applies transformations **sequentially from top to bottom**. Each transformation receives the previous step's output. Relevant operations for this lesson:

| Transformation | Role | When to Use |
|---|---|---|
| **Join by field** | Joins tables/frames on a key field | Want one row per service/time or a keyed table |
| **Join by labels** | Joins labeled series into a table | Sources are time series with compatible labels |
| **Merge series/tables** | Combines frames with compatible structure | Need to merge data sharing compatible fields |
| **Add field from calculation** | Adds a field via row/field operations | Compute `error_ratio` or differences once two numeric columns sit on the same row |
| **Reduce** | Collapses points into summary statistics | Stats, summary tables, post-Reduce calculations |
| **Organize fields by name** | Renames, hides, reorders columns | Need clean presentation layout after joining |
| **Filter fields/data by values** | Drops fields or rows | Focus display output, never to shrink source queries |

### Building an Error Ratio Table with Transformations

1. Queries A and B return data at the same timestamp/definition with clear keys.
2. **Join by field** on a suitable unique key. If the real key spans environment/cluster/service, normalize or build a composite key at the source when the transformation lacks required multi-column join support.
3. Inspect Join output: is there strictly **one row per entity**? Did a service multiply due to remaining `instance` or `route` labels?
4. Add **Add field from calculation → Binary operation**, dividing `error_rps` by `total_rps`.
5. Name the new field `error_ratio`. Display only valid results; never auto-fill 0 when denominator is 0 or numerator is absent.
6. **Organize fields** to show Service, Total RPS, Error RPS, Error Ratio; use field overrides to format `error_ratio` as **Percent (0.0–1.0)**.
7. Save and reload the dashboard, switching time ranges and service variables to verify the pipeline stays valid.

### Why Join Before Calculation?

~~~mermaid
flowchart TD
    A["Frame A: service + total_rps"] --> J["Join by field: valid service key"]
    B["Frame B: service + error_rps"] --> J
    J --> C["Add field from calculation: error_rps / total_rps"]
    C --> O["Organize fields + unit"]
    O --> T["Table panel"]
~~~

Before Joining, `total_rps` and `error_rps` may sit in **two separate frames**, not on the same row for Add field from calculation to consume. If Joining multiplies rows due to non-unique keys, division runs across mismatched or duplicated pairs without raising an error.

### Transformation Reduce Differs from Expression Reduce

Both share the name **Reduce**, yet:

- **Server-side Reduce expression:** a **RefID** in Queries & Expressions producing numbers per series for downstream Math/alerting.
- **Panel Reduce transformation:** a **data-frame transformation step** for a panel, with distinct modes and field selectors, which does not automatically become an alert rule expression.

Never copy a panel's Reduce transformation assuming Grafana Alerting uses that exact output. Author and test **alert rule queries/expressions** independently.

## 10. Comparing Three Ways to Compute the Same KPI

Suppose the source has counter `http_requests_total` with labels `environment`, `cluster`, `service`, and `status` in staging.

### Approach A — Compute Entirely in PromQL (Preferred When Data Shares One Source)

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging"
    }[$__rate_interval]
  )
)
~~~

The result is a **0–1** ratio when both valid numerator/denominator exist with matching labels. Prometheus performs vector matching across the post-aggregation label set. To use in **alerting**, construct an alert rule with explicit calculation windows and evaluation intervals—never copy dashboard variable `$__rate_interval` where unsupported.

**Note:** The 5xx query may return no series for a service with zero 5xx errors in the interval. Direct division can **omit that service from output**. Turning absent series into 0 must be governed by proven instrumentation behavior and a verified PromQL expression; never apply blanket 0 fallbacks.

### Approach B — Prometheus A/B and Grafana Server-Side Math

Query A: **total requests/s** by environment/cluster/service. Query B: **5xx requests/s** with the exact same label set. Then:

~~~text
Expression C — Math: $B / $A
~~~

If A and B return time series with matching timestamps, ratios evaluate point by point. If both return compatible numbers/instant values, C yields numbers per label set. If timestamps differ, add **Resample** or adjust source logic; if labels differ, align aggregation first.

**Benefit:** Can combine metrics across **two different backend data sources** and reuse the result in a Grafana-managed alert rule, provided data types/sources are supported.

**Cost:** Data transfers from sources to Grafana before Math runs; not inherently lighter than dividing inside Prometheus.

### Approach C — Prometheus/SQL A/B and Panel Transformations

Queries A/B return tables with numeric columns and a service key; the panel uses:

~~~text
Join by field → Add field from calculation (Binary operation)
→ Organize fields → Table
~~~

**Benefit:** Builds a rich overview table, renames columns, carries owner/version metadata, sorts, and renders multiple metrics in one panel.

**Limit:** Panel-computed output is not automatically evaluated on a schedule by the alerting engine. It depends on fetched data frames; large volumes or complex joins belong in the source or compatible SQL expressions.

### Same Formula Name, Different Meaning When Time Handling Differs

If a Math expression takes **Last** of A/B and divides, while a panel transformation computes **Mean** on each table and divides, the two results can diverge even though both display “Error ratio.” Document precisely:

~~~text
Metric: 5xx errors / total requests
Scope: environment + cluster + service
Window: 5 minutes
Calculation: rate then sum by labels, divide last
Unit: ratio 0..1, displayed as percent
~~~

KPI definitions must remain consistent across dashboards, alert rules, runbooks, and incident reports.

## 11. Multi-Source Data Joining: Do Not Force One Join Type Everywhere

**Prometheus** specializes in metrics, **Loki** in logs, and **Tempo** in traces. Although Grafana renders them on the same dashboard, their results **do not automatically share keys**.

### Valid Problem Example

A dashboard needs to join:

- Prometheus: `service` and `error_ratio` in a window.
- A SQL inventory source: `service`, `environment`, `cluster`, `owner`.

If SQL holds one row per `(environment,cluster,service)`, you can join server-side via a SQL expression (if sources/formats fit) or in the panel via Join. However, if the inventory retains historical versions and rows, select the **currently active record** before joining to avoid multiplying one service into many rows.

### Join Keys Must Be Scoped

| Join Strategy | Risk |
|---|---|
| Only `service` | Staging checkout joins with production checkout |
| Only `Time` | Series at the same timestamp but different services cross-join |
| `environment, cluster, service` | Safer when one service spans multiple deployments |
| `trace_id` | Suits investigating a single trace, given proper schema/retention/sampling |
| `service + minute` | Too coarse when cadences differ or accurate p95 is needed |

Never use **row number** or **table position** to join two queries, because row order and length can shift on every refresh.

### Loki and Tempo Are Not Default Numeric Inputs for Math

A **log line** or **trace span JSON** is not yet a valid number or time series for a Math expression. To calculate error counts or durations:

1. Use **LogQL metric queries** like `count_over_time`/`rate` (where semantically valid), or a pipeline that aggregates numeric outputs.
2. For Tempo, use **metrics generator / service graph / span metrics** or supported numeric query formats if metrics are needed.
3. Check labels, time range, units, and sampling; never treat log line counts or sampled trace counts as total system requests.

A data link from a metric panel to Loki/Tempo **is not a data join**. It simply navigates viewers to investigate with the right service, time range, and trace ID, still subject to permissions, retention, and sampling.

## 12. Alerting: Why Panel Transformations Are Not Enough

A **Grafana-managed alert rule** evaluates on a schedule on the **Grafana server** running the **rule's own queries and expressions**. A **Join by field** or **Add field from calculation** inside a dashboard panel is not automatically reused as an alert condition.

### Designing a Meaningful Rule

Hypothetical example: alert when **HTTP 5xx ratio > 5%** continuously over a duration.

1. Source queries return error and total requests by service/cluster over a defined time window.
2. When using expressions, align series and create **Math `$B / $A`** (B=errors, A=total).
3. Add condition `$C > 0.05` or matching threshold per UI/version.
4. Choose **evaluation interval** and **pending period** suited to system SLOs/sensitivity.
5. Configure **No Data** and **Error** explicitly; never coerce missing data to 0% Healthy.
6. Verify the rule emits one alert instance per desired label set, e.g., `{environment,cluster,service}`.
7. Test notification routing, labels/annotations, and data links to investigation dashboards.

### Key Differences from Dashboard Panels

| Component | Dashboard Panel | Grafana-Managed Alert Rule |
|---|---|---|
| Time bounds | Viewer picks relative/absolute ranges | Rule uses configured **time ranges/evaluation intervals** |
| Dashboard variables | Often uses `$service`, `$__rate_interval` | **Do not assume dashboard template variables work** in alert queries |
| Transformations | Pipeline for visualization | **Does not consume panel transformation pipelines as rule output** |
| Expressions | Optional for display | Evaluates server-side within the rule |
| No data/error | Panel shows blank/error per UI | Rule requires explicit **No Data/Error** states/policies |
| Execution schedule | When dashboard loads/refreshes | By evaluation group, independent of browser sessions |

When Grafana lets you create an alert rule from a panel, it may **copy part of the query as a starting point**, yet **subsequent edits do not stay two-way synced** between dashboard and alert rule. Review both whenever modifying KPI formulas.

### Do Thresholds Belong to Data or Display?

- **Panel color thresholds:** alter value rendering only; never trigger alert rules.
- **Math/Threshold expressions in an alert rule:** supply the logical condition the rule evaluates.
- **PromQL comparisons at source:** can generate conditions using Prometheus semantics, yet still need rule evaluation, pending, and no-data policies.

Never treat a table cell colored red as proof that Grafana fired an alert.

## 13. Performance: Server-Side Does Not Automatically Mean “Faster”

Choosing the execution layer impacts network transfer and compute cost:

~~~text
Data source query  ── data transfer ──>  Grafana server
          └─ server-side expressions ── data transfer ──> browser
                                                 └─ panel transformations ──> visualization
~~~

### Questions to Ask Before Choosing

| Question | Design Implication |
|---|---|
| Can it be aggregated/filtered accurately in Prometheus/Loki/SQL? | Usually best done at source to avoid transferring excess data |
| Does data have a few series or millions of rows? | Expressions suit **lightweight post-processing**, not large-scale ETL |
| Must two different data sources be combined? | Server-side expressions / SQL expressions are candidates if compatible |
| Is the result needed for alerting? | Prefer rule queries/expressions, never frontend transformations |
| Only need to reorder/rename/format fields? | Transformations/overrides are simple and maintainable |
| Do many users view the dashboard concurrently? | Measure request counts, bytes, execution duration, and refresh rate |
| Must raw data stay inspectable during incidents? | Keep sources and RefIDs clear; never mask input discrepancies |

### Performance Calculation Example

A panel querying **100,000 points** from Prometheus and dropping 99% via transformations **may still transfer most of that data**. Pushing series selection into PromQL is usually advantageous. Switching from transformations to server Math also **does not guarantee** Prometheus sends fewer points; inspect the actual query and result.

Conversely, when two sources return **only a few numbers each**, server Math/Reduce works cleanly to combine them before sending output to the panel. Never claim a speedup without measuring.

### Limits and Errors from Resample/Reduce

Resample can generate more points than the input or smooth away spikes; Reduce can hide brief error bursts. SQL expressions have cell/timeout caps; panel transformations incur client memory/render costs. When comparing speed, also verify **statistical accuracy remains intact**.

## 14. Sensitive Data, Permissions, and Source of Truth

**Never** use any computation layer as a substitute for **access control**:

- Filtering fields in a panel does not mean the backend withheld sensitive data.
- SQL expressions or Math on the Grafana server do not grant permission to query an unauthorized data source.
- A panel data link to Loki/Tempo does not allow users to read logs/traces if the backend blocks them.
- A dashboard variable restricted to staging **does not stop** a user authorized on the source from querying production in Explore.
- Never place tokens, session IDs, PII-bearing raw requests, or sensitive attributes into series labels, log fields, query links, or unnecessary summary tables.

Apply **data minimization** at the source, enforce proper tenant labeling, and configure access policies in Grafana and backends. Data returned by a query can still appear in network payloads or Inspect even when a transformation hides it from the chart.

## 15. Layer-by-Layer Data Verification Workflow

When A/B calculations produce wrong results, do not change everything at once. Follow an ordered check sequence:

1. **State the KPI formula:** numerator/denominator definitions, units, service key, time window, and zero-denominator policy.
2. **Run each source query in Explore:** inspect raw series, labels, timestamps, sampling intervals, units, and missing values.
3. **Confirm RefIDs:** verify A/B/C components and confirm each query's output data frame fits Expression requirements.
4. **Verify arithmetic by hand:** checkout `3/120 = 2.5%`; payment `0.2/40 = 0.5%`; inventory lacks data to assign a ratio.
5. **Check label alignment:** environment, cluster, service; no accidental subset matching or dropped grouping labels.
6. **Check timestamp alignment:** do time series share timestamps; did Resample alter measurement intervals?
7. **Test expressions one step at a time:** inspect C's output, then Reduce/Resample/SQL if used. Never add three steps at once and only glance at the final panel.
8. **If using transformations, open Debug transformation:** inspect **input and output** after Join, Calculation, Reduce, and Filter.
9. **Check visualization:** ratio/percent unit, decimals, legend, No data, field overrides, and data links.
10. **Check Query inspector:** requests/responses, interpolated queries, step, and timing where provided by the editor. Never assume the inspector sums up every server/client step in one number.
11. **Test edge cases:** service missing error series, zero denominator, colliding cluster labels, offset timestamps, data source errors.
12. **Reload and compare dashboard/alert rule:** do results hold steady? If provisioned, are configurations saved back to the managed source?

### Pre/Post Verification Table

| Step | Data to Inspect | Common Discrepancies |
|---|---|---|
| Source Query A | Labels, `total_rps`, timestamp | Wrong metric name, missing cluster, wrong time range |
| Source Query B | Labels, `error_rps`, timestamp | Missing 5xx series, wrong status label |
| Math expression C | Number/time series by labels | Unmatched labels, division by 0, non-intersecting timestamps |
| SQL expression | Columns, data types, join keys | JOIN multiplies rows, string types |
| Join transformation | New rows and fields | Non-unique keys, services dropped by inner join |
| Calculation transformation | `error_rps / total_rps` | Columns not on same row, wrong unit |
| Field options | Percent (0–1), decimals | `0.025` displayed as `0.025%` instead of `2.5%` |
| Alert rule | Evaluation, condition, labels | Rule uses dashboard variables or lacks No Data policy |

### How Do Table View and Debug Differ?

In editor versions, **Table view** in the preview pane may display **raw data** excluding transformations/formatting; to verify transformations, use **Debug transformation** to see step-by-step inputs/outputs alongside the Table panel/result as appropriate. Never treat a single preview table as proof every layer computed accurately.

## 16. Practical Errors and Remediation

| Symptom | Likely Cause | Fix |
|---|---|---|
| `$B / $A` produces no output | Unmatched labels/timestamps or non-number/series input | Check RefIDs, shapes, labels; use Resample if semantically valid |
| Services vanish from error ratio | Query B lacks 5xx series; inner match drops pair | Check numerator and zero semantics; never assume missing=0 |
| Ratio mixes staging and production | Key has only `service`, missing environment/cluster | Normalize complete labels/join keys |
| Math differs from panel Calculate | Differing Reduce/aggregation or timestamps | Write out formula, compare inputs/outputs and time ranges |
| Ratio absurdly exceeds 100% | Different numerator/denominator units or populations | Align metrics, methods, windows, and labels |
| Expression has data yet panel shows duplicate lines | Source queries A/B still visible alongside output C | Hide A/B from visualization while keeping execution enabled for C |
| Disabling A breaks expression C | A is a required input of C | Re-enable A; distinguish Hide from Disable |
| SQL expression says data source unsupported | Frontend-only source or incompatible query format | Use a supported backend data source and query type |
| SQL expression JOIN multiplies rows | Non-unique keys, multi-version inventory data | Aggregate and normalize keys before Joining |
| SQL expression truncated or times out | Exceeded cell/timeout limits | Reduce data at source; check limits/diagnostics |
| Resample hides missing data on a service | Pad/backfill filled the gaps | Pick semantically appropriate mode; display freshness/no data |
| Reduce Sum of RPS mistaken for total requests | Summing rate samples is not counter integration | Use `increase`/`rate` with right definitions at source |
| Panel Table filters cleanly yet alert never fires | Transformations are excluded from rule evaluation | Build and test an independent Grafana-managed alert rule |
| Alert query complains about invalid variable | Copied dashboard template variables | Use fixed time range/lookback and rule-native labels/queries |
| Browser sluggish due to many transformations | Client processing many frames/rows | Aggregate/limit at source or move fitting math server-side |
| Tooltip/field names change after Join/Reduce | Schema and aliases changed | Check Inspector/Debug; use stable field names |
| Trace link finds no trace | Sampling, TTL, wrong label/ID, missing permission | Verify trace ID and Tempo against real source |
| Dashboard saved yet loses calculation after deploy | Provisioning/IaC overwrote UI | Edit source configuration, deploy, and read back |

**Keep a fixed debugging order:** verify sources → RefID/format → matching labels/timestamps → expression output → transformation output → unit/visualization → alert rule → permissions/performance.

## 17. Lab A: Computing Error Ratio via Three Paths

**Lab context:** The SRE team needs to display the 5xx ratio for checkout and payment in staging. A Prometheus data source is running with matching metrics, or the lab environment provides tabular numeric data similar to the examples. If `http_requests_total` is absent, use verified valid metric/label names rather than assuming a metric exists.

### Phase A — Confirm Source Data

1. In Explore, verify request counters and labels `environment, cluster, service, status`.
2. Run a query for total requests/s by `(environment,cluster,service)`.
3. Run a query for 5xx requests/s with the **exact same label set**.
4. Pick a short time range, e.g., 15 minutes; record scrape interval and query step in Inspect if needed.
5. Pick at least two services with real numbers and verify division by hand.

### Phase B — Compute Directly in Prometheus

6. Use Section 10's PromQL formula, checking metrics and labels.
7. Set **Unit = Percent (0.0–1.0)** on the panel and record the value at a cross-checkable timestamp.
8. Test a service lacking a 5xx series or traffic; record actual output instead of forcing 0.

### Phase C — Compute with Grafana Expressions

9. Set Query A = total RPS, B = 5xx RPS.
10. Under **Queries & Expressions → Add expression**, choose **Math** for C:

~~~text
$B / $A
~~~

11. Inspect C over the exact time range; verify labels and timestamps. If timestamps differ, insert two **Resample expressions** with the same interval and run Math on their outputs, noting downsample/upsample choices.
12. Test **Reduce Last** on A and B, comparing the final-point ratio with per-point ratios; explain why Reduce Last and Mean are not interchangeable.
13. Hide queries A/B from visualization when only C should render; **do not disable** them while C references them.

### Phase D — Compute with Panel Transformations

14. Configure A/B to return **Table/Instant values** with matching identifying keys.
15. Use **Join by field** or a reliable normalization step to place `total_rps` and `error_rps` on the same row.
16. Add **Add field from calculation → Binary operation**, dividing `error_rps` by `total_rps`.
17. Use **Organize fields** and overrides to display Service, Total RPS, Error RPS, Error Ratio.
18. Compare rows against Phase B/C results; if they differ, trace the cause to missing data, time alignment, join keys, or Reduce.
19. Use **Debug transformation** to record row/column counts before and after joining and calculation.

### Phase E — Handover

20. Write a brief architectural note: why this production panel should use source queries, server expressions, or transformations.
21. Save the dashboard and reload; check variables, units, links, and data source permissions.
22. If provisioned, commit changes back to the lab's configuration source per team process rather than only saving in the UI.

### Evidence to Submit

| Evidence | PASS Criterion |
|---|---|
| Metric definition | Error/total, same population and same time window |
| Source queries | Complete labels, rate before sum, clear units |
| Math expression | RefID A/B/C, 0–1 output per service |
| Data alignment | No cross-environment/cluster mixing, compatible timestamps |
| Reduce/Resample | Explains why used and impact on output |
| Transformations | Valid join key and Add field from calculation on right columns |
| Edge cases | Missing series, nulls, zero denominator handled deliberately |
| Formatting | `0.025` rendered accurately as `2.5%` |
| Performance | States execution layer and source evaluation/cost |
| Reload | Panel and config stay unchanged unexpectedly |

## 18. Lab B: Testing Grafana-Managed Alerts and SQL Expressions

### Part 1 — Alerting

1. In lab Grafana with alert creation rights, build a **Grafana-managed alert rule** using an authorized source query.
2. Add Math/Reduce matching the KPI; use explicit time bounds/conditions, **no dashboard-only variables**.
3. Set threshold **5%** (`0.05` if ratio is 0–1), evaluation interval, and pending period suited to the exercise.
4. Confirm rule evaluation runs independently while the dashboard is closed.
5. Safely test a No Data or data source error scenario; record the handling policy.
6. Confirm that adding a new **panel transformation** does not alter the alert rule's formula; when updates are needed, edit both locations per process.

### Part 2 — SQL Expressions (if supported)

7. Create two backend queries A and B returning tables with key `environment, cluster, service` and total/error numbers.
8. Add expression → **SQL**, test `SELECT * FROM A LIMIT 10`, and inspect schema.
9. Test Section 8's SQL JOIN, verifying row count and `error_ratio` values.
10. Test a service absent from Query B and explain LEFT vs. INNER JOIN differences.
11. Confirm the query stays within engine limits; if SQL expressions are unavailable in the lab version/plugin, **explicitly note the limitation** and complete only the server Math and transformation portions.

### Self-Assessment Questions

1. Does PromQL `rate()` execute in Prometheus or in Grafana's server-side expression engine?
2. What is the fundamental difference between a Math expression and Add field from calculation?
3. Can two series for the same service with different timestamps be divided directly by row position?
4. In a Math expression, what risk comes from exact vs. subset label matching?
5. Why does `$B / $A` not automatically treat a missing 5xx series as a 0% ratio?
6. Can a table containing `duration_ms` from Loki be used directly as a time series in a Math expression?
7. What question does Reduce Last of request rate answer? Why is Reduce Sum not total requests?
8. How can Resample pad conceal lost telemetry?
9. Does a SQL expression `FROM A` execute on the source database or on the Grafana backend?
10. Why must the `environment+cluster+service` key be checked before a JOIN?
11. Does using a Join transformation followed by Add field from calculation ensure the calculation runs in an alert rule?
12. Why must dashboard template variables not be copied blindly into alert rules?
13. Choose Percent (0–1) or Percent (0–100) when the source value is 0.025?
14. Why are data source queries usually better than server Math for heavy calculations within one source?
15. When is a SQL expression a better choice than a panel Join, and what limits must be checked?
16. Are “Hiding Query A” and “Disabling Query A” equivalent when Expression C depends on A?
17. When two dashboards or alert rules compute the same error ratio differently, what evidence should you compare?
18. Does a data link to Tempo replace joining metrics and traces?

## 19. Layer-Selection Checklist for Observability Systems

1. **Define question and formula:** what quantity, unit, and observation set does each value represent?
2. **Prefer accurate source processing:** PromQL, LogQL, TraceQL, or backend SQL where capable.
3. **Use expressions only for compatible inputs:** backend data sources, number/time series for Math/Reduce/Resample, SQL expressions for tables where supported.
4. **Keep RefIDs clear:** A/B for sources, C/D for calculations; never disable active dependencies.
5. **Keep labels consistent:** environment, cluster, service, route/instance where needed; avoid unintended subset matches.
6. **Keep timestamps/windows valid:** Resample does not restore missing samples; Reduce can change number definitions.
7. **Join on reliable keys:** never use row order or service name alone across multiple environments.
8. **Distinguish front-end transforms from server expressions:** the two pipelines carry distinct semantics and scopes.
9. **Preserve missing data:** null, No data, Inf/NaN, and zero denominators must not become healthy automatically.
10. **Design independent alert rules:** test conditions, evaluation intervals, pending periods, No Data/Error, and labels separately.
11. **Measure performance by layer:** bytes/series from source, server expression time, and client transformation cost.
12. **Secure at the source:** hiding fields or restricting dashboard variables does not replace access control.
13. **Debug before decorating:** raw queries → expression output → transformation input/output → units/visualization.
14. **Maintain consistency:** dashboards, alert rules, runbooks, and recording rules share identical metric definitions.
15. **Test upgrades and provisioning:** verify Grafana version, SQL expression support, types/frames, and commit config to the canonical source.

**Key takeaway:** Choose **server-side expressions** when deriving numeric/time-series results from existing backend queries, especially when reusing matching logic in Grafana-managed alerting. Choose **panel transformations** when the primary goal is **joining, preparing, and formatting data for visualization**, not authoring automated alert rules. And whenever a calculation can be performed **accurately, cheaply, and cleanly at the data source**, keep it there. Regardless of layer, accurate labels, timestamps, units, and missing-data semantics matter far more than making a panel merely look right.

### Official References

- [Grafana — Write expression queries: Math, Reduce, Resample](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/expression-queries/).
- [Grafana — SQL expressions on Grafana backend](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/sql-expressions/).
- [Grafana — Transform data: Join, calculation, debug, and transformation order](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Queries and conditions for alert rules](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rules/queries-conditions/).
- [Grafana — Link alert rules to panels](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/link-alert-rules-to-panels/).
- [Grafana — Panel editor overview](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-editor-overview/).
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
