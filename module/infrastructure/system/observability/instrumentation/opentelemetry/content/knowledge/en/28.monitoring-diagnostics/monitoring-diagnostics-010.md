# Missing Measurements Due to Reader, Collection Interval, or Callback

A metric instrument may already be created in Java yet still fail to appear in the backend. The cause often lies in one link after instrument declaration: the instrument is never recorded, the `Meter` belongs to a different `MeterProvider`, no suitable `MetricReader` is attached, the collection interval has not elapsed, the callback does not run or records no measurement, or data is altered during aggregation/export. Checking in this order distinguishes instrumentation errors from reader and delivery errors.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications must export metrics alongside traces and logs through the OpenTelemetry SDK and Collector. This lesson walks through isolating missing datapoints caused by readers, collection cadence, or observable callbacks; distinguishing push and pull; checking `MeterProvider`/`MetricReader` lifecycle; handling callback errors, stale snapshots, and concurrency; plus Java examples and an end-to-end verification procedure.

## 1. Distinguish Missing Metric vs. Missing New Datapoints

Before investigating, pinpoint the exact symptom:

- Metric name does not exist in the backend.
- Metric series exists yet has no datapoints in recent time windows.
- Counter never increases even though requests ran.
- Observable gauge stays at 0 or holds an old value.
- Metric appears after a fixed delay.
- Only metrics from one instance or one signal reader are missing.
- Metrics appear at the Prometheus endpoint yet not in the OTLP backend, or vice versa.

These situations have different causes. For example, a flat counter may mean code never called `add()`, whereas an unchanging observable gauge may mean the callback reads a stale cache. The metric might also be exported while the backend queries the wrong name, tenant, or time range.

Record the following before changing configuration:

1. Metric name, instrument type, and Meter instrumentation scope.
2. Service name/version/environment and instance/pod.
3. Reader in use: periodic push, Prometheus pull, or manual/test reader.
4. Export interval or scrape interval.
5. Timestamp when the instrument was recorded or callback ran.
6. Collector metrics pipeline and backend query.

## 2. Tracing the Path of a Datapoint

```mermaid
flowchart TD
    A[Business code / observable callback] --> B[Instrument]
    B --> C[Meter from MeterProvider]
    C --> D[Aggregation and View]
    D --> E[MetricReader collection]
    E --> F[Exporter or scrape endpoint]
    F --> G[OTLP / Prometheus transport]
    G --> H[Collector metrics pipeline]
    H --> I[Backend ingest and query]
```

Every step can make a metric disappear or appear missing. A `Meter` created from a provider without an exporting reader will not send data on its own. A reader that collects periodically does not export immediately when `counter.add()` runs. An observable callback runs only when the reader performs collection.

## 3. Synchronous Instruments and Observable Instruments

Choose the right instrument for the measurement semantics:

| Instrument | How Updated | Example | When Datapoint Appears |
|---|---|---|---|
| Counter | Code calls `add()` | Number of processed requests | On reader collection after a recording occurs |
| UpDownCounter | Code calls `add()` with positive/negative deltas | Number of active jobs | On reader collection after a recording occurs |
| Histogram | Code calls `record()` | Request duration | On reader collection after a measurement occurs |
| ObservableGauge | Callback records current value | Live thread count | When callback is invoked during collection |
| ObservableCounter | Callback reports cumulative total | Total bytes or events from external source | When callback is invoked during collection |
| ObservableUpDownCounter | Callback reports cumulative state that can rise/fall | Active connections if semantics fit | When callback is invoked during collection |

Synchronous instruments do not produce measurements merely by being created. Observable instruments also have no value if the callback does not record a measurement.

### 3.1. Verify Code Actually Records Measurements

Counter example:

```java
private final LongCounter requests;

public CheckoutMetrics(Meter meter) {
    this.requests = meter.counterBuilder("checkout.requests")
        .setDescription("Number of processed checkout requests")
        .build();
}

public void onRequestCompleted() {
    requests.add(1);
}
```

If you only construct `requests` without calling `add()`, the SDK has no measurements to export. Confirm the method runs on real business paths, exception branches, feature flags, and early-return conditions.

Histogram example:

```java
private final DoubleHistogram duration;

public void recordDuration(double seconds) {
    duration.record(seconds);
}
```

If code computes duration without calling `record()`, the metric will have no samples. For synchronous instruments, verify recording call sites and ensure every intended branch passes through them.

