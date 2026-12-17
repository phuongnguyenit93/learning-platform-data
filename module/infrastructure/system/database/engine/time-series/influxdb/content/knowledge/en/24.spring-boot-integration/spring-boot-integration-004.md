# Designing a Batch Sensor Data Write Service

> **Chapter:** Spring Boot Integration  
> **Scope:** Designing a Spring Boot service that receives readings from multiple sensors and writes them in batches to InfluxDB 2.x/InfluxDB Cloud (TSM). The focus is on the Java client's asynchronous WriteApi, batch/retry configuration, measurement-tag-field-time schema, Spring bean lifecycle, backpressure, and data durability across application restarts. Examples use Java 17+ and InfluxDB Java client 2.x.

## 1. Learning Objectives

After this lesson, learners can:

1. Design the ingestion, validation, mapping, and write flow for multiple readings in a Spring Boot service.
2. Distinguish batches grouped by the application API from internal batches in the InfluxDB Java client.
3. Configure a shared InfluxDBClient and WriteApi in the Spring application context.
4. Select batch size, flush interval, jitter, retry interval, retry buffer, and input batch limits.
5. Choose stable measurement, tags, fields, and timestamps for sensor data.
6. Understand asynchronous write semantics: calls return before the server confirms persistence.
7. Observe WriteSuccessEvent, WriteRetriableErrorEvent, WriteErrorEvent, and BackpressureEvent.
8. Flush and close WriteApi in the proper order during Spring Boot shutdown.
9. Choose among async WriteApi, blocking writes, and durable message queues based on data-loss requirements.
10. Test the batch writer, handle retries/idempotency, and operate the service safely.

## 2. Choosing the Right InfluxDB Client and Example Scope

This lesson uses **InfluxDB OSS 2.x or InfluxDB Cloud (TSM)** with the Java client `com.influxdb:influxdb-client-java`. This client provides InfluxDBClient, WriteApi, WriteApiBlocking, and WriteOptions for buckets/organizations.

| Server | Appropriate Client | Configuration Namespace |
|---|---|---|
| InfluxDB 1.x native | `org.influxdb:influxdb-java` | URL, username/password, database, retention policy |
| InfluxDB 2.x / Cloud TSM | `com.influxdb:influxdb-client-java` | URL, token, organization, bucket |
| InfluxDB 3 Core/Enterprise | `com.influxdb:influxdb3-java` | Host, database token, database |

Do not use the v2 Java client API as if InfluxDB 3 had buckets and organizations. If your system runs InfluxDB 3, choose the v3 client and design the write path around the v3 API.

### 2.1. Java and Spring Boot Versions

Java client 2.x version `8.0.0` requires JDK 17 or higher. The examples in this lesson use the core artifact `influxdb-client-java` directly and declare Spring beans explicitly; this avoids depending on the optional Spring integration module.

If using the additional artifact `com.influxdb:influxdb-client-java-spring`:

- Client 8.0.0 moved the Spring module to Spring Boot 4.x.
- Earlier 7.x releases were built against Spring Boot 3.x; check the release notes of the exact version before combining dependencies.

Do not upgrade the Spring module alone to 8.0.0 in a Boot 3.x application without verifying compatibility. If only batch writing is needed, the core Java client and manual bean configuration suffice.

### 2.2. Maven Dependencies

~~~xml
<dependencies>
    <dependency>
        <groupId>com.influxdb</groupId>
        <artifactId>influxdb-client-java</artifactId>
        <version>8.0.0</version>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
</dependencies>
~~~

If using Spring Boot parent/BOM, let the BOM manage the versions of Spring starters. Pin the InfluxDB client version in the project's dependency management and upgrade according to release notes; avoid having multiple client versions appear in the dependency tree.

Gradle:

~~~kotlin
dependencies {
    implementation("com.influxdb:influxdb-client-java:8.0.0")
    implementation("org.springframework.boot:spring-boot-starter-validation")
}
~~~

## 3. Architecture of a Batch Sensor Write Service

A typical ingestion service follows these steps:

1. Receive readings from REST, an MQTT consumer, or a message broker.
2. Validate sensor identity, timestamp, measurement units, and value bounds.
3. Map DTOs to InfluxDB Points with measurement, tags, fields, and timestamp.
4. Submit Points to the singleton WriteApi.
5. WriteApi groups multiple points into batches and sends them in the background based on batch size or flush interval.
6. Observe write events, errors, retries, and backpressure.

~~~mermaid
flowchart LR
    A["Sensors / Gateway"] --> B["Spring REST or Message Consumer"]
    B --> C["Validate readings"]
    C --> D["Map to InfluxDB Point"]
    D --> E["Singleton WriteApi"]
    E --> F["Client batch buffer"]
    F --> G["HTTP write batch"]
    G --> H["InfluxDB 2.x bucket"]
    E --> I["Write events / metrics"]
    I --> J["Logs and alerts"]
~~~

Key point: API batching and client batching are two separate layers. One request might contain 300 readings, yet WriteApi can still wait for readings from the next request until `batchSize` is reached or `flushInterval` expires. Conversely, one large request can be split into multiple internal batches.

## 4. Two Ways to Batch

### 4.1. Application-Layer Batching

An API can accept a list of readings:

~~~json
[
  {
    "site": "plant-a",
    "sensorId": "s-17",
    "observedAt": "2026-12-07T08:00:00Z",
    "temperatureC": 28.4,
    "humidityPct": 62.1
  },
  {
    "site": "plant-a",
    "sensorId": "s-18",
    "observedAt": "2026-12-07T08:00:00Z",
    "temperatureC": 27.9,
    "humidityPct": 63.0
  }
]
~~~

