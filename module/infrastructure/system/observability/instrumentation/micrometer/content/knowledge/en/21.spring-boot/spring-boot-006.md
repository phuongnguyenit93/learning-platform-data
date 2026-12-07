# Configuring Percentiles, Histograms, and Thresholds per Meter Name

Spring Boot allows configuring Micrometer distribution statistics per meter name directly in `application.yml` or `application.properties`. This enables an application to turn on histograms for Timers that need p95 aggregated across multiple instances, pick a few percentiles for dashboards, or declare SLO thresholds for a specific group of meters without modifying every builder call.

These properties are applied by Spring Boot through **PropertiesMeterFilter**. The key rule is that configuration matches by **meter name prefix**: the meter name must start with the configuration key, the longest matching key takes precedence, and the special key `all` can serve as a global default. Per-meter configuration does not create new meters; it only adjusts statistics for meters registered with matching names.

## 1. Why Configure per Meter Name?

Timers and DistributionSummaries can record count, total value, and distribution statistics. However, not every meter needs the same level of detail.

For example:

- `http.server.requests` needs a histogram to compute p95/p99 after aggregating data across multiple instances.
- `orders.checkout.duration` needs buckets at 100 ms, 300 ms, and 1 second to track processing thresholds.
- `message.payload.size` needs byte-based thresholds to see how many payloads stay within limits.
- An internal Timer only needs count and total time, without extra percentiles or histograms.

Enabling histograms and percentiles for every meter can consume extra memory for distribution structures and force the backend to store many more time series. Per-name configuration applies detail where there is a specific operational question.

Spring Boot supports the following property groups:

| Property | Purpose |
|---|---|
| `percentiles` | Compute and publish percentiles on the application side |
| `percentiles-histogram` | Publish histogram buckets so the backend can compute aggregatable percentiles |
| `slo` | Create buckets at chosen Service Level Objective thresholds |
| `minimum-expected-value` | Lower bound of the expected value range |
| `maximum-expected-value` | Upper bound of the expected value range |
| `expiry` | Accumulation duration of a statistics window |
| `buffer-length` | Number of windows retained in the ring buffer |

These properties primarily affect Timer, LongTaskTimer, and DistributionSummary. A standard Counter has no duration distribution or histogram to configure in the same way.

## 2. Meter Name Matching Rules

Per-meter properties apply to meter IDs whose names start with the configuration key. Keys are neither regular expressions nor tag names.

Suppose an application registers the following meters:

- `http.server.requests`
- `http.server.requests.internal`
- `http.client.requests`
- `orders.checkout.duration`

Configuration with the key `http.server.requests` applies to meters starting with that prefix, including `http.server.requests.internal`. It does not apply to `http.client.requests`.

If multiple keys match a meter name, **the longest prefix key wins**. Example:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        all: false
        http.server.requests: true
        http.server.requests.internal: false
~~~

In this example:

- By default, no meters publish percentile histograms.
- Meters starting with `http.server.requests` enable histograms.
- Meters starting with `http.server.requests.internal` match the longer key and disable histograms.

The `all` key sets a global default for all meters. You can use it as a baseline and override specific meter groups with concrete prefixes. Prefix matching and longest-key precedence also apply to other per-meter properties such as `percentiles`, `slo`, and expected values.

Note: the prefix is the meter name in application code, such as `http.server.requests`. Do not use names already transformed by an exporter's NamingConvention, such as Prometheus's `http_server_requests_seconds`. Meter names in `/actuator/metrics` are also the original names before backend normalization.

## 3. Complete Configuration Example in application.yml

