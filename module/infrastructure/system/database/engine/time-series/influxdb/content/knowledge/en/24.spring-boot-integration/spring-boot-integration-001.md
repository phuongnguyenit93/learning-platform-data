# Organizing the Configuration Layer, Data Access Layer, and Business Layer

> **Chapter:** Spring Boot Integration. **Scope:** designing the structure of a Spring Boot application connecting to InfluxDB; separating connection configuration and client lifecycle from the data access layer; separating SQL/Line Protocol from business rules; choosing the right Java client for InfluxDB 1.x, 2.x, or 3.x. The running example uses the **telemetry** database, the **env_sensor** table/measurement, the **site** and **device_id** tags, and the **temperature_c** field.

A Spring Boot application integrating with InfluxDB needs clear boundaries between three responsibilities. **The configuration layer** reads the endpoint, database, and token, creates a shared client, and closes resources when the application stops. **The data access layer** converts Java objects into points/Line Protocol, executes queries, and maps results. **The business layer** validates data, applies sensor rules, determines time ranges, and orchestrates use cases. The controller only receives HTTP requests and returns responses; it should not create clients or write SQL itself.

This separation makes it possible to change the InfluxDB version or client library with minimal impact on business rules. It also clarifies an important point: InfluxDB is a time-series store, not a JPA datasource. You should not assume that Spring Data repositories, ORM entities, transactions, or auto-configuration from one InfluxDB generation apply as-is to another generation.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the roles of the configuration layer, data access adapter, and business layer.
2. Choose the right Java client for InfluxDB 1.x, 2.x, or 3.x.
3. Configure endpoint, database, token, and TLS via Spring Boot properties.
4. Create a shared client bean and close the client according to the Spring lifecycle.
5. Design a dedicated repository/adapter for time-series write and query operations.
6. Convert Java objects into points with measurement/table, tags, fields, and timestamp.
7. Execute parameterized SQL queries and close result streams properly.
8. Map nanosecond timestamps to Instant without losing precision.
9. Place validation and business rules in the proper layer.
10. Handle write/read errors, retries, and batching without hiding failures.
11. Distinguish legacy Spring Boot auto-configuration from modern client configuration.
12. Test the business layer and the InfluxDB adapter separately.
13. Avoid confusion regarding transactions, Spring Data repositories, and query APIs across generations.

## 2. Three-Layer Architecture in a Spring Boot Application

### 2.1 Responsibilities of Each Layer

| Layer | Responsibilities | Should Not Do |
|---|---|---|
| **Configuration** | Bind properties, validate configuration, create client bean, manage lifecycle | Contain business SQL or sensor processing |
| **Data access / adapter** | Write points, run queries, map results, handle client/API details | Decide alert thresholds or product rules |
| **Business service** | Validate inputs, apply business rules, determine use cases and time ranges | Create clients, concatenate Line Protocol, or build arbitrary SQL |
| **Controller/API** | Translate HTTP requests into commands, return DTOs and status codes | Call InfluxDB directly or contain domain logic |

This is a ports-and-adapters (hexagonal architecture) organization: the business layer depends on an application interface; the InfluxDB adapter implements that interface. Consequently, you can swap the adapter for a fake repository in unit tests or swap the client when upgrading InfluxDB without modifying the controller and service.

### 2.2 Reference Package Structure

```text
com.example.telemetry
├── api
│   ├── SensorController.java
│   └── TemperatureRequest.java
├── application
│   └── SensorService.java
├── domain
│   ├── TemperatureSample.java
│   └── TemperatureReading.java
├── port
│   └── SensorTimeseriesRepository.java
└── infrastructure
    └── influx
        ├── InfluxDbProperties.java
        ├── InfluxDbConfiguration.java
        └── InfluxSensorRepository.java
```

You do not have to use these exact package names. What matters is that business code does not import the client's Point, does not hold InfluxDBClient, and does not know how the SQL query is executed.

### 2.3 Processing Flow

```mermaid
flowchart TD
    A["HTTP request / scheduler / message"] --> B["Controller or application entry point"]
    B --> C["SensorService"]
    C --> D["Validation and business rules"]
    D --> E["SensorTimeseriesRepository interface"]
    E --> F["InfluxSensorRepository adapter"]
    F --> G["InfluxDBClient bean"]
    G --> H["InfluxDB 3"]
    H --> F
    F --> E
    E --> C
    C --> B
```

