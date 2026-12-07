# Counter: Recording Monotonically Increasing Values

In Java/Spring Boot applications, many operational questions begin with counting: how many orders were created, how many requests completed, how many retries occurred, or how many bytes were sent. The OpenTelemetry Metrics API provides **Counter** to record values that only increase over time. Each recording adds a non-negative amount; the application never decrements a Counter's value.

Counter fits events or cumulative quantities such as order counts, request counts, or total bytes. It helps track trends and compute event occurrence rates. To use it properly, distinguish Counter from UpDownCounter and Histogram, choose the appropriate numeric type and unit, control attributes, and understand how the SDK/exporter exports data with delta or cumulative temporality.

## 1. What Does a Counter Represent?

A Counter is a synchronous metric instrument with **monotonic** semantics: values are summed cumulatively and do not decrease. Application code calls `add(...)` when an event happens or when an additional amount needs to be accumulated.

Examples:

- Each created order: add `1` to `orders.created`.
- Each completed request: add `1` to `requests.completed`.
- Each retry: add `1` to `requests.retried`.
- Each byte sent: add the byte count to `network.bytes.sent`.

If a service has recorded 120 orders and then records 5 more orders, the cumulative total of the Counter grows from 120 to 125. The application does not record `-5` to correct or reduce the count; Counter is designed for non-negative additions.

```mermaid
flowchart LR
    A[Order event 1] --> C[orders.created Counter]
    B[Order event 2] --> C
    D[Order event 3] --> C
    C --> E[Cumulative value increases]
```

Counter answers "how many have occurred?" or "how much more has occurred?". It does not directly answer "how many exist right now?" if the quantity can rise and fall, nor does it describe the time distribution of individual executions.

## 2. Distinguishing Counter from Other Instruments

Choose an instrument based on the nature of the quantity, not merely whether the value is numeric.

| Instrument | Value Rule | Suitable Question | Examples |
|---|---|---|---|
| Counter | Adds non-negative amounts only | What is the total number of events or cumulative amount? | Orders created, requests completed, bytes sent |
| UpDownCounter | Can increase and decrease | How many objects are currently active? | Requests in flight, pending tasks |
| Histogram | Records multiple samples to aggregate a distribution | What range do durations or sizes typically fall into? | Request duration, payload size |
| Gauge/Observable Gauge | Observes the current value | What is the value at collection time? | Queue capacity, current connection count |

For instance, as each request starts, active requests increase by one, and when it finishes, they decrease by one. This quantity requires UpDownCounter because it can decrease. Meanwhile, total received requests only increase, so use Counter.

To measure latency, do not add durations to a Counter and attempt to infer a distribution. Use Histogram to record each duration sample; the backend can calculate percentiles, averages, or buckets according to the aggregation configuration.

## 3. Choosing Numeric Type: LongCounter vs. DoubleCounter

OpenTelemetry Java provides two common Counter forms:

- `LongCounter` uses 64-bit integers, suitable for discrete event counts such as orders, requests, retries, or bytes.
- `DoubleCounter` uses floating-point numbers, suitable when the cumulative quantity can have fractional parts, such as a converted quantity or measured value accumulated in an appropriate unit.

For event counts, prefer `LongCounter` to avoid floating-point rounding errors. Use `DoubleCounter` when the measurement domain genuinely requires fractional values. Regardless of the chosen type, monotonic semantics remain the same: only add non-negative values.

## 4. Creating a Counter in OpenTelemetry Java

A Counter is created from a `Meter`. Its name, description, and unit should be declared consistently; afterward, reuse the instrument across many recordings.

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final Meter METER = GlobalOpenTelemetry.get()
            .getMeter("com.acme.orders", "1.0.0");

    private static final LongCounter ORDERS_CREATED =
            METER.counterBuilder("orders.created")
                    .setDescription("Total number of orders created")
                    .setUnit("{order}")
                    .build();

    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("order.channel");

    public static void recordCreated(String channel) {
        ORDERS_CREATED.add(1, Attributes.of(CHANNEL, channel));
    }
}
```

`counterBuilder(...).build()` creates a `LongCounter`. Each time `recordCreated` is called, the instrument adds one order to the data series with the corresponding `order.channel` attribute. `Meter` and Counter should be created once per instrumentation scope and reused; do not create new instruments for every request.

In a Spring Boot application, you can encapsulate this logic in a `@Component` or `@Service` bean and inject the application-configured `OpenTelemetry` via constructor. Business classes call the bean's recording methods. Shared libraries typically only need to depend on the OpenTelemetry API; the application owns the SDK, sampler, reader, and exporter.

### Recording a Floating-Point Counter

When you need to accumulate a quantity with fractional values, you can create a `DoubleCounter`:

```java
import io.opentelemetry.api.metrics.DoubleCounter;

