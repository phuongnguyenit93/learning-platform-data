# Choosing Horizontal or Vertical Bars Based on Group Count and Label Length

## Lesson Objectives

A Grafana dashboard needs to answer: “Over the past 15 minutes, **which endpoint produced the most HTTP 5xx errors**?”. If there are only four endpoints with short names like `/login` or `/health`, a **vertical** bar chart is readable and space-efficient. Yet when the list grows to 15 endpoints including `/api/v2/orders/{orderId}/confirm-payment`, labels along the bottom collide, truncate, or require awkward rotation. With the exact same dataset, switching to **horizontal** bars places category names beside each bar and makes rank comparison much faster.

This is the challenge of choosing **bar chart orientation** (*horizontal versus vertical bar chart*) based on **group count** and **label length**. It is not merely aesthetic: it determines whether on-call engineers can read service, route, pod, region, or error-type names accurately.

This lesson belongs to the **Tables and Lists** chapter in the Grafana dashboard design module for querying and visualizing metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use **Bar chart**, and where appropriate **Table**, **Explore**, **transformations**, **variables**, and links to logs/traces for incident investigation.

After this lesson, you can:

1. Distinguish **vertical bar charts** (categories on X axis), **horizontal bar charts** (categories on Y axis), and how both differ from **Time series** and **Bar gauge**.
2. Choose orientation based on **group count, label length, comparison goal, panel dimensions**, and stability when dashboard filters change.
3. Prepare a "**one row per group**" table dataset with clear category labels and one or more semantically consistent numeric values.
4. Aggregate and sort data using **SQL, PromQL, or LogQL**, setting **Top N** intentionally without distorting conclusions by dropping small groups.
5. Configure Bar chart in Grafana: **Orientation, category/value fields, sorting, width, show values, units, thresholds, tooltip** according to version capabilities.
6. Recognize when to use **Table, Bar gauge, Time series, pagination, or drill-down** instead of cramming dozens of bars into one panel.

> **Core principle:** Category labels must be **read accurately** before users conclude which bar is largest. Orientation is a layout choice for data; it does not alter formulas, units, or measurement reliability.

---

## 1. Categorical Data Differs from Time-Series Data

Suppose `checkout-api` has a 15-minute HTTP 5xx summary table:

| Route (group) | HTTP 5xx (requests) |
| --- | ---: |
| `/health` | 2 |
| `/login` | 18 |
| `/checkout` | 46 |
| `/payment` | 70 |

This table has a **category dimension** (`route`) and a **numeric measure** (`error_requests`). Each row describes a group; bars compare **magnitude across groups**.

If the data instead looks like:

| Timestamp | HTTP 5xx/s |
| --- | ---: |
| 10:00 | 0.2 |
| 10:01 | 0.5 |
| 10:02 | 1.7 |
| 10:03 | 0.4 |

then the question is **how errors evolve over time**. Normally use **Time series** (lines or time bars) rather than turning every timestamp into a discrete category.

### Three Structures to Recognize

| Structure | Category / time axis | Value axis | Primary question |
| --- | --- | --- | --- |
| **Vertical Bar chart** | Categories laid horizontally (X axis) | Measurement on Y axis | How do a few short-named groups differ? |
| **Horizontal Bar chart** | Categories laid vertically (Y axis) | Measurement on X axis | Which group leads when there are many long labels? |
| **Time series bar style** | Continuous time on X axis | Measurement on Y axis | How do intervals change over time? |

**Do not confuse bar orientation with data type.** Flipping Bar chart from Vertical to Horizontal only swaps axis placement; counting requests by route remains the exact same count.

### Visualizing One Dataset in Both Orientations

Vertical bars (short names, four groups):

```text
HTTP 5xx (requests)
70 |                   █
60 |                   █
50 |                   █
40 |           █       █
30 |           █       █
20 |           █       █
10 |    █      █       █
 0 +---------------------------
     health login  checkout payment
```

Horizontal bars (names can be much longer):

```text
HTTP 5xx (requests)
  /payment   | ███████████████████████ 70
  /checkout  | ███████████████         46
  /login     | ██████                  18
  /health    | █                        2
```

Both diagrams illustrate layout only, not exact pixel-scaled Grafana charts. With horizontal bars, **long names gain horizontal reading room** because each category sits on its own line.

---

## 2. Criteria for Choosing Horizontal vs. Vertical

### 2.1. When to Choose Vertical Bars?

**Vertical** is usually convenient when:

- There are **few groups**, e.g., 3–6 groups (a guideline, not a Grafana limit).
- Labels are **short, familiar, and stable**: `prod`, `staging`, `dev`; `2xx`, `4xx`, `5xx`; `us`, `eu`, `apac`.
- You want to compare **groups with a natural sequence**: ordered pipeline stages, `P0–P3` severities, months/quarters when using a category chart.
- The panel has **ample width** and modest height; vertical bars scan easily left to right.
- Multiple series with the **same unit** sit side by side across a small number of groups.

Example: error rates across three environments normalized under the same formula.

### 2.2. When to Choose Horizontal Bars?

**Horizontal** is usually convenient when:

