# Roles of Meter, MeterRegistry, MeterBinder, and MeterFilter

Micrometer provides a unified API layer so Java applications can record operational measurements without tightly coupling business code to a specific monitoring system. The four components `Meter`, `MeterRegistry`, `MeterBinder`, and `MeterFilter` handle four distinct responsibilities: describing measurements, managing and exporting measurements, grouping instrumentation registration, and applying policies to meters.

Understanding the boundaries between them helps you design instrumentation that is testable, backend-agnostic, and able to control time series volume as the application scales.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish a `Meter` from a `MeterRegistry` and the metrics-receiving backend.
- Choose `Counter`, `Gauge`, `Timer`, or `DistributionSummary` based on data semantics.
- Use `MeterBinder` to register a group of meters from application state.
- Use `MeterFilter` to limit, rename, or configure meters before they are registered.
- Organize these components in a Spring Boot application and test them with `SimpleMeterRegistry`.

## 1. Architectural Overview

A typical metrics flow starts from an event or state inside the application. Instrumentation code represents that information as a meter. The meter is registered into a `MeterRegistry`. The registry applies configured `MeterFilter` instances while processing registration, then uses the corresponding implementation to temporarily store and export measurements to the monitoring system.

`MeterBinder` supports the registration step by grouping related meters into a unit that can be bound to a registry.

```mermaid
flowchart LR
    A["Application event or state"] --> B["Meter<br/>Counter, Timer, Gauge..."]
    C["MeterBinder"] --> D["MeterRegistry"]
    B --> D
    D -->|"On meter registration"| E["MeterFilter<br/>accept, map, configure"]
    E --> F["Registry implementation"]
    F --> G["Prometheus, OTLP, or other backend"]
```

`MeterFilter` is part of the registration process inside the registry. It is not on the execution path of individual `increment` or `record` calls after a meter has been created. Therefore, filters must be configured before instrumentation registers meters.

## 2. Meter: Representing a Measurement

`Meter` is the fundamental abstraction Micrometer uses to represent a measurement. Each meter has an identifier, commonly called `Meter.Id`, consisting of a name, a set of tags, and descriptive metadata such as meter type, base unit, or description. The name together with the tag set uniquely identifies a meter in the registry.

For example, `checkout.completed` with tag `channel=web` is a different meter from `checkout.completed` with tag `channel=mobile`. When the name or tag values differ, the monitoring system may create a separate time series.

Micrometer provides several meter types. Choose the type based on the semantics of the quantity being measured:

| Meter Type | Use When | Example |
| --- | --- | --- |
| Counter | Counting monotonically increasing events | Completed orders count, error handling count |
| Gauge | Observing a current value that can go up or down | Active tasks count, queue depth |
| Timer | Measuring duration and count of an operation | Request or payment processing duration |
| DistributionSummary | Measuring the distribution of a non-time value | Payload size, records per batch |
| LongTaskTimer | Tracking duration of tasks still in progress | Long-running import or report jobs |
| FunctionCounter / FunctionTimer | Reading metrics from an existing function or object | Cumulative counter managed by another library |
| TimeGauge | Observing a current time value | Timestamp or interval expressed in a time unit |

### Choosing the right meter type

**Counter** is suited for cumulative events. Its value only increases; the backend typically computes the rate of increase over an interval. Do not use a `Counter` to represent a current count that can decrease, such as the number of open connections. That case belongs to a `Gauge`.

**Gauge** reads its value when the registry collects or exports metrics. It is not an event counter. The object observed by a `Gauge` must remain referenced in the application; if the object is reclaimed by the garbage collector, the `Gauge` may no longer provide useful values. For important state, keep that object in a field or bean with an appropriate lifecycle.

**Timer** is usually the best choice for measuring latency. It records both execution count and total duration, and can be configured with histograms or percentiles depending on the backend and observability requirements. Use a `Timer` instead of manually pairing a `Counter` for call counts and a `Gauge` for processing duration.

**DistributionSummary** fits distributions of values such as bytes, item counts, or batch sizes. If the quantity is time, prefer `Timer` because `Timer` has semantics and representations tailored to durations.

### Example of recording metrics in application code

The example below creates a `Counter` and a `Timer` from a `MeterRegistry` injected by Spring:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {

    private final Counter completed;
    private final Timer paymentDuration;

    public CheckoutMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .tag("channel", "web")
                .register(registry);

        this.paymentDuration = Timer.builder("checkout.payment.duration")
                .description("Payment processing duration")
                .register(registry);
    }

    public void recordCompleted() {
        completed.increment();
    }

    public void recordPayment(Runnable paymentOperation) {
        paymentDuration.record(paymentOperation);
    }
}
```

The `channel=web` tag in this example is a fixed value. If you need to distinguish multiple channels, use a controlled finite set of values such as `web`, `mobile`, and `partner`. Avoid putting user IDs, request IDs, or URL strings containing IDs into tags.

## 3. MeterRegistry: Managing Meters and Exporting Metrics

`MeterRegistry` manages meters registered within a registry. Instrumentation code creates meters through the registry; the registry manages identities, configuration, lookup, and the export mechanism corresponding to the active implementation.

Common implementations include:

- `SimpleMeterRegistry` stores measurements in memory, useful for tests or local examples.
- `PrometheusMeterRegistry` exposes metrics in a format Prometheus can scrape.
- `OtlpMeterRegistry` exports metrics using the OpenTelemetry Protocol.
- Other registries can send metrics to their respective monitoring systems.
- `CompositeMeterRegistry` can forward meters to multiple child registries.

Micrometer core defines the common API. The concrete implementation determines how metrics are stored and delivered to the receiving system. Consequently, business code should depend on `MeterRegistry` and Micrometer abstractions rather than calling Prometheus or another vendor's API directly.

In a Spring Boot application, when Actuator and the appropriate registry dependency are present, auto-configuration can create the corresponding `MeterRegistry`. Services or components can receive the registry via constructor injection:

```java
@Component
public class OrderMetrics {

