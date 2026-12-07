# Missing meters due to wrong registry registration or filter denial

When a metric does not appear on a dashboard or scrape endpoint, the cause may lie at two very different points: the meter was registered in a different `MeterRegistry` from the one being exported, or the meter was denied or transformed by a `MeterFilter` during registration. Both cases can cause code to call `increment()` or `record()` normally while the monitoring system does not see the expected metric.

With the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, trace the same path from where the meter is created, the registry receiving the meter, the filters applied to that registry, to the endpoint or exporter. Do not conclude a meter is missing just because a single Actuator query or dashboard cannot find the name; first verify that you are checking the right registry, the right meter name, and the right tag set.

## 1. Distinguishing three situations commonly lumped together as "missing meter"

| Situation | What actually happens | Symptom |
| --- | --- | --- |
| Wrong registry | The meter is registered in registry A, but the endpoint/export reads registry B | The meter can be read in A but is not seen in B. |
| Filter denial | The registry receives the registration request, but a filter returns a deny decision | The meter is not added to the active meter set; the builder may return a no-op meter. |
| Wrong lookup identity | The meter exists, but the name or tags do not match the query | Searching with a different name/tag returns no results. |

These three situations require different investigation approaches. Checking `count()` on a local meter does not prove the meter is in the registry exported by Spring Boot. Conversely, failing to find a meter using an inaccurate tag set does not prove a filter denied it.

## 2. MeterRegistry owns its meters

Each `MeterRegistry` manages the meters registered on that registry itself. Two independent registries can contain the same meter name and tag set while having separate data, separate lifecycles, and separate exporters.

Example:

```java
SimpleMeterRegistry localRegistry = new SimpleMeterRegistry();
PrometheusMeterRegistry prometheusRegistry =
        new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

Counter counter = Counter.builder("shop.orders.created")
        .register(localRegistry);

counter.increment();
```

The counter above belongs to `localRegistry`. If the application scrapes `prometheusRegistry`, the metric does not appear there because the meter was never registered into this registry.

Key points to remember:

- Meters are not automatically shared across all registries in the JVM.
- Calling `registryA.counter(...)` does not register the meter into `registryB`.
- Two registries having the same meter name does not mean they are reading the same meter object.
- An exporter only outputs data from the registry to which it is attached.
- A `MeterRegistry` injected into one component may differ from the registry a test or endpoint inspects if the application creates extra registries itself.

## 3. Common ways to register into the wrong registry

A common mistake is creating a registry inside a service instead of using the Spring-managed registry:

```java
@Service
public class OrderMetrics {
    private final Counter created;

    public OrderMetrics() {
        MeterRegistry registry = new SimpleMeterRegistry();
        this.created = Counter.builder("shop.orders.created")
                .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }
}
```

The service records the counter in its own `SimpleMeterRegistry`. Spring Boot may be exporting a different Prometheus or OTLP registry; therefore, the production endpoint does not receive this meter.

The proper approach is to inject the registry managed by the application context:

```java
@Service
public class OrderMetrics {
    private final Counter created;

    public OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("shop.orders.created")
                .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }
}
```

Also avoid the following cases:

- Creating a `SimpleMeterRegistry` just for use inside a production bean.
- Creating a new registry on every request or every service call.
- Registering a meter through a test registry while inspecting a different registry.
- Injecting a registry with `@Qualifier` pointing to the wrong bean.
- Manually creating a Prometheus registry while Spring Boot is managing another registry.
- Creating meters in a library or submodule using its own registry without connecting that registry to the main exporter.

## 4. Verifying the Spring Boot-managed registry

In a Spring Boot application, injecting `MeterRegistry` via constructor is usually the appropriate choice:

```java
@Component
public class CheckoutMetrics {
    private final MeterRegistry registry;
    private final Timer checkoutTimer;

    public CheckoutMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.checkoutTimer = Timer.builder("shop.checkout.duration")
                .register(registry);
    }
}
```

