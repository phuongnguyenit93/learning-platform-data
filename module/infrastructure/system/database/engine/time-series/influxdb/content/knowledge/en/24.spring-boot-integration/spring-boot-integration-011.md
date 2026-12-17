# Flushing on Application Shutdown and Monitoring Unsent Points

> **Chapter:** Spring Boot Integration  
> **Scope:** Managing the asynchronous write lifecycle when Spring Boot stops: halting new data intake, flushing pending batches, closing WriteApi/client in the proper order, and tracking submitted, confirmed, retrying, or dropped points. This lesson uses the InfluxDB 2 Java client as the primary example because WriteApi provides a batch writer and write events.
>
> **Target Outcomes:** Understand why asynchronous writes can leave data in buffers when an application exits; integrate WriteApi as a singleton Spring bean; flush before closing resources; collect success, retry, error, and backpressure events; distinguish a pending estimate from exact unsent counts; and design container-safe shutdowns.

## 1. Why Must Shutdown Be Handled Explicitly?

With asynchronous write APIs, a write call typically only places points into the client's pipeline. The client can batch multiple points and transmit them on a background thread when any of these conditions triggers:
- The batch reaches the configured point count.
- The flush interval elapses.
- The application invokes flush.
- The client begins closing resources.

Consequently, when the publish method returns, it does not mean the server has received and confirmed the point. If the JVM exits before the batch is sent or before retries finish, data still sitting in buffers may never reach InfluxDB.

A safe write lifecycle requires this sequence:

1. Stop accepting new data.
2. Wait for active producers to finish enqueueing.
3. Tell the client to flush pending batches.
4. Observe success/error events and flush duration.
5. Close WriteApi to stop background writers.
6. Close InfluxDBClient and related HTTP resources.
7. Let the process exit within the platform's shutdown deadline.

Never call close prematurely while producers are still enqueueing. Nor should flush be treated as proof that all points were confirmed by the server; observe success events or use an application-controlled queue if exact status is needed.

### 1.1. States to Distinguish

| State | Meaning |
| --- | --- |
| Submitted | Application called write and the client accepted the enqueue |
| Buffered | Point is awaiting batch assembly or worker transmission |
| In flight | Batch is currently being transmitted to InfluxDB |
| Retrying | Request failed transiently and the client is awaiting retry |
| Confirmed | Client received a successful response from the server |
| Dropped | Point was evicted from the buffer due to backpressure or buffer limits |
| Failed | Write ended with a non-retriable error or exhausted retry policy |

A point can transition from buffered to in flight, retrying, and then confirmed. If a request reached the server yet the response was lost, the client may not know whether the server committed it. That is why retries do not automatically guarantee exactly-once delivery.

---

## 2. Choosing the Right Java Client and Spring Integration

The flush, event listener, and WriteApi APIs described in this lesson belong to the InfluxDB 2.x Java client.

| Server | Java Client | Write Management |
| --- | --- | --- |
| InfluxDB 2.x | influxdb-client-java | Asynchronous WriteApi, flush(), close(), WriteSuccessEvent, and backpressure events |
| InfluxDB 1.x | influxdb-java | enableBatch(), disableBatch(), close(), and batch exception handler |
| InfluxDB 3 | influxdb3-java | v3 client provides direct write APIs and close(); does not use v2 client WriteApi event model |

Do not copy the v2 WriteApi API onto the v3 client. With the v3 client, if the application needs a batch queue or exact pending point counts, manage the queue at the application layer and close the client in the Spring lifecycle.

### 2.1. Spring Boot Integration for InfluxDB 2.x

The Spring integration provides auto-configuration for InfluxDBClient, Actuator health, and Micrometer integration. Example dependency:

~~~xml
<dependency>
  <groupId>com.influxdb</groupId>
  <artifactId>influxdb-spring</artifactId>
  <version>8.0.0</version>
</dependency>
~~~

Version 8.0.0 of the Spring module targets Spring Boot 4.x. If the application runs Spring Boot 3.x or earlier, choose a Spring client version compatible with your Spring Boot version; do not force module 8.0.0 onto an older platform.

Auto-configuration creates InfluxDBClient from application settings. WriteApi should still be created once and used as a singleton; never create a new WriteApi per point.

### 2.2. Connection Configuration

Example application.yml:

~~~yaml
influx:
  url: ${INFLUX_URL}
  token: ${INFLUX_TOKEN}
  org: ${INFLUX_ORG}
  bucket: ${INFLUX_BUCKET}
~~~

Values are sourced from the environment or a secret manager. Never commit real tokens into source control.

When Spring integration supplies the InfluxDBClient bean, writer beans can inject that client. If configuring the client manually instead of via auto-configuration, declare the bean with destroy method close so Spring closes the client when the context stops.

---

