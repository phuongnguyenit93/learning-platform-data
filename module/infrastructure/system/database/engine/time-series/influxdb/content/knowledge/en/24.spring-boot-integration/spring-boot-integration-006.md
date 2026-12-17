# Input Validation, Timezones, Units of Measure, and Resource Bounds

> **Chapter:** Spring Boot Integration. **Scope:** Designing the boundary layer of a Spring Boot application receiving metrics/sensor readings and writing them to InfluxDB OSS 2.x using Java Client 2.x. The focus is on validating data before persistence: connection configuration, payloads, timestamps and timezones, units of measure, time-range bounds, point counts, concurrency, and timeouts. Examples use Spring Boot 3.x, Jakarta Validation, Java 17+, and `com.influxdb:influxdb-client-java:8.0.0`.

## 1. Why Validate Before Writing?

InfluxDB is a time-series store, not a replacement for all application business rules. If an API accepts timestamps with wrong timezones, mixes Celsius and Fahrenheit in the same field, permits arbitrary tags, or accepts a query spanning multiple years, data may still be written yet become hard to analyze, or generate unnecessary load.

A Spring Boot integration should have clear validation layers:

1. **Application configuration:** URL, token, organization, bucket, timeouts, and bounds must be valid at startup.
2. **Request structure:** required fields, data types, lengths, and formats must be valid.
3. **Business semantics:** timestamps fall within an accepted window; measurement units fit the metric type; values lie within meaningful bounds.
4. **Resources:** cap points per request, query span, concurrent requests, wait durations, and payload size.
5. **Storage schema:** measurement, field, and tag names are stable; never turn free-form input into arbitrary tags.

Overall flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[DTO + Bean Validation]
    B --> C[Semantic validation]
    C --> D[Normalize timestamp and unit]
    D --> E[Apply resource budgets]
    E --> F[Build Influx Point]
    F --> G[Write to configured bucket]
    G --> H[Return accepted result]
    B -->|Invalid| X[400 Bad Request]
    C -->|Out of domain| Y[422 Unprocessable Entity]
    E -->|Over budget| Z[429 or 413]
```

The goal is not repeating every check at every layer. Each layer must own the right error category and return understandable errors to callers.

### Learning Objectives

After this lesson, you can:

- Declare typed InfluxDB configuration and validate it at Spring Boot startup.
- Use Jakarta Bean Validation to validate request DTOs.
- Accept offset timestamps, normalize to `Instant`, and handle UTC properly.
- Convert input units to canonical units before writing.
- Distinguish finite-domain tags from continuously changing data.
- Enforce limits on data age, query spans, point counts, timeouts, and concurrency.
- Create a `Point` with timestamp precision matching the data source.
- Test boundary conditions without depending on the real system clock.

## 2. Selecting Versions and Dependencies

Examples in this lesson use:

- Spring Boot 3.x and Jakarta Validation.
- Java 17 or higher.
- InfluxDB OSS 2.x, queried with Flux.
- Java client artifact `com.influxdb:influxdb-client-java:8.0.0`.

Java Client 7.x+ requires JDK 17. Java Client 2.x uses v2/Flux APIs; do not use it to query InfluxDB 3 Core via `/api/v2/query`. If the target server is InfluxDB 3, choose the corresponding v3 client and query API.

**Maven dependencies**

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>com.influxdb</groupId>
        <artifactId>influxdb-client-java</artifactId>
        <version>8.0.0</version>
    </dependency>
</dependencies>
```

If the project uses Spring Boot dependency management, let the parent/BOM manage Spring Boot starter versions; pin only the InfluxDB client version to a release verified in the project.

## 3. Managing InfluxDB Configuration with ConfigurationProperties

### 3.1. Do Not Scatter URL, Token, and Bucket in Code

Do not create clients in controllers or instantiate a client per request. The client is a shared application resource; create a singleton bean and let Spring close it when the application context stops.

Example `application.yml`:

```yaml
influx:
  url: ${INFLUX_URL:http://localhost:8086}
  token: ${INFLUX_TOKEN}
  org: ${INFLUX_ORG:operations}
  bucket: ${INFLUX_BUCKET:telemetry}
  connect-timeout: 3s
  read-timeout: 10s
  write-timeout: 10s
  max-past-age: 30d
  max-future-skew: 2m
  max-query-range: 7d
  max-points-per-request: 1000
```

These numbers are illustrative settings for a telemetry API; adjust them based on sensor frequency, SLA, bucket retention, and server capacity. Do not treat `1000`, `7d`, or sample timeouts as hard InfluxDB limits.

