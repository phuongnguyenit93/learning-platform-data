# Calculating Error Ratio While Handling Zero-Traffic Services

## Lesson Objectives

**Error ratio** is one of the most important operational queries in Prometheus: out of all processed requests, what fraction failed? A seemingly simple formula like `rate(errors_total[5m]) / rate(requests_total[5m])` can return wrong results, `NaN`, or **no series at all** when a service receives no requests, has never emitted an error yet, loses metrics, or has mismatched labels between numerator and denominator.

This lesson belongs to the **Operational Queries** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. It connects counter semantics, scraping, labels, PromQL queries, recording/alerting rules, and Grafana to deciding **when to display 0%, when to display "no traffic", and when to alert on missing data**.

After this lesson, you will be able to:

1. Define error ratio using the **same request set** in both numerator and denominator.
2. Compute counter `rate`/`increase` properly before aggregating across multiple instances.
3. Clearly distinguish **0 errors**, **0 requests**, and **absent telemetry**.
4. Use `or on(job)` with `0 * denominator` to backfill an uninstrumented numerator **without fabricating data for vanished jobs**.
5. Apply a minimum traffic condition to prevent alerting on a handful of isolated requests.
6. Avoid `NaN`, `+Inf`, and vector matching failures; understand the limitations of `clamp_min` and `or vector(0)`.
7. Design dashboards, recording rules, and alerts that separate real errors from missing telemetry.
8. Verify correctness using hand-worked tables, subexpressions, PromQL, and exercises.

**Core principle:** "No observed errors" **does not mean** "the service is serving requests at a 0% error rate." Every division must have a **present and meaningful denominator**.

## 1. Error Ratio Definition and Metric Contract

Suppose an application instruments a counter:

~~~text
# HELP http_requests_total Total completed HTTP requests.
# TYPE http_requests_total counter
http_requests_total{job="checkout-api",instance="a:8080",code="200"} 125000
http_requests_total{job="checkout-api",instance="a:8080",code="500"} 420
http_requests_total{job="checkout-api",instance="b:8080",code="200"} 110000
http_requests_total{job="checkout-api",instance="b:8080",code="503"} 180
~~~

These numbers are **cumulative counter values** at a single scrape, **not** request counts over 5 minutes. The metric name and `code` label in this lesson are an example contract; many applications use `status`, `status_code`, `route`, or different metric names. When applying this, verify names and labels in your actual system.

Over a window with total requests \(N\) and requests considered errors \(E\), the error ratio is:

\[
\mathrm{error\ ratio}=\frac{E}{N},\qquad N>0,\quad 0\leq E\leq N.
\]

- A value of **0.02** means 2% of requests in the same window were errors.
- A value of **0** means the system had measured requests and no measured errors per the definition, **assuming reliable telemetry**.
- When **N = 0**, error ratio is **undefined** as a division, even if the error count is also zero.
- When **N cannot be measured**, you cannot infer N=0; this is **missing data**, not a valid zero.

### 1.1. Defining exactly what counts as an "error"

In the HTTP example with label `code`:

~~~promql
http_requests_total{code=~"5.."}
~~~

selects HTTP **5xx**. This is a common **server-side HTTP** error definition for availability, but **not a universal SLO definition**:

- In some cases HTTP 4xx represents user error and should not count as a system failure.
- In other cases the app returns HTTP 200 while a business operation failed; you need business error metrics or another classification.
- A client-side timeout may never produce a server response counter; you need ingress/proxy or probe telemetry.
- If an API serves both successes and failures across many routes, decide which endpoints are in SLI scope.
- Clarify how retries, cancellations, gRPC statuses, 429, 499, circuit breakers, and partial failures belong in numerator or denominator.

**The numerator must be a subset of the denominator.** Do not divide ingress errors by downstream service requests without proving consistent scope and counting semantics.

### 1.2. Using counters and rate/increase

A common way to calculate the 5-minute error ratio at timestamp T:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Here:

1. `[5m]` selects samples in the 5-minute range preceding the evaluation timestamp.
2. `rate()` calculates the average per-second growth rate (**requests/second**) of each counter, handling resets.
3. `sum by(job)` sums across instances and statuses into a single job, dropping `instance`/`code`.
4. `/` divides two **instant vectors** sharing the `job` label, yielding a dimensionless ratio typically between 0 and 1.

You can use `increase(...[5m])` to estimate request increases over the interval; if both sides use the same range and counter type, dividing `increase()` sums generally yields the corresponding ratio. For continuously running operational dashboards, `rate()` and recording rules are usually convenient because the unit is requests/second.

**Do not** apply `rate()` after summing counters across multiple replicas via a subquery: one replica's reset can be masked by another replica. The right pattern is **rate each counter first, sum afterward**.

## 2. Three Similar-Looking Cases That Must Be Handled Differently

### 2.1. Decision table

Suppose we have computed **total request rate** `T` and **error request rate** `E`, grouped by `job`.

| Situation | `T` | `E` | Intended ratio | Operational meaning |
|---|---:|---:|---|---|
| Traffic and errors present | 100 req/s | 5 req/s | **5%** | Investigate error level |
| Traffic present, error counter exists and flat | 100 req/s | 0 req/s | **0%** | Evidence of zero errors per metric |
| Traffic present, **error series not yet created** | 100 req/s | *Absent* | May map to **0%** if metric contract guarantees completeness | Requires conditional fallback |
| Service genuinely has **no requests** | 0 req/s | 0 or absent | **Undefined** | Display "Idle/No traffic" rather than defaulting to 0% |
| Service lost all metrics | *Absent* | *Absent* | **No data** | Investigate scrape, discovery, instrumentation |
| Positive errors while total requests equal 0 | 0 req/s | >0 req/s | **Invalid** | Scope, label, data lag, or metric contract error |
| Very low traffic | 0.003 req/s | 0.003 req/s | Can be 100% on a few requests | Should not page on ratio alone |

In PromQL, "no vector element" (*absent*) is different from "an element with value 0." That distinction drives division behavior.

### 2.2. Why 0/0 is not 0

PromQL uses IEEE 754 floating-point arithmetic:

~~~text
0 / 0   => NaN
5 / 0   => +Inf
0 / 5   => 0
~~~

With:

~~~promql
(
  sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
)
/
(
  sum by (job) (rate(http_requests_total[5m]))
)
~~~

if both sides actually have a sample with value 0 for the same `job`, division produces **NaN**, not 0. If the numerator is absent while the denominator has value 0, division has no matching pair and returns an **empty vector**.

Do not rely on how Grafana renders `NaN` or `null` to conclude a service is healthy.

### 2.3. When there are no errors, 5xx series may be absent

Many instrumentation libraries **initialize a counter with a label set only when those labels are first observed**. If a service has never returned HTTP 500/503 since startup:

~~~promql
rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
~~~

can return an **empty vector**, even when:

~~~promql
sum by (job) (rate(http_requests_total{job="checkout-api"}[5m]))
~~~

returns 100 req/s.

Dividing two vectors only pairs **existing elements**; a missing numerator causes the job to **disappear from the result**. That is why we need a zero baseline **anchored to the observed denominator**, instead of blindly using `or vector(0)`.

### 2.4. An unchanged counter can still return rate 0

If counter `http_requests_total{code="500"}` **already exists**, has multiple samples in the window, and does not increase, `rate(...[5m])` returns **0**. The numerator is not absent, so dividing by a positive denominator directly yields 0%.

Conversely, if the series has not been created yet, was dropped by metric relabeling, has only one sample, or went stale, `rate()` can produce no output. **Not every absence means "zero errors."** You must know your metric contract and collection health.

## 3. Data Types and Evaluation Order

