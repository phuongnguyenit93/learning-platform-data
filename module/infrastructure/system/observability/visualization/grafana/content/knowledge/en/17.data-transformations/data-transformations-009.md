# Limiting, Sorting, and Grouping Data Before Display in Grafana

## 1. Objective: Right Data, Right Order, Right Granularity

An observability dashboard can receive hundreds of Prometheus series, thousands of Loki events, or large SQL result sets. On-call engineers cannot scan every row when answering: **"Which three services had the most errors in the last 15 minutes?"**, **"Which namespace generated the highest total traffic?"**, or **"Among checkout pods, which pod is closest to saturation?"**.

In Grafana, three transformation groups are especially useful:

- **Limit:** keeps only a specified number of rows/values in the current order.
- **Sort by:** orders rows by a chosen field, ascending/descending direction, and comparison rules.
- **Group by:** groups records sharing the same key and applies aggregations such as Sum, Count, Min, Max, or Mean to appropriate fields.

This lesson belongs to the **Data Transformations** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module: designing dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners combine Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents.

### After This Lesson, Learners Can

1. State precisely which part of a data frame **Limit**, **Sort by**, and **Group by** modify.
2. Build accurate pipelines for **Top N by total value**, avoiding confusing "first N rows" with "largest N values."
3. Choose **grouping keys**, aggregation functions, and time windows matching metrics/logs semantics—avoiding double-counting, invalid ratio averaging, or invalid p95 averaging.
4. Know when **grouping/sorting/limiting in the backend query** is more effective than doing so afterward in Grafana.
5. Prepare valid data shapes for **Table, Bar chart, Stat, Time series**, and drilldown.
6. Verify **No data, nulls, ties, cardinality, dashboard variables, permissions, and data freshness** before trusting a Top N table.

> **Principle:** For "Top N services by total errors," the logical sequence is typically **filter scope → group properly by service → compute metrics → sort by metric → limit N → display**. Changing this order can drop data needed for summation or pick the wrong entities.

## 2. Three Similar-Looking Transformations Answering Three Different Questions

| Operation | Question It Answers | Input | Typical Effect |
|---|---|---|---|
| **Group by** | "Which rows belong to the same entity?" | Keys like `service`, `pod`, or `region` plus numeric fields | Fewer rows, newly aggregated values |
| **Sort by** | "Who ranks ahead of whom by a criterion?" | Suitable numeric/string/time field | Row order changes; numeric values stay unchanged |
| **Limit** | "How many rows should we keep?" | Ordered frame | Rows beyond the limit are dropped from downstream output |

These transformations process **data frames Grafana already received**; they do not alter raw samples in Prometheus or delete logs in Loki. They also do not enforce access control: dropping a row in a panel **does not stop** users with backend query permissions from reading it elsewhere.

### 2.1. "Top N" Is Not Just a Limit Step

If a query returns 100 rows in arbitrary order, **Limit 10** only takes **the first 10 rows in arrival order**, with no guarantee they are the 10 highest values. True **Top 10** requires defining:

1. **Ranking quantity:** absolute errors, error ratio, p95 duration, CPU cores, or queue utilization?
2. **Unit and time scope:** 15-minute count or requests/second at evaluation time?
3. **Entity grain:** service, pod, endpoint, or region?
4. **Per-entity calculation rule:** Sum, Max, latest value, or ratio with denominator?
5. **Sort direction:** largest first or smallest first?
6. **N & ties:** include all tied entities or strictly N rows?

Only then should you cap the element count in the panel.

## 3. Ordered Processing Flow in Grafana

```mermaid
flowchart LR
    A[Query / source<br/>right scope + time range]
    B[Data frame<br/>pod, service, errors, requests]
    C[Group by service<br/>SUM errors, SUM requests]
    D[Calculate field<br/>error_ratio = errors / requests]
    E[Sort by<br/>error_count DESC]
    F[Limit<br/>Top 3]
    G[Table / Bar chart<br/>labels, units, links]
    A --> B --> C --> D --> E --> F --> G
```

Transformations in the Panel editor **execute in configured order**. Each step consumes the previous step's output; if an earlier step drops a field needed downstream, the pipeline breaks or miscalculates. Exact names, button layouts, and per-transformation features vary by Grafana version or plugin, yet **execution order must always be verified**.

Three classic ordering errors:

- **Limit before Group by:** drops pod records before summing per service ⇒ wrong service totals.
- **Limit before Sort by:** keeps initial rows instead of largest values ⇒ wrong Top N.
- **Sort by error_count before Group by:** sorts individual **pods** rather than summed services; post-Group-by ordering may differ or not be preserved.

To get Top N **by error ratio**, **compute the ratio from total numerator and total denominator first, then Sort by ratio**—never sort by `error_count` just because both names mention "error."

## 4. Running Sample Dataset

Suppose over the same 15-minute window in `prod`, data was counted once at the same instrumentation point:

| service | pod | errors_5xx | requests_total |
|---|---|---:|---:|
| checkout | checkout-a | 90 | 9,000 |
| checkout | checkout-b | 100 | 1,000 |
| catalog | catalog-a | 16 | 8,000 |
| payment | payment-a | 20 | 500 |
| payment | payment-b | 0 | 500 |
| search | search-a | 40 | 2,000 |