The application validates the entire list, converts items into Points, and submits them at once to WriteApi. Cap the request size to prevent a single oversized HTTP request from consuming excessive heap or inflating validation latency.

### 4.2. Batching Inside WriteApi

WriteApi is asynchronous, non-blocking, and uses background threads. Each call to `writePoint()` or `writePoints()` feeds data into the client's pipeline; WriteOptions determines when the buffer is sent.

Common triggers:

- Reaching `batchSize` points.
- Reaching `flushInterval` in milliseconds.
- The application explicitly calling `flush()`.
- The application closing WriteApi during shutdown.

WriteApi is designed to be used as an application-wide singleton. Never create a new WriteApi per HTTP request or per sensor reading.

### 4.3. Which Approach to Choose?

| Scenario | Design |
|---|---|
| Gateway sends 100–500 readings per request | Validate the request batch, then submit points to the singleton WriteApi |
| Each sensor continuously sends small requests | Submit each Point to WriteApi; the client batches in the background |
| Consumer reads Kafka/RabbitMQ in batches | Read a batch of messages, write synchronously in a batch or acknowledge only after write confirmation |
| Data must not be lost on process restart | Durable broker/outbox ahead of InfluxDB; do not rely solely on WriteApi's in-memory buffer |
| Low traffic needing immediate error feedback on the caller thread | WriteApiBlocking or synchronous API is appropriate |

Do not build a second in-memory queue if WriteApi batching already satisfies the requirements. If you do build a custom queue, you must enforce size limits, a queue-full policy, shutdown draining, and handling for InfluxDB outages.

## 5. Designing the Schema for Sensor Readings

Example schema:

| Component | Value | Reason |
|---|---|---|
| Measurement | `sensor_reading` | Groups readings of the same type |
| Tag `site` | `plant-a` | Filter by plant/area |
| Tag `sensor_id` | `s-17` | Filter or group by sensor |
| Field `temperature_c` | `28.4` | Temperature value |
| Field `humidity_pct` | `62.1` | Humidity value |
| Timestamp | Sensor observation time | Reflects measurement time, not server receipt time |

Corresponding Line Protocol:

~~~text
sensor_reading,site=plant-a,sensor_id=s-17 temperature_c=28.4,humidity_pct=62.1 1796630400000
~~~

The trailing timestamp uses millisecond precision. When writing via the API, specify the matching precision; if the timestamp is represented as an Instant on a Point, choose the appropriate WritePrecision.

### 5.1. Choosing Tags with Controlled Cardinality

Tags are dimensions used for filtering and grouping. Typical suitable tags include:

- site, building, line, room, or zone.
- sensor_id if the device count is a bounded inventory set.
- sensor_type or model if there is a finite set of values.

Avoid using request_id, event_uuid, raw timestamps, random values, or a unique value per reading as tags. Tags with continuously new values increase series cardinality.

### 5.2. Fields Are Measured Values

Fields contain measurements and state values:

- temperature_c: float.
- humidity_pct: float.
- battery_v: float.
- signal_strength_dbm: integer/float.
- alarm_state: boolean.

Keep a field's data type consistent within the same measurement. For example, `temperature_c` should not sometimes be a float and sometimes the string `"28.4"`; schema conflicts can cause writes to be rejected.

### 5.3. Timestamps Must Be Observation Time

If a gateway sends the sensor's timestamp, use that timestamp. Do not replace it with the time the API received the request if the goal is analyzing measurement time. Synchronize device/gateway clocks using NTP or an appropriate time-sync mechanism.

Choose the coarsest precision that preserves business accuracy:

| Sensor Resolution | Suggested WritePrecision |
|---|---|
| One measurement per second | S |
| Timestamps to milliseconds | MS |
| Timestamps to microseconds | US |
| Timestamps to nanoseconds | NS |

Do not send nanosecond timestamps if the sensor only provides milliseconds. Higher precision creates no real accuracy and can increase payload size.

### 5.4. Duplicate Points and Retries

InfluxDB identifies a point by measurement, tag set, and timestamp. If the same identity is written again:

- Matching field keys receive the new value.
- Different field keys are merged into the existing field set.

Therefore, retrying the same reading with a stable measurement/tag/timestamp can be idempotent for the corresponding fields. If a sensor can emit multiple distinct readings within the same millisecond, use a finer precision or a timestamp that genuinely distinguishes measurements; do not mechanically add a UUID tag because it inflates cardinality.

## 6. Externalizing Spring Boot Configuration

Do not hardcode URLs, tokens, organizations, or buckets in Java classes. Use application YAML and environment variables so the same binary runs in local, staging, and production.