    private final Counter created;

    public OrderMetrics(MeterRegistry registry) {
        this.created = registry.counter("orders.created");
    }

    public void orderCreated() {
        created.increment();
    }
}
```

This approach makes dependencies explicit, makes it easy to swap the registry in tests, and avoids implicit reliance on a global registry. Avoid using `Metrics.globalRegistry` in application code without a specific reason, as it makes metrics configuration and lifecycle harder to control.

The registry also provides a central configuration point via `registry.config()`. Here you can add common tags, `MeterFilter` instances, and policies related to meter registration.

## 4. MeterBinder: Grouping Meter Registration

`MeterBinder` is an interface with a single method:

```java
void bindTo(MeterRegistry registry);
```

A `MeterBinder` implementation receives a registry and registers a group of meters into that registry. This is an appropriate structure when measurements belong to the same component, such as a queue, cache, connection client, or a group of business states.

Micrometer includes many built-in binders for JVM and system information. For example, binders can provide metrics on memory, garbage collection, threads, class loaders, or processors. Thanks to binders, applications do not need to rewrite boilerplate code to read platform state.

### Creating a binder for application state

Suppose the application has a `QueueState` object managing a queue and exposing a `size()` method:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.stereotype.Component;

@Component
public class QueueMetrics implements MeterBinder {

    private final QueueState queueState;

    public QueueMetrics(QueueState queueState) {
        this.queueState = queueState;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("queue.depth", queueState, QueueState::size)
                .description("Current number of items in the queue")
                .register(registry);
    }
}
```

Here, `QueueState` is an application component, not a Micrometer class. The `Gauge` reads the current state directly via the provided function.

In Spring Boot, beans implementing `MeterBinder` are detected by auto-configuration and bound to `MeterRegistry`. When not using this automatic mechanism, the application can call `bindTo(registry)` explicitly.

A binder should hold a reference to the state object being observed and create meters for the passed-in registry. Do not assume a binder will always be called with only a single registry: multi-registry or composite setups may cause a binder to be bound to multiple registries. Therefore, avoid storing a meter handle tied to a specific registry in a shared field if the binder might be reused.

### When should you use MeterBinder?

Use `MeterBinder` when you need to encapsulate a group of measurements sharing the same data source or lifecycle. For example, `QueueMetrics` is responsible for queue measurements; `CacheMetrics` is responsible for cache state. For a single `Counter` or `Timer` directly tied to a business operation, creating the meter from `MeterRegistry` inside the component owning that operation is usually clearer.

## 5. MeterFilter: Applying Policies During Meter Registration

`MeterFilter` allows adjusting meters during registration into `MeterRegistry`. Filters are useful for:

- Accepting or denying meters by name or identifier.
- Mapping names or tags to enforce naming conventions.
- Applying distribution configuration such as percentiles or histograms to a group of meters.
- Limiting the number of meters or tag values to control cardinality.

At the interface level, `MeterFilter` has three primary extension points:

- `accept(Meter.Id id)` decides whether a meter is accepted, denied, or left for subsequent filters to decide. Results belong to `ACCEPT`, `DENY`, or `NEUTRAL`.
- `map(Meter.Id id)` allows mapping the identifier, such as modifying the name or tags.
- `configure(Meter.Id id, DistributionStatisticConfig config)` allows tuning the distribution statistics configuration of a meter.

Micrometer also provides factory methods for common filters, so most applications do not need to implement the interface manually.

### Denying a group of meters

