# Mapping Counter, Gauge, Timer, or DistributionSummary to OTLP Data Points

Micrometer provides a unified instrumentation API for Java applications, while the OpenTelemetry Protocol (OTLP) defines how metrics are represented and transmitted between systems. When using **OtlpMeterRegistry**, Micrometer meters are converted into data point types in the OpenTelemetry Metrics model and sent to a Collector or an OTLP-capable backend.

The mapping is not always a one-to-one relationship by meter name. **Counter** is represented as a monotonic **Sum**; **Gauge** becomes **Gauge**; **Timer** and **DistributionSummary** typically become **Histogram**, though client-side percentile configuration can turn them into **Summary**. Understanding the exact data point type, unit, attributes, and aggregation temporality enables accurate querying and aggregation at the backend.

## 1. From Micrometer Meter to OTLP Data Point

A metrics flow over OTLP typically has the following steps:

~~~mermaid
flowchart LR
    A["Counter / Gauge / Timer / DistributionSummary"] --> B["MeterRegistry"]
    B --> C["OtlpMeterRegistry"]
    C --> D["Map to OTLP Metric"]
    D --> E["OTLP Data Points"]
    E --> F["HTTP /v1/metrics"]
    F --> G["OpenTelemetry Collector"]
    G --> H["Metrics Backend"]
~~~

Micrometer holds meters in the registry. When the export interval arrives, **OtlpMeterRegistry** aggregates measurements by meter type and distribution configuration, constructs metric data points, and sends an OTLP protobuf payload to the configured address. The registry uses an HTTP sender by default; the sender can be replaced with another implementation if needed. [Micrometer OTLP](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html)

In OTLP, a metric stream is identified by metric-level properties such as:

- **Resource**: describes the emitting source, e.g., service, environment, and instance.
- **Instrumentation Scope**: describes the library or instrumentation scope that created the metric.
- **Metric name**: the name of the metric.
- **Data point type**: Sum, Gauge, Histogram, ExponentialHistogram, or Summary.
- **Unit**: the unit of measurement.
- **Aggregation temporality** and monotonicity where applicable to the data point type.

Each data point also carries its own set of **Attributes**, corresponding to classification dimensions such as route, result, or region. In Micrometer, meter tags are converted into data point attributes. Resource attributes apply to the emitting source, while meter tags distinguish data series within the same metric stream.

## 2. Mapping Table for Common Meters

The Micrometer OTLP registry supports the following primary mappings:

| Micrometer Meter | OTLP data point | Data meaning |
|---|---|---|
| Counter | Sum, monotonic | Increasing event total |
| FunctionCounter | Sum, monotonic | Cumulative value read via a function from a source object |
| Gauge | Gauge | Value sampled at a point in time |
| TimeGauge | Gauge | Time value sampled with a unit |
| MultiGauge | Gauge | Multiple Gauge values distinguished by attributes |
| Timer | Histogram by default; Summary if exporting only client-side percentiles | Duration distribution, count, and sum |
| DistributionSummary | Histogram by default; Summary if exporting only client-side percentiles | Distribution of numeric values, count, and sum |
| LongTaskTimer | Histogram or Summary | Duration statistics of long-running tasks as supported by the registry |
| FunctionTimer | Histogram with sum and count | Total duration and measurement count read from a source object's functions |

For Timer and DistributionSummary, the OTLP registry can also export **ExponentialHistogram** when configured with the appropriate histogram flavor. The actual histogram type depends on the OtlpMeterRegistry configuration. [Micrometer mapping table](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html)

Remember that **Counter does not become an OTLP data point named Counter**. In the OTLP model, it becomes a Sum with the monotonic flag. Likewise, Timer is not sent as a Java Timer object; it is converted into distribution data, typically a Histogram.

## 3. Counter Maps to OTLP Sum

Micrometer's Counter represents a cumulative count of events. Each call to increment increases the value; Counter must not be used to represent state that can go up and down.

