# Using XY chart when analyzing relationships between two quantities

## 1. Lesson goals and scenario

In the **Specialized Visualizations** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, many dashboards focus on the time axis: how request rates fluctuate, when error logs appear, and when traces slow down. Yet some questions require placing **two quantities side by side** rather than plotting one against time:

- As **requests/second** rise, does **p95 latency** rise as well?
- Do services with **high CPU usage** simultaneously suffer a **high error rate**?
- Are the highest-traffic endpoints necessarily the slowest ones?
- Is there any service with **low traffic yet very slow**, requiring dedicated investigation?

In Grafana, **XY chart** plots the relationship between an **X** field and a **Y** field from properly structured data. In its common **scatter plot** form, each point represents an entity or an observation. Further right means larger X; higher up means larger Y. That reveals trends, clusters, and **outliers** that two separate Time series panels rarely make obvious immediately.

After this lesson, learners can:

1. Distinguish **XY chart**, **Time series**, **Heatmap**, **Histogram**, and **Table**; choose XY chart when the question asks for a **relationship between two variables**.
2. Structure data so each row holds an X–Y pair **joined on the right key within the same measurement context**.
3. Build an XY chart from a SQL table or from two aggregated Prometheus queries joined by a shared label.
4. Configure X/Y fields, points/lines mode, units, min/max, scales, tooltips, and legends, understanding version/plugin limits.
5. Spot errors caused by mismatched timestamps, differing populations, mismatched units, missing data, low sample counts, or excessive cardinality.
6. Use observed relationships to open Explore, Loki logs, Tempo traces, or time-based panels to **test hypotheses** without confusing correlation with causation.

**Running scenario:** the on-call team monitors `checkout` and related services. Some services handle high traffic while staying fast; another service gets few requests yet exhibits high p95 latency. Instead of sorting by latency or traffic alone, we want **each service as one point** with **X = requests/second** and **Y = p95 latency (ms)**.

> **Prerequisites:** this lesson uses illustrative metrics, labels, and tables. To run on a live system, Grafana needs compatible data sources, query permissions, and instrumented/ingested data. SQL, PromQL, and UI steps may require adjustment for your schema, Grafana version, and plugins. Without backend data, XY chart cannot invent observations.

## 2. What kinds of questions does XY chart answer?

### 2.1. How it differs from Time series

**Time series** typically plots **X = time**, **Y = one quantity**, answering “when?” and “for how long?”. **XY chart** lets X be an **arbitrary numeric quantity**, such as request rate, CPU%, request count, or connection count, and Y be another quantity such as latency, error rate, or error count.

| Question | Suitable visualization | Why |
|---|---|---|
| Did p95 latency spike at 14:10 or 14:20? | **Time series** | Needs observation along a time axis |
| Do services with high request rates tend to have high p95? | **XY chart (points)** | Both X and Y axes are metrics; each point is a service |
| How does latency distribution across buckets shift over time? | **Heatmap** | Each cell is time × latency band; color encodes count |
| Which range do individual request latencies cluster in? | **Histogram** | Needs frequency by value bucket |
| Which service has the highest p95, with exact values and labels? | **Table/Bar gauge** | Needs clear ranking and exact numbers |
| How long did Ready/NotReady states last? | **State timeline** | Data is discrete states, not two numeric variables |

**XY chart does not plot time on the X axis by default.** If data carries multiple timestamps, decide whether each point is a **snapshot at one moment**, a **time bucket**, or a **service across the selected range**. Without that decision, a chart can mash many timestamps into an unreadable cloud.

### 2.2. Each point must be clearly defined

Example dataset aggregated over the same observation window:

| service | requests_per_second | p95_latency_ms | request_samples |
|---|---:|---:|---:|
| catalog | 310 | 140 | 18.600 |
| checkout | 185 | 420 | 11.100 |
| payments | 62 | 610 | 3.720 |
| profile | 44 | 220 | 2.640 |
| search | 390 | 175 | 23.400 |

**This is illustrative data**, not metrics from a live system. Assuming each row represents one service at the same timestamp and window:

- `catalog`: point **(310 req/s, 140 ms)**.
- `checkout`: point **(185 req/s, 420 ms)**.
- `payments`: point **(62 req/s, 610 ms)**.
- `search`: point **(390 req/s, 175 ms)**.

A valid observation is: **in this example dataset**, `payments` has high p95 despite a low request rate. You cannot conclude “low traffic makes payments slow” or “search is always fast” from a single snapshot.

### 2.3. Reading four quadrants of the chart

Suppose an ops team **chose** reference lines **X = 200 req/s** and **Y = 300 ms** to divide the space:

| Quadrant | How to read | Investigation direction |
|---|---|---|
| Low X, Low Y | Low traffic, low latency | Likely normal; still check error rate and sample count |
| High X, Low Y | High traffic, low latency | Signs of healthy scaling during observation |
| Low X, High Y | Low traffic yet slow | Check cold starts, dependencies, sample count, outliers |
| High X, High Y | High traffic and slow | Suspect load saturation; check CPU, queues, error rate, tracing |