## 3. WriteApi Is a Singleton and Must Be Closed

### 3.1. Using makeWriteApi()

WriteApi is an asynchronous, non-blocking API using background threads to send data. Client documentation recommends using a single long-lived instance per application.

Use:

~~~java
WriteApi writeApi = influxDBClient.makeWriteApi();
~~~

If batch/retry configuration is needed:

~~~java
WriteApi writeApi = influxDBClient.makeWriteApi(writeOptions);
~~~

Never create WriteApi inside each service call:

~~~java
// Anti-pattern: creating a new writer for every point.
public void publish(Point point) {
    WriteApi api = influxDBClient.makeWriteApi();
    api.writePoint(point);
}
~~~

Repeatedly creating writers multiplies background threads, buffers, and HTTP resources, while making it impossible during shutdown to know which writers still hold unsent points.

### 3.2. Distinguishing flush and close

| Method | Role |
| --- | --- |
| flush() | Forces the client to send writes pending in the batch buffer without waiting for batchSize or flushInterval |
| close() | Shuts down threads serving asynchronous batch writing |
| InfluxDBClient.close() | Closes the client and its connection resources |

The usual order is calling flush first, then closing WriteApi, and finally closing InfluxDBClient. In Spring, declare destroy methods so the container manages resource closure; never let multiple beans own and close the same client twice.

### 3.3. Configuring WriteOptions

Example batch and retry configuration:

~~~java
WriteOptions writeOptions = WriteOptions.builder()
    .batchSize(1000)
    .flushInterval(1000)
    .retryInterval(5000)
    .maxRetries(5)
    .maxRetryDelay(125000)
    .maxRetryTime(180000)
    .exponentialBase(2)
    .bufferLimit(10000)
    .captureBackpressureData(true)
    .backpressureStrategy(BackpressureOverflowStrategy.DROP_OLDEST)
    .build();
~~~

Meaning:

| Option | Meaning |
| --- | --- |
| batchSize | Number of points grouped into a batch |
| flushInterval | Maximum time before a batch is flushed, in milliseconds |
| retryInterval | Retry wait duration when the server omits Retry-After |
| maxRetries | Maximum retry attempts |
| maxRetryDelay | Upper cap on wait time between retries |
| maxRetryTime | Maximum total retry duration |
| exponentialBase | Multiplier base for retry backoff |
| bufferLimit | Maximum points in the retry buffer |
| captureBackpressureData | Captures affected Line Protocol for inclusion in BackpressureEvent |
| backpressureStrategy | How to handle buffer overflow under backpressure |

The values above are illustrative only. Pick batchSize, flushInterval, and retry budgets according to ingest rate, SLA, and server capacity.

Notes:
- retryInterval, flushInterval, maxRetryDelay, and maxRetryTime use milliseconds.
- Retry policy can honor Retry-After from the server.
- bufferLimit caps the retry buffer; when full, the oldest points may be discarded.
- captureBackpressureData defaults to false; enabling it retains extra Line Protocol data for events, incurring memory and CPU overhead.
- Default BackpressureStrategy is DROP_OLDEST.

---

## 4. Integrating WriteApi into the Spring Bean Lifecycle

### 4.1. Declaring the WriteApi Bean

Example using an auto-configured InfluxDBClient bean:

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApi;
import com.influxdb.client.WriteOptions;
import com.influxdb.client.write.events.BackpressureEvent;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import com.influxdb.client.write.events.WriteSuccessEvent;
import io.reactivex.rxjava3.core.BackpressureOverflowStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InfluxWriteConfiguration {

    @Bean(destroyMethod = "close")
    public WriteApi influxWriteApi(
            InfluxDBClient influxDBClient,
            InfluxWriteMonitor monitor) {

        WriteOptions options = WriteOptions.builder()
            .batchSize(1000)
            .flushInterval(1000)
            .retryInterval(5000)
            .maxRetries(5)
            .maxRetryDelay(125000)
            .maxRetryTime(180000)
            .bufferLimit(10000)
            .captureBackpressureData(true)
            .backpressureStrategy(BackpressureOverflowStrategy.DROP_OLDEST)
            .build();

        WriteApi writeApi = influxDBClient.makeWriteApi(options);

        writeApi.listenEvents(
            WriteSuccessEvent.class,
            event -> monitor.onSuccess(event)
        );

        writeApi.listenEvents(
            BackpressureEvent.class,
            event -> monitor.onBackpressure(event)
        );

        writeApi.listenEvents(
            WriteRetriableErrorEvent.class,
            event -> monitor.onRetriableError(event)
        );

        writeApi.listenEvents(
            WriteErrorEvent.class,
            event -> monitor.onWriteError(event)
        );

        return writeApi;
    }
}
~~~