- There are **more than a few groups**, such as 8–15 services/routes (a starting point to test against panel size).
- Group names are **long**, containing paths or resource names: `payments-service-europe-production`.
- You want a **Top N leaderboard**: endpoints causing the most errors, regions with highest queue depth, jobs consuming the most CPU.
- Categories should be **sorted descending by value** so ranking reads clearly.
- Panel height can grow so each bar gets **its own name line**.
- You want to avoid rotating, overlapping, or truncating labels into unrecognizability.

Example: Top 10 routes by HTTP 5xx requests/s over 5 minutes.

### 2.3. When Should You Use Neither?

With **dozens to hundreds of groups**, orientation is no longer the main issue: **information density is too high**.

If you need to inspect 80 pods along with status, error rate, owner, node, and timestamp, a **Table** with sorting/filtering and data links fits better. If you only need the "top 10 pods", filter Top 10 and use horizontal bars. If groups track **continuous time**, consider Time series. If comparing a small set of independent metrics, Bar gauge or Stat may fit depending on the question.

### Quick Selection Matrix

| Group count | Label length | Starting choice | What to verify |
| --- | --- | --- | --- |
| 2–5 | Short (e.g., `P0`, `P1`) | **Vertical** | Can each column be identified immediately? |
| 2–5 | Long (`production-eu-west-1`) | **Horizontal**, or vertical if rotated labels stay clear | Do not truncate environment names |
| 6–12 | Short | Vertical **or** horizontal depending on width | Do labels collide and remain wide enough? |
| 6–12 | Long | **Horizontal** | Is panel height enough for every row? |
| 13–20 | Long or frequently changing | **Horizontal + Top N** or Table | Are important groups lost by Top N cutoff? |
| Over 20–30 | Any | **Table, grouping, drill-down**; use bars for a subset | Readability, performance, and query cost |

These counts are **empirical design rules**, not hard technical limits in Grafana. A 1,920px dashboard display and a 1,280px laptop screen hold different amounts of detail. Always test at the viewport size your users actually use.

---

## 3. What Problems Do Long Group Names Cause in Vertical Bars?

Suppose your routes include:

- `/api/v2/orders/{orderId}/confirm-payment`
- `/api/v2/customers/{customerId}/saved-methods`
- `/api/v2/checkout/validate-discount-code`
- `/api/v2/inventory/reserve-order-items`

In vertical bars, labels sit beneath each column. When panel width is tight:

1. **Overlapping labels:** names collide, making it hard to match bars to routes.
2. **Truncated labels:** only `/api/v2/ord...` survives while multiple routes share that prefix.
3. **Rotated labels:** avoids overlap but forces vertical/diagonal reading, slowing lookup.
4. **Lost plot space:** too much height goes to the X axis, shrinking the numeric bar area.
5. **Misidentification:** readers confuse `/orders/.../submit` with `/orders/.../confirm` or confuse environments.

Switching to **horizontal bars** places names along the left edge and bar length along the X axis. Names are much easier to read, though extremely long strings still need **intentional shortening, tooltips, or drill-down**.

### Shortening Names: Right vs. Wrong

| Original label | Shortened label | Assessment |
| --- | --- | --- |
| `/api/v2/orders/{orderId}/confirm-payment` | `orders/confirm-payment` | Reasonable if unique among other labels |
| `/api/v2/orders/{orderId}/cancel-payment` | `orders/cancel-payment` | Preserves distinguishing part |
| `/api/v2/orders/{orderId}/confirm-payment` | `orders/...` | **Dangerous** if multiple routes collapse to `orders/...` |
| `payments-prod-eu-west-1` | `payments · eu-west-1` | Good if environment is already explicit on dashboard |
| `payments-prod-eu-west-1` | `payments` | **Confusing** across multiple regions/environments |

**Never let arbitrary display labels replace real group identity.** If shortening labels, preserve the real identifier in underlying data, tooltips, data links, or drill-downs. When tracking routes for request investigation, keep normalized **route templates**, never raw paths containing order IDs or personal data.

---

## 4. Preparing Data for Grafana Bar Chart

A **categorical Bar chart** needs a **group-identifying field** and **at least one numeric value field**. The clearest preparation shape is a table:

| service | error_requests | success_requests |
| --- | ---: | ---: |
| checkout-api | 140 | 8,600 |
| payment-api | 260 | 3,900 |
| catalog-api | 15 | 12,400 |
| identity-api | 40 | 9,300 |

Selecting `service` as the category and `error_requests` as the numeric field lets Grafana draw one bar per service.

### 4.1. "One Group per Row" Tabular Data

**Advantages:**

- Easy to identify category and value fields.
- Easy to apply sorting, compute Top N, and spot missing groups.
- Easy to inspect raw data in **Inspect → Data**.
- Easy to add metadata columns for Tables or links without being forced to plot every column.

**Note:** Depending on version/plugin, Bar chart works best with **a single data frame** containing the label field and numeric fields. If multiple queries emit separate frames, apply **transformations/join/grouping** intentionally to build a table shape before plotting. Do not expect Grafana to auto-join frames just because columns share a name.

### 4.2. Long Format vs. Wide Format Data

**Long format:**

