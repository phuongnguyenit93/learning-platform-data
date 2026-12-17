# Batch Writing, Handling Asynchronous Results, and Errors During Flush

> **Chapter: Java Client.** This lesson belongs to module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, helping learners organize and query time-series data for metrics, sensors, and events. It focuses on batch writing, handling asynchronous results, retries, backpressure, and errors occurring during flush. The primary flow uses Java client 2.x while comparing 1.x batch APIs and 3.x list writes to prevent confusion across generations.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the benefits and trade-offs of batch writing.
2. Distinguish asynchronous `WriteApi` from synchronous `WriteApiBlocking` in client 2.x.
3. Configure `batchSize`, `flushInterval`, `jitter`, `retry`, and `bufferLimit`.
4. Observe `WriteSuccessEvent`, `WriteRetriableErrorEvent`, `WriteErrorEvent`, and `BackpressureEvent`.
5. Understand when a point is only enqueued, when a batch is sent, and when the server returns a result.
6. Classify retryable errors vs. errors requiring data or configuration fixes.
7. Handle buffer overflow, dropped points, and JVM shutdown while batches remain pending.
8. Design safe retries and limit duplicate writes.
9. Recognize `BatchPoints`/`BatchOptions` of client 1.x.
10. Distinguish 2.x `WriteApi` from `writePoints`/`writeRecords` in Java client 3.x.

## 2. Choosing the Right Java Client per InfluxDB Generation

InfluxData's Java libraries have different packages and write models.

| Server | Artifact | Write API | Characteristics |
|---|---|---|---|
| InfluxDB 1.x | org.influxdb:influxdb-java | BatchPoints, BatchOptions, enableBatch() | Early client, supports InfluxQL and API 1.x |
| InfluxDB 2.x | com.influxdb:influxdb-client-java | WriteApi, WriteApiBlocking, WriteOptions | Client for buckets, organizations, Flux, and API v2 |
| InfluxDB 3.x | com.influxdb:influxdb3-java | writePoint(), writePoints(), writeRecord(), writeRecords() | Separate v3 client, supports SQL/InfluxQL and compatible write endpoints |

This lesson centers on the standard 2.x Java client because `WriteApi` includes a background buffer, retries, and event listeners.

### 2.1. Versions and JDK

Primary examples use Java client 2.x version 8.0.0:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
```

The 8.x client line requires Java 17 or higher per current build instructions. Projects on older JDKs must check compatible client versions; the repository directs older JDKs to the 6.x branch.

Java client 3.x is a different artifact. Current documentation publishes `influxdb3-java` 1.11.0, requiring Java 17 and compatible up to Java 25. Do not treat client 2.x APIs as if they were client 3.x.

## 3. Why Use Batch Writing?

Suppose an application monitors 500 servers, each sending CPU, memory, and disk every 10 seconds. If each point were sent in its own HTTP request, the application would generate many small requests, wasting connection, header, authentication, serialization, and network round-trip overhead.

Batching groups multiple points into a single Line Protocol payload and sends them in one request. This typically increases throughput and reduces overhead, but requires balancing:

- Larger batches reduce request count, but increase payload size and in-flight data volume.
- Shorter flush intervals make data visible sooner, but can create many small batches.
- Larger retry buffers tolerate short outages, but increase RAM usage and resend queuing time.

### 3.1. Processing Flow of 2.x WriteApi

```mermaid
flowchart TD
    A["Application calls writePoint / writePoints"] --> B["WriteApi receives point"]
    B --> C["Client-side buffer"]
    C --> D{"Reached batchSize or flushInterval?"}
    D -->|No| C
    D -->|Yes| E["Serialize to Line Protocol"]
    E --> F["Send HTTP request"]
    F --> G{"Server response"}
    G -->|Success| H["WriteSuccessEvent"]
    G -->|Transient error| I["WriteRetriableErrorEvent"]
    I --> J["Retry per Retry-After / backoff"]
    J --> F
    G -->|Non-retryable error| K["WriteErrorEvent"]
    C --> L{"Buffer overloaded?"}
    L -->|Yes| M["BackpressureEvent / overflow strategy"]
```

Key point: calling `writePoint()` on asynchronous `WriteApi` generally only enqueues the point into the write pipeline. Returning from the method does not mean the server has received or persisted the data. The HTTP result arrives later and is reported via event listeners.

## 4. WriteApi and WriteApiBlocking in Client 2.x

Java client 2.x provides two write APIs with different semantics.

| API | Execution style | When is the outcome known? | Best suited for |
|---|---|---|---|
| WriteApi | Asynchronous, background thread and batch buffer | Via events when the batch is processed | Continuous telemetry, high throughput |
| WriteApiBlocking | Synchronous, waits for write request completion | Via return or exception on the call | Small batches, business flows needing immediate error handling |

### 4.1. Asynchronous WriteApi

Create `WriteApi` once for the application lifecycle and reuse it. The API documentation marks `WriteApi` as thread-safe and recommends running it as a singleton. Do not create a new `WriteApi` per point.

Example creating a client:

```java
String url = System.getenv("INFLUX_URL");
char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
String org = System.getenv("INFLUX_ORG");
String bucket = "telemetry";

InfluxDBClient client =
    InfluxDBClientFactory.create(url, token, org, bucket);