~~~mermaid
flowchart BT
    A["Counter http_requests_total<br/>by job, instance, code"] --> B["rate(...[5m]) per series"]
    B --> C["sum by(job) all requests"]
    B --> D["sum by(job) 5xx only"]
    C --> F["Build baseline 0 * total by job"]
    D --> G["errors OR on(job) baseline"]
    F --> G
    G --> H["Divide by total when total > 0"]
    C --> H
    H --> I["Error ratio by job"]
    C --> J["Check no-traffic and sample presence"]
    J --> K["Separate dashboard/alert states"]
~~~

Each step from counter through `rate()`, `sum by(job)`, and division produces an **instant vector** at timestamp T. Therefore, the query can use vector matching `on(job)` or default matching once both sides have been aggregated with `sum by(job)`.

Do not treat `sum by(job)(...)` as a scalar just because only one job exists; it is still an instant vector, and its label set controls whether division or `or` preserves elements.

## 4. Safe Numerator Fallback: Using 0 * Denominator and or on(job)

### 4.1. Idea: only create 0 for jobs with evidence of a request metric

Let:

~~~text
E = sum by(job)(rate(http_requests_total{code=~"5.."}[5m]))
T = sum by(job)(rate(http_requests_total[5m]))
~~~

`E` and `T` are **explanatory shorthand only**, not local variables you can write directly in standard PromQL.

To create a **default numerator of 0** for every `job` present in `T`:

~~~promql
0 * sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

If `T` is present with `{job="checkout-api"} 100`, the output is `{job="checkout-api"} 0`. If `T` is absent because all metrics are missing, that multiplication **does not invent a new series**. Thus, the zero is anchored to **jobs that have data from the total counter**, rather than creating an unlabeled floating zero.

Using the **set union** operator:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
  )
)
or on (job)
(
  0 * sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
)
~~~

With `or on(job)`:

1. A job with numerator `E`: **keeps value `E`**, whether E=0 or E>0.
2. A job without a numerator but with `T`: takes **value 0** from the fallback branch.
3. A job with neither `T` nor `E`: produces no element.

### 4.2. Why use on(job)?

Both branches ran `sum by(job)`, so outputs carry the `job` label. `or on(job)` explicitly states that "each job is an entity that needs a 0 value added when the numerator is missing."

If aggregating by `service,cluster`, keep **those exact labels** on both sides and match with:

~~~promql
or on (service, cluster)
~~~

Do not arbitrarily use empty `on()`: it gives all elements an empty match key, causing multiple jobs to collide as one entity; likewise, do not drop `cluster` on one branch and match across multiple clusters on the other.

### 4.3. Complete query when total requests > 0

~~~promql
(
  (
    sum by (job) (
      rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
    )
    or on (job)
    (
      0 * sum by (job) (
        rate(http_requests_total{job="checkout-api"}[5m])
      )
    )
  )
  /
  sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
)
and on (job)
(
  sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  ) > 0
)
~~~

**Results of this expression:**

- Requests present, errors present: returns the error ratio.
- Requests present, numerator not yet emitted: returns **0** if the metric contract allows treating this absence as 0 errors.
- Total counter present but flat: **returns no ratio** because the `T > 0` filter excludes the job.
- Total counter absent: **does not fabricate 0**; output is absent, prompting a missing-metrics alert.
- Instrumentation bug/scope mismatch: the formula cannot fix it; it can return nonsense values if E > T.

The filter `and on(job) (T>0)` works based on the **presence** of elements passing the condition on the right-hand side. It preserves the left-hand side's ratio value for jobs with positive traffic; it does not multiply by 1 or turn values into booleans.

This formula is semantically sound for dashboards when you want to **show error ratios only for jobs actively receiving requests in the window**. However, repeating `rate` multiple times can be expensive: in production, consider recording rules or breaking the formula into reusable intermediate expressions.

### 4.4. Hand-worked fallback table

Suppose at timestamp T we have:

| Job | `E` before fallback | `T` | `0*T` | `E or on(job) 0*T` | After dividing and filtering `T>0` |
|---|---:|---:|---:|---:|---|
| checkout-api | 3 | 100 | 0 | 3 | **3%** |
| billing-api | *Absent* | 50 | 0 | 0 | **0%** |
| batch-api | 0 | 20 | 0 | 0 | **0%** |
| quiet-api | 0 | 0 | 0 | 0 | *No ratio* |
| new-api | *Absent* | 0 | 0 | 0 | *No ratio* |
| lost-api | *Absent* | *Absent* | *Absent* | *Absent* | *No data* |

The table shows **hypothetical** intermediate vectors; it does not imply `sum by(job)(...)` can invent job labels if source series never existed.

**Important:** `billing-api` is only assigned 0% conditionally on **total requests being reliable and all errors belonging to instrumented codes**. If errors occur without the emitter recording a 5xx counter, that is a measurement bug and the fallback will hide those errors.

## 5. Why Common "Divide-by-Zero Tricks" Are Often Wrong

### 5.1. or vector(0) does not work per job automatically

A common expression:

~~~promql
sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
or vector(0)
~~~

`vector(0)` creates a **single unlabeled** instant vector element, not one 0 element **per job**. If the left-hand side already has `job="checkout-api"`, default `or` treats the unlabeled element as a separate series; the output can contain **an extra anonymous series**.

Another variant:

~~~promql
sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
or on (job) vector(0)
~~~

still fails to add zero for **each** missing job. `vector(0)` carries no `job` label from which to derive the job name, so it cannot turn into `{job="billing-api"}`.

Build the `0*T` baseline from **jobs that have a total counter**, not from a global zero scalar/vector.

### 5.2. clamp_min is not a no-traffic detector

For example:

~~~promql
E / clamp_min(T, 1)
~~~

`clamp_min(v, 1)` (on float samples) replaces any value below 1 with 1. Because T is in **requests/second**, a threshold of 1 means *1 request/second*, not "one request." For a service with 0.2 req/s and 0.02 errors/s, the true ratio is **10%**, yet the formula gives **2%**: it skews ratios even for services with **low but valid traffic**.

If the denominator really is 0, replacing 0 with 1 produces 0% when the numerator is 0; that is a **display convention chosen by the author**, not a measured error ratio. If the denominator is absent, `clamp_min` also **does not create a new series**.

Do not plug in a tiny `epsilon` and claim every division is "properly handled." An arbitrary epsilon can distort ratios, especially at low rates or when the denominator is broken.

### 5.3. bool does not generate missing elements

~~~promql
T > bool 0
~~~

Given an evaluated `T`, `> bool 0` returns 1 for jobs with positive traffic and 0 for jobs with a zero traffic element. **It does not generate elements for absent jobs**.

Using a 0/1 `bool` result directly as an **alert rule** can fire alerts even on value 0 because Prometheus alerting triggers on the **presence of vector elements**, not solely non-zero values. In alerts, use filters like `T > 0` along with `and`/`unless` as intended.

### 5.4. Be careful with adding 1 to the denominator

~~~promql
E / (T + 1)
~~~

This formula **is not an error ratio**. It mixes a constant of mismatched units into a req/s rate, depressing every job's ratio—especially at low traffic. Even though it avoids divide-by-zero arithmetically, the metric no longer satisfies its definition.

If you want Bayesian smoothing/shrinkage, state the formula, units, and purpose explicitly, use **observed request counts in the window** with an appropriate statistical model, and do not label a smoothed rate as the raw SLI.

## 6. Separating Error Ratio from Traffic State on Dashboards

A trustworthy dashboard should present **at least two parallel signals**:

1. **Error ratio when denominator > 0.**
2. **Traffic and telemetry completeness**, explaining why a ratio might be empty.

Traffic query by job:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Query selecting jobs **whose total counter exists but is not increasing**:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
) == 0
~~~

The result of `==0` is an instant vector containing jobs with **value 0**, excluding absent jobs. When a job does not appear in the traffic query either, investigate scrape/presence rather than assuming "idle".

Query checking whether the request metric had any sample in 10 minutes:

~~~promql
present_over_time(http_requests_total{job="checkout-api"}[10m])
~~~

