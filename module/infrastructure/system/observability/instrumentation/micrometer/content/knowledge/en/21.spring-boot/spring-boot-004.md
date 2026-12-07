# Registering MeterFilter or MeterBinder as Beans

In a Spring Boot application with Actuator, there is no need to manually create a `MeterRegistry` or call `bindTo(...)` from business services. Spring Boot manages the registry and automatically discovers specialized Micrometer beans: `MeterFilter` to decide which meters are accepted, renamed, or adjusted; and `MeterBinder` to register meters reflecting the state of a component.

The two bean types have distinct roles. `MeterFilter` affects the meter registration process inside the registry. `MeterBinder` creates meters and binds them to data managed by the application. When properly declared in the ApplicationContext, Spring Boot connects them to the configured registry, keeping business code free from knowing filter details or how each meter is registered.

## Adding Actuator and Letting Spring Boot Manage the Registry

With Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

The examples assume the project uses Spring Boot dependency management or a compatible BOM to manage Micrometer versions. Actuator integrates Micrometer and configures registries based on the registry implementations on the classpath. If the application exports metrics to Prometheus or OTLP, add the corresponding registry for the backend in use.

In services, inject `MeterRegistry` via constructor to record metrics. Spring Boot provides the registry configured for the application; do not manually create `new SimpleMeterRegistry()` inside runtime beans, as that standalone registry will not necessarily be used by Actuator or exporters.

## Registering MeterFilter with @Bean

`MeterFilter` is used to control meters before they are registered. For example, denying debug meters and limiting the number of `uri` tag values on HTTP metrics:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {
    @Bean
    MeterFilter denyDebugMeters() {
        return MeterFilter.denyNameStartsWith("debug.");
    }

    @Bean
    MeterFilter limitHttpUriCardinality() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny());
    }
}
```

Spring Boot detects beans of type `MeterFilter` and applies them to the `MeterRegistry` instances managed by the application. The first filter denies names starting with `debug.`. The second filter limits `http.server.requests` to at most 100 distinct `uri` tag values; once exceeded, new meters with values beyond the threshold are denied.

These filters do not need to be invoked manually from controllers or services. They are applied at the registry layer, so both meters registered by business code and meters created by binders or auto-instrumentation are affected if they match the conditions.

`MeterFilter` can return `ACCEPT`, `DENY`, or `NEUTRAL`. `NEUTRAL` delegates the decision to the next filter; `ACCEPT` or `DENY` terminates the decision chain. Therefore, do not place a global `accept()` filter before limiting or denying filters that need to run. If multiple filters depend on order, configure and test the ordering explicitly.

Filters must be present when the registry is configured, before meters are registered. Adding a filter after meters already exist does not automatically re-evaluate or remove older meters. When changing filter configuration in an application, check the initialization timing of the registry and binders.

## Using MeterRegistryCustomizer for Shared Configuration

If you need to add common tags or configure the registry according to application conventions, Spring Boot provides `MeterRegistryCustomizer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RegistryCustomization {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonMetricTags() {
        return registry -> registry.config().commonTags(
                "application", "checkout",
                "environment", "production");
    }
}
```

A customizer does not replace `MeterFilter` or `MeterBinder`. It configures the registry, such as adding shared tags. A filter decides whether or how meters are registered or transformed; a binder registers meters from application components.

Common tags should have a stable set of values. If Prometheus already attaches target labels such as `job` or `instance`, avoid adding common tags with colliding names. Do not add user ID, request ID, or sensitive data as common tags.

## Registering MeterBinder as a Bean

`MeterBinder` groups the registration logic for meters related to a component. For example, a queue whose depth changes as tasks are enqueued and dequeued. Create a state bean to own the data, then create a binder to register a gauge reading that state.

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.stereotype.Component;

@Component
public class QueueState {
    private final AtomicInteger depth = new AtomicInteger();

    public int depth() {
        return depth.get();
    }

    public void queued() {
        depth.incrementAndGet();
    }

    public void started() {
        depth.updateAndGet(value -> Math.max(0, value - 1));
    }
}
```

`QueueState` is the current data source. `AtomicInteger` allows multiple threads to read and update the count safely. In a real application, if the queue already exposes an API to read its exact length, bind directly to that API instead of maintaining an extra counter that could drift from the actual queue.

