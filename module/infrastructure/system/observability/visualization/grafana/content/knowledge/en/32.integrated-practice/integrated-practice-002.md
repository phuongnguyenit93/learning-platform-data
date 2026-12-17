# Building a Traffic, Error, and Latency Monitoring Table from Prometheus

Suppose you are on call for an e-commerce system with three services: `checkout`, `inventory`, and `payment`. When customers report slow checkouts, a single chart is not enough to decide which service to inspect first: traffic might look normal, the HTTP 5xx error ratio might rise on one service, and p95 latency might spike on another. A **RED summary table** puts these signals side by side at the same observation grain so the on-call engineer can quickly decide where to open a detail dashboard, Loki logs, or Tempo traces.

This lab belongs to the **Integrated Practice** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module scope covers designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning for incident analysis. This lesson focuses on **building a traffic, error, and latency monitoring table from Prometheus**, without assuming that sample metrics already exist in the learner's environment.

Expected outcome: a **Grafana Table** panel with one row per service and columns for RPS, HTTP 5xx/s, 5xx ratio, p95 latency, and data status; plus environment filtering, time range, drill-down links, and transparent No data handling. The advanced section extends the table by route/method without misjoining rows.

## 1. Define the Target Deliverable Before Writing Queries

### 1.1. An Operationally Meaningful RED Table

RED stands for three signal groups: **Rate** (request throughput), **Errors** (error count/rate), and **Duration** (processing latency). In this lesson:

- **RPS** = estimated requests per second from a counter.
- **5xx/s** = rate of requests returning HTTP 5xx status codes.
- **5xx ratio** = ratio of 5xx rate to total request rate over the same request population.
- **p95 latency** = the threshold below or at which approximately 95% of observations fall, estimated from histogram buckets.

Metric names, labels, and thresholds in this lesson are examples from a properly instrumented application. In a real environment, always verify metric names, units, label keys, scrape intervals, and the operations team's SLI/SLO definitions first.

### 1.2. Target Table

| Service | Requests/s | 5xx/s | 5xx (%) | p95 latency | Traffic / data | Investigate |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| checkout | 33.3 | 0.333 | 1.00% | 420 ms | Has traffic | Open details |
| inventory | 10.0 | 0 | 0.00% | 180 ms | Has traffic | Open details |
| payment | 0 | — | — | — | Ratio cannot be evaluated | Check telemetry |

**This table uses hypothetical data for learning how to design it**, not a screenshot of real Prometheus data. In a real application, `payment` having 0 RPS **does not prove the service is healthy**; and missing series altogether may indicate a scrape/ingestion failure. We will handle the difference between **0**, **No traffic**, and **No data** in later sections.

### 1.3. Row Convention

In the first version, one row represents **one service in a selected environment**:

```text
Row key = (environment, service)
Evaluation time = end timestamp of the Grafana time range
Rolling window = 5 minutes prior to evaluation time
```

Because the `environment` variable is single-select in the lab, we can join queries on the `service` field. If the dashboard later allows multi-select environments, you must upgrade the key to `(environment, service)`; joining only on `service` could accidentally merge staging `checkout` with production `checkout`.

### 1.4. Design Decisions That Must Stay Consistent

| Decision | Lab Configuration | Why It Matters |
| --- | --- | --- |
| Datasource | One test/lab Prometheus | Queries share the same source and schema |
| Environment | Hypothetical `production` or test environment | Do not mix staging and production |
| Table row | One `service` | Clear observation grain and join key |
| RED window | `[5m]` | RPS, errors, and p95 share the same window |
| Query type | **Instant**, Format **Table** if editor supports it | One value per service at evaluation time |
| Throughput | `rate(counter[5m])` | Unit is requests/s |
| Errors | HTTP 5xx over the same population | Avoid error counts mismatched with denominator |
| Ratio | 0–1, displayed as % | Prevent scale mismatches in thresholds |
| Latency | Histogram `_bucket`, unit seconds | Quantile from buckets, never average p95s |
| Missing points | Null/No data, never arbitrarily mapped to 0 | Prevent false Healthy states |

### 1.5. Data Flow

```mermaid
flowchart LR
    A["HTTP Application<br/>counters + histograms"] --> B["Prometheus scrape/storage"]
    B --> C["PromQL A: request rate"]
    B --> D["PromQL B: error rate"]
    B --> E["PromQL C: error ratio"]
    B --> F["PromQL D: p95"]
    C --> G["Grafana Table<br/>same service key"]
    D --> G
    E --> G
    F --> G
    G --> H["Identify anomalous service"]
    H --> I["Link Explore / Loki / Tempo<br/>with time + variables"]
```

Grafana transformations join **already-aggregated results**. They do not replace proper series selection in Prometheus. If you pull thousands of per-pod series and only group them in the Table, the backend still has to process most of that volume.

## 2. Preparation and Prerequisite Verification

### 2.1. Required Components

1. A lab Grafana instance with permission to create or edit dashboards in the assigned folder.
2. A queryable Prometheus data source; record its name/UID and the environment it scrapes.
3. Exporters/instrumentation providing a request **counter** and latency **histogram**, or a test metrics dataset with equivalent semantics.
4. A time range with active traffic and enough scrapes (multiple query windows).
5. Access to **Explore** and **Inspect / Query Inspector** to inspect results and resolved queries.

Loki and Tempo are **not required** to complete the Prometheus table. Only test drill-down links if configuration, data, and valid permissions exist; do not claim those links work without testing them.

### 2.2. Assumed Metric Schema Used Throughout the Lesson

Request counter:

```promql
http_requests_total{
  environment="production",
  service="checkout",
  method="POST",
  route="/orders",
  status_code="200"
}
```

Classic latency histogram (seconds):

```promql
http_request_duration_seconds_bucket{
  environment="production",
  service="checkout",
  method="POST",
  route="/orders",
  le="0.5"
}
```

The labels `environment`, `service`, `method`, `route`, `status_code`, and `le` are only an **assumed contract**. Systems using different OpenTelemetry/Prometheus client libraries may use metric names like `http_server_request_duration_seconds_bucket`, labels like `http_route`, `http_response_status_code`, or other conventions. Learners must substitute **both metric names and label keys** according to real data rather than running verbatim and assuming an error when No data returns.

### 2.3. Counter vs. Gauge

`http_requests_total` is a counter: it monotonically increases and can reset when a process restarts. Never use raw counter values as RPS, since that is the cumulative total since process start. Use `rate()` or `increase()` over a suitable time window.

Histogram `_bucket` series are also counters per `le` boundary. To compute p95 across multiple pods, take `rate` of the buckets and aggregate by `le` before calling `histogram_quantile()`. Do not compute p95 per pod and average those p95 values.

### 2.4. Check Scraping and Access Permissions

An example probe:

```promql
up{job="checkout"}
```

`up == 1` typically indicates Prometheus successfully scraped the target at evaluation time, **not that the application itself is healthy**. `up == 0` differs from having no `up` series at all. Job labels and service labels may differ; do not join `up` into the RED table purely by matching name strings without a reliable mapping.

If permissions or the data source restrict access to a tenant, request access from the owner through the proper process; do not modify variables/URLs to bypass access boundaries.

### 2.5. Standardizing Time for the Lab

Open Grafana with a **Last 1 hour** time range to see enough history, while each number in the Table is computed at the **end of that range** over a **5-minute** window. If the time picker points to an absolute range from yesterday, the table at `to` also reflects the **last 5 minutes of that historical window**, not the current wall-clock time.

Therefore, the panel title should state `RED by service — rolling 5m at range end` or an equivalent description. If you want an aggregation across the full hour, you must change the design/queries—not just the title.

## 3. Designing Metrics and Join Keys Before Configuring the Panel

### 3.1. A Table Joins Results of the Same Grain

Imagine intermediate tables produced by the PromQL queries:

| service | A: RPS |
| --- | ---: |
| checkout | 33.3 |
| inventory | 10.0 |

| service | B: 5xx/s |
| --- | ---: |
| checkout | 0.333 |

| service | D: p95 (s) |
| --- | ---: |
| checkout | 0.42 |
| inventory | 0.18 |

In the example, **inventory has no row in B** possibly because the exporter does not emit a 5xx series until the first error occurs, not necessarily because the backend is broken. If you use an **inner join** between A and B, inventory disappears from the table. To avoid dropping healthy services, use a **primary row backbone** from A with a left/outer join, or conditionally normalize 5xx to 0 where valid request counters exist.

### 3.2. Choosing Row Grain

Grain options:

- `service`: suitable for Overview when only one environment is selected.
- `(environment, service)`: mandatory if displaying multiple environments.
- `(service, method, route)`: suitable for a routes table.
- `(environment, cluster, namespace, service, method, route)`: suitable when services/routes are not unique across clusters/namespaces.

Never join solely on `Time`: two services sharing a timestamp does not make them the same row. Likewise, never join solely on `route` if two services both expose `GET /health`, as that will misjoin them.

### 3.3. How Data Typically Goes Missing

| Observation | Possible Meaning | How to Handle |
| --- | --- | --- |
| RPS = 0, series still exists | No requests in the window | Mark No traffic, inspect telemetry |
| A returns no rows | Missing metric/label or ingestion/scrape gap | No data, investigate before marking healthy |
| B returns no rows while A has rows | 5xx counter not created yet or wrong label filter | May supplement B=0 via PromQL once schema is verified |
| C is NaN | Denominator = 0 or undefined operation | Do not turn NaN into 0%; show indeterminate status |
| D returns no rows | Histogram not emitted, no observations, or different schema | Leave p95 blank, inspect histogram |
| D p95 = 0 | Either valid value or broken instrumentation | Check buckets, request volume, and unit |

**Rule:** never mix **real errors = 0**, **no requests**, and **missing telemetry**. When a table is used for on-call incident response, this distinction matters just as much as alert colors.

### 3.4. Error Ratio and Population Definition

Numerator and denominator must come from the same counter, environment/service, and window:

\[
\text{5xx ratio} =
\frac{\text{5xx requests/s over 5 minutes}}
{\text{all requests/s over 5 minutes}}.
\]

Hypothetical example with 10,000 requests in 5 minutes and 100 HTTP 5xx responses:

\[
\text{RPS}\approx 10000/300=33.33,\quad
\text{5xx/s}\approx 100/300=0.333,\quad
\text{5xx ratio}=100/10000=0.01=1\%.
\]

Prometheus `rate()` handles counter resets and extrapolation, so actual results may not match manual division to the decimal. This check verifies **dimensionality and order of magnitude**, not an exact substitute for the real query.

## 4. Exploring Data in Grafana Explore Before Building the Table

### 4.1. Verify Datasource and Query Mode

Go to **Explore** and choose the right Prometheus data source; note its UID or identifier. Set a time range of roughly 1 hour with data and use **Instant** to probe active series or **Range** to inspect counter growth. The goal here is not to build a pretty dashboard yet, but to verify metric schema and reliability.

Run sequentially:

```promql
http_requests_total
```

```promql
http_request_duration_seconds_bucket
```

If a metric does not appear, **do not assume 0 requests or 0 latency**. Check instrumentation names, OpenTelemetry variants, data source, time range, scrape targets, and read permissions.

### 4.2. Inspect Actual Labels

In the Explore results table, check keys such as `environment`, `service`, `route`, `method`, `status_code`. You can probe with:

```promql
count by (environment, service) (
  http_requests_total
)
```

Then narrow the scope:

```promql
count by (service) (
  http_requests_total{environment="production"}
)
```

This counts counter series at evaluation time, **not requests/s**. It only helps inspect series distribution and label coverage.

### 4.3. Check Whether Counters Are Increasing

Switch to Range to inspect a raw counter:

```promql
http_requests_total{
  environment="production",
  service="checkout",
  method="POST"
}
```

Series can reset after restarts. `rate()` handles resets per series; do not manually subtract two summed totals, as a reset can produce negative or wrong results.

### 4.4. Histogram Buckets and Label Consistency

Try:

```promql
count by (service, le) (
  http_request_duration_seconds_bucket{environment="production"}
)
```

Check that `le` exists with multiple bucket boundaries. For classic histograms, the `+Inf` bucket serves as the total number of observations recorded in the histogram. If the histogram lacks the `service` label or is only emitted by one service, you cannot cleanly join p95 across all services in the RED table without adjusting grain or instrumentation.

### 4.5. Pre-Query Readiness Checklist

- [ ] Both metric families actually exist.
- [ ] Status-code label and 5xx matcher expression are accurate.
- [ ] Counter is truly a counter, not a gauge.
- [ ] Histogram measures **duration in seconds**, or actual unit is known.
- [ ] Metrics share the same service identity and environment scope.
- [ ] Scrape interval is frequent enough for multiple samples within 5 minutes.
- [ ] You know which services to inspect and which tenant the data source reads.

If any prerequisite fails, fix or adjust the schema before adding transformations. Pretty formatting cannot turn bad source data into accurate results.

## 5. Query A — Requests/Second Throughput

### 5.1. RPS by Service

Query A with a fixed 5-minute window:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production"
    }[5m]
  )
)
```

Explanation:

1. `http_requests_total{environment="production"}` selects only production counters.
2. `rate(...[5m])` estimates the per-second rate, handling resets per series.
3. `sum by (service)` sums across instances/routes/methods/statuses into one series per service.

The unit is **requests/s**, not total requests in 5 minutes. If you want approximate request counts, `increase(...[5m])` is an option, though it also applies extrapolation and is not a raw integer count.

### 5.2. Why `rate()` Must Be Inside `sum`

A common mistake is summing pod counters before computing rate, which breaks per-pod reset detection. Always structure as:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Never swap the order just to shorten the query. Even across hundreds of pods, accurate calculation starts from individual counter series; tightening selectors and minimizing output grouping is the right optimization.

### 5.3. Service-Level RPS Is Not Per-Instance

If a service has 10 pods, Query A **intentionally aggregates all 10 pods**. That is right for an Overview table. If one pod is suspected of misbehaving, build a drill-down dashboard/panel with `sum by (service, pod)` or a specific pod selector. Do not clutter the main table with every pod when the goal is locating the anomalous service.

### 5.4. Why Not Group by Raw Path?

Suppose each order ID creates a new route label `/orders/1234`, `/orders/1235`. Series count and table size will explode. Instrumentation should export a **route template**, such as `/orders/{id}`, rather than per-request IDs. Request ID, order ID, and Trace ID belong in logs/traces or metadata, not default metric labels.

### 5.5. Verification Step for A

In Explore, select Instant query and verify:

| Check | Passing Sign |
| --- | --- |
| No `route`, `pod` labels in output | Matches `service` grain |
| At most one row per service | No row multiplication from grouping |
| Units/numbers look plausible | Total counter not confused with RPS |
| Production filter works | No staging-only services appear |
| Most expected services have counters | None dropped due to wrong selector |

If Query A returns zero rows, **stop** and check the data source/schema before moving to Queries B/C/D.

## 6. Queries B and C — HTTP 5xx Rate and Error Ratio

### 6.1. Query B: 5xx/s Over the Same Population

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status_code=~"5.."
    }[5m]
  )
)
```

`status_code=~"5.."` assumes status codes are stored as three-digit strings like `500` and `503`. Some instrumentation uses `code`, `http_status_code`, or `http_response_status_code`; adjust the label accordingly. If you want to measure custom business errors, HTTP 5xx may not cover everything, and the SLI must be agreed first.

### 6.2. Handling Absent 5xx Series

