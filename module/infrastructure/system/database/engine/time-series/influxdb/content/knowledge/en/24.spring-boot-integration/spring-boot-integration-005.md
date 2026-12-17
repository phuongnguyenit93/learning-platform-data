# Designing Time-Range Queries and Limiting Result Volume

> **Chapter:** Spring Boot Integration. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides you through designing the InfluxDB query layer in a Spring Boot application so every request has a bounded time range, proper filters, and a capped row count. The primary examples use Java client 2.x with Flux; the final section compares 1.x InfluxQL and InfluxDB 3 SQL/InfluxQL to avoid using the wrong API and query language.

An endpoint like `/api/telemetry?from=...&to=...` can become an expensive query if callers are allowed to select multi-year ranges, many devices, and all fields. Placing `LIMIT 500` at the end of a query does not automatically make the scan cheap: the application still needs to bound time, filter measurement/tag/field early, select only needed columns, and choose an appropriate delivery mode. Note also that `limit()` in Flux applies per input table; if data is split across multiple series, a limit of 500 can return well over 500 rows in total.

## 1. Learning Objectives

After this lesson, you can:

1. Organize `InfluxDBClient` and `QueryApi` as Spring beans with clear lifecycles.
2. Accept and validate `from`, `to`, sensor ID, and `limit` from HTTP requests.
3. Write Flux queries with a bounded `range()`, early filters, and only required columns.
4. Distinguish per-Flux-table limits from global result limits.
5. Sort before limiting and choose a stable pagination strategy.
6. Use `aggregateWindow()` to reduce resolution for long-range dashboards.
7. Choose between bounded synchronous queries and streaming APIs for large results.
8. Avoid interpolating user input into queries in ways that create injection vulnerabilities.
9. Distinguish Java client 2.x/Flux from 1.x InfluxQL and InfluxDB 3 SQL/InfluxQL.

## 2. Query Architecture in Spring Boot

### 2.1. Separation of Responsibilities

A typical query flow:

~~~text
HTTP request
    |
    v
Controller
    |  parse from/to, sensorId, pageSize
    v
Validation
    |  check range, maximum lookback, allowed page size
    v
Query service
    |  build Flux/SQL with bounded time range
    v
QueryApi / InfluxDB 3 client
    |  execute and map rows
    v
DTO response
~~~

The controller receives parameters and returns the HTTP response. The service handles business validation and query construction. The client is created once in the Spring context and reused; never create a new `InfluxDBClient` per request. Results are mapped into DTOs so internal `FluxRecord` structures or InfluxDB schemas are not exposed directly by the API.

### 2.2. Choosing the Client by Server Version

| Server | Java Client | Query Language | Query API |
| --- | --- | --- | --- |
| InfluxDB 1.x | v1 Java client or HTTP API | InfluxQL | Query API v1 |
| InfluxDB 2.x / Cloud TSM | `influxdb-client-java` | Flux; InfluxQL via compatibility API | `QueryApi` |
| InfluxDB 3 Core/Enterprise | `influxdb3-java` | SQL or InfluxQL | `InfluxDBClient.query()` over Flight |

The `influxdb-client-java` client is the JVM library for InfluxDB 2.x and Flux. InfluxDB 3 uses the separate `influxdb3-java` library; the v2 `/api/v2/query` endpoint and Flux tooling cannot query InfluxDB 3 Core. Do not just swap the server URL while keeping `QueryApi`/Flux when migrating from 2.x to 3.x.

### 2.3. Dependency for 2.x Examples

Examples use Java client 2.x version 8.0.0:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Client 8.x requires Java 17 or higher. If your project uses an older JDK, check compatible client branches before upgrading the dependency. The Spring Boot examples below use Java 17 and configuration via `@ConfigurationProperties`.

## 3. Receiving and Validating Time Ranges from HTTP Requests

### 3.1. Use Instant Instead of Arbitrary Time Strings

The API should accept timezone-aware ISO-8601 timestamps, for example:

~~~http
GET /api/telemetry/temperature?from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z&sensorId=aq-17&limit=200
~~~

Use `Instant` in Java to normalize instants to UTC. Avoid accepting free-form time strings and concatenating them directly into Flux or SQL. If a client sends `2026-12-01T07:00:00+07:00`, `Instant` converts it to the exact same UTC instant `2026-12-01T00:00:00Z`.

