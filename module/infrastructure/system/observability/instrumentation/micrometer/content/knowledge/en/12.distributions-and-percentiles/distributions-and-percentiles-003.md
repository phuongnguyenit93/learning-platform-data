# publishPercentileHistogram to Publish Data for Backend Percentile Computation

Micrometer can publish the distribution of `Timer` and `DistributionSummary` meters as a histogram so the monitoring system can compute percentiles on the receiving side. With Prometheus, the application enables `publishPercentileHistogram()` to export buckets; PromQL uses `histogram_quantile()` to calculate p50, p95, or p99 from those buckets.

The strength of this approach is that buckets can be aggregated across multiple tags or multiple instances before computing percentiles. For example, you can compute p95 for all requests across a service cluster by summing each instance's buckets and then calling `histogram_quantile()`. This is an important difference from percentiles computed individually inside each instance via `publishPercentiles()`: individual percentiles cannot be summed or averaged to produce an accurate percentile for the entire cluster.

Histograms add extra time series and storage cost. Therefore, you should choose which meters to publish, bound the value range, add meaningful SLO buckets, and control tag cardinality.

## 1. What question do percentiles answer?

A percentile describes the position of a value within an observation distribution. For request duration:

- p50 is the median: roughly half of requests have a duration less than or equal to this value.
- p95 is the threshold at or below which roughly 95% of requests fall.
- p99 reveals the slower tail of the distribution, where rare requests can still noticeably impact user experience.

For example, if the p95 of request duration is 800 ms, it can be interpreted that roughly 95% of observations in the window under consideration had a duration not exceeding approximately 800 ms. This is an estimate from histogram data, not a guarantee that every request finishes within 800 ms.

Percentiles are useful because averages can mask the tail. Suppose most requests finish in 50 ms while a small group takes several seconds. The average may still look quite low while users experience very slow responses. p95 and p99 help surface that situation.

Percentiles are always tied to a set of observations and a specific time span. When viewing p95 on a dashboard, you need to know whether it is the p95 of the last 5 minutes, 1 hour, or the entire retention period.

## 2. Two ways to publish percentiles in Micrometer

`Timer` and `DistributionSummary` support two primary ways to observe percentiles:

| Approach | Where percentiles are computed | Aggregable across instances/tags? | Usage |
|---|---|---|---|
| `publishPercentiles(...)` | Inside the application | No | Micrometer computes percentiles for each meter ID and exports percentile values |
| `publishPercentileHistogram()` | Receiving system side | Yes, by aggregating buckets before computing | Micrometer exports histogram buckets so Prometheus or a compatible backend computes percentiles |

### Application-computed percentiles

Example:

~~~java
Timer.builder("http.server.requests")
        .publishPercentiles(0.50, 0.95, 0.99)
        .register(registry);
~~~

Micrometer computes the requested percentiles in the application and publishes them alongside the meter identifier. This can be useful for backends that do not support computing percentiles from histograms.

However, each meter ID has its own result. If each instance exports its own p95, you cannot sum instance p95s or average them to derive the cluster-wide p95. Percentiles are not additive quantities.

### Histograms for backend-computed percentiles

Example:

~~~java
Timer.builder("http.server.requests")
        .publishPercentileHistogram()
        .register(registry);
~~~

Micrometer exports histogram buckets suited for backends that support aggregable percentiles. Prometheus can sum buckets across time series and then use `histogram_quantile()` to compute percentiles of the aggregated dataset.

If the backend does not support aggregable percentile histograms, `publishPercentileHistogram()` does not produce a histogram for that backend. Check the capabilities of your registry and receiving system before enabling this setting.

With Prometheus and Atlas, backend-computed histograms are usually the right choice when percentiles need to be computed after aggregating across multiple dimensions. There is no need to also enable client-side percentiles if histograms already meet the requirement; besides redundancy, the two data formats aggregate differently. Prometheus Java Client 1.x also does not support exporting both formats simultaneously under the same metric name.

## 3. How do histogram buckets work?

A histogram divides the value domain into intervals with defined boundaries, called buckets. Each bucket indicates how many observations fall at or below the corresponding boundary in Prometheus's cumulative histogram format.

