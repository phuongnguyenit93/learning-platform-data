# Handling Zero Denominators, Nulls, and Non-Finite Results

## 1. Objective: A Ratio Cell Must Have Meaning Before It Gets Color

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; and use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to investigate incidents. In the **Data Joining and Calculations** chapter, this lesson examines a failure mode that easily produces deceptive reports: **divisions with zero denominators, `null` values, absent data, or non-finite results such as `NaN` and `±Inf`**.

For example, a “5xx rate by service” table has rows:

| Service | HTTP responses | Responses 5xx | Displayed Ratio |
| --- | ---: | ---: | --- |
| checkout | 4,000 | 100 | 2.50% |
| catalog | 900 | 0 | 0.00% |
| preview | 0 | 0 | ? |
| billing | No data | No data | ? |
| payments | 0 | 3 | ? |
| worker | 200 | No 5xx data | ? |

Using a blanket rule “if denominator is 0 or null, show 0%” turns three completely different situations **green just like catalog**, leading on-call engineers to falsely conclude preview, billing, and payments are all healthy. Conversely, leaving everything as raw `NaN`/`Infinity` without explanation makes panels confusing, causes rows to get filtered out, or breaks downstream calculations.

After this lesson, you will be able to:

1. Distinguish **measured 0**, **null**, **no series/rows**, **`NaN`, `+Inf`, and `-Inf`** across data sources, queries, and Grafana data frames.
2. Handle zero denominators with **explicit business rules**: no traffic, missing telemetry, inconsistent counts, or valid division.
3. Compute ratios accurately with **matching grain, time window, and scope**, especially when using **Join by field** and **Add field from calculation**.
4. Write **SQL `NULLIF`/`CASE`**, denominator-guarded PromQL, and dedicated checks for missing data instead of fabricating fake ratios.
5. Use **Inspect, Explore, Table, Stat, Time series, value mappings, and thresholds** so viewers clearly see undefined states.
6. Recognize limitations when deriving ratios from **Loki log lines** or **Tempo sampled traces**, and verify post-transformation outputs.
7. Practice on zero denominator, zero numerator, missing join-side, stale value, and non-finite result scenarios.

> **Foundational principle:** There is no universal “fill 0” rule valid for every system. Define what absence means **from source data and instrumentation conventions** first, then select the formula and presentation.

## 2. State Comparison Table: How 0, Null, No Data, NaN, and Infinity Differ

| State | Common Meaning | Example | Can Conclude “0% Errors”? |
| --- | --- | --- | --- |
| **Numeric 0** | Measurement present and equal to 0 | 0 HTTP 5xx out of 900 observed responses | **Possibly**, if measurement is valid and traffic/denominator is positive |
| **`null`** | Field slot exists, value is unknown or missing | Post-LEFT JOIN, service's errors field has no record | **No**, unless a source contract guarantees null means zero |
| **No data / no rows / absent series** | Query returns no matching records | No samples in range; wrong label selector | **No**; unknown whether zero traffic or lost telemetry |
| **`NaN`** (*Not a Number*) | Undefined mathematical result or special sentinel | `0 / 0` in floating-point arithmetic | **No** |
| **`+Inf`** (*positive infinity*) | Exceeds finite numbers in floating-point math | `5 / 0` under float semantics | **No** |
| **`-Inf`** (*negative infinity*) | Negative infinity in floating-point math | `-5 / 0` under float semantics | **No** |
| **Query error** | Query failed to execute | PostgreSQL reports division by zero | **No**; completely different from a valid empty query |
| **Stale data** | Value exists but no longer reflects the present | “0%” Stat taken from a sample 20 minutes old | **No** for current state if freshness fails |

Some environments use **SQL `NULL`**, some data sources return an **empty vector**, some tools use **IEEE 754 NaN/Inf**, and JSON APIs may serialize or strip special values according to their own rules. **Never assume every special value passes unchanged across data source, JSON, data frame, and visualization.**

### 2.1. Not Handled at the Same Layer

- **SQL `NULL`** is a missing/unknown marker in three-valued logic; expressions such as `5 / NULL` usually return `NULL`.
- **`NaN`/`Inf`** are special numeric values produced by floating-point operations or supporting numeric types.
- **No data** can mean **there are no rows/series to render at all**, rather than a field containing `null`.
- **Error state** can stop an entire query from returning a frame even when underlying data exists.
- **0** is a finite number; it means “no errors” only when the **metric truly counts errors** over a **valid denominator**.

## 3. Division Case by Case: Identify Before “Fixing”

For a ratio `r = numerator / denominator`, examine arithmetic and semantics separately:

| Numerator | Denominator | In Float Math | For HTTP 5xx Ratio |
| ---: | ---: | --- | --- |
| 0 | 900 | 0 | **0%** when 900 responses are valid data |
| 100 | 4,000 | 0.025 | **2.5%**; if multiplied by 100 for display |
| 0 | 0 | `NaN` | **Undefined** because no positive denominator exists |
| 3 | 0 | `+Inf` | **Inconsistent:** cannot have 3 error responses if total responses truly equal 0 |
| -3 | 0 | `-Inf` | **Anomalous:** negative error count is not a valid response count |
| `null` | 200 | `null` in SQL | Missing numerator; cannot infer 0 errors |
| 0 | `null` | `null` in SQL | Missing denominator; cannot compute ratio |
| 30 | -100 | -0.3 | Finite number, yet **negative denominator invalid** for request counts |
| 120 | 100 | 1.2 | Finite number, yet **120% 5xx** signals numerator is not a subset of denominator or data is wrong |

**Key point:** a **“finite result”** does not prove a ratio is valid. A negative ratio, 120%, or one computed from duplicated counts can still be finite. Check **value domain** and **numerator–denominator relationship**.

### 3.1. SQL Does Not Automatically Return NaN on Division by Zero

For example, in PostgreSQL, numeric/integer division by zero typically raises a **division by zero execution error**, rather than returning `NaN` or `Infinity`. Thus there are two defensive steps:
- **Guard against division errors** in the query before dividing, e.g., `NULLIF(denominator, 0)` or `CASE`.
- **Explain undefined outcomes** using an explicit status surfaced to Grafana.

