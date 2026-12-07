# Lifecycle of Binder, Registry, and Observed Resources

`MeterBinder` is a mechanism for encapsulating the registration of a group of meters into a `MeterRegistry`. A binder typically knows how to read a resource or an application component and registers `Counter`, `Gauge`, `Timer`, or other meters for the registry to collect. In a Spring Boot application, beans implementing `MeterBinder` are usually attached to the registry by auto-configuration; in a standalone Java application, you call `bindTo(registry)` explicitly.

The key point is that the binder, the registry, and the observed resource have different lifecycles. The registry manages meters and metric export. The binder describes how meters are registered. Resources such as queues, executors, connection pools, or caches remain owned by the component that creates and operates them. A binder only observes the resource; it should not accidentally create, close, or alter the lifecycle of the resource.

## 1. MeterBinder and the bindTo Method

`MeterBinder` is a Micrometer interface with a primary method:

```java
public interface MeterBinder {
    void bindTo(MeterRegistry registry);
}
```

When `bindTo` is called, the binder registers the required meters into the passed-in registry. A binder can register multiple meters for one resource, such as queue depth, number of processed items, or processing duration.

A simple example:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterBinder;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;

public final class QueueMetricsBinder implements MeterBinder {
    private final AtomicInteger queueDepth;

    public QueueMetricsBinder(AtomicInteger queueDepth) {
        this.queueDepth = queueDepth;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("app.queue.depth", queueDepth, AtomicInteger::get)
                .description("Current number of queued items")
                .register(registry);
    }
}
```

The binder receives a reference to the queue state and registers a gauge. Each time the registry collects metrics, the callback reads the current value from the `AtomicInteger`. The binder neither creates the queue itself nor decides when items are enqueued or dequeued.

## 2. Separating Responsibilities of Binder, Registry, and Resource

The three entities need clear responsibility boundaries:

| Entity | Owns or manages | Should not do |
| --- | --- | --- |
| `MeterBinder` | Meter registration rules and references needed to observe the resource | Arbitrarily close the resource or close a shared registry |
| `MeterRegistry` | Meter identities, registered meters, filter configuration, and export mechanism | Manage the business lifecycle of queues, executors, or connection pools |
| Observed resource | Its own operational state and lifecycle | Depend on metrics scraping to update its state |

For example, a connection pool is created by a datasource configuration or pool library. A binder can read active connections, idle connections, and acquire counts. When the application stops, the component owning the datasource closes the pool according to its lifecycle. Registry metrics scraping must never dictate when the pool closes.

Separating these responsibilities makes it possible to swap registries or backends without changing how resources are created, while ensuring resources continue operating normally even if metrics are temporarily not collected.

## 3. Lifecycle of MeterBinder in Spring Boot

In a Spring Boot application, a class implementing `MeterBinder` can be declared as a bean via `@Component` or `@Bean`. Actuator auto-configuration picks up the binder beans and applies them to the registry managed in the application context.

Example with `@Bean`:

```java
import io.micrometer.core.instrument.MeterBinder;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueMetricsConfiguration {
    @Bean
    AtomicInteger queueDepthState() {
        return new AtomicInteger();
    }

    @Bean
    MeterBinder queueMetricsBinder(AtomicInteger queueDepthState) {
        return new QueueMetricsBinder(queueDepthState);
    }
}
```

In a real application, queue state usually resides in a dedicated bean rather than a standalone `AtomicInteger`. The example above focuses on Spring managing the binder and injecting the state into the binder.

With Spring Boot, binder beans are typically attached to the Actuator auto-configured registry. If you create custom registries or alter metrics configuration, verify whether the binder is applied to the desired registry. Do not let auto-configuration bind a binder while also manually binding it to the same registry without a clear reason.

When the application context shuts down, Spring manages bean lifecycles. A binder does not need to close an injected registry or a framework-managed registry itself.

## 4. Lifecycle in a Standalone Java Application

Without Spring, the application is responsible for creating the registry, creating the resource, creating the binder, and calling `bindTo`:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;

public class StandaloneMetricsExample {
    public static void main(String[] args) {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            AtomicInteger queueDepth = new AtomicInteger(3);
            QueueMetricsBinder binder = new QueueMetricsBinder(queueDepth);

            binder.bindTo(registry);

            System.out.println(
                    registry.get("app.queue.depth").gauge().value());
        }
    }
}
```

