# Ratios from Summed Numerators and Denominators Instead of Averaging Separate Ratios

## 1. A Dashboard Can Be Off by More Than 20x Even When Every Metric Is Accurate

Imagine a payment service running on two instances. Over the same observation window:

| Instance | Total requests | HTTP 5xx requests | Separate error ratio |
| --- | ---: | ---: | ---: |
| `api-a`, low traffic | 10 | 9 | 90% |
| `api-b`, high traffic | 1,000 | 10 | 1% |
| **Whole service** | **1,010** | **19** | **?** |

Taking the arithmetic mean of the two ratios gives:

\[
\frac{90\%+1\%}{2} = 45.5\%.
\]

Yet real users sent **1,010 requests**, of which **19 failed**. The true service-wide error ratio is:

\[
\frac{9+10}{10+1,000}\times100\%
=\frac{19}{1,010}\times100\%\approx1.881\%.
\]

**45.5% and 1.881% do not represent the same question.** The 45.5% average gives **every instance equal weight**, even though one instance serves 100 times as much traffic as the other. The 1.881% figure answers the operational question: **"Across all requests handled by the service, what percentage failed?"**

In Prometheus, that entire difference often comes down to **where `sum()`, `avg()`, and the division operator sit**. When building service-level indicators (SLIs), error budgets, Grafana dashboards, or alerting rules, putting them in the wrong order causes false pages or hides real outages.

This lesson belongs to the **Aggregations** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, connecting the time-series model, scraping, discovery/relabeling, label design, and PromQL with recording/alerting rules, TSDB, Grafana, cardinality, and performance. This lesson focuses on **aggregating numerators and denominators properly by unit of observation**.

After this lesson, you will be able to:

- Prove the **ratio of sums** formula and the conditions under which it holds.
- Distinguish per-instance averages from request/event/connection-capacity ratios.
- Write PromQL for HTTP error ratio, success ratio, HikariCP pool occupancy, and histogram means.
- Place `rate()` before `sum()` when measurements come from multi-replica Counters.
- Keep `by (...)` labels consistent between numerator and denominator so vector matching divides properly.
- Handle uninitialized numerators, empty denominators, zero traffic, resets, and missing data without dressing up dashboards.
- Write recording rules, alerts, and a verification lab with two instances carrying sharply skewed traffic.

## 2. Proof: The "Ratio of Sums" Is a Weighted Average

Let:

- `n_i` be the **count of qualifying events on instance i** (numerator, e.g., failed requests).
- `d_i` be the **total valid events on instance i** (denominator, e.g., all requests).
- `r_i = n_i/d_i` be the individual ratio, when `d_i > 0`.

Across multiple instances, the ratio over all events is:

\[
R_{\text{global}}=\frac{\sum_i n_i}{\sum_i d_i}.
\]

Since `n_i=d_i r_i`, we can rewrite this as:

\[
R_{\text{global}}
=\frac{\sum_i d_i r_i}{\sum_i d_i}
=\sum_i w_i r_i,
\qquad
w_i=\frac{d_i}{\sum_j d_j}.
\]

This is a **weighted average**, weighted by the observation volume on each instance. In our example:

\[
w_a=\frac{10}{1,010}, \qquad
w_b=\frac{1,000}{1,010}.
\]

Therefore:

\[
R_{\text{global}}
=\frac{10}{1,010}\times90\%
 + \frac{1,000}{1,010}\times1\%
\approx1.881\%.
\]

By contrast, the expression:

\[
R_{\text{unweighted}}=\frac{1}{k}\sum_i r_i
\]

assigns every instance **the exact same weight `1/k`**. It can be useful if the real question is **"what is the error ratio of a typical instance?"**, yet it is not the ratio across all requests.

### 2.1. When Do Both Formulas Match?

Both formulas produce the same result only in special cases, such as:

1. All `d_i` are equal and non-zero: every instance has the same event volume, giving equal weights.
2. All `r_i` are equal: even if `d_i` differs, individual ratios are identical.
3. Coincidental numerical cancellation; never rely on this.

Whenever traffic is distributed **unevenly** across replicas, zones, routes, or clusters, the divergence can be huge.

### 2.2. Conditions for Division to Be Meaningful

Ratio of sums is valid only when:

- The numerator is a **subset of** the denominator, drawn from the same observation population (same time window, filters, labels/semantics).
- Numerator and denominator share compatible units (e.g., requests/requests, errors/requests, active connections/max connections).
- Aggregated elements **do not double-count** the same event if targeting a ratio over unique events.
- Total denominator is **greater than 0** at the point a ratio is reported.
- Weights match the question (request volume, transaction count, pool capacity, etc.).

If the goal is "what is the failure probability of a random request?", request count is the right weight. If the goal is "what is the failure rate of a random instance?", an instance-level average may be appropriate—just **name it clearly** so it is never mistaken for a service error rate.

## 3. PromQL Order: Rate Each Counter First, Aggregate Second, Divide Last

Counters are scraped as separate series per `instance`, `status`, `route`, or `code`. To compute a service-wide error ratio over a 5-minute window, use:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

**Three layers in strict order:**

1. `rate(...[5m])`: converts each **Counter series** into increments/second, handling resets **per instance/label set**.
2. `sum by (service) (...)`: sums request rates of series sharing `service`, **dropping instance/status/route** while keeping `service`.
3. `/`: divides **total error rate** by **total request rate** for the same service, yielding a dimensionless ratio.

~~~mermaid
flowchart TD
    A["Counter series by instance and status"] --> R["rate each series over W=5m"]
    R --> E["Filter 5xx errors → sum by(service)"]
    R --> T["All statuses → sum by(service)"]
    E --> DIV["error rate = errors_per_sec / requests_per_sec"]
    T --> DIV
    DIV --> OUT["One ratio per service"]
~~~

Never invert the order merely to make an expression look shorter.

### 3.1. Common Mistake: Averaging Per-Instance Ratios

~~~promql
# Wrong if you want the service-wide error ratio.
avg by (service) (
  (
    sum by (service, instance) (
      rate(http_requests_total{job="api",status=~"5.."}[5m])
    )
  )
  /
  (
    sum by (service, instance) (
      rate(http_requests_total{job="api"}[5m])
    )
  )
)
~~~

