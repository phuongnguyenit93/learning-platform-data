# Computing the Fraction of Requests Within a Latency Threshold from Histograms

A latency SLO is often stated as: **"At least 95% of requests complete in at most 300 milliseconds"**. When an application instruments durations with a Prometheus Histogram, the query's job is not just finding p95, but **counting the proportion of observations within the acceptable time threshold** relative to all observations in the same scope and window.

For a **classic histogram** with an exact bucket boundary at **0.3 seconds**, the typical formula is:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

Short as it looks, this expression carries several hidden prerequisites: the bucket must actually exist, numerator and denominator must cover the same request population, Counters can reset, labels must aggregate consistently, the denominator must be valid, and results must be interpreted as a **ratio over observed data**, not over every request that ever entered the system.

This lesson belongs to the **Distribution Queries** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It connects scraping, metric design, TSDB, PromQL, recording/alerting rules, and Grafana. The focus is **computing the fraction of requests within a serving threshold from Histograms**, alongside **native histograms**, common pitfalls, and a verification lab.

**Learning objectives:**

1. Understand cumulative buckets, the **le** label, **_count**, and the **+Inf** bucket in classic histograms.
2. Write **good requests / total requests** formulas accurately using **rate** or **increase**, by service/route/cluster.
3. Distinguish threshold fraction from **p95**, Apdex, and error ratio; avoid averaging per-instance ratios under uneven traffic.
4. Compute fractions with **histogram_fraction()** on native histograms and understand why interpolation makes results estimates.
5. Detect bugs caused by missing buckets, rollout boundary changes, empty denominators, missed scrapes, Counter resets, or HA double-counting.
6. Build dashboards, recording/alerting rules, and verify a worked SLO problem.

## 1. Defining "Requests Within a Serving Threshold"

### 1.1. From an SLO Statement to a Queryable Quantity

Suppose the checkout team sets a target:

> Over an evaluation interval, at least **95%** of HTTP requests complete in no more than **300 ms**.

Let:

- **T = 0.3 seconds**: the acceptable duration threshold.
- **G**: number of requests with duration **≤ T** in the request set under consideration.
- **N**: total requests having a corresponding duration observation in the **same set** and **same time interval**.
- **S = G/N**: fraction of requests meeting the latency threshold, provided N > 0.

\[
S=\frac{\text{requests with duration }\leq 0{,}3\text{ seconds}}
{\text{total requests with observed duration}}.
\]

If **G = 9,600** and **N = 10,000**, the latency compliance fraction is:

\[
S=9600/10000=0{,}96=96\%.
\]

With a **95%** SLO, this set meets its **within-threshold request fraction** target. Yet that **does not prove every request succeeded in business logic**: an HTTP 500 returning in 20 ms still has a short duration. If the SLO covers only successful requests, filter the observation set accordingly or instrument separately. Define the **population** before writing PromQL.

### 1.2. Questions to Align on with Product

| Question | Options to clarify | Impact on results |
|---|---|---|
| Where is duration measured from and to? | Ingress → response, internal handler, end-to-end? | Whether metric includes queue, network, retries |
| What is the serving threshold? | 300 ms, 500 ms, 1 second? | Dictates bucket boundaries |
| Which requests are counted? | All, GET only, valid requests only, successful only? | Dictates selectors/filters |
| What is the service scope? | production, service, route, region, tenant? | Dictates which labels to preserve |
| What is the evaluation window? | 5 minutes, 1 hour, 30 days? | Sensitivity, noise, and report type |
| What when traffic is zero? | No data, not applicable, or 0%? | Prevents 0/0 division and false alerts |
| What when scrapes fail? | Separate telemetry alert | Prevents mistaking missing data for SLO compliance |

Never pick a formula first and decide request-population semantics later. An exact calculation run over the wrong scope is still an operationally wrong metric.

### 1.3. "Within 300 ms" Differs from "p95 Latency Below 300 ms"

These two statements sit close together yet differ in form:

- **Fraction ≤ 300 ms**: asks **what percentage** of observations lie below a fixed latency mark.
- **p95**: asks **which latency mark** roughly 95% of observations do not exceed.

Because histograms group values into buckets, p95 often requires **interpolation**. With a classic histogram containing an exact **0.3** bucket, the fraction **≤ 0.3** is read directly from that bucket's count, avoiding intra-bucket p95 interpolation.

An SLO anchored at a fixed threshold should prefer querying the **compliant fraction** rather than substituting p95 to infer compliance indirectly when exact boundary precision is needed.

## 2. Classic Histograms: `le` Buckets Are Cumulative Counts

### 2.1. Which Metric Series Does a Classic Histogram Emit?

Suppose an application instruments a metric family:

~~~text
# HELP http_request_duration_seconds HTTP request duration in seconds
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="0.1"}  40
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="0.3"}  90
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="0.5"}  95
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="1"}    99
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="+Inf"} 100
http_request_duration_seconds_sum{service="checkout",route="/cart"}             21.4
http_request_duration_seconds_count{service="checkout",route="/cart"}          100
~~~

This is an **illustrative** snapshot. **_bucket** and **_count** series are Counters (for standard classic histograms), and **_sum** is the sum of observation durations in seconds, suitable for mean latency when durations are non-negative.

Each **le** value is an **inclusive upper bound** (less than or equal). Buckets are **cumulative**:

| le | Meaning | Observations up to boundary |
|---|---|---:|
| 0.1 | Duration ≤ 100 ms | 40 |
| 0.3 | Duration ≤ 300 ms | 90 |
| 0.5 | Duration ≤ 500 ms | 95 |
| 1 | Duration ≤ 1 second | 99 |
| +Inf | All recorded durations | 100 |

**Do not sum all bucket counts together** to find total requests: an 80 ms observation appears in buckets 0.1, 0.3, 0.5, 1, and +Inf. Summing all five values counts the same request five times.

### 2.2. The `+Inf` Bucket and `_count`

In a valid classic histogram, the **le="+Inf"** bucket holds total observations and semantically equals **_count** for the exact same label set excluding **le**:

~~~text
http_request_duration_seconds_bucket{le="+Inf",...} = 100
http_request_duration_seconds_count{...}             = 100
~~~

To get total requests, you can use:

~~~promql
http_request_duration_seconds_count
~~~

or select the bucket:

~~~promql
http_request_duration_seconds_bucket{le="+Inf"}
~~~

However, they have **different label sets**: `_bucket` series carry the **le** label. When dividing by a `le="0.3"` numerator, aggregate or handle vector matching cleanly. Using **sum by(service)** on both numerator and denominator is the least error-prone pattern.

### 2.3. Histograms Are Not Summary Quantiles

A Summary may expose:

~~~text
request_duration_seconds{quantile="0.95"} 0.27
request_duration_seconds_sum 500
request_duration_seconds_count 2000
~~~

Quantile series are computed client-side and lack cumulative buckets for querying **requests ≤ 300 ms** system-wide. With only a Summary p95, you cannot accurately recover the fraction at 300 ms, because a single quantile does not retain the full distribution.

For a fixed-threshold SLO fraction, instrument a Histogram or a dedicated Counter for compliant requests under a consistent definition.

## 3. Sample Dataset: Hand-Calculate Fractions Before Writing PromQL

Suppose over a **5-minute** window the system records **Counter increments already adjusted for resets and valid extrapolation**, idealized as true observation increments. These are **not lifetime Counter snapshots**; we use them to verify query arithmetic.