| service | status_class | requests |
| --- | --- | ---: |
| checkout-api | 2xx | 8,600 |
| checkout-api | 5xx | 140 |
| payment-api | 2xx | 3,900 |
| payment-api | 5xx | 260 |

**Wide format:**

| service | requests_2xx | requests_5xx |
| --- | ---: | ---: |
| checkout-api | 8,600 | 140 |
| payment-api | 3,900 | 260 |

Wide format is convenient when you want **two numeric fields (2xx, 5xx)** per category, though watch ordering, legends, and scale contrast. Long format fits two-dimensional analysis; it may need a pivot/grouping transformation (depending on Grafana version) to yield the shape Bar chart expects.

**Do not combine two numeric fields if they have different units.** For instance, `request_rate` (requests/s) and `p95_latency` (ms) should not become side-by-side bars sharing a single value axis.

### 4.3. Clarify What Each Bar Means

Every bar should clearly answer:

- **What is the quantity?** Error count, error rate, p95 latency, queue depth?
- **What is the unit?** Requests, requests/s, %, seconds, bytes?
- **What is the scope?** Over 15 minutes, per region, which environment?
- **Which field defines the group?** `route`, `service`, `pod`, or `error_code`?
- **Is the value a current snapshot or window summary?** Instant, 5m rate, 15m increase, 1h max?

A label like **"Top endpoints"** lacks definition. Better: **"Top 10 routes by HTTP 5xx requests/s — prod, 5m window"**.

---

## 5. Building Vertical Bars in Grafana

Simple example: compare four HTTP response classes by request count over 15 minutes:

| status_class | requests |
| --- | ---: |
| 2xx | 28,000 |
| 3xx | 1,100 |
| 4xx | 2,400 |
| 5xx | 210 |

Because there are four short labels, **vertical bars** are a logical starting point.

### Workflow

1. Open the dashboard and click **Add visualization** or **Edit panel**.
2. Select a data source capable of returning **category + numeric value**.
3. Use a query grouped by `status_class`; if the data source returns time series, consider **Instant query** or a transformation reducing across the window.
4. Select the **Bar chart** visualization.
5. In Bar chart options, choose **Orientation → Vertical** (or version equivalent).
6. Verify the category field is `status_class` and numeric field is `requests`. Depending on version, Grafana may auto-pick the category field or let you set **X Axis field**.
7. Set **Unit** to requests/count; display values on bars if they do not clutter the view.
8. Verify the axis starts at **0** for non-negative counts, and confirm title and tooltip show accurate numbers.
9. Preview the panel at real size; if labels collide or bars crowd, adjust layout or switch to horizontal.

For **Bar chart**, exact control names and locations vary by version—such as **Orientation**, **Bar width**, **Group width**, **Show values**, **Stacking**, **Tooltip mode**, **Legend**. Inspect the preview and data frames rather than memorizing one menu position.

### Why Not Stack Automatically?

If each group has only one number, stacking does nothing meaningful. If each group has 2xx/4xx/5xx, stacked bars show total requests and breakdown; yet a tiny 5xx segment can disappear visually against huge 2xx traffic. When asking **"which group has the most errors?"**, a dedicated bar for `requests_5xx` is far clearer than a sliver inside 30,000 requests.

---

## 6. Building Horizontal Bars: Ranking Routes with Long Names

Suppose operational/telemetry data shows:

| route | error_requests |
| --- | ---: |
| `/api/v2/orders/confirm-payment` | 420 |
| `/api/v2/customers/saved-methods` | 195 |
| `/api/v2/checkout/validate-discount-code` | 160 |
| `/api/v2/inventory/reserve-order-items` | 88 |
| `/api/v2/session/refresh` | 32 |
| `/health` | 3 |

Plotted vertically in a half-screen panel, route names collide. **Horizontal bars** work smoothly:

1. Select **Bar chart → Orientation: Horizontal**.
2. Set **category field** to `route`, **numeric field** to `error_requests`.
3. Sort **descending by error value**, verifying displayed top-to-bottom bar order on screen (in some layouts, top-to-bottom rendering may invert record order).
4. Increase panel height so every label and bar has breathing room.
5. Set unit to count/requests and show values if labels do not overlap.
6. If names are still too long, use normalized/shortened **unique** labels paired with tooltips or links to expose full identifiers.
7. For many groups, enforce **Top N** and give users a Table to inspect the complete list.

### Why Sorting Matters

If groups appear alphabetically, on-call responders must scan every bar to find the top contributor. For "Top routes" questions, **sorting descending by error count** makes impact obvious immediately.

Some categories carry **semantic order**: severities `P0, P1, P2, P3`, or workflow stages `created → validated → paid → shipped`. In those cases, **preserving natural order** rather than sorting by magnitude makes the flow clearer. There is no rule forcing descending sorts on every chart.

### Do Not Confuse Top N with Total Data

If a panel displays only Top 10, that represents **the 10 standout groups by that criterion**, not 100% of traffic. Put "Top 10" in the title and explain filter criteria.

If adding an **Other** group, compute the remainder accurately using the **exact same time range, filters, and unit** as Top N; avoid double-counting or computing "Other" via a mismatched formula.

---

## 7. SQL Example: Turning Event Tables into Categories