**All numbers in this table are hypothetical for practice.** Assume pods do not double-count requests, share the same environment and window, and `errors_5xx` is a subset of `requests_total`. If both a gateway and backend service count the same request, summing across them would double-count.

### 4.1. Group by Service

Pick `service` as the key and compute **Sum** for `errors_5xx` and `requests_total`:

| service | SUM(errors_5xx) | SUM(requests_total) |
|---|---:|---:|
| checkout | **190** | **10,000** |
| catalog | **16** | **8,000** |
| payment | **20** | **1,000** |
| search | **40** | **2,000** |

This is a **4-service** table, distinct from the original **6-pod** table. Group by both **changed row count** and **computed new values**.

### 4.2. Compute Error Ratio After Grouping

For each service:

\[
\text{5xx ratio} = \frac{\sum \text{errors}_{5xx}}{\sum \text{requests}_{total}}
\]

| service | Errors | Requests | 5xx ratio |
|---|---:|---:|---:|
| checkout | 190 | 10,000 | **1.90%** |
| catalog | 16 | 8,000 | **0.20%** |
| payment | 20 | 1,000 | **2.00%** |
| search | 40 | 2,000 | **2.00%** |

If `requests_total = 0`, the ratio is undefined; never hardcode 0% just to keep a chart tidy. In Grafana, when computing ratios with **Add field from calculation**, ensure numeric types and handle division by zero cleanly; computing directly in the backend query generally keeps formulas easier to verify and reuse.

### 4.3. Sorting and Limiting by **Error Count**

**Sort by Errors DESC**, then **Limit 3**:

| Rank | service | Errors | 5xx ratio |
|---:|---|---:|---:|
| 1 | checkout | 190 | 1.90% |
| 2 | search | 40 | 2.00% |
| 3 | payment | 20 | 2.00% |

Here `catalog` is excluded because it has only 16 errors. The accurate conclusion is **"Top 3 by HTTP 5xx count in 15 minutes,"** not "Top 3 most critical services," since severity also depends on denominator, traffic type, blast radius, and SLOs.

### 4.4. Sorting and Limiting by **Error Ratio**

**Sort by 5xx ratio DESC**, then **Limit 3** picks:

| Rank by Ratio | service | Errors | 5xx ratio |
|---:|---|---:|---:|
| 1–2 | payment | 20 | 2.00% |
| 1–2 | search | 40 | 2.00% |
| 3 | checkout | 190 | 1.90% |

Payment and search are **tied at 2%**. Which appears first requires a **secondary tie-breaker** if deterministic order matters—e.g., `error_count DESC` then `service ASC`. Do not promise multi-key Sort by in every Grafana version; for deterministic, reproducible ranking, use multi-column `ORDER BY` in SQL or backend ranking logic.

**Warning:** low-traffic services produce volatile ratios. A service with 1 error out of 2 requests has **50%**, yet carries very different operational impact from a service with 500 errors out of 100,000 requests. Display **numerator, denominator, and ratio** side by side, and apply minimum-traffic reliability thresholds where operationally defined.

## 5. Configuring Group By in Grafana

### 5.1. Grouping Key Is a Business Decision

Suppose a table has fields:

```text
environment | namespace | service | pod | errors_5xx | requests_total
```

Possible keys:

- `Group by service`: sums all pods per service, provided environment/tenant scope is already fixed.
- `Group by namespace, service`: distinguishes services sharing names across namespaces.
- `Group by environment, service`: separates prod from staging.
- `Group by pod`: compares pods, **not** service totals.

If the dashboard allows selecting multiple environments while grouping **only by service**, `prod` and `staging` checkout get summed together. That is mathematically valid for Group by yet answers **the wrong operational question**. Check variable/dashboard scope and include full identifying keys.

### 5.2. Choosing the Right Aggregation per Field

| Field | Question | Usually Meaningful Aggregate | Caveat |
|---|---|---|---|
| `errors_5xx` | Total errors across non-overlapping pods | **Sum** | If counted at multiple hops, Sum double-counts |
| `requests_total` | Total requests in the same window | **Sum** | Raw cumulative counters across pods do not equal window requests |
| `queue_depth` | Total pending items across independent queues | **Sum** when queues do not overlap | If multiple pods report the same shared queue, Sum is wrong |
| `cpu_cores` | Total cores consumed | **Sum** within matching scope | Does not automatically mean % of CPU capacity |
| `max_queue_depth` | Pod with the deepest queue | **Max** | Does not report total queued items |
| `last_observed_at` | Freshness of samples | Max for newest point, **Min** to spot stalest source | Do not treat Max timestamp as proof all pods are fresh |
| `error_ratio` | Service-wide error ratio | **Compute from Sum(errors)/Sum(requests)** | Mean of pod ratios is generally wrong |
| `p95_seconds` | Service-wide 95th percentile | Requires underlying histogram/distribution | Mean/Max of pod p95s does not produce service p95 |

**Group by does not understand field semantics.** It blindly runs whichever aggregate you pick; every aggregate must match the measurement question.

### 5.3. Steps in the Panel Editor

