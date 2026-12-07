# Auto-configuring MeterRegistry from Dependencies on the Classpath

Spring Boot Actuator auto-configures Micrometer so an application can record and export metrics without manually instantiating each MeterRegistry. When a registry implementation is placed on the runtime classpath, Spring Boot detects it via auto-configuration and adds the corresponding registry to CompositeMeterRegistry. The application only needs to inject MeterRegistry to register a Counter, Gauge, Timer, or DistributionSummary; the composite forwards recordings to the configured member registries.

This mechanism relies on dependencies, auto-configuration conditions, and configuration properties. Therefore, having a dependency on the classpath is an important prerequisite, but not proof that data has reached the backend. A registry can be disabled by a property, lack connection details, or be replaced by custom configuration. You need to understand the entire process from dependency to registry bean and exporter to control actual behavior.

This lesson belongs to the OBSERVABILITY_INSTRUMENTATION_MICROMETER module. This module teaches how to use Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled tags; integrate with Spring Boot; export metrics to monitoring systems; control cardinality; test instrumentation; and interpret operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of Spring Boot Actuator in Micrometer auto-configuration.
- Identify how a registry implementation on the runtime classpath is detected.
- Describe the role of CompositeMeterRegistry and member registries.
- Choose the appropriate dependency for the monitoring system to which metrics need to be exported.
- Control registries using `management.*.metrics.export` properties.
- Distinguish between backend registries and the MeterRegistry injected by business components.
- Use MeterRegistryCustomizer and MeterFilter to apply policies before meters are created.
- Inspect auto-configured registries in the Spring context and diagnose missing registries.

## 1. How Does Spring Boot Auto-configure MeterRegistry?

Spring Boot Actuator integrates Micrometer and provides auto-configuration for supported registry implementations. When the application starts, Spring Boot inspects the classpath, configuration conditions, and existing beans. Matching registries are created and added to CompositeMeterRegistry.

The startup flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Runtime classpath"] --> B["Spring Boot auto-configuration"]
    B --> C{"Registry implementation present?"}
    C -->|"Yes"| D["Create registry by implementation"]
    C -->|"No other backend"| E["Simple in-memory fallback"]
    D --> F["CompositeMeterRegistry"]
    E --> F
    F --> G["Injected MeterRegistry"]
    G --> H["Counter / Gauge / Timer / Summary"]
    H --> I["Member registries"]
    I --> J["Backend or monitoring endpoint"]
~~~

For example, when the Prometheus registry dependency is present, Spring Boot can create a PrometheusMeterRegistry. When the OTLP registry is also added, the application can have both PrometheusMeterRegistry and OtlpMeterRegistry participating in CompositeMeterRegistry.

Business code does not need to know how many backends each recording will be sent to:

~~~java
@Component
public class CheckoutMetrics {

    private final Counter completed;

    public CheckoutMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .tag("channel", "web")
                .register(registry);
    }

    public void checkoutCompleted() {
        completed.increment();
    }
}
~~~

The component injects the MeterRegistry abstraction. Spring Boot provides the appropriate composite registry in the context, keeping instrumentation decoupled from any specific monitoring system.

## 2. Role of Each Component

Auto-configuration has multiple layers. Understanding each responsibility helps diagnose errors and avoid creating duplicate registries.

| Component | Role |
| --- | --- |
| Spring Boot Actuator | Provides dependency management and auto-configuration for metrics |
| Micrometer core | Provides MeterRegistry, Counter, Gauge, Timer, DistributionSummary APIs, and meter concepts |
| Registry implementation | Converts meters to the backend's format or protocol |
| CompositeMeterRegistry | Distributes recordings to member registries |
| MeterRegistryCustomizer | Configures a registry before meters are registered |
| MeterFilter | Accepts, denies, maps, or configures meters upon registration |
| Exporter or endpoint | Sends metrics to a backend or exposes them for backend scraping |

