# Building Availability or Latency SLIs from Metrics

## 1. An SLI Is Not Just Any Line on a Dashboard

Users report that the checkout system is "unusable," yet the dashboard shows `up{job="checkout"} = 1` and low CPU. Why?

Because `up=1` means only that **Prometheus scraped the metrics endpoint successfully**. A service can return HTTP 500s, time out, lose its database connection, or take many seconds per request while `/metrics` keeps responding normally.

A **Service Level Indicator (SLI)** is a quantitative measurement of **an aspect of service quality as experienced by users**. Two common SLI categories are:

- **Availability:** out of all valid requests, what fraction **succeeded** per the product definition?
- **Latency:** out of all valid requests, what fraction **completed within the desired time threshold**? Or what is the p95/p99 quantile of the latency distribution?

A well-built SLI answers four questions: **which events are measured**, **where they are measured**, **what counts as good/bad**, and **over what observation window**. The PromQL expression is only the final step.

This lesson belongs to the **Operational Queries** chapter in `OBSERVABILITY_METRICS_PROMETHEUS`, covering Prometheus operations from time series, scraping/discovery/relabeling, label design, and PromQL to rules, TSDB, Grafana, and cardinality/performance tuning. It builds SLIs from Counter and histogram metrics, includes a hands-on lab, and explains missing-data monitoring.

By the end of this lesson, you will be able to:

1. Define `valid`, `good`, and `bad` event sets for a concrete SLI.
2. Write availability SLIs from HTTP request Counters and explain the limits of `up` and `probe_success`.
3. Write latency-threshold SLIs from classic histogram `_bucket` and `_count` series.
4. Compute a "successful **and** fast" SLI without wrongly combining two independent ratios.
5. Compare latency threshold compliance ratios against mean, p95, and p99.
6. Handle Counter resets, missing labels, zero traffic, and telemetry loss.
7. Design recording rules, burn-rate alerts, and SLO-aligned Grafana dashboards.
8. Verify calculations with a two-exporter lab using known aggregate figures.

## 2. Define good/valid/bad Before Opening Prometheus

Suppose the user flow is `POST /api/checkout`. An initial convention:

| Set | Illustrative definition | Examples |
| --- | --- | --- |
| **Valid events** | Requests belonging to the checkout flow within service commitments | All HTTP requests hitting the checkout server |
| **Good availability events** | Requests receiving responses meeting "service works" criteria | Responses free of server-side failure, per policy |
| **Bad availability events** | Valid requests failing the good definition | HTTP 5xx, instrumented timeouts, corresponding proxy failures |
| **Good latency events** | Valid requests with duration `≤ T` | Total response duration `≤300ms` |
| **Good combined events** | Requests meeting both availability and latency | Successful **and** `≤300ms` |

Using notation:

\[
N_{\mathrm{valid}}=\text{valid request count},\qquad
N_{\mathrm{good}}=\text{good request count}.
\]

For `N_valid > 0`:

\[
\operatorname{SLI}_{\mathrm{good}}
=\frac{N_{\mathrm{good}}}{N_{\mathrm{valid}}},\qquad
\operatorname{SLI}_{\mathrm{bad}}
=\frac{N_{\mathrm{valid}}-N_{\mathrm{good}}}{N_{\mathrm{valid}}}.
\]

The two ratios sum to 1 **only if** good and bad are non-overlapping and partition all valid events. If some requests are **never recorded** or classification is ambiguous, the formula cannot repair the gap.

### 2.1. Are HTTP 4xx responses availability errors?

There is no single answer for every service:

- `404` for a mistyped URL can be **correct functional behavior** from the service.
- `401/403` when auth/authz works properly may count as **handled successfully per spec**, even though the status is not 2xx.
- `429` from rate limiting may be expected policy enforcement or a sign users are being denied service.
- `408`, client disconnects, or network timeouts may need separate classification depending on measurement layer.
- `5xx` are obvious bad candidates, yet non-HTTP failures like timeouts before a status is written also occur.

Two common definitions therefore emerge:

**A. Server-side availability:** treat any non-5xx response as good. Then `SLI = 1 - 5xx / all requests`. Under this definition, 4xx counts as **non-server-failure**.

**B. Functional success:** count only 2xx/3xx responses (or a specified business outcome set) as good. Then `SLI = good-status requests / valid requests`, explicitly specifying which 4xx/timeouts are valid and good.

Pick and document one definition in your SLO spec. Never switch from A to B across dashboards while still labeling both "availability."

### 2.2. At which layer is a request measured?

~~~mermaid
flowchart LR
    U["User"] --> ING["Ingress / Gateway"]
    ING --> APP["Application"]
    APP --> DB[("Database")]
    ING --> P["Gateway request Counter / histogram"]
    APP --> M["Application request Counter / histogram"]
    P --> PR["Prometheus scrape"]
    M --> PR
    PR --> Q["PromQL: good / valid"]
    Q --> S["SLI / SLO / Alert"]
~~~

A DNS or external connection failure may **never reach the application**, leaving app metrics blind to it. A gateway can see those errors, though the gateway itself can fail too hard to emit metrics.

**Pick the measurement source matching the user experience you protect**, and never add gateway Counters to app Counters if both represent the same request. For critical systems, pair **white-box request SLIs** with external **black-box probing** to catch failure modes the application cannot observe itself.

## 3. Distinguishing Availability SLI, Uptime Metrics, and Metric Collection

### 3.1. `up` measures scraping, not user experience

~~~promql
up{job="checkout"}
~~~

| Value | Core meaning |
| --- | --- |
| `up = 1` | Target managed by Prometheus; latest scrape succeeded |
| `up = 0` | Target managed by Prometheus; latest scrape failed |
| No `up` series | Target may have vanished from discovery, wrong selector, or stale sample |

A service returning HTTP 503 on 90% of requests while `/metrics` stays healthy can still report `up=1`. Put `up` into **observability health alerts**, not request-based availability SLIs.

### 3.2. `probe_success` measures probe outcomes

With Blackbox Exporter deployed:

~~~promql
probe_success{job="blackbox-http",target="https://example.invalid/health"}
~~~

`probe_success` records 0/1 samples for a defined probe check. A time-based expression like:

~~~promql
avg_over_time(
  probe_success{job="blackbox-http"}[30d]
)
~~~

gives the **average of 0/1 probe samples over 30 days** for series with data. It **does not guarantee** every second is evenly represented if probe schedules pause, samples are missed, or results go stale. Calling it time-based availability requires assuming **steady probing** and defining probe cadence, vantage points, timeout rules, and missing-observation policies.

Probing `/health` also does not test real checkout flows. Measure experience with **synthetic transactions** or endpoints reflecting the SLO commitment, while avoiding unintended side effects.

### 3.3. Request-based and time-based SLIs are not interchangeable

| Category | Numerator | Denominator | Weighting |
| --- | --- | --- | --- |
| Request-based availability | Good valid requests | Total valid requests | **Per request** |
| Request-based latency | Requests completed ≤T | Total valid requests | **Per request** |
| Probe-based availability | Successful probes | Total valid probes | **Per probe** |
| Time-based availability | Time considered available | Total time in window | **Per unit time** |

Never convert `99.9% of requests succeeded` into "the service was down only 0.1% of the time": traffic is uneven over time, so the two SLIs carry different weights.

## 4. Designing Metrics to Support SLI Calculations

### 4.1. Counter for HTTP outcomes

Suppose instrumentation publishes:

~~~text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",environment="prod",route="/api/checkout",method="POST",status="200",instance="api-a:8000"} 10000
http_requests_total{service="checkout",environment="prod",route="/api/checkout",method="POST",status="500",instance="api-a:8000"} 120
http_requests_total{service="checkout",environment="prod",route="/api/checkout",method="POST",status="503",instance="api-b:8000"} 80
~~~

