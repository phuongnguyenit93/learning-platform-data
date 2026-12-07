# Ordering Registry Configuration, Filters, and Meter Registration

`MeterRegistry` is the central point for an application to register and access Micrometer meters. The registry is also where global settings such as default tags, rules for accepting or denying meters, name/tag normalization, and distribution settings are applied. The order in which these steps are performed affects meter identities, time series counts, and the final data exported to the monitoring system.

A key principle when building instrumentation is to **initialize the registry, apply configuration and filters, and only then bind binders or register meters**. If meters are registered first, rules added afterward generally apply only to meters registered later; they do not automatically rewrite or remove already-existing meters. This lesson explains that sequence, how to organize configuration in standalone Java, and how to apply the same approach in Spring Boot.

## Role of MeterRegistry

Micrometer provides a common API to create and update Counter, Gauge, Timer, DistributionSummary, and other meter types. MeterRegistry manages registration and allows looking up meters by their identity. The concrete registry decides how measurements are held or exported.

A meter ID is fundamentally identified by its name and tag set. For example, the two meters below share the same name but are two distinct meter IDs:

~~~java
registry.counter("orders.created", "channel", "web");
registry.counter("orders.created", "channel", "store");
~~~

The registry can reuse a meter when the same name and tag set are registered multiple times. Therefore, when common tags or filters are applied affects the final ID that gets registered.

## Recommended Configuration Sequence

~~~mermaid
flowchart TD
    A[Create MeterRegistry] --> B[Set common tags]
    B --> C[Add MeterFilters]
    C --> D[Configure distributions]
    D --> E[Bind MeterBinders]
    E --> F[Register application meters]
    F --> G[Record measurements]
    G --> H[Registry exports or exposes metrics]
~~~

The sequence above represents a safe, readable, and testable organization:

1. **Create the registry:** choose an implementation matching the application's execution purpose.
2. **Set common tags:** add dimensions applicable to most meters such as `application`, `environment`, or `region`.
3. **Add filters:** define which meters are accepted, denied, or normalized; cap tag value domains.
4. **Configure distributions:** specify histograms, percentiles, or SLOs for distribution meters when needed.
5. **Bind binders:** register built-in meter groups such as JVM, class loader, processor, or system metrics.
6. **Register business meters:** create the application's counters, gauges, timers, and summaries.
7. **Record measurements and export data:** update meters at runtime; the registry executes the storage or export mechanism of the active implementation.

In real applications, registry creation is typically handled by the framework or auto-configuration. In that case, use the framework's customizer mechanism to ensure configuration is applied when the registry is created and before binders or business meters are registered.

## 1. Create the Registry Before Registering Meters

In a standalone Java program, you can create `SimpleMeterRegistry` to learn and test API behavior:

~~~java
MeterRegistry registry = new SimpleMeterRegistry();
~~~

`SimpleMeterRegistry` stores measurements in memory and requires no endpoint or monitoring backend. Using the same `MeterRegistry` API, an application can select a different registry when exporting metrics.

Importantly, do not call `registry.counter(...)`, `Timer.builder(...).register(registry)`, or `MeterBinder.bindTo(registry)` before finishing configuration. Those calls can register meters immediately.

## 2. Set Common Tags

Common tags are key/value pairs added to meters registered through the registry. They are useful for distinguishing application, environment, and deployment region:

~~~java
registry.config().commonTags(
    "application", "checkout",
    "environment", "prod",
    "region", "ap-southeast-1"
);
~~~

After this configuration, meters registered later receive these common tags alongside their own declared tags. For example:

~~~java
Counter orders = registry.counter(
    "orders.created",
    "channel", "web"
);
~~~

This meter has the dimensions `application=checkout`, `environment=prod`, `region=ap-southeast-1`, and `channel=web`.

Only add common tags with stable values. `application`, `environment`, and `region` typically have small value domains. Do not use user ID, request ID, randomly generated container hostnames, or per-request changing information as common tags. A common tag applied across many meters multiplies the cardinality of the entire registry.

