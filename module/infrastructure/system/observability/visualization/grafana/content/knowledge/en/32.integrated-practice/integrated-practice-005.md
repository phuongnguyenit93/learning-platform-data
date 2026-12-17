# Joining Metrics with Different Units and Verifying Each Calculation Step

## 1. Lab Objective

In the **Integrated Practice** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners build a dashboard to evaluate service health using multiple Prometheus metrics, then present and verify results in Grafana. Metrics can represent completely different quantities: request throughput in requests/second, error ratio in percent, latency in milliseconds, CPU utilization in percent, memory capacity in bytes, or connection counts.

When combining metrics on one dashboard, it is essential to **preserve the exact meaning and unit of every quantity**. You cannot directly add `250 requests/s + 420 ms + 65% CPU` to create a meaningful total. You must identify the target quantity, check the dimensionality of each input, convert units if needed, and verify every intermediate step.

This lab uses the `checkout` service scenario in the `lab` environment. Learners will:

1. Distinguish raw metrics, derived metrics, display units, and physical dimensions.
2. Determine which metrics can be validly added, divided, or compared.
3. Calculate request rate and error rate from Prometheus counters.
4. Calculate error ratio (%) from two rates sharing the same unit.
5. Calculate p95 latency from histograms and convert seconds to milliseconds properly.
6. Calculate CPU utilization and memory utilization as percentages.
7. Cross-check every formula against sample values by hand.
8. Verify label population, time windows, vector matching, and missing-data edge cases.
9. Use Grafana panels, expressions, transformations, and units to present results.
10. Verify using Explore, Query Inspector, Stat/Table, and dashboard time range.
11. Complete an integrated lab recording expected/actual values and identifying discrepancies.
12. Deliver operational conclusions with caveats, never letting an aggregate index mask component metrics.

**Final outcome:** a dashboard displaying request rate, error ratio, p95 latency, CPU, and memory side by side; every derived calculation has an explicit formula, unit, population, and verification method.

## 2. Dimensions, Units, and Valid Operations

Before writing PromQL or adding panels, identify **what quantity is being measured**. A unit expresses a quantity; dimension describes its physical or logical nature.

### 2.1. Distinguishing Concepts

| Concept | Example | Meaning |
|---|---|---|
| Quantity | Request throughput | Requests recorded by the metric per unit time |
| Dimension | Requests/time | Fundamental nature of request rate |
| Unit | `requests/s` | Specific representation |
| Numeric value | `250` | Meaningful only once quantity and unit are known |
| Unit formatter | `req/s` in Grafana | How the panel visually displays the value |
| Numeric conversion | `0.42 s × 1000` | Scales the numeric value and unit to `420 ms` |

**A unit formatter never fixes a broken formula.** If a query returns `0.42` seconds while the panel unit is set to milliseconds, Grafana renders `0.42 ms`, distorting its meaning. Either convert the number to `420` before assigning `ms`, or keep `0.42` and assign seconds.

### 2.2. Dimensional Verification Rules

| Operation | Requirement | Valid Example |
|---|---|---|
| Addition / subtraction | Same dimension and compatible population/time semantics | `250 req/s - 5 req/s = 245 req/s` |
| Multiply by dimensionless constant | Preserves metric dimension | `0.42 s × 1000 = 420 ms` |
| Divide two quantities of same dimension | Result is dimensionless | `5 req/s ÷ 250 req/s = 0.02` |
| Divide quantities of different dimensions | Produces a new derived quantity that must be explained | `bytes ÷ seconds = bytes/s` |
| Compare against threshold | Threshold must share exact unit and semantics | `p95_ms > 500 ms` |
| Sum percentages | Valid only when representing disjoint parts of one shared total under the same definition | Share of each group within one population |

### 2.3. Invalid Calculations

Never add directly:

- `requests/s + milliseconds`
- `CPU percent + bytes`
- `error ratio + p95 latency`
- `free memory bytes + memory utilization percent`

Never compare a threshold `500` against a value whose unit (seconds vs. milliseconds) is unverified. Never sum CPU percentages across hosts and call the result average CPU utilization; clarify whether you want an unweighted average, weighted average, or total cores consumed.

### 2.4. Same Unit Does Not Guarantee Same Meaning

Two metrics sharing unit `requests/s` still cannot be compared directly if:

- One measures all traffic and the other measures one route.
- One filters `environment="lab"` and the other `environment="production"`.
- One is a 1-minute rate and the other a 5-minute rate.
- One counts incoming requests and the other completed requests.
- One counts retries as new requests and the other excludes retries.

Thus checking dimensions is only step one; you must also check **scope, population, window, and semantics**.

## 3. Lab Context and Reference Dataset

### 3.1. Scenario

The SRE team monitors service `checkout` and needs to answer:

- How many requests per second is the service receiving?
- What is the HTTP 5xx error ratio?
- Within what duration are 95% of requests processed?
- What percentages of CPU and memory are in use?
- When indicators degrade together, is there evidence for deeper investigation?

### 3.2. Fixed Scope

| Property | Lab Value |
|---|---|
| Service | `checkout` |
| Environment | `lab` |
| Dashboard range | Absolute range 10:00–10:15, 2026-12-08 |
| Rate window | 5 minutes |
| Prometheus scrape interval | 15 seconds (lab assumption) |
| CPU target | Node serving checkout workload |
| Memory target | Same node as CPU sample |
| Histogram | Classic histogram `http_request_duration_seconds_bucket` |

These values are simulated data for hand verification. In real systems, inspect label names, scrape intervals, retention, and metric schemas from the target environment.

### 3.3. Reference Values at a Single Timestamp

| Metric | Sample Value | Unit |
|---|---:|---|
| Total request rate | 250 | requests/s |
| HTTP 5xx rate | 5 | requests/s |
| p95 request duration | 0.420 | seconds |
| Average CPU idle fraction | 0.35 | ratio, 0 to 1 |
| Memory total | 16 | GiB |
| Memory available | 4 | GiB |

From these figures, we expect:

- Error ratio: `5 / 250 × 100 = 2%`.
- p95 latency: `0.420 × 1000 = 420 ms`.
- CPU utilization: `(1 - 0.35) × 100 = 65%`.
- Memory utilization: `(1 - 4 / 16) × 100 = 75%`.

These numbers serve as the **answer key for the synthetic dataset**, not default SLO thresholds for real services.

## 4. Standardizing Units Before Building the Dashboard

### 4.1. Recommended Unit Table

