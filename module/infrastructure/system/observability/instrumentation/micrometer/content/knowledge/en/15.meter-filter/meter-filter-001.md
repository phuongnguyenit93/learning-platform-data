# The Role of MeterFilter in Accepting, Mapping, and Configuring Meters

MeterFilter is Micrometer's extension point for applying policies to meters when they are registered into a MeterRegistry. A filter can decide whether a meter is accepted or denied, remap a meter's identifier, or configure distribution statistics such as histograms and percentiles.

These three responsibilities solve three different groups of problems. Acceptance controls which meters are allowed to appear; mapping standardizes names and tags; configuration adjusts how a Timer or DistributionSummary records distribution statistics. Understanding the exact role of each method helps keep instrumentation consistent and prevents unnecessary metrics from increasing cardinality.

This lesson belongs to the OBSERVABILITY_INSTRUMENTATION_MICROMETER module. This module guides you on using Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels; integrating Spring Boot, exporting metrics to monitoring systems, controlling cardinality, testing instrumentation, and interpreting operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of MeterFilter in the meter registration lifecycle.
- Distinguish between the three methods `accept`, `map`, and `configure`.
- Choose built-in filters to allow, deny, rename, or normalize tags.
- Apply policies to limit the number of meters and tag values.
- Configure histograms or percentiles for a group of meters.
- Register MeterFilter at the right time in a Spring Boot application.
- Test filters using SimpleMeterRegistry and understand the limits of unit tests.

## 1. Where Does MeterFilter Sit in the Architecture?

The application creates a Counter, Gauge, Timer, or DistributionSummary through a MeterRegistry. When a meter is registered, the registry applies the configured MeterFilters. A filter can deny the meter, transform the Meter.Id, or adjust the DistributionStatisticConfig before the meter is created.

You can visualize the flow as follows:

```mermaid
flowchart TD
    A["Application registers meter"] --> B["MeterRegistry"]
    B --> C["MeterFilter.accept"]
    C --> D{"Decision"}
    D -->|"DENY"| E["Do not register meter"]
    D -->|"ACCEPT / NEUTRAL"| F["MeterFilter.map"]
    F --> G["Meter.Id after mapping"]
    G --> H["MeterFilter.configure"]
    H --> I["Create meter with final config"]
    I --> J["Registry / exporter"]
```

MeterFilter participates at meter registration time. It is not called again every time the application calls `increment()`, `record()`, or when the registry reads a Gauge value. Therefore, filters are suitable for metadata policies and meter configuration, not for processing individual measurements.

A MeterFilter added to a registry after a meter already exists does not automatically modify that meter. Configure filters before business components or binders register meters.

## 2. The Three Main Methods

MeterFilter provides three main extension points:

| Method | Responsibility | Example |
| --- | --- | --- |
| `accept(Meter.Id id)` | Accept, deny, or abstain from deciding | Deny debug meters |
| `map(Meter.Id id)` | Return a mapped identifier | Rename legacy tag to standard tag, remove unneeded tags |
| `configure(Meter.Id id, DistributionStatisticConfig config)` | Adjust distribution statistics configuration | Enable histogram for HTTP Timer |

### accept: deciding whether a meter is registered

`accept` returns one of the MeterFilterReply values:

- `ACCEPT`: accept the meter.
- `DENY`: deny registration of the meter.
- `NEUTRAL`: the current filter expresses no opinion, letting other filters continue deciding.

If a meter is denied, the registry does not create an actual meter for that identifier. Instrumentation code may still receive a no-op meter so recording calls do not break business flows, but measurements will not be exported.

Example of denying a group of meters meant for debugging:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsFilterConfiguration {

    @Bean
    MeterFilter denyDebugMeters() {
        return MeterFilter.denyNameStartsWith("internal.debug");
    }
}
```

The filter above denies meters whose names start with `internal.debug`. You can use a similar approach to deny a family of metrics that is no longer used or falls outside the service's observability scope.

To allow a specific group of names, you can use `acceptNameStartsWith`. Consider the order and other filters in the registry so that an allow policy does not accidentally negate a broader deny rule.

### map: normalizing Meter.Id

`map` receives the current Meter.Id and returns an identifier that may have modified name, tags, or metadata. This is the right place to unify conventions across components, drop unnecessary tag dimensions, or map tag values to a finite set.

For example, normalizing `channel` values to an allow-list:

```java
import java.util.Set;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;