This computes a ratio for each `(service, instance)` and then **averages the ratios across present instances**. In the opening example, it produces roughly 45.5%, not 1.881%.

It is not a syntax error in `avg()`. It answers a **different question**, where every instance gets an equal vote.

### 3.2. Wrong Ordering with Counter Resets

~~~promql
# Avoid summing Counters across replicas before running rate.
rate(
  (sum by (service) (http_requests_total))[5m:]
)
~~~

In this subquery, Counters across replicas are summed before `rate()` inspects each series. If one instance restarts and its Counter resets, growth on another instance can mask the reset and break `rate()` reset detection.

**Rule:** `sum(rate(counter[5m]))`, not `rate(sum(counter))`. The `[5m]` window needs enough samples; never write `rate(counter[15s])` just because the scrape interval is 15 seconds.

### 3.3. Rate of Sum vs. Sum of Rates

In calculus over smooth functions, the derivative of a sum equals the sum of derivatives. Prometheus, however, deals with **Counter resets and unsynchronized scrapes**, so summing Counters upfront breaks reset detection. Always run `rate()` per series before `sum()` on multi-instance Counters.

For Gauges, direct sums are valid:

~~~promql
sum by (service) (hikaricp_connections_active)
~~~

Never apply `rate()` to a Gauge just to mimic HTTP Counter formulas.

## 4. Multi-Dimensional Numeric Example and Keeping Matching Labels

Suppose metrics carry labels:

~~~text
http_requests_total{service="checkout",environment="prod",instance="a",status="200"}
http_requests_total{service="checkout",environment="prod",instance="a",status="500"}
http_requests_total{service="checkout",environment="prod",instance="b",status="200"}
http_requests_total{service="checkout",environment="prod",instance="b",status="500"}
http_requests_total{service="inventory",environment="prod",instance="c",status="200"}
~~~

Error ratio by **service + environment**:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

The result has at most one element per `(service, environment)` label set present on **both sides** of the division.

### 4.1. What Happens If `environment` Is Omitted?

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

When both production and staging are matched, they get merged into one service. That can **make the production error ratio look artificially small** if staging sends lots of clean traffic, or vice versa. Only merge environments when that is genuinely the intended denominator.

### 4.2. What If Numerator and Denominator Keep Different Labels?

~~~promql
# Avoid: numerator has service + instance, denominator has only service.
sum by (service, instance) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Arithmetic between two instant vectors **matches by labels**. When one side carries `instance` and the other does not, elements fail to pair and the result is **empty**, not ratio 0. Do not patch this with `group_left` when you want a service ratio: simply aggregate **both sides to the exact same label set**.

### 4.3. Use `without()` or `by()`?

Two aggregation styles:

~~~promql
# Explicitly retain desired reporting dimensions.
sum by (service, environment) (
  rate(http_requests_total[5m])
)

# Drop specific dimensions, retain all remaining ones.
sum without (instance, status, uri) (
  rate(http_requests_total[5m])
)
~~~

They are **equivalent only when** the surviving label sets are identical. If metrics also carry `pod`, `cluster`, `namespace`, or `method`, `without(instance,status,uri)` preserves those dimensions and fragments the results. For service-level SLIs, `by(service,environment)` is usually clearer and easier to review.

### 4.4. Avoid Counting the Same Request Twice

If exporters emit two series describing the same request in two ways (such as an application metric and an ingress metric), aggregating without separating sources can **double-count**. Ratio of sums is accurate only when elements genuinely form one consistent measurement population.

Specify source, `job`, `service`, and observation scope before aggregating. Never assume `sum()` deduplicates automatically.

## 5. HTTP Error Rate, Success Rate, and SLOs

### 5.1. Error Ratio by Service

~~~promql
# Numerator: 5xx HTTP requests per second.
sum by (service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)

# Denominator: total HTTP requests per second.
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Divide the two results:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

A result of 0.02 means **2%** provided the numerator is a subset of the denominator with matching scope and time window. Grafana can format this with unit **Percent (0.0–1.0)**; do not multiply by `*100` while also choosing a percent unit that multiplies by 100, or it will render 200%.

### 5.2. Success Ratio by Service

