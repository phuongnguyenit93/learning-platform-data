# Prerequisites and Learning Path from Simple Measurements to Practical Integration

Micrometer provides a unified measurement API for Java applications. Instead of letting business code depend directly on Prometheus, Datadog, or a specific monitoring system, applications record measurements through Micrometer meters. A registry suited to the deployment environment converts those measurements into a format the monitoring system can collect.

In this module, the goal is to know how to formulate operational questions, choose the right meter type, attach tags in a controlled way, integrate with Spring Boot, export metrics, and verify results. Start from a small measurement in Java code, then expand to a running application and monitoring system.

## 1. Prerequisites Before Starting

You do not need deep knowledge of a specific monitoring platform to learn Micrometer. However, some foundational knowledge will help you understand measurements and avoid recording inaccurate data.

- **Basic Java:** knowing how to create classes, inject dependencies, use interfaces, and work with numeric types. Examples below use `AtomicInteger`, lambdas, and `Supplier`.
- **Basic Spring Boot:** understanding dependency injection, beans, and how to configure applications using `application.yml` or `application.properties`.
- **HTTP and backend applications:** knowing requests, responses, status codes, endpoints, and the lifecycle of handling a request.
- **Operational concepts:** distinguishing throughput, latency, error rate, resource utilization, and current system state.
- **Basic understanding of time-series data:** understanding that metrics are collected repeatedly over time; a single data point is rarely enough to conclude whether a system is healthy or experiencing an incident.

If you are not yet familiar with Prometheus or a similar tool, you can still learn the API and test with `SimpleMeterRegistry`. This registry stores measurements in memory, making it suitable for observing meter behavior in examples and tests.

## 2. Understanding Micrometer's Metric Model

Micrometer organizes measurement around three concepts:

1. **Meter** describes the quantity to measure, such as orders created or order processing time.
2. **Tag** adds a classification dimension with a finite set of values, such as sales channel or processing outcome.
3. **MeterRegistry** manages meters and provides a way to export data to the corresponding monitoring system.

For example, the metric `app.orders.created` with tag `channel=web` represents the number of orders created from the web channel. The same metric name with `channel=mobile` is a different time series. The metric name and the entire set of tags identify a time series; therefore, each new tag value can increase the number of series the system must store and query.

Micrometer keeps the measurement API decoupled from backends. Application code typically works with `MeterRegistry`, `Counter`, `Timer`, or `Gauge`; the concrete registry is responsible for converting data into the format of Prometheus or another system. This structure allows changing backends with minimal impact on business code.

## 3. Choosing the Right Meter Type

The following four meter types form the foundation of most application measurements.

| Meter type | Question to answer | Appropriate examples | Notes |
| --- | --- | --- | --- |
| `Counter` | How many events have occurred? | Orders created successfully, failed email sends | Only increases; do not use to represent values that can decrease. |
| `Gauge` | What is the current value? | Requests currently in flight, items in a queue | Reads state at collection time; do not use to count total events. |
| `Timer` | How long does an operation take and how many times is it executed? | Order processing duration, external service call | Records duration and count; can configure histograms or percentiles. |
| `DistributionSummary` | How are recorded values distributed? | Payload size, records in a batch | Records distribution of numeric quantities that are not necessarily time. |

### 3.1. Counter: Counting Cumulative Events

A counter fits events that only increase over time. For example, after each successful order creation, call `increment()` once. If you need to count both successes and failures, you can use one metric with a `result` tag having two fixed values, or two separate metrics with clear names.

Do not decrement a counter when an order is canceled. If business logic needs to know how many orders currently exist, that is a current state and should be measured with a gauge or derived from appropriate business data. In systems like Prometheus, you usually care about the counter's rate of increase over a time window (`rate`) rather than looking only at the cumulative total since process startup.

### 3.2. Gauge: Measuring Current State

A gauge fits quantities that can increase or decrease, such as in-flight requests or queue length. A gauge reads the value of an object at the time the registry collects measurements.

The observed object needs a long enough lifecycle to remain alive when the metric is read. A common approach is holding an `AtomicInteger` or state object inside an application-scoped bean, registering the gauge once, and updating that object as state changes. Avoid creating a temporary object solely to register a gauge, because the gauge needs a reference to the actual state being observed.

### 3.3. Timer: Measuring Operation Duration

A timer is for operations with execution duration. Beyond duration, a timer also records execution count and total time. Depending on registry configuration, you can export histograms or percentiles to analyze latency.

