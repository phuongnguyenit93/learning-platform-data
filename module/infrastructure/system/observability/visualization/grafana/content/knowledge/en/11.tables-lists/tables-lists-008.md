# Use Pie Charts Only When Data Truly Represents Parts of a Whole

A **Pie chart** answers the question: **“Within the same total, how much does each group account for?”**. It is not the default choice merely because a Grafana query returns a few numbers or because a table has a category column.

For example, over one hour **1,000 HTTP requests** were recorded: 900 returned `200`, 70 returned `404`, and 30 returned `500`. If these groups cover all 1,000 requests without overlap, the pie slices represent **90%, 7%, and 3%**. Yet if the data also includes `201`, `302`, or `503` that we accidentally omitted, those three slices only show proportions **within the filtered subset**, not proportions of the entire system.

This lesson belongs to the **Tables and Lists** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. In Grafana practice, learners design dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents. This topic focuses on **verifying whether a set of numbers genuinely forms parts of the same total before placing them into a Pie chart**.

After this lesson, learners can:

1. Recognize the criteria for choosing a Pie chart: **same total, same unit, same time window, no overlap, no omitted key groups**.
2. Compute and verify the **denominator**, per-slice percentages, `Other` group, zero values, and *No data*.
3. Distinguish **instant vectors, range series, log lines, log counts, and traces** before visualizing.
4. Configure Pie chart, Value options, labels, legends, tooltips, and transformations in Grafana over real data.
5. Know when to replace it with **Bar chart, Table, Time series, or a 100% stacked chart**.
6. Validate charts via Explore, Inspect → Data, and Query inspector; verify permissions, variables, time windows, and reproducibility.

## 1. The Nature of a Pie Chart: One Total Partitioned into Groups

A Pie chart divides a circle into slices whose areas/angles correspond to each group's share of the total.

Suppose the following dataset shows **request counts by status code for the same service over the same hour**, with no other status codes:

| HTTP status | Request count | Share of total |
|---|---:|---:|
| `200` | 900 | 90% |
| `404` | 70 | 7% |
| `500` | 30 | 3% |
| **Total** | **1,000** | **100%** |

Formula:

\[
T=\sum_{i=1}^{n}x_i,\qquad p_i=\frac{x_i}{T}\times100\%
\]

With the illustrative data:

\[
p_{500}=\frac{30}{900+70+30}\times100\%=3\%.
\]

Geometrically, the angle of the `500` slice is:

\[
\theta_{500} = \frac{30}{1000}\times360^\circ=10.8^\circ.
\]

**You do not need to compute percentages manually** if the Pie chart receives valid component counts: the visualization calculates each slice's percentage out of the selected values' sum. What you must ensure is whether **the input values genuinely represent parts of the intended total**.

### 1.1. Conditions for a Meaningful Slice

A dataset suitable for a Pie chart must pass these checks:

| Condition | Verification question | Example |
|---|---|---|
| **Same total** | Do slices belong to the same population? | All HTTP requests for `checkout` |
| **No overlap** | Can one unit be counted in multiple slices? | Each request has one final status code |
| **Sufficient coverage** | Are uncounted groups hidden from the total? | Statuses `201` and `302` are not forgotten |
| **Same time** | Are values measured over one span/timestamp? | All groups counted over the same 60 minutes |
| **Same scope** | Same service, environment, cluster, tenant? | All belong to `checkout / production` |
| **Same quantity/unit** | Can values be summed directly? | All are **request counts**, not mixing requests with ms |
| **Non-negative** | Do any groups carry negative or undefined values? | Request counts ≥0; refunds can make revenue negative |
| **Positive total** | Is there enough data to compute shares? | `T > 0` and represents valid observations |

If any condition fails, **fix the query, clarify the definition, or change the visualization**, instead of forcing an incomplete pie that looks full.

### 1.2. Examples That Are Not Parts of One Whole

| Dataset | Should it be a Pie chart? | Why? |
|---|---|---|
| Request counts by HTTP status over the same window | **Possibly** | Mutually exclusive groups partitioning total requests if coverage is complete |
| Used RAM vs. free RAM on one host at one timestamp | **Possibly** | Two complementary parts of the same capacity if properly defined |
| CPU utilization (%) and RAM utilization (%) | **No** | Two ratios with different denominators and quantities |
| Latency p50, p95, p99 | **No** | Percentiles are not additive components |
| Error counts of three services plus cluster total errors | **No** | The "cluster total" slice contains the services, causing double-counting |
| Total logs and logs containing `error` | **No**, if plotted as two slices | Error logs are already inside total logs |
| Log lines, trace count, and metrics count | **No** | Three distinct signal types, units, and collection mechanisms |
| Request rate of one service at three timestamps | **No** | That is a time trend, not parts of one total |

