# Asynchronous send, Future, and Callbacks

## Learning Objectives

The Kafka Java Producer is designed to send records asynchronously. When calling `send()`, the application hands the record to the producer's pipeline; a background thread batches records, sends requests to brokers, and receives results. The application can obtain the outcome via `Future<RecordMetadata>` or register a callback to be notified upon success or failure. Calling `get()` immediately after every `send()` blocks the application thread waiting for each record before sending the next. While easy to reason about, this pattern typically reduces batching and throughput.

After this lesson, you will be able to:

- Describe the main steps that occur after calling `KafkaProducer.send()`.
- Distinguish the time `send()` returns from the time the broker acknowledges the record.
- Use `Future<RecordMetadata>` when waiting for results and callbacks to handle results asynchronously.
- Distinguish errors occurring immediately inside `send()` from errors reported later via Future/callback.
- Read `RecordMetadata` to retrieve topic, partition, offset, and timestamp.
- Use `flush()` and `close()` properly without sacrificing batching benefits.
- Design short callbacks and handle backpressure and retries appropriately.

## 1. What does asynchronous sending mean?

### 1.1. `send()` does not wait for broker acknowledgement

With the Kafka Java client, the call:

```java
Future<RecordMetadata> future = producer.send(record);
```

typically returns immediately once the record has been accepted into the producer's internal send pipeline. The broker may not have received the request, appended the record, or sent a response when `send()` returns.

The producer uses internal components such as:

- **Serializer:** converts keys and values into bytes.
- **Partitioner:** chooses a partition if the application does not specify one directly.
- **Record accumulator:** groups records into batches per partition.
- **Sender thread:** drains ready batches, sends Produce requests, and processes broker responses.
- **Callback/Future:** delivers the send result back to the application.

High-level flow:

```text
Application thread
       |
       | send(record)
       v
Serialize key/value
       |
       v
Choose partition
       |
       v
Record accumulator (batch by partition)
       |
       | return Future
       v
Application continues

Background Sender thread
       |
       v
Send Produce request to broker
       |
       v
Broker append and respond
       |
       v
Complete Future / invoke callback
```

Thus, `send()` returning does not mean the record was successfully written. The final outcome must be checked via the Future or callback if the application requires confirmation.

### 1.2. Asynchronous does not mean `send()` never blocks

`send()` may still block before returning in certain situations, for example:

- The producer lacks metadata for the topic/partition and must wait for metadata retrieval.
- The record accumulator lacks sufficient buffer memory and must wait for buffer space to be freed.
- A serializer or interceptor performs slow work directly on the thread calling `send()`.

Time spent waiting for metadata or buffer space is bounded by `max.block.ms`. If that limit is exceeded, `send()` can throw an exception immediately. Therefore, avoid calling `send()` on a thread requiring instant response if serializers/interceptors or buffer pressure may cause long waits.

`max.block.ms` is not the maximum time the broker is allowed to process a record after the request is sent. Sending and retrying after enqueueing are governed by other timeouts, including `delivery.timeout.ms` and `request.timeout.ms`.

## 2. Creating a Producer and sending the first record

The following example uses String serializers and sends an event to the `orders` topic:

```java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;

Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("key.serializer", "org.apache.kafka.common.serialization.StringSerializer");
props.put("value.serializer", "org.apache.kafka.common.serialization.StringSerializer");

try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
    ProducerRecord<String, String> record = new ProducerRecord<>(
        "orders",
        "ORD-101",
        "{\"eventType\":\"OrderCreated\",\"orderId\":\"ORD-101\"}"
    );

    producer.send(record);
}
```

This minimal example does not read the Future result. When `close()` runs, the producer attempts to complete previously sent records according to producer close behavior. In real applications, use a Future or callback whenever you need to observe per-record outcomes.

`KafkaProducer` is thread-safe and can be shared across multiple application threads. Typically, create one shared producer per service rather than creating a new producer per record; each producer maintains its own buffer, sender thread, and connections, so creating too many producers increases resource overhead.

## 3. Receiving results with `Future<RecordMetadata>`

### 3.1. `Future.get()` waits for the result

`send()` returns `Future<RecordMetadata>`. When confirmation is required, the application can call `get()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

import org.apache.kafka.clients.producer.RecordMetadata;

Future<RecordMetadata> future = producer.send(record);

try {
    RecordMetadata metadata = future.get();
    System.out.printf(
        "topic=%s partition=%d offset=%d%n",
        metadata.topic(),
        metadata.partition(),
        metadata.offset()
    );
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting for Kafka send was interrupted", ex);
} catch (ExecutionException ex) {
    throw new IllegalStateException("Kafka send failed", ex.getCause());
}
```

