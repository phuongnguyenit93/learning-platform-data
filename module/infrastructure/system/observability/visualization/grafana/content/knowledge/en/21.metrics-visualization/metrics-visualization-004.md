# Computing Error Ratios from Numerators and Denominators with the Same Scope

A Grafana dashboard shows **error ratio = 12%** for checkout. That figure is trustworthy only if the numerator and denominator count **the exact same set of requests**, across the same environment, service, route, region, tenant, and time window. If the numerator counts only checkout errors in production while the denominator counts requests across both staging and production, the division is arithmetically valid yet semantically wrong. On-call responders might underestimate a severe incident or raise false alarms.

This lesson belongs to the **Metrics Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning for incident analysis. This lesson focuses on constructing **error ratios whose numerator and denominator share the same scope**, verifying aggregations, and presenting results so operators understand the true impact.

> **Core principle:** The numerator must be a **clearly defined subset** of the denominator. Both sides must share the same **unit of observation, cohort filters, grouping dimensions, and time window**. Compute the ratio as **total errors / total eligible requests**, rather than arbitrarily averaging smaller precomputed ratios. When the denominator is 0 or data is missing, the result is **undefined/insufficient data**, not silently converted to 0% errors.

## 1. Learning Objectives

After this lesson, learners can:

1. Define **error ratio** from numerator and denominator, and accurately identify the type of events counted.
2. Explain **same scope** across service, environment, tenant, route, region, method, version, time, and request eligibility criteria.
3. Write PromQL using **rate/increase on counters** to compute error ratios, ensuring the numerator is a subset of the denominator.
4. Aggregate ratios properly using **ratio of sums**, avoiding unweighted averaging of per-instance/per-region ratios.
5. Distinguish **0 errors with requests**, **no requests**, **No data**, **absent series**, **NaN**, and query errors.
6. Select exactly which errors belong in the numerator: HTTP 5xx, timeouts, gRPC status, business errors, or client-side errors.
7. Apply identical filters in SQL or LogQL when the data source has an appropriate unit of observation; recognize the limits of log-based ratios.
8. Present error ratios alongside **request volume**, latency, and groupings to avoid conclusions from tiny sample sizes.
9. Design consistent panels, variables, thresholds, and alert rules without confusing visual thresholds with alerting state.
10. Verify calculations using sample data, Query inspector, test tables, and real incident scenarios.

## 2. Formula and Semantics of Error Ratio

### 2.1. General Definition

For a scope $S$ and time window $W$:

\[
\text{Error ratio}(S,W)
=
\frac{\text{Number of eligible error events in }S,W}
{\text{Total eligible events in }S,W}
\]

Percentage:

\[
\text{Error percentage} = \text{Error ratio} \times 100\%
\]

Example: over 5 minutes there are **80 failed requests** out of **2,000 eligible requests**:

\[
80/2000 = 0.04 = 4\%
\]

- **Numerator:** 80 requests classified as errors under the chosen definition.
- **Denominator:** 2,000 requests belonging to the exact cohort being measured.
- **Ratio:** 4% over the 5-minute window.

Do not simply write "error ratio" on a dashboard without stating **which errors are counted, which requests are included, and what window is used**.

### 2.2. Numerator Must Be a Subset of Denominator

If the denominator is **all completed HTTP requests**, the numerator can be **requests with status 5xx** within that set. However, if the denominator includes only **GET requests**, the numerator must also include only **5xx GET requests**.

Valid example:

- Denominator: all completed requests for `checkout`, `env=prod`, `region=apac`.
- Numerator: 5xx requests belonging to that exact `checkout`, `env=prod`, `region=apac` cohort.

Invalid example:

- Denominator: all requests across every service and environment.
- Numerator: only 5xx requests for production `checkout`.

Mismatched numerator/denominator cohorts mean the ratio no longer answers the intended question.

### 2.3. What Does "Same Scope" Include?

| Scope dimension | How to align | Common mistake |
|---|---|---|
| **Unit of observation** | Request, attempt, transaction, or event must share the same definition | Numerator counts retry attempts; denominator counts logical requests |
| **Environment** | Same env | Production errors / total requests across all envs |
| **Tenant** | Same tenant or organization | Tenant A errors / total requests across all tenants |
| **Service** | Same service or defined service group | Checkout errors / system-wide requests |
| **Route/operation** | Same endpoint or route cohort | `/create-order` errors / all routes |
| **Region/cluster** | Same region or region group | `apac` errors / requests across all regions |
| **HTTP method** | Same GET/POST/PUT if filtered | POST errors / requests of all methods |
| **Version** | Same version/deployment cohort when comparing | New version errors / all versions denominator |
| **Time** | Same window and evaluation timestamp | 5m numerator / 1h denominator |
| **Eligibility rules** | Same policy excluding health checks, canceled requests... | Numerator excludes synthetic; denominator includes synthetic |
| **Sampling/ingestion** | Understand coverage and corresponding sampling | Numerator from sampled logs / denominator from full-traffic metrics |

