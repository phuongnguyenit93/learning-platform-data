# Manual Instrumentation, Library Instrumentation, and Framework Auto-Instrumentation

Micrometer provides a unified model for recording metrics in Java applications. An application can create measurements directly inside business logic, receive measurements from libraries it uses, or rely on the framework to auto-configure instrumentation at standard integration points such as the HTTP server, JVM, and connection pools.

These three approaches address different layers of observability. Manual instrumentation expresses things only the application understands, such as the number of orders created or payment processing time. Library instrumentation observes the internal state of an existing component. Framework auto-instrumentation collects standard metrics without requiring code at every call site. A well-operated system typically combines all three.

## 1. Where Do the Three Instrumentation Approaches Differ?

### Manual instrumentation in application code

Manual instrumentation is when developers explicitly call the Micrometer API at the moment an event happens or an operation completes. The application decides the metric's meaning, when it is recorded, the meter type, and the label set.

Examples:

- Incrementing a counter when an order is successfully confirmed.
- Measuring the duration of a payment gateway call.
- Recording order values into a distribution summary.
- Observing the current number of items in a processing queue.

This approach fits measurements carrying business meaning or custom application flows. In return, application code is responsible for naming, labeling, recording at the right moment, and avoiding excessive meter creation.

### Library or binder instrumentation

An instrumentation library already knows how to observe a specific component and translate that component's state into Micrometer meters. The observed component might be the JVM, memory, class loaders, executors, caches, connection pools, or a client with Micrometer support.

Micrometer defines the `MeterBinder` interface so a binder can register its meters into a `MeterRegistry`. Many binders are built into the Micrometer ecosystem. Applications can use them without writing code to read internal component state themselves.

For example, JVM binders can register metrics for memory, class loaders, and processors. A cache integration can record hits, misses, and cache size if that cache implementation supports the corresponding measurements.

This approach is suitable when a component already has reliable instrumentation. Measurement quality and scope depend on the binder as well as the observability exposed by the underlying library.

### Framework auto-instrumentation

The framework can automatically discover supported components, create required meters, and manage registration lifecycles. With Spring Boot Actuator, common metrics configurations are wired automatically when matching dependencies are on the classpath.

For example, Spring Boot can provide metrics for the HTTP server, JVM, process, datasources, and certain integrated caches or clients. The application does not need to call counters or timers on every request to get those standard measurements.

Auto-instrumentation reduces boilerplate and produces consistent measurements. However, the framework only understands the integration points it supports. It cannot infer a business event such as "order accepted" or "payment rejected due to quota limit".

### Quick comparison

| Criterion | Manual Instrumentation | Via Library/Binder | Framework Auto-Instrumentation |
|---|---|---|---|
| Who defines the metric? | Application development team | Instrumentation library author | Framework and integrations |
| Best-suited scope | Business logic, custom processing flows | Internal component state | Standard integration points |
| Configuration location | Inside application code | Binder or library configuration | Auto-configuration |
| Customizability | High | Per binder API | Via supported properties and extensions |
| Initial effort | Requires design and coding | Usually low | Usually low |
| Primary risk | Recording at the wrong time, uncontrolled labels | Missing metrics or duplicate registration | Assuming all business logic is already measured |

These approaches can coexist within the same application. A binder may be auto-discovered by the framework; thus "via library" describes where instrumentation is defined, while "framework auto-instrumentation" usually describes how instrumentation is configured and managed.

## 2. Metrics Flow in the Micrometer Architecture

Whether a meter is created manually, from a binder, or via auto-configuration, data typically flows through the same pipeline:

```text
Business logic ────────┐
Library binder ────────┼──> MeterRegistry
Framework ─────────────┘         |
                                 v
                          MeterFilter / tags
                                 |
                                 v
                        Backend-specific registry
                                 |
                                 v
                   Prometheus, metrics backend...
                                 |
                                 v
                     Dashboards and alerts
```

`MeterRegistry` is the registration and access point for meters. Counters, gauges, timers, and distribution summaries are registered into the registry. Recording calls update the corresponding meters; a specialized registry translates measurements into a format understood by the monitoring system.

`MeterFilter` can normalize or reject meters, add common labels, and cap the number of label values. It acts as an extra safeguard, yet proper label design from the outset remains the responsibility of whoever writes the instrumentation.

Two actions must be distinguished:

1. **Registering a meter:** declaring a measurement with a specific name, type, and label set.
2. **Recording or reading a value:** incrementing a counter, recording duration into a timer, recording a value into a summary, or reading current state through a gauge.

Normally, meters with the same name and the same label set are recognized by the registry as the same meter. Therefore, do not generate new metric names or new labels per request.

## 3. Manual Instrumentation with Micrometer Meters

