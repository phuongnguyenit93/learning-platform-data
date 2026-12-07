# How Repeated Registrations with the Same Name and Tags Reuse a Meter

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Micrometer helps Java applications record counters, gauges, timers, and distribution summaries through a unified API. For metrics to be aggregatable and analyzable, applications must register meters with stable names and tags. When multiple components within the same application register the same meter again, `MeterRegistry` has a mechanism to identify and reuse the existing meter.

This lesson explains how Micrometer identifies a meter, what happens on repeated registrations, cases that create separate meters, meter-type conflicts, and caveats with `Gauge`. The examples use the Micrometer Core API and `SimpleMeterRegistry` to illustrate behavior within a single registry.

## 1. Meters Are Identified by Name and Tags

Within a `MeterRegistry`, a meter's identity is based on its name and its tag set. You can think of a meter as a named measurement series sliced into analytical dimensions by tag key/value pairs.

For example, the following two calls register the same meter:

```java
Counter first = registry.counter(
    "orders.created",
    "channel", "web");

Counter second = registry.counter(
    "orders.created",
    "channel", "web");
```

Because both have the name `orders.created` and the tag `channel=web`, the registry finds the already registered meter and returns that exact meter. `first` and `second` reference the same `Counter` object; they are not two independent counters.

```java
first.increment();
second.increment();

System.out.println(first.count());  // 2.0
System.out.println(second.count()); // 2.0
```

The second registration does not reset the counter to 0 and does not create a separate series. Both variables update the single counter managed by the registry.

| Registration Call | Result in the Same Registry |
| --- | --- |
| Same name, same tag keys/values | Reuses the existing meter |
| Same name, different tag value | Creates a meter with a different identity |
| Same name, extra or missing tag | Creates a meter with a different identity |
| Different name, same tags | Creates a meter with a different identity |
| Same name and tags, different meter type | Meter type conflict; cannot share one identity across two types |

The order in which tags are passed does not distinguish identities. What must stay consistent is the set of tag key/value pairs. For example, `channel=web` and `region=apac` describe the same set of dimensions regardless of the order in which the pairs are passed.

## 2. Same Name with Different Tags Creates Different Measurement Series

Tags are analytical dimensions of a meter. When a tag value changes, Micrometer treats it as a different identity. This enables analyzing order counts by channel:

```java
Counter webCounter = registry.counter(
    "orders.created", "channel", "web");
Counter mobileCounter = registry.counter(
    "orders.created", "channel", "mobile");

webCounter.increment(3);
mobileCounter.increment(5);
```

Both meters share the name `orders.created`, but have tags `channel=web` and `channel=mobile`, respectively. They maintain separate counts. In a time-series backend such as Prometheus, they are typically represented as two series with the same metric name but different labels.

Tags should have a finite value set and clear analytical meaning. Values such as `channel`, `payment_method`, and `result` can be suitable if bounded to a known list. Values that change nearly on every request—such as `orderId`, `userId`, email, trace ID, raw URL, or timestamp—create a huge number of distinct identities.

For example, if each order uses an `orderId` as a tag, each ID creates a separate meter. The number of meters and time series can grow continuously, increasing memory usage, storage capacity, and query costs. Use tags to describe aggregatable groups; use logs or traces to look up a specific order or request.

## 3. Reuse Mechanism in MeterRegistry

Convenience methods on the registry such as `counter(...)`, `timer(...)`, or `summary(...)` look up or register a meter by identity. Builders also end by registering into the registry:

```java
Counter counter = Counter.builder("orders.created")
    .description("Number of orders created")
    .tag("channel", "web")
    .register(registry);

Timer timer = Timer.builder("orders.create.duration")
    .description("Time spent creating an order")
    .tag("result", "success")
    .register(registry);
```

When a meter with the same identity and same type already exists, calling `register(registry)` returns the existing meter. This behavior also applies when two different beans share one Spring Boot-managed `MeterRegistry` and register with the exact same name and tags.

The scope of reuse is per registry. Two different `SimpleMeterRegistry` instances maintain independent sets of meters and measurements. Similarly, two application processes have their own registries; monitoring systems typically aggregate series across instances based on deployment environment labels.

