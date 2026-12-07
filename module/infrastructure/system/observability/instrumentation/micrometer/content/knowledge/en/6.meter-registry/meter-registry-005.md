# CompositeMeterRegistry for Connecting Multiple Component Registries

A Java application may need to send the same measurements to multiple observability systems—for example, Prometheus for metric scraping and an OTLP backend for centralized collection. Micrometer provides `CompositeMeterRegistry` to connect multiple component `MeterRegistry` instances under a single recording point. Business code only needs to work with the composite registry; each meter is forwarded to the registered child registries.

`CompositeMeterRegistry` acts as a measurement distributor. It neither merges data from multiple backends into a single statistical result nor provides an export protocol of its own. Each child registry remains responsible for formatting and delivering measurements to its target system.

## Role of CompositeMeterRegistry

`MeterRegistry` is where meters such as `Counter`, `Timer`, `Gauge`, and `DistributionSummary` are registered and managed. A concrete registry is usually tied to a specific export method or backend. For example:

- `PrometheusMeterRegistry` exposes formatting for Prometheus to scrape.
- `OtlpMeterRegistry` exports metrics over OpenTelemetry Protocol (OTLP).
- `StatsdMeterRegistry` sends metrics using the StatsD protocol.
- `SimpleMeterRegistry` holds measurements in memory, suitable for examples and testing.

`CompositeMeterRegistry` holds multiple child registries and forwards recording operations to each of them. The data flow can be visualized as follows:

```mermaid
flowchart TD
    A[Business Service] --> B[CompositeMeterRegistry]
    B --> C[PrometheusMeterRegistry]
    B --> D[OtlpMeterRegistry]
    B --> E[StatsdMeterRegistry]
    C --> F[Prometheus]
    D --> G[OTLP Collector]
    E --> H[StatsD Agent]
```

Each branch can have its own configuration, endpoint, labels, and export interval. Adding or removing a child registry does not require changing where the service calls `counter(...)` or `timer(...)`, provided the service only depends on the shared registry.

## Creating a Composite and Adding Child Registries

`CompositeMeterRegistry` belongs to Micrometer Core. When used standalone, you can create a composite and then add child registries with `add(...)`:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.composite.CompositeMeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class CompositeRegistryExample {
    public static void main(String[] args) {
        CompositeMeterRegistry composite = new CompositeMeterRegistry();
        SimpleMeterRegistry first = new SimpleMeterRegistry();
        SimpleMeterRegistry second = new SimpleMeterRegistry();

        composite.add(first);
        composite.add(second);

        Counter orders = composite.counter(
                "orders.created",
                "channel", "web");
        orders.increment();
        orders.increment(2.0);

        Counter firstCounter = first.find("orders.created")
                .tag("channel", "web")
                .counter();
        Counter secondCounter = second.find("orders.created")
                .tag("channel", "web")
                .counter();

        if (firstCounter == null || secondCounter == null) {
            throw new IllegalStateException("Meter has not been forwarded to child registries");
        }

        System.out.println("First registry = " + firstCounter.count());
        System.out.println("Second registry = " + secondCounter.count());
    }
}
```

The result in both child registries is `3.0`. Business code only increments `orders` once per operation; the composite forwards the increments to both `first` and `second`. The two `SimpleMeterRegistry` instances in the example represent two data destinations. In a real system, replace them with the registries corresponding to the backends to connect.

Child registries must be created with their own configuration suited to their target system. For example, a Prometheus registry needs scrape configuration and an exposition endpoint; an OTLP registry needs an endpoint, protocol, and appropriate authentication details. Calling `composite.add(...)` alone does not configure the data-receiving infrastructure.

## Meters Created Before or After Adding a Registry?

A composite can be created before child registries are ready. However, a composite with no child registries has no destination to forward measurements to. Recordings that happen during this time are not buffered to be replayed later.

The example below illustrates adding a second registry after a meter has already been created:

```java
CompositeMeterRegistry composite = new CompositeMeterRegistry();
SimpleMeterRegistry first = new SimpleMeterRegistry();
SimpleMeterRegistry second = new SimpleMeterRegistry();

composite.add(first);

Counter jobs = composite.counter("jobs.completed", "queue", "email");
jobs.increment(2.0);

composite.add(second);
jobs.increment();

double firstCount = first.find("jobs.completed")
        .tag("queue", "email")
        .counter()
        .count();
double secondCount = second.find("jobs.completed")
        .tag("queue", "email")
        .counter()
        .count();