~~~yaml
app:
  influx:
    url: ${INFLUX_URL:http://localhost:8086}
    token: ${INFLUX_TOKEN}
    org: ${INFLUX_ORG}
    bucket: ${INFLUX_BUCKET}
    batch-size: 1000
    flush-interval: 1s
    jitter-interval: 250ms
    retry-interval: 5s
    max-retries: 5
    max-retry-delay: 125s
    max-retry-time: 180s
    buffer-limit: 10000
    max-request-points: 500
~~~

Example values:

| Property | Value | Meaning |
|---|---:|---|
| url | localhost:8086 | InfluxDB 2.x base URL |
| token | from secret store | API token with write permission on the bucket |
| org | factory-ops | Organization |
| bucket | factory-raw | Target bucket |
| batch-size | 1000 | Max points in a client batch before flush |
| flush-interval | 1s | Max wait time before a batch is sent |
| jitter-interval | 250ms | Randomizes flush timing to avoid simultaneous flushes across instances |
| retry-interval | 5s | Base retry interval when server omits Retry-After |
| max-retries | 5 | Max retry attempts per client configuration |
| max-retry-delay | 125s | Upper cap on delay between retries |
| max-retry-time | 180s | Maximum total retry duration |
| buffer-limit | 10000 | Client retry buffer limit |
| max-request-points | 500 | Input batch cap for the application API |

These values are starting points for a lab and must be benchmarked against actual point sizes, throughput, network, and server latency. Do not assume batchSize 1000 is optimal for every system.

### 6.1. Environment Variables for Production

Shell example:

~~~bash
export INFLUX_URL="https://influx.example.internal:8086"
export INFLUX_TOKEN="token-from-secret-manager"
export INFLUX_ORG="factory-ops"
export INFLUX_BUCKET="factory-raw"
~~~

In Kubernetes, Docker Compose, or cloud platforms, load tokens from the platform's secret mechanism. Never commit tokens to Git, pass them in image build arguments, or write tokens into application logs.

## 7. Binding Configuration and Creating InfluxDB Beans

Spring Boot should bind the InfluxDB configuration group into a validated type. This catches missing URL, token, organization, bucket, or invalid batch sizes at startup rather than waiting until a sensor sends data.

### 7.1. Configuration Properties

~~~java
import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
    @NotBlank String url,
    @NotBlank String token,
    @NotBlank String org,
    @NotBlank String bucket,
    @Min(1) int batchSize,
    @NotNull Duration flushInterval,
    @NotNull Duration jitterInterval,
    @NotNull Duration retryInterval,
    @Min(0) int maxRetries,
    @NotNull Duration maxRetryDelay,
    @NotNull Duration maxRetryTime,
    @Min(1) int bufferLimit,
    @Min(1) int maxRequestPoints
) {
    public InfluxProperties {
        if (flushInterval != null
            && (flushInterval.isZero() || flushInterval.isNegative())) {
            throw new IllegalArgumentException("flushInterval must be positive");
        }
        if (jitterInterval != null && jitterInterval.isNegative()) {
            throw new IllegalArgumentException("jitterInterval must not be negative");
        }
        if (retryInterval != null
            && (retryInterval.isZero() || retryInterval.isNegative())) {
            throw new IllegalArgumentException("retryInterval must be positive");
        }
        if (maxRetryDelay != null
            && (maxRetryDelay.isZero() || maxRetryDelay.isNegative())) {
            throw new IllegalArgumentException("maxRetryDelay must be positive");
        }
        if (maxRetryTime != null
            && (maxRetryTime.isZero() || maxRetryTime.isNegative())) {
            throw new IllegalArgumentException("maxRetryTime must be positive");
        }
    }

    public int flushIntervalMillis() {
        return Math.toIntExact(flushInterval.toMillis());
    }

    public int jitterIntervalMillis() {
        return Math.toIntExact(jitterInterval.toMillis());
    }

    public int retryIntervalMillis() {
        return Math.toIntExact(retryInterval.toMillis());
    }

    public int maxRetryDelayMillis() {
        return Math.toIntExact(maxRetryDelay.toMillis());
    }

    public int maxRetryTimeMillis() {
        return Math.toIntExact(maxRetryTime.toMillis());
    }
}
~~~

Spring Boot supports binding `Duration` from YAML such as `1s`, `250ms`, and `5s`. Using `Math.toIntExact()` detects millisecond values exceeding the int range accepted by WriteOptions rather than silently overflowing.

### 7.2. Creating the Client and WriteApi Once

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;
import com.influxdb.client.WriteOptions;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        InfluxDBClientOptions options = InfluxDBClientOptions.builder()
            .url(properties.url())
            .authenticateToken(properties.token().toCharArray())
            .org(properties.org())
            .bucket(properties.bucket())
            .build();

        return InfluxDBClientFactory.create(options);
    }

    @Bean
    WriteOptions sensorWriteOptions(InfluxProperties properties) {
        return WriteOptions.builder()
            .batchSize(properties.batchSize())
            .flushInterval(properties.flushIntervalMillis())
            .jitterInterval(properties.jitterIntervalMillis())
            .retryInterval(properties.retryIntervalMillis())
            .maxRetries(properties.maxRetries())
            .maxRetryDelay(properties.maxRetryDelayMillis())
            .maxRetryTime(properties.maxRetryTimeMillis())
            .bufferLimit(properties.bufferLimit())
            .build();
    }

    @Bean(destroyMethod = "close")
    SensorWriteChannel sensorWriteChannel(
        InfluxDBClient client,
        WriteOptions sensorWriteOptions
    ) {
        return new SensorWriteChannel(client.makeWriteApi(sensorWriteOptions));
    }
}
~~~

The client is configured once with default URL, token, organization, and bucket. `makeWriteApi(WriteOptions)` creates an asynchronous WriteApi; do not call the factory inside a controller or service for individual requests.

Spring manages two beans with a dependency relationship: SensorWriteChannel is created from InfluxDBClient. When the context shuts down, the channel is closed before the client it uses. The channel flushes its buffer first and then closes background threads.

### 7.3. Why Not Use @Value for Each Field?

`@Value` works for a few standalone properties. For a configuration group containing URL, token, bucket, batch size, flush interval, and retry policy, `@ConfigurationProperties` offers clear advantages:

- Binds structured configuration into a single type.
- Uses validation annotations to fail fast.
- Uses Duration instead of manually parsing millisecond strings.
- Easy to override via profiles or environment variables.

## 8. Managing WriteApi and Write Events

WriteApi runs background threads and returns before InfluxDB confirms a batch was written. Therefore, the service must observe events rather than only checking for exceptions on the `writePoint()` line.

### 8.1. Wrapper with a Clear Lifecycle

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

