# Count, sum, max, and bucket series from a Timer

## One Timer is represented by Prometheus as multiple series

Micrometer provides Timer to measure the duration and count of an operation's executions. When using the Prometheus registry, a single Timer does not necessarily appear as a single metric. The registry maps a Timer's data into multiple Prometheus series, each serving a different kind of analysis.

For a Timer named checkout.payment, Prometheus typically receives series of the form:

| Series | Meaning | Common data type |
|---|---|---|
| checkout_payment_seconds_count | Number of recorded operations | Cumulative counter |
| checkout_payment_seconds_sum | Total duration of recorded operations, in seconds | Cumulative counter |
| checkout_payment_seconds_max | Maximum duration per Micrometer max statistics | Gauge |
| checkout_payment_seconds_bucket | Number of observations falling within the le boundary | Histogram bucket, cumulative buckets |

Actual names depend on the Timer name, NamingConvention, and registry version. Dots in the meter name are typically converted to underscores; Timer uses seconds as its base time unit in Prometheus. Therefore, a Timer recorded in milliseconds in Java code is still typically exported in seconds in Prometheus.

Do not treat these four series as four different ways of writing the same value. Count tells how many recordings occurred; sum tells total duration; max reflects the maximum over Micrometer's statistics window; buckets describe duration distribution across thresholds. Each series has its own semantics and query pattern.

## Registering a Timer for Prometheus

### Creating a Timer in the application

A Timer can be registered via the MeterRegistry injected by Spring Boot:

~~~java
Timer paymentTimer = Timer.builder("checkout.payment")
    .description("Payment processing duration")
    .tag("outcome", "success")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);
~~~

Then record the duration:

~~~java
paymentTimer.record(() -> paymentService.charge(command));
~~~

The Timer automatically measures execution time and records one observation when the block finishes. You can use Timer.Sample if you need to separate start and end times or only know the outcome tag after processing.

In the example, publishPercentileHistogram asks the registry to export a histogram suitable for Prometheus to calculate percentiles from buckets. The serviceLevelObjectives thresholds add bucket boundaries serving service objectives. Specific configuration and export capabilities also depend on the Micrometer Prometheus registry version.

There is no need to separately increment count or manually sum durations. Timer manages count and total duration from record calls.

### Prometheus scrape endpoint

With Spring Boot Actuator and the corresponding Prometheus registry dependency, the application typically provides a metrics endpoint for Prometheus to scrape, for example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  endpoint:
    prometheus:
      access: read-only
~~~

Specific configuration depends on the Spring Boot version. The Prometheus scrape endpoint is exposed by Actuator; secure the endpoint according to the deployment environment's network and security policies.

Example scrape configuration in Prometheus:

~~~yaml
scrape_configs:
  - job_name: "checkout-service"
    metrics_path: "/actuator/prometheus"
    static_configs:
      - targets: ["checkout-service:8080"]
~~~

When the endpoint is scraped, the registry exports the series mapped from the Timer. Access the actual exposition data to confirm names, units, tags/labels, and the presence of histogram buckets before writing dashboards or alerts.

## The count series: number of recorded operations

### Count is a cumulative counter

The _count series represents the total number of times the Timer has recorded. With the Prometheus registry, this is a cumulative counter. Each time a Timer record completes, count increases by one.

For example, if the application records 120 payments, the checkout_payment_seconds_count series has value 120. After 30 more payments, the value becomes 150.

If there are no new operations, the cumulative count stays the same at the next scrape. This does not mean the application is still processing requests; it is simply the total number of observations recorded over the series' lifetime.

### Calculating throughput with rate

To calculate the average rate of completed operations per second over the last 5 minutes:

~~~promql
sum by (service) (
  rate(checkout_payment_seconds_count[5m])
)
~~~

rate calculates the speed from the counter's increase within the window and handles counter resets according to Prometheus semantics. When aggregating across multiple instances, compute rate on each series first before summing by service. If you sum counters before calling rate, one instance restarting can have its decrease masked by increases on other instances.

To estimate the number of completions over an hour:

~~~promql
sum by (service) (
  increase(checkout_payment_seconds_count[1h])
)
~~~

increase returns the estimated increase over the window, accounting for resets. The result can be a floating-point number because Prometheus extrapolates across sample boundaries; it is not necessarily an exact integer of an event counter.