Spring calls WriteApi's `close()` when the bean is destroyed. Because WriteApi is created from the InfluxDBClient bean, Spring tracks the dependency relationship and destroys dependent beans before the beans they depend on. Therefore, WriteApi closes before the client.

If defining the InfluxDBClient bean manually, also let Spring close it via destroy method close. Never call `client.close()` from multiple different components.

### 4.2. Stopping Producers Before Flushing

A data writing service must stop accepting new writes before flushing. Example:

~~~java
import com.influxdb.client.WriteApi;
import com.influxdb.client.write.Point;
import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class MetricsPublisher {

    private final WriteApi writeApi;
    private final InfluxWriteMonitor monitor;
    private final Object lifecycleLock = new Object();
    private final Logger log = LoggerFactory.getLogger(MetricsPublisher.class);

    private boolean accepting = true;

    public MetricsPublisher(
            WriteApi writeApi,
            InfluxWriteMonitor monitor) {
        this.writeApi = writeApi;
        this.monitor = monitor;
    }

    public void publish(Point point) {
        synchronized (lifecycleLock) {
            if (!accepting) {
                throw new IllegalStateException(
                    "Application is shutting down"
                );
            }

            monitor.recordSubmitted(1);

            try {
                writeApi.writePoint(point);
            } catch (RuntimeException ex) {
                monitor.recordEnqueueRejected(1);
                throw ex;
            }
        }
    }

    @PreDestroy
    public void stopAndFlush() {
        synchronized (lifecycleLock) {
            accepting = false;

            try {
                writeApi.flush();
            } catch (RuntimeException ex) {
                // Log and signal that shutdown could not flush.
                // WriteApi is still closed by Spring after this bean's lifecycle.
                log.error("InfluxDB flush failed during shutdown", ex);
            }
        }
    }
}
~~~

The example uses a shared lock so no producer enqueues concurrently with the start of flush. In high-throughput applications, you can replace the lock with admission control or SmartLifecycle, yet you must still guarantee:
- Stop schedulers/consumers from accepting new work.
- Wait for in-flight producers to complete.
- Flush afterward.
- Let Spring close WriteApi and InfluxDBClient in order.

Because MetricsPublisher depends on WriteApi, Spring destroys MetricsPublisher before WriteApi. The publisher's @PreDestroy can therefore invoke flush while WriteApi is still active.

With Spring Boot 3/4, use jakarta.annotation.PreDestroy. Legacy Spring Boot 2 applications may use javax.annotation.PreDestroy depending on the platform.

### 4.3. Do Not Flush Too Early

If producers are @Scheduled, @Async, message listeners, or separate executors, calling flush in a single bean is not enough if producers can still enqueue afterward.

The shutdown workflow should:
1. Stop scheduled job creation.
2. Stop receiving new messages/requests.
3. Wait for running tasks to finish within allowed timeouts.
4. Close the MetricsPublisher admission gate.
5. Flush.
6. Close WriteApi and client.

Enabling graceful shutdown on the web server only controls stopping intake and finishing HTTP requests. It does not automatically ensure WriteApi has flushed.

---

## 5. Monitoring Write Events

WriteApi emits four key event types:

| Event | Meaning | Accessible Information |
| --- | --- | --- |
| WriteSuccessEvent | Server returned a successful response for a batch | Successfully written Line Protocol, bucket, organization, precision |
| BackpressureEvent | Client applied backpressure | Reason and affected Line Protocol list if capture is enabled |
| WriteRetriableErrorEvent | Write encountered a retriable error | Throwable and retry interval |
| WriteErrorEvent | Write encountered an error | Throwable |

These events distinguish:
- Points confirmed by the server.
- Client retries in progress.
- Buffer experiencing backpressure.
- Write failures needing investigation.

### 5.1. Counting Points from WriteSuccessEvent

WriteSuccessEvent exposes getLineProtocol(). You can count records by counting non-blank lines:

~~~java
private static long countLineProtocolPoints(String lineProtocol) {
    if (lineProtocol == null || lineProtocol.isBlank()) {
        return 0;
    }

    return Arrays.stream(lineProtocol.split("\\R"))
        .filter(line -> !line.isBlank())
        .count();
}
~~~

Example event listener:

~~~java
public void onSuccess(WriteSuccessEvent event) {
    long confirmedPoints = countLineProtocolPoints(
        event.getLineProtocol()
    );

    confirmed.add(confirmedPoints);
}
~~~

One event can represent many points because the client sends batches. Never count each event as one point; count the records in Line Protocol.

### 5.2. Tracking Retries

~~~java
public void onRetriableError(WriteRetriableErrorEvent event) {
    retryEvents.increment();

    log.warn(
        "InfluxDB write will retry after {} ms",
        event.getRetryInterval(),
        event.getThrowable()
    );
}
~~~

