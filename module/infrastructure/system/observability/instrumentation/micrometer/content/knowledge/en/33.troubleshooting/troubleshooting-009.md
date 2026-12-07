# Missing percentiles or buckets due to configuration or unsupported backend

When viewing a dashboard, you may only see recording counts (`count`), total time (`sum`), or maximum value (`max`), without seeing p50/p95/p99 or histogram buckets. This does not necessarily mean the Timer or DistributionSummary is not working. Micrometer does not enable all distribution statistics by default; percentile histograms must be configured, and the receiving system must understand and output the corresponding data type.

Before editing a dashboard, distinguish three data forms: percentiles computed right inside the application, histogram buckets sent for the backend to compute percentiles, and SLO buckets specified by the application. These three forms differ in configuration, aggregability, and backend support.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this lesson traces from meter configuration to the registry, exposition endpoint, and backend queries to pinpoint exactly why percentiles or buckets are not appearing.

## 1. Distinguishing count/sum, percentiles, and histogram buckets

Timer and DistributionSummary record numerical observations. From the same set of observations, Micrometer can export multiple kinds of statistics:

| Data | How it is created | What is it used for? | Aggregable across instances? |
| --- | --- | --- | --- |
| `count` | Counts observations | Throughput, execution count | Yes, if backend supports counter aggregation |
| `sum` | Sums recorded values | Computing averages alongside count | Yes |
| `max` | Largest value in statistics window | Detecting recent spikes | Should not be summed/aggregated like histograms |
| Client-side percentile | Micrometer estimates percentiles inside the app | p50/p95/p99 per Meter ID | No; percentiles across instances cannot be validly summed or averaged |
| Percentile histogram | Micrometer exports pre-selected buckets | Backend computes quantiles over query window | Yes, by summing buckets before computing quantiles |
| SLO buckets | Buckets at thresholds specified by the app | Share of observations within SLO thresholds | Yes, if registry/backend exports corresponding buckets |

For example, `count=1000` and `sum=250` tell you there were 1000 observations totaling 250 units. These two numbers are insufficient to derive p95. Computing percentiles requires client-computed quantiles or histogram distribution data.

### Client-side percentile

Micrometer computes percentiles in-process and exports values with a `quantile` tag or the backend's equivalent representation. For example, `publishPercentiles(0.5, 0.95)` requests p50 and p95. This value only describes that specific Meter ID—that is, that meter's name and tag set. If the application has multiple instances, you cannot average p95 across instances to obtain a service-wide p95.

### Percentile histogram

Micrometer records observations into a histogram and exports the buckets. The backend uses its query language to compute percentiles. With Prometheus, use `histogram_quantile()`. Buckets from multiple instances or tag groups can be summed prior to calculating quantiles, making this usually the right choice for service-wide dashboards.

### SLO buckets

SLO buckets are fixed boundaries you choose, such as 100 ms, 300 ms, and 1 second. They are useful when the main question is "what percentage of requests finish within 300 ms?" SLO buckets do not produce p95 on their own without enough suitable buckets for backend quantile interpolation, but they let you calculate threshold compliance rates directly.

## 2. Percentile histograms are not enabled by default

For Timer and DistributionSummary, Micrometer does not enable client-side percentiles or percentile histograms by default. Therefore, seeing only `count`, `sum`, and `max` is normal behavior when distribution statistics have not been configured.

For a Prometheus Timer, default exposition typically includes series corresponding to:

```text
checkout_operation_duration_seconds_count
checkout_operation_duration_seconds_sum
checkout_operation_duration_seconds_max
```

When percentile histograms or SLO boundaries are enabled, the registry can also output bucket series:

```text
checkout_operation_duration_seconds_bucket{le="0.1"}
checkout_operation_duration_seconds_bucket{le="0.3"}
checkout_operation_duration_seconds_bucket{le="1.0"}
checkout_operation_duration_seconds_bucket{le="+Inf"}
```

These are examples of Prometheus-normalized names; exact names depend on meter name, base unit, tags, and registry version. With classic histograms, buckets are cumulative counters: bucket `le="0.3"` holds all observations less than or equal to 0.3 seconds. The `+Inf` bucket must equal the total count.

## 3. Enabling histograms with Spring Boot properties

Spring Boot allows configuring distributions by meter name prefix. Example enabling percentile histograms for Timer `checkout.operation.duration`, while bounding the expected value range and adding SLO thresholds:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        checkout.operation.duration: true
      minimum-expected-value:
        checkout.operation.duration: 1ms
      maximum-expected-value:
        checkout.operation.duration: 10s
      slo:
        checkout.operation.duration:
          - 100ms
          - 300ms
          - 1s