| Quantity | Common Source Metric | Standard Dashboard Unit | Notes |
|---|---|---|---|
| Request rate | Counter `http_requests_total` via `rate()` | `req/s` | Rate, not cumulative counter total |
| Error rate | 5xx counter via `rate()` | `req/s` | Same population/window as total |
| Error ratio | Error rate / total rate | `%` | Dimensionless prior to multiplying by 100 |
| Latency p95 | Histogram bucket `_seconds_bucket` | `ms` or `s` | Convert once only |
| CPU utilization | Idle CPU fraction | `%` | Derived from 0–1 ratio |
| Memory utilization | Available/total bytes | `%` | Numerator/denominator both in bytes |
| Memory available | `node_memory_MemAvailable_bytes` | `GiB` or `bytes` | Document base-1024 factor |

### 4.2. SI vs. Binary Units

For bytes:

- `1 kB = 1000 bytes`.
- `1 KiB = 1024 bytes`.
- `1 MB = 1,000,000 bytes`.
- `1 MiB = 1,048,576 bytes`.
- `1 GiB = 1,073,741,824 bytes`.

If a query converts bytes to GiB, divide by `1024^3` (`1073741824`). If using Grafana's `bytes` unit formatter, keep raw bytes and let the formatter choose prefixes; never divide in the query and still apply the `bytes` formatter to numbers already scaled to GiB.

### 4.3. Percentages: 0–1 Ratio or 0–100 Percent?

For example, `0.02` equals a 2% ratio. Two valid options exist:

1. Keep query returning `0.02` and use unit **Percent (0.0–1.0)** so the formatter shows `2%`.
2. Multiply query by `100`, returning `2`, and use unit **Percent (0–100)**.

Never multiply by 100 and then pick a formatter that scales by 100 a second time. When documenting JSON/Inspector outputs, note explicitly whether the raw query returns ratio or percent.

### 4.4. Seconds and Milliseconds

`0.420 seconds = 420 milliseconds`. Pick one consistent approach:

- Query returns seconds; panel unit is seconds.
- Query multiplies by `1000` returning milliseconds; panel unit is milliseconds.

Never multiply by `1000` in the query while also adding a transformation that multiplies by `1000`.

## 5. Step-by-Step Practice and Verification Workflow

Every dashboard calculation must define four elements:

1. **Input:** source metric, labels, data source, and time window.
2. **Formula:** expression, operators, aggregation, and vector matching.
3. **Expected intermediate:** independently verifiable intermediate value.
4. **Output:** final value, unit, and presentation.

### 5.1. Order of Work

~~~mermaid
flowchart TD
    A[Lock scope and time range] --> B[Verify source metrics]
    B --> C[Check units and semantics]
    C --> D[Write query for each input]
    D --> E[Check intermediate values in Explore]
    E --> F[Write derived calculation]
    F --> G[Verify output and unit]
    G --> H[Add to panel and dashboard]
    H --> I[Regression test and record evidence]
~~~

### 5.2. Dual-Path Verification

- **Arithmetic path:** plug sample numbers into hand math to verify the formula.
- **Data path:** execute queries in Explore/Inspector with exact time range, labels, and data source to verify real data.

Both paths must agree. A correct formula fed wrong-scoped inputs yields bad output. An accurate query paired with the wrong panel formatter displays bad numbers.

### 5.3. Do Not Mix Asynchronous Samples

When evaluating metrics together:

- Use the same dashboard time range and timezone.
- Document each query's rate window.
- Ensure series are evaluated at aligned timestamps.
- For histograms and counters, maintain compatible scrape/ingestion coverage.
- Never stitch numbers from different timestamps and present them as one system state.

### 5.4. Intermediate Calculation Audit Template

| Step | Input | Operation | Expected | Unit |
|---|---|---|---:|---|
| A | Total requests counter | `rate(counter[5m])` then `sum` | 250 | req/s |
| B | 5xx counter | `rate(counter[5m])` then `sum` | 5 | req/s |
| C | A and B | `100 × B / A` | 2 | % |
| D | Histogram buckets | `histogram_quantile(0.95, ...)` | 0.420 | s |
| E | D | `D × 1000` | 420 | ms |
| F | CPU idle | `100 × (1 - idle)` | 65 | % |
| G | Memory total/available | `100 × (1 - available/total)` | 75 | % |

If any step misses expected values, stop at that step to check source, population, window, and formula before proceeding.

## 6. Calculating Request Rate and HTTP 5xx Rate

### 6.1. Counters and Rates

Counters increase monotonically over time, e.g.:

`http_requests_total`

Never use a raw counter directly as request rate. `rate()` calculates the average per-second growth rate over a window.

### 6.2. Query A — Total Request Rate

~~~promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

Meaning:

- `rate(...[5m])`: requests per second over a 5-minute window.
- `sum(...)`: sums series strictly within `checkout`/`lab`.
- Output unit: `requests/s`.

### 6.3. Query B — HTTP 5xx Rate

~~~promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab",
    status=~"5.."
  }[5m])
)
~~~

This query assumes the metric has a `status` label holding HTTP codes like `500`, `502`, etc. If your schema uses `status_code`, `code`, or another key, adjust to match the real metric.

### 6.4. Verifying A and B

Expected from dataset:

| Query | Result | Unit |
|---|---:|---|
| A — Total request rate | 250 | req/s |
| B — 5xx request rate | 5 | req/s |

Verify:

- B must not exceed A when both share the same population and 5xx statuses are a subset of total requests.
- A and B use the same time window, service, environment, and scrape coverage.
- Duplicate series from replica/duplicate scrapes are not double-summed.
- Necessary tenant/cluster labels are not dropped in multi-tenant setups.

If B exceeds A, stop immediately: total query may have filtered out series, 5xx query may be double-counting, or the two metrics have mismatched semantics.

## 7. Calculating Error Ratio from Two Same-Unit Rates

This is the first key derived metric join: both numerator and denominator are in requests/second, so their ratio is dimensionless.

### 7.1. Formula

`Error ratio (%) = 100 × (HTTP 5xx rate / Total request rate)`

With sample values:

`100 × (5 req/s ÷ 250 req/s) = 2%`

`req/s` cancels out between numerator and denominator; the result is a dimensionless ratio expressed as a percentage.

### 7.2. Query C — Error Ratio

~~~promql
100 *
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

Numeric output is `2`, so select panel unit **Percent (0–100)**.

### 7.3. Step-by-Step Verification

| Step | Value | Unit |
|---|---:|---|
| A — total rate | 250 | req/s |
| B — 5xx rate | 5 | req/s |
| B / A | 0.02 | ratio |
| 100 × B / A | 2 | % |