Suppose a PostgreSQL reporting database has `incident_events`:

| Column | Meaning |
| --- | --- |
| `occurred_at` | Event timestamp |
| `service` | Service name |
| `route_template` | Normalized route without request IDs |
| `severity` | `info`, `warning`, `error` |
| `environment` | Environment |

Question: **Top 10 routes with the most error events in the dashboard time range, in production**.

```sql
SELECT
  route_template AS route,
  COUNT(*) AS error_events
FROM incident_events
WHERE $__timeFilter(occurred_at)
  AND environment = 'prod'
  AND severity = 'error'
GROUP BY route_template
ORDER BY error_events DESC, route_template ASC
LIMIT 10;
```

The result has two columns—**route (text)** and **error_events (number)**—ready for Bar chart. Pick **Horizontal** because route names are long.

### Reading Results Accurately

- `COUNT(*)` counts **matching event records**, not automatically failing requests: one request can emit multiple events.
- `$__timeFilter(occurred_at)` binds to Grafana's time picker.
- `ORDER BY error_events DESC` orders higher counts first; inspect actual panel order on render.
- `LIMIT 10` caps group count while **dropping the remainder** from the chart.
- Query uses **PostgreSQL** syntax; `LIMIT` and macros differ across DBMSs and SQL plugins.

If SQL runs directly against a transactional DB, consider query load, indexes on `occurred_at` and `environment`, read replicas/reporting tables, refresh intervals, and **read-only** credentials.

### Adding Per-Group Percentages

To ask "which route has the highest **error request rate**?", counting error events alone is insufficient. You need the **denominator** of total requests for the same route and time range. A route with 10 errors out of 10 requests (100%) cannot be compared to 100 errors out of 100,000 requests (0.1%) solely by raw error count.

Choose the right metric:

- **Error count** to prioritize groups generating high incident volume.
- **Error rate** to assess per-route quality alongside traffic denominators.
- **Error-budget burn / business impact** when evaluating against SLOs.

Avoid ranking tiny-traffic routes at the top by ratio without showing request counts and minimum sample thresholds.

---

## 8. Prometheus Example: Grouping by Route and Taking Top N

Suppose the system exposes counter `http_requests_total` with labels `job`, `route`, `status`. To rank **Top 10 routes by HTTP 5xx requests/s over a trailing 5-minute window**:

```promql
topk(
  10,
  sum by (route) (
    rate(
      http_requests_total{
        job="checkout-api",
        status=~"5.."
      }[5m]
    )
  )
)
```

- `rate(counter[5m])` returns **requests/second**.
- `sum by (route)` aggregates across instances/5xx statuses per route, **assuming** labels align with the goal.
- `topk(10, ...)` selects routes with the largest values at the **evaluation timestamp**.
- `route` should be a normalized route template (e.g., `/orders/{id}`), **not** full URLs with random IDs; otherwise cardinality explodes and the chart becomes useless.

### Choosing Query Mode for a Leaderboard

For a **current** categorical ranking Bar chart, it is usually simplest to:

1. Select the **Prometheus data source**.
2. Choose **Instant query** at the dashboard's evaluation timestamp if supported by the query editor.
3. Choose **Format: Table** or apply an appropriate transformation to expose **route** and **Value** fields.
4. Open **Inspect → Data** to verify results genuinely have **one route label and one numeric value per group**.
5. Select **Bar chart**, Orientation **Horizontal**.
6. If the data source returns multiple frames instead of one category/value table, use **Labels to fields, Series to rows, Reduce, Organize fields**, or version-appropriate transforms; do not assume every plugin returns identical table shapes.
7. Sort descending by Value in query/transformation and verify rendering.
8. Set Unit to **requests/s**, not requests.

**Note on `topk`:** in range queries, which groups enter Top 10 can shift across timestamps. When wanting a point-in-time leaderboard, **Instant** is simpler. When wanting per-route trends, use **Time series** and control series cardinality rather than drawing categorical bars per timestamp.

### Variant: Total 5xx Requests in 15 Minutes

```promql
topk(
  10,
  sum by (route) (
    increase(
      http_requests_total{
        job="checkout-api",
        status=~"5.."
      }[15m]
    )
  )
)
```

The unit is now **requests gained over 15 minutes** (estimated via Prometheus extrapolation and counter reset handling), no longer requests/s. Title this panel **"Top 10 routes — HTTP 5xx over trailing 15m"**; do not carry over the **requests/s** label from the earlier example.

A bar showing `42.7` from `increase` is normal under estimation semantics, even though requests are integers in the real world. If business reporting demands exact integer counts, pick an appropriate counting method.

---

## 9. Loki Example: Error Categories from Logs

Loki can turn logs into **metric queries** over time. Suppose logs carry indexed labels `service` and `environment="prod"`.

Question: **Which service emitted the most log lines containing "timeout" in 15 minutes?**

```logql
topk(
  10,
  sum by (service) (
    count_over_time(
      {environment="prod"} |= "timeout" [15m]
    )
  )
)
```

When Grafana/Loki evaluates in **Instant** mode, results can feed a ranking table:

| service | timeout_logs |
| --- | ---: |
| payment-api | 240 |
| checkout-api | 155 |
| identity-api | 28 |
| catalog-api | 6 |

Long service labels → favor **horizontal bars**. With just four short names → vertical bars can also work well.

**Do not equate**:

- `count_over_time`: **log line** count in window.
- `rate(log stream...)`: log lines/s rate when queried appropriately.
- `http_requests_total`: HTTP request counter, not log counts.
- `traces`: spans/trace IDs, not log line counts.

Loki data can have gaps from sampling, dropped logs, wrong labels, ingestion delay, or retention. Absence from Top 10 does not prove a service has zero errors: it may rank 11th, lack ingested logs, or miss the selector.

### When the Source Is Tempo

A **TraceQL** trace query returns traces/spans, **not automatically a one-row-per-service numeric table for bar plotting**. To rank error requests or span latency by service, you need trace-derived metrics (span metrics, metrics-generator, or equivalent OTel pipeline) stored in a metrics backend like Prometheus/Mimir, or processed through an analytical source.

Once a bar highlights a suspicious service, **drill down to Explore/Tempo** via trace IDs or targeted queries if correlation IDs and links are configured. Bar chart does not find root causes on its own.

---

## 10. Groups Growing Over Time: Designing Without Breaking Layout

A dashboard may have 5 routes in staging yet 50 routes in production. Hardcoding the assumption of "always 5 groups" can break production readability.

### Data-Driven Orientation Workflow

1. **Count groups after filtering:** e.g., `service=checkout-api`, `environment=prod`, 15m window.
2. **Check label lengths and patterns:** uniformly short labels or long paths/random suffixes?
3. **Clarify the question:** compare all groups, see Top N, or preserve business sequence?
4. **Pick orientation:** few and short → vertical; many or long → horizontal.
5. **Check panel space:** how tall/wide is the panel, and do responders view on desktops or laptops?
6. **Apply Top N or Table:** whenever group count outgrows readability.
7. **Test worst-case data** you know about, not just tidy development fixtures.
8. **Re-test** when variables/time ranges change group counts significantly.

### Version-Independent Practical Check

Instead of a rigid cutoff like "7+ groups always require horizontal bars", ask:

- Is every **label** legible without guessing?
- Is every **bar** visually distinct from its neighbor?
- Can readers spot **the largest group within seconds**?
- When the panel shrinks to half width, does the layout still hold up?

If any answer is no, switch orientation or switch visualization type.

### Why Top N Is Not a Silver Bullet

Top N is a **data selection**, not merely layout. It hides groups below the cutoff:

- To investigate **the single most frequent offender**, Top 10 may suffice.
- To audit **every failing service**, Top 10 can omit critical ones.
- With **large group counts**, offer a full Table, search/filters, or a controlled variable for N.
- If many groups are cut, consider an **Other** bucket with a consistent formula while keeping drill-down intact.

Never title a Top 10 chart "Total errors by all routes" when it omits the rest of the routes.

---

## 11. Sorting, Labels, and Values: Three Pillars of Trustworthy Charts

### 11.1. Sorting Clarifies Intent

For **rankings**, sort **descending by value**. Even if the query uses `ORDER BY` or `topk`, check whether **Bar chart preserves that order**, because transformations or orientation can flip display ordering.

For **workflows/taxonomies**, keep logical order:

| Category | Order to preserve |
| --- | --- |
| HTTP status class | 2xx → 3xx → 4xx → 5xx |
| Severity | P0 → P1 → P2 → P3 |
| Environment | dev → staging → prod, when lifecycle-oriented |
| Checkout steps | cart → validation → payment → confirmation |

For unranked service names, sort by value or alphabetically depending on the question. **Never let random database return order** dictate the visual narrative.

### 11.2. Labels Must Not Create Duplicate Categories

Shortening both `/api/v1/orders/confirm` and `/api/v2/orders/confirm` to `orders/confirm` hides the API version. Options:

- Keep `v1`/`v2` when version is an investigation dimension.
- Shorten while keeping a distinct suffix.
- Show version in title/variable if every bar belongs to one version.
- Keep the **raw route** in the data frame and data link so clicks never lose identity.

If transformations produce duplicate category labels, the chart may render duplicate bars or merge unintended values. Verify **one group maps to one unambiguous key**.

### 11.3. Units, Decimals, and Baseline

Set **Unit** to match query values:

| Query | Value | Suggested unit/label |
| --- | --- | --- |
| SQL `count(*)` | Record count | count/events |
| `rate(http_requests_total[5m])` | requests/second | requests/s |
| `increase(http_requests_total[15m])` | requests gained in 15m | requests over 15m |
| `error_requests/total_requests` | Fraction 0–1 | Percent (0.0–1.0) |
| `100 * error_requests/total_requests` | Number 0–100 | Percent (0–100) |
| `histogram_quantile(...)` on seconds histogram | seconds | seconds, auto-formatted to ms |
| `process_resident_memory_bytes` | bytes | bytes (SI or IEC as appropriate) |

For **non-negative values**, starting the numeric axis at **0** supports truthful bar length/height comparisons. Truncating the baseline at 95 when comparing 96 and 100 exaggerates the gap. For signed deltas (positive/negative), the axis must span both sides of 0 to show direction.