```

Meaning of these properties:

| Property | Effect |
| --- | --- |
| `percentiles-histogram` | Requests exporting a histogram so the backend can compute percentiles if supported by the registry |
| `minimum-expected-value` | Lower bound of the selected bucket range |
| `maximum-expected-value` | Upper bound of the selected bucket range |
| `slo` | Adds buckets at the specified SLO boundaries |
| `percentiles` | Requests Micrometer to compute and export client-side percentiles |
| `expiry`, `buffer-length` | Controls the time-decaying distribution statistics window |

Keys under `management.metrics.distribution.*` match by meter name prefix; the most specific configuration wins. The example above enables histograms only for the named meter, avoiding adding buckets to all meters unnecessarily.

If you want to configure client-side percentiles instead of histograms, you can add:

```yaml
management:
  metrics:
    distribution:
      percentiles:
        checkout.operation.duration:
          - 0.5
          - 0.95
          - 0.99
```

Percentile values range from 0.0 to 1.0: `0.5` is p50, `0.95` is p95, and `0.99` is p99. Client-side percentiles do not replace histograms when aggregation across multiple instances is required.

Do not enable both forms simultaneously just thinking more data is better. Pick the form matching your backend and query questions; exporting both percentiles and histograms increases series count, memory, and ingest cost.

## 4. Configuring directly on Timer.Builder

If the application registers the Timer manually, you can configure distribution statistics directly on the builder:

```java
import java.time.Duration;

import io.micrometer.core.instrument.Timer;

Timer timer = Timer.builder("checkout.operation.duration")
        .description("Time spent processing checkout")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(10))
        .register(registry);
```

`publishPercentileHistogram()` requests histogram buckets to be exported if the registry supports percentile aggregation. `serviceLevelObjectives(...)` adds fixed buckets at the thresholds you want to track. `minimumExpectedValue(...)` and `maximumExpectedValue(...)` bound the bucket range and histogram footprint.

If only client-side percentiles are needed, use a separate configuration:

```java
Timer timer = Timer.builder("checkout.operation.duration")
        .publishPercentiles(0.5, 0.95, 0.99)
        .register(registry);
```

When testing Prometheus Java Client 1.x, do not configure both client-side quantiles and histograms on the same metric family. Newer Prometheus Java Client requires a metric family to have one consistent type; Micrometer prefers histograms when both are requested and may ignore client-side percentiles. Choose histograms and compute quantiles via PromQL when aggregation is needed.

## 5. DistributionSummary configuration differs from Timer in units

`DistributionSummary` also supports `publishPercentiles`, `publishPercentileHistogram`, `serviceLevelObjectives`, `minimumExpectedValue`, and `maximumExpectedValue`. Unlike Timer, summary does not automatically normalize durations to seconds; the value range depends on the data you record.

Example measuring payload size in bytes:

```java
import io.micrometer.core.instrument.DistributionSummary;

DistributionSummary payloadSize = DistributionSummary.builder("http.response.payload.size")
        .baseUnit("bytes")
        .publishPercentileHistogram()
        .serviceLevelObjectives(1_024, 10_240, 102_400)
        .minimumExpectedValue(1.0)
        .maximumExpectedValue(1_000_000.0)
        .register(registry);
```

For a summary measuring ratios between 0 and 1, default histogram buckets may not fit without bounding the range. You can scale values by 100 to represent percentages, then configure `maximumExpectedValue(100)` and SLOs such as 70, 80, and 90. The key is keeping units consistent across recording, metric name, bucket configuration, and dashboards.

## 6. The registry must support the requested data form

`publishPercentileHistogram()` does not force every backend to accept histograms. Micrometer only exports aggregable percentile histograms for registries capable of supporting them. Per Micrometer documentation, Prometheus and Atlas are systems able to compute percentiles from histograms; on systems without support, the percentile histogram flag may produce no buckets.

`serviceLevelObjectives(...)` is a way to request specific bucket boundaries. Micrometer can export histograms containing only SLO boundaries on some systems that do not support general percentile histograms, though the final output still depends on the adapter and metric types supported by the receiving backend.

| Receiving system | Approach | What to verify |
| --- | --- | --- |
| Prometheus | Percentile histogram or SLO buckets; compute quantiles via `histogram_quantile()` | Raw scrape has `_bucket`, `_count`, `_sum`; Prometheus registry/client version |
| Atlas | Percentile histogram and Atlas percentile queries | Backend accepts histograms and step/rollup configuration |
| Datadog | Distribution/histogram type depending on registry adapter and transport | Registry uses API or DogStatsD; backend metric type and query syntax |
| InfluxDB | Support depends on registry adapter, version, and export schema | Raw line protocol/measurement has needed fields/buckets or only count/sum |
| Backend supporting only simple gauges/summaries | May lack server-side buckets or percentiles | Use client-side percentiles if adapter/backend supports them, or change pipeline/registry |

Do not infer backend capabilities merely from the existence of `publishPercentileHistogram()` in the Micrometer API. Check the adapter docs for your exact version and inspect actual exported data.

## 7. Verifying the configuration applies to the right meter

One of the most common causes is configuration using the wrong meter name. Spring Boot properties match against the registered meter name, not a Java class name, an arbitrary endpoint name, or the Prometheus-normalized name.

Example registration code:

```java
Timer.builder("checkout.operation.duration")
        .register(registry);
