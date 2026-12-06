# Distinguishing Asynchronous Sending from Per-Record Result Waiting

## Objectives

The Kafka Java Producer provides an asynchronous `send()` API: the application submits a record to the producer, while a background I/O thread batches records and sends requests to brokers. The application can continue working while Kafka handles the request, then receive the result via a `Future` or callback. Calling `get()` right after every `send()` blocks the application thread waiting for each record's outcome before sending the next. This waiting pattern is easy to follow but usually reduces batching and throughput.

After this lesson, you will be able to:

- Describe the processing flow of `KafkaProducer.send()` and the role of `Future<RecordMetadata>`.
- Distinguish sending asynchronously from waiting on every record's result.
- Choose callbacks, `Future.get()`, `flush()`, or `close()` based on the application lifecycle.
- Identify points where `send()` can still block even though the API is asynchronous.
- Handle synchronous errors, asynchronous errors, timeouts, and interrupts properly.
- Preserve per-partition ordering and keep callbacks from stalling the producer's I/O thread.
- Apply both sending styles with the Java Kafka Producer and Spring Kafka's `KafkaTemplate`.

## 1. Two ways to wait for results from the same API

The Kafka Java Producer has one primary send API: `send(ProducerRecord)`. This API enqueues the record into the asynchronous send pipeline and returns `Future<RecordMetadata>`. The difference between the two usage styles lies in when the application waits for the result:

- **Asynchronous:** call `send()` and continue processing. When the broker finishes according to `acks`, the producer completes the future and invokes the callback if registered.
- **Per-record waiting:** call `send(record).get()`. The application thread blocks at `get()` until the future completes or fails, before moving to the next statement.

```mermaid
sequenceDiagram
    participant App as Application thread
    participant Acc as RecordAccumulator
    participant Sender as Producer I/O thread
    participant Broker as Kafka broker
    App->>Acc: send(record A)
    Acc-->>App: Future<RecordMetadata>
    App->>Acc: send(record B)
    Acc-->>App: Future<RecordMetadata>
    App->>Acc: send(record C)
    Acc-->>App: Future<RecordMetadata>
    Sender->>Acc: Drain ready batches
    Sender->>Broker: Produce request
    Broker-->>Sender: Acknowledgement / error
    Sender-->>App: Complete Future and callback
```

The application does not need to spawn a separate thread per record. `KafkaProducer` uses internal components to accumulate records, build batches, and send requests. Both asynchronous usage and calling `get()` rely on the same underlying mechanism; `get()` simply makes the calling thread wait for the outcome.

## 2. Internal processing flow of `send()`

At a high level, when an application calls:

```java
Future<RecordMetadata> future = producer.send(record);
```

the Kafka Producer performs these main steps:

1. Verifies the producer is still open and validates the record.
2. Serializes the key and value with the configured serializers.
3. Determines the partition, fetching required metadata if not yet cached.
4. Appends the record into `RecordAccumulator` to batch it with other records for the same partition.
5. Returns `Future<RecordMetadata>` to the application.
6. The background I/O thread (`Sender`) takes eligible batches and sends Produce requests to each partition's leader broker.
7. When the request finishes per `acks`, the producer completes the future and invokes the callback (if provided).

`RecordAccumulator` batches records per partition. A batch is sent when it becomes full enough, when `linger.ms` elapses, or when the producer needs to free buffer space or is flushed. `batch.size` is the target batch size for each partition; large records may form their own batch. Compression is normally applied per batch, so grouping multiple records in a batch reduces network overhead and improves compression efficiency.

```mermaid
flowchart TD
    A[Application calls send] --> B[Serialize key/value]
    B --> C[Select partition and fetch metadata]
    C --> D[RecordAccumulator]
    D --> E[Return Future to application]
    D --> F[Sender thread]
    F --> G[Send Produce request to leader]
    G --> H{Broker response?}
    H -->|Success| I[Complete Future / callback]
    H -->|Retriable error| J[Retry per config and delivery timeout]
    J --> G
    H -->|Final failure| K[Complete Future / callback with error]
```

`send()` returns the future once the record is accepted into the producer's pipeline, not after the broker has acknowledged it. A successful result carries the guarantee defined by `acks`: for example, `acks=all` waits for ISR acknowledgements per replication policy. It does not prove that consumers have read the record or downstream business logic has completed.

## 3. Sending asynchronously with a callback

A callback is passed directly to `send(record, callback)`. On success, the callback receives `RecordMetadata`; on failure, it receives an exception.

