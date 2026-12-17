# Checking Order, Denominators, and Units to Avoid Misleading Comparisons

## 1. Objective: A Numerically Accurate Table Can Still Drive the Wrong Decision

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners use Grafana to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources. Observability workflows combine **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents. In the **Tables and Lists** chapter, reading a **Table panel** or Top N list goes beyond checking which row sits at the top: you must know **what criterion it is sorted by, which denominator is used, and what unit each column carries**.

A list of "Top 10 failing services" can rank by **error count**, **error rate**, **log lines containing `error`**, **p95 latency**, or a custom operational priority score. Each produces a completely different order and drives different on-call actions.

After this lesson, learners can:

1. Distinguish **sorting order**, **ranking**, **Top N limits**, and **display order** in Grafana tables.
2. Identify **numerators, denominators, filter scopes, time windows**, and percentage semantics before comparing.
3. Select and verify units—**count, requests/s, %, ms/s, bytes/bits, CPU cores**—without comparing incompatible measurements.
4. Read results accurately from **SQL, PromQL, LogQL**, and Tempo trace lists; handle missing rows, `null`, `No data`, duplicate rows, and low-sample groups.
5. Design Table panels with clear **column names, sorting, value mappings, thresholds, and data links** to support investigation instead of merely building colorful tables.

> Illustrative datasets and thresholds in this lesson are examples, not real production measurements or SLOs. Grafana menu labels and transformations vary across versions and datasource plugins. Always check raw outputs in **Explore** and **Inspect → Data/Query** when in doubt.

## 2. Example: Three Services, Three Different Rankings

Suppose over the same **30 minutes** in `prod`, we count HTTP responses across three services:

| Service | Total responses | 5xx responses | 5xx rate |
| --- | ---: | ---: | ---: |
| checkout | 100 | 10 | 10% |
| catalog | 10,000 | 100 | 1% |
| preview | 4 | 2 | 50% |
| **Total** | **10,104** | **112** | **≈ 1.11%** |

Assume all figures were collected completely, without duplicates, and each response carried exactly one HTTP code. Per-service error rate is:

```text
error_rate_pct(service) = 100 × responses_5xx(service)
                                / all_responses(service)
```

Sorted descending by **absolute errors**: `catalog (100) → checkout (10) → preview (2)`. Sorted descending by **error rate**: `preview (50%) → checkout (10%) → catalog (1%)`. Sorted descending by **total traffic**: `catalog (10,000) → checkout (100) → preview (4)`.

**None of these rankings is automatically "most correct"**: all three answer three different questions.

- When asking **which service generates the most failing requests**, inspect error count alongside traffic and business impact.
- When asking **which service has the highest probability of a 5xx response**, inspect error rate while noting `preview` has only **4 responses** and fluctuates wildly.
- When asking **which service handles the heaviest load**, inspect request count or average rate over a consistent window.

This shows **ranking cannot be separated from metric definition and denominator**. Never slap a vague title like `Worst services` onto a panel ranked by one specific metric.

## 3. Six Questions to Answer Before Trusting a Ranking Table

| Verification question | What must be known? | Consequence of skipping |
| --- | --- | --- |
| **What does each row represent?** | Service, route, instance, region, tenant, trace, or log event? | Summing or comparing non-equivalent entities |
| **Which metric defines the rank?** | `errors_5xx`, `error_rate_pct`, `p95_ms`, or `requests`? | "Top of table" misread as "most severe" |
| **What is the denominator?** | All responses of that service, the whole system, or a filtered subset? | Identical `10%` numbers carrying different meanings |
| **What is the time window?** | Last 5m, 30m, 1h, since midnight? | Comparing `count/5m` with `count/1h` or stale data |
| **What are the unit and scale?** | Count, requests/s, %, seconds, milliseconds, bytes/s? | Reading `0.05` as `0.05%` instead of `5%`; seconds as ms |
| **Is data complete and trustworthy?** | Missing rows, dropped series, sampling, Top N, duplicate joins? | Wrong rankings from missing entities or double-counting |

During incidents, put a concise panel description:

**“Top 10 services by HTTP 5xx responses, prod environment, over dashboard selected time range. 5xx rate = 5xx / total responses of the same service.”**

A clear note prevents on-call from mistaking an absolute error table for a rate table or a complete system inventory.

## 4. Sort Order: Numeric, String, Descending, and Tie Handling

### 4.1. Pick the Right Sort Field

Using Section 2's sample data:

| Sort key | Direction | Leading service | Meaning |
| --- | --- | --- | --- |
| `errors_5xx` | Descending | catalog | Highest absolute error volume |
| `error_rate_pct` | Descending | preview | Highest 5xx rate, tiny sample |
| `requests` | Descending | catalog | Highest traffic in window |
| `service` | Ascending alphabetically | catalog | Lookup convenience only, not health ranking |

