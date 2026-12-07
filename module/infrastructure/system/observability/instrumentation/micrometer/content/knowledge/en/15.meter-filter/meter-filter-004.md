# Filtering Meters by Name, Prefix, or Identifier Conditions

An application can register hundreds or thousands of meters from business code, Spring Boot Actuator, and third-party libraries. Not every meter needs to be exported to every monitoring system. `MeterFilter` lets you apply policies when a meter is registered into a `MeterRegistry`: accepting, denying, or transforming meters based on their names and identity metadata.

You can filter by exact name, name prefix, meter type, or tags. For example, an application can drop debug metrics, allow only metrics belonging to a business domain, or deny a specific HTTP meter by its `uri` tag. Filters can also cap the number of meters and tag values to control cardinality.

Within the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `MeterFilter` serves as a protective layer at the meter registration boundary. It helps control data before the registry exports it to Prometheus or another backend. Filters do not replace good naming and tagging directly in instrumentation; filtering policies should be designed alongside the application's meters.

## 1. MeterFilter Operates at Registration Time

`MeterFilter` is attached to the registry configuration:

```java
registry.config().meterFilter(MeterFilter.denyNameStartsWith("internal.debug."));
```

When the application registers a meter, the registry passes `Meter.Id` through the configured filters. Filters decide whether the meter is accepted, denied, or needs an ID transformation before registration.

This has three consequences:

- Filters affect meter registration inside Micrometer, prior to the registry's export step.
- Filters are not query filters in Prometheus, Grafana, or the backend; they do not delete data already collected earlier by the backend.
- Filters do not automatically remove meters registered before the policy was configured. Set up filters early, before components create meters.

A denied meter is not managed by the registry as a normal active meter. The registration API may still return an inactive (no-op) meter object so instrumentation code keeps running without checking each recording call. Therefore, inspect the registry or export output to verify that filtering policies are in effect.

## 2. Meter.Id Identity Used for Filtering

A filter receives a `Meter.Id`, which holds the meter's identity and metadata:

| Component | How it is used in filters |
| --- | --- |
| `getName()` | Compare the canonical meter name |
| `getTags()` / `getTag(key)` | Inspect tag keys/values |
| `getType()` | Distinguish `COUNTER`, `GAUGE`, `TIMER`, `DISTRIBUTION_SUMMARY`, etc. |
| `getBaseUnit()` | Check units when policy needs to distinguish them |
| `getDescription()` | Check description when truly needed |

The name in `Meter.Id` is the Micrometer-side meter name, such as `http.server.requests`. It can differ from the normalized name when the registry exports to a backend, such as `http_server_requests_seconds_count` in Prometheus. Thus, filters should use the canonical name registered by instrumentation, not the exported name derived from a registry's naming convention.

## 3. Denying Meters by Exact Name

When you only need to exclude one specific meter, you can use a predicate on `Meter.Id`:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;

MeterFilter denyDebugSnapshot = MeterFilter.deny(
        id -> "worker.snapshot.debug".equals(id.getName()));

registry.config().meterFilter(denyDebugSnapshot);
```

The predicate returns `true` for meters whose exact name is `worker.snapshot.debug`; the filter denies that meter. Other meters continue through the filter chain.

You can combine name and type to deny only one meter type under the same name:

```java
MeterFilter denyDebugGauge = MeterFilter.deny(id ->
        "worker.snapshot".equals(id.getName())
                && id.getType() == Meter.Type.GAUGE);

registry.config().meterFilter(denyDebugGauge);
```

The condition above denies `worker.snapshot` only when its type is `GAUGE`. If another meter has the same name but a different type, the predicate does not deny it. However, reusing the same name across multiple types often causes confusion and can conflict in the backend; metric names should be designed with consistent semantics and types.

## 4. Filtering by Name Prefix

When you want to exclude an entire group of meters, use the built-in factory methods:

```java
registry.config().meterFilter(
        MeterFilter.denyNameStartsWith("internal.debug."));
