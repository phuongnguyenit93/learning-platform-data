# Ensuring Repeated Binding Does Not Produce Incorrect Metrics

MeterBinder encapsulates the registration of meters for an application component. A binder can be automatically applied to a registry by Spring Boot, invoked manually in Java, or attached to multiple different registries. Therefore, the `bindTo(MeterRegistry)` method must be designed so that it can be called repeatedly and safely.

Calling `bindTo` multiple times with the same registry should not create unintended extra time series, increment a Counter merely because the binder ran again, or replace a Gauge's data source with a temporary object. Achieving this requires understanding how a registry identifies meters, keeping objects observed by Gauges stable, and separating meter registration from business event recording.

## 1. When Can bindTo Be Called Multiple Times?

MeterBinder has one primary method:

~~~java
public interface MeterBinder {
    void bindTo(MeterRegistry registry);
}
~~~

This method receives a registry and registers the meters that the component needs to expose. In real applications, a binder may be invoked:

- When Spring Boot initializes `MeterRegistry` and applies `MeterBinder` beans.
- When a Java application explicitly calls `binder.bindTo(registry)` at startup.
- When a new registry is created to export metrics to another backend.
- In tests, when a test intentionally invokes the binder multiple times to verify repeatability.
- When application configuration accidentally both binds the binder manually and lets Spring Boot bind it automatically.

A good binder must distinguish two scenarios: repeated calls on the same registry versus binding to a different registry. On the same registry, registering the same meter identity should be stable. On another registry, the meters must be registered independently into the new registry.

## 2. How Does the Registry Identify Meters?

In Micrometer, the meter name and tag set form the identity used to look up a meter in the registry. The meter type must also be consistent. For example:

~~~java
registry.counter("queue.messages.received", "queue", "orders");
~~~

Every time this code runs on the same registry, the application gets back the Counter with the same name and tags. The registry does not create a new Counter simply because the method was called again.

This makes meter registration repeatable, though it does not mean all duplicate ID registrations are harmless:

- If the same name and tags are used for the same meter type, the registry typically returns the existing meter.
- If two components use the same name and tags but different meter types, the registry may report a type conflict error.
- If two binders share ownership of one meter ID, they may accidentally share numbers or contend over definitions.
- For a Gauge, duplicate ID registration does not guarantee that a new source object will replace the previously registered source.

Therefore, treat names and tags as an instrumentation contract. Each meter ID must have a single meaning and a clear owner.

## 3. Example of a Binder That Can Be Called Repeatedly and Safely

Suppose an application needs to track the depth of the `orders` queue. Queue state is managed by a long-lived object:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public class QueueState {

    private final AtomicInteger depth = new AtomicInteger();

    public int depth() {
        return depth.get();
    }

    public void jobAdded() {
        depth.incrementAndGet();
    }

    public void jobTaken() {
        depth.decrementAndGet();
    }
}
~~~

The binder holds a reference to `QueueState` and only registers the Gauge:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterBinder;
import io.micrometer.core.instrument.MeterRegistry;

public final class QueueMetricsBinder implements MeterBinder {

    private final QueueState queueState;

    public QueueMetricsBinder(QueueState queueState) {
        this.queueState = queueState;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("queue.depth", queueState, QueueState::depth)
                .description("Current number of jobs waiting in the orders queue")
                .tag("queue", "orders")
                .register(registry);
    }
}
~~~

If `bindTo` is called twice on the same registry, the Gauge's name and tags remain identical, and the `QueueState` object stays stable. The registry can reuse the registered Gauge. The binder does not create an additional queue state and does not alter queue values merely because meters were registered.

## 4. Do Not Create Temporary Gauge Objects Inside bindTo

A common mistake is creating a new object every time the binder runs:

~~~java
@Override
public void bindTo(MeterRegistry registry) {
    AtomicInteger depth = new AtomicInteger();

    Gauge.builder("queue.depth", depth, AtomicInteger::get)
            .tag("queue", "orders")
            .register(registry);
}
~~~