Both write and read flows pass through the same boundary. The controller does not need to know whether the client uses HTTP, Flight SQL, InfluxQL, or Flux.

## 3. Choosing the Java Client by InfluxDB Generation

Do not choose a library solely based on an artifact name containing "InfluxDB". Java clients belong to different generations and support different APIs.

| Server | Commonly Used Java Client | Query API | Data Write |
|---|---|---|---|
| **InfluxDB 1.x** | org.influxdb:influxdb-java | InfluxQL; some 1.7+ configurations support the compatible Flux API | Line Protocol, Point/BatchPoints |
| **InfluxDB 2.x** | com.influxdb:influxdb-client-java | Flux; InfluxQL can be used via the compatibility API in supported cases | Line Protocol, Point, WriteApi |
| **InfluxDB 3.x** | com.influxdb:influxdb3-java | SQL or InfluxQL via Arrow Flight/Flight SQL | Line Protocol via HTTP API |

### 3.1 InfluxDB 1.x

The influxdb-java client is the first-generation library, used for InfluxDB 1.x APIs and v1-compatible APIs. It fits applications still operating on InfluxDB 1.x or using v1 compatibility endpoints. Do not use this library as the default choice for a new project targeting InfluxDB 3.

### 3.2 InfluxDB 2.x

The influxdb-client-java client is the JVM library for InfluxDB 2.x and Flux. It provides a synchronous Java client, a reactive client, and Spring/Kotlin/Scala modules. WriteApi supports asynchronous/batch writes; you must close the API/client when the application stops to flush and release resources according to the library's guidance. WriteApiBlocking is suitable when the use case needs to wait for the write result immediately on the calling thread.

The Spring module of the v2 client is an integration for the v2 client. For example, release 8.0.0 of influxdb-client-java moved the Spring module to Spring Boot 4.x. That does not turn this module into an InfluxDB 3 SQL query client.

### 3.3 InfluxDB 3.x

The influxdb3-java client is a dedicated library for InfluxDB 3. Current documentation lists version **1.11.0** released on 2026-08-27; the library requires Java 17 and is compatible up to Java 25. It uses the HTTP API to write Line Protocol and uses Arrow Flight/gRPC to query SQL or InfluxQL.

A common mistake is using the v2 Java client to query InfluxDB 3. InfluxDB 3 provides some compatibility endpoints for v1/v2 write operations, but the /api/v2/query endpoint and InfluxDB 2 Flux-based tools cannot query InfluxDB 3 Core data. For new Java applications connecting to InfluxDB 3, use the corresponding v3 client.

### 3.4 Spring Boot Auto-Configuration Across Versions

Spring Boot 3.3 and 3.4 still describe the legacy auto-configuration for influxdb-java but mark it deprecated, recommending migration to the new Java client. Spring Boot 4.2 documentation no longer has the legacy InfluxDB auto-configuration section. Therefore, do not build new applications assuming spring.influx.url always creates a ready-to-use client for every InfluxDB generation.

With the InfluxDB 3 Java client, the explicit approach is to bind custom configuration with ConfigurationProperties, declare the Bean yourself, and inject the client into the adapter. The v3 Java client documentation does not require using spring.influx.*.

## 4. Dependencies and Environment Configuration

### 4.1 Maven Dependency for InfluxDB 3

For a Spring Boot application using InfluxDB 3, add the v3 client:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
```

A web application may also need spring-boot-starter-web; if using Bean Validation, add spring-boot-starter-validation; if health/metrics endpoints are needed, add spring-boot-starter-actuator. Choose the Spring Boot and Java versions according to your application baseline; the InfluxDB client dependency does not replace the Spring Boot BOM.

### 4.2 Connection Configuration

Place connection configuration under an application-owned namespace, for example app.influxdb:

```yaml
app:
  influxdb:
    url: http://localhost:8181
    database: telemetry
    token: ${INFLUXDB_TOKEN}