Spring Boot binds duration strings like `3s`, `10s`, `30m`, and `7d` into `java.time.Duration`. Use lowercase kebab-case in YAML and environment variables so configuration stays consistent across local, container, and production environments.

### 3.2. Validated Configuration Type

```java
package example.telemetry.config;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "influx")
@Validated
public record InfluxProperties(
    @NotNull URI url,
    @NotBlank String token,
    @NotBlank String org,
    @NotBlank String bucket,
    @NotNull Duration connectTimeout,
    @NotNull Duration readTimeout,
    @NotNull Duration writeTimeout,
    @NotNull Duration maxPastAge,
    @NotNull Duration maxFutureSkew,
    @NotNull Duration maxQueryRange,
    @Min(1) @Max(1000) int maxPointsPerRequest
) {

    @AssertTrue(message = "influx.url must use http or https and include a host")
    public boolean isUrlValid() {
        if (url == null) {
            return false;
        }
        String scheme = url.getScheme();
        return url.getHost() != null
            && ("http".equalsIgnoreCase(scheme)
                || "https".equalsIgnoreCase(scheme));
    }

    @AssertTrue(message = "InfluxDB timeouts must be positive")
    public boolean isTimeoutConfigurationValid() {
        return positive(connectTimeout)
            && positive(readTimeout)
            && positive(writeTimeout);
    }

    @AssertTrue(message = "InfluxDB time windows must be positive")
    public boolean isTimeWindowConfigurationValid() {
        return positive(maxPastAge)
            && positive(maxFutureSkew)
            && positive(maxQueryRange);
    }

    private static boolean positive(Duration value) {
        return value != null && !value.isZero() && !value.isNegative();
    }
}
```

Register configuration using `@ConfigurationPropertiesScan` on the application class:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class TelemetryApplication {
    public static void main(String[] args) {
        SpringApplication.run(TelemetryApplication.class, args);
    }
}
```

Supplying an empty token or negative timeout must cause startup to fail fast. Never wait until the first request arrives to discover a missing URL, token, or bucket.

### 3.3. Creating the Singleton Client and Setting Timeouts

Java Client allows configuring the HTTP client via `InfluxDBClientOptions.Builder.okHttpClient(...)`. Example:

```java
package example.telemetry.config;

import java.util.concurrent.TimeUnit;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;

import okhttp3.OkHttpClient;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxClientConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        OkHttpClient.Builder httpClient = new OkHttpClient.Builder()
            .connectTimeout(
                properties.connectTimeout().toMillis(),
                TimeUnit.MILLISECONDS
            )
            .readTimeout(
                properties.readTimeout().toMillis(),
                TimeUnit.MILLISECONDS
            )
            .writeTimeout(
                properties.writeTimeout().toMillis(),
                TimeUnit.MILLISECONDS
            );

        InfluxDBClientOptions options = new InfluxDBClientOptions.Builder()
            .url(properties.url().toString())
            .authenticateToken(properties.token().toCharArray())
            .org(properties.org())
            .bucket(properties.bucket())
            .okHttpClient(httpClient)
            .build();

        return InfluxDBClientFactory.create(options);
    }
}
```

`readTimeout` is the client's HTTP read timeout, not an absolute server-side CPU budget for every query. For query endpoints with strict SLAs, combine client timeouts, `range()` bounds, concurrency limits, and application-level timeout/cancellation.

`@Bean(destroyMethod = "close")` ensures the client closes when the Spring context stops. Do not close the client after each request since the bean is shared across services.

## 4. Validating Requests with Jakarta Bean Validation

### 4.1. DTOs Must Express the Exact Data Contract

Example API receiving sensor temperatures:

```java
package example.telemetry.api;

import java.math.BigDecimal;
import java.time.OffsetDateTime;

import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record TemperatureRequest(
    @NotBlank
    @Size(max = 64)
    @Pattern(regexp = "[A-Za-z0-9._-]+")
    String sensorId,

    @NotNull
    OffsetDateTime observedAt,

    @NotNull
    @Digits(integer = 8, fraction = 4)
    BigDecimal value,

    @NotNull
    TemperatureUnit unit,

    @Size(max = 32)
    @Pattern(regexp = "[A-Za-z0-9._-]*")
    String site
) {
}
```

Input unit enum:

```java
package example.telemetry.api;

public enum TemperatureUnit {
    CELSIUS,
    FAHRENHEIT,
    KELVIN
}
```

Benefits of a strongly typed DTO:

- `OffsetDateTime` forces callers to send an offset or `Z`; local strings without timezone cannot be silently misinterpreted.
- `BigDecimal` preserves input decimals for unit conversion before converting to the storage numeric type.
- `TemperatureUnit` accepts only defined units; arbitrary strings like `"degree-ish"` are rejected.
- `sensorId` and `site` enforce length/character bounds, reducing dirty data and preventing free-form strings from becoming tags.

### 4.2. Triggering Validation in the Controller

```java
package example.telemetry.api;