Thresholds **200 req/s** and **300 ms** are purely learning examples, **not universal SLOs**. A batch worker service and an HTTP gateway have different load profiles; one threshold cannot fit all services without agreed targets.

## 3. Valid XY data needs matching X–Y pairs per entity

### 3.1. One row, one value pair

The easiest data shape in Grafana is a **tabular data frame** containing two **numeric** fields for X and Y, plus fields identifying each entity:

~~~text
service    requests_per_second    p95_latency_ms    environment
catalog    310                    140               prod
checkout   185                    420               prod
payments   62                     610               prod
~~~

Here, every row requires the **same population and calculation window**. Never pair `requests_per_second` for `checkout` in production with `p95_latency_ms` for `checkout` in staging and call it a single system's load–latency curve.

### 3.2. Join key matters more than row order

Suppose two queries return separate datasets:

| Query A: traffic |  | Query B: latency |  |
|---|---:|---|---:|
| service | req/s | service | p95 ms |
| checkout | 185 | catalog | 140 |
| catalog | 310 | payments | 610 |
| payments | 62 | checkout | 420 |

Joining **by row position** produces bogus points: `checkout=(185,140)`, `catalog=(310,610)`, etc. You must join **by the `service` key**, after verifying both queries share the same environment/tenant and time window.

Correct result:

~~~text
catalog   -> (310, 140)
checkout  -> (185, 420)
payments  -> (62, 610)
~~~

If data is further partitioned by namespace, cluster, or tenant, the join key usually needs to be **(environment, cluster, namespace, service)**, not just `service`. Two services with the same name in different namespaces are **not** the same entity.

### 3.3. Same timestamp or same calculation window?

A relationship can be examined under different definitions:

1. **Snapshot by service:** X is last-5m request rate, Y is last-5m p95 latency, one point per service.
2. **Snapshots over time for one service:** at each minute, X is 5m request rate and Y is 5m p95; one point per minute. Points can trace a trajectory in X–Y space.
3. **Deployment phases:** each point represents a build/release with average traffic and p95 latency over its corresponding period.

These three approaches answer **three different questions**. Never mix a per-service snapshot with per-minute snapshots in the same point set without clearly separating series/labels.

### 3.4. Do not impute missing values as 0

If the backend lacks histograms for `payments`, the p95 field may be **null**. Plotting `(62, 0)` tricks readers into thinking the service responds instantaneously, when in fact **no latency measurement exists**. When filtering/aggregating, distinguish:

- **Valid 0:** e.g., request count = 0 during an actually observed window.
- **Null/No data:** missing measurement or query could not run.
- **NaN/Inf:** undefined calculation, such as a zero denominator.
- **Stale:** an old last value no longer reflecting current behavior.

In an XY chart, it is better to **omit points lacking both coordinates** and show the count of excluded items in a note/query check rather than forcing them to the origin.

## 4. Preparing Grafana and selecting data sources

1. Log in to Grafana with query and lab dashboard editing permissions.
2. Check **Connections → Data sources**, selecting the right backend/tenant.
3. Use **Explore** to run Query X and Query Y separately; check field names, labels, units, and timestamps for each.
4. Choose **one shared time range**; prefer absolute UTC intervals when reproducing historical incidents.
5. Create a lab dashboard and add an **XY chart** visualization. Menu names vary by version; in some releases, visualization types or options may depend on version/plugins.

**Least error-prone path:** if using a SQL backend, write **one query returning a single table with two numeric columns X and Y**. If using Prometheus returning two sets of instant vectors, prepare steps to turn labels into columns and join on the exact key.

**Do not treat “Save & test” as proof your data is right.** It mainly verifies connectivity; inspect Query X/Y in Explore and verify final points in the XY chart.

## 5. Method 1: One SQL query returning X–Y pairs

Suppose a PostgreSQL data source has the following **illustrative** events table:

~~~sql
-- Hypothetical source schema:
-- request_events(
--   event_id bigint,
--   observed_at timestamptz,
--   environment text,
--   service text,
--   status_code integer,
--   duration_ms double precision
-- )
~~~

We want one point per service within the **same time range**. Choose:

- **X:** recorded request count in the selected range.
- **Y:** p95 duration percentile (ms) in the same range.
- **Supporting info:** sample count and HTTP 5xx %.

~~~sql
SELECT
  service,
  COUNT(*)::double precision AS requests_in_range,
  percentile_cont(0.95) WITHIN GROUP (
    ORDER BY duration_ms
  )::double precision AS p95_latency_ms,
  COUNT(*)::bigint AS request_samples,
  (
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0)
  )::double precision AS http_5xx_pct
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
  AND duration_ms IS NOT NULL
GROUP BY service
HAVING COUNT(*) >= 30
ORDER BY requests_in_range DESC, service ASC;
~~~

**Explanation:**

