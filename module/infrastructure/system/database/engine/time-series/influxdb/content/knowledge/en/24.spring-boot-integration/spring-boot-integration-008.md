# Mapping Database Errors to Actionable Application Errors

> **Chapter:** Spring Boot Integration  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data in InfluxDB for metrics, sensors, and events; distinguishing tags, fields, timestamps, InfluxDB generations, and matching query languages; practicing data collection with Telegraf, retention, alerting, and operational optimization.

## 1. Why Is an Error Translation Layer Needed?

In Spring Boot, services commonly call InfluxDB through a Java client and return results to REST controllers. If client exceptions propagate straight to the HTTP layer, the API can:

- Return inconsistent status codes across endpoints.
- Leak URLs, database names, SQL statements, Line Protocol, or internal server details.
- Turn a service token failure into `401 Unauthorized`, misleading API callers into thinking their own token is invalid.
- Retry an entire write batch even though InfluxDB already persisted part of the data.
- Return `500` for every case, preventing clients from knowing which failures are retriable.

The solution is translating infrastructure exceptions into **application errors with stable codes** at the repository/service boundary. The REST layer then maps application errors into HTTP Problem Details per RFC 9457. As a result, the API contract no longer depends directly on InfluxDB or Arrow Flight exception packages.

```mermaid
flowchart TD
    A["REST Controller"] --> B["Application Service"]
    B --> C["Influx Repository / Adapter"]
    C --> D["influxdb3-java"]
    D --> E["InfluxDB 3"]
    D --> F["HTTP API exception"]
    D --> G["Arrow Flight exception"]
    F --> H["InfluxFailureTranslator"]
    G --> H
    H --> I["Application exception"]
    I --> J["@RestControllerAdvice"]
    J --> K["HTTP ProblemDetail"]
```

The translation layer must preserve the root cause for logs and diagnostics while exposing only safe details to callers.

## 2. Real Exceptions in the InfluxDB 3 Java Client

Examples in this lesson use `influxdb3-java` **1.11.0**. This client uses the HTTP API for writes and Apache Arrow Flight/gRPC for queries; the two paths can raise different exception types. <sup>[1], [2]</sup>

### 2.1. Client Exception Hierarchy

| Exception | Inherits From | Readable Details | Meaning |
| --- | --- | --- | --- |
| `InfluxDBApiException` | `RuntimeException` | `getMessage()`, `getCause()` | General error interacting with InfluxDB |
| `InfluxDBApiHttpException` | `InfluxDBApiException` | `statusCode()`, `headers()`, `getHeader(name)` | Server returned an error HTTP status |
| `InfluxDBPartialWriteException` | `InfluxDBApiHttpException` | `lineErrors()` | Some lines in a write payload were rejected |
| `FlightRuntimeException` | Arrow `RuntimeException` | `status().code()`, `status().description()` | A Flight RPC failed |

`InfluxDBApiHttpException` provides the status code and response headers; there is no need to parse message strings to infer HTTP status. `FlightRuntimeException` carries a `CallStatus`, where `code()` returns a `FlightStatusCode`. <sup>[3], [4], [5]</sup>

### 2.2. Partial Writes Are a Special Case

`InfluxDBPartialWriteException` contains a list of `LineError` items. Each item provides:

- `lineNumber()`: line index in the payload, potentially null if omitted by the server.
- `errorMessage()`: reason the line was rejected.
- `originalLine()`: original Line Protocol line, potentially null.

In Java client 1.11.0, this exception is created only when all of these hold: HTTP status 400, response contains a `data` array of line errors, `accept_partial=true`, and the write endpoint is `/api/v3/write_lp`. When using `/api/v2/write`, or disabling partial writes, this structured exception form is not produced. <sup>[3], [6]</sup>

This matters because HTTP 400 does not always mean the whole batch failed. With `/api/v3/write_lp` and `accept_partial=true`, valid lines were written while invalid lines were rejected. Never blindly retry the entire batch.

### 2.3. Flight Statuses for Queries

Queries over Flight/gRPC can raise `FlightRuntimeException`. Common statuses include:

| `FlightStatusCode` | Meaning |
| --- | --- |
| `INVALID_ARGUMENT` | Invalid parameter or query |
| `NOT_FOUND` | Requested resource does not exist |
| `UNAUTHENTICATED` | Client is not authenticated |
| `UNAUTHORIZED` | Client is authenticated but lacks permission |
| `TIMED_OUT` | Query exceeded deadline |
| `RESOURCE_EXHAUSTED` | Quota or resource limit exhausted |
| `UNAVAILABLE` | Server currently unable to process request |
| `INTERNAL`, `UNKNOWN` | Internal or unknown error |

Read the code via `exception.status().code()`; `status().description()` should be used only for internal logs. Do not match keywords in `getMessage()` because message text can change across Arrow or server versions. <sup>[4], [5]</sup>

## 3. Classifying Errors Before Mapping to HTTP

Do not mechanically mirror InfluxDB status codes onto REST callers. Examine which operation failed and whose credentials were rejected.

