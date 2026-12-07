# Separating Measurement Recording Code from Export Configuration

When adding metrics to a Java application, business code should describe **what is being measured**: the number of orders created, the time spent handling a request, or the number of open connections. Business code should not need to know whether metrics are sent to Prometheus, Datadog, or another monitoring system, nor should it decide server addresses, credentials, or export intervals.

Micrometer provides a common API layer to separate these two concerns. The instrumentation layer registers and updates meters through `MeterRegistry`; the application configuration layer provides the registry appropriate for the runtime environment and configures how metrics are exported. As a result, the same recording code can run with a test registry during local development and an export registry in deployed environments.

Within `OBSERVABILITY_INSTRUMENTATION_MICROMETER`, this architecture serves as the foundation for using counters, gauges, timers, and distribution summaries, integrating with Spring Boot, exporting metrics to monitoring systems, controlling cardinality, testing instrumentation, and interpreting operational measurements.

## 1. Two Concerns to Separate

Instrumentation and export are related, yet they answer two different questions:

| Concern | Question to Answer | Example |
| --- | --- | --- |
| Measurement recording (instrumentation) | Which events or states does the application need to measure? | Increment a counter when creating an order; measure processing time; read queued task count |
| Meter registration | What name, type, and tag set does the meter have? | `orders.created`, `orders.processing`, tag `channel=web` |
| Registry configuration | How are meters managed and transformed? | Select Prometheus registry; add common tags; apply filters and histogram policies |
| Data export | How does the monitoring system pull or receive metrics? | Prometheus scrape endpoint; another registry pushing data under its own configuration |

Instrumentation code describes the semantics of a measurement. The registry accepts meters, retains measurement data, and converts them into the format understood by the corresponding backend. The backend is where data is stored, queried, visualized, and alerted on.

```mermaid
flowchart LR
    A[Java business flow] --> B[Instrumentation layer]
    B --> C[Micrometer API]
    C --> D[MeterRegistry]
    D --> E[Registry adapter]
    E --> F[Monitoring system]
    G[Spring Boot configuration] --> D
    G --> E
```

A key point is that `MeterRegistry` is both the registration point and the access point for meters. Application code typically receives a registry via dependency injection, then creates or retrieves meters from that registry. The application does not need to instantiate a concrete registry such as `PrometheusMeterRegistry` inside a business service.

## 2. Place Instrumentation at Meaningful Boundaries

Record measurements where the event or operation actually happens. For example, an orders-created counter should be incremented after the order creation operation has been successfully accepted; a processing timer should wrap the exact piece of work described by the metric name. Avoid scattering meters across multiple layers in a way that counts the same event multiple times.

A small dedicated metrics class can hide Micrometer details from business services. This class still uses the Micrometer API, while the service calls methods that carry application-domain meaning.

```java
import java.util.function.Supplier;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter created;
    private final Timer processing;

    public OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("orders.created")
                .description("Number of orders created successfully")
                .tag("channel", "web")
                .register(registry);

        this.processing = Timer.builder("orders.processing")
                .description("Time spent processing an order")
                .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }

    public <T> T recordProcessing(Supplier<T> operation) {
        return processing.record(operation);
    }
}
```

A business service can use this class without knowing the concrete registry:

```java
public OrderResult createOrder(OrderCommand command) {
    return orderMetrics.recordProcessing(() -> {
        OrderResult result = orderRepository.create(command);
        orderMetrics.recordCreated();
        return result;
    });
}
```

The example above assumes `create` only returns after the order is successfully created. If business rules distinguish between accepted orders, successful payments, and completed orders, choose meter names and counter increment locations to match the exact event to observe. Do not reuse a single counter for different states.

`Timer` records both execution count and total duration, and can also provide duration distributions when configured. Therefore, you do not need to create a separate counter solely to count the same invocations already recorded by a timer, unless the two meters genuinely represent two different concepts.

### Choosing a meter by data semantics

| Meter Type | Use When | Example |
| --- | --- | --- |
| `Counter` | Counting monotonically increasing events | Orders created; failed processing attempts |
| `Gauge` | Observing a current value that can go up or down | Queued tasks count; active connections count |
| `Timer` | Measuring duration and execution count | Order processing duration; service call latency |
| `DistributionSummary` | Measuring the distribution of a non-time numeric quantity | Payload size; records per batch |

