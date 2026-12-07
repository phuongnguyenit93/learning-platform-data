# Reusing Meters in Object Fields and Reducing Repeated Builder Creation

In Micrometer, a meter should be registered once and then reused throughout the lifecycle of the component recording the metrics. The common pattern in Spring applications is to inject `MeterRegistry`, create the meter in the constructor, and store the reference in a `final` field. Business methods simply call `increment()`, `record()`, or `record(value)` on the existing meter.

This approach keeps names and tags declared in one central place, avoids creating builders and looking up the registry repeatedly on the hot path, and clarifies the instrumentation lifecycle. The registry still identifies meters by name and tag set; if multiple components register the same identity in one registry, they can share that meter.

## 1. Builder and meter are two distinct objects

`Counter.builder(...)`, `Timer.builder(...)`, and `DistributionSummary.builder(...)` create a builder to describe a meter. When `register(registry)` is called, the builder registers the meter in the registry and returns the corresponding meter object.

```java
Counter counter = Counter.builder("shop.orders.created")
        .description("Number of successfully created orders")
        .register(registry);
```

After registration, the application should keep `counter` and update it when events occur. There is no need to create a new builder every time the counter is incremented:

```java
// Recommended: register once, reuse many times.
private final Counter ordersCreated;

public OrderMetrics(MeterRegistry registry) {
    this.ordersCreated = Counter.builder("shop.orders.created")
            .register(registry);
}

public void recordCreated() {
    ordersCreated.increment();
}
```

The builder is a temporary configuration object; the meter is the object managed by the registry and used to record measurements. Storing the meter in a field makes it clear that the component uses an already-registered measurement.

## 2. Registering meters in the constructor and storing them in final fields

Example of a component managing a counter and timer for an order workflow:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter ordersCreated;
    private final Timer orderProcessing;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("shop.orders.created")
                .description("Number of successfully created orders")
                .register(registry);

        this.orderProcessing = Timer.builder("shop.orders.processing")
                .description("Time spent processing an order")
                .register(registry);
    }

    public void recordCreated() {
        ordersCreated.increment();
    }

    public <T> T recordProcessing(Supplier<T> operation) {
        return orderProcessing.record(operation);
    }

    public void recordExternalDuration(long duration, TimeUnit unit) {
        orderProcessing.record(duration, unit);
    }
}
```

Spring creates the `OrderMetrics` bean, passes the registry into the constructor, and the component registers both meters during initialization. Subsequent calls only use the existing fields.

Declaring fields as `final` ensures the meter reference cannot be reassigned to another object after the constructor completes. The meter itself can still change its recorded values via update methods; `final` only fixes the reference.

Constructor injection also makes the dependency explicit and lets unit tests pass a `SimpleMeterRegistry` directly without starting a Spring context.

## 3. Avoiding builder creation and meter lookups on the hot path

One pattern that works functionally but should not be used routinely is creating a builder on every processing call:

```java
public void recordCreated(MeterRegistry registry) {
    Counter.builder("shop.orders.created")
            .description("Number of successfully created orders")
            .register(registry)
            .increment();
}
```

On every call, the code creates a builder, sets metadata, invokes registration, and asks the registry to look up the meter by identity. The registry typically reuses an existing meter registered with the same name and tags in the same registry, so this snippet does not necessarily create a new time series each time. However, it still repeats unnecessary configuration and lookup work.

Recommended version:

```java
private final Counter ordersCreated;

public OrderMetrics(MeterRegistry registry) {
    this.ordersCreated = registry.counter("shop.orders.created");
}

public void recordCreated() {
    ordersCreated.increment();
}
```

`MeterRegistry.counter(name, tags...)` is a convenience API to find or create a counter by identity. Using this API in the constructor is fine; the key is keeping the result in a field rather than calling it again on every event.

Builders should not be treated as a massive cost in every case. Builders are usually lightweight; the actual benefit depends on call frequency, meter type, and registry implementation. The clearer benefit is code with stable meter identity, fewer repeated operations, and easier testing. If performance optimization is the primary goal, profile before and after the change.

## 4. A meter in a field does not mean each object has an independent meter

The registry identifies meters by name and tag set. If two objects both register `shop.orders.created` with the same tags in the same registry, the registry looks up the existing meter rather than creating an independent time series per object.

```java
OrderMetrics first = new OrderMetrics(registry);
OrderMetrics second = new OrderMetrics(registry);