WriteApi writeApi = client.makeWriteApi();
```

In real applications, place the client and `WriteApi` in a shared component such as a Spring singleton bean or a service with an explicit lifecycle. Recreating clients continuously increases connection pools, threads, and overhead.

### 4.2. WriteApiBlocking

When errors must be caught immediately on the current thread:

```java
WriteApiBlocking writeApi = client.getWriteApiBlocking();

try {
    writeApi.writePoint(point);
    writeApi.writePoints(points);
} catch (Exception e) {
    // Log, route batch to an error queue, or return error to caller.
    throw e;
}
```

The blocking API does not use a background batch mechanism like `WriteApi`. A `writePoints(List<Point>)` call still sends multiple points in one request, but the caller waits for the request outcome and receives any exception inline.

Do not move all high-throughput telemetry onto the blocking API just for easier error catching; doing so can stall the collection path. You can use `WriteApi` for the main ingest pipeline and `WriteApiBlocking` for small operations requiring synchronous confirmation.

## 5. Configuring WriteOptions

`WriteOptions` controls batch size, flush schedule, retries, buffer capacity, and backpressure.

### 5.1. Client 2.x Defaults

Per current Java client 2.x API reference, default settings include:

| Option | Default | Meaning |
|---|---:|---|
| batchSize | 1,000 points | Maximum points grouped into one batch |
| flushInterval | 1,000 ms | Maximum wait time before flushing a batch |
| retryInterval | 5,000 ms | Retry delay when server omits Retry-After |
| jitterInterval | 0 ms | Random offset added to flush interval |
| bufferLimit | 10,000 points | Limit of points held in the retry buffer |
| concatMapPrefetch | 2 | Number of upstream items prefetched |
| captureBackpressureData | false | Whether affected Line Protocol lines are stored in backpressure events |
| backpressure strategy | DROP_OLDEST | Default overflow policy drops the oldest items |

These are client defaults, not optimal settings for every write load. Measure throughput, payload sizes, latency, and error rates before tuning.

### 5.2. Example Configuration

```java
WriteOptions options = WriteOptions.builder()
    .batchSize(1000)
    .flushInterval(1000)
    .jitterInterval(250)
    .bufferLimit(20000)
    .retryInterval(5000)
    .maxRetries(5)
    .maxRetryDelay(60000)
    .maxRetryTime(180000)
    .captureBackpressureData(true)
    .build();

WriteApi writeApi = client.makeWriteApi(options);
```

Explanation:

- `batchSize(1000)`: flush when a batch reaches 1,000 points.
- `flushInterval(1000)`: if a batch is not yet full, flush after waiting at most about 1 second.
- `jitterInterval(250)`: add a random offset so multiple clients do not flush simultaneously.
- `bufferLimit(20000)`: allow the retry buffer to hold up to 20,000 points.
- `retryInterval(5000)`: base wait interval when the response lacks `Retry-After`.
- `maxRetries(5)`: cap the number of retry attempts.
- `maxRetryDelay(60000)`: cap the delay between retries.
- `maxRetryTime(180000)`: cap total time spent retrying.
- `captureBackpressureData(true)`: allow events to supply affected Line Protocol lines on overflow.

Time parameters on `WriteOptions` are in milliseconds. Do not pass `5` intending 5 seconds; that value is just 5 milliseconds.

### 5.3. How Batch Size and Flush Interval Work Together

A batch is sent when either condition is met:

- Point count reaches `batchSize`.
- Wait time reaches `flushInterval`.

For example, with `batchSize` 1,000 and `flushInterval` 1,000 ms:

| Situation | Outcome |
|---|---|
| 1,000 points arrive within 200 ms | Batch is sent once 1,000 points accumulate |
| 100 points arrive within 1 second | Small batch is flushed when timer expires |
| No new points | No new batch is created |
| 1,000 points arrive continuously | Multiple batches may be sent back-to-back |

Lowering `flushInterval` to 100 ms reduces ingest latency, but can increase request count. Increasing `batchSize` to 10,000 can improve throughput under heavy load, but yields larger payloads and longer wait times for the first point.

### 5.4. Jitter Prevents Simultaneous Flushes

Suppose 1,000 service instances start together at 08:00 and all flush every second. Requests can align into waves, causing spikes on the server.

Jitter adds a random interval to the flush schedule. For example, `flushInterval` 1,000 ms with `jitterInterval` 250 ms spreads out when clients flush.

Jitter does not replace retry backoff. Flush jitter distributes normal batches; retry backoff distributes retries after failures.

## 6. Complete Batch Writing Example with WriteApi

The following example creates multiple CPU points and feeds them into `WriteApi`. `WriteApi` automatically batches points according to batch size and flush interval.

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.WriteApi;
import com.influxdb.client.WriteOptions;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public class CpuBatchWriter {

    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
        String org = System.getenv("INFLUX_ORG");
        String bucket = "telemetry";

        WriteOptions options = WriteOptions.builder()
            .batchSize(500)
            .flushInterval(1000)
            .jitterInterval(200)
            .bufferLimit(10000)
            .retryInterval(5000)
            .maxRetries(5)
            .maxRetryDelay(60000)
            .maxRetryTime(180000)
            .build();

        try (InfluxDBClient client =
                 InfluxDBClientFactory.create(url, token, org, bucket);
             WriteApi writeApi = client.makeWriteApi(options)) {

            List<Point> points = new ArrayList<>();

            for (int i = 0; i < 1200; i++) {
                Point point = Point.measurement("cpu")
                    .addTag("host", "edge-01")
                    .addTag("region", "south")
                    .addField("usage_user", 12.5 + (i % 10))
                    .addField("usage_system", 4.2)
                    .time(Instant.now().toEpochMilli(), WritePrecision.MS);

                points.add(point);
            }

            writeApi.writePoints(points);

            // Request immediate sending of points still pending in the buffer.
            writeApi.flush();
        }
    }
}
```