Micrometer core does not decide on its own to send data to Prometheus, OTLP, Datadog, or Graphite. The registry implementation handles that integration.

Spring Boot Actuator is also not a metrics backend. It provides configuration and endpoint management; the registry implementation determines how metrics are exported.

## 3. Classpath Dependencies Determine Which Registries Are Detected

For a Spring Boot application using Gradle, the foundational dependency is typically:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
~~~

The Actuator starter brings Micrometer and the appropriate metrics management components into the application. To export to a specific system, add the corresponding registry implementation.

Example with Prometheus:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Example with OTLP:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
~~~

If the application uses multiple backends, multiple registry implementations can be added:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
~~~

Spring Boot detects supported registries on the runtime classpath and adds them to the composite according to auto-configuration conditions.

### Why Can `runtimeOnly` Be Used?

When the source code only injects the generic `MeterRegistry` type and does not import a concrete registry class, the implementation only needs to be present at runtime. Therefore, `runtimeOnly` is usually suitable for Prometheus or OTLP registries.

If the source code directly instantiates `PrometheusMeterRegistry`, calls registry-specific APIs, or declares a bean with a concrete type, the dependency must be on the compile classpath, such as using `implementation`.

### Let Spring Boot Manage Versions

Use Spring Boot dependency management or BOM to select compatible Micrometer versions:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Do not independently upgrade `micrometer-core` or a registry artifact to a version incompatible with the Spring Boot version in use. A registry may depend on specific Micrometer core APIs and client libraries; version mismatches can cause class linkage errors or alter export behavior.

## 4. How Does CompositeMeterRegistry Distribute Data?

CompositeMeterRegistry is an aggregate MeterRegistry. When a component registers a meter through the composite, the meter can be represented and distributed to member registries.

Suppose the application has:

- A Prometheus registry for Prometheus scraping.
- An OTLP registry to send metrics to an OpenTelemetry Collector.

Both registries can receive the same recordings:

~~~mermaid
flowchart TD
    A["CheckoutMetrics"] --> B["CompositeMeterRegistry"]
    B --> C["PrometheusMeterRegistry"]
    B --> D["OtlpMeterRegistry"]
    C --> E["Prometheus scrape endpoint"]
    D --> F["OTLP Collector"]
~~~

This saves business components from having to call each registry separately:

~~~java
public final class CheckoutMetrics {

    private final Counter completed;

    public CheckoutMetrics(MeterRegistry registry) {
        this.completed = registry.counter(
                "checkout.completed",
                "channel", "web"
        );
    }

    public void complete() {
        completed.increment();
    }
}
~~~

When the composite has multiple member registries, each increment is distributed to members via the composite's mechanism. Pull-based registries like Prometheus serve data through a scrape endpoint; push-based registries like OTLP or Datadog export periodically or through their own mechanism.

### Multiple Registries Do Not Mean Multiple Instrumentations

Register a meter only once via the injected MeterRegistry and let the composite distribute it. If a component manually creates multiple registries and registers the same event in each, it can cause duplicate recordings or unnecessary overhead.

Also note that adding another registry dependency increases the number of metrics destinations. This can increase network traffic, ingestion cost, and data copies. Only add registries that the system actually uses.

## 5. SimpleMeterRegistry Is an In-Memory Fallback

When no other backend registry is configured, Spring Boot can use SimpleMeterRegistry as an in-memory fallback backend. This is useful in development and testing because metrics are stored in the process memory.

The simple registry does not automatically send metrics to Prometheus, OTLP, or external monitoring services. Data disappears when the process terminates. When another backend registry is configured, the Simple fallback disables itself by default.

You can explicitly disable the fallback:

~~~properties
management.simple.metrics.export.enabled=false
~~~

Do not confuse SimpleMeterRegistry with a production exporter. If the application starts successfully and meters keep incrementing but the backend receives no data, check whether the actual registry is Simple in-memory.

## 6. Controlling Registries with Application Properties

Registries typically have their own properties in the form:

`management.<registry>.metrics.export.*`

For example, with Prometheus, you can control the exporter state:

~~~properties
management.prometheus.metrics.export.enabled=true
~~~

With OTLP:

~~~properties
management.otlp.metrics.export.enabled=true
management.otlp.metrics.export.url=http://otel-collector:4318/v1/metrics
management.otlp.metrics.export.step=30s
~~~

With Datadog, credentials and endpoint details must be provided per the corresponding configuration:

~~~properties
management.datadog.metrics.export.enabled=true
management.datadog.metrics.export.api-key=YOUR_API_KEY
~~~

Do not put real API keys in configuration files committed to source control. Use environment variables, a secret manager, or your platform's secret management mechanism.

Since Spring Boot 3, the metrics export property schema moved from the legacy `management.metrics.export.<registry>` format to `management.<registry>.metrics.export`. For example, the old Prometheus property `management.metrics.export.prometheus.enabled` was replaced by `management.prometheus.metrics.export.enabled`. When upgrading an application, check the property metadata for the exact version and migrate old keys to the new namespace.

### Disabling a Specific Registry

If a registry implementation remains on the classpath but the current environment does not need to export to that backend, disable it via a property:

~~~properties
management.datadog.metrics.export.enabled=false
~~~

The dependency can still be resolved, but auto-configuration will not activate the corresponding exporter per the property.

### Disabling All Registries by Default

You can disable registries by default:

~~~properties
management.defaults.metrics.export.enabled=false
~~~

Then explicitly enable only the required registry with its specific property:

~~~properties
management.defaults.metrics.export.enabled=false
management.prometheus.metrics.export.enabled=true
~~~

This gives an environment a clear policy on which backends are allowed to export metrics. Check the specific registry's properties if the implementation has its own enablement rules.

### Disabling the Global Static Registry

Spring Boot normally adds auto-configured registries to Micrometer's global static composite registry. You can disable this behavior:

~~~properties
management.metrics.use-global-registry=false
~~~

When the global registry is disabled, components can still inject the Spring-managed MeterRegistry. This property only controls linking to the global static registry; it does not disable all metrics.

Disabling the global registry is often useful in tests to prevent data from previous contexts or tests from affecting subsequent tests.

## 7. Global Configuration with MeterRegistryCustomizer

MeterRegistryCustomizer allows applying configuration to a registry before meters are registered. A common use case is adding common tags to all meters.

Example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
                "region", "ap-southeast-1",
                "application", "checkout-api"
        );
    }
}
~~~

In Spring Boot 3.x, the `MeterRegistryCustomizer` import is typically in the `org.springframework.boot.actuate.autoconfigure.metrics` package. From Spring Boot 4 onward, the package is reorganized under `org.springframework.boot.micrometer.metrics.autoconfigure`. Use the package matching your dependency version.

A customizer typed with the generic `MeterRegistry` applies to compatible registries. You can configure only a single implementation by using a concrete type:

~~~java
@Bean
MeterRegistryCustomizer<PrometheusMeterRegistry> prometheusNaming() {
    return registry -> registry.config()
            .commonTags("exporter", "prometheus");
}
~~~

The example above requires the Prometheus registry to be on the compile classpath. If you do not want source code to depend directly on the implementation, keep the generic `MeterRegistry` type.

### Common Tags Must Have Low Cardinality

Common tags are attached to every meter. Therefore, each common tag can multiply the number of series combinations across the entire registry. Use only stable values such as standardized region, environment, or service group.

Do not use request ID, user ID, session ID, or raw URLs as common tags. If a tag is not useful for querying, do not add it merely to increase metadata.

## 8. MeterFilter Adds Per-Meter Policies

MeterRegistryCustomizer configures the registry in general. MeterFilter allows applying policies when each meter is registered.

Example denying debug meters and limiting the number of routes:

~~~java
@Bean
MeterFilter denyDebugMetrics() {
    return MeterFilter.denyNameStartsWith("internal.debug");
}