1. `$__timeFilter(observed_at)` is a **Grafana PostgreSQL data source** macro expanded into a time-range condition. The query won't run verbatim in `psql` without substituting the macro.
2. `COUNT(*)` is the **request count over the whole selected time range**, **not requests/second**. Thus the X axis must read `Requests in selected time range`, or the formula must be updated if you truly want rate.
3. `percentile_cont(0.95)` computes p95 across **durations in the filtered event set** when enough data exists; unit is **ms** per column definition.
4. `HAVING COUNT(*) >= 30` filters out very low-sample services by learning convention to reduce noisy points; 30 **does not guarantee** statistical stability for p95 and is not a universal production threshold.
5. `http_5xx_pct` is computed over **rows remaining after `duration_ms IS NOT NULL`**; if requests missing durations are excluded, this error rate may differ from overall traffic. Document the denominator clearly.
6. `ORDER BY` only sorts output rows; **XY chart does not use row index as the X coordinate**.

### 5.1. Adjusting the query if X should be req/s

Conceptually:

\[
\text{requests/second} = \frac{\text{requests in range}}{\text{range duration (seconds)}}.
\]

Over an absolute 10-minute range, X = 600 requests means roughly **1 req/s**. Do not divide `COUNT(*)` by the span between first and last event timestamps if sparse events/gaps shrink that span below the requested range. Use **the dashboard's actual start/end timestamps** properly interpolated with matching types/units by the plugin, or a backend query/recording rule providing rate directly.

In this SQL lab, we **keep X = requests_in_range** for a clear query free of version-specific macro differences. When comparing services, keep the same **time range**; when comparing dashboards of different durations, never compare raw request counts directly without normalizing.

### 5.2. Verify before plotting

Before switching to XY chart, view the query as a **Table** and confirm:

- Exactly **one row** per service, no mixed environments.
- Both `requests_in_range` and `p95_latency_ms` are **Number** types, not strings like `"420 ms"` or `"100 req"`.
- No negative or out-of-domain p95 values, no nulls/NaNs.
- `service` uniquely distinguishes points; add cluster/namespace to the key if names repeat.
- Row count and `HAVING` filter fit the analysis goal.

Once the table data is clean, configuring XY chart is vastly simpler than compensating for bad pairs with colors or axis tweaks.

## 6. Method 2: Using Prometheus to produce two quantities

In observability stacks, a more common alternative to SQL is two PromQL expressions evaluated at the **same timestamp**. They can return instant vectors sharing the same service label.

### 6.1. Query A — Request rate by service

~~~promql
sum by (service) (
  rate(
    http_requests_total{environment="prod"}[5m]
  )
)
~~~

Result: **average requests/second over a 5-minute rolling window**, one series per `service` label (if metrics and labels exist). **Instant** mode usually fits when you want one point per service at evaluation time.

### 6.2. Query B — p95 latency by service

With a **classic Prometheus histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{environment="prod"}[5m]
    )
  )
)
~~~

Result: **estimated p95 latency in seconds** per service from `le` buckets over a 5-minute window. For native histograms or differently named metrics, syntax and capabilities differ; do not apply this mechanically.

If the Y axis needs **milliseconds**, scale the query explicitly:

~~~promql
1000 *
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{environment="prod"}[5m]
    )
  )
)
~~~

Multiplying by 1000 gives **ms**. Never simply rename “seconds” to “milliseconds” without confirming Grafana applies the right formatting/scaling.

### 6.3. Turning two queries into one X–Y table

Two separate Prometheus queries can return frames/series with differing labels. To feed XY chart, you need **one data frame or valid series mapping** containing X/Y pairs per service:

~~~mermaid
flowchart TD
    A[PromQL A: req/s by service] --> C[Instant result + convert service label to field]
    B[PromQL B: p95 ms by service] --> D[Instant result + convert service label to field]
    C --> E[Join by field: service]
    D --> E
    E --> F[Organize fields:<br/>service, requests_per_second, p95_ms]
    F --> G[XY chart<br/>X = req/s, Y = p95 ms]
~~~

Suggested workflow:

1. In **Explore**, run Query A and Query B independently; verify every service has values and matching label names.
2. In the panel editor, add both queries, preferring **Instant** mode when aiming for **one point per service**.
3. Apply a transformation such as **Labels to fields** (or whatever converts labels cleanly for your plugin output) to promote `service` into a column.
4. Rename Query A's numeric field to `requests_per_second` and Query B's to `p95_ms` to avoid colliding `Value` columns.
5. Apply **Join by field** on `service`. With multiple namespaces/tenants, join on the **full composite key** or pre-filter both queries to one scope.
6. Use **Organize fields by name** or an equivalent transformation to keep X, Y, `service`, and annotation fields.
7. Check **Table view** of the final output: every row has one service, both X and Y, and no duplicated rows.
8. Select XY chart and bind X/Y to the normalized fields.

