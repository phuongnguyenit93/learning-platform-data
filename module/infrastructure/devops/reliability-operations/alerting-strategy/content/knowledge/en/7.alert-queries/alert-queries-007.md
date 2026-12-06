# Evaluating Latency Quantiles and Threshold Exceedance Ratios from Histograms

A histogram is a way of recording the latency distribution of many requests while still being aggregatable across instances. From histogram data, operations teams can answer two different questions: what latency quantile (such as p95/p99) is currently at, and what percentage of requests exceed a specific time threshold. These two measurements complement each other when designing alerts: percentiles help observe tail latency, while threshold exceedance ratios directly show the portion of traffic failing to meet user experience targets or SLOs.

In **DEVOPS_ALERTING_STRATEGY**, histogram queries must accurately reflect service health and user impact. This lesson shows how to read histogram structures, write PromQL for classic and native histograms, aggregate properly across replicas, calculate slow-request ratios, create recording/alert rules, and test the results.

## 1. How histograms record latency

A histogram divides the range of observed values into buckets. For request latency, each bucket represents a duration upper bound. When a request finishes, the histogram updates the corresponding buckets, the observation count, and the total duration sum.

With Prometheus classic histograms, the metric series typically take the form:

| Metric | Meaning |
|---|---|
| http_request_duration_seconds_bucket | Cumulative counter of requests with duration less than or equal to the bucket bound in the `le` label |
| http_request_duration_seconds_count | Total number of observed requests |
| http_request_duration_seconds_sum | Total duration of all observed requests |

For example, suppose a histogram has buckets at 0.1, 0.2, 0.3, 0.5, 1.0, and +Inf seconds. Bucket values are cumulative, so the 0.3 bucket includes all requests with latency up to 0.3 seconds, including those already counted in the 0.1 and 0.2 buckets.

Suppose a time interval has the following data:

| Bucket upper bound | Cumulative count |
|---:|---:|
| 0.1 seconds | 200 |
| 0.2 seconds | 650 |
| 0.3 seconds | 900 |
| 0.5 seconds | 970 |
| 1.0 seconds | 995 |
| +Inf | 1,000 |

The total number of requests is 1,000. 900 requests completed in at most 0.3 seconds, which is 90%. 100 requests exceeded 0.3 seconds, which is 10%. The number of requests falling between greater than 0.3 seconds and 0.5 seconds is 970 minus 900, equal to 70 requests.

Cumulative buckets allow direct calculation of the ratio exceeding an existing boundary. The difference between two buckets helps estimate how many requests fell within a range. Do not add cumulative buckets together to compute a total, because a single request is counted in multiple buckets.

### Histograms and measurement units

The example metric name ends with `seconds`, so bucket boundaries must also be in seconds. If the application records duration in milliseconds while the query compares against 0.3, the result will be off by orders of magnitude. Confirm units right at instrumentation and keep them consistent across dashboards, SLIs, and alerts.

A histogram must have a `+Inf` bucket or corresponding `_count` metric to represent total observations. With Prometheus classic histograms, the `+Inf` bucket typically has the same count as `_count`. Whichever is used, numerator and denominator must represent the same set of requests.

## 2. Quantiles p50, p95, and p99

The q-th quantile is the value below or equal to which roughly q percent of observations fall. For example:

- p50 is the median: half of all requests have latency not exceeding this value.
- p95: roughly 95% of requests have latency not exceeding this value.
- p99: roughly 99% of requests have latency not exceeding this value.

p50 reflects the typical experience. p95 and p99 provide visibility into the distribution tail, where a small group of requests can be significantly slow even when the median remains healthy. No single percentile suits every service; choose percentiles based on experience goals and request volume.

### Querying p95 from a classic histogram

With a classic histogram, use `histogram_quantile` together with buckets aggregated by the bucket label and the dimensions you need to analyze. Example p95 by service over 5 minutes:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Similarly, p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

If breakdown by `route` or `region` is needed, keep those labels in the aggregation:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route, region) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Keeping too many labels can create numerous series and make dashboards hard to read. Keep only dimensions that distinguish actions or owners, such as `service`, critical `route`, `region`, or `workload`. Do not put user IDs, request IDs, or dynamic URLs into labels.

### How Prometheus estimates quantiles

With classic histograms, `histogram_quantile` does not know the exact duration of each individual request. The function estimates the quantile from cumulative observation counts in buckets and interpolates within the bucket containing the quantile. Accuracy depends on bucket placement. If p95 lands in a very wide bucket, accuracy can be poor.

The `+Inf` bucket establishes total observations but provides no finite upper bound for interpolation. If the quantile falls into the `+Inf` bucket, Prometheus follows the function's specific fallback behavior; in practice, you need finite buckets covering the latency region of interest so most of the tail does not fall only into `+Inf`.

