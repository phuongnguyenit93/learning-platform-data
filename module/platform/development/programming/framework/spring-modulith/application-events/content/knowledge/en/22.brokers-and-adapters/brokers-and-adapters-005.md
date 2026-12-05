# Acknowledgement

Sending an event does not mean the receiving side has persisted and processed it successfully. A producer may only know that the broker received the request; the broker may have stored the message while the consumer has not read it yet; the consumer may have read it while the business transaction has not committed yet. An acknowledgement is a confirmation signal at a specific boundary in the event delivery flow.

When designing communication between Spring Modulith modules and external systems, you must distinguish between producer confirmation, broker confirmation, consumer confirmation, and internal publication completion state. Each confirmation type protects a different failure interval. Mistaking one signal for proof of end-to-end completion can cause the system to lose events or create duplicate side effects on retry.

This lesson describes acknowledgement boundaries, how to configure producers and consumers per broker, how to combine acknowledgements with the Event Publication Registry and transactional outbox, as well as retry, idempotency, observability, and testing strategies.

## 1. What Does an Acknowledgement Confirm?

An event flow passes through multiple steps:

1. The application creates an event after a business state change.
2. The producer sends a message to the broker.
3. The broker confirms receipt or storage of the message according to configuration.
4. The consumer reads the message.
5. The consumer executes business side effects.
6. The consumer confirms processing so the broker can advance to the next message or remove the message from the queue.

No single acknowledgement covers all of these steps. You must identify exactly who sends the confirmation, which operation it confirms, and which condition counts as success.

| Confirmation type | Signaler | What is confirmed | What is NOT guaranteed |
|---|---|---|---|
| Producer acknowledgement / publisher confirm | Broker to producer | Broker received the message per broker semantics and configuration | Consumer has read or processed it |
| Consumer acknowledgement | Consumer to broker | Consumer declares it has processed the message | Side effects outside the consumer's transaction have completed |
| Application listener completion | Listener finishes normally; framework records state | Internal listener completed per application mechanism | External broker received an integration message |
| Outbox relay completion | Relay updates record after broker confirm | Relay received send confirmation and recorded sent state | Target consumer has processed business logic |
| Business acknowledgement | Target business system returns outcome | A specific business condition has been met | Other downstream steps have completed |

For example, a Kafka producer receiving an acknowledgement from the broker does not mean the inventory service has reserved stock. The inventory consumer might not be running or might have failed. If business logic needs to know stock reservation succeeded, there must be a separate business event or response such as `InventoryReserved`.

## 2. Boundaries in Spring Modulith

### 2.1. Internal Application Events

`ApplicationEventPublisher` publishes events within the Spring process. Calling `publishEvent` is not a network acknowledgement. For synchronous listeners, the call may invoke listeners directly on the current thread; for asynchronous listeners, work executes according to the executor and listener configuration.

Spring Modulith's `@ApplicationModuleListener` supports listeners at application module boundaries and post-commit execution per the annotation's semantics. The Event Publication Registry tracks publications per listener when appropriate persistence is configured. If the listener completes successfully, the publication can be marked completed; if the listener fails, the publication remains incomplete for recovery.

Conceptual internal flow:

~~~mermaid
sequenceDiagram
    participant S as Business service
    participant DB as Database
    participant R as Publication Registry
    participant L as Module listener

    S->>DB: Save business changes
    S->>R: Publish application event
    R->>DB: Record publication in same transaction
    Note over DB,R: Commit or roll back together
    DB-->>S: Commit
    R->>L: Deliver event after commit
    L->>DB: Process in listener transaction
    L-->>R: Listener completes
    R->>DB: Mark publication completed
~~~

The publication record tells the application which listeners have not yet completed and supports resubmission after failures. It is not a broker publisher confirm, nor does it prove an external system has completed business work.

### 2.2. `AFTER_COMMIT` Does Not Automatically Create Durable Acknowledgement

`@TransactionalEventListener(phase = AFTER_COMMIT)` controls when a listener is invoked. If the application stops after commit but before the listener runs, using `AFTER_COMMIT` alone does not create a durable record for recovery.

When you need to track and recover internal listeners, configure the Event Publication Registry with a suitable persistence implementation. The publication store must participate in the right transaction manager if atomic commit with business data is required.