**Note on transformations:** ordering, names, and frame compatibility of **Join by field**, **Labels to fields**, **Merge**, and **Reduce** vary by data structure and Grafana version. There is no single transformation chain guaranteed to work on all sources. If joining duplicates rows, introduces widespread nulls, or drops fields, **fix the data frame structure first** rather than hiding broken rows with arbitrary filters.

### 6.4. Conditions that break the join

- `service="checkout"` in metric A is production while histogram B is staging.
- Request metric uses `service`, histogram uses `service_name`, and labels aren't mapped consistently.
- One query retains unaggregated `instance`/`pod` labels, producing multiple rows per service and a **one-to-many join**.
- Query A runs **Instant** at 03:15 while Query B evaluates at another time or averages a full hour.
- One side uses `rate[5m]` while the other uses p95 `rate[30m]` without noting it on the dashboard.
- One metric is req/s while the other is absolute error count over the whole time range, then assumed to share semantics.

To avoid these pitfalls, treat **key**, **population**, **timestamp**, and **window** as an explicit data contract for the XY chart.

## 7. Configuring XY chart in Grafana

### 7.1. Choosing X/Y fields and series mapping

1. On the lab dashboard, choose **Add visualization → XY chart** (if supported by your version).
2. Point to the verified data source/query or transformation output.
3. Locate **X field / Y field** or **Series mapping** settings in your UI.
4. Bind **X** to `requests_per_second` or `requests_in_range` per your chosen query.
5. Bind **Y** to `p95_ms` or the corresponding duration field.
6. If Grafana offers **Auto** and **Manual** mapping modes, try Auto for simple data frames and switch to Manual when explicitly selecting fields, labels, or multiple series.
7. Inspect tooltips for several points: **X/Y coordinates must match the table**, not swapped.

Option names and layout depend on Grafana version, plugins, and frame count. What matters is that **number pairs are bound accurately**, not clicking one rigid button name.

### 7.2. Points or Lines?

**Points (scatter)** is the natural default when:

- Each point is **a service**, route, host, or deployment without inherent ordering among objects.
- You want to inspect **point clouds**, outliers, clusters, spread, and potential correlations.

Consider **Lines** only when:

- Points carry a **meaningful sequential order**, such as chronological progression of one service preserved in the data.
- You want to show a **trajectory over time** in X–Y space, and the UI/plugin actually connects points in data order as expected.

**Do not connect unordered services with lines.** If `catalog` follows `checkout` merely alphabetically, a line connecting them does not mean `catalog` “progressed” from `checkout`.

### 7.3. Point size and color

Some XY chart versions support customizing **point size**, **color by field/series**, or similar encodings. You can use:

- **Color by environment or service group**, if the plugin supports clear mappings and legends.
- **Size by `request_samples`** to emphasize well-sampled points, clearly noting `Size = samples`.
- **Highlights/overrides** for a service under investigation without completely hiding others.

If the size field spans a wide numeric range, normalize/bound min–max so huge points don't eclipse smaller ones. **Circle area and radius** do not scale linearly: doubling diameter quadruples area. Never use geometric point size to assert exact quantitative ratios unless the scaling rule is clear.

**Color and size are supplementary dimensions**, not replacements for exact X/Y coordinates. With many groups or dense overlaps, use a restrained palette, reduce opacity if supported, scope objects via query, or keep a Table for exact lookups.

### 7.4. Tooltip, legend, data links

Tooltips should clarify **which entity a point represents**, not just display two numbers:

~~~text
Service: checkout
X: 185 req/s (5m window)
Y: 420 ms (p95 over same 5m window)
Environment: prod
Observed at: 2026-12-08T03:15:00Z
~~~

This is an **illustrative tooltip** showing traceability fields. Plugins vary in what fields they show based on data frame/mapping. If the tooltip omits service name, consider providing series labels, description fields, legends, or a linked Table.

When **data links** are supported, you can link a selected service to its dashboard/Explore view carrying service and time range. Verify URL encoding/interpolation, data source UID, tenant, and permissions; never embed tokens or sensitive data in links.

## 8. Setting accurate units and X/Y axes

### 8.1. Two quantities have two different units

In the Prometheus example:

- **X = requests/sec**, a rate unit. `X = 200` means **~200 requests/second**, not 200 requests in 5 minutes.
- **Y = p95 latency (ms)**, a time unit. `Y = 400` means **~0.4 seconds**, not 400 seconds.

If using the SQL query from Section 5 verbatim:

- X must be **requests in selected time range**, **not** `requests/sec`.
- Y remains p95 ms.

Where the version allows configuring axis units, set each axis appropriately; otherwise state units clearly in **Axis labels, panel title, and description** to prevent ambiguity. Never try to fix a broken formula merely by changing the unit label.

### 8.2. Linear and logarithmic axes

**Linear scale** is the default choice for both axes when values stay within a moderate span. For example, `100 → 200 req/s` and `300 → 400 req/s` both represent **+100 req/s**.

**Logarithmic scale** (if supported by the chart/version for that axis) helps when values span several orders of magnitude: `1, 10, 100, 1,000 req/s`. It emphasizes ratios over absolute differences, giving `10..100` visual space similar to `100..1,000`.