When investigating, check:

1. Which `MeterRegistry` bean is injected by the component creating the meter.
2. Whether that registry is the registry or composite registry used by the exporter.
3. Whether the Prometheus/OTLP registry dependency is present on the runtime classpath.
4. Whether any custom registry bean is altering the wiring.
5. Whether tests are replacing the production registry with a `SimpleMeterRegistry` or a mock.

Do not rely on bean names to guess the exporter. Inspect the actual registry type in the application context and the configuration of the Spring Boot version in use. When multiple beans of the same type exist, `@Primary`, `@Qualifier`, or `CompositeMeterRegistry` can affect which bean is injected.

## 5. Understanding CompositeMeterRegistry

Spring Boot or an application can use `CompositeMeterRegistry` to send the same meters to multiple child registries. When a meter is registered in a composite, the composite forwards registration and recording operations to the child registries that have been added to it.

```java
CompositeMeterRegistry composite = new CompositeMeterRegistry();
PrometheusMeterRegistry prometheus =
        new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

composite.add(prometheus);

Counter counter = composite.counter("shop.orders.created");
counter.increment();
```

In the example, the counter is created through the composite and can be forwarded to the child Prometheus registry. If the child registry has not been added yet, or if the application writes directly to another standalone registry, the Prometheus endpoint will not necessarily see the data.

When using a composite, check:

- Whether the intended child registry has been added to the composite.
- Whether the meter is created via the composite or via a separate child registry.
- Whether the child registry has been closed or removed from the composite.
- Whether filters are configured on the composite or on a specific child registry.
- Which child registry the scrape endpoint is serving.

Do not confuse a meter appearing in `CompositeMeterRegistry` with every child registry having successfully exported that meter. You must inspect the output of the target registry.

## 6. Verifying meter identity before suspecting a filter

Meter identity is determined by the name and tag set. The right name with different tags still creates a different meter identity.

Example:

```java
Counter.builder("shop.orders.created")
        .tag("channel", "web")
        .register(registry)
        .increment();
```

Querying without tags or using different tags can yield results different from what you expect. Use the search API to check:

```java
Meter meter = registry.find("shop.orders.created")
        .tag("channel", "web")
        .meter();

assertThat(meter).isNotNull();
```

Points to cross-check:

- Whether the meter name in code has the exact spelling and namespace.
- Whether the tag key has the exact name, for example `result` versus `status`.
- Whether the tag value has the exact spelling, casing, and normalization.
- Whether a `MeterFilter` renames the meter or changes tags.
- Whether a backend naming convention renames the metric on export.

Names in `/actuator/metrics` are usually Micrometer names. Names in Prometheus exposition may be normalized to underscores with suffixes added based on meter type. Do not use a Prometheus-normalized name to query Actuator if the two names differ.

## 7. How MeterFilter decides how a meter is registered

`MeterFilter` is an extension point applied to a `MeterRegistry`. A filter can:

- Accept a meter.
- Deny a meter.
- Transform `Meter.Id`, such as its name or tags.
- Adjust the distribution configuration of a meter.
- Limit the number of meters or allowed tag values.

Example denying all meters whose name starts with `internal.`:

```java
registry.config().meterFilter(
        MeterFilter.denyNameStartsWith("internal.")
);
```

When a meter is denied, the registry does not place that active meter into its managed meter set as usual. Depending on the API and implementation, the builder may return a no-op meter; calling `increment()` on a no-op still does not throw an error, but it produces no exported samples.

This is why an application can run normally while the metric fails to appear.

## 8. Distinguishing ACCEPT, DENY, and NEUTRAL

Filters use `MeterFilterReply` decisions:

| Reply | Meaning |
| --- | --- |
| `ACCEPT` | Accepts the meter according to the filter's decision. |
| `DENY` | Denies the meter. |
| `NEUTRAL` | The current filter makes no final decision; the filter chain may continue evaluating. |