`Gauge` operates differently from `Counter` and `Timer`: it reads a value from a referenced object when the registry collects metrics. The tracked object must remain alive and accurately reflect the state to be measured. Do not create a gauge from a local variable about to be garbage-collected or from a snapshot value that is never updated.

## 3. Let Spring Boot Configure the Registry

With Spring Boot Actuator, an application can receive a `MeterRegistry` created by auto-configuration. Adding the corresponding registry dependency to the classpath enables Spring Boot to configure the appropriate adapter. For example, with Prometheus, a project typically includes two dependencies whose versions are managed by Spring Boot:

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

Avoid pinning a separate version for the Micrometer registry if the project already uses Spring Boot dependency management; let Spring Boot's bill of materials manage compatible library versions.

You can configure endpoints and common tags in `application.yml`:

```yaml
spring:
  application:
    name: order-service

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      application: ${spring.application.name}
```

When the Prometheus registry dependency and endpoint are configured properly, Actuator provides the `/actuator/prometheus` endpoint for Prometheus to scrape. Exposing endpoints should align with the security and network configuration of the deployment environment; expose only the endpoints actually needed.

If additional global configuration is needed in Java, you can declare a `MeterRegistryCustomizer`. Spring Boot applies this bean to the managed registry:

```java
import org.springframework.boot.actuate.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.micrometer.core.instrument.MeterRegistry;

@Configuration(proxyBeanMethods = false)
public class MetricsConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config()
                .commonTags("application", "order-service");
    }
}
```

In production applications, retrieve the service name from environment configuration or Spring properties rather than repeating a hardcoded string in multiple places. Appropriate common tags are typically application name, environment, or deployment region. Only add tags with controlled value sets.

Registry configuration is the right place for policies applied across many meters, such as limiting tags, filtering unwanted meters, or configuring histograms for a group of timers. Settings such as backend URLs, credentials, push intervals, and endpoints usually belong in deployment configuration or secret management. Do not pass those values into business service constructors.

## 4. Controlling Tags and Cardinality

Tags allow slicing a metric along a meaningful dimension, such as `channel`, `outcome`, or `region`. However, every combination of meter name and tag values can create a separate time series. When a tag takes too many distinct values, cardinality rises rapidly, increasing memory usage, storage cost, and query load on the monitoring system.

The following values are generally unsuitable as tags:

- User IDs, emails, order IDs, or request IDs.
- Raw URLs containing resource IDs; use route templates like `/orders/{id}` instead.
- Exception messages, SQL statements, or user-supplied strings.
- Timestamps, random values, or any data nearly unique per request.

Prefer finite, stable value sets such as `channel=web|mobile|partner` or `outcome=success|failure`. If input can contain values outside the expected list, normalize them into a bucket such as `other` before creating tags. Do not let arbitrary input data directly determine the number of meters.

You can add a filter in registry configuration as a defensive limit:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;

@Bean
MeterFilter limitOrderChannels() {
    return MeterFilter.maximumAllowableTags(
            "orders.created", "channel", 5, MeterFilter.deny());
}
```

This filter limits the number of accepted `channel` values for meters whose names start with `orders.created`; once the limit is exceeded, new meters are rejected according to the passed-in filter. This is an extra safeguard. Designing finite tags right in instrumentation remains the primary responsibility.

Do not use tags to store data meant for per-entity drill-down analysis. If you need to investigate a specific order, use logs or traces with a correlation ID; metrics should stay at an aggregated level to observe trends and system health.

## 5. Placing Distribution Policies in Configuration

For timers and distribution summaries, beyond count and total sum, a system may require histograms or threshold buckets to query percentiles and check SLOs. This is the metric's distribution policy. It can be configured by meter name in Spring Boot configuration or via `MeterFilter`, depending on the project's Micrometer and Spring Boot versions.

Example configuration using Spring Boot properties:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        orders.processing: true
      slo:
        orders.processing: 100ms,250ms,500ms
```

