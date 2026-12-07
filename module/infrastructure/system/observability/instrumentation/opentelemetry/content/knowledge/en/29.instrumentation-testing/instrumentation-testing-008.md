# Testing Callbacks, Temporality, Histograms, and Attribute Combinations

Testing metrics in OpenTelemetry requires verifying both how measurements are recorded and how the SDK collects and exports data. A counter may be invoked properly yet fail to appear because the collection cycle has not fired; an observable gauge may report stale values because its callback was never called or reads the wrong snapshot; a histogram may have the right count but mismatched bucket boundaries; and a metric may generate excessive data points due to unexpected attribute combinations.

In Java/Spring Boot, test layer by layer: the instrument records measurements, the callback supplies values during collection, `MeterProvider` applies Views and aggregation, `MetricReader` collects, and the exporter selects temporality and transmits data outward. Using an in-memory reader allows deterministic inspection of `MetricData` before running integration tests with an OTLP Collector or backend.

## 1. Distinguishing instrument, measurement, and MetricData

These concepts occur at different points in the lifecycle:

| Component | Role | Example |
| --- | --- | --- |
| Instrument | API called by application code to measure | Counter, Histogram, ObservableGauge |
| Measurement | A single value recorded into an instrument | Request count + route |
| Aggregation | How the SDK combines measurements | Sum, LastValue, Histogram |
| MetricReader | Requests the SDK to collect aggregations | Manual reader or periodic reader |
| MetricData | Collected data ready for export | SumData, GaugeData, HistogramData |
| MetricExporter | Sends `MetricData` to a destination | OTLP exporter |

Synchronous instruments like Counter or Histogram record measurements immediately when code calls `add()` or `record()`. Observable instruments differ in that the application registers a callback; the SDK invokes the callback during collection to fetch the latest snapshot.

Therefore, testing an observable gauge by merely creating the instrument and checking immediately does not prove the callback ran. Collection must be triggered through a reader.

## 2. Setting up InMemoryMetricReader for unit tests

The OpenTelemetry Java SDK provides `InMemoryMetricReader` in its testing module. This reader collects `MetricData` inside the test process without running a Collector or backend.

Setup skeleton:

~~~java
import io.opentelemetry.sdk.testing.exporter.InMemoryMetricReader;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.api.metrics.Meter;

InMemoryMetricReader reader = InMemoryMetricReader.create();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

Meter meter = meterProvider.get("com.example.orders", "1.0.0");
~~~

After recording measurements or registering callbacks, call `reader.collectAllMetrics()` to trigger collection and retrieve `MetricData`. Close `MeterProvider` after the test to release the reader and associated resources.

Testing APIs and packages may vary by version. Align OpenTelemetry Java artifacts via the BOM and check the Javadoc for your project's version.

## 3. Testing synchronous Counters and Histograms

With synchronous instruments, measurements are recorded at the moment of the call. Example:

~~~java
LongCounter requests = meter.counterBuilder("app.requests")
    .setDescription("Number of processed requests")
    .setUnit("{request}")
    .build();

LongHistogram duration = meter.histogramBuilder("app.request.duration")
    .ofLongs()
    .setUnit("ms")
    .build();

Attributes attributes = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "GET",
    AttributeKey.stringKey("http.route"), "/orders/{orderId}"
);

requests.add(1, attributes);
duration.record(42, attributes);
~~~

Tests should verify:

- Metric name, description, and unit.
- Expected data type and aggregation.
- Aggregated values after collection.
- Resource and Instrumentation Scope.
- Attribute set of each data point.
- Absence of unexpected dynamic dimensions.

Do not only verify that the instrument was constructed. Collect `MetricData` and confirm measurements passed through SDK aggregation.

## 4. Observable instruments supply values only at collection time

Observable instruments do not accept measurements per business call like Counters. Instead, a callback supplies the current value when the reader collects metrics.

`ObservableLongGauge` example:

~~~java
AtomicLong activeConnections = new AtomicLong(3);

ObservableLongGauge activeGauge = meter.gaugeBuilder("db.pool.active")
    .ofLongs()
    .setDescription("Active database connections")
    .setUnit("{connection}")
    .buildWithCallback(measurement -> {
        measurement.record(
            activeConnections.get(),
            Attributes.of(
                AttributeKey.stringKey("pool.name"), "primary"
            )
        );
    });
~~~

The callback runs during collection. If a test has not called the reader or a `PeriodicMetricReader`'s interval has not elapsed, the callback has not executed yet.

In unit tests with `InMemoryMetricReader`:

1. Register the observable instrument.
2. Set the initial state value.
3. Trigger collection.
4. Read Gauge `MetricData` and verify the value.
5. Update the state.
6. Trigger collection again.
7. Verify the new value is reflected.

## 5. Callbacks must read current state, not accumulate repeatedly

Callbacks are invoked repeatedly throughout the application's lifecycle. A callback should read the current snapshot and record corresponding observations, rather than adding up a value on every callback invocation.

Appropriate example:

~~~java
AtomicLong queueDepth = new AtomicLong();

ObservableLongGauge queueGauge = meter.gaugeBuilder("worker.queue.depth")
    .ofLongs()
    .buildWithCallback(measurement ->
        measurement.record(queueDepth.get())
    );
~~~

An anti-pattern is having a callback increment a counter itself or re-add historical totals into an observable instrument on each collection. That causes values to multiply with every reader collection cycle.

For synchronous counters, the application records increments with `add()`. For observable gauges, the callback reports the snapshot value at collection time. Choose the instrument based on data semantics, not test convenience.

## 6. Verifying callbacks run at the right time

A callback test should distinguish instrument registration from collection:

~~~java
AtomicInteger callbackCalls = new AtomicInteger();
AtomicLong currentValue = new AtomicLong(7);

meter.gaugeBuilder("worker.active")
    .ofLongs()
    .buildWithCallback(measurement -> {
        callbackCalls.incrementAndGet();
        measurement.record(currentValue.get());
    });

assertEquals(0, callbackCalls.get());

reader.collectAllMetrics();
assertEquals(1, callbackCalls.get());

currentValue.set(9);
reader.collectAllMetrics();
assertEquals(2, callbackCalls.get());
~~~

This example illustrates expectations for one collection per reader call. In real tests, ensure no other reader or background collection concurrently invokes the callback, or call counts may exceed expectations.

Do not test callbacks by sleeping for an arbitrary interval. With manual/in-memory readers, trigger collection explicitly for deterministic tests.

## 7. Callbacks must be fast, non-blocking, and thread-safe

Callbacks run on the SDK's collection path. Never perform HTTP calls, database queries, long lock waits, or heavy computation inside a callback. A slow callback can stall metrics collection/export.

Best practices:

- Read from an atomic value or a snapshot updated by business threads.
- Perform no I/O inside the callback.
- Avoid holding locks for long periods.
- Avoid mutating shared state inside the callback.
- Handle concurrent data with `AtomicLong`, immutable snapshots, or thread-safe structures.
- Never trigger nested collection from within a callback.
- Close observable instruments when callback registration is no longer needed if supported by the API/version.

If a callback requires aggregated data from multiple components, compute the snapshot on a separate background task so the callback only reads the snapshot.

## 8. Handling exceptions in callbacks

Callbacks can fail while reading state or computing values. Do not let such errors silently make metrics vanish without visibility.

Test these cases:

- Callback runs normally and records observations.
- Callback throws an exception.
- Callback encounters null or invalid data.
- Callback is invoked concurrently in multi-reader setups.
- Callback emits no observation during a collection cycle.

The SDK may log or handle callback errors depending on implementation/version. Do not assume an exception inside a callback propagates straight back to the business thread that registered the instrument. Inspect actual logs and `MetricData`, and keep callbacks small so failures are easy to isolate.

Do not record a dummy value like `0` to hide read failures if `0` carries a distinct business meaning. If no valid observation exists, define clear semantics for the metric.

## 9. Testing ObservableCounter and ObservableUpDownCounter

`ObservableCounter` fits monotonically increasing cumulative values observed at collection time. `ObservableUpDownCounter` fits values that can increase or decrease. `ObservableGauge` fits non-cumulative snapshots.

| Instrument | Semantics | Example |
| --- | --- | --- |
| Counter | Records positive deltas via `add` | Completed requests |
| UpDownCounter | Records positive/negative deltas | Active running jobs incremented/decremented |
| Histogram | Records individual values for distribution aggregation | Request duration |
| ObservableCounter | Callback reads cumulative total | Total runtime bytes |
| ObservableUpDownCounter | Callback reads current total that can rise/fall | Open connections count |
| ObservableGauge | Callback reads current snapshot | Queue depth or heap usage |

Do not use `ObservableCounter` to report a value that can decrease, such as active connection count. To represent active counts, `ObservableGauge` or `ObservableUpDownCounter` is usually more appropriate depending on how data is measured.

## 10. Temporality determines how Sum and Histogram are interpreted

Temporality describes the time window an aggregation represents:

- **Cumulative:** cumulative value since the series start time.
- **Delta:** value accumulated during the current interval.

Example Counter with identical activity represented differently:

| Interval | Delta | Cumulative |
| --- | ---: | ---: |
| 10:00–10:01 | 10 | 10 |
| 10:01–10:02 | 4 | 14 |
| 10:02–10:03 | 3 | 17 |

If a backend reads cumulative points as delta and sums them, totals will be overcounted. If a backend reads delta points as cumulative, charts will be misinterpreted.

Gauges do not have aggregation temporality in the same way Sum/Histogram do. When testing, assert temporality only for metric types that carry a temporality field in the data model.

## 11. Verifying temporality in MetricData

After collection, inspect the aggregation temporality of `MetricData` for Sum or Histogram. Tests should verify the reader/exporter is configured for the temporality expected by the backend.

Verification skeleton:

~~~java
Collection<MetricData> metrics = reader.collectAllMetrics();

MetricData requestCount = metrics.stream()
    .filter(metric -> metric.getName().equals("app.requests"))
    .findFirst()
    .orElseThrow();

assertEquals(MetricDataType.LONG_SUM, requestCount.getType());
assertEquals(
    AggregationTemporality.CUMULATIVE,
    requestCount.getAggregationTemporality()
);
~~~

This cumulative assertion holds only if the test's reader/export path is configured for cumulative. With a delta reader/exporter, the expectation must be `DELTA`. Do not assume `InMemoryMetricReader` in every version supports configuring both modes; check your SDK version's API and use an appropriate `MetricReader` when testing delta.

## 12. Testing resets and start time

With cumulative Sums, start time and cumulative values help backends detect series initialization or resets. On process restart, instruments may start a new aggregation. When testing temporality, do not check only final values; inspect start/end timestamps and reset semantics.

Cases to test:

- Fresh series starting.
- Cumulative value increasing normally.
- Process/provider recreated.
- Delta interval equal to 0.
- Missed collection interval.
- Reader/exporter switched from cumulative to delta.
- Multiple Resources or attribute sets under the same metric name.

Avoid tests that rely on exact wall-clock timestamps unnecessarily. Prefer checking start/end relationships, temporality, and aggregated values with appropriate tolerances.

## 13. Histograms: count, sum, and bucket boundaries

Histograms record measurement distributions. When using an explicit bucket histogram, the SDK sorts each value into a bucket according to configured boundaries.

Example boundaries 5, 10, and 25 ms:

| Recorded value | Bucket |
| ---: | --- |
| 3 | `[0, 5]` |
| 7 | `(5, 10]` |
| 18 | `(10, 25]` |
| 42 | `(25, +Inf)` |

With those four values, count is 4, sum is 70, and each bucket holds one observation. In OTLP Histograms, bucket counts represent per-bucket counts; cumulative bucket counts in Prometheus exposition have their own representation.

Tests must verify boundaries, counts, count, and sum. Checking only p95 or average in the backend can miss bucket misconfigurations.

## 14. Configuring Histogram aggregation with a View

A View selects aggregation for an instrument or group of instruments. Example explicit bucket boundaries:

~~~java
List<Double> boundaries = List.of(5.0, 10.0, 25.0, 50.0, 100.0);

View latencyView = View.builder()
    .setAggregation(
        Aggregation.explicitBucketHistogram(boundaries)
    )
    .build();

InstrumentSelector latencySelector = InstrumentSelector.builder()
    .setName("http.server.duration")
    .setType(InstrumentType.HISTOGRAM)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(latencySelector, latencyView)
    .registerMetricReader(reader)
    .build();
~~~

This example configures a View for a specific histogram. If the instrument name or type fails to match the selector, the View will not be applied. Tests must inspect output `MetricData` to confirm the boundaries match the configured list.

Do not pick bucket boundaries solely from default examples. Choose boundaries based on the instrument unit and SLOs; durations in milliseconds cannot use boundaries designed for seconds without unit conversion.

## 15. Testing histograms with known value sets

A test can record a small set of values so expected outputs can be computed by hand:

~~~java
LongHistogram histogram = meter.histogramBuilder("http.server.duration")
    .ofLongs()
    .setUnit("ms")
    .build();

histogram.record(3);
histogram.record(7);
histogram.record(18);
histogram.record(42);

MetricData data = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("http.server.duration"))
    .findFirst()
    .orElseThrow();

HistogramPointData point = data.getHistogramData()
    .getPoints()
    .iterator()
    .next();

assertEquals(4, point.getCount());
assertEquals(70, point.getSum());
assertEquals(List.of(5.0, 10.0, 25.0), point.getBoundaries());
assertEquals(List.of(1L, 1L, 1L, 1L), point.getCounts());
~~~