```java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.clients.producer.Callback;

public class AsyncProducerExample {
    public static void main(String[] args) {
        Properties props = new Properties();
        props.put("bootstrap.servers", "localhost:9092");
        props.put("key.serializer",
                "org.apache.kafka.common.serialization.StringSerializer");
        props.put("value.serializer",
                "org.apache.kafka.common.serialization.StringSerializer");
        props.put("acks", "all");
        props.put("enable.idempotence", "true");

        try (KafkaProducer<String, String> producer =
                     new KafkaProducer<>(props)) {
            ProducerRecord<String, String> record =
                    new ProducerRecord<>("orders", "order-1001", "created");

            producer.send(record, (metadata, exception) -> {
                if (exception != null) {
                    System.err.println("Send failed: " + exception.getMessage());
                    return;
                }

                System.out.printf(
                        "Send succeeded: topic=%s partition=%d offset=%d%n",
                        metadata.topic(), metadata.partition(), metadata.offset()
                );
            });

            // Wait for sent records to finish before exiting the example.
            producer.flush();
        }
    }
}
```

This snippet requires importing `java.util.Properties` and the corresponding Kafka client classes. The example uses `System.out` for visibility; in real applications, callbacks should record fast metrics/logs or offload heavy work to a separate executor.

### 3.1. Where does the callback run?

Producer callbacks are invoked by the I/O thread handling request responses. Therefore, a callback should never:

- Call a slow HTTP service or run a synchronous database query.
- Wait on `Future.get()` for another request.
- Perform heavy CPU work or hold locks for a long time.
- Call `producer.flush()` from inside the callback.

A slow callback stalls the sender thread and slows down other requests. If follow-up processing is needed, submit a short task to an executor with a bounded queue and an explicit full-queue policy. Do not spawn unbounded new threads per callback.

### 3.2. Callbacks and Futures can be used together

`send(record, callback)` still returns `Future<RecordMetadata>`. The application can choose whichever mechanism fits best for observing outcomes. Avoid both blocking immediately on `get()` and waiting on a callback for the same record without a clear reason; doing so adds complexity without improving reliability.

## 4. Waiting for each record's result with `Future.get()`

Calling `get()` blocks the current thread until the producer finishes the request or reports an error. This is convenient to write when the result of a record is needed before deciding the next step.

```java
import java.util.Properties;
import java.util.concurrent.ExecutionException;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

public class SyncPerRecordExample {
    public static void main(String[] args) {
        Properties props = new Properties();
        props.put("bootstrap.servers", "localhost:9092");
        props.put("key.serializer",
                "org.apache.kafka.common.serialization.StringSerializer");
        props.put("value.serializer",
                "org.apache.kafka.common.serialization.StringSerializer");
        props.put("acks", "all");
        props.put("enable.idempotence", "true");

        try (KafkaProducer<String, String> producer =
                     new KafkaProducer<>(props)) {
            for (int i = 1; i <= 3; i++) {
                ProducerRecord<String, String> record =
                        new ProducerRecord<>(
                                "orders", "order-" + i, "created");

                try {
                    RecordMetadata metadata = producer.send(record).get();
                    System.out.printf(
                            "topic=%s partition=%d offset=%d%n",
                            metadata.topic(), metadata.partition(), metadata.offset()
                    );
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                            "Thread interrupted while waiting for Kafka", e);
                } catch (ExecutionException e) {
                    throw new IllegalStateException(
                            "Kafka failed to acknowledge record", e.getCause());
                }
            }
        }
    }
}
```

In this loop, the second record is sent only after the first record's future has completed. This is **per-record waiting**, not a separate Kafka send API. The producer still uses its background I/O thread to transmit data; only the application thread blocks at `get()`.

### 4.1. When is per-record waiting useful?

- The next business step depends on the current record's offset or acknowledgement result.
- Volume is low and the code should stay simple and easy to inspect.
- An admin tool or one-off job needs to report errors immediately on the record being sent.
- A request requires a synchronous response and increased latency is acceptable.

Do not use per-record waiting for high-volume streams merely to "make sure Kafka received it." Establish your `acks`, timeouts, and error-handling policy first; `get()` does not increase durability on its own.

## 5. Comparing performance and control

