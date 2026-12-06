# KafkaTemplate, CompletableFuture, and Handling Send Results

In Spring Kafka, KafkaTemplate is the standard API for sending records without managing KafkaProducer directly. Calling send returns a CompletableFuture immediately so the application can continue other work; when the producer receives a result from the broker, the Future completes with a SendResult or an error. This avoids blocking a thread while waiting on every send, while still letting you inspect metadata, record failures, and coordinate send outcomes with business logic.

However, asynchronous sending does not mean ignoring the result. A service must clearly define when a record is considered sent, handle exceptions both at send invocation time and when the Future completes, and distinguish application-level wait timeouts from delivery timeouts managed by the Kafka producer.

## 1. Where Does KafkaTemplate Sit in Spring Kafka?

KafkaTemplate is Spring Kafka's message-sending abstraction. It uses ProducerFactory to create and manage Kafka producers and applies the declared serializers, transactions, and producer settings. Applications typically inject KafkaTemplate into services and reuse that bean.

Basic send flow:

1. The service constructs a ProducerRecord or calls an overload of KafkaTemplate.send().
2. KafkaTemplate obtains a producer from ProducerFactory and sends the record.
3. The Kafka producer serializes key/value, fetches metadata if needed, places the record into the accumulator, and sends a Produce request.
4. The broker processes the record and returns an acknowledgement according to the acks configuration.
5. The producer callback completes the CompletableFuture.
6. The application receives SendResult or an exception and performs the next step.

~~~mermaid
sequenceDiagram
    participant S as Application service
    participant T as KafkaTemplate
    participant P as KafkaProducer
    participant B as Kafka broker

    S->>T: send(topic, key, value)
    T->>P: producer.send(record, callback)
    P-->>T: Return CompletableFuture
    T-->>S: Return CompletableFuture
    P->>B: Produce request
    B-->>P: Acknowledgement
    P-->>T: Complete callback
    T-->>S: Complete SendResult / exception
~~~

In most cases, the application does not need to create or close KafkaProducer itself. ProducerFactory and the Spring ApplicationContext manage producer lifecycles. Do not call close() on an internal producer obtained from KafkaTemplate inside a business service.

## 2. What Does KafkaTemplate.send() Return?

In Spring Kafka 3.x, send() methods return CompletableFuture<SendResult<K,V>>. Prior to Spring Kafka 3.0, the API commonly returned ListenableFuture; when upgrading from 2.x to 3.x, migrate callbacks to CompletableFuture.

Commonly used overloads:

~~~java
// Send value without specifying a key.
kafkaTemplate.send("orders", orderEvent);

// Send key and value.
kafkaTemplate.send("orders", orderId, orderEvent);

// Specify partition.
kafkaTemplate.send("orders", 2, orderId, orderEvent);

// Specify partition and timestamp.
kafkaTemplate.send("orders", 2, timestamp, orderId, orderEvent);

// Build ProducerRecord manually to control headers and other attributes.
ProducerRecord<String, OrderEvent> record =
        new ProducerRecord<>("orders", orderId, orderEvent);
kafkaTemplate.send(record);
~~~

Choose the overload based on your requirements:

| Send Method | When Appropriate |
|---|---|
| Topic + value | No explicit key needed; the partitioner chooses the partition |
| Topic + key + value | Want records with the same key routed to the same partition to preserve per-key ordering |
| Topic + partition + key + value | Need to specify a partition according to designed logic |
| ProducerRecord | Need timestamp, headers, partition, or full control over the record |
| Message<?> | Integrating with Spring Messaging and header/payload mapping |

Manually specifying a partition shifts more responsibility for load distribution and ordering onto the application. Do not assign fixed partitions without understanding the impact on throughput, partition count, and scalability.

## 3. SendResult and RecordMetadata

When the Future completes successfully, the result has type SendResult<K,V>. It contains the sent ProducerRecord and the RecordMetadata returned by the broker.

Commonly needed information:

| Metadata | Meaning |
|---|---|
| topic() | Target topic that received the record |
| partition() | Partition where the broker wrote the record |
| offset() | Offset of the record within the partition |
| timestamp() | Timestamp recorded by the broker/client per topic config |
| serializedKeySize() | Key size after serialization |
| serializedValueSize() | Value size after serialization |

Example reading metadata:

~~~java
kafkaTemplate.send("orders", orderId, event)
        .whenComplete((result, error) -> {
            if (error != null) {
                log.error("Send order event failed, orderId={}", orderId, error);
                return;
            }

            RecordMetadata metadata = result.getRecordMetadata();
            log.info(
                    "Order event sent: topic={}, partition={}, offset={}, timestamp={}",
                    metadata.topic(),
                    metadata.partition(),
                    metadata.offset(),
                    metadata.timestamp());
        });
~~~

An offset indicates the record's position within a single partition, not a global sequence number across the topic. Two records in different partitions can have the same offset. To trace an event, log the topic, partition, offset, and event ID.

Timestamp should be interpreted according to topic configuration. With message timestamp type CreateTime, metadata usually reflects the timestamp sent by the producer; with LogAppendTime, the broker replaces it with the append time. Do not treat this timestamp as a business timestamp unless the contract explicitly defines the time source.

A successfully completed Future means the producer received acknowledgement per the acks configuration. It does not mean downstream consumers have processed the record or that a consumer's database has committed business state.

## 4. Handling Results with whenComplete()

whenComplete() runs an action whether the Future succeeds or fails. It is suitable for logging, emitting metrics, or observability signals without altering the primary result.

~~~java
CompletableFuture<SendResult<String, OrderEvent>> future =
        kafkaTemplate.send("orders", orderId, event);

future.whenComplete((result, error) -> {
    if (error != null) {
        log.error("Kafka send failed for eventId={}", event.eventId(), error);
    } else {
        RecordMetadata metadata = result.getRecordMetadata();
        log.debug(
                "Kafka send acknowledged: eventId={}, partition={}, offset={}",
                event.eventId(), metadata.partition(), metadata.offset());
    }
});
~~~

whenComplete() returns a new stage. If the callback throws an exception, the returned stage can complete exceptionally; therefore observation callbacks should be short and avoid throwing unexpected exceptions. To transform a result, use thenApply(); to turn an error into a fallback value, consider exceptionally() or handle().

Do not use callbacks for heavy work such as calling multiple HTTP APIs, running slow database queries, or processing a large batch. Callbacks typically execute on the producer's send-completion thread. A blocking callback can delay processing of other callbacks.

## 5. thenApply(), thenAccept(), handle(), and exceptionally()

CompletableFuture offers several ways to chain work. Choose according to whether you need to observe, transform, or recover the result.

| Method | Runs When | Purpose |
|---|---|---|
| whenComplete() | Success or failure | Observe result, usually for logging/metrics |
| thenApply() | Success | Transform SendResult into another value |
| thenAccept() | Success | Consume result, returning no value |
| thenCompose() | Success | Chain another asynchronous operation returning CompletionStage |
| exceptionally() | Previous stage failed | Convert an error into a fallback value or another error |
| handle() | Success or failure | Handle both branches and produce a new result |

### thenApply() to Transform Metadata

~~~java
CompletableFuture<String> location =
        kafkaTemplate.send("orders", orderId, event)
                .thenApply(result -> {
                    RecordMetadata metadata = result.getRecordMetadata();
                    return metadata.topic() + "-"
                            + metadata.partition() + "-"
                            + metadata.offset();
                });
~~~

### exceptionally() for Controlled Recovery

~~~java
CompletableFuture<SendResult<String, OrderEvent>> recovered =
        kafkaTemplate.send("orders", orderId, event)
                .exceptionally(error -> {
                    log.error("Send failed; eventId={}", event.eventId(), error);
                    return null;
                });
~~~