In this example, `registry` is created and closed within the same `try-with-resources` scope. `queueDepth` is the observed state. The binder registers the gauge, but does not close the queue state or the registry. In real applications, resources and registries are usually held in an application object or container with an explicit lifecycle.

## 5. A Binder Should Be Idempotent on the Same Registry

A binder may be called multiple times with the same registry, so `bindTo` should be idempotent: calling it again should not increase duplicate meters or produce multiple unintended meters with the same meaning.

In Micrometer, a registry looks up meters by an identity consisting of the name and tag set. Re-registering the same name, tags, and meter type generally returns the existing meter. Even so, a binder must still use stable names/tags and never generate new tags each time `bindTo` is called.

Example to avoid:

```java
@Override
public void bindTo(MeterRegistry registry) {
    String bindingId = java.util.UUID.randomUUID().toString();
    Gauge.builder("app.queue.depth", queueDepth, AtomicInteger::get)
            .tag("binding", bindingId)
            .register(registry);
}
```

Each call creates a new tag value, thereby creating a new meter identity. The registry cannot recognize that this is the same measurement.

Recommended example:

```java
@Override
public void bindTo(MeterRegistry registry) {
    Gauge.builder("app.queue.depth", queueDepth, AtomicInteger::get)
            .description("Current number of queued items")
            .register(registry);
}
```

The meter identity is stable, so re-binding the same binder to the same registry can reuse the already registered meter.

Do not let two independent binders register the same name and tags pointing to two different resources if their values need to be tracked separately. The registry may reuse the existing meter by identity, causing the first-registered source to remain the one observed. Standardize the meter owner, or distinguish them with a bounded-cardinality tag when the two resources genuinely represent two separate groups to measure.

### 5.1. Do Not Use a Global bound Flag

A binder can be bound to multiple different registries. Therefore, do not use a boolean such as `alreadyBound` to skip all bind calls after the first:

```java
// Avoid: the second registry will not receive any meters.
private boolean bound;

@Override
public void bindTo(MeterRegistry registry) {
    if (bound) {
        return;
    }
    bound = true;
    // register meters...
}
```

`bound` only records that the binder has been called once, not which registries it has been bound to. If registration state must be stored for a special requirement, that state must be scoped per registry with an appropriate lifecycle. Usually, it is simpler to let each registry manage its own meters and keep `bindTo` stable and idempotent.

## 6. One Binder Can Bind to Multiple Registries

A single binder can be applied to multiple registries, for example one registry serving Prometheus and another serving a second observability system. Each `bindTo(registry)` call must register meters into the exact registry passed in.

```java
try (var prometheusLikeRegistry = new SimpleMeterRegistry();
     var testRegistry = new SimpleMeterRegistry()) {
    AtomicInteger queueDepth = new AtomicInteger(4);
    QueueMetricsBinder binder = new QueueMetricsBinder(queueDepth);

    binder.bindTo(prometheusLikeRegistry);
    binder.bindTo(testRegistry);

    double first = prometheusLikeRegistry.get("app.queue.depth")
            .gauge().value();
    double second = testRegistry.get("app.queue.depth")
            .gauge().value();
}
```

The two registries have separate meter instances, yet both can observe the same `queueDepth` source. When the source changes, the next collection on each registry reads the latest value.

Do not save a `Meter` obtained from the first registry and attempt to use that exact meter object as if it belonged to the second registry. The binder should register new meters against the registry it receives; each registry manages its own meters.

If you use `CompositeMeterRegistry`, choose a consistent binding topology. You can bind to the composite so meters are forwarded to child registries according to the composite configuration. Avoid arbitrarily binding a binder to both the composite and individual children, as that can produce duplicate data or make meter counts confusing to inspect.