**Unit formats existing numeric values**; do not assign `ms` to values returned in `seconds` expecting Grafana to convert the math automatically. Note that thresholds evaluate against **raw values after query/transformations**.

---

## 12. Multiple Numeric Fields per Category: Grouped or Stacked?

Suppose you compare 4xx and 5xx requests per service:

| service | requests_4xx | requests_5xx |
| --- | ---: | ---: |
| checkout-api | 160 | 90 |
| payment-api | 130 | 140 |
| catalog-api | 240 | 10 |

Sharing the same **requests** unit, you can pick:

1. **Grouped bars** (side by side): great for comparing 4xx vs. 5xx directly per service.
2. **Stacked bars** (stacked segments): great for seeing total 4xx+5xx and component shares.

Choose based on the question, not just because stacked bars take less width.

**Stacking risks:**

- Small 5xx segments disappear visually when 4xx is huge.
- When finding the service with the **most 5xx**, reading floating 5xx segments in stacked bars is harder than a 5xx-only bar chart.
- **Stacking is invalid** for fields with incompatible units like latency ms and error count.
- With multiple numeric fields, keep legends and color meanings consistent across dashboards.

In Grafana Bar chart, options such as **Stacking**, **Group width**, **Bar width**, and **Show values** tune density. Avoid widening groups until bars and labels collide. Test at the smallest expected panel size.

---

## 13. Bar Chart, Bar Gauge, Table, or Time Series?

These visualizations sound similar yet serve distinct purposes.

| Visualization | Strengths | When to prefer | When to avoid |
| --- | --- | --- | --- |
| **Bar chart** | One category with one or more numeric values; horizontal/vertical options | Comparing values across categories | Too many unreadable groups |
| **Bar gauge** | Compact value bars against min/max thresholds | Small lists of KPIs/gauges per field | Analyzing complex multi-field category tables |
| **Table** | Multi-column, sort/filter/links, exact numbers | Dozens–hundreds of groups needing metadata | Need instant bar-length ranking at a glance |
| **Time series** | Time axis, trends, timestamp correlation | When groups change over time and spikes matter | Point-in-time ranking with long category names |
| **Stat** | One prominent number for a KPI | Answering "what is the single headline value?" | Comparing 15 categories against one another |

**Bar gauge** can also support horizontal/vertical layouts depending on version, yet a **Bar chart with a category field** directly fits `"route | error_requests"` data when comparing groups. With huge group counts and rich metadata, **Table + data links** usually wins.

### Combining Bar Chart with Table

A practical dashboard often pairs:

- **Top 10 horizontal Bar chart** to scan high-error routes fast.
- Full **Table** below with `route`, `errors`, `requests`, `error_ratio`, `owner`.
- Detailed **Time series** for a variable-selected route.
- **Loki/Tempo Explore links** to inspect error lines and traces.

This avoids cramming everything into one visualization.

---

## 14. Orientation, Thresholds, and Investigation Misinterpretations

A long bar does not automatically mean "bad":

- High `request_rate` can indicate healthy growth, or approaching capacity limits.
- High `error_count` can simply come from huge traffic; check `error_ratio` and impact.
- High `p95_latency` matters when evaluated against SLOs.
- High `queue_depth` is critical when backlog stops draining.

Panel **Thresholds** are visual aids, not **Grafana Alerting** rules. If a chart paints a bar red at 5% error rate, verify where that threshold came from, what calculation window it uses, and whether data is complete.

### Signed Axes (Positive / Negative)

When comparing **post-deploy latency delta**:

| service | delta_latency_ms |
| --- | ---: |
| checkout-api | +120 |
| payment-api | -35 |
| catalog-api | +5 |

Bars must show **both negative and positive sides** around 0. Setting Hard Min = 0 clips the `-35` bar, hiding the service that improved. Both horizontal and vertical Bar charts can plot signed values when data types and axis settings permit; check axis config and raw values.

### Long Labels Are Not the Only Reason to Choose Horizontal

Beyond label length, consider user workflow:

- When **reading a ranking**, horizontal is usually easier.
- When viewing **fixed-order status groups**, vertical can be clearer.
- When comparing **two numbers per category**, try grouped bars and check width.
- With **20 short names**, vertical is still too cramped; horizontal or Table is better.
- With **three very long names**, horizontal is still worth considering despite the small group count.

---

## 15. Troubleshooting Broken Charts

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Bar chart shows no bars | Query returns no numeric field or empty response | Open **Inspect → Data**, inspect category/value types |
| Labels show unexpected numbers or timestamps | Grafana picked the wrong category field | Check category/X Axis field and transformations |
| Multiple bars appear for the same service | Source lacks aggregation by service or labels not merged | Check `GROUP BY`/`sum by` and keys |
| Long names overlap | Vertical chosen with long labels in narrow panel | Switch to **Horizontal**, increase height, shorten carefully |
| Horizontal bars too crowded | Too many groups or panel too short | Top N, increase height, or switch to Table |
| Top 10 out of order | Data/transform order changed or orientation reversed display | Check panel sort and raw table order |
| Percentage shows 0.05% instead of 5% | Query returns 0.05 fraction while Unit is Percent 0–100 | Use Percent 0.0–1.0 or multiply by 100 in query |
| Requests/s labeled as requests | Used `rate` without matching unit | Set unit/range properly or switch to `increase` |
| Big bar yet small overall error count | Mismatched filters/scopes or Top N omissions | Compare time range, labels, numerator/denominator |
| Query returns multiple frames, chart plots wrong | Frames not pivoted/joined/reduced properly | Normalize into one category + numeric fields table |
| Bars vanish when switching environment | Group absent in source or query returns no data | Check variables, source/tenant, labels, retention |
| Group order shifts on refresh | Top N ranking changes as new data arrives | May be expected; use absolute time range to reproduce |

