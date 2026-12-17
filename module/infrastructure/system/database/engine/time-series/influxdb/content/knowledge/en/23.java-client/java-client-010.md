# Managing Streams, Connections, Arrow Memory, and Resource Closing

> **Chapter:** Java Client  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Managing Java client lifecycles and network resources; reusing connections; closing query streams; releasing Arrow/Flight memory; flushing and closing background writers; canceling queries; safe shutdowns; and diagnosing resource leaks. Examples distinguish InfluxDB 1.x, 2.x, and 3.x because each client has a different resource model.

## 1. Why Does Resource Lifecycle Matter?

A Java client is more than an HTTP call function. A long-lived client can manage several resources:

- HTTP connection pools, sockets, TLS sessions, and request/response buffers.
- Background threads for batch writers, retries, and callbacks.
- Query streams, gRPC channels, and Arrow Flight streams.
- Arrow allocators, vector buffers, and direct/off-heap memory.
- Buffers holding points pending send or retry.

If an application creates a new client per request, forgets to close streams, or stops the JVM while writers still hold buffered data, resource usage can climb steadily or pending data can be lost. Symptoms typically appear over time: rising socket/thread counts, growing direct memory, query timeouts, `too many open files` errors, or end-of-session data never arriving on the server.

This lesson aims to pair every resource with a clear owner and closing point: the application owns the client; the query call owns the stream; the client owns writers/channels; and shutdown hooks or frameworks handle ordered flushing and closing.

## 2. Resource Models by InfluxDB Generation

| Generation | Client/API | Resources to manage |
| --- | --- | --- |
| InfluxDB 1.x | influxdb-java, `InfluxDB` interface | HTTP client/pool; batch writer and UDP socket if used; `QueryResult` or chunked queries |
| InfluxDB 2.x | influxdb-client-java, `InfluxDBClient` | HTTP client; `WriteApi` background threads/buffer; `QueryApi` synchronous list or callback stream |
| InfluxDB 3.x | influxdb3-java, `com.influxdb.v3.client.InfluxDBClient` | HTTP write client; Arrow Flight/gRPC client; query result `Stream`; Arrow buffers |

All clients provide resource-closing mechanisms, but their APIs and close ordering differ. Do not apply one generation's closing rules to another.

### 2.1. InfluxDB 1.x

The legacy `InfluxDB` client is `AutoCloseable` and designed for reuse. Client documentation recommends one instance per application whenever possible; each instance manages structures and HTTP pools for reads/writes. When batching is enabled, the client spawns a background worker; `close()` stops the worker and closes UDP sockets if present.

### 2.2. InfluxDB 2.x

`InfluxDBClient` manages the HTTP API. `WriteApi` is an asynchronous API using background threads and buffers, designed as a singleton per client. `WriteApi` provides `flush()` and `close()`; `close()` stops background write threads. `QueryApi` can return a synchronous list of `FluxTable`s or stream `FluxRecord`s via callbacks.

### 2.3. InfluxDB 3.x

`InfluxDBClient` in `influxdb3-java` combines HTTP writes with Arrow Flight/gRPC queries. Queries return `Stream<Object[]>` or `Stream<PointValues>`; the application must close the stream. Client v3 1.7.0 introduced Arrow memory fixes around closing `FlightStream` upon interruption failures and releasing `VectorSchemaRoot`; library improvements do not replace the application's responsibility to close streams.

## 3. Reusing Clients and Connection Pools

### 3.1. Create Clients Along the Application Lifecycle

In web services, workers, or continuous applications, create the client once at startup and reuse it. Do not create a client per HTTP request or per point. Repeated creation spawns multiple HTTP pools, gRPC channels, threads, and TLS handshakes.

A straightforward deployment rule:

1. Read endpoint, token, and database/bucket from runtime configuration.
2. Create the client at application startup.
3. Inject the client into repositories/services.
4. Reuse the client for many write and query operations.
5. Stop producers, flush writers, close active streams, and then close the client at shutdown.

### 3.2. Example Initializing a v3 Client

The v3 client creates both a write client and a Flight query client from configuration:
 
```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.config.ClientConfig;
import java.time.Duration;

ClientConfig config = new ClientConfig.Builder()
    .host(System.getenv("INFLUX_HOST"))
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database(System.getenv("INFLUX_DATABASE"))
    .writeTimeout(Duration.ofSeconds(15))
    .queryTimeout(Duration.ofSeconds(30))
    .build();

InfluxDBClient client = InfluxDBClient.getInstance(config);
```