import jakarta.validation.Valid;

import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.ResponseEntity;

import example.telemetry.service.TemperatureService;

@RestController
@RequestMapping("/api/telemetry")
public class TemperatureController {

    private final TemperatureService service;

    public TemperatureController(TemperatureService service) {
        this.service = service;
    }

    @PostMapping("/temperature")
    public ResponseEntity<Void> ingest(
            @Valid @RequestBody TemperatureRequest request) {
        service.accept(request);
        return ResponseEntity.noContent().build();
    }
}
```

`@Valid` tells Spring to check constraints on the DTO before invoking the service. Requests missing `sensorId`, `observedAt`, `value`, or `unit` are rejected at the HTTP boundary; the service does not need to repeat these structural checks.

If an API accepts batches, bound both the list size and each element:

```java
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;

public record TemperatureBatchRequest(
    @NotEmpty
    @Size(max = 1000)
    List<@Valid TemperatureRequest> readings
) {
}
```

Batch limits must match actual payload size, memory, timeout, and throughput. A 1000-item list is an example API policy, not an InfluxDB limit.

To enforce a deployment-configured batch limit (potentially lower than 1000), also check in the service before processing elements:

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public void validateBatch(
        TemperatureBatchRequest batch,
        InfluxProperties properties) {
    if (batch.readings().size() > properties.maxPointsPerRequest()) {
        throw new ResponseStatusException(
            HttpStatus.PAYLOAD_TOO_LARGE,
            "Batch exceeds max-points-per-request"
        );
    }
}
```

`@Size(max = 1000)` is the structural ceiling on the DTO; `maxPointsPerRequest` is a budget that can be lowered per environment. Both must be applied before building `Point` lists or calling InfluxDB.

## 5. Validating Timestamp Semantics and Timezones

### 5.1. Use OffsetDateTime at the Boundary, Instant in the Domain

A timestamp must identify an absolute instant. The following representations denote the exact same instant:

```text
2026-12-07T15:15:30.123+07:00
2026-12-07T08:15:30.123Z
```

Upon receiving the request, convert immediately to `Instant`:

```java
Instant observedAt = request.observedAt().toInstant();
```

Do not use `LocalDateTime` as a storage timestamp when the API contract carries no timezone. `2026-12-07T10:15:30` does not say whether it is UTC, Vietnam time, or a gateway's clock in another region.

InfluxDB stores timestamps in epoch nanoseconds and represents time in UTC. The timezone of the machine running Spring Boot must never alter the received instant. Convert to local timezones only in the display or reporting layer.

### 5.2. Bounding Future Timestamps and Stale Data

A sensor may deliver data late, but arbitrary timestamps should not be accepted. Use `Clock` and configured bounds:

```java
package example.telemetry.service;

import java.time.Clock;
import java.time.Instant;

import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

import example.telemetry.config.InfluxProperties;

@Component
public class TimestampPolicy {

    private final Clock clock;
    private final InfluxProperties properties;

    public TimestampPolicy(Clock clock, InfluxProperties properties) {
        this.clock = clock;
        this.properties = properties;
    }

    public Instant validate(Instant observedAt) {
        Instant now = clock.instant();
        Instant earliest = now.minus(properties.maxPastAge());
        Instant latest = now.plus(properties.maxFutureSkew());

        if (observedAt.isBefore(earliest)) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "observedAt is older than the accepted data window"
            );
        }

        if (observedAt.isAfter(latest)) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "observedAt is too far in the future"
            );
        }

        return observedAt;
    }
}
```

Register a UTC clock:

```java
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Do not scatter `Instant.now()` calls across services. Injecting `Clock` lets unit tests freeze time and check cases just outside and just inside the bounds accurately.

`maxPastAge` must align with bucket retention. If the API accepts a 90-day backfill while the bucket retains only 7 days, the ingest contract and data lifecycle conflict; adjust one of them according to business requirements.

### 5.3. Choosing Timestamp Precision to Match Source Resolution

InfluxDB supports up to nanosecond precision, but there is no benefit to pretending a measurement is nanosecond-accurate if the sensor only emits milliseconds. Precision must match the timestamp units sent in Line Protocol:

| Timestamp Source | Appropriate Precision | Notes |
|---|---|---|
| Unix seconds | `WritePrecision.S` | Do not send seconds as nanoseconds |
| Unix milliseconds | `WritePrecision.MS` | Fits devices/gateways with only ms resolution |
| Unix microseconds | `WritePrecision.US` | Use only when the source actually has µs resolution |
| Unix nanoseconds | `WritePrecision.NS` | Use only when the source provides ns resolution |

When using `Instant`, Java Client accepts both the instant and precision in `Point.time(Instant, WritePrecision)`. Pick a fixed precision per the ingest contract rather than guessing from the digit length of an unlabeled integer.

## 6. Validating and Normalizing Units of Measure

### 6.1. Never Mix Units in the Same Field

If one device sends `25.0` °C and another sends `77.0` °F, storing both in a `temperature` field without normalization produces incomparable data.

Design one canonical unit per field:

| Quantity | Example Canonical Field | Canonical Unit |
|---|---|---|
| Temperature | `temperature_c` | °C |
| Relative humidity | `humidity_pct` | % |
| Pressure | `pressure_pa` | Pa |
| Voltage | `voltage_v` | V |
| Current | `current_a` | A |

Field names can express the unit so schema readers do not have to guess. What matters is that the same field always carries the same meaning and unit.

### 6.2. Converting Temperature to Celsius

Example conversion with `BigDecimal`:

```java
package example.telemetry.service;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

import example.telemetry.api.TemperatureRequest;
@Component
public class TemperatureNormalizer {

    private static final BigDecimal THIRTY_TWO = new BigDecimal("32");
    private static final BigDecimal FIVE = new BigDecimal("5");
    private static final BigDecimal NINE = new BigDecimal("9");
    private static final BigDecimal KELVIN_OFFSET = new BigDecimal("273.15");
    private static final BigDecimal MIN_C = new BigDecimal("-80");
    private static final BigDecimal MAX_C = new BigDecimal("150");

    public BigDecimal toCelsius(TemperatureRequest request) {
        BigDecimal celsius = switch (request.unit()) {
            case CELSIUS -> request.value();
            case FAHRENHEIT -> request.value()
                .subtract(THIRTY_TWO)
                .multiply(FIVE)
                .divide(NINE, 6, RoundingMode.HALF_UP);
            case KELVIN -> request.value().subtract(KELVIN_OFFSET);
        };

        if (celsius.compareTo(MIN_C) < 0 || celsius.compareTo(MAX_C) > 0) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "Temperature is outside the accepted Celsius range"
            );
        }

        return celsius.setScale(3, RoundingMode.HALF_UP);
    }
}
```

The range `-80..150 °C` is an example domain for an environmental/industrial equipment sensor system. Production systems must define valid bounds per sensor type and installation context; never apply the same bounds to cold storage, kilns, and room sensors.

After normalization, write `temperature_c`. If auditing the raw unit is required, store `source_value` and `source_unit` as intentional metadata; do not force every dashboard to guess units per device.

### 6.3. Do Not Use Tags as a Substitute for Normalization

You could store `unit=F` or `unit=C` as a tag to group unnormalized source data, yet averaging across mixed units will still be wrong without prior conversion. Tags do not automatically convert numeric values.

Prefer:

1. Validate that the unit is in the supported list.
2. Convert values to the canonical unit inside the service.
3. Write fields with fixed semantics.
4. Store the source unit only if needed for audit/reconciliation.

## 7. Validating Schema, Tags, and Cardinality

### 7.1. Distinguishing Stable Metadata from Event Data

In InfluxDB 2.x:

- Tags are indexed strings, suited to stable metadata frequently used for filtering/grouping.
- Fields hold measured values, metrics, or data varying over time; fields are not indexed like tags.
- Measurement describes the data category.
- Timestamp specifies observation time.

Example schema:

```text
environment,sensor_id=sensor-17,site=warehouse-a temperature_c=24.125 1796631330123000000
```

In this example, `sensor_id` and `site` are filter dimensions; `temperature_c` is the measured value. If every request adds a unique `request_id` tag, series count can grow rapidly without helping normal time-series queries.

### 7.2. Understand Cardinality Before Permitting Arbitrary Tags

A series is defined by measurement plus tag set combination. Each new tag combination can create a new series. Therefore:

- Never use timestamps, per-request UUIDs, trace IDs, emails, or free-form text as tags.
- Allow only fixed tag keys defined by the schema.
- Validate tag values against known value domains.
- `sensor_id` can be a useful tag if sensor count and query patterns fit; with millions of IDs, measure cardinality and evaluate the design beforehand.
- Never accept an arbitrary map of tag keys from clients and feed them straight into `Point`.

There is no single safe cardinality number for every instance; evaluate series count, RAM, schema, ingest rate, and query workload on the actual deployment configuration.

### 7.3. Whitelist Measurements, Fields, and Buckets

Do not let clients supply arbitrary bucket, measurement, or field names. Those values determine resource scope and schema.

In the example API:

- Bucket comes from `InfluxProperties`.
- Measurement is constant `environment`.
- Field is constant `temperature_c`.
- Tag keys are `sensor_id` and `site`.

If the product supports multiple metric types, map an approved enum/registry to fixed schemas. Never build measurement or field names directly from request strings.

## 8. Writing Points After Validation

### 8.1. Complete Integrated Service

```java
package example.telemetry.service;