### 2.3. Listener Completion Is a Specific Boundary

The framework can only judge whether a listener completed based on what the listener returns and how exceptions are handled. If a listener catches an exception and ignores it, the framework may see the method finish normally even though the business work actually failed.

Never swallow exceptions for work that must be retried. If an error was successfully handled by a fallback, explicitly record that outcome; if not, let the error propagate to the publication management mechanism or transition to an observable error state.

## 3. Producer Acknowledgements and Publisher Confirms

Producer acknowledgement confirms the send outcome on the broker side. The guarantee level depends on the broker, replication, durability, timeouts, and producer configuration.

A `send` call returning without checking an asynchronous result does not mean the broker persisted the message. The producer must observe the callback/future or corresponding confirm mechanism and handle both success and failure.

### 3.1. Kafka Producer

A Kafka producer sends records to a topic and receives responses from the broker. The `acks` property controls the confirmation level:

| Configuration | General meaning | Trade-off |
|---|---|---|
| `acks=0` | Producer does not wait for broker acknowledgement | Low latency, no knowledge of whether broker received it |
| `acks=1` | Leader confirms after appending record to its local log | Data loss possible if leader fails before replicas receive it |
| `acks=all` | Leader waits for ISR replicas to confirm per configuration | Stronger guarantee; may increase latency or reduce write availability when ISR is short |

`acks=all` must be evaluated alongside `min.insync.replicas` and the replication factor. If `min.insync.replicas` is set too low or the replication factor is inadequate, actual protection may fall below expectations. Acknowledgement confirms writes per replication semantics; it does not confirm consumer processing.

Spring Kafka producer example:

~~~java
@Service
@RequiredArgsConstructor
class OrderMessagePublisher {

    private final KafkaTemplate<String, OrderEvent> kafkaTemplate;

    public CompletableFuture<SendResult<String, OrderEvent>> publish(
            OrderEvent event
    ) {
        String key = event.orderId().toString();

        return kafkaTemplate.send(
                "order-events",
                key,
                event
        );
    }
}
~~~

Callers must observe the future's result, record send failures, and apply retries according to policy. Do not ignore the future or treat calling `send` as success. Producer configuration can enable idempotence to reduce duplicates from producer retries within the scope Kafka semantics support; this does not replace consumer-side idempotency and does not cover database side effects outside Kafka.

### 3.2. RabbitMQ Publisher Confirms

RabbitMQ publisher confirms inform the producer that the broker processed a publish according to the confirm state. With durable queues, persistent messages, and appropriate queue types/replication, the broker can protect messages across restarts per configuration.

Publisher confirms and consumer acknowledgements are two independent streams. A confirm ACK does not prove a consumer received the message. If a message is not routed to any queue, a publisher confirm does not necessarily replace unroutable message detection. When needed, combine mandatory publishing and publisher returns to detect unroutable messages.

On the Spring AMQP application side, you can configure correlated publisher confirms and returns; verify exact property names and APIs against the Spring AMQP version in use. The producer must handle confirm NACKs, timeouts, and returned messages.

### 3.3. Amazon SQS

With SQS, the producer receives a message ID when `SendMessage` succeeds. That confirms SQS accepted the request per service semantics; it does not mean a consumer processed it. Standard queues can deliver duplicates; FIFO queues add `MessageGroupId` and a deduplication window per service configuration.

Consumers typically delete a message after successful processing. If a message is not deleted, it can reappear after the visibility timeout. The visibility timeout must be long enough for processing duration or extended during long-running work.

## 4. Consumer Acknowledgements

Consumer acknowledgement tells the broker that the consumer has processed a message up to a certain point. The timing of the ack determines the risk of message loss and duplicates.

General rule for consumers with database side effects:

1. Read the message.
2. Check the event ID and idempotency conditions.
3. Apply business state changes.
4. Commit the database transaction.
5. Only then acknowledge the message or commit the offset according to the chosen strategy.

If you ack before the business transaction commits, the process can crash after acking but before committing. The broker will not redeliver the message and the business change is lost.

If you commit the database before acking, the process can crash between the two steps. The broker redelivers the message; the consumer must deduplicate so side effects are not applied twice. This is a common gap when the database and broker are not in the same transaction.