In OTLP, Counter is represented as a **Sum** with **monotonic=true**. The data point contains the numeric value, accumulation time interval, and attribute set. Example:

~~~java
Counter ordersCreated = Counter.builder("orders.created")
    .description("Number of created orders")
    .tag("channel", "web")
    .register(registry);

ordersCreated.increment();
ordersCreated.increment(3);
~~~

After these recordings, the meter has a total event count of 4. When exporting over OTLP, the registry represents this measurement as a monotonic Sum. With cumulative temporality, the reported value is the cumulative total since the start time of the series. With delta temporality, the value represents the increment within the time interval that just ended.

Cumulative Sum can be visualized as follows:

| Export | Counter value | Cumulative Sum value |
|---|---:|---:|
| 1 | 4 | 4 |
| 2 | 7 | 7 |
| 3 | 9 | 9 |

With delta temporality, the same sequence of events can be represented as increments between two exports:

| Export interval | Events occurred | Delta Sum value |
|---|---:|---:|
| Interval 1 | 4 | 4 |
| Interval 2 | 3 | 3 |
| Interval 3 | 2 | 2 |

The values in both tables describe the same total number of events but carry different time semantics. The backend needs to know the temporality to calculate rates, merge data, and handle resets properly.

## 4. Gauge Maps to OTLP Gauge

Gauge represents a value at the moment of sampling. Typical examples include the current number of items in a queue, open connections, or memory usage.

~~~java
Gauge.builder("jobs.queue.size", queue, Queue::size)
    .description("Number of jobs waiting to be processed")
    .tag("queue", "priority")
    .register(registry);
~~~

An OTLP Gauge contains the sampled value and corresponding timestamp. If multiple changes occur between two export intervals, the data point typically represents the most recently sampled value in that cycle. Gauge does not have additive aggregation semantics like Sum; backends typically use the most recently sampled value when time-aligning data.

For example, a queue changes from 5 to 8 and down to 6 before the next export. The Gauge may publish the value 6 at sampling time. It does not publish all three changes as an event series.

Do not sum Gauges across multiple instances by default. If a Gauge represents per-instance queue depth, summing may make sense in some scenarios, but it must be explicitly configured at the backend. If a Gauge represents temperature or CPU percentage, summing may make no sense.

## 5. Timer Maps to Histogram or Summary

Timer records the duration of activities. A Timer has count, total time, and can have a histogram, percentiles, min/max, or other distribution statistics depending on configuration.

~~~java
Timer checkoutTimer = Timer.builder("checkout.duration")
    .description("Checkout processing duration")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);

checkoutTimer.record(() -> checkoutService.checkout(command));
~~~

Under the OTLP registry's default configuration, Timer is exported as a **Histogram** even when no percentile histogram is explicitly configured. An OTLP Histogram aggregates multiple observations into a data point containing fields such as:

- **count**: total number of observations.
- **sum**: total duration of the observations.
- **min/max**: optional fields; export availability depends on temporality and implementation.
- **bucket counts**: number of observations falling into each interval, if the histogram has buckets.

For Timer, sum is the total measured duration expressed in the registry's time unit. Buckets allow the backend to compute percentiles or the percentage of requests below a threshold.

### When Does Timer Become Summary?

If only client-side percentiles are configured via **publishPercentiles(...)**, the OTLP registry may export a **Summary** containing pre-computed quantiles. Example:

~~~java
Timer.builder("checkout.duration")
    .publishPercentiles(0.50, 0.90, 0.99)
    .register(registry);
~~~

Summary contains quantiles computed on the application side. According to OTLP documentation, Summary is a legacy compatibility type and is not recommended for new applications; Summary also lacks min/max fields like Histogram. Micrometer therefore prioritizes exporting Timer as a Histogram.

If both publishPercentiles and one of the histogram options such as publishPercentileHistogram or serviceLevelObjectives are configured, Histogram takes precedence and pre-computed percentiles are not exported as a separate Summary. [Histogram/Summary selection details](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html)

