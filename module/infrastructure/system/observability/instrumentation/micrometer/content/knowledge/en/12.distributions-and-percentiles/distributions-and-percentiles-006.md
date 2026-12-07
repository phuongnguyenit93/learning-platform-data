# minimumExpectedValue and maximumExpectedValue in Controlling Granularity

Micrometer supports collecting distributions of durations and numeric quantities through histograms, percentiles, and service level objectives (SLOs). The two settings `minimumExpectedValue` and `maximumExpectedValue` define the expected value range that the distribution histogram should cover. Choosing this range appropriately helps balance data granularity, memory cost, and time series count.

These two settings are neither input validation thresholds nor replacements for SLOs. They guide the span of the histogram. If you want to know whether requests exceed 300 ms, configure a corresponding SLO boundary; if you want to reject oversized payloads, validate the payload in application logic.

## 1. Histograms, buckets, and granularity

A histogram divides a value domain into intervals (buckets). Each bucket indicates how many observations fall within or below a given boundary, depending on backend conventions. From those buckets, the monitoring system can approximate quantiles such as p90, p95, or p99 over the aggregated dataset.

For example, a request processing duration histogram might have boundaries:

~~~text
<= 10 ms
<= 25 ms
<= 50 ms
<= 100 ms
<= 250 ms
<= 500 ms
<= 1 s
+Inf
~~~

If buckets are too sparse in critical latency regions, quantiles can be inaccurate. If too many buckets are created across an overly wide domain, memory, scrape, storage, and query costs increase.

`minimumExpectedValue` and `maximumExpectedValue` bound the range that a percentile histogram is designed to cover. For percentile histograms, Micrometer generates buckets according to configuration and registry implementation. A wider expected range generally requires more buckets to cover that domain.

You can visualize it as:

~~~text
Measured value domain
0 ------------------------------------------------------------>

Narrow expected range:
        [ min ---------------- max ]
        buckets focused around region of interest

Wide expected range:
[ min ----------------------------------------------------- max ]
        needs to cover more values in distant regions
~~~

Granularity does not depend on min/max alone. It also depends on the histogram algorithm, backend registry, percentile histogram configuration, SLO boundaries, and how the backend aggregates buckets.

## 2. Meaning of minimumExpectedValue and maximumExpectedValue

### minimumExpectedValue

`minimumExpectedValue` is the lowest value the application expects to observe in the distribution. For `Timer`, the value is passed as a `Duration`. For `DistributionSummary`, the value is passed in the numeric unit the summary records.

For example, when measuring API processing time where valid requests usually take around 1 ms or more:

~~~java
Timer.builder("api.request.duration")
    .minimumExpectedValue(Duration.ofMillis(1))
    .register(registry);
~~~

If `min` is set too high relative to real data, the very low latency region may not be subdivided at the desired granularity. Choose `min` based on required observation resolution and real data, not an arbitrary number.

### maximumExpectedValue

`maximumExpectedValue` is the highest value the application expects the histogram to cover in detail.

~~~java
Timer.builder("api.request.duration")
    .maximumExpectedValue(Duration.ofSeconds(5))
    .register(registry);
~~~

If normal requests finish under 5 seconds but some requests can last several minutes, consider whether dashboards need granular differentiation above 5 seconds. If so, increase `max` or design a dedicated metric for long-running tasks.

Setting `max` too low can leave the histogram without enough detailed buckets in the high-latency region. Observations exceeding the expected range should not be assumed to have been rejected by validation or dropped from business logic; min/max are distribution settings, not a request-limiting mechanism. With Prometheus histograms, the `+Inf` bucket still includes observations larger than finite buckets; however, the histogram lacks additional finite boundaries to differentiate detail above `max`. Exact behavior of other statistics depends on implementation and backend, so verify actual registry output.

### Min/max are not two SLO thresholds

These two settings answer the question: "What value range should the histogram cover?"

An SLO answers the question: "How many observations fall within a specific business limit?"

For example:

- Expected min/max: 1 ms to 5 s to establish the histogram domain.
- SLO: 100 ms, 300 ms, and 1 s to track key latency thresholds.
- Validation: reject a request if payload exceeds the allowed size; this is separate business logic.