These are **cumulative totals** since Counter start, not requests within the SLO window. To get ratios over an interval, apply `rate(...[W])` or `increase(...[W])` per series.

**Minimum useful labels** usually include `service`, `environment`, `route` template, `method`, `status`, and `instance`. Across multi-tier telemetry, include `source` or `job` to avoid double-counting. Dynamic labels like raw URLs, user IDs, or transaction IDs are unsuitable due to cardinality and data exposure risks.

### 4.2. Histogram for latency-threshold SLIs

A classic histogram for `http_request_duration_seconds` looks like:

~~~text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 150
http_request_duration_seconds_bucket{service="checkout",le="0.3"} 280
http_request_duration_seconds_bucket{service="checkout",le="0.5"} 320
http_request_duration_seconds_bucket{service="checkout",le="1.0"} 345
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 350
http_request_duration_seconds_count{service="checkout"} 350
http_request_duration_seconds_sum{service="checkout"} 65.2
~~~

`_bucket` counts are **cumulative by upper bound `le`**. Thus `le="0.3"` counts observations with duration **≤0.3 seconds**; `le="+Inf"` counts all observations, typically matching `_count`.

For an SLO ≤300ms, you must have a `le="0.3"` bucket to measure the **exact threshold ratio**. Having only `le="0.25"` and `le="0.5"` cannot tell you exactly how many requests finished under 300ms.

### 4.3. Metric schemas differ across frameworks

Spring Boot/Micrometer typically exposes `http_server_requests_seconds_count` and `http_server_requests_seconds_bucket` (when histogram buckets are enabled) with route label `uri`. Go/Node/Python apps often expose `http_requests_total` or `http_request_duration_seconds_*` with `route`. Proxies and ingresses use product-specific names and labels.

**Never copy example metric names without inspecting the source**:

~~~promql
up

http_requests_total

http_server_requests_seconds_count

http_request_duration_seconds_bucket
~~~

If a query returns empty, check actual metric names, labels, scrape job, and framework meter initialization. Some frameworks create series only after the first request; absent 5xx series do not prove zero errors if the pipeline is broken.

## 5. Availability SLI from HTTP Counters: Rate First, Sum Second

### 5.1. Total valid requests by service

Suppose an SLI defines **valid = all requests** instrumented on job `app-http` in `prod`:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

`rate()` computes requests/second per Counter series, handling per-instance resets before aggregation. `sum by(service,environment)` rolls up across methods, statuses, routes, and instances to yield total service request rate.

Why not `rate(sum(counter))`? Because one instance restarting while others keep growing can **mask the Counter reset**. The right order for Counters is always **rate → sum → ratio**.

### 5.2. Server-side availability = 1 − 5xx ratio

Under "any non-5xx response is good":

\[
\operatorname{Availability}_{5m}
=1-\frac{\text{5xx RPS}_{5m}}{\text{All RPS}_{5m}}.
\]

PromQL:

~~~promql
1 -
(
  sum by (service, environment) (
    rate(http_requests_total{
      job="app-http",
      environment="prod",
      status=~"5.."
    }[5m])
  )
  /
  sum by (service, environment) (
    rate(http_requests_total{
      job="app-http",
      environment="prod"
    }[5m])
  )
)
~~~

With consistent inputs and positive traffic, this yields a **fraction** between 0 and 1—for example, `0.9992` = **99.92%**. This is server-side availability under the non-5xx policy, **not machine uptime**.

If 4xx responses also count as bad under your contract, change the formula. If HTTP timeouts fail to emit response metrics at all, add instrumentation or gateway telemetry, since `http_requests_total` recorded at response end may **miss** hung or dropped connections.

### 5.3. Good-status ratio under a stricter policy

If `good` is explicitly defined as 2xx or 3xx responses:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    status=~"2..|3.."
  }[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

The denominator includes 4xx and 5xx among all requests, which **treats 4xx as non-good**—not right for every product. If certain 4xx codes should be excluded from valid events, filter them **consistently** in both numerator and denominator and document the policy.

Variant scoped strictly to `POST /api/checkout`:

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    route="/api/checkout",
    method="POST",
    status=~"2.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    route="/api/checkout",
    method="POST"
  }[5m])
)
~~~

**Numerator and denominator must measure the same request population**, time range, and source, with matching labels after aggregation.

### 5.4. Why not average per-instance availability ratios?

Suppose:

| Instance | Valid requests | Good requests | Individual availability |
| --- | ---: | ---: | ---: |
| `api-a` | 100 | 99 | 99% |
| `api-b` | 10,000 | 9,000 | 90% |

The average of the two ratios is `94.5%`, yet true availability across all requests is:

\[
\frac{99+9000}{100+10000}
=\frac{9099}{10100}
\approx90.09\%.
\]

Weights must reflect request volume. PromQL must **sum good events first** and **sum valid events first**, then divide—never `avg by(service)(good_rate_per_instance/total_rate_per_instance)`.

### 5.5. 5-minute window vs. 30-day SLO window

When counters are completely instrumented, a 30-day ratio can use:

~~~promql
1 -
(
  sum by (service) (
    increase(http_requests_total{
      job="app-http",environment="prod",status=~"5.."
    }[30d])
  )
  /
  sum by (service) (
    increase(http_requests_total{
      job="app-http",environment="prod"
    }[30d])
  )
)
~~~

`increase` estimates Counter growth across resets and extrapolation; it is an **approximation from scraped samples**, not a guaranteed exact request tally if scrapes were missed, labels changed, traffic predated instrumentation, or retention is shorter than 30 days.

Do not take `avg_over_time(availability_ratio[30d:1m])` and treat it as **request-weighted** 30-day availability: minutes with vastly different traffic cannot carry equal weight. Compute **total good / total valid over 30 days**.

## 6. Latency SLI: Fraction of Requests Faster Than a Threshold

### 6.1. Cumulative buckets tell you how many requests were ≤T

A classic histogram:

~~~text
http_request_duration_seconds_bucket{le="0.1"} 150
http_request_duration_seconds_bucket{le="0.3"} 280
http_request_duration_seconds_bucket{le="0.5"} 320
http_request_duration_seconds_bucket{le="1.0"} 345
http_request_duration_seconds_bucket{le="+Inf"} 350
http_request_duration_seconds_count 350
~~~

Then:

\[
\operatorname{LatencySLI}_{T=300ms}
=\frac{\text{valid requests with latency }\le0.3s}
{\text{total valid requests}}
=\frac{280}{350}
=0.8=80\%.
\]

Never sum buckets together to get total requests: they are **cumulative counts**. Never divide `_sum/_count` and call it SLO compliance: that division is **mean latency**.

### 6.2. PromQL with classic histograms

