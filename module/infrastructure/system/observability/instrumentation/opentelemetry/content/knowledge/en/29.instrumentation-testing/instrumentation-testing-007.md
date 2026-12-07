# Controlled Measurement Collection to Test Instruments and Views

When writing instrumentation for a Java/Spring Boot application, you need to verify that each instrument records the right data type, unit, and attributes. At the same time, you must confirm the OpenTelemetry SDK applies Views as expected: selecting the right instrument, changing aggregation, and limiting attribute keys or cardinality when needed. If you only inspect backend dashboards, a bug in the SDK, exporter, Collector, or backend can make the root cause hard to isolate.

A controlled testing approach is to create an isolated `SdkMeterProvider` for tests, register an `InMemoryMetricReader`, record measurements with known values, and explicitly call `collectAllMetrics()`. Tests read `MetricData` directly in memory and compare results against expectations. This avoids needing an OTLP endpoint or external backend, separating instrument/View bugs from telemetry transport bugs.

## 1. Layers to test

A metric flows through several layers:

1. **Instrumentation API:** code calls Counter, Histogram, Gauge, or another instrument with values and attributes.
2. **SDK aggregation:** SDK aggregates measurements by instrument kind and attribute set.
3. **View:** selector matches instruments; View modifies the metric stream, aggregation, name, description, attribute keys, or cardinality limit.
4. **MetricReader:** collects metric data points according to configured temporality and aggregation.
5. **Exporter:** sends `MetricData` outward, e.g., over OTLP.
6. **Collector/backend:** receives, processes, transforms, stores, and queries metrics.

```mermaid
flowchart LR
    A[Instrument API calls] --> B[SDK aggregation]
    B --> C[InstrumentSelector + View]
    C --> D[MetricReader]
    D --> E[MetricData]
    E --> F[Exporter]
    F --> G[Collector]
    G --> H[Metrics backend]
    E --> T[Test assertions]
```

`InMemoryMetricReader` inspects output on the SDK side, before the network exporter, Collector, and backend. If this test passes while dashboards lack metrics, investigate downstream layers. If this test fails, focus on the instrument, selector, View, or aggregation first.

## 2. Which instruments need testing?

The OpenTelemetry Metrics API provides synchronous and asynchronous instruments. Each type has its own semantics, so pick matching measurements.

| Instrument | How it records | Use cases | What to verify |
|---|---|---|---|
| Counter | `add()` non-negative values | Request counts, retry counts, event counts | Sum increments properly; no negative values recorded |
| UpDownCounter | `add()` positive or negative values | Active requests, items in queue | Increments/decrements accurately and can return to 0 |
| Histogram | `record()` individual observations | Request duration, payload size | Count, sum, boundaries, and bucket counts |
| Gauge | Records instantaneous value via callback | Current connections, queue depth | Callback fires at collection and value reflects current state |
| ObservableCounter | Callback supplies cumulative total | Total events managed by external component | Callback fires and value does not decrease |
| ObservableUpDownCounter | Callback supplies current value that can rise/fall | Active workers or tasks | Callback value accurate at collection time |

Do not test every instrument with identical expectations. Counters measure cumulative totals, Histograms measure distributions, and Observable Gauges reflect state at the moment the reader collects.

## 3. Why use controlled measurements?

A good test supplies deterministic inputs with known expected outputs. For example:

- Call Counter with `1`, then `2`; total must equal `3`.
- Record Histogram with `0.08` and `0.22` seconds; count must equal `2`, sum must be close to `0.30` seconds.
- Record two requests with different `request.id` values but the same route; a View keeping only `http.route` must merge both observations into one data point.
- Update an `AtomicLong` before collection; Observable Gauge must reflect the new value.

These tests avoid depending on wall-clock timing, network traffic, backends, batch schedules, or random data. Add integration tests only when verifying components outside the SDK.

## 4. Adding testing dependencies

`InMemoryMetricReader`, `OpenTelemetryExtension`, and assertion helpers are provided in `opentelemetry-sdk-testing`. Manage versions with the OpenTelemetry BOM so API, SDK, and testing artifacts use the same release.

Gradle Kotlin DSL example:

```kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:$otelVersion"))
    implementation("io.opentelemetry:opentelemetry-api")
    implementation("io.opentelemetry:opentelemetry-sdk")

    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.assertj:assertj-core")
}
```

