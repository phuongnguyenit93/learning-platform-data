# Injecting the Registry into Application Components to Manage Ownership

`MeterRegistry` is the central place to register, look up, and export an application's meters. In Java applications with dependency injection, the registry should be created and managed at the application level, then injected into components that need to record measurements. This organization allows components to share one registry, keeps meter lifecycles stable, and lets Spring manage the configuration and lifecycle of the registry.

When designing Micrometer instrumentation, distinguish two responsibilities: the registry manages the set of registered meters; the application component owns references to the meters it uses and decides when to update measurements. A component should neither create its own registry on every call nor close the shared registry when finishing a business operation.

## 1. Role and Ownership Scope of MeterRegistry

`MeterRegistry` is Micrometer's primary abstraction. Meter types such as `Counter`, `Gauge`, `Timer`, and `DistributionSummary` are registered into a registry. The registry provides a unified API for application code, while concrete implementations handle storing or exporting data according to the backend.

An application typically has one primary registry managed in the application context. Spring Boot can auto-configure an appropriate registry based on present dependencies—for example, a Prometheus registry when the corresponding dependency is included. Business code only needs to depend on the `MeterRegistry` type, avoiding any knowledge of which backend data will be exported to.

Responsibility boundaries can be understood as follows:

| Component | Responsibility |
| --- | --- |
| Spring application context | Create, configure, share, and manage the lifecycle of the registry bean. |
| `MeterRegistry` | Register and manage meters within the registry's scope; supply data to the backend. |
| Instrumentation component | Declare needed meters, retain references to meters, and update them when events occur. |
| Business component | Invoke business or instrumentation APIs at the exact point to measure. |
| Monitoring backend | Collect, store, query, and display exported data. |

The registry is an application-wide shared resource. One component can register a meter into the registry and another component can look up the meter with the same identity in that registry. Identity is determined by name and tag set; therefore, multiple places recording the same quantity must agree on the name, tag keys, and tag values.

## 2. Injecting MeterRegistry via Constructor Injection

In Spring, the clearest approach is receiving `MeterRegistry` through the constructor. The following example creates a dedicated component for managing order metrics:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter ordersCreated;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("shop.orders.created")
                .description("Number of successfully created orders")
                .tag("result", "success")
                .register(registry);
    }

    public void recordCreated() {
        ordersCreated.increment();
    }
}
```

Spring creates `OrderMetrics` and passes the configured `MeterRegistry` bean into the constructor. The component registers the counter once during initialization, stores the reference in a `final` field, and simply increments the counter when called.

Constructor injection offers several benefits:

- The dependency is explicit in the constructor signature.
- The component cannot be validly constructed without a registry.
- Fields can be `final`, ensuring the reference cannot be altered after initialization.
- Unit tests can pass a `SimpleMeterRegistry` directly without starting the full Spring context.
- The component does not need to look up beans via `ApplicationContext` or use a global registry variable.

With a single constructor, Spring supports automatic injection without placing `@Autowired` on the constructor.

## 3. Separating Instrumentation from Business Logic

Not every class needs to know about Micrometer. You can group measurement operations into a small component such as `OrderMetrics` and inject that component into the business service.

```java
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final OrderRepository repository;
    private final OrderMetrics metrics;

    public OrderService(OrderRepository repository, OrderMetrics metrics) {
        this.repository = repository;
        this.metrics = metrics;
    }

    public Order create(CreateOrderCommand command) {
        Order order = repository.save(Order.from(command));
        metrics.recordCreated();
        return order;
    }
}
```

In this example, the service only calls a method with business meaning. `OrderMetrics` handles the details of metric name, meter type, and tags. This separation lets you change measurement details without cluttering order-creation logic.

The metric call site must match the described semantics. If `shop.orders.created` means the number of orders saved successfully, increment the counter after the save operation succeeds. If you want to count order creation attempts, use a separate metric with a name and description reflecting that meaning.

You do not need to create a metrics class for every single business class. Group metrics by related responsibility or business domain. An instrumentation component should be readable, have clear meter names, and expose just enough methods so callers do not need to know registry details.

## 4. Registering Meters Once, Updating Many Times

Normally, a meter should be registered in a constructor or bean initialization step, then kept for reuse. Do not create a registry and re-register all meters on every request.

Example with a timer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;

@Component
public class PaymentMetrics {
    private final Timer paymentTimer;

    public PaymentMetrics(MeterRegistry registry) {
        this.paymentTimer = Timer.builder("shop.payment.processing")
                .description("Time spent processing a payment")
                .register(registry);
    }

    public <T> T recordProcessing(java.util.function.Supplier<T> operation) {
        return paymentTimer.record(operation);
    }

    public void recordExternalDuration(long duration, TimeUnit unit) {
        paymentTimer.record(duration, unit);
    }
}
```

