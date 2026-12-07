# What Micrometer Is and How It Solves Instrumentation for JVM Applications

## Overview

A Java application can still return HTTP 200 while processing time gradually increases, work queues grow larger, or the number of failed database calls rises. Logs help investigate individual events and traces show which components a request passes through; metrics add a quantitative view over time: how many requests there are, how long processing takes, how many tasks are currently waiting, and how resources are being used.

**Micrometer** is a metrics instrumentation library for the JVM. The library provides a unified measurement API for application code to record measurements, then forwards those measurements through the corresponding registry to export to a monitoring system such as Prometheus, Datadog, Graphite, or another supported backend. As a result, business code can focus on measuring the right things, while representation and data transport to the backend are handled by the registry.

Micrometer is commonly used with Spring Boot Actuator. Spring Boot can auto-configure a registry when the appropriate dependency appears on the classpath, while also providing baseline metrics for the HTTP server, JVM, memory, garbage collection, threads, and several other integrations. Applications can still add business metrics such as the number of orders created, failed payment attempts, or payload size.

After this lesson, you can:

- Explain the role of Micrometer and the `Meter` and `MeterRegistry` components.
- Choose `Counter`, `Gauge`, `Timer`, or `DistributionSummary` based on data semantics.
- Instrument Java and Spring Boot applications with metrics.
- Choose tags with bounded cardinality, avoiding creating too many time series.
- Test instrumentation and read metrics to understand operational health.

## The Problem Micrometer Solves

Suppose an e-commerce service needs to track the number of orders, order creation time, number of tasks waiting to be processed, and size of requests sent to the payment service. If you build a separate measurement layer for each backend, application code becomes tightly coupled to the protocol and data model of that monitoring system. When switching backends, the development team has to modify many places in business code.

Micrometer solves this problem by separating **instrumentation** from **export**:

1. Application code calls the Micrometer API to increment a counter, record duration, or observe a current value.
2. A `MeterRegistry` manages meters and provides ways to register, retrieve, and configure them.
3. A backend-specific registry converts meters into a format the monitoring system understands.
4. The backend collects, stores, queries, and visualizes data; operations teams build dashboards and alerts from it.

For example, business code might record `business.orders.created`. When the application runs with the Prometheus registry, the meter is represented according to Prometheus conventions; when using another registry, the same measurement can be mapped to the corresponding convention. The displayed name in the backend may differ due to name normalization rules, but the meaning of the measurement is still defined by the application.

Micrometer also establishes a common measurement language within the application. Instead of each team inventing its own ways to count and time operations, teams can standardize metric names, units, tags, and the meaning of each measurement. This consistency makes dashboards, alerts, and comparisons across versions more reliable.

## Core Concepts

### Meter and MeterRegistry

A **Meter** is a measurement registered in the application. A meter typically has identifying and descriptive information:

- **Name**: the metric name, such as `business.orders.created`.
- **Tags**: key–value pairs used to slice the measurement, such as `channel=web` or `outcome=success`.
- **Type**: the measurement type such as counter, gauge, or timer.
- **Base unit**: the base unit when appropriate, such as `seconds`, `bytes`, or `items`.
- **Description**: a description of the metric's meaning.

In Micrometer, `MeterRegistry` is the registration and management point for meters. Application code usually receives the registry via constructor injection rather than creating a registry inside each class. This approach enables centralized registry configuration, easy backend switching, and using an in-memory/mock registry in tests.

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final MeterRegistry meterRegistry;

    public OrderService(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }
}
```

In the example above, Spring provides a configured `MeterRegistry` bean. For Java applications not using Spring, you can create an appropriate registry yourself, such as `SimpleMeterRegistry` for a small program or tests.

### Metric Names and Tags

Metric names should describe the quantity being measured, follow a consistent convention, and avoid embedding variable values in the name. For example:

- `business.orders.created`: number of orders created.
- `business.orders.create`: processing duration of the order creation operation.
- `business.orders.items`: distribution of item count per order.
- `worker.queue.size`: number of tasks currently waiting.

Micrometer typically uses hierarchical dot-separated names. The registry can translate this name into the backend's own convention, such as converting dots to underscores in Prometheus metric names.

Tags add analytical dimensions without creating a new metric name for every case. For example, `business.orders.created` can have tags `channel=web` and `channel=mobile`. When querying, you can view total orders or filter by each channel.

Tags must have a bounded set of values and operational meaning. Do not use `userId`, `orderId`, email, transaction ID, URLs containing specific IDs, exception messages, or SQL queries as tags. These values can generate thousands or millions of distinct time series. This problem is called **high cardinality** and will be analyzed later.

## Choosing the Right Meter Type

Micrometer provides several meter types. The four most common are `Counter`, `Gauge`, `Timer`, and `DistributionSummary`.

| Meter type | Meaning | Use when | Example |
|---|---|---|---|
| `Counter` | Cumulative count that only increases | Counting events that have occurred | Number of orders created successfully |
| `Gauge` | Current value at sampling time | Observing state that can go up or down | Number of tasks in a queue |
| `Timer` | Execution count and duration distribution | Measuring operation duration | Payment processing time |
| `DistributionSummary` | Record count and distribution of numeric values | Measuring non-time quantities | Payload size, items per order |

### Counter: Counting Cumulative Events

`Counter` represents a monotonically increasing value. Each time an event occurs, call `increment()` or increase by a positive amount. For example:

```java
Counter orderCreated = Counter.builder("business.orders.created")
        .description("Total number of orders created")
        .tag("channel", "web")
        .register(meterRegistry);

