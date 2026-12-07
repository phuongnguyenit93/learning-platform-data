# UpDownCounter: Recording Increasing or Decreasing Variations

`UpDownCounter` is a synchronous metric instrument used to record a quantity that can increase or decrease based on events. Each call to `add()` can add a positive or negative value to the measurement. This instrument fits active requests, running tasks, open connections, or items waiting in a queue when the application observes all events that change that quantity.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, metrics complement traces and logs with an aggregated view for Java/Spring Boot applications. This article focuses on the semantics of `UpDownCounter`, bidirectional recording, balancing start and end of an operation, distinguishing it from `Counter` and `ObservableGauge`, as well as reading the data and controlling attributes.

## 1. What Is UpDownCounter Used to Measure?

Some quantities in a system do not strictly increase. When a request starts, the number of in-flight requests increases; when it finishes, that count decreases. When a task is pushed to a queue, queue depth increases; when a worker pops a task, queue depth decreases. When a connection is opened, active connections increase; when closed, they decrease.

`UpDownCounter` records those changes using an instrument with a non-monotonic sum aggregation. The accumulated value can go up or down. If the application emits all changes across the full lifecycle, the aggregation at a point in time represents the current count of the tracked quantity.

| Quantity | Increasing Event | Decreasing Event |
|---|---|---|
| Requests in flight | Request starts | Request completes or is canceled |
| Running tasks | Worker begins executing task | Task finishes |
| Open connections | Connection opens | Connection closes |
| Pending jobs | Job is enqueued | Job is dequeued or removed from queue |
| Active reservations | Reservation is created | Reservation is released or expires |

For example, if three requests start and one request finishes, the recorded values are `+1`, `+1`, `+1`, `-1`; the current total is 2 requests. When the remaining two requests finish, the total returns to 0.

## 2. Distinguishing UpDownCounter from Counter and ObservableGauge

These three instruments can look similar because they all produce numeric data, but their semantics differ:

| Instrument | Recording Mechanism | Suitable Quantities |
|---|---|---|
| `Counter` | Adds non-negative values only; total strictly increases over the series lifetime | Total requests, total orders completed, retry count |
| `UpDownCounter` | Adds positive or negative values; total can rise or fall | Requests in flight, open connections, event-tracked queue depth |
| `ObservableGauge` | Reads the current value from a callback when the SDK collects | Queue size read directly from the queue, heap used, current worker count |

Choose the instrument based on the quantity's meaning, not simply whether the value is an integer:

- Total received requests never decrease, so use `Counter`.
- Requests currently being processed increase at start and decrease at completion, so use `UpDownCounter`.
- If a queue has a reliable `size()` API and you want to read the current value directly on each collection, `ObservableGauge` may be more appropriate.

`UpDownCounter` is not a gauge reading current state. It records changes reported by the application. If an increment or decrement is missed, the aggregated sum may no longer match the true state. For data sources that only expose snapshot reads, consider an observable instrument instead of trying to emulate every change.

## 3. Initializing UpDownCounter in OpenTelemetry Java

Obtain a `Meter` from the application's shared `OpenTelemetry` instance, then build a `LongUpDownCounter` with `upDownCounterBuilder()`:

```java
Meter meter = openTelemetry.getMeter("com.example.checkout");

LongUpDownCounter inFlightRequests = meter
    .upDownCounterBuilder("app.requests.in_flight")
    .setDescription("Number of requests currently being processed")
    .setUnit("{request}")
    .build();
```

Configuration components:

- **Instrumentation scope:** `com.example.checkout` identifies the module producing the metric.
- **Instrument name:** `app.requests.in_flight` describes the measured quantity and should be stable.
- **Description:** explains the metric so dashboard users understand its exact meaning.
- **Unit:** `{request}` denotes request count following UCUM-style unit notation.
- **Build:** creates a shared instrument for the application lifecycle.

Create the instrument once in a constructor or singleton bean, and reuse it. Do not create a new meter or instrument per request. If using a Spring Boot starter, inject the `OpenTelemetry` instance managed by the starter; do not instantiate an extra `SdkMeterProvider` just to create a metric.

## 4. Recording Changes with add()