**Highlight the active sort column** in Table and align the panel title with that metric. Alphabetical service order says nothing about severity. Sorting orders query results—it never defines an SLO.

### 4.2. Numeric Sort vs. Lexicographic Sort

If numbers arrive as **strings** and sort lexicographically, `"100"`, `"20"`, and `"3"` sort out of arithmetic order. Ascending alphabetically puts `"100"` before `"20"`, whereas numeric ascending order is `3, 20, 100`.

**Fix:** ensure fields are genuinely **numeric** in the query/DataFrame. Never format `errors_5xx` as `"100 requests"` in SQL and expect Table to sort numerically. Keep **raw numeric values** and use Grafana **Unit** and formatting for display text/units.

### 4.3. Ties Require a Deterministic Rule

If two services tie at 10 errors, databases can return them in varying order when given only `ORDER BY errors_5xx DESC`. A deterministic sort rule is:

```sql
ORDER BY errors_5xx DESC, requests DESC, service ASC
```

This orders by errors first, then higher traffic, then service name. **This stabilizes row order—it does not prove higher-traffic services are always higher severity.** If your team ranks by business criticality or service tier, define and document that explicitly.

### 4.4. `NULL`, `NaN`, and Absent Rows

A `No data` service **is not a 0-error service**. Define how low-sample or missing rows render and sort, especially with `Last`, `Mean`, or reduced series. A row dropped by a query filter differs from a row with `errors_5xx=0`. Never let sorting push missing-data entities to the bottom and treat them as "healthiest".

In PostgreSQL, `NULLS FIRST/LAST` can be specified in SQL; Table UI sorting may handle nulls differently across versions. Always **verify real data and actual UI order**, rather than trusting cell colors alone.

## 5. Top N Does Not Mean Ranking Over the Full Dataset

A `Top 10` table is a **bounded subset**, not necessarily the entire system. Separate these stages:

1. **Aggregate data:** `GROUP BY service`, computing errors/traffic within scope.
2. **Rank:** choose `errors_5xx` vs. `error_rate_pct`.
3. **Limit:** `LIMIT 10` or `topk(10, ...)` after defining the ranking metric.
4. **Display:** Table UI lets users click another header to sort **only those 10 returned rows**.

If a query returns **Top 10 by error count**, and a user clicks `error_rate_pct` to re-sort, the result is only **the rate order among those 10 error-count leaders**—**not the Top 10 by error rate across all services**.

```mermaid
flowchart LR
    A["Full dataset in time range"] --> B["Aggregate by service and metric"]
    B --> C["Rank by defined criterion"]
    C --> D["Take Top N"]
    D --> E["Table: sort/filter received rows"]
    E --> F["Cannot claim Top N by a different criterion"]
```

This is a frequent dashboard misconception. To switch from "Top 10 by error count" to "Top 10 by error rate", **change the ranking criterion in the backend query** (or query the entire bounded set and rank intentionally), rather than clicking column headers on the old 10 rows.

### 5.1. Top N by Rate Needs Sufficient Sample Conditions

A service with **1 error in 1 request** hits 100%; one with **1,000 errors in 10,000 requests** is 10%. For triage, pair these metrics:

- **Error rate (%):** failure probability per observed response.
- **Error count / traffic:** absolute impact and sample size.

To prevent tiny-sample noise from dominating a "notable error rates" table, apply a **justified minimum request threshold**, such as testing rankings only for services with at least 100 responses in 30m. Never silently drop small services everywhere—low-traffic endpoints can still be business-critical. Consider a separate "low sample / insufficient data" table.

## 6. Denominators: Same `%` Symbol Answering Different Questions

### 6.1. Error Rate Within Each Service

From Section 2's table:

```text
error_rate_checkout = 100 × 10 / 100    = 10%
error_rate_catalog  = 100 × 100 / 10000  = 1%
error_rate_preview  = 100 × 2 / 4        = 50%
```

The **denominator** is **all responses of that individual service** in the same 30 minutes, answering: "within this service's responses, what percent were 5xx?".

### 6.2. Each Service's Share of Total Errors

Another column might compute:

```text
error_share_catalog  = 100 × 100 / 112 ≈ 89.29%
error_share_checkout = 100 × 10 / 112 ≈ 8.93%
error_share_preview  = 100 × 2 / 112 ≈ 1.79%
```

Here the **denominator** is **all 112 5xx responses across the three services**, not each service's total responses. `catalog` has a **1% error rate** yet drives **nearly 89.3% of all errors** due to high traffic.