A ratio can be grouped by **service** or **region** if both sides preserve the same grouping labels. If the numerator has `service,region` while the denominator has only `service`, explicit matching/aggregation must be designed; do not rely on PromQL guessing intent.

## 3. Choosing the Right Definition of "Error" Before Writing Queries

### 3.1. HTTP 5xx Is Not Always Every Error

A common definition for an HTTP service is:

\[
\text{HTTP 5xx ratio}
=
\frac{\text{Responses with status 500–599}}
{\text{Total eligible responses}}
\]

This definition does not necessarily include:

- HTTP 4xx from invalid client requests.
- Request timeouts before a response code is produced.
- Connection resets or network errors with no recorded status.
- Business errors returning HTTP 200 with a failure body.
- Client-canceled requests.
- Retry attempts and logical requests counted differently.

There is no single definition of "error" that fits every service. Align with **SLIs/SLOs and the API contract**.

### 3.2. Other Definitions

| Service type | Possible numerator | Possible denominator |
|---|---|---|
| HTTP API | Requests returning 5xx | Eligible HTTP requests |
| gRPC | Requests with non-OK status per policy | Processed RPC requests |
| Queue consumer | Messages ending in final failed state | Eligible processed messages |
| Job/batch | Jobs ending in failed status | Completed jobs in scope |
| Database operation | Failed queries/transactions per definition | Executed queries/transactions |
| Payment workflow | Payment attempts failing per business definition | Eligible payment attempts |
| Background worker | Tasks failing finally | Processed tasks |

**Do not mix event types**: for instance, counting failed retry attempts in the numerator while counting only one order in the denominator if your real goal is the failed-order ratio. Clarify whether you are measuring **attempt failure ratio** or **logical transaction failure ratio**.

### 3.3. Should 4xx Be Counted as Errors?

Multiple distinct SLIs can exist:

- **Server error ratio:** counts only 5xx.
- **Request failure ratio:** includes 4xx/5xx per policy.
- **Business failure ratio:** based on business outcome, not HTTP status alone.
- **Availability SLI:** defines success per service contract and exclusions.

For example, a 404 caused by a user requesting a nonexistent URL may not be a server availability error. Yet a 429 due to system overload may need separate tracking. Do not switch the numerator to non-2xx status codes and still call it a 5xx ratio: that expression also captures 3xx/4xx codes.

## 4. Basic Example with a Prometheus Counter

Suppose the application exports the counter:

~~~text
http_requests_total{
  env="prod",
  service="checkout",
  region="apac",
  method="POST",
  status="500"
}
~~~

This is an example metric with labels. Verify actual metric and label names in Prometheus; do not assume every application exports the same schema.

### 4.1. Numerator: 5xx Request Rate

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      region="apac",
      status=~"5.."
    }[5m]
  )
)
~~~

This query calculates **5xx requests per second** over a 5-minute rate window, then sums matching series.

### 4.2. Denominator: All Requests Rate in the Same Cohort

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      region="apac"
    }[5m]
  )
)
~~~

The denominator uses the **same environment, service, region, and 5-minute window**, without filtering for 5xx status because it must count all eligible statuses.

If measuring only POST, add `method="POST"` to **both** queries. If excluding health checks, add the identical exclusion filter to both queries.

### 4.3. Complete Ratio Query

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      region="apac",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      region="apac"
    }[5m]
  )
)
~~~

If the numerator is 2 requests/s and the denominator is 50 requests/s:

\[
2/50 = 0.04 = 4\%
\]

In Grafana, choose **Unit = Percent (0.0–1.0)** so raw `0.04` displays as **4%**. Do not multiply by 100 in the query and also use Percent (0.0–1.0), or the scale will be off by 100x.

### 4.4. Use Identical Filters with Variables

Suppose the dashboard defines `env`, `service`, `region` variables:

~~~promql
sum(
  rate(
    http_requests_total{
      env="$env",
      service="$service",
      region="$region",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      env="$env",
      service="$service",
      region="$region"
    }[5m]
  )
)
~~~

Variables must appear identically on both sides. If `service` allows multi-value selection, use Grafana's regex format, e.g. **`service=~"${service:regex}"`**, and apply the exact same interpolation to numerator and denominator.

**Variables only select a cohort.** They do not replace data source/backend permissions; users can only query data they are authorized to access.

## 5. Using `rate()` Correctly for Counters

### 5.1. Counters Are Cumulative

`http_requests_total` is a monotonically increasing counter. Do not directly compute:

~~~promql
sum(http_requests_total{status=~"5.."})
~~~

divided by `sum(http_requests_total)` to describe the error ratio **over the last 5 minutes**, because that is the cumulative total since process startup (and subject to resets on restarts).

Use:

- **`rate(counter[5m])`:** average per-second growth rate over the window.
- **`increase(counter[5m])`:** estimated counter gain over the window.