The event indicates a retriable error and the expected wait delay. It does not include the list of points in the batch. Do not add retry events to pending point counts; this counts retry attempts, not points.

### 5.3. Tracking Terminal Write Errors

~~~java
public void onWriteError(WriteErrorEvent event) {
    writeErrors.increment();
    log.error("InfluxDB write failed", event.getThrowable());
}
~~~

WriteErrorEvent provides the Throwable without carrying the batch's point list. Therefore, from this event alone you cannot know the exact number of failed points.

When an error occurs, record:
- Exception type and HTTP status if available.
- Timestamp.
- Database/bucket and originating pipeline.
- Current estimated unconfirmed point count.
- Batch ID or event ID if the application maintains a separate outbox.

Never log tokens or full sensitive payloads.

### 5.4. Monitoring Backpressure and Dropped Points

When enabled:

~~~java
.captureBackpressureData(true)
~~~

BackpressureEvent can contain affected Line Protocol lines via getDroppedLineProtocol().

Example:

~~~java
public void onBackpressure(BackpressureEvent event) {
    backpressureEvents.increment();

    List<String> affected = event.getDroppedLineProtocol();

    if (affected != null && !affected.isEmpty()) {
        droppedPoints.add(affected.size());
        log.error(
            "InfluxDB backpressure affected {} points, reason={}",
            affected.size(),
            event.getReason()
        );
    }
}
~~~

Meaning depends on strategy:
- DROP_OLDEST: older points were evicted from the buffer.
- DROP_LATEST: newly added points were discarded.

The event list reports data affected at the moment of backpressure, not an API reading total current queue depth.

---

## 6. Monitoring Unsent Point Counts

### 6.1. The SDK Does Not Expose Exact Queue Depth

WriteApi exposes flush(), close(), and event listeners; it does not provide a general getter to read how many points are currently sitting in the batch buffer or retry buffer.

Therefore, never write a metric named pending_exact by guessing from batchSize, bufferLimit, or retry counts.

Monitoring can be divided into two levels:

| Tracking Method | Accuracy | When to Use |
| --- | --- | --- |
| Count submitted and WriteSuccessEvent | Estimates unconfirmed count | Operational monitoring and backlog alerts |
| Also count dropped points via BackpressureEvent | Better estimate when capture is enabled | Detecting point loss from buffer overflow |
| Application-managed durable outbox | Exact pending state at the application layer | When audit, replay, and independence from internal SDK queues are needed |

### 6.2. Pending Estimate Formula

An estimated metric can be calculated as:

~~~text
pending_estimate =
    submitted_points
    - confirmed_points
    - dropped_points
~~~

Where:
- submitted_points increments when the application successfully enqueues a point into WriteApi.
- confirmed_points increments by the record count in WriteSuccessEvent.
- dropped_points increments by the evicted record count reported by BackpressureEvent.

This formula is strictly an estimate:
- WriteErrorEvent does not carry the failed batch's point count.
- WriteRetriableErrorEvent does not carry the retrying point count.
- If captureBackpressureData is off, events carry no payload to count affected points.
- A request may have been committed on the server while the response was lost.
- When the application restarts, in-memory LongAdders are lost.

Name the metric pending_estimate or unconfirmed_points_estimate so no one mistakes it for an exact queue depth.

### 6.3. Monitor Example Using LongAdder and Micrometer

~~~java
import com.influxdb.client.write.events.BackpressureEvent;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import com.influxdb.client.write.events.WriteSuccessEvent;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.LongAdder;

@Component
public class InfluxWriteMonitor {

    private static final Logger log = LoggerFactory.getLogger(InfluxWriteMonitor.class);

    private final LongAdder submitted = new LongAdder();
    private final LongAdder confirmed = new LongAdder();
    private final LongAdder dropped = new LongAdder();

    private final Counter retryEvents;
    private final Counter writeErrors;
    private final Counter backpressureEvents;
    private final Counter enqueueRejected;

    public InfluxWriteMonitor(MeterRegistry registry) {
        retryEvents = Counter.builder("influx.write.retry.events")
            .register(registry);

        writeErrors = Counter.builder("influx.write.errors")
            .register(registry);

        backpressureEvents = Counter.builder("influx.write.backpressure.events")
            .register(registry);

        enqueueRejected = Counter.builder("influx.write.enqueue.rejected")
            .register(registry);

        Gauge.builder(
            "influx.write.points.pending.estimate",
            this,
            InfluxWriteMonitor::pendingEstimate
        ).register(registry);

        Gauge.builder(
            "influx.write.points.submitted",
            submitted,
            LongAdder::doubleValue
        ).register(registry);

        Gauge.builder(
            "influx.write.points.confirmed",
            confirmed,
            LongAdder::doubleValue
        ).register(registry);

        Gauge.builder(
            "influx.write.points.dropped",
            dropped,
            LongAdder::doubleValue
        ).register(registry);
    }