@Bean
MeterFilter limitHttpRoutes() {
    return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
    );
}
~~~

The two mechanisms serve different roles:

| Mechanism | Scope | Responsibility |
| --- | --- | --- |
| MeterRegistryCustomizer | Registry | Common tags, naming convention, and registry configuration |
| MeterFilter | Each meter at registration | Accept, deny, map, and configure meters |
| Registry-specific properties | Registry implementation | Endpoint, credentials, step, batch size, and enablement |

Filters must be registered before the meters to be controlled are created. They do not retroactively modify already existing meters.

## 9. Manually Creating a Registry for Deep Customization

In most Spring Boot applications, you should use the registry provided by auto-configuration. However, there are cases requiring a custom constructor, custom name mapper, or specific client configuration.

In such cases, you can declare a registry bean manually and supply the configuration dependencies the implementation requires. For example, Graphite lets you provide `GraphiteConfig`, `Clock`, and `HierarchicalNameMapper` to control how `Meter.Id` maps to a hierarchical name. Use constructors and APIs matching the exact Micrometer version in your project.

When declaring a registry bean manually, check the auto-configuration conditions of that registry and avoid unintentionally creating two registries of the same type. A custom registry bean may cause the corresponding auto-configuration to back off due to a missing-bean condition. Verify the actual context rather than assuming both the manual and auto-configured registries are active together.

Do not create a new registry per service or per request. A registry has an application-scoped lifecycle and should be managed as a shared bean.

## 10. Verifying Auto-configuration in the Spring Context

You can write a test that boots the Spring context to verify that MeterRegistry is created and meters work.

Example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MeterRegistryAutoConfigurationTest {

    @Autowired
    MeterRegistry registry;

    @Test
    void registersAndUpdatesCounter() {
        Counter counter = registry.counter(
                "test.checkout.completed",
                "channel", "web"
        );

        counter.increment();

        assertThat(registry.find("test.checkout.completed")
                .tag("channel", "web")
                .counter()
                .count())
                .isEqualTo(1.0);
    }
}
~~~

This test verifies that the Spring context provides a MeterRegistry and the registry can store recordings. It does not prove that the backend receives data over the network.

If you need to verify a specific implementation, you can inject that registry in the test:

~~~java
@Autowired
PrometheusMeterRegistry prometheusRegistry;
~~~

Then register a meter into the registry and inspect the scrape content:

~~~java
String exposition = prometheusRegistry.scrape();

assertThat(exposition)
        .contains("test_checkout_completed");
~~~

The exported name depends on NamingConvention and the Prometheus client version. Check the actual metric name in your project.

### Checking Dependencies and Auto-configuration Conditions

If a registry does not appear, check:

1. Is the registry artifact on the runtime classpath?
2. Is the dependency version compatible with Spring Boot and Micrometer?
3. Is the `management.<registry>.metrics.export.enabled` property disabled?
4. Is a custom registry bean causing the corresponding auto-configuration to back off?
5. Is there configuration excluding the auto-configuration?
6. Does the registry require mandatory credentials or an endpoint?
7. Does CompositeMeterRegistry contain the expected member registries?

You can start the application with the `--debug` option to view the condition evaluation report. The report helps identify which auto-configurations were applied or skipped and which conditions were not met.

In development environments, the Actuator Conditions endpoint can also assist in checking auto-configuration conditions. Do not expose this diagnostic endpoint publicly in production without appropriate security policies.

## 11. Distinguishing Registry Auto-configuration from Auto-instrumentation

Having Spring Boot create a MeterRegistry does not mean every library in the application is automatically instrumented.

There are two separate activities:

- Registry auto-configuration creates the destination for receiving and exporting metrics.
- Instrumentation auto-configuration registers meters for Spring Boot-supported components when the corresponding dependencies and beans are present.

For example, Spring Boot can automatically register JVM metrics, system metrics, HTTP server metrics, DataSource metrics, cache metrics, or executor metrics when conditions match.