1. Open the panel and verify the query and **input frame** in Table/Inspect view.
2. Under **Transformations**, add **Group by** if supported by your version/visualization.
3. Mark fields used as **Group by** keys (e.g., `environment, service`).
4. For numeric fields, select the appropriate **Calculate** function (Sum/Count/Min/Max/Mean as needed).
5. Verify row count shrinks from 6 pods to 4 services as in the example; hand-check one service's sum.
6. To compute a ratio, add a calculated field **after grouping numerator and denominator** or compute in the backend query.
7. Set field display/overrides **after** raw values are finalized; use Unit Percent (0–1) if raw ratios span 0–1.

Do not drop tenant/environment keys merely to make the table shorter if doing so merges distinct entities. You can **include the key in Group by and hide it from presentation** once scope is assured and hiding creates no ambiguity.

## 6. Sort By: Picking Criteria, Direction, and Stable Ordering

### 6.1. Numeric or Lexicographical Sorting?

| Field | Expected Type | Example Ordering |
|---|---|---|
| `errors_5xx` | **Number** | 190, 40, 20, 16 when DESC |
| `error_ratio` | **Number** | 0.020, 0.019, 0.002 when DESC |
| `service` | **String** | Catalog, checkout, payment alphabetically |
| `Time` | **Time** | Newest/oldest by timestamp |
| `"100"`, `"20"` | **String**, if unconverted | Sorts lexicographically, not numerically |

If an API returns strings `"9"`, `"80"`, `"100"`, string sorting differs from numeric 9, 80, 100. For numeric ranking, verify field type; apply **Convert field type** or fix the query to emit proper numbers before Sort by.

### 6.2. Ascending and Descending

- **DESC** usually fits highest error counts, peak request rates, or fullest queues.
- **ASC** fits **lowest remaining capacity**, fewest Ready pods, or lowest availability.
- For neutral metrics like `requests/s`, highest does not automatically mean worst.

When a table shows both `error_count` and `error_ratio`, viewers must know which column drives the sort. Title the panel **"Top 10 by HTTP 5xx count – 15m"** rather than simply **"Top Errors."**

### 6.3. Ties and Stability

Two services tied at 2% error ratio can swap order across refreshes if the source or Sort does not enforce a tie-breaker. In a Top 3 table, boundary entries can flicker in and out despite identical values.

For reproducible reporting order:

1. Set the primary key such as `error_count DESC`.
2. Add a deterministic secondary key like `service ASC` if supported by the backend.
3. To include *all* entities tied at rank N, standard **LIMIT N** will not do so; use a tie-aware ranking policy.

In Grafana Table panels, viewers can click column headers to **change interactive sorting**; that does not change the **saved transformation sort order** or guarantee Limit re-evaluates interactively as intended. Verify exact behavior on your running version and visualization.

## 7. Limit: Reducing Rows Passed to Display

### 7.1. What Does Limit Actually Cut?

The **Limit** transformation caps row counts in the frame at its exact pipeline position. Rows **beyond the limit in current order** do not pass downstream. With multi-frame/multi-series results, per-frame vs. cross-frame behavior depends on the specific plugin/version—verify in preview.

**Limit alone is not "Top N."** Only Limit placed *after* Sort by on properly grouped aggregates produces an accurate Top N table.

### 7.2. Distinguishing Limiting Mechanisms

| Mechanism | Where Does It Limit? | Key Point |
|---|---|---|
| **`LIMIT N` / `ORDER BY` in SQL** | Backend query | Reduces transferred rows if query optimizes properly |
| **PromQL `topk(N, expr)`** | Prometheus backend | Selects N series by value at each evaluation timestamp; understand Instant vs. Range |
| **Grafana Limit transformation** | After query returns data frame | Shrinks data passed downstream; **does not reduce backend query work** |
| **Table pagination / rows per page** | Table UI layer | Changes rows rendered per page; does not drop rows from frame/query |
| **Max data points / Min interval** | Time resolution/step | Not a Top N service limit or entity cap |

Never limit to 10 rows in Grafana and assume the data source queried only 10 rows. If 100,000 rows were pulled from SQL or Loki, panel Limit **does not undo backend/network cost**. For optimization, explore **pushing aggregation, sorting, and limits down into the query**.

### 7.3. Limit and Fairness Across Entities

Suppose a query returns pods in arbitrary order. Limit 5 preserves a subset that shifts across runs. Labeling that "Top 5 pods" is false. Before limiting:

- Ensure the metric is computed **per pod**.
- Sort by that metric.
- Define rules for ties and changing pod counts.
- Document environment, namespace, and time window scope.

Do not use Limit to "hide" failing services with smaller counts when the task requires **full blast-radius assessment**. A Top N dashboard should link to a complete table or Explore view during incidents.

## 8. How Reordering Breaks Results

### 8.1. Limit 3 Directly on the Pod Table Before Group By

Section 4's table starts ordered as:

1. checkout-a: 90 errors;
2. checkout-b: 100 errors;
3. catalog-a: 16 errors;
4. payment-a: 20 errors;
5. payment-b: 0 errors;
6. search-a: 40 errors.

Running **Limit 3** first keeps only the two checkout pods and one catalog pod. Subsequent Group by yields checkout=190, catalog=16, **dropping payment and search**. The table completely fails to represent "Top 3 services," even though the Sum over those three remaining rows was computed accurately.