### 3.2. Essential Validation Rules

A telemetry read endpoint should validate at least:

| Parameter | Rule |
| --- | --- |
| `from` | Required, parseable into `Instant` |
| `to` | Required, parseable, and strictly greater than `from` |
| Time span | Must not exceed the endpoint's lookback limit, e.g., 7 days |
| `sensorId` | Matches the system's permitted ID format |
| `limit` | Within range 1–500; never allow callers to request unbounded results |
| Field/measurement | Selected from an application-defined allowlist, never arbitrary column names |

The 7-day and 500-row caps are illustrative policies. Chart endpoints may allow longer spans when querying downsampled data; raw debug endpoints should enforce shorter lookbacks. Pick limits based on ingest cadence, cardinality, latency targets, and response payload size.

### 3.3. Use Half-Open Intervals

Define the time range as:

\[
[from,\ to)
\]

That means `from` is inclusive and `to` is exclusive. Flux `range()` has these exact semantics. Two adjacent requests `[10:00, 11:00)` and `[11:00, 12:00)` will not double-count a point at 11:00.

Never make `to` inclusive in the controller while exclusive in the query or vice versa. A consistent convention prevents duplicate or missing boundary points across pagination, exports, and reconciliation.

## 4. Configuring the InfluxDB Client as Spring Beans

### 4.1. application.yml

Do not commit real tokens into configuration files. Supply connection details via environment variables or a secret store:

~~~yaml
app:
  influx:
    url: ${INFLUX_URL}
    token: ${INFLUX_TOKEN}
    org: ${INFLUX_ORG}
    bucket: ${INFLUX_BUCKET}
~~~

### 4.2. Properties Record

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
    String url,
    String token,
    String org,
    String bucket
) {}
~~~

With Spring Boot 3 and Java 17, a record with a single constructor can be bound from external configuration. In real applications, add validation for URL, organization, bucket, and token at startup so configuration errors are caught early.

### 4.3. Initializing the Client Once

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        return InfluxDBClientFactory.create(
            properties.url(),
            properties.token().toCharArray(),
            properties.org(),
            properties.bucket()
        );
    }

    @Bean
    QueryApi influxQueryApi(InfluxDBClient client) {
        return client.getQueryApi();
    }
}
~~~

Spring manages the client as a singleton bean and invokes `close()` when the context stops. `QueryApi` is obtained from the client and reused across services. Never log tokens, create a client per request, or close the client after a query.

## 5. Writing Flux Queries with Bounded Time Ranges

### 5.1. range() Must Immediately Follow from()

Flux requires a time range when querying time-series data. Example:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-12-01T00:00:00Z,
        stop: 2026-12-02T00:00:00Z
    )
~~~

`start` is inclusive; `stop` is exclusive. Relative times such as `start: -6h` can be used, but reporting or export APIs should generally accept explicit `from` and `to` so runs are reproducible.

Never use `from(bucket: "telemetry")` without `range()` for a web endpoint. Unbounded queries can scan massive amounts of data and be rejected or consume excessive resources.

### 5.2. Filter Measurement, Field, and Tag Early

Example retrieving only one sensor's temperature:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-12-01T00:00:00Z,
        stop: 2026-12-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
~~~

Filtering by measurement, field, and tag narrows the dataset before sorting, grouping, or aggregating. Never pull all measurements/fields into Java and filter in application memory.

### 5.3. Return Only Required Columns

If the DTO only needs timestamp, sensor ID, and measured value, use `keep()`:

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
    |> keep(columns: ["_time", "_value", "sensor_id"])
~~~

Reducing columns makes responses lighter and simplifies mapping. Avoid calling `keep()` before finishing with columns needed for filtering, grouping, or sorting.

### 5.4. Building a Row-Limited Query