~~~promql
sum by (service) (
  rate(http_requests_total{job="api",status!~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

This treats every **non-5xx** status as success. That is a simplified definition: in real systems, 4xx might be valid client behavior or countable failures, 499s/timeouts might live under another metric/label, and ingress might reject requests before they reach the application.

SLIs **are not decided by aggregation math**; you must explicitly define **which events are good, bad, and valid**, pick a unified source, and ensure good + bad cover valid requests.

### 5.3. Do Good Plus Bad Always Equal Total Requests?

For a ratio to hold cleanly:

~~~text
valid requests = good requests + bad requests
~~~

assuming the two sets do not overlap and omit nothing. You can cross-check in PromQL:

~~~promql
# Difference between all statuses and 2xx + 5xx
# (meaningful only if valid is defined strictly as those two groups).
sum by (service) (rate(http_requests_total[5m]))
-
(
  sum by (service) (
    rate(http_requests_total{status=~"2.."}[5m])
  )
  +
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
)
~~~

If 3xx/4xx occur or label combinations are absent, this difference can be non-zero or empty due to vector matching. Do not treat this illustrative check as a universal invariant across every HTTP app; **design your actual good/bad/valid sets** first.

### 5.4. Error Budget Over a Time Window

Over a 1-hour window:

~~~promql
sum by (service) (
  increase(http_requests_total{status=~"5.."}[1h])
)
/
sum by (service) (
  increase(http_requests_total[1h])
)
~~~

`increase()` estimates Counter growth over the hour with reset handling and extrapolation, potentially returning fractional values. When numerator and denominator share the **same window**, this ratio approximates the fraction of requests over the hour. Avoid "averaging 60 per-minute error ratios" if per-minute traffic varies; for an hourly ratio, use **total errors / total requests** across the hour.

## 6. Why Averaging Ratios Over Time Can Also Be Wrong

This issue is not limited to across instances. Time intervals with different traffic volumes also need proper weighting.

| Interval | Requests | Errors | Error ratio |
| --- | ---: | ---: | ---: |
| Minute A | 10 | 5 | 50% |
| Minute B | 1,000 | 10 | 1% |
| **Both minutes** | **1,010** | **15** | **1.485%** |

Average of the two per-minute ratios:

\[
\frac{50\%+1\%}{2}=25.5\%.
\]

Yet the ratio over **all requests across both minutes**:

\[
\frac{5+10}{10+1,000}\approx1.485\%.
\]

Therefore, for request-based SLIs:

- Do not use `avg_over_time(error_ratio[1h:1m])` and call it the hourly request error ratio, unless every minute has equal traffic or your definition is literally "a typical minute".
- Use the **same one-hour window** on the underlying Counters via `sum(increase(errors[1h])) / sum(increase(requests[1h]))`.
- If recording rules store numerator/denominator rates, keep **both** so downstream queries can re-aggregate with weights; storing only the precomputed ratio cannot reconstruct an exact full-period ratio.

### 6.1. Computing Burn Rate from the Proper Ratio

If an SLO permits 0.1% errors (error budget fraction `0.001`), the service's burn rate is:

\[
\text{burn rate}
=\frac{R_{\text{error}}}{0.001}.
\]

With `R_error=0.01` (1%), burn rate = **10**. Use the service-wide ratio from total error counts / total request counts. Never average per-instance burn rates ignoring request volumes.

An illustrative PromQL expression:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
)
/
0.001
~~~

This covers **only one window**; multi-window SLO burn-rate alerting requires paired fast/slow windows, traffic guards, and proper alerting policies.

## 7. Not Every Case Calls for Request Weighting

### 7.1. HikariCP Connection Pools: Weight Is Capacity

Suppose two JDBC pools:

| Pool | Active connections | Max connections | Individual occupancy |
| --- | ---: | ---: | ---: |
| Small pool | 9 | 10 | 90% |
| Large pool | 10 | 100 | 10% |
| **Total** | **19** | **110** | **17.273%** |

Averaging `(90% + 10%)/2 = 50%` gives the occupancy of **a randomly chosen pool**. Meanwhile, utilization of **total connection capacity** is:

\[
\frac{9+10}{10+100} \times 100\%
\approx17.273\%.
\]

PromQL:

~~~promql
# Ratio of total borrowed connections to total pool capacity.
sum by (service) (
  hikaricp_connections_active{job="spring-boot"}
)
/
sum by (service) (
  hikaricp_connections_max{job="spring-boot"}
)
~~~

This is a **Gauge/Gauge ratio**; do not apply `rate()` because `active` and `max` are instantaneous counts.

**Critical warning:** the overall ratio can look low while one small pool is **completely saturated**. For diagnostic alerting, keep separate panels/alerts for `active/max` by `instance,pool` and `pending`. Aggregate pool ratio tells overall capacity, **never replacing per-bottleneck monitoring**.

### 7.2. Kubernetes Resource Utilization

Total CPU usage divided by total CPU quota/limit makes sense only when numerator and denominator cover the exact same workload population (containers with limits vs. without limits, CPU cores vs. seconds/second). When some workloads omit CPU limits, the denominator **undercounts** relative to the numerator, skewing plain division.

Before writing `sum(CPU used) / sum(CPU allowed)`, verify a consistent **inventory** and matching units. For CPU usage Counters, compute `rate(container_cpu_usage_seconds_total[5m])` before aggregating; for configured resource limits (Gauges), sum directly.

### 7.3. Sometimes a Per-Instance Average Is Actually What You Want

If the question is "average CPU utilization **of an instance**" or "which region's users suffer worse experience", request-weighting is not always appropriate. Every calculation must explicitly state its **sampling unit**: request, user, instance, pool, core, cluster, or point in time.

**Conclude `sum(n)/sum(d)` is right only when numerator and denominator genuinely define the ratio you want to measure.** It is not a blind trick to replace every `avg()`.

## 8. Histograms: Mean from Summed `_sum`/`_count`, Not Averaging Per-Instance Means

### 8.1. Classic Histograms

Micrometer, Prometheus clients, or exporters expose:

~~~text
http_request_duration_seconds_sum{service="checkout",instance="a"} 120.0
http_request_duration_seconds_count{service="checkout",instance="a"} 100
http_request_duration_seconds_sum{service="checkout",instance="b"} 300.0
http_request_duration_seconds_count{service="checkout",instance="b"} 1000
~~~

Values are illustrative cumulative Counters. Separate means:

~~~text
a: 120/100 = 1.2 seconds/request
b: 300/1000 = 0.3 seconds/request
avg(mean a, mean b) = 0.75 seconds/request   ← per-instance average
~~~

Mean across **all observations**:

\[
\frac{120+300}{100+1,000}
=\frac{420}{1,100}
\approx0.382\ \text{seconds/request}.
\]

In PromQL, compute from **Counter rates**:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

The order **rate → sum → divide** gives the mean latency across the window's request population while handling Counter resets. Never write `avg by(service)(rate(_sum)/rate(_count))` when instances carry unequal traffic.

### 8.2. Native Histograms

Native histograms store the distribution inside `http_request_duration_seconds`. Service-wide mean:

~~~promql
histogram_avg(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Or explicitly written as a ratio of sums:

~~~promql
histogram_sum(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
/
histogram_count(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

`histogram_sum` and `histogram_count` extract float quantities from native histograms. Never write `sum by(service)(histogram_avg(rate(...)))`: that is a **sum of separate means**, not an overall mean. Never `avg` per-instance means when histograms have different counts.

### 8.3. Fraction of Requests Under a Latency Threshold from Classic Buckets

For classic histograms, `http_request_duration_seconds_bucket{le="0.3"}` is a Counter **accumulating observations ≤0.3 seconds**; `le="+Inf"` captures all observations:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

This is the service-wide ratio of **requests below the threshold / total requests**, not an average of per-instance percentages.

**Requirement:** bucket `le="0.3"` must literally exist in the histogram schema. If only `le="0.25"` and `le="0.5"` exist, do not pretend a `0.3` bucket is present; adjust the threshold, reconfigure bucket boundaries, or adopt an appropriate estimation method.

### 8.4. Native Histogram Latency Fraction

An equivalent calculation in purpose:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

The result is an **estimate** of observations between 0 and 0.3 seconds, subject to native histogram bucket resolution; it is not guaranteed to match a classic bucket ratio identically when bucket layouts differ.

### 8.5. Do Not Average Per-Instance p95s

For classic histograms:

~~~promql
# CORRECT: sum bucket rates first, then compute p95.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Do not compute:

~~~promql
# CANNOT treat average of per-instance p95s as service-wide p95.
avg by (service) (
  histogram_quantile(
    0.95,
    sum by (service, instance, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
  )
)
~~~

**Quantiles do not combine linearly.** Even weighting per-instance p95s by request counts rarely produces the true p95 of the pooled distribution. To get service-wide p95, **merge distributions first and compute the quantile afterward**, accepting bucket estimation error, or use suitable raw distribution data.

## 9. Pitfalls with Zero Denominators, Vanished Series, and Mismatched Labels

### 9.1. A Zero Denominator Is Not an Absent Denominator

| Numerator | Denominator | PromQL result when labels match | Interpretation |
| ---: | ---: | --- | --- |
| 19 | 1,010 | `0.01881` | Meaningful ratio |
| 0 | 1,010 | `0` | Traffic present, zero matching events |
| 0 | 0 | `NaN` | No observation population to form a ratio |
| 5 | 0 | `+Inf` | Inconsistent inputs or division by zero |
| Element present | No denominator series with matching labels | **Empty vector** | No vector match pair |
| No numerator | Denominator present | **Empty vector** | Cannot divide a nonexistent element |

A `0/0` ratio does not mean "0% errors": zero requests were observed. By contrast, if total denominator traffic is positive and numerator is confirmed 0, 0 is a valid ratio.

### 9.2. Numerator Counter Series Not Yet Initialized

Many apps emit the `status="500"` Counter label combination only when the first 500 occurs. While traffic flows cleanly with **no 5xx yet**, the query:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
~~~

may be **empty** (no error series) instead of returning 0. Meanwhile, the total:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

has data. Direct division causes any service without errors to disappear from the output.

One way to backfill 0 **conditioned on an active denominator**:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(http_requests_total[5m])
    )
  )
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

The `or on(service)` branch creates a 0 numerator **only for services that already have a total-requests series**; it never invents services out of thin air. Still, even when scrapes fail or traffic pauses, old samples in the window can linger in `rate()`, so **keep separate `up` and data-freshness checks**.

### 9.3. Handling a Truly Zero Denominator

When traffic rate is 0, the ratio is undefined; dashboards can **hide the point**, display "insufficient traffic", or render a distinct state instead of forcing 0%. For instance, keep only services above a traffic threshold:

~~~promql
(
  (
    sum by (service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
    or on (service)
    (
      0 * sum by (service) (
        rate(http_requests_total[5m])
      )
    )
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
)
and on (service)
(
  sum by (service) (
    rate(http_requests_total[5m])
  ) > 0
)
~~~

The `and` filters to keep a service group only when its denominator is positive. For alerting, pick a **meaningful minimum traffic threshold** like 1 RPS rather than `> 0` to avoid paging on a handful of requests.

### 9.4. `clamp_min` Does Not Turn Missing Data into Data

~~~promql
sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
/
clamp_min(
  sum by (service) (rate(http_requests_total[5m])),
  1e-9
)
~~~

`clamp_min` avoids exact division by 0 **when a float sample exists in the denominator**. It **does not create a denominator if the vector is empty**, does not fix mismatched labels, and does not make a low-traffic ratio meaningful. Be careful: dividing by a tiny constant can produce gigantic ratios if numerator and denominator are slightly out of sync.

### 9.5. Avoid `or vector(0)` Across Every Service

~~~promql
# Misleading: injects an extra labelless 0 sample.
http_requests_total{status=~"5.."} or vector(0)
~~~

`vector(0)` has an empty label set, so `or` against series carrying `service/instance` labels fails to backfill zero per series. It can spawn a stray unnamed 0 row in Grafana or alter semantics under aggregation.

Derive a baseline from an **existing denominator with matching aggregated labels**, like `0 * sum by(service)(rate(total[5m]))`, when business logic permits, and always display data freshness/`up`.

## 10. Bias from Filtering Data or Dropping Zero-Traffic Instances

### 10.1. An Instance with Denominator 0

Suppose three instances:

| Instance | Errors | Requests | Separate ratio |
| --- | ---: | ---: | --- |
| A | 1 | 10 | 10% |
| B | 2 | 100 | 2% |
| C | 0 | 0 | Undefined |

Service-wide ratio is:

\[
\frac{1+2+0}{10+100+0}\approx2.727\%.
\]

Never plug instance C into `avg(r_i)` as "0%" or "100%", because it has **zero observations**. Likewise, never use `count(instances)` instead of request counts as weights if the goal is a request-level ratio.

### 10.2. Low-Traffic Instances Produce Extreme Ratios

An instance receiving 1 failed request has a 100% error ratio, which does not mean 100% of the service is failing. Per-instance ratio charts are notoriously noisy at low volume, which is why you should **view both ratios and absolute request counts**.

### 10.3. Confusing Service-Level with "Average of Groups"

A similar mistake shows up across zones:

~~~promql
# Wrong when you want a request-weighted ratio across regions:
avg by (service) (
  sum by (service, zone) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (service, zone) (
    rate(http_requests_total[5m])
  )
)
~~~

If one zone handles 99% of traffic, a simple mean of zone ratios misrepresents a typical request's experience. The right query **service-wide**:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

**Another perspective:** some SLOs aim to protect every **user** equally rather than every request. Those require telemetry and SLIs explicitly keyed by users/transactions rather than defaulting to request-weighted ratios.

### 10.4. Simpson's Paradox and Grouping

When traffic mix shifts across groups, the overall ratio can rise or fall even when every individual group improves. This is **Simpson's paradox**: changing denominator composition skews the aggregate.

For instance, if traffic shifts from a fast, reliable route to a complex, error-prone route, overall error ratio worsens even though both routes got better. Therefore:

- The overall SLI tracks aggregate user experience and the SLO.
- Breakdown panels by `route`, `region`, and `status_class` explain traffic-mix shifts.
- Never replace the overall SLI with an average of subgroup ratios; inspect **both views** during triage.

## 11. Recording Rules: Store Numerator and Denominator Before Storing the Ratio

A reusable design:

~~~yaml
groups:
  - name: service-http-sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api",status=~"5.."}[5m])
          )

      - record: service:http_error_ratio:rate5m
        expr: |
          (
            service:http_5xx:rate5m
            or on (service, environment)
            (
              0 * service:http_requests:rate5m
            )
          )
          /
          service:http_requests:rate5m
~~~

These are illustrative recording rules. `interval: 30s` must align with `scrape_interval`, the `[5m]` window, and Prometheus CPU load. If `service:http_requests:rate5m` is absent due to instrumentation or scrape failure, the zero fallback **does not fabricate** a denominator; the ratio stays empty. When the denominator is 0, the ratio can still be `NaN`.

**Why store numerator and denominator separately:**

1. You can plot **requests/s and errors/s** alongside the ratio.
2. You can roll up from `zone` to `region` or `service` to `platform` via total numerator / total denominator—provided the recorded series still retain those grouping labels.
3. You can diagnose whether a missing ratio comes from missing inputs.
4. You can recompute ratios over other windows or observation units from raw counters when needed, rather than being stuck with unweighted ratios.

**Note:** if recording rules keep only `service,environment`, you cannot extract **per-instance** ratios from them because `instance` was dropped. Choose the right aggregation granularity upfront.

### 11.1. Never Store a Ratio and Average It Again

~~~promql
# Do not treat this as production error ratio when env/zone traffic differs.
avg by (service) (service:http_error_ratio:rate5m)
~~~

To roll up across zones, record **numerator** and **denominator** metrics per zone, then compute:

~~~promql
sum by (service) (service_zone:http_5xx:rate5m)
/
sum by (service) (service_zone:http_requests:rate5m)
~~~

The latter assumes two `service_zone:*` recording series already exist at `(service,zone)` granularity; they do not come automatically from the three rules above.

### 11.2. Aliases and Label Alignment in Recording Rules

When adding labels such as `cluster`, `environment`, or `namespace`, keep identical label sets on both numerator and denominator. Matching label sets let arithmetic division pair 1-to-1 naturally. Never use `ignoring(instance) group_left` to "patch" mis-aggregated series; that repeats the denominator across multiple numerators and distorts ratio semantics.

## 12. Alerting Rules: High Ratios Need Meaningful Traffic

### 12.1. Service-Wide Error Ratio Alert

~~~yaml
groups:
  - name: service-http-alerts
    rules:
      - alert: ServiceHTTPErrorRatioHigh
        expr: |
          (
            (
              sum by (service) (
                rate(http_requests_total{job="api",status=~"5.."}[5m])
              )
              /
              sum by (service) (
                rate(http_requests_total{job="api"}[5m])
              )
            ) > 0.05
          )
          and on (service)
          (
            sum by (service) (
              rate(http_requests_total{job="api"}[5m])
            ) > 1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx error ratio of {{ $labels.service }} exceeds 5%"
          description: "Check requests/s, errors/s, instances, and traffic changes."
~~~

The 5% and `>1` req/s thresholds are **illustrative only**, not default SLOs. An uninitialized numerator produces no alert—often appropriate when zero errors exist, yet requiring separate alerts for **missing metrics/scrapes**. At ultra-low traffic, a single error yields 100%; a traffic guard reduces noise, though it risks blind spots on low-volume critical services. Design around real SLOs.

### 12.2. Distinguish Low Errors from Loss of Observability

~~~yaml
groups:
  - name: monitoring-presence
    rules:
      - alert: APIScrapeFailed
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: APIJobMissing
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
~~~

`up == 0` detects only managed targets whose scrapes fail. `absent(up{job="api"})` detects only when the **entire job loses all series**, not when one of five replicas drops. If Prometheus itself dies, it cannot run rules; use external monitoring or an HA setup.

A ratio alert **must never replace** completeness/inventory checks. Configure `No data` handling in the alert evaluator deliberately, never defaulting it to 0 errors.

### 12.3. Should Thresholds Use Percent or Fraction?

PromQL returns `0.05` for 5%; Grafana can format that as 5%. If an alert uses `> 5`, that means over **500%**, which almost never fires for normal ratios.

Adopt one consistent convention:

- Store recorded ratios as **0–1**.
- Write alert thresholds like `0.05`.
- Set Grafana units to percent matching 0–1 fractions.
- Multiply by 100 only when explicitly outputting a 0–100 quantity, and document name/units clearly.

## 13. Full Lab: Two Synthetic Exporters with 100x Traffic Skew

This lab reproduces the exact **"90% + 1% cannot be averaged"** problem. It uses Docker Compose, Python `prometheus-client`, and Prometheus. Counters increment via a synthetic loop; **no real user HTTP requests occur**. This lets you compare the math without running load tests against live services.

Create the files below **in a dedicated lab directory**, never inside the documentation module.

### 13.1. `app.py`: Synthetic Counter by Instance Profile

~~~python
import os
import time
from prometheus_client import Counter, start_http_server

PROFILE = os.environ.get("PROFILE", "a")
if PROFILE == "a":
    total_per_tick, errors_per_tick = 10, 9
elif PROFILE == "b":
    total_per_tick, errors_per_tick = 1000, 10
else:
    raise ValueError("PROFILE must be a or b")

requests = Counter(
    "demo_http_requests",
    "Synthetic HTTP request counter for aggregation lessons.",
    ["status"],
)
success = requests.labels(status="200")
failed = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")
while True:
    success.inc(total_per_tick - errors_per_tick)
    failed.inc(errors_per_tick)
    time.sleep(5)
~~~

The Python Prometheus client automatically exposes the Counter as `demo_http_requests_total`. By pre-creating `requests.labels(...)`, both 200 and 500 series exist from startup, even if at 0 briefly.

Both profiles increment every 5 seconds:

~~~text
api-a: 10 requests/tick, 9 errors/tick
api-b: 1000 requests/tick, 10 errors/tick
~~~

The synthetic app **has no HTTP business routes** and does not actually send 1,010 HTTP requests per loop; Counters increment via `inc()` for simulation. Use for learning only, never as a workload generator.

### 13.2. `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: aggregation-demo
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: lab
~~~

The `instance` label defaults to `__address__`, distinguishing the two targets. `service="checkout"` lets `sum by(service)` merge them.

### 13.3. `compose.yaml`

~~~yaml
services:
  api-a:
    image: python:3.12-slim
    environment:
      PROFILE: a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-b:
    image: python:3.12-slim
    environment:
      PROFILE: b
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-a
      - api-b

volumes:
  prometheus-data:
~~~

The service exporters publish no ports to the host; Prometheus scrapes them inside the Docker network. Only Prometheus's UI/API binds to `127.0.0.1` on the host to restrict lab access. Production setups should pin image versions/digests, bake dependencies into images instead of installing at runtime, and apply TLS/auth/network policies.

### 13.4. Start and Verify

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 api-a
docker compose logs --tail=40 api-b
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Open:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Verify:

~~~promql
up{job="aggregation-demo"}

demo_http_requests_total{job="aggregation-demo"}

sum by (instance) (
  rate(demo_http_requests_total{job="aggregation-demo"}[1m])
)
~~~

After a few scrape cycles, both targets should be `UP` with per-instance rates roughly:

~~~text
api-a: 2 requests/s
api-b: 200 requests/s
~~~

Because the exporter increments on a 5s tick while scrapes happen every 10s slightly out of phase, rates may wobble slightly; use a 1–5m window and wait at least two scrapes.

### 13.5. Query A — True Service-Wide Error Ratio

~~~promql
sum by (service) (
  rate(demo_http_requests_total{
    job="aggregation-demo",status="500"
  }[1m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="aggregation-demo"}[1m])
)
~~~

Expected roughly:

~~~text
Errors/s: (9 + 10)/5 = 3.8/s
All requests/s: (10 + 1000)/5 = 202/s
Ratio: 3.8 / 202 ≈ 0.01881188 = 1.881188%
~~~

### 13.6. Query B — Averaging Separate Ratios (to Illustrate the Pitfall)

~~~promql
avg by (service) (
  (
    sum by (service, instance) (
      rate(demo_http_requests_total{
        job="aggregation-demo",status="500"
      }[1m])
    )
  )
  /
  (
    sum by (service, instance) (
      rate(demo_http_requests_total{job="aggregation-demo"}[1m])
    )
  )
)
~~~

Expected roughly:

~~~text
api-a: 9 / 10 = 90%
api-b: 10 / 1000 = 1%
avg: (90% + 1%) / 2 = 45.5%
~~~

Queries A and B differ dramatically. **Both are mathematically right under different weighting definitions**, yet **A** is the service-wide failed request ratio.

### 13.7. Query C — Inspect Numerator, Denominator, and Each Instance Separately

~~~promql
# Total 5xx RPS per instance.
sum by (instance) (
  rate(demo_http_requests_total{job="aggregation-demo",status="500"}[1m])
)

# Total request RPS per instance.
sum by (instance) (
  rate(demo_http_requests_total{job="aggregation-demo"}[1m])
)

# Total request RPS across the service.
sum by (service) (
  rate(demo_http_requests_total{job="aggregation-demo"}[1m])
)
~~~

Confirm that Query A uses **actual sums**, without normalizing `api-b`'s denominator down to match `api-a`.

### 13.8. Query D — Comparing Two Windows and Stopping One Instance

~~~promql
sum by (service) (
  rate(demo_http_requests_total{job="aggregation-demo",status="500"}[5m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="aggregation-demo"}[5m])
)
~~~

A 5-minute window produces a smoother curve than 1 minute, yet reacts more slowly to recent changes. If you stop one exporter to simulate a missing instance in the **lab**, e.g.:

~~~bash
docker compose stop api-b
~~~

Prometheus records `up{instance="api-b:8000"}=0`, and `api-b`'s `demo_http_requests_total` becomes stale. Once old samples age out of `[5m]`, the service-wide ratio shifts to reflect mostly `api-a` (around 90%). That reflects a change in **observed population**, not broken math. Monitor target counts and expected inventory to explain why the ratio jumped.

Restart it:

~~~bash
docker compose start api-b
~~~

Restarting the exporter also resets its Counters; per-series `rate()` handles resets cleanly. If samples are missing right after restart, queries for that instance may temporarily return empty.

### 13.9. Lab Teardown

~~~bash
docker compose down
~~~

By default this does not delete named volumes, preserving Prometheus history on restart. Reusing the volume lets you inspect staleness and restart artifacts; never delete volumes in environments with data you need to keep.

## 14. Grafana Dashboards: Show Ratio and Weights Side by Side

A good dashboard never plots only a single error-ratio line. Pair it with supporting panels:

| Panel | PromQL / quantity | Question |
| --- | --- | --- |
| Service error ratio | `sum by(service)(rate(errors[5m])) / sum by(service)(rate(total[5m]))` | Failed request ratio across the service |
| Service 5xx RPS | `sum by(service)(rate(errors[5m]))` | Is the numerator climbing from real errors? |
| Service total RPS | `sum by(service)(rate(total[5m]))` | Does the denominator have enough traffic? |
| Error ratio per instance | `sum by(service,instance)(rate(errors[5m])) / sum by(service,instance)(rate(total[5m]))` | Which instance has an abnormal ratio? |
| Request RPS per instance | `sum by(instance)(rate(total[5m]))` | How much traffic is each instance serving? |
| Scrape health | `up{job="api"}` | Are any targets failing scrapes? |
| Hikari pool saturation | `active/max` per pool and service-wide | Is a small pool stuck while overall capacity looks fine? |
| HTTP p95 from histogram | `histogram_quantile(0.95,sum by(le,service)(rate(bucket[5m])))` | Service-wide latency, not avg p95 |

In the table, `errors` and `total` are shorthand names for explanation; real dashboards must use exact metric names such as `http_requests_total{status=~"5.."}` and `http_requests_total`.

**Grafana's "mean" transform across ratio series does not replace a PromQL weighted ratio.** The safe approach is computing numerator and denominator in Prometheus with matching `service` labels, then dividing. Ratios are typically 0–1 fractions; Grafana has a matching percent display unit.

### 14.1. Legend Suggestions

Separate display labels clearly:

- `Service HTTP 5xx ratio (request-weighted)`.
- `Per-instance 5xx ratio (diagnostic)`.
- `Requests/s by instance`.
- `5xx requests/s by instance`.

Avoid generic titles like "Average error rate" without clarifying **weighted by request or by instance**.

### 14.2. Regional SLO Panels

Before aggregating a service across multiple regions, check whether SLOs commit per region. A healthy global ratio can mask a severe outage in a low-traffic region. **Display both global and breakdown views** suited to your service contract; never rely on a single aggregation for every decision.

## 15. Cardinality, Performance, and Security of Aggregation

### 15.1. `sum()` Shrinks Output Series Count, Not Source Series

Suppose 40 instances × 30 routes × 5 status classes yield up to:

\[
40\times30\times5=6,000\ \text{series}
\]

for one Counter. Scraped every 15 seconds continuously, that is nearly **24,000 samples/minute** for that single metric. The query:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

may return **one or a few output series**, yet Prometheus still reads all necessary input series. `sum()` **does not reduce cardinality ingested into TSDB**. To cut source cost, fix labels, `metric_relabel_configs`, or collectors upfront rather than just changing how you plot them.

### 15.2. Choose Group-By Dimensions Deliberately

Using:

~~~promql
sum by (service, route, status, instance, pod_uid) (
  rate(http_requests_total[5m])
)
~~~

retains most high-cardinality dimensions instead of producing a clean service SLI. For a service-wide ratio:

~~~promql
sum by (service, environment) (rate(http_requests_total[5m]))
~~~

Keep only needed dimensions. Never put raw URLs, `user_id`, `request_id`, emails, tokens, or transaction IDs into numerator/denominator labels; that causes cardinality explosions and leaks sensitive data. Request-level debugging belongs in logs and traces with proper access controls and retention.

### 15.3. Histogram Aggregation Has Its Own Cost

Classic histograms emit many `le` buckets; p95 queries must preserve `le` during aggregation. Native histograms embed bucket distributions inside samples and enforce schema compatibility when merging; never treat a native histogram as a scalar to divide by request rate.

When migrating from classic to native, check queries, rules, sample-type mixing warnings, remote write, and dashboards. During transition, dropped series can quietly remove contributors from ratios or latencies without failing the query. Inspect API warnings and expected series counts, not just graphs.

### 15.4. Query Budget

A ratio containing two `sum(rate(...[5m]))` subexpressions scans many series. Across dozens of panels over a 30-day range, total cost becomes heavy. Use recording rules at a sensible cadence for service-level numerators and denominators, keeping their CPU and storage overhead in mind.

Do not set `step` tiny just to draw extra pixels; `step` controls evaluation count without adding raw scrape samples. Window `[W]` needs enough samples (often starting at ≥4× scrape interval for `rate`) tuned to SLO detection speed.

## 16. Runbook When a Service-Wide Ratio Looks Wrong

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Global ratio is huge while most requests succeed | Averaging per-instance ratios (`avg`)? | Compare `sum(error)/sum(total)` and weights |
| Global ratio is low while one instance fails ~100% | Failing instance gets tiny traffic | View per-instance ratios **and** absolute RPS |
| Ratio disappears | Numerator/denominator empty or mismatched labels | Query both sides separately, inspect `by(...)` |
| Ratio is `NaN` | Denominator is 0 and numerator is 0 | Check total req/s and raw metrics |
| Ratio is `+Inf` | Denominator is 0 while numerator is positive | Check source coverage and math |
| Ratio shows 0 even when source is DOWN | Zero fallback or stale samples in window | Check `up`, staleness, baseline, and freshness |
| Ratio barely moves after rollout | Recording rule cadence/window, caching, long W | Check evaluation interval and time range |
| Counter query spikes after edit | `rate(sum(counter))` broke reset handling | Switch to `sum(rate(counter))` |
| Service mixes prod and staging | `by(service)` dropped `environment` | Keep `by(service,environment)` or filter env |
| Mean/p95 off after enabling histograms | Average of averages or average of p95s | Sum `_sum`/`_count` and merge buckets before quantile |
| Pool ratio looks fine while pending threads climb | One small pool is saturated | Check `instance,pool` and `pending` |
| Fewer series returned than expected | Scrape/target drop, sample type mismatch, or relabel | Check Targets, raw series, API warnings |
| SLI worsens as one zone grows traffic | Traffic mix shifted (Simpson's paradox) | Break down by zone/route and inspect weights |
| Grafana displays 188% instead of 1.88% | Multiplied by 100 twice or wrong unit format | Check raw PromQL fraction and panel percent unit |

### 16.1. Eight-Step Triage Workflow

1. **State the question:** ratio per random request, per random instance, or total capacity?
2. **Verify the population:** is the numerator genuinely a subset of the denominator with matching time range, labels, and source?
3. **Inspect raw metrics:** Counters/Gauges, target `up`, `service/env/status` labels, and instrumentation.
4. **Split numerator and denominator:** query `sum(rate(errors))` and `sum(rate(all))` separately; check values and labels.
5. **Fix operation order:** per-series Counter `rate` → `sum by(...)` on both sides → divide.
6. **Check zero/missing cases:** zero denominator, absent numerator, vector matching, stale samples, fallbacks.
7. **Check breakdowns:** per-instance/zone/route ratios and request volumes, potential Simpson's paradox.
8. **Check display/alerts:** Grafana percent unit, recording rules, traffic guards, data completeness, and SLO scope.

Investigation rule: **never patch with `avg` or `or vector(0)` before checking numerator and denominator.**

## 17. Exercises and Self-Check Questions

1. Two instances have 9 errors / 10 requests and 10 errors / 1,000 requests. Compute the service-wide ratio and the mean of the two separate ratios; explain why they differ.
2. Prove `sum(n_i)/sum(d_i) = sum(w_i*r_i)` where `w_i=d_i/sum(d_i)`.
3. When is `avg(r_i)` actually the right answer rather than a mistake?
4. Why can `rate(sum(counter))` fail when a replica restarts?
5. Write an HTTP 5xx ratio query by `service, environment` using `rate()` and `sum by(...)`.
6. What happens if the numerator uses `sum by(service,instance)` while the denominator uses `sum by(service)`?
7. When does `without(instance,status)` differ from `by(service)`?
8. If an HTTP status 500 Counter has never been created, why can the error ratio query return empty?
9. What does `or on(service) (0 * denominator)` help with, and what does it not solve?
10. Distinguish a zero denominator from a missing denominator series; how do division outputs differ?
11. Why shouldn't `clamp_min` replace a meaningful traffic threshold?
12. One pool is 9/10 active, another is 10/100 active. Compute capacity-weighted occupancy and average occupancy. Which alert catches a saturated small pool?
13. Should you use `rate(hikaricp_connections_active[5m])` to compute utilization? Why or why not?
14. Compute service-wide mean HTTP latency across replicas from classic histogram `_sum`/`_count`.
15. Why is the average of two instances' p95s not the service-wide p95? Write the correct classic histogram formula.
16. For native histograms, which functions extract count, sum, and mean of the distribution as floats?
17. An hour has two minutes: 5 errors / 10 requests and 10 errors / 1,000 requests. Compute the two-minute error ratio vs. the average of per-minute ratios.
18. Why can a service-wide error ratio mask a major outage in a low-traffic zone?
19. Switching from Lab Query A to Lab Query B, how do results differ? Which question does each answer?
20. Write recording rules for requests/s, errors/s, and their ratio; explain why keeping numerator/denominator helps.
21. If raw `up=1` yet a service disappears from `sum by(service)`, what should you check besides scrapes?
22. Compute theoretical series count for 40 instances × 30 routes × 5 status classes and samples/minute at a 15s scrape interval.

**Guided Answers:**

- (1) `19/1,010≈1.881%`, simple mean `45.5%`. (2) Substitute `n_i=d_i*r_i` and simplify. (3) When the unit of analysis is equal-weight instances or denominators are equal.
- (4) Raw aggregation masks per-replica Counter resets. (5) Take individual rates, sum both with matching `by(service,environment)`, divide. (6) Vector matching fails to pair, returning empty. (7) Whenever extra labels exist beyond the dropped ones.
- (8) Absent numerator makes the ratio empty. (9) Synthesizes a 0 numerator for present denominators; does not prove healthy scrapes. (10) `0/0 → NaN`; missing denominator → empty vector. (11) Avoids infinity without making low-traffic ratios reliable.
- (12) `19/110≈17.273%` and `(90%+10%)/2=50%`; monitor per-pool `active/max` and `pending`. (13) No, `active` is a Gauge. (14) `sum(rate(_sum)) / sum(rate(_count))`. (15) Quantiles are non-linear; aggregate bucket rates keeping `le` before `histogram_quantile`.
- (16) `histogram_count`, `histogram_sum`, `histogram_avg`. (17) `15/1,010≈1.485%`, vs. average of ratios `25.5%`. (18) Small zone has tiny traffic weight; keep per-zone panels. (19) A≈1.881%, B≈45.5%; A is request-weighted, B is instance-weighted.
- (20) Enables re-aggregation, grouping, and completeness checks. (21) Labels, group-by, missing series, vector matching, and mixed-sample API warnings. (22) `6,000 series` and ~`24,000 samples/minute` when all combinations emit steadily.

## 18. Pre-Production Checklist for Ratios

- [ ] Clearly defined the **unit of observation** and question answered: per request/event, per instance, per user, or capacity.
- [ ] Numerator is a valid subset of denominator with matching source, window, units, and label set.
- [ ] No double-counting of the same event across multiple instrumentation sources.
- [ ] For Counters, always **`rate()/increase()` before `sum()`** to handle resets.
- [ ] Matching `by(...)` label sets on both numerator and denominator prior to division.
- [ ] Avoided averaging per-instance/route/zone ratios when aiming for a ratio across **all requests**.
- [ ] Explicit semantics for uninitialized error Counters, zero denominators, empty vectors, and NaN.
- [ ] Never backfilled missing data with 0 without checking `up`, freshness, and expected targets.
- [ ] Ratio alerts include traffic guards and separate completeness checks rather than treating empty vectors as healthy.
- [ ] Histogram mean uses `sum(duration_sum)/sum(count)` over rates; p95 merges buckets/histograms before quantile.
- [ ] For Gauge capacity, `sum(active)/sum(max)` does not replace alerts on individual saturated pools/instances.
- [ ] Recording rules store numerator, denominator, and ratio with needed labels—not only the ratio.
- [ ] Grafana uses proper percent units for 0–1 ratios and pairs them with numerator/denominator and per-instance rate panels.
- [ ] Evaluated traffic-mix shifts and risk of hiding low-traffic regions.
- [ ] Avoided PII/secrets or dynamic user/request IDs in labels; controlled cardinality and query permissions.
- [ ] Cross-checked raw Counters, PromQL outputs, and metric/schema compatibility during rollouts.

## 19. References and Conclusion

Prometheus documentation for verifying syntax and semantics on your version:

- [Prometheus operators — aggregation and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/).
- [Prometheus functions — rate, increase, histogram functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus querying basics — selectors and labels](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Prometheus histogram and summaries practices](https://prometheus.io/docs/practices/histograms/).
- [Prometheus recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
- [Grafana Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).

**Conclusion:** When you want a ratio over **all events**, take the **sum of numerators divided by the sum of denominators**. For Counters in Prometheus, the order is **`rate/increase → sum with matching labels → divide`**; for Gauge capacity, sum compatible quantities before dividing. Averaging separate ratios is valid only when you intentionally weight **every group equally**. Always verify your population, denominator, and labels, display absolute traffic alongside ratios, and keep per-instance monitoring so a clean-looking aggregate never hides a severely broken node.