`get()` is a blocking operation: the calling thread pauses until the producer completes the send or reports an error. Calling `get()` right after every `send()` makes sending nearly sequential and reduces batching opportunities.

### 3.2. Using a timeout when waiting

`get()` with no arguments can wait a long time until the producer succeeds or fails. You can use `get(timeout, unit)` to bound how long the application thread waits:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    RecordMetadata metadata = future.get(2, TimeUnit.SECONDS);
    System.out.println("offset=" + metadata.offset());
} catch (TimeoutException ex) {
    // Result not available within 2 seconds; Future may still be in progress.
    System.err.println("Send result is not available yet");
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
} catch (ExecutionException ex) {
    System.err.println("Send failed: " + ex.getCause());
}
```

A `TimeoutException` from `Future.get(timeout, ...)` only means the application thread timed out waiting. It does not cancel the request, does not prove the broker rejected the record, and does not prove the record was not written. Immediately resending without idempotency or event ID/deduplication can produce duplicates.

### 3.3. When should you use a Future?

A Future is suitable when:

- A background task can wait for the result without blocking a critical request thread.
- You need to join the send result with a subsequent processing step.
- You need to wait for a group of sends to complete at the end of a batch job.
- You want exception-based error handling in a sequential control flow.

A Future is not suitable if the application calls `get()` immediately after every `send()` in a high-throughput loop. In that case, callbacks—or collecting Futures and waiting after sending a batch of records—are more effective.

## 4. Receiving results with a callback

### 4.1. Callbacks run when sending completes

A callback lets the application register an action to run when the producer obtains the send result:

```java
import org.apache.kafka.clients.producer.Callback;
import org.apache.kafka.clients.producer.RecordMetadata;