orderCreated.increment();
```

A counter is suitable for counting orders created, emails sent, messages processed, or errors occurred. Do not use a counter to represent a value that can decrease, such as open connections or queue length. Those quantities require a gauge.

A counter is usually most meaningful when looking at its rate of change over time. The total number of calls since process startup can be useful, but operators usually care about calls per second or per minute. The backend can compute a rate from the counter time series. Because a counter can reset when a process restarts, dashboards should use rate or increase functions appropriate for the backend instead of assuming the absolute value increases continuously across all restarts.

### Gauge: Observing Current Value

`Gauge` samples a value at the time the registry or backend reads metrics. The value can increase or decrease. For example, the number of tasks currently in a queue:

```java
AtomicInteger queueSize = new AtomicInteger();

Gauge.builder("worker.queue.size", queueSize, AtomicInteger::get)
        .description("Number of tasks currently waiting to be processed")
        .register(meterRegistry);
```

When a task is added to the queue, increment `queueSize`; when a task is taken out, decrement the value. A gauge only observes the value at the time it is sampled, so a very brief change between two scrapes may not appear in the data.

Micrometer gauges typically hold a weak reference to the observed object. Therefore, the application must maintain a strong reference to that object for as long as it needs to be measured. If the object is collected by the garbage collector, the gauge may no longer provide useful values. Register gauges on an object with a stable lifecycle, such as a field of a bean that manages the queue.

Do not use a gauge to count total events that have occurred. If you need to count how many times tasks were added to the queue, use a counter; if you need to know how many tasks are currently waiting, use a gauge.

### Timer: Measuring Execution Time

`Timer` is designed to record durations. It tracks the number of recordings and total time, and can also provide distribution statistics such as max, percentiles, or histograms depending on configuration and registry. Simple example:

```java
Timer createOrderTimer = Timer.builder("business.orders.create")
        .description("Processing time of the order creation operation")
        .tag("outcome", "success")
        .register(meterRegistry);

createOrderTimer.record(() -> orderRepository.save(order));
```

Manual timing with `Timer.Sample` is useful when the outcome tag needs to be determined after the operation finishes:

```java
Timer.Sample sample = Timer.start(meterRegistry);
String outcome = "success";

try {
    orderService.create(command);
} catch (RuntimeException ex) {
    outcome = "error";
    throw ex;
} finally {
    sample.stop(meterRegistry.timer(
            "business.orders.create",
            "outcome", outcome));
}
```

In the example, `outcome` only takes two bounded values: `success` and `error`. The `finally` block ensures the timer is stopped even if the operation throws an exception. If finer error classification is needed, use a small, pre-agreed set of stable error categories.

Timing data helps answer different questions:

- **Count**: how many times was the operation recorded?
- **Total time**: how much total time was spent on those operations?
- **Mean**: what is the average duration?
- **Percentile**: within what duration do 95% of operations complete (p95)?
- **Histogram**: how many operations fall into each duration bucket?

An average can hide a group of very slow requests. When evaluating user experience, p95 or p99 often helps detect the slow tail of the distribution. Client-side percentiles and backend-side histograms differ in calculation, cost, and aggregability; choose based on query requirements and monitoring system capabilities. With Prometheus, histograms are generally more convenient when aggregating percentiles across multiple instances.

### DistributionSummary: Measuring Numeric Value Distributions

`DistributionSummary` is similar to a timer in distribution statistics capability, but is used for non-time numeric values. For example, measuring payload size or the number of items in an order:

```java
DistributionSummary payloadSize = DistributionSummary
        .builder("http.response.payload")
        .description("Response payload size")
        .baseUnit("bytes")
        .register(meterRegistry);