~~~promql
# Fraction of requests completing in at most 300ms.
sum by (service, environment) (
  rate(http_request_duration_seconds_bucket{
    job="app-http",
    environment="prod",
    le="0.3"
  }[5m])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

`_bucket` and `_count` count **observations**; after `rate()`, both become observations/second. Dividing two rates over the same window yields a dimensionless ratio.

**Caution:** histogram `_count` may differ from `http_requests_total` if the histogram covers only certain routes, excludes failed requests, or skips statuses. Never pair a different Counter as denominator without proving both record the **exact same events**.

### 6.3. Fraction of requests slower than threshold

~~~promql
1 -
(
  sum by (service) (
    rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
~~~

This is the **bad latency ratio**, i.e., the share of histogram observations with duration **>300ms**. In the 280/350 example, the slow ratio is **20%**.

### 6.4. Slicing SLI by route/method or user journey

~~~promql
sum by (service, route, method) (
  rate(http_request_duration_seconds_bucket{
    job="app-http",
    environment="prod",
    le="0.3"
  }[5m])
)
/
sum by (service, route, method) (
  rate(http_request_duration_seconds_count{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

Keep `route` only when normalized to a **route template** like `/api/orders/{id}`, never raw URLs with user/order IDs. If an SLO protects checkout specifically, filter to that route and method before aggregating so fast lightweight endpoints do not pad the checkout SLI.

### 6.5. A "successful and fast" SLI requires joint data

The condition **good = successful status AND duration ≤300ms** is an **intersection** of two sets:

\[
G= \text{Success}\cap\text{Fast}.
\]

**Never blindly multiply** availability SLI by latency SLI. Multiplying two ratios matches the joint probability only under independence, which cannot be assumed for errors and latency. Nor should you take `min(availability, latency)` and claim it is the actual good+fast ratio.

To measure the intersection accurately in a classic histogram, attach `status` or `outcome` to bucket series:

~~~promql
# Good = HTTP 2xx/3xx AND latency ≤300ms.
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="app-http",
    environment="prod",
    status=~"2..|3..",
    le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    job="app-http",
    environment="prod"
  }[5m])
)
~~~

**Implementation requirement:** the histogram must genuinely carry the `status` label (or equivalent outcome label) and good-status selection must align with the SLO. Without joint instrumentation, `Success ∩ Fast` cannot be reconstructed accurately from two separate unlinked totals. Design telemetry at the source of observation.

## 7. P95 and Mean Aid Investigation, Yet Differ from Threshold SLIs

### 7.1. P95 from a histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="app-http",
      environment="prod"
    }[5m])
  )
)
~~~

This is an **estimated p95 quantile** in seconds. `histogram_quantile()` interpolates across cumulative bucket rates without raw individual durations. Accuracy depends on bucket boundaries and data coverage.

Key rules:

- `sum by(service,le)` preserves **`le`** across instances.
- Never compute `avg(p95_per_instance)` as service p95: quantiles **do not add linearly**.
- Bucket `le="+Inf"` must exist for a valid classic histogram.
- Sparse buckets yield large interpolation error, especially near SLO thresholds.
- When a histogram has zero observations or invalid structure, output can be `NaN`/empty; never coerce to `0s`.

### 7.2. Mean latency

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum{job="app-http"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="app-http"}[5m])
)
~~~

The numerator is duration growth rate (duration-seconds/second) and the denominator is observations/second; the quotient is **seconds/request**. For non-negative durations, `_sum` acts like a monotonic Counter, so `rate()` handles resets.

If a histogram observes signed/negative values, `_sum` can decrease and `rate(_sum)` cannot be treated as a normal Counter. For non-negative HTTP latency, this formula is appropriate.

### 7.3. Three metrics answering three questions

| Metric/SLI | Question | Suitable directly as an SLO? |
| --- | --- | --- |
| `p95 = 0.42s` | Where does the 95th percentile tail sit? | Usable under a p95 policy, though hard to budget per event |
| `mean = 0.18s` | What is the average observation duration? | Possible, but easily hides latency tails |
| `fast_ratio=0.992` at `T=0.3s` | How many **requests** met 300ms? | Fits request-based SLOs and error budgets naturally |

For a policy like "99% of requests ≤300ms," the **bucket threshold ratio** directly measures good vs. bad events. P95 remains valuable for diagnostics, yet **p95 ≤300ms is not equivalent** to "99% of requests ≤300ms."

### 7.4. Native histograms

With native histogram samples on the base metric, queries take this form:

~~~promql
# P95 from native histogram.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)

# Fraction of observations in [0, 0.3] seconds (estimated).
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

`histogram_fraction()` on native histograms returns an **estimate governed by bucket layout**, not an exact count at classic `le="0.3"`. When enforcing an SLO at a fixed threshold, understand resolution and estimation bounds.

Native histograms also carry schema/sample-type compatibility concerns; mixing floats and native histograms in the same window can cause `rate` to drop series with warnings. Check HTTP API `warnings/infos` during instrumentation migrations rather than trusting dashboards blindly.

## 8. SLOs and Error Budgets: Turning SLIs into Operational Decisions

### 8.1. SLI, SLO, and SLA are not the same thing

- **SLI:** the measurement, e.g., 30-day availability ratio.
- **SLO:** internal committed target for the SLI, e.g., availability ≥99.9% over a rolling 30 days.
- **SLA:** customer agreement carrying contractual/legal consequences with its own measurement rules.

Having a dashboard showing "99.95%" does not create an SLA. First document **valid events**, measurement location, evaluation window, covered targets, and missing-data policies.

### 8.2. Request-based error budget

Given a `99.9%` 30-day availability SLO, the error budget fraction is:

\[
B=1-0.999=0.001=0.1\%.
\]

If the window has `N_valid=10,000,000` requests, maximum allowed bad events are:

\[
N_{\mathrm{allowed\ bad}}
=10{,}000{,}000\times0.001=10{,}000.
\]

After 7,500 bad events, 2,500 remain **assuming end-of-period total valid requests stay at 10 million**. In rolling windows, both valid totals and bad events shift continuously; never compute remaining budget once and treat it as static.

**Never convert 0.1% failed requests into 43.2 minutes of downtime** when operating a request-based SLI. Roughly 43.2 minutes is the **time-based** budget of 30×24 hours at 99.9% availability, not a direct translation of 10 million requests.

### 8.3. Burn rate

Burn rate expresses how fast the error budget is being consumed relative to the steady allowed pace:

\[
\operatorname{BurnRate}(W)=
\frac{\operatorname{BadRatio}(W)}
{1-\operatorname{SLO}}.
\]

For a 99.9% SLO (budget fraction `0.001`):

| Bad ratio in W | Burn rate | Reading |
| --- | ---: | --- |
| 0.05% | 0.5 | Consuming at half the allowed pace |
| 0.1% | 1 | Matching the allowed pace |
| 0.6% | 6 | Six times the allowed pace |
| 1.44% | 14.4 | 14.4 times the allowed pace |

Example 5m availability burn rate in PromQL (`bad = HTTP 5xx`):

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

A 5m burn rate reacts fast yet can be noisy at low traffic. Use **multiwindow burn-rate alerts** combining a short and long window, paired with minimum observation guards.

### 8.4. Latency error budget

For an SLO of "99% of requests ≤300ms," the bad latency fraction is:

~~~promql
1 -
(
  sum by (service) (
    rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
~~~

The error budget fraction is `0.01`. Latency burn rate:

~~~promql
(
  1 -
  (
    sum by (service) (
      rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
    )
    /
    sum by (service) (
      rate(http_request_duration_seconds_count[5m])
    )
  )
)
/
0.01
~~~

Only compare burn rates sharing an **explicit SLO definition and event set**. Never take 5xx errors in the numerator and divide by histogram observations if the two metrics record different request sets.

## 9. Recording Rules: Keep Both Numerator and Denominator

### 9.1. Why not store only the final ratio?

If you record only `availability_ratio=0.998` per instance, rolling up to the service **cannot recover request-weighted availability via `avg`**. Keep:

- **good count rate** or **bad count rate**.
- **valid count rate**.
- Derived ratio at the needed service level.

Storing numerator and denominator separately lets you debug whether a ratio dropped because errors rose or denominator dropped, roll up to regions/clusters if labels remain, and cut repeated heavy queries.

### 9.2. Availability recording rules

Example using Counter `http_requests_total` and server-side availability (`bad=5xx`):

~~~yaml
groups:
  - name: checkout-availability-sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="app-http"}[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="app-http",status=~"5.."
            }[5m])
          )

      - record: service:http_bad_ratio:rate5m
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

      - record: service:http_availability:rate5m
        expr: |
          1 - service:http_bad_ratio:rate5m
~~~

Within a rule group, rules evaluate sequentially so earlier recording metrics can feed later rules. Still, recorded series reflect the **evaluation cadence**, not raw Counter samples written directly by scrapers.

**Important caveat:** numerator fallback `or on(...) (0 * denominator)` is valid only when **the service has a trustworthy total request Counter** while the error Counter simply has not initialized yet. It **does not prove source metrics are complete**; monitor scrape health and inventory independently.

