# Choosing an Instrument from the Quantity and Real-World Observation

When adding metrics to a Java/Spring Boot application, the first question is not "should I use Counter or Gauge?" but rather "what quantity needs to be observed, how does it change, and how do we need to aggregate the data?". Some quantities count monotonically increasing events, some represent current counts that can rise or fall, some describe time distributions, and others are instantaneous values read from the JVM or a library.

The OpenTelemetry Metrics API provides instruments corresponding to those semantics. Choosing the right instrument helps the SDK and backend interpret measurements accurately, enables proper aggregation, and prevents dashboards from displaying misleading results. This article focuses on choosing an instrument based on the quantity and observation method, as well as when to record measurements synchronously versus reading values asynchronously via callbacks.

## 1. Start from the Observation Question

Before choosing an API, describe the quantity using a concrete question:

- How many orders have been created in this time period?
- How many requests are currently being processed right now?
- How long does each payment take and what is the latency distribution?
- How many items are currently in the queue?
- How many bytes of heap is the JVM currently using?
- How many total events has an external library recorded?

These questions may refer to the same domain yet require different types of measurement. "Processed requests" is a cumulative event count; "active requests" is a current count; "request processing time" is a duration distribution; "heap in use" is a current value. Do not select an instrument based solely on the quantity's name.

```mermaid
flowchart TD
    A[Quantity to observe] --> B{What is being measured?}
    B -->|Monotonically increasing events| C[Counter]
    B -->|Quantity that can increase and decrease| D[UpDownCounter]
    B -->|Distribution of values or duration| E[Histogram]
    B -->|Current value read via callback| F{Can instances be summed?}
    F -->|Yes, it is a total count| G[ObservableUpDownCounter]
    F -->|No, only an observed value is needed| H[ObservableGauge]
    B -->|External cumulative counter| I[ObservableCounter]
```

This diagram is a starting point. The final decision also depends on how the data is collected, whether it can be summed across instances, how the backend aggregates it, and which semantic conventions apply.

## 2. Distinguishing Synchronous and Asynchronous Instruments

The OpenTelemetry Java Metrics API has two primary ways of recording:

- **Synchronous instrument:** application code calls `add()` or `record()` right when the event occurs. For example, a Counter increments when an order is created, or a Histogram records duration when an operation finishes.
- **Asynchronous instrument:** the application registers a callback; the SDK invokes the callback during metrics collection to read the value at that moment. For example, reading used heap or current connection count from a library.

| Observation Mode | Characteristics | Typically Suitable Instruments |
|---|---|---|
| Recorded per event or operation | Clear point in time when it occurs | Counter, UpDownCounter, Histogram |
| Read state from an existing source | No update events via the metrics API; read at collection time | ObservableCounter, ObservableUpDownCounter, ObservableGauge |

Synchronous instruments fit when the application controls the changing events. Asynchronous instruments fit when the value resides in another source and should be read periodically. You do not need to spawn a separate thread to invoke callbacks; the SDK schedules callbacks during the reader's collection cycle.

## 3. Counter: Counting Monotonically Increasing Events

`Counter` is used to count events whose value only increases or stays the same. Each time an event occurs, the application calls `add()` with a non-negative value. Examples: orders created, emails sent successfully, or messages processed.

```java
LongCounter ordersCreated = meter.counterBuilder("app.orders.created")
    .setDescription("Number of orders created")
    .setUnit("{order}")
    .build();

ordersCreated.add(1);
```

A synchronous Counter is appropriate when code knows the exact moment an event happens. Do not use a Counter to represent pending orders or active requests because those values can decrease.

### When Should You Not Increment a Counter?

Do not increment a Counter on every state read. For instance, if one scrape sees 1,200 total processed messages and the next sees 1,250, do not add 1,200 and then add 1,250 to a synchronous Counter. That would produce an inflated fake sum. If a source already maintains a cumulative counter, use `ObservableCounter` to read the current absolute value.

Nor is Counter a tool for storing arbitrary values. If you need to record processing time, payload size, or transaction amounts, choose Histogram or another instrument matching the quantity's meaning.

## 4. UpDownCounter: Counting Quantities That Can Increase and Decrease

`UpDownCounter` is for quantities that can rise or fall based on events. The application calls `add()` with a positive number when the count increases and a negative number when it decreases. Examples: active requests, running tasks, or items in a queue when the application controls enqueue/dequeue operations.

