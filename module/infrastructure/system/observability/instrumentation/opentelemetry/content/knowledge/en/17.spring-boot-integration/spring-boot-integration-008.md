# Business Measurements with a Properly Lifecycle-Managed Meter

The OpenTelemetry Metrics API enables applications to record measurements reflecting business activity, such as orders created, successful payments, inventory reservations, or workflow completion durations. To keep these measurements consistent and avoid unnecessary overhead, the application must properly manage the lifecycle of `Meter` and the instruments created from it.

In Java/Spring Boot, `Meter` represents an instrumentation scope used to construct metric instruments. `Counter`, `UpDownCounter`, `Histogram`, and other instruments should be created once during bean or instrumentation component initialization and reused during business execution. Do not create a new `Meter` or instrument per request. `Meter` and synchronous instruments do not require individual closing; the SDK/provider lifecycle is owned by the application or starter/agent.

## Meter Represents an Instrumentation Scope

A `Meter` is obtained from `OpenTelemetry` with the name and optional version of the component generating metrics. The scope name is typically the package, library, or module responsible for emitting the measurements. It tells readers which instrumentation produced the metric.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.Meter;

Meter meter = openTelemetry.getMeter(
        "com.example.orders.metrics",
        "1.0.0");
```

In this example, `com.example.orders.metrics` is the instrumentation scope name; `1.0.0` is the instrumentation module version. This is not `service.name`. `service.name` belongs to `Resource` and identifies the running service, such as `order-service`; the `Meter` scope identifies the metric-emitting component within that service.

An application may have multiple `Meter` instances for different instrumentation scopes, but you should not create a `Meter` per request or per business entity. Choose stable scopes for modules or libraries and reuse the `Meter` across the application's lifetime.

## Distinguishing Meter, MeterProvider, and Instruments

| Component | Responsibility | Lifecycle |
| --- | --- | --- |
| `OpenTelemetry` | API entry point for traces, metrics, logs, and propagators. | Typically lives for the lifetime of the process. |
| `MeterProvider` | Provides `Meter` instances and connects the SDK to Resource, views, readers, and aggregations. | Initialized once and shut down when the application stops if the application owns the SDK. |
| `Meter` | Creates instruments within an instrumentation scope. | Reused; does not need individual closing. |
| Synchronous instrument | Records measurements when business code calls `add()` or `record()`. | Created once and reused; does not need individual closing. |
| Observable instrument | Registers a callback for the SDK to read values during collection. | Registration must be retained and closed when no longer used. |

In architectures where the Spring Boot starter or Java Agent manages the provider, the application should use the `OpenTelemetry` provided by the integration and avoid creating an independent `SdkMeterProvider`. If managing the SDK itself, the application is responsible for initializing the provider, configuring readers/exporters, and closing the provider on time.

## Choosing Instruments by Business Semantics

Each instrument has specific semantics. Pick an instrument based on the operational question to answer:

| Instrument | Use when | Business example |
| --- | --- | --- |
| `Counter` / `LongCounter` | Counting cumulative events that only increase. | Number of orders created, number of accepted payments. |
| `UpDownCounter` / `LongUpDownCounter` | Tracking a sum that can increase or decrease via deltas. | Number of orders in progress, number of active tasks. |
| `Histogram` / `DoubleHistogram` | Recording a distribution of values or durations. | Order processing duration, cart value. |
| `Gauge` / `ObservableGauge` | Reading a current value at collection time. | Queue depth or current connection count managed elsewhere. |

For instance, `orders.created` is a counter because each created order increases the total by one. `orders.active` can be an `UpDownCounter` if the application increments when processing starts and decrements when it finishes. `order.processing.duration` is a histogram because the team needs duration distributions rather than just an average. `queue.depth` is typically an observable gauge when a callback reads current state from a queue.

Do not use a `Counter` to record values that can decrease. Do not use a `Gauge` in place of a histogram when distribution analysis is needed. Do not use metrics to store individual order or request identifiers; traces and logs are better suited for investigating specific instances.

## Creating Instruments Once and Reusing Them

Create `Meter` and instruments in the constructor or bean initialization step. Example of a metrics component for an order workflow:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.LongUpDownCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("order.channel");
    private static final AttributeKey<String> RESULT =
            AttributeKey.stringKey("order.result");

    private final LongCounter ordersCreated;
    private final LongUpDownCounter ordersActive;
    private final DoubleHistogram processingDuration;

    public OrderMetrics(Meter meter) {
        this.ordersCreated = meter.counterBuilder("orders.created")
                .setDescription("Number of successfully created orders")
                .setUnit("{order}")
                .build();

        this.ordersActive = meter.upDownCounterBuilder("orders.active")
                .setDescription("Number of order processing operations in progress")
                .setUnit("{order}")
                .build();

        this.processingDuration = meter.histogramBuilder("order.processing.duration")
                .setDescription("Time spent processing an order")
                .setUnit("s")
                .build();
    }

    public void orderCreated(String channel) {
        ordersCreated.add(1, Attributes.of(
                CHANNEL, normalizeChannel(channel),
                RESULT, "created"));
    }

    public void processingStarted() {
        ordersActive.add(1);
    }

    public void processingFinished() {
        ordersActive.add(-1);
    }

    public void recordDuration(double seconds, String channel) {
        processingDuration.record(seconds, Attributes.of(
                CHANNEL, normalizeChannel(channel)));
    }

    private String normalizeChannel(String channel) {
        if ("web".equals(channel) || "mobile".equals(channel)
                || "store".equals(channel)) {
            return channel;
        }
        return "other";
    }
}
```