### 9.3. Latency recording rules

~~~yaml
groups:
  - name: checkout-latency-sli
    interval: 30s
    rules:
      - record: service:http_duration_total:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_count[5m])
          )

      - record: service:http_duration_fast_300ms:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
          )

      - record: service:http_latency_good_ratio:rate5m
        expr: |
          service:http_duration_fast_300ms:rate5m
          /
          service:http_duration_total:rate5m
~~~

`service:http_latency_good_ratio:rate5m` requires histogram data with `le="0.3"` present on every replica. If both rates equal 0, the ratio is `NaN`; if one side is absent, the output is empty.

**Never take `avg(service:http_latency_good_ratio:rate5m)` across time windows of varying traffic** and call it the whole period's request SLI. Over long periods, sum numerator and denominator from raw Counters or use weight-preserving preaggregation.

### 9.4. Recording rules can drop analytical dimensions

Recording `sum by(service,environment)` drops `route`, `method`, and `instance` from that recorded metric. If you need a separate SLI for a critical route, add a controlled `by(service,environment,route,method)` recording rule or query raw metrics within retention.

Never retain every label (raw URLs, user IDs, exception strings) just "in case we drill down later"; that balloons series counts and leaks sensitive data. Keep route templates and bounded dimensions.

## 10. Alerting Rules: SLO Breaches, Burn Rates, and Data Completeness

### 10.1. High 5xx error ratio alert