```

In deployment environments, Spring Boot can bind the environment variables APP_INFLUXDB_URL, APP_INFLUXDB_DATABASE, and APP_INFLUXDB_TOKEN to the corresponding properties. The token value in the example is merely an injected variable; never commit real secrets to Git.

### 4.3 Separating Configuration by Environment

For example:

- Local: localhost endpoint and test database.
- Integration test: endpoint of the InfluxDB test instance and a dedicated token.
- Staging: staging endpoint, token with permissions only on the staging database.
- Production: secret retrieved from a secret manager or environment variable injected by the deployment platform.

Do not use the same admin token for Telegraf, dashboards, APIs, and batch jobs. Grant least-privilege tokens scoped to the read/write permissions and database the application actually needs.

## 5. Configuration Layer: Binding Properties and Creating the Client Bean

### 5.1 Typed Configuration Properties

Create a configuration record:

```java
package com.example.telemetry.infrastructure.influx;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.influxdb")
public record InfluxDbProperties(
    String url,
    String database,
    String token
) {}
```

In production projects, enable validation for required fields using Jakarta Bean Validation (NotBlank, Validated) and ensure spring-boot-starter-validation is on the classpath. You can check that the URL scheme, database name, and token are non-empty at startup to detect configuration errors early.

### 5.2 Declaring the InfluxDBClient Bean

```java
package com.example.telemetry.infrastructure.influx;

import com.influxdb.v3.client.InfluxDBClient;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxDbProperties.class)
public class InfluxDbConfiguration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDBClient(InfluxDbProperties properties) {
        return InfluxDBClient.getInstance(
            properties.url(),
            properties.token().toCharArray(),
            properties.database()
        );
    }
}
```

InfluxDBClient implements AutoCloseable. Declaring it as a bean lets Spring manage its lifecycle and call close() when the ApplicationContext stops. The adapter receives the client via constructor injection.

Do not create a new client inside every repository method or every HTTP request. The client manages the underlying HTTP and Flight SQL components; creating a single shared bean keeps configuration consistent and avoids forgetting to close resources.

### 5.3 When Are Multiple Client Beans Needed?

An application may need to separate read and write clients if they use different tokens or different endpoints. In that case:

- Define two separately named property groups.
- Declare two beans with Qualifier.
- Inject the right client into the corresponding adapter.
- Close each client when the context stops.

Do not split clients just because there are two repositories if they share the same endpoint, database, and permissions. Separate credentials according to the principle of least privilege; do not create extra connection paths without an operational requirement.

## 6. Domain Layer and Data Access Port

### 6.1 Domain Objects Independent of InfluxDB

Example of a temperature sample:

```java
package com.example.telemetry.domain;

import java.time.Instant;

public record TemperatureSample(
    String site,
    String deviceId,
    double temperatureC,
    Instant measuredAt
) {}
```

A read result can have the same fields or additional information for the API:

```java
package com.example.telemetry.domain;

import java.time.Instant;

public record TemperatureReading(
    Instant measuredAt,
    String site,
    String deviceId,
    double temperatureC
) {}
```

The domain model uses clear Java types: Instant for an absolute point in time, double for temperature, and String for tags. Do not put Point, WriteOptions, QueryOptions, or Stream<Object[]> into the domain.

### 6.2 Defining the Repository Port

```java
package com.example.telemetry.port;

import com.example.telemetry.domain.TemperatureReading;
import com.example.telemetry.domain.TemperatureSample;

import java.util.List;

public interface SensorTimeseriesRepository {
    void append(TemperatureSample sample);

