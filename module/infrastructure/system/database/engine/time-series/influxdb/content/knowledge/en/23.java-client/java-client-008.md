# Querying SQL or InfluxQL with the InfluxDB 3 Client and Arrow Flight

> **Chapter:** Java Client  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; distinguishing tags, fields, timestamps, and InfluxDB generations; practicing ingestion, retention, and operational optimization.

## 1. Choosing the Right Java Client for InfluxDB 3

InfluxDB 3 has two primary query languages: SQL and InfluxQL. Java applications can use the official `influxdb3-java` client to send queries via Apache Arrow Flight and receive results as a stream or Arrow batches.

For new applications:

- Use `influxdb3-java` to connect, write points, and query InfluxDB 3.
- Use SQL as the default choice for new queries, especially when joins, unions, window functions, or complex SQL expressions are needed.
- Use InfluxQL when maintaining query/time-series syntax from InfluxDB 1.x or an existing InfluxQL codebase.
- Use Arrow Flight directly when fine-grained control over the protocol, metadata, allocators, or vector handling is needed.

Do not confuse the v2 Java client `influxdb-client-java` with the v3 Java client. InfluxDB 3 provides v1/v2-compatible endpoints for certain write flows, but the `/api/v2/query` endpoint and corresponding v2 client tooling cannot query InfluxDB 3 Core data. The v3 client is the choice for querying over Flight. <sup>[1], [2]</sup>

### 1.1. Components in a Java Query

```mermaid
flowchart LR
    A["Java application"] --> B["influxdb3-java"]
    B --> C["Apache Arrow Flight client"]
    C --> D["gRPC / HTTP2 / TLS"]
    D --> E["InfluxDB 3 query service"]
    E --> F["SQL or InfluxQL"]
    F --> G["Arrow FlightInfo / Ticket"]
    G --> H["Arrow record batches"]
    H --> I["Java Stream / VectorSchemaRoot"]
```

The v3 client combines two paths:

- Writing data via the InfluxDB 3 HTTP API, typically using line protocol.
- Querying via Flight/gRPC; returned data uses the Arrow columnar format.

Thus, the same client instance can both write points and query data, though the two operations use two different transport protocols. <sup>[1], [3]</sup>

## 2. How Do SQL, InfluxQL, and Flight SQL Differ?

Four concepts are frequently conflated:

| Concept | Role | Language |
| --- | --- | --- |
| SQL | Relational and analytical query language of InfluxDB 3 | SQL |
| InfluxQL | SQL-like language designed for time-series from InfluxDB 1.x | InfluxQL |
| Arrow Flight RPC | Protocol for transmitting queries and Arrow-formatted results | Can carry SQL or InfluxQL via InfluxDB's IOx-specific protocol |
| Apache Arrow Flight SQL | Flight standard for SQL database servers | SQL; does not carry InfluxQL |

Key decision points:

- Flight RPC using InfluxDB 3's IOx-specific protocol can send SQL or InfluxQL.
- The standard Flight SQL client queries SQL only. Do not send InfluxQL into `FlightSqlClient.execute()`.
- `influxdb3-java` is the recommended wrapper; it exposes query type selection so the client sends queries appropriately. <sup>[3]</sup>

### 2.1. When to Use SQL?

SQL is the primary choice for new applications:

```sql
SELECT
    time,
    host,
    usage_user
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
  AND host = 'app-01'
ORDER BY time DESC
LIMIT 100;
```

SQL fits when you need to:

- Combine data from multiple tables using JOIN.
- Use CTEs, subqueries, UNION, and window functions.
- Aggregate data with GROUP BY, DATE_BIN, and aggregate functions.
- Integrate with libraries or analytics tools already using SQL.

### 2.2. When to Use InfluxQL?

InfluxQL preserves syntax familiar to InfluxDB 1.x users:

```sql
SELECT
    MEAN("usage_user")
FROM "cpu"
WHERE time > now() - 1h
  AND "host" = 'app-01'
GROUP BY time(5m), "host"
fill(none);
```

InfluxQL fits when:

- Migrating applications from InfluxDB 1.x.
- Existing dashboards or queries use `GROUP BY time()`, `fill()`, and InfluxQL selectors/aggregates.
- Retaining portions of legacy query code during a transition period.

InfluxQL in InfluxDB 3 is actively being refined for compatibility with the new storage engine; not every InfluxDB 1.x feature is available yet. For example, `SLIMIT` and `SOFFSET` are currently unsupported in InfluxDB 3 Core. For new queries or complex analytical logic, prefer SQL and verify feature support for your exact product/version. <sup>[4], [5]</sup>

## 3. Java Version and Dependencies

At the time this document was compiled, the latest `influxdb3-java` release published in InfluxData documentation is **1.11.0**. Starting with 1.11.0, the minimum requirement is **Java 17**; the client is compatible up to Java 25 per the project README. <sup>[1], [6]</sup>