### 5.2. Apply `rate` Before `sum`

Write:

~~~promql
sum by (service, region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
~~~

Avoid patterns like:

~~~promql
rate(
  (
    sum(http_requests_total{status=~"5.."})
  )[5m:]
)
~~~

In the second expression, raw counters are summed before taking `rate`; a counter reset on one instance can be masked. For distributed counters, compute `rate` per series before aggregating.

### 5.3. Identical Windows on Both Sides

Correct:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

Not equivalent:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[1h]))
~~~

A 5-minute numerator and 1-hour denominator do not share the same window. Even if the query executes, the ratio does not represent the error ratio of a consistent cohort/time interval.

### 5.4. `$__rate_interval` and Dashboard Zoom

Grafana interpolates `$__rate_interval` according to resolution and configured scrape interval. If both numerator and denominator use `$__rate_interval`, both sides keep the same dashboard-generated window. However, when users zoom, the window can change according to Grafana's calculation.

If an SLI/SLO mandates a fixed window, use an explicitly defined window or a suitable recording rule. If `$__rate_interval` is used, state clearly that the displayed ratio varies with the interpolated window.

## 6. Ratio of Sums and the Mistake of Averaging Ratios

### 6.1. Example of Two Instances with Different Traffic

| Instance | Requests | Errors | Error ratio |
|---|---:|---:|---:|
| A | 9,900 | 99 | 1% |
| B | 100 | 50 | 50% |
| **Total** | **10,000** | **149** | **1.49%** |

Correct service-wide ratio:

\[
\frac{99+50}{9900+100}
=\frac{149}{10000}
=1.49\%
\]

Unweighted arithmetic mean of the two ratios:

\[
(1\%+50\%)/2=25.5\%
\]

**25.5% is wrong** if the question is "the failed request ratio across the entire service". It gives low-traffic instance B equal weight to instance A.

### 6.2. Correct PromQL: Sum Numerators and Denominators, Then Divide

~~~promql
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Do not:

1. Compute error ratio per instance separately.
2. Take `avg()` of those ratios.
3. Call the result the service-wide error ratio.

If you need per-instance visibility, keep the `instance` label and compute separate per-instance ratios; if you need the service-wide ratio, sum errors and sum total requests first.

### 6.3. When Does Averaging Ratios Make Sense?

Another question might call for an **average across instances** or **average across tenants** if the goal is measuring typical unit quality regardless of traffic volume. However, name it accurately—such as **mean of per-instance error ratios**—and never call it **request-weighted service error ratio**.

Metric definitions must derive from the business question; different formulas can each be valid for different questions.

## 7. Keeping Identical Labels During Grouping and Vector Matching

### 7.1. Ratio by Service and Region

