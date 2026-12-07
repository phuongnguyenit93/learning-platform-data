# Role of Micrometer in System Observability Architecture

Micrometer is the metrics instrumentation layer for Java applications. It provides a unified API for application code to record event counts, current resource values, processing durations, and value distributions. As a result, business logic can emit measurements without depending directly on the protocol or storage mechanism of a specific monitoring platform.

In observability architecture, Micrometer sits between the application and the metrics collection system. The application decides **what to measure and where to measure it**; Micrometer standardizes how measurements are created and managed; the backend-specific registry decides **how metrics are represented and exported**. The backend ingests the data, stores time series, enables querying, builds dashboards, and sets up alerts.

## 1. Where Does Micrometer Sit in Observability Architecture?

A typical metrics flow can be visualized as follows:

```mermaid
flowchart LR
    A["Java Application<br/>Spring Boot and business code"]
    B["Micrometer API<br/>Counter, Gauge, Timer..."]
    C["MeterRegistry<br/>Prometheus or other registry"]
    D["Endpoint or export mechanism"]
    E["Metrics backend<br/>collects and stores time series"]
    F["Queries, dashboards, and alerts"]

    A --> B --> C --> D --> E --> F
```

The steps occur in sequence:

1. **The application creates measurements at meaningful points.** For example, after creating an order successfully, the application increments a counter; when handling a request, the application records duration in a timer.
2. **Micrometer manages meters.** Each meter has a name, type, appropriate unit, and a set of tags describing context. Micrometer's API keeps instrumentation consistent across backends.
3. **MeterRegistry receives and exports measurements.** The registry bridges to the metrics system. A Prometheus registry can expose data via an endpoint for Prometheus to scrape actively; other registries can use export mechanisms suited to their respective backends.
4. **The backend stores and processes time series.** The backend receives samples over time, supports queries, aggregates across multiple instances, and computes operational indicators.
5. **Dashboards and alerts turn measurements into action.** Operations teams monitor traffic, errors, latency, queues, or resource utilization; alerts trigger when measurements violate thresholds or defined SLOs.

Micrometer therefore handles instrumentation and metrics integration inside the application. It does not replace a metrics store, query engine, dashboard tool, or alerting management system. Nor is the registry a long-term historical store: historical data is typically retained by the monitoring backend.

## 2. Main Components

### Meter

A **Meter** is a measurement registered in a registry. A meter is typically identified by a name and a set of tags. The meter type determines how values are recorded and interpreted.

For example:

- `orders.created`: number of orders created.
- `http.server.requests`: count and processing duration of HTTP requests.
- `worker.queue.depth`: number of items currently in the queue.
- `orders.processing`: processing duration of the order creation operation.

Metric names should describe the quantity measured, remain stable over time, and not contain per-request varying values. Stable context should be represented with tags.

### MeterRegistry

**MeterRegistry** manages meters and provides the integration point with a backend. Business code usually receives `MeterRegistry` via dependency injection and registers or retrieves meters from that registry.

Micrometer has multiple registry implementations. For example, `PrometheusMeterRegistry` converts measurements into Prometheus format; other registries connect to corresponding metrics systems. Each registry can apply its own naming conventions, units, and export mechanisms. Thus, the same meter in Java code can be represented differently in a backend without rewriting business logic.

When an application needs to export metrics to multiple systems, a composite registry can be used or multiple registries configured depending on application capabilities. Consider export overhead and the number of time series each backend must ingest.

### Registry and Backend Are Distinct Responsibilities

The registry lives inside the application process and manages instrumented meters. The backend lives in monitoring infrastructure, ingests data from one or more processes, and stores and queries data over time.

In a pull model, such as Prometheus, the application exposes a metrics endpoint and Prometheus periodically reads that endpoint. In a push model, the registry sends measurements to an ingestion service according to its configuration. The exact mechanism depends on the chosen registry; do not assume every backend scrapes the same endpoint.

## 3. Common Meter Types

Micrometer provides several meter types. Choosing the right type ensures measurements accurately reflect the semantics of the activity.

| Meter type | Meaning | Appropriate examples | How to interpret |
|---|---|---|---|
| **Counter** | Counts cumulative events; value only increases | Orders created, failed payments | Use rate of increase over a time window to determine event frequency |
| **Gauge** | Measures current value that can increase or decrease | Queue length, active connections | Observe state at sampling time |
| **Timer** | Measures duration and operation execution count | Request latency, external service call time | Track count, total time, and duration distribution when configured |
| **DistributionSummary** | Records distribution of non-duration values | Payload size, order value | Track sample count, sum, and distribution of the quantity |

Notes when choosing:

- Use **Counter** for events that have occurred; do not use it to represent current state. A counter can reset when a process restarts; the backend must handle resets when computing rates.
- Use **Gauge** for values that can go up or down. The object supplying the value to the gauge must remain alive for the entire duration measurement is needed; avoid registering a gauge on a temporary object and letting it get garbage collected.
- Use **Timer** for processing duration. A timer already records count and duration, so it is usually better than creating separate counters and gauges for the same operation.
- Use **DistributionSummary** for quantities such as bytes, item counts, or business values. If measuring time, prefer Timer for proper duration semantics and units.

Do not create a metric just because a variable can be measured. Each meter should answer a specific operational or business question.

## 4. Integrating Micrometer in a Spring Boot Application

Spring Boot integrates Micrometer to collect many baseline metrics and allows adding custom meters. With Prometheus, applications typically need Actuator and the corresponding registry.

### Declaring Dependencies

Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

When a project uses Spring Boot dependency management, Micrometer library versions are usually managed according to the Spring Boot version in use.

### Configuring the Metrics Endpoint

Example `application.yml` configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
```

After the application starts, the Prometheus endpoint is typically at `/actuator/prometheus`; the `/actuator/metrics` endpoint is useful when inspecting a metric in development. Exposed endpoints should be restricted and secured appropriately for the deployment network, because metrics data can reveal information about internal service structure and state.

### Attaching Common Tags for a Service

Common tags help distinguish metrics across services, environments, or deployment regions. They can be configured once for the registry:

```java
@Configuration
class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
            "service", "order-service",
            "environment", "production"
        );
    }
}
```

Tags such as `service`, `environment`, or `region` typically have a bounded set of values and are useful for filtering dashboards. Tag names and values need to be consistent across services so aggregations are not fragmented into incomparable groups.

### Instrumenting a Business Operation

The following example records the number of orders created, processing duration, and distribution of order amounts:

```java
@Component
public class OrderMetrics {

    private final Counter ordersCreated;
    private final Timer orderProcessing;
    private final DistributionSummary orderAmount;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = registry.counter(
            "orders.created",
            "channel", "web"
        );

        this.orderProcessing = registry.timer(
            "orders.processing",
            "operation", "create"
        );

