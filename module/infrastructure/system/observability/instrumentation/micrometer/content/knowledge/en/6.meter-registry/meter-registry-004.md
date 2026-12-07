# SimpleMeterRegistry for Observing Values in Memory

`SimpleMeterRegistry` is a Micrometer `MeterRegistry` implementation that stores measurements in the process's memory. An application can register counters, gauges, timers, and distribution summaries, update them as business logic runs, and read their values back directly in Java. This registry is suitable for small examples, local diagnostics, and is especially useful in instrumentation unit tests.

Because data resides only in process memory, `SimpleMeterRegistry` does not automatically send metrics to Prometheus, Datadog, or any remote monitoring system. When the process stops or a new registry is created, the values accumulated in the old registry are gone. In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, it helps verify meter usage before verifying export with a real backend registry.

## 1. Creating and Using SimpleMeterRegistry

The `SimpleMeterRegistry` class lives in the `io.micrometer.core.instrument.simple` package. In standalone Java, Micrometer Core must be on the classpath. In Spring Boot applications, Micrometer Core is usually already included via Actuator or the corresponding Micrometer dependency.

Creating the registry directly:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();
```

Then register a meter and update it:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter created = Counter.builder("orders.created")
        .description("Number of created orders")
        .tag("channel", "web")
        .register(registry);

created.increment();
created.increment(2.0);

double total = registry.get("orders.created")
        .tag("channel", "web")
        .counter()
        .count();

System.out.println(total); // 3.0
```

The registry identifies a meter by its name and tag set; type, base unit, and description describe how the meter behaves. When a builder re-registers the same meter ID with compatible configuration, Micrometer returns the already registered meter instead of creating an independent measurement series on every call. Thus, increments on the same meter ID accumulate into the same value in that registry. Do not register the same name and tag set with conflicting types.

In the example above, `registry.get(...).tag(...).counter()` retrieves an existing meter and reads its count. You can use `registry.find(...)` when looking up a meter that might not exist:

```java
Counter found = registry.find("orders.created")
        .tag("channel", "web")
        .counter();

if (found != null) {
    System.out.println(found.count());
}
```

`find` returns `null` if no matching meter exists. Use it when checking existence without wanting to create a new meter just to read it.

## 2. Observing Different Meter Types

`SimpleMeterRegistry` supports standard Micrometer meters. After recording, you can read values using the corresponding API.

### Counter: Counting Events

A Counter represents a monotonically increasing value, such as the number of successfully created orders:

```java
Counter ordersCreated = Counter.builder("orders.created")
        .tag("channel", "web")
        .register(registry);

ordersCreated.increment();
ordersCreated.increment(3.0);

double count = registry.get("orders.created")
        .tag("channel", "web")
        .counter()
        .count();
```

The `count` value equals the total increments since the meter was created in the registry. A Counter is not a place to store a current quantity that can both increase and decrease; for current state such as the number of pending tasks, use a gauge.

### Gauge: Reading Current State

A Gauge retrieves its value from a tracked object. Here is an example using `AtomicInteger` to represent the number of active workers:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger activeWorkers = new AtomicInteger(2);

Gauge.builder("worker.active", activeWorkers, AtomicInteger::get)
        .register(registry);

activeWorkers.set(5);

double active = registry.get("worker.active")
        .gauge()
        .value();
```

A Gauge reads the value at the time `value()` is called, so the result reflects the latest state provided by the object. Micrometer typically holds a weak reference to the object tracked by a gauge. The application must maintain a strong reference to that object for as long as observation is needed; if the object is reclaimed by the garbage collector, the gauge may no longer be able to read a useful value.

In real applications, the tracked object is typically a field with an appropriate lifecycle, such as a queue or a state counter managed by a component. Avoid creating a temporary object solely to register a gauge and then letting it lose its reference immediately afterward.

### Timer: Measuring Duration

A Timer records the number of executions and total elapsed time. With `SimpleMeterRegistry`, you can read the count and accumulated total duration:

```java
import java.util.concurrent.TimeUnit;

Timer processing = Timer.builder("orders.processing")
        .register(registry);

processing.record(25, TimeUnit.MILLISECONDS);
processing.record(40, TimeUnit.MILLISECONDS);

Timer recorded = registry.get("orders.processing").timer();

long count = recorded.count();
double totalMillis = recorded.totalTime(TimeUnit.MILLISECONDS);
```

After two recordings, `count` is 2 and `totalMillis` is approximately 65.0. Durations are stored internally at the clock's resolution and converted when read with the requested `TimeUnit`. In business code, prefer `Timer.record(...)` or `Timer.Sample` to measure the exact work segment to observe.

### DistributionSummary: Measuring Numeric Distributions

A distribution summary fits non-time numeric quantities, such as payload size or the number of records in a batch:

```java
DistributionSummary payloadSize = DistributionSummary.builder("payload.size")
        .baseUnit("bytes")
        .register(registry);