    public void recordSubmitted(long count) {
        submitted.add(count);
    }

    public void recordEnqueueRejected(long count) {
        submitted.add(-count);
        enqueueRejected.increment(count);
    }

    public void onSuccess(WriteSuccessEvent event) {
        confirmed.add(
            countLineProtocolPoints(event.getLineProtocol())
        );
    }

    public void onBackpressure(BackpressureEvent event) {
        backpressureEvents.increment();

        List<String> affected = event.getDroppedLineProtocol();
        if (affected != null) {
            dropped.add(affected.size());
        }
    }

    public void onRetriableError(WriteRetriableErrorEvent event) {
        retryEvents.increment();
    }

    public void onWriteError(WriteErrorEvent event) {
        writeErrors.increment();
    }

    public long pendingEstimate() {
        return Math.max(
            0,
            submitted.sum() - confirmed.sum() - dropped.sum()
        );
    }

    private static long countLineProtocolPoints(String lineProtocol) {
        if (lineProtocol == null || lineProtocol.isBlank()) {
            return 0;
        }

        return Arrays.stream(lineProtocol.split("\\R"))
            .filter(line -> !line.isBlank())
            .count();
    }
}
~~~

This example illustrates process-local metrics. When running multiple Spring Boot replicas, each replica maintains its own gauges. For fleet-wide dashboards, use instance/pod labels and aggregate in Prometheus or your metrics backend; never mistakenly sum identically named gauges across replicas without grouping/labeling.

### 6.4. How to Read the Metrics

| Metric | Interpretation |
| --- | --- |
| influx.write.points.submitted | Total points enqueued by the application |
| influx.write.points.confirmed | Total points with success responses |
| influx.write.points.dropped | Points reported as affected/dropped by backpressure |
| influx.write.points.pending.estimate | Unconfirmed points per the estimation formula |
| influx.write.retry.events | Retry event count |
| influx.write.errors | Write error event count |
| influx.write.backpressure.events | Times the buffer experienced backpressure |
| influx.write.enqueue.rejected | Points rejected at enqueue time in the application layer |

Alert when pending estimate rises steadily, retries climb, backpressure appears, or confirmed rate trails submitted rate over a sustained interval.

---

## 7. When Is an Exact Pending Count Required?

If the system must know precisely which points remain unconfirmed, do not rely on WriteApi's internal buffers. Use an application-owned durable outbox.

### 7.1. Outbox Model

Each batch can store:
- batch_id.
- created_at.
- point_count.
- payload or payload reference.
- status: PENDING, IN_FLIGHT, CONFIRMED, RETRY, or FAILED.
- attempt_count.
- last_error.
- next_attempt_at.

Pending count is queried from state:

~~~sql
SELECT SUM(point_count)
FROM influx_write_outbox
WHERE status IN ('PENDING', 'IN_FLIGHT', 'RETRY');
~~~

The SQL above illustrates querying the outbox-management database, not a query run against InfluxDB.

### 7.2. Batch Write Worker

With an outbox, a worker can use WriteApiBlocking to know which requests succeed before updating status:

~~~java
while (running) {
    OutboxBatch batch = outbox.claimNextBatch();

    if (batch == null) {
        continue;
    }

    try {
        blockingWriteApi.writeRecords(
            WritePrecision.NS,
            batch.getLineProtocolRecords()
        );

        outbox.markConfirmed(batch.getId());
    } catch (Exception ex) {
        outbox.scheduleRetry(
            batch.getId(),
            ex.getMessage()
        );
    }
}
~~~

On shutdown:
1. Stop claiming new batches.
2. Wait for the in-flight batch to finish within allowed timeouts.
3. Leave unconfirmed batches in PENDING/RETRY status.
4. Close the blocking client.
5. When the application restarts, the worker resumes reading the outbox.

Synchronous writes tell the application whether a request succeeded or failed, yet network timeouts can still happen after the server committed. Use stable timestamps and point identities for safer retries; if business rules require application-level exactly-once, design dedicated deduplication and reconciliation.

### 7.3. Combining an Outbox with Async WriteApi

One option keeps the outbox as the source of truth while WriteApi serves as transport:
- Assign an ID to each batch.
- Persist payloads durably before enqueueing.
- Mark CONFIRMED only when a success event can be reconciled to its batch.
- When an event cannot be reconciled definitively, keep the batch in a state needing reconciliation.
- Never delete payloads merely because `writeApi.writePoint()` returned.

WriteSuccessEvent contains the succeeded Line Protocol but does not carry an application-defined batch ID. If exact correlation is required, embed payload/event identities or use the blocking API per batch.