| Service | Per-service error rate | Share of all errors |
| --- | ---: | ---: |
| checkout | 10% | ≈ 8.93% |
| catalog | 1% | ≈ 89.29% |
| preview | 50% | ≈ 1.79% |

Both columns use **%**, yet cannot be compared as the same metric. Label them clearly as **`Error rate (%)`** and **`Share of all 5xx (%)`**, never generically `Error %`. Note that if you query only **Top 10** and compute shares afterward, you get **share within Top 10**, not share across all services. Compute the system-wide denominator **before LIMIT** when total share is needed.

### 6.3. Denominators Shift with Variable Filters

A dashboard has `$environment`, `$service`, and `$region`. Switching `environment=prod` to `staging` changes both numerator and denominator. If the numerator filters `region=ap-southeast` while the denominator spans all regions, the ratio is no longer the error rate **in that region**. Similarly, filtering statuses down to `2xx` and `5xx` makes "5xx share of filtered responses" differ from "5xx rate across all HTTP responses."

**Rule:** document the observed population in both numerator and denominator, verify variable interpolation in queries, and check **Inspect → Query** whenever ratios look strange.

## 7. Combined Ratios: Never Take an Unweighted Mean of Sub-Ratios

Consider two intervals for the same service:

| Interval | Total responses | 5xx | Error rate |
| --- | ---: | ---: | ---: |
| 10:00–10:05 | 1 | 1 | 100% |
| 10:05–10:10 | 1,000 | 10 | 1% |

The **arithmetic mean of the two rates** is:

```text
(100% + 1%) / 2 = 50.5%
```

Yet the true error rate across **the entire 10 minutes** is:

```text
100 × (1 + 10) / (1 + 1000) ≈ 1.10%
```

They diverge wildly because the intervals have **denominators of 1 and 1,000**. If a Grafana transformation runs **Mean** on pre-computed percentage fields, it will generally **not** produce the true overall window error rate.

For disjoint groups sharing the same definition, the true formula is:

```text
ratio_over_all = sum(numerators) / sum(denominators)
               = weighted mean of group ratios,
                 with weights proportional to denominators
```

The same applies when combining routes, regions, or instances. **Never average per-group p95 latencies to claim a system-wide p95**: percentiles require underlying distribution/histogram aggregation rather than weighted means of p95s.

### 7.1. Watch for Simpson's Paradox When Populations Shift

If regions A and B have different traffic volumes and error profiles, and traffic shifts between regions, **overall error rate can rise** even if neither region's own error rate rose. Keep **per-group sample counts** alongside rates rather than reading only an aggregated `error_rate_pct` column.

## 8. Units and Scales: Accurate Data with Wrong Labels

| Quantity | Example value | Correct unit | Common trap |
| --- | ---: | --- | --- |
| Total requests in 30m | 10,000 | **responses** (count) | Labeling full-window counts as `req/s` |
| Request rate | 120 | **requests/s** | Calling it 120 requests in 5m |
| Decimal error ratio | 0.025 | **ratio 0–1**, equals 2.5% | Applying 0–100 percent unit without scaling |
| Pre-scaled error % | 2.5 | **% (0–100)** | Applying unit that multiplies by 100 again |
| Latency | 0.25 | **seconds (s)**, equals 250 ms | Writing 0.25 ms instead of 250 ms |
| Transfer rate | 8,000,000 | **bits/s** or **bytes/s** per source | Confusing bits and bytes (factor of 8) |
| Storage size | 1,048,576 | **bytes** = 1 MiB | Confusing decimal MB with binary MiB |
| CPU usage | 0.75 | **CPU cores** or 75% of 1 core, per denominator | Calling 0.75 cores "0.75% CPU" |
| Queue depth | 200 | **queued jobs** | Confusing with jobs/s or wait time |

### 8.1. `Percent (0–100)` vs. `Percent (0.0–1.0)`

Grafana offers different percentage formats depending on version:

- If a query returns `0.025` for 2.5%, pick the percentage unit designed for **0–1** data where supported.
- If a query already returns `2.5` via `100 * numerator/denominator`, pick **Percent (0–100)**.

**Never multiply by 100 twice.** When unsure, check **raw values in Inspect/Explore** against rendered Table numbers. Also verify **Decimals**: rounding `0.04%` to `0%` at 0 decimals hides small yet critical errors.

### 8.2. Durations and Sizes Cannot Be Fixed by Relabeling Units

If `request_duration_seconds` returns `0.25`, that equals **250 ms**. To display milliseconds, ensure Grafana **actually converts the scale** via the unit formatter or query math; never change the column header to "ms" while leaving the value at 0.25.