Before picking an API, identify the operational question to answer. A useful metric must have a clear meaning, an appropriate unit, and a consistent recording point.

### Counter: counting cumulative events

A counter increases monotonically as events occur. It is suited for counting created orders, successful executions, or failed operations.

```java
registry.counter(
    "orders.created",
    "channel", "web"
).increment();
```

Counters are typically interpreted by their rate of increase over a time interval, such as orders per second. Do not decrement a counter to represent waiting items; current state is a case for a gauge.

If a timer already records operation completions, the timer's `count` field already provides that count. Avoid creating a redundant counter just to count the same completions.

### Gauge: reading state at observation time

A gauge reflects a value that can rise or fall, such as queue length, active connections, or waiting tasks.

```java
Gauge.builder("jobs.queue.depth", queue, BlockingQueue::size)
    .description("Number of jobs waiting to be processed")
    .register(registry);
```

Gauges typically read values from an object held in memory. Keep a strong reference to the measured object for as long as observation is needed. Some gauge implementations hold a weak reference; if the object is garbage-collected, the gauge may stop providing expected values.

Do not update a gauge by manually incrementing or decrementing it like a counter. Let the gauge reader fetch the current state from the authoritative data source.

### Timer: measuring duration and execution count

A timer measures execution time while also recording completion counts. Timers are well suited for payment processing duration, external service calls, or background job execution.

```java
Timer paymentTimer = Timer.builder("orders.payment.duration")
    .description("Payment processing duration")
    .publishPercentileHistogram()
    .register(registry);

paymentTimer.record(() -> paymentGateway.charge(order));
```

`record` wraps the operation to measure and logs the duration when the operation finishes. This avoids forgetting to record on either the success or error path. If you need to attach labels depending on execution outcome, use `Timer.Sample` and stop the sample with a timer carrying the normalized label set.

A timer provides at least observation count and total time. The backend can use histograms to compute percentiles over aggregated datasets. Percentiles computed locally in each registry cannot always be merged accurately across multiple instances; when system-wide percentiles are needed, choose histogram buckets compatible with the backend.

### Distribution summary: measuring the distribution of a quantity

A distribution summary records values that are not necessarily durations, such as payload size, record count in a batch, or order value.

```java
DistributionSummary orderValue = DistributionSummary
    .builder("orders.value")
    .description("Order value")
    .baseUnit("VND")
    .register(registry);

orderValue.record(order.totalAmount());
```

A summary can provide count, sum, and distribution statistics depending on registry configuration. Use a timer for durations since timers have time-unit conventions and tailored APIs; use a summary for other quantities.

### Encapsulating business instrumentation