Do not look only at Panel C. Run A and B independently in Explore, record their values, time windows, and labels, and then cross-check C.

### 7.4. Mandatory Conditions

- Numerator is a strict subset of denominator.
- Same service, environment, tenant, cluster, and route scope (if filtered).
- Same counter semantics and rate window.
- Same scrape/ingestion coverage.
- Never include error requests from outside the population while omitting successful requests from the denominator.

### 7.5. When Total Rate Is Zero or Series Are Absent

When the denominator equals `0`, division is undefined; when denominator series are missing, the query returns empty results. Never use `clamp_min(denominator, 1)` to force a `0%` result, because that fabricates healthy status during zero traffic.

The panel should render **No data/Unavailable** or an explicit indeterminate state. Displaying `0%` requires proof of a positive denominator and zero numerator in the same scope.

### 7.6. Error Rate vs. Error Ratio

| Metric | Sample Value | Unit |
|---|---:|---|
| 5xx rate | 5 | req/s |
| 5xx ratio | 2 | % |

Never title a panel `Error rate (%)` if the query returns `req/s`. Use unambiguous titles like `HTTP 5xx rate (req/s)` or `HTTP 5xx ratio (%)`.

## 8. Calculating p95 Latency and Converting Seconds to Milliseconds

Latency histograms store cumulative buckets. `histogram_quantile()` estimates a quantile from bucket rates; it does not take an average or simply pick the 95th bucket.

### 8.1. p95 Query from Classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="lab"
    }[5m])
  )
)
~~~

With classic histogram metrics, `le` must be retained in the aggregation so the quantile function works. To compute p95 per route, use `sum by (route, le)` and verify route labels share the same population.

### 8.2. Bucket Interpolation Check Example

Suppose bucket rates in the same window are:

| Bucket `le` (s) | Cumulative rate (req/s) |
|---:|---:|
| 0.20 | 210 |
| 0.52 | 250 |
| +Inf | 250 |

Total observation rate is `250 req/s`. Target p95 rank:

`0.95 × 250 = 237.5 observations/s`

This falls between the `0.20 s` bucket (210) and `0.52 s` bucket (250). Linear interpolation:

`0.20 + ((237.5 - 210) / (250 - 210)) × (0.52 - 0.20)`

`= 0.20 + (27.5 / 40) × 0.32 = 0.42 s`

This illustrates classic histogram approximation, not an exact percentile over raw individual requests.

### 8.3. Converting Seconds to Milliseconds

`0.42 s × 1000 ms/s = 420 ms`

Two valid approaches:

**Method A — keep seconds**

- Query returns `0.42`.
- Panel unit: seconds.
- Title: `Checkout p95 latency (s)`.

**Method B — scale numerically to milliseconds**

~~~promql
1000 *
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="lab"
    }[5m])
  )
)
~~~

- Query returns `420`.
- Panel unit: milliseconds (`ms`).
- Title: `Checkout p95 latency (ms)`.

Choose one approach; never apply both.

### 8.4. Common Mismatch Checks

- Query multiplied by 1000 while panel unit remains seconds.
- Query returns seconds while panel unit is set to milliseconds without scaling.
- Applying `avg()` to bucket values instead of `histogram_quantile()`.
- Dropping the `le` label during aggregation.
- Accidentally mixing out-of-scope routes/instances.
- Averaging per-instance p95s and claiming it is fleet-wide p95.
- Insufficient bucket samples or histogram not scraped in the time range.

**Note:** fleet-wide p95 should be computed by aggregating compatible bucket rates first and calling `histogram_quantile()` once. Histograms must share compatible bucket boundaries when aggregated. Averaging individual node quantiles does not equal the quantile of the combined requests.

## 9. Calculating CPU Utilization Percentage

CPU metrics are typically counters of cumulative CPU time per core/mode. `rate()` converts them into CPU seconds per second; from that, idle fraction and utilization can be calculated.

### 9.1. Querying CPU Idle Fraction

~~~promql
avg by (instance) (
  rate(node_cpu_seconds_total{
    job="node",
    mode="idle"
  }[5m])
)
~~~

With Node Exporter, each CPU/core has series per mode. `avg by (instance)` averages the idle fraction across all cores of an instance.

### 9.2. Querying CPU Utilization Percent

~~~promql
100 * (
  1 -
  avg by (instance) (
    rate(node_cpu_seconds_total{
      job="node",
      mode="idle"
    }[5m])
  )
)
~~~

Output is busy CPU percentage by this definition, roughly spanning `0–100`.

### 9.3. Hand Calculation

CPU idle fraction = `0.35`:

`CPU utilization = (1 - 0.35) × 100 = 65%`

| Step | Value | Unit |
|---|---:|---|
| Average idle fraction | 0.35 | ratio |
| Busy fraction | 1 - 0.35 = 0.65 | ratio |
| CPU utilization | 0.65 × 100 = 65 | % |

### 9.4. Do Not Confuse CPU Cores with CPU Percent

For example, `rate(process_cpu_seconds_total[5m])` expresses CPU cores consumed (CPU-seconds/second), not a percentage. If a process consumes `1.5` cores on a 4-core host, utilization under that basis is `37.5%`; you must know CPU capacity and scope.

Never assign percent unit to a cores metric without converting it. If the dashboard measures container CPU quota usage, use the container's quota/limit as the denominator instead of host core count.

### 9.5. Verify Population

- `mode="idle"` exists with accurate `job`/`instance` labels.
- Series cover all cores on the instance.
- Never `avg` across heterogeneous hosts if weighted utilization over total CPU capacity is needed.
- Same time window and scrape coverage.
- Panel clearly states per-instance vs. aggregate scope.

## 10. Calculating Memory Utilization and Capacity

Memory can be displayed in bytes/GiB or utilization percent. These two views complement rather than replace each other.

### 10.1. Memory Utilization Query

~~~promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{
    job="node",
    instance="checkout-node-01"
  }
  /
  node_memory_MemTotal_bytes{
    job="node",
    instance="checkout-node-01"
  }
)
~~~

Both numerator and denominator are in bytes; the ratio is dimensionless, multiplied by 100 for percent.

### 10.2. Hand Calculation

Memory total = `16 GiB`; available = `4 GiB`:

`Memory utilization = (1 - 4 / 16) × 100 = 75%`

| Step | Value | Unit |
|---|---:|---|
| Available / total | 4 / 16 = 0.25 | ratio |
| Used fraction | 1 - 0.25 = 0.75 | ratio |
| Utilization | 0.75 × 100 = 75 | % |