## 6. DistributionSummary Maps to Histogram or Summary

DistributionSummary measures the distribution of a non-duration numeric quantity, such as payload size, number of records in a batch, or processed data volume.

~~~java
DistributionSummary payloadSize = DistributionSummary
    .builder("message.payload.size")
    .description("Size of processed payload")
    .baseUnit("bytes")
    .publishPercentileHistogram()
    .serviceLevelObjectives(1_024, 16_384, 65_536)
    .register(registry);

payloadSize.record(payload.length);
~~~

The OTLP registry typically exports DistributionSummary as a Histogram. The data point contains count, sum, and bucket counts if a histogram is configured. In the example above:

- count indicates how many payloads were recorded.
- sum indicates the total payload size observed.
- bucket counts indicate the number of payloads falling into each size range.
- unit is **bytes**, helping the backend and readers interpret the quantity accurately.

If only client-side percentiles are configured via publishPercentiles, DistributionSummary may be exported as Summary. If a histogram or SLO is configured, Histogram takes precedence.

Do not use the same metric name for two quantities with different units or meanings. For example, message.payload.size measuring bytes should not share a name with message count. In OTLP, data point type and unit are identifying properties of a metric stream; type or unit conflicts can cause semantic errors at the backend.

## 7. Standard Histogram and ExponentialHistogram

OTLP supports two main histogram styles:

- **Histogram** uses explicit bucket boundaries.
- **ExponentialHistogram** uses buckets following an exponential growth formula, suited for data with wide dynamic ranges needing compact representation.

Micrometer's OTLP registry can choose between explicit bucket Histogram and ExponentialHistogram when percentile histograms are enabled. The **histogramFlavor** or **histogramFlavorPerMeter** configuration determines which type is used. For ExponentialHistogram, the registry supports scale and bucket count limits to control resolution as well as data size.

Several important rules:

- Custom SLO boundaries require explicit bucket Histogram.
- ExponentialHistogram does not support custom SLO boundaries in this manner.
- **maxScale** caps the maximum scale of ExponentialHistogram.
- **maxBuckets** caps the number of buckets of ExponentialHistogram; can be overridden per meter with maxBucketsPerMeter.
- Histograms with the max field are only supported by Micrometer under delta aggregation temporality because cumulative max tends to stabilize and becomes less useful when accumulated over the application's lifetime.

Example SLO configuration for Timer:

~~~java
Timer.builder("http.server.request.duration")
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);
~~~

When SLO boundaries are present, the registry uses explicit bucket Histogram to preserve the exact declared thresholds. When custom SLO thresholds are unnecessary and a histogram capable of representing a wide value range is needed, ExponentialHistogram can be an appropriate choice.

## 8. Aggregation Temporality: Cumulative and Delta

Aggregation temporality determines how a Sum or Histogram describes data over time intervals.

| Temporality | Meaning | Mental model |
|---|---|---|
| Cumulative | Value accumulated from series start time | Each export reports the total since start time |
| Delta | Value belonging only to the interval between two consecutive exports | Each export reports the increment in the past interval |

With cumulative, two consecutive exports cover overlapping time intervals because the later one includes prior observations. With delta, consecutive time intervals do not overlap; after exporting, the accumulator resets for the next interval.

OpenTelemetry uses start timestamp and end timestamp to interpret data intervals. The start timestamp helps recognize a continuous data series and aids restart handling. Temporality affects how backends compute rates, handle gaps, and merge series. [OpenTelemetry Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)

Micrometer's OTLP registry allows selecting **cumulative** or **delta** via the aggregationTemporality setting. The current default is cumulative. Choose based on backend ingestion support and operational requirements; do not mix cumulative and delta data in the same metric stream if the backend lacks an appropriate conversion mechanism.

## 9. Resource Attributes and Meter Tags

OTLP distinguishes Resource attributes from individual data point attributes.