The following example configures histograms, percentiles, SLOs, and value bounds for several meters:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        all: false
        http.server.requests: true
        orders.checkout.duration: true

      percentiles:
        http.server.requests:
          - 0.50
          - 0.95
          - 0.99

      slo:
        http.server.requests:
          - 100ms
          - 300ms
          - 1s
        orders.checkout.duration:
          - 100ms
          - 300ms
          - 1s

      minimum-expected-value:
        http.server.requests: 1ms
        orders.checkout.duration: 1ms

      maximum-expected-value:
        http.server.requests: 10s
        orders.checkout.duration: 10s

      expiry:
        http.server.requests: 1m
        orders.checkout.duration: 1m

      buffer-length:
        http.server.requests: 3
        orders.checkout.duration: 3
~~~

This configuration means:

- Only two meter groups enable percentile histograms.
- `http.server.requests` also has p50, p95, and p99 percentiles computed on the application side.
- Both Timers have buckets at 100 ms, 300 ms, and 1 second.
- The expected value range is from 1 ms to 10 seconds.
- Time-window statistics use a one-minute window and keep three windows.

The dot-separated keys in YAML are meter names. An equivalent `application.properties` format can be used:

~~~properties
management.metrics.distribution.percentiles-histogram.all=false
management.metrics.distribution.percentiles-histogram.http.server.requests=true
management.metrics.distribution.percentiles-histogram.orders.checkout.duration=true
management.metrics.distribution.percentiles.http.server.requests=0.50,0.95,0.99
management.metrics.distribution.slo.http.server.requests=100ms,300ms,1s
management.metrics.distribution.minimum-expected-value.http.server.requests=1ms
management.metrics.distribution.maximum-expected-value.http.server.requests=10s
management.metrics.distribution.expiry.http.server.requests=1m
management.metrics.distribution.buffer-length.http.server.requests=3
~~~

Property names and binding behavior should be checked against the Spring Boot version used by the project. These per-meter groups are documented across current Spring Boot 3.x and 4.x branches.

## 4. Distinguishing `percentiles` from `percentiles-histogram`

The two properties are often confused because both relate to p50, p95, or p99, yet they produce two different forms of data.

### Application-Side Percentiles

The `percentiles` property instructs Micrometer to compute quantiles inside the application and publish the results:

~~~yaml
management:
  metrics:
    distribution:
      percentiles:
        orders.checkout.duration:
          - 0.50
          - 0.95
          - 0.99
~~~

This is useful when the backend does not support computing percentiles from histograms or dashboards only need a fixed set of quantiles. However, percentiles are computed individually per meter ID—meaning per name and tag combination. You cannot average p95 values across instances to derive an accurate service-wide p95.

### Backend-Side Histograms

The `percentiles-histogram` property instructs Micrometer to publish buckets so the backend can compute percentiles:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        orders.checkout.duration: true
~~~

Histograms are suitable when the backend can aggregate buckets across multiple instances or tag dimensions before computing percentiles. With Prometheus, queries typically use `histogram_quantile` over summed buckets.

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(orders_checkout_duration_seconds_bucket[5m])
  )
)
~~~

The metric name and unit in the query are examples. Actual names depend on the meter name, base unit, and registry NamingConvention.

| Criterion | `percentiles` | `percentiles-histogram` |
|---|---|---|
| Where percentiles are computed | In the application | In the backend |
| Published data | Pre-computed p50/p95/p99 values | Histogram buckets |
| Cross-instance aggregation | Cannot accurately merge standalone percentiles | Can sum buckets and then compute percentiles |
| Query flexibility | Only configured quantiles | Can compute arbitrary quantiles from the histogram |
| Cost | Percentile series and statistics buffer | Multiple buckets, memory, and backend series |

Both can be enabled, but only do so when there is a distinct need for both fixed-percentile dashboards and histogram queries. If the backend supports aggregatable histograms, histograms are usually the more flexible choice.

## 5. Configuring SLO Thresholds with `slo`

The `slo` property declares bucket boundaries based on operational targets. For Timer, values are durations; for DistributionSummary, values are numbers in the unit recorded by the application.

Timer example:

~~~yaml
management:
  metrics:
    distribution:
      slo:
        orders.checkout.duration:
          - 100ms
          - 300ms
          - 1s
~~~