| Group | service | instance | route | ≤0.1 s | ≤0.3 s | ≤0.5 s | ≤1 s | Total (+Inf/_count) |
|---|---|---|---|---:|---:|---:|---:|---:|
| A | checkout | checkout-a | /cart | 40 | **90** | 95 | 99 | **100** |
| B | checkout | checkout-b | /cart | 5 | **12** | 16 | 19 | **20** |
| C | payments | payments-a | /pay | 30 | **48** | 49 | 50 | **50** |

Every row belongs to **environment="production"**. Bucket boundaries are configured identically across instances.

### 3.1. Per-Instance Fractions

~~~text
Checkout A: 90 / 100 = 0.90 = 90%
Checkout B: 12 /  20 = 0.60 = 60%
Payments C: 48 / 50 = 0.96 = 96%
~~~

Against a **95% requests ≤300ms** SLO, checkout A and B miss while payments C passes in this simulated window.

### 3.2. Service-Wide Fraction for Checkout: Sum the Counts

~~~text
Checkout good requests: 90 + 12 = 102
Checkout total requests: 100 + 20 = 120
Checkout fraction:       102/120 = 0.85 = 85%
~~~

**Common mistake:** averaging the two ratios 90% and 60%:

~~~text
(90% + 60%) / 2 = 75%
~~~

75% is the **unweighted average of two instance ratios**, treating both instances equally—**not the fraction across all requests**. Instance A processed 100 requests while B processed 20, so weighting by observation count is mandatory. The true system fraction is **85%**.

### 3.3. Combined Fraction Across Both Services

If checkout and payments are combined into one monitoring scope:

~~~text
Good requests: 90 + 12 + 48 = 150
Total requests: 100 + 20 + 50 = 170
Fraction: 150/170 = 0.8823529... ≈ 88.24%
~~~

**88.24%** answers a different question than checkout's 85% and payments' 96%. Never build a "Checkout latency SLO" dashboard that forgets to filter by service and accidentally pulls in payments.

### 3.4. Identical Threshold Across All Groups

For **sum(bucket ≤ 0.3)** / **sum(count)** to be valid, every group in numerator and denominator must share the same **duration definition**, **seconds** unit, threshold, and request set.

If A has bucket 0.3 while B has only 0.25 and 0.5, querying **le="0.3"** pulls only A into the numerator while keeping B in the denominator unless checked. The result drops artificially, and PromQL emits no error warning that a bucket is missing while happily returning a number.

This is one of the biggest risks when building SLOs on classic histograms during rollouts that alter bucket boundaries.

## 4. Basic PromQL Formula for Classic Histograms

### 4.1. Selecting the Right SLO Bucket

~~~promql
http_request_duration_seconds_bucket{
  service="checkout",
  environment="production",
  le="0.3"
}
~~~

This selector matches Counter series recording observations with duration **≤0.3 seconds** per remaining label set. Raw Counter values are **totals since process startup or reset**, not good requests in the last 5 minutes.

### 4.2. Using `rate` to Convert Counters to Per-Second Rates

~~~promql
rate(
  http_request_duration_seconds_bucket{
    service="checkout",
    environment="production",
    le="0.3"
  }[5m]
)
~~~

**rate()** estimates the per-second growth rate from Counter samples over 5 minutes, adjusting for resets and extrapolating when scrapes do not align cleanly with window edges.

If group A grows by 90 events and group B grows by 12 events over 300 seconds in our idealized example:

~~~text
Good rate A = 90/300 = 0.300 requests/second
Good rate B = 12/300 = 0.040 requests/second
Total good rate = 0.340 requests/second
~~~

Live Prometheus results may differ from hand division due to scrape timing, missed samples, extrapolation, and resets; these numbers simply illustrate what `rate` means.

### 4.3. Total Request Rate for the Same Set

~~~promql
rate(
  http_request_duration_seconds_count{
    service="checkout",
    environment="production"
  }[5m]
)
~~~

A grows by 100 and B grows by 20:

~~~text
Total rate A = 100/300 ≈ 0.3333 requests/second
Total rate B =  20/300 ≈ 0.0667 requests/second
Total rate = 0.4000 requests/second
~~~

### 4.4. Dividing Total Rates: Within-Threshold Fraction

~~~promql
sum(
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="production",
      le="0.3"
    }[5m]
  )
)
/
sum(
  rate(
    http_request_duration_seconds_count{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

On the idealized data:

~~~text
SLO fraction = 0.34 / 0.40 = 0.85
SLO percent  = 0.85 × 100 = 85%
~~~

**The ratio is unitless**, ranging from 0 to 1 when observations and pipelines are consistent. To display percentages:

~~~promql
100 *
(
  sum(rate(http_request_duration_seconds_bucket{
    service="checkout", environment="production", le="0.3"
  }[5m]))
  /
  sum(rate(http_request_duration_seconds_count{
    service="checkout", environment="production"
  }[5m]))
)
~~~

PromQL does not convert 0.85 into 85% automatically just because a metric mentions latency/SLO. In Grafana, keep results in **0–1** and set unit **Percent (0.0–1.0)**, or multiply by 100 and pick **Percent (0–100)**.

### 4.5. Using the `+Inf` Bucket as the Denominator

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="checkout", environment="production", le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_bucket{
  service="checkout", environment="production", le="+Inf"
}[5m]))
~~~

This substitutes for `_count` within the same classic histogram. Because both numerator and denominator are wrapped in **sum**, resulting vectors lose the **le** label and divide cleanly.

**Warning:** if you omit **le** in the denominator selector—such as selecting all buckets via **http_request_duration_seconds_bucket[5m]** and summing—you will **count every request multiple times**, artificially deflating the ratio.

### 4.6. Why `rate` Before `sum`?

Always write:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
~~~

Do not sum raw Counters first and take the rate via subquery:

~~~promql
rate(
  (sum(http_request_duration_seconds_bucket{le="0.3"}))[5m:]
)
~~~

The second form erases per-instance Counter reset identities. When A restarts while B keeps running, the summed Counter may drop or miscompensate resets, producing spikes or wrong rates. **Rating each Counter series first, then summing** is far safer.

Use the **same `[5m]` window** for both good Counter and total Counter so numerator and denominator reflect identical observation spans.

## 5. Computing Fractions by Service, Route, Environment, and Cluster

In production, SLOs usually require **one result per service or endpoint**, not a single global number across all of Prometheus. Both numerator and denominator must aggregate to the **exact same output label set** and match group-by-group during division.

### 5.1. Per-Service Fraction

~~~promql
sum by (service) (
  rate(
    http_request_duration_seconds_bucket{
      environment="production",
      le="0.3"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="production"
    }[5m]
  )
)
~~~

Expected results on the simulated table:

| service | Good requests | Total requests | Fraction ≤300ms |
|---|---:|---:|---:|
| checkout | 102 | 120 | **0.85 = 85%** |
| payments | 48 | 50 | **0.96 = 96%** |

**sum by(service)** strips instance, route, le, and all other labels from output vectors. Since both sides keep only **service**, default vector-to-vector division pairs each service with itself.

**Conditions:** across services, **service** must carry consistent meaning, requests must not be double-counted, and **environment="production"** must exist on both `_bucket` and `_count`. If a central backend stores multiple clusters with colliding service names, keep **cluster** rather than merging them.

### 5.2. Explicit Division Join Keys with `on`

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_bucket{
    environment="production", le="0.3"
  }[5m])
)
/
on(service, environment)
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

**on(service, environment)** explicitly restricts vector matching between the two aggregated vectors to those labels. It **does not magically tag a series missing `environment` as production**: the earlier selector must still select valid data. Likewise, do not use `on(service)` to merge clusters sharing identical service names.