~~~yaml
groups:
  - name: checkout-sli-alerts
    rules:
      - alert: CheckoutAvailabilityDegraded
        expr: |
          (
            (
              sum by (service) (
                rate(http_requests_total{
                  job="app-http",service="checkout",status=~"5.."
                }[5m])
              )
              /
              sum by (service) (
                rate(http_requests_total{
                  job="app-http",service="checkout"
                }[5m])
              )
            ) > 0.01
          )
          and on (service)
          (
            sum by (service) (
              rate(http_requests_total{
                job="app-http",service="checkout"
              }[5m])
            ) > 1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Checkout HTTP 5xx exceeded 1% over 5m window"
~~~

The **1%** error threshold, **>1 request/second** traffic guard, and `for: 5m` are **operational examples**, not universal standards or formal SLOs. On a 99.9% SLO, burn-rate alerts can trigger well before a static threshold like that.

### 10.2. Latency threshold breach alert

~~~yaml
groups:
  - name: checkout-latency-alerts
    rules:
      - alert: CheckoutSlowRequestFractionHigh
        expr: |
          (
            (
              sum by (service) (
                rate(http_request_duration_seconds_bucket{
                  service="checkout",le="0.3"
                }[5m])
              )
              /
              sum by (service) (
                rate(http_request_duration_seconds_count{
                  service="checkout"
                }[5m])
              )
            ) < 0.99
          )
          and on (service)
          (
            sum by (service) (
              rate(http_request_duration_seconds_count{
                service="checkout"
              }[5m])
            ) > 1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Checkout ≤300ms rate fell below 99%"
~~~

**Note:** a 99% SLO over 30 days does not mean every 5-minute window **must** stay ≥99%. This rule alerts on short-term degradation, not proof that the entire SLO period was breached.

### 10.3. Multiwindow burn-rate

A common strategy for a 99.9% SLO requires elevated burn simultaneously in a **5m short window** and a **1h long window**. Example expression assuming matching recording metrics exist:

~~~promql
(
  service:http_bad_ratio:5m > (14.4 * 0.001)
)
and on (service, environment)
(
  service:http_bad_ratio:1h > (14.4 * 0.001)
)
~~~

**The two names `service:http_bad_ratio:5m` and `service:http_bad_ratio:1h` are prerequisites here**, not created by the `:rate5m` rules in section 9. To run this expression, create two dedicated recording rules from the **exact same bad/valid definitions** using `[5m]` and `[1h]` windows first, along with traffic guards and missing-data handling.

The 14.4 burn-rate threshold comes from multiwindow guidance for 30-day SLOs; real setups also pair windows like 30m/6h at threshold 6 with matching severities and routing. Never copy a single pair blindly to replace your organization's full SRE alerting policy.

### 10.4. Why SLI alerts go silent when telemetry vanishes

If the denominator is empty, `bad/valid` returns empty; the ratio alert has no vector element to fire. Separate completeness alerts are therefore essential:

~~~yaml
groups:
  - name: monitoring-completeness
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="app-http",service="checkout"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: CheckoutTargetGroupMissing
        expr: absent(up{job="app-http",service="checkout"})
        for: 5m
        labels:
          severity: critical

      - alert: CheckoutRequestCounterMissing
        expr: absent_over_time(
          http_requests_total{job="app-http",service="checkout"}[10m]
        )
        for: 2m
        labels:
          severity: warning
~~~

Limitations: `absent(up{service="checkout"})` catches only **total loss of the group**, not losing one of several replicas. Independent expected-target counts/inventory are needed; `up=0` only signals scrape failure, not guaranteed user impact. If Prometheus itself dies, it cannot evaluate its own rules; external monitoring or HA is required.

## 11. Missing Data, Zero Traffic, and Defining "No Observations"

### 11.1. Three distinct cases

| Case | Query behavior | How to read |
| --- | --- | --- |
| Samples present, request rate >0, error rate =0 | Availability can equal 1 | Traffic exists with zero bad events recorded |
| Samples present, request rate =0 | Ratio `0/0` yields `NaN` | No requests available to estimate a ratio |
| Counter absent or range lacks samples | Empty vector | Insufficient data; **never automatically 100% availability** |

A zero denominator differs from an **absent** denominator; lost samples differ from a Counter holding steady at zero. Avoid painting "No data" panels as 100% just to keep dashboards green.

### 11.2. Conditional zero-fill for uninitialized 5xx counters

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

The RHS of `or` creates a 0 numerator **only for services with a live total-request series**. It does not fabricate vanished services. Still, if scraping fails while older samples sit in the window, the expression can calculate from stale-edge data; track freshness and `up` separately.

A cleaner instrumentation-level solution is **pre-initializing** Counter label combinations across finite known values (e.g., `status_class="5xx"`), avoiding dynamic per-user or URL-ID labels.

### 11.3. Low traffic produces extreme ratios

One request with one 5xx yields a 100% error ratio. 100,000 requests with one 5xx yields 0.001%. Both are arithmetically true yet carry vastly different statistical confidence and operational impact.

When alerting, consider:

- Minimum traffic guards tailored to each SLO, not one blanket threshold for every service.
- Longer windows when traffic is sparse.
- Event-count thresholds or absolute error counts alongside ratios.
- Distinguishing seasonal/batch services from 24/7 APIs.
- Explicit **No data / insufficient traffic** states rather than defaulting SLI to 1.

### 11.4. Verifying data freshness

~~~promql
# Check if targets are still scraping and up samples are recent.
up{job="app-http"}

time() - timestamp(up{job="app-http"})

# Count Counter samples over 5 minutes.
count_over_time(http_requests_total{job="app-http"}[5m])

# Fraction of present up samples equal to 1 over 10 minutes.
avg_over_time(up{job="app-http"}[10m])
~~~

`count_over_time()` counts **samples** in the range, not requests. `avg_over_time(up)` measures scrape success rate across present 0/1 samples; **it cannot detect a replica completely disappearing** from discovery.

## 12. Labels, Aggregation, and Vector Matching

### 12.1. Keep matching scopes on numerator and denominator

For availability by `(service, environment)`:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

Both sides share the exact label set after aggregation, so vector division pairs cleanly. If the numerator kept `instance` while the denominator kept only `service`, output turns empty due to label mismatch; never mistake empty for 0%.

Do not use `group_left` to patch mismatched aggregations when aiming for a service-level ratio. Bring both sides to the **same group-by granularity** before dividing.

### 12.2. By route and method

~~~promql
# HTTP 5xx ratio per route template and method.
sum by (service, route, method) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, route, method) (
  rate(http_requests_total[5m])
)
~~~

Keep in mind low-traffic route ratios can be noisy; dashboards should display **total requests/s** alongside ratios. For user-journey SLOs, filter to the relevant entrypoints and cases instead of mixing unrelated fast endpoints.

### 12.3. Uneven traffic across cohorts

Never take `avg by(service)(availability_ratio_by_instance)` when you want the ratio across **all requests**. Compute:

\[
\operatorname{SLI}_{service}
=\frac{\sum_i \mathrm{good}_i}
{\sum_i \mathrm{valid}_i}.
\]

This is a request-weighted average where each instance's weight is its valid request count. The same applies when rolling up across routes, regions, or time: **preserve separate good and valid counts or rates**, rather than averaging ratios.

### 12.4. Do not mix double-counted sources

A single request can be recorded at ingress, application, and service mesh. If they share a metric name differing only by `job`, `sum by(service)` without a source filter adds each request 2–3 times. Then the SLI no longer counts "each user request once." Choose one source of truth and filter `job/source` explicitly.

## 13. Hands-On Lab: Computing Three SLIs from Two Exporters

This lab generates **synthetic HTTP observations** without real business traffic. Two Python exporters publish:

- Counter `demo_http_requests_total` with `route,method,status`.
- Classic histogram `demo_http_duration_seconds_bucket/_count/_sum` with the **same labels**, enabling good+fast calculations.
- Prometheus scraping at `scrape_interval=10s`.

Create all example files inside a **dedicated lab directory**, not inside the Markdown module tree.

### 13.1. Expected arithmetic before running

Every **5 seconds**, the exporters generate synthetic observations:

| Exporter | Route | Method | Status | Duration | Observations/tick |
| --- | --- | --- | --- | --- | ---: |
| `checkout-a` | `/api/orders/{id}` | GET | 200 | 0.08s | 80 |
| `checkout-a` | `/api/checkout` | POST | 200 | 0.20s | 19 |
| `checkout-a` | `/api/checkout` | POST | 500 | 0.05s | 1 |
| `checkout-b` | `/api/orders/{id}` | GET | 200 | 0.08s | 10 |
| `checkout-b` | `/api/checkout` | POST | 200 | 0.45s | 6 |
| `checkout-b` | `/api/checkout` | POST | 500 | 1.20s | 4 |

Lab definitions:

- **Valid** = all observations across both exporters.
- **Good availability** = HTTP 2xx/3xx (here status 200).
- **Good latency** = duration `≤0.3s`, regardless of HTTP status.
- **Good combined** = status 2xx/3xx **and** duration `≤0.3s`.

Arithmetically out of 120 observations/tick:

| Quantity | Observations/tick | Ratio |
| --- | ---: | ---: |
| Valid | 120 | 100% |
| Good availability (200) | 115 | **95.833%** |
| Bad 5xx | 5 | 4.167% |
| Good latency ≤300ms | 110 | **91.667%** |
| Good availability **and** fast ≤300ms | 109 | **90.833%** |

Why `fast=110` yet `success∩fast=109`: `checkout-a` emits **one very fast HTTP 500 (0.05s)**. Fast responses **do not mean successful ones**. You cannot obtain `109/120` by multiplying `115/120` and `110/120`.

### 13.2. File `app.py`

~~~python
import os
import time
from prometheus_client import Counter, Histogram, start_http_server

PROFILE = os.getenv("PROFILE", "checkout-a")

# route, method, status, duration_seconds, observations_per_tick
PROFILES = {
    "checkout-a": [
        ("/api/orders/{id}", "GET", "200", 0.08, 80),
        ("/api/checkout", "POST", "200", 0.20, 19),
        ("/api/checkout", "POST", "500", 0.05, 1),
    ],
    "checkout-b": [
        ("/api/orders/{id}", "GET", "200", 0.08, 10),
        ("/api/checkout", "POST", "200", 0.45, 6),
        ("/api/checkout", "POST", "500", 1.20, 4),
    ],
}
if PROFILE not in PROFILES:
    raise ValueError("PROFILE must be checkout-a or checkout-b")

requests = Counter(
    "demo_http_requests",
    "Synthetic HTTP requests, by route, method and status.",
    ["route", "method", "status"],
)
durations = Histogram(
    "demo_http_duration_seconds",
    "Synthetic HTTP request durations in seconds.",
    ["route", "method", "status"],
    buckets=(0.1, 0.3, 0.5, 1.0, 2.0),
)

observations = []
for route, method, status, seconds, quantity in PROFILES[PROFILE]:
    labels = dict(route=route, method=method, status=status)
    counter = requests.labels(**labels)
    histogram = durations.labels(**labels)
    observations.append((counter, histogram, seconds, quantity))

start_http_server(8000, addr="0.0.0.0")

while True:
    for counter, histogram, seconds, quantity in observations:
        counter.inc(quantity)
        for _ in range(quantity):
            histogram.observe(seconds)
    time.sleep(5)
~~~

`Counter("demo_http_requests")` exposes `demo_http_requests_total` in Prometheus exposition. Histogram `demo_http_duration_seconds` exposes classic `_bucket`, `_sum`, and `_count` series including `le="0.3"` for the latency SLO threshold.

Each loop increments Counters and records 120 synthetic histogram observations, **without** serving 120 real business HTTP requests. `/metrics` is served via `start_http_server`. In the lab, `rate()` approximates the 5s tick rates; because of scheduling and scrape jitter, do not demand exact equality to many decimal places.

### 13.3. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    static_configs:
      - targets: ["checkout-a:8000", "checkout-b:8000"]
        labels:
          service: checkout
          environment: lab
~~~

Prometheus attaches `service="checkout"` and `environment="lab"` to both targets; `instance` gets each target address, allowing per-replica drill-down.

### 13.4. File `compose.yaml`

~~~yaml
services:
  checkout-a:
    image: python:3.12-slim
    environment:
      PROFILE: checkout-a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  checkout-b:
    image: python:3.12-slim
    environment:
      PROFILE: checkout-b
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
      - checkout-a
      - checkout-b

volumes:
  prometheus-data:
~~~

Exporter ports exist only inside the Docker network and are not published to the host. Prometheus port 9090 binds to `127.0.0.1` on the lab host. The lab needs network access initially to pull images and packages; production should pin image digests and dependencies, prebuild images, and secure metrics APIs via network controls, TLS/auth, and least-privilege access.

### 13.5. Start and wait for samples

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 checkout-a
docker compose logs --tail=40 checkout-b
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Open:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Both `checkout-a:8000` and `checkout-b:8000` must show UP. Because exporters install `prometheus-client` at startup, they may miss the first scrape or two; inspect logs and wait for enough samples to fill the `[1m]` window.

### 13.6. Exercise A — Inspecting sources and total valid events

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

demo_http_duration_seconds_bucket{job="app-http",le="0.3"}

demo_http_duration_seconds_count{job="app-http"}

sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Expected total valid RPS:

\[
\frac{120\ \text{requests/tick}}{5\ \text{seconds/tick}}
=24\ \text{RPS}.
\]

Never mistake `sum(demo_http_requests_total)` for RPS: raw Counters accumulate from process startup and reset on restart.

### 13.7. Exercise B — Availability SLI

~~~promql
# 2xx/3xx success RPS by service.
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http",status=~"2..|3.."
  }[1m])
)