| Error Source | Context | Application Error | Suggested HTTP |
| --- | --- | --- | --- |
| HTTP 400 on Line Protocol write | Invalid input data | `INVALID_DATA` | 400 |
| Partial write | Some lines written, some rejected | `PARTIAL_WRITE` | 422 |
| HTTP 401/403 from InfluxDB | Backend-configured token wrong or lacks permissions | `UPSTREAM_CREDENTIALS` | 502 |
| HTTP/Flight NOT_FOUND | Database/table or resource missing | `RESOURCE_NOT_FOUND` | 404 or 503 depending on config |
| HTTP 413 | Payload exceeds limit | `PAYLOAD_TOO_LARGE` | 413 |
| HTTP 422 | Schema/data limit not accepted | `SCHEMA_LIMIT` | 422 |
| HTTP 429 or Flight RESOURCE_EXHAUSTED | Quota exhausted or rate limited | `RATE_LIMITED` | 503 |
| Flight TIMED_OUT / deadline | Query exceeded allowed time | `TIMEOUT` | 504 |
| Flight UNAVAILABLE / connect timeout | Service unavailable | `UNAVAILABLE` | 503 |
| HTTP 5xx / Flight INTERNAL | Upstream error | `UPSTREAM_FAILURE` | 502 |

**Context note:** if API callers can select a database/table and that resource genuinely does not exist, 404 makes sense. If the database is statically configured in the backend yet was deleted or misconfigured, that is a dependency/configuration failure; consider 503 instead of telling callers they requested the wrong resource.

Similarly, HTTP 401/403 from InfluxDB usually indicates a service-to-service token issue. Do not return 401 to REST clients because REST client credentials belong to a separate authentication layer. If a REST user lacks access to a resource, enforce application authorization before calling InfluxDB and return 403 from the application itself.

## 4. Creating Application Error Types Independent of InfluxDB

Controllers do not need to know about `FlightRuntimeException` or `InfluxDBApiHttpException`. Create an application error enum and exception class. Each public Java type below goes in its own file:

```java
import java.util.List;
import org.springframework.http.HttpStatus;

public enum StoreFailure {
    INVALID_DATA,
    QUERY_REJECTED,
    PARTIAL_WRITE,
    UPSTREAM_CREDENTIALS,
    RESOURCE_NOT_FOUND,
    PAYLOAD_TOO_LARGE,
    SCHEMA_LIMIT,
    RATE_LIMITED,
    TIMEOUT,
    UNAVAILABLE,
    UPSTREAM_FAILURE;

    public HttpStatus httpStatus() {
        return switch (this) {
            case INVALID_DATA, QUERY_REJECTED -> HttpStatus.BAD_REQUEST;
            case PARTIAL_WRITE, SCHEMA_LIMIT -> HttpStatus.UNPROCESSABLE_ENTITY;
            case UPSTREAM_CREDENTIALS, UPSTREAM_FAILURE -> HttpStatus.BAD_GATEWAY;
            case RESOURCE_NOT_FOUND -> HttpStatus.NOT_FOUND;
            case PAYLOAD_TOO_LARGE -> HttpStatus.PAYLOAD_TOO_LARGE;
            case RATE_LIMITED, UNAVAILABLE -> HttpStatus.SERVICE_UNAVAILABLE;
            case TIMEOUT -> HttpStatus.GATEWAY_TIMEOUT;
        };
    }

    public boolean retryableFor(InfluxOperation operation) {
        // A timed-out write may already have reached InfluxDB.
        if (operation == InfluxOperation.WRITE) {
            return false;
        }
        return switch (this) {
            case RATE_LIMITED, TIMEOUT, UNAVAILABLE -> true;
            default -> false;
        };
    }

    public String publicDetail() {
        return switch (this) {
            case INVALID_DATA -> "Submitted data is invalid.";
            case QUERY_REJECTED -> "Query request is invalid.";
            case PARTIAL_WRITE -> "Part of the submitted data was not accepted.";
            case UPSTREAM_CREDENTIALS -> "Storage service credentials are not configured with valid permissions.";
            case RESOURCE_NOT_FOUND -> "Requested data resource was not found.";
            case PAYLOAD_TOO_LARGE -> "Data payload exceeds the allowed limit.";
            case SCHEMA_LIMIT -> "Data exceeds storage schema limits.";
            case RATE_LIMITED -> "Storage service is rate limiting requests; please try again later.";
            case TIMEOUT -> "Storage service did not complete the request within the allowed time.";
            case UNAVAILABLE -> "Storage service is currently unavailable.";
            case UPSTREAM_FAILURE -> "Unable to complete the operation with the storage service.";
        };
    }
}

public record RejectedLine(Integer lineNumber, String reason) {}

public final class InfluxStoreException extends RuntimeException {
    private final InfluxOperation operation;
    private final StoreFailure failure;
    private final List<RejectedLine> rejectedLines;

    public InfluxStoreException(
            InfluxOperation operation,
            StoreFailure failure,
            List<RejectedLine> rejectedLines,
            Throwable cause) {
        super(failure.publicDetail(), cause);
        this.operation = operation;
        this.failure = failure;
        this.rejectedLines = List.copyOf(rejectedLines);
    }

    public InfluxOperation operation() {
        return operation;
    }

    public StoreFailure failure() {
        return failure;
    }

    public List<RejectedLine> rejectedLines() {
        return rejectedLines;
    }

    public HttpStatus httpStatus() {
        return failure.httpStatus();
    }

    public boolean retryable() {
        return failure.retryableFor(operation);
    }
}
```

`RejectedLine` retains only the line number and a sanitized message. Do not include `originalLine()` in default responses: Line Protocol can contain device identifiers, customer data, or sensitive values. The original exception remains as cause for controlled internal logging.

## 5. Writing InfluxFailureTranslator

The translator accepts both the active operation (`QUERY` or `WRITE`) and the root exception. The same server error code may require different interpretations depending on the operation: HTTP 400 on write usually means invalid data, whereas HTTP 400 on query usually means a rejected query/argument.

```java
public enum InfluxOperation {
    QUERY,
    WRITE
}
```

