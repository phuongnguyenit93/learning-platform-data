# Tracing a Request from Timing Capture to Published Metrics

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Micrometer provides a unified API layer for instrumenting Java applications. This article traces an order-creation request from the moment processing starts, through timing capture and `MeterRegistry` updates, to when the monitoring system reads the metrics. Examples use Spring Boot 3.x, Spring MVC, and Prometheus; metric names or default tag sets may vary slightly across versions and frameworks.

We will distinguish two measurements that frequently appear for the same request:

- `http.server.requests`, automatically recorded by Spring Boot for HTTP server-layer processing duration.
- `orders.create`, explicitly recorded by the application for the order-creation business operation's duration.

The first measurement provides visibility across the entire endpoint. The second isolates the duration belonging to business logic. Placed side by side, they reveal whether latency lies at the HTTP layer or inside order processing.

## 1. Flow from Request to Metrics

A metric is not pushed to a dashboard the instant each individual request finishes. The application updates meters inside the registry; an exporter exposes those statistics; and the monitoring system scrapes them periodically or receives them according to the active registry's export mechanism.

```mermaid
sequenceDiagram
    participant Client as Client
    participant MVC as Spring MVC
    participant Service as OrderService
    participant Sample as Timer.Sample
    participant Registry as MeterRegistry
    participant Actuator as Actuator Prometheus endpoint
    participant Prom as Prometheus

    Client->>MVC: POST /api/orders
    MVC->>Registry: Start measuring http.server.requests
    MVC->>Service: Create order
    Service->>Sample: Timer.start(registry)
    Service->>Service: Execute business logic
    Service->>Sample: stop(success or failure Timer)
    Sample->>Registry: Record count and duration
    MVC->>Registry: Finish HTTP measurement
    Prom->>Actuator: GET /actuator/prometheus
    Actuator->>Registry: Read registered meters
    Registry-->>Actuator: Aggregated statistics
    Actuator-->>Prom: Prometheus exposition
```

The main steps are:

1. A measurement starts with a Micrometer clock, typically via `Timer.record(...)` or `Timer.Sample`.
2. When the work finishes, the duration is recorded into a `Timer` registered in `MeterRegistry`.
3. `Timer` updates aggregated statistics such as observation count, total time, and histogram buckets if enabled.
4. The backend-specific registry converts those statistics into a format the backend understands.
5. Prometheus scrapes the application's endpoint; dashboards and alerts read the time series stored by Prometheus.

Metrics are aggregated numbers grouped by meter name and tags. They show how a group of requests behaves, but they do not retain the full execution trace of each individual request. If you need to follow a specific request across multiple services, combine metrics with distributed tracing.

## 2. Meters, Registries, and Measurement Types

Micrometer calls a unit of measurement a *meter*. Each meter has a name, type, base unit, and set of tags. For instance, `orders.create` with tag `result=success` is a different meter from `orders.create` with tag `result=failure`.

`MeterRegistry` manages meters and provides a consistent way to record measurements. In Spring Boot, the registry is usually auto-configured from the backend dependency. Applications should receive `MeterRegistry` via dependency injection rather than creating a new registry per request.

| Meter Type | When to Use | Example |
| --- | --- | --- |
| `Counter` | Counting monotonically increasing events | Accepted orders count |
| `Gauge` | Reading a value that can rise or fall at observation time | Current queue depth |
| `Timer` | Measuring duration and completion count of an operation | Request handling or order creation duration |
| `DistributionSummary` | Measuring the distribution of a non-time quantity | Payload size in bytes |

`Timer` already provides both `count` and `totalTime`. Therefore, if the goal is solely to count executions of a timed operation, there is no need to create a duplicate `Counter`. Create a separate counter when it represents a distinct event, such as accepted orders even when not timing the entire business flow.

Short examples for the other meter types:

```java
// Counter: channel must come from a finite value set, such as web or mobile.
registry.counter("orders.accepted", "channel", channel).increment();

// Gauge: queue is a long-lived object managed by a bean.
Gauge.builder("orders.queue.depth", queue, Queue::size)
    .register(registry);

// DistributionSummary: measures payload size, not duration.
DistributionSummary.builder("orders.payload.size")
    .baseUnit("bytes")
    .register(registry)
    .record(payload.length);
```