For an SLO with a fixed threshold, such as 300 ms, having an exact bucket at 0.3 seconds gives a much clearer calculation of the target-meeting ratio than inferring a ratio from an interpolated percentile.

## 3. Aggregating histograms across multiple instances

When a service runs multiple replicas, each replica has its own histogram. To compute a service-wide quantile or ratio, you must aggregate observation counts before computing the final metric.

Correct approach for classic histograms:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

A common mistake is calculating p95 separately per instance and then averaging those p95 values. The average of per-instance percentiles does not equal the percentile of all requests combined, especially when instances handle different traffic volumes.

For example, instance A handles 9,000 requests with a p95 of 200 ms; instance B handles 1,000 requests with a p95 of 1 second. The arithmetic average of the two p95s is 600 ms, which is not the service-wide p95. You must sum the buckets of both instances first and then call `histogram_quantile`.

### Why apply rate before sum

Classic histogram buckets are cumulative counters. Counters can reset when a process restarts. Applying `rate` to each series before `sum` allows Prometheus to handle counter resets per instance before aggregating:

~~~promql
sum by (le, service) (
  rate(http_request_duration_seconds_bucket[5m])
)
~~~

Do not sum counters across instances before applying `rate` if instances can restart independently. The rule of thumb is to apply `rate`/`increase` to each counter series first, and then aggregate.

## 4. Calculating the threshold exceedance ratio from buckets

Suppose an SLO requires 99% of requests to finish in at most 300 ms. If the histogram has a bucket at 0.3 seconds, the ratio of requests meeting the target is:

\[
\text{Good ratio} = \frac{\text{requests in bucket } le=0.3}{\text{total requests}}
\]

The ratio of requests exceeding the threshold is:

\[
\text{Slow ratio} = 1 - \text{Good ratio}
\]

PromQL for the ratio exceeding 300 ms by service over 5 minutes:

~~~promql
1 - (
  sum by (service) (
    rate(http_request_duration_seconds_bucket{
      le="0.3", environment="production"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count{
      environment="production"
    }[5m])
  )
)
~~~

You can use the `+Inf` bucket as the denominator instead of `_count`:

~~~promql
1 - (
  sum by (service) (
    rate(http_request_duration_seconds_bucket{
      le="0.3", environment="production"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_bucket{
      le="+Inf", environment="production"
    }[5m])
  )
)
~~~

Both approaches should produce equivalent results when metrics are instrumented properly. Choose one consistently across recording rules and dashboards.

### Calculating the count of requests exceeding the threshold

If you need the rate of slow requests rather than the ratio, subtract the rate of the threshold-compliant bucket from the total request rate:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
-
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="0.3", environment="production"
  }[5m])
)
~~~

The result has units of requests per second. Use `increase` over a fixed window if you need the total count of slow requests during the window:

~~~promql
sum by (service) (
  increase(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
-
sum by (service) (
  increase(http_request_duration_seconds_bucket{
    le="0.3", environment="production"
  }[5m])
)
~~~

The ratio indicates relative violation severity; the count of slow requests indicates the absolute scale of impact. View both metrics together when deciding severity.

## 5. When there is no bucket exactly at the threshold

If an SLO sets a 300 ms threshold while the histogram only has 0.25 and 0.5 second buckets, you cannot compute the exact number of requests exceeding 300 ms by reading a single bucket. The 0.25 bucket omits requests between 250 and 300 ms; the 0.5 bucket mistakenly includes requests between 300 and 500 ms as meeting the target if used directly.

Options:

1. Add a bucket at the exact SLO threshold, such as 0.3 seconds, and roll out the updated instrumentation.
2. If the histogram cannot be changed immediately, use a fraction-estimation function compatible with the deployed histogram type and Prometheus version, and clearly document the interpolation error.
3. Temporarily use percentiles to monitor trends, without claiming the SLO compliance ratio is exact until sufficient resolution is available.

Prometheus provides the `histogram_fraction` function to estimate the fraction of observations within a range. Usage and accuracy depend on bucket boundaries; if boundaries do not align with buckets, the function interpolates and the result is only an estimate:

~~~promql
histogram_fraction(
  0.3,
  +Inf,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

This syntax illustrates native histograms. For classic histograms using `_bucket` series, pass buckets in the format supported by your Prometheus version; do not copy queries between classic and native histograms without checking documentation and the actual data type. When an exact SLI at a specific boundary is required, a bucket placed directly at the threshold remains the clearest solution.

## 6. Native histograms and classic histograms

Prometheus supports classic histograms as multiple time series and native histograms as a single histogram sample. Aggregation and querying differ between them.

| Characteristic | Classic histogram | Native histogram |
|---|---|---|
| Storage | Multiple `_bucket`, `_count`, `_sum` series | Single histogram sample |
| Buckets | Static bucket bounds, typically preconfigured | Flexible bucket structure based on schema |
| Aggregation | Preserve `le` label when summing buckets | Sum histograms directly by labels to retain |
| Quantiles | `histogram_quantile` on aggregated buckets | `histogram_quantile` on aggregated native histograms |
| Series cost | Can grow with bucket count and labels | Can reduce series count, but requires pipeline compatibility |

Example p95 with a native histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="production"
    }[5m])
  )
)
~~~