### 8.2. Sort by Pod Errors DESC, Then Limit 3, Then Group By

Sorting by **pod errors** yields top three pods: checkout-b=100, checkout-a=90, and search-a=40. Subsequent Group by yields checkout=190 and search=40—**omitting payment**—and fails to guarantee true Top N services as distributions shift.

A service spread across many low-error pods yet having a **high combined total** gets completely dropped from Top N if Limit executes at pod grain.

### 8.3. Group by → Sort → Limit

Group all pods into per-service totals, sort descending by total errors, and then limit 3 to yield **checkout, search, payment** as in Section 4.3. This is the valid sequence for **Top 3 by total errors**.

### 8.4. Computing Ratios Before Grouping and Averaging

Example two checkout pods:

| pod | Errors | Requests | Ratio |
|---|---:|---:|---:|
| checkout-a | 90 | 9,000 | 1% |
| checkout-b | 100 | 1,000 | 10% |

**Mean(1%, 10%) = 5.5%**, whereas the true service ratio over total requests is:

\[
\frac{90+100}{9000+1000}=0.019=1.9\%
\]

Because denominators differ, **averaging pod ratios does not yield the service error ratio**. Proper order: Sum errors, Sum requests, then divide. Applying Unit Percent afterward formats the number—it cannot rescue a flawed formula.

## 9. Backend Query First or Grafana Transformations First?

Both can yield identical numbers when logically sound, yet differ in cost and reusability.

| Criterion | Group/Sort/Limit in Backend | Group/Sort/Limit in Grafana |
|---|---|---|
| Data transfer volume | Much smaller when backend returns compact results | Backend may still return large frames/rows |
| Statistical accuracy | Engine natively handles counters, histograms, SQL aggregates | Author must ensure Sum/Mean/rate semantics hold |
| Multi-source joins | Harder across separate backends | Can join small tables post-query |
| Reusability | Queries, views, recording rules, or APIs are reusable | Usually scoped to one panel |
| Debuggability | Inspect source queries and responses | Inspect step-by-step transformations and frames |
| Risks | Broad queries, high cardinality, wrong ORDER/LIMIT | Join duplication, wrong grouping, Limit before Sort, missing fields |

**Practical rule:** to find **Top 10 out of hundreds of thousands of SQL rows**, aggregate, sort, and limit in SQL. To join a **small metrics table** with an **owner/service inventory table** on a dashboard, panel transformations work well. Weigh query cost, transfer size, and error visibility before choosing.

## 10. SQL: Clean Example for Deterministic Top N

Suppose PostgreSQL has a hypothetical table `http_request_events` with one row per **request** (`created_at`, `service`, `environment`, `status_code`). To get Top 3 services by **HTTP 5xx count within the dashboard time range**:

```sql
SELECT
    service,
    COUNT(*) AS requests_total,
    COUNT(*) FILTER (
        WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx,
    COUNT(*) FILTER (
        WHERE status_code BETWEEN 500 AND 599
    )::numeric / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_request_events
WHERE $__timeFilter(created_at)
  AND environment = 'prod'
GROUP BY service
ORDER BY errors_5xx DESC, service ASC
LIMIT 3;
```

**Notes:**

1. `$__timeFilter(created_at)` is a Grafana PostgreSQL data source macro, not PromQL/LogQL.
2. `GROUP BY service` aggregates from request events to service grain.
3. `COUNT(*) FILTER` builds the 5xx numerator and total denominator from the **exact same event set**.
4. `NULLIF(COUNT(*), 0)` handles zero denominators cleanly with null instead of division by zero; grouped rows have at least one row, yet explicit guarding remains good practice.
5. `ORDER BY errors_5xx DESC, service ASC` defines the ranking criterion plus deterministic tie-breaker.
6. `LIMIT 3` runs **after** grouping and ORDER BY, returning true Top 3 by error count.

For **Top 3 by error ratio**, change to `ORDER BY error_ratio DESC, errors_5xx DESC, service ASC`. Watch out for extreme volatility at tiny request counts; display the denominator and consider team-approved statistical safeguards (like minimum traffic thresholds) rather than silently filtering out small denominators without documenting the population shift.

### 10.1. SQL Using LIMIT Without ORDER BY

```sql
SELECT service, COUNT(*) AS errors_5xx
FROM http_request_events
WHERE $__timeFilter(created_at)
  AND status_code BETWEEN 500 AND 599
GROUP BY service
LIMIT 3;
```

This query **does not guarantee the three services with the most errors**, because no ordering is specified. The SQL backend may return any three matching groups. This is a logic error, not a Grafana display bug.

### 10.2. Limiting Inside a Subquery Before Aggregation

Writing a subquery `LIMIT 100` on raw events before grouping errors per service computes **ratios and totals over an arbitrary 100 events**, not the entire time range. To sample intentionally, document the sampling method and never label the output "All traffic."

### 10.3. Permissions and Performance

Run queries under a **read-only** account, enforcing source/tenant boundaries via real permissions. Sorting and aggregating large tables can still be heavy; use proper indexes/partitioning and check execution plans with authorized DB tools—never assume `LIMIT 3` lets the database read only three rows. The database must compute groups before knowing which three rank highest.