```

For example, the following names will be denied:

- `internal.debug.cache`
- `internal.debug.queue.depth`
- `internal.debug.worker.active`

Names such as `orders.created` or `http.server.requests` do not match the prefix, so they continue to be processed by subsequent filters.

Micrometer also provides `acceptNameStartsWith(...)`. This method accepts meters matching the prefix. However, it does not automatically deny non-matching meters; they can continue through subsequent filters. If the goal is to allow only one group of names and deny all others, use an explicit negated predicate:

```java
MeterFilter onlyOrdersMeters = MeterFilter.deny(
        id -> !id.getName().startsWith("orders."));

registry.config().meterFilter(onlyOrdersMeters);
```

With this configuration, meters not starting with `orders.` are denied. Be careful when using an allowlist at a shared registry level: it can drop metrics produced by Actuator, the JVM, or third-party libraries if those names do not fall under the allowed prefix.

## 5. Filtering by Tag Conditions

When meter names are identical but a subset needs to be excluded along a classification dimension, inspect tags in `Meter.Id`.

For example, do not export HTTP timers for health checks:

```java
MeterFilter denyHealthRequests = MeterFilter.deny(id ->
        "http.server.requests".equals(id.getName())
                && "health".equals(id.getTag("uri")));

registry.config().meterFilter(denyHealthRequests);
```

The filter only denies `http.server.requests` meters that have the tag `uri=health`. Other URIs are retained. Actual names and tags depend on instrumentation; inspect `Meter.Id` or the Actuator metrics endpoint to see which keys/values are in use.

You can combine multiple conditions:

```java
MeterFilter denyInternalFailures = MeterFilter.deny(id ->
        id.getName().startsWith("orders.")
                && "internal".equals(id.getTag("channel"))
                && "debug".equals(id.getTag("outcome")));
```

Predicate conditions can inspect name, type, and tags simultaneously. Write clear conditions, test both matching and non-matching cases, and keep the number of filters moderate so the policy stays readable.

## 6. Acceptance and Denial in the Filter Chain

A `MeterFilter` can return three decisions:

| Decision | Meaning |
| --- | --- |
| `ACCEPT` | Accept the meter and stop evaluating subsequent filters |
| `DENY` | Deny the meter and stop evaluating subsequent filters |
| `NEUTRAL` | Make no final decision; continue checking the next filter |

Filters are applied in registration order. This matters when combining allowlists, denylists, and transforming filters. A filter returning `ACCEPT` early can prevent a downstream deny filter from being applied; a filter returning `DENY` blocks the meter immediately.

For instance, if a policy accepts a group of meters early and a later policy denies a specific meter in that group, you must adjust the order or combine predicates to ensure the deny rule runs. For protective policies, it is generally best to place critical deny conditions before broad accept conditions.

## 7. Configuring Filters in Spring Boot

With Spring Boot Actuator, you can register filters using `MeterRegistryCustomizer`. Spring Boot applies customizers to the auto-configured registry:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsFilterConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> meterFilterCustomizer() {
        return registry -> registry.config()
                .meterFilter(MeterFilter.denyNameStartsWith("internal.debug."))
                .meterFilter(MeterFilter.deny(id ->
                        "http.server.requests".equals(id.getName())
                                && "health".equals(id.getTag("uri"))));
    }
}
```

The example drops the debug metric group and health-check request timers. Other meters are still registered normally. If the application has multiple registries or multiple customizers, check configuration ordering and ensure filters are added before the relevant meters are created.

Do not create a new `MeterRegistry` inside the customizer. Configure the registry provided by Spring Boot so all components share the same policy.

## 8. Combining MeterFilter with Cardinality Limits

Filters can also cap meter counts and tag value counts. This serves as an extra guardrail when instrumentation accidentally generates too many series.

Limit the total number of registered meters:

```java
registry.config().meterFilter(
        MeterFilter.maximumAllowableMetrics(2_000));
```

Limit the number of `uri` tag values for the HTTP meter group:

```java
registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()));
```

In the second example, at most 100 distinct values of the `uri` tag are accepted for meters whose names start with `http.server.requests`. When the limit is exceeded, the filter passed as the final argument (`MeterFilter.deny()`) decides how to handle new meters. You can choose another filter if you want a different fallback policy.

These limits do not replace low-cardinality tag design. If a tag contains user IDs or raw URLs, limits only curb the fallout after the problem appears; normalize tags to route templates or finite sets right inside instrumentation.

## 9. Testing Filters with SimpleMeterRegistry

You can test filters using `SimpleMeterRegistry` without an external backend. Tests should verify both denied meters and meters that remain accepted:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterFilterTest {
    @Test
    void deniesDebugPrefixAndKeepsBusinessMeters() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            registry.config().meterFilter(
                    MeterFilter.denyNameStartsWith("internal.debug."));

            Counter debug = Counter.builder("internal.debug.events")
                    .register(registry);
            Counter orders = Counter.builder("orders.created")
                    .register(registry);

            debug.increment();
            orders.increment();

            assertThat(registry.find("internal.debug.events").counter())
                    .isNull();

            Counter registeredOrders = registry.find("orders.created").counter();
            assertThat(registeredOrders).isNotNull();
            assertThat(registeredOrders.count()).isEqualTo(1.0);
        }
    }
}
```

This test verifies that filters are applied at meter registration: the debug meter does not appear in the registry, while the business counter still exists and records one increment.

For tag predicates, create two meters with the same name but different tags, then confirm only the meter matching the condition is denied. For cardinality limits, register many distinct tag values and confirm values past the threshold do not create active meters.

Unit tests with the simple registry verify policies at the Micrometer layer. If you need to verify Prometheus output, add an integration test using `PrometheusMeterRegistry` or the `/actuator/prometheus` endpoint to ensure filtered meters do not appear in exposition.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking filters remove existing data in the backend | Historical data remains in Prometheus or the receiving system | Filters only block future registration/export; manage retention in the backend if needed |
| Using `acceptNameStartsWith` as a complete allowlist | Non-matching meters can still pass through other filters | Use a negated deny predicate if you want to reject every name outside the prefix |
| Adding filters after meters are already registered | Old meters remain in the registry | Configure filters before components create meters |
| Placing an ACCEPT filter too early | Downstream DENY filters may not execute | Order filters or merge conditions |
| Filtering by Prometheus exported name | Does not match the canonical name in `Meter.Id` | Use the Micrometer name prior to naming convention |
| Using an allowlist on a shared registry | Can lose Actuator, JVM, or library metrics | Deliberately enumerate allowed scopes and test meters that must be kept |
| Using tag limits instead of tag design | Cardinality can still climb up to the limit | Normalize tag values from the start and set defensive limits |

## 11. Workflow for Designing and Applying Filters

When you need to filter meters, follow this sequence:

1. Identify the group of meters that should not be exported or should be limited.
2. Obtain the actual canonical name, type, and tags from instrumentation or the registry.
3. Choose the filtering method: exact name, prefix, or predicate on `Meter.Id`.
4. Clarify whether the policy denies one group or accepts only one group; do not confuse `acceptNameStartsWith` with an allowlist.
5. Register filters early and check order if multiple filters exist.
6. Add total meter or tag value limits where appropriate.
7. Write unit tests for both denied and accepted cases.
8. Inspect the export endpoint or target registry payload.
9. Monitor cardinality and registration logs to catch overly broad or conflicting filtering policies.

`MeterFilter` helps govern meters at registration time based on meter name and identity. By using canonical names, clear predicates, and deliberate filter ordering, an application can reduce unnecessary data, constrain cardinality, and retain operationally critical metrics.