@Bean
MeterFilter normalizeChannelTag() {
    Set<String> allowed = Set.of("web", "mobile", "partner");

    return MeterFilter.replaceTagValues(
            "channel",
            value -> allowed.contains(value) ? value : "other"
    );
}
```

Values outside the list are mapped to `other`. This reduces the number of distinct tag values and makes data more consistent. Only use this approach when grouping unrecognized values into `other` aligns with analysis goals.

You can rename a tag in a group of meters:

```java
@Bean
MeterFilter renameLegacyCheckoutTag() {
    return MeterFilter.renameTag(
            "checkout",
            "client",
            "channel"
    );
}
```

This example renames the `client` tag to `channel` for meters whose names start with `checkout`. Before applying it, ensure the meter does not simultaneously have both tags with different meanings. If both keys coexist, renaming can lose data or cause classification dimension conflicts.

Some other useful factory methods:

| Factory method | Effect |
| --- | --- |
| `ignoreTags("sessionId", "requestId")` | Remove the specified tag keys from the identifier |
| `replaceTagValues(...)` | Replace tag values using a mapping function |
| `renameTag(prefix, from, to)` | Rename a tag in a group of meters by prefix |
| `commonTags(...)` | Add common tags to meters |
| `denyNameStartsWith(prefix)` | Deny meters by name prefix |
| `acceptNameStartsWith(prefix)` | Accept meters by name prefix |

Do not rely on filters to sanitize sensitive data that was collected indiscriminately. It is best to exclude sensitive data right at the instrumentation source. `ignoreTags` and mappings are an additional safeguard; they do not replace data policies where meters are created.

### configure: adjusting distribution statistics

`configure` receives a Meter.Id and the current DistributionStatisticConfig, and returns the configuration applied to the meter. This is the appropriate place to adjust statistics such as:

- Enabling or disabling percentile histograms.
- Selecting percentiles computed in-process.
- Declaring service level objective boundaries.
- Setting the minimum and maximum expected value range.
- Adjusting expiry and buffer length for time-window statistics.

Example of enabling percentile histograms for an HTTP server request Timer:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.distribution.DistributionStatisticConfig;
import org.springframework.context.annotation.Bean;

@Bean
MeterFilter httpRequestHistogram() {
    return new MeterFilter() {
        @Override
        public DistributionStatisticConfig configure(
                Meter.Id id,
                DistributionStatisticConfig config
        ) {
            if (!id.getName().startsWith("http.server.requests")) {
                return config;
            }

            DistributionStatisticConfig histogram =
                    DistributionStatisticConfig.builder()
                            .percentilesHistogram(true)
                            .build();

            return histogram.merge(config);
        }
    };
}
```

The filter only affects meters whose names start with `http.server.requests`. Other meters keep their existing configuration. The example uses `merge(config)` to combine the histogram policy with existing configuration values; when you need to override a specific property, check the merge rules for the Micrometer version in use.

Do not enable histograms for all meters by default if only a few metrics need percentiles. Histograms multiply the number of time series across buckets, tag combinations, and instance counts.

## 3. Factory Methods or Custom MeterFilter Implementation?

Micrometer provides many factory methods for common policies. Prefer them when the behavior is already clear enough:

- Use `denyNameStartsWith` to exclude a family of meters.
- Use `maximumAllowableMetrics` to cap the number of Meter.Ids in the registry.
- Use `maximumAllowableTags` to cap the number of values for a tag in a group of meters.
- Use `replaceTagValues` to normalize tag values.
- Use `renameTag` to migrate tag conventions.
- Use `ignoreTags` to drop unnecessary tag dimensions.