~~~promql
sum by (service, region) (
  rate(
    http_requests_total{
      env="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service, region) (
  rate(
    http_requests_total{
      env="prod"
    }[5m]
  )
)
~~~

Both numerator and denominator return series with labels **`service`, `region`**. Sharing the exact grouping keys lets Prometheus pair matching series for division.

### 7.2. Broken Example Caused by Mismatched Labels

Numerator:

~~~promql
sum by (service, region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
~~~

Denominator:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Numerator has `service,region`; denominator has only `service`. Default division may fail to match as intended or yield incomplete results. If you intentionally want each region divided by the service total, explicit vector matching like **`on(service) group_left`** is required after verifying cardinality and semantics. Yet when the question is **error ratio per region**, the denominator must keep `region`.

**Do not slap on `group_left` to mask an inconsistent scope design.** First establish whether you want the ratio per service, per region, or overall.

### 7.3. Use `on(...)` Only When Actually Needed

Example where numerator/denominator were aggregated with different label sets:

~~~promql
error_rate_by_region
/
on (service, region)
request_rate_by_region
~~~

`on(service,region)` specifies labels used to pair series. It does not add filter conditions, invent missing data, or guarantee the two queries measure the same cohort. Always check cardinality: how many right-hand series can match one left-hand series.

### 7.4. Keep or Drop Labels Deliberately

Dropping `region` on both sides computes the service-wide ratio; keeping it on both sides computes per-region ratios. Do not leave `route` on one side and drop `route` on the other without clear justification and explicit matching.

**Labels are part of the scope definition**, not merely legend colors.

## 8. Zero Denominator, No Data, and Absent Error Series

### 8.1. Four Distinct Cases

| Numerator (errors) | Denominator (requests) | Mathematical result / interpretation |
|---:|---:|---|
| 0 | 100 | **0% errors** — requests existed and no errors were recorded |
| 5 | 100 | **5% errors** |
| 0 | 0 | **Undefined** (0/0), not 0% |
| No series | No series | **No data / insufficient observations** |
| No error series | 100 | Can be 0 errors **only if instrumentation guarantees** an absent error series means no errors |

### 8.2. Do Not Mechanically Use `or vector(0)`

Some authors add:

~~~promql
error_rate or vector(0)
~~~

so panels always show a number. This can turn **No data** into **0**, hiding scrape failures, wrong selectors, or backend errors. Moreover, `vector(0)` does not carry the necessary labels for individual services/regions.

Supply defaults only when you have confirmed the semantics that **nonexistent series means zero events**, while maintaining a separate signal tracking data quality.

### 8.3. Missing Numerator Series While Denominator Has Data

With some instrumentation, `status=5xx` counters appear only after the first error occurs. When there are no 5xx errors, the denominator still has normal request counts. If the metric contract confirms this means **0 errors**, you can synthesize a zero numerator carrying the denominator's exact labels:

~~~promql
(
  sum by (service, region) (
    rate(
      http_requests_total{
        env="prod",
        status=~"5.."
      }[5m]
    )
  )
  or on (service, region)
  (
    0 *
    sum by (service, region) (
      rate(
        http_requests_total{
          env="prod"
        }[5m]
      )
    )
  )
)
/
sum by (service, region) (
  rate(
    http_requests_total{
      env="prod"
    }[5m]
  )
)
~~~

This uses the denominator to create a **zero vector with identical labels** for groups lacking a numerator series. Use this only when the metric family and instrumentation are well understood; if the numerator disappears due to scrape/query failure, `or` can mask data bugs. Maintain a dedicated panel/alert for telemetry health.

### 8.4. Distinguish No Traffic from No Telemetry

- **No traffic:** no requests in the window, which can be normal for low-usage services.
- **No telemetry:** Prometheus failed to collect metrics, target vanished, query failed, or data was not ingested.
- **No error series:** may mean zero errors occurred, or that instrumentation initializes series lazily on error.
- **Zero denominator:** no eligible samples to compute a ratio.

Display **request rate** and **scrape health** next to error ratio. When the denominator is 0, panels can show **No traffic / Not enough requests**; on query errors or missing samples, show **No data / Telemetry unavailable**.

## 9. Filters and Cohorts Must Be Consistent

### 9.1. Same Service, Environment, and Tenant

~~~promql
sum(rate(http_requests_total{
  env="prod",
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  env="prod",
  service="checkout"
}[5m]))
~~~

If the numerator filters `env=prod` while the denominator omits `env`, the ratio gets diluted by staging/test traffic. If the numerator filters `tenant=team-a` while the denominator omits `tenant`, team-a's ratio is wrong.

### 9.2. Same Route and Method

Example measuring only `POST /orders`:

~~~promql
sum(rate(http_requests_total{
  env="prod",
  service="checkout",
  route="/orders",
  method="POST",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  env="prod",
  service="checkout",
  route="/orders",
  method="POST"
}[5m]))
~~~

If one side uses route template `/orders/:id` and the other uses raw URL `/orders/123`, the two sides cover different request sets or cardinalities. Use a **standardized `route` label** from the same instrumentation on both sides.

### 9.3. Same Version When Comparing Deployments

~~~promql
sum by (version) (
  rate(http_requests_total{
    env="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (version) (
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

Do not divide the new version's errors by requests across all versions and draw conclusions about the new version's quality. For meaningful comparisons, ensure comparable route mixes or explicitly note distinct cohorts.

### 9.4. Same Exclusion Rules

When excluding:

- Health checks.
- Synthetic monitoring.
- Canceled requests.
- Internal retries.
- Test traffic.
- Non-SLI requests.

apply identical rules to both numerator and denominator. Applying an exclusion filter to only one side alters the cohort and introduces bias.

## 10. Computing Ratios at Multiple Levels

| Level | Query grouping | Question |
|---|---|---|
| System-wide | Drop `service`/`region` labels | Overall error ratio across cohort |
| By service | `by(service)` | Which service has a high ratio? |
| By region | `by(region)` | Which region is having issues? |
| By route | `by(route)` | Which endpoint is failing? |
| By version | `by(version)` | Which release has a different ratio? |
| By tenant | `by(tenant)` if permitted | Which tenant is impacted? |

**Both sides must use the exact same grouping.** For a ratio by `service,region`, both numerator and denominator do `sum by(service,region)`. For an overall ratio, drop both labels from both sides.

Do not group by `request_id`, `trace_id`, or high-cardinality labels on overview dashboards. Those identifiers belong in logs/traces for single-request debugging.

## 11. SQL: Identical `WHERE`, Identical `GROUP BY`, and Valid Denominator

Suppose PostgreSQL has a table `http_requests` with one row per completed request:

| Column | Meaning |
|---|---|
| `ts` | Request completion timestamp |
| `env` | Environment |
| `service` | Service |
| `region` | Region |
| `route` | Normalized route |
| `status_code` | HTTP status code |
| `tenant_id` | Tenant |

### 11.1. Querying Error Ratio by Service and Region

~~~sql
SELECT
  service,
  region,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600) AS error_requests,
  COUNT(*) AS total_requests,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600)::numeric
    / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = '$env'
  AND service IN (${service:sqlstring})
GROUP BY service, region
ORDER BY error_ratio DESC;
~~~

In this example:

- **Numerator:** 5xx requests within the filtered cohort.
- **Denominator:** all requests within the same cohort.
- **`WHERE`** filters time, `env`, and `service` before counting.
- **`GROUP BY`** matches across both statistics.
- `NULLIF(COUNT(*),0)` prevents division by zero; when there are no requests, ratio returns `NULL`.

`${service:sqlstring}` is an illustrative placeholder for Grafana's SQL-string variable interpolation format; exact syntax depends on the data source/plugin and multi-value variable settings. Inspect the interpolated query using Query inspector.

### 11.2. Adding `route` to the Cohort

~~~sql
SELECT
  service,
  region,
  route,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600) AS error_requests,
  COUNT(*) AS total_requests,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600)::numeric
    / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = '$env'
  AND service = '$service'
GROUP BY service, region, route;
~~~

### 11.3. Is One Row Equal to One Request?

If the table is `request_attempts`, a single logical request may have multiple rows due to retries. `COUNT(*)` counts **attempts**, not orders or logical requests. If you want the failed logical request ratio, identify the request ID and final state, deduplicating/aggregating per logical request before computing the ratio.

Similarly, if a table records one row only per error without storing all successful requests, `COUNT(*)` cannot serve as the total request denominator.

## 12. Loki: Log-Based Ratios Are Valid Only When Log Events Represent the Same Unit

Loki can derive metric queries from logs. However, you must establish **how many log records each request produces**, whether logs are sampled or dropped, and whether numerator and denominator share the exact same pipeline.

### 12.1. Example When Every Request Emits One Completion Log

Suppose the application emits exactly one JSON log on every completed request containing `service`, `env`, `region`, `status_code`, and the pipeline captures all eligible requests. An illustrative LogQL metric query would be:

**Numerator:**

~~~logql
sum by (service, region) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | status_code >= 500
    [5m]
  )
)
~~~

