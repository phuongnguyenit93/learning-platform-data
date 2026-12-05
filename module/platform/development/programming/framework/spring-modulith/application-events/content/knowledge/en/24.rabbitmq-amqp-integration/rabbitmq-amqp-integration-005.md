# AMQP Acknowledgements

Acknowledgement (ack) is the mechanism for confirming message processing status between a consumer and RabbitMQ. Under AMQP 0-9-1, the broker keeps a message in an unacknowledged state after delivering it to a consumer. The consumer sends an ack when it has processed it successfully; if processing fails, the consumer can reject or nack to instruct the broker to handle the message according to a requeue or dead-letter policy.

Ack determines whether a message is removed from the queue or redelivered. Choosing the wrong timing for acknowledgement can cause message loss or duplicate processing. In a Spring Modulith application, distinguish between producer-side publication and consumer-side acknowledgement: the producer registry tracks event externalization to the broker; consumer ack confirms that the receiving application processed the message according to its rules.

This lesson focuses on RabbitMQ using AMQP 0-9-1 and Spring AMQP. AMQP 1.0 has a different settlement and disposition model, so 0-9-1 methods like basic.ack, basic.nack, or basic.reject do not apply verbatim to that protocol.

## 1. Two confirmation directions in a message flow

An event flow through RabbitMQ has two separate confirmation boundaries:

1. **Publisher confirm:** the broker responds to the producer indicating that the published message has been handled by the broker according to the configured confirmation level.
2. **Consumer acknowledgement:** the consumer responds to the broker that a delivery has been processed or requests alternative handling.

~~~mermaid
sequenceDiagram
    participant P as Producer adapter
    participant B as RabbitMQ broker
    participant C as Consumer
    P->>B: Publish message
    B-->>P: Publisher confirm
    B->>C: Deliver message
    C->>C: Process business logic
    C-->>B: basic.ack
    B->>B: Remove message from queue
~~~

A publisher confirm does not prove a consumer has processed the message. Likewise, a consumer ack does not prove the producer received a publisher confirm. Each confirmation belongs to a different leg.

| Confirmation | Direction | Meaning |
|---|---|---|
| Publisher confirm | Broker → Producer | Broker confirms the publish per configuration |
| Consumer ack | Consumer → Broker | Consumer confirms the delivery has been processed |
| Reject/Nack | Consumer → Broker | Consumer rejects the delivery and chooses requeue or dead-letter/discard |

If the producer loses connection after the broker receives the message but before receiving the confirm, the producer may retry and create a duplicate. If the consumer commits business changes but the ack never reaches the broker, the broker may redeliver the message. Both scenarios require safe duplicate handling.

## 2. Message states upon delivery

In manual acknowledgement mode, a message delivered by the broker to a consumer becomes an unacknowledged delivery. The message remains managed by the broker and is not yet deleted from the queue.

When the consumer sends a valid ack on the channel that received the delivery, the broker can remove the message from the queue. When the consumer sends reject or nack, the broker applies the requeue option and corresponding dead-letter configuration. If the channel or connection closes before the delivery is acknowledged, unacked messages are typically requeued for another consumer or a restarted consumer to receive again.

General states:

| State | Meaning |
|---|---|
| Ready | Message waiting for a consumer |
| Unacknowledged | Broker delivered the message but has not received ack/reject/nack |
| Acknowledged | Broker received ack and can remove the message from the queue |
| Requeued | Message is returned to the delivery flow |
| Dead-lettered | Message is forwarded to the dead-letter exchange if configured |
| Discarded | Message is dropped, e.g., rejected without requeue and without a DLX |

Ready and Unacknowledged states are typically displayed in the RabbitMQ Management UI. Monitoring both helps distinguish undelivered backlog from messages already delivered where consumers are processing slowly or failing to acknowledge.

## 3. basic.ack: confirming successful processing

In AMQP 0-9-1, basic.ack confirms that one or more deliveries have been processed. Each delivery has a broker-assigned delivery tag scoped to the channel.

Protocol command example:

~~~text
basic.ack(
    delivery-tag = 42,
    multiple = false
)
~~~