Common tags are applied when a meter is registered. If a meter already existed before calling `commonTags(...)`, do not expect the registry to alter that meter's ID or retroactively add new tags. Therefore, configure common tags immediately after creating the registry.

## 3. Add MeterFilters Before Creating Meters

`MeterFilter` allows controlling meters during registration. Common task categories include:

| Capability | Purpose | Example |
|---|---|---|
| Accept or deny | Accept or reject meters based on conditions | Exclude debug meters from the registry |
| Map | Rename meters or transform IDs/tags | Normalize names/tags to conventions |
| Configure | Adjust distribution settings | Apply histogram or percentile settings |

For example, deny meters with a `debug.` prefix and limit the number of `uri` values for HTTP server metrics:

~~~java
registry.config()
    .meterFilter(MeterFilter.denyNameStartsWith("debug."))
    .meterFilter(MeterFilter.maximumAllowableTags(
        "http.server.requests",
        "uri",
        100,
        MeterFilter.deny()
    ));
~~~

The first filter rejects meters starting with `debug.`. The second filter limits the number of distinct values of the `uri` tag for meters whose names start with `http.server.requests`. When the limit is exceeded, the filter passed as the fallback action rejects corresponding new meters.

This limit is a safety guardrail when input data behaves unexpectedly. It does not replace using route templates such as `/orders/{id}` instead of URLs containing actual IDs. If a meter is denied, dashboards or alerts relying on it may miss data; monitor this and choose appropriate limits.

### Filter Order Matters

When multiple filters exist, add them in a clear order and test the result. One filter may reject a meter, another may rename or alter tags, and another may configure distributions. If multiple rules affect the same meter ID, application order can influence the outcome.

Consolidate related rules in one registry configuration location instead of scattering them across business layers. When transforming names or tags, write rules with a specific purpose and inspect the resulting meter ID after registration. Do not use filters to mask a tag with an unbounded value domain; normalize values where instrumentation is created.

## 4. Configure Distributions Before Meters Are Registered

`Timer` and `DistributionSummary` can provide distribution statistics such as histograms, percentiles, or SLOs. These settings affect how much data is exported per meter ID.

For example, a timer measuring payment processing duration can enable a percentile histogram and SLO thresholds:

~~~java
Timer paymentTimer = Timer.builder("payment.processing")
    .description("Payment processing time")
    .tag("dependency", "gateway")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);
~~~

In this example, tags and distribution settings are declared on the builder before `register(registry)` creates or looks up the corresponding meter. When a shared distribution rule is needed for a group of meters, it can be applied via a `MeterFilter` that supports `configure`. Whether using a builder or a filter, the configuration must be in effect when the meter is registered.

Histograms can generate multiple series for a single meter ID, such as buckets, count, and sum in registries supporting Prometheus histograms. Therefore, only enable histograms when backend distribution queries or percentile calculations are needed. Choose a reasonable number of buckets/SLOs and evaluate the impact on cardinality.

## 5. Bind MeterBinders After Configuring the Registry

Micrometer provides `MeterBinder` implementations to register built-in groups of meters. For example, JVM binders can produce metrics for memory, garbage collection, threads, and class loaders. When `bindTo(registry)` is called, the binder registers its meters into the registry.

~~~java
new ClassLoaderMetrics().bindTo(registry);
new JvmMemoryMetrics().bindTo(registry);
new ProcessorMetrics().bindTo(registry);
~~~

Because a binder can register many meters inside the `bindTo` call, configure common tags and filters beforehand. If you bind first and add filters later, do not expect already-created meters to be automatically denied or re-tagged.

Not every application needs every binder. Select binders based on operational questions and the real backend; adding unnecessary meters increases the volume of metrics to collect and maintain.

## 6. Register Business Meters and Record Data

After completing registry and binder configuration, register business meters:

~~~java
Counter orders = Counter.builder("orders.created")
    .description("Number of created orders")
    .tag("channel", "web")
    .register(registry);