`LongUpDownCounter.add()` takes a value to add to the measurement. A positive value increases the sum; a negative value decreases it. You can also pass `Attributes` to classify the measurement.

```java
inFlightRequests.add(1);
// A request starts processing.

inFlightRequests.add(-1);
// The request has completed.
```

For an event-counted quantity, steps of `+1` and `-1` are typical. If the quantity can change by larger amounts, you can add or subtract the corresponding number as long as the unit and semantics remain consistent.

### 4.1. Using Attributes

Attributes indicate which group of operations is changing. For example, you can distinguish request types with a finite value set:

```java
private static final Attributes CHECKOUT_ATTRIBUTES = Attributes.of(
    AttributeKey.stringKey("operation"), "checkout"
);

inFlightRequests.add(1, CHECKOUT_ATTRIBUTES);
// ... process request ...
inFlightRequests.add(-1, CHECKOUT_ATTRIBUTES);
```

You must use the same set of attributes for both the increment and decrement. If you increment with `operation=checkout` but decrement with `operation=payment`, the two measurements belong to two separate time series; the checkout series will not be subtracted properly and the payment series may go negative.

Do not use `request.id`, `user.id`, email, full URLs, or free-form values as metric attributes. Every attribute combination can create a distinct time series. Prefer low-cardinality dimensions such as `operation`, `request.class`, or `region` if the values are bounded and genuinely needed for analysis.

## 5. Balancing Increments and Decrements Across the Operation Lifecycle

The most important rule with `UpDownCounter` is that every increment must have a corresponding decrement when the operation ends. If you only increment without decrementing, the metric will keep growing even though the actual number of operations dropped. If you decrement twice, the value can turn negative or fall below reality.

### 5.1. Using try/finally for Synchronous Processing

```java
@Service
class RequestTracker {
    private static final Attributes ATTRIBUTES = Attributes.of(
        AttributeKey.stringKey("operation"), "checkout"
    );

    private final LongUpDownCounter inFlight;

    RequestTracker(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.example.checkout");
        this.inFlight = meter.upDownCounterBuilder("app.requests.in_flight")
            .setDescription("Number of checkout requests currently being processed")
            .setUnit("{request}")
            .build();
    }

    <T> T track(Supplier<T> operation) {
        inFlight.add(1, ATTRIBUTES);
        try {
            return operation.get();
        } finally {
            inFlight.add(-1, ATTRIBUTES);
        }
    }
}
```

`finally` executes whether the operation returns normally or throws an exception, so the decrement is still recorded. If there are multiple return branches, do not place `add(-1)` separately in each branch as it is easy to miss one or decrement twice.

### 5.2. Handling Errors and Cancellation

For failed, timed-out, or canceled requests, define the exact moment when the operation is considered finished. Once a request has been counted as in-flight, every termination path must decrement the count once.

```java
inFlight.add(1, ATTRIBUTES);
try {
    return paymentGateway.authorize(command);
} catch (PaymentGatewayException error) {
    // Handle or rethrow exception per business logic.
    throw error;
} finally {
    inFlight.add(-1, ATTRIBUTES);
}
```

Do not decrement immediately upon submitting an asynchronous task if the task is still running. For async operations, the decrement should occur when the task actually finishes, fails, or is canceled according to the application's semantics.

### 5.3. Asynchronous Tasks

With `CompletableFuture`, you can attach the decrement to a completion callback:

```java
inFlight.add(1, ATTRIBUTES);
CompletableFuture<PaymentResult> future;
try {
    future = CompletableFuture.supplyAsync(
        () -> paymentGateway.authorize(command),
        executor
    );
} catch (RuntimeException submitError) {
    // Submission failed before the future was created.
    inFlight.add(-1, ATTRIBUTES);
    throw submitError;
}
return future.whenComplete((result, error) -> inFlight.add(-1, ATTRIBUTES));
```

In this example, `whenComplete` is called when the future finishes normally, exceptionally, or is canceled. The `catch` block handles synchronous submission failure before the callback is registered. Ensure only one completion path is responsible for decrementing; do not add a decrement in both the callback and the caller layer.

Note that `CompletableFuture.cancel()` does not guarantee that code already executing inside the task stops immediately. If the metric represents actually running work, decrement when execution truly exits; if the metric represents pending futures, the completion/cancellation callback may be the right boundary. Choose the semantics before naming the metric.