Measuring duration with a timer helps answer questions such as: how many operations occur per minute, how average time is changing, or within how long 95% of operations complete. When an operation can throw exceptions, use the `record` API so duration is still recorded when execution ends with an error.

### 3.4. DistributionSummary: Measuring Value Distributions

DistributionSummary has usage similar to a timer, but for arbitrary numeric values. For example, an application can record payload size in bytes or item count per batch. A summary tells you sample count, total value, and configured distribution information.

Do not use a summary merely to hold a single current state value. If the question is “how many items are currently in the queue?”, a gauge fits better. If the question is “how many items does each batch typically contain and what is the batch size distribution?”, a distribution summary fits better.

## 4. Practical Path from Java to a Real Application

You can learn in the following sequence. Each step yields a verifiable result before moving to the next step.

```mermaid
flowchart TD
    A[Formulate an operational question] --> B[Choose Counter, Gauge, Timer, or Summary]
    B --> C[Register meter via MeterRegistry]
    C --> D[Verify with SimpleMeterRegistry]
    D --> E[Integrate Spring Boot Actuator]
    E --> F[Add metrics export registry]
    F --> G[Limit tags and cardinality]
    G --> H[Observe dashboards and queries]
```

### Step 1: Start with a Concrete Question

Before writing code, describe what you want to know. For example:

- “How many orders are created successfully per minute?”
- “How many orders are currently being processed?”
- “How is the 95th percentile order processing time changing?”
- “What is the typical payload size in bytes?”

From the question, identify the quantity, unit, and recording point. A successful event should only be counted after business logic confirms success. Processing time should span the exact work segment to measure. The unit of a quantity must be consistent, such as bytes for payload size and seconds for duration.

### Step 2: Get Familiar with MeterRegistry

In an application, depend on the `MeterRegistry` abstraction. Do not let business classes construct or depend directly on a backend-specific registry.

Simple example with a counter:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter ordersCreated;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("app.orders.created")
                .description("Number of successfully created orders")
                .register(registry);
    }

    public void recordCreated() {
        ordersCreated.increment();
    }
}
```

The bean holds a reference to the registered counter and reuses it when the event occurs. In business code, call `recordCreated()` at the point where the order has been created successfully. Naming should describe the quantity and business meaning; the description helps readers of the registry understand what the metric measures.

### Step 3: Add Tags with Bounded Value Sets

Tags allow slicing a metric along a meaningful dimension. For example, order counts can be split by `channel`. Valid values should be bounded, such as `web`, `mobile`, `partner`, and `other`.

```java
public void recordCreated(MeterRegistry registry, String channel) {
    String boundedChannel = switch (channel) {
        case "web", "mobile", "partner" -> channel;
        default -> "other";
    };

    registry.counter("app.orders.created", "channel", boundedChannel)
            .increment();
}
```

The snippet above demonstrates normalizing inputs to a fixed set of values. On high-traffic code paths, you can pre-create and retain meters for each known value to reduce repeated meter lookups. Whichever approach you choose, the tag value set must still remain controlled.

### Step 4: Measure Duration and Concurrency Simultaneously

The following example combines a timer and a gauge. `Timer` measures processing duration; `Gauge` reads the count of currently running tasks. `finally` ensures the state counter is decremented even if the operation throws an exception.

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
public class OrderProcessingMetrics {
    private final AtomicInteger inFlight = new AtomicInteger();
    private final Timer processingTimer;

    public OrderProcessingMetrics(MeterRegistry registry) {
        this.processingTimer = Timer.builder("app.orders.processing")
                .description("Time spent processing an order")
                .publishPercentileHistogram()
                .register(registry);

        Gauge.builder("app.orders.inflight", inFlight, AtomicInteger::get)
                .description("Number of orders currently being processed")
                .register(registry);
    }

    public <T> T measure(Supplier<T> operation) {
        inFlight.incrementAndGet();
        try {
            return processingTimer.record(operation);
        } finally {
            inFlight.decrementAndGet();
        }
    }
}
```

Here `inFlight` is retained inside the bean, so the gauge continues reading the current state. Histograms are enabled so the backend can aggregate buckets and compute percentiles across multiple instances. Histograms increase the number of time series, so only enable them for measurements with clear operational value.

### Step 5: Measure the Distribution of Non-Time Data

