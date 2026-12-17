# Building a Java or Spring Boot Application to Write, Query, and Handle Errors

> **Chapter:** End-to-End Practice  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Build a Java/Spring Boot application that connects to the right InfluxDB generation, maps business data into time-series points, writes data reliably, queries and maps results into Java objects, handles synchronous/asynchronous errors, manages client lifecycles, and runs end-to-end tests.

## 1. Objectives and Practice Architecture

A Java application integrating with InfluxDB typically has two primary paths:

1. **Write path:** receives metrics/sensors/events from an API, message consumer, or scheduled job; validates data; attaches measurement, tags, fields, and event timestamp; writes synchronously or in batches.
2. **Query path:** receives read requests; bounds the time range; constructs queries in the version's language and API; reads results; maps them into DTOs/responses.

The application should keep business logic in the service/repository layer while managing the InfluxDB client as a shared resource via Spring. Never create a new connection per HTTP request. Repeatedly instantiating clients increases connection, thread, and socket overhead and makes resource closing/flushing difficult to control.

~~~mermaid
flowchart LR
    A["REST API / Message consumer / Scheduler"] --> B["Validation + domain service"]
    B --> C["Telemetry mapper"]
    C --> D["InfluxDB Java client"]
    D --> E["InfluxDB write API"]
    E --> F["Bucket / Database"]
    F --> G["Query API"]
    G --> D
    D --> H["FluxRecord / PointValues / QueryResult"]
    H --> I["DTO / Aggregation / Response"]
    J["Secret manager + configuration"] --> D
    K["Metrics + logs + tracing"] --- B
    K --- D
~~~

The running example models a factory with temperature sensors. The application receives:
- `deviceId`: device identifier.
- `site`: installation area.
- `celsius`: measured temperature.
- `measuredAt`: timestamp when the measurement occurred.

Data is written as measurement `temperature`, two tags `device`/`site`, field `celsius`, and timestamp `measuredAt`.

## 2. Selecting the Right Java Client per InfluxDB Generation

There is no single Java client that fits all APIs and query engines.

| Server | Recommended Java Client | Write Data | Query Data | Notes |
| --- | --- | --- | --- | --- |
| InfluxDB OSS/Enterprise 1.x | `org.influxdb:influxdb-java` | Line Protocol, Point, BatchPoints | InfluxQL | v1 client best suited for v1 API; supports Java 8+ |
| InfluxDB 1.8 with compatibility API | v1 client or v2 client depending on endpoint | `/write` or `/api/v2/write` | InfluxQL; Flux if Flux endpoint is enabled | Must verify compatibility config and query language |
| InfluxDB OSS 2.x | `com.influxdb:influxdb-client-java` | `WriteApiBlocking` or `WriteApi` | Flux; InfluxQL compatibility when configured | v2 client uses API token, organization, and bucket |
| InfluxDB 3 Core/Enterprise | `com.influxdb:influxdb3-java` | Native v3 Line Protocol API or compatibility API | SQL or InfluxQL via Apache Arrow Flight/gRPC | Do not use v2 client to query native `/api/v2/query` on InfluxDB 3 Core |
| InfluxDB 3 Clustered / Cloud offerings | v3 client with appropriate endpoint config | Some products default to v2 write compatibility | Per API exposed by the product | Verify Flight support, APIs, and permissions on target product |

At the time of writing, official docs/repositories state:
- `influxdb-client-java` version `8.0.0`, requiring Java 17+.
- `influxdb3-java` version `1.11.0`, requiring Java 17 and compatible up to Java 25.
- `influxdb-java` is the v1 client for InfluxDB 1.x and compatibility APIs; InfluxDB 3 uses the v3 client.

These versions are reference points for the examples, not advice to pin fixed version numbers permanently. Before deploying, check releases, Java runtime, server edition, and enabled APIs. Do not mix v1/v2/v3 package imports in the same service without a dedicated adapter layer.

### 2.1. Maven Dependencies

**InfluxDB 1.x:**

~~~xml
<dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
    <version>2.25</version>
</dependency>
~~~

**InfluxDB OSS 2.x:**

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

**InfluxDB 3 Core/Enterprise:**

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

Pick the dependency matching your server. Do not add all three clients just to experiment with endpoints; the packages share similar class names while differing in contracts, authentication, query transports, and result types.

## 3. Designing the Data Contract Before Coding

The client only transports data. Time-series quality depends on how the application designs points.

Line Protocol example:

~~~text
temperature,device=sensor-07,site=plant-a celsius=23.7,humidity=51.2 1735689600000000000
~~~

| Component | Example Value | Meaning |
| --- | --- | --- |
| Measurement/table | `temperature` | Data category |
| Tags | `device=sensor-07`, `site=plant-a` | Grouping/filtering dimensions |
| Fields | `celsius=23.7`, `humidity=51.2` | Measured values |
| Timestamp | `1735689600000000000` | Measurement time, nanoseconds in example |

Rules to enforce in the domain mapper layer:
- Tags are query dimensions with bounded value sets used for filtering/grouping; do not put UUIDs or ever-increasing event IDs into tags unnecessarily.
- Fields store measured values, counters, statuses, or typed payloads.
- Measurement units must be encoded in the field name or schema contract, e.g., `celsius`, `bytes`, `requests_total`.
- Timestamp must reflect the source's event/measurement time. Never replace it with request arrival time if the source provides a trustworthy event time.
- Use Java `Instant` to represent a UTC instant; avoid local date-time strings lacking offsets.
- Field types must remain stable. A `celsius` field must not alternate between numeric and string values.
- If collector arrival time is needed, store `received_at` separately or track ingest delay; do not overwrite event time.