DoubleCounter processedWeight = meter.counterBuilder("orders.processed.weight")
        .setDescription("Total weight of processed orders")
        .setUnit("kg")
        .ofDoubles()
        .build();

processedWeight.add(2.5);
```

The unit in the example is appropriate only if the business domain actually measures weight in kilograms and the system's conventions accept that unit. Do not use DoubleCounter merely because the Java API has a `double` type; choose the type based on the quantity's meaning.

## 5. Attributes for Grouping Counters

Attributes allow breaking down a Counter along meaningful dimensions. For `orders.created`, you can group by sales channel, region, or order type provided the value set is controlled.

```java
ORDERS_CREATED.add(1, Attributes.of(
        AttributeKey.stringKey("order.channel"), "web",
        AttributeKey.stringKey("order.type"), "express"));
```

Each attribute combination can create a separate data series. Therefore, only add dimensions needed for dashboards or alerts. Avoid using identifiers that have nearly unique values per event.

| Attribute | Use with Counter? | Reason |
|---|---|---|
| `order.channel=web/mobile/store` | Suitable | Small value set, analytically meaningful |
| `http.request.method=GET/POST/...` | Suitable | Bounded value set with established convention |
| `order.type=standard/express` | Suitable | Controlled value set |
| `order.id=...` | Unsuitable | Each order can create a separate series |
| `user.email=...` | Unsuitable | High cardinality and contains personal data |
| Full URL with dynamic query | Usually unsuitable | High variability and may contain sensitive information |

High cardinality increases time-series counts, storage footprint, and query cost. If you need to investigate a specific order, use traces or controlled logs rather than turning an order ID into a metric attribute.

## 6. Metric Name, Description, and Unit

Counter names should clearly describe the cumulative quantity, using lowercase and consistent namespaces. Examples:

| Name | Unit | Meaning |
|---|---|---|
| `orders.created` | `{order}` | Number of orders created |
| `requests.completed` | `{request}` | Number of requests completed |
| `requests.retried` | `{retry}` | Number of retries |
| `network.bytes.sent` | `By` | Total bytes sent |
| `cache.evictions` | `{entry}` | Number of entries evicted from cache |

`setDescription(...)` provides an explanation for telemetry consumers. `setUnit(...)` declares the unit according to measurement conventions; use appropriate notation and keep the meaning consistent across versions. For object counts, units such as `{order}` or `{request}` clarify what is being counted. For bytes, use `By`.

Do not embed environment names, instance names, or service names into the metric name if those values belong in Resource attributes such as `service.name`, `service.version`, and `deployment.environment.name`. This allows the same metric to be aggregated across multiple instances or services by design.

When a standard Semantic Convention exists for a metric or attribute, prefer the exact name, type, and unit defined there. For business-specific metrics, document their meaning and attribute sets so shared teams do not interpret them differently.

## 7. Counter and Interpreting Rate

A Counter accumulates the total recorded amount. In practice, operators often want to know the event generation rate, such as orders per second or requests per minute. Rate is not a value that the application should write directly into a Counter; metrics backends typically calculate it from Counter differences over a time window.

If a Counter rises from 1,000 to 1,300 over 60 seconds, the increase during that interval is 300 and the average rate is 5 orders/second. For real data series, the backend can compute rate or increase across collection points and handle resets.

You should not compute rate manually by storing the previous Counter value in an application static variable and writing the difference into another Counter. That approach is error-prone across multiple instances, restarts, concurrency, or irregular collection intervals. Export the cumulative total and use the backend's appropriate rate/increase operations.

## 8. Delta and Cumulative Temporality

Counter has monotonic semantics, but the SDK/exporter can represent aggregated data in two common temporalities:

- **Cumulative temporality**: each data point represents the cumulative total from the start of the data series up to the current collection.
- **Delta temporality**: each data point represents the new amount incurred since the previous collection.

Example of a Counter sequentially recording additions of 4, 3, and 5:

| Collection Interval | New Amount | Cumulative Value | Delta Value |
|---|---:|---:|---:|
| Interval 1 | 4 | 4 | 4 |
| Interval 2 | 3 | 7 | 3 |
| Interval 3 | 5 | 12 | 5 |

Both representations describe the same measurement. Temporality is determined by the metric reader/exporter configuration and the receiving system; the application still calls `counter.add(...)` with the exact same semantics. Do not assume every backend accepts cumulative or that every exporter always emits delta. Verify support across the exporter, Collector, and backend in your active configuration.

### Resets on Process Restart

An in-process Counter can start over when the process restarts. With cumulative data, data points may get a new start time or exhibit a reset according to source semantics. The backend must detect resets rather than interpreting them as a negative amount. With delta data, each collection interval reports the new amount since the corresponding checkpoint.

Do not try to persist a Java Counter across restarts via a global variable or manually subtract values to hide a reset. If you need a durable total across restarts, the source of truth must be a business system or persistent data store; metrics are observability signals, not a transactional ledger.

## 9. Thread-Safe Counter Recording in Multi-Threaded Environments

OpenTelemetry instruments are designed to be usable from multiple threads. Multiple concurrent requests can call `add` on the same Counter. There is no need to create a separate Counter per thread or synchronize manually around every recording just to protect the instrument.

Example in a Spring service:

```java
@Service
public class OrderService {
    private final LongCounter created;

