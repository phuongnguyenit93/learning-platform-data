# Choosing a Java Library Compatible with InfluxDB 1.x, 2.x, or 3

> **Chapter:** Java Client. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson helps you choose the right Java client for your InfluxDB version and the API/query language in use. The focus is on three libraries with similar names but different purposes: ¤influxdb-java¤ for the v1 API and compatibility API; ¤influxdb-client-java¤ for InfluxDB 2.x, Flux, and the management API; ¤influxdb3-java¤ for InfluxDB 3, writing line protocol over HTTP and querying SQL/InfluxQL over Arrow Flight.

**Reference baseline:** official documentation and READMEs were verified on 07-12-2026. Dependency examples use the versions referenced by the documentation/repositories at the time of writing: v1 client 2.25, v2 client 8.0.0, v3 client 1.11.0. Pin a tested version in Maven/Gradle and check release notes before upgrading; do not use dynamic versions in production.

## 1. Objectives and Scope

A Java application may write CPU metrics, read sensor data, generate reports, or send events to InfluxDB. The library to choose depends on:

- Whether the running InfluxDB server is 1.x, 2.x, or 3.x.
- Whether the application needs InfluxQL, Flux, or SQL.
- Whether the application only writes, only reads, or needs both.
- Whether it needs to manage buckets, tokens, tasks, or InfluxDB 2.x resources.
- Whether the Java runtime is 8, 11, 17, or 25.
- Whether connections go over HTTP/HTTPS, a proxy, or gRPC/HTTP/2.

After this lesson, learners can:

1. Identify the correct Maven/Gradle artifact for each InfluxDB generation.
2. Distinguish the packages and APIs of the three Java clients.
3. Understand the InfluxDB 1.8 compatibility API and the limitations when using the v2 client.
4. Choose the appropriate query language for the server and client.
5. Create connections, write points, batch write, query, and close clients properly.
6. Manage tokens, read/write permissions, TLS, and secure connection configuration.
7. Avoid common errors when changing server versions, Java runtimes, or packaging executable JARs.

## 2. Quick Compatibility Matrix

| InfluxDB server | Recommended Java client | Primary API/query | Reference Java runtime |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | org.influxdb:influxdb-java | HTTP API v1, InfluxQL, line protocol | Java 8+ |
| InfluxDB 1.7+ if Flux is needed | Module com.influxdb:influxdb-client-flux | Flux via /api/v2/query endpoint if Flux is enabled | Per v2 client version; 8.x requires Java 17+ |
| InfluxDB 1.8+ compatibility API | V1 client for InfluxQL; v2 client/Flux module if v2 API is enabled | /api/v2/write, /api/v2/query | Depends on the chosen client |
| InfluxDB OSS/Cloud 2.x | com.influxdb:influxdb-client-java | API v2, Flux, InfluxQL compatibility, management API | 8.x requires Java 17+; 6.x branch is for older JDKs |
| InfluxDB 3 Core/Enterprise | com.influxdb:influxdb3-java | HTTP write API + Flight/gRPC query using SQL or InfluxQL | Java 17–25 per current README |

Three points to remember:

- The artifact names influxdb-java and influxdb-client-java look very similar, but they are not fully interchangeable.
- InfluxDB 3 can accept writes from v1/v2 compatibility APIs, but the v2 client cannot use /api/v2/query to query InfluxDB 3 data.
- If the application runs on JDK 8/11, you cannot upgrade by default to the latest branch of the v2 or v3 client; check the Java baseline before choosing dependencies.

## 3. Identifying the Three Java Libraries

### 3.1. V1 client: org.influxdb:influxdb-java

This is the traditional Java client for InfluxDB 1.x. The official repository states that this library works with InfluxDB 1.x and the InfluxDB 2.x compatibility API. The Java baseline in the README is Java 8+.

Key capabilities:

- Connect to the HTTP API v1 with a URL and appropriate credentials.
- Write using the Point builder, annotated POJOs, or line protocol.
- Write synchronously or asynchronously.
- Batch write with buffer, flush interval, and jitter.
- Query InfluxQL and use QueryBuilder/bind parameters.
- Works with InfluxDB 2.x when the application intentionally uses the appropriate compatibility API.

When to choose:

- The server is InfluxDB 1.x and the application uses InfluxQL.
- Legacy applications need v1 API compatibility.
- You want to stay on Java 8 and do not need the full management features of InfluxDB 2.x.