    List<TemperatureReading> findRecent(String site, String deviceId);
}
```

The interface name describes the required business capability, without locking the application to a library's class names. The InfluxDB adapter will implement this interface.

### 6.3 Why Not Use a JPA Repository?

InfluxDB stores time-series points by measurement/table, tags, fields, and timestamp. It does not provide an entity/primary key/foreign key model like a relational database. Spring Data JPA's JpaRepository is not the default abstraction for InfluxDB.

You can name a class a repository in the sense of the data access pattern, but you must define your own interface and adapter. Do not expect Entity, Hibernate mapping, or Spring transactions to automatically apply to InfluxDB points.

## 7. InfluxDB Adapter: Converting Domain Objects to Points

### 7.1 Classifying Tags, Fields, and Timestamps

In the sensor example:

| Component | Example Value | Role |
|---|---|---|
| Table/measurement | env_sensor | Groups sensor data |
| Tag site | hcm | Dimension for grouping/filtering |
| Tag device_id | sensor-01 | Device emitting data |
| Field temperature_c | 28.6 | Measured value |
| Timestamp | 2026-12-07T10:15:00Z | Time of measurement |

Tags are suitable for categorical attributes and are frequently used in filters/grouping. Fields hold measured values or event payloads. Timestamp specifies when the data occurred, not when the server received the request if the business logic already has event time.

Do not put request UUIDs or random strings into tags just for tracing convenience. Rapidly growing tag cardinality can degrade schema and query efficiency; choose only tag dimensions that are meaningful for queries.

### 7.2 Implementing the Data Write Adapter

```java
package com.example.telemetry.infrastructure.influx;

import com.example.telemetry.domain.TemperatureSample;
import com.example.telemetry.domain.TemperatureReading;
import com.example.telemetry.port.SensorTimeseriesRepository;
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.Point;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

@Repository
public class InfluxSensorRepository implements SensorTimeseriesRepository {

    private final InfluxDBClient client;

    public InfluxSensorRepository(InfluxDBClient client) {
        this.client = client;
    }

    @Override
    public void append(TemperatureSample sample) {
        Point point = Point.measurement("env_sensor")
            .setTag("site", sample.site())
            .setTag("device_id", sample.deviceId())
            .setField("temperature_c", sample.temperatureC())
            .setTimestamp(sample.measuredAt());

        client.writePoint(point);
    }

    @Override
    public List<TemperatureReading> findRecent(String site, String deviceId) {
        String sql = """
            SELECT time, site, device_id, temperature_c
            FROM env_sensor
            WHERE site = $site
              AND device_id = $deviceId
              AND time >= now() - INTERVAL '1 hour'
            ORDER BY time DESC
            LIMIT 100
            """;

        try (Stream<Object[]> rows = client.query(
                sql,
                Map.of("site", site, "deviceId", deviceId))) {

            return rows.map(row -> new TemperatureReading(
                Instant.ofEpochSecond(0, ((Number) row[0]).longValue()),
                (String) row[1],
                (String) row[2],
                ((Number) row[3]).doubleValue()
            )).toList();
        }
    }
}
```

The example uses a fixed column order in SELECT to map results. With the v3 client, timestamps returned from queries are nanoseconds since the Unix epoch; Instant.ofEpochSecond(0, nanos) converts that value to Instant. Close the Stream with try-with-resources to release Flight SQL resources even if mapping throws an exception.

### 7.3 Using Named Parameters for Query Values

The $site and $deviceId syntax represents named parameters in the v3 Java client. Passing values via a map avoids concatenating user input directly into SQL.

Table names and column names are identifiers; do not substitute them with arbitrary input from HTTP requests. If you need to select a measurement/table dynamically, use a fixed allowlist and validate the identifier before building the query.

### 7.4 Avoid SELECT * in Frequent APIs

Retrieve only the columns the use case needs. For example, an API displaying temperature does not need to fetch all other fields. Constrain the time range and row count (LIMIT) to protect the query node, network bandwidth, and application memory.

## 8. Business Layer: Validation and Use Cases

### 8.1 Service Unaware of Client Details

```java
package com.example.telemetry.application;

import com.example.telemetry.domain.TemperatureSample;
import com.example.telemetry.domain.TemperatureReading;
import com.example.telemetry.port.SensorTimeseriesRepository;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.List;

@Service
public class SensorService {

    private final SensorTimeseriesRepository repository;

    public SensorService(SensorTimeseriesRepository repository) {
        this.repository = repository;
    }

    public void record(
            String site,
            String deviceId,
            double temperatureC,
            Instant measuredAt) {

        if (site == null || site.isBlank()) {
            throw new IllegalArgumentException("site is required");
        }
        if (deviceId == null || deviceId.isBlank()) {
            throw new IllegalArgumentException("deviceId is required");
        }
        if (!Double.isFinite(temperatureC)) {
            throw new IllegalArgumentException("temperature must be finite");
        }
        if (measuredAt == null) {
            throw new IllegalArgumentException("measuredAt is required");
        }

        repository.append(new TemperatureSample(
            site,
            deviceId,
            temperatureC,
            measuredAt
        ));
    }