The binder receives the state via constructor and registers the gauge:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

public class QueueMetrics implements MeterBinder {
    private final QueueState queueState;

    public QueueMetrics(QueueState queueState) {
        this.queueState = queueState;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("worker.queue.depth", queueState, QueueState::depth)
                .description("Number of tasks waiting for processing")
                .register(registry);
    }
}
```

Declare the binder as a bean in configuration:

```java
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueMetricsConfiguration {
    @Bean
    MeterBinder queueMetrics(QueueState queueState) {
        return new QueueMetrics(queueState);
    }
}
```

Spring Boot detects beans implementing `MeterBinder` and invokes `bindTo(...)` for managed registries. Business services only need to inject `QueueState` to update state; they do not need to know where meters are registered.

You can use `@Component` directly on the `QueueMetrics` class instead of a `@Bean` method, provided the class is within component scan scope. Choose one registration approach per binder; do not simultaneously annotate with `@Component` and declare a `QueueMetrics` `@Bean`, as doing so can create two binders registering the same meter.

## Combining MeterFilter and MeterBinder

Filters and binders can coexist in the ApplicationContext. The binder asks the registry to register `worker.queue.depth`; a filter can accept or deny that meter based on naming or tag policy.

For example, adding a filter that denies experimental metrics to an ApplicationContext that already has a queue binder:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservabilityConfiguration {
    @Bean
    MeterFilter denyTemporaryMeters() {
        return MeterFilter.denyNameStartsWith("temporary.");
    }
}
```

Keep the `queueMetrics` bean declared in `QueueMetricsConfiguration` from the previous section; `ObservabilityConfiguration` only adds the filter. Both configurations reside in the ApplicationContext. Meters registered by binders also pass through the registry's filter rules. If a meter name is denied, the registration operation may return a no-op meter; calling methods on that meter produces no data in the registry. Therefore, when a binder is detected but the metric does not appear, check filters before concluding the binder did not run.

## Keeping the Gauge Source Alive with the Bean

Gauges typically hold a weak reference to the source object. In the example, the binder holds `QueueState` in a `final` field, while Spring manages the lifecycle of `QueueMetrics` and `QueueState` beans. As a result, the state source maintains a strong reference when the registry reads the gauge.

Do not create a local state object inside `bindTo(...)` and pass only that to `Gauge.builder(...)`:

```java
@Override
public void bindTo(MeterRegistry registry) {
    AtomicInteger temporaryDepth = new AtomicInteger();
    Gauge.builder("worker.queue.depth", temporaryDepth, AtomicInteger::get)
            .register(registry);
}
```

After the method finishes, the object may be collected by the garbage collector because the binder does not hold a strong reference to it. The gauge may return `NaN` when the source no longer exists. Keeping a `Gauge` field also does not substitute for retaining the source object; `QueueState` or the actual queue itself must be owned by a long-lived bean.

## Making Binders Safe for Multiple Registries

An application can have multiple registries, such as Prometheus and OTLP. Spring Boot may apply the same binder to managed registries. Therefore, `bindTo(...)` should only register meters based on existing state; do not run business logic or increment counters every time the method is called.

Rules to follow:

1. Create the state source in the constructor or inject the bean owning the state; do not create temporary objects inside `bindTo(...)`.
2. Use stable names and tags so the same binder creates meters with consistent semantics across registries.
3. Do not call `increment()` or `record(...)` inside `bindTo(...)` just to initialize a meter; doing so records a spurious observation that is not a business event.
4. Do not open connections, spawn threads, or launch background jobs in `bindTo(...)`; a binder may be invoked for multiple registries.
5. Keep the gauge getter fast, side-effect-free, and safe for concurrent calls.

If per-registry configuration is needed, use a `MeterRegistryCustomizer` typed to the specific registry or configure separately via mechanisms supported by Spring Boot and the registry. Do not assume all registries export the exact same metric name, unit, or histogram merely because they share a binder.

## Testing MeterFilter and MeterBinder Individually

