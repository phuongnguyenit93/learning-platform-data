# Naming, Description, Unit, and Long vs. Double Value Types

When creating a metric with OpenTelemetry Java, you must clearly define what the metric measures, what name it uses, what unit it has, and whether the values are `long` integers or `double` floating-point numbers. These details form the metric's semantics. If two services use the same name while interpreting units or meaning differently, dashboards and queries can aggregate data incorrectly even though telemetry is delivered successfully.

The OpenTelemetry Metrics API lets you declare name, description, and unit on the instrument builder. The numeric type is selected based on the type of data being measured: `long` fits integer counts or discrete quantities; `double` fits ratios, fractional values, and measurements requiring decimal precision. The choice must reflect the nature of the data, not how it is displayed on a dashboard.

## 1. What Metadata Does a Metric Instrument Have?

An instrument is identified and described by several core pieces of information:

| Component | Purpose | Example |
| --- | --- | --- |
| Name | Stable name for the measured quantity | `orders.processed` |
| Description | Explains what the metric measures and how to interpret values | `Number of orders processed` |
| Unit | Unit of the value | `{order}` |
| Numeric type | Numeric type of the measurement | `long` or `double` |
| Instrument kind | How values are recorded and aggregated | Counter, UpDownCounter, Histogram, Observable Gauge |
| Attributes | Dimensions for grouping measurements | `order.channel=mobile` |

Name, description, and unit are metadata describing the instrument's meaning. Attributes are supplied when recording a measurement or inside an observable instrument's callback. Resource attributes describe the service emitting telemetry; they do not replace metric attributes.

For example, `orders.processed` can be a Counter counting processed orders. `orders.processing.duration` can be a Histogram measuring processing time in seconds. Both can share the same Meter while representing two distinct quantities.

## 2. Choosing Stable and Semantic Metric Names

A metric name should describe the quantity being measured, not how the code is implemented or the instrument type. Pick names that are stable, clear, and consistent across services.

Examples:

| Recommended | Avoid | Reason |
| --- | --- | --- |
| `orders.processed` | `orders.counter` | Name describes the counted event |
| `orders.processing.duration` | `orders.duration.seconds` | Unit should be declared separately |
| `http.server.request.duration` | `request_timer_histogram` | Name describes the quantity, not coupled to implementation class |
| `queue.depth` | `queue.current_size_gauge` | No need to embed instrument kind in the name |

Naming principles:

- Use short, stable names that accurately describe the quantity.
- Follow a consistent convention, typically lowercase with dot-separated hierarchical segments.
- Prefer semantic conventions when a corresponding metric already exists.
- Do not include request ID, user ID, order ID, or dynamic values in metric names.
- Do not include the unit in the name if the unit is already declared with `setUnit()`.
- Do not rename a metric merely because a dashboard wants a different label; handle display formatting in the backend or dashboard.

A metric name is part of the observability contract. When renaming or altering semantics, treat it as a schema change that can impact dashboards, alerts, queries, and historical data.

### 2.1 Do Not Confuse Metric Name with Instrumentation Scope

A Meter is created from a MeterProvider with a name and optional instrumentation version:

```java
Meter meter = openTelemetry.getMeter(
    "com.example.orders",
    "1.0.0"
);
```

The name `com.example.orders` is the instrumentation scope, identifying the library or component emitting the metric. A metric name like `orders.processed` describes the quantity being measured. These two pieces of information play different roles and should not be merged into one string.

## 3. Writing Useful Descriptions

A description should answer what the metric measures, which units or boundaries matter, and how to interpret the value. Description does not replace metric name, but it helps dashboard readers and instrumentation maintainers understand the data without opening source code.

Examples:

| Metric | Suggested Description |
| --- | --- |
| `orders.processed` | `Number of orders successfully processed` |
| `orders.processing.duration` | `Time spent processing an order` |
| `queue.depth` | `Number of messages currently waiting in the queue` |
| `payment.authorization.failures` | `Number of payment authorization attempts that failed` |

Avoid generic descriptions like `Order metric`, `Value`, or `Application statistics`. If a metric counts attempts rather than successful transactions, the description must state that explicitly to prevent misinterpretation.

Descriptions should remain stable and concise. Do not put environment names, deployment versions, or runtime values into descriptions; those belong in Resource or attributes.

## 4. Choosing Units Based on the Real Quantity

Unit describes the measurement unit of recorded values. OpenTelemetry recommends consistent unit representation following UCUM where applicable.

Common units:

| Quantity | Common Unit | Example |
| --- | --- | --- |
| Duration | `s` | Duration measured in seconds |
| Bytes | `By` | Memory or payload size |
| Request count | `{request}` | Number of requests counted |
| Message count | `{message}` | Queue depth |
| Order count | `{order}` | Number of orders |
| Dimensionless ratio | `1` | Error ratio from 0 to 1 |
| Percentage | Usually stored as ratio with unit `1` | `0.05` represents 5% |

For counted items, units can use braced annotations such as `{request}` or `{order}`. For duration, use `s` and record values in seconds. Do not record milliseconds while declaring unit `s`.

Example:

```java
DoubleHistogram duration = meter.histogramBuilder(
        "orders.processing.duration")
    .setDescription("Time spent processing an order")
    .setUnit("s")
    .build();

duration.record(0.245);
```

The value `0.245` is interpreted as 0.245 seconds. If the application measures in nanoseconds or milliseconds, convert before recording.

### 4.1 Do Not Embed Units in Names

Prefer:

```java
meter.histogramBuilder("http.server.request.duration")
    .setUnit("s");
```

There is no need to create names like `http.server.request.duration_ms` when the same metric can declare unit `s`. Separating name and unit helps the backend understand the quantity and prevents duplicate name variants that differ only by unit.

When switching from one unit to another, you must change the value conversion as well and review compatibility with historical data. Never just edit `setUnit()` while leaving old values unchanged.

## 5. Choosing `long` vs. `double`

The OpenTelemetry Java Metrics API supports integer and floating-point instruments for appropriate instrument types.

| Type | Use When | Examples |
| --- | --- | --- |
| `long` | Integer counts, discrete quantities, or large integers | Request count, messages in queue, bytes |
| `double` | Fractional values, ratios, durations, or measurements needing decimals | Duration in seconds, CPU ratio, error ratio |

### 5.1 When to Use `long`

Use `long` when the quantity is inherently an integer and needs no fractional part:

- Number of processed requests.
- Number of completed orders.
- Number of waiting messages.
- Number of bytes read or written.
- Number of active connections.

Java `long` is a 64-bit signed integer. It accommodates counters whose values exceed the safe range of `int`.

Do not convert integer counts to `double` just because a backend renders floating-point numbers. Keeping `long` represents discrete counts accurately within the type's range.

### 5.2 When to Use `double`

Use `double` when measurements can have fractional parts:

- Processing time in seconds.
- CPU utilization or error ratios.
- Cache hit ratio.
- Averages or physical measurements with decimal parts.
- Sizes or rates when semantics permit fractional values.

`double` uses binary floating-point representation, so not every decimal number is represented with exact precision. For very large integer counts, `double` also has precision limits. Choose the type based on the quantity's semantics rather than treating `double` as a catch-all type for every metric.

### 5.3 Do Not Mix Types for the Same Metric

If multiple services emit the same metric name, they must agree on type, unit, meaning, and aggregation. Do not let one service emit `orders.processed` as `long` while another emits it as `double` representing a ratio or a different unit.

When a different quantity is needed, use a separate metric name. For example:

- `orders.processed`: order count, unit `{order}`, type `long`.
- `orders.processing.duration`: processing duration, unit `s`, type `double`.
- `orders.success.ratio`: success ratio, unit `1`, type `double`.

### 5.4 Selecting the Type Directly on the Builder

For synchronous instruments, the Java API provides builders to select numeric types. Counter and UpDownCounter default to `long`; you can pick `double` using `ofDoubles()`. Histogram defaults to `double`; you can pick `long` using `ofLongs()`.

```java
LongCounter requestCount = meter
    .counterBuilder("http.server.requests")
    .setUnit("{request}")
    .build();

DoubleCounter responseRatio = meter
    .counterBuilder("responses.weighted")
    .ofDoubles()
    .setUnit("1")
    .build();

LongHistogram payloadBytes = meter
    .histogramBuilder("http.request.body.size")
    .ofLongs()
    .setUnit("By")
    .build();

DoubleHistogram requestDuration = meter
    .histogramBuilder("http.server.request.duration")
    .setUnit("s")
    .build();
```

For Observable instruments, select the type on the corresponding builder, such as `gaugeBuilder(...).ofLongs()` for integer counts. Check the API signatures of the OpenTelemetry Java version in use when upgrading dependencies, as builders and overloads may vary across versions.

## 6. Choosing Instrument Kind Alongside Numeric Type

The `long` or `double` type does not determine how a metric is aggregated. You must also pick the right instrument kind.