```java
LongUpDownCounter activeRequests = meter.upDownCounterBuilder(
        "app.http.active_requests")
    .setDescription("Number of requests currently being processed")
    .setUnit("{request}")
    .build();

activeRequests.add(1);
try {
    handleRequest();
} finally {
    activeRequests.add(-1);
}
```

Place the decrement in `finally` so the count is adjusted even when request processing fails. If code has multiple exit paths or cancellation, ensure every increment has exactly one matching decrement.

### UpDownCounter and Aggregation Across Instances

UpDownCounter has non-monotonic sum semantics. If each pod records its active request count, the backend can sum the measurements to view total active requests across the entire service. This differs from individual metrics like CPU temperature or heap ratio, which should not be summed across instances.

Do not use UpDownCounter to record completion counts. Completion count is a Counter; active count is an UpDownCounter. The two metrics answer different questions and are often useful when viewed together.

## 5. Histogram: Observing Value Distributions

`Histogram` records multiple values of the same quantity so the SDK/backend can aggregate them into a distribution. Common use cases include processing duration, payload size, batch record count, or response size.

```java
DoubleHistogram paymentDuration = meter.histogramBuilder(
        "app.payment.authorization.duration")
    .setDescription("Duration of payment authorization")
    .setUnit("s")
    .build();

long startedAt = System.nanoTime();
try {
    paymentGateway.authorize(request);
} finally {
    double elapsedSeconds =
        (System.nanoTime() - startedAt) / 1_000_000_000.0;
    paymentDuration.record(elapsedSeconds);
}
```

Histogram is more appropriate than Counter or Gauge when you need to know the distribution. An average can hide a group of very slow requests; histograms let the backend compute percentiles or display buckets according to the aggregation configuration.

### Choosing the Right Unit

The unit must accurately describe the recorded value:

| Quantity | Suggested Unit |
|---|---|
| Processing duration | `s` |
| Memory size or payload | `By` |
| Request count | `{request}` |
| Order count | `{order}` |
| Ratio from 0 to 1 | `1` |

Do not record milliseconds while declaring the unit as seconds. When measuring with `System.nanoTime()`, compute the difference first, then convert to the chosen unit. `System.nanoTime()` is for measuring duration, not absolute timestamps.

### Histogram Is Not a Gauge

Histogram stores the distribution of many recordings. Gauge observes a single current value. If you want to know "how is request latency over the last 5 minutes distributed?", use Histogram. If you want to know "how many connections are open right now?", use an appropriate state-observing instrument.

## 6. ObservableCounter: Reading Cumulative Counters from External Sources

`ObservableCounter` is used when another source already maintains a monotonically increasing counter and the application can only read the current value at collection time. Examples include an MBean or native library exposing the total number of events since process startup.

```java
ObservableLongCounter completedJobs = meter.counterBuilder(
        "app.jobs.completed")
    .ofLongs()
    .setDescription("Cumulative jobs completed from the worker runtime")
    .setUnit("{job}")
    .buildWithCallback(measurement ->
        measurement.record(workerRuntime.completedJobCount()));
```

The callback reads the absolute cumulative value, not the delta since the previous read. The SDK and reader handle the measurement according to the instrument's semantics and selected temporality. Do not use ObservableCounter if the source can decrease or reset in unmodeled ways; when a source resets, understand the counter lifecycle and start timestamp so the backend does not misinterpret it.

If the application controls every increment event, a synchronous Counter is usually simpler and clearer. ObservableCounter is intended for counters that already exist in another source and are read periodically.

## 7. ObservableUpDownCounter: Reading Total Counts That Can Rise or Fall

`ObservableUpDownCounter` uses a callback to read a current total count that can increase or decrease. For example, the number of items sitting in a queue managed by a library when the application does not receive individual enqueue/dequeue events to update a synchronous UpDownCounter.

```java
ObservableLongUpDownCounter queueDepth = meter.upDownCounterBuilder(
        "app.orders.queue.depth")
    .ofLongs()
    .setDescription("Current number of orders waiting in the queue")
    .setUnit("{order}")
    .buildWithCallback(measurement ->
        measurement.record(queueClient.currentDepth()));
```

This instrument has non-monotonic sum semantics. If each instance observes its own queue, the backend can sum the values to view the total pending items across all instances when summing matches the operational question.

If queue size is strictly a local per-instance value to display and summing is not meaningful, you can use ObservableGauge. Decide based on how operators will aggregate the data, not solely on whether the value can go up or down.