When an exporter only emits an error series after the first failure, a healthy service may **have no 5xx series**. An inner join with A drops that service. You can use a PromQL expression to fill `0` **only for groups that have a valid traffic series**:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status_code=~"5.."
    }[5m]
  )
)
or on (service)
(
  0 * sum by (service) (
    rate(
      http_requests_total{environment="production"}[5m]
    )
  )
)
```

Meaning:

- The first term returns `5xx/s` if 5xx series exist.
- The second term produces `0` keyed by `service` from existing Query A series.
- `or on(service)` preserves real errors when present and only fills `0` for services lacking an error series while still having a valid traffic series.

**Critical limitation:** this is only a conditional zero-fill policy, **not proof that telemetry is healthy**. When the entire counter disappears, no fake `0` row is created. If the status label is wrong, B gets filled with `0` for every service and hides real errors; you must verify the schema before using this fallback.

### 6.3. Query C: Error Ratio by Service

With a verified metric schema, compute the ratio over the same window:

```promql
(
  (
    sum by (service) (
      rate(
        http_requests_total{
          environment="production",
          status_code=~"5.."
        }[5m]
      )
    )
    or on (service)
    (
      0 * sum by (service) (
        rate(http_requests_total{environment="production"}[5m])
      )
    )
  )
  /
  sum by (service) (
    rate(http_requests_total{environment="production"}[5m])
  )
)
```

When the denominator is positive and data is complete, Query C returns a fraction `0–1`: `0.01` equals `1%`. When the denominator is `0`, division is undefined (may yield NaN); **do not turn this into `0% Healthy`**. When the denominator has no series, Query C must not return a fake `"0%"` ratio.

If the dashboard must avoid displaying NaN in the Table, you can filter results to groups with positive denominators while **leaving the ratio blank and showing a Traffic state column** for services without requests. You cannot infer normal service operation from division by zero.

### 6.4. Do Not Average Per-Pod Error Ratios

Example:

- Pod A: 100 requests, 10 errors → 10%.
- Pod B: 9,900 requests, 0 errors → 0%.

The simple average of the two ratios is **5%**, whereas the true service-wide ratio is `10/10000 = 0.1%`. Therefore, sum **errors** and **total requests** before dividing, or divide two rates already aggregated to the same key; never use `avg(error_ratio_by_pod)` for service-wide error ratio.

### 6.5. Distinguish Missing Data from Zero Real Errors

A trustworthy table distinguishes:

1. Service has traffic, error numerator verified as error-free → `0%`.
2. Service has no traffic → ratio undefined, show `— / NO TRAFFIC`.
3. Service has no metrics → `NO DATA`; investigate scrape/ingestion and selectors.

Case 1 requires consistent instrumentation and an explicit fallback policy. For cases 2 and 3, **do not** map `null → 0` and color it green just to make the table look "complete".

### 6.6. Is a 5-Minute Window Always Appropriate?

A 5-minute window is great for practice and smooths statistical noise compared to a single sample. However:

- Low traffic can make ratios swing wildly on just a few requests.
- Rare events may need a longer window along with sample volume shown.
- Rapidly escalating incidents may require a shorter window for faster response.
- A 30-day SLO has a completely different definition from rolling-5m RED.

Panel titles, tooltips, or descriptions must explicitly note the window used for Error ratio, especially when on-call compares it against alert rules with different windows.

## 7. Query D — p95 Latency from Prometheus Histogram

### 7.1. Latency Is a Distribution, Not a Single Counter

Request duration varies by route, payload, load, and dependencies. Average latency hides the tail; p95 surfaces slow requests that an average can mask.

In a **classic histogram**, `_bucket` series count cumulative observations at each `le` threshold. Prometheus estimates quantiles from buckets; accuracy depends on bucket boundaries and distribution shape. Do not call this the exact percentile of every raw request if buckets are coarse.

### 7.2. Query D by Service

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
```

Steps:

1. Select the histogram bucket metric for the right environment.
2. Compute `rate` of each bucket counter over 5 minutes.
3. Sum across pods/routes/methods into a histogram per service, **preserving `le`**.
4. Call `histogram_quantile(0.95, ...)` to estimate p95 per service.

If you want p95 per route, change `sum by(service,le)` to `sum by(service,route,le)`. Do not keep `status_code` in the histogram just because the request counter has it; histograms and counters can have different label schemas.

### 7.3. Why Not Average Per-Pod p95 Values?

Suppose one pod handles 100,000 requests with a 200 ms p95, while another pod handles only 10 requests with a 2,000 ms p95. The simple average of 200 and 2,000 ms is 1,100 ms, which is not the p95 of all requests combined. Quantiles are not linearly additive.

With classic histograms, always **aggregate buckets properly first and compute the quantile once**. This differs from averaging precomputed p95 values.

### 7.4. Check Histogram Sample Volume

To see how many latency observations occurred in 5 minutes, use histogram `_count` if available:

```promql
sum by (service) (
  increase(
    http_request_duration_seconds_count{
      environment="production"
    }[5m]
  )
)
```

If histogram count is very low, p95 fluctuates sharply. Do not interpret a high p95 from 1–2 requests as having the same impact as thousands of requests. You can add a request volume column alongside and require a minimum volume before judging.

Histogram `_count` and request counter `http_requests_total` **do not necessarily count the exact same population**: certain routes, errors, or long streaming servers may be excluded from one instrumentation path. Verify consistency before treating them as interchangeable.

### 7.5. Seconds Unit and p95 Thresholds

If the metric `http_request_duration_seconds_bucket` measures in seconds:

- A query returning `0.42` means **0.42 seconds = 420 ms**.
- In Grafana, you can pick the **seconds (s)** unit so the UI displays time duration/auto units depending on version.
- If you multiply the query by `1000`, you must change the unit to **milliseconds** and update every threshold accordingly.

Never multiply by 1000 while leaving Grafana configured for seconds, or values will be off by 1,000x.

Illustrative thresholds: p95 from **0.3 s** Warning, from **0.8 s** Critical. These are **not universal default SLOs**; use actual thresholds approved by the service owner.

### 7.6. No Traffic and p95

With no latency observations in the window, histogram quantile may return no value or NaN depending on data/version. Do not turn that into **0 ms**: "could not measure latency" is not "every request took 0 ms".

When a Table row has RPS = 0 and blank p95, explicitly state `NO TRAFFIC / LATENCY N/A` if instrumentation is verified active. If both counter and histogram disappear, the status must be `NO DATA` or `UNKNOWN`.

### 7.7. If the Backend Uses Native Histograms