## 11. Prometheus: Aggregating and Selecting Top K in the Backend

Prometheus stores **time series**, not an out-of-the-box per-request event table. Suppose counter `http_requests_total{service,environment,status,pod}` exists. Verify metrics and labels in Explore first.

### 11.1. Top 3 Services by HTTP 5xx Rate

```promql
topk(
  3,
  sum by (service) (
    rate(
      http_requests_total{
        environment="prod",
        status=~"5.."
      }[5m]
    )
  )
)
```

Interpretation:

- `rate(counter[5m])` returns **requests/second** for 5xx responses, not 5xx counts over 5 minutes.
- `sum by (service)` aggregates series/pods per service assuming non-overlapping instrumentation.
- `topk(3, ...)` selects the three services with the highest 5xx rates **at each evaluation timestamp**.

Results feed **Stat/Table/Bar gauge** after appropriate data-shape formatting for snapshots, or Time series to see curves. Title it **"Top 3 services by HTTP 5xx/s,"** not "Top 3 error ratios."

### 11.2. Top 3 Services by HTTP 5xx Ratio

```promql
topk(
  3,
  (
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
  )
)
```

This returns **0–1 ratios** for services with valid denominators. In Grafana, select Unit **Percent (0.0–1.0)** so raw `0.02` displays as 2%. This ranks **Top 3 by error ratio**, which can differ from **Top 3 by absolute error count**. Inspect total requests/s to avoid overreacting to tiny-traffic ratios.

### 11.3. Instant vs. Range: Top K Membership Can Shift Over Time

Pay special attention here:

- In **Instant queries**, `topk(3, expr)` selects Top 3 **at the single evaluation timestamp**. For snapshot tables, this is usually clear.
- In **Range queries**, Prometheus evaluates the expression at **every timestamp step**. Top 3 at 10:00 can differ from Top 3 at 10:10; consequently, a Time series chart can display **more than three services over the full range** as different services rotate into the top 3.
- Never assume "because we wrote `topk(3)`, the Range chart will only ever show three lines across the entire window."

To isolate **a fixed cohort of three services ranked over the entire interval** and then plot their histories, use a range-wide cohort selection criterion fed into the history query. That differs from per-step `topk`; use backend recording/query logic, query-driven template variables, or a verified two-stage workflow rather than slapping Grafana Limit 3 onto the leading rows of a Range frame.

### 11.4. `topk` Differs from the Limit Transformation

`topk` executes inside **Prometheus** with series-selection semantics; Grafana `Limit` generally caps **frame rows after receiving query results**. On a long Time series frame, Limit 10 rows can chop off **the first 10 timestamps**, rather than keeping **the 10 highest-value services**. Inspect frame shape and conversions before applying Limit.

## 12. Loki: Grouping and Ranking Logs Without Confusing Them with Requests

Loki stores log streams; you can derive metric series from logs using **LogQL metric queries**. Suppose logs carry `service` and `environment` labels.

### 12.1. Top 3 Services by Timeout Log Lines in 15 Minutes

```logql
topk(
  3,
  sum by (service) (
    count_over_time(
      {environment="prod"} |= "timeout" [15m]
    )
  )
)
```

This query returns the count of **log lines containing `"timeout"` within the 15-minute window** per service. It does not automatically equal **HTTP 5xx count**, since one request can log multiple lines or zero lines, and timeouts can originate from background jobs.

### 12.2. Top 3 Services by Timeout Log Rate

```logql
topk(
  3,
  sum by (service) (
    rate(
      {environment="prod"} |= "timeout" [5m]
    )
  )
)
```

Units are **log lines/second**; do not assign Unit requests/s or evaluate HTTP error-ratio thresholds against it. Range-query membership rotation in `topk` behaves similarly across evaluation steps—do not present a point-in-time `topk` snapshot as "Top across the entire range."

### 12.3. Logs View and Event Sorting

To **read the 20 newest log lines** for checkout, use log query mode, time range, and timestamp sorting **supported by Loki/Grafana**. Never apply Limit 20 to logs of unknown order: that does not guarantee keeping **the 20 latest events**. Check Time sort direction, query direction, data source line limits, and exact timestamps.

To **count logs by service**, use metric queries/aggregations; to **read log text**, use Logs/Explore. Never turn a 100-row log table into "100 errors" when log streams can duplicate or sample.

## 13. Tempo: Never Arbitrarily Apply Span Top N as Service-Wide Quality

Tempo returns traces/spans matching queries such as:

```traceql
{ resource.service.name = "checkout" }
```

A TraceQL search finding traces for a service **is not total requests or p95 latency**. When listing slow traces to inspect:

- Know how sorting/limiting is supported by your **running Tempo data source/plugin**; do not assume Grafana Table Limit produces the slowest traces across the entire production fleet.
- Traces may be **sampled** and omit many requests; retention and search result caps can hide others.
- One trace contains many spans. Sorting individual span durations and taking N spans is not equivalent to **Top N slowest requests**.
- An 800 ms trace must not be called **p95** simply because it sits at the top of a sorted list.