Add the Maven dependency:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
```

Gradle:

```groovy
dependencies {
    implementation "com.influxdb:influxdb3-java:1.11.0"
}
```

The client pulls in Apache Arrow Flight, gRPC, and required libraries. When using the wrapper, you do not need to declare individual Arrow artifacts separately unless you intend to call low-level Arrow APIs directly.

### 3.1. JVM Arguments for Apache Arrow

Some Arrow versions require access to certain JDK internals. On Java 17–24, if the runtime reports module access or reflection errors involving `java.nio`, add the JVM argument:

```bash
java --add-opens=java.base/java.nio=ALL-UNNAMED \
     -jar target/application.jar
```

On JDK 25, the client README also instructs adding:

```bash
java --add-opens=java.base/java.nio=ALL-UNNAMED \
     --sun-misc-unsafe-memory-access=allow \
     -jar target/application.jar
```

Only add flags appropriate for your actual JDK/Arrow versions. Do not use these flags to mask classpath errors or dependency conflicts; keep Arrow/gRPC versions compatible with your client version. <sup>[6]</sup>

## 4. Connecting with influxdb3-java

The client's main package is `com.influxdb.v3.client`. `InfluxDBClient` is an `AutoCloseable` interface; use try-with-resources to close connections and underlying resources when the application finishes.

The client can be created from host, token, and database:

```java
import com.influxdb.v3.client.InfluxDBClient;

public final class InfluxConnection {
    public static void main(String[] args) throws Exception {
        String host = System.getenv("INFLUX_URL");
        String database = System.getenv("INFLUX_DATABASE");
        String tokenValue = System.getenv("INFLUX_TOKEN");

        if (host == null || database == null || tokenValue == null) {
            throw new IllegalStateException(
                "INFLUX_URL, INFLUX_DATABASE and INFLUX_TOKEN are required"
            );
        }

        char[] token = tokenValue.toCharArray();

        try (InfluxDBClient client =
                 InfluxDBClient.getInstance(host, token, database)) {
            System.out.println("Connected to " + client.getServerVersion());
            // Query or write data while client is open.
        }
    }
}
```

`INFLUX_URL` is the instance URL, such as `https://localhost:8181` for local environments with TLS or the HTTPS URL of a cluster/Cloud. Do not hard-code tokens in source code, Dockerfiles, or Git repositories. Use a secret manager or runtime environment injection.

The token must have read permission for queries and write permission for writes on the selected database. If only querying, grant least-privilege read access instead of using an admin token. The client also supports `ClientConfig` or connection strings if the application needs custom timeouts, default tags, retries, or headers. <sup>[1], [7]</sup>

### 4.1. Default Database and QueryOptions

When creating a client with a database, that database becomes the default context for query/write operations. You can override the database for a single query using `QueryOptions`:

```java
import com.influxdb.v3.client.query.QueryOptions;

QueryOptions options = new QueryOptions("telemetry_archive");
```

If no query type is passed, `QueryOptions` defaults to SQL. For standard SQL queries, you can call `client.query(sql)` or `client.queryRows(sql)` without constructing options.

## 5. Querying SQL with the Java Client

Example retrieving the 100 most recent CPU points:

```java
import java.util.Map;
import java.util.stream.Stream;

String sql = """
    SELECT time, host, usage_user
    FROM cpu
    WHERE time >= now() - INTERVAL '24 hours'
    ORDER BY time DESC
    LIMIT 100
    """;

try (Stream<Map<String, Object>> rows = client.queryRows(sql)) {
    rows.forEach(row -> {
        Object time = row.get("time");
        Object host = row.get("host");
        Object usage = row.get("usage_user");
        System.out.printf("%s host=%s cpu=%s%n", time, host, usage);
    });
}
```

`queryRows()` returns `Stream<Map<String,Object>>`. Each map uses column names as keys; this is easier to maintain when adding/removing columns than reading `row[0]`, `row[1]` by position.

If using `client.query(sql)`, the result is `Stream<Object[]>`; element positions match the SELECT column order. For example, for `SELECT time, host, usage_user`, `row[0]` is time, `row[1]` is host, and `row[2]` is `usage_user`. Timestamps returned via row arrays are represented as nanoseconds since the Unix epoch. <sup>[8]</sup>

### 5.1. Parameterized Queries

Do not concatenate user-supplied values directly into SQL strings. Use named parameters:

```java
String sql = """
    SELECT time, host, usage_user
    FROM cpu
    WHERE host = $host
      AND time >= $start_time
    ORDER BY time DESC
    """;

Map<String, Object> parameters = Map.of(
    "host", "app-01",
    "start_time", "2026-12-07T00:00:00Z"
);

try (Stream<Map<String, Object>> rows =
         client.queryRows(sql, parameters)) {
    rows.forEach(System.out::println);
}
```

Parameters separate query structure from data values, reducing SQL injection risk and avoiding string-escaping bugs. Parameters substitute values in expressions; do not use parameters for table names, column names, or SQL keywords. If dynamic table selection is needed, use an application-controlled allowlist of table names. <sup>[8], [9]</sup>

### 5.2. Time-Series Aggregation in SQL