# Success / all requests.
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http",status=~"2..|3.."
  }[1m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Expected:

~~~text
Good RPS ≈ 115/5 = 23 RPS
Valid RPS ≈ 120/5 = 24 RPS
Availability SLI ≈ 23/24 = 0.958333 = 95.833%
~~~

Alternative bad-ratio computation:

~~~promql
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http",status=~"5.."
  }[1m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Since the lab emits only 200 and 500, the error ratio is `5/120 ≈ 4.167%` and availability is `1 − 4.167% ≈ 95.833%`. If 4xx or timeouts are present, verify both definitions against your policy.

### 13.8. Exercise C — Latency threshold SLI

~~~promql
sum by (service) (
  rate(demo_http_duration_seconds_bucket{
    job="app-http",le="0.3"
  }[1m])
)
/
sum by (service) (
  rate(demo_http_duration_seconds_count{
    job="app-http"
  }[1m])
)
~~~

Expected:

~~~text
Fast <=0.3s: 110 requests/tick
Valid:        120 requests/tick
Latency SLI:  110/120 = 0.916667 = 91.667%
~~~

Why is the fast count 110 rather than 109? Because an **HTTP 500** on `checkout-a` had duration 0.05s. Histogram latency ignores status unless the query explicitly filters `status`.

### 13.9. Exercise D — Good combined: successful and ≤300ms

~~~promql
sum by (service) (
  rate(demo_http_duration_seconds_bucket{
    job="app-http",
    status=~"2..|3..",
    le="0.3"
  }[1m])
)
/
sum by (service) (
  rate(demo_http_duration_seconds_count{
    job="app-http"
  }[1m])
)
~~~

Expected:

~~~text
Good + fast: 109 requests/tick
Valid:       120 requests/tick
Combined:    109/120 = 0.908333 = 90.833%
~~~

Compare with:

~~~text
Availability x LatencySLI ≈ 0.958333 x 0.916667 = 0.878472
Actual good-and-fast SLI = 0.908333
~~~

The two numbers differ because being fast and succeeding are **not independent** in the lab data. That is why `status` must sit directly on the histogram bucket metric when an SLO requires the intersection.

### 13.10. Exercise E — Mean and p95 from the same histogram

~~~promql
# Mean seconds/request.
sum by (service) (
  rate(demo_http_duration_seconds_sum[1m])
)
/
sum by (service) (
  rate(demo_http_duration_seconds_count[1m])
)

# P95 from classic buckets, keeping le before histogram_quantile.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_duration_seconds_bucket[1m])
  )
)
~~~

Mean from synthetic data:

~~~text
checkout-a:
  80*0.08 + 19*0.20 + 1*0.05 = 10.25 seconds/tick
checkout-b:
  10*0.08 + 6*0.45 + 4*1.20 = 8.30 seconds/tick
Global mean:
  (10.25 + 8.30) / 120 = 0.154583 s ≈ 154.6ms
~~~

Across the lab, cumulative buckets have 110 observations ≤0.3s and 116 ≤0.5s. The 95th percentile rank is 114/120, landing in bucket `(0.3,0.5]`. Classic histogram linear interpolation estimates:

\[
\widehat{p95}
\approx 0.3 + \frac{114-110}{116-110}\,(0.5-0.3)
\approx 0.4333\ \text{seconds}.
\]

This is a **bucket-interpolated estimate**, not necessarily equal to the p95 of raw durations. That is also why p95 should never be used to guess ≤300ms compliance when you can read the threshold bucket directly.

### 13.11. Exercise F — Per-instance view and impact of losing an exporter

~~~promql
# Availability SLI per instance.
sum by (instance) (
  rate(demo_http_requests_total{status=~"2..|3.."}[1m])
)
/
sum by (instance) (
  rate(demo_http_requests_total[1m])
)

# Total RPS per instance.
sum by (instance) (
  rate(demo_http_requests_total[1m])
)
~~~

Next, test in your **isolated lab**:

~~~bash
docker compose stop checkout-b
~~~

Observe:

~~~promql
up{job="app-http"}

sum by (service) (
  rate(demo_http_requests_total[1m])
)
~~~

When exporter `b` stops, `up{instance="checkout-b:8000"}` turns 0. Its request metrics become stale; range functions can briefly keep using older samples inside the window until they fall out of range. Stopping the synthetic source lowers **simulated** traffic here, yet in production losing metrics **does not prove** user traffic fell.

Restart:

~~~bash
docker compose start checkout-b
~~~

Counters reset normally when the Python process restarts; per-series `rate()` handles resets once enough samples arrive. Do not rely on a stopped-exporter test to prove a short-window SLI captures user-side disconnect errors.

### 13.12. Exercise G — API response and cleaning up the lab

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(demo_http_requests_total[1m]))'
~~~

Inspect `data.result` for labels and values. If empty, check scrape/`up`, window, and metric names—never treat empty as 0. If `warnings`/`infos` appear, inspect them for type issues or dropped data.

Tear down:

~~~bash
docker compose down
~~~

This preserves the named volume by default; remove volume data only when sure it belongs to a disposable lab with nothing worth keeping.

## 14. Grafana: Displaying Enough Evidence for Decisions

An SLI dashboard should include:

| Panel | Expression/quantity | Question |
| --- | --- | --- |
| Availability SLI 5m | `1 - 5xx_RPS / total_RPS` | What fraction of requests avoided server errors? |
| Latency threshold SLI 5m | `fast_bucket_RPS / duration_count_RPS` | What fraction of requests met the latency threshold? |
| Good-and-fast SLI | `success_fast_bucket_RPS / valid_RPS` | What fraction were both functionally good and fast? |
| SLO 30d progress | `sum(increase(good[30d])) / sum(increase(valid[30d]))` | Where does the current SLO window stand? |
| Bad events/s | `sum(rate(5xx_count[5m]))` | Are absolute errors rising? |
| Request throughput | `sum(rate(total_count[5m]))` | Does the denominator have meaningful traffic? |
| Latency p95 | `histogram_quantile(0.95, sum by(service,le)(rate(bucket[5m])))` | How is the latency tail moving? |
| Per-route SLI | `sum by(service,route)(...)/sum by(service,route)(...)` | Which user journey is affected? |
| Scrape health | `up` and target inventory | Are we losing observability? |
| Error budget/burn | `bad_ratio/(1-SLO)` | How fast is error budget burning? |

Names like `5xx_RPS`, `fast_bucket_RPS`, `good`, and `valid` in the table are **explanatory shorthand**, not copy-pasteable metric names. Use the full queries from sections 5–10 verified against your environment.

### 14.1. Units

| Measurement | PromQL value | Recommended Grafana unit |
| --- | --- | --- |
| Availability/latency ratio | `0.998` | Percent (0.0–1.0), renders 99.8% |
| Request rate | `32.5` | Requests/s |
| Mean/p95 latency | `0.245` | Seconds (or display equivalent 245ms) |
| Burn rate | `14.4` | Unitless or `×` |
| Total requests in window | `100000` | Requests |

Never multiply by 100 in PromQL and also select fractional percent in Grafana; the chart will display 100× too high.

### 14.2. No data and null are not 100% SLI

Grafana lets you map `No data` to defaults, connect nulls, or fill 0 via transformations. Those alter display only—**they do not restore missing Prometheus samples**. An SLI chart needs an explicit **data unavailable** state or separate completeness indicator instead of turning missing data into "healthy."

Test queries in Prometheus Table and HTTP API before customizing panel visuals. For Grafana alert evaluators, configure explicit No Data / Error states matching risk rather than turning query failures into OK.

### 14.3. Grafana rate interval vs. recording rules

In a Grafana panel, you can write:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

`$__rate_interval` is substituted by Grafana with a window sized for scrape interval and panel resolution. **The Prometheus rule evaluator does not understand Grafana variables**, so recording/alerting rules must use explicit durations like `[5m]` or `[1h]`.

Zooming from 15 minutes to 30 days changes Graph `step` (evaluation frequency), not scrape frequency. A smooth line on a 30-day dashboard does not prove short outages never happened.

## 15. Measurement Traps That Can Corrupt SLIs

### 15.1. Missing requests by observing only completed responses

A server-side Counter incremented **when a request finishes** misses requests that never reached the handler or disconnected early. A latency histogram recording only completed requests can make a severely stalled system look like **low traffic and low p95** while hung requests never call `observe`.