import java.math.BigDecimal;
import java.time.Instant;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import org.springframework.stereotype.Service;

import example.telemetry.api.TemperatureRequest;
import example.telemetry.config.InfluxProperties;

@Service
public class TemperatureService {

    private final InfluxDBClient client;
    private final InfluxProperties properties;
    private final TimestampPolicy timestampPolicy;
    private final TemperatureNormalizer normalizer;

    public TemperatureService(
            InfluxDBClient client,
            InfluxProperties properties,
            TimestampPolicy timestampPolicy,
            TemperatureNormalizer normalizer) {
        this.client = client;
        this.properties = properties;
        this.timestampPolicy = timestampPolicy;
        this.normalizer = normalizer;
    }

    public void accept(TemperatureRequest request) {
        Instant observedAt = timestampPolicy.validate(
            request.observedAt().toInstant()
        );
        BigDecimal celsius = normalizer.toCelsius(request);

        Point point = Point.measurement("environment")
            .addTag("sensor_id", request.sensorId())
            .addField("temperature_c", celsius.doubleValue())
            .time(observedAt, WritePrecision.NS);

        if (request.site() != null && !request.site().isBlank()) {
            point.addTag("site", request.site());
        }

        WriteApiBlocking writeApi = client.getWriteApiBlocking();
        writeApi.writePoint(
            properties.bucket(),
            properties.org(),
            point
        );
    }
}
```

The example uses `WritePrecision.NS` because the DTO contract allows nanosecond-resolution timestamps. If sensors only provide milliseconds, pick `WritePrecision.MS` to use the coarsest matching precision and ensure accurate timestamp conversion. Never send epoch milliseconds while declaring `NS` precision, because the timestamp will be misinterpreted.

`WriteApiBlocking` waits for the write operation to finish on the calling thread and writes directly without batching/backpressure like asynchronous `WriteApi`. It suits simple examples or low traffic. For high-throughput ingest, use the batching Write API with configured batch/flush/retry and bounded queues; do not block controller threads uncontrollably.

### 8.2. Handling Write Errors

Distinguish the error types:

| Error | Meaning | Handling Direction |
|---|---|---|
| 400/line protocol or schema error | Invalid payload/Point | Do not retry indefinitely; log with correlation ID and no secrets |
| 401 | Invalid or expired token | Check secrets and rotation |
| 403 | Token lacks bucket write permission | Grant write permission to the proper bucket |
| 429 or overload error | Server/client throttled | Bounded backoff, reduce concurrency |
| Timeout/network error | Unknown whether server received the point | Controlled retries and idempotency design |

InfluxDB identifies points by measurement, tag set, and timestamp. When retrying the same point identity, matching field keys can be overwritten/merged per duplicate point rules. Therefore, keep timestamps and tag sets consistent; if per-event deduplication is required, store an event identifier as a field or manage idempotency at the application layer rather than adding a UUID tag to every point.

## 9. Bounding Query Scope and Resources

### 9.1. Mandatory Time Range

Flux requires `range()` when querying time-series data. Queries without a time range are unbounded and can consume huge resources; InfluxDB protects queries by requiring explicit ranges.

Example one-hour limit:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
```

Never accept raw Flux from public requests. The application should own query templates, while callers provide only validated filters and bounded time limits.

### 9.2. Validating from/to in the Service

If the API allows callers to choose a time range:

```java
public void validateQueryWindow(
        Instant from,
        Instant to,
        InfluxProperties properties,
        Instant now) {

    if (from == null || to == null || !from.isBefore(to)) {
        throw new IllegalArgumentException(
            "from must be before to"
        );
    }

    if (to.isAfter(now.plus(properties.maxFutureSkew()))) {
        throw new IllegalArgumentException(
            "to is too far in the future"
        );
    }

    if (from.isBefore(now.minus(properties.maxPastAge()))) {
        throw new IllegalArgumentException(
            "from is older than the accepted query window"
        );
    }

    if (java.time.Duration.between(from, to)
            .compareTo(properties.maxQueryRange()) > 0) {
        throw new IllegalArgumentException(
            "requested time range exceeds max-query-range"
        );
    }
}
```

In a real controller, map this validation failure to `400 Bad Request` or `422 Unprocessable Entity` per the API contract; never return stack traces or internal Flux queries to callers.

