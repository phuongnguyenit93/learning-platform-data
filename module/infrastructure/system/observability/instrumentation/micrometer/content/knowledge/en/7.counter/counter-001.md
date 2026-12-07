# How Counter Is Used to Count Cumulative Events

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `Counter` is a meter used to count how many times an event occurs. Each recording increases the value; the value does not decrease during the counter's lifecycle. For example, an application can count the number of created orders, the number of successfully sent emails, or the number of received messages.

A counter answers the question "how many events have occurred since the counter started?". When sending metrics to a monitoring system, we are also often interested in the event rate over a time interval. This lesson explains how to record the right event boundaries, how to read cumulative counts, how to calculate rates, and the limitations to understand when using counters in Java applications.

## 1. The Cumulative Nature of a Counter

A counter only increases. If the current value is 12 and the application records one more event, the value becomes 13. A counter has no operation to decrement or reset to an arbitrary value during normal usage.

```java
Counter ordersCreated = registry.counter("orders.created");

ordersCreated.increment();
ordersCreated.increment();
ordersCreated.increment(3);

System.out.println(ordersCreated.count()); // 5.0
```

`increment()` increases by one unit. `increment(amount)` increases by the passed positive amount, which is useful when a single processing step represents multiple events, such as receiving a batch of 20 valid records. If a request only creates one order, increment by one unit for that order.

Counters are suitable for countable events that cannot be "undone" by subtracting a recorded value. For example:

- Number of orders successfully created.
- Number of failed authentication attempts.
- Number of messages received by a consumer.
- Number of calls to an external API.
- Number of jobs enqueued.

Counters do not represent current state. The number of in-flight requests, open connections, or queue depth can increase and decrease; those values are suited for `Gauge`.

## 2. Creating and Registering a Counter

For simple cases, you can obtain a counter directly from `MeterRegistry`:

```java
Counter ordersCreated = registry.counter("orders.created");
```

If you need a description or tags, use the builder:

```java
Counter ordersCreated = Counter.builder("orders.created")
    .description("Number of orders successfully created")
    .tag("channel", "web")
    .register(registry);
```

Both approaches register the counter in the registry. When the same registry already has a meter with the same name and tags, subsequent calls reuse that meter. Therefore, the application should register the counter once during bean initialization and keep a reference to record events in business methods.

In Spring Boot, receive the registry via constructor injection:

```java
@Component
public class OrderMetrics {
    private final Counter ordersCreated;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("orders.created")
            .description("Number of orders successfully created")
            .register(registry);
    }

    public void orderCreated() {
        ordersCreated.increment();
    }
}
```

Do not create a `SimpleMeterRegistry` or a new registry per request. If a meter is registered to a separate registry, the application's exporter may not be able to read that metric.

## 3. Choosing the Right Moment to Increment a Counter

The meaning of a counter depends on when `increment()` is called. Before writing instrumentation, define the exact event to count: request started, operation accepted, or business operation completed successfully. These boundaries answer different questions and should not share the same metric name.

For example, for order creation, three metrics can be distinguished:

| Event | When to increment | Question answered |
| --- | --- | --- |
| `attempted` | When starting to process an order creation request | How many attempts were made? |
| `created` | After saving the order successfully | How many orders were created? |
| `failed` | When the operation fails according to the application's definition | How many order creations failed? |

Implementation example:

```java
@Component
public class OrderMetrics {
    private final Counter attempts;
    private final Counter created;
    private final Counter failures;

    public OrderMetrics(MeterRegistry registry) {
        this.attempts = Counter.builder("orders.create")
            .description("Number of order creation attempts")
            .tag("result", "attempted")
            .register(registry);

        this.created = Counter.builder("orders.create")
            .description("Number of order creation attempts")
            .tag("result", "success")
            .register(registry);

        this.failures = Counter.builder("orders.create")
            .description("Number of order creation attempts")
            .tag("result", "failure")
            .register(registry);
    }

    public void attempted() {
        attempts.increment();
    }

    public void succeeded() {
        created.increment();
    }

    public void failed() {
        failures.increment();
    }
}
```

The service calls the methods at the appropriate boundaries:

```java
public Order createOrder(CreateOrderCommand command) {
    metrics.attempted();
    try {
        Order saved = repository.save(Order.from(command));
        metrics.succeeded();
        return saved;
    } catch (RuntimeException exception) {
        metrics.failed();
        throw exception;
    }
}
```

