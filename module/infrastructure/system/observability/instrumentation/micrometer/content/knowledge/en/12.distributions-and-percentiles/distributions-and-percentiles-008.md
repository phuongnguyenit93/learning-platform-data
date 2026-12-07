# Balancing Accuracy, Memory, and Published Time Series Count

Micrometer can publish distributions of durations or measured values via percentiles, histograms, and Service Level Objective (SLO) thresholds. Each approach offers a distinct perspective. Application-side percentiles are convenient when only a few selected quantiles are needed; histograms supply the backend with bucketed data to compute quantiles and aggregate across instances; SLO buckets focus on specific operational thresholds.

Enabling more statistics increases memory footprint, exported data volume, and time series count. Good design starts from the operational question to answer, then picks the required percentiles or buckets, bounds the value range, and keeps tags low-cardinality. No single maximal configuration fits every meter.

## 1. What questions do distributions and percentiles answer?

An average value can mask a slow group of requests. For instance, most requests may complete in 100 ms while a small group takes several seconds. The average may still look acceptable while users experience high latency.

A percentile describes the position of a value in a distribution. With p95 equal to 400 ms, roughly 95% of observations in the dataset and computation window have a duration not exceeding approximately 400 ms; the remaining roughly 5% are higher. This is neither an average duration nor a guarantee that every request completes within 400 ms.

| Statistic | Question answered | Limitation |
|---|---|---|
| Count | How many measurements occurred? | Does not reveal duration |
| Total time | What is the cumulative total time? | Does not reveal distribution |
| Mean | What is the average duration? | Can mask the tail of the distribution |
| Max | What is the largest value in the retention scope? | Sensitive to a single extreme observation and depends on window |
| p50 | Where does the middle of the distribution lie? | Does not describe the slowest group |
| p95 / p99 | How slow is the tail of the distribution? | Requires sufficient samples and understanding of computation scope |
| Histogram | How many observations fall within value intervals? | Bucket count affects data volume |

For `Timer`, the distributed quantity is duration. For `DistributionSummary`, the quantity is a numeric value recorded by the application, such as payload size, batch record count, or processed data volume. Both `Timer` and `DistributionSummary` support distribution statistics, though their units and interpretation differ.

## 2. Two ways to publish percentiles

Micrometer supports two common approaches: computing percentiles on the application side and publishing histograms for the backend to compute percentiles.

### Application-side percentiles

Use `publishPercentiles` to instruct the meter to publish selected quantiles:

~~~java
Timer requestTimer = Timer.builder("http.server.requests.duration")
    .publishPercentiles(0.50, 0.95, 0.99)
    .register(meterRegistry);
~~~

The registry computes quantile values over the data scope retained by the meter and publishes them as separate metric series. This fits dashboards needing only a few fixed percentiles without recomputing quantiles from buckets on the backend.

An important limitation is that percentiles computed on individual meter instances or tag series cannot be accurately aggregated to form a percentile for the entire group. For example, you cannot average the p95 of three instances to derive the service-wide p95. Obtaining a properly aggregated percentile requires aggregable histogram data on the backend.

Application-side percentiles also increase exported series count based on the number of chosen quantiles. If each meter has many tag combinations, percentile series grow proportionally.

### Backend histogram buckets

Use `publishPercentileHistogram` to publish distribution buckets:

~~~java
Timer requestTimer = Timer.builder("http.server.requests.duration")
    .publishPercentileHistogram()
    .register(meterRegistry);
~~~

The backend receives cumulative observation counts per bucket and can compute percentiles via its query engine. With Prometheus, `histogram_quantile` can be used over aggregated bucket rates:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_duration_seconds_bucket[5m])
  )
)
~~~

Percentile values returned by a histogram are estimates based on bucket boundaries and backend interpolation; they do not reconstruct individual raw samples. The better placed and more detailed the buckets around the region of interest, the more useful the estimate—though more buckets increase cost. Therefore, pick resolution based on key thresholds and distribution regions.

The example metric name depends on the `NamingConvention` and registry in use. Across multiple instances, summing buckets by the bucket-boundary label before computing quantiles allows the backend to calculate percentiles over the combined distribution. To slice by route or method, preserve those dimensions in the grouping; retain only the labels genuinely needed.