`Timer` is created once and reused across many executions. The `record(Supplier)` API measures the operation's execution time and records it even if the operation ends with an exception. If the duration was measured elsewhere, `record(duration, unit)` allows recording the duration with an explicit unit.

For tags with a finite set of values, you can register the corresponding meters for each valid combination and keep references to them. If using lookup/registration APIs by name and tags at call time, Micrometer still looks up the meter by identity in the registry; however, you must ensure the tag set cannot grow unboundedly. Avoid attaching request IDs, user IDs, or free-form data to tags.

## 5. Ownership and Lifecycle of a Gauge

A Gauge typically reads current state from another object. The component registering the gauge must keep the state object alive long enough—typically as a bean field living for the application's lifecycle.

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;

@Component
public class QueueMetrics {
    private final AtomicInteger queueDepth = new AtomicInteger();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder("shop.queue.depth", queueDepth, AtomicInteger::get)
                .description("Current number of items waiting in the queue")
                .register(registry);
    }

    public void updateQueueDepth(int depth) {
        queueDepth.set(depth);
    }
}
```

`QueueMetrics` holds a strong reference to `queueDepth`; the gauge reads the current value from that object when the registry collects metrics. If you only pass a temporary object to a gauge without keeping any other reference, the object may be reclaimed by the garbage collector and the gauge will no longer reflect the desired state.

Clearly identify who updates the state observed by the gauge. If a queue has an API returning its current size, you can use that API as the state source; if multiple threads update it, choose a concurrency-safe data structure. Do not create a new gauge per request.

## 6. Do Not Manually Create Registries Inside Business Components

A common mistake is a component creating its own `SimpleMeterRegistry` or backend registry:

```java
// Do not do this in a production application component.
public class OrderService {
    private final MeterRegistry registry = new SimpleMeterRegistry();
}
```

This registry does not automatically become the registry that Spring Boot exports. As a result, metrics may be recorded into a local registry but never appear on the monitoring endpoint that operations scrapes. If each component creates its own registry, the application also ends up with multiple isolated meter sets that are hard to configure and manage over their lifecycles.

Inject the registry managed by the application context instead:

```java
@Component
public class OrderMetrics {
    private final Counter ordersCreated;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = registry.counter("shop.orders.created");
    }
}
```

`SimpleMeterRegistry` remains very useful in unit tests or standalone examples. The difference is that in tests, the test owns the registry and closes it after use; in a Spring Boot application, the shared registry is managed at the context level.

## 7. Registry Lifecycle in Spring Boot

With Actuator and the corresponding registry dependency, Spring Boot can auto-configure `MeterRegistry` and integrate meters with endpoints or backends. Components only need to inject the abstraction.

Example Maven dependency configuration for an application exporting metrics via Prometheus:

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

Versions should be managed by Spring Boot dependency management. When the application starts, Spring creates the application context, configures a registry matching the classpath, and provides the bean for components to inject. When the context stops, bean lifecycles are managed by Spring.

Do not call `close()` on a registry injected into a business component. It is a shared resource; closing it from one service can disrupt other components and the metrics export pipeline. If the application manually creates a separate registry for an explicit purpose, register it as a bean or manage its lifecycle explicitly, including closing resources on shutdown.

### 7.1. Global Registry Configuration

Common tags such as application name or environment can be configured at the registry level instead of repeating them on every meter. With Spring Boot, you can use `MeterRegistryCustomizer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsCommonConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
                "application", "order-service",
                "environment", "production"
        );
    }
}
```

Common tags are applied at the registry level and become shared categorization dimensions in exported data. Keep values low-cardinality, stable, and appropriate for the registry's scope. Do not set request ID or user ID as a common tag.

The initialization order between customizers and meter registration should be managed by Spring Boot's auto-configuration mechanism. If you manually create a registry or register meters before customizers are applied, verify the actual configuration to ensure all meters receive the same common tag set.

## 8. When Is CompositeMeterRegistry Needed?

`CompositeMeterRegistry` allows a meter to be recorded through a composite registry and forwarded to one or more child registries. This is useful when a single application needs to export metrics to multiple backends or combine registries in an intentional configuration.

Standalone illustration:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.composite.CompositeMeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

CompositeMeterRegistry composite = new CompositeMeterRegistry();
SimpleMeterRegistry localRegistry = new SimpleMeterRegistry();

composite.add(localRegistry);

Counter counter = composite.counter("shop.orders.created");
counter.increment();
```