Cross-check gateway/ingress telemetry, timeout metrics, in-flight gauges, queues, client-side errors, or synthetic probes whenever the SLO represents end-to-end experience. Never declare an app healthy solely because its histogram shows low latency.

### 15.2. Mismatched denominators

Availability uses Counter `http_requests_total`, while latency uses Timer count `http_request_duration_seconds_count`. If the Timer skips 404/500s or covers only select routes, the two denominators **are not equivalent**. For combined SLIs, give the histogram `status`/`outcome` labels covering the exact same valid set rather than stitching unmatched totals together.

### 15.3. Mixing production/staging or clusters/regions

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

If both `prod` and `staging` exist, this sums them together, letting staging traffic inflate or distort production success rates.

Filter `environment="prod"` and keep `by(service,environment)` when needed. When SLOs commit per region, preserve `region` or report per-region SLIs separately; a low-traffic downed region can hide inside global aggregates.

### 15.4. Counter resets and series churn

`rate()` handles per-series Counter resets, yet disappearing labels/targets or identity changes during deploys can drop contributions temporarily. Never use `rate(sum(counter))`. If availability magically jumps right after a rollout, check target inventory and series counts—**missing telemetry often looks like fewer errors**.

### 15.5. Histogram bucket mismatches and quantiles

If one replica has `le="0.3"` and another does not, `sum by(service,le)` no longer aggregates the same population at every upper bound. A latency SLI querying bucket `0.3` counts only replicas having that bucket, while `_count` counts all replicas: **the ratio becomes badly skewed**.

Standardize bucket boundaries and labels across all replicas before aggregating. When changing bucket schemas, carefully review historical queries spanning both versions; Prometheus cannot reconstruct missing buckets from stored data.

### 15.6. Non-2xx is not always a user-facing failure

Good vs. valid definitions require a product owner. If a checkout 401 is the expected response for an unauthenticated caller, counting 401 as bad artificially depresses availability. Conversely, returning HTTP 200 with a business-error JSON body inflates HTTP-status-only availability. For complex journeys, add **business outcome Counters** or synthetic checks beyond HTTP status.

### 15.7. Do not infer threshold compliance from p95

P95 from a histogram estimates a quantile location. Asking "are 99% of requests ≤300ms?" should directly query `bucket{le="0.3"} / count`. A p95 of 290ms does not prove 99% of requests are ≤300ms; it speaks only to the 95th percentile.

## 16. Cardinality, Performance, and Security

### 16.1. Series scale when instrumenting HTTP histograms

Suppose 10 instances × 20 route templates × 4 methods × 5 status groups:

\[
10 \times 20 \times 4 \times 5
=4{,}000\ \text{label sets}.
\]

A classic histogram with 5 finite buckets plus `+Inf` creates 6 `_bucket` series plus `_sum` and `_count` = **8 series per label set**. Estimate:

\[
4{,}000\times8=32{,}000\ \text{time series}
\]

for one histogram alone. If the app also emits a request Counter with the same labels, add ~4,000 series. With 15s scraping and all series active, 32,000 series alone generate ~`32,000×4=128,000 samples/minute`.

This is a **theoretical upper bound**, before subtracting unvisited combinations or adding client `_created` series, metadata, head/index overhead, and query cost. Recording every route and every individual status code costs more than `status_class`; balance granularity against real diagnostic need.

### 16.2. Label rules

- Use `route="/api/orders/{id}"`, never `route="/api/orders/782349"`.
- Never use `user_id`, email, request ID, session ID, token, or raw URL/query string as labels.
- Keep `service`, `environment`, `route`, `method`, and `status/outcome` finite and organizationally standardized.
- Never add `result_detail` labels holding exception messages or SQL text.
- Record `good`/outcome at instrumentation time instead of running giant regexes over messy labels.
- Place histogram buckets closely around SLO thresholds; keep boundaries uniform across replicas.

### 16.3. Protecting telemetry

Prometheus `/metrics`, the query API, Grafana, and alert annotations can expose topology, routes, and business labels. Never expose tokens, secrets, or PII; enforce access controls, network boundaries, TLS/auth, retention, and auditing appropriate to the environment. Never open endpoints publicly just to run an SLI check.

### 16.4. Query performance

Evaluating `sum(rate(metric[30d]))` over hundreds of thousands of series is expensive, especially on `query_range` across many steps. For long-horizon SLOs:

- Scope queries tightly by `job/environment/service`.
- Keep cardinality low at instrumentation time.
- Use recording rules for numerators/denominators at sensible cadences, or trustworthy long-term storage/rollups.
- Ensure Counter rollups handle resets properly and **preserve good/valid sums**, not averaged ratios.
- Verify actual sample retention covers the chosen SLO window.
- Watch query latency, TSDB memory, sample ingestion, and API warnings during histogram upgrades.

**Never trade away SLI accuracy for a pretty chart.** Dashboards may downsample visually, but SLO evaluation demands accurate underlying counting and aggregation.

## 17. SLI Troubleshooting Runbook

| Symptom | Likely cause | Check |
| --- | --- | --- |
| `up=1` yet users report errors | Metrics endpoint works while business/API fails | 5xx ratio, business outcomes, synthetic probes, gateway |
| Availability ratio empty | Missing numerator/denominator, sparse samples, wrong labels | Query each side, `up`, raw Counters, label matching |
| Availability shows 100% with no traffic | Broken dashboard fallback filling 1 or 0 | Check denominator; 0/0 is NaN, empty is not healthy |
| Availability too low despite valid 401s | Good-status definition misaligned | Clarify good/valid rules with product owner |
| Availability high while clients time out | Requests never reach app, proxy/client failures unrecorded | Inspect ingress/blackbox/client telemetry |
| Low latency compliance ratio | Bucket threshold, slow requests, traffic mix | `_bucket{le=T}`, `_count`, `by(route/method)` |
| Latency ratio breaks right after deploy | Replicas expose mismatched bucket boundaries | Compare `le` lists per instance |
| p95 disagrees with latency compliance ratio | Two different metrics; p95 is a quantile estimate | Check buckets, SLO threshold, and window |
| Combined SLI ≠ availability × fast | Success and latency are not independent | Put status on histogram to measure true intersection |
| Burn rate spikes under low traffic | A couple of bad events on a tiny denominator | Traffic guard, event-count/window, sensitivity |
| 30d SLO query returns empty | Retention shorter than W, query timeout, missing samples | Check retention, raw counters, long-term backend |
| One region down yet global SLI looks fine | Low-traffic region carries little global weight | Add per-region/critical-journey panels and alerts |
| 5xx ratio drops to 0 after exporter failure | Missing metrics zero-filled or only healthy targets left | `up`, expected replicas, freshness, recording rules |
| API succeeds yet Grafana lacks series | Type warnings/infos, transforms, time step, labels | Prometheus Table, HTTP API, Grafana Query Inspector |
| Metrics vanish after relabeling | Target dropped or `metric_relabel` stripped Counter | Targets, discovered labels, scrape config |
| Histogram query too slow | `bucket × route × method × status × instance` cardinality | Head series, sample ingestion, label design |

### 17.1. Eight-step procedure

1. **Read the SLO contract:** valid/good/bad, entrypoints, regions, sources, targets, windows, and exclusions.
2. **Verify measurement point:** app, ingress, client, blackbox; which failures are invisible to current telemetry?
3. **Inspect raw metrics:** exact names, labels, `up`, series presence, `_count/_bucket`, timestamps.
4. **Check timing:** scrape interval, `rate[W]`, sample counts, resets, retention, and Graph step.
5. **Separate numerator/denominator:** run both `rate` queries independently; check label matching and whether numerator is a true subset of valid.
6. **Check zero/missing states:** zero denominator, empty vectors, stale samples, fallbacks, and target inventory.
7. **Check grouping:** per-instance, route, method, region, traffic weights, and bucket boundaries.
8. **Check downstream layers:** recording rules, burn alerts, Grafana percent units, No Data policy, and API warnings.