Example fetching the 200 latest points:

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
    |> keep(columns: ["_time", "_value", "sensor_id"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 200)
~~~

Always place `sort()` before `limit()` when an endpoint requests the "latest" or "oldest" points. `limit()` takes the first rows in the current order; without sorting, never assume they are the newest points.

## 6. Understanding Per-Table Limits in Flux

### 6.1. Why Can limit(200) Return More Than 200 Rows?

Flux organizes results into multiple tables by group key. `limit(n: 200)` returns up to 200 rows from **each input table**, not 200 rows across the entire stream by default.

For example, suppose data is partitioned into 20 tables by `host` or tag set. If each table returns 200 rows, the combined result can reach 4,000 rows. This is a common bug when a Spring Boot application inserts `limit(n: pageSize)` into a query and assumes it acts as a hard cap on the HTTP response.

### 6.2. Limiting per Series/Table

If an endpoint returns per-sensor data and requires at most 100 points per sensor, group by sensor and apply limit:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> group(columns: ["sensor_id"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 100)
~~~

The result contains at most 100 rows in each `sensor_id` table. With 50 sensors, total rows can reach 5,000. Therefore, the endpoint must also bound how many sensors can be selected or how many tables may be returned.

### 6.3. Limiting the Entire Stream

If an endpoint requires at most 200 rows across all sensors, merge tables first, re-sort, and then limit:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> keep(columns: ["_time", "_value", "sensor_id"])
    |> group()
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 200)
~~~

`group()` with no column list merges all tables into a single table; `sort()` must run after `group()` because grouping does not preserve order. Then `limit(n: 200)` applies to the unified table, enforcing a row hard cap on this query result.

In exchange, merging and sorting across all series can consume significant memory and CPU. Use this only when global ordering is genuinely needed. If a user only views one sensor, filtering to that sensor and keeping the query narrow is usually much more efficient.

### 6.4. limit Offset Also Applies per Table

Flux supports:

~~~flux
|> limit(n: 100, offset: 200)
~~~

`offset` skips 200 rows before taking 100 rows in each input table. With multiple tables, this is not a global offset. For large datasets, avoid deep offset pagination because newly ingested data can shift positions between calls, causing subsequent pages to duplicate or skip points.

## 7. Stable Pagination for APIs

### 7.1. Using Timestamp Cursors When Querying One Series

For an endpoint already filtered to one `sensor_id` and one field, you can use the timestamp of the previous page's last item as a cursor. The first page queries `[from, to)`; if the last point on the page has timestamp `2026-12-01T10:15:00Z`, the next page sets `stop` to that timestamp:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-12-01T00:00:00Z,
        stop: 2026-12-01T10:15:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 100)
~~~

Because `stop` is exclusive, the point at the cursor timestamp does not appear again. Subsequent pages step backward in time within the original `from` bound. This works well when each series has at most one point per field at a given timestamp.

### 7.2. When Multiple Series Share Timestamps

When querying multiple sensors, hosts, or fields, a timestamp alone may not suffice as a cursor because multiple points can share the same `_time`. The cursor must include additional stable dimensions to establish a unique ordering, such as `(time, sensor_id)` or another business key.

Do not build a cursor solely from `_time` for a multi-series global result with coinciding timestamps; the next page may drop points sharing the timestamp of the previous page's last point. Where building a stable composite cursor is difficult, scope the endpoint to a single series or use a SQL/keyset query with an appropriate tuple comparison.

### 7.3. Offset Pagination Against Growing Data

Suppose page one fetches the 100 newest rows. Before calling page two with offset 100, 10 new points are ingested. The result order shifts, so offset 100 returns part of the points already seen on page one. Timestamp cursors combined with fixed `from`/`to` bounds for the query session prevent this drift.

For long exports, establish a fixed snapshot window at the start and store `from`, `to`, filters, cursor, and export state. Never let each page re-evaluate `to = now()` because the dataset shifts while the user is paging.

## 8. Reducing Row Count with aggregateWindow()

### 8.1. Raw Points or Aggregated Data?