Newer systems may use **Prometheus native histograms** instead of classic `_bucket` series. If a native histogram metric is stored as `http_request_duration_seconds`, the calculation can be:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="production"
      }[5m]
    )
  )
)
```

**Only use this formula when the data source genuinely stores native histogram samples and the backend supports it.** Do not simply strip `_bucket` and expect it to work on classic histograms. Depending on format/migration, also watch for mixed classic/native data and query engine warnings.

### 7.8. Reading p95 for On-Call

Every p95 reading should be paired with:

| Context | Example |
| --- | --- |
| Service | checkout |
| Evaluation window | 5 minutes ending at time-range end |
| Value | 420 ms |
| Request volume | 10,000 requests/5m (hypothetical) |
| Reference threshold | 300 ms (lab policy) |
| Meaning | Tail latency exceeds target |

High p95 **does not prove root cause on its own**. From the Table, the on-call engineer must have a path to dependency metrics, logs, and traces in the same time window.

## 8. Preparing Four Queries That Join Cleanly into One Table

### 8.1. Minimum Query Set

In the Grafana Table panel, create:

| Ref ID | Calculation | Desired Output Name | Key |
| --- | --- | --- | --- |
| A | Request rate, `sum by(service)(rate(...[5m]))` | RPS | service |
| B | Error rate, with valid-traffic fallback if needed | 5xx/s | service |
| C | Error ratio = B / A in PromQL at same grain | 5xx ratio | service |
| D | Histogram quantile 0.95 | p95 latency (s) | service |

**The concrete definitions of A–D are the PromQL queries in Sections 5–7**; no new data types are needed. All use the same Prometheus data source, same `environment`, and same evaluation timestamp.

If outputting time series format instead of Table, different transformations may be required before joining. This lesson uses **Instant + Table** so each query returns one row per service at a single timestamp, avoiding unnecessary multi-timestamp joins.

### 8.2. Why Not Four Queries with Four Different Keys?

Suppose A groups by `service`, B groups by `service,route`, and D groups by `service,route,method`. If joined on `service`, a service with 10 routes multiplies rows, inflates metrics, and breaks the one-row-per-service Table contract.

**Before joining, align all four queries to the exact same grain.** If you want a route-level dashboard, change the grain on all four simultaneously and use an appropriate composite key, never just one query.

### 8.3. Use the Same Source Scope

In the lab, all queries share:

```text
datasource = Prometheus lab
environment = production
evaluation time = time-picker end
rate window = [5m]
grouping = service
```

One query filtering production while another lacks an environment filter causes a **silent error** in the UI: RPS might combine production + staging while p95 is production-only. That produces wrong numbers even though the `service` join succeeds.

### 8.4. Division and Order of Operations

We recommend computing ratio C **inside Prometheus** to keep numerator/denominator clear and prevent join-side calculations from dropping data. Grafana's Add field from calculation works well for simple arithmetic on cleanly joined fields; however, if B is missing, field calculations can yield null/NaN or skewed rows from the join.

Keeping Query C separate also lets you cross-check it directly in Explore. If performance becomes a major bottleneck, you can compare computing C from joined A/B fields, but only after verifying row keys and zero-traffic semantics.

### 8.5. Query Ref IDs Are Not Final Field Names

Ref IDs A, B, C, and D identify queries in the editor. Returned fields are often named `Value`, `Time`, and `service`. We will use Transformations and Overrides to set final column names. Do not alter the `service` label at the source just for prettier columns; that label is the join key.

### 8.6. Test Each Output Independently Before Joining

Run each query individually in Explore or the panel editor and verify:

- A returns multiple services matching the environment scope.
- B returns services with 5xx and the zero-fill policy is verified.
- C is between 0–1 on valid data, never 100 from accidental multiplication.
- D returns seconds matching the latency histogram.
- No query accidentally retains extra keys like `instance`/`pod`/`route`.

When a query lacks a service, note it as **missing data** to deliberately choose join behavior rather than defaulting it to `0`.

## 9. Creating the Dashboard and Table Panel in Grafana

### 9.1. Create in an Authorized Lab Folder

1. Open Grafana and select the right organization and lab folder.
2. Create a new dashboard or an allowed practice copy.
3. Set the title, e.g. `Application RED — Services`.
4. Set time range `Last 1 hour` and a refresh suited to the scrape interval, e.g., 30 seconds in the lab.
5. Add a visualization/panel and choose the Prometheus data source.
6. Select **Table** as the visualization.
7. Set panel title `Traffic – errors – latency by service (rolling 5m)`.

Menu names like `Add visualization`, `Queries`, and `Transformations` vary by Grafana version; follow functional meaning rather than fixed pixel locations.

### 9.2. Configure Query A

In the query editor:

- Ref ID: **A**.
- Query: PromQL RPS from Section 5.
- Query type: **Instant**.
- Format: **Table** if supported in the editor.
- Legend/alias: do not modify the `service` key; set display names after joining.

Check Data/Query Inspector if results look unexpected. You may see a `Time` field alongside `Value` and label `service`.

### 9.3. Add B, C, D

Add the queries from Sections 6 and 7 sequentially:

- B: 5xx requests/s.
- C: 5xx ratio as a fraction.
- D: p95 latency in seconds.

Keep them all **Instant** with the same data source and time context. If any query could return hundreds of series due to missing `sum by(service)`, fix the query before adding transformations.

### 9.4. Inspect Raw Data

Before joining, use **Table view / Inspect Data** if available to check the data frames:

```text
Frame A: Time | service | Value
Frame B: Time | service | Value
Frame C: Time | service | Value
Frame D: Time | service | Value
```

Do not rely on Grafana showing a table preview in the editor to assume frames are joined. If the panel has multiple frames displayed separately, you need Transformations to join them by key.

### 9.5. Add Links with Investigation Context

Once the base panel works, add a Data link on the `service` field to a detail dashboard or Explore:

- Title: `View service in detail dashboard`.
- Pass time range and environment variables.
- Take `service` from the **clicked row**, not a default service variable when the table lists multiple services.
- If linking to Loki/Tempo, verify data source UID, tenant, and label names.

Do not treat a Data link rendering properly as proof that it passes the right time/variables; test clicking a non-default service row.

### 9.6. Save Within Scope

Save the dashboard to the lab folder. If the dashboard is provisioned or managed as code and UI Save is blocked, do not bypass governance controls to edit production; use an allowed copy or the proper source/review workflow.

## 10. Joining Four Results into One Row per Service

### 10.1. Why Use Join by Field?

Queries A–D run independently; each typically produces its own data frame with a `service` field and a value field. Users want **one row** combining all four metrics for the same service, not four separate tables. Grafana's **Join by field** transformation merges frames on a shared field, and works properly when:

1. Each frame has at most **one row per key**.
2. The key field name and type match consistently, e.g. string `service`.
3. Environments/namespaces with colliding service names are not mixed in the same result.
4. Queries correspond to the same timestamp and population.

A very dangerous mistake is joining on `Time`: checkout and inventory share the same evaluation timestamp, yet they are not the same entity. Joins must use **identity**, not timestamp coincidence.

### 10.2. Configure Join by Field

In the panel editor:

1. Open the **Transformations** tab.
2. Select **Add transformation → Join by field**.
3. Set **Field = service**.
4. If **Outer (tabular)** mode is available, select it to retain services present in one or more frames, then inspect missing values.
5. Check the Table preview and ensure no service repeats across multiple rows.
6. Observe post-join field names: `Value #A`, `Value #B`, `Value #C`, `Value #D` or similar depending on version/query editor.

Some versions or data frame shapes have different menu labels, join modes, and field orderings. Always **Inspect data** and verify the actual output instead of guessing structure from examples. If multiple rows appear per service, do not move on to coloring as if the data were valid.

### 10.3. Inner Join vs. Outer Join

| Scenario | Inner join | Outer join |
| --- | --- | --- |
| A has checkout and inventory, B has only checkout | Inventory may disappear | Keeps inventory with B blank |
| D p95 does not exist yet for payment | Payment may disappear | Payment still appears if present in A |
| B has an unexpected service due to wrong environment filter | Might hide that row | Exposes the error-only row |
| Real missing data | Can hide telemetry gaps | Exposes gaps clearly, though nulls need explanation |

For a health table, **outer join at the right grain** usually exposes missing data, though it can introduce rows without RPS if B/D contain services outside A's scope. After joining, verify each row belongs to the right scope and never assign Healthy to partial rows.

If business logic requires showing only services present in A, use a strategy anchored on A as the primary list, or filter out rows missing A **only after recording why they were absent**. Do not use inner join to silently "clean up" ugly rows.

### 10.4. Every Value Field Must Have a Clear Source

After joining, verify the mapping:

| Original Field | Source | Renamed Column |
| --- | --- | --- |
| `Value #A` | Query A | Requests/s |
| `Value #B` | Query B | 5xx/s |
| `Value #C` | Query C | 5xx ratio |
| `Value #D` | Query D | p95 latency |
| `service` | All queries | Service |

Names like `Value #A` are illustrative; actual names may be `Value`, `A Value`, or pre-applied display names. Rename based on **observed fields**, and never use a broad regex matching all `Value` fields that accidentally assigns the same unit/threshold to everything.

### 10.5. Organize Fields After Join

Add **Organize fields by name** (or equivalent) **after Join by field**:

- Rename `service` to `Service`.
- Rename each A/B/C/D field according to the mapping table.
- Order columns: Service → Requests/s → 5xx/s → 5xx ratio → p95 latency.
- Hide `Time` if this is a snapshot table and evaluation timestamp is documented in the title/description.
- Only hide duplicate fields once sure they are true duplicates, not distinct keys.

Transformations run sequentially. If Organize fields runs before Join and renames `service` on one frame, the join loses its matching field name. Always verify step-by-step after adding each transformation.

### 10.6. Spotting 1:n Cardinality Bugs

Suppose A has one checkout row while D has two checkout rows by `route`. Joining by `service` duplicates rows:

```text
checkout | 33.3 RPS | 420ms (route A)
checkout | 33.3 RPS | 900ms (route B)
```

If someone sums Requests/s across these two rows, they get 66.6 RPS — **double** actual traffic. That is a grain bug, not a Table formatting bug. Aggregate D properly to one p95 per service before joining rather than simply applying "Group by service → Average p95".

### 10.7. Do Not Let Transformations Define Business Metrics

Grafana offers Reduce, Group by, Join by field, and Add field from calculation. They are helpful for presentation, not replacements for accurate Prometheus calculations:

- Compute `rate` per counter series before aggregating.
- Compute p95 from histogram buckets before rendering.
- Compute ratios from numerator/denominator of the same population.
- Keep series identity consistent.

If you use **Add field from calculation** to calculate `B/A`, make sure B and A joined on the right service, have valid zero-fill, and A is nonzero. When in doubt, keep Query C independent in PromQL for easier auditing.

### 10.8. Advanced: service + route + method as a Composite Join Key

When you need one row per route/method, all four queries must aggregate at grain:

```text
(environment, service, method, route)
```

Example RPS:

```promql
sum by (environment, service, method, route) (
  rate(
    http_requests_total{
      environment="production",
      service="checkout"
    }[5m]
  )
)
```

Example p95:

```promql
histogram_quantile(
  0.95,
  sum by (environment, service, method, route, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production",
        service="checkout"
      }[5m]
    )
  )
)
```

Never use a single `service` field to join route-level results with multiple routes/methods. In workflows where a transformation only accepts one join key field, you can synthesize a composite key prior to joining using `label_join` on each vector:

```promql
label_join(
  sum by (environment, service, method, route) (
    rate(
      http_requests_total{
        environment="production",
        service="checkout"
      }[5m]
    )
  ),
  "row_key",
  " | ",
  "environment",
  "service",
  "method",
  "route"
)
```

Apply the **exact same `row_key` construction** to Queries B/C/D; then Join by field on `row_key`. Only concatenate strings when certain the delimiter ` | ` never appears in label values. With uncontrolled values, require a stable source ID or a tool-supported multi-field join instead of risking key collisions.