### Count is not the number of in-flight operations

Count only increases when the Timer records an observation. With Timer.record, this typically happens when the processing block finishes. It does not tell you how many operations are currently running.

If you need the number of active requests, use a Gauge or specialized instrumentation for active requests. If you need to track long-running tasks currently in progress, consider LongTaskTimer. Do not use _count to answer questions about current concurrency.

## The sum series: total recorded duration

### Sum is exported in seconds

The _sum series represents the total duration of all observations recorded by the Timer. In Prometheus, time is typically normalized to seconds.

For example, three operations taking 100 ms, 200 ms, and 700 ms have a total duration of 1 second. Count equals 3, sum equals 1.0 second.

If the application records a Duration in milliseconds, Micrometer converts it to the registry's export unit. Do not manually multiply or divide values in queries if the metric is already normalized to seconds.

### Calculating total processing time in a window

To estimate the total processing time recorded in the last 5 minutes:

~~~promql
sum by (service) (
  increase(checkout_payment_seconds_sum[5m])
)
~~~

This is the total increase of the sum counter in the window. Its unit is seconds. The value can exceed the window length if multiple operations run concurrently, because sum adds the duration of each operation, not the wall-clock time of the overall system.

### Calculating average duration

Mean duration over the last 5 minutes can be calculated as the rate of sum divided by the rate of count:

~~~promql
sum by (service) (
  rate(checkout_payment_seconds_sum[5m])
)
/
sum by (service) (
  rate(checkout_payment_seconds_count[5m])
)
~~~

The numerator has units of seconds per second; the denominator has units of operations per second. The ratio has units of seconds per operation, i.e., the average duration of an operation in the window.

Handle the case where no operations completed in the window. When the count rate is 0 or no series exist, division does not produce a meaningful mean. Dashboards should display no data or an appropriate state rather than interpreting it as 0 latency.

If grouping by outcome or route is needed, keep the same labels in both numerator and denominator:

~~~promql
sum by (service, outcome) (
  rate(checkout_payment_seconds_sum[5m])
)
/
sum by (service, outcome) (
  rate(checkout_payment_seconds_count[5m])
)
~~~

Both sides of the division must be aggregated over the exact same set of dimensions so each group is divided by its corresponding count.

## The max series: maximum per Micrometer statistics

### Max is not a cumulative counter

The _max series is typically exported by the Prometheus registry as a Gauge. It represents the maximum value within the max statistics scope maintained by Micrometer, typically tied to the expiry and buffer length of distribution statistics.

Unlike count and sum, max does not increase monotonically. When an older maximum observation expires out of the statistics window, max can drop or return to 0 if no observations remain in the window. This value is not necessarily the lifetime maximum of all operations since process startup.

For example, if a request took 2 seconds and was the largest observation in the window, _max may be 2.0. After the window expires with no new observations, max may return to 0. That does not mean the application just recorded a request taking 0 seconds; it means the window currently has no remaining samples contributing to max.

### Querying max by service

If you need to view the current max per service, you can use:

~~~promql
max by (service) (
  checkout_payment_seconds_max
)
~~~

The max operator here takes the largest value among the max Gauges from series belonging to the same service at query time. It does not yield a lifetime max if each instance only retains a windowed max.

Do not use rate or increase on _max because it is a Gauge, not a counter. Also do not use sum to represent maximum latency. If you need the maximum of observations over a query range, you need data suited to that calculation, typically a histogram or a max metric whose window semantics are well understood.

### Configuring expiry and buffer length

Micrometer has options like distributionStatisticExpiry and distributionStatisticBufferLength to tune how long distribution statistics retain the influence of old observations. The window is approximately expiry multiplied by buffer length.

Example:

~~~java
Timer timer = Timer.builder("checkout.payment")
    .distributionStatisticExpiry(Duration.ofMinutes(1))
    .distributionStatisticBufferLength(3)
    .register(registry);
~~~

This configuration keeps statistics over a window of roughly three minutes. Exact timing and how it is applied depend on the Micrometer and registry implementation. Do not confuse expiry with Prometheus's scrape interval: expiry controls the meter's internal statistics, whereas scrape interval controls when Prometheus reads the endpoint.

## Histogram buckets: observation count distribution across thresholds

