# Client-side percentiles vs. server-side histogram quantiles

When monitoring the latency of a Spring Boot application, the average value usually does not tell you what the slowest group of users is experiencing. Percentiles let you observe the tail of a distribution: p95 describes a threshold below or equal to which roughly 95% of measurements fall. However, a number labeled p95 does not by itself tell you where it was computed, from which instances, or over what time window.

In Spring Boot Actuator, Micrometer records measurements using `Timer` or `DistributionSummary`, then forwards them to the configured registry. Two key choices are exporting percentiles computed directly inside the application process and exporting histogram buckets so the monitoring system can compute percentiles. They serve different needs, especially when an application runs across multiple replicas, has multiple endpoints, and needs SLO tracking.

## 1. Learning outcomes

After this lesson, you can:

- Explain why per-instance p95 values cannot be summed or averaged to produce a service-wide p95.
- Distinguish the data exported by `publishPercentiles(...)` and `publishPercentileHistogram()`.
- Configure latency distributions for Spring Boot metrics via Actuator and Micrometer.
- Use buckets with matching boundaries to compute percentiles across a group of instances using PromQL.
- Choose the measurement approach suited to your dashboards, alerts, and storage costs.

The examples focus on HTTP latency. The same reasoning applies to business processing duration or payload size, though units, metric names, and measurement types must be adjusted for the actual metric.

## 2. A percentile is a threshold of a distribution

Suppose we have 100 request latencies in an observation interval. After sorting them from smallest to largest, p95 sits near the 95th position. A useful way to state this is: roughly 95% of requests in the examined set have a latency no greater than p95; the remaining ~5% are slower. When many values are equal or when interpolation is used, the proportion at the threshold is not necessarily exactly 95%.

Three factors must always accompany a percentile value:

1. **Measurement set:** which requests are included, such as a URI, an HTTP method, and a service.
2. **Aggregation scope:** a single instance, all replicas, or a deployment region.
3. **Window:** data from the last five minutes, one hour, or an application-side sliding window mechanism.

For example, the following two statements are not equivalent:

- The p95 of `GET /orders/{id}` requests on instance A in the application's observation window is 180 ms.
- The p95 of all `GET /orders/{id}` requests across all instances over the last five minutes is 240 ms.

A percentile is also not the ratio of requests meeting a known threshold. "p95 under 300 ms" and "at least 95% of requests under 300 ms" are related, but to compute the exact ratio meeting a 300 ms threshold from a histogram, you should place a bucket right at 300 ms and divide the bucket count by the total request count. This avoids inferring backward from an interpolated percentile.

## 3. How does data flow through Actuator and Micrometer?

A typical observation flow looks like this:

```text
HTTP Request
    |
    v
Micrometer Timer in Spring Boot application
    |
    +--> compute local percentiles --> export one value per quantile
    |
    +--> record counts into buckets --> export histogram
                                      |
                                      v
                              Prometheus scrapes
                                      |
                                      v
                      aggregate buckets and compute percentile
```

Actuator provides the integration mechanism and management endpoints; Micrometer handles the meter model and export to monitoring systems. When a Prometheus registry is present, the `/actuator/prometheus` endpoint is the scrape source. The `/actuator/metrics` endpoint is useful for exploring meter names and tags inside the application, but it does not replace checking the actual histogram data exported to Prometheus.

Client-side percentiles and histogram buckets can coexist in configuration. However, the data types accepted by the backend and how the registry represents them may restrict simultaneous export. Therefore, the following configurations are presented as two separate options. Before relying on a series in a dashboard, always inspect the actual scrape output and verify the registry in use.

## 4. Client-side percentiles

### 4.1. Mechanism

When client-side percentiles are enabled, Micrometer maintains a distribution structure for each registered meter. For tagged meters, each combination of tag values creates an independent measurement series. If a metric has `uri`, `method`, and `status` tags, p95 for `GET /orders/{id}` returning `200` is computed separately from p95 for the same URI returning `500`.

The application estimates the configured quantiles, such as 0.5, 0.95, and 0.99, and exports the resulting values. It does not store every request in an unbounded list. How the distribution is maintained, its accuracy, and its window depend on Micrometer and registry configuration.

Example configuration for the default HTTP meter:

```yaml
management:
  metrics:
    distribution:
      percentiles:
        http.server.requests: 0.5,0.95,0.99
```

Example of creating a conceptually equivalent business timer:

```java
Timer timer = Timer.builder("orders.processing")
        .description("Time spent processing an order")
        .tag("operation", "submit")
        .publishPercentiles(0.5, 0.95, 0.99)
        .register(meterRegistry);

timer.record(() -> orderService.submit(order));
```

Choose only one place to manage distribution configuration for the same meter to avoid confusing overlaps between Java code and external configuration. The snippet assumes `meterRegistry`, `orderService`, and `order` already exist in the application context.

### 4.2. Advantages

- Lets you directly observe chosen percentiles per instance and tag combination.
- Useful when the backend does not support computing percentiles from histograms.
- Helpful for spotting a single replica whose latency diverges from the remaining replicas.

### 4.3. Limitations

- Each value is the result of a local distribution. It does not contain enough information to reconstruct the original distribution.
- To observe an unexported quantile, such as p97, you typically must change configuration and collect new data.
- The application-side computation window does not automatically become the monitoring query window.
- The application must allocate memory and CPU cycles to maintain distribution structures for every meter and tag combination.

In Prometheus's summary export model, you may see a sample labeled like `quantile="0.95"`. Naming and export capability depend on the registry; always use the exact data being scraped. Do not apply `rate()` to a quantile value because it is a latency threshold, not a cumulative counter.

## 5. Why can't you average per-instance p95 values?

Consider two instances over the same time interval, using the nearest-rank convention for illustration:

| Instance | Request count | Latency distribution | Local p95 |
|---|---:|---|---:|
| A | 1,000 | All 1,000 requests take 10 ms | 10 ms |
| B | 10 | All 10 requests take 1,000 ms | 1,000 ms |

If we average the two p95 values, we get:

```text
(10 + 1.000) / 2 = 505 ms
```

Yet the entire service handled 1,010 requests, of which 1,000 took only 10 ms. Under the convention used, the p95 position is `ceil(0.95 × 1,010) = 960`; the element at this position is still 10 ms. The service-wide p95 is therefore 10 ms, not 505 ms.

Taking a weighted average by request count does not solve the problem either:

```text
(1.000 × 10 + 10 × 1.000) / 1.010 ≈ 19,8 ms
```

The value 19.8 ms is still not the p95 of the combined set. Weights only tell you observation counts; they do not provide the position of individual measurements across the combined distribution.

Similarly:

```text
max(per-instance p95)
```

is the "maximum local p95," which is useful for spotting a slow instance, but does not mean "service-wide p95." You should not relabel a dashboard panel of this calculation as "service p95."

Beyond aggregating across instances, aggregating percentiles across time intervals has similar limitations. Averaging per-minute p95 values does not produce the p95 for the whole hour. To compute over an aggregated set, you need mergeable distribution data or the original measurements.

## 6. Server-side histogram quantiles in the monitoring system

### 6.1. The application exports buckets, not a p95 conclusion

A histogram divides the value axis into intervals using a set of boundaries. With Prometheus classic histograms, each bucket carries an `le` label indicating the number of observations **less than or equal to** that boundary. Buckets are exported cumulatively.

Illustrative example for one instance:

```text
http_server_requests_seconds_bucket{le="0.1",...}  800
http_server_requests_seconds_bucket{le="0.3",...}  950
http_server_requests_seconds_bucket{le="1.0",...}  995
http_server_requests_seconds_bucket{le="+Inf",...} 1000
http_server_requests_seconds_count{...}           1000
http_server_requests_seconds_sum{...}            180.0
```

Metric names are normalized for Prometheus; `...` indicates omitted labels, not valid scrape syntax to copy verbatim. For this timing metric, boundaries and total duration are in seconds.

The `le="0.3"` bucket already includes the 800 requests in `le="0.1"`. Do not sum all bucket values together to find total requests. The `+Inf` bucket or the `_count` series gives the total observation count.

In practice, cumulative counters increase from meter creation and can reset when the process restarts. To compute distributions over a query window, Prometheus applies `rate()` or `increase()` to each series before aggregating.

### 6.2. Why can buckets be aggregated?

Suppose two instances share boundaries at 100 ms, 300 ms, and 1,000 ms. The service's count of requests taking no more than 300 ms equals the count of requests taking no more than 300 ms on instance A plus the corresponding count on instance B. This additivity applies at every bucket boundary.

Therefore, you can do:

```text
Buckets of A + buckets of B + ...
                  |
                  v
       Aggregated histogram distribution
                  |
                  v
            Estimate p95
```

