# Design Data Size Measurement with DistributionSummary

In this hands-on exercise, you will instrument an upload flow to measure the distribution of payload sizes using Micrometer DistributionSummary. The results need to show how many payloads were accepted, total observed size, average size, maximum value within the statistics window, and distribution across size thresholds.

DistributionSummary is suitable when recording the distribution of a non-time numeric quantity, such as request size, file size, number of items in a batch, or bytes processed. Timer is for durations; Counter only counts occurrences or total increments. In this exercise, each upload records one size sample into DistributionSummary.

## 1. Expected Outcomes

After this exercise, you will be able to:

- Precisely identify the quantity and boundary to measure.
- Distinguish DistributionSummary from Timer and Counter.
- Create a meter with a clear name, description, base unit, and tags.
- Configure histograms and SLO boundaries in bytes.
- Record payload size exactly once at the chosen boundary.
- Test count, total amount, max, and invalid input data.
- Read data exported to Prometheus and write queries for average/p95.
- Control cardinality using tags with a bounded set of values.

*Suggested duration: 60–90 minutes.*

## 2. Context and Business Requirements

A service receives files from a web application and partners. The operations team wants to know:

1. What size range do accepted files typically fall into?
2. Have average and p95 payload sizes increased after a release?
3. How many payloads exceed the 1 MiB threshold?
4. Do web and partner upload flows have different size distributions?

We choose the following metric contract:

| Attribute | Value |
| --- | --- |
| Meter name | app.upload.payload.size |
| Meter type | DistributionSummary |
| Base unit | bytes |
| Each sample | Size of one accepted payload |
| Fixed tag | operation=upload |
| Optional tag | channel=web or channel=partner |
| Histogram/SLO boundaries | 1 KiB, 10 KiB, 100 KiB, 1 MiB |

In this exercise, the measurement is recorded after the payload passes basic input validation and is accepted into the upload use case. It reflects accepted payload size, even if the downstream storage step fails. If the product needs separate statistics for successfully stored size, create a metric with its own semantics and only record it after storage confirms success.

### Identify Exactly Which Bytes Are Measured

Before writing code, lock down the boundary:

- `byte[]` containing the body received by the application: measure `payload.length`.
- `String.length()`: measures UTF-16 code units in the string, not UTF-8 byte count.
- Multipart file: `MultipartFile.getSize()` measures the file part size, excluding full multipart boundaries and headers.
- HTTP body with content encoding: decide whether to measure bytes on the wire or bytes after decompression.
- Streaming body: sum the actual bytes read and record one sample when the stream completes.

Do not mix different measurement methods under the same metric name. For example, decompressed file size and wire body size are two different quantities when compression is enabled.

## 3. Project Setup

The example uses Spring Boot and Micrometer. If the project already has Actuator, registry, and MeterRegistry configured, you can skip the corresponding dependency section.

Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.micrometer:micrometer-core")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Maven:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

`spring-boot-starter-actuator` provides Micrometer integration for Spring Boot applications. In tests, `SimpleMeterRegistry` belongs to Micrometer core and can be used to inspect data in memory. To export to Prometheus, include the Prometheus registry matching your Spring Boot/Micrometer line.

Do not set separate versions for Micrometer artifacts if the Spring Boot BOM already manages them.

## 4. Design the DistributionSummary

Create a dedicated class to record payload sizes:

~~~java
package com.example.upload.metrics;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.Objects;

@Component
public class UploadPayloadMetrics {

    private final DistributionSummary payloadSize;

    public UploadPayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary
            .builder("app.upload.payload.size")
            .description("Accepted upload payload size")
            .baseUnit("bytes")
            .tag("operation", "upload")
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                1_024,
                10_240,
                102_400,
                1_048_576
            )
            .register(registry);
    }

    public void record(byte[] payload) {
        Objects.requireNonNull(payload, "payload must not be null");
        recordBytes(payload.length);
    }

    public void recordBytes(long sizeInBytes) {
        if (sizeInBytes < 0) {
            throw new IllegalArgumentException(
                "Payload size must not be negative"
            );
        }

        payloadSize.record(sizeInBytes);
    }
}
~~~

Configuration explanation:

- `app.upload.payload.size` describes the measured quantity, containing no specific file ID.
- `description` explains the semantics so operators understand what each sample represents.
- `baseUnit("bytes")` declares the data unit.
- `operation=upload` is a fixed tag with a single bounded value.
- `publishPercentileHistogram()` requests histograms suitable for supporting registries.
- `serviceLevelObjectives(...)` adds important boundaries for operational needs.
- `register(registry)` retrieves the meter from the registry; calls with the same name and tags in the same registry share the meter identity.