`present_over_time` returns 1 for **each series present** in the window, regardless of whether the counter increased. It emits nothing for completely absent series. To check whether **an entire job** has had no request metric for 10 minutes:

~~~promql
absent_over_time(http_requests_total{job="checkout-api"}[10m])
~~~

This indicates **metric absence**, not proof that the service received no requests. If the exporter stopped or dropped out of discovery, this can also trigger.

Check the scrape path:

~~~promql
up{job="checkout-api"}
~~~

- `up=1`: Prometheus scraped successfully; **does not guarantee** `http_requests_total` is present or instrumented correctly.
- `up=0`: scrape failed for a known target.
- No `up`: target vanished from discovery, selector is wrong, or series went stale; do not assume `up=0`.

Place these signals beside the error ratio panel to express **Active / Idle / Missing telemetry** states clearly.

## 7. If a Dashboard Must Display 0% for Idle Services

Some teams want the error ratio panel to always draw a 0% line when a service is **idle while its total metric is still observed**. This is a **display convention**, not the mathematical value of 0/0. It can be acceptable on a dashboard if another panel clearly indicates **No traffic** and separate alerts monitor missing telemetry.

To avoid repeating long expressions, suppose two recording metrics already exist:

~~~text
job:http_requests:rate5m{job="checkout-api"} 0
job:http_errors:rate5m{job="checkout-api"} 0
~~~

That is, `job:http_requests:rate5m` is the total request rate by job and `job:http_errors:rate5m` is the 5xx rate by job. How to build these two recording rules is shown later.

### 7.1. Returning a ratio only when the service has traffic

~~~promql
(
  (
    (
      job:http_errors:rate5m
      or on (job)
      (0 * job:http_requests:rate5m)
    )
    /
    job:http_requests:rate5m
  )
)
and on (job)
(job:http_requests:rate5m > 0)
~~~

A job with `total_rate = 0` or absent produces no output error ratio. This version **preserves mathematical semantics** and is the right default for SLIs.

### 7.2. Returning 0 for measured idle, without returning 0 for lost telemetry

If the goal is **purely to plot 0%** when the total counter exists and is not increasing:

~~~promql
(
  (
    (
      job:http_errors:rate5m
      or on (job)
      (0 * job:http_requests:rate5m)
    )
    /
    job:http_requests:rate5m
  )
  and on (job)
  (job:http_requests:rate5m > 0)
)
or on (job)
(
  0 * (job:http_requests:rate5m == 0)
)
~~~

Reading each layer:

1. When `total_rate > 0`, the left side outputs the error ratio with numerator fallback.
2. When `total_rate = 0`, `== 0` selects the genuine zero element; `0 *` creates a zero **carrying the total counter's `job` label**, and `or on(job)` puts it on the dashboard.
3. When `total_rate` is **absent**, both sides are absent, so the query invents no fake job.
4. If the numerator has positive errors while `total_rate=0` due to inconsistent metrics, the idle branch could still plot 0; therefore, keep a separate **data-quality anomaly** query rather than treating this formula as proof of valid data.

Document this chart convention: **"0% during idle is a display placeholder, not a measured division."** Keep a traffic panel alongside it and never rely on this 0% alone to claim the SLO is healthy.

### 7.3. Three states to communicate to operators

| Dashboard state | Testable condition | Appropriate display |
|---|---|---|
| **Active** | Total counter has data and rate > 0 | Error ratio alongside requests/s |
| **Idle** | Total counter has data and rate = 0 | "No traffic" label; optional 0 ratio chart by convention |
| **Missing telemetry** | Total counter absent or `up` missing/failing | "No data" or warning; **never** auto-fill 0 |

A service with no traffic **can be completely normal** (an off-hours batch endpoint, a standby system). Conversely, if a service expecting 100 req/s suddenly drops to 0, it could be an outage or routing failure. Thus, the Idle state must be judged against **expected traffic**, not just the error ratio.

## 8. Low Traffic: A High Ratio Is Not Always a Widespread Outage

When a window has few requests, the error ratio swings wildly.

| Requests in window | Errors | Error ratio | Practical meaning |
|---:|---:|---:|---|
| 1 | 1 | 100% | One failed request; not enough samples to judge service-wide health |
| 2 | 1 | 50% | One failure out of two requests |
| 20 | 1 | 5% | Depends on user impact and SLO |
| 500 | 5 | 1% | Less volatile ratio than a few requests |
| 10,000 | 100 | 1% | Larger sample size; evaluate SLO/impact |
| 0 | 0 | *Undefined* | Should not be called mathematically 0% errors |

### 8.1. Minimum traffic threshold

For an error ratio alert on a typical API, you might require **at least 100 requests in 10 minutes** before using the ratio as a paging signal. This is only an **illustrative threshold**; no single number fits every service.

Counting request increase over 10 minutes:

~~~promql
sum by (job) (
  increase(http_requests_total{job="checkout-api"}[10m])
)
~~~

For counters, `increase()` handles resets and extrapolates at window boundaries, so it can return decimals even though real event counts are integers. Use it as a traffic **estimate** in the window, not an exact accounting ledger.

Volume filter:

~~~promql
sum by (job) (
  increase(http_requests_total{job="checkout-api"}[10m])
) >= 100
~~~

Do not use `count_over_time(http_requests_total[10m]) >= 100` to set a **100-request** threshold: `count_over_time` counts **scrape samples**, not requests.

### 8.2. Error ratio with aligned window and count guard

~~~promql
(
  (
    (
      sum by (job) (
        rate(http_requests_total{job="checkout-api",code=~"5.."}[10m])
      )
      or on (job)
      (
        0 * sum by (job) (
          rate(http_requests_total{job="checkout-api"}[10m])
        )
      )
    )
    /
    sum by (job) (
      rate(http_requests_total{job="checkout-api"}[10m])
    )
  ) > 0.05
)
and on (job)
(
  sum by (job) (
    increase(http_requests_total{job="checkout-api"}[10m])
  ) >= 100
)
~~~

This query **selects jobs with a 5xx ratio above 5% and at least ~100 requests over 10 minutes**. Without enough traffic, the element is filtered out and the alert will not fire even if one user was impacted. Suppressing alerts must match API criticality: a low-volume payment API where every request matters may need alerts on **absolute error count**, business failures, blackbox probes, or manual checks.

### 8.3. Do not mix job-level ratios with instance-level volume

If the ratio is computed by `job` while the volume guard uses `increase(...[10m]) >= 100` per `instance` without matching labels, `and` may fail to match. Aggregate both to the **same label set**:

~~~promql
sum by (job) (increase(http_requests_total[10m]))
~~~

If grouping by `job,route`, numerator, denominator, and volume guard must all keep `job,route` so entities are not swapped.

### 8.4. Ratio of sums differs from average of per-replica ratios

Suppose:

| Replica | Requests | Errors | Individual ratio |
|---|---:|---:|---:|
| a | 1 | 1 | 100% |
| b | 999 | 9 | ~0.90% |

The true service-wide request-weighted ratio:

\[
\frac{1+9}{1+999}=\frac{10}{1000}=1\%.
\]

Whereas averaging the two per-instance ratios:

\[
\frac{100\%+0.9009\%}{2}\approx50.45\%
\]

is **wrong** for the whole service because the two replicas handle vastly different request volumes. Always sum error counts/rates and sum request counts/rates, then **divide the two sums**, rather than using `avg by(job)(errors_per_instance / total_per_instance)`.

### 8.5. Adding an absolute error count condition

For critical low-traffic APIs, a separate rule:

~~~promql
sum by (job) (
  increase(http_requests_total{job="checkout-api",code=~"5.."}[10m])
) >= 5
~~~

detects a **meaningful number of errors** independent of ratio. "5 errors" is only an example and may still be unsuitable for critical transactions. Alerts driven by **user impact, SLOs, and error budgets** are the deciding criteria.

## 9. Multi-Layer Alerting Design