When multiple=false, only the delivery with tag 42 is acknowledged. When multiple=true, the broker acknowledges all unacked deliveries on the same channel with tags less than or equal to 42.

Only use multiple=true when the application is certain every delivery prior to that tag has finished processing. If a consumer processes in parallel and the message with tag 41 is still running while tag 42 finishes, acking tag 42 with multiple=true can erroneously confirm tag 41 as well. Under concurrent processing, the safe approach is typically acking each delivery individually with multiple=false or maintaining ordered completion tracking.

A delivery tag is scoped to a channel, not a global message identifier. Acking a tag on a different channel than the one that received the delivery is a protocol error and can cause the broker to close the channel. Never store a delivery tag for use after a channel has been replaced; when a message is redelivered, the broker assigns a new delivery tag.

## 4. basic.reject and basic.nack

When a consumer cannot process a message, it can reject the delivery:

- **basic.reject:** rejects a single delivery.
- **basic.nack:** rejects one or more deliveries, with an optional batch option via the multiple flag.

Both have a requeue flag:

~~~text
basic.reject(
    delivery-tag = 42,
    requeue = true
)

basic.nack(
    delivery-tag = 43,
    multiple = false,
    requeue = false
)
~~~

| Operation | Result |
|---|---|
| basic.ack | Confirms processing and removes the message from the queue |
| basic.reject, requeue=true | Rejects one delivery and requests redelivery |
| basic.reject, requeue=false | Rejects one delivery; routes to DLX if configured, otherwise discards |
| basic.nack, requeue=true | Rejects one or more deliveries and requests redelivery |
| basic.nack, requeue=false | Rejects one or more deliveries; routes to DLX if configured, otherwise discards |

Do not use requeue=false without understanding the dead-letter policy. If the queue has no dead-letter exchange configured, the message may be discarded. If failed messages must be retained for investigation, configure a DLX and target queue before applying this policy.

## 5. When to send acknowledgement

Ack should only be sent after the consumer completes the work that needs to be guaranteed. For a consumer updating a database, the common sequence is:

~~~mermaid
flowchart TD
    A["Receive delivery"] --> B["Validate payload"]
    B --> C["Execute business logic in transaction"]
    C --> D{"Commit succeeded?"}
    D -->|Yes| E["Send basic.ack"]
    D -->|No| F["Reject/Nack per retry policy"]
    E --> G["Broker removes message from queue"]
    F --> H["Requeue or dead-letter"]
~~~

If acking before database commit, the process might crash after acking but before committing. The broker removes the message while business changes were never saved; the message can be lost from the workflow.

If committing the database first and then the process crashes before the broker receives the ack, the broker can redeliver the message. This is a duplicate, though the business data is already committed. Consumers must use idempotency so redelivery does not create a second invoice, payment, or side effect.

No simple ordering turns a database transaction and a RabbitMQ acknowledgement into a single atomic transaction. When coordinating both systems, design appropriate idempotency, outbox/inbox patterns, or reconciliation workflows.

## 6. Ack modes in Spring AMQP

Spring AMQP provides three primary confirmation modes via AcknowledgeMode. Distinguish Spring's mode names from the term auto-ack in the RabbitMQ protocol.

| Spring AcknowledgeMode | Behavior |
|---|---|
| NONE | Broker uses auto-ack: messages are considered successfully delivered as soon as sent to the consumer; the application sends no consumer ack |
| AUTO | Listener container sends ack when the listener completes normally; exceptions are handled by the container per reject/requeue policy |
| MANUAL | Listener or application code explicitly sends ack, nack, or reject |

In many Spring AMQP applications, AUTO is the listener container's default choice. However, verify actual configuration, as Spring Boot properties, container factories, and custom settings can alter behavior.

### NONE: broker auto-ack

NONE corresponds to a consumer subscribing to receive messages without requiring the broker to wait for an ack. The broker considers the message successfully delivered as soon as it dispatches it to the consumer. If the process stops right after receiving the message before finishing processing, the message may not be redelivered.

This mode fits certain data streams where message loss is acceptable or another data regeneration mechanism exists. Do not use it for business work requiring guaranteed processing.