first.recordCreated();
second.recordCreated();
```

If two components register the same identity, both references can update the same counter in the registry. The resulting count increases by two units in total.

This is appropriate when both objects are recording the same shared quantity. If you need to distinguish along a business dimension, use tags with a finite set of values, such as `channel=web` or `channel=mobile`. Do not add tags just to create separate meters per object unless there is an operational question that requires analyzing along that dimension.

### 4.1. Avoiding object-identifying tags

Do not use object ID, user ID, order ID, or request ID as tags to separate meters. If each object has its own tag value, the number of meters and time series can grow with the number of objects created.

If you want to distinguish by worker type, client type, or business group, normalize to a small list of values. Example:

```java
enum Channel {
    WEB,
    MOBILE,
    PARTNER,
    OTHER
}
```

Then register a meter for each valid value and reuse those meters.

## 5. Reusing meters for a finite tag set

When a component needs to record the same metric across a known set of tags, you can pre-register meters for all valid values and store them in a map. The following example uses `EnumMap` for sales channels:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;
import org.springframework.stereotype.Component;

enum Channel {
    WEB,
    MOBILE,
    PARTNER,
    OTHER
}

@Component
public class ChannelOrderMetrics {
    private final Map<Channel, Counter> ordersByChannel;

    public ChannelOrderMetrics(MeterRegistry registry) {
        EnumMap<Channel, Counter> meters = new EnumMap<>(Channel.class);

        for (Channel channel : Channel.values()) {
            meters.put(channel, Counter.builder("shop.orders.created")
                    .description("Number of successfully created orders")
                    .tag("channel", channel.name().toLowerCase(java.util.Locale.ROOT))
                    .register(registry));
        }

        this.ordersByChannel = Collections.unmodifiableMap(meters);
    }

    public void recordCreated(Channel channel) {
        ordersByChannel.get(channel).increment();
    }
}
```

The meters are registered when the bean initializes. The `recordCreated()` method simply looks up the map and increments the counter. Because `Channel` is an enum, the tag value set is finite and predictable.

### 5.1. Normalizing input before selecting a meter

If input data comes from a request or an external system, do not use unchecked strings directly as tags. Map them to an enum or a fixed set of values:

```java
private Channel normalizeChannel(String raw) {
    if (raw == null) {
        return Channel.OTHER;
    }

    switch (raw.trim().toLowerCase(java.util.Locale.ROOT)) {
        case "web":
            return Channel.WEB;
        case "mobile":
            return Channel.MOBILE;
        case "partner":
            return Channel.PARTNER;
        default:
            return Channel.OTHER;
    }
}
```

In the complete example, `OTHER` is the fallback group for unknown inputs. Choose a meaningful fallback value instead of merging unknown data into a valid channel.

Where strings are received from requests or external systems, call `recordCreated(normalizeChannel(rawChannel))` so only the normalized enum is passed into the meter map.

## 6. When the tag set cannot be pre-registered

Sometimes the tag set is only known at runtime yet still has a clear bound. You can use a meter cache with `ConcurrentHashMap.computeIfAbsent` to register a meter only the first time each value is encountered:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class PartnerMetrics {
    private final MeterRegistry registry;
    private final ConcurrentMap<String, Counter> counters =
            new ConcurrentHashMap<>();

    public PartnerMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordResponse(String partnerGroup) {
        String boundedGroup = normalizePartnerGroup(partnerGroup);
        Counter counter = counters.computeIfAbsent(boundedGroup, group ->
                Counter.builder("shop.partner.responses")
                        .tag("partner_group", group)
                        .register(registry));
        counter.increment();
    }

    private String normalizePartnerGroup(String raw) {
        if (raw == null) {
            return "other";
        }

        switch (raw) {
            case "tier-a":
            case "tier-b":
            case "tier-c":
                return raw;
            default:
                return "other";
        }
    }
}
```

`ConcurrentHashMap` allows threads requesting the same key to share the created result. Normalizing before `computeIfAbsent` guarantees the maximum number of keys is four in this example. If inputs are unbounded, the map can grow indefinitely and consume memory in the application itself; the registry can also end up creating too many meters.

When the list of values is known upfront, pre-registering with an enum or map is usually simpler. Only use a dynamic cache when there is a clear reason and a controlled cardinality bound.

## 7. Thread safety when reusing meters

Micrometer's standard meters are designed to be updated from multiple threads. You can hold a `Counter` or `Timer` in a `final` field of a singleton bean and call `increment()` or `record()` from multiple concurrent requests.

```java
@Component
public class MessageMetrics {
    private final Counter processed;

    public MessageMetrics(MeterRegistry registry) {
        this.processed = registry.counter("app.messages.processed");
    }