The critical requirement is that the summed series must measure the same quantity, in the same units, with compatible boundary sets. For instance, an incomplete rollout with differing bucket configurations across replicas can cause summing by `le` to no longer represent the same observation set at every boundary.

A histogram is still an approximate representation. The system knows which bucket a request fell into, but not its exact position within that bucket. Percentile accuracy therefore depends heavily on bucket width around the region of interest.

## 7. Configuring histograms with Spring Boot Actuator

The examples below assume the application already includes Spring Boot Actuator and a Prometheus registry compatible with the Spring Boot version in use. The application already has a scrape path and appropriate access controls for management endpoints.

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      minimum-expected-value:
        http.server.requests: 1ms
      maximum-expected-value:
        http.server.requests: 5s
      slo:
        http.server.requests: 100ms,300ms,1s
```

Meaning of each setting:

| Setting | Role |
|---|---|
| `percentiles-histogram` | Requests exporting a histogram for the selected meter when supported by the registry. |
| `minimum-expected-value` | Helps bound the generated bucket range according to the expected value range. |
| `maximum-expected-value` | Helps control bucket range and histogram cost. |
| `slo` | Adds business boundaries to measure, such as 300 ms. |

`minimum-expected-value` and `maximum-expected-value` are not HTTP timeouts. They do not cancel requests when exceeded and do not replace client or server timeout policies. Out-of-range observations must still be understood through the registry's recording and export mechanics; with classic histograms, the `+Inf` bucket still represents the total observation count. If many requests exceed the largest finite bound, tail estimation accuracy degrades.

Configuring a business meter in Java:

```java
Timer timer = Timer.builder("orders.processing")
        .description("Time spent processing an order")
        .tag("operation", "submit")
        .publishPercentileHistogram()
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(5))
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
        .register(meterRegistry);
```

The types used in the example are `io.micrometer.core.instrument.Timer` and `java.time.Duration`. Choose a meaningful business meter name and tags with a bounded set of values; do not use an order ID as a tag.

If you only need to check the pass rate against a few SLO thresholds, buckets at those business thresholds may already be sufficient for that goal. If dashboards need to support multiple percentiles and inspect distribution shape, a suitably wider bucket range is needed. Declaring an SLO threshold does not automatically create alerts, enforce timeouts, or prove the service meets the objective.

## 8. Computing percentiles with PromQL

Examples in this section use **classic histograms**, which have `_bucket` series and the `le` label. Native histograms have a different representation and query pattern; do not mix the two forms in the same formula without verifying what the backend actually stores.

### 8.1. P95 per route group

```promql
histogram_quantile(
  0.95,
  sum by (le, uri, method) (
    rate(http_server_requests_seconds_bucket{job="orders-api"}[5m])
  )
)
```

How to read it:

1. `rate(...[5m])` estimates the rate of increase of each bucket over the last five minutes and handles counter resets per series.
2. `sum by (le, uri, method)` aggregates away other labels, including instance, to build a histogram for each `uri`, `method` pair in the selected job.
3. `histogram_quantile(0.95, ...)` estimates p95 on that histogram.

Keeping `le` when aggregating classic histograms is mandatory. If `le` is dropped, bucket boundaries disappear and the function no longer has enough information to compute a valid quantile.

This example intentionally aggregates across all `status` and `outcome` values. If the question is "latency of successful requests," you must add a filter or preserve the appropriate label. Failed requests can finish very quickly and make overall percentiles look better even as real user experience worsens.

Label names `job`, `uri`, `method` must match actual data. The `job` label is determined by scrape configuration; never assume it automatically equals the application name. In systems with multiple clusters or environments, add filters or preserve those labels to avoid merging unintended scopes.

### 8.2. P95 across all service requests

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{job="orders-api"}[5m])
  )
)
```

This query merges URIs and methods together. It answers questions about the service's overall request set, but can mask a slow endpoint with low traffic volume. An operations dashboard typically needs both service-level and route-level views, with chart titles clearly stating the scope.

### 8.3. Ratio of requests within 300 ms

If a bucket is configured at 300 ms and exported data carries the `le="0.3"` label:

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="orders-api",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

The numerator is requests per second meeting the threshold; the denominator is total requests per second. Both sides must use the same filters, window, and aggregation scope. If `uri` and `method` are preserved in the numerator, they must also be preserved in the denominator.

How numeric boundaries are formatted in the `le` label can depend on scrape data and normalization by the monitoring system. Check the actual label before hardcoding the `"0.3"` string in a query.