This snippet has two problems:

1. A Gauge usually holds a weak reference to the observed object. When `bindTo` finishes, the `depth` variable has no external strong reference; the object can be reclaimed by the garbage collector.
2. If `bindTo` is called again with the same name and tags, the registry already has a Gauge with the same ID. The new registration is not guaranteed to replace the old observed source with the new `AtomicInteger`; the registry usually keeps the existing meter and may log a warning about duplicate Gauge registration.

The result can be a Gauge returning `NaN` or failing to reflect state created by the new bind call, depending on lifecycle and registry. The fix is to create the state holder in the constructor or in the resource-owning bean, keep it in a field, and pass that same object into `Gauge.builder`.

Gauges are not the only ones requiring lifecycle attention. Any object, callback, or function used to read state must reference data with an appropriate lifetime. Never create a temporary data source just to register a meter that outlives that source.

## 5. Do Not Record Events Inside bindTo

`bindTo` is where meters are registered, not where business events are simulated. The following example produces wrong metrics:

~~~java
@Override
public void bindTo(MeterRegistry registry) {
    Counter counter = registry.counter("application.started");
    counter.increment();
}
~~~

Each time the binder is applied, the Counter increments by one. If both Spring Boot and application code invoke the binder, or the binder is re-applied when creating a registry, the metric increases even though the application did not actually start again.

Only register the Counter inside the binder:

~~~java
@Override
public void bindTo(MeterRegistry registry) {
    registry.counter("queue.messages.received", "queue", "orders");
}
~~~

Then, increment the Counter where the event actually occurs:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class QueueMessageRecorder {

    private final Counter received;

    public QueueMessageRecorder(MeterRegistry registry) {
        this.received = registry.counter(
                "queue.messages.received",
                "queue", "orders");
    }

    public void messageReceived() {
        received.increment();
    }
}
~~~

Both snippets use the same name and tags on the same registry, so they retrieve the same meter. However, only `messageReceived` increments the Counter. The number of times the binder runs has no effect on the number of recorded messages.

The same principle applies to `Timer` and `DistributionSummary`: `bindTo` can register the meter, while `record` or `record(duration)` must be called at the time the actual operation happens.

## 6. Distinguishing Idempotent Registration from Idempotent Business Events

These two concepts are not the same:

| Action | Safe to repeat? | Reason |
| --- | --- | --- |
| Registering a Counter with the same name and tags on the same registry | Yes, if meter type and meaning are consistent | The registry looks up the meter by identity and returns the existing meter. |
| Registering a Timer with the same name and tags on the same registry | Yes, if configuration and meter type are compatible | Does not create extra meters merely because the builder is called again. |
| Registering a Gauge with the same ID and the same stable observed source | Possible, though unnecessary duplicate registration should be avoided | The registry keeps the existing meter; the Gauge source must have the proper lifecycle. |
| Creating a Gauge with a new object but the same ID | Should not rely on this behavior | Subsequent registration may be ignored; the new object may be reclaimed. |
| Calling `Counter.increment()` inside `bindTo` | No | Each bind produces a spurious increment. |
| Recording `Timer.record()` inside `bindTo` | No | Each bind produces an observation that does not represent a business operation. |
| Binding the same binder to a different registry | Yes, if the binder supports multiple registries | Each registry has its own meter space and needs to receive its own meters. |

Repeatability of registration does not make a business event idempotent. If a message is redelivered twice, message-handling logic must decide whether to count two deliveries or only one successful processing attempt. `MeterBinder` does not solve duplicate events at the business layer.

## 7. Do Not Use registry.find as a Lock Against Duplicate Registration

You may see code that checks before registering:

~~~java
if (registry.find("queue.depth").gauge() == null) {
    Gauge.builder("queue.depth", queueState, QueueState::depth)
            .register(registry);
}
~~~

This is not a reliable idempotency mechanism:

- Checking and registering are two separate operations; two threads can both see the meter as absent and both register it.
- Searching by name while omitting tags can accidentally check a different meter.
- This condition can hide meter type conflicts or misconfiguration.
- The registry already has an identity-based meter management mechanism upon registration.

Call `builder`/`register` directly with stable names and tags. If two binders compete for the same meter ID, resolve ownership and naming conventions rather than adding a check-then-register layer.

## 8. Spring Boot: Choose Only One Binder Registration Path

Spring Boot can automatically apply beans implementing `MeterBinder` to `MeterRegistry`. For example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {

    @Bean
    QueueState queueState() {
        return new QueueState();
    }

    @Bean
    QueueMetricsBinder queueMetricsBinder(QueueState queueState) {
        return new QueueMetricsBinder(queueState);
    }
}
~~~

When `QueueMetricsBinder` is a bean, Spring Boot discovers it and applies it to the registry via auto-configuration. In this case, there is no need to manually call `queueMetricsBinder.bindTo(meterRegistry)` in an `ApplicationRunner` or another initialization bean.

If you both declare a binder bean and call `bindTo` manually, the binder may be applied repeatedly to the same registry. The registry usually prevents creating meters with duplicate IDs, yet dual registration is still unnecessary and can cause bugs if the binder has side effects or creates new Gauge sources.

In applications not using Spring Boot, call `bindTo` once per registry during initialization:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
QueueState state = new QueueState();
QueueMetricsBinder binder = new QueueMetricsBinder(state);

binder.bindTo(registry);
~~~

Keep registration centralized: either the framework manages the binder automatically, or the application invokes the binder explicitly. Never have both do the same job.

## 9. A Binder Can Be Attached to Multiple Registries

A `MeterBinder` should not assume it is used with only one registry. For example, an application may export metrics to two backends:

~~~java
QueueState state = new QueueState();
QueueMetricsBinder binder = new QueueMetricsBinder(state);

MeterRegistry prometheusRegistry = createPrometheusRegistry();
MeterRegistry testRegistry = new SimpleMeterRegistry();

binder.bindTo(prometheusRegistry);
binder.bindTo(testRegistry);
~~~

The two registries have two separate sets of meters. The same state holder can be observed by both registries, while each registry's meter objects remain independent.

Avoid storing a Counter or Gauge created inside `bindTo` in a single binder field if the same binder can be invoked with multiple registries:

~~~java
public final class IncorrectBinder implements MeterBinder {

    private Counter received;

    @Override
    public void bindTo(MeterRegistry registry) {
        this.received = registry.counter("queue.messages.received");
    }
}
~~~

When the binder is attached to the second registry, the `received` field is overwritten by the Counter from the second registry. If business code later calls this field, only the last registry receives updates. With multiple registries, have each event-recording component obtain its meter from the corresponding registry, or explicitly manage a set of meters per registry instead of a single field.

If you use `CompositeMeterRegistry`, standardize on binding either to the composite or to the child registries according to your chosen architecture. Avoid registering the same binder through multiple paths unnecessarily; that makes the configuration flow hard to understand even though the registry may merge meters with the same identity.

## 10. Stable Names and Tags Prevent Metric Splitting

Repeated registration does not create a new meter when the identity matches. Conversely, changing just a tag value or tag key creates a different meter identity:

~~~java
registry.counter("queue.messages.received", "queue", "orders");
registry.counter("queue.messages.received", "queue", "orders-v2");
~~~

The two Counters above are two different time series. If a binder accidentally builds tag values from a UUID, timestamp, or `object.toString()`, each bind can create a new series and increase cardinality.

Use tags with a finite, normalized set of values:

- `queue`: `orders`, `emails`, `images`.
- `pool`: `primary`, `reporting`.
- `result`: `success`, `failure`, `timeout`.
- `region`: managed deployment region codes.

Do not use request IDs, user IDs, order IDs, file names, or error messages as tags. Do not use the current value of a Gauge as a tag; values belong in the measurement, while tags only describe grouping dimensions.