This test assumes the View configured the three boundaries `[5.0, 10.0, 25.0]` and no attributes create extra data points. Collection return types and numeric types may vary slightly across SDK versions; adjust assertions to match the actual types returned by your version.

## 16. Histogram temporality and aggregation are distinct

Histograms can be exported with cumulative or delta temporality. Bucket boundaries are an aggregation setting, not temporality.

| Property | Meaning |
| --- | --- |
| Boundaries | Thresholds classifying measurements |
| Bucket counts | Number of observations in each bucket |
| Count | Total number of observations |
| Sum | Sum of recorded values |
| Temporality | Whether values represent since start time or since last interval |

If a cumulative histogram has count 100 then 140, the second point represents the total since start time. If a delta histogram has count 100 then 40, the second point represents only the new interval.

Tests should verify both boundaries and temporality. A histogram with proper buckets but wrong temporality can still cause backends to compute inaccurate rates or totals.

## 17. Attribute sets define separate data series

Each distinct combination of attributes can create its own data point/series. Example:

~~~java
Attributes getOrders = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "GET",
    AttributeKey.stringKey("http.route"), "/orders/{orderId}"
);

Attributes postOrders = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST",
    AttributeKey.stringKey("http.route"), "/orders"
);

requests.add(1, getOrders);
requests.add(1, postOrders);
~~~

These two combinations create two separate data points for the same metric. When testing, check exact key-value sets rather than only verifying the metric exists.

Attribute declaration order does not change the identity of an attribute set. However, key, data type, and value all matter; integer `status_code=200` differs from string `status_code="200"`.

## 18. Testing attribute combinations and cardinality

A test should cover these cases:

- Recording the same attribute set multiple times aggregates into one point.
- Different route templates create separate points if the View keeps route.
- Different HTTP methods create separate points if the View keeps method.
- Dynamic attributes like request ID are never added to metrics.
- Disallowed attributes are dropped or normalized per View/policy.

Example checking total point count:

~~~java
Collection<MetricData> metrics = reader.collectAllMetrics();

MetricData data = metrics.stream()
    .filter(metric -> metric.getName().equals("app.requests"))
    .findFirst()
    .orElseThrow();

assertEquals(2, data.getLongSumData().getPoints().size());
~~~

The count `2` holds only for test data that generated exactly two attribute combinations with no other Resources or scopes emitting another stream. Isolate `MeterProvider` across test cases so data from previous tests does not linger.

## 19. Views can drop or limit attributes

Views control aggregation and which attribute sets are retained. You can use attribute filters to keep only necessary keys if your SDK version supports that API.

Goals:

- Keep `http.request.method` and `http.route` within a finite value set.
- Drop `user.id`, `request.id`, or unique values unnecessary for metrics.
- Reduce series combinations.
- Preserve semantics needed for dashboards and alerts.

Verify Views via `MetricData` after collection. Do not only verify that configuration was registered, because a selector might fail to match or a filter might not behave as intended.

Some SDKs/versions offer cardinality limits on aggregations. When exceeded, the SDK may route excess combinations into an overflow aggregation per specification/version. Tests should check actual behavior rather than assuming new attributes are always silently dropped completely.

## 20. Distinguishing Resource, Instrumentation Scope, and attributes

When a metric has multiple data points, identify at which level grouping occurs:

| Scope | Description | Example |
| --- | --- | --- |
| Resource | Service/instance emitting metric | `service.name=order-service` |
| Instrumentation Scope | Library creating instrument | `com.example.orders` |
| Metric descriptor | Name, unit, description, and type | `app.requests` |
| Data point attributes | Series dimensions | `http.route=/orders` |

If a test creates two `Meter`s from two different instrumentation scopes, output may contain two `MetricData` streams even with identical metric names. If Resources differ, they also form distinct sources. Account for these scopes when asserting point counts.

## 21. Testing PeriodicMetricReader vs. manual collection

`PeriodicMetricReader` collects on an interval and exports periodically. This is common production behavior, but sleep-based tests are often flaky.

Unit tests should prefer manual/in-memory collection for deterministic timing. Integration tests can verify:

- Configured interval.
- Exporter receives data after an interval.
- Timeout handling when the exporter is slow.
- Shutdown/force flush collects remaining data.
- Exporter receives the expected temporality.

Avoid long `Thread.sleep()` calls waiting for a metric when collection can be triggered directly. If you must test scheduling, use short timeouts, deadline-bounded polling, and clean up readers/providers after the test.

## 22. Testing OTLP exporter temporality preference

The Java Agent/SDK can choose a temporality preference for the metrics exporter. Example environment variable configuration:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative
~~~

