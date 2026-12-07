# Changing Names, Descriptions, and Attribute Sets via View

The OpenTelemetry Metrics SDK allows applications to emit measurements using Counter, Histogram, Gauge, and other instruments. Instruments are created in code with a name, unit, and description; each measurement call can attach attributes for grouping data. When metrics reach production, the original name or attribute set sometimes does not fit query needs, platform conventions, or cardinality limits.

**View** is the mechanism for configuring how the SDK builds a metric stream from an instrument. A View can change the stream's name and description, select an aggregation, and filter which attribute keys are retained. This allows platform teams to adjust metric data centrally without modifying every measurement call site. View applies to metrics; it does not change span attributes, log attributes, or Resource identity.

## 1. Instrument and Metric Stream

An instrument is the API called by application code to record measurements. For example, `DoubleHistogram` records order processing duration and accepts attributes at record time.

A metric stream is the data aggregated by the SDK and exported to the backend. One instrument can produce one or more streams depending on View configuration. A View can rename the stream and choose which attributes distinguish time series.

~~~mermaid
flowchart LR
    A["Application code"] --> B["Instrument<br/>app.orders.processing.duration"]
    B --> C["InstrumentSelector"]
    C --> D["View"]
    D --> E["Stream name + description"]
    D --> F["Aggregation"]
    D --> G["Attribute key filter"]
    E --> H["MetricReader / Exporter"]
    F --> H
    G --> H
    H --> I["Collector / Backend"]
~~~

For example, code still records to the instrument `app.orders.processing.duration`, while a View renames the exported stream to `app.orders.processing.duration.by_operation`. The View can also set a clearer description and retain only keys such as `app.operation` and `app.outcome`.

A View changes stream configuration inside the SDK. It does not rename methods or instrument variables in source code, nor does it retroactively rename metrics already stored in the backend.

## 2. View and InstrumentSelector

To register a View, the SDK uses two components:

- **InstrumentSelector:** specifies which instruments the View applies to.
- **View:** defines the metric stream created from those instruments.

A selector can filter by instrument descriptor fields such as name, type, unit, or description. If a selector specifies name and type, the View applies only to instruments matching those conditions.

Example selector for a Histogram:

~~~java
InstrumentSelector selector =
    InstrumentSelector.builder()
        .setName("app.orders.processing.duration")
        .setType(InstrumentType.HISTOGRAM)
        .build();
~~~

Avoid creating overly broad selectors if the View renames streams or changes aggregation. A selector matching multiple instruments can unintentionally affect other metrics.

## 3. Renaming Metric Streams with View

The instrument name chosen in code should be stable and meaningful to instrumentation authors. The stream name can be adjusted to match observability platform conventions.

~~~java
View orderDurationView = View.builder()
    .setName("app.orders.processing.duration.by_operation")
    .build();
~~~

When this View is applied to an instrument matching the selector, the exported stream uses the new name. Code recording measurements continues using the original instrument name.

Renaming streams is useful when:

- Standardizing metric names across multiple services.
- Adding scope qualifiers to distinguish streams.
- Maintaining stable backend names while source instrumentation is migrating.
- Creating a dedicated stream for dashboards or alerts.

The new name should follow the platform's metric naming conventions and avoid embedding dynamic values. A metric name is stream metadata, not a place for route IDs, customer IDs, or request IDs.

If multiple Views match the same instrument, the SDK can create multiple streams from the same measurement source. When doing so, assign distinct stream names and check whether those streams create duplicate data or unnecessary cost.

## 4. Changing Metric Stream Descriptions

Descriptions help readers understand what a metric measures, its unit, and when to use it. A metric with a good name but a vague description can still be misused in dashboards or alerts.

You can set the description via View:

~~~java
View orderDurationView = View.builder()
    .setName("app.orders.processing.duration.by_operation")
    .setDescription(
        "Order processing duration by operation type and outcome"
    )
    .build();
~~~

A description should answer:

- What does the measurement represent?
- At what boundaries is the value recorded?
- What is the unit?
- Which attributes can be used for grouping?
- Are there any caveats or interpretation rules to know?

For example, the description of a duration histogram should state clearly whether values are recorded in seconds or milliseconds. Avoid generic descriptions like "order metric" or "application duration" that do not tell operators the measurement scope.

If the instrument already has a description in its builder, the View can supply the description for the generated stream. Align descriptions between instrumentation and View configuration to avoid conflicting metadata.

## 5. Filtering Attribute Keys

Each measurement may carry attributes such as operation, outcome, route, tenant, or dependency. Combinations of attribute values produce distinct time series. Keeping too many keys or keys with nearly unique values causes time series counts to grow rapidly.

A View can use an attribute filter to select which keys are kept in the metric stream. An explicit allowlist ensures the stream retains only dimensions with analytical value.

