# Composite Registry, Global Registry, and Risks of Registering Outside the Spring Lifecycle

Micrometer allows an application to send the same meter to multiple metrics systems. `CompositeMeterRegistry` accomplishes this by holding multiple child registries and forwarding registered meters into each registry. Alongside this, Micrometer provides `Metrics.globalRegistry`, a static composite registry so Java code can record metrics without holding a reference to a specific `MeterRegistry`.

In a Spring Boot application, registries are typically configured and managed along the ApplicationContext lifecycle. The safest and most testable approach is to inject `MeterRegistry` into beans and create meters within that bean lifecycle. Using the global registry or manually creating registries outside Spring can lose measurements during startup, bypass Spring configuration, leak state between tests, or leave registries unclosed.

This lesson explains how composite and global registries work, how Spring Boot wires them, and the principles to follow when registering meters.

## 1. Why Multiple Registries?

An application may need to export metrics to multiple destinations:

- Prometheus for scraping and time-series storage.
- JMX for JVM management tools to read MBeans.
- Another backend to send metrics to a centralized monitoring platform.
- SimpleMeterRegistry in tests to verify instrumentation in memory.

If business code depends directly on each registry type, switching backends spreads across many layers. Micrometer solves this via the shared `MeterRegistry` API. Business code registers a Counter, Gauge, or Timer once; the registry handles forwarding measurements to the corresponding backend.

When multiple registries exist, `CompositeMeterRegistry` acts as the coordinator:

```mermaid
flowchart TD
    A["Business code<br/>Counter, Gauge, Timer"]
    B["CompositeMeterRegistry"]
    C["PrometheusMeterRegistry"]
    D["JmxMeterRegistry"]
    E["Other registry"]
    F["Prometheus server"]
    G["JMX client"]

    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> G
```

Each child registry can apply its own export rules. A meter registered through the composite is forwarded to the child registries currently attached to that composite.

## 2. How Does CompositeMeterRegistry Work?

`CompositeMeterRegistry` is a `MeterRegistry` containing other registries. Child registries can be added or removed at runtime:

- `add(registry)`: attaches a child registry to the composite.
- `remove(registry)`: detaches a child registry from the composite.
- Meters registered through the composite are forwarded to the currently attached child registries.

The example below uses two `SimpleMeterRegistry` instances to illustrate the mechanism. In a real application, they can be replaced with Prometheus, JMX, or backend-appropriate registries:

```java
import io.micrometer.core.instrument.CompositeMeterRegistry;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class CompositeRegistryExample {

    public static void main(String[] args) {
        MeterRegistry first = new SimpleMeterRegistry();
        MeterRegistry second = new SimpleMeterRegistry();

        CompositeMeterRegistry composite = new CompositeMeterRegistry();
        composite.add(first);
        composite.add(second);

        Counter orders = composite.counter(
            "orders.created",
            "channel", "web"
        );

        orders.increment(3);

        System.out.println(
            first.get("orders.created")
                .tag("channel", "web")
                .counter()
                .count()
        );

        System.out.println(
            second.get("orders.created")
                .tag("channel", "web")
                .counter()
                .count()
        );

        composite.remove(second);
        orders.increment();

        System.out.println(
            first.get("orders.created")
                .tag("channel", "web")
                .counter()
                .count()
        );
    }
}
```

Both child registries receive the initial three increments. After removing the second registry, the subsequent increment is forwarded only to the first registry. Removing a registry does not delete already-exported data from the backend; it simply stops forwarding future updates to that registry.

In standalone examples, manage and close created registries according to the program's lifecycle. Do not create a new composite or child registry on every request.

## 3. Registering Meters Before Child Registries Exist

A composite can be created before child registries are ready. At that stage, meters can still be registered on the composite, though no backend receives the data yet.

Example:

```java
CompositeMeterRegistry composite = new CompositeMeterRegistry();

Counter jobs = composite.counter("jobs.completed");

// No child registry receives data at this moment.
jobs.increment();

SimpleMeterRegistry child = new SimpleMeterRegistry();
composite.add(child);

// Updates after child is attached are forwarded to child.
jobs.increment();
```

Increments made before a child registry exists are not stored as history to be replayed to the backend. Once a child registry is attached, existing meters in the composite are connected to that registry; only subsequent updates are recorded in the child registry.