Do not choose this library for new projects that need full Flux, bucket/task/authorization management of InfluxDB 2.x. InfluxData's repository directs InfluxDB 2.x users who need full features to the v2 client.

Maven:

~~~xml
<dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
    <version>2.25</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation "org.influxdb:influxdb-java:2.25"
}
~~~

### 3.2. V2 client: com.influxdb:influxdb-client-java

This is the primary Java client for InfluxDB 2.x and Flux. The repository provides Java, Reactive, Kotlin, Scala, and OSGi modules. The reference Java module supports:

- Writing line protocol, Point, or POJO.
- Synchronous writing via WriteApiBlocking.
- Asynchronous/batch writing via WriteApi.
- Querying Flux using QueryApi.
- Querying InfluxQL when the server has the corresponding compatibility enabled.
- Managing buckets, tasks, authorizations, and other management APIs.
- Health checks and InfluxDB 2.x utilities.

The current v2 client 8.x requires Java 17+. The README notes the 6.x branch if an application must run on an older JDK. When choosing the 6.x branch, verify the API and dependencies for that exact minor version instead of copying 8.x examples.

Maven:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation "com.influxdb:influxdb-client-java:8.0.0"
}
~~~

The API package differs from the v1 client: for example, com.influxdb.client.InfluxDBClient, InfluxDBClientFactory, WriteApiBlocking, QueryApi, Point. You cannot just swap the group/artifact in the build file and keep `import org.influxdb.*`.

### 3.3. V3 client: com.influxdb:influxdb3-java

This is the dedicated library for InfluxDB 3 Core and Enterprise. The client combines two communication paths:

- **Write:** builds point/line protocol and sends it over the HTTP write API; supports batch writes.
- **Query:** uses Apache Arrow Flight over gRPC to execute SQL or InfluxQL and receive data as a stream.

Maven:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation "com.influxdb:influxdb3-java:1.11.0"
}
~~~

The v3 client uses the package com.influxdb.v3.client, which differs from v2's com.influxdb.client package. The main class is InfluxDBClient, initialized with InfluxDBClient.getInstance(host, token, database).

The current README requires Java 17 and states compatibility up to Java 25. Apache Arrow requires opening access to certain JDK internals:

~~~text
--add-opens=java.base/java.nio=ALL-UNNAMED
~~~

For JDK 25 and above, the README also requires:

~~~text
--sun-misc-unsafe-memory-access=allow
~~~

These are client/Arrow runtime requirements by version, not InfluxDB server options. When packaging into an executable JAR with Maven Shade, you must merge META-INF/services files; if they are overwritten, the gRPC NameResolver/transport may not be discovered even though the application runs in the IDE.

### 3.4. Do Not Confuse with the Apache Arrow Flight SQL Client

Applications that only need to query SQL can use the Java Flight SQL client directly. Flight SQL uses gRPC/HTTP/2 and Arrow vectors to receive data. However:

- Flight SQL only queries SQL; it does not replace an InfluxDB client for writing line protocol.
- Flight SQL does not provide InfluxQL.
- When going through HAProxy, nginx, or a load balancer, HTTP/2/gRPC must be allowed.
- InfluxData recommends using influxdb3-java for InfluxDB 3 Java applications because the library wraps the Flight client and provides convenient write/query APIs.

Choose Flight SQL directly when the application needs a general Flight SQL driver or already has Arrow Flight infrastructure; choose influxdb3-java for typical InfluxDB 3 integration.

## 4. Choosing by Server and Query Language

### 4.1. InfluxDB 1.x

InfluxDB 1.x uses databases, retention policies, and measurements. Common choices:

- InfluxQL + influxdb-java for traditional 1.x applications.
- Flux on InfluxDB 1.7+ if the server has Flux enabled and the application adds the influxdb-client-flux module.
- With InfluxDB 1.8+, you can use the forward compatibility endpoints /api/v2/write and /api/v2/query; the query endpoint requires the corresponding Flux configuration.

Separate dependency for the Flux client:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-flux</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

This is a Flux query module compatible with InfluxDB 1.7+, not proof that all v2 management APIs work on InfluxDB 1.x.

### 4.2. InfluxDB 2.x

InfluxDB 2.x uses organizations, buckets, and tokens. Choose:

- influxdb-client-java when using Flux and API v2.
- The v1 client when intentionally using InfluxQL and the compatibility API to support a migration path.