This snippet only demonstrates Future recovery; returning null should not be treated as a successful send. In real applications, return a result type that clearly distinguishes SUCCESS/FAILED or rethrow the exception so the caller knows the send failed.

### handle() to Produce a Unified Outcome

~~~java
CompletableFuture<PublishOutcome> outcome =
        kafkaTemplate.send("orders", orderId, event)
                .handle((result, error) -> {
                    if (error != null) {
                        return PublishOutcome.failed(event.eventId(), error);
                    }

                    RecordMetadata metadata = result.getRecordMetadata();
                    return PublishOutcome.sent(
                            event.eventId(),
                            metadata.topic(),
                            metadata.partition(),
                            metadata.offset());
                });
~~~

handle() is useful when a service wants to map both success and failure into a unified outcome model. Retain the original error details for logging, retries, or recovery workflows.

## 6. whenComplete() and whenCompleteAsync()

Methods without the Async suffix typically run the action on the thread that completed the previous stage, or immediately on the registering thread if the stage is already complete. For Kafka send callbacks, assume the callback may run on a producer thread and keep it brief.

When time-consuming work is needed, use whenCompleteAsync() with a dedicated executor:

~~~java
@Configuration
public class AsyncConfiguration {
    @Bean(destroyMethod = "shutdown")
    public ExecutorService kafkaResultExecutor() {
        return Executors.newFixedThreadPool(4);
    }
}
~~~

~~~java
future.whenCompleteAsync((result, error) -> {
    if (error != null) {
        publishFailureMetric(event.eventId(), error);
    } else {
        persistPublishAudit(event.eventId(), result.getRecordMetadata());
    }
}, kafkaResultExecutor);
~~~

The executor should have bounded threads and queue capacity. If the queue fills up, the application must apply backpressure or reject work; do not create unbounded threads. On shutdown, stop the executor cleanly per its lifecycle and allow sufficient time for pending tasks to complete.

Do not share a small executor between callbacks that free producer resources and tasks that may block for long periods. If all threads are occupied by slow I/O, new callbacks queue up and accumulate.

## 7. Do Not Block Threads with get() or join() Unnecessarily

A CompletableFuture can be awaited synchronously:

~~~java
SendResult<String, OrderEvent> result = future.get();
SendResult<String, OrderEvent> result2 = future.join();
~~~

Both block the thread until the Future completes:

- get() throws InterruptedException and ExecutionException; the timeout overload also throws TimeoutException.
- join() throws CompletionException on failure and has no direct timeout overload.

On web request threads or listener threads, calling get()/join() on every send reduces concurrency, increases latency, and holds threads while the broker is slow. Prefer chaining with whenComplete(), thenApply(), or returning CompletableFuture to the caller if the framework supports it.

Blocking may be acceptable in small batch jobs, command-line tools, or a business boundary that genuinely requires acknowledgement before continuing. When used, set a timeout and handle interruption properly.

~~~java
try {
    SendResult<String, OrderEvent> result =
            kafkaTemplate.send("orders", orderId, event)
                    .get(10, TimeUnit.SECONDS);

    log.info("Sent at offset={}", result.getRecordMetadata().offset());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Interrupted while waiting for Kafka send", e);
} catch (ExecutionException e) {
    throw new KafkaPublishException("Kafka send failed", e.getCause());
} catch (TimeoutException e) {
    // Wait timeout expired for this thread; not enough evidence to conclude the record was not written.
    throw new KafkaPublishOutcomeUnknownException(event.eventId(), e);
}
~~~

## 8. Distinguishing Timeout Types

Timeouts exist at multiple layers. Confusing them can cause improper retries and duplicate events.

| Timeout | Layer | Meaning |
|---|---|---|
| max.block.ms | Kafka producer API | Bounds how long some send calls wait for metadata or buffer space; send() may block before returning a Future |
| request.timeout.ms | Kafka protocol/client | Bounds how long to wait for a response to a single request |
| delivery.timeout.ms | Kafka producer | Total time the producer allows for delivering a record, including batching, requests, and retries |
| Future.get(timeout) | Application thread | Only bounds how long the thread calling get() waits for the result |
| HTTP/web request timeout | Application boundary | Bounds how long a client or gateway waits for the application's request |