`DistributionSummary.record(double)` accepts a numeric value. The wrapper class checks for negative numbers before calling Micrometer so bad data is not silently ignored. A size of 0 can still be a valid sample, such as an accepted empty payload.

## 5. Why Use DistributionSummary?

| Instrument | Suitable quantity | Example |
| --- | --- | --- |
| Counter | Event counts or monotonically increasing totals | Number of accepted uploads |
| Timer | Duration of an operation | Time to store a file |
| DistributionSummary | Distribution of numeric values | Payload size in bytes |
| Gauge | State at read time | Number of active uploads |

DistributionSummary provides statistics such as count, total amount, and max; distribution configuration can add histograms or percentiles depending on the registry. For payload size:

- `count()` is the number of recorded payloads.
- `totalAmount()` is the sum of sizes of recorded payloads.
- `max()` is the maximum size within the statistics window maintained by the implementation.
- Average can be calculated as `totalAmount / count` when count is greater than 0.

`max()` should not be interpreted as an all-time maximum. Some registries/implementations maintain max over a time window; after the window expires, max may decrease or return to 0.

## 6. Wire Measurement into the Upload Use Case

The business layer calls the metrics component at the agreed-upon boundary:

~~~java
package com.example.upload;

import com.example.upload.metrics.UploadPayloadMetrics;
import org.springframework.stereotype.Service;

import java.util.Objects;

@Service
public class UploadService {

    private static final int MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

    private final UploadPayloadMetrics payloadMetrics;
    private final ObjectStorage storage;

    public UploadService(
        UploadPayloadMetrics payloadMetrics,
        ObjectStorage storage
    ) {
        this.payloadMetrics = payloadMetrics;
        this.storage = storage;
    }

    public UploadReceipt upload(byte[] payload) {
        Objects.requireNonNull(payload, "payload must not be null");

        if (payload.length > MAX_UPLOAD_BYTES) {
            throw new UploadTooLargeException();
        }

        // Record one sample after the payload is accepted.
        payloadMetrics.record(payload);

        // Storage may fail; this metric still describes the accepted payload.
        return storage.store(payload);
    }
}
~~~

`ObjectStorage`, `UploadReceipt`, and `UploadTooLargeException` are illustrative application types. In a real project, replace them with your existing storage abstraction and exceptions.

Do not record samples in both the controller and the service for the same payload. If both places call `record`, a single file will be counted twice. Pick one owner for the measurement boundary, usually the use case service because it knows exactly which payload was accepted.

If you want to measure successfully stored upload size, move the metrics call after `storage.store(payload)` or create another meter whose name clearly reflects `stored`. Do not silently change the semantics of the existing meter.

## 7. Test with SimpleMeterRegistry

Tests verify sample count, total size, and max:

~~~java
package com.example.upload.metrics;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;

class UploadPayloadMetricsTest {

    @Test
    void recordsPayloadSizeDistribution() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        UploadPayloadMetrics metrics = new UploadPayloadMetrics(registry);

        metrics.recordBytes(512);
        metrics.recordBytes(1_024);
        metrics.recordBytes(2_048);

        DistributionSummary summary = registry
            .find("app.upload.payload.size")
            .tag("operation", "upload")
            .summary();

        assertThat(summary).isNotNull();
        assertThat(summary.count()).isEqualTo(3);
        assertThat(summary.totalAmount()).isEqualTo(3_584);
        assertThat(summary.max()).isEqualTo(2_048);

        registry.close();
    }

    @Test
    void rejectsNegativePayloadSize() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        UploadPayloadMetrics metrics = new UploadPayloadMetrics(registry);

        assertThatIllegalArgumentException()
            .isThrownBy(() -> metrics.recordBytes(-1));

        DistributionSummary summary = registry
            .find("app.upload.payload.size")
            .tag("operation", "upload")
            .summary();

        assertThat(summary.count()).isZero();
        registry.close();
    }

    @Test
    void acceptsAnEmptyPayloadAsAZeroByteSample() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        UploadPayloadMetrics metrics = new UploadPayloadMetrics(registry);

        metrics.record(new byte[0]);

        DistributionSummary summary = registry
            .find("app.upload.payload.size")
            .tag("operation", "upload")
            .summary();

        assertThat(summary.count()).isEqualTo(1);
        assertThat(summary.totalAmount()).isZero();
        registry.close();
    }
}
~~~

Each test uses a fresh registry so state is not shared across tests. `SimpleMeterRegistry` is suitable for verifying basic aggregation; it does not replace testing Prometheus naming conventions or histogram exposition.

### Testing at the Service Boundary