### 10.3. Available vs. Free

On Linux, `MemAvailable` estimates memory allocatable to workloads without significant swapping; it differs from `MemFree`. Using `MemFree` instead of `MemAvailable` can exaggerate memory pressure on dashboards. Thus `1 - MemAvailable / MemTotal` is an utilization estimate by this definition, not a direct measure of every memory allocation type.

### 10.4. GiB Display

If the query preserves raw bytes, select Grafana's `bytes` unit so the formatter auto-scales KiB/MiB/GiB. If the query divides by `1073741824`, set title/unit to GiB and never let a formatter treat that number as bytes again.

### 10.5. Condition Checks

- Memory total must exceed `0`.
- Available and total share the same instance/tenant/time.
- Metric schema matches the exporter/OS.
- Never take available from one node and total from another.
- For container memory limits, never use host memory as the denominator when asking about container utilization.

## 11. Summary Table of Inputs and Outputs

Once queries are complete, the lab dashboard matches this reference table:

| Metric | Formula | Expected | Unit |
|---|---|---:|---|
| Total request rate | `sum(rate(http_requests_total[5m]))` | 250 | req/s |
| HTTP 5xx rate | `sum(rate(http_requests_total{status=~"5.."}[5m]))` | 5 | req/s |
| HTTP 5xx ratio | `100 × 5xx rate / total rate` | 2 | % |
| p95 latency | `histogram_quantile(0.95, ...)` | 0.420 | s |
| p95 latency (converted) | `p95_seconds × 1000` | 420 | ms |
| CPU utilization | `100 × (1 - idle_fraction)` | 65 | % |
| Memory utilization | `100 × (1 - available / total)` | 75 | % |

Short formulas in the table summarize logic; they do not replace the full selectors, labels, and aggregations shown above.

### 11.1. Consistency Checks

- Error rate `5 req/s` is a fraction of `250 req/s`; ratio must stay within `0–100%` for valid populations.
- p95 seconds and p95 milliseconds must represent the same quantile and time window.
- CPU idle fraction `0.35` must correspond to `65%` CPU utilization.
- Available memory `4/16 GiB` must correspond to `75%` utilization.
- Never combine numbers from disparate timestamps into a single "current status" row.

### 11.2. Direct Metrics vs. Derived Metrics

| Kind | Example | Caution |
|---|---|---|
| Raw counter/gauge | `http_requests_total`, `MemAvailable` | Has native semantics and unit |
| Rate | `rate(http_requests_total[5m])` | Window-dependent |
| Ratio | Error rate / total rate | Requires matching populations |
| Quantile | `histogram_quantile(0.95, ...)` | Estimated from buckets |
| Converted value | p95 × 1000 | Same quantity, new unit |
| Aggregated value | `sum by (...)` or `avg by (...)` | Must choose valid aggregation meaning |

## 12. Combining Queries Using Grafana Expressions

Two common ways exist to compute derived metrics:

- Write the entire calculation inside one PromQL expression.
- Split queries into targets A/B and combine responses with **Grafana Math expressions**.

For critical calculations, prefer expressions that are easy to inspect and runnable standalone in Explore. Expressions are handy when reusing targets, though you must check label matching and timestamps.

### 12.1. Create Two Query Targets

In a Time series or Stat panel:

**Query A — total request rate**

~~~promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

**Query B — HTTP 5xx rate**

~~~promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="lab",
    status=~"5.."
  }[5m])
)
~~~

Assign Ref IDs `A` and `B` respectively.

### 12.2. Create Math Expression C

In Grafana Expressions, create query `C` with:

~~~text
$B / $A * 100
~~~

Expected: `5 / 250 × 100 = 2`. Set unit **Percent (0–100)** and title `HTTP 5xx ratio`.

### 12.3. When Vector Labels Do Not Match

If A groups by `service` while B groups by `service, route`, vector matching may fail to align or yield a different result set. Check:

- Do A and B carry the exact same required label keys?
- Are there duplicate series or differing cardinalities?
- Should both be aggregated to identical dimensions before dividing?
- Are timestamps/steps aligned across both targets?

For a single-service `checkout` dashboard, summing both to scalar totals works as shown. If grouping per service, preserve `service` identically in A and B. Never strip labels arbitrarily just to make an expression run.

### 12.4. Math Expression Converting Seconds to Milliseconds

If Query D returns p95 seconds:

~~~text
$D * 1000
~~~

Set the new expression's unit to milliseconds. Do not alter Query D if another panel reuses its seconds value.

### 12.5. Verifying Expressions

| Ref ID | Content | Expected | Unit |
|---|---|---:|---|
| A | Total request rate | 250 | req/s |
| B | 5xx rate | 5 | req/s |
| C | `$B / $A * 100` | 2 | % |
| D | p95 histogram | 0.420 | s |
| E | `$D * 1000` | 420 | ms |

Hide Queries A/B from rendering if only C/E should display, yet keep them inspectable in the editor/Inspector. Never delete input targets and lose auditability of the calculation.

## 13. Transformations: When to Use Them and When Not To

Transformations manipulate **data frames after queries return data**. They help join tables, rename/reorder fields, or compute simple column arithmetic. They never replace unit definitions inside queries and cannot fix broken source metric semantics.

### 13.1. Distinguishing Three Layers

| Layer | Example | Responsibility |
|---|---|---|
| PromQL | `100 * error_rate / total_rate` | Computes on backend data |
| Grafana Expression | `$B / $A * 100` | Combines query results/series |
| Transformation | Join, Organize fields, Add field from calculation | Reshapes data frames for display |

Avoid burying core calculations in long transformation chains when PromQL or recording rules express them cleanly. Transformations shine when assembling summary tables from already-verified sources.

### 13.2. Summary Table Example

Suppose verified queries exist:

| Query | Fields |
|---|---|
| A | `service`, `request_rate_req_s` |
| B | `service`, `error_ratio_percent` |
| C | `service`, `p95_latency_ms` |
| D | `service`, `cpu_utilization_percent` |

Use Join by field on `service`, then Organize fields to render:

| Service | Request rate (req/s) | 5xx ratio (%) | p95 (ms) | CPU (%) |
|---|---:|---:|---:|---:|
| checkout | 250 | 2 | 420 | 65 |

Each column keeps its own unit. Placing them side by side in a table does not make the columns addable.

### 13.3. Join by Field

Before joining:

- Each frame has exactly one row/series per expected service.
- Field `service` exists in every frame with the same data type.
- No duplicate keys multiply rows.
- Queries share the same time window or explicitly defined sample semantics.

