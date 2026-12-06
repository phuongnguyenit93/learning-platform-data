# Bridging to Kafka or RabbitMQ and Message Acknowledgement Boundaries

RSocket often serves as the real-time communication layer between applications and services, while Kafka or RabbitMQ handles buffering, distribution, and message processing across systems. A bridge connects both sides: receiving requests or streams from RSocket and publishing them to a message broker; in the opposite direction, the bridge consumes messages from the broker and turns them into RSocket interactions to a receiving service.

The hardest part is not calling KafkaTemplate or RabbitTemplate. The critical issue is defining exactly **who is acknowledging what**. An RSocket response, a Kafka producer acknowledgement, a Kafka consumer offset commit, a RabbitMQ publisher confirm, and a RabbitMQ consumer acknowledgement are signals at different boundaries. Returning an ACK too early can cause the system to report success while the broker has not accepted the message or the business logic has not processed it.

This lesson guides you through designing a bridge for both Kafka and RabbitMQ, defining ACK boundaries in each direction, handling retries and duplicates, controlling backpressure, and testing failure scenarios between RSocket and the broker.

## Learning Objectives

After this lesson, you will be able to:

- Describe a bidirectional bridge architecture between RSocket and message brokers.
- Distinguish RSocket responses from broker confirms and consumer acknowledgements.
- Return an RSocket response after Kafka or RabbitMQ confirms publishing.
- Commit Kafka offsets after downstream processing succeeds.
- ACK RabbitMQ deliveries after downstream processing succeeds.
- Configure Kafka producer idempotence, acks, and consumer offset commits.
- Use RabbitMQ publisher confirms, returns, and manual consumer acknowledgements.
- Design an event envelope with event ID, key, and correlation ID.
- Handle retries, dead-letter queues/topics, and duplicates via idempotency.
- Understand transaction limits and why a bridge does not automatically provide end-to-end exactly-once semantics.
- Apply backpressure, bound in-flight messages, and test failure boundaries.

## 1. Where the Bridge Fits in the Architecture

The bridge is an adapter at the boundary between the real-time protocol and the messaging system. It translates envelopes, routes, serialization, and acknowledgement policies; RSocket controllers should not embed broker management, retry, or offset logic directly.

~~~mermaid
flowchart LR
    C["RSocket clients"] --> R["RSocket endpoint"]
    R --> A["Bridge application service"]
    A --> P["Kafka producer / Rabbit publisher"]
    P --> B["Kafka / RabbitMQ"]
    B --> K["Kafka listener / Rabbit consumer"]
    K --> D["Bridge application service"]
    D --> S["RSocket requester"]
    S --> X["RSocket service"]
~~~

Two main flows:

1. **RSocket → broker**: the client sends a command or event; the bridge authenticates, validates the data, publishes the message, and may return a receipt once the broker confirms.
2. **Broker → RSocket**: the bridge receives a message; invokes the RSocket service; and acknowledges the broker message only after downstream completes according to the chosen contract.

The bridge can run inside the same application as the RSocket server or as a separate service. A separate service typically helps isolate load, broker credentials, and consumer lifecycles from real-time endpoints.

### 1.1. Choosing the RSocket Interaction Model

| Need | Suitable interaction | Response meaning |
|---|---|---|
| Send a command and know the broker received it | Request-response | Return receipt after broker confirm/ack |
| Send a best-effort event without needing a receipt | Fire-and-forget | No response payload |
| Send one request and receive multiple results | Request-stream | Each item has its own semantics |
| Send multiple commands and receive multiple results | Request-channel | Both streams can run concurrently |

If the client needs to know the broker received the message, use request-response. Fire-and-forget has no response payload to carry publisher confirmation back to the client. Do not describe an FNF send as a durably persisted message.

## 2. Acknowledgement Boundaries: Five Non-Interchangeable Signals

A bridge system can have several consecutive ACKs. Each ACK proves only that one specific step completed:

| Signal | Sender → Receiver | What does it confirm? |
|---|---|---|
| RSocket response | Responder → requester | The handler returned a result per the application contract |
| Kafka producer acknowledgement | Kafka broker → producer | The record was accepted by the broker per the acks configuration |
| Kafka offset commit | Consumer → Kafka broker | The consumer group persisted the next position to read |
| RabbitMQ publisher confirm | RabbitMQ broker → publisher | The broker took responsibility for the publish |
| RabbitMQ consumer ACK | Consumer → RabbitMQ broker | The delivery was processed by the consumer and can be removed from the queue |