SLO thresholds should derive from the service's operational requirements. Do not enable histograms for every meter by default without a need, because histograms generate additional series and can increase cardinality. When switching backends or changing export policies, you can adjust the corresponding configuration without editing the business flow being measured.

## 6. Testing Instrumentation Independently of the Backend

Unit tests should verify recording behavior using `SimpleMeterRegistry`. This registry stores meters in memory, making it suitable for verifying that counters increment the expected number of times, timers record execution counts, and tags hold expected values.

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderMetricsTest {
    @Test
    void recordsCreatedOrders() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            OrderMetrics metrics = new OrderMetrics(registry);

            metrics.recordCreated();
            metrics.recordCreated();

            assertThat(registry.get("orders.created")
                    .tag("channel", "web")
                    .counter()
                    .count()).isEqualTo(2.0);
        }
    }

    @Test
    void recordsProcessingCount() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            OrderMetrics metrics = new OrderMetrics(registry);

            String result = metrics.recordProcessing(() -> "created");

            assertThat(result).isEqualTo("created");
            assertThat(registry.get("orders.processing")
                    .timer()
                    .count()).isEqualTo(1L);
        }
    }
}
```

These tests verify instrumentation without depending on Prometheus formatting or an external metrics server. At the integration level, you can verify that Spring creates the right registry, common tags are applied, and the Prometheus endpoint is exposed when configured. Separate these two goals: unit tests check recording behavior; integration tests check wiring and the data export path.

## 7. Reading Measurements After Export

When Prometheus scrapes the `orders.processing` timer with histogram enabled, bucket data can be used to estimate percentiles over a time window. Example p95 query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(orders_processing_seconds_bucket[5m]))
)
```

To track order creation rate, use `rate` on the counter rather than looking only at the cumulative value since application startup:

```promql
sum(rate(orders_created_total[5m]))
```

Final metric names in the backend may be normalized according to the registry's rules. For instance, Prometheus typically converts Micrometer meter names to follow Prometheus conventions and expresses timers in time units. When writing queries, inspect the actual names at the application's metrics endpoint.

Do not interpret a single metric in isolation without context. A rising counter could reflect increased traffic or increased errors; a high p95 timer could stem from an external dependency, resource contention, or a shift in request distribution. Combine traffic, latency, error rate, and resource signals to diagnose root causes.

## 8. Common Architectural Mistakes

| Practice | Consequence | Resolution |
| --- | --- | --- |
| Service instantiates `PrometheusMeterRegistry` directly | Application logic depends on a specific backend; hard to swap registries in tests | Inject `MeterRegistry` from Spring |
| Service embeds URLs, credentials, or push intervals | Deployment configuration gets mixed with business logic | Move export configuration into properties, environment variables, or secret management |
| Creating new meters with a per-request ID tag | Unbounded cardinality growth | Normalize tags to a finite value set |
| Incrementing a counter across multiple layers for the same event | Double-counting and confusing interpretation | Pick one clear recording boundary |
| Creating a gauge from a snapshot value or an unretained object | Value stops updating or meter no longer reflects real state | Track an object with a stable lifecycle and mutable state |
| Unit tests depending on a Prometheus server | Slow tests that are hard to run reliably in local dev | Use `SimpleMeterRegistry` for instrumentation tests; test export in integration tests |

## 9. Adoption Workflow

When adding a new metric, you can follow this sequence:

1. Identify the operational question the metric needs to answer and choose the right counter, gauge, timer, or distribution summary.
2. Choose a stable meter name, clear unit, and tags with finite value sets.
3. Place the recording point at the right business boundary, avoiding duplicate counting or measurement.
4. Register meters via an injected `MeterRegistry`; keep registry and export configuration in the configuration layer.
5. Add histogram, SLO, and tag limit policies when specific measurement needs arise.
6. Write unit tests with `SimpleMeterRegistry`, then verify wiring and endpoints in integration tests.
7. Confirm the backend receives the metric, query using the exact name, and interpret measurements within the same time window.

A well-separated architecture allows instrumentation code to preserve its meaning when observability deployment changes. The application focuses on recording valuable events and states; Spring Boot and Micrometer registries handle management, normalization, and environment-specific export. This clear boundary keeps metrics testable, reduces backend coupling, and better controls cardinality costs in production.