In the example, 1,200 points are passed to `WriteApi`. With `batchSize` 500, the client can split them into two full batches and one remaining batch of 200 points; `flush()` triggers immediate sending of the remaining data.

Notes:

- `WriteApi.writePoints()` is still an operation that enqueues data into the asynchronous pipeline.
- Do not assume the server has acknowledged the batch just because `writePoints()` returned.
- Monitor `WriteSuccessEvent` and error events to learn the outcome.
- try-with-resources ensures `WriteApi` and the client are closed when the block exits.
- In long-running services, only close the client on application shutdown—not after every batch.

The example uses `Instant.now()`, producing distinct timestamps. For retried data where duplicate records must be avoided, derive timestamps from source events or stable business keys.

## 7. Handling Asynchronous Results with Event Listeners

`WriteApi` emits events when batches are sent, retried, or hit backpressure. This is the primary mechanism for observing outcomes of background write operations.

| Event | When emitted | What the application should do |
|---|---|---|
| WriteSuccessEvent | Server returns a success response | Increment successful batch count, update metrics |
| WriteRetriableErrorEvent | Encountered an error considered retryable | Record cause and retry interval |
| WriteErrorEvent | A write exception occurred | Log, classify error, and handle failed batch |
| BackpressureEvent | Pipeline applied backpressure | Alert that producer outpaces consumer or buffer is filling |

### 7.1. Registering Event Listeners

```java
import com.influxdb.client.write.events.BackpressureEvent;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import com.influxdb.client.write.events.WriteSuccessEvent;

import java.util.concurrent.atomic.AtomicLong;

AtomicLong successfulBatches = new AtomicLong();

writeApi.listenEvents(
    WriteSuccessEvent.class,
    event -> {
        successfulBatches.incrementAndGet();
        System.out.println("InfluxDB accepted a write batch");
    }
);

writeApi.listenEvents(
    WriteRetriableErrorEvent.class,
    event -> {
        System.err.println(
            "Temporary write error; retry in "
            + event.getRetryInterval()
            + " ms: "
            + event.getThrowable().getMessage()
        );
    }
);

writeApi.listenEvents(
    WriteErrorEvent.class,
    event -> {
        System.err.println(
            "Write failed: "
            + event.getThrowable().getMessage()
        );
    }
);

writeApi.listenEvents(
    BackpressureEvent.class,
    event -> {
        System.err.println(
            "Backpressure reason: " + event.getReason()
        );

        System.err.println(
            "Affected lines: " + event.getDroppedLineProtocol().size()
        );
    }
);
```

For `BackpressureEvent` to carry Line Protocol data for inspection, enable `captureBackpressureData(true)` in `WriteOptions`. Without it enabled, do not assume the affected lines list will contain full contents.

### 7.2. Do Not Confuse Retry Events with Final Failure

`WriteRetriableErrorEvent` indicates the client encountered a transient error and will retry according to the retry policy. It is not necessarily the final failure of the batch.

`WriteErrorEvent` reflects a write exception. The application should inspect the `Throwable` and context to determine whether data, permissions, or configuration need fixing.

`WriteSuccessEvent` indicates the server returned a success response. For InfluxDB OSS 2.x, a success response indicates data has been ingested/is queryable per OSS synchronous semantics. For InfluxDB Cloud (TSM), a success response may only confirm the data was queued; data may not be immediately queryable because Cloud processes asynchronously.

### 7.3. Keep Callbacks Short and Non-Blocking

Listeners should perform lightweight tasks:

- Increment counters.
- Emit structured logs.
- Push error metadata onto a separate monitoring queue.
- Trigger threshold-based alerts.

Do not run heavy queries, make external API calls with long timeouts, or process thousands of lines inside a callback. If callbacks block, event observability and processing can slow down accordingly.

Avoid logging full Line Protocol payloads if fields contain sensitive information. Log only request ID, measurement, bucket, line count, exception type, and sanitized messages.

## 8. Proper Lifecycle Flushing and Closing

Distinguish two methods:

| Method | Role |
|---|---|
| flush() | Forces the client to send pending writes in the buffer over HTTP |
| close() | Shuts down threads servicing asynchronous batch writing |

### 8.1. Flushing When Data Must Be Sent Immediately

Normally, `WriteApi` flushes automatically when a batch reaches `batchSize` or `flushInterval`. When the application must dispatch pending data before a critical milestone, call:

```java
writeApi.flush();
```

For instance, before a service enters maintenance mode, the application can call `flush` to request sending pending batches.

However, `flush()` is not a per-event business acknowledgment protocol. To know which batches the server accepted, track success/error events and coordinate shutdown according to application policy.

### 8.2. Closing on Application Shutdown

Do not let `WriteApi` outlive a closed `InfluxDBClient`. Resource order in try-with-resources should ensure `WriteApi` closes before the client:

```java
try (InfluxDBClient client =
         InfluxDBClientFactory.create(url, token, org, bucket);
     WriteApi writeApi = client.makeWriteApi(options)) {

    writeApi.writePoints(points);
    writeApi.flush();

} // WriteApi closes first, then InfluxDBClient closes.
```

In Spring Boot or other frameworks, use appropriate lifecycle hooks to flush and close when the application context shuts down. Check whether the framework closes beans automatically to avoid double-closing or closing the client before `WriteApi`.

When managing resources manually, the minimum sequence is:

```java
writeApi.flush();
writeApi.close();
client.close();
```

In production applications, place these calls in `finally` or lifecycle callbacks so they execute even when main processing throws an exception. Never close the client before `WriteApi` finishes.

### 8.3. Shutdown Hooks for Plain JVM Applications

In plain Java applications without a lifecycle-managing framework, a shutdown hook can close the client. However, do not rely on a shutdown hook to guarantee data safety against `kill -9`, power loss, or forced container termination.

A controlled shutdown sequence:

1. Stop accepting new data from producers.
2. Wait for producers to finish enqueuing final batches.
3. Call `flush()`.
4. Track send outcomes via events or a dedicated confirmation mechanism.
5. Close `WriteApi`.
6. Close `InfluxDBClient`.
7. Exit the JVM.

If the application must guarantee zero data loss across process crashes, use an external durable queue or write source data to a durable log before enqueuing into `WriteApi`.

## 9. Retries and Backoff

Networks can be flaky, and servers can become overloaded or temporarily reject requests. Retries let the client resend batches encountering recoverable errors.

### 9.1. Retry Timing Precedence

Java client 2.x honors `Retry-After` from server responses. If the server does not send `Retry-After`, the client uses `retryInterval`. Delays can grow via exponential backoff and are capped by `maxRetryDelay`/`maxRetryTime`.

Conceptual formula per the API reference:

\[
delay = retryInterval \times exponentialBase^{attempts-1} + jitter
\]

Where:

- `retryInterval` is the base wait interval.
- `exponentialBase` is the growth factor across attempts.
- `jitter` is the randomized component.
- `maxRetryDelay` caps a single wait.
- `maxRetryTime` caps total retry duration.

Do not set `retryInterval` too low while a server is overloaded. Aggressive retries can worsen overload.

### 9.2. Transient Errors vs. Errors Requiring Data Fixes

| Error category | Example | Recommended action |
|---|---|---|
| Transient network | Connection reset, timeout, DNS/network interruption | Retry with backoff; inspect network |
| Server temporarily unavailable | HTTP 503 | Honor Retry-After; retry within limits |
| Server overloaded | Throttling or service unavailable responses | Slow send rate, reduce concurrency, retry |
| Malformed syntax | Malformed Line Protocol | Fix data; do not retry whole batch indefinitely |
| Field type conflict | Field was integer, sent string | Standardize schema and data |
| Authentication | HTTP 401/403 | Fix token and permissions |
| Missing bucket/resource | HTTP 404 | Check org and bucket |
| Payload too large | HTTP 413 | Split batches and check server limits |

Retries cannot fix a malformed Line Protocol line or a field type conflict. Unrecoverable errors must be routed to an error/dead-letter stream or reported to the upstream system.

### 9.3. Example Monitoring Retry Errors

```java
writeApi.listenEvents(
    WriteRetriableErrorEvent.class,
    event -> {
        Throwable cause = event.getThrowable();

        System.err.printf(
            "Retryable write error; retry interval=%dms; type=%s; message=%s%n",
            event.getRetryInterval(),
            cause.getClass().getSimpleName(),
            cause.getMessage()
        );
    }
);

writeApi.listenEvents(
    WriteErrorEvent.class,
    event -> {
        Throwable cause = event.getThrowable();

        System.err.printf(
            "Write error; type=%s; message=%s%n",
            cause.getClass().getSimpleName(),
            cause.getMessage()
        );
    }
);
```

This is a basic logging example. Production should include batch correlation ID, bucket, point count, and timestamp. Do not log tokens or sensitive full payloads.

## 10. Backpressure and the Retry Buffer

Backpressure occurs when producers emit points faster than the client can transfer batches to the server. Common causes include slow servers, network interruptions, or retries holding onto older batches.

In client 2.x, `bufferLimit` caps the number of points stored in the retry buffer. When exceeded, the backpressure strategy is applied. The current default is `DROP_OLDEST`.

### 10.1. Why Can DROP_OLDEST Cause Data Loss?

Suppose the retry buffer holds 10,000 points. The server loses connectivity while the client keeps receiving points. When the buffer runs out of space, `DROP_OLDEST` can discard the oldest data to make room for new data.

Consequences:

- Old data may be lost before the server ever accepts it.
- Dashboards may exhibit historical gaps.
- The application may only see a `BackpressureEvent` without receiving a direct exception from `writePoint()`.
- Without monitoring events, the system might assume all data was delivered completely.

### 10.2. Ways to Reduce Backpressure

- Increase `batchSize` if the server handles larger batches well.
- Tune `flushInterval` to cut down overly small requests.
- Throttle producers or cap concurrency.
- Inspect the retry buffer and post-outage recovery rate.
- Enable `captureBackpressureData` when investigating affected lines.
- Choose a backpressure strategy aligned with data-loss tolerance.
- Use a durable queue/disk spool if data loss is unacceptable.