Timer checkout = Timer.builder("checkout.processing")
    .description("Checkout processing time")
    .tag("operation", "authorize")
    .register(registry);

orders.increment();
checkout.record(() -> processCheckout());
~~~

As meters are registered, the registry applies the configured settings and filters. Subsequent measurement updates go through the meter API without repeating registry configuration on every recording.

Do not create a new registry for every request. A registry typically has a lifecycle tied to the application or a stable measurement scope. Creating a new registry per request fragments measurements, wastes resources, and makes consistent data export difficult.

## Standalone Java Example: Configure First, Register Later

The following example gathers the steps into an initialization method. The `MeterFilter`, `ClassLoaderMetrics`, `JvmMemoryMetrics`, and `ProcessorMetrics` classes must be imported from Micrometer Core accordingly.

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.binder.jvm.ClassLoaderMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.ProcessorMetrics;

import java.time.Duration;

public class RegistrySetup {

    public static void main(String[] args) {
        MeterRegistry registry = createRegistry();

        try {
            Counter orders = Counter.builder("orders.created")
                .tag("channel", "web")
                .register(registry);

            Timer checkout = Timer.builder("checkout.processing")
                .tag("operation", "authorize")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                    Duration.ofMillis(100),
                    Duration.ofMillis(300),
                    Duration.ofSeconds(1)
                )
                .register(registry);

            orders.increment(3);
            checkout.record(() -> {
                // Replace with the business operation to measure.
            });

            System.out.println("Orders = " + orders.count());
            System.out.println("Checkout count = " + checkout.count());
            System.out.println("Registered meters = " + registry.getMeters().size());
        } finally {
            registry.close();
        }
    }

    private static MeterRegistry createRegistry() {
        MeterRegistry registry = new SimpleMeterRegistry();

        // A. Configure common tags.
        registry.config().commonTags(
            "application", "checkout",
            "environment", "local"
        );

        // B. Add filters.
        registry.config()
            .meterFilter(MeterFilter.denyNameStartsWith("debug."))
            .meterFilter(MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()
            ));

        // C. Bind built-in meter groups after configuration.
        new ClassLoaderMetrics().bindTo(registry);
        new JvmMemoryMetrics().bindTo(registry);
        new ProcessorMetrics().bindTo(registry);

        return registry;
    }
}
~~~

`createRegistry()` returns the configured registry with binders already bound. Only after this method finishes does `main` register business meters. This organization makes the order explicit and allows reusing configuration from a single point.

In real applications, consider managing each binder's lifecycle according to your Micrometer version. Some binders may hold resources or require closing when the application stops; follow the lifecycle API of the corresponding binder when using them.

## Configuration in Spring Boot

With Spring Boot Actuator, the framework typically creates and manages `MeterRegistry`. Do not manually create a separate `SimpleMeterRegistry` just for configuration if the goal is to configure the registry Actuator uses. Use `MeterRegistryCustomizer` to add common tags and filters to the Spring Boot-managed registry.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> metricsCommonTags() {
        return registry -> registry.config()
            .commonTags(
                "application", "checkout",
                "environment", "prod"
            )
            .meterFilter(MeterFilter.denyNameStartsWith("debug."))
            .meterFilter(MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()
            ));
    }
}
~~~

Spring Boot applies customizers to the auto-configured registry. This ensures common tags and filters are established during registry configuration, before meter binders are bound and business meters are used. If a project has multiple customizers, control their order using Spring's ordering mechanism and avoid conflicting configurations modifying the same tag.

Distinguish registry configuration from export endpoint configuration. For example, exposing the Prometheus endpoint is an Actuator and web exposure setting; it does not replace common tags or `MeterFilter`. Similarly, adding the Prometheus registry dependency lets Spring Boot create the right registry, but tags and filters still need to be configured at the right time.

## What Happens If Configured After Meters Are Registered?

Suppose the application registers a counter first:

~~~java
Counter orders = registry.counter("orders.created", "channel", "web");
orders.increment();
~~~

And only afterward adds common tags and filters:

~~~java
registry.config().commonTags("application", "checkout");
registry.config().meterFilter(MeterFilter.denyNameStartsWith("debug."));
~~~

Do not assume the already-existing `orders.created` counter will automatically gain `application=checkout`. Likewise, an already-registered `debug.` meter will not disappear merely because a filter later rejects that name for subsequent registrations. Filters take effect during meter registration; they are not a mechanism that scans and rewrites the entire registry retroactively.

If you discover configuration was added too late:

1. Identify which meters were registered prior to the configuration.
2. Inspect the actual meter IDs and determine which meters need to be recreated.
3. Adjust initialization order so configuration runs before binders and instrumentation.
4. In an appropriate environment, recreate the registry or restart the application so all meters are registered under the new rules.
5. Verify exported data after deployment to confirm tags and filters are active.

Do not try to patch the aftermath by adding another tag or creating a new registry in each component. Bring configuration back to a single initialization point with an explicit order.

## Testing Configuration Order

You can use `SimpleMeterRegistry` to test common tags and filters without connecting to Prometheus. Example:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

registry.config()
    .commonTags("application", "checkout")
    .meterFilter(MeterFilter.denyNameStartsWith("debug."));

registry.counter("orders.created", "channel", "web").increment();

assertEquals(
    1.0,
    registry.get("orders.created")
        .tag("channel", "web")
        .counter()
        .count()
);

assertEquals(
    "checkout",
    registry.find("orders.created")
        .tag("application", "checkout")
        .meter()
        .getId()
        .getTag("application")
);

assertNull(registry.find("debug.internal.events").meter());
~~~

In real tests, include the corresponding JUnit imports and assertions. Also test cases where a filter denies a meter and where `maximumAllowableTags` exceeds its threshold. These tests verify registry behavior in memory; they do not replace integration tests for export endpoints, network protocols, or the monitoring backend.

A helpful testing checklist:

- Common tags appear on meters registered after configuration.
- Denied meters are not registered as active meters.
- Tag values are mapped or normalized accurately.
- Tag limits trigger when exceeding the allowed number of values.
- Histogram/SLO settings are applied to the target timers or summaries.
- Binders are bound after common tags and filters are configured.
- The registry is closed according to its lifecycle.

## Common Design Mistakes

| Mistake | Consequence | Better Organization |
|---|---|---|
| Registering meters before adding common tags | Earlier meters miss expected common tags | Configure common tags before any registration |
| Binding JVM binders before adding filters | Already-registered binder meters may bypass new rules | Add filters before `bindTo(registry)` |
| Creating a registry per request | Data fragments and registries grow unnecessarily | Use a registry with application lifecycle |
| Placing configuration across multiple business layers | Hard to tell which filters apply and in what order | Centralize configuration in a factory or customizer |
| Using filters instead of normalizing inputs | Meters may be denied while the cardinality source remains | Normalize tags right where meters are created |
| Enabling histograms on every timer | Series count and storage cost increase | Enable based on query and SLO needs |

## Key Takeaways

- `MeterRegistry` must be configured before meters or binders are registered.
- Set common tags early so meters share consistent application context.
- Add `MeterFilter` instances before registration so accept, deny, map, and configure rules take effect.
- Filter declaration order should be explicit and tested when multiple rules interact.
- Configure histograms and SLOs before registering the timers/summaries they apply to.
- Bind meter binders after common tags and filters.
- Register business meters once the registry is ready; never create a registry per request.
- In Spring Boot, use `MeterRegistryCustomizer` to configure the framework-managed registry.
- Filters do not retroactively rewrite existing meters; when configured too late, inspect and recreate registries/meters under the proper lifecycle.

When organized in the right order, all meters across the application adhere to the same tag rules, cardinality caps, and distribution statistics. This makes Micrometer data more consistent, reduces export surprises, and gives operations teams higher confidence in dashboards and alerts.