### 9.3. Building Flux Time Literals from Validated Instant

If a query uses absolute timestamps, format `Instant` as RFC3339 UTC:

```java
import java.time.Instant;
import java.time.format.DateTimeFormatter;

String start = DateTimeFormatter.ISO_INSTANT.format(from);
String stop = DateTimeFormatter.ISO_INSTANT.format(to);

String flux = """
    from(bucket: "telemetry")
        |> range(start: %s, stop: %s)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
    """.formatted(start, stop);
```

In this example, `from` and `to` are already validated `Instant` values, so they cannot carry arbitrary Flux syntax from users. Bucket and field names are validated constants/schema values. If those values come from configuration, validate them at startup as well.

### 9.4. Resource Budgets Should Have Multiple Layers

| Resource | How to Bound | Reason |
|---|---|---|
| Ingest history depth | `max-past-age` | Prevents mis-timestamped data or out-of-policy backfills |
| Future skew | `max-future-skew` | Prevents wrong sensor clocks from placing points in the future |
| Query span | `max-query-range` and `range()` | Prevents scanning overly wide ranges |
| Points per request | `@Size(max=...)` | Limits payload size and memory |
| HTTP body size | Cap at gateway/container | Rejects oversized payloads before deserialization |
| Connect/read/write durations | HTTP client timeouts | Releases threads when server/network is slow |
| Concurrent requests | Rate limit/bulkhead/bounded executor | Prevents request storms and thread exhaustion |
| Async write queue | Bounded queue and batch size | Prevents unbounded accumulation when InfluxDB is slow |
| Cardinality | Schema/tag allowlists | Prevents uncontrolled creation of new series |

A single bound is not enough. For instance, batches of 1000 points sent concurrently by thousands of clients can still overwhelm the application. Coordinate request rates, concurrency, batching, timeouts, and InfluxDB capacity.

## 10. Checking Units and Timezones in Queries/Reports

### 10.1. Keep UTC in Storage, Convert Timezones on Display

`Instant` is the right choice for domain timestamps. When returning data to users in Vietnam, convert to `Asia/Ho_Chi_Minh` in the response layer:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant storedTime = Instant.parse("2026-12-07T03:15:30.123Z");
ZonedDateTime vietnamTime = storedTime.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
);
```

Never manually add `7 hours` to a timestamp before writing. UTC offsets are a display rule; `Instant` already represents an absolute point in time.

### 10.2. Do Not Infer Units from Dashboard Titles

If the `temperature_c` field is normalized to Celsius, dashboards must display °C. If the API response returns `temperature_c`, field names and metadata must agree. Never relabel as °F only in the frontend without converting values.

For ratio quantities, specify conventions clearly:

- `0.75` or `75` for 75%?
- `0.21` or `21` for 21% oxygen?
- Pressure stored in Pa or kPa?

Pick one convention and document it in the schema/API contract. Ambiguous units cause 100x, 1000x, or sign/offset errors without necessarily making queries fail.

### 10.3. Do Not Mix Raw and Normalized Values

If both original and normalized values must be stored, name fields clearly:

```text
environment,sensor_id=sensor-17 temperature_c=24.125,source_value=75.425,source_unit="FAHRENHEIT" 1796631330123000000
```

This is an illustrative example; `source_unit` is a string field rather than a tag. If filtering/grouping by source type is frequent, a low-cardinality tag may be considered. Do not duplicate fields just to store data without an audit requirement.

## 11. Consistent Validation Error Handling

An ingest API should distinguish structural errors from business errors:

| Error Category | Suggested HTTP Status | Example |
|---|---:|---|
| Malformed JSON/missing field/wrong type | 400 | `observedAt` cannot be parsed |
| Valid type but out of domain | 422 | Timestamp too old, temperature outside sensor bounds |
| Over request/rate limit | 413 or 429 | Oversized batch or caller exceeded rate limit |
| InfluxDB temporarily unavailable | 503 | Timeout/network/server unavailable |
| Invalid server configuration | 500 at startup/health check | Invalid bucket/org/token |

Do not return HTTP 202 if the application writes synchronously and the write failed. When using an async queue, return 202 only after safely accepting and storing in the queue per contract; the response informs callers of acceptance, not that the point has been persisted in InfluxDB.

A `@RestControllerAdvice` can map `MethodArgumentNotValidException` and `ResponseStatusException` into a uniform error response without leaking tokens, internal URLs, or stack traces.

## 12. Testing Data Boundaries

### 12.1. Unit Conversion Tests

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class TemperatureNormalizerTest {

    private final TemperatureNormalizer normalizer =
        new TemperatureNormalizer();

    @Test
    void convertsFahrenheitToCelsius() {
        TemperatureRequest request = new TemperatureRequest(
            "sensor-17",
            java.time.OffsetDateTime.parse("2026-12-07T10:00:00+07:00"),
            new BigDecimal("77"),
            TemperatureUnit.FAHRENHEIT,
            "warehouse-a"
        );

        assertEquals(
            new BigDecimal("25.000"),
            normalizer.toCelsius(request)
        );
    }
}
```