        this.orderAmount = DistributionSummary.builder("orders.amount")
            .baseUnit("VND")
            .tag("channel", "web")
            .register(registry);
    }

    public void recordCreated(double amountVnd) {
        ordersCreated.increment();
        orderAmount.record(amountVnd);
    }

    public <T> T measureCreate(Supplier<T> operation) {
        return orderProcessing.record(operation);
    }
}
```

The metrics class is solely responsible for recording measurements. Business flows can wrap the measured operation with `measureCreate(...)` and call `recordCreated(...)` once the order is created successfully. Place counter increments right at the meaningful event so retries or multiple layers processing the same event do not double-count.

The example above uses the tag `channel=web` because it represents a controlled channel group. If channel values come from arbitrary input, normalize them to a finite set before using them as a tag.

## 5. Controlling Tags and Cardinality

In metrics, a time series is typically identified by the **metric name together with the entire set of tags**. The same metric name with different tag values creates different time series.

For example, the metric `orders.created` with tags `channel=web` and `channel=mobile` creates two time series. This is a useful way to compare meaningful groups. However, if a tag contains order IDs, user IDs, or request IDs, each new value can create another time series.

That is the **cardinality** problem. High cardinality increases time series count, memory usage, storage cost, and backend query load. A single metric with a few tags having large value sets can cause the number of time series to grow very rapidly.

### Which Tags Should Be Used?

| Appropriate tags when values are bounded | Tags to avoid |
|---|---|
| HTTP method: `GET`, `POST` | Request ID |
| HTTP status or status group: `2xx`, `4xx`, `5xx` | User ID, email, or session ID |
| Route template: `/orders/{id}` | Full URL with dynamic ID or query string |
| Outcome: `success`, `failure` | Free-form error text or exception message |
| Channel: `web`, `mobile`, `partner` | Unique transaction ID |

Practical rules:

1. **Only use tags with finite, predictable value sets.** Normalize input data before putting it into tags.
2. **Do not use unique identifiers as tags.** Request ID, trace ID, user ID, and order ID belong in logs or traces.
3. **Use route templates instead of dynamic URLs.** For example, `/orders/{id}` preserves endpoint context without creating a time series per order.
4. **Apply common tags consistently.** Service, environment, and region help slice data in a controlled manner.
5. **Monitor time series counts after deployment.** If cardinality spikes abnormally, audit new tags and where meters are registered.

A tag that looks useful at small scale can still become a major cost driver as instance count, user count, and traffic grow. Therefore, tag design must be treated as part of instrumentation design.

## 6. How Does Micrometer Work Together with Logs and Traces?

Metrics, logs, and traces answer different questions:

| Signal | Primary question | Example |
|---|---|---|
| **Metrics** | What trend is the system showing? | Rising error rate, high p95 latency, growing queue |
| **Logs** | What happened in a specific event? | A payment failed due to provider rejection |
| **Traces** | Which components did a request traverse and where was it slow? | Request spent most of its time calling the payment service |

Micrometer provides metrics instrumentation. Within the Micrometer ecosystem, the Observation API can also connect a single observation point to metrics and tracing when the application configures the corresponding handlers. Even so, metrics should still keep cardinality low; do not put trace ID or request ID into tags just to correlate data.

An incident investigation workflow typically starts from a metrics dashboard to spot trends, then uses logs and traces to pinpoint the specific request or component causing the issue. This collaboration lets metrics aggregate at large scale while keeping detailed investigation capabilities in the other signals.

## 7. Reading Metrics to Understand Operational Health

You can start from common indicator groups:

- **Rate:** number of requests or events occurring over a time interval.
- **Errors:** count or percentage of failed operations.
- **Duration:** processing time, where p50, p95, or p99 should usually be inspected rather than looking only at averages.
- **Saturation:** queue fullness, connection pool utilization, thread pool usage, or constrained resource usage.

For request-handling services, the **RED** group (Rate, Errors, Duration) helps assess traffic, reliability, and latency. For resources or background processing components, the **USE** group (Utilization, Saturation, Errors) helps determine how heavily a resource is used, whether it is bottlenecked, and whether errors are occurring.

Several points to keep in mind when interpreting:

- Counters are cumulative values. To know event rate, compute the increase over a time window and aggregate appropriately across instances.
- Timers can provide count, total time, and distribution data. To query p95 or p99, configure histograms or percentiles appropriate for the registry and backend.
- Averages can hide a group of very slow requests. Inspect percentiles and distributions when evaluating user experience.
- Metrics from one instance do not represent the whole service when running multiple replicas. Dashboards must aggregate properly by service and intentional analytical dimensions.
- A rising metric is not necessarily an incident. Cross-check against traffic, expected thresholds, SLOs, and related signals before concluding.

## 8. Testing Instrumentation

Instrumentation is a testable part of behavior. Tests should verify that business events create the right meter, right type, right count, and right important tags.

Micrometer provides `SimpleMeterRegistry` for in-memory testing without needing to connect to an external backend. Example using the `OrderMetrics` class above:

```java
@Test
void recordsCreatedOrder() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    OrderMetrics metrics = new OrderMetrics(registry);

    metrics.recordCreated(120_000);

    assertThat(
        registry.get("orders.created")
            .tag("channel", "web")
            .counter()
            .count()
    ).isEqualTo(1.0);

    assertThat(
        registry.get("orders.amount")
            .tag("channel", "web")
            .summary()
            .count()
    ).isEqualTo(1);
}
```

Alongside unit tests, integration tests can check export endpoints when the application boots with a real registry. This catches dependency configuration issues, endpoint settings, or export rules that a `SimpleMeterRegistry` cannot represent.

Do not check only that a meter exists. Also verify its semantics: the counter only increments on success, the timer wraps the right section to measure, the gauge reflects accurate state, and tags do not contain unexpected dynamic data.

## 9. Common Design Mistakes

- **Using high-cardinality tags:** putting dynamic IDs or URLs into tags causes time series counts to surge.
- **Choosing the wrong meter type:** using a gauge for cumulative events or using a counter to represent current values makes dashboards hard to interpret.
- **Measuring at the wrong business boundary:** incrementing counters across multiple layers or before an operation finishes leads to double-counting or inaccurate figures.
- **Looking only at averages:** ignoring p95/p99 can leave latency in slow requests undetected.
- **Inconsistent names and tags:** services using different naming schemes for the same concept make dashboards and queries hard to reuse.
- **Exposing endpoints without control:** metrics endpoints can disclose operational information; restrict access per environment.
- **Confusing the registry with a storage system:** in-process data does not replace a backend for historical storage, aggregation, and alerting.

## 10. Checklist When Introducing Micrometer to a Service

- [ ] Identify the operational or business question each metric needs to answer.
- [ ] Choose Counter, Gauge, Timer, or DistributionSummary appropriately.
- [ ] Use stable, meaningful, and consistent metric names.
- [ ] Use tags with bounded value sets; do not put dynamic IDs or personal data into tags.
- [ ] Configure the registry and verify the backend actually receives metrics.
- [ ] Set up dashboards by service, environment, and necessary analytical dimensions.
- [ ] Configure histograms or percentiles if p95/p99 tracking is needed.
- [ ] Protect Actuator endpoints according to the deployment environment.
- [ ] Write tests for recording counts, measured values, and important tags.
- [ ] Monitor cardinality and metrics cost after deployment.

Micrometer creates a consistent measurement layer inside Java applications and connects that layer to the monitoring system. When instrumentation points are placed properly, meters are chosen correctly, and tags are kept under control, metrics help teams detect abnormal trends, evaluate service quality, and isolate operational problems systematically.