A gauge is read when the registry collects measurements. The object referenced by the gauge must remain alive and updated properly; do not create a temporary object just to register a gauge. For `Counter`, `Timer`, and `DistributionSummary`, record events at the right business boundary so statistics reflect the same meaning across every instance.

## 3. Enabling Micrometer and Endpoints in Spring Boot

With Gradle and Spring Boot dependency management, you can add Actuator and the Prometheus registry as follows:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Actuator provides management endpoints and metrics integration. The `micrometer-registry-prometheus` dependency adds the registry and Prometheus exposition format. Micrometer versions should be managed by Spring Boot dependency management to avoid mixing incompatible versions.

Illustrative configuration in `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms, 300ms, 1s
```

`orders-api` is merely an illustrative value for the application-identifying tag. In production environments, this value should come from deployment configuration consistent across instances. Expose only necessary endpoints and place management endpoints behind appropriate access protections.

When Actuator and corresponding instrumentation are present, Spring Boot automatically records Spring MVC HTTP requests using a meter typically named `http.server.requests`. The tag set usually includes method, URI as a route pattern, status, outcome, and exception; details depend on version and framework. The `uri` tag should be a route template such as `/api/orders/{id}`, not the actual path containing each order's ID.

You can inspect the registry through two endpoints:

- `/actuator/metrics/http.server.requests` displays meter details inside the application. You can filter by tag using the `tag` query parameter.
- `/actuator/prometheus` returns Prometheus-formatted data for Prometheus to scrape.

If an endpoint does not appear, check the registry dependency, exposure configuration, and Actuator access permissions. The `metrics` and `prometheus` endpoints are intended for inspecting or exporting statistics; they do not replace a time-series storage system.

## 4. Timing the Order-Creation Business Operation

Spring Boot already measures HTTP requests at the server layer. We add a `Timer` for the business portion so order-creation duration can be analyzed separately. `Timer.Sample` is useful when the outcome tag is only known after the operation completes.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.function.Supplier;

@Component
public class OrderMetrics {
    private final MeterRegistry registry;
    private final Timer successTimer;
    private final Timer failureTimer;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;

        this.successTimer = Timer.builder("orders.create")
            .description("Time spent creating an order")
            .tag("result", "success")
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
            .register(registry);

        this.failureTimer = Timer.builder("orders.create")
            .description("Time spent creating an order")
            .tag("result", "failure")
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
            .register(registry);
    }

    public <T> T recordCreate(Supplier<T> operation) {
        Timer.Sample sample = Timer.start(registry);
        try {
            T value = operation.get();
            sample.stop(successTimer);
            return value;
        } catch (RuntimeException | Error exception) {
            sample.stop(failureTimer);
            throw exception;
        }
    }
}
```

Timers are registered once in the constructor. Each time `recordCreate` is called, `Timer.Sample` holds only the start timestamp; when the operation finishes, `sample.stop(...)` calculates elapsed duration and records it into the corresponding timer. Exceptions are still propagated to the application flow, while the duration is recorded into the `result=failure` meter.

A controller can use the recorder as follows:

```java
@PostMapping("/api/orders")
public ResponseEntity<OrderResponse> create(
        @RequestBody CreateOrderRequest request) {
    Order order = orderMetrics.recordCreate(
        () -> orderService.create(request.toCommand()));

    return ResponseEntity.status(HttpStatus.CREATED)
        .body(OrderResponse.from(order));
}
```

In this example, `orders.create` measures the `orderService.create` invocation. It does not include all request parsing, filter execution, response serialization, or network transmission time. `http.server.requests` measures the broader HTTP scope. When comparing the two meters, remember that they measure different boundaries.

If you want to time a simple synchronous block without needing custom outcome tags, you can use `Timer.record(...)` directly:

```java
Timer timer = Timer.builder("inventory.lookup")
    .description("Time spent looking up inventory")
    .register(registry);