### AUTO: container confirms after listener

With AUTO, the listener method simply needs to complete normally; the container manages sending the ack. If the listener throws an exception, the container handles the message per requeue/reject configuration and exception type.

This is often a convenient choice because business code does not need to manipulate delivery tags. However, the listener must allow exceptions to propagate to the container when processing fails. If an exception is caught and swallowed, the container may treat the listener as having succeeded and ack the message even though business logic did not complete.

Settings such as defaultRequeueRejected and exceptions controlling requeue must be configured according to the application's retry policy. Do not rely on defaults without checking the running configuration.

### MANUAL: application confirms explicitly

With MANUAL, the listener must explicitly send ack or reject/nack. This is useful when the application needs to decide the exact confirmation moment, such as after a transaction or asynchronous processing step completes.

Spring AMQP example:

~~~java
@RabbitListener(queues = "orders.order-paid")
public void handle(
        OrderPaidPayload payload,
        Message message,
        Channel channel
) throws IOException {

    long deliveryTag =
        message.getMessageProperties().getDeliveryTag();

    try {
        orderService.applyPaymentEvent(payload);
        channel.basicAck(deliveryTag, false);
    } catch (TemporaryProcessingException ex) {
        channel.basicNack(deliveryTag, false, true);
    } catch (Exception ex) {
        channel.basicReject(deliveryTag, false);
    }
}
~~~

This is an illustrative example. In production systems, avoid immediately requeuing every TemporaryProcessingException if doing so can cause a fast loop. Route transient errors through a retry queue with backoff or a bounded retry policy. When using MANUAL, every execution branch must clearly determine whether the message is acked, nacked, or rejected; never leave a delivery hanging indefinitely.

## 7. Requeue, retry queues, and dead-letter exchanges

Requeue=true asks the broker to place the message back into the queue for redelivery. This is useful when a consumer hits a brief outage, but can create a hot loop if the error keeps recurring.

For example: a consumer receives a message, calls a payment service that is down, nacks with requeue=true; the broker immediately redelivers the message to the consumer; the consumer fails again and repeats. This loop consumes CPU, network, and logs while starving other messages.

A commonly used controlled retry design:

1. The primary processing queue receives the message.
2. The consumer fails and rejects/nacks without requeue.
3. The dead-letter exchange routes the message to a retry queue.
4. The retry queue holds the message for a configured TTL.
5. Upon TTL expiration, the retry queue dead-letters the message back to the primary queue.
6. After a maximum attempt limit, the message is moved to a parking/dead-letter queue for investigation.

~~~mermaid
flowchart TD
    A["orders.order-paid"] --> B["Consumer processes"]
    B -->|Success| C["ACK"]
    B -->|Transient error| D["NACK without requeue"]
    D --> E["Retry DLX"]
    E --> F["Retry queue with TTL"]
    F -->|TTL expires| A
    B -->|Attempts exhausted / unrecoverable error| G["Parking queue"]
~~~

RabbitMQ can configure dead-letter exchanges using queue arguments or policies. For operational environments, policies are often easier to change when adjusting queue settings. Verify dead-letter routing keys, exchanges, target queues, TTLs, and max attempt limits.

Dead-lettering does not automatically mean retrying. A DLX merely routes dead-lettered messages per configured rules. Applications must design the topology and retry metadata if bounded retries are desired. If a message is dead-lettered multiple times, avoid infinite routing loops between queues.

## 8. Prefetch and unacknowledged message counts

Prefetch limits the number of messages the broker can deliver that remain unacknowledged by the consumer within a QoS configuration scope. It serves as a backpressure mechanism, keeping consumers from being overwhelmed by too many pending deliveries.

For example, prefetch 10 means the broker delivers at most the configured QoS limit of unacked messages; once the consumer acks a message, the broker can deliver another.

| Prefetch | Typical impact |
|---|---|
| Too low | Consumers may stall waiting on network round-trips and underutilize capacity |
| Moderate | Keeps in-flight messages aligned with concurrency and resources |
| Too high | Increases unacknowledged counts, memory usage, and wait times; can let one consumer hoard too much work |