Backend histograms suit cases requiring cross-instance aggregation, changing percentiles at query time, or reusing the same data across multiple dashboards. In exchange, each bucket creates additional data and time series. Do not enable histograms on every meter by default without a clear need.

## 3. Percentiles and histograms are not interchangeable in every case

| Criterion | Application-side percentiles | Backend histograms |
|---|---|---|
| Configuration method | Select quantiles such as p50, p95, p99 | Enable percentile histogram or declare SLO buckets |
| Where percentiles are computed | Inside the application/registry | In the backend query engine |
| Multi-instance aggregation | Cannot merge individual percentiles into an accurate percentile | Buckets can be aggregated prior to computation |
| Query flexibility | Only preconfigured quantiles are published | Different quantiles can be computed from available buckets |
| Exported data | One series per quantile and tag combination | One series per bucket and tag combination |
| Cost | Application-side statistical buffers and percentile series | Histogram memory/structure and many bucket series |
| Best suited for | Fixed dashboards, single meter instance, or no cross-instance percentile aggregation | Multi-instance services, flexible querying, SLOs, and overall distribution analysis |

Both can be enabled if there is a clear reason, though doing so adds the cost of both approaches together. Avoid enabling both simultaneously merely to "have plenty of data." Each setting should correspond to a specific query, alert, or operational decision.

## 4. SLO buckets are thresholds to check

Percentiles answer a rank-based question within a distribution. SLO buckets count observations falling below predefined thresholds. For example, operations may care how many requests finish within 100 ms, 300 ms, or 1 second.

For `Timer`, thresholds can be configured using `Duration`:

~~~java
Timer.builder("checkout.duration")
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(meterRegistry);
~~~

For `DistributionSummary`, thresholds are numeric values in the meter's business unit:

~~~java
DistributionSummary.builder("import.batch.records")
    .serviceLevelObjectives(100, 500, 1_000)
    .register(meterRegistry);
~~~

SLO boundaries let the backend know how many observations lie at or below each threshold. For instance, if there are 10,000 requests and the 300 ms bucket holds 9,700 observations, roughly 97% of requests did not exceed that threshold in the measured dataset.

When the backend receives an exact SLO bucket at the 300 ms boundary, the observation count in that bucket is a direct measurement of the condition "not exceeding 300 ms." This differs from a percentile interpolated between two buckets; the accuracy of the threshold check depends on whether the required boundary was exported.

SLO buckets do not define a complete SLO policy on their own. Operations still need to define the evaluation window, exclusion rules, denominator, target ratio, and missing-data handling. Buckets simply supply the data to query those conditions.

Also distinguish SLO buckets from percentiles. A 300 ms threshold answers how many requests fell within the limit; p95 answers the value at the 95th percentile position of the distribution. The two pieces of information complement each other.

## 5. Bounding the expected value range

A histogram needs to know the value range of interest. For `Timer`, the expected duration span can be bounded with `minimumExpectedValue` and `maximumExpectedValue`. For `DistributionSummary`, these values are in the unit of the measured quantity.

~~~java
Timer.builder("database.query.duration")
    .publishPercentileHistogram()
    .minimumExpectedValue(Duration.ofMillis(1))
    .maximumExpectedValue(Duration.ofSeconds(10))
    .register(meterRegistry);
~~~

Example with `DistributionSummary`:

~~~java
DistributionSummary.builder("message.payload.bytes")
    .publishPercentileHistogram()
    .minimumExpectedValue(1)
    .maximumExpectedValue(1_000_000)
    .register(meterRegistry);
~~~

The expected range should be grounded in real data and analytical goals. Setting bounds too wide may require more buckets and produce extra data. Setting bounds too narrow may leave key regions or out-of-range values without the intended representation. Exact behavior for out-of-range values and generated bucket sets depends on implementation, registry, and version; verify actual exported data rather than assuming every backend behaves identically.

Do not set `maximumExpectedValue` based solely on a typical request if the system can encounter legitimate large batches or payloads. Account for rare-but-valid cases, business limits, and values that should trigger alerts.

## 6. Time-window buffers and statistical stability

Some distribution statistics, notably percentiles and `max`, have time-windowed retention rather than infinite history. Micrometer provides `expiry` and `bufferLength` settings for time-windowed statistics.