**Rule of thumb:** if you cannot say “each unit belongs to **exactly one** slice and every relevant unit is counted”, a Pie chart will easily mislead.

## 2. Same Dataset, Changing the Denominator Changes the Story

Suppose in 1 hour the system serves 10,000 total requests:

- 8,000 `checkout` requests.
- 1,200 `payment` requests.
- 800 `inventory` requests.

If a Pie chart divides **system-wide traffic by service**, the shares are 80%, 12%, and 8%.

However, when selecting dashboard variable `service=checkout`, the population narrows to checkout requests alone. The chart no longer answers "how much system traffic is checkout?"—it now answers **the internal breakdown within checkout** if grouped by another label.

To avoid silently shifting meaning, specify:

1. **Name of the denominator:** total requests of one service, one cluster, or the entire organization?
2. **Which filters apply to both numerator and denominator?** Environment, service, region, tenant, namespace.
3. **Can viewers change variables affecting the denominator?** If so, titles must update or clearly describe the scope.
4. **Are you viewing shares within a "selected top N"** instead of shares across the whole population?

### 2.1. Top N Does Not Equal 100% of the System

If you pick only the top three services by traffic and feed them to a Pie chart, Grafana calculates slice shares **out of those three displayed services**. Other services vanish from the denominator.

Three more transparent options:

- Show **all groups** when the group count is small and readable.
- Roll remaining groups into **Other** using an exact calculation without loss or double-counting.
- Switch to a **Bar chart or Table with absolute values** when ranking many groups and small groups still matter.

An `Other` slice should only be created when the **full total** is known; never estimate Other by guessing from displayed slices.

## 3. Data Prep: Pie Chart Needs One Aggregate Value per Group

Backends usually return time-indexed data. Yet a Pie chart showing *composition over a period* needs **one meaningful value per group for that period**, such as requests served over 1 hour.

Conceptual input:

| category | count |
|---|---:|
| 200 | 900 |
| 404 | 70 |
| 500 | 30 |

Grafana data source plugins may transform queries into **one or more data frames** with numeric fields and series labels. Pie chart reads values according to **Value options / Show / Calculation** depending on Grafana version. Designers must verify **each slice maps to exactly one group and one number**.

### 3.1. Instant Query vs. Range Query

- **Instant query** (Prometheus) evaluates the expression at a single timestamp, ideal when the expression itself counts/computes over a *preceding window*.
- **Range query** evaluates the expression repeatedly across timestamps, creating many points per group. Feeding it directly to Pie chart requires understanding which **Reduce** operation picks a representative value.
- **Reduce → Last** takes the series' final value, fitting certain end-of-window goals.
- **Reduce → Total/Sum** sums **sampled points across the graph**, which may **not** represent event counts over the window. It depends on step size, point count, query aggregation, and missing data.

For example, suppose a query returns **requests/second** at each minute. Taking `Total` across requests/s samples does not turn them into "total requests" without accounting for step duration and integration semantics. For Prometheus counters, use `increase()` over the target window rather than summing plotted `rate()` points.

### 3.2. Choosing Timestamp and Window Length

If reporting "HTTP status breakdown **over the last 1 hour**", every slice must share the same 1-hour window. To let the dashboard time picker control the window, use the **`$__range`** time macro where supported by the data source/query editor.

Keep in mind:

- "Last 1 hour" is a **sliding** window moving with current time on every refresh.
- An **absolute** window keeps a specific incident reproducible.
- Historical data may fall outside backend retention.
- Running `increase(...[1h])` as a **Range** query with Reduce Total can sum multiple **overlapping 1-hour windows**, producing inflated garbage.
- On dashboards comparing periods, keep window definitions and group sets consistent.

## 4. Prometheus Example: HTTP Status Breakdown for Checkout

Assume the application instruments counter `http_server_requests_total` with labels `service`, `environment`, and `status`. Confirm real metric and label names in Explore; they are **not auto-created by Grafana**.

### 4.1. Querying Request Counts by Status Over Selected Range

PromQL for Grafana:

```promql
sum by (status) (
  increase(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[$__range]
  )
)
```

**Expected configuration:**