Never build dashboards assuming “every division by 0 will render nicely in Grafana as Infinity.”

## 4. Distinguish Four Easily Confused Operational Situations

A cell showing “0 / ?” can require completely different operational actions:

1. **Traffic present, no errors:** `0 errors / 900 responses` means **0% observed errors**, assuming counters/events work properly.
2. **Confirmed zero traffic:** `0 / 0` means **error rate cannot be evaluated over that window**. The service may be idle, or traffic may be blocked upstream; still check routing and related signals.
3. **Missing telemetry:** no rows/series, possibly due to scrapes, ingestion, labels, or permissions. There is no basis to claim zero traffic or zero errors.
4. **Contradictory counts:** `3 errors / 0 requests` or `120 errors / 100 responses` can stem from **mismatched scopes, windows, data sources, or row-multiplying joins**. Never clamp the ratio to 0–100% and ignore the discrepancy.

A panel showing only a **percentage** cannot distinguish these cases. Place **total responses, 5xx count, sample age, or telemetry health** alongside when needed.

## 5. Standard Sample Dataset Used Throughout This Lesson

Suppose this is **hypothetical** data for six services over the same 15-minute window in `prod`:

| Service | `requests` | `errors_5xx` | Reliable Result | State to Represent |
| --- | ---: | ---: | --- | --- |
| checkout | 4,000 | 100 | 2.50% | `OK` |
| catalog | 900 | 0 | 0.00% | `OK` |
| preview | 0 | 0 | Undefined | `ZERO_DENOMINATOR` if data genuinely recorded 0 traffic |
| billing | No data row | No data row | Undefined | `NO_RECORDS` |
| payments | 0 | 3 | Invalid | `INVALID_COUNTS` |
| worker | 200 | `null` | Undefined | `MISSING_NUMERATOR` |

All rows with counts are assumed aggregated over the **exact same service, environment, and time window**. A real dashboard also defines whether `requests` means **gateway responses**, **app responses**, or another boundary: “total requests” is a valid denominator only if it covers the same response events capable of producing `errors_5xx`.

### 5.1. Do Not Drop Anomalous Rows Just to Make Top N Cleaner

If you use `Filter data by values` to remove every row with `error_rate_pct = null`, `payments` disappears from the table despite showing signs of a **serious data integrity defect**. Design a **`data_status`** column or supplementary health table instead. Technical errors that erase rows must never be disguised as a clean list of healthy services.

## 6. Before Dividing: Confirm Grain, Join Key, and Time Window

In the **Data Joining and Calculations** chapter, division frequently follows **Join by field** or adding a calculated field. Before dividing, confirm both columns represent the **same observation unit**.

Example:

- Query A: `requests` by `(environment, service, region, 15m)`.
- Query B: `errors_5xx` by `(environment, service, status_code, 15m)`.
- Desired result: `5xx rate` by `(environment, service, region, 15m)`.

Joining solely on `service` cannot allocate 5xx counts across regions; if A has 2 region rows and B has 3 status rows, a **SQL join on service** produces **6 rows**. Dividing across those rows still produces finite numbers, yet they are **meaningless per region**.

```mermaid
flowchart TD
    A["Source A: total requests"] --> C["Verify grain, scope, time range"]
    B["Source B: 5xx errors"] --> C
    C --> D{"Same grain and unique key?"}
    D -->|"No"| E["Re-aggregate or fix source; do not divide"]
    D -->|"Yes"| F["Appropriate join or single combined query"]
    F --> G{"Complete data? denominator > 0? valid counts?"}
    G -->|"Yes"| H["Compute ratio and unit"]
    G -->|"No"| I["Keep NULL/No data + data_status"]
    H --> J["Inspect / Table / Time series"]
    I --> J
```

**Rule:** when two series differ in both time range and grain, `NULLIF`/`clamp_min` cannot repair semantic mismatch. First **align the dataset and join logic**.

### 6.1. Do Not Compute Overall Ratio by Averaging Sub-Ratios

| Region | Responses | 5xx | 5xx Rate |
| --- | ---: | ---: | ---: |
| ap | 8,000 | 40 | 0.5% |
| eu | 2,000 | 60 | 3.0% |

Averaging `(0.5% + 3.0%)/2 = 1.75%` **is not** the service-wide ratio. Correct calculation:

```text
overall_error_rate_pct
  = 100 × (40 + 60) / (8000 + 2000)
  = 1.0%
```

Compute ratio-of-sums only when total denominator is **positive** and data shares definitions. When one region lacks a denominator, never quietly drop that region and still label the output “system-wide” when scope has shrunk.

## 7. Design a `data_status` Column Before Applying Colors

An operational table should surface the **ratio and the reason a ratio could not be computed** separately.

| Illustrative `data_status` | Typical Condition | Sensible Presentation |
| --- | --- | --- |
| `OK` | `requests > 0`, `0 <= errors <= requests`, fresh/reliable data | Display % with grounded thresholds |
| `ZERO_DENOMINATOR` | `requests = 0` with confirmed counts | “No denominator” or “No observed traffic” |
| `NO_RECORDS` | No aggregate row for expected service | “No data” and investigate source |
| `MISSING_NUMERATOR` | Denominator present, error field null/no match | “Missing error data”; do not infer 0 |
| `MISSING_DENOMINATOR` | Error count present, total missing | “Missing denominator”; do not calculate ratio |
| `INVALID_COUNTS` | Negative counts, `errors > requests`, or `errors > 0` when `requests=0` | “Inconsistent data”; inspect query/join |
| `STALE_DATA` | Latest sample older than freshness threshold | “Stale data”; avoid reading as current state |
| `QUERY_ERROR` | Backend/datasource execution failure | Display query error distinctly, never `OK` |

These names are **lesson design conventions**, not built-in Grafana statuses. A real system might add `INSUFFICIENT_SAMPLE`, `SAMPLED`, `PARTIAL_COVERAGE`, or `UNKNOWN`.