The v2 client can write with WriteApi or WriteApiBlocking; query Flux with QueryApi; and manage buckets/tasks/authorizations via management APIs. For large datasets, choose an appropriate streaming/CSV reading approach to avoid holding the entire result in the heap.

### 4.3. InfluxDB 3.x

InfluxDB 3 uses databases, SQL, or InfluxQL. Choose influxdb3-java to:

- Write point/line protocol over HTTP.
- Query SQL/InfluxQL over Flight/gRPC.
- Use tokens scoped to database permissions.
- Receive results as an Arrow-backed stream.

Do not use influxdb-client-java v2 to query InfluxDB 3. Server 3 has compatibility endpoints for v1/v2 writes, but /api/v2/query and tools relying on that endpoint cannot query InfluxDB 3 data. If an application only writes using the v2 write endpoint, it can still send data; the query part must move to the v3 client or a Flight client.

### 4.4. Decision Table

| Question | Choice |
| --- | --- |
| InfluxDB 1.x server, using InfluxQL, JDK 8? | influxdb-java |
| InfluxDB 1.8 server, need Flux via API v2? | influxdb-client-flux and enable the Flux endpoint |
| InfluxDB 2.x server, using Flux, tokens, buckets/tasks? | influxdb-client-java |
| InfluxDB 2.x server, but want to keep using InfluxQL? | V1 client via compatibility API; check endpoints/version |
| InfluxDB 3 server, need to write and query SQL/InfluxQL? | influxdb3-java |
| InfluxDB 3 server, only querying SQL via Flight? | Java Flight SQL client; requires HTTP/2 |
| Application running Java 8/11? | V1 client or older compatible v2 client branch; do not use current v2 8.x/v3 |

## 5. InfluxDB 1.x Connection Example

### 5.1. Writing and Querying InfluxQL

The following example uses the v1 client, creates a CPU point, and reads the average over the last hour:

~~~java
import java.util.concurrent.TimeUnit;

import org.influxdb.BatchOptions;
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;
import org.influxdb.dto.Point;
import org.influxdb.dto.Query;
import org.influxdb.dto.QueryResult;

public class InfluxV1Example {
    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        String username = System.getenv("INFLUX_USERNAME");
        String password = System.getenv("INFLUX_PASSWORD");
        String database = System.getenv("INFLUX_DATABASE");

        InfluxDB client = InfluxDBFactory.connect(url, username, password);
        try {
            client.setDatabase(database);

            Point point = Point.measurement("cpu")
                .time(System.currentTimeMillis(), TimeUnit.MILLISECONDS)
                .tag("host", "api-01")
                .tag("region", "hn")
                .addField("usage_user", 12.4d)
                .addField("usage_system", 4.1d)
                .build();

            client.write(point);

            Query query = new Query(
                "SELECT mean(\"usage_user\") " +
                "FROM \"cpu\" WHERE time > now() - 1h"
            );
            QueryResult result = client.query(query);
            System.out.println(result);
        } finally {
            client.close();
        }
    }
}
~~~

InfluxDBFactory.connect() creates a reusable client for operations. Do not create a new client for each point; reusing it reduces connections and HTTP setup overhead.

### 5.2. Batch Write

The v1 client supports batch mode with a buffer and flush interval:

~~~java
client.enableBatch(BatchOptions.DEFAULTS);
~~~

When batching is enabled:

- Points are grouped before sending, reducing the number of HTTP requests.
- Action count, buffer size, flush interval, and jitter can be configured for the workload.
- Close the client when the application stops to flush remaining points in the buffer.
- Do not treat a write() call in batch mode as confirmation that the server has persisted the point; monitor async errors and shutdown flush.

In production examples, explicitly configure BatchOptions based on ingest rate and memory budget rather than using unmeasured defaults.

### 5.3. Authentication and Compatibility

With InfluxDB 1.x, authentication can be enabled/disabled by server configuration; when enabled, the client passes username/password or credentials supported by the server. If using a reverse proxy, verify TLS and how the proxy forwards headers.

When using the v1 client with the InfluxDB 2.x compatibility API, verify the database/retention policy mapping and the v2 server's token/authorization. The compatibility API does not automatically turn every v1 API into a v2 management API.

## 6. InfluxDB 2.x Connection Example

### 6.1. Writing with WriteApiBlocking and Querying Flux

The v2 client takes a URL, token, organization, and bucket:

~~~java
import java.time.Instant;
import java.util.List;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;

public class InfluxV2Example {
    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
        String org = System.getenv("INFLUX_ORG");
        String bucket = System.getenv("INFLUX_BUCKET");

