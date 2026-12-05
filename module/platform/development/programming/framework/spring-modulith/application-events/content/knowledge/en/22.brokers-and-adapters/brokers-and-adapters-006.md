# Delivery Semantics

Delivery semantics describe how a message is delivered and confirmed between publisher, broker, and consumer: whether a message can be lost, whether it can appear multiple times, how far ordering is guaranteed, and when the system considers processing successful. When connecting Spring Modulith to a broker through an adapter, you must understand the guarantees at each leg in order to design retries, acknowledgements, and duplicate handling properly.

The three common terms are **at-most-once**, **at-least-once**, and **effectively-once**. They are not three toggle switches you can turn on to automatically guarantee the entire system. End-to-end delivery semantics emerge from how the publisher writes data, how the adapter sends the message, how the broker stores and distributes it, how the consumer applies side effects, and how the message is acknowledged.

## 1. Three Delivery Semantics Models

| Semantics | Guarantee | Primary risk | When typically considered |
| --- | --- | --- | --- |
| At-most-once | A message is delivered at most once under the chosen mechanism. | Messages can be lost if failure happens before acknowledgement or durable storage. | Reproducible data, non-critical notifications, or when occasional loss is acceptable. |
| At-least-once | Delivery is retried until confirmed or a stop policy is reached. | Consumers can receive the same message multiple times. | Critical business events where loss must be avoided and consumers can handle idempotently. |
| Effectively-once | Observable business effect happens only once even though the message may be delivered repeatedly. | Requires proper idempotency, transactions, and processing records; does not come from the broker alone. | Business transactions requiring consistent outcomes despite retries and redeliveries. |

### At-most-once

With at-most-once, the sender or broker does not attempt redelivery after certain failure scenarios. If a message is lost before durable storage or a consumer acknowledges prematurely, the system has no further delivery attempt to recover it. In return, the consumer does not have to handle duplicates caused by that leg's retry mechanism.

For example, a telemetry event can be sent fire-and-forget if metrics are aggregated from other sources and occasionally missing a sample is acceptable. The same approach does not fit `OrderPaid` if losing the event leaves an order unpaid.

### At-least-once

At-least-once prioritizes not losing messages by retaining them until acknowledged or retrying on timeout. If a consumer commits business state but the acknowledgement is lost on its way back to the broker, the broker may redeliver the message. Therefore, duplicates are normal behavior to expect.

For example, a consumer receives `OrderConfirmed`, writes a reservation to the database, and then crashes before acking. The broker redelivers the message after the consumer restarts; without idempotency, the reservation could be created twice.

### Effectively-once

Effectively-once focuses on business outcomes: a message may be received multiple times, but repeated deliveries produce no extra effects. Consumers typically use a stable message ID together with an inbox table having a unique constraint, or an inherently idempotent business operation. Checking the processed ID, updating business state, and recording the ID must reside in the same database transaction.

This is how a once-only outcome is achieved within controlled transactions and side effects. If the consumer also calls external services, sends emails, or emits other messages, those side effects need their own idempotency/outbox mechanisms. Do not call this end-to-end exactly-once without proving that all boundaries share the same atomic guarantee.

## 2. Identifying Acknowledgement Boundaries

From the moment an event is created until the receiving side completes business logic, there are several distinct confirmation milestones. Success at one leg does not mean the next leg has succeeded.

| Boundary | What confirmation means | What it does NOT prove |
| --- | --- | --- |
| Source transaction commit | Business changes and data written in the source transaction have committed. | That the broker received the message. |
| Adapter send success | The adapter received confirmation per the broker's protocol or API. | That the consumer processed the message. |
| Broker persists message | The broker received and stored it according to chosen durability/configuration. | That the consumer committed business state. |
| Consumer processing done | Consumer logic completed as defined by the application. | That the broker received the acknowledgement if ack is a separate step. |
| Consumer ack/offset commit | The broker is permitted to consider the message or read position confirmed. | That side effects outside the consumer's transaction completed if confirmed prematurely. |