## 4. Check Which MeterProvider the Instrument Uses

A common mistake is configuring a `MeterProvider` with a reader/exporter while custom instrumentation obtains a `Meter` from a different provider. The instrument works in memory yet never exports to the intended backend.

Check:

- Is the application using SDK `SdkMeterProvider` or the API no-op provider?
- Is the reader registered on that exact provider?
- Is the custom `Meter` obtained from the exporting provider?
- Do Spring beans, starter, and Java agent share one provider or create separate providers?
- Was a second provider created inside a test or configuration class?
- Was the provider shut down before metrics were collected?

Manage one provider aligned with the application lifecycle and inject `OpenTelemetry`/`Meter` into instrumented components. Avoid creating new providers per service class.

## 5. Registering MetricReader with SdkMeterProvider

For OTLP push, `PeriodicMetricReader` collects metrics periodically and sends them through a metric exporter. The reader must be registered when building `SdkMeterProvider`.

Minimal example:

```java
OtlpGrpcMetricExporter exporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

PeriodicMetricReader reader = PeriodicMetricReader.builder(exporter)
    .setInterval(Duration.ofSeconds(15))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

Meter meter = meterProvider.get("com.example.checkout");
LongCounter requests = meter.counterBuilder("checkout.requests").build();
```

Imports, TLS endpoints, and provider management must match your application's OpenTelemetry Java SDK/exporter version. The example uses a gRPC endpoint; for OTLP/HTTP, choose the matching HTTP exporter and endpoint.

If `.registerMetricReader(reader)` is omitted, the provider lacks that reader to collect/export metrics. If the reader is registered on provider A while the instrument gets its `Meter` from provider B, metrics recorded on B will not export via A's reader.

### 5.1. Reader and Exporter Have Distinct Roles

- **MetricReader** determines how and when SDK collection executes.
- **MetricExporter** transmits metric data to a destination, such as an OTLP exporter.
- **MeterProvider** manages instruments, views, aggregations, and readers.

Having an exporter in the dependency tree does not prove a reader uses it. Having a reader does not guarantee backend delivery if the exporter endpoint or network is misconfigured.

## 6. Periodic Push and Prometheus Pull Have Different Cadences

Two common metric collection models:

| Model | Who Initiates Collection? | Who Controls Cadence? | Path |
|---|---|---|---|
| OTLP push with `PeriodicMetricReader` | SDK inside the application | Reader export interval | App SDK → OTLP Collector → backend |
| Prometheus pull | Prometheus scraper or Prometheus receiver | Scraper's scrape interval | Scraper/Collector → app metrics endpoint |

Do not confuse the periodic reader's export interval with Prometheus's scrape interval. When an application exposes a Prometheus endpoint, callback execution is typically tied to endpoint scrapes. When an application uses a periodic OTLP reader, collection runs on the reader schedule.

### 6.1. Prometheus Receiver Scraping Does Not Replace Push MetricReader

When the Collector `prometheus` receiver scrapes `/actuator/prometheus` or an application Prometheus endpoint, the Collector actively pulls metrics. Check:

- Is the app's metrics endpoint up?
- Is the scrape target UP?
- Are scrape interval and timeout appropriate?
- Is the Collector scraping the right path/port?
- Does the endpoint actually expose the instruments recorded by the app?

A Java SDK OTLP push and a Prometheus pull endpoint can coexist, but you must understand which path each reader/exporter creates. Avoid collecting the same metric over both paths if the backend does not expect duplicates.

## 7. Collection Interval and Metric Appearance Delay

With `PeriodicMetricReader`, measurements are normally collected on the next collection tick after recording. Consequently, a metric may not appear immediately when a request finishes.

Example with a 30-second reader interval:

- Request increments counter at 10:00:05.
- Next collection tick may occur around 10:00:30.
- Export and backend indexing add further delay.

If a dashboard queries too narrow a time range or does not wait past the interval/indexing delay, datapoints may not be visible yet.

### 7.1. Choosing an Interval Based on Need

| Reader Interval | Collection Frequency | Typical Impact |
|---|---|---|
| 5 seconds | 12 times/min | Fresher data, higher callback/encode/export work |
| 15 seconds | 4 times/min | Balances freshness and overhead in many systems |
| 60 seconds | 1 time/min | Lower export overhead yet slower metric updates |