Example View retaining two keys:

~~~java
Set<AttributeKey<?>> allowedKeys = Set.of(
    AttributeKey.stringKey("app.operation"),
    AttributeKey.stringKey("app.outcome")
);

View orderDurationView = View.builder()
    .setName("app.orders.processing.duration.by_operation")
    .setDescription(
        "Order processing duration by operation and outcome"
    )
    .setAttributeFilter(allowedKeys::contains)
    .build();
~~~

In this example, other attributes on the measurement are omitted from this stream. Those remaining keys can still be used by other Views matching the instrument if configured to produce separate streams.

An allowlist is useful when you want to:

- Keep `app.operation` to distinguish `validate`, `reserve`, and `confirm`.
- Keep `app.outcome` to distinguish `success` and `failure`.
- Drop `request.id`, `user.id`, or values unnecessary for aggregation.
- Reduce attribute combinations and make dashboards easier to read.

An attribute filter selects keys; it does not rename keys, alter values, or mask sensitive data. If you need to normalize or transform values, do so at instrumentation time before recording or use an appropriate processor in the telemetry pipeline.

## 6. Attribute Filtering and Cardinality Control

Metric cardinality is the number of attribute value combinations that can form distinct time series. A metric with 3 operation values, 2 outcomes, and 5 regions can produce up to 30 combinations if all dimensions combine fully.

| Attribute key | Example values | Cardinality | Assessment |
|---|---|---:|---|
| `app.operation` | `validate`, `reserve`, `confirm` | Low | Usually appropriate |
| `app.outcome` | `success`, `failure` | Low | Usually appropriate |
| `http.request.method` | `GET`, `POST`, `PUT` | Low | Usually appropriate |
| `http.route` | `/orders/{id}` | Low if route template is used | Appropriate when normalized |
| `user.id` | User ID | Very high | Avoid as a metric dimension |
| `request.id` | Unique ID per request | Nearly unique | Do not retain in metric stream |
| `url.full` | URL with query and ID | Can be very high | Avoid using directly |

Filtering high-cardinality keys helps reduce series counts, but filtering keys alone is not enough. A key can still have high cardinality even if its name looks reasonable. For instance, `http.route` has low cardinality only when values are route templates; if instrumentation records full URLs with dynamic IDs, value counts still grow per request.

View is also not a redaction mechanism. If attributes contain tokens, emails, or personal information, prevent them from being recorded or strip them before leaving the application. Do not treat dropping a key from one metric stream as proof that the data was removed from all signals.

## 7. Registering Views in SdkMeterProvider

Views are registered on `SdkMeterProvider.Builder` via `registerView(selector, view)`. Configuration must be set up before building the provider and before the application begins recording metrics.

Complete example for a histogram:

~~~java
Set<AttributeKey<?>> allowedKeys = Set.of(
    AttributeKey.stringKey("app.operation"),
    AttributeKey.stringKey("app.outcome")
);

InstrumentSelector selector =
    InstrumentSelector.builder()
        .setName("app.orders.processing.duration")
        .setType(InstrumentType.HISTOGRAM)
        .build();

View view = View.builder()
    .setName("app.orders.processing.duration.by_operation")
    .setDescription(
        "Order processing duration by operation and outcome"
    )
    .setAttributeFilter(allowedKeys::contains)
    .setAggregation(
        Aggregation.explicitBucketHistogram(
            List.of(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)
        )
    )
    .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerView(selector, view)
        .registerMetricReader(
            PeriodicMetricReader.builder(metricExporter)
                .setInterval(Duration.ofSeconds(30))
                .build()
        )
        .build();
~~~

This example uses histogram boundaries in seconds. Choose buckets matching actual latency distributions and SLOs; these numbers are illustrative only.

Configuration steps:

1. Create an allowlist of attribute keys.
2. Select the instrument by name and type.
3. Define the stream name, description, attribute set, and aggregation.
4. Register the View on the provider builder.
5. Register a MetricReader so the SDK exports data periodically.
6. Build the provider and share it across consuming modules.

If no registered View matches an instrument, the SDK uses the default configuration for that instrument. You do not need to create a View for every instrument unless stream changes are required.

## 8. Recording Measurements with the Original Instrument Name

Application code continues using the original instrument name when obtaining a Meter and creating the Histogram:

~~~java
Meter meter = openTelemetry.getMeter(
    "com.example.orders",
    "2.1.0"
);

DoubleHistogram processingDuration =
    meter.histogramBuilder("app.orders.processing.duration")
        .setDescription("Duration of processing an order operation")
        .setUnit("s")
        .ofDoubles()
        .build();

