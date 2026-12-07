# How MeterRegistry Holds Meters and Provides Measurement APIs

`MeterRegistry` is Micrometer's central management point for registering, looking up, and managing meters in an application. When a service needs to count events, measure durations, or read the current state, it uses the registry's API to create or retrieve the appropriate meter. The registry holds registered meters, applies global configuration, and connects them to the monitoring system's export mechanism.

You can think of the registry as a central manager for the application's measurements: business code describes the quantity to be measured; the registry manages meter identities and lifecycles; and the concrete registry decides how data is buffered or exported to a backend. Thanks to this abstraction, a service can use a stable Micrometer API while the application changes metrics backends.

## 1. Role of MeterRegistry

`MeterRegistry` is the central abstraction in Micrometer. It handles several responsibilities:

- Providing APIs to create and register Counter, Gauge, Timer, DistributionSummary, and other meter types.
- Managing registered meters in the registry by their identity.
- Combining name, tags, meter type, description, and base unit into meter metadata.
- Applying configuration such as common tags, naming conventions, and meter filters.
- Exposing measurements to the corresponding registry/exporter so the receiving system can collect them.
- Managing registry resources, such as closing components with connections or background threads when the application shuts down.

In a Spring Boot application, a service typically receives `MeterRegistry` via dependency injection. The service does not need to know how data is ultimately sent to Prometheus, OTLP, or another system. Backend configuration belongs to the application layer.

A registry can be created directly in a standalone Micrometer program or auto-configured by Spring Boot. In both cases, instrumentation code still uses the same core APIs.

## 2. Meter and Meter.Id

A meter is an object representing a measurement. Each meter has a `Meter.Id` identifier containing key information such as:

- **Name:** the logical name of the measurement, for example `orders.accepted`.
- **Tags:** key-value pairs used to categorize time series.
- **Type:** the meter type, such as Counter, Gauge, Timer, or DistributionSummary.
- **Base unit:** the base unit if applicable, for example bytes or seconds.
- **Description:** a description of what the measurement means.

Name and tags are the core elements that distinguish meters in a registry. For example, `orders.process` with `channel=web` and `orders.process` with `channel=mobile` are two different identities because their tag sets differ.

~~~java
Counter webOrders = Counter.builder("orders.accepted")
        .tag("channel", "web")
        .description("Number of accepted orders")
        .register(meterRegistry);

Counter mobileOrders = Counter.builder("orders.accepted")
        .tag("channel", "mobile")
        .description("Number of accepted orders")
        .register(meterRegistry);
~~~

The two Counters above share the same name but have two different tag sets. The backend can store them as two separate time series. This is how dimensions of the same quantity are represented.

When a meter with the same identity is registered again, the registry usually returns the already managed meter instead of creating another independent meter. Therefore, multiple components can obtain the same meter if they share the same registry, name, and tags. Make sure they agree on the meaning and meter type.

Do not use the same identity for measurements of different natures. For example, do not register a Counter and a Gauge with the same name and tag set and expect the registry to treat them as two different quantities. Meter type conflicts may be rejected upon registration. Choose a distinct name for each meaning.

## 3. Registering Meters via the Registry API

Micrometer provides two common ways to register meters:

1. Using a builder when you need to declare a description, base unit, tags, or custom configuration.
2. Using convenience methods on the registry when you only need quick registration with a name and tags.

### Counter

A Counter represents how many times an event occurs. Its value only increases:

~~~java
Counter accepted = meterRegistry.counter(
        "orders.accepted",
        "channel", "web"
);

accepted.increment();
accepted.increment(2.0);
~~~

You can use a builder when metadata is needed:

~~~java
Counter failed = Counter.builder("orders.failed")
        .description("Number of orders that failed processing")
        .tag("stage", "validation")
        .register(meterRegistry);
~~~

You should register the meter during component initialization or use a deliberate helper method, then reuse the Counter instance. There is no need to call the builder repeatedly inside a processing loop if the name and tags do not change.

### Gauge

A Gauge reads the current value from an object or an accessor function:

~~~java
AtomicInteger queueDepth = new AtomicInteger();

Gauge.builder("orders.queue.depth", queueDepth, AtomicInteger::get)
        .description("Current number of queued orders")
        .register(meterRegistry);
~~~