| Criterion | Asynchronous Send | Per-Record Waiting (`send().get()`) |
|---|---|---|
| Application thread | Continues after enqueueing the record | Blocks until the future completes |
| Throughput | Typically higher with many records | Typically lower due to sequential waiting |
| Batching | Easily accumulates multiple records per partition | Difficult to batch from the same thread due to waiting after each send |
| Single-record latency visibility | Result arrives later via callback/future | Caller observes result immediately after `get()` |
| Backpressure | Must bound pending requests and monitor buffers | Waiting creates natural sequential backpressure |
| Error handling | Callback or future completes exceptionally | Errors caught immediately at `get()` |
| Complexity | Must manage callbacks, outstanding sends, and shutdown | Simpler to follow, but may waste time waiting |
| Best suited for | Event streams, ingestion, high-volume workloads | Low-volume tasks or step-by-step dependencies |

### 5.1. Why is asynchronous sending usually faster?

Suppose each produce request takes an average of 8 ms to complete. If one thread sends a record and calls `get()` before sending the next, that thread's ideal throughput is capped at roughly 125 records/second, excluding serialization and other work.

When sending asynchronously, the application can enqueue many records before prior requests finish. The producer can batch records, compress batches, and pipeline requests. Actual throughput also depends on partition count, batch size, linger, brokers, network, compression, and the number of threads calling the producer.

This estimate only illustrates the cost of sequential waiting, not a benchmark or throughput guarantee for Kafka.

### 5.2. Waiting after a group of records can still preserve batching

You do not have to choose solely between "never wait" and "wait after every record." You can send multiple records asynchronously and wait at batch boundaries with `flush()`, or collect futures and wait at the end of a group.

```java
for (Order order : orders) {
    ProducerRecord<String, String> record = new ProducerRecord<>(
            "orders", order.id(), order.toJson());
    producer.send(record);
}

// Wait only after the entire group of records has been sent.
producer.flush();
```

This pattern works well for imports, batch jobs, or tasks with clear completion boundaries. For continuous services, avoid `flush()` after each record because it negates batching benefits.

## 6. Points where `send()` can still block

An asynchronous API does not guarantee `send()` always returns instantaneously. Before a record enters the accumulator, the producer may have to wait for several conditions:

- **Metadata unavailable:** the producer needs to know the partition leader and may wait for metadata updates.
- **Buffer full:** `RecordAccumulator` has no free memory because brokers are slow or the application produces faster than the drain rate.
- **Serialization/partitioning:** serializers and partitioners run on the thread calling `send()`; slow custom code slows down the call.
- **State checks:** a closed producer or invalid record can make the call throw an exception immediately.

`max.block.ms` bounds how long the producer waits for metadata or buffer space in Kafka-client-managed paths. It is not the broker acknowledgement timeout.

Distinguishing timeout settings:

| Setting | Role |
|---|---|
| `max.block.ms` | Maximum time `send()` can block waiting for metadata or buffer allocation |
| `request.timeout.ms` | Maximum time waiting for a response to a single broker request |
| `delivery.timeout.ms` | Total time limit from `send()` returning until send success/failure, including batching, acknowledgement, and retries |
| `linger.ms` | Extra time the producer may wait to accumulate a batch before sending |
| `buffer.memory` | Total memory allocated by the producer for records waiting to be sent |
| `batch.size` | Target batch size for a single partition |

Defaults and constraints between timeouts vary across Kafka client versions. Check the producer configuration reference for your specific version.

## 7. Handling errors according to when they occur

Send errors can surface at two distinct times.

### 7.1. Synchronous errors directly inside `send()`

Some failures occur before the producer can enqueue the record, such as:

- Serializer throws `SerializationException`.
- Producer is already closed.
- Metadata or buffer cannot be obtained within `max.block.ms`.
- Invalid record or partitioner failure.

These errors can be thrown directly from `send()`. When using a callback, do not assume every error goes through the callback; handle synchronous exceptions around the call site.

### 7.2. Asynchronous errors after `send()` returns

Once a record is enqueued, failures can occur while sending the request or awaiting a response: broker unavailable, timeout, authorization failure, nonexistent topic, or ISR below min ISR. The producer automatically retries retriable errors within configured limits. When time runs out or a non-retriable error occurs, the future completes with an exception and the callback receives the error.

With `Future.get()`, send errors are typically wrapped in `ExecutionException`; the actual cause is retrieved via `getCause()`. With callbacks, inspect the exception parameter before reading metadata.

### 7.3. Avoid blind retries on timeouts