If a shared backend contains multiple clusters and `cluster` metadata exists on both sides:

~~~promql
sum by (cluster, environment, service) (
  rate(http_request_duration_seconds_bucket{
    environment="production", le="0.3"
  }[5m])
)
/
on(cluster, environment, service)
sum by (cluster, environment, service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

Do not specify **cluster** if the label does not exist or lacks a multi-cluster contract. Instrument/relabel data sources properly before writing multi-cluster queries.

### 5.3. By Route to Spot Slow Endpoints

~~~promql
sum by (service, route) (
  rate(
    http_request_duration_seconds_bucket{
      environment="production",
      le="0.3"
    }[5m]
  )
)
/
on(service, route)
sum by (service, route) (
  rate(
    http_request_duration_seconds_count{
      environment="production"
    }[5m]
  )
)
~~~

When `route` holds template values like **/orders/{id}** or **/cart**, this answers "which endpoints satisfy ≥ 95% of requests under 300 ms?". Never store **raw URLs with order IDs, user IDs, or tokens** in `route`: TSDB cardinality grows unboundedly with every unique value.

If a service serves both routes that record durations and requests **without duration observations**, the computed ratio covers **observed requests only**. Never assume it reflects all requests if instrumentation skips error or timeout paths.

### 5.4. By Method and Status: Filters Must Match on Both Sides

You may want the **latency compliance fraction for 2xx responses only**:

~~~promql
sum by (service, method) (
  rate(http_request_duration_seconds_bucket{
    environment="production",
    status_class="2xx",
    le="0.3"
  }[5m])
)
/
on(service, method)
sum by (service, method) (
  rate(http_request_duration_seconds_count{
    environment="production",
    status_class="2xx"
  }[5m])
)
~~~

**Both sides must filter `status_class="2xx"`.** Filtering only the numerator for fast 2xx while the denominator counts **all status classes** yields "the fraction of all requests that were both 2xx and fast," **not** "the fraction of 2xx requests that were fast." Both metrics can be useful, yet they answer different questions.

If your end-to-end SLO considers **HTTP 5xx** bad regardless of speed, you can define good as **successful AND fast** over all requests. Still, verify that `status_class` is attached uniformly to the histogram; otherwise add dedicated instrumentation instead of inventing fragile regexes to infer business quality.

### 5.5. Do Not Average Per-Instance Ratios

A common wrong query is:

~~~promql
avg by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  /
  ignoring(le)
  rate(http_request_duration_seconds_count[5m])
)
~~~

When inputs contain one bucket series per instance and matching succeeds, this computes the **unweighted mean of per-series ratios**. It does not equal the **fraction across all requests** when instance A handles 100 requests and B handles 20.

On our table's numbers:

~~~text
Average of the two checkout ratios: (90% + 60%)/2 = 75%
Total good / total requests:      (90 + 12)/(100 + 20) = 85%
~~~

**Always sum total within-threshold observations and total observations before dividing** when calculating a service-wide request fraction.

### 5.6. Impact of HA and Federation

When two Prometheus replicas scrape the same target, a central backend may hold two identical copies of the Histogram tagged with different `replica` labels:

- Without **HA deduplication**, summing across both copies doubles both numerator and denominator. If both copies are **exact duplicates at identical timestamps**, the ratio might coincidentally stay unchanged, while **total request counts, recording rules, and volume figures are wrong**.
- If one side loses data, uses different scrape intervals, or lags, the ratio is **no longer guaranteed** invariant.
- If two network zones genuinely measure distinct requests, decide whether to merge them or preserve a `region` label.

**`sum without(replica)` does not pick one HA replica**; it adds both copies' samples after dropping `replica` from the grouping key. HA deduplication belongs in the query layer or properly configured remote backend.

## 6. `rate`, `increase`, and Query Windows

### 6.1. `rate` and `increase` Yield the Same Fraction

You can write:

~~~promql
sum(increase(http_request_duration_seconds_bucket{
  service="checkout", environment="production", le="0.3"
}[5m]))
/
sum(increase(http_request_duration_seconds_count{
  service="checkout", environment="production"
}[5m]))
~~~

In PromQL, **increase(v[5m])** equals **rate(v[5m]) × 300 seconds** for the same 5-minute window and Counter series. When dividing numerator by denominator over identical windows, the time factor cancels out. Thus the `increase` formulation normally agrees with `rate` when sources are stable and valid.

However, recording rules should prefer **rate** because it expresses normalized per-second rates and composes cleanly. `increase` can return decimals due to extrapolation even when true observation increments are integers.

### 6.2. Windows That Are Too Short

~~~promql
rate(http_request_duration_seconds_bucket{le="0.3"}[15s])
~~~

If Prometheus scrapes every 15 seconds, a 15-second window frequently lacks **two samples** required for float Counter `rate` to output anything. The ratio chart goes blank, not 0%.

A common window is:

~~~promql
rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
~~~

Five minutes with a 15-second scrape interval provides roughly 20 scrape opportunities, tolerating minor jitter or missed scrapes while still depending on traffic and SLO needs.

No single window suits every system: 5 minutes reacts faster than 1 hour yet is noisier; longer windows smooth curves while masking brief latency spikes.

### 6.3. Window and Evaluation Timestamp Must Match

Numerator:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
~~~

Denominator:

~~~promql
sum(rate(http_request_duration_seconds_count[1h]))
~~~

does not produce a valid SLO fraction because it compares observations from **two different time spans**. Use matching windows and identical evaluation timestamps. With range queries in the API or Grafana, each step evaluates the formula over its corresponding sliding window.

### 6.4. Counter Resets When Pods or Exporters Restart

Classic histograms maintain multiple Counter series: one per `le` bucket plus `_count`. On process restart, Counters reset to small values and resume growing. **rate()** compensates for resets per series based on observed samples.

Correct:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

Avoid:

~~~promql
rate((sum(http_request_duration_seconds_bucket{le="0.3"}))[5m:])
~~~

because summing raw Counters across instances first can hide one instance's reset and distort rates.

Reset detection cannot recover observations that never produced samples between scrapes. If rollouts/restarts cause missing series or skewed scrape timing across buckets, the ratio can wobble—inspect **up**, **resets()**, scrape duration, and raw samples.

### 6.5. Short SLO Windows vs. Long SLO Windows Answer Different Questions

For example:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

is the **estimated fraction over the last 5 minutes**.

~~~promql
sum(increase(http_request_duration_seconds_bucket{le="0.3"}[30d]))
/
sum(increase(http_request_duration_seconds_count[30d]))
~~~

is the **estimated fraction over 30 days**, provided Prometheus/the backend retains 30 continuous days and handles query performance adequately.

Do not assume 30 days exist in local TSDB; retention and remote storage differ. Likewise, never compute a 30-day ratio by running **avg_over_time** over 5-minute ratio points when traffic varies across windows: always compute **sum good / sum total** weighted by observation counts.

## 7. Native Histograms and `histogram_fraction()`

### 7.1. Native Histograms Need No Separate `_bucket` Float Series

With native histograms, histogram samples store bucket populations and total observations directly under the base metric name, e.g.:

~~~promql
http_request_duration_seconds{service="checkout",environment="production"}
~~~

This is a **histogram sample**, not detached **_bucket** float series. Hence classic queries like:

~~~promql
http_request_duration_seconds_bucket{le="0.3"}
~~~

will not work by default if only native histograms exist.

Modern Prometheus provides **histogram_fraction(lower, upper, histogram)** to compute the fraction of observations falling between two bounds in a histogram—typically an **estimate** when bounds do not align with bucket boundaries.