Helpers such as `MeterFilter.denyNameStartsWith(...)` and `MeterFilter.acceptNameStartsWith(...)` create name-based policies. When multiple filters exist, configuration order and individual filter decisions can affect the final outcome. Read the entire filter configuration on the target registry, not just a single deny filter in isolation.

Do not arbitrarily add an `ACCEPT` filter to "override" all preceding filters. A decision that has already terminated the filter chain might not be altered by a later filter. Design filter order intentionally and test the result on a real registry.

## 9. Finding the filter that denies a meter

Common helpers:

```java
registry.config()
        .meterFilter(MeterFilter.denyNameStartsWith("internal."));

registry.config()
        .meterFilter(MeterFilter.denyNameStartsWith("debug."));

registry.config()
        .meterFilter(MeterFilter.maximumAllowableMetrics(500));
```

When a metric disappears, look for rules such as:

- `MeterFilter.deny()` or a custom filter that always returns `DENY`.
- `denyNameStartsWith(...)` excluding a namespace.
- `maximumAllowableMetrics(...)` capping the total number of meters.
- `maximumAllowableTags(...)` capping the number of values for a tag.
- A custom filter returning `DENY` based on name, tag, type, or runtime state.
- A filter remapping IDs, causing the metric to appear under a different name/tags.

`maximumAllowableMetrics` and `maximumAllowableTags` are commonly used as cardinality guardrails. When the limit is hit, new meters may be denied or handled according to the configured policy. Therefore, check whether the limit has been reached before concluding that instrumentation did not run.

## 10. Filters can rename or retag instead of denying

Not every missing-metric case is a denial. A filter can also map IDs:

```java
registry.config().meterFilter(new MeterFilter() {
    @Override
    public Meter.Id map(Meter.Id id) {
        if (id.getName().equals("shop.orders.created")) {
            return id.withName("shop.orders.total");
        }
        return id;
    }
});
```

After mapping, the metric may appear under `shop.orders.total`. If the dashboard or test still looks for `shop.orders.created`, the result will be a missing meter even though the meter was registered and renamed.

Filters can also normalize tag values, drop tags, or replace tag keys according to policy. When investigating, compare both the pre-filter and post-filter meter ID, as well as the final exposition.

Do not use filters to silently alter business meaning. If mapping tag values, ensure the new values still distinguish the data groups the dashboard needs.

## 11. Filters must be configured on the right registry at the right time

A filter only affects the registry to which it is attached. Adding a filter to `SimpleMeterRegistry` in a test does not mean the production Prometheus registry receives that filter; conversely, a filter on a child registry may affect only that child.

Configure filters during registry initialization, before business meters are registered. With Spring Boot, you can use `MeterRegistryCustomizer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsFilterConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> meterPolicy() {
        return registry -> registry.config()
                .meterFilter(MeterFilter.denyNameStartsWith("internal."));
    }
}
```

A customizer helps apply policies when the registry is configured in the application context. The package and auto-configuration mechanism must be compatible with the project's Spring Boot version.

Do not add or modify filters after meters have already been registered and expect all existing meters to be automatically recreated under the new policy. Filters primarily participate during meter registration; for runtime configuration changes, verify the behavior of the specific registry and consider recreating the application context in tests.

## 12. Inspecting meters with Actuator

If the metrics endpoint is exposed, `/actuator/metrics` lists the meter names provided by Actuator's registry. You can then read a specific meter:

```bash
curl.exe http://localhost:8080/actuator/metrics
curl.exe http://localhost:8080/actuator/metrics/shop.orders.created
```

If the meter is not in the list:

1. Confirm the component was initialized and the meter-registration code path ran.
2. Check the injected registry.
3. Check filters on that registry.
4. Check the name and tag identity.
5. Verify that the endpoint is reading the expected registry.

If the endpoint returns the meter but Prometheus does not have the metric, continue checking `/actuator/prometheus`, the Prometheus registry, and the scrape configuration. Actuator metrics JSON and Prometheus exposition are two distinct surfaces.