**Note on precedence:** when `requests=0, errors=3`, flag **INVALID_COUNTS** before `ZERO_DENOMINATOR`. A zero denominator paired with a **positive numerator** is not merely “no traffic”—it indicates inconsistent data.

## 8. SQL: Guarding Division by Zero with NULLIF

Assume PostgreSQL has a table or CTE `service_counts` with numeric fields `service, requests, errors_5xx`. A common way to prevent division errors is:

```sql
SELECT
  service,
  requests,
  errors_5xx,
  100.0 * errors_5xx / NULLIF(requests, 0)
    AS error_rate_pct
FROM service_counts;
```

`NULLIF(requests, 0)` returns `NULL` when `requests=0`. Consequently, `100.0 * errors_5xx / NULL` returns **NULL** instead of raising division by zero. If `requests` is already null, the output is also null.

However, **`NULLIF` only blocks an arithmetic crash**; it **does not** check `errors_5xx <= requests`, negative numbers, stale data, or nulls caused by an unmatched join.

### 8.1. CASE to Validate Inputs Before Dividing

For HTTP response counts, a stricter formula:

```sql
SELECT
  service,
  requests,
  errors_5xx,
  CASE
    WHEN requests IS NULL OR errors_5xx IS NULL THEN NULL
    WHEN requests <= 0 THEN NULL
    WHEN errors_5xx < 0 OR errors_5xx > requests THEN NULL
    ELSE ROUND(
      100.0 * errors_5xx / NULLIF(requests, 0),
      2
    )
  END AS error_rate_pct
FROM service_counts;
```

- When `requests > 0` and `errors_5xx = 0`: returns a valid **0%**.
- When `requests = 0`: returns **NULL**, never forcing 0%.
- When `errors_5xx > requests`: returns **NULL** to avoid meaningless ratios.
- When either side is null: preserves **NULL** to trace back to the source.

Writing `100.0` avoids integer-division truncation in SQL engines with integer arithmetic rules; actual numeric types must still be checked. **CASE** is only part of the data-quality model: keep **`data_status`** as well so viewers know *why* a ratio is null.

### 8.2. Why Not Use COALESCE on Every NULL?

The following looks convenient yet **conflates missing data with zero errors**:

```sql
COALESCE(
  100.0 * errors_5xx / NULLIF(requests, 0),
  0
) AS error_rate_pct
```

If `requests=0` or a field is missing, output turns into **0%**. That is unsafe whenever absence could stem from scrape/ingest failures or join mismatches. Use a zero fallback only when a **data contract confirms** that exact condition **truly means 0** and you still separately distinguish groups **without a denominator** when publishing ratios.

## 9. SQL: Returning Both Ratio and Reason When Uncomputable

Suppose table `service_window_rollups` has **one row per service and window** in an environment; fields:

```text
window_start (timestamptz)
environment (text)
service (text)
requests (numeric, nullable when missing)
errors_5xx (numeric, nullable when missing)
```

A query aggregating by service over Grafana's selected time range:

```sql
WITH counts AS (
  SELECT
    service,
    COUNT(*) AS observed_buckets,
    SUM(requests) AS requests,
    SUM(errors_5xx) AS errors_5xx
  FROM service_window_rollups
  WHERE $__timeFilter(window_start)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  service,
  observed_buckets,
  requests,
  errors_5xx,
  CASE
    WHEN requests IS NULL THEN 'MISSING_DENOMINATOR'
    WHEN errors_5xx IS NULL THEN 'MISSING_NUMERATOR'
    WHEN requests < 0 OR errors_5xx < 0
      OR errors_5xx > requests THEN 'INVALID_COUNTS'
    WHEN requests = 0 THEN 'ZERO_DENOMINATOR'
    ELSE 'OK'
  END AS data_status,
  CASE
    WHEN requests > 0
      AND errors_5xx >= 0
      AND errors_5xx <= requests
    THEN ROUND(100.0 * errors_5xx / NULLIF(requests, 0), 2)
    ELSE NULL
  END AS error_rate_pct
FROM counts
ORDER BY service;
```

**How to read this properly:**

- `COUNT(*)` counts **buckets/records**, not HTTP responses; a service with 10 buckets does not mean 10 requests.
- `SUM` ignores null values; if **only some buckets** are null, `SUM` over remaining buckets can yield a **finite-looking ratio lacking full coverage**. Section 10 adds a check for this.
- `GROUP BY service` emits only services **with at least one row in the range**. Services with no rows **disappear** rather than appearing as `requests=0`.
- `ZERO_DENOMINATOR` fits a recorded row/bucket with `requests=0`; it **does not by itself prove the pipeline is healthy** unless sample timestamps and completeness are also checked.
- This example assumes the rollup table avoids duplicate bucket rows; if multiple shards share keys, `SUM` double-counts. Check grain and keys just as taught in the joining lessons.

## 10. SQL: Detecting Missing Rows and Partial Data

### 10.1. Surfacing Expected Services with Zero Records

A Table driven solely by `GROUP BY` on the data table **has no row** for a service that lost all telemetry. If your organization maintains an authorized service catalog **guaranteed unique per `(environment, service)`**, use `LEFT JOIN`:

```sql
WITH counts AS (
  SELECT
    service,
    COUNT(*) AS observed_buckets,
    SUM(requests) AS requests,
    SUM(errors_5xx) AS errors_5xx,
    MAX(window_start) AS last_bucket
  FROM service_window_rollups
  WHERE $__timeFilter(window_start)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  expected.service,
  c.observed_buckets,
  c.requests,
  c.errors_5xx,
  c.last_bucket,
  CASE
    WHEN c.observed_buckets IS NULL THEN 'NO_RECORDS'
    WHEN c.requests IS NULL THEN 'MISSING_DENOMINATOR'
    WHEN c.errors_5xx IS NULL THEN 'MISSING_NUMERATOR'
    WHEN c.requests < 0 OR c.errors_5xx < 0
      OR c.errors_5xx > c.requests THEN 'INVALID_COUNTS'
    WHEN c.requests = 0 THEN 'ZERO_DENOMINATOR'
    ELSE 'OK'
  END AS data_status,
  CASE
    WHEN c.requests > 0
      AND c.errors_5xx >= 0
      AND c.errors_5xx <= c.requests
    THEN ROUND(100.0 * c.errors_5xx / NULLIF(c.requests, 0), 2)
    ELSE NULL
  END AS error_rate_pct
FROM service_inventory AS expected
LEFT JOIN counts AS c
  ON expected.service = c.service
WHERE expected.environment = 'prod'
ORDER BY expected.service;
```