The registry samples the gauge value when collecting data. A Gauge is suitable for queue depth, number of open connections, or number of active tasks. It is not a cumulative event counter.

Micrometer Gauges typically hold a weak reference to the observed object. The application must keep a strong reference to that object for as long as measurement is needed. If the object is reclaimed by the garbage collector, the gauge may no longer have a useful value to read.

### Timer

A Timer measures duration and recording count:

~~~java
Timer authorization = Timer.builder("payment.authorization")
        .description("Time spent authorizing a payment")
        .register(meterRegistry);

PaymentResult result = authorization.record(
        () -> paymentGateway.authorize(command)
);
~~~

A Timer is suitable for request processing time, database queries, or external service calls. When you need statistics for both the count and total duration of the same operation, Timer already provides both.

### DistributionSummary

A DistributionSummary records the distribution of a non-time numeric quantity:

~~~java
DistributionSummary payloadSize =
        DistributionSummary.builder("http.request.payload.size")
                .description("HTTP request payload size")
                .baseUnit("bytes")
                .register(meterRegistry);

payloadSize.record(payload.length);
~~~

A Summary is suitable for payload size, number of elements processed per batch, or data volume. If histograms or percentiles are needed, configure them appropriately on the meter and the receiving registry.

## 4. How Does a Registry Manage Meters?

When an application registers a meter, the high-level processing flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[Service requests a meter] --> B[MeterRegistry receives name and tags]
    B --> C[Apply configuration and MeterFilter]
    C --> D{Does the identity already exist?}
    D -- Yes --> E[Retrieve registered meter]
    D -- No --> F[Create and register meter]
    E --> G[Service records measurements]
    F --> G
    G --> H[Concrete registry buffers or exports data]
    H --> I[Monitoring backend collects]
~~~

This flow avoids creating a separate measurement on every call for the same identity. The registry manages the set of registered meters, while operations like `increment()`, `record()`, or reading a Gauge update that meter's data.

For an identity with a stable name and tag set, the application should retain the meter reference and reuse it across processing calls. This keeps the code clean, avoids repeated lookup/registration overhead, and curbs uncontrolled dynamic tag creation.

Do not create names or tags containing request IDs, order IDs, or timestamps. Each combination of name and tags can become a separate time series; an unbounded number of identities will put heavy load on both the registry and the backend.

## 5. Common MeterRegistry Types

Micrometer provides several registry implementations for different purposes. Application code can depend on the `MeterRegistry` abstraction rather than depending directly on a concrete implementation.

| Registry | Purpose | Characteristics |
|---|---|---|
| `SimpleMeterRegistry` | Development and testing | Holds measurements in memory, does not automatically export to a backend |
| `PrometheusMeterRegistry` | Prometheus integration | Exposes data in Prometheus format for scraping |
| `CompositeMeterRegistry` | Combining multiple registries | Forwards meters to added child registries |
| Registries for other backends | Exporting data to the corresponding system | Each implementation applies its own format, naming convention, and export mechanism |

### SimpleMeterRegistry

SimpleMeterRegistry is useful when you want to inspect measurements without needing a metrics server:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter counter = registry.counter("demo.events");
counter.increment();

assertThat(counter.count()).isEqualTo(1.0);
~~~

This registry stores measurements in the process's memory. When the application terminates, data is not automatically sent to a monitoring system. Therefore, it is suitable for unit tests or small examples, not as a replacement for an exporting registry in an operational environment.

### Backend-Specific Registries

A registry such as PrometheusMeterRegistry knows how to represent meters in a format Prometheus can scrape. Other registries may push data periodically, send over a protocol, or expose their own endpoints.

Services should use the common API to register meters. Registry configuration, exporter dependencies, endpoints, and connection details are managed at the application layer or in Spring Boot configuration.

### CompositeMeterRegistry

CompositeMeterRegistry allows combining multiple registries:

~~~java
CompositeMeterRegistry composite = new CompositeMeterRegistry();
composite.add(prometheusRegistry);
composite.add(otherRegistry);

Counter counter = composite.counter("orders.accepted");
counter.increment();
~~~

Meters registered through a composite can be forwarded to its child registries. This is useful when an application needs to export the same measurements to multiple systems. Consider the cost and purpose of each backend, as each additional registry can increase network traffic and the amount of data to manage.