Therefore, let components within the same application receive the shared `MeterRegistry` via dependency injection. Do not instantiate a new registry inside a controller, service, or on every request. Creating a separate registry isolates meters from the registry that the exporter reads.

## 4. Register Once, Keep a Reference to Record Many Times

The registry can return an existing meter even if code calls the registration method repeatedly. However, on frequent execution paths, register the meter once during bean initialization and keep a reference for reuse. This clarifies where the metric is defined, avoids repeating configuration, and avoids looking up the registry on every operation.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class OrderMetrics {
    private final Counter createdFromWeb;
    private final Timer createTimer;

    public OrderMetrics(MeterRegistry registry) {
        this.createdFromWeb = Counter.builder("orders.created")
            .description("Number of orders created from web")
            .tag("channel", "web")
            .register(registry);

        this.createTimer = Timer.builder("orders.create.duration")
            .description("Time spent creating an order")
            .register(registry);
    }

    public void orderCreatedFromWeb() {
        createdFromWeb.increment();
    }

    public <T> T recordCreate(Supplier<T> operation) {
        return createTimer.record(operation);
    }
}
```

In this example, the constructor registers two meters when Spring creates the `OrderMetrics` bean. Each time order creation succeeds, the application calls `orderCreatedFromWeb()` to increment the counter; `recordCreate(...)` records duration into the registered timer. Subsequent recordings update the existing meters.

If multiple beans register the same meter, they can still receive the same object. Even so, standardize the name, tags, unit, and metric meaning in one easy-to-find location. Two pieces of code accidentally sharing a name/tags for two different concepts will cause measurements to be added together—a bug that is very hard to spot just by looking at dashboards.

## 5. Meter Type Must Also Be Consistent

Name and tags determine identity. Meter type determines how measurements are recorded and interpreted. Therefore, the same name and tags must be used for the same meter type.

For example, the following code creates a conflict:

```java
Counter databaseCalls = registry.counter(
    "database.operation", "system", "orders");

// Same name and tags, but requests a Timer type.
Timer databaseLatency = registry.timer(
    "database.operation", "system", "orders");
```

The second call cannot turn the existing counter into a timer. The registry detects the same identity with a different meter type and throws a registration error (typically `IllegalArgumentException`). Do not share name/tags across `Counter`, `Timer`, `Gauge`, or `DistributionSummary` if they represent different measurements.

Choose names that accurately describe the quantity and meter type from the start:

| Purpose | Example Name | Appropriate Type |
| --- | --- | --- |
| Count created orders | `orders.created` | `Counter` |
| Measure order creation time | `orders.create.duration` | `Timer` |
| Observe pending orders count | `orders.queue.depth` | `Gauge` |
| Measure order payload size | `orders.payload.size` | `DistributionSummary` |

Different names help readers understand measurement semantics and prevent conflicts when multiple components register meters.

## 6. Configuration Happens on the First Registration

Builders allow declaring description, base unit, and distribution settings such as histograms, percentiles, or SLOs. These settings describe how the meter is exported and summarized. They are not tag dimensions that create a parallel meter.

For example, the following two snippets use the same name and tags but declare different histogram settings:

```java
Timer first = Timer.builder("orders.create.duration")
    .tag("result", "success")
    .publishPercentileHistogram()
    .register(registry);

Timer second = Timer.builder("orders.create.duration")
    .tag("result", "success")
    .register(registry);
```

`second` receives the already registered timer. The second call neither creates a second timer nor replaces the histogram configuration of the existing meter. Therefore, define meter configuration consistently at initialization before other components begin using it.

The same applies to description and base unit: repeated registration is not a mechanism for updating metadata of an already created meter. Avoid having different beans declare the same name/tags with conflicting descriptions or distribution settings.

## 7. Special Case of Gauge

`Gauge` differs from counter and timer in that it observes the current value of an object. It does not accumulate event occurrences. When the registry collects metrics, the gauge's reader function is invoked to retrieve the latest value.

```java
import io.micrometer.core.instrument.Gauge;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger pendingOrders = new AtomicInteger();

