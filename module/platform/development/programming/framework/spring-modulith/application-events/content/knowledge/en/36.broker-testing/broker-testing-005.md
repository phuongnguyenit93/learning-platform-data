# Acknowledgement Testing

*Confirming that the broker only releases a message or advances the offset after the consumer processes it according to policy*

When application events are externalized from Spring Modulith to RabbitMQ or Kafka, the producer sends messages and the consumer receives them in two independent processes. The consumer must inform the broker how far message processing has progressed. With RabbitMQ, this mechanism is acknowledgement (ACK), negative acknowledgement (NACK), or reject. With Kafka, the consumer records progress by committing a partition offset. Acknowledgement testing confirms that messages are not acknowledged too early, errors can be redelivered, and progress advances strictly according to contract.

ACK is the critical boundary between receiving a message and completing side effects. If you ACK before business data commits, the application can lose messages when a process stops. If processing succeeds but the ACK is lost, the broker may redeliver the message. Therefore, consumers still need idempotency even when acknowledgement is configured properly.

## 1. Distinguishing acknowledgement types

There is no single ACK mechanism shared across all brokers. Before writing tests, identify precisely whether you are verifying producer-side confirmation, consumer-side acknowledgement, or read progress:

| Mechanism | Side | Meaning |
|---|---|---|
| Publisher confirm (RabbitMQ) | Producer | Broker confirms it handled the publish under the confirm protocol |
| Publisher return (RabbitMQ) | Producer | Notifies that a `mandatory` message could not be routed to any queue |
| Consumer ACK (RabbitMQ) | Consumer | Consumer confirms one or more deliveries have been processed |
| Consumer NACK/reject (RabbitMQ) | Consumer | Consumer rejects deliveries; may requeue or dead-letter depending on flags and configuration |
| Offset commit (Kafka) | Consumer | Records the next position to read for a partition and consumer group |

A publisher confirm does not prove the consumer processed the message. A consumer ACK does not prove side effects in an external service completed if the handler acknowledges too early. A Kafka offset commit is also not a per-record ACK like in RabbitMQ; it records the read progress of a consumer group.

## 2. Defining the consumer's acknowledgement contract

Before testing, clearly write down the conditions under which the consumer is allowed to acknowledge a message:

- Has the business data been durably persisted?
- Did the database transaction commit before ACK?
- Are transient errors retried or requeued?
- Are permanent errors routed to a dead-letter destination?
- Should an entire batch be acknowledged if only one record succeeded?
- When the process stops between processing and ACK, how will the message be redelivered?
- If an ACK was sent but the response was lost, can the consumer tolerate duplicates?

For a listener updating a read model in the same database, a common safe rule is to commit the projection update transaction before acknowledging delivery. For external side effects, you need an idempotency key or reconciliation state because an ACK cannot form an atomic transaction with a remote API.

## 3. RabbitMQ: ACK, NACK, and reject

RabbitMQ delivers messages to consumers with a delivery tag bound to a channel. A consumer can:

- `basicAck`: confirm the message has been processed.
- `basicNack`: reject one or more deliveries; optionally requeue.
- `basicReject`: reject a single delivery; optionally requeue.

If `requeue=false`, a rejected message can be dead-lettered if the queue has a dead-letter exchange configured; if there is no DLX, the message may be discarded. If `requeue=true`, the message returns to the queue and may be redelivered immediately. Continuous requeuing while a dependency keeps failing can create a hot loop.

A `deliveryTag` is only meaningful within the channel that received the message and must be ACKed/NACKed on that same channel. The `multiple=true` flag applies the acknowledgement or rejection to all unacknowledged deliveries up to the specified delivery tag; misusing it can accidentally acknowledge messages still being processed concurrently.

## 4. Testing automatic ACK in Spring AMQP

Spring AMQP provides listener container acknowledgement modes:

| Mode | General behavior | What to test |
|---|---|---|
| `NONE` | Broker auto-acknowledges on delivery under protocol auto-ack mode | Messages are not retained for redelivery if the consumer crashes after receipt |
| `AUTO` | Container ACKs when the listener finishes normally; exceptions are handled via error handler/retry configuration | Success ACKs; failures follow retry/reject policy |
| `MANUAL` | Listener explicitly decides ACK/NACK/reject | ACK only after side effects; error paths make explicit decisions |