void recordProcessing(
        String operation,
        String outcome,
        double elapsedSeconds) {

    Attributes attributes = Attributes.of(
        AttributeKey.stringKey("app.operation"), operation,
        AttributeKey.stringKey("app.outcome"), outcome,
        AttributeKey.stringKey("request.id"), currentRequestId()
    );

    processingDuration.record(elapsedSeconds, attributes);
}
~~~

The View filters `request.id` out of the registered stream. The metric backend receives only the dimensions retained by the View for that stream. Instrumentation may still create measurements with additional attributes; the View governs the stream's attribute set.

If `request.id` is needed to investigate individual requests, traces or logs are generally more appropriate than metrics. Do not keep unique IDs in metrics just to look up individual requests.

## 9. View Changes the Stream, Not All SDK Metadata

Views operate within the scope of metric streams generated from instruments. Distinguish the different types of metadata:

| Component | Role | Does View change it? |
|---|---|---|
| Instrument name | Name used in code to create the instrument | Can rename the exported stream; instrument name in code stays unchanged |
| Stream description | Description of the metric stream | Yes |
| Stream aggregation | How the SDK aggregates measurements | Yes |
| Stream attribute keys | Keys used to distinguish series | Can be filtered via attribute filter |
| Instrumentation scope | Name and version of the library/module creating the instrument | No |
| Resource attributes | Service, version, environment identity | No |
| Span attributes | Trace span metadata | No |
| Log attributes | Log record metadata | No |
| Metric unit | Measurement unit declared by the instrument | Should not use View to alter semantics or unit |

Do not change units merely by renaming or altering a View description. If measurements are recorded in seconds, the stream must retain seconds semantics. To change units, update how measurements are recorded or convert values deliberately and test thoroughly.

## 10. View and Aggregation

In addition to name, description, and attribute keys, a View can change aggregation. For example, a histogram can use explicit bucket boundaries tailored to latency; an unneeded instrument can be dropped via the corresponding aggregation if supported by the SDK.

Aggregation affects how measurements are combined, not the underlying business events that occurred. When changing aggregation, dashboards and alerts may need updates because exported data points or buckets may differ from before.

Do not change aggregation simply to make metrics look nicer. Choose based on the operational question:

- Counter fits counting cumulative events.
- UpDownCounter fits values that increase and decrease, such as active tasks.
- Histogram fits observing distributions such as latency or payload size.
- Observable instruments fit when the SDK collects values via callbacks.

Views can help standardize aggregation across instruments matching a selector. Ensure the aggregation type is compatible with the instrument type.

## 11. Multiple Views Matching One Instrument

One instrument can be matched by multiple Views. This can produce distinct streams from the same measurements—for instance, one stream keeping only `app.operation` for an overview dashboard and another keeping both `app.operation` and `app.outcome` for error analysis.

Example registering multiple Views:

~~~java
SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerView(
            selector,
            View.builder()
                .setName("app.orders.duration.by_operation")
                .setAttributeFilter(key ->
                    key.equals(AttributeKey.stringKey("app.operation")))
                .build()
        )
        .registerView(
            selector,
            View.builder()
                .setName("app.orders.duration.by_operation_outcome")
                .setAttributeFilter(key ->
                    key.equals(AttributeKey.stringKey("app.operation"))
                        || key.equals(AttributeKey.stringKey("app.outcome")))
                .build()
        )
        .build();
~~~

Multiple streams increase exported metric volume and can raise ingestion cost. Stream names must be unique within the backend and serve a clear purpose. Avoid creating near-duplicate Views without a specific dashboard, alert, or operational question.

## 12. Integrating with Spring Boot

If the application manages the OpenTelemetry SDK itself, you can configure `SdkMeterProvider` at the Spring context level and register Views before services obtain Meters.

Example bean structure:

~~~java
@Configuration
public class MetricsConfiguration {

    @Bean(destroyMethod = "close")
    SdkMeterProvider sdkMeterProvider(
            MetricExporter metricExporter) {

        InstrumentSelector selector =
            InstrumentSelector.builder()
                .setName("app.orders.processing.duration")
                .setType(InstrumentType.HISTOGRAM)
                .build();

        View view = View.builder()
            .setName("app.orders.processing.duration.by_operation")
            .setDescription(
                "Order processing duration by operation"
            )
            .setAttributeFilter(key ->
                key.equals(AttributeKey.stringKey("app.operation")))
            .build();

        return SdkMeterProvider.builder()
            .registerView(selector, view)
            .registerMetricReader(
                PeriodicMetricReader.builder(metricExporter).build()
            )
            .build();
    }
}
~~~

In a full application, `MetricExporter` should be constructed from environment-specific endpoint, protocol, and security settings. The provider should be a singleton bean and closed when the Spring context stops to flush pending data and release resources.