The instruments are built once in the constructor and held in fields. Each business method simply updates the corresponding instrument. `normalizeChannel()` maps values to a finite set to prevent creating unbounded metric series from arbitrary inputs.

In the example, the counter increments only when an order has been created successfully. If counting attempts and failures as well, define a separate metric or a bounded result attribute, with clear names and descriptions so readers do not confuse request attempts with orders created.

## Registering Meter via Spring Dependency Injection

You can create a `Meter` for a business module and inject it into a metrics bean:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.Meter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMetricsConfiguration {

    @Bean
    Meter orderMeter(OpenTelemetry openTelemetry) {
        return openTelemetry.getMeter("com.example.orders.metrics", "1.0.0");
    }

    @Bean
    OrderMetrics orderMetrics(Meter orderMeter) {
        return new OrderMetrics(orderMeter);
    }
}
```

This example assumes the OpenTelemetry integration in use provides an injectable `OpenTelemetry` bean. How the bean is supplied can vary by starter and version. If the Java Agent manages the SDK, use the API/global instance per the agent's guidance; do not initialize a second provider just to obtain a `Meter`. In large applications with multiple `Meter`s, use explicit qualifiers or bean names to avoid injecting the wrong scope.

Another approach is injecting `OpenTelemetry` directly into `OrderMetrics` and calling `getMeter()` once in the constructor. Either way, the principle remains: create `Meter` and instruments once during initialization and reuse them throughout the bean's lifetime.

## Connecting MeterProvider to Readers and an OTLP Exporter

`Meter` only creates instruments and records measurements; it does not send data over the network itself. The SDK needs a `MetricReader` and exporter to collect and export metrics. For example, when managing the SDK manually, you can use `PeriodicMetricReader` with an OTLP/gRPC exporter:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsSdkConfiguration {

    @Bean(destroyMethod = "close")
    SdkMeterProvider sdkMeterProvider() {
        var exporter = OtlpGrpcMetricExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .setTimeout(Duration.ofSeconds(10))
                .build();

        var reader = PeriodicMetricReader.builder(exporter)
                .setInterval(Duration.ofSeconds(30))
                .build();

        return SdkMeterProvider.builder()
                .registerMetricReader(reader)
                .build();
    }
}
```

This snippet is only for cases where the application owns the SDK itself. If the starter or Java Agent already creates the provider, do not declare a parallel provider/exporter; use the exporter configuration and extension points of the active integration. The hostname `otel-collector` must resolve from the application's network; when running on a host outside a Docker network, the endpoint may be `localhost` with the published port.

The Collector must have an OTLP receiver and a `metrics` pipeline to receive data. After starting the application, trigger a business operation that calls `ordersCreated.add(1)` and verify the metric in the Collector/backend. Seeing `Meter` and instruments created in the JVM does not prove the reader is exporting successfully.

## Updating Measurements at the Right Business Moment

Business metrics are only useful when measurements are recorded at the exact moment and with the right semantics:

```java
public Order createOrder(CreateOrderCommand command) {
    long startedAt = System.nanoTime();
    orderMetrics.processingStarted();

    try {
        Order order = repository.save(create(command));
        orderMetrics.orderCreated(command.channel());
        return order;
    } finally {
        orderMetrics.processingFinished();
        double seconds = (System.nanoTime() - startedAt) / 1_000_000_000.0;
        orderMetrics.recordDuration(seconds, command.channel());
    }
}
```

This example illustrates when to update the counter, `UpDownCounter`, and histogram. In real applications, decide whether duration includes failed executions; if outcomes need separate analysis, add an `order.result` attribute with a bounded set of values such as `success`, `validation_error`, and `dependency_error`. Do not record exception messages or order IDs in metric attributes.

Ensure increments and decrements on `UpDownCounter` reside in matching completion paths. If work is handed off asynchronously, decrement only when the work actually finishes, not immediately when the request submits the task. If the process crashes mid-flight, an in-memory `UpDownCounter` may reset on restart; do not interpret it as persistent state.

## Managing Attributes and Cardinality

Each distinct attribute set can create a separate data point/series in the metric stream. Therefore, attributes should have a finite domain serving specific operational questions.

Prefer dimensions such as:

- `order.channel`: `web`, `mobile`, `store`, `other`.
- `order.result`: `success`, `validation_error`, `dependency_error`.
- `payment.method`: a normalized set of payment methods.
- `region`: region code from a configured list.

Avoid using `order.id`, `user.id`, `request.id`, `trace_id`, email, raw URL paths, or exception messages as metric attributes. These values can have thousands or millions of variants, rapidly inflating cardinality and risking sensitive data exposure. Use traces and logs to track down a specific order or request.