### 4.1. Kafka Consumer

A Kafka consumer manages offsets rather than sending an individual ACK per record in the RabbitMQ model. Committing an offset indicates how far a consumer group has processed within a partition.

If offset auto-commit happens before database side effects finish, messages can be skipped after a restart. For critical business processing, configure commits tied to processing outcomes and understand the Spring Kafka container's `AckMode`.

Example listener using manual acknowledgement:

~~~java
@KafkaListener(
        topics = "order-events",
        groupId = "inventory-service"
)
public void on(
        OrderEvent event,
        Acknowledgment acknowledgment
) {
    inventoryService.apply(event); // transaction must commit successfully
    acknowledgment.acknowledge();
}
~~~

This example assumes `apply` completes its transaction synchronously before returning. If the method merely starts async work and returns, the offset could be committed before side effects finish. Keep processing synchronous per partition or use an async design with explicit checkpoint/offset management.

With Kafka, committing offsets per partition is crucial. Never commit the offset of a later record if an earlier record in the same partition has not been safely processed, unless the application has an appropriate offset and retry management mechanism.

### 4.2. RabbitMQ Consumer

RabbitMQ supports automatic ack and manual ack. With manual ack, the consumer sends `basicAck` after successful processing; `basicNack`/`basicReject` can reject a message with an option to requeue or dead-letter.

Illustrative Spring AMQP example:

~~~java
@RabbitListener(queues = "order-events")
public void on(
        OrderEvent event,
        Channel channel,
        Message message
) throws IOException {
    long tag = message.getMessageProperties()
            .getDeliveryTag();

    inventoryService.apply(event); // commit transaction first
    channel.basicAck(tag, false);
}
~~~

The listener container must be configured with `MANUAL` acknowledgement mode so the application acknowledges explicitly. If `apply` throws an exception, do not call `basicAck`. Whether to requeue, reject, or dead-letter should be decided by error type and retry policy; continuously requeuing a poison message can create a hot loop.

Never manually ack twice for the same delivery tag. A delivery tag is only meaningful within the current channel; do not store tags to ack after the channel has closed.

### 4.3. SQS Consumer

SQS has no `basicAck` equivalent. Consumers delete messages after successful processing. When using a listener container, verify the acknowledgement mode and when deletion occurs according to the library version.

Visibility timeout is not proof that a message has been processed. If a consumer is still running when the timeout expires, another consumer can receive the same message. For long tasks, extend the visibility timeout and use idempotency to protect side effects.

## 5. Ack, Retry, and Duplicates

Acknowledgement determines whether a message is considered completed at the broker. Retry determines what happens when processing fails. These two policies must be designed together.

| Processing outcome | Common action | Notes |
|---|---|---|
| Success and transaction commit | Ack or commit offset | Durably mark as processed |
| Transient failure | Retry with backoff | Bound attempts and rate |
| Data/contract error | Dead-letter or quarantine | Do not retry indefinitely |
| Ambiguous timeout | Check state/idempotency then retry | Side effects may already have happened |
| Consumer stops before ack | Broker may redeliver | Deduplicate by event ID |

A timeout does not always mean a message was not sent. For instance, a producer might send successfully while the acknowledgement response is lost in transit. Retries can create duplicates. Similarly, a consumer can commit to the DB successfully and crash before acking, prompting the broker to redeliver.

Therefore, at-least-once delivery typically requires idempotent consumers. Exactly-once processing can only be claimed within a specific transactional boundary. Kafka can support transactional read/write and offset commits inside a single Kafka transaction for certain consume-transform-produce pipelines; side effects on external databases are not automatically part of that transaction.

## 6. Idempotency at the Consumer

Consumers should store processed event IDs with a unique constraint and record them in the same transaction as database side effects.

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Example:

~~~java
@Transactional
public void apply(OrderEvent event) {
    boolean firstDelivery = processedEvents.tryRegister(
            "inventory-service",
            event.eventId()
    );

    if (!firstDelivery) {
        return;
    }

    inventory.reserveFor(event.orderId());
}
~~~

`tryRegister` must rely on an atomic insert operation and a unique constraint. If two duplicate deliveries run concurrently, only one transaction may register the event ID. Updating inventory and writing `processed_event` must share the same transaction; if one step rolls back, the other rolls back too.

