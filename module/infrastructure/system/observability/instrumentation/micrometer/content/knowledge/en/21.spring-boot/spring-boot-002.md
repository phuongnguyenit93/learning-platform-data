# Injecting the Registry into Beans and Separating Configuration from Business Code

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Micrometer provides a unified API for Java applications to record `Counter`, `Gauge`, `Timer`, `DistributionSummary`, and other meters. When using Spring Boot Actuator, the application is typically auto-configured with a `MeterRegistry` based on the registry dependencies on the classpath. Beans that need to record metrics can receive the registry via dependency injection.

A good design separates three responsibilities: configuring the exporter and global policies in the application configuration layer; registering meters in instrumentation beans; and calling business-meaningful methods from services. This organization keeps business code readable, makes changing backends or common tags less disruptive to processing flows, and makes instrumentation easy to test.

## 1. How Does Spring Boot Create MeterRegistry?

When Spring Boot Actuator and a Micrometer registry dependency are present, Spring Boot auto-configuration creates and configures the corresponding registry. For example, the `micrometer-registry-prometheus` dependency provides `PrometheusMeterRegistry`; Spring Boot wires it into Actuator to expose the Prometheus endpoint when the endpoint is enabled and exposed.

With Gradle:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

With Maven, use the Actuator starter and the corresponding registry dependency, while letting Spring Boot dependency management manage compatible Micrometer versions:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Once the registry is auto-configured, Spring manages the bean lifecycle and can inject `MeterRegistry` into components. There is no need to manually instantiate `PrometheusMeterRegistry` in each service or controller.

## 2. Injecting MeterRegistry via Constructor

Constructor injection makes clear which registry a bean needs and ensures the dependency is checked when Spring creates the bean:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class OrderMetrics {
    private final Counter ordersCreated;
    private final Timer createDuration;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("orders.created")
            .description("Number of successfully created orders")
            .register(registry);
        this.createDuration = Timer.builder("orders.create.duration")
            .description("Time spent creating an order")
            .register(registry);
    }

    public void orderCreated() {
        ordersCreated.increment();
    }

    public <T> T recordCreate(Supplier<T> operation) {
        return createDuration.record(operation);
    }
}
```

Spring finds a bean matching `MeterRegistry` and passes it into the constructor. The `OrderMetrics` bean registers the meters once at initialization, keeps references to `Counter`, and then updates the counter via `orderCreated()`.

Constructor injection offers several benefits:

- Bean dependencies are explicitly visible in the constructor signature.
- Fields can be declared `final`, preventing registry changes after initialization.
- Unit tests can pass a `SimpleMeterRegistry` without starting Spring.
- There is no need to call `Metrics.globalRegistry` or access a global static registry.

If an application has multiple separate registries and a bean needs a specific registry, design explicitly which registry is injected, either through the Spring Boot-managed composite registry or an appropriate qualifier. For typical configurations, injecting `MeterRegistry` is sufficient.

## 3. Register Meters Once, Reuse Across Processing Calls

Do not create a builder and register a new meter on every request. Create meters when the instrumentation bean is initialized and hold references for reuse:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class CheckoutMetrics {
    private final Counter accepted;
    private final Counter rejected;
    private final Timer processingTime;

    public CheckoutMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("checkout.requests")
            .tag("result", "accepted")
            .register(registry);

        this.rejected = Counter.builder("checkout.requests")
            .tag("result", "rejected")
            .register(registry);

        this.processingTime = Timer.builder("checkout.processing.duration")
            .description("Time spent processing a checkout")
            .register(registry);
    }

    public void accepted() {
        accepted.increment();
    }

    public void rejected() {
        rejected.increment();
    }

    public <T> T recordProcessing(Supplier<T> operation) {
        return processingTime.record(operation);
    }
}
```

The two counters share the same name but have different `result` tags, so they are two distinct meters. Each meter is registered in the constructor; processing calls only invoke recording methods. The registry manages meters by identity and the exporter reads values from that registry.

Centralized meter registration also helps reviewers see which metrics exist, which names and tags are used, and whether the meter type matches the intended semantics.

## 4. Keeping Business Code Independent of MeterRegistry Details

Business services should describe events at a semantic level such as "order created" or "checkout rejected". Metric names, tag keys, histogram configurations, and export logic should not be scattered across multiple business branches.

```java
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {
    private final OrderRepository repository;
    private final OrderMetrics metrics;

    public OrderApplicationService(
            OrderRepository repository,
            OrderMetrics metrics) {
        this.repository = repository;
        this.metrics = metrics;
    }

    public Order create(CreateOrderCommand command) {
        return metrics.recordCreate(() -> {
            Order order = repository.save(Order.from(command));
            metrics.orderCreated();
            return order;
        });
    }
}
```

Here `OrderApplicationService` knows which events to record via `OrderMetrics`, without knowing how metrics are named, what tags are attached, or whether data is sent to Prometheus or another backend. Those details reside in the instrumentation bean and registry configuration.

