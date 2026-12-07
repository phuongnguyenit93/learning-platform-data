# Calculating percentiles from histograms and verifying statistical configuration compatibility

Prometheus can compute p50, p95, or p99 from histograms exported by an application. With Micrometer, histograms are typically enabled on `Timer` or `DistributionSummary`; the Prometheus registry exports buckets alongside observation counts so Prometheus can aggregate them and estimate percentiles.

For results to be meaningful when an application runs multiple instances, those instances must export compatible statistical data: the same metric, same unit, same semantics, same bucket boundaries, and required tag dimensions. If one instance uses buckets of 100 ms, 300 ms, and 1 second while another uses 200 ms, 500 ms, and 2 seconds, summing buckets by the `le` label can miss or distort observation counts at certain boundaries.

This lesson focuses on Prometheus classic histograms, how to use `histogram_quantile()`, how to calculate SLO compliance ratios, and how to check statistical configuration compatibility before aggregating data across multiple instances.

## 1. What data does a Prometheus histogram export?

A Prometheus classic histogram typically exports three groups of series:

- `<metric>_bucket`: cumulative observation count up to each bucket boundary.
- `<metric>_sum`: sum of observed values.
- `<metric>_count`: total number of observations.

For example, a Timer can be exported as the series:

```text
http_server_requests_seconds_bucket{le="0.1", ...}
http_server_requests_seconds_bucket{le="0.3", ...}
http_server_requests_seconds_bucket{le="1.0", ...}
http_server_requests_seconds_bucket{le="+Inf", ...}
http_server_requests_seconds_sum{...}
http_server_requests_seconds_count{...}
```

Exact names depend on the meter name, naming convention, and registry configuration. For Timers, Prometheus typically expresses durations in seconds. Always inspect the actual metrics endpoint before writing queries.

The `le` label stands for *less than or equal to*. The `le="0.3"` bucket contains all observations with a value less than or equal to 0.3 seconds. The bucket with `le="+Inf"` contains all observations and has a count equal to `_count`.

### Buckets are cumulative counts

Suppose there are 100 requests with the distribution:

| Individual latency range | Request count |
|---|---:|
| up to 100 ms | 60 |
| over 100 to 300 ms | 25 |
| over 300 to 500 ms | 10 |
| over 500 ms to 1 second | 4 |
| over 1 second | 1 |

Prometheus exports cumulative buckets:

| `le` boundary | Cumulative request count |
|---|---:|
| `0.1` | 60 |
| `0.3` | 85 |
| `0.5` | 95 |
| `1.0` | 99 |
| `+Inf` | 100 |

Do not sum cumulative buckets together. A request in the 100 ms bucket is also counted in the 300 ms, 500 ms, and 1-second buckets. When you need the exclusive count between two boundaries, subtract the two consecutive cumulative buckets.

## 2. How does histogram_quantile() calculate percentiles?

The `histogram_quantile(phi, buckets)` function estimates quantile `phi` from histogram buckets. For example:

- `phi = 0.50`: p50, median.
- `phi = 0.95`: p95.
- `phi = 0.99`: p99.

With classic histograms, the input data must keep the `le` label so Prometheus knows the bucket boundaries. Usually you calculate the rate of increase of bucket counters over a time window, sum across instances by bucket boundary, and then compute the percentile.

Basic p95 query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

How to read it:

1. `rate(...[5m])` calculates the rate of increase of observations in each bucket over a 5-minute window.
2. `sum by (le)(...)` sums data from instances while preserving bucket boundaries.
3. `histogram_quantile(0.95, ...)` estimates p95 from the aggregated histogram.

Use `rate` before `sum` so Prometheus handles per-instance counter resets before merging. Summing instance counters first and then calculating rate can distort results if an instance restarts.

### Keeping analysis dimensions

If you need p95 by service, keep the service label in the aggregation:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

If you need to split by service and HTTP method:

```promql
histogram_quantile(
  0.99,
  sum by (service, method, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Do not keep `instance` if the goal is a service-wide percentile. Keeping `instance` causes Prometheus to compute separate quantiles for each instance. Choose labels in `by(...)` according to the exact question the dashboard needs to answer.

## 3. Why must histograms be summed before calculating percentiles?

Per-instance percentiles cannot be added or averaged to produce a system-wide percentile.

Example:

| Instance | Local p95 |
|---|---:|
| A | 100 ms |
| B | 900 ms |

The average of the two values is 500 ms, yet 500 ms is not the p95 of all requests from A and B. Each instance may receive very different request volumes and have its own distribution.

With histograms, Prometheus sums observation counts at matching bucket boundaries across instances. Only after constructing the aggregated distribution does `histogram_quantile()` estimate the service-wide percentile.

This is why histogram buckets are suited when aggregatable percentiles are needed. If only application-computed percentiles are exported, local p95 values do not retain enough information to reconstruct the overall distribution.

## 4. Percentile results are estimated values

Classic histograms do not retain every individual raw duration. They store counts by bucket. Prometheus estimates the percentile's position inside the bucket containing the quantile, typically via linear interpolation between boundaries.

Consequently, accuracy depends on bucket selection:

- Wide buckets yield less accurate percentile estimates in that range.
- Denser buckets around the region of interest improve resolution.
- Too many buckets increase time series count, storage, and query cost.
- If the percentile falls into the `+Inf` bucket, Prometheus uses the upper boundary of the immediately preceding finite bucket as the estimated value. Histograms do not tell how far beyond this boundary observations in the infinite bucket extend, so you need finite buckets covering the tail region of interest.

For example, if p95 falls in the 300 ms to 500 ms bucket, Prometheus estimates the position inside this interval based on cumulative counts. The result is not the exact duration of the 95th percentile request.

Do not interpret p95 as the maximum duration. p95 indicates that roughly 95% of observations do not exceed the estimated value; the remaining tail can be slower.

## 5. Enabling histograms in Micrometer

Histograms can be configured directly when building a Timer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public class RequestMetrics {

    private final Timer requestTimer;

    public RequestMetrics(MeterRegistry registry) {
        this.requestTimer = Timer.builder("http.server.requests")
            .description("HTTP request processing duration")
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofMillis(500),
                Duration.ofSeconds(1)
            )
            .minimumExpectedValue(Duration.ofMillis(1))
            .maximumExpectedValue(Duration.ofSeconds(10))
            .register(registry);
    }

    public void record(Runnable handler) {
        requestTimer.record(handler);
    }
}
```

Important configuration options:

- `publishPercentileHistogram()` enables histogram buckets so the backend can compute percentiles.
- `serviceLevelObjectives(...)` adds buckets at boundaries meaningful for SLOs.
- `minimumExpectedValue(...)` and `maximumExpectedValue(...)` bound the statistical range appropriate for the measured quantity.

SLO buckets and histogram-generated buckets can appear together in the data. Choose boundaries based on realistic latencies and operational needs; do not enable broad histograms for every meter by default.

### Configuration via Spring Boot

With Spring Boot Actuator and Micrometer, distributions can be configured by meter name in `application.yml`:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms, 300ms, 500ms, 1s
      minimum-expected-value:
        http.server.requests: 1ms
      maximum-expected-value:
        http.server.requests: 10s