`$otelVersion` is the version managed in the project's build. Do not mix `opentelemetry-sdk-testing` from one release with an SDK/API from another release. If a Spring Boot starter or Java Agent owns the SDK at runtime, do not introduce a second production SDK just for tests; tests can instantiate an isolated SDK scoped to the test.

## 5. Creating the SDK and InMemoryMetricReader

`InMemoryMetricReader` reads `MetricData` from the SDK when the test calls `collectAllMetrics()`. It does not transmit data over the network.

```java
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.testing.exporter.InMemoryMetricReader;

InMemoryMetricReader reader = InMemoryMetricReader.create();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

Meter meter = meterProvider.get("order-service.metrics-test");
```

After recording measurements:

```java
Collection<MetricData> metrics = reader.collectAllMetrics();
```

The reader collects metric data points when invoked. For asynchronous instruments, callbacks also fire during collection. Close `SdkMeterProvider` at the end of the test to release the reader and SDK resources.

## 6. Testing a Counter

Example of a Counter counting requests by outcome:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.sdk.metrics.data.MetricData;
import io.opentelemetry.sdk.testing.exporter.InMemoryMetricReader;
import java.util.Collection;

InMemoryMetricReader reader = InMemoryMetricReader.create();
SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

try {
    LongCounter requests = provider.get("checkout")
        .counterBuilder("app.checkout.requests")
        .setUnit("{request}")
        .build();

    AttributeKey<String> outcomeKey = AttributeKey.stringKey("outcome");
    Attributes success = Attributes.of(outcomeKey, "success");
    Attributes failure = Attributes.of(outcomeKey, "failure");

    requests.add(1, success);
    requests.add(2, success);
    requests.add(1, failure);

    Collection<MetricData> metrics = reader.collectAllMetrics();
    MetricData data = metrics.stream()
        .filter(metric -> metric.getName().equals("app.checkout.requests"))
        .findFirst()
        .orElseThrow();

    long total = data.getLongSumData().getPoints().stream()
        .mapToLong(point -> point.getValue())
        .sum();

    assertEquals(4L, total);
    assertEquals(2, data.getLongSumData().getPoints().size());
} finally {
    provider.close();
}
```

The test verifies both the total Counter sum and the count of distinct attribute sets: `success` totals `3`, `failure` totals `1`. If you only checked total `4`, the test could miss misapplied attributes or accidentally merged outcome groups.

## 7. Testing Histograms and bucket aggregation

Histograms are commonly used to measure duration or size. A View can override explicit bucket boundaries relative to default aggregation.

Example View targeting a specific Histogram:

```java
import io.opentelemetry.sdk.metrics.Aggregation;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import java.util.List;

InMemoryMetricReader reader = InMemoryMetricReader.create();

SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .registerView(
        InstrumentSelector.builder()
            .setName("app.http.server.duration")
            .setType(InstrumentType.HISTOGRAM)
            .build(),
        View.builder()
            .setAggregation(Aggregation.explicitBucketHistogram(
                List.of(0.1, 0.3, 0.5)))
            .build())
    .build();
```

Record two controlled observations:

```java
DoubleHistogram duration = provider.get("http-server")
    .histogramBuilder("app.http.server.duration")
    .setUnit("s")
    .build();

duration.record(0.08);
duration.record(0.22);

MetricData data = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("app.http.server.duration"))
    .findFirst()
    .orElseThrow();

HistogramPointData point = data.getHistogramData().getPoints().iterator().next();
assertEquals(2L, point.getCount());
assertEquals(0.30, point.getSum(), 0.000001);
assertEquals(List.of(0.1, 0.3, 0.5), point.getBoundaries());
assertEquals(List.of(1L, 1L, 0L, 0L), point.getCounts());
```

With boundaries `[0.1, 0.3, 0.5]`, there are four bucket counts. The observation `0.08` falls into the first bucket; `0.22` falls into the second bucket. The sum of bucket counts must equal `count`. These getters belong to the Java SDK `MetricData` API; import `MetricData` and `HistogramPointData` from `io.opentelemetry.sdk.metrics.data`.

## 8. Testing View attribute filtering

A View can retain an allowlist of attribute keys for a metric stream. This is useful when instrumentation records many attributes while metrics only need low-cardinality dimensions.

Example:

```java
View view = View.builder()
    .setAttributeFilter(Set.of("http.route", "outcome"))
    .build();

InstrumentSelector selector = InstrumentSelector.builder()
    .setName("app.http.server.duration")
    .setType(InstrumentType.HISTOGRAM)
    .build();

SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .registerView(selector, view)
    .build();

DoubleHistogram duration = provider.get("http-server")
    .histogramBuilder("app.http.server.duration")
    .setUnit("s")
    .build();
```

Record measurements with the same route/outcome but different request IDs:

```java
AttributeKey<String> routeKey = AttributeKey.stringKey("http.route");
AttributeKey<String> outcomeKey = AttributeKey.stringKey("outcome");
AttributeKey<String> requestIdKey = AttributeKey.stringKey("request.id");

Attributes first = Attributes.builder()
    .put(routeKey, "/orders/{orderId}")
    .put(outcomeKey, "success")
    .put(requestIdKey, "req-a")
    .build();

Attributes second = Attributes.builder()
    .put(routeKey, "/orders/{orderId}")
    .put(outcomeKey, "success")
    .put(requestIdKey, "req-b")
    .build();

duration.record(0.08, first);
duration.record(0.22, second);
```

Upon collection, the View strips `request.id` from metric attributes. Both measurements share the remaining key set and therefore aggregate into the same data point. Tests must confirm:

- Only one data point exists for that route/outcome.
- `count` equals `2`.
- Attributes retain `http.route` and `outcome`.
- `request.id` does not appear in the data point.

View filtering acts on the SDK metric stream. If you need request IDs for troubleshooting, record them in traces/logs per data policy; do not keep unique IDs in metric dimensions.

## 9. Testing View selectors

`InstrumentSelector` can match instruments by name, type, meter name, meter version, and schema URL. An overly broad selector may apply a View unexpectedly; an overly narrow or misspelled selector may fail to match any instrument.

Example selector by name and type:

```java
InstrumentSelector selector = InstrumentSelector.builder()
    .setName("app.payment.processing.duration")
    .setType(InstrumentType.HISTOGRAM)
    .build();
```

Tests should cover:

1. An instrument with the matching name and type receives the View.
2. An instrument with a different name is unaffected.
3. An instrument with the same name but a different type does not match when the selector restricts type.
4. A different meter scope matches only if permitted by the selector.
5. Output metrics have the expected name, description, aggregation, and attributes.

A common mistake is renaming a metric in code and forgetting to update the selector. The SDK then silently falls back to default aggregation instead of the defined View. Assert metric names and boundaries in `MetricData`, not only that `registerView()` was invoked.

## 10. Testing View renaming and descriptions

A View can override the metric stream's name and description:

```java
View view = View.builder()
    .setName("app.http.request.duration")
    .setDescription("HTTP server request duration")
    .setAggregation(Aggregation.explicitBucketHistogram(
        List.of(0.05, 0.1, 0.3, 1.0)))
    .build();
```

After collection, inspect `MetricData.getName()`, `getDescription()`, and aggregation. Ensure the new name does not collide with another metric stream and adheres to the module's naming conventions.

A View does not rename the instrument in API code; it controls the metric stream generated from the instrument. If multiple Views match the same instrument, Views are additive and can emit multiple distinct metric streams. They do not automatically merge name, aggregation, and filter overrides into one combined configuration. Use specific selectors and test output whenever multiple Views can match.

## 11. Testing Drop aggregation

If a metric does not need to be exported, a View can select `Aggregation.drop()`:

```java
SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .registerView(
        InstrumentSelector.builder()
            .setName("app.debug.unused")
            .build(),
        View.builder()
            .setAggregation(Aggregation.drop())
            .build())
    .build();
```

Record a measurement for that instrument and call `collectAllMetrics()`. The output must not contain the dropped metric stream. Also verify that other metrics are still collected so an overly broad View selector does not silently drop needed data.

A Drop View is an SDK-level aggregation decision. Unlike a Collector filter, if the SDK drops the metric, the Collector never receives it. Therefore, tests must be placed at the SDK layer to confirm the drop policy.

## 12. Testing cardinality limits

A cardinality limit caps the number of distinct attribute-set combinations kept for a metric stream. This helps protect the SDK and backend when instrumentation accidentally emits too many dimensions.

Example:

```java
View view = View.builder()
    .setCardinalityLimit(10)
    .build();