Key takeaways:
- `LEFT JOIN` preserves **expected** services even when measurements are completely absent.
- Filter `counts` conditions inside the CTE—**never put `WHERE c.requests > 0` in the outer query** if you intend to keep missing rows after the left join.
- `service_inventory` must have exactly one row per service in the selected environment. Duplicate metadata multiplies rows and corrupts reports.
- `NO_RECORDS` means **no records observed in that source**, not proof the service received zero requests. Pair with scrape/ingest health and independent signals.

### 10.2. Detecting Partially Null Buckets

Suppose a service has 5 buckets, of which 2 have null `errors_5xx`. `SUM(errors_5xx)` still returns a number from the 3 remaining buckets. Add a coverage indicator:

```sql
SELECT
  service,
  COUNT(*) AS bucket_rows,
  COUNT(requests) AS buckets_with_requests,
  COUNT(errors_5xx) AS buckets_with_error_counts,
  SUM(requests) AS requests,
  SUM(errors_5xx) AS errors_5xx
FROM service_window_rollups
WHERE $__timeFilter(window_start)
  AND environment = 'prod'
GROUP BY service;
```

If `buckets_with_requests < bucket_rows` or `buckets_with_error_counts < bucket_rows`, flag **PARTIAL_COVERAGE** before publishing a range-wide ratio. `COUNT(column)` skips nulls in SQL, unlike `COUNT(*)` which counts every row. Also compare against the **expected number of scheduled buckets** and check time gaps, because 3 complete rows do not prove all 5 buckets arrived.

## 11. Grafana: Add Field from Calculation Does Not Fix Zero Denominators

In the panel editor, **Add field from calculation** can use **Binary operation** to create a derived field from two numeric fields, e.g.:

```text
Field A: errors_5xx
Operator: /
Field B: requests
Alias: error_ratio
```

To display **% (0–100)**, multiply by 100 in the query/transformation or choose the matching formatter; never attach Unit Percent (0–100) to `0.025` and claim it is `2.5%`.

**Direct risk:** Binary operation can encounter denominator `0`, `null`, or a field missing after a join. Depending on field types and version, outputs can be special values, nulls, missing, or errors. Never assume Grafana automatically enforces a “safe” business rule.

### 11.1. Putting Calculations in the Right Place

```mermaid
flowchart TD
    A["Query A: requests"] --> C["Verify grain, scope, freshness"]
    B["Query B: errors_5xx"] --> C
    C --> D["Pre-aggregate to same key"]
    D --> E["Join or single combined query"]
    E --> F["Check missing/invalid/zero denominator"]
    F --> G["Add field from calculation when inputs valid"]
    G --> H["Units, value mappings, thresholds"]
    H --> I["Table / Time series / Stat + Inspect"]
```

A `Join by field → Add field from calculation → Reduce → Value mappings` chain is valid only if **Join by field** does not multiply rows and downstream steps preserve missing-data signals.

### 11.2. Why Guard in the Query When Possible?

- SQL `CASE` returns consistent **numeric ratio + data_status** while validating input bounds.
- PromQL can filter invalid-denominator series and use separate health status queries.
- Dashboards with multiple panels/alerts can **reuse a canonical formula** at the source/recording rule instead of every panel inventing its own `null` rule.
- Panel value mappings only alter **visual display**; they do not establish a reusable backend data contract.

When a data source lacks guarded query expressions or when practicing on small frames, transformations work, provided every case from Section 5 is explicitly checked.

## 12. Join by Field: Null from Unmatched Keys Is Not Zero

Suppose two per-service queries:

**A — traffic**

| service | requests |
| --- | ---: |
| checkout | 4,000 |
| catalog | 900 |
| worker | 200 |

**B — errors 5xx**

| service | errors_5xx |
| --- | ---: |
| checkout | 100 |
| catalog | 0 |

With an **OUTER JOIN** on service, `worker` receives `errors_5xx = null`. Possible reasons:

- B genuinely **has no 5xx series because no errors occurred**, under an explicit instrumentation contract.
- B lost data, or Query B filtered a different `environment`/time range.
- B uses label `service_name` without proper mapping.
- The two queries use different steps/time buckets.
- One side returns `"worker"` while the other returns `"worker-api"`, mismatching keys.

**Never blindly `COALESCE(null,0)`** before ruling out telemetry loss. With **INNER JOIN**, `worker` vanishes completely; a table “showing only healthy services” by dropping rows is even riskier.

### 12.1. Check Uniqueness Before Dividing

If Query A has one row per `(service, region)` while B has one row per `service`, joining on service repeats `errors_5xx` across every region. Per-region ratios can turn into **5% or 1%** even though a service-wide numerator cannot be attributed to regions. That is a **grain mismatch**, not a zero-denominator bug. Changing NULL mappings will not fix it.

### 12.2. Check Cardinality and Time Alignment

Before calculating, record:
- Row counts and distinct key counts in A and B.
- Exact grain of each source.
- Field names, types, and labels.
- Time picker, query windows `[5m]`/`[15m]`, time overrides, and step.
- Row counts after Join/Group by/Reduce; `SUM(requests)` and `SUM(errors_5xx)` before/after join.
- Which rows became `null` or dropped, and why.

In Grafana, **Inspect → Data** and per-transformation previews are the starting point; run both queries separately in Explore if needed.