payloadSize.record(512.0);
payloadSize.record(1024.0);

DistributionSummary recorded = registry.get("payload.size").summary();

long count = recorded.count();
double totalBytes = recorded.totalAmount();
```

After two recordings, `count` is 2 and `totalBytes` is 1536.0. `baseUnit` describes the unit so readers understand the measurement; it does not alter the meaning of the values the application passes to `record`.

## 3. Complete Example Observing Multiple Meters

The following example registers a counter, gauge, timer, and distribution summary on the same registry. Using the same registry allows observing the meters as a single in-memory dataset:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class InMemoryMetricsExample {
    public static void main(String[] args) {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Counter orders = Counter.builder("orders.created")
                    .tag("channel", "web")
                    .register(registry);
            orders.increment(3.0);

            AtomicInteger activeWorkers = new AtomicInteger(4);
            Gauge.builder("worker.active", activeWorkers, AtomicInteger::get)
                    .register(registry);

            Timer processing = Timer.builder("orders.processing")
                    .register(registry);
            processing.record(25, TimeUnit.MILLISECONDS);
            processing.record(40, TimeUnit.MILLISECONDS);

            DistributionSummary payload = DistributionSummary
                    .builder("payload.size")
                    .baseUnit("bytes")
                    .register(registry);
            payload.record(512.0);
            payload.record(1024.0);

            System.out.println("orders=" + registry.get("orders.created")
                    .tag("channel", "web").counter().count());
            System.out.println("workers=" + registry.get("worker.active")
                    .gauge().value());
            System.out.println("processing.count=" + registry
                    .get("orders.processing").timer().count());
            System.out.println("processing.total.ms=" + registry
                    .get("orders.processing").timer()
                    .totalTime(TimeUnit.MILLISECONDS));
            System.out.println("payload.count=" + registry
                    .get("payload.size").summary().count());
            System.out.println("payload.total=" + registry
                    .get("payload.size").summary().totalAmount());
        }
    }
}
```

The expected numeric output is `orders=3.0`, `workers=4.0`, `processing.count=2`, `processing.total.ms` approximately `65.0`, `payload.count=2`, and `payload.total=1536.0`. Timer values may have slight variance due to timing methods and clock resolution.

`try`-with-resources closes the registry when the example finishes. In long-running applications, the registry is typically managed according to the lifecycle of the application or dependency injection container. Do not create a new registry for every request or business invocation, as meters will scatter across separate registries and values will no longer accumulate as intended.

## 4. Using SimpleMeterRegistry in Unit Tests

A key advantage of `SimpleMeterRegistry` is testing instrumentation without starting Prometheus or a monitoring system. Each test can create its own registry, invoke the component under test, and assert against the meters after execution.

Example component recording orders:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public class OrderMetrics {
    private final Counter created;

    public OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("orders.created")
                .tag("channel", "web")
                .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }
}
```

Unit test using the in-memory registry:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderMetricsTest {
    @Test
    void incrementsCreatedCounter() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            OrderMetrics metrics = new OrderMetrics(registry);

            metrics.recordCreated();
            metrics.recordCreated();

            double count = registry.get("orders.created")
                    .tag("channel", "web")
                    .counter()
                    .count();

            assertEquals(2.0, count);
        }
    }
}
```

This test verifies that the component incremented the right counter and registered the meter with the expected tag. It requires no network, metrics backend, or export configuration. A similar approach can verify that timers are recorded the right number of times, summaries receive the expected total, and gauges read the latest state.

Each test should have its own registry so data does not leak between tests. If a shared static registry is used, counters can continue increasing from previous tests, making results order-dependent. Closing the registry after the test also helps release resources tied to the registry lifecycle.

## 5. Observing Meters by Name and Tags

A meter's name together with its tags forms the identity used to distinguish measurement series. For example, two `orders.created` counters with tags `channel=web` and `channel=mobile` are two different meter IDs in the same registry.

```java
Counter.builder("orders.created")
        .tag("channel", "web")
        .register(registry)
        .increment(2.0);

Counter.builder("orders.created")
        .tag("channel", "mobile")
        .register(registry)
        .increment(5.0);

double web = registry.get("orders.created")
        .tag("channel", "web").counter().count();
double mobile = registry.get("orders.created")
        .tag("channel", "mobile").counter().count();
```

You can iterate over registered meters to inspect their structure:

```java
registry.getMeters().forEach(meter -> {
    System.out.println(meter.getId().getName());
    System.out.println(meter.getId().getType());
    System.out.println(meter.getId().getTags());
});
```

Do not create tags from nearly unique values such as order ID, user ID, request ID, or email. Even though `SimpleMeterRegistry` can hold meters with many different tags, that does not mean such a design is safe when moving to a real monitoring system. High cardinality increases the number of data series and storage cost in the backend. Use tags with a finite, stable set of values.

## 6. SimpleMeterRegistry and Export Registries

`MeterRegistry` implementations share the same recording API but differ in how they manage and export data.

| Registry | Purpose | Characteristics |
| --- | --- | --- |
| `SimpleMeterRegistry` | Examples, testing, and local observation | Stores measurements in process memory; does not auto-export to remote backends |
| `PrometheusMeterRegistry` | Exposing metrics for Prometheus scraping | Converts meters into Prometheus exposition format |
| `OtlpMeterRegistry` | Sending metrics over OpenTelemetry Protocol | Exports according to OTLP configuration and receiving endpoint |
| `StatsdMeterRegistry` | Sending metrics over StatsD | Converts meters into StatsD protocol messages |

If a Spring Boot application needs Prometheus, declare the Prometheus registry and configure the Actuator endpoint. `SimpleMeterRegistry` does not replace that registry adapter. If you need to test exporting, use an integration test with the actual registry adapter or inspect the export endpoint in a test environment.

In a unit test, you can inject `SimpleMeterRegistry` directly into the component under test because the constructor accepts the `MeterRegistry` abstraction. At runtime, Spring can inject the registry provided by auto-configuration. Writing code this way keeps the component decoupled from concrete classes such as `SimpleMeterRegistry` or `PrometheusMeterRegistry`.

## 7. Limitations to Understand When Reading In-Memory Measurements

`SimpleMeterRegistry` is suitable for answering: "In this process and this registry, what values are the meters currently recording?" It does not represent the entire distributed system.

Several important limitations:

- **Single-process scope:** the registry only sees measurements recorded into that specific instance. Multiple JVMs or replicas do not automatically share data.
- **Not persistent:** when the process terminates or the registry is discarded, in-memory data is lost.
- **No automatic export:** the registry does not push data to a backend and does not provide Prometheus exposition format merely because meters were registered.
- **Does not replace integration tests:** it verifies instrumentation behavior, but not scraping, authentication, networking, export format, or backend queries.
- **Point-in-time values:** gauges read current state; timers and summaries reflect recordings that occurred over the meter's lifetime.

Therefore, do not use metrics from one `SimpleMeterRegistry` in a single replica to conclude total traffic or overall state for the entire cluster. For that purpose, export metrics from each instance and aggregate them in the monitoring backend.

## 8. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Creating `SimpleMeterRegistry` per request | Each registry holds only a fragment of data, with no aggregated totals | Use a single registry with a lifecycle matching the application or test |
| Using Simple registry and waiting for Prometheus to scrape | No Prometheus exposition endpoint exists from this registry | Use the Prometheus registry for the export path |
| Sharing a static registry across unit tests | Measurements accumulate and tests become order-dependent | Create a new registry per test and close it afterward |
| Registering a gauge with a temporary object | The object may be garbage collected; the gauge loses its data source | Keep a strong reference to the tracked object |
| Using a counter for values that rise and fall | Does not accurately represent current state | Use a gauge for values that can increase or decrease |
| Using tags with per-request unique values | Causes high cardinality when switching to a production registry | Normalize tags to a finite value set |
| Assuming Simple registry tests verify exported names | May miss naming convention or registry configuration issues | Add integration tests with the real registry adapter |

## 9. Practice Workflow

When using `SimpleMeterRegistry` to observe an instrumentation, follow these steps in order:

1. Create a `SimpleMeterRegistry` with a bounded lifecycle for the example or test.
2. Inject the registry into the component via the `MeterRegistry` type.
3. Register meters with canonical names, types, and meaningful tags.
4. Run the business operation or test to update the meters.
5. Read back the counter, gauge, timer, or summary via the corresponding API.
6. Verify values, types, and tags; ensure objects tracked by gauges remain referenced.
7. Close the registry when the test or example finishes.
8. If targeting production operation, re-verify the same instrumentation with the real registry adapter and backend.

`SimpleMeterRegistry` provides a straightforward way to see the effect of instrumentation directly in memory. Use it to develop and test recording logic; use the appropriate registry adapter to publish metrics to the monitoring system. Separating these two goals keeps unit tests fast and repeatable while ensuring the export path is verified at the integration level.