- **expiry** sets the duration of each sub-window.
- **bufferLength** sets how many sub-windows are retained.
- Overall retention window depends on the product of `expiry` and `bufferLength`.

For example, if `expiry` is one minute and `bufferLength` is three, the retention scope is roughly three minutes. Default settings depend on the registry type and its step; inspect how the registry exports data before changing them.

~~~java
Timer.builder("worker.execution.duration")
    .publishPercentiles(0.50, 0.95)
    .distributionStatisticExpiry(Duration.ofMinutes(1))
    .distributionStatisticBufferLength(3)
    .register(meterRegistry);
~~~

Short windows react quickly to changes, though statistics can fluctuate sharply when sample counts are low. Long windows are steadier, though slow to reflect new conditions. When tuning `expiry` or `bufferLength`, balance responsiveness to recent state against memory cost and metric stability.

Do not confuse the application-side statistics window with backend query ranges. For example, Prometheus might query `rate` over five minutes while application-side percentiles retain data over their own window. The two results may not represent the exact same set of observations.

## 7. Memory cost and time series count

Enabling distribution statistics adds application-side state and backend-side data. Two distinct costs must be evaluated separately:

1. **In-application memory**: histograms, percentile buffers, time windows, and per-meter-ID state.
2. **Backend series count**: each combination of meter name, tags, and bucket or percentile can become a separate series.

Series counts can grow rapidly when dimensions multiply:

- Many meter names.
- Many tag combinations.
- Many percentiles or buckets.
- Many instances or targets.
- Many environments or clusters.

For example, a meter has 4 route values, 3 method values, 2 status classes, and 20 buckets. The maximum combinations before target/instance dimensions is 4 × 3 × 2 × 20 = 480 bucket series. Across 10 instances, the backend may receive roughly 4,800 series. Actual numbers depend on active combinations and how the backend stores histograms, yet this multiplication shows why tags and buckets must be controlled together.

With application-side percentiles, having 3 quantiles instead of 20 buckets may generate around 3 series per tag combination for the quantiles alone. However, the meter may still export `count`, total time, `max`, and other base series depending on the registry. Therefore, do not compare series counts solely by the number of percentiles vs. buckets.

## 8. Tag cardinality and distribution statistics

High-cardinality tags multiply meter IDs before histograms or percentiles add further series. Never use values such as request ID, user ID, order ID, session ID, or URLs containing identifiers as tags on `Timer` and `DistributionSummary`.

Use bounded values instead:

| Tag | Appropriate values | Values to avoid |
|---|---|---|
| method | GET, POST, PUT, DELETE | Arbitrary method names from raw input |
| route | /orders/{id}, /payments | Full URLs containing IDs |
| result | success, failure, rejected | Free-form exception messages |
| region | ap-southeast, eu-west | Individual IP addresses or coordinates |
| payload.type | json, xml, binary | File names or object IDs |

Individual tag cardinality is not all that matters. Combining several small tags can still generate huge numbers of meter IDs. Before enabling histograms, estimate concurrent tag combinations alongside bucket counts and instance counts.

## 9. Selecting configurations by operational question

Do not enable every statistic for every meter. Start with these choices:

| Need | Recommended configuration | Reason |
|---|---|---|
| Only count and total time needed | Default `Timer` | Lower cost, sufficient for throughput and total duration |
| Dashboard needs fixed p50 and p95 for one instance | `publishPercentiles(0.50, 0.95)` | Directly publishes desired quantiles |
| Need aggregated p95 across multiple instances | `publishPercentileHistogram()` | Backend aggregates buckets then computes quantiles |
| Need to check ratio of requests under 300 ms | `serviceLevelObjectives(...)` | Buckets align directly with SLO thresholds |
| Payload size distribution | `DistributionSummary` with histogram or SLO | Measures non-time numeric values |
| Need only a few specific thresholds | SLO buckets, without necessarily enabling full histogram | Reduces unnecessary data |
| Need to investigate rare tail behavior | Histogram with appropriate range and buckets | Allows querying multiple quantiles and thresholds |

Example Timer configuration combining histograms and SLOs:

~~~java
Timer.builder("checkout.duration")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .minimumExpectedValue(Duration.ofMillis(1))
    .maximumExpectedValue(Duration.ofSeconds(10))
    .register(meterRegistry);
~~~