In a Spring Boot application, do not manually create an extra composite if auto-configuration already provides a suitable registry. Clearly define who creates the composite, who adds child registries, and who closes them. Unplanned multi-registry setups can lead to duplicate exports or hard-to-control lifecycles.

Business code should still accept `MeterRegistry` and does not need to depend on `CompositeMeterRegistry` unless the component specifically manages registry composition.

## 9. Testing Components with an Injected Registry

Because `OrderMetrics` accepts the registry via constructor, unit tests can create a lightweight registry and inject it directly:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderMetricsTest {
    @Test
    void recordsCreatedOrdersInInjectedRegistry() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new OrderMetrics(registry);

            metrics.recordCreated();
            metrics.recordCreated();

            assertThat(registry.get("shop.orders.created")
                    .counter().count()).isEqualTo(2.0);
        }
    }
}
```

The test verifies that the exact registry passed into the component receives the measurements. `try-with-resources` closes the registry when the test finishes, because the test creates and owns it.

In Spring integration tests, you can inject the registry within the test context and inspect meters after invoking services. When doing so, do not close Spring's shared registry yourself. Let the context manage its lifecycle and only assert on the meters created in that registry.

Recommended checks to include:

- The component initializes cleanly when the registry is injected.
- Meters are registered with the expected names, types, and tags.
- Calling instrumentation methods updates measurements as expected.
- Two components using the same registry and identity record into the same meter.
- Gauges can still read state because the component keeps the source object alive long enough.
- No unintended private registries are created along production paths.

## 10. Common Ownership and Lifecycle Mistakes

- **Creating a registry per request:** creating a new registry on every request fragments meters and prevents the main backend from collecting them.
- **Creating a registry inside each service:** components no longer share a meter set, and export configuration becomes inconsistent.
- **Closing an injected registry:** one component closing a shared resource can affect the entire application.
- **Using the static global registry:** hides dependencies, complicates testing, and easily leaks state across application contexts or tests.
- **Registering meters repeatedly in multiple places with different names/tags:** data gets split into multiple time series even though developers think they are measuring the same quantity.
- **Not retaining the target object for a gauge:** the gauge can lose its reference to the state being measured.
- **Putting backend logic into business services:** changing the registry ripples changes across multiple application layers.
- **Configuring multiple registries without clear ownership:** can cause duplicate exports, missing child registries, or premature closing.

## 11. MeterRegistry Design Checklist

- [ ] The application has a registry created and managed at the application context level.
- [ ] Components receive `MeterRegistry` via constructor injection.
- [ ] Meters are registered once during component initialization and reused.
- [ ] Components only update the meters they own; they do not close the shared registry.
- [ ] Business logic calls meaningful instrumentation APIs without needing to know the concrete backend.
- [ ] Gauges have state objects kept alive and updated safely.
- [ ] Tags have finite and normalized value sets.
- [ ] Separate registries or composites are created only when there is a clear purpose and managed lifecycle.
- [ ] Unit tests inject `SimpleMeterRegistry` and close the test-owned registry.
- [ ] Integration tests let Spring manage the registry in the context.

When `MeterRegistry` is injected at the right boundary, the application has one unified place to manage meters while each component is solely responsible for the measurements it produces. This structure makes instrumentation easy to test, makes backends easy to swap, and keeps the codebase maintainable throughout the application's lifecycle.