### 7.2. Simple Per-Series Syntax

~~~promql
histogram_fraction(
  0,
  0.3,
  rate(http_request_duration_seconds{
    service="checkout",
    environment="production"
  }[5m])
)
~~~

- **0**: lower bound at 0 seconds.
- **0.3**: upper bound at 300 ms.
- **rate(histogram[5m])**: produces a histogram of observation rates over the window, handling Counter histogram resets when applicable.
- **histogram_fraction**: returns the fraction of observations inside the specified range per histogram sample.

HTTP latency is non-negative, so **0..0.3 seconds** is standard. To include all observations **≤0.3** regardless of sign (even though normal latencies cannot be negative), use **-Inf** as the lower bound:

~~~promql
histogram_fraction(
  -Inf,
  0.3,
  rate(http_request_duration_seconds[5m])
)
~~~

**-Inf and +Inf** are valid scalar bounds in these PromQL expressions.

### 7.3. Service-Wide Fraction: Sum Histograms Before Taking the Fraction

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="production"
    }[5m])
  )
)
~~~

Prometheus aggregates compatible native histograms per service (reconciling bucket layouts), then computes the fraction on the **merged distribution**.

**Do not substitute:**

~~~promql
avg by (service) (
  histogram_fraction(
    0, 0.3,
    rate(http_request_duration_seconds{environment="production"}[5m])
  )
)
~~~

The second expression averages **per-series fractions** with equal weights, rather than weighting by request counts. On our checkout A/B example, averaging series produces 75% whereas the pooled fraction is 85%.

### 7.4. Why Native Histograms Usually Estimate

Histograms store **observation counts per bucket**, not every individual request latency. When the **0.3 second** SLO threshold does not sit exactly on a bucket boundary, Prometheus must **interpolate** observations inside the partial bucket up to 0.3.

For **standard exponential schema** native histograms, interpolation over positive buckets uses distribution assumptions matched to the bucket schema rather than always dividing linearly in time. For **custom boundaries**, interpolation rules differ and depend on resolution.

Results are **estimated fractions**; accuracy improves when buckets are narrow near the SLO threshold. Never claim **histogram_fraction()** returns an exact count of requests under 300 ms if the threshold misses bucket bounds.

### 7.5. When a Bucket Boundary Matches the Threshold Exactly

Per Prometheus documentation, for native histograms with a bucket boundary right at 0.3 seconds, the fraction at that boundary can be exact for valid observations; boundary inclusivity follows the bucket schema rules. In standard exponential histograms with positive values, bucket upper bounds are generally inclusive.

With **classic histograms**, **`le="0.3"`** is explicitly defined as **≤0.3 seconds**, so when exact fixed-threshold counting is critical, querying the exact boundary bucket remains transparent and predictable.

### 7.6. `histogram_fraction` and `NaN` Observations

In standard exponential native histograms, **`NaN` observations** are treated as outside all finite ranges for fractions. Therefore:

~~~promql
histogram_fraction(-Inf, +Inf, rate(http_request_duration_seconds[5m]))
~~~

does not necessarily equal 1 if the histogram contains `NaN` observations. Do not rely on "all observations must equal 1" as an invariant check across arbitrary native histograms.

**For valid HTTP durations**, `NaN` should never be recorded; if it appears, treat it as an instrumentation/data quality bug to fix.

### 7.7. Versions and Compatibility

Native histogram and **histogram_fraction** behavior has evolved across Prometheus releases. **`latest`** documentation now describes `histogram_fraction` over both classic and native histogram inputs, whereas older releases may support native histograms only or treat the feature as experimental.

When running **older Prometheus, Grafana remote datasources, or PromQL-compatible backends**, verify which features are actually supported. Do not copy new syntax assuming every Prometheus 2.x deployment interprets it identically.

In production, when using classic histograms with an exact SLO bucket, **rate(bucket le="T") / rate(_count)** remains simpler to audit than relying on engine-level classic interpolation.

## 8. Classic Histograms When the Threshold Misses Bucket Boundaries

### 8.1. You Cannot Pick the Nearest Bucket and Call It Exact

Suppose bucket boundaries are only **0.2 s** and **0.4 s**, while the SLO is **0.3 s**. Out of 100 requests:

~~~text
≤ 0.2 seconds: 60 requests
≤ 0.4 seconds: 90 requests
Total:        100 requests
~~~

We know **30 requests** lie in **(0.2, 0.4]**, yet we **do not know** how many had duration ≤0.3. True compliant requests at 0.3 could fall anywhere in:

~~~text
60 ≤ Good_300ms ≤ 90
60% ≤ SLO_fraction_300ms ≤ 90%
~~~

Using **le="0.2"** **undercounts** relative to 0.3; using **le="0.4"** **overcounts**. Never present 90% as the 300ms compliance rate just because 0.4 is the nearest bucket.

### 8.2. Interpolation Yields an Estimated Ratio

Assuming observations spread uniformly across `(0.2, 0.4]`, 0.3 sits halfway, suggesting:

~~~text
Estimate in (0.2,0.3] = 30 × 1/2 = 15
Estimated Good_300ms = 60 + 15 = 75
Estimated fraction = 75%
~~~

Yet source data **does not prove the true fraction is 75%**. If all 30 observations clustered near 0.39 seconds, true compliance is 60%; if all clustered near 0.21 seconds, true compliance is 90%.

In current Prometheus releases, **histogram_fraction** can interpolate classic histogram data when given the complete bucket set:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

**Important:** for classic histograms you must preserve **`le`** and **all buckets** for interpolation; never pass just `le="0.2"`. Results remain **estimates** and may not be supported on older Prometheus or remote backends.

### 8.3. Optimizing Bucket Design When the SLO Is Known

If the 300ms SLO threshold is stable, configure a matching bucket boundary during instrumentation:

~~~python
Histogram(
    "http_request_duration_seconds",
    "Duration of completed HTTP requests",
    ["service", "route"],
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0, 5.0)
)
~~~

This illustrates Python's `prometheus_client`; APIs differ in other client libraries. Including the exact **0.3** bucket counts requests **≤300 ms** without interpolation.

Avoid adding thousands of buckets just to get ultra-fine bounds everywhere: classic histograms create **one float Counter series per bucket per label set**, raising cardinality, ingest bandwidth, and storage.

### 8.4. Changing Bucket Schemas During Rollouts

If replica A uses **0.1,0.3,0.5,+Inf** while replica B uses **0.1,0.25,0.5,+Inf**, the query:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

**includes B in the denominator while omitting B from the numerator**, because B lacks bucket 0.3. PromQL returns a completely valid-looking number that misstates SLO compliance.

Mitigations include standardizing bucket schemas prior to rollout, canarying and checking coverage, monitoring bucket series counts per target, or adopting a histogram representation suited to layout transitions. Never switch `le` to 0.5 just to "include all instances"—that silently changes the SLO from 300ms to 500ms.

### 8.5. When Instrumentation Cannot Be Changed Immediately

Offer transparent options:

1. **Adjust the SLO threshold** to an existing bucket boundary, requiring product/stakeholder sign-off—never alter it silently in a query.
2. **Use `histogram_fraction`** on the full histogram and label it explicitly as an estimate with bucket-resolution error bounds.
3. **Add a dedicated Counter for compliant requests** sharing identical labels and population, compared against the total Counter if instrumentation allows.
4. **Update the histogram schema** to include the exact threshold bucket, with a planned rollout/migration and series verification before relying on it for production SLOs.

You cannot recover exact per-request distributions from classic histogram data already collapsed into wide buckets.