Avoid scattering metric names and label strings across services. A small dedicated metrics class keeps conventions in one place and makes business flows easier to read.

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class OrderMetrics {
    private final MeterRegistry registry;
    private final Timer paymentTimer;
    private final DistributionSummary orderValue;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.paymentTimer = Timer.builder("orders.payment.duration")
            .description("Payment processing duration")
            .publishPercentileHistogram()
            .register(registry);
        this.orderValue = DistributionSummary.builder("orders.value")
            .description("Order value")
            .baseUnit("VND")
            .register(registry);
    }

    public void orderCreated(String channel) {
        registry.counter(
            "orders.created",
            "channel", normalizeChannel(channel)
        ).increment();
    }

    public <T> T recordPayment(Supplier<T> operation) {
        return paymentTimer.record(operation);
    }

    public void recordOrderValue(double amount) {
        orderValue.record(amount);
    }

    private String normalizeChannel(String channel) {
        return switch (channel) {
            case "web", "mobile", "partner" -> channel;
            default -> "other";
        };
    }
}
```

The service uses `recordPayment` to wrap the payment gateway call; calls `orderCreated` where the order is actually created and committed; and calls `recordOrderValue` once the order amount is determined. If the event happens inside a transaction, record the counter in an after-commit callback or via an event listener running after commit. That way, a rolled-back transaction will not cause metrics to report a successful event that never took effect.

## 4. Library Instrumentation and MeterBinder

When measuring an infrastructure component, first check whether that library provides a Micrometer binder or integration. Using a binder ensures the application follows the measurement design built by the library instead of reading internal fields or inferring state manually.

Example of registering several JVM binders in a plain Micrometer application:

```java
new ClassLoaderMetrics().bindTo(registry);
new JvmMemoryMetrics().bindTo(registry);
new ProcessorMetrics().bindTo(registry);
```

Each binder registers a group of meters into the registry. In Spring Boot, many common binders are already managed by auto-configuration; register manually only when truly needed and after confirming the binder is not already registered elsewhere.

Common integration groups include:

- **JVM:** heap and non-heap memory, class loaders, garbage collection, CPU, and process.
- **Executors and thread pools:** active tasks, queues, thread counts, and pool status when exposed by the library.
- **Caches:** hits, misses, evictions, and cache size.
- **Datasources and connection pools:** active connections, idle connections, usage, and wait times if supported by the integration.
- **Clients or messaging:** request counts, errors, durations, and consumption state when the library provides corresponding instrumentation.

A binder typically has its own registration lifecycle. Register it once in application configuration or let the framework manage it as a bean. Do not instantiate a new binder on every request, and avoid enabling multiple integrations simultaneously that write the same meters and cause duplicate data.

If an internal component owned by the team is used in multiple places, its instrumentation can be packaged as a `MeterBinder` implementation. This is still purposeful custom instrumentation, yet it separates measurement logic from call sites and enables reuse. Do this only when component boundaries are clear; for a simple business event, calling a meter in the service is usually easier to understand.

## 5. Auto-Instrumentation with Spring Boot

Spring Boot Actuator integrates Micrometer and provides auto-configuration for many standard metric groups. A common setup with Prometheus includes two dependencies:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Dependency versions should be managed by the project's Spring Boot dependency management. You can then configure endpoints and common labels in `application.properties`:

```properties
management.endpoints.web.exposure.include=health,info,prometheus
management.metrics.tags.application=orders-service
```

When the Prometheus registry is present and the endpoint is exposed, metrics can be fetched at `/actuator/prometheus`. Expose only necessary endpoints and place them behind access controls suited to the deployment environment.

Depending on Spring Boot version, dependencies, and active components, auto-configuration may provide metric groups such as:

- Server-side HTTP requests, typically under the meter name `http.server.requests`.
- JVM, process, and system metrics.
- Metrics for supported datasources or connection pools.
- Cache metrics and several integrated clients.
- Binders or `MeterBinder` beans provided by the application.

Exact meter names, tags, and metric sets can vary across versions and integrations. Inspect the application's actual metrics endpoint rather than assuming every dependency auto-generates the exact same set of meters.

Auto-configuration does not replace business instrumentation. The framework knows how long an HTTP request took, yet it does not know whether that request created a valid order or was rejected due to a quota rule. Those events must be measured at the business layer.

## 6. Choosing the Right Instrumentation Layer

You can use the following questions to decide:

| Question to Answer | Appropriate Approach |
|---|---|
| How many orders are confirmed per minute? | Manual counter at the confirmation point |
| How long does a business operation take? | Manual timer wrapping the operation |
| How many jobs are currently queued? | Gauge or the queue's binder |
| How much heap is the JVM using? | JVM binder or auto-configuration |
| How many connections remain in the connection pool? | Datasource binder/integration or auto-configuration |
| Which HTTP endpoints have high latency? | Framework automatic HTTP metrics |
| What is the cache hit/miss ratio? | Cache binder or integration |

A practical selection workflow:

1. Identify the operational question and the unit to measure.
2. Check whether the framework or existing libraries already provide a corresponding meter.
3. If the measurement carries business meaning, add manual instrumentation at the exact point where the event occurs.
4. If the measurement belongs to a component's internal state, prefer an official binder.
5. Inspect actual meter names, tags, and series counts after application startup.
6. Test both recorded values and label conventions.

Before adding a new meter, check whether an existing timer or auto-configured meter already answers the same question. Duplicate measurements make dashboards harder to interpret and lead operators to compare two metrics with different boundaries.

## 7. Controlling Labels and Cardinality

Every combination of metric name and label values can create a distinct time series. When a metric has multiple labels, series count grows with the combinations of those label values. Histograms also create additional series for buckets and related statistics.

For example, a metric with:

- `channel`: `web`, `mobile`, `partner` — 3 values.
- `result`: `success`, `failure` — 2 values.
- `region`: 5 fixed regions.

The maximum combinations are 3 × 2 × 5 = 30 series for that metric, before counting histogram buckets. Adding `order_id` with millions of values can cause series counts to explode.

Labels should describe a finite set of values meaningful for filtering or grouping data.

**Recommended:**

- `method`: GET, POST, PUT, DELETE.
- `status` or `outcome`: finite status groups.
- `channel`: web, mobile, partner, other.
- `uri`: route templates like `/orders/{id}`, not URLs containing actual IDs.
- `region`: region codes from a configured list.

**Avoid:**

- User IDs, order IDs, or request IDs.
- Emails, phone numbers, tokens, or sensitive data.
- Full URLs with query strings or paths containing actual IDs.
- Arbitrary exception text or error messages that vary per request.
- Free-form tenant names if the tenant count has no reasonable bound.

If input comes from outside, normalize it into known groups, as shown in `normalizeChannel` above. You can configure `MeterFilter` to cap the number of values for a tag as an extra safeguard:

```java
registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "orders.created",
        "channel",
        10,
        MeterFilter.deny()
    )
);
```

This limit prevents registering unbounded tag values for the specified meter. It does not make arbitrary label design safe: rejected values can prevent expected data from being recorded. Design finite label sets first, and use filters only as additional protection.

## 8. Testing Instrumentation

Instrumentation is testable behavior. A good test verifies that the right event increments the right meter, timers record completion counts, and labels hold normalized values.

`SimpleMeterRegistry` is useful for unit tests because it lets you read meters in-process without needing Prometheus or an external backend.

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderMetricsTest {
    @Test
    void recordsCreatedOrderWithNormalizedChannel() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderMetrics metrics = new OrderMetrics(registry);

        metrics.orderCreated("unknown-channel");

        double count = registry.get("orders.created")
            .tag("channel", "other")
            .counter()
            .count();

        assertEquals(1.0, count);
    }
}
```

