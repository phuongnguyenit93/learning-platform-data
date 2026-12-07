# Common Tags by Service, Environment, and Deployment Region

Tags are key–value pairs attached to meters to categorize and query metrics. In a system spanning multiple applications, environments, and deployment regions, three pieces of metadata—**service**, **environment**, and **region**—typically serve as foundational classification dimensions. Exposing them as common tags allows operators to filter, compare, and aggregate measurements consistently across services.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, Micrometer provides Counter, Gauge, Timer, Distribution Summary, and registries to export metrics. Tag design must preserve operational context without allowing the number of time series to grow out of control. This lesson focuses on defining those three foundational tags, supplying values per deployment environment, and applying them uniformly in Java/Spring Boot applications.

## 1. Why are common tags needed?

The metric name states what is being measured; tags state which group the measurement belongs to. For instance, a request count metric can be categorized by service, environment, and region:

~~~text
http.server.requests{
  service="checkout-service",
  environment="production",
  region="ap-southeast-1"
}
~~~

When these tags appear consistently across meters, operators can:

- Filter dashboards to view a single service or environment.
- Compare the same service between staging and production.
- Compare latency or error rates across deployment regions.
- Aggregate measurements across multiple instances of the same service.
- Write clearly scoped alerts, such as alerting only on `checkout-service` errors in production.

If each development team chooses different keys and values, queries become difficult to aggregate. For example, one service uses `app`, another uses `application`, and another uses `service_name`; similarly, `prod`, `production`, and `prd` may all refer to the same environment. A unified set of foundational tags prevents unnecessary divergence.

## 2. Defining semantics and conventions for each tag

Key names, meanings, data sources, and valid value sets should be standardized before applying them system-wide.

| Tag | Meaning | Example values | Recommended source |
|---|---|---|---|
| service | Logical name of the service emitting the metric | checkout-service, catalog-service | Application config or deployment metadata |
| environment | Environment where the service is running | development, staging, production | Deployment-environment config |
| region | Infrastructure region where the service instance runs | ap-southeast-1, us-east-1 | Platform config, cloud metadata, or deployment |

**service** should represent a stable logical application or service. It should not be a Java class name, pod name, hostname, or individual instance ID. For example, `checkout-service` may have many replicas, yet all replicas carry the same `service` tag.

**environment** describes where the workload runs, not the state of a request. Use a bounded, consistently lowercase value set such as `development`, `staging`, `production`. Do not mix `prod`, `production`, and `live` if they share the same meaning.

**region** is the deployment region of the metric-emitting instance itself. For example, an instance running in `ap-southeast-1` carries `region="ap-southeast-1"` on its metrics. Do not take `region` from request headers, users, tenants, or a target service's region if that does not reflect the instance's own deployment location. If you need to measure the target region of a cross-region call, use a separate business tag such as `target_region` with a controlled value set.

The names `service`, `environment`, and `region` in these examples represent a simple convention. If your organization already has an established standard, follow that exact standard across every service and backend. What matters is keeping the same keys with consistent meanings, value types, and normalization across the entire system.

The module name `OBSERVABILITY_INSTRUMENTATION_MICROMETER` scopes this lesson. When instrumenting a real application, the `service` tag value must be the actual running service name, such as `checkout-service`, not the learning module name.

## 3. Supplying tag values from environment configuration

Do not hardcode `production` or a specific region in source code shared across environments. Place values in deployment configuration and let Spring Boot inject them into the registry.

Example `application.yml`:

~~~yaml
spring:
  application:
    name: checkout-service

management:
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${APP_ENV:development}
      region: ${DEPLOYMENT_REGION:local}
~~~

In the configuration above:

- `spring.application.name` defines the logical service name.
- `APP_ENV` is supplied by the runtime environment, such as `staging` or `production`.
- `DEPLOYMENT_REGION` is supplied by the deployment platform, such as `ap-southeast-1`.
- Default values `development` and `local` simplify local runs; production should explicitly declare both variables.