payloadSize.record(responseBytes.length);
```

Do not use `DistributionSummary` to measure duration when `Timer` expresses the meaning more clearly. Choosing the right meter type helps the backend apply appropriate unit, histogram, and query rules.

### Other Meters

Micrometer also has specialized meter types such as `LongTaskTimer` to track long-running active tasks, `FunctionCounter` to observe a function returning a cumulative value, `FunctionTimer` to observe count and total time from an existing object, or `TimeGauge` to observe a current time value. Only use these types when the data model truly fits; for most initial business instrumentation, the four meter types above cover common needs.

## Integrating Micrometer with Spring Boot

Spring Boot Actuator combined with Micrometer gives the application baseline metrics and inspection endpoints. For a project using Gradle and Spring Boot dependency management, the configuration typically looks like:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Spring Boot manages compatible Micrometer versions when the project uses Spring Boot dependency management. If not using Spring Boot dependency management, you must choose a registry version compatible with the `micrometer-core` version in use.

After adding dependencies, you can configure endpoints and some metrics properties in `application.properties`:

```properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.metrics.tags.application=orders-api
management.metrics.distribution.percentiles-histogram.http.server.requests=true
```

Meaning of these settings:

- `management.endpoints.web.exposure.include` enables the listed endpoints to be exposed over the web. Endpoints still need to be secured appropriately for the deployment environment.
- `management.metrics.tags.application` adds a common tag to distinguish the application in the monitoring system.
- `management.metrics.distribution.percentiles-histogram.http.server.requests` enables histograms for the HTTP server requests metric according to the corresponding Spring Boot/Micrometer configuration.

Once the Prometheus registry is configured and the endpoint is exposed, you can inspect metrics at `/actuator/prometheus`. The `/actuator/metrics` endpoint lets you view the meters managed by the application; you can query a specific meter, for example `/actuator/metrics/http.server.requests`. These endpoints serve diagnostics and inspection, while Prometheus typically scrapes the metrics endpoint periodically to store historical data.

Example minimal scrape configuration on the Prometheus side:

```yaml
scrape_configs:
  - job_name: orders-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["localhost:8080"]
```

The address `localhost:8080` is only an example; in a real environment, the target must point to an address reachable by Prometheus. If the application runs multiple instances, configure discovery or the corresponding list of targets.

### Automatic Metrics and Business Metrics

Depending on dependencies and configuration, Spring Boot Actuator can provide meters such as:

- HTTP server requests: call count, processing time, and dimensions like method, status, or route.
- JVM memory: heap and non-heap usage.
- Garbage collection: GC pause counts and times.
- JVM threads: thread counts by state.
- CPU and process: several process and system indicators.
- Connection pool, cache, or client: metrics depending on integrated libraries.

Automatic meters provide a baseline picture of the application. However, they do not know business semantics such as an order being created successfully or a payment being declined. Add metrics at business boundaries to combine technical and product perspectives.

An instrumentation class can encapsulate metric registration and recording so business services do not have to repeat metric names and tags in many places:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class OrderMetrics {
    private final MeterRegistry registry;
    private final DistributionSummary itemsPerOrder;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.itemsPerOrder = DistributionSummary.builder("business.orders.items")
                .description("Number of items in each order")
                .baseUnit("items")
                .register(registry);
    }

    public void recordCreated(String channel, int itemCount) {
        registry.counter(
                "business.orders.created",
                "channel", normalizeChannel(channel)
        ).increment();

        itemsPerOrder.record(itemCount);
    }

    public <T> T timeCreate(Supplier<T> operation) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return operation.get();
        } catch (RuntimeException | Error ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(registry.timer(
                    "business.orders.create",
                    "outcome", outcome
            ));
        }
    }

    private static String normalizeChannel(String channel) {
        return switch (channel) {
            case "web", "mobile", "store" -> channel;
            default -> "other";
        };
    }
}
```