        try (InfluxDBClient client =
                 InfluxDBClientFactory.create(url, token, org, bucket)) {

            WriteApiBlocking writeApi = client.getWriteApiBlocking();
            Point point = Point.measurement("temperature")
                .addTag("room", "server-room-1")
                .addField("celsius", 24.7d)
                .time(Instant.now().toEpochMilli(), WritePrecision.MS);

            writeApi.writePoint(point);

            String flux =
                "from(bucket: \"" + bucket + "\") " +
                "|> range(start: -1h) " +
                "|> filter(fn: (r) => " +
                "r._measurement == \"temperature\" and " +
                "r._field == \"celsius\")";

            QueryApi queryApi = client.getQueryApi();
            List<FluxTable> tables = queryApi.query(flux);
            for (FluxTable table : tables) {
                for (FluxRecord record : table.getRecords()) {
                    System.out.println(
                        record.getTime() + " " +
                        record.getValueByKey("_value")
                    );
                }
            }
        }
    }
}
~~~

WriteApiBlocking is suitable when the application needs the write result on the current thread and wants straightforward control flow. For high ingest throughput, use the asynchronous batching WriteApi; register callbacks to receive write success/error events and close the API/client on shutdown to flush pending data.

### 6.2. Tokens and Permissions

A v2 token is bound to an organization and permissions on buckets. A writing application only needs write permission; a querying application only needs read permission. Management APIs require separate permissions. Avoid using an operator token for service runtime when a bucket-scoped token is sufficient.

### 6.3. InfluxQL Compatibility on InfluxDB 2.x

If an application has not migrated to Flux and still uses InfluxQL:

- Enable and configure the InfluxDB 2.x compatibility API according to server documentation.
- Use the v1 client for InfluxQL via the compatibility endpoint.
- Clearly define the database/retention policy mapping to the bucket.
- Verify token authentication and org/bucket mapping before deployment.

Do not assume the v2 client's Flux QueryApi will automatically translate InfluxQL into Flux.

## 7. InfluxDB 3.x Connection Example

### 7.1. Writing Points and Querying SQL

The v3 client uses host, database, and a database token:

~~~java
import java.time.Instant;
import java.util.stream.Stream;

import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.Point;

public class InfluxV3Example {
    public static void main(String[] args) {
        String host = System.getenv("INFLUX_URL");
        char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
        String database = System.getenv("INFLUX_DATABASE");

        try (InfluxDBClient client =
                 InfluxDBClient.getInstance(host, token, database)) {

            Point point = Point.measurement("temperature")
                .setTag("room", "server-room-1")
                .setField("celsius", 24.7d)
                .setTimestamp(Instant.now());

            client.writePoint(point);

            String sql =
                "SELECT time, room, celsius " +
                "FROM temperature " +
                "WHERE time >= now() - INTERVAL '1 hour' " +
                "ORDER BY time DESC LIMIT 100";

            try (Stream<Object[]> rows = client.query(sql)) {
                rows.forEach(row -> System.out.println(
                    "time=" + row[0] +
                    ", room=" + row[1] +
                    ", celsius=" + row[2]
                ));
            }
        }
    }
}
~~~

The v3 client query returns `Stream<Object[]>`; the stream must be closed after reading to release Flight/Arrow resources. Use try-with-resources for both the client and the stream.

### 7.2. SQL and InfluxQL

The v3 client supports querying with SQL or InfluxQL. SQL is the right choice when the application needs SQL-syntax joins/aggregates and integration with the Arrow/Flight ecosystem. InfluxQL is useful when migrating legacy applications and wanting to keep queries close to InfluxDB 1.x.

Do not use Flux as the primary query language for InfluxDB 3. The v2 `/api/v2/query` endpoint and the Flux client are not the path for querying InfluxDB 3 data.

### 7.3. HTTP Write and Flight Query Are Two Connection Paths

The v3 client creates a write client using the HTTP API and a query client using Arrow Flight/gRPC. This affects network configuration:

- HTTP(S) write requires the endpoint and database write permission.
- Flight query requires the gRPC endpoint, TLS, and HTTP/2.
- If a proxy/load balancer sits in front of the server, HTTP/2 end-to-end must be enabled for Flight.
- Firewalls must allow the deployment's Flight/query port, not just the HTTP port.