### 10.9. Join Keys and Authorization Are Not the Same

`environment` or `tenant` can be part of the row key, yet that **does not enforce access control**. The data source/backend must restrict data by user identity. Never treat hiding a tenant column via Organize fields as a security boundary.

## 11. Polishing Columns, Units, Colors, and Statuses

### 11.1. Standard Options per Field

In Table field options or Overrides:

| Field | Unit | Suggested Decimals | Interpretation Rule |
| --- | --- | --- | --- |
| Service | String | — | Identity key, never summed |
| Requests/s | requests/second or custom req/s | 1–2 | Throughput; zero differs from missing |
| 5xx/s | errors/second or custom req/s | 2–3 | Errors/s; may be 0 |
| 5xx ratio | **Percent (0.0–1.0)** | 2 | Source value `0.01` renders `1.00%` |
| p95 latency | Time → seconds (s) if source is seconds | Auto or 0–2 | Can display equivalent ms |

If your UI/version lacks the exact unit name, choose an equivalent unit and verify the displayed value. Never apply Percent (0–100) to a 0–1 fraction, or `0.01` will render as `0.01%` instead of `1%`.

### 11.2. Min, Max, and Thresholds

Do not apply one threshold across every column. Example lab policy:

- `5xx ratio`: below 0.005 = normal; from 0.005 = Warning; from 0.02 = Critical.
- `p95 latency (seconds)`: below 0.3 = within target; from 0.3 = Warning; from 0.8 = Critical.
- `Requests/s`: pure traffic volume; high traffic does not equal errors, and low traffic does not equal Healthy.

The thresholds above are **for lab practice only** and must be replaced with real SLO/incident policies. For `5xx ratio`, thresholds are entered on the **raw 0–1 value**, even when Grafana renders it as 0–100%.

### 11.3. Colored Text and Colored Background

Tables support color modes depending on version, such as **Colored text** or **Colored background**. You can highlight error ratio and p95 columns when thresholds are breached while preserving:

- Legible numeric values.
- Units/windows in titles or descriptions.
- Text labels where statuses are shown.
- Adequate contrast between text and background in dark/light themes.

Color is a secondary cue; never rely solely on green/red to distinguish Error from No data. Even in a grayscale screenshot, the on-call engineer must still read `2.4%` and `1,200 ms` to understand severity.

### 11.4. Do Not Apply p95 Color Thresholds to Error Ratio

A broad regex matcher in a field override can accidentally apply p95 second thresholds to the ratio field. Target overrides specifically by **field name after Organize fields**, and test at least one Warning/Critical breach using lab data.

### 11.5. Sorting and Priority Order

A useful ordering:

1. Services with 5xx ratio exceeding Critical.
2. Services with p95 exceeding target.
3. Services with missing telemetry or No traffic.
4. Remaining services.

Simple descending sort on `5xx ratio` works initially. However, null/No data rows may sort to the top or bottom depending on the renderer; do not let missing telemetry sink to the bottom looking healthy. When multi-criteria prioritization is needed, compute a **severity/status** field backed by a verified backend definition or calculation and sort by status priority.

### 11.6. No Data, No Traffic, and Missing Histogram

These are three distinct conditions:

| Condition | RPS | Error ratio | p95 | How to Label |
| --- | ---: | ---: | ---: | --- |
| Valid traffic, no errors | `>0` | 0% | Has value | OK for these error metrics; not full service proof |
| No requests, counter still present | 0 | Undefined | Usually undefined | NO TRAFFIC |
| Missing request counter | Blank | Blank | Possibly blank | NO DATA / UNKNOWN |
| Counter present, histogram missing | `>0` | Possibly present | Blank | LATENCY NO DATA |
| Scrape failure | Unreliable | Unreliable | Unreliable | TELEMETRY ERROR |

Never blindly use Value mappings to turn every `Null` into `0`, which makes the table look complete while hiding ingestion failures. To build a reliable status column, **derive logic from multiple signals**, covering volume, availability/freshness, and error/latency policies.

### 11.7. A Status Column Must Have Measurable Conditions

Example evaluation order:

```text
if telemetry missing/stale:
    status = NO DATA
else if request rate == 0:
    status = NO TRAFFIC
else if error ratio >= 0.02 or p95 >= 0.8s:
    status = CRITICAL
else if error ratio >= 0.005 or p95 >= 0.3s:
    status = WARNING
else:
    status = OK FOR THESE RED INDICATORS
```

This is **pseudo-logic**, not a ready-to-use Grafana alert rule. In production, define telemetry freshness/scrape health, handle missing labels, and handle null cases explicitly. Avoid calling a service "healthy" simply because errors equal 0 during zero traffic.

### 11.8. Tooltips and Panel Descriptions

The panel description should concisely explain:

> "RED table by service: Requests/s and 5xx/s from `rate(http_requests_total[5m])`; 5xx ratio = errors/total; p95 from histogram buckets over the last 5 minutes of the selected range. Missing metrics are not turned into 0. Color thresholds reflect lab policy."

This ensures on-call engineers know all columns use the same 5-minute window and understand why selecting Last 24h still shows a snapshot at the end of the window.

## 12. Variables, Dynamic Queries, and Data Links

### 12.1. The `environment` Variable

Create variable `environment`:

- Name: `environment` (technical name used in queries).
- Label: `Environment`.
- Selection type: Query/Custom depending on data source/lab.
- Example values: `production`, `staging`.
- Default: one valid value, **single-select** for the basic lab.

Query A using the variable:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment"
    }[5m]
  )
)
```

Apply the **same `environment` variable** to B, C, and D. Updating only A can silently join staging RPS with production p95 without raising a clear error.

### 12.2. The `service` Variable and Multi-Value

Create a query variable `service` scoped to the environment. Illustrative query:

```text
label_values(
  http_requests_total{environment="$environment"},
  service
)
```

Variable editor syntax/query type depends on the Grafana version. The key requirement is that the **service list belongs to the selected environment**, avoiding tenant-wide `All` queries and unnecessary refreshes on every time-range change.

When `service` allows multi-value selection, use a regex matcher:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[5m]
  )
)
```

Use the same selector in B/C/D. Do not revert to `service="$service"` when the source variable holds multiple values; the interpolated string may not match a single literal label value.

### 12.3. All and Cardinality

When **All services** is selected, Prometheus may return many service rows; grouping only by service can still work for an overview, though the backend evaluates many underlying series. For dashboards covering thousands of services:

- Set a reasonable default environment/namespace scope.
- Restrict selections or split dashboards by team/cluster.
- Apply Top N with explicit criteria instead of returning everything.
- Provide drill-downs to service detail dashboards.
- Measure query duration and row counts in Query Inspector.

**All** changes dynamically with label population; it is not an immutable list and cannot act as a permission boundary.

### 12.4. Route Selection for the Advanced Extension

If you want a route-level table, add a `route` variable depending on `environment` and `service`, then update grouping across all queries to `(service, method, route)` or the grain defined in Section 10.8. Never add `var-route` only to Query A while leaving D at service grain.

For route templates containing `/`, braces, or Unicode, apply proper formatting/escaping when interpolating into PromQL and URLs. Never use user-entered raw request paths as a substitute for route templates.

### 12.5. Data Link from Table Rows

Example URL to a detail dashboard within the same Grafana instance:

```text
/d/service-detail-uid/service-detail?${__url_time_range}&var-environment=${environment}&var-service=${__data.fields["Service"]}
```

This syntax illustrates macros in the **Data link editor**. The field name inside `__data.fields` must match the field name after transformations; some versions require the original name `service` instead of the display name `Service`. Pick macros from the variable picker and **Preview** the generated link. Test URL encoding for special characters or multi-value variables before publishing.

Avoid passing both `${__all_variables}` and a row-specific `var-service` if the source dashboard also defines `service`, which creates duplicate parameters for one variable. Pick one approach depending on intent: preserve full dashboard selection or scope strictly to the clicked row.

### 12.6. From Table to Explore, Loki, and Tempo

From the Table, a sound investigation workflow is:

1. Identify a service with anomalous error ratio or latency.
2. Open the service detail dashboard preserving environment/time range.
3. Open metrics in Prometheus Explore to inspect routes/pods/instances.
4. From the dashboard or logs, open Loki using verified stream labels.
5. With a valid Trace ID, open the trace in Tempo; otherwise, run TraceQL search by service/time/duration if supported.

Do not hand-craft raw Explore state URLs without checking your Grafana version's syntax. Prefer the **Explore** menu or built-in link features to preserve data source/query/time context reliably.