    public List<TemperatureReading> recent(String site, String deviceId) {
        return repository.findRecent(site, deviceId);
    }
}
```

The service enforces the business contract and then calls the port. It does not construct Point objects or call client.query(). As a result, unit testing the service only requires a fake SensorTimeseriesRepository.

### 8.2 Placing HTTP Validation at the API Boundary

The request DTO can use Jakarta Bean Validation:

```java
public record TemperatureRequest(
    @jakarta.validation.constraints.NotBlank String site,
    @jakarta.validation.constraints.NotBlank String deviceId,
    @jakarta.validation.constraints.NotNull
    java.time.Instant measuredAt,
    double temperatureC
) {}
```

The controller receives a syntactically validated request and translates it into a service call. Business rules—such as whether the device belongs to that site, whether the temperature is within the product's acceptable range, or whether the timestamp is too old—still belong in the application/domain layer.

### 8.3 Controller Only Orchestrates HTTP

```java
@RestController
@RequestMapping("/api/sensors")
public class SensorController {

    private final SensorService service;

    public SensorController(SensorService service) {
        this.service = service;
    }

    @PostMapping("/temperature")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public void record(@Valid @RequestBody TemperatureRequest request) {
        service.record(
            request.site(),
            request.deviceId(),
            request.temperatureC(),
            request.measuredAt()
        );
    }
}
```

The controller knows nothing about the InfluxDB database, token, SQL, or measurement. If ingestion later arrives via Kafka or MQTT, it can call the same SensorService without duplicating write logic.

## 9. Time, Precision, and Schema When Writing from Java

### 9.1 Using Instant for Absolute Points in Time

Use Instant for measurement timestamps because it represents a UTC instant on the timeline. LocalDateTime has no timezone/offset; if used as event time without a conversion convention, the same value can be interpreted differently across servers.

Java Instant has nanosecond precision. The v3 Java client converts point timestamps to nanoseconds since the Unix epoch. When querying, the client also returns nanosecond timestamps; convert them using the right unit before placing them in a DTO.

### 9.2 Distinguishing Event Time and Ingest Time

- **Event time:** the time when the sensor performed the measurement.
- **Ingest time:** the time when the application or InfluxDB received the data.

If the business needs to measure ingest latency, store an additional ingested_at field or a separate metric. Do not overwrite event time with Instant.now() in the repository when the device has already sent a valid timestamp.

### 9.3 Keeping Field Types Consistent

Within the same table, temperature_c must always have the appropriate numeric type; do not write it sometimes as the string "28.6" and sometimes as the number 28.6. Null fields are not written as regular values; if a column does not yet exist in the schema, a query referencing it may fail. For Enterprise databases with explicit schemas, declare tables and fields before ingesting.

### 9.4 Intentional Tag Dimensions

site and device_id are useful if dashboards frequently filter by location and device. Values with very high cardinality such as request_id, trace_id, or user email are generally unsuitable as default tags. You can store them as fields or in a dedicated logging/tracing system depending on query requirements.

## 10. Batch Writes and Performance in the Adapter Layer

### 10.1 Avoiding One Request per Point Under High Load

writePoint() is straightforward for a single write. When ingesting many samples, collect points into a list and use writePoints() or the client's appropriate batching mechanism. Batching reduces network overhead and helps control throughput.

For example, the adapter can accept a list of samples:

```java
public void appendBatch(List<TemperatureSample> samples) {
    List<Point> points = samples.stream()
        .map(sample -> Point.measurement("env_sensor")
            .setTag("site", sample.site())
            .setTag("device_id", sample.deviceId())
            .setField("temperature_c", sample.temperatureC())
            .setTimestamp(sample.measuredAt()))
        .toList();

    client.writePoints(points);
}
```

Set batch limits based on size and acceptable latency. Do not keep an unbounded list in memory if producers are faster than InfluxDB.

### 10.2 Batching Is Not a Transaction

A batch is a way to group data for efficient transmission; it does not create a distributed transaction with a relational database, broker, or HTTP service. If a business operation both writes an order to PostgreSQL and writes telemetry to InfluxDB, Spring's @Transactional will not automatically roll back both systems.

If cross-system coordination guarantees are required, use the outbox/event-driven pattern or an appropriate compensation workflow. Never claim an InfluxDB write operation is inside a JPA transaction.

### 10.3 The v2 Client Has Its Own WriteApi

For InfluxDB 2.x, WriteApi has batch/asynchronous mode and callbacks; you must close the API/client when the application stops to flush and release resources per the library documentation. WriteApiBlocking is used when the caller needs a synchronous write result. Do not copy v2 WriteApi management into the v3 client because the APIs and lifecycles differ.

## 11. Error Handling and Separation of Responsibilities

### 11.1 Adapter Translates Technical Errors into Infrastructure Errors

The adapter knows which operation failed: write point, query, parse result, or timeout. You can wrap library exceptions in an application exception:

```java
public class TimeseriesStoreException extends RuntimeException {
    public TimeseriesStoreException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Example:

```java
@Override
public void append(TemperatureSample sample) {
    Point point = Point.measurement("env_sensor")
        .setTag("site", sample.site())
        .setTag("device_id", sample.deviceId())
        .setField("temperature_c", sample.temperatureC())
        .setTimestamp(sample.measuredAt());

    try {
        client.writePoint(point);
    } catch (RuntimeException ex) {
        throw new TimeseriesStoreException(
            "Unable to write temperature sample",
            ex
        );
    }
}
```

Do not swallow exceptions and return success. If a write fails, the service/controller needs to receive the error signal to perform controlled retries or return an appropriate status.

### 11.2 Do Not Retry Every Error the Same Way

| Error | Handling |
|---|---|
| Timeout or transient connection issue | Bounded retry with backoff and jitter |
| Expired token/401/403 | Fix credentials or permissions; repeated retries will not help |
| Wrong database/table | Fix configuration or schema |
| Field type conflict | Fix mapping and schema before resending |
| Invalid SQL or nonexistent column | Fix query/schema; do not retry indefinitely |
| Server overloaded/429/503 | Backoff, limit concurrency, and monitor queues |

If a write request may have been received by the server while the client lost the response, a retry may re-write the point. Use the same measurement, tag set, and stable timestamp when re-writing the same measurement; design an additional event ID if the business needs to distinguish two events with the same timestamp and tags.

### 11.3 Mapping Errors in the Controller

Use ControllerAdvice to translate business errors into 4xx and infrastructure errors into 5xx/503 according to API policy. Do not expose stack traces, tokens, or internal endpoint details to HTTP clients.

## 12. Security and Secret Management

- Retrieve tokens from a secret manager or environment variables.
- Do not hardcode tokens in Java source, committed application.yml, or Docker images.
- Use tokens with read/write permissions scoped only to the required database; avoid admin tokens.
- Enable TLS when connecting over untrusted networks and configure CA/truststores properly.
- Do not log Authorization headers, tokens, or full Line Protocol payloads.
- Separate tokens per environment and rotate them when exposure is suspected.
- Restrict network access from the application to the InfluxDB endpoint.

An application that only queries dashboards does not need a write token. An ingest worker that only writes telemetry may not need query permissions. Separating credentials per workload limits the blast radius if a secret is compromised.

## 13. Testing Each Layer

### 13.1 Unit Testing the Business Layer

Use a fake/mock SensorTimeseriesRepository to verify:

- Rejecting blank site/device.
- Rejecting NaN or infinite temperatures.
- Rejecting null timestamps.
- Calling the repository with the exact sample after validation succeeds.
- Returning read results from the repository according to the use case.

Service unit tests do not require starting InfluxDB.

### 13.2 Unit Testing the Adapter

Mock InfluxDBClient to verify the adapter calls writePoint, writePoints, and query with the proper data. Verify the query uses named parameters and the adapter converts nanosecond timestamps accurately.

### 13.3 Integration Testing with Real InfluxDB

Use a dedicated InfluxDB instance for integration tests, matching the generation and edition of the deployment environment. Create a test database, write a sample, query it back by tag/time range, and verify fields and timestamp. Do not run integration tests that delete data on a production database.

### 13.4 Validating Configuration at Startup

Test the application when URL, database, or token is missing. The application should fail fast with a clear configuration error rather than starting up and failing only when the first request arrives.

## 14. Observability and Operations

### 14.1 Contextual Logs Without Exposing Sensitive Data

Logs should include operation name, database alias, measurement, processing duration, number of points in a batch, and application correlation ID. Do not log tokens, Authorization headers, or full payloads if they contain sensitive data.

### 14.2 Application Metrics

You can export metrics via Micrometer/Actuator:

- Successful/failed write counts.
- Write/query latency.
- Points per batch.
- Retry counts and exhausted retry counts.
- In-application ingest queue size.
- Query result counts and mapping duration.

Do not monitor only TCP/health status. A client may be able to connect while queries are rejected due to an invalid token, database, or schema.

### 14.3 Health Checks and Readiness

Health checks should verify connectivity with a short timeout and must not query a large dataset. Do not call the InfluxDB health endpoint on every business request. If InfluxDB temporarily loses connectivity, decide which APIs can return 503, which APIs can queue with bounds, and which APIs must reject requests to prevent data loss.

## 15. Error-Prone Organization Patterns

| Practice | Problem | Better Organization |
|---|---|---|
| Controller calls InfluxDBClient directly | HTTP layer depends on library and SQL | Controller calls application service |
| Creating a new client per request | Resource duplication and difficult close management | Register a single client bean managed by lifecycle |
| Service concatenates Line Protocol | Business rules mixed with storage details | Repository adapter builds Point/Line Protocol |
| Using JpaRepository for measurements | Wrong abstraction and transaction expectations | Create a dedicated repository port |
| Using @Transactional to cover both JPA and InfluxDB | No shared atomic transaction | Outbox or saga/compensation |
| Concatenating user input into SQL | Injection risk and identifier errors | Named parameters for values, allowlist for identifiers |
| Using LocalDateTime without timezone | Timestamps can drift | Use Instant or offset-aware types |
| Unbounded SELECT * queries | Loads excessive data | Select columns, time range, and LIMIT |
| Using v2 client to query InfluxDB 3 | /api/v2/query API is incompatible for InfluxDB 3 queries | Use influxdb3-java |
| Using spring.influx.* auto-config for InfluxDB 3 | Configuration belongs to legacy client | Declare v3 bean explicitly |

## 16. Complete End-to-End Flow Example

A POST request receiving a sensor sample:

1. SensorController receives TemperatureRequest.
2. Bean Validation checks required fields and formats.
3. SensorService validates domain rules and creates TemperatureSample.
4. SensorTimeseriesRepository defines the append operation.
5. InfluxSensorRepository converts the sample into a Point.
6. InfluxDBClient writes Line Protocol to the telemetry database.
7. Technical errors are translated into TimeseriesStoreException.
8. The controller returns the appropriate response, while logs/metrics record duration and operation outcome.

When reading data, the service calls findRecent; the adapter runs a SQL query with named parameters, closes the stream, converts nanosecond timestamps to Instant, and returns a list of domain readings. The controller maps readings to response DTOs. Each layer only knows the contract of the layer immediately below it.

## 17. Self-Check Exercises

### Exercise A — Choosing the Java Client

An application connects to InfluxDB 3 and needs to query with SQL. Which client should be chosen?

**Answer:** com.influxdb:influxdb3-java. The v3 client writes via HTTP Line Protocol and queries SQL/InfluxQL via Arrow Flight; the v2 client cannot query InfluxDB 3 data via /api/v2/query.

### Exercise B — Client Lifecycle

Why should you not create InfluxDBClient inside each repository method?

**Answer:** The client manages HTTP/Flight resources and implements AutoCloseable. Creating a shared bean lets Spring manage its lifecycle and close the client when the context stops.

### Exercise C — Business Boundary

Where should the rule "temperature must be within the allowed range for the device type" live?

**Answer:** Application/domain service. The adapter only converts samples into points and executes writes/queries.

### Exercise D — Timestamp

A v3 query returns timestamps as nanoseconds since the Unix epoch. Can that number be treated as milliseconds?

**Answer:** No. It must be converted as nanoseconds; mistakenly treating it as milliseconds will shift the point in time by several orders of magnitude.

### Exercise E — Spring Transaction

A @Transactional service writes to PostgreSQL and then writes to InfluxDB. If the InfluxDB write fails, will PostgreSQL automatically roll back under that transaction?

**Answer:** No. PostgreSQL's Spring transaction manager does not span the InfluxDB client. An outbox or compensation mechanism is needed if the two operations must be coordinated.

### Exercise F — Query Parameters

Why use client.query(sql, Map.of(...)) instead of concatenating site from the request into the SQL string?

**Answer:** Named parameters separate values from the query statement and reduce SQL injection risk. Dynamic identifiers must still be validated against an allowlist.

### Exercise G — Spring Boot Auto-Configuration

Can spring.influx.url be used to configure the v3 client?

**Answer:** You should not assume so. The legacy auto-configuration namespace is tied to an earlier generation of the InfluxDB client and has been deprecated; with the v3 client, bind custom properties and declare the bean explicitly.

## 18. Implementation Checklist

- [ ] Identified InfluxDB 1.x, 2.x, or 3.x and selected the matching Java client.
- [ ] Verified Java/Spring Boot baseline compatibility with the client.
- [ ] URL, database, and token bound via dedicated configuration.
- [ ] Secrets retrieved from environment/secret manager, not committed to Git.
- [ ] Client created as a Spring bean and closed when context stops.
- [ ] Controller does not call the InfluxDB client directly.
- [ ] Business service does not depend on Point, Line Protocol, or SQL.
- [ ] Repository adapter manages writes/queries and data mapping.
- [ ] Tags, fields, and timestamps have consistent data types.
- [ ] Instant or timezone-explicit time types used.
- [ ] Queries have time range, column projection, and result limits.
- [ ] Query values use named parameters.
- [ ] Query streams are closed properly.
- [ ] Write batches are bounded by size and latency.
- [ ] Retries distinguish transient errors from configuration/schema/permission errors.
- [ ] @Transactional is not assumed to cover InfluxDB.
- [ ] Unit tests for service, adapter tests, and integration tests with the appropriate server are in place.
- [ ] Logs/metrics include context without containing tokens or sensitive payloads.
- [ ] Health checks have timeouts and do not generate heavy query load.
- [ ] Verified required runtime flags for Java/Apache Arrow per client version.

## 19. Conclusion

Organizing a Spring Boot application around InfluxDB works best when configuration, data access, and business logic are cleanly separated. Configuration binds endpoint/database/token and manages a shared client bean; the repository adapter converts domain objects into points, executes SQL, and maps results; the service holds validation and business rules; and the controller handles only HTTP concerns.

You must choose the right client for the server generation. InfluxDB 1.x uses the v1 client; InfluxDB 2.x uses the v2/Flux client; InfluxDB 3 uses influxdb3-java with HTTP Line Protocol and Arrow Flight SQL. Do not use spring.influx.* or Spring Data/JPA as a universal abstraction across all generations. Manage timestamps with Instant, bound and parameterize queries, close streams/clients according to lifecycle, classify errors when handling failures, and do not assume Spring transactions span InfluxDB. These boundaries make the application easier to test, easier to upgrade, and safer when integrating telemetry into business workflows.

### Official Documentation

- [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/).
- [InfluxDB 3 Core — Client libraries and API compatibility](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/).
- [InfluxDB 3 Core — Java client API reference](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html).
- [InfluxDB 1.x — Java client](https://github.com/influxdata/influxdb-java).
- [InfluxDB 2.x — Java client](https://github.com/influxdata/influxdb-client-java).
- [InfluxDB 2.x — Java client releases and Spring module compatibility](https://github.com/influxdata/influxdb-client-java/releases).
- [Spring Boot 3.3 — NoSQL technologies and InfluxDB auto-configuration](https://docs.spring.io/spring-boot/3.3/reference/data/nosql.html).
- [Spring Boot 4.2 — Reference documentation](https://docs.spring.io/spring-boot/reference/data/nosql.html).