Filter behavior can be tested with `SimpleMeterRegistry`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MetricsFilterTest {
    @Test
    void deniesDebugMeters() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        registry.config().meterFilter(MeterFilter.denyNameStartsWith("debug."));

        Counter counter = registry.counter("debug.events");
        counter.increment();

        assertThat(counter.count()).isZero();
        assertThat(registry.find("debug.events").counter()).isNull();

        registry.close();
    }
}
```

The test verifies that denied meters are not registered and the returned API acts as a no-op. Additional tests for valid meters can be added to verify the filter does not accidentally block names outside its scope.

Test a binder with an explicitly retained state source:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class QueueMetricsTest {
    @Test
    void bindsGaugeToTheManagedQueueState() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        QueueState state = new QueueState();
        QueueMetrics binder = new QueueMetrics(state);

        binder.bindTo(registry);
        state.queued();

        Gauge gauge = registry.find("worker.queue.depth").gauge();
        assertThat(gauge).isNotNull();
        assertThat(gauge.value()).isEqualTo(1.0);

        state.started();
        assertThat(gauge.value()).isZero();

        registry.close();
    }
}
```

The test verifies that the gauge reads the current value from the right source object and reflects changes after binding. There is no need to call `System.gc()` to test weak references because the garbage collector does not guarantee collecting a specific object on demand.

## Testing Spring Bean Discovery

The unit tests above check filter and binder logic, but do not prove Spring Boot discovers the beans automatically. You can use `@SpringBootTest` to inspect the ApplicationContext:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MetricsBeanDiscoveryTest {
    @Autowired
    MeterRegistry registry;

    @Test
    void queueBinderRegistersGauge() {
        assertThat(registry.find("worker.queue.depth").gauge()).isNotNull();
    }

    @Test
    void debugMeterIsDeniedByFilterBean() {
        registry.counter("debug.events").increment();
        assertThat(registry.find("debug.events").counter()).isNull();
    }
}
```

This test assumes `QueueMetricsConfiguration`, `MetricsConfiguration`, and `QueueState` are within the test application's component scan scope. If a filter or binder is declared in a package outside the scan scope, import the corresponding configuration or adjust component scanning. For applications with multiple registries, verify each target registry rather than only checking a single injected `MeterRegistry` bean.

## Common Mistakes

| Symptom | Common cause | Resolution |
|---|---|---|
| Filter is not applied | Bean not in ApplicationContext or registry created outside Spring | Check component scan and where the registry is created |
| Meter registered by binder does not appear | Filter denies the meter or binder was not discovered | Check binder bean, filters, and `registry.find(...)` |
| Binder runs but gauge becomes `NaN` | Source object is only a local variable and gets garbage collected | Hold the source in a field of a long-lived bean |
| Gauge does not reflect new state | Binder and business logic use two different objects | Inject the same state bean into both binder and service |
| Metric is counted extra times at startup | `increment()` called inside `bindTo(...)` | Only register meters in the binder; update at business call sites |
| Same meter registered multiple times | Both `@Component` and `@Bean` used, or multiple binders own the same name/tags | Choose one bean owner and one registration site |
| Limiting filter has no effect | Broad `ACCEPT` filter evaluated before the limiting filter | Check accept filter ordering and avoid global accept |
| Duplicate or conflicting common tags | Application adds tags already provided by scrape target or another registry | Align ownership of each label dimension |

## Deployment Checklist

- [ ] Application has `spring-boot-starter-actuator` and appropriate registry implementation.
- [ ] `MeterFilter` is declared as a bean with clear scope.
- [ ] Filter ordering does not let a broad `ACCEPT` bypass necessary limits.
- [ ] `MeterBinder` is registered uniquely as either `@Bean` or `@Component`.
- [ ] Binder only registers meters in `bindTo(...)`, without running business logic or recording fake observations.
- [ ] Gauge source is held by a strong reference in a long-lived bean.
- [ ] Binder and service share the same state source.
- [ ] Tags and common tags come from a finite value set and contain no sensitive data.
- [ ] Unit tests verify filters and binders work with a simple registry.
- [ ] Integration tests verify Spring Boot discovers the beans and applies them to the registry.
- [ ] Metrics have been verified at the actual endpoint or backend if the application has an exporter.

Registering `MeterFilter` and `MeterBinder` as beans lets Spring Boot manage policies and instrumentation centrally. Filters control which meters are accepted; binders register meters tied to component state. When gauge sources have clear lifecycles, filters are configured before meter registration, and beans have single ownership, metrics remain stable as the application scales or uses multiple registries.