Here the metric has no `_bucket` suffix because the sample is a native histogram. This query applies only when the source metric is actually a native histogram and the entire collection, storage, recording rule, and dashboard pipeline supports that data type.

Do not accidentally mix classic and native samples in the same aggregation. Before migrating, verify whether your Prometheus version, remote write/read, long-term storage, and dashboard tools preserve native histogram samples.

## 7. Recording rules for percentiles and slow ratios

Recording rules standardize calculations, avoid duplicating expressions, and reduce load for frequently evaluated dashboards or alerts. The example below produces p95, p99, and the ratio of requests exceeding 300 ms by service.

~~~yaml
groups:
  - name: http-latency-recording
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, service) (
              rate(http_request_duration_seconds_bucket{
                environment="production"
              }[5m])
            )
          )
      - record: service:http_request_duration_seconds:p99_5m
        expr: |
          histogram_quantile(
            0.99,
            sum by (le, service) (
              rate(http_request_duration_seconds_bucket{
                environment="production"
              }[5m])
            )
          )
      - record: service:http_request_slow_ratio:rate5m
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[5m])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[5m])
            )
          )
~~~

Metric names, labels, buckets, and windows in the example must be replaced with actual configurations. If services have different latency objectives, do not apply a single 0.3-second bucket across all of them. You can record rules per service/route or group SLOs that share the same time boundary.

Recording rules should be verified against the original queries to ensure equivalent results. When changing buckets or request definitions, update dashboards, alerts, and tests together.

## 8. Creating alerts from percentiles and threshold exceedance ratios

Percentile alerts are useful when operations teams want to detect rising tail latency. Threshold exceedance ratios fit when alerts need to tie directly to an SLO. Example rule alerting when p95 continuously exceeds 300 ms:

~~~yaml
groups:
  - name: http-latency-alerts
    rules:
      - alert: HttpRequestP95High
        expr: service:http_request_duration_seconds:p95_5m > 0.3
        for: 5m
        labels:
          severity: ticket
          team: platform
        annotations:
          summary: "High p95 latency on {{ $labels.service }}"
          description: "p95 exceeded 300 ms continuously throughout the confirmation period."
          runbook_url: "https://runbooks.example/http/latency"
~~~

Example alert when the ratio of requests exceeding 300 ms is greater than 1%:

~~~yaml
groups:
  - name: http-slo-alerts
    rules:
      - alert: HttpRequestSlowRatioHigh
        expr: service:http_request_slow_ratio:rate5m > 0.01
        for: 5m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "Slow request ratio exceeds target on {{ $labels.service }}"
          description: "More than 1% of requests exceeded 300 ms in the 5-minute window."
          runbook_url: "https://runbooks.example/http/latency"
~~~

Thresholds of 300 ms, 1%, and `for` durations are examples. If the SLO is 99% of requests under 300 ms over a 30-day window, a single 5-minute window exceeding 1% only indicates a short-term violation rate; it does not automatically mean the long-term error budget is exhausted. Multi-window burn-rate alerts can be added to govern paging based on budget consumption speed.

Do not use both p95 and slow ratio as two separate pages if they reflect the same user impact. You can use percentiles on dashboards or tickets for diagnostics, and use slow ratio/burn rate as the primary SLO-tied alert.

## 9. Handling low traffic and insufficient data

Histograms need enough observations for percentiles and ratios to be meaningful. For a service receiving only two requests in 5 minutes, a single slow request makes the slow ratio 50%; p99 is also unstable. Conversely, having no requests does not mean latency is 0 or that all requests met the target.

Measures to take:

- Display request volume alongside percentiles and slow ratios.
- Use a minimum request count condition for short windows.
- Use longer windows for low-traffic services.
- Separate SLOs by routes or workloads with distinct characteristics.
- Use synthetic checks for critical journeys when real traffic is uneven.
- Maintain separate alerts for no traffic, scrape failures, missing histograms, and stale data.

Example minimum volume condition in PromQL:

~~~promql
(
  service:http_request_slow_ratio:rate5m > 0.01
)
and on (service)
(
  sum by (service) (
    increase(http_request_duration_seconds_count{
      environment="production"
    }[5m])
  ) > 100
)
~~~