```java
import com.influxdb.v3.client.InfluxDBApiHttpException;
import com.influxdb.v3.client.InfluxDBPartialWriteException;
import org.apache.arrow.flight.FlightRuntimeException;
import org.apache.arrow.flight.FlightStatusCode;

import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import java.util.List;
import javax.net.ssl.SSLException;

public final class InfluxFailureTranslator {

    public InfluxStoreException translate(
            InfluxOperation operation,
            RuntimeException cause) {

        // Must catch subclass before InfluxDBApiHttpException.
        if (cause instanceof InfluxDBPartialWriteException partial) {
            List<RejectedLine> lines = partial.lineErrors().stream()
                .map(line -> new RejectedLine(
                    line.lineNumber(),
                    "Line rejected by validation or schema."
                ))
                .toList();
            return new InfluxStoreException(
                InfluxOperation.WRITE, StoreFailure.PARTIAL_WRITE, lines, cause
            );
        }

        if (cause instanceof InfluxDBApiHttpException http) {
            return translateHttp(operation, http);
        }

        if (hasCause(cause, SocketTimeoutException.class)) {
            return failure(operation, StoreFailure.TIMEOUT, cause);
        }
        if (hasCause(cause, ConnectException.class)) {
            return failure(operation, StoreFailure.UNAVAILABLE, cause);
        }
        if (hasCause(cause, UnknownHostException.class)
                || hasCause(cause, SSLException.class)) {
            return failure(operation, StoreFailure.UPSTREAM_FAILURE, cause);
        }

        if (cause instanceof FlightRuntimeException flight) {
            return translateFlight(operation, flight);
        }

        return failure(operation, StoreFailure.UPSTREAM_FAILURE, cause);
    }

    private InfluxStoreException translateHttp(
            InfluxOperation operation,
            InfluxDBApiHttpException exception) {

        int status = exception.statusCode();
        StoreFailure failure;

        if (status == 400) {
            failure = operation == InfluxOperation.WRITE
                ? StoreFailure.INVALID_DATA
                : StoreFailure.QUERY_REJECTED;
        } else if (status == 401 || status == 403) {
            failure = StoreFailure.UPSTREAM_CREDENTIALS;
        } else if (status == 404) {
            failure = StoreFailure.RESOURCE_NOT_FOUND;
        } else if (status == 408) {
            failure = StoreFailure.TIMEOUT;
        } else if (status == 413) {
            failure = StoreFailure.PAYLOAD_TOO_LARGE;
        } else if (status == 422) {
            failure = StoreFailure.SCHEMA_LIMIT;
        } else if (status == 429) {
            failure = StoreFailure.RATE_LIMITED;
        } else if (status == 503) {
            failure = StoreFailure.UNAVAILABLE;
        } else {
            failure = StoreFailure.UPSTREAM_FAILURE;
        }

        return failure(operation, failure, exception);
    }

    private InfluxStoreException translateFlight(
            InfluxOperation operation,
            FlightRuntimeException exception) {

        FlightStatusCode code = exception.status().code();
        StoreFailure failure = switch (code) {
            case INVALID_ARGUMENT -> operation == InfluxOperation.WRITE
                ? StoreFailure.INVALID_DATA
                : StoreFailure.QUERY_REJECTED;
            case NOT_FOUND -> StoreFailure.RESOURCE_NOT_FOUND;
            case UNAUTHENTICATED, UNAUTHORIZED ->
                StoreFailure.UPSTREAM_CREDENTIALS;
            case TIMED_OUT -> StoreFailure.TIMEOUT;
            case RESOURCE_EXHAUSTED -> StoreFailure.RATE_LIMITED;
            case UNAVAILABLE -> StoreFailure.UNAVAILABLE;
            default -> StoreFailure.UPSTREAM_FAILURE;
        };

        return failure(operation, failure, exception);
    }

    private static InfluxStoreException failure(
            InfluxOperation operation,
            StoreFailure failure,
            Throwable cause) {
        return new InfluxStoreException(operation, failure, List.of(), cause);
    }

    private static boolean hasCause(
            Throwable error,
            Class<? extends Throwable> expectedType) {
        for (Throwable current = error;
                current != null && current.getCause() != current;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

### 5.1. Principles in the Translator

1. Catch `InfluxDBPartialWriteException` before `InfluxDBApiHttpException`, since it is a subclass of the HTTP exception.
2. Use `statusCode()` for HTTP write errors and `status().code()` for Flight errors.
3. Preserve the original cause to log stack traces, yet never return `getMessage()` to REST callers.
4. Distinguish `UNAUTHENTICATED` for the InfluxDB token from application user authentication failures.
5. Mark only potentially transient failures as retryable; schema, query syntax, and credential errors will not resolve upon retry.

`NOT_FOUND` requires business context. If the database name comes from backend configuration, treat a missing database as a configuration/upstream error; if the API allows callers to query a specific resource, returning 404 may be appropriate.

## 6. Registering the InfluxDB Client as a Spring Singleton

In Spring Boot, create a single shared bean tied to the application lifecycle. `InfluxDBClient` manages both the HTTP write client and the Flight query client; creating a new instance per HTTP request increases connection, TLS/gRPC setup, and Arrow resource overhead. Close the client on Spring context shutdown.

### 6.1. Externalizing Configuration

```yaml
app:
  influx:
    url: ${INFLUX_URL}
    database: ${INFLUX_DATABASE}
    token: ${INFLUX_TOKEN}
    query-timeout: 8s
    write-timeout: 10s

spring:
  mvc:
    problemdetails:
      enabled: true