In self-hosted InfluxDB 3 Core/Enterprise, the default HTTP port is typically 8181; cloud endpoints have a host/port provided by the service. Use the exact environment endpoint, and do not hard-code localhost in production.

### 7.4. v2-Compatible Write API

The v3 Java client has an option to send writes through either the v2 API endpoint or the v3 API endpoint. For some InfluxDB 3 clustered/cloud services, writes default to the v2 endpoint. On Core/Enterprise, you can select the v3 endpoint using `WriteOptions.useV2Api(false)`.

`noSync` can only be used with the v3 write endpoint; if `noSync` is enabled while still using the v2 endpoint, the client returns a validation error. The partial write acceptance option also applies only to the v3 endpoint; when the server accepts part of a batch, read details of the rejected lines via `InfluxDBPartialWriteException`.

Do not switch endpoints just to experiment in production. Choose the API based on the server type, required write options, and deployment documentation.

## 8. Organizing Dependencies and the Java Runtime

### 8.1. Choose the JDK Before Choosing the Client Version

| Java runtime | Selection guidance |
| --- | --- |
| JDK 8 | V1 client; or v2 client 6.x branch if needed features are compatible |
| JDK 11 | V1 client; or v2 client 6.x branch |
| JDK 17 | V1, v2 8.x, and current v3 are all options; inspect the dependency tree |
| JDK 21 | V2 8.x and current v3; test Arrow/gRPC with the runtime |
| JDK 25 | Current v3 client supports up to JDK 25; add the JVM options required by the README |

The v1 client declares Java 8+. The v2 client repository states 8.x requires Java 17+, and the 6.x branch is for older JDKs. The current v3 client README requires Java 17 and is compatible up to Java 25.

### 8.2. Do Not Declare Multiple Clients Just to Support Every Version

A service should have one adapter for the deployed server version. If a product genuinely needs to connect to multiple generations, create separate adapter modules:

- influx-v1-adapter: depends on org.influxdb:influxdb-java.
- influx-v2-adapter: depends on com.influxdb:influxdb-client-java.
- influx-v3-adapter: depends on com.influxdb:influxdb3-java.

Define a common business interface such as `writeCpuSample()` or `queryTemperatureRange()`, then implement each adapter separately. Do not let the domain model depend directly on `Point`, `WriteApiBlocking`, `FluxTable`, or `Stream<Object[]>`.

### 8.3. Version Management and Dependency Conflicts

- Pin versions explicitly in pom.xml, a Gradle version catalog, or dependency management.
- Use Maven Enforcer/Gradle dependency insight to detect multiple versions of OkHttp, gRPC, Arrow, or Jackson.
- Check release notes before upgrading the client; a change in JDK baseline is a breaking change.
- Do not use LATEST, RELEASE, latest.release, or version ranges in production because builds can change without modifying source code.
- Run integration tests against the exact InfluxDB server version, not just Point builder unit tests.

## 9. Common Data-Writing Rules

### 9.1. Use Tags, Fields, and Timestamps Correctly

- Tags are for classification/filtering dimensions with a relatively stable set of values, such as host, region, device_type.
- Fields are for measured values, such as temperature, usage_user, voltage.
- Timestamps should come from the measurement/event time; if no timestamp is present, decide explicitly whether to use ingest time.

Do not put continuously changing UUIDs/request IDs into tags if you do not need to query by that dimension; high cardinality increases storage and index costs.

### 9.2. Precision Must Match the Timestamp

The v1 client uses `TimeUnit` when calling `Point.time()`. The v2 client uses `WritePrecision`. The v3 client accepts `Instant` or timestamps per its API. Choose the right precision:

| Precision | Example | Usage |
| --- | --- | --- |
| Seconds | TimeUnit.SECONDS, WritePrecision.S | Device emits one sample per second or slower |
| Milliseconds | TimeUnit.MILLISECONDS, WritePrecision.MS | Timestamp from Java Instant.toEpochMilli() |
| Microseconds | WritePrecision.US | Source with microsecond resolution |
| Nanoseconds | WritePrecision.NS | Source with nanosecond timestamps |

A common mistake is passing epoch milliseconds while declaring nanoseconds; the timestamp will jump off by a factor of a million. When using `Instant`, prefer APIs that accept `Instant` directly or convert with an explicit precision.

### 9.3. Consistent Field Types

Within the same measurement/field, avoid writing an integer at one time and a string or boolean at another if the server does not support changing types that way. Normalize units and data types before calling the client. If meanings differ, use different field/measurement names.

