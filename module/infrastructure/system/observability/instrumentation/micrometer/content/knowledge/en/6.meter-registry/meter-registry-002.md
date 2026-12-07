# Creating Meters Using Convenience Methods or Builders

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `MeterRegistry` is the registration and management point for the meters an application uses to record activity. Micrometer provides two common ways to create a meter: calling convenience methods directly on the registry or configuring a meter with a builder and registering it with the registry. Both approaches create meters in the same registry and share the same identification mechanism by name and tags.

This article covers how to choose between the two creation approaches, how to record data after creation, and how to apply them to `Counter`, `Timer`, `DistributionSummary`, and `Gauge`. The examples use Micrometer Core; in Spring Boot, inject the configured `MeterRegistry` instead of creating a registry inside each bean.

## 1. Two Ways to Create a Meter

Convenience methods on `MeterRegistry` are suitable when you need a simple meter with a name and tags. For example:

```java
Counter ordersCreated = registry.counter(
    "orders.created",
    "channel", "web");

Timer createDuration = registry.timer(
    "orders.create.duration",
    "result", "success");

DistributionSummary payloadSize = registry.summary(
    "orders.payload.size",
    "format", "json");
```

Each call looks up a meter with the same identity in the registry; if none exists, it registers a new meter, and if it already exists, it reuses that meter. After obtaining the meter, the application calls the corresponding recording method such as `increment()` or `record(...)`.

A builder allows declaring an additional description, base unit, and distribution configuration prior to registration:

```java
Timer createDuration = Timer.builder("orders.create.duration")
    .description("Time spent creating an order")
    .tag("result", "success")
    .publishPercentileHistogram()
    .register(registry);
```

`register(registry)` places the meter into the registry and returns the registered meter. Builders are appropriate when default settings are insufficient—for instance, when enabling a histogram for a timer, setting SLOs, or providing a description so operators understand the metric.

| Need | Preferred Approach | Reason |
| --- | --- | --- |
| Simple counter with a few tags | `registry.counter(...)` | Concise and readable |
| Simple timer without custom statistics | `registry.timer(...)` | Creates and retrieves the timer directly |
| Simple summary | `registry.summary(...)` | Quickly records quantities |
| Description or base unit needed | Builder | Declares metadata at the registration site |
| Histogram, percentiles, or SLOs needed | Builder | Clearly configures distribution statistics |
| Gauge needing a description or custom reader function | `Gauge.builder(...)` | Explicitly specifies the observed object and how to read its value |

These two approaches do not create two separate storage mechanisms. If a convenience method and a builder use the same registry, name, tags, and meter type, the subsequent call will receive the previously registered meter. Therefore, standardize where configuration is declared so the first component to register a meter does not unintentionally dictate the configuration that later components must use.

## 2. Creating a Counter

`Counter` is used to count monotonically increasing events, such as the number of orders created or how many times a task is accepted. The convenience approach is concise:

```java
Counter ordersCreated = registry.counter(
    "orders.created",
    "channel", "web");

ordersCreated.increment();
ordersCreated.increment(3);
```

The counter above represents the number of orders created from the `web` channel. If metadata is needed or you want to centralize metric declarations, use a builder:

```java
Counter ordersCreated = Counter.builder("orders.created")
    .description("Number of orders created")
    .tag("channel", "web")
    .register(registry);
```

Once registered, updating the counter works the same way:

```java
ordersCreated.increment();
```

Do not use a counter to record a value that can increase and decrease, such as the number of currently active requests. That case fits a `Gauge`. For operations already measured by a `Timer`, the timer already tracks the recording count (`count`), so there is no need to create a redundant counter just to count those same completions.

## 3. Creating a Timer

`Timer` measures the duration and count of an operation's recordings. For simple measurements, obtain a timer from the registry and use `record`:

```java
Timer createDuration = registry.timer("orders.create.duration");

Order order = createDuration.record(
    () -> orderService.create(command));
```

`record(Supplier)` measures the execution time of the function and returns its result. If the operation throws an exception, the exception is propagated to the caller; the timer still records the execution duration.

When percentile or histogram analysis is needed in a supporting backend, use a builder to declare the statistics:

```java
Timer createDuration = Timer.builder("orders.create.duration")
    .description("Time spent creating an order")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1))
    .register(registry);
```

Then record just as with a timer created via a convenience method:

```java
Order order = createDuration.record(
    () -> orderService.create(command));
```

If a tag is only known after the operation completes, you can use `Timer.Sample` to select the target timer when stopping the measurement:

```java
Timer successTimer = Timer.builder("orders.create.duration")
    .tag("result", "success")
    .register(registry);
Timer failureTimer = Timer.builder("orders.create.duration")
    .tag("result", "failure")
    .register(registry);

Timer.Sample sample = Timer.start(registry);
try {
    Order order = orderService.create(command);
    sample.stop(successTimer);
    return order;
} catch (RuntimeException exception) {
    sample.stop(failureTimer);
    throw exception;
}
```

The two timers have the same name but differ in the `result` tag, so they are two separate meters. In a real application, register them once during bean initialization rather than creating new builders on every request.

## 4. Creating a DistributionSummary

`DistributionSummary` measures the distribution of a non-time quantity, such as payload size, number of items in a batch, or bytes processed. For simple cases:

```java
DistributionSummary payloadSize = registry.summary(
    "orders.payload.size",
    "format", "json");

payloadSize.record(payload.length);
```

When a unit and histogram are needed, use a builder:

```java
DistributionSummary payloadSize =
    DistributionSummary.builder("orders.payload.size")
        .description("Size of an order payload")
        .baseUnit("bytes")
        .tag("format", "json")
        .publishPercentileHistogram()
        .register(registry);
```

Then call `record(...)` with the value to observe:

```java
payloadSize.record(payload.length);
```

`Timer` and `DistributionSummary` both support distribution statistics, but they serve different meanings: a timer measures time and normalizes time units; a summary records numeric values supplied by the application. Choosing the right type helps the backend and readers interpret the numbers accurately.

## 5. Creating a Gauge

`Gauge` observes the current value of an object. A convenience method can register an object together with a value-reading function:

```java
AtomicInteger pendingOrders = new AtomicInteger();

registry.gauge(
    "orders.queue.depth",
    pendingOrders,
    AtomicInteger::get);

pendingOrders.addAndGet(4);
```

`registry.gauge(...)` returns the passed-in state object so you can continue using that object; the metric is registered in the registry. When the registry collects metrics, Micrometer invokes the reader function to obtain the current value. With this convenience method, keep a strong reference to `pendingOrders` in the bean or component managing the queue.

A builder is useful when a description is needed or when you want to express the gauge configuration explicitly:

```java
Gauge.builder(
        "orders.queue.depth",
        pendingOrders,
        AtomicInteger::get)
    .description("Number of orders waiting to be processed")
    .register(registry);
```

A gauge does not accumulate every change in value. If a queue grows from 2 to 5 and then drops to 3, the gauge reflects the current value when read; it does not record the sequence of 2, 5, and 3. To measure how many events occurred, use a counter; to record the distribution of values per operation, consider `DistributionSummary`.

Some gauges hold a weak reference to the observed object. If the object is reclaimed by the garbage collector, the gauge may no longer have a valid value. Therefore, objects such as queues, collections, or atomic state must have a sufficiently long lifecycle and be managed by a long-lived bean.

## 6. Combined Example in a Spring Bean

The following example centralizes meter declarations in the constructor and keeps references to use in business methods:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

@Component
public class CheckoutMetrics {
    private final Counter ordersCreated;
    private final Timer createDuration;
    private final DistributionSummary payloadSize;
    private final AtomicInteger pendingOrders = new AtomicInteger();

    public CheckoutMetrics(MeterRegistry registry) {
        this.ordersCreated = registry.counter(
            "orders.created", "channel", "web");

        this.createDuration = Timer.builder("orders.create.duration")
            .description("Time spent creating an order")
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
            .register(registry);

        this.payloadSize = DistributionSummary.builder("orders.payload.size")
            .description("Size of an order payload")
            .baseUnit("bytes")
            .tag("format", "json")
            .register(registry);

        Gauge.builder(
                "orders.queue.depth",
                pendingOrders,
                AtomicInteger::get)
            .description("Number of orders waiting to be processed")
            .register(registry);
    }