A good error ratio query alone cannot detect every kind of outage. When requests never reach the service, the application may show **0 requests and 0 errors**, while users face failures at ingress, DNS, network, or load balancer layers.

Distinguish:

1. **Observed request errors:** 5xx / total requests, when traffic exists.
2. **Scrape/collection failures:** `up==0`, missing metrics, missing target inventory.
3. **Unexpected zero traffic:** traffic below expectations during hours it should be active.
4. **External availability:** Blackbox Exporter `probe_success`, ingress 5xx ratio, or client-side SLIs.
5. **Business errors** masked by HTTP 200: require domain-level success/failure metrics.

Designing alerts across these layers aligns with alerting on **symptoms users actually experience**, rather than internal states with no user impact.

### 9.1. Alerting on scrape failures and absent telemetry

Target discovered but scraping failed:

~~~promql
up{job="checkout-api"} == 0
~~~

Entire job lost its **request counter** for 10 minutes:

~~~promql
absent_over_time(http_requests_total{job="checkout-api"}[10m])
~~~

Entire job lost all targets:

~~~promql
absent(up{job="checkout-api"})
~~~

Note that `absent(up{job="checkout-api"})` only detects **zero matching elements** for the job. If one of three replicas disappears while the other two have `up`, this query misses the vanished replica. Fleet-level checks require an **expected target count/inventory** from an independent source.

### 9.2. Alerting on "no traffic" only when traffic is expected

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
) == 0
~~~

This query only means the total counter was observed and did not increase in the window; **it is not necessarily an outage**. Make it a critical alert only with context—such as a service always receiving requests during business hours, a batch job expected every 10 minutes, or external probes also failing.

If you maintain a **user-defined inventory metric**:

~~~text
service_traffic_expected{job="checkout-api"} 1
~~~

you can join the condition with the expectation source:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  ) == 0
)
and on (job)
(
  service_traffic_expected{job="checkout-api"} == 1
)
~~~

`service_traffic_expected` is merely an **example metric that must come from real operational tooling**; Prometheus does not generate it automatically. This differs from inferring expected traffic from the very counter that is losing data.

### 9.3. When is a 0 error ratio still not "healthy"?

- The application stopped receiving traffic due to broken ingress routing.
- Only one replica receives no requests while others behave normally.
- 5xx metrics were dropped by relabeling while total counters remain.
- Client timeouts are never recorded in server response counters.
- A batch queue has no new jobs even though scheduled runs should be arriving.
- The SLO depends on external data while an exporter/controller serves a stale cache.

Thus **0% is only the ratio among requests recorded by the metric**, not a blanket claim of full service availability.

## 10. Recording Rules to Separate Numerator, Denominator, and Ratio

The expressions in sections 4 and 8 repeat `rate(http_requests_total[...])` several times. In a production Prometheus, you can precompute core quantities with recording rules and build dashboards and alerts from those standardized series.

### 10.1. Example recording rule group

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(
              http_requests_total{job="checkout-api"}[5m]
            )
          )

      - record: job:http_errors:rate5m
        expr: |
          sum by (job) (
            rate(
              http_requests_total{
                job="checkout-api",
                code=~"5.."
              }[5m]
            )
          )

      - record: job:http_errors:ratio5m
        expr: |
          (
            (
              job:http_errors:rate5m
              or on (job)
              (0 * job:http_requests:rate5m)
            )
            /
            job:http_requests:rate5m
          )
          and on (job)
          (job:http_requests:rate5m > 0)
~~~

Outputs:

- `job:http_requests:rate5m`: total requests/second by job; can be **0** or **absent**.
- `job:http_errors:rate5m`: HTTP 5xx/second by job; can be **absent** when no error series exist.
- `job:http_errors:ratio5m`: error ratio for jobs with **positive `total_rate`**, using 0 fallback for absent numerators while emitting nothing for zero-traffic jobs.

Colon-separated names are **user-defined recording metric names**, not built-in Prometheus metrics. The `level:metric:operations` convention in this example separates raw metrics from aggregated series.

Recording rules evaluate on the **group interval**; results written to TSDB carry rule-cycle timestamps. When using `query_range`/Grafana, remember these are **precomputed values**, unlike querying raw counters directly at every graph timestamp T.

### 10.2. Panel queries using recording rules

Error ratio:

~~~promql
job:http_errors:ratio5m{job="checkout-api"}
~~~

Traffic (req/s):

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

5xx error rate, possibly absent when no series exist:

~~~promql
job:http_errors:rate5m{job="checkout-api"}
~~~

Total counter present but 0 req/s:

~~~promql
job:http_requests:rate5m{job="checkout-api"} == 0
~~~

No samples of the **recorded request rate** over 10 minutes:

~~~promql
absent_over_time(job:http_requests:rate5m{job="checkout-api"}[10m])
~~~

The last query detects the absence of the **recorded metric**; causes may be a lost source, rule evaluation failure, disabled rule group, or changed rule name/labels. Do not assume it solely means the app has no traffic.

### 10.3. Do not duplicate recording rules across many jobs blindly

The examples above filter `job="checkout-api"` to fit a hands-on exercise. Across multiple APIs sharing the same instrumentation contract, you can broaden the selector, provided you guard against:

- Different metrics sharing the same `job`/`instance`.
- The same series scraped via two federation/remote-write paths.
- Dropping `cluster` or `tenant` in `sum by(job)`, unintentionally merging environments.
- Inconsistent status labels, e.g., one service using `code="500"` while another uses `status="500"`.
- Differences in `route`/`method` causing a job-wide alert to hide failures on a low-traffic but high-impact endpoint.

If queries span multiple clusters, preserve `cluster,job` on both numerator and denominator:

~~~promql
sum by (cluster, job) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
~~~

Then apply `or on(cluster,job) (0 * total_rate)` with the same labels. This simplified snippet omits the fallback to illustrate that **the grouping label sets must match**.

## 11. Alerting Rule Patterns Guarding Against Low Traffic and Missing Data

### 11.1. Error ratio >5% alert with minimum traffic

Assuming the recording rules from section 10 are loaded and evaluated in a steady-traffic environment:

~~~yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          (job:http_errors:ratio5m{job="checkout-api"} > 0.05)
          and on (job)
          (
            sum by (job) (
              increase(
                http_requests_total{job="checkout-api"}[10m]
              )
            ) >= 100
          )
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "5xx error ratio of {{ $labels.job }} exceeded 5%"
          description: "Check error ratio, request volume, ingestion, and upstream."

      - alert: CheckoutManyErrors
        expr: |
          sum by (job) (
            increase(
              http_requests_total{
                job="checkout-api",
                code=~"5.."
              }[10m]
            )
          ) >= 5
        for: 1m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "{{ $labels.job }} had at least ~5 5xx errors in 10 minutes"

      - alert: CheckoutScrapeFailed
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape failed at {{ $labels.instance }}"

      - alert: CheckoutRequestMetricsAbsent
        expr: absent_over_time(http_requests_total{job="checkout-api"}[10m])
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "No http_requests_total samples for entire checkout-api job"
~~~

**Thresholds are illustrative only.** The 5% ratio, 100-request minimum, 5 errors/10m, and `for` durations must be tuned to SLO targets, traffic patterns, false-alert cost, and real error impact.

Notes on alert logic:

- `> 0.05` **filters** jobs exceeding the threshold; it does not turn healthy jobs into 0 elements.
- `and on(job)` retains jobs with **sufficient requests** per the 10-minute count condition.
- `for: 5m` requires the condition to stay true across rule evaluation cycles; it **does not** turn the rate window into 10 minutes.
- `CheckoutManyErrors` catches absolute error volume, though when no error series exists yet it emits nothing—which is right for error count if instrumentation is complete.
- `CheckoutScrapeFailed` reflects failures at the **scrape layer**, not proof the app is returning 5xx.
- `CheckoutRequestMetricsAbsent` catches absence **for the entire job** over 10 minutes, not a single replica losing metrics while others remain.