## 13. Prometheus: Zero Denominator, NaN, and Absent Series

Prometheus and PromQL use floating-point arithmetic, so division produces `+Inf`, `-Inf`, or `NaN` when matching vectors actually carry numeric samples and hit a 0 denominator. By contrast, **missing series** usually produce **no matching output element**, rather than `NaN`.

Assume counter `http_requests_total` with labels `environment`, `service`, and `status`:

**Numerator — 5xx responses/second (5-minute window):**

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
```

**Denominator — all responses/second:**

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

**Ratio (%) when data is complete:**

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

**Verify before use:**

1. The counter genuinely captures all responses; `status=~"5.."` picks a valid subset.
2. Both `sum by (service)` expressions have **matching label sets** and **matching windows**. If the dashboard covers multiple environments, keep `environment` rather than merging them.
3. A service without a 5xx series can **lack a numerator**, dropping the ratio row instead of returning 0%.
4. A 0 denominator with an existing series can yield `NaN`/`Inf` depending on the numerator.
5. `rate()` depends on samples in the window, handles counter resets, and can return empty when **samples are insufficient**—different from a measured 0 rate.

### 13.1. Filtering to Series with Positive Denominators When Computing Ratios

Illustrative pattern using the **set operator `and`** to keep only services with denominator > 0:

```promql
(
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
)
and on (service)
(
  sum by (service) (
    rate(http_requests_total{
      environment="prod"
    }[5m])
  ) > 0
)
```

This **filters the ratio output**, rather than turning `0/0` into 0%: services with zero or missing denominators **disappear** from this ratio query. Thus, any serious dashboard needs **companion panels/series** for `requests/s`, target presence, and missing data. Otherwise, filtering invalid series makes observability outages **invisible**.

### 13.2. Separating “Zero Traffic” from “No Telemetry”

- `sum(rate(http_requests_total[5m])) = 0` can indicate **zero observed rate** if the counter exists with fresh samples and valid definitions.
- A query returning **no series** can mean missing metrics, unmatched selectors, or lost scrapes—never conclude “no traffic.”
- `up == 0` typically means a target scrape **failed while the `up` series still exists**, distinct from `up` disappearing altogether.
- `absent_over_time(up{job="checkout"}[10m])` helps detect **absence of the `up` series over the window**, yet stays silent when `up=0` series exist; monitor both signals per infrastructure design.

```promql
absent_over_time(up{job="checkout"}[10m])
```

Job name and window are illustrative. Never treat a standalone `absent` expression as a substitute for application health or request traffic monitoring.

## 14. PromQL Tricks That Easily Mask Bugs: `clamp_min` and `or vector(0)`

### 14.1. Clamping the Denominator to a Tiny Number

An often misused pattern:

```promql
errors_per_second / clamp_min(requests_per_second, 0.001)
```

**This is a logical illustration only**, not a copy-pasteable query since `errors_per_second`/`requests_per_second` are conceptual names rather than declared metrics. When the true denominator is 0, clamping to `0.001` manufactures **a finite yet business-meaningless ratio**; if the numerator is positive, it explodes to huge numbers. When real denominators are tiny but positive, clamping **distorts the true ratio**.

Use clamping only when intentionally defining a metric **distinct from the true ratio**, with explicit rules and units—never to fake a valid SLI.

### 14.2. Zero Fallback for Absent Series

A common pattern when needing 0 for an uninitialized metric:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
or on (service)
(
  0 *
  sum by (service) (
    rate(http_requests_total{
      environment="prod"
    }[5m])
  )
)
```

This creates a **0 numerator** for services where the **total requests series is present** while the matching 5xx series is absent. **Valid only when instrumentation guarantees “no 5xx series” truly means 0 errors in the window.** When missing due to ingestion, scrapes, or filters, the fallback **masks telemetry loss**. It also **does not fix a zero denominator**; positive-denominator checks are still required before dividing.

Avoid `or vector(0)` blindly across multi-series labeled queries: it can inject unlabeled series or misalign group matching, hiding missing service series.

## 15. Loki: Absent Logs Do Not Mean Zero Failed Requests

LogQL counts matching log lines:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

The output is **log lines** containing `timeout` over 5 minutes, not **HTTP 5xx responses**. When zero log lines match, the query may return no series or behave per stream/query type; never interpret that as successful requests or a 0% error rate.

**Dangerous scenario:** a panel takes `timeout_logs` from Loki as numerator and `requests_total` from Prometheus as denominator and labels it `5xx rate`. One request can write 3 timeout lines, or none; log lines lack a default 1-to-1 correspondence with failed requests. Even with a positive denominator and finite division, **the metric is no longer an HTTP error-rate SLI**.

When log pipelines lag or drop lines, a `null` row after joining with Prometheus **must not be filled with 0** to report “no timeouts.” Inspect ingestion lag, `service_name` labels, query limits, retention, and independent metric sources.

## 16. Tempo: Sampled Traces Are Not a Complete Traffic Denominator

Tempo stores traces/spans. One trace can hold many spans; a request can lack a trace due to **sampling, retention, incomplete recording, or search caps**.

Illustrative TraceQL finding spans longer than 500 ms where instrumentation sets `service.name`:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Returning zero traces **does not** prove the app had **0 slow requests**. Finding 20 slow traces out of 100 sampled traces means **20%** describes only the observed matching sampled/searched set, not the system-wide slow-request ratio.

When joining Tempo tables with metrics for drilldown:
- One trace ID can pair with **multiple span rows**; never sum request counts after a 1:N join.
- A null duration or missing span does not automatically equal **0 ms**.
- Missing trace/span attributes can reflect instrumentation gaps rather than healthy dependencies.
- For traffic-wide latency SLIs, use metrics/histograms or sufficiently representative request data under a unified definition.

## 17. NaN and Inf in Grafana: From DataFrame to Panel

A non-finite value passes through multiple layers:

```mermaid
flowchart LR
    A["Datasource returns values/series"] --> B["Query response"]
    B --> C["Grafana data frames"]
    C --> D["Transformations / calculations"]
    D --> E["Field options / mappings / thresholds"]
    E --> F["Table / Stat / Time series"]
    F --> G["Viewer makes decision"]
    C -.-> H["Inspect to view fields, types, values"]
    D -.-> H
```

In some cases, backends return `NaN`/`Infinity`, which in JSON or plugins may surface as **null, strings, sentinel values, or errors**. Alternatively, a calculation inside Grafana can generate non-finite outputs at the transformation layer. Therefore, whenever a panel displays “No data,” “NaN,” or blanks, determine **where it originated**.

### 17.1. Layer-by-Layer Inspection Checklist

1. **Explore:** run raw queries; confirm whether series/rows, timestamps, and labels exist.
2. **Inspect → Query:** where available, inspect executed query, parameters, from/to, and data source responses/errors.
3. **Inspect → Data:** examine frames, fields, field types, and actual values as supported by your version.
4. **Preview transformations:** inspect inputs/outputs of Join, Add field from calculation, Reduce, and Filter.
5. **Field options:** ensure Unit, Min/Max, Decimals, Value mappings, and Thresholds do not conceal data states.
6. **Visualization:** test a Table to expose all fields before collapsing to a single-value Stat.
7. **Readback:** Save/reload dashboard; test `den=0`, `num=0`, missing, and stale timestamp cases.

Never change multiple settings at once; locate the **first step turning valid inputs into undefined** or the **first step masking missing data**.

## 18. Value Mappings, Thresholds, and Display: Do Not Paint the Unknown Green

In Grafana, **Value mappings** and **field overrides** help format special values. Depending on version, mappings may include a **Special** type for null/NaN/empty string or similar conditions. Never assume every form of Infinity is handled identically across all visualizations and plugins.

A clean table design:

| Field | Value | Presentation |
| --- | --- | --- |
| `error_rate_pct` | 2.50 | `2.50%`, apply grounded thresholds |
| `error_rate_pct` | 0.00; `data_status=OK` | `0.00%`, valid measurement |
| `error_rate_pct` | null; `data_status=ZERO_DENOMINATOR` | “No denominator,” **not 0%** |
| `error_rate_pct` | null; `data_status=NO_RECORDS` | “No data,” check telemetry |
| `error_rate_pct` | null; `data_status=MISSING_NUMERATOR` | “Missing error data” |
| `error_rate_pct` | null; `data_status=INVALID_COUNTS` | “Inconsistent data” |
| `last_seen` | Stale timestamp | Display sample age or stale indicator |

**Do not rely solely on a generic `null → No data` mapping** when you need to distinguish zero denominators, missing data, and invalid counts: display **`data_status` separately**.

### 18.1. Ratio Units: 0–1 Differs from 0–100

- Query returning `error_ratio = 0.025` means 2.5% → choose the percent formatter for **0–1** scale where supported.
- Query returning `error_rate_pct = 2.5` means 2.5% → choose **Percent (0–100)**.

Never multiply by 100 twice or attach a 0–100 unit to 0.025 so it renders as 0.025%. A `NaN` never becomes valid just because a percent formatter hides it visually.

### 18.2. Thresholds Must Pair with Validity Conditions

For example, an alert threshold `error_rate_pct >= 5` (illustrative) applies only when **`data_status=OK`** and the error rate is on the right numeric scale. If the denominator is null, a green panel from a default mapping misleads responders. Data quality may need a **dedicated Stat/Table/Alert** rather than just a color threshold.

## 19. Reduce, Last, and Non-Finite Values Over Time

Suppose a Time series contains:

| Time | Responses/s | 5xx/s | Error rate |
| --- | ---: | ---: | --- |
| 14:00 | 100 | 2 | 2% |
| 14:01 | 80 | 0 | 0% |
| 14:02 | 0 | 0 | Undefined |
| 14:03 | No sample | No sample | No data |
| 14:04 | 120 | 6 | 5% |

Using **Reduce → Last** can return the final `5%`; using **Last non-null** skips earlier undefined intervals in the summary number. That is not necessarily wrong if the question is “latest valid value,” yet it **does not prove telemetry was continuous** or that incidents vanished during gaps.

Specifically:

- **Mean of per-minute ratios** is not the 5-minute overall ratio when per-minute traffic differs.
- **Mean/Sum across NaN or Infinity** behaves differently across backends, transformations, and versions; never assume without testing.
- **Connect null values** in Time series draws a continuous line across missing intervals; that is purely visual and adds no real samples.
- **Fill null with zero** can fabricate fake 0% points.
- **Last non-null** on a series stale for 20 minutes cannot describe “current” health.

When reporting current status, show the **age of the last sample** or freshness alongside reduced values.

## 20. When Does `0/0` Occur in a Real Monitoring System?

A data-valid `0/0` can arise in several scenarios:

1. **New service receiving no traffic yet:** counter exists and is scraped, but has not incremented in the window.
2. **Service temporarily idle/drained:** counter shows 0 rate samples; verify whether expected or caused by a routing failure.
3. **Rarely hit route:** zero requests arrived for that route in 5 minutes, leaving the route's ratio without a denominator.
4. **Overly narrow region/tenant filter:** no matching requests in the filter, insufficient basis for an SLI.
5. **Empty time bucket:** bucket had zero events, or rollup recorded 0 counts.

In all five cases, **never call `0/0` equal to 0%**. Depending on the operational question, you can:
- Display “No observed traffic.”
- Flag “Insufficient samples” when responses are tiny.
- Show traffic over a wider window for context, **without swapping windows** in the primary ratio.
- Inspect routing, scrapes, error budgets, and independent observability signals.

**A filter returning no data** is not a `0/0` case if the data source **did not return two zeros**. Distinguishing the two cleanly is fundamental.

## 21. Case Study: Dashboard Shows “0% Errors” While Checkout Lost Telemetry

In a hypothetical scenario, after a deployment change, the checkout dashboard runs two queries:
- Query A returns `requests` by service from Prometheus.
- Query B returns 5xx error counts from a rollup or another source.