## 7. Observed Resources Must Live Long Enough

Many gauge-style meters read an object passed into the builder. Micrometer typically uses a weak reference for the observed object. If no strong references remain pointing to that object, the garbage collector can reclaim it and the gauge can no longer read the expected value.

Therefore, the resource or state to be measured must be retained by an owner with an appropriate lifecycle. A binder can keep a reference to the resource in a field, but that does not replace defining who creates and who closes the resource.

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class QueueState {
    private final AtomicInteger depth = new AtomicInteger();

    public int depth() {
        return depth.get();
    }

    public void itemAdded() {
        depth.incrementAndGet();
    }

    public void itemRemoved() {
        depth.decrementAndGet();
    }
}
```

`QueueState` is the state updated by the queue owner. The queue bean or the binder holds a strong reference to `QueueState` for as long as the queue is active. The gauge callback only reads `depth()`; it does not mutate state itself.

## 8. When a Resource Is Replaced or Closed

Some resources can be recreated during the application lifecycle, such as a refreshed connection pool, a replaced executor, or a reconnected client. If the binder still references the old object, the gauge may continue reading stale state after the new resource is already in use.

Before replacing a resource, decide the metric semantics:

- If the metric describes the state of a continuous logical resource, you can use a stable state object as the gauge source and update its snapshot when the resource changes.
- If the metric describes a specific resource instance, determine the instance identity and when the old meter is no longer relevant.
- If the resource is permanently closed, do not let callbacks continue invoking APIs on a closed or disposed object.

For dynamic resources, an adapter class can hold a reference to the current resource using an `AtomicReference` and expose a fast snapshot to the gauge. When replacing the resource, the owner updates the reference; the callback only reads the current snapshot. This prevents callbacks from accessing a closed object, though post-shutdown state must still be designed clearly.

Do not generate a tag with a new UUID on every reconnect unless there is a real need to analyze per incarnation; doing so grows cardinality with every resource replacement. If distinguishing incarnations is needed for investigation, use a bounded dimension or appropriate logs/traces.

## 9. A Binder Only Registers Meters; It Should Not Create or Close Resources

An anti-pattern is creating an executor or connection pool directly inside `bindTo`:

```java
@Override
public void bindTo(MeterRegistry registry) {
    ExecutorService executor = Executors.newFixedThreadPool(8);
    // register gauges for executor...
}
```

If the binder is called again for another registry, this code can create an extra executor. The binder also has no clear responsibility for closing the created executors. This leads to thread or resource leaks.

Instead, the resource should be created by a dedicated bean or factory. The binder accepts the already existing resource:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterBinder;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.ThreadPoolExecutor;

public final class ExecutorMetricsBinder implements MeterBinder {
    private final ThreadPoolExecutor executor;

    public ExecutorMetricsBinder(ThreadPoolExecutor executor) {
        this.executor = executor;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("app.executor.active", executor,
                        ThreadPoolExecutor::getActiveCount)
                .description("Number of active executor threads")
                .register(registry);
        Gauge.builder("app.executor.queue.size", executor,
                        pool -> pool.getQueue().size())
                .description("Current number of queued executor tasks")
                .register(registry);
    }
}
```

Here, the executor is created and shut down by its owner. The binder only registers two gauges that read executor state. For large queues, check the complexity and cost of `getQueue().size()` in the implementation in use; gauge callbacks should read quickly and never traverse large data structures.

## 10. MeterBinder and MeterRegistryCustomizer Are Different

The two mechanisms are often used together, but serve different purposes:

| Mechanism | Purpose | Examples |
| --- | --- | --- |
| `MeterBinder` | Registers meters for a component or resource | JVM, executor, cache, queue, datasource pool |
| `MeterRegistryCustomizer` | Configures the registry before or during setup | Common tags, filters, naming, or global configuration |

Example of a customizer adding common tags:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;