| Instrument | Behavior | Suitable Examples |
| --- | --- | --- |
| Counter | Strictly increasing cumulative value | Total requests or orders |
| UpDownCounter | Cumulative value that can increase and decrease | Active tasks |
| Histogram | Records value distributions | Processing duration or payload size |
| Observable Counter | Reads cumulative value via callback | Total events managed by an external system |
| Observable UpDownCounter | Reads cumulative value that can increase/decrease | Total resources currently in use |
| Observable Gauge | Observes value at callback time | Queue depth or busy workers |

Counter is unsuitable for current values that can drop. If you need a current count, use UpDownCounter or Observable Gauge depending on collection mechanics. Histogram fits when distribution analysis is needed rather than just a single latest value.

## 7. Example: `LongCounter` for Order Counts

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private final LongCounter processedOrders;

    public OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.orders",
            "1.0.0"
        );

        this.processedOrders = meter
            .counterBuilder("orders.processed")
            .setDescription("Number of orders successfully processed")
            .setUnit("{order}")
            .build();
    }

    public void recordProcessed(String channel) {
        processedOrders.add(
            1,
            Attributes.of(
                AttributeKey.stringKey("order.channel"),
                channel
            )
        );
    }
}
```

This Counter counts each successfully processed order. If you want to count processing attempts including failures, create another metric whose name and description accurately reflect that semantics.

The `order.channel` attribute should have a bounded value set such as `web`, `mobile`, or `partner`. Do not add `order.id` to the metric because every order can create a separate time series.

## 8. Example: `DoubleHistogram` for Processing Duration

Histogram records many measurements so the backend can compute distributions, buckets, or percentiles per aggregation configuration.

```java
import io.opentelemetry.api.metrics.DoubleHistogram;

private final DoubleHistogram processingDuration;

public OrderMetrics(OpenTelemetry openTelemetry) {
    Meter meter = openTelemetry.getMeter("com.example.orders", "1.0.0");

    this.processingDuration = meter
        .histogramBuilder("orders.processing.duration")
        .setDescription("Time spent processing an order")
        .setUnit("s")
        .build();
}

public void recordDuration(long startedAtNanos, String result) {
    double seconds =
        (System.nanoTime() - startedAtNanos) / 1_000_000_000.0;

    processingDuration.record(
        seconds,
        Attributes.of(
            AttributeKey.stringKey("order.result"),
            result
        )
    );
}
```

Use `System.nanoTime()` to measure intervals within the same process, as it suits elapsed time better than a wall clock. Convert nanoseconds to seconds before recording because the declared unit is `s`.

Do not record a precomputed average into a Histogram if the goal is observing per-operation distributions. Record each execution and let aggregation compute the distribution. If percentiles are needed, the backend and aggregation pipeline must support the corresponding calculation.

## 9. Example: `UpDownCounter` for Active Requests

UpDownCounter allows adding positive numbers when starting and negative numbers when finishing an operation:

```java
LongUpDownCounter activeRequests = meter
    .upDownCounterBuilder("http.server.active_requests")
    .setDescription("Number of HTTP requests currently being processed")
    .setUnit("{request}")
    .build();

public void processRequest() {
    activeRequests.add(1);

    try {
        handleRequest();
    } finally {
        activeRequests.add(-1);
    }
}
```

Ensure every execution path records the decrement, even when exceptions or early returns occur. For a current value read from an existing state source, Observable Gauge may be more appropriate.

## 10. Observable Gauge for Current Values

Observable instruments read values at the time the SDK collects metrics via a callback. This fits observing current state without having the application add/subtract on every state change.

```java
meter.gaugeBuilder("queue.depth")
    .ofLongs()
    .setDescription("Number of messages currently waiting in the queue")
    .setUnit("{message}")
    .buildWithCallback(measurement -> {
        measurement.record(queue.size());
    });