**Denominator:**

~~~logql
sum by (service, region) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
    [5m]
  )
)
~~~

**Ratio:**

~~~logql
sum by (service, region) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | status_code >= 500
    [5m]
  )
)
/
sum by (service, region) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
    [5m]
  )
)
~~~

Pipeline/field filter syntax must match the actual log schema and Loki version. The query represents a valid **request error ratio** only if there is strictly one completion log per eligible request, success logs are not filtered out, and sampling/dropping does not skew either side.

### 12.2. Why `ERROR` Logs / Total Logs Is Usually Not an Error Ratio

One request may emit 10 `INFO` lines and 1 `ERROR` line; another emits 2 `INFO` lines; successful requests may emit no logs at all. Then:

\[
\frac{\text{ERROR log lines}}{\text{All log lines}}
\neq
\frac{\text{Failed requests}}{\text{All requests}}
\]

That is an **error-log-line ratio**, not an HTTP request error ratio. Name it accurately if that is the signal you intend to monitor.

### 12.3. Log Ingestion and Sampling

If logs are retained only for errors or for a sampled subset of requests, the denominator does not represent full traffic. In that case, use complete counter metrics as the primary ratio source, and use Loki to **explain** errors and investigate root causes.

## 13. gRPC, Queues, and Business Failures

### 13.1. gRPC Status

If a metric exposes `grpc_code`, you can compute the non-OK ratio according to your chosen definition:

~~~promql
sum(
  rate(grpc_server_handled_total{
    service="checkout",
    grpc_code!="OK"
  }[5m])
)
/
sum(
  rate(grpc_server_handled_total{
    service="checkout"
  }[5m])
)
~~~

Verify metric names, label values, and whether **`CANCELLED`, `INVALID_ARGUMENT`, or `DEADLINE_EXCEEDED`** count as failures for the SLI. If the definition covers only server-side errors, do not blindly lump together every non-OK code.

### 13.2. Queue Consumers

Example:

\[
\text{Message failure ratio}
=
\frac{\text{Messages ending processing in failed state}}
{\text{Eligible processed messages}}
\]

Do not put **retry attempts** in the numerator and **distinct messages** in the denominator if the goal is message failure ratio. If measuring retry pressure, track that as a separate metric.

### 13.3. Business Outcomes

An endpoint may return HTTP 200 while a payment transaction is legitimately declined. If "error" is defined as **system-caused payment failure**, distinguish:

- Legitimate decline due to insufficient funds.
- Gateway/bank timeout error.
- Internal error due to exception.
- User-canceled payment.
- Duplicate request handled via idempotency.

Do not infer business failures solely from HTTP status if business contracts specify different rules.

## 14. Grafana Dashboards: Presenting Ratios Alongside Their Denominators

### 14.1. A Standalone Error Ratio Panel Lacks Context