If the application needs deeper decoupling, you can define a small interface such as `OrderTelemetry` in the application layer and provide a Micrometer implementation in the infrastructure layer. This is useful when the business module needs independent testing or multiple telemetry implementations. For smaller applications, a dedicated `OrderMetrics` component is often clear enough.

Note on transactions: the example above increments the counter after `repository.save()` returns. If the metric must mean "transaction committed", incrementing the counter needs to happen after commit, such as via transaction synchronization or an after-commit event. Counters do not participate in database transactions and do not roll back automatically when a transaction is aborted.

## 5. Using MeterBinder When Packaging a Group of Meters

`MeterBinder` is a Micrometer mechanism for packaging the registration of a group of meters. A bean implementing `MeterBinder` defines the `bindTo(MeterRegistry)` method; Spring Boot can automatically bind these beans to the managed registry.

For example, a binder tracking queue depth:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicInteger;

@Component
public class OrderQueueMetrics implements MeterBinder {
    private final AtomicInteger queueDepth = new AtomicInteger();

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("orders.queue.depth", queueDepth, AtomicInteger::get)
            .description("Number of orders waiting for processing")
            .register(registry);
    }

    public void taskEnqueued() {
        queueDepth.incrementAndGet();
    }

    public void taskDequeued() {
        queueDepth.updateAndGet(current -> Math.max(0, current - 1));
    }
}
```

`queueDepth` is a bean field, so it has a strong reference and lives as long as the bean. `bindTo` registers the gauge on the passed-in registry; queue processing code only updates the state. If the binder is bound to multiple registries, each registry has its own meter observing this same state object.

Use `MeterBinder` when you want to reuse a group of instrumentations, package meters for a component, or let Spring Boot manage binding to registries. For a few simple meters used within a single bean, direct constructor injection can be easier to read.

## 6. Using MeterRegistryCustomizer for Shared Configuration

`MeterRegistryCustomizer` allows customizing a registry before meters are registered, such as adding common tags to all meters. This is the right place for application-level configuration, rather than having business services add tags themselves.

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags(
            @Value("${spring.application.name:application}") String applicationName,
            @Value("${DEPLOYMENT_REGION:local}") String region) {
        return registry -> registry.config().commonTags(
            "application", applicationName,
            "region", region);
    }
}
```

The `application` and `region` tags are applied consistently to the registry's meters. Values must come from a finite, stable set; do not use user ID, request ID, or URLs containing actual IDs as common tags.

`MeterRegistryCustomizer` and `MeterBinder` have different responsibilities:

| Mechanism | Responsibility |
| --- | --- |
| `MeterRegistryCustomizer` | Customizes the registry, such as common tags or shared configuration |
| `MeterBinder` | Registers a specific group of meters into the registry |
| Instrumentation bean injecting `MeterRegistry` | Registers and updates meters tied to an application component |
| `MeterFilter` | Accepts, denies, renames, modifies tags, or configures statistics for matching meters |

Keeping each mechanism in its proper role prevents a configuration layer from having to know too much about business logic.

## 7. Placing Exporter Configuration in application.yml

Backend and exporter details should be managed via environment configuration rather than hard-coded in services. Example with Spring Boot and Prometheus:

```yaml
spring:
  application:
    name: order-service

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      environment: ${APP_ENV:local}
```

The application exposes the `/actuator/prometheus` endpoint when the Prometheus registry is on the classpath and the endpoint is enabled and exposed. The Prometheus server configures scrape targets on the server side; the application does not need to know Prometheus's address to serve scrapes.

For push registries like Datadog, configure the endpoint, API key, and step in environment configuration. Illustrative example for Spring Boot 3.x:

```yaml
management:
  datadog:
    metrics:
      export:
        api-key: ${DD_API_KEY}
        step: 30s
```

Configuration prefixes may vary by Spring Boot and registry version. Check your project version's configuration metadata before applying. Do not store API keys in source control; provide credentials via a secret manager or deployment platform environment variables.

## 8. Centralizing Distribution Configuration

Histogram and SLO configurations should also reside in the configuration layer rather than being repeated across services. You can use Spring Boot properties or `MeterFilter` depending on the scope required.