Resource attributes identify the service/instance, such as `service.name=order-service`; instrumentation scope identifies the metric-producing module; data point attributes describe business dimensions of the measurement. Do not repeat `service.name` on every metric measurement when Resource already provides it.

## Distinguishing Synchronous Instruments and Observable Instruments

Synchronous instruments are updated by the application at the instant a business event occurs. For instance, `orders.created.add(1)` is called right after the order is saved successfully.

Observable instruments register a callback so the SDK reads current state when the reader collects metrics. For example, `queue.depth` can read pending message count from a queue service. Callback registrations can be closed when a bean is no longer in use, whereas `Meter` and synchronous instruments have no separate close lifecycle.

Do not perform business actions or slow dependency calls inside an observable callback. Callbacks should read a safe, fast snapshot without side effects. If the data source requires external queries, update a snapshot via a separate mechanism and have the callback read that snapshot.

## Meter and SDK Lifecycle in Spring Boot

When the starter or Java Agent manages the SDK, the application should not close `Meter`, synchronous instruments, or the global provider owned by the integration. Business beans simply retain references to `Meter`/instruments and stop using them when the bean is destroyed.

If managing the SDK manually, the provider is typically initialized once and closed when the Spring application context stops:

```java
@Bean(destroyMethod = "close")
SdkMeterProvider sdkMeterProvider(MetricReader metricReader) {
    return SdkMeterProvider.builder()
            .registerMetricReader(metricReader)
            .build();
}
```

In a complete configuration, the provider also requires appropriate Resource, views, readers, and exporters. A `Meter` obtained from `OpenTelemetry` uses that provider. On shutdown, the provider flushes/closes readers according to the SDK lifecycle. Do not shut down the provider on each request or inside `OrderMetrics.close()` when the business bean does not own the provider.

Observable instruments are an important exception: if a bean registers a callback, it should hold the handle and close the registration when no longer needed. This prevents the callback from reading a stopped dependency. Synchronous instruments have no equivalent callback registration.

## Testing Reuse of Meter and Instruments

A test can use `SdkMeterProvider` with a test reader to verify measurements are recorded properly:

1. Initialize a provider and `Meter` for the module's instrumentation scope.
2. Construct `OrderMetrics` once.
3. Invoke business methods with representative attribute sets.
4. Collect metrics and verify instrument name, unit, description, values, and attributes.
5. Execute multiple sequential calls to confirm instruments are reused rather than re-registered per request.
6. Check data point count when attributes take multiple values and confirm cardinality is controlled.
7. Shut down the provider once at the end of the test; do not close `Meter` separately.

In Spring integration tests, initialize the `ApplicationContext`, invoke the service via an injected bean, and verify the reader receives measurements. After the context closes, confirm the application-owned provider shut down. When using the starter or agent, test following that integration's lifecycle and avoid closing the global SDK from a test bean.

## Common Mistakes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Number of instruments grows with request count | Creating `Meter`/instruments inside business methods. | Move creation to the constructor or bean lifecycle. |
| Metrics lack expected Resource | Provider created separately with a different Resource or starter does not own that provider. | Use the integrated provider and verify unified Resource. |
| Counter decreases or resets unexpectedly | Wrong instrument chosen or provider recreated repeatedly. | Use `Counter` for monotonic totals; manage the provider once. |
| `UpDownCounter` drifts from expected values | Missing decrement on error/cancel branches or decrementing too early on async work. | Place updates on all actual completion paths. |
| Cardinality explodes | Attributes contain IDs or free-form strings. | Normalize values and drop unnecessary dimensions. |
| Metrics do not export | Reader/exporter not registered or provider shut down early. | Inspect SDK lifecycle and OTLP pipeline. |
| Callback still runs after bean stops | Observable registration was not closed. | Close observable instruments before dependencies used by callbacks stop. |

## Implementation Principles

- Create one `Meter` per stable instrumentation scope.
- Create `Counter`, `UpDownCounter`, `Histogram`, or `Gauge` once during bean initialization.
- Reuse instruments in business code; never create instruments per request or per entity.
- Provide clear names, descriptions, and units aligned with system metric conventions.
- Record measurements at the right business moment and pick instruments with matching semantics.
- Use attributes with finite domains; never put per-request/entity identifiers into metrics.
- Use Resource to identify the service and instrumentation scope to identify the metric-emitting module.
- Let the starter/agent manage the SDK if that mechanism was chosen; if self-managed, shut down the provider with the proper lifecycle.
- Close observable callback registrations individually; do not try to close `Meter` or synchronous instruments.
- Test metric values, attributes, cardinality, and lifecycle in a test environment.

Managing `Meter` with the right lifecycle ensures business metrics reflect application activity without creating duplicate instruments or consuming resources per request. In Java/Spring Boot, obtain `Meter` from the configured `OpenTelemetry` instance, construct instruments during bean initialization, and reuse them across business logic. Keep Resource and instrumentation scopes clear, pick semantically accurate instruments, bound attributes, and let the rightful owner shut down the provider. Then business measurements can be reliably aggregated alongside traces and logs to explain performance and processing outcomes.