This matters when using dynamically attached registries. If the application records metrics before the real registry is added, data from that period can be lost. Ensure required registries are ready before starting business flows to be measured, or explicitly accept the window without a backend.

## 4. Micrometer's Global Registry

Micrometer provides a static registry:

```java
Metrics.globalRegistry
```

This is a `CompositeMeterRegistry`. Specific registries can be added to the global registry, and Java code uses `Metrics` static methods to create or retrieve meters:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Metrics;

public class LegacyJobService {

    private static final Counter completed =
        Metrics.counter("jobs.completed", "type", "import");

    public void completeJob() {
        completed.increment();
    }
}
```

The benefit of the global registry is that code does not need to receive `MeterRegistry` via constructor. This can be convenient in legacy libraries, hard-to-change integration code, or components not created by a dependency injection container.

However, the global registry is shared static state across the JVM. It is not automatically bound to a specific ApplicationContext and can outlive beans or tests that created meters. Therefore, using the global registry requires explicitly managing when child registries are added, removed, and state-isolated.

## 5. Attaching a Registry to the Global Registry

Registries can be added and removed using the static API:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Metrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

MeterRegistry registry = new SimpleMeterRegistry();

Metrics.addRegistry(registry);

try {
    Metrics.counter("jobs.completed").increment();
} finally {
    Metrics.removeRegistry(registry);
    registry.close();
}
```

This example illustrates the lifecycle of a manually attached registry. In a Spring Boot application, do not manually add a Boot-managed registry to the global registry if Boot already does so automatically. Manually attaching a Boot-managed registry or adding another registry exporting to the same backend can make configuration confusing and create duplicate data in the receiving system.

When managing a registry manually, there must be a matching detachment point. If an application starts and stops multiple times in the same JVM, forgetting to remove an old registry can leave the global registry holding references to the old registry or components from an old ApplicationContext.

## 6. Spring Boot Connects MeterRegistry to the Global Registry

Spring Boot auto-configures registries present on the runtime classpath and exposes `MeterRegistry` for injection into beans. Under default configuration, registries managed by Spring Boot are typically bound to `Metrics.globalRegistry`. The following property controls that behavior:

```yaml
management:
  metrics:
    use-global-registry: true
```

When enabled, code using `Metrics.counter(...)` can send measurements through the global registry to the registry attached by Boot. When set to `false`, Boot's auto-configured registry is not bound to the global registry; beans injecting `MeterRegistry` can still record metrics normally.

```yaml
management:
  metrics:
    use-global-registry: false
```

Choose `false` when you want to avoid using the static global registry and require components to receive the registry via dependency injection. This is usually the right choice for new applications needing clear boundaries, easy testing, and multiple ApplicationContexts within the same JVM.

Do not rely on both the static API and an injected registry simultaneously without intent. If the global registry is not attached to Boot's registry, static calls may not appear in the backend even though meters created through beans still work.

## 7. Preferred Approach: Injecting MeterRegistry into Spring Beans

In a Spring Boot application, let Spring manage the registry and inject it into components needing instrumentation:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.stereotype.Component;

@Component
public class JobMetrics {

    private final Counter completed;

    public JobMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("jobs.completed")
            .description("Number of completed jobs")
            .tag("type", "import")
            .register(registry);
    }

    public void jobCompleted() {
        completed.increment();
    }
}
```

Spring creates the bean after the registry is ready for injection. The meter is registered in the constructor and stored in a field, and business methods simply update the existing meter.

This approach offers several advantages:

- The registry dependency is explicitly declared via the constructor.
- Tests can substitute the registry with `SimpleMeterRegistry`.
- Registries, filters, common tags, and customizers configured by Spring Boot apply consistently.
- Bean and registry lifecycles reside in the same ApplicationContext.
- No shared static state across tests or contexts is needed.

Do not call `new SimpleMeterRegistry()` inside a service to record production metrics. Doing so creates a private registry not exported by Spring Boot, unless the application explicitly wires that registry into a composite or another backend.

## 8. Using MeterBinder for Bean-Attached Instrumentation

When a component wants to publish a group of meters, it can implement `MeterBinder`. Spring Boot detects `MeterBinder` beans and binds them to the configured registry.

Example:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.stereotype.Component;

@Component
public class QueueMetrics implements MeterBinder {

    private final AtomicInteger queueDepth = new AtomicInteger();

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder(
                "worker.queue.depth",
                queueDepth,
                AtomicInteger::get
            )
            .description("Current number of jobs waiting")
            .register(registry);
    }

    public void jobEnqueued() {
        queueDepth.incrementAndGet();
    }

    public void jobDequeued() {
        queueDepth.updateAndGet(value -> Math.max(0, value - 1));
    }
}
```