import com.influxdb.client.WriteApi;
import com.influxdb.client.write.Point;
import com.influxdb.client.write.events.BackpressureEvent;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import com.influxdb.client.write.events.WriteSuccessEvent;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SensorWriteChannel implements AutoCloseable {

    private static final Logger log =
        LoggerFactory.getLogger(SensorWriteChannel.class);

    private final WriteApi writeApi;
    private final AtomicBoolean closed = new AtomicBoolean(false);

    public SensorWriteChannel(WriteApi writeApi) {
        this.writeApi = writeApi;

        writeApi.listenEvents(WriteSuccessEvent.class, event ->
            log.debug("InfluxDB sensor batch write succeeded"));

        writeApi.listenEvents(WriteRetriableErrorEvent.class, event ->
            log.warn(
                "InfluxDB write will retry after {} ms",
                event.getRetryInterval(),
                event.getThrowable()
            ));

        writeApi.listenEvents(WriteErrorEvent.class, event ->
            log.error("InfluxDB write failed permanently", event.getThrowable()));

        writeApi.listenEvents(BackpressureEvent.class, event ->
            log.error(
                "InfluxDB write backpressure: {}",
                event.getReason()
            ));
    }

    public void writePoints(List<Point> points) {
        if (closed.get()) {
            throw new IllegalStateException("SensorWriteChannel is closed");
        }
        if (points == null || points.isEmpty()) {
            return;
        }
        writeApi.writePoints(points);
    }

    public void flush() {
        if (!closed.get()) {
            writeApi.flush();
        }
    }

    @Override
    public void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        try {
            writeApi.flush();
        } finally {
            writeApi.close();
        }
    }
}
~~~

Each event has a distinct meaning:

| Event | Operational Meaning |
|---|---|
| WriteSuccessEvent | The server returned a successful response for a write operation/batch |
| WriteRetriableErrorEvent | A retriable error; the event carries the exception and retry interval |
| WriteErrorEvent | A write error not handled by the current retry strategy |
| BackpressureEvent | Producers are emitting data faster than processing capacity or the client has too many batches |

Do not write tokens, authorization headers, or full sensor payloads into logs. Log internal batch IDs, point counts, bucket, and exception metadata needed for investigation.

### 8.2. Flush vs. Close

- `flush()` tells the client to send writes still pending in the buffer.
- `close()` shuts down the asynchronous WriteApi background threads.

On shutdown, call flush before close. Flush asks the client to transmit pending data but does not provide per-reading synchronous acknowledgement; continue observing WriteSuccessEvent to verify server success responses. Closing WriteApi without an explicit flush step should not be treated as proof that all pending readings were transmitted.

## 9. Mapping SensorReading to Point

The DTO should preserve the original timestamp and strongly typed measurement values:

~~~java
import java.time.Instant;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record SensorReading(
    @NotBlank String site,
    @NotBlank String sensorId,
    @NotNull Instant observedAt,
    @NotNull Double temperatureC,
    @NotNull Double humidityPct
) {}
~~~

Mapper:

~~~java
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import org.springframework.stereotype.Component;

@Component
public final class SensorPointMapper {

    public Point toPoint(SensorReading reading) {
        if (reading == null) {
            throw new IllegalArgumentException("reading must not be null");
        }
        if (reading.site() == null || reading.site().isBlank()
            || reading.sensorId() == null || reading.sensorId().isBlank()) {
            throw new IllegalArgumentException("site and sensorId are required");
        }
        if (reading.observedAt() == null) {
            throw new IllegalArgumentException("observedAt is required");
        }
        if (reading.temperatureC() == null
            || !Double.isFinite(reading.temperatureC())) {
            throw new IllegalArgumentException("temperatureC must be finite");
        }
        if (reading.humidityPct() == null
            || !Double.isFinite(reading.humidityPct())) {
            throw new IllegalArgumentException("humidityPct must be finite");
        }

        return Point.measurement("sensor_reading")
            .addTag("site", reading.site())
            .addTag("sensor_id", reading.sensorId())
            .addField("temperature_c", reading.temperatureC())
            .addField("humidity_pct", reading.humidityPct())
            .time(reading.observedAt(), WritePrecision.MS)
            .build();
    }
}
~~~

The example chooses `WritePrecision.MS` because the gateway emits timestamps at millisecond resolution. If the source data genuinely has microseconds/nanoseconds, pick the corresponding precision. Keep precision consistent across writers to the same measurement.

The Point builder handles Line Protocol escaping. Avoid manually concatenating tags/fields from user input; commas, spaces, equals signs, and quotes must be escaped according to Line Protocol rules.

## 10. Service Receiving and Submitting a Batch

~~~java
import java.util.List;

import com.influxdb.client.write.Point;

import org.springframework.stereotype.Service;

@Service
public class SensorBatchWriter {

    private final SensorWriteChannel channel;
    private final SensorPointMapper mapper;
    private final InfluxProperties properties;

    public SensorBatchWriter(
        SensorWriteChannel channel,
        SensorPointMapper mapper,
        InfluxProperties properties
    ) {
        this.channel = channel;
        this.mapper = mapper;
        this.properties = properties;
    }

    public void writeBatch(List<SensorReading> readings) {
        if (readings == null || readings.isEmpty()) {
            return;
        }

        if (readings.size() > properties.maxRequestPoints()) {
            throw new IllegalArgumentException(
                "Batch exceeds max-request-points: "
                    + properties.maxRequestPoints()
            );
        }

        List<Point> points = readings.stream()
            .map(mapper::toPoint)
            .toList();

        channel.writePoints(points);
    }
}
~~~

`writePoints(points)` enqueues the list into the asynchronous WriteApi. The method may return before the batch is sent or confirmed by the server. If mapping a single reading fails, such as NaN or a missing timestamp, the entire batch can be rejected before submission; if partial success is required, separate per-record validation and report invalid records individually.

### 10.1. Controller Receiving a Batch