The business service can call `orderMetrics.timeCreate(() -> orderRepository.save(order))` to measure duration and call `orderMetrics.recordCreated(channel, itemCount)` after the order is created successfully. In a real application, clearly identify the recording point to avoid incrementing the counter before the transaction is confirmed successful. If order creation is inside a transaction, the recording point should accurately reflect the business definition that the dashboard needs to track.

The example above also illustrates an important principle: metric names and tag sets are centrally managed. When you want to change a name, unit, or measurement meaning, the team can review one instrumentation class instead of searching for scattered strings across the codebase.

## Controlling Cardinality and Designing Tags

Each combination of metric name and tags forms a distinct time series in a time-series backend. If a metric has a `channel` tag with 3 values, `outcome` with 2 values, and `region` with 5 values, the maximum number of combinations for these three dimensions alone is 3 × 2 × 5 = 30. Adding a `customerId` tag with hundreds of thousands of values can cause the number of series to explode.

High cardinality consumes memory and CPU in the application, increases network data transfer, makes backend storage more expensive, and slows down queries. Therefore, tag design is part of system design, not just a coding detail.

### Rules for Choosing Tags

1. Only use analytical dimensions with a bounded and controlled set of values.
2. Prefer values such as `method`, `status`, `outcome`, `channel`, `region`, or normalized route names.
3. Use route templates like `/orders/{id}` instead of concrete URLs like `/orders/928374`.
4. Do not put user IDs, order IDs, emails, tokens, arbitrary IPs, exception messages, or sensitive data into tags.
5. Normalize input values and group unknown values into `other` or `unknown` where appropriate.
6. Before adding a new tag, estimate the number of tag combinations and identify who will use that dimension.

Not every high-cardinality tag is wrong in every kind of system, but metrics are typically multiplied across many instances and collected continuously. If you need per-user or per-transaction analysis, logs or traces are usually a better fit than metrics.

### Using MeterFilter as a Safeguard

Micrometer provides `MeterFilter` to normalize, exclude, or limit meters. The following example limits the number of accepted `channel` tag values for a metric group:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;

@Configuration
public class MetricsConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> metricsCustomizer() {
        return registry -> registry.config()
                .commonTags("application", "orders-api")
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "business.orders.created",
                        "channel",
                        5,
                        MeterFilter.deny()
                ));
    }
}
```

This filter is an additional guardrail when too many new tag values appear. It does not replace input normalization and allow-list design in the business layer. Check the import APIs for the Spring Boot version you are using; if the project already has a `MeterRegistryCustomizer`, integrate the configuration into the existing bean instead of creating duplicate configurations.

## Testing Instrumentation

Metrics are part of operational behavior, so you should verify at least three things: the meter is registered with the right name, operations change the measurement as expected, and tags only accept defined values.

`SimpleMeterRegistry` is useful for unit tests because it stores meters in memory and does not require connecting to an external backend:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderMetricsTest {
    @Test
    void recordsCreatedOrders() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Counter counter = registry.counter(
                "business.orders.created",
                "channel", "web"
        );

        counter.increment();

        assertThat(counter.count()).isEqualTo(1.0);
        registry.close();
    }
}
```

In real tests, instantiate the `OrderMetrics` class with `SimpleMeterRegistry`, invoke the instrumentation method, and query the meter from the registry to verify the result. For a timer, you can check `count()` after recording; for a summary, check `count()` and `totalAmount()`; for a gauge, update the observed object and verify the new value.

Unit tests do not prove the export endpoint works. You should have integration tests at an appropriate level to confirm that Spring creates the right registry, the metrics endpoint is exposed as configured, and names/tags are translated as expected. In staging, also verify that Prometheus scrapes successfully and metrics appear with the desired labels.

Points to keep in mind when testing:

- Do not rely on gauge sampling order; only assert the value at the time of reading.
- For timers, avoid asserting an exact absolute duration because test execution times vary. Verify recording count and appropriate units.
- Each test should use its own registry or properly reset state so test data does not leak between tests.
- Test both success and failure cases to ensure timers are always stopped and the `outcome` tag reflects the right result.
- Verify that unknown input values are normalized into a defined group instead of creating unbounded new tags.

## Reading Metrics to Understand Operational Health

Metrics are only useful when interpreted around operational questions. A common approach is tracking four key service signals:

| Signal | Question | Common meters or metrics |
|---|---|---|
| Traffic | How many requests is the system receiving? | Rate from counter or HTTP request count |
| Errors | How many requests fail? | Counter by outcome/status and error rate |
| Latency | How long do requests take? | Timer, p95/p99, or histogram |
| Saturation | Which resources are nearing their limits? | Gauges of queues, thread pools, connection pools, and resource usage |