RabbitMQ publisher confirms and consumer acknowledgements are independent mechanisms. Publisher confirm has no knowledge of whether a consumer processed the message; consumer ACK has no knowledge of whether the publisher received a confirm.

### 2.1. Bidirectional Illustration

~~~mermaid
sequenceDiagram
    participant C as RSocket client
    participant G as Bridge
    participant B as Broker
    participant W as Worker
    C->>G: Request publish(eventId)
    G->>B: Publish event
    B-->>G: Producer ACK / Publisher Confirm
    G-->>C: RSocket receipt
    B->>W: Deliver event
    W->>G: Process message
    G->>C: RSocket request-response
    C-->>G: Application receipt
    G-->>B: Consumer ACK / Offset commit
~~~

The diagram illustrates the two publish and consume boundaries. In a real deployment, the inbound RSocket client and the outbound RSocket service may be two different applications.

### 2.2. Defining What a Receipt Means

A receipt should clearly state the level of completion:

- ACCEPTED_BY_BRIDGE: the bridge received the request and enqueued it into its processing pipeline.
- PUBLISHED_TO_BROKER: the broker confirmed the publish per configuration.
- PROCESSED_BY_CONSUMER: the consumer or target service completed business processing.

Do not use a single generic status such as SUCCESS for all three levels. If the RSocket client needs to know the consumer processed the message, publisher confirm is not enough; a result response or event from the consumer is required.

## 3. Designing a Shared Event Envelope

Kafka and RabbitMQ distribute messages differently, yet the bridge should standardize an envelope at the application layer:

~~~java
public record IntegrationEvent<T>(
        String eventId,
        String eventType,
        int schemaVersion,
        String aggregateKey,
        String tenantId,
        String correlationId,
        Instant occurredAt,
        T payload) {
}
~~~

Field meanings:

| Field | Purpose |
|---|---|
| eventId | Stable ID to deduplicate on retries or redeliveries |
| eventType | Business event name |
| schemaVersion | Schema version for forward/backward compatibility |
| aggregateKey | Key for preserving entity-level ordering if the broker supports it |
| tenantId | Data boundary and authorization |
| correlationId | Links the RSocket request with messages and downstream traces |
| occurredAt | Time the business event occurred |
| payload | Business data |

Preserve eventId across all retries. Generating a new ID on each resend prevents consumers from recognizing two messages as the same event.

Do not place bearer tokens, secrets, or the full security context inside the event. Convert verified identity into the minimal business attributes the consumer is allowed to receive.

## 4. RSocket → Kafka Direction

With Spring for Apache Kafka, KafkaTemplate.send(...) returns CompletableFuture<SendResult<K,V>>. The future completes when the producer receives the send outcome per the Kafka producer configuration. You can wrap the future in a Mono so the RSocket handler returns a receipt only after publishing completes.

Example:

~~~java
@Controller
public class EventPublishController {

    private final KafkaTemplate<String, IntegrationEvent<?>> kafkaTemplate;