1. Data source: Prometheus.
2. Query mode: **Instant** (evaluated at the end of the selected range).
3. `$__range` macro: interpolated by Grafana to the selected span length; in raw Prometheus UI replace with a concrete duration like `[1h]`.
4. Grouping: `sum by (status)` keeps the status label and sums instances if metrics are not duplicated.
5. Visualization: **Pie chart**, one slice per status; use labels for the legend.

To pin a fixed **1 hour** regardless of the time picker:

```promql
sum by (status) (
  increase(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[1h]
  )
)
```

The expression computes counter growth over the 1-hour window preceding the evaluation timestamp. Prometheus `increase()` handles counter resets and may **extrapolate at window edges**, so results are not guaranteed to be exact integers. For audit reporting requiring exact per-transaction counts, do not treat `increase()` outputs as exact raw transaction tallies.

### 4.2. Cross-Check Total and Ratios Before Plotting

Use an ungrouped total expression:

```promql
sum(
  increase(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[$__range]
  )
)
```

If labels/statuses cover all data completely, this total should align with the **sum of all status slices**. Check:

- Are there series **missing the `status` label**? Consider a separate "unknown" group instead of dropping them.
- Do multiple metrics/series count the same request at multiple pipeline stages?
- Does any label **double-count** when scraping the same target?
- Are there statuses outside your expected set, such as `201` or `302`?
- Are there negative/anomalous values from misused counters, broken instrumentation, or data corruption?

**Color caveat:** a red `500` slice on a Pie chart does not mean Grafana configured an alert. Slice colors normally distinguish categories; alerts must be configured independently if needed.

### 4.3. Grouping into 2xx, 3xx, 4xx, 5xx Classes

If the app instruments a `status_class` label with values `2xx`, `3xx`, `4xx`, `5xx`, query it directly:

```promql
sum by (status_class) (
  increase(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[$__range]
  )
)
```

Do not assume `status_class` exists if you only see `status="200"`. Grouping status codes into classes must be done **accurately and consistently** via instrumentation, recording rules, compatible queries/transformations, or pipelines. When inspecting in Table, never treat a blank label as a meaningful status class.

### 4.4. Simple Check with Illustrative Data

Suppose the query returns these values (verified as parts of the same total):

| status | requests in 1 hour |
|---|---:|
| `200` | 900 |
| `404` | 70 |
| `500` | 30 |

In Pie chart:

- `200` slice: 90%.
- `404` slice: 7%.
- `500` slice: 3%.
- Total: 1,000.

If the panel retains only `200` and `500`, they display roughly 96.8% and 3.2% because **the denominator is now 930**. The circle still looks 100% full, yet no longer represents all 1,000 requests. That is why comparing totals against filtered subsets is essential.

## 5. Loki Example: Log Breakdown by Level — Only When Level Covers Everything

Loki holds **log lines** and **streams with labels**. To draw a Pie chart, write a query returning **numeric values per group**, not raw text lines.

Suppose the pipeline attaches `level` labels to every `checkout` log stream. This query counts log lines per level over 1 hour:

```logql
sum by (level) (
  count_over_time(
    {service_name="checkout"}[1h]
  )
)
```

Run the query in an appropriate mode to get **one value per level** at the target timestamp, then confirm output in Explore. `service_name` and `level` labels only work if they **actually exist** in Loki; if `level` sits inside JSON lines, parse/normalize appropriately before aggregating.

### 5.1. Checking Log Breakdown Accuracy

- Every log line must carry **exactly one level** per schema, e.g., `INFO`, `WARN`, `ERROR`, `DEBUG`.
- Lines **missing a level** must be detected/reported rather than silently dropped.
- Duplicate log ingestion by collectors/forwarders skews counts.
- Never mix `ERROR` streams from one tenant with `INFO` from another and call it one population.
- Use a consistent time window and check retention/ingest lag.
- Never interpret "3% of logs are ERROR" as "3% of requests failed" when one request can emit multiple logs or none at all.

### 5.2. Log Count vs. Log Rate

```logql
sum by (level) (
  rate(
    {service_name="checkout"}[5m]
  )
)
```

This query returns **log lines/second** by level. If every slice uses the same rate window/timestamp and groups cleanly, Pie chart shows **the composition of current log rate**, not the composition of total logs over 1 hour.

Both can partition **different** totals. Name the panel accurately: "Log count breakdown by level in 1h" is not equivalent to "Log rate share by level over 5m".

### 5.3. When Not to Use Pie Chart for Loki