Example duration histogram with boundaries at 100 ms, 300 ms, 1 second, and infinity:

| `le` Bucket | Cumulative observations |
|---|---:|
| 0.1 seconds | 120 |
| 0.3 seconds | 260 |
| 1 second | 295 |
| +Inf | 300 |

Interpretation:

- 120 observations had a duration not exceeding 100 ms.
- 260 observations had a duration not exceeding 300 ms, including the 120 observations from the previous bucket.
- 295 observations had a duration not exceeding 1 second.
- There are 300 observations in total; the remaining 5 observations are greater than 1 second.

Prometheus buckets are cumulative. The number of observations strictly within the 100–300 ms interval is calculated as the difference between the `le="0.3"` bucket and the `le="0.1"` bucket—140 in this example.

The `+Inf` bucket includes all observations and ensures the total observation count in the histogram matches `count`. Bucket boundaries determine the granularity available to the receiving system for estimating percentiles. The histogram does not retain the exact duration of individual requests.

## 4. Enabling publishPercentileHistogram for Timer

`Timer` is suitable for measuring request durations, service calls, queries, or completed operations. You can enable histograms and add SLO buckets:

~~~java
Timer requestTimer = Timer.builder("http.server.requests")
        .description("HTTP request duration")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1)
        )
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(10))
        .register(registry);

requestTimer.record(() -> controller.handle(request));
~~~

Configuration meaning:

- `publishPercentileHistogram()` instructs Micrometer to publish buckets so the backend can compute aggregable percentiles.
- `serviceLevelObjectives(...)` adds bucket boundaries important to operational goals.
- `minimumExpectedValue(...)` and `maximumExpectedValue(...)` bound the range of buckets generated for the percentile histogram and affect the accuracy and memory of the internal histogram.

With `Timer`, SLO and min/max values use the `Duration` type so units in code are easy to read. The registry converts durations to the backend's base unit; Prometheus typically represents durations in seconds.

Do not set max too wide if most requests only last a few hundred milliseconds. An overly large bucket range can increase bucket counts and memory without adding much value to operational questions.

## 5. Enabling histograms for DistributionSummary

`DistributionSummary` measures the distribution of a non-time numeric quantity, such as payload size, records per batch, or bytes processed.

~~~java
DistributionSummary payloadSize = DistributionSummary
        .builder("http.request.payload.size")
        .description("HTTP request payload size")
        .baseUnit("bytes")
        .publishPercentileHistogram()
        .serviceLevelObjectives(1_024.0, 10_240.0, 102_400.0)
        .minimumExpectedValue(1.0)
        .maximumExpectedValue(1_000_000.0)
        .register(registry);

payloadSize.record(requestBody.length);
~~~

With `DistributionSummary`, SLO and min/max values are numeric values in the unit of the quantity recorded by the application. In this example, the boundaries are in bytes because the meter declares `baseUnit` as `bytes`.

Do not let `DistributionSummary` publish the entire default bucket range if the quantity has a small, known range. Micrometer documentation recommends bounding minimum and maximum expected values when enabling percentile histograms for `DistributionSummary`, because a summary's default configuration lacks these two bounds and can generate the entire predefined bucket set.

## 6. Choosing minimumExpectedValue and maximumExpectedValue

Micrometer uses a predefined set of histogram boundaries for percentile histograms. `minimumExpectedValue` and `maximumExpectedValue` select the subset of boundaries within the range to observe. These two values also affect the range and memory footprint of the `HdrHistogram` used internally.

For `Timer`, current default Micrometer configuration bounds the range to roughly 1 ms to 1 minute. The generator has 276 potential buckets; after clamping to the Timer's default range, there are 73 buckets per tag combination. Exact numbers may depend on version and configuration.

For `DistributionSummary`, without bounding min/max, the histogram can use all 276 potential buckets. Choose a range suited to real data and monitored goals.

Selection workflow:

1. Inspect the actual distribution or make a reasonable estimate of minimum and maximum values.
2. Identify operationally meaningful thresholds, such as 100 ms, 300 ms, or 1 second durations.
3. Choose a min/max range covering most observations needing analysis.
4. Inspect the number of buckets and time series exported.
5. Adjust as the actual distribution shifts or when dashboards require different resolution.

