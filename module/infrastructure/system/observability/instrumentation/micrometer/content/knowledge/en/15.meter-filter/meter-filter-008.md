# Configuring Distribution Statistics by Meter Group

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `Timer` and `DistributionSummary` can record the distribution of observed values. Depending on the backend, an application may need histograms, percentiles, or SLO thresholds to answer operational questions. If each meter is configured individually via its builder, multiple components may repeat the same setup and easily drift apart.

`MeterFilter` lets you apply statistics configuration by meter group directly at the `MeterRegistry`. Based on name, meter type, and tags in `Meter.Id`, a filter can enable percentile histograms, set SLOs, and constrain value bounds for a group of `Timer` or `DistributionSummary` meters. This lesson explains how to design those groups, choose the right units for each meter type, and verify configuration at the export endpoint.

## 1. Where Are Distribution Statistics Configured?

When an application records into a `Timer` or `DistributionSummary`, the meter stores basic statistics such as count and total value. If detailed distribution visibility is needed, Micrometer can add client-side percentiles or histogram buckets depending on configuration and registry.

Common configuration options include:

- `percentilesHistogram`: requests creating histogram buckets appropriate for registries that support them.
- `percentiles`: selects percentiles computed on the client side, such as p50, p95, and p99.
- `serviceLevelObjectives`: declares thresholds to observe, e.g., requests under 100 ms or payloads under 4 KiB.
- `minimumExpectedValue` and `maximumExpectedValue`: constrains the value domain for histograms, helping control bucket counts and memory cost.
- `expiry` and `bufferLength`: adjusts the retention window for distribution statistics in supported implementations.

Each meter's builder can declare these values directly. `MeterFilter.configure(...)` lets you set a shared policy for every meter matching filter criteria, ensuring endpoint groups or business domains use consistent settings.

## 2. How Does MeterFilter.configure Work?

`MeterFilter` is a filter applied when a meter is registered into the registry. The `configure(Meter.Id, DistributionStatisticConfig)` method receives the meter identifier along with its existing distribution configuration and returns the configuration to use for that meter.

`Meter.Id` provides information that can be used for grouping:

- `getName()`: meter name, e.g., `http.server.requests` or `orders.payload.size`.
- `getType()`: meter type, e.g., `TIMER` or `DISTRIBUTION_SUMMARY`.
- `getTag(key)`: tag value, e.g., `uri`, `method`, `result`, or `format` if the meter carries that tag.

One filter can apply only to meters whose names start with `http.server.requests` and whose type is `TIMER`, while another rule applies to `orders.payload.size` of type `DISTRIBUTION_SUMMARY`. Filtering by type avoids accidentally applying duration settings to a size-measuring meter.

Filters only configure distribution statistics. They do not create meters, record extra observations, or turn a `Counter` or `Gauge` into a distribution meter.

## 3. Configuring Histograms for an HTTP Timer Group

The following example enables histograms and SLOs for HTTP timers created by Spring Boot. For `Timer`, values in `DistributionStatisticConfig` use internal nanosecond units, so `Duration` values must be converted to nanoseconds before passing them into the configuration.

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.distribution.DistributionStatisticConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;

@Configuration
public class MetricsConfiguration {

    @Bean
    MeterFilter httpRequestDistributionConfig() {
        DistributionStatisticConfig httpConfig =
            DistributionStatisticConfig.builder()
                .percentilesHistogram(true)
                .serviceLevelObjectives(
                    Duration.ofMillis(100).toNanos(),
                    Duration.ofMillis(300).toNanos(),
                    Duration.ofSeconds(1).toNanos())
                .minimumExpectedValue(Duration.ofMillis(1).toNanos())
                .maximumExpectedValue(Duration.ofSeconds(10).toNanos())
                .build();

        return new MeterFilter() {
            @Override
            public DistributionStatisticConfig configure(
                    Meter.Id id,
                    DistributionStatisticConfig config) {
                if (id.getName().startsWith("http.server.requests")
                        && id.getType() == Meter.Type.TIMER) {
                    return httpConfig.merge(config);
                }
                return config;
            }
        };
    }
}
```

In this configuration:

- Only meters whose names start with `http.server.requests` are selected.
- The `Meter.Type.TIMER` condition restricts the filter to timers.
- Histograms are enabled so the backend can receive buckets.
- SLOs at 100 ms, 300 ms, and 1 second create operationally meaningful thresholds.
- The 1 ms to 10 second range bounds histogram coverage for HTTP requests.

The values above are examples. Choose SLOs and min/max bounds based on the characteristics of the application's endpoints. If the system has valid requests taking longer than 10 seconds, raise the upper bound so necessary resolution in that value range is not lost.

## 4. Configuring a DistributionSummary Group by Business Quantity

`DistributionSummary` measures non-time numeric values. For example, payloads recorded in bytes. Therefore, SLO, min, and max values passed into the filter must use the same unit the application records into the summary.

```java
@Bean
MeterFilter payloadDistributionConfig() {
    DistributionStatisticConfig payloadConfig =
        DistributionStatisticConfig.builder()
            .percentilesHistogram(true)
            .serviceLevelObjectives(1024, 4096, 8192)
            .minimumExpectedValue(1.0)
            .maximumExpectedValue(65536.0)
            .build();

    return new MeterFilter() {
        @Override
        public DistributionStatisticConfig configure(
                Meter.Id id,
                DistributionStatisticConfig config) {
            if (id.getName().startsWith("orders.payload.size")
                    && id.getType() == Meter.Type.DISTRIBUTION_SUMMARY) {
                return payloadConfig.merge(config);
            }
            return config;
        }
    };
}
```

Meter registered in the application:

```java
DistributionSummary payloadSize =
    DistributionSummary.builder("orders.payload.size")
        .baseUnit("bytes")
        .tag("format", "json")
        .register(registry);