`AUTO` is commonly used when the listener returns normally after successful processing and throws exceptions when the container should handle failures. You must verify the accompanying retry, requeue, and dead-letter configuration; looking at the name `AUTO` alone does not tell you where failed messages go.

With `MANUAL`, the listener or processor must explicitly send ACK/NACK. If the listener forgets to ACK, the delivery can stay unacknowledged and be redelivered when the channel closes. If it ACKs before the transaction commits, data consistency can be lost.

## 5. Manual acknowledgement listener example

The example below illustrates only ACKing after the business service returns successfully:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.listener.api.ChannelAwareMessageListener;
import org.springframework.stereotype.Component;

@Component
class PaymentMessageListener implements ChannelAwareMessageListener {

    private final PaymentHandler handler;

    PaymentMessageListener(PaymentHandler handler) {
        this.handler = handler;
    }

    @Override
    public void onMessage(Message message, Channel channel) throws Exception {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();
        PaymentCaptured event = decode(message.getBody());

        try {
            handler.handle(event);
            channel.basicAck(deliveryTag, false);
        } catch (RetryablePaymentException ex) {
            channel.basicNack(deliveryTag, false, true);
        } catch (InvalidPaymentMessageException ex) {
            channel.basicReject(deliveryTag, false);
        }
    }
}
```

`decode` is a decoding function matching the application's converter/contract. The example illustrates error branching; in production you should configure a DLX for rejected messages, avoid unbounded immediate requeuing, and handle cases where the ACK/NACK operation itself fails. If `handler.handle` uses a transaction, ensure the transaction commits before the method returns and the listener sends the ACK.

Do not hold onto a channel or delivery tag to ACK from an arbitrary thread after the channel has closed. If processing asynchronously, use container-supported asynchronous listener and acknowledgement mechanisms appropriate to your Spring AMQP version; do not pass delivery tags across threads without controlling channel lifecycle.

## 6. Testing RabbitMQ ACK on successful processing

An integration test can start RabbitMQ via Testcontainers, declare the queue, and send a message. After the listener processes it successfully, verify that the message is no longer in the queue and the side effect was recorded.

```java
@Testcontainers
@SpringBootTest
class RabbitAcknowledgementTest {

    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:3.13-management-alpine");

    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired PaymentReadModelRepository readModels;

    @Test
    void acknowledgesMessageAfterSuccessfulProcessing() {
        UUID paymentId = UUID.randomUUID();
        rabbitTemplate.convertAndSend(
            "payments.events", "payments.captured",
            new PaymentCaptured(UUID.randomUUID(), paymentId, 2500)
        );

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
            assertThat(readModels.existsByPaymentId(paymentId)).isTrue()
        );