Do not use `maximumExpectedValue` in place of timeouts or validation. A request taking 20 seconds is not automatically aborted just because the histogram has `max` configured at 5 seconds.

## 3. Configuration for Timer

`Timer` records durations and completion counts. A Timer's min/max values are configured using `Duration` to avoid unit confusion.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

Timer requestTimer = Timer.builder("api.request.duration")
    .description("API request processing time")
    .publishPercentileHistogram()
    .minimumExpectedValue(Duration.ofMillis(1))
    .maximumExpectedValue(Duration.ofSeconds(5))
    .register(registry);
~~~

Here:

- `publishPercentileHistogram()` asks the registry to export histogram buckets that can be aggregated by the backend.
- `minimumExpectedValue(...)` sets the expected lower bound.
- `maximumExpectedValue(...)` sets the expected upper bound.
- `register(registry)` registers the meter with the registry.

When using `Timer` for API processing duration, keep a consistent unit in operational thinking—such as milliseconds when reading dashboards—even though the Java API accepts `Duration`. Micrometer and the registry handle unit conventions upon export.

SLO boundaries can be added:

~~~java
Timer requestTimer = Timer.builder("api.request.duration")
    .publishPercentileHistogram()
    .minimumExpectedValue(Duration.ofMillis(1))
    .maximumExpectedValue(Duration.ofSeconds(5))
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);
~~~

SLO boundaries are deliberate additional boundaries. They do not replace the histogram domain, nor do they mean only those values are recorded.

## 4. Configuration for DistributionSummary

`DistributionSummary` measures the distribution of a non-duration numeric quantity, such as payload size, batch record count, or data volume. Min/max values are passed in the same unit the application records into the summary.

~~~java
import io.micrometer.core.instrument.DistributionSummary;

DistributionSummary payloadSize = DistributionSummary
    .builder("api.request.payload.size")
    .description("Request payload size")
    .baseUnit("bytes")
    .publishPercentileHistogram()
    .minimumExpectedValue(128)
    .maximumExpectedValue(1_048_576)
    .register(registry);
~~~

In this example, `min` is 128 bytes and `max` is 1 MiB (1,048,576 bytes). Recorded values must use the same unit:

~~~java
payloadSize.record(requestBody.length);
~~~

If `baseUnit` is bytes but the code records kilobytes, the histogram will be misinterpreted in scale. Base unit is descriptive metadata and does not automatically convert recorded numbers. Keep units consistent across code, min/max, SLOs, and dashboards.

`DistributionSummary` can also declare SLOs using numeric thresholds:

~~~java
DistributionSummary payloadSize = DistributionSummary
    .builder("api.request.payload.size")
    .baseUnit("bytes")
    .publishPercentileHistogram()
    .minimumExpectedValue(128)
    .maximumExpectedValue(1_048_576)
    .serviceLevelObjectives(16_384, 65_536, 262_144)
    .register(registry);
~~~

The thresholds are 16 KiB, 64 KiB, and 256 KiB respectively if the application records bytes. Pick thresholds based on operational questions, such as the ratio of payloads within a recommended limit.

## 5. Selecting the expected range from real data

Do not pick min/max solely from the largest value ever seen. A single unusual outlier can make the histogram domain much wider and raise bucket costs for every observation.

A practical workflow:

1. Collect initial data with a reasonable setup or review existing measurement data.
2. Identify the common region, regions requiring differentiation, and critical tail regions.
3. Choose `min` low enough to observe meaningful small values.
4. Choose `max` high enough to cover the tail needing diagnosis.
5. Add SLO boundaries at business thresholds requiring monitoring.
6. Inspect bucket counts, time series counts, memory, and scrape duration after deployment.
7. Tune based on operational data rather than widening the range by default.

For example, with a read API, the observed distribution is as follows:

| Latency region | Observation share |
|---|---:|
| 1–50 ms | 35% |
| 50–100 ms | 40% |
| 100–300 ms | 20% |
| 300 ms–1 s | 4% |
| 1–5 s | 0.9% |
| Over 5 s | 0.1% |