- When reading **individual error log contents** → **Logs/Explore or Table**.
- When finding **when errors spiked** → **Time series with count/rate by level**.
- When comparing **multiple services** with wildly different log volumes → **Bar chart/stacked bars**, or aligned multi-panels.
- When levels are inconsistent, logs unparsed, or ingestion partial → data cannot be claimed as a complete composition.

## 6. Tempo: Span Counts Do Not Equal Request Counts

Tempo stores traces and spans; one trace can hold many spans across different services. **Counting spans by service** does not equal **counting requests by service**, because requests generate varying numbers of spans.

Example:

```text
Request A: checkout root span
  ├─ inventory span
  ├─ payment span
  └─ database span

Request B: checkout root span
  └─ database span
```

Putting span counts by service into a Pie chart titled "Request share by service" misleads viewers:

- Request A creates more spans than B.
- A single request crosses multiple services, contributing to multiple service slices.
- Sampling can omit traces for entire portions of requests.
- Individual spans may go unrecorded or carry inconsistent attributes.

**If trace-derived metrics exist** (such as span metrics, service metrics, or TraceQL metrics depending on backend/version/config), use Pie chart only after proving the metric truly **counts non-overlapping units from the same set**. You may need to count root spans only or a well-defined operation type while accounting for sampling effects. Merely having a Tempo data source **does not guarantee** these conditions hold.

For incident investigation, use a Pie chart of HTTP status counts from metrics as an overview, then use **data links / Explore** to open Loki logs and Tempo traces for detailed evidence.

## 7. Configuring Pie Chart in Grafana: Check Inputs Before Colors

Menu names vary across Grafana versions. The steps below describe the standard workflow for creating a **Pie chart panel**.

### 7.1. Step 1 — Verify Query and Groups

1. Open **Explore**, pick the right data source (Prometheus or Loki metric query), time range, service, and environment.
2. Run a query yielding **one numeric value per group** at a defined timestamp/window.
3. Inspect **Table** or raw data: how many groups, values, units, and labels?
4. Sum/verify the **total**; check for duplicate or missing groups.
5. Note the dataset name and population for the planned title.

If the query returns no data, Pie chart will not fix it. Verify backend ingestion, label names, and user query permissions.

### 7.2. Step 2 — Create the Pie Chart Panel

1. In a test dashboard, click **Add visualization** or equivalent panel creation action.
2. Select the data source and paste the tested query.
3. Choose **Pie chart** visualization.
4. For Prometheus, prefer **Instant** when the expression already aggregates over the full range like `increase(...[$__range])`.
5. Under **Value options**, check **Show: Calculate** or **All values**, **Calculation**, and **Fields** according to your UI.
6. Confirm each category has **exactly one value** and each value yields **exactly one slice**.
7. In **Inspect → Data**, compare category lists and numbers before and after transformations.

**Common pitfall:** a range query returns dozens of points per status, and Pie chart uses *Total* to sum every plotted sample. That rarely equals request count over the window. Prefer queries that compute **one accurate range total** in the backend, keeping display calculations minimal.

### 7.3. Step 3 — Configure Legend, Labels, Tooltips

Ensure users know **which slice is which group**, especially if colors shift when new groups appear.

| Option | Purpose-driven recommendation |
|---|---|
| **Title** | State population, grouping, and window: "Checkout requests by HTTP status — last 1h" |
| **Legend** | Show meaningful group names; include values and % if helpful |
| **Tooltip** | Show real value and percentage with accurate unit |
| **Slice labels** | Enable only while readable; omit text clutter on tiny slices |
| **Pie/Donut** | Donut leaves center space or highlights total when well-designed; does not change semantics |
| **Sort** | Sort consistently by value or category to match use case |
| **Color** | Keep colors stable for key groups; never rely on color alone |
| **Unit** | Requests, log lines, or defined quantity; never mix units |
| **Description** | Document denominator, formula, window, and Other/Unknown rules |

Never treat a slice percentage as "SLO met" unless it matches the exact SLI definition. Pie chart illustrates breakdown, not an SLO threshold panel.

### 7.4. Step 4 — Handle Too Many or Too Small Groups

A Pie chart with 20–30 thin slivers is hard to read. With many categories:

- Consider **grouping by class** cleanly (2xx/3xx/4xx/5xx) if each status maps to one class.
- Use **Other** computed as full total minus displayed groups, verifying non-negativity and zero double-counting.
- Use **Table** for small-group details and **Bar chart** for rankings.
- Avoid hiding small slices while keeping the title "all requests".