```

The callback is invoked when the metric reader collects data. Therefore:

- The callback should be fast and not block for long.
- Only read current state; avoid network queries or heavy work.
- Do not create new instruments on every callback invocation.
- Do not record a cumulative value like Counter if the true semantics is a current value.
- Manage observable instrument lifecycles alongside the owning component.

If you need to record counts at the exact moment of change, UpDownCounter may be better. If sampling state from an external source periodically, Observable Gauge is usually easier to express.

## 11. Units and Types Must Align with Semantic Conventions

Semantic conventions standardize metric names, attributes, units, and measurement meanings. When a standard metric exists, use its exact name and unit rather than inventing custom variants.

For instance, HTTP server request duration in current semantic conventions uses `http.server.request.duration` with unit seconds. When integrating HTTP instrumentation, avoid emitting an extra custom metric under a different name measuring the exact same quantity without a clear reason.

When defining custom business metrics:

- Pick clear namespaces like `orders.*`, `payments.*`, or `inventory.*`.
- Use units matching the recorded values.
- Keep data types consistent across application versions.
- Use attributes with controlled types and value domains.
- Write descriptions that distinguish attempts, successes, and current states.

## 12. Attributes and Cardinality

Metric attributes create grouping dimensions for data. Every attribute combination can create a separate time series in the backend, so cardinality must be controlled.

Use attributes with bounded value sets:

- `order.channel=web|mobile|partner`
- `order.result=success|rejected|failed`
- `payment.method=card|bank_transfer`

Avoid values that are nearly unique per measurement:

- `order.id`
- `user.id`
- `request.id`
- Full URLs containing identifiers.
- Exception messages or dynamic queries.

Do not copy every span attribute onto metrics. Metrics are for aggregating and tracking trends; traces and logs fit investigating individual requests.

## 13. What Problems Do Inconsistent Metric Names, Units, or Types Cause?

If multiple components emit the same metric name with different units, types, or semantics, backends may report conflicts, split streams, or misinterpret data depending on the exporter and storage engine.

Incorrect example:

| Service | Name | Unit | Type | Meaning |
| --- | --- | --- | --- | --- |
| `order-service` | `orders.processed` | `{order}` | long | Successful orders |
| `payment-service` | `orders.processed` | `s` | double | Payment processing duration |

Two services are using the same name for two different quantities. The fix is to use distinct metric names, such as `orders.processed` and `payments.authorization.duration`.

When changing the type or unit of an existing metric, treat it as a data contract change. Check dashboards, alerts, queries, and compatibility before rolling out.

## 14. Verifying Metrics After Instrumentation

After creating instruments and recording data:

1. Verify name, description, and unit match the semantics.
2. Verify `long`/`double` type corresponds to the recorded values.
3. Check that instrument kind fits cumulative data, current state, or distribution.
4. Confirm attributes have stable types and bounded cardinality.
5. Inspect Resource to see which service, version, and instance emitted the metric.
6. Confirm MetricReader and exporter are configured.
7. Verify the Collector receives the metric and the backend displays the right unit.
8. Compare figures against business sources or independent counters to catch double-counting or gaps.
9. Verify dashboards and alerts use the right name, unit, and aggregation.

If metrics do not appear, check the SDK and MetricReader before modifying instrument code. If metrics appear with wrong values, check unit conversion and how the instrument is recorded.

## 15. Common Mistakes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Duration is 1,000x larger than expected | Recorded milliseconds while declaring unit seconds | Convert values before recording |
| Same metric name has multiple streams | Components use different units or types | Standardize descriptors and semantic conventions |
| Counter decreases | Used Counter for values that can rise and fall | Use UpDownCounter or Observable Gauge |
| No latency distribution visible | Used Counter/Gauge instead of Histogram | Record individual durations into Histogram |
| Metric has too many series | Attributes contain unique IDs | Remove dynamic IDs from metric dimensions |
| Gauge does not update | Callback not invoked by reader or reading wrong source | Inspect MetricReader and callback lifecycle |
| `long` value loses fractional part | Used `long` instrument for fractional quantity | Choose `double` instrument |
| `double` value lacks exact precision | Used floating point for calculations needing exact decimals | Pick suitable type/quantity and do not expect exact decimal math |
| Metric duplicates automatic instrumentation | Manually created metric measuring an already-covered quantity | Use standard metric or add a business metric with distinct meaning |

## 16. Metric Definition Checklist

- [ ] Metric name describes the quantity, is stable, and contains no dynamic values.
- [ ] Description clearly states what the metric counts or measures.
- [ ] Unit matches the values actually recorded.
- [ ] `long` is chosen for integer counts and `double` for fractional values where appropriate.
- [ ] Instrument kind accurately reflects Counter, UpDownCounter, Histogram, or Observable.
- [ ] No mixing of units, types, or semantics under the same metric name.
- [ ] Semantic conventions used when a matching standard metric exists.
- [ ] Attributes have stable types and controlled cardinality.
- [ ] No sensitive data included in metric attributes.
- [ ] Confirmed Meter, MetricReader, and exporter are working.
- [ ] Verified values at Collector/backend after deployment.

Name, description, unit, and numeric type form the semantic contract of a metric. Defining them consistently lets Java/Spring Boot applications emit understandable metrics comparable across services. Choosing `long` for integer counts, `double` for fractional measurements, picking the right instrument kind, and controlling attributes ensure metrics reflect system behavior accurately without conflicts or unnecessary cardinality.