    public void recordProcessed() {
        processed.increment();
    }
}
```

A `final` field guarantees all threads see the safely initialized reference when the bean is published by Spring. Internal updates on standard meters also support concurrent usage. There is no need to create a separate meter per request to avoid contention.

If a meter is wrapped in a custom class or the data source of a `Gauge`/`FunctionCounter` is a mutable object, you must still ensure that data source is safe for concurrent reads and writes. A meter's thread safety does not automatically make every object referenced by the meter thread-safe.

## 8. Reusing Timer and DistributionSummary

The principle of holding meters in fields applies to every meter type. Example with `DistributionSummary`:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class PayloadMetrics {
    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary.builder("app.payload.size")
                .baseUnit("bytes")
                .description("Payload size in bytes")
                .register(registry);
    }

    public void recordPayloadSize(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("Payload size cannot be negative");
        }
        payloadSize.record(bytes);
    }
}
```

`DistributionSummary` is registered once. Each payload processing call simply records the value into the existing meter. In the same way, a `Timer` is kept in a field and reused for all operations belonging to the same metric/tag set.

Do not create a new builder just to change the measured value. The builder describes the meter; values are recorded using the meter's methods after registration.

## 9. Component and registry lifecycle

In Spring Boot, a `@Component` bean is typically a singleton in the application context by default. Therefore, meters stored in the component's fields live for the entire context lifecycle and can be reused across many requests.

If a component has prototype scope or is instantiated manually multiple times, each instance can run the constructor and re-register the meters. The registry still looks up by identity; the same name and tags can return the same meter, yet the builder and registration call are still repeated. Consider component scope and avoid creating new instrumentation objects per request unnecessarily.

Do not close the registry injected into a component. The registry is a resource managed by the application context or application-level configuration. The component owns only the references to the meters it uses.

With `Gauge`, keep the measured state object alive long enough because Micrometer typically holds a weak reference to the source object. Storing the meter in a field does not replace the requirement to keep the object read by the gauge alive.

## 10. Testing meter reuse

You can use `SimpleMeterRegistry` to verify that the component registers meters with the expected names and that calls update the same meter:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderMetricsTest {
    @Test
    void reusesRegisteredCounterAcrossCalls() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            OrderMetrics metrics = new OrderMetrics(registry);

            metrics.recordCreated();
            metrics.recordCreated();
            metrics.recordCreated();

            assertThat(registry.get("shop.orders.created")
                    .counter().count()).isEqualTo(3.0);
            assertThat(registry.getMeters()).hasSize(2);
        }
    }
}
```

In this example, `OrderMetrics` registers one counter and one timer. Three calls to `recordCreated()` only update the existing counter; the number of meters in the registry does not grow with the number of calls.

For components with tags, verify that the meter count matches the number of valid combinations, not the number of requests. If using a map cache, verify that invalid inputs are normalized to the fallback group and the key count does not exceed the limit.

## 11. Common mistakes

- **Creating builders inside every business method:** repeats configuration and registration/lookup operations on the hot path.
- **Not saving the meter returned from `register()`:** forces the component to look up the meter again when recording.
- **Confusing builders with meters:** builders are for configuration; meters are the objects used to update measurements.
- **Assuming every object gets an independent meter:** the same name and tags in the same registry can share a single meter.
- **Using object IDs as tags:** creates high cardinality and grows meter counts with the number of objects.
- **Unbounded tag caching:** both the map and the registry grow with every new value.
- **Creating instrumentation components per request:** repeats constructor execution and meter registration unnecessarily.
- **Using static meters bound to a registry:** can introduce hidden dependencies and leak state across application contexts or tests.
- **Assuming final fields solve all thread safety:** mutable data sources read by gauges or function meters still require proper synchronization.
- **Optimizing builders without measuring:** builders are usually lightweight; focus on consistency and only optimize deeply when profiling shows it is necessary.

## 12. Checklist for meter reuse

- [ ] Inject `MeterRegistry` via the constructor.
- [ ] Register meters in the constructor or a one-time bean initialization step.
- [ ] Store returned meters in `final` fields.
- [ ] Business methods only update registered meters.
- [ ] Use the same name and tag set for the same quantity.
- [ ] Use an enum or map for finite tag sets; normalize before lookup.
- [ ] Bound cardinality if meters must be cached by dynamic keys.
- [ ] Do not instantiate new instrumentation components per request.
- [ ] Do not close shared registries or hold unnecessary static references.
- [ ] Test meter counts and values after multiple updates.
- [ ] Profile before concluding repeated builders are a performance bottleneck.

Reusing meters in fields gives instrumentation a clear lifecycle and avoids repeating registration work on every execution. Have components initialize meters once, keep stable references, control tags, and only update measurements along business paths. This approach is both easier to maintain and helps eliminate unnecessary work on the hot path.