Example environment variables when running the application:

~~~bash
APP_ENV=production
DEPLOYMENT_REGION=ap-southeast-1
~~~

In Docker Compose, Kubernetes, or other deployment systems, declare both variables per deployment configuration. If `region` is sourced from cloud metadata or node labels, resolve it into a stable configuration value at startup. Avoid calling a metadata service on every metric recording or reading location info from request payloads.

Verify actual values at startup. A missing variable could cause every instance to fall back to `local`, misclassifying production dashboards. Consider failing fast when a production environment lacks a valid region rather than silently exporting data with default values.

## 4. Spring Boot automatically applies common tags to the registry

With Spring Boot Actuator and a Micrometer registry on the classpath, `management.metrics.tags.*` properties are used to append common tags to meters managed by the registry. This approach fits when tag values come from configuration and need no custom initialization logic.

Basic dependencies in Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Once the application starts, you can inspect the `/actuator/prometheus` endpoint (when exposed) to confirm metrics include the common labels. An exposition line might look like:

~~~text
checkout_orders_completed_total{
  service="checkout-service",
  environment="production",
  region="ap-southeast-1",
  channel="web"
} 42
~~~

Metric names and formatting may be normalized by the registry; verify that the three labels carry the expected values and appear consistently.

### When Java customization is needed

If values come from a dedicated configuration class or require validation/normalization logic before attaching to the registry, use `MeterRegistryCustomizer`:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsTagConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags(
            @Value("${spring.application.name}") String service,
            @Value("${app.environment}") String environment,
            @Value("${app.region}") String region) {

        return registry -> registry.config().commonTags(
                "service", service,
                "environment", environment,
                "region", region
        );
    }
}
~~~

Corresponding configuration can live in `application.yml`:

~~~yaml
spring:
  application:
    name: checkout-service

app:
  environment: ${APP_ENV:development}
  region: ${DEPLOYMENT_REGION:local}
~~~

`MeterRegistryCustomizer` allows customizing the Spring Boot-managed registry before meters are registered. When using this approach, do not redeclare the same three tags in `management.metrics.tags`; choose a single primary configuration source to avoid duplication and drift.

For Java applications without Spring Boot, apply common tags directly after creating the registry and before registering meters:

~~~java
registry.config().commonTags(
        "service", serviceName,
        "environment", environment,
        "region", region
);
~~~

Call timing matters: configure common tags before creating meters. Do not create meters on one registry, create another registry with common tags, and expect existing meters to move over automatically.

## 5. How common tags differ from per-meter tags

Common tags describe context applicable to most or all metrics of a service. Per-meter tags describe classification dimensions meaningful only for a specific measurement.

For example, `service`, `environment`, and `region` are common tags; `method`, `status`, and `channel` may be per-meter tags:

~~~java
Counter completed = Counter.builder("checkout.orders.completed")
        .description("Number of completed checkout orders")
        .tag("channel", "web")
        .register(registry);

Timer requestDuration = Timer.builder("checkout.request.duration")
        .description("Checkout request duration")
        .tag("method", "POST")
        .tag("status", "success")
        .register(registry);
~~~

When exported, these meters receive both common tags and per-meter tags. Queries can then filter by region or environment first, and further slice by `channel`, `method`, or `status`.

Do not add unrelated tags to every meter merely to give all metrics the same columns. For instance, `payment_type` makes sense for payment metrics but not necessarily for JVM heap metrics. Keep the common tag set small and stable; add per-meter tags only when they answer a specific operational question.

## 6. Controlling cardinality when combining tags

Every combination of metric name and tag values creates a separate time series. Therefore, even though `service`, `environment`, and `region` all have bounded values, their combination count multiplies across services, environments, and regions.

For example, a system with:

- 8 services.
- 3 environments.
- 4 deployment regions.

These three common tags alone create up to 8 × 3 × 4 = 96 combinations per meter name if every service runs in every environment and region. Across 40 meter names, that yields 3,840 base time series before adding per-meter tags, histogram buckets, or auxiliary series.

