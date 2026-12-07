# MeterRegistryCustomizer for Shared Tags and Registry Configuration

## Objectives

In a Spring Boot application, metrics are typically produced from many places: HTTP server, JVM, database client, cache, message broker, and business instrumentation. If each place adds the application, environment, or region tag on its own, configuration easily becomes duplicated and inconsistent.

Spring Boot provides MeterRegistryCustomizer to apply shared configuration to the MeterRegistry managed by the application. A customizer can add common tags, register a MeterFilter, or adjust registry configuration before meters are used.

After this lesson, you will be able to:

- Create a MeterRegistryCustomizer bean to add shared tags.
- Distinguish common tags from meter-specific tags and OTLP resource attributes.
- Choose stable, low-cardinality tag values.
- Use a customizer to configure MeterFilter and distribution statistics.
- Choose between a generic customizer for all registries or a customizer per registry type.
- Test configuration with SimpleMeterRegistry and the Spring application context.

## Where Does MeterRegistryCustomizer Operate?

MeterRegistry is where meters such as Counter, Gauge, Timer, and DistributionSummary are registered and managed. Spring Boot auto-configuration creates registries based on the registry implementations on the classpath and application configuration.

MeterRegistryCustomizer is a callback applied by Spring Boot to a registry. The interface has a single `customize(registry)` method. When declared as a bean, Spring Boot invokes the customizer during registry configuration, before binders and instrumentation use that registry.

Conceptual diagram:

~~~text
Spring Application Context
        |
        v
Auto-configured MeterRegistry
        |
        v
MeterRegistryCustomizer beans
        |
        +--> common tags
        |
        +--> MeterFilter
        |
        +--> distribution configuration
        |
        v
MeterBinder and instrumentation register meters
        |
        v
Registry exports metrics to backend
~~~

The key point is that the customizer configures the registry, and meters registered afterward receive the appropriate configuration. This is the central place for policies applied across many meters, rather than repeating the same tag or filter in every component.

## Adding Common Tags with MeterRegistryCustomizer

### Choosing Shared Tags

Common tags are dimensions meaningful to most or all metrics in a registry. For example:

| Tag | Example | Characteristics |
|---|---|---|
| application | orders-api | Stable application name |
| environment | production | Small set of values such as local, staging, production |
| region | ap-southeast-1 | Deployment region from a bounded value set |
| cluster | payments-prod | Managed cluster name |

These tags help filter or group metrics by deployment environment. They should not contain per-request values such as request ID, trace ID, user ID, session ID, email, timestamp, or full URL. Those values rapidly multiply time series counts and can introduce sensitive data into the metrics system.

### Declaring a Customizer in Spring Boot

Example configuring three common tags in application properties:

~~~yaml
spring:
  application:
    name: orders-api

app:
  metrics:
    environment: production
    region: ap-southeast-1
~~~

Customizer bean:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.core.env.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags(Environment environment) {
        String application = environment.getProperty(
                "spring.application.name", "application");
        String deploymentEnvironment = environment.getProperty(
                "app.metrics.environment", "local");
        String region = environment.getProperty(
                "app.metrics.region", "unknown");

        return registry -> registry.config().commonTags(
                "application", application,
                "environment", deploymentEnvironment,
                "region", region
        );
    }
}
~~~

This customizer applies the same tag set to meters on the registries managed by Spring Boot. For example, a business Counter registered afterward:

~~~java
Counter.builder("business.orders.created")
        .tag("channel", "web")
        .register(registry);
~~~

will have all three common tags plus the specific tag channel=web. There is no need to repeat application, environment, and region in every builder.

### Set Common Tags Before Registering Meters

Common tags belong to registry configuration. Apply them in a customizer before meters are created. Do not wait until the application has already registered numerous meters and then change common tags expecting old meters to be retroactively updated.

In Spring Boot, a customizer bean is the right extension point for this configuration because Boot invokes them while preparing the registry. For registries created manually outside Spring or registered manually, the application must invoke the customizer itself or apply the same configuration before registering meters.

## Common Tags, Meter Tags, and OTLP Resource Attributes

These three types of information serve different purposes:

| Type | Attached where | Example | Used to |
|---|---|---|---|
| Common tags | On every meter of a registry | environment=production | Filter or group metrics in the registry |
| Meter-specific tags | On a specific meter | method=GET, status=2xx | Analyze dimensions of that metric |
| Resource attributes | On telemetry resource | service.name=orders-api | Identify the service/process producing telemetry |

Do not treat the common tag `application` as a replacement for OTLP's `service.name` resource attribute. A backend may use resource attributes to separate services and metric attributes to analyze individual meters. When exporting OTLP, configure resource attributes via the corresponding Spring Boot/Micrometer exporter configuration.

For example, `environment` and `region` may need to be exported both as resource attributes and as metric tags depending on the query model. If using both, align names and values to avoid two conflicting sources of metadata.