If joining by timestamp, account for query steps and timestamp skew. Two series with slightly offset timestamps will not match.

### 13.4. Add Field from Calculation

This transformation derives new fields from existing fields in the same frame. Use it only when inputs have compatible semantics:

- `error_rate_req_s / total_rate_req_s` yields a ratio.
- `p95_seconds * 1000` yields milliseconds.

Never create a `health_total` field by adding request rate, latency, and CPU percent. If a calculation spans multiple frames, verify join/alignment first.

### 13.5. Inspect Before and After Transformations

In Panel Inspector, verify:

1. Initial data response.
2. Field/row counts before transformation.
3. Field/row counts after each transformation.
4. Name, type, and unit of any new field.
5. Null/NaN/Inf values and duplicate rows.

If a transformation drops rows, isolate that exact step before changing the data source query.

## 14. Designing Dashboards to Keep Units Clear

A well-designed dashboard lets on-call **read every quantity accurately** within seconds.

### 14.1. Suggested Layout

~~~text
Checkout — Service health (lab)
  Row 1: Traffic
    [Request rate: req/s] [5xx rate: req/s] [5xx ratio: %]
  Row 2: Latency
    [p50: ms] [p95: ms] [p99: ms]
  Row 3: Resources
    [CPU utilization: %] [Memory utilization: %]
    [Memory available: GiB]
  Row 4: Correlation
    [Logs] [Traces] [Deploy annotations]
  Row 5: Calculation audit
    [Table: inputs, formula, output, unit]
~~~

This is a logical layout, not a mandate for an exact panel count on every dashboard.

### 14.2. Every Panel Needs a Clear Title and Unit

| Title | Unit | Query Output |
|---|---|---|
| Request rate | requests/sec | req/s |
| HTTP 5xx rate | requests/sec | req/s |
| HTTP 5xx ratio | percent (0–100) | 2 |
| p95 latency | milliseconds | 420 |
| CPU utilization | percent (0–100) | 65 |
| Memory utilization | percent (0–100) | 75 |
| Memory available | bytes formatter/GiB | 4 GiB |

Set units under **Standard options → Unit** (or equivalent for your Grafana version). Include units in titles/descriptions when panels plot multiple series or units might not stand out.

### 14.3. Never Share One Y-Axis Across Different-Unit Quantities

Never plot `250 req/s` request rate and `420 ms` p95 latency on a single Y-axis as if they shared units. Options:

- Use separate panels sharing the same X time axis.
- Use dual left/right Y-axes only when justified visually and clearly labeled with units.
- Use tables to compare values at matching timestamps.

Recommendation for operational dashboards: **separate panels per unit**, preventing readers from misreading scales or thresholds.

### 14.4. Thresholds Must Share the Query Unit

Examples:

- p95 warning threshold: `500 ms`, critical: `1000 ms`.
- CPU warning threshold: `70%`, critical: `90%`.
- 5xx ratio warning: `1%`, critical: `5%`.

These are illustrative thresholds, not default SLOs. If the p95 query returns seconds, thresholds must be `0.5 s` and `1 s`, never `500` and `1000`.

### 14.5. Descriptions Explain Semantics

Panel descriptions should state:

- Source metric and aggregation.
- Rate window/quantile.
- Population/service/environment.
- Unit and any numeric conversion performed.
- Interpretation guidance and caveats (e.g., p95 is a histogram estimate).

Keep long formulas out of titles; put formulas/sources in descriptions or a calculation audit table.

## 15. Normalizing Data Across Multiple Services or Instances

When a dashboard expands from one service to multiple services, calculations change meaning if aggregation is inconsistent.

### 15.1. An Average Is Not Always a Weighted Average

Suppose:

| Service | Request rate | Error ratio |
|---|---:|---:|
| checkout | 250 req/s | 2% |
| payment | 10 req/s | 10% |

The arithmetic mean of the two error ratios is `6%`. Yet the true combined error ratio across both services is:

`((250 × 2%) + (10 × 10%)) / (250 + 10) × 100`

`= (5 + 1) / 260 × 100 = 2.3077%`

To obtain population-wide error ratio, sum numerators and denominators before dividing; never average per-service percentages when traffic volumes differ.

### 15.2. Weighted Ratio in PromQL

~~~promql
100 *
sum(
  rate(http_requests_total{
    environment="lab",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    environment="lab"
  }[5m])
)
~~~

This computes the population-wide ratio across `environment="lab"`. To preserve per-service breakdowns, group both numerator and denominator by `service` before dividing.

### 15.3. Average CPU vs. Weighted CPU

Averaging CPU utilization across a 2-core node and a 64-core node does not reflect cluster-wide CPU consumption. If the question is the fraction of total cluster CPU capacity consumed, use:

`sum(cores_used) / sum(cores_available) × 100`

Never average percentages across mismatched capacities without stating the exact meaning.

### 15.4. Quantiles Are Not Additive

Never add p95s of two services for fleet p95; never average per-service p95s for fleet p95. With classic histograms sharing compatible bucket boundaries, aggregate bucket rates across desired dimensions first and compute the quantile on combined buckets.

### 15.5. Verify Label Grouping

When keeping `service`, `instance`, `route`, `cluster`:

- Numerator and denominator queries group compatibly.
- Vector matching is explicit.
- Joins never multiply series unexpectedly.
- When aggregating clusters, verify duplicate replicas are not double-counted.
- Document whether the panel shows per-service or fleet-wide values.

## 16. Normalizing to a 0–100 Scale When a Composite Index Is Needed

Sometimes teams want one summary Stat panel to triage investigation priority quickly. Even then, never add raw differently-dimensioned metrics. Instead, **normalize each metric against agreed thresholds** onto a common scale before combining.

This is an illustrative risk index—not an SLO, error budget, or Grafana standard. Always display component metrics alongside any composite index.

### 16.1. Defining the Risk Scale

Pick hypothetical thresholds:

| Metric | Risk Starts Increasing | Max Risk | Current Value |
|---|---:|---:|---:|
| 5xx ratio | 0% | 5% | 2% |
| p95 latency | 200 ms | 1000 ms | 420 ms |
| CPU utilization | 70% | 95% | 65% |

Normalization rule:

`risk(x) = clamp(100 × (x - low) / (high - low), 0, 100)`

For error ratio: `low = 0`, `high = 5%`. For latency: `low = 200 ms`, `high = 1000 ms`. For CPU: `low = 70%`, `high = 95%`.

### 16.2. Computing Each Risk Component

**Error risk**

`100 × 2 / 5 = 40`