When pivoting from Top 3 erroring services in Prometheus to Loki for timeouts, and then to Tempo via `trace_id` (where present), preserve **service, environment, time range, permissions, and trace context**. Grouping, sorting, or limiting one panel does not automatically propagate filters across sources; use well-designed data links and variables.

## 14. Preparing Data Frames for Table, Bar Chart, and Time Series

### 14.1. Table: Showing Top N and Concrete Numbers

Tables fit `service, errors, requests, ratio` well. A typical pipeline:

1. Query returns one row per pod with request and error counts **over the same window**.
2. Group by `service` and Sum counts.
3. Calculate ratio from total errors / total requests.
4. Sort by `errors DESC`.
5. Limit 10.
6. Set Field options/Overrides: errors and requests as counts, ratio as Percent 0–1.

Do not click a Table header sort after Limit already truncated rows and assume you have population-wide Top N. To sort before truncating, put the Sort transformation **before** Limit or use backend `ORDER BY`/`LIMIT`.

### 14.2. Bar Chart: One Category, One Ranking Metric

For Top 5 services by error count, a Bar chart uses category `service` and numeric field `errors_5xx`. Start the value axis at 0 when bar heights compare magnitudes, and sort descending by errors. If plotting error ratio % alongside counts, distinguish **different units**—never stack them into one combined bar total.

Red coloring can highlight errors on dashboards, yet **is not Grafana Alerting**. Include `requests_total` in the Table or tooltip so responders never see error counts stripped of their denominator.

### 14.3. Time Series: Preserve Chronological Order

**Caution:** Sorting rows by a metric value in a time series can **break chronological order** if passed to a visualization expecting ordered `Time`. For Time series, usually:

- Sort by **timestamp** to preserve trends rather than scrambling points by magnitude.
- Reduce **series/label cardinality** in the query when picking Top K rather than applying an arbitrary row Limit that truncates the timeline.
- Use **step/max data points/min interval** properly for time resolution rather than mistaking them for Top N entity limits.

For Top 10 by **current value**, use an **Instant query** into a Table/Bar chart. For historical curves of the **range-wide** Top 10, define cohort selection explicitly and run a matching history query.

### 14.4. Stat/Gauge: Reduce Has Distinct Semantics

Stat/Gauge panels show a single representative value via `Last`, `Max`, `Mean`, etc., depending on query and Value options. A **Reduce transformation** alters the frame for downstream steps; **Value options Calculation** chooses the rendered summary inside the visualization. Both alter numerical meaning, **unlike Unit/Decimals** which only change formatting.

For example, a "Current Queue" Gauge needs a recent value; if it displays `24h Max`, rename the title to "Queue Peak – 24h" or document it clearly. Limit is not a valid substitute for selecting Last.

## 15. Nulls, No Data, Stale Values, and Filter Order

| Scenario | Harm If Ignored | How to Verify |
|---|---|---|
| Null in ranking field | Rows float to top or bottom unexpectedly | Check null sorting policy and missing data |
| Missing series for a service | Service vanishes from Top N table | Check inventory, scrape status, permissions, time range |
| `requests_total=0` | Division by 0 / NaN ratio | Never auto-render 0% errors; show undefined/missing clearly |
| Stale Last value | "Current Top" reflects old samples | Display/check `observed_at` and scrape/ingest freshness |
| Wrong join key | Multiplies errors/requests prior to Group by | Check uniqueness and pre/post-join row counts |
| Filter before Group by | Groups only a subset of data | Explicitly distinguish "erroring pods" vs. "service total" |
| Sort before Calculate | Ranking field does not exist yet | Place Calculate before Sort |
| Limit after Sort on string `"100"` | Lexicographical order breaks numeric rank | Convert to numeric before Sort |
| Limit affects only one frame's rows | Extra series/frames still appear | Check Inspect and frame structure |

### 15.1. "0 Errors" Is Not "No Data"

A service with complete metrics in the window and `errors_5xx=0` sits cleanly at the bottom of an error-sorted table. Conversely, a service **emitting no metrics** drops out of query results altogether; if the dashboard shows only Top 10, on-call responders may mistakenly assume that silent service has zero errors. Maintain a panel or check **reconciling monitored service inventory against active telemetry**, especially on call.

### 15.2. Why Filtering for Non-Zero Errors Before Group By Can Corrupt Ratios

Suppose `payment` has one error-free pod (`0 errors, 500 requests`). If **Filter `errors > 0`** runs before Group by, `payment-b` gets dropped, leaving `payment` with **20 errors / 500 requests = 4%**.

The true service-wide ratio is **20 / (500+500) = 2%**. Filtering out "zero-error" rows before summing the denominator **artificially inflates error ratios**. To show only erroring services, **Group by and Calculate ratio across the full set first**, then Filter services by error count or business threshold.

### 15.3. Time Windows Must Match

Never add 15-minute `errors_5xx` to 1-hour `requests_total`. Never compare one service's `rate(...[1m])` against another's `rate(...[15m])` in the same ranking table. When grouping over time, verify **calculation windows**, timezones, and evaluation timestamps before ranking Top N.

## 16. Verifying via Explore, Inspect, and Query Inspector

### 16.1. Verification Steps