### 9.4. Point Identity and Retries

A point is identified by its measurement, tag set, and timestamp. Writing the same identity again typically updates fields at that point according to InfluxDB merge rules, so:

- The timestamp must accurately reflect event time.
- Retries should preserve the original event timestamp.
- If a batch may be resent, design writes to be idempotent.
- Do not generate a new timestamp on each retry if it is the same event.

### 9.5. Use Builders Instead of Concatenating Line Protocol Manually

Client Point builders handle tag/field escaping according to the library. If you construct line protocol manually, you must properly escape commas, spaces, equals signs, quotes, and data types. Input data with special characters can break the entire batch if not escaped properly.

## 10. Batch Writes, Retries, and Client Lifecycle Management

### 10.1. When to Use Synchronous Write?

Synchronous/blocking write is suitable when:

- Traffic volume is low or moderate.
- Errors must be handled immediately at the call site.
- The application needs confirmation that the request completed before the next step.
- Simple examples and control flow are desired.

Do not create a new client per point; keep a shared client aligned with the application lifecycle.

### 10.2. When to Use Asynchronous/Batch Write?

Batching fits telemetry agents or services receiving many events:

- Group multiple points into one request to reduce HTTP overhead.
- Set batch size and flush interval according to throughput.
- Use jitter so multiple agents do not flush at the same instant.
- Register callbacks/error handlers to know which batches failed.
- Cap the buffer to avoid heap growth if the server disconnects.

The v1 client has `enableBatch()` and `BatchOptions`. The v2 client has asynchronous `WriteApi` and `WriteApiBlocking`. The v3 client has batch write APIs/line protocol records; choose the API according to sync requirements, partial acceptance, and endpoint type.

### 10.3. Retries Do Not Mean Exactly-Once

Retries help recover from transient network failures, but they do not guarantee each point is written only once. The client might miss the response even though the server processed the request. When retrying:

- Keep timestamps and tag sets stable.
- Distinguish transient errors (timeout, 429, 5xx) from data errors (type conflict, invalid line, unauthorized).
- Use bounded backoff with jitter.
- Do not retry indefinitely on invalid tokens or malformed line protocol.
- For v3 partial writes, inspect the list of failed lines before resending the failed subset.

### 10.4. Closing the Client and Flushing

- V1: close `InfluxDB` when the application stops; if batching is enabled, allow the client to finish flushing before the process exits.
- V2: close `WriteApi` and `InfluxDBClient`; do not ignore error callbacks from the asynchronous writer.
- V3: close `InfluxDBClient` and query streams; Flight/Arrow streams must be closed even when row processing throws an exception.

Use framework lifecycle hooks (Spring `@PreDestroy`, Quarkus shutdown event, Micronaut `@PreDestroy`) to close clients. Avoid creating a new client per HTTP request in the application.

## 11. Connection Security and Authentication

### 11.1. Do Not Embed Credentials in Source Code

Retrieve URLs, tokens, and usernames/passwords from a secret manager, environment variables, or protected configuration. Do not commit `.env`, properties files with real tokens, or log the `Authorization` header.

### 11.2. Least Privilege

| Server | Credential | Required permissions |
| --- | --- | --- |
| InfluxDB 1.x | Username/password or server-configured auth | Write/query permissions on the corresponding database |
| InfluxDB 2.x | API token | Write or Read on the bucket; management APIs need separate permissions |
| InfluxDB 3.x | Database token | Read/Write on the database to access |

Separate write tokens and read tokens when services have distinct roles. Revoke tokens when a service is retired or a secret is exposed.

### 11.3. TLS, Proxies, and Networking

- Use HTTPS in production; install a valid CA/certificate chain.
- Do not disable hostname verification to bypass certificate errors.
- For v3 Flight/gRPC, proxies/load balancers must support HTTP/2.
- Distinguish the HTTP write port from the Flight query endpoint.
- Check timeouts, DNS, keep-alive, and connection pooling against real network latency.

## 12. Common Errors and Troubleshooting