**Latency risk**

`100 × (420 - 200) / (1000 - 200) = 27.5`

**CPU risk**

Since current CPU is 65%, below the `70%` onset:

`clamp(100 × (65 - 70) / (95 - 70), 0, 100) = 0`

### 16.3. Weighted Combination

Suppose owners assign weights:

| Component | Weight |
|---|---:|
| Error risk | 0.50 |
| Latency risk | 0.30 |
| CPU risk | 0.20 |
| **Total** | **1.00** |

Risk index:

`0.50 × 40 + 0.30 × 27.5 + 0.20 × 0 = 28.25`

The output is a dimensionless score on a `0–100` scale under the **defined internal model**.

### 16.4. Conditions for a Meaningful Index

- All components are normalized in the same direction: higher means higher risk.
- Low/high thresholds and weights have an owner, rationale, and version.
- Missing/No data never defaults to risk `0`.
- Component query errors never default to `0`.
- Error ratio, p95, and CPU remain visible separately so readers see what drives the score.
- Verify a low metric cannot mask a critical breach in another; consider max/critical overrides if policy requires.

### 16.5. Never Use an Index as an Automated Conclusion

A `6%` error ratio demands immediate attention even if latency and CPU are low and the weighted score looks modest. Independent SLO/alert thresholds must never be suppressed by a composite score.

### 16.6. Implementation

Compute components via PromQL recording rules, Grafana Expressions, or appropriate pipelines. Store formulas and thresholds in a versioned source of truth, testing every component standalone before combining. When using Grafana Expressions to match series, ensure labels and timestamps align.

## 17. Controlling Time Windows, Labels, and Vector Matching

Algebraically valid formulas still produce wrong answers if inputs represent different datasets.

### 17.1. Consistent Time Windows

In the lab:

- Request rate: `rate(...[5m])`.
- Error rate: `rate(...[5m])`.
- Histogram bucket rates: `rate(...[5m])`.
- CPU idle: `rate(...[5m])`.
- Memory gauges: evaluated at the same dashboard timestamp/range.

If A uses 1 minute while B uses 15 minutes, error ratio blends two different time windows. The output remains a syntactically valid percentage, yet answers no coherent question for a single moment.

### 17.2. Preserving Meaningful Labels

Per-service query example:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab"
  }[5m])
)
~~~

The corresponding 5xx query must also retain `service` when dividing per service. If one side groups by `service` and the other by `cluster`, division fails to align by service.

### 17.3. Vector Matching

PromQL binary operators match series by label sets. When one side has extra dimensions:

- Aggregate before dividing where appropriate.
- Use `on(...)`/`ignoring(...)` only when matching intent is clear.
- Many-to-many matching is invalid in most cases.
- Use `group_left`/`group_right` only when cardinality semantics are verified.

Never add `ignoring()` just to silence an error. First explain which population each series represents.

### 17.4. Timestamps and Steps

Grafana Expressions require compatible series timestamps. Mixing an instant query with a range query, or different step intervals, yields unexpected results.

Inspect in Query Inspector:

- Query type: instant/range.
- Start/end.
- Step/interval.
- Ref ID.
- Datasource UID.
- Labels and series count.

### 17.5. Missing Data in Calculations

Never replace missing series with zero without explicit semantics. Absent 5xx series can mean:

- Truly zero 5xx requests in the window.
- Instrumentation does not emit error series until an error occurs.
- Scrape/ingestion gap.
- Label filter dropped all series.

Zero-filling for absent events must be anchored on total traffic / telemetry health and explicit rules. You cannot safely infer zero from an empty vector alone.

## 18. Testing the Dashboard and Every Calculation Step

### 18.1. Test Matrix

| ID | Component | Check | Expected |
|---|---|---|---|
| M01 | Scope | service/environment/tenant | `checkout`/`lab` accurate |
| M02 | Time | absolute range/timezone | Matches selected window |
| M03 | Request rate | Query A | 250 req/s |
| M04 | 5xx rate | Query B | 5 req/s |
| M05 | Error ratio | B/A × 100 | 2% |
| M06 | Histogram | p95 seconds | 0.420 s |
| M07 | Conversion | seconds × 1000 | 420 ms |
| M08 | CPU | 1 - idle fraction | 65% |
| M09 | Memory | 1 - available/total | 75% |
| M10 | Grafana unit | Standard options | No double-conversion |
| M11 | Expressions | A/B, D×1000 | C=2, E=420 |
| M12 | Transformation | Join by service | One row in right scope |
| M13 | No data | Missing denominator/target | Never turned into zero |
| M14 | Multi-service | Weighted ratio | Combined ratio computed from sums |
| M15 | Dashboard | Titles/thresholds/descriptions | Clear unit/semantics per panel |

### 18.2. Independent Query Verification

For every query:

1. Run standalone in Explore, not inside the panel.
2. Verify data source UID and environment.
3. Select the absolute time range.
4. Inspect raw result and labels.
5. Record numeric output and unit.
6. Cross-check by hand with sample data.
7. Move into panel and compare results.

### 18.3. Derived Calculation Verification

For error ratio:

- Confirm A = 250 req/s.
- Confirm B = 5 req/s.
- Compute `5 / 250 = 0.02`.
- Multiply by `100 = 2%`.
- Verify panel unit is Percent (0–100).

For p95:

- Confirm histogram query returns seconds.
- Compute `0.420 × 1000 = 420`.
- Verify panel unit `ms`.
- Verify thresholds are in `ms`, not `s`.

For CPU/memory:

- Confirm inputs are ratios or matching bytes units.
- Confirm numerator/denominator share labels and timestamps.
- Hand-calculate prior to displaying percent.

### 18.4. Negative Tests

Execute in lab or test dashboards:

- Pick a time range with zero samples.
- Pick a nonexistent service.
- Select variable All.
- Test a query whose denominator is `0`.
- Test an unauthorized target.
- Create a frame with mismatched join keys.

Expected outcome: the system shows No data/error/Unavailable appropriately instead of fabricating plausible-looking wrong numbers.

### 18.5. Evidence to Record

~~~text
Dashboard UID:
Panel ID:
Grafana version:
Datasource UID:
Service/environment/tenant:
Absolute time range/timezone:
Query A / raw value / unit:
Query B / raw value / unit:
Formula:
Intermediate result:
Final result:
Panel unit and title:
Expected / actual:
Inspector evidence:
Reviewer / date:
~~~

Never include secrets, raw customer data, or credentials in test evidence.

## 19. Troubleshooting: Errors When Joining Metrics with Different Units