Dashboards should place complementary signals nearby:

| Panel | Question |
|---|---|
| **Error ratio (%)** | What fraction of requests are failing? |
| **Error requests/s** | At what rate are errors occurring? |
| **Total requests/s** | Is the denominator/traffic large enough to be meaningful? |
| **p95/p99 latency** | How is tail latency behaving? |
| **Scrape/telemetry health** | Can we trust the collected data? |
| **By service/region/route** | Which group is impacted? |

A 100% ratio on 1 request is completely different from 10% on 100,000 requests. Always place **request volume** or **total eligible requests** near the ratio.

### 14.2. Units and Panel Titles

- Raw ratio 0–1: use **Percent (0.0–1.0)**.
- Query already multiplied by 100: use the unit matching the 0–100 scale; never mismatch scales.
- Panel title should state **Checkout 5xx ratio — 5m**, not merely "Error".
- Description should state **5xx / all eligible HTTP requests**, 5-minute window, and env/route filters.
- If numerator/denominator come from logs or attempts, state **log-line ratio** or **attempt failure ratio** explicitly.

### 14.3. Variables and Chained Filters

Variables such as `env`, `service`, `region`, and `route` must be applied **identically to both numerator and denominator**. Updating a variable on one side while forgetting the other yields a plausible-looking ratio with the wrong scope.