In addition to testing the metrics component, `UploadService` tests should verify:

- Valid payloads record exactly one sample.
- Oversized payloads are rejected before recording a sample according to the exercise contract.
- Storage failures preserve the "payload accepted" semantics.
- A single request is not recorded in both the controller and service.
- Empty payloads are handled according to the defined business policy.

You can inject `SimpleMeterRegistry` into the service test, call upload, and verify `count()`. For storage, use a fake or mock to deterministically simulate success and failure.

## 8. Add the Channel Dimension While Keeping Cardinality Low

If you need to compare web and partner upload sources, you can add a `channel` tag. Values must be normalized into a bounded set:

~~~java
public enum UploadChannel {
    WEB("web"),
    PARTNER("partner");

    private final String metricValue;

    UploadChannel(String metricValue) {
        this.metricValue = metricValue;
    }

    public String metricValue() {
        return metricValue;
    }
}
~~~

You can create a `DistributionSummary` per channel when initializing the component:

~~~java
private final Map<UploadChannel, DistributionSummary> summaries;

public UploadPayloadMetrics(MeterRegistry registry) {
    EnumMap<UploadChannel, DistributionSummary> byChannel =
        new EnumMap<>(UploadChannel.class);

    for (UploadChannel channel : UploadChannel.values()) {
        DistributionSummary summary = DistributionSummary
            .builder("app.upload.payload.size")
            .description("Accepted upload payload size")
            .baseUnit("bytes")
            .tag("operation", "upload")
            .tag("channel", channel.metricValue())
            .publishPercentileHistogram()
            .serviceLevelObjectives(1_024, 10_240, 102_400, 1_048_576)
            .register(registry);

        byChannel.put(channel, summary);
    }

    this.summaries = Map.copyOf(byChannel);
}

public void record(long sizeInBytes, UploadChannel channel) {
    if (sizeInBytes < 0) {
        throw new IllegalArgumentException("size must not be negative");
    }
    summaries.get(Objects.requireNonNull(channel)).record(sizeInBytes);
}
~~~

This snippet is an extension replacing the single `payloadSize` field in the earlier example. Add imports for `EnumMap`, `Map`, and `Objects`. Creating meters from an enum pre-limits the number of tag values.

Do not use the following values as tags:

- File names or object keys.
- User ID, tenant ID, or customer ID.
- Request ID, trace ID, or UUID.
- Full URL or exception messages.

These values can differ per request and cause cardinality to grow with traffic volume. If you need to investigate a specific file, use logs or traces with correlation IDs according to security policies.

## 9. Verify Prometheus Exposition

To view histograms in Prometheus, the registry must support histograms and the meter must be configured to publish histograms or SLO boundaries. The configuration in this exercise already calls `publishPercentileHistogram()` and `serviceLevelObjectives(...)`.

In Spring Boot, enable the Prometheus endpoint per your application configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

The `micrometer-registry-prometheus` dependency must be on the runtime classpath and have its version managed by the BOM in use. The endpoint must be secured appropriately for the deployment environment. When the application is running, visit:

~~~text
GET /actuator/prometheus
~~~

With the canonical meter `app.upload.payload.size` and base unit `bytes`, Prometheus exposition typically contains corresponding series such as:

~~~text
app_upload_payload_size_bytes_count
app_upload_payload_size_bytes_sum
app_upload_payload_size_bytes_bucket
~~~

Exact names and series sets depend on the registry version, NamingConvention, and histogram configuration. Inspect the actual endpoint rather than assuming suffixes always match the example.

## 10. Write PromQL to Read Size Distribution

The queries below assume the metric is exported using the illustrative names from the previous section.

### Payloads per Second

~~~promql
sum(rate(app_upload_payload_size_bytes_count[5m]))
~~~

The query uses the DistributionSummary's count to compute the rate of recorded payloads.

### Average Size in Bytes

~~~promql
sum(rate(app_upload_payload_size_bytes_sum[5m]))
/
sum(rate(app_upload_payload_size_bytes_count[5m]))
~~~

This is the total byte rate divided by the sample rate over the same window. Handle the case with zero samples to avoid empty results or NaN in dashboards.

### p95 Payload Size

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_upload_payload_size_bytes_bucket[5m])
  )
)
~~~

The histogram is aggregated before computing the quantile. If you have a `channel` tag, you can preserve that dimension:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, channel) (
    rate(app_upload_payload_size_bytes_bucket[5m])
  )
)
~~~

Do not compute p95 per instance and average them to derive a service-wide p95. Histogram buckets allow aggregating observations before computing quantiles.

### Percentage of Payloads Not Exceeding 1 MiB