Do not raise `bufferLimit` indefinitely. A larger buffer only delays overflow and consumes more RAM; it does not fix a producer that continuously outpaces the server.

### 10.3. Measuring Producer and Consumer Rates

Track these metrics:

| Metric | Meaning |
|---|---|
| points_enqueued_total | Total points submitted to WriteApi |
| write_success_batches_total | Number of batches receiving success responses |
| write_error_batches_total | Number of failed batches |
| write_retry_events_total | Number of retry events emitted |
| write_backpressure_events_total | Number of times pipeline applied backpressure |
| write_flush_duration | Time from batch dispatch to outcome |
| retry_buffer_usage | Retry buffer utilization |
| producer_queue_depth | Points still waiting on the application side |

Metric names are application conventions, not mandatory built-in InfluxDB client metrics. Include bucket, environment, and service labels to locate where pressure originates.

## 11. Protecting Data During Application Failures

`WriteApi` buffers and retry buffers live inside client process memory. Do not treat them as durable queues.

If the JVM is abruptly killed, a container is deleted, or the host loses power, unsent or unacknowledged points can be lost. `flush()` and `close()` enable controlled shutdowns, but cannot protect against every kind of crash.

### 11.1. When Is a Durable Spool Needed?

If telemetry can be re-collected, an in-RAM retry buffer may suffice for brief outages. If data represents audit events, transactions, billing, or irreproducible sensor readings, use a durable source:

- Kafka or a message broker with retention.
- Disk-backed queue.
- Transactional outbox in the business database.
- File spool with checkpoints and replay mechanism.
- Upstream ingestion system capable of offset-based replay.

Flow with a durable spool:

```mermaid
flowchart LR
    A["Producer"] --> B["Durable queue / outbox"]
    B --> C["Java batch worker"]
    C --> D["WriteApi"]
    D --> E["InfluxDB"]
    E --> F["Write success event"]
    F --> G["Commit source offset"]
    D --> H["Retry / error"]
    H --> B
```

Only commit or delete records from the durable queue after receiving confirmation matching the application's required semantics. Deleting before server confirmation risks data loss on network failures.

### 11.2. At-Least-Once and Duplicate Writes

Retries can resend the same batch when the client does not know whether the prior request was processed—for instance, if the connection dropped after the server received the request but before the client received the response.

To minimize the impact of duplicate writes:

- Use the source event timestamp instead of generating a new timestamp on retry.
- Keep measurement and tag set stable.
- Send identical field keys and values when resending the same point.
- Do not generate a new event ID for the same event merely because of a retry.
- If business-level deduplication is required, track event IDs at the source or in an upstream pipeline before InfluxDB.

In InfluxDB, a point is identified by measurement, tag set, and timestamp; writes with the same identity can merge field sets or overwrite values of identically named fields. This helps make retries with stable identities safer, though it does not replace application-level exactly-once guarantees.

## 12. Flushes and Errors When the Server Receives a Batch

Upon flush, the client serializes points to Line Protocol and sends them to the write endpoint. The server validates syntax, permissions, bucket/database, timestamp precision, and schema.

### 12.1. Common Responses

For InfluxDB OSS 2.x, common HTTP status codes include:

| HTTP status | Common meaning | Action |
|---|---|---|
| 204 | Request written successfully | Record batch success |
| 400 | Invalid Line Protocol or request | Inspect response body, fix data |
| 401 | Missing or invalid token | Check token |
| 404 | Organization/bucket does not exist | Check resource and configuration |
| 413 | Payload too large | Split batch into smaller batches |
| 422 | Semantic/schema error; some points may be rejected | Read body to identify failing lines |
| 500 | Server error | Check server logs and retry with limits |
| 503 | Server temporarily not accepting writes | Honor Retry-After and retry |

Status codes and response contents can vary by server version, InfluxDB OSS, Cloud, or compatibility API endpoints. Always read the exception/response body instead of relying solely on the error code.

### 12.2. Partial Writes

A batch may contain many valid lines alongside a few invalid lines. With certain endpoints/versions, the server may accept the valid portion and reject the invalid lines. Thus, an error response does not always mean the entire batch went unwritten.

When receiving a partial-write error:

1. Read the line numbers and error messages.
2. Identify the rejected points.
3. Determine which subset was ingested.
4. Fix and resend only the rejected lines.
5. Avoid blindly retrying the entire batch if doing so could cause duplicates or overwrite data.

In InfluxDB OSS 2.x, HTTP 422 is typically returned for points rejected due to semantic errors. InfluxDB Cloud (TSM) has asynchronous write semantics and eventual consistency distinct from OSS; a success response may only confirm data was queued.

## 13. Optimizing Batches for Real Workloads

No single `batchSize` fits every application. Benchmark according to workload, point size, and server capacity.

### 13.1. Tuning Workflow

1. Start at `batchSize` 1,000 and `flushInterval` 1 second.
2. Record throughput, request rate, and p95 write latency.
3. Increase `batchSize` incrementally while the server maintains headroom.
4. Monitor payload size, HTTP errors, and server memory.
5. Adjust `flushInterval` to meet acceptable latency.
6. Enable jitter when deploying multiple client instances that flush concurrently.
7. Test `bufferLimit` and backpressure during a simulated outage.
8. Finalize settings after measuring both steady-state and failure conditions.

### 13.2. Scenarios and Choices