```

To test, record multiple measurements using the same instrument with varying attribute values. After collection, verify the number of data points is capped per configuration and inspect the active SDK's overflow behavior. Do not assume every measurement beyond the limit disappears; the SDK may group excess combinations into an overflow aggregation per Metrics SDK semantics.

Cardinality limits are a last line of defense. Primary design still relies on attribute allowlists and avoiding request IDs, user IDs, trace IDs, or raw URLs as metric dimensions. When testing limits, intentionally supply many attribute combinations and verify normal series plus overflow behavior against your SDK version.

## 13. Testing Observable Gauge

Observable instruments do not record values when the callback is registered. The SDK invokes the callback during collection. Thus, tests must call `collectAllMetrics()` after updating state.

Example:

```java
AtomicLong activeRequests = new AtomicLong(2);

meter.gaugeBuilder("app.http.server.active_requests")
    .ofLongs()
    .buildWithCallback(measurement ->
        measurement.record(activeRequests.get()));

MetricData firstCollection = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("app.http.server.active_requests"))
    .findFirst()
    .orElseThrow();

assertEquals(2L, firstCollection.getLongGaugeData()
    .getPoints().iterator().next().getValue());

activeRequests.set(5);

MetricData secondCollection = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("app.http.server.active_requests"))
    .findFirst()
    .orElseThrow();

assertEquals(5L, secondCollection.getLongGaugeData()
    .getPoints().iterator().next().getValue());
```

This example uses `AtomicLong` so the test can update state deterministically. In production code, callbacks should read a fast snapshot and never perform slow I/O, call remote services, or hold locks for long periods. If a callback throws an exception, the metric may fail to be collected as expected; add error-path tests if the callback contains non-trivial logic.

## 14. Testing UpDownCounter for active request counts

`UpDownCounter` fits quantities that can increase and decrease, such as in-flight requests. Tests should confirm the final value reflects the active count:

```java
LongUpDownCounter activeRequests = meter.upDownCounterBuilder(
        "app.http.server.active_requests")
    .setUnit("{request}")
    .build();

activeRequests.add(1);
activeRequests.add(1);
activeRequests.add(-1);

MetricData data = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("app.http.server.active_requests"))
    .findFirst()
    .orElseThrow();

long current = data.getLongSumData().getPoints().iterator().next().getValue();
assertEquals(1L, current);
```

`UpDownCounter` uses Sum aggregation; the instrument accepts positive and negative deltas. If the goal is an instantaneous value supplied by a callback, an Observable Gauge may be more appropriate. Choose the instrument based on semantics, not merely how a backend renders it.

## 15. Testing Resource and instrumentation scope

`MetricData` is tagged with a Resource and instrumentation scope. When an application has multiple meters or service identities, tests should confirm:

- `service.name` is accurate.
- `service.version` and environment are accurate if configured.
- Meter scope name/version/schema URL are accurate.
- Two services do not accidentally share one Resource identity when they should be distinct.
- View selectors filtering by meter scope affect only the intended meter.

Example creating a provider with an explicit Resource:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "order-service",
        AttributeKey.stringKey("service.version"), "1.2.0")));

SdkMeterProvider provider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(reader)
    .build();
```

After collection, inspect `MetricData.getResource().getAttributes()` for `service.name` and version. Do not put request ID or user ID into Resource, as Resource describes the telemetry source, not an individual request.

## 16. Testing temporality and repeated collections

`MetricReader` determines aggregation temporality. With cumulative temporality, subsequent collections typically represent cumulative totals since start time; with delta temporality, each collection represents measurements recorded since the previous collection.

Tests should:

1. Record a measurement and collect.
2. Record another measurement and collect a second time.
3. Verify a cumulative reader returns the cumulative total.
4. If using a delta reader, verify the second collection contains only the new interval's increment.
5. Never sum consecutive cumulative points as if they were deltas.

`InMemoryMetricReader.create()` uses default settings; you can use the corresponding factory/selector in SDK testing to test delta if needed. Verify the API and aggregation temporality selector for your exact SDK version. Do not use `Thread.sleep()` to wait for metric collection in unit tests when the reader supports on-demand collection.

## 17. Using OpenTelemetryExtension in JUnit 5

`OpenTelemetryExtension` from `opentelemetry-sdk-testing` is a convenient choice when testing code that emits multiple signal types. The extension initializes an SDK with in-memory exporters/readers, W3C trace context propagation, and resets telemetry between tests.

Example:

```java
import static io.opentelemetry.sdk.testing.assertj.OpenTelemetryAssertions.assertThat;

import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.sdk.testing.junit5.OpenTelemetryExtension;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.RegisterExtension;

class CheckoutMetricsTest {
    @RegisterExtension
    static final OpenTelemetryExtension otel = OpenTelemetryExtension.create();

    @Test
    void recordsCheckoutMetric() {
        LongCounter counter = otel.getOpenTelemetry()
            .getMeter("checkout-tests")
            .counterBuilder("app.checkout.completed")
            .build();

        counter.add(1);

        assertThat(otel.getMetrics()).isNotEmpty();
    }
}
```

The extension works well for testing telemetry emitted by code using the test-provided `OpenTelemetry` instance. If code calls `GlobalOpenTelemetry`, the extension can register a global instance for tests and reset data between tests. Avoid creating multiple global SDKs in the same JVM; tests must close/reset resources per lifecycle.

For View tests requiring custom `SdkMeterProvider` configuration, using `InMemoryMetricReader` directly is usually clearer because the test controls exact selectors, Views, and readers.

## 18. Testing instruments in Spring Boot

In Spring Boot, metrics may be produced by Micrometer Observation, Micrometer `MeterRegistry`, OpenTelemetry API instrumentation, the Java Agent, or a starter. Before testing, determine which component owns the `MeterProvider` and registry.

Common cases:

- **Code using OpenTelemetry API directly:** inject `Meter` or `OpenTelemetry` from test config; use an isolated test SDK and in-memory reader.
- **Code using Micrometer:** use a test `MeterRegistry` to verify meters/tags; if testing OTel Views, test the corresponding bridge/SDK path.
- **Java Agent auto-instrumentation:** unit tests alone do not prove the agent is loaded. Run an integration test launching the JVM with the agent and sending real requests.
- **Spring Boot starter:** use a test context matching starter config; avoid registering an extra provider if the starter already manages the SDK.

Do not instantiate a new `SdkMeterProvider` in a test and conclude that production Java Agent Views are working. Two independent providers have separate configurations and lifecycles.

## 19. Testing auto-instrumentation via integration tests

To verify that the Java Agent generates HTTP server or client metrics, run the application in a JVM with the agent actually attached. A test procedure can include:

1. Start the Spring Boot test app with the agent and exporter pointing to an OTLP test receiver or test Collector.
2. Send an HTTP request with known method, route template, and status.
3. Verify the corresponding HTTP metric is emitted with the right Resource and attributes.
4. Send error or slow requests to verify status/latency aggregation.
5. Verify routes use templates rather than raw path IDs.
6. Verify Views apply to the right instrument name/type.
7. Verify metrics reach the test receiver/backend if the test covers the export path.

If using a test Collector, configure a receiver/exporter capable of inspecting `MetricData` and isolate the environment. Never use a production backend for synthetic test data. Integration tests are slower than unit tests, but are essential to verify the agent, framework instrumentation, exporter, and runtime configuration.

## 20. Distinguishing unit tests, integration tests, and performance tests

| Test type | Scope | What to verify |
|---|---|---|
| Instrument unit test | API calls and in-memory SDK | Values, types, attributes, count/sum/buckets |
| View unit test | Selectors and aggregation in SDK | Filters, name, description, boundaries, cardinality |
| Spring context test | Application context wiring | Meters/Observations registered and bound to right provider |
| Agent integration test | Real JVM with Java Agent | Library/framework instrumentation and Resource |
| Collector integration test | OTLP receiver and pipeline | Protocol, processors, transforms, exporter routing |
| Backend acceptance test | Ingestion/query system | Metric names, labels, temporality, and query results |
| Performance test | Load and overhead | CPU, allocation, latency, contention, and export throughput |

Do not substitute unit tests for performance tests. An in-memory reader proves aggregation semantics, not network, exporter, Collector, or backend costs.

## 21. Testing cardinality and attribute schemas

Metrics require bounded-cardinality dimensions. Tests should supply many distinct request IDs/user IDs while holding route, method, and outcome fixed to verify that View filters or instrumentation do not create series per ID.

Checks to include:

- `request.id`, `trace_id`, `span_id`, `user.id` do not appear in metric attributes.
- `http.route` is a route template, not a raw URL.
- `http.request.method`, status code, and outcome have a controlled value set.
- View filters retain only the expected allowlist keys.
- Cardinality limits enforce the configured cap.
- Attribute values maintain consistent data types across code paths.

Do not test with just a single request. Intentionally supply multiple attribute combinations to catch series explosions before production deployment.

## 22. Testing metric name, unit, and semantic conventions

Instrument name and unit are part of the telemetry contract. Tests should detect unintended changes:

- Metric names follow application naming conventions or semantic conventions.
- Units are accurate, e.g., `s` for duration and `{request}` for request counts.
- Descriptions explain the measured quantity.
- Attribute keys follow semantic conventions where applicable.
- Route templates, methods, and statuses are normalized.
- No two instruments represent the same meaning under different names.

Changing a metric name or unit can break dashboards, alerts, and queries. Contract tests catch such changes before release.

## 23. Common testing pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| No `MetricData` | Collection not called, instrument never recorded, or View dropped it | Record measurements and call `collectAllMetrics()` |
| View does not change boundaries | Selector did not match name/type/scope | Check instrument name, type, and meter selector |
| Attribute not stripped | View filter did not match or test provider differs from runtime provider | Check allowlist and SDK ownership |
| Multiple near-identical metric streams | Multiple Views match the instrument | Narrow selectors and assert all stream outputs |
| Wrong Histogram count | Misunderstood bucket semantics or unit | Check boundaries, `B+1` bucket counts, and observation count |
| Observable Gauge does not update | Not re-collected or callback reads stale state | Trigger collection after updating state |
| Tests pass but backend lacks metrics | Only tested SDK in memory | Add exporter/Collector integration tests |
| Duplicated metrics | Multiple providers/agents/starters instrument same operation | Identify SDK owner and avoid overlapping instrumentation |
| Time-dependent flaky test | Using sleeps and periodic readers in unit tests | Use an in-memory reader collected on demand |
| Flaky results across runs | Global SDK or shared state | Create isolated providers, reset extensions, and close resources |

## 24. Procedure for testing instruments and Views

A practical workflow:

1. Define the metric contract: name, unit, description, instrument type, and attributes.
2. Identify the provider/SDK owner in the application.
3. Create an isolated `InMemoryMetricReader` and `SdkMeterProvider` for the test.
4. Register specific View selectors for the instruments under test.
5. Record measurements with known values and attributes.
6. Call `collectAllMetrics()` to trigger collection.
7. Find `MetricData` by name and verify Resource/scope.
8. Verify type, temporality, count/sum/buckets, or gauge value.
9. Verify View renaming, aggregation, attribute filtering, and cardinality limits.
10. Repeat collections to verify observable instruments and temporality.
11. Close the provider/reader and ensure tests do not share state.
12. Add integration tests for the Java Agent, Spring context, OTLP exporter, and Collector as needed.

## 25. Checklist before merging instrumentation

- [ ] Instrument kind fits the measured quantity.
- [ ] Counters reject negative values; `UpDownCounter` is used for quantities that rise and fall.
- [ ] Histograms have verified units, boundaries, and aggregation.
- [ ] Observable callbacks return accurate values at collection time.
- [ ] View selectors match the exact instrument name/type/scope.
- [ ] View aggregation, name, description, and attribute filters match expectations.
- [ ] Cardinality limits are tested with multiple attribute combinations.
- [ ] Resource and instrumentation scope are accurate.
- [ ] Temporality is understood and verified across repeated collections.
- [ ] No request/user/trace IDs appear in metric attributes.
- [ ] Unit tests use an in-memory reader with no backend/network dependency.
- [ ] Integration tests verify agent/starter/Collector if within scope of change.
- [ ] SDK/provider is closed and global state is reset after tests.
- [ ] Dedicated performance tests exist if changes impact hot paths or high cardinality.

## 26. Design principles

Controlled measurement collection with `InMemoryMetricReader` lets you directly verify `MetricData` generated by the Java SDK without sending data to a backend. Record deterministic measurements, call `collectAllMetrics()`, and verify metric type, attributes, count, sum, histogram buckets, Resource, and scope. Use specific View selectors to verify aggregation, renaming, attribute filtering, and cardinality limits.

For asynchronous instruments, remember callbacks execute during reader collection. In Spring Boot, clarify SDK ownership: an isolated test SDK does not prove the production Java Agent or starter runtime shares the same configuration. Combining unit tests for instruments/Views with integration tests for the agent, exporter, and Collector isolates issues at the right layer. Keep tests independent, free of wall-clock or backend dependencies, and close providers after each test for deterministic results.

## References

- [OpenTelemetry Java SDK — Manage Telemetry with SDK](https://opentelemetry.io/docs/languages/java/sdk/)
- [OpenTelemetry Metrics SDK specification](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Metrics API specification](https://opentelemetry.io/docs/specs/otel/metrics/api/)