Implement a custom MeterFilter when the policy requires combining complex conditions or needs to adjust DistributionStatisticConfig based on meter name and type.

### Limiting the number of tag values

Example of limiting the number of accepted routes for HTTP server requests:

```java
@Bean
MeterFilter limitHttpRoutes() {
    return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            40,
            MeterFilter.deny()
    );
}
```

The filter limits to a maximum of 40 `uri` tag values for meters whose names start with `http.server.requests`. When new values exceed the threshold, the filter passed as `onMaxReached` decides how to handle it; here `MeterFilter.deny()` rejects meters exceeding the limit.

This is a cardinality guardrail. It does not replace normalizing URIs into route templates such as `/orders/{id}`. If the application sends raw URLs, the first values can still be accepted before hitting the threshold.

### Limiting the total number of meters

```java
@Bean
MeterFilter limitRegistryMeters() {
    return MeterFilter.maximumAllowableMetrics(5000);
}
```

This limit controls the number of meters registered in the registry. It does not equate to a limit on the total number of time series in the backend. A Timer or histogram can be exported as multiple series for a single Meter.Id, so you still need to monitor actual series counts in the monitoring system.

## 4. Filter Order and Scope

MeterFilter is added to the configuration of a MeterRegistry. When registering a meter, the registry uses the configured filters to decide acceptance, mapping, and configuration of the meter. If there are multiple filters, registration order can affect the outcome, especially when one filter renames a meter or tag and a subsequent filter inspects the identifier.

For example, if a filter renames the `client` tag to `channel`, a cardinality-limiting filter needs to check the right key after mapping. Organize filters in a clear order and avoid having multiple filters modify the same tag with conflicting rules.

Some principles:

- Register filters before meters are created.
- Set explicit deny rules to avoid exporting unnecessary meters.
- Normalize names and tags before applying policies that depend on the normalized identifier.
- Set cardinality limits for meter names and tag keys after the final naming convention is determined.
- Avoid duplicate filters or cyclic mappings across multiple keys.
- Verify behavior when multiple filters affect the same meter.

MeterFilter applies at the registry level. If the application has multiple registries, verify that filters are configured for each registry that needs protection. Do not assume filters on one registry automatically govern another separately created registry.

## 5. Integrating MeterFilter in Spring Boot

In a Spring Boot application with Micrometer Actuator, you can declare a MeterFilter as a bean. Spring Boot's auto-configuration applies MeterFilter beans to the managed MeterRegistry.

Example combining a deny policy and a tag limit:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsPolicyConfiguration {

    @Bean
    MeterFilter denyInternalDebugMetrics() {
        return MeterFilter.denyNameStartsWith("internal.debug");
    }

    @Bean
    MeterFilter limitHttpRoutes() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                40,
                MeterFilter.deny()
        );
    }
}
```

Business components still inject MeterRegistry as usual. Filters operate at the meter registration step, so business code does not need to know policy details.

If you create a MeterRegistry manually instead of using auto-configuration, add filters via `registry.config().meterFilter(...)` before registering meters:

```java
registry.config()
        .meterFilter(MeterFilter.denyNameStartsWith("internal.debug"));
```

Distinguish MeterFilter from MeterRegistryCustomizer:

| Component | Scope | Purpose |
| --- | --- | --- |
| MeterFilter | Per meter upon registration | Accept, map, and configure meters |
| MeterRegistryCustomizer | Entire registry | Configure the registry, e.g., common tags or global policies |

Use MeterRegistryCustomizer when you want to configure the registry object itself. Use MeterFilter when the policy needs to evaluate or modify individual Meter.Ids.

## 6. Testing MeterFilter with SimpleMeterRegistry

You can test filter behavior without starting an external backend. The key is adding the filter before registering meters.

### Testing meter denial

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterFilterAcceptTest {

    @Test
    void deniesInternalDebugMeter() {
        var registry = new SimpleMeterRegistry();

        registry.config().meterFilter(
                MeterFilter.denyNameStartsWith("internal.debug")
        );

        Counter.builder("internal.debug.events")
                .register(registry)
                .increment();

        assertThat(registry.find("internal.debug.events").counter())
                .isNull();
    }
}
```