| Error/symptom | Common cause | How to check |
| --- | --- | --- |
| NoSuchMethodError or ClassNotFoundException | Mixed client/dependency versions or wrong v1/v2/v3 package imports | Inspect dependency tree, check imports and JDK |
| Server returns 401/403 | Wrong token, expired token, or insufficient permissions | Verify credentials and database/bucket permissions |
| InfluxDB 1.x returns Flux query error | Flux not enabled or server version does not support the endpoint | Check flux-enabled and version; if using InfluxQL, switch to v1 client |
| InfluxDB 2.x rejects query | Wrong org/bucket, token, or endpoint | Check URL, org, bucket, and token scope |
| V2 client querying InfluxDB 3 returns 404/unsupported | Calling /api/v2/query which is unsupported on InfluxDB 3 | Switch to influxdb3-java and SQL/InfluxQL over Flight |
| Timestamp is in a distant year | Milliseconds declared as nanoseconds or vice versa | Check epoch unit and WritePrecision/TimeUnit |
| Field type conflict | Same field has inconsistent data types | Standardize types or rename the field |
| Missing data when using batching | Buffer not flushed, agent shut down early, or async errors unhandled | Check shutdown hooks, callbacks, and buffer |
| RESOURCE_EXHAUSTED or Arrow error | Query too large, memory limit, or Flight stream unclosed | Limit time range, read via streaming, close stream |
| Flight SQL fails to connect through proxy | Proxy does not support HTTP/2/gRPC | Check end-to-end HTTP/2 configuration |
| Executable JAR cannot find gRPC transport | Shade plugin overwrote META-INF/services | Use ServicesResourceTransformer |
| Build fails on JDK 8/11 | Using v2 8.x or v3 client requiring JDK 17+ | Choose compatible client/version or upgrade JDK |
| V3 write returns partial error | Some lines in batch are invalid | Read InfluxDBPartialWriteException and handle each failed line |

## 13. Migration Paths Between Generations

### 13.1. From InfluxDB 1.x to 2.x

If currently using the v1 client and InfluxQL:

1. Check the InfluxDB 2.x compatibility API for the existing database/retention policy.
2. You can continue using the v1 client during the transition period.
3. If migrating to Flux, adopt the v2 client and migrate queries per use case.
4. Switch authentication from username/password to tokens and bucket-scoped permissions.
5. Test schemas, retention, query semantics, and timezones before cutover.

Do not change both the library and the query language at the same time if you want to isolate issues more easily.

### 13.2. From InfluxDB 2.x to 3.x

1. Switch the dependency from `influxdb-client-java` to `influxdb3-java`.
2. Migrate organization/bucket settings to database/token according to the InfluxDB 3 deployment model.
3. Rewrite Flux queries to SQL or InfluxQL.
4. Replace `WriteApi`/`QueryApi` with the v3 client's `writePoint`/`query`.
5. Verify gRPC/HTTP2 and Arrow runtime options.
6. Compare query results, field names, timestamps, and retention after migration.

Do not simply change the URL expecting the v2 client to work as before: InfluxDB 3 has a different query API.

## 14. Lab: Choosing and Running a Client by Server

### Step 1. Identify Server and Java Runtime

Record:

- InfluxDB server version.
- Enabled API/query language.
- Java runtime (`java -version`).
- URL/port and credential type.
- Whether the application needs write, query, or management APIs.

### Step 2. Choose the Dependency

- InfluxDB 1.x + InfluxQL: add `org.influxdb:influxdb-java`.
- InfluxDB 2.x + Flux: add `com.influxdb:influxdb-client-java`.
- InfluxDB 3 + SQL/InfluxQL: add `com.influxdb:influxdb3-java`.

Check the dependency's Java baseline before building.

### Step 3. Write a Test Point

Use measurement `temperature`, tag `room=lab-01`, field `celsius=24.5`, and the current timestamp. Write using the corresponding client. Do not use production credentials in the lab.

### Step 4. Query the Written Point

- InfluxDB 1.x: use InfluxQL `SELECT * FROM temperature WHERE time > now() - 10m`.
- InfluxDB 2.x: use Flux `from(bucket: "...") |> range(start: -10m)`.
- InfluxDB 3.x: use SQL `SELECT * FROM temperature WHERE time >= now() - INTERVAL '10 minutes'`.

Verify that timestamp, tags, fields, and data types match the written point.

### Step 5. Verify Lifecycle

Close the client and stream. With a batch writer, wait for flush and check callbacks. Re-run the lab to confirm the application does not create multiple clients for the same lifecycle.

### Step 6. Completion Criteria

- Choose the right artifact for the server version.
- Build successfully on the target JDK.
- Write a point with accurate tags, fields, and timestamp.
- Query the point using the appropriate query language.
- Close the client/stream properly.
- Explain why the v2 client does not query InfluxDB 3 via `/api/v2/query`.

## 15. Pre-Deployment Checklist