### 12.7. Scaling Without Leaking Data

Variables `environment`, `service`, and `tenant` are filters only. Users can alter URL parameters; the backend/data source must enforce authorization itself. Never embed credentials, emails, sensitive request payloads, or tokens in links. If a recipient lacks Loki/Tempo permissions, treat **Access denied** as an authorization state—never change tenant selectors to gain unauthorized access.

## 13. Verifying Results, Incident Analysis, and Troubleshooting

### 13.1. Do Not Sign Off Just Because All Columns Render

A Table panel can look properly formatted while still being operationally wrong:

- Two queries target different environments.
- Ratio divides one service's 5xx by multiple services' traffic.
- p95 is averaged across per-pod p95 values.
- Frames are joined on `Time` instead of `service`.
- Nulls are replaced with `0` and colored green.
- Percent unit uses the wrong 0–1 scale.
- One service appears twice because Query D still carries `route`.

Therefore, verify **each query**, the **join key**, and **post-join values** against reference numbers rather than judging by colors and headers alone.

### 13.2. Manual Reconciliation Sheet

Suppose a 5-minute dataset has these aggregated totals:

| Service | Requests | HTTP 5xx | Approx. RPS | Approx. 5xx/s | 5xx ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| checkout | 10,000 | 100 | 33.333 | 0.333 | 1.00% |
| inventory | 3,000 | 0 | 10.000 | 0 | 0.00% |
| payment | 0 | 0 | 0 | — | Undefined |

The p95 latencies of the two active services in this example are 420 ms and 180 ms, **assumed precomputed from histograms**; p95 cannot be inferred from Requests and HTTP 5xx counts. Verify:

1. `5xx/s` never exceeds `RPS` within the same population and window, barring short-lived measurement/schema anomalies needing analysis.
2. Valid `5xx ratio` lies within 0–1 (0–100%) when both counters are consistent.
3. Multiplying by 100 is not applied twice across PromQL and the unit formatter.
4. RPS and 5xx rate are per-second rates; raw request count is a different quantity.
5. Payment is not labeled Healthy while traffic is zero.

When rates change rapidly or scrapes do not align cleanly with window boundaries, `rate` and `increase` estimates may differ slightly from manual counts. The goal is spotting **systematic errors**, not forcing every decimal to match naive division.

### 13.3. Hypothetical Scenario: Checkout Has Errors, Inventory Is Slow

The on-call engineer opens the table:

| Service | Requests/s | 5xx/s | 5xx ratio | p95 |
| --- | ---: | ---: | ---: | ---: |
| checkout | 33.3 | 0.8 | 2.40% | 340 ms |
| inventory | 28.0 | 0.02 | 0.07% | 1,200 ms |
| payment | 18.0 | 0 | 0.00% | 190 ms |

Under a lab policy of Critical error ratio ≥ 2% and Critical p95 ≥ 800 ms:

- **Checkout** stands out due to high HTTP 5xx ratio.
- **Inventory** stands out due to high p95 latency, even though 5xx is low.
- **Payment** shows no major symptoms on these two indicators in this window, though that alone does not prove overall service health.

These traffic and metric values are **hypothetical**. The table pinpoints where to investigate next; it does not prove inventory caused checkout errors. On-call must inspect dependency metrics, error logs, and corresponding trace spans.

### 13.4. Investigation Journey from the Table

```mermaid
flowchart TD
    A["RED Table by service"] --> B{"Telemetry and traffic present?"}
    B -->|Insufficient data| C["Check Prometheus scrape, labels, and datasource"]
    B -->|Yes| D{"High errors or high p95?"}
    D -->|High 5xx| E["Open request/error queries by route and status"]
    D -->|High p95| F["Open histogram by route and dependency latency"]
    E --> G["Loki logs for same service and time"]
    F --> H["Slow Tempo traces in same time"]
    G --> I["Correlate probable causes"]
    H --> I
```

Preserve `environment`, `service`, and the incident window when drilling down to detail dashboards or Explore. Opening a specific trace via a valid Trace ID helps isolate a request, though trace sampling and retention may mean some requests lack stored traces.

### 13.5. When the Table Is Completely Empty

Check in order:

1. Does the Prometheus data source point to the right instance/tenant with valid permissions?
2. Does Grafana's time picker cover a period where Prometheus has metrics?
3. Do the metric names exist? Verify in Explore.
4. Are `environment`, `service`, and `status_code` the exact label keys?
5. Is the query type set correctly (Instant/Range) for the Table design?
6. Does each query A–D return a data frame before Transformations?
7. Is the join using identically named, identically typed fields at the right grain?
8. Is any Filter/Organize transformation dropping all rows?

Only after confirming queries and transformations are valid should you inspect CSS, themes, or renderers; changing colors will not fix an empty table.

### 13.6. When Only the 5xx/s or p95 Column Is Missing

Do not disable the missing column just to "pass" the lab. Check:

- **B missing:** do 5xx series exist; is the label matcher accurate; is zero-fill conditioned on A existing?
- **D missing:** are histogram buckets instrumented; is `le` preserved; is sample volume sufficient; native vs. classic?
- **C missing:** is denominator 0/absent; vector matching on `service`; same population on both sides?
- **Missing for only one service:** does that service's exporter/instance/label schema differ from the others?

Some systems expose request counters without histogram instrumentation. In that case, display `LATENCY NO DATA` and file instrumentation follow-up rather than substituting average CPU load or duration `_sum` as p95.

### 13.7. When a Service Repeats Across Multiple Rows

Inspect each query:

```promql
count by (service) (
  sum by (service, route) (
    rate(
      http_requests_total{environment="production"}[5m]
    )
  )
)
```

This example **counts route groups per service**. If a route-level query produces multiple routes, joining only on `service` multiplies rows. Fix by:

1. Aggregating all queries to `service` grain; or
2. Moving all queries to the same composite key `(service, route, method, environment)`; and
3. Verifying key uniqueness before joining.

Never apply Reduce/Last on duplicate rows to mask a 1:n cardinality bug.

### 13.8. When the Table Loads Slowly

For each query, open Query Inspector and record:

- Time range and evaluation step/type.
- Backend query duration.
- Series/row count returned.
- Label selectors and group-by dimensions.
- Concurrent panels/queries executing.
- Whether transformations expand row count after joining.

Optimize **at the source** first: narrow environment/service/time, drop unnecessary labels, use `sum by(service)` cleanly, and choose Instant for snapshots. If similar expressions run very frequently, consider reviewed recording rules. Never use Top N to hide miscalculated error ratios or silently drop unwanted services from monitoring.

### 13.9. Symptom and Resolution Matrix

| Symptom | Hypothesis | Check / Fix |
| --- | --- | --- |
| RPS in the millions | Displaying raw counter instead of rate | Use `rate(counter[5m])` |
| Negative or erratic RPS | Subtracting counters across resets | Apply `rate` per series before `sum` |
| 5xx ratio shows 0.01% instead of 1% | Wrong Percent unit or scaling mismatch | Verify 0–1 fraction, pick Percent (0–1) |
| 5xx ratio over 100% | Numerator/denominator from different populations or mismatched scopes | Align selectors, windows, grouping, metric family |
| Inventory vanishes from Table | Inner join drops missing B row | Use outer/left strategy, handle null/zero |
| One service shows multiple rows | Query retains `route`/`pod` label; non-unique join key | Aggregate to matching grain and verify uniqueness |
| Wrong or NaN p95 | `le` dropped, missing buckets, no traffic | Inspect histogram inputs and count volume |
| p95 is 1,000x too high | Multiplied to ms while unit stays seconds | Configure scaling and unit in one place only |
| All services show 0% errors | Wrong status-code label; fallback hides errors | Check raw 5xx series before zero-fill |
| A–D all blank | Wrong data source/time/metric/environment | Start in Explore and verify schema |
| Row shows stale period data | Time range/refresh, cache, stale/snapshot | Check timestamps, Query Inspector, freshness |
| Staging and production merged | Joined only on `service` across multiple environments | Group/join on `environment + service` |
| Only one service lacks latency | Different histogram instrumentation schema | Compare metric and label coverage |
| Table slow despite few rows | Too many source series, broad query, heavy join/render | Narrow labels/time in Prometheus, profile in Inspector |
| Using `Last` on range query for Stat gives off values | Range query and reduce semantics mismatch | Use Instant for snapshot at `to` |
| Critical color hides value | Colored background/field config obscures text | Keep value, unit, status, and contrast visible |
| Link opens wrong service | Uses All/default variable instead of row value | Use Data link on row `service` field, check URL |
| No data colored green | Null mapped to 0 | Keep Unknown/No data distinct from Healthy |
| Alert not firing despite red Table | Visualization threshold is not an alert rule | Check independent alert rules and evaluation |
| Other viewers cannot query | Different data source/tenant/folder permissions | Verify authorization; never bypass selectors |