| Workload | Tuning direction to test | Reason |
|---|---|---|
| Low-rate sensors needing near-realtime dashboards | Smaller batches, short flush interval | Reduce data latency |
| Thousands of continuously reporting hosts | Batch 1,000 or larger, jitter | Cut request overhead and flush spikes |
| Historical backfill | Larger batches, controlled concurrency | Maximize throughput while bounding server load |
| Critical data that cannot be lost | Durable spool, bounded retries, drop monitoring | RAM buffer is not durable storage |
| Server frequently returns 503 | Throttle producers, retry backoff | Avoid adding pressure before server recovers |

### 13.3. Do Not Overuse WriteApi Instances

Each `WriteApi` maintains its own background resources and buffers. Creating a `WriteApi` per request or per point increases thread, memory, and connection overhead.

Common design:

- One reusable `InfluxDBClient`.
- One `WriteApi` per write configuration/bucket or appropriate lifecycle.
- One bounded application queue if producers must be decoupled from network speed.
- One set of event listeners observing the pipeline.
- Close resources at application shutdown.

If multiple buckets are needed, use `WriteParameters` or a small, explicitly managed set of `WriteApi` instances. Avoid creating new clients repeatedly just to change destination.

## 14. Java Client 1.x: BatchPoints and BatchOptions

The `org.influxdb:influxdb-java` library is the early client for InfluxDB 1.x. It supports batch writing via `BatchPoints` and `enableBatch()`.

Example:

```java
InfluxDB influxDB = InfluxDBFactory.connect(
    "http://localhost:8086",
    "username",
    "password"
);

BatchOptions options = BatchOptions.DEFAULTS
    .actions(1000)
    .flushDuration(1000)
    .jitterDuration(250)
    .bufferLimit(10000)
    .exceptionHandler((failedPoints, throwable) -> {
        System.err.println("Batch flush failed: " + throwable.getMessage());
    });

influxDB.enableBatch(options);

// write() calls are batched together.
influxDB.write(point1);
influxDB.write(point2);

// Close client when application ends.
influxDB.close();
```

The method names and options in this example belong to the `influxdb-java` API; do not substitute `WriteOptions` from client 2.x.

### 14.1. Queue Behavior When Full

The 1.x library's `BatchOptions` exposes settings such as `actions`, `flushDuration`, `jitterDuration`, `bufferLimit`, and `dropActionsOnQueueExhaustion`.

- By default, when the action queue fills, `write` calls may block until space opens.
- If `dropActionsOnQueueExhaustion(true)` is enabled, new writes may be dropped and `droppedActionHandler` invoked.
- Default retry-on-error can retain failed batches for retrying if `bufferLimit` exceeds batch actions.
- When the retry buffer reaches its limit, the oldest points in the retry queue may be dropped.

### 14.2. Catching Flush Errors

Errors occurring in a background batch flush are not necessarily thrown to the caller of `write()`. Use `exceptionHandler` to receive `failedPoints` and the `Throwable`.

Do not only catch exceptions from `write()` since that call may merely enqueue the point. Monitor the exception handler and flush logs.

### 14.3. Closing the Client

The 1.x library requires calling `influxDB.close()` to flush pending data and free resources. A shutdown hook can be registered, though forced process termination scenarios still need handling.

`influxdb-java` fits InfluxDB 1.x and certain 2.x compatibility APIs. If you need full bucket, organization, and v2 API features, use `influxdb-client-java`.

## 15. Java Client 3.x: Writing Lists and Partial Writes

InfluxDB 3 has its own client: `com.influxdb:influxdb3-java`. This API does not use background `WriteApi` batching like client 2.x.

Example dependency version 1.11.0:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
```

Client 3.x requires Java 17 or higher. Example writing a list of Line Protocol lines:

```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.InfluxDBPartialWriteException;
import com.influxdb.v3.client.write.WriteOptions;

import java.util.List;