If get(timeout) throws TimeoutException, it does not cancel the Kafka send and does not prove the broker failed to write the record. The underlying Future can still complete afterward. Do not immediately send a new event solely because the waiting thread timed out.

CompletableFuture.orTimeout() can complete a Future with TimeoutException after the specified duration, but it does not cancel the in-flight Produce request in the Kafka client. If you need to bound caller wait time, separate the waiter's timeout from the original Future and continue observing the actual send outcome.

When the producer exhausts delivery.timeout.ms and the Future completes exceptionally, the application knows the producer failed to confirm delivery within the delivery budget. With network/timeout errors, broker-side state can be ambiguous during certain failure windows. Use stable event IDs, idempotent producers, and consumer-side deduplication to protect application-level retries.

## 9. Distinguishing Synchronous and Asynchronous Errors

Not all send errors surface inside whenComplete().

**Synchronous errors** can occur directly inside the send() call before a Future is returned. Examples include invalid template/producer configuration, a closed producer, or errors thrown immediately while preparing/serializing the record.

**Asynchronous errors** occur during sending after the call has returned a Future, such as broker unavailable, authorization failure, record too large, timeout, or request failure. These cause the Future to complete exceptionally.

Therefore, to catch both kinds of errors, wrap the send() call in try/catch and register handlers on the Future:

~~~java
public CompletableFuture<SendResult<String, OrderEvent>> publish(
        String orderId, OrderEvent event) {
    try {
        CompletableFuture<SendResult<String, OrderEvent>> future =
                kafkaTemplate.send("orders", orderId, event);

        return future.whenComplete((result, error) -> {
            if (error != null) {
                log.error("Asynchronous send failure: eventId={}",
                        event.eventId(), error);
            }
        });
    } catch (RuntimeException synchronousError) {
        log.error("Synchronous send failure: eventId={}",
                event.eventId(), synchronousError);
        return CompletableFuture.failedFuture(synchronousError);
    }
}
~~~

CompletableFuture.failedFuture() was added in Java 9. On Java 8, create a new CompletableFuture and call completeExceptionally(). Returning a failed Future gives callers a uniform handling path, though you should still distinguish the error source in logs/metrics for diagnostics.

When handling errors from dependent stages, exceptions may be wrapped in CompletionException or ExecutionException. To classify specific Kafka errors, unwrap getCause() down to the root cause before deciding on retries; do not classify solely by the wrapper class.

## 10. Error Classification and Retry Decisions

Do not retry all errors the same way. The Kafka producer already retries retriable errors internally per configuration; the application should only retry at the business layer after understanding the delivery outcome and bounding retries.

| Error Category | Example | Handling Approach |
|---|---|---|
| Configuration/serialization error | Wrong serializer, invalid payload | Fix contract/config; do not retry unchanged indefinitely |
| Authorization | No write permission on topic | Fix ACLs/credentials; rapid retries do not help |
| Record too large | RecordTooLargeException | Reduce payload or adjust limits intentionally |
| Broker temporarily unavailable | NotEnoughReplicas, network interruption | Producer can retry internally; monitor Future and delivery timeout |
| Synchronous application error | Template not ready or bad producer lifecycle | Fix lifecycle/config; do not treat as broker retry |
| Ambiguous timeout | Lost response or wait timeout expired | Do not generate a new event; use stable event ID and dedup |

Producer idempotence protects Produce request retries performed by the Kafka client within producer protocol scope. It does not deduplicate two separate send() calls from the application with the same payload, especially across process restarts or newly created producer instances. If the application retries a business operation, keep the event ID/command ID stable and design idempotent consumers.

## 11. Producer Configuration in Spring Boot

Illustrative configuration for a producer sending JSON:

~~~yaml
spring:
  kafka:
    bootstrap-servers:
      - broker-1:9092
      - broker-2:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      acks: all
      properties:
        enable.idempotence: true
        delivery.timeout.ms: 120000
        request.timeout.ms: 30000
        linger.ms: 5
~~~

Property names and binding support must be verified against your project's Spring Boot/Spring Kafka version. With Schema Registry or specialized serializers, substitute the corresponding serializer and config; a JSON serializer does not by itself replace a schema-governed data contract.

Key properties:

| Property | Role |
|---|---|
| acks | Broker acknowledgement condition; all waits for ISR per Kafka semantics |
| enable.idempotence | Helps the producer handle retries without creating duplicates from protocol retries within supported scope |
| delivery.timeout.ms | Total producer deadline for delivering a record |
| request.timeout.ms | Deadline for a single broker request |
| linger.ms | Time to accumulate batches before sending when a batch is not yet full |
| batch.size | Target batch size per partition |
| max.block.ms | Wait limit for metadata/buffer in certain synchronous producer operations |

Do not set timeouts arbitrarily without checking latency, throughput, replication, and SLAs. delivery.timeout.ms must be compatible with request.timeout.ms and linger.ms according to the Kafka client version's requirements.

## 12. An Event-Publishing Service with Clear Result Handling

The service below returns a Future to the caller, logs metadata on success, and preserves errors so the caller can decide on retries or failure reporting:

~~~java
@Service
public class OrderEventPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(OrderEventPublisher.class);

    private final KafkaTemplate<String, OrderEvent> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, OrderEvent> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<PublishReceipt> publish(OrderEvent event) {
        try {
            return kafkaTemplate.send("orders", event.orderId(), event)
                    .thenApply(result -> {
                        RecordMetadata metadata = result.getRecordMetadata();
                        log.info(
                                "Published eventId={} topic={} partition={} offset={}",
                                event.eventId(),
                                metadata.topic(),
                                metadata.partition(),
                                metadata.offset());

                        return new PublishReceipt(
                                event.eventId(),
                                metadata.topic(),
                                metadata.partition(),
                                metadata.offset());
                    })
                    .whenComplete((receipt, error) -> {
                        if (error != null) {
                            log.error("Publish failed for eventId={}",
                                    event.eventId(), error);
                        }
                    });
        } catch (RuntimeException e) {
            log.error("Could not start publish for eventId={}", event.eventId(), e);
            return CompletableFuture.failedFuture(e);
        }
    }
}
~~~

This example assumes OrderEvent has orderId() and eventId(), and PublishReceipt is an application-defined DTO. In Java 8 projects, replace failedFuture() by creating a Future and calling completeExceptionally().

Callers can chain without blocking:

~~~java
publisher.publish(event)
        .thenAccept(receipt -> metrics.markPublished(receipt.eventId()))
        .exceptionally(error -> {
            metrics.markPublishFailed(event.eventId());
            return null;
        });
~~~

If the service only records metrics, keep the callback brief. If it needs to write an audit log to a database, define clear semantics for what happens when the database write fails after Kafka has acked; audit logging failures should not cause the application to re-publish the event as if Kafka had not received it if that would create business duplicates.

## 13. Do Not Treat Future Success as End-to-End Business Completion

A successful Future confirms the producer received an acknowledgement according to Kafka settings. It does not prove:

- The consumer group has received the record.
- The consumer has deserialized and processed it successfully.
- Downstream database or HTTP side effects have committed.
- The event was processed in business order.
- A multi-service workflow has completed.

If an HTTP API returns success after a Kafka ack, there is no default transaction spanning both. If business requirements demand returning success only after downstream processing, design acknowledgement events, request/reply, or dedicated workflow state; do not interpret RecordMetadata as the final business outcome.

When events must not be lost between a database and Kafka, consider transactional outbox. When consumers must resist duplicates on replay, use an inbox/idempotency key. KafkaTemplate and CompletableFuture only manage send outcomes on the producer side.

## 14. Ordering, Batching, and Flushing