Do not build a new configuration or client on every query. When endpoints or tokens rotate, update configuration in a controlled procedure, create the replacement client, shift traffic, and close the old client once in-flight operations complete.

### 3.3. Example Initializing a v2 Client

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;

InfluxDBClient client = InfluxDBClientFactory.create(
    System.getenv("INFLUX_URL"),
    System.getenv("INFLUX_TOKEN").toCharArray(),
    System.getenv("INFLUX_ORG"),
    System.getenv("INFLUX_BUCKET")
);
```

The v2 client should be shared at application scope. Asynchronous `WriteApi` has its own lifecycle but depends on the client; create one shared writer and close the writer before the client.

## 4. Understanding the v3 Client's Two Transport Paths

The v3 client uses two connection types:

- HTTP Write API to send line protocol or Points.
- Arrow Flight/gRPC to query SQL or InfluxQL and receive Arrow-formatted results.

Consequently, writes can succeed while queries fail if proxies/firewalls allow HTTP but block Flight/gRPC. When checking connection pools and networking, do not check only the write endpoint. Verify TLS, DNS, ports, proxies, and gRPC routing for both paths.

`ClientConfig` separates `writeTimeout` and `queryTimeout`. `writeTimeout` applies to HTTP writes; `queryTimeout` computes the deadline for Flight/gRPC queries. Set timeouts per SLA rather than letting user-triggered queries run indefinitely.

## 5. Closing InfluxDB 3 Query Streams

### 5.1. Always Use try-with-resources

The v3 Query API returns a `Stream`. The stream holds result-reading resources; it must be closed immediately after consumption or cancellation:
 
```java
String sql = """
    SELECT time, site, temperature_c
    FROM sensor_readings
    WHERE time >= now() - INTERVAL '1 hour'
    ORDER BY time DESC
    LIMIT 500
    """;

try (var rows = client.query(sql)) {
    rows.forEach(row -> {
        Object time = row[0];
        Object site = row[1];
        Object temperature = row[2];
        processRow(time, site, temperature);
    });
}
```

Forgetting to close the stream lets `FlightStream` and associated Arrow buffers outlive the request. This is especially dangerous when queries run inside loops or frequently called endpoints.

### 5.2. Closing Stream<PointValues>

When using `queryPoints()`, the same rule applies:
 
```java
try (var points = client.queryPoints(
        "SELECT time, location, value FROM temperature")) {
    points.forEach(point -> {
        Instant time = point.getTimestamp();
        String location = point.getTag("location");
        Double value = point.getField("value", Double.class);
        saveToDomainObject(time, location, value);
    });
}
```

Keep only the plain Java values needed after the stream closes. Do not save references to internal Arrow objects/vectors/buffers for use on another thread after closing the stream.

### 5.3. Do Not Return Streams Outside Managed Scope

Avoid writing repository methods that open a stream and return the raw stream to a controller without a clear contract for who closes it. Better options:

- Have the repository consume the stream and return a bounded DTO/list.
- Or have the repository return an `AutoCloseable` abstraction with an explicit ownership contract.
- If a stream must cross layers, the ultimate caller must close it in try-with-resources.

Do not carelessly use parallel streams with Arrow-backed data. Before dispatching work to another executor, copy needed data into standalone DTOs and bound concurrency.

## 6. Arrow Memory and Flight

### 6.1. Heap and Off-Heap Are Separate Regions

Apache Arrow uses off-heap buffers to represent data columns. Thus, the Java heap being below `-Xmx` does not guarantee the process has ample memory left. Direct memory, native allocations, and process RSS can still climb during large queries or unclosed streams.

In production observability, monitor:

- Java heap used/committed and GC.
- Direct buffer/off-heap memory.
- Process RSS/container memory.
- Number of open query streams and lifetime per stream.
- Number of Flight/gRPC channels and threads.
- Query row count, batch size, and processing time.

Do not increase heap size merely to mask a direct-memory leak; check stream/vector lifecycles first.

### 6.2. Arrow Data Ownership Rules

A query stream owns the resources for reading batches/vectors. Consume each record, copy needed values into ordinary Java types, and let the stream close. Do not retain `VectorSchemaRoot`, `ArrowBuf`, or allocator-backed objects after the query finishes.

Recent v3 client releases improved closing `FlightStream` and releasing `VectorSchemaRoot`, yet application code must still close the `Stream`. The library cannot guess when the application has finished using a stream whose reference it still holds.

### 6.3. JDK and Arrow Configuration

Current v3 clients require JDK 17+. Depending on JDK/Arrow versions, the application may need to open the `java.nio` package to Arrow, for example:
 
```bash
java --add-opens=java.base/java.nio=ALL-UNNAMED -jar app.jar
```

On JDK 25+, check the corresponding Arrow guidance as an extra flag for unsafe memory access may be required. When packaging an executable JAR with Maven Shade Plugin, merge `META-INF/services` instead of overwriting service provider files; packaging errors can allow Flight transport to work in the IDE yet fail when running the JAR.

## 7. Large Queries: Streaming, Chunking, and Cancellation

### 7.1. InfluxDB 2.x: Avoid Materializing Large Results

`QueryApi.query(String)` returns `List<FluxTable>`, fitting moderate result sizes. For large histories, use the callback overload to process `FluxRecord` one by one:
 
```java
QueryApi queryApi = client.getQueryApi();