```

Properties must use the exact Micrometer name:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        checkout.operation.duration: true
```

Do not use Prometheus names where dots became underscores like `checkout_operation_duration_seconds_bucket` as configuration keys. Also note that meters created by auto-instrumentation have different names from custom application meters.

Points to check:

- Exact meter name, including prefix and dots.
- Whether the meter is a `Timer` or `DistributionSummary`; Counter/Gauge do not have percentile histograms this way.
- Whether the meter was denied or renamed by a `MeterFilter`.
- Whether the `MeterFilter` configuring distribution is attached to the right registry.
- Whether the configuration is loaded in the active profile/environment.
- Whether the meter was registered before the configuration took effect.
- If multiple registries exist, check the configuration and output of each registry separately.

Distribution config is applied when the meter is registered. Changing properties or filters after a meter already exists does not automatically convert existing meters into histograms. In a running application, recreate the meter/registry or restart appropriately to confirm new configuration.

## 8. Using MeterFilter to configure a group of meters

If a meter comes from a shared library and its builder cannot be edited, you can use a `MeterFilter` to apply distribution configuration to a prefix or specific name:

```java
import java.time.Duration;

import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.distribution.DistributionStatisticConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class DistributionMetricsConfiguration {
    @Bean
    MeterFilter checkoutHistogramFilter() {
        return new MeterFilter() {
            @Override
            public DistributionStatisticConfig configure(
                    Meter.Id id, DistributionStatisticConfig config) {
                if (id.getName().equals("checkout.operation.duration")
                        && id.getType() == Meter.Type.TIMER) {
                    DistributionStatisticConfig checkoutConfig =
                            DistributionStatisticConfig.builder()
                                    .percentilesHistogram(true)
                                    .minimumExpectedValue(Duration.ofMillis(1).toNanos())
                                    .maximumExpectedValue(Duration.ofSeconds(10).toNanos())
                                    .build();
                    return checkoutConfig.merge(config);
                }
                return config;
            }
        };
    }
}
```

For Timers, numeric values in `DistributionStatisticConfig` are in nanoseconds. When using `Timer.Builder` or Spring Boot properties, prefer `Duration` for readability and to avoid unit mistakes. `merge(config)` preserves existing configuration per Micrometer precedence rules; check filter order and final configuration if multiple filters exist.

Do not configure histograms for all meters if only a few Timers need percentiles. Each bucket can create an additional time series per tag combination; enabling histograms globally easily spikes cardinality and backend cost.

## 9. Inspecting raw exposition instead of looking only at `/actuator/metrics`

The `/actuator/metrics/{name}` endpoint is useful for confirming a meter exists and reading basic statistics. However, this endpoint does not always represent all buckets in backend format. To verify Prometheus histograms, inspect raw exposition at `/actuator/prometheus` or call `PrometheusMeterRegistry.scrape()`.

Spring Boot example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
```

Expose only necessary endpoints and protect metrics endpoints per your environment's network/auth policies. When accessing `/actuator/prometheus`, look for the normalized meter name and series:

```text
checkout_operation_duration_seconds_bucket{le="0.1",...} 42
checkout_operation_duration_seconds_bucket{le="0.3",...} 91
checkout_operation_duration_seconds_bucket{le="1.0",...} 99
checkout_operation_duration_seconds_bucket{le="+Inf",...} 100
checkout_operation_duration_seconds_count{...} 100
checkout_operation_duration_seconds_sum{...} 18.4
```

If you only see `_count`, `_sum`, and `_max`, check histogram/SLO config and registry support. If `_bucket` appears on the endpoint while the dashboard lacks p95, the problem likely lies in scraping, relabeling, querying, or insufficient data.

## 10. Computing percentiles from histograms with PromQL

For classic histograms, buckets carry the `le` label as an upper bound and bucket values are cumulative counters. Computing p95 for a meter:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_operation_duration_seconds_bucket[5m])
  )
)
```

