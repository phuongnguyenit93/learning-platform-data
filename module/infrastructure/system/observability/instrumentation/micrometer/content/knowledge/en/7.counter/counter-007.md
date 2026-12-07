# Resetting on Application Startup and Reading Data on the Receiving System

A Micrometer Counter is a monotonically increasing cumulative measurement over the meter's lifecycle. When a Java application restarts and creates a new registry, the counter in the new process starts at 0. This is normal behavior: a counter describes the number of events that the process has recorded since the meter was created, not a durable counter for the entire system.

When using Prometheus or another metrics backend, the receiving system usually stores collected samples over time. Thus, an in-application counter can start over after a restart while history stored in the backend remains intact. Data consumers must understand this reset to choose appropriate queries—typically `rate()` or `increase()` in Prometheus—rather than treating the raw value as a permanent event total.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, counters are commonly used to count events such as created orders, failed requests, or completed tasks. This lesson focuses on the lifecycle of a counter's value, the collection process, and how data is interpreted on the receiving system.

## 1. Counters Accumulate Within a Process Lifecycle

A counter represents an increasing value. The application increments the counter when the observed event occurs:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter created;

    public OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("orders.created")
                .description("Number of successfully created orders")
                .tag("event", "created")
                .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }
}
```

The business service calls the method after the order has been created successfully:

```java
public Order createOrder(CreateOrderCommand command) {
    Order order = orderRepository.save(Order.from(command));
    orderMetrics.recordCreated();
    return order;
}
```

The example assumes `save` completes successfully before the counter increments. If the application records the event at a different moment, such as upon request intake or payment completion, the meter name and increment location must accurately reflect that meaning.

A counter is not an arbitrary variable that can be set to 0 or decremented. The `Counter` API focuses on incrementing. If you need to represent a current quantity that can rise and fall, such as open connections, use a gauge. If you need a durable business total across restarts, read the data from an appropriate business storage source instead of using counter metrics as a database.

## 2. What Happens When the Application Restarts?

Inside a Java process, Spring Boot creates a registry and meters are registered to it. Counters increase as business flows call `increment()`. When the process terminates, the registry objects and in-memory counter values of that process terminate as well.

On the next startup, the application creates a new registry and registers new meters. New counter values start from 0 and increase as events occur in the new process. The application does not need to call a separate reset command during startup.

```mermaid
flowchart TD
    A[Application starts] --> B[Create MeterRegistry]
    B --> C[Register Counter]
    C --> D[Counter starts at 0]
    D --> E[Event occurs]
    E --> F[Counter increments]
    F --> G{Process still running?}
    G -->|Yes| E
    G -->|No / restart| H[Old registry terminates]
    H --> A
```

For example, a process records 120 orders, then the application restarts. The new process does not inherit the value 120 from the old counter object:

| Time | Event | In-process counter value |
| --- | --- | ---: |
| 10:00 | Application starts (1st run) | 0 |
| 10:05 | 120 orders recorded | 120 |
| 10:06 | Process stops | Old registry terminates |
| 10:07 | Application starts (2nd run) | 0 |
| 10:10 | 8 more orders recorded | 8 |

This is a process-lifecycle reset. It does not mean history already collected in Prometheus is deleted. If Prometheus already scraped the value 120 before the process stopped, that sample remains in the time-series history according to Prometheus's retention policy. After the application restarts, the next scrape may record a lower value, such as 2 or 8; Prometheus treats this drop as a counter reset when evaluating appropriate functions.

Do not manually reinitialize counters on a schedule, daily, or per request by creating new registries. Doing so breaks the continuous accumulation that the backend relies on to compute rates and event counts over a time interval.

## 3. Distinguishing Counter Value and Backend History

There are two places to distinguish:

| Storage location | Data represented | Lifecycle |
| --- | --- | --- |
| In-application counter | Number of events the current process has recorded since the meter was created | Lost when process/registry terminates; starts over in a new process |
| Backend time series | Counter samples collected by the receiving system over time | Retained according to the backend's retention and operational policies |

For example, Prometheus scrapes a counter every 15 seconds. Samples might be `110`, `116`, `123`, then the application restarts and new samples are `2`, `5`, `9`. The observed sequence looks like:

```text
110 -> 116 -> 123 -> 2 -> 5 -> 9
```

A plot of raw values drops from 123 to 2 at the reset point. This is expected for a process-scoped counter. History in the backend still contains samples before and after the restart, so rate or increase over a time window can still be calculated if enough scrape samples exist.

With a pull model like Prometheus, the application does not send every `increment()` call as an individual message. Prometheus periodically reads the current value from the metrics endpoint. If the process stops before the next scrape occurs, increments that were never scraped may not appear in the time series. Scrape interval, target stability, and instance lifecycle affect collection completeness.

## 4. Exposing Counters to Prometheus via Spring Boot

When an application uses Spring Boot Actuator and the Prometheus registry, you can expose the Prometheus endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      application: order-service
```