## 8. ObservableGauge: Reading Non-Additive Current Values

`ObservableGauge` uses a callback to record one or more observed values at collection time. It fits current values that should not be summed into a total, such as temperature, utilization ratios, heap level, or other state values.

```java
ObservableDoubleGauge heapUtilization = meter.gaugeBuilder(
        "app.jvm.heap.utilization")
    .ofDoubles()
    .setDescription("Fraction of JVM heap currently in use")
    .setUnit("1")
    .buildWithCallback(measurement -> {
        MemoryUsage usage = memoryMxBean.getHeapMemoryUsage();
        long max = usage.getMax();
        if (max > 0) {
            measurement.record((double) usage.getUsed() / max);
        }
    });
```

Gauge fits heap utilization because summing ratios across multiple JVMs is meaningless. If you need total heap used across the entire service, you can observe `heap.used` per instance and aggregate that value appropriately in the backend; do not sum percentages.

ObservableGauge can record multiple observations in one callback, each with its own attribute set—for instance, one value per pool or partition. The attribute set must be stable and bounded to prevent uncontrolled cardinality growth.

## 9. Instrument Selection Table by Quantity

| Question | Instrument | Why |
|---|---|---|
| How many orders were created? | `Counter` | Monotonically increasing event, recorded at creation |
| How many requests are active? | `UpDownCounter` | Count increases on start and decreases on completion |
| How is payment duration distributed? | `Histogram` | Distribution and percentiles are needed |
| Runtime source exposes total completed jobs? | `ObservableCounter` | Reads cumulative counter from external source |
| A library exposes current messages that can go up/down? | `ObservableUpDownCounter` | Reads a non-monotonic total count |
| What is the current heap utilization? | `ObservableGauge` | Current value, not summed across instances |
| Current temperature or CPU ratio? | `ObservableGauge` | Observed value, not a cumulative event |
| Size of each processed batch? | `Histogram` | Distribution of item counts per execution is needed |

This is a common selection guide. A quantity can be observed at different levels. For example, queue depth can use UpDownCounter if code receives every change, ObservableUpDownCounter if reading a cumulative state from a library, and ObservableGauge if only per-instance current values matter without summing.

## 10. Choosing by Observation Pattern: Event, State, or Distribution

A useful check is to classify the data before writing code:

| Observation Pattern | Typical Question | How to Record |
|---|---|---|
| Event occurrence | How many times was an operation performed? | Record `add(1)` to Counter |
| Existing count | How many requests/tasks are currently open? | Increment/decrement UpDownCounter or read ObservableUpDownCounter |
| Current value | What is the current heap, ratio, or temperature? | ObservableGauge |
| Multi-sample distribution | How are latency or payload sizes distributed? | Record each sample to Histogram |
| Cumulative total managed elsewhere | How many has an MBean/library counted? | ObservableCounter |

Do not use Gauge as a replacement for every instrument type just because Gauge can display a number. Backends may apply different aggregations depending on the instrument. Choosing the wrong one can invalidate cross-instance sums, rates, or percentiles.

## 11. Organizing Meters and Instruments in Spring Boot

`Meter` represents the instrumentation scope that creates instruments. In a Spring Boot application, you can obtain `OpenTelemetry` via dependency injection and create the meter and instruments once in a metrics-management bean. Do not create new instruments on every request.

```java
@Component
public class OrderMetrics {
    private final LongCounter ordersCreated;
    private final LongUpDownCounter activeRequests;
    private final DoubleHistogram orderDuration;

    public OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.orders", "1.0.0");

        ordersCreated = meter.counterBuilder("app.orders.created")
            .setDescription("Number of orders created")
            .setUnit("{order}")
            .build();

        activeRequests = meter.upDownCounterBuilder(
                "app.orders.active_requests")
            .setDescription("Number of order requests in progress")
            .setUnit("{request}")
            .build();

        orderDuration = meter.histogramBuilder(
                "app.orders.processing.duration")
            .setDescription("Order processing duration")
            .setUnit("s")
            .build();
    }

    public void orderCreated() {
        ordersCreated.add(1);
    }

    public void requestStarted() {
        activeRequests.add(1);
    }

    public void requestFinished() {
        activeRequests.add(-1);
    }

    public void recordDuration(double seconds) {
        orderDuration.record(seconds);
    }
}
```

The bean holds shared instruments throughout the application lifecycle. Business services call meaningful methods like `orderCreated()` rather than creating meters themselves. If you want to add attributes, methods can accept normalized attributes or construct `Attributes` from a bounded set of values.