KafkaTemplate relies on KafkaProducer's producer batching and accumulator. Sending asynchronously allows the producer to batch multiple records per partition, improving throughput. Calling flush() after every send() generally defeats batching and increases small requests.

Ordering is guaranteed within a single partition by the order records are appended by the broker. If ordering by orderId is needed, use orderId as the key and ensure a stable partitioning strategy. Do not infer global ordering from Future completion order: callbacks from different partitions may complete in different orders.

Only call flush() at boundaries where all enqueued sends must finish, such as before a batch job exits. In long-running services, let ProducerFactory manage the producer and batching; on shutdown, Spring's lifecycle closes the producer according to configuration.

## 15. Observability for Send Results

To diagnose send failures, monitor:

| Metric/Log | Purpose |
|---|---|
| Send success/failure count | Success and failure rates |
| Send latency | Time from send call until Future completion |
| Timeout and retriable error rate | Distinguish broker/network issues from data errors |
| Topic/partition/offset | Trace exact location of acknowledged records |
| Event ID/correlation ID | Correlate producer with consumers and external systems |
| Buffer pool wait / producer metrics | Detect producer backpressure |
| Record size | Detect oversized payloads or abnormal growth |

Do not log full payloads if they contain PII, tokens, or payment data. Use event IDs and correlation IDs for tracing; Kafka metadata is sufficient to locate the record without logging sensitive content.

## 16. Common Mistakes

- **Ignoring the Future:** asynchronous errors go unobserved and events may never be confirmed by the broker.
- **Catching exceptions only around the callback:** synchronous errors thrown inside send() can escape before a Future is returned.
- **Calling get() on every request:** web threads block, reducing throughput and inflating tail latency.
- **Retrying immediately when get(timeout) expires:** the original Future may still succeed; a second request can produce an application-level duplicate send.
- **Assuming Future success means the consumer finished processing:** metadata only reflects producer acknowledgement.
- **Doing heavy work in callbacks:** can block the send-completion thread and delay other callbacks.
- **Using exceptionally() to return null and report success:** masks send failures and prevents retries/alerts.
- **Calling flush after every record:** undermines batching and throughput.
- **Closing KafkaTemplate's internal producer:** breaks the producer lifecycle managed by ProducerFactory.
- **Confusing producer idempotence with business deduplication:** two application send() calls can still produce two distinct records.

## 17. Implementation Checklist

- [ ] Use a Spring-managed KafkaTemplate and reuse it.
- [ ] Choose a send() overload suited to key, partition, timestamp, and headers.
- [ ] Observe CompletableFuture; never ignore send outcomes.
- [ ] Catch both synchronous errors around send() and asynchronous errors in the Future.
- [ ] Read RecordMetadata to trace topic, partition, offset, and timestamp.
- [ ] Keep callbacks short; use whenCompleteAsync() with a bounded executor for heavy work.
- [ ] Avoid get()/join() on request threads unless waiting is genuinely required.
- [ ] Distinguish max.block.ms, request.timeout.ms, delivery.timeout.ms, and Future waiter timeouts.
- [ ] Do not treat TimeoutException from get(timeout) as proof the record was not written.
- [ ] Retry with error classification, backoff, and stable event IDs; do not mint new keys for the same operation.
- [ ] Configure acks, idempotence, batching, and timeouts per SLA.
- [ ] Do not close the internal producer; let ProducerFactory/Spring manage lifecycle.
- [ ] Monitor send latency, failure rate, retries, producer buffers, and record sizes.
- [ ] Test broker unavailable, serialization errors, timeouts, and shutdown.

KafkaTemplate provides a send API suited to Spring applications, while CompletableFuture lets you handle results without blocking threads. Combining proper callbacks, metadata logging, error handling, and timeout semantics allows a service to know which records the broker acknowledged and react appropriately on send failures. Remember that Future success is a producer-side acknowledgement; downstream business guarantees beyond Kafka must be designed and monitored separately.