### 12.2. Timezone Tests

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.time.OffsetDateTime;

import org.junit.jupiter.api.Test;

class TimestampParsingTest {

    @Test
    void offsetsRepresentTheSameInstant() {
        Instant local = OffsetDateTime
            .parse("2026-12-07T10:15:30.123+07:00")
            .toInstant();
        Instant utc = OffsetDateTime
            .parse("2026-12-07T03:15:30.123Z")
            .toInstant();

        assertEquals(utc, local);
    }
}
```

### 12.3. Testing Timestamp Policy with a Fixed Clock

Do not wait for real time to elapse in tests. Construct `Clock.fixed(...)` and test:

- Timestamp exactly at the `maxPastAge` boundary.
- Timestamp one nanosecond older than the limit.
- Timestamp exactly at `maxFutureSkew`.
- Timestamp beyond the future limit.
- Timestamp equal to `now`.

Boundary tests catch mistakes like using `>` instead of `>=`, or inverted comparisons.

### 12.4. API and InfluxDB Tests

Test layer by layer:

1. Unit tests for DTO validation, converters, and time policy.
2. MVC tests verifying invalid payloads are rejected before invoking the service.
3. Integration tests using an InfluxDB 2.x test instance/container to verify points are written to the right bucket, timestamp, tags, and fields.
4. Load tests for batch limits, query windows, concurrency, and timeouts.
5. Retry/duplicate tests ensuring no corrupt data is produced when the client misses the response of the initial write.

Do not check only HTTP 200/202. Query back a small time range and verify the normalized timestamp and value.

## 13. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Points shifted by 7 hours | Writing local time as UTC or applying offset twice | Accept `OffsetDateTime`, convert to `Instant`, store UTC |
| Points appear in 1970 | Epoch milliseconds sent with nanosecond precision | Declare `WritePrecision.MS` or convert units properly |
| Dashboard temperature off by 32/1.8x | Mixing °F and °C in one field | Normalize before writing; field has clear unit |
| Values multiplied by 100 | Inconsistent `0.75` vs `75` for percentages | Standardize on one canonical convention |
| InfluxDB queries unexpectedly slow | Query time range too wide or high tag cardinality | Bound range, review schema and tag combinations |
| Token errors after deploy | Secret not injected or token expired/lacks permissions | Validate config at startup and verify read/write scopes |
| Requests cause memory growth | Unbounded batch/body or unbounded write queue | Cap DTO, body, queue, and concurrency |
| API hangs when InfluxDB is slow | Blocking write/query without proper timeouts | Configure HTTP timeouts and bulkheads |
| Retries duplicate or overwrite data | Client unsure whether initial write succeeded | Design point identity/idempotency and backoff retries |
| Unexpected number of series created | Using request IDs or free-form text as tags | Allow only approved tag keys/values |
| Backfilled data immediately expired | `max-past-age` exceeds bucket retention | Align ingest policy with bucket retention |
| Query returns no results | Wrong field/unit filter or timezone-shifted range | Verify schema, canonical units, and RFC3339 bounds |

## 14. Lab: Fully Validated Temperature Ingestion API

### Step 1 — Configure

Declare URL, token, org, bucket, and limits in `application.yml`. Ensure bucket `telemetry` exists and the token has write permission.

### Step 2 — Create DTO and Validation

Use `TemperatureRequest` from section 4.1 and annotate `@Valid` on the controller. Test requests missing `sensorId`, missing `unit`, invalid characters in `sensorId`, and `value` with excessive decimal digits.

### Step 3 — Test Timestamps

Send two requests:

```json
{
  "sensorId": "sensor-17",
  "observedAt": "2026-12-07T15:15:30.123+07:00",
  "value": 77,
  "unit": "FAHRENHEIT",
  "site": "warehouse-a"
}
```

```json
{
  "sensorId": "sensor-17",
  "observedAt": "2026-12-07T15:15:30.123",
  "value": 77,
  "unit": "FAHRENHEIT",
  "site": "warehouse-a"
}
```

The first request includes an offset and converts to `Instant`. The second request lacks an offset; parser/validation must reject it rather than guessing the server's timezone.

The 2026-12-07 timestamps are illustrative lab data. When running on another date, replace the valid request timestamp with a current time inside the configured ingest window; keep the second request without an offset to verify the parser.

### Step 4 — Verify Normalization

Send `77 FAHRENHEIT`; the service must convert it to `25.000 °C` before writing the `temperature_c` field. Send values outside the sensor's range and confirm the service returns a business error.

### Step 5 — Verify the Point in InfluxDB

Query with Flux:

```flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r.sensor_id == "sensor-17" and
        r._field == "temperature_c"
    )
    |> last()