Guidelines like **5–7 slices** are readability tips, **not fixed technical limits in Grafana**. The real goal is letting on-call engineers read every group and percentage without guessing colors or squinting at hairline slices.

### 7.5. Step 5 — Save and Read Back

1. Save the panel/dashboard using your version's UI.
2. Reload the dashboard; check query, data source UID, time range, value options, legend, colors, and transformations.
3. Switch dashboard variables like `service` or `environment`; confirm the denominator shifts as intended.
4. Open with an actual viewer account to verify dashboard/data source permissions.
5. If managed via **provisioning/GitOps**, commit changes to the controlled source and re-verify after deployment.

Pie chart settings live at the **visualization layer**. Saving does not persist metric/log/trace data long-term, extend retention, or create alert rules.

## 8. Reading Data Frames and Using Transformations Carefully

Pie charts can receive differently shaped data. Always inspect **actual data returned by the data source/plugin**, not just the visual circle.

### 8.1. One Value per Series

Prometheus `sum by (status) (increase(...))` in Instant mode returns multiple series tagged with `status`. Each series carries one value, making a clean slice candidate. Grafana normally renders these directly once Value options are configured properly.

### 8.2. A Two-Column Table

Compatible SQL/CSV sources may return a conceptual table:

| status | requests |
|---|---:|
| 200 | 900 |
| 404 | 70 |
| 500 | 30 |

Depending on plugin and Value options, you may need **All values** or a transformation so each numeric row binds to its category label. Inspect slice names, not just numbers; if all three slices say `requests` without distinguishing status, configuration is incomplete.

Illustrative SQL query grouping an event table (assuming compatible data and SQL adapter exist):

```sql
SELECT
  http_status,
  COUNT(*) AS request_count
FROM requests
WHERE service = 'checkout'
  AND environment = 'production'
  AND occurred_at >= :start_time
  AND occurred_at < :end_time
GROUP BY http_status
ORDER BY request_count DESC;
```

**Note:** `:start_time` and `:end_time` are **conceptual parameters**. Real placeholder/macro syntax depends on database and Grafana SQL plugin. If `requests` holds multiple rows per request or came from a 1-to-many JOIN, `COUNT(*)` overcounts. Ensure one row equals one counted unit.

### 8.3. Multi-Point Range Data

If a panel receives:

| Time | status | rate (requests/s) |
|---|---|---:|
| 10:00 | 200 | 100 |
| 10:01 | 200 | 120 |
| 10:00 | 500 | 4 |
| 10:01 | 500 | 10 |

Summing all rate values per status via a transformation **does not equal** "requests in two minutes", because rate is a speed dependent on step and rate window. Compute the time-window sum in the backend (e.g., `increase()` on counters) or integrate properly rather than blindly using `Reduce → Total`.

### 8.4. Transformations Can Drop Groups or Double-Count

| Transformation / operation | What can go wrong? | What to check |
|---|---|---|
| **Labels to fields** | Moves group labels to fields, changing shape and creating multiple value columns | Verify which column becomes slices |
| **Group by** | Grouping on wrong keys drops or merges categories | Check totals before and after |
| **Join by field** | 1-to-many joins multiply rows/values | Confirm key uniqueness |
| **Reduce** | Last/Mean/Total mismatches the window definition | Compare against source query |
| **Filter fields/values** | Excludes a group from denominator without updating description | Recompute total and identify dropped groups |
| **Organize fields** | Renames/hides category or numeric field | Compare slice names post-transform |
| **Sort/Limit/Top N** | Keeps only top groups, re-normalizing remaining slices to 100% | Show Other or change interpretation |

**Rule:** keep a transformation only when you can explain **why the total stays valid**, not merely because the circle looks cleaner after reshaping.

## 9. Zero, Negative, Null, and Missing Data

### 9.1. Total Equal to Zero

If zero requests were recorded over a window, `[0, 0, 0]` sums to 0. `x_i / T` is **undefined** when `T = 0`. There is no real breakdown to plot.

Operational dashboards should clearly state **"No requests in selected range"** when observation evidence exists; if the backend returned no series or query errors, distinguish that from genuinely observing zero requests.

### 9.2. A Category Equal to Zero

A zero slice has zero area. Viewers may overlook the group even though it belongs in the schema. If the absence of a critical group (e.g., **0 HTTP 5xx errors**) matters operationally, pair with a **Table or Stat** showing `0` with a clear label.