## Combining Common Tags with MeterFilter

MeterRegistryCustomizer is not only for adding tags. It can configure a MeterFilter to control meters before they are registered.

For example, the same configuration can add common tags and limit the number of URI values on HTTP metrics:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> metricsRegistryCustomizer() {
        return registry -> {
            registry.config().commonTags(
                    "application", "orders-api",
                    "environment", "production"
            );

            registry.config().meterFilter(
                    MeterFilter.maximumAllowableTags(
                            "http.server.requests",
                            "uri",
                            100,
                            MeterFilter.deny()
                    )
            );
        };
    }
}
~~~

The filter limits up to 100 distinct values for the `uri` tag on meters whose names start with `http.server.requests`. Once new values exceed the limit, new meters are denied. The filter does not automatically normalize unusual URIs into a fallback group; route templates still must be normalized in instrumentation.

Configure filters before the first meter is registered. Also pay attention to ordering across multiple MeterFilters: a filter returning ACCEPT can short-circuit the accept check and prevent subsequent accept filters from being called. Place DENY conditions and cardinality limits before broad allow filters.

## Configuring Histograms or Percentiles by Meter Type

You can use MeterRegistryCustomizer to register a custom MeterFilter, and then configure distributions for meters that need histograms. Example:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.distribution.DistributionStatisticConfig;

MeterFilter httpLatencyHistogram = new MeterFilter() {
    @Override
    public DistributionStatisticConfig configure(
            Meter.Id id,
            DistributionStatisticConfig config) {
        if (id.getName().equals("http.server.requests")) {
            return DistributionStatisticConfig.builder()
                    .percentilesHistogram(true)
                    .build()
                    .merge(config);
        }

        return config;
    }
};
~~~

Register the filter inside a customizer:

~~~java
@Bean
MeterRegistryCustomizer<MeterRegistry> httpMetricsConfiguration() {
    return registry -> registry.config()
            .meterFilter(httpLatencyHistogram);
}
~~~

This is an illustrative configuration. In a real application, enable histograms only for metrics where dashboards or alerts require percentile analysis. Histograms create additional bucket series and increase storage cost, so consider the number of routes, methods, statuses, and combined tags.

If you want to configure distributions via application properties, Spring Boot also provides the `management.metrics.distribution.*` property group for percentile histograms, percentiles, SLAs, and statistic bounds. Choose properties for static configuration policies; use customizers/filters when logic by meter name or registry type is needed.

## Customizer for All Registries or a Specific Registry?

### Generic Customizer

Declare the generic type as MeterRegistry:

~~~java
@Bean
MeterRegistryCustomizer<MeterRegistry> commonTags() {
    return registry -> registry.config()
            .commonTags("environment", "production");
}
~~~

This is suitable for common tags, filters, and policies that should apply uniformly to all registries managed by Spring Boot.

### Registry-Type-Specific Customizer

If the configuration is meant only for one implementation, use a concrete generic type:

~~~java
@Bean
MeterRegistryCustomizer<PrometheusMeterRegistry> prometheusNamingPolicy() {
    return registry -> {
        // Configuration specific to PrometheusMeterRegistry only.
    };
}
~~~

This example requires the Prometheus registry dependency and the corresponding PrometheusMeterRegistry import. Do not use a concrete type if the application must support multiple backends and the policy should be identical.

### Multiple Customizers and Ordering

Spring Boot can apply multiple MeterRegistryCustomizer beans. When order matters, declare `@Order` on the bean or bean factory method to express the desired order. For example, common tags and limiting filters should be configured before customizers with broad ACCEPT decisions.

For maintainability, group related policies into a clear configuration or split them into named, tested customizers with explicit ordering. Avoid creating multiple customizers that modify the same tag key or alter histogram configuration without a convention.

## Properties or MeterRegistryCustomizer?

Spring Boot provides properties for many common metrics configurations:

~~~yaml
management:
  metrics:
    tags:
      environment: production
      region: ap-southeast-1
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

Properties are usually suitable when configuration can be expressed directly in YAML and varies by profile or deployment environment. MeterRegistryCustomizer is suitable when you need to:

- Use values from beans or Java logic.
- Apply configuration by MeterRegistry type.
- Combine common tags with MeterFilter.
- Write `configure` rules based on meter name.
- Reuse a configuration policy across multiple applications.

Do not configure the same policy in multiple places unnecessarily. If the common tag `environment` is declared in both `management.metrics.tags` and a customizer with different values, the result may contain duplicate tag keys or fail during meter creation. Choose a single authoritative configuration source.

## Controlling Cardinality of Common Tags

Common tags are attached to every meter, so every new value of a common tag can multiply the number of metric series across the entire registry.

Suppose an application has:

- 30 meter names.
- 4 environments.
- 3 regions.
- 5 method values for some HTTP meters.

Common tag dimensions alone can multiply the series count by 4 x 3 = 12 per meter. Meter-specific tags continue increasing the number of combinations.