payloadSize.record(requestBody.length);
```

The meter's builder does not need to repeat histograms and SLOs; the filter adds the configuration for every meter belonging to the selected name and type group. However, `baseUnit("bytes")` remains helpful for describing the metric's unit, and recording code must stay consistent with bytes.

## 5. Grouping Multiple Categories in One Filter

When there are several clear meter groups, you can manage them in a single `MeterFilter`. This makes it possible to read the entire statistics policy in one place:

```java
@Bean
MeterFilter distributionConfigByGroup() {
    DistributionStatisticConfig httpTimers =
        DistributionStatisticConfig.builder()
            .percentilesHistogram(true)
            .serviceLevelObjectives(
                Duration.ofMillis(100).toNanos(),
                Duration.ofMillis(300).toNanos(),
                Duration.ofSeconds(1).toNanos())
            .minimumExpectedValue(Duration.ofMillis(1).toNanos())
            .maximumExpectedValue(Duration.ofSeconds(10).toNanos())
            .build();

    DistributionStatisticConfig payloadSummaries =
        DistributionStatisticConfig.builder()
            .percentilesHistogram(true)
            .serviceLevelObjectives(1024, 4096, 8192)
            .minimumExpectedValue(1.0)
            .maximumExpectedValue(65536.0)
            .build();

    return new MeterFilter() {
        @Override
        public DistributionStatisticConfig configure(
                Meter.Id id,
                DistributionStatisticConfig config) {
            if (id.getType() == Meter.Type.TIMER
                    && id.getName().startsWith("http.server.requests")) {
                return httpTimers.merge(config);
            }

            if (id.getType() == Meter.Type.DISTRIBUTION_SUMMARY
                    && id.getName().startsWith("orders.payload.size")) {
                return payloadSummaries.merge(config);
            }

            return config;
        }
    };
}
```

Groups with different units should use separate configurations. Do not share a single SLO array between an HTTP timer and a payload summary: 100 ms makes sense for duration, whereas 100 bytes is an entirely different size threshold.

## 6. Merging Configurations to Preserve Defaults

In the examples, the filter returns `customConfig.merge(config)`. This merge sets fields declared in `customConfig` as the policy for the meter group while retaining unspecified values from the existing configuration.

Do not replace the entire existing configuration with an object containing only one field if doing so accidentally drops other settings like expiry, buffer length, or percentile precision. Using `merge` lets the filter override only the properties it actively configures.

If multiple filters configure the same meter, application order and merged fields can affect the final outcome. Avoid having multiple filters co-own a histogram policy for the same meter group. Centralize configuration in one place or establish an explicit order and check the result after all filters have been applied.

## 7. Grouping by Name, Meter Type, and Tags

Meter name is a common way to identify a group. You can use a prefix when a group spans multiple related meters, or an exact name when configuring only one meter.

Tags can help subdivide a group. For example, if you only want to apply histograms to API routes with the `uri` tag, you can add a condition:

```java
if (id.getType() == Meter.Type.TIMER
        && id.getName().equals("http.server.requests")
        && id.getTag("uri") != null
        && id.getTag("uri").startsWith("/api/")) {
    return httpConfig.merge(config);
}
```

Only use this condition if actual instrumentation carries a `uri` tag containing route patterns. With Spring Boot, the URI tag should normally be a route template such as `/api/orders/{id}` rather than a URL with live IDs. Avoid using tags with arbitrary data or per-request unique values for filter grouping.

When applying the same policy to multiple meter names, you can use `startsWith` or a defined set of names. Do not use an overly broad prefix like `http` if the registry contains other HTTP meters with different purposes, units, or SLO requirements.

## 8. Filters Must Be Registered Before Meters Are Formed

`MeterFilter` participates during meter registration. When a meter already exists with the same identifier in the registry, calling registration again usually returns the existing meter; a new filter is not a mechanism for updating that meter's statistics configuration.

In Spring Boot, declare `MeterFilter` as a configuration bean so the registry receives the filter during initialization. Avoid creating meters too early in static initializers or before registry configuration is applied.

If histograms do not appear even though the filter is declared, check:

1. Was the filter bean created by Spring and attached to the target registry?
2. Was the meter registered after the filter was applied?
3. Do the name, type, and tag conditions match the actual `Meter.Id`?
4. Was the meter denied or reconfigured by another filter?
5. Does the registry/exporter in use support the requested statistic type?

## 9. Impact of Histograms and Percentiles on Cardinality

Histograms generate multiple time series per meter and per tag combination. When applying a filter to a broad prefix, series counts can spike quickly because histograms are enabled for many meters simultaneously.

For example, a timer with 20 route patterns, 4 methods, and 5 status groups already produces many tag combinations. If each meter also has dozens of buckets, series counts grow by the product of those dimensions and bucket count.

To control cost:

- Select specific meter groups by name and type.
- Enable histograms only for measurements needing aggregated percentiles or SLOs.
- Bound `minimumExpectedValue` and `maximumExpectedValue` to the real data domain.
- Choose just enough SLO thresholds for analysis.
- Keep tags low-cardinality; never use IDs, emails, raw URLs, or trace IDs.
- Avoid enabling both client-side percentiles and histograms if the backend does not need both or does not support combining them.

Filters centralize configuration, but they do not automatically reduce cardinality. Data scale still depends on the number of matching meters, tag combinations, and bucket counts per meter.

## 10. Verifying Configuration via Prometheus Exposition

After configuring filters, inspect exported data rather than just looking at code. With Spring Boot Actuator and the Prometheus registry, the usual endpoint is `/actuator/prometheus` when appropriately exposed and secured.

With classic histograms, look for series like:

```text
# TYPE http_server_requests_seconds histogram
http_server_requests_seconds_bucket{le="0.1",...} ...
http_server_requests_seconds_bucket{le="0.3",...} ...
http_server_requests_seconds_bucket{le="1.0",...} ...
http_server_requests_seconds_bucket{le="+Inf",...} ...
http_server_requests_seconds_count{...} ...
http_server_requests_seconds_sum{...} ...
```

This illustrates normalized names; exact names depend on the Micrometer and Prometheus registry versions. For the payload summary, look for series with the corresponding name and `_bucket`, `_count`, `_sum` suffixes. If only `_count` and `_sum` exist, histograms may not be enabled or the registry may not be exporting buckets.

You can use PromQL to compute p95 for HTTP requests from classic histograms:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

To preserve breakdowns by method or route, add those labels to `sum by`, but only if they have finite value sets and operational value. For SLOs, you can track the ratio of requests falling below a specific bucket by dividing the corresponding bucket's rate by the `_count` rate.

## 11. Testing MeterFilter Policies

You should test both in-group meters and out-of-group meters. An integration scenario can register an HTTP timer, a business timer, and a distribution summary, then inspect exposition:

| Registered meter | Expected outcome |
| --- | --- |
| `http.server.requests` of type `TIMER` | Has HTTP histograms and SLOs |
| `orders.create.duration` of type `TIMER` | Does not receive HTTP configuration if not in the group |
| `orders.payload.size` of type `DISTRIBUTION_SUMMARY` | Has byte-based histograms and SLOs |
| `orders.payload.size` if not `DISTRIBUTION_SUMMARY` | Does not receive payload configuration |
| `orders.created` of type `COUNTER` | Unchanged by distribution configuration |

Unit tests with `SimpleMeterRegistry` are useful for verifying that meters still record counts and basic values, but insufficient to prove the Prometheus exporter created the right buckets. To verify histograms, use the project version's Prometheus registry in an integration test or inspect the exposition endpoint while the application runs.

When testing filters, create a fresh registry per test so meters registered in previous tests do not skew results. Register filters before creating meters and use the exact names/tags/types from application instrumentation.

## 12. Common Mistakes

| Symptom | Causes to check |
| --- | --- |
| No buckets seen despite declared filter | `Meter.Id` condition mismatch, filter registered too late, or registry does not export histograms |
| HTTP SLOs off by a large factor | Passing milliseconds directly instead of nanoseconds into Timer config |
| Payload SLOs have wrong units | Recording payload in bytes but configuring thresholds in KiB or vice versa |
| Out-of-group meters also get histograms | Prefix or meter type condition is too broad |
| Meter with same name still uses old config | Meter was registered before the filter; repeated registration does not update old config |
| Time series count spikes sharply | Histograms enabled for too many meters, too many buckets, or high-cardinality tags |
| Filter configuration gets overwritten | Multiple filters modify distribution fields; unify ordering and policy |
| `_count` and `_sum` exist but `_bucket` is missing | Histograms not enabled or backend/exporter does not support requested configuration |

When investigating, print or inspect the meter's actual `Meter.Id`, verify the filter runs for that ID, check SLO units, and then read exposition. PromQL queries should only be adjusted after metric names and labels in exported data are confirmed.

## 13. Principles for Application

Use `MeterFilter.configure(...)` to apply consistent distribution statistics policies to groups of `Timer` or `DistributionSummary` meters. Select groups based on name, meter type, and tags when needed. Each group must have its own configuration suited to the measured quantity: `Timer` uses internal nanosecond time units in `DistributionStatisticConfig`, while `DistributionSummary` uses the numeric unit recorded by the application.

Register filters early, use `merge` to preserve existing unreplaced settings, avoid having multiple filters co-own one policy, and verify histograms at the export endpoint. Finally, enable only buckets, percentiles, and SLOs that actually answer operational questions; the number of meters, tags, and buckets determines the observability cost the system bears.