## 9. Fraction, p95, and Apdex: Three Distinct Questions

A histogram supports multiple distribution indicators, each answering a different question. Never swap them interchangeably just because they originate from one latency metric.

### 9.1. Fraction Within a Fixed Threshold

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

A result of **0.85** means **85%** of observations in that group had duration ≤300ms during the measured window. When the classic histogram includes **`le="0.3"`**, this is an exact Counter ratio, not an interpolated quantile.

### 9.2. p95 Is a Duration Value, Not a Percentage

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

An example result of **0.42** is an estimated p95 latency of **420ms**, not 42% or "95% of requests under 300ms." You must preserve **le** during classic bucket aggregation.

**Fraction ≤300ms** returns a proportion at a fixed latency mark; **p95** returns the latency mark at the 95th percentile. Although mathematically related, quantiles require intra-bucket interpolation and carry estimation error, so never replace an exact-bucket threshold fraction SLI with p95 just to shorten PromQL.

Client-side Summaries can export quantile 0.95, yet discard the rest of the distribution needed to query exact compliance at 0.3 seconds. For threshold fractions, instrument a Histogram with an appropriate schema.

### 9.3. Apdex Is Not the Compliance Fraction

Apdex classifies requests into:

- **Satisfied:** duration ≤T.
- **Tolerating:** T < duration ≤4T.
- **Frustrated:** duration >4T.

Apdex score:

\[
\mathrm{Apdex}=\frac{S+0{,}5\times Tolerating}{Total}.
\]

Because classic buckets are cumulative, **bucket(4T)** already includes Satisfied requests. Hence:

\[
\mathrm{Apdex}=\frac{bucket(T)+bucket(4T)}{2\times count}.
\]

With **T=0.3 seconds**, you need buckets **le="0.3"** and **le="1.2"**:

~~~promql
(
  sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
  +
  sum(rate(http_request_duration_seconds_bucket{le="1.2"}[5m]))
)
/
(2 * sum(rate(http_request_duration_seconds_count[5m])))
~~~

A 700ms request **fails the ≤300ms fraction** yet contributes 0.5 to Apdex; thus an Apdex of 0.95 does not imply 95% of requests are ≤300ms. If bucket 1.2 does not exist, never substitute `le=1` pretending it equals 4T.

### 9.4. Do Not Sum Bucket Counts Arbitrarily

Every request falls into multiple cumulative buckets. Adding `bucket(T)` and `bucket(4T)` in the Apdex formula has a specific algebraic justification; it does not mean summing all buckets gives total requests. Total observations are represented by **_count** or the **+Inf** bucket, not the sum of all `le` boundaries.

## 10. From Within-Threshold Fraction to SLI, SLO, and Error Budget

### 10.1. Defining a Verifiable SLI

Example:

~~~text
Latency SLI within 300ms threshold
= valid HTTP requests with duration ≤300ms
  / total valid HTTP requests with a duration observation
~~~

Specify threshold **T**, measurement point, eligible request population, service/environment/route labels, observation window, and handling of requests lacking observations.

If durations are measured inside the app, requests timing out at an edge proxy before reaching the app never record in the histogram. The SLI then measures the **observed request set**, not true end-to-end latency across all traffic.

### 10.2. Target SLO and Error Budget Share

An SLO of 95% of requests completing ≤300ms allows a **bad fraction = 5%** over the corresponding SLO window.

Let:

\[
S=\frac{good}{total},\quad B=1-S,\quad Budget=1-0{,}95=0{,}05.
\]

For checkout with S=0.85:

~~~text
Good fraction = 0.85
Bad fraction  = 0.15
Burn rate     = 0.15 / 0.05 = 3
~~~

Interpretation: threshold misses are consuming error budget at roughly **3 times** the sustainable rate, assuming this request-ratio model matches the defined SLO.

### 10.3. PromQL for Latency Burn Rate

~~~promql
(
  1 -
  (
    sum by (service) (
      rate(http_request_duration_seconds_bucket{
        environment="production", le="0.3"
      }[5m])
    )
    /
    sum by (service) (
      rate(http_request_duration_seconds_count{
        environment="production"
      }[5m])
    )
  )
)
/
(1 - 0.95)
~~~

This expression illustrates services sharing a 300ms threshold and 95% SLO objective. If services have distinct objectives or request populations, never lump them under one generic rule claiming a single SLO.

### 10.4. Full-Period Fraction Is Not an Average of Window Fractions

Suppose window A has 9/10 fast requests (90%), and window B has 990/1000 fast requests (99%):

~~~text
Average of the two ratios: (90%+99%)/2 = 94.5%
Ratio across all requests: (9+990)/(10+1000)
                         = 999/1010 ≈ 98.91%
~~~

To evaluate a 30-day SLO, use **good counts / total counts over 30 days**, never averaging 5-minute ratios with uneven traffic:

~~~promql
sum(increase(http_request_duration_seconds_bucket{
  environment="production", le="0.3"
}[30d]))
/
sum(increase(http_request_duration_seconds_count{
  environment="production"
}[30d]))
~~~

Requires retention/backend holding 30 full days of data. Never treat a 30-day query as exact if days are missing or the histogram schema changed mid-period.

### 10.5. Business Quality vs. Latency-Only SLI

Two distinct definitions exist:

- **Latency-only:** every request with a duration enters the denominator; good if completed ≤300ms, even a fast HTTP 500.
- **Combined quality:** all valid requests enter the denominator; good only when **duration ≤300ms AND status is successful**.

If the histogram consistently carries a `status_class` label, combined quality can use:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    environment="production",
    status_class="2xx",
    le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

**Do not call this the fast fraction among 2xx requests**; to measure the ratio within 2xx requests alone, the denominator must also filter `status_class="2xx"`. The choice belongs to the service owner's SLI definition, not an accidental selector omission.

### 10.6. Low Traffic and 5-Minute Signals

A service receiving a single request in a window can plunge from 100% to 0% on one slow request. That may be a genuine issue or short-window alert noise depending on the SLO.

Check throughput:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
) > 1
~~~

**1 request/second** is illustrative only, not a safe default everywhere. Never use a traffic guard to silence a low-volume yet critical endpoint. Long-term SLO alerting should use multi-window burn rates alongside telemetry availability checks.

## 11. Recording Rules, Alerting, and Grafana

A good latency SLO dashboard displays at least **good throughput**, **total throughput**, **within-threshold fraction**, and **scrape health**. A lone ratio cannot distinguish "all requests slowed down" from "metrics stopped collecting."

### 11.1. Recording Rules for Numerator, Denominator, and Ratio

~~~yaml
groups:
  - name: checkout-latency-sli
    interval: 30s
    rules:
      - record: service:http_requests_within_300ms:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_bucket{
              service="checkout",
              environment="production",
              le="0.3"
            }[5m])
          )

      - record: service:http_requests_observed:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_count{
              service="checkout",
              environment="production"
            }[5m])
          )

      - record: service:http_requests_within_300ms:ratio5m
        expr: |
          service:http_requests_within_300ms:rate5m
          /
          on(service, environment)
          service:http_requests_observed:rate5m
~~~

Rules within a group execute sequentially in declaration order, so the ratio rule can reference the first two rules' outputs once loaded and evaluated cleanly by Prometheus.

**Note:** recording rules create new TSDB series. Name them to distinguish **rate5m** (requests/second) from **ratio5m** (0–1 unitless), never slapping a Counter **_total** suffix onto a computed ratio. If production hosts multiple clusters sharing service names, preserve `cluster` in numerator, denominator, and match keys.