```

Verify `_time` matches the request's instant and `_value` is approximately `25.0`. If a query displays local time, change timezone in the UI/report; never alter stored timestamps.

### Step 6 — Test Resource Bounds

Test:

- Batch exceeding `max-points-per-request`.
- Query range larger than `max-query-range`.
- Timestamp older than `max-past-age`.
- Future timestamp exceeding `max-future-skew`.
- Multiple concurrent requests exceeding the rate limit.

Verify requests are rejected before generating unnecessary queries or writes.

## 15. Production Checklist

- [ ] Locked InfluxDB OSS 2.x and compatible Java Client.
- [ ] Spring Boot 3.x uses Jakarta Validation and configuration properties are scanned.
- [ ] URL, token, org, bucket, and timeouts are bound via `@ConfigurationProperties`.
- [ ] Invalid configuration fails fast on startup.
- [ ] InfluxDB client is a singleton bean and closes on shutdown.
- [ ] Tokens are absent from source code, logs, and query strings.
- [ ] DTOs enforce constraints on required fields, length, characters, and types.
- [ ] Input timestamps include offset/zone; domain uses `Instant`.
- [ ] Past and future timestamp bounds are enforced against `Clock`.
- [ ] Units are validated and normalized to one canonical unit.
- [ ] Value ranges are defined per sensor/metric type.
- [ ] Timestamp precision matches source resolution.
- [ ] Measurement/field/tag keys are whitelisted.
- [ ] Tag values contain no request IDs or unbounded free-form text.
- [ ] Batch size, HTTP body size, query range, timeouts, and concurrency have explicit budgets.
- [ ] Flux queries always include `range()` and never accept raw client queries.
- [ ] Backfill policy aligns with bucket retention.
- [ ] Retries use backoff and avoid non-idempotent side effects.
- [ ] Unit tests cover conversion/timezone/time-window, and integration tests verify writes/reads.

## 16. Key Takeaways and Reference Documentation

- Validate structure with Bean Validation, semantics in the service, and resource budgets before querying/writing.
- Use `@ConfigurationProperties` to bind typed configuration; `@Validated` enables Jakarta Validation. Spring Boot supports `Duration` syntax like `10s`, `2m`, `1d`.
- Accept offset-aware timestamps via `OffsetDateTime`, convert to `Instant`, and store UTC.
- InfluxDB stores timestamps as epoch nanoseconds; Line Protocol precision must match the actual timestamp units.
- Use one canonical unit per field; never mix Celsius/Fahrenheit or `0..1` and `0..100` percentages.
- Tags are indexed and suit filter/group dimensions; unbounded tags rapidly inflate cardinality.
- Flux requires `range()`; unbounded queries consume excessive resources and are blocked by InfluxDB.
- `WriteApiBlocking` is synchronous with no batching/backpressure; high throughput requires the batching Write API and bounded queues.
- Ingest age, future skew, query range, batching, timeouts, concurrency, and retention limits must align.
- Java Client 2.x uses v2/Flux APIs; InfluxDB 3 Core requires v3 client/query APIs.

Official documentation:

1. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — `@ConfigurationProperties`, relaxed binding, Duration conversion, and validation.
2. [InfluxDB Java Client — GitHub](https://github.com/influxdata/influxdb-client-java) — 2.x Java client, setup, and usage.
3. [InfluxDBClientOptions.Builder Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClientOptions.Builder.html) — URL, token, org, bucket, and OkHttp configuration.
4. [Point Javadoc](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/Point.html) — `Point.time(Instant, WritePrecision)` and fields/tags.
5. [WriteApiBlocking Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApiBlocking.html) — synchronous write behavior and differences from the batching API.
6. [InfluxDB OSS 2 — Line Protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — timestamps, precision, and measurement/tag/field structure.
7. [InfluxDB OSS 2 — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/) — batching, precision, and gzip.
8. [InfluxDB OSS 2 — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — choosing tags/fields and controlling cardinality.
9. [InfluxDB OSS 2 — Query with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/) — `range()` requirements and limits on unbounded queries.
10. [InfluxDB OSS 2 — Time and timezone queries](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/time-and-timezone/) — UTC timestamps and timezone presentation.