```

Never store real tokens in committed `application.yml` files. Use environment variables, platform secret stores, or a secret manager. Never print the full configuration object to logs because it may contain the token.

### 6.2. Binding Properties and Creating the Bean

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

```java
import java.time.Duration;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
    @NotBlank String url,
    @NotBlank String database,
    @NotBlank String token,
    @NotNull Duration queryTimeout,
    @NotNull Duration writeTimeout
) {}
```

```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.config.ClientConfig;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxClientConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        ClientConfig config = new ClientConfig.Builder()
            .host(properties.url())
            .token(properties.token().toCharArray())
            .database(properties.database())
            .queryTimeout(properties.queryTimeout())
            .writeTimeout(properties.writeTimeout())
            .build();

        return InfluxDBClient.getInstance(config);
    }
}
```

`queryTimeout` sets the default gRPC deadline for queries; if left null, queries can wait indefinitely. `writeTimeout` applies to the HTTP Write API. The older `timeout` property was deprecated in Java client 1.4.0; configuring the two timeouts separately is clearer. <sup>[7]</sup>

### 6.3. Lifecycle Scope

- Inject the bean into repositories/services via constructor injection.
- Never call `InfluxDBClient.getInstance()` inside controllers or individual service methods.
- Do not close the client after every query; close query streams after consumption and let Spring close the client at shutdown.
- If the application needs multiple databases, create client beans per configuration/database or pass appropriate `WriteOptions`/`QueryOptions` with the target database; do not mutate global config per request.
- When running multiple Spring Boot replicas, each replica maintains its own client, so account for total connections and concurrency against InfluxDB.

## 7. Translating Errors at the Repository/Service Boundary

Do not let controllers catch InfluxDB library exceptions directly. The repository/adapter knows which operation is executing and can translate technical exceptions into `InfluxStoreException`.

### 7.1. Query Repository

```java
import com.influxdb.v3.client.InfluxDBClient;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.springframework.stereotype.Repository;

@Repository
public class SensorQueryRepository {
    private final InfluxDBClient client;
    private final InfluxFailureTranslator translator;

    public SensorQueryRepository(
            InfluxDBClient client,
            InfluxFailureTranslator translator) {
        this.client = client;
        this.translator = translator;
    }

    public List<Map<String, Object>> latestByDevice(
            String deviceId,
            String startTime) {

        String sql = """
            SELECT time, device_id, temperature_c
            FROM sensor_readings
            WHERE device_id = $device
              AND time >= $start_time
            ORDER BY time DESC
            LIMIT 200
            """;

        Map<String, Object> parameters = Map.of(
            "device", deviceId,
            "start_time", startTime
        );

        try (Stream<Map<String, Object>> rows =
                 client.queryRows(sql, parameters)) {
            return rows.toList();
        } catch (RuntimeException exception) {
            throw translator.translate(InfluxOperation.QUERY, exception);
        }
    }
}
```

Keep stream consumption inside the `try` block because Flight errors may surface only while reading subsequent batches rather than immediately at `queryRows()`. `try-with-resources` closes the stream even if the iterator throws an exception.

### 7.2. Write Repository with Partial-Write Support

Java client 1.11.0 defaults to the V2 write API (`useV2Api=true`). `acceptPartial` applies only when writing via the V3 endpoint; with the V2 endpoint, this option is ignored. To receive `InfluxDBPartialWriteException`, configure `useV2Api(false)` for this write. <sup>[3], [6]</sup>

```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.write.WriteOptions;
import java.util.List;
import org.springframework.stereotype.Repository;

@Repository
public class SensorWriteRepository {
    private final InfluxDBClient client;
    private final InfluxFailureTranslator translator;

    private final WriteOptions partialWriteOptions =
        new WriteOptions.Builder()
            .useV2Api(false)
            .acceptPartial(true)
            .build();

    public SensorWriteRepository(
            InfluxDBClient client,
            InfluxFailureTranslator translator) {
        this.client = client;
        this.translator = translator;
    }