1. **Explore:** run the raw query; verify data source, labels, units, time range, and row/series counts.
2. **Query inspector:** inspect the query after variable/macro interpolation, response, and returned point counts where supported by the plugin.
3. **Inspect data:** check frame structure, field names/types, and row counts; note whether your version shows pre- or post-transformation views.
4. **Transformations:** verify order, e.g., Group by → Calculate → Sort by → Limit → Organize fields.
5. **Reconcile sums manually:** checkout 90+100=190; payment 20+0=20; payment ratio 20/(500+500)=2%.
6. **Switch Sort criteria:** errors DESC differs from `error_ratio` DESC. Update panel title to match the active ranking metric.
7. **Test boundaries:** Top 1/3/5, ties, nulls, duplicate keys, missing services, zero traffic.
8. **Toggle variables:** `environment`, `namespace`, `service`; confirm grouping never mixes tenants accidentally.
9. **Compare query cost:** backend returned rows vs. post-Limit rows; never assume Limit optimized the data source.
10. **Document panel details:** Top N metric, unit, time window, group key, sort direction, tie-breaker, and missing-data policy.

### 16.2. Diagnostic Flowchart for Anomalous Top N Results

```mermaid
flowchart TD
    A[Top N table shows odd values or order]
    B{Raw query uses right source,<br/>scope, and time range?}
    C[Fix selectors, permissions,<br/>units, and window]
    D{Group key and aggregate<br/>semantically valid?}
    E[Check joins, double-counting,<br/>Sum/Mean, denominator]
    F{Sort field is numeric<br/>with right criterion?}
    G[Convert type / Calculate,<br/>Sort DESC/ASC]
    H{Limit follows Sort<br/>on right frame?}
    I[Reorder transforms,<br/>inspect frames]
    J[Reconcile Table/Inspect,<br/>ties/nulls, and freshness]
    A --> B
    B -->|No| C --> J
    B -->|Yes| D
    D -->|No| E --> J
    D -->|Yes| F
    F -->|No| G --> J
    F -->|Yes| H
    H -->|No| I --> J
    H -->|Yes| J
```

## 17. Performance, Permissions, and Dashboard Lifecycle

### 17.1. Avoid Pulling Everything Just to Show Top 10

If an SQL table has millions of events or Loki has vast streams, "fetch all then Limit 10" still burns **CPU, I/O, memory, and bandwidth**. When you only need compact aggregates/rankings, prefer:

- **Aggregation + ORDER BY + LIMIT** in SQL where appropriate.
- **`sum by` + `topk`** in PromQL/LogQL when semantics are exact and scope verified.
- Tight time ranges, bounded label cardinality, avoiding unbounded `All`.
- Grafana transformations only on **reasonably sized frames with clean keys**.

`Limit 10` post-query never guarantees faster backend queries. Even in SQL, finding exact Top 10 may still scan or aggregate all matching rows; inspect query plans and latency rather than judging by returned row counts.

### 17.2. Variables, Data Links, and Drilldown

A Top 3 Table can link each service to:

1. **Time series** of HTTP 5xx/s, error ratio, and throughput.
2. **Loki Explore** filtered to the same service/environment/time range to inspect error logs.
3. **Tempo Trace view** via trace ID from logs/exemplars where supported by telemetry and plugins.

Pass **absolute time ranges** when investigating historical incidents; avoid links that jump back to "Last 1 hour" and appear empty. Escape/encode URL variables properly and account for label-name differences across Prometheus, Loki, and Tempo.

### 17.3. Display Filtering Is Not Authorization

Grouping, sorting, or limiting in a panel does not stop users from querying other sources or editing URLs/variables. For tenant isolation or PII protection, enforce **data source permissions, folder/dashboard permissions, service accounts, and backend authorization**. Never use Filter/Limit to hide restricted services and treat it as security.

Never embed access tokens, passwords, or PII in fields, tooltips, labels, or dashboard JSON.

### 17.4. Provisioning and Reproducibility

For dashboards-as-code:

- Manage **queries, transformation order, and fieldConfig** under version control.
- When changing Group key, Sort field, or Limit N, review thoroughly because it alters **Top N definition**, not just visuals.
- Verify exported/provisioned configs on the **target Grafana version**, as transformation names, JSON shapes, and UI features evolve.
- When stable ranking rules matter, express them explicitly in testable backend queries/logic.
- Never copy a Top 10 pipeline across environments with different labels/metrics without re-verifying.

## 18. Lab Exercise: Building Top 3 Failing Services Without Breaking Denominators

**Context:** an SRE team monitors `checkout`, `catalog`, `payment`, and `search` in `prod`. The 15-minute dataset matches the six pod rows in Section 4. Goal: build a **Top 3 services by 5xx count Table**, then compare against **Top 3 by 5xx ratio**. Real metrics can come from Prometheus; use the sample numbers to verify arithmetic first.

### Part A — Prepare Data

1. Enter or simulate the `service, pod, errors_5xx, requests_total` table from Section 4 in a permitted test source. Never push fake data to production.
2. In Explore/Table, confirm both count columns are **numbers**, not strings.
3. Verify all rows share the same 15-minute window, environment, and instrumentation point without double-counting.
4. Record manual totals: checkout 190/10000; catalog 16/8000; payment 20/1000; search 40/2000.