**Warning:** log scales are undefined at 0 and negative values. If X or Y contains 0, null, or negative numbers (e.g., **delta vs baseline**), verify how Grafana/the plugin drops or displays those points before enabling a log axis. Never turn a valid 0 into 1 just to make it plot.

### 8.3. Min/max and the risk of false correlation

Auto-scaled axes can exaggerate tiny differences:

| Service | Request rate | p95 latency |
|---|---:|---:|
| A | 100 | 290 ms |
| B | 110 | 300 ms |

If the Y axis starts at `289 ms`, a 10 ms difference looks dramatic. For shared team reports, inspect **current axis bounds**, set min/max to fit the question, and clearly note truncated axes. Not every metric needs to start at 0, yet **axis bounds must be transparent**.

To compare charts across days or environments, keep the **same axes, units, and query definitions** when absolute comparisons matter. Two independently auto-scaled charts can look identical while hiding large numeric gaps.

### 8.4. Thresholds and reference regions

An XY chart may benefit from markers like `p95 = 300 ms` or `req/s = 200`. If the visualization supports axis thresholds/annotations/reference lines, use those supported features. Otherwise document reference points in the **description** or use companion panels—**never fabricate a fake threshold series pretending to be real data**.

The 300 ms mark is only a **learning example**; production thresholds must reflect real SLOs, service type, and p95 measurement method. Visual thresholds/references **do not create Grafana Alerting rules**.

## 9. Correlation does not imply causation

### 9.1. Positive, negative, or unclear correlation

In a scatter plot:

- **Upward-right trend:** higher X tends to align with higher Y in the observed set; positive association/correlation.
- **Downward-right trend:** higher X tends to align with lower Y; negative correlation.
- **Scattered cloud:** no simple trend; may contain multiple subgroups or non-linear behavior.
- **Two distinct clusters:** may reflect different service tiers, regions, or releases.
- **Outliers:** a service standing apart from the group; inspect data quality before declaring an incident.

These patterns **only describe the plotted points**. They do not prove X causes Y. Traffic and latency may shift together due to a deploy, cold starts, cache changes, slow downstreams, or altered traffic mix.

### 9.2. Why is p95 hard to compare across different services?

- One service executes complex DB queries while another serves cached reads; the same 300 ms p95 has completely different operational meaning.
- Service A's request rate might count **incoming HTTP requests**, while Service B counts **RPC attempts** or retries; populations differ.
- Histograms with different bucket boundaries vary in p95 estimation accuracy.
- A service with only a few requests in the window has an unstable p95.
- Sampling or missing instrumentation can make Y unrepresentative of all requests.

To improve reliability, group comparable services, display **sample count**, and align metrics/labels/query windows. XY chart is best for **spotting candidates to investigate**, not grading every service type on one universal performance score.

### 9.3. A single correlation coefficient doesn't tell the whole story

With sufficient data and a clear statistical goal, you can compute **Pearson r** (linear relationship) or **Spearman rho** (monotonic rank relationship) outside Grafana or via a supporting source/transform. Keep in mind:

- A handful of outliers can dominate Pearson r.
- A U-shaped relationship can yield `r ≈ 0` despite strong non-linear dependence.
- Mixing distinct service groups or environments can induce spurious trends.
- **Correlation never proves causation**, even when coefficients are high.

In this lesson, the primary goal is **reading clean data pairs and forming testable hypotheses**, not building causal or regression models.

## 10. Time-series data: avoid cross-matching timestamps

An advanced case is plotting **one service across multiple timestamps**, e.g., per-minute request rate and p95 latency. Suppose:

| Time (UTC) | Request rate (req/s) | p95 (ms) |
|---|---:|---:|
| 03:00 | 60 | 150 |
| 03:01 | 100 | 180 |
| 03:02 | 220 | 500 |
| 03:03 | 120 | 260 |

The points are `(60,150)`, `(100,180)`, `(220,500)`, `(120,260)`. To trace the **trajectory over time**, sort points by `Time` before connecting them, if XY chart supports connecting in data order as desired. Connecting in ascending X order destroys the chronological sequence.

### 10.1. Joining on time requires care

If two Prometheus queries use different **query steps** (A every 1m, B every 30s), exact timestamp joins drop or duplicate points. If two data frames have offset timestamps due to scrape/evaluation/ingest timing, “nearest value” joins can pair points minutes apart and distort conclusions.

Safe workflow:

1. Use the same data source or ensure **clocks and timezones** are normalized across sources.
2. Align **time range** and **query step/evaluation timestamps** when pairing point-by-point.
3. Use query-side aggregation or a transformation with explicit time-join behavior; verify how unmatched timestamps are handled.
4. State the **`rate`/p95 window**: are both 5m windows, or is one 30m?
5. Inspect aligned timestamps and values in Table view before plotting.

**Never join by row index** if one series has 60 samples and the other has 120. Nor should you blindly forward-fill without knowing whether reusing old numbers corrupts the relationship.