Example configuring histogram and SLO for HTTP requests via application properties:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,300ms,1s
```

Property names and support depend on the Spring Boot version. When complex rules by meter type, prefix, or tags are needed, declare a `MeterFilter` in `@Configuration`. Remember that Timer uses time units; DistributionSummary uses the unit recorded by the application. Do not apply a single SLO threshold to two meters with different units.

## 9. Avoiding Registry Management Patterns That Hurt Maintainability

Certain patterns spread telemetry dependencies or cause a registry to become detached from the exporter:

**Manually creating a registry in a service:**

```java
// Should not be used in a Spring-managed service.
SimpleMeterRegistry registry = new SimpleMeterRegistry();
```

This registry is independent of the registry configured by Spring Boot. Meters recorded in it may not appear in production endpoints.

**Using the static global registry:**

```java
// Avoid implicit dependency on the global registry.
Metrics.counter("orders.created").increment();
```

The static global registry hides dependencies from constructors and can cause discrepancies between test environments, applications, and multiple registries. Prefer injecting the registry or a metrics bean.

**Registering a meter on every call:**

```java
// Avoid creating and registering builders on every request.
Counter.builder("orders.created").register(registry).increment();
```

The registry can reuse a meter with the same name/tags, but the code still performs repeated lookups/registrations and blurs metric declaration boundaries. Hold meter references in long-lived beans.

**Putting unbounded data into tags:**

```java
// Avoid: each orderId can create a time series.
registry.counter("orders.created", "orderId", orderId).increment();
```

Tags need low cardinality. If you need to look up a specific order, use logs or traces.

## 10. Testing Instrumentation Beans Without Starting Spring

A bean receiving `MeterRegistry` via constructor can be tested with `SimpleMeterRegistry`:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderMetricsTest {
    @Test
    void incrementsCreatedCounter() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderMetrics metrics = new OrderMetrics(registry);

        metrics.orderCreated();

        assertEquals(
            1.0,
            registry.get("orders.created").counter().count());
    }
}
```

The test focuses on bean behavior without needing to create a Spring ApplicationContext. For business code, you can mock `OrderMetrics` to verify the service emits signals in the right success/failure branches without depending on Micrometer.

## 11. Integration Testing with Spring Boot

Unit tests do not verify auto-configuration, customizers, binders, or endpoint export. An integration test can start the Spring context and obtain the Boot-configured registry:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class MetricsContextTest {
    @Autowired
    MeterRegistry registry;

    @Autowired
    OrderMetrics orderMetrics;

    @Test
    void registersAndUpdatesOrderCounter() {
        orderMetrics.orderCreated();

        assertThat(registry.get("orders.created").counter().count())
            .isEqualTo(1.0);
    }
}
```

With Prometheus, you can additionally check the `/actuator/prometheus` endpoint to verify metrics are exported with the right names and labels. With push registries, use a test server or collector to verify outgoing requests, while also testing timeouts and authentication failures.

## 12. Bean and Registry Lifecycle

A Spring-managed registry typically lives for the lifetime of the `ApplicationContext`. Singleton metrics beans can register meters in their constructor or `bindTo()` and hold references to those meters for the application's lifetime.

Avoid registering meters from prototype or request-scoped beans if the meter is effectively an application-wide statistic. Creating many beans can lead to repeated registrations, unnecessarily retaining source objects, or creating unstable tags/meters. For Gauges, the source object must be kept alive by the bean or component owning the state; the registry does not necessarily hold a strong reference to the observed object.

When an application has multiple registries, understand which registries binders/customizers apply to. Do not hold a manually created registry in a static field and expect Spring Boot to export it automatically. Let Spring configuration determine the registry and inject the properly managed bean.

## 13. Common Mistakes

| Symptom | Causes to check |
| --- | --- |
| Unable to inject `MeterRegistry` | Missing Actuator/registry dependency or auto-configuration excluded |
| Meter appears in unit test but missing at endpoint | Test uses `SimpleMeterRegistry`; production uses a different registry or endpoint is not exposed |
| Common tag does not appear | `MeterRegistryCustomizer` not created, misconfigured, or meter registered in another registry |
| MeterBinder is not invoked | Binder bean not in ApplicationContext or auto-configuration not picking up the bean |
| Two series with the same meaning | Meter registered in multiple places with different names/tags, or binder and metrics bean overlap |
| Counter increments twice | Service and listener both record one event, or retries counted as new events |
| Gauge turns into NaN | Source object lost strong reference or value supplier returns no value |
| Cardinality grows rapidly | Tag contains IDs, raw URLs, or arbitrary input data |
| API key appears in logs/repository | Credentials hard-coded or sensitive config logged |

When diagnosing, check in order: registry dependency, auto-configuration, `MeterRegistry` bean, customizer/binder, meter ID and tags, and finally the export endpoint. Do not conclude the exporter is broken just because a unit test with `SimpleMeterRegistry` passed.

## 14. Guiding Principles

Inject `MeterRegistry` via constructor into long-lived instrumentation beans. Register meters once and retain references to record repeatedly. Let business services call meaningful methods like `orderCreated()` or `recordProcessing()` instead of knowing metric names, tags, and export protocols.

Use `MeterBinder` to package a reusable group of meters; use `MeterRegistryCustomizer` for shared configuration like common tags; use `MeterFilter` for filtering and meter configuration rules; place exporter endpoints, credentials, and step in environment configuration. Finally, test beans with `SimpleMeterRegistry` and integration-test endpoints/transport with the production registry. This separation keeps instrumentation consistent, makes changing backends easier, and keeps code maintainable as the application scales.