## 12. Attributes Determine Analytical Capability and Cardinality

The instrument states what kind of measurement it is; attributes provide dimensions to group the data. For example, order count can be broken down by sales channel or order type:

```java
AttributeKey<String> channelKey =
    AttributeKey.stringKey("order.channel");

ordersCreated.add(1, Attributes.of(channelKey, "web"));
```

Attributes should have a finite set of values with clear meaning. Common dimensions include route template, HTTP method, status class, business type, or pool name. Avoid attaching user ID, order ID, session ID, request ID, email, or URLs containing dynamic values to metric attributes.

Each attribute combination can create a separate time series. A metric with `route`, `status`, and `tenantId` having many values can produce very high cardinality. That increases memory usage, ingestion cost, and query latency. If you need to investigate individual requests, use trace/log correlation; do not use metric labels with unique per-request values.

Do not add `trace_id` or `span_id` as regular attributes. When the SDK and exporter support exemplars, exemplars can carry references to representative traces without creating a time series per trace.

## 13. Instrument, Aggregation, and Temporality Are Distinct Layers

The instrument defines the measurement semantics at the API level. SDK aggregation converts measurements into aggregated forms such as Sum, Histogram, or LastValue. The metric reader/exporter determines how data is read and exported, including the temporality compatible with the backend. Views can customize aggregation, bucket boundaries, attribute filtering, or cardinality limits.

| Layer | Decisions |
|---|---|
| Instrument API | Counter, UpDownCounter, Histogram, ObservableCounter, ObservableUpDownCounter, ObservableGauge |
| SDK aggregation | Sum, Histogram, LastValue, and corresponding configurations |
| MetricReader/exporter | Collection interval, format, and export temporality |
| View | Change aggregation, histogram boundaries, filter attributes, or limit cardinality |

For instance, a Histogram can have bucket boundaries configured to match target latency via a View. This does not change the instrument's meaning: it still records a time distribution. Likewise, choosing Delta or Cumulative temporality does not turn a Counter into a Gauge. Keep the instrument semantics accurate before tuning export behavior.

Do not assume every backend supports every aggregation or temporality. Check the SDK, exporter, Collector, and backend you are using. If a dashboard needs p95, verify that the pipeline preserves suitable histogram data rather than exporting only an average.

## 14. Asynchronous Instrument Callbacks Must Be Lightweight and Stable

Observable instrument callbacks are invoked during the collection cycle. Therefore, callbacks must execute quickly, without blocking, and without side effects.

Do:

- Read values from an in-memory source or an API with predictable response time.
- Take a consistent snapshot if multiple related fields must be observed together.
- Record necessary attributes with bounded cardinality.
- Handle cases where the source is not ready or returns invalid values under a clear policy.
- Keep callbacks simple, testable, and free of business state mutations.

Avoid:

- Calling network services or slow database queries inside callbacks.
- Performing heavy computations or traversing large data structures on every collection.
- Logging continuously on every successful callback execution.
- Creating new instruments or registering new callbacks inside the callback itself.
- Returning fake values like `0` when the source cannot be read if doing so misleads dashboards as real state.

If you need state from a slow API, update a cache/snapshot via a separate mechanism and have the callback read the latest snapshot. Record snapshot freshness if stale data could distort operational decisions.

## 15. Avoid Duplicate Measurements and Pick One Authoritative Source

A Spring Boot application might simultaneously enable the OpenTelemetry Java Agent, Micrometer binders, Spring Boot Actuator, and manual instruments. Multiple components may measure the same quantity, such as JVM memory or HTTP request duration.

Before adding a new instrument, determine:

1. Is the quantity already provided by the Java Agent, Spring Boot/Micrometer, or a library?
2. If so, what are the current metric name, unit, and attributes?
3. Is a separate metric needed due to different conventions or business scope?
4. Do the two sources measure the exact same quantity or merely have similar names?
5. Are both being exported to the same backend or summed together?

If two instruments both count requests, but one measures server requests and the other measures client requests, they have different meanings. If both count the same business event at the same boundary, data can be doubled. Identify the authoritative source and disable or distinguish the other source.

Do not rename a metric to hide duplicate measurement. Resolve duplication at the instrumentation source or pipeline and keep dashboards interpreting the true semantics.

## 16. Example: Choosing Instruments for an E-Commerce Service