~~~java
import java.util.List;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/sensor-readings")
public class SensorReadingController {

    private final SensorBatchWriter writer;

    public SensorReadingController(SensorBatchWriter writer) {
        this.writer = writer;
    }

    @PostMapping("/batch")
    public ResponseEntity<Void> ingest(
        @RequestBody
        @Valid
        List<@Valid SensorReading> readings
    ) {
        writer.writeBatch(readings);
        return ResponseEntity.accepted().build();
    }
}
~~~

HTTP 202 in this example only means the application accepted the data and placed it into the in-memory write pipeline. It does **not** mean InfluxDB confirmed durable persistence. If the API contract promises data is durably stored upon response, use blocking writes or write to a durable queue/outbox before acknowledging.

## 11. Choosing Batch Size, Flush Interval, and Retry Policy

### 11.1. Java Client Defaults

The Java client 2.x 8.0.0 documentation specifies default WriteOptions:

| Option | Default | Role |
|---|---:|---|
| batchSize | 1000 points | Number of points accumulated before sending |
| flushInterval | 1000 ms | Max time waiting to flush a batch |
| retryInterval | 5000 ms | Retry delay when server omits Retry-After |
| jitterInterval | 0 ms | Random offset for the flush interval |
| bufferLimit | 10000 points | Points held in the retry buffer |
| maxRetries | 5 | Maximum number of retries |
| maxRetryDelay | 125000 ms | Maximum delay between retries |
| maxRetryTime | 180000 ms | Maximum total retry duration |
| exponentialBase | 2 | Exponential backoff base between retries |
| backpressure strategy | DROP_OLDEST | Policy when buffer overflows |
| captureBackpressureData | false | Does not attach affected lines to events by default |
| concatMapPrefetch | 2 | Number of upstream batches prefetched |

Defaults are suitable for initial testing and align with common Telegraf batching settings. They are not optimal values for every ingest rate.

### 11.2. What Does Batch Size Affect?

Larger batches:

- Reduce the number of HTTP requests for the same number of points.
- Reduce connection, request header, and per-request processing overhead.
- Increase memory required to hold the batch.
- Can increase wait time before a batch fills up.
- When a batch fails, a larger scope of data must be retried.

Smaller batches:

- Allow data to be sent sooner under low traffic.
- Increase request count and network overhead.
- Can reduce throughput under high load.

The InfluxDB OSS 2.x write optimization guide recommends around **5000 lines of Line Protocol per request** as a reference point. The Java client defaults to a batch of 1000 points. Benchmark 1000, 2000, and 5000 against actual point size, network, and server; measure throughput, p95 latency, heap, and retry rate.

### 11.3. Flush Interval and Jitter

If a batch has not reached batchSize, flushInterval ensures data does not sit in the buffer indefinitely. For example, a 1000 ms flushInterval allows smaller batches to be sent after that maximum wait.

jitterInterval adds a random offset to the flush moment. When dozens of service instances start together and receive traffic simultaneously, jitter reduces the chance of all instances flushing at the exact same moment, preventing synchronized write spikes.

### 11.4. Retries Are Not a Durable Queue

The Java client's retry buffer is an in-process buffer. It helps recover from transient network glitches or server overload, but:

- It is not a persistent disk queue.
- It does not guarantee data survives a process crash or container deletion.
- It is bounded by bufferLimit.
- When the buffer overflows, the backpressure policy decides which points are dropped or errored.

With the default DROP_OLDEST, the oldest data in the buffer can be discarded under overload. If sensor readings must never be lost, monitor BackpressureEvent and place a durable queue/outbox in front.

### 11.5. Retry-After and Exponential Backoff

The client honors the Retry-After header when supplied by the server. When that header is absent, retryInterval, maxRetryDelay, maxRetryTime, maxRetries, and exponentialBase govern the retry strategy. Exponential backoff avoids hammering an overloaded server.

Do not wrap WriteApi in an unbounded external retry loop. Two independent retry layers can multiply requests, amplify load, and cause the same batch to be sent repeatedly.

## 12. Choosing Delivery Guarantees

### 12.1. Asynchronous WriteApi

Suitable when:

- High throughput is needed.
- Background writes and event-based observation are acceptable.
- Risk of losing buffered RAM data on sudden process termination is acceptable, or a durable queue sits upstream.

Calling `writePoints()` only places data into the client pipeline; it is not a synchronous acknowledgement from InfluxDB.

### 12.2. Blocking WriteApi

When the caller needs to know the write result on the calling thread, use `WriteApiBlocking`:

~~~java
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.write.Point;

public void writeBatchAndWait(
    InfluxDBClient client,
    List<Point> points
) {
    WriteApiBlocking writeApi = client.getWriteApiBlocking();
    writeApi.writePoints(points);
}
~~~

Blocking `writePoints(points)` waits for the request to finish and throws an exception if the server returns an error. The underlying client remains managed by Spring; do not create a new client for each batch.

Unlike asynchronous WriteApi, the blocking API sends the point list directly in a request without using WriteApi's batch buffer, flush jitter, or backpressure pipeline. The application/consumer must bound list sizes, concurrency, and retries at the calling layer.

Blocking writes fit worker threads reading batches from a message broker, because the consumer can acknowledge/commit messages only after the write succeeds. Do not call blocking writes on an event loop or latency-sensitive request thread if stalls can occur.

### 12.3. Durable Queue or Outbox

For critical sensor data, the architecture should be:

~~~mermaid
flowchart LR
    A["Sensor gateway"] --> B["Spring ingest API"]
    B --> C["Durable broker / outbox"]
    C --> D["Batch consumer"]
    D --> E["WriteApiBlocking"]
    E --> F["InfluxDB bucket"]
    E -->|success| G["Commit broker offset"]
    E -->|failure| H["Retry / dead-letter"]