A Micrometer Counter with canonical name `orders.created` is typically published by the Prometheus registry as `orders_created_total`. The exact name depends on the naming convention and registry version; inspect the application's endpoint output.

Open the endpoint:

```bash
curl http://localhost:8080/actuator/prometheus
```

Part of the output may look like:

```text
# HELP orders_created_total Number of successfully created orders
# TYPE orders_created_total counter
orders_created_total{application="order-service",event="created"} 123.0
```

The value `123.0` is the cumulative count recorded by the running process at the moment the endpoint is read. It is a current sample, not the number of new events since the last scrape.

In Prometheus, configure a scrape target pointing to the application's Actuator endpoint. Minimal example:

```yaml
scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["localhost:8080"]
```

In real environments, targets are usually discovered from deployment infrastructure rather than statically declared. Ensure Prometheus can reach the management endpoint and that the endpoint is protected according to system network and authentication policies.

## 5. Using rate() to Read Event Rates

Do not directly interpret raw counter values as processing speed. To know how many orders per second the application is creating, use `rate()` over a time window:

```promql
rate(orders_created_total[5m])
```

`rate()` estimates the average rate of increase per second over the last 5 minutes. For counters, Prometheus treats value drops as resets and computes the rate from the remaining samples in the window. Therefore, the query can still yield meaningful results when the application restarts during the evaluation window, provided enough samples exist to calculate.

To aggregate the rate across instances of the same application:

```promql
sum by (application) (
  rate(orders_created_total{application="order-service"}[5m])
)
```

Prometheus computes `rate` on each time series first, then sums the rates. This order matters when there are multiple replicas or counter resets. Do not sum raw counter values from multiple instances first and then compute the rate, because one instance resetting can mask or distort changes from other instances.

The result unit of the query above is orders per second. You can multiply by 60 to display orders per minute:

```promql
60 * sum by (application) (
  rate(orders_created_total{application="order-service"}[5m])
)
```

Choose a window long enough relative to the scrape interval to have sufficient samples. Short windows react faster but fluctuate easily or lack enough data when scrapes are sparse; long windows are smoother but reflect changes more slowly.

## 6. Using increase() to Read Event Counts Over an Interval

If the question is "Roughly how many orders were created in the past hour?", use `increase()`:

```promql
sum by (application) (
  increase(orders_created_total{application="order-service"}[1h])
)
```

`increase()` estimates how much the counter increased over the time window and handles counter resets. The returned value can be fractional because Prometheus extrapolates based on sample timestamps at both ends of the window; it is not an exact per-event audit record.

Use:

- `rate(counter[window])` when you need the average rate, commonly used for throughput charts and alerts.
- `increase(counter[window])` when you need an estimate of the number of events occurring in a window, such as 5 minutes or 1 hour.
- Raw counter value when you need to inspect how many events a running process has recorded since its current startup.

If you need exact daily, monthly, or lifetime business order totals, query a durable database or event store. Metrics are optimized for observation and trend analysis; scrape intervals, restarts, connection drops, or retention can make them unsuitable as a business ledger.

## 7. Detecting Resets with PromQL

Prometheus provides `resets()` to count how many times a counter decreased within a time window:

```promql
resets(orders_created_total[24h])
```

To see the number of resets by application:

```promql
sum by (application) (
  resets(orders_created_total{application="order-service"}[24h])
)
```

The result shows how many resets a time series observed within the window. It can be useful when correlating with deployment history or incidents. `resets()` only detects drops between samples of the same time series; if an instance changes its identifying labels and creates a new series, the new series starts independently and is not necessarily counted as a reset of the old series.