try (InfluxDBClient client =
         InfluxDBClient.getInstance(host, token, database)) {

    List<String> records = List.of(
        "temperature,site=hcm,device=s01 value=28.5",
        "temperature,site=hcm,device=s02 value=29.1"
    );

    WriteOptions options = new WriteOptions.Builder()
        .useV2Api(false)
        .acceptPartial(true)
        .build();

    try {
        client.writeRecords(records, options);
    } catch (InfluxDBPartialWriteException e) {
        e.lineErrors().forEach(line ->
            System.err.printf(
                "line=%s message=%s record=%s%n",
                line.lineNumber(),
                line.errorMessage(),
                line.originalLine()
            )
        );
    }
}
```

Explanation:

- `writeRecords(List<String>)` sends a list of Line Protocol lines in a single write operation.
- `useV2Api(false)` selects the V3 write endpoint.
- `acceptPartial(true)` lets the server accept valid lines and report invalid lines via a partial-write structure.
- `InfluxDBPartialWriteException` provides `lineErrors()` to identify rejected lines.

As of `influxdb3-java` 1.10.0, the client defaults to routing writes through the V2 API endpoint for compatibility with InfluxDB Clustered and Cloud Dedicated/Serverless. `acceptPartial` applies only to the V3 API endpoint and is ignored when using the V2 API endpoint.

### 15.1. noSync Is Not Asynchronous WriteApi

Client v3 offers the `noSync` write option. When `noSync=true` on the V3 endpoint of InfluxDB 3 Core/Enterprise, the server can return a response before WAL persistence completes. This produces faster responses, but reduces durability guarantees at acknowledgment time.

Distinguish these mechanisms:

| Mechanism | Meaning |
|---|---|
| WriteApi 2.x | Client batches in a background thread and sends asynchronously |
| `writeRecords(List)` in client 3.x | Sends a list in one write call and handles outcome per API call |
| `noSync=true` in client 3.x | Server acknowledges before WAL persistence; changes durability semantics |

`noSync` does not create a background queue or event listeners like 2.x `WriteApi`. For InfluxDB 3 Core/Enterprise, `noSync` requires the V3 endpoint; do not use `noSync` when the client routes through the V2 API endpoint.

## 16. Layer-by-Layer Error Diagnostics

When data does not appear in the bucket, check in order:

1. Is the producer actually calling `writePoint`/`writePoints`?
2. Is `WriteApi` receiving points and is the buffer growing?
3. Are batches flushing per `batchSize` or `flushInterval`?
4. Are there `WriteRetriableErrorEvent`, `WriteErrorEvent`, or `BackpressureEvent` occurrences?
5. Does the token have write permission on the bucket/database?
6. Are the bucket, organization, or database correct?
7. Is the Line Protocol valid and are field types consistent?
8. Does timestamp precision match the timestamp value?
9. Is the server returning 204, 400, 422, 503, or another response?
10. If using Cloud, has the data finished processing and become queryable?
11. If the application restarted, were any batches held only in RAM?
12. Is there a durable spool or source replay to recover unsent data?

### 16.1. Symptom Matrix

| Symptom | Possible cause | What to check |
|---|---|---|
| `writePoint` returns but query sees no data | `WriteApi` only enqueues; batch hasn't flushed or server hasn't responded | `WriteSuccessEvent`, flush interval, logs |
| Batch flush fails but caller gets no exception | Error occurred on background thread | `WriteErrorEvent`/`WriteRetriableErrorEvent` |
| Older data vanishes when server slows down | `DROP_OLDEST` or buffer overflow | `BackpressureEvent`, `bufferLimit`, producer rate |
| Repeated retries | Unstable server/network | `Retry-After`, `retryInterval`, `maxRetryTime` |
| HTTP 400 or 422 | Line Protocol/schema conflict | Response body and line errors |
| HTTP 401 | Insufficient token permissions | Token and bucket permissions |
| HTTP 404 | Wrong bucket or organization | Destination configuration |
| HTTP 413 | Batch payload too large | Reduce `batchSize`, split payload |
| HTTP 503 | Server temporarily unavailable | `Retry-After`, server health |
| Unclean JVM exit | Background threads not closed | `WriteApi.close()`, `client.close()` |
| Batch lost when container is killed | Buffer was in RAM only | Durable spool and shutdown lifecycle |
| Duplicates after retry | Retry resent same event with a new timestamp or changed identity | Stable timestamp, measurement, tags, and event ID |

## 17. Practice Exercises with Solutions

### Exercise 1 — Choosing the Right API

An application collects 50,000 points per minute, needs high throughput, and tolerates about one second of latency. Which API should be chosen in InfluxDB 2.x?

**Answer:** Asynchronous `WriteApi` with appropriate `batchSize` and `flushInterval`. Monitor success/error events and backpressure. Do not create a `WriteApi` per point.

### Exercise 2 — Why Does writePoint Return While Data Is Not Yet Queryable?

**Answer:** `WriteApi` may only have enqueued the point into the buffer. The batch has not hit `batchSize` or `flushInterval`, or the HTTP request has not completed. Check `WriteSuccessEvent` and flush behavior.

### Exercise 3 — Batch Size 1,000, Flush Interval 1 Second

In 1 second, only 250 points arrive. What happens?

**Answer:** The batch can be flushed when `flushInterval` expires even though it has not reached 1,000 points.

### Exercise 4 — Server Returns a Transient Error

A batch hits a network error and emits `WriteRetriableErrorEvent`. What should the application do?

**Answer:** Record the exception and retry interval, and let the retry policy execute retries; monitor retry count and duration. Do not add an infinite retry loop at the application layer if the client already manages retries.

### Exercise 5 — BackpressureEvent Fires Continuously

**Answer:** Producers are sending faster than processing capacity. Check batch size, flush interval, server health, network, retry buffer, and producer rate. Evaluate whether `DROP_OLDEST` fits data requirements.

### Exercise 6 — 400 or 422 on Flush

**Answer:** Read the response body and identify the failing lines. Check Line Protocol, field types, timestamps, and schema. Do not retry the same unfixed payload indefinitely.

### Exercise 7 — Application Shutdown

The application has 120 points left in the buffer. What should it do?

**Answer:** Stop producers, call `flush()`, monitor outcomes, close `WriteApi`, then close the client. To survive forced crashes, an external durable queue outside RAM is required.

### Exercise 8 — InfluxDB Cloud Returns 2xx

Can you conclude the data is immediately queryable?

**Answer:** No. InfluxDB Cloud (TSM) may acknowledge once the write is queued; data processing happens asynchronously with eventual consistency.

### Exercise 9 — Retries Causing Duplicate Writes

**Answer:** Keep timestamps and point identity stable across retries; do not generate a new timestamp for the same event. Use event IDs and application-layer deduplication when needed.

### Exercise 10 — Choosing a Client for InfluxDB 3

Can 2.x `WriteApi` replace the entire 3.x Java client?

**Answer:** It should not. Use `influxdb3-java` with `writePoints`/`writeRecords` and its own `WriteOptions`. The v3 API has distinct partial write and `noSync` semantics, rather than mirroring 2.x `WriteApi`'s event lifecycle.

## 18. Production Deployment Checklist

- [ ] Accurately identified server generation and Java client.
- [ ] Pinned compatible dependency version and JDK.
- [ ] Reusing one `InfluxDBClient` across the application lifecycle.
- [ ] Using one 2.x `WriteApi` for the appropriate asynchronous write stream.
- [ ] Configured `batchSize` and `flushInterval` per actual load.
- [ ] Considered jitter when deploying multiple clients.
- [ ] Bounded buffer and understood backpressure strategy.
- [ ] Enabled event listeners for success, retriable error, permanent error, and backpressure.
- [ ] Callbacks do not block or run heavy work.
- [ ] Configured retry interval, max retries, max delay, and max retry time.
- [ ] Reading response bodies for 400/422 errors.
- [ ] Handling 401/404 by fixing permissions and resources.
- [ ] Handling 413 by splitting batches.
- [ ] Honoring `Retry-After` when requested by the server.
- [ ] Calling `flush` and `close` in the shutdown lifecycle.
- [ ] Tested restarts while points remain in the buffer.
- [ ] Determined whether data requires a durable spool.
- [ ] Designed idempotent retries with stable timestamps.
- [ ] Monitoring retries, backpressure, flush duration, and queue depth.
- [ ] Distinguished OSS synchronous writes from Cloud asynchronous writes.
- [ ] For client 3.x, verified `useV2Api`, `acceptPartial`, and `noSync` on the right endpoint.

## 19. Version Scope and Compatibility Notes

| Component | Version/characteristics | Notes |
|---|---|---|
| influxdb-java | Early client | Uses `BatchPoints`/`BatchOptions` for 1.x and compatibility APIs |
| influxdb-client-java 8.0.0 | Java client 2.x | `WriteApi`, `WriteApiBlocking`, `WriteOptions`, event listeners; requires JDK 17+ |
| influxdb3-java 1.11.0 | Java client 3.x | `writePoints`/`writeRecords`, separate `WriteOptions`; requires JDK 17+ |
| InfluxDB OSS 2.x | API v2 | Write API synchronous per OSS semantics; response reflects write result |
| InfluxDB Cloud (TSM) | API v2 | Writes queued and processed asynchronously; eventual consistency |
| InfluxDB 3 Core/Enterprise | API v3 and v2 compatibility API | Partial writes and `noSync` depend on the selected endpoint |

APIs, default values, and semantics may change across versions. Check the Javadoc for your exact artifact version, release notes, and server write endpoint documentation before upgrading.

## 20. Conclusion

Batch writing helps Java applications reduce HTTP requests and improve ingest efficiency. In InfluxDB 2.x, `WriteApi` is an asynchronous API with background threads, buffers, retries, and event listeners. Calling `writePoint`/`writePoints` only places data into the pipeline; the application must monitor `WriteSuccessEvent`, `WriteRetriableErrorEvent`, `WriteErrorEvent`, and `BackpressureEvent` to know how batches were processed.

Configuring `batchSize`, `flushInterval`, `jitter`, `retry`, and `bufferLimit` must align with throughput, latency, and data-durability requirements. `flush()` dispatches pending data; `close()` releases background threads. Because buffers reside in RAM, systems need a durable spool if data must survive process crashes.

Java client 1.x uses `BatchPoints`/`BatchOptions`; client 3.x uses `writePoints`/`writeRecords` and its own `WriteOptions`. Distinguishing APIs by InfluxDB generation avoids confusing client-side asynchronous batching, server-side asynchronous acknowledgment, and `noSync` durability semantics.

## Official InfluxData References

1. InfluxDB 2 Java client — WriteApi, asynchronous batch writing, flush, close, and event listeners: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html
2. InfluxDB 2 Java client — WriteOptions, default batch size, flush interval, retry, buffer limit, and backpressure: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.html
3. InfluxDB 2 Java client — WriteOptions.Builder, batch and retry configuration options: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.Builder.html
4. InfluxDB 2 Java client — WriteSuccessEvent: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteSuccessEvent.html
5. InfluxDB 2 Java client — WriteRetriableErrorEvent and WriteErrorEvent: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteRetriableErrorEvent.html and https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteErrorEvent.html
6. InfluxDB 2 Java client — BackpressureEvent: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/BackpressureEvent.html
7. InfluxDB 2 Java client — Repository, version 8.0.0, JDK requirements, and using WriteApiBlocking: https://github.com/influxdata/influxdb-client-java
8. InfluxDB 1 Java client — BatchOptions, retry, queue exhaustion, exception handler, and close: https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md
9. InfluxDB 3 Core — Java client library, writePoints/writeRecords, and write configuration: https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/
10. InfluxDB 3 Core — influxdb3-java release notes, v1.10+ V2 endpoint default, acceptPartial, and noSync: https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/
11. InfluxDB OSS 2.x — Write API and response semantics: https://docs.influxdata.com/influxdb/v2/api/write/
12. InfluxDB 3 Core — Troubleshoot write issues, response codes, and partial writes: https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/