### 10.2. Resolution and observation sample count

Over `Last 7 days`, Grafana may widen the step to limit point count. XY chart can then miss brief p95 spikes. If results surprise you:

- Narrow the time range around the incident.
- Check `Min interval`, `Max data points`, query step, and `rate[5m]` window.
- Verify retention/downsampling or source cardinality limits.
- Compare against **Explore → Table / Time series** to distinguish missing points from genuinely absent events.

A cloud of **100 points** could be 100 services in one snapshot **or** one service across 100 timestamps. State which one in the title and description.

## 11. Practice: building an XY chart for load and latency

### 11.1. Lab prerequisites

Grafana with XY chart support and one of two source types:

- **SQL:** a `request_events` table with service, timestamp, and duration as in Section 5.
- **Prometheus:** request counters and classic latency histograms as in Section 6, with consistent `service`/`environment` labels.

Production access is unnecessary. Learners may use lab data or real connected SQL queries; **never pass off illustrative numbers as live measurements**. If only self-scraped Prometheus exists without application histograms, practice the preparation/mapping flow with an appropriate test source rather than claiming checkout p95 data.

### 11.2. Step 1 — Lock down the question and measurements

Write the definition:

~~~text
Question: Which service has high load and high p95 latency?
Population: HTTP services in environment=prod (or lab)
Time range: 2026-12-08T03:00:00Z -> 2026-12-08T03:30:00Z
Snapshot method (Prometheus): instant at end of range, rate/p95 [5m]
X: requests/second
Y: p95 latency milliseconds
Point identity: service (include cluster/namespace if names collide)
~~~

This is a **sample definition**, not a claim that your system had an incident at that timestamp. If using the SQL query from Section 5, change X to **request count in selected range** and do not label it `req/s`.

### 11.3. Step 2 — Check X and Y in Explore

Run Query A `sum by (service) (rate(...[5m]))` and Query B `histogram_quantile(...)` separately from Section 6.

Record: how many services each returns, any nulls/NaNs, whether `le` buckets exist, and whether `p95` is in seconds or ms. If `up`/scraping fails, fix connectivity/instrumentation before visualizing.

### 11.4. Step 3 — Prepare the X–Y Table

Use one SQL query or transformations on two instant Prometheus queries, then inspect **Table view**:

| Service | X req/s | Y p95 ms | Fresh data? |
|---|---:|---:|---|
| checkout | 185 | 420 | Yes |
| payments | 62 | 610 | Yes |
| catalog | 310 | 140 | Yes |

Illustrative numbers show the **expected result format**. Confirm no rows merged the wrong service, no duplicate field names, and no mismatched timestamps.

### 11.5. Step 4 — Select visualization and map fields

1. Create an **XY chart** on the lab dashboard.
2. Select the normalized data frame/table; set **X = requests_per_second**, **Y = p95_ms**.
3. Pick **Points** instead of connecting **Lines**, as each point is an independent service.
4. Set X label `Traffic (requests/sec, 5m)`; Y label `p95 latency (ms, 5m)`.
5. Start with **Linear** on both axes; only test Log when values span orders of magnitude without problematic ≤0 values.
6. Add color/legend/tooltip to identify services if supported, without overcrowding fields.
7. Title `Service load vs p95 latency — snapshot`, documenting time range, backend, and assumptions in Description.
8. Save the dashboard.

### 11.6. Step 5 — Zoom, check outliers, and drill down

Inspect the `payments` point in the **low X, high Y** quadrant from our example data. Do not jump to conclusions:

1. Check the service's **request count** and data freshness.
2. Open **Explore → Prometheus** to inspect p95, requests/s, and error rate over time for that service.
3. Open **Explore → Loki** and search logs in the same UTC range, e.g.:

   ~~~logql
   {service_name="payments"} |= "timeout"
   ~~~

4. If logs contain `trace_id` and Tempo ingested it, open the trace to read spans and slow dependencies; otherwise use TraceQL/search if supported by the backend.
5. Document **evidence-backed hypotheses** (e.g., downstream timeouts coinciding with p95 rise) and what lacks sufficient evidence to confirm.

Seeing no logs or traces does not prove the service is normal: logging level, sampling, retention, wrong labels, missing permissions, or lack of tracing instrumentation could explain it.

## 12. XY chart and observability signal links

An XY chart only provides a **visual relationship between aggregated metrics**. To answer “why is this point sitting there?”, trace backward:

~~~mermaid
flowchart TD
    A[XY chart: a service<br/>low load, high p95] --> B[Check join keys, units,<br/>time range, and sample count]
    B --> C[Explore Prometheus:<br/>p95, RPS, 5xx over time]
    C --> D[Explore Loki:<br/>ERROR / timeout logs]
    D --> E{Valid trace_id?}
    E -->|Yes| F[Tempo: look up trace ID]
    E -->|No| G[Search traces by service/time<br/>if Tempo supports]
    G --> F
    F --> H[Cross-check spans, dependencies,<br/>propose testable cause]