## 11. When a Binder Genuinely Needs to Change Meter Configuration

If a binder is called again with the same meter ID but a different description, base unit, or tag convention, the registry should not be treated as a place that automatically reconciles every difference. A meter ID must have a stable contract. Inconsistent configurations across binders can produce warnings or cause the first configuration to be kept.

If you want to change a metric's meaning:

1. Determine whether it is a description change or a measurement semantics change.
2. If the semantics change, consider a new metric name so historical data with different meanings is not mixed.
3. Update related dashboards, alerts, and recording rules.
4. Remove the old registration through an explicit configuration/lifecycle process.
5. Do not change a tag value just to force a new meter to appear if it is not a real analytical dimension.

Do not use `MeterFilter` to silently rewrite tags of two binders into the same identity. Filters can erase distinctions between meters that were designed to be separate; always inspect the final IDs after filtering.

## 12. Testing a Binder Invoked Multiple Times

Testing with `SimpleMeterRegistry` can confirm that the binder does not create extra meters and that the Gauge continues reading the same state source:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class QueueMetricsBinderTest {

    @Test
    void repeatedBindingToSameRegistryDoesNotDuplicateGauge() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        QueueState state = new QueueState();
        QueueMetricsBinder binder = new QueueMetricsBinder(state);

        state.jobAdded();
        state.jobAdded();

        binder.bindTo(registry);
        binder.bindTo(registry);

        assertThat(registry.getMeters().stream()
                .filter(meter -> meter.getId().getName().equals("queue.depth"))
                .count()).isEqualTo(1);

        assertThat(registry.get("queue.depth")
                .tag("queue", "orders")
                .gauge()
                .value()).isEqualTo(2.0);
    }
}
~~~

This test verifies:

- Calling `bindTo` twice does not create two Gauges with the same meter ID.
- The Gauge still reads the `QueueState` held by the binder.
- Binding itself does not increment or decrement queue depth.

You can add a test for multiple registries:

~~~java
@Test
void sameBinderCanBindToTwoIndependentRegistries() {
    SimpleMeterRegistry first = new SimpleMeterRegistry();
    SimpleMeterRegistry second = new SimpleMeterRegistry();
    QueueMetricsBinder binder = new QueueMetricsBinder(new QueueState());

    binder.bindTo(first);
    binder.bindTo(second);

    assertThat(first.find("queue.depth").gauge()).isNotNull();
    assertThat(second.find("queue.depth").gauge()).isNotNull();
}
~~~

Additionally, test that Counters only increment when the event-recording method is called, not after `bindTo` runs again. Meter type conflict tests are also helpful if multiple binders own a group of metric names.

## 13. Pre-Release Checklist for MeterBinder

- [ ] `bindTo` only registers meters and does not simulate business events.
- [ ] Meter names and tags remain stable across calls.
- [ ] Each meter ID has a single meter type and a consistent meaning.
- [ ] No two binders accidentally own the same meter ID.
- [ ] Gauges use observed sources with sufficient lifetime and strong references.
- [ ] No temporary Gauge source objects are created inside `bindTo`.
- [ ] `registry.find` is not used as a check-then-register lock.
- [ ] Spring Boot has only one path applying the binder; do not both auto-bind and call manually.
- [ ] The binder works properly when attached to multiple registries.
- [ ] Meters from the last registry are not stored in a single field shared across registries.
- [ ] Repeated `bindTo` calls on the same registry have been tested.
- [ ] Meter creation on a second registry has been tested if the application has multiple backends.

A reliable `MeterBinder` can be applied repeatedly without altering business metrics. The registry manages meters by identity; the binder keeps Gauge sources stable and only registers meters; and Counters, Timers, or DistributionSummaries are updated only when the actual event or operation occurs.

## References

- [Micrometer MeterBinder API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/binder/MeterBinder.html)
- [Micrometer MeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html)
- [Spring Boot Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