| Symptom | Possible Cause | How to Check |
|---|---|---|
| p95 1000x too high | Seconds assigned `ms` unit or multiplied by 1000 twice | Inspect raw query output and panel unit |
| p95 1000x too low | Query returns seconds while panel assumes milliseconds | Verify numeric conversion and unit |
| Error ratio > 100% | Numerator/denominator differ in scope, double-counting, or wrong status matcher | Run A/B separately, compare labels and populations |
| Error ratio NaN/Inf | Total rate is 0 or undefined division | Check denominator and No data handling |
| Error ratio empty | A/B labels or timestamps mismatch | Query Inspector and vector matching |
| CPU displays 0.65% instead of 65% | 0–1 ratio formatted with Percent (0–100) | Multiply by 100 or select Percent (0–1) |
| CPU displays 6500% | Multiplied by 100 while formatter also scales ratio | Verify 0–1 vs. 0–100 unit mode |
| Memory utilization negative or >100% | Numerator/denominator from different instances/times or metric semantics differ | Check matching labels and memory metrics |
| Memory differs from expected GiB | GB vs. GiB confusion or double-conversion | Verify 1000 vs. 1024 factor and raw bytes |
| Summary table has duplicate rows | Duplicate join keys or unaggregated query | Check row counts before/after join |
| Fleet ratio differs from service average | Unweighted average of percentages | Sum error rate and total rate before dividing |
| Fleet p95 unusually low | Averaged per-node p95s or wrong bucket aggregation | Aggregate histogram buckets then compute quantile |
| Threshold color triggers wrong | Threshold uses different unit from query | Compare threshold and numeric unit |
| Shared-axis panel hides one line | Orders-of-magnitude scale/unit difference | Split panels or label dual axes clearly |
| Expression returns nothing | Wrong Ref ID, mismatched labels/steps | Inspect A/B frames, timestamps, matching |
| Container CPU exceeds 100% | Showing cores used or host denominator | Check quota/limit and unit |
| Cluster average CPU misleads | Averaged percentages across different capacities | Use weighted `cores_used / cores_available` |
| Panel shows numbers despite missing data | Partial data hidden by aggregation | Check target coverage and telemetry health |

### 19.1. Isolation Sequence for Wrong Values

~~~mermaid
flowchart TD
    A[Wrong dashboard value] --> B{Raw query accurate?}
    B -->|No| C[Check metric, labels, window, aggregation]
    B -->|Yes| D{Derived formula accurate?}
    D -->|No| E[Check dimensions, ratio, matching, conversion]
    D -->|Yes| F{Panel formatter accurate?}
    F -->|No| G[Check unit, thresholds, field overrides]
    F -->|Yes| H{Populations and timestamps compatible?}
    H -->|No| I[Align scope, labels, time range]
    H -->|Yes| J[Accept result or investigate source data]
    C --> K[Re-run from first input]
    E --> K
    G --> K
    I --> K
~~~

### 19.2. Distinguishing Calculation Errors from Display Errors

If Explore returns `0.42` while the panel shows `0.42 ms`, the raw calculation is right and the display unit is wrong. If Explore returns `420` while the panel shows `420000 ms`, a conversion was applied twice (e.g., in a transformation). Always compare the **raw numeric result** before tweaking formatters.

## 20. Integrated Lab: Building a Checkout Dashboard with Unit Audit

### 20.1. Objective

Build a lab dashboard containing at least four metric groups, each with clear units; implement error ratio and p95 conversion; and verify every calculation against expected values.

### 20.2. Prerequisites

- Lab Grafana with permission to create dashboards/panels.
- Configured and tested Prometheus data source in the lab environment.
- Synthetic metrics or sample data matching the lesson's metric names.
- Node Exporter metrics for CPU/memory if practicing resource panels.
- An absolute time range containing data.
- Knowledge of the lab data source UID, service label, and environment label.

If any metric is absent, mark `BLOCKED/NOT AVAILABLE` and practice hand calculations on the synthetic dataset; never substitute a metric measuring a different physical quantity.

### 20.3. Step 1 — Create Dashboard and Variables

Create dashboard `Checkout — Unit audit (lab)` with two variables:

| Variable | Type | Lab Value |
|---|---|---|
| `environment` | Custom or Query | `lab` |
| `service` | Query/Custom | `checkout` |

Select absolute time range 10:00–10:15 on 2026-12-08 in the lab timezone. Verify current variable values and data source UID before adding panels.

### 20.4. Step 2 — Create Request Rate Panel

Use Query A from Section 6.2.

- Title: `Checkout request rate`.
- Unit: requests/sec.
- Expected: `250 req/s`.
- Check service/environment selectors and 5m rate window.

### 20.5. Step 3 — Create 5xx Rate and Ratio Panels

Create 5xx rate panel from Query B:

- Title: `HTTP 5xx rate`.
- Unit: requests/sec.
- Expected: `5 req/s`.

Create error ratio panel from Query C or Grafana Expression:

- Title: `HTTP 5xx ratio`.
- Unit: Percent (0–100).
- Expected: `2%`.
- Verify numerator is a subset of denominator.

### 20.6. Step 4 — Create p95 Latency Panel

Use the histogram query from Section 8.1. Choose one option:

- Keep seconds, unit seconds, expected `0.420 s`.
- Multiply by 1000, unit milliseconds, expected `420 ms`.

Document the unit conversion in the description. Set thresholds matching the query output's unit.

### 20.7. Step 5 — Create CPU and Memory Panels

CPU:

- Use the CPU utilization query from Section 9.2.
- Unit Percent (0–100).
- Expected `65%`.

Memory:

- Use the memory utilization query from Section 10.1.
- Unit Percent (0–100).
- Expected `75%`.

If using a different node, update instance and expected dataset consistently. Never mix CPU from one node with memory from another under one unified resource label.

### 20.8. Step 6 — Create a Calculation Audit Table

Build a Table panel or audit note with columns:

| Input | Raw Value | Unit | Formula | Output |
|---|---:|---|---|---:|
| Total request rate | 250 | req/s | Input | 250 req/s |
| 5xx rate | 5 | req/s | Input | 5 req/s |
| Error ratio | 5 / 250 | ratio | × 100 | 2% |
| p95 latency | 0.420 | s | × 1000 | 420 ms |
| CPU idle | 0.35 | ratio | (1 - x) × 100 | 65% |
| Memory available/total | 4 / 16 | ratio | (1 - x) × 100 | 75% |

Never merge all outputs into a single unitless numeric column.

### 20.9. Step 7 — Verify the Dashboard