If the application waits on a future with a separate timeout and `get(timeout, unit)` throws `TimeoutException`, that only means the calling thread timed out. It does not cancel the produce request and does not prove the broker failed to write the record. The request may still succeed later.

Similarly, a final producer timeout can leave an ambiguous outcome on the application side: the broker may have appended the record while the acknowledgement never reached the client. Before resending as a new operation, consider producer idempotence, stable event IDs, and consumer-side idempotency to avoid duplicate business effects.

### 7.4. Handling interrupts

When `Future.get()` throws `InterruptedException`, restore the interrupt flag via `Thread.currentThread().interrupt()`, then propagate the failure or stop the task per application policy. Do not swallow interrupts by merely logging and continuing the loop.

## 8. Ordering when sending asynchronously

Kafka guarantees record order within a partition according to the order records are appended to the log. Producers generally send records with the same key to the same partition when using the default partitioner and unchanged partition count/strategy.

Sending asynchronously does not inherently break ordering. If one producer calls `send(A)` followed by `send(B)` for the same partition, the producer preserves order per its send mechanics; callbacks for records on the same partition are also invoked in corresponding order. With an idempotent producer and compatible settings, Kafka manages retries to avoid out-of-order writes under supported conditions.

However:

- Kafka does not guarantee global ordering across partitions.
- Multiple threads calling `send()` concurrently lack a global business order unless the application serializes ordering before calling the producer.
- Records without the same key or partition may be processed independently.
- If the application resends an event as a brand-new operation, an idempotent producer will not necessarily recognize it as the same business event.

Example using `orderId` as the key:

```java
producer.send(new ProducerRecord<>("orders", orderId, "created"));
producer.send(new ProducerRecord<>("orders", orderId, "paid"));
producer.send(new ProducerRecord<>("orders", orderId, "shipped"));
```

All three records share the same key and are routed to the same partition under the same partitioning strategy, so their append order is preserved. If business ordering must be guaranteed across multiple threads, serialize send calls per aggregate before calling `send()`.

## 9. Asynchronous sending with bounded outstanding requests

Sending hundreds of thousands of records without limiting pending requests can grow memory usage, internal queues, and broker pressure. Application-level backpressure is needed.

One simple approach is using a semaphore to cap unfinished sends. On success or failure, the callback releases a permit:

```java
Semaphore inFlight = new Semaphore(500);

for (Order order : orders) {
    inFlight.acquire();

    ProducerRecord<String, String> record = new ProducerRecord<>(
            "orders", order.id(), order.toJson());

    try {
        producer.send(record, (metadata, exception) -> {
            try {
                if (exception != null) {
                    // Record the failure and route per application policy.
                } else {
                    // Record success using metadata.
                }
            } finally {
                inFlight.release();
            }
        });
    } catch (RuntimeException e) {
        // send() may throw synchronously before the callback is registered.
        inFlight.release();
        throw e;
    }
}

producer.flush();
```

This snippet requires importing `java.util.concurrent.Semaphore`. In real applications, handle thread interrupts on `acquire()` properly. If the callback encounters an error, persist the failure and apply a retry/DLQ policy; do not merely log and ignore critical records.

The semaphore caps records awaiting callbacks, while `buffer.memory` remains the producer's memory bound; both serve distinct purposes. Combine outstanding record limits with batch size, linger, and producer metrics monitoring.

## 10. `flush()` and `close()`

`flush()` forces buffered records to be sent and blocks until requests submitted prior to the call complete. It is useful at batch boundaries or before a short-lived task exits.

`close()` closes the producer, releases resources, and waits for in-flight requests according to the configured close behavior. Use try-with-resources to guarantee `close()` runs even if code throws an exception.

Key guidelines:

- Do not call `flush()` after every record in high-throughput streams.
- Do not call `flush()` from inside a producer callback.
- Do not create a new producer per record; reuse a long-lived producer since it is thread-safe.
- Close the producer during application shutdown, not after every web request.
- If the application must shut down quickly, choose an intentional close timeout and understand that closing on timeout does not make unacknowledged requests successful.

## 11. Spring Kafka: asynchronous and synchronous `KafkaTemplate`

Spring Kafka provides `KafkaTemplate` for sending records. In Spring Kafka 3.x, `KafkaTemplate.send()` returns `CompletableFuture<SendResult<K,V>>`. Older versions may use `ListenableFuture`; check your project's actual dependency API.

### 11.1. Asynchronous sending with `whenComplete`