Example computing average temperature per device across 5-minute windows:

```sql
SELECT
    DATE_BIN(
        INTERVAL '5 minutes',
        time,
        '1970-01-01T00:00:00Z'
    ) AS window_start,
    device_id,
    AVG(temperature_c) AS mean_temperature_c,
    COUNT(*) AS sample_count
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY
    DATE_BIN(
        INTERVAL '5 minutes',
        time,
        '1970-01-01T00:00:00Z'
    ),
    device_id
ORDER BY window_start, device_id;
```

The database performs grouping and aggregation before transferring results over Flight. This fits when the application only needs windowed statistics rather than pulling millions of raw points into the Java heap.

## 6. Querying InfluxQL with the Java Client

By default the client chooses SQL. When sending InfluxQL, you must pass query options with `QueryType.InfluxQL`. The current API provides the factory `QueryOptions.defaultInfluxQlQueryOptions()`:

```java
import com.influxdb.v3.client.query.QueryOptions;

String influxql = """
    SELECT MEAN("temperature_c")
    FROM "sensor_readings"
    WHERE time > now() - 24h
    GROUP BY time(5m), "device_id"
    fill(none)
    """;

QueryOptions influxQlOptions =
    QueryOptions.defaultInfluxQlQueryOptions();

try (Stream<Map<String, Object>> rows =
         client.queryRows(influxql, influxQlOptions)) {
    rows.forEach(System.out::println);
}
```

You can specify both the database and query type in the same options:

```java
import com.influxdb.v3.client.query.QueryOptions;
import com.influxdb.v3.client.query.QueryType;

QueryOptions influxQlOptions =
    new QueryOptions("telemetry", QueryType.InfluxQL);
```

Do not use `QueryOptions.INFLUX_QL` in new code. That field is marked deprecated and may be removed; use `defaultInfluxQlQueryOptions()` or the constructor with `QueryType.InfluxQL`. SQL remains the default when query options do not specify InfluxQL. <sup>[10], [11]</sup>

### 6.2. Parameterized InfluxQL

The client also accepts named parameters when querying InfluxQL:

```java
String influxql = """
    SELECT MEAN("temperature_c")
    FROM "sensor_readings"
    WHERE "device_id" = $device
      AND time > $start_time
    GROUP BY time(5m)
    """;

Map<String, Object> parameters = Map.of(
    "device", "pump-07",
    "start_time", "2026-12-07T00:00:00Z"
);

QueryOptions options = QueryOptions.defaultInfluxQlQueryOptions();

try (Stream<Map<String, Object>> rows =
         client.queryRows(influxql, parameters, options)) {
    rows.forEach(System.out::println);
}
```

Parameter names in the query must match keys in the map. Parameters only substitute values; do not use them for measurement/table names, tag keys, or GROUP BY syntax. <sup>[9], [12]</sup>

### 6.1. SQL and InfluxQL Syntax Are Not Interchangeable

| Need | SQL | InfluxQL |
| --- | --- | --- |
| Time range | `time >= now() - INTERVAL '1 hour'` | `time > now() - 1h` |
| Average | `AVG(value)` | `MEAN(value)` |
| Group by time | `DATE_BIN(...)` and `GROUP BY` | `GROUP BY time(5m)` |
| Fill empty windows | Depends on expressions/windows and series generation | `fill(none)`, `fill(previous)`, ... |
| Multi-table JOIN | SQL JOIN supported | No equivalent JOIN scope to SQL |

Do not simply rename functions to convert queries between the two languages. Check the semantics of windows, nulls, fill, time boundaries, and returned data types.

## 7. Choosing Result Shape: Row, Map, Point, or Arrow Batch

The Java client offers several result formats to balance convenience and performance:

| API | Return type | When appropriate |
| --- | --- | --- |
| `query()` | `Stream<Object[]>` | Small queries with known column order and index-based access |
| `queryRows()` | `Stream<Map<String,Object>>` | Business apps needing access by column name |
| `queryPoints()` | `Stream<PointValues>` | Representing results as time-series points |
| `queryBatches()` | `Stream<VectorSchemaRoot>` | Processing columnar data in batches, reducing per-row object allocation overhead |

Streams must be closed after use. Use try-with-resources to guarantee Flight streams are released even when row processing throws an exception. <sup>[8]</sup>

### 7.1. queryRows(): Readable by Column Name

```java
try (Stream<Map<String, Object>> rows =
         client.queryRows(
             "SELECT time, host, usage_user FROM cpu LIMIT 20")) {

    rows.forEach(row -> {
        String host = (String) row.get("host");
        Number usage = (Number) row.get("usage_user");
        Object time = row.get("time");

        System.out.printf("host=%s usage=%s time=%s%n",
                          host, usage, time);
    });
}
```

The advantage is that code does not depend on column position. When a query changes SELECT order, key-based lookup stays valid. On the flip side, maps and boxing add overhead compared to direct vector access.

### 7.2. query(): Positional Column Access