A single ratio alert cannot simultaneously catch 5xx spikes, lost telemetry, and zero-traffic services.

### 11.2. Services with zero traffic that must still meet an SLO

If traffic genuinely stops arriving, there may be **no requests at all** to generate 5xx; an error ratio cannot detect reachability loss on its own.

For continuously available services, consider adding **Blackbox Exporter** or ingress/client metrics:

~~~promql
probe_success{job="checkout-blackbox"} == 0
~~~

`probe_success=0` indicates the probe against the target endpoint failed under the configured probe module. This differs from `up=0` on the Blackbox job, which means Prometheus **could not retrieve the probe result** from the exporter. When routing/ingress blocks all user requests, external probes or gateway SLIs detect it before application request counters do.

### 11.3. Minimum count guards can miss rare critical errors

Certain operations (payments, privileged logins, safety control commands) have very low traffic yet **even a single failure is critical**. In those cases:

- Alert on **business failure events** or an appropriate absolute error count.
- Track **deadline/success of the last scheduled transaction**.
- Use synthetic checks with appropriate access controls and safety.
- Do not simply raise the traffic guard to silence noise; that can suppress real pages.
- Keep error ratio on dashboards as an **observational ratio**, not the final decision gate.

## 12. Telemetry Quality: Conditions for a Valid Zero Fallback

Zero fallback is valid only if the total counter and error markers reflect the exact same request set. The following conditions can cause it to mask incidents.

### 12.1. Error label missing or renamed

For instance, a service switches from `code="500"` to `status_code="500"` while the query still filters `code=~"5.."`. The numerator becomes **absent**, the fallback injects 0 while the denominator climbs, and the dashboard **falsely shows 0%**.

Safeguards:

- Use instrumentation tests in CI to verify metric names and labels.
- Inspect raw series during version rollouts.
- Establish a metric contract for `code`/`status` and semantic meaning.
- When changing exporters/SDKs, run old and new queries in parallel and verify before retiring old selectors.

### 12.2. Some statuses dropped by metric_relabel_configs

If Prometheus drops `code="500"` series in `metric_relabel_configs` or an upstream pipeline, `http_requests_total` still exists with 2xx and 4xx codes. Now **the denominator is also reduced** while the numerator is gone; the dataset no longer reflects all requests.

Never use fallback logic to patch data dropped prior to ingestion. Ensure the scrape/relabeling layer keeps the metrics needed for both numerator and denominator.

### 12.3. One instance missing metrics

Suppose instances `a` and `b` share `job="checkout-api"`. Instance `a` exposes full HTTP counters; instance `b` exposes only process metrics or stops emitting request counters. `sum by(job)` from `a` still produces numbers and makes the job look healthy, yet `b`'s requests vanished from the denominator.

Check **expected instances** and **per-instance metric presence**, for example:

~~~promql
up{job="checkout-api"} == 1
~~~

and:

~~~promql
up{job="checkout-api"}
unless on (job, instance)
count by (job, instance) (
  http_requests_total{job="checkout-api"}
)
~~~

The second expression returns targets known via `up` that lack an instant sample of the request counter with the same `job,instance`. It does not distinguish a replica with zero requests and uninitialized counters from broken instrumentation; the robust fix is to **zero-initialize counters for finite label sets at startup**, if the client library supports it and the metric contract requires it.

### 12.4. Overlapping "total" slice in request counts

Example:

~~~text
http_requests_total{code="200"} 100
http_requests_total{code="500"} 5
http_requests_total{code="total"} 105
~~~

If `code="total"` already sums 200 and 500, `sum(http_requests_total)` counts **210**, making the error ratio 5/210—half the true 5/105.

Do not use the same metric/label dimension for non-overlapping slices **and** an overlapping `total` slice. If the metric producer cannot be changed, filter out the duplicate total and document the metric contract.

### 12.5. Counter resets, sparse scrapes, and overly short windows

`rate(counter[5m])` needs enough samples per series to estimate a rate. If scraping runs every 1 minute and a target just started or scrapes were missed, a series may have only one sample in the window and `rate()` **produces no result**.

Diagnostic query:

~~~promql
count_over_time(http_requests_total{job="checkout-api"}[5m])
~~~

This returns sample counts **per series**, not request counts. If multiple series have fewer than two samples, widen the range appropriately for your traffic/SLO or fix the missed scrapes.

Do not compute `rate()` on a raw counter already summed via `sum()` across replicas; per-replica resets can be hidden and distort error ratios.

## 13. Debugging Practice: An Error Ratio Returning NaN or Empty

Suppose the Grafana panel for `checkout-api` shows no error ratio. Do not immediately add `or vector(0)`. Trace each subexpression at **the exact same timestamp T**.

### 13.1. Step A — Confirm Prometheus is scraping the targets

~~~promql
up{job="checkout-api"}
~~~

- If elements have `up=0`: check target errors, timeouts, TLS, payload, and metric limits.
- If no `up` elements exist: check service discovery, target relabeling, the Prometheus server, and query time.
- If `up=1`: conclude only that **scraping succeeded**, not that application counters are accurate or complete.

### 13.2. Step B — Inspect raw counters and code labels

~~~promql
http_requests_total{job="checkout-api"}
~~~

Check:

- Which labels exist: `code`, `status`, `status_code`, `route`, `instance`?
- Do 5xx series appear when real errors happen?
- Is there a `code="total"` series overlapping status slices?
- Are multiple clusters/tenants sharing `job` being merged?
- Does the counter increase monotonically except on resets, or did an exporter emit a gauge named `_total`?

To see observed status codes in rates:

~~~promql
sum by (job, code) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

If output only shows `code="200"` and `"404"`, do not rush to conclude "no 5xx"; verify the instrumentation contract, error-producing routes, gateway, and independent error logs.

### 13.3. Step C — Check sample sufficiency before computing rate

~~~promql
count_over_time(http_requests_total{job="checkout-api"}[5m])
~~~

`count_over_time` counts **samples per series in the window**, not HTTP requests. `rate()` generally needs at least two samples in the range. A series newly created after its first request may lack points; a job scraped every minute with range `[1m]` also risks missing points under Prometheus 3.x window boundary rules.

To check for counter resets:

~~~promql
resets(http_requests_total{job="checkout-api"}[30m])
~~~

Do not handle resets by summing raw `http_requests_total` and calling `rate()` on the sum.

### 13.4. Step D — Inspect numerator and denominator with matching labels

Numerator:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
~~~

Denominator:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Tabulate the values:

| `job` | Error rate | Total rate | Does `job` match? |
|---|---:|---:|---|
| checkout-api | *Absent* | 20 | Not yet; check fallback |
| checkout-api | 0 | 20 | Yes; ratio=0 |
| checkout-api | 1 | 0 | Yes, but inconsistent data |
| checkout-api | 0 | 0 | Yes, but ratio undefined |
| checkout-api | *Absent* | *Absent* | No data to divide |

If both sides have series but differ in label sets because one side kept `instance`/`code`, vector division returns empty due to no match. Use the same `sum by(job)` or `sum by(cluster,job)`; do not blindly add `group_left`.

### 13.5. Step E — Inspect the baseline and pre-filter result

Baseline:

~~~promql
0 * sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Numerator after fallback:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
)
or on (job)
(
  0 * sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
)
~~~

If the baseline has an element while the numerator does not, verify whether absence is valid under the metric contract. If the baseline is also empty, it cannot "rescue" the ratio: fix the missing total requests or insufficient samples.

### 13.6. Step F — Find zero denominators and impossible ratios

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
) == 0
~~~

This identifies cases with **total rate samples present, yet total is not increasing**.

To verify consistency \(E\le T\) after fallback:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
  )
  or on (job)
  (
    0 * sum by (job) (
      rate(http_requests_total{job="checkout-api"}[5m])
    )
  )
)
>
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