If you need to preserve the `outcome` dimension:

```promql
histogram_quantile(
  0.95,
  sum by (le, outcome) (
    rate(checkout_operation_duration_seconds_bucket[5m])
  )
)
```

To compute service-wide p95 across multiple instances, omit the `instance` label in `sum`; histogram buckets are summed first, and then `histogram_quantile` interpolates the quantile. Do not average per-instance p95 values.

For client-side percentiles, queries typically filter series with the `quantile="0.95"` label:

```promql
checkout_operation_duration_seconds{quantile="0.95"}
```

This series is only meaningful within the scope of the computed Meter ID. Do not sum or average quantiles across instances to infer an overall p95.

## 11. Computing SLO compliance rate from buckets

If you only care about the ratio of requests finishing within 300 ms, you do not necessarily need to compute p95. Using bucket `le="0.3"`, you can divide the rate of requests under the threshold by the total request rate:

```promql
sum(rate(checkout_operation_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(checkout_operation_duration_seconds_count[5m]))
```

The result is the proportion of observations with duration less than or equal to 300 ms over a 5-minute window. If grouping by outcome is needed, add the corresponding label to both numerator and denominator, or use `sum by (outcome)` to preserve that dimension.

SLO buckets must be configured in the right unit. With Timer, `Duration.ofMillis(300)` converts to 0.3 seconds in Prometheus exposition. With DistributionSummary, values are the raw measurements recorded by the application, such as bytes or percentages.

## 12. Checking new and legacy Prometheus registries

Micrometer supports two Prometheus adapters:

| Dependency | Prometheus Java Client | Notes |
| --- | --- | --- |
| `micrometer-registry-prometheus` | New Client 1.x | Modern choice; check strict metric family rules |
| `micrometer-registry-prometheus-simpleclient` | Legacy Client 0.x | For apps still depending on older client; differs in exposition and migration |

With Client 1.x, you cannot export client-side quantiles and histograms inside the same metric family as though they were a single valid metric type. Micrometer prioritizes histograms and drops quantiles if both are requested on the same metric name. This can cause the `quantile` label to be absent even though `percentiles` was configured.

Check the actual dependency on the runtime classpath and the migration guide for your Micrometer version. Do not rush to downgrade the registry or revert to the legacy client just to keep old queries; first migrate dashboards to histograms and `histogram_quantile()` if the backend supports it.

## 13. Testing histograms with PrometheusMeterRegistry

`SimpleMeterRegistry` is great for testing count and total time, but is not a good choice for verifying Prometheus bucket exposition. Use the Prometheus registry in tests to inspect raw output:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Timer;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.Test;