If a composite has no child registries yet, do not assume data recorded before adding a registry will be replayed completely. Configure child registries before the application starts recording measurements and verify the behavior with your Micrometer version.

## 6. Global Configuration via MeterRegistry.Config

The registry provides a configuration object to apply global rules across meters. Commonly used configurations include:

- Common tags: add shared tags to meters in the registry.
- Meter filters: accept, deny, or customize meters upon registration.
- Naming convention: transform meter and tag names according to the registry's rules.
- Listeners or hooks: observe events when meters are added or removed, depending on the API and implementation.

### Common tags

Common tags help enrich metrics with shared context such as application name or environment:

~~~java
registry.config().commonTags(
        "application", "order-service",
        "environment", "production"
);
~~~

Once configured, meters registered in the registry will carry those common tags alongside their own tags. Common tags are useful for filtering and comparing metrics across services or environments.

Configure common tags before registering meters. Do not expect changing common tags later to retroactively modify meters that have already been created. Common tags must also have a small and stable set of values; do not put request IDs or user IDs into common tags.

### MeterFilter

MeterFilter lets you control meters as they are registered. Filters can be used to deny meters by name, transform IDs, add or modify configuration, or limit the number of tag values.

Example of limiting the number of values for the `region` tag on meters whose names start with `orders.`:

~~~java
registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
                "orders.",
                "region",
                5,
                MeterFilter.deny()
        )
);
~~~

This filter illustrates how to cap cardinality for a group of meters. When the threshold is exceeded, the filter applies the configured denial behavior. In real applications, choose the threshold based on valid regions and how the backend handles denied meters.

MeterFilter can also deny unnecessary meters:

~~~java
registry.config().meterFilter(
        MeterFilter.denyNameStartsWith("debug.")
);
~~~

Place filters in application configuration, document the reason clearly, and test the outcome. If a filter denies an important meter, dashboards or alerts may silently miss data.

## 7. MeterBinder: Registering a Related Group of Meters

When a component needs to register multiple meters, you can package the registration inside a `MeterBinder`. This interface provides the `bindTo(MeterRegistry)` method so the component can attach its measurements to the supplied registry.

Example:

~~~java
final class QueueMetrics implements MeterBinder {
    private final AtomicInteger queueDepth;

    QueueMetrics(AtomicInteger queueDepth) {
        this.queueDepth = queueDepth;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("jobs.queue.depth", queueDepth, AtomicInteger::get)
                .description("Current number of queued jobs")
                .register(registry);
    }
}
~~~

MeterBinder separates instrumentation definitions from where the registry is created. The component can be bound to a registry in tests or different environments without rewriting measurement logic.

Micrometer and Spring Boot also provide binders for common sources such as the JVM, operating system, caches, or executors. Properly configured binders can automatically register related groups of meters. Enable only the binders you need and control tags to avoid collecting data that does not serve operational goals.

## 8. Using MeterRegistry in Spring Boot

Spring Boot Actuator and the corresponding Micrometer registries can auto-configure a MeterRegistry based on dependencies and application properties. Services typically inject this abstraction via constructor:

~~~java
@Service
final class OrderService {
    private final Counter acceptedOrders;

    OrderService(MeterRegistry registry) {
        this.acceptedOrders = Counter.builder("orders.accepted")
                .description("Number of accepted orders")
                .register(registry);
    }

    void accept(Order order) {
        // Perform the business operation.
        acceptedOrders.increment();
    }
}
~~~

In an environment with the Prometheus registry, the application can enable the scrape endpoint via Actuator configuration. The service still uses `MeterRegistry` and does not need to call Prometheus-specific APIs.

Some integration principles:

1. Prefer using the Spring-managed registry injected via constructor.
2. Do not manually instantiate `new SimpleMeterRegistry()` in a production service if the goal is to export metrics to a configured backend.
3. Register meters once and reuse them over the bean's lifecycle.
4. Configure common tags and filters at the configuration layer before meters are registered.
5. Verify the endpoint or export pipeline to ensure meters actually reach the receiving system.

If the application has multiple MeterRegistry beans, explicitly determine which registry is injected or intentionally use a composite. Avoid having services pick backends by depending directly on a concrete registry class when unnecessary.

## 9. Registry Lifecycle and Resources