Or:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
~~~

Supported values and defaults depend on the Java SDK/exporter version. Some versions offer options such as `lowmemory`. Test configuration by capturing metrics at the exporter/Collector and inspecting actual aggregation temporality, rather than merely checking that the environment variable is set.

If using a custom `MetricReader`, temporality may be determined by the reader rather than just the exporter. Understand which component governs temporality in your specific configuration.

## 23. Recommended test suite for metrics instrumentation

A useful suite can be split into independent groups:

| Test group | What to verify |
| --- | --- |
| Synchronous counter | `add` counts and aggregated sum |
| Observable callback | Callback observed only at collection and reflects fresh snapshots |
| Callback failure | Callback error does not emit fake values or crash tests |
| Temporality | Sum/Histogram has required cumulative or delta temporality |
| Histogram | Boundaries, counts, count, sum, and unit |
| Attribute combinations | Exact data point count and key-values |
| View selection | Selector matches the intended instrument |
| Cardinality | Dynamic dimensions dropped/overflowed per policy |
| Resource/scope | Metric tagged with right service and instrumentation scope |
| Export integration | OTLP payload reaches Collector with expected type/temporality |

Keep unit tests decoupled from the Collector for fast feedback. Use focused integration tests to verify serialization, OTLP transport, and backend behavior.

## 24. Common pitfalls

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Observable metric has no data point | Collection not called or callback records no observation | Trigger reader and inspect callback |
| Callback runs only once | Test collected only once or reader does not run periodically | Collect multiple times and check lifecycle |
| Gauge value increases repeatedly | Callback accumulates instead of reading snapshot | Read current state; do not accumulate in callback |
| Flaky callback test | Periodic reader running concurrently | Use manual reader and isolate provider |
| Unexpected counter sum | Temporality or attributes create multiple series | Check aggregation and attribute sets |
| Delta interpreted as cumulative | Backend/query assumes wrong temporality | Check reader/exporter preference |
| Wrong histogram buckets | View did not match or boundaries use wrong unit | Check selector, unit, and `MetricData` |
| Histogram count right but p95 wrong | Buckets too coarse or wrong query | Pick boundaries per SLO and verify histogram semantics |
| Data points grow unexpectedly | Dynamic attribute values or different Resource/Scope | Inspect full identity and dimensions |
| `MetricData` missing | Instrument not collected or reader not registered | Check `MeterProvider`/`MetricReader` lifecycle |
| Tests pass but production differs | Agent config, reader, or exporter differs from test | Add integration tests with production-like config |

## 25. Checklist for testing callbacks, temporality, histograms, and attributes

- [ ] Use `InMemoryMetricReader` or manual reader for deterministic collection testing.
- [ ] Distinguish synchronous measurements from observable callbacks.
- [ ] Verify callbacks run at collection time, not only on instrument registration.
- [ ] Trigger collection multiple times to verify updated snapshots.
- [ ] Ensure callbacks are fast, non-blocking, and thread-safe.
- [ ] Test callback exception paths.
- [ ] Choose the right `ObservableGauge`, `ObservableCounter`, or `ObservableUpDownCounter`.
- [ ] Verify `MetricData` type and aggregation.
- [ ] Confirm cumulative/delta temporality for Sum/Histogram.
- [ ] Test reset/start time and interval behavior.
- [ ] Verify Histogram count, sum, boundaries, and bucket counts.
- [ ] Confirm View selectors actually match instruments.
- [ ] Test attribute combinations and data point counts.
- [ ] Control cardinality and eliminate dynamic dimensions.
- [ ] Distinguish Resource, Instrumentation Scope, and data point attributes.
- [ ] Verify metric unit and semantic meaning.
- [ ] Close `MeterProvider`/reader after tests.
- [ ] Add integration tests for OTLP export and Collector as needed.

Testing metrics does not stop at invoking the instrument; it must verify data after collection. Callbacks only supply observations when a reader collects; temporality governs how Sum/Histogram values are interpreted over time; Views control aggregation and histogram boundaries; attribute sets define distinct data points. By using an in-memory reader, controlled inputs, and assertions on `MetricData`, teams can catch callback, temporality, bucket, and cardinality bugs early before rolling configurations to Java/Spring Boot production.

## References

- [OpenTelemetry Metrics API specification](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry Metrics SDK specification](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
- [OpenTelemetry Java SDK](https://opentelemetry.io/docs/languages/java/)
- [OpenTelemetry Java SDK testing](https://javadoc.io/doc/io.opentelemetry/opentelemetry-sdk-testing/latest/index.html)