```

These properties apply to meters matching the configured name. Verify the meter name before configuring; Micrometer's internal name can differ from the series name after the registry converts it for export.

If using `publishPercentiles(0.5, 0.95, 0.99)`, Micrometer computes percentiles inside each instance and exports those values. This is a different configuration from histograms. Client-side percentiles suit local observation; histogram buckets are better suited when aggregating percentiles across multiple instances.

## 6. Calculating the ratio meeting an SLO threshold

Histograms also allow calculating the fraction of requests not exceeding a specific threshold. Suppose the SLO requires requests to complete within 300 ms. With the `le="0.3"` bucket, the ratio meeting the threshold over a 5-minute window is:

```promql
sum(
  rate(http_server_requests_seconds_bucket{le="0.3"}[5m])
)
/
sum(
  rate(http_server_requests_seconds_count[5m])
)
```

The result lies between 0 and 1. Multiply by 100 to display as a percentage.

If breaking down by service, keep the same labels in both numerator and denominator:

```promql
sum by (service) (
  rate(http_server_requests_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_server_requests_seconds_count[5m])
)
```

The numerator is the rate of requests taking at most 300 ms; the denominator is the total request rate. This is the threshold compliance ratio within the evaluated window, not a percentile.

SLO buckets must be configured at the exact threshold being evaluated. Without a matching bucket, the query may not return the desired result. A larger bucket can serve as a bound to estimate a different ratio, but it cannot substitute for the exact SLO boundary.

## 7. Checking configuration compatibility across instances

To aggregate histograms accurately, instances of the same service must align on statistical configuration. Points to check include:

| Component | Compatibility requirement | Consequence of mismatch |
|---|---|---|
| Metric name | Same name and same semantics | Can mix different measurements or split one measurement into multiple metrics |
| Meter type | Same type, e.g., all Timer | Series structure and data meaning differ |
| Unit | Same unit and scale | Aggregated values cannot be directly compared |
| Bucket boundaries | Same `le` boundaries | Missing or non-aligned buckets corrupt the aggregated distribution |
| SLO boundaries | Same business thresholds | SLO ratios may only compute over a subset of instances |
| Tag keys and meaning | Same schema for dimensions to aggregate | Data gets split or mis-merged in queries |
| Histogram enabled | All instances to aggregate export buckets | Instances without buckets are omitted from distribution |
| Naming convention | Same name and unit conversion rules | Queries may misread or miss series |

For example, instance A exports buckets `0.1`, `0.3`, `0.5`, `+Inf`; instance B exports `0.2`, `0.5`, `1.0`, `+Inf`. When summing by `le`, bucket `0.1` lacks data from B and bucket `0.2` lacks data from A. Counts at those boundaries do not represent the same set of instances, leading to incorrect aggregated percentiles.

Therefore, deploy the same histogram configuration across all replicas belonging to the same aggregation group. During rollouts of new versions that change buckets, account for the transition window and avoid mixing data with differing bucket structures in the same percentile query.

## 8. Inspecting actual buckets in Prometheus

Before using `histogram_quantile()`, inspect the buckets each instance is exporting.

Query listing instance and bucket boundary pairs:

```promql
group by (instance, le) (
  http_server_requests_seconds_bucket{
    service="checkout",
    method="GET"
  }
)
```

You can check how many instances provide each boundary:

```promql
count by (le) (
  group by (instance, le) (
    http_server_requests_seconds_bucket{
      service="checkout",
      method="GET"
    }
  )
)
```

If the result shows differing instance counts across `le` values, some instances may not export the same bucket set or some targets are missing data. Inspect each instance and deployment configuration individually.

You can check total observation rate per instance:

```promql
sum by (instance) (
  rate(http_server_requests_seconds_count{
    service="checkout",
    method="GET"
  }[5m])
)
```

Cross-checking observation counts helps spot instances receiving traffic without exporting expected histograms. Distinguish an instance receiving no requests from a registry lacking histogram configuration.

## 9. Verifying statistics after configuring Micrometer

A useful verification procedure:

1. **Check build and runtime configuration.** Confirm the application has the right Prometheus registry and compatible Micrometer versions.
2. **Check internal meter names.** Ensure Spring Boot config or builders apply to the intended meter.
3. **Check the export endpoint.** Open `/actuator/prometheus` and look for `_bucket`, `_sum`, and `_count` series.
4. **Check the `le` label.** Confirm expected finite boundaries and the `+Inf` bucket exist.
5. **Check each instance.** Compare bucket sets and tag schemas across replicas.
6. **Run the percentile query.** Verify `histogram_quantile()` returns data with the right unit.
7. **Compare against SLOs.** Verify the threshold compliance ratio using buckets against service requirements.
8. **Monitor cardinality.** Evaluate time series count after enabling histograms.

An endpoint showing the following series indicates classic histograms are being exported:

```text
http_server_requests_seconds_bucket{le="0.1", ...}
http_server_requests_seconds_bucket{le="0.3", ...}
http_server_requests_seconds_bucket{le="0.5", ...}
http_server_requests_seconds_bucket{le="+Inf", ...}
http_server_requests_seconds_sum{...}
http_server_requests_seconds_count{...}
```

If only `_sum` and `_count` appear without `_bucket`, check whether histograms are enabled for that meter, whether the registry supports the configuration in use, and whether the meter matches the configured name.

## 10. Choosing an appropriate rate window

Queries commonly use `rate(...[5m])`, yet the window must match scrape frequency and traffic volume.

- Too short a window can lack samples or produce wildly fluctuating percentiles.
- A long window smooths data but reacts slowly to new incidents.
- With low traffic, few observations make p95/p99 unstable.
- When comparing services or versions, use consistent windows and aggregation methods.

Percentiles from a histogram reflect the distribution within the query window. A 5-minute p95 can differ substantially from a 1-hour p95 because the two windows contain different sets of requests.

For SLO alerts, consider both latency and request volume. A fluctuating p99 over a handful of requests does not mean the same thing as p99 over thousands of requests. You can add traffic conditions or use a longer window to reduce noise.

## 11. Histograms and client-side percentiles do not replace each other

| Characteristic | Client-side percentiles | Histogram buckets |
|---|---|---|
| Micrometer config | `publishPercentiles(...)` | `publishPercentileHistogram()` or SLO buckets |
| Computed at | Inside each instance | Backend |
| Exported data | Local quantile values | Counts per bucket |
| Multi-instance aggregation | Cannot combine quantiles accurately | Can sum compatible buckets |
| SLO analysis by bucket threshold | Not direct | Yes |
| Cost | A few series per percentile | Many series per bucket and tag |

There is no need to enable both approaches without a clear requirement. For service-wide dashboards and SLOs, histograms usually provide better-suited data. Client-side percentiles can be helpful when viewing local quantiles of individual instances.

## 12. Cardinality and histogram cost

Every bucket is exported for each tag combination. If a meter has many tag combinations and many buckets, time series count can rise rapidly.

For example, a Timer with 20 buckets, 4 HTTP methods, 5 status groups, and 10 route templates can create thousands of time series when multiplying tag and bucket dimensions. Actual counts also depend on the registry and additional statistics.

To control cost:

- Only enable histograms for meters that genuinely need percentiles or SLOs.
- Use route templates instead of dynamic URLs.
- Do not use request IDs, user IDs, or exception messages as tags.
- Choose buckets around meaningful latency regions.
- Use the same bucket set across instances.
- Monitor time series count after rollouts.
- Consider disabling client-side percentiles if histograms already meet your needs.

## 13. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Averaging each instance's p95 | Percentiles are not additive | Sum histogram buckets then calculate percentile |
| Forgetting to keep the `le` label in PromQL | Quantile function loses bucket boundaries | Use `sum by (le, ...)` |
| Summing counters before calling rate | Instance counter resets can distort results | Call `rate` per series first, then `sum` |
| Buckets differ across instances | Boundaries do not represent the same observation ranges | Synchronize histogram/SLO configuration |
| Enabling histograms on only some replicas | Aggregated distribution misses data from other replicas | Deploy the same configuration across the group |
| Confusing p95 with maximum value | The remaining 5% tail can still be slower | Check p99, max, and traces when needed |
| Using too short a window with low traffic | Percentiles fluctuate and lack samples | Choose a suitable window and check observation counts |
| Using buckets with the wrong unit | SLO boundaries do not match measured values | Confirm Timer exports seconds and buckets use the same unit |
| Using histograms to store individual requests | Histograms only store distributions by bucket | Use logs/traces for individual requests |

## 14. Checklist before deploying service-wide percentiles

- [ ] Confirm the metric is a classic histogram with `_bucket`, `_sum`, `_count` series.
- [ ] Confirm buckets have the `le` label and the `+Inf` bucket.
- [ ] Enable histograms or SLO buckets for the right meter in Micrometer.
- [ ] Align metric name, meter type, unit, and bucket boundaries across instances.
- [ ] Align tag keys and the meaning of each tag.
- [ ] Confirm all instances to be aggregated export buckets.
- [ ] Use `rate(bucket[window])` before aggregating.
- [ ] Keep `le` in `sum by (...)` before `histogram_quantile()`.
- [ ] Do not average local percentiles to infer system-wide percentiles.
- [ ] Use exact threshold buckets if calculating SLO compliance ratios.
- [ ] Choose a query window suited to scrape interval and traffic.
- [ ] Check cardinality and storage cost after enabling histograms.

Prometheus calculates percentiles from histograms by aggregating counts at corresponding buckets and then estimating quantiles over the combined distribution. With Micrometer, it is essential that all instances export the same metric, unit, tag schema, and bucket boundaries. Inspect actual `_bucket` data before deploying dashboards or alerts; a syntactically valid query can still yield wrong results if statistical configurations across instances are incompatible.

## References

- [Prometheus Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — buckets, `histogram_quantile()`, and histogram aggregatability.
- [Prometheus histogram_quantile()](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile) — syntax and quantile estimation behavior.
- [Micrometer Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) — configuring histograms, percentiles, and SLO buckets.
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — Timer histograms and duration distributions.