---

## 8. Buffers, Retries, and Data Loss Risks

### 8.1. Batch Buffer vs. Retry Buffer

Do not conflate the two concepts:

- Batch buffer collects points prior to the next send triggered by batchSize/flushInterval.
- Retry buffer retains points/batches from failed writes for retry attempts.

bufferLimit caps the number of points in the retry buffer. When full, the oldest points may be discarded. Backpressure strategy controls behavior when downstream cannot keep up with upstream.

### 8.2. DROP_OLDEST and DROP_LATEST

| Strategy | Behavior | Appropriate When |
| --- | --- | --- |
| DROP_OLDEST | Discards old points to make room for new ones | Newer data has higher operational value than stale data |
| DROP_LATEST | Discards newly added points | Preserving the older backlog to drain first is preferred |
| ERROR | Emits an error on buffer overflow | Application wants to handle overflow explicitly as a failure |

Do not accept DROP_OLDEST merely because it is the default. For telemetry requiring complete retention, any drop must trigger alerts and replay from a durable source.

### 8.3. Bounded Retry Policy

The v2 client's retry policy includes:
- retryInterval.
- maxRetries.
- maxRetryDelay.
- maxRetryTime.
- exponentialBase.
- Server-supplied Retry-After.

Never increase maxRetries indefinitely. Long retries build up backlogs, hold memory, and prevent shutdown from finishing within the termination grace period.

### 8.4. When Not to Retry

Do not retry endlessly on:
- Invalid or insufficient-permission tokens.
- Nonexistent bucket/org.
- Malformed Line Protocol.
- Field type conflicts.
- Invalid requests.
- Misconfigured certificates/TLS.

These errors require fixing configuration or payloads. Retries belong strictly to transient failures and must be bounded.

---

## 9. Shutdown in Spring Boot and Containers

### 9.1. SIGTERM and Termination Grace Period

In container environments, the platform typically sends SIGTERM before forcing process termination. If shutdown exceeds the deadline, the process receives SIGKILL and loses any chance to flush.

Configure the termination grace period long enough to:
- Halt producers.
- Flush batches.
- Finish in-flight requests.
- Close WriteApi/client.

Never allow flush to block indefinitely. If the deadline expires, log the unconfirmed count and rely on a durable outbox if present.

### 9.2. Spring Graceful Shutdown Does Not Replace WriteApi Flush

Configuring server.shutdown=graceful stops the web server from taking new requests and drains active requests per Spring Boot policy. It does not automatically invoke `WriteApi.flush()` unless the application wires lifecycle hooks.

Therefore, test both:
- Active HTTP requests producing metrics during shutdown.
- Background schedulers/message consumers sending points.
- WriteApi holding buffered batches or retries.
- InfluxDBClient closing after WriteApi.

### 9.3. Avoid Duplicate Manual Shutdown Hooks

When Spring already manages the bean lifecycle, do not register an additional `Runtime.getRuntime().addShutdownHook()` to close the same WriteApi/client again. Closing twice causes unpredictable errors and obscures shutdown order.

Prefer:
- `@Bean(destroyMethod = "close")` for AutoCloseable resources.
- `@PreDestroy` for stopping intake and flushing.
- `SmartLifecycle` when coordinating shutdown phases across multiple producers/consumers.
- A durable outbox when recovery after abrupt process termination is required.

---

## 10. Differences Across Client Generations

### 10.1. InfluxDB 2 Java Client

The v2 client provides:
- Asynchronous WriteApi.
- makeWriteApi() to create writers.
- flush() and close().
- WriteSuccessEvent, BackpressureEvent, WriteRetriableErrorEvent, WriteErrorEvent.
- WriteOptions to configure batch/retry/backpressure.

This is the API used in this lesson's Spring Boot examples.

### 10.2. InfluxDB 1 Java Client

The v1 client provides a batch API:

~~~java
influxDB.enableBatch(
    BatchOptions.DEFAULTS
        .actions(1000)
        .flushDuration(1000)
        .exceptionHandler((failedPoints, error) -> {
            log.error(
                "InfluxDB batch failed with {} points",
                StreamSupport.stream(failedPoints.spliterator(), false).count(),
                error
            );
        })
);

~~~

When stopping, call disableBatch() or close() per your chosen lifecycle to stop batch processing and release resources.

The v1 client documentation notes that BatchOptions.DEFAULTS creates a non-daemon thread pool; this thread pool can prevent the JVM from starting shutdown and stop shutdown hooks from executing. Consult the thread factory/daemon thread documentation for your exact client version if using the v1 batch API. Do not assume v1 lifecycle behavior matches v2 WriteApi.

### 10.3. InfluxDB 3 Java Client