For data rates, distinguish `bytes` (volume) from `bytes/s` (throughput), and `bits/s` from `bytes/s`. When comparing services, standardize **units, time windows, and aggregation**, especially if one source reports seconds and another milliseconds.

### 8.3. CPU Percentage Needs an Explicit Denominator

Suppose a container uses `0.6 CPU cores`. Against a 1-core CPU limit, that is **60% of quota**; against a 2-core limit, it is **30% of quota**. Never rank containers by "CPU utilization (%)" when some numbers divide by container quota and others divide by host node capacity. State the denominator and formula explicitly, e.g., `used_cores / cpu_limit_cores` or an appropriate capacity measure.

## 9. Same Column Name, Different Time Windows: Invisible Comparison Errors

Two services share an `errors_5xx` column computed over different spans:

- `service A` has **60 errors in 5 minutes**.
- `service B` has **100 errors in 60 minutes**.

Sorting descending by count puts B first, yet A averages **12 errors/minute** while B averages **~1.67 errors/minute**. When asking **"which service is failing fastest right now?"**, counts over unequal windows cannot be compared directly.

| Measurement | A | B | Comparable? |
| --- | ---: | ---: | --- |
| Errors over unequal windows | 60/5m | 100/60m | Should not be placed in one ranking |
| Average errors/min over those windows | 12/min | ≈ 1.67/min | Same unit, still mismatched observation windows |
| Errors in the **same** trailing 5 minutes | Re-query | Re-query | Valid for current ranking |

**In Grafana:** the dashboard time picker may say `Last 1 hour`, while a panel time override or hardcoded `[5m]`/`[1h]` query windows evaluate different spans. Prometheus **Instant** at window end vs. multi-point **Range** also produce non-equivalent shapes. When comparing across columns, document **"over which window", "at which evaluation timestamp"**, plus `environment`, `region`, and `service`.

Loki and Tempo ingestion lag can also leave the newest minutes incomplete even when time pickers match. Never conclude a service has "0 errors" if no fresh samples arrived.

## 10. Using SQL to Build Rankings with Clear Denominators and Deterministic Order

Suppose a **PostgreSQL** source has hypothetical table `http_request_events`:

| Column | Assumed type | Meaning |
| --- | --- | --- |
| `event_time` | `timestamptz` | HTTP response completion time |
| `environment` | `text` | Deployment environment |
| `service` | `text` | Handling service |
| `status_code` | `integer` | HTTP status code |
| `duration_ms` | `double precision` | Single response latency in ms |

Each row is **one unique HTTP response**. Over Grafana's selected time range, here is a **Top 10 by 5xx error count** query including denominator and rate:

```sql
WITH per_service AS (
  SELECT
    service,
    COUNT(*) AS responses,
    COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx
  FROM http_request_events
  WHERE $__timeFilter(event_time)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  service,
  responses,
  errors_5xx,
  ROUND(
    100.0 * errors_5xx / NULLIF(responses, 0),
    2
  ) AS error_rate_pct
FROM per_service
ORDER BY errors_5xx DESC, responses DESC, service ASC
LIMIT 10;
```

**Accurate interpretation:**

- `responses` is **count in the selected time range**, not requests/s.
- `errors_5xx` is count of responses with status `500–599`.
- `error_rate_pct` is **per-service error rate** on a **0–100** scale.
- `ORDER BY` ranks by **error count** with a deterministic tie-breaker.
- `LIMIT 10` runs **after aggregating by service**; avoid taking 10 raw events before `GROUP BY`.

If the real question is "Top 10 by error rate", update `ORDER BY` to `error_rate_pct DESC`, while considering minimum sample thresholds and how low-traffic services appear. Do not label both tables `Top 10 errors` if their ranking criteria differ.

### 10.1. Compute Share of All Errors **Before Applying Top N Limit**

To add a column showing "what % of **all prod errors** this service generated", use a window function:

```sql
WITH per_service AS (
  SELECT
    service,
    COUNT(*) AS responses,
    COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx
  FROM http_request_events
  WHERE $__timeFilter(event_time)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  service,
  responses,
  errors_5xx,
  ROUND(100.0 * errors_5xx / NULLIF(responses, 0), 2)
    AS error_rate_pct,
  ROUND(
    100.0 * errors_5xx
      / NULLIF(SUM(errors_5xx) OVER (), 0),
    2
  ) AS share_of_all_5xx_pct
FROM per_service
ORDER BY errors_5xx DESC, responses DESC, service ASC
LIMIT 10;
```

Here `SUM(errors_5xx) OVER ()` sums across **all service groups in the CTE** prior to `LIMIT 10`, preventing shares from re-normalizing to Top 10 alone. If total 5xx across the entire set is 0, the denominator is 0 and share stays `NULL`, never silently coerced to 0%.