With RabbitMQ, publisher confirms confirm the broker assumed responsibility for the publish per queue/exchange and durability settings; consumer acknowledgements let the broker remove the message from redelivery. With Kafka, producer acknowledgement and consumer offset commit are separate mechanisms; offset commits must be coordinated with record processing. Exact details depend on configuration, version, and client.

A key rule for at-least-once consumers is to ack or commit offsets only after durable side effects have committed. If you ack before writing to the database, the process can crash and the broker will not redeliver while business state was never saved. If you commit the database first and crash before acking, the message may be redelivered; the consumer needs idempotency to handle this case.

## 3. Placing Spring Modulith at the Right Stage

Spring Modulith organizes application events and their delivery to listeners within the same application. The Event Publication Registry tracks publications to transactional listeners, records completed publications, and enables detecting incomplete publications according to the storage/configuration in use.

When events need to be sent to a broker, Spring Modulith supports externalization and integrates with appropriate adapters. An event can be marked for externalization, for example:

```java
import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The target `orders` is a routing value per the application's externalization configuration; its exact meaning and how it maps to an exchange, topic, or destination depend on the adapter. You must configure the corresponding broker integration and verify how the adapter converts events into messages. The annotation alone does not create a broker, queue, or consumer.

For internal listeners, `@ApplicationModuleListener` is commonly used to receive events asynchronously after commit. For externalized events, the adapter is responsible for forwarding events across process boundaries. Both flows can originate from the same application event yet have different recipients and confirmation mechanisms.

Do not conflate internal publication status with processing status at external consumers. When a broker confirms a publish, that does not mean a consumer committed business logic. When an external consumer acks a message, that does not prove another internal listener has completed either. Clearly identify which leg is tracked by the registry and which adapter/broker is responsible for confirmation.

## 4. Preventing Event Loss Between Database and Broker with an Outbox

A classic bug happens when an application commits business data and only then sends a message:

1. The order is updated to `CONFIRMED` and the transaction commits.
2. The process stops before the adapter sends `OrderConfirmed`.
3. The database has the updated order, but the broker has no message.

Reversing the order—sending before committing—is also problematic: the broker can receive an event while the source transaction rolls back. An outbox bridges this gap by writing business state and the record to be sent in the same database transaction.

```java
@Transactional
public void confirm(UUID orderId) {
    Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

    order.confirm();
    orders.save(order);

    OrderConfirmed event = new OrderConfirmed(
            UUID.randomUUID(),
            order.getId(),
            Instant.now()
    );

    outbox.append(OutboxMessage.pending(
            event.eventId(),
            "orders",
            event
    ));
}
```

`OutboxMessage` and `outbox` in the example are application-defined abstractions. A relay reads committed records, sends them via the adapter, and marks them published after receiving appropriate confirmation from the broker. If the relay stops after the broker receives the message but before marking the record, the relay may resend the same message ID. Hence an outbox typically provides at-least-once delivery, and consumers must still be idempotent.

Spring Modulith's Event Publication Registry and an outbox can coexist in one architecture, serving different roles. The registry manages publications to transactional listeners under Spring Modulith's model. A custom outbox typically manages transferring messages from a database transaction to a broker or external system. Choose mechanisms based on the boundary being protected, avoiding two independent retry mechanisms on the same leg without coordination rules.

## 5. Designing an Idempotent Consumer

A consumer needs a stable message identifier. The publisher must not generate a new ID on each retry; broker redeliveries must preserve the same ID so the consumer recognizes the old message.

A simple inbox table can have this structure:

```sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(150) NOT NULL,
    message_id    VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

The consumer checks, updates business state, and records the inbox entry in the same transaction:

```java
@Transactional
public void handle(OrderConfirmed message) {
    boolean firstDelivery = inboxRepository.insertIfAbsent(
            "inventory-order-confirmed",
            message.eventId(),
            Instant.now()
    );

    if (!firstDelivery) {
        return;
    }

    inventory.reserveFor(message.orderId());
}
```