The designer joined both via **Join by field** and computed `errors_5xx / requests`. To avoid blank cells, a transformation/value mapping converted missing values and zero denominators to 0%. Result: `Checkout 5xx = 0%` stayed green for 10 minutes.

In reality, **the telemetry pipeline was broken**; Query A had no fresh checkout series, and Query B also lacked data. A few trailing values remained cached in a Stat. On-call responders trusted the green box to declare recovery without checking traffic or scrape health.

### 21.1. Layered Investigation

1. **Check time picker**: confirm the dashboard views the incident window, not a historical day.
2. **Disable mappings/zero-fills in a copy**: observe raw fields are absent or null.
3. **Inspect Query A/B individually**: check available series/rows, labels, sample timestamps, and data source errors.
4. **Check scrape/ingest metrics**: distinguish `up=0`, absent `up` series, and true 0 traffic rate with fresh samples.
5. **Check join keys**: aligned on `environment, service, region, window`, or multiplying/dropping rows?
6. **Recompute guarded ratio**: publish `error_rate_pct` only when denominator is positive, data is valid, and numerator does not exceed denominator.
7. **Add `data_status` and freshness columns**: show “No telemetry” or “Insufficient data” per verified sources, never auto-generating 0%.
8. **Cross-check independent sources**: gateway metrics, Loki access logs, Tempo traces (if present), and synthetic probe requests; never treat absent logs/traces as proof of zero errors.
9. **Verify after fix:** once valid traffic and 5xx counts resume, the ratio drops to 0% only when numerator is truly 0; while pipelines remain broken, alert states must reflect the gap.

**Lesson:** handling zero denominators is not “how to stop division from throwing errors.” It is **preserving the truth about data completeness and interpretability** across data source, join, calculation, and visualization layers.

## 22. Alerting and Reporting: No Data/Error Is a Separate Decision

A dashboard Table can use mappings to state “No denominator,” whereas **Grafana-managed alerting** requires explicit policies for:
- Error measurements breaching SLOs or thresholds.
- **No Data** when a rule receives no results.
- **Error** when a data source/query fails.
- **Zero traffic** or **stale telemetry** cases carrying special operational meaning.

Rule handling of No Data/Error depends on version and configuration—such as firing a specific alert state, preserving previous state, or acting per organizational policy. **Never assume dashboard panel settings automatically carry over to alert rules.**

Operational decision logic:

```text
IF telemetry is unavailable OR data is stale:
    report observability/data-quality problem
ELSE IF denominator is 0:
    report "no observed traffic"; evaluate expected traffic separately
ELSE IF numerator is invalid or larger than denominator:
    report invalid measurements
ELSE:
    calculate ratio; compare against service-specific SLO/threshold
```

This flow is an **inspection model**, not Grafana Alerting syntax. When implementing, design **multiple signals/rules** if needed; test against zero denominators, empty series, and data source errors. Avoid defaulting to “No data = OK” in monitoring systems where lost telemetry must be detected.

## 23. Guided Hands-On Lab in Grafana

Run on a dashboard you are **authorized to edit** or a practice copy. Metric names, tables, and thresholds are hypothetical; never modify or fabricate production sources without authorization.

### Step 1 — Read the Sample Table and Classify Manually

Use Section 5's six-service table. Do not divide yet: write the right `data_status` for each row. Confirm:
- Checkout: `100 / 4000 = 2.5%`.
- Catalog: `0 / 900 = 0%`.
- Preview: `0 / 0` undefined.
- Billing: no row → cannot be called `0/0`.
- Payments: `3 / 0` inconsistent.
- Worker: `null / 200` insufficient error data.

### Step 2 — Test SQL with NULLIF and CASE

If a demo PostgreSQL source exists, use an equivalent table and test both expressions from Section 8. Record the difference between **`NULLIF`** merely blocking division by 0 and **`CASE`** validating bounds. Test a row with `errors_5xx=120, requests=100`.

### Step 3 — Display Data Table and Status

In a Table panel, display `service, requests, errors_5xx, error_rate_pct, data_status`. Set unit **Percent (0–100)** if the query multiplied by 100. Do not hide `data_status` or `requests` to leave only one colored column.

### Step 4 — Test Join and Calculation

Create two queries returning counts by service (or use simulated data). Join with `Join by field` in the lab copy and inspect a row missing B. Observe `null`, row counts before/after join, field names, and types. Test **Add field from calculation → Binary operation** to observe behavior when `requests=0`; **never treat non-finite results as valid ratios**.

### Step 5 — Test PromQL in Explore

On available real metrics, run Section 13's numerator and denominator **separately**, then the ratio. If a service lacks a 5xx series or traffic, note whether output is **0**, **empty vector**, **NaN/Inf**, or an error. Test the positive-denominator-filtered query only alongside a denominator panel, noting that invalid services disappear from the ratio query.

### Step 6 — Check Completeness and Freshness

Cross-check sample timestamps, `up`/scrape health, expected service inventory, and ingest lag. If a query uses **Last non-null**, check whether stale values render as current state.

### Step 7 — Test Mappings and Thresholds

Configure mappings or descriptive columns for “No denominator” / “Missing data” within version capabilities while keeping **`data_status`** explicit. Test thresholds on `error_rate_pct` only when `OK`. Confirm no missing row turns green as 0%.

### Step 8 — Cross-Check Loki and Tempo If Available

Open Explore Loki with matching service/time range for supporting logs, then Tempo traces if real IDs exist. Never use log line counts or sampled span counts as HTTP request denominators. If lacking access or sources, record the limitation and verify via appropriate metrics/SQL.

### Step 9 — Save, Reload, and Regression Test

Save the dashboard per permissions; for provisioning/Git-managed dashboards, update the source per workflow or save a copy. Reload and test `0/x`, `0/0`, `x/0`, null, No data, stale, and invalid count cases, verifying URLs and data links keep the right scope.

## 24. Pitfalls and Safer Practices