- [ ] Accurately identified InfluxDB 1.x, 2.x, or 3.x.
- [ ] Selected the right Java client and query language.
- [ ] Confirmed JDK baseline compatibility with the client version.
- [ ] Pinned dependency versions, without dynamic versions.
- [ ] Inspected the dependency tree and eliminated Arrow/gRPC/HTTP library conflicts.
- [ ] Configured URL, TLS, proxy, and HTTP/2 if using Flight.
- [ ] Stored tokens/passwords in a secret manager or environment.
- [ ] Token has only the minimum required permissions.
- [ ] Selected timestamp precision and verified epoch units.
- [ ] Field types and tag schemas are consistent.
- [ ] Selected blocking or batch writer based on throughput and latency needs.
- [ ] Configured retry/backoff and partial write handling.
- [ ] Closed client, writer, and streams on the shutdown path.
- [ ] Verified executable JAR merges `META-INF/services` if using the v3 client.
- [ ] Ran integration tests against the exact server version and query language.

## 16. Self-Check Questions

1. **Which Java client is for InfluxDB 1.x?** org.influxdb:influxdb-java.
2. **Which Java client is for InfluxDB 2.x and Flux?** com.influxdb:influxdb-client-java.
3. **Which Java client is for InfluxDB 3?** com.influxdb:influxdb3-java.
4. **Can the v1 client be used with InfluxDB 2.x?** Yes, via the compatibility API; it lacks full v2 features.
5. **Can the v2 client query InfluxDB 3 via /api/v2/query?** No.
6. **What protocol does the InfluxDB 3 Java client use for queries?** Arrow Flight over gRPC, using SQL or InfluxQL.
7. **What Java baseline does v2 client 8.x require?** Java 17+; the 6.x branch is for older JDKs.
8. **What Java baseline does the current v3 client require?** Java 17, and the README declares compatibility up to Java 25.
9. **Why must the v3 query Stream be closed?** To release Flight/Arrow resources.
10. **Why must dependency versions be pinned?** To avoid uncontrolled build changes and breaking changes.
11. **What happens when milliseconds are declared as nanoseconds?** The timestamp is misinterpreted, and points appear at the wrong time.
12. **Does batch writing guarantee exactly-once?** No; retries must preserve point identity and handle errors carefully.
13. **When should WriteApiBlocking be used?** When synchronous write flow and call-site error handling are needed.
14. **When is HTTP/2 needed?** When querying InfluxDB 3 via Flight/gRPC or Flight SQL.
15. **Why does an executable JAR need to merge META-INF/services?** So gRPC/Arrow can discover providers and transport implementations.

## 17. Official References

- [InfluxDB v1 Java client — influxdb-java](https://github.com/influxdata/influxdb-java): compatible with InfluxDB 1.x/2.x compatibility API, Java 8+, InfluxQL, Point, POJO, and batch write.
- [InfluxDB 2 JVM clients — influxdb-client-java](https://github.com/influxdata/influxdb-client-java): Java/Reactive/Kotlin/Scala clients, API v2, Flux, InfluxQL compatibility, and JDK requirements.
- [InfluxDB OSS 2 — Java client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/): InfluxDB 2.x Java client documentation.
- [InfluxDB 3 Enterprise — Java client library](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/java/): dependencies, writePoint, SQL/InfluxQL queries, and Flight client.
- [InfluxDB 3 Enterprise — Client libraries](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/): HTTP write and Flight query architecture of the v3 client.
- [InfluxDB 3 Enterprise — v1 client libraries](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v1/): v1 client compatibility with the InfluxDB 1.x API.
- [InfluxDB 3 Enterprise — Flight SQL Java](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/flight/java-flightsql/): querying SQL using Apache Arrow Flight SQL.
- [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): v3 client API, Maven/Gradle, JDK/Arrow, and write/query examples.
- [InfluxDB 1.8 API compatibility](https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/): compatibility API mapping between InfluxDB 1.8 and 2.x.

**Key takeaway:** choose the client according to the server's API and query language, then check the Java runtime. The v1 client is for InfluxQL/API v1; the v2 client is for Flux/API v2; the v3 client uses HTTP for writes and Flight/gRPC for SQL or InfluxQL queries. InfluxDB 3 supports write compatibility, but does not support querying with v2 `/api/v2/query`. Pin dependencies, use least-privilege tokens, control timestamp precision, batch/retry intentionally, and close clients/streams according to lifecycle.