When Prometheus never creates a series for an unseen status, **absence differs from a verified zero**. Rely on total counters and instrumentation conventions rather than fabricating zeros blindly.

### 9.3. Negative Values

A pie chart has no standard meaning for "negative slices of a positive total." For signed balances/deltas like profit/loss or net flows, use **Bar chart, Table, Time series**, or signed-compatible visuals. Never take absolute values just to draw a pie, as that alters business meaning.

### 9.4. Null and No Data

Nulls, absent series, or query errors must be handled by root cause:

- **Query error:** bad syntax, timeout, data source/permission error.
- **No data:** no results matched filters and time bounds.
- **Null field:** absent value or null introduced by join/parsing.
- **Valid 0:** source genuinely measured/counted 0.

Never default to "unknown = 0" or "healthy = 100%" when data is missing; that creates false confidence during telemetry outages.

## 10. Composition Over Time: What Are Pie Chart's Limits?

A Pie chart is a **snapshot of composition over one window or timestamp**. It hides **when** error rates rose or a slice shifted.

Suppose:

- From 10:00–10:59: 5xx rate is under 0.1%, except 10:25–10:30 when it jumps to 30%.
- A Pie chart for the full hour shows 5xx at 3%.

3% may be accurate for the full hour yet **hides a severe 5-minute outage**. Incident response needs a Time series of error rate over fine windows.

### 10.1. Match Visualization to Question

| Question | Usually suitable visualization | Why? |
|---|---|---|
| "In 1 hour, which HTTP status took the largest share?" | Pie/Donut if groups are few | Shows composition of one total |
| "Which status had **higher request counts**?" | Bar chart | Easy to compare bar lengths and small groups |
| "When did the 5xx rate start rising?" | Time series | Preserves the time dimension |
| "At each timestamp, how did 2xx/4xx/5xx shares shift?" | 100% stacked time series or windowed table, when configured properly | Tracks composition over time |
| "How many requests per class in each interval?" | Stacked bar/time series by count | Shows both totals and additive parts |
| "What are the exact small-group counts?" | Table | Reads full names, numbers, and percentages |
| "What do error logs say?" | Logs/Explore | Inspects event text |
| "Which span slowed down a failing request?" | Trace view in Tempo | Inspects span hierarchy and durations |

### 10.2. Ratio and Absolute Scale Both Matter

Consider:

- Hour A: 10 requests, 1 error ⇒ **10% errors**.
- Hour B: 100,000 requests, 1,000 errors ⇒ **1% errors**.

Hour A's Pie chart has a much bigger error slice by share, yet Hour B has **far more absolute errors**. Pair with a Stat/Table of total requests or throughput Time series so on-call never sees percentages without scale.

### 10.3. Comparing Multiple Pie Charts Is Hard to Read

Two Pie charts side by side make comparing small slices difficult, especially when totals and group sets shift. When comparing **before vs. after deploy**, consider:

- **100% stacked bar** for shares across two periods.
- **Grouped bar** for category counts.
- **Table** with before, after, delta, and percentage columns.
- **Time series** for error rates or counts over time.

Not every "breakdown" question requires a circular chart.

## 11. Using Pie Charts Responsibly in Incident Dashboards

A `Checkout Operations` dashboard can follow this layout:

```mermaid
flowchart TD
    A["Dashboard: Checkout Operations"] --> B["Stat: total requests and error ratio"]
    A --> C["Time series: RPS / HTTP 5xx ratio"]
    A --> D["Pie chart: HTTP status distribution in selected range"]
    A --> E["Table: status, count, percent"]
    C --> F["Loki Explore: logs around error timestamp"]
    D --> F
    F --> G["Tempo: trace by trace_id"]
    C --> G
```

Pie chart answers **composition**, not load or trend. An adjacent Table lets engineers read small slices and audit the total.

### 11.1. Rules for Variables

When using `$service`, `$environment`, or `$cluster` variables:

1. Ensure queries apply filters **uniformly across all groups**.
2. For Prometheus multi-select/*All*, use proper operators and interpolation (e.g., `=~"$service"` when configured with regex escaping).
3. Check whether Prometheus label names differ from Loki's `service_name`.
4. If the panel is titled "System-wide", a service variable must not silently shrink the denominator to "one service".
5. After switching variables, re-read **total and groups** in Inspect → Data.

### 11.2. Signal Linking During Investigation

When the `500` slice grows:

- Use a query/Time series to pinpoint **when** errors rose.
- Open Loki in Explore with matching time range and service to inspect error logs.
- If logs hold a trace ID still retained in Tempo, use a **derived field/data link** to open the trace.
- Verify data source permissions for target users; links must work for real accounts.

Never jump to "the 500 slice grew, so the database broke": a Pie chart describes **HTTP outcome composition**, not root cause.

### 11.3. Permissions and Provisioning

Verify:

- Dashboard and folder view/edit permissions match user roles.
- Prometheus/Loki/Tempo data sources query the right tenant and scope.
- Queries, time ranges, variables, value options, legends, and transformations are persisted.
- Dashboard/data source UIDs stay stable across environments.
- UI edits are not overwritten by **provisioning/GitOps** outside review workflows.
- No API tokens, passwords, or sensitive data live in dashboard JSON or panel descriptions.

Pie charts do not create alert rules automatically; if 5xx share needs alerting, define **separate SLI/SLO and alert logic**, including *No data* handling and evaluation duration.

## 12. Checklist to Audit a Pie Chart When Shares Look Suspicious

### Step 1 — Identify Question and Denominator

Ask: "What **total** is this chart dividing?" If the answer is no clearer than "Grafana numbers", stop and redefine the query.

### Step 2 — Open Explore and Record Group Values

Run the query and verify:

- Data source and tenant.
- Start/end timestamps.
- Unit (requests, logs, bytes).
- Group labels.
- Non-negative values.
- Total and missing groups.

In Prometheus, compare grouped query against total query. In Loki, compare total log count against per-level counts. Never use raw log lines to infer percentages of total HTTP requests.

### Step 3 — Use Query Inspector

Inspect the **executed query**, interpolated `$__range` if shown, Instant/Range mode, step, point count, errors, and query duration. If numbers shift with time range, confirm whether data changed or Reduce mode changed.

### Step 4 — Inspect → Data

Confirm **which field/series feeds each slice**. Record:

- Category labels and values.
- Whether multiple timestamps exist per category.
- Whether transformations duplicate, filter, or Reduce data.
- Whether post-transformation sum matches pre-transformation sum.
- Whether any series lack status/level or form an "unknown" group.

### Step 5 — Test Edge Cases

Test high-volume windows, low-event windows, zero total / zero series, and a query error case (in an appropriate lab). When data is absent, never show a fake "100% healthy" circle just because one remaining slice rendered.

### Step 6 — Reader Comprehension Test

Ask an operator: "How many requests are in the red slice?", "Which total is the percentage computed over?", "Are any statuses omitted?", "When did errors begin?". If they cannot answer the last question from the Pie chart alone, that is the chart's **natural limit**, not a bug—provide Time series/drill-down alongside it.

## 13. Hands-On Lab: From HTTP Counter to Verifiable Pie Chart

**Prerequisites:** Grafana, Prometheus data source, and permissions to create/edit a test dashboard. Loki and Tempo are optional extensions if ingested data exists. Replace sample metric/label names with real ones in your environment.

### Part A — Verify Groups Partition One Total

1. In Explore, locate the HTTP request counter and actual status label.
2. Fix service, environment, and time range (e.g., Last 1 hour).
3. Run `sum by (status) (increase(...[$__range]))` on the real metric as **Instant** at window end.
4. Run the ungrouped total expression with identical selectors and window.
5. Tabulate statuses, values, and shares of total, verifying zero overlap.
6. Note any missing-label statuses, counter resets, or extrapolated non-integer outputs.

### Part B — Configure Panel and Cross-Check

1. Build a Pie chart panel from the verified query.
2. Set Value options so each status produces exactly one slice; inspect via **Inspect → Data**.
3. Show labels, values, and percentages in legend/tooltips where supported by UI.
4. Place a Table beside it with the same per-status values and verify the sum of slices.
5. Switch the query from **Instant** to **Range** and inspect Reduce behavior; explain why Total over rate/range samples does not equal window request count.
6. Revert to the valid query and configuration, save the dashboard, and reload.

### Part C — Test Category Filtering and Variables

1. If multiple statuses exist, intentionally filter to only a subset in a test panel.
2. Compare displayed total with original total and observe how slice percentages **re-normalize** to the remaining subset.
3. Restore omitted groups, or add an accurately computed Other slice if required.
4. Change `$service` or `$environment` and check whether the denominator changes.
5. Test a time range with little or zero traffic and record proper status without turning No data into 100%.

### Part D — Loki and Tempo Extensions

1. With Loki having `level` labels, run `count_over_time()` by level; check that no log lines are dropped or double-counted.
2. Display raw log lines via Logs/Explore instead of Pie chart and explain the difference.
3. If Tempo has traces, open a multi-span trace and explain why per-service span counts cannot default to a Pie chart of request shares.
4. From the dashboard, follow links to Loki and Tempo to investigate a rising HTTP 5xx group.

### Acceptance Table

| ID | Acceptance criterion |
|---|---|
| **AC-01** | Clearly states **denominator, unit, time range, and entity population** of the Pie chart |
| **AC-02** | Proves groups are **non-overlapping and sufficiently cover** the analyzed total |
| **AC-03** | Reconciles sum of slices with total query and explains any discrepancy |
| **AC-04** | Distinguishes window-aggregated Instant queries from Range queries and Reduce over samples |
| **AC-05** | Pie chart shows accurate group names, counts, and percentages; Table cross-checks values |
| **AC-06** | Identifies Top N/omitted-group denominator distortion, with transparent Other policy |
| **AC-07** | Handles zero totals, No data, null, and query errors without fake "100% healthy" states |
| **AC-08** | Explains when Bar chart, Table, or Time series should replace Pie chart |
| **AC-09** | Dashboard works after Save/readback, variable changes, and under target user permissions |
| **AC-10** | In Loki/Tempo extensions, does not equate log count or span count with request count |

## 14. Pre-Delivery Pie Chart Checklist

- [ ] Panel title states "distribution of **what**", grouped by what, over which window.
- [ ] Slices belong to **the same total** and share the same unit.
- [ ] Group set is **mutually exclusive**, with zero double-counting.
- [ ] No important group omitted, or `Other` is **computed from the full total**.
- [ ] Valid denominator **greater than 0**, with no negative or undefined values.
- [ ] Verified **Instant/Range** mode and Reduce do not sum overlapping windows.
- [ ] Reconciled **sum of slices** against an independent total query with matching definition.
- [ ] Few slices and clear labels/legend/tooltip; no guessing tiny slices by color.
- [ ] Small important groups readable in an accompanying **Table** or Bar chart.
- [ ] **Time series** panel provided when detecting timing of shifts matters.
- [ ] Tested 0, null, No data, query errors, and sparse data.
- [ ] Under variable/time-range changes, denominator still matches title and goal.
- [ ] If using Loki/Tempo, verified **real units**, sampling, and counting rules.
- [ ] Saved/read back and verified viewer permissions, data source UIDs, and provisioning.

## 15. Self-Check Questions

1. When do three numbers qualify to be displayed as three slices of a Pie chart?
2. Why can't "total logs" and "ERROR logs" be plotted as two independent slices?
3. Why does a chart showing only the Top 3 services still sum to 100% yet mislead viewers?
4. How does `sum by (status) (increase(counter[1h]))` in Instant mode differ from `sum by (status) (rate(counter[5m]))` in Range mode for a Pie chart?
5. Why isn't Reduce → Total on requests/s values automatically equal to total requests?
6. In the 900, 70, 30 requests example, what percentage is the `500` slice?
7. When a Loki query returns log counts by level, what must hold true to call it the composition of all logs?
8. Why does a single request spawning multiple spans make per-service span counts unreliable as request shares?
9. Since a zero-valued slice has zero area, how should you surface that important zero?
10. When the total equals 0, are per-slice percentage formulas defined?
11. If you need to detect a sharp 5-minute error spike inside an hour, is a 1-hour Pie chart sufficient?
12. When do Bar chart or 100% stacked chart support comparisons better than Pie chart?
13. What must you check when changing a `service` variable makes slices vanish or percentages shift?
14. Why doesn't a percentage in a Pie chart prove an SLO is met or an alert exists?
15. Which pieces of evidence should be saved so teammates can reproduce a Pie chart in Grafana?

## Key Takeaways

**Choose a Pie chart only when values genuinely represent non-overlapping parts of the same whole, within the same scope, unit, and time window.** Grafana can compute slice shares over displayed values automatically, yet it cannot verify denominator completeness, prevent double-counting, or fix flawed query semantics.

Verify **query → data frames → transformations → Value options → sum of slices → labels and percentages**. With Prometheus metrics, get window counts right; with Loki, separate log lines from log counts; with Tempo, never use spans as request proxies without proving uniqueness and sampling coverage. When the goal is ranking, exact reading, or spotting when changes occurred, **Table, Bar chart, and Time series** usually fit better. A meaningful Pie chart helps on-call understand **which part belongs to which total**, not merely look pretty.