Inventory inventory = timer.record(() -> inventoryService.find(sku));
```

Do not create a new timer or registry per request. Stable meter names and tag sets allow Micrometer to reuse registered meters and allow the backend to aggregate data properly.

## 5. From Timer to Prometheus Data

`Timer` stores aggregated statistics. With the Prometheus registry, a timer named `orders.create` is typically exported as metrics with seconds as the unit, for example:

```text
orders_create_seconds_count{application="orders-api",result="success"} 120
orders_create_seconds_sum{application="orders-api",result="success"} 18.4
orders_create_seconds_bucket{application="orders-api",result="success",le="0.1"} 90
orders_create_seconds_bucket{application="orders-api",result="success",le="0.3"} 112
orders_create_seconds_bucket{application="orders-api",result="success",le="1.0"} 119
```

This is an illustrative example of data shape; actual values and bucket counts depend on processed requests and histogram configuration. `_count` is the observation count, `_sum` is total duration in seconds, and `_bucket` indicates how many observations fell within the corresponding duration threshold. Prometheus buckets are cumulative: the `le="0.3"` bucket also includes observations already counted in the `le="0.1"` bucket.

Prometheus typically scrapes the endpoint periodically. For example, a target configured to `http://orders-api:8080/actuator/prometheus`: on each scrape, Prometheus reads the current snapshot of metrics and stores the time series by labels. If you use a push backend instead of Prometheus, transport mechanics and export intervals depend on that registry.

`publishPercentileHistogram()` instructs Micrometer to export histograms compatible with the registry. `serviceLevelObjectives(...)` adds operationally meaningful thresholds, such as 100 ms, 300 ms, and 1 second. Enable histograms only when there is a specific question to answer, because every bucket and every tag combination increases the number of time series.

There are two common approaches to viewing percentiles:

- Client-side percentiles, such as `publishPercentiles(0.95)`, are calculated separately per meter/instance and cannot be summed accurately across multiple instances.
- Histograms export buckets so the backend can aggregate data from multiple instances and then estimate percentiles. This is the right option when service-wide percentiles are needed in Prometheus.

## 6. Controlling Tag Cardinality

Tags allow slicing metrics along dimensions such as method, route, status, or business outcome. However, each distinct tag combination can create a separate time series. Putting data with unbounded values into tags causes series counts to grow rapidly, increasing memory, storage space, and query cost.

Generally appropriate tags include:

- `method`: `GET`, `POST`, `PUT`, `DELETE`.
- `uri`: normalized route pattern such as `/api/orders/{id}`.
- `status` or `outcome`: HTTP code or bounded outcome group.
- `result`: a small set such as `success` and `failure`.
- `channel`: predefined channel set such as `web`, `mobile`.

Do not use the following values as tags:

- `userId`, `orderId`, email, or phone number.
- Raw URLs with query strings or paths containing actual IDs.
- Exception text, SQL queries, filenames, or user-supplied values.
- Timestamps, request IDs, or trace IDs.

For example, `GET /api/orders/1001` and `GET /api/orders/1002` must be grouped under the same route pattern `/api/orders/{id}`. If every ID became a tag value, a high-traffic endpoint could generate millions of series without helping dashboards answer any aggregated question better.

You can add a defensive limit using `MeterFilter`:

```java
@Bean
MeterFilter limitOrderChannels() {
    return MeterFilter.maximumAllowableTags(
        "orders.accepted",
        "channel",
        4,
        MeterFilter.deny());
}
```

This example caps the number of distinct values for the `channel` tag on meters whose names start with `orders.accepted`. Once the threshold is exceeded, new meters are rejected. This is an extra guardrail; designing tags with finite value sets from the beginning remains the primary defense.

## 7. Testing Instrumentation