For the selected request set, this ratio only needs the count at the 300 ms boundary, so no intra-bucket latency interpolation is involved. If there is no bucket at 300 ms, do not take a 500 ms bucket and label it as the ratio of requests meeting 300 ms.

## 9. Error margins: the same "p95" is not necessarily identical

Suppose true p95 falls between 300 ms and 1 second, while the histogram only has two finite bounds enclosing that range. The backend knows the request count in that interval and must estimate where the percentile sits inside it. For classic histograms, interpolation assumes a distribution inside the bucket; real data may cluster tightly near one edge of the interval.

Adding boundaries near thresholds you care about, such as 300 ms, 400 ms, and 500 ms, generally reduces uncertainty in that region. The trade-off is more buckets, more series, and more data to scrape, store, and query.

Client-side percentiles are also estimates with their own error margins. Do not conclude that application-side percentiles are always exact while histogram percentiles are always wrong, or vice versa. Isolate the sources of divergence:

- Are both sides examining the same request set and the same labels?
- Is one side computed on a single instance while the other aggregates multiple replicas?
- Are the local window and the `[5m]` window comparable in time?
- Are there scrape delays, data gaps, or recently restarted instances?
- Are bucket boundaries around the target percentile sufficiently granular?

Under low traffic, p99 can be determined by very few requests. A small shift in observations can swing the chart sharply. Place percentiles alongside request volume and error rate instead of judging service quality from an isolated p99 curve.

## 10. Computation windows and observation timing

### Client-side percentiles

Micrometer client-side percentiles typically have time-windowed behavior. Distribution settings such as expiry duration and buffer count affect how long the measurement structure retains information; exact defaults must be checked against the application's configuration and registry. Do not interpret it as a cumulative percentile since JVM startup.

If Prometheus scrapes a local p95 value repeatedly and then applies `avg_over_time(...[5m])`, the result is the average of p95 samples over five minutes. It still does not become the p95 of all requests in those five minutes.

### Server-side histogram quantiles

Classic histograms export cumulative counters. When querying `rate(bucket[5m])`, the five-minute window is chosen at query time. You can switch it to 15 minutes without requiring the application to compute a new quantile, provided historical data is still retained with enough scrape samples.

Short windows reveal rapid spikes quickly but are noisy when traffic or sample counts are low. Long windows are smoother but can dilute a brief slowdown. Pick a window matching the operational question and display it clearly on the dashboard. When alerting on percentiles, check for sufficient traffic so a handful of rare requests are not interpreted as representative of the whole service.

## 11. Cost and cardinality

Histograms multiply series count by bucket count and tag combinations. Client-side percentiles multiply series count by exported quantile count and tag combinations, while also requiring resources to maintain distributions inside the application. You cannot compare total cost from a single p95 number on a dashboard.

Example estimate for a classic histogram:

```text
30 routes × 2 methods × 4 statuses × 8 instances
= 1,920 label combinations

If each combination exports 20 buckets:
1,920 × 20 = 38,400 bucket series
```

This number excludes `_sum`, `_count`, extra registry-specific series, and other environment labels. It is an illustrative estimate; actual combinations usually differ from the theoretical maximum product of all label sets.

To control cost:

- Enable distributions only for meters needed for concrete operational decisions.
- Use templated URIs like `/orders/{id}`, avoiding raw URIs carrying IDs or query strings.
- Never put user IDs, trace IDs, request IDs, or free-form error messages into metric tags.
- Set expected ranges and SLO thresholds based on real distributions and business requirements.
- Review generated series counts when scaling replicas or adding a new tag.

Metrics summarize trends and distributions. When you need to pinpoint the specific request causing latency, pair metrics with appropriate traces or logs rather than inflating tag cardinality to carry request identity.

## 12. Which approach fits which scenario?

| Need | Suitable approach | Reason |
|---|---|---|
| View per-instance p95 to spot an anomalous replica | Local percentiles or histogram preserving the instance label | Need to distinguish individual processes. |
| Compute p95 across multiple replicas | Histogram with compatible buckets | Distributions can be aggregated before computing the percentile. |
| Switch from p95 to p99 on historical data | Retained histogram with sufficient detail | The backend can compute another quantile from the same bucket set. |
| Verify 99% of requests are under 300 ms | SLO bucket at 300 ms plus total request count | Directly counts the portion meeting the threshold. |
| Backend does not support histogram quantiles | Client-side percentiles if supported by the registry | The application supplies the needed quantile results. |
| Observe average latency | Total duration divided by total request count | No need to approximate the average from percentiles. |