Gauge.builder("orders.queue.depth", pendingOrders, AtomicInteger::get)
    .description("Number of orders waiting to be processed")
    .register(registry);

pendingOrders.incrementAndGet();
pendingOrders.addAndGet(2);
```

The gauge observes `pendingOrders`; the value will be 3 when the registry reads it after the updates above. The application mutates the observed object, while the registry only reads its value when exporting metrics.

An important caveat: if you re-register with the same name/tags using a different object, the registry returns the existing gauge. The old gauge continues observing the object passed during the first registration; the new object does not automatically replace the data source.

```java
AtomicInteger firstQueue = new AtomicInteger(2);
AtomicInteger secondQueue = new AtomicInteger(9);

Gauge firstGauge = Gauge.builder(
        "orders.queue.depth", firstQueue, AtomicInteger::get)
    .register(registry);

Gauge secondGauge = Gauge.builder(
        "orders.queue.depth", secondQueue, AtomicInteger::get)
    .register(registry);
```

Both calls have the same identity. `secondGauge` points to the already registered gauge; that gauge still observes `firstQueue`. Therefore, do not use repeated registration to switch a gauge from one collection or object to another. Keep one long-lived object and update that object itself.

Some gauges hold weak references to the observed object. If the object has no strong references elsewhere, the garbage collector may reclaim it and the gauge may return `NaN`. Keep collections, queues, or atomic values in a long-lived bean; only use strong-reference options after considering the object's lifecycle and memory footprint.

## 8. Filters Can Alter Identity

`MeterFilter` allows denying meters, renaming them, adding/removing tags, or configuring statistics before the meter is registered. Consequently, the final identity in the registry can differ from the original name/tags passed in by code.

For example, a filter that normalizes names or drops a tag can cause two originally distinct calls to end up with the same identity after the filter is applied. In that case, they can share the same meter. Conversely, a filter can deny registration so the meter does not appear in the registry.

```java
import io.micrometer.core.instrument.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsConfiguration {

@Bean
MeterFilter commonPrefix() {
    return MeterFilter.renameTag(
        "orders.created",
        "source",
        "channel");
}
}
```

This example illustrates normalizing a tag key. When using filters in a real application, inspect the transformed keys/values carefully to avoid accidentally merging two distinct analytical dimensions. Filter configuration should be set up early and consistently before meters are registered.

## 9. Testing Repeated Registration Behavior

`SimpleMeterRegistry` is well suited for testing registration logic without connecting to a metrics backend. Tests can verify that two registrations with the same identity return the same meter, counts accumulate, and different tags create separate meters.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertSame;

class MeterIdentityTest {
    @Test
    void reusesMeterWithSameNameAndTags() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter first = registry.counter(
            "orders.created", "channel", "web");
        Counter second = registry.counter(
            "orders.created", "channel", "web");

        assertSame(first, second);

        first.increment();
        second.increment();

        assertEquals(2.0, first.count());
    }

    @Test
    void createsDifferentMeterWhenTagValueChanges() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter web = registry.counter(
            "orders.created", "channel", "web");
        Counter mobile = registry.counter(
            "orders.created", "channel", "mobile");

        assertNotSame(web, mobile);

        web.increment(2);
        mobile.increment(4);

        assertEquals(2.0, web.count());
        assertEquals(4.0, mobile.count());
    }
}
```

The two tests above demonstrate the core identity behavior. You can add tests for registering a different meter type with the same name/tags and for re-registering a Gauge with a different object. At the integration level, check the application's metrics endpoint to confirm the actual names and tags after `MeterFilter` rules have been applied.

## 10. Practical Guidelines

When designing instrumentation, standardize meter names and tag sets before multiple components use them. Each name/tag combination should represent exactly one meaning and one meter type. Register meters in constructors or bean configurations, retain references to record on hot execution paths, and let Spring Boot provide the shared registry.

When reading measurements, remember that repeated registrations with the same name/tags in the same registry share a single meter and accumulate recordings. Different tags create different measurement series; different registries hold independent data. For `Gauge`, the object observed on first registration must have a sufficiently long lifecycle. These principles keep metrics stable, readable, and bounded in cardinality as the application grows.