~~~

The consumer pulls a batch of messages, converts them to Points, executes a blocking write, and commits offsets only after the server confirms success. If the write succeeds but offset commit fails, messages may be reprocessed; stable point identity limits the impact of duplicate writes.

InfluxDB and the broker do not participate in a single distributed transaction in this model. The design must accept at-least-once delivery, bounded retries, and duplicate handling. If end-to-end exactly-once is required, implement idempotency/transaction logic at the business layer; exactly-once cannot be inferred from WriteApi alone.

## 13. Backpressure and Overload Control

Backpressure occurs when the application produces points faster than the client or server can process them. The Java client emits BackpressureEvent with reasons such as:

- FAST_EMITTING: points are submitted faster than downstream consumption speed.
- TOO_MUCH_BATCHES: the server cannot keep up with the number of batches being sent.

When backpressure rises:

1. Check actual ingest rate and flush rate.
2. Check latency, HTTP statuses, retry counts, and server load.
3. Review batchSize, flushInterval, and bufferLimit.
4. Throttle concurrency or consumer speed.
5. Scale InfluxDB/network capacity if the bottleneck is on the server.
6. Use a durable broker to retain messages while the writer pauses.

Do not try to solve backpressure by raising bufferLimit indefinitely. A huge buffer only delays when overload becomes visible; it does not make the server faster and can drive up heap usage sharply.

### 13.1. Separating API Limits and Client Limits

`max-request-points` caps readings in a single application request. `batchSize` controls the number of points in an internal WriteApi batch. The two values do not have to match:

- Requests of up to 500 readings may arrive frequently.
- A WriteApi batchSize of 1000 can combine readings across multiple requests before sending.
- If a single request carries 3000 readings, the API should split or reject it per the limit instead of allocating an oversized object graph.

### 13.2. Choosing an Overflow Policy Based on Data Requirements

The Java client defaults to DROP_OLDEST. That policy can work for dashboard metrics that only care about the latest data, but it is unsuitable for telemetry requiring complete retention.

If every reading must be preserved:

- Route readings into a broker or persistent spool first.
- Use a consumer capable of pausing when InfluxDB is overloaded.
- Monitor lag and oldest message age.
- Retry with backoff and dead-letter invalid records.
- Delete/commit messages only after write confirmation matching the contract.

Never treat the client's in-memory retry buffer as a durable queue.

## 14. Idempotency, Ordering, and Late-Arriving Data

### 14.1. Stable Point Identity

With the `sensor_reading` schema, a reading's identity consists of:

- Measurement `sensor_reading`.
- Tag set `site` and `sensor_id`.
- Timestamp `observedAt`.

When retrying the same reading, preserve all three parts. InfluxDB updates matching field keys and merges distinct field keys. This helps when a broker redelivers a message after a consumer failed to commit its offset in time.

### 14.2. Multiple Readings with the Same Timestamp

If a sensor can emit two readings within the same millisecond:

- Use finer timestamp precision if the source provides that precision.
- Or define aggregation/rollup rules at the gateway before writing.
- Add a distinguishing tag only if it is a bounded-cardinality dimension needed for queries.

Never add a random UUID to the tag set for every reading just to avoid duplicates. That turns every reading into a new series and drives up cardinality.

### 14.3. Ordering Is Not Guaranteed Across Multiple Producers

When multiple requests or consumers write concurrently for the same sensor, arrival order at the server can differ from observation order. Use the sensor's timestamp as the business timeline and do not rely on HTTP arrival order to reconstruct history.

If business rules require per-sensor serialization, partition the message broker by sensor_id or use keyed workers to maintain ordering in the application layer.

## 15. Retention, Buckets, and Write Permissions

The target bucket should be pre-created or provisioned by an administrative workflow. Regular ingest applications do not need permission to create buckets or organizations.

### 15.1. Choosing Retention for Raw Sensor Data

Example:

| Bucket | Contents | Example Retention |
|---|---|---:|
| factory-raw | Raw-resolution sensor readings | 30 days |
| factory-rollup | 5-minute/1-hour aggregated data | 1 year |

Retention must satisfy business requirements, incident investigation, and expected maximum outage duration. If a broker can retain messages for 7 days during an InfluxDB outage, the raw bucket needs enough retention so reference data and backfills remain valid after recovery.

Downsampling/rollup is a separate pipeline. Never shorten raw retention before verifying that rolled-up data is written and validated.

### 15.2. Least-Privilege Tokens

Create a write-only token scoped to the target bucket for the ingest service. If the application does not query, do not grant read permission. Separate tokens across development, staging, and production so they can be rotated or revoked independently.

Store tokens in a secret manager, Kubernetes Secret, or environment injection. Never place tokens in source code, Docker images, request logs, or exception messages.

### 15.3. TLS and Networking

Production should use HTTPS/TLS with certificate chain verification. Open outbound routes from Spring Boot to the InfluxDB endpoint; if using a proxy, verify timeouts and connection policies. Never disable certificate validation to work around hostname mismatches or untrusted CAs.

## 16. Observing and Operating the Service

Do not measure only successful controller invocations. With async WriteApi, monitor write events and the age of pending data as well.

Recommended metrics:

| Metric | Purpose |
|---|---|
| sensor_readings_received_total | Readings received by the application |
| sensor_readings_rejected_total | Readings rejected by validation |
| influx_write_success_events_total | Write success events |
| influx_write_retriable_errors_total | Retried errors |
| influx_write_errors_total | Non-retriable write errors |
| influx_write_backpressure_total | Backpressure events |
| sensor_batch_points | Points per request batch |
| sensor_queue_depth | Messages remaining in durable queue |
| sensor_oldest_pending_age | Age of oldest unwritten message |
| sensor_write_latency | Elapsed time from receiving reading to write confirmation |