## 6. Example: Tracking In-Flight Requests in Spring Boot

A service can use `UpDownCounter` to record the number of active operations:

```java
@Service
class OrderService {
    private static final Attributes ATTRIBUTES = Attributes.of(
        AttributeKey.stringKey("operation"), "order.submit"
    );

    private final LongUpDownCounter activeOperations;
    private final OrderRepository repository;

    OrderService(OpenTelemetry openTelemetry, OrderRepository repository) {
        Meter meter = openTelemetry.getMeter("com.example.orders");
        this.activeOperations = meter
            .upDownCounterBuilder("app.operations.in_flight")
            .setDescription("Number of active order submit operations")
            .setUnit("{operation}")
            .build();
        this.repository = repository;
    }

    Order submit(OrderCommand command) {
        activeOperations.add(1, ATTRIBUTES);
        try {
            return repository.save(Order.from(command));
        } finally {
            activeOperations.add(-1, ATTRIBUTES);
        }
    }
}
```

This is a business-level instrumentation example; if HTTP server instrumentation already provides an active-requests metric per Semantic Conventions, clearly define what operation this custom metric measures to avoid creating two metrics with the same meaning. `operation=order.submit` is a stable dimension; do not add `order.id` to the metric.

## 7. Aggregation and How to Read the Data

`UpDownCounter` is aggregated as a non-monotonic Sum (`is_monotonic=false`). Each `add()` call contributes a change to the sum. The SDK/reader/exporter can export data with supported temporality, such as delta or cumulative; the backend must properly handle non-monotonic Sum semantics.

An illustrative event sequence:

| Timestamp | Event | Value Added | Total After Event |
|---|---|---:|---:|
| T1 | Request A starts | +1 | 1 |
| T2 | Request B starts | +1 | 2 |
| T3 | Request A finishes | -1 | 1 |
| T4 | Request C starts | +1 | 2 |
| T5 | Request B finishes | -1 | 1 |
| T6 | Request C finishes | -1 | 0 |

With cumulative temporality, data points represent the cumulative sum since the start of the data series. With delta temporality, each data point represents the sum of changes over an interval; the backend must accumulate deltas along the time series and handle resets to reconstruct the current value. Dashboards must use queries that understand non-monotonic sum semantics; computing a rate or summing over an arbitrary window does not automatically yield the current number of active requests.

When the application restarts, an instance's metric series may reset or restart depending on temporality and backend. Use Resource attributes such as `service.instance.id` to distinguish instances, and understand how the backend handles resets before aggregating at the service level.

### 7.1. Collection and Export via MetricReader

`add()` records measurements into the SDK; it does not send a network request on every call. `SdkMeterProvider` manages the instruments and `MetricReader` collects data according to the configured mechanism. Example using `PeriodicMetricReader` and OTLP/gRPC exporter:

```java
OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

PeriodicMetricReader reader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(Duration.ofSeconds(30))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(reader)
    .build();
```

The 30-second interval is purely illustrative. Shorter intervals update metrics faster but increase export frequency; longer intervals reduce load but delay data arrival at the backend. If a Spring Boot starter or Java agent already manages the meter provider and exporter, obtain a `Meter` from that SDK rather than creating a second provider.

## 8. Is UpDownCounter Safe for Concurrent Writes Across Multiple Threads?

The SDK is designed so multiple threads can record measurements to the same instrument. Applications do not need to maintain an `AtomicLong` just to increment/decrement and resend on every change; you can call `add()` directly from the threads executing work.

However, thread safety at the instrument level does not guarantee that the application's lifecycle logic is correct. The following bugs can still corrupt the sum:

- Two callbacks both finish one task and both call `add(-1)`.
- A task is canceled without invoking the decrement callback.
- A task is incremented before submission, submission fails, and it is not decremented.
- The increment and decrement use different attributes.
- A processing path increments twice due to retries but only decrements once.

Design a single increment point and a single completion point for each operation. For async tasks, test success, exception, cancellation, and submission failure. Do not use metrics to drive system correctness; metrics are for observability, not an authoritative state store.

## 9. When Should You Use ObservableGauge Instead?