~~~

**Data links**, **derived fields**, **correlations**, **exemplars**, and dashboard-to-Explore links assist context handoff, yet depend on trace context in telemetry, accurate data source UIDs, and query permissions. **XY chart does not create traces**, alter permissions, or guarantee every outlier has a representative log/trace.

**Example hypothesis:** when X rises and Y rises together, you might suspect CPU, queue, or connection saturation. To verify, inspect CPU/queue metrics, timeout logs, and span timings for that period. p95 might also have climbed due to a code deployment occurring alongside traffic growth—a confounding factor to rule out.

## 13. Limits, data quality, and performance

### 13.1. Cardinality and point overload

Grouping by `pod`, `route`, or `user_id` without bounds can return thousands to millions of points. Overly dense points overlap, strain rendering, and fail to highlight which entity needs investigation.

Mitigations depending on goal:

- Group by service/namespace to reduce points in system-wide analysis.
- Filter environment, tenant, and cluster **directly in the backend query**.
- Use top N deliberately; state in the title if the chart shows only **Top 50**.
- For dense distributions, consider **Heatmap/Histogram** or compute density externally rather than using an unreadable scatter plot.
- Never drop small services when hunting for **low-traffic, slow services**: filtering by traffic would erase the exact outliers you need to find.

### 13.2. Sampling, missingness, and bias

Traces typically use **sampling**; logs can be filtered, dropped, or rate-limited; metrics can lose samples on scrape failures. If X covers **all requests** while Y covers **only sampled trace requests**, the two quantities reflect different populations.

Document whether Y comes from classic histograms or sampled trace durations. If using durations from logs/traces, account for sampling rate and missingness reasons. Never present a correlation as system-wide when the observed sample is biased.

### 13.3. Cost of joins and transformations

Joining thousands of series across multiple labels can blow up cardinality or cause many-to-many rows. Prefer:

1. **Pre-aggregating** at the source so each key has one row/series.
2. Filtering environment, service, and time range at the backend before fetching.
3. Using transformations only to join small frames with clean keys.
4. Checking row counts **before/after joins** and counting null values.
5. Avoiding aggressive auto-refresh on expensive histogram quantiles and joins.

If Prometheus queries are too expensive, consider governed recording rules to pre-compute common metrics, subject to separate rule-authoring permissions and deployment workflows.

### 13.4. Permissions and sharing

A production XY chart dashboard does not guarantee every Viewer can query all data sources. Check data source RBAC, backend tenant isolation, and folder/dashboard permissions. Dashboard variables or hidden fields are **not security boundaries**. Never embed tokens, sensitive trace IDs, or secret-bearing URLs in tooltips or data links.

## 14. Troubleshooting a broken or empty XY chart

| Symptom | Likely cause | How to check |
|---|---|---|
| XY chart shows no points despite A/B returning data | Two results not paired as X–Y in same frame/series mapping | Check Table view after transformations; verify X/Y mapping |
| Point cloud sits in unexpected positions | Joined by row position instead of `service` key | Check Join by field and verify against Explore |
| One service shows multiple points despite needing a snapshot | Range query or ungrouped labels | Use Instant / aggregate to one row per service |
| Service repeats rows after join | Non-unique service key; distinct pods/namespaces | Expand key or aggregate prior to joining |
| Y is 1,000x larger than expected | Seconds vs. milliseconds confused | Check `_seconds` metric; multiply by 1000 if needed and set Unit |
| X is 1,200 yet labeled `1,200 req/s` | SQL returns total count over range, not rate | Relabel as `requests in selected range` or compute rate |
| Many points vanish when enabling Log axis | X/Y values ≤0 or null are invalid for log scale | Check raw data, log-scale handling, and axis config |
| XY chart shows strong correlation across just 5 services | Sample too small or biased by Top N | Check sample count, query limits, and grouping |
| Missing low-traffic high-latency service | Query used `topk` on traffic prior to plotting | Remove/adjust `topk`; analyze the intended full population |
| Tooltip cannot identify which service a point belongs to | Key field remained only in label lost after transformation | Retain `service` field, mapping/legend, or companion Table |
| XY mixes production and staging points | Query/filter/join omitted environment or tenant | Verify scope and complete join keys |
| Excessive overlapping points | Services have close X/Y or rounded too early | Keep raw precision, use tooltips/point size, or group |
| Chart shifts shape when changing time range | Sample count, query step, window, or aggregation changed | Compare queries, UTC time range, step, and units |
| Point has Y = 0 despite missing latency in source query | Null filled as 0 after join/transform | Keep missing/drop incomplete points, investigate missing data |
| Queries work for author, fail for Viewer | Missing data source/backend permissions or wrong tenant URL | Check RBAC, UID, credentials, and tenant |

### 14.1. Inspection order using Inspect / Query Inspector