queryApi.query(
    flux,
    (cancellable, record) -> {
        processRecord(record);
        if (shouldStop()) {
            cancellable.cancel();
        }
    },
    error -> logQueryFailure(error),
    () -> logQueryComplete()
);
```

The callback receives a `Cancellable` to abort the query when the caller no longer needs results. Do not accumulate records into an unbounded list; process in chunks or push to a bounded queue.

### 7.2. InfluxDB 1.x: Chunked Queries

The legacy client supports querying with a `chunkSize` and callback:
 
```java
Query query = new Query(
    "SELECT * FROM cpu WHERE time > now() - 1d",
    "metrics"
);

influx.query(
    query,
    500,
    (cancellable, resultChunk) -> {
        processChunk(resultChunk);
        if (shouldStop()) {
            cancellable.cancel();
        }
    },
    () -> logQueryComplete(),
    error -> logQueryFailure(error)
);
```

Chunking avoids holding an entire large `QueryResult` in the heap. Too large a chunk size raises memory per callback; too small a chunk size increases overhead. Benchmark against actual data sizes.

### 7.3. Tie Cancellation to Request Lifecycle

If a user's HTTP request times out or the client disconnects, cancel the running query when the API provides a `Cancellable`. Do not leave background queries scanning data after the caller has gone. Enforce query timeouts at client/server and limit concurrency to protect the system when multiple long queries run simultaneously.

## 8. Managing the InfluxDB 2.x Background Writer

### 8.1. WriteApi Is a Singleton per Client

`WriteApi` is an asynchronous API using background threads and buffers to batch points. Java client documentation recommends treating it as a singleton; do not create a `WriteApi` per write. Use `makeWriteApi(WriteOptions)` on current v2 clients. `WriteApi` implements `AutoCloseable` and provides `flush()` to send pending buffers along with `close()` to stop asynchronous write threads.

### 8.2. Flush Then Close

Safe closing order:

1. Stop producers so no further points arrive.
2. Call `WriteApi.flush()` to dispatch pending buffers.
3. Call `WriteApi.close()` to stop background write threads.
4. Close `InfluxDBClient` to release the HTTP client and remaining resources.

Example:
 
```java
WriteOptions options = WriteOptions.builder()
    .batchSize(500)
    .flushInterval(1_000)
    .maxRetries(5)
    .bufferLimit(20_000)
    .build();

try (InfluxDBClient client = createClient();
     WriteApi writeApi = client.makeWriteApi(options)) {

    startProducers(writeApi);

    stopProducers();
    writeApi.flush();
}
```

Java closes resources in reverse order of declaration: `WriteApi` closes before `InfluxDBClient`. Call `flush()` explicitly before exiting to avoid relying on incidental shutdown timing.

### 8.3. Monitoring Buffers and Backpressure

Current default `WriteOptions` uses `batchSize` 1,000, `flushInterval` 1,000 ms, `retryInterval` 5,000 ms, `bufferLimit` 10,000, and overflow strategy `DROP_OLDEST`. If the server stops accepting data for an extended period, the buffer can fill and discard the oldest points.

Monitor `WriteSuccessEvent`, `WriteErrorEvent`, `WriteRetriableErrorEvent`, and `BackpressureEvent`. If data must never be lost, place a durable queue or replay mechanism on the application side; `WriteApi`'s buffer is not a durable message broker.

## 9. Blocking Writers and Legacy Clients

### 9.1. WriteApiBlocking

`WriteApiBlocking` sends requests synchronously and does not run a background batch writer like `WriteApi`. It fits low-volume tasks or where the outcome is needed immediately at the call site. You must still close `InfluxDBClient` after use; there is no need to call `flush()` of the asynchronous `WriteApi` if that writer was never created.

### 9.2. InfluxDB 1.x Batch Writer

The legacy client supports `enableBatch(BatchOptions)`. When batching is enabled, `write()` only places points into a buffer; a background worker sends them per batch size/flush interval. Before shutdown, call `flush()` and then `close()`:

```java
InfluxDB influx = InfluxDBFactory.connect(url, username, password);
influx.enableBatch(BatchOptions.DEFAULTS);