        assertThat(rabbitTemplate.receive("payments.capture", 200)).isNull();
    }
}
```

The queue, exchange, binding, DTO, and container configuration are application fixtures. The test uses bounded polling to wait for the side effect, then confirms the message was ACKed and is no longer available in the queue. Do not rely on `receive()` as sole proof: a message might have been received by a consumer while still remaining unacknowledged. When you need exact broker state, combine queue depth/management API checks or a dedicated test consumer.

## 7. Testing NACK, requeue, and dead-letter

Create separate scenarios for each failure policy:

1. Listener hits a transient error and NACKs with `requeue=true`; the message can be redelivered.
2. Listener hits a permanent data error and rejects with `requeue=false`; the message is routed to the DLX if the queue configures one.
3. Bounded retry; after the configured number of attempts, the message enters the dead-letter queue.
4. Consumer stops before ACK; the unacknowledged message is requeued when the channel/connection closes.
5. Dependency recovers; the retried message is processed and ACKed successfully.

Do not merely assert that the message "reappears" without checking the delivery count. An immediate-requeue configuration can trap the listener in an infinite loop and hang the test. Use retries with backoff or bounded attempts while tracking redelivery metadata and dead-letter counts.

## 8. Testing the failure window between commit and ACK

This is the most important scenario for verifying idempotency:

1. Consumer receives the message.
2. Handler updates the database and commits the transaction.
3. Process stops or channel closes before the ACK is recorded by the broker.
4. RabbitMQ redelivers the message.
5. Consumer receives the duplicate and must not repeat the side effect.

The test should simulate the handler committing while ACK fails to occur, then restart or let the consumer receive the message again. Verify the database has only one business outcome, the inbox records only one event ID, and the redelivery is ACKed after the handler identifies the duplicate.

You cannot create an atomic transaction between the application database and a RabbitMQ ACK simply by putting `@Transactional` on a listener. If using transaction synchronization or channel transactions, understand their scope and commit order; idempotency is still required to guard against disconnects and indeterminate outcomes.

## 9. Publisher confirms differ from consumer ACKs

When testing a RabbitMQ producer, publisher confirms verify that the broker handled the publish under the confirm protocol. If the producer uses `mandatory`, publisher returns help catch messages that could not route to any queue. Neither signal proves a consumer processed the message.

A producer test suite can verify:

- Broker confirms a successful publish.
- Broker returns an error or confirm times out.
- A `mandatory` message with no binding triggers a publisher return.
- A message with a binding reaches the right queue.
- The application handles indeterminate confirm outcomes without causing duplicate side effects at the consumer.

When a Spring Modulith externalization adapter sends an event, determine at what point the adapter marks the publication complete: after calling the publish API, after publisher confirm, or under integration-specific semantics. The Event Publication Registry records publication status according to the adapter's mechanism; do not assume `completed` means external consumers finished business processing.

## 10. Kafka: offset commit is progress acknowledgement

Kafka does not use per-message consumer ACKs like RabbitMQ. Consumers read records from partitions and commit an offset representing the next position to read. If a consumer commits the offset before business data is durable, records can be skipped after a restart. If data commits before the offset commits, records can be read again.

With Spring Kafka, `AckMode` determines when the container commits offsets:

| AckMode | General behavior |
|---|---|
| `RECORD` | Commits after the listener processes each record successfully |
| `BATCH` | Commits after all records in the polled batch are processed successfully |
| `TIME` / `COUNT` / `COUNT_TIME` | Commits based on time, record count, or a combination |
| `MANUAL` | Listener calls `Acknowledgment.acknowledge()`; container commits per mode semantics |
| `MANUAL_IMMEDIATE` | Requests an immediate commit when acknowledged on the consumer thread; verify behavior per configuration/version |

Mode names and support details may vary by Spring Kafka version. Check your project version's documentation as well as `enable.auto.commit`, error handler, transaction, and concurrency configuration before writing assertions.

## 11. Testing Kafka offsets and redelivery

With Kafka, tests should confirm that the offset only advances after successful processing under the chosen `AckMode`. You can use a Kafka Testcontainer or compatible broker environment with a dedicated topic and consumer group per test.

Scenarios:

- Listener succeeds; the partition offset advances to the next position.
- Listener throws an exception; the offset does not advance past the unprocessed record if the retry policy requires reprocessing.
- Consumer stops after DB commit but before offset commit; the record is read again and the consumer is idempotent.
- A batch contains one failing record; the offset does not pass the incomplete record under container/error handler semantics.
- A rebalance occurs while the consumer is processing; partitions are reassigned and uncommitted records are processed safely.
- Another consumer group reads the same topic independently; one group's offset does not affect the other.

Read committed offsets using `AdminClient` or an appropriate API and compare against the expected position. Remember that a committed offset is normally the next offset to read, not the sequence number of the last processed record. Tests must inspect specific partitions rather than treating a single offset as representative of the whole topic.

## 12. Testing manual acknowledgement in Spring Kafka

With `MANUAL` or `MANUAL_IMMEDIATE`, the listener receives an `Acknowledgment` and decides when to acknowledge:

```java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
class PaymentKafkaListener {

    private final PaymentHandler handler;