| Component | Role | Example |
|---|---|---|
| Resource attributes | Describe the service or process emitting metrics | service.name, deployment.environment, service.instance.id |
| Meter tags | Classify the meter's data series | route, method, result, region |
| Instrumentation Scope | Describe the library/scope creating the metric | Instrumentation library name and version |
| Metric metadata | Describe the quantity | Name, description, unit, and data point type |

For example, a Counter with tag result=success and Resource service.name=order-service will be distinguished from the result=failure series within the same service, while also distinguishable from a metric of the same name from another service.

Micrometer's OTLP registry adds several Resource attributes by default, such as telemetry.sdk.name=io.micrometer, telemetry.sdk.language=java, the Micrometer version, and service.name=unknown_service. You can configure Resource attributes via OtlpConfig or the OTEL_RESOURCE_ATTRIBUTES and OTEL_SERVICE_NAME environment variables. OTEL_SERVICE_NAME takes precedence when setting service.name.

Do not put request IDs, user IDs, order IDs, or exception messages into tags. These values generate many attribute combinations and inflate cardinality. If you need to link metrics to a specific trace, consider **exemplars** instead of turning trace IDs into tags.

## 10. Configuring the OTLP Registry in Spring Boot

Add the OTLP registry dependency to the application. If the project uses the Micrometer or Spring Boot BOM, no separate version declaration is needed for the dependency:

~~~gradle
implementation("io.micrometer:micrometer-registry-otlp")
~~~

Example OTLP HTTP endpoint configuration:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
        step: 30s
        aggregationTemporality: cumulative
        compressionMode: gzip
        resourceAttributes:
          service.name: order-service
          deployment.environment: production
~~~

Commonly used properties:

| Property | Meaning | Default in Micrometer OTLP |
|---|---|---|
| url | Endpoint receiving metrics | localhost:4318/v1/metrics |
| step | Publish interval | 1 minute |
| aggregationTemporality | Cumulative or delta | cumulative |
| compressionMode | Payload compression | none |
| batchSize | Maximum meters per payload | 10,000 |
| headers | Headers sent alongside, e.g., auth credentials | From config or environment variables |
| resourceAttributes | Shared attributes for Resource | Has Micrometer default values |

Environment variables such as OTEL_EXPORTER_OTLP_METRICS_ENDPOINT, OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE, OTEL_METRIC_EXPORT_INTERVAL, and OTEL_RESOURCE_ATTRIBUTES may participate in configuration according to OtlpConfig rules. Exact property names and behavior must be cross-checked against the Micrometer version in use. [Micrometer OTLP configuration](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html)

OtlpMeterRegistry defaults to sending OTLP protobuf payloads over HTTP. You can swap HttpSender or provide a custom OtlpMetricsSender. Micrometer currently does not ship a built-in gRPC implementation of OtlpMetricsSender; if the system requires a gRPC sender, integrate an appropriate implementation.

## 11. Exemplars Linking Metrics to Traces

An exemplar is metadata attached to a metric observation referencing external data, typically trace ID and span ID. Exemplars are not tags/attributes of the time series and therefore do not create a new cardinality combination.

Micrometer OTLP supports exemplars for Counter, Timer, and DistributionSummary. To enable them, provide an ExemplarContextProvider to OtlpMeterRegistry:

~~~java
OtlpConfig config = OtlpConfig.DEFAULT;

ExemplarContextProvider contextProvider =
    new TracingExemplarContextProvider();

OtlpMeterRegistry registry = OtlpMeterRegistry.builder(config)
    .exemplarContextProvider(contextProvider)
    .build();
~~~

The provider is responsible for retrieving the current trace context and supplying traceId, spanId, and required attributes. If there is no active span or the span is not sampled, the provider may omit creating an exemplar. Exemplars let operators jump from a metric chart to the trace of a specific observation without putting trace IDs into tags. [Micrometer OTLP Exemplars](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html)

## 12. Verifying Mapping at the OTLP Receiver

Testing with SimpleMeterRegistry only confirms in-memory meter recording logic; it does not verify OTLP payloads. When verifying mapping, run a real OtlpMeterRegistry or an integration environment with an OpenTelemetry Collector.