**Model limitation:** a single user request passing through gateway and checkout can log **two separate response events** if instrumented at both layers. Summing errors across services does not automatically equal **unique user-impacted requests**. Define counting boundaries before calling it "total user errors".

### 10.2. When to Add a Sample Sufficiency Column

You can include a `sample_status` flag:

```sql
CASE
  WHEN responses < 100 THEN 'LOW_SAMPLE'
  ELSE 'SUFFICIENT_SAMPLE'
END AS sample_status
```

This snippet illustrates a **business rule example**, not a universal statistical cutoff. Surface low-sample labels or let viewers filter intentionally rather than silently dropping every service under 100 responses.

## 11. Prometheus: Ranking with Instant Queries and Labels

For Prometheus metrics, assume counter `http_requests_total` has labels `environment`, `service`, and `status` holding 3-digit HTTP codes. To estimate **5xx responses gained in 30 minutes** at evaluation time:

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[30m]
  )
)
```

For **Top 10 by errors over 30 minutes**, run as **Instant** in Grafana:

```promql
topk(
  10,
  sum by (service) (
    increase(
      http_requests_total{
        environment="prod",
        status=~"5.."
      }[30m]
    )
  )
)
```

**Note:** `increase()` on counters uses estimation/extrapolation, so outputs can be **non-integers** despite counting discrete requests. Do not assume decimal outputs mean broken queries; if exact event tallies are required, pick an appropriate source/method. Instant queries give a **point-in-time snapshot**; in Range mode, `topk` can pick different services at each step rather than a fixed set of ten.

### 11.1. Per-Service Error Rate with Own Denominator

Illustrative PromQL computing 5xx rate (%):

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

Both `sum by (service)` expressions yield matching label dimensions so PromQL divides each service's numerator by its own denominator. If a service never emitted a 5xx series, division **omits that service** rather than emitting 0%. If the denominator is 0, the ratio does not mean "zero errors."

When displaying both **count [30m]** and **rate [5m]** in one Table, put **window and unit** in each column header, e.g., `5xx in last 30m` and `5xx rate in last 5m (%)`. A bare `Error` header tricks users into thinking both measure the same thing.

To display the **denominator** side by side:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

When joining multiple queries into a Table, check how Grafana matches fields/labels on `service` and verify whether missing series create duplicate rows or `null`s.

### 11.2. Avoid String Sorting and Label Misunderstandings

Prometheus series carry labels like `service`, `instance`, `region`. Without `sum by (service)` across multi-instance deployments, a Table can render **multiple rows for the same service**. A bad join/merge multiplies rows and double-counts errors. Never rely on a transformation to "collapse" rows by service without defining the exact aggregation required.

## 12. Grafana Table: Display Settings Must Not Distort Source Ordering

Once queries are right, select **Table** in the **Panel editor** and verify:

1. **Fields and field types:** confirm `service` is string while `responses`, `errors_5xx`, and `error_rate_pct` are numeric. Open **Inspect → Data** to verify raw values and labels when needed.
2. **Display name:** use explicit names like `Responses (selected range)`, `5xx responses`, `5xx rate (%)`, `Share of all 5xx (%)` instead of `Value #A` or `Value #B`.
3. **Sort:** when the query sorts descending by errors, verify Table keeps that order; clicking a UI header triggers local sorting. Never confuse browser-side sorting with datasource `ORDER BY`/`topk`.
4. **Unit and decimals:** counts stay count, pre-multiplied percentages use **Percent (0–100)**, durations match source `ms` or `s`. Avoid forcing one panel-wide unit across fields with different units.
5. **Field overrides:** configure per-field units, decimals, cell coloring, and thresholds; avoid turning every number into percentages.
6. **Cell display:** background/text color, bar gauge, colored text, data links, or other version-supported modes. An in-cell bar gauge compares relative magnitudes within a configured min/max scale—it does not replace counts and denominators.
7. **Data links:** pivot from service/route to detail dashboards, Explore Loki, or Tempo where configured. Preserve time range, environment, and join keys while keeping secrets out of URLs.
8. **Read back:** verify Top N, sort field, raw values, units, and labels after saving/reloading the dashboard. If managed via provisioning, edit the managed source or work in a practice copy.

Relevant transformations include **Organize fields**, **Labels to fields**, **Join by field**, **Group by**, **Reduce**, and **Sort by**. Each serves a specific purpose depending on query outputs. Never chain transformations merely to force a table to "look like" an intended ranking.

### 12.1. Color Thresholds and Bar Gauges Do Not Define Priority Order