`insertIfAbsent` is a database operation backed by a unique constraint, such as `INSERT ... ON CONFLICT DO NOTHING` in databases supporting that syntax. Do not simply call `existsById` and then insert without a unique constraint: two concurrent consumers can both see the message as absent and both execute business logic.

If `inventory.reserveFor` fails, the transaction must roll back the inbox record as well so a redelivery can retry. If business logic commits but the acknowledgement is lost, the redelivery hits the unique key and does not repeat side effects. For side effects that cannot join the same transaction—such as HTTP calls, emails, or payment gateways—pass an idempotency key to the target service or write a follow-up outbox record to split that side effect into a recoverable leg.

## 6. Message Ordering and Partitioning

Delivery semantics also encompass ordering. Many brokers guarantee order within a bounded scope—such as a single partition or a single queue—but do not guarantee global order across multiple partitions, consumers, or workers.

If events for the same aggregate must be processed in order, use the aggregate ID as the partition key or routing key, while maintaining a monotonically increasing sequence/version on the aggregate. Consumers can check the sequence to detect out-of-order or missing messages.

For example, `OrderConfirmed` must be processed before `OrderShipped` for the same order. If the two events are sent to different partitions, the consumer may receive `OrderShipped` first. You can route both by `orderId` to keep them on the same partition, or design the consumer to tolerate out-of-order arrivals by checking state and sequence.

Decisions to make:

- Does ordering need to be global across the system or only per aggregate/key?
- Which key defines the group of messages that must stay ordered?
- Is concurrent processing allowed across different keys?
- What will the consumer do when a sequence number is missing or a message arrives late?
- Will retrying a slow message block subsequent messages with the same key?

Do not increase partition or consumer counts without assessing the impact on ordering. Increasing parallelism often improves throughput, yet can change key distribution and completion order.

## 7. Retries, Dead-Letter, and Poison Messages

Retries suit transient errors such as timeouts or temporary broker/dependency outages. Messages that cannot be processed due to malformed payloads, incompatible schemas, or business rule violations can become poison messages: retrying continuously will not make the error go away.

An operational policy should include:

- Classifying retryable vs. non-retryable errors.
- Exponential backoff, duration caps, and jitter.
- Attempt limits or an overall deadline.
- A dead-letter queue (DLQ) or attention-needed state once the retry budget is exhausted.
- Tooling to inspect messages, error causes, and attempt history.
- A redrive process after fixing the root cause, preserving the message ID and auditing resends.

Do not retry at every layer simultaneously without accounting for total attempts. For instance, 5 broker redeliveries, 3 adapter retries, and 4 HTTP client retries can trigger far more downstream calls than intended. Designate which layer owns retries per leg; if multi-layer retries are needed, bound and observe each layer separately.

A DLQ is not a place to forget messages. Alert on backlog, set retention limits, restrict access, record why messages moved to DLQ, and define who is authorized to redrive. When redriving, avoid generating a new message ID if it is still the same event; if a new business action is triggered, create a new event and link `causation_id` to the original message.

## 8. Delivery Semantics by Broker and Adapter

The adapter is the translation layer between the application's event model and the broker protocol. The adapter must make clear how event type, payload, headers, routing key, message ID, acknowledgements, and errors are mapped.

| Component | Questions to verify |
| --- | --- |
| Publisher/adapter | When does the send API report success? Does it wait for broker confirm/ack? How are timeouts classified? |
| Broker destination | Are messages stored durably? How are replication, retention, and durability configured? |
| Routing | Which topic, exchange, queue, or partition does the message enter? Is there a routing/partition key? |
| Consumer adapter | When is the message acked? Manual or auto ack? How are offset commits coordinated with transactions? |
| Serialization | Does the payload have a schema/version? How does the consumer handle unknown event types or versions? |
| Failure handling | At which layer are retries, redelivery, DLQ, and redrive configured? |