## 13. Inspecting Prometheus exposition directly

If the application uses a Prometheus registry, you can call `scrape()` to see the content the registry outputs:

```java
PrometheusMeterRegistry prometheusRegistry = ...;

String exposition = prometheusRegistry.scrape();
assertThat(exposition).contains("shop_orders_created_total");
```

If a meter appears in Actuator but is missing from Prometheus exposition, Actuator may be reading a different registry, the Prometheus child registry may not be wired into the composite, a filter on the Prometheus registry may be denying the meter, or the name may have been mapped.

When comparing, pay attention to naming conventions: the Micrometer name `shop.orders.created` may become `shop_orders_created_total` in Prometheus. Inspect actual output rather than deducing names by manually replacing dots.

## 14. Testing denied filters and valid meters

A unit test can prove that a filter denies the right meter while still allowing others:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterFilterTest {
    @Test
    void deniesInternalMetersAndKeepsBusinessMeters() {
        try (MeterRegistry registry = new SimpleMeterRegistry()) {
            registry.config().meterFilter(
                    MeterFilter.denyNameStartsWith("internal.")
            );

            Counter denied = Counter.builder("internal.cache.refresh")
                    .register(registry);
            Counter accepted = Counter.builder("shop.orders.created")
                    .register(registry);

            denied.increment();
            accepted.increment();

            assertThat(registry.find("internal.cache.refresh").meter())
                    .isNull();
            assertThat(registry.find("shop.orders.created").counter())
                    .isNotNull();
            assertThat(registry.find("shop.orders.created").counter().count())
                    .isEqualTo(1.0);
        }
    }
}
```

This test illustrates filter behavior on a simple registry. It does not prove that the production Prometheus or OTLP registry is configured the same way. For production issues, repeat the test using the exact registry/export path under investigation.

## 15. Testing registration into the wrong registry

You can simulate two independent registries to demonstrate that a meter appears only in the registry that received the registration:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class RegistryOwnershipTest {
    @Test
    void meterExistsOnlyInRegistryUsedForRegistration() {
        try (SimpleMeterRegistry registryA = new SimpleMeterRegistry();
             SimpleMeterRegistry registryB = new SimpleMeterRegistry()) {
            Counter counter = Counter.builder("shop.orders.created")
                    .register(registryA);
            counter.increment();

            assertThat(registryA.find("shop.orders.created").counter())
                    .isNotNull();
            assertThat(registryB.find("shop.orders.created").meter())
                    .isNull();
        }
    }
}
```

In a Spring Boot integration test, inject the registry from the application context and inspect the exact registry used by the endpoint/exporter. Avoid creating a new registry in a test and treating its result as proof for the production registry.

## 16. Checking cardinality limits

If `maximumAllowableMetrics` or `maximumAllowableTags` is used, verify whether the limit is causing new meters to be denied. Example:

```java
registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
                "shop.http.requests",
                "route",
                100,
                MeterFilter.deny()
        )
);
```

When 100 `route` values are exceeded, the filter handles meters over the limit according to the supplied policy. In this example, the policy is deny. This is a guardrail protecting the registry from high cardinality, but it can also prevent new metrics from appearing.

If metrics disappear after a deployment introducing many new routes/tags, check:

- The current meter count.
- The number of registered tag values.
- Which limiting filters are active.
- Logs or telemetry warning about reaching the threshold if the application records them.
- Whether there are dynamic tags such as IDs, URLs, or exception messages.

Do not immediately raise the limit just to treat the symptom. First identify which tag is driving cardinality growth and whether that tag should be normalized into a route template or a finite set.

## 17. Ordered diagnostic workflow

When a meter does not appear, proceed in order:

1. **Confirm the code ran:** set a breakpoint or write a test verifying that the constructor/method registering the meter executed.
2. **Note the target registry:** identify the registry object passed to `register(registry)`.
3. **Look up the meter in that registry:** use `registry.find(name).meter()` and check tag identity.
4. **Inspect filters:** read the filters on the right registry, looking for deny, map, and cardinality limits.
5. **Check the composite:** confirm the exporter's child registry is connected.
6. **Check Actuator:** look for the Micrometer name at `/actuator/metrics`.
7. **Check exposition/export:** call `scrape()` or the exporter endpoint.
8. **Check naming conventions:** compare names and tags after normalization.
9. **Check the backend:** confirm the scrape target, ingest pipeline, and dashboard query.

Do not change multiple filters or registries at once. Narrow down the cause layer by layer to avoid creating additional configuration that makes the issue harder to reproduce.

## 18. Symptom and cause table

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Counter increments in code, but Actuator does not see it | Registered into a private registry | Compare the registry at the call site with the registry in the application context. |
| Meter exists in `SimpleMeterRegistry` but not in Prometheus | Test and production use different registries | Inspect the Prometheus registry or composite child registry. |
| Meter does not appear on any endpoint | Filter denial or registration code did not run | Check filters and `registry.find(...)`. |
| Metric appears under a different name | `MeterFilter.map(...)` or naming convention | Check Meter ID and exposition. |
| Only some tag values are missing | Tag/cardinality-limiting filter | Check `maximumAllowableTags` and the limit-exceeded policy. |
| Meter appears in Actuator but is missing from scrape | Endpoints read different registries or Prometheus filter | Inspect the actual registries of both endpoints. |
| After adding a filter, old metrics remain | Filter was added after registration or registry was not recreated | Check initialization order and registry lifecycle. |
| Dashboard cannot find it, but exposition has the metric | Query uses wrong name/tags or scrape timing | Inspect raw series and the dashboard query. |

## 19. Common mistakes

- **Creating a `SimpleMeterRegistry` inside a production bean:** meters do not flow into the exporter registry.
- **Registering meters in registry A and scraping registry B:** data is not shared automatically.
- **Checking only `counter.count()`:** does not prove the meter is exported.
- **Not checking tag identity:** queries missing or using wrong tags can return empty.
- **Overlooking custom filters:** a filter can deny by name or tag.
- **Missing ID-mapping filters:** the meter may exist under a different name/tags.
- **Configuring filters on the wrong registry:** the policy does not affect the failing exporter.
- **Adding filters after meters are registered:** expecting retroactive changes can be wrong.
- **Hitting cardinality thresholds:** new meters may be denied.
- **Confusing Micrometer names with backend names:** Prometheus has its own naming convention.
- **Using a test registry instead of the production registry:** tests pass while real export remains broken.

## 20. Checklist for troubleshooting missing meters

- [ ] Verify that the meter registration code executed.
- [ ] Identify the exact `MeterRegistry` receiving the meter.
- [ ] Verify that registry is the one used by the exporter or connected to the composite.
- [ ] Look up the meter by exact name and full tag keys/values.
- [ ] Check `MeterFilter` deny, accept, map, and custom filters.
- [ ] Check `maximumAllowableMetrics` and `maximumAllowableTags`.
- [ ] Verify filters are configured before meters are registered.
- [ ] Check the Actuator metrics endpoint.
- [ ] Check Prometheus/OTLP exposition or the export path.
- [ ] Distinguish Micrometer names from backend-normalized names.
- [ ] Test both denied meters and valid meters.
- [ ] Do not add registries or raise cardinality limits just to mask symptoms.

When a meter fails to appear, first identify which registry it was registered in, then check filters and meter identity on that exact registry. The wrong registry sends data somewhere the exporter does not read; a deny filter prevents the meter from being registered as an active meter; a map filter or naming convention can make the metric appear under a different name. After verifying these three possibilities, inspect endpoints and the backend to locate errors at the export layer. Tracing each boundary this way helps fix the right configuration without creating extra registries or letting cardinality grow out of control.