Tests should cover key scenarios:

- Events are counted only after reaching the defined business state.
- Success and failure branches are recorded according to convention.
- Timers increment count when operations complete, including when ending with an exception if that is the intended behavior.
- Gauges reflect source state after state changes.
- Labels always belong to the allowed value set.
- No new meters are created per ID or per-call varying data.

Unit tests with `SimpleMeterRegistry` verify recording logic. An application-level integration test can verify the real registry, Prometheus endpoint, and common tag configuration. These two testing levels answer different questions: one verifies the application records measurements accurately, while the other verifies measurements are exported as the monitoring system expects.

## 9. Interpreting Operational Metrics

Metrics are valuable only when read with the right semantics.

### Event rate

Counters are cumulative values. When you need a rate, take the rate of increase over a time window. With Prometheus, a common expression for requests is:

```promql
sum(rate(http_server_requests_seconds_count[5m]))
```

Prometheus exported metric names depend on naming conversion rules and integration versions. Confirm the actual name on the endpoint before using this expression.

### Latency

Timers provide count and total duration; histogram buckets can support percentile calculations. In Spring Boot, histograms can be enabled for HTTP server requests using this property:

```properties
management.metrics.distribution.percentiles-histogram.http.server.requests=true
```

After confirming the Prometheus endpoint exposes the corresponding buckets, a p95 query typically looks like:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

If you need to compare endpoints, include the route label in the grouping, but only when routes are path templates with finite cardinality. Do not look only at averages: a group of slow requests can be hidden behind many fast ones.

### Saturation

Gauges for queues, active threads, or active connections help identify components nearing resource exhaustion. Read them alongside throughput and latency: a steadily growing queue while processing rate stays flat is typically a sign of system bottlenecking.

A single metric rarely explains a root cause. For example, rising latency might stem from a datasource, an external service, CPU, or a queue. Combining measurements across framework, library, and business layers narrows down the area to investigate.

## 10. Common Design Mistakes

- **Using a counter for current state:** counters do not fit open connections or queue length. Use a gauge.
- **Using a gauge for occurred events:** gauges only reflect values at sampling time. Use a counter or timer.
- **Creating redundant timers and counters:** timers already carry a count of recorded observations.
- **Recording metrics at the wrong time:** recording success before the transaction or business operation actually completes.
- **Putting identifying data into tags:** causes cardinality spikes and may expose sensitive information.
- **Registering meters in hot loops with varying names or tags:** generates many series and increases memory, scrape, and storage costs.
- **Enabling histograms for every metric without a goal:** histograms increase series counts and storage costs; enable them only when distribution analysis is needed.
- **Enabling instrumentation twice:** manual binders and auto-configuration may register the same group of meters.
- **Assuming the framework measures all business logic:** auto metrics primarily cover standard integration points, whereas business meaning must be defined by the application.

## 11. Pre-Production Instrumentation Checklist

- [ ] Each metric answers a specific operational question.
- [ ] Meter type matches the data: counter, gauge, timer, or distribution summary.
- [ ] Metric names are stable, meaningful, and contain no varying data.
- [ ] Labels have finite value sets and contain no IDs or sensitive data.
- [ ] Recording points reflect accurate business boundaries.
- [ ] Existing binders or auto-configuration have been checked to avoid duplicate measurement.
- [ ] Unit tests verify values and labels; integration tests verify the metrics export path when needed.
- [ ] Histograms and percentiles are enabled intentionally based on query requirements.
- [ ] Metrics endpoints are secured appropriately for the deployment environment.

When the three layers are combined properly, the framework provides a standard observability baseline, libraries provide measurements of infrastructure components, and business code adds signals only the application understands. Everything flows through Micrometer to be standardized, exported to the backend, and used in dashboards or alerts.