If the 1 MiB bucket is exported via SLO boundaries, use the exact `le` value shown in the exposition. The example below assumes the registry exports the `le` value as `1048576`:

~~~promql
sum(rate(app_upload_payload_size_bytes_bucket{le="1048576"}[5m]))
/
sum(rate(app_upload_payload_size_bytes_count[5m]))
~~~

The query yields the ratio of samples whose size does not exceed 1 MiB within the window. Verify that the bucket is actually exported and that the `le` label has the expected value.

## 11. Extension Practice

After finishing the basics, make the following changes:

### Exercise A — Compare Two Channels

Add the `channel` tag accepting only `web` or `partner`. Send a different set of payloads through each channel and verify:

- There are exactly two meter identities by channel.
- Each channel's count matches the number of payloads.
- p95 per channel is calculated from its corresponding histogram.
- No tags containing user IDs or file names are exported.

### Exercise B — Distinguish Received Bytes and Stored Bytes

Create two metrics with clear semantics:

- `app.upload.payload.received.size`: payload has been accepted.
- `app.upload.payload.stored.size`: payload was successfully stored.

Simulate a storage failure and verify that the counts of the two metrics differ properly according to the contract. Do not record the same metric name for two different states.

### Exercise C — Measure Streaming Payloads

If uploads are read as a stream, there is no need to buffer all data into a single `byte[]` just to measure it. Sum the `readableByteCount` of each chunk and record one sample when the stream completes.

The design needs to explicitly handle:

- Complete: record one sample of the total size.
- Error: decide whether to record a separate metric for bytes received before the error.
- Cancel: do not record as a completed upload if semantics require completion.
- Duplicate terminal signal: guarantee the sample is recorded only once.

Do not record one sample per chunk into the same metric if the goal is the size of the entire payload; doing so turns the payload distribution into a chunk distribution.

### Exercise D — Choose SLO Boundaries Based on Product Needs

Replace the example thresholds with real system thresholds. Explain why a 1 MiB bucket or another threshold is needed, and test the query for the ratio of payloads below that threshold.

## 12. Common Mistakes to Avoid

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using `String.length()` as byte size | Measures character units instead of bytes | Measure from byte array or byte stream |
| Using Timer for payload size | Wrong semantics and unit | Use DistributionSummary |
| Recording in both controller and service | A single payload is counted twice | Pick one measurement owner |
| Using file name as tag | Cardinality grows with file count | Use logs/traces for identifiers |
| Changing base unit without converting values | Wrong data scale | Convert both inputs and contract |
| Enabling only client-side percentiles | Cannot accurately aggregate percentiles across instances | Use histogram buckets when service-level quantiles are needed |
| Not configuring histogram/SLO | Missing appropriate buckets for p95 or threshold ratios | Enable histograms and choose boundaries |
| Recording one sample per chunk | Measures chunk size instead of payload size | Sum bytes and record once on completion |
| Recording metrics after every retry | One payload may be counted multiple times | Define logical upload vs. attempt semantics |

## 13. Completion Criteria

- [ ] Metric `app.upload.payload.size` exists using DistributionSummary.
- [ ] Meter has a description and `bytes` base unit.
- [ ] Appropriate histogram/SLO boundaries are present.
- [ ] Valid payloads record exactly one sample at the chosen boundary.
- [ ] Negative payloads are rejected before recording.
- [ ] Tests verify count, total amount, and max.
- [ ] Empty payloads are handled according to the chosen policy.
- [ ] Tags contain only low-cardinality values.
- [ ] Prometheus exposition contains count, sum, and bucket series when supported by the registry.
- [ ] Queries exist to calculate average and p95 from histograms.
- [ ] The same payload is not recorded twice across multiple layers.

## 14. Self-Check Questions

1. Why is DistributionSummary more suitable than Timer for measuring payload size?
2. Which two different questions do `count()` and `totalAmount()` answer?
3. Why is `String.length()` not a reliable way to measure byte count?
4. What happens if `fileName` is added as a tag?
5. Why must histogram buckets be aggregated before computing service-wide p95?
6. If storage fails, should the "payload received" metric still be recorded? Answer according to the chosen measurement contract.
7. For a stream cancelled after reading part of a payload, should a sample be recorded into the completed metric?

A useful size measurement starts with a clear definition of which bytes are counted and when a payload is considered accepted. DistributionSummary records each size as a sample, providing count, total amount, and a distribution to track average, p95, or threshold ratios. When combined with a base unit, histogram boundaries, bounded tags, and tests at the exact measurement boundary, the data can be used to compare upload loads across instances and releases without distorting semantics or growing cardinality out of control.