Enable both histograms and SLOs only when clearly justified. Some registries merge SLO boundaries with histogram buckets, increasing exported bucket counts. Inspect effective configuration and backend output for exact series counts.

## 10. Example histogram and SLO queries in Prometheus

For a Timer exported as a Prometheus histogram, p95 across all instances can be computed by aggregating buckets first:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_duration_seconds_bucket[5m])
  )
)
~~~

To get p95 by route, keep `route` in the grouping:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(checkout_duration_seconds_bucket[5m])
  )
)
~~~

To calculate the ratio of requests taking no more than 300 ms, use the bucket matching the 0.3-second threshold and total request count:

~~~promql
sum(rate(checkout_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(checkout_duration_seconds_count[5m]))
~~~

Metric names, units, and bucket labels must match what the registry actually exports. If the base time unit is seconds, a 300 ms threshold corresponds to 0.3 seconds. Do not copy queries without verifying actual metric names and units on the backend.

Prometheus histogram buckets are typically cumulative: a bucket with a larger upper bound includes observations belonging to smaller buckets. When aggregating, preserve the **le** label so boundaries are not mixed together. Dropping this label before calling `histogram_quantile` leaves the backend without bucket structure to estimate quantiles.

## 11. Verifying configuration and actual data

Builder configuration expresses intent. Final published output also depends on registry, backend, `NamingConvention`, Micrometer version, and applied `MeterFilter`s.

When verifying, do the following:

1. Register the meter with the desired configuration in a registry representative of the target environment.
2. Record sample values near the minimum, at SLO thresholds, in the middle region, and near the maximum.
3. Verify `count` and total time or total amount remain accurate.
4. Check whether published percentiles match the selected quantiles.
5. Inspect actual histogram buckets and SLO boundaries at the endpoint/exporter.
6. Count series generated for one tag combination and multiply by expected instance count.
7. Test percentile queries after aggregating across multiple instances.
8. Test a meter with higher tag cardinality in a staging environment to confirm limits and alerts, without using sensitive real data.

`SimpleMeterRegistry` can be used to verify meter configuration and basic in-memory measurements, but it should not be treated as sufficient proof of bucket counts or export behavior of a concrete registry. Integration testing against the target backend is required when decisions depend on exported histogram structure.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Averaging p95 across instances | Wrong aggregated percentile | Aggregate histogram buckets, then compute quantile |
| Enabling histograms on every meter | Unnecessary memory and series growth | Enable only where queries or SLOs require them |
| Selecting too many percentiles | Creates extra series and in-app state | Keep only quantiles actively monitored |
| Setting expected range too wide | Can increase bucket count and cost | Pick range based on data and business limits |
| Setting expected range too narrow | Loses detail in key value regions | Account for valid extreme values as well |
| Using tags with unique IDs | Multiplies cardinality by every bucket/quantile | Use bounded tags and traces for per-request details |
| Confusing SLO buckets with percentiles | Misreads data meaning | Distinguish value thresholds from distribution ranks |
| Querying with the wrong unit | Wrong threshold and percentile results | Cross-check base unit and exported metric name |
| Comparing different windows | Inconsistent conclusions | Explicitly document statistical and query time scopes |

## 13. Design checklist

- [ ] Identified the question to answer: percentiles, histograms, or SLO thresholds.
- [ ] Enabled application-side percentiles only for quantiles actually needing publication.
- [ ] Used histograms when cross-instance aggregation or flexible querying is required.
- [ ] Chosen SLO boundaries from concrete operational goals.
- [ ] Set `minimumExpectedValue` and `maximumExpectedValue` to match valid data spans.
- [ ] Chosen `expiry` and `bufferLength` suited to the observation window.
- [ ] Estimated bucket or quantile count multiplied by tag combinations and instances.
- [ ] Kept tags low-cardinality.
- [ ] Verified actual units and metric names on the backend.
- [ ] Tested metrics and series counts against the target registry/backend before rolling out broadly.

Distributions and percentiles surface slow regions that averages conceal. Application-side percentiles are straightforward when a few fixed quantiles suffice; histograms are flexible and aggregable across instances; SLO buckets directly measure chosen operational thresholds. Every statistic consumes memory or time series, so start from the question to answer, constrain tags and buckets, and verify real output before broad adoption.