If the consumer calls an external API, the database transaction cannot span that API call. Pass an idempotency key to the target service if supported, store request/response IDs, and implement reconciliation. Do not rely on an internal `processed_event` table to guarantee an external API is never called twice.

## 7. Combining Acknowledgements with Transactional Outbox

The transactional outbox bridges the gap between committing business data and sending messages to a broker. The business service writes the aggregate and the outbox record in the same transaction. A relay sends the record to the broker and updates the status after receiving confirmation.

~~~mermaid
sequenceDiagram
    participant S as Business service
    participant DB as Database
    participant R as Outbox relay
    participant B as Broker

    S->>DB: Write Order and Outbox
    Note over S,DB: Same transaction
    DB-->>S: Commit
    R->>DB: Claim outbox record
    DB-->>R: PENDING record
    R->>B: Publish message
    B-->>R: Publisher confirm
    R->>DB: Mark SENT
~~~

Never mark `SENT` before the broker confirms. If the relay marks `SENT` and then sends, a network failure can permanently lose the message.

If the broker received the message but the relay stops before updating `SENT`, the relay may resend after restarting. This is why an outbox usually has at-least-once semantics and consumers must deduplicate.

The outbox relay should distinguish states such as `PENDING`, `IN_FLIGHT`, `SENT`, and `FAILED`/`NEEDS_ATTENTION`. Claim records with a lease or lock in a short transaction; send to the broker outside the transaction; update the outcome in a new transaction. When a lease expires, another worker can take over.

Publisher confirm is the condition for the relay to record a successful send, but it is still not a consumer acknowledgement. If business logic needs to know the consumer has processed the message, the consumer must emit a separate outcome event or update state via a clearly defined business protocol.

## 8. Dead-Letter and Poison Message Handling

A poison message is a message that fails repeatedly due to an invalid payload, unsupported schema, or unrecoverable business error. Unlimited immediate requeuing can cause high load and delay other messages.

A common strategy:

1. Classify transient errors vs. permanent errors.
2. Retry transient errors with backoff and attempt limits.
3. Route unprocessable messages to a dead-letter queue or quarantine.
4. Store event ID, routing key, attempt count, last error, and timestamp.
5. Provide a workflow to investigate, fix data or schema, and replay in a controlled manner.

With RabbitMQ, a dead-letter exchange/queue can receive rejected or TTL-expired messages per configuration. With Kafka, dead-letter topics are usually implemented at the application consumer layer. With SQS, a redrive policy can move messages to a dead-letter queue after `maxReceiveCount`.

Never delete failed messages just to clear backlog. Retain enough data to reproduce the failure and determine whether side effects already occurred.

## 9. Timeouts and Acknowledgement Timing

Timeouts that are too short increase retries and duplicates; timeouts that are too long slow recovery when a consumer genuinely dies.

Producers need timeouts aligned with broker latency, replication, and network conditions. When a timeout happens, the outcome is ambiguous: the broker may have written the message while the acknowledgement was lost. Retry with the same event ID and the same partition key.

Consumer timeouts must cover normal processing time, dependency waits, and headroom. With SQS, the visibility timeout must be long enough or extended. With RabbitMQ, consumer timeouts and heartbeat/channel lifecycles must align. With Kafka, processing time must stay within `max.poll.interval.ms` and consumer poll settings; processing for too long can cause the consumer to be considered dead and trigger a rebalance.

Do not raise timeouts to hide a hung consumer. Monitor latency percentiles, transaction duration, dependency timeouts, and redelivery counts to choose appropriate thresholds.

## 10. Observing Acknowledgements End-to-End

Every event should carry a stable `eventId`, `aggregateId`, `eventType`, `schemaVersion`, `correlationId`, and routing/partition key. Log key milestones with the same identifiers to reconstruct the flow.

Metrics to monitor:

**Producer and relay:**

- Count of successful sends, confirm NACKs, and timeouts.
- Time from publish to broker confirm.
- Count of `PENDING`/`IN_FLIGHT` outbox records and age of the oldest record.
- Retry counts, `SENT` records, and errors needing intervention.

**Broker:**

- Queue depth or consumer lag.
- Redelivered, unacked, and dead-lettered message counts.
- Partition lag, ISR health, or queue availability per broker.
- Publish/consume rates and acknowledgement latency.