You do not need to start Prometheus to test recording logic. `SimpleMeterRegistry` provides an in-memory registry suitable for unit tests. Tests should verify both success and failure paths, as both must record under the right tags while preserving exception-throwing behavior.

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderMetricsTest {
    @Test
    void recordsSuccessfulOperation() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderMetrics metrics = new OrderMetrics(registry);

        String result = metrics.recordCreate(() -> "order-1");

        assertEquals("order-1", result);
        assertEquals(1L, registry.get("orders.create")
            .tag("result", "success")
            .timer()
            .count());
    }

    @Test
    void recordsFailedOperationAndRethrowsException() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderMetrics metrics = new OrderMetrics(registry);

        assertThrows(IllegalStateException.class, () ->
            metrics.recordCreate(() -> {
                throw new IllegalStateException("storage unavailable");
            }));

        assertEquals(1L, registry.get("orders.create")
            .tag("result", "failure")
            .timer()
            .count());
    }
}
```

These tests verify that timers are updated and exceptions propagate outward. They do not test HTTP endpoints or Prometheus formatting. At the integration level, you can run the application with the Prometheus registry and call `/actuator/prometheus` to verify that metric names, labels, and buckets are exported as configured.

## 8. Reading Metrics to Understand Operational Health

For `http.server.requests`, a few basic PromQL queries can answer common questions. The metric names below are the Prometheus names typically generated from the `http.server.requests` timer; available labels depend on Spring Boot version and configuration.

**Request throughput by route and method:**

```promql
sum by (method, uri) (
  rate(http_server_requests_seconds_count[5m])
)
```

`rate` computes the counter's rate of increase over a 5-minute window, yielding roughly requests per second. If traffic spikes suddenly, inspect latency and error rate concurrently to see whether the service is overloaded.

**Average latency:**

```promql
sum by (uri) (rate(http_server_requests_seconds_sum[5m]))
/
sum by (uri) (rate(http_server_requests_seconds_count[5m]))
```

This is total duration divided by request count in the same window, measured in seconds per request. Averages are useful for observing general trends, though they can mask a small subset of very slow requests.

**p95 latency from histogram:**

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

P95 is the threshold at or below which roughly 95% of observations fall during the measurement window. If p95 climbs while the average stays nearly flat, a subset of requests in the tail of the distribution may be slowing down. This query requires histograms to be enabled for the corresponding meter.

**5xx response ratio:**

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
```

This query assumes the metric carries a `status` tag. If your version or instrumentation uses a different tag name, adjust the selector based on actual data at `/actuator/prometheus`.

When reading dashboards, place signals side by side:

- Request rate indicates whether load is rising or falling.
- P95 or p99 indicates the experience for the slow subset of requests.
- Error ratio shows how many requests are failing.
- `orders.create` shows how long the order-creation business logic takes, separated from HTTP overhead.
- Queue depth or active connections helps uncover signs of resource bottlenecks.

Do not conclude a service is healthy solely because average latency is low. Check percentiles, errors, and traffic over the same time window. For timers with a `result` tag, comparing successes and failures separately helps spot failures occurring after long waits.

## 9. Common Deployment Pitfalls

| Symptom | Causes to Check |
| --- | --- |
| `http.server.requests` not visible | Missing Actuator or web stack instrumentation; requests not hitting the instrumented stack; inspecting wrong registry or meter name |
| Meter appears in `/actuator/metrics` but missing in Prometheus | Missing Prometheus registry, endpoint not exposed, wrong scrape target, or blocked by security/network |
| No p95 available | Histogram not enabled, backend not receiving buckets, or query using wrong metric/label name |
| Rapidly growing time series count | Tag contains IDs, raw URLs, query strings, or unbounded data |
| Business duration lower than HTTP duration | The two meters measure different boundaries; the difference can include filters, routing, response serialization, and other HTTP steps |
| Numbers differ across instances | Tag configuration, version, registry, or sampling/export may be inconsistent; compare per instance before aggregating |

When a meter does not show up, check sequentially whether execution reaches the recording point, whether the meter is registered in the active registry, whether a filter rejects the meter, and only then inspect the exporter and scrape setup. This sequence isolates the fault at the right layer.

## 10. Adoption Principles

Useful instrumentation needs clear measurement meaning, tags with finite value sets, and tests covering both success and failure paths. With Spring Boot, leverage automatic HTTP metrics for the overall request picture, then add business timers at boundaries needing breakdown. Choose histograms and SLOs based on real operational questions, because every dimension and every bucket increases stored data volume.

Moving from `Timer.Sample` to `MeterRegistry`, and from the registry through the Prometheus endpoint to dashboards, the key is preserving consistent measurement semantics. Only then can metrics answer which requests are slow, which business logic consumes time, and whether the service meets operational targets.