These buckets help answer questions such as how many checkouts completed within 300 ms. An SLO histogram is a cumulative histogram at the specified boundaries. With Prometheus, the bucket with a 300 ms bound contains the count of observations not exceeding that limit.

DistributionSummary example measuring payload size in bytes:

~~~yaml
management:
  metrics:
    distribution:
      slo:
        message.payload.size:
          - 1024
          - 16384
          - 65536
~~~

These values correspond to 1 KiB, 16 KiB, and 64 KiB if application code records bytes. Spring Boot accepts DistributionSummary values as numbers; it does not automatically know the business unit unless the application describes the meter clearly.

SLO buckets provide the data to compute threshold compliance ratios. They do not automatically create alerts, set success percentage targets, or compute error budgets. Querying and alerting systems still must define the denominator, evaluation window, and target ratio.

Illustrative PromQL example for the ratio of requests whose duration does not exceed 300 ms:

~~~promql
sum(rate(orders_checkout_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(orders_checkout_duration_seconds_count[5m]))
~~~

Verify the actual metric name, bucket label, and exported unit before using the query. For a Timer with a base unit of seconds, 300 ms corresponds to 0.3 seconds.

## 6. Bounding the Value Range with Minimum and Maximum

When percentile histograms are enabled, Micrometer needs to know the observed value range to select appropriate buckets. Two properties bound that range:

- `minimum-expected-value`: lower bound of expected values.
- `maximum-expected-value`: upper bound of expected values.

Example for Timer:

~~~yaml
management:
  metrics:
    distribution:
      minimum-expected-value:
        database.query.duration: 1ms
      maximum-expected-value:
        database.query.duration: 5s
      percentiles-histogram:
        database.query.duration: true
~~~

For Timer and LongTaskTimer, values can be written as a `Duration`. If the unit is omitted, Spring Boot interprets `Duration` in milliseconds. Always state the unit explicitly so configuration is readable and avoids mistakes.

For DistributionSummary, values are numeric in the quantity the meter records:

~~~yaml
management:
  metrics:
    distribution:
      minimum-expected-value:
        message.payload.size: 1
      maximum-expected-value:
        message.payload.size: 1048576
      percentiles-histogram:
        message.payload.size: true
~~~

In this example, the expected range is 1 to 1,048,576 bytes if the application records bytes. Do not use `1ms` or `5s` for DistributionSummary simply because the property name matches the Timer configuration.

Bounding the range reduces histogram bucket counts and memory overhead. If the upper bound is too low, larger valid values can still appear, but the histogram loses expected granularity in that region. If the lower or upper bound does not reflect real data, distribution analysis becomes less useful. Choose the range based on operational data and business limits.

## 7. Tuning `expiry` and `buffer-length`

Some Micrometer distribution statistics are time-windowed. Two properties control the ring buffer:

- `expiry`: duration of each sub-window.
- `buffer-length`: number of sub-windows retained.

Example:

~~~yaml
management:
  metrics:
    distribution:
      expiry:
        orders.checkout.duration: 1m
      buffer-length:
        orders.checkout.duration: 3
~~~

With a one-minute expiry and a buffer length of three, the retention span for time-windowed statistics is approximately three minutes. Windowed percentiles or max reflect recent data, not the unbounded history of the entire application lifetime.

Short windows react quickly to changes but can fluctuate heavily when sample counts are low. Long windows smooth out numbers but may react slowly when latency shifts abruptly.

The default value of `expiry` may depend on the registry step; the default `buffer-length` in common Micrometer configurations is three. Confirm the registry and version in use before relying on defaults. Also distinguish the in-application statistics window from backend query windows, such as Prometheus `rate(...[5m])`.

## 8. Configuration by Meter Type

Different meters require different threshold values and units.

| Meter | Suitable configuration | Example |
|---|---|---|
| Timer | Percentiles, histogram, Duration-based SLO, Duration-based expected range | `orders.checkout.duration` |
| LongTaskTimer | Histogram/percentiles and long-duration thresholds | `jobs.reconciliation.active` |
| DistributionSummary | Percentiles, histogram, numeric SLO, and numeric expected range | `message.payload.size` |
| Counter | Typically does not use these distribution configurations | `orders.created` |
| Gauge | Typically does not use Timer/Summary distribution histograms | `jobs.queue.size` |

Example declaring meters in Java:

~~~java
Timer checkoutTimer = Timer.builder("orders.checkout.duration")
    .description("Checkout processing duration")
    .register(meterRegistry);

DistributionSummary payloadSize = DistributionSummary
    .builder("message.payload.size")
    .description("Payload size")
    .baseUnit("bytes")
    .register(meterRegistry);
~~~

Properties in `application.yml` are applied when these meters are registered in the Spring-managed registry. If a meter is not created, per-meter configuration does not create that meter on its own.

Avoid adding `publishPercentiles`, `publishPercentileHistogram`, or `serviceLevelObjectives` in the builder merely to duplicate configuration already set in Spring Boot properties. Choose one primary configuration source to avoid confusion when multiple layers customize distribution statistics.

## 9. Configuration by Name, Not by Tag

Per-meter properties select meters by name prefix. They do not target a specific tag combination.

For example, the configuration:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

applies to every meter whose name starts with `http.server.requests`, regardless of the values of `method`, `uri`, `status`, or `outcome` tags. If you need to enable histograms only for a specific tag group, use a MeterFilter and inspect `Meter.Id` along with tags in Java configuration.

Whichever approach you choose, control cardinality. Histograms multiply bucket counts by every tag combination and every instance. Do not use request ID, user ID, order ID, or URLs containing identifiers as tags.

One meter name can be exported as many time series due to tags. Enabling histograms for a meter with many tag combinations will significantly increase series counts. Per-name configuration scopes which meters are affected; it does not limit the number of tag values on its own.

## 10. Verifying Meter Names and Applied Configuration

You can use the Actuator metrics endpoint to verify that a meter exists:

~~~text
GET /actuator/metrics/http.server.requests
GET /actuator/metrics/orders.checkout.duration
~~~

This endpoint must be exposed per Actuator configuration. The selector name is the meter name in application code, not the backend-normalized name. You can add the `tag=KEY:VALUE` query parameter to filter a tag combination.

The metrics endpoint is useful for inspecting basic meters and measurements. To verify that histogram buckets or SLO buckets are actually exported, check the registry's endpoint/exporter or data in the backend. For example, with Prometheus you can check `/actuator/prometheus` and look for `_bucket`, `_count`, and `_sum` series under the normalized name.

If histograms do not appear, check in order:

1. Whether the meter is registered and the configured name matches its prefix.
2. Whether the histogram property is enabled for that meter or overridden by a longer specific key.
3. Whether the registry/backend supports exporting histograms.
4. Whether another MeterFilter denied or altered the meter's configuration.
5. Whether you are querying the normalized metric name instead of the original name when calling the Actuator metrics endpoint.

## 11. Testing Configuration with Spring Boot

An integration test can boot the ApplicationContext with per-meter properties and inspect the Timer's snapshot:

~~~java
@SpringBootTest(properties = {
    "management.metrics.distribution.percentiles-histogram.orders.checkout.duration=true",
    "management.metrics.distribution.slo.orders.checkout.duration=100ms,300ms"
})
class DistributionPropertiesTest {

    @Autowired
    MeterRegistry registry;

    @Test
    void appliesHistogramConfigurationToNamedTimer() {
        Timer timer = Timer.builder("orders.checkout.duration")
            .register(registry);

        timer.record(Duration.ofMillis(80));
        timer.record(Duration.ofMillis(250));
        timer.record(Duration.ofMillis(700));

        HistogramSnapshot snapshot = timer.takeSnapshot();

        assertEquals(3, timer.count());
        assertTrue(snapshot.histogramCounts().length > 0);
    }
}
~~~

The test uses the exact meter name declared in properties. It verifies that the Timer receives data and the snapshot contains buckets. Depending on the registry, snapshot and histogram representations can differ; if you need to verify the exact exported boundaries, inspect the target registry's payload or run an exporter integration test.

Additional test cases to consider:

- A meter whose name does not match the prefix does not receive that configuration.
- A more specific prefix overrides a more general prefix.
- `all` applies as the global baseline.
- Timer accepts Duration-based SLOs.
- DistributionSummary accepts numeric SLOs.
- Changing `expiry` and `buffer-length` does not alter the underlying cumulative count.
- Custom MeterFilters do not accidentally override the intended configuration.

## 12. Distinguishing Properties, MeterFilter, and Builder

Spring Boot offers three common places to configure meters:

| Configuration method | Suitable scope |
|---|---|
| Per-meter properties | Selecting by meter name prefix, convenient for environment configuration |
| MeterFilter | Advanced selection logic, such as based on tags or custom conditions |
| Meter builder | Configuring directly where the meter is created, fitting configuration intrinsic to a specific instrumentation |

Properties fit when operations teams want to adjust percentiles or SLOs without modifying source code. MeterFilter fits when rules depend on tags or require conditional logic. The builder fits when a meter carries fixed configuration by component design.

Spring Boot automatically applies MeterFilter beans to managed registries. When using Spring Boot, inject the Spring-managed MeterRegistry rather than registering meters through the global static registry if you want application customizers and filters to take effect.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using the exporter name instead of the meter name in properties | Configuration does not match | Use the original name from Java code |
| Thinking the config key is an exact match | Enables configuration for all meters starting with that prefix | Design prefixes deliberately |
| Not knowing longest key wins | A specific configuration silently overrides a general one | Check all matching prefixes |
| Enabling histograms for `all` | Unnecessary memory and series growth | Enable only for meters requiring distribution analysis |
| Using `percentiles` when cross-instance aggregation is needed | Application-side percentiles cannot be accurately merged | Use `percentiles-histogram` |
| Mistaking SLO buckets for complete alerts | Missing target ratio or error budget | Write separate queries and alert policies |
| Using Duration for DistributionSummary | Wrong unit or binding failure | Use numeric values matching the chosen unit |
| Setting expected range too wide | Increases bucket counts and cost | Choose value bounds based on real data |
| Setting expected range too narrow | Lacks granularity in important regions | Check both valid large and small values |
| Enabling histograms on meters with high-cardinality tags | Backend series count surges | Limit tags and meter scope |
| Configuring properties when the meter has not been created | No data to export | Register the meter and verify via Actuator |

## 14. Deployment Checklist

- [ ] Identify the exact meter names used in application code.
- [ ] Use intentional prefixes and understand the longest-match-wins rule.
- [ ] Use `all` as default only when genuinely needed.
- [ ] Choose application-side percentiles or backend histograms based on aggregation capability.
- [ ] Declare SLO boundaries according to the operational questions to answer.
- [ ] Use Duration for Timer/LongTaskTimer and numeric values for DistributionSummary.
- [ ] Bound minimum/maximum expected values to the valid data domain.
- [ ] Choose `expiry` and `buffer-length` according to the observation window.
- [ ] Estimate memory and series count when enabling histograms.
- [ ] Control tag cardinality.
- [ ] Verify meters via the Actuator metrics endpoint.
- [ ] Check buckets and percentiles at the target exporter/backend.
- [ ] Test cases where general and specific prefixes override each other.

Spring Boot per-meter distribution properties let you tune statistics per meter name without repeating configuration in every builder. Choose percentiles, histograms, and SLOs based on the questions you need to answer; use clear name prefixes, understand longest-key precedence, and bound value ranges to control cost. Finally, verify actual meters and buckets at the registry/backend, since configuration only takes effect when the corresponding meter is registered and the exporter supports that data representation.

## References

- [Spring Boot Metrics — Per-meter Properties](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Micrometer Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