    public void writeBatch(List<String> lineProtocol) {
        try {
            client.writeRecords(lineProtocol, partialWriteOptions);
        } catch (RuntimeException exception) {
            throw translator.translate(InfluxOperation.WRITE, exception);
        }
    }
}
```

If business requirements demand all-or-nothing batches, set `acceptPartial(false)` on the V3 write endpoint and redesign response/error handling for that mode. When partial acceptance is enabled, retry only the rejected lines after fixing the cause; never resend already-succeeded lines blindly. When using the V2 write endpoint, `acceptPartial` is ignored and the endpoint rejects the entire batch if any line is invalid. <sup>[6], [8]</sup>

### 7.3. Never Discard the Root Cause

An anti-pattern:

```java
try {
    client.writeRecords(lines);
} catch (Exception exception) {
    throw new RuntimeException("Database error");
}
```

This discards the exception type, HTTP status, Flight status, and root cause. Instead, use the translator or wrap with the cause:

```java
catch (RuntimeException exception) {
    throw translator.translate(InfluxOperation.WRITE, exception);
}
```

Do not catch broad `Exception` across an entire service when database failures can be separated from programming errors, validation errors, or other system failures.

## 8. Mapping to HTTP Problem Details in Spring Boot

This example uses Spring Boot 3+ (Spring Framework 6+) and Java 17+. Spring Framework supports `ProblemDetail` per RFC 9457. `@RestControllerAdvice` can return `ProblemDetail` from `@ExceptionHandler`; `status` determines the HTTP status, while `properties` lets you attach extension fields such as error code, retryable, and trace ID. <sup>[9]</sup>

```java
import java.net.URI;
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.MDC;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(InfluxStoreException.class)
    public ResponseEntity<ProblemDetail> handleInfluxFailure(
            InfluxStoreException exception,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            exception.httpStatus(),
            exception.failure().publicDetail()
        );

        problem.setType(URI.create(
            "https://api.example.com/problems/influx/"
                + exception.failure().name().toLowerCase()
        ));
        problem.setTitle(titleFor(exception.failure()));
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", exception.failure().name());
        problem.setProperty("retryable", exception.retryable());

        String traceId = MDC.get("traceId");
        if (traceId != null && !traceId.isBlank()) {
            problem.setProperty("traceId", traceId);
        }

        if (!exception.rejectedLines().isEmpty()) {
            problem.setProperty(
                "rejectedLines",
                exception.rejectedLines()
            );
            problem.setProperty("partial", true);
        }

        return ResponseEntity
            .status(exception.httpStatus())
            .body(problem);
    }

    private String titleFor(StoreFailure failure) {
        return switch (failure) {
            case INVALID_DATA -> "Invalid data";
            case QUERY_REJECTED -> "Invalid query";
            case PARTIAL_WRITE -> "Data only partially written";
            case UPSTREAM_CREDENTIALS -> "Storage service configuration error";
            case RESOURCE_NOT_FOUND -> "Data not found";
            case PAYLOAD_TOO_LARGE -> "Payload too large";
            case SCHEMA_LIMIT -> "Data exceeds schema limits";
            case RATE_LIMITED -> "Storage service overloaded";
            case TIMEOUT -> "Query timed out";
            case UNAVAILABLE -> "Storage service temporarily unavailable";
            case UPSTREAM_FAILURE -> "Storage service error";
        };
    }
}
```

### 8.1. Example Response

When part of a write batch is rejected, the API can return:

```json
{
  "type": "https://api.example.com/problems/influx/partial_write",
  "title": "Data only partially written",
  "status": 422,
  "detail": "Part of the submitted data was not accepted.",
  "instance": "/api/sensors/batch",
  "code": "PARTIAL_WRITE",
  "retryable": false,
  "partial": true,
  "rejectedLines": [
    {
      "lineNumber": 4,
      "reason": "Line rejected by validation or schema."
    }
  ],
  "traceId": "01J..."
}
```

The API informs the caller that the batch did not fully succeed and which lines need fixing, without exposing tokens, internal hosts, stack traces, or `originalLine`. If you wish to return validation details, define an explicit allowlist of safe fields rather than forwarding raw InfluxDB responses.

### 8.2. Enabling Problem Details for Default Spring Errors

For Spring Boot MVC, configure:

```yaml
spring:
  mvc:
    problemdetails:
      enabled: true
```

This enables Problem Details for built-in MVC errors. The `@RestControllerAdvice` above remains responsible for mapping the custom `InfluxStoreException`. There is no need to extend `ResponseEntityExceptionHandler` if you are only handling application-specific exceptions. <sup>[9]</sup>

## 9. Retries and Idempotency

Retrying is a business decision, not merely repeating a method call. Distinguish transient errors that can self-heal from errors that persist until data or configuration is corrected.

| Application Error | Retry? | Action |
| --- | --- | --- |
| `INVALID_DATA`, `QUERY_REJECTED` | No | Fix input or query |
| `UPSTREAM_CREDENTIALS` | No | Check token, permissions, and secrets |
| `RESOURCE_NOT_FOUND` | Not automatically | Check database/table and request context |
| `PAYLOAD_TOO_LARGE` | Not with the same payload | Split batch or shrink payload |
| `SCHEMA_LIMIT` | No | Adjust schema or data |
| `PARTIAL_WRITE` | Do not retry entire batch | Fix and resend only rejected lines |
| `RATE_LIMITED` | Conditionally | Honor `Retry-After` if present; use backoff and jitter |
| `TIMEOUT` | Conditionally | Determine whether the operation can be re-executed safely |
| `UNAVAILABLE` | Conditionally | Bounded retries, backoff, and circuit breaker |
| `UPSTREAM_FAILURE` | Not by default | Investigate before retrying |

### 9.1. A Timeout Does Not Prove the Write Failed

If the client times out during a write, the server may have received and persisted the data while the response failed to reach the application. If the application resends a new point stamped with the current time, it may create a duplicate point rather than recovering the original one.

The `retryable` flag on the application error therefore depends on the operation: query timeouts/unavailability may be retried per policy, whereas write timeouts are not marked retryable by default. If writes carry a stable idempotency key/timestamp and the business layer controls replay, that layer can decide to retry explicitly.

To make writes safely replayable:

- Use a stable event timestamp supplied by the data source.
- Keep measurement/table, tag set, and field identities consistent.
- Never mint a fresh timestamp for each retry of the same event.
- Attach an event ID at the application layer if business deduplication is required.
- For batches, track per-item status and resend only unconfirmed records.

Never assume `writePoint()` or `writeRecords()` provides exactly-once semantics across network timeouts.

### 9.2. Handling Partial Writes Properly

With the V3 write endpoint and `acceptPartial=true`:

1. InfluxDB writes valid lines.
2. The server returns HTTP 400 listing rejected lines.
3. Java client 1.11.0 may throw `InfluxDBPartialWriteException`.
4. The application reads `lineErrors()` to identify line numbers and reasons.
5. Fix invalid data and resend only those lines; do not resend succeeded lines without an idempotent strategy.

If business rules require all-or-nothing, configure `acceptPartial(false)` on `/api/v3/write_lp`. Then the server rejects the entire batch if any line is invalid. The V2-compatible write endpoint already has all-or-nothing semantics; `acceptPartial` does not change that behavior. <sup>[6], [8]</sup>

### 9.3. Exponential Backoff and Circuit Breakers

Example bounded retry schedule: 200 ms, 400 ms, 800 ms, 1.6 s, with random jitter added, stopping after a small number of attempts. If the server returns `Retry-After`, read the header from cause `InfluxDBApiHttpException.getHeader("Retry-After")`, parse according to HTTP semantics, and honor that valid delay instead of aggressively retrying.

A circuit breaker stops sending requests when the dependency fails repeatedly:

- **Closed:** requests flow normally; error rate and latency are measured.
- **Open:** requests are rejected temporarily so InfluxDB has time to recover.
- **Half-open:** allows a few probe requests before closing again.

Never stack retries across multiple layers (controller, service, repository, HTTP client) because total attempts can multiply unexpectedly. Choose one layer to own the retry policy and align the overall deadline with the API's request timeout.

If using Resilience4j, include only `TIMEOUT`, `UNAVAILABLE`, and `RATE_LIMITED` in the retry predicate; exclude `INVALID_DATA`, `SCHEMA_LIMIT`, `UPSTREAM_CREDENTIALS`, and `PARTIAL_WRITE` from full-batch retries.

## 10. Logging, Metrics, and Health

Mapping errors to stable codes lets logs, dashboards, and alerts group failures without relying on server message wording that changes across versions.

### 10.1. Structured Logging

When the translator creates `InfluxStoreException`, log these fields:

- `operation`: QUERY or WRITE.
- `failureCode`: the `StoreFailure` code.
- `retryable`: whether policy permits retrying.
- `httpStatus` or `flightStatus`: upstream status if available.
- `durationMs`: operation duration.
- `traceId`: correlates logs with the request.
- `lineNumber`: failing line number for partial writes.

Never log tokens, authorization headers, query text containing sensitive data, `originalLine`, or full payloads. If root causes must be stored for investigation, write to access-restricted logs with redaction policies.

Example:

```java
private static final Logger log =
    LoggerFactory.getLogger(SensorQueryRepository.class);