### Part B — Build the Transformation Chain

5. Add **Group by** on `service`, Sum `errors_5xx` and Sum `requests_total`.
6. Derive `error_ratio = errors_5xx / requests_total` via appropriate panel/query calculation. Handle `denominator=0` explicitly.
7. Add **Sort by** `errors_5xx DESC`.
8. Add **Limit 3** after Sort.
9. Use **Organize fields** and field overrides to present: Service, 5xx count, Requests, 5xx ratio. Apply Unit Percent (0–1) to ratio and keep counts as integers.
10. Switch Sort field to `error_ratio DESC`; observe ranking changes and tie-breaking behavior.

### Part C — Break Intentionally to Understand Why

11. Place Limit 3 **before** Group by; compare remaining rows and explain why `search` and `payment` vanished.
12. Place Filter `errors_5xx > 0` **before** Group by; explain why `payment`'s ratio jumps to **4% instead of 2%**.
13. Compute the two `checkout` pod ratios separately (1% and 10%), take Mean = 5.5%, and contrast against the true service ratio 1.9%.
14. Cast `errors_5xx` to string before Sort; observe the corrupted sort order and restore number type.
15. Add a row missing `request_count` or an unscraped service: never equate null with 0 and test No data/freshness checks.

### Part D — Apply to Real Query Backends

16. Write the SQL `GROUP BY service ORDER BY errors_5xx DESC LIMIT 3` query from Section 10 against an appropriate event table; compare logic with the sample table.
17. Write PromQL `topk(3, sum by(service)(rate(...[5m])))`. Compare Instant vs. Range, noting why Range can display more than three services over the full window.
18. Test LogQL `topk(3, sum by(service)(count_over_time(...[15m])))` and explain why **log lines/15m** differs from **HTTP 5xx requests/15m**.
19. Add data links from Table to Time series, Loki logs, and Tempo via trace ID where available; preserve service/environment/time range and test permissions.
20. Check backend returned row counts before and after Limit in Query inspector to evaluate why source-side aggregation saves cost.

### Completion Criteria

| Competency | Required Evidence |
|---|---|
| Proper order | Group → Calculate → Sort → Limit when picking Top services |
| Proper grouping | Checkout errors=190, requests=10000; payment=20/1000 |
| Accurate ratios | Checkout 1.9%; catalog 0.2%; payment 2%; search 2% |
| Top by count | Checkout 190 → search 40 → payment 20 |
| Sort vs. Limit | Limit alone does not yield Top N |
| Wrong mean | Mean of checkout pod ratios = 5.5% ≠ service ratio = 1.9% |
| Wrong filter | Dropping `payment-b` pre-group inflates ratio to 4% |
| PromQL | Understands `topk` Instant vs. Range and requests/s units |
| LogQL | Distinguishes log lines from HTTP requests |
| Operations | Verifies nulls, No data, permissions, query cost, and data links |

## 19. Self-Check Questions

1. A frame has 50 rows in arbitrary order. Why does `Limit 5` not yet produce "Top 5"?
2. To get Top 10 **services by total 5xx**, why should you never Limit before Group by?
3. Why is the `Mean` of 1% and 10% across two checkout pods not equal to the service's overall error ratio?
4. In SQL, does `LIMIT 3` without `ORDER BY` guarantee the three largest groups?
5. Does `topk(3, ...)` in a PromQL Range query guarantee only three services appear across the entire time range?
6. Does setting Limit in Grafana guarantee the backend processes less data?
7. Why does `Sort by` on a numeric field stored as a string easily return the wrong order?
8. Why can sorting by `errors_5xx` yield a different Top N than sorting by `error_ratio`?
9. In which direction does filtering out pods with `errors_5xx=0` before computing service error ratio skew the ratio?
10. Can you treat the single longest Tempo span found via Sort/Limit as the service-wide p95 latency?
11. How do No data and 0 errors differ when a table only shows Top 10?
12. How do you verify a Group → Sort → Limit pipeline when users report wrong rankings?

**Hints:** (1) not yet sorted by criterion; (2) drops rows needed for summation; (3) denominators 9,000 and 1,000 differ; (4) no; (5) no, because Top K is chosen per timestamp; (6) no; (7) lexicographical vs. numeric order; (8) error count and error ratio answer different questions; (9) artificially inflates the ratio; (10) no; (11) missing observation differs from measured zero; (12) check Explore/Inspect, group keys, aggregates, types, order, time windows, and missing data.

## 20. Key Takeaways

**Group by** creates groups and aggregated values, **Sort by** sets order, and **Limit** keeps only the leading row count. For true Top N, **define population and time window → group by exact keys → compute metrics from complete data → sort by that metric → limit N**, then display clear units, denominators, and criteria. Never average ratios with unequal denominators, never Limit raw pod rows before summing to service level, and never mistake Grafana Limit for backend query optimization. With Prometheus, understand `topk` Instant vs. Range differences; with Loki, log counts do not equal HTTP request counts; with Tempo, span durations do not equal service-wide p95s. Verify **query → data frame → ordered transformations → visualization**, keep No data distinct from 0, and link signals during incident investigations.