```java
String sql = "SELECT time, host, usage_user FROM cpu LIMIT 20";

try (Stream<Object[]> rows = client.query(sql)) {
    rows.forEach(row -> {
        Object time = row[0];
        String host = (String) row[1];
        Number usage = (Number) row[2];
    });
}
```

Index order must match SELECT column order. If a column is prepended to the query while code still reads old indices, data can be misassigned with no compile error. Keep SELECT lists explicit and avoid `SELECT *` in position-dependent code.

### 7.3. Timestamps and Nanosecond Precision

The Javadoc for `query()` and `queryPoints()` states that timestamps are returned as nanoseconds since the Unix epoch. Do not assume these values are milliseconds. With `queryRows()`, check the runtime type of the `time` column value before casting because the API populates the map according to each column's data type:

```java
Object rawTime = row.get("time");
if (rawTime instanceof Number number) {
    long timeNs = number.longValue();
    Instant time = Instant.ofEpochSecond(0L, timeNs);
    System.out.println(time);
} else {
    System.out.println("time value type: " +
                       (rawTime == null ? "null" : rawTime.getClass()));
}
```

Passing a nanosecond value to `Instant.ofEpochMilli(timeNs)` shifts the time wildly. When converting to Java time, preserve nanosecond precision up to the display layer or downstream storage if it specifies a different precision. <sup>[8]</sup>

### 7.4. queryBatches(): Processing Arrow Vectors Directly

`queryBatches()` returns a stream of `VectorSchemaRoot`. Each root represents a columnar batch; each column is a typed vector:

```java
import org.apache.arrow.vector.VectorSchemaRoot;
import java.util.stream.Stream;

String sql = """
    SELECT time, host, usage_user
    FROM cpu
    WHERE time >= now() - INTERVAL '1 hour'
    """;

try (Stream<VectorSchemaRoot> batches = client.queryBatches(sql)) {
    batches.forEach(batch -> {
        int rowCount = batch.getRowCount();

        for (int i = 0; i < rowCount; i++) {
            Object time = batch.getVector("time").getObject(i);
            Object host = batch.getVector("host").getObject(i);
            Object usage = batch.getVector("usage_user").getObject(i);
            // Transform or forward the row without building a Map.
        }
    });
}
```

Arrow vectors hold data in columnar layout, fitting analytics, batch transforms, and forwarding to Arrow-based systems. Avoid holding references to vectors or batches after the stream closes; finish processing each batch within the stream's lifetime. For large workloads, set clear memory allocator limits and query time ranges.

### 7.5. When to Choose Each API?

- Dashboard backend returning small JSON: `queryRows()` is easy to read and serialize.
- Fixed query, few columns, low-latency requirement: `query()` can fit.
- Converting results to time-series points: `queryPoints()`.
- ETL, vectorized computation, or Arrow interchange: `queryBatches()`.

Do not use Arrow batches merely because it sounds fast. For results of a few dozen rows, a map/row stream is simpler and easier to test.

## 8. Arrow Flight and the Query Flow

Arrow Flight uses gRPC to transport data in Arrow columnar format. A Flight SQL query has this general flow:

1. The client opens a gRPC/TLS channel to the server.
2. The client sends credentials and metadata identifying the database.
3. The client sends SQL via a Flight SQL command.
4. The server returns `FlightInfo` containing schema, endpoints, and tickets.
5. The client uses a ticket to fetch a `FlightStream`.
6. Each `stream.next()` call advances to a new Arrow record batch.
7. The application reads vectors in `VectorSchemaRoot` and closes the stream when done.

`FlightInfo` is metadata describing the result; `Ticket` is the identifier for fetching data from an endpoint. The client does not have to receive one giant JSON array before starting processing; data arrives in streams and batches. <sup>[3], [12]</sup>

### 8.1. Why Is Arrow Useful?

| Property | Meaning |
| --- | --- |
| Columnar layout | Values from the same column lie contiguously, favoring columnar analytics |
| Typed vectors | Data types are described in the schema, reducing string conversion |
| Record batches | Data is chunked into batches, supporting streaming processing |
| Zero-copy/low-copy paths | Certain operations reuse Arrow memory instead of copying each value into new objects |
| Schema metadata | Client knows column names, types, and nullability for accurate mapping |

Arrow does not mean every query is automatically zero-copy. Calling `getObject()` per cell still allocates Java objects; to retain columnar benefits, use vector APIs and batch processing at high volume.

## 9. Connecting Directly with Apache Arrow Flight SQL

When you need to manage the Flight client yourself, you can use Apache Arrow Java:

- `FlightClient` opens a gRPC channel to the Flight server.
- `FlightSqlClient` provides the Flight SQL API to execute SQL commands.
- `CredentialCallOption` passes the bearer token.
- `FlightClientMiddleware` adds database metadata to requests.
- `FlightInfo` and `Ticket` specify where to retrieve data.
- `FlightStream` and `VectorSchemaRoot` deliver record batches.