try {
    return repositoryCall();
} catch (InfluxStoreException exception) {
    log.error(
        "InfluxDB operation failed operation={} failureCode={} retryable={} traceId={}",
        "QUERY",
        exception.failure(),
        exception.retryable(),
        MDC.get("traceId"),
        exception
    );
    throw exception;
}
```

### 10.2. Micrometer Metrics

Spring Boot Actuator auto-configures a Micrometer `MeterRegistry` when the appropriate dependency is on the classpath. You can record counters for database failures:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class InfluxFailureMetrics {
    private final MeterRegistry registry;

    public InfluxFailureMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            InfluxOperation operation,
            InfluxStoreException exception) {
        registry.counter(
            "influx.client.failures",
            "operation", operation.name().toLowerCase(),
            "failure", exception.failure().name().toLowerCase()
        ).increment();
    }
}
```

Also monitor successful/failed operation counts, query/write latencies, timeouts, partial-write line counts, and circuit-breaker states. Keep tag cardinality low using operation, failure code, and outcome. Never attach query strings, exception messages, device IDs, request IDs, or Line Protocol to metric tags.

Spring Boot Actuator provides the metrics endpoint to inspect registered meters; protect this endpoint with your environment's security policy and never expose all actuator endpoints to the public Internet. <sup>[10]</sup>

### 10.3. Readiness vs. Liveness

If InfluxDB is temporarily unavailable:

- Readiness may transition to DOWN so load balancers stop routing traffic to instances unable to serve database-dependent requests.
- Liveness should stay UP if the Spring Boot process itself is healthy and can recover once the dependency returns.
- Do not let InfluxDB outages cause Kubernetes to continuously restart the application; doing so creates connection storms and further overloads the dependency.

Health checks should use lightweight metadata checks with short timeouts, never queries scanning large datasets. When reporting DOWN, expose only dependency name and status; never leak internal endpoints or tokens.

## 11. Testing Error Mapping

Test the translator independently of the server to guarantee that identical exceptions always produce the same application error. Then use integration tests against the appropriate InfluxDB 3 Core/Enterprise instance to confirm server/client emit the expected exceptions.

### 11.1. Testing HTTP Statuses and Flight Statuses

```java
import com.influxdb.v3.client.InfluxDBApiHttpException;
import org.apache.arrow.flight.FlightStatusCode;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class InfluxFailureTranslatorTest {
    private final InfluxFailureTranslator translator =
        new InfluxFailureTranslator();

    @Test
    void mapsBackendCredentialsToGatewayFailure() {
        var source = new InfluxDBApiHttpException(
            "token rejected",
            new HttpHeaders(),
            401
        );

        InfluxStoreException result =
            translator.translate(InfluxOperation.QUERY, source);

        assertThat(result.failure())
            .isEqualTo(StoreFailure.UPSTREAM_CREDENTIALS);
        assertThat(result.httpStatus()).isEqualTo(HttpStatus.BAD_GATEWAY);
        assertThat(result.retryable()).isFalse();
        assertThat(result.getCause()).isSameAs(source);
    }

    @Test
    void mapsFlightUnavailableToRetryableServiceFailure() {
        var source = FlightStatusCode.UNAVAILABLE
            .toStatus()
            .toRuntimeException();

        InfluxStoreException result =
            translator.translate(InfluxOperation.QUERY, source);

        assertThat(result.failure()).isEqualTo(StoreFailure.UNAVAILABLE);
        assertThat(result.httpStatus())
            .isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);
        assertThat(result.retryable()).isTrue();
    }

    @Test
    void doesNotMarkTimedOutWriteAsAutomaticallyRetryable() {
        var source = FlightStatusCode.TIMED_OUT
            .toStatus()
            .toRuntimeException();

        InfluxStoreException result =
            translator.translate(InfluxOperation.WRITE, source);

        assertThat(result.failure()).isEqualTo(StoreFailure.TIMEOUT);
        assertThat(result.operation()).isEqualTo(InfluxOperation.WRITE);
        assertThat(result.retryable()).isFalse();
    }
}
```

