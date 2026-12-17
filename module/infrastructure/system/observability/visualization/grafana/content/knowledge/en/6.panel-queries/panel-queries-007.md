# Distinguishing Queries, Expressions, and Data Transformations

A Grafana panel can display HTTP 5xx error rates, p95 latency, error log counts, or a multi-service summary table. However, **the very same number on a panel can be produced by three different mechanisms**: computing directly inside the query sent to the data source, combining results via **Grafana expressions**, or processing results via panel **transformations**. These three mechanisms differ in execution location, scope, missing-data handling, and reusability.

This lesson belongs to the **Panel Queries** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal links, permissions, and provisioning to investigate system incidents. Understanding these three processing layers helps learners write reliable queries, build maintainable panels, and avoid assuming every calculation shown on a dashboard can power an alert.

After this lesson, you will be able to:

- Point out differences among a **data source query**, a **Grafana server-side expression**, and a **panel transformation**.
- Pick the right processing layer for filtering data, label-based calculations, combining series, building tables, and formatting outputs.
- Build a Prometheus error rate using a native query or a Math expression and explain conditions under which both outputs are equivalent.
- Use transformations to organize data for Table and Time series without corrupting underlying data semantics.
- Diagnose empty results, mismatched labels, misaligned timestamps, undefined divisions, and discrepancies between panels and alerting.

## 1. Three processing layers working together in a panel

When a user loads a dashboard, Grafana processes panel settings, runs data source queries, and converts outputs into Grafana data structures. If the panel uses Grafana expressions, expression evaluation occurs on the Grafana server side as supported by your deployment. Next, **panel transformations** reshape the data for display. Note that this concept differs from a PromQL operator also casually called an "expression" inside the query language itself.

```mermaid
flowchart LR
    U["Variables + time range + panel query"] --> A["A/B: query at data source"]
    A --> S["Prometheus / Loki / Tempo or other source"]
    S --> R["Result: time series, table, logs, traces"]
    R --> E["C/D: Grafana expressions (if used)"]
    E --> T["Panel transformations (if used)"]
    T --> V["Field options + visualization"]
    R --> T
    R --> V
    E -. "Can participate in supported alert evaluation" .-> AL["Grafana-managed alerting"]
```

This diagram shows the logical flow and does not imply every plugin or output type supports every branch. Trace queries or raw log lines often need specialized rendering and are not automatically suitable inputs for Math expressions.

| Layer | Input | Primary execution site | Common uses | Key limitations |
|---|---|---|---|---|
| **Data source query** | PromQL, LogQL, TraceQL, SQL, or plugin query builder | Respective data source/backend; Grafana forwards/coordinates | Selecting, filtering, aggregating, and computing metrics close to data | Constrained by source language, version, data, and permissions |
| **Grafana expressions** | Numeric/time series outputs from queries or other expressions via Ref ID | Grafana server-side expression engine for supported flows | Reduce, Math, Resample, Threshold; combining numeric results | Label/timestamp alignment, data types, plugin support, and alert evaluation |
| **Panel transformations** | Data frames returned to the panel | Panel data-processing layer for display | Joining tables, renaming/reordering fields, calculated columns, type conversion, row filtering | Cannot replace backend queries or server-side alert calculations |

**Remember from the start:** colors, `%` units, decimal places, color-coding thresholds, and legends generally belong to **field options/visualization**, not data computation. Formatting a Stat as "Percent (0.0–1.0)" merely displays `0.05` as `5%`; it does not divide numerator by denominator.

## 2. Data source queries: computing close to stored data

A **data source query** is defined in the panel's **Queries** tab or in Explore. Grafana relies on plugins to translate the query for the backend API. Most work—filtering, grouping, time-windowing, and aggregation—should happen at the source whenever the query language supports it with clear semantics.

### 2.1. Prometheus: PromQL for metrics

Suppose Prometheus has an illustrative counter `http_requests_total` with labels `service`, `environment`, `status`, `route`. These metric and label names are **not universal defaults**; verify actual instrumentation.