When using only the `influxdb3-java` wrapper, its Maven dependency already pulls in the required Flight libraries. If using `FlightSqlClient` directly, the application must add Apache Arrow Flight SQL and matching Arrow modules; manage them under a single Arrow BOM version. Avoid mixing `flight-core`, `flight-sql`, and `arrow-vector` from different releases.

The example below illustrates the direct SQL flow. `host` is only the hostname without `https://`; `port` must be the Flight/gRPC endpoint exposed by the deployment:

```java
import org.apache.arrow.flight.CallHeaders;
import org.apache.arrow.flight.FlightClient;
import org.apache.arrow.flight.FlightClientMiddleware;
import org.apache.arrow.flight.FlightEndpoint;
import org.apache.arrow.flight.FlightInfo;
import org.apache.arrow.flight.FlightStream;
import org.apache.arrow.flight.Location;
import org.apache.arrow.flight.Ticket;
import org.apache.arrow.flight.auth2.BearerCredentialWriter;
import org.apache.arrow.flight.grpc.CredentialCallOption;
import org.apache.arrow.flight.sql.FlightSqlClient;
import org.apache.arrow.memory.BufferAllocator;
import org.apache.arrow.memory.RootAllocator;
import org.apache.arrow.vector.VectorSchemaRoot;

public final class DirectFlightSqlQuery {
    public static void main(String[] args) throws Exception {
        String host = System.getenv("FLIGHT_HOST");
        int port = Integer.parseInt(
            System.getenv().getOrDefault("FLIGHT_PORT", "443")
        );
        String database = System.getenv("INFLUX_DATABASE");
        String token = System.getenv("INFLUX_TOKEN");

        FlightClientMiddleware.Factory databaseHeader = info ->
            new FlightClientMiddleware() {
                @Override
                public void onBeforeSendingHeaders(CallHeaders headers) {
                    headers.insert("database", database);
                }

                @Override
                public void onHeadersReceived(CallHeaders headers) {
                }

                @Override
                public void onCallCompleted(
                    org.apache.arrow.flight.CallStatus status) {
                }
            };

        Location location = Location.forGrpcTls(host, port);

        try (BufferAllocator allocator =
                 new RootAllocator(256L * 1024 * 1024)) {
            FlightClient flightClient = FlightClient.builder(
                allocator,
                location
            ).intercept(databaseHeader).build();

            FlightSqlClient sqlClient = new FlightSqlClient(flightClient);
            CredentialCallOption auth = new CredentialCallOption(
                new BearerCredentialWriter(token)
            );

            try {
                String sql = """
                    SELECT time, device_id, temperature_c
                    FROM sensor_readings
                    WHERE time >= now() - INTERVAL '1 hour'
                    ORDER BY time
                    """;

                FlightInfo info = sqlClient.execute(sql, auth);

                for (FlightEndpoint endpoint : info.getEndpoints()) {
                    Ticket ticket = endpoint.getTicket();

                    try (FlightStream stream =
                             sqlClient.getStream(ticket, auth)) {
                        while (stream.next()) {
                            VectorSchemaRoot batch = stream.getRoot();
                            System.out.println(
                                "rows in batch: " + batch.getRowCount()
                            );
                            // Read typed vectors from this batch.
                        }
                    }
                }
            } finally {
                sqlClient.close();
            }
        }
    }
}
```

This is a skeleton illustrating the Flight SQL steps. Production applications must validate environment variables, configure trust stores/certificates, handle exceptions by Flight status code, and close streams on all paths. For managed Cloud endpoints, documentation examples use gRPC/TLS port 443; for self-hosted deployments, configure proxies and servers to expose Flight/gRPC on the actual port. <sup>[3], [12]</sup>

### 9.1. Why Is the Database Header Required?

In the low-level Flight SQL example, the database is passed via the `database` request metadata header. The bearer token authenticates the client; the database header selects which database to query. Missing either can lead to authentication, authorization, or database-not-found errors.

The `influxdb3-java` wrapper encapsulates most of these details in `InfluxDBClient.getInstance(host, token, database)`. Only build a Flight client manually when specific middleware, headers, allocators, or protocol control are required.

### 9.2. Flight SQL Is Not the Path for InfluxQL

`FlightSqlClient.execute()` only sends standard Flight SQL. If the application needs InfluxQL:

1. Use `influxdb3-java`.
2. Set `QueryOptions.defaultInfluxQlQueryOptions()` or `new QueryOptions(database, QueryType.InfluxQL)`.
3. Call `client.queryRows(influxql, options)` or the corresponding stream API.

Do not attempt to pass InfluxQL into `FlightSqlClient.execute()`. For InfluxQL, the wrapper uses InfluxDB's query type and the IOx-specific Flight RPC path. <sup>[3], [10], [11]</sup>

## 10. HTTP/2, TLS, and Network Configuration

Flight SQL uses gRPC, and gRPC requires HTTP/2. If the application goes through HAProxy, nginx, ingress, or a load balancer, the proxy must support and forward HTTP/2 end-to-end. A proxy supporting only HTTP/1.1 can cause Flight connections to fail even while the HTTP write API continues working.

Verify each layer:

| Layer | What to verify |
| --- | --- |
| DNS/network | Java host resolves correctly and Flight port is open |
| TLS | Valid certificate chain, hostname matches SAN, trust store has required CA |
| HTTP/2 | Proxy does not downgrade or strip gRPC |
| Authentication | Bearer token is valid and has read permission on the database |
| Database routing | Database header/connection config points to the right database |
| Timeout | Query deadline fits data volume and network latency |

Do not disable TLS verification in production to work around certificate errors. Fix the certificate chain, hostname, or trust store. <sup>[3]</sup>

## 11. Language Limitations and Differences Across Products

InfluxDB 3 supports SQL and InfluxQL across Core, Enterprise, Cloud, and Cloud Serverless. SQL is the primary language for new queries. InfluxDB 2's Flux is not officially supported in InfluxDB 3; do not send Flux scripts via the v3 Java client. <sup>[13]</sup>

### 11.1. InfluxQL in v3 Is Not Identical to Full InfluxDB 1.x

InfluxQL is being re-implemented to run on the InfluxDB 3 storage engine. Some v1 features are not yet supported or are still in development. Before porting an application:

- Check the InfluxQL feature support list for your exact product.
- Do not assume `SLIMIT` or `SOFFSET` work in Core.
- Check SHOW/metaqueries; some cardinality metaqueries no longer fit the v3 model.
- Verify the semantics of `GROUP BY time()`, `fill()`, selectors, and aggregates on real data.
- Run regression tests comparing v1 and v3 results over the same time range.

In the v3 model, v1's database + retention policy pair is merged into a database; measurement corresponds to table. Therefore, when migrating InfluxQL, review database/table names and DBRP mappings in the compatibility layer. <sup>[4], [5], [14]</sup>

### 11.2. InfluxDB 3 Core Query Time Range Limit

Current Core documentation notes a query time range limit of about **72 hours**, applying to both recent and historical data to preserve performance. This is a Core product limit; do not apply this number automatically to Enterprise or Cloud. If an application needs longer reports, consider splitting queries into smaller ranges, pre-aggregating, or selecting a product with a suitable query envelope. <sup>[4]</sup>

### 11.3. Query Path Selection Matrix

| Need | Suitable path |
| --- | --- |
| New Java application, SQL | `influxdb3-java` default SQL |
| Java application needing InfluxQL | `influxdb3-java` + `QueryOptions.defaultInfluxQlQueryOptions()` |
| Need Arrow batches | `client.queryBatches()` or direct Flight client |
| Want standard Flight SQL | `FlightSqlClient` and SQL |
| Need InfluxQL over Arrow Flight | `influxdb3-java` wrapper/IOx Flight RPC, not standard `FlightSqlClient` |
| App currently using v2 Java client | Migrate queries to v3 client; `/api/v2/query` does not query InfluxDB 3 Core |

## 12. Query Optimization and Resource Usage

### 12.1. Reduce Data at the Server

Write queries with explicit predicates and projections:

```sql
SELECT
    time,
    host,
    usage_user
FROM cpu
WHERE time >= now() - INTERVAL '30 minutes'
  AND host IN ('app-01', 'app-02')
ORDER BY time DESC;
```

Practices:

- Select only needed columns instead of `SELECT *`.
- Always include a bounded time range suited to the use case.
- Filter by selective tags such as host, region, or device.
- Use SQL aggregates when the application does not need raw samples.
- Use LIMIT for paging recent data; do not use LIMIT as a substitute for a time filter.
- For long reports, split ranges and merge results carefully.

### 12.2. Choosing Batch Size and Result API

If results are very large:

- Prefer `queryBatches()` to process by vector and batch.
- Do not collect the entire result into a `List` if it can be processed sequentially.
- Convert to Maps/DTOs only at the application boundary requiring an object model.
- Close streams immediately upon completion or downstream cancellation.
- Set allocator limits matching the JVM memory budget when using Flight directly.

### 12.3. Parameterization and Query Plans

Use named parameters for filter values. Do not concatenate user input into SQL/InfluxQL. For dynamic table/column identifiers, use allowlists and quote identifiers according to the query language's syntax.

Do not share one query string across different databases if database names vary; specify the database via client context or `QueryOptions`. This also makes query logs easier to read and reduces wrong-database errors.

### 12.4. Reusing the Client

Create a shared client tied to the application/service lifecycle instead of creating a new one per HTTP request:

- The client retains the necessary HTTP and Flight/gRPC components.
- Reusing reduces TLS handshake, channel creation, and Arrow allocator initialization overhead.
- Close the client on service shutdown.
- If multiple databases are needed, configure explicitly per database or `QueryOptions` rather than mutating shared context asynchronously.

Do not share mutable streams or result objects across threads. A query stream should be consumed and closed within the scope of the task that owns it.