For example, if traffic increases while latency and error rate remain steady, the service is likely handling load well. If traffic is flat but p95 increases and queue size keeps climbing, a downstream component may be becoming a bottleneck. If error rate spikes while the connection pool is nearly exhausted, check database connections or dependent services.

Do not read a single metric in isolation and jump to a root cause. Metrics tell you what is changing; logs and traces help investigate the specific event or request causing that change. Combining all three signals bridges anomaly detection and root-cause analysis.

### Common Interpretations

- **Counter rising rapidly**: check the rate over a time window and compare against normal traffic. A large cumulative value alone is not necessarily a sign of an error.
- **Timer p95 rising**: a significant portion of requests is slowing down. Compare p50, p95, and p99 to determine whether the issue affects everyone or a small subset.
- **Timer count dropping unexpectedly**: traffic may have dropped, scraping may be interrupted, or requests are no longer hitting the instrumented path. Check traffic and collection status before concluding.
- **Queue gauge rising continuously**: enqueue rate is outpacing processing rate. Check worker count, processing time, and consumer errors.
- **DistributionSummary changing**: payloads or work sizes may be growing, increasing memory, network, or processing time.

Histograms and percentiles must be configured deliberately. Histograms create additional bucket time series, but allow the backend to aggregate percentiles across multiple instances. Per-instance percentiles cannot be accurately aggregated into a cluster-wide percentile by averaging the percentiles. Choose the export method based on analysis goals and storage cost.

## Common Design Mistakes

**Putting unique IDs into tags.** Every user or order creates a separate time series, causing cardinality to grow rapidly. Use logs or traces when you need to trace individual entities.

**Using a counter for current state.** Counters do not decrease; open connections and queued tasks should be represented by gauges.

**Using a gauge for events that occurred.** Gauge values can be missed between two scrapes. If you need total event counts, use a counter.

**Timing manually and forgetting to stop the timer on exceptions.** Use `Timer.record(...)` or a `try/finally` block with `Timer.Sample` so every execution path completes the measurement.

**Registering meters with inconsistent names or tags.** Multiple names for the same concept make dashboards hard to maintain. Define a metric contract covering name, unit, meter type, tags, and semantics.

**Creating new meters per request with arbitrary tag values.** Meters are managed by the registry by meter identity; unbounded inputs can make the number of meters grow continuously. Normalize tags before registering or looking up meters.

**Relying solely on automatic metrics.** JVM and HTTP metrics cannot replace business measurements. Measure the core operations users and operations teams care about.

**Enabling all histograms without considering cost.** Histograms and many tag dimensions increase time series count. Only enable them for metrics needing distribution analysis, pick appropriate buckets, and monitor backend impact.

## Process for Adding a New Metric to an Application

Before writing code, answer the following questions:

1. **What operational question needs to be answered?** For example: successful orders created per minute or p95 order creation time?
2. **What quantity needs to be measured?** Cumulative event, current state, duration, or numeric distribution?
3. **Which meter type expresses it best?** Choose counter, gauge, timer, or distribution summary.
4. **What name and unit are clear?** Use a stable, descriptive name without embedding dynamic values in the name.
5. **Which tags are truly necessary?** Estimate cardinality as the product of possible values for each tag.
6. **At which boundary should it be measured?** Choose clear start and end points, especially with transactions, retries, and asynchronous processing.
7. **Where will it be tested and observed?** Write unit tests, check the export endpoint, and verify dashboards can query the metric.

A good metric has an understandable name, clear unit, bounded tags, and answers a concrete question. If you do not know who will use a metric or what decision will change because of it, revisit the requirement before adding the measurement.

## Conclusion

Micrometer provides a unified metrics API for JVM applications, decoupling instrumentation code from monitoring backends. `MeterRegistry` manages meters; `Counter` counts events, `Gauge` observes current state, `Timer` measures duration, and `DistributionSummary` measures numeric value distributions. Spring Boot Actuator integrates the registry, provides baseline metrics, and exposes endpoints for monitoring systems to collect.

To make metrics operationally valuable, clearly define the meaning of each measurement, choose tags with bounded cardinality, test recording behavior, and read signals in the context of traffic, errors, latency, and saturation. When done right, metrics become an actionable observability tool rather than just a set of numbers emitted from the application.