producer.send(record, new Callback() {
    @Override
    public void onCompletion(RecordMetadata metadata, Exception exception) {
        if (exception != null) {
            System.err.println("Send failed: " + exception.getMessage());
            return;
        }

        System.out.printf(
            "Sent to topic=%s partition=%d offset=%d%n",
            metadata.topic(),
            metadata.partition(),
            metadata.offset()
        );
    }
});
```

The callback receives two arguments:

- `metadata`: record details upon successful send; typically `null` on failure.
- `exception`: exception if the send failed; `null` on success.

Do not assume the callback always has metadata or always runs immediately after `send()` returns. It is invoked only when the corresponding send finishes according to the producer's mechanics.

### 4.2. Lambda callbacks

Because `Callback` is a functional interface, it can be written concisely:

```java
producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        handleSendFailure(record, exception);
    } else {
        recordSendSuccess(metadata);
    }
});
```

`handleSendFailure` and `recordSendSuccess` represent application-defined logic. Keep them fast and avoid slow I/O or waiting on another Future inside the callback.

### 4.3. Which thread executes the callback?

Callbacks typically run on the producer's I/O thread when request results are processed. Thus, the callback is part of the producer's background processing path. If a callback takes too long, it can delay response handling and other callbacks.

Avoid doing the following directly inside a callback:

- Calling slow HTTP services or synchronous database queries.
- Calling `future.get()` to wait on another send.
- Calling `flush()` or `close()` on the producer itself.
- Running CPU-intensive work or waiting on locks held by other threads.

If heavy work is needed, offload it to a separate executor with a bounded queue. Design backpressure for that executor; an unbounded queue can exhaust heap memory when the callback rate exceeds processing throughput.

### 4.4. Callback ordering

The producer guarantees that callbacks for records sent to the same partition are invoked in the order the records were sent. There is no cross-partition callback ordering guarantee because different partitions may be processed in parallel.

If a callback dispatches work to a thread pool, task completion order inside the pool can still differ from the original callback order. If business logic requires ordering per key or partition, the executor must preserve sequential execution for that scope, or the application must verify order via sequence numbers/versions.

## 5. Distinguishing synchronous and asynchronous errors

A send error can occur at two different times.

### 5.1. Errors occurring immediately in `send()`

Some errors can be thrown directly from the `send()` call before a Future is returned. Examples:

- The serializer fails to serialize the key or value.
- An interceptor throws an exception.
- Metadata cannot be fetched within `max.block.ms`.
- Buffer memory is not freed in time within `max.block.ms`.
- Invalid producer arguments or state (e.g., producer closed).

Therefore, if the application must catch all errors, wrap `send()` in `try/catch` in addition to handling Future/callback errors.

```java
try {
    producer.send(record, (metadata, exception) -> {
        if (exception != null) {
            handleSendFailure(record, exception);
        } else {
            recordSendSuccess(metadata);
        }
    });
} catch (RuntimeException ex) {
    // Synchronous error while preparing/enqueueing the record in the producer.
    handleImmediateSendFailure(record, ex);
}
```

Specific exception names and classes depend on the root cause and client version. Do not catch only a narrow exception class if the application needs to handle all runtime errors that can arise during `send()`.

### 5.2. Errors reported after the request is sent

Errors such as timeouts, broker errors, authorization errors, or network errors may be detected after the record has entered the producer. The producer can automatically retry retriable errors according to its configuration. If sending ultimately fails, the error is returned through the callback or Future.

With a Future, send errors are typically wrapped in `ExecutionException`; the underlying cause is in `getCause()`. With a callback, the exception is passed directly in the `exception` parameter.

### 5.3. Classifying errors before application-level retry

The producer already has built-in retry logic. If a callback receives a final failure and the application retries manually, determine whether the error is recoverable:

| Error Category | Handling Approach |
|---|---|
| Transient network or broker unavailable errors | May retry with backoff if within the time budget |
| Timeout with uncertain outcome | Requires idempotency/event ID to handle the chance the record was already written |
| Serialization error | Fix the data or schema; retrying the same payload usually will not help |
| Authentication/authorization | Fix credentials or ACLs; do not continuously retry like a transient error |
| Invalid topic/partition | Verify provisioning and metadata; fix configuration before resending |
| Producer buffer full or `max.block.ms` expired | Reduce send rate, increase processing capacity, or tune buffer after measuring |

Do not write an infinite retry loop inside a callback. Doing so can cause a retry storm, overload brokers, and strip the application of control over delivery timelines.

## 6. Reading `RecordMetadata`

On a successful send, `RecordMetadata` provides the record's location in Kafka:

| Method | Meaning |
|---|---|
| `topic()` | Name of the topic that received the record |
| `partition()` | Selected partition |
| `offset()` | Offset of the record within the partition |
| `timestamp()` | Record timestamp per the timestamp policy |
| `serializedKeySize()` | Serialized key size in bytes, if present |
| `serializedValueSize()` | Serialized value size in bytes, if present |

Example:

```java
producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        log.error("Kafka publish failed", exception);
        return;
    }

    log.info(
        "Kafka publish succeeded: topic={}, partition={}, offset={}, timestamp={}",
        metadata.topic(),
        metadata.partition(),
        metadata.offset(),
        metadata.timestamp()
    );
});
```

An offset is a record's position within a partition, not a global event ID. If you need to trace an event across multiple services or topics, maintain an application-generated `eventId` and log it alongside Kafka metadata.

## 7. Sending multiple records without waiting for each one

### 7.1. Sending a batch via multiple `send()` calls

A straightforward way to leverage asynchrony is to send multiple records and wait at the end:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Future;

List<Future<RecordMetadata>> futures = new ArrayList<>();

for (OrderEvent event : events) {
    ProducerRecord<String, String> record = new ProducerRecord<>(
        "orders",
        event.orderId(),
        event.toJson()
    );
    futures.add(producer.send(record));
}

for (Future<RecordMetadata> future : futures) {
    RecordMetadata metadata = future.get();
    System.out.printf(
        "topic=%s partition=%d offset=%d%n",
        metadata.topic(), metadata.partition(), metadata.offset()
    );
}
```

Records enter the producer before the application waits for outcomes, giving the producer an opportunity to batch them by partition. This pattern fits moderate batch sizes; for very large lists, keeping all Futures in memory can consume significant memory and create buffer pressure.

### 7.2. Bounding the number of in-flight records

For continuous data streams, use a bounded sending window rather than accumulating Futures indefinitely. For instance, allow at most a fixed number of records awaiting acknowledgement, then process results and continue sending.

Ways to apply backpressure:

- Limit the number of in-flight requests or records at the application layer.
- Use a bounded queue between business threads and producer workers.
- Monitor callback completion times, buffer availability, and pending record counts.
- Slow down input ingestion when the producer or broker cannot keep up.
- Configure timeouts and a rejection or durable-queue fallback policy when limits are reached.

If the queue is full, the application should make an explicit choice: block input ingestion, return an error to the caller, store in an outbox, or drop events per business policy. Do not silently drop important records.

## 8. `flush()` and `close()`

### 8.1. `flush()`

`flush()` tells the producer to send buffered records and waits for previously submitted requests to complete before returning. It is useful at work boundaries where you must ensure prior sends have completed, such as at the end of a small batch or before entering shutdown.