If the application can read the current state directly from a reliable source, `ObservableGauge` is often more suitable than manually adding/subtracting on every event.

For example, a queue implementation with a `size()` method:

```java
ObservableLongGauge queueSize = meter.gaugeBuilder("app.queue.size")
    .ofLongs()
    .setDescription("Number of items currently in the queue")
    .setUnit("{item}")
    .buildWithCallback(observer -> observer.record(queue.size()));
```

This example illustrates an observable gauge reading a snapshot when the SDK collects. The exact builder API should match the OpenTelemetry Java version in use. For external queue sources, consider the cost and latency of `size()`; callbacks should not perform slow network operations or block.

Comparison of choices:

- Use `UpDownCounter` when the application fully controls the events changing the count.
- Use `ObservableGauge` when you want to read the current value from an existing state source.
- Use `Counter` when you only care about a monotonically increasing total event count.

## 10. Cardinality and Attribute Design

Attributes determine how the backend splits a metric into time series. With `UpDownCounter`, even for the same quantity, every attribute combination is a separate series. Therefore, attributes on increment and decrement must match, and the value domain must be controlled.

Examples of suitable dimensions:

- `operation`: `order.submit`, `payment.authorize`.
- `worker.pool`: `default`, `batch`.
- `outcome`: `success`, `error`, if the measurement is genuinely split by outcome and values are bounded.

Examples of unsuitable dimensions:

- `request.id`, `trace.id`, `user.id`.
- `order.id`, `customer.email`.
- Actual URLs containing path parameters or query strings.
- Free-form exception names or request payloads.

You do not always want to attach `outcome` to an in-flight metric: outcome is only known once the operation finishes, whereas an active count must be incremented and decremented using the same attributes. If you want to measure failed operations, use a separate `Counter` for error events instead of trying to change attributes on the `UpDownCounter` decrement.

## 11. Common Issues and How to Investigate

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Value climbs endlessly | Missing `add(-1)` on an exit branch | Put the decrement in `finally` or a completion callback |
| Negative value | Double decrement, missed increment, or mismatched attributes | Audit lifecycle and reconcile increment/decrement pairs |
| Per-operation data fragmented | Different attributes at increment vs. decrement | Use the same immutable `Attributes` for both calls |
| Queue depth doesn't match reality | Missed events or state changed outside the application | Use `ObservableGauge` to read snapshots if appropriate |
| Metric generates too many time series | Attributes contain IDs or dynamic URLs | Reduce cardinality and use bounded dimensions |
| Numbers jump abnormally after restart | Resource/instance changed or backend handles resets differently | Inspect `service.instance.id` and temporality |
| Async tasks still counted in-flight after cancel | Completion callback doesn't handle cancellation | Attach decrement to the completion path including cancellation |

## 12. Implementation Workflow

When adding `UpDownCounter` to a Java/Spring Boot application:

1. Identify a quantity that can rise and fall, along with the exact events that change it.
2. Check whether `Counter` or `ObservableGauge` fits better.
3. Create the instrument once with a clear name, description, and unit.
4. Select low-cardinality attributes and use the exact same attribute set for both increments and decrements.
5. Record `add(+n)` when the operation truly starts.
6. Record `add(-n)` exactly once when the operation completes, fails, or is canceled.
7. For async tasks, handle both submission failure and all completion paths.
8. Verify the aggregation is non-monotonic sum and dashboards query its semantics properly.
9. Check concurrency, restarts, Resource instance identity, and metric cardinality.
10. Compare the metric against actual state sources in a representative load test.

## 13. Key Takeaways

- `UpDownCounter` records positive or negative changes of a quantity.
- Use it for active requests, running tasks, open connections, or event-tracked queue depth.
- `Counter` fits monotonically increasing event totals; `ObservableGauge` fits reading current state snapshots.
- Every increment requires a matching decrement; use `finally` or completion callbacks to avoid omissions.
- Increment and decrement must use the same attributes to update the same time series.
- The SDK supports concurrent writes, yet async/cancellation logic must still guarantee decrementing exactly once.
- `UpDownCounter` aggregates into a non-monotonic sum; the backend must interpret temporality accurately.
- Do not use IDs or high-cardinality data as metric attributes.
- Metrics serve observability and do not replace the application's authoritative state source.