## 13. Error Handling and Diagnostics

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| UNAUTHENTICATED | Missing, wrong, or expired token | Check secret injection and token |
| PERMISSION_DENIED | Token lacks read permission on database | Grant least-privilege read access on target database |
| Database not found | Wrong database header or client context | Print/check database name and `QueryOptions` |
| UNAVAILABLE / connection refused | Wrong host/port, server down, or firewall | Check endpoint and network route |
| HTTP/2 protocol error | Proxy downgrading gRPC or lacking HTTP/2 support | Check ALPN, HTTP/2, and gRPC pass-through |
| TLS handshake failure | Wrong certificate/hostname/trust store | Check CA, SAN, and JVM trust store |
| INVALID_ARGUMENT | Wrong SQL/InfluxQL syntax or query type | Check `QueryOptions` and query statement |
| Unsupported feature | InfluxQL feature unavailable in server version | Check feature-support matrix or migrate query to SQL |
| OutOfMemoryError | Overly broad query holding many Arrow batches/rows | Narrow time range, projection, and allocator |
| Stream hangs or stays open | Unclosed `Stream`/`FlightStream` or downstream stops consuming | Use try-with-resources and monitor timeouts |
| Timestamps off by thousands of times | Confusing nanoseconds with milliseconds | Verify units before converting to `Instant` |

### 13.1. Checking Server Version and Database Context

`client.getServerVersion()` returns the server version if the client can determine it; it may return `null` if unavailable. Log this version in application logs when investigating query differences across dev, staging, and production. <sup>[8]</sup>

### 13.2. Distinguishing Query Errors from Transport Errors

- Parser or feature-support errors: Flight connected successfully, but the server rejected the query.
- Auth errors: the gRPC channel may establish, but the server rejects credentials or database.
- HTTP/2/TLS errors: query parsing was never reached; inspect proxy/network/certificates first.
- Arrow memory errors: the query may have run, but the client lacks memory or failed to close streams/allocators.

Do not retry syntax or permission errors indefinitely. Retries fit only transient errors such as unavailable/timeout after confirming the request is safe to re-execute.

## 14. Java Integration Example: Querying SQL and InfluxQL in the Same Application

The following example uses a single client, reading SQL as maps and InfluxQL in the same map format. Token and database are loaded from the environment:

```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.query.QueryOptions;
import java.util.Map;
import java.util.stream.Stream;

public final class SensorQueryApplication {
    public static void main(String[] args) throws Exception {
        String host = requiredEnv("INFLUX_URL");
        String database = requiredEnv("INFLUX_DATABASE");
        char[] token = requiredEnv("INFLUX_TOKEN").toCharArray();

        try (InfluxDBClient client =
                 InfluxDBClient.getInstance(host, token, database)) {

            String sql = """
                SELECT time, device_id, temperature_c
                FROM sensor_readings
                WHERE time >= now() - INTERVAL '1 hour'
                ORDER BY time DESC
                LIMIT 100
                """;

            try (Stream<Map<String, Object>> rows =
                     client.queryRows(sql)) {
                rows.forEach(System.out::println);
            }

            String influxql = """
                SELECT MEAN("temperature_c")
                FROM "sensor_readings"
                WHERE time > now() - 1h
                GROUP BY time(5m), "device_id"
                fill(none)
                """;

            QueryOptions influxQlOptions =
                QueryOptions.defaultInfluxQlQueryOptions();

            try (Stream<Map<String, Object>> rows =
                     client.queryRows(influxql, influxQlOptions)) {
                rows.forEach(System.out::println);
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing environment variable: " + name
            );
        }
        return value;
    }
}
```

This integration example demonstrates query type selection. SQL queries in production applications must ensure GROUP BY syntax compatibility with DataFusion and the table schema; do not copy an aggregate query from InfluxQL and merely rename the function to SQL.

### 14.1. Test Run

1. Create an InfluxDB 3 database and a token with read permission on that database.
2. Set `INFLUX_URL`, `INFLUX_DATABASE`, and `INFLUX_TOKEN` in the runtime environment.
3. Add dependency `influxdb3-java:1.11.0`.
4. Build with Maven or Gradle.
5. Run with JVM arguments matching your JDK/Arrow if required.
6. Confirm the SQL query runs with the default query type.
7. Confirm the InfluxQL query runs when passing InfluxQL `QueryOptions`.
8. Check run logs and query output before promoting into a service.

## 15. Self-Check Exercises with Answers

**Q1.** Which Java client is recommended for querying InfluxDB 3?  
**Answer:** `influxdb3-java`; this client wraps Arrow Flight and supports SQL/InfluxQL via query type.

**Q2.** What is the minimum Java version required by `influxdb3-java` 1.11.0?  
**Answer:** Java 17.

**Q3.** What is the default query type of `InfluxDBClient.query()`?  
**Answer:** SQL.

**Q4.** How do you select InfluxQL in the Java client?  
**Answer:** Pass `QueryOptions.defaultInfluxQlQueryOptions()` or `new QueryOptions(database, QueryType.InfluxQL)`.

**Q5.** Can InfluxQL be sent to `FlightSqlClient.execute()`?  
**Answer:** No. Standard Flight SQL accepts SQL only; InfluxQL goes through InfluxDB/IOx Flight RPC query type in the v3 wrapper.