### 11.2. Alert When Fraction Drops in a Short Window

~~~yaml
groups:
  - name: checkout-latency-alerts
    interval: 30s
    rules:
      - alert: CheckoutLatencyShortWindowDegraded
        expr: |
          (
            service:http_requests_within_300ms:ratio5m{
              service="checkout",
              environment="production"
            } < 0.95
          )
          and on(service, environment)
          (
            service:http_requests_observed:rate5m{
              service="checkout",
              environment="production"
            } > 1
          )
        for: 5m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout has fewer than 95% of requests within 300ms"
          description: "Inspect histogram bucket, denominator, traffic, and scrapes."
~~~

- **<0.95** fires when the good-request fraction falls below 95%.
- **and on(service,environment)** restricts to groups exceeding the traffic guard. The `and` operator checks RHS presence after filtering; it does not multiply values.
- **1 request/second** is illustrative. Pick a guard aligned with real traffic and SLOs; never ignore low-volume high-impact endpoints.
- **for: 5m** requires the condition to hold across rule evaluations without changing the `[5m]` rate window.
- If the histogram disappears entirely, the ratio lacks series and this alert goes silent. Maintain independent health/data-availability alerts.

### 11.3. Tracking Missing Data and Bucket Coverage

~~~promql
up{job="checkout"} == 0
~~~

Check if a required metric is completely absent over a window:

~~~promql
absent_over_time(http_request_duration_seconds_count{
  job="checkout",
  service="checkout",
  environment="production"
}[10m])
~~~

**absent_over_time** does not enumerate individual missing instances while other instances still emit samples. Maintain an expected-targets list or independent coverage check.

To detect groups having **_count** yet missing bucket **le="0.3"**, assuming schema labels `job/instance/service/environment/route`:

~~~promql
count by (job, instance, service, environment, route) (
  http_request_duration_seconds_count{
    environment="production"
  }
)
unless on(job, instance, service, environment, route)
count by (job, instance, service, environment, route) (
  http_request_duration_seconds_bucket{
    environment="production",
    le="0.3"
  }
)
~~~

This is an **existence anti-join**, not Counter subtraction. If data carries `method/status_class/cluster` labels, include them in the matching key to avoid hiding partially missing groups. If both buckets and counts disappear, this check returns nothing too; monitor scraping and discovery independently.

### 11.4. Suggested Grafana Dashboard

| Panel | Query | How to read |
|---|---|---|
| SLI ≤300ms | service:http_requests_within_300ms:ratio5m | 0–1 fraction |
| Slow fraction | 1 - service:http_requests_within_300ms:ratio5m | Exceedance fraction |
| Good throughput | service:http_requests_within_300ms:rate5m | Requests/second |
| Total throughput | service:http_requests_observed:rate5m | Observations/second |
| p95 latency | histogram_quantile over sum by(service,le) of rate(bucket) | Seconds, estimated |
| Scrape health | up{job="checkout"} | 0/1 per target |
| 95% SLO burn rate | (1 - service:http_requests_within_300ms:ratio5m) / 0.05 | Multiple of error budget |

When the query returns **0.85**, set the Grafana unit to **Percent (0.0–1.0)** so it renders **85%**. If the query already multiplied by 100, use **Percent (0–100)**; mismatched units display accurate numbers wrongly.

Grafana's **$__rate_interval** variable works inside dashboard panels:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="checkout", le="0.3"
}[$__rate_interval]))
/
sum(rate(http_request_duration_seconds_count{
  service="checkout"
}[$__rate_interval]))
~~~

This variable is interpolated by Grafana upon query execution and is not native PromQL syntax for Prometheus recording or alerting rules.

### 11.5. Treat Threshold Changes Like Schema Changes

If the SLO moves from 300ms to 250ms, do not simply edit **le="0.3"** to **le="0.25"** and call it done. Classic histograms must expose the 0.25 bucket on every target, and historical data may lack that boundary. Native `histogram_fraction` allows shifting the upper bound, though interpolation errors must be documented.

Update recording rule names, Grafana legends, alert annotations, reports, and SLO contracts together. Canary-test and monitor bucket coverage while old and new schemas overlap.

## 12. Runbook: Empty, Wrong, or Anomalous Fractions

If latency SLO compliance drops unexpectedly, before blaming application performance, trace **instrumentation → bucket coverage → scrape → Counter rates → grouping → division → dashboard unit**.

### 12.1. Symptom Matrix

| Symptom | Likely cause | Check |
|---|---|---|
| Ratio returns no data | Missing `le="0.3"` bucket, missing `_count`, wrong metric | Run numerator and denominator separately |
| Ratio drops after rollout | Some instances lack the threshold bucket | Compare `_bucket` and `_count` by instance/route |
| Ratio >1 | Numerator/denominator cover different populations, bad labels, missing samples | Compare `+Inf`, `_count`, resets, and filters |
| Ratio returns 0 | All observations exceed threshold, or numerator lacks data | Check per-instance buckets and scrapes |
| Ratio is NaN or Inf | Zero/missing denominator or invalid calculation | Check total observed rate |
| Ratio differs across regions | Real latency difference or lost metrics in one region | Preserve `region` label; compare scrapes/traffic |
| Good p95 alongside poor fraction | Interpolated p95, differing scope/threshold | Check `le`, data source, time window |
| Ratio suspiciously pinned at 100% | Timeout/error paths not instrumented | Audit measurement point and request population |
| Native histogram query errors | Backend/Prometheus lacks feature support | Inspect error message, annotations, version |
| Grafana displays 0.85% | Wrong unit | Choose Percent (0.0–1.0) |
| Dashboard goes silent when service breaks | Series stale or absent, not 0 | Check `up` and inventory |
| SLO whipsaws from a few requests | Low traffic, window too short | Use appropriate window and traffic guard |

### 12.2. Step 1 — Verify Raw Histogram and `le` Labels

~~~promql
http_request_duration_seconds_bucket{
  service="checkout",
  environment="production"
}
~~~

Inspect **le**, **job**, **instance**, **route**, and **method/status_class** if present. Bucket **le="0.3"** must exist for **every group** counted in the denominator. Metric names vary by client library, so rely on exporter HELP/TYPE output rather than assuming every stack uses this exact name.

Check:

~~~promql
http_request_duration_seconds_count{
  service="checkout",
  environment="production"
}
~~~

If `_count` has more instances than bucket 0.3, rollout or label schemas are inconsistent.

### 12.3. Step 2 — Check Numerator and Denominator per Instance

~~~promql
sum by (service, instance) (
  rate(http_request_duration_seconds_bucket{
    environment="production",
    le="0.3"
  }[5m])
)
~~~

~~~promql
sum by (service, instance) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

Compare label lists and sample values. If an instance appears only in the denominator, the service-level ratio drops artificially. Include `route/status_class/cluster` when hunting specific missing slices.

### 12.4. Step 3 — Reconcile `_count` Against the `+Inf` Bucket

~~~promql
sum by (service, instance) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

~~~promql
sum by (service, instance) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

In a schema-consistent classic histogram, both Counter families reflect identical observations and normally produce matching rates. Investigate discrepancies before using them interchangeably in SLIs, since one side may have been relabeled/dropped or sampled at different instants.

### 12.5. Step 4 — Check Sample Counts and Counter Resets

~~~promql
count_over_time(http_request_duration_seconds_count{
  service="checkout"
}[5m])
~~~

**count_over_time** counts **collected samples**, not requests. If a window has only one sample, Counter rates lack data.

~~~promql
resets(http_request_duration_seconds_count{
  service="checkout"
}[1h])
~~~