1. Read the visualization's **X/Y field mapping**.
2. Open **Table view** after transformations; count rows and verify each `(service, X, Y)` tuple.
3. Open **Query inspector / Inspect** (per version): expression, request start/end, response fields, series count, execution duration.
4. Compare one service's X/Y against **Explore** at the same timestamp and window.
5. Verify **units, axis scales, min/max**, log settings, and truncated domains.
6. Temporarily disable unnecessary transformations in **lab** to isolate which step duplicates or shifts data.
7. Only then refine colors, tooltips, or layout.

Never share Inspector screenshots/queries containing internal URLs, credentials, or sensitive labels outside authorized channels. An incident write-up with sanitized queries and UTC timestamps beats a unitless scatter screenshot.

## 15. Practice exercises

### Exercise A — Choosing a visualization

Given four goals: (1) see how p95 changes hourly; (2) see whether high-traffic services have high p95; (3) inspect latency distributions across `0–100 ms`, `100–500 ms`, and `>500 ms`; (4) track pod status over time.

**Hints:** (1) Time series, (2) XY chart, (3) Histogram/Heatmap depending on whether time dimension is needed, (4) State timeline/Status history.

### Exercise B — Pairing the right numbers

Query A returns:

~~~text
checkout: 150 req/s
catalog:  300 req/s
payments: 75 req/s
~~~

Query B returns in a different order:

~~~text
payments: 680 ms
checkout:  360 ms
catalog:   120 ms
~~~

**Question:** write the `(X,Y)` coordinates for each service. Why must you not join by row position?

**Answer:** `checkout (150,360)`; `catalog (300,120)`; `payments (75,680)`. The two queries have different row orders; joining by position assigns values to the **wrong service**.

### Exercise C — Reading an outlier without jumping to causal conclusions

In one snapshot, a service sits at `X = 20 req/s` and `Y = 1,800 ms`, while most services stay below `300 ms` p95. List at least four checks to perform before concluding it is CPU-overloaded.

**Hints:** verify sample count, histogram buckets, and s/ms units; time range and scrape health; CPU/queue metrics; timeout logs; Tempo trace spans; distinguish traffic mix from slow downstreams.

### Exercise D — Do two queries share the same meaning?

Query X is `rate(http_requests_total[5m])`, Query Y is p95 based on `rate(histogram_bucket[30m])`, both evaluated at 03:15 UTC.

**Question:** are these two queries necessarily wrong? What must be documented and verified?

**Hints:** not necessarily wrong if comparing differing intervals intentionally, but never label both “last 5 minutes.” If the goal is a relationship **within the same 5-minute window**, change Y to `[5m]`. Document windows on both X/Y and verify data freshness.

### Exercise E — Units and axes

A chart labels `X = requests/sec` while SQL returns `COUNT(*)` over 30 minutes; Y says `milliseconds` while PromQL returns classic histogram output in **seconds**.

**Task:** identify the two bugs and how to fix them.

**Hints:** change X label to **requests/30 minutes** or divide request count by interval length in seconds. Change Y label to `seconds`, or multiply the seconds p95 query by 1000 and keep `milliseconds`.

### Exercise F — Why is a service missing?

A dashboard applies `topk(10, request_rate)` before joining with latency; the `payments` service has low req/s yet very high p95 and falls outside the top 10 by traffic.

**Question:** can we conclude payments has no high latency?

**Hints:** no. That service was **dropped inside Query X**. Remove `topk` or pick a population suited to outlier detection; check services missing X/Y after joins.

### Exercise G — Time-varying points

An XY chart plots **one service per minute**, yet Query A has a 1-minute step and Query B has a 30-second step. If joining by timestamp matches only a subset of points, what should you do?

**Hints:** align time range, query evaluation/step, and window scope; verify time joins in Table view without joining by row index or silently filling stale numbers.

### Lesson completion checklist

- [ ] Can explain why XY chart fits “X–Y relationship” questions better than Time series.
- [ ] Every point has an identity, numeric X/Y coordinates, matching population, and proper time/window.
- [ ] Can return two numeric fields via one SQL query or join two Prometheus results on `service`.
- [ ] Chooses Points over Lines when points have no natural sequence.
- [ ] Labels axis units accurately without confusing request counts with requests/sec or seconds with milliseconds.
- [ ] Understands effects of linear/log scales, min/max, point sizes, and outliers.
- [ ] Distinguishes missing data from 0 and checks sample counts before trusting p95.
- [ ] Never claims causation from a scatter plot alone.
- [ ] Can open Explore and verify a point with appropriate metrics, logs, or traces.

## 16. Official references

- [Grafana — XY chart visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/xy-chart/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Prometheus — PromQL functions (rate, histogram_quantile)](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).

**Takeaway:** a useful XY chart is more than pretty dots. Every point must be **a pair of values from the same entity and measurement context**, both axes must have **explicit units and calculation windows**, joins must use **exact keys**, and selected points must represent the investigative question. Use XY chart to **spot relationships and outliers**, then verify the underlying story with Time series, Explore, Loki, and Tempo—without equating correlation with causation.