With asynchronous WriteApi, WriteSuccessEvent is the signal that the server confirmed a batch successfully. Do not use the moment `writePoints()` returns as the write success timestamp.

### 16.1. Recommended Alerts

- BackpressureEvent rising continuously.
- Rising retry rate or numerous WriteErrorEvents.
- Durable queue lag growing rapidly or oldest pending age breaching SLA.
- Incoming reading rate exceeding successful write rate over a sustained interval.
- Batch flush latency rising or service heap approaching limits.
- Bucket approaching retention/storage limits per operational policy.

### 16.2. Shutdown and Rolling Deployment

During a rolling deployment:

1. Stop accepting new requests or pause consumers.
2. Wait for in-flight requests/workers to finish.
3. Call flush on WriteApi.
4. Close WriteApi to stop background threads.
5. Let Spring close InfluxDBClient after the channel closes.
6. With a durable broker, commit only messages confirmed written per contract.

Spring invokes destroy methods on dependent beans before the beans they depend on. Since SensorWriteChannel is created from InfluxDBClient, the channel's destroyMethod can flush/close WriteApi before the client closes.

Never assume shutdown hooks always have enough time to run: orchestrators can kill the process once the termination grace period expires. A durable queue/outbox protects against abrupt process termination.

## 17. Common Failure Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| 401 Unauthorized | Wrong, expired, or revoked token | Check secret source and rotate token |
| 403 Forbidden | Valid token lacking write permission | Grant write permission on the right bucket |
| 404 bucket/org not found | Wrong bucket or organization name | Cross-check config against InfluxDB |
| 400/422 write rejected | Malformed Line Protocol, field type conflict, or invalid timestamp | Check schema, field types, and payload |
| 429 Too Many Requests | Rate limit or server overload | Throttle rate, honor Retry-After, and scale capacity appropriately |
| 5xx / timeout | Server, network, or proxy failure | Use bounded retries, check health and network |
| BackpressureEvent rising | Producer outpacing consumer/server | Reduce concurrency, tune batching, or add durable queue |
| Readings lost after restart | Data remained in WriteApi RAM buffer | Use a persistent broker/outbox; do not rely on client buffer |
| Heap growth during ingest | Oversized batches/requests or bufferLimit too high | Cap request, batch, queue, and concurrency |
| Timestamp skew | Unsynchronized gateway clock | Use NTP and record sensor observation timestamp |
| Duplicates or overwrites | Identical measurement/tag set/timestamp | Verify point identity and retry semantics |

### 17.1. Distinguishing Retriable Errors from Data Errors

Transient network errors, 429, and some 5xx responses are typically retriable. Authentication errors, wrong buckets, schema/type conflicts, or invalid Line Protocol require fixing configuration or data; repeated retries will not solve the root cause.

Do not send every WriteErrorEvent into an infinite retry loop. Log with a correlation ID, route invalid records to a dead-letter path if needed, and alert when configuration errors break entire batches.

## 18. Hands-On Exercise: Building a Batch Sensor Writer

### Step 1 — Create Bucket and Token

In InfluxDB 2.x:

- Create organization `factory-ops`.
- Create bucket `factory-raw` with an appropriate lab retention.
- Create an API token with write permission on this bucket.

### Step 2 — Configure Spring

Set environment variables:

~~~bash
export INFLUX_URL="http://localhost:8086"
export INFLUX_TOKEN="lab-write-token"
export INFLUX_ORG="factory-ops"
export INFLUX_BUCKET="factory-raw"
~~~

Fill in batch/retry settings in application.yml as in section 6. Run the application and confirm the context creates InfluxDBClient and SensorWriteChannel.

### Step 3 — Send a Batch

Send a POST to `/api/sensor-readings/batch` with a list of readings:

~~~json
[
  {
    "site": "plant-a",
    "sensorId": "s-17",
    "observedAt": "2026-12-07T08:00:00Z",
    "temperatureC": 28.4,
    "humidityPct": 62.1
  },
  {
    "site": "plant-a",
    "sensorId": "s-18",
    "observedAt": "2026-12-07T08:00:00Z",
    "temperatureC": 27.9,
    "humidityPct": 63.0
  }
]
~~~

The application returns 202 when the batch is accepted into the write pipeline. Check WriteSuccessEvent to confirm the server received the batch.

### Step 4 — Query Data in the Bucket

In Data Explorer or a Flux query:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == "plant-a")
    |> sort(columns: ["_time"])
~~~

Verify that tags site/sensor_id, fields temperature_c/humidity_pct, and timestamps match observedAt.

### Step 5 — Test Flush and Shutdown

- Send a batch smaller than batchSize.
- Wait for flushInterval or invoke flush in the lab environment.
- Gracefully stop the Spring context.
- Confirm WriteApi flushes before closing and no writer background threads remain.

### Step 6 — Test Backpressure/Retry

In the lab environment:

- Increase reading emission rate to observe BackpressureEvent.
- Temporarily disconnect InfluxDB to observe WriteRetriableErrorEvent.
- Restore the server and verify WriteSuccessEvent.
- Test a token lacking permissions to observe WriteErrorEvent.

Never run overload or disruption tests against a production InfluxDB instance.

## 19. Testing the Batch Write Service

Testing should be split across three layers:

1. **Mapper unit tests:** verify measurement, tags, fields, timestamp, and precision.
2. **Service unit tests:** verify empty batches, oversized batches, invalid records, and point counts passed to the channel.
3. **Integration tests:** run a real InfluxDB 2.x in a test environment, write a batch, and query it back to verify schema and values.

### 19.1. Essential Test Cases