**resets()** shows observed Counter drops; one Pod restart resets all buckets plus `_count` together, so never sum resets across all buckets to count Pod restarts. Cross-check against `process_start_time_seconds`, logs, and rollout timelines.

### 12.6. Step 5 — Check Scrapes and Target Inventory

~~~promql
up{job="checkout"}
~~~

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

In the Prometheus UI, check **Status → Targets**, Last Scrape, Last Error, and discovered labels. **up=0** indicates a failed scrape for a target still in the job; when a target disappears from discovery altogether, its `up` series vanishes. Compare against an expected inventory if monitoring SLAs require every instance present.

### 12.7. Step 6 — Do Not Use `clamp` to Mask Bugs

If a ratio exceeds 1, data or calculations no longer satisfy **good is a subset of total**. Never immediately wrap in **clamp_max(..., 1)** just to force charts to cap at 100%.

Check population parity, windows, selectors/status filters, bucket schemas, HA deduplication, and resets/missing samples. When numerator and denominator come from the same valid Histogram source, the observed ratio naturally lies in [0,1] for positive denominators.

### 12.8. Step 7 — Verify Labels and Errors via API

~~~bash
curl -G \
  --data-urlencode 'query=sum(rate(http_request_duration_seconds_bucket{service="checkout",le="0.3"}[5m]))/sum(rate(http_request_duration_seconds_count{service="checkout"}[5m]))' \
  http://localhost:9090/api/v1/query
~~~

**result=[]** means zero output elements, different from a sample with value **0**. If the backend returns errors, warnings, or infos, read them before modifying queries. In production, use your organization's URL/auth/TLS policies; localhost examples illustrate lab setups only.

### 12.9. When Changing a Histogram Schema

A safe sequence:

1. Inventory bucket bounds, labels, SLO thresholds, and dependent recording rules.
2. Canary-test; verify the threshold bucket and `_count` both appear.
3. Cross-check observation counts against an independent request Counter if measuring the same population.
4. Roll out in waves, watching old/new schemas during the mixed window.
5. Run bucket-coverage queries and compare per-instance rates.
6. Assess cardinality, scrape size, retention, and remote backend compatibility.
7. Update Grafana, alerting rule names, and SLO documentation synchronously.
8. On inconsistency, roll back instrumentation or mark metrics unverified; never mask data quality issues with zero-filling or clamping.

## 13. Lab: Creating a Histogram with a 300ms Threshold and Self-Verifying

### 13.1. Objective

In a **learner-managed lab environment**, create a classic Histogram with a 0.3-second boundary, simulate **9 fast requests and 1 slow request** per loop, and verify PromQL fractions. Never run sample code or alter production configs while studying. Within this STEP_4 authoring workflow, examples serve as **documentation content**, with no Python/Prometheus processes executed live.

### 13.2. Reference Python `prometheus_client` Code

~~~python
import time
from prometheus_client import Histogram, start_http_server

DURATION = Histogram(
    "lab_http_request_duration_seconds",
    "Synthetic request duration in seconds",
    ["service", "route", "environment"],
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0),
)
checkout = DURATION.labels(
    service="checkout", route="/cart", environment="lab"
)

start_http_server(8000, addr="127.0.0.1")

while True:
    for _ in range(9):
        checkout.observe(0.2)
    checkout.observe(0.7)
    time.sleep(1)
~~~

This is a **Histogram simulation**, not processing 10 real HTTP requests per second. Each `observe` call records one duration value into the histogram counters. Binding loopback **127.0.0.1** confines the endpoint to the lab; never expose demo exporters publicly.

### 13.3. Illustrative Prometheus Scrape Config

~~~yaml
global:
  scrape_interval: 5s

scrape_configs:
  - job_name: histogram-lab
    static_configs:
      - targets: ["127.0.0.1:8000"]
~~~

If Prometheus runs inside Docker or on another host, **127.0.0.1** refers to its own network namespace; replace with a reachable address and enforce suitable network policies.

### 13.4. Verifying the Series

~~~bash
curl -sS http://127.0.0.1:8000/metrics
~~~

Look for **lab_http_request_duration_seconds_bucket**, **lab_http_request_duration_seconds_count**, and **lab_http_request_duration_seconds_sum**. Bucket **le="0.3"** must be present alongside **le="+Inf"**.

### 13.5. PromQL for Within-Threshold Fraction

~~~promql
sum(rate(lab_http_request_duration_seconds_bucket{
  job="histogram-lab", service="checkout", le="0.3"
}[1m]))
/
sum(rate(lab_http_request_duration_seconds_count{
  job="histogram-lab", service="checkout"
}[1m]))
~~~

Expect near **9/10=0.9=90%** once enough samples accumulate and the process runs steadily. Observed rate should approach **10 observations/second**:

~~~promql
sum(rate(lab_http_request_duration_seconds_count{
  job="histogram-lab"
}[1m]))
~~~

### 13.6. Comparing Thresholds in the Lab

| Threshold | Ideal fraction |
|---|---:|
| ≤100ms | 0% |
| ≤200ms | 90% |
| ≤300ms | 90% |
| ≤500ms | 90% |
| ≤1 second | 100% |

For classic bucket **le="0.2"**, an observation equal to exactly **0.2 seconds** is counted because the upper bound is **≤**.

### 13.7. Testing Resets in the Lab

After several scrape cycles, restart the Python process **in your isolated lab only** and query:

~~~promql
resets(lab_http_request_duration_seconds_count{
  job="histogram-lab"
}[5m])
~~~

If the restart produces no consecutive sample pair showing a Counter drop, `resets()` may not detect it. Never compute the good fraction across a restart by subtracting end minus start Counter values; use `rate/increase` per Counter series.

### 13.8. Troubleshooting When Output Differs from 90%

Verify `up`, localhost target address, `job`/`service` labels, `le` buckets, sample count inside `[1m]`, query timestamp, and whether another metric source with the same name is being mixed in. 90% is the simulated target—never force it by multiplying by a correction factor or dropping slow observations.

## 14. Calculation and PromQL Exercises with Answers

Reuse the illustrative dataset from Section 3. Values represent ideal observation increments over the same window:

| Group | service | ≤0.1s | ≤0.3s | ≤0.5s | ≤1s | Total |
|---|---|---:|---:|---:|---:|---:|
| A | checkout | 40 | 90 | 95 | 99 | 100 |
| B | checkout | 5 | 12 | 16 | 19 | 20 |
| C | payments | 30 | 48 | 49 | 50 | 50 |

### 14.1. Exercise 1 — Does Each Instance Meet 95% ≤300ms?

**Answer:** A=90/100=**90%**; B=12/20=**60%**; C=48/50=**96%**. Against a 95% target, only C passes in this illustrative window.

### 14.2. Exercise 2 — Service-Wide Checkout

**Answer:** total good=(90+12)=102, total requests=(100+20)=120, fraction **102/120=85%**.

Taking **avg(90%,60%)=75%** weights both instances equally despite unequal traffic. For service-wide compliance, aggregate good Counter rates and total rates before dividing.

### 14.3. Exercise 3 — Combined A/B/C

**Answer:** good=90+12+48=150, total=100+20+50=170, fraction **150/170≈88.24%**. Never present this as checkout's standalone SLO.

### 14.4. Exercise 4 — Changing Threshold to 500ms

**Answer:** checkout good at 500ms = 95+16 = 111. Fraction **111/120=92.5%**. PromQL must select **le="0.5"** across all instances, not `le="0.3"`.

### 14.5. Exercise 5 — B Lacks Bucket `le="0.3"` After Rollout