    PaymentKafkaListener(PaymentHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "payments.events",
        groupId = "payment-projection"
    )
    void on(PaymentCaptured event, Acknowledgment acknowledgment) {
        handler.handle(event);
        acknowledgment.acknowledge();
    }
}
```

The container factory must be configured with the matching `AckMode`, and auto-commit must be controlled according to Spring Kafka guidance. If `handler.handle` throws an exception, the listener does not call `acknowledge`; the error handler decides retry, seek, or dead-letter according to configuration. If the handler returns before the database transaction commits, the offset may commit too early; ensure the transaction completes before acknowledging.

With `MANUAL`, do not assume calling `acknowledge` always commits synchronously at that exact line; it is processed according to container semantics. If you need to test immediate commits, look into `MANUAL_IMMEDIATE` and execute on the consumer thread according to your version's documentation.

## 13. Testing batches and acknowledgement ordering

When a poll returns multiple records, committing a partition offset acknowledges progress across a range of records. If the record at offset 12 fails while the consumer processes offset 13 and commits 14, a restart can skip record 12. Therefore, only commit contiguous offsets that were successfully processed within each partition.

With RabbitMQ, `basicAck(deliveryTag, multiple=true)` can also confirm all unACKed deliveries up to that tag. If consumers process in parallel and messages finish at different speeds, confirming multiple deliveries based on the highest tag can mistakenly ACK lower-tag deliveries still in flight. Only use multiple ACKs when completion order is controlled.

Batch tests should intentionally fail a record/message in the middle, verify that surrounding records do not advance the checkpoint past the failed position, and verify that after retry no data is lost or side effects duplicated.

## 14. Combining acknowledgement with transactions and idempotency

ACK/offset commit and database transactions are two independent mechanisms in many common configurations. Two failure windows can happen:

- **Database commits first, ACK fails:** the message is redelivered; the handler must detect duplicates.
- **ACK/offset commits first, database rolls back:** the broker thinks the message is done while business data was never saved; processing risks being lost.

The common rule is to acknowledge only after the database side effects have committed. Combine an inbox table with a unique constraint `(consumer_name, event_id)` and update the read model in the same transaction. If the message is redelivered, the inbox prevents repeated side effects; the handler can safely acknowledge the duplicate.

For external side effects, pass a stable idempotency key to the target API or use an outbox/process manager with reconciliation. Do not claim end-to-end exactly-once merely because the broker has ACKs or Kafka has offset commits.

## 15. Testing with Testcontainers and isolated data

Broker tests need dedicated destinations and consumer groups to avoid leftover messages from other tests. Testcontainers helps verify real brokers in pipelines:

- RabbitMQ: test queues, exchanges, bindings, delivery tags, ACK/NACK, requeue, DLX, publisher confirms, and returns.
- Kafka: test topics, partitions, consumer groups, offset commits, rebalances, and redelivery.
- Consumer: use a test database with transactions and unique constraints matching the runtime environment.
- Cleanup: drain or delete test-owned destinations; do not purge shared queues/topics when tests run in parallel.

Use polling with finite timeouts to wait for side effects or offset commits. Do not use fixed `Thread.sleep` as proof that an ACK completed. When a test needs to verify a message has not been ACKed yet, inspect unacknowledged/queue state or committed offsets; a single `receive()` returning `null` does not prove no delivery is being held by a consumer.

## 16. Key takeaways

- RabbitMQ consumer ACK/NACK and Kafka offset commits have two different semantics.
- Publisher confirms are not consumer ACKs; publisher returns only flag unrouted messages when using mandatory mode.
- With RabbitMQ, test `AUTO` and `MANUAL`, ACK/NACK/reject, requeue, redelivery, and DLX.
- With Kafka, test `AckMode`, per-partition offsets, batches, retries, and rebalances.
- Acknowledge only after protected side effects are durable; handle duplicates via idempotency.
- Test the failure window between database commit and ACK/offset commit.
- The Event Publication Registry tracks publications on the Spring Modulith side; do not assume it proves external consumers completed business processing.
- Use real brokers/Testcontainers, isolated destinations, and timeout-bounded assertions to avoid false or flaky tests.

When acknowledgement is tested according to each broker's semantics, transactions complete before acknowledging, and consumers tolerate redelivery, the application can recover from failures without silently dropping messages or duplicating side effects. Combining ACK testing with the Event Publication Registry, retries, and idempotency makes Spring Modulith externalization much more reliable.