Example recording batch size:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class BatchMetrics {
    private final DistributionSummary batchSize;

    public BatchMetrics(MeterRegistry registry) {
        this.batchSize = DistributionSummary.builder("app.orders.batch.size")
                .baseUnit("items")
                .description("Number of orders in a processed batch")
                .publishPercentileHistogram()
                .register(registry);
    }

    public void recordBatchSize(int size) {
        if (size < 0) {
            throw new IllegalArgumentException("Batch size cannot be negative");
        }
        batchSize.record(size);
    }
}
```

`baseUnit` explicitly states the unit of measurement. For size data, use a consistent representation across the entire application—for example, always use bytes rather than mixing bytes and kilobytes.

## 5. Integrating Micrometer with Spring Boot

Spring Boot Actuator helps applications provide operational endpoints and auto-configure many common metrics. When a `MeterRegistry` is in the context, beans can inject the registry to register business metrics.

With Maven, two common dependencies when exporting metrics via the Prometheus endpoint are:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Dependency versions should be managed by the project's Spring Boot dependency management. When the corresponding registry is added to the classpath, Spring Boot can auto-configure the registry and integrated endpoints.

Example `application.yml` configuration to expose the Prometheus endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: order-service
```

After the application starts, the endpoint is typically at `/actuator/prometheus`. Inspect this endpoint from an appropriate environment and verify that custom metrics appear alongside metrics provided by Spring Boot or integrated libraries. Metrics endpoints can reveal operational details; expose only what is necessary and apply security controls suited to the deployment environment.

Spring Boot and libraries can provide built-in measurements for the JVM, memory, CPU, HTTP server, datasource, or cache depending on dependencies and configuration. These automatic metrics help observe platform health. Business metrics are added by the development team to answer product-specific questions, such as orders created successfully or processing time of a business step.

Prometheus typically operates on a pull model: the Prometheus server periodically scrapes the application's metrics endpoint. For other backends, you can add the corresponding Micrometer registry. Business code should still depend on the common API to avoid tightly coupling application logic to the data transport mechanism.

## 6. Controlling Tags and Cardinality

Cardinality is the number of distinct time series created. For a metric, each different tag combination can create a time series. If a metric has a `method` tag with 5 values, `status` with 6 values, and `region` with 4 values, the maximum number of combinations can be 5 × 6 × 4 = 120 series. Adding a tag with tens of thousands of values can cause the number of series to grow very rapidly.

Prefer tags with small, stable value sets that help answer operational questions:

- `method`: GET, POST, PUT, DELETE.
- `status`: bounded status groups or status codes.
- `result`: success, error, timeout.
- `channel`: web, mobile, partner, other.
- `region`: region codes from a configured list.

Avoid putting values that vary per request or per user into tags:

- user ID, order ID, email, or session ID;
- request ID, trace ID, or transaction ID;
- full URLs containing dynamic IDs or query strings;
- exception messages, search queries, or free-form input data.

For example, use the route template `/orders/{id}` rather than the concrete URL `/orders/12345`. If you need to investigate a specific request, logs or distributed traces are a better fit than metrics. Metrics should keep dimensionality low so they can be aggregated over time and across multiple instances.

Several practical principles:

1. Define the list of valid values for each tag right at the instrumentation point.
2. Normalize unknown values into a group such as `other` or `unknown`.
3. Do not add a tag merely because the data is available in the request; define the question to answer first.
4. Monitor meter and time series counts after deployment.
5. Consider Micrometer filters that cap tag or meter counts as an additional guardrail; filters do not replace designing tags properly from the start.

High cardinality increases memory, storage costs, data transfer volume, and query complexity. This is a design issue directly in instrumentation code, not solely a monitoring system configuration issue.

## 7. Testing Instrumentation

Metrics are part of the observable behavior of an application, so they should be tested just like testing the output of any other component. For unit tests, `SimpleMeterRegistry` allows checking increments, durations, and gauge values without running Prometheus.