If only A exposes bucket 0.3 while both A and B emit `_count`, the query gets numerator=90 and denominator=120, returning **75%** instead of the true **85%**. This is a **silent numerator undercount**, not necessarily a PromQL syntax error. Verify bucket coverage before trusting results.

### 14.6. Exercise 6 — Distinguishing 0%, No Data, and NaN

- 100 observations yet none ≤300ms: **0/100=0%**.
- Both numerator and denominator lack valid series/samples: expression returns an **empty vector**, not a 0 sample.
- Counter series exist yet do not increment in the window: numerator and denominator rates are both 0; **0/0** can return **NaN**, not a 100% SLI.

Alerting must monitor telemetry availability separately instead of filling missing values with 0.

### 14.7. Exercise 7 — PromQL by Service/Route

~~~promql
sum by (service, route) (
  rate(http_request_duration_seconds_bucket{
    environment="production", le="0.3"
  }[5m])
)
/
on(service, route)
sum by (service, route) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

**Answer:** one fraction per service/route having valid samples. When querying multi-cluster data, group and match on **cluster** too when it distinguishes distinct sources.

### 14.8. Exercise 8 — Latency Fraction Within HTTP 2xx Only

To compute the within-threshold fraction **for 2xx requests specifically**, filter **both numerator and denominator**:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  status_class="2xx", le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
  status_class="2xx"
}[5m]))
~~~

If the numerator filters fast 2xx while the denominator includes all status classes, the metric becomes a **combined-quality fraction**, not the latency fraction of 2xx requests alone.

### 14.9. Exercise 9 — Native Histogram Across Multiple Instances

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="production"
    }[5m])
  )
)
~~~

**Answer:** sum rated histograms to obtain the pooled distribution per service, then apply `histogram_fraction`. If the threshold misses a bucket boundary, this is an **estimate**. Never `avg` per-instance fractions to get a request-wide fraction.

### 14.10. Exercise 10 — Checkout Burn Rate

With a 95% SLO and an actual fraction of 85%:

~~~text
Bad fraction = 1 - 0.85 = 0.15
Allowed bad fraction = 1 - 0.95 = 0.05
Burn rate = 0.15 / 0.05 = 3
~~~

This is the relative budget consumption rate over the observed interval; it does not by itself prove the 30-day SLO is exhausted.

### 14.11. Exercise 11 — Can We Compute Apdex with T=300ms?

For Apdex T=0.3 seconds, the tolerated bound must be **4T=1.2 seconds**. Table A/B/C has only 0.1, 0.3, 0.5, 1, +Inf—**no `le="1.2"`**—so standard Apdex **cannot be computed accurately**. Never substitute the 1-second bucket and call it 4T.

### 14.12. Exercise 12 — Fraction and p95 Have Different Units

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Result is **estimated p95 duration**, in seconds.

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

Result is a **0–1 fraction**, unitless. Never display both calculations with the same percentage unit.

### 14.13. Exercise 13 — Can You Sum All Buckets for the Denominator?

A classic histogram has cumulative bucket counts **40, 90, 95, 99, 100**. Summing them to **424** does not represent 424 requests because each observation appears in multiple buckets. The true denominator is **_count=100** or **+Inf bucket=100**.

### 14.14. Exercise 14 — What Does a 30-Day SLO Require?

**Answer:** complete data over 30 days, adequate retention/backend, consistent request population, uniform buckets/labels, Counter reset handling, target coverage, and proper HA deduplication. Compute **total good / total requests** across all 30 days rather than averaging 5-minute fractions from unevenly loaded windows.

### 14.15. Completion Criteria

Learners complete this lesson when they can accurately predict fractions from cumulative buckets, write classic/native queries, choose `by(service/route)`, recognize how missing buckets silently skew ratios, distinguish fraction from p95/Apdex, handle low traffic/no data, and validate a recording/alerting rule against source data.

## 15. Checklist and References

### 15.1. Production Checklist

- [ ] Latency SLO specifies **threshold, measurement point, request population, and time window**?
- [ ] Uses seconds as units, e.g., 300ms expressed as **0.3**?
- [ ] Classic histogram exposes bucket **le="0.3"** on every included series?
- [ ] Numerator uses **threshold bucket** and denominator uses **_count** or **+Inf**?
- [ ] Never sums all cumulative buckets as total requests?
- [ ] Both sides share identical service, environment, cluster, route, status filters, and window?
- [ ] Counters are **rated before summing** to handle per-series resets?
- [ ] Request-wide fraction uses **sum good / sum total**, not averaging per-instance ratios?
- [ ] Zero denominator or missing metrics produce explicit behavior instead of silently assuming 100%?
- [ ] Bucket coverage, scrape health, and expected targets are monitored?
- [ ] With native `histogram_fraction`, version support and interpolation error are verified?
- [ ] **Fraction**, **p95**, and **Apdex** are distinguished in units and semantics?
- [ ] HA deduplication runs at the proper layer rather than blindly summing away `replica`?
- [ ] When SLO thresholds change, bucket schemas, historical data, recording rules, and dashboards update together?
- [ ] Grafana Percent unit matches 0–1 vs. 0–100 scaling?
- [ ] TSDB cardinality and query cost evaluated when adding buckets/labels?
- [ ] PromQL output cross-checked against hand calculation on a small dataset?
- [ ] Low-fraction alerts paired with missing-data/target-inventory alerts?

### 15.2. Core Takeaways

- **Classic Histograms** store cumulative bucket Counters; **le="0.3"** holds all observations **≤0.3s**.
- **Within-threshold fraction** = total **rate(exact threshold bucket)** / total **rate(_count)** over the same population.
- **+Inf** matches total observations in a valid classic histogram—never sum all buckets.
- **Service-wide fraction must be weighted by request count**: sum good and total before dividing.
- **Counter resets** must be handled by `rate/increase` prior to multi-instance aggregation.
- **One missing bucket** can undercount the numerator while keeping the denominator full, creating a silent wrong fraction with no error.
- **Native `histogram_fraction`** offers flexible thresholds yet incurs interpolation error when thresholds miss bucket bounds.
- **p95**, **fraction**, and **Apdex** answer distinct questions.
- **No data differs from 0%**; monitor telemetry coverage and low-traffic behavior.
- **Long-term SLOs** demand complete history and consistent request populations, never averaging uneven-traffic window ratios.

### 15.3. References

1. [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): threshold fraction formulas, Apdex, differences between classic and native Histograms.
2. [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_fraction`, `histogram_count`, `histogram_quantile`.
3. [Prometheus – Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): bucket interpolation, reset detection, schema compatibility, and NaN.
4. [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant/range vectors, and staleness.
5. [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, vector matching, division, and `unless`/`and` operators.
6. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): units, label names, and cardinality.
7. [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric instrumentation practices, metric types, and label management.
8. [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): configuring and evaluating recording rules.
9. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, labels, and annotations.
10. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up` semantics and scrape health.
11. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query results, errors, and annotations.
12. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, retention, WAL, and historical data.
13. [Grafana – Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval` for Prometheus panels.

**Conclusion:** Accurately computing the fraction of requests within a threshold requires **a clear boundary, an appropriate histogram bucket, and two Counter sets representing the exact same request population**. For classic histograms, divide the exact-threshold bucket by `_count` after rating and aggregating. For native histograms, apply `histogram_fraction` to the rated/aggregated distribution and account for interpolation error when needed. A clean-looking ratio on a dashboard is insufficient if bucket coverage, scrape availability, HA deduplication, or observation spans remain unverified.