The 100 requests in 5 minutes threshold is illustrative and must be grounded in baseline traffic and impact. Never interpret division with a zero denominator as a 0% bad ratio. When there are no observations, indicate a no-data state and check whether the service ought to be receiving traffic.

## 10. Segmenting queries to locate the source of slowness

A service-wide percentile indicates an overall problem but may not reveal which route or region is responsible. During investigation, you can preserve additional breakdown labels:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route, region) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

You can compare slow ratios by route:

~~~promql
1 - (
  sum by (service, route) (
    rate(http_request_duration_seconds_bucket{
      le="0.3", environment="production"
    }[5m])
  )
  /
  sum by (service, route) (
    rate(http_request_duration_seconds_count{
      environment="production"
    }[5m])
  )
)
~~~

When adding a segmentation dimension, keep that exact label on both the numerator and denominator. If one side aggregates by `route` while the other aggregates only by `service`, division may match incorrectly or produce unexpected results.

Do not keep every label just because it exists. Prioritize `service`, normalized `route`, `region`, `version`, or `workload` when they help pinpoint causes and owners. Avoid unbounded labels such as paths with dynamic IDs, user IDs, session IDs, or request IDs.

## 11. Common query mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Adding cumulative buckets together | Double-counts requests | Use the exact boundary bucket or difference of two buckets |
| Computing quantiles per instance and averaging | Incorrect service-wide percentile | Sum buckets by `le` and retained labels, then call `histogram_quantile` |
| Summing counters before `rate` | Can hide counter resets across instances | Apply `rate` per series before `sum` |
| Missing bucket at the SLO threshold | Cannot compute exact ratio | Add a bucket at the exact boundary or use estimation with documented error |
| Wrong units | Thresholds and results off by orders of magnitude | Standardize seconds/milliseconds |
| Numerator and denominator have different filters | Ratio loses meaning | Use the exact same request set and labels |
| Using p99 on low-request services | Unstable results | Inspect volume, longer windows, and synthetic checks |
| Treating no data as 0% slow | Misses telemetry loss or zero traffic | Alert on no data separately and define traffic expectations |
| Keeping high-cardinality labels | Increases cost and operational complexity | Standardize labels and limit breakdown dimensions |

## 12. Testing histogram queries

Before putting a query into an alert, test it with data whose expected output is known and cross-check against dashboards or sample logs.

| Dataset | Bucket ≤ 300 ms | Total requests | Good ratio | Slow ratio |
|---|---:|---:|---:|---:|
| A | 990 | 1,000 | 99% | 1% |
| B | 950 | 1,000 | 95% | 5% |
| C | 1,000 | 1,000 | 100% | 0% |
| D | 0 | 0 | Undefined | Undefined |

Dataset D must not return a slow ratio of 0. That is a case of no observations and must be handled according to the no-data policy.

Test scenarios should include:

1. One instance with a counter reset after restart; rate and aggregation remain accurate.
2. Multiple instances with different traffic volumes; aggregated result reflects request counts, not an average of percentiles.
3. Bucket at the SLO threshold exists and has accurate cumulative values.
4. Bucket at the threshold is missing; verify the system does not silently treat an estimate as exact.
5. Low traffic or zero traffic; alert does not interpret `NaN`/no data as healthy.
6. One slow route while other routes are normal; segmented query identifies the right route.
7. Slow ratio spikes and then recovers; alert state transitions firing/resolved properly according to window and `for`.
8. Histogram scrape is interrupted; telemetry quality alerts detect it.

Test queries directly in Prometheus or your querying tool before placing them in rules. Document the source metrics, labels, units, buckets, windows, and expected results so reviewers can reproduce them.

## 13. Checklist before putting queries into operation

- [ ] Whether the metric is a classic histogram or native histogram has been confirmed.
- [ ] Latency units are consistent and match query thresholds.
- [ ] Buckets cover the critical latency range and include an exact bucket at the SLO threshold if an exact ratio is required.
- [ ] Queries for p50/p95/p99 preserve the `le` label when aggregating classic histograms.
- [ ] `rate` is applied before `sum` on each counter series.
- [ ] Percentiles are not averaged across instances.
- [ ] Numerator and denominator use the same request set, filters, and labels.
- [ ] Slow ratio is calculated from the target-compliant bucket and total count.
- [ ] Low traffic, no data, scrape failures, and missing histograms have dedicated handling.
- [ ] Breakdowns by route/region preserve only labels needed for investigation and routing.
- [ ] Recording rules and alert rules have been tested with sample data.
- [ ] Runbook and alert owner have been defined.

Histograms provide visibility into both tail latency and the ratio of requests exceeding thresholds. When cumulative buckets are understood, aggregation across instances is done properly, and percentiles are distinguished from good/bad ratios, operations teams can build queries that reflect real user experience, align alerts with SLOs, and give responders clear data to pinpoint where action is needed.