**Consumer:**

- Counts of messages received, processed successfully, acked, retried, and deduplicated.
- Time from receipt to business commit and ack.
- Error rates by event type and consumer.
- Count of quarantined or schema-incompatible events.

Do not log sensitive payloads merely to troubleshoot acknowledgements. Use event IDs, correlation IDs, and necessary metadata for tracing. If an event was broker-confirmed yet consumer lag rises, the issue is on the consumption path; if producer confirm timeouts spike, investigate the send path and broker.

## 11. Testing Acknowledgements and Failure Windows

Unit tests can verify that producers handle callbacks and listeners call ack after services finish. However, broker integration tests are needed to verify the real semantics of confirms, redeliveries, offsets, and dead-letters.

| Scenario | What to verify |
|---|---|
| Producer sends successfully | Broker confirm is observed and outbox transitions to `SENT` |
| Producer times out but broker received | Retry does not produce duplicate side effects at the consumer |
| Broker NACKs or fails to route message | Producer records failure and does not mark `SENT` |
| Consumer commits DB then crashes before ack | Message can be redelivered and dedupe prevents repeated side effects |
| Consumer acks before commit | Test proves this configuration is disallowed for critical flows |
| Internal listener throws exception | Publication registry retains incomplete publication |
| Listener completes successfully | Corresponding publication is marked completed |
| Poison message | Retried within limits then routed to dead-letter/quarantine |
| SQS visibility timeout expires | Message can be redelivered while consumer remains idempotent |
| Kafka consumer restarts | Offset only advances past safely processed records |
| Relay crashes after broker confirm, before marking `SENT` | Message may be resent and consumer deduplicates it |
| Async consumer processing | Ack/offset does not advance before side effects finish |

In particular, test two failure windows:

- The broker received the message, but the producer missed the confirm.
- The consumer committed business state, but the broker has not received the acknowledgement.

These are the two points that most commonly generate duplicates. The system should treat duplicates as a normal occurrence of at-least-once delivery.

## 12. Common Design Mistakes

**Treating a send call as an acknowledgement.** Asynchronous sends require observing the confirm/future outcome. Never mark an outbox record `SENT` merely because the send API returned.

**Treating publisher confirm as consumer completion.** The broker receiving a message does not mean the consumer processed it. If business confirmation is needed, use a response event or dedicated state.

**Acking before committing the database.** Stopping after an ack can lose side effects. Commit business changes first, then ack/commit offset.

**Swallowing exceptions in listeners.** The framework may consider a listener completed even though business logic failed. Only catch errors when successfully handled or transitioned to a tracked error state.

**Requeuing poison messages infinitely.** Creates hot loops and clogs queues. Use backoff, retry limits, and dead-letters.

**Assuming broker durability alone is enough.** Durability depends on replication, persistent messages, queue/topic configuration, and acknowledgement modes. Verify both producer and broker settings.

**Assuming exactly-once spans databases outside the broker.** Broker transactions do not automatically include side effects in external systems. Use outbox/inbox and idempotency at the respective boundaries.

**Acking async work before async work finishes.** Offsets or messages can be confirmed prematurely. Manage completion and checkpoints based on actual results.

## 13. Acknowledgement Design Checklist

When adding a new broker adapter or consumer, determine:

1. What guarantee level does the producer need, and what does broker confirm mean?
2. Are messages stored durably across restarts under the current configuration?
3. When does the consumer ack or commit offsets relative to the business transaction?
4. If the process stops between commit and ack, is the consumer idempotent?
5. How are transient and permanent errors retried, dead-lettered, or handled?
6. How does the outbox relay ensure it marks `SENT` only after confirm?
7. If business confirmation is needed, what response/event does the target system emit?
8. Which metrics and audits distinguish producer, broker, and consumer failures?

With Spring Modulith, the Event Publication Registry tracks event delivery to internal listeners. With external brokers, publisher confirms and consumer acknowledgements protect distinct transport boundaries. The transactional outbox connects business transactions to durable message sending; inbox/idempotency protects consumer side effects. When each acknowledgement has a clear meaning and is tested at the corresponding failure windows, the system can retry safely and observe event delivery end-to-end.