This query selects jobs where `error_rate > total_rate` at T. It can expose scope/counter bugs, extrapolation/reset artifacts, or label mismatches; investigate rather than quietly applying `clamp_max(ratio, 1)` to hide anomalies.

### 13.7. Step G — Reproduce results at timestamp T via HTTP API

For example, with Prometheus listening locally at `127.0.0.1:9090`:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total{job="checkout-api"}[5m]))' \
  --data-urlencode 'time=2026-12-06T02:00:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

The timestamp here is illustrative. To compare numerator and denominator, pass **the exact same `time`** parameter; opening two Grafana panels minutes apart can show different numbers simply from sliding windows rather than a logic bug.

In the JSON response, inspect `data.result` (labels and values) and `warnings`/`infos` if present. An API query returning `status=success` with `result=[]` **does not mean error ratio equals 0**.

## 14. Variants by Breakdown Dimension and Metric Type

### 14.1. Error ratio by route

If each request has a normalized `route` label (e.g., `/orders/{id}` instead of real IDs), keep `job,route`:

~~~promql
(
  (
    sum by (job, route) (
      rate(http_requests_total{code=~"5.."}[5m])
    )
    or on (job, route)
    (
      0 * sum by (job, route) (
        rate(http_requests_total[5m])
      )
    )
  )
  /
  sum by (job, route) (
    rate(http_requests_total[5m])
  )
)
and on (job, route)
(
  sum by (job, route) (
    rate(http_requests_total[5m])
  ) > 0
)
~~~

Grouping by `route` catches a broken endpoint even when overall job traffic is large and the service-wide error ratio looks small. However, `route` **must never hold paths with user IDs or order IDs**; use cardinality-bounded route patterns.

### 14.2. Error ratio by cluster or tenant

In a multi-cluster setup, do not group solely by `job` when two clusters share the same job name:

~~~promql
sum by (cluster, job) (
  rate(http_requests_total{code=~"5.."}[5m])
)
~~~

and

~~~promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
~~~

Then apply fallback via `or on(cluster,job) (0 * total_rate)`, divide, and filter traffic using the **same label set**. If `cluster` exists on only one source, standardize labels or enrich via an info metric **before aggregating by cluster** so systems are not mispaired.

### 14.3. Separate errors_total and requests_total metrics

Some applications expose:

~~~text
app_request_errors_total{job="checkout-api"} 100
app_requests_total{job="checkout-api"} 10000
~~~

You can still compute a ratio from two separate counters if:

- Errors are a **subset** of requests.
- Both metrics share the same request definition, retry handling, and window.
- Both share matching labels at the aggregation level.
- Neither side drops requests due to sampling or collector failures.
- Absent error data is treated as 0 only under a verified **initialization and collection contract**.

The formula is analogous:

~~~promql
(
  sum by (job) (rate(app_request_errors_total[5m]))
  or on (job)
  (
    0 * sum by (job) (rate(app_requests_total[5m]))
  )
)
/
sum by (job) (rate(app_requests_total[5m]))
~~~

This is the **numerator/denominator skeleton**; still add `total_rate > 0` if you only want a ratio when requests are present.

### 14.4. Classic histogram count as a counter

If latency is instrumented with a **classic histogram** carrying a `code` label and every HTTP request records exactly one observation, `http_request_duration_seconds_count` is an observation counter. You can compute the error ratio from `_count`:

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_count{code=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Apply the same fallback and `total > 0` guard. Use this only if **every request in SLI scope is observed**; a histogram measuring only a subset of requests will distort the ratio.

With **native histograms**, the observation count lives inside the histogram sample. You can use `histogram_count(rate(http_request_duration_seconds[5m]))` to obtain observations/second before aggregating/dividing, provided `code` splits the histograms and your backend supports native histogram samples.

### 14.5. Do not use averages or summary quantiles as denominators

A gauge `request_latency_seconds` or a summary's p95 is not a request count. Do not divide `errors_total` by `request_latency_seconds_sum` unless the metric contract defines something completely different with proven units.

Always verify **units of numerator and denominator**. For an error ratio, both sides must share units of **requests/s** or **request increase over the same window**, making the result dimensionless.

## 15. Testing with Synthetic Data Before Deployment

A formula may "look right on the dashboard under traffic" yet break when no 5xx series exist, when counters freshly initialize, when resets happen, or when a job disappears completely. Test **each input state**.

### 15.1. Required test cases table

| ID | Data in window | Result of ratio with `total > 0` filter | Meaning |
|---|---|---|---|
| T1 | Total=200 req, errors=10 | **5%** | Normal error ratio |
| T2 | Total=200 req, error series present and flat | **0%** | No errors measured |
| T3 | Total=200 req, error series not yet created | **Conditional 0%** | Fallback from total; relies on metric contract |
| T4 | Total counter present and flat; errors=0 | **Absent** | No traffic; ratio undefined |
| T5 | Total counter present and flat; errors absent | **Absent** | No traffic; ratio undefined |
| T6 | Total counter absent; errors absent | **Absent** | Missing telemetry; do not invent 0% |
| T7 | Total present with only one sample in range | **Absent** | Not enough points for `rate()` |
| T8 | Total=100, errors=120 | **>100% / anomalous** | Wrong scope, reset, duplicate metrics, or skewed data |
| T9 | Total=2, errors=1 | **50%**, though low-traffic alert may suppress | Distinguish ratio from confidence |
| T10 | Two replicas with very different counts/traffic | **Total errors / total requests** | Never average two replica ratios |
| T11 | One replica removed from discovery | Other replica's ratio may remain | Need inventory alert; ratio alone is insufficient |
| T12 | Label `code` renamed to `status_code` | Numerator absent and may falsely fall back to 0 | Test contract/instrumentation |
| T13 | Counter reset on one replica | Per-series `rate` handles reset | Do not sum raw before rate |
| T14 | Endpoint 5xx while app counter misses ingress errors | App ratio may read 0% | Need external SLI/probe |

An **Absent** outcome in T4/T5/T6/T7 looks identical on the surface but has **different root causes**. Dashboards and alerts need separate signals to distinguish them.

### 15.2. Unit testing with promtool: numerator series absent

Prometheus supports unit-testing PromQL and rules via `promtool test rules`. The **illustrative-only** test file below creates a steadily increasing 200 counter with **no HTTP 5xx series**. The expected error ratio is **0** at T=10 minutes because the total rate is positive.

~~~yaml
# Example content of error-ratio.test.yml
rule_files: []
evaluation_interval: 1m

tests:
  - name: total-positive-error-series-absent
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="checkout-api",instance="a:8080",code="200"}'
        values: '100+10x10'

    promql_expr_test:
      - expr: |
          (
            (
              sum by (job) (
                rate(http_requests_total{job="checkout-api",code=~"5.."}[5m])
              )
              or on (job)
              (
                0 * sum by (job) (
                  rate(http_requests_total{job="checkout-api"}[5m])
                )
              )
            )
            /
            sum by (job) (
              rate(http_requests_total{job="checkout-api"}[5m])
            )
          )
          and on (job)
          (
            sum by (job) (
              rate(http_requests_total{job="checkout-api"}[5m])
            ) > 0
          )
        eval_time: 10m
        exp_samples:
          - labels: '{job="checkout-api"}'
            value: 0
~~~

Here `100+10x10` means samples start at 100 and increase by 10 every minute for 10 subsequent steps, giving enough samples for `rate()`. With no 5xx series, the numerator is absent; baseline `0 * total_rate` supplies a zero labeled with `job`, and dividing by positive `total_rate` returns 0.

Command to run tests in a **permitted lab environment**:

~~~bash
promtool test rules error-ratio.test.yml
~~~

This is a **sample test provided for practice**, not a claim that it has been executed in this repo or workspace. `promtool` should match your target Prometheus version. If a real test file includes `rule_files`, point paths to the created rule files.

### 15.3. Testing idle and no-data

Two additional scenarios belong in the suite:

**Idle with total counter:** Provide an input series of repeated identical values, e.g., `100x10` on `code="200"`. At T=10m, `rate(total[5m])=0`. The ratio query with `total > 0` must return an **empty vector**. If using the idle-zero display formula from section 7, it may return 0 but must be labeled "Idle".

**No telemetry:** Provide no `http_requests_total` series at all. Numerator, denominator, and baseline are all absent. The ratio query **must not** return `{job="checkout-api"} 0`. An alert `absent_over_time(http_requests_total{job="checkout-api"}[10m])` can detect the absence once the duration elapses.

Without separating tests T4 and T6, a query that "fills No data with zero" can easily slip through review.

### 15.4. Testing counter resets and multiple instances

Create two input series with the same `job` and different `instance` labels. Have one increase steadily and the other increase then reset to 0. Verify `rate()` is computed per instance **before** `sum by(job)`, ensuring no false spike from summing raw counters before reset detection.

For low traffic, test 1 error out of 2 requests and 10 errors out of 1,000 requests; confirm the ratio yields **50%** and **1%** respectively, while an alert with a minimum count guard filters the tiny sample.

### 15.5. Testing the metric contract on SDK upgrades or label changes

When rolling out new instrumentation:

1. Run raw queries to verify the `code` status label still exists.
2. Send one successful test request and one failing request in staging.
3. Verify both the error counter and total counter increment by 1 (or per actual scope).
4. Verify errors are not double-counted under `status=total` or `result` labels.
5. Compare request counts at the proxy/ingress against the application and permitted logs/traces.
6. Test a freshly started server receiving zero requests to see if metrics are **zero-initialized**.
7. Only then rely on **numerator absence** meaning 0 errors.

## 16. Grafana Dashboard: Showing Ratio, Traffic, and Data Quality Clearly

A clean dashboard layout:

| Panel | PromQL | Meaning |
|---|---|---|
| Error ratio (when active) | `job:http_errors:ratio5m` | Error ratio, unit Percent (0–1) |
| Total traffic | `job:http_requests:rate5m` | Requests/second |
| Error traffic | `job:http_errors:rate5m` | HTTP 5xx/second; may be absent |
| Idle jobs | `job:http_requests:rate5m == 0` | Counter present but flat |
| Scrape health | `up{job="checkout-api"}` | 0/1 per target |
| Missing total metric | `absent_over_time(http_requests_total{job="checkout-api"}[10m])` | Entire job has no samples in window |
| Low traffic volume | `sum by(job)(increase(http_requests_total{job="checkout-api"}[10m]))` | Estimated requests in 10 minutes |
| Per-status traffic | `sum by(job,code)(rate(http_requests_total{job="checkout-api"}[5m]))` | Verify numerator/denominator |
| Data-quality anomaly | `sum by(job)(rate(http_requests_total{code=~"5.."}[5m])) > sum by(job)(rate(http_requests_total[5m]))` | Errors exceed total; investigate |

### 16.1. Choosing proper units and null handling

If an expression returns `0.05`, set the Grafana unit to **Percent (0–1)** to render 5%; if the query already multiplies by 100, choose the corresponding 0–100 percent unit so it is not multiplied again.

Do not set "null as zero" globally on every panel:

- For **no-traffic ratios**: you may choose to display 0 via an explicit formula, provided the convention is documented.
- For **missing telemetry**: keep null/no-data or surface an alert state—**never blanket with zero**.
- For `NaN`/`+Inf`: inspect denominators, ratios, and labels rather than cosmetics.

### 16.2. Step and rate window considerations

Grafana queries Prometheus across multiple `T` timestamps via `query_range`. If scraping runs every 30s and `rate(...[1m])` loses a sample after failed scrapes, graphs can show gaps. `[5m]` or `[10m]` is smoother at the cost of slower detection of brief spikes.

Alongside alerts, display `count_over_time(http_requests_total[5m])` and `up` when investigating gaps. Do not mistake the number of points plotted by Grafana for the number of Prometheus scrapes.

### 16.3. Service-wide ratio cannot replace per-endpoint analysis

A critical API route could fail 100% of the time yet receive only 1% of traffic, keeping the job-wide ratio under 1%. If SLOs break down by route, operation, or caller class, build additional panels **by stable label groups** and keep identical group labels in numerator and denominator.

Avoid putting IDs or emails into path labels for extra granularity, because cardinality costs can destabilize your observability stack.

## 17. Quick Troubleshooting Matrix

| Symptom | Common cause | Check and remediation |
|---|---|---|
| Error ratio dashboard empty despite requests | Error series not emitted yet; no matching pair | Inspect numerator and denominator separately; use `or on(job)(0*total)` if contract permits |
| Error ratio is `NaN` | Both numerator and denominator have 0 elements | Filter `total_rate > 0`, distinguish Idle state |
| Error ratio is `+Inf` | Denominator is 0 while numerator is positive | Check labels, scope, counter resets, inconsistent data |
| Error ratio shows no-data right after deploy | Counter has 0 or 1 sample in range | Check `count_over_time`; wait for samples or adjust range |
| `or vector(0)` spawns an anonymous series | `vector(0)` lacks the `job` label | Build baseline from `0 * total_rate` with matching group labels |
| `clamp_min(total,1)` makes ratio too low | Enforces 1 req/s floor on denominator | Do not use for ratios; filter `total > 0` and apply separate volume guard |
| Errors read 0 after SDK rollout despite 5xx in logs | Status label/metric renamed, relabeling dropped errors | Verify metric contract, raw code labels, pipeline, and ingress |
| Job vanishes completely yet ratio plots 0% | Panel maps null → 0 or uses global zero vector | Keep no-data, add absence alerts and expected targets |
| Service shows 0 requests and 0 errors | Service truly idle or requests blocked before arrival | Separate Idle from Missing; check expected traffic and external probes |
| One route fails 100% while job ratio stays low | Job total masks low-traffic route | Compute `sum by(job,route)` for both sides; add per-route SLOs |
| Ratio >100% | Inconsistent counters/labels, different request populations | Check subset assumption, resets, duplicates, `status=total` labels |
| Two replicas at 100% and 1%; job ratio ~50% | Averaging the two ratios instead of ratio of sums | Sum errors first, sum requests first, then divide |
| Alert flaps under low traffic | Ratio sensitive to a few requests | Use `for`, minimum count, or suitable absolute error alerts |
| Service loses one replica yet ratio looks normal | Remaining replica supplies enough data | Alert on expected instances/target inventory separately |
| `absent_over_time(metric[10m])` misses 1 lost replica | Function checks if *any* series remains for selector | Use inventory or per-target selectors |
| Scrape `up=1` yet request metric is missing | Exporter returned HTTP 200; metric uninitialized or filtered | Check raw `/metrics`, initialization, collector, and relabeling |
| Wrong ratio across multiple clusters | `sum by(job)` merges same job names cross-cluster | Keep `cluster,job` on both sides |
| Error ratio unusually low due to "double-counted" denominator | A `status=total` series shares metric with individual statuses | Exclude overlapping total from denominator and fix instrumentation |
| Recording-rule ratio differs from raw query | Different evaluation cadence, window, or label sets | Compare same timestamp, step, and rule group behavior |
| Backfilled data still reports 0 when backend dies | Overbroad `or vector(0)` or dashboard null-to-zero | Restrict fallback to present denominators and alert on telemetry |
| `count_over_time` used as request count | Confusing sample count with HTTP event count | Use `increase`/`rate` on counters |
| Alert using `> bool 0.05` fires for healthy jobs | Alerts fire on element presence; `bool` emits 0 elements | Use filter `> 0.05` instead of `bool` in final expression |

## 18. Practice Exercises with Answers

### Exercise A — Basic ratio

In a 5-minute window, total requests are 2,000 and 5xx requests are 30. What is the error ratio?

**Answer:** \(30/2000=0.015=1.5\%\). Use `sum(rate(errors[5m])) / sum(rate(total[5m]))` or matching `increase` sums.