When Multi-value/All is enabled, check the interpolated query:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}",
    status=~"5.."
  }[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

### 14.4. Transformations Can Skew Scope

If a panel combines multiple queries via transformations:

- Check **Reduce**, **Join by field**, **Merge series/tables**, and **Labels to fields**.
- Ensure numerator and denominator join on identical keys.
- Never join solely by `service` if data still varies by `region` or `tenant`.
- Do not take `Last` of the numerator at one timestamp and `Last` of the denominator at a different timestamp without understanding alignment.
- Inspect data before and after transformations via **Inspect → Data**.

Whenever possible, compute the ratio inside PromQL/SQL/LogQL where semantics are explicit and return a single field to the panel.

## 15. Error Ratios, SLOs, and Alert Rules

### 15.1. Visual Thresholds

For example, a panel turns yellow at **1%** and red at **5%**. These are **visual thresholds** helping viewers gauge severity; they do not automatically generate alerts.

### 15.2. Alerts Need Conditions and Minimum Sample Volume

An illustrative rule might require:

- Error ratio **> 5%**.
- Sufficiently high request rate, e.g. **> 1 request/s**.
- Condition sustained for **5 minutes**.
- Explicit No Data/Error handling.
- Labels/annotations and notification routing.

Illustrative PromQL logic (assuming aligned `service`/`region` definitions):

~~~promql
(
  error_ratio_by_service > 0.05
)
and on (service, region)
(
  request_rate_by_service > 1
)
~~~

`error_ratio_by_service` and `request_rate_by_service` here represent **predefined recording rules or expressions**; ensure identical labels and evaluation intervals. A minimum traffic floor prevents a handful of requests from triggering huge ratios, though it must not be used to hide low-traffic failures if the service carries strict availability requirements.

### 15.3. Error Budgets and Burn Rate

Error ratios feed into SLOs. If an availability SLO is **99.9%**, the corresponding error budget is **0.1%** per the SLI definition. A 5% error ratio vastly exceeds that budget, yet alerting design must consider **short/long windows, burn rate, and traffic**.

Do not apply one blanket threshold across all services. Choose thresholds based on SLOs, user impact, volume, and operational policy.

### 15.4. Pending and No Data

Alert rules have their own evaluation intervals and pending periods. **Do not** infer a Firing alert just because a panel is red. When the denominator is 0 or the query lacks data, decide whether the rule enters No Data/Error per operational requirements; never coerce results to 0% merely to silence alerts.

## 16. Common Pitfalls

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Production numerator, all-env denominator | Mismatched cohorts | Apply identical `env` selector |
| Checkout numerator, system-wide denominator | Mismatched service scope | Same `service` or identical grouping |
| Route A numerator, all-route denominator | Mismatched endpoint scope | Same route template |
| 5m numerator, 1h denominator | Mismatched time windows | Identical `rate`/`increase` window |
| Averaging per-instance error ratios | Not weighted by traffic | Sum errors / sum requests |
| `sum(counter)` before `rate` | Can hide per-instance resets | `rate` per series, then `sum` |
| Using raw cumulative counters | Does not reflect target window | Use `rate()`/`increase()` |
| `5xx / 2xx` | Denominator excludes 3xx/4xx yet is called total requests | Define business-accurate denominator |
| Calling `status!~"2.."` 5xx | Includes non-5xx codes | Use `status=~"5.."` if that is the definition |
| Calling `ERROR logs / all logs` request error ratio | Log lines are not requests | Use request counters or full-coverage completion logs |
| Displaying 0/0 as 0% | No requests treated as zero errors | Display No traffic / Not enough data |
| `or vector(0)` hiding No data | Missing telemetry becomes zero | Default only when semantics are verified |
| Assuming absent numerator series always means 0 | Could be broken instrumentation/scrape | Check denominator and telemetry health |
| Per-region ratio divided by service-wide denominator | Unaligned grouping labels | Keep `region` on both sides |
| Wrong vector matching | Mismatched labels/cardinality | Group by identical keys; check `on`/`group_left` |
| Entering threshold `5` for raw 0–1 | Wrong percentage scale | Use `0.05` |
| Viewing ratio without volume | Small sample sizes make ratios volatile | Display total requests and errors |
| Variable applied to only one side | Numerator/denominator measure different cohorts | Share filters/variables identically |
| Numerator counts retries, denominator counts logical requests | Mixed units of observation | Pick attempt ratio or logical request ratio |
| Same panel name with different query windows | Unfair comparison | State window clearly and standardize queries |

## 17. Incident Scenario: Error Ratio Spikes After Deployment

Suppose `checkout` deploys a new version at **14:05**. The dashboard shows:

| Metric | Before deploy (13:55–14:05) | After deploy (14:05–14:15) |
|---|---:|---:|
| Requests | 60,000 | 50,000 |
| HTTP 5xx | 120 | 2,500 |
| Error ratio | 0.2% | 5.0% |
| p95 latency | 280 ms | 950 ms |

Calculations:

\[
120/60000=0.2\%
\]

\[
2500/50000=5\%
\]

Both intervals are 10 minutes long and cover the same service/env/cohort. Therefore, the comparison is valid provided filters and request/error definitions remained unchanged.

### 17.1. Investigation Sequence

1. Open **Query inspector** to verify numerator/denominator share `env`, `service`, `route`, and time window.
2. Inspect **request volume** and absolute error counts, not percentages alone.
3. Break down by `version` or `region` if instrumentation supports it.
4. Open **Time series** to pinpoint when the error ratio began climbing.
5. Use **Loki** to find checkout error logs within the exact window and filters.
6. Use **Tempo** to open traces with actual trace IDs to identify slow/failing spans.
7. Check rollouts, dependencies, and configuration changes.
8. After mitigation, verify error ratio, request volume, p95, and telemetry health all recover.

### 17.2. A Deceptive and Dangerous Finding

Suppose an old query computed:

- Numerator: 2,500 errors from production checkout.
- Denominator: 100,000 requests from checkout across both production and staging.

The result displayed **2.5%**. Fixing the scope to a production-only denominator of 50,000 yields **5%**.

The old dashboard **understated the error impact by half** because the denominator included out-of-cohort traffic. The division was mathematically valid, yet wrong in scope.

### 17.3. Evidence-Based Conclusion

You can state: **production checkout's 5xx error ratio increased from 0.2% to 5% across two 10-minute windows under the same definition** once queries and data are verified.

You cannot yet conclude the deployment is the sole root cause without correlating logs/traces, dependencies, and change timestamps. Temporal correlation is an investigative lead, not standalone causal proof.

## 18. Hands-On Exercise with Sample Data

### 18.1. Regional Data Table

Given two regions:

| Region | Total requests | 5xx errors |
|---|---:|---:|
| apac | 9,000 | 90 |
| eu | 1,000 | 100 |
| **Total** | **10,000** | **190** |

Calculations:

- APAC: 90 / 9000 = **1%**.
- EU: 100 / 1000 = **10%**.
- Service-wide: 190 / 10000 = **1.9%**.
- Mean of the two regional ratios: (1% + 10%) / 2 = **5.5%** — not the request-weighted overall ratio.

### 18.2. Testing the Regional Query

~~~promql
sum by (region) (
  rate(http_requests_total{
    env="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (region) (
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

Verify the output contains two series (`apac`/`eu`) on a 0–1 ratio scale. If one region is missing, determine whether there was no traffic, no series, or a wrong filter before drawing conclusions.

### 18.3. SQL Exercise

Using the hypothetical `http_requests` table with one row per request:

~~~sql
SELECT
  region,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600) AS errors,
  COUNT(*) AS requests,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600)::numeric
    / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_requests
WHERE ts >= TIMESTAMP '2026-01-01 10:00:00'
  AND ts <  TIMESTAMP '2026-01-01 10:10:00'
  AND env = 'prod'
  AND service = 'checkout'
GROUP BY region
ORDER BY region;
~~~

These are hypothetical timestamps for exercise practice; in real Grafana dashboards use appropriate time macros. Confirm each row represents one eligible request with no join duplicates.

### 18.4. Edge Test Cases

| Numerator | Denominator | Expected interpretation |
|---:|---:|---|
| 0 | 100 | 0% |
| 1 | 100 | 1% |
| 5 | 100 | 5% |
| 10 | 100 | 10% |
| 0 | 0 | Undefined / No traffic |
| 2 | 0 | Contradictory data or inconsistent instrumentation scope; investigate |
| No data | 100 | Numerator telemetry absent; treat as 0 only if metric contract confirms |
| 5 | No data | Insufficient denominator data to compute ratio |

**Never let panels silently convert undefined cases into 0%.**

## 19. Query and Dashboard Design Checklist

- [ ] Defined the exact **unit of observation**: request, attempt, transaction, message, or log event.
- [ ] Numerator is the subset of errors within the exact cohort of the denominator.
- [ ] Identical `env`, `tenant`, `service`, `region`, `route`, `method`, and `version` as required.
- [ ] Identical exclusion policies for health checks, synthetic traffic, canceled requests, or retries.
- [ ] Identical time windows and evaluation timestamps.
- [ ] Computed `rate`/`increase` on counters before `sum`.
- [ ] Aggregated `sum(errors) / sum(requests)`, rather than unweighted averaging of smaller ratios.
- [ ] Kept identical grouping labels and understood vector matching.
- [ ] Verified `status=~"5.."` matches the SLI error definition.
- [ ] Did not label `status!~"2.."` as a 5xx ratio.
- [ ] Checked whether absent numerator series means zero errors or missing telemetry.
- [ ] Distinguished 0/0, No data, null, NaN, and stale data.
- [ ] Did not use `or vector(0)` to hide missing data.
- [ ] Displayed request volume/error count alongside the ratio.
- [ ] Verified raw 0–1 unit with `Percent (0.0–1.0)` or 0–100 scale.
- [ ] Checked Grafana variables interpolate identically on both sides.
- [ ] Used Query inspector/Inspect Data to verify queries and labels.
- [ ] Did not treat log-line ratio as request error ratio when logs do not map 1:1 to requests.
- [ ] Distinguished visual thresholds from alert rules.
- [ ] Tested with sample data, edge cases, and zero-denominator scenarios.
- [ ] Saved and reopened the dashboard to verify queries, units, and legends.

## 20. Self-Check Questions

**Q1.** A query divides production checkout 5xx by all requests across all services. Does this compute the valid production checkout error ratio?

**Q2.** Numerator and denominator share `service` but differ in `region` grouping. What can happen?

**Q3.** Why must `rate()` be applied per counter series before `sum()`?

**Q4.** Instance A has 9,900 requests and 99 errors; instance B has 100 requests and 50 errors. What is the service-wide error ratio?

**Q5.** Why is the mean `(1% + 50%) / 2` not the request-weighted ratio across those two instances?

**Q6.** Numerator is 0 and denominator is 0. Can you display 0%?

**Q7.** Why is `ERROR log lines / all log lines` not automatically a request error ratio?

**Q8.** A request retries three times, failing each time; the denominator counts one logical request. What is the resulting ratio measuring, and where is the flaw?

**Q9.** To compute error ratio by `service,region`, which labels must numerator and denominator `sum by`?

**Q10.** A dashboard has raw ratio `0.04` but displays `0.04%`. What should you check?

**Q11.** Should you add `or vector(0)` to every numerator lacking series?

**Q12.** If the denominator has data while the numerator has no series, under what conditions may you treat the numerator as 0?

### Suggested Answers

1. **No.** The denominator must filter the same `service`/`environment` as the numerator.
2. The query may fail to match or compute an out-of-cohort ratio; use identical grouping or intentional vector matching.
3. To handle per-instance counter resets properly before aggregating.
4. `149 / 10,000 = 1.49%`.
5. Because it weights both instances equally despite vastly different request volumes.
6. **No.** `0/0` is undefined; display No traffic / Not enough data.
7. One request can emit many logs or zero logs; logs may be sampled/dropped.
8. It mixes attempt counts with logical request counts; align the unit of observation.
9. Both `service` and `region` on both sides.
10. Unit setting: `Percent (0.0–1.0)` vs. `Percent (0–100)`, and whether the raw query multiplied by 100.
11. **No.** It can hide No data/scrape failures and drop labels.
12. When instrumentation guarantees error series are created only upon errors, the denominator is complete, and telemetry health is monitored independently.

## 21. Takeaways

A **trustworthy error ratio** does not start with division; it starts by defining **what is being counted**. The numerator must be the error subset within the **exact same cohort** as the denominator; both sides must match in environment, service, tenant, route/region, unit of observation, filters, and time window. With Prometheus counters, apply **`rate`/`increase` per series before aggregating**, preserve identical labels, and compute **total errors / total requests** for a traffic-weighted ratio.

When the denominator is 0, the query is empty, or telemetry is incomplete, never force the output to **0%**. Distinguish **zero errors during real traffic**, **no traffic**, **no data**, and **query errors**. Present error ratios next to request volume, latency, and source health; use Loki/Tempo to investigate root causes; and configure dedicated alert rules for alerting. That way, a percentage shown in Grafana accurately reflects the exact request population operators care about, rather than merely looking like a plausible division.