The v3 client uses separate packages and APIs and does not have the v2 client's WriteApi event model. The v3 client supports direct writes and should be closed via try-with-resources or a Spring bean destroy method close.

If a v3 application needs a batch queue:
- Manage the queue at the application layer.
- Track submitted/confirmed counts inside a wrapper.
- Use an outbox if exact pending counts are required.
- Stop producers, drain the queue, and close the client according to lifecycle.

---

## 11. Testing Flush and Pending Counts

Shutdown tests should verify server outcomes, not merely that a close method ran.

### 11.1. Testing Batches Smaller Than batchSize

1. Configure batchSize larger than the number of points to send.
2. Send a small number of points.
3. Call flush.
4. Query InfluxDB to confirm the points appeared.
5. Close WriteApi and client.

Goal: prove flush sends pending batches without waiting for batchSize.

### 11.2. Testing Shutdown While Producers Are Running

1. Start a producer continuously sending points.
2. Send SIGTERM to the application.
3. Verify producers stop accepting new work.
4. Verify flush ran before close.
5. Query the server to compare submitted and confirmed counts.
6. Check logs to confirm no write requests execute after the client closed.

### 11.3. Testing Retries and Backpressure

In a test environment:
- Pause the server or break network connectivity.
- Send enough points to form batches.
- Observe WriteRetriableErrorEvent.
- Restore the server and verify WriteSuccessEvent.
- Generate load exceeding processing capacity to trigger BackpressureEvent.
- Enable captureBackpressureData and confirm the dropped metric increments when points are evicted.
- Set a low bufferLimit to test retry buffer saturation behavior.

Never simulate errors by disabling TLS validation or using real production tokens in test environments.

### 11.4. Testing Forced Process Termination

Send SIGKILL or `kill -9` in a test environment to simulate missing shutdown hooks. Verify:
- Which points reached the server.
- Which points existed only in RAM.
- Whether the outbox still holds unconfirmed batches.
- Whether restarting the application replays the remaining data.

Without a durable queue, data residing only in RAM when the process is killed can be lost. `@PreDestroy` cannot guarantee execution on SIGKILL, power loss, or node crashes.

---

## 12. Common Incidents

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Points lost during deployments | WriteApi was not flushed before closing | Stop producers, flush, then close |
| JVM refuses to exit | Batch writer thread pool still active | Close WriteApi/client; on v1 check non-daemon threads |
| Flush ran yet pending estimate stays high | Batches still retrying or success events delayed | Check retry/error events and wait times |
| Pending estimate grows endlessly | WriteError lacks payload for reconciliation; missing success events or buffer drops | Reconcile with outbox and server |
| Backpressure appears | Producer faster than consumer or server overloaded | Scale capacity deliberately, tune batches, reduce ingest, or add durable queue |
| Dropped points increase | Buffer overflow and drop strategy | Alert, inspect bufferLimit and backpressureStrategy |
| Retries climb continuously | Server 429/5xx or unstable network | Check Retry-After, server load, network, and retry budgets |
| Duplicate points after restart | Outbox replayed after server committed yet response was lost | Use stable point identity and dedup/reconciliation |
| Client closed while producer calls write | Producers not stopped before writer | Close admission gate and stop executors before flush |
| Spring Boot stops without flushing | Enabled only server.shutdown=graceful | Add @PreDestroy or SmartLifecycle for WriteApi |
| Double close causes errors | Multiple beans own and close the same client | Establish one lifecycle owner and enforce dependency order |

---

## 13. Hands-On Exercise: Flushing and Tracking Pending Points

Assume a Spring Boot 4 application using InfluxDB 2 Java client 8.x:
- Client is auto-configured by Spring.
- A service sends CPU metrics through WriteApi.
- Batch size is 500 points.
- Flush interval is 1 second.
- Maximum retries is 5.
- Monitoring needs submitted, confirmed, retry, and dropped counts.

### Step 1 — Create Singleton WriteApi

Declare a WriteApi bean with destroyMethod close. Never create writers per request.

### Step 2 — Register Event Listeners

Track:
- WriteSuccessEvent to count server-confirmed points.
- WriteRetriableErrorEvent to count retries.
- WriteErrorEvent to record failures.
- BackpressureEvent to count affected/dropped points.

Enable captureBackpressureData when counting affected payloads is needed and its extra overhead is acceptable.

### Step 3 — Increment Submitted Counter

When a producer successfully enqueues a point, increment the submitted counter. If the enqueue call throws synchronously, roll back the counter or record a rejected counter.

### Step 4 — Create Pending Estimate Gauge

Compute `submitted - confirmed - dropped`. Name it as an estimate because the SDK does not expose exact queue depth and error events carry no point counts.

### Step 5 — Stop Producers

When the Spring context closes:
- Stop accepting point-producing requests.
- Stop scheduled producers.
- Wait for running tasks.
- Close the admission gate.