Do not call `flush()` after every record in high-throughput streams. Doing so reduces batching, increases the number of small requests, and increases latency.

Example:

```java
for (ProducerRecord<String, String> record : batch) {
    producer.send(record, callback);
}

producer.flush();
```

`flush()` does not turn a series of sends into a transaction. It only waits for submitted records to finish per producer semantics; if atomicity across multiple records is required, use Kafka transactions.

### 8.2. `close()`

`close()` closes the producer and releases resources. During a normal close, the producer waits for pending requests to complete within the close timeout per the API/configuration used. Close the producer on application shutdown, not after each record.

Using try-with-resources ensures `close()` is called:

```java
try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
    producer.send(record, callback);
    // Perform other work...
}
```

In long-running server applications, the producer is typically managed by the framework lifecycle or as a singleton bean. On shutdown, stop accepting new work, wait for in-flight sends to finish within the time budget, and then close the producer.

## 9. Batching, retries, and related configuration

The following parameters affect send timing and how the producer groups records:

| Config | Role | Impact to Understand |
|---|---|---|
| `linger.ms` | Time the producer waits for more records to form a batch | Increasing can improve batching/compression but adds waiting latency |
| `batch.size` | Target batch size per partition | Larger batches require adequate buffer and sufficient workload volume |
| `buffer.memory` | Total buffer memory for records waiting to be sent | Exhausting buffer can make `send()` block up to `max.block.ms` |
| `max.block.ms` | Wait limit for metadata/buffer in operations like `send()` | Not the broker delivery timeout |
| `delivery.timeout.ms` | Maximum total time the producer tries to deliver a record, including retries and waiting for responses per client rules | Expiry reports failure to Future/callback |
| `request.timeout.ms` | Time to wait for a single request's response | Request may be retried if the error is retriable and delivery budget remains |
| `retries` | Retry count under legacy/current client rules depending on version | Must be read together with `delivery.timeout.ms` and idempotence |
| `enable.idempotence` | Enables producer idempotence | Reduces duplicates from retries and supports ordering under Kafka conditions |
| `compression.type` | Record batch compression codec | Can reduce network/disk usage at the expense of CPU |

Defaults and relationships between settings vary across Kafka client versions. Consult the documentation for your exact client version rather than copying an outdated configuration set into every application.

### 9.1. Idempotence and retries

An idempotent producer uses a producer ID and sequence numbers so the broker can recognize retries of the same batch, preventing duplicate writes from retries within Kafka's guarantee scope. When high reliability is required, generally enable `enable.idempotence=true` and let the client enforce compatible settings.

Idempotence does not eliminate duplicates caused by the application calling `send()` twice for the same event as two independent publishes. Nor does it automatically protect side effects in external databases or HTTP services. Event IDs and idempotent consumer logic remain necessary when business rules require effective once-only processing.

### 9.2. Batching and callbacks

Batching happens per partition. If an application sends records with keys spread across many partitions, each partition gets its own batch. Calling `flush()` too often or awaiting the Future after every send results in smaller batches and lower throughput.

Callbacks do not automatically force the producer to send a single batch for all records. They merely receive per-record results; batch accumulation remains managed by the accumulator and sender.

## 10. Complete example: asynchronous sending with callbacks and shutdown handling

The following example demonstrates producer configuration, sending multiple events, recording metadata on success, and recording errors on failure:

```java
import java.util.Properties;
import java.util.concurrent.atomic.AtomicLong;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;

public class OrderPublisher {

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put("bootstrap.servers", "localhost:9092");
        props.put("key.serializer", "org.apache.kafka.common.serialization.StringSerializer");
        props.put("value.serializer", "org.apache.kafka.common.serialization.StringSerializer");
        props.put("acks", "all");
        props.put("enable.idempotence", "true");

        AtomicLong succeeded = new AtomicLong();
        AtomicLong failed = new AtomicLong();

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
            for (int i = 1; i <= 100; i++) {
                String orderId = "ORD-" + i;
                String payload = "{\"eventType\":\"OrderCreated\",\"orderId\":\""
                    + orderId + "\"}";

                ProducerRecord<String, String> record = new ProducerRecord<>(
                    "orders", orderId, payload
                );

                try {
                    producer.send(record, (metadata, exception) -> {
                        if (exception != null) {
                            failed.incrementAndGet();
                            System.err.printf(
                                "Failed to publish order=%s: %s%n",
                                orderId,
                                exception.getMessage()
                            );
                            return;
                        }

                        succeeded.incrementAndGet();
                        System.out.printf(
                            "Published order=%s topic=%s partition=%d offset=%d%n",
                            orderId,
                            metadata.topic(),
                            metadata.partition(),
                            metadata.offset()
                        );
                    });
                } catch (RuntimeException ex) {
                    failed.incrementAndGet();
                    System.err.printf(
                        "Could not enqueue order=%s: %s%n",
                        orderId,
                        ex.getMessage()
                    );
                }
            }

            producer.flush();
        }

        System.out.printf(
            "Publish completed: success=%d failed=%d%n",
            succeeded.get(), failed.get()
        );
    }
}
```