Suppose `order-service` needs to monitor order intake and processing. A metric suite might include:

| Quantity | Instrument | When Recorded / Read | Goal |
|---|---|---|---|
| Orders created successfully | Counter | Call `add(1)` after successful creation | Throughput over time |
| Concurrent requests in flight | UpDownCounter | `+1` on start, `-1` on finish | Current load |
| Order processing duration | Histogram | Record duration upon completion | Latency distribution and percentiles |
| Pending orders in broker-managed queue | ObservableUpDownCounter | Read queue depth each collection | Total backlog across workers/instances if summing is meaningful |
| Heap utilization | ObservableGauge | Read used/max from JVM | Current memory state per instance |
| Total retries managed by runtime library | ObservableCounter | Read cumulative retry count | Track cumulative count from external source |

From this suite, operators can see whether successful order creation is rising or falling, whether active requests exceed processing capacity, how p95 latency changes, whether the queue backlog grows persistently, and whether heap utilization is abnormal on a specific instance.

If the queue is managed directly in code and the application receives every enqueue/dequeue, UpDownCounter can be used instead of ObservableUpDownCounter. If you only need to display per-instance queue depth without summing across instances, ObservableGauge may be a better fit. The aggregation question drives the choice.

## 17. Verifying That Instruments Reflect the Right Quantity

After implementation, verify the semantics of the measurement rather than just confirming the metric appeared:

1. Check that the name, description, and unit match the quantity.
2. Generate a known number of events and confirm Counter increases by the exact count.
3. Start/finish requests and verify UpDownCounter returns to its prior level across both success and error paths.
4. Record known durations and verify Histogram count, sum, and buckets.
5. Change the source value for Observable instruments and confirm the callback reads the new value in the next collection cycle.
6. Confirm ObservableCounter does not decrease outside source lifecycle rules; verify resets if the source can restart.
7. Verify ObservableGauge is not summed improperly when aggregating across multiple instances.
8. Check that attributes have bounded value sets and contain no per-request unique IDs.
9. Confirm no other instrumentation unexpectedly emits the same measurement.
10. Verify the backend supports the aggregation, temporality, and percentiles required by dashboards.

When a metric shows wrong values, trace backward from the backend through aggregation, exporter, instrument, and the measurement recording site. For example, a doubled Counter may stem from two instrumentation sources; an UpDownCounter staying positive may be missing a decrement in an exception branch; a Histogram off by orders of magnitude may have a unit mismatch; a stuck ObservableGauge may be reading an un-updated snapshot.

## 18. Common Selection Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using Counter for active counts | Value only grows and does not reflect current count | Use UpDownCounter or ObservableUpDownCounter |
| Using Gauge for cumulative event counts | Loses counting semantics and proper aggregation | Use Counter or ObservableCounter |
| Using Counter to record read cumulative values | Each collection re-adds the entire value, causing double counting | Use ObservableCounter |
| Using Gauge for per-request latency | No sample distribution | Use Histogram |
| Using ObservableGauge for totals summable across instances | Backend may apply LastValue instead of Sum | Consider ObservableUpDownCounter |
| Using ObservableCounter for sources that can decrease | Violates monotonic semantics | Use an appropriate non-monotonic instrument or remodel the source |
| Measuring duration with wall clock | Clock adjustments can corrupt duration | Use `System.nanoTime()` to compute elapsed time |
| Putting slow database/network calls in callbacks | Collection blocks and impacts the metrics pipeline | Read a snapshot/cache with predictable response time |
| Attaching request ID to metric attributes | Cardinality spikes | Use trace/log correlation or exemplars |
| Creating instruments inside every request | Wastes resources and complicates identity management | Create instruments once in a bean/factory |

## 19. Design Principles

Classify the quantity before choosing an API: monotonically increasing events use Counter; counts that rise and fall use UpDownCounter; multi-sample distributions use Histogram; cumulative counters managed by an external source use ObservableCounter; current total counts read via callback use ObservableUpDownCounter; non-additive current values use ObservableGauge. Choose synchronous instruments when the application knows when events occur and asynchronous instruments when state must be read from another source.

Next, define units, attributes, cardinality, and how the backend will aggregate the data. Create instruments once, keep callbacks lightweight and non-blocking, avoid overlapping with the Java Agent/Micrometer, and validate with predictable values. When instruments accurately reflect the quantity and observation mode, metrics in Java/Spring Boot applications provide comparable, aggregatable numbers for reliable performance diagnosis.