A registry typically lives for the duration of the application's lifecycle. In Spring Boot, the container manages beans and can close the registry when the context stops. For applications that create registries manually, initialization code must handle closing the registry if the implementation holds resources that need to be released.

Example for a standalone program:

~~~java
try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
    Counter counter = registry.counter("demo.events");
    counter.increment();
    System.out.println(counter.count());
}
~~~

Do not create a new registry for every request or every service invocation. That fragments meters, increases overhead, and prevents data from being aggregated in one stable management location.

A registry should be shared at the application scope or an intentional configuration scope. If you need to separate measurements across tenants, regions, or subsystems, first consider cardinality-controlled tags and data security requirements; only create separate registries when there is a lifecycle or backend configuration reason.

## 10. Looking Up and Managing Meters

The registry supports looking up meters by name and tags. The `find` API is useful in tests or administrative tools:

~~~java
Counter counter = registry.find("orders.accepted")
        .tag("channel", "web")
        .counter();

assertThat(counter).isNotNull();
assertThat(counter.count()).isEqualTo(3.0);
~~~

Lookups should use the same identity that was registered. If tags are missing or differ, the result may fail to find the intended meter. Do not use lookup operations on the hot path instead of holding a meter reference when the name and tags are known ahead of time.

The registry also provides APIs to remove a meter or clear registered meters in specific administrative scenarios. These operations must be used carefully: removing a meter can lose in-memory registry data and cause the time series to stop being exported. Do not remove meters just to try to reduce cardinality after generating lots of dynamic tags; fix the root cause in name and tag design.

## 11. Testing MeterRegistry

SimpleMeterRegistry is a convenient choice for unit tests because it requires no external backend. Tests can verify that a meter is registered, its value changes properly, and its tags are attached accurately:

~~~java
class OrderMetricsTest {
    private final SimpleMeterRegistry registry = new SimpleMeterRegistry();

    @Test
    void recordsAcceptedOrders() {
        Counter counter = Counter.builder("orders.accepted")
                .tag("channel", "web")
                .register(registry);

        counter.increment();
        counter.increment(2.0);

        assertThat(registry.find("orders.accepted")
                .tag("channel", "web")
                .counter()
                .count()).isEqualTo(3.0);
    }
}
~~~

In addition to values, you should check:

- Whether logical names and tags follow conventions.
- Whether the meter is of the right type for the intended measurement.
- Whether common tags were added properly.
- Whether MeterFilter denies or modifies meters as expected.
- Whether meters with the same identity are reused.
- Whether a Gauge still references an object with an appropriate lifecycle.

Unit tests with SimpleMeterRegistry do not verify final exported names, formatting, or delivery to a production backend. Integration tests with a real registry/exporter or checking the scrape endpoint are needed to confirm the entire pipeline.

## 12. Common Mistakes When Using a Registry

**Creating a registry inside each service.** Services may write to different registries, fragmenting metrics or preventing them from reaching the configured backend. Use a shared registry managed at the application scope.

**Continuously creating meters with dynamic tags.** Each new tag set can create a new meter. Bound the value set and register a meter once per required identity.

**Using the same name for different meter types.** An identity must have a stable meaning and type. Give distinct names to different quantities.

**Changing common tags after meters have been registered.** Existing meters may still retain their old identity. Configure common tags before initializing meters.

**Using SimpleMeterRegistry in production expecting data to export automatically.** SimpleMeterRegistry only keeps data in memory. Choose a registry/exporter appropriate for the receiving system.

**Overlooking MeterFilter.** Filters can drop or alter meters. When a measurement does not appear, inspect filters and registry configuration before concluding instrumentation is not running.

**Not closing manually created registries.** Some registries hold background resources or connections that must be released. Manage the registry lifecycle in line with the application lifecycle.

## 13. Conclusion

MeterRegistry manages meters by identity, provides APIs to register and look up measurements, applies global rules, and connects instrumentation to export mechanisms. Services only need to describe a quantity with an appropriate name, tags, and meter type, then record measurements through a reused meter instance.

In real applications, use a registry with a stable lifecycle, configure common tags and MeterFilters before registering meters, control cardinality, and test both the Micrometer layer and the exporter layer. This organization keeps instrumentation consistent and allows changing backends without rewriting measurement logic in services.