### 13.10. Technical and Operational Acceptance Checklist

A table is **technically sound** when:

- [ ] Queries A–D share the same data source, environment, evaluation time, and window.
- [ ] RPS, 5xx/s, and p95 have **accurate units**.
- [ ] Counter `rate` runs **before** aggregation.
- [ ] Histogram p95 preserves `le` until `histogram_quantile`.
- [ ] Ratio divides numerator/denominator from the **same population** and key.
- [ ] Exactly one row per service within the lab scope.
- [ ] Services are not dropped solely for lacking error series or histograms.
- [ ] No data, No traffic, and 0 errors are kept distinct.
- [ ] Join keys have no collisions.
- [ ] Thresholds do not mix fraction and percent scales.
- [ ] Data links preserve time/environment/service and respect permissions.
- [ ] Inspector/readback confirms data with no significant timeouts.

These are lab correctness checks. Production readiness also requires SLO reviews, access testing, ownership, provisioning, alerting, and telemetry freshness monitoring.

## 14. Hands-On Lab and Verification Record

### 14.1. Assignment

Build a lab Grafana dashboard containing a **RED Table — Service Health** panel. Each observed service has one row with columns: `Service`, `Requests/s`, `5xx/s`, `5xx ratio`, `p95 latency`. Where the environment allows, add telemetry status and a Data link. Learners must **prove metric accuracy via Explore**, not merely make the Table show five columns.

### 14.2. Lab Data Preparation

Set up one of two scenarios:

- **Real lab metrics available:** use the team-provided metric schema without altering production instrumentation or recording rules.
- **No sample metrics matching schema:** use an authorized test environment/fixture, and mark runtime steps `NOT_VERIFIED` if they cannot be executed.

Do not invent unauthorized metrics, data sources, permissions, or backends outside your assigned scope. Service names, labels, route templates, values, and thresholds in this lesson are illustrative examples only.

### 14.3. Hypothetical Dataset for Hand Calculation

| Service | 5-minute requests | 5xx count | Expected error ratio | Hypothetical p95 |
| --- | ---: | ---: | ---: | ---: |
| checkout | 10,000 | 100 | 1.00% | 0.42 s |
| inventory | 3,000 | 0 | 0.00% | 0.18 s |
| payment | 0 | 0 | Undefined/No traffic | Undefined |

**Do not hardcode these numbers into Grafana and pretend they came from Prometheus.** Use them solely for manual calculations and logic verification. If using a fixture, document how it generates counters/histograms, scrape timestamps, and missing-data states.

### Part A — Inspect the Datasource and Map the Actual Schema

1. Open lab Grafana and record instance/organization, version, and editable folder.
2. Record Prometheus data source name/UID and confirm the target environment.
3. Open Explore and choose the Prometheus data source.
4. Set range to Last 1 hour; record timezone and scrape interval if known.
5. Find the request counter metric; verify name and counter type.
6. Inspect environment, service, method, route, and status-code labels.
7. Find the classic histogram `_bucket` metric and confirm the `le` label.
8. Verify whether latency units are seconds, milliseconds, or another unit.
9. Inspect a raw counter in Range mode to observe increases or resets.
10. Document the mapping from your real schema to `http_requests_total` and `http_request_duration_seconds_bucket` used in the lesson.

### Part B — Write and Verify RED PromQL

11. Write Query A computing `sum by(service)(rate(counter[5m]))`.
12. Run as Instant and verify each service has one series/value.
13. Write Query B for HTTP 5xx only using the real status-code label.
14. Check whether any service lacks a 5xx series even though A returns results.
15. Once schema is verified, apply conditional zero-fill via `or on(service) (0 * traffic)`.
16. Write Query C = B/A over the exact same event population.
17. Test a service with denominator = 0; confirm it is not mapped to Healthy.
18. Write Query D = `histogram_quantile(0.95, sum by(service,le)(rate(bucket[5m])))`.
19. Verify p95 by checking histogram counts and buckets in Explore.
20. Verify A–D share the same environment, 5-minute range, and `service` grouping key.

### Part C — Build the Grafana Table

21. Create a new dashboard in the lab folder with a clear title.
2. Set default time range to 1 hour and refresh suitable for the scrape interval.
3. Add a Table panel whose title states the 5-minute rolling window.
4. Select the right Prometheus data source.
5. Add Queries A, B, C, and D, all in **Instant** mode.
6. Select Format **Table** if supported and inspect frames after each query.
7. Confirm the `service` field is present in all four frames.
8. Add **Join by field** on `service`.
9. Select Outer (tabular) or your version's missing-row-preserving join strategy.
10. Verify one row per service, no duplicated rows, and inventory is not dropped when B is missing.
11. Add **Organize fields** after Join.
12. Rename fields A/B/C/D to Requests/s, 5xx/s, 5xx ratio, p95.
13. Order columns and hide unnecessary Time/duplicate fields.

### Part D — Standardize Units and Statuses

34. Set request rate unit to req/s and error rate unit to req/s.
35. Set `5xx ratio` to Percent (0–1), verifying `0.01` becomes `1%`.
36. Set `p95 latency` to seconds or convert deliberately once to milliseconds.
37. Test lab thresholds: ratio 0.005/0.02; p95 0.3/0.8 s for raw seconds.
38. Test Warning/Critical states and verify numbers remain readable without color.
39. Test a row missing histogram data while having RPS; label `LATENCY NO DATA` instead of `0ms`.
40. Test zero traffic and missing counter entirely; explain how they differ from zero errors.

### Part E — Variables and Drill-Down Links

41. Create a single-select `environment` variable and test switching between production/staging in the lab.
42. Update **all A–D** to share the `environment` variable and verify consistent updates.
43. Create a `service` variable if needed; test multi-value/All and regex matching.
44. Add a Data link taking `service` from the row and preserving time/environment to an authorized detail dashboard.
45. Click a non-default row and verify the link carries the right service/time.
46. If Loki/Tempo data sources exist, verify drill-down on valid data; otherwise mark `NOT_VERIFIED`.

### Part F — Acceptance and Handover

47. Open Query Inspector to record interpolated queries and row counts.
48. Compare Table values with Queries A–D in Explore at the same evaluation time.
49. Hand-calculate the 10,000 requests / 100 5xx case and explain RPS, 5xx/s, and ratio.
50. Test at least one error-free service, one zero-traffic service, and one missing-histogram case.
51. Record panel load/query duration, assumptions, and schema differences.
52. Save the lab dashboard, record its UID, and complete the sign-off sheet.

### 14.4. Lab Verification Sheet

| Item | Recorded Value / Evaluation |
| --- | --- |
| Grafana instance and version | … |
| Folder/owner | … |
| Dashboard UID | … |
| Prometheus datasource UID | … |
| Actual counter metric | … |
| Actual histogram metric/unit | … |
| Label mappings | … |
| Time range/evaluation time | … |
| RPS window and ratio window | 5 minutes or justify change |
| Query A returns 1 value/service | PASS / FAIL |
| Query B detects HTTP 5xx | PASS / FAIL |
| Safe zero-fill for B | PASS / FAIL / NOT_APPLICABLE |
| Query C ratio and unit | PASS / FAIL |
| Query D p95 from histogram correct | PASS / FAIL / NOT_VERIFIED |
| One row per service | PASS / FAIL |
| Accurate join key | PASS / FAIL |
| Null/No traffic/No data distinguished | PASS / FAIL |
| Colors and thresholds on right scale | PASS / FAIL |
| Consistent `environment` variable | PASS / FAIL |
| Multi-value/All (if used) | PASS / FAIL / NOT_APPLICABLE |
| Detail dashboard link | PASS / FAIL / NOT_VERIFIED |
| Loki/Tempo drill-down | PASS / FAIL / NOT_VERIFIED |
| Cross-checked Explore and hand math | PASS / FAIL |
| Query Inspector / performance | PASS / FAIL / NOT_VERIFIED |
| Final result | PASS / FAIL / NOT_VERIFIED |

### 14.5. Suggested Grading Rubric