### 11.2. Testing That Partial Writes Preserve Line Numbers

```java
import com.influxdb.v3.client.InfluxDBPartialWriteException;
import com.influxdb.v3.client.InfluxDBPartialWriteException.LineError;
import org.springframework.http.HttpHeaders;

import java.util.List;

@Test
void mapsPartialWriteWithoutExposingOriginalLine() {
    var source = new InfluxDBPartialWriteException(
        "partial write of line protocol occurred",
        new HttpHeaders(),
        400,
        List.of(new LineError(
            3,
            "invalid column type",
            "sensor,device=pump-07 temperature_c=\"bad\""
        ))
    );

    InfluxStoreException result =
        translator.translate(InfluxOperation.WRITE, source);

    assertThat(result.failure()).isEqualTo(StoreFailure.PARTIAL_WRITE);
    assertThat(result.rejectedLines())
        .containsExactly(new RejectedLine(
            3,
            "Line rejected by validation or schema."
        ));
    assertThat(result.getMessage())
        .doesNotContain("pump-07")
        .doesNotContain("temperature_c");
}
```

This test verifies that the line number is preserved while the raw payload does not leak into the exception's public message. If you change redaction policies, update tests alongside the response contract.

### 11.3. Testing the HTTP Contract

With `MockMvc` or `WebTestClient`, verify:

- `status` matches `StoreFailure.httpStatus()`.
- `code` is the stable application code, not a library exception name.
- `detail` contains no hosts, tokens, query text, or stack traces.
- `retryable` reflects policy accurately.
- `partial=true` appears only when line errors exist.
- `traceId` correlates to request logs.

### 11.4. Integration Testing with Real InfluxDB

Run these minimum scenarios on a dedicated test database:

1. Query using a token lacking read permission to verify Flight/auth error paths.
2. Send Line Protocol with an invalid field type via the V3 endpoint with `acceptPartial=true`.
3. Send the same payload with `acceptPartial=false` to verify all-or-nothing semantics.
4. Send a syntactically invalid query to verify `INVALID_ARGUMENT`/query rejection.
5. Stop or block connectivity to the server to verify timeout/UNAVAILABLE handling.
6. Verify API responses expose no tokens, original Line Protocol, or stack traces.

Never run error-write or partial-write tests against a production database.

## 12. Common Mistakes and Fixes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| InfluxDB returns 401/403 and REST API also returns 401 | Backend mapped service token errors straight to caller auth failures | Map to `UPSTREAM_CREDENTIALS` and 502; check service token and database permissions |
| Batch write gets HTTP 400 yet never catches `InfluxDBPartialWriteException` | Client uses V2 write endpoint, `acceptPartial=false`, or response lacks partial structure | Check `useV2Api(false)`, `acceptPartial(true)`, `/api/v3/write_lp` endpoint, and client version |
| Part of data was persisted yet app retried full batch | Unaware of partial-write semantics | Read `lineErrors()` and fix/resend only failed lines |
| Query reports `TIMED_OUT` | Query too broad or `queryTimeout` too short | Bound time range, project columns, aggregate server-side; tune deadline intentionally |
| Query reports `UNAVAILABLE` | Server down, DNS/network, proxy, or TLS issues | Check endpoint, gRPC/HTTP2, certificates, and server health; retry with backoff |
| Query reports `RESOURCE_EXHAUSTED` | Out of memory/quota or too many concurrent queries | Reduce concurrency, narrow queries, use bulkheads and backoff |
| REST API returns 404 even though database exists | Client points to wrong database or invalid query resource | Check database context and permissions; distinguish misconfigured database from caller-selected resources |
| Repeated schema conflicts | Field types vary across batches | Keep field types consistent; fix source data or manage schema migrations |
| ProblemDetail exposes SQL or tokens | Using `exception.getMessage()` as `detail` | Use fixed public messages only; keep cause in internal logs |
| Retries multiply requests severalfold | Retries configured at multiple layers | Pick one retry layer; cap attempts, add jitter and circuit breaker |
| Queries hang indefinitely | `queryTimeout` is null or no deadline configured | Set finite timeouts in `ClientConfig` and overall request deadlines |
| Write times out yet data appears | Server persisted write before client timed out | Use stable timestamps/event IDs and idempotency before replaying |

### 12.1. Distinguishing Write Timeouts and Query Timeouts

In the Java client:

- `writeTimeout` applies to the HTTP Write API.
- `queryTimeout` sets the gRPC deadline for the Query API.
- `queryTimeout=null` can allow queries to wait or run indefinitely.

Set the two timeouts according to their different workload profiles. Long analytical queries may need a larger deadline than a write call; do not force one timeout onto every operation. <sup>[7]</sup>

### 12.2. When to Return 502, 503, or 504?

- **502 Bad Gateway:** backend received an invalid upstream response or InfluxDB credentials configuration is invalid.
- **503 Service Unavailable:** InfluxDB is unavailable, rate limiting, or the circuit breaker is open.
- **504 Gateway Timeout:** query exceeded deadline or dependency did not respond within the gateway window.

These represent dependency failures in your application's API; there is no requirement to copy InfluxDB's internal status codes verbatim.

## 13. Self-Check Exercises with Answers

**Q1.** How does `InfluxDBApiHttpException` differ from `InfluxDBApiException`?  
**Answer:** It is a subclass for HTTP error responses and exposes `statusCode()` and `headers()`; the parent class is the general runtime exception for InfluxDB interactions.