```java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String payload) {
        kafkaTemplate.send("orders", orderId, payload)
                .whenComplete((result, exception) -> {
                    if (exception != null) {
                        // Record metrics/logs and handle errors per application policy.
                        System.err.println("Publish failed: "
                                + exception.getMessage());
                        return;
                    }

                    RecordMetadata metadata = result.getRecordMetadata();
                    System.out.printf(
                            "topic=%s partition=%d offset=%d%n",
                            metadata.topic(), metadata.partition(), metadata.offset()
                    );
                });
    }
}
```

`whenComplete` registers an action when the future completes. Do not invoke slow services or block synchronously inside the callback. If further processing must run on another executor, use `whenCompleteAsync`/`thenApplyAsync` with a bounded executor.

### 11.2. Waiting for results in Spring Kafka

```java
public RecordMetadata publishAndWait(String orderId, String payload) {
    try {
        SendResult<String, String> result = kafkaTemplate
                .send("orders", orderId, payload)
                .get(5, TimeUnit.SECONDS);

        return result.getRecordMetadata();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Interrupted while waiting for Kafka", e);
    } catch (ExecutionException e) {
        throw new IllegalStateException(
                "Kafka publish failed", e.getCause());
    } catch (TimeoutException e) {
        // Calling thread timed out; request may still complete later.
        throw new IllegalStateException("Timed out waiting for Kafka result", e);
    }
}
```

This snippet requires importing `RecordMetadata`, `SendResult`, `ExecutionException`, `InterruptedException`, `TimeoutException`, and `TimeUnit`. The timeout in `get(5, SECONDS)` is the caller's wait limit, distinct from the Kafka producer's `delivery.timeout.ms`.

### 11.3. Producer configuration in Spring Boot

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      acks: all
      properties:
        enable.idempotence: true
        delivery.timeout.ms: 120000
        request.timeout.ms: 30000
        max.block.ms: 60000
        linger.ms: 5
        batch.size: 32768
```

These numbers illustrate the relationship between batching and timeouts—they are not defaults or universal recommendations for every system. `acks` and idempotence govern delivery semantics; `linger.ms` and `batch.size` govern batching; timeouts control waiting limits across layers. Benchmark under realistic load before tuning.

## 12. Hands-on: comparing async vs. per-record waiting

### 12.1. Preparation

You need a running Kafka cluster, an `orders` topic, and the Kafka Java client. You can use a local cluster with bootstrap server `localhost:9092`. Use identical producer configuration for both measurements so results are comparable.

```properties
bootstrap.servers=localhost:9092
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=org.apache.kafka.common.serialization.StringSerializer
acks=all
enable.idempotence=true
linger.ms=5
batch.size=32768
```

### 12.2. Asynchronous send experiment

Send a batch of records consecutively, then call `flush()` at the end. Measure elapsed time from before the loop until after `flush()`. Count successful and failed callbacks.

```java
long start = System.nanoTime();

for (int i = 0; i < 10_000; i++) {
    ProducerRecord<String, String> record = new ProducerRecord<>(
            "orders", "order-" + i, "created");
    producer.send(record, (metadata, exception) -> {
        if (exception != null) {
            // Increment error counter in the test application.
        } else {
            // Increment success counter.
        }
    });
}

producer.flush();
long elapsedMs = (System.nanoTime() - start) / 1_000_000;
System.out.println("Async elapsed ms=" + elapsedMs);
```

### 12.3. Per-record waiting experiment

Use the same record count and producer config, but call `get()` after each `send()`:

```java
long start = System.nanoTime();

for (int i = 0; i < 10_000; i++) {
    ProducerRecord<String, String> record = new ProducerRecord<>(
            "orders", "order-" + i, "created");
    producer.send(record).get();
}