### Exercise B — Numerator absent, denominator has traffic

`T={job="checkout-api"} 10` req/s, `E` absent. What does `E or on(job) (0*T)` divided by `T` yield?

**Answer:** Produces numerator `{job="checkout-api"} 0` and ratio **0%**, provided the metric contract guarantees absent 5xx means no errors occurred rather than dropped metrics. Without that guarantee, verify instrumentation.

### Exercise C — No requests while counter still exists

`T=0` req/s, `E=0` req/s. What does standard division produce?

**Answer:** `0/0 = NaN`. With the `T>0` filter, the output **produces no ratio** for this job. The dashboard can display an **Idle** state.

### Exercise D — All metrics lost

`T` absent, `E` absent. Does `0*T` generate a 0 element?

**Answer:** No. Multiplying an empty vector yields an empty vector. The fallback **does not mask absence** of the total counter; monitor scrape/telemetry separately.

### Exercise E — Why does or vector(0) fail to zero-fill all jobs?

Jobs `a` and `b` exist. Numerator only has `a`; denominator has both `a` and `b`. Does `E or vector(0)` produce `{job="b"} 0`?

**Answer:** No. `vector(0)` has no `job` label, so it cannot create job `b`. You need `E or on(job) (0*T)` where the job labels come from `T`.

### Exercise F — clamp_min skews ratios

`T=0.2` req/s, `E=0.02` req/s. Compare `E/T` against `E/clamp_min(T,1)`.

**Answer:** True ratio is **10%**; `clamp_min` produces **2%**. The threshold `1` means 1 req/s, not one request in the window. Do not use `clamp_min` arbitrarily to guard division by zero.

### Exercise G — Summing multiple replicas

Replica `a` has 1 error / 1 request; replica `b` has 9 errors / 999 requests. What is the job-wide ratio?

**Answer:** \((1+9)/(1+999)=1\%\). Do not average the two per-instance ratios (~50.45%).

### Exercise H — Low traffic and alert guards

A 10-minute window has 1 request and 1 error. Error ratio >5%, but the rule requires ≥100 requests in 10 minutes. Does the ratio alert select it?

**Answer:** No, because the volume guard is not met. However, one failed request may matter depending on the business domain; add dedicated error-count/transaction/probe alerts where needed.

### Exercise I — Status label renamed

A new SDK emits `status_code="500"` instead of `code="500"`. The denominator still has data, while the numerator filtering `code=~"5.."` is absent. What happens with fallback enabled?

**Answer:** The dashboard can **falsely show 0%**. Verify the metric contract and update the selector—do not assume fallback distinguishes zero errors from broken instrumentation.

### Exercise J — Rate first or sum first?

Two counters exist and one replica resets. Which query should be used?

~~~promql
sum by (job) (rate(http_requests_total[5m]))
~~~

or summing raw counters first and calling `rate()` on a subquery?

**Answer:** **Rate each series first, then sum**; summing raw counters first can mask a single replica's reset.

### Exercise K — 0% while service serves no requests

A service has `job:http_requests:rate5m = 0` because it received no requests in 5 minutes; a dashboard using the idle-zero convention also shows 0%. Is this proof the service meets its SLO?

**Answer:** No. You only know no requests were measured; check expected traffic, external probes/gateway SLIs, metric presence, and scrape health. Zero traffic could be normal or an outage.

### Exercise L — Overly short rate window

Scrape interval is 60 seconds, querying `rate(http_requests_total[1m])` on exact minute marks in Prometheus 3.x. Why can it be empty?

**Answer:** Range `(T−1m,T]` may contain only one sample because samples on the left boundary are excluded; `rate()` requires at least two samples. Use a longer window and monitor missed scrapes.

### Exercise M — Comparing errors by route

Route A has 0 errors / 900 requests; route B has 50 errors / 100 requests. What are the service-wide ratio and route B's ratio?

**Answer:** Service-wide is \(50/1000=5\%\); route B is \(50/100=50\%\). A job-only alert can hide route B. Keep `job,route` on both numerator and denominator.

### Exercise N — Dashboard: Idle vs. Missing

One case has `http_requests_total` with flat samples; another has no `http_requests_total` for 10 minutes while `up=1`. How do you distinguish them?

**Answer:** The first is **counter present but flat** (observed idle); the second is **request metric absent despite successful scrape**—possibly uninitialized metrics or instrumentation/relabeling issues. Never lump both into a zero error ratio.

## 19. Production Checklist for Zero-Traffic-Safe Error Ratios

- [ ] Defined the error SLI clearly: 5xx, gRPC, business failure, timeout, or gateway/client-observed errors.
- [ ] Numerator is a **subset** of the same request set in the denominator.
- [ ] Metric is a counter and `rate()/increase()` is applied per series before `sum()`.
- [ ] Numerator/denominator share the **same window**, source/scope, and grouping labels.
- [ ] `code`/`status`/`status_code` labels match the current SDK contract.
- [ ] No overlapping `total` label inflates the denominator by double-counting status slices.
- [ ] Independently verified **E=0**, **E absent**, **T=0**, and **T absent** states.
- [ ] Fallback `or on(keys) (0 * total_rate)` is used only when the total counter is trustworthy.
- [ ] Never using `or vector(0)` globally to "patch" missing-data jobs.
- [ ] Not using `clamp_min(total, 1)` or `T+1` while calling the result the raw ratio.
- [ ] When `total_rate = 0`, dashboards clearly show **No traffic/Idle**, not mathematical 0%.
- [ ] If choosing to show 0% for idle, documented it as a **UI convention** and not proof of service health.
- [ ] When total is absent, display **No data** with dedicated telemetry alerts.
- [ ] Configured `up==0` and missing-target/expected-instance checks as needed.
- [ ] Added minimum traffic guards or absolute error alerts matching traffic scale and business criticality.
- [ ] Never averaging per-replica ratios to infer service-wide ratio; dividing **total errors / total requests**.
- [ ] Kept shared grouping labels across numerator, denominator, and `or on(...)` for route/cluster splits.
- [ ] Error metrics are not dropped by relabeling or lost after SDK upgrades.
- [ ] Checked counter resets, sample counts, scrape intervals, staleness, and range lengths.
- [ ] Able to detect errors when app request counters fail to increment via ingress/probes or business metrics.
- [ ] Alert expressions use filter comparisons rather than raw `bool` outputs.
- [ ] Recording rules use proper evaluation intervals and names/labels; tested after deployment.
- [ ] Tested **no errors, idle, no data, low traffic, missing labels, and counter resets**.
- [ ] Grafana units explicitly configured (0–1 ratio vs. 0–100%), without auto-filling nulls to zero.

**Key takeaway:** Error ratio is **numerator / observed requests** when the denominator is positive. For uninitialized error series, you can anchor a **0 baseline from the observed denominator** using `or on(job) (0 * total_rate)`; however, **never conflate an idle service with a service that lost metrics**. A complete operational setup always combines **error ratio + request volume + scrape/telemetry health + expected traffic or external SLIs**.

## References

1. [Prometheus — Querying operators: vector matching, or, and, bool, and arithmetic](https://prometheus.io/docs/prometheus/latest/querying/operators/)
2. [Prometheus — Query functions: rate, increase, clamp_min, absent, absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
3. [Prometheus — Querying basics: metric selectors, time ranges, and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
4. [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/)
5. [Prometheus — Alerting practices: symptoms and error rates](https://prometheus.io/docs/practices/alerting/)
6. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
7. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
8. [Prometheus — Unit testing rules with promtool](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
9. [Prometheus — HTTP API: query, query_range, and response format](https://prometheus.io/docs/prometheus/latest/querying/api/)
10. [Prometheus — Promtool reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — Jobs and instances: up and scrape health](https://prometheus.io/docs/concepts/jobs_instances/)
12. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
13. [Prometheus — Blackbox Exporter](https://github.com/prometheus/blackbox_exporter)