```

After this snippet, `firstCount` is `3.0`, whereas `secondCount` is `1.0`. The second registry starts receiving measurements from the moment it is added; the two earlier increments are not replayed into the new registry. When consistent data across backends is needed from the start, configure and add all child registries before accepting business traffic.

This is an important consideration during application startup. If a child registry is added late due to asynchronous initialization or a backend connection not yet being ready, data during the waiting window may not appear at that destination. Decide explicitly whether the application tolerates losing startup measurements or must delay accepting traffic until observability configuration completes.

## Recording Counter and Timer Through a Composite

A service does not need to know how many child registries exist. It only needs to accept `MeterRegistry` and register meters at appropriate business points:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final MeterRegistry registry;
    private final PaymentGateway paymentGateway;

    public CheckoutService(
            MeterRegistry registry,
            PaymentGateway paymentGateway) {
        this.registry = registry;
        this.paymentGateway = paymentGateway;
    }

    public Receipt checkout(Order order) {
        Timer.Sample sample = Timer.start(registry);
        String result = "success";

        try {
            Receipt receipt = paymentGateway.charge(order);
            registry.counter("orders.created", "channel", order.channel())
                    .increment();
            return receipt;
        } catch (RuntimeException exception) {
            result = "failure";
            throw exception;
        } finally {
            sample.stop(registry.timer("checkout.duration", "result", result));
        }
    }
}
```

If the injected registry is a `CompositeMeterRegistry`, the counter and timer are forwarded to the child registries. The service does not have to create one counter for Prometheus and another counter for OTLP. Recording once through a shared registry also ensures backends receive consistent semantics and tag sets at the instrumentation layer.

Tags such as `channel` and `result` must have a finite value set. Each child registry may apply its own filters or export rules, so inspect actual metrics in each backend. Do not use dynamic tags such as `orderId`, email, or URLs containing identifiers just because a composite can send metrics to multiple places.

## Connecting Multiple Registries in Spring Boot

When using Spring Boot Actuator, corresponding registry implementations are typically auto-configured based on dependencies on the classpath and configuration properties. If the application has multiple supported registry implementations, Spring Boot can create a `CompositeMeterRegistry` and add the component registries to it.

Example Gradle dependencies for an application wanting Actuator, Prometheus, and OTLP:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
```

Corresponding Maven example:

```xml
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
    <artifactId>micrometer-registry-otlp</artifactId>
    <scope>runtime</scope>
</dependency>
```

These examples assume the Spring Boot version in use manages compatible Micrometer versions. Use Spring Boot's dependency management or the appropriate Micrometer BOM; do not manually mix registry versions from different release lines.

In business beans, continue injecting the `MeterRegistry` type:

```java
@Component
public class OrderMetrics {
    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void created(String channel) {
        registry.counter("orders.created", "channel", channel)
                .increment();
    }
}
```

Spring Boot can automatically create a composite when the appropriate auto-configuration conditions are met. Adding dependencies alone does not guarantee data reaches a backend: configure endpoints and connection details for each exporter, expose the scrape endpoint if using Prometheus, and ensure network connectivity to the receiving system. Specific configuration property names may vary across Boot and registry versions; consult configuration metadata for the version you are running.

Do not declare an extra `SimpleMeterRegistry` inside a service or component to record operational metrics. Doing so creates an independent registry that may not be inside the composite managed by Spring Boot. Inject `MeterRegistry` from the Spring container and inspect the actual bean when verifying configuration.

## Adding or Removing Registries at Runtime

A composite supports `add(...)` and `remove(...)` to alter the set of child registries. This is useful when integrations have dynamic lifecycles, though modifying registries under live traffic must be controlled:

```java
composite.add(prometheusRegistry);
composite.add(otlpRegistry);