    public EventPublishController(
            KafkaTemplate<String, IntegrationEvent<?>> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    @MessageMapping("events.publish")
    public Mono<PublishReceipt> publish(
            IntegrationEvent<?> event) {

        ProducerRecord<String, IntegrationEvent<?>> record =
                new ProducerRecord<>(
                        "integration.events",
                        event.aggregateKey(),
                        event);

        return Mono.defer(() ->
                Mono.fromFuture(kafkaTemplate.send(record)))
                .map(result -> new PublishReceipt(
                        event.eventId(),
                        result.getRecordMetadata().topic(),
                        result.getRecordMetadata().partition(),
                        result.getRecordMetadata().offset(),
                        "PUBLISHED_TO_BROKER"));
    }
}
~~~

Mono.defer delays the send call until subscription. If the producer future fails, the Mono emits an error and the RSocket handler does not return a successful receipt.

The receipt above proves only that the Kafka producer received publish confirmation. It does not prove a consumer processed the record. If final business confirmation is needed, design a reply topic, a request/reply correlation flow, or a separate RSocket callback.

### 4.1. Producer Durability and Idempotence

Example producer configuration:

~~~yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        enable.idempotence: true
~~~

acks controls which confirmation level the producer waits for:

| Value | Behavior |
|---|---|
| 0 | Does not wait for broker ACK; no certainty the broker received the record |
| 1 | Waits for the leader to write the record to its local log |
| all | Waits for in-sync replicas per broker configuration to acknowledge |

enable.idempotence=true helps the Kafka producer avoid duplicate writes caused by producer-level retries. Idempotence requires acks=all, retries greater than 0, and an appropriate max.in.flight.requests.per.connection limit. Modern Kafka enables idempotence by default when no conflicting settings exist, though declaring it explicitly makes the policy clearer.

An idempotent producer does not replace the application's eventId. If the client times out after the broker wrote the record and resends the request as a new producer operation, the bridge must deduplicate by event ID or rely on consumer-side idempotency.

### 4.2. Does Fire-and-Forget Fit?

If the RSocket client sends fire-and-forget, the handler can receive the payload and publish the message. However, the requester receives no response payload to tell whether the publisher future succeeded or failed. If broker acknowledgement is part of the business contract, request-response fits better.

Fire-and-forget can be used for best-effort telemetry, metrics, or events where the caller does not need to know the publish outcome. In that case, track publish failures via logs, metrics, and internal retries; never tell the caller that the broker persisted the message.

## 5. RSocket → RabbitMQ Direction

RabbitMQ provides publisher confirms so publishers know the broker took responsibility for a message. With Spring AMQP, RabbitTemplate supports CorrelationData containing a future for the confirm result.

To receive both confirms and notifications of unroutable messages, configure:

~~~java
CachingConnectionFactory connectionFactory =
        new CachingConnectionFactory("localhost");

connectionFactory.setPublisherConfirmType(
        ConfirmType.CORRELATED);
connectionFactory.setPublisherReturns(true);

RabbitTemplate rabbitTemplate =
        new RabbitTemplate(connectionFactory);

rabbitTemplate.setMandatory(true);
~~~

mandatory=true lets the broker return messages that cannot find a destination queue. publisherReturns=true enables returns on the connection factory; ConfirmType.CORRELATED enables correlated publisher confirms.

Example turning confirm into a Mono:

~~~java
public Mono<PublishReceipt> publish(
        IntegrationEvent<?> event) {

    return Mono.defer(() -> {
        CorrelationData correlation =
                new CorrelationData(event.eventId());

        rabbitTemplate.convertAndSend(
                "integration.exchange",
                "events." + event.eventType(),
                event,
                correlation);

        return Mono.fromFuture(correlation.getFuture())
                .flatMap(confirm -> {
                    if (!confirm.isAck()) {
                        return Mono.error(
                                new BrokerPublishException(
                                        confirm.getReason()));
                    }

                    ReturnedMessage returned =
                            correlation.getReturned();
                    if (returned != null) {
                        return Mono.error(
                                new UnroutableMessageException(
                                        returned.getReplyText()));
                    }

                    return Mono.just(new PublishReceipt(
                            event.eventId(),
                            "PUBLISHED_TO_BROKER"));
                });
    });
}
~~~

The example uses CorrelationData.getFuture() to wait for confirmation without blocking threads. When both confirms and returns are enabled, Spring AMQP guarantees returned-message info is populated before the confirm future completes. Therefore, check both confirm.isAck() and correlation.getReturned().

A publisher confirm ACK does not prove a consumer processed the message. It only confirms that the broker took responsibility for publishing per RabbitMQ semantics. If a message is unroutable and mandatory is enabled, the publisher must handle returns separately.

### 5.1. Handling Publish Timeouts

If the bridge does not receive a confirm before timeout, the outcome may be unknown: the broker might have accepted the message while the confirm was lost on the way back. Retrying can create duplicates. Keep the event ID stable, store correlation IDs, and make consumers idempotent.

Do not treat a timeout as proof that the broker never received the message. It is an UNKNOWN state requiring safe retries or status lookup by event ID.

## 6. Kafka → RSocket Direction and Offset Commit Boundaries

Kafka consumers track read position per partition. A committed offset is the next position the consumer will read on restart. If committed before downstream finishes, the process can lose messages on crash. If committed after downstream finishes but a crash happens before committing, the record can be redelivered.

Starting with Spring Kafka 3.2, `@KafkaListener` supports asynchronous return types such as `Mono<?>` and `CompletableFuture<?>`. The container automatically switches to manual ack semantics for async returns and acknowledges the record when the async result completes successfully.

Example bridge consumer calling RSocket request-response:

~~~java
@Component
public class KafkaToRSocketBridge {