    public void orderCreated() {
        ordersCreated.increment();
    }

    public <T> T recordCreate(Supplier<T> operation) {
        return createDuration.record(operation);
    }

    public void recordPayload(byte[] payload) {
        payloadSize.record(payload.length);
    }

    public void setPendingOrders(int count) {
        pendingOrders.set(count);
    }
}
```

In this bean, the counter and summary are created with convenience methods or builders matching the need; the timer is configured with a histogram and SLOs via a builder; the gauge observes `pendingOrders`, which is a field living with the bean. Each meter has a distinct measurement responsibility and is registered once in the constructor.

## 7. Names, Tags, and Units Must Be Consistent

Regardless of how they are created, meters still need stable names, low-cardinality tags, and appropriate units. For example, the names `orders.created`, `orders.create.duration`, and `orders.payload.size` describe three different quantities. A `channel=web` tag can be useful if the number of channels is bounded; `orderId` or `userId` are usually unsuitable because each value can create a new time series.

Builders do not automatically reduce cardinality. If a builder registers meters with a tag containing a unique ID per request, the application will still produce a huge number of meters. Control tag value sets at the meter creation site and normalize HTTP routes into route patterns.

For meters with units, declare an appropriate base unit when supported by the builder and record values in the same unit. For example, if payload is recorded in bytes, set `baseUnit("bytes")`; `Timer` durations are handled by Micrometer in time units and backends may export them in seconds. Do not mix milliseconds and seconds in the same meter.

## 8. Testing Both Ways to Create Meters

`SimpleMeterRegistry` lets you verify that a convenience method and a builder registering the same identity will return the same meter:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

class MeterCreationTest {
    @Test
    void convenienceMethodAndBuilderReuseSameCounter() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter fromRegistry = registry.counter(
            "orders.created", "channel", "web");
        Counter fromBuilder = Counter.builder("orders.created")
            .tag("channel", "web")
            .register(registry);

        assertSame(fromRegistry, fromBuilder);

        fromRegistry.increment();
        assertEquals(1.0, fromBuilder.count());
    }
}
```

The test confirms that the two APIs sharing the same registry and identity reuse the meter. Other tests can verify that different tags create different meters, timers record counts and durations, summaries record values, and gauges read the current state. Tests with `SimpleMeterRegistry` do not replace backend endpoint integration tests; if you need to confirm histograms or export formatting, inspect the corresponding registry/exporter.

## 9. Common Mistakes

| Symptom | Causes to Check |
| --- | --- |
| Meter missing from export endpoint | Meter was registered in a different registry than the one the exporter uses; meter was rejected by a filter; code has not reached the registration point |
| Builder does not enable histogram as expected | A meter with the same name/tags was already registered earlier with different configuration; the backend does not support that statistic type; configuration was placed on the wrong registry |
| Two components update the same counter | They registered the same name/tags in the same registry and are sharing the meter; check whether summing them makes semantic sense |
| Gauge returns `NaN` or stays unchanged | Observed object was garbage collected, observed object is not being updated, or the reader function returns an invalid value |
| Series count grows rapidly | Tags have unbounded values such as IDs, raw URLs, or user data |
| Timer and summary show confusing numbers | Wrong meter type chosen or values recorded without matching units/meaning |

When unsure which API to use, start with the operational question: do you need to count events, observe current state, measure duration, or record the distribution of a quantity? Once the right meter type is chosen, use convenience methods for simple configuration and builders when descriptions or statistical tuning are needed.

## 10. Principles to Apply

`MeterRegistry` convenience methods make creating meters fast and readable for common cases. Builders provide a place to declare details when description, base unit, histograms, percentiles, or SLOs are required. Both register into the registry and follow the same reuse rules by name and tags.

Register meters once in a long-lived bean, hold references to record repeatedly, inject a shared registry, and define tags with controlled cardinality. For Gauges, keep the observed object alive long enough and update that object directly. Organizing instrumentation this way keeps numbers semantically consistent from the moment the application records them until the monitoring backend reads and analyzes them.