The example uses a fast callback and `flush()` at the end to wait for sent records to finish before reading the counters. In production, do not simply print errors and ignore them if the events are important data. Record failures to metrics/logs with a correlation ID and route failed events to a durable recovery workflow such as an outbox or retry queue when appropriate.

Note: callbacks may update counters from multiple execution threads; the example uses `AtomicLong` for thread-safe updates. The callback only prints details and increments counters, without performing slow business I/O.

## 11. Common mistakes and anti-patterns

| Anti-pattern | Problem | Recommended Practice |
|---|---|---|
| Calling `future.get()` right after every `send()` | Blocks the thread and reduces batching | Send a batch then await results, or use callbacks |
| Ignoring Future/callback | Send failures can go unnoticed | Inspect outcomes and record errors |
| Callback performs synchronous HTTP or database calls | Blocks the producer I/O thread | Offload work to a bounded executor |
| Calling `flush()` after every record | Produces small batches and adds request overhead | Flush at batch boundaries or shutdown |
| Creating a new producer per message | Wastes threads, buffers, and connections | Use a long-lived producer shared safely across threads |
| Unbounded retries inside a callback | Can trigger retry storms and duplicates | Use bounded retries, backoff, and idempotency |
| Treating `TimeoutException` from Future as definite failure | Outcome may be unknown; broker may have written the record | Use event IDs/dedup and reconcile state per business logic |
| Not closing producer on shutdown | Can drop pending work and leak resources | Stop accepting work, then flush/close per lifecycle |
| Assuming callbacks across all partitions are ordered | Partitions are processed in parallel | Rely on ordering only within a partition or coordinate explicitly |

## 12. Checklist for deploying an asynchronous producer

Before moving a producer into production, verify:

- The producer is created once per service lifecycle and closed on shutdown.
- Key/value serializers match the event schema.
- Topic metadata is accessible and ACLs permit writes.
- The application accounts for `send()` blocking on metadata/buffer up to `max.block.ms`.
- Futures or callbacks are used to observe send outcomes.
- Both synchronous and asynchronous errors are handled.
- Callbacks are short, do not await other Futures, and do not perform slow I/O.
- Executor queues and in-flight record counts are bounded.
- `delivery.timeout.ms`, `request.timeout.ms`, retries, and idempotence align with the SLA.
- `flush()` is called only at necessary boundaries, not per record.
- Event IDs and consumer idempotency are designed if retries/replays can occur.
- Metrics cover send success/failure counts, send latency, callback latency, and buffer pressure.

## 13. Self-check questions

1. Why does `send()` returning a Future not mean the broker has acknowledged the record?
2. Which situations can cause `send()` to block before returning?
3. How does `Future.get()` differ from a callback in thread usage?
4. Does a `TimeoutException` when calling `get(timeout, unit)` prove the record was not written?
5. Under what circumstances does a callback receive `metadata` vs. `exception`?
6. Why should callbacks run quickly and avoid synchronous I/O?
7. Which errors can occur directly inside `send()`, and which are reported via Future/callback?
8. What is `RecordMetadata.offset()` used for, and why does it not replace an event ID?
9. Why does calling `flush()` after every record reduce throughput?
10. How does `max.block.ms` differ from `delivery.timeout.ms`?
11. What kind of duplicates does producer idempotence prevent, and what are its limits?
12. If a callback offloads work to a thread pool, what must be done to preserve ordering by partition or key?

## Conclusion

`KafkaProducer.send()` submits records into an asynchronous send pipeline and returns `Future<RecordMetadata>`. Applications can wait on the Future when results are required or use callbacks to handle outcomes without blocking business threads. Remember that `send()` can still wait for metadata/buffers, callbacks run on the producer's I/O thread, and `flush()` should be reserved for work boundaries rather than called per record. Combining synchronous/asynchronous error handling, backpressure, batching, and idempotence enables high throughput while maintaining full visibility into send outcomes.