    private final RSocketRequester requester;

    public KafkaToRSocketBridge(RSocketRequester requester) {
        this.requester = requester;
    }

    @KafkaListener(
            topics = "integration.events",
            groupId = "rsocket-bridge")
    public Mono<Void> forward(
            IntegrationEvent<?> event) {

        return requester
                .route("events.ingest")
                .data(event)
                .retrieveMono(DeliveryReceipt.class)
                .then();
    }
}
~~~

When the RSocket service returns a successful response, the Mono completes and Spring Kafka can ACK/commit the offset. If the RSocket request errors or times out, the Mono emits an error; the container error handler decides whether to retry or recover. Do not swallow errors with onErrorResume(error -> Mono.empty()) if doing so causes the container to treat the message as successfully processed.

The DeliveryReceipt contract must be clearly defined. If the target service returns a response immediately upon receiving the request, the offset commit proves only receipt. If the service returns a receipt after durable persistence or business completion, the offset commit carries a stronger guarantee.

### 6.1. Choosing AckMode and Error Handler

Spring Kafka supports several commit modes:

| AckMode | Commit timing |
|---|---|
| RECORD | After the listener finishes each individual record |
| BATCH | After processing all records in a poll |
| TIME / COUNT | When time or count thresholds are reached |
| MANUAL | Listener requests acknowledgement; container applies batch semantics |
| MANUAL_IMMEDIATE | Commits immediately when acknowledge is called on the consumer thread |

With async listeners returning Mono or CompletableFuture, Spring Kafka automatically uses manual acknowledgement semantics and completes the ACK based on the async result. When the async result fails, retry/recovery depends on the container error handler.

DefaultErrorHandler can retry with backoff and route failed records to a dead-letter topic using DeadLetterPublishingRecoverer. Define a poison-message policy: bounded retries, DLT, alerting, and a replay process. Infinite retries can block the partition and build a backlog.

When using async listeners, note that asynchronous execution may complete side effects for records in the same partition out of order. If business logic depends on key ordering, bound concurrency or use an appropriately serialized listener.

## 7. RabbitMQ → RSocket Direction and Consumer ACK

RabbitMQ consumer acknowledgements confirm that a delivery has been processed. With manual ACK, unacknowledged messages can be requeued if the channel or connection closes. Consumers must therefore tolerate redeliveries and process idempotently.

Spring AMQP allows `@RabbitListener` to return `Mono<?>` or `CompletableFuture<?>`. When using async return types, the listener container must use AcknowledgeMode.MANUAL; the container ACKs when the async result completes successfully and NACKs when it fails per error policy.

Example:

~~~java
@RabbitListener(
        queues = "integration.events",
        ackMode = "MANUAL")
public Mono<Void> forward(
        IntegrationEvent<?> event) {

    return requester
            .route("events.ingest")
            .data(event)
            .retrieveMono(DeliveryReceipt.class)
            .then();
}
~~~

If the RSocket service returns a successful response, the Mono completes and the container ACKs the delivery. If the request errors, the container handles NACK/requeue or dead-lettering based on exceptions, defaultRequeueRejected, and the error handler.

Do not ACK immediately upon receiving a message while downstream work is still running. If you ACK before the RSocket call finishes and the process crashes, the message is removed from the queue and redelivery is lost.

### 7.1. Prefetch and Bounding In-Flight Work

RabbitMQ prefetch limits how many unacknowledged deliveries the broker may push to a consumer. Too large a prefetch increases in-memory messages and in-flight work. Too low a prefetch can reduce throughput.

Choose prefetch based on:

- Average and p95/p99 RSocket processing duration.
- Concurrent requests that downstream can sustain.
- Payload sizes.
- Number of consumers and concurrency.
- How strictly message ordering must be preserved.

For large messages or sequential processing requirements, lower prefetch. Never use auto-ack for bridges requiring delivery guarantees; that mode trades safety for throughput.

## 8. Placing ACK Boundaries Correctly in Both Directions

Key design rules:

| Flow | When to return ACK? | What the ACK proves |
|---|---|---|
| RSocket → Kafka | After the Kafka producer future succeeds | The broker acknowledged the record |
| RSocket → RabbitMQ | After publisher confirm and return check | The broker confirmed publish and the message was not returned |
| Kafka → RSocket | After RSocket request-response succeeds | Downstream completed per the receipt contract |
| RabbitMQ → RSocket | After RSocket request-response succeeds | Downstream completed per the receipt contract |

If the RSocket client only needs the bridge to accept the command, you can return ACCEPTED_BY_BRIDGE before broker publishing finishes, provided you persist state and offer a way to query the outcome. Never label that as PUBLISHED_TO_BROKER.

If the RSocket response is lost after the broker confirmed publishing, the client may resend. The bridge needs an idempotency key to avoid creating duplicate business events.

## 9. Idempotency, Duplicates, and the Inbox Pattern

At-least-once delivery is the common choice in reliable messaging systems. That means messages can be redelivered when a consumer crashes or an ACK/offset commit is lost. Consumers must handle duplicates safely.

The Inbox pattern records processed eventIds in the same transaction as the business state change:

~~~text
BEGIN TRANSACTION
  INSERT INTO processed_messages(event_id)
    -- unique constraint on event_id
  APPLY business state change
COMMIT
ACK broker / commit offset
~~~

If the eventId already exists, the consumer skips duplicate side effects while still completing the delivery per policy. Writing the inbox record and updating business state must share the same database transaction if you want to prevent one side succeeding while the other fails.

Idempotency is needed in both directions:

- RSocket client retries a command after a timeout.
- Bridge retries publishing after missing a confirm.
- Kafka or RabbitMQ redelivers a message.
- RSocket service succeeds, yet the bridge crashes before committing the offset/ACK.

## 10. Outbox Pattern When Emitting Events from a Database

A common bug is updating the database and publishing to the broker in the same method without a shared transaction. If the database commits and publishing fails, state changed while the event is lost. If publishing succeeds and the database rolls back, the broker holds an event for a change that never occurred.

The Outbox pattern writes the business change and the event inside the same database transaction:

~~~mermaid
flowchart TD
    A["Business command"] --> T["DB transaction"]
    T --> D["Update business tables"]
    T --> O["Insert outbox event"]
    T --> C["Commit"]
    C --> P["Outbox publisher"]
    P --> B["Kafka / RabbitMQ"]
    B --> M["Mark outbox row published"]
~~~

A publisher reads unpublished outbox rows, emits the messages, and marks them published after broker confirmation. If the publisher crashes after the broker receives the message but before marking the row, it will publish again; consumers still need idempotency.

Kafka transactions can guarantee atomicity across Kafka records and Kafka offsets within a consume-transform-produce workflow. They do not automatically create a distributed transaction spanning RSocket, RabbitMQ, or external databases.

## 11. Kafka Transactions and Exactly-Once Limits

Spring Kafka supports KafkaTransactionManager, transactional listener containers, and local transactions on KafkaTemplate. You can configure transactionIdPrefix so the producer factory creates transactional producers.

Transactions fit when:

- A consumer reads records from Kafka.
- The application processes them and writes one or more new records to Kafka.
- Input offsets are included in the same Kafka transaction.
- On commit, output records and input offsets commit together.

Transactions do not cover an RSocket call outside Kafka. If a consumer calls an RSocket service successfully and the Kafka transaction then aborts, the record may be re-read and the RSocket service may receive the request again. Use an idempotency key or inbox at the target service.

Do not claim a bridge provides end-to-end exactly-once semantics just because the Kafka producer enables idempotence or transactions. Exactly-once always has a specific scope and must be described alongside all participating systems.

## 12. Retries, Dead-Lettering, and Unrecoverable Errors

Not all errors should be retried the same way:

| Error category | Examples | Handling |
|---|---|---|
| Transient error | Broker unavailable, network timeout, rate limit | Retry with exponential backoff and jitter |
| Validation error | Invalid schema, missing required fields | Do not retry infinitely; send to DLT/DLQ |
| Authorization error | Expired token, unauthorized tenant | Reject and record safely; do not retry blindly |
| Downstream error | RSocket service temporarily unavailable | Bounded retries, circuit breaker, and backoff |
| Unknown outcome | Timeout after request may already have executed | Retry with the same event ID and idempotency |

With Kafka, use DefaultErrorHandler and DeadLetterPublishingRecoverer or non-blocking retry topics. With RabbitMQ, configure dead-letter exchanges/queues, TTL, or retry queues according to topology. Avoid immediate unbounded requeues because poison messages can create a tight loop.

DLT/DLQ messages should retain original metadata such as event ID, correlation ID, source topic/queue, retry count, and failure reason. Have a controlled replay procedure and avoid replaying messages that already caused partial side effects.

## 13. Backpressure and In-Flight Bounds

RSocket supports network-level Reactive Streams demand for request-stream and channel. Kafka and RabbitMQ have their own throttling mechanisms, yet you should not assume brokers automatically understand RSocket demand.

The bridge must connect both mechanisms using concurrency bounds:

- Kafka: tune listener concurrency, max records per poll, async processing, and commit strategy.
- RabbitMQ: tune prefetch, consumer concurrency, and manual ACK.
- RSocket: use request-stream/channel, bound pending requests, and set timeouts.
- Application: use flatMap with bounded concurrency or concatMap when ordering is required.

Example batch processing with bounded concurrency:

~~~java
Flux<DeliveryReceipt> forwardBatch(
        Flux<IntegrationEvent<?>> events) {

    return events.flatMap(
            event -> requester
                    .route("events.ingest")
                    .data(event)
                    .retrieveMono(DeliveryReceipt.class),
            16);
}
~~~

flatMap(..., 16) allows at most 16 concurrent downstream requests in this pipeline. If ordering is required, use concatMap or partition by aggregate key. Do not raise concurrency unboundedly trying to keep up with the broker, as that merely shifts the backlog from the broker into the heap of the bridge or target service.

## 14. Ordering and Partition/Routing Keys

Kafka guarantees ordering within a partition. Use aggregateKey as the record key so events for the same entity land in the same partition. RabbitMQ ordering depends on queues, consumer concurrency, prefetch, redeliveries, and processing logic; do not assume multiple consumers preserve business processing order.

An RSocket channel can also process concurrently if the handler uses flatMap. If business logic requires ordering:

- Keep the same aggregate key or routing key.
- Limit processing to a single stream per key.
- Use concatMap or a key-partitioned executor.
- Avoid async retries that let a later event finish before an earlier one.
- Design sequence numbers to detect late or missing events.

## 15. Schema, Metadata, and Tracing

Broker messages must carry enough metadata to trace across the bridge:

- eventId: immutable identifier of the message.
- correlationId: links back to the initial RSocket request.
- causationId: event or command that caused the current event.
- traceparent: W3C trace context if distributed tracing is used.
- contentType and schemaVersion: how to decode the payload.
- tenantId: authenticated data scope.

Do not use broker headers to replace a schema contract. Manage schema compatibility, evolution rules, and how consumers handle newer or older versions.

When logging, include event ID, topic/queue, partition/offset or routing key, correlation ID, and ACK outcome. Never log full sensitive payloads or credentials.

## 16. Testing Acknowledgement Boundaries

Testing only the happy path is insufficient. Simulate crashes or timeouts at every boundary:

1. RSocket request reaches the bridge, but the bridge stops before publishing.
2. Broker receives the message, but the producer confirm/ACK is lost.
3. Producer confirm succeeds, but the RSocket response is lost.
4. Consumer receives the message, but stops before calling RSocket.
5. RSocket service succeeds, but the response is lost.
6. Downstream returns an error and the broker needs to retry.
7. Retries exceed the limit and the message goes to DLT/DLQ.
8. Consumer ACK or Kafka offset commit fails.
9. Message is redelivered and the inbox recognizes the already-processed event ID.
10. Multiple events with the same aggregate key preserve required ordering.
11. Broker rate exceeds downstream capacity and the bridge maintains in-flight bounds.

### 16.1. Testing Asynchronous Kafka Listeners

Spring Kafka allows listeners to return Mono. Verify:

- When the Mono completes, the offset is acknowledged per container semantics.
- When the Mono errors, the error handler executes retry or recovery.
- When the container stops, in-flight async results are managed within the shutdown timeout.
- Downstream side effects are idempotent because records may be redelivered.

### 16.2. Testing RabbitMQ Publishers and Consumers

Test the publisher:

- Confirm ACK when the broker accepts the message.
- Confirm NACK or channel errors propagate as errors.
- Unroutable messages are returned when mandatory and returns are enabled.

Test the consumer:

- ACK occurs only after downstream RSocket completes per contract.
- Transient failures lead to requeue/retry per policy.
- Poison messages are dead-lettered after permitted attempts.
- Channel closure while a delivery is unacked leads to redelivery.

## 17. Common Mistakes

### Returning RSocket Response Immediately After Calling send

Publishing is typically asynchronous. Returning a receipt before the producer future or publisher confirm finishes reports success prematurely.

### Using Fire-and-Forget While Expecting a Broker ACK

FNF returns no response payload. Use request-response if the client needs confirmation that the broker acknowledged publishing.

### Confusing Publisher Confirm with Consumer ACK

Publisher confirm only confirms the broker accepted the publish. Consumer ACK confirms the delivery was processed on the consumer side.

### Committing Kafka Offsets Before Downstream Completes

If the process crashes after committing but before RSocket processes the message, the record can drop out of processing. Commit only after completion per contract.

### ACKing RabbitMQ Immediately Upon Delivery

If you ACK before side effects complete, downstream failures can lose the message. Use manual ACK or async listener completion.

### Swallowing Exceptions and Returning Mono.empty()

The container may treat processing as successful and commit/ACK the message. Let errors reach the error handler when retries or dead-lettering are required.

### Retrying with a New Event ID

Consumers cannot detect duplicates. Keep the event ID stable across all retries.

### Relying on One Broker's Exactly-Once for the Entire Bridge

Kafka transactions do not cover RabbitMQ, databases, or RSocket services. Use outbox/inbox and idempotent consumers at boundaries outside the transaction.

### Unbounded Buffers

The bridge can accumulate messages when downstream slows down. Bound concurrency, prefetch, timeouts, and queue capacity.

## 18. Bridge Design Checklist

Before deploying to production, verify:

1. The event envelope has a stable event ID, key, correlation ID, and schema version.
2. The RSocket contract distinguishes ACCEPTED_BY_BRIDGE, PUBLISHED_TO_BROKER, and PROCESSED_BY_CONSUMER.
3. RSocket request-response returns the broker receipt only after producer confirm/ack completes.
4. FNF is used only when the caller needs no receipt.
5. Kafka producer uses acks and idempotence matching required durability.
6. Kafka consumer commits offsets only after downstream completes per contract.
7. RabbitMQ publisher confirms and returns are enabled when publish verification is required.
8. RabbitMQ consumer uses manual/async ACK after successful processing.
9. Retries have backoff, attempt limits, and DLT/DLQ.
10. Consumers are idempotent to tolerate redeliveries and unknown outcomes.
11. Outbox/inbox is used when coordinating databases with brokers.
12. Exactly-once end-to-end is not claimed if transactions do not span all systems.
13. Backpressure and in-flight concurrency are bounded.
14. Key-based ordering is preserved where business logic requires it.
15. Crashes, timeouts, lost confirms, duplicates, and retries are tested.
16. Metrics track publish confirm latency, consumer lag, unacked deliveries, retries, and DLT/DLQ.

## 19. Summary

A bridge between RSocket and Kafka/RabbitMQ must clearly define acknowledgement boundaries at every step. In the RSocket-to-broker direction, return the PUBLISHED_TO_BROKER receipt only after the Kafka producer or RabbitMQ publisher confirms publishing. In the broker-to-RSocket direction, commit the Kafka offset or ACK the RabbitMQ delivery only after downstream completes per the chosen contract.

Kafka producer ACK, Kafka consumer offset commit, RabbitMQ publisher confirm, RabbitMQ consumer ACK, and RSocket response each have distinct meanings. They do not form a single end-to-end transaction. To tolerate timeouts, crashes, and redeliveries, keep event IDs stable, build idempotent consumers, consider outbox/inbox, bound concurrency, and test every failure boundary. This design keeps the bridge reliable while leveraging RSocket's real-time communication and the broker's message distribution capabilities.

## References

- [Spring Framework Reference — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring for Apache Kafka — Message Listener Containers and Offset Commits](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html)
- [Spring for Apache Kafka — Asynchronous @KafkaListener Return Types](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/async-returns.html)
- [Apache Kafka — Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Spring for Apache Kafka — Transactions](https://docs.spring.io/spring-kafka/reference/kafka/transactions.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html)