A one-day dashboard with one-second data requires 86,400 points per sensor. If the goal is simply viewing trends, returning 1 point per minute (1,440 rows) or every 5 minutes (288 rows) is usually far more appropriate.

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.sensor_id == "aq-17"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
    |> keep(columns: ["_time", "_value", "sensor_id"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 300)
~~~

`aggregateWindow()` groups samples into 5-minute windows before returning data. For charts, `mean`, `min`, `max`, `last`, or `count` answer different questions; choose the function based on the metric's semantics instead of defaulting everything to mean.

### 8.2. Choosing Aggregation Windows by Query Width

| Query Span | Suggested Resolution | Purpose |
| --- | --- | --- |
| 15 minutes | Raw or 10–30 seconds | Inspect spikes and debug |
| 6 hours | 1 minute | Shift operational monitoring |
| 24 hours | 5 minutes | Daily dashboard |
| 7 days | 15 minutes or 1 hour | Weekly trends |
| 30–90 days | 1 hour or 1 day | Reporting and trend analysis |

These are design examples, not rigid rules. Account for source cadence, spike frequency, alert needs, and display resolution. Aggressive downsampling can hide brief spikes; consider returning `max`/`min` alongside `mean`.

### 8.3. Empty Windows and Missing Data

`createEmpty: false` omits windows containing no points. That means "no samples," not a value of 0. If a dashboard must distinguish a sensor that stopped reporting from one measuring 0, return `count` or freshness metadata and handle missing data explicitly.

## 9. Integrating QueryApi into a Spring Boot Service

### 9.1. Result DTO

~~~java
import java.time.Instant;

public record TemperatureSample(
    Instant time,
    String sensorId,
    double value
) {}
~~~

The DTO holds only the fields the API needs. Never expose the full metadata map or unused fields from `FluxRecord`.

### 9.2. Service with Hard Cap and Time Range

The following example:
- Permits querying at most 7 days.
- Bounds page size from 1 to 500.
- Allows only sensor IDs matching the defined format.
- Uses `range()` with explicit `start` and `stop`.
- Merges tables and sorts to guarantee the total result cap.

~~~java
import com.influxdb.client.QueryApi;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;

import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

@Service
public class TemperatureQueryService {

    private static final Duration MAX_RANGE = Duration.ofDays(7);
    private static final int MAX_LIMIT = 500;
    private static final Pattern SENSOR_ID =
        Pattern.compile("[A-Za-z0-9._:-]{1,64}");

    private final QueryApi queryApi;
    private final InfluxProperties properties;

    public TemperatureQueryService(
        QueryApi queryApi,
        InfluxProperties properties
    ) {
        this.queryApi = queryApi;
        this.properties = properties;
    }

    public List<TemperatureSample> find(
        Instant from,
        Instant to,
        String sensorId,
        int limit
    ) {
        validate(from, to, sensorId, limit);

        String flux = """
            from(bucket: %s)
                |> range(
                    start: time(v: %s),
                    stop: time(v: %s)
                )
                |> filter(fn: (r) =>
                    r._measurement == "temperature" and
                    r._field == "value" and
                    r.sensor_id == %s
                )
                |> keep(columns: ["_time", "_value", "sensor_id"])
                |> group()
                |> sort(columns: ["_time"], desc: true)
                |> limit(n: %d)
            """.formatted(
                fluxString(properties.bucket()),
                fluxString(DateTimeFormatter.ISO_INSTANT.format(from)),
                fluxString(DateTimeFormatter.ISO_INSTANT.format(to)),
                fluxString(sensorId),
                limit
            );

        List<FluxTable> tables = queryApi.query(flux, properties.org());
        List<TemperatureSample> result = new ArrayList<>();

        for (FluxTable table : tables) {
            for (FluxRecord record : table.getRecords()) {
                Object rawValue = record.getValueByKey("_value");
                Object rawSensor = record.getValueByKey("sensor_id");
                Instant time = record.getTime();

                if (time != null &&
                    rawValue instanceof Number number &&
                    rawSensor instanceof String id) {
                    result.add(new TemperatureSample(
                        time,
                        id,
                        number.doubleValue()
                    ));
                }
            }
        }

        return List.copyOf(result);
    }

    private static void validate(
        Instant from,
        Instant to,
        String sensorId,
        int limit
    ) {
        if (from == null || to == null || !from.isBefore(to)) {
            throw new IllegalArgumentException(
                "from must be before to"
            );
        }

        if (Duration.between(from, to).compareTo(MAX_RANGE) > 0) {
            throw new IllegalArgumentException(
                "Query range exceeds 7 days"
            );
        }

        if (sensorId == null || !SENSOR_ID.matcher(sensorId).matches()) {
            throw new IllegalArgumentException("Invalid sensorId");
        }

        if (limit < 1 || limit > MAX_LIMIT) {
            throw new IllegalArgumentException(
                "limit must be within 1..500"
            );
        }
    }

    private static String fluxString(String value) {
        return "\"" +
            value.replace("\\", "\\\\")
                 .replace("\"", "\\\"") +
            "\"";
    }
}
~~~

The example uses synchronous `QueryApi.query()` returning `List<FluxTable>`. This fits endpoints with small hard caps such as 500 rows. `fluxString()` escapes Flux strings; `sensorId` is also validated against a character allowlist before entering the query. The bucket comes from configuration, never an arbitrary bucket name from the request.

In production applications, map validation failures to HTTP 400 with `@ControllerAdvice`. Timeouts, authorization errors, or query syntax errors must be distinguished from input errors; never return tokens, queries containing secrets, or internal stack traces to HTTP clients.

### 9.3. Controller Accepting ISO-8601 Parameters

~~~java
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.time.Instant;
import java.util.List;

@RestController
public class TemperatureController {

    private final TemperatureQueryService service;

    public TemperatureController(TemperatureQueryService service) {
        this.service = service;
    }

    @GetMapping("/api/telemetry/temperature")
    public List<TemperatureSample> get(
        @RequestParam
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
        Instant from,

        @RequestParam
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
        Instant to,

        @RequestParam String sensorId,

        @RequestParam(defaultValue = "200") int limit
    ) {
        return service.find(from, to, sensorId, limit);
    }
}
~~~

The endpoint does not accept `measurement`, `_field`, bucket name, or Flux expressions from callers. If metric selection is needed, map a server-side enum/API ID to fixed measurement and field constants.

## 10. Query Parameters and Preventing Injection

### 10.1. Never Concatenate Unvalidated Input Directly

Dangerous example:

~~~java
String flux = "from(bucket: \"" + bucketFromRequest + "\")"
    + " |> filter(fn: (r) => r.sensor_id == \"" + sensorId + "\")";
~~~

If `sensorId` contains quotes or Flux syntax, the query string can be altered unexpectedly. Never accept arbitrary measurement, field, bucket names, or query fragments from requests. Use parsed types, allowlist validation, and query-language-appropriate escaping.

### 10.2. Parameterized Flux Queries on InfluxDB Cloud

The Java client provides an overload `QueryApi.query(query, org, params)` for parameterized Flux queries. However, current API documentation notes that query parameters are supported only on InfluxDB Cloud; do not assume this overload works on all InfluxDB OSS 2.x builds.

Example parameterized query structure:

~~~java
String flux = """
    from(bucket: params.bucket)
        |> range(
            start: time(v: params.start),
            stop: time(v: params.stop)
        )
        |> filter(fn: (r) => r.sensor_id == params.sensor)
        |> limit(n: params.maxRows)
    """;

Map<String, Object> params = Map.of(
    "bucket", properties.bucket(),
    "start", from.toString(),
    "stop", to.toString(),
    "sensor", sensorId,
    "maxRows", limit
);

List<FluxTable> tables = queryApi.query(
    flux,
    properties.org(),
    params
);
~~~

Use this overload when the deployment is InfluxDB Cloud supporting parameterized Flux and supported parameter types (int, float, and string). For OSS 2.x, verify capabilities on the target version; if unsupported, keep a fixed query template and validate and escape application-supplied literals.

## 11. Streaming When Results Are Large

### 11.1. Never Materialize Large Responses into a List

Synchronous `QueryApi.query()` returns all results as `List<FluxTable>`. The Java client Javadoc explicitly notes this is not intended for queries with large results. For exports or high row counts, use the streaming overload:

~~~java
queryApi.query(
    flux,
    properties.org(),
    (cancellable, record) -> {
        // Map record to DTO and write to a bounded sink/batch.
        // Call cancellable.cancel() when the consumer stops reading.
    },
    error -> {
        // Record error and propagate to HTTP handler.
    },
    () -> {
        // Complete stream when the server finishes sending results.
    }
);
~~~

The callback receives each `FluxRecord` and can cancel the query via `Cancellable`. In Spring MVC, bridge callbacks to an async response mechanism; in WebFlux, bridge to a publisher/sink with backpressure and error handling. Never invoke the async API and immediately return an HTTP response while the query is still executing.

### 11.2. Limiting at Both Database and Application Layers

A safe pipeline applies multiple layers of limits:

1. **Time range:** cap the queried hours/days.
2. **Predicates:** filter measurement, field, and tags.
3. **Aggregation:** reduce row counts before returning long-range charts.
4. **Database query limit:** `limit()` or `LIMIT`.
5. **Application hard cap:** verify maximum row count and DTO payload size.
6. **Streaming/backpressure:** avoid retaining large result sets on the heap.
7. **HTTP response policy:** bound response size, timeouts, and concurrent requests.

`LIMIT` is only one layer of defense. If a query must sort millions of points before taking 100, read and sort costs can still be high. Push narrow ranges and filters to the start of the pipeline, and reduce resolution when business rules allow.

## 12. Differences Between 1.x InfluxQL and InfluxDB 3 SQL

### 12.1. InfluxDB 1.x: InfluxQL

Example querying one sensor over a time range:

~~~sql
SELECT "value", "sensor_id"
FROM "telemetry"."autogen"."temperature"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
  AND "sensor_id" = 'aq-17'
ORDER BY time DESC
LIMIT 200
~~~

`LIMIT` caps returned points; `SLIMIT` caps the number of series. When querying a measurement with multiple series, never assume `LIMIT 200` is a hard cap on total HTTP response rows. Check per-series semantics and use `SLIMIT`/tag filters to bound series count.

### 12.2. InfluxDB 3 Core: SQL and v3 Java Client

InfluxDB 3 Core supports SQL and InfluxQL; Flux is not supported. SQL uses `WHERE` to bound time and `LIMIT` to cap the total rows in the result set:

~~~sql
SELECT time, sensor_id, value
FROM temperature
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
  AND sensor_id = 'aq-17'
ORDER BY time DESC
LIMIT 200
~~~

The v3 Java client returns query results as `Stream<Object[]>`, which can be processed row by row:

~~~java
import com.influxdb.v3.client.InfluxDBClient;

import java.util.stream.Stream;

char[] token = System.getenv("INFLUX_TOKEN").toCharArray();

try (InfluxDBClient client =
         InfluxDBClient.getInstance(url, token, database);
     Stream<Object[]> rows = client.query(sql)) {

    rows.forEach(row -> {
        // Map columns in SELECT order: time, sensor_id, value.
        // Convert each row to a DTO or write to an output stream.
    });
}
~~~

In a Spring Boot application, the v3 client should also be managed as a singleton bean and closed when the context stops. Do not use `influxdb-client-java`/Flux `QueryApi` to query InfluxDB 3 Core.

InfluxDB 3 Core currently enforces a query time range limit of roughly 72 hours to protect performance. For longer historical exports, split into smaller windows within Core's limit, process each batch, and persist checkpoints. This limit is documented for Core; verify the actual release and edition before applying to Enterprise or Cloud services.

### 12.3. Comparison Table of Limits

| Version | Language | Row Limit | Notes |
| --- | --- | --- | --- |
| 1.x | InfluxQL | `LIMIT` and `SLIMIT` | Watch series count and per-series semantics |
| 2.x | Flux | `limit(n:)` per input table | Merge tables for a stream-wide hard cap |
| 2.x compatibility | InfluxQL | `LIMIT`/`SLIMIT` | Queries buckets via DBRP mapping |
| 3 Core | SQL | `LIMIT N` on result set | Query time range currently ~72 hours |
| 3 Core | InfluxQL | `LIMIT` per group, `SLIMIT` per series | Do not use Flux |

## 13. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Endpoint returns too many rows despite `limit(200)` | Flux has multiple input tables; limit applies per table | Filter to one series or `group()` then sort/limit globally |
| Results are not the latest points | Limit ran before sort or no sort applied | Sort descending by `_time` before limiting |
| Query is slow despite returning 100 rows | Range too wide, late filter, sorting huge dataset | Bound time range and filter measurement/tag/field early |
| Page 2 duplicates or skips points | Using offset while new data continuously ingests | Use time cursor and fix the query interval |
| Next page drops points sharing timestamp | Cursor uses only time across multiple series | Use composite cursor (time + series key) or restrict to one series |
| Flux query rejected | Missing `range()` or oversized range | Always use bounded time ranges and enforce endpoint limits |
| High Spring Boot heap | Synchronous `query()` materializes a huge List | Lower limit or switch to callback streaming |
| Query injection | Concatenating tag/bucket/field from request directly | Parameterized queries where supported; otherwise validate and escape literals |
| Dashboard has gaps | Aggregate drops empty windows | Return count/freshness and distinguish missing from zero |
| API returns extra columns | Query uses `*` without projection | Use `keep()` in Flux or select explicit columns in SQL |
| Moving to InfluxDB 3 breaks Flux | InfluxDB 3 Core does not support Flux | Use `influxdb3-java` with SQL/InfluxQL |
| Historical InfluxDB 3 Core export fails or overloads | Query range exceeds Core limit | Batch into ~72-hour windows or smaller |

## 14. Lab Exercise: Building a Hard-Capped Temperature Read Endpoint

### 14.1. Requirements

Build the endpoint:

~~~http
GET /api/telemetry/temperature?from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z&sensorId=aq-17&limit=200
~~~

Constraints:
- `from` and `to` required.
- `from` strictly less than `to`.
- Query span at most 7 days.
- Sensor ID validated against allowlist.
- Default limit 200, maximum 500.
- Return only `time`, `sensorId`, `value`.
- Results ordered descending by time.
- Entire response must never exceed the hard cap.

### 14.2. Implementation Steps

1. Add the JDK-compatible 2.x Java client dependency.
2. Create `InfluxProperties` and configure environment variables.
3. Create singleton `InfluxDBClient` and `QueryApi` bean.
4. Write `TemperatureQueryService` with validation.
5. Use `range()` with two absolute timestamps.
6. Filter measurement, field, and `sensor_id`.
7. Use `keep()` to retain three columns.
8. Merge tables, sort by `_time` descending, and limit.
9. Map `FluxRecord` to DTO.
10. Create controller accepting ISO-8601 request parameters and handling validation errors.

### 14.3. Test Cases

| Input | Expected Outcome |
| --- | --- |
| `from >= to` | HTTP 400 |
| 8-day span | HTTP 400 per lab policy |
| `limit=0` | HTTP 400 |
| `limit=501` | HTTP 400 |
| `sensorId` with disallowed characters | HTTP 400 |
| Valid range, no points | HTTP 200 with empty list |
| Multiple series in same bucket | Total rows do not exceed 500 |
| Valid query with points | Newest rows appear first |

Do not verify merely by looking at `limit(n:)` in the query. Generate data across multiple tag sets/series and confirm total mapped DTOs never exceed the endpoint cap.

## 15. Self-Check Exercises

### Exercise 1 — Time Range

Why should the endpoint require both `from` and `to` instead of only `from`?

**Answer:** Having both bounds clearly limits scan scope, makes queries reproducible, and supports stable pagination. With only `from`, the server must supply `stop` and enforce an equivalent lookback cap.

### Exercise 2 — Exclusive Stop

In Flux `range(start: A, stop: B)`, is a point at exact timestamp B returned?

**Answer:** No. Start is inclusive, stop is exclusive.

### Exercise 3 — Per-Table Limit

There are 12 Flux tables, each with 100 rows, and the query uses `limit(n: 100)`. What is the maximum total row count?

**Answer:** 1,200 rows because limit applies per input table.

### Exercise 4 — Global Hard Cap

To get at most 200 rows across all sensors, what must precede `limit(n: 200)`?

**Answer:** Merge tables with `group()` with no column list, then re-`sort()` and `limit()`. Weigh the cost of merging/sorting; filter and bound time beforehand.

### Exercise 5 — Sort and Limit Order

Does `limit(n: 100) |> sort(columns: ["_time"], desc: true)` guarantee the 100 newest points?

**Answer:** No. It only sorts the 100 rows selected beforehand. Sort must precede limit.

### Exercise 6 — Pagination

Why can offset pagination duplicate rows while sensors keep ingesting?

**Answer:** New points shift result ordering between requests. Timestamp cursors with fixed time bounds allow subsequent pages to continue cleanly from the last read point.

### Exercise 7 — Aggregation

A 30-day dashboard does not need every one-second sample. How should result volume be reduced?

**Answer:** Use `aggregateWindow()` with an appropriate interval like 1 hour or 1 day and the right aggregation function, such as mean/min/max/count.

### Exercise 8 — Streaming

When a query may return hundreds of thousands of rows, should you use synchronous `QueryApi.query()` returning `List<FluxTable>`?

**Answer:** No. Use the `QueryApi` streaming callback and process results in a bounded/backpressured stream.

### Exercise 9 — Query Parameters

Can the 2.x Java client overload `query(query, org, params)` be used by default on all InfluxDB OSS 2.x instances?

**Answer:** No. Current API documentation states parameterized Flux queries are only supported on InfluxDB Cloud. Verify the deployment before using it.

### Exercise 10 — InfluxDB 3 Core

An application sends Flux via v2 `QueryApi`, and the server is migrated to InfluxDB 3 Core. What needs to change?

**Answer:** Use `influxdb3-java` and query with SQL or InfluxQL. Flux and `/api/v2/query` are not supported for Core queries.

## 16. Key Takeaways

- A query API needs a bounded time range, proper filters, and an application-enforced hard cap.
- Use `Instant` to parse ISO-8601 timestamps and normalize to UTC.
- Flux `range()` includes start and excludes stop.
- Filter measurement, field, and tags early; `keep()` only returned columns.
- Flux `limit()` applies per input table. For a stream-wide hard cap, merge tables, re-sort, and limit.
- Sort must come before limit when fetching latest points or top-N.
- Use cursor/keyset pagination for actively ingesting data; offsets cause page drift.
- Use `aggregateWindow()` to downsample when dashboards show long-term trends.
- Use callback streaming for large results; synchronous List APIs do not fit very large responses.
- Java client 2.x uses Flux `QueryApi`; InfluxDB 3 uses the v3 client and SQL/InfluxQL, not Flux.
- The 72-hour limit is documented behavior for current InfluxDB 3 Core; verify the exact edition/release when planning historical exports.

## Official Reference Documentation

1. [InfluxDB OSS v2 — Query with Flux: time range and query API](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/)
2. [Flux — range(): inclusive start and exclusive stop](https://docs.influxdata.com/flux/v0/stdlib/universe/range/)
3. [Flux — limit(): limiting n rows per input table](https://docs.influxdata.com/flux/v0/stdlib/universe/limit/)
4. [Flux — group(): merging tables with empty columns and re-sorting](https://docs.influxdata.com/flux/v0/stdlib/universe/group/)
5. [Flux — sort(): sorting within each table](https://docs.influxdata.com/flux/v0/stdlib/universe/sort/)
6. [InfluxDB Java client 2.x — QueryApi: synchronous List and streaming callback](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html)
7. [InfluxDB Java client 2.x — FluxRecord: getTime and getValueByKey](https://influxdata.github.io/influxdb-client-java/influxdb-client-core/apidocs/com/influxdb/query/FluxRecord.html)
8. [InfluxDB OSS v2 — Parameterized Flux queries: Cloud support scope](https://docs.influxdata.com/influxdb/cloud/query-data/parameterized-queries/)
9. [InfluxDB 1.x — LIMIT and SLIMIT](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
10. [InfluxDB 3 Core — Query data: SQL/InfluxQL and ~72-hour time range limit](https://docs.influxdata.com/influxdb3/core/get-started/query/)
11. [InfluxDB 3 Core — Basic SQL query: time predicates and result limits](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/)
12. [InfluxDB 3 Core — LIMIT clause](https://docs.influxdata.com/influxdb3/core/reference/sql/limit/)
13. [InfluxDB 3 Core — Java client library: SQL/InfluxQL and Stream queries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/)
14. [Spring Boot — Externalized Configuration and @ConfigurationProperties](https://docs.spring.io/spring-boot/reference/features/external-config.html)

*This documentation focuses on time-range queries and controlling result volume. Primary examples use InfluxDB 2.x Java client 8.0.0 with Spring Boot 3/Java 17. The 7-day and 500-row caps are illustrative application policies, not InfluxDB defaults. This lesson has not yet undergone the STEP 6 NEW technical Content QA pass.*