`MeterBinder` separates meter registration from business logic. The `queueDepth` object is held as a field so the Gauge can read its value throughout the bean's lifecycle.

This is especially useful when instrumentation needs to bind to the Spring-managed registry. Do not instantiate a new registry inside `bindTo()`; use the `registry` parameter passed in by Spring.

## 9. Risks of Registering Meters Outside the Spring Lifecycle

Registering meters outside the Spring lifecycle typically occurs when:

- Creating meters in a static field or static initializer.
- Using `Metrics.counter(...)` in a library or utility class that does not receive a registry.
- Manually creating a `MeterRegistry` with `new` inside a service.
- Creating a registry or meter in a callback executing before ApplicationContext finishes initializing.
- Holding a reference to an old ApplicationContext's registry after the context has closed.

These situations can cause several problems.

### Registering Too Early

A static initializer may run when the class is loaded, before Spring Boot creates and attaches the real registry to the global registry. The meter is still created on the static composite, but increments occurring before the child registry is ready may not reach the backend.

### Bypassing Spring Configuration

A manually created registry may not receive `MeterRegistryCustomizer`, common tags, `MeterFilter`, automatic binders, histogram configurations, or Spring Boot export endpoints. Code still records metrics, yet data does not appear in the backend monitored by operations.

### State Leakage Across ApplicationContexts

The global registry lives at the classloader/JVM level, whereas beans live per ApplicationContext. If a context closes while a registry remains attached to the global registry, static state can retain a reference to the old registry. This commonly happens in context tests, plugin applications, or environments with multiple context initializations.

### Test Data Cross-Contamination

One test incrementing a static Counter can cause another test to read the accumulated value from the previous run. Tests relying on execution order or global state become hard to parallelize and difficult to reproduce failures on.

### Unclosed Registries

Push registries or registries holding background resources must be closed according to their lifecycle. Manually creating a registry without closing it can leave behind schedulers, threads, or connection resources. For Spring-managed registries, Spring Boot manages the lifecycle; for manually created registries, the application bears responsibility.

## 10. Static Initialization and Registry Readiness Timing

The example below is concise syntactically, but relies on the global registry:

```java
public class PaymentMetrics {

    private static final Counter payments =
        Metrics.counter("payments.completed");

    public static void paymentCompleted() {
        payments.increment();
    }
}
```

If the class is loaded before a child registry is added to the global registry, increments occurring in that window may not be recorded in the backend. Additionally, the static Counter persists for the classloader's lifetime, making state prone to leaking between tests or ApplicationContexts.

A clearer pattern in Spring:

```java
@Component
public class PaymentMetrics {

    private final Counter payments;

    public PaymentMetrics(MeterRegistry registry) {
        this.payments = registry.counter("payments.completed");
    }

    public void paymentCompleted() {
        payments.increment();
    }
}
```

The meter is created when Spring initializes the bean and attaches it to the context-provided registry. There is no need to assume when a static registry is initialized or when a backend is added.

## 11. Composite Registry in Spring Boot: Let Auto-configuration Manage It

When multiple registry implementations are on the classpath, Spring Boot can configure registries and the composite via auto-configuration. In typical cases, simply add the needed registry dependencies and inject `MeterRegistry` into beans.

Example dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-jmx</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

When both Prometheus and JMX registries are configured, the application can export meters to both destinations. Business code still receives only a single Spring-provided `MeterRegistry`.

Before manually declaring a `CompositeMeterRegistry` bean, determine which registries Boot already created. Adding a custom composite without understanding auto-configuration can create two registry branches or cause meters to be registered into a registry not managed by endpoints.

Only configure a composite manually when a special coordination policy is required. When doing so, clearly establish which child registries are added, who owns each registry's lifecycle, and how customizers/filters are applied.

## 12. Verifying Registry Configuration in the Application

You can inject the registry into an inspection component or use tests to verify meters are registered:

```java
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsVerificationConfiguration {

    @Bean
    ApplicationRunner verifyMetrics(MeterRegistry registry) {
        return args -> {
            registry.getMeters().forEach(meter ->
                System.out.println(
                    meter.getId().getName() + " " + meter.getId().getTags()
                )
            );
        };
    }
}
```