Min/max are configurations for distribution statistics and buckets, not business data validation. Do not use them in place of input validation. Check the behavior of your registry for out-of-range values before interpreting data at the boundaries.

## 7. Adding SLO buckets with serviceLevelObjectives

Default buckets are designed to support percentile estimation across a value range. However, operations often have specific thresholds that need direct measurement, such as:

- 95% of requests must complete within 300 ms.
- 99% of requests must complete within 1 second.
- Typical payloads must not exceed 100 KB.

`serviceLevelObjectives(...)` adds histogram boundaries at these thresholds:

~~~java
Timer.builder("checkout.duration")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1)
        )
        .register(registry);
~~~

When used alongside a percentile histogram on a backend supporting aggregable percentiles, the SLO boundaries are added to the bucket set generated by Micrometer. On backends that do not support aggregable percentile histograms, SLO configuration can still export a histogram consisting solely of the SLO boundaries.

SLO buckets are useful for calculating the ratio of observations falling below a threshold. For example, the `le="0.3"` bucket tells how many requests had a duration not exceeding 300 ms. From there, you can compute the compliance rate directly without estimating a percentile.

Do not add too many closely spaced boundaries without corresponding operational questions. Every additional bucket increases exported and stored data.

## 8. Computing percentiles in Prometheus with histogram_quantile

When the `http.server.requests` Timer enables a percentile histogram, Prometheus typically receives bucket time series named similarly to `http_server_requests_seconds_bucket`. The exact name depends on the naming convention and Prometheus registry version; inspect the scrape endpoint.

### p95 of all requests

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Steps:

1. `rate(...[5m])` computes the rate of increase for each bucket over 5 minutes.
2. `sum by (le)` sums corresponding buckets across instances and tag dimensions.
3. `histogram_quantile(0.95, ...)` estimates p95 from the aggregated histogram.

The `le` label must be kept in the aggregation so Prometheus can distinguish bucket boundaries. Dropping `le` removes the structure needed to calculate quantiles.

### p99 by HTTP method

~~~promql
histogram_quantile(
  0.99,
  sum by (le, method) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

This query preserves `method` to calculate separate percentiles for GET, POST, or other methods while summing data across instances. Retain only the dimensions actually needed for comparison; do not group by request ID or URLs containing dynamic values.

### p50 and p95

Multiple queries can be built from the same histogram:

~~~promql
histogram_quantile(
  0.50,
  sum by (le) (rate(http_server_requests_seconds_bucket[5m]))
)
~~~

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (rate(http_server_requests_seconds_bucket[5m]))
)
~~~

p50 reflects the center of the distribution; p95 helps observe the slower tail. Comparing both helps identify situations where most requests are fast while a small group experiences high latency.

## 9. Aggregating buckets before computing percentiles

Percentiles are not additive values. If three instances have p95 values of 100 ms, 300 ms, and 500 ms respectively, you cannot average those three values to derive the system-wide p95.

Histograms solve this by summing observation counts in matching buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

This is the correct order: compute the rate on each bucket series, sum series sharing the same boundary, and then compute the percentile. Do not compute per-instance percentiles and then sum or average those percentiles.

If percentiles per service are needed:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Keeping `service` in the grouping separates results by service, while `le` preserves the histogram structure. Ensure every series shares the same unit definition and bucket boundaries before summing.

## 10. Computing SLO compliance ratio directly from buckets

If there is a 300 ms SLO, the `le="0.3"` bucket of a Timer represents the number of observations with a duration not exceeding 300 ms in Prometheus's seconds representation.

Ratio of requests completing within 300 ms:

~~~promql
sum(rate(http_server_requests_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
~~~

To display a percentage, multiply the result by 100. The result indicates the ratio of requests below the 300 ms threshold within the 5-minute window.

The ratio of requests exceeding the threshold can be computed as:

~~~promql
1 -
(
  sum(rate(http_server_requests_seconds_bucket{le="0.3"}[5m]))
  /
  sum(rate(http_server_requests_seconds_count[5m]))
)
~~~

When the denominator is 0, there were no requests in the window; dashboards and alerts must handle this case according to system policy. Do not interpret "no data" as 0% or 100% compliance without an explicit policy.

SLO buckets also avoid relying solely on p95. If the formal target is 95% of requests under 300 ms, the ratio of observations below the threshold directly shows compliance with the goal.

## 11. Reading count, sum, and throughput alongside histograms

Histograms are not just for percentiles. `Timer` also exports `count` and `sum` to observe traffic volume and average duration.

Requests per second:

~~~promql
sum(rate(http_server_requests_seconds_count[5m]))
~~~

Average duration:

~~~promql
sum(rate(http_server_requests_seconds_sum[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
~~~

p95 percentile:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (rate(http_server_requests_seconds_bucket[5m]))
)
~~~

Placing throughput, average, and p95 side by side gives a clearer picture of health. For example, a sharp increase in throughput accompanied by rising p95 may indicate high system load or a slow external dependency. A stable average while p99 rises may indicate that only a subset of requests is affected.

For `Timer`, Prometheus typically exports `_seconds_count`, `_seconds_sum`, and `_seconds_max`; enabling a percentile histogram adds the `_seconds_bucket` series. Exact names and output details depend on the registry implementation, so check the scrape output of the running version.

## 12. Configuring histograms via Spring Boot

When using Spring Boot Actuator and a compatible registry, histograms can be configured by meter name via application properties:

~~~properties
management.metrics.distribution.percentiles-histogram.http.server.requests=true
management.metrics.distribution.slo.http.server.requests=100ms,300ms,1s
management.metrics.distribution.minimum-expected-value.http.server.requests=1ms
management.metrics.distribution.maximum-expected-value.http.server.requests=10s
~~~

These properties respectively enable the percentile histogram, add SLO boundaries, and bound the expected value range for the `http.server.requests` Timer. Verify the Spring Boot version in use and the corresponding configuration syntax before applying.

You can configure directly in code with the builder when a single component owns the meter. Configuring via properties or `MeterFilter` is useful when applying rules to meters created by shared libraries without modifying library code.

Do not enable histograms indiscriminately for every meter without evaluating cost. Start with a few critical Timers such as HTTP requests, database queries, or external dependency calls, then expand as needed.

## 13. Cardinality cost and bucket count

Each histogram bucket typically becomes a separate time series for each tag combination and each instance. Time series count grows with:

- The number of meters configured with histograms.
- The number of buckets exported per meter.
- The number of tag combinations.
- The number of instances or replicas.
- Additional count, sum, max, and metadata series.

For example, a Timer with 73 buckets, 10 tag combinations, and 20 instances can produce around 14,600 bucket series, not counting count, sum, max, and other series. If a tag has thousands of values, the series count escalates rapidly.

Control measures:

1. Enable percentile histograms only on meters with a clear need for percentiles.
2. Bound min/max based on the distribution and monitored thresholds.
3. Choose a few meaningful SLO boundaries instead of adding excessive buckets.
4. Keep tags low-cardinality, such as method, outcome, or service group.
5. Do not use user ID, request ID, trace ID, order ID, or full URLs as metric tags.
6. Evaluate time series counts in a staging environment after enabling histograms.

Do not seek very high histogram resolution at any cost. Buckets tailored to operational questions are usually more useful than a dense histogram that goes unused in dashboards or alerts.

## 14. Choosing buckets for observability goals

There is no single optimal bucket set for every application. Choose buckets based on the distribution and thresholds the operations team needs to understand.

For request duration:

| Goal | Example boundaries |
|---|---|
| Identify very fast requests | 50 ms, 100 ms |
| Track interactive thresholds | 300 ms, 500 ms |
| Monitor slow requests | 1 s, 2 s, 5 s |
| Identify timeouts or alert thresholds | Near dependency timeouts or SLAs |

For payload size:

| Goal | Example boundaries |
|---|---|
| Small payloads | 1 KB, 5 KB |
| Typical payloads | 10 KB, 50 KB |
| Large payloads | 100 KB, 500 KB, 1 MB |

These are only examples. Gather real data, identify key regions, and tune buckets so percentiles or SLOs are estimated with sufficient utility.

If p95 often falls between two widely spaced buckets, resolution in that region is insufficient. You can add an SLO boundary near the monitored threshold or adjust min/max to retain more default buckets in that region.

## 15. Testing histogram configuration

Unit tests can verify that `Timer` and `DistributionSummary` still record count and sum accurately:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
Timer timer = Timer.builder("http.server.requests")
        .register(registry);

timer.record(250, TimeUnit.MILLISECONDS);
timer.record(500, TimeUnit.MILLISECONDS);

assertThat(timer.count()).isEqualTo(2);
assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(750.0);
~~~

This test verifies basic recording. It does not prove the backend will export histogram buckets.

With a Prometheus registry, include integration tests confirming buckets are exported:

~~~java
PrometheusMeterRegistry registry =
        new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

Timer.builder("http.server.requests")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300)
        )
        .register(registry)
        .record(250, TimeUnit.MILLISECONDS);

String scrape = registry.scrape();
assertThat(scrape).contains("http_server_requests_seconds_bucket");
~~~

Besides bucket presence, check:

- Expected SLO boundaries appear in the scrape output.
- Metric names and units match PromQL queries.
- Tags are exported accurately and contain no dynamic values.
- Histograms share the same set of tag keys across series of the same name.
- Time series growth stays within expected limits.
- `histogram_quantile` queries return reasonable values with sufficient samples.

If testing with `SimpleMeterRegistry`, do not assume it behaves like Prometheus for histogram export. Use a registry supporting aggregable percentile histograms when testing exporters.

## 16. Common pitfalls

**Enabling publishPercentiles and then summing percentiles across instances.** Application-computed percentiles are not additive. Use percentile histograms and aggregate buckets before computing quantiles.

**Enabling publishPercentileHistogram when the backend does not support it.** Not every registry exports aggregable histograms. Verify backend support and scrape output.

**Computing histogram_quantile after dropping the le label.** The `le` label defines bucket boundaries. Keep this label in the aggregation.

**Computing per-instance percentiles and then averaging them.** That does not yield the cluster-wide percentile. Sum the rate of each bucket first, then compute the percentile.

**Not bounding the DistributionSummary range.** The histogram may generate the entire set of potential buckets. Choose min/max based on the actual data range.

**Enabling histograms on every meter.** Buckets multiplied by tag cardinality and instance count sharply increase time series counts. Enable only on meters that need it.

**Confusing SLO buckets with percentiles.** SLO buckets tell how many observations fall below a defined threshold; percentiles are estimated values at a position in the distribution. Both complement each other.

**Using SLO boundaries with the wrong unit.** `Timer` uses `Duration` in code and usually exports seconds in Prometheus; `DistributionSummary` uses values in the quantity's base unit. Verify units before writing queries.

## 17. Implementation checklist

Before enabling `publishPercentileHistogram()`, verify:

- [ ] The meter is a `Timer` or `DistributionSummary` with a specific percentile question.
- [ ] The backend supports aggregable histograms.
- [ ] Chosen appropriately between client-side percentiles and backend-computed histograms.
- [ ] Identified the SLO boundaries to monitor.
- [ ] Min/max cover the actual value range without creating unnecessary buckets.
- [ ] PromQL queries retain the `le` label and compute `rate` on each bucket before aggregating.
- [ ] Tags have low cardinality and consistent tag key sets.
- [ ] Inspected time series count and scrape output.
- [ ] Dashboards distinguish percentiles, throughput, average, and SLO compliance rate.
- [ ] Tested against the real registry/exporter rather than only `SimpleMeterRegistry`.

## 18. Conclusion

`publishPercentileHistogram()` instructs Micrometer to publish histogram buckets so the receiving system computes percentiles from aggregated data. With Prometheus, use `histogram_quantile()` after computing `rate` on each bucket and summing by the `le` label. This enables calculating p95 or p99 cluster-wide and across chosen tag dimensions.

Distinguish backend-computed histograms from client-side `publishPercentiles()`, select meaningful SLO boundaries, bound min/max, and control cardinality. Histograms offer visibility into the tail and stronger aggregation capabilities, though each bucket adds exported and stored data. Purposeful configuration and scrape-output testing keep percentiles aligned with operational goals at a reasonable cost.