Rule: **never conclude users are happy just because the dashboard shows zero error points.** Keeping observability itself alive is a separate operational objective.

## 18. Self-Check Questions and Exercises

1. Why does `up=1` fail to prove request-based availability is 100%?
2. Distinguish **SLI**, **SLO**, and **SLA** using a checkout API example.
3. Given 200, 404, and 503 responses under a "bad is 5xx" policy, which statuses are good? What are the drawbacks of this definition?
4. Why can a 401 be functionally valid? When should 429 count as a bad event?
5. Will an app Counter record a request that times out before reaching the handler? Where else must you measure?
6. Define numerator and denominator for an HTTP 2xx/3xx availability SLI.
7. Write PromQL for `1 − 5xx/total` availability by `service,environment`, handling Counter resets in the right order.
8. Why is `avg(availability_by_instance)` usually wrong when instances receive unequal traffic?
9. Distinguish request-based vs. time-based availability; why does 0.1% request error not equal 43.2 minutes of downtime?
10. What does `probe_success` measure? Why doesn't averaging probe samples prove continuous time coverage?
11. What does `_bucket{le="0.3"}` mean? How does `_bucket{le="+Inf"}` relate to `_count`?
12. Write a ≤300ms latency SLI using classic histogram buckets and counts across two replicas.
13. If the SLO threshold is 300ms yet the histogram lacks a `0.3` bucket, can you compute the exact ≤300ms ratio?
14. Why is `histogram_quantile(0.95, ...)` not the fraction of requests ≤300ms?
15. Why shouldn't you average per-instance p95 values to get service p95?
16. Why doesn't the combined "success AND ≤300ms" SLI equal `availability × latency` ratio by default?
17. In the lab, compute availability from 115/120 requests and 5xx percentage from 5/120.
18. In the lab, why are there 110 fast requests yet only 109 success-and-fast requests? Compute both ratios.
19. Compute the mean and estimated classic p95 in the lab from the provided data.
20. With a 99.9% SLO and 10 million valid requests, how many bad events is the request error budget?
21. With a 99.9% SLO and a 1.44% bad ratio, what is the burn rate?
22. Why might a high-error-ratio rule stay silent when metrics vanish?
23. Distinguish a 0 denominator from an empty-vector denominator in PromQL division.
24. If a service scales from 1 to 5 instances during a rollout, what must you check before trusting an "improved" SLI?
25. How many theoretical series does a histogram with 5 finite buckets, `+Inf`, `_sum`, and `_count` produce across 4,000 label combinations?
26. Name four label dimensions worth keeping in a per-route latency SLI and four label types to avoid.
27. Why can app-metric availability SLI and probe availability disagree at the exact same timestamp?
28. Outline a runbook to separate "real service outage", "broken metric pipeline", and "wrong SLI formula".

**Suggested answers:**

- (1) `up` measures only scraping. (2) Measurement / target / agreement. (3) 200 and 404 are non-5xx, 503 is bad; misses timeouts/business outcomes and 4xx validity nuances.
- (4) Auth rejection per spec; 429 can reflect capacity limits or policy. (5) Often no; measure at ingress/client/synthetic probes.
- (6) Total 2xx/3xx requests / total valid requests. (7) `1 - sum by(service,environment)(rate(5xx[W])) / sum by(...)(rate(total[W]))`.
- (8) Weights must follow valid request counts. (9) One weights by requests, the other by duration. (10) Outcome of probe checks; missing samples break coverage.
- (11) Cumulative count ≤0.3s; `+Inf` corresponds to total observations. (12) `sum by(service)(rate(bucket{le="0.3"}[W])) / sum by(service)(rate(count[W]))`.
- (13) No; requires exact bucket boundary or yields an error-prone estimate. (14) Quantile location is not a threshold fraction. (15) Quantiles are non-linear.
- (16) Independence cannot be assumed; requires joint instrumentation. (17) 95.833% and 4.167%. (18) One fast 500; fast 91.667%, combined 90.833%.
- (19) Mean `18.55/120 ≈ 0.1546s`, estimated classic p95 `0.4333s`. (20) `10,000` bad events. (21) `14.4`.
- (22) Empty vectors create no alert instances; completeness alerts are needed. (23) `0/0=NaN`, whereas absent series yield an empty vector. (24) Expected inventory, status, label churn, Counter resets, missing samples.
- (25) `4,000 × (6+2) = 32,000` series. (26) E.g., `service`, `environment`, route template, `method`; avoid raw URL/user ID/token/request ID.
- (27) Different vantage points and sampling cadence; apps can miss failures happening before app code runs. (28) Check SLO contract/source → `up`/targets → raw series → numerator/denominator → aggregation → Grafana.

## 19. Operational Checklist Before Publishing an SLI

- [ ] Written **SLI definition document**: good, bad, valid, entrypoints, source-of-truth, units, and SLO window.
- [ ] Separated request-based, time-based, and probe-based availability; `up` is not used as user availability.
- [ ] Clear policy for HTTP 4xx, 5xx, timeouts, client disconnects, and business failures.
- [ ] Every Counter applies `rate()/increase()` **before `sum()`** to handle per-series resets.
- [ ] Numerator and denominator share population, labels, scope, and observation window.
- [ ] Latency threshold SLI has a classic histogram bucket `le=T` matching the SLO target.
- [ ] If the SLI requires success∩fast, metrics directly capture the **intersection of both conditions**.
- [ ] Not confusing p95/mean with threshold compliance ratios; not averaging per-instance p95s.
- [ ] Not averaging per-instance/region/window ratios when a request-weighted ratio is required.
- [ ] Dashboards and rules distinguish zero traffic, missing series, NaN, and scrape failures.
- [ ] Dedicated completeness monitoring exists: `up`, `absent()`, expected replicas, and external/HA checks where needed.
- [ ] Recording rules retain numerator/denominator or sufficient data to re-aggregate SLIs accurately.
- [ ] Error budgets and burn-rate alerts use realistic targets, windows, and traffic guards.
- [ ] Grafana formats 0–1 fractions as percentages properly; No Data never auto-flips to SLO met.
- [ ] `route`/`method`/`status`/`outcome` labels are finite; no PII, tokens, raw URLs, or request IDs.
- [ ] Histogram bucket schemas match across replicas; verified during deployments and native-histogram migrations.
- [ ] Sample retention/long-term rollups cover the full chosen SLO window.
- [ ] Verified raw PromQL, Prometheus HTTP API, and hand arithmetic against synthetic events.

## 20. Official References and Conclusion

Cross-check against your running Prometheus, SDK, and environment versions:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, timestamps, staleness, labels.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile`, `histogram_fraction`, and `*_over_time` functions.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, vector matching, `or`, `and`.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — cumulative buckets, means, quantiles, and Apdex/latency SLOs.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — expressions, `for`, and alert labels.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — recording syntax and evaluation semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — query results, warnings, and infos.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) — user perspective and choosing SLIs/SLOs.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — error budgets, burn rates, and multiwindow alerts.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — dashboards and template variables.

**Conclusion:** A trustworthy SLI starts with a **measurement contract**: which events are valid, which are good, who observes them, and over what window. For request-based availability, use `sum(rate(good_counter[W]))/sum(rate(valid_counter[W]))` or `1 - sum(rate(bad_counter[W]))/sum(rate(valid_counter[W]))`. For latency-threshold SLIs, use classic histogram `sum(rate(bucket{le=T}[W]))/sum(rate(count[W]))`; when requiring successful **and** fast, instrument the joint intersection directly. P95 and mean aid diagnostics without replacing threshold compliance ratios. Always show SLIs beside traffic, `up`/probes, expected targets, missing-data indicators, and error budgets so **losing observability** is never mistaken for **a healthy service**.