try {
    influx.write(pointA);
    influx.write(pointB);
    influx.flush();
} finally {
    influx.close();
}
```

`close()` stops the background batch thread and releases UDP sockets if the client opened UDP. Do not exit the JVM right after `write()` without flushing and closing.

### 9.3. Do Not Confuse Closing the Client with Deleting Data

`close()` only frees resources on the Java client side. It does not delete databases, buckets, retention policies, or written points. Likewise, closing a query stream only stops reading results; it has no effect on server data.

## 10. Lifecycle Integration with Spring or Jakarta EE

### 10.1. Managing Clients as Application-Scoped Beans

In Spring Boot, define the client as a singleton bean and configure its destroy method to close when `ApplicationContext` stops. For the v2 client, the asynchronous writer should be managed separately or wrapped inside a service with a shutdown method: stop producers, flush the writer, close the writer, then close the client.

Avoid creating clients inside controllers or per-message handlers. When credentials must be reloaded, follow a controlled client-replacement procedure rather than abandoning old clients unclosed.

### 10.2. Ordered Shutdown

A shutdown hook or lifecycle callback should perform:

1. Stop accepting new requests/telemetry.
2. Stop schedulers/consumers generating writes.
3. Wait for in-flight tasks to finish within a bounded timeout.
4. Flush writers holding buffered points.
5. Cancel active query streams if they cannot be awaited.
6. Close writers and the client.
7. Log shutdown results.

If shutdown times out, log the count of pending points and unfinished queries. Do not keep the process alive indefinitely waiting on an unbounded query.

### 10.3. Avoid Heavy Health Checks

Use client/server `ping`/`ready`/`version` endpoints for readiness checks. Do not execute `SELECT` across an entire measurement as a liveness probe; health checks should be brief, bounded by timeouts, and generate negligible load.

## 11. Diagnosing Resource Leaks and Incidents

| Symptom | Possible cause | Check first |
| --- | --- | --- |
| Direct memory/RSS climbs while heap is steady | Unclosed Arrow buffers or Flight streams | Check all `Stream`, `FlightStream`, and open query counts |
| Thread count grows over time | Repeatedly creating `WriteApi`/clients without closing | Check client, writer, and thread pool counts |
| Socket/file descriptor growth | Continuously creating clients or unclosed connections | Check lifecycle, connection pools, and `close` calls |
| End-of-session points missing | Async buffer not flushed before shutdown | Check shutdown order, `flush`, and `WriteApi.close` |
| Queries continue after request aborted | Cancellation not wired to `Cancellable` | Check callbacks, timeouts, and cancellation |
| OOM even though heap is below `-Xmx` | Direct/off-heap Arrow memory or native buffers | Inspect RSS, direct memory, query size, and stream lifetimes |
| V3 queries fail while writes succeed | HTTP works, Flight/gRPC is blocked | Check ports, TLS, proxies, and gRPC routes |
| Data dropped when server is overloaded | `WriteApi` buffer overflow `DROP_OLDEST` | Check `BackpressureEvent`, `bufferLimit`, and durable queues |

### 11.1. Investigation Steps

1. Record baseline counts of clients, writers, query streams, and threads at start.
2. Measure heap, direct memory, and process RSS over time.
3. Find query paths lacking try-with-resources or cancellation wiring.
4. Find `WriteApi` instances created inside request handlers or loops.
5. Verify shutdown hooks flush and close in order.
6. Reproduce with time-bounded queries and small batches.
7. Confirm resource counts return to baseline after requests/workers finish.

Do not simply raise `-Xmx` or `MaxDirectMemorySize` before finding the root cause. Higher memory limits delay crashes without fixing stream/client leaks.

## 12. Hands-On Lab: Verifying Client Lifecycle and Arrow Streams

This lab uses InfluxDB 3 Core with `influxdb3-java` in a test environment. If no 3.x server is available, the `WriteApi` lifecycle portion can be run separately on InfluxDB 2.x.

### Step 1 — Create a Shared Client

Initialize one `InfluxDBClient` from host/token/database at application startup. Record client and thread counts before sending requests. Do not create clients inside loops.

### Step 2 — Write Sample Data

Write a small batch to measurement `temperature` with deterministic timestamps. Query to verify data was written. Record write and query durations.

### Step 3 — Query with Stream and Close

Run a SQL query returning a few hundred rows inside try-with-resources. Repeat multiple times and observe direct memory/RSS after each stream finishes. Compare against a test run that intentionally leaves streams unclosed; run only in a restartable test environment.

### Step 4 — Cancel a Long Query

Execute a query over a wide time range, then call `Cancellable.cancel()` once enough records arrive or the caller times out. Verify callbacks stop and resources are released.

### Step 5 — Test a Large Query

Run the same workload two ways: materializing the entire result vs. streaming record by record. Compare peak heap, direct memory, RSS, and processing duration. Set clear test limits to avoid unexpected load.

### Step 6 — Test Async WriteApi on InfluxDB 2.x

Create one shared `WriteApi`, write many points, call `flush()`, then `close()`. Observe `WriteSuccessEvent` and `BackpressureEvent`. Test shutting down before flushing to observe buffer-loss risk.

### Step 7 — Verify Shutdown Order

Stop producers, wait for in-flight tasks, flush writer, close writer, close client. Confirm thread/socket counts do not grow across multiple start/stop cycles.

### Step 8 — Write a Lab Report

Record:

- Server version, client version, and JDK.
- Counts of clients, writers, and query streams.
- Heap, direct memory, and RSS before/after testing.
- Counts of canceled and completed queries.
- Pending point counts before/after flush.
- Shutdown sequence and any resources remaining after close.

## 13. Production Resource Management Checklist

- [ ] One shared client aligned with application lifecycle; never creating clients per request.
- [ ] Clear knowledge of which v1/v2/v3 client is used and what resources it owns.
- [ ] Every v3 client `Stream` closed via try-with-resources.
- [ ] Large queries use streaming/callbacks or chunking instead of materializing entire results.
- [ ] Arrow-backed data is not retained after the stream closes.
- [ ] Monitoring heap, direct memory, RSS, threads, and sockets.
- [ ] Asynchronous `WriteApi` created once per client as a shared instance.
- [ ] Stopping producers before flushing and closing writers.
- [ ] Closing `WriteApi` before `InfluxDBClient`.
- [ ] V1 client batch writer flushed and closed before JVM exit.
- [ ] Query timeouts and cancellation wired to request lifecycles.
- [ ] HTTP writes and Flight/gRPC queries verified independently.
- [ ] Integration tests exist for stream close, cancellation, flush, and shutdown.
- [ ] Logs/counters track retries, backpressure, write errors, and query cancellations.

## 14. Official References for Verification

1. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): client structure, query `Stream`, `PointValues`, Arrow Flight, and JDK.
2. [InfluxDB 3 Core — Java client release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/): `FlightStream`, `VectorSchemaRoot`, and Arrow memory fixes.
3. [InfluxData — influxdb3-java repository](https://github.com/InfluxCommunity/influxdb3-java): `ClientConfig`, `writeTimeout`, `queryTimeout`, and client management examples.
4. [InfluxDB Java client — WriteApi Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html): background writer, singleton usage, flush, and close.
5. [InfluxDB Java client — InfluxDBClient Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClient.html): creating `WriteApi` and blocking writers.
6. [InfluxDB Java client — QueryApi Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html): streaming `FluxRecord`, callbacks, `Cancellable`, and `queryRaw`.
7. [InfluxData — influxdb-java manual](https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md): v1 client thread safety, HTTP pools, batch flush, close, and chunked queries.
8. [InfluxDB 3 Core — Java Flight SQL](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/java-flightsql/): Arrow Flight SQL transport and Java integration.

**Remember:** Reuse clients at the application scope; every query stream must have an owner and be closed; Arrow uses off-heap memory so monitor direct memory/RSS; background writers must flush before closing; long queries require timeouts/cancellation; shutdowns must stop producers before releasing clients. These practices keep long-running Java services free from accumulating threads, sockets, Arrow buffers, or losing pending writes.