### Buckets represent observations not exceeding a threshold

When histograms are enabled, Prometheus receives series suffixed with _bucket and a special label le (less than or equal). The bucket value is the number of observations with duration less than or equal to the le threshold.

Illustrative example of a histogram:

~~~text
checkout_payment_seconds_bucket{le="0.1"}  40
checkout_payment_seconds_bucket{le="0.3"}  85
checkout_payment_seconds_bucket{le="1.0"}  98
checkout_payment_seconds_bucket{le="+Inf"} 100
checkout_payment_seconds_count             100
~~~

Interpretation:

- 40 observations had duration at most 0.1 seconds.
- 85 observations had duration at most 0.3 seconds.
- 98 observations had duration at most 1 second.
- 100 observations had any duration, since the +Inf bucket covers all samples.

Prometheus histogram buckets are cumulative buckets. The value at the 0.3-second threshold already includes observations in the 0.1-second bucket. Do not add 40 and 85 to derive the number of observations under 0.3 seconds; that number is already 85.

With a classic histogram, the +Inf bucket must correspond to the total number of observations and match _count. If the data does not match, inspect how the exporter maps histograms or look for missing data in the pipeline.

### Enabling histograms for a Timer

You can instruct Micrometer to export a histogram:

~~~java
Timer timer = Timer.builder("checkout.payment")
    .publishPercentileHistogram()
    .register(registry);
~~~

You can add SLO boundaries:

~~~java
Timer timer = Timer.builder("checkout.payment")
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);
~~~

SLO thresholds provide buckets at important business boundaries. If percentile histogram is enabled, the registry may export additional buckets based on Micrometer's configured range; the bucket set and number of series depend on the registry and configuration.

Histograms are useful when you need to aggregate distributions across multiple instances. Buckets with matching thresholds can be summed across remaining labels and then fed to histogram_quantile to estimate system-wide percentiles.

### Calculating p95 from a histogram

Example calculating latency p95 by service:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(checkout_payment_seconds_bucket[5m])
  )
)
~~~

Important order of operations:

1. rate computes the rate of increase of each cumulative bucket over a 5-minute window.
2. sum aggregates corresponding buckets across instances by le and service.
3. histogram_quantile estimates the 95th percentile from the aggregated histogram.

Do not drop the le label before calling histogram_quantile, because le contains the bucket boundaries required for quantile interpolation. If you want quantiles by outcome, add outcome to the grouping:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, outcome) (
    rate(checkout_payment_seconds_bucket[5m])
  )
)
~~~

The result is an estimate from buckets, not the exact percentile of individual observations. Accuracy depends on bucket boundaries and data distribution. If buckets are too sparse around the p95 region, interpolation error can be large.

### Buckets must be compatible across instances

To aggregate histograms across multiple instances, they need the same bucket boundaries and the same unit. If one instance exports 0.1, 0.3, 1.0 second buckets while another uses different thresholds, summing by le can produce an incorrect histogram or missing buckets.

Configure percentile histograms and SLO boundaries consistently across all instances of the same service. Also verify during rollouts of new versions to avoid periods where instances use different bucket configurations.

## Client-side percentiles differ from histogram buckets

Micrometer can export percentiles calculated on the application side using publishPercentiles(...). These values are typically exported as series with a quantile tag.

Example:

~~~java
Timer timer = Timer.builder("checkout.payment")
    .publishPercentiles(0.5, 0.95, 0.99)
    .register(registry);
~~~

Client-side percentiles are computed separately on each instance. You cannot sum or average each instance's p95 to get a system-wide p95. An instance with few requests and an instance with many requests do not contribute equally; moreover, percentiles are not additive quantities.

Histogram buckets differ in that bucket data can be summed across instances if bucket boundaries are compatible. Prometheus then calculates percentiles from the aggregated histogram.

| Characteristic | Client-side percentiles | Histogram buckets |
|---|---|---|
| Where percentile is computed | Inside the application/registry | In Prometheus via query |
| Multi-instance aggregation | Cannot sum percentiles to get system-wide percentile | Can sum compatible buckets |
| Accuracy | Depends on client algorithm and configuration | Estimated from bucket boundaries |
| Cost | Computes and stores statistics in the application | Increases time series count and backend cost |
| Suitable for | Observing local quantiles | Aggregated quantiles and service-wide SLOs |