@Bean
MeterRegistryCustomizer<MeterRegistry> commonTags() {
    return registry -> registry.config().commonTags(
            "application", "order-service",
            "environment", "production");
}
```

A customizer does not replace a binder. A customizer configures how the registry behaves; a binder registers specific measurements. Do not use a customizer to create and own a connection pool or executor.

## 11. Testing Lifecycle and Binding

`SimpleMeterRegistry` is well suited for testing a binder without connecting to a backend. The test below verifies that binding twice to the same registry does not create extra meters and that the gauge reads updated state:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class QueueMetricsBinderTest {
    @Test
    void repeatedBindingToSameRegistryIsIdempotent() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            AtomicInteger queueDepth = new AtomicInteger(2);
            QueueMetricsBinder binder = new QueueMetricsBinder(queueDepth);

            binder.bindTo(registry);
            int meterCountAfterFirstBind = registry.getMeters().size();

            binder.bindTo(registry);

            assertThat(registry.getMeters()).hasSize(meterCountAfterFirstBind);
            assertThat(registry.get("app.queue.depth").gauge().value())
                    .isEqualTo(2.0);

            queueDepth.set(5);
            assertThat(registry.get("app.queue.depth").gauge().value())
                    .isEqualTo(5.0);
        }
    }
}
```

You can test multi-registry binding by creating two `SimpleMeterRegistry` instances, binding the same binder to both, and verifying that each registry has the corresponding meter. This catches bugs where a global `bound` flag skips the second registry.

For resources with their own lifecycle, integration tests should verify:

- The owner creates the resource before the binder registers meters.
- The binder reads the active resource properly.
- When the resource updates its state, the gauge reflects the new value.
- When the resource closes, callbacks do not continue calling invalid APIs.
- When the application context shuts down, the owner closes the resource and Spring closes the registry according to bean lifecycles.

## 12. Common Pitfalls

- **Binder creates resources inside `bindTo`:** each bind call may spawn extra threads, pools, or clients.
- **Binder closes the registry:** the registry is usually managed by the application context or application owner.
- **Using a global `bound` flag:** the second registry never gets bound.
- **Generating random tags on each bind:** the same binder creates multiple meter identities and increases cardinality.
- **Holding a meter from one registry to use in another:** a meter belongs to the registry that registered it.
- **Failing to keep the gauge source alive:** weak references can cause the gauge to lose its data source.
- **Not handling resource replacement:** the binder keeps reading the old or closed object.
- **Auto-registering a binder and also binding it manually:** can cause duplicate registration or make configuration hard to control.
- **Using `MeterRegistryCustomizer` instead of a binder:** a customizer is not the mechanism for describing meters of a specific resource.
- **Putting heavy computations inside callbacks:** slows down scrapes and adds extra load to the application.

## 13. MeterBinder Design Checklist

- [ ] The binder implements `MeterBinder` and registers meters in `bindTo(registry)`.
- [ ] Names and tags are stable so repeated binding to the same registry is idempotent.
- [ ] The binder can bind independently to multiple registries.
- [ ] No global `bound` flag is used to skip subsequent registries.
- [ ] Meters are registered into the exact registry passed in, without reusing meters from other registries.
- [ ] Resources are created and closed by an owner with an explicit lifecycle.
- [ ] The binder only observes and never creates or closes resources arbitrarily.
- [ ] Gauge targets are kept alive and callbacks are fast and thread-safe.
- [ ] A plan exists for when resources are replaced or shut down.
- [ ] Either Spring Boot auto-binding or manual binding is explicitly chosen, avoiding duplicate binds.
- [ ] Unit tests verify idempotency and multi-registry binding.

`MeterBinder` helps organize meter registration by component, but metric reliability depends on properly managing the lifecycles of both the registry and the source resource. Let the owner be responsible for creating, updating, and closing the resource; have the binder register stable meters into each registry; and keep callbacks reading current state at low cost. When these three lifecycles are cleanly separated, instrumentation is easy to test and remains reliable as the application scales or changes backends.