### Step 6 — Flush and Close

`@PreDestroy` invokes flush. Then Spring invokes destroyMethod close on WriteApi; InfluxDBClient closes after the writer per dependency order.

### Step 7 — Verify

- Compare submitted and confirmed counts.
- Inspect dropped and write error counts.
- Query data in InfluxDB.
- If exact pending counts are required, adopt an outbox and reconcile batch statuses.

### Completion Criteria

- [ ] Understands WriteApi is an asynchronous singleton.
- [ ] Distinguishes flush(), close(), and InfluxDBClient.close().
- [ ] Declares WriteApi as a Spring bean with a destroy method.
- [ ] Stops producers before flushing.
- [ ] Registers all four write events.
- [ ] Counts points from Line Protocol inside WriteSuccessEvent.
- [ ] Enables captureBackpressureData when affected point counts are needed.
- [ ] Distinguishes retry buffer from batch buffer.
- [ ] Knows the SDK does not expose exact queue depth.
- [ ] Uses pending estimate with an accurate metric name.
- [ ] Uses a durable outbox when exact unsent counts and replay are required.
- [ ] Tests SIGTERM, flush, and forced process termination.
- [ ] Closes clients in the proper order.

---

## 14. Production Checklist

### Spring Lifecycle

- [ ] InfluxDBClient is a shared bean.
- [ ] WriteApi is created exactly once.
- [ ] WriteApi has destroyMethod close.
- [ ] Producers stop taking new work before flushing.
- [ ] No component continues writing after the shutdown gate closes.
- [ ] WriteApi closes before InfluxDBClient.
- [ ] No duplicate manual shutdown hooks exist.
- [ ] Container termination grace period is sufficiently long.

### Monitoring

- [ ] Submitted counter exists.
- [ ] Confirmed counter exists from WriteSuccessEvent.
- [ ] Retry counter exists.
- [ ] Write error counter exists.
- [ ] Backpressure event and dropped point counters exist.
- [ ] Pending estimate is clearly labeled as an estimate.
- [ ] Alerts trigger on growing backlogs or low confirmed rates.
- [ ] Logs capture batches, buckets, errors, and shutdown timestamps.

### Data Reliability

- [ ] batchSize and flushInterval match ingest rates.
- [ ] Retry policy bounds maxRetries and maxRetryTime.
- [ ] bufferLimit is sized for RAM and acceptable backlog.
- [ ] Drop strategy is chosen intentionally.
- [ ] Durable outbox exists if data cannot be lost.
- [ ] Replay and reconciliation procedures exist after restarts.
- [ ] Point identities are stable to reduce duplicate risk on retries.

**Remember:** Spring Boot must stop producers, flush WriteApi, and close the writer and client in the right order. WriteSuccessEvent confirms data received a successful server response; BackpressureEvent identifies affected points under buffer overload. The SDK does not expose exact in-queue point counts, so pending estimates serve operational monitoring only. When you must know precisely which points remain unsent and replay after failures, store state in an application-owned durable outbox.

## Official Reference Documentation

1. [InfluxDB 2 Java Client — Spring integration README](https://github.com/influxdata/influxdb-client-java/blob/master/spring/README.md) — auto-configuration, InfluxDBClient bean, properties, and Spring Boot compatibility.
2. [InfluxDB 2 Java Client — WriteApi API](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html) — singleton async writer, flush, close, and event listeners.
3. [InfluxDB 2 Java Client — WriteOptions.Builder](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.Builder.html) — batchSize, flushInterval, retries, bufferLimit, and backpressure capture.
4. [InfluxDB 2 Java Client — WriteSuccessEvent](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteSuccessEvent.html) — server-confirmed Line Protocol.
5. [InfluxDB 2 Java Client — BackpressureEvent](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/BackpressureEvent.html) — reason and affected Line Protocol list.
6. [InfluxDB 2 Java Client — WriteRetriableErrorEvent](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteRetriableErrorEvent.html) — exception and retry interval.
7. [InfluxDB 2 Java Client — WriteErrorEvent](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/events/WriteErrorEvent.html) — write failure and Throwable.
8. [InfluxDB 2 Java Client — InfluxDBClient interface](https://github.com/influxdata/influxdb-client-java/blob/master/client/src/main/java/com/influxdb/client/InfluxDBClient.java) — makeWriteApi(), WriteApiBlocking, and close().
9. [InfluxDB 1 Java Client — Manual](https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md) — batch buffer, retries, thread factory, and closing client on JVM termination.
10. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/) — v3 client and differences in write/close compared to v2 WriteApi.
11. [Spring Framework — Customizing the Nature of a Bean](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html) — destroyMethod, @PreDestroy, SmartLifecycle, and destruction order of dependent beans.