This is an intentional cost if those dimensions are necessary for operations. However, do not expand value sets arbitrarily. Follow these principles to control cardinality:

- Use service names from a stable service catalog; never put pod names or request data into `service`.
- Normalize `environment` to a finite set of values; do not use branch names, build numbers, or pull request names.
- Use `region` from a deployment region catalog; do not use coordinates, free-form city names, or client-supplied values.
- Avoid tags with near-unique values like `userId`, `orderId`, `sessionId`, email, `requestId`, and URLs containing IDs.
- Only add `availability_zone`, `cluster`, or `namespace` if querying by those dimensions is genuinely required and the series impact has been evaluated.

Do not use metric tags to store detailed event data. When investigating a specific request or user, logs and traces are more suitable because they handle high-granularity data without forcing the metrics backend to create a time series for every value.

## 7. Distinguishing service, instance, and target region

In a service with multiple replicas, multiple instances may all emit:

~~~text
service="checkout-service"
environment="production"
region="ap-southeast-1"
~~~

These tags enable aggregation at the service or region level. If you need to distinguish individual replicas to diagnose an unhealthy instance, use the `instance` label managed by the discovery/scrape mechanism or monitoring platform. Do not put pod UIDs or churning hostnames into common tags when the backend already identifies targets.

Also distinguish `region` from the region toward which a request is routed. An instance in Singapore may handle a request targeting another region; `region` still describes where the instance is running. If cross-region routing is a business metric worth analyzing, use a separate dimension like `target_region` allowing only defined region values.

In multi-region systems, ensure every region follows the same key and value conventions. If one region appears in variants like `ap-southeast-1`, `singapore`, and `sg`, aggregation queries may treat them as three separate groups.

## 8. Testing common tags

You can verify common tags directly in a Spring Boot test by registering a meter and inspecting its ID:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
        "spring.application.name=checkout-service",
        "management.metrics.tags.service=checkout-service",
        "management.metrics.tags.environment=staging",
        "management.metrics.tags.region=ap-southeast-1"
})
class MetricsTagConfigurationTest {

    @Autowired
    MeterRegistry registry;

    @Test
    void appliesServiceEnvironmentAndRegionTags() {
        Counter counter = registry.counter("checkout.test.counter");

        assertThat(counter.getId().getTag("service"))
                .isEqualTo("checkout-service");
        assertThat(counter.getId().getTag("environment"))
                .isEqualTo("staging");
        assertThat(counter.getId().getTag("region"))
                .isEqualTo("ap-southeast-1");
    }
}
~~~

This test confirms the registry applied the three tags with their configured values. You can add profile-specific configuration tests to ensure staging and production do not inadvertently share values.

Beyond unit tests, check the metrics endpoint or backend data in an integration environment. Verify that:

1. Platform metrics and business metrics both carry the three common tags.
2. `service`, `environment`, and `region` values match the running deployment.
3. Multiple replicas of the same service share identical values when in the same environment and region.
4. No spelling or casing variants outside the convention appear.
5. Time series counts remain within the expected cardinality budget.

## 9. Foundational tag design checklist

Before applying common tags to a service, confirm:

- `service` represents the stable logical name of the application.
- `environment` comes from deployment configuration and belongs to the agreed value set.
- `region` describes where the instance runs and comes from a reliable configuration source.
- Key names, casing, and value formatting are consistent across services.
- Common tags are configured before meters are registered.
- There is only a single primary configuration source for common tags.
- Per-meter tags have a clear query purpose and finite cardinality.
- Tags have been tested in the application and verified in data exported to the backend.

When these three foundational tags are designed consistently, metrics across services and deployment regions can be filtered, compared, and aggregated uniformly. Micrometer applies them at the instrumentation layer; deployment configuration supplies accurate values per environment; and bounding value sets keeps metrics cost-effective and reliably queryable.