If the goal is tracking the API's p95 and p99, a range of 1 ms to 5 s can be a reasonable starting point. However, the 0.1% of requests over 5 s can still matter if they represent stalling errors. Evaluate whether tail requests need a separate metric, timeout alerting, or a `LongTaskTimer`.

For payloads, inspect minimum size, median, p95, p99, and business limits. A range of 128 bytes to 1 MiB may fit small upload APIs; endpoints receiving large files require a different range. Do not copy the same min/max across all meters.

## 6. How do min/max affect cost?

Histograms create many buckets to describe distributions. With time-series backends like Prometheus, each bucket typically adds a series for every combination of metric name and tags. When multiple tags exist, series counts multiply across the values of each dimension.

For example, a histogram has:

- 20 buckets.
- 4 method values.
- 5 status values.
- 3 region values.

The number of bucket series is roughly 20 × 4 × 5 × 3 = 1,200, excluding count, sum, and other statistics series. This illustrates how cardinality multiplies; exact bucket counts depend on the registry, configuration, and SLO boundaries.

Widening the min/max range can increase the number of generated buckets to cover the broader domain. At the same time, adding high-cardinality tags can multiply series counts many times over. Therefore, tune range and tags as two parts of the same cardinality budget.

Ways to reduce cost:

- Enable percentile histograms only on meters needing quantile analysis.
- Choose min/max suited to the meaningful value domain.
- Keep tag value counts finite and stable.
- Add SLO boundaries only when serving operational decisions.
- Never put IDs, full URLs, or request contents into tags.
- Monitor series count and storage cost after deployment.

## 7. Per-meter configuration with Spring Boot

Spring Boot Actuator allows configuring distributions per meter name via metrics properties. Example for HTTP server requests:

~~~properties
management.metrics.distribution.percentiles-histogram.http.server.requests=true
management.metrics.distribution.minimum-expected-value.http.server.requests=1ms
management.metrics.distribution.maximum-expected-value.http.server.requests=5s
management.metrics.distribution.slo.http.server.requests=100ms,300ms,1s
~~~

These properties:

- Enable percentile histograms for the `http.server.requests` meter.
- Set the expected range from 1 ms to 5 s.
- Add SLO boundaries at 100 ms, 300 ms, and 1 s.

Syntax and property names must be verified against the Spring Boot version in use. If settings have no effect, check property binding, actual meter name, and the metrics endpoint instead of assuming auto-configuration applied successfully.

For custom meters, configure directly in the builder or use `MeterFilter`/`DistributionStatisticConfig` when applying centralized policy. Avoid configuring the same meter via multiple mechanisms unless you understand their precedence and merging behavior.

## 8. Centralized configuration using MeterFilter

When a range needs to be applied to a group of meters, a filter can supply distribution config at registration time. The example below illustrates configuring a histogram for a specific `DistributionSummary`:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.distribution.DistributionStatisticConfig;

registry.config().meterFilter(
    new MeterFilter() {
        @Override
        public DistributionStatisticConfig configure(
                Meter.Id id,
                DistributionStatisticConfig config) {
            if (!id.getName().equals("api.request.payload.size")) {
                return config;
            }

            return DistributionStatisticConfig.builder()
                .minimumExpectedValue(128.0)
                .maximumExpectedValue(1_048_576.0)
                .percentilesHistogram(true)
                .build()
                .merge(config);
        }
    }
);
~~~

This example illustrates attaching distribution configuration during meter registration. The min/max values are numbers in the unit recorded by `DistributionSummary`—bytes in this case.

Filters must be registered before the meter is created. An existing meter is not reconfigured simply because a new filter is added to the registry. In Spring Boot applications, configuring via properties or an early-initialized customizer is usually easier to manage.

If applying a filter across multiple meters, check conditions on meter name and type so you do not apply the same numeric range to quantities with different units. For example, 5,000 could mean milliseconds in a duration metric, but bytes in a `DistributionSummary`.

## 9. Distinguishing histograms, percentiles, and SLOs

These three mechanisms are related but not synonymous:

| Mechanism | Meaning | Suitable when |
|---|---|---|
| Percentile histogram | Exports buckets so the backend computes quantiles on aggregated data | Need p95/p99 aggregable across multiple instances |
| Client-side percentile | Computes quantiles per process/registry | Need local quantiles and accept inability to accurately aggregate across instances |
| SLO boundary | Adds specific boundaries to count observations meeting a threshold | Need to measure ratio of requests under 100 ms or payloads under 64 KiB |

`minimumExpectedValue` and `maximumExpectedValue` primarily shape the bucket domain of distribution histograms. They do not create an SLO on their own, nor do they guarantee p99 lies within the expected range.

With Prometheus, histogram buckets can be aggregated across instances and then evaluated with `histogram_quantile(...)`. With client-side percentiles, each instance computes quantiles locally; do not average local p99s to derive the system-wide p99.

If exact SLOs by threshold are needed, declare specific boundaries and verify the backend exports the corresponding buckets. Do not infer an SLO compliance rate from a single p95 value.

## 10. Testing range configuration

Meters can be tested with `SimpleMeterRegistry` to confirm the builder registers the meter and recordings work. However, `SimpleMeterRegistry` does not fully simulate how real backend histograms generate and export buckets. To verify bucket counts or series names, use the registry corresponding to the backend in integration tests.

Example testing a Timer recording durations:

~~~java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DistributionRangeTest {

    @Test
    void timerRecordsDurationsWithConfiguredExpectedRange() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Timer timer = Timer.builder("api.request.duration")
                .minimumExpectedValue(Duration.ofMillis(1))
                .maximumExpectedValue(Duration.ofSeconds(5))
                .register(registry);

            timer.record(Duration.ofMillis(120));

            assertEquals(1, timer.count());
            assertEquals(
                120.0,
                timer.totalTime(TimeUnit.MILLISECONDS)
            );
        }
    }
}
~~~

This test verifies duration recording and count. It does not prove the percentile histogram has the desired bucket count or resolution.

Integration tests with a Prometheus registry should verify:

- Histogram buckets are exported for the target meter.
- SLO boundaries appear accurately.
- Values near min, inside the range, and above max behave according to expected registry behavior.
- Series count stays within budget.
- p95/p99 queries work when aggregating across multiple instances.

## 11. Common pitfalls

- **Treating min/max as validation:** they configure the statistical domain; they do not reject requests or payloads.
- **Setting max too low:** tail latency may lack sufficient granularity for diagnosis.
- **Setting min too high:** loses resolution in meaningful low-value regions.
- **Using the same range for every meter:** durations, bytes, and item counts have different units and ranges.
- **Confusing range with SLOs:** min/max do not replace business boundaries.
- **Enabling histograms on all meters:** bucket and time series counts can grow substantially.
- **Forgetting to enable percentile histograms:** setting min/max alone does not guarantee the backend receives buckets for quantile calculation.
- **Inconsistent units:** `baseUnit` describes the measurement; it does not automatically convert recorded data.
- **Testing only with `SimpleMeterRegistry`:** does not fully verify the bucket format of the real backend.
- **Modifying range after meter registration:** a new builder or filter does not reconfigure an already-registered meter; configure prior to registration or roll out changes cleanly.

## 12. Selection and implementation checklist

- [ ] Identify the meter's quantity and unit.
- [ ] Enable histograms only when quantile analysis on the backend is genuinely needed.
- [ ] Choose `minimumExpectedValue` low enough for important observation regions.
- [ ] Choose `maximumExpectedValue` high enough for tails requiring diagnosis.
- [ ] Add separate SLO boundaries for business thresholds.
- [ ] Estimate bucket and time series counts based on tag cardinality.
- [ ] Configure the range before meters are registered.
- [ ] Verify behavior of values outside the expected range on the real registry.
- [ ] Use `Duration` for `Timer` and the same numeric unit for `DistributionSummary`.
- [ ] Verify buckets, SLOs, and p95/p99 queries in integration tests.
- [ ] Monitor scrape, memory, and storage costs after deployment.

Choose `minimumExpectedValue` and `maximumExpectedValue` based on observed distributions and the regions requiring diagnosis. A reasonable range helps histograms focus resources on meaningful values, while SLO boundaries express concrete operational thresholds. Combining range, tags, and backend testing keeps metrics sufficiently detailed while keeping costs controlled.