    public OrderService(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.acme.orders", "1.0.0");
        this.created = meter.counterBuilder("orders.created")
                .setDescription("Total number of orders created")
                .setUnit("{order}")
                .build();
    }

    public Order create(CreateOrderCommand command) {
        Order order = persist(command);
        created.add(1, Attributes.of(
                AttributeKey.stringKey("order.channel"), command.channel()));
        return order;
    }

    private Order persist(CreateOrderCommand command) {
        // Business logic to persist the order.
        return new Order();
    }
}
```

The example assumes the application provides a configured `OpenTelemetry` bean and that `OpenTelemetry`, `Meter`, `Attributes`, `AttributeKey`, and `LongCounter` are imported. The Counter is created in the constructor and reused. Recording after the business operation succeeds ensures `orders.created` accurately reflects the event; if you need to count failed attempts too, define a separate metric with clear semantics.

Do not place business side effects inside attribute construction. Recording a metric should be a lightweight observation operation; if no SDK is present or the instrument is in no-op mode, business logic must still function normally.

## 10. Counter and Common Mistakes

| Design Mistake | Consequence | Fix |
|---|---|---|
| Using Counter for active requests | Cannot decrement when request finishes | Use UpDownCounter or Observable Gauge |
| Recording negative values to decrement Counter | Violates monotonic semantics | Choose an instrument for increasing/decreasing quantities |
| Using Counter to measure latency | No time distribution | Use Histogram with an appropriate time unit |
| Creating instruments per request | Wastes resources and complicates instrumentation management | Create once and reuse |
| Putting order ID or email into attributes | High cardinality, increased cost, and data risks | Use grouping dimensions with small value sets |
| Recording Counter before business completes while naming it `created` | Metrics may count failed operations | Record at the point of success or rename to reflect true meaning |
| Computing rate manually in application code | Breaks on restarts, multiple instances, or uneven sampling | Let the backend calculate rate/increase |
| Treating metrics as a durable data source | Loss of reconciliation on process restart or dropped telemetry | Use the business store as the source of truth |
| Assuming `add` means the backend received the data | Ignores reader, processor, exporter, and Collector | Inspect the export pipeline separately when diagnosing |

## 11. Testing Counter

Instrumentation can be tested using a test SDK or an in-memory metric reader without needing a production backend:

1. Create a test SDK/MeterProvider and obtain a `Meter`.
2. Create the Counter with the expected name, description, unit, and attributes.
3. Call `add` with several non-negative values.
4. Collect metrics and assert the instrument name, sum type, monotonic flag, unit, and attributes.
5. Verify different attribute groups produce separate data points as expected.
6. Test execution paths without an SDK to ensure business logic does not depend on metric recording.

At the integration layer, verify that the exporter and Collector receive the expected metric signals, temporality, and Resource. Do not rely on a unit test to claim that the production backend persisted the data; that is a separate pipeline verification step.

## Counter Usage Checklist

- [ ] The measured quantity only increases and never needs to decrease.
- [ ] Each event or new amount is recorded via `add` with a non-negative value.
- [ ] `LongCounter` is chosen for discrete counts and `DoubleCounter` when fractional values are needed.
- [ ] Name, description, and unit accurately reflect the cumulative quantity.
- [ ] The instrument is created once and reused across requests/threads.
- [ ] Attributes have low cardinality, stable types, and contain no sensitive data.
- [ ] UpDownCounter is used for rising/falling quantities and Histogram for distributions.
- [ ] Understand that the exporter/backend may use delta or cumulative temporality.
- [ ] Backend handles resets on process restart; metrics do not replace durable data stores.
- [ ] Tested both measurement in the SDK and the export path through the Collector.

Counter is the tool for recording total event counts or strictly increasing quantities. Application code only needs to add non-negative values at the right business moment; the SDK and metrics pipeline handle aggregation, temporality, and export. When selecting the right instrument, setting clear names/units, and keeping attributes low-cardinality, Counter helps Java/Spring Boot applications track rates of requests, orders, retries, or traffic consistently.