Never use `deviceId` as the measurement name. Measurements should be stable, while the device is a tag. Never add a random `requestId` tag to every point, as cardinality will grow rapidly.

## 4. Building Spring Boot 3 with InfluxDB OSS 2.x

This is the main track of the guide. Spring Boot manages configuration and client lifecycle; services use the client to write and query.

### 4.1. Externalizing Configuration

Example `application.yml`:

~~~yaml
app:
  influx:
    url: ${INFLUX_URL:http://localhost:8086}
    token: ${INFLUX_TOKEN}
    org: ${INFLUX_ORG}
    bucket: ${INFLUX_BUCKET:sensors}
~~~

Tokens must be supplied via environment variables, a secret manager, or secret mounts. Never commit real tokens to Git, log tokens, or embed tokens in URLs.

Create the configuration record:

~~~java
package com.example.telemetry.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
        String url,
        String token,
        String org,
        String bucket
) {
}
~~~

### 4.2. Creating a Singleton Client Bean with Proper Lifecycle Closing

~~~java
package com.example.telemetry.config;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDBClient(InfluxProperties properties) {
        return InfluxDBClientFactory.create(
                properties.url(),
                properties.token().toCharArray(),
                properties.org(),
                properties.bucket()
        );
    }
}
~~~

Key points:
- Create one shared client in the application context.
- Never instantiate a client inside a controller or on every repository call.
- `destroyMethod = "close"` ensures Spring closes the client on application shutdown.
- Closing the client releases connections/resources and handles asynchronous write buffers per client lifecycle.
- If using multiple buckets within the same organization, share one client and specify the bucket/org on the write API call; there is no need for a separate client per bucket.
- When rotating secrets/endpoints, apply a controlled reload/restart procedure.

### 4.3. Writing a Synchronous Point-Writing Service

Example return model:

~~~java
package com.example.telemetry.model;

import java.time.Instant;

public record TemperatureReading(
        Instant measuredAt,
        String deviceId,
        String site,
        double celsius
) {
}
~~~

Service:

~~~java
package com.example.telemetry.service;

import com.example.telemetry.config.InfluxProperties;
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import org.springframework.stereotype.Service;

import java.time.Instant;

@Service
public class TemperatureService {

    private final InfluxDBClient client;
    private final InfluxProperties properties;

    public TemperatureService(
            InfluxDBClient client,
            InfluxProperties properties
    ) {
        this.client = client;
        this.properties = properties;
    }

    public void record(
            String deviceId,
            String site,
            double celsius,
            Instant measuredAt
    ) {
        if (deviceId == null || deviceId.isBlank()) {
            throw new IllegalArgumentException("deviceId is required");
        }
        if (site == null || site.isBlank()) {
            throw new IllegalArgumentException("site is required");
        }
        if (!Double.isFinite(celsius)) {
            throw new IllegalArgumentException("celsius must be finite");
        }
        if (measuredAt == null) {
            throw new IllegalArgumentException("measuredAt is required");
        }

        Point point = Point.measurement("temperature")
                .addTag("device", deviceId)
                .addTag("site", site)
                .addField("celsius", celsius)
                .time(measuredAt, WritePrecision.NS);

        WriteApiBlocking writeApi = client.getWriteApiBlocking();
        writeApi.writePoint(
                properties.bucket(),
                properties.org(),
                point
        );
    }
}
~~~

`WriteApiBlocking` waits for the request result and lets callers catch exceptions at the write call site. This suits operations that need server write confirmation before returning a response, though it blocks the request thread during network/server processing.

If using millisecond timestamps, pass `WritePrecision.MS` and matching units. Never extract `Instant.toEpochMilli()` and declare `NS`; mismatched precision places points at unintended timestamps.

### 4.4. Querying with Flux and Mapping Results

Example fetching up to 100 temperature readings from the past hour:

~~~java
package com.example.telemetry.service;

import com.example.telemetry.model.TemperatureReading;
import com.influxdb.client.InfluxDBClient;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Service
public class TemperatureQueryService {

    private final InfluxDBClient client;

    public TemperatureQueryService(InfluxDBClient client) {
        this.client = client;
    }

    public List<TemperatureReading> latest() {
        String flux = """
                from(bucket: "sensors")
                  |> range(start: -1h)
                  |> filter(fn: (r) =>
                      r._measurement == "temperature" and
                      r._field == "celsius"
                  )
                  |> keep(columns: ["_time", "_value", "device", "site"])
                  |> sort(columns: ["_time"], desc: true)
                  |> limit(n: 100)
                """;

        List<TemperatureReading> readings = new ArrayList<>();

        List<FluxTable> tables = client.getQueryApi().query(flux);
        for (FluxTable table : tables) {
            for (FluxRecord record : table.getRecords()) {
                Object rawValue = record.getValueByKey("_value");
                if (!(rawValue instanceof Number number)) {
                    continue;
                }

                Instant time = record.getTime();
                String device = (String) record.getValueByKey("device");
                String site = (String) record.getValueByKey("site");

                readings.add(new TemperatureReading(
                        time,
                        device,
                        site,
                        number.doubleValue()
                ));
            }
        }

        return List.copyOf(readings);
    }
}
~~~

In this example, the bucket name is `sensors` to match the configuration. In real applications, keep the bucket name synchronized between config and queries. If dynamic values must be passed into Flux, use parameterized queries when supported by the server/edition; otherwise, pass only validated and properly escaped values. Never concatenate raw, untrusted HTTP inputs directly into queries.