A row painted **red** for >5% error rate does not necessarily belong at the top of an **absolute error count** table. A row with 1 error out of 1 request hits 100%, yet carries far less impact than 1,000 errors out of 10,000 requests. In-cell bar gauges reflect **configured min/max scales**, not sample sufficiency, freshness, or reliability.

**Good design:** place `requests` beside `error_rate_pct`, document thresholds and column titles explicitly, and optionally include `sample_status` or `last_seen`.

## 13. Rows, Labels, and Transformations: Why Tables Double-Count

Suppose query `A: total requests by service` returns `region` as an extra label, while query `B: 5xx by service` keeps only `service`. Joining without aligned keys can duplicate errors across rows:

| Query A | Query B | Join risk |
| --- | --- | --- |
| `checkout, region=ap, requests=100` | `checkout, errors=10` | May attach 10 errors to the `ap` row |
| `checkout, region=eu, requests=200` | `checkout, errors=10` | May attach **the same 10 errors** to the `eu` row |

Summing both rows after joining reports **20 errors** instead of **10** when B is actually the service-wide sum. Do not treat both rows as independent error counts.

**Correct fix:** align query grain/keys upfront. For `(service, region)` granularity, aggregate both numerator and denominator by `(service, region)`; for service granularity, aggregate fully by `service` **before joining**. Inspect row counts and labels before and after transformations.

Responses can arrive as **wide frames**, **long frames**, or **multiple frames**; Table can expose labels as columns via plugins/transformations. Clean visual layout never proves a join or grouping is valid.

### 13.1. `Reduce` Does Not Automatically Compute "Total Over Time"

If a Time series query returns per-minute error rates, `Reduce → Mean` averages **minute-by-minute rate values**, which generally does not equal the true full-window error rate when traffic varies by minute. To get an accurate 30-minute SLI, **compute from total counts/increases or distributions directly**, not by averaging 30 percentages with unequal denominators.

## 14. Empty Data, Zeros, Out-of-Range Values, and Missing Samples

| Observed in Table | Accurate interpretation | Action |
| --- | --- | --- |
| `errors_5xx = 0`, `responses > 0` | Traffic observed and 0 errors recorded, assuming full instrumentation | Verify query/coverage; ratio can be 0% |
| `responses = 0` | No traffic observed in window or metric reported 0; verify | `0/0` ratio is undefined; do not show 0% by default |
| Service row absent | Query/filter/labels or telemetry missing; health unknown | Check expected service list, time range, and source data |
| `null` in ratio column | Zero denominator, missing numerator, or join gap | Display "insufficient data", never coerce to 0 |
| `NaN`/`Inf` | Non-finite math or special datasource output | Inspect numerator/denominator, formula, raw data |
| `error_rate_pct > 100` | Numerator is not a consistent subset of denominator, or bad data | Check duplicate counting, labels, periods, and units |
| Stale last timestamp | "Nice" number no longer reflects current state | Check ingest lag, scrape, freshness, Last reducer |
| Only 10 rows displayed | Data hit `LIMIT/topk` or pagination | Do not equate 10 rows with all entities |

A Table showing only `Error %` without traffic, time range, data status, and units misleads readers. When data is insufficient, display **"No data", "Unknown", or a data-quality flag** where supported; never paint `null` green.

## 15. Loki and Tempo: Log/Trace Counts Do Not Equal Request Errors

### 15.1. Loki: Log Lines per Service

Illustrative LogQL counting lines containing `timeout` over 30m (assuming Loki label `service_name`):

```logql
sum by (service_name) (
  count_over_time(
    {service_name=~".+"} |= "timeout" [30m]
  )
)
```

This returns **log line counts**, not **failing request counts**: one request can log multiple lines, retries emit extra logs, or requests fail silently without logging. With LogQL, Instant queries can snapshot per-service counts where supported by the datasource/plugin.

To rank **Top 10 log streams by line count**, know which labels are grouped, whether multiple streams merged, and whether sampling, retention, or ingestion lag skews counts. Never label a table "Top failing services" solely from `timeout` log volume.

### 15.2. Tempo: Slowest Traces in Search Results

Tempo searches traces/spans in an investigation window and shows **trace ID, service, duration, start time**, or other attributes where supported. A list of "10 slowest traces found" is not **"the 10 slowest requests system-wide"** when **sampling, search result limits, retention, or ingest lag** apply.

Illustrative TraceQL finding spans longer than 500 ms (depending on Tempo version and trace instrumentation):

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Before comparing durations, verify **timestamps, units, duration type (trace vs. span), sampled trace count, and service scope**. Trace lists are great for **drilling down** to slow dependencies; never treat a sampled top list as an SLO denominator without coverage guarantees.

### 15.3. Separate Three Signal Questions