With RabbitMQ, verify publisher confirms, durable exchanges/queues, message persistence, consumer acknowledgements, and dead-letter routing. A durable queue alone does not mean every message is persisted durably; message and queue configurations must align with the desired guarantee.

With Kafka, verify producer `acks`, idempotent producer, replication/minimum in-sync replicas, partition keys, and consumer offset commits. An idempotent producer reduces duplicates from producer retries within Kafka's scope; it does not make side effects in a consumer's database automatically exactly-once. Kafka transactions can guarantee read/write operations within a Kafka transaction scope, but do not automatically cover an arbitrary database transaction.

Never infer semantics solely from an adapter name or annotation. Inspect actual configuration, client version, broker durability, retry/ack mode, and how the adapter marks publications complete. The same adapter can behave differently when confirmation settings or message durability change.

## 9. Testing Delivery Semantics

Tests should simulate failures at the boundaries between legs, especially cases where one side has committed while the acknowledgement has not reached the other side.

1. Publisher commits business data and outbox record in the same transaction; on rollback, neither exists.
2. Broker rejects publish or times out; adapter does not mark the message as successfully sent.
3. Broker receives message but relay crashes before marking outbox; restart may send a duplicate with the same message ID.
4. Consumer commits database then crashes before acknowledgement; redelivery produces no second business effect.
5. Consumer fails before commit; inbox and business changes roll back together so the message can be retried.
6. Poison message exceeds retry limit and moves to DLQ with trace metadata.
7. Redrive preserves the link to the original event and creates a clear audit trail.
8. Messages for the same aggregate are processed under the chosen ordering rules.
9. Serialization stays compatible between producer and consumer across supported schema versions.

Integration tests with a real broker or Testcontainers help verify publisher confirms, acks, redelivery, partitioning, and DLQ. Unit tests can verify error classification, backoff policies, and idempotency logic, but do not replace broker protocol tests.

## 10. Observing Delivery in Runtime Environments

Monitor both per-leg status and end-to-end latency. A useful dashboard may include:

- counts of successfully published, failed, and timed-out messages;
- broker backlog and age of the oldest message;
- consumer lag or unacknowledged message counts;
- redelivery, retry, DLQ, and redrive rates;
- elapsed time from event emission to consumer business commit;
- counts of duplicates filtered by the inbox;
- serialization errors, unroutable destinations, and incompatible schemas.

Logs and traces should include message ID, event type, aggregate ID, correlation ID, destination, partition/routing key, and consumer name. Avoid putting full payloads or sensitive data into metric labels or default logs. For retried messages, keep IDs stable so redeliveries can be correlated on the same timeline.

## 11. Delivery Semantics Selection Checklist

- [ ] Determined whether messages may be lost or must be redelivered.
- [ ] Selected at-most-once, at-least-once, or effectively-once goal for each leg.
- [ ] Publisher marks send successful only after acknowledgements matching durability requirements.
- [ ] Consumer acks/commits offsets only after durable side effects have committed.
- [ ] Message IDs stay stable across retries and redeliveries.
- [ ] Consumer has idempotency/inbox with unique constraint and proper transaction scope.
- [ ] Outbox protects the gap between database transactions and the broker where needed.
- [ ] Ordering is defined per key/aggregate and tested.
- [ ] Retries are bounded with error classification, backoff, DLQ, and a redrive workflow.
- [ ] Adapter/broker settings are verified rather than inferred from technology names.
- [ ] Metrics, logs, and traces cover every delivery leg.

Delivery semantics are a property of the entire message path, not just the broker. In Spring Modulith, application events and the Event Publication Registry structure internal communication; externalization and adapters connect events to brokers. When every boundary has explicit acknowledgements, stable message IDs, idempotent consumers, and consistent recovery policies, a system can achieve reliability aligned with business requirements while controlling duplicates, message loss, and processing order.