The test confirms that a denied meter does not appear in the registry. In business code, the increment operation still does not disrupt processing flow because the denied meter is replaced by an appropriate no-op implementation.

### Testing tag mapping

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterFilterMapTest {

    @Test
    void mapsUnknownChannelToOther() {
        var registry = new SimpleMeterRegistry();
        Set<String> allowed = Set.of("web", "mobile");

        registry.config().meterFilter(
                MeterFilter.replaceTagValues(
                        "channel",
                        value -> allowed.contains(value) ? value : "other"
                )
        );

        Counter.builder("checkout.completed")
                .tag("channel", "unknown-client")
                .register(registry)
                .increment();

        assertThat(registry.find("checkout.completed")
                .tag("channel", "other")
                .counter()).isNotNull();

        assertThat(registry.find("checkout.completed")
                .tag("channel", "unknown-client")
                .counter()).isNull();
    }
}
```

The test checks the identifier after mapping. You can add cases ensuring valid values remain unchanged and multiple invalid values are all grouped into `other`.

### Testing cardinality limits

For `maximumAllowableTags`, test these cases:

1. Distinct tag values below the threshold are all registered.
2. New values after the threshold are rejected according to `onMaxReached`.
3. Meters with other prefixes are unaffected.
4. Repeated tag values are not counted as new values.
5. The meter name and tag key match the actual identifier after mapping filters.

SimpleMeterRegistry verifies behavior at the Micrometer layer. It does not prove that the exporter or backend has the exact desired number of series; additionally inspect production registry output when policies affect export.

## 7. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding filters after meters are already registered | Existing meters are not automatically updated | Configure filters before creating meters |
| Returning `ACCEPT` for all meters without checking other rules | Can make the acceptance policy overly broad | Return `NEUTRAL` when the filter makes no decision |
| Confusing `map` with measurement processing | Expecting filters to change Counter or Gauge values | Use filters for Meter.Id and configuration; process data at instrumentation |
| Renaming a tag after a limiting filter has run | The limit may check the wrong key | Establish mapping and limiting order |
| Using only maximumAllowableMetrics | Does not control series generated by histograms | Monitor actual cardinality in the backend |
| Using replaceTagValues to mask sensitive data | Raw data may still be collected elsewhere | Remove sensitive data at the source |
| Enabling histograms for all meters | Increases storage and ingestion costs | Configure only meter groups that need percentiles |
| Assuming filters on registry A apply to registry B | A separate registry may still export out-of-policy meters | Configure and verify each registry |
| Testing only individual factory methods | Fails to catch filter ordering conflicts | Test the actual filter chain |

## 8. MeterFilter Design Checklist

Before rolling a policy into an application, confirm:

1. Which meters need to be accepted or denied?
2. Are conditions based on name, meter type, or tags?
3. Do names or tags need to be mapped to a common convention?
4. Do tag values have a finite set and get normalized beforehand?
5. Are tag limits and total meter limits aligned with the budget?
6. Do any meters need dedicated histograms or percentiles?
7. Are filters registered before binders and components create meters?
8. Does filter order change mapping or limiting outcomes?
9. Do unit tests verify accept, map, and configure?
10. Does exporter output reflect the configured policies accurately?

## Conclusion

MeterFilter is the mechanism for applying policies at the time a meter is registered into a MeterRegistry. `accept` decides whether a meter is created; `map` normalizes Meter.Id; `configure` adjusts a meter's distribution statistics. Built-in factory methods cover many common needs such as denying meters, renaming tags, normalizing values, and limiting cardinality.

Configure filters early, organize order clearly, and test the entire filter chain rather than only testing individual factory methods. Combining policies in MeterFilter with safe tag design at the source and checking registry output will keep the metrics system consistent, easy to operate, and cost-controlled.