If a Java Agent or Spring Boot starter already owns the SDK, do not create a second `SdkMeterProvider` just to register Views. Use the View configuration mechanism supported by that agent/starter, or configure the SDK centrally according to the chosen deployment model. Having multiple independent MeterProviders can split metrics into separate pipelines and inconsistent Resources.

## 13. View Does Not Replace Resource and MetricReader

View adjusts streams generated from instruments. Resource identifies the service or process emitting telemetry; MetricReader determines how data is collected and passed to the exporter.

A metrics pipeline typically consists of:

1. Application records measurements via Meter and instruments.
2. View selects instruments and configures metric streams.
3. Aggregation combines measurements by remaining attributes.
4. MetricReader collects data periodically or via an appropriate mechanism.
5. Exporter transmits metrics to the Collector or backend.

Resource should include attributes such as `service.name`, `service.version`, and deployment environment. Views do not replace these Resource attributes. MetricReader/exporter also do not filter attributes semantically like Views; Views are applied in the SDK when configuring streams.

If using an OTLP exporter, configure endpoint, protocol, TLS, timeout, and export interval according to infrastructure. Do not hardcode credentials in source code.

## 14. Common Pitfalls When Using View

| Symptom | Possible cause | Resolution |
|---|---|---|
| Backend still sees the old instrument name | View selector did not match or a different provider is exporting | Check name/type selector and which provider is actually used |
| View does not change description | View was not registered or instrument comes from another pipeline | Register before building provider and inspect stream metadata |
| Attributes are not filtered | Attribute filter does not match key or View does not match instrument | Verify exact AttributeKey and selector |
| Metric disappears | View uses drop aggregation or selector matched unexpectedly | Inspect View and InstrumentSelector |
| Cardinality remains high | Retained key has dynamic values or another View keeps extra keys | Normalize values and check all matching Views |
| Dashboard has no data after rename | Queries still reference old metric name | Update dashboards, alerts, and recording rules |
| Metrics are duplicated | Multiple Views create streams or multiple providers export the same instrument | Check View count, providers, and exporters |
| Resources differ | Multiple MeterProviders or inconsistent Resource configuration | Use one application-level provider or clearly configure each pipeline |

When renaming streams, update queries in dashboards, alerts, SLOs, and operational runbooks. During migration, you may need to keep old and new streams running in parallel for a limited period, while accounting for cost and avoiding unintended duplicate data.

## 15. Testing Views Before Deployment

Test Views with a test-friendly exporter or reader to verify that metadata and attributes are transformed as intended.

Testing workflow:

1. Create a test `SdkMeterProvider` and register the View.
2. Create an instrument with the original name matching the selector.
3. Record measurements with both allowlisted attributes and attributes to exclude.
4. Collect metrics via the test reader or exporter.
5. Assert the stream name and description match the View.
6. Assert only allowed attribute keys appear.
7. Record additional distinct values to verify post-filter cardinality.
8. Create an instrument not matching the selector and verify it still uses default configuration.
9. Verify multiple matching Views do not produce duplicate stream names.
10. Close the provider to verify lifecycle and flushing.

In tests, use both the original instrument name created in code and the post-View stream name carefully. Those two names may differ. Querying only the original instrument name in tests can lead to the false conclusion that the View did not work.

## 16. View Design Checklist

- [ ] Selector accurately identifies instruments by name and type.
- [ ] New stream name is stable and contains no dynamic values.
- [ ] Description clearly explains the metric's meaning and unit.
- [ ] Attribute filter keeps the exact dimensions needed for dashboards and alerts.
- [ ] Request IDs, user IDs, or high-cardinality keys are excluded unless clearly justified.
- [ ] View is not treated as a redaction mechanism for sensitive data.
- [ ] Aggregation is compatible with the instrument type and operational question.
- [ ] Multiple matching Views have distinct stream names and explicit purposes.
- [ ] Views are registered before building MeterProvider.
- [ ] Spring manages MeterProvider with application-scoped lifecycle if managing the SDK manually.
- [ ] No second MeterProvider is created when an Agent/starter already owns the SDK.
- [ ] Dashboards, alerts, SLOs, and backend queries are updated when renaming.
- [ ] Tests verify stream name, description, attribute set, and cardinality.

## 17. Conclusion

Views allow adjusting metric streams in the OpenTelemetry Metrics SDK without modifying every measurement call site. `InstrumentSelector` picks the target instruments; `View` can rename, re-describe, change aggregation, and filter retained attribute keys.

In Java/Spring Boot, register Views on `SdkMeterProvider.Builder` before building the provider and share the provider across the application lifecycle. Choose attribute allowlists based on analytical needs, normalize high-cardinality values, and verify dashboards after renaming streams. View is a stream configuration tool; Resource, MetricReader, exporter, and sensitive-data filtering still require separate design.