Query A — request rate per second, grouped by service:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Query B — HTTP 5xx error request rate:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
```

Both queries return **numeric time series** carrying label `service`, making them easy to compare or divide in subsequent layers. `rate()` calculates per-second counter growth inside the window; accuracy depends on sufficient samples, label definitions, and scrape cadence.

If you only want the error rate directly from Prometheus, put both numerator and denominator in **one** query:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

This remains **a single PromQL query**, despite containing division and multiple operators. Do not call `/` inside PromQL a "Grafana Math expression"; the division is evaluated by **Prometheus** under PromQL's label-matching rules. A value of `0.05` means 5%; set the panel unit to **Percent (0.0–1.0)**.

If the denominator is 0 or series are missing, the ratio can be undefined, non-finite, or empty depending on data and operators. **Never fill 0%** to mask zero traffic or telemetry loss.

### 2.2. Loki: LogQL for logs and metrics from logs

Example log-line query:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

This returns matching **log lines**, best inspected in Logs visualization or Explore. To graph the number of logs containing `timeout` over a five-minute window, use a **LogQL metric query**:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The difference is not the panel type: the first query returns event records, whereas the second returns numeric values over time. They serve different purposes; occurrences of the word `timeout` do not automatically equal failed HTTP requests.

### 2.3. Tempo: TraceQL and trace retrieval

Where your Tempo source/version supports TraceQL, an illustrative query is:

```traceql
{ resource.service.name = "checkout" }
```

The output locates traces/spans matching the attributes. Trace search, trace view, and span-to-metrics capabilities depend on backend, version, and configuration. Do not assume traces returned by Tempo can feed straight into a Math expression to compute an error ratio: traces may be sampled, are not compatible numeric series, and lack complete request coverage for a denominator.

### 2.4. When should queries run at the source?

Prefer source-side computation for **early filtering**, label grouping, large-scale aggregation, core business metric definitions, or metrics shared across many places. Examples include `rate`, `histogram_quantile`, and error ratios in PromQL; parsing/filtering logs in LogQL; or finding spans by attributes via TraceQL.

A tight source query reduces series shipped to Grafana and avoids joining thousands of rows inside a panel. However, a single backend cannot handle every operation, especially across **two different data source types**.

## 3. Grafana expressions: processing results by Ref ID

In supported Grafana versions, a panel can hold query **A**, query **B**, and then an **Expression** assigned Ref ID **C**. Expressions take outputs of A/B as inputs rather than replacing Prometheus/Loki/Tempo's native query languages.

Common Grafana expression operations:

| Expression | Purpose | Example | Watch out for |
|---|---|---|---|
| **Math** | Compute over numbers and series | `$B / $A` | Label matching, timestamps, zero denominator, data types |
| **Reduce** | Collapse each series into one number | Last, Mean, Min, Max, Total | Last value can be stale; loses time trajectory |
| **Resample** | Align series onto compatible timestamps/sampling intervals | Resample every 1 minute | Upsampling/downsampling methods alter data meaning |
| **Threshold** | Evaluate threshold conditions where available | Compare against preset threshold | Not synonymous with panel color-threshold styling |

Available operations, labels, and button locations vary by Grafana version and edition. Verify against your live lab instance rather than screenshots from another version.

### 3.1. Example error rate via Math

Keeping A and B from the previous section:

- **A**: total requests/s, one series with label `service="checkout"`.
- **B**: 5xx requests/s, same label `service="checkout"`.
- **C**: Grafana Math expression, formula `$B / $A`.

When A = 100 requests/s and B = 4 error requests/s at the same timestamp, C = 0.04, or 4%. Set format **Percent (0.0–1.0)** on C.

**Why use Ref IDs?** Variables `$A` and `$B` in Grafana Math are not dashboard variables like `$service` or `$environment`. They reference **outputs** of other queries/expressions in the same panel or supported evaluation context. Renaming a query or Ref ID without updating expressions breaks the formula.

**Conditions for accuracy:** A/B must be compatible numeric shapes covering the same request scope, same grouping labels, and aligned timestamps. If A covers the whole service while B filters one route, division yields misleading numbers or fails to join as expected.

### 3.2. Label-based series matching is not arbitrary row joining

When multiple series exist, Grafana Math joins results by labels. Its rules are not identical to PromQL's vector matching. Maintain **clean, symmetric label sets across queries**, especially for `service`, `route`, `region`, or `environment`.

Suppose:

| Query | Series labels | Value |
|---|---|---:|
| A: total requests | `{service="checkout", region="east"}` | 100 |
| A: total requests | `{service="checkout", region="west"}` | 200 |
| B: error requests | `{service="checkout"}` | 12 |

You cannot arbitrarily divide 12 by each region and call it that region's error rate. The numerator is not broken down along the same dimension as the denominator. An expression might pair series unexpectedly or produce no valid output, depending on labels and join rules.

Usually the cleanest fix is updating A and B at the source so both use `sum by (service, region)`, or both use `sum by (service)`, matching the intended question. Across heterogeneous sources with differing label names, establish explicit mapping rules before running Math.

### 3.3. Timestamps, resampling, and Nulls

A and B may arrive from two data sources with different frequencies, offsets, or ingest delays. When dividing two **time series**, timestamps must align closely enough for pointwise math. Otherwise, output can be empty, sparse, or distorted by mismatched pairing.

**Resample** in Grafana expressions can align sampling cadence where supported, yet picking a resampling rule is a data modeling decision:

- Fill-previous creates an illusion of continuous measurement even when the source stopped emitting samples.
- Linear interpolation fits certain continuous gauges, not discrete event rates or counters.
- Downsampling many points into one can smooth out brief incident spikes.

Never apply Resample merely because "the graph looks prettier". First verify time range, step, collection cadence, and metric semantics.

### 3.4. Reduce is not equivalent to source-level aggregation

If C is an error rate over time, adding **Reduce** can extract `Last`/`Mean`/`Max` per your goal. The output is a single scalar per series, suited for Stat panels or threshold checks.

However, Reduce **Mean of per-timestamp ratios** does not equal total errors / total requests over the whole window when traffic varies. For example, one minute with 1/1 error requests and one minute with 0/99 error requests:

| Window | Errors | Total requests | Rate |
|---|---:|---:|---:|
| Minute 1 | 1 | 1 | 100% |
| Minute 2 | 0 | 99 | 0% |
| Mean of two ratios | — | — | **50%** |
| Whole-window ratio | **1** | **100** | **1%** |

To get a **window-wide error ratio SLI**, aggregate numerator and denominator totals at the source with appropriate metrics/methods. Never average pre-computed bucket or service ratios without traffic weighting.

### 3.5. When should you use Grafana expressions?

Use them when combining numeric or time series outputs queried across sources (as supported by plugins), when you want explicit Ref ID arithmetic, or when building numeric evaluation steps in Grafana-managed alerting. For simple math within one Prometheus source and matching label sets, PromQL is generally easier to verify and more efficient.

If an expression produces no output even though A and B both have data, check **data types, labels, timestamps, and expression error messages** instead of stopping at "query succeeded" on A/B.

## 4. Panel transformations: arranging and computing on returned panel data

Transformations operate on **data frames** already received by Grafana to prepare them for visualization. They can rename/restructure fields, join tables, filter rows, convert types, add calculated fields, or reduce data. Transform order matters: **each transformation's output feeds the next**.

### 4.1. Recognizing common transformations

| Transformation | Typical effect | When to apply |
|---|---|---|
| **Organize fields by name** | Hide, rename, reorder fields in matching frames | Clean up tables with readable headers |
| **Filter fields by name** | Keep only selected fields | Remove unwanted columns from a table |
| **Labels to fields** | Expose series labels as table columns/fields | Tabulate metrics by `service` or `route` |
| **Join by field** | Merge data frames on a shared key field | Combine traffic and errors by `route` |
| **Add field from calculation** | Compute a new column | Calculate `errors / requests` in a table |
| **Convert field type** | Cast numeric/string/time types where supported | Parse a string column to number before math |
| **Group by** | Group rows and aggregate per group | Regional summary table |
| **Reduce** | Collapse series/fields into summary stats | Condense values for Table/Stat |

Exact transformation names and capabilities depend on Grafana version and input frame structure. A transformation works reliably only when **incoming data already has a shape it can process**.

### 4.2. Example: building a table by route

Suppose the system receives two clean tabular outputs from source queries:

**Query A — traffic by route**

| route | requests_per_sec |
|---|---:|
| `GET /items` | 200 |
| `POST /orders` | 80 |

**Query B — error requests by route**

| route | errors_per_sec |
|---|---:|
| `GET /items` | 2 |
| `POST /orders` | 8 |

In a Table panel, you can chain:

1. **Join by field** on `route` to align both values on the same row.
2. **Add field from calculation** to compute `error_rate = errors_per_sec / requests_per_sec`.
3. **Organize fields by name** to set clear column headers and order `route`, `requests_per_sec`, `errors_per_sec`, `error_rate`.
4. **Field options** to format `error_rate` as `%` and add SLO-aligned color thresholds.

Result:

| route | requests/s | errors/s | error rate |
|---|---:|---:|---:|
| `GET /items` | 200 | 2 | 1% |
| `POST /orders` | 80 | 8 | 10% |

This data is **pre-aggregated for illustration**. In practice, Prometheus time series must first be brought to a frame/table holding values for a matching timestamp or window—such as via an **instant query** or an explicit Reduce step. If each query contains multiple timestamps, never join blindly without accounting for time.

### 4.3. Beware inner/outer joins and missing rows

Suppose B only lists `POST /orders` because the backend emits error metrics only for routes with errors. Under an inner join, `GET /items` disappears from the table; under an outer join, the row stays with an empty `errors_per_sec` cell.

**A blank cell does not always mean 0.** It may mean the source suppresses zero-error series, the query filter is wrong, or ingestion failed. Replace null with 0 only under a verified convention that **an absent error series** for an active route truly equates to **zero error events** and the telemetry pipeline is healthy.

When two sources share a field name whose values are formatted inconsistently (e.g., differently normalized `route` strings), Join by field cannot reconcile the data model mismatch. Standardize keys upstream first.

### 4.4. Calculations in transformations are not Grafana Math

Both can divide A by B, yet they differ in inputs and execution layer:

- **Grafana Math expression** uses **Ref IDs `$A`/`$B`** over numbers/time series and can run server-side where supported.
- **Add field from calculation** uses **fields or rows** from frames already loaded into the panel, primarily to shape visualization inputs.

For instance, computing `errors_per_sec / requests_per_sec` after joining a table is a **panel transformation**; computing `$B / $A` on two series in the **Expressions** section is a **Grafana Math expression**. Step name, execution site, and alignment rules distinguish them.

### 4.5. Transformations do not replace query permissions

A transformation filtering out `environment="prod"` hides data **only after it was queried**; it is not backend access control. To restrict visibility by tenant, cluster, region, or role, enforce controls at the data source/query and authorized access layer. Hiding a column with a transformation does not keep data fetched into the browser secret.

## 5. Choosing the right layer by objective

| Task | Preferred site | Why | Can it be done elsewhere? |
|---|---|---|---|
| Filter `environment`, `service` before fetching metrics | Prometheus query | Shrinks transferred data, enforces source scope | Variables build conditions; they do not replace source filters |
| Compute counter rate `rate()` | PromQL | Handles counter resets and sample windows | Never manually subtract two raw counter points in a panel |
| Compute p95 from histogram buckets | PromQL matching histogram type | Aggregates buckets with valid math | Never average per-instance p95s in Stat |
| Compute error rate within one Prometheus | PromQL | Clear division and label matching, easy to reuse | Grafana Math if A/B outputs align properly |
| Combine numeric time series across two sources | Grafana expressions where supported | Explicit arithmetic via Ref IDs | Must verify data types, labels, and timestamps |
| Rename, hide, reorder Table columns | Transformations/field options | Pure presentation concern | Queries can alias names, though less convenient |
| Join small tables on a shared key for display | Transformations | Builds combined view from frames | Push to backend if one source joins efficiently |
| Turn raw logs into counts over time | LogQL metric query | Computed server-side across full logs | Never count a capped sample of log lines in a panel |
| Evaluate numeric alert conditions | Supported queries + expressions in alerting | Must run server-side on schedule | Panel transformations do not power alert rules |
| Set `%` unit, legend names, warning colors | Field options/visualization | Aids reading without altering metric math | Can pair with query aliases/labels |

**Selection principle:** logic defining **what the metric means** should live at the source or in verifiable expressions; transformations belong to **organizing outputs and improving panel readability**. Exceptions depend on data requirements, performance, and plugin limits.

## 6. One metric, three implementations: when are they equivalent?

Consider **HTTP 5xx error rate** for `checkout`. There are three ways to compute it:

**Option 1 — Single PromQL query:** divide `sum(rate(http_requests_total{status=~"5.."}))` by `sum(rate(http_requests_total))` inside Prometheus. The backend returns one ratio series.

**Option 2 — Two queries plus Grafana Math:** A returns traffic/s; B returns errors/s; C computes `$B / $A`. This computes from two query outputs. With matching scope, labels, and timestamps, C can match Option 1.

**Option 3 — Two tables plus transformations:** A/B each fetch route/window summaries, Join by field on `route`, and Add field from calculation derives the ratio. This computes for table presentation.

Numbers can match in simple cases, yet they are **not automatically equivalent**:

- If A spans all regions while B filters `region="east"`, the ratio compares mismatched populations.
- If A and B use different `rate` windows or sampling steps, division mixes misaligned timestamps.
- If one query emits series missing a label, Math/Join matching can diverge from PromQL.
- If transformations take `Last` from series whose final samples occurred at different times, the table mixes non-simultaneous values.
- If you take the first 100 log lines and apply a `Count` transformation, the result undercounts backend volume.
- If the denominator is 0 or absent, never default the ratio to 0%.

### Example discrepancy caused by Reduce

Across two minutes, traffic is 100 and 1 request, with 0 and 1 errors respectively. Per-minute rates are 0% and 100%. Taking the **Mean of both ratios** yields 50%, whereas the **window-wide ratio** is 1/101, roughly 0.99%. Identical raw data yields completely different answers when the question and order of operations change.

Before picking a processing layer, state the formula in plain words: **"Error requests in the same request set and window ÷ total requests in that set"**. The formula defines dataset and denominator; Grafana merely executes and renders it.

## 7. Ref IDs, variables, time, and data frames

### 7.1. Ref ID is not a variable

| Element | Example | Purpose |
|---|---|---|
| Query Ref ID | A, B, C | Identifies a query/expression result inside a panel |
| Dashboard variable | `$service`, `$environment` | User-selectable query scope |
| Grafana built-in interval | `$__rate_interval`, `$__interval` | Query/resolution window adjusted by Grafana per source |
| Backend label | `service="checkout"` | Data attribute for filtering, grouping, and matching |
| Data frame field name | `errors_per_sec` | Key operated on by transformations/visualizations |

Example PromQL selector using dashboard variables:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

`${service:regex}` is a dashboard variable interpolated by Grafana into regex; `$A` in Math is a Ref ID, an entirely different mechanism. Test interpolation under multi-select and All, especially inside regex matchers `=~`.

### 7.2. Instant, range, and calculation meaning

A **range** query returns multiple timestamps, fitting Time series. An **instant** query returns results at one evaluation timestamp, better suited to certain Stats or current summary tables. The exact same PromQL can differ between instant and range due to time handling.

For instance, `sum(rate(...[5m]))` over a long range outputs many points each using a 5-minute rolling window, whereas an instant query outputs one value at evaluation time. A `Reduce → Last` transformation on a range query does not necessarily match an instant query if final timestamps, steps, or sample staleness differ.

Always document:

- Dashboard **Time picker** and any panel time override.
- **Step/interval/min interval** and `rate` window to avoid sparse samples or smoothed-out spikes.
- **Measurement unit** (requests/s, requests, seconds, milliseconds, percent).
- **Null/No data semantics** and sample freshness.

### 7.3. Frames and transformation ordering

Data source results are normally normalized by Grafana into **data frames** holding fields and values. A Time series frame may contain Time, Value, and label metadata; a Table may have key/value columns. Transformations like `Join by field` require matching keys with compatible semantics.

A typical clean order for building a table is: **Labels to fields → Join by field → Add field from calculation → Organize fields**. If `Organize fields` hides the `route` key before joining, the join fails or misaligns. If `Convert field type` runs after division instead of before, dividing a string column produces invalid outputs.

Inspect **Inspect → Data** before and after transformations (as supported by your UI/version) to see true frame structure. Never tweak blindly based only on the final rendered panel.

## 8. Alerting: why panel transformations are not enough

In **Grafana-managed alerting**, rules are evaluated independently on the server on a schedule; they do not depend on anyone viewing a dashboard. Numeric queries and **Grafana expressions** supported by the alerting engine participate in rule evaluation. **Panel transformations** serve panel visualization and therefore do not execute as rule evaluation steps by default.

### False assumption example

You build a Table panel:

1. Query A returns total requests.
2. Query B returns error requests.
3. Panel transformations Join + Add field compute error rate.
4. The ratio column turns red above 5%.

Red coloring in the table **does not create an alert rule**, and a transformation-calculated ratio **does not automatically become an alert query**. To alert on it, move the calculation into a valid query or expression sequence supported by Grafana-managed alerting.

### Supported alerting implementation example

In a lab Grafana-managed alert rule:

- Query A: returns 5xx ratio as numeric series, e.g., a source-computed PromQL ratio.
- Expression B: applies an appropriate Reduce step to yield a scalar if required by the alert workflow.
- Expression C or condition: compares the ratio against threshold `0.05` using version-supported Math/Threshold/condition expressions.
- Define **No Data** and **Error** handling, pending duration, and alert routing labels.

If data resides only in logs, you typically need a numeric LogQL **metric query**, not raw log lines as a condition expression. If a data source plugin lacks server-side evaluation support, even a query that renders in a panel cannot directly power Grafana-managed alerts.

Note: data-source-managed alerting, evaluation options, and edition capabilities vary; always test rules using **Preview/evaluation** in a lab. Never infer alert readiness from panel coloring.

## 9. Performance and maintainability: doing minimal work in the right layer

In multi-panel dashboards, where computations run directly affects query speed and debuggability.

**Optimize at the source:** filter early by `service`/`environment`, curb high series cardinality, and aggregate before shipping. For instance, `sum by (route)` may return dozens of series instead of thousands of per-pod/instance series, depending on your goal.

**Cut unnecessary queries and expressions:** when Prometheus can compute a clean ratio in one query, do not split it into multiple queries just to recombine in Grafana. Still, splitting A and B can help when you need numerator, denominator, and ratio side by side for diagnosis.

**Avoid huge panel joins:** transformations execute on already-returned data, so giant series/row sets burn bandwidth and browser resources. If the backend can join or aggregate efficiently, push that work to the source.

**Reuse SLI definitions:** critical error rate or latency formulas must match across dashboards, alerts, and reports. Use standardized queries, recording rules, or backend-appropriate sharing mechanisms so panels and alerts never disagree.

**Provisioning:** track dashboard/alert rule definitions and data source UIDs under version control. Whenever changing query Ref IDs, variable names, transformation fields, or data source UIDs, verify affected panels, links, and alerts; dashboard JSON schemas can evolve across versions.

## 10. Troubleshooting errors by processing layer

When a panel shows unexpected numbers, trace layer by layer from source query to transformation:

| Symptom | Layer to inspect first | Specific checks |
|---|---|---|
| Query returns empty in Explore | Data source/query | Labels, time range, source health, permissions, retention, syntax |
| Query succeeds but expression C fails | Expressions | Ref IDs A/B, number/series types, labels, timestamps, zero denominator |
| C returns values but Table lacks rows | Transformations | Inner/outer join, key fields, filter/reduce, transform order |
| Ratio breaks when switching region/route | Query/Math | Numerator/denominator scope mismatch, differing `by(...)`, mis-joined labels |
| Stale values stay despite source stoppage | Query/reduce/visualization | Time range, Last non-null, stale series, connect-nulls |
| `%` unit shows 500 instead of 5 | Field options/formula | Raw value 5 vs. 0.05; Percent (0–100) vs. (0–1) |
| Chart shows data while alert says No Data | Alert query/evaluation | Server-side support, rule timeframe, expressions, permissions |
| Multi-route query slows dashboard | Query and payload | Filter/group at source, cut cardinality, step, returned volume |
| Transformation ratio yields null | Transformations | Numeric/string types, nulls, zero denominator, join keys, math |

### Troubleshooting checklist in Grafana

1. **Open Explore** with an equivalent query to inspect raw outputs from the right data source.
2. **Inspect Query Inspector / Inspect Data** in the panel to trace Ref IDs, requests, responses, and frames as supported by your version.
3. **Isolate step by step**: verify A and B; then C/D expressions; finally each transformation in order.
4. **Compare scopes**: service, environment, region, route, time range, and units.
5. **Test edge cases**: zero traffic, missing metrics, a route with errors only, mismatched labels, offset timestamps.
6. **Verify evaluation site**: for alerting, test in rule evaluation rather than relying solely on the panel.

Not every failure is a plugin bug. A valid query can return empty when no samples exist; a valid expression can fail when labels differ; a valid transformation can drop rows under an inner join.

## 11. Hands-on exercise: build an error rate across all three layers and compare

### Preparation

Use Grafana with a lab Prometheus or compatible source holding a request counter and matching labels. If live data is absent, an instructor may supply sample tables and expected outputs; explicitly mark whatever was not verified on a live system. Do not modify production configurations.

### Tasks

**Part A — Query at the source**

1. Verify actual request counter metric and labels. Pick an authorized service/environment.
2. Write one **PromQL** query returning `5xx rate / total request rate` using matching `service` and time window.
3. Run in Explore, record query, unit, and values over time. Check zero-traffic or missing-series behavior.

**Part B — Grafana expressions**

4. In a new panel, create **A** = total requests/s and **B** = 5xx requests/s with matching labels and `rate` window.
5. Add **Math expression C** = `$B / $A`, format C as `%`; compare C against Part A's PromQL.
6. If multiple routes/regions exist, aggregate both A and B identically; note what happens when intentionally leaving an extra label on one query (in the lab only) and why results break.

**Part C — Transformations**

7. Build a Table from two outputs having key field `route` and values `requests_per_sec`, `errors_per_sec` at the same timestamp. Convert time series to a valid table and reduce cleanly if needed.
8. Apply **Join by field** and **Add field from calculation**, then **Organize fields** to produce a table with route, traffic, errors, and error rate.
9. Test a case where a route appears only in A. Compare inner vs. outer join and explain why blank cells must not become 0 automatically.

**Part D — Verification**

10. Compare outputs from all three approaches at a common timestamp or window; if they differ, inspect scope, labels, timestamps, reducers, and denominators.
11. Document which processing layer is suited for reuse in alerting and which serves only table formatting.
12. Test at least one **0 requests** or **No Data** scenario using sample data/illustrative frames and describe how the panel should react.

### Observation log template

| Method | Execution site | Input | Result | Limitations/notes |
|---|---|---|---|---|
| PromQL ratio | Prometheus | Total and error counters | … | Label matching, window |
| Math `$B / $A` | Grafana expression | Numeric series A/B | … | Ref IDs, labels, timestamps |
| Table calculation | Panel transformation | Two tables/frames | … | Join, transform order |

**Passing criteria:** the learner separates the three processing sites across both **configuration UI and mathematical semantics**, explains when results match or diverge, spots missing-data cells, and never confuses red panel styling with an active alert rule.

## 12. Self-check questions

**1. A PromQL query divides two `sum(rate(...))` calls. Is that a Grafana Math expression?**  
No. That is a PromQL operator evaluated by Prometheus. Grafana Math expressions reference query results via Ref IDs like `$B / $A`.

**2. Can Add field from calculation replace a Grafana-managed alert calculation step?**  
Not by default. It is a transformation preparing panel display data. Alerting requires queries/expressions supported by the server-side evaluation engine.

**3. Why can Math yield empty or odd results even when A and B both have data?**  
Incompatible data types, misaligned timestamps, differing label sets, missing series, or invalid denominators. Check each Ref ID and matching rules.

**4. If a route disappears after Join by field, can you conclude the route had zero traffic?**  
No. An inner join drops unmatched rows; check queries, labels, and input frames first.

**5. When should you pick PromQL over transformations to compute an error rate?**  
When numerator and denominator reside in the same source and can be computed cleanly at the backend—especially for shared metrics, large volumes, or alerting reuse.

**6. Does changing the unit to "Percent (0–1)" turn 5 into 0.05?**  
No. Field units control number formatting, not division formulas. Know whether raw output is 0.05 or 5 and choose the matching unit.

## Key takeaways

**Queries** govern what is fetched and calculated at the source; **Grafana expressions** combine numeric/time series outputs via Ref IDs in supported server-side workflows; **panel transformations** reshape data frames for reading and visualization. The three layers complement one another without being interchangeable in execution site, alignment rules, or alerting support. Whenever a metric looks suspicious, trace backward **from panel → transformations → expressions → data source queries → raw data**; verify labels, timing, types, denominators, and intended purpose before trusting the result.