In environments where pods or instances change frequently, maintain appropriate instance-identifying labels. Prometheus usually adds an `instance` label to targets; service discovery systems may add `pod`, `namespace`, or similar labels. When a new pod appears, it typically creates a new time series. When a process within the same target restarts with unchanged labels, the counter may drop within the same series and be detected as a reset.

## 8. Multiple Replicas and Proper Aggregation

Suppose the `order-service` application runs three replicas. Each replica has its own registry and counter:

| Instance | Counter value at scrape time | Meaning |
| --- | ---: | --- |
| `order-1` | 120 | 120 orders since this process started |
| `order-2` | 85 | 85 orders since this process started |
| `order-3` | 42 | 42 orders since this process started |

These values are not a global counter shared across replicas. The backend stores each time series by its target-identifying label set and meter tags. When aggregating throughput, compute the rate separately per series and then sum:

```promql
sum by (application) (
  rate(orders_created_total{application="order-service"}[5m])
)
```

When `instance` or `pod` labels exist, you can keep that dimension to inspect individual replicas:

```promql
sum by (instance) (
  rate(orders_created_total{application="order-service"}[5m])
)
```

Avoid putting request IDs or order IDs into labels just to stitch events across replicas. Very high-cardinality values inflate time-series counts and backend costs. Use labels with bounded value sets such as application, environment, region, or outcome when useful for analysis.

## 9. Scenarios Where Data Is Easily Misread

| Scenario | Symptom | Interpretation |
| --- | --- | --- |
| Application restarts | Raw counter drops to a small number | Process-lifecycle reset; prior scrape history is still kept by the backend per retention |
| One replica restarts | One time series drops while other replicas keep rising | Compute rate per series, then aggregate |
| New pod gets a new instance label | A new time series appears with a low counter | This is a new instance; not necessarily a reset of an old series |
| Prometheus fails to scrape for a period | Gaps appear between samples | Check target, network, endpoint, and scrape interval; do not extrapolate lost events from gaps |
| Process dies before the next scrape | Unscraped increments may never be seen by the backend | Pull metrics are not a durable event queue |
| Dashboard plots raw counter | Line climbs then suddenly drops at restart times | Use rate or increase to read rate/increase over a window |
| Counter used as an exact business total | Numbers may diverge on scrape gaps, restarts, or retention | Use a durable business data source |

## 10. Should Counter Values Be Persisted Across Restarts?

Usually, you should not try to restore counter metrics from a database every time the application starts. A Micrometer counter describes events recorded by a specific process and registry. Restoring old values can cause the backend to see cumulative values that no longer reflect the process lifecycle, especially with multiple replicas or when the same data is loaded into multiple instances.

If there is a business requirement for total created orders, use an authoritative query against the database or event store. You can register a gauge to display an aggregated value fetched from that source, while considering query cost, consistency, and update frequency. Do not turn counter metrics into a business state storage mechanism.

If you want to track events occurring since a process started, a process-scoped counter is the right choice. If you want to track rates per minute or hour, let the backend compute `rate` or `increase` from counter samples. If you want exact durable figures, fetch them from the business data store.

## 11. End-to-End Verification Flow from Application to Backend

When setting up a counter and verifying data on the receiving system, follow these steps:

1. Register the counter with a stable name and cardinality-controlled tags.
2. Increment the counter at the exact moment the business event has occurred.
3. Start the application and confirm the counter appears in `/actuator/prometheus`.
4. Invoke the business operation a few times and verify the counter value increases.
5. Configure Prometheus to scrape the right target and metrics path.
6. Confirm the target scrape status is healthy and the time series has appeared.
7. Use `rate()` to inspect rate, `increase()` to estimate windowed event counts, and `resets()` to observe resets.
8. Restart the application, observe the counter value starting over in the new process, and verify that rate/increase queries still handle the reset.
9. When running multiple replicas, compute rate per series before summing.

A counter in Micrometer resets with the lifecycle of the registry and process; the backend receives samples over time and can handle resets during calculations. When these two lifecycles are properly distinguished, throughput charts remain meaningful across deployments or restarts, and metrics data is not mistaken for durable business totals.