For very large result sets, do not load everything into a `List`. Use the asynchronous/callback query API to stream records, apply bounded time ranges, limits, and pagination. Synchronous in-memory queries are only appropriate for bounded result sets.

## 5. Asynchronous and Batched Writes in the OSS 2.x Client

The Java v2 client offers two main write modes:

| API | Characteristics | When to Use |
| --- | --- | --- |
| `WriteApiBlocking` | Synchronous write, caller receives errors directly at the call | Requests requiring explicit write outcome, tests, or low/moderate traffic |
| `WriteApi` | Non-blocking, batches points, built-in retry and jitter | High-throughput telemetry where producers do not wait on individual HTTP requests |

Example using the asynchronous API:

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApi;
import com.influxdb.client.write.Point;

public final class AsyncTemperatureWriter {

    private final WriteApi writeApi;
    private final String bucket;
    private final String org;

    public AsyncTemperatureWriter(
            InfluxDBClient client,
            String bucket,
            String org
    ) {
        this.writeApi = client.getWriteApi();
        this.bucket = bucket;
        this.org = org;
    }

    public void enqueue(Point point) {
        writeApi.writePoint(bucket, org, point);
    }
}
~~~

In asynchronous mode, calling `writePoint` only places the point into the client's pipeline; it does not prove the server has persisted it. You must configure batch size, flush interval, retry/backoff, and monitor error callbacks/events per the client version API. On application shutdown, close the client via Spring's lifecycle to flush remaining buffered writes.

Do not treat the client's in-memory buffer as a durable queue. If telemetry must not be lost during a JVM crash or abrupt node termination, use a durable queue/outbox (such as Kafka or a message broker), and have consumers write to InfluxDB and commit offsets only after confirmed writes per your policy.

Do not stack unbounded retry layers. If the SDK already retries a batch, having the application retry the entire request simultaneously can cause traffic amplification. Use bounded retries with exponential backoff and jitter; distinguish transient errors from payload/permission errors.

## 6. Spring Boot Variant for InfluxDB 3 Core/Enterprise

InfluxDB 3 uses a different client package and transport. The native client `influxdb3-java` writes Line Protocol over the HTTP API; SQL/InfluxQL queries run over Apache Arrow Flight via gRPC.

Therefore, network tests that only verify an open HTTP port do not prove the query path works. Reverse proxies, firewalls, service meshes, and TLS termination must support the Flight/gRPC path used by the client.

### 6.1. Dependency and Runtime Requirements

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

The v3 client requires Java 17 and is compatible up to Java 25 per documentation at the time of writing. Certain JDK internals must be opened for Apache Arrow:

~~~bash
java --add-opens=java.base/java.nio=ALL-UNNAMED -jar target/telemetry-service.jar
~~~

On JDK 25 and later, the client repository also requires:

~~~bash
--sun-misc-unsafe-memory-access=allow
~~~

When packaging an executable JAR with the Maven Shade Plugin, merge dependency `META-INF/services` files; client documentation recommends `ServicesResourceTransformer`. With Spring Boot executable JARs, verify the final artifact preserves service-provider metadata and test with `java -jar`, not only inside the IDE.

### 6.2. Configuring the v3 Bean

Example configuration:

~~~yaml
app:
  influx3:
    url: ${INFLUX3_URL:http://localhost:8181}
    token: ${INFLUX3_DATABASE_TOKEN}
    database: ${INFLUX3_DATABASE}
~~~

Record:

~~~java
@ConfigurationProperties(prefix = "app.influx3")
public record Influx3Properties(
        String url,
        String token,
        String database
) {
}
~~~

Bean:

~~~java
@Configuration
@EnableConfigurationProperties(Influx3Properties.class)
public class Influx3Configuration {

    @Bean(destroyMethod = "close")
    public com.influxdb.v3.client.InfluxDBClient influxDB3Client(
            Influx3Properties properties
    ) {
        return com.influxdb.v3.client.InfluxDBClient.getInstance(
                properties.url(),
                properties.token().toCharArray(),
                properties.database()
        );
    }
}
~~~

The token needs read/write permissions on the configured database. In Enterprise, a database resource token does not automatically grant access to system endpoints; do not use a database token for health probes if it lacks the corresponding system permissions.

### 6.3. Writing Points with the v3 Client

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.Point;
import org.springframework.stereotype.Service;

import java.time.Instant;

@Service
public class TemperatureV3Writer {

    private final InfluxDBClient client;

    public TemperatureV3Writer(InfluxDBClient client) {
        this.client = client;
    }

    public void record(
            String deviceId,
            String site,
            double celsius,
            Instant measuredAt
    ) {
        if (!Double.isFinite(celsius)) {
            throw new IllegalArgumentException("celsius must be finite");
        }

        Point point = Point.measurement("temperature")
                .setTag("device", deviceId)
                .setTag("site", site)
                .setField("celsius", celsius)
                .setTimestamp(measuredAt);

        client.writePoint(point);
    }
}
~~~

`writePoint` sends a single point via the v3 client. For Line Protocol batches, `writeRecords` sends multiple records in one request. Explicitly decide whether partial writes should be allowed.

### 6.4. Querying SQL and Managing Streams

Example SQL query mapping `PointValues`:

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.PointValues;
import com.influxdb.v3.client.query.QueryOptions;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

@Service
public class TemperatureV3QueryService {

    private final InfluxDBClient client;

    public TemperatureV3QueryService(InfluxDBClient client) {
        this.client = client;
    }

    public List<String> latestRows() {
        String sql = """
                SELECT time, device, site, celsius
                FROM temperature
                WHERE time >= now() - INTERVAL '1 hour'
                ORDER BY time DESC
                LIMIT 100
                """;

        List<String> rows = new ArrayList<>();

        try (Stream<PointValues> stream =
                     client.queryPoints(sql, QueryOptions.DEFAULTS)) {
            stream.forEach(point -> {
                rows.add(
                        point.getTimestamp()
                                + " device=" + point.getTag("device")
                                + " site=" + point.getTag("site")
                                + " celsius=" + point.getField("celsius", Double.class)
                );
            });
        }

        return List.copyOf(rows);
    }
}
~~~

Query streams must be closed. Use `try-with-resources` to release Arrow Flight/gRPC resources even if the mapper or downstream throws an exception. Do not leave streams open past HTTP response completion unless you have an explicit streaming design.

### 6.5. Parameterized SQL

When filtering by caller-supplied values, use parameterized queries instead of string concatenation:

~~~java
String sql = """
        SELECT time, device, celsius
        FROM temperature
        WHERE device = $device
          AND time >= now() - INTERVAL '1 hour'
        ORDER BY time DESC
        LIMIT 100
        """;

try (Stream<Object[]> rows = client.query(
        sql,
        java.util.Map.of("device", deviceId)
)) {
    rows.forEach(row -> {
        // Map by the column order selected in SELECT.
        // Check runtime types for timestamp/number per driver version.
        processRow(row);
    });
}
~~~

Parameter `$device` is bound through the map. Parameterized queries encourage SQL reuse and mitigate injection risks. Table names, column names, sort directions, or SQL fragments cannot typically be bound as parameters; these identifiers must be hardcoded or chosen from an allowlist.

### 6.6. Partial Writes and Per-Line Errors in v3

The native v3 write API accepts partial batches by default. If some lines have schema/type errors, valid lines may already be ingested while the client receives errors for the rejected lines. Never treat a partial-write exception as proof that the entire batch failed to write.

Handling example:

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.InfluxDBPartialWriteException;
import com.influxdb.v3.client.write.WriteOptions;

import java.util.List;

public void writeBatch(InfluxDBClient client, List<String> lineProtocol) {
    try {
        client.writeRecords(lineProtocol);
    } catch (InfluxDBPartialWriteException exception) {
        exception.lineErrors().forEach(error -> {
            // Log line number and redacted message.
            // Route failed lines to a dead-letter queue if business logic needs repair/resubmission.
            System.err.println(
                    "line=" + error.lineNumber()
                            + " message=" + error.errorMessage()
            );
        });
        throw exception;
    }
}
~~~

If the batch requires all-or-nothing semantics, build `WriteOptions` with `acceptPartial(false)` and pass options into the write call:

~~~java
WriteOptions strictOptions = new WriteOptions.Builder()
        .acceptPartial(false)
        .build();

client.writeRecords(lineProtocol, strictOptions);
~~~

When partial acceptance is disabled, a single rejected line can cause the entire batch to be rejected. Enable this mode only when business logic requires atomic batches; otherwise, handle `lineErrors` explicitly so valid lines are not dropped.

`acceptPartial` applies only to the native v3 write endpoint; when using the v2 compatibility write endpoint, this option is ignored. `noSync` is likewise usable only with the native v3 endpoint on Core/Enterprise and cannot be combined with the v2 write endpoint.

## 7. InfluxDB 1.x: Spring Bean and InfluxQL

For legacy applications running on InfluxDB 1.x, use the v1 client `org.influxdb:influxdb-java`. This API works with databases/retention policies and usually authenticates with username/password.

### 7.1. Connection Bean

~~~java
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InfluxV1Configuration {

    @Bean(destroyMethod = "close")
    public InfluxDB influxDB(
            InfluxV1Properties properties
    ) {
        InfluxDB client = InfluxDBFactory.connect(
                properties.url(),
                properties.username(),
                properties.password()
        );
        client.setDatabase(properties.database());
        return client;
    }
}
~~~

Do not use this example for the InfluxDB OSS 2.x token API or native InfluxDB 3. Those versions use different authentication and resource models.

### 7.2. Writing BatchPoints and Querying InfluxQL

~~~java
import org.influxdb.InfluxDB;
import org.influxdb.dto.BatchPoints;
import org.influxdb.dto.Point;
import org.influxdb.dto.Query;
import org.influxdb.dto.QueryResult;

import java.time.Instant;
import java.util.concurrent.TimeUnit;

public class LegacyTemperatureRepository {

    private final InfluxDB client;
    private final String database;

    public LegacyTemperatureRepository(
            InfluxDB client,
            String database
    ) {
        this.client = client;
        this.database = database;
    }

    public void write(
            String device,
            double celsius,
            Instant measuredAt
    ) {
        Point point = Point.measurement("temperature")
                .time(measuredAt.toEpochMilli(), TimeUnit.MILLISECONDS)
                .tag("device", device)
                .addField("celsius", celsius)
                .build();

        BatchPoints batch = BatchPoints.database(database).build();
        batch.point(point);
        client.write(batch);
    }

    public QueryResult latest() {
        Query query = new Query(
                "SELECT MEAN(\"celsius\") FROM \"temperature\" "
                        + "WHERE time > now() - 1h GROUP BY time(1m)",
                database
        );

        QueryResult result = client.query(query);
        if (result.getError() != null) {
            throw new IllegalStateException(
                    "InfluxQL query failed: " + result.getError()
            );
        }
        return result;
    }
}
~~~

With the v1 client, `QueryResult` may carry an error inside the query response; inspect `getError()` rather than assuming every call returns valid data. When asynchronous batch mode is enabled, flush failures are not necessarily thrown on the `write` call itself; register an error handler via the client API and close the client on shutdown to flush buffers.

InfluxDB 1.8 includes compatibility APIs for `/api/v2/write` and `/api/v2/query` when configured. The v2 client can call some of these compatibility endpoints, though this does not mean full InfluxDB 2 organization/bucket features automatically exist on a 1.x server.

## 8. Building REST Endpoints in Spring Boot

Controllers should handle request intake, validation, and service delegation. Never put Line Protocol formatting, retry logic, or query string assembly directly inside controllers.

Example request:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import java.time.Instant;

public record TemperatureRequest(
        @NotBlank String deviceId,
        @NotBlank String site,
        @NotNull Double celsius,
        @NotNull Instant measuredAt
) {
}
~~~

Controller:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/telemetry")
public class TelemetryController {

    private final TemperatureService service;

    public TelemetryController(TemperatureService service) {
        this.service = service;
    }

    @PostMapping("/temperature")
    public ResponseEntity<Void> record(
            @Valid @RequestBody TemperatureRequest request
    ) {
        service.record(
                request.deviceId(),
                request.site(),
                request.celsius(),
                request.measuredAt()
        );
        return ResponseEntity.noContent().build();
    }
}
~~~

Add `spring-boot-starter-validation` if the project lacks a validation provider. In the example above, the service still validates `Double.isFinite` because `NaN` and infinity are not valid measurements.

For synchronous writes, return `204 No Content` only after the client confirms success. If the service merely enqueues into an in-memory asynchronous buffer, a response does not guarantee durable persistence. If the API returns `202 Accepted`, clearly document whether the request entered a durable queue or only an in-process buffer.

## 9. Handling Errors by Source

Never catch every exception and log a generic `"InfluxDB error"` line. Distinguish data errors, permission errors, resource errors, transient errors, and query errors.

| Symptom / Status | Possible Cause | Action |
| --- | --- | --- |
| 400 Bad Request | Malformed Line Protocol, field type conflict, invalid query syntax, missing parameters | Inspect payload/schema/query; do not retry verbatim |
| 401 Unauthorized | Invalid token/password, expired token, wrong auth scheme | Verify secret and endpoint |
| 403 Forbidden | Valid credentials lacking database/bucket/system permissions | Grant exact READ/WRITE scope; avoid granting admin tokens indiscriminately |
| 404 Not Found | Wrong path, nonexistent database/bucket/org, or wrong server | Verify URL, API version, and resource |
| 413 Payload Too Large | Batch exceeds proxy/server limits | Split batches and tune body limits deliberately |
| 429 Too Many Requests | Rate limit, WAL/write buffer, or server overload | Backoff with jitter, reduce concurrency, monitor queues |
| 500/502/503/504 | Server error, gateway, upstream, or timeout | Bounded retry if operation is safe; check backend |
| Timeout with uncertain write outcome | Server may have persisted write while response was lost | Retry with the same point identity/timestamp; do not mint a new timestamp |
| v3 Partial Write | Some lines valid, some lines rejected | Inspect line errors; process line-by-line and dead-letter if needed |

### 9.1. Synchronous Write Errors in the v2 Client

`WriteApiBlocking` allows catching errors directly at the write call:

~~~java
import com.influxdb.exceptions.InfluxException;

try {
    client.getWriteApiBlocking().writePoint(point);
} catch (InfluxException exception) {
    // Log sanitized status/message along with request/correlation ID.
    // Translate to a domain exception for controller handling.
    throw new TelemetryStoreException(
            "Cannot persist temperature point",
            exception
    );
}
~~~

Never expose stack traces or internal response bodies to API callers. Logs should include bucket, operation, server alias, request ID, and status if available; never log tokens.

### 9.2. Asynchronous Write Errors

With `WriteApi`, the enqueue call does not wait for HTTP flushes. Therefore a `try/catch` around `writeApi.writePoint(...)` will not catch subsequent server errors. Subscribe to client error callbacks/events and track retries, batch failures, and dropped points. If write confirmation is needed before responding, use the blocking API or wait on an explicit acknowledgement mechanism.

### 9.3. Query Errors

Queries can fail due to syntax, overly broad time ranges, write-only tokens, timeouts, or unreachable Flight/gRPC paths on InfluxDB 3. For synchronous queries, handle exceptions in the service layer; for asynchronous queries, supply both error and completion callbacks.

Do not treat 0 returned rows as a connection failure. Zero rows can be a valid outcome when no points exist in the time range or tag filters exclude them.

## 10. Retries, Idempotency, and Preventing Data Loss

Retries are essential for transient network errors and load spikes, but poor retry logic can introduce duplicates or amplify load.

### 10.1. Retry Policy

| Error Class | Retry? | Rule |
| --- | --- | --- |
| 400/401/403/404 | No automatic retry | Fix payload, credentials, permissions, or resource |
| 413 | Conditional | Split into smaller batches and resend |
| 429 | Yes | Exponential backoff + jitter; throttle send rate |
| 500/502/503/504 | Bounded | Retry if server/client operation is recoverable |
| Network timeout/reset | Conditional | Treat write status as unknown; preserve point identity |
| Partial write | Do not blindly resend full batch | Handle failed lines or enforce all-or-nothing |

Never retry infinitely. Configure max attempts, total retry duration, and a dead-letter path for unpersistable data.

### 10.2. Preserving Stable Point Identity

InfluxDB identifies a point by measurement/table, tag set, and timestamp. If a write times out after the server already received the payload:
- Retrying with the same measurement, tag set, timestamp, and field values targets the same point identity.
- Minting a new timestamp on each retry turns retries into distinct points and causes double counting.
- If two producers write the same point identity with different field values, values may merge/overwrite according to engine semantics.

For events needing strict deduplication, include an event ID/sequence in the business design and deduplicate upstream. Never expect timestamps alone to resolve every duplicate event.

### 10.3. Durable Queues and Backpressure

Client batch buffers reduce HTTP requests, but typically reside in process memory. When zero data loss is required:
1. Receive the event and persist it to a durable queue/outbox.
2. Have consumers read events in the required order.
3. Map events to points with stable event timestamps.
4. Send batches to InfluxDB.
5. Acknowledge the queue only after successful writes or dead-lettering failures.
6. Monitor lag, retry counts, and queue depth.

Enforce queue limits and backpressure to avoid exhausting RAM during an InfluxDB outage. Never silently drop telemetry when buffers fill.

## 11. Controlling Queries and Returned Data

A safe query API must constrain:
- Maximum time range.
- Number of series or devices queried.
- Row count / limit.
- Allowed return fields.
- Concurrency and query timeouts.
- Token read permissions.

For OSS 2.x, Flux queries should always specify a bounded `range()` and filter measurement/field/tag early. For InfluxDB 3, SQL queries should filter by `time`, select only needed columns, limit rows, and use parameterized SQL for input values.

Never concatenate `deviceId`, sort expressions, or SQL fragments from HTTP inputs into query text. Parameter binding applies only to values; table and column names must come from allowlists or trusted config.

When queries return large volumes:
- Use asynchronous/streaming APIs.
- Process records sequentially or in small batches.
- Close streams/cancellables if the client disconnects.
- Avoid holding millions of rows in a heap `List`.
- Enforce timeouts and bounded time ranges.

## 12. Application Security and InfluxDB Permissions

Use separate tokens per workload:
- Telegraf writer: WRITE only to required buckets/databases.
- Spring Boot writer: WRITE only to application data.
- Dashboard/query service: READ only.
- Health monitor: appropriate system permissions if calling InfluxDB 3 Enterprise system endpoints.

In InfluxDB 2.x, tokens are scoped to an organization and bucket permissions. In InfluxDB 3 Enterprise, database resource tokens and system resource tokens are distinct scopes. In InfluxDB 1.x, create users with per-database READ/WRITE privileges.

Requirements:
- Use HTTPS exclusively in production.
- Verify TLS certificates; never disable certificate verification to bypass errors.
- Store tokens/passwords in a secret manager.
- Rotate tokens systematically; update the application before revoking old credentials.
- Never log `Authorization` headers, tokens, passwords, or sensitive query strings.
- Never grant Operator/Admin tokens to services that only write/read telemetry.
- Restrict outbound application network traffic to the intended InfluxDB endpoints.

## 13. Operating the Client in Spring Boot

### 13.1. Lifecycle

The client is an application-scoped resource:
- Initialize when the Spring context creates the bean.
- Reuse across services.
- Close on Spring context shutdown.
- Never call `close()` after each query or write.
- Do not let client streams or async writers outlive bean closure.

When using an async writer, establish clear ownership of flushing/closing. During Spring shutdown, close the client before the process exits so pending batches are handled per SDK semantics.

### 13.2. Timeouts and Connection Behavior

Set timeouts according to application SLAs. Long reporting queries and short write batches may need different timeouts. With InfluxDB 3, queries travel over gRPC/Arrow Flight, so verify gRPC timeouts, TLS, and routing separately; HTTP write timeouts do not reflect query timeouts.

Never raise timeouts indefinitely to mask unbounded queries. Fix the query first, then tune timeouts using measured latencies.

### 13.3. Observability

Applications should emit their own metrics instead of assuming the Java client exposes full business telemetry:

| Application Metric | Meaning |
| --- | --- |
| `influx_write_attempt_total` | Number of write attempts |
| `influx_write_success_total` | Number of successful writes |
| `influx_write_failure_total` | Number of failed writes |
| `influx_write_retry_total` | Number of retries |
| `influx_write_partial_total` | Batches encountering partial writes |
| `influx_write_latency` | Write latency |
| `influx_query_latency` | Query latency |
| `influx_query_rows` | Number of returned rows |
| `telemetry_queue_depth` | Pending events in queue |
| `telemetry_oldest_event_age` | Age of oldest queued event |
| `telemetry_dropped_total` | Number of dropped events |

Log with structured fields: operation, server alias, database/bucket, measurement, request ID, duration, status, and retry attempt. Never log raw points containing sensitive payloads or tokens.

## 14. End-to-End Testing

Use a dedicated InfluxDB test instance, separate bucket/database, and test tokens. Never write test fixtures to production. Tests must verify the write path, query path, and lifecycle.

### 14.1. Startup Connection Checks

- Read URL, org, bucket/database, and token from environment/secrets.
- Verify URL and TLS.
- Execute a health/readiness check using the endpoint matching the server version.
- Never print tokens in startup logs.
- For InfluxDB 3, verify both the HTTP write path and Flight/gRPC query path.

### 14.2. Write-Read Round-Trip Test

1. Construct a point with tag `device=test-sensor`, field `celsius`, and a fixed timestamp.
2. Write using the selected client.
3. Query a time range surrounding that timestamp.
4. Verify measurement/table, tags, field type, and timestamp.
5. Verify the point landed in the expected bucket/database.
6. Verify the token is restricted to expected resource permissions.

Never assert solely on HTTP success; always query back to confirm data is readable.

### 14.3. Error Testing

| Test | How to Trigger | Expected Outcome to Verify |
| --- | --- | --- |
| Invalid token | Supply invalid token in test | Auth error detected; secret not logged |
| Insufficient permissions | Attempt write with READ-only token | Permission error translated into clear operational error |
| Wrong resource | Point to nonexistent bucket/database | Resource error distinguished from network error |
| Invalid payload | Incompatible field type for schema | Application does not retry infinitely |
| v3 Partial write | Send batch with one malformed line | `lineErrors` parsed and valid lines confirmed ingested |
| Timeout | Drop test network or inject proxy fault | Bounded retry preserving timestamp |
| Server unavailable | Stop test server | Queue/backpressure and alerts trigger |
| Overly broad query | Omit time range in controlled test | Guardrail rejects or bounds query |
| Shutdown | Stop Spring context with pending writes | Client closes via lifecycle; pending behavior verified |

### 14.4. Schema and Timestamp Tests

- Numeric fields must query back as numeric types.
- Tags must appear with exact keys and values.
- Timestamps sent as `Instant` must match expected instants.
- Test millisecond/nanosecond precisions and verify no unit skew.
- Resend identical point identity to verify merge/overwrite semantics.
- Prevent unbounded tag cardinality growth from random test IDs.

## 15. End-to-End Deployment Workflow

A repeatable deployment roadmap:

**Step 1 — Lock Down the Server Contract**
- Identify InfluxDB 1.x, OSS 2.x, 3 Core/Enterprise, or Cloud/Clustered.
- Confirm API endpoints, query language, auth scheme, and Java runtime.
- Select the exact client artifact.

**Step 2 — Lock Down the Schema**
- Choose measurement/table.
- Choose tags with reasonable cardinality.
- Choose fields and stable data types.
- Choose timestamp/event-time contract and precision.

**Step 3 — Provision Config and Tokens**
- Create database/bucket before starting the app.
- Issue least-privilege tokens.
- Place URL/token/org/bucket in environment/secret manager.
- Configure TLS and network routes.

**Step 4 — Create the Spring Bean**
- Bind configuration with `@ConfigurationProperties`.
- Instantiate one client bean.
- Declare `destroyMethod = "close"`.
- Never instantiate clients inside request handlers.

**Step 5 — Implement Services/Repositories**
- Validate DTOs/domain objects.
- Map points via Point builders or Line Protocol.
- Use event timestamps.
- Choose blocking or async writer per SLA.
- Record errors and metrics.

**Step 6 — Implement Query Services**
- Use Flux for OSS 2.x; SQL/InfluxQL via v3 client for InfluxDB 3.
- Filter time range and tags early.
- Parameterize values where supported.
- Limit rows and close streams.

**Step 7 — Test**
- Write-read round trip.
- Test permissions, invalid payloads, and timeouts.
- Test retries/idempotency.
- Test partial writes if using native v3.
- Test shutdown with pending batches.

**Step 8 — Deploy**
- Verify executable JAR, Java flags, and service metadata if using the v3 client.
- Verify HTTP and gRPC/Flight routes.
- Monitor latency, retries, queue depth, and dropped data.
- Rehearse token rotation, server restarts, and network outages.

## 16. Common Errors and Remedies

| Symptom | Common Cause | Remedy |
| --- | --- | --- |
| `NoClassDefFoundError` | Missing client artifact or dependency conflict | Inspect dependency tree and client version compatibility |
| `401 Unauthorized` | Wrong token/password or wrong auth scheme | Verify token for the right instance and header/API |
| `403 Forbidden` | Token lacks permissions on bucket/database/system endpoint | Grant proper READ/WRITE scope |
| `404 Not Found` | Wrong URL/path or resource | Check API version, database/bucket/org, and endpoint |
| Write succeeds but query finds nothing | Query targets wrong bucket/org/database, time range, or measurement | Inspect raw points and query scope |
| Timestamps land near 1970 | Seconds interpreted as nanoseconds or vice versa | Declare matching `WritePrecision` |
| Some lines missing in v3 | Partial write rejected part of the batch | Inspect `InfluxDBPartialWriteException.lineErrors()` |
| API requests hang | Blocking write/query on request thread or excessive timeout | Set timeouts and offload to async/background workers |
| Async write throws no exception at caller | Errors occur during batch flush after enqueue | Monitor listeners/events, retries, and queue metrics |
| Points lost on JVM exit | Relying solely on in-memory batch buffer | Close client via lifecycle; use durable queue if guaranteed delivery is required |
| v3 queries fail while v3 writes work | HTTP write open, Flight/gRPC query route/TLS blocked | Verify HTTP and gRPC/Flight paths separately |
| Works in IDE, fails `java -jar` on Arrow/Flight | Service metadata overwritten during packaging | Merge `META-INF/services`; check JDK flags |
| Heap spikes during queries | Loading huge results into a `List` | Use streaming queries, time ranges, and limits |
| Duplicate telemetry | Retrying with newly minted timestamps | Preserve stable event timestamps/point identity |

## 17. Practice Exercises with Solutions

**Exercise 1 — Choosing a Client.** A Spring Boot 3 app on Java 17 needs to write and query Flux on InfluxDB OSS 2.x. Which dependency fits?

**Answer:** `com.influxdb:influxdb-client-java`. Use `InfluxDBClientFactory`, `WriteApiBlocking` or `WriteApi`, and `QueryApi`.

**Exercise 2 — InfluxDB 3.** An app writes over HTTP successfully, but Java queries time out. What should you check?

**Answer:** The native v3 Java client queries via Apache Arrow Flight/gRPC. Check the gRPC/Flight route, TLS, firewall, and timeouts separately from the HTTP write path.

**Exercise 3 — Lifecycle.** Should `InfluxDBClientFactory.create()` be called inside a controller on every incoming request?

**Answer:** No. Create a singleton client bean, reuse it, and close it via Spring's lifecycle.

**Exercise 4 — Timestamps.** A DTO receives an `Instant`, but the code converts it to milliseconds and writes with `WritePrecision.NS`. What happens?

**Answer:** The timestamp is interpreted in the wrong unit. Pass the `Instant` with matching precision, or convert to epoch units matching the declared precision.

**Exercise 5 — Async Writes.** `WriteApi.writePoint()` throws no exception, yet the server rejects the batch afterward. Why?

**Answer:** Asynchronous writes only enqueue points. Errors surface during flush; subscribe to error callbacks/events and monitor batch failures.

**Exercise 6 — Partial Writes.** A v3 batch has 100 lines, and 2 lines have invalid field types. Why shouldn't you assume all 100 lines failed?

**Answer:** The native v3 endpoint allows partial writes by default. The 98 valid lines may already be ingested; inspect `InfluxDBPartialWriteException.lineErrors()`.

**Exercise 7 — Retries.** A request times out after the server may have persisted the point. Should a retry mint a new timestamp?

**Answer:** No. Keep the same measurement, tag set, and timestamp so the retry targets the same point identity, avoiding logical duplicates.

**Exercise 8 — Permissions.** Grafana only reads data, yet uses a token with organization-wide WRITE permissions. What should change?

**Answer:** Issue a READ-only token scoped to the target bucket/database. Apply least privilege per workload.

**Exercise 9 — Large Queries.** An endpoint loads millions of rows into a `List`, exhausting heap memory. How do you fix it?

**Answer:** Bound the time range, filter early, add limits, or use asynchronous/streaming queries; never buffer entire large result sets on the heap.

**Exercise 10 — Shutdown.** Spring Boot stops while the client is buffering writes. What must be ensured?

**Answer:** The client bean must close cleanly via lifecycle to flush/release per SDK semantics. If zero data loss on process crash is required, use a durable queue/outbox rather than relying only on RAM buffers.

## 18. Production Acceptance Checklist

| Item | Question | Pass Criterion |
| --- | --- | --- |
| Server version | Identified exact edition/API? | Compatible client and query language |
| Java runtime | JDK satisfies client requirements? | Current v2/v3 clients require Java 17+ |
| Dependency | Correct artifact and version? | No mixed v1/v2/v3 packages |
| Schema | Stable measurement, tags, fields, and types? | Appropriate queries and cardinality |
| Timestamp | Valid event time and precision? | No unit or timezone skew |
| Config | URL/org/bucket/database injected? | No hardcoded environments |
| Secret | Tokens/passwords protected? | Never logged or committed |
| Permissions | Least-privilege tokens? | Writer/reader/system tokens separated |
| Lifecycle | Client is a singleton bean and closed cleanly? | No connection/thread leaks |
| Write mode | Blocking/async chosen per SLA? | Clear acknowledgement semantics |
| Batch | Batch limits, flush, retry, and backpressure? | No silent data drops |
| Partial write | Line errors handled? | No false all-or-nothing assumption |
| Retry | Bounded and idempotent? | No duplicated data |
| Query | Time range, filters, and limits enforced? | No unbounded scans |
| Parameterization | Query inputs bound/validated? | No SQL/Flux injection |
| Streaming | Large queries streamed and closed? | No lingering heap/connection retention |
| Error mapping | 4xx/429/5xx classified? | Permanent errors never retried infinitely |
| Observability | Latency, retry, failure, and queue metrics? | Data loss detectable |
| Network | HTTP and Flight/gRPC verified for v3? | Both write and query paths work |
| Packaging | Executable JAR preserves Arrow service metadata? | `java -jar` runs cleanly |
| Integration test | Write-read round trip and fault tests? | End-to-end evidence captured |
| Shutdown | Tested context close during pending writes? | Lifecycle verified |

## 19. Official References

1. [InfluxDB 1.x Java client — influxdb-java](https://github.com/influxdata/influxdb-java) — `InfluxDBFactory`, `BatchPoints`, InfluxQL, batching, retries, and lifecycle.
2. [InfluxDB 2.x Java client — influxdb-client-java](https://github.com/influxdata/influxdb-client-java) — `InfluxDBClientFactory`, `WriteApiBlocking`, `WriteApi`, `QueryApi`, Flux, and InfluxQL compatibility.
3. [InfluxDB OSS 2.x — Java client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/) — Java client for v2 API.
4. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/) — installation, client setup, writing points, and SQL/InfluxQL queries.
5. [InfluxDB 3 Java client — influxdb3-java](https://github.com/InfluxCommunity/influxdb3-java) — Java 17+, Flight SQL, partial writes, parameterized SQL, and executable JAR packaging.
6. [InfluxDB 3 Core — Client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/) — role of client libraries and Flight queries.
7. [InfluxDB 3 Core — Troubleshoot write errors](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — HTTP responses, rejected points, and write errors.
8. [InfluxDB 3 Enterprise — Authentication and authorization](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/authentication/) — database tokens, system tokens, and resource permissions.
9. [InfluxDB 1.x — Client libraries](https://docs.influxdata.com/influxdb/v1/tools/api_client_libraries/) — selecting clients by server generation.

> **Implementation Principle:** choose the client matching your server/API; manage the client as a shared Spring resource; keep event timestamps and precision consistent; distinguish synchronous from asynchronous writes explicitly; handle partial writes, retries, and shutdowns deliberately; test both write and query paths. With InfluxDB 3, do not forget to verify Arrow Flight/gRPC alongside HTTP.