In Spring AMQP, prefetch is configured on the listener container or container factory. An appropriate value depends on processing duration, message size, concurrency, consumer count, and broker capacity.

Prefetch does not replace acks. Messages must still be confirmed per the chosen ack mode. A high prefetch will not speed up processing if the database or downstream service is already the bottleneck. Also consider limits on messages held in memory and the maximum time a delivery can remain unacknowledged.

## 9. Redelivery, duplicates, and idempotency

When a message is redelivered, RabbitMQ may set the redelivered flag in metadata. This flag indicates the message may have been delivered previously; it is neither a deduplication key nor proof of how far a prior consumer progressed in business logic.

Consumers must use a stable event ID or message ID to prevent duplicate processing. For example, record the processed event ID in the same transaction as business changes:

~~~text
BEGIN TRANSACTION

If eventId is already in inbox:
    do not perform side effects again
Else:
    apply business changes
    insert eventId into inbox

COMMIT
Send ACK
~~~

The inbox needs a unique constraint on the event ID or chosen deduplication key. If processing fails and the transaction rolls back, the inbox marker must also roll back so a redelivery can retry.

If the consumer calls external services, a database transaction cannot roll back remote side effects. Pass the event ID as an idempotency key to the target service if supported, or use a reconciliation process. Never rely solely on the redelivered flag to decide whether to skip a message.

## 10. Batch acks and parallel processing

Batch acks can reduce protocol frames when a consumer processes sequentially. With basic.ack multiple=true, the broker confirms all unacked deliveries up to the specified delivery tag on the channel.

Be cautious when processing in parallel. Suppose a consumer receives delivery tags 10, 11, and 12. If task 12 finishes first while 10 and 11 are still in progress, acking tag 12 with multiple=true can confirm 10 and 11 as well. If the process then stops, those two unfinished tasks can be lost from the queue.

Options:

- Use multiple=false to ack each delivery independently.
- Only batch ack when certain all preceding deliveries on the channel have completed.
- Use consumer concurrency and separate channels as managed by the container.
- Limit prefetch to avoid holding too many concurrent deliveries.
- Test out-of-order completion and mid-flight channel closures.

Do not share a Channel arbitrarily across threads. A Channel is a protocol object with its own scope and lifecycle; follow how the Spring AMQP container manages channels and listeners.

## 11. Publisher confirms and the Spring Modulith publication registry

In a Spring Modulith application, the Event Publication Registry tracks application event publications and supports recovering incomplete publications. When an event is externalized via a RabbitMQ adapter, the producer-side publication should only be marked complete after the adapter reaches the defined send-success threshold.

Publisher confirms are feedback from RabbitMQ to the producer. Consumer acknowledgements are feedback from the consumer to the broker. The two mechanisms do not replace one another.

A complete flow can be understood as:

- The business module commits and the application event is recorded.
- The externalization adapter publishes the message.
- The producer receives the publisher confirm per configuration.
- The adapter completes the publication tracked by the registry.
- RabbitMQ delivers the message to the consumer.
- The consumer executes business logic and sends consumer ack.
- The broker removes the message from the queue.

The producer's publication registry does not track whether the consumer committed business changes. If you need to know the final processing status, the consumer must emit a response event, update processing state, or provide dedicated metrics/audits.

Publisher confirms must also be configured explicitly in the RabbitMQ client. If the adapter only receives confirmation that data was placed in an internal buffer without waiting for the confirm, the registry may mark the publication complete too early. Verify the behavior of the specific adapter rather than assuming it from calling RabbitTemplate.convertAndSend.

## 12. Transactions and guarantee boundaries

Consumer acks and database transactions typically do not belong to the same atomic transaction. Some Spring AMQP configurations can coordinate channel transactions and transaction managers, but you should not assume they create end-to-end exactly-once semantics across RabbitMQ, databases, and external services.

For database-backed business processing, the common order is commit data then ack. If ack fails after commit, the message is redelivered and idempotency prevents duplicate side effects. If acking before commit, there is a risk of message loss if the transaction rolls back or the process stops.