Even a single-instance application can benefit from histograms because of the ability to change windows and quantiles at query time. Conversely, a histogram with overly sparse buckets or uncontrolled cardinality may fail to serve observability goals well.

## 13. Hands-on observation exercise

This exercise describes an operational experiment and does not require adding an application test suite:

1. Pick a route with a stable URI template and clarify whether only successful requests or all requests are included in the measurement.
2. Under the client-side percentile option, configure p95 and p99; observe the actual data exported by the registry for each instance.
3. Under the histogram option, replace the distribution configuration with a histogram and the needed SLO thresholds, then restart following your environment's deployment workflow.
4. Inspect `/actuator/prometheus` from an authorized location; confirm buckets, `_count`, `_sum`, units, and expected labels are present.
5. Generate traffic with two latency tiers, then distribute traffic unevenly across replicas. Observe why the slow replica's p95 does not equal the service-wide p95.
6. Run a p95 query preserving `instance`, then a p95 query aggregating across instances by summing buckets first. Compare against each replica's request count.
7. Change the quantile from `0.95` to `0.99` and the window from `[5m]` to `[15m]`. Note which question each chart answers.
8. Compute the pass rate at the 300 ms threshold from its bucket. Place this ratio alongside p95, traffic volume, and error rate.

In operational environments, metrics endpoints can reveal routes, component states, or resource names. Allowing scraping must be paired with network policies and management access controls; you do not need to expose sensitive endpoints to the public Internet to run this experiment.

## 14. Common interpretation pitfalls

| Symptom or practice | Problem | Fix |
|---|---|---|
| `avg()` of p95s labeled "service p95" | Aggregates quantile results instead of distributions | Sum matching buckets first, then apply `histogram_quantile`. |
| Using `avg_over_time()` on local p95 to derive hourly p95 | An average of thresholds is not the quantile of the request set | Use histograms with the required query window. |
| Dropping `le` in `sum by (...)` | Loses classic histogram boundaries | Keep `le` alongside required grouping labels. |
| Summing cumulative buckets for total requests | Each request may be counted in multiple buckets | Use `_count` or the `+Inf` bucket. |
| Summing counters before computing increase rate | Can break per-instance reset detection | Apply `rate()` to each series first, then `sum`. |
| Comparing 300 against a timing metric in seconds | Off by a factor of a thousand if intending 300 ms | Use `0.3` seconds and set clear display units. |
| p99 disappears when there are no requests | Histogram lacks observations to estimate | Show a missing-data state alongside traffic; do not default latency to 0. |
| Setting the largest finite bucket too low | Tail piles into `+Inf`, reducing quantile resolution | Adjust bucket range according to data and tracked thresholds. |
| Comparing success-only p95 with p95 including errors | Two different observation sets | Align filters and describe scope clearly. |

## 15. Check your understanding

**Scenario 1:** There are four replicas, each exporting a `quantile="0.95"` sample. Can you use their total request counts to take a weighted average of the four samples and call it the service p95?

No. Request counts and local p95 values do not provide the full distribution. You need a mergeable histogram or more granular observation data.

**Scenario 2:** A dashboard needs to test p90, p95, and p99 against last week's data. If only client-side p95 was collected, is that enough?

Not enough to accurately derive the other quantiles. A stored histogram with appropriate buckets allows estimating other quantiles at query time.

**Scenario 3:** An SLO specifies at least 99% of successful requests complete within 300 ms. Should you export only p99 or include a bucket at 300 ms?

You should have a bucket at 300 ms and total request count with the same success filter, then compute the pass ratio. p99 remains useful for watching the tail, but an interpolated percentile does not replace direct counts at the exact SLO threshold.

**Scenario 4:** A histogram query aggregating all URIs looks healthy, yet customers complain the payment endpoint is slow. Is this a contradiction?

Not necessarily. The payment endpoint may represent a very small share of traffic and thus have little effect on the service-wide percentile. Preserve the route label or filter specifically on the payment endpoint while also checking its errors and traffic volume.

When designing dashboards or alerts for Spring Boot Actuator, state the request set, aggregation scope, window, and units explicitly before choosing a formula. Client-side percentiles provide a quantile result for each local distribution inside the application; server-side histogram quantiles provide mergeable distribution data so the monitoring system can answer questions at a broader scope.