In this example, `attempted` increments before the save operation; `success` only increments after the repository returns successfully; `failure` increments when a `RuntimeException` is thrown inside the wrapped block. If the application has separate cases for business rejection, timeout, retry, or cancellation, decide which group they belong to and use a bounded set of tags to express their meaning clearly.

Do not increment a success counter before the operation actually reaches a successful state. Conversely, if the goal is to count attempts, increment at the start of the processing flow, even if the attempt later fails.

If the service runs inside a transaction, the moment `repository.save()` returns may still be before the transaction commits. When a metric needs to represent committed transactions, record it after the transaction commits successfully, such as via an after-commit callback or an event emitted after commit. `Counter` does not participate in database transactions and therefore does not roll back automatically when a business transaction is aborted.

## 4. Counters and Concurrency

A web application typically handles many requests concurrently. Micrometer's Counter is designed to receive updates from multiple threads; the application can call `increment()` from different requests or workers without needing manual synchronization around each increment.

```java
public void messageConsumed() {
    consumedMessages.increment();
}
```

Each time a consumer processes a message, call the method above once at the chosen boundary. If a batch has 50 messages and all are received successfully, you can record it using `increment(50)` instead of calling it 50 times. Only use batch incrementing when that number actually represents the number of events that occurred; do not use it to record average batch size or current queue value.

A counter is an operational observability metric. It does not replace transactional storage or guarantee exactly-once processing. If the process stops after the database commits but before `increment()` is called, the event may not appear in the metric. If the application retries and the same business operation is recorded across multiple attempts, the counter may reflect the number of processing attempts rather than the number of unique entities. For exact accounting or inventory figures, use durable business data as the source of truth.

## 5. Reading Cumulative Values and Event Rates

`count()` returns the total count recorded by the counter in the current registry:

```java
double total = ordersCreated.count();
```

This value is useful for assertions in unit tests or local debugging. When observing a running service, a standalone cumulative total usually does not indicate current load. A counter with a value of 100,000 could be increasing very slowly or increasing thousands of times per minute.

Monitoring systems typically sample counters periodically and compute the rate of increase over a time window. With Prometheus, the `rate()` function computes the average per-second rate:

```promql
rate(orders_create_total{result="success"}[5m])
```

The query above assumes the Prometheus exporter exposes the counter as the metric `orders_create_total` with the `result` label. The actual name may be normalized depending on the registry, exporter version, and naming conventions; inspect the exposition endpoint to use the exact name.

To calculate the estimated number of events occurring over one hour:

```promql
increase(orders_create_total{result="success"}[1h])
```

`rate()` is suitable for graphing throughput over time, while `increase()` is useful when you want to know the total number of events in a window. Both functions handle counter resets according to Prometheus rules. When aggregating across multiple instances, apply `rate()` to each time series first before summing:

```promql
sum by (result) (
  rate(orders_create_total[5m])
)
```

This formulation allows Prometheus to handle resets for each instance before the rates are summed. If you sum raw counters across multiple instances first and then compute the rate, one restarting instance can distort the aggregated result.

You can calculate the ratio of successful order creations to attempts when both event types are recorded consistently:

```promql
sum(rate(orders_create_total{result="success"}[5m]))
/
sum(rate(orders_create_total{result="attempted"}[5m]))
```

If the denominator is 0 within the observation window, the query may not return a useful ratio. Dashboards should handle the zero-request case instead of interpreting it as total failure or total success.

## 6. Counter Resets on Process Restart

An application counter typically starts at 0 when the registry is created. When the JVM or container restarts, the in-memory value starts over from the beginning. That does not mean the historical total of system events decreased; it is a reset of the process-scoped counter.

Monitoring systems need to identify time series by labels such as service, instance, or pod. When an instance restarts and the counter drops from its old value to 0, Prometheus `rate()` and `increase()` adjust for counter resets to estimate the rate or increase over the window.

Therefore:

- Do not store `count()` in a variable and manually compute the difference between two reads without handling resets.
- Do not directly sum cumulative values across instances with different lifecycles to infer instantaneous throughput.
- Keep instance-identifying labels stable and meaningful in scrape configurations.
- Use `rate()` or `increase()` for counters in Prometheus rather than subtracting two snapshots at the application layer.