Example testing a counter:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderMetricsTest {
    @Test
    void recordsCreatedOrders() {
        try (var registry = new SimpleMeterRegistry()) {
            var counter = registry.counter("app.orders.created");

            counter.increment();
            counter.increment();

            assertThat(counter.count()).isEqualTo(2.0);
        }
    }
}
```

In tests for a real class, instantiate that class with `SimpleMeterRegistry`, invoke the instrumentation method via the business behavior under test, and read the meter from the registry. This verifies the code records the right metric and tags. For a timer, you can check `count()` and `totalTime(...)`; for a gauge, update the state object and check `value()`.

Beyond unit tests, integration tests should verify the following:

- The Spring context initializes the registry and injects the right beans.
- Business metrics appear at the endpoint after executing the corresponding operation.
- Tags have the right names and only accept permitted values.
- Endpoints are exposed and accessible only according to the application's security configuration.
- Failed operations still record the timer and update gauge state properly.

Do not write tests that depend on overly precise actual execution durations. For timers, assert the recording count and generous time bounds, or verify the API is invoked deterministically. The goal is to verify instrumentation, not benchmark the test runner machine.

## 8. Reading and Interpreting Measurements

After metrics are exported, read them against your original questions. Several common interpretations:

| Question | Measurement to observe | How to read |
| --- | --- | --- |
| How is order traffic changing? | Counter `app.orders.created` | Observe the rate of increase over a time window, optionally grouped by `channel`. |
| How many orders are in progress? | Gauge `app.orders.inflight` | Read the current value and see whether it grows persistently. |
| Is processing latency worsening? | Timer `app.orders.processing` | Track percentiles like p95/p99 alongside throughput; percentiles require appropriate histograms to aggregate across instances. |
| What size are batches typically? | DistributionSummary `app.orders.batch.size` | Check count, sum, and distribution; compare against the application's batch limits. |

With Prometheus, an illustrative query for order creation rate by channel can be:

```promql
sum by (channel) (rate(app_orders_created_total[5m]))
```

A query for the 95th percentile of a timer when histograms are exported can take the form:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(app_orders_processing_seconds_bucket[5m]))
)
```

The metric names in the examples follow common Prometheus conventions; the registry can normalize names and units. Inspect `/actuator/prometheus` directly to confirm actual names before writing dashboard queries or alerts.

Percentiles calculated separately per instance cannot always be accurately aggregated into a cluster-wide percentile. When aggregating percentiles across multiple instances is needed, histogram buckets are a better choice. Enabling histograms also increases the number of time series, so weigh required accuracy against collection cost.

Do not draw conclusions from a single metric in isolation. For example, an increase in in-flight requests may be due to normal traffic growth; if p95 latency and error rate rise at the same time, that is a signal warranting deeper investigation. Useful dashboards typically combine throughput, latency, errors, and resource utilization to provide context.

## 9. Common Mistakes When Getting Started

- **Choosing the wrong meter:** using a counter for queued counts, or using a gauge to count total events. Determine whether the quantity is a cumulative event or current state.
- **Measuring at the wrong business boundary:** incrementing a counter before a transaction succeeds makes the figure reflect attempts rather than created orders. Place recording points in alignment with metric semantics.
- **Registering gauges with temporary objects:** objects no longer strongly referenced can prevent the gauge from reading desired state. Keep state objects alive alongside the bean.
- **Attaching dynamic tags:** putting IDs, full URLs, or exception messages into tags causes cardinality to grow uncontrollably. Normalize to finite value groups.
- **Enabling histograms indiscriminately:** histograms help analyze distributions but increase data volume. Only enable them for metrics needing percentile or bucket analysis.
- **Inconsistent units:** mixing bytes with kilobytes or milliseconds with seconds makes dashboards hard to compare. Choose clear units and use them consistently.
- **Checking only that the endpoint responds:** a working endpoint does not prove business metrics are recorded accurately. Verify names, tags, counts, and values.
- **Equating metrics with logs and traces:** metrics provide trends and aggregations; logs and traces help investigate details of a specific event or request. The three data types complement each other.

## 10. Introductory Completion Checklist

You have mastered the fundamentals when you can independently accomplish the following:

- [ ] Express an operational question as a quantity with a clear unit and recording point.
- [ ] Choose correctly among `Counter`, `Gauge`, `Timer`, and `DistributionSummary`.
- [ ] Inject `MeterRegistry` and register meters with meaningful names.
- [ ] Use tags with finite value sets and explain the resulting cardinality.
- [ ] Test counters, timers, and gauges using `SimpleMeterRegistry`.
- [ ] Configure Spring Boot Actuator and confirm metrics appear on the endpoint.
- [ ] Read counter increase rates, gauge state, and duration or size distributions.
- [ ] Explain why metrics need to be combined with logs, traces, and operational context.

Once you have completed these steps, you can continue to deeper topics such as backend-specific metric naming conventions, configuring histograms and percentiles as needed, filtering meters with `MeterFilter`, instrumenting JDBC or HTTP clients, and integrating metrics into dashboards and alerts in your deployment environment.