~~~text
1. Open Explore and run each query individually.
2. Record raw values, labels, time range, and datasource UID.
3. Hand-calculate error ratio, p95 conversion, CPU, and memory.
4. Compare panel unit against numeric output.
5. Check thresholds and titles.
6. Test switching service/environment if lab offers multiple options.
7. Test a no-data time range to verify No data is never converted to zero.
8. Verify Table transformations/joins if used.
9. Save dashboard and record test outcomes.
~~~

### 20.10. Summary Answer Key

| Panel | Expected | Unit |
|---|---:|---|
| Request rate | 250 | req/s |
| HTTP 5xx rate | 5 | req/s |
| HTTP 5xx ratio | 2 | % |
| p95 latency | 420 | ms |
| CPU utilization | 65 | % |
| Memory utilization | 75 | % |

### 20.11. Passing Criteria

- Every panel uses the right data source, labels, and time range.
- Every derived calculation has inspectable inputs and intermediate values.
- No double-conversions or mismatched-unit thresholds.
- Error ratio shares one population for numerator and denominator.
- p95 is computed from proper bucket rates with the histogram-estimate caveat noted.
- CPU/memory belong to the same instance and scale accurately.
- No data/zero/error are kept distinct.
- Learner can explain why raw metrics with different units cannot be summed.

## 21. Self-Check Exercises

### Exercise A — Adding Metrics with Different Units

**Scenario:** request rate is `120 req/s` and p95 is `300 ms`. Can you add them to get `420`?

**Answer:** no. The two quantities have different dimensions. They can be displayed side by side, never summed directly.

### Exercise B — Error Ratio

**Scenario:** total rate `400 req/s`, 5xx rate `8 req/s`.

**Answer:** `8 / 400 × 100 = 2%`. Verify numerator is a subset of denominator.

### Exercise C — Double Conversion

**Scenario:** query returns `0.25` seconds, panel displays `0.25 ms`.

**Answer:** raw value is seconds. Either keep the query and pick unit seconds, or multiply the query by 1000 to return `250` and pick milliseconds.

### Exercise D — CPU Percent

**Scenario:** CPU idle fraction is `0.20`.

**Answer:** `(1 - 0.20) × 100 = 80%`.

### Exercise E — Memory Percent

**Scenario:** total `32 GiB`, available `8 GiB`.

**Answer:** `(1 - 8 / 32) × 100 = 75%`.

### Exercise F — Zero Traffic

**Scenario:** total request rate is zero and error rate is also zero. Should the error ratio panel show `0%` or `No data`?

**Answer:** ratio is undefined when the denominator is zero. Never interpret as `0%`; display unavailable/No data or a distinct status per policy.

### Exercise G — Weighted Average

**Scenario:** service A `100 req/s` at `1%` errors; service B `10 req/s` at `10%` errors. What is the fleet error ratio?

**Answer:** `((100 × 1%) + (10 × 10%)) / 110 × 100 = 1.8182%`. The simple arithmetic mean `5.5%` is wrong for this combined population.

### Exercise H — p95 Aggregation

**Scenario:** node A p95 is `100 ms`, node B p95 is `500 ms`. Can you average them to get a `300 ms` fleet p95?

**Answer:** no. With classic histograms sharing compatible bucket boundaries, aggregate bucket rates first and then compute the quantile.

### Exercise I — CPU Cores

**Scenario:** a process uses `1.5` CPU cores on a 4-core host.

**Answer:** `1.5 / 4 × 100 = 37.5%` of host capacity. A core-count metric is not automatically a percentage.

### Exercise J — Memory Bytes

**Scenario:** query already divided raw bytes by `1073741824` to get GiB, while the panel still uses unit `bytes`.

**Answer:** wrong formatter. Assign unit GiB to the already-converted numbers, or keep raw bytes and let Grafana's formatter auto-scale.

### Exercise K — Mismatched Expression

**Scenario:** A groups by `service`, B groups by `cluster`; expression `$B / $A` returns no series.

**Answer:** labels do not represent matching dimensions. Aggregate or group both sides to the same scope before dividing; never strip labels arbitrarily.

### Exercise L — Normalized Risk

**Scenario:** error ratio `2%`, max threshold `5%`; latency `420 ms`, risk range `200–1000 ms`.

**Answer:** error risk = `40`; latency risk = `27.5`. Combine only once weights/thresholds are owner-approved and component metrics remain visible individually.

### Acceptance Checklist

**Source and Scope**

- [ ] Verified metric names, data source UID, labels, tenant, and environment.
- [ ] Shared time range, timezone, and rate window across related calculations.
- [ ] Confirmed numerator/denominator populations are compatible.

**Units and Formulas**

- [ ] Documented dimension and unit of each input.
- [ ] Only added/subtracted quantities of the same dimension.
- [ ] Ratios computed from two quantities with matching semantics.
- [ ] Seconds/milliseconds and bytes/GiB converted once only.
- [ ] CPU cores never mislabeled as percent.
- [ ] p95 computed from proper histogram buckets.
- [ ] Weighted aggregation uses sums when populations differ in traffic.

**Grafana**

- [ ] Queries A/B verified independently in Explore.
- [ ] Expressions have compatible Ref IDs, labels, and timestamps.
- [ ] Transformations neither drop rows nor multiply duplicate rows.
- [ ] Units, titles, thresholds, and descriptions align consistently.
- [ ] Never shared one axis for metrics of different units if misleading.
- [ ] No data/zero/error distinguished.
- [ ] Audit table or step-by-step calculation evidence recorded.

## 22. Official References

### Grafana

- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): units, field options, and thresholds.
- [Grafana — Expressions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/expression-queries/): Math expressions and combining query results.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): data frame transformations.
- [Grafana — Panel Inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): inspecting queries, data, stats, and JSON.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): time series charts and field options.

### Prometheus and Telemetry Semantics

- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): counters, gauges, histograms, and metric semantics.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, and calculation functions.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic, comparison, and vector matching.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, units, and labels.
- [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): metric points, temporality, aggregation, and units.

**Key Takeaways:** **Never combine raw differently-dimensioned metrics via arbitrary addition.** Identify dimension, unit, population, and time window; compute each input independently; scale numbers and apply formatters once only; and only then compute ratios, quantiles, or normalized scores. Request rate and error rate can be divided to obtain error ratio; p95 seconds can scale to milliseconds; CPU idle and available memory can convert to utilization percent given the right denominator. Use Explore, Query Inspector, and an audit table to verify each step, keep component panels visible, and never let a composite score obscure missing data or SLO breaches.