A counter describes the number of events since the process/registry started recording. The time-series system provides history across scrapes and multiple instance lifecycles.

## 7. Tags and Cardinality When Counting Events

Tags allow splitting a counter into groups to answer questions such as orders by channel or errors by operation type. For example:

```java
Counter webOrders = registry.counter(
    "orders.created", "channel", "web");
Counter mobileOrders = registry.counter(
    "orders.created", "channel", "mobile");
```

Two counters with the same name but different tag values are tracked separately. This is appropriate when the number of channels is a small, predefined set.

Tags typically have low cardinality:

- `channel`: `web`, `mobile`, `partner`.
- `result`: `success`, `failure`, `rejected`.
- `operation`: a fixed set of operation names.
- `region`: a defined set of deployment regions.

Do not put `orderId`, `userId`, email, phone number, request ID, trace ID, or exception message text into tags. Each new value can create a separate time series. For high-traffic event-counting metrics, rapidly growing cardinality increases memory, storage, and query cost in Prometheus and other backends.

If you need to view metrics per customer or per order, use logs, traces, or a business data store. Metrics should answer aggregate questions at the level of service, endpoint, operation type, or outcome group.

## 8. Distinguishing Counter, Gauge, and Timer

These three meters can appear around the same business workflow but represent different things:

| Meter | Meaning | Example |
| --- | --- | --- |
| `Counter` | Total cumulative events | Number of orders created |
| `Gauge` | Current value that can increase or decrease | Number of orders waiting in a queue |
| `Timer` | Operation count and duration distribution | Number of order creations along with processing time |

If you want to know how many orders have been created since the application started, use a counter. If you want to know how many orders are currently waiting, use a gauge. If you want to know how long order creation takes and how many completions occurred, use a timer.

Do not create a counter and decrement it when an order leaves a queue to represent queue depth. That breaks the cumulative semantics of a counter and may be incompatible with backends. Use a gauge for current state and separate counters for enqueue/dequeue counts if you need to count those events.

Similarly, a timer already tracks the number of recordings in `count`. If the goal is only to count how many times a timed operation occurred, use the timer's count field rather than creating a duplicate counter. Only create a separate counter if it describes a different event or boundary.

## 9. Testing a Counter

`SimpleMeterRegistry` allows testing counters without connecting to a backend. Tests should verify increment counts, batch increments, and that registrations with the same identity share the same metric:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

class OrderCounterTest {
    @Test
    void accumulatesEventCounts() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Counter first = registry.counter("orders.created", "channel", "web");
        Counter second = registry.counter("orders.created", "channel", "web");

        assertSame(first, second);

        first.increment();
        second.increment(4);

        assertEquals(5.0, first.count());
    }
}
```

The test verifies cumulative behavior within a registry. It does not test scraping, historical storage, or Prometheus reset handling. Those parts need to be verified at the integration level with an actual registry/exporter and scrape configuration.

## 10. Common Pitfalls

| Symptom | Cause to check |
| --- | --- |
| Counter doubles | The same event is recorded at multiple layers, retries are counted as multiple attempts, or a consumer processes duplicates |
| Success counter increments even though the transaction fails | `increment()` is called before confirming the operation succeeded |
| Counter value drops after deployment | The JVM/container restarted and the in-memory counter started over |
| Dashboard shows cumulative total instead of rate | Querying the raw counter instead of using `rate()` or `increase()` |
| Abnormal sum across multiple instances | Summing raw counters before handling resets; compute rate per series first, then aggregate |
| Number of time series grows continuously | Tags contain IDs or unbounded values |
| Counter updates but the exporter does not see it | The meter is registered to a different registry or rejected by a `MeterFilter` |

When investigating an inaccurately incrementing counter, check the event definition first, then trace every `increment()` call site, identify retries and duplicate processing behavior, and compare labels across instances. A counter is only useful when every recording site follows the same event definition.

## 11. Application Guidelines

Use `Counter` for cumulative events, clearly define recording boundaries, and increment only when the defined event has occurred. Register meters once in a shared registry, choose tags with a bounded set of values, and keep metric names aligned with business meaning. With Prometheus, read rates using `rate()` and windowed increases using `increase()`, computing per time series before aggregating across multiple instances.

A counter is an operational signal for observing throughput and trends. Durable transactional data remains the source of truth for inventory or reconciliation; metrics provide a fast aggregate view to detect changes and incidents in the system.