long elapsedMs = (System.nanoTime() - start) / 1_000_000;
System.out.println("Sync-per-record elapsed ms=" + elapsedMs);
```

In a complete lab, run each measurement in its own producer lifecycle, catch and record exceptions properly, and ensure the producer is closed afterward. Do not run both experiments concurrently if you want a fair comparison.

### 12.4. Recording and interpreting results

Record:

| Metric | Async | Per-Record Waiting |
|---|---|---|
| Total duration | Record measurement | Record measurement |
| Succeeded/failed records | Count callbacks | Count results or exceptions |
| Throughput (records/s) | Compute from records / duration | Compute from records / duration |
| Average batch size | Observe producer metrics | Observe producer metrics |
| Request latency | Observe producer/broker metrics | Observe producer/broker metrics |

Async runs typically achieve higher throughput due to batching and pipelining. The exact difference depends on the cluster, network, partition count, serializers, compression, `linger.ms`, `batch.size`, and sender threads. A single local measurement is insufficient for choosing production settings.

## 13. Common mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `send()` is slow even without `get()` | Producer waiting for metadata or buffer; slow serializer/partitioner | Inspect `max.block.ms`, metadata, `buffer.memory`, serializer, and producer metrics |
| Async sends finish and program exits before callbacks run | Producer closed or process exited before requests completed | Call `flush()` at batch boundaries or close producer per lifecycle |
| Callback does not receive expected outcome | Error thrown synchronously inside `send()` or callback threw an error | Catch exceptions around `send()` and check exception inside callback |
| Low throughput when sending async | Flushing per record, small batches, zero linger, slow broker/network | Send in batches, measure batch size, tune linger/batch, and inspect broker |
| Producer buffer full | Send rate exceeds broker drain rate or broker is slow | Apply backpressure, cap outstanding sends, and check broker/network |
| Application sends duplicate records after timeout | Caller timed out while earlier request may have been written | Use idempotence, stable event IDs, and consumer idempotency; avoid blind retries |
| Wrong business ordering | Sending from multiple threads without serialization or varying keys/partitions | Serialize per aggregate and use stable keys |
| Callback slows down the producer | Callback performs I/O or heavy processing | Keep work short and offload heavy work to a bounded executor |
| `Future.get()` throws `ExecutionException` | Broker or producer reported a send failure | Check `getCause()`, distinguishing retriable vs. non-retriable errors |
| `get(timeout)` throws `TimeoutException` | Caller waited past its timeout | Do not treat as proof the record was not written; reconcile and handle idempotently |

## 14. Checklist for choosing a send pattern

- [ ] Determine whether each record's outcome is immediately needed on the calling thread.
- [ ] For async sends, ensure callbacks do short work only and all errors are observed.
- [ ] Enforce a cap on outstanding records or backpressure under heavy load.
- [ ] Reuse the producer and close it in the appropriate lifecycle phase.
- [ ] Do not call `flush()` after every record in high-throughput paths.
- [ ] Distinguish `max.block.ms`, `request.timeout.ms`, `delivery.timeout.ms`, and `Future.get()` timeouts.
- [ ] Handle synchronous exceptions at `send()` and asynchronous errors in futures/callbacks.
- [ ] On timeout, never assume the record was definitely not written.
- [ ] Design ordering around keys/partitions and serialize multi-threaded sends before calling the producer.
- [ ] Align idempotence and business-level idempotency with data criticality.

## 15. Self-check questions

1. When does `KafkaProducer.send()` return? When does the Future complete?
2. Why is `send()` called asynchronous yet can still block?
3. How does `send(record).get()` differ from `send(record, callback)`?
4. Why does waiting on every record typically reduce batching and throughput?
5. Does producer acknowledgement under `acks` prove a consumer has processed the record?
6. Which errors can be thrown directly from `send()`, and which are reported via callback/future?
7. Which thread runs the callback, and why should you avoid slow HTTP requests inside a callback?
8. Does `Future.get(timeout)` expiring cancel the produce request?
9. Why can async sending still preserve order within a partition without providing global order?
10. When should `flush()` be called, and why should it not be called after every record?
11. In Spring Kafka 3.x, what future type does `KafkaTemplate.send()` return? How do you wait for the result synchronously?
12. How can you limit in-flight records to avoid overloading the producer buffer?

## References

- [Apache Kafka — Producer API](https://kafka.apache.org/documentation/#producerapi): `KafkaProducer.send`, callbacks, futures, flush, and close.
- [Apache Kafka — Producer configuration](https://kafka.apache.org/documentation/#producerconfigs): `acks`, idempotence, `max.block.ms`, `delivery.timeout.ms`, batching, and buffers.
- [Apache Kafka — Producer metrics](https://kafka.apache.org/documentation/#producer_monitoring): monitoring request latency, batch size, buffer availability, and producer performance.
- [Spring for Apache Kafka — Sending Messages](https://docs.spring.io/spring-kafka/reference/kafka/sending-messages.html): `KafkaTemplate`, `CompletableFuture`, callbacks, and send results.

> Asynchronous sending versus waiting per record only changes how the application waits for outcomes. Replication guarantees are still determined by `acks` and topic settings; producer acknowledgements also do not replace idempotent handling at the business layer.