This is an inspection example for development environments. Do not iterate over and print the entire registry on every production request because the number of meters can be large.

Additional checks include:

- Whether the injected registry is a composite.
- Whether the required child registries are attached.
- Whether meters have the expected names and tags.
- Whether common tags and filters are applied.
- Whether the actual endpoint or backend receives metrics.

Do not merely check that a `MeterRegistry` bean exists. What matters is that required meters are registered and target registries receive measurements.

## 13. Testing: Prefer Isolated Registries Over Global State

In unit tests, create a fresh registry and inject it directly into the class under test:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class JobMetricsTest {

    @Test
    void incrementsCompletedCounter() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        JobMetrics metrics = new JobMetrics(registry);

        metrics.jobCompleted();
        metrics.jobCompleted();

        assertThat(
            registry.get("jobs.completed")
                .tag("type", "import")
                .counter()
                .count()
        ).isEqualTo(2.0);

        registry.close();
    }
}
```

Each test has its own registry and does not share counts with other tests. When testing a Spring context, inject the registry from the context and check meters after beans are initialized.

If forced to test legacy code using `Metrics.globalRegistry`, carefully manage adding/removing registries and static meter state. Do not let tests depend on execution order or share a global counter accumulating across multiple tests. Refactor to constructor injection whenever possible for independent testing.

## 14. Managing Lifecycle When Creating Registries Manually

In standalone Java applications not using Spring, you can create registries and composites manually. In that case, the application is responsible for closing registries upon shutdown.

Example managing a child registry and composite:

```java
import io.micrometer.core.instrument.CompositeMeterRegistry;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class StandaloneMetrics implements AutoCloseable {

    private final MeterRegistry child = new SimpleMeterRegistry();
    private final CompositeMeterRegistry composite =
        new CompositeMeterRegistry();

    public StandaloneMetrics() {
        composite.add(child);
    }

    public MeterRegistry registry() {
        return composite;
    }

    @Override
    public void close() {
        composite.close();
        child.close();
    }
}
```

In real applications, follow the registry's resource ownership contract and avoid closing the same registry multiple times if the composite or container already handles it. The example above emphasizes that whoever creates a registry must have a plan to close it.

With Spring Boot, prefer letting auto-configuration create and close registries along with the ApplicationContext. Do not retain a static reference to a context registry and continue using it after the context has closed.

## 15. Registry Selection and Lifecycle Checklist

- [ ] Determine whether the application needs to export metrics to one or multiple backends.
- [ ] Use `CompositeMeterRegistry` when distributing the same meter to multiple registries.
- [ ] In Spring Boot, prefer auto-configuration instead of creating a competing composite manually.
- [ ] Inject `MeterRegistry` via bean constructors.
- [ ] Use `MeterBinder` for instrumentation groups tied to the Spring lifecycle.
- [ ] Use `Metrics.globalRegistry` only when there is a clear compatibility reason.
- [ ] Check `management.metrics.use-global-registry` if using the static `Metrics` API.
- [ ] Do not create meters or registries in static initializers without controlling when backends become ready.
- [ ] Do not manually add a registry to the global registry if Boot already binds it automatically.
- [ ] Ensure manually created registries are detached and closed on time.
- [ ] Use an isolated `SimpleMeterRegistry` per unit test.
- [ ] Verify actual meters in the registry and backend, not just that a bean exists.

`CompositeMeterRegistry` enables Micrometer to export the same meter to multiple systems, while `Metrics.globalRegistry` provides a JVM-wide shared static access point. In Spring Boot, the most reliable approach is letting the framework manage the registry and injecting it into beans or `MeterBinder`. Use the global registry only when integrating with code not managed by Spring, while controlling registry attachment timing, static state, and resource teardown. Doing so prevents losing metrics at startup, avoids cross-test leakage, and keeps metrics aligned with the application lifecycle.

## References

- [Micrometer Registry Concepts](https://docs.micrometer.io/micrometer/reference/concepts/registry.html) — registries, composite registry, and global registry.
- [Micrometer Metrics API](https://docs.micrometer.io/micrometer/reference/concepts/meters.html) — how to register and use meters.
- [Spring Boot Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — auto-configuration, MeterRegistry, MeterBinder, and global registry.
- [Micrometer CompositeMeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/CompositeMeterRegistry.html) — API for adding and removing child registries.