### Using Explore and Query Inspector to Verify

When suspecting a chart error:

1. Lock down **dashboard time range, environment, service, region**, and source.
2. Open **Query inspector** to check the interpolated query, request/response, errors, time range, and row/frame counts.
3. Open **Inspect → Data** to verify the raw **category/value** table holds accurate group names and measurements.
4. Compare **source ordering** against post-transformation display ordering.
5. Temporarily toggle Orientation Vertical ↔ Horizontal; if data stays identical while labels become readable, the issue is **layout**.
6. If raw data is empty, investigate query, ingestion, labels, and time range; changing bar orientation will not create samples.
7. Test on both laptops and on-call monitors if multiple teams use the dashboard.

**Do not treat tooltips as full evidence** if names are truncated or groups filtered out. Raw results remain the primary source of truth.

---

## 16. Practical Scenario: Top Errors by Endpoint Dashboard

### Context

On-call needs to pinpoint which endpoint causes the most 5xx errors when `checkout-api` slows down. The application has **18 route templates**, about 10 exceeding 25 characters. Metrics use **Prometheus** with normalized `route` and status labels, paired with Loki for logs and Tempo for traces.

Requirements:

- Leaderboard of **Top 10 routes by error rate** over a 5-minute window.
- Clicking/linking allows checking **progression over time** and locating logs/traces.
- Route names must be readable accurately in a half-dashboard-wide panel.

### Part A — Prepare Query

In **Explore/Prometheus**, run:

```promql
topk(
  10,
  sum by (route) (
    rate(
      http_requests_total{
        job="checkout-api",status=~"5.."
      }[5m]
    )
  )
)
```

Use Instant/Table format where plugin supports it, verifying a **route label and numeric Value** appear. If using an `environment` template variable, ensure selectors filter the right environment.

Inspect how many routes have no data and why: zero errors, zero traffic, different labels, ingest lag, or excluded by Top N are all distinct possibilities.

### Part B — Test Vertical Bars

1. Create a Bar chart with category `route`, value `HTTP 5xx requests/s`.
2. Choose **Orientation: Vertical**.
3. Record readability problems: overlapping labels, rotation, truncated prefixes, or cramped bars.
4. Measure **how long someone takes** to identify the 1st and 3rd ranked routes rather than judging subjectively "looks fine".

### Part C — Switch to Horizontal Bars

1. Switch **Orientation: Horizontal** without **changing the query**.
2. Keep descending error sort; verify the leader has the highest value and scans easily.
3. Increase panel height or reduce Top N if rows clip, documenting N in the title.
4. Set Unit = requests/s; show labels/values if space allows.
5. Check whether long labels still truncate. If shortened, keep distinguishing parts and provide a way to view full names.
6. Compare readability against vertical bars on the same data and device.

**Expected result:** Horizontal bars improve reading long routes and spotting ranks quickly, though hundreds of routes still require Top N or Table.

### Part D — Add Table and Drill-Down

1. Build a **Table** listing all routes with 5xx rate, total request rate, and error rate if accurate data exists.
2. Add filter/sort to locate routes outside the Top 10.
3. Pick a route and open a **Time series** of errors over time.
4. From the spike window, find Loki logs and Tempo traces if correlation IDs exist.
5. State conclusions at the evidence level: "Route X had the highest 5xx/s in the window", not yet claiming X is root cause.

### Part E — Test Edge Cases

- **3 short groups:** Is vertical clearer? Never default to horizontal blindly just because of a Top 10 example.
- **15 long groups:** Is horizontal still spacious enough? Should you switch to Table?
- **Shifting Top N:** When rankings flip on refresh, is it ingest lag or genuine metric changes?
- **Low traffic:** A route hits 100% ratio on 1 request; how should you present the denominator?
- **Absent data:** Never interpret "not in Top 10" as "zero errors".

### Completion Criteria

- Correctly identifies **category field** and **numeric value**.
- Explains why horizontal bars fit long routes in this scenario.
- Knows when vertical bars are preferable.
- Bar chart displays clear name, unit, time window, N, and sorting.
- Provides a **Table** or drill-down path when group count grows large.
- Avoids inferring incident root cause from truncated or mislabeled data.

---

## 17. Self-Check Questions and Answers

### Question 1 — Choosing Orientation

A dashboard has 4 statuses (`2xx, 3xx, 4xx, 5xx`) comparing 15-minute counts. Do you start with horizontal or vertical bars? Why?

### Question 2 — Long Labels