**Q6.** Why must query result `Stream`s be closed?  
**Answer:** Streams hold query/Flight resources; proper lifecycle closing frees network and Arrow resources.

**Q7.** How does `queryRows()` differ from `query()` in return data type?  
**Answer:** `queryRows()` returns maps keyed by column name; `query()` returns Object arrays ordered by the SELECT list.

**Q8.** What does `queryBatches()` return?  
**Answer:** A stream of `VectorSchemaRoot`, where each root is an Arrow record batch.

**Q9.** Can timestamps from query rows be nanosecond epoch?  
**Answer:** Yes. Distinguish nanoseconds from milliseconds before converting to Java `Instant`.

**Q10.** What network requirements apply to Flight SQL through a proxy?  
**Answer:** The proxy must support HTTP/2 and forward gRPC; TLS certificates and hostnames must be valid.

**Q11.** Why might legacy InfluxQL queries fail when migrated to InfluxDB 3?  
**Answer:** Some v1 InfluxQL features are unsupported or being re-implemented on the v3 storage engine.

**Q12.** What query time range limit does InfluxDB 3 Core have per current documentation?  
**Answer:** About 72 hours for both recent and historical data; this limit is specific to Core.

## 16. Java Client and Arrow Flight Deployment Checklist

- [ ] Selected the right artifact `com.influxdb:influxdb3-java`; not mistakenly using the v2 client to query v3.
- [ ] Using Java 17+ for client v1.11.0.
- [ ] Keeping Arrow/gRPC dependencies compatible; not overriding transitive versions arbitrarily.
- [ ] Retrieving host, database, and token from config/secret manager.
- [ ] Granting least-privilege read access for queries; avoiding admin tokens when unnecessary.
- [ ] Using SQL by default for new queries; choosing InfluxQL only when compatibility requires it.
- [ ] Using `QueryOptions.defaultInfluxQlQueryOptions()` instead of deprecated constants.
- [ ] Distinguishing InfluxDB Flight RPC from standard Flight SQL; `FlightSqlClient` accepts SQL only.
- [ ] Setting explicit time predicates and column projections; avoiding unbounded queries or `SELECT *`.
- [ ] Using named parameters for data values; allowlisting dynamic identifiers.
- [ ] Choosing `queryRows`/`query`/`queryPoints`/`queryBatches` according to result-processing needs.
- [ ] Closing `Stream`, `FlightStream`, client, and allocator properly in lifecycle.
- [ ] Converting nanosecond timestamps properly when creating `Instant`.
- [ ] Verifying HTTP/2, gRPC, TLS, and database metadata when using Flight directly.
- [ ] Checking InfluxQL feature support and query limits for the exact product/version.
- [ ] Logging server version, query type, database, execution time, and error codes; never logging tokens.
- [ ] Testing SQL/InfluxQL on representative data before application cutover.

### Official References

1. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): dependencies, Java client, write/query, and client version.
2. [InfluxDB 3 Core — InfluxDB v2 Java client limitations](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v2/java/): `/api/v2/query` limitations and why to use the v3 client.
3. [InfluxDB 3 Core — Apache Arrow Flight RPC clients](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/): Flight RPC, Flight SQL, SQL/InfluxQL, and HTTP/2 requirements.
4. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL, language choice, and Core query time range limit.
5. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/): unsupported InfluxQL features.
6. [influxdb3-java release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/): Java 17 minimum milestone from client 1.11.0 and API changes.
7. [InfluxDB 3 Java client API — InfluxDBClient](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html): `getInstance`, `query`, `queryRows`, `queryPoints`, `queryBatches`, and `close`.
8. [InfluxDB 3 Java client API — Query methods](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html): stream lifecycle, query parameters, and nanosecond timestamps.
9. [InfluxDB 3 Java client API — QueryOptions](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/query/QueryOptions.html): query type, database, headers, and SQL/InfluxQL factories.
10. [InfluxDB 3 Java client API — QueryType](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/query/QueryType.html): SQL and InfluxQL enum.
11. [InfluxDB 3 Core — Java Flight SQL package](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/java-flightsql/): `FlightClient`, `FlightSqlClient`, bearer auth, `FlightInfo`, `Ticket`, and Arrow streams.
12. [InfluxDB 3 Core — Parameterized SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/): named parameters and passing values.
13. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): SQL/InfluxQL scope and InfluxDB 3 products.
14. [InfluxDB 3 Core — Basic InfluxQL query](https://docs.influxdata.com/influxdb3/core/query-data/influxql/basic-query/): mapping v1 data model to v3 and InfluxQL syntax.

**Remember:** `influxdb3-java` is the choice for new Java applications. SQL is the default; InfluxQL requires `QueryOptions` explicitly specifying the query type. Arrow Flight transports results as record batches; standard Flight SQL accepts SQL only, while InfluxQL uses IOx-specific Flight RPC through the v3 wrapper. Keep time ranges bounded, use parameterized queries, close streams, and verify features/versions before migrating v1 queries to v3.