| Approach or Symptom | Risk | Better Practice |
| --- | --- | --- |
| Unconditional `COALESCE(ratio, 0)` | Zero denominator, null, or missing data turns into **0%** | Return NULL + `data_status`; fallback only under a data contract |
| `errors / clamp_min(requests, epsilon)` | Finite yet wrong ratio, can explode | Filter/flag invalid denominators |
| `or vector(0)` on every missing series | Unlabeled series or masked telemetry loss | Use zero fallback only when instrumentation confirms meaning |
| Value mapping `null → 0` | Hides missing and inconsistent data | Display undefined / No data |
| Filter out all `NaN/Inf` rows from table | Loses entities suffering data defects | Keep a dedicated data-quality table or status column |
| Rely solely on `Last non-null` reducer | Clings to stale, unrepresentative values | Display sample age and enforce freshness policy |
| Conclude idle service from 0 denominator | Traffic may be blocked or scrapes lost | Check router/gateway, telemetry, and independent signals |
| `INNER JOIN` drops rows missing numerator | Dashboard shrinks service list despite gaps | Use OUTER/expected inventory and inspect mismatches |
| Join service-level errors onto each region | Fanout; distorted regional ratios | Aggregate/join at matching grain or abandon allocation |
| Average regional error ratios | Wrong overall ratio due to uneven traffic | Sum numerators / sum denominators |
| Mix 5xx count/5m with requests count/1h | Window-mismatched ratio | Unify time ranges and windows |
| 0–100 percent unit on 0–1 ratio | Rendered 100× too small | Pick right formatter or multiply by 100 in query |
| Treat Loki log count as failed requests | One request emits multiple logs or drops logs | Use request-level metrics with verified coverage |
| Treat sampled trace count as all requests | Sampling and search limits | Use traces for targeted investigation, not SLIs |
| Use panel thresholds as No Data alerts | No independent evaluation or notifications | Build independent Grafana Alerting rules |
| Check only ratio without denominator column | Easy to misjudge confidence and impact | Show count, sample/coverage, time window |

## 25. Checklist and Self-Assessment Questions

### 25.1. Checklist

- [ ] Know **what numerator and denominator measure**, including grain, scope, and time window.
- [ ] Join keys on both sides have **complete dimensions and uniqueness** to avoid row multiplication.
- [ ] Understand differences among **0, null, No data, NaN, ±Inf, and query error**.
- [ ] Zero numerator over positive denominator displays as **0%** when data is valid.
- [ ] Zero or missing denominators **never silently turn into 0%**.
- [ ] `errors > requests`, negative counts, and stale data are surfaced.
- [ ] Overall ratio is **sum of numerators / sum of denominators**, not unweighted mean of ratios.
- [ ] SQL uses `NULLIF`/`CASE` appropriately with **`data_status`/coverage** where needed.
- [ ] PromQL does not use `clamp_min` or zero fallbacks to mask missing samples.
- [ ] If filtering out zero-denominator ratios, **excluded services** remain visible elsewhere.
- [ ] Verify `rate()` actually has samples in the window rather than confusing empty vectors with 0 rate.
- [ ] Never count **log lines** or **sampled spans** as requests without a proven basis.
- [ ] Checked **Inspect, Explore, DataFrame types, and transformation order**.
- [ ] Units and thresholds align to the exact **0–1 or 0–100 scale**.
- [ ] Mappings, reducers, and styling never make **No data** look healthy.
- [ ] Grafana Alerting No Data/Error policies verified independently of visualization.
- [ ] After Save/reload/provisioning, edge cases keep consistent results and labels.

### 25.2. Questions

**Question 1 — Math and semantics:** Why can `0/900` represent a 0% error ratio while `0/0` must be treated as undefined? How does a non-existent row differ from `0/0`?

**Question 2 — SQL:** What error does `NULLIF(requests,0)` prevent? Why can `COALESCE(errors_5xx/NULLIF(requests,0),0)` cause wrong conclusions?

**Question 3 — PromQL:** One service has `rate(all_requests)=0` and `rate(5xx)=0`, while another lacks an `all_requests` series altogether. Are these two cases identical? What evidence distinguishes them?

**Question 4 — Join:** Query A is by `service,region`, Query B is by `service`. Why can per-region ratios after joining on `service` be wrong even when both A and B hold accurate counts?

**Question 5 — Non-finite values:** A Stat shows Infinity while a SQL Table reports a division-by-zero query error. Is there a contradiction? Explain the difference between float/PromQL math and PostgreSQL division errors.

**Question 6 — Operations:** A table shows catalog `0/900`, preview `0/0`, billing no rows, payments `3/0`. Assign corresponding `data_status` labels and state **which service has valid evidence to display 0%**.

### 25.3. Guided Answers

- **1:** `0/900` has a positive denominator, making 0% valid; `0/0` is mathematically undefined; **no rows** means no pair of values exists to divide, not two zeros.
- **2:** `NULLIF` turns a 0 denominator into NULL to prevent division-by-zero crashes. `COALESCE(...,0)` hides missing denominators, missing numerators, and invalid counts behind 0%.
- **3:** “Rate 0 with fresh series” differs from “no series”; inspect timestamps, `up`, selectors, scrape/ingest health, and source coverage.
- **4:** B is not broken down by region. B's errors repeat across regions; regional ratios cannot be inferred from service-level totals.
- **5:** Different arithmetic layers follow different semantics: floating-point division in PromQL can return Inf/NaN, whereas PostgreSQL numeric/integer types can raise a division-by-zero error. Guard at the layer where division runs.
- **6:** Catalog = `OK` and **0%** if telemetry is valid; preview = `ZERO_DENOMINATOR`; billing = `NO_RECORDS`; payments = `INVALID_COUNTS`. Only catalog has a positive denominator and zero errors.

**Key takeaway:** **a zero denominator, null, or absent data is a state that requires explanation**, not a value to color green. Compute ratios only when **grain, scope, time, completeness, and denominator validity** hold. In Grafana, guard calculations at the source when possible, preserve data-quality states in tables, and use Explore/Inspect to verify displayed values remain meaningful before acting on them.