You can follow these steps:

1. Start a Collector or backend receiving OTLP HTTP.
2. Configure the /v1/metrics endpoint and explicit Resource attributes.
3. Create one Counter, one Gauge, one Timer, and one DistributionSummary with distinct names.
4. Record sample values into each meter.
5. Wait at least one publish interval or trigger publishing according to the registry's capabilities.
6. Inspect the payload or data downstream of the Collector to confirm data point type, unit, attributes, timestamps, and temporality.
7. Enable histograms or SLOs for Timer/DistributionSummary and verify actual buckets.
8. Try both cumulative and delta in a test environment to ensure the backend interprets intervals properly.

Expected verification table:

| Test meter | Expected OTLP type | Fields to verify |
|---|---|---|
| Counter | Sum, monotonic | value, temporality, start/end timestamp, attributes |
| Gauge | Gauge | sampled value, timestamp, attributes |
| Default Timer | Histogram | count, sum, time unit, buckets if present |
| Timer with publishPercentiles only | Summary | quantile, count, sum |
| Default DistributionSummary | Histogram | count, sum, quantity unit, buckets if present |
| DistributionSummary with SLO | Explicit bucket Histogram | boundaries and bucket counts |

Do not check only the metric name. A metric with the right name but wrong unit, data point type, or temporality can still be rejected or misinterpreted by the backend. OpenTelemetry treats data point type, unit, and certain intrinsic properties as part of a metric stream's identity. [OpenTelemetry Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming Counter is exported as OTLP Gauge | Loses monotonic and reset semantics | Use monotonic Sum mapping |
| Assuming Timer is always Summary | Misunderstands histogram and bucket data | Check percentile/histogram configuration |
| Enabling only publishPercentiles and expecting multi-instance aggregation at backend | Application-side percentiles cannot be summed/merged accurately | Use histograms for backend aggregation |
| Using SLOs with ExponentialHistogram | Missing buckets at exact custom boundaries | Use explicit bucket Histogram |
| Using the same metric name with different units or types | Creates semantic conflict | Keep metric name, type, and unit consistent |
| Mixing cumulative and delta in the same series | Backend computes wrong rates or totals | Choose a suitable temporality and keep it consistent |
| Putting trace ID in tags | Cardinality grows per request | Use exemplars when linking traces |
| Not configuring service.name | Hard to distinguish metric sources | Set Resource attribute or OTEL_SERVICE_NAME |
| Testing meters only in SimpleMeterRegistry | Misses serialization or exporter errors | Run integration tests with Collector/backend |

## 14. Implementation Checklist

- [ ] Added micrometer-registry-otlp dependency with version synchronized via BOM.
- [ ] Configured OTLP HTTP endpoint or custom sender.
- [ ] Understood Counter maps to monotonic Sum.
- [ ] Understood Gauge is a sampled value, not a cumulative total.
- [ ] Determined whether Timer/DistributionSummary exports Histogram or Summary.
- [ ] Chose explicit Histogram or ExponentialHistogram based on requirements.
- [ ] Configured units and Resource attributes, especially service.name.
- [ ] Chose cumulative or delta temporality according to backend.
- [ ] Bounded cardinality of meter tags.
- [ ] Considered exemplars instead of trace IDs in tags.
- [ ] Inspected payload or data at OTLP Collector/backend.
- [ ] Verified step export behavior and connection errors in a test environment.

Micrometer converts meters to OTLP based on the semantics of each measurement type: Counter to monotonic Sum, Gauge to sampled value, Timer and DistributionSummary to Histogram or Summary depending on configuration. Resource, attributes, unit, and temporality govern how the backend identifies and interprets the metric stream. Verify payloads at the Collector, keep types and units consistent, choose temporality deliberately, and control tags so OTLP data can be aggregated and queried accurately.

## References

- [Micrometer OTLP Registry](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html)
- [OpenTelemetry Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
- [OpenTelemetry Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/)