class PrometheusHistogramTest {
    @Test
    void exportsBucketsWhenHistogramIsEnabled() {
        try (PrometheusMeterRegistry registry =
                new PrometheusMeterRegistry(PrometheusConfig.DEFAULT)) {
            Timer timer = Timer.builder("checkout.operation.duration")
                    .publishPercentileHistogram()
                    .serviceLevelObjectives(
                            Duration.ofMillis(100),
                            Duration.ofMillis(300))
                    .minimumExpectedValue(Duration.ofMillis(1))
                    .maximumExpectedValue(Duration.ofSeconds(10))
                    .register(registry);

            timer.record(80, TimeUnit.MILLISECONDS);
            timer.record(250, TimeUnit.MILLISECONDS);
            timer.record(700, TimeUnit.MILLISECONDS);

            String scrape = registry.scrape();
            assertThat(scrape).contains("checkout_operation_duration_seconds_bucket");
            assertThat(scrape).contains("le=\"0.1\"");
            assertThat(scrape).contains("le=\"0.3\"");
            assertThat(scrape).contains("checkout_operation_duration_seconds_count");
        }
    }
}
```

The `io.micrometer.prometheusmetrics` package belongs to the Prometheus Java Client 1.x adapter. If the project uses the legacy adapter `micrometer-registry-prometheus-simpleclient`, the registry package and API differ; use the import matching your active dependency.

To confirm a configuration issue, write a control test creating a Timer without histograms enabled and asserting the exposition lacks `_bucket`, then enable histograms and verify buckets appear. Such a test proves the difference is due to configuration rather than the Prometheus endpoint or query.

## 14. Diagnosing by symptom

| Symptom | Possible cause | How to check and fix |
| --- | --- | --- |
| Only count/sum/max present | Histogram and SLO not enabled | Enable `percentiles-histogram` or `slo` for the right meter |
| Histogram enabled, yet no buckets | Registry does not support aggregable histograms | Check adapter/backend; try SLO boundaries or another backend |
| Has `quantile`, missing `_bucket` | Only client-side `percentiles` enabled | Enable percentile histograms if aggregation is needed |
| Has `_bucket`, missing p95 on dashboard | Query uses wrong name/unit or does not use `histogram_quantile` | Inspect raw exposition and PromQL |
| Property has no effect | Key uses wrong meter name or profile not loaded | Compare with code name and check effective configuration |
| Some Timers have buckets, others do not | Filter applies only to one group or different meter type | Check `MeterFilter`, prefix name, and type |
| Buckets do not cover real latency | Min/max expected values too narrow | Adjust expected range, add appropriate SLO boundaries |
| Too many buckets | Wide min/max range or too many tags | Bound range, enable only on needed meters, reduce cardinality |
| Has buckets, but numbers are 0 | No observations in query window or meter not recorded yet | Generate test traffic, widen time range, check scrape interval |
| `quantile` disappeared after upgrade | Prometheus Java Client 1.x or migration behavior | Switch to histograms and server-side queries |
| SLO threshold mismatch | Confusing ms, seconds, or summary units | Verify Timer/DistributionSummary unit and `le` label |
| Buckets on one instance, missing on another | Inconsistent config/profile/dependencies | Compare versions, configs, tag schemas, and runtime classpaths |

## 15. Investigation workflow when percentiles or buckets are missing

Follow these steps in order to avoid editing dashboards before data is exported:

1. **Confirm meter type:** verify the meter is a `Timer` or `DistributionSummary`, not a Counter/Gauge.
2. **Confirm configuration:** check `publishPercentiles`, `publishPercentileHistogram`, `serviceLevelObjectives`, or Spring Boot distribution properties.
3. **Confirm name:** match the meter name in code with the configuration key; do not use backend-normalized names.
4. **Confirm registry:** check the exact Prometheus/Atlas/Datadog/Influx adapter and running version.
5. **Confirm capability:** determine whether the registry/backend outputs aggregable histograms or SLO buckets.
6. **Check filters:** verify `MeterFilter` does not exclude the meter and distribution config applies at registration time.
7. **Generate observations:** record multiple distinct values to populate the histogram.
8. **Read raw exposition:** inspect `/actuator/prometheus` or scrape output; look for `_bucket`, `le`, `_count`, `_sum`, or `quantile`.
9. **Check queries:** use `histogram_quantile()` for buckets; use the quantile label for client-side percentiles; do not aggregate client quantiles across instances.
10. **Check units and timing:** verify seconds/milliseconds, `rate()` window, and scrape interval.
11. **Check migrations:** if Prometheus client or Micrometer was recently changed, compare raw output and metric family types.
12. **Assess cardinality:** enable histograms only on meters that need them and bound tags/buckets appropriately.

## 16. Principles for choosing configuration

| Need | Recommended configuration |
| --- | --- |
| Service-wide p95 on Prometheus | `publishPercentileHistogram()` or Spring Boot `percentiles-histogram`, then use `histogram_quantile()` |
| Share of requests below 300 ms threshold | SLO bucket at 300 ms and bucket/count ratio query |
| Backend lacks server-side histograms but accepts percentiles | `publishPercentiles(...)`, tracked per individual Meter ID |
| Limit memory/buckets | Set minimum/maximum expected values and enable histograms only on needed meters |
| Histograms for a library whose code cannot be modified | Use `MeterFilter` matching meter name |
| Payload size statistics | `DistributionSummary` with explicit base unit and value range |

Missing percentiles or buckets typically stem from one of three causes: configuration not enabled, configuration not matching the meter, or the registry/backend not supporting the requested data type. Inspect raw exposition first before editing queries. With Prometheus, percentile histograms allow summing buckets across instances and calculating quantiles server-side; when only checking an SLO threshold, fixed buckets are usually simpler and cheaper.

## References

- [Micrometer 1.18: Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Micrometer 1.18: Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Micrometer 1.18: Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
- [Spring Boot 3.5: Metrics and distribution properties](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html)
- [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Micrometer 1.13 Migration Guide: Histogram vs. Summary](https://github.com/micrometer-metrics/micrometer/wiki/1.13-Migration-Guide)