| Component | Example meters | Common condition |
| --- | --- | --- |
| JVM | `jvm.memory.used`, `jvm.gc.pause` | JVM binder is auto-configured |
| Process and system | `process.cpu.usage`, `system.cpu.usage` | Supported by OS and binder |
| Spring MVC / WebFlux | `http.server.requests` | Corresponding web stack on classpath |
| DataSource | `jdbc.connections.*` | Managed DataSource bean |
| Cache | `cache.*` | CacheManager and caches configured |
| Task executor | `executor.*` | Suitable ThreadPoolTaskExecutor or scheduler |

Simply adding the Prometheus registry dependency lets Spring Boot export existing meters, but it does not automatically create instrumentation for an unsupported library. For custom or unsupported libraries, use an appropriate Micrometer binder or instrumentation.

## 12. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Adding only micrometer-core and expecting metrics to export to a backend | No concrete exporter | Add the appropriate registry implementation |
| Adding a registry dependency while the export property is disabled | Registry is not activated as intended | Check the registry-specific enabled property |
| Having multiple registry dependencies but thinking only one is active | Metrics may be sent to multiple backends | Inspect composite members |
| Using SimpleMeterRegistry as a production backend | Data stays only in process memory | Configure a production exporter |
| Manually creating registries in each component | Data fragmentation and increased resource usage | Inject the shared MeterRegistry |
| Importing a registry class while declaring the dependency as runtimeOnly | Compiler cannot find the class | Use implementation if source code references it directly |
| Mixing Micrometer and registry versions | Runtime errors or incompatible APIs | Use Spring Boot dependency management |
| Configuring common tags after meters are already created | Existing meters lack expected new tags | Use MeterRegistryCustomizer before meters are registered |
| Confusing MeterRegistryCustomizer with MeterFilter | Placing policy at the wrong layer | Use customizer for the registry, filter for meters |
| Assuming registry auto-config means the backend received data | Overlooking endpoint, credential, or network errors | Verify exporter and backend independently |

## 13. Deployment Checklist

Before bringing auto-configuration to a real environment, confirm:

1. Does the application have compatible Spring Boot Actuator and Micrometer?
2. Is the needed registry implementation on the runtime classpath?
3. Is the registry version managed by Spring Boot dependency management?
4. Does CompositeMeterRegistry contain exactly the required registries?
5. Are unwanted registries disabled?
6. Is Simple fallback being used unintentionally?
7. Are endpoint, credentials, network, and export step configured?
8. Are common tags and MeterFilter applied before meters are registered?
9. Do components inject the shared MeterRegistry?
10. Have context tests and exporter checks confirmed data follows the intended path?

## Conclusion

Spring Boot Actuator auto-configures CompositeMeterRegistry and adds supported registry implementations that the application places on the runtime classpath. Business components only need to inject MeterRegistry to record Counter, Gauge, Timer, or DistributionSummary; the composite distributes measurements to member registries.

Choose dependencies based on the required backend, manage versions via Spring Boot dependency management, and control exporters with appropriate properties. Use MeterRegistryCustomizer for shared configuration, MeterFilter for per-meter policies, and test the context to confirm auto-configuration actually works. Successfully creating a registry is the first step; continue checking endpoints, credentials, and backend data to verify metrics are exported properly.

## References

- [Spring Boot: Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — auto-configuring CompositeMeterRegistry, registries on the classpath, Simple fallback, MeterRegistryCustomizer, and registry properties.
- [Spring Boot: Actuator Auto-configuration](https://docs.spring.io/spring-boot/reference/using/auto-configuration.html) — conditions and how to diagnose auto-configuration.
- [Micrometer: Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html) — MeterRegistry, CompositeMeterRegistry, and how to use registries.
- [Spring Boot: MeterRegistryCustomizer API](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/micrometer/metrics/autoconfigure/MeterRegistryCustomizer.html) — API for customizing registries in current Spring Boot.