Choose common tags following these principles:

1. Values come from a finite, managed set.
2. Values remain stable over an instance's lifetime.
3. The same concept uses the same key and format across all meters.
4. No personal data or per-request IDs are included.
5. Do not create tags solely to distinguish individual pods if the backend already has corresponding resource attributes or target labels.

Avoid using random hostnames, container IDs, or deployment timestamps as common tags if they cause series counts to grow on every rollout. If instance identification is needed, prefer resource attributes or backend-managed scrape metadata.

## Testing MeterRegistryCustomizer

### Unit Testing with SimpleMeterRegistry

You can invoke the customizer directly with SimpleMeterRegistry to verify common tags are applied:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;

import static org.assertj.core.api.Assertions.assertThat;

class MetricsConfigurationTest {
    @Test
    void addsCommonTagsToRegisteredMeters() {
        MeterRegistryCustomizer<MeterRegistry> customizer =
                registry -> registry.config().commonTags(
                        "application", "orders-api",
                        "environment", "test"
                );

        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            customizer.customize(registry);

            Counter counter = Counter.builder("business.orders.created")
                    .tag("channel", "web")
                    .register(registry);

            assertThat(counter.getId().getTag("application"))
                    .isEqualTo("orders-api");
            assertThat(counter.getId().getTag("environment"))
                    .isEqualTo("test");
            assertThat(counter.getId().getTag("channel"))
                    .isEqualTo("web");
        } finally {
            registry.close();
        }
    }
}
~~~

The test verifies that both common tags and meter-specific tags appear on `Meter.Id` after registration.

### Testing Filters Inside a Customizer

When a customizer installs a MeterFilter, register meters after calling `customize()`, then verify:

- Allowed meters can be registered.
- Denied meters do not appear.
- Meters exceeding maximum allowable tags are denied.
- Common tags are still attached to registered meters.

### Testing the Spring Application Context

A test with `@SpringBootTest` can inject the Spring Boot auto-configured MeterRegistry, create a meter, and inspect the common tags. This verifies that the customizer bean is actually discovered and applied by Spring in the context, rather than only testing a standalone lambda.

If the application has multiple registries, verify each expected registry. For a customizer using a concrete generic type, confirm it only affects the corresponding registry.

## Common Mistakes

**Adding common tags in every meter builder.** This duplicates configuration and makes it easy to miss a tag in one component. Use a customizer for shared dimensions.

**Using high-cardinality tags.** Request ID, user ID, session ID, and timestamp are unsuitable as common tags.

**Confusing common tags with resource attributes.** Common tags are meter dimensions; resource attributes identify the telemetry source. Configure OTLP resources separately when needed.

**Registering the customizer too late.** Meters created before common tags or filters are configured may not receive the expected policies.

**Placing broad ACCEPT before limiting filters.** An early ACCEPT decision can prevent later accept filters from being called. Put deny and cardinality guards before broad allows.

**Configuring the same tag in multiple places.** Avoid declaring duplicate keys in properties, customizers, and individual meter builders.

**Enabling histograms for all meters.** Histograms increase series counts. Enable them only for metrics with a clear need for percentile analysis.

**Assuming customizers automatically apply to registries created manually outside Spring.** If a registry is manually created outside auto-configuration, invoke the customizer manually or configure the registry before registering meters.

## Deployment Checklist

1. Choose meaningful, low-cardinality common tags.
2. Source values from application properties or an authoritative deployment configuration.
3. Declare `MeterRegistryCustomizer<MeterRegistry>` for shared policies.
4. Use a concrete generic type only when configuration applies exclusively to one registry.
5. Configure common tags and MeterFilter before the first meter is registered.
6. Place deny and cardinality limiters before broad ACCEPT filters.
7. Distinguish meter tags from OTLP resource attributes.
8. Choose properties for static configuration and customizers for Java logic or per-registry configuration.
9. Check for key conflicts between common tags and meter-specific tags.
10. Test `Meter.Id`, filter decisions, and the Spring application context.
11. Verify the export endpoint has the expected tags and histograms.

## Conclusion

MeterRegistryCustomizer is Spring Boot's extension point for configuring MeterRegistry centrally. Use `commonTags()` for stable dimensions such as application, environment, and region; use `MeterFilter` to limit or transform meters; and use `configure()` when adjusting histograms by meter type. Keep common tags low-cardinality, distinguish them from OTLP resource attributes, and apply customizers before meters are registered. Testing both `Meter.Id` and Spring auto-configured registries ensures shared policies are applied consistently.

## References

- [Spring Boot - Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MeterRegistryCustomizer, common tags, and configuring metrics via properties.
- [Micrometer - MeterRegistry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html): registries, common tags, and meter management.
- [Micrometer - Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): accept, map, configure, and cardinality limiting.
- [Spring Boot - Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `management.metrics.tags` and `management.metrics.distribution` properties.