Do not enable both client-side percentiles and histograms if dashboards do not use both. Each additional statistical dimension increases memory usage and time series count.

## Aggregating Timer series properly

### Throughput

~~~promql
sum by (service) (
  rate(checkout_payment_seconds_count[5m])
)
~~~

Shows the average number of completed operations per second over a 5-minute window.

### Mean latency

~~~promql
sum by (service) (
  rate(checkout_payment_seconds_sum[5m])
)
/
sum by (service) (
  rate(checkout_payment_seconds_count[5m])
)
~~~

Shows the average duration of completed operations in the window. The unit is seconds per operation.

### p95 latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(checkout_payment_seconds_bucket[5m])
  )
)
~~~

Shows the p95 estimated from aggregated histogram buckets. Requires enabling histograms and keeping compatible buckets.

### Current max window

~~~promql
max by (service) (
  checkout_payment_seconds_max
)
~~~

Shows the max value currently published by each instance, then takes the max across instances. The time scope depends on Micrometer's expiry and buffer length.

### Total operations in an hour

~~~promql
sum by (service) (
  increase(checkout_payment_seconds_count[1h])
)
~~~

Shows the estimated count increase in one hour, handling counter resets per Prometheus semantics.

Do not use a single query pattern for all series. Count and sum are cumulative counters; max is a gauge; buckets are cumulative counts per threshold. Writing queries according to each data type prevents wrong rates, invalid sums, or misinterpreting windows.

## Handling counter resets and process lifecycles

Timer count and sum in Prometheus are exported with cumulative counter semantics. When a process restarts, values may start over. Prometheus rate and increase are designed to handle counter resets within a series.

When aggregating across multiple instances, apply rate or increase to each series before summing. Example:

~~~promql
sum by (service) (
  rate(checkout_payment_seconds_count[5m])
)
~~~

This preserves per-instance reset detection. If you sum raw counters first and then call rate, one instance dropping to 0 can be masked by increases on other instances.

If the instance label changes after a restart, Prometheus may treat it as a new series. When instance identities are reused, understand how the backend detects resets. Do not use _max to detect resets because max is a gauge and can drop naturally when the statistics window expires.

## Tags, labels, and Timer cardinality

Each Timer tag becomes a label dimension in Prometheus. For example, outcome=success or outcome=failure creates separate series for count, sum, max, and each bucket.

The series count can grow rapidly when combining multiple dimensions. If a Timer has 5 method values, 4 outcome values, 8 region values, and 20 buckets, the histogram can generate a large number of series proportional to the product of these dimensions, plus the count/sum/max series.

Use tags with a finite set of values:

- method: GET, POST, PUT, DELETE.
- outcome: success, failure, timeout.
- region: configured deployment regions.
- operation: stable business operation groups.

Avoid request IDs, user IDs, order IDs, session IDs, full URLs, or exception messages. Unique values increase cardinality with every request and can overload Prometheus.

When using histograms, include the bucket count in your cardinality budget. Enabling percentile histograms on a Timer with unbounded tags can generate a very large number of time series.

## Inspecting actual exposition data

Exact names and series can vary by Micrometer version, Prometheus registry, NamingConvention, and histogram configuration. Therefore, after integrating, inspect the exposition endpoint.

Example of a portion of data might look like:

~~~text
# HELP checkout_payment_seconds Timer duration histogram
# TYPE checkout_payment_seconds histogram
checkout_payment_seconds_bucket{outcome="success",service="checkout",le="0.1"} 40
checkout_payment_seconds_bucket{outcome="success",service="checkout",le="0.3"} 110
checkout_payment_seconds_bucket{outcome="success",service="checkout",le="+Inf"} 120
checkout_payment_seconds_count{outcome="success",service="checkout"} 120
checkout_payment_seconds_sum{outcome="success",service="checkout"} 8.42

# HELP checkout_payment_seconds_max
# TYPE checkout_payment_seconds_max gauge
checkout_payment_seconds_max{outcome="success",service="checkout"} 0.31
~~~

This is an illustrative example of data shape. In actual exposition, HELP/TYPE and histogram metric names may be grouped or output according to the registry's specific format. Use the data from the application's own endpoint for confirmation.

Check at least:

1. Count increases by one for each Timer recording.
2. Sum increases by the total duration normalized to seconds.
3. Max reflects current max statistics and can decrease when data expires.
4. Buckets have the le label and cumulative values that do not decrease across thresholds.
5. The +Inf bucket matches the histogram's count.
6. Labels have valid value sets and controlled cardinality.
7. Rate, mean, and histogram_quantile queries return results with the right units and ranges.

## Integration testing with the Prometheus registry

You can create a PrometheusMeterRegistry in tests and read the exposition to verify the exported series. Exact initialization depends on the version of the Micrometer Prometheus registry in use.

Illustrative example:

~~~java
PrometheusMeterRegistry registry = new PrometheusMeterRegistry(
    PrometheusConfig.DEFAULT
);

Timer timer = Timer.builder("checkout.payment")
    .publishPercentileHistogram()
    .register(registry);

timer.record(Duration.ofMillis(100));
timer.record(Duration.ofMillis(300));

String exposition = registry.scrape();

assertThat(exposition)
    .contains("checkout_payment_seconds_count")
    .contains("checkout_payment_seconds_sum")
    .contains("checkout_payment_seconds_bucket");
~~~

This test verifies that the key series appear in the exposition. To verify exact values, parse the exposition or check samples with specific labels instead of only searching for substrings.

Do not rely on line ordering in the exposition, as the registry can sort or group output differently across versions. When testing histograms, verify actual bucket boundaries and counts, and check that SLO configuration is reflected as expected.

## Common mistakes

**Treating count and sum as gauges.** These are cumulative counters in Prometheus exposition. Use rate or increase to calculate increases over time.

**Using rate on max.** _max is a gauge that can decrease when the window expires. Query it directly or aggregate max across suitable dimensions.

**Treating max as lifetime max.** Micrometer's max is typically subject to expiry and buffer length. Read the right statistics scope.

**Summing client-side percentiles across multiple instances.** Percentiles are not additive. Use compatible histogram buckets to compute aggregated percentiles.

**Forgetting to enable histograms while still querying _bucket.** Without publishPercentileHistogram or appropriate SLO configuration, buckets may not be exported. Inspect the exposition before writing histogram_quantile.

**Summing buckets with different boundaries.** Buckets across instances must be compatible. Otherwise, the aggregated histogram is no longer reliable.

**Mistaking le for discrete buckets.** Prometheus buckets are cumulative: the 0.3-second bucket already includes the 0.1-second bucket.

**Calculating mean as lifetime sum divided by window count.** Numerator and denominator must share the same time scope. Use the rate of sum divided by the rate of count for the mean within a window.

**Summing counters before rate.** This can mask an instance reset. Calculate rate per series first, then sum.

**Ignoring histogram cardinality.** Every label combination multiplied by many buckets creates many time series. Keep tags finite and only enable histograms when needed.

## Checklist when reading Timer in Prometheus

Before creating dashboards or alerts, verify:

1. Under what actual metric name is the Timer exported?
2. Is the time unit in Prometheus seconds or another unit?
3. Are _count and _sum cumulative counters?
4. Is _max a gauge, and how are expiry/buffer length configured?
5. Are histogram buckets enabled?
6. Do buckets have the le label and does +Inf match count?
7. Do instances have the same bucket boundaries and units?
8. Do rate/increase queries handle counter resets properly?
9. Do mean queries use count and sum over the same window?
10. Do p95 queries use histogram_quantile on aggregated buckets?
11. Are you avoiding summing client-side percentiles?
12. Do tags have finite cardinality and do histograms fit within the series budget?
13. Was the actual exposition checked after upgrading the registry version?

## Conclusion

The Prometheus registry typically represents a Timer as count, sum, max series and, when histograms are enabled, bucket series. Count indicates the number of completions; sum indicates total duration in seconds; max is a gauge reflecting the maximum over a statistics window; buckets describe the number of observations not exceeding each threshold.

Use rate or increase for count and sum, read max as a gauge, and use histogram_quantile on compatible buckets to compute aggregated percentiles. Keep units and labels consistent, control cardinality, inspect the actual exposition endpoint, and write queries according to each series' semantics. Once you understand how Timers are mapped, Prometheus dashboards and alerts will accurately reflect throughput, mean latency, p95, and peak latency state of the service.