These are illustrative examples, not universal defaults or recommendations. The effective interval may come from code, Java agent/autoconfigure properties, or environment variables. Inspect the process's actual effective configuration.

### 7.2. Configuring Interval via Java or Environment

In code, `PeriodicMetricReader.builder(exporter).setInterval(Duration.ofSeconds(15))` sets the interval directly.

With Java agent/autoconfigure, properties or environment variables such as `otel.metric.export.interval` or `OTEL_METRIC_EXPORT_INTERVAL` may apply depending on version. Units and precedence must be verified against the exact SDK/agent version docs. Do not assume changing an environment variable overrides a reader constructed manually in code.

## 8. Callbacks Only Run During Reader Collection

Observable instruments register callbacks; a callback does not run immediately when `buildWithCallback()` is called, nor does it run per request. The reader invokes the callback when performing collection.

Example:

```java
ObservableLongGauge activeThreads = meter.gaugeBuilder("jvm.threads.live")
    .ofLongs()
    .setDescription("Live JVM threads")
    .buildWithCallback(measurement -> {
        measurement.record(ManagementFactory.getThreadMXBean().getThreadCount());
    });
```

If the reader has not collected yet, the callback has no reason to run. With periodic push, wait for the next collection tick. With Prometheus pull, trigger an endpoint scrape. In tests, use an appropriate test reader/collector to trigger collection explicitly.

## 9. Verify the Callback Actually Records a Measurement

A callback can be invoked yet produce no datapoint if:

- The callback never calls `measurement.record(...)`.
- A conditional branch skips recording.
- The callback reads a source, gets `null`/invalid values, and returns early.
- An exception is thrown before `record`.
- The callback writes to a different instrument/measurement than the one inspected.
- Attributes differ from expectations so queries filter out the series.

Example callback with a skip branch:

```java
observableGauge.buildWithCallback(measurement -> {
    PoolSnapshot current = snapshot.get();
    if (current == null) {
        return; // No datapoint emitted for this collection cycle.
    }
    measurement.record(current.activeConnections());
});
```

This can be valid policy when no valid measurement exists. However, the backend will see no new datapoint for that collection cycle. Emit a dedicated metric reporting whether the snapshot is unready or stale instead of interpreting missing datapoints as zero.

## 10. Failing or Slow Callbacks

Callbacks can fail when a source is closed, a snapshot is corrupt, or conversion logic throws exceptions. A callback blocked on database/network/locks can stall the entire collection cycle.

Practices:

- Keep callbacks short and bounded.
- Never query databases, make REST/gRPC calls, or call Kubernetes APIs inside a callback.
- Never wait on `Future.get()`/`join()` without a timeout.
- Never hold long locks while reading measurements.
- Record failures using safe logging or a dedicated status metric.
- Never log connection strings, tokens, or sensitive payloads.
- Use background polling and a snapshot if the data source is expensive.

Never catch and swallow every error without leaving a trace. If a callback fails, operators need to know whether metrics are missing due to source errors or because the reader is not running.

## 11. Stale Snapshots Can Make Metrics Look Frozen

A callback may run steadily while always reading the same stale snapshot. For example, a background polling task stopped or its source query failed, while the callback keeps reporting the last cached value.

Store both the value and its update timestamp:

```java
record PoolSnapshot(long active, Instant updatedAt) {}

private final AtomicReference<PoolSnapshot> snapshot =
    new AtomicReference<>(new PoolSnapshot(0, Instant.EPOCH));

void collect(ObservableLongMeasurement active,
             ObservableLongMeasurement snapshotAge) {
    PoolSnapshot current = snapshot.get();
    active.record(current.active());
    snapshotAge.record(Duration.between(current.updatedAt(), Instant.now()).toSeconds());
}
```

This example illustrates the concept; handle never-updated snapshots and clock semantics properly in your application. You can also emit a counter `metric.source.refresh.errors` or gauge `metric.source.snapshot.age` to distinguish real values from stale data.

Do not substitute 0 for source access errors if zero is also a valid value. Do not attach exact timestamps or free-form error messages as metric attributes, as that creates high cardinality.

## 12. Callback Concurrency and Lifecycle

Never assume callbacks run on a single thread. Shared state must be thread-safe; callbacks should not mutate business state or hold references to completed requests.

Check:

- Is the callback registered exactly once?
- Are multiple SDKs/providers or Spring application contexts creating duplicate callbacks?
- Are closable observable instrument handles managed per lifecycle?
- Does a scheduler/poller keep running after the datasource closes?
- Does the callback use `AtomicReference`, `AtomicLong`, or a safe snapshot?
- Is there deadlock or lock contention between request threads and collection threads?

With Java APIs returning closable handles, close handles when components stop. Close `SdkMeterProvider` with the application lifecycle so readers/exporters flush and shut down per SDK version semantics.

## 13. Views, Aggregations, and Cardinality Can Alter Results

Readers are not the only reason metrics go missing. Views can change aggregations or attribute keys; cardinality limits can drop or overflow attribute combinations; mismatched instrument names/types can cause queries to look in the wrong place.

Check:

- Does any View match the instrument and change its aggregation?
- Was a histogram configured with a different aggregation?
- Did an attribute filter drop a dimension the dashboard relies on?
- Was a cardinality limit hit?
- Do metric name, unit, and instrumentation scope differ from the previous environment?
- Is counter temporality cumulative or delta, and does the query match?
- Did the backend rename the metric when converting to Prometheus naming conventions?

Specifically, cumulative counters are typically queried with `rate()`/`increase()` or backend equivalents. Seeing an unchanged counter over a short period is not necessarily an exporter failure if no new events occurred.

## 14. Force Flush, Shutdown, and Testing Collection

A periodic reader may not have reached its next tick when a test finishes or the application shuts down. In tests or controlled shutdowns, you can call `forceFlush()` on the provider before closing, depending on API/SDK version.

Lifecycle example:

```java
try {
    runApplicationWorkload();
    meterProvider.forceFlush().join(10, TimeUnit.SECONDS);
} finally {
    meterProvider.close();
}
```

This illustrates waiting for flush; check method signatures and result handling in your SDK version. `forceFlush()` does not guarantee the backend indexed the data, yet it asks the SDK to push pending data through readers/exporters per lifecycle contract. `close()`/`shutdown()` should be called on application exit to release schedulers, readers, and exporters.

Never call `forceFlush()` on every business request. Doing so defeats batching, increases latency, and creates unnecessary export load.

## 15. Testing Readers and Callbacks in Isolation

To isolate reader bugs from Collector/network issues, test the SDK in-process using a test reader or in-memory exporter matching your version.

Testing a synchronous counter:

1. Create an `SdkMeterProvider` with a test reader.
2. Obtain a `Meter` from that provider.
3. Create the counter and call `add(1)`.
4. Trigger metric collection explicitly.
5. Assert metric name, datapoint value, and attributes.

Testing an observable gauge:

1. Create the observable instrument with a callback that increments a test invocation counter.
2. Trigger manual collection.
3. Confirm the callback ran.
4. Confirm the callback called `record()` and the datapoint appeared.
5. Exercise `null`/error/stale snapshot branches.

Test readers such as `InMemoryMetricReader` may be available in OpenTelemetry Java SDK testing artifacts. Never ship testing exporters into production runtimes just for checks.

### 15.1. Separating Callback Not Running from Callback Not Recording

In tests, track two separate pieces of evidence:

- `callbackInvocationCount`: how many times the callback ran.
- Datapoint value/attributes: what the callback recorded.

If invocation count is zero, investigate the reader/collection trigger. If invocation count increases yet no datapoint appears, investigate callback logic, return branches, exceptions, and measurement recording.

## 16. Checking the Collector Metrics Pipeline After SDK Export

If an in-memory test reader shows datapoints while the backend does not, move on to verify the export path:

1. Does the SDK have an OTLP metric exporter?
2. Are the exporter endpoint and protocol right?
3. Does the Collector OTLP receiver enable the matching protocol?
4. Is the receiver referenced in `service.pipelines.metrics`?
5. Do processors filter/drop datapoints or delete attributes?
6. Is the backend exporter sending successfully without a full queue?
7. Does the backend query use the right metric name, Resource, temporality, and time range?

Example pipeline:

```yaml
service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics-backend]
```

Declaring receivers and exporters at top-level is not enough; they must be referenced in the `metrics` pipeline. `traces` or `logs` pipelines do not forward metrics automatically.

## 17. Checking Java Agent / Autoconfigure Settings

With the Java agent or SDK autoconfigure, verify effective settings:

| Setting | Role | Possible Pitfall |
|---|---|---|
| `OTEL_METRICS_EXPORTER` | Selects metrics exporter | Set to `none` or incompatible exporter |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | General endpoint | Wrong host/port/protocol |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | Dedicated metrics endpoint | Metrics sent to wrong endpoint |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | Selects gRPC or HTTP/protobuf | Mismatch with receiver |
| `OTEL_METRIC_EXPORT_INTERVAL` | Periodic export interval if autoconfigure supports it | Wrong unit or overridden by code |
| `OTEL_METRIC_EXPORT_TIMEOUT` | Export time limit if autoconfigure supports it | Timeout too short or insufficient time to complete |

Property names, units, defaults, and precedence depend on Java SDK/agent version. Check release documentation and startup logs. If a reader is built manually in code, autoconfigure environment properties may not control that reader.

## 18. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Metric name does not appear | Measurement never recorded, no-op provider, or missing reader | Check code, `MeterProvider`, and reader registration |
| Counter never increases | `add()` not called or code branch skipped | Check call sites and business conditions |
| Histogram has no samples | `record()` not called or instrument on another provider | Check measurement recording and provider ownership |
| Observable callback never runs | Reader has not collected, not registered, or pull scrape not occurring | Check reader and collection trigger |
| Callback runs yet produces no datapoint | `measurement.record()` not called, return branch, or exception | Check callback logic and invocation count |
| Metric appears late | Periodic interval, batch/export, or backend indexing | Adjust query time range and wait through cadence |
| Gauge holds old value | Poller stopped or snapshot stale | Add snapshot age and refresh error metrics |
| Only one signal missing | Signal-specific reader/exporter missing | Check metrics exporter and metrics pipeline |
| Prometheus endpoint has metric yet backend lacks it | Scrape target/pipeline or pull interval misconfigured | Check target UP, path, port, and Collector pipeline |
| Metric exists yet query misses it | Wrong name, attributes, temporality, Resource, or tenant | Search by name and wider time window |
| Metrics disappear after cardinality growth | Cardinality limit or attribute filter | Check SDK limits/views and Collector processors |
| Test lacks data before shutdown | Periodic interval has not elapsed | Explicitly collect/`forceFlush` in test |

## 19. Runbook for Isolating Missing Measurements

Proceed in order:

1. Select a specific metric and record its instrument name/type, service, and time range.
2. Confirm code actually calls `add()`/`record()` or the observable callback is registered.
3. Confirm the instrument comes from the exporting `MeterProvider`.
4. Verify `MetricReader` is registered and matches push/pull type.
5. Check collection/export interval or Prometheus scrape interval.
6. For callbacks, track invocation count, duration, exceptions, and `measurement.record()` calls.
7. Check snapshot age, background poller health, and thread safety.
8. Inspect Views, aggregations, cardinality limits, and attribute filters.
9. In tests, trigger collection/`forceFlush` explicitly to eliminate cadence delay.
10. Check SDK exporter endpoint/protocol and Collector metrics receiver/pipeline.
11. Check exporter queue/retries, backend ingestion, and query.
12. Record the last boundary where datapoints appeared and modify one layer at a time.

Do not shrink export intervals immediately when metrics appear late. First determine whether delay comes from reader cadence, callbacks, batching, exporter retries, or backend indexing.

## 20. Key Takeaways

- Creating an instrument does not mean measurements are recorded; counters need `add()`, histograms need `record()`.
- `Meter` must belong to a `MeterProvider` with the right reader/exporter.
- `MetricReader` controls when collection occurs; `MetricExporter` transmits data to destinations.
- `PeriodicMetricReader` pushes on export intervals; Prometheus pulls on scrape intervals.
- Observable callbacks run on collection, not at registration and not per request.
- Callbacks must invoke `measurement.record()`; early returns or exceptions can leave a collection cycle with no datapoint.
- Blocking callbacks or stale snapshots can stall or freeze metrics.
- Never query databases, network endpoints, or Kubernetes APIs inside callbacks; use background polling and snapshots.
- Verify callback concurrency, lifecycle, and provider shutdown.
- Views, aggregations, cardinality limits, temporality, and attribute filters can alter observed output.
- Use manual/test readers and `forceFlush` in tests; never force-flush per request.
- Once SDK datapoints are confirmed, continue verifying the Collector metrics pipeline, exporter, and backend query.