For non-repeatable actions like transferring funds, sending emails, or creating shipments in external systems, use idempotency keys, inbox/outbox patterns, or reconcilable workflow state. An ack only reflects that the consumer accepted completion of the delivery according to its logic; it does not automatically guarantee all distributed side effects occurred exactly once.

## 13. Observing acknowledgements

Monitoring acknowledgements helps detect slow consumers, recurring failures, and messages held too long.

Useful metrics:

- Ready and Unacknowledged message counts per queue.
- Consumer count and current prefetch.
- Delivery, ack, nack, and reject rates.
- Redelivery counts and dead-lettered message counts.
- Time from delivery to ack.
- Channel closures caused by protocol errors or acking invalid delivery tags.
- Oldest message age and retry success rate.

Logs should include event ID, message ID, queue, delivery tag within processing scope, redelivered flag, start/end timestamps, business outcome, and reject/nack reason. Do not use delivery tags as long-term identifiers since they are only meaningful within a channel.

Alert when Unacknowledged counts grow continuously, consumers fail to ack within expected windows, queue backlog exceeds thresholds, or dead-lettering spikes. When investigating, distinguish slow consumer processing from messages redelivered due to lost connections/channels.

## 14. Testing acknowledgements

Tests must verify both broker behavior and business outcomes. Listener unit tests can verify handling branches, but integration tests with RabbitMQ or a compatible environment are required to verify ack modes, requeue, DLX, and redelivery.

Scenarios to test:

- Successful listener causes message to be acked and removed from the queue.
- Failing listener in AUTO mode causes the container to apply the proper reject/requeue policy.
- MANUAL mode sends ack with the right delivery tag and channel.
- Reject/nack with requeue=false routes messages to the DLQ when topology is configured.
- Requeue=true triggers redelivery without causing an infinite retry loop.
- Consumer stopping before ack causes unconfirmed messages to be redelivered.
- Consumer committing to database then losing ack produces no duplicate side effects upon redelivery.
- Prefetch limits unacknowledged deliveries per configuration.
- Multiple ack does not mistakenly confirm incomplete deliveries.
- Publisher confirms and consumer acks are tested as two separate boundaries.
- Closed channels or invalid delivery tags are detected and observed.

Use fixed message IDs/event IDs in tests to verify idempotency. For retry queues using TTL, verify wait duration, attempt count, and final routing to the parking queue.

## 15. Common mistakes

**Using NONE for business work requiring guarantees.** The broker auto-acks on dispatch so crashing mid-processing can lose messages. Choose AUTO or MANUAL as needed.

**Acking before committing business logic.** The message may be removed from the queue even though database changes were not saved. Confirm after successful processing.

**Catching exceptions and returning normally in AUTO mode.** The container may treat the listener as successful and ack the message. Let exceptions propagate to the container or apply an alternative handling policy with explicit outcomes.

**Immediately requeuing all errors.** Persistent errors cause a hot loop. Use retry queues with backoff, attempt limits, and dead-lettering.

**Rejecting without requeue and without a DLX.** Messages may be dropped. Configure and verify dead-letter routing before deploying.

**Acking a delivery tag on a different channel.** Delivery tags belong to the channel that received the message. Confirm on the right channel and do not persist tags across channel lifecycles.

**Using multiple=true during parallel processing.** Unfinished deliveries may be acked by mistake. Ack individually or manage completion order.

**Treating publisher confirms as consumer acks.** Producer confirms only verify the publish leg; consumer acks verify the processing leg. Monitor both if end-to-end observability is required.

## Conclusion

AMQP 0-9-1 acknowledgements determine what the broker does with a message after delivering it to a consumer. basic.ack confirms successful processing; basic.reject and basic.nack reject deliveries with options to requeue or dead-letter. In Spring AMQP, NONE, AUTO, and MANUAL define who is responsible for sending acknowledgements.

To avoid message loss and duplicate processing, ack after business logic completes, enforce idempotency, bound prefetch, design controlled retry/DLX flows, and monitor unacknowledged deliveries. At the same time, keep publisher confirms and consumer acknowledgements as two distinct boundaries in your Spring Modulith externalization design.