// When stopping sending data to a backend:
composite.remove(otlpRegistry);
```

After removal, the composite stops forwarding subsequent recordings to that registry. Data already sent or stored in the backend is not automatically deleted; the backend keeps data according to its retention policy. Removing a registry also does not transfer historical measurements to the remaining registries.

If a child registry is closed or can no longer send data, manage its lifecycle according to its specific implementation. Do not close a shared registry while other beans or components still depend on it. In Spring Boot, prefer letting the container manage registry bean lifecycles; only call `add`/`remove` manually when there is a clear requirement and tests covering the transition.

## Composite Is Not a Data Aggregator

A composite forwards the same measurement to multiple destinations. If a counter increments 5 times, each child registry receives the corresponding increment; the composite does not sum values across child registries to return a combined total counter. Likewise, a timer is recorded once in the application and each backend stores its own copy of the metrics.

This has two consequences:

- **Do not sum results across backends to compute business totals.** If both Prometheus and OTLP receive the same metric, adding the two query results double-counts the same event.
- **Do not assume backends have identical data.** Filters, histogram configuration, units, scrape timing, network errors, or ingestion policies can make final data differ.

If you need a unified view, query a single backend as the canonical data source or design a deliberate data-consolidation pipeline. The composite is only responsible for distributing instrumentation to multiple registries.

## Cardinality and Cost When Using Multiple Registries

A meter recorded through a composite can be exported as multiple series in each backend. Histograms and tags with many values multiply the series count in every destination; adding a backend increases the total volume of data transmitted and stored across systems. A composite does not reduce tag cardinality.

Before adding a registry, determine:

1. Which metrics that backend actually needs and whether full histograms or percentiles are required.
2. Whether the tag set is bounded or could grow per user, request, or resource.
3. What filters, common tags, or renaming rules the child registry applies.
4. Export frequency, storage capacity, and ingestion cost at the new backend.
5. Behavior when the backend loses connectivity or the child registry initializes slowly.

If two backends have different needs, you can configure filters on the child registry to drop or adjust metrics unnecessary for that destination. Ensure filters do not accidentally drop metrics backing critical alerts.

## Testing CompositeMeterRegistry

You can use two `SimpleMeterRegistry` instances to verify forwarding without connecting to Prometheus or OTLP:

```java
CompositeMeterRegistry composite = new CompositeMeterRegistry();
SimpleMeterRegistry first = new SimpleMeterRegistry();
SimpleMeterRegistry second = new SimpleMeterRegistry();

composite.add(first);
composite.add(second);

Counter counter = composite.counter("test.events", "type", "created");
counter.increment(4.0);

Counter firstValue = first.find("test.events")
        .tag("type", "created")
        .counter();
Counter secondValue = second.find("test.events")
        .tag("type", "created")
        .counter();

if (firstValue == null || secondValue == null
        || firstValue.count() != 4.0
        || secondValue.count() != 4.0) {
    throw new AssertionError("Composite did not forward measurements properly");
}
```

A thorough test should cover all three scenarios: meters recorded after registries are added; a registry added after a meter already exists only receives subsequent recordings; and a removed registry stops receiving further recordings. For timers, check `count()` in each child registry to confirm an operation is recorded across all active destinations.

Testing with `SimpleMeterRegistry` verifies fan-out behavior inside the JVM. It does not verify Prometheus endpoints, OTLP exporters, TLS certificates, authentication, network connectivity, retries, or data actually stored by the backend. Those parts require dedicated integration tests with the corresponding registry and receiving system.

## Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No metrics appear in any backend | Composite has no child registries yet or child registries are unconfigured | Check added registries and verify exporters are initialized |
| Second backend misses early measurements | Second registry was added after the application already recorded data | Add all registries before accepting traffic; do not expect old data to be replayed |
| Only one backend receives metrics | Only one child registry was added or a filter on the other backend denied the metrics | Inspect the child registry list, filters, and exporter logs |
| Backends show different numbers | Different scrape intervals, filters, histograms, delivery errors, or receipt timestamps | Compare configuration and ingestion status at each destination |
| Data is double-counted when viewing totals | Summing results from multiple backends receiving the same event | Pick one canonical source or deduplicate when merging |
| Metrics disappear after a configuration change | Child registry was removed, closed, or meters were filtered | Check registry lifecycle and filter configuration |

## Implementation Checklist

- [ ] Services depend only on `MeterRegistry` and record each event once.
- [ ] The composite has all child registries added before the application accepts traffic.
- [ ] Each child registry has the required endpoint, protocol, and authentication configured.
- [ ] Forwarding to each child registry has been verified with tests.
- [ ] Exposition or actual data in each backend has been inspected.
- [ ] Filters, common tags, histograms, and percentiles are chosen according to each destination's needs.
- [ ] Data from backends receiving the same metric is never summed to create a false total.
- [ ] The `add`/`remove`/`close` lifecycle of child registries is explicitly managed.
- [ ] Ingestion cost, cardinality, and behavior during backend outages have been reviewed.

`CompositeMeterRegistry` enables applications to record metrics through one unified API and distribute measurements to multiple observability systems. For reliable operation, initialize child registries ahead of traffic, manage lifecycles clearly, test fan-out behavior, and independently verify data in each backend. Each backend still maintains its own configuration, state, and storage cost.