| Criterion | Weight | Evaluation Method |
| --- | ---: | --- |
| Schema, population, and window understanding | 20% | Explains counter/histogram metrics and source labels |
| Accurate PromQL for RPS/error ratio/p95 | 30% | Rate-before-sum, aligned numerator/denominator, and proper histogram buckets |
| Table join/field configuration | 20% | One row/service, no row multiplication, accurate units and thresholds |
| Null/No traffic/No data handling | 15% | Never maps missing data to Healthy |
| Variables/drill-down | 10% | Preserves environment/service/time with proper permissions |
| Test evidence | 5% | Inspector, Explore, clear PASS/FAIL record |

This rubric is a learning guide and does not replace your organization's official evaluation standards.

### 14.6. PASS Criteria

The lab is technically complete when the learner produces **a properly grained RED Table** with verified Prometheus values (or clearly notes missing lab prerequisites), preserves units and time windows, distinguishes `0` from missing data, retains services across joins, and describes next investigation steps. Without real histogram data, Query D must not be marked verified solely because its syntax parses.

## 15. Self-Check Questions and Answers

**1. What is RED and what do the four numeric columns in this table represent?**  
RED stands for Rate, Errors, and Duration. The table uses Requests/s for throughput, 5xx/s for error rate, 5xx ratio for error proportion, and p95 latency for tail latency estimated from histograms.

**2. Why not put `http_requests_total` directly into the RPS column?**  
Because it is a cumulative counter, not a per-second rate. Use `rate(http_requests_total[5m])` and then aggregate by service.

**3. Why compute `rate` before summing pod counters?**  
So Prometheus handles resets on each individual counter series prior to aggregation, avoiding lost reset detection when summing raw counters.

**4. What must Queries A and B have in common?**  
Same metric family/population, environment/service scope, rolling window, and grouping key; they differ only in B's HTTP 5xx status filter.

**5. With 10,000 requests and 100 HTTP 5xx in 300 seconds, what is the error ratio?**  
`100 / 10000 = 0.01 = 1%`. RPS is approximately `33.33` and error rate approximately `0.333/s` assuming steady increments, no resets, and ignoring extrapolation details.

**6. In Grafana, how should a ratio value of `0.024` be displayed?**  
Select Percent (0–1) to display **2.4%**; raw thresholds `0.005` and `0.02` correspond to `0.5%` and `2%`.

**7. If a service has traffic but has never emitted a 5xx series, should you inner join B with A?**  
No, if the goal is keeping every service. An inner join drops healthy services. Use an outer join or conditional B=0 fallback from A once the schema is verified.

**8. Why doesn't the fallback `or on(service) (0 * A)` prove telemetry is healthy?**  
Because it merely fills `0` for services present in Query A. It does not prove scraping is healthy and can hide a wrong status matcher; you still must verify metric schema and data freshness.

**9. How does RPS = 0 differ from missing RPS series?**  
RPS = 0 from a valid metric indicates No traffic. Missing series may indicate scrape/ingestion/label/data source failures and must appear as No data/Unknown, never silently forced to `0`.

**10. When traffic is 0, should error ratio be 0%?**  
No. A zero denominator makes the ratio undefined; show N/A/No traffic and inspect data rather than marking it Healthy.

**11. Why not average per-pod p95 values?**  
Percentiles cannot be combined via simple averaging when request volumes and distributions vary. With classic histograms, sum bucket rates at the target grain before calling `histogram_quantile`.

**12. Why keep the `le` label prior to `histogram_quantile`?**  
`le` defines bucket boundaries. Dropping it early destroys the histogram structure needed to estimate the quantile.

**13. Do classic histograms and native histograms use identical queries?**  
Not completely. Classic histograms typically use `_bucket` with `sum by(service,le)`; native histograms use histogram samples and can use `sum by(service)` after `rate`. Always verify backend/version/metric type.

**14. Why is p95 = 0 during zero traffic invalid as a Healthy signal?**  
With zero requests, there is no latency distribution to estimate. Zero is likely a default or artifact, so show N/A/No data instead of `0ms`.

**15. When building a per-service Table, should you use Instant or Range queries?**  
Instant gives a snapshot of rolling-window values at evaluation time; Range gives time-series trends. For a one-row-per-service Table, Instant + Table is typically simpler.

**16. Why not join frames solely on the `Time` field?**  
Because multiple services share the same evaluation timestamp. Joining on Time can mix checkout's request rate with inventory's p95.

**17. How do inner join and outer join differ when inventory is missing p95?**  
Inner join drops inventory; outer join keeps inventory with a blank p95 cell, alerting the on-call engineer to missing telemetry.

**18. If Query A groups by `service` while Query D groups by `service, route`, what happens?**  
A service's RPS repeats across multiple route rows, risking misinterpretation or double-counting. Aggregate all queries to the same grain or use a composite row key when a route-level Table is truly intended.

**19. When multiple environments are selected, is `service` alone enough as a key?**  
No. You must distinguish identical service names across environments, e.g. with composite key `(environment, service)` or single-select environment.

**20. Should Grafana Organize fields run before Join by field?**  
Generally Join on the shared key name first, then rename/hide fields. Renaming `service` in one frame before joining breaks the common key.

**21. Why don't Grafana Filter or Reduce transformations replace PromQL optimization at the source?**  
Because transformations run after the backend returns data. If Prometheus already processed thousands of series, hiding columns in Grafana only trims display, not backend query cost.

**22. When opening a Data link from the Table, how do you pass the clicked service?**  
Read `service` from the clicked row's field along with environment and time range; test the link in a new tab. Never use a default service variable when the table holds multiple services.

**23. Does a Critical red cell in the error ratio column automatically create a Grafana alert?**  
No. Visualization thresholds only affect display. Alert rules, evaluation intervals, no-data/error handling, and notification policies must be configured separately.

**24. What should you check if Query A returns data while Query D is always blank?**  
Check whether histogram metrics are instrumented, metric name/unit, `le` label, service mapping, data source, traffic, and scrape timing; never substitute average duration from `_sum` and call it p95.

**25. What is the minimum evidence required to sign off on this lab?**  
Queries A–D verified in Explore/Inspector, Table showing one row per service with accurate units, null/zero cases tested, ratio/p95 verified mathematically, context-preserving links, dashboard UID recorded, and verification sheet marking PASS/FAIL/NOT_VERIFIED honestly.

## 16. References, Version Caveats, and Key Takeaways

### 16.1. Technical Documentation to Cross-Check During Implementation

1. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, label matchers, instant/range vectors, and matching semantics.
2. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `label_join`, and counter/histogram handling.
3. [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `or on(...)`, vector division, and grouping semantics.
4. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): why histograms are aggregatable and quantile limitations.
5. [Grafana — Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): configuration, querying, and deployment-dependent data source permissions.
6. [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/): field design, cell options, and tabular rendering.
7. [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): Join by field, Organize fields, and transformation order.
8. [Grafana — Standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/): units, decimals, display names.
9. [Grafana — Thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/): steps and threshold semantics.
10. [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/): query variables, multi-value/All, and chained variables.
11. [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): drill-down and field/time-range macros.
12. [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/): inspecting queries, data, time ranges, and query context.

`/latest/` documentation URLs reflect Grafana/Prometheus documentation at the time of access and may differ from your organization's running version. **Instant + Table** options, transformation UIs, post-join field names, units, macros, and histogram support may change across Grafana, Prometheus, and plugin versions. Always verify directly in your **lab Grafana version**, and never claim an action or example is verified on production until tested.

### 16.2. Final Pre-Use Checklist

- **Right data:** request counter and latency histogram use accurate schemas/units.
- **Right timing:** A–D share evaluation time and the 5-minute window.
- **Right grain:** one service per row with a unique join key.
- **Right formulas:** rate-before-sum, aligned-population ratio, p95 from histogram buckets.
- **Right display:** units, thresholds, colors, null/No traffic/No data handled cleanly.
- **Right investigation:** variables and data links preserve service/environment/time.
- **Right permissions:** dashboard/data source/tenant allow viewer access.
- **Right operations:** Query Inspector confirms reasonable load; dashboard has an owner and change process.

### Key Takeaways

**A RED Table is not merely four numeric columns.** It combines quantities bound to the same entity, environment, and timestamp. Compute Requests/s from counters using `rate`, compute 5xx ratio using numerator/denominator from the same population, estimate p95 from histograms keeping `le`, and join only on a **unique service key** once all queries share the same grain. In Grafana, pick Instant + Table for snapshots, Join by field before Organize fields, and only then configure units, thresholds, and links. **Never mask missing telemetry with `0`**; always separate zero traffic from missing metrics. Finally, verify values in Explore, test both healthy and failing services, and give on-call a clear path from the Table to deeper detail within the same incident window.