**Q2.** Which exception can queries over Arrow Flight throw?  
**Answer:** `FlightRuntimeException`; inspect `status().code()` to classify the Flight status.

**Q3.** Why must `InfluxDBPartialWriteException` be caught before `InfluxDBApiHttpException`?  
**Answer:** Because the partial-write exception extends the HTTP exception; catching the parent first loses access to `lineErrors()`.

**Q4.** Under what conditions does Java client 1.11.0 throw `InfluxDBPartialWriteException`?  
**Answer:** V3 write endpoint, `accept_partial=true`, HTTP 400, and a response containing a structured `data` array of line errors.

**Q5.** Why should HTTP 401 from InfluxDB not be mapped to 401 on the REST API?  
**Answer:** That 401 indicates an invalid backend-to-database token; REST caller credentials are a separate layer. Return 502 and log the dependency configuration issue.

**Q6.** Which paths do `queryTimeout` and `writeTimeout` govern?  
**Answer:** `queryTimeout` sets the gRPC deadline for the Query API; `writeTimeout` applies to the HTTP Write API.

**Q7.** Why must a query stream be consumed inside `try-with-resources`?  
**Answer:** Flight errors can arise while consuming the stream; closing the stream guarantees resources are released even on failure.

**Q8.** When a partial write occurs, should the entire batch be resent?  
**Answer:** No. Valid lines may already be persisted; fix and resend only rejected lines, or configure all-or-nothing if business rules require it.

**Q9.** What should be included in ProblemDetail?  
**Answer:** Stable error code, status, safe public detail, retryable flag, trace ID, and sanitized line numbers if needed; never include tokens, stack traces, or original lines.

**Q10.** Should an InfluxDB outage cause the liveness probe to transition to DOWN?  
**Answer:** Usually no. Use readiness to stop receiving dependency-requiring traffic; liveness reflects the health of the Spring Boot process itself.

## 14. Implementation Checklist

- [ ] Use the InfluxDB 3 Java client matching the server version; verify `influxdb3-java` version is pinned in dependency management.
- [ ] Register a singleton `InfluxDBClient` Spring bean and close it on ApplicationContext shutdown.
- [ ] Load host, database, and token from environment/secret manager; never commit or log tokens.
- [ ] Set `queryTimeout` and `writeTimeout` separately; do not leave query timeout null when requests need finite deadlines.
- [ ] Separate HTTP write errors (`InfluxDBApiHttpException`) from Flight query errors (`FlightRuntimeException`).
- [ ] Catch `InfluxDBPartialWriteException` before the parent HTTP exception class.
- [ ] Expect partial-write details only when using the V3 write endpoint with `acceptPartial=true`.
- [ ] Place the translator at the repository/adapter boundary and preserve the root cause.
- [ ] Use stable application error codes; never use exception messages as API contracts.
- [ ] Map backend token failures to upstream errors rather than confusing them with caller authentication.
- [ ] Return RFC 9457 ProblemDetail; never expose stack traces, query text, tokens, or original lines.
- [ ] Close query Stream/Arrow resources inside `try-with-resources`.
- [ ] Retry conditionally with backoff/jitter and a single retry layer.
- [ ] Design idempotent writes before retrying timeouts; handle partial writes separately.
- [ ] Record metrics by operation/failure code with low-cardinality tags.
- [ ] Separate readiness and liveness; dependency outages should not automatically restart the process.
- [ ] Unit test the translator and HTTP contract; integration test partial writes on a dedicated test database.

### Official Reference Documentation

1. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): Java client, writes/queries, and dependencies.
2. [InfluxDB 3 Java client API — InfluxDBApiException](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBApiException.html): base runtime exception.
3. [InfluxDB 3 Java client API — InfluxDBApiHttpException](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBApiHttpException.html): HTTP status, headers, and accessors.
4. [InfluxDB 3 Java client API — InfluxDBPartialWriteException](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBPartialWriteException.html): line errors and API accessors.
5. [Apache Arrow Java — FlightRuntimeException](https://arrow.apache.org/java/current/reference/org.apache.arrow.flight.core/org/apache/arrow/flight/FlightRuntimeException.html): Flight status accessor.
6. [influxdb3-java release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/): partial write support and client 1.11.0 conditions.
7. [InfluxDB 3 Java client API — ClientConfig.Builder](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/config/ClientConfig.Builder.html): `queryTimeout`, `writeTimeout`, and client configuration.
8. [InfluxDB 3 Core — Write data / partial writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): `accept_partial`, V3 write endpoint, and batch semantics.
9. [Spring Framework — Error Responses and Problem Details](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail`, RFC 9457, and `@ControllerAdvice`.
10. [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registry and metrics endpoint.
11. [Apache Arrow Java — FlightStatusCode and CallStatus](https://arrow.apache.org/java/current/reference/org.apache.arrow.flight.core/org/apache/arrow/flight/CallStatus.html): Flight RPC status and code.
12. [Apache Arrow Java — FlightStatusCode](https://arrow.apache.org/java/current/reference/org.apache.arrow.flight.core/org/apache/arrow/flight/FlightStatusCode.html): status codes such as UNAVAILABLE, TIMED_OUT, UNAUTHENTICATED, and RESOURCE_EXHAUSTED.
13. [InfluxDB 3 Java client API — LineError](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBPartialWriteException.LineError.html): line number, error message, and original line.

**Remember:** Translate exceptions at the adapter/repository boundary so the API does not depend directly on InfluxDB or Arrow. HTTP write errors and Flight query errors have distinct taxonomies; partial writes may have already saved part of a batch. Preserve causes for logs, return only safe ProblemDetail responses, and retry according to idempotency and error class rather than retrying every exception.