| Test Case | Expectation |
|---|---|
| Empty list | WriteApi is not called |
| Batch within limit | Each reading produces one Point |
| Batch exceeding max-request-points | Rejected before writing |
| NaN or Infinity | Data rejected before submission |
| Non-null timestamp | Point uses exact observedAt and precision |
| Sensors at same site, different sensor_id | Two series distinguished by tag set |
| Retry with same measurement/tag/time | Stable point identity, matching fields updated |
| WriteApi emits retriable error | Retry event/log recorded, no premature write success |
| Backpressure | Metric/alert and appropriate handling policy |
| Spring context shutdown | Channel flushes/closes before InfluxDBClient |

### 19.2. Do Not Assert Only HTTP 202

With async WriteApi, the controller can return 202 as soon as points enter the client buffer. Integration tests must wait for a write success event or query data after flushing—never treat a 202 response as an assertion that the server persisted the data.

With a blocking writer, check exceptions and acknowledge message brokers only after the write command finishes successfully.

### 19.3. Benchmarking

Run the same reading dataset across batch sizes 1000, 2000, and 5000, changing one variable at a time. Record:

- Points/second and requests/second.
- p50/p95 write latency.
- Peak heap and garbage collection.
- Retry rate and BackpressureEvent count.
- Points received vs. write success events.
- Delay from observedAt to when the point becomes queryable.

Benchmark with field/tag sizes close to production. A point with 2 fields and 2 tags behaves significantly differently from a point with dozens of fields/tags.

## 20. Self-Assessment Questions

1. What does asynchronous WriteApi return when calling writePoint?  
   **Answer:** It places the point into the client's background pipeline; it does not wait for server write confirmation.

2. How do batchSize and flushInterval differ?  
   **Answer:** batchSize is the point count threshold; flushInterval is the maximum wait time before sending an incomplete batch.

3. Why create only one WriteApi for the application?  
   **Answer:** WriteApi uses background threads and is designed to run as a singleton; creating a new one per request adds overhead and fragments buffers.

4. What is the default backpressure strategy in WriteOptions?  
   **Answer:** DROP_OLDEST; the oldest points may be discarded when the buffer overflows.

5. Does the retry buffer replace Kafka or a durable queue?  
   **Answer:** No. The retry buffer lives in process memory and does not survive restarts/crashes.

6. Why must you observe WriteSuccessEvent?  
   **Answer:** Because asynchronous calls return before server confirmation; the success event signals that the server accepted the batch.

7. Why must the timestamp be the sensor's observation time?  
   **Answer:** So the timeline reflects measurement time rather than being skewed by network delay or request processing time.

8. By which components does InfluxDB identify duplicate points?  
   **Answer:** Measurement, tag set, and timestamp.

9. Why should you avoid using each reading's UUID as a tag?  
   **Answer:** Each UUID creates a new tag value and can rapidly drive up series cardinality.

10. When should you use WriteApiBlocking or a durable queue?  
    **Answer:** When consumers need synchronous write outcomes or data must not be lost on process restart; a durable queue retains messages and commits only after successful writes.

## 21. Pre-Production Checklist

- [ ] Identified InfluxDB 2.x/Cloud TSM and used the matching 2.x Java client.
- [ ] JDK is compatible with the client version.
- [ ] URL, token, organization, and bucket are bound from external configuration.
- [ ] Token has write-only permission on the required bucket.
- [ ] InfluxDBClient and WriteApi are created once in the Spring context.
- [ ] WriteOptions has explicit batchSize, flushInterval, retries, and bufferLimit.
- [ ] Understood default DROP_OLDEST backpressure and buffer-overflow impact.
- [ ] Capped readings per request.
- [ ] DTOs validated; measurements are not NaN/Infinity.
- [ ] Measurement/tags/fields have a stable schema and controlled cardinality.
- [ ] Timestamps come from sensor observation time with appropriate precision.
- [ ] Retries preserve measurement/tag set/timestamp for idempotency.
- [ ] WriteSuccessEvent, WriteErrorEvent, WriteRetriableErrorEvent, and BackpressureEvent are monitored.
- [ ] Durable broker/outbox in place if readings cannot be lost on process restart.
- [ ] If using a broker, offsets are committed after batch write succeeds.
- [ ] Shutdown flushes WriteApi before closing and closes InfluxDBClient last.
- [ ] Bucket retention is long enough for outages, retries, and backfills.
- [ ] Benchmarked throughput, latency, heap, retries, and backpressure.
- [ ] Tested 401/403, 422, 429, 5xx, and network timeouts.

## 22. Official Reference Documentation

1. [InfluxDB 2 Java client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/).
2. [InfluxDB Java client — WriteApi](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html).
3. [InfluxDB Java client — WriteOptions defaults](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.html).
4. [InfluxDB Java client — WriteOptions.Builder](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.Builder.html).
5. [InfluxDB Java client — constant values for WriteOptions defaults](https://influxdata.github.io/influxdb-client-java/apidocs/constant-values.html).
6. [Optimize writes to InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
7. [InfluxDB 2 line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
8. [Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
9. [Spring Boot externalized configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).
10. [Spring bean lifecycle and destruction callbacks](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html).
11. [InfluxDB Java client release notes and Spring module compatibility](https://github.com/influxdata/influxdb-client-java/blob/master/CHANGELOG.md).
12. [InfluxDB Java client source and examples](https://github.com/influxdata/influxdb-client-java).

**Key Takeaway:** A Spring Boot service should create one shared InfluxDBClient and one asynchronous WriteApi, validate readings before mapping to Points, and let WriteOptions govern batching, flushing, and retries. Asynchronous writes are not durable acknowledgements; if sensor data must not be lost, place a durable broker/outbox ahead of the writer, commit messages after writes succeed, and keep point identities stable for safe retries.