You have 12 routes, each 35–60 characters long. Vertical labels collide. List at least three fixes, and which usually works best if you still want a bar ranking.

### Question 3 — Many Groups

You must display 120 pods with node, namespace, owner, and error count. Should you force them into a 120-bar horizontal Bar chart? How should you design it?

### Question 4 — PromQL Units

Query `topk(10, sum by(route)(rate(http_requests_total[5m])))` returns 3.5 for a route. What is the unit? If you swap `rate` for `increase(...[5m])`, how does the unit change?

### Question 5 — Top N and Denominator

Route A has 10 errors in 10 requests. Route B has 100 errors in 100,000 requests. Which leads by **error count**, and which by **error rate**? Why isn't an absolute-error Top N chart enough on its own?

### Question 6 — Value Axis

A group has `delta_latency_ms = -40`. The author set hard Min=0. What happens to the negative bar, and what needs checking?

### Question 7 — Sorting

The highest error count is 260, yet its bar appears at the bottom/end of the list. Is the query necessarily broken? List presentation-layer possibilities.

### Question 8 — Multiple Numeric Fields

A table has `service`, `error_ratio` (%), and `p95_latency` (ms). Should both plot as grouped bars sharing one axis? Why?

### Question 9 — Loki and Tempo

A horizontal Bar chart from LogQL ranks `timeout` lines by service. Can you conclude the top service generated the most **failing requests** and is the root cause?

### Question 10 — Reading Data

Bar chart goes blank after switching to Horizontal. Query inspector still returns 10 rows with `route` and `Value`. What should you check before replacing the data source?

### Reference Answers

1. **Vertical bars** usually make sense: only four groups, very short names, and a familiar status class order. Still check actual panel width.
2. **Switch to horizontal**, increase height, apply Top N or switch to Table, normalize/shorten names uniquely, use tooltips/data links. For ranking 12 long routes, horizontal is usually first choice.
3. **Do not** cram 120 bars. Use a **Table with sort/filter**, supporting drill-down by namespace/node/owner; optionally pair with a **Top 10 or Top 15** horizontal Bar chart for quick scanning.
4. `rate` returns **requests/s**. `increase` returns **requests gained over 5 minutes** (estimated from counter samples), not requests/s.
5. By error count, **B** is higher (100 > 10). By rate, **A** is higher (100% vs. 0.1%). Combine error count, rate, and traffic to assess impact.
6. The `-40` bar may be clipped outside the plot area. Inspect raw values, ensure axes span negative and positive ranges, and verify delta definition.
7. Not necessarily. Query/transforms might sort alphabetically, sort ascending, or orientation may flip top/bottom rendering. Check **Inspect → Data**, sort rules, and category config.
8. **Do not share a single axis** because % and ms have different units. Split into two panels, or use dual axes/units explicitly only if genuinely warranted and supported.
9. **No.** Log counts count lines—one request can emit multiple logs, and sampling/ingestion varies. Cross-check request metrics, traces, and deployment/dependency data before concluding.
10. Verify selected category/value fields, numeric types, transformations, and data frames; orientation changes layout only and cannot delete 10 raw rows.

---

## 18. Categorical Bar Chart Design Checklist

- [ ] The question is genuinely **comparing categories**, not progression over time.
- [ ] Category field is clear, stable, and unique; numeric fields carry accurate units.
- [ ] **Few groups + short labels:** tested Vertical at actual dimensions.
- [ ] **Many groups / long labels:** tested Horizontal and confirmed names are readable.
- [ ] No hardcoded group-count threshold assumed for every screen size.
- [ ] For rankings, sorted descending by value and verified displayed order.
- [ ] For naturally ordered categories, avoided blindly sorting by magnitude.
- [ ] If using **Top N**, title states N and provides access to remaining groups.
- [ ] No lost identity when shortening route/service names; no request IDs/PII in labels.
- [ ] Bars sharing an axis measure **the same quantity/unit** or are explained clearly.
- [ ] Numeric axis starts at 0 where appropriate; signed data renders completely.
- [ ] Grouped/stacked bars match the exact comparison goal.
- [ ] Verified raw data in Explore/Query inspector and checked aggregation formulas.
- [ ] Panel has clear title, unit, time range, environment/service, and measurement definition.
- [ ] Drill-down path provided to **Time series, Table, Loki, Tempo** when needed.
- [ ] Tested dashboard across real devices, themes, and panel widths.
- [ ] Re-verified when variables change group counts or label lengths.

## 19. Summary and Further Reading

**Vertical bars** suit **few categories, short labels, or natural sequences scanned left to right**. **Horizontal bars** usually fit **multi-group rankings or long labels** because viewers read each name on its own row. When group counts grow unreadable, the fix is **Top N filtering, grouping, Table, or drill-down**—not just rotating bars.

In Grafana, a strong bar chart starts with **the right query and data schema**, followed by orientation, sorting, units, thresholds, and presentation choices. Pairing ranking charts with Time series and Loki/Tempo signals bridges from "which route has the most errors" to "when did errors occur and what evidence points to the cause."

Official documentation (verify UI details against your running version):

- [Grafana — Bar chart visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-chart/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Bar gauge visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-gauge/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