- **Prometheus metrics:** how many requests/s, how many errors, error rate, defined latency/SLIs.
- **Loki logs:** which log lines, log levels, messages, and log line frequency.
- **Tempo traces:** which requests/traces slowed down, which spans took time, which dependency misbehaved.

When linking from a Table's service row to Loki/Tempo, preserve **time range + service/environment + request/trace ID** when available, without equating log/trace counts with request counts.

## 16. Case Study: "Preview Tops the Error Table" and Reversed On-Call Triage

A Table dashboard titled `Worst services` sorts by `error_rate_pct DESC`:

1. `preview` — 50%
2. `checkout` — 10%
3. `catalog` — 1%

On-call immediately prioritizes `preview` because it is red at the top. Opening **Inspect → Data**, they discover `preview` had only **2 errors in 4 responses**, `checkout` had **10/100**, while `catalog` had **100/10,000**.

Clarifying the goal as **"reduce user-facing failing requests over the 30-minute window"**, the team switches to sorting by **absolute error count** alongside a traffic column:

1. `catalog` — 100 errors, 1% rate
2. `checkout` — 10 errors, 10% rate
3. `preview` — 2 errors, 50% rate, low sample

This updates **investigation triage rules**, not the underlying stability facts of each service. If `preview` handles critical payments or VIP customers, a 50% rate may still demand immediate action—**business criticality, SLOs, and impact** belong in the decision.

The team also:

1. Verifies all columns share the **same 30 minutes**, `prod` environment, and per-service response denominators.
2. Keeps **Top N by error count** while adding a **Top N by error rate with sample-sufficiency filter**.
3. Cross-checks **total traffic** and errors in time series to see if errors spiked recently or persisted.
4. Drills down from `catalog` into **Loki** for logs and **Tempo** for traces in the same window where configured, without treating log counts as HTTP error counts.
5. Clarifies titles for both panels, since UI sorting on the old Top N table cannot produce a true Top N by the new criterion.

**Lesson:** table order is **the output of an intentional question**. Actionable dashboards clarify the question, denominator, unit, sample sufficiency, and search scope.

## 17. Guided Practice in Grafana

Practice on a dashboard you **have edit permissions on** or on a personal copy. With read-only access, use **Explore/Inspect** and work through Section 2's sample tables. Run SQL/PromQL queries directly only when matching schemas/metrics exist in your datasource.

### Step 1 — State Question and Scope

Write explicitly: “Rank services by **5xx errors over the last 30 minutes** in prod while showing total requests and per-service error rate.” Note that the panel does **not** rank by business criticality automatically.

### Step 2 — Run Queries in Explore

For PostgreSQL, run Section 10's query with **Format: Table** if offered by the editor. For Prometheus, test Section 11's `topk(10, ...increase[30m])` in **Instant** mode using real labels/schemas. Verify output shows service, numeric values, time range, and units.

### Step 3 — Compare Count vs. Rate

On the sample dataset, confirm `preview` ranks first when sorted by `error_rate_pct`, whereas `catalog` ranks first when sorted by `errors_5xx`. If the query returns Top 10 by count, **do not call UI-sorting those 10 rows by rate a system-wide Top 10 by rate**.

### Step 4 — Verify Denominators

For `catalog`, verify `100 / 10,000 = 1%`; for `preview`, `2 / 4 = 50%`. Compute shares of all 112 errors: `catalog ≈ 89.29%`. Confirm columns distinguish **`Error rate (%)`** from **`Share of all errors (%)`**.

### Step 5 — Verify Units

Set proper Table units: `responses` and `errors_5xx` as counts; `error_rate_pct` as **Percent (0–100)** since SQL multiplied by 100. For latencies, verify seconds vs. milliseconds in raw output. Test lowering decimals to see if small rates round misleadingly to `0%`.

### Step 6 — Inspect Before/After Transformations

When joining total and error queries, check **Inspect → Data** for row counts, labels, field types, and `null`s. Verify `service` key alignment before joining; if `region` exists, do not join service-wide error totals onto every regional row and re-sum. Use **Organize fields** to order columns, never as a substitute for aggregation.

### Step 7 — Test Top N and Ties

Test queries returning >10 services or simulate with sample tables if lab data is limited. Check **at which stage** `LIMIT 10`/`topk` applies. Click another column header in UI and explain why the set of 10 rows does not become the global Top 10 by that column. Check tie handling with secondary sorts.

### Step 8 — Investigate One Row

Pick a failing service, view detailed time series for the same window, and follow data links to Explore Loki or Tempo if available. Record a related log/trace while separating **log count/trace sampling** from HTTP error counts. Keep credentials, sensitive request IDs, or PII out of reports.

### Step 9 — Save and Read Back