The following example denies meters whose names start with `internal.debug`:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsFilterConfiguration {

    @Bean
    MeterFilter denyInternalDebugMetrics() {
        return MeterFilter.denyNameStartsWith("internal.debug");
    }
}
```

In Spring Boot, `MeterFilter` beans are configured into the registry by metrics auto-configuration. If you create a `MeterRegistry` manually, add filters via `registry.config().meterFilter(...)` before registering the meters subject to that policy.

### Limiting tag cardinality

Cardinality is the number of distinct identifier combinations produced by metrics. For a meter named `http.server.requests`, each new `uri` value can create an additional time series. If the tag contains raw URLs like `/orders/10001` and `/orders/10002`, each order ID can become a distinct value and cause the number of time series to grow rapidly.

You can set a limit on the number of tag values:

```java
@Bean
MeterFilter limitUriCardinality() {
    return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
    );
}
```

This example caps the number of accepted `uri` values for the `http.server.requests` meter group. Once exceeded, the final filter denies new meters that violate the limit. Choose the threshold based on the application's valid route count and monitor the impact of the policy.

Filter limits are an additional safeguard. Designing tags properly from the start remains essential: normalize paths to route templates like `/orders/{id}`, use enums or finite value sets for `method`, `status`, and `channel`; do not use email addresses, user IDs, session IDs, request IDs, IP addresses, or full error messages as tags.

### Common tags and distribution configuration

Common tags attach stable classification dimensions to meters in a registry, such as application name or environment. With Spring Boot, you can use `MeterRegistryCustomizer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsRegistryConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
                "application", "checkout-api",
                "environment", "production"
        );
    }
}
```

In production systems, values such as application name and environment should come from deployment configuration. Ensure common tag keys do not collide with tags added individually on specific meters.

`MeterFilter` can also adjust the distribution configuration of a `Timer` or `DistributionSummary`, such as enabling percentile histograms or setting minimum and maximum expected bounds. This configuration affects the amount of data generated and aggregation capability in the backend; choose settings based on observability goals and storage cost.

## 6. Coordinating Components in Spring Boot

A typical setup can be organized as follows:

1. Actuator and a registry implementation dependency provide a `MeterRegistry` suited to the backend.
2. Business services or components inject `MeterRegistry` to create `Counter`, `Timer`, or other required meters.
3. Components exposing a group of states implement `MeterBinder`.
4. `MeterRegistryCustomizer` adds common tags or customizes the registry.
5. `MeterFilter` enforces acceptance, mapping, and cardinality policies.
6. The registry implementation exports metrics via the backend's mechanism, such as allowing Prometheus to scrape or sending data over OTLP.

Do not confuse `MeterBinder` with `MeterFilter`. A binder creates and registers meters. A filter controls how meters are registered. Also do not confuse `MeterRegistry` with the monitoring system: the registry is a Micrometer component inside the application process, whereas the backend is responsible for collecting, storing, querying, and visualizing data.

## 7. Testing Instrumentation

You can use `SimpleMeterRegistry` to verify instrumentation behavior without starting Prometheus or an external backend:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CheckoutMetricsTest {

    @Test
    void recordsCompletedCheckout() {
        var registry = new SimpleMeterRegistry();
        Counter completed = registry.counter(
                "checkout.completed",
                "channel",
                "web"
        );

        completed.increment();

        assertThat(registry.get("checkout.completed")
                .tag("channel", "web")
                .counter()
                .count()).isEqualTo(1.0);
    }
}
```

For real instrumentation, instantiate the component with `SimpleMeterRegistry`, invoke the business method, and verify that the meter is created, tags are correct, and values change as expected. For `MeterBinder`, call `bindTo(registry)` and check the corresponding `Gauge` or meters. For `MeterFilter`, test both accepted cases and denied or limit-exceeded cases.

Testing at the registry level confirms that instrumentation emits the right measurements. It does not replace testing exporter configuration, scrape endpoints, connection authentication, or whether the backend actually receives the data.

## 8. Common Design Mistakes

| Issue | Consequence | Resolution |
| --- | --- | --- |
| Using `Gauge` to count cumulative events | Value may not reflect the total event count | Use `Counter` |
| Using `Counter` for current counts | Cannot represent decreasing values | Use `Gauge` |
| Measuring latency by combining multiple manual meters | Easy for call counts and durations to diverge | Use `Timer` |
| Putting dynamic IDs into tags | Cardinality and backend costs spike | Normalize or remove tags with unbounded values |
| Creating meters on every call with constantly changing tags | Registry accumulates many distinct meters | Use a finite tag set and create meters intentionally |
| Adding `MeterFilter` after meters are already registered | Existing meters may not be subject to the new policy | Configure filters early in the registry lifecycle |
| Binder storing a meter handle for one registry in a shared field | May bind the wrong handle when binding multiple registries | Create meters on the passed-in registry and keep source state |
| Checking values only in `SimpleMeterRegistry` | Export path to the backend remains unverified | Add integration tests for the exporter and backend |

## 9. How to Remember Responsibility Boundaries

| Component | Question It Answers | Primary Responsibility |
| --- | --- | --- |
| `Meter` | What is being measured? | Represents a measurement with a name, tags, and meter type |
| `MeterRegistry` | Where are meters managed and exported? | Registers, manages, configures, and exports metrics |
| `MeterBinder` | How is a group of meters registered? | Encapsulates binding meters into a registry |
| `MeterFilter` | Which meters are allowed and how are they configured? | Applies policies to identifiers and configuration during registration |

When designing instrumentation, start from the quantity you want to observe and pick the appropriate `Meter`. Let `MeterRegistry` manage lifecycle and backend integration. Use `MeterBinder` when a component needs to publish multiple related measurements. Use `MeterFilter` to apply shared conventions and protect cardinality. Separating these four roles properly keeps metrics consistent, easy to test, and manageable to operate as the application grows.