Save the dashboard if authorized, reload, and verify title, sort, units, field overrides, and links. For provisioning-managed dashboards, commit updates via Git/file workflows or save only to a practice copy.

## 18. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Titling `Worst services` while sorting by traffic | Viewers mistake high traffic for poor health | State sort metric and meaning explicitly |
| Checking error rate while ignoring sample count | 1/1 = 100% error service misleads triage | Show counts/denominators and low-sample flags |
| Checking count while ignoring rate | Misses low-traffic services with severe failure rates | Show rate column and business criticality |
| Computing `%` within Top 10 and calling it system-wide `%` | Truncated denominator | Aggregate totals before LIMIT or label "within Top 10" |
| Sorting strings containing unit text | Lexicographic order breaks numeric order | Keep numeric fields; format via Unit |
| Clicking sort on count-based Top 10 and calling it rate-based Top 10 | Subset already bounded by backend | Change ranking logic in the query |
| Comparing `errors/5m` with `errors/1h` | Misreads current failure velocity | Align windows; check query spans |
| Taking unweighted mean of sub-ratios | Overall ratio wrong due to unequal denominators | Sum numerators / sum denominators |
| Averaging per-service p95s | Wrong system-wide p95 | Aggregate histograms/distributions properly |
| Mixing `0.025` with `2.5%` | 100× display error | Pick matching Percent 0–1 or 0–100 unit |
| Labeling `seconds` values as `ms` | 1,000× latency display error | Verify unit conversion and raw values |
| Joining mismatched grains (`service` vs. `region`) | Multiplies rows, double-counts errors | Aggregate to identical keys before joining |
| Filling `null` with 0 to make tables "full" | Masks telemetry outages | Separate No data from zero |
| Treating log lines or sampled traces as HTTP request counts | Mismatched denominators | Preserve true units and coverage caveats |
| Treating threshold colors as absolute priority order | Ignores impact and business criticality | Combine severity, count, rate, SLO, and context |

## 19. Checklist and Self-Assessment Exercises

Before sharing a Grafana Table panel or Top N list, verify:

- [ ] **What each row represents** and whether labels/joins could duplicate rows?
- [ ] **Does the panel title name the sort metric:** count, rate, latency, or other quantity?
- [ ] Does the query **aggregate before Top N**, with a deterministic secondary tie-breaker?
- [ ] Do I know whether this is **Top N of the full set or a filtered subset**?
- [ ] Does every ratio document **numerator, denominator, observed population, and filter scope**?
- [ ] Am I avoiding unweighted averages of sub-ratios or p95s?
- [ ] Do count, rate, %, duration, capacity, and CPU columns have **accurate units/scales**?
- [ ] Are time range, window, evaluation timestamp, and freshness aligned when comparing?
- [ ] Are **denominator**, low-sample flags, and No data/`null` states clearly presented?
- [ ] Is Table UI sorting clearly distinguished from backend `ORDER BY`/`topk`?
- [ ] Did I verify raw values, field types, and transformations in **Explore/Inspect**?
- [ ] Do Logs/Traces data links preserve context without conflating counting semantics?

**Exercise 1 — Ordering:** Using Section 2's three services, list the Top 3 order by `errors_5xx`, `error_rate_pct`, and `responses`. Describe two distinct operational priorities that justify picking two different orders.

**Exercise 2 — Denominators:** Service A has 20 errors in 200 requests; Service B has 100 errors in 10,000 requests. Compute **each service's error rate**, **the combined error rate**, and **each service's share of the 120 total errors**. Explain why averaging the two service error rates does not give the system error rate.

**Exercise 3 — Units:** A Table has `error_ratio=0.03`, `p95_duration_seconds=0.45`, and `network_bytes_per_second=8,000,000`. Propose column names and units, convert error ratio to percent and latency to ms, and explain why `8,000,000 bytes/s` cannot be called `8 Mbps`.

**Exercise 4 — Top N and Sample Sufficiency:** A query caps results at Top 10 by error count. You click descending sort on error rate in the UI; can you call that the Top 10 by error rate across all services? If the top row has 1 error in 1 request, what extra column/check do you need before prioritizing remediation?

**Exercise 5 — Incident Investigation:** A Table reports 0% errors for `checkout`, yet the latest data timestamp is 15 minutes stale. Describe how to check freshness in Explore/Inspect, query counts and rates over the right window, and use Loki/Tempo for supporting evidence without treating logs/traces as request counts.

**Key takeaway:** a trustworthy Grafana table requires **ordering matched to the question, denominators matched to the scope, units matched to the measurement, and fresh, sufficient samples**. Only when these are clear do Table panels and Top N lists guide on-call engineers to the right investigation target instead of misleading them with superficial ranks or colors